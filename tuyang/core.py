# -*- coding: utf-8 -*-
"""tuyang 内核：分层图 SVG 解析、按布面映射合成、导出 SVG/PNG。

口径（2026-12-21 用户定）：
  * 底图＝layer/ 现成的分层图 SVG（成衣平铺·净版）；显示口径见 clean_svg_text
    （2026-12-24 起保留衣身黑色实线，其余线稿/文字仍去）。
  * 清单按「布」列（不是层）：每块布可指定纯色或任意图片；布的图样铺在布面（布面坐标，mm），
    cover 基准＝该布毛样（含缝份）。
  * 布→分层图：每块布有若干 occurrence =（层 key，布面仿射 cloth(u,v)→页面 page(px,py)）。
    渲染时：按层序 bottom→top，层内按布逐块把图/色画在层多边形里（不显式切多边形，直接用
    occurrence 的布轮廓投影 ∩ 层多边形做蒙版）。
"""
from __future__ import annotations

import base64
import hashlib
import io
import math
import os
import re
import subprocess
import tempfile
import threading
import time
import uuid

from PIL import Image, ImageChops, ImageDraw

EDGE = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"
_EDGE_LOCK = threading.Lock()      # Edge 无头共用 profile 目录：并发调用串行化


def _hidden_kw():
    """Windows: 子进程不弹控制台窗口（窗口程序调用 python/Edge 时不留黑框）。"""
    if os.name != "nt":
        return {}
    si = subprocess.STARTUPINFO()
    si.dwFlags |= subprocess.STARTF_USESHOWWINDOW
    si.wShowWindow = 0      # SW_HIDE
    return dict(creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000),
                startupinfo=si)


# ── SVG 分组提取 ─────────────────────────────────────────────────────
def find_group_span(text, gid):
    """返回 <g id="gid"> ... </g> 的 [start, end) 字符区间（按 <g>/</g> 嵌套配对）。"""
    m = re.search(r'<g\b[^>]*\bid="%s"[^>]*>' % re.escape(gid), text)
    if not m:
        return None
    start = m.start()
    depth = 1
    for tm in re.finditer(r'<g\b[^>]*>|</g>', text[m.end():]):
        tag = tm.group(0)
        if tag == "</g>":
            depth -= 1
        elif not tag.endswith("/>"):
            depth += 1
        if depth == 0:
            return (start, m.end() + tm.end())
    return None


def parse_path_rings(d):
    """SVG path d（填色用 M/L/Z 折线）→ 子路径环列表，每环 [(x,y),...]（去掉闭合重复点）。"""
    toks = re.findall(r"[MLZml]|-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?", d)
    rings, cur, i, cmd = [], [], 0, None
    while i < len(toks):
        t = toks[i]
        if t in "MLZml":
            cmd = t
            i += 1
            if cmd == "Z":
                if cur:
                    rings.append(cur)
                    cur = []
                cmd = None
            continue
        if cmd in ("M", "L"):
            x, y = float(toks[i]), float(toks[i + 1])
            i += 2
            if cmd == "M":
                if cur:
                    rings.append(cur)
                cur = [(x, y)]
                cmd = "L"
            else:
                cur.append((x, y))
        else:
            i += 1
    if cur:
        rings.append(cur)
    out = []
    for r in rings:
        if len(r) > 1 and abs(r[0][0] - r[-1][0]) < 1e-9 and abs(r[0][1] - r[-1][1]) < 1e-9:
            r = r[:-1]
        if len(r) >= 3:
            out.append(r)
    return out


def parse_layer_svg(text):
    """解析分层图：viewBox、层列表（顺序＝底→顶）、LAYER_FILLS 区间、原始文本。"""
    m = re.search(r'viewBox="\s*(-?[\d.]+)\s+(-?[\d.]+)\s+([\d.]+)\s+([\d.]+)\s*"', text)
    if not m:
        raise ValueError("分层图 SVG 没有 viewBox")
    vbx, vby, vbw, vbh = (float(v) for v in m.groups())
    span = find_group_span(text, "LAYER_FILLS")
    if not span:
        raise ValueError("分层图 SVG 没有 LAYER_FILLS 组")
    block = text[span[0]:span[1]]
    layers = []
    pos = block.find(">") + 1      # 跳过 LAYER_FILLS 自己的开标签
    while True:
        gm = re.search(r'<g\b[^>]*\bid="(LAYER_[A-Z0-9_]+)"[^>]*>', block[pos:])
        if not gm or gm.group(1) == "LAYER_FILLS":
            break
        gid = gm.group(1)
        gstart = pos + gm.start()
        gopen_end = pos + gm.end()
        depth = 1
        gend = len(block)
        for tm in re.finditer(r'<g\b[^>]*>|</g>', block[gopen_end:]):
            if tm.group(0) == "</g>":
                depth -= 1
            elif not tm.group(0).endswith("/>"):
                depth += 1
            if depth == 0:
                gend = gopen_end + tm.end()
                break
        head = block[gstart:gopen_end]
        body = block[gopen_end:gend]
        fm = re.search(r'\bfill="([^"]+)"', head)
        fill = fm.group(1) if fm else "#cccccc"
        ds = re.findall(r'<path[^>]*\bd="([^"]+)"', body)
        paths = [parse_path_rings(d) for d in ds]
        layers.append(dict(key=gid[len("LAYER_"):].lower(), gid=gid, color=fill, ds=ds, paths=paths))
        pos = gend
    return dict(vbx=vbx, vby=vby, vbw=vbw, vbh=vbh, layers=layers, fills_span=span, text=text)


# ── 栅格化辅助 ───────────────────────────────────────────────────────
def hex2rgb(c):
    c = c.strip()
    if c.startswith("#"):
        c = c[1:]
    if len(c) == 3:
        c = "".join(ch * 2 for ch in c)
    return (int(c[0:2], 16), int(c[2:4], 16), int(c[4:6], 16))


def _to_px(x, y, scale, vbx, vby):
    return ((x - vbx) * scale, (y - vby) * scale)


def ring_mask(ring, W, H, scale, vbx, vby):
    im = Image.new("L", (W, H), 0)
    pts = [_to_px(x, y, scale, vbx, vby) for x, y in ring]
    ImageDraw.Draw(im).polygon(pts, fill=255)
    return im


def layer_mask(layer, W, H, scale, vbx, vby):
    """层多边形 → L 蒙版（evenodd：各环 XOR）。"""
    acc = Image.new("L", (W, H), 0)
    for rings in layer["paths"]:
        for ring in rings:
            rm = ring_mask(ring, W, H, scale, vbx, vby)
            acc = ImageChops.difference(acc, rm)
    return acc


def occ_mask(outline, affine, W, H, scale, vbx, vby):
    """布轮廓投影到页面 → L 蒙版。outline＝[(u,v),...] 环列表（毛样外轮廓）。"""
    a, b, c, d, e, f = affine
    acc = Image.new("L", (W, H), 0)
    d0 = ImageDraw.Draw(acc)
    # outline: list of rings (list of (u,v))；若无子路径则整体一个环
    rings = outline
    if rings and isinstance(rings[0][0], (int, float)):
        rings = [rings]
    parts = []
    for ring in rings:
        pts = []
        for u, v in ring:
            px = a * u + b * v + e
            py = c * u + d * v + f
            pts.append(_to_px(px, py, scale, vbx, vby))
        m = Image.new("L", (W, H), 0)
        ImageDraw.Draw(m).polygon(pts, fill=255)
        parts.append(m)
    # 多个环：并集（布轮廓一般单环；如有多环按并集处理）
    for m in parts:
        acc = ImageChops.lighter(acc, m)
    return acc


def occ_mask_crop(outline, affine, W, H, scale, vbx, vby):
    """布轮廓投影 → (裁切 L 蒙版, 页面像素 bbox)；空返回 (None, None)。

    只在轮廓投影外接框内光栅化（与整页 occ_mask 逐像素等价；省内存/重建时间）。
    多环按并集（同 occ_mask）。
    """
    a, b, c, d, e, f = affine
    rings = outline
    if rings and isinstance(rings[0][0], (int, float)):
        rings = [rings]
    pts_rings = []
    minx = miny = 1e30
    maxx = maxy = -1e30
    for ring in rings:
        pts = []
        for u, v in ring:
            qx = (a * u + b * v + e - vbx) * scale
            qy = (c * u + d * v + f - vby) * scale
            pts.append((qx, qy))
            if qx < minx:
                minx = qx
            if qx > maxx:
                maxx = qx
            if qy < miny:
                miny = qy
            if qy > maxy:
                maxy = qy
        if pts:
            pts_rings.append(pts)
    if not pts_rings:
        return None, None
    x0 = max(0, int(math.floor(minx)) - 1)
    y0 = max(0, int(math.floor(miny)) - 1)
    x1 = min(W, int(math.ceil(maxx)) + 2)
    y1 = min(H, int(math.ceil(maxy)) + 2)
    if x1 <= x0 or y1 <= y0:
        return None, None
    m = Image.new("L", (x1 - x0, y1 - y0), 0)
    dr = ImageDraw.Draw(m)
    for pts in pts_rings:
        dr.polygon([(x - x0, y - y0) for x, y in pts], fill=255)
    return m, (x0, y0, x1, y1)


def _mat2_inv(a, b, c, d):
    det = a * d - b * c
    if abs(det) < 1e-12:
        raise ZeroDivisionError("affine 退化")
    return (d / det, -b / det, -c / det, a / det)


def _pcache(parsed):
    """每个 parsed 的运行时缓存（蒙版/overlay 等）；随 parsed 一同回收，不影响导出。"""
    c = parsed.get("_tuyang_pcache")
    if c is None:
        c = {}
        parsed["_tuyang_pcache"] = c
    return c


# ── 布面图片摆放（cloth 局部 mm 坐标）───────────────────────────────
# 经纬朝向（2026-12-21 用户口径）：
#   * 图竖＝经向（图上方沿 grain 正方向；grain [0,1] 沿 v、[1,0] 沿 u，取自各版 pieces）；
#   * cover 盖住整块布面（毛样 bbox），按旋转后的实际主轴分配宽/高比例；
#   * 翻转取该布首段「布→页」affine 的行列式奇偶，使首段不镜像；
#     对折/镜像段（如 back）因 affine 奇偶相反自然随布面镜像（真布翻面）。
#   * 默认 4 图的 a/续衽等经 bbox_aff 映射时局部 +v 朝页面向下：按裁片图 grain 正向（y 上）
#     取 −v 为上，保证图在页面上正立；grain [0,1] 且 bbox 局部 v 向下的同理。
def cloth_warp(cloth):
    """经向轴：'u'（横铺条状布，grain [1,0]）或 'v'（纵向布，grain [0,1]）。"""
    return "u" if cloth.get("warp") == "u" else "v"


def _primary_affine(cloth):
    occs = cloth.get("occurrences") or []
    return occs[0]["affine"] if occs else (1.0, 0.0, 0.0, 1.0, 0.0, 0.0)


def warp_top_dir(cloth):
    """图上方在布面局部坐标的单位方向（按裁片图 grain 正向：服装 +y 上 / +x 右）。"""
    if cloth_warp(cloth) == "u":
        return (1.0, 0.0)            # 条状布 +u 沿条长（裁片图 +x）
    d = _primary_affine(cloth)[3]    # py = c*u + d*v + f；d>0 时局部 +v 朝页面向下
    return (0.0, 1.0) if d <= 0.0 else (0.0, -1.0)


def default_placement(cloth, img):
    """按经纬 cover 整块布面：返回 (cu, cv, w_mm, h_mm, rot, flip)。"""
    W, H = float(cloth["w"]), float(cloth["h"])
    iw, ih = img.size
    tx, ty = warp_top_dir(cloth)
    dx, dy = -tx, -ty                 # 图下方在布面坐标里的单位向量
    a, b, c, d, _e, _f = _primary_affine(cloth)
    flip = (a * d - b * c) < 0.0
    if flip:
        # 翻转：图右=(cos r, sin r)，图下=(sin r, -cos r)
        rot = math.atan2(dx, -dy)
    else:
        # 不翻转：图右=(cos r, sin r)，图下=(-sin r, cos r)
        rot = math.atan2(-dx, dy)
    right_along_u = abs(math.cos(rot)) >= abs(math.sin(rot))
    if right_along_u:
        k = max(W / float(iw), H / float(ih))
    else:
        k = max(H / float(iw), W / float(ih))
    return (W / 2.0, H / 2.0, iw * k, ih * k, rot, flip)


def page_to_cloth(occ, px, py):
    a, b, c, d, e, f = occ["affine"]
    ia, ib, ic, id_ = _mat2_inv(a, b, c, d)
    rx, ry = px - e, py - f
    return (ia * rx + ib * ry, ic * rx + id_ * ry)


def cloth_to_page(occ, u, v):
    a, b, c, d, e, f = occ["affine"]
    return (a * u + b * v + e, c * u + d * v + f)


def _img_affine_page_to_px(occ, st, cloth, img, W, H, scale, vbx, vby):
    """页面像素 (x,y) → 图片像素 (ix,iy) 的仿射（用于 PIL transform AFFINE）。"""
    a, b, c, d, e, f = occ["affine"]
    ia, ib, ic, id_ = _mat2_inv(a, b, c, d)
    cu, cv, w_mm, h_mm, rot = st["cu"], st["cv"], st["wmm"], st["hmm"], st["rot"]
    flip = bool(st.get("flip"))
    iw, ih = img.size
    cr, sr = math.cos(rot), math.sin(rot)
    # cloth -> local(rotated back): du = cr*(u-cu) + sr*(v-cv); dv = -sr*(u-cu) + cr*(v-cv)
    # img px = (du/w_mm + .5)*iw ; (dv/h_mm + .5)*ih
    # 先 page(px,py) -> cloth(u,v): u = ia*(px-e) + ib*(py-f); v = ic*(px-e) + id_*(py-f)
    # 再代入；px = vbx + x/scale; py = vby + y/scale
    def chain(px, py):
        u = ia * (px - e) + ib * (py - f)
        v = ic * (px - e) + id_ * (py - f)
        du = cr * (u - cu) + sr * (v - cv)
        dv = -sr * (u - cu) + cr * (v - cv)
        if flip:
            dv = -dv
        return ((du / w_mm + 0.5) * iw, (dv / h_mm + 0.5) * ih)
    # 线性系数直接算：令 page 像素 x,y
    # 用三点求仿射
    p0 = chain(vbx, vby)
    p1 = chain(vbx + 1.0 / scale, vby)
    p2 = chain(vbx, vby + 1.0 / scale)
    m00, m10 = p1[0] - p0[0], p1[1] - p0[1]
    m01, m11 = p2[0] - p0[0], p2[1] - p0[1]
    m02, m12 = p0[0], p0[1]
    return (m00, m01, m02, m10, m11, m12)


def _state_src(st):
    """图片状态的 RGB 源（RGBA 先压白底）；按 img 对象缓存在 state 上，避免每帧重转。"""
    img = st["img"]
    if st.get("_src_img") is img and st.get("_src_rgb") is not None:
        return st["_src_rgb"]
    if img.mode == "RGBA":
        bg = Image.new("RGB", img.size, (255, 255, 255))
        bg.paste(img, mask=img.split()[3])
        src = bg
    elif img.mode == "RGB":
        src = img
    else:
        src = img.convert("RGB")
    st["_src_img"] = img
    st["_src_rgb"] = src
    return src


def paint_image(st, occ, cloth, W, H, scale, vbx, vby, box=None):
    """把布面摆放的图片画到页面（整页或 box=(x0,y0,x1,y1) 裁出的 RGB 图）。"""
    img = st["img"]
    src = _state_src(st)
    coeffs = _img_affine_page_to_px(occ, st, cloth, src, W, H, scale, vbx, vby)
    if box is None:
        # 图样未盖到的区域（旋转/缩小后露出的布面）填白，不能留 PIL 默认的黑
        return src.transform((W, H), Image.AFFINE, coeffs, resample=Image.BILINEAR,
                             fillcolor=(255, 255, 255))
    x0, y0, x1, y1 = box
    bw, bh = int(x1 - x0), int(y1 - y0)
    m00, m01, m02, m10, m11, m12 = coeffs
    sub = (m00, m01, m00 * x0 + m01 * y0 + m02,
           m10, m11, m10 * x0 + m11 * y0 + m12)
    return src.transform((bw, bh), Image.AFFINE, sub, resample=Image.BILINEAR,
                         fillcolor=(255, 255, 255))


# ── 显示口径（2026-12-24 用户改定）：保留黑色实线 ─────────────────────
# 只留「衣身黑实线」：stroke 近黑、没有 stroke-dasharray 的描边 path
# （外露轮廓 / 拼缝 / 领条边 / 襟缘线…）。
# 仍去掉：黑虚线 / 灰线、衣身内文字（内/外襟大字、点位字母、尺寸说明）、
# 点位圆圈、V4C 剪口 ×（MARK_FLAT）、100mm 标尺（SCALE，含唐圆领的无 id 标尺组）。
# 预览 PNG、导出 PNG、导出 SVG 都按此（core.clean_svg_text）。
_TAG_RE = re.compile(r'<!--.*?-->|<![^>]*>|<\?[^>]*?>|</?[A-Za-z][^>]*>', re.S)
_KEEP_TOP_IDS = ("LAYER_TITLE", "LAYER_LEGEND", "LAYER_NOTES")
_TITLE_NEEDLE = "分层图（成衣平铺"
_ATTR_RE = re.compile(r'([\w:-]+)\s*=\s*"([^"]*)"')
_LINE_BLACK_MAX = 0x40          # #1a1a1a / #111111 / #000000 算黑；#6f6f6f、#8a8a8a 不算
_LINE_SKIP_ID_NEEDLES = ("SCALE", "MARK")   # 标尺 / 剪口× 不是衣身线


def _split_top_children(text):
    """把 SVG 顶层子元素按原文字符串切出：返回 (svg 开标签及以前, [(start, end, raw)], </svg>及以后)。"""
    m = re.search(r'<svg\b[^>]*>', text)
    if not m:
        raise ValueError("SVG 没有 <svg>")
    end_svg = text.rfind("</svg>")
    if end_svg < 0:
        raise ValueError("SVG 没有 </svg>")
    head, body, tail = text[:m.end()], text[m.end():end_svg], text[end_svg:]
    children = []
    stack = []
    elem_start = None
    for tm in _TAG_RE.finditer(body):
        tag = tm.group(0)
        if tag.startswith(("<!--", "<!", "<?")):
            continue
        if tag.startswith("</"):
            if stack:
                stack.pop()
                if not stack and elem_start is not None:
                    children.append((elem_start, tm.end(), body[elem_start:tm.end()]))
                    elem_start = None
            continue
        nm = re.match(r'<([A-Za-z][\w:.-]*)', tag)
        name = nm.group(1).lower() if nm else ""
        if not stack:
            elem_start = tm.start()
        if tag.rstrip().endswith("/>"):
            if not stack:
                children.append((tm.start(), tm.end(), tag))
                elem_start = None
        else:
            stack.append(name)
    return head, children, tail


def _elem_id(raw):
    mm = re.match(r'<([A-Za-z][\w:.-]*)\b([^>]*)>', raw, re.S)
    if not mm:
        return "", ""
    im = re.search(r'\bid="([^"]*)"', mm.group(2))
    return mm.group(1).lower(), (im.group(1) if im else "")


def _keep_top(raw, keep_fills=False):
    tag, idv = _elem_id(raw)
    if idv:
        if idv == "LAYER_FILLS":
            return keep_fills
        return idv in _KEEP_TOP_IDS
    if tag == "title" or tag == "rect":   # 文档 title / 白底 rect
        return True
    if tag == "text":
        inner = re.sub(r"<[^>]+>", "", raw)
        if _TITLE_NEEDLE in inner:        # 默认 4 图：与线稿同层的标题文字（只留标题）
            return True
    return False


def _is_black_stroke(c):
    """stroke 颜色是否算黑（hex / black）。"""
    c = (c or "").strip().lower()
    if c == "black":
        return True
    if c.startswith("#"):
        h = c[1:]
        if len(h) == 3:
            h = "".join(ch * 2 for ch in h)
        if len(h) == 6:
            try:
                return max(int(h[i:i + 2], 16) for i in (0, 2, 4)) <= _LINE_BLACK_MAX
            except ValueError:
                return False
    return False


def _d_bbox(d):
    """path d 的数字粗外接框（本仓 layer SVG 用绝对 M/L/C，成对取数即可）。"""
    nums = [float(v) for v in re.findall(r'-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?', d or "")]
    if len(nums) < 2:
        return None
    xs, ys = nums[0::2], nums[1::2]
    return (min(xs), min(ys), max(xs), max(ys))


def _fills_bbox(parsed):
    """所有层填充的合外接框（用来挡掉唐圆领那个没有 id 的 100mm 标尺组）。"""
    xs, ys = [], []
    for ly in parsed.get("layers") or []:
        for path in ly.get("paths") or []:
            for ring in path:
                for pt in ring:
                    if len(pt) >= 2:
                        xs.append(pt[0])
                        ys.append(pt[1])
    if not xs:
        return None
    return (min(xs), min(ys), max(xs), max(ys))


def _bbox_hit(a, b):
    return bool(a and b and a[0] <= b[2] and a[2] >= b[0] and a[1] <= b[3] and a[3] >= b[1])


def _iter_frag_children(body):
    """任意 SVG 片段内的顶层子元素原文（line-art 过滤递归用）。"""
    out = []
    stack = []
    start = None
    for tm in _TAG_RE.finditer(body):
        tag = tm.group(0)
        if tag.startswith(("<!--", "<!", "<?")):
            continue
        if tag.startswith("</"):
            if stack:
                stack.pop()
                if not stack and start is not None:
                    out.append(body[start:tm.end()])
                    start = None
            continue
        if not stack:
            start = tm.start()
        if tag.rstrip().endswith("/>"):
            if not stack:
                out.append(tag)
                start = None
        else:
            nm = re.match(r'<([A-Za-z][\w:.-]*)', tag)
            stack.append(nm.group(1).lower() if nm else "")
    return out




def _poly_points(d):
    nums = re.findall(r'-?\d+(?:\.\d+)?(?:[eE][-+]?\d+)?', d or "")
    return [(float(nums[i]), float(nums[i + 1])) for i in range(0, len(nums) - 1, 2)]


def _seg_cross(p1, p2, q1, q2):
    """线段 p1p2 与 q1q2 的交点 (t, u, x, y)；不相交返回 None。"""
    x1, y1 = p1
    x2, y2 = p2
    x3, y3 = q1
    x4, y4 = q2
    den = (x2 - x1) * (y4 - y3) - (y2 - y1) * (x4 - x3)
    if abs(den) < 1e-12:
        return None
    t = ((x3 - x1) * (y4 - y3) - (y3 - y1) * (x4 - x3)) / den
    u = ((x3 - x1) * (y2 - y1) - (y3 - y1) * (x2 - x1)) / den
    if -1e-9 <= t <= 1 + 1e-9 and -1e-9 <= u <= 1 + 1e-9:
        return (t, u, x1 + (x2 - x1) * t, y1 + (y2 - y1) * t)
    return None


def _path_d_attr(pathraw):
    mm = re.search(r'\bd="([^"]*)"', pathraw)
    return mm.group(1) if mm else ""


def _v_y_group(raw, st):
    """古制 V 领（FSEAM / CENTER 组）→ Y 边缘线（2026-12-24 用户定）。

    古制不显示 V 口两条实线；显示领条内缘的 16 10 虚线，但人不能透视——被上层
    领条遮住的那段不画：内襟领条内缘线只画到与外襟内缘线的交点，外襟内缘线
    一直到底（外襟压内襟）。两条合起来是 Y。组里没有 V 实线返回 None（照旧过滤）。
    """
    open_end = raw.find(">") + 1
    close = raw.rfind("</g>")
    if close < 0:
        return None
    kids = [k for k in _iter_frag_children(raw[open_end:close])
            if k.lstrip().startswith("<path")]
    solid = []
    dashed = []
    for k in kids:
        at = dict(_ATTR_RE.findall(k[:k.find(">") + 1]))
        dash = at.get("stroke-dasharray", st.get("stroke-dasharray") or "").strip().lower()
        pts = _poly_points(at.get("d", ""))
        if not dash or dash == "none":
            solid.append(k)
        elif len(pts) >= 2 and abs(pts[0][0] - pts[-1][0]) > 1e-6:
            dashed.append(k)
    if not solid or len(dashed) != 2:
        return None
    # 起点 x 小的那条是内襟领条内缘（V1: 1149.8→1229.8；外襟: 1250.2→1170.2）
    dashed.sort(key=lambda k: _poly_points(_path_d_attr(k))[0][0])
    inner_k, outer_k = dashed
    ipts = _poly_points(_path_d_attr(inner_k))
    opts = _poly_points(_path_d_attr(outer_k))
    cut = None
    for i in range(len(ipts) - 1):
        for j in range(len(opts) - 1):
            c = _seg_cross(ipts[i], ipts[i + 1], opts[j], opts[j + 1])
            if c:
                cut = (i, c[2], c[3])
                break
        if cut:
            break
    if cut is None:
        return None
    i, ix, iy = cut
    kept = ipts[:i + 1] + [(ix, iy)]
    newd = "M " + " L ".join("%.2f %.2f" % p for p in kept)
    inner_new = re.sub(r'\bd="[^"]*"', 'd="%s"' % newd, inner_k, count=1)
    return raw[:open_end] + "\n" + inner_new + "\n" + outer_k + "\n</g>"


def _line_art_fragment(raw, inherited=None, bbox=None):
    """一个顶层子元素 → 只留衣身黑实线的过滤后原文；不留返回 None。"""
    m = re.match(r'<([A-Za-z][\w:.-]*)\b([^>]*)>', raw, re.S)
    if not m:
        return None
    name = m.group(1).lower()
    if name not in ("g", "path", "line", "polyline", "polygon"):
        return None
    at = dict(_ATTR_RE.findall(m.group(0)))
    st = dict(inherited or {})
    for k in ("stroke", "stroke-dasharray"):
        if k in at:
            st[k] = at[k]
    idv = at.get("id", "")
    if idv and any(n in idv.upper() for n in _LINE_SKIP_ID_NEEDLES):
        return None
    if name == "g":
        if idv == "NECKCUT_FLAT":
            # V4C 的 V 形斜缝＝原生前片↔续衽的拼缝（灰虚线），原样保留（用户 2026-12-24 定）
            return raw
        if idv in ("FSEAM", "CENTER"):
            yy = _v_y_group(raw, st)
            if yy is not None:
                return yy
        close = raw.rfind("</g>")
        if close < 0:
            return None
        kept = []
        for child in _iter_frag_children(raw[m.end():close]):
            f = _line_art_fragment(child, st, bbox)
            if f:
                kept.append(f)
        if not kept:
            return None
        return raw[:m.end()] + "\n" + "\n".join(kept) + "\n</g>"
    if not _is_black_stroke(st.get("stroke")):
        return None
    dash = (st.get("stroke-dasharray") or "").strip().lower()
    if dash and dash != "none":
        return None
    d = at.get("d")
    if d is not None and bbox is not None and not _bbox_hit(_d_bbox(d), bbox):
        return None
    return raw




def _layer_rings(ly):
    rings = []
    for path in ly.get("paths") or []:
        for ring in path:
            rings.append(ring)
    return rings


def _pt_seg_dist2(px, py, ax, ay, bx, by):
    dx, dy = bx - ax, by - ay
    if dx == 0 and dy == 0:
        return (px - ax) ** 2 + (py - ay) ** 2
    t = ((px - ax) * dx + (py - ay) * dy) / (dx * dx + dy * dy)
    if t < 0.0:
        t = 0.0
    elif t > 1.0:
        t = 1.0
    qx, qy = ax + dx * t, ay + dy * t
    return (px - qx) ** 2 + (py - qy) ** 2


def _xuren_seam_d(parsed):
    """默认系列里「原生前片 ↔ 续衽」的拼缝（中缝/斜缝）＝两层多边形的共享边界。

    用户口径（2026-12-24）：中缝/斜缝的定义就是原生前片与续衽的拼缝，按定义算，不看标注文字。
    有续衽的 3 个（明制高交领 / 唐圆领 / 竖领浅交襟）从层几何求边界交集；无续衽的返回 ""。
    """
    c = _pcache(parsed)
    if "xuren_seam_d" in c:
        return c["xuren_seam_d"]
    if 'id="NECKCUT_FLAT"' in (parsed.get("text") or ""):
        c["xuren_seam_d"] = ""      # V4C：这两条拼缝线已是 NECKCUT_FLAT 黑/灰虚线，不重复画
        return ""
    layers = {ly["key"]: ly for ly in parsed.get("layers") or []}
    segs = []
    seen = set()
    eps2 = 0.25 ** 2
    for a, b in (("inner", "inner_xuren"), ("outer", "outer_xuren")):
        la, lb = layers.get(a), layers.get(b)
        if not la or not lb:
            continue
        ra, rb = _layer_rings(la), _layer_rings(lb)
        bsegs = []
        for ring in rb:
            for i in range(len(ring)):
                bsegs.append((ring[i], ring[(i + 1) % len(ring)]))
        for ring in ra:
            for i in range(len(ring)):
                p = ring[i]
                q = ring[(i + 1) % len(ring)]
                mx, my = (p[0] + q[0]) / 2.0, (p[1] + q[1]) / 2.0
                hit = False
                for s0, s1 in bsegs:
                    if _pt_seg_dist2(mx, my, s0[0], s0[1], s1[0], s1[1]) <= eps2:
                        hit = True
                        break
                if hit:
                    k = (round(p[0], 2), round(p[1], 2), round(q[0], 2), round(q[1], 2))
                    k2 = (k[2], k[3], k[0], k[1])
                    if k in seen or k2 in seen:
                        continue
                    seen.add(k)
                    segs.append("M %.2f %.2f L %.2f %.2f" % (p[0], p[1], q[0], q[1]))
    d = " ".join(segs)
    c["xuren_seam_d"] = d
    return d


def _xuren_seam_svg(parsed):
    d = _xuren_seam_d(parsed)
    if not d:
        return ""
    return ('<g id="TUYANG_XUREN_SEAM" stroke="#1a1a1a" stroke-width="1.8" fill="none" '
            'stroke-linecap="round" stroke-dasharray="16 10"><path d="%s"/></g>' % d)


def clean_svg_text(parsed, keep_fills=False, fills_replacement=None):
    """显示口径过滤：标题/图例/说明 ＋ 衣身黑实线 [+ 层填充或替换块]；文字仍全去。"""
    head, children, tail = _split_top_children(parsed["text"])
    line_bbox = _fills_bbox(parsed)
    parts = [head]
    for _, _, raw in children:
        tag, idv = _elem_id(raw)
        if idv == "LAYER_FILLS":
            if fills_replacement is not None:
                parts.append("\n" + fills_replacement + "\n")
            elif keep_fills:
                parts.append("\n" + raw + "\n")
            continue
        if _keep_top(raw, keep_fills=keep_fills):
            parts.append("\n" + raw + "\n")
            continue
        line = _line_art_fragment(raw, None, line_bbox)
        if line:
            parts.append("\n" + line + "\n")
    seam = _xuren_seam_svg(parsed)
    if seam:
        parts.append("\n" + seam + "\n")
    parts.append(tail)
    return "".join(parts)


def nofill_svg(parsed):
    """overlay 用：标题/图例/说明 ＋ 衣身黑实线（白底 overlay），不含填充。"""
    return clean_svg_text(parsed, keep_fills=False)


def edge_render_svg(svg_text, out_png, W, H, bg="FFFFFFFF"):
    """用 Edge 无头把 SVG 渲成 PNG（W×H），再按目标尺寸重采样（同 preview.py 口径）。"""
    if not os.path.exists(EDGE):
        raise FileNotFoundError("找不到 Edge：%s" % EDGE)
    src = re.sub(r"<\?xml.*?\?>", "", svg_text, flags=re.S).strip()
    vb = re.search(r'viewBox="\s*(-?[\d.]+)\s+(-?[\d.]+)\s+([\d.]+)\s+([\d.]+)\s*"', src)
    if vb and "width=" in src:
        src = re.sub(r'\swidth="[\d.]+mm"\s+height="[\d.]+mm"',
                     ' width="%d" height="%d"' % (W, H), src, count=1)
    tmp = os.path.join(tempfile.gettempdir(), "_tuyang_%d_%s.html" % (os.getpid(), uuid.uuid4().hex[:8]))
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write('<!doctype html><meta charset="utf-8">'
                 '<style>html,body{margin:0;padding:0;background:#fff}svg{display:block}</style>' + src)
    tmp_png = "%s.%d.tmp.png" % (out_png, os.getpid())
    # 2026-12-24：共用 user-data-dir 会被残留的 Edge 进程占用——Edge 立刻 exit 0 但不出截图
    # （Image.open 报 FileNotFoundError）。改成每进程一个 profile，并在没截图时重试。
    prof = os.path.join(tempfile.gettempdir(), "tuyang_edge_profile_%d" % os.getpid())
    with _EDGE_LOCK:
        cp = None
        for _attempt in range(3):
            cp = subprocess.run([EDGE, "--headless=new", "--disable-gpu", "--hide-scrollbars",
                                 "--user-data-dir=" + prof, "--default-background-color=" + bg,
                                 "--screenshot=" + os.path.abspath(tmp_png),
                                 "--window-size=%d,%d" % (W, H), "file:///" + tmp.replace("\\", "/")],
                                check=False, capture_output=True, timeout=180, **_hidden_kw())
            if os.path.exists(tmp_png):
                break
            time.sleep(0.5)
        if not os.path.exists(tmp_png):
            raise RuntimeError("Edge 无头没有产出截图（rc=%r）：%s" % (
                getattr(cp, "returncode", None),
                (getattr(cp, "stderr", b"") or b"")[-300:]))
    try:
        os.remove(tmp)
    except OSError:
        pass
    with Image.open(tmp_png) as im0:
        im = im0.convert("RGB")
        if im.size != (W, H):
            im = im.resize((W, H), Image.LANCZOS)
    os.replace(tmp_png, out_png)
    return out_png


def cache_dir():
    d = os.path.join(tempfile.gettempdir(), "tuyang_cache")
    os.makedirs(d, exist_ok=True)
    return d


def _overlay_info(mode_key, parsed, W, H):
    c = _pcache(parsed)
    svg, h = c.get("overlay_svg"), c.get("overlay_hash")
    if svg is None or h is None:
        svg = nofill_svg(parsed)
        h = hashlib.sha1(svg.encode("utf-8")).hexdigest()[:12]
        c["overlay_svg"], c["overlay_hash"] = svg, h
    path = os.path.join(cache_dir(), "%s_%s_%dx%d.png" % (mode_key, h, W, H))
    return svg, h, path


def overlay_png(mode_key, parsed, W, H):
    """线稿/标注 overlay（白底）PNG 路径；没缓存就现渲。缓存键带内容 hash（旋钮重算后自动失效）。"""
    svg, _h, path = _overlay_info(mode_key, parsed, W, H)
    if os.path.exists(path):
        return path
    edge_render_svg(svg, path, W, H)
    return path


def _find_larger_overlay(mode_key, parsed, W, H):
    """缓存目录里找同 mode_key+内容 hash、尺寸 ≥ W×H 的最小 overlay；没有返回 None。"""
    _svg, h, exact_path = _overlay_info(mode_key, parsed, W, H)
    if os.path.exists(exact_path):
        return exact_path
    best = None
    prefix = "%s_%s_" % (mode_key, h)
    d = cache_dir()
    try:
        names = os.listdir(d)
    except OSError:
        names = []
    for fn in names:
        if not (fn.startswith(prefix) and fn.endswith(".png")):
            continue
        mm = re.search(r"_(\d+)x(\d+)\.png$", fn)
        if not mm:
            continue
        w2, h2 = int(mm.group(1)), int(mm.group(2))
        if w2 >= W and h2 >= H:
            area = w2 * h2
            if best is None or area < best[0]:
                best = (area, os.path.join(d, fn))
    return best[1] if best else None


def overlay_status(mode_key, parsed, W, H, reuse_larger=False):
    """overlay 可用性：('exact'|'larger'|'none', 路径或精确目标路径, cleaned_svg)。

    供 GUI 决定：有精确缓存→直接合成；只有更大缓存→临时帧缩用；都没有→先不叠 overlay，
    后台线程调 edge_render_svg 渲精确缓存，完成后主线程再合成（输出与同步渲染完全一致）。
    """
    svg, _h, exact_path = _overlay_info(mode_key, parsed, W, H)
    if os.path.exists(exact_path):
        return "exact", exact_path, svg
    if reuse_larger:
        p = _find_larger_overlay(mode_key, parsed, W, H)
        if p:
            return "larger", p, svg
    return "none", exact_path, svg


def _overlay_im(mode_key, parsed, W, H, reuse_larger=False):
    """当前分辨率 W×H 的 overlay RGB 图（按 parsed 缓存在内存）。

    reuse_larger=True（仅拖动/缩放的临时帧）：若当前精确分辨率还没渲过，但已有更大的 overlay
    缓存（例如预览帧），就拿来 LANCZOS 缩到 W×H，避免临时帧触发一次 Edge 无头渲染卡顿。
    精确调用（导出/静止帧）永远走 exact 缓存，保证输出不变。
    """
    c = _pcache(parsed)
    exact_key = (W, H, 0)
    mem = c.setdefault("overlay_im", {})
    img = mem.get(exact_key)
    if img is not None:
        return img
    svg, h, exact_path = _overlay_info(mode_key, parsed, W, H)
    if reuse_larger and not os.path.exists(exact_path):
        larger = _find_larger_overlay(mode_key, parsed, W, H)
        if larger is not None:
            key = (W, H, 1)
            img = mem.get(key)
            if img is not None:
                return img
            with Image.open(larger) as ov:
                img = ov.convert("RGB")
            if img.size != (W, H):
                img = img.resize((W, H), Image.LANCZOS)
            mem[key] = img
            return img
    path = exact_path if os.path.exists(exact_path) else overlay_png(mode_key, parsed, W, H)
    with Image.open(path) as ov:
        img = ov.convert("RGB")
    if img.size != (W, H):
        img = img.resize((W, H), Image.LANCZOS)
    mem[exact_key] = img
    return img


def _mask_bundle(parsed, W, H, scale, vbx, vby):
    """同一 parsed＋同一分辨率的蒙版缓存（层蒙版 / 布轮廓投影蒙版），LRU 最多 3 档分辨率。"""
    c = _pcache(parsed)
    key = (W, H, scale, vbx, vby)
    bundles = c.setdefault("bundles", {})
    b = bundles.get(key)
    if b is not None:
        return b
    b = {"layer": {}, "comb": {}, "paint": {}}
    bundles[key] = b
    order = c.setdefault("bundle_order", [])
    order.append(key)
    while len(order) > 3:
        old = order.pop(0)
        bundles.pop(old, None)
    return b


def svg_to_png(svg_path, out_png, W, H):
    """把磁盘上的 SVG 文件渲成 PNG（贴图用 SVG 读入）。"""
    with open(svg_path, "r", encoding="utf-8") as fh:
        svg_text = fh.read()
    return edge_render_svg(svg_text, out_png, W, H)


# ── 合成（预览 / PNG 导出共用）───────────────────────────────────────
def _overlay_bands(img):
    """overlay 里含非白像素的连续 y 条带（全白行 multiply 恒等，可跳过）。"""
    W, H = img.size
    rb = W * 3
    white = b"\xff" * rb
    data = img.tobytes()
    bands = []
    start = None
    for y in range(H):
        nonwhite = data[y * rb:(y + 1) * rb] != white
        if nonwhite:
            if start is None:
                start = y
        elif start is not None:
            if bands and start - bands[-1][1] <= 16:
                bands[-1] = (bands[-1][0], y)
            else:
                bands.append((start, y))
            start = None
    if start is not None:
        if bands and start - bands[-1][1] <= 16:
            bands[-1] = (bands[-1][0], H)
        else:
            bands.append((start, H))
    return bands


def _apply_overlay(canvas, mode_key, parsed, W, H, reuse_larger):
    """overlay 与 canvas 相乘（白底）：只在非白条带上 multiply，逐像素等价于整页 multiply。"""
    ovr = _overlay_im(mode_key, parsed, W, H, reuse_larger=reuse_larger)
    bands = ovr.info.get("tuyang_bands")
    if bands is None:
        bands = _overlay_bands(ovr)
        ovr.info["tuyang_bands"] = bands
    if not bands:
        return canvas
    if len(bands) == 1 and bands[0][0] == 0 and bands[0][1] == H:
        return ImageChops.multiply(canvas, ovr)
    for y0, y1 in bands:
        box = (0, y0, W, y1)
        canvas.paste(ImageChops.multiply(canvas.crop(box), ovr.crop(box)), (0, y0))
    return canvas


def _layer_map(parsed):
    c = _pcache(parsed)
    lm = c.get("layer_map")
    if lm is None:
        lm = {ly["key"]: ly for ly in parsed["layers"]}
        c["layer_map"] = lm
    return lm


def _mode_index(parsed, mode):
    """mode 的 occurrence 索引（按原布序/occ 序）：layer→[...]、cloth id→[...]。

    全 compose 与脏区 compose 共用；建一次后每帧按层 O(1) 取，不再扫 层×布×occ。
    """
    c = _pcache(parsed)
    ent = c.get("mode_index")
    if ent is not None and ent[0] is mode:
        return ent[1]
    by_layer, by_cloth = {}, {}
    for cloth in mode["cloths"]:
        for oi, occ in enumerate(cloth["occurrences"]):
            item = (cloth, oi, occ)
            by_layer.setdefault(occ["layer"], []).append(item)
            by_cloth.setdefault(cloth["id"], []).append(item)
    idx = (by_layer, by_cloth)
    c["mode_index"] = (mode, idx)
    return idx


def _ensure_layer_mask(lmasks, ly, W, H, scale, vbx, vby):
    """取（或建）层的 (bbox, 裁切蒙版)；全 compose 与局部 compose 共用同一份。"""
    lent = lmasks.get(ly["key"])
    if lent is None:
        full = layer_mask(ly, W, H, scale, vbx, vby)
        lbb = full.getbbox()
        lent = (lbb, full.crop(lbb)) if lbb else (None, None)
        lmasks[ly["key"]] = lent
    return lent


def _combo_mask(bundle, cloth, oi, occ, lbb, lmask, W, H, scale, vbx, vby):
    """布轮廓 ∩ 层蒙版（裁到交叠 bbox）的缓存；全/局部 compose 共用。"""
    combos = bundle["comb"]
    okey = (occ["layer"], cloth["id"], oi)
    got = combos.get(okey)
    if got is None:
        om, obb = occ_mask_crop(cloth["outline"], occ["affine"], W, H, scale, vbx, vby)
        got = (None, None)
        if om is not None:
            ix0 = max(obb[0], lbb[0])
            iy0 = max(obb[1], lbb[1])
            ix1 = min(obb[2], lbb[2])
            iy1 = min(obb[3], lbb[3])
            if ix1 > ix0 and iy1 > iy0:
                oc = om.crop((ix0 - obb[0], iy0 - obb[1], ix1 - obb[0], iy1 - obb[1]))
                lc = lmask.crop((ix0 - lbb[0], iy0 - lbb[1], ix1 - lbb[0], iy1 - lbb[1]))
                m = ImageChops.darker(lc, oc)
                mb = m.getbbox()
                if mb:
                    got = (m.crop(mb), (ix0 + mb[0], iy0 + mb[1], ix0 + mb[2], iy0 + mb[3]))
        combos[okey] = got
    return got


def _paint_for(paints, cid, oi, st, occ, cloth, W, H, scale, vbx, vby, mbb):
    """图片布在 mbb 的投影（按图片状态签名缓存；拖动时只重算当前布）。"""
    sig = (st.get("img"), st.get("cu"), st.get("cv"), st.get("wmm"), st.get("hmm"),
           st.get("rot"), bool(st.get("flip")))
    pkey = (cid, oi)
    cp = paints.get(pkey)
    if cp is not None and cp[0] == sig and cp[2] == mbb:
        return cp[1]
    paint = paint_image(st, occ, cloth, W, H, scale, vbx, vby, box=mbb)
    paints[pkey] = (sig, paint, mbb)
    return paint


def cloth_dirty_box(parsed, mode, cloth_id, scale):
    """一块布状态改动时受影响区域的并集 bbox（页面像素）；不可见返回 None。

    布轮廓∩层蒙版只由几何决定、与图片状态无关：移/转/缩/换图/清除，受影响范围都是它，
    所以不用维护新旧两份 bbox。O(该布 occurrence 数)，不扫别的布/层。
    """
    W = max(1, int(round(parsed["vbw"] * scale)))
    H = max(1, int(round(parsed["vbh"] * scale)))
    vbx, vby = parsed["vbx"], parsed["vby"]
    bundle = _mask_bundle(parsed, W, H, scale, vbx, vby)
    _by_layer, by_cloth = _mode_index(parsed, mode)
    items = by_cloth.get(cloth_id)
    if not items:
        return None
    lmap = _layer_map(parsed)
    lmasks = bundle["layer"]
    x0 = y0 = 10 ** 9
    x1 = y1 = -1
    for cloth, oi, occ in items:
        ly = lmap.get(occ["layer"])
        if ly is None:
            continue
        lbb, lmask = _ensure_layer_mask(lmasks, ly, W, H, scale, vbx, vby)
        if not lbb:
            continue
        _mc, mbb = _combo_mask(bundle, cloth, oi, occ, lbb, lmask, W, H, scale, vbx, vby)
        if not mbb:
            continue
        if mbb[0] < x0: x0 = mbb[0]
        if mbb[1] < y0: y0 = mbb[1]
        if mbb[2] > x1: x1 = mbb[2]
        if mbb[3] > y1: y1 = mbb[3]
    if x1 < x0:
        return None
    return (x0, y0, x1, y1)


def compose_region(mode_key, parsed, mode, cloth_states, scale, box,
                   overlay=True, overlay_reuse=False):
    """只重算 box=(x0,y0,x1,y1) 内的像素（与 compose 同层序/同布序/同蒙版，逐像素一致）。

    每层 tile 只建 box∩层 bbox 这么大，只碰该层里与 box 相交的 occurrence（_mode_index）。
    这是「脏区增量」的 core 半边：GUI 只把返回的小图贴回当前帧＋PhotoImage 的同一块。
    """
    W = max(1, int(round(parsed["vbw"] * scale)))
    H = max(1, int(round(parsed["vbh"] * scale)))
    x0 = max(0, int(box[0])); y0 = max(0, int(box[1]))
    x1 = min(W, int(box[2])); y1 = min(H, int(box[3]))
    if x1 <= x0 or y1 <= y0:
        return Image.new("RGB", (0, 0))
    vbx, vby = parsed["vbx"], parsed["vby"]
    bundle = _mask_bundle(parsed, W, H, scale, vbx, vby)
    lmasks = bundle["layer"]
    by_layer, _by_cloth = _mode_index(parsed, mode)
    canvas = Image.new("RGB", (x1 - x0, y1 - y0), (255, 255, 255))
    for ly in parsed["layers"]:
        lk = ly["key"]
        lbb, lmask = _ensure_layer_mask(lmasks, ly, W, H, scale, vbx, vby)
        if not lbb:
            continue
        ix0 = max(x0, lbb[0]); iy0 = max(y0, lbb[1])
        ix1 = min(x1, lbb[2]); iy1 = min(y1, lbb[3])
        if ix1 <= ix0 or iy1 <= iy0:
            continue
        tile = Image.new("RGB", (ix1 - ix0, iy1 - iy0), hex2rgb(ly["color"]))
        for cloth, oi, occ in by_layer.get(lk, ()):
            st = cloth_states.get(cloth["id"])
            if not st:
                continue
            has_img = st.get("img") is not None
            has_col = bool(st.get("color"))
            if not has_img and not has_col:
                continue
            mc, mbb = _combo_mask(bundle, cloth, oi, occ, lbb, lmask, W, H, scale, vbx, vby)
            if not mbb:
                continue
            jx0 = max(ix0, mbb[0]); jy0 = max(iy0, mbb[1])
            jx1 = min(ix1, mbb[2]); jy1 = min(iy1, mbb[3])
            if jx1 <= jx0 or jy1 <= jy0:
                continue
            if jx0 == mbb[0] and jy0 == mbb[1] and jx1 == mbb[2] and jy1 == mbb[3]:
                m = mc
            else:
                m = mc.crop((jx0 - mbb[0], jy0 - mbb[1], jx1 - mbb[0], jy1 - mbb[1]))
            if has_img:
                paint = _paint_for(bundle["paint"], cloth["id"], oi, st, occ, cloth,
                                   W, H, scale, vbx, vby, mbb)
                if m is mc:
                    p = paint
                else:
                    p = paint.crop((jx0 - mbb[0], jy0 - mbb[1], jx1 - mbb[0], jy1 - mbb[1]))
                tile.paste(p, (jx0 - ix0, jy0 - iy0), m)
            elif has_col:
                tile.paste(hex2rgb(st["color"]),
                           (jx0 - ix0, jy0 - iy0, jx1 - ix0, jy1 - iy0), m)
        if ix0 == lbb[0] and iy0 == lbb[1] and ix1 == lbb[2] and iy1 == lbb[3]:
            lm = lmask
        else:
            lm = lmask.crop((ix0 - lbb[0], iy0 - lbb[1], ix1 - lbb[0], iy1 - lbb[1]))
        canvas.paste(tile, (ix0 - x0, iy0 - y0), lm)
    if overlay:
        ovr = _overlay_im(mode_key, parsed, W, H, reuse_larger=overlay_reuse)
        canvas = ImageChops.multiply(canvas, ovr.crop((x0, y0, x1, y1)))
    return canvas

def compose(mode_key, parsed, mode, cloth_states, scale, overlay=True, overlay_reuse=False):
    """按 层序 bottom→top、层内按布 合成整张页面图（PIL RGB）。

    性能口径（2026-12-21）：层蒙版/布轮廓蒙版按分辨率缓存；每层只在其外接框 tile 上合成；
    每块布的图片只 transform 到其蒙版外接框；overlay 内存缓存（临时帧可复用更大分辨率缩图）。
    输出与旧实现逐像素一致（见 selftest 哈希回归）。
    """
    W = max(1, int(round(parsed["vbw"] * scale)))
    H = max(1, int(round(parsed["vbh"] * scale)))
    vbx, vby = parsed["vbx"], parsed["vby"]
    bundle = _mask_bundle(parsed, W, H, scale, vbx, vby)
    lmasks = bundle["layer"]
    by_layer, _by_cloth = _mode_index(parsed, mode)
    canvas = Image.new("RGB", (W, H), (255, 255, 255))
    for ly in parsed["layers"]:
        lk = ly["key"]
        lbb, lmask = _ensure_layer_mask(lmasks, ly, W, H, scale, vbx, vby)
        if not lbb:
            continue
        lx0, ly0, lx1, ly1 = lbb
        tile = Image.new("RGB", (lx1 - lx0, ly1 - ly0), hex2rgb(ly["color"]))
        for cloth, oi, occ in by_layer.get(lk, ()):
            st = cloth_states.get(cloth["id"])
            if not st:
                continue
            has_img = st.get("img") is not None
            has_col = bool(st.get("color"))
            if not has_img and not has_col:
                continue
            mc, mbb = _combo_mask(bundle, cloth, oi, occ, lbb, lmask,
                                  W, H, scale, vbx, vby)
            if not mbb:
                continue
            mx0, my0, mx1, my1 = mbb
            dx, dy = mx0 - lx0, my0 - ly0
            if has_img:
                paint = _paint_for(bundle["paint"], cloth["id"], oi, st, occ, cloth,
                                   W, H, scale, vbx, vby, mbb)
                tile.paste(paint, (dx, dy), mc)
            elif has_col:
                tile.paste(hex2rgb(st["color"]),
                           (dx, dy, dx + (mx1 - mx0), dy + (my1 - my0)), mc)
        canvas.paste(tile, (lx0, ly0), lmask)
    if overlay:
        canvas = _apply_overlay(canvas, mode_key, parsed, W, H, overlay_reuse)
    return canvas


# ── SVG 导出 ─────────────────────────────────────────────────────────
def img_data_uri(pil_img):
    buf = io.BytesIO()
    if pil_img.mode not in ("RGB", "RGBA"):
        pil_img = pil_img.convert("RGBA" if "transparency" in pil_img.info else "RGB")
    pil_img.save(buf, format="PNG")
    return "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode("ascii")


def outline_path_d(outline, affine):
    a, b, c, d, e, f = affine
    rings = outline
    if rings and isinstance(rings[0][0], (int, float)):
        rings = [rings]
    parts = []
    for ring in rings:
        pts = ["%.2f %.2f" % (a * u + b * v + e, c * u + d * v + f) for u, v in ring]
        if pts:
            parts.append("M " + " L ".join(pts) + " Z")
    return " ".join(parts)


def export_svg(mode_key, parsed, mode, cloth_states):
    """按显示口径导出 SVG：标题/图例/说明 ＋ 衣身黑实线；LAYER_FILLS 换成按布填充。"""
    s, e = parsed["fills_span"]
    defs, groups = [], []
    for ly in parsed["layers"]:
        clip = "".join('<path d="%s" clip-rule="evenodd"/>' % d for d in ly["ds"])
        defs.append('<clipPath id="tuyang_clip_%s">%s</clipPath>' % (ly["key"], clip))
        items = []
        for cloth in mode["cloths"]:
            st = cloth_states.get(cloth["id"])
            if not st:
                continue
            for occ in cloth["occurrences"]:
                if occ["layer"] != ly["key"]:
                    continue
                aa, bb, cc, dd, ee, ff = occ["affine"]
                if st.get("img") is not None:
                    cu, cv, wmm, hmm, rot = st["cu"], st["cv"], st["wmm"], st["hmm"], st["rot"]
                    tr = "matrix(%.6f %.6f %.6f %.6f %.4f %.4f)" % (aa, bb, cc, dd, ee, ff)
                    if st.get("flip"):
                        inner = ("translate(%.4f %.4f) rotate(%.5f) scale(1 -1) "
                                 "translate(%.4f %.4f)") % (
                            cu, cv, math.degrees(rot), -wmm / 2.0, -hmm / 2.0)
                    else:
                        inner = "translate(%.4f %.4f) rotate(%.5f) translate(%.4f %.4f)" % (
                            cu, cv, math.degrees(rot), -wmm / 2.0, -hmm / 2.0)
                    items.append('<image x="0" y="0" width="%.4f" height="%.4f" '
                                 'preserveAspectRatio="none" href="%s" transform="%s %s"/>'
                                 % (wmm, hmm, img_data_uri(st["img"]), tr, inner))
                elif st.get("color"):
                    items.append('<path d="%s" fill="%s" fill-rule="evenodd"/>'
                                 % (outline_path_d(cloth["outline"], occ["affine"]), st["color"]))
        groups.append('  <g clip-path="url(#tuyang_clip_%s)">\n    %s\n  </g>'
                      % (ly["key"], "\n    ".join(items)))
    new_block = ('<g id="TUYANG_FILLS" stroke="none">\n  <defs>%s</defs>\n%s\n</g>'
                 % ("".join(defs), "\n".join(groups)))
    return clean_svg_text(parsed, fills_replacement=new_block)
