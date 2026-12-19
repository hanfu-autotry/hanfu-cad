# -*- coding: utf-8 -*-
"""唐圆领 · 第 6 步：镜像内襟、补后片，出平铺预览 ＋ 领子完整数据

    python pattern/step5.py
      → out/平铺预览.svg / out/平铺预览.png
      → out/领子完整数据.json

两个目的（用户 2026-11-09）：① 看整衣效果；② 出领子完整数据。
顺序：**先出平铺补后片，才能定后领段、导出完整领子**。

领子路线（用户 2026-11-09 定，三段连续、**开放不闭合**）：
  ① 外襟 P'→P（前领下半圆，πr）
  ② 外襟 P→后片→内襟 P'（后领段，2r）
  ③ 内襟 P'→P（前领下半圆，πr）
L = ∫ds = 2πr + 2r；两端为 AB（外襟 P'）与 A'B'（内襟 P），
展开是一根开放长条，**不是闭合环带**。

第 7 步小修正：续衽左缘斜率可调（--tilt 度数，不给则平行衣身左缘），
两端恒为 P' 与「左缘∩下摆」；下摆是一条简单曲线，续衽面积由
沿边界分段积分 A = ½∮(x dy − y dx) 求得 → out/续衽数据.json。

分层：后片（灰虚线，后层）→ 续衽（淡蓝填充）→ 内襟（蓝灰，外襟镜像）
      → 外襟（黑）→ 领子（橙）。
后片与前片共用坐标系（穿起来侧缝/接袖缝重合），照 ming 平铺线稿的口径叠画。

    python pattern/step5.py                 # 默认斜率（平行衣身左缘）
    python pattern/step5.py --tilt 20       # 续衽左缘与竖直夹角 20°
"""
import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import geo
from shapely.geometry import Polygon, LineString
from shapely.ops import unary_union
from shapely.affinity import scale as _scale_geom

BLACK = "#1a1a1a"
RED = "#c0392b"
BLUE = "#1f5fa8"
GRAY = "#8a8a8a"
BACK = "#c9c9c9"
INNER_C = "#7f96ab"
ORANGE = "#d97706"
FILL = "#fde9c8"
XUREN_FILL = "#eaf2f8"

ap = argparse.ArgumentParser(description="唐圆领平铺预览")
ap.add_argument("--tilt", type=float, default=None,
                help="续衽左缘与竖直方向夹角（度）；不给＝平行衣身左缘")
_args = ap.parse_args()

# studio 平铺视图：旋钮从 HANFU_PARAMS 进来（在 CASE 上覆写，口径与 make.py 相同）
_raw = os.environ.get("HANFU_PARAMS") or ""
try:
    _ov = json.loads(_raw) if _raw else {}
except Exception:
    raise SystemExit("HANFU_PARAMS 不是合法 JSON：%r" % (_raw,))
_d = dict(geo.CASE)
_d.update({k: float(v) for k, v in _ov.items()})
d = geo.derive(_d)
if _args.tilt is not None:
    d["XUREN_TILT_DEG"] = _args.tilt
TILT_DEG = math.degrees(math.atan2(geo.xuren_dir(d)[0], geo.xuren_dir(d)[1]))
P, Pp = geo.neck_points(d)
C, r = geo.neck_circle(d)
ARC = geo.neck_arc(d)
EDGE_A, EDGE_B = geo.body_left_edge(d)
Q0, Q1, V = geo.xuren_left_edge(d)
CA, CB, CAp, CBp, U0, U1 = geo.collar_points(d)
SPINE, EA, EB, LNUM, LEXACT = geo.collar_integral(d)
IG = geo.inner_geometry(d)
BACK_R, BACK_L = geo.back_halves()
CW = math.dist(CA, CB)
# 平铺补出后片后，整圈领口才完整 → 完整领子是绕整圈的一条连续带子
DATA = geo.full_collar_data(d)
FULL_LEN = DATA["flat"]["length"]
FRONT_LEN = DATA["front"]["flat"]["length"]
SEG = {s["no"]: s for s in DATA["segments"]}
S1_LEN, BACK_LEN, S3_LEN = SEG[1]["exact"], SEG[2]["exact"], SEG[3]["exact"]
XUREN = geo.xuren_data(d)
XUREN_AREA = XUREN["integral"]["area"]
L, HALF = d["L"], d["HALF"]

W, H = 1000.0, 1000.0
OX, OY = 500.0, 900.0


def X(x):
    return OX + x


def Y(y):
    return OY - y


def txt(x, y, s, size=20, color=BLACK, anchor="start"):
    return (f'<text x="{x:.1f}" y="{y:.1f}" font-family="sans-serif" '
            f'font-size="{size}" fill="{color}" text-anchor="{anchor}">{s}</text>')


def polyline(pts, color, w, dash=None):
    p = " ".join(f"{X(x):.1f},{Y(y):.1f}" for x, y in pts)
    da = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<polyline points="{p}" fill="none" stroke="{color}" '
            f'stroke-width="{w:.1f}" stroke-linejoin="round"{da}/>')


def line(a, b, color, w, dash=None):
    da = f' stroke-dasharray="{dash}"' if dash else ""
    return (f'<path d="M {X(a[0]):.1f} {Y(a[1]):.1f} L {X(b[0]):.1f} {Y(b[1]):.1f}" '
            f'stroke="{color}" stroke-width="{w:.1f}" fill="none"{da}/>')


def cmds_path(cmds):
    """模板后片 cmds（M/L/C/Z）→ SVG path d。"""
    parts = []
    for c in cmds:
        if c[0] in ("M", "L"):
            parts.append(f'{c[0]} {X(c[1][0]):.1f} {Y(c[1][1]):.1f}')
        elif c[0] == "C":
            parts.append("C " + " ".join(f"{X(q[0]):.1f} {Y(q[1]):.1f}" for q in c[1:4]))
        elif c[0] == "Z":
            parts.append("Z")
    return " ".join(parts)


def dot(pt, color, rad=4.5):
    return f'<circle cx="{X(pt[0]):.1f}" cy="{Y(pt[1]):.1f}" r="{rad}" fill="{color}"/>'


ig = IG  # 兼容下方打印/数据里的内襟变量名
out = os.environ.get("HANFU_FLAT_OUT") or os.path.join(ROOT, "out", "平铺预览.svg")
os.makedirs(os.path.dirname(out), exist_ok=True)

# ── 用户 2026-12-19 口径：平铺线稿统一黑色、外实线内虚线，不填色 ──────
#   外襟（前片 + 续衽 + 前领带）轮廓＝黑实线；内襟/被遮线＝黑虚线；后片外轮廓＝黑实线。
W, H = 2200.0, 1500.0
OX, OY = 1100.0, 1250.0

def X(x):
    return OX + x

def Y(y):
    return OY - y

def _cmds_poly(cmds, n=32):
    pts, cur = [], None
    for c in cmds:
        k = c[0]
        if k == "M":
            cur = (float(c[1][0]), float(c[1][1])); pts.append(cur)
        elif k == "L":
            cur = (float(c[1][0]), float(c[1][1])); pts.append(cur)
        elif k == "C":
            p0, p1, p2, p3 = cur, tuple(c[1]), tuple(c[2]), tuple(c[3])
            for i in range(1, n + 1):
                t = i / float(n); mt = 1.0 - t
                pts.append((mt**3*p0[0]+3*mt*mt*t*p1[0]+3*mt*t*t*p2[0]+t**3*p3[0],
                            mt**3*p0[1]+3*mt*mt*t*p1[1]+3*mt*t*t*p2[1]+t**3*p3[1]))
            cur = p3
    return Polygon(pts).buffer(0)

def _ring_d(coords):
    q = list(coords)
    if len(q) > 1 and abs(q[0][0]-q[-1][0]) < 1e-9 and abs(q[0][1]-q[-1][1]) < 1e-9:
        q = q[:-1]
    return "M " + " L ".join("%.2f %.2f" % (X(px), Y(py)) for px, py in q) + " Z"

def _geom_d(g):
    if g is None or g.is_empty:
        return ""
    if g.geom_type == "LineString":
        return "M " + " L ".join("%.2f %.2f" % (X(px), Y(py)) for px, py in g.coords)
    if g.geom_type == "MultiLineString":
        return " ".join("M " + " L ".join("%.2f %.2f" % (X(px), Y(py)) for px, py in ln.coords) for ln in g.geoms)
    if g.geom_type == "Polygon":
        return _ring_d(g.exterior.coords) + " ".join(_ring_d(h.coords) for h in g.interiors)
    if g.geom_type in ("MultiPolygon", "GeometryCollection"):
        return " ".join(_geom_d(x) for x in g.geoms)
    return ""

def _put(g, width, dash=""):
    d = _geom_d(g)
    if d:
        s.append('<path d="%s" stroke="%s" stroke-width="%.1f" fill="none" stroke-linejoin="round" stroke-linecap="round"%s/>'
                 % (d, BLACK, width, (' stroke-dasharray="%s"' % dash) if dash else ""))

# 分层几何（与分层图同源）：外襟＝前片＋续衽＋前领带；内襟＝镜像；后片＝后片整片
front_p = _cmds_poly(geo.front_body_cmds(d, 32))
xur_p = Polygon([tuple(q) for q in XUREN["outline"]]).buffer(0)
band_p = Polygon(list(EA) + list(reversed(EB))).buffer(0)
outer_g = unary_union([front_p, xur_p, band_p]).buffer(0)
inner_g = _scale_geom(outer_g, xfact=-1.0, yfact=1.0, origin=(0.0, 0.0))
back_g = Polygon([tuple(q) for q in geo.back_whole_points(d, 24)]).buffer(0)
overall_g = unary_union([outer_g, inner_g, back_g]).buffer(0)

s = ['<?xml version="1.0" encoding="UTF-8"?>',
     '<svg xmlns="http://www.w3.org/2000/svg" width="%dmm" height="%dmm" viewBox="0 0 %d %d">' % (W, H, W, H),
     '<rect width="100%" height="100%" fill="#ffffff"/>']

# 后片/内襟被遮线＝黑虚线
_put(inner_g.boundary, 1.8, "14 10")
_put(back_g.boundary, 1.7, "14 10")
# 外襟与整衣外轮廓＝黑实线
_put(outer_g.boundary, 2.8)
_put(overall_g.boundary, 2.8)
# 前中缝＝内部黑虚线（外襟/内襟在此相接）
_put(LineString([(0.0, C[1] - r), (0.0, 0.0)]), 1.8, "14 10")

s.append('<text x="60" y="72" font-family="sans-serif" font-size="42" font-weight="600" fill="%s">唐圆领 · 成衣平铺（净版）</text>' % BLACK)
s.append('<text x="60" y="116" font-family="sans-serif" font-size="24" fill="%s">黑实线＝外露轮廓/外襟/领口　｜　黑虚线＝内襟/被遮线/中缝　｜　续衽/领条随襟</text>' % GRAY)

# 100mm 校验标尺
bx, by = 70.0, H - 70.0
s.append('<g stroke="%s" stroke-width="2" fill="none">' % BLACK)
for k in range(11):
    hh = 28 if k % 5 == 0 else 15
    s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (bx + k * 100.0, by, bx + k * 100.0, by - hh))
s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (bx, by, bx + 1000.0, by))
s.append('</g>')
s.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="20" fill="%s">100mm 校验标尺</text>' % (bx, by + 30.0, BLACK))
s.append('</svg>')
open(out, "w", encoding="utf-8").write("\n".join(s))
# ── 领子完整数据 ───────────────────────────────────────────────
jpath = os.path.join(os.path.dirname(out), "领子完整数据.json")
with open(jpath, "w", encoding="utf-8") as f:
    json.dump(DATA, f, ensure_ascii=False, indent=2)
xpath = os.path.join(os.path.dirname(out), "续衽数据.json")
with open(xpath, "w", encoding="utf-8") as f:
    json.dump(XUREN, f, ensure_ascii=False, indent=2)

print(out)
print(jpath)
print(xpath)
print("续衽左缘倾角 %.2f°（%s），端点 P' %s → 左缘∩下摆 (%.2f, %.2f)"
      % (TILT_DEG, XUREN["tilt_source"], tuple(round(q, 2) for q in Q0),
         Q1[0], Q1[1]))
print("续衽面积 = %.2f mm²（沿边界四段积分 ½∮(x dy − y dx)），周长 = %.2f"
      % (XUREN_AREA, XUREN["integral"]["perimeter"]))
for seg in XUREN["segments"]:
    print("  %s：面积贡献 %.2f，弧长 %.2f" %
          (seg["name"], seg["area_contrib"], seg["length"]))
print("内襟（镜像）续衽缘：P (%g, %g) → (%.2f, %g)"
      % (P[0], P[1], ig["seam"][1][0], ig["seam"][1][1]))
print("后片：模板后片半 %d 段 ×2（右半 + 镜像左半）" % len(BACK_R))
print("领子路线（连续、**不闭合**）：")
for s in DATA["segments"]:
    print("  %d %s：%.6f" % (s["no"], s["name"], s["exact"]))
print("  ∫ds = %.6f，解析 2πr+2r = %.6f，差 %.6f；开放长条 %.2f × %.0f，"
      "两端 %s → %s"
      % (DATA["integral"]["numeric"], DATA["integral"]["exact"],
         DATA["integral"]["error"], DATA["flat"]["length"], DATA["flat"]["width"],
         DATA["flat"]["start"], DATA["flat"]["end"]))
print("  数据：积分明细 %d 段，中线/两边各 %d 点，轮廓 %d 点；"
      "另含 front 前领段独立数据"
      % (len(DATA["detail"]), len(DATA["points"]["spine"]), len(DATA["outline"])))
