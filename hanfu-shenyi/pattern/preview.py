# -*- coding: utf-8 -*-
"""SVG → PNG 预览（Edge 无头；临时 HTML 只在本目录，用完即删）

用法：
  python preview.py <src.svg> <out.png> [--scale 0.62]
"""
import argparse, os, re, subprocess, tempfile, uuid

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)


def render(svg, png, scale=1.0):
    src = open(svg, encoding="utf-8").read()
    src = re.sub(r"<\?xml.*?\?>", "", src, flags=re.S).strip()
    # viewBox 允许非零原点（如分层图的 y0=shift）：宽高取后两个数，原点交给 SVG 自己取景。
    vb = re.search(r'viewBox="\s*(-?[\d.]+)\s+(-?[\d.]+)\s+([\d.]+)\s+([\d.]+)\s*"', src)
    if not vb:
        raise ValueError("SVG 没有 viewBox")
    W, H = int(float(vb.group(3)) * scale), int(float(vb.group(4)) * scale)
    src = re.sub(r'\swidth="[\d.]+mm"\sheight="[\d.]+mm"',
                 ' width="%d" height="%d"' % (W, H), src, count=1)
    tmp = os.path.join(tempfile.gettempdir(),
                       "_preview_%d_%s.html" % (os.getpid(), uuid.uuid4().hex[:8]))
    open(tmp, "w", encoding="utf-8").write(
        '<!doctype html><meta charset="utf-8">'
        '<style>html,body{margin:0;padding:0;background:#fff}svg{display:block}</style>' + src)
    # ★ 先渲到临时文件，成功才替换目标：截图失败时**不许动旧图**
    #   （旧版是先 os.remove(png) 再截图，Edge 无头在本机产不出文件时会把交付图吃掉）
    tmp_png = "%s.%d.tmp.png" % (png, os.getpid())
    _prof = os.path.join(tempfile.gettempdir(), "hanfu_edge_profile")   # 独立 profile；放系统临时目录，别把 Cookies 留在仓里
    subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                    "--user-data-dir=" + _prof,
                    "--default-background-color=FFFFFFFF",
                    "--screenshot=" + os.path.abspath(tmp_png),
                    "--window-size=%d,%d" % (W, H),
                    "file:///" + tmp.replace("\\", "/")],
                   check=True, capture_output=True, timeout=180)
    try:
        os.remove(tmp)
    except OSError:
        pass
    ok = os.path.exists(tmp_png)
    if ok:
        # Edge headless 截图高度会带 6~7% 误差（标题栏/边距）→ 强制按 viewBox 比例重采样
        try:
            from PIL import Image
            # ★ 2026-12-08 修：PIL 是懒加载，Image.open 的句柄不关就 os.replace 不了
            #   （Windows 会报 WinError 32，截图已出却替换失败、留下 *.tmp.png）。
            #   改成 with，句柄在 replace 之前一定关掉；重采样在内存里做完再落盘。
            with Image.open(tmp_png) as _im0:
                _im = _im0.resize((W, H), Image.LANCZOS) if _im0.size != (W, H) else None
            if _im is not None:
                _im.save(tmp_png)
        except Exception as e:
            print("  重采样跳过：", e)
        os.replace(tmp_png, png)
    print("  %s %-28s %dx%d" % ("✓" if ok else "✗（旧图保留）",
                                os.path.basename(png), W, H))
    return ok


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("svg")
    ap.add_argument("png")
    ap.add_argument("--scale", type=float, default=0.62)
    a = ap.parse_args()
    render(a.svg, a.png, a.scale)


if __name__ == "__main__":
    main()
