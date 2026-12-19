# -*- coding: utf-8 -*-
"""
原始直领交襟衣 V1C · 裁片/排料图（V1 系列新建版型 · 底＝V1B 整份拷贝）
────────────────────────────────────────────────────────────────
**本文件＝ `build_v1b.py` 的整份拷贝**（2026-12-11，按用户指令在古制-V1 系列下新建）。
以后 V1C 的改动只落在本文件，不动 V1B。

第 1 步（2026-12-11）：**单幅长上限 100cm**（`FAB_L_MAX`）
  · 上限量在**毛样经向**：内侧布毛样 ＝ 2×衣身长 ＋ 2×下摆 20 ≤ 1000 ⇒ **衣身长 480**
    （毛样正好 1000）——衣身布由 V1B 的 1690 毛缩短到 1000 毛。
  · 外侧布毛样 646 未超限，接袖长仍 **313**（用户定），不动。
  · 领条长 1133.2 虽超过 100cm，用户判定**合法**，后续不再处理。
  · 衣身长 > 480 时脚本直接报错，不静默裁短。

下面这段是 V1B 的口径说明，原样保留作参照。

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
衣身长只动内侧块与开领弦长（→ 领条长跟着变），接袖长只动外侧块与袖口高。

折后（成衣）按 y 从下往上两段：
  0 … 衣身长−接袖长   侧缝段（x ＝ ±500，前片缝后片）
  衣身长−接袖长 … 衣身长  袖段（外侧块在这里，袖口高 ＝ 接袖长；x ＝ ±1000 是袖口）

★ 所以 V1 → V1B 没有「加块」「加缝」这一步：四块布与三条缝的位置一模一样，
  变的是**外侧块两头各短 L_BODY − JS**，于是 x = ±500 那条边被切成两段重新赋义
  （y (L_BODY−JS)…L_BODY ＝ 接袖缝，y 0…(L_BODY−JS) ＝ 侧缝），
  并且**袖底从下摆抬到了 y ＝ L_BODY − JS**（默认 512）。

★ 2026-12-18：新增「衣身宽」BODY_W（袖底以下单侧半宽，默认 500；250–500）。
  袖底平面（折后 y＝L_BODY−JS）及以上不动（仍单侧 500）；以下内侧布外缘内收到 BODY_W，
  内凹转角倒圆角：毛样 R＝min(30, 500−BODY_W)，净样同心 R＋10；沿袖底平面对称。
  接襕净长随下摆宽联动：4×BODY_W（外襟 W ＋ 后片 2W ＋ 内襟 W；默认 2000）。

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
    L_BODY=480.0,       # ★衣身长（＝对折后衣长＝中缝长）—— 控内侧块
                        #   第 1 步（2026-12-11）：单幅长上限 100cm ⇒ 毛样 2×480＋2×20 ＝ 1000
    FAB_L_MAX=1000.0,   # 单幅长上限（毛样经向），用户 2026-12-11 定
    JS=313.0,           # ★接袖长（＝对折后袖口高＝袖根长）—— 控外侧块
                        #   默认取**文物基准**（＝`../hanfu-zhidui` 同一基准）：
                        #   衣身长 825、接袖长 313 ⇒ 袖底在 y ＝ 825 − 313 ＝ 512。
                        #   ⚠ 不要用厂商基准（770 − 492.8 ＝ 277.2）：换基准可以，但**同图不许混**，
                        #   混了就会出现 55mm 的假"肩线差"（2026-11-27 修）。
    NECK_W=160.0,       # ★领口宽（＝前中剪开两道之间的间距）
    COLLAR_W=30.0,      # ★领条宽（＝立起高）
    BODY_W=500.0,       # ★衣身宽（袖底以下单侧半宽；袖底及以上仍 500；250–500）
    JL_H=345.0,         # ★接襕净高（2026-12-11 第 2 步）：总衣长 ＝ 衣身 ＋ 接襕 ＝ 480 ＋ 345 ＝ 825
                        #   （825 ＝ V1B 折叠后的衣长；用户口径：原衣 ＋ 接襕 ＝ 总衣长）
)
P = dict(_DEF)
P.update(json.loads(os.environ.get("HANFU_PARAMS", "{}")))

FAB_W = P["FAB_W"]; N_PANEL = int(P["N_PANEL"])
L_BODY = P["L_BODY"]; JS = P["JS"]
NECK_W = P["NECK_W"]; COLLAR_W = P["COLLAR_W"]
FAB_L_MAX = P["FAB_L_MAX"]            # 单幅长上限（毛样经向），第 1 步 2026-12-11
JL_H = P["JL_H"]                      # 接襕净高（第 2 步）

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
BODY_W = float(P["BODY_W"])            # ★袖底以下衣身单侧半宽（毛样外缘 x；默认 500）
if not (0.0 < BODY_W <= FAB_W + 1e-9):
    raise SystemExit("衣身宽 %.1f 越界：必须在 (0, 幅宽 %.0f] 内" % (BODY_W, FAB_W))
BODY_R = bodywide.eff_r(FAB_W, BODY_W, limit=Y_ARM)  # 毛样凹角半径；BODY_W=500 → 0（无台阶）

SLIT_HALF = NECK_W / 2.0
_CG = collar.geom(SLIT_HALF, L_BODY, COLLAR_W)
EDGE_LEN, N_X, N_Y = _CG["edge"], _CG["nx"], _CG["ny"]
# 第 3 步（2026-12-11）：领条沿接襕的两条端边各延长 JL_H（O 处 9.5° 折角按斜接，长度不再加余量）
COLLAR_L0 = _CG["length"]                       # 只到 O：2×弦 ＋ 开领宽
COLLAR_L = COLLAR_L0 + 2.0 * JL_H               # 连到接襕新下摆：1823.24
NTH, NECK_H = _CG["top_half"], _CG["stand"]
LAPEL_FOLD = COLLAR_W

# ── 缝份常数（先定义，片函数要用）───────────────────────────────
SEAM_SA, HEM_SA, CUFF_SA = 10.0, 20.0, 20.0
_SHAPE_TXT = (("袖底 y=%d 以下收窄为单侧 %d（毛样凹角 R%.0f、净样同心 R%.0f）"
               % (round(Y_ARM), round(BODY_W), BODY_R, BODY_R + SEAM_SA)) if BODY_R > 0 else
              "袖底 y=%d 以下衣身单侧 %d（未收窄）" % (round(Y_ARM), round(BODY_W)))

# ── 接襕（第 2 步，2026-12-11）──────────────────────────────────
# 净长 ＝ 路线 O→E→D→O ＝ W（右片）＋2W（后片）＋W（左片）＝ 4×BODY_W（默认 2000）
# 两端在 O **不缝合**（前中开口贯通），只折光 20；上缘接衣身下摆 10；下缘是新下摆 20
JL_LEN = 4.0 * BODY_W
JL_TOP_SA, JL_BOT_SA, JL_END_SA = 10.0, 20.0, 20.0
JL_CUT_L = JL_LEN + 2 * JL_END_SA            # 毛样长 2040
JL_CUT_H = JL_H + JL_TOP_SA + JL_BOT_SA      # 毛样高 375

# ── 单幅长上限（第 1 步，2026-12-11）───────────────────────────────
# 毛样经向＝实际从布幅上裁下来的长度；超过上限说明这块布根本裁不出来，直接报错，不静默裁短。
_KL = CLOTH_H + 2 * HEM_SA            # 内侧布毛样经向
_OL = OUT_H + 2 * SEAM_SA             # 外侧布毛样经向
if _KL > FAB_L_MAX + 1e-6:
    raise SystemExit(
        "内侧布毛样经向 %.1f 超过单幅长上限 %.0f：衣身长最长 %.1f（＝(%.0f − 2×%.0f) / 2）"
        % (_KL, FAB_L_MAX, (FAB_L_MAX - 2 * HEM_SA) / 2.0, FAB_L_MAX, HEM_SA))
if _OL > FAB_L_MAX + 1e-6:
    raise SystemExit("外侧布毛样经向 %.1f 超过单幅长上限 %.0f" % (_OL, FAB_L_MAX))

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


def collar_piece():
    """领条 ×1：成品宽 C ＝ COLLAR_W（立起高）→ **裁宽 2C**，沿中线对折。"""
    cut_w = 2.0 * COLLAR_W
    return {
        "name": "领条", "qty": 1, "grain": (1, 0),
        "cmds": [("M", (0, 0)), ("L", (COLLAR_L, 0)),
                 ("L", (COLLAR_L, cut_w)), ("L", (0, cut_w)), ("Z",)],
        "marks": [[(0.0, COLLAR_W), (COLLAR_L, COLLAR_W)],
                  [(JL_H, 0.0), (JL_H, cut_w)], [(COLLAR_L - JL_H, 0.0), (COLLAR_L - JL_H, cut_w)]],
        "seams": [], "notches": [(COLLAR_L / 2 - SLIT_HALF, 0), (COLLAR_L / 2 + SLIT_HALF, 0),
                                 (JL_H, 0), (COLLAR_L - JL_H, 0)],
        "dims": [("L", (0, 0), (COLLAR_L, 0), "领条 %d × 裁宽 %d（成品 %d）＝2×(%.1f＋%d)＋%d"
                  % (round(COLLAR_L), round(cut_w), round(COLLAR_W),
                     _CG["edge"], round(JL_H), round(NECK_W)))],
    }


def jielan_piece():
    """接襕 ×1：净 2000 × JL_H 的矩形布条（第 2 步）。

    上缘＝接衣身下摆（缝份 10，衣身那边留 20、缝合时剪掉 10）；
    下缘＝新下摆（20）；两端＝前中开口，**不缝合**，只折光 20。
    路线：O(左端) → E → D → O(右端)，三段 W / 2W / W（W＝衣身宽 BODY_W，默认 500/1000/500）。
    """
    w, h = JL_CUT_L, JL_CUT_H
    nx0, ny0 = JL_END_SA, JL_BOT_SA          # 净样左下角
    nx1, ny1 = w - JL_END_SA, h - JL_TOP_SA   # 净样右上角
    return {
        "name": "接襕", "qty": 1, "grain": (1, 0),
        "cmds": [("M", (0, 0)), ("L", (w, 0)), ("L", (w, h)), ("L", (0, h)), ("Z",)],
        "cmds_net": [[["M", [nx0, ny0]], ["L", [nx1, ny0]], ["L", [nx1, ny1]],
                      ["L", [nx0, ny1]], ["Z"]]],
        "seams": [],
        # 上缘三段分界：O(两端) / E(W) / D(3W)；随衣身宽联动
        "notches": [(nx0, ny1), (nx0 + BODY_W, ny1), (nx1 - BODY_W, ny1), (nx1, ny1)],
        "marks": [[(nx0 + BODY_W, ny0), (nx0 + BODY_W, ny1)],
                  [(nx1 - BODY_W, ny0), (nx1 - BODY_W, ny1)]],
        "dims": [("L", (0, 0), (w, 0), "毛样长 %d（净 %d ＝ %.0f＋%.0f＋%.0f）"
                  % (round(w), round(JL_LEN), BODY_W, 2 * BODY_W, BODY_W)),
                 ("L", (w, 0), (w, h), "毛样高 %d（净 %d）" % (round(h), round(JL_H)))],
        "note": "上缘接缝 10、下缘下摆 20、两端折光 20（O 处不缝合）",
    }


PIECES = [body_inner(), body_outer(), collar_piece(), jielan_piece()]

# ── 缝份（2026-11-30）：布即毛样、缝份向内让 ────────────────────────
# 内侧布（1 幅 500 × 2×衣身长）：左右两端＝幅缝（中缝 / 与外侧布接）各 10；上下＝下摆 20。
# 外侧布（1 幅 500 × 2×接袖长）：内侧＝幅缝（侧缝／接袖缝）10；外侧＝袖口 20；
#   上下＝袖底缝（折后上下重合、与镜像片缝合）10。
# 领条：成品 30 → 裁宽 60，对折线 30；长边 0、两端 10。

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
    elif _p["name"] == "外侧布":
        _p["cmds_net"] = [_rect(SEAM_SA, SEAM_SA, FAB_W - CUFF_SA, SEAM_SA + OUT_H)]
        _p["seam_info"] = dict(ok=True, mode="rect",
                               msgs=["净样：内侧幅缝 10、外侧袖口 20、上下袖底缝 10"])
    elif _p["name"] == "接襕":
        # 接襕已在 jielan_piece() 里给了净样环：上 10 / 下 20 / 两端 20
        _p["seam_info"] = dict(ok=True, mode="rect",
                               msgs=["净样：上缘接缝 10、下缘下摆 20、两端折光 20（O 处不缝合）"])
    else:
        _p["edge_kind"] = [("free", 0.0), ("seam", 10.0), ("free", 0.0), ("seam", 10.0)]
        _net, _cut, _info = seam.allow_polygon(_p["cmds"], _p["edge_kind"])
        _ok, _msgs = seam.self_check(_net, _cut, _p["edge_kind"])
        _p["cmds_cut"] = seam.cmds_of(_cut)
        _p["seam_info"] = dict(ok=_ok, msgs=_msgs, segments=_info["segments"])
        if not _ok:
            raise SystemExit("领条缝份自检失败：%s" % "；".join(_msgs))

# ── 布局 ───────────────────────────────────────────────────────────
MARGIN = 170.0
CANVAS_W = 3400.0
MAIN_OX = CANVAS_W / 2.0
MAIN_OY = 500.0
LEG_H = 640.0
FLAT_OY = MAIN_OY + CLOTH_H + LEG_H + 400     # +400：③ 上方留白给标题/说明/点位字母
FLAT_H = L_BODY
COLLAR_OY = FLAT_OY + FLAT_H + 540
JL_OY = COLLAR_OY + 470                      # ⑤ 接襕裁片：另起一行
TOTAL_H = JL_OY + (JL_H + 30) + 260

placed = []
for p in PIECES:
    if p["name"] == "内侧布":
        p["_ox"], p["_oy"] = MAIN_OX, MAIN_OY
        box = (MAIN_OX - FAB_W, MAIN_OY, MAIN_OX + FAB_W, MAIN_OY + CLOTH_H + 2 * HEM_SA)
    elif p["name"] == "外侧布":
        p["_ox"], p["_oy"] = MARGIN + COLLAR_L + 320, COLLAR_OY
        box = (p["_ox"], COLLAR_OY, p["_ox"] + FAB_W, COLLAR_OY + OUT_H + 2 * SEAM_SA)
    elif p["name"] == "接襕":
        p["_ox"], p["_oy"] = MARGIN, JL_OY
        box = (MARGIN, JL_OY, MARGIN + JL_CUT_L, JL_OY + JL_CUT_H)
    else:                                   # 领条：box 高度＝裁宽 2C（2026-12-11 修：原来写成 C，父程序排料会压片）
        p["_ox"], p["_oy"] = MARGIN, COLLAR_OY
        box = (MARGIN, COLLAR_OY, MARGIN + COLLAR_L, COLLAR_OY + 2 * COLLAR_W)
    p["_box"] = box
    placed.append(p)

# ── SVG ────────────────────────────────────────────────────────────
BLACK, RED, BLUE = "#1a1a1a", "#b3241c", "#1a4d8f"
GRAY, GREEN, ORANGE = "#6f6f6f", "#1d6b3a", "#b85400"
s = []
s.append('<?xml version="1.0" encoding="UTF-8"?>')
s.append('<svg xmlns="http://www.w3.org/2000/svg" width="%dmm" height="%dmm" viewBox="0 0 %d %d">'
         % (CANVAS_W, TOTAL_H, CANVAS_W, TOTAL_H))
s.append('<title>原始直领交襟衣 V1C · 四块布双长（衣身长 / 接袖长）</title>')
s.append('<rect width="100%" height="100%" fill="#ffffff"/>')

def X(x): return x + MAIN_OX
def Y(y): return MAIN_OY + (CLOTH_H - y)

def seg(x1, y1, x2, y2, color, w=2.0, dash=""):
    d = ' stroke-dasharray="%s"' % dash if dash else ""
    return ('<path d="M %.1f %.1f L %.1f %.1f" stroke="%s" stroke-width="%.1f" fill="none"%s/>'
            % (X(x1), Y(y1), X(x2), Y(y2), color, w, d))

def txt(x, y, t, size=30, color=BLACK, anchor="start", weight=None):
    wt = ' font-weight="600"' if weight else ""
    return ('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="%d" fill="%s" '
            'text-anchor="%s"%s>%s</text>' % (X(x), Y(y), size, color, anchor, wt, t))

# ---- 主图：四块布（外侧块骑在折线上）----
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

# 前中剪开（弦）
s.append('<g id="SLIT" stroke="%s" stroke-width="3.4" fill="none">' % RED)
for sx in (-1, 1):
    s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (X(sx * SLIT_HALF), Y(L_BODY), X(0.0), Y(0)))
s.append('</g>')

# 领条内缘
s.append('<g id="LAPELFOLD" stroke="%s" stroke-width="2.4" fill="none" stroke-dasharray="18 12">' % GREEN)
for sx in (-1, 1):
    s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (
        X(sx * (SLIT_HALF + N_X * COLLAR_W)), Y(L_BODY + N_Y * COLLAR_W),
        X(sx * N_X * COLLAR_W), Y(N_Y * COLLAR_W)))
s.append('</g>')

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
s.append(dim_h(-BODY_W, BODY_W, -150,
               "衣身宽 %d（袖底以下单侧 %d；袖底及以上仍 %d）" % (round(2 * BODY_W), round(BODY_W), round(FAB_W)),
               BLUE, 26, -18))
# 内侧/外侧经向不另标尺寸链：两种布的尺寸已直接写在块上（见下面两条 txt）
s.append(dim_v(-HALF_S - 120, Y_ARM, L_BODY, "袖口高 %d" % round(JS), BLUE, 26, -24, "end"))
s.append(dim_v(-HALF_S - 420, 0, L_BODY, "衣身长 %d" % round(L_BODY), BLUE, 26, -24, "end"))
s.append(dim_h(-SLIT_HALF, SLIT_HALF, L_BODY + 90, "剪口 %d" % round(NECK_W), BLUE, 24, 30))
s.append('</g>')

# 标题
s.append('<g font-family="sans-serif" fill="%s">' % BLACK)
s.append('  <text x="%.1f" y="96" font-size="52" font-weight="600">四块布 · V1C（衣身长 %d ／ 接袖长 %d）</text>'
         % (MARGIN, round(L_BODY), round(JS)))
s.append('  <text x="%.1f" y="152" font-size="30" fill="%s">幅宽 %.0f 不动 · 内侧块 ×2 经向 ＝ 2×衣身长 · 外侧块 ×2 经向 ＝ 2×接袖长 · '
         '四块共用同一条折线 · 沿中缝对称 · 通袖 %d</text>'
         % (MARGIN, GRAY, FAB_W, round(S)))
s.append('  <text x="%.1f" y="200" font-size="30" fill="%s">现用：衣身长 %d（中缝长；受单幅长上限 %d 约束）／接袖长 %d（袖口高＝袖根，外侧布毛样 %d）｜袖底 y=%d 是侧缝与接袖缝的分界｜%s</text>'
         % (MARGIN, GRAY, round(L_BODY), round(FAB_L_MAX), round(JS), round(_OL), round(Y_ARM), _SHAPE_TXT))
s.append('  <text x="%.1f" y="248" font-size="30" fill="%s">第 1 步：单幅长上限 %d（毛样经向）⇒ 衣身长 %.0f；内侧布毛样 %.0f ＝ 净 %.0f ＋ 下摆 2×%.0f｜外侧布毛样 %.0f 未超限</text>'
         % (MARGIN, RED, round(FAB_L_MAX), round(L_BODY), round(_KL), round(CLOTH_H), round(HEM_SA), round(_OL)))
s.append('</g>')

# 图例
ly = -260
s.append('<g font-family="sans-serif" font-size="28" fill="%s">' % BLUE)
s.append('  <text x="%.1f" y="%.1f">┄ 拼幅缝：中缝 x=0（通高）、内外缝 x=±%.0f（只在外侧块那一段）</text>'
         % (MARGIN, Y(ly), X_SPLIT))
s.append('</g>')
s.append('<g font-family="sans-serif" font-size="28" fill="%s">' % ORANGE)
s.append('  <text x="%.1f" y="%.1f">┈ 对折线（肩线）y=%d：四块共用一条，外侧块骑在两侧、两头各短 %d（短在袖口一头）</text>'
         % (MARGIN, Y(ly - 48), round(Y_FOLD), round(L_BODY - JS)))
s.append('</g>')
s.append('<g font-family="sans-serif" font-size="28" fill="%s">' % RED)
s.append('  <text x="%.1f" y="%.1f">— 前中剪开：颈侧点 (±%d, %d) → 下摆中点 (0, 0)，两道</text>'
         % (MARGIN, Y(ly - 96), round(SLIT_HALF), round(L_BODY)))
s.append('</g>')
s.append('<g font-family="sans-serif" font-size="28" fill="%s">' % GRAY)
s.append('  <text x="%.1f" y="%.1f">— 细灰：内侧块布边（外侧块没盖到的上下两段）→ 折后就是侧缝段 y 0…%d</text>'
         % (MARGIN, Y(ly - 144), round(Y_ARM)))
s.append('</g>')
s.append('<g font-family="sans-serif" font-size="28" fill="%s">' % BLUE)
s.append('  <text x="%.1f" y="%.1f">╌ 净样＝成衣边：幅缝各 %d、袖口 %d、下摆 %d、袖底缝 %d、对折 0 ⇒ 成衣通袖 %d（= 2000 − 6×10 − 2×20）</text>'
         % (MARGIN, Y(ly - 190), SEAM_SA, CUFF_SA, HEM_SA, SEAM_SA,
            round(S - 6 * SEAM_SA - 2 * CUFF_SA)))
s.append('</g>')

# ---- 副图：成衣平铺（袖在肩上）----
FY = FLAT_OY
def F(y): return FY + (FLAT_H - y)

s.append('<g id="FLAT" stroke="%s" stroke-width="3" fill="none" stroke-linejoin="round">' % BLACK)
s.append('  <path d="%s"/>' % bodywide.svg_path(
    bodywide.flat_cmds(HALF_S, Y_ARM, L_BODY, BODY_W, FAB_W, BODY_R), X, F))
s.append('</g>')

s.append('<g id="FSEAM" stroke="%s" stroke-width="1.8" fill="none">' % BLACK)
for xx in (-X_SPLIT, X_SPLIT):
    s.append('  <path d="M %.1f %.1f L %.1f %.1f" stroke-dasharray="16 10"/>' % (X(xx), F(Y_ARM), X(xx), F(L_BODY)))
s.append('  <path d="M %.1f %.1f L %.1f %.1f" stroke-dasharray="24 14"/>' % (X(0.0), F(0), X(0.0), F(L_BODY)))
for sx in (-1, 1):
    s.append('  <path d="M %.1f %.1f L %.1f %.1f" stroke-width="3"/>  # 外露襟缘＝V口：实线' % (
        X(sx * SLIT_HALF), F(L_BODY), X(0.0), F(0)))
# 领条内缘：肩线 → O → 沿接襕端边向下（第 3 步延长，O 处斜接）
_t2 = COLLAR_W * (1.0 + N_X) / N_Y              # 弦偏移线与竖直线 x=∓C 的交点参数
_YMIT = N_Y * COLLAR_W + _t2 * N_X              # 斜接点 y（≈2.5）
for sx in (-1, 1):
    s.append('  <path d="M %.1f %.1f L %.1f %.1f L %.1f %.1f L %.1f %.1f" stroke-width="1.8" stroke-dasharray="16 10"/>' % (
        X(sx * (SLIT_HALF + N_X * COLLAR_W)), F(L_BODY) - N_Y * COLLAR_W,
        X(sx * N_X * COLLAR_W), F(0) + N_Y * COLLAR_W,
        X(-sx * COLLAR_W), F(_YMIT),
        X(-sx * COLLAR_W), F(-JL_H)))
s.append('</g>')

s.append('<g id="FCOLLAR" stroke="%s" stroke-width="3" fill="none">' % BLACK)
s.append('  <path d="M %.1f %.1f L %.1f %.1f L %.1f %.1f L %.1f %.1f Z"/>' % (
    X(-SLIT_HALF), F(L_BODY), X(-NTH), F(L_BODY) - NECK_H,
    X(NTH), F(L_BODY) - NECK_H, X(SLIT_HALF), F(L_BODY)))
s.append('</g>')

# ---- 接襕（第 2 步）：正面左右各 500 × JL_H，O 处两端不缝合 ----
s.append('<g id="JIELAN" stroke="%s" stroke-width="3" fill="none" stroke-linejoin="round">' % BLACK)
# 接襕外框＝可见外轮廓实线；前中 O→O′（左右接襕拼缝）＝内部黑虚线
s.append('  <path d="M %.1f %.1f L %.1f %.1f L %.1f %.1f L %.1f %.1f Z"/>' % (X(-BODY_W), F(0), X(BODY_W), F(0), X(BODY_W), F(-JL_H), X(-BODY_W), F(-JL_H)))
s.append('  <path d="M %.1f %.1f L %.1f %.1f" stroke-width="2.4" stroke-dasharray="16 10"/>' % (X(0.0), F(0), X(0.0), F(-JL_H)))
s.append('</g>')
s.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="30" fill="%s">接襕（前）%d × %d ×2 ｜ O 处两端不缝合 ｜ 领条沿两边各延长 %d</text>'
         % (X(0.0) + 78, F(-JL_H * 0.72) + 10, BLACK, round(BODY_W), round(JL_H), round(JL_H)))

# ---- 平铺转角点位 A–N（2026-12-11，用户要求给点位起名以便逐点沟通）----
# (字母, 服装坐标 x, y, 标注偏移 dx, dy)；dy>0 表示向页面**上**
_PT = [
    ("A", -HALF_S, L_BODY, -105, 55),          # 左袖口上角
    ("B", -HALF_S, Y_ARM, -105, -55),          # 左袖口下角（袖底）
    ("C", -BODY_W, Y_ARM - BODY_R, -62, -62),  # 左侧缝上端（圆角与侧缝切点）
    ("D", -BODY_W, 0.0, -78, -66),             # 左下摆角
    ("E", BODY_W, 0.0, 78, -66),               # 右下摆角
    ("F", BODY_W, Y_ARM - BODY_R, 62, -62),    # 右侧缝上端（圆角与侧缝切点）
    ("G", HALF_S, Y_ARM, 105, -55),            # 右袖口下角
    ("H", HALF_S, L_BODY, 105, 55),            # 右袖口上角
    ("I", SLIT_HALF, L_BODY, 78, 50),          # 右领口点（＝领条梯形右底角）
    ("J", NTH, L_BODY + NECK_H, 36, 80),       # 领条梯形右上角
    ("K", -NTH, L_BODY + NECK_H, -36, 80),     # 领条梯形左上角
    ("L", -SLIT_HALF, L_BODY, -78, 50),        # 左领口点（＝领条梯形左底角）
    ("M", SLIT_HALF, L_BODY, 78, -10),         # 与 I 同点：梯形右底角（压在下）
    ("N", -SLIT_HALF, L_BODY, -78, -10),       # 与 L 同点：梯形左底角
    ("O", 0.0, 0.0, 0, -84),                   # 下摆中点＝DE 中点；接襕两端在此对接（不缝合）
]
s.append('<g id="PT" font-family="sans-serif" fill="%s">' % BLACK)
for _nm, _px, _py, _dx, _dy in _PT:
    s.append('  <circle cx="%.1f" cy="%.1f" r="9"/>' % (X(_px), F(_py)))
    s.append('  <text x="%.1f" y="%.1f" font-size="34" font-weight="600" text-anchor="middle" '
             'fill="%s">%s</text>'
             % (X(_px) + _dx, F(_py) - _dy, BLACK, _nm))
s.append('</g>')

s.append('<g font-family="sans-serif" fill="%s">' % BLACK)
s.append('  <text x="%.1f" y="%.1f" font-size="52" font-weight="600">③ 成衣平铺：衣身 %d ＋ 接襕 %d ＝ 总衣长 %d</text>'
         % (MARGIN, FY - 240, round(L_BODY), round(JL_H), round(L_BODY + JL_H)))
s.append('  <text x="%.1f" y="%.1f" font-size="30" fill="%s">平铺 %d（通袖）× 高 %d（连襕总长）｜ 袖 %d 长 × 袖口 %d 高 ｜ 侧缝 y 0…%d（以下单侧 %d，圆角 R%.0f），接袖缝 y %d…%d ｜ 接襕净 %d × %d（%.0f＋%.0f＋%.0f；正面单侧 %d）｜ 领条延长至 %.1f</text>'
         % (MARGIN, FY - 186, GRAY, round(S), round(L_BODY + JL_H), round(X_SPLIT), round(JS),
            round(Y_ARM), round(BODY_W), BODY_R, round(Y_ARM), round(L_BODY),
            round(JL_LEN), round(JL_H), BODY_W, 2 * BODY_W, BODY_W, round(BODY_W), COLLAR_L))
s.append('</g>')
# 点位说明（2026-12-11：为逐点沟通给平铺图转角起名）
s.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="27" fill="%s">'
         '点位：A–H＝外轮廓八角 ｜ I、L＝领口点 ｜ J、K＝领条梯形上角 ｜ M、N＝与 I、L 同点 ｜ O＝下摆中点（接襕两端）</text>'
         % (MARGIN, FY - 134, RED))

# ---- 领条 / 外侧布 / 内侧布 裁片 ----
cp = [p for p in placed if p["name"] == "领条"][0]
s.append('<g id="CUT" stroke="%s" stroke-width="3" fill="none">' % BLACK)
s.append('  <path d="M %.1f %.1f L %.1f %.1f L %.1f %.1f L %.1f %.1f Z"/>' % (
    cp["_ox"], cp["_oy"], cp["_ox"] + COLLAR_L, cp["_oy"],
    cp["_ox"] + COLLAR_L, cp["_oy"] + 2 * COLLAR_W, cp["_ox"], cp["_oy"] + 2 * COLLAR_W))
s.append('  <path d="M %.1f %.1f L %.1f %.1f" stroke-dasharray="30 8 6 8" stroke-width="1.8"/>' % (
    cp["_ox"], cp["_oy"] + COLLAR_W, cp["_ox"] + COLLAR_L, cp["_oy"] + COLLAR_W))
s.append('</g>')
s.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="34" font-weight="600" fill="%s">'
         '④ 领条 ×1 ｜ %d × 裁宽 %d（成品 %d，点划线对折）｜ ＝2×(弦 %.1f ＋ 接襕 %d) ＋ 开领宽 %d；O 处两刀口在 %d / %d</text>'
         % (MARGIN, cp["_oy"] - 34, BLACK, round(COLLAR_L), round(2 * COLLAR_W), round(COLLAR_W),
            _CG["edge"], round(JL_H), round(NECK_W), round(JL_H), round(COLLAR_L - JL_H)))
# ---- ⑤ 接襕裁片（净 2000 × JL_H；毛样 2040 × 375）----
jp = [p for p in placed if p["name"] == "接襕"][0]
_jx, _jy = jp["_ox"], jp["_oy"]
s.append('<g id="CUT_JL" stroke="%s" stroke-width="3" fill="none">' % BLACK)
s.append('  <path d="M %.1f %.1f L %.1f %.1f L %.1f %.1f L %.1f %.1f Z"/>' % (
    _jx, _jy, _jx + JL_CUT_L, _jy, _jx + JL_CUT_L, _jy + JL_CUT_H, _jx, _jy + JL_CUT_H))
s.append('</g>')
s.append('<g id="NET_JL" stroke="%s" stroke-width="1.8" fill="none" stroke-dasharray="16 10">' % BLUE)
# 页面坐标 y 向下：_jy 是毛样上缘（接衣身下摆），_jy + JL_CUT_H 是下缘（新下摆）
_NET_T = _jy + JL_TOP_SA                       # 净样上缘（接缝 10）
_NET_B = _jy + JL_CUT_H - JL_BOT_SA            # 净样下缘（下摆 20）
s.append('  <path d="M %.1f %.1f L %.1f %.1f L %.1f %.1f L %.1f %.1f Z"/>' % (
    _jx + JL_END_SA, _NET_T,
    _jx + JL_CUT_L - JL_END_SA, _NET_T,
    _jx + JL_CUT_L - JL_END_SA, _NET_B,
    _jx + JL_END_SA, _NET_B))
s.append('</g>')
# 路线分段：O(左端) → E(+W) → D(+3W) → O(右端)，都落在**上缘**（接衣身下摆那条边）；随衣身宽联动
s.append('<g id="JL_ROUTE" stroke="%s" stroke-width="1.6" fill="none" stroke-dasharray="24 10">' % RED)
for _d in (BODY_W, 3.0 * BODY_W):
    _xx = _jx + JL_END_SA + _d
    s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (_xx, _NET_T, _xx, _NET_B))
s.append('</g>')
s.append('<g id="JL_PT" font-family="sans-serif" fill="%s">' % RED)
for _nm2, _dx2 in (("O", 0.0), ("E", BODY_W), ("D", 3.0 * BODY_W), ("O", JL_LEN)):
    _px2 = _jx + JL_END_SA + _dx2
    s.append('  <circle cx="%.1f" cy="%.1f" r="7"/>' % (_px2, _NET_T))
    s.append('  <text x="%.1f" y="%.1f" font-size="26" font-weight="600" text-anchor="middle" '
             'stroke="#ffffff" stroke-width="4" paint-order="stroke" fill="%s">%s</text>'
             % (_px2, _NET_T + 34, RED, _nm2))
s.append('</g>')
# 两端各 30＝领条延长段（沿接襕两条端边缝合）
s.append('<g id="JL_BAND" stroke="%s" stroke-width="1.8" fill="none" stroke-dasharray="18 12">' % GREEN)
for _bx in (_jx + JL_END_SA + COLLAR_W, _jx + JL_CUT_L - JL_END_SA - COLLAR_W):
    s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (_bx, _NET_T, _bx, _NET_B))
s.append('</g>')


s.append('<g id="JL_DIM" stroke="%s" stroke-width="1.0" fill="%s" font-family="sans-serif" font-size="26">' % (BLUE, BLUE))
s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (_jx, _jy + JL_CUT_H + 40, _jx + JL_CUT_L, _jy + JL_CUT_H + 40))
s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (_jx, _jy + JL_CUT_H + 24, _jx, _jy + JL_CUT_H + 56))
s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (_jx + JL_CUT_L, _jy + JL_CUT_H + 24, _jx + JL_CUT_L, _jy + JL_CUT_H + 56))
s.append('  <text x="%.1f" y="%.1f" text-anchor="middle" stroke="none">毛样长 %d（净 %d ＝ %.0f外襟段 ＋ %.0f后片 ＋ %.0f内襟段）</text>'
         % (_jx + JL_CUT_L / 2, _jy + JL_CUT_H + 78, round(JL_CUT_L), round(JL_LEN), BODY_W, 2 * BODY_W, BODY_W))
s.append('</g>')
s.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="34" font-weight="600" fill="%s">'
         '⑤ 接襕 ×1 ｜ 净 %d × %d（毛样 %d × %d）｜ 上缘接衣身下摆、下缘新下摆；O 处两端折光、不缝合 ｜ 两端 %d ＝领条延长段</text>'
         % (MARGIN, _jy - 34, BLACK, round(JL_LEN), round(JL_H), round(JL_CUT_L), round(JL_CUT_H),
            round(COLLAR_W)))

# 主图里的两种布直接标在图形上
s.append(txt(-FAB_W + 40, CLOTH_H - 70, "内侧布 ×2 ｜ 袖底以上幅宽 %d／以下单侧 %d × 经向 %d（对折后 衣身长 %d）"
             % (round(FAB_W), round(BODY_W), round(CLOTH_H), round(L_BODY)), 28, BLACK))
s.append(txt(-HALF_S + 30, Y_OUT_HI + 55, "外侧布 ×2 ｜ 经向 %d（对折后 袖口高 %d）"
             % (round(OUT_H), round(JS)), 26, BLACK))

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
fp = os.environ.get("HANFU_OUT") or os.path.join(HERE, "原始直领交襟衣_V1C.svg")
open(fp, "w", encoding="utf-8").write("\n".join(s))

_side = fp.rsplit(".", 1)[0] + ".pieces.json"
json.dump({
    "params": P,
    "resolved": {"S": S, "HALF_S": HALF_S, "X_SPLIT": X_SPLIT, "CLOTH_H": CLOTH_H,
                 "OUT_H": OUT_H, "L_BODY": L_BODY, "JS": JS, "Y_FOLD": Y_FOLD,
                 "Y_OUT_LO": Y_OUT_LO, "Y_OUT_HI": Y_OUT_HI, "Y_ARM": Y_ARM,
                 "SLIT_HALF": SLIT_HALF, "FAB_W": FAB_W,
                 "BODY_W": BODY_W, "BODY_R": BODY_R,
                 "COLLAR_L": COLLAR_L, "COLLAR_W": COLLAR_W,
                 "JL_H": JL_H, "JL_LEN": JL_LEN, "JL_CUT_L": JL_CUT_L,
                 "JL_CUT_H": JL_CUT_H, "TOTAL_L": L_BODY + JL_H},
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
                  "领条": [round(COLLAR_L, 2), COLLAR_W]}, ensure_ascii=False))
