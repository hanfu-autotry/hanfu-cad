# -*- coding: utf-8 -*-
"""L2 geo.py 最小回归：金样快照 + 旋钮边界扫档。

范围：只覆盖有 geo.py 的 4 个默认版型：
  minggaojiaoling / tangyuanling / zhilingduijin / shiyanshuling

用法（仓库根）：
  python tools/check_geo.py                  # 金样比对 + 边界扫档
  python tools/check_geo.py --golden         # 只比金样
  python tools/check_geo.py --sweep          # 只扫档
  python tools/check_geo.py --update-golden  # 确认几何改动后重建金样

金样 = geo.py 默认参数下返回的 pieces（完整字段）经 _canon 规范化后的 JSON：
  排序键、indent=1、UTF-8；不可 JSON 化的 callable edge_kind 记作 "<callable>"。
  每个金样的 sha256 记在 tools/golden/geo/INDEX.json。

边界扫档 = 对每个注册旋钮，在 patterns.json 的 min 与 max 各取一次，
  其余旋钮保持默认（逐旋钮单因子）。只要求：能返回 pieces、有片、数字有限。
  不要求结果与金样相同。
"""
import argparse
import hashlib
import json
import math
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
GOLDEN_DIR = os.path.join(HERE, "golden", "geo")
INDEX = os.path.join(GOLDEN_DIR, "INDEX.json")
REG = os.path.join(ROOT, "hanfu-studio", "patterns.json")
GEO_IDS = ["minggaojiaoling", "tangyuanling", "zhilingduijin", "shiyanshuling"]


def _canon(o):
    """递归转成 JSON 可写的规范值；只允许基本类型。"""
    if o is None or isinstance(o, (str, bool, int)):
        return o
    if isinstance(o, float):
        if not math.isfinite(o):
            raise ValueError("non-finite float")
        return o
    if isinstance(o, dict):
        return {str(k): _canon(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)):
        return [_canon(v) for v in o]
    if callable(o):
        return "<callable>"
    raise TypeError("不是 JSON 可写的值: %r" % (type(o),))


def _text_of(pieces):
    return json.dumps(_canon(pieces), ensure_ascii=False, sort_keys=True, indent=1) + "\n"


def _project_of(pid):
    with open(REG, encoding="utf-8") as fh:
        reg = json.load(fh)
    for s in reg.get("patterns") or []:
        if s.get("id") == pid:
            return s["project"]
    raise SystemExit("patterns.json 里没有 id: %s" % pid)


def _worker(pid):
    """子进程里执行：导入该项目的 geo.py，返回默认或带覆盖的 pieces。"""
    sys.path.insert(0, os.path.join(ROOT, _project_of(pid), "pattern"))
    import geo
    ov = json.loads(os.environ.get("HANFU_GEO_OVERRIDE") or "{}")
    if pid == "minggaojiaoling":
        case = dict(geo.CASE)
        case.update({k: float(v) for k, v in ov.items()})
        pieces = geo.pieces(geo.derive(case))
    elif pid == "tangyuanling":
        # 和 make.py 的默认同源：XUREN_TILT_DEG 取「平行衣身左缘」的角度值。
        u0 = geo.xuren_dir(geo.derive(dict(geo.CASE)))
        base = dict(L=geo.CASE["L"], P_SHIFT=geo.P_SHIFT, COLLAR_W=geo.COLLAR_W,
                    COLLAR_SPLIT=geo.COLLAR_SPLIT,
                    XUREN_TILT_DEG=round(math.degrees(math.atan2(u0[0], u0[1])), 4))
        base.update({k: float(v) for k, v in ov.items()})
        d = dict(geo.CASE)
        d.update({k: float(v) for k, v in base.items()})
        pieces = geo.sheet_pieces(geo.derive(d))
    elif pid == "zhilingduijin":
        q = geo.params({k: float(v) for k, v in ov.items()})
        pieces = geo.sheet_pieces(geo.step2_pieces(q), step=2, q=q)
    elif pid == "shiyanshuling":
        # 旋钮由 HANFU_PARAMS 在 import geo 时读入（父进程已设环境）。
        pieces = geo.sheet_pieces_step6()
    else:
        raise SystemExit("unknown geo id: %s" % pid)
    sys.stdout.reconfigure(encoding="utf-8")
    sys.stdout.write(_text_of(pieces))


def _emit_text(pid, override=None):
    """在干净子进程里取该版型的 pieces 规范 JSON 文本。"""
    env = os.environ.copy()
    env.pop("HANFU_PARAMS", None)
    env["PYTHONUTF8"] = "1"
    env["PYTHONIOENCODING"] = "utf-8"
    env["HANFU_GEO_OVERRIDE"] = json.dumps(override or {}, ensure_ascii=False)
    if pid == "shiyanshuling" and override:
        env["HANFU_PARAMS"] = json.dumps(override, ensure_ascii=False)
    r = subprocess.run([sys.executable, os.path.abspath(__file__), "_worker", pid],
                       env=env, capture_output=True, timeout=180)
    if r.returncode != 0:
        err = r.stderr.decode("utf-8", "replace").strip()
        raise RuntimeError("worker failed: %s: %s" % (pid, err[-1000:]))
    # Windows 的文本 stdout 会把 \n 变成 \r\n；统一成 LF，金样才跨平台一致。
    return r.stdout.decode("utf-8").replace("\r\n", "\n")


def _knobs_by_id():
    with open(REG, encoding="utf-8") as fh:
        reg = json.load(fh)
    by = {}
    for spec in reg.get("patterns") or []:
        if spec.get("id") in GEO_IDS:
            by[spec["id"]] = list(spec.get("knobs") or [])
    missing = [x for x in GEO_IDS if x not in by]
    if missing:
        raise SystemExit("patterns.json 缺少 geo 版型: %s" % missing)
    return by


def _sha(text):
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def _write_golden_set(outdir):
    """给四个 id 写 <id>.json 与 INDEX.json 到 outdir。返回 index dict。"""
    os.makedirs(outdir, exist_ok=True)
    items = []
    for pid in GEO_IDS:
        text = _emit_text(pid)
        fn = pid + ".json"
        with open(os.path.join(outdir, fn), "w", encoding="utf-8", newline="\n") as fh:
            fh.write(text)
        try:
            n = len(json.loads(text))
        except Exception:
            n = -1
        items.append(dict(id=pid, file=fn, sha256=_sha(text), bytes=len(text.encode("utf-8")),
                          pieces=n))
    idx = dict(schema="hanfu-golden/geo@1",
               note="由 tools/check_geo.py --update-golden 生成；只有确认几何改动的意图时才更新。",
               items=items)
    with open(os.path.join(outdir, "INDEX.json"), "w", encoding="utf-8", newline="\n") as fh:
        json.dump(idx, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    return idx


def check_golden():
    try:
        with open(INDEX, encoding="utf-8") as fh:
            idx = json.load(fh)
    except Exception as e:
        print("FAIL: 读不到 %s: %s" % (INDEX, e))
        return 1
    by = {x["id"]: x for x in idx.get("items") or []}
    fails = 0
    for pid in GEO_IDS:
        item = by.get(pid)
        if not item:
            print("FAIL golden %s: INDEX.json 无此项" % pid)
            fails += 1
            continue
        try:
            with open(os.path.join(GOLDEN_DIR, item["file"]), encoding="utf-8") as fh:
                old = fh.read()
            if _sha(old) != item.get("sha256"):
                print("FAIL golden %s: 金样文件 sha256 与 INDEX 不符" % pid)
                fails += 1
                continue
            new = _emit_text(pid)
            if new != old:
                oldl = old.splitlines()
                newl = new.splitlines()
                at = next((i for i, (a, b) in enumerate(zip(oldl, newl)) if a != b),
                          min(len(oldl), len(newl)))
                print("FAIL golden %s: 与金样不同（第 %d 行）" % (pid, at + 1))
                fails += 1
            else:
                print("PASS golden %-16s %5d bytes  %s" % (pid, len(new.encode("utf-8")),
                                                      _sha(new)[:16]))
        except Exception as e:
            print("FAIL golden %s: %s" % (pid, str(e).splitlines()[-1][:300]))
            fails += 1
    print("golden: %s（%d/%d）" % ("OK" if not fails else "FAIL", len(GEO_IDS) - fails, len(GEO_IDS)))
    return 1 if fails else 0


def _basic_check(pid, text):
    """边界扫档的最小判据：有 pieces、每片有 name/cmds、数字有限。"""
    data = json.loads(text)
    if not isinstance(data, list) or not data:
        raise ValueError("pieces 为空")
    for i, p in enumerate(data):
        if not isinstance(p, dict) or not isinstance(p.get("name"), str) or not isinstance(p.get("cmds"), list):
            raise ValueError("pieces[%d] 缺 name/cmds" % i)
    return len(data)


def check_sweep():
    knobs = _knobs_by_id()
    t0 = time.time()
    total = ok = fails = 0
    fail_rows = []
    for pid in GEO_IDS:
        for k in knobs[pid]:
            for end in ("min", "max"):
                v = k.get(end)
                if v is None:
                    continue
                total += 1
                try:
                    text = _emit_text(pid, {k["key"]: v})
                    _basic_check(pid, text)
                    ok += 1
                except Exception as e:
                    fails += 1
                    row = "%s %s=%s: %s" % (pid, k["key"], v,
                                            str(e).replace("\n", " ")[-300:])
                    fail_rows.append(row)
                    print("FAIL sweep " + row)
    print("sweep: %d/%d 通过（%d 旋钮 × 2 端点），%.1fs" % (ok, total, sum(len(knobs[x]) for x in GEO_IDS), time.time() - t0))
    if fails:
        print("sweep FAIL %d:" % fails)
        for r in fail_rows[:50]:
            print("  " + r)
    return 1 if fails else 0


def main(argv=None):
    if argv is None:
        argv = sys.argv[1:]
    if argv and argv[0] == "_worker":
        _worker(argv[1])
        return 0
    ap = argparse.ArgumentParser(description="L2 geo.py：金样快照 + 旋钮边界扫档")
    ap.add_argument("--golden", action="store_true", help="只比金样")
    ap.add_argument("--sweep", action="store_true", help="只扫旋钮边界")
    ap.add_argument("--update-golden", action="store_true", help="重建 tools/golden/geo（确认几何改动后）")
    a = ap.parse_args(argv)
    if a.update_golden:
        idx = _write_golden_set(GOLDEN_DIR)
        print("updated golden: %d 个（%s）" % (len(idx["items"]), GOLDEN_DIR))
        return 0
    rc = 0
    if not a.sweep:
        rc = check_golden() or rc
    if not a.golden:
        rc = check_sweep() or rc
    return rc


if __name__ == "__main__":
    sys.exit(main())
