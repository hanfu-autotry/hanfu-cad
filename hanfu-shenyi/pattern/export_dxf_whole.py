# -*- coding: utf-8 -*-
"""古制 · 整衣铺开一片 DXF（方案 B：一条连续闭合外轮廓 + 标注）
────────────────────────────────────────────────────────────────
口径：
  · 外轮廓 = 一条连续闭合线：裳段 + 上衣段(4幅, 水平对折)。裳＝左右折、中缝缝合。
    ★V2/V3 已分离：V2 下裳 = 6 幅（3000，左3+右3，两侧 ±750 折）；V3 下裳 = 4 幅（2000，两侧 ±500 折）。
    V2 裳比上衣宽（6 幅 > 4 幅），腰线处**有台阶**；V3 裳与上衣同宽（4 幅），无台阶。
  · 前中 = 斜线开领：颈侧点（±SLIT_HALF，肩线）两条斜线向下摆汇聚（V2 止于腰线 / V3 贯通到裳摆），
    两襟各自独立可滑动（"左右衣襟活动"）；与画图 build_shenyi.py / build_v3.py 的 SLIT 弦一致。
  · 几何里没有"交"：交襟是穿法（两襟交叠着系，交叠量决定上身领形），只进标注。
  · 裳收褶：真实存在，但 DXF 不画褶线，只在标注里写差值（由幅宽推算）。
  · 领条 = 直条另裁（压边可见 40，绕颈后连成一条）；后领不是折出来的部件。
  · 不新增任何尺寸：全部取自 build_shenyi.py / build_v3.py 的 DEF / HANFU_PARAMS。
用法：
  python export_dxf_whole.py            # 默认 V3 窄袖（裳 4 幅）
  HANFU_PARAMS='{"L_BODY":624,"GARMENT_L":1872,"N_SHANG":6}' python export_dxf_whole.py   # V2 宽袖（裳 6 幅）
输出：out/整衣_<名称>.dxf + out/整衣_<名称>_preview.svg/.png（交付前必须自己看过）
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import collar

# ── 参数：与 build_shenyi.py 同一套 DEF（勿在此另立数值）──────────────
_DEF = dict(
    FAB_W=500.0, N_PANEL=4, L_BODY=195.0, GARMENT_L=770.0,
    NECK_W=160.0,        # ★领口宽＝前中开口宽（旋钮）
    COLLAR_W=30.0,       # ★领条宽＝立起高（旋钮；古制统一算法 pattern/collar.py）
    ARMPIT=370.0, ARMPIT_H=200.0, HOOK_OUT=60.0, HOOK_H=70.0,
    N_SHANG=None,        # 裳幅数（None=按版型自动：V2→6 / V3→4；也可由 HANFU_PARAMS 显式覆盖）
)
P = dict(_DEF)
P.update(json.loads(os.environ.get("HANFU_PARAMS", "{}")))
# ★V2/V3 分离：未显式给 N_SHANG 时按衣长判版型定裳幅数（V2=6、V3=4）
if P["N_SHANG"] is None:
    P["N_SHANG"] = 6 if abs(float(P["L_BODY"]) - 624.0) < 1 else 4

FAB_W = P["FAB_W"]; N = int(P["N_PANEL"]); NS = int(P["N_SHANG"])
L_BODY = P["L_BODY"]; SHANG_H = P["GARMENT_L"] - L_BODY
NECK_W = P["NECK_W"]
SLIT = NECK_W / 2.0                 # 前中开口半宽
COLLAR_W = P["COLLAR_W"]
ARP = P["ARMPIT"]; ARP_H = P["ARP_H" if "ARP_H" in P else "ARMPIT_H"] * (L_BODY / 624.0)
HK_H = P["HOOK_H"] * (L_BODY / 624.0)   # 挖弧矢高（弧的腰线端已实测改落在幅缝 ±FAB_W）

S = FAB_W * N / 2.0            # 布片半宽 1000
SH = FAB_W * NS / 2.0          # 裳半宽：V2 6 幅→1500（比上衣宽，有台阶）；V3 4 幅→1000（同宽）
SEG_MID = 2 * L_BODY
W1 = SHANG_H                   # 前腰线（衣带下边）
F = SHANG_H + L_BODY           # 肩线（对折线）
W2 = SHANG_H + SEG_MID         # 后腰线（衣带上边）＝布片顶边
H = W2                         # 布片总高 = 上衣段 + 裳段
# 领条（古制统一算法）：开领＝颈侧点→下摆中点的弦；领条＝平行襟缘等宽带
_CG = collar.geom(SLIT, F, COLLAR_W)
COLLAR_L = _CG["length"]; NTH = _CG["top_half"]; NH = _CG["stand"]
LFLD = COLLAR_W                     # 压边可见 = 带宽
SLIT_W = SLIT * 2

NAME = ("V2宽袖" if abs(L_BODY - 624) < 1 else
        "V3窄袖" if abs(L_BODY - 195) < 1 else
        "自定义_L%d" % round(L_BODY))
_ho = os.environ.get("HANFU_OUT")
if _ho and _ho.lower().endswith(".dxf"):
    DST = _ho; OUTDIR = os.path.dirname(_ho)
elif _ho:
    OUTDIR = _ho; DST = os.path.join(OUTDIR, "整衣_%s.dxf" % NAME)
else:
    OUTDIR = os.path.join(ROOT, "out"); DST = os.path.join(OUTDIR, "整衣_%s.dxf" % NAME)
os.makedirs(OUTDIR, exist_ok=True)

# ── 几何（衣片坐标：x 右正、y 上正、原点=布片下边中点）────────────────
# 前中开领＝斜线（与画图 build_shenyi.py / build_v3.py 一致）：颈侧点 (±SLIT, F) 斜向下摆。
# V2 弦止于腰线 W1；V3 弦贯通到下摆 0。布片轮廓保持完整矩形，斜线走 cutline 图层；
# 不再挖 x=±SLIT 的垂线矩形口（那与画图的斜线构造不符）。
_SLIT_END = W1 if abs(L_BODY - 624) < 1 else 0        # V2→腰线；V3→下摆（同 build_v3 的 Y(0)）
# 外框按 build_shenyi.py 的权威画法：下裳段用 ±SH（V2=1500/6 幅），上衣段用 ±S（1000/4 幅）。
# V2 两段不同宽 → 腰线 y=W1 处有台阶；V3 同宽（±SH==±S）→ 退化为矩形。
# ★毛样：长度方向（经向）向外加 —— 裳摆 −20、上衣顶（折后同为腰线）+10；x 方向是布边/台阶，不动。
SEAM_SA, HEM_SA = 10.0, 20.0
if abs(SH - S) < 1e-9:
    outline = [(-S, -HEM_SA), (S, -HEM_SA), (S, H + SEAM_SA), (-S, H + SEAM_SA)]
else:
    outline = [(-SH, -HEM_SA), (SH, -HEM_SA), (SH, W1), (S, W1),
               (S, H + SEAM_SA), (-S, H + SEAM_SA), (-S, W1), (-SH, W1)]

seams = []   # 拼幅缝：下裳段按 NS 幅、上衣段按 N 幅分别画；背中缝 x=0 单列
# 下裳段（y: 0 → W1）：NS 幅，幅缝在 -SH + FAB_W*k
for k in range(1, NS):
    x = -SH + FAB_W * k
    if abs(x) < 1:
        continue
    seams.append(((x, 0), (x, W1)))
# 上衣段（y: W1 → H）：N 幅，幅缝在 -S + FAB_W*k
for k in range(1, N):
    x = -S + FAB_W * k
    if abs(x) < 1:
        continue
    seams.append(((x, W1), (x, H)))
seams.append(((0, 0), (0, H)))           # 中缝（裳段）＋ 背中缝（上衣段）同一条线

fold = [((-S, F), (-SLIT, F)), ((SLIT, F), (S, F))]      # 折线（中段正中=肩线）
cutline = [((-SLIT, F), (0, _SLIT_END)), ((SLIT, F), (0, _SLIT_END))]  # 斜线开领：颈侧点→下摆中点（V2 止腰线 W1 / V3 到下摆 0）
# ── 腰线与袖底：衣、裳分开想（关键）────────────────────────────────
#   衣（一块布）：底边 ±ARP 以内是「衣身摆线」（接收褶的裳），±(ARP+HOOK_OUT) 以外是
#   「袖底缝」（与镜像缝合）。裳（另一块布）：腰边 1500(3幅)，比 740 宽，差值收褶吃掉。
#   两片布的线各归各，互不抢地盘；腰线(±750)在排料图里同时是「裳/衣分界＝下剪线」。
# 腰线＝裳/衣分界（缝合时收褶）。前腰线在前中 ±SLIT 处断开——那里布已挖掉。
# ★腰线**按 x 分段**，两段互补、处处只留一条 10：
#   · 衣身段 |x| ≤ ARP：**下裳盖上衣** ⇒ 裳顶 +10、上衣底 0
#   · 袖底段 |x| ≥ ARP+HOOK_OUT：前后片对缝（袖底缝）⇒ 上衣底 −10、裳顶 0
_wh = SH if abs(SH - S) >= 1e-9 else S
# 两条都是**整条直线**（不分段）：
#   裳上缘 +10 盖住上衣；上衣下缘 −10（折后同落腰线，也是袖底缝的两片缝份）
#   ⇒ 布面重叠 20、成衣腰线缝份 10
waist_shang = [  # 裳的上缘（毛样）
    [(-_wh, W1 + SEAM_SA), (-SLIT, W1 + SEAM_SA)],
    [(SLIT, W1 + SEAM_SA), (_wh, W1 + SEAM_SA)],
]
waist_body = [   # 上衣的下缘（毛样）
    [(-S, W1 - SEAM_SA), (-SLIT, W1 - SEAM_SA)],
    [(SLIT, W1 - SEAM_SA), (S, W1 - SEAM_SA)],
]
waist = waist_shang + waist_body
sleeve = []; hooks = []                                   # 袖底缝(衣) + 侧缝垂线记号(衣) + 腋下挖弧
def hook_pts(sx, yy, d):
    """腋下挖弧（剪裁图实测）：自幅缝脚 (±FAB_W, yy) 沿腰线向内，向「中段内侧」（肩线方向）
    弯到躯干边缘记号 (±ARP, yy+d*HK_H)。d=+1 前片向折线上弯，d=-1 后片向下弯。
    弧与腰线之间那块小角＝腋下敞口（侧视倒 U），不缝。"""
    xa, xf = sx * ARP, sx * FAB_W
    y0 = yy; yb = yy + d * HK_H
    c1 = (xa, yb + 0.45 * (y0 - yb))
    c2 = (xa + 0.55 * (xf - xa), y0)
    return [((1-t)**3*xa + 3*(1-t)**2*t*c1[0] + 3*(1-t)*t*t*c2[0] + t**3*xf,
             (1-t)**3*yb + 3*(1-t)**2*t*c1[1] + 3*(1-t)*t*t*c2[1] + t**3*y0)
            for t in (i / 16.0 for i in range(17))]
for yy in (W1, W2):
    d = 1 if yy == W1 else -1          # 前片向折线上弯，后片向下弯（都在中段内侧）
    for sx in (-1, 1):
        sleeve.append(((sx * FAB_W, yy), (sx * S, yy)))                   # 袖底缝：幅缝→袖口
        sleeve.append(((sx * ARP, yy), (sx * ARP, yy + d * ARP_H)))       # 侧缝垂线记号（衣）
        hooks.append(hook_pts(sx, yy, d))                                 # 挖弧（折线近似）
band = [((-SLIT, F), (-LFLD, F)), ((SLIT, F), (LFLD, F))]  # 领条压边（可见宽）
band_tab = [(-SLIT, F), (-NTH, F + NH), (NTH, F + NH), (SLIT, F)]  # 领条折转段(梯形)
grain = []
for k in range(N):
    cx = -S + FAB_W * (k + .5)
    grain.append(((cx, W1 + 120), (cx, W2 - 120)))
for k in range(N):
    cx = -S + FAB_W * (k + .5)
    grain.append(((cx, 120), (cx, W1 - 120)))
notches = [(sx * ARP, yy + d * ARP_H)                       # 腋点刀口（垂线末端，中段内侧）
           for yy, d in ((W1, 1), (W2, -1)) for sx in (-1, 1)]

# 净样条带（成衣边）：裳 NS 幅（y 0…W1）、上衣 N 幅（y W1…H）
net_strips = []
for k in range(NS):
    net_strips.append(dict(seg="sh",
                           x0=-SH + FAB_W * k + SEAM_SA, x1=-SH + FAB_W * (k + 1) - SEAM_SA,
                           y0=0.0, y1=W1))
for k in range(N):
    net_strips.append(dict(seg="up",
                           x0=-S + FAB_W * k + (20.0 if k == 0 else SEAM_SA),
                           x1=-S + FAB_W * (k + 1) - (20.0 if k == N - 1 else SEAM_SA),
                           y0=W1, y1=H))

collar = [(S + 300, 0), (S + 300 + COLLAR_L, 0),
          (S + 300 + COLLAR_L, COLLAR_W), (S + 300, COLLAR_W)]

ANN = [
    "通袖 %d ＝ %d 幅 × %.0f ｜ 布片高 %d ＝ 上衣段 %d（水平对折＝上衣，衣长 %d＝袖口）＋ 裳段 %d" % (
        round(S * 2), N, FAB_W, round(H), round(SEG_MID), round(L_BODY), round(SHANG_H)),
    "裳段：一条 %d 幅 × %d 的带子，左右折 —— 两侧（±%d）折、两端在中缝（x=0）缝合" % (
        NS, round(SHANG_H), round(SH / 2)),
    "前中开口 %d：颈侧点 ±%d 斜向汇聚到下摆（V2 止腰线 / V3 贯通到摆）；裳段不开衩（中缝缝合），穿着时整衣套头" % (round(SLIT_W), round(SLIT)),
    "领条压边可见 %d（中间露出后片 %d）；领条另裁 %d × %d，直条绕颈后" % (
        round(LFLD), round(SLIT_W - LFLD * 2), round(COLLAR_L), round(COLLAR_W)),
    "外轮廓各段角色：裳摆=自由边 20 ｜ 裳两侧=折线（不缝） ｜ 腰线(±%d)=裳盖上衣（裳 +10 / 上衣 −10，成衣缝份 10）"
    "｜ ±%d=袖口(自由) 20 ｜ ±%d=前中剪开 ｜ 肩线=折线" % (round(_wh), round(S), round(SLIT)),
    "衣身底边 ±%d 以内＝衣身摆线（接收褶的裳：裳腰 %d 收褶接 %d，比≈2.7:1，推算）；"
    "幅缝 ±%d 到袖口 ±%d＝袖底缝（与镜像缝合，沿外幅整条）；本图不画褶线" % (
        round(ARP), round(SH * 2), round(ARP * 2), round(FAB_W), round(S)),
    "CUT 毛样（含缝份：下摆 20／腰线 10／袖底 10／袖口 20）｜NET 净样 ｜ 单位 mm ｜ 上衣 %d 幅 / 下裳 %d 幅；%s" % (
        N, NS, "下裳更宽，腰线处有台阶（V2）" if NS > N else "裳与上衣同宽，腰线无台阶（V3）"),
]

# ── 写 DXF ─────────────────────────────────────────────────────────
def write_dxf():
    import ezdxf
    from ezdxf.enums import TextEntityAlignment
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    doc.header["$INSUNITS"] = 4
    doc.header["$MEASUREMENT"] = 1
    LAYERS = [("CUT_轮廓", 7), ("NET_净样", 5), ("SEAM_拼缝", 5), ("FOLD_折线", 30),
              ("CUTLINE_剪开", 1), ("BAND_领条", 3), ("NOTCH_刀口", 1), ("GRAIN_布纹", 8),
              ("TEXT_文字", 7), ("DIM_标注", 4)]
    for nm, c in LAYERS:
        doc.layers.add(nm, color=c, linetype="DASHED" if nm == "NET_净样" else "CONTINUOUS")
    doc.styles.add("CN", font="simsun.ttc")
    msp = doc.modelspace()
    OX, OY = 200.0, 200.0                       # 图形原点在 CAD 里的落位
    C = lambda p: (p[0] + OX, p[1] + OY)

    msp.add_lwpolyline([C(p) for p in outline], close=True, dxfattribs={"layer": "CUT_轮廓"})
    msp.add_lwpolyline([C(p) for p in collar], close=True, dxfattribs={"layer": "CUT_轮廓"})

    for a, b in seams + sleeve:
        msp.add_line(C(a), C(b), dxfattribs={"layer": "SEAM_拼缝"})
    for pts in waist + hooks:
        msp.add_lwpolyline([C(q) for q in pts], dxfattribs={"layer": "SEAM_拼缝"})
    # 净样（成衣边）：每幅一条条带 —— 幅缝 10、袖口 20、腰线 10、下摆 20
    for st in net_strips:
        q = [(st["x0"], st["y0"]), (st["x1"], st["y0"]), (st["x1"], st["y1"]), (st["x0"], st["y1"])]
        msp.add_lwpolyline([C(p0) for p0 in q], close=True, dxfattribs={"layer": "NET_净样"})
    for a, b in fold + band:
        msp.add_line(C(a), C(b), dxfattribs={"layer": "FOLD_折线"})
    for a, b in cutline:
        msp.add_line(C(a), C(b), dxfattribs={"layer": "CUTLINE_剪开"})
    msp.add_lwpolyline([C(p) for p in band_tab], dxfattribs={"layer": "BAND_领条"})
    for a, b in grain:
        msp.add_line(C(a), C(b), dxfattribs={"layer": "GRAIN_布纹"})
    for (x, y) in notches:
        for d in ((-12, -12), (-12, 12)):
            msp.add_line(C((x + d[0], y + d[1])), C((x - d[0], y - d[1])),
                         dxfattribs={"layer": "NOTCH_刀口"})

    ty = H + 260
    msp.add_text("古制 · 整衣铺开一片（%s）｜ 一条连续外轮廓：裳段 + 上衣段（水平对折）" % NAME,
                 height=48, dxfattribs={"layer": "TEXT_文字", "style": "CN"}
                 ).set_placement((OX - 100, OY + ty + 190), align=TextEntityAlignment.LEFT)
    for i, t in enumerate(ANN):
        msp.add_text(t, height=32, dxfattribs={"layer": "TEXT_文字", "style": "CN"}
                     ).set_placement((OX - 100, OY + ty + 120 - i * 55),
                                     align=TextEntityAlignment.LEFT)
    msp.add_text("领条 ×1（另裁）", height=32, dxfattribs={"layer": "TEXT_文字", "style": "CN"}
                 ).set_placement((C(collar[0])[0], C(collar[3])[1] + 30),
                                 align=TextEntityAlignment.LEFT)
    # 100mm 标尺
    x0, y0 = OX, OY - 160
    msp.add_line((x0, y0), (x0 + 1000, y0), dxfattribs={"layer": "DIM_标注"})
    for k in range(11):
        hh = 26 if k % 5 == 0 else 14
        msp.add_line((x0 + k * 100, y0), (x0 + k * 100, y0 + hh), dxfattribs={"layer": "DIM_标注"})
    doc.saveas(DST)
    return len(outline), (2 * S + 400 + COLLAR_L, H)


# ── 预览 SVG（交付前必须自己看过：白底、线宽随画幅、无遮挡）──────────
def write_svg(path):
    W = 250 + (S + 300 + COLLAR_L) + S + 120      # 右端要容下领条（x 平移量 250+S）
    Hh = H + 700
    k = max(W, Hh) / 2600.0 * 1.6
    COL = {"CUT_轮廓": ("#111111", 2.6, ""),
           "NET_净样": ("#1a4d8f", 1.3, ' stroke-dasharray="16 10"'),
           "SEAM_拼缝": ("#1a4d8f", 1.4, ' stroke-dasharray="26 10"'),
           "FOLD_折线": ("#b85400", 2.2, ' stroke-dasharray="46 16 10 16"'),
           "CUTLINE_剪开": ("#b3241c", 2.6, ""),
           "BAND_领条": ("#1d6b3a", 1.8, ' stroke-dasharray="18 12"'),
           "NOTCH_刀口": ("#b3241c", 1.6, ""),
           "GRAIN_布纹": ("#8a8a8a", 1.1, "")}
    o = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
         % (int(W * 0.62), int(Hh * 0.62), W, Hh),
         '<rect width="100%" height="100%" fill="#ffffff"/>']
    Y = lambda y: 520 + (H - y)                       # 翻到屏幕坐标
    P2 = lambda p: (250 + (p[0] + S), Y(p[1]))        # x 平移到画布内

    def seg(a, b, layer):
        c, w, extra = COL[layer]
        o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="%.2f" fill="none"%s/>'
                 % (P2(a)[0], P2(a)[1], P2(b)[0], P2(b)[1], c, w * k, extra))

    def poly(pts, layer, dash=None):
        c, w, d0 = COL[layer]
        if dash is None:
            dash = d0                       # 用图层自带的虚线样式（NET_净样＝16 10）
        d = " ".join("%g %g" % P2(p) for p in pts)
        o.append('<polyline points="%s" stroke="%s" stroke-width="%.2f" fill="none"%s%s/>'
                 % (d, c, w * k, dash, ' stroke-linejoin="round"'))

    poly(outline, "CUT_轮廓")
    poly(collar, "CUT_轮廓")
    for a, b in seams + sleeve: seg(a, b, "SEAM_拼缝")
    for pts in waist + hooks: poly(pts, "SEAM_拼缝")
    for st in net_strips:
        poly([(st["x0"], st["y0"]), (st["x1"], st["y0"]), (st["x1"], st["y1"]), (st["x0"], st["y1"])],
             "NET_净样")
    for a, b in fold + band: seg(a, b, "FOLD_折线")
    for a, b in cutline: seg(a, b, "CUTLINE_剪开")
    poly(band_tab, "BAND_领条")
    for a, b in grain: seg(a, b, "GRAIN_布纹")
    for (x, y) in notches:
        px, py = P2((x, y))
        o.append('<path d="M %.1f %.1f L %.1f %.1f M %.1f %.1f L %.1f %.1f" stroke="%s" stroke-width="%.2f"/>'
                 % (px - 8, py - 8, px + 8, py + 8, px - 8, py + 8, px + 8, py - 8,
                    COL["NOTCH_刀口"][0], 1.6 * k))
    o.append('<g font-family="sans-serif" fill="#111111">')
    o.append('<text x="60" y="70" font-size="42" font-weight="600">古制 · 整衣铺开一片（%s）｜ 一条连续外轮廓：裳段 + 上衣段（水平对折）</text>' % NAME)
    for i, t in enumerate(ANN):
        o.append('<text x="60" y="%d" font-size="27" fill="#444444">%s</text>' % (130 + i * 44, t))
    o.append('<text x="%g" y="%g" font-size="28">领条 ×1（另裁）</text>' % (P2(collar[0])[0], P2(collar[3])[1] - 14))
    o.append('</g>')
    o.append('<text x="60" y="%d" font-size="24" fill="#8a8a8a">预览：CUT 黑 / 拼缝·腰线·袖底 蓝虚 / 折线·压边 橙点划 / 剪开 红 / 领条 绿 / 布纹 灰</text>' % (Hh - 30))
    o.append('</svg>')
    open(path, "w", encoding="utf-8").write("\n".join(o))
    return W, Hh


if __name__ == "__main__":
    nv, size = write_dxf()
    svg = DST.replace(".dxf", "_preview.svg")
    W, Hh = write_svg(svg)
    print(json.dumps({"dxf": DST, "png": DST.replace(".dxf", "_preview.png"),
                      "outline_pts": nv, "cad_box_mm": [round(size[0]), round(size[1])],
                      "preview_svg": svg, "resolved": {
                          "S": S, "SH": SH, "W1": W1, "F": F, "W2": W2, "H": H,
                          "L_BODY": L_BODY, "SHANG_H": SHANG_H, "COLLAR_L": COLLAR_L}},
                     ensure_ascii=False))
    try:
        from preview import render
        render(svg, DST.replace(".dxf", "_preview.png"), scale=0.62)
    except Exception as e:
        print("预览 PNG 失败（SVG 已出）：", e)
