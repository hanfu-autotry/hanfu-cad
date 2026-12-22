# -*- coding: utf-8 -*-
"""
V4 · 矩领（EC 交叉版）· 基底＝V1B（四块布双长，无裳）
────────────────────────────────────────────────────────────────
2026-12-20：V4 本体先改成 V1 类（2 幅内侧布），随后按用户更正改为 **V1B 基底**：
  · 四块布双长：内侧块×2（经向 2×L_BODY=1540）＋ 外侧块×2（经向 2×JS=390）
  · 幅宽 500、通袖 2000 ＝ 4 幅 × 500；四块共用折线 y=L_BODY=770
  · 旋钮：L_BODY 衣身长 770（＝旧 V4 的 GARMENT_L＝对折后衣长）
           JS 接袖长 195（＝旧 V4 的 L_BODY；＝折后袖口高／袖根长）
           BODY_W 衣身宽 500（袖底以下单侧半宽，毛样）
  · 缝份：幅缝 10 ／ 袖口 20 ／ 下摆 20 ／ 袖底缝 10 ／ 对折 0
  · 默认 L_BODY=770 ⇒ Y_FOLD=770（同旧 V4）；JS=195 ⇒ Y_ARM=575（＝旧 V4 腰线 575）
  · 衣身宽 BODY_W 同 V1B 的 2026-12-18 口径：袖底以下收窄、内凹圆角、袖底及以上仍 500。

矩领（EC 交叉版）几何**不变**（2026-11-20 的口径原样保留）：
  领口 PP′D′D：P=(±SLIT_HALF, Y_FOLD)；D 沿原弦 P→Q 取 PD=70；DD′ 封口；
  E＝中缝上 O′E＝领宽；C＝DD′ 上 O′C＝领宽；EC 为 45° 交叉线（右带压左带）；
  领条两条镜像带＋共用肩段；竖直矩形领条 x=±LL_W 从下摆到 DD′（中缝不缝合，x=0 开口）。
  旧 V4 = build_v4.py（本文件，ec 专用）；V4B = build_v4b.py（暂行 V2 副本）；V4C = build_v4c.py。

坐标系：服饰坐标 x 右为正、y 上为正，原点 = 布片下边中点
"""
import math, os, json
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import collar
import seam
import bodywide

_DEF = dict(
    FAB_W=500.0,        # 单幅宽
    N_PANEL=4,          # 拼幅数：内侧 2 ＋ 外侧 2
    L_BODY=770.0,       # ★衣身长（＝对折后衣长＝中缝长；＝旧 V4 的 GARMENT_L）
    JS=195.0,           # ★接袖长（＝袖口高／袖根长；＝旧 V4 的 L_BODY）
    BODY_W=500.0,       # ★衣身宽（袖底以下单侧半宽，毛样）
    NECK_W=160.0,       # ★领口宽（旋钮）＝前中开口宽
    COLLAR_W=30.0,      # ★领宽（＝领条宽＝立起高）
    PD=70.0,           # ★一步一画①：颈侧点 P 沿原领缘直线到 D 的距离
    LL_W=30.0,          # ★领宽（旋钮）：领条全路线统一带宽（含中缝两边）
    NECK_MODE="ec",     # 仅 ec（矩领 EC 交叉版）；V4B 走 build_v4b.py
)
P = dict(_DEF)
P.update(json.loads(os.environ.get("HANFU_PARAMS", "{}")))

FAB_W = P["FAB_W"]; N_PANEL = int(P["N_PANEL"])
L_BODY = float(P["L_BODY"]); JS = float(P["JS"]); BODY_W = float(P["BODY_W"])
NECK_W = P["NECK_W"]; COLLAR_W = P["COLLAR_W"]; PD = P["PD"]; LL_W = P["LL_W"]
_NECK = P.get("NECK_MODE", "ec")
if _NECK != "ec":
    raise SystemExit("build_v4.py 只出 V4 矩领 ec；V4B 用 build_v4b.py，V4C 用 build_v4c.py")
if JS > L_BODY:
    raise SystemExit("接袖长 %.0f > 衣身长 %.0f：袖口比衣身还高，外侧块无处安放，先调衣身长" % (JS, L_BODY))
if not (0.0 < BODY_W <= FAB_W + 1e-9):
    raise SystemExit("衣身宽 %.1f 越界：必须在 (0, 幅宽 %.0f] 内" % (BODY_W, FAB_W))
if LL_W <= 0:
    raise SystemExit("LL_W=%.1f 必须为正" % LL_W)

CLOTH_H = L_BODY * 2
Y_FOLD = L_BODY                 # 对折线＝肩线（四块共用）
Y_ARM = L_BODY - JS             # 折后袖底（＝旧 V4 的腰线 y=575）
Y_OUT_LO = Y_ARM                # 外侧块展开下界
Y_OUT_HI = L_BODY + JS          # 外侧块展开上界（折后袖底镜像）
OUT_H = 2.0 * JS                # 外侧块经向长
X_SPLIT = FAB_W                 # 内外缝位置（中缝→内外缝＝1 幅）
HALF_S = FAB_W * N_PANEL / 2.0  # 1000
S = HALF_S * 2                  # 通袖 2000
BODY_R = bodywide.eff_r(FAB_W, BODY_W, limit=Y_ARM)
SLIT_HALF = NECK_W / 2.0

# 领条（collar.py 统一算法）
_CG = collar.geom(SLIT_HALF, L_BODY, COLLAR_W)
EDGE_LEN, N_X, N_Y = _CG["edge"], _CG["nx"], _CG["ny"]
COLLAR_L, NTH, NECK_H = _CG["length"], _CG["top_half"], _CG["stand"]

# ── 一步一画①（EC 矩领）：新领口 PP′D′D ─────────────────────────────
_CHORD = math.hypot(SLIT_HALF, Y_FOLD)
_T = PD / _CHORD
DX = SLIT_HALF * (1.0 - _T)
DY = Y_FOLD * (1.0 - _T)
if DY < Y_ARM:
    raise SystemExit("PD=%.1f 过大：D 已越过袖底 y=%.1f" % (PD, Y_ARM))
DO_W = LL_W

# ── EC 交叉领带（与旧 V4 完全同一套点）─────────────────────────────
def _line_isect(p1, u1, p2, u2):
    den = u1[0] * u2[1] - u1[1] * u2[0]
    t = ((p2[0] - p1[0]) * u2[1] - (p2[1] - p1[1]) * u2[0]) / den
    return (p1[0] + t * u1[0], p1[1] + t * u1[1])

_W = DO_W
_DD_TOP = DY + _W
P_pt = (-SLIT_HALF, Y_FOLD); Pp_pt = (SLIT_HALF, Y_FOLD)
D_pt = (-DX, DY); Dp_pt = (DX, DY)
E_pt = (0.0, _DD_TOP)
C_pt = (_W, DY); Cm_pt = (-_W, DY)
_ux5, _uy5 = D_pt[0] - P_pt[0], D_pt[1] - P_pt[1]
_l5 = math.hypot(_ux5, _uy5)
_ux5, _uy5 = _ux5 / _l5, _uy5 / _l5
_n5x, _n5y = -_uy5, _ux5
P_n5 = (P_pt[0] + _n5x * _W, P_pt[1] + _n5y * _W)
D_n5 = (D_pt[0] + _n5x * _W, D_pt[1] + _n5y * _W)
M_D = _line_isect(D_n5, (_ux5, _uy5), (D_pt[0], _DD_TOP), (1.0, 0.0))
M_P = _line_isect(P_n5, (_ux5, _uy5), (P_pt[0], Y_FOLD + _W), (1.0, 0.0))
D_n3 = (-D_n5[0], D_n5[1]); P_n3 = (-P_n5[0], P_n5[1])
M_Dp = (-M_D[0], M_D[1]); M_Pp = (-M_P[0], M_P[1])

_BANDS = [
    dict(name="左带",
         fills=[(P_pt, D_pt, D_n5, P_n5),
                (D_pt, (0.0, DY), E_pt, M_D),
                ((0.0, 0.0), (_W, 0.0), C_pt, (0.0, DY))],
         free=[(P_n5, M_D), (M_D, E_pt), (E_pt, C_pt), (C_pt, (_W, 0.0))],
         seams=[(D_pt, M_D)]),
    dict(name="右带",
         fills=[(Pp_pt, Dp_pt, D_n3, P_n3),
                (Dp_pt, (0.0, DY), E_pt, M_Dp),
                ((0.0, 0.0), (-_W, 0.0), Cm_pt, (0.0, DY))],
         free=[(P_n3, M_Dp), (M_Dp, E_pt), (E_pt, Cm_pt), (Cm_pt, (-_W, 0.0))],
         seams=[(Dp_pt, M_Dp)]),
]
_SHOULDER = dict(quad=(P_pt, Pp_pt, M_Pp, M_P),
                 free=[(M_P, M_Pp)],
                 seams=[(P_pt, M_P), (Pp_pt, M_Pp)])
_LEAD_LEN = COLLAR_L
_LEAD_NOTCH = [SLIT_HALF, COLLAR_L - SLIT_HALF]
D1_X = LL_W

# ── 缝份 ───────────────────────────────────────────────────────────
SEAM_SA, HEM_SA, CUFF_SA = 10.0, 20.0, 20.0
if BODY_R > 0:
    R_NET = BODY_R + SEAM_SA
else:
    R_NET = 0.0
FINISHED_S = S - 6 * SEAM_SA - 2 * CUFF_SA

# ── 裁片（V1B 基底：内侧布×2 ＋ 外侧布×2 ＋ 领条×1）─────────────────────────
def body_inner():
    h = CLOTH_H + 2 * HEM_SA
    _cut = bodywide.inner_cmds(0.0, FAB_W, BODY_W, BODY_R,
                               Y_ARM + HEM_SA - SEAM_SA, Y_OUT_HI + HEM_SA + SEAM_SA,
                               0.0, h)
    _dims = [
        ("L", (0, 0), (BODY_W, 0), "袖底以下宽 %d" % round(BODY_W)),
        ("L", (FAB_W + 45, 0), (FAB_W + 45, h),
         "毛样经向 %d（净 %d ＋ 下摆 2×%d）" % (round(h), round(CLOTH_H), round(HEM_SA))),
    ]
    if BODY_R > 0:
        _dims.insert(1, ("L", (0, Y_ARM + HEM_SA), (FAB_W, Y_ARM + HEM_SA),
                         "袖底及以上宽 %d" % round(FAB_W)))
    return {
        "name": "内侧布", "qty": 2, "grain": (0, 1),
        "cmds": _cut, "seams": [],
        "notches": [(0, HEM_SA), (SLIT_HALF, Y_FOLD + HEM_SA),
                    (FAB_W, Y_FOLD + HEM_SA), (FAB_W, Y_ARM + HEM_SA)],
        "dims": _dims,
    }


def body_outer():
    """外侧布 ×2：幅宽 500 × 经向 2×接袖长；同一条折线居中，上下各 接袖长。

    上下是**袖底缝**（折后重合、与镜像片缝合），长度方向可接长 ⇒ 毛样 = OUT_H + 2×10。
    """
    h = OUT_H + 2 * SEAM_SA
    return {
        "name": "外侧布", "qty": 2, "grain": (0, 1),
        "cmds": [("M", (0, 0)), ("L", (FAB_W, 0)),
                 ("L", (FAB_W, h)), ("L", (0, h)), ("Z",)],
        "seams": [],
        "notches": [(FAB_W, JS + SEAM_SA), (0, JS + SEAM_SA)],
        "dims": [("L", (0, 0), (FAB_W, 0), "幅宽 %d" % round(FAB_W)),
                 ("L", (FAB_W + 45, 0), (FAB_W + 45, h),
                  "毛样经向 %d（净 %d ＋ 袖底缝 2×%d）" % (round(h), round(OUT_H), round(SEAM_SA)))],
    }


def collar_piece():
    cut_w = 2.0 * COLLAR_W
    return {
        "name": "领条", "qty": 1, "grain": (1, 0),
        "cmds": [("M", (0, 0)), ("L", (COLLAR_L, 0)),
                 ("L", (COLLAR_L, cut_w)), ("L", (0, cut_w)), ("Z",)],
        "marks": [[(0.0, COLLAR_W), (COLLAR_L, COLLAR_W)]],
        "seams": [], "notches": [(COLLAR_L / 2 - 80, 0), (COLLAR_L / 2 + 80, 0)],
        "dims": [("L", (0, 0), (COLLAR_L, 0), "领条 %d × 裁宽 %d（成品 %d）"
                  % (round(COLLAR_L), round(cut_w), round(COLLAR_W)))],
    }


def collar_with_seam():
    p = collar_piece()
    p["edge_kind"] = [("free", 0.0), ("seam", 10.0), ("free", 0.0), ("seam", 10.0)]
    net, cut, info = seam.allow_polygon(p["cmds"], p["edge_kind"])
    ok, msgs = seam.self_check(net, cut, p["edge_kind"])
    p["cmds_cut"] = seam.cmds_of(cut)
    p["seam_info"] = dict(ok=ok, msgs=msgs, segments=info["segments"])
    if not ok:
        raise SystemExit("领条缝份自检失败：%s" % "；".join(msgs))
    return p


def _rect(x0, y0, x1, y1):
    return [["M", [x0, y0]], ["L", [x1, y0]], ["L", [x1, y1]], ["L", [x0, y1]], ["Z"]]


def net_strips():
    """整衣图上的净样条带（图内坐标）＋每片自己的 cmds_net（片内坐标，供 DXF）。"""
    fig = []
    for k in range(2):                          # 内侧两幅：x -500..0 / 0..500
        x0 = -X_SPLIT + FAB_W * k
        x1 = x0 + FAB_W
        fig.append(dict(seg="in", idx=k + 1, x0=x0 + SEAM_SA, x1=x1 - SEAM_SA,
                        y0=0.0, y1=CLOTH_H))
    for sx, k in ((-1, 0), (1, 1)):            # 外侧两幅：x -1000..-500 / 500..1000
        if sx < 0:
            x0, x1 = -HALF_S + CUFF_SA, -X_SPLIT - SEAM_SA
        else:
            x0, x1 = X_SPLIT + SEAM_SA, HALF_S - CUFF_SA
        fig.append(dict(seg="out", idx=k + 3, x0=x0, x1=x1, y0=Y_OUT_LO, y1=Y_OUT_HI))
    return fig


STRIPS = net_strips()

PIECES = [body_inner(), body_outer(), collar_with_seam()]
for _p in PIECES:
    if _p["name"] == "内侧布":
        _p["cmds_net"] = [bodywide.inner_cmds(
            SEAM_SA, FAB_W - SEAM_SA, BODY_W - SEAM_SA,
            BODY_R + SEAM_SA if BODY_R > 0 else 0.0,
            Y_ARM + HEM_SA, Y_OUT_HI + HEM_SA,
            HEM_SA, HEM_SA + CLOTH_H)]
        if BODY_R > 0:
            _p["seam_info"] = dict(ok=True, mode="bodywide", msgs=[
                "净样：左右幅缝各 10、上下下摆 20；袖底以下单侧 %d（毛样）/ %d（净样）"
                % (round(BODY_W), round(BODY_W - SEAM_SA)),
                "凹角圆角：毛样 R%.0f、净样同心 R%.0f；袖底及以上仍 %d"
                % (BODY_R, BODY_R + SEAM_SA, round(FAB_W))])
        else:
            _p["seam_info"] = dict(ok=True, mode="rect",
                                   msgs=["净样：左右幅缝各 10、上下下摆 20"])
    elif _p["name"] == "外侧布":
        _p["cmds_net"] = [_rect(SEAM_SA, SEAM_SA, FAB_W - CUFF_SA, SEAM_SA + OUT_H)]
        _p["seam_info"] = dict(ok=True, mode="rect",
                               msgs=["净样：内侧幅缝 10、外侧袖口 20、上下袖底缝 10"])


# ── 布局 ───────────────────────────────────────────────────────────
MARGIN = 170.0
CANVAS_W = 3400.0
MAIN_OX = CANVAS_W / 2.0
MAIN_OY = 500.0
LEG_H = 640.0
FTOP = MAIN_OY + CLOTH_H + LEG_H + 250
FLAT_H = L_BODY
COLLAR_OY = FTOP + FLAT_H + 540
TOTAL_H = COLLAR_OY + 300

placed = []
for p in PIECES:
    if p["name"] == "内侧布":
        p["_ox"], p["_oy"] = MAIN_OX, MAIN_OY
        p["_box"] = (MAIN_OX - FAB_W, MAIN_OY, MAIN_OX + FAB_W, MAIN_OY + CLOTH_H + 2 * HEM_SA)
    elif p["name"] == "外侧布":
        p["_ox"], p["_oy"] = MARGIN + COLLAR_L + 320, COLLAR_OY
        p["_box"] = (p["_ox"], COLLAR_OY, p["_ox"] + FAB_W, COLLAR_OY + OUT_H + 2 * SEAM_SA)
    else:
        p["_ox"], p["_oy"] = MARGIN, COLLAR_OY
        p["_box"] = (MARGIN, COLLAR_OY, MARGIN + COLLAR_L, COLLAR_OY + 2 * COLLAR_W)
    placed.append(p)

# ── SVG ────────────────────────────────────────────────────────────
BLACK, RED, BLUE, GRAY, GREEN, ORANGE, PURPLE = (
    "#1a1a1a", "#b3241c", "#1a4d8f", "#6f6f6f", "#1d6b3a", "#b85400", "#6a2c91")
s = []
s.append('<?xml version="1.0" encoding="UTF-8"?>')
s.append('<svg xmlns="http://www.w3.org/2000/svg" width="%dmm" height="%dmm" viewBox="0 0 %d %d">'
         % (CANVAS_W, TOTAL_H, CANVAS_W, TOTAL_H))
s.append('<title>深衣 V4 · 矩领（EC 交叉版）· 基底＝V1B 四块布双长</title>')
s.append('<rect width="100%" height="100%" fill="#ffffff"/>')

def X(x): return MAIN_OX + x
def Y(y): return MAIN_OY + (CLOTH_H - y)
def FX(x): return MAIN_OX + x
def FY(d): return FTOP + d
def F(y): return FTOP + (L_BODY - y)

# ---- 主图：四块布（V1B 基底；外侧块骑在折线上）----
s.append('<g id="CLOTH" stroke="%s" stroke-width="3" fill="none" stroke-linejoin="round">' % BLACK)
for _sx in (-1, 1):
    s.append('  <path d="%s"/>' % bodywide.svg_path(
        bodywide.inner_cmds(0.0, FAB_W, BODY_W, BODY_R,
                            Y_ARM - SEAM_SA, Y_OUT_HI + SEAM_SA,
                            -HEM_SA, CLOTH_H + HEM_SA,
                            side=_sx, close=False), X, Y))
for _sx in (-1, 1):
    _x0, _x1 = _sx * X_SPLIT, _sx * HALF_S
    s.append('  <path d="M %.1f %.1f L %.1f %.1f L %.1f %.1f L %.1f %.1f Z"/>' % (
        X(_x0), Y(Y_OUT_LO - SEAM_SA), X(_x1), Y(Y_OUT_LO - SEAM_SA),
        X(_x1), Y(Y_OUT_HI + SEAM_SA), X(_x0), Y(Y_OUT_HI + SEAM_SA)))
s.append('</g>')

# 净样（成衣边）：4 幅各一条 —— 幅缝各 10、袖口 20、下摆 20、袖底缝 10
s.append('<g id="NET" stroke="%s" stroke-width="1.6" fill="none" stroke-dasharray="16 10" opacity="0.9">' % BLUE)
for st in STRIPS:
    if st["seg"] != "out":
        continue
    s.append('  <path d="M %.1f %.1f L %.1f %.1f L %.1f %.1f L %.1f %.1f Z"/>' % (
        X(st["x0"]), Y(st["y0"]), X(st["x1"]), Y(st["y0"]),
        X(st["x1"]), Y(st["y1"]), X(st["x0"]), Y(st["y1"])))
for _sx in (-1, 1):
    s.append('  <path d="%s"/>' % bodywide.svg_path(
        bodywide.inner_cmds(SEAM_SA, FAB_W - SEAM_SA, BODY_W - SEAM_SA,
                            (BODY_R + SEAM_SA) if BODY_R > 0 else 0.0,
                            Y_ARM, Y_OUT_HI, 0.0, CLOTH_H, side=_sx), X, Y))
s.append('</g>')

# 拼幅缝：中缝（通高）＋ 内外缝（只在外侧块那一段）
s.append('<g id="SEAM" stroke="%s" stroke-width="2.2" fill="none" stroke-dasharray="26 10">' % BLUE)
s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (X(0), Y(0), X(0), Y(CLOTH_H)))
for _sx in (-1, 1):
    s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (
        X(_sx * X_SPLIT), Y(Y_OUT_LO), X(_sx * X_SPLIT), Y(Y_OUT_HI)))
s.append('</g>')

# 内侧块的布边：外侧块没盖到的那两段
s.append('<g id="FREEEDGE" stroke="%s" stroke-width="1.6" fill="none">' % GRAY)
for _sx in (-1, 1):
    s.append('  <path d="%s"/>' % bodywide.svg_path(
        bodywide.inner_rim_cmds(FAB_W, BODY_W, BODY_R, Y_ARM - SEAM_SA, Y_OUT_HI + SEAM_SA, 0.0, CLOTH_H, side=_sx), X, Y))
s.append('</g>')

# 对折线（肩线）
s.append('<g id="FOLD" stroke="%s" stroke-width="2.6" fill="none" stroke-dasharray="46 16 10 16">' % ORANGE)
s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (X(-HALF_S - 25), Y(Y_FOLD), X(HALF_S + 25), Y(Y_FOLD)))
s.append('</g>')

# 布纹（每幅一个）
s.append('<g id="GRAIN" stroke="%s" stroke-width="2.2" fill="none">' % GRAY)
for k in range(N_PANEL):
    cx = -HALF_S + FAB_W * (k + 0.5)
    if abs(cx) > X_SPLIT:
        y0, y1 = Y_OUT_LO + 40, Y_OUT_HI - 40
    else:
        y0, y1 = CLOTH_H * 0.26, CLOTH_H * 0.74
    s.append('  <path d="M %.1f %.1f L %.1f %.1f" marker-start="url(#ar)" marker-end="url(#ar)"/>'
             % (X(cx), Y(y0), X(cx), Y(y1)))
s.append('</g>')

# ── EC 矩领（矩领几何不变）────────────────────────────────────────
def _poly_main(pts, fill_op=None):
    _ps = " ".join("%.1f,%.1f" % (X(p[0]), Y(p[1])) for p in pts)
    if fill_op is not None:
        s.append('<polygon points="%s" fill="%s" fill-opacity="%.2f" stroke="none"/>' % (_ps, GREEN, fill_op))
    else:
        s.append('<polygon points="%s" fill="none" stroke="%s" stroke-width="2.2"/>' % (_ps, BLACK))
def _line_main(a, b, dash=False, w=2.2):
    s.append('  <path d="M %.1f %.1f L %.1f %.1f"%s stroke="%s" stroke-width="%.1f" fill="none"/>' % (
        X(a[0]), Y(a[1]), X(b[0]), Y(b[1]),
        ' stroke-dasharray="18 12"' if dash else '', GREEN, w))
s.append('<g id="COLLAR_BAND">')
for _bd in _BANDS:
    for _q in _bd["fills"]:
        _poly_main(_q, 0.14)
_poly_main(_SHOULDER["quad"], 0.14)
for _bd in _BANDS:
    for _a, _b in _bd["free"]:
        _line_main(_a, _b, dash=True, w=2.6)
    for _a, _b in _bd["seams"]:
        _line_main(_a, _b, w=2.2)
for _a, _b in _SHOULDER["free"]:
    _line_main(_a, _b, dash=True, w=2.6)
for _a, _b in _SHOULDER["seams"]:
    _line_main(_a, _b, w=2.2)
s.append('</g>')

# 新领口 PP′D′D
s.append('<g id="NECK" stroke="%s" stroke-width="3.6" fill="none">' % RED)
s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (X(SLIT_HALF), Y(Y_FOLD), X(-SLIT_HALF), Y(Y_FOLD)))
s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (X(SLIT_HALF), Y(Y_FOLD), X(DX), Y(DY)))
s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (X(-SLIT_HALF), Y(Y_FOLD), X(-DX), Y(DY)))
s.append('</g>')
s.append('<g id="DD" stroke="%s" stroke-width="3.2" fill="none">' % BLACK)
s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (X(DX), Y(DY), X(-DX), Y(DY)))
s.append('</g>')

def _xmark(cx, cy, color, r):
    s.append('<g stroke="%s" stroke-width="2.8" fill="none">'
             '<path d="M %.1f %.1f L %.1f %.1f M %.1f %.1f L %.1f %.1f"/>'
             '<circle cx="%.1f" cy="%.1f" r="5" fill="%s"/></g>'
             % (color, cx - r, cy - r, cx + r, cy + r, cx - r, cy + r, cx + r, cy - r, cx, cy, color))
for sx in (-1, 1):
    _xmark(X(sx * SLIT_HALF), Y(Y_FOLD), RED, 16)
    _xmark(X(sx * DX), Y(DY), BLACK, 18)
    _xmark(X(sx * D1_X), Y(0), BLACK, 18)
_xmark(X(0), Y(_DD_TOP), BLACK, 14)
_xmark(X(_W), Y(DY), BLACK, 14)
_xmark(X(0), Y(DY), BLUE, 14)
_xmark(X(0), Y(0), BLUE, 14)
s.append('<g font-family="sans-serif" font-size="30" font-weight="600">')
s.append('  <text x="%.1f" y="%.1f" fill="%s">P</text>' % (X(-SLIT_HALF) - 46, Y(Y_FOLD) - 24, RED))
s.append('  <text x="%.1f" y="%.1f" fill="%s">P′</text>' % (X(SLIT_HALF) + 22, Y(Y_FOLD) - 24, RED))
s.append('  <text x="%.1f" y="%.1f" fill="%s">D</text>' % (X(-DX) - 52, Y(DY) - 20, BLACK))
s.append('  <text x="%.1f" y="%.1f" fill="%s">D′</text>' % (X(DX) + 24, Y(DY) - 20, BLACK))
s.append('  <text x="%.1f" y="%.1f" fill="%s">D1</text>' % (X(-D1_X) - 62, Y(0) - 26, BLACK))
s.append('  <text x="%.1f" y="%.1f" fill="%s">D2</text>' % (X(D1_X) + 22, Y(0) - 26, BLACK))
s.append('  <text x="%.1f" y="%.1f" fill="%s">E</text>' % (X(0) + 20, Y(_DD_TOP) + 36, BLACK))
s.append('  <text x="%.1f" y="%.1f" fill="%s">C</text>' % (X(_W) + 26, Y(DY) - 12, BLACK))
s.append('  <text x="%.1f" y="%.1f" fill="%s">O′</text>' % (X(0) + 18, Y(DY) + 44, BLUE))
s.append('  <text x="%.1f" y="%.1f" fill="%s">O</text>' % (X(0) + 18, Y(0) - 34, BLUE))
s.append('</g>')

# ---- 标题与说明 ----
s.append('<g font-family="sans-serif" fill="%s">' % BLACK)
s.append('  <text x="%.1f" y="96" font-size="52" font-weight="600">深衣 V4 · 矩领（EC 交叉版）· 基底＝V1B（四块布双长，无裳）</text>' % MARGIN)
s.append('  <text x="%.1f" y="150" font-size="30" fill="%s">V1B 四块布双长：内侧块×2（经向 2×衣身长）＋外侧块×2（经向 2×接袖长）· 幅宽 500 · 共用折线 · 前中开口 x=0（DD′→摆，不缝合）· 领口 PP′D′D：NECK_W %d／PD %d／LL_W %d／COLLAR_W %d</text>'
         % (MARGIN, GRAY, round(NECK_W), round(PD), round(LL_W), round(COLLAR_W)))
s.append('  <text x="%.1f" y="200" font-size="30" fill="%s">通袖 %d ＝ %d 幅 × %.0f ｜ 衣身长 %d（对折后）｜ 接袖长 %d（袖口高；袖底 y=%.0f）｜ 衣身宽 %d（袖底以下单侧）｜ 领条长 %.1f</text>'
         % (MARGIN, GRAY, round(S), N_PANEL, FAB_W, round(L_BODY), round(JS), Y_ARM,
            round(BODY_W), round(COLLAR_L)))
s.append('  <text x="%.1f" y="244" font-size="30" fill="%s">缝份：中缝 %d ／ 袖口 %d ／ 侧缝 %d ／ 下摆 %d ／ 袖底缝 %d ／ 对折 0 ⇒ 成衣通袖 %d × 衣长 %d（毛样长度向外加 20）</text>'
         % (MARGIN, GRAY, round(SEAM_SA), round(CUFF_SA), round(SEAM_SA), round(HEM_SA),
            round(SEAM_SA), round(FINISHED_S), round(L_BODY)))
s.append('  <text x="%.1f" y="%.1f" font-size="30" fill="%s">EC 矩领：P(±%.0f, %.0f) → D(±%.1f, %.1f) → DD′ 封口 ｜ E=(0, %.1f) ｜ C=(±%.0f, %.1f) ｜ 45° EC 交叉（右带压左带）｜ 领条 %.1f × %d</text>'
         % (MARGIN, 288, GRAY, SLIT_HALF, Y_FOLD, DX, DY, _DD_TOP, _W, DY, COLLAR_L, COLLAR_W))
s.append('</g>')

ly = MAIN_OY + CLOTH_H + 60
s.append('<g font-family="sans-serif" font-size="30" fill="%s">' % GRAY)
s.append('  <text x="%.1f" y="%.1f">┄ 拼幅缝：中缝 x=0（通高）、内外缝 x=±500（只在外侧块那一段）｜ ┈ 对折线＝肩线 y=%d（四块共用）｜ — 前中开口 x=0 从 DD′ 到下摆不缝合</text>' % (MARGIN, ly, round(Y_FOLD)))
s.append('  <text x="%.1f" y="%.1f">— 领口 P→D→D′→P′（新领口）；— 绿／黑 领条带＝EC 交叉版（右带压左带）；— 点：P/P′/D/D′/E/C/O′/O/D1/D2</text>' % (MARGIN, ly + 46))
s.append('  <text x="%.1f" y="%.1f">╌ 净样＝成衣边：中缝 10、袖口 20、侧缝 10、下摆 20、袖底缝 10 ｜ 圆角毛样 R%.1f／净样 R%.1f</text>' % (MARGIN, ly + 92, BODY_R, R_NET))
s.append('  <text x="%.1f" y="%.1f">接袖长 %d＝肩线→袖底（折后袖口高）；衣身宽 %d＝袖底以下单侧半宽（袖底及以上仍 %d）</text>' % (MARGIN, ly + 138, round(JS), round(BODY_W), round(FAB_W)))
s.append('</g>')

# ---- 副图：成衣平铺（V1B 基底）----
s.append('<g id="FLAT" stroke="%s" stroke-width="3" fill="none" stroke-linejoin="round">' % BLACK)
s.append('  <path d="%s"/>' % bodywide.svg_path(
    bodywide.flat_cmds(HALF_S, Y_ARM, L_BODY, BODY_W, FAB_W, BODY_R), X, F))
s.append('</g>')

_D0 = Y_FOLD - DY
s.append('<g id="NECK_FLAT" stroke="%s" stroke-width="2.6" fill="none" stroke-dasharray="16 10">' % BLACK)
for sx in (-1, 1):
    s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (FX(sx * SLIT_HALF), FY(0), FX(sx * DX), FY(_D0)))
s.append('</g>')
s.append('<g id="CENTER" stroke="%s" fill="none">' % BLACK)
s.append('  <path d="M %.1f %.1f L %.1f %.1f" stroke-width="2.6" stroke-dasharray="16 10"/>' % (FX(-DX), FY(_D0), FX(DX), FY(_D0)))
s.append('  <path d="M %.1f %.1f L %.1f %.1f" stroke-width="1.8" stroke-dasharray="26 14"/>' % (FX(0), FY(0), FX(0), FY(L_BODY)))
s.append('</g>')

def _line_flat(a, b, dash=False, w=2.2):
    s.append('  <path d="M %.1f %.1f L %.1f %.1f"%s stroke="%s" stroke-width="%.1f" fill="none"/>' % (
        FX(a[0]), FY(Y_FOLD - a[1]), FX(b[0]), FY(Y_FOLD - b[1]),
        ' stroke-dasharray="14 10"' if dash else '', BLACK, w))
s.append('<g id="COLLAR_BAND_FLAT" fill="none">')
for _bd in _BANDS:
    for _a, _b in _bd["free"]:
        _line_flat(_a, _b)
    for _a, _b in _bd["seams"]:
        _line_flat(_a, _b)
for _a, _b in _SHOULDER["free"]:
    _line_flat(_a, _b, dash=True)
for _a, _b in _SHOULDER["seams"]:
    _line_flat(_a, _b, dash=True)
s.append('</g>')

s.append('<g font-family="sans-serif" fill="%s">' % BLACK)
s.append('  <text x="%.1f" y="%.1f" font-size="52" font-weight="600">③ 成衣平铺：EC 矩领 · V1B 基底（四块布双长）</text>' % (MARGIN, FTOP - 28))
s.append('  <text x="%.1f" y="%.1f" font-size="30" fill="%s">平铺高 %d ｜ 通袖 %d ｜ 接袖长 %d（袖底 y=%.0f）｜ 衣身宽 %d ｜ 领口宽 %d ｜ 领条宽 %d ｜ PD %d</text>'
         % (MARGIN, FTOP + FLAT_H + 80, GRAY, round(FLAT_H), round(S), round(JS), Y_ARM, round(BODY_W), round(NECK_W), round(LL_W), round(PD)))
s.append('</g>')

# ---- 领条裁片 ----
cp = [p for p in placed if p["name"] == "领条"][0]
s.append('<g id="CUT" stroke="%s" stroke-width="3" fill="none">' % BLACK)
s.append('  <path d="%s" stroke-dasharray="14 9" stroke-width="1.6"/>' % bodywide.svg_path(cp["cmds"], lambda x: x + cp["_ox"], lambda y: -y + cp["_oy"]))
s.append('  <path d="%s"/>' % bodywide.svg_path(cp.get("cmds_cut") or cp["cmds"], lambda x: x + cp["_ox"], lambda y: -y + cp["_oy"]))
for mk in cp.get("marks") or []:
    s.append('  <path d="M %.1f %.1f L %.1f %.1f" stroke-dasharray="30 8 6 8"/>' % (
        mk[0][0] + cp["_ox"], -mk[0][1] + cp["_oy"], mk[-1][0] + cp["_ox"], -mk[-1][1] + cp["_oy"]))
s.append('</g>')
s.append('<g font-family="sans-serif" fill="%s">' % BLACK)
s.append('  <text x="%.1f" y="%.1f" font-size="34" font-weight="600">④ 领条 ×1 ｜ %d × 裁宽 %d（成品 %d，沿点划线对折）｜ EC 矩领用（collar.py 统一算法）</text>'
         % (MARGIN, cp["_box"][1] - 30, round(COLLAR_L), round(2 * COLLAR_W), round(COLLAR_W)))
s.append('</g>')

# 100mm 标尺
bx0, by0 = MARGIN, TOTAL_H - 100
s.append('<g id="SCALE" stroke="%s" stroke-width="2.4" fill="none">' % BLACK)
for k in range(11):
    hh = 30 if k % 5 == 0 else 16
    s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (bx0 + k * 100, by0, bx0 + k * 100, by0 - hh))
s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (bx0, by0, bx0 + 1000, by0))
s.append('</g>')
s.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="26" fill="%s">100mm 校验标尺（打印后实测，误差应 ≤0.5mm）</text>'
         % (bx0, by0 + 46, BLACK))
s.append('<defs><marker id="ar" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="5" markerHeight="5" orient="auto-start-reverse"><path d="M1 1L9 5L1 9" fill="none" stroke="%s" stroke-width="1.4"/></marker></defs>' % GRAY)
s.append('</svg>')

HERE = os.path.dirname(os.path.abspath(__file__))
fp = os.environ.get("HANFU_OUT") or os.path.join(HERE, "深衣_V4_新领口.svg")
open(fp, "w", encoding="utf-8").write("\n".join(s))

_side = fp.rsplit(".", 1)[0] + ".pieces.json"
json.dump({
    "params": P,
    "resolved": {"S": S, "HALF_S": HALF_S, "X_SPLIT": X_SPLIT, "CLOTH_H": CLOTH_H, "OUT_H": OUT_H, "L_BODY": L_BODY,
                 "Y_FOLD": Y_FOLD, "FAB_W": FAB_W, "SLIT_HALF": SLIT_HALF,
                 "COLLAR_L": COLLAR_L, "COLLAR_W": COLLAR_W,
                 "JS": JS, "Y_OUT_LO": Y_OUT_LO, "BODY_W": BODY_W, "BODY_R": BODY_R, "R_NET": R_NET,
                 "Y_ARM": Y_ARM, "Y_OUT_HI": Y_OUT_HI, "FINISHED_S": FINISHED_S,
                 "PD": PD, "DX": DX, "DY": DY, "D1_X": D1_X, "DO_W": DO_W,
                 "LAPEL_W": LL_W, "LEAD_LEN": _LEAD_LEN, "LEAD_NOTCH": _LEAD_NOTCH,
                 "NECK_MODE": "ec", "D0": _D0, "Y_SEG1": Y_ARM, "Y_SEG2": CLOTH_H},
    "canvas": [CANVAS_W, TOTAL_H],
    "pieces": [{"name": p["name"], "qty": p["qty"], "ox": p["_ox"], "oy": p["_oy"],
                "box": list(p["_box"]), "cmds": p["cmds"], "grain": list(p["grain"]),
                "cmds_cut": p.get("cmds_cut"), "cmds_net": p.get("cmds_net"),
                "edge_kind": p.get("edge_kind"), "marks": p.get("marks"),
                "seam_info": p.get("seam_info"),
                "notches": [list(n) for n in p["notches"]]} for p in placed],
    "net_strips": [dict(st) for st in STRIPS],
    "seam_rule": dict(seam=SEAM_SA, hem=HEM_SA, cuff=CUFF_SA, fold=0.0,
                      finished_S=FINISHED_S),
}, open(_side, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print(json.dumps({"file": fp, "canvas": [CANVAS_W, round(TOTAL_H, 1)],
                  "S": S, "CLOTH_H": CLOTH_H, "L_BODY": L_BODY, "JS": JS, "Y_ARM": Y_ARM,
                  "BODY_W": BODY_W, "BODY_R": round(BODY_R, 2), "DX": round(DX, 2), "DY": round(DY, 2),
                  "COLLAR_L": round(COLLAR_L, 2), "LL_W": LL_W, "PD": PD},
                 ensure_ascii=False))
