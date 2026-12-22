# -*- coding: utf-8 -*-
"""古制 · V4 矩领（EC 交叉版）· 整衣铺开一片 DXF（方案 B）
────────────────────────────────────────────────────────────────
2026-12-20：V4 基底改为 V1B 四块布双长（内侧块×2 经向 2×L_BODY ＋ 外侧块×2 经向 2×JS；通袖 2000）；
  L_BODY=770、JS=195、BODY_W=500 ⇒ Y_FOLD=770、Y_ARM=575 与旧 V4 相同；
  EC 矩领（P/P′/D/D′/E/C/O′ 与领条）几何不变；前中 x=0 从 DD′ 到摆开口不缝合。
  轮廓＝bodywide.inner_outline_points（内侧）＋ 两块外侧矩形（同 V4C 的 V1B 轮廓口径）。
用法：python export_dxf_whole_v4.py（或 studio 附加产物自动调用）
输出：整衣_V4矩领.dxf + 预览 svg/png
"""
import json, os, sys, math

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import collar
import bodywide

_DEF = dict(FAB_W=500.0, N_PANEL=4, L_BODY=770.0, JS=195.0, BODY_W=500.0,
            NECK_W=160.0, COLLAR_W=30.0, PD=70.0, LL_W=30.0)
P = dict(_DEF)
P.update(json.loads(os.environ.get("HANFU_PARAMS", "{}")))

FAB_W = P["FAB_W"]; N = int(P["N_PANEL"])
L = float(P["L_BODY"]); JS = float(P["JS"]); BODY_W = float(P["BODY_W"])
NECK_W = P["NECK_W"]; COLLAR_W = P["COLLAR_W"]; PD = P["PD"]; LL_W = P["LL_W"]
if JS > L:
    raise SystemExit("接袖长 %.0f > 衣身长 %.0f" % (JS, L))
if not (0.0 < BODY_W <= FAB_W + 1e-9):
    raise SystemExit("衣身宽 %.1f 越界" % BODY_W)

S = FAB_W * N / 2.0            # 半通袖 1000
HEM_SA, SEAM_SA, CUFF_SA = 20.0, 10.0, 20.0
H = L * 2                      # 内侧块总高 1540
F = L                          # 对折线＝肩线
Y_ARM = L - JS                 # 折后袖底 575
Y_OUT_LO = Y_ARM
Y_OUT_HI = L + JS              # 965
OUT_H = 2 * JS                 # 外侧块经向 390
X_SPLIT = FAB_W
BODY_R = bodywide.eff_r(FAB_W, BODY_W, limit=Y_ARM)
FINISHED_S = 2 * S - 6 * SEAM_SA - 2 * CUFF_SA
SLIT = NECK_W / 2.0
_CHORD = math.hypot(SLIT, F)
_T = PD / _CHORD
DX = SLIT * (1.0 - _T)
DY = F * (1.0 - _T)
if DY < Y_ARM:
    raise SystemExit("PD=%.1f 过大" % PD)


NAME = "V4矩领"
_ho = os.environ.get("HANFU_OUT")
if _ho and _ho.lower().endswith(".dxf"):
    DST = _ho; OUTDIR = os.path.dirname(_ho)
elif _ho:
    OUTDIR = _ho; DST = os.path.join(OUTDIR, "整衣_%s.dxf" % NAME)
else:
    OUTDIR = os.path.join(ROOT, "out"); DST = os.path.join(OUTDIR, "整衣_%s.dxf" % NAME)
os.makedirs(OUTDIR, exist_ok=True)

# ── 整衣铺开轮廓：V1B 四块布双长（同 export_dxf_whole_v4c 的 V1B 口径）──
_Y_LO = L - JS - SEAM_SA          # 外侧段下缘（毛样）
_Y_HI = L + JS + SEAM_SA          # 外侧段上缘（毛样）
_H_TOP = 2 * L + HEM_SA
_H_BOT = -HEM_SA
if BODY_R > 0:
    _inner_pts = bodywide.inner_outline_points(
        0.0, FAB_W, BODY_W, BODY_R, L - JS - SEAM_SA, L + JS + SEAM_SA, _H_BOT, _H_TOP, n=16)
    outlines = [_inner_pts,
                [(FAB_W, _Y_LO), (S, _Y_LO), (S, _Y_HI), (FAB_W, _Y_HI)],
                [(-S, _Y_LO), (-FAB_W, _Y_LO), (-FAB_W, _Y_HI), (-S, _Y_HI)]]
else:
    outlines = [[(-S, _Y_LO), (-FAB_W, _Y_LO), (-FAB_W, _H_BOT), (FAB_W, _H_BOT),
                 (FAB_W, _Y_LO), (S, _Y_LO), (S, _Y_HI), (FAB_W, _Y_HI),
                 (FAB_W, _H_TOP), (-FAB_W, _H_TOP), (-FAB_W, _Y_HI), (-S, _Y_HI)]]
seams = [((0.0, 0.0), (0.0, 2 * L))]                      # 中缝（通高）
for sx in (-1, 1):                                        # 内外缝：只在外侧段
    seams.append(((sx * FAB_W, L - JS), (sx * FAB_W, L + JS)))
for sx in (-1, 1):                                        # 袖底缝：外侧段上下两条边
    for yy in (L - JS, L + JS):
        seams.append(((sx * FAB_W, yy), (sx * S, yy)))
fold = [((-S, L), (-SLIT, L)), ((SLIT, L), (S, L))]        # 折线＝肩线
cutline = [((SLIT, L), (DX, DY)), ((-SLIT, L), (-DX, DY)),
           ((-DX, DY), (DX, DY)), ((0.0, DY), (0.0, 0.0))]
grain = []
for k in range(4):
    cx = -S + FAB_W * (k + 0.5)
    if abs(cx) > FAB_W:
        y0, y1 = _Y_LO + 120, _Y_HI - 120
    else:
        cx = (1.0 if cx > 0 else -1.0) * min(FAB_W * 0.5, BODY_W * 0.5)
        y0, y1 = 120, 2 * L - 120
    grain.append(((cx, y0), (cx, y1)))
# 领条裁片（直条）：长度＝collar.geom 的 length；与 build_v4 的 CUT 同数
_CG = collar.geom(SLIT, L, COLLAR_W)
COLLAR_L = _CG["length"]
collar = [(S + 320, 0), (S + 320 + COLLAR_L, 0),
          (S + 320 + COLLAR_L, COLLAR_W), (S + 320, COLLAR_W)]

ANN = [
    "V4 矩领（EC 交叉版）· 基底＝V1B（四块布双长，无裳）：通袖 %d ＝ %d 幅 × %.0f ｜ 衣身长 %d ｜ 接袖长 %d（袖底 y=%.0f）｜ 衣身宽 %d"
    % (round(S * 2), N, FAB_W, round(L), round(JS), Y_ARM, round(BODY_W)),
    "四块共用折线肩线 y=%d；内侧块×2 经向 %d＝2×衣身长；外侧块×2 经向 %d＝2×接袖长；无裳、无腰线"
    % (round(L), round(2 * L), round(OUT_H)),
    "上下对折（肩线折出，不另裁前后片）。缝份：幅缝 10／袖口 20／下摆 20／袖底缝 10／对折 0 ⇒ 成衣通袖 %d × 衣长 %d"
    % (round(FINISHED_S), round(L)),
    "EC 矩领：新领口 PP′D′D（P=±%.0f,%.0f；D=±%.1f,%.1f；PD=%.0f；DD′ 封口）"
    % (SLIT, F, DX, DY, PD),
    "领口宽 %d ／ 领宽 LL_W %d ／ COLLAR_W %d ／ 领条长 %.1f；E=(0,%.1f)、C=(±%d,%.1f)、EC 45° 交叉（右带压左带）"
    % (round(NECK_W), round(LL_W), round(COLLAR_W), COLLAR_L, DY + LL_W, LL_W, DY),
    "前中开口 x=0：从 DD′(y=%.1f) 到新下摆 y=0 不缝合；D1/D2 在 x=±%d 下摆垂足" % (DY, LL_W),
    "接袖长＝肩线→袖底（折后袖口高）；衣身宽＝袖底以下单侧半宽（毛样）；圆角毛样 R%.1f" % BODY_R,
    "净样见 NET_净样 层（内侧 2 幅＋外侧 2 幅＋领条）；单位 mm；本作无裳",
]


def _net_ring(sx):
    return bodywide.sample(bodywide.inner_cmds(
        SEAM_SA, FAB_W - SEAM_SA, BODY_W - SEAM_SA,
        (BODY_R + SEAM_SA) if BODY_R > 0 else 0.0,
        L - JS, L + JS, 0.0, H, side=sx), 16)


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
    for _poly in outlines:
        msp.add_lwpolyline([C(p) for p in _poly], close=True, dxfattribs={"layer": "CUT_轮廓"})
    msp.add_lwpolyline([C(p) for p in collar], close=True, dxfattribs={"layer": "CUT_轮廓"})
    for sx in (-1, 1):
        msp.add_lwpolyline([C(p) for p in _net_ring(sx)], close=True,
                           dxfattribs={"layer": "NET_净样"})
    for _x0, _x1 in ((-S + 20.0, -FAB_W - SEAM_SA), (FAB_W + SEAM_SA, S - 20.0)):
        _quad = [(_x0, L - JS), (_x1, L - JS), (_x1, L + JS), (_x0, L + JS)]
        msp.add_lwpolyline([C(p) for p in _quad], close=True,
                           dxfattribs={"layer": "NET_净样"})
    cx0, cy0 = collar[0]
    msp.add_lwpolyline([C((cx0 + 10, cy0)), C((collar[1][0] - 10, cy0)),
                        C((collar[1][0] - 10, cy0 + COLLAR_W)), C((cx0 + 10, cy0 + COLLAR_W))],
                       close=True, dxfattribs={"layer": "NET_净样"})
    for a, b in seams:
        msp.add_line(C(a), C(b), dxfattribs={"layer": "SEAM_拼缝"})
    for a, b in fold:
        msp.add_line(C(a), C(b), dxfattribs={"layer": "FOLD_折线"})
    for a, b in cutline:
        msp.add_line(C(a), C(b), dxfattribs={"layer": "CUTLINE_剪开"})
    for a, b in grain:
        msp.add_line(C(a), C(b), dxfattribs={"layer": "GRAIN_布纹"})
    ty = H + 240
    msp.add_text("古制 · V4 矩领（EC 交叉版）· 基底＝V1B 四块布双长 · 整衣铺开一片",
                 height=48, dxfattribs={"layer": "TEXT_文字", "style": "CN"}
                 ).set_placement((OX - 100, OY + ty + 190), align=TextEntityAlignment.LEFT)
    for i, t in enumerate(ANN):
        msp.add_text(t, height=30, dxfattribs={"layer": "TEXT_文字", "style": "CN"}
                     ).set_placement((OX - 100, OY + ty + 120 - i * 50),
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
    return sum(len(p) for p in outlines)


def write_svg(path):
    W = 250 + (S + 300 + COLLAR_L) + S + 120
    Hh = H + 750
    k = max(W, Hh) / 2600.0 * 1.6
    COL = {"CUT_轮廓": ("#111111", 2.6, ""),
           "SEAM_拼缝": ("#1a4d8f", 1.4, ' stroke-dasharray="26 10"'),
           "FOLD_折线": ("#b85400", 2.2, ' stroke-dasharray="46 16 10 16"'),
           "CUTLINE_剪开": ("#b3241c", 2.6, ""),
           "GRAIN_布纹": ("#8a8a8a", 1.1, "")}
    Y = lambda y: 560 + (H - y)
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

    for _poly in outlines:
        poly(_poly, "CUT_轮廓")
    poly(collar, "CUT_轮廓")
    for a, b in seams: seg(a, b, "SEAM_拼缝")
    for a, b in fold: seg(a, b, "FOLD_折线")
    for a, b in cutline: seg(a, b, "CUTLINE_剪开")
    for a, b in grain: seg(a, b, "GRAIN_布纹")
    o.append('<g font-family="sans-serif" fill="#111111">')
    o.append('<text x="60" y="70" font-size="42" font-weight="600">古制 · V4 矩领（EC 交叉版）· 基底＝V1B 四块布双长 · 整衣铺开一片</text>')
    for i, t in enumerate(ANN):
        o.append('<text x="60" y="%d" font-size="26" fill="#444444">%s</text>' % (130 + i * 44, t))
    o.append('<text x="%g" y="%g" font-size="28">领条 ×1（另裁）</text>' % (P2(collar[0])[0], P2(collar[3])[1] - 14))
    o.append('</g>')
    o.append('</svg>')
    open(path, "w", encoding="utf-8").write("\n".join(o))
    return W, Hh


if __name__ == "__main__":
    nv = write_dxf()
    svg = DST.replace(".dxf", "_preview.svg")
    write_svg(svg)
    print(json.dumps({"dxf": DST, "png": DST.replace(".dxf", "_preview.png"),
                      "outline_pts": nv, "resolved": {"S": S, "H": H, "F": F,
                                                      "L_BODY": L, "JS": JS, "Y_ARM": Y_ARM,
                                                      "BODY_W": BODY_W, "COLLAR_L": COLLAR_L,
                                                      "DX": round(DX, 2), "DY": round(DY, 2)}},
                     ensure_ascii=False))
    try:
        from preview import render
        render(svg, DST.replace(".dxf", "_preview.png"), scale=0.62)
    except Exception as e:
        print("预览 PNG 失败（SVG 已出）：", e)
