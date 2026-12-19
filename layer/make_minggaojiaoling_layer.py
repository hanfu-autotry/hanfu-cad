#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""明制高交领 · 默认系列分层图（后片灰→后领段最深绿→内襟浅蓝→内襟续衽深蓝→内襟领缘段较深绿→外襟浅红→外襟续衽深红→外襟领缘段浅绿）。"""
from __future__ import annotations
import argparse, json, os, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PATTERN = ROOT / "ming-gaojiaoling" / "pattern"
sys.path.insert(0, str(PATTERN))
sys.path.insert(0, str(HERE))

from shapely.geometry import Polygon, box
from shapely.ops import unary_union
from shapely.affinity import scale as _scale
from layerlib import LayerPaint, COLORS, fills_svg
import default_layers as DL
import geo, flat

DESC = {
    "back": "最底（灰）· 后片两半（后半）· 被前襟盖住，只在开口露出",
    "collar_back": "最深绿 · 后领段（随后片放最底）",
    "inner": "浅蓝 · 左半·前半（内襟原生）",
    "inner_xuren": "较深蓝 · 内襟续衽（随内襟，被外襟压）",
    "collar_inner": "较深绿 · 内襟领缘段（随内襟，被外襟压）",
    "outer": "浅红 · 右半·前半（外襟原生）",
    "outer_xuren": "较深红 · 外襟续衽（随外襟）",
    "collar_outer": "浅绿 · 外襟领缘段（随外襟，压内襟）",
}

def _cmds_poly(cmds, n=48):
    pts, cur = [], None
    for c in cmds:
        k = c[0]
        if k in ("M", "L"):
            cur = (float(c[1][0]), float(c[1][1])); pts.append(cur)
        elif k == "C":
            p0, p1, p2, p3 = cur, tuple(c[1]), tuple(c[2]), tuple(c[3])
            for i in range(1, n + 1):
                t = i / float(n); mt = 1.0 - t
                pts.append((mt**3*p0[0]+3*mt*mt*t*p1[0]+3*mt*t*t*p2[0]+t**3*p3[0],
                            mt**3*p0[1]+3*mt*mt*t*p1[1]+3*mt*t*t*p2[1]+t**3*p3[1]))
            cur = p3
    return Polygon(pts).buffer(0)

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-png", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    raw_ov = os.environ.get("HANFU_PARAMS") or "{}"
    ov = json.loads(raw_ov) if raw_ov else {}
    case = dict(geo.CASE)
    case.update({k: float(v) for k, v in ov.items()})
    d = geo.derive(case)
    parts = geo.flat_parts(d)
    front, nei, xur, nei_xur, back = [_cmds_poly(p["cmds"], 48) for p in parts]
    back_full = unary_union([back, _scale(back, xfact=-1.0, yfact=1.0, origin=(0.0, 0.0))]).buffer(0)
    outer = unary_union([front, xur]).buffer(0)
    inner = unary_union([nei, nei_xur]).buffer(0)
    # 2026-12-19 用户口径（修正上一版 y=L 乱切）：沿 Pu–P、Pu–P_L 两条边把领缘条分成三块——
    #   外领 = A′A + A→P(内缘) + P→Pu + Pu→A′(外缘) 围成（左侧领带）
    #   后领 = Pu–P–P_L 三角（顶）
    #   内领 = 镜像外领（P_L–Pu–A′_R–A_R 一圈）
    band_cmds, cmband = flat.collar_band(d)
    ring = [tuple(c[1]) for c in band_cmds if c[0] in ("M", "L")]
    P_c = tuple(cmband["P"]); PL_c = (-P_c[0], P_c[1]); Pu_c = tuple(cmband["Pu"])
    def _ix(q):
        return min(range(len(ring)), key=lambda i: (ring[i][0]-q[0])**2 + (ring[i][1]-q[1])**2)
    iP, iPL, iPu = _ix(P_c), _ix(PL_c), _ix(Pu_c)
    collar_outer = Polygon(ring[:iP+1] + [Pu_c] + ring[iPu+1:]).buffer(0)
    collar_back = Polygon(ring[iP:iPL+1] + [Pu_c]).buffer(0)
    collar_inner = Polygon(ring[iPL:iPu+1]).buffer(0)
    assert collar_outer.is_valid and collar_back.is_valid and collar_inner.is_valid
    assert abs(collar_outer.area - collar_inner.area) < 0.1, (collar_outer.area, collar_inner.area)
    layers = [
        LayerPaint("back", "后片", COLORS["back"], [back_full]),
        LayerPaint("collar_back", "后领段", COLORS["collar_back"], [collar_back]),
        LayerPaint("inner", "内襟原生", COLORS["inner"], [nei]),
        LayerPaint("inner_xuren", "内襟续衽", COLORS["inner_xuren"], [nei_xur]),
        LayerPaint("collar_inner", "内襟领缘段", COLORS["collar_inner"], [collar_inner]),
        LayerPaint("outer", "外襟原生", COLORS["outer"], [front]),
        LayerPaint("outer_xuren", "外襟续衽", COLORS["outer_xuren"], [xur]),
        LayerPaint("collar_outer", "外襟领缘段", COLORS["collar_outer"], [collar_outer]),
    ]
    OX, OY = 1300.0, 1400.0
    def to_page(x, y):
        return (OX + x, OY - y)
    with tempfile.TemporaryDirectory(prefix="hanfu-ming-flat-") as td:
        raw_path = Path(td) / "flat.svg"
        flat.write(d, str(raw_path))
        raw = raw_path.read_text(encoding="utf-8")
    raw = DL.inject_fills(raw, fills_svg(layers, to_page))
    raw = DL.replace_text(raw, "明制高交领 · 成衣平铺（净版）", "明制高交领 · 分层图（成衣平铺 · 净版）")
    W = 2600.0
    raw = DL.set_canvas(raw, W, 2400.0, viewbox="0 -150 2600 2400")
    labels = []
    for g, txt, col in ((inner.difference(outer), "内襟", "#154b86"), (outer, "外襟", "#8c2c22")):
        c = g.centroid
        if not g.covers(c):
            c = g.representative_point()
        px, py = to_page(c.x, c.y)
        labels.append((px, py + 20.0, txt, col))
    L = float(d["L"])
    HALF = float(d["HALF"])
    notes = [
        "层序（下→上）：后片（灰）→ 后领段（最深绿）→ 内襟原生（浅蓝）→ 内襟续衽（较深蓝）→",
        "内襟领缘段（较深绿）→ 外襟原生（浅红）→ 外襟续衽（较深红）→ 外襟领缘段（浅绿）；上层盖住下层。",
        "裁片映射：衣身右半(y<L)→外襟 ｜ 衣身左半(y<L)→内襟 ｜ 两半(y>L)→后片 ｜ 续衽随襟 ｜ 领条不算独立层。",
        "续衽：外襟续衽深红（越中），内襟续衽深蓝（镜像），随各自襟层，不另裁片。",
        "领缘条三档绿：后领段最深绿（随后片放最底），内襟段较深绿（随内襟被压），外襟段浅绿（随外襟压内襟）；不算独立层。",
        "线型：外露轮廓、外襟边、领缘条黑实线；内襟/内襟续衽、后片及内部被遮线黑虚线。",
        "衣长 %g ｜ 平铺半宽 %g ｜ 领缘条一条带跨后中不断；绿领/深色续衽均随襟。" % (L, HALF),
    ]
    rows = [(l, DESC[l.key]) for l in layers]
    raw = DL.overlay(raw, labels, rows, notes, legend_y=1500.0, legacy_x=150.0, fs=30, gap=48, sw=48, sh=32, note_gap=46)
    out = Path(a.out) if a.out else Path(os.environ.get("HANFU_LAYER_OUT") or (HERE / "明制高交领_分层图.svg"))
    out.write_text(raw, encoding="utf-8")
    DL.write_and_png(out, a.no_png, ROOT / "hanfu-shenyi" / "pattern" / "preview.py", W)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())