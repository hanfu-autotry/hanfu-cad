#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""唐圆领 · 默认系列分层图（后片灰→后领段最深绿→内襟浅蓝→内襟续衽深蓝→内襟领带段较深绿→外襟浅红→外襟续衽深红→外襟领带段浅绿）。"""
from __future__ import annotations
import argparse, json, os, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PATTERN = ROOT / "tang-yuanling" / "pattern"
sys.path.insert(0, str(PATTERN))
sys.path.insert(0, str(HERE))

from shapely.geometry import Polygon
from shapely.ops import unary_union
from shapely.affinity import scale as _scale
from layerlib import LayerPaint, COLORS, fills_svg
import default_layers as DL
import geo

DESC = {
    "back": "最底（灰）· 后片两半（后半）· 被前襟盖住，只在领口露出",
    "collar_back": "最深绿 · 后领段（随后片放最底）",
    "inner": "浅蓝 · 左半·前半（内襟原生）",
    "inner_xuren": "较深蓝 · 内襟续衽（随内襟，被外襟压）",
    "collar_inner": "较深绿 · 内襟领带段（随内襟，被外襟压）",
    "outer": "浅红 · 右半·前半（外襟原生）",
    "outer_xuren": "较深红 · 外襟续衽（随外襟）",
    "collar_outer": "浅绿 · 外襟领带段（随外襟，压内襟）",
}

def _cmds_poly(cmds, n=32):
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
    with tempfile.TemporaryDirectory(prefix="hanfu-tang-flat-") as td:
        path = Path(td) / "flat.svg"
        env = os.environ.copy()
        env["HANFU_FLAT_OUT"] = str(path)
        env["PYTHONUTF8"] = "1"
        cp = subprocess.run([sys.executable, str(PATTERN / "step5.py")], cwd=str(PATTERN), env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            encoding="utf-8", errors="replace")
        if cp.returncode != 0 or not path.exists():
            raise SystemExit("唐圆领 step5 平铺生成失败：\n" + (cp.stderr or cp.stdout)[-1200:])
        return path.read_text(encoding="utf-8")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-png", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    ov = json.loads(os.environ.get("HANFU_PARAMS") or "{}")
    case = dict(geo.CASE)
    case.update({k: float(v) for k, v in ov.items()})
    d = geo.derive(case)
    front = _cmds_poly(geo.front_body_cmds(d, 32))
    xuren = Polygon([tuple(q) for q in geo.xuren_data(d)["outline"]]).buffer(0)
    # 2026-12-19 用户改：领带三档绿、续衽深色。领子路线共三段（full_collar_data）：
    #   ① 外襟前领段 P′→P ／ ② 后领段 P→后片→P′ ／ ③ 内襟前领段（与①平面重合，按层叠序内先外后）
    D = geo.full_collar_data(d)
    def _collar_seg(no):
        idx = [i for i, x in enumerate(D["detail"]) if x["seg"] == no]
        a, b = min(idx), max(idx) + 1
        pa = [tuple(p) for p in D["points"]["edge_a"][a:b + 1]]
        pb = [tuple(p) for p in D["points"]["edge_b"][a:b + 1]]
        return Polygon(pa + list(reversed(pb))).buffer(0)
    collar_outer = _collar_seg(1)
    collar_back = _collar_seg(2)
    collar_inner = _collar_seg(3)
    inner = _scale(front, xfact=-1.0, yfact=1.0, origin=(0.0, 0.0))
    inner_xuren = _scale(xuren, xfact=-1.0, yfact=1.0, origin=(0.0, 0.0))
    outer_total = unary_union([front, xuren, collar_outer, collar_back]).buffer(0)
    inner_total = unary_union([inner, inner_xuren]).buffer(0)
    back = Polygon([tuple(q) for q in geo.back_whole_points(d, 24)]).buffer(0)
    layers = [
        LayerPaint("back", "后片", COLORS["back"], [back]),
        LayerPaint("collar_back", "后领段", COLORS["collar_back"], [collar_back]),
        LayerPaint("inner", "内襟原生", COLORS["inner"], [inner]),
        LayerPaint("inner_xuren", "内襟续衽", COLORS["inner_xuren"], [inner_xuren]),
        LayerPaint("collar_inner", "内襟领带段", COLORS["collar_inner"], [collar_inner]),
        LayerPaint("outer", "外襟原生", COLORS["outer"], [front]),
        LayerPaint("outer_xuren", "外襟续衽", COLORS["outer_xuren"], [xuren]),
        LayerPaint("collar_outer", "外襟领带段", COLORS["collar_outer"], [collar_outer]),
    ]
    OX, OY = 1100.0, 1250.0
    def to_page(x, y):
        return (OX + x, OY - y)
    raw = _raw_flat()
    raw = DL.inject_fills(raw, fills_svg(layers, to_page))
    raw = DL.replace_text(raw, "唐圆领 · 成衣平铺（净版）", "唐圆领 · 分层图（成衣平铺 · 净版）")
    W = 2200.0
    raw = DL.set_canvas(raw, W, 2500.0)
    labels = []
    for g, txt, col in ((inner_total.difference(outer_total), "内襟", "#154b86"), (outer_total, "外襟", "#8c2c22")):
        c = g.centroid
        if not g.covers(c):
            c = g.representative_point()
        px, py = to_page(c.x, c.y)
        labels.append((px, py + 20.0, txt, col))
    L = float(d["L"])
    width_all = back.bounds[2] - back.bounds[0]
    xur_over = abs(float(geo.xuren_left_edge(d)[1][0]))
    notes = [
        "层序（下→上）：后片（灰）→ 后领段（最深绿）→ 内襟原生（浅蓝）→ 内襟续衽（较深蓝）→",
        "内襟领带段（较深绿）→ 外襟原生（浅红）→ 外襟续衽（较深红）→ 外襟领带段（浅绿）；上层盖住下层。",
        "裁片映射：衣身右半(y<L)→外襟 ｜ 衣身左半(y<L)→内襟 ｜ 两半(y>L)→后片 ｜ 续衽随襟 ｜ 领条不算独立层。",
        "续衽：外襟续衽较深红（越中，压蓝），内襟续衽较深蓝（镜像）；续衽前片×2，各随所在襟。",
        "领带三档绿：后领段最深绿（随后片放最底），内襟领带段较深绿（被压），外襟领带段浅绿（压最上）。前领①③平铺几何重合，按内先外后叠层，图上这一圈显示外襟浅绿。",
        "线型：外露轮廓、外襟边、领带轮廓黑实线；内襟、后片、被遮线与中缝黑虚线。",
        "衣长 %g ｜ 平铺摆宽 %g ｜ 续衽越中 %g ｜ 领宽 %g mm。" % (L, width_all, xur_over, float(d.get("COLLAR_W", 70.0))),
    ]
    rows = [(l, DESC[l.key]) for l in layers]
    raw = DL.overlay(raw, labels, rows, notes, legend_y=1600.0, legacy_x=120.0, fs=26, gap=44, sw=44, sh=30, note_gap=44)
    out = Path(a.out) if a.out else Path(os.environ.get("HANFU_LAYER_OUT") or (HERE / "唐圆领_分层图.svg"))
    out.write_text(raw, encoding="utf-8")
    DL.write_and_png(out, a.no_png, ROOT / "hanfu-shenyi" / "pattern" / "preview.py", W)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())