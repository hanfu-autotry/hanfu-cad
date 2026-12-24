#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""试验竖领浅交襟 · 默认系列分层图（后片灰→后领条段最深绿→内襟浅蓝→内襟续衽深蓝→内襟领条/缘边较深绿→外襟浅红→外襟续衽深红→外襟领条/缘边浅绿）。"""
from __future__ import annotations
import argparse, json, math, os, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PATTERN = ROOT / "shiyan-shuling" / "pattern"
sys.path.insert(0, str(PATTERN))
sys.path.insert(0, str(HERE))

from shapely.geometry import Polygon, box
from shapely.ops import unary_union
from shapely.affinity import scale as _scale
from layerlib import LayerPaint, COLORS, fills_svg
import default_layers as DL
import geo, sheet, step4

DESC = {
    "back": "最底（灰）· 后片两半（后半）· 背面，只在领口/开口露出",
    "collar_back": "最深绿 · 后片领条段（随后片放最底）",
    "inner": "浅蓝 · 左半·前半（内襟原生）",
    "inner_xuren": "较深蓝 · 内襟续衽（随内襟，被外襟压）",
    "collar_inner": "较深绿 · 内襟领条段＋内襟门襟缘边（随内襟，被外襟压）",
    "outer": "浅红 · 右半·前半（外襟原生）",
    "outer_xuren": "较深红 · 外襟续衽（随外襟）",
    "collar_outer": "浅绿 · 外襟领条段＋外襟门襟缘边（随外襟，压内襟）",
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

def _raw_flat():
    with tempfile.TemporaryDirectory(prefix="hanfu-shiyan-flat-") as td:
        path = Path(td) / "flat.svg"
        env = os.environ.copy()
        env["HANFU_FLAT_OUT"] = str(path)
        env["PYTHONUTF8"] = "1"
        cp = subprocess.run([sys.executable, str(PATTERN / "flat_only.py")], cwd=str(PATTERN), env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            encoding="utf-8", errors="replace")
        if cp.returncode != 0 or not path.exists():
            raise SystemExit("竖领浅交襟 flat_only 生成失败：\n" + (cp.stderr or cp.stdout)[-1200:])
        return path.read_text(encoding="utf-8")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-png", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    # 后片整片轮廓（整件正视图外轮廓）
    half = sheet.sample(geo.back_piece()["cmds"], 32)
    whole = half + list(reversed([(-x, y) for x, y in half]))
    back = Polygon(whole).buffer(0)
    L = max(y for _, y in whole)
    ymin = min(y for _, y in whole)
    BIG = 20000.0
    # 右半外轮廓；挖去新领口右半碗形开口（暴露后片）
    right_body = back.intersection(box(0.0, ymin - 10.0, BIG, L + 10.0)).buffer(0)
    arc = [tuple(q) for q in step4.LEFT["samples"]]  # 右前领口弧：P1'(95,L) → P2(0, 720.75) 附近
    if abs(arc[0][0]) < abs(arc[-1][0]):
        arc.reverse()
    hole_r = Polygon(arc + [(0.0, L)]).buffer(0)
    outer_body = right_body.difference(hole_r).buffer(0)
    inner_body = _scale(outer_body, xfact=-1.0, yfact=1.0, origin=(0.0, 0.0))
    # 2026-12-19 用户改：续衽深色（外深红/内深蓝）；领条＋门襟缘边三档绿。
    xu = geo.xuren_piece()
    if xu is not None:
        outer_xuren = _cmds_poly(xu[0]["cmds"], 48)   # 续衽（x<0，外襟越中）
        inner_xuren = _cmds_poly(xu[1]["cmds"], 48)   # 镜像续衽（x>0，内襟）
    else:
        outer_xuren = inner_xuren = None
    # 领子填色三块（2026-12-24 用户改：只改填色区域，不改 geo/flat_only 线条）：
    #   内襟领条（较深绿）＝A→左领口弧→B→C→E→A（末端 E→A）；
    #   外襟领条（浅绿）＝A→右领口弧→G→F→D→A（末端 D→A）；
    #   即两块前领条的内侧端点 D/E 对调；B–G–F–C 的后片领条段（最深绿）不动。
    _rg = geo.collar_regions()["regions"]
    _cp = geo.collar_points()
    _Dpt, _Ept = list(_cp["B"]), list(_cp["Bp"])
    _rin = json.loads(json.dumps(_rg[0]["cmds"]))
    _rout = json.loads(json.dumps(_rg[2]["cmds"]))
    assert math.dist(_rin[-3][1], _Dpt) < 1e-9 and math.dist(_rout[-3][1], _Ept) < 1e-9
    _rin[-3][1] = list(_Ept)        # 内襟填色末端：D→A 改为 E→A
    _rout[-3][1] = list(_Dpt)       # 外襟填色末端：E→A 改为 D→A
    collar_inner = _cmds_poly(_rin, 48)
    collar_back = _cmds_poly(_rg[1]["cmds"], 48)
    collar_outer = _cmds_poly(_rout, 48)
    # 门襟缘边（贴着门襟边、向外翻折的那条）：按 flat_only 同款几何围出
    _w = float(geo.knob("PLACKET_W"))
    _fa = geo.placket_facing_arc(_w)
    _p2 = (0.0, float(geo.V[1] - 49.25))
    _jx = -abs(float(geo.lap_end()[0])); _jy = float(geo.lap_end()[1])
    _jj = (_jx, _jy)
    _dx, _dy = _jj[0] - _p2[0], _jj[1] - _p2[1]
    _ln = (math.hypot(_dx, _dy) or 1.0)
    _nx, _ny = -_dy / _ln, _dx / _ln
    _ref = -1.0 if abs(_jj[0]) < 1e-9 else _jj[0]
    if _nx * _ref < 0:
        _nx, _ny = -_nx, -_ny
    _b2 = (_jj[0] + _nx * _w, _jj[1] + _ny * _w)
    if _fa is not None:
        _gar = [tuple(q) for q in _fa["garment"]]
        placket_inner = Polygon(_gar + [_b2, _jj]).buffer(0)
    else:
        _a2 = (_p2[0] + _nx * _w, _p2[1] + _ny * _w)
        placket_inner = Polygon([_p2, _jj, _b2, _a2]).buffer(0)
    placket_outer = _scale(placket_inner, xfact=-1.0, yfact=1.0, origin=(0.0, 0.0))
    inner_shapes = [inner_body, collar_inner, placket_inner]
    outer_shapes = [outer_body, collar_outer, placket_outer]
    if xu is not None:
        inner_shapes.append(inner_xuren)
        outer_shapes.append(outer_xuren)
    layers = [
        LayerPaint("back", "后片", COLORS["back"], [back]),
        LayerPaint("collar_back", "后领条段", COLORS["collar_back"], [collar_back]),
        LayerPaint("inner", "内襟原生", COLORS["inner"], [inner_body]),
    ]
    if xu is not None:
        layers.append(LayerPaint("inner_xuren", "内襟续衽", COLORS["inner_xuren"], [inner_xuren]))
    layers += [
        LayerPaint("collar_inner", "内襟领条/缘边", COLORS["collar_inner"], [collar_inner, placket_inner]),
        LayerPaint("outer", "外襟原生", COLORS["outer"], [outer_body]),
    ]
    if xu is not None:
        layers.append(LayerPaint("outer_xuren", "外襟续衽", COLORS["outer_xuren"], [outer_xuren]))
    layers.append(LayerPaint("collar_outer", "外襟领条/缘边", COLORS["collar_outer"], [collar_outer, placket_outer]))
    inner = inner_body
    outer = outer_body
    OX, OY = 1100.0, 1120.0
    def to_page(x, y):
        return (OX + x, OY - y)
    raw = _raw_flat()
    raw = DL.inject_fills(raw, fills_svg(layers, to_page))
    raw = DL.replace_text(raw, "试验竖领浅交襟 · 成衣平铺（带领）", "试验竖领浅交襟 · 分层图（成衣平铺 · 净版）")
    W = 2200.0
    raw = DL.set_canvas(raw, W, 2450.0)
    labels = []
    for g, txt, col in ((inner.difference(outer), "内襟", "#154b86"), (outer, "外襟", "#8c2c22")):
        c = g.centroid
        if not g.covers(c):
            c = g.representative_point()
        px, py = to_page(c.x, c.y)
        labels.append((px, py + 20.0, txt, col))
    has_x = xu is not None
    if has_x:
        xur_line = "续衽：外襟续衽较深红（越中，压蓝），内襟续衽较深蓝（镜像）；两片各随所在襟。"
    else:
        xur_line = "续衽量＝0：本版无续衽越中（左/右前襟各半，不相压）。"
    notes = [
        "层序（下→上）：后片（灰）→ 后领条段（最深绿）→ 内襟原生（浅蓝）→ [内襟续衽较深蓝] → 内襟领条/缘边（较深绿）→",
        "外襟原生（浅红）→ [外襟续衽较深红] → 外襟领条/缘边（浅绿）；方括号＝有续衽时才有，上层盖住下层。",
        xur_line,
        "裁片映射：衣身右半（y<L）→外襟 ｜ 衣身左半（y<L）→内襟 ｜ 两半 y>L→后片 ｜ 续衽右/左→外襟/内襟 ｜ 门襟缘边随门襟。",
                "领条填色三块（前两片 D/E 端点对调）：后片段最深绿 B–G–F–C；内襟段较深绿 A→弧→B→C→E→A（末 EA）；外襟段浅绿 A→弧→G→F→D→A（末 DA）。",
        "门襟缘边随所在襟：内襟较深绿、外襟浅绿（不算独立层）；后片领条段仍最底，其余色块不动。",
        "线型：外露轮廓/外襟/前襟边/领圈/门襟缘边黑实线；内襟镜像、后片被遮线与中缝黑虚线。",
        "后片半宽 %g（全宽 %g）｜ 衣长 %g ｜ ARC_R %g ｜ 领条宽 %g ｜ 门襟缘边宽 %g mm。" % (
            max(x for x, _ in half), max(x for x, _ in half) * 2.0, L,
            float(geo.knob("ARC_R")), float(geo.knob("COLLAR_W")), float(geo.knob("PLACKET_W"))),
    ]
    rows = [(l, DESC[l.key]) for l in layers]
    raw = DL.overlay(raw, labels, rows, notes, legend_y=1600.0, legacy_x=120.0, fs=26, gap=44, sw=44, sh=30, note_gap=44)
    out = Path(a.out) if a.out else Path(os.environ.get("HANFU_LAYER_OUT") or (HERE / "竖领浅交襟_分层图.svg"))
    out.write_text(raw, encoding="utf-8")
    DL.write_and_png(out, a.no_png, ROOT / "hanfu-shenyi" / "pattern" / "preview.py", W)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())