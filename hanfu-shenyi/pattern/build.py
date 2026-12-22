# -*- coding: utf-8 -*-
"""
原始直领交襟衣（V1）· 裁片/排料图
────────────────────────────────────────────────────────────────
形制（孙韬《拒绝碰瓷，一篇文章说清楚西周矩领》过程图 ①②③）
  A = 直领对襟的剪裁 + 交襟的穿法
  ① 材料：内侧布 ×2（每块 1 幅 500）横拼 → 通袖 1000 × 布片高 2×衣长；**不接外侧布**
  ② 制作：上下对折（肩线折出，不另裁前片后片）→ 前中直接剪开两道（不折）→ 领条压边 → 上领条
  ③ 成衣：领襟一体、连肩；平铺是一条横带 + 中央竖起的领襟带

2026-12-20：V1 去掉外侧布（只留内侧布×2，通袖 1000），并新增两个旋钮：
  · 袖宽 SLEEVE_W（同 V1B 的接袖长 JS 作用）：肩线（对折线）→ 袖底＝折后袖口高；
    默认 313，范围 100–500（脚本另限 ≤ HALF_L）。袖底 y ＝ HALF_L − SLEEVE_W。
  · 衣身宽 BODY_W（同 V1B）：袖底以下单侧半宽（毛样），默认 500（不收窄），250–500。
    袖底及以上仍单侧 FAB_W＝500；只圆内凹角：毛样 R＝min(30, 500−BODY_W)，
    净样圆角 R+10；受袖口 20 内让所限时取可用余量（R_NET）。BODY_W=500 时无台阶无圆角。
  · 缝份（按口径）：中缝 10 ／ 袖口 20 ／ 侧缝 10 ／ 下摆 20 ／ 袖底缝 10 ／ 对折 0。
    （袖口段＝袖底以上外缘；侧缝段＝袖底以下外缘。）

已确认口径（2026-10-29）
  · 对折对称：折线上下各 624
  · 前中剪开线 ±80（间距 160），直接剪开、不折
  · 领条宽 / 领口宽等现行口径见 collar.py（2026-11-18 统一算法）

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
    N_PANEL=2,          # 拼幅数（只留内侧布×2，不接外侧布）
    HALF_L=624.0,       # 对折线上下各一段（对称对折）＝对折后衣长
    SLEEVE_W=313.0,     # ★袖宽（＝折后袖口高＝肩线到袖底的距离）
    BODY_W=500.0,       # ★衣身宽（袖底以下单侧半宽，毛样；袖底及以上仍 FAB_W）
    NECK_W=160.0,       # ★领口宽（旋钮）＝前中剪开两道之间的间距
    COLLAR_W=30.0,      # ★领条宽（旋钮）＝领宽＝立起高
)
P = dict(_DEF)
P.update(json.loads(os.environ.get("HANFU_PARAMS", "{}")))

FAB_W = P["FAB_W"]; N_PANEL = int(P["N_PANEL"])
HALF_L = float(P["HALF_L"]); SLEEVE_W = float(P["SLEEVE_W"]); BODY_W = float(P["BODY_W"])
NECK_W = P["NECK_W"]; COLLAR_W = P["COLLAR_W"]

if SLEEVE_W > HALF_L:
    raise SystemExit("袖宽 %.0f > 对折后衣长 %.0f：袖底掉到下摆下面，先调衣长或袖宽" % (SLEEVE_W, HALF_L))
if not (0.0 < BODY_W <= FAB_W + 1e-9):
    raise SystemExit("衣身宽 %.1f 越界：必须在 (0, 幅宽 %.0f] 内" % (BODY_W, FAB_W))

CLOTH_H = HALF_L * 2
Y_FOLD = HALF_L                 # 对折线 = 肩线
Y_ARM = HALF_L - SLEEVE_W       # 折后袖底（袖底以下＝衣身收窄段）
Y_OUT_HI = HALF_L + SLEEVE_W    # 袖底的展开镜像上界
HALF_S = FAB_W * N_PANEL / 2.0
S = HALF_S * 2                  # 通袖 1000
BODY_R = bodywide.eff_r(FAB_W, BODY_W, limit=Y_ARM)   # 毛样凹角半径

SLIT_HALF = NECK_W / 2.0             # 领口宽的一半 = 颈侧点到中缝
# 领条（古制统一算法）：开领＝颈侧点→下摆中点的弦；领条＝平行襟缘等宽带
_CG = collar.geom(SLIT_HALF, HALF_L, COLLAR_W)
EDGE_LEN, N_X, N_Y = _CG["edge"], _CG["nx"], _CG["ny"]
COLLAR_L, NTH, NECK_H = _CG["length"], _CG["top_half"], _CG["stand"]
LAPEL_FOLD = COLLAR_W                # 压边可见 = 带宽

# ── 缝份（2026-12-20，按口径）────────────────────────────────────
#   · 中缝 10（2 幅拼缝：两侧各让 10）
#   · 袖口 20（袖底以上外缘 = 自由边）
#   · 侧缝 10（袖底以下外缘）
#   · 下摆 20（长度向外加，毛样上下各 20）
#   · 袖底缝 10（台阶横边）
#   · 对折线 0
SEAM_SA, HEM_SA, CUFF_SA = 10.0, 20.0, 20.0
# 净样圆角：与毛样同心 R+10；受袖口 20 内让与侧缝 10 内让的可用余量所限时取小值。
if BODY_R > 0:
    R_NET = max(0.0, min(BODY_R + SEAM_SA, (FAB_W - CUFF_SA) - (BODY_W - SEAM_SA)))
else:
    R_NET = 0.0
FINISHED_S = S - 2 * SEAM_SA - 2 * CUFF_SA      # 成衣通袖 940（默认 500 幅宽）

# ── 裁片 ───────────────────────────────────────────────────────────
def body_inner():
    """内侧布 ×2：贴中缝 1 幅（500）× 经向 2×衣身长；袖底以下收窄到 BODY_W（毛样）。

    毛样轮廓＝ bodywide.inner_cmds：袖底以下外缘 x=BODY_W，以上 x=FAB_W；
    袖底平面（折后 y=Y_ARM）在展开片上下各有一处台阶（y=Y_ARM+HEM_SA−SEAM_SA /
    y=Y_OUT_HI+HEM_SA+SEAM_SA），内凹转角圆角毛样 BODY_R。
    """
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
        "cmds": _cut,
        "seams": [],
        "notches": [(0, HEM_SA), (SLIT_HALF, Y_FOLD + HEM_SA),
                    (FAB_W, Y_FOLD + HEM_SA), (FAB_W, Y_ARM + HEM_SA)],
        "dims": _dims,
    }


def collar_piece():
    """领条 ×1：领襟一体，直丝，整条不断开。

    成品宽 C ＝ COLLAR_W（立起高）→ 裁宽 2C，沿长度中线对折（中线只画不裁，缝份 0）。
    """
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
    """领条两端各 10 缝份，长边对折（0）。"""
    p = collar_piece()
    p["edge_kind"] = [("free", 0.0), ("seam", 10.0), ("free", 0.0), ("seam", 10.0)]
    net, cut, info = seam.allow_polygon(p["cmds"], p["edge_kind"])
    ok, msgs = seam.self_check(net, cut, p["edge_kind"])
    p["cmds_cut"] = seam.cmds_of(cut)
    p["seam_info"] = dict(ok=ok, msgs=msgs, segments=info["segments"])
    if not ok:
        raise SystemExit("领条缝份自检失败：%s" % "；".join(msgs))
    return p


PIECES = [body_inner(), collar_with_seam()]

# 内侧布：净样轮廓（片内坐标，含袖口 20／侧缝 10／中缝 10／下摆 20／袖底缝 10 的内让）
for _p in PIECES:
    if _p["name"] == "内侧布":
        _p["cmds_net"] = [bodywide.inner_cmds(
            SEAM_SA, FAB_W - CUFF_SA, BODY_W - SEAM_SA, R_NET,
            Y_ARM + HEM_SA, Y_OUT_HI + HEM_SA, HEM_SA, HEM_SA + CLOTH_H)]
        if BODY_R > 0:
            _p["seam_info"] = dict(ok=True, mode="bodywide", msgs=[
                "净样：中缝 10、袖口 20、侧缝 10、下摆 20、袖底缝 10；袖底以下单侧 %d（毛样）/%d（净样）"
                % (round(BODY_W), round(BODY_W - SEAM_SA)),
                "凹角圆角：毛样 R%.0f、净样同心 R%.2f；袖底及以上仍 %d"
                % (BODY_R, R_NET, round(FAB_W))])
        else:
            _p["seam_info"] = dict(ok=True, mode="rect",
                                   msgs=["净样：中缝 10、袖口 20、下摆 20；衣身宽 %d（未收窄）" % round(BODY_W)])


def net_strips():
    """整衣图上的净样条带（x 范围，图内坐标）。BODY_W<500 时净样含圆角台阶，以 cmds_net 为准。"""
    out = []
    for k in range(N_PANEL):
        x0 = -HALF_S + FAB_W * k + (CUFF_SA if k == 0 else SEAM_SA)
        x1 = -HALF_S + FAB_W * (k + 1) - (CUFF_SA if k == N_PANEL - 1 else SEAM_SA)
        out.append(dict(idx=k + 1, x0=x0, x1=x1, y0=0.0, y1=CLOTH_H,
                        net_w=x1 - x0,
                        cmds=[["M", [x0, 0.0]], ["L", [x1, 0.0]],
                              ["L", [x1, CLOTH_H]], ["L", [x0, CLOTH_H]], ["Z"]]))
    return out


STRIPS = net_strips()

# ── 布局 ───────────────────────────────────────────────────────────
MARGIN = 150.0
CANVAS_W = 2400.0
MAIN_OX = CANVAS_W / 2.0
MAIN_OY = 330.0                       # 主图顶（画布 y）
LEG_H = 430.0                         # 图例区高
FLAT_OY = MAIN_OY + CLOTH_H + LEG_H + 190
FLAT_H = HALF_L
COLLAR_OY = FLAT_OY + FLAT_H + 520
TOTAL_H = COLLAR_OY + 2 * COLLAR_W + 260

placed = []
for p in PIECES:
    if p["name"] == "内侧布":
        p["_ox"], p["_oy"] = MAIN_OX, MAIN_OY
        p["_box"] = (MAIN_OX - FAB_W, MAIN_OY, MAIN_OX + FAB_W, MAIN_OY + CLOTH_H + 2 * HEM_SA)
    else:
        p["_ox"], p["_oy"] = MARGIN, COLLAR_OY
        p["_box"] = (MARGIN, COLLAR_OY, MARGIN + COLLAR_L, COLLAR_OY + 2 * COLLAR_W)
    placed.append(p)

# ── SVG ────────────────────────────────────────────────────────────
BLACK, RED, BLUE, GRAY, GREEN, ORANGE = "#1a1a1a", "#b3241c", "#1a4d8f", "#6f6f6f", "#1d6b3a", "#b85400"
s = []
s.append('<?xml version="1.0" encoding="UTF-8"?>')
s.append('<svg xmlns="http://www.w3.org/2000/svg" width="%dmm" height="%dmm" viewBox="0 0 %d %d">'
         % (CANVAS_W, TOTAL_H, CANVAS_W, TOTAL_H))
s.append('<title>原始直领交襟衣 · 裁片与制作（V1）</title>')
s.append('<rect width="100%" height="100%" fill="#ffffff"/>')

def X(x): return x + MAIN_OX
def Y(y): return MAIN_OY + (CLOTH_H - y)

# ---- 主图：内侧布 ×2（不接外侧布）----
s.append('<g id="CLOTH" stroke="%s" stroke-width="3" fill="none" stroke-linejoin="round">' % BLACK)
for _sx in (-1, 1):
    s.append('  <path d="%s"/>' % bodywide.svg_path(
        bodywide.inner_cmds(0.0, FAB_W, BODY_W, BODY_R,
                            Y_ARM - SEAM_SA, Y_OUT_HI + SEAM_SA,
                            -HEM_SA, CLOTH_H + HEM_SA,
                            side=_sx, close=False), X, Y))
s.append('</g>')

# 净样（成衣边）：2 幅各一条 —— 中缝 10、袖口 20、侧缝 10、下摆 20、袖底缝 10
s.append('<g id="NET" stroke="%s" stroke-width="1.6" fill="none" stroke-dasharray="16 10" opacity="0.9">' % BLUE)
for _sx in (-1, 1):
    s.append('  <path d="%s"/>' % bodywide.svg_path(
        bodywide.inner_cmds(SEAM_SA, FAB_W - CUFF_SA, BODY_W - SEAM_SA, R_NET,
                            Y_ARM, Y_OUT_HI, 0.0, CLOTH_H, side=_sx), X, Y))
s.append('</g>')

# 拼幅缝：2 匹的幅界 x=0（中缝，通高）
s.append('<g id="SEAM" stroke="%s" stroke-width="1.8" fill="none">' % BLACK)
s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (X(0), Y(CLOTH_H), X(0), Y(0)))
s.append('</g>')

# 上下对折线（肩线）
s.append('<g id="FOLD" stroke="%s" stroke-width="2.6" fill="none" stroke-dasharray="46 16 10 16">' % ORANGE)
s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (X(-HALF_S - 25), Y(Y_FOLD), X(HALF_S + 25), Y(Y_FOLD)))
s.append('</g>')

# 前中剪开线（两道，红色实线 + 剪刀标记）
s.append('<g id="SLIT" stroke="%s" stroke-width="3.4" fill="none">' % RED)
for sx in (-1, 1):
    s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (X(sx * SLIT_HALF), Y(HALF_L), X(0.0), Y(0)))
s.append('</g>')
for sx in (-1, 1):
    cx, cy = X(sx * SLIT_HALF), Y(HALF_L)
    s.append('<g stroke="%s" stroke-width="2.4" fill="none">'
             '<path d="M %.1f %.1f L %.1f %.1f M %.1f %.1f L %.1f %.1f"/>'
             '<circle cx="%.1f" cy="%.1f" r="6"/><circle cx="%.1f" cy="%.1f" r="6"/></g>'
             % (RED, cx - 14, cy - 30, cx + 4, cy - 10, cx + 14, cy - 30, cx - 4, cy - 10,
                cx - 17, cy - 35, cx + 17, cy - 35))

# 压边线（领条压边外沿；剪开后不折，靠领条压住毛边）
s.append('<g id="LAPELFOLD" stroke="%s" stroke-width="2.6" fill="none" stroke-dasharray="18 12">' % GREEN)
for sx in (-1, 1):
    ox, oy = sx * (SLIT_HALF + N_X * COLLAR_W), Y_FOLD + N_Y * COLLAR_W
    qx, qy = sx * (N_X * COLLAR_W), N_Y * COLLAR_W
    s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (X(ox), Y(oy), X(qx), Y(qy)))
    s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (
        X(sx * SLIT_HALF), Y(Y_FOLD - 120), X(ox), Y(oy)))
s.append('</g>')

# 布纹（每幅一个，经向竖直，双向）
s.append('<g id="GRAIN" stroke="%s" stroke-width="2.2" fill="none">' % GRAY)
for k in range(N_PANEL):
    cx = -HALF_S + FAB_W * (k + 0.5)
    y0, y1 = CLOTH_H * 0.26, CLOTH_H * 0.74
    s.append('  <path d="M %.1f %.1f L %.1f %.1f" marker-start="url(#ar)" marker-end="url(#ar)"/>'
             % (X(cx), Y(y0), X(cx), Y(y1)))
s.append('</g>')

# 标题与说明
s.append('<g font-family="sans-serif" fill="%s">' % BLACK)
s.append('  <text x="%.1f" y="%.1f" font-size="52" font-weight="600">原始直领交襟衣 · ① 材料与 ② 制作（V1）</text>' % (MARGIN, 96))
s.append('  <text x="%.1f" y="%.1f" font-size="30" fill="%s">2 幅拼幅（内侧布×2）· 不接外侧布 · 上下对折成前后 · 开领＝颈侧点→下摆中点的弦（领口宽 %d）· 领条宽 %d（立起＝带宽，露出后片 %d）</text>'
         % (MARGIN, 150, GRAY, round(NECK_W), round(COLLAR_W), round(NECK_W - 2 * COLLAR_W)))
s.append('  <text x="%.1f" y="%.1f" font-size="30" fill="%s">通袖 %d ＝ %d 幅 × %.0f ｜ 布片高 %d ＝ 对折线上下各 %d ｜ 袖宽 %d（袖底 y=%d）｜ 衣身宽 %d（袖底以下单侧）｜ 剪口间距 %d</text>'
         % (MARGIN, 200, GRAY, round(S), N_PANEL, FAB_W, round(CLOTH_H), round(HALF_L),
            round(SLEEVE_W), round(Y_ARM), round(BODY_W), round(SLIT_HALF * 2)))
s.append('  <text x="%.1f" y="%.1f" font-size="30" fill="%s">缝份：中缝 %d ／ 袖口 %d ／ 侧缝 %d ／ 下摆 %d ／ 袖底缝 %d ／ 对折 %d ⇒ 成衣通袖 %d × 衣长 %d（毛样长度向外加 20）</text>'
         % (MARGIN, 244, GRAY, round(SEAM_SA), round(CUFF_SA), round(SEAM_SA), round(HEM_SA),
            round(SEAM_SA), 0, round(FINISHED_S), round(HALF_L)))
s.append('</g>')

# 图例
ly = Y(0) + 130
s.append('<g font-family="sans-serif" font-size="30" fill="%s"><text x="%.1f" y="%.1f">— 拼幅缝：中缝 x=0（2 幅横拼，沿此裁开）</text></g>'
         % (BLACK, MARGIN, ly))
s.append('<g font-family="sans-serif" font-size="30" fill="%s"><text x="%.1f" y="%.1f">┈ 上下对折线（肩线折出，不另裁前片后片）</text></g>'
         % (ORANGE, MARGIN, ly + 46))
s.append('<g font-family="sans-serif" font-size="30" fill="%s"><text x="%.1f" y="%.1f">— 前中剪开线（从对折线剪到下摆，两道）</text></g>'
         % (RED, MARGIN, ly + 92))
s.append('<g font-family="sans-serif" font-size="30" fill="%s"><text x="%.1f" y="%.1f">┈ 领条内缘（平行于襟缘弦、内让 %d）</text></g>'
         % (GREEN, MARGIN, ly + 138, round(COLLAR_W)))
s.append('<g font-family="sans-serif" font-size="30" fill="%s"><text x="%.1f" y="%.1f">╌ 净样＝成衣边：中缝 10、袖口 20、侧缝 10、下摆 20、袖底缝 10 ｜ 圆角毛样 R%.1f／净样 R%.1f</text></g>'
         % (BLUE, MARGIN, ly + 184, BODY_R, R_NET))
s.append('<g font-family="sans-serif" font-size="30" fill="%s"><text x="%.1f" y="%.1f">袖宽 %d＝肩线→袖底（折后袖口高）；衣身宽 %d＝袖底以下单侧半宽（袖底及以上仍 %d）</text></g>'
         % (BLACK, MARGIN, ly + 230, round(SLEEVE_W), round(BODY_W), round(FAB_W)))

# ---- 副图：成衣平铺 ----
FY = FLAT_OY
def F(y): return FY + (FLAT_H - y)

s.append('<g id="FLAT" stroke="%s" stroke-width="3" fill="none" stroke-linejoin="round">' % BLACK)
s.append('  <path d="%s"/>' % bodywide.svg_path(
    bodywide.flat_cmds(HALF_S, Y_ARM, HALF_L, BODY_W, FAB_W, BODY_R), X, F))
s.append('</g>')

s.append('<g id="FSEAM" stroke="%s" stroke-width="1.8" fill="none">' % BLACK)
s.append('  <path d="M %.1f %.1f L %.1f %.1f" stroke-dasharray="24 14"/>' % (X(0.0), F(0), X(0.0), F(HALF_L)))
for sx in (-1, 1):
    s.append('  <path d="M %.1f %.1f L %.1f %.1f" stroke-width="3"/>  # 外露襟缘＝V口：实线' % (
        X(sx * SLIT_HALF), F(HALF_L), X(0.0), F(0)))
for sx in (-1, 1):
    s.append('  <path d="M %.1f %.1f L %.1f %.1f" stroke-width="1.8" stroke-dasharray="16 10"/>' % (
        X(sx * (SLIT_HALF + N_X * COLLAR_W)), F(HALF_L) - N_Y * COLLAR_W,
        X(sx * N_X * COLLAR_W), F(0) + N_Y * COLLAR_W))
s.append('</g>')

s.append('<g id="FCOLLAR" stroke="%s" stroke-width="3" fill="none">' % BLACK)
s.append('  <path d="M %.1f %.1f L %.1f %.1f L %.1f %.1f L %.1f %.1f Z"/>' % (
    X(-SLIT_HALF), F(HALF_L), X(-NTH), F(HALF_L) - NECK_H,
    X(NTH), F(HALF_L) - NECK_H, X(SLIT_HALF), F(HALF_L)))
s.append('</g>')

s.append('<g font-family="sans-serif" fill="%s">' % BLACK)
s.append('  <text x="%.1f" y="%.1f" font-size="52" font-weight="600">③ 成衣平铺：领襟一体，连肩接袖（2 幅，不接外侧布）</text>' % (MARGIN, FLAT_OY + FLAT_H + 105))
s.append('  <text x="%.1f" y="%.1f" font-size="30" fill="%s">平铺高 %d ｜ 通袖 %d ｜ 袖宽 %d（袖底 y=%d）｜ 衣身宽 %d ｜ 前中：| 领条 %d | 露出后片 %d（后中缝居中）| 领条 %d |</text>'
         % (MARGIN, FLAT_OY + FLAT_H + 155, GRAY, round(FLAT_H), round(S), round(SLEEVE_W), round(Y_ARM),
            round(BODY_W), round(COLLAR_W), round(NECK_W - 2 * COLLAR_W), round(COLLAR_W)))
s.append('  <text x="%.1f" y="%.1f" font-size="30" fill="%s">顶部 = 领条在领口向上折转（底 %d → 顶 %.0f，露出 %.0f）</text>'
         % (MARGIN, FLAT_OY + FLAT_H + 198, GRAY, round(NECK_W), round(NTH * 2), round(NECK_H)))
s.append('</g>')

# ---- 领条裁片 ----
cp = [p for p in placed if p["name"] == "领条"][0]
s.append('<g id="CUT" stroke="%s" stroke-width="3" fill="none">' % BLACK)
s.append('  <path d="%s" stroke-dasharray="14 9" stroke-width="1.6"/>' % bodywide.svg_path(cp["cmds"], lambda x: x + cp["_ox"], lambda y: -y + cp["_oy"]))
s.append('  <path d="%s"/>' % bodywide.svg_path(cp.get("cmds_cut") or cp["cmds"], lambda x: x + cp["_ox"], lambda y: -y + cp["_oy"]))
for mk in cp.get("marks") or []:      # 对折线（点划线）：只画不裁，缝份 0
    s.append('  <path d="M %.1f %.1f L %.1f %.1f" stroke-dasharray="30 8 6 8"/>' % (
        mk[0][0] + cp["_ox"], -mk[0][1] + cp["_oy"], mk[-1][0] + cp["_ox"], -mk[-1][1] + cp["_oy"]))
s.append('</g>')
s.append('<g font-family="sans-serif" fill="%s">' % BLACK)
s.append('  <text x="%.1f" y="%.1f" font-size="34" font-weight="600">④ 领条 ×1 ｜ %d × 裁宽 %d（成品 %d，沿点划线对折）｜ 一条直的，成型后呈倒 U：左襟 → 绕颈 → 右襟</text>'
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
fp = os.environ.get("HANFU_OUT") or os.path.join(HERE, "原始直领交襟衣_V1.svg")
open(fp, "w", encoding="utf-8").write("\n".join(s))

_side = fp.rsplit(".", 1)[0] + ".pieces.json"
json.dump({
    "params": P,
    "resolved": {"S": S, "HALF_S": HALF_S, "CLOTH_H": CLOTH_H, "HALF_L": HALF_L,
                 "Y_FOLD": Y_FOLD, "FAB_W": FAB_W, "SLIT_HALF": SLIT_HALF,
                 "LAPEL_FOLD": LAPEL_FOLD, "COLLAR_L": COLLAR_L, "COLLAR_W": COLLAR_W,
                 "SLEEVE_W": SLEEVE_W, "BODY_W": BODY_W, "BODY_R": BODY_R, "R_NET": R_NET,
                 "Y_ARM": Y_ARM, "Y_OUT_HI": Y_OUT_HI, "FINISHED_S": FINISHED_S},
    "canvas": [CANVAS_W, TOTAL_H],
    "pieces": [{"name": p["name"], "qty": p["qty"], "ox": p["_ox"], "oy": p["_oy"],
                "box": list(p["_box"]), "cmds": p["cmds"], "grain": list(p["grain"]),
                "cmds_cut": p.get("cmds_cut"), "cmds_net": p.get("cmds_net"),
                "edge_kind": p.get("edge_kind"), "marks": p.get("marks"),
                "seam_info": p.get("seam_info"),
                "notches": [list(n) for n in p["notches"]]} for p in placed],
    "net_strips": [{k: v for k, v in st.items() if k != "cmds"} for st in STRIPS],
    "seam_rule": dict(seam=SEAM_SA, hem=HEM_SA, cuff=CUFF_SA, fold=0.0,
                      finished_S=FINISHED_S, finished_L=HALF_L),
}, open(_side, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print(json.dumps({"file": fp, "canvas": [CANVAS_W, round(TOTAL_H, 1)],
                  "S": S, "CLOTH_H": CLOTH_H, "HALF_L": HALF_L, "SLEEVE_W": SLEEVE_W, "Y_ARM": Y_ARM,
                  "BODY_W": BODY_W, "BODY_R": round(BODY_R, 2), "R_NET": round(R_NET, 2),
                  "SLIT": [SLIT_HALF, LAPEL_FOLD]}, ensure_ascii=False))
