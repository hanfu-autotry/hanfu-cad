#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""V4C 分层图（古制第一个样板；通用标注内核在 layerlib.py）。

做的是什么 / 不做什么：
  * 底图 = 刚才整理好的 ⑤ 成衣平铺（净版）线稿 —— 由 build_v4c.py 现算（随旋钮）。
  * 只在底图下面按层次铺整片层色（后画盖住先画），再叠回原线稿；只算标注，不另裁片。
  * 层序（下→上）：后片 → 后领梯形 → 内襟原生 → 内襟续衽 → 内襟领带
    → 外襟原生 → 外襟续衽 → 外襟领带。
  * 续衽用较深同色：内襟续衽 O-H′-P′＝深蓝，外襟续衽 O-H-P＝深红。
  * 领子另用三档绿（外襟领带浅绿、内襟领带较深绿、后领梯形最深绿，随后片最底）；
    领子不是全局一层，各领带依附所在襟的层（内领带随内襟，被外襟压）。
  * 接襕按襟分段随襟。

用法:
  python layer/make_v4c_layer.py
  python layer/make_v4c_layer.py --params '{"BODY_W":400}' --out layer/深衣_V4C_分层图_B400
  （输出 .svg + 同名 .png，缺省与旧图同名覆盖；旧图在 layer/旧版备份/）
"""
from __future__ import annotations

import argparse
import json
import math
import os
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
PATTERN = ROOT / "hanfu-shenyi" / "pattern"
STUDIO = ROOT / "hanfu-studio"
sys.path.insert(0, str(PATTERN))
sys.path.insert(0, str(HERE))

try:
    from shapely.geometry import Polygon, LineString
    from shapely.ops import split
except Exception as ex:  # pragma: no cover
    raise SystemExit("需要 shapely（hanfu-studio/dist/runtime 里已有）: %s" % ex)

import bodywide
from layerlib import LayerPaint, COLORS, fills_svg, legend_svg

FILE_STEM = "深衣_V4C_分层图"


def _fixture():
    reg = json.loads((STUDIO / "patterns.json").read_text(encoding="utf-8"))
    pat = next(p for p in reg["patterns"] if p["id"] == "shenyiv4")
    return dict(pat["run"]["fixtures"]["V4C"])


def _run_build(params):
    """用与 studio 相同的 build_v4c.py 现算平铺线稿和 resolved，拿到本步底图。"""
    with tempfile.TemporaryDirectory(prefix="hanfu-layer-v4c-") as td:
        svg_path = Path(td) / "v4c_flat.svg"
        env = os.environ.copy()
        env["HANFU_PARAMS"] = json.dumps(params, ensure_ascii=False)
        env["HANFU_OUT"] = str(svg_path)
        env["PYTHONUTF8"] = "1"
        cp = subprocess.run([sys.executable, str(PATTERN / "build_v4c.py")], env=env,
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
        if cp.returncode != 0:
            raise SystemExit("build_v4c.py 失败：\n" + (cp.stderr or cp.stdout)[-1200:])
        svg = svg_path.read_text(encoding="utf-8")
        meta = json.loads((svg_path.with_suffix(".pieces.json")).read_text(encoding="utf-8"))
        return svg, meta["resolved"], meta["canvas"]


def _split_side(flat_poly, vx, vy, keep_left):
    """按 O→(vx,vy) 这条直线的半平面切平铺轮廓；返回对应一侧。"""
    n = math.hypot(vx, vy)
    ux, uy = vx / n, vy / n
    line = LineString([(-ux * 5000.0, -uy * 5000.0),
                       (vx + ux * 5000.0, vy + uy * 5000.0)])
    parts = [g for g in split(flat_poly, line).geoms if g.geom_type in ("Polygon", "MultiPolygon") and not g.is_empty]
    if len(parts) != 2:
        raise SystemExit("V4C 分层：O–P 线没把平铺轮廓切成两半（%d 块）" % len(parts))
    return min(parts, key=lambda g: g.centroid.x) if keep_left else max(parts, key=lambda g: g.centroid.x)


def _split_left_right(flat_poly, p_pt, l_body):
    """左＝按 O—P′ 线切出的左边（内襟原生）；右＝按 O—P 线切出的右边（外襟原生）。
    两条线之间（P′–O–P 的 V 口）两边原生都不包含，留给最底下后片露出来。"""
    left = _split_side(flat_poly, -float(p_pt[0]), float(l_body), True)
    right = _split_side(flat_poly, float(p_pt[0]), float(l_body), False)
    return left, right


def _clip_y(p, q, y):
    """沿 p→q 把线段延长/截到 y 处的 x（同 build_v4c._clip_y）。"""
    if abs(q[1] - p[1]) < 1e-12:
        return (q[0], y)
    t = (y - p[1]) / (q[1] - p[1])
    return (p[0] + t * (q[0] - p[0]), y)


def _offset_route(pts, w):
    """折线按行进方向左侧内让 w（同 build_v4c._offset_route 的 miter）。"""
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


def v4c_collar_parts(res: dict):
    """V4C 领条带（AF、BH 补齐后的三块闭合多边形；也等于 _BAND 三块的并集）。
    返回 (外襟领带, 内襟领带, 后领梯形)：
      外襟领带 = 含外襟边 H→P 的环（H,P,r_corner,r_end,r_start）
      内襟领带 = 镜像环（P′,l_corner,l_end,l_start,H′）
      后领梯形 = (l_corner,r_corner,r_end,l_end) = A-B-H-F
    """
    L = float(res["L_BODY"]); cw = float(res["COLLAR_W"])
    hx = float(res["H_PT"][0]); px = float(res["P_PT"][0])
    hpx = -hx
    H = (hx, 0.0); P = (px, L); Pp = (-px, L); Hp = (hpx, 0.0)
    inner_r = _offset_route([H, P], cw)
    inner_l = [(-x, y) for x, y in inner_r]
    back_y = L + cw
    r_corner = _clip_y(inner_r[-2], inner_r[-1], back_y)
    l_corner = _clip_y(inner_l[-2], inner_l[-1], back_y)
    r_end = _clip_y(inner_r[-2], inner_r[-1], L)
    l_end = _clip_y(inner_l[-2], inner_l[-1], L)
    r_start = _clip_y(inner_r[1], inner_r[0], 0.0)
    l_start = _clip_y(inner_l[1], inner_l[0], 0.0)
    collar_r = Polygon([H, P, r_corner, r_end, r_start])
    collar_l = Polygon([Pp, l_corner, l_end, l_start, Hp])
    collar_top = Polygon([l_corner, r_corner, r_end, l_end])
    # 不再在这里做额外的 is_valid 合法性判定：层几何复刻的是平铺结构，是否合法以
    # build_v4c（净版/含缝份/平铺）为准。高 COLLAR_W / 窄 NECK_W 时复刻的 collar_top
    # 会被 shapely 判自交，但主图照样能出；分层图也同形出，不另设门槛。
    # （2026-12-18 用户指示：直接删掉分层图自己的合法性判定。）
    return collar_r, collar_l, collar_top


def v4c_layers(res: dict):
    """古制 V4C 的层次（下→上，2026-12-18 用户改）：
      后片（灰）→ 后领梯形（最深绿）→ 内襟原生（浅蓝）→ 内襟续衽（深蓝）
      → 内襟领带（较深绿）→ 外襟原生（浅红）→ 外襟续衽（深红）→ 外襟领带（浅绿）。
    每层＝整片（不是可见差集）：后画盖住先画。
    续衽用较深同色；领带依附所在襟的层（内领带被外襟压）；后领梯形随后片放最底。
    """
    W = float(res["BODY_W"]); S = float(res["HALF_S"]); L = float(res["L_BODY"])
    yarm = float(res["Y_ARM"]); F = float(res["FAB_W"]); br = float(res["BODY_R"])
    sh = float(res["SHANG_H"]); hx = float(res["H_PT"][0]); px = float(res["P_PT"][0])
    hpx = -hx

    flat = Polygon(bodywide.sample(bodywide.flat_cmds(S, yarm, L, W, F, br), 24))
    if not flat.is_valid:
        flat = flat.buffer(0)
    left, right = _split_left_right(flat, (px, L), L)

    # 续衽：build_v4c 的 _XUR_R=[O,H,P]（外襟）/ 镜像 _XUR_L（内襟）
    xur_r = Polygon([(0.0, 0.0), (hx, 0.0), (px, L)])
    xur_l = Polygon([(0.0, 0.0), (hpx, 0.0), (-px, L)])

    # 接襕按襟分段（旧图：外襟 H—Hx—Jx—J；内襟 H′—H′x—Ix—I）
    jl_inner = Polygon([(-W, 0.0), (hpx, 0.0), (hpx, -sh), (-W, -sh)])
    jl_outer = Polygon([(hx, 0.0), (W, 0.0), (W, -sh), (hx, -sh)])
    jl_back = Polygon([(-W, 0.0), (W, 0.0), (W, -sh), (-W, -sh)])

    collar_r, collar_l, collar_top = v4c_collar_parts(res)

    return [
        LayerPaint("back", "后片", COLORS["back"], [flat, jl_back]),
        LayerPaint("collar_back", "后领梯形", COLORS["collar_back"], [collar_top]),
        LayerPaint("inner", "内襟", COLORS["inner"], [left, jl_inner]),
        LayerPaint("inner_xuren", "内襟续衽", COLORS["inner_xuren"], [xur_l]),
        LayerPaint("collar_inner", "内襟领带", COLORS["collar_inner"], [collar_l]),
        LayerPaint("outer", "外襟", COLORS["outer"], [right, jl_outer]),
        LayerPaint("outer_xuren", "外襟续衽", COLORS["outer_xuren"], [xur_r]),
        LayerPaint("collar_outer", "外襟领带", COLORS["collar_outer"], [collar_r]),
    ]


def _flat_top(canvas, res):
    """build_v4c 的布局常量（同脚本）：⑤ 成衣平铺的肩线页坐标。"""
    L = float(res["L_BODY"]); sh = float(res["SHANG_H"]); cw = float(res["COLLAR_W"])
    total0 = 500.0 + 2.0 * L + 40.0 + (sh + 350.0) + 780.0 + 640.0
    return total0 + 300.0 + cw


def compose(src_svg: str, res: dict, canvas: list, layers: list[LayerPaint]) -> str:
    CW, CH = float(canvas[0]), float(canvas[1])
    L = float(res["L_BODY"]); sh = float(res["SHANG_H"])
    main_ox = CW / 2.0
    flat_top = _flat_top(canvas, res)

    def to_page(x, y):
        return (x + main_ox, flat_top + L - y)

    fills = fills_svg(layers, to_page)

    # 取 build 里的 ⑤ 线的 whole block（FLAT_HEAD … before SCALE）
    i = src_svg.index('<g id="FLAT_HEAD"')
    j = src_svg.index('<g id="SCALE"', i)
    block = src_svg[i:j]
    if '<g id="FLAT"' not in block:
        raise SystemExit("build 的平铺块里找不到 FLAT 轮廓")
    block = block.replace('<g id="FLAT"', fills + '\n<g id="FLAT"', 1)

    # 层名标注（写在图内，跟着 block transform）
    tx = lambda x: x + main_ox
    ty = lambda y: flat_top + L - y
    lab = ['<g id="LAYER_NAMES" font-family="sans-serif" font-weight="600" '
           'paint-order="stroke" stroke="#ffffff" stroke-width="9" stroke-linejoin="round">']
    lab.append('  <text x="%.1f" y="%.1f" font-size="58" fill="#154b86">内襟</text>'
               % (tx(-680), ty(545)))
    lab.append('  <text x="%.1f" y="%.1f" font-size="58" fill="#8c2c22">外襟</text>'
               % (tx(560), ty(545)))
    lab.append('</g>')
    block = block + "\n" + "\n".join(lab)

    # studio SvgView 不解析 <g transform>：新加的标题/图例/注释也搬到原平铺坐标，
    # 再用 viewBox 的 y0=shift 整体取景（线稿保持原坐标、不需要组变换）。
    shift = flat_top - 320.0
    bottom = (flat_top + L + sh) - shift           # 相对高度；默认 1265
    legend_y = bottom + 86 + shift
    rows = [
        (COLORS["back"], "后片", "折后后半整片＋接襕后片段　·　最底（灰）"),
        (COLORS["collar_back"], "后领梯形", "肩线上方　·　随后片放最底　·　领子最深绿"),
        (COLORS["inner"], "内襟原生", "左前片（P′–O 线以内）＋接襕内襟段　·　浅蓝"),
        (COLORS["inner_xuren"], "内襟续衽", "O–H′–P′　·　随内襟　·　较深蓝"),
        (COLORS["collar_inner"], "内襟领带", "沿内襟 H′→P′　·　随内襟层（被外襟压）　·　较深绿"),
        (COLORS["outer"], "外襟原生", "右前片（P–O 线以内）＋接襕外襟段　·　浅红"),
        (COLORS["outer_xuren"], "外襟续衽", "O–H–P　·　随外襟　·　较深红"),
        (COLORS["collar_outer"], "外襟领带", "沿外襟 H→P　·　随外襟层（压内襟）　·　浅绿"),
    ]
    leg, leg_end = legend_svg(rows, 170.0, legend_y, size=30, gap=52, sw=52, sh=32)
    notes = [
        "层序（下→上）：后片 → 后领梯形 → 内襟原生 → 内襟续衽 → 内襟领带 → 外襟原生 → 外襟续衽 → 外襟领带；上层盖住下层。",
        "续衽：有续衽时用较深同色——内襟续衽 O-H′-P′ 深蓝、外襟续衽 O-H-P 深红；接襕仍随襟（浅色）。",
        "领子：不算全局一层，按依附的襟走——外襟领带浅绿（随外襟，压内襟），内襟领带较深绿（随内襟，被压），后领梯形最深绿（随后片，放最底）；共三档绿。",
        "裁片映射：衣身左前（P′–O 以内）→内襟｜衣身右前（P–O 以内）→外襟｜对折后的后半→后片｜接襕三段随襟｜领子领带随所在襟。",
        "读图：色块只是分层标注，不另裁片；V4C 净版平铺的轮廓/领条/续衽/V 口线沿用 ⑤ 成衣平铺（外实线、内虚线）。",
        "穿法：平铺 = 交领；上身交领闭合，也可以对襟穿。图示未纽扣、系带（实物应有，本项目未配）。",
    ]
    ny = leg_end + 30
    notes_svg = ['<g id="LAYER_NOTES" font-family="sans-serif" font-size="30" fill="#111111">']
    for k, t in enumerate(notes):
        notes_svg.append('  <text x="170" y="%.1f">%s</text>' % (ny + k * 50, t))
    notes_svg.append('</g>')
    new_h = ny + (len(notes) - 1) * 50 + 70
    view_h = new_h - shift   # 画布高度（相对）；坐标已绝对，viewBox.y0=shift

    head = '<?xml version="1.0" encoding="UTF-8"?>\n'
    head += '<svg xmlns="http://www.w3.org/2000/svg" width="%dmm" height="%dmm" viewBox="0 %d %d %d">\n' % (CW, view_h, shift, CW, view_h)
    head += '<title>深衣 V4C · 分层图（成衣平铺·净版）</title>\n'
    head += '<rect width="100%" height="100%" fill="#ffffff"/>\n'
    head += '<g id="LAYER_TITLE" font-family="sans-serif">\n'
    head += '  <text x="170" y="%.1f" font-size="58" font-weight="600" fill="#111111">深衣 V4C · 分层图（成衣平铺 · 净版）</text>\n' % (86 + shift)
    head += '  <text x="170" y="%.1f" font-size="30" fill="#4a4a4a">古制 · 四块布 · 衣身长 %d × 通袖 %d ｜ 后片 → 内襟 → 外襟 ｜ 续衽深蓝/深红 ｜ 领子三档绿（随襟）</text>\n' % (132 + shift, round(L), round(2 * float(res["HALF_S"])))
    head += '</g>\n'
    # 不用 <g transform>（studio SvgView 不解析组变换）：block 保持原坐标，viewBox.y0=shift 取景。
    tail = '\n%s\n%s\n%s\n</svg>\n' % (block, leg, "\n".join(notes_svg))
    return head + tail


def main():
    ap = argparse.ArgumentParser(description="V4C 分层图（古制）")
    ap.add_argument("--params", default="{}", help="覆盖 fixture 的 JSON，例如 '{\"BODY_W\":400}'")
    ap.add_argument("--out", default=None, help="输出 .svg 的基名（不带后缀）；默认 layer/深衣_V4C_分层图")
    ap.add_argument("--no-png", action="store_true")
    a = ap.parse_args()
    params = _fixture()
    # studio 的 layer_svg 会传 HANFU_PARAMS（完整 fixture＋旋钮覆盖）与 HANFU_LAYER_OUT；
    # 命令行 --params 仍可单独覆盖，方便离线出别的 BODY_W 样张。
    if os.environ.get("HANFU_PARAMS"):
        params.update(json.loads(os.environ["HANFU_PARAMS"]))
    params.update(json.loads(a.params))
    _env_out = os.environ.get("HANFU_LAYER_OUT") or os.environ.get("HANFU_OUT")
    out_svg = Path(a.out) if a.out else (Path(_env_out) if _env_out else (HERE / FILE_STEM))
    if out_svg.suffix.lower() != ".svg":
        out_svg = out_svg.with_suffix(".svg")
    src, res, canvas = _run_build(params)
    layers = v4c_layers(res)
    new_svg = compose(src, res, list(canvas), layers)
    out_svg.write_text(new_svg, encoding="utf-8")
    print("wrote", out_svg, "(%d bytes)" % len(new_svg))

    if not a.no_png:
        png = out_svg.with_suffix(".png")
        scale = 1720.0 / float(canvas[0])
        cp = subprocess.run([sys.executable, str(PATTERN / "preview.py"), str(out_svg), str(png),
                             "--scale", "%.6f" % scale],
                            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, encoding="utf-8")
        if cp.returncode != 0:
            raise SystemExit("PNG 渲染失败：\n" + (cp.stderr or cp.stdout)[-1200:])
        print("wrote", png, "(%d bytes)" % png.stat().st_size)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
