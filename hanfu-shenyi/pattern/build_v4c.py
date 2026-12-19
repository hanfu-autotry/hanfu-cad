# -*- coding: utf-8 -*-
"""
深衣 V4C · 裁片/排料图（基底＝V1B 的四块布双长；本步只是拷贝，几何未改）
────────────────────────────────────────────────────────────────
和 V1 的唯一差别：**四块布不再一样高**。

  V1  ：**四块布**（每块一幅 500 × 1248，三道拼幅缝 x = ±500 / 0）等高横拼成一片料 2000 × 1248，
        上下对折 → 衣长 ＝ 袖口高 ＝ 624（袖底与下摆是同一条线，所以两个数必然相等）
  V1B ：同样四块、同样的缝位置、同样一次对折；幅宽仍 **500（上古幅宽，不动）**，通袖仍 2000，
        只有经向长分两种：
        内侧块 ×2（贴中缝）经向 ＝ 2 × **衣身长**（对折后 ＝ 成衣衣长，走中缝那一条）
        外侧块 ×2（靠袖口）经向 ＝ 2 × **接袖长**（对折后 ＝ 袖口高）

  ★ **四块布共用同一条折线（肩线 y ＝ 衣身长）**：外侧块只是「短」，两头各短一截，
    居中骑在折线上，短出来的部分全落在**袖口那一头**。所以袖在肩上，不在下摆
    （2026-11-27 修：前一版把外侧块对齐下摆，袖子就接反了，成了倒悬）。

默认值＝文物基准（与 ../hanfu-zhidui 同一套）：衣身长 825（衣长，以中缝长为准）／
接袖长 313（**袖根长**，不是袖口 160）。两个旋钮互不影响：
衣身长只动内侧块与开领几何（→ 领条长跟着变），接袖长只动外侧块与袖口高。
开领已改用 V4B 的方法（襟缘 P→O ＋ 上领路线 H→P 直连 ＋ 续衽三角 O-H-P）。

折后（成衣）按 y 从下往上两段：
  0 … 衣身长−接袖长   侧缝段（袖底以下收窄到 x ＝ ±BODY_W，前片缝后片；袖底及以上仍 ±500）
  衣身长−接袖长 … 衣身长  袖段（外侧块在这里，袖口高 ＝ 接袖长；x ＝ ±1000 是袖口）

★ 所以 V1 → V1B 没有「加块」「加缝」这一步：四块布与三条缝的位置一模一样，
  变的是**外侧块两头各短 L_BODY − JS**，于是 x = ±500 那条边被切成两段重新赋义
  （y (L_BODY−JS)…L_BODY ＝ 接袖缝，y 0…(L_BODY−JS) ＝ 侧缝），
  并且**袖底从下摆抬到了 y ＝ L_BODY − JS**（默认 512）。

口径仍是**古制**：一片料（四块拼成）＋ 一次折叠。环境变量 HANFU_PARAMS 覆盖参数；HANFU_OUT 指定产物路径。
"""
import math, os, json
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import collar
import seam
import bodywide

_DEF = dict(
    FAB_W=500.0,        # 幅宽（上古幅宽，锁死 500）
    N_PANEL=4,          # 总幅数：内侧 2 ＋ 外侧 2
    L_BODY=825.0,       # ★衣身长（＝对折后衣长＝中缝长）—— 控内侧块
    JS=313.0,           # ★接袖长（＝对折后袖口高＝袖根长）—— 控外侧块
                        #   默认取**文物基准**（＝`../hanfu-zhidui` 同一基准）：
                        #   衣身长 825、接袖长 313 ⇒ 袖底在 y ＝ 825 − 313 ＝ 512。
                        #   ⚠ 不要用厂商基准（770 − 492.8 ＝ 277.2）：换基准可以，但**同图不许混**，
                        #   混了就会出现 55mm 的假"肩线差"（2026-11-27 修）。
    NECK_W=160.0,       # ★领口宽（＝前中剪开两道之间的间距）
    COLLAR_W=30.0,      # ★领条宽（＝立起高）
    BODY_W=500.0,       # ★衣身宽（袖底以下单侧半宽；袖底及以上仍 500；仅 V4C；250–500）
)
P = dict(_DEF)
P.update(json.loads(os.environ.get("HANFU_PARAMS", "{}")))

FAB_W = P["FAB_W"]; N_PANEL = int(P["N_PANEL"])
L_BODY = P["L_BODY"]; JS = P["JS"]
SHANG_H = float(P.get("SHANG_H", 120.0))
   # 接襕高（另裁，默认 120）
if not (0.0 < SHANG_H <= FAB_W):
    raise SystemExit("接襕高 %.1f 超出范围 (0, %.0f]：接襕高量在幅宽上，幅宽 %.0f"
                     % (SHANG_H, FAB_W, FAB_W))
NECK_W = P["NECK_W"]; COLLAR_W = P["COLLAR_W"]
BODY_W = float(P.get("BODY_W", 500.0))           # ★袖底以下衣身单侧半宽（毛样外缘 x；默认 500）
if not (0.0 < BODY_W <= FAB_W + 1e-9):
    raise SystemExit("衣身宽 %.1f 越界：必须在 (0, 幅宽 %.0f] 内" % (BODY_W, FAB_W))
# 接襕长要参与画布尺寸，所以在参数区先解析出闭式解（后面画图时复用）
_HX_ = float(P.get("H_X", -270.0))
_XC_EARLY = abs(_HX_)                                  # 接襕首尾＝H/H′（不是领条自由边）
SHANG_L_EARLY = 2 * (BODY_W + _XC_EARLY) + 2 * BODY_W   # 接襕长随衣身宽联动：外襟(W+OH)＋后片2W＋内襟(W+OH)
# ── 硬约束（肩线以上只能是等腰梯形/三角形；下摆预算 OH + 领宽 ≤ 幅宽）──
_A_ = NECK_W / 2.0
_N_ = math.hypot(_A_, L_BODY)
_K_ = L_BODY / _N_ - (1.0 - _A_ / _N_) * (_A_ / L_BODY)      # miter 系数
_W_TRAP = _A_ / _K_                                          # 梯形闭合上界
_OH_ = abs(_HX_)
_W_HEM = FAB_W - _OH_                                        # 下摆预算上界
_W_MAX = min(_W_TRAP, _W_HEM)
assert 0.0 < _OH_ < BODY_W, (
    "OH=%.1f 越界：续衽底边 H 必须落在袖底以下衣身半宽 BODY_W=%.0f 内" % (_OH_, BODY_W))
assert 0.0 < COLLAR_W <= _W_MAX + 1e-9, (
    "领宽 %.1f 越界：上界 %.1f = min(梯形闭合 a/k=%.1f, 下摆预算 幅宽-OH=%.1f)"
    % (COLLAR_W, _W_MAX, _W_TRAP, _W_HEM))
_SHANG_L_EARLY = True

if JS > L_BODY:
    raise SystemExit("接袖长 %.0f > 衣身长 %.0f：袖口比衣身还高，外侧块无处安放，先调衣身长" % (JS, L_BODY))

N_SIDE = N_PANEL // 2                 # 每侧 2 幅（内 1 ＋ 外 1）
X_SPLIT = FAB_W                       # 内外缝位置：中缝 → 内外缝 ＝ 1 幅
HALF_S = FAB_W * N_SIDE               # 单侧总长 ＝ 1000
S = HALF_S * 2                        # 通袖 2000

CLOTH_H = L_BODY * 2                  # 内侧块经向长（展开）
OUT_H = JS * 2                        # 外侧块经向长（展开）
Y_FOLD = L_BODY                       # 折线（肩线）—— 四块共用
Y_OUT_LO = L_BODY - JS                # 外侧块展开下界（折后 ＝ 袖底）
Y_OUT_HI = L_BODY + JS                # 外侧块展开上界（折后 ＝ 肩线的另一层）
Y_ARM = L_BODY - JS                   # 折后：袖底下缘，侧缝与接袖缝的分界
BODY_R = bodywide.eff_r(FAB_W, BODY_W, limit=Y_ARM)  # 毛样凹角半径；BODY_W=500 → 0（无台阶）

SLIT_HALF = NECK_W / 2.0            # a：开领宽的一半（襟缘上端 P 的 x）

# ── 开领方法换成 V4B 的（arc_po 口径），V1B 的弦开领＋等宽带已移除 ─────────────
#   ① 左片＝右片镜像：唯一的几何是右片襟缘 P(+a, 肩线) → O(0, 下摆中点)
#   ② 古制通用上领：与襟缘平行的等宽带，带宽＝COLLAR_W（这里只用来定内缘）
#   ③ 上领路线 H → P 直连：H＝下摆上的自由点，P＝颈侧点 (a, L_BODY)（F 点已移除）
#   ④ 三角形 O-H-P ＝ 续衽（外襟右、内襟左，互为镜像）
#   ⑤ 领条长 ＝ 2|HP| + 开领宽 2a
_O_PT = (0.0, 0.0)                          # O：下摆中点
_P_PT = (SLIT_HALF, L_BODY)                 # P：颈侧点（右）
_Pp_PT = (-SLIT_HALF, L_BODY)               # P′：镜像
_H_PT = (float(P.get("H_X", -270.0)), 0.0)  # H：下摆上的自由点（旋钮 H_X）
_ROUTE_R = [_H_PT, _P_PT]                   # 上领路线 H → P（直连）
_XUR_R = [_O_PT, _H_PT, _P_PT]              # 续衽（外襟·右）
_XUR_L = [(-q[0], q[1]) for q in _XUR_R]    # 续衽（内襟·左，镜像）
_LEAD_LEN = 2 * math.dist(_H_PT, _P_PT) + 2 * SLIT_HALF


def _offset_route(pts, w):
    """折线按「行进方向左侧」内让 w，拐点斜接（与 V4B 同一算法）。"""
    segs = []
    for i in range(len(pts) - 1):
        dx, dy = pts[i + 1][0] - pts[i][0], pts[i + 1][1] - pts[i][1]
        L = math.hypot(dx, dy) or 1.0
        segs.append((dx / L, dy / L))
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


_INNER_R = _offset_route(_ROUTE_R, COLLAR_W)      # 领条内缘（右）
_INNER_L = [(-q[0], q[1]) for q in _INNER_R]      # 内襟镜像

# ── 缝份常数（先定义，片函数要用）───────────────────────────────
SEAM_SA, HEM_SA, CUFF_SA = 10.0, 20.0, 20.0
_SHAPE_TXT = (("袖底 y=%d 以下收窄为单侧 %d（毛样凹角 R%.0f、净样同心 R%.0f）"
               % (round(Y_ARM), round(BODY_W), BODY_R, BODY_R + SEAM_SA)) if BODY_R > 0 else
              "袖底 y=%d 以下衣身单侧 %d（未收窄）" % (round(Y_ARM), round(BODY_W)))

# ── 裁片 ───────────────────────────────────────────────────────────
def body_inner():
    """内侧布 ×2：袖底以上幅宽 500（袖底以下收窄为 BODY_W，内凹转角圆角）× 经向 2×衣身长；贴中缝，骑在折线上。

    长度方向**可以接长** ⇒ 缝份往外加：毛样经向 = CLOTH_H + 2×20，净样仍是 CLOTH_H。
    衣身宽 BODY_W 是毛样外缘半宽：袖底平面 y=Y_ARM（展开为 Y_ARM 与 Y_OUT_HI 两处对称台阶）
    以上仍 FAB_W，以下 x=BODY_W；凹角圆角毛样 BODY_R、净样同心 BODY_R+SEAM_SA。
    """
    h = CLOTH_H + 2 * HEM_SA
    _cut = bodywide.inner_cmds(0.0, FAB_W, BODY_W, BODY_R,
                               Y_ARM + HEM_SA - SEAM_SA, Y_OUT_HI + HEM_SA + SEAM_SA, 0.0, h)
    _dims = [("L", (0, 0), (BODY_W, 0), "袖底以下宽 %d" % round(BODY_W)),
             ("L", (FAB_W + 45, 0), (FAB_W + 45, h),
              "毛样经向 %d（净 %d ＋ 下摆 2×%d）" % (round(h), round(CLOTH_H), round(HEM_SA)))]
    if BODY_R > 0:
        _dims.insert(1, ("L", (0, Y_ARM + HEM_SA), (FAB_W, Y_ARM + HEM_SA),
                         "袖底及以上宽 %d" % round(FAB_W)))
    return {
        "name": "内侧布", "qty": 2, "grain": (0, 1),
        "cmds": _cut,
        "seams": [],
        "notches": [(0, HEM_SA), (SLIT_HALF, Y_FOLD + HEM_SA), (FAB_W, Y_FOLD + HEM_SA),
                    (FAB_W, Y_ARM + HEM_SA)],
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


# 领条裁片已随 V1B 的开领方法一并移除；V4B 的领条在后续步骤按 H→P 直连路线另出。


PIECES = [body_inner(), body_outer()]

# ── 缝份（2026-11-30）：布即毛样、缝份向内让 ────────────────────────
# 内侧布（1 幅 500 × 2×衣身长）：左右两端＝幅缝（中缝 / 与外侧布接）各 10；上下＝下摆 20。
# 外侧布（1 幅 500 × 2×接袖长）：内侧＝幅缝（侧缝／接袖缝）10；外侧＝袖口 20；
#   上下＝袖底缝（折后上下重合、与镜像片缝合）10。
# 领条裁片：本步尚未出（随 V1B 的开领方法一并移除，后续按 H→P 直连路线另出）。

def _rect(x0, y0, x1, y1):
    return [["M", [x0, y0]], ["L", [x1, y0]], ["L", [x1, y1]], ["L", [x0, y1]], ["Z"]]


def net_strips():
    """整衣图上的净样条带（图内坐标）＋每片自己的 cmds_net（片内坐标，供 DXF）。"""
    fig = []
    # 内侧两幅：x -500..0 / 0..500
    for k in range(2):
        x0 = -X_SPLIT + FAB_W * k
        x1 = x0 + FAB_W
        fig.append(dict(seg="in", idx=k + 1,
                        x0=x0 + SEAM_SA, x1=x1 - SEAM_SA,
                        y0=0.0, y1=CLOTH_H))
    # 外侧两幅：x -1000..-500 / 500..1000
    for sx, k in ((-1, 0), (1, 1)):
        if sx < 0:                      # 左外侧：x=-1000 是袖口，x=-500 是幅缝
            x0, x1 = -HALF_S + CUFF_SA, -X_SPLIT - SEAM_SA
        else:                           # 右外侧：x=+500 是幅缝，x=+1000 是袖口
            x0, x1 = X_SPLIT + SEAM_SA, HALF_S - CUFF_SA
        fig.append(dict(seg="out", idx=k + 3, x0=x0, x1=x1,
                        y0=Y_OUT_LO, y1=Y_OUT_HI))
    return fig


STRIPS = net_strips()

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
    else:
        _p["cmds_net"] = [_rect(SEAM_SA, SEAM_SA, FAB_W - CUFF_SA, SEAM_SA + OUT_H)]
        _p["seam_info"] = dict(ok=True, mode="rect",
                               msgs=["净样：内侧幅缝 10、外侧袖口 20、上下袖底缝 10"])

# ── 布局 ───────────────────────────────────────────────────────────
MARGIN = 170.0
CANVAS_W = max(3400.0, 2 * MARGIN + SHANG_L_EARLY)
MAIN_OX = CANVAS_W / 2.0
MAIN_OY = 500.0
LEG_H = 640.0
SHANG_BAND = SHANG_H + 350.0
PIECE_BAND = 780.0                                  # ③ 领条 / ④ 续衽 裁片区                                  # 接襕条带区（1:1 展开，画在布面下方）
_TOTAL0 = MAIN_OY + CLOTH_H + 2 * HEM_SA + SHANG_BAND + PIECE_BAND + LEG_H
FLAT_PAD_TOP = 300.0                                # ⑤ 成衣平铺区：肩线以上给后领带（COLLAR_W）留位
FLAT_PAD_BOTTOM = 400.0
FLAT_TOP = _TOTAL0 + FLAT_PAD_TOP + COLLAR_W        # ⑤ 成衣平铺的肩线页面 y
TOTAL_H = FLAT_TOP + L_BODY + SHANG_H + FLAT_PAD_BOTTOM

placed = []
for p in PIECES:
    if p["name"] == "内侧布":
        p["_ox"], p["_oy"] = MAIN_OX, MAIN_OY
        box = (MAIN_OX - FAB_W, MAIN_OY, MAIN_OX + FAB_W, MAIN_OY + CLOTH_H + 2 * HEM_SA)
    else:                                   # 外侧布：本步只登记位置（图上看主图那两块）
        p["_ox"], p["_oy"] = CANVAS_W - MARGIN - FAB_W, MAIN_OY
        box = (p["_ox"], MAIN_OY, p["_ox"] + FAB_W, MAIN_OY + OUT_H + 2 * SEAM_SA)
    p["_box"] = box
    placed.append(p)

# ── SVG ────────────────────────────────────────────────────────────
# 线稿口径（本项目平铺/折布图一律白底纯墨、不填色）：沿用旧色名，统一映射到墨/灰
BLACK = "#111111"           # 布片轮廓、剪开线、领条、续衽
RED = "#111111"             # 原红 → 墨
BLUE = "#4a4a4a"            # 尺寸链 / 净样 / 拼幅缝 → 深灰
GRAY = "#8a8a8a"            # 辅助细线
GREEN = "#111111"           # 原绿 → 墨
ORANGE = "#111111"          # 原橙 → 墨
s = []
s.append('<?xml version="1.0" encoding="UTF-8"?>')
s.append('<svg xmlns="http://www.w3.org/2000/svg" width="%dmm" height="%dmm" viewBox="0 0 %d %d">'
         % (CANVAS_W, TOTAL_H, CANVAS_W, TOTAL_H))
s.append('<title>深衣 V4C · 四块布双长（衣身长 / 接袖长）</title>')
s.append('<rect width="100%" height="100%" fill="#ffffff"/>')

def X(x): return x + MAIN_OX
def Y(y): return MAIN_OY + (CLOTH_H - y)
def FY(y): return FLAT_TOP + (L_BODY - y)          # ⑤ 成衣平铺的 y 映射（肩线 y=L_BODY → FLAT_TOP）

def seg(x1, y1, x2, y2, color, w=2.0, dash=""):
    d = ' stroke-dasharray="%s"' % dash if dash else ""
    return ('<path d="M %.1f %.1f L %.1f %.1f" stroke="%s" stroke-width="%.1f" fill="none"%s/>'
            % (X(x1), Y(y1), X(x2), Y(y2), color, w, d))

def txt(x, y, t, size=30, color=BLACK, anchor="start", weight=None):
    wt = ' font-weight="600"' if weight else ""
    return ('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="%d" fill="%s" '
            'text-anchor="%s"%s>%s</text>' % (X(x), Y(y), size, color, anchor, wt, t))

# ---- 主图：四块布
s.append('<g id="H1" font-family="sans-serif" fill="%s">' % BLACK)
s.append('  <text x="%.1f" y="330" font-size="30" font-weight="600">'
         '① 折布图：4 幅 × 衣身长 %d（一次对折）｜ 通袖 %d ｜ 前中开 %d ｜ 四块共用一条折线</text>'
         % (MARGIN, round(L_BODY), round(S), round(NECK_W)))
# ---- 主图：四块布（外侧块骑在折线上）----
s.append('</g>')
s.append('<g id="CLOTH" stroke="%s" stroke-width="3" fill="none" stroke-linejoin="round">' % BLACK)
for _sx in (-1, 1):
    s.append('  <path d="%s"/>' % bodywide.svg_path(
        bodywide.inner_cmds(0.0, FAB_W, BODY_W, BODY_R, Y_ARM - SEAM_SA, Y_OUT_HI + SEAM_SA,
                            -HEM_SA, CLOTH_H + HEM_SA, side=_sx, close=False), X, Y))
for sx in (-1, 1):
    x0, x1 = sx * X_SPLIT, sx * HALF_S
    s.append('  <path d="M %.1f %.1f L %.1f %.1f L %.1f %.1f L %.1f %.1f Z"/>' % (
        X(x0), Y(Y_OUT_LO - SEAM_SA), X(x1), Y(Y_OUT_LO - SEAM_SA),
        X(x1), Y(Y_OUT_HI + SEAM_SA), X(x0), Y(Y_OUT_HI + SEAM_SA)))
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
                            BODY_R + SEAM_SA if BODY_R > 0 else 0.0,
                            Y_ARM, Y_OUT_HI, 0.0, CLOTH_H, side=_sx), X, Y))
s.append('</g>')

# 一条折线（肩线）：横穿四块
s.append('<g id="FOLD" stroke="%s" stroke-width="2.6" fill="none" stroke-dasharray="46 16 10 16">' % ORANGE)
s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (X(-HALF_S - 40), Y(Y_FOLD), X(HALF_S + 40), Y(Y_FOLD)))
s.append('</g>')

# 拼幅缝：中缝（通高）＋ 内外缝（只在外侧块那一段）
s.append('<g id="SEAM" stroke="%s" stroke-width="2.2" fill="none" stroke-dasharray="26 10">' % BLUE)
s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (X(0), Y(0), X(0), Y(CLOTH_H)))
for sx in (-1, 1):
    s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (
        X(sx * X_SPLIT), Y(Y_OUT_LO), X(sx * X_SPLIT), Y(Y_OUT_HI)))
s.append('</g>')

# 内侧块的布边：外侧块没盖到的那两段
s.append('<g id="FREEEDGE" stroke="%s" stroke-width="1.6" fill="none">' % GRAY)
for sx in (-1, 1):
    s.append('  <path d="%s"/>' % bodywide.svg_path(
        bodywide.inner_rim_cmds(FAB_W, BODY_W, BODY_R, Y_ARM - SEAM_SA, Y_OUT_HI + SEAM_SA, 0.0, CLOTH_H, side=sx), X, Y))
s.append('</g>')

# ── 领口（V4B 方法·线稿）：续衽三角／襟缘／闭合领条带 ─────────────────
def _path_of(pts, close=False):
    _d = "M %.1f %.1f" % (X(pts[0][0]), Y(pts[0][1]))
    for q in pts[1:]:
        _d += " L %.1f %.1f" % (X(q[0]), Y(q[1]))
    return _d + (" Z" if close else "")


# ── V 形开口剪线（裁片必需，保留在上半裁片区；2026-12-18 用户指出之前被误删）──
#    P→O 两道镜像＝前中 V 形开口；P′→P＝后领口线（落在折痕上）。
s.append('<g id="NECKCUT" stroke="%s" stroke-width="3.4" fill="none" stroke-linejoin="round">' % BLACK)
for _sx in (-1, 1):
    s.append('  <path d="%s"/>' % _path_of([(_sx * SLIT_HALF, L_BODY), (0.0, 0.0)]))
s.append('  <path d="%s" stroke-width="2.4"/>' % _path_of([_Pp_PT, _P_PT]))
s.append('</g>')

# ① 裁片区只保留布片与裁片线：V 形开口剪线以上保留；成衣的续衽三角投影、闭合领条带、
#    接襕叠画、H/P 标记全部移到下方 ⑤ 成衣平铺（成衣结构不再叠在折布图/裁片区上）。

# ── 领条：**一条**闭合带（等宽矩形布带跨折痕的必然结果）───────────────
#   外缘（贴体边）：H → P → P′ → H′
#     其中 P → P′ 是后颈段（＝开领宽 2a）；不挖后领，所以它落在折痕 y＝衣身长 上
#   内缘：整条外缘法向内让 COLLAR_W；后颈段的内缘在折痕外侧 _BACK_Y ＝ 衣身长 ＋ 带宽
#   两端只有 H、H′ 两个端头；P / P′ 处是**折角（V 口）**，不是封口
_BACK_Y = L_BODY + COLLAR_W


def _extend_to_y(p, q, y):
    """沿 p→q 把线段延长到 y 处（求内缘在折痕外侧的尖角）。"""
    if abs(q[1] - p[1]) < 1e-12:
        return (q[0], y)
    t = (y - p[1]) / (q[1] - p[1])
    return (p[0] + t * (q[0] - p[0]), y)


_Hp_PT = (-_H_PT[0], _H_PT[1])          # H′（内襟镜像）
# ── 领条＝一条闭合带：肩线以下两段前襟带 ＋ 肩线以上的后领梯形 ─────────
#   肩线以下：贴体边 H→P（及其镜像），自由边法向内让 COLLAR_W，到折痕截断
#   肩线以上：后领梯形 —— 底 = 折痕上的 P′—P（＝开领宽 2a），高 = 带宽 COLLAR_W，
#             顶半宽 = a − k·w（k 为 miter 系数，与 V1B 的 collar.py::top_half 同一式）
_BACK_Y = L_BODY + COLLAR_W


def _clip_y(p, q, y):
    """沿 p→q 截到 y 处的交点。"""
    if abs(q[1] - p[1]) < 1e-12:
        return (q[0], y)
    t = (y - p[1]) / (q[1] - p[1])
    return (p[0] + t * (q[0] - p[0]), y)


_r_corner = _clip_y(_INNER_R[-2], _INNER_R[-1], _BACK_Y)   # 梯形右上角
_l_corner = _clip_y(_INNER_L[-2], _INNER_L[-1], _BACK_Y)   # 梯形左上角（镜像）
_r_end = _clip_y(_INNER_R[-2], _INNER_R[-1], L_BODY)       # 自由边 ∩ 折痕
_l_end = _clip_y(_INNER_L[-2], _INNER_L[-1], L_BODY)       # 镜像
# 自由边的下端也要截在**下摆** y=0 上：领条端头落在下摆，端边长＝w / sinθ
_r_start = _clip_y(_INNER_R[1], _INNER_R[0], 0.0)
_l_start = _clip_y(_INNER_L[1], _INNER_L[0], 0.0)
_OUT_PATH = [_H_PT, _P_PT, _r_corner, _l_corner, _Pp_PT, _Hp_PT]
_IN_PATH = [_l_start, _l_end, _r_end, _r_start]
_BAND = _OUT_PATH + _IN_PATH




# ── 接襕：独立裁片，沿下摆走一圈 —— 外襟 → 后片 → 内襟 ─────────────────
#   首尾 ＝ 过 H / H′ 的两条竖线（2026-12-10 定；旧口径「领条外缘∩下摆」作废）
#   外襟段与内襟段各在胸下走一次，所以总长 > 围
_XC = abs(_H_PT[0])                       # H 到前中的量（接襕的首尾）
_SEG_F = BODY_W + _XC                     # 外襟段 / 内襟段（随袖底以下半宽联动）
_SEG_B = 2.0 * BODY_W                     # 后片段
SHANG_L = 2 * _SEG_F + _SEG_B             # 总长 ＝ 4W＋2|OH|；W=500 时 2540

# （成衣的接襕叠画已移到 ⑤ 成衣平铺）

# ② 单独片：1:1 展开的条带，画在布面下方
# 下摆上的首尾两点
for _qx, _tag in ((_H_PT[0], "首"), (_Hp_PT[0], "尾")):
    s.append('<path d="M %.1f %.1f L %.1f %.1f" stroke="%s" stroke-width="2.4" fill="none"/>' % (
        X(_qx), Y(0.0) - 14, X(_qx), Y(0.0) + 14, BLACK))
    s.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="26" fill="%s" '
             'text-anchor="middle">%s</text>' % (X(_qx), Y(0.0) + 40, BLACK, _tag))

# 单独片：1:1 展开，画在布面下方
_SX0 = MARGIN
_SY0 = MAIN_OY + CLOTH_H + 2 * HEM_SA + 190
_SY0_HEAD = _SY0 - 64
s.append('<g id="H2" font-family="sans-serif" fill="%s">' % BLACK)
s.append('  <text x="%.1f" y="%.1f" font-size="30" font-weight="600">'
         '② 接襕 ×1 ｜ 单独片 %.1f × %.0f（经向横向）｜ 沿下摆：外襟 → 后片 → 内襟 ｜ 与衣无几何依赖，另裁后缝于摆</text>'
         % (MARGIN, _SY0_HEAD, SHANG_L, SHANG_H))
s.append('</g>')
s.append('<g id="SHANG" stroke="%s" stroke-width="3" fill="none">' % BLACK)
s.append('  <rect x="%.1f" y="%.1f" width="%.1f" height="%.1f"/>' % (
    _SX0, _SY0, SHANG_L, SHANG_H))
s.append('</g>')
for _dx in (_SEG_F, _SEG_F + _SEG_B):
    s.append('<path d="M %.1f %.1f L %.1f %.1f" stroke="%s" stroke-width="1.6" '
             'stroke-dasharray="14 10" fill="none"/>' % (
                 _SX0 + _dx, _SY0, _SX0 + _dx, _SY0 + SHANG_H, GRAY))
for _dx, _w, _nm in ((0.0, _SEG_F, "外襟段"), (_SEG_F, _SEG_B, "后片段"),
                     (_SEG_F + _SEG_B, _SEG_F, "内襟段")):
    s.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="26" fill="%s" '
             'text-anchor="middle">%s %.1f</text>' % (
                 _SX0 + _dx + _w / 2.0, _SY0 + SHANG_H / 2 + 9, BLACK, _nm, _w))
for _px, _tag in ((_SX0 - 34, "首"), (_SX0 + SHANG_L + 34, "尾")):
    s.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="28" fill="%s" '
             'text-anchor="middle">%s</text>' % (_px, _SY0 + SHANG_H / 2 + 9, BLACK, _tag))
# 总长尺寸链（放在条带下方，避免与节标题相撞）
s.append('<path d="M %.1f %.1f L %.1f %.1f" stroke="%s" stroke-width="1.4" fill="none"/>' % (
    _SX0, _SY0 + SHANG_H + 26, _SX0 + SHANG_L, _SY0 + SHANG_H + 26, BLUE))
for _px in (_SX0, _SX0 + SHANG_L):
    s.append('<path d="M %.1f %.1f L %.1f %.1f" stroke="%s" stroke-width="1.4"/>' % (
        _px, _SY0 + SHANG_H + 16, _px, _SY0 + SHANG_H + 36, BLUE))
s.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="28" fill="%s" '
         'text-anchor="middle">接襕长 %.1f ＝ 外襟 %.1f ＋ 后片 %.1f ＋ 内襟 %.1f</text>' % (
             _SX0 + SHANG_L / 2.0, _SY0 + SHANG_H + 62, BLUE, SHANG_L, _SEG_F, _SEG_B, _SEG_F))
# 经向
s.append('<g id="SHANG_GRAIN" stroke="%s" stroke-width="1.8" fill="none">' % BLACK)
s.append('  <path d="M %.1f %.1f L %.1f %.1f" marker-end="url(#ar)"/>' % (
    _SX0 + 70, _SY0 + SHANG_H + 96, _SX0 + SHANG_L - 70, _SY0 + SHANG_H + 96))
s.append('</g>')
s.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="24" fill="%s" '
         'text-anchor="middle">经（横向，⊥ 衣身经向）｜高 %d 量在幅宽上，上限 %d</text>' % (
             _SX0 + SHANG_L / 2.0, _SY0 + SHANG_H + 126, BLACK, round(SHANG_H), round(FAB_W)))

# 尺寸
def dim_h(x1, x2, y, label, color=BLUE, size=26, dy=-18):
    out = [seg(x1, y, x2, y, color, 1.2)]
    for x in (x1, x2):
        out.append(seg(x, y - 22, x, y + 22, color, 1.2))
    out.append(txt((x1 + x2) / 2, y + dy, label, size, color, "middle"))
    return "".join(out)

def dim_v(x, y1, y2, label, color=BLUE, size=26, dx=18, anchor="start"):
    out = [seg(x, y1, x, y2, color, 1.2)]
    for y in (y1, y2):
        out.append(seg(x - 22, y, x + 22, y, color, 1.2))
    out.append(txt(x + dx, (y1 + y2) / 2, label, size, color, anchor))
    return "".join(out)

s.append('<g id="DIM">')
s.append(dim_h(-HALF_S, HALF_S, CLOTH_H + 100,
               "通袖 %d ＝ %d 幅 × %.0f（幅宽锁死，不动）" % (round(S), N_PANEL, FAB_W), BLUE, 28, 36))
s.append(dim_h(-BODY_W, BODY_W, 70,
               "衣身宽 %d（袖底以下单侧 %d；袖底及以上仍 %d）" % (round(2 * BODY_W), round(BODY_W), round(FAB_W)),
               BLUE, 26, 34))
# 内侧/外侧经向不另标尺寸链：两种布的尺寸已直接写在块上（见下面两条 txt）
s.append(dim_v(-HALF_S - 120, Y_ARM, L_BODY, "袖口高 %d" % round(JS), BLUE, 26, -24, "end"))
s.append(dim_v(-HALF_S - 420, 0, L_BODY, "衣身长 %d" % round(L_BODY), BLUE, 26, -24, "end"))
s.append(dim_h(-SLIT_HALF, SLIT_HALF, L_BODY + 90, "开领宽 %d" % round(NECK_W), BLUE, 24, 30))
s.append('</g>')

# 标题
s.append('<g font-family="sans-serif" fill="%s">' % BLACK)
s.append('  <text x="%.1f" y="96" font-size="52" font-weight="600">四块布 · V4C（衣身长 %d ／ 接袖长 %d）</text>'
         % (MARGIN, round(L_BODY), round(JS)))
s.append('  <text x="%.1f" y="152" font-size="30" fill="%s">幅宽 %.0f 不动 · 内侧块 ×2 经向 ＝ 2×衣身长 · 外侧块 ×2 经向 ＝ 2×接袖长 · '
         '四块共用同一条折线 · 沿中缝对称 · 通袖 %d</text>'
         % (MARGIN, GRAY, FAB_W, round(S)))
s.append('  <text x="%.1f" y="200" font-size="30" fill="%s">现用：衣身长 %d（中缝长）／接袖长 %d（袖根）｜%s｜基准与 ../hanfu-zhidui 同一套</text>'
         % (MARGIN, GRAY, round(L_BODY), round(JS), _SHAPE_TXT))
s.append('</g>')

# 图例
ly = -410 - SHANG_BAND - PIECE_BAND   # 下移 150：避让 ④ 续衽三角，图例不再压在三角形上
s.append('<g font-family="sans-serif" font-size="28" fill="%s">' % BLUE)
s.append('  <text x="%.1f" y="%.1f">┄ 拼幅缝：中缝 x=0（通高）、内外缝 x=±%.0f（只在外侧块那一段）</text>'
         % (MARGIN, Y(ly), X_SPLIT))
s.append('</g>')
s.append('<g font-family="sans-serif" font-size="28" fill="%s">' % ORANGE)
s.append('  <text x="%.1f" y="%.1f">┈ 对折线（肩线）y=%d：四块共用一条，外侧块骑在两侧、两头各短 %d（短在袖口一头）</text>'
         % (MARGIN, Y(ly - 48), round(Y_FOLD), round(L_BODY - JS)))
s.append('</g>')
s.append('<g font-family="sans-serif" font-size="28" fill="%s">' % RED)
s.append('  <text x="%.1f" y="%.1f">— 襟缘（剪开）：颈侧点 P (±%d, %d) → 下摆中点 O (0, 0)，两道镜像；P′→P 是领口上边，落在折痕上</text>'
         % (MARGIN, Y(ly - 96), round(SLIT_HALF), round(L_BODY)))
s.append('</g>')
s.append('<g font-family="sans-serif" font-size="28" fill="%s">' % ORANGE)
s.append('  <text x="%.1f" y="%.1f">— 领条＝**一条**：H(%.0f,0) →P(%.1f,%.0f) 直连（无 F 折点），跨过折痕进入布的另一层，带宽 %.0f 沿折痕法向展开，'
         '再折回 P′→H′；两端只有 H、H′；三角形 O-H-P ＝ 续衽（左右各一）；领条长 2|HP|+%.0f ＝ %.1f</text>'
         % (MARGIN, Y(ly - 240), _H_PT[0], _P_PT[0], _P_PT[1], round(COLLAR_W),
            round(2 * SLIT_HALF), _LEAD_LEN))
s.append('</g>')
s.append('<g font-family="sans-serif" font-size="28" fill="%s">' % GRAY)
s.append('  <text x="%.1f" y="%.1f">— 细灰：内侧块外缘（外侧块没盖到的上下两段；袖底以下收窄至单侧 %d，凹角 R%.0f）→ 折后就是侧缝段 y 0…%d</text>'
         % (MARGIN, Y(ly - 144), round(BODY_W), BODY_R, round(Y_ARM)))
s.append('</g>')
s.append('<g font-family="sans-serif" font-size="28" fill="%s">' % BLUE)
s.append('  <text x="%.1f" y="%.1f">╌ 净样＝成衣边：幅缝各 %d、袖口 %d、下摆 %d、袖底缝 %d、对折 0 ⇒ 成衣通袖 %d（= 2000 − 6×10 − 2×20）</text>'
         % (MARGIN, Y(ly - 190), SEAM_SA, CUFF_SA, HEM_SA, SEAM_SA,
            round(S - 6 * SEAM_SA - 2 * CUFF_SA)))
s.append('</g>')
s.append('<g font-family="sans-serif" font-size="28" fill="%s">' % BLACK)
s.append('  <text x="%.1f" y="%.1f">— 接襕 ｜ 沿下摆一圈：外襟 → 后片 → 内襟；长 %.1f ＝ 外襟 %.1f ＋ 后片 %.1f ＋ 内襟 %.1f（外襟、内襟各在胸下走一次，故 > 围 %d）</text>'
         % (MARGIN, Y(ly - 288), SHANG_L, _SEG_F, _SEG_B, _SEG_F, round(4 * BODY_W)))
s.append('</g>')

# ---- 领条裁片／成衣平铺：本步不做（V1B 的那两段随开领方法一并移除）----
# 主图里的两种布直接标在图形上
s.append(txt(-FAB_W + 40, CLOTH_H - 70, "内侧布 ×2 ｜ 袖底以上幅宽 %d／以下单侧 %d × 经向 %d（对折后 衣身长 %d）"
             % (round(FAB_W), round(BODY_W), round(CLOTH_H), round(L_BODY)), 28, BLACK))
s.append(txt(-HALF_S + 30, Y_OUT_HI + 55, "外侧布 ×2 ｜ 经向 %d（对折后 袖口高 %d）"
             % (round(OUT_H), round(JS)), 26, BLACK))

# ── ③ 领条 ×1 ／ ④ 续衽 ×2 ────────────────────────────────────────
_PY = _SY0 + SHANG_H + 210
s.append('<g id="H3" font-family="sans-serif" fill="%s">' % BLACK)
s.append('  <text x="%.1f" y="%.1f" font-size="30" font-weight="600">'
         '③ 领条 ×1 ｜ %.1f × %.0f（按上领路线 H→P→P′→H′ 展开）｜ 经向顺长 ｜ 中点＝后颈对折处</text>'
         % (MARGIN, _PY, _LEAD_LEN, COLLAR_W))
s.append('</g>')
_CT0 = _PY + 34
s.append('<g id="COLLARPIECE" stroke="%s" stroke-width="3" fill="none">' % BLACK)
s.append('  <rect x="%.1f" y="%.1f" width="%.1f" height="%.0f"/>' % (MARGIN, _CT0, _LEAD_LEN, COLLAR_W))
s.append('  <path d="M %.1f %.1f L %.1f %.1f" stroke-width="1.6" stroke-dasharray="24 8 6 8"/>' % (
    MARGIN + _LEAD_LEN / 2, _CT0, MARGIN + _LEAD_LEN / 2, _CT0 + COLLAR_W))
s.append('</g>')
s.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="26" fill="%s">'
         '长 %.1f ｜ 宽 %.0f ｜ 中点虚线＝后颈（P′→P 那一段的中点）</text>' %
         (MARGIN, _CT0 + COLLAR_W + 34, BLUE, _LEAD_LEN, COLLAR_W))

# ④ 续衽：三角形 O-H-P
_RY = _CT0 + COLLAR_W + 96
s.append('<g id="H4" font-family="sans-serif" fill="%s">' % BLACK)
s.append('  <text x="%.1f" y="%.1f" font-size="30" font-weight="600">'
         '④ 续衽 ×2 ｜ 三角形 O-H-P ｜ O 在下摆中点、H 在下摆、P 在襟缘上（左右各一，镜像）</text>'
         % (MARGIN, _RY))
s.append('</g>')
_OX4, _OY4 = MARGIN + abs(_H_PT[0]) + 90, _RY + 56
_K = 1.0                                               # 1:1
def _P4(q):
    return (_OX4 + (q[0] - _H_PT[0]) * _K, _OY4 + q[1] * _K)
_a, _b, _c = _P4(_H_PT), _P4((0.0, 0.0)), _P4(_P_PT)
s.append('<g id="XUREN" stroke="%s" stroke-width="3" fill="none">' % BLACK)
s.append('  <path d="M %.1f %.1f L %.1f %.1f L %.1f %.1f Z"/>' % (
    _a[0], _a[1], _b[0], _b[1], _c[0], _c[1]))
s.append('</g>')
s.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="24" fill="%s">'
         'OH %.1f ｜ OP %.1f ｜ HP %.1f ｜ 1:1</text>' % (
             _a[0], max(_a[1], _b[1], _c[1]) + 34, BLUE, abs(_H_PT[0]),
             math.hypot(_P_PT[0], _P_PT[1]), math.hypot(_P_PT[0] - _H_PT[0], _P_PT[1])))

# ── ⑤ 成衣平铺（正面）─────────────────────────────────────────────
#   目的：把成衣结构（领条、襟缘、续衽、接襕）从折布图/裁片区分离出来，单独画一张
#   成衣平铺，完整度参照 V4B 的平铺（轮廓＋拼幅缝＋襟缘＋领条带＋续衽＋H/P 标注＋接襕）。
#   坐标：x 与主图一致；页面 y = FY(y) = FLAT_TOP + (L_BODY − y)，肩线在 y=L_BODY。
def _fl_path(pts, close=False):
    _d = "M %.1f %.1f" % (X(pts[0][0]), FY(pts[0][1]))
    for q in pts[1:]:
        _d += " L %.1f %.1f" % (X(q[0]), FY(q[1]))
    return _d + (" Z" if close else "")


# ── ⑤ 遮挡线型（2026-12-18 用户逐线口径：外实线、内虚线）──────────────
# 用户确认的实线：外轮廓 FLAT、接襕、以及两条外缘链：
#   链1 M–E–I–Z（M=有向边 P′→H′ 与 H→Y 的交点）= 外可见襟边缘
#   链2 L–A–B–Y（L=AC→F 与 H→Y 的交点；L→F→A 共线、B→H→Y 共线）
# 虚线：其它内部线；前中 V 开口 E→AA、I→AA 单独用淡虚线。
# 续衽三角的边全部与已有线共线（OH/OH′=下摆外轮廓、HP/H′P′=领条带边、PO/P′O=V 开口），
# 原来重复画 XUREN_FLAT 会与实线/淡虚线打架 → 不再重复画，由这些线围合。
def _flat_xline(a, b, c, d):
    ax, ay = a; bx, by = b; cx, cy = c; dx, dy = d
    den = (bx - ax) * (dy - cy) - (by - ay) * (dx - cx)
    if abs(den) < 1e-12:
        raise ValueError("flat chain intersection parallel")
    t = ((cx - ax) * (dy - cy) - (cy - ay) * (dx - cx)) / den
    return (ax + t * (bx - ax), ay + t * (by - ay))

_M_PT = _flat_xline(_Pp_PT, _Hp_PT, _r_end, _r_start)
_L_PT = _flat_xline(_l_start, _l_end, _r_end, _r_start)
_CH1 = [_M_PT, _Pp_PT, _P_PT, _H_PT]                 # M→E(P′)→I(P)→Z(H)
_CH2 = [_L_PT, _l_end, _l_corner, _r_corner, _r_end, _r_start]  # L→F→A→B→H→Y
_CHAIN_PTS = _CH1 + _CH2
_CHAIN_SEGS = list(zip(_CH1[:-1], _CH1[1:])) + list(zip(_CH2[:-1], _CH2[1:]))
# 用户 2026-12-18 追加：A–E（l_corner→P′）与 B–I（r_corner→P）也为实线（它们是外缘链1/2之间的两条顶边）。
_EXTRA_SOLID = [(_l_corner, _Pp_PT), (_r_corner, _P_PT)]
_CHAIN_SEGS = _CHAIN_SEGS + _EXTRA_SOLID

def _flat_on(p, a, b, eps=1e-6):
    if abs((b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])) > eps:
        return False
    return (min(a[0], b[0]) - eps <= p[0] <= max(a[0], b[0]) + eps
            and min(a[1], b[1]) - eps <= p[1] <= max(a[1], b[1]) + eps)

def _flat_t(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    return ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / (dx * dx + dy * dy)

s.append('<g id="FLAT_HEAD" font-family="sans-serif" fill="%s">' % BLACK)
s.append('  <text x="%.1f" y="%.1f" font-size="30" font-weight="600">⑤ 成衣平铺（正面）：P/P′ 颈侧点｜O 下摆中点｜H/H′ 续衽下角｜衣身长 %d × 通袖 %d｜衣身宽单侧 %d（袖底以上仍 %d）</text>'
         % (MARGIN, FLAT_TOP - 150, round(L_BODY), round(S), round(BODY_W), round(FAB_W)))
s.append('</g>')

s.append('<g id="FLAT" stroke="%s" stroke-width="3" fill="none" stroke-linejoin="round">' % BLACK)
s.append('  <path d="%s"/>' % bodywide.svg_path(
    bodywide.flat_cmds(HALF_S, Y_ARM, L_BODY, BODY_W, FAB_W, BODY_R), X, FY))
s.append('</g>')

s.append('<g id="FLATSEAM" stroke="%s" stroke-width="1.8" fill="none" stroke-dasharray="16 10">' % BLACK)
for _sx in (-1, 1):
    s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (
        X(_sx * X_SPLIT), FY(Y_ARM), X(_sx * X_SPLIT), FY(L_BODY)))
s.append('  <path d="M %.1f %.1f L %.1f %.1f" stroke-dasharray="24 14"/>' % (
    X(0.0), FY(0), X(0.0), FY(L_BODY)))
s.append('</g>')

# 领条带 / 续衽边界：去掉已被两条实线链覆盖的部分，剩下的是内部线→虚线。
_C_EDGES = list(zip(_BAND, _BAND[1:] + _BAND[:1])) + [(_l_corner, _l_end), (_r_corner, _r_end)]
s.append('<g id="COLLAR_FLAT" stroke="%s" stroke-width="2.6" fill="none" stroke-linejoin="round" stroke-dasharray="16 10">' % BLACK)
for _a, _b in _C_EDGES:
    _ts = {0.0, 1.0}
    for _p in _CHAIN_PTS:
        if _flat_on(_p, _a, _b):
            _ts.add(max(0.0, min(1.0, _flat_t(_p, _a, _b))))
    _tt = sorted(_ts)
    for _t0, _t1 in zip(_tt, _tt[1:]):
        if _t1 - _t0 < 1e-9:
            continue
        _m = (_a[0] + (_b[0] - _a[0]) * (_t0 + _t1) * 0.5,
              _a[1] + (_b[1] - _a[1]) * (_t0 + _t1) * 0.5)
        if any(_flat_on(_m, _x, _y) for _x, _y in _CHAIN_SEGS):
            continue
        _q0 = (_a[0] + (_b[0] - _a[0]) * _t0, _a[1] + (_b[1] - _a[1]) * _t0)
        _q1 = (_a[0] + (_b[0] - _a[0]) * _t1, _a[1] + (_b[1] - _a[1]) * _t1)
        s.append('  <path d="%s"/>' % _fl_path([_q0, _q1]))
s.append('</g>')

# 实线：两条外缘链（含补回的 AF、BH）——用统一线宽。
s.append('<g id="VISIBLE_FLAT" stroke="%s" stroke-width="3" fill="none" stroke-linejoin="round" stroke-linecap="round">' % BLACK)
s.append('  <path d="%s"/>' % _fl_path(_CH1))
s.append('  <path d="%s"/>' % _fl_path(_CH2))
for _ea, _eb in _EXTRA_SOLID:
    s.append('  <path d="%s"/>' % _fl_path([_ea, _eb]))
s.append('</g>')

# 前中 V 开口：淡虚线（灰、比一般内部虚线浅）。顶边 E→I（P′→P）已含在链1里。
s.append('<g id="NECKCUT_FLAT" stroke="%s" stroke-width="2.4" fill="none" stroke-dasharray="10 8" opacity="0.8">' % GRAY)
for _sx in (-1, 1):
    s.append('  <path d="%s"/>' % _fl_path([(_sx * SLIT_HALF, L_BODY), (0.0, 0.0)]))
s.append('</g>')

s.append('<g id="MARK_FLAT" stroke="%s" stroke-width="2" fill="none">' % BLACK)
for q in (_O_PT, _H_PT, _Hp_PT, _P_PT, _Pp_PT):
    s.append('  <path d="M %.1f %.1f L %.1f %.1f M %.1f %.1f L %.1f %.1f"/>' % (
        X(q[0]) - 10, FY(q[1]) - 10, X(q[0]) + 10, FY(q[1]) + 10,
        X(q[0]) - 10, FY(q[1]) + 10, X(q[0]) + 10, FY(q[1]) - 10))
s.append('</g>')
s.append('<g font-family="sans-serif" font-size="26" fill="%s">' % BLACK)
for q, _lab in ((_O_PT, "O"), (_H_PT, "H"), (_Hp_PT, "H′"), (_P_PT, "P"), (_Pp_PT, "P′")):
    s.append('  <text x="%.1f" y="%.1f">%s</text>' % (X(q[0]) + 14, FY(q[1]) - 14, _lab))
s.append('</g>')

# 接襕（旧名「接襕」，仅显示名改）贴摆一圈的成衣叠画（形状/尺寸未改，只换 FY 映射）
s.append('<g id="JIELAN_FLAT" stroke="%s" stroke-width="2.6" fill="none">' % BLACK)
s.append('  <path d="M %.1f %.1f L %.1f %.1f L %.1f %.1f L %.1f %.1f Z"/>' % (
    X(-BODY_W), FY(0.0), X(BODY_W), FY(0.0),
    X(BODY_W), FY(-SHANG_H), X(-BODY_W), FY(-SHANG_H)))
s.append('</g>')
# 接襕内部：H 侧（Z–AF）实线（用户：其余实线）；H′ 侧（AB–AG）在里层 → 虚线。
for _qx, _hide in ((_H_PT[0], False), (_Hp_PT[0], True)):
    s.append('<path d="M %.1f %.1f L %.1f %.1f" stroke="%s" stroke-width="1.8" fill="none"%s/>' % (
        X(_qx), FY(0.0), X(_qx), FY(-SHANG_H), BLACK,
        ' stroke-dasharray="14 10"' if _hide else ''))
s.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="24" fill="%s" '
         'text-anchor="end">成衣缝合后（贴摆一圈；两条细线过 H / H′＝该片起点边 / 终点边）</text>' % (
             X(-BODY_W) - 24, FY(-SHANG_H / 2) + 8, BLACK))

# 平铺的尺寸说明
s.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="28" fill="%s">平铺 %d（通袖）× 高 %d（衣长）｜ 袖 %d 长 × 袖口高 %d ｜ 袖底 y=%d（以下单侧 %d，圆角 R%.0f）｜ 接襕高 %d</text>'
         % (MARGIN, FLAT_TOP - 102, GRAY, round(S), round(L_BODY), round(JS), round(JS),
            round(Y_ARM), round(BODY_W), BODY_R, round(SHANG_H)))

# 100mm 标尺
bx0, by0 = MARGIN, TOTAL_H - 110
s.append('<g id="SCALE" stroke="%s" stroke-width="2.4" fill="none">' % BLACK)
for k in range(11):
    hh = 30 if k % 5 == 0 else 16
    s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (bx0 + k * 100, by0, bx0 + k * 100, by0 - hh))
s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (bx0, by0, bx0 + 1000, by0))
s.append('</g>')
s.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="26" fill="%s">100mm 校验标尺（打印后实测，误差应 ≤0.5mm）</text>'
         % (bx0, by0 + 46, BLACK))
s.append('</svg>')

HERE = os.path.dirname(os.path.abspath(__file__))
fp = os.environ.get("HANFU_OUT") or os.path.join(HERE, "深衣_V4C.svg")
open(fp, "w", encoding="utf-8").write("\n".join(s))

_side = fp.rsplit(".", 1)[0] + ".pieces.json"
json.dump({
    "params": P,
    "resolved": {"S": S, "HALF_S": HALF_S, "X_SPLIT": X_SPLIT, "CLOTH_H": CLOTH_H,
                 "OUT_H": OUT_H, "L_BODY": L_BODY, "JS": JS, "Y_FOLD": Y_FOLD,
                 "Y_OUT_LO": Y_OUT_LO, "Y_OUT_HI": Y_OUT_HI, "Y_ARM": Y_ARM,
                 "SLIT_HALF": SLIT_HALF, "FAB_W": FAB_W,
                 "BODY_W": BODY_W, "BODY_R": BODY_R,
                 "COLLAR_W": COLLAR_W, "H_X": _H_PT[0],
                 "LEAD_LEN": _LEAD_LEN,
                 # 裁片/整衣 DXF 用的派生量（build_pieces_v4c / export_dxf_whole_v4c 只读不重算）
                 "SHANG_L": SHANG_L, "SHANG_H": SHANG_H,
                 "SEG_F": _SEG_F, "SEG_B": _SEG_B, "XC": _XC,
                 "H_PT": list(_H_PT), "P_PT": list(_P_PT),
                 "SA": dict(seam=SEAM_SA, hem=HEM_SA, cuff=CUFF_SA)},
    "canvas": [CANVAS_W, TOTAL_H],
    "pieces": [{"name": p["name"], "qty": p["qty"], "ox": p["_ox"], "oy": p["_oy"],
                "box": list(p["_box"]), "cmds": p["cmds"], "grain": list(p["grain"]),
                "cmds_net": p.get("cmds_net"), "cmds_cut": p.get("cmds_cut"),
                "edge_kind": p.get("edge_kind"), "marks": p.get("marks"),
                "seam_info": p.get("seam_info"),
                "notches": [list(n) for n in p["notches"]]} for p in placed],
    "net_strips": [dict(st) for st in STRIPS],
    "seam_rule": dict(seam=SEAM_SA, hem=HEM_SA, cuff=CUFF_SA, fold=0.0,
                      finished_S=S - 6 * SEAM_SA - 2 * CUFF_SA),
}, open(_side, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print(json.dumps({"file": fp, "S": S, "衣身长": L_BODY, "接袖长": JS,
                  "内侧经向": CLOTH_H, "外侧经向": OUT_H,
                  "侧缝段": [0, Y_ARM], "袖段": [Y_ARM, L_BODY],
                  "衣身宽": {"单侧": BODY_W, "总宽": 2 * BODY_W, "毛样圆角": round(BODY_R, 2)},
                  "接襕长": round(SHANG_L, 2),
                  "领条长(H→P，含后领口)": round(_LEAD_LEN, 2), "领宽": COLLAR_W}, ensure_ascii=False))
