# -*- coding: utf-8 -*-
"""
原始直领交襟衣（V1）· 裁片/排料图
────────────────────────────────────────────────────────────────
形制（孙韬《拒绝碰瓷，一篇文章说清楚西周矩领》过程图 ①②③）
  A = 直领对襟的剪裁 + 交襟的穿法
  ① 材料：4 匹拼幅成一块长方布 —— 横为通袖，竖为衣长 ×2
  ② 制作：**上下对折**（肩线折出，不另裁前片后片）→ **前中直接剪开两道（不折）** → 领条压边 → 上领条
  ③ 成衣：领襟一体、连肩接袖 —— 平铺是一条横带 + 中央竖起的领襟带

已确认口径（2026-10-29）
  · 对折对称：折线上下各 624
  · 前中剪开线 ±80（间距 160），直接剪开、不折；领条压在两边，每边可见 40，中间露出后片 80
  · 领条 1700 × 95，缝在中央带子上 = 领襟一体

像素标定（fig_原始直领交襟衣_三步.png，原存 03-原始直领交襟衣_古制/三步图/（原图未入库））
  1 幅 = 234.8 px ＝ 500 mm（汉代整幅 2尺2寸≈506）→ 2.129 mm/px
  布片 939×587 px → 2000×1248 mm；剪口间距 75 px → 160 mm；领条 44 px → 95 mm

坐标系：服饰坐标 x 右为正、y 上为正，原点 = 布片下边中点
"""
import math, os, json
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import collar
import seam

_DEF = dict(
    FAB_W=500.0,        # 单幅宽
    N_PANEL=4,          # 拼幅数
    HALF_L=624.0,       # 对折线上下各一段（对称对折）
    NECK_W=160.0,       # ★领口宽（旋钮）＝前中剪开两道之间的间距
    COLLAR_W=30.0,      # ★领条宽（旋钮）＝领宽＝立起高（与 V2/V3 同一算法，见 pattern/collar.py）
)
P = dict(_DEF)
P.update(json.loads(os.environ.get("HANFU_PARAMS", "{}")))

FAB_W = P["FAB_W"]; N_PANEL = int(P["N_PANEL"])
HALF_L = P["HALF_L"]
NECK_W = P["NECK_W"]; COLLAR_W = P["COLLAR_W"]
SLIT_HALF = NECK_W / 2.0             # 领口宽的一半 = 颈侧点到中缝
# 领条（古制统一算法）：开领＝颈侧点→下摆中点的弦；领条＝平行襟缘等宽带
_CG = collar.geom(SLIT_HALF, HALF_L, COLLAR_W)
EDGE_LEN, N_X, N_Y = _CG["edge"], _CG["nx"], _CG["ny"]
COLLAR_L, NTH, NECK_H = _CG["length"], _CG["top_half"], _CG["stand"]
LAPEL_FOLD = COLLAR_W                # 压边可见 = 带宽

CLOTH_H = HALF_L * 2
Y_FOLD = HALF_L                 # 对折线 = 肩线
HALF_S = FAB_W * N_PANEL / 2.0
S = HALF_S * 2

# ── 缝份（2026-11-30）：**布即毛样，缝份向内让**，不外加布 ────────────────
# 4 幅拼成。**两个方向的口径不一样**（2026-11-30 用户纠正）：
#   · **宽度（通袖）硬约束 2000＝4 幅**，缝份只能从布里让：
#       幅缝两侧各 10（3 条 → 60）、左右通袖端（袖口）20（2 条 → 40）
#       ⇒ 成衣通袖 = 2000 − 60 − 40 = **1900**
#   · **长度（衣长）可以接长**，缝份往外加，**两端都加**（只加一头会让折线偏）：
#       下摆 20、袖底缝 10 都加在布的上下两侧 ⇒ 净衣长仍是 **624**，
#       毛样高 = 1248 + 2×20 = 1288（|x|<500），袖底缝段 = 1248 + 2×10 = 1268（|x|>500）
#   · 对折线（肩线）0
HEM_SA, SEAM_SA, END_SA = 20.0, 10.0, 20.0

# 毛样（裁剪线）＝**规整矩形**，每条边一条直线：长度方向统一按外缘 20 外放
#   （下摆 20、袖底缝 10 —— 多出的 10 在缝合时剪掉；缝份差异只体现在净样/标注上，
#    不把毛样做成折线，否则裁布线与实际布边对不上）
CUT_PTS = [(-HALF_S, -HEM_SA), (HALF_S, -HEM_SA),
           (HALF_S, CLOTH_H + HEM_SA), (-HALF_S, CLOTH_H + HEM_SA)]
CUT_CMDS = [("M", CUT_PTS[0])] + [("L", q) for q in CUT_PTS[1:]] + [("Z",)]

# ── 裁片 ───────────────────────────────────────────────────────────
def body_blank():
    """衣身连袖片 ×1：4 匹横拼，整块不裁肩，上下对折成前后"""
    cmds = [("M", (-HALF_S, 0)), ("L", (HALF_S, 0)),
            ("L", (HALF_S, CLOTH_H)), ("L", (-HALF_S, CLOTH_H)), ("Z",)]
    return {
        "name": "衣身连袖片", "qty": 1, "grain": (0, 1), "cmds": cmds,
        "seam_info": dict(ok=True, mode="strips", segments=N_PANEL,
                          msgs=["毛样＝规整矩形，长度方向统一外放 20（下摆 20／袖底缝 10，差的 10 剪掉）；"
                                "净样＝%d 幅条带：幅缝各 %.0f、袖口 %.0f（宽向内让）⇒ 成衣 %.0f×%.0f"
                                % (N_PANEL, SEAM_SA, END_SA,
                                   S - 3 * 2 * SEAM_SA - 2 * END_SA, HALF_L)]),
        "cmds_cut": CUT_CMDS,
        "seams": [],
        "notches": [(-SLIT_HALF, 0), (SLIT_HALF, 0),
                    (-HALF_S, Y_FOLD), (0, Y_FOLD), (HALF_S, Y_FOLD)],
        "dims": [("L", (-HALF_S, 0), (HALF_S, 0), "通袖 %d（%d 幅 × %.0f）" % (round(S), N_PANEL, FAB_W)),
                 ("L", (HALF_S + 45, 0), (HALF_S + 45, CLOTH_H), "布片高 %d" % round(CLOTH_H)),
                 ("L", (HALF_S + 120, 0), (HALF_S + 120, Y_FOLD), "对折后衣长 %d" % round(HALF_L))],
    }


def collar():
    """领条 ×1：领襟一体，直丝，整条不断开。

    成品宽 C ＝ COLLAR_W（立起高）→ **裁宽 2C**，沿长度中线对折（中线只画不裁，缝份 0）。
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




def net_strips():
    """4 幅的**净样（成衣）边**：每幅一条。
    x：外侧端 20（袖口）、幅缝处 10；
    y：中间幅 20（下摆）、外侧幅 10（袖底缝，与镜像片缝合）。"""
    out = []
    for k in range(N_PANEL):
        x0 = -HALF_S + FAB_W * k + (END_SA if k == 0 else SEAM_SA)
        x1 = -HALF_S + FAB_W * (k + 1) - (END_SA if k == N_PANEL - 1 else SEAM_SA)
        y0, y1 = 0.0, CLOTH_H          # 净样到缝线为止；缝份加在布外（长度方向可接长）
        out.append(dict(
            idx=k + 1, x0=x0, x1=x1, y0=y0, y1=y1,
            net_w=x1 - x0,
            cmds=[["M", [x0, y0]], ["L", [x1, y0]], ["L", [x1, y1]], ["L", [x0, y1]], ["Z"]]))
    return out


STRIPS = net_strips()


def collar_with_seam():
    """领条：95 已是**含对折的裁宽**（成品约 47.5、图上可见 40），
    两条长边＝折边/净边（0），只有两端各放 10。"""
    p = collar()
    p["edge_kind"] = [("free", 0.0), ("seam", 10.0), ("free", 0.0), ("seam", 10.0)]
    net, cut, info = seam.allow_polygon(p["cmds"], p["edge_kind"])
    ok, msgs = seam.self_check(net, cut, p["edge_kind"])
    p["cmds_cut"] = seam.cmds_of(cut)
    p["seam_info"] = dict(ok=ok, msgs=msgs, segments=info["segments"])
    if not ok:
        raise SystemExit("领条缝份自检失败：%s" % "；".join(msgs))
    return p


PIECES = [body_blank(), collar_with_seam()]
# 衣身连袖片：净样＝4 幅条带（cmds 已是片内坐标，DXF/studio 直接用）
for _p in PIECES:
    if _p["name"] == "衣身连袖片":
        _p["cmds_net"] = [list(st["cmds"]) for st in STRIPS]

# ── 工具 ───────────────────────────────────────────────────────────
def flat(cmds):
    pts = []
    for c in cmds:
        if c[0] in ("M", "L"):
            pts.append((c[1][0], -c[1][1]))
        elif c[0] in ("C", "Q"):
            for p in c[1:]:
                pts.append((p[0], -p[1]))
    return pts

def bbox(cmds):
    pts = flat(cmds)
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)

def path_d(cmds, ox, oy):
    out = []
    for c in cmds:
        if c[0] == "M":
            out.append("M %.1f %.1f" % (c[1][0] + ox, -c[1][1] + oy))
        elif c[0] == "L":
            out.append("L %.1f %.1f" % (c[1][0] + ox, -c[1][1] + oy))
        elif c[0] == "C":
            a, b, e = c[1], c[2], c[3]
            out.append("C %.1f %.1f %.1f %.1f %.1f %.1f" % (
                a[0] + ox, -a[1] + oy, b[0] + ox, -b[1] + oy, e[0] + ox, -e[1] + oy))
        elif c[0] == "Z":
            out.append("Z")
    return " ".join(out)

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
    x0, y0, x1, y1 = bbox(p["cmds"])
    if p["name"] == "衣身连袖片":
        ox, oy = MAIN_OX, MAIN_OY
    else:
        ox, oy = MARGIN - x0, COLLAR_OY
    p["_ox"], p["_oy"] = ox, oy
    p["_box"] = (x0 + ox, y0 + oy, x1 + ox, y1 + oy)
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

# ---- 主图：布片 ----
s.append('<g id="CLOTH" stroke="%s" stroke-width="3" fill="none">' % BLACK)
# 毛样（裁剪线）＝规整矩形；缝份差异（下摆 20 / 袖底缝 10）在净样与标注里表达
_cut = CUT_PTS
s.append('  <path d="M %.1f %.1f %s Z"/>' % (
    X(_cut[0][0]), Y(_cut[0][1]),
    " ".join("L %.1f %.1f" % (X(q[0]), Y(q[1])) for q in _cut[1:])))
s.append('</g>')

# 净样（成衣）：4 幅各一条 —— 幅缝各让 10（3 条）、左右袖口各让 20；长度方向缝份加在布外、净样不含 ⇒ 通袖 1900、衣长 624
s.append('<g id="NET" stroke="%s" stroke-width="1.6" fill="none" stroke-dasharray="16 10" opacity="0.9">' % BLUE)
for st in STRIPS:
    s.append('  <path d="M %.1f %.1f L %.1f %.1f L %.1f %.1f L %.1f %.1f Z"/>' % (
        X(st["x0"]), Y(st["y0"]), X(st["x1"]), Y(st["y0"]),
        X(st["x1"]), Y(st["y1"]), X(st["x0"]), Y(st["y1"])))
s.append('</g>')

# 拼幅缝：4 匹的幅界，要裁开 —— 黑实线细一号，与黑外框区分
s.append('<g id="SEAM" stroke="%s" stroke-width="1.8" fill="none">' % BLACK)
for k in range(1, N_PANEL):
    xx = -HALF_S + FAB_W * k
    s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (X(xx), Y(CLOTH_H), X(xx), Y(0)))
s.append('</g>')

# 上下对折线（肩线）
s.append('<g id="FOLD" stroke="%s" stroke-width="2.6" fill="none" stroke-dasharray="46 16 10 16">' % ORANGE)
s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (X(-HALF_S - 25), Y(Y_FOLD), X(HALF_S + 25), Y(Y_FOLD)))
s.append('</g>')

# 前中剪开线（两道，红色实线 + 剪刀标记）
s.append('<g id="SLIT" stroke="%s" stroke-width="3.4" fill="none">' % RED)
for sx in (-1, 1):
    s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (X(sx * SLIT_HALF), Y(Y_FOLD), X(0.0), Y(0)))
s.append('</g>')
# 剪刀符号（剪开线顶端）
for sx in (-1, 1):
    cx, cy = X(sx * SLIT_HALF), Y(Y_FOLD)
    s.append('<g stroke="%s" stroke-width="2.4" fill="none">'
             '<path d="M %.1f %.1f L %.1f %.1f M %.1f %.1f L %.1f %.1f"/>'
             '<circle cx="%.1f" cy="%.1f" r="6"/><circle cx="%.1f" cy="%.1f" r="6"/></g>'
             % (RED, cx - 14, cy - 30, cx + 4, cy - 10, cx + 14, cy - 30, cx - 4, cy - 10,
                cx - 17, cy - 35, cx + 17, cy - 35))

# 压边线（领条压边外沿 ±40；剪开后不折，靠领条压住毛边）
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
    if abs(cx) < SLIT_HALF + 60:
        continue
    y0, y1 = CLOTH_H * 0.26, CLOTH_H * 0.74
    s.append('  <path d="M %.1f %.1f L %.1f %.1f" marker-start="url(#ar)" marker-end="url(#ar)"/>'
             % (X(cx), Y(y0), X(cx), Y(y1)))
s.append('</g>')

# 标题与说明
s.append('<g font-family="sans-serif" fill="%s">' % BLACK)
s.append('  <text x="%.1f" y="%.1f" font-size="52" font-weight="600">原始直领交襟衣 · ① 材料与 ② 制作（V1）</text>' % (MARGIN, 96))
s.append('  <text x="%.1f" y="%.1f" font-size="32" fill="%s">4 匹拼幅 · 整块不裁肩 · 上下对折成前后 · 开领＝颈侧点→下摆中点的弦（领口宽 %d）· 领条宽 %d（立起＝带宽，露出后片 %d）· 上领条</text>'
         % (MARGIN, 150, GRAY, round(NECK_W), round(COLLAR_W), round(NECK_W - 2 * COLLAR_W)))
s.append('  <text x="%.1f" y="%.1f" font-size="30" fill="%s">通袖 %d ＝ %d 幅 × %.0f ｜ 布片高 %d ＝ 对折线上下各 %d ｜ 折后高 %d ｜ 剪口间距 %d</text>'
         % (MARGIN, 200, GRAY, round(S), N_PANEL, FAB_W, round(CLOTH_H), round(HALF_L), round(HALF_L), round(SLIT_HALF * 2)))
s.append('  <text x="%.1f" y="%.1f" font-size="30" fill="%s">缝份：宽度向内让（4 幅锁死）、长度向外加（可接长，毛样统一外放 %d）｜ 幅缝各 %d（共 %d）｜ 袖口 %d ｜ 下摆 %d／袖底缝 %d（差的 10 剪掉）⇒ 成衣通袖 %d × 衣长 %d</text>'
         % (MARGIN, 244, GRAY, HEM_SA, SEAM_SA, 3 * 2 * SEAM_SA, END_SA, HEM_SA, SEAM_SA,
            round(S - 3 * 2 * SEAM_SA - 2 * END_SA), round(HALF_L)))
s.append('</g>')

# 图例
ly = Y(0) + 130
s.append('<g font-family="sans-serif" font-size="30" fill="%s"><text x="%.1f" y="%.1f">— 拼幅缝（4 匹横拼，沿此裁开）</text></g>'
         % (BLACK, MARGIN, ly))
s.append('<g font-family="sans-serif" font-size="30" fill="%s"><text x="%.1f" y="%.1f">┈ 上下对折线（肩线折出，不另裁前片后片）</text></g>'
         % (ORANGE, MARGIN, ly + 46))
s.append('<g font-family="sans-serif" font-size="30" fill="%s"><text x="%.1f" y="%.1f">— 前中剪开线（从对折线剪到下摆，两道）</text></g>'
         % (RED, MARGIN, ly + 92))
s.append('<g font-family="sans-serif" font-size="30" fill="%s"><text x="%.1f" y="%.1f">┈ 领条内缘（平行于襟缘弦、内让 %d）</text></g>'
         % (GREEN, MARGIN, ly + 138, round(COLLAR_W)))
s.append('<g font-family="sans-serif" font-size="30" fill="%s"><text x="%.1f" y="%.1f">╌ 净样＝成衣边：幅缝各 %d、袖口各 %d；下摆 %d／袖底缝 %d 的差异只在净样与标注里，毛样统一外放 20 ⇒ %.0f × %.0f</text></g>'
         % (BLUE, MARGIN, ly + 184, SEAM_SA, END_SA, HEM_SA, SEAM_SA,
            round(S - 3 * 2 * SEAM_SA - 2 * END_SA), round(HALF_L)))

# ---- 副图：成衣平铺 ----
s.append('<g id="FLAT" stroke="%s" stroke-width="3" fill="none">' % BLACK)
# 底边 + 两侧
s.append('  <path d="M %.1f %.1f L %.1f %.1f L %.1f %.1f L %.1f %.1f"/>' % (
    X(-HALF_S), FLAT_OY, X(-HALF_S), FLAT_OY + FLAT_H, X(HALF_S), FLAT_OY + FLAT_H, X(HALF_S), FLAT_OY))
# 顶边：领条经过的两处（±80→±40）断开，只留中间后片露出的一段
s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (X(-HALF_S), FLAT_OY, X(-SLIT_HALF), FLAT_OY))
s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (X(-(SLIT_HALF + N_X * COLLAR_W)), FLAT_OY, X(SLIT_HALF + N_X * COLLAR_W), FLAT_OY))
s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (X(SLIT_HALF), FLAT_OY, X(HALF_S), FLAT_OY))
for k in range(1, N_PANEL):
    xx = -HALF_S + FAB_W * k
    s.append('  <path d="M %.1f %.1f L %.1f %.1f" stroke-width="1.8" stroke-dasharray="16 10"/>' % (X(xx), FLAT_OY, X(xx), FLAT_OY + FLAT_H))
s.append('</g>')

# 中央五条线（照原图 ③ 的画法：纯黑，不填色）
s.append('<g id="CENTER" stroke="%s" fill="none">' % BLACK)
# 剪开线（开口两侧 = 领条外边）
for sx in (-1, 1):
    s.append('  <path d="M %.1f %.1f L %.1f %.1f" stroke-width="3"/>  # 外露襟缘＝V口：实线' % (
        X(sx * SLIT_HALF), FLAT_OY, X(0.0), FLAT_OY + FLAT_H))
# 领条内边：从下摆一直通到梯形顶边（原图 723 / 760 贯通于此）
for sx in (-1, 1):
    s.append('  <path d="M %.1f %.1f L %.1f %.1f" stroke-width="1.8" stroke-dasharray="16 10"/>' % (
        X(sx * (SLIT_HALF + N_X * COLLAR_W)), FLAT_OY - N_Y * COLLAR_W,
        X(sx * N_X * COLLAR_W), FLAT_OY + FLAT_H + N_Y * COLLAR_W))
# 后中缝：只在横带内，不进领口
s.append('  <path d="M %.1f %.1f L %.1f %.1f" stroke-width="1.8" stroke-dasharray="26 14"/>' % (
    X(0), FLAT_OY, X(0), FLAT_OY + FLAT_H))
s.append('</g>')

# 顶部：领条在领口向上折转的那一段（实心，内部不再画线）
s.append('<g id="COLLAR" stroke="%s" stroke-width="3" fill="none">' % BLACK)
s.append('  <path d="M %.1f %.1f L %.1f %.1f L %.1f %.1f L %.1f %.1f Z"/>' % (
    X(-SLIT_HALF), FLAT_OY, X(-NTH), FLAT_OY - NECK_H,
    X(NTH), FLAT_OY - NECK_H, X(SLIT_HALF), FLAT_OY))
s.append('</g>')

s.append('<g font-family="sans-serif" fill="%s">' % BLACK)
s.append('  <text x="%.1f" y="%.1f" font-size="52" font-weight="600">③ 成衣平铺：领襟一体，连肩接袖</text>' % (MARGIN, FLAT_OY + FLAT_H + 105))
s.append('  <text x="%.1f" y="%.1f" font-size="30" fill="%s">平铺高 %d ｜ 通袖 %d ｜ 前中：| 领条 %d | 露出后片 %d（后中缝居中）| 领条 %d | ｜ 顶部 = 领条在领口向上折转（底 %d → 顶 %.0f，露出 %.0f）</text>'
         % (MARGIN, FLAT_OY + FLAT_H + 155, GRAY, round(FLAT_H), round(S),
            round(COLLAR_W), round(NECK_W - 2 * COLLAR_W), round(COLLAR_W),
            round(NECK_W), round(NTH * 2), round(NECK_H)))
s.append('</g>')

# ---- 领条裁片 ----
cp = [p for p in placed if p["name"] == "领条"][0]
s.append('<g id="CUT" stroke="%s" stroke-width="3" fill="none">' % BLACK)
s.append('  <path d="%s" stroke-dasharray="14 9" stroke-width="1.6"/>' % path_d(cp["cmds"], cp["_ox"], cp["_oy"]))
s.append('  <path d="%s"/>' % path_d(cp.get("cmds_cut") or cp["cmds"], cp["_ox"], cp["_oy"]))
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
                 "LAPEL_FOLD": LAPEL_FOLD, "COLLAR_L": COLLAR_L, "COLLAR_W": COLLAR_W},
    "canvas": [CANVAS_W, TOTAL_H],
    "pieces": [{"name": p["name"], "qty": p["qty"], "ox": p["_ox"], "oy": p["_oy"],
                "box": list(p["_box"]), "cmds": p["cmds"], "grain": list(p["grain"]),
                "cmds_cut": p.get("cmds_cut"), "cmds_net": p.get("cmds_net"),
                "edge_kind": p.get("edge_kind"),
                "seam_info": p.get("seam_info"),
                "notches": [list(n) for n in p["notches"]]} for p in placed],
    "net_strips": [{k: v for k, v in st.items() if k != "cmds"} for st in STRIPS],
    "seam_rule": dict(seam=SEAM_SA, hem=HEM_SA, end=END_SA, fold=0.0,
                      finished_S=S - 3 * 2 * SEAM_SA - 2 * END_SA, finished_L=HALF_L),
}, open(_side, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print(json.dumps({"file": fp, "canvas": [CANVAS_W, round(TOTAL_H, 1)],
                  "S": S, "CLOTH_H": CLOTH_H, "HALF_L": HALF_L,
                  "SLIT": [SLIT_HALF, LAPEL_FOLD]}, ensure_ascii=False))
