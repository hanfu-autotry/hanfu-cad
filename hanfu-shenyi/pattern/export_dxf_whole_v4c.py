# -*- coding: utf-8 -*-
"""古制 · 深衣 V4C · 整衣铺开一片 DXF（方案 B：一条连续闭合外轮廓 + 标注）
────────────────────────────────────────────────────────────────
V4C ＝ V1B 的四块布双长底子 ＋ V4B 的 arc_po 上领 ＋ 接襕另裁。

  · 外轮廓 = 一条连续闭合线，**有台阶**：内侧 2 幅（|x| ≤ 500）通高 2×衣身长；
    外侧 2 幅（500 < |x| ≤ 1000）只有 2×接袖长，骑在同一条折线（肩线）上。
    ⇒ 台阶在 x = ±500、y = 衣身长 ± 接袖长 四处。
  · 前中开领＝弦：颈侧点（±领口宽/2，肩线）→ 下摆中点 (0,0)；两襟独立可滑。
  · 续衽＝三角形 O–H–P ×2（左右镜像），整衣图上用虚线示位，裁片另出（build_pieces_v4c）。
  · 领条＝直条另裁，长＝2×|HP|+开领宽；接襕＝条带另裁（外襟＋后片＋内襟）。
  · 不新增尺寸：几何全部读 build_v4c.py 写进 pieces.json 的 resolved。
用法（studio 产物下拉/导出自动调用；也可手跑）：
  HANFU_PARAMS='{"L_BODY":825,"JS":313}' python build_v4c.py
  HANFU_OUT=<目录> python export_dxf_whole_v4c.py
输出：<目录>/整衣_V4C.dxf + _preview.svg/.png（交付前必须自己看过）
"""
import glob, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)        # 随包运行时不会自动加脚本目录（preview 等）
import bodywide

NAME = "V4C"


def _load_resolved():
    """读同目录下 build_v4c.py 写出的 pieces.json（extras 前置已跑过 build）。"""
    ho = os.environ.get("HANFU_OUT") or ""
    d = ho if ho and os.path.isdir(ho) else os.path.dirname(ho) if ho else os.path.join(ROOT, "out")
    hits = sorted(glob.glob(os.path.join(d, "*.pieces.json")))
    if not hits:
        raise SystemExit("找不到 pieces.json：先跑 build_v4c.py（HANFU_OUT 指同一目录）")
    d0 = json.load(open(hits[0], encoding="utf-8"))
    return d0["resolved"], d0.get("params") or {}, d


R, Q, OUTDIR = _load_resolved()
FAB_W = float(R["FAB_W"])
S = float(R["HALF_S"])          # 半通袖 1000
L = float(R["L_BODY"])
JS = float(R["JS"])
SLIT = float(R["SLIT_HALF"])
COLLAR_W = float(R["COLLAR_W"])
LEAD_LEN = float(R["LEAD_LEN"])
SHANG_L = float(R["SHANG_L"])
SHANG_H = float(R["SHANG_H"])
SEG_F = float(R["SEG_F"])
SEG_B = float(R["SEG_B"])
SA = R.get("SA") or {}
SEAM_SA = float(SA.get("seam", 10.0))
HEM_SA = float(SA.get("hem", 20.0))
BODY_W = float(R.get("BODY_W", FAB_W))      # 袖底以下单侧半宽（毛样；默认 500）
BODY_R = float(R.get("BODY_R", 0.0))        # 毛样内凹圆角半径（0＝未收窄）

DST = (os.environ["HANFU_OUT"] if (os.environ.get("HANFU_OUT") or "").lower().endswith(".dxf")
       else os.path.join(OUTDIR, "整衣_%s.dxf" % NAME))
os.makedirs(os.path.dirname(DST) or ".", exist_ok=True)

# ── 几何（衣片坐标：x 右正、y 上正、原点＝下摆中点）─────────────────────
_Y_LO = L - JS - SEAM_SA          # 外侧段下缘（毛样）
_Y_HI = L + JS + SEAM_SA          # 外侧段上缘
_H_TOP = 2 * L + HEM_SA
_H_BOT = -HEM_SA
if BODY_R > 0:
    # 袖底以下收窄：内侧布仍一片连续闭合（左右镜像，袖底上下对称台阶＋内凹圆角）；
    # 台阶边界与外侧袖布的袖底缝对齐（毛样同在 L−JS−10／L+JS+10，净样同在 L−JS／L+JS）。
    # 外侧两块袖布仍各为独立矩形毛样。
    _inner_pts = bodywide.inner_outline_points(
        0.0, FAB_W, BODY_W, BODY_R, L - JS - SEAM_SA, L + JS + SEAM_SA, _H_BOT, _H_TOP, n=16)
    outlines = [_inner_pts,
                [(FAB_W, _Y_LO), (S, _Y_LO), (S, _Y_HI), (FAB_W, _Y_HI)],
                [(-S, _Y_LO), (-FAB_W, _Y_LO), (-FAB_W, _Y_HI), (-S, _Y_HI)]]
else:
    outlines = [[(-S, _Y_LO), (-FAB_W, _Y_LO), (-FAB_W, _H_BOT), (FAB_W, _H_BOT),
                 (FAB_W, _Y_LO), (S, _Y_LO), (S, _Y_HI), (FAB_W, _Y_HI),
                 (FAB_W, _H_TOP), (-FAB_W, _H_TOP), (-FAB_W, _Y_HI), (-S, _Y_HI)]]

seams = [((0.0, 0.0), (0.0, 2 * L))]                      # 中缝（折后＝背中缝与前中缝）
for sx in (-1, 1):                                        # 内外缝：只在外侧段
    seams.append(((sx * FAB_W, L - JS), (sx * FAB_W, L + JS)))
sleeve = []                                               # 袖底缝：外侧段上下两条边
for sx in (-1, 1):
    for yy in (L - JS, L + JS):
        sleeve.append(((sx * FAB_W, yy), (sx * S, yy)))
fold = [((-S, L), (-SLIT, L)), ((SLIT, L), (S, L))]        # 折线＝肩线
cutline = [((-SLIT, L), (0.0, 0.0)), ((SLIT, L), (0.0, 0.0))]   # 襟缘：颈侧点 → 下摆中点

hpt = (float(R["H_PT"][0]), float(R["H_PT"][1]))
ppt = (float(R["P_PT"][0]), float(R["P_PT"][1]))
xuren = [[(0.0, 0.0), hpt, ppt], [(0.0, 0.0), (-hpt[0], hpt[1]), (-ppt[0], ppt[1])]]

grain = []
for k in range(4):
    cx = -S + FAB_W * (k + 0.5)
    if abs(cx) > FAB_W:
        y0, y1 = _Y_LO + 120, _Y_HI - 120
    else:
        cx = (1.0 if cx > 0 else -1.0) * min(FAB_W * 0.5, BODY_W * 0.5)
        y0, y1 = 120, 2 * L - 120
    grain.append(((cx, y0), (cx, y1)))

collar = [(S + 320, 0), (S + 320 + LEAD_LEN, 0),
          (S + 320 + LEAD_LEN, COLLAR_W), (S + 320, COLLAR_W)]
shang = [(0.0, -SHANG_H - 320), (SHANG_L, -SHANG_H - 320),
         (SHANG_L, -SHANG_H - 320 + SHANG_H), (0.0, -SHANG_H - 320 + SHANG_H)]
shang_marks = [(SEG_F, shang[0][1]), (SEG_F + SEG_B, shang[0][1])]

ANN = [
    ("衣身宽（袖底以下单侧）＝%d：袖底 y=%d 及以上仍单侧 %d；凹角圆角毛样 R=%.0f、净样同心 R=%.0f（袖底平面对称，展开内侧布上下各一处）"
     % (round(BODY_W), round(L - JS), round(FAB_W), BODY_R, BODY_R + SEAM_SA)) if BODY_R > 0 else
    ("衣身宽（袖底以下单侧）＝%d：未收窄（袖底 y=%d 全高单侧 %d）；凹角无台阶、无圆角"
     % (round(BODY_W), round(L - JS), round(FAB_W))),
    "四块布双长：内侧 2 幅（|x|≤%d）通高 %d ＝ 2×衣身长 %d；外侧 2 幅（|x|>%d）只有 %d ＝ 2×接袖长 %d"
    % (round(FAB_W), round(2 * L), round(L), round(FAB_W), round(2 * JS), round(JS)),
    "四块共用一条折线（肩线 y＝衣身长 %d）；外侧块居中骑在折线上，台阶在 x＝±%d、y＝衣身长±接袖长"
    % (round(L), round(FAB_W)),
    "上下对折 → 衣长 %d（中缝长）／袖口高 %d（接袖长）；袖在肩上，不在下摆" % (round(L), round(JS)),
    "前中开领＝弦：颈侧点 ±%d → 下摆中点 (0,0)；领条另裁 %d × %d（2×|HP|+开领宽）"
    % (round(SLIT), round(LEAD_LEN), round(COLLAR_W)),
    "续衽＝三角形 O–H–P ×2（H 在下摆 x＝%d），裁片另出；O–H 下摆 20、H–P 与 P–O 各 10" % round(hpt[0]),
    "接襕另裁（随衣身宽联动）：长 %d ＝ 外襟 %d ＋ 后片 %d ＋ 内襟 %d，高 %d（量在幅宽 %d 上）"
    % (round(SHANG_L), round(SEG_F), round(SEG_B), round(SEG_F), round(SHANG_H), round(FAB_W)),
    "缝份：幅宽向内让（袖底及以上 4 幅锁死 500；袖底以下 侧缝 10）｜ 幅缝 10、袖口 20、下摆 20、袖底缝 10；净样见 NET_净样 层",
]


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
    OX, OY = 300.0, 500.0
    C = lambda p: (p[0] + OX, p[1] + OY)

    for _poly in outlines:
        msp.add_lwpolyline([C(p) for p in _poly], close=True, dxfattribs={"layer": "CUT_轮廓"})
    msp.add_lwpolyline([C(p) for p in collar], close=True, dxfattribs={"layer": "CUT_轮廓"})
    msp.add_lwpolyline([C(p) for p in shang], close=True, dxfattribs={"layer": "CUT_轮廓"})

    # 净样（成衣边）：幅缝各 10、袖口 20、下摆 20、袖底缝 10
    # 内侧两幅：随衣身宽收窄的净样外缘（袖底以下单侧 BODY_W−10；凹角同心圆角 R+10）
    for _sx in (-1, 1):
        _npts = bodywide.sample(bodywide.inner_cmds(
            SEAM_SA, FAB_W - SEAM_SA, BODY_W - SEAM_SA,
            BODY_R + SEAM_SA if BODY_R > 0 else 0.0,
            L - JS, L + JS, 0.0, 2 * L, side=_sx), 12)
        msp.add_lwpolyline([C(p) for p in _npts], close=True,
                           dxfattribs={"layer": "NET_净样"})
    # 外侧两幅：袖口那头让 20
    for _x0, _x1 in ((-S + 20.0, -FAB_W - SEAM_SA), (FAB_W + SEAM_SA, S - 20.0)):
        quad = [(_x0, L - JS), (_x1, L - JS), (_x1, L + JS), (_x0, L + JS)]
        msp.add_lwpolyline([C(p) for p in quad], close=True,
                           dxfattribs={"layer": "NET_净样"})
    msp.add_lwpolyline([C((collar[0][0] + 10, 0)), C((collar[1][0] - 10, 0)),
                        C((collar[1][0] - 10, COLLAR_W)), C((collar[0][0] + 10, COLLAR_W))],
                       close=True, dxfattribs={"layer": "NET_净样"})
    msp.add_lwpolyline([C((SEAM_SA, shang[0][1] + HEM_SA)),
                        C((SHANG_L - SEAM_SA, shang[0][1] + HEM_SA)),
                        C((SHANG_L - SEAM_SA, shang[0][1] + SHANG_H - SEAM_SA)),
                        C((SEAM_SA, shang[0][1] + SHANG_H - SEAM_SA))],
                       close=True, dxfattribs={"layer": "NET_净样"})

    for a, b in seams + sleeve:
        msp.add_line(C(a), C(b), dxfattribs={"layer": "SEAM_拼缝"})
    for a, b in fold:
        msp.add_line(C(a), C(b), dxfattribs={"layer": "FOLD_折线"})
    for a, b in cutline:
        msp.add_line(C(a), C(b), dxfattribs={"layer": "CUTLINE_剪开"})
    for tri in xuren:
        msp.add_lwpolyline([C(p) for p in tri], close=True, dxfattribs={"layer": "BAND_领条"})
    for a, b in grain:
        msp.add_line(C(a), C(b), dxfattribs={"layer": "GRAIN_布纹"})
    for px, _ in shang_marks:
        msp.add_line(C((px, shang[0][1])), C((px, shang[0][1] + SHANG_H)),
                     dxfattribs={"layer": "SEAM_拼缝"})

    ty = 2 * L + 420
    msp.add_text("古制 · 深衣 V4C（四块布双长 ＋ arc_po 上领 ＋ 接襕另裁）· 整衣铺开一片",
                 height=52, dxfattribs={"layer": "TEXT_文字", "style": "CN"}
                 ).set_placement((OX - 220, OY + ty + 210), align=TextEntityAlignment.LEFT)
    for i, t in enumerate(ANN):
        msp.add_text(t, height=30, dxfattribs={"layer": "TEXT_文字", "style": "CN"}
                     ).set_placement((OX - 220, OY + ty + 130 - i * 52),
                                     align=TextEntityAlignment.LEFT)
    for p, lab in (((collar[0][0], COLLAR_W), "领条 ×1（另裁 %.0f × %.0f）" % (LEAD_LEN, COLLAR_W)),
                   ((SHANG_L / 2.0, shang[3][1]), "接襕 ×1（另裁 %.0f × %.0f）" % (SHANG_L, SHANG_H))):
        msp.add_text(lab, height=30, dxfattribs={"layer": "TEXT_文字", "style": "CN"}
                     ).set_placement((C(p)[0] + 20, C(p)[1] + 40),
                                     align=TextEntityAlignment.LEFT)
    msp.add_text("续衽 ×2（另裁，虚线示位）", height=28,
                 dxfattribs={"layer": "TEXT_文字", "style": "CN"}
                 ).set_placement((C((0.0, 0.0))[0] - 120, C((0.0, 0.0))[1] - 90),
                                 align=TextEntityAlignment.LEFT)

    x0, y0 = OX - 200, OY - 700
    msp.add_line((x0, y0), (x0 + 1000, y0), dxfattribs={"layer": "DIM_标注"})
    for k in range(11):
        hh = 26 if k % 5 == 0 else 14
        msp.add_line((x0 + k * 100, y0), (x0 + k * 100, y0 + hh),
                     dxfattribs={"layer": "DIM_标注"})
    doc.saveas(DST)
    return sum(len(p) for p in outlines)


def write_svg(path):
    OX, OY = S + 320.0, 460.0          # 左右各留 300+，否则 ±S 会被画到画布外
    W = max(OX + S + 320.0 + LEAD_LEN, OX + abs(hpt[0]) + 200.0,
            -S + OX + SHANG_L) + 320.0
    Hh = OY + 2 * L + SHANG_H + 520.0
    P2 = lambda p: (OX + p[0], OY + (2 * L - p[1]))
    COL = {"CUT_轮廓": ("#111111", 3.0, ""),
           "NET_净样": ("#1a4d8f", 1.4, ' stroke-dasharray="26 10"'),
           "SEAM_拼缝": ("#1a4d8f", 2.0, ' stroke-dasharray="26 10"'),
           "FOLD_折线": ("#b85400", 2.6, ' stroke-dasharray="46 16 10 16"'),
           "CUTLINE_剪开": ("#b3241c", 3.2, ""),
           "BAND_领条": ("#1d6b3a", 2.0, ' stroke-dasharray="18 12"'),
           "GRAIN_布纹": ("#8a8a8a", 1.2, "")}
    o = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">'
         % (int(W * 0.62), int(Hh * 0.62), W, Hh),
         '<rect width="100%" height="100%" fill="#ffffff"/>']

    def poly(pts, layer, close=True):
        c, w, extra = COL[layer]
        d = " ".join("%.1f %.1f" % P2(p) for p in pts)
        tag = "polygon" if close else "polyline"
        o.append('<%s points="%s" stroke="%s" stroke-width="%.1f" fill="none" '
                 'stroke-linejoin="round"%s/>' % (tag, d, c, w, extra))

    def seg(a, b, layer):
        c, w, extra = COL[layer]
        o.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" '
                 'stroke-width="%.1f" fill="none"%s/>' % (
                     P2(a)[0], P2(a)[1], P2(b)[0], P2(b)[1], c, w, extra))

    for _poly in outlines:
        poly(_poly, "CUT_轮廓")
    poly(collar, "CUT_轮廓")
    poly(shang, "CUT_轮廓")
    for a, b in seams + sleeve:
        seg(a, b, "SEAM_拼缝")
    for a, b in fold:
        seg(a, b, "FOLD_折线")
    for a, b in cutline:
        seg(a, b, "CUTLINE_剪开")
    for tri in xuren:
        poly(tri, "BAND_领条")
    for a, b in grain:
        seg(a, b, "GRAIN_布纹")
    o.append('<g font-family="sans-serif" fill="#111111">')
    o.append('<text x="60" y="70" font-size="44" font-weight="600">'
             '古制 · 深衣 V4C · 整衣铺开一片</text>')
    for i, t in enumerate(ANN):
        o.append('<text x="60" y="%d" font-size="26" fill="#444444">%s</text>' % (130 + i * 42, t))
    o.append('<text x="%g" y="%g" font-size="28">领条 ×1</text>'
             % (P2(collar[0])[0], P2((0, COLLAR_W))[1] - 16))
    o.append('<text x="%g" y="%g" font-size="28">接襕 ×1</text>'
             % (P2((0, shang[3][1]))[0], P2((0, shang[3][1]))[1] - 16))
    o.append('</g>')
    o.append('<text x="60" y="%d" font-size="24" fill="#8a8a8a">预览：CUT 黑 / 拼缝·袖底 蓝虚 / '
             '折线 橙点划 / 剪开 红 / 领条·续衽 绿虚 / 布纹 灰</text>' % (Hh - 30))
    o.append('</svg>')
    open(path, "w", encoding="utf-8").write("\n".join(o))
    return W, Hh


if __name__ == "__main__":
    nv = write_dxf()
    svg = DST.replace(".dxf", "_preview.svg")
    png = DST.replace(".dxf", "_preview.png")
    write_svg(svg)
    print(json.dumps({"dxf": DST, "png": png, "outline_pts": nv,
                      "resolved": {"S": S, "L_BODY": L, "JS": JS, "台阶": [L - JS, L + JS],
                                   "BODY_W": BODY_W, "BODY_R": BODY_R,
                                   "LEAD_LEN": round(LEAD_LEN, 1), "SHANG_L": round(SHANG_L, 1)}},
                     ensure_ascii=False))
    try:
        from preview import render
        render(svg, png, scale=0.62)
    except Exception as e:
        print("预览 PNG 失败（SVG 已出）：%s" % e)
