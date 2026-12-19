# -*- coding: utf-8 -*-
"""打包成 exe（必须在**带 tkinter 的**解释器上跑）。

本机可用的那个：~/.dsh/dsh-runtimes/dsh-primary-runtime/dependencies/python/python.exe

    "<上面那个python>" build_exe.py
"""
import hashlib
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))

# exe 的「源码指纹」：build_exe.py 写进 dist/hanfu-studio.build.json，
# tools/check_studio_build.py 对照当前源码 / 并用 --check-handoff 验新字段。
SOURCE_FILES = ("studio.py", "svgview.py", "adapters.py", "layout_dxf.py", "dxf_io.py", "gates.py", "patterns.json", "config.json")


def source_hash():
    h = hashlib.sha256()
    for name in SOURCE_FILES:
        h.update(name.encode("utf-8") + b"\0")
        with open(os.path.join(HERE, name), "rb") as fh:
            h.update(fh.read())
        h.update(b"\0")
    return h.hexdigest()


def write_manifest():
    try:
        head = subprocess.run(["git", "-C", os.path.dirname(HERE), "rev-parse", "--short", "HEAD"],
                              capture_output=True, text=True, timeout=15).stdout.strip()
    except Exception:
        head = ""
    rec = dict(schema="hanfu-studio/build@1", built_at=time.strftime("%Y-%m-%d %H:%M:%S"),
               source_hash=source_hash(), files=list(SOURCE_FILES), git_head=head)
    path = os.path.join(HERE, "dist", "hanfu-studio.build.json")
    with open(path, "w", encoding="utf-8") as fh:
        json.dump(rec, fh, ensure_ascii=False, indent=1)
        fh.write("\n")
    return path


def main():
    args = [
        sys.executable, "-m", "PyInstaller",
        "--noconfirm", "--clean", "--onefile", "--windowed",
        "--name", "hanfu-studio",
        "--add-data", os.path.join(HERE, "patterns.json") + os.pathsep + ".",
        "--add-data", os.path.join(HERE, "config.json") + os.pathsep + ".",
        "--hidden-import", "gates",
        "--add-data", os.path.join(HERE, "layout_dxf.py") + os.pathsep + ".",
        "--add-data", os.path.join(HERE, "dxf_io.py") + os.pathsep + ".",
        os.path.join(HERE, "studio.py"),
    ]
    print(" ".join(args))
    # 先语法检查：PyInstaller 遇到语法错只会留一个旧 exe，很容易误判成"打包成功"
    import py_compile
    for src in ("studio.py", "svgview.py", "adapters.py", "layout_dxf.py", "dxf_io.py"):
        py_compile.compile(os.path.join(HERE, src), doraise=True)
    print("语法检查通过")
    r = subprocess.run(args, cwd=HERE)
    exe = os.path.join(HERE, "dist", "hanfu-studio.exe")
    if r.returncode != 0:
        print("!! 打包失败（PyInstaller 返回 %d）——现有 exe 可能是旧的，别当成新包" % r.returncode)
        return r.returncode
    if not os.path.exists(exe):
        print("!! 打包结束但没有产物：", exe)
        return 2
    print("产物：%s（%.1f MB）" % (exe, os.path.getsize(exe) / 1048576.0))
    try:
        print("构建清单：%s" % write_manifest())
    except Exception as e:
        print("!! 构建清单写入失败：%s" % e)
        return 3
    return 0


# ── 随包运行时：dist/runtime/（换台电脑不装 Python 也能出图）──────────
def stage_runtime():
    tool = os.path.join(HERE, "tools", "stage_runtime.py")
    if not os.path.exists(tool):
        print("!! 缺 tools/stage_runtime.py，跳过随包运行时")
        return False
    print("-- 准备随包运行时 --")
    r = subprocess.run([sys.executable, tool], capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    print((r.stdout or "") + (r.stderr or ""))
    return r.returncode == 0


if __name__ == "__main__":
    ok = main()
    if ok == 0:
        stage_runtime()
    sys.exit(ok)
