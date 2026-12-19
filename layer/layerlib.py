# -*- coding: utf-8 -*-
"""通用「分层图」标注内核（古制先接；默认版型以后按同一接口接）。

约定（2026-12-18 用户定）：
  * 基础图＝现成的成衣平铺净版线稿（不是重新裁片，也不做布尔挖空）；
  * 分层＝在基础图下面按层次逐层铺上整片层色，**上层盖住下层** → 看到的就是最上层可见色；
  * 层名/颜色/图例/裁片映射文字＝标注；续衽、接襕（古制里）随各自襟；
  * 有续衽时用较深同色（内深蓝、外深红）；领子也用独立色（外襟领带浅绿／内襟领带较深绿／后领梯形最深绿），
    领子不算全局一层，它的各块依附所在襟的层（后领梯形随后片最底）。
  * 通用接口只吃「层次顺序（下→上）＋每层若干闭合多边形＋层名/颜色＋文字」，
    各版型只需自己给 layer spec / 几何来源（古制、默认的推层口径不同，分别接）。
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Iterable

# 层色：内/外襟的浅色、续衽的深色，以及领子的三种绿色（2026-12-18 用户定）
COLORS = {
    "inner": "#acc5df",       # 内襟原生（浅蓝，下面）
    "outer": "#e3b8ac",       # 外襟原生（浅红，上面）
    "back": "#c3c2bf",        # 后片（灰，最底）
    "inner_xuren": "#5c8fbc", # 内襟续衽（较深蓝，随内襟）
    "outer_xuren": "#b75b50", # 外襟续衽（较深红，随外襟）
    "collar_outer": "#cfe5b5",  # 外襟领带（浅绿）
    "collar_inner": "#93c17d",  # 内襟领带（较深绿）
    "collar_back": "#4f7f5c",   # 后领梯形（最深绿，随后片最底）
}


@dataclass
class LayerPaint:
    """一层=一个颜色+若干闭合多边形。顺序＝列表顺序（先画底，再画上）。"""
    key: str
    name: str
    color: str
    shapes: list[Any] = field(default_factory=list)   # shapely Polygon / MultiPolygon


def _iter_polygons(geom: Any) -> Iterable[Any]:
    """把 Polygon/MultiPolygon/GeometryCollection 拆成非空 Polygon 迭代器。"""
    if geom is None or geom.is_empty:
        return
    gt = geom.geom_type
    if gt == "Polygon":
        yield geom
    elif gt in ("MultiPolygon", "GeometryCollection"):
        for g in geom.geoms:
            yield from _iter_polygons(g)


def _ring_d(coords: Iterable[tuple[float, float]], to_page: Callable[[float, float], tuple[float, float]]) -> str:
    pts = list(coords)
    out = []
    for i, (x, y) in enumerate(pts):
        if i == len(pts) - 1 and (abs(pts[-1][0] - pts[0][0]) < 1e-9 and abs(pts[-1][1] - pts[0][1]) < 1e-9):
            break
        px, py = to_page(x, y)
        out.append("%.2f %.2f" % (px, py))
    return "M " + " L ".join(out) + " Z"


def path_d(geom: Any, to_page: Callable[[float, float], tuple[float, float]]) -> str:
    """shapely 几何 → SVG path d（支持多边形与洞）。坐标经 to_page 映射到页面。"""
    parts = []
    for p in _iter_polygons(geom):
        parts.append(_ring_d(p.exterior.coords, to_page))
        for hole in p.interiors:
            parts.append(_ring_d(hole.coords, to_page))
    return " ".join(parts)


def fills_svg(layers: list[LayerPaint], to_page: Callable[[float, float], tuple[float, float]], group_id: str = "LAYER_FILLS") -> str:
    """按 bottom→top 的 layers 顺序发整片色块（不做差集，上层自然盖住下层）。
    返回一个 <g> 串；调用方把它插在平铺线稿的 <g id="FLAT"> 之前。"""
    say = ['<g id="%s" stroke="none">' % group_id]
    for layer in layers:
        say.append('  <g id="LAYER_%s" fill="%s">' % (layer.key.upper(), layer.color))
        for geom in layer.shapes:
            d = path_d(geom, to_page)
            if d:
                say.append('    <path d="%s" fill-rule="evenodd"/>' % d)
        say.append('  </g>')
    say.append('</g>')
    return "\n".join(say)


def legend_svg(rows: list[tuple[str, str, str]], x: float, y: float, size: int = 30,
               gap: int = 56, sw: int = 46, sh: int = 30) -> tuple[str, float]:
    """色块图例（色块＋层名＋释义）。rows=[(color,name,desc)]；返回(svg, 结束y)。"""
    out = ['<g id="LAYER_LEGEND" font-family="sans-serif" font-size="%d" fill="#111111">' % size]
    for i, (color, name, desc) in enumerate(rows):
        yy = y + i * gap
        out.append('  <rect x="%.1f" y="%.1f" width="%d" height="%d" fill="%s" stroke="#111111" stroke-width="1.8"/>'
                   % (x, yy, sw, sh, color))
        # 纯文本（不用 tspan）：studio 的 SvgView 只读 ch.text，tspan 子节点会丢字。
        out.append('  <text x="%.1f" y="%.1f">%s　%s</text>'
                   % (x + sw + 12, yy + sh - 5, name, desc))
    out.append('</g>')
    return "\n".join(out), y + len(rows) * gap
