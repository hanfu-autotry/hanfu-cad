# -*- coding: utf-8 -*-
"""tuyang 旋钮联动：读注册表旋钮 + 调 layer/ 现成脚本按旋钮重算分层图。

口径（2026-12-21 用户要求「tuyang 内可用旋钮」）：
  * 旋钮清单/值域/默认值都取子程序自己的：注册表 `patterns.json` 的 knobs + 夹具(fixtures)；
    默认系列（make 档）的默认值问子程序 `make.py --dump-params`，不在 tuyang 里另写一套。
  * 旋钮改动 → 原样调 `layer/*.py`（带 HANFU_PARAMS / HANFU_LAYER_OUT / --no-png）重出分层图，
    并把完整参数/派生量（resolved）交回给 dyn_modes 重算各布的落位；不自己推导版型几何。
  * 子进程用仓内随包 runtime（含 shapely/numpy）：`hanfu-studio/dist/runtime/python.exe`。
"""
from __future__ import annotations

import hashlib
import json
import os
import shutil
import subprocess
import sys
import tempfile
import threading

# mode_key → 注册项 / 号型(模式) / 类型 / 子程序脚本
META = {
    "V1": dict(pid="zhiling", size="V1", kind="guzhi",
               build="hanfu-shenyi/pattern/build.py", layer="layer/make_guzhi_layer.py"),
    "V1B": dict(pid="zhilingv1b", size="V1B", kind="guzhi",
                build="hanfu-shenyi/pattern/build_v1b.py", layer="layer/make_guzhi_layer.py"),
    "V1C": dict(pid="zhilingv1c", size="V1C", kind="guzhi",
                build="hanfu-shenyi/pattern/build_v1c.py", layer="layer/make_guzhi_layer.py"),
    "V2": dict(pid="shenyi", size="V2", kind="guzhi",
               build="hanfu-shenyi/pattern/build_shenyi.py", layer="layer/make_guzhi_layer.py"),
    "V3": dict(pid="shenyiv3", size="V3", kind="guzhi",
               build="hanfu-shenyi/pattern/build_v3.py", layer="layer/make_guzhi_layer.py"),
    "V4": dict(pid="shenyiv4", size="V4", kind="guzhi",
               build="hanfu-shenyi/pattern/build_v4.py", layer="layer/make_guzhi_layer.py"),
    "V4B": dict(pid="shenyiv4", size="V4B", kind="guzhi",
                build="hanfu-shenyi/pattern/build_v4b.py", layer="layer/make_guzhi_layer.py"),
    "V4C": dict(pid="shenyiv4", size="V4C", kind="guzhi",
                build="hanfu-shenyi/pattern/build_v4c.py", layer="layer/make_v4c_layer.py"),
    "明制高交领": dict(pid="minggaojiaoling", size="本案", kind="default",
                    build="ming-gaojiaoling/pattern/make.py",
                    layer="layer/make_minggaojiaoling_layer.py"),
    "唐圆领": dict(pid="tangyuanling", size="本案", kind="default",
                 build="tang-yuanling/pattern/make.py",
                 layer="layer/make_tangyuanling_layer.py"),
    "直领对襟": dict(pid="zhilingduijin", size="本案", kind="default",
                  build="hanfu-zhidui/pattern/make.py",
                  layer="layer/make_zhilingduijin_layer.py"),
    "竖领浅交襟": dict(pid="shiyanshuling", size="本案", kind="default",
                   build="shiyan-shuling/pattern/make.py",
                   layer="layer/make_shiyanshuling_layer.py"),
}

_KITS = {}
_KIT_LOCK = threading.RLock()
_REGISTRY = {}
_TOKEN = object()


def _hidden_kw():
    """Windows: 子进程不弹控制台窗口（tuyang.exe 是窗口程序，子 python 不能带黑框闪一下）。"""
    if os.name != "nt":
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0      # SW_HIDE
    return dict(creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
                startupinfo=si)


def python_exe(root):
    """跑子程序用的解释器：随包 runtime（有 shapely/numpy）优先。"""
    root = os.path.abspath(root)
    cands = [os.environ.get("HANFU_PY") or "",
             os.path.join(root, "hanfu-studio", "dist", "runtime", "python.exe"),
             sys.executable]
    for p in cands:
        if p and os.path.exists(p):
            return p
    return sys.executable


def _fail_text(cp):
    txt = (cp.stderr or cp.stdout or "").strip()
    return txt[-800:] if txt else "(no output)"


def _load_registry(root):
    root = os.path.abspath(root)
    reg = _REGISTRY.get(root)
    if reg is None:
        p = os.path.join(root, "hanfu-studio", "patterns.json")
        with open(p, "r", encoding="utf-8") as fh:
            reg = json.load(fh)
        _REGISTRY[root] = reg
    return reg


def pattern_entry(root, pid):
    reg = _load_registry(root)
    for pat in reg.get("patterns", []):
        if pat.get("id") == pid:
            return pat
    raise KeyError("注册表里找不到版型：%s" % pid)


def _probe_cache_key(proj, pat, size, args):
    """按子程序项目文件 mtime/大小 + 参数算 key（代码/模板改了自动失效）。"""
    h = hashlib.sha1()
    h.update(("%s|%s|%s|%s" % (pat.get("id"), size, " ".join(args), proj)).encode("utf-8"))
    try:
        names = sorted(os.listdir(proj))
    except OSError:
        names = []
    for fn in names:
        if not fn.lower().endswith((".py", ".json")):
            continue
        fp = os.path.join(proj, fn)
        try:
            st = os.stat(fp)
        except OSError:
            continue
        h.update(("%s:%d:%d" % (fn, st.st_mtime_ns, st.st_size)).encode("utf-8"))
    return h.hexdigest()[:20]


def _probe_cache_file(key):
    d = os.path.join(tempfile.gettempdir(), "tuyang_cache")
    os.makedirs(d, exist_ok=True)
    return os.path.join(d, "probe_%s.json" % key)


def _probe_defaults(root, pat, size):
    """默认系列（make 档）：问子程序 --dump-params 拿默认参数表（同 studio.probe_params）。"""
    root = os.path.abspath(root)
    run = pat.get("run") or {}
    proj = os.path.join(root, pat["project"])
    script = os.path.join(proj, pat["script"])
    style = run.get("argstyle") or "--sex {sex} --size {size} --out {out}"
    fmt = dict(sex="女", size=size, out="-", profile="女", ease="合体")
    toks = [a for a in style.format(**fmt).split() if a]
    args, i = [], 0
    while i < len(toks):
        if toks[i] == "--out":
            i += 2
            continue
        args.append(toks[i])
        i += 1
    args.append("--dump-params")
    cf = _probe_cache_file(_probe_cache_key(proj, pat, size, args))
    if os.path.exists(cf):
        try:
            with open(cf, "r", encoding="utf-8") as fh:
                d = json.load(fh)
            prm = d.get("params")
            if isinstance(prm, dict):
                return {k: float(v) for k, v in prm.items() if isinstance(v, (int, float))}
        except Exception:
            pass
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env.setdefault("OPENBLAS_NUM_THREADS", "1")
    env.setdefault("OMP_NUM_THREADS", "1")
    cp = subprocess.run([python_exe(root), script] + args, cwd=proj, env=env,
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                        encoding="utf-8", errors="replace", timeout=120, **_hidden_kw())
    if cp.returncode != 0:
        raise RuntimeError("取默认参数失败（%s）：%s" % (pat["id"], _fail_text(cp)))
    for line in reversed((cp.stdout or "").strip().splitlines()):
        line = line.strip()
        if line.startswith("{"):
            try:
                d = json.loads(line)
                prm = d.get("params")
                if isinstance(prm, dict):
                    out = {k: float(v) for k, v in prm.items()
                           if isinstance(v, (int, float))}
                    try:
                        with open(cf, "w", encoding="utf-8") as fh:
                            json.dump({"params": out}, fh, ensure_ascii=False)
                    except OSError:
                        pass
                    return out
            except ValueError:
                pass
    raise RuntimeError("子程序没有返回参数表（%s）" % pat["id"])


def kit(root, mode_key):
    """返回 {meta, knobs, base}：knobs 只保留该模式基准真给出的键（同 studio）。"""
    root = os.path.abspath(root)
    key = (root, mode_key)
    with _KIT_LOCK:
        cached = _KITS.get(key)
        if cached is not None:
            return cached
        meta = META[mode_key]
        pat = pattern_entry(root, meta["pid"])
        run = pat.get("run") or {}
        if run.get("kind") == "make":
            base = _probe_defaults(root, pat, meta["size"])
        else:
            base = {k: float(v) for k, v in (run.get("fixtures") or {}).get(meta["size"], {}).items()
                    if isinstance(v, (int, float))}
        knobs = []
        for k in pat.get("knobs") or []:
            if k.get("key") not in base:
                continue
            d = dict(k)
            d["min"] = float(k.get("min", 0.0))
            d["max"] = float(k.get("max", 1000.0))
            d["step"] = float(k.get("step") or 1.0)
            knobs.append(d)
        out = dict(meta=meta, pat=pat, knobs=knobs, base=base)
        _KITS[key] = out
        return out


def _run_env():
    env = os.environ.copy()
    env["PYTHONUTF8"] = "1"
    env["PYTHONDONTWRITEBYTECODE"] = "1"
    env.setdefault("OPENBLAS_NUM_THREADS", "1")
    env.setdefault("OMP_NUM_THREADS", "1")
    return env


def _cli_params(params):
    return json.dumps({k: (int(v) if isinstance(v, int) else v) for k, v in params.items()},
                      ensure_ascii=False)


def regenerate(root, mode_key, overrides):
    """按当前旋钮覆盖重算分层图。

    返回 (layer_svg_text, params, resolved, canvas)。
      * 古制：params = 夹具 + 覆盖；先跑 build_*.py 取 resolved/canvas，再跑 layer 脚本出 SVG。
      * 默认：params = 默认参数表 + 覆盖；HANFU_PARAMS 只传覆盖（脚本自己从 CASE/DEFAULTS 起步）。
    """
    root = os.path.abspath(root)
    meta = META[mode_key]
    k = kit(root, mode_key)
    ov = {kk: float(vv) for kk, vv in (overrides or {}).items()}
    params = dict(k["base"])
    params.update(ov)
    py = python_exe(root)
    tmp = tempfile.mkdtemp(prefix="tuyang_knob_")
    try:
        resolved = None
        canvas = None
        if meta["kind"] == "guzhi":
            bsvg = os.path.join(tmp, "build.svg")
            env_b = _run_env()
            env_b["HANFU_PARAMS"] = _cli_params(params)
            env_b["HANFU_OUT"] = bsvg
            bscript = os.path.join(root, meta["build"])
            cp = subprocess.run([py, bscript], cwd=os.path.dirname(bscript), env=env_b,
                                stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                                encoding="utf-8", errors="replace", timeout=300, **_hidden_kw())
            if cp.returncode != 0:
                raise RuntimeError("build 失败：%s" % _fail_text(cp))
            side = os.path.splitext(bsvg)[0] + ".pieces.json"
            if os.path.exists(side):
                with open(side, "r", encoding="utf-8") as fh:
                    meta_json = json.load(fh)
                resolved = meta_json.get("resolved") or {}
                canvas = meta_json.get("canvas")
        lout = os.path.join(tmp, "layer.svg")
        env_l = _run_env()
        env_l["HANFU_LAYER_OUT"] = lout
        env_l["HANFU_LAYER_SIZE"] = meta["size"]
        if meta["kind"] == "guzhi":
            env_l["HANFU_PARAMS"] = _cli_params(params)
        else:
            env_l["HANFU_PARAMS"] = json.dumps(ov, ensure_ascii=False)
        lscript = os.path.join(root, meta["layer"])
        cp = subprocess.run([py, lscript, "--no-png"], cwd=os.path.dirname(lscript), env=env_l,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            encoding="utf-8", errors="replace", timeout=300, **_hidden_kw())
        if cp.returncode != 0 or not os.path.exists(lout):
            raise RuntimeError("分层图重算失败：%s" % _fail_text(cp))
        with open(lout, "r", encoding="utf-8") as fh:
            svg = fh.read()
        return svg, params, resolved, canvas
    finally:
        shutil.rmtree(tmp, ignore_errors=True)
