# -*- coding: utf-8 -*-
"""把 pattern_kit 出的 SVG 转成黑白线稿（口径：白底纯墨、不填色、按线型分层）。

用法：
    import mono
    mono.to_mono(svg_path)                  # 原地转换
    mono.to_mono(svg_path, legend=((旧, 新),))  # 顺带改图例文字

映射（色 → 线型）：内襟长虚线、后片点线、衣身轮廓细实线、领子加粗、刀口/记号实线。
"""
import re

INK = "#1a1a1a"

# 颜色: (线型, 线宽增量)
RULES = {
    "#7f96ab": ("18 8", 0.0),    # 内襟：长虚线
    "#8a8a8a": ("3 5", 0.0),     # 后片：点线
    "#c9c9c9": (None, -0.7),     # 衣身轮廓：细实线
    "#d97706": (None, 0.8),      # 领子/对折：加粗
    "#1f5fa8": ("10 6", 0.0),    # 净样/记号：中虚线
    "#c0392b": (None, 0.0),      # 刀口
    "#1e7a4a": (None, 0.0),      # 直丝
}

_EL = re.compile(r'<(path|rect|line|polygon|polyline|circle|ellipse)\b[^>]*?/>')
_G = re.compile(r'<g\b[^>]*>')


def _remap(el, is_group=False):
    sm = re.search(r'stroke="(#[0-9a-fA-F]{6})"', el)
    if sm:
        c = sm.group(1).lower()
        dash, dw = RULES.get(c, (None, 0.0))
        el = el.replace(sm.group(0), 'stroke="%s"' % INK)
        if dash and "stroke-dasharray" not in el:
            el = el[:-1] + ' stroke-dasharray="%s">' % dash if is_group else el.replace("/>", ' stroke-dasharray="%s"/>' % dash)
        if dw:
            wm = re.search(r'stroke-width="([\d.]+)"', el)
            if wm:
                el = el.replace(wm.group(0), 'stroke-width="%.1f"' % (float(wm.group(1)) + dw))
    fm = re.search(r'fill="(#[0-9a-fA-F]{6})"', el)
    if fm and fm.group(1).lower() != "#ffffff":
        el = el.replace(fm.group(0), 'fill="none"')
    return el


def to_mono(path, legend=None, keep_white_rect=True):
    s = open(path, encoding="utf-8").read()
    s = _G.sub(lambda m: _remap(m.group(0), True), s)
    s = _EL.sub(lambda m: _remap(m.group(0), False), s)
    s = re.sub(r'(<text[^>]*?)fill="#[0-9a-fA-F]{6}"', r'\1fill="%s"' % INK, s)
    if legend:
        for a, b in legend:
            s = s.replace(a, b)
    open(path, "w", encoding="utf-8").write(s)
    return path
