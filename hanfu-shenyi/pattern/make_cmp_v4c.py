# -*- coding: utf-8 -*-
"""V4C / V1B 同比例对照图（平铺面视图，上下并列）
────────────────────────────────────────────────────────────────
两者**同一副底子**：四块布、一次对折、双长（内侧 2×衣身长、外侧 2×接袖长），
默认都取文物基准 825 / 313。差别只有两处：
  · 领：V1B ＝ 弦开领 ＋ 等宽带（直条绕颈后）；V4C ＝ 弦开领 ＋ 续衽三角 O–H–P ＋ 上领路线 H→P
  · 接襕：V1B 无；V4C 另裁一条沿下摆（外襟 → 后片 → 内襟）
所以图上要能**同一把尺**量过去：轮廓、袖口高必须完全重合。

用法（studio 的 cmp 附加产物，或手跑）：
  先跑 build_v4c.py，把 HANFU_OUT 指到同一目录；再 python make_cmp_v4c.py
输出：<目录>/_cmp_v4c_v1b.svg（PNG 由 Edge 无头截图，失败时只出 SVG）
"""
import glob, json, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import bodywide

BLACK, GRAY, GREEN, ORANGE, RED, BLUE = (
    "#1a1a1a", "#6f6f6f", "#1d6b3a", "#b85400", "#b3241c", "#1a4d8f")


def _resolved():
    ho = os.environ.get("HANFU_OUT") or ""
    d = ho if ho and os.path.isdir(ho) else os.path.dirname(ho) if ho else os.path.join(ROOT, "out")
    hits = sorted(glob.glob(os.path.join(d, "*.pieces.json")))
    if not hits:
        raise SystemExit("找不到 pieces.json：先跑 build_v4c.py")
    return json.load(open(hits[0], encoding="utf-8"))["resolved"], d


R, OUTDIR = _resolved()
FAB_W = float(R["FAB_W"])
S = float(R["HALF_S"])
L = float(R["L_BODY"])
JS = float(R["JS"])
SLIT = float(R["SLIT_HALF"])
COLLAR_W = float(R["COLLAR_W"])
SHANG_H = float(R["SHANG_H"])
BODY_W = float(R.get("BODY_W", FAB_W))
BODY_R = float(R.get("BODY_R", 0.0))
hpt = (float(R["H_PT"][0]), float(R["H_PT"][1]))
ppt = (float(R["P_PT"][0]), float(R["P_PT"][1]))

GAP, PAD_T, PAD_L = 320.0, 300.0, 360.0
CANVAS_W = 2 * S + PAD_L * 2 + 620.0
ROW_H = L + SHANG_H + 240.0
TOTAL_H = PAD_T + ROW_H * 2 + GAP

SVG = os.path.join(OUTDIR, "_cmp_v4c_v1b.svg")
PNG = os.path.join(OUTDIR, "_cmp_v4c_v1b.png")

o = ['<?xml version="1.0" encoding="UTF-8"?>',
     '<svg xmlns="http://www.w3.org/2000/svg" width="%dmm" height="%dmm" viewBox="0 0 %d %d">'
     % (CANVAS_W, TOTAL_H, CANVAS_W, TOTAL_H),
     '<title>深衣 V4C / V1B · 同基准同比例对照</title>',
     '<rect width="100%" height="100%" fill="#ffffff"/>',
     '<text x="%.1f" y="100" font-family="sans-serif" font-size="56" font-weight="600" fill="%s">'
     '深衣 V4C ↔ 原始直领交襟衣 V1B · 同基准（%d / %d）同比例对照</text>'
     % (PAD_L - 140, BLACK, round(L), round(JS)),
     '<text x="%.1f" y="156" font-family="sans-serif" font-size="30" fill="%s">'
     '同一副底子（四块布·一次对折·双长）：轮廓 / 袖口高完全重合；差别只在「领」与「接襕」</text>'
     % (PAD_L - 140, GRAY)]

CX = PAD_L + S


def fx(x):
    return CX + x


def outline_path(top):
    """平铺轮廓：袖底 y=L−JS 及以上仍单侧 500、袖段到 ±1000；袖底以下收窄到 ±BODY_W，
    凹角圆角 BODY_R（与内侧布/整衣同一公式）；BODY_W=500 时即原直角 T 形。"""
    pts = bodywide.sample(bodywide.flat_cmds(S, L - JS, L, BODY_W, FAB_W, BODY_R), 12)
    return " ".join("%.1f %.1f" % (fx(x), top + (L - y)) for x, y in pts)


def line(x1, y1, x2, y2, top, color, w=2.0, dash=""):
    d = ' stroke-dasharray="%s"' % dash if dash else ""
    return ('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="%.1f" fill="none"%s/>'
            % (fx(x1), top + (L - y1), fx(x2), top + (L - y2), color, w, d))


def poly(pts, top, color, w=2.4, close=False, dash=""):
    d = ' stroke-dasharray="%s"' % dash if dash else ""
    tag = "polygon" if close else "polyline"
    seq = " ".join("%.1f %.1f" % (fx(x), top + (L - y)) for x, y in pts)
    return '<%s points="%s" stroke="%s" stroke-width="%.1f" fill="none" stroke-linejoin="round"%s/>' % (
        tag, seq, color, w, d)


def text(x, y, t, top, size=28, color=BLACK, anchor="middle", weight=None):
    wt = ' font-weight="600"' if weight else ""
    return ('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="%d" fill="%s" '
            'text-anchor="%s"%s>%s</text>' % (fx(x), top + (L - y), size, color, anchor, wt, t))


def row(top, name, tag, is_v4c):
    g = ['<g>']
    g.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="40" font-weight="600" '
             'fill="%s">%s<tspan font-size="30" font-weight="400" fill="%s">　｜　%s</tspan></text>'
             % (PAD_L - 140, top - 96, BLACK, name, ORANGE, tag))
    # 轮廓（两者完全一致）
    g.append('<polyline points="%s" stroke="%s" stroke-width="3" fill="none" '
             'stroke-linejoin="round"/>' % (outline_path(top), BLACK))
    # 拼幅缝与折线
    g.append(line(0, 0, 0, L, top, BLUE, 1.6, "26 10"))
    g.append(line(-S, L, S, L, top, ORANGE, 2.4, "46 16 10 16"))
    g.append(line(-FAB_W, L - JS, -FAB_W, L, top, BLUE, 1.6, "20 8"))
    g.append(line(FAB_W, L - JS, FAB_W, L, top, BLUE, 1.6, "20 8"))
    # 襟缘（弦）：颈侧点 → 下摆中点
    g.append(line(-SLIT, L, 0, 0, top, RED, 3.0))
    g.append(line(SLIT, L, 0, 0, top, RED, 3.0))
    # 后领口 P′→P
    g.append(line(-SLIT, L, SLIT, L, top, RED, 2.2))
    if is_v4c:
        # 续衽三角 ×2（另裁，虚线示位）
        g.append(poly([(0.0, 0.0), hpt, ppt], top, GREEN, 2.0, close=True, dash="18 12"))
        g.append(poly([(0.0, 0.0), (-hpt[0], hpt[1]), (-ppt[0], ppt[1])], top, GREEN, 2.0,
                      close=True, dash="18 12"))
        # 上领路线 H→P（直连）
        g.append(poly([hpt, ppt], top, GREEN, 2.2))
        g.append(poly([(-hpt[0], hpt[1]), (-ppt[0], ppt[1])], top, GREEN, 2.2))
        # 接襕：贴摆一圈
        g.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" stroke="%s" '
                 'stroke-width="2.6" fill="none"/>'
                 % (fx(-BODY_W), top + L + 4, 2 * BODY_W, SHANG_H, BLACK))
        g.append(text(0, -SHANG_H / 2 - 8, "接襕 ×1 高 %d（另裁）" % round(SHANG_H), top,
                      26, BLACK))
        g.append(text(-hpt[0] / 2, 60, "续衽", top, 24, GREEN))
        g.append(text(ppt[0] + 40, ppt[1] - 40, "P", top, 24, GREEN, "start"))
        g.append(text(hpt[0], -46, "H", top, 24, GREEN))
    else:
        # V1B：直领（弦）＋ 领条另裁绕颈后（不画假的平行带，避免与襟缘重叠成双线）
        g.append(line(-SLIT, L, SLIT, L, top, GREEN, 2.4))
        g.append(text(0, L + 60, "直领（弦）＋ 领条另裁绕颈后", top, 26, GREEN))
    # 尺寸
    g.append(line(S + 90, L, S + 90, 0, top, BLUE, 1.2))
    g.append(text(S + 130, L / 2, "衣长 %d" % round(L), top, 26, BLUE, "start"))
    g.append(line(S + 260, L, S + 260, L - JS, top, BLUE, 1.2))
    g.append(text(S + 300, L - JS / 2, "袖口高 %d" % round(JS), top, 26, BLUE, "start"))
    g.append(text(0, L + 96, "通袖 %d" % round(2 * S), top, 26, BLUE))
    g.append('</g>')
    return "".join(g)


o.append(row(PAD_T, "V4C  深衣 · 四块布 ＋ arc_po 上领 ＋ 接襕",
             "领：弦 ＋ 续衽 O–H–P ＋ 上领路线 H→P　｜　接襕：另裁一条", True))
o.append(row(PAD_T + ROW_H + GAP, "V1B  原始直领交襟衣（双长）",
             "领：弦 ＋ 等宽带绕颈后　｜　无接襕", False))
# 同一把尺
o.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="24" fill="%s">'
         '两行同一比例（1:1 mm），可直接叠图比对；橙色点划线＝肩线（折线），蓝虚线＝拼幅缝，'
         '红＝襟缘剪开线，绿＝领条走向／续衽。</text>' % (PAD_L - 140, TOTAL_H - 40, GRAY))
o.append('</svg>')

open(SVG, "w", encoding="utf-8").write("\n".join(o))
print(json.dumps({"svg": SVG, "png": PNG, "scale_mm": 1.0,
                  "resolved": {"L_BODY": L, "JS": JS, "SHANG_H": SHANG_H,
                               "BODY_W": BODY_W, "BODY_R": BODY_R}}, ensure_ascii=False))
try:
    from preview import render
    render(SVG, PNG, scale=0.62)
except Exception as e:
    print("预览 PNG 失败（SVG 已出）：%s" % e)
