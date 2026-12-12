# -*- coding: utf-8 -*-
"""裁片图排版 + SVG/pieces.json 输出（只用标准库）—— **全仓唯一实现**（T1-1）。

各子程序目录下的 `pattern/sheet.py` 现在只是三行垫片（把本模块整体顶替成
`sheet`），所以 `import sheet` / `sheet.write_sheet(...)` / `sheet.GAP = 420`
三种老写法全部继续有效，但实现只有这一份。

图层：OUTLINE=毛样实线、NET=净样虚线、MARK=对折点划线。不 import geo，片表由调用方给。

T1 起的两处行为变化：
  · 画布**按内容算**（宽高都来自实际排布），不再恒等于 MAXW+2·MARGIN；
  · `sample()` 降级为近似用途，出图用的离散化统一走 `flatten_cmds()` 的弦高容差。
"""
import json
import math
import os


GAP = 200.0
MARGIN = 420.0
MAXW = 2400.0          # 行宽上限（超过就换行）
MIN_W = 1800.0         # 画布内容宽的下限（再窄图签放不下）
TITLE_H = 520.0

INK = "#1a1a1a"
RED = "#c0392b"
BLUE = "#1f5fa8"
GRAY = "#8a8a8a"
GREEN = "#1e7a4a"


def sample(cmds, n=24):
    pts, cur = [], (0.0, 0.0)
    for c in cmds:
        k = c[0]
        if k == "M":
            cur = tuple(c[1]); pts.append(cur)
        elif k == "L":
            cur = tuple(c[1]); pts.append(cur)
        elif k == "C":
            p0, p1, p2, p3 = cur, tuple(c[1]), tuple(c[2]), tuple(c[3])
            for i in range(1, n + 1):
                t = i / n; mt = 1 - t
                pts.append((mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0] + 3 * mt * t * t * p2[0] + t ** 3 * p3[0],
                            mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1] + 3 * mt * t * t * p2[1] + t ** 3 * p3[1]))
            cur = p3
        elif k == "Q":
            p0, c1, p2 = cur, tuple(c[1]), tuple(c[2])
            for i in range(1, n + 1):
                t = i / n; mt = 1 - t
                pts.append((mt * mt * p0[0] + 2 * mt * t * c1[0] + t * t * p2[0],
                            mt * mt * p0[1] + 2 * mt * t * c1[1] + t * t * p2[1]))
            cur = p2
    return pts


# ── 唯一「出图用」几何离散化入口（T1-3）────────────────────────────
def _pt_seg_dist(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    if L2 < 1e-18:
        return math.dist(p, a)
    t = ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2
    t = 0.0 if t < 0.0 else (1.0 if t > 1.0 else t)
    return math.dist(p, (a[0] + t * dx, a[1] + t * dy))


def flatten_cmds(cmds, step=6.0, max_n=192):
    """cmds → [(p0, p1, 点列, 段类型)] —— **全仓唯一用于出图的离散化入口**（T1-3）。

    语义与改造前逐字一致（按弦长约 step 毫米等距取点、每段上限 max_n），
    只是不再散落在 sheet/seam/geo 各自的私有 helper 里。
    sample() 降级为近似用途（bbox／布纹／面积交叉验算）。

    注：这里**故意没有**改成「按弦高容差自适应」。实测那样会在
    「切线相接但缝份不同（10→20）」的接点触发 seam 里既有的平行分支，
    把 10mm 缝份台阶暴露成可见缺口；先保几何、后改离散口径。
    """
    out, cur, start = [], None, None
    for c in cmds:
        k = c[0]
        if k == "M":
            cur = tuple(c[1])
            if start is None:
                start = cur
        elif k == "L":
            nxt = tuple(c[1])
            if math.dist(cur, nxt) > 1e-9:
                out.append((cur, nxt, [cur, nxt], "L"))
            cur = nxt
        elif k in ("C", "Q"):
            if k == "C":
                p1, p2, p3 = tuple(c[1]), tuple(c[2]), tuple(c[3])
            else:                                   # Q → 等价三次贝塞尔
                q1, p3 = tuple(c[1]), tuple(c[2])
                p1 = (cur[0] + 2.0 / 3.0 * (q1[0] - cur[0]),
                      cur[1] + 2.0 / 3.0 * (q1[1] - cur[1]))
                p2 = (p3[0] + 2.0 / 3.0 * (q1[0] - p3[0]),
                      p3[1] + 2.0 / 3.0 * (q1[1] - p3[1]))
            rough = math.dist(cur, p1) + math.dist(p1, p2) + math.dist(p2, p3)
            n = max(8, min(max_n, int(math.ceil(rough / step))))
            pts = [cur]
            for i in range(1, n + 1):
                t = i / float(n)
                mt = 1.0 - t
                pts.append((mt ** 3 * cur[0] + 3 * mt * mt * t * p1[0]
                            + 3 * mt * t * t * p2[0] + t ** 3 * p3[0],
                            mt ** 3 * cur[1] + 3 * mt * mt * t * p1[1]
                            + 3 * mt * t * t * p2[1] + t ** 3 * p3[1]))
            out.append((cur, p3, pts, k))
            cur = p3
        elif k == "Z":
            if cur is not None and start is not None and math.dist(cur, start) > 1e-6:
                out.append((cur, start, [cur, start], "L"))
            cur = start
    return out


def simplify(pts, eps=0.02):
    """Douglas–Peucker：删点后保证**任一点偏离新折线 ≤ eps 毫米**。

    只用于把已经算好的折线（毛样）写短，形状误差有严格上界。
    """
    n = len(pts)
    if n < 3:
        return list(pts)
    keep = [False] * n
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        i, j = stack.pop()
        if j <= i + 1:
            continue
        a, b = pts[i], pts[j]
        dmax, idx = 0.0, -1
        for k in range(i + 1, j):
            dd = _pt_seg_dist(pts[k], a, b)
            if dd > dmax:
                dmax, idx = dd, k
        if dmax > eps and idx > 0:
            keep[idx] = True
            stack.append((i, idx))
            stack.append((idx, j))
    return [p for p, kk in zip(pts, keep) if kk]


def real_bbox(cmds):
    pts = sample(cmds)
    xs = [p[0] for p in pts]; ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def path_d(cmds, ox, oy):
    """服装坐标（y 向上）→ 页面坐标（y 向下）"""
    out = []
    for c in cmds:
        k = c[0]
        if k == "Z":
            out.append("Z"); continue
        if k == "M":
            out.append("M %.1f %.1f" % (c[1][0] + ox, oy - c[1][1]))
        elif k == "L":
            out.append("L %.1f %.1f" % (c[1][0] + ox, oy - c[1][1]))
        elif k == "C":
            a, b, e = c[1], c[2], c[3]
            out.append("C %.1f %.1f %.1f %.1f %.1f %.1f" % (
                a[0] + ox, oy - a[1], b[0] + ox, oy - b[1], e[0] + ox, oy - e[1]))
        elif k == "Q":
            a, e = c[1], c[2]
            out.append("Q %.1f %.1f %.1f %.1f" % (a[0] + ox, oy - a[1], e[0] + ox, oy - e[1]))
    return " ".join(out)


def _param_on(a, b, p):
    """p 在直线 a→b 上的参数 t；不共线返回 None（t 允许超出 [0,1]）"""
    vx, vy = b[0] - a[0], b[1] - a[1]
    n2 = vx * vx + vy * vy
    if n2 < 1e-12:
        return None
    if abs(vx * (p[1] - a[1]) - vy * (p[0] - a[0])) > 1e-6:
        return None
    return ((p[0] - a[0]) * vx + (p[1] - a[1]) * vy) / n2


def _lerp(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


def split_polyline(pts, dashed, tx):
    """折线（点序列）跳过 dashed 段：返回 (实线 d, 被跳过的虚线段-原始坐标)。

    2026-12-12 补回：内核收敛到 hanfu-kit 时这段留在旧 shiyan-shuling/pattern/sheet.py，
    step3 / step4 仍在调 sheet.split_polyline，导致平铺线稿一直报 AttributeError。
    实现与旧版逐字相同，只挪了位置。
    """
    out, dseg = [], []
    out.append("M %.1f %.1f" % tx(pts[0]))
    for i in range(len(pts) - 1):
        a, b = pts[i], pts[i + 1]
        cand = []
        for sg in dashed:
            ta, tb = _param_on(a, b, sg[0]), _param_on(a, b, sg[1])
            if ta is None or tb is None or abs(ta - tb) < 1e-9:
                continue
            lo, hi = min(ta, tb), max(ta, tb)
            if lo < -1e-9 or hi > 1 + 1e-9:
                continue
            cand.append((lo, hi, sg))
        if not cand:
            out.append("L %.1f %.1f" % tx(b))
            continue
        cand.sort(key=lambda z: z[0])
        lo, hi, sg = cand[0]
        p0, p1 = _lerp(a, b, lo), _lerp(a, b, hi)
        out.append("L %.1f %.1f" % tx(p0))
        out.append("M %.1f %.1f" % tx(p1))
        out.append("L %.1f %.1f" % tx(b))
        dseg.append(sg)
    return " ".join(out), dseg


def _inside(pt, pts):
    x, y = pt
    inside = False
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        if (y0 > y) != (y1 > y):
            xx = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
            if xx > x:
                inside = not inside
    return inside


def _grain_anchor(p, pts):
    """优先 grain_at；否则面积质心（不在片内则退回 bbox 中心/中线扫描）。"""
    if p.get("grain_at"):
        return (p["grain_at"][0] + p["_ox"], p["_oy"] - p["grain_at"][1])
    x0, y0, x1, y1 = p["_box"]
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    if _inside((cx, cy), pts):
        return cx, cy
    xs = [q[0] for q in pts]
    ys = [q[1] for q in pts]
    for frac in (0.5, 0.4, 0.6, 0.3, 0.7):
        yy = min(ys) + (max(ys) - min(ys)) * frac
        row = sorted(q[0] for q in pts if abs(q[1] - yy) < 2.0)
        if len(row) >= 2:
            return (row[0] + row[-1]) / 2.0, yy
    return (sum(xs) / len(xs), sum(ys) / len(ys))


def _seg_dist(pt, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 < 1e-12 else max(0.0, min(1.0, ((pt[0] - a[0]) * dx + (pt[1] - a[1]) * dy) / L2))
    return math.dist(pt, (a[0] + t * dx, a[1] + t * dy))


def _avoid_marks(anchor, d, p, pts, gap=26.0):
    """纱向线与对折线/缝线重合时，沿法向挪开 gap（仍在片内才挪）。"""
    nx, ny = -d[1], d[0]
    for mk in p.get("marks") or []:
        a = (mk[0][0] + p["_ox"], p["_oy"] - mk[0][1])
        b = (mk[-1][0] + p["_ox"], p["_oy"] - mk[-1][1])
        ux, uy = b[0] - a[0], b[1] - a[1]
        L = math.hypot(ux, uy) or 1.0
        if abs((ux / L) * d[1] - (uy / L) * d[0]) > 0.15:
            continue
        if _seg_dist(anchor, a, b) < gap * 0.8:
            for sgn in (1, -1):
                cand = (anchor[0] + nx * gap * sgn, anchor[1] + ny * gap * sgn)
                if _inside(cand, pts):
                    return cand
    return anchor


def _ray_span(a, d, pts):
    """从 a 沿 ±d 到轮廓的距离 (负向, 正向)。"""
    tm, tp = 1e9, 1e9
    for i in range(len(pts)):
        p1, p2 = pts[i], pts[(i + 1) % len(pts)]
        ex, ey = p2[0] - p1[0], p2[1] - p1[1]
        den = d[0] * ey - d[1] * ex
        if abs(den) < 1e-12:
            continue
        t = ((p1[0] - a[0]) * ey - (p1[1] - a[1]) * ex) / den
        u = ((p1[0] - a[0]) * d[1] - (p1[1] - a[1]) * d[0]) / den
        if -1e-9 <= u <= 1.0 + 1e-9:
            if t >= 0:
                tp = min(tp, t)
            else:
                tm = min(tm, -t)
    if tm > 1e8:
        tm = 0.0
    if tp > 1e8:
        tp = 0.0
    return tm, tp


def _boxes(sheet):
    """每片的 (x0, y0, 宽, 高)。整张表只量一次，候选行宽共用。"""
    out = []
    for p in sheet:
        x0, y0, x1, y1 = real_bbox(p.get("cmds_cut") or p["cmds"])
        out.append((x0, y0, x1 - x0, y1 - y0))
    return out


def _shelf(boxes, maxw):
    """给定行宽的货架式排布 —— 只算位置，**不写回片对象**。

    只算位置很要紧：place() 会对多个候选行宽各算一遍再挑最优，
    如果这里顺手把 _ox/_oy 写进片对象，画出来的会是"最后一个候选"，
    而画布用的是"最优候选" —— 两者错位，成品直接被裁掉一截。
    返回 (pos, 右边界, 下边界)，pos[i] = (ox, oy, box)。
    """
    pos, cur_x, cur_y, row_h = [], MARGIN, MARGIN, 0.0
    right, bottom = MARGIN, MARGIN
    for (x0, y0, w, h) in boxes:
        if cur_x + w > maxw and cur_x > MARGIN:
            cur_x, cur_y, row_h = MARGIN, cur_y + row_h + GAP, 0.0
        pos.append((cur_x - x0, cur_y + (y0 + h),
                    (cur_x, cur_y, cur_x + w, cur_y + h)))
        right = max(right, cur_x + w)
        bottom = max(bottom, cur_y + h)
        cur_x += w + GAP
        row_h = max(row_h, h)
    return pos, right, bottom


def place(sheet, maxw=None):
    """排布：在若干候选行宽里挑**成品面积最小**的一个。

    T1-2：画布不再恒等于 MAXW+2·MARGIN —— 这里返回真实的 (内容右边界, 内容下边界)，
    由 write_sheet 据此算总宽高。行宽候选从「最宽一片」到 MAXW 逐档试，
    同面积取更窄的；片序不变，所以编号与以前一致。
    """
    maxw = MAXW if maxw is None else maxw
    if not sheet:
        return [], MARGIN, MARGIN
    boxes = _boxes(sheet)
    widest = max((b[2] for b in boxes), default=0.0)
    lo = max(widest, min(maxw, 400.0))
    cands = {maxw}
    step = 100.0
    n = int(max(0.0, maxw - lo) // step)
    for i in range(n + 1):
        cands.add(min(maxw, lo + step * i))
    best = None
    for cw in sorted(cands):
        pos, right, bottom = _shelf(boxes, cw)
        area = (right - MARGIN) * (bottom - MARGIN)
        key = (round(area, 3), round(right, 3))
        if best is None or key < best[0]:
            best = (key, cw, pos, right, bottom)
    _k, _cw, pos, right, bottom = best
    placed = []
    for p, (ox, oy, box) in zip(sheet, pos):     # 只回写**最优**那一版
        p["_ox"], p["_oy"], p["_box"] = ox, oy, box
        placed.append(p)
    return placed, right, bottom


def _text_w(s, size=27.0):
    """粗略估一行文字的宽度（毫米）：中日韩按 1em，其余按 0.55em。"""
    w = 0.0
    for ch in s:
        w += size if ord(ch) > 0x2E80 else size * 0.55
    return w


def _note_width(notes, size=27.0):
    need = 0.0
    for ln in notes or []:
        need = max(need, _text_w(ln, size))
    return need + 2.0 * 40.0          # 左右各留 40mm 内边距


def write_sheet(d, sheet, out_svg, title, subtitle, notes):
    placed, content_w, content_h = place(sheet)
    # 画布宽 = 内容宽，但不小于 MIN_W，也不小于「最长那句说明」——
    # 否则窄版式的图签会把说明文字顶出纸外（实测过）。
    total_w = max(content_w + MARGIN, MIN_W + 2 * MARGIN,
                  _note_width(notes) + 2 * MARGIN)
    total_h = content_h + MARGIN + TITLE_H

    s = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<svg xmlns="http://www.w3.org/2000/svg" width="%dmm" height="%dmm" viewBox="0 0 %d %d">'
         % (total_w, total_h, total_w, total_h),
         '<title>%s</title>' % title,
         '<rect width="100%" height="100%" fill="#ffffff"/>',
         '<defs><marker id="ar" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="7" markerHeight="7"'
         ' orient="auto-start-reverse"><path d="M1 1L9 5L1 9" fill="none" stroke="%s" stroke-width="1.1"/></marker>'
         '<marker id="ar2" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6"'
         ' orient="auto-start-reverse"><path d="M1 1L9 5L1 9" fill="none" stroke="%s" stroke-width="1.2"/></marker></defs>'
         % (GRAY, GREEN)]

    # 净样（内轮廓）：虚线
    s.append('<g id="NET" stroke="%s" stroke-width="1.4" fill="none" stroke-dasharray="16 10">' % BLUE)
    for p in placed:
        if p.get("cmds_cut"):
            s.append('  <path d="%s"/>' % path_d(p["cmds"], p["_ox"], p["_oy"]))
    s.append('</g>')

    # 毛样（外轮廓，含缝份）：实线
    s.append('<g id="OUTLINE" stroke="%s" stroke-width="2.2" fill="none" stroke-linejoin="round">' % INK)
    for p in placed:
        s.append('  <path id="%s_ot" data-qty="%d" d="%s"/>' % (p["name"], p["qty"],
                 path_d(p.get("cmds_cut") or p["cmds"], p["_ox"], p["_oy"])))
    s.append('</g>')

    # 刀口
    s.append('<g id="NOTCH" stroke="%s" stroke-width="2.6">' % RED)
    for p in placed:
        for nx, ny in p["notches"]:
            px, py = nx + p["_ox"], p["_oy"] - ny
            s.append('  <path d="M %.1f %.1f L %.1f %.1f M %.1f %.1f L %.1f %.1f"/>' % (
                px - 10, py - 10, px + 10, py + 10, px - 10, py + 10, px + 10, py - 10))
    s.append('</g>')

    # 片内标记线（前中缝、续衽线等）
    s.append('<g id="MARK" stroke="%s" stroke-width="1.6" stroke-dasharray="30 8 6 8" fill="none">' % BLUE)
    for p in placed:
        for mk in p.get("marks") or []:
            d_ = "M %.1f %.1f" % (mk[0][0] + p["_ox"], p["_oy"] - mk[0][1])
            for q in mk[1:]:
                d_ += " L %.1f %.1f" % (q[0] + p["_ox"], p["_oy"] - q[1])
            s.append('  <path d="%s"/>' % d_)
    s.append('</g>')

    # 对折线（虚线）：肩线这类「前后片共边」，不是缝，只标折
    s.append('<g id="FOLD" stroke="#d97706" stroke-width="1.8" fill="none" stroke-dasharray="28 12">')
    for p in placed:
        for mk in p.get("fold") or []:
            d_ = "M %.1f %.1f" % (mk[0][0] + p["_ox"], p["_oy"] - mk[0][1])
            for q in mk[1:]:
                d_ += " L %.1f %.1f" % (q[0] + p["_ox"], p["_oy"] - q[1])
            s.append('  <path d="%s"/>' % d_)
    s.append('</g>')

    # 辅助实线（l' 之类，实线但细）
    s.append('<g id="AUX_PATH" stroke="%s" stroke-width="1.3" fill="none">' % GRAY)
    for p in placed:
        for mk in p.get("aux") or []:
            d_ = "M %.1f %.1f" % (mk[0][0] + p["_ox"], p["_oy"] - mk[0][1])
            for q in mk[1:]:
                d_ += " L %.1f %.1f" % (q[0] + p["_ox"], p["_oy"] - q[1])
            s.append('  <path d="%s"/>' % d_)
    s.append('</g>')

    # 布纹（纱向）：片内、双端箭头、标“经向”，长度按该方向片内实际跨度
    s.append('<g id="GRAIN" stroke="%s" stroke-width="1.6" fill="%s">' % (GREEN, GREEN))
    for p in placed:
        gx, gy = p["grain"]
        n = math.hypot(gx, gy) or 1.0
        gx, gy = gx / n, -gy / n                    # 服装 y 向上 → 页面 y 向下
        pts = [(q[0] + p["_ox"], p["_oy"] - q[1]) for q in sample(p.get("cmds_cut") or p["cmds"], 32)]
        ax, ay = _grain_anchor(p, pts)
        ax, ay = _avoid_marks((ax, ay), (gx, gy), p, pts)
        tm, tp = _ray_span((ax, ay), (gx, gy), pts)
        ln = min(max(120.0, 0.62 * (tm + tp)), 520.0)
        sm = min(ln * 0.5, max(20.0, tm - 20.0))
        sp = min(ln * 0.5, max(20.0, tp - 20.0))
        a = (ax - gx * sm, ay - gy * sm)
        b = (ax + gx * sp, ay + gy * sp)
        s.append('  <path d="M %.1f %.1f L %.1f %.1f" marker-start="url(#ar2)" marker-end="url(#ar2)"/>'
                 % (a[0], a[1], b[0], b[1]))
        rot = math.degrees(math.atan2(gy, gx))
        if rot > 90:
            rot -= 180
        elif rot < -90:
            rot += 180
        s.append('  <text x="%.1f" y="%.1f" font-size="22" text-anchor="middle" stroke="none"'
                 ' transform="rotate(%.1f %.1f %.1f)" opacity="0.85">经向</text>'
                 % (ax + 2, ay - 6, rot, ax + 2, ay - 6))
    s.append('</g>')

    # 标注（一律推到片外：沿「片中 → 尺寸线中点」方向外移，带引出线）
    s.append('<g id="DIM" stroke="%s" stroke-width="0.9" fill="%s" font-family="sans-serif" font-size="26">' % (GRAY, GRAY))
    for p in placed:
        bx0, by0, bx1, by1 = p["_box"]
        cx, cy = (bx0 + bx1) / 2.0, (by0 + by1) / 2.0
        for dm in p["dims"]:
            a, b, txt = dm[1], dm[2], dm[3]
            ax, ay = a[0] + p["_ox"], p["_oy"] - a[1]
            bx, by = b[0] + p["_ox"], p["_oy"] - b[1]
            mx, my = (ax + bx) / 2.0, (ay + by) / 2.0
            vx, vy = mx - cx, my - cy
            n = math.hypot(vx, vy) or 1.0
            off = 80.0
            ax2, ay2 = ax + vx / n * off, ay + vy / n * off
            bx2, by2 = bx + vx / n * off, by + vy / n * off
            s.append('  <path d="M %.1f %.1f L %.1f %.1f M %.1f %.1f L %.1f %.1f" fill="none" stroke-width="0.7"/>'
                     % (ax, ay, ax2, ay2, bx, by, bx2, by2))
            s.append('  <path d="M %.1f %.1f L %.1f %.1f" marker-start="url(#ar)" marker-end="url(#ar)" fill="none"/>'
                     % (ax2, ay2, bx2, by2))
            rot = math.degrees(math.atan2(by2 - ay2, bx2 - ax2))
            if rot > 90:
                rot -= 180
            elif rot < -90:
                rot += 180
            s.append('  <text x="%.1f" y="%.1f" text-anchor="middle" transform="rotate(%.1f %.1f %.1f)"'
                     ' stroke="none">%s</text>' % ((ax2 + bx2) / 2, (ay2 + by2) / 2, rot,
                                                   (ax2 + bx2) / 2, (ay2 + by2) / 2, txt))
    s.append('</g>')

    # 片名
    s.append('<g id="LABEL" fill="%s" font-family="sans-serif">' % INK)
    for i, p in enumerate(placed):
        x0, y0 = p["_box"][0], p["_box"][1]
        s.append('  <text x="%.1f" y="%.1f" font-size="34" font-weight="600">%02d %s ×%d</text>'
                 % (x0, y0 - 46, i + 1, p["name"], p["qty"]))
        if p.get("note"):
            s.append('  <text x="%.1f" y="%.1f" font-size="24" fill="%s">%s</text>'
                     % (x0, y0 - 14, GRAY, p["note"]))
    s.append('</g>')

    # 图签
    ty = content_h + MARGIN * 0.5
    s.append('<g id="BLOCK" stroke="%s" stroke-width="1.6" fill="none">' % INK)
    s.append('  <rect x="%.1f" y="%.1f" width="%.1f" height="%.1f"/>' % (MARGIN, ty, total_w - 2 * MARGIN, TITLE_H - 110))
    s.append('</g>')
    s.append('<g font-family="sans-serif" fill="%s">' % INK)
    s.append('  <text x="%.1f" y="%.1f" font-size="44" font-weight="600">%s</text>' % (MARGIN + 40, ty + 78, title))
    s.append('  <text x="%.1f" y="%.1f" font-size="26" fill="%s">%s</text>' % (MARGIN + 40, ty + 128, GRAY, subtitle))
    y = ty + 178
    for ln in notes:
        s.append('  <text x="%.1f" y="%.1f" font-size="27">%s</text>' % (MARGIN + 40, y, ln))
        y += 40
    s.append('</g>')

    # 100mm 标尺
    bx0, by0 = MARGIN + 40, ty + TITLE_H - 150
    s.append('<g id="SCALE" stroke="%s" stroke-width="2.2" fill="none">' % INK)
    for k in range(11):
        hh = 30 if k % 5 == 0 else 16
        s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (bx0 + k * 100, by0, bx0 + k * 100, by0 - hh))
    s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (bx0, by0, bx0 + 1000, by0))
    s.append('</g>')
    s.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="25" fill="%s">'
             '100mm 校验标尺（1:1 打印后实测，误差应 ≤0.5mm）</text>' % (bx0, by0 + 44, INK))
    s.append('</svg>')

    os.makedirs(os.path.dirname(out_svg) or ".", exist_ok=True)
    open(out_svg, "w", encoding="utf-8").write("\n".join(s))

    side = out_svg.rsplit(".", 1)[0] + ".pieces.json"
    json.dump({
        "params": {k: v for k, v in d.items() if isinstance(v, (int, float))},
        "resolved": {k: round(v, 2) for k, v in d.items() if isinstance(v, float)},
        "canvas": [total_w, total_h],
        "pieces": [dict(name=p["name"], qty=p["qty"], ox=p["_ox"], oy=p["_oy"],
                        box=[round(v, 1) for v in p["_box"]],
                        cmds=p["cmds"], cmds_cut=p.get("cmds_cut"),
                        grain=p["grain"], marks=p.get("marks") or [],
                        fold=[[[round(q[0], 4), round(q[1], 4)] for q in mk] for mk in (p.get("fold") or [])],
                        edge_kind=("custom" if callable(p.get("edge_kind"))
                                   else p.get("edge_kind")),
                        seam_info=p.get("seam_info"),
                        notches=[list(n) for n in p["notches"]]) for p in placed],
    }, open(side, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

    return dict(svg=out_svg, side=side, size=[total_w, total_h],
                pieces=[dict(name=p["name"], qty=p["qty"],
                             w=round(p["_box"][2] - p["_box"][0], 1),
                             h=round(p["_box"][3] - p["_box"][1], 1)) for p in placed])
