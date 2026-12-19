#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""直领对襟 · 默认系列分层图（后片灰→后领梯形最深绿→内襟浅蓝→内襟领条段较深绿→外襟浅红→外襟领条段浅绿；无续衽）。"""
from __future__ import annotations
import argparse, json, math, os, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PATTERN = ROOT / "hanfu-zhidui" / "pattern"
sys.path.insert(0, str(PATTERN))
sys.path.insert(0, str(HERE))

from shapely.geometry import Polygon
from shapely.affinity import scale as _scale
from shapely.ops import unary_union
from layerlib import LayerPaint, COLORS, fills_svg
import default_layers as DL
import geo, sheet

DESC = {
    "back": "最底（灰）· 后半 · 被前襟盖住，只在开口露出",
    "collar_back": "最深绿 · 后片梯形领条（随后片放最底）",
    "inner": "浅蓝 · 左半·前半（内襟原生）",
    "collar_inner": "较深绿 · 左前襟带＋左前片三角（随内襟，被外襟压）",
    "outer": "浅红 · 右半·前半（外襟原生）",
    "collar_outer": "浅绿 · 右前襟带＋右前片三角（随外襟，压内襟）",
}

def _load_ov():
    raw = os.environ.get("HANFU_PARAMS") or "{}"
    return json.loads(raw) if raw else {}

def _raw_flat(ov):
    with tempfile.TemporaryDirectory(prefix="hanfu-zhidui-flat-") as td:
        path = Path(td) / "flat.svg"
        env = os.environ.copy()
        env["HANFU_FLAT_OUT"] = str(path)
        env["PYTHONUTF8"] = "1"
        cp = subprocess.run([sys.executable, str(PATTERN / "flat.py")], cwd=str(PATTERN), env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            encoding="utf-8", errors="replace")
        if cp.returncode != 0 or not path.exists():
            raise SystemExit("直领对襟 flat 生成失败：\n" + (cp.stderr or cp.stdout)[-1000:])
        return path.read_text(encoding="utf-8")

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-png", action="store_true")
    ap.add_argument("--out", default=None)
    a = ap.parse_args()
    ov = _load_ov()
    # 几何（与 flat.py 同源）
    PRM = geo.params(ov)
    parts = {p["name"]: p for p in geo.step2_pieces(PRM)}
    half = sheet.sample(parts["后片"]["cmds"], 32)
    whole = half + list(reversed([(-x, y) for x, y in half]))
    back = Polygon(whole).buffer(0)
    L = max(y for _, y in whole)
    CUT = geo.slit_half(PRM)
    ymin = min(y for _, y in whole)
    BIG = 20000.0
    clip = Polygon([(0.0, ymin), (BIG, ymin), (BIG, L), (CUT, L)])
    front_r = back.intersection(clip).buffer(0)
    front_l = _scale(front_r, xfact=-1.0, yfact=1.0, origin=(0.0, 0.0))
    # 2026-12-19：领条五块按襟归属三档绿（右前→外襟浅绿；左前→内襟较深绿；后片梯形→最深绿）
    P_, PL_ = (CUT, L), (-CUT, L)
    _n = math.hypot(CUT, L)
    uR_ = (CUT / _n, L / _n)
    nR_ = (-L / _n, CUT / _n)
    LB_ = float(PRM["COLLAR_W"])
    def addp(q, n, w):
        return (q[0] + n[0] * w, q[1] + n[1] * w)
    HEM_ = (0.0, 0.0)
    QB_ = addp(HEM_, nR_, LB_)
    PB_ = addp(P_, nR_, LB_)
    YB_ = L + LB_
    MB_ = (geo.trap_top_half(PRM), YB_)
    ML_ = (-MB_[0], YB_)
    strip_R = [HEM_, P_, PB_, QB_]
    strip_L = [HEM_, PL_, (-PB_[0], PB_[1]), (-QB_[0], QB_[1])]
    tri_R = [P_, PB_, MB_]
    tri_L = [PL_, (-PB_[0], PB_[1]), ML_]
    trap = [P_, MB_, ML_, PL_]
    def pg(pts): return Polygon([tuple(q) for q in pts]).buffer(0)
    collar_outer = unary_union([pg(strip_R), pg(tri_R)]).buffer(0)
    collar_inner = unary_union([pg(strip_L), pg(tri_L)]).buffer(0)
    collar_back = pg(trap)
    layers = [
        LayerPaint("back", "后片", COLORS["back"], [back]),
        LayerPaint("collar_back", "后领梯形", COLORS["collar_back"], [collar_back]),
        LayerPaint("inner", "内襟原生", COLORS["inner"], [front_l]),
        LayerPaint("collar_inner", "内襟领条段", COLORS["collar_inner"], [collar_inner]),
        LayerPaint("outer", "外襟原生", COLORS["outer"], [front_r]),
        LayerPaint("collar_outer", "外襟领条段", COLORS["collar_outer"], [collar_outer]),
    ]
    OX, OY = 1100.0, 1090.0
    def to_page(x, y):
        return (OX + x, OY - y)
    raw = _raw_flat(ov)
    raw = DL.inject_fills(raw, fills_svg(layers, to_page))
    raw = DL.replace_text(raw, "直领对襟 · 平铺（正面线稿）", "直领对襟 · 分层图（成衣平铺 · 净版）")
    W = 2200.0
    raw = DL.set_canvas(raw, W, 2150.0)
    inner_vis = front_l.difference(front_r)
    labels = []
    for g, txt, col in ((inner_vis, "内襟", "#154b86"), (front_r, "外襟", "#8c2c22")):
        c = g.representative_point()
        px, py = to_page(c.x, c.y)
        labels.append((px, py + 20.0, txt, col))
    notes = [
        "层序（下→上）：后片（灰）→ 后领梯形（最深绿）→ 内襟原生（浅蓝）→ 内襟领条段（较深绿）→ 外襟原生（浅红）→ 外襟领条段（浅绿）。",
        "裁片映射：衣身右半→外襟 ｜ 衣身左半→内襟 ｜ 后半→后片 ｜ 无续衽 ｜ 领条不算独立层。",
        "领条五块三档绿：右前襟带＋右前片三角→外襟浅绿（压内襟）；左前襟带＋左前片三角→内襟较深绿（被压）；后片梯形→最深绿（随后片放最底）。",
        "只有前后连裁两片：前半外/内襟，后半后片；平铺图上领条按折转后的五块显示，裁片仍是一条同宽直条。",
        "线型：外露轮廓、襟缘整圈、领条五块黑实线；中缝与内部被遮线黑虚线。衣长 %g ｜ 平铺半宽 %g mm。" % (L, max(x for x, _ in whole)),
    ]
    rows = [(l, DESC[l.key]) for l in layers]
    raw = DL.overlay(raw, labels, rows, notes, legend_y=1460.0, legacy_x=120.0, fs=26, gap=44, sw=44, sh=30, note_gap=44)
    out = Path(a.out) if a.out else Path(os.environ.get("HANFU_LAYER_OUT") or (HERE / "直领对襟_分层图.svg"))
    out.write_text(raw, encoding="utf-8")
    DL.write_and_png(out, a.no_png, ROOT / "hanfu-shenyi" / "pattern" / "preview.py", W)
    return 0

if __name__ == "__main__":
    raise SystemExit(main())