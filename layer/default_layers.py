# -*- coding: utf-8 -*-
"""默认系列分层图共用：把平铺线稿包成带层色/图例/说明的面板。"""
from __future__ import annotations
import re
from xml.sax.saxutils import escape
from layerlib import fills_svg, legend_svg

INK = "#1a1a1a"

def inject_fills(svg: str, fills: str) -> str:
    marker = '<rect width="100%" height="100%" fill="#ffffff"/>'
    if svg.count(marker) != 1:
        raise ValueError("平铺线稿底色 rect 定位失败")
    return svg.replace(marker, marker + "\n" + fills, 1)

def set_canvas(svg: str, width: float, height: float, viewbox: str | None = None) -> str:
    vb = viewbox or ("0 0 %g %g" % (width, height))
    tag = '<svg xmlns="http://www.w3.org/2000/svg" width="%gmm" height="%gmm" viewBox="%s">' % (width, height, vb)
    new, n = re.subn(r'<svg\b[^>]*>', tag, svg, count=1)
    if n != 1:
        raise ValueError("SVG 根标签定位失败")
    return new

def replace_text(svg: str, old: str, new: str) -> str:
    return svg.replace(old, new)

def overlay(svg: str, labels: list, layers: list, notes: list, legend_y: float,
            legacy_x: float = 150.0, fs: int = 28, gap: int = 46,
            sw: int = 46, sh: int = 30, note_gap: int = 46) -> str:
    """labels=[(page_x,page_y,text,color)]；notes 每项一行字符串。"""
    rows = [(l.color, escape(l.name), escape(d)) for l, d in layers]
    out = []
    if labels:
        out.append('<g id="LAYER_NAMES" font-family="sans-serif" font-weight="600" paint-order="stroke" stroke="#ffffff" stroke-width="8" stroke-linejoin="round">')
        for px, py, txt, col in labels:
            out.append('  <text x="%.1f" y="%.1f" font-size="56" text-anchor="middle" fill="%s">%s</text>' % (px, py, col, escape(txt)))
        out.append('</g>')
    leg, leg_end = legend_svg(rows, legacy_x, legend_y, size=fs, gap=gap, sw=sw, sh=sh)
    out.append(leg)
    ny = leg_end + 24.0
    out.append('<g id="LAYER_NOTES" font-family="sans-serif" font-size="%d" fill="#111111">' % fs)
    for i, t in enumerate(notes):
        out.append('  <text x="%.1f" y="%.1f">%s</text>' % (legacy_x, ny + i * note_gap, escape(t)))
    out.append('</g>')
    body = "\n".join(out)
    return svg.replace("</svg>", body + "\n</svg>", 1)

def write_and_png(svg_path, no_png: bool, preview_py, width: float, target_px: float = 1720.0):
    import subprocess, sys
    from pathlib import Path
    print("wrote", svg_path, "(%d chars)" % len(Path(svg_path).read_text(encoding='utf-8')))
    if no_png:
        return
    png = Path(svg_path).with_suffix('.png')
    scale = target_px / float(width)
    cp = subprocess.run([sys.executable, str(preview_py), str(svg_path), str(png), "--scale", "%.6f" % scale],
                        stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8", errors="replace")
    if cp.returncode != 0:
        raise SystemExit("PNG 渲染失败：\n" + (cp.stderr or cp.stdout)[-1200:])
    print("wrote", png, "(%d bytes)" % png.stat().st_size)
