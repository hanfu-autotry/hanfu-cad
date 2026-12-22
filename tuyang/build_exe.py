# -*- coding: utf-8 -*-
"""打包 tuyang.exe（PyInstaller 单文件窗口程序；用带 Tk 的 Python 跑）。

用法（tk python）：python tuyang/build_exe.py
"""
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))


def main():
    dist = os.path.join(HERE, "dist")
    work = os.path.join(HERE, "build")
    args = [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean",
            "--onefile", "--windowed", "--name", "tuyang",
            "--paths", HERE,
            "--distpath", dist, "--workpath", work, "--specpath", work,
            os.path.join(HERE, "tuyang.py")]
    print("run:", " ".join(args))
    cp = subprocess.run(args)
    if cp.returncode != 0:
        raise SystemExit("PyInstaller 失败 rc=%s" % cp.returncode)
    exe = os.path.join(dist, "tuyang.exe")
    if not os.path.exists(exe):
        raise SystemExit("没产出 exe：%s" % exe)
    print("wrote", exe, "(%d bytes)" % os.path.getsize(exe))


if __name__ == "__main__":
    main()
