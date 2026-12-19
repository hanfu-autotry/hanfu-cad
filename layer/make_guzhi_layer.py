#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""古制 V1 / V1B / V1C / V2 / V3 / V4 / V4B 分层图（V4C 仍由 make_v4c_layer.py 出）。

与 V4C 完全相同口径：
  * 底图＝对应 build_*.py 的成衣平铺（净版）线稿现算，随旋钮联动；
  * 在底图之前铺整片层色，上层盖住下层；不改线稿、不重裁片；
  * 后片最底 → 后领梯形随后片 → 内襟原生 →（续衽深蓝 →）内襟领带较深绿
    → 外襟原生 →（续衽深红 →）外襟领带浅绿；
  * 领子按依附襟层走（三档绿）；有续衽的 V4B 用深蓝/深红；
  * 不另设 is_valid 合法性门槛：主 build 能出，分层图就同形出。
V1C 没有旧 layer 图：按 V1B 同法自行推（接襕随内/外襟，领条沿接襕端边延长）。
"""
from __future__ import annotations

import argparse
import json
import math
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PATTERN = ROOT / "hanfu-shenyi" / "pattern"
STUDIO = ROOT / "hanfu-studio"
sys.path.insert(0, str(PATTERN))
sys.path.insert(0, str(HERE))

try:
    from shapely.geometry import Polygon, LineString, box
    from shapely.ops import split, unary_union
    from shapely.affinity import scale as _scale
except Exception as ex:  # pragma: no cover
    raise SystemExit("需要 shapely（hanfu-studio/dist/runtime 里已有）: %s" % ex)

import bodywide
import collar
from layerlib import LayerPaint, COLORS, fills_svg, legend_svg

MODES = {
    "V1": dict(pid="zhiling", build="build.py", stem="深衣_V1_分层图",
               label="原始直领交襟衣 V1"),
    "V1B": dict(pid="zhilingv1b", build="build_v1b.py", stem="深衣_V1B_分层图",
                label="原始直领交襟衣 V1B"),
    "V1C": dict(pid="zhilingv1c", build="build_v1c.py", stem="深衣_V1C_分层图",
                label="原始直领交襟衣 V1C"),
    "V2": dict(pid="shenyi", build="build_shenyi.py", stem="深衣_V2_分层图",
               label="深衣 V2（宽袖礼服）"),
    "V3": dict(pid="shenyiv3", build="build_v3.py", stem="深衣_V3_分层图",
               label="深衣 V3（窄袖便服）"),
    "V4": dict(pid="shenyiv4", build="build_v4.py", stem="深衣_V4_分层图",
               label="深衣 V4（矩领·EC 交叉版）"),
    # 2026-12-19 暂行：V4B 仍是独立注册/独立产物，但 build 与分层逻辑暂为深衣 V2 的拷贝。
    "V4B": dict(pid="shenyiv4", build="build_v4b.py", stem="深衣_V4B_分层图",
                label="深衣 V4B（古制过渡-襦）"),
}

DESC = {
    "back": "最底（灰）· 被前襟盖住，只在开口露出",
    "collar_back": "最深绿 · 随后片放最底",
    "inner": "浅蓝 · 左前片（含同侧下裳 / 接襕）",
    "inner_xuren": "较深蓝 · 随内襟（被外襟压）",
    "collar_inner": "较深绿 · 随内襟（被外襟压）",
    "outer": "浅红 · 右前片（含同侧下裳 / 接襕）",
    "outer_xuren": "较深红 · 随外襟（压内襟）",
    "collar_outer": "浅绿 · 随外襟（压内襟）",
}


# 古制各模式「穿法」说明（2026-12-19 用户要求：从旧版备份旧图原文补回；领条不算层的旧句不复用，层色按新规）。
# V4B 2026-12-19 暂=深衣 V2 副本，按 V2 口径；旧 V4B 原图作废。V1C 无旧图，按 V1/V1B 同款。
WEAR = {
    "V1": [
        "穿法：平铺＝对襟：两襟在前中 C 点相接、不重叠；交襟只是穿法（把外襟压到内襟上闭合），不是裁法。",
        "本项目（V1 及仓内其它版型）均未配系带、纽扣——实物应当有，这里不画、不算、不进几何。",
    ],
    "V1B": [
        "穿法：平铺＝对襟：两襟在 C 点相接、不重叠；交襟只是穿法（外襟压内襟闭合），不是裁法——与 V1 完全一致。",
        "本项目未配系带、纽扣——实物应当有，这里不画、不算、不进几何。",
    ],
    "V1C": [
        "穿法：平铺＝对襟：两襟在前中相接、不重叠；交襟只是穿法（外襟压内襟闭合），不是裁法（V1C 无旧图，按 V1/V1B 同款）。",
        "本项目未配系带、纽扣——实物应当有，这里不画、不算、不进几何。",
    ],
    "V2": ["穿法：平铺对襟、交襟闭合；本项目无系带纽扣。"],
    "V3": ["穿法同前：平铺＝对襟，交襟闭合（外襟压内襟）；图示未纽扣、系带（实物应有，本项目未配）。"],
    "V4": ["穿法：平铺＝对襟；上身可交襟闭合（外襟压内襟），也可对襟穿，两者皆可。图示未纽扣、系带（实物应有，本项目未配）。"],
    "V4B": ["穿法：平铺对襟、交襟闭合；本项目无系带纽扣。（2026-12-19 暂行 V2 副本口径；旧 V4B 交领原句作废）"],
}


def _fixture(mode):
    reg = json.loads((STUDIO / "patterns.json").read_text(encoding="utf-8"))
    pid = MODES[mode]["pid"]
    pat = next(p for p in reg["patterns"] if p["id"] == pid)
    return dict(pat["run"]["fixtures"][mode])


def _run_build(mode, params):
    """用与 studio 相同的 build_*.py 现算平铺线稿和 resolved。"""
    with tempfile.TemporaryDirectory(prefix="hanfu-layer-guzhi-") as td:
        svg_path = Path(td) / "guzhi_flat.svg"
        env = os.environ.copy()
        env["HANFU_PARAMS"] = json.dumps(params, ensure_ascii=False)
        env["HANFU_OUT"] = str(svg_path)
        env["PYTHONUTF8"] = "1"
        cp = subprocess.run([sys.executable, str(PATTERN / MODES[mode]["build"])], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, encoding="utf-8", errors="replace")
        if cp.returncode != 0:
            raise SystemExit("build_%s 失败：\n%s" % (mode, (cp.stderr or cp.stdout)[-1200:]))
        svg = svg_path.read_text(encoding="utf-8")
        meta = json.loads(svg_path.with_suffix(".pieces.json").read_text(encoding="utf-8"))
        return svg, meta["resolved"], meta["canvas"]


def _flat_top(mode, res):
    """对应 build 的平铺顶部页坐标（同其布局常量）。"""
    ch = float(res["CLOTH_H"])
    if mode == "V1":
        return 330.0 + ch + 430.0 + 190.0
    if mode == "V1B":
        return 500.0 + ch + 640.0 + 250.0
    if mode == "V1C":
        return 500.0 + ch + 640.0 + 400.0
    return 360.0 + ch + 150.0 + 460.0 + 150.0


def _flat_height(mode, res):
    """build FLAT 的纵向锚点 FLAT_H：y=0 → 页 flat_top+FLAT_H；y=FLAT_H → flat_top。
    ★V1C 的 build FLAT_H = L_BODY(=480)，接襕 345 是画在 y<0 的下方延长，不参与坐标锚定。"""
    if mode == "V1C":
        return float(res["L_BODY"])
    return float(res["Y_FOLD"])


def _flat_extent(mode, res):
    """从平铺顶到最下缘的实际总高（V1C 含接襕 345）。"""
    h = _flat_height(mode, res)
    if mode == "V1C":
        h += float(res["JL_H"])
    return h


def _mirror(g):
    return _scale(g, xfact=-1.0, yfact=1.0, origin=(0.0, 0.0))


def _flat_polygon(mode, res):
    """整衣平铺剪影（与 build 的 FLAT / JIELAN 轮廓同形）。坐标 y 向上。"""
    if mode == "V1":
        return box(-float(res["HALF_S"]), 0.0, float(res["HALF_S"]), float(res["Y_FOLD"]))
    if mode in ("V1B", "V1C"):
        hs = float(res["HALF_S"]); yarm = float(res["Y_ARM"]); top = float(res["L_BODY"])
        w = float(res["BODY_W"]); fw = float(res["FAB_W"]); br = float(res["BODY_R"])
        cmds = bodywide.flat_cmds(hs, yarm, top, w, fw, br)
        body = Polygon(bodywide.sample(cmds, 24)).buffer(0)
        if mode == "V1C":
            jh = float(res["JL_H"])
            jl = Polygon([(-w, 0.0), (w, 0.0), (w, -jh), (-w, -jh)])
            return unary_union([body, jl]).buffer(0)
        return body
    # V2 / V3 / V4 / V4B: 上衣矩形 + 下裳梯形（与 build 的 FLAT 同轮廓）
    hs = float(res["HALF_S"]); yw = float(res["Y_WAIST"]); yf = float(res["Y_FOLD"])
    ww = float(res["WAIST_HALF"]); hh = float(res["HEM_HALF"])
    top = box(-hs, yw, hs, yf)
    skirt = Polygon([(-ww, yw), (ww, yw), (hh, 0.0), (-hh, 0.0)])
    return unary_union([top, skirt]).buffer(0)


def _polys_of(g):
    """把 split 的 GeometryCollection 拆成 Polygon 列表。"""
    if g is None or g.is_empty:
        return []
    if g.geom_type == "Polygon":
        return [g]
    if g.geom_type in ("MultiPolygon", "GeometryCollection"):
        out = []
        for z in g.geoms:
            out += _polys_of(z)
        return out
    return []


def _split_left_right(flat, pts):
    """用一条从边界外进入、到边界外的折线切整衣轮廓，返回(左,右)。"""
    parts = _polys_of(split(flat, LineString(pts)))   # 不能 unary_union：会把沿切线切开的两个面又并回一块
    if len(parts) != 2:
        raise SystemExit("分层：切线没把平铺轮廓切成两块（%d 块）" % len(parts))
    return (min(parts, key=lambda g: g.centroid.x),
            max(parts, key=lambda g: g.centroid.x))


def _offset_route(pts, w):
    """折线按行进方向左侧内让 w（同 build_v4c._offset_route）。"""
    segs = []
    for i in range(len(pts) - 1):
        dx, dy = pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]
        ll = math.hypot(dx, dy) or 1.0
        segs.append((dx / ll, dy / ll))
    off = [((pts[i][0] - segs[i][1] * w, pts[i][1] + segs[i][0] * w), segs[i])
           for i in range(len(segs))]
    res = [off[0][0]]
    for i in range(1, len(off)):
        (p1, u1), (p2, u2) = off[i - 1], off[i]
        den = u1[0] * u2[1] - u1[1] * u2[0]
        if abs(den) < 1e-9:
            res.append(p2)
        else:
            t = ((p2[0] - p1[0]) * u2[1] - (p2[1] - p1[1]) * u2[0]) / den
            res.append((p1[0] + t * u1[0], p1[1] + t * u1[1]))
    res.append((pts[-1][0] - segs[-1][1] * w, pts[-1][1] + segs[-1][0] * w))
    return res


def _clip_y(p, q, y):
    if abs(q[1] - p[1]) < 1e-12:
        return (q[0], y)
    t = (y - p[1]) / (q[1] - p[1])
    return (p[0] + t * (q[0] - p[0]), y)


def _collar_triptych(h, p, w):
    """同 V4C：沿路线 h→p 的等宽带切成 右领带 / 左领带 / 后领梯形。"""
    inner = _offset_route([h, p], w)
    ylo = float(h[1]); ytop = float(p[1])
    rc = _clip_y(inner[-2], inner[-1], ytop + w)
    re = _clip_y(inner[-2], inner[-1], ytop)
    rs = _clip_y(inner[1], inner[0], ylo)
    cr = Polygon([h, p, rc, re, rs])
    cl = _mirror(cr)
    top = Polygon([(-rc[0], rc[1]), rc, re, (-re[0], re[1])])
    return cr, cl, top


def _line_isect(p1, u1, p2, u2):
    den = u1[0] * u2[1] - u1[1] * u2[0]
    t = ((p2[0] - p1[0]) * u2[1] - (p2[1] - p1[1]) * u2[0]) / den
    return (p1[0] + t * u1[0], p1[1] + t * u1[1])


def _v4_ec_collar(res, params):
    """V4（矩领 EC 交叉）的领带三块：复刻 build_v4.py 的 _BANDS/_SHOULDER。"""
    a = float(params["NECK_W"]) / 2.0
    yf = float(res["Y_FOLD"]); dx = float(res["DX"]); dy = float(res["DY"])
    w = float(res["DO_W"])
    P_pt = (-a, yf); Pp_pt = (a, yf)
    D_pt = (-dx, dy); Dp_pt = (dx, dy)
    E_pt = (0.0, dy + w); C_pt = (w, dy); Cm_pt = (-w, dy)
    ux, uy = D_pt[0] - P_pt[0], D_pt[1] - P_pt[1]
    ll = math.hypot(ux, uy); ux, uy = ux / ll, uy / ll
    n5x, n5y = -uy, ux
    P_n5 = (P_pt[0] + n5x * w, P_pt[1] + n5y * w)
    D_n5 = (D_pt[0] + n5x * w, D_pt[1] + n5y * w)
    M_D = _line_isect(D_n5, (ux, uy), (D_pt[0], dy + w), (1.0, 0.0))
    M_P = _line_isect(P_n5, (ux, uy), (P_pt[0], yf + w), (1.0, 0.0))
    D_n3 = (-D_n5[0], D_n5[1]); P_n3 = (-P_n5[0], P_n5[1])
    M_Dp = (-M_D[0], M_D[1]); M_Pp = (-M_P[0], M_P[1])
    left_fills = [
        (P_pt, D_pt, D_n5, P_n5),
        (D_pt, (0.0, dy), E_pt, M_D),
        ((0.0, 0.0), (w, 0.0), C_pt, (0.0, dy)),
    ]
    right_fills = [
        (Pp_pt, Dp_pt, D_n3, P_n3),
        (Dp_pt, (0.0, dy), E_pt, M_Dp),
        ((0.0, 0.0), (-w, 0.0), Cm_pt, (0.0, dy)),
    ]
    shoulder = (P_pt, Pp_pt, M_Pp, M_P)

    def pg(seq):
        return [Polygon(s) for s in seq if Polygon(s).area > 1e-9]

    return pg(left_fills), pg(right_fills), Polygon(shoulder)


def _v1c_collar(res, params):
    """V1C：领条沿接襕端边各延长 JL_H；按 build_v1c 的边线围出右/左领带 + 顶梯形。"""
    a = float(params["NECK_W"]) / 2.0
    ll = float(res["L_BODY"]); w = float(res["COLLAR_W"]); jh = float(res["JL_H"])
    inner = _offset_route([(0.0, 0.0), (a, ll)], w)   # [(nxw,nyw), (a+nxw,ll+nyw)]
    rc = _clip_y(inner[-2], inner[-1], ll + w)
    re = _clip_y(inner[-2], inner[-1], ll)
    cg = collar.geom(a, ll, w)
    nx, ny = cg["nx"], cg["ny"]
    t2 = w * (1.0 + nx) / ny
    ymit = ny * w + t2 * nx                 # 同 build_v1c 的 _YMIT（同 O 处斜接）
    B = inner[0]; A = inner[1]
    cr = Polygon([(a, ll), rc, A, B, (-w, ymit), (-w, -jh), (0.0, -jh), (0.0, 0.0)])
    cl = _mirror(cr)
    top = Polygon([(-rc[0], rc[1]), rc, re, (-re[0], re[1])])
    return cr, cl, top


def _common_collar(mode, flat, res, params):
    """V1/V1B/V1C/V2/V3 的共同前襟切线与三绿领带。返回(inner,outer,cr,cl,top)。"""
    a = float(params["NECK_W"]) / 2.0
    yf = float(res["Y_FOLD"]); yw = float(res.get("Y_WAIST", 0.0))
    if mode == "V2":
        ylow = yw
        lp = [(-a, yf + 100.0), (-a, yf), (0.0, yw), (0.0, -100.0)]
        rp = [(a, yf + 100.0), (a, yf), (0.0, yw), (0.0, -100.0)]
    elif mode == "V1C":
        ylow = 0.0
        jh = float(res["JL_H"])
        lp = [(-a, yf + 100.0), (-a, yf), (0.0, 0.0), (0.0, -jh - 100.0)]
        rp = [(a, yf + 100.0), (a, yf), (0.0, 0.0), (0.0, -jh - 100.0)]
    else:  # V1, V1B, V3: 弦到摆中点（y=0）
        ylow = 0.0
        lp = [(-a, yf + 100.0), (-a, yf), (0.0, 0.0), (0.0, -100.0)]
        rp = [(a, yf + 100.0), (a, yf), (0.0, 0.0), (0.0, -100.0)]
    inner, outer = _split_left_right(flat, lp)
    _, outer = _split_left_right(flat, rp)
    w = float(params["COLLAR_W"])   # V2/V3 的 resolved 没带 COLLAR_W，用 fixture/覆盖参数
    if mode == "V1C":
        cr, cl, top = _v1c_collar(res, params)
    else:
        cr, cl, top = _collar_triptych((0.0, ylow), (a, yf), w)
    return inner, outer, cr, cl, top


def build_layers(mode, res, params):
    # 2026-12-19 暂行：V4B 的 build_v4b.py 是深衣 V2 的独立拷贝（六层、无续衽）；
    # 这里按 V2 模板出层色，输出/注册仍是 V4B（待另一 agent 重构后再换回）。
    if mode == "V4B":
        mode = "V2"
    flat = _flat_polygon(mode, res)
    a = float(params["NECK_W"]) / 2.0
    yf = float(res["Y_FOLD"])
    if mode == "V4":
        # 左右＝中缝 x=0；新领口 PP′D′D 挖空，让最底的灰后片露出（同旧图「只在领口露出」）。
        left, right = _split_left_right(flat, [(0.0, yf + 100.0), (0.0, -100.0)])
        dx = float(res["DX"]); dy = float(res["DY"])
        opening = Polygon([(-a, yf), (a, yf), (dx, dy), (-dx, dy)])
        inner = left.difference(opening).buffer(0)
        outer = right.difference(opening).buffer(0)
        cin, cout, ctop = _v4_ec_collar(res, params)
        return [
            LayerPaint("back", "后片", COLORS["back"], [flat]),
            LayerPaint("collar_back", "后领梯形", COLORS["collar_back"], [ctop]),
            LayerPaint("inner", "内襟原生", COLORS["inner"], [inner]),
            LayerPaint("collar_inner", "内襟领带", COLORS["collar_inner"], cin),
            LayerPaint("outer", "外襟原生", COLORS["outer"], [outer]),
            LayerPaint("collar_outer", "外襟领带", COLORS["collar_outer"], cout),
        ]
    if mode == "V4B":
        hx = float(res["H_X"])
        inner, outer = _split_left_right(flat, [(-a, yf + 100.0), (-a, yf), (0.0, 0.0), (0.0, -100.0)])
        _, outer = _split_left_right(flat, [(a, yf + 100.0), (a, yf), (0.0, 0.0), (0.0, -100.0)])
        cr, cl, top = _collar_triptych((hx, 0.0), (a, yf), float(res["COLLAR_W"]))
        xr = Polygon([(0.0, 0.0), (hx, 0.0), (a, yf)])
        xl = Polygon([(0.0, 0.0), (-hx, 0.0), (-a, yf)])
        return [
            LayerPaint("back", "后片", COLORS["back"], [flat]),
            LayerPaint("collar_back", "后领梯形", COLORS["collar_back"], [top]),
            LayerPaint("inner", "内襟原生", COLORS["inner"], [inner]),
            LayerPaint("inner_xuren", "内襟续衽", COLORS["inner_xuren"], [xl]),
            LayerPaint("collar_inner", "内襟领带", COLORS["collar_inner"], [cl]),
            LayerPaint("outer", "外襟原生", COLORS["outer"], [outer]),
            LayerPaint("outer_xuren", "外襟续衽", COLORS["outer_xuren"], [xr]),
            LayerPaint("collar_outer", "外襟领带", COLORS["collar_outer"], [cr]),
        ]
    inner, outer, cr, cl, top = _common_collar(mode, flat, res, params)
    return [
        LayerPaint("back", "后片", COLORS["back"], [flat]),
        LayerPaint("collar_back", "后领梯形", COLORS["collar_back"], [top]),
        LayerPaint("inner", "内襟原生", COLORS["inner"], [inner]),
        LayerPaint("collar_inner", "内襟领带", COLORS["collar_inner"], [cl]),
        LayerPaint("outer", "外襟原生", COLORS["outer"], [outer]),
        LayerPaint("collar_outer", "外襟领带", COLORS["collar_outer"], [cr]),
    ]


def compose(mode, src_svg, res, canvas, layers):
    CW, CH = float(canvas[0]), float(canvas[1])
    main_ox = CW / 2.0
    flat_top = _flat_top(mode, res)
    flat_h = _flat_height(mode, res)          # y=0 的锚点高（V1C=480，不是825）
    flat_extent = _flat_extent(mode, res)     # 含 V1C 接襕向下延长后的总高

    def to_page(x, y):
        return (x + main_ox, flat_top + flat_h - y)

    fills = fills_svg(layers, to_page)

    # 取平铺段（FLAT 到 ④ 领条裁片的 CUT 之前）；之后的裁片/排料不动。
    i = src_svg.index('<g id="FLAT"')
    j = src_svg.index('<g id="CUT"', i)
    block = src_svg[i:j]
    block = block.replace('<g id="FLAT"', fills + '\n<g id="FLAT"', 1)

    # 先量原平铺块的文字 y 范围（V1C 的 build 在平铺上方也有原文字，标题要再往上让）。
    ys = [float(z) for z in re.findall(r'\by="(-?[0-9.]+)"', block)]
    min_y = min(ys) if ys else flat_top
    # 层名（大号标在内襟/外襟区域中心；用 shapely 质心，避免猜坐标）。
    # V1C 的原 build 在接襕上有一段说明文字，层名会撞字，所以 V1C 不加大号层名（图例里有了）。
    if mode != "V1C":
        lab = ['<g id="LAYER_NAMES" font-family="sans-serif" font-weight="600" '
               'paint-order="stroke" stroke="#ffffff" stroke-width="9" stroke-linejoin="round">']
        for key, txt, col in (("inner", "内襟", "#154b86"), ("outer", "外襟", "#8c2c22")):
            L = next(x for x in layers if x.key == key)
            c = unary_union(L.shapes).representative_point()
            px, py = to_page(c.x, c.y)
            lab.append('  <text x="%.1f" y="%.1f" font-size="58" text-anchor="middle" fill="%s">%s</text>'
                       % (px, py + 20, col, txt))
        lab.append('</g>')
        block = block + "\n" + "\n".join(lab)

    # viewBox 用 y0 偏移（SvgView 不解析 <g transform>）。顶部至少给新标题留 400；
    # 若原图的顶部说明更靠上（如 V1C 的 FY-240），再往上让 190。
    shift = min(flat_top - 400.0, min_y - 190.0)
    content_bottom = max([flat_top + flat_extent] + ys)
    legend_y = content_bottom + 90.0

    rows = [(l.color, l.name, DESC.get(l.key, "")) for l in layers]
    leg, leg_end = legend_svg(rows, 170.0, legend_y, size=30, gap=52, sw=52, sh=32)
    seq = " → ".join(l.name for l in layers)
    has_x = any(l.key.endswith("xuren") for l in layers)
    xu_title = "续衽深蓝/深红 ｜ " if has_x else "无续衽 ｜ "
    notes = [
        "层序（下→上）：%s；上层盖住下层。" % seq,
        ("续衽：内襟续衽深蓝、外襟续衽深红；随各自襟层（O–H–P 外襟 / O–H′–P′ 内襟）。"
         if has_x else "续衽：本版型无续衽层。"),
        "领子：不算全局一层，按依附的襟走——外襟领带浅绿（随外襟，压内襟），内襟领带较深绿（随内襟，被压），后领梯形最深绿（随后片，放最底）；共三档绿。",
        "色块只做分层标注，不另裁片；轮廓 / 领条 / 开口线沿用 build 的成衣平铺（净版）线稿。",
    ] + WEAR.get(mode, [])
    ny = leg_end + 30
    notes_svg = ['<g id="LAYER_NOTES" font-family="sans-serif" font-size="30" fill="#111111">']
    for k, t in enumerate(notes):
        notes_svg.append('  <text x="170" y="%.1f">%s</text>' % (ny + k * 50, t))
    notes_svg.append('</g>')
    new_h = ny + (len(notes) - 1) * 50 + 70
    view_h = new_h - shift

    info = MODES[mode]
    head = '<?xml version="1.0" encoding="UTF-8"?>\n'
    head += '<svg xmlns="http://www.w3.org/2000/svg" width="%dmm" height="%dmm" viewBox="0 %d %d %d">\n' % (
        CW, view_h, shift, CW, view_h)
    head += '<title>%s · 分层图（成衣平铺·净版）</title>\n' % info["label"]
    head += '<rect width="100%" height="100%" fill="#ffffff"/>\n'
    head += '<g id="LAYER_TITLE" font-family="sans-serif">\n'
    head += '  <text x="170" y="%.1f" font-size="58" font-weight="600" fill="#111111">%s · 分层图（成衣平铺 · 净版）</text>\n' % (
        86 + shift, info["label"])
    head += '  <text x="170" y="%.1f" font-size="30" fill="#4a4a4a">古制 · 按襟分层 ｜ 后片（灰）→ 内襟（浅蓝）→ 外襟（浅红）｜ %s领子三档绿（随襟）</text>\n' % (132 + shift, xu_title)
    head += '</g>\n'
    tail = '\n%s\n%s\n%s\n</svg>\n' % (block, leg, "\n".join(notes_svg))
    return head + tail


def main(mode=None):
    if mode is None:
        ap = argparse.ArgumentParser(description="古制分层图（V1/V1B/V1C/V2/V3/V4/V4B）")
        ap.add_argument("--mode", default=os.environ.get("HANFU_LAYER_SIZE", ""))
        ap.add_argument("--params", default="{}", help="覆盖 fixture 的 JSON")
        ap.add_argument("--out", default=None)
        ap.add_argument("--no-png", action="store_true")
        a = ap.parse_args()
        mode = a.mode
        params_cli = a.params; out = a.out; no_png = a.no_png
    else:
        # 旧式 wrapper 调用接口（也可直接命令行 --mode）
        ap = argparse.ArgumentParser(description="古制分层图 %s" % mode)
        ap.add_argument("--mode", default=mode)
        ap.add_argument("--params", default="{}")
        ap.add_argument("--out", default=None)
        ap.add_argument("--no-png", action="store_true")
        a = ap.parse_args()
        params_cli, out, no_png = a.params, a.out, a.no_png
    if mode not in MODES:
        raise SystemExit("未知古制模式：%r（可用：%s）" % (mode, "、".join(MODES)))
    params = _fixture(mode)
    if os.environ.get("HANFU_PARAMS"):
        params.update(json.loads(os.environ["HANFU_PARAMS"]))
    params.update(json.loads(params_cli))
    out_env = os.environ.get("HANFU_LAYER_OUT") or os.environ.get("HANFU_OUT")
    out_svg = Path(out) if out else (Path(out_env) if out_env else (HERE / MODES[mode]["stem"]))
    if out_svg.suffix.lower() != ".svg":
        out_svg = out_svg.with_suffix(".svg")
    svg, res, canvas = _run_build(mode, params)
    layers = build_layers(mode, res, params)
    new_svg = compose(mode, svg, res, canvas, layers)
    out_svg.write_text(new_svg, encoding="utf-8")
    print("wrote", out_svg, "(%d chars)" % len(new_svg))
    if not no_png:
        png = out_svg.with_suffix(".png")
        scale = 1720.0 / float(canvas[0])
        cp = subprocess.run([sys.executable, str(PATTERN / "preview.py"), str(out_svg), str(png),
                             "--scale", "%.6f" % scale],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE,
                            text=True, encoding="utf-8", errors="replace")
        if cp.returncode != 0:
            raise SystemExit("PNG 渲染失败：\n" + (cp.stderr or cp.stdout)[-1200:])
        print("wrote", png, "(%d bytes)" % png.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
