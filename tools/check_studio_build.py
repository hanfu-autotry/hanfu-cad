# -*- coding: utf-8 -*-
"""验证 dist/hanfu-studio.exe 与当前 hanfu-studio 源码一致。

两件事：
  1. dist/hanfu-studio.build.json 的 source_hash == 当前 SOURCE_FILES 的 hash
     （build_exe.py 打包成功时写；hash 变了 = exe 落后于源码，需重打）。
  2. 实际跑 exe 的 --check-handoff；读它刚写出的 interface JSON，
     必须带 L1 的 job / result 两个顶层字段，且互相对得上。

用法（仓库根；正常机器，无需特殊环境）：
    python tools/check_studio_build.py
返回 0 通过；1 失败。
"""
import glob
import hashlib
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
STUDIO = os.path.join(ROOT, "hanfu-studio")
EXE = os.path.join(STUDIO, "dist", "hanfu-studio.exe")
MANIFEST = os.path.join(STUDIO, "dist", "hanfu-studio.build.json")
HANDOFF = os.path.join(STUDIO, "out", "handoff_check.txt")
SOURCE_FILES = ("studio.py", "svgview.py", "adapters.py", "layout_dxf.py", "dxf_io.py", "gates.py", "patterns.json", "config.json")


def source_hash():
    h = hashlib.sha256()
    for name in SOURCE_FILES:
        h.update(name.encode("utf-8") + b"\0")
        with open(os.path.join(STUDIO, name), "rb") as fh:
            h.update(fh.read())
        h.update(b"\0")
    return h.hexdigest()


def main():
    errs = []
    if not os.path.isfile(EXE):
        print("FAIL: 缺 exe: %s" % EXE)
        return 1
    try:
        with open(MANIFEST, encoding="utf-8") as fh:
            man = json.load(fh)
    except Exception as e:
        print("FAIL: 读不到构建清单 %s: %s" % (MANIFEST, e))
        print("      （旧 exe 没有清单＝来源不可追溯；重跑 hanfu-studio/build_exe.py 会写）")
        print("FAIL: exe 与源码一致性未通过")
        return 1
    cur = source_hash()
    if tuple(man.get("files") or ()) != SOURCE_FILES:
        print("FAIL: manifest.files 与当前 SOURCE_FILES 不一致")
        errs.append("manifest.files")
    if man.get("source_hash") != cur:
        print("FAIL: exe 落后于源码（manifest=%s… ≠ now=%s…）" % (str(man.get("source_hash"))[:16], cur[:16]))
        errs.append("source_hash")
    else:
        print("PASS: build manifest source_hash == 当前源码（%s…，git %s，build %s）"
              % (cur[:16], man.get("git_head") or "-", man.get("built_at") or "-"))

    # 真跑 exe 的 --check-handoff（它也会顺带写 out/handoff_check.txt）
    before = set(glob.glob(os.path.join(STUDIO, "out", "interface", "interface_*.json")))
    try:
        r = subprocess.run([EXE, "--check-handoff"], cwd=STUDIO, timeout=180,
                           capture_output=True)
        if r.returncode != 0:
            errs.append("check-handoff rc=%s" % r.returncode)
            print("FAIL: exe --check-handoff 返回 %s: %s"
                  % (r.returncode, (r.stderr or b"").decode("utf-8", "replace")[-400:]))
    except Exception as e:
        errs.append("check-handoff exception")
        print("FAIL: exe --check-handoff 没法跑: %s" % e)

    path = None
    try:
        with open(HANDOFF, encoding="utf-8") as fh:
            line = fh.readline().strip()
        if line.startswith("OK "):
            path = line[3:].strip()
        else:
            errs.append("handoff_check not OK")
            print("FAIL: handoff_check.txt = %r" % line[:200])
    except Exception as e:
        errs.append("handoff_check missing")
        print("FAIL: 读不到 %s: %s" % (HANDOFF, e))

    if path:
        try:
            after = set(glob.glob(os.path.join(STUDIO, "out", "interface", "interface_*.json")))
            if path not in after and after - before:
                path = sorted(after - before)[-1]
            with open(path, encoding="utf-8") as fh:
                d = json.load(fh)
            missing = [k for k in ("job", "result") if not isinstance(d.get(k), dict)]
            if missing:
                errs.append("job/result missing")
                print("FAIL: exe 写出的接口 JSON 缺字段 %s：%s" % (missing, os.path.basename(path)))
                print("      => 这是 L1 之前的旧 exe，需用 build_exe.py 重打。")
            else:
                j, res = d["job"], d["result"]
                if j.get("id") != res.get("job_id") or j.get("state") != "exported":
                    errs.append("job/result mismatch")
                    print("FAIL: job/result 对不上: job.id=%r result.job_id=%r state=%r"
                          % (j.get("id"), res.get("job_id"), j.get("state")))
                else:
                    print("PASS: exe --check-handoff → %s 带 job/result（id=%s, state=exported）"
                          % (os.path.basename(path), j.get("id")))
        except Exception as e:
            errs.append("interface parse")
            print("FAIL: 接口 JSON 读取/解析失败: %s" % e)

    if errs:
        print("FAIL: studio build check (%s)" % ", ".join(errs))
        return 1
    print("OK: studio build exe ↔ source consistent; --check-handoff job/result OK")
    return 0


if __name__ == "__main__":
    sys.exit(main())
