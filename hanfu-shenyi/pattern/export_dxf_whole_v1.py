# -*- coding: utf-8 -*-
"""古制 · V1 原始直领交襟衣 · 整衣铺开一片 DXF（方案 B）
────────────────────────────────────────────────────────────────
V1 无裳：整衣＝内侧布×2（不接外侧布）＝通袖 1000（2 幅 × 500），高＝对折线×2，
  肩线在对折线（不剪），前中开领＝斜线：颈侧点（±80）斜向下摆中点贯通（两襟可滑），领条直条另裁绕颈后。
2026-12-20：去掉外侧布；新增 袖宽 SLEEVE_W（肩线→袖底＝折后袖口高）与 衣身宽 BODY_W（袖底以下单侧半宽）。
  几何里没有"交"；数值全部取自 pattern/build.py 的 _DEF / HANFU_PARAMS，不新增尺寸。
用法：python export_dxf_whole_v1.py（或 studio 产物下拉/导出自动调用）
输出：整衣_V1直领交襟.dxf + 预览 svg/png（交付前必须自己看过）
"""
import json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import collar
import bodywide

_DEF = dict(FAB_W=500.0, N_PANEL=2, HALF_L=624.0, SLEEVE_W=313.0, BODY_W=500.0,
            NECK_W=160.0,        # ★领口宽＝前中开口宽（旋钮）
            COLLAR_W=30.0)       # ★领条宽＝立起高（旋钮；古制统一算法 pattern/collar.py）
P = dict(_DEF)
P.update(json.loads(os.environ.get("HANFU_PARAMS", "{}")))

FAB_W = P["FAB_W"]; N = int(P["N_PANEL"])
L = float(P["HALF_L"]); SLEEVE_W = float(P["SLEEVE_W"]); BODY_W = float(P["BODY_W"])
NECK_W = P["NECK_W"]; COLLAR_W = P["COLLAR_W"]
if SLEEVE_W > L:
    raise SystemExit("袖宽 %.0f > 对折后衣长 %.0f" % (SLEEVE_W, L))
if not (0.0 < BODY_W <= FAB_W + 1e-9):
    raise SystemExit("衣身宽 %.1f 越界：必须在 (0, 幅宽 %.0f] 内" % (BODY_W, FAB_W))

S = FAB_W * N / 2.0            # 布片半宽 500（通袖 1000）
HEM_SA, SEAM_SA, CUFF_SA = 20.0, 10.0, 20.0   # 缝份：下摆 20、中缝 10、袖口 20、侧缝 10、袖底缝 10、对折 0
H = L * 2                      # 布片总高
F = L                          # 对折线＝肩线
Y_ARM = L - SLEEVE_W           # 折后袖底
Y_OUT_HI = L + SLEEVE_W        # 袖底的展开镜像上界
BODY_R = bodywide.eff_r(FAB_W, BODY_W, limit=Y_ARM)
R_NET = max(0.0, min(BODY_R + SEAM_SA, (FAB_W - CUFF_SA) - (BODY_W - SEAM_SA))) if BODY_R > 0 else 0.0
FINISHED_S = S * 2 - 2 * SEAM_SA - 2 * CUFF_SA
SLIT = NECK_W / 2.0                 # 前中开口半宽
SLIT_W = SLIT * 2
# 领条（古制统一算法）：开领＝颈侧点→下摆中点的弦；领条＝平行襟缘等宽带
_CG = collar.geom(SLIT, F, COLLAR_W)
COLLAR_L = _CG["length"]; NTH = _CG["top_half"]; NH = _CG["stand"]
LFLD = COLLAR_W                 # 压边可见 = 带宽

NAME = "V1直领交襟"
_ho = os.environ.get("HANFU_OUT")
if _ho and _ho.lower().endswith(".dxf"):
    DST = _ho; OUTDIR = os.path.dirname(_ho)
elif _ho:
    OUTDIR = _ho; DST = os.path.join(OUTDIR, "整衣_%s.dxf" % NAME)
else:
    OUTDIR = os.path.join(ROOT, "out"); DST = os.path.join(OUTDIR, "整衣_%s.dxf" % NAME)
os.makedirs(OUTDIR, exist_ok=True)

# ── 几何（布片坐标：x 右正、y 上正、原点＝布片下边中点）────────────────
# 前中开领＝斜线（与画图 build.py / 裁片一致）：颈侧点 (±SLIT, F) → 下摆中点 (0, 0)。
# 布片轮廓＝毛样（bodywide.inner_cmds 的双侧合形）：袖底以下单侧 BODY_W，以上 500，凹角圆角 BODY_R。
# 高度方向：毛样下摆外放 20（y=-20），上端镜像外放 20（y=H+20）。
outline = bodywide.inner_outline_points(0.0, FAB_W, BODY_W, BODY_R,
                                        Y_ARM - SEAM_SA, Y_OUT_HI + SEAM_SA,
                                        -HEM_SA, H + HEM_SA, n=16)
seams = [((0, F), (0, H))]          # 背中缝（肩线以上，x=0 幅缝）
cutline = [((-SLIT, F), (0, 0)), ((SLIT, F), (0, 0))]   # 斜线开领：颈侧点 → 下摆中点
# 袖底缝（袖底台阶的横边）：折后 y=Y_ARM 那条在展开片的上下镜像两侧
sleeve = []
if BODY_W < FAB_W - 1e-9:          # BODY_W=500 无台阶，不画零长度袖底缝
    for yy in (Y_ARM - SEAM_SA, Y_OUT_HI + SEAM_SA):
        for sx in (-1, 1):
            sleeve.append(((sx * BODY_W, yy), (sx * FAB_W, yy)))
fold = [((-S, F), (-SLIT, F)), ((SLIT, F), (S, F))]
band = [((-SLIT, 0), (-LFLD, 0)), ((SLIT, 0), (LFLD, 0)),
        ((-SLIT, F), (-LFLD, F)), ((SLIT, F), (LFLD, F))]
band_tab = [(-SLIT, F), (-NTH, F + NH), (NTH, F + NH), (SLIT, F)]
grain = []
for k in range(N):
    cx = -S + FAB_W * (k + 0.5)
    grain.append(((cx, 120), (cx, H - 120)))
collar = [(S + 300, 0), (S + 300 + COLLAR_L, 0),
          (S + 300 + COLLAR_L, COLLAR_W), (S + 300, COLLAR_W)]

ANN = [
    "通袖 %d ＝ %d 幅 × %.0f（不接外侧布）｜ 布片高 %d ＝ 对折线×2（衣长 %d ＝ 肩线到下摆）" % (
        round(S * 2), N, FAB_W, round(H), round(L)),
    "上下对折（肩线折出，不另裁前后片）→ 前中开领＝两道斜线（颈侧点→下摆中点，不折），领条压边",
    "前中开口 %d：颈侧点 ±%d 斜向汇聚到下摆中点（两襟独立可滑）；交襟＝系出来的，几何里没有'交'" % (round(SLIT_W), round(SLIT)),
    "领条压边可见 %d（中间露出后片 %d）；领条另裁 %d × %d，直条绕颈后" % (
        round(LFLD), round(SLIT_W - LFLD * 2), round(COLLAR_L), round(COLLAR_W)),
    "袖宽 %d＝肩线→袖底（折后袖口高）｜ 衣身宽 %d＝袖底以下单侧半宽（袖底及以上仍 %d）｜ 毛样圆角 R%.1f" % (
        round(SLEEVE_W), round(BODY_W), round(FAB_W), BODY_R),
    "缝份：中缝 10 ／ 袖口 20 ／ 侧缝 10 ／ 下摆 20 ／ 袖底缝 10 ／ 对折 0 ⇒ 成衣通袖 %d × 衣长 %d" % (
        round(FINISHED_S), round(L)),
    "净样见 NET_净样 层（2 幅 + 领条）；单位 mm；本件无裳（上衣下裳另接）",
]


def _net_ring(sx):
    return bodywide.sample(bodywide.inner_cmds(
        SEAM_SA, FAB_W - CUFF_SA, BODY_W - SEAM_SA, R_NET,
        Y_ARM, Y_OUT_HI, 0.0, H, side=sx), 16)


def write_dxf():
    import ezdxf
    from ezdxf.enums import TextEntityAlignment
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    doc.header["$INSUNITS"] = 4
    doc.header["$MEASUREMENT"] = 1
    for nm, c in (("CUT_轮廓", 7), ("NET_净样", 5), ("SEAM_拼缝", 5), ("FOLD_折线", 30),
                  ("CUTLINE_剪开", 1), ("BAND_领条", 3), ("GRAIN_布纹", 8),
                  ("TEXT_文字", 7), ("DIM_标注", 4)):
        doc.layers.add(nm, color=c, linetype="DASHED" if nm == "NET_净样" else "CONTINUOUS")
    doc.styles.add("CN", font="simsun.ttc")
    msp = doc.modelspace()
    OX, OY = 200.0, 200.0
    C = lambda p: (p[0] + OX, p[1] + OY)
    msp.add_lwpolyline([C(p) for p in outline], close=True, dxfattribs={"layer": "CUT_轮廓"})
    msp.add_lwpolyline([C(p) for p in collar], close=True, dxfattribs={"layer": "CUT_轮廓"})
    # 净样（成衣边）：2 幅各一条 —— 中缝 10、袖口 20、侧缝 10、下摆 20、袖底缝 10（含圆角）
    for sx in (-1, 1):
        msp.add_lwpolyline([C(p) for p in _net_ring(sx)], close=True,
                           dxfattribs={"layer": "NET_净样"})
    # 领条净样（端头各让 10）
    cx0, cy0 = collar[0]
    msp.add_lwpolyline([C((cx0 + 10, cy0)), C((collar[1][0] - 10, cy0)),
                        C((collar[1][0] - 10, cy0 + COLLAR_W)), C((cx0 + 10, cy0 + COLLAR_W))],
                       close=True, dxfattribs={"layer": "NET_净样"})
    for a, b in seams + sleeve:
        msp.add_line(C(a), C(b), dxfattribs={"layer": "SEAM_拼缝"})
    for a, b in fold + band:
        msp.add_line(C(a), C(b), dxfattribs={"layer": "FOLD_折线"})
    for a, b in cutline:
        msp.add_line(C(a), C(b), dxfattribs={"layer": "CUTLINE_剪开"})
    msp.add_lwpolyline([C(p) for p in band_tab], dxfattribs={"layer": "BAND_领条"})
    for a, b in grain:
        msp.add_line(C(a), C(b), dxfattribs={"layer": "GRAIN_布纹"})
    ty = H + 240
    msp.add_text("古制 · V1 原始直领交襟衣 · 整衣铺开一片（一条连续外轮廓）",
                 height=48, dxfattribs={"layer": "TEXT_文字", "style": "CN"}
                 ).set_placement((OX - 100, OY + ty + 190), align=TextEntityAlignment.LEFT)
    for i, t in enumerate(ANN):
        msp.add_text(t, height=32, dxfattribs={"layer": "TEXT_文字", "style": "CN"}
                     ).set_placement((OX - 100, OY + ty + 120 - i * 55),
                                     align=TextEntityAlignment.LEFT)
    msp.add_text("领条 ×1（另裁）", height=32, dxfattribs={"layer": "TEXT_文字", "style": "CN"}
                 ).set_placement((C(collar[0])[0], C(collar[3])[1] + 30),
                                 align=TextEntityAlignment.LEFT)
    x0, y0 = OX, OY - 160
    msp.add_line((x0, y0), (x0 + 1000, y0), dxfattribs={"layer": "DIM_标注"})
    for k in range(11):
        hh = 26 if k % 5 == 0 else 14
        msp.add_line((x0 + k * 100, y0), (x0 + k * 100, y0 + hh), dxfattribs={"layer": "DIM_标注"})
    doc.saveas(DST)
    return len(outline)


def write_svg(path):
    W = 250 + (S + 300 + COLLAR_L) + S + 120
    Hh = H + 700
    k = max(W, Hh) / 2600.0 * 1.6
    COL = {"CUT_轮廓": ("#111111", 2.6, ""),
           "SEAM_拼缝": ("#1a4d8f", 1.4, ' stroke-dasharray="26 10"'),
           "FOLD_折线": ("#b85400", 2.2, ' stroke-dasharray="46 16 10 16"'),
           "CUTLINE_剪开": ("#b3241c", 2.6, ""),
           "BAND_领条": ("#1d6b3a", 1.8, ' stroke-dasharray="18 12"'),
           "GRAIN_布纹": ("#8a8a8a", 1.1, "")}
    Y = lambda y: 520 + (H - y)
    P2 = lambda p: (250 + (p[0] + S), Y(p[1]))
    o = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
         % (int(W * 0.62), int(Hh * 0.62), W, Hh),
         '<rect width="100%" height="100%" fill="#ffffff"/>']

    def seg(a, b, layer):
        c, w, extra = COL[layer]
        o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="%.2f" fill="none"%s/>'
                 % (P2(a)[0], P2(a)[1], P2(b)[0], P2(b)[1], c, w * k, extra))

    def poly(pts, layer):
        c, w, _ = COL[layer]
        d = " ".join("%g %g" % P2(p) for p in pts)
        o.append('<polyline points="%s" stroke="%s" stroke-width="%.2f" fill="none" stroke-linejoin="round"/>'
                 % (d, c, 2.6 * k))

    poly(outline, "CUT_轮廓")
    poly(collar, "CUT_轮廓")
    for a, b in seams + sleeve: seg(a, b, "SEAM_拼缝")
    for a, b in fold + band: seg(a, b, "FOLD_折线")
    for a, b in cutline: seg(a, b, "CUTLINE_剪开")
    poly(band_tab, "BAND_领条")
    for a, b in grain: seg(a, b, "GRAIN_布纹")
    o.append('<g font-family="sans-serif" fill="#111111">')
    o.append('<text x="60" y="70" font-size="42" font-weight="600">古制 · V1 原始直领交襟衣 · 整衣铺开一片</text>')
    for i, t in enumerate(ANN):
        o.append('<text x="60" y="%d" font-size="27" fill="#444444">%s</text>' % (130 + i * 44, t))
    o.append('<text x="%g" y="%g" font-size="28">领条 ×1（另裁）</text>' % (P2(collar[0])[0], P2(collar[3])[1] - 14))
    o.append('</g>')
    o.append('<text x="60" y="%d" font-size="24" fill="#8a8a8a">预览：CUT 黑 / 拼缝·袖底 蓝虚 / 折线·压边 橙点划 / 剪开 红 / 领条 绿 / 布纹 灰</text>' % (Hh - 30))
    o.append('</svg>')
    open(path, "w", encoding="utf-8").write("\n".join(o))
    return W, Hh


if __name__ == "__main__":
    nv = write_dxf()
    svg = DST.replace(".dxf", "_preview.svg")
    write_svg(svg)
    print(json.dumps({"dxf": DST, "png": DST.replace(".dxf", "_preview.png"),
                      "outline_pts": nv, "resolved": {"S": S, "H": H, "F": F,
                                                      "HALF_L": L, "SLEEVE_W": SLEEVE_W, "Y_ARM": Y_ARM,
                                                      "BODY_W": BODY_W, "COLLAR_L": COLLAR_L}},
                     ensure_ascii=False))
    try:
        from preview import render
        render(svg, DST.replace(".dxf", "_preview.png"), scale=0.62)
    except Exception as e:
        print("预览 PNG 失败（SVG 已出）：", e)
