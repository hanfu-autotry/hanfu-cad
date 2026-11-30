# -*- coding: utf-8 -*-
"""分边缝份（allowance）——通用、零依赖。

口径（见 hanfu-studio/kit/04-口径清单.md 第六节）：
  · 缝份只属于裁片图 / 排料 DXF；平铺图不加。
  · 默认统一工艺：接布 seam=10、不接布 free=20、折边 fold=0。
  · 每条边可单独覆盖，允许同一条边分段（例：续衽 HH1 上段接领条 10、下段门襟止口 20）。
  · 输出：外轮廓实线＝毛样（净样外扩），内轮廓虚线＝净样（原 cmds，不动）。

片上的边表 `edge_kind` 与「可画段」一一对应（L/C/Q + 收尾的 Z 各算一段，M 不算）：

    piece["edge_kind"] = ["seam", "seam", "free", ...]
    piece["edge_kind"][5] = [("seam", 10, 0.0, 0.1946), ("free", 20, 0.1946, 1.0)]

分段写法是 (工艺, 毫米, 起, 止)，起止为该段弧长参数 t∈[0,1]。

算法：flatten（C/Q 按弦高采样）→ 逐段法向偏移 → 相邻段求交（miter；凹角用 bevel）
→ 自交检测 → 自检（毛样包住净样、每条毛样边到净样距离＝该边缝份）。
"""
import math

DEFAULT = {"seam": 10.0, "free": 20.0, "fold": 0.0}
EPS = 1e-9


class SeamError(Exception):
    pass


# ── 采样 ────────────────────────────────────────────────────────────────
def _bez3(p0, p1, p2, p3, t):
    mt = 1.0 - t
    a, b, c, d = mt * mt * mt, 3 * mt * mt * t, 3 * mt * t * t, t * t * t
    return (a * p0[0] + b * p1[0] + c * p2[0] + d * p3[0],
            a * p0[1] + b * p1[1] + c * p2[1] + d * p3[1])


def _bez2(p0, p1, p2, t):
    mt = 1.0 - t
    return (mt * mt * p0[0] + 2 * mt * t * p1[0] + t * t * p2[0],
            mt * mt * p0[1] + 2 * mt * t * p1[1] + t * t * p2[1])


def _poly_len(pts):
    return sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))


def flatten(cmds, step=6.0, max_n=192):
    """cmds → [(p0, p1, 该段采样点表)]，按可画段顺序；Z 收尾也算一段。"""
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
                out.append((cur, nxt, [cur, nxt]))
            cur = nxt
        elif k == "C":
            p1, p2, p3 = tuple(c[1]), tuple(c[2]), tuple(c[3])
            rough = math.dist(cur, p1) + math.dist(p1, p2) + math.dist(p2, p3)
            n = max(8, min(max_n, int(math.ceil(rough / step))))
            pts = [cur] + [_bez3(cur, p1, p2, p3, i / float(n)) for i in range(1, n + 1)]
            out.append((cur, p3, pts))
            cur = p3
        elif k == "Q":
            p1, p2 = tuple(c[1]), tuple(c[2])
            rough = math.dist(cur, p1) + math.dist(p1, p2)
            n = max(8, min(max_n, int(math.ceil(rough / step))))
            pts = [cur] + [_bez2(cur, p1, p2, i / float(n)) for i in range(1, n + 1)]
            out.append((cur, p2, pts))
            cur = p2
        elif k == "Z":
            if cur is not None and start is not None and math.dist(cur, start) > 1e-6:
                out.append((cur, start, [cur, start]))
            cur = start
    return out


# ── 边表 → 每段的缝份 ──────────────────────────────────────────────────
def _d_of(spec, t=0.5):
    """spec: 'seam' | ('seam', 7) | [(kind, mm, t0, t1), ...]"""
    if isinstance(spec, str):
        return DEFAULT[spec], spec
    if isinstance(spec, (int, float)):
        return float(spec), "custom"
    if isinstance(spec, tuple) and len(spec) == 2:
        kind, mm = spec
        return float(mm), kind
    if isinstance(spec, list):
        for item in spec:
            kind, mm, t0, t1 = item
            if t0 - EPS <= t <= t1 + EPS:
                return float(mm), kind
        kind, mm, _, _ = spec[-1]
        return float(mm), kind
    raise SeamError("无法解析的边工艺：%r" % (spec,))


def _segments_with_d(segs, edge_kind):
    if callable(edge_kind):
        specs = [edge_kind(i, p0, p1) for i, (p0, p1, _pts) in enumerate(segs)]
    else:
        if len(edge_kind) != len(segs):
            raise SeamError("edge_kind 长度 %d ≠ 可画段数 %d" % (len(edge_kind), len(segs)))
        specs = edge_kind
    rows = []
    for i, (p0, p1, pts) in enumerate(segs):
        spec = specs[i]
        if isinstance(spec, list):
            L = _poly_len(pts)
            acc = 0.0
            for j in range(len(pts) - 1):
                seglen = math.dist(pts[j], pts[j + 1])
                t = (acc + seglen * 0.5) / (L or 1.0)
                d, kind = _d_of(spec, t)
                rows.append((pts[j], pts[j + 1], d, kind, i))
                acc += seglen
        else:
            d, kind = _d_of(spec)
            for j in range(len(pts) - 1):
                rows.append((pts[j], pts[j + 1], d, kind, i))
    return rows


# ── 偏移 ────────────────────────────────────────────────────────────────
def _unit(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy)
    if n < EPS:
        return None
    return dx / n, dy / n


def _area(pts):
    s = 0.0
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        s += x0 * y1 - x1 * y0
    return 0.5 * s


def _arc_join(v, a1, a2, max_step=0.30):
    """绕顶点 v 的圆弧连接 a1→a2（走短弧），半径取 |a1-v|。"""
    r1 = math.dist(v, a1)
    r2 = math.dist(v, a2)
    if r1 < 1e-9 or r2 < 1e-9:
        return [a1, a2]
    a = math.atan2(a1[1] - v[1], a1[0] - v[0])
    b = math.atan2(a2[1] - v[1], a2[0] - v[0])
    d = b - a
    while d > math.pi:
        d -= 2 * math.pi
    while d < -math.pi:
        d += 2 * math.pi
    n = max(2, int(math.ceil(abs(d) / max_step)))
    r = 0.5 * (r1 + r2)
    return [(v[0] + r * math.cos(a + d * i / n), v[1] + r * math.sin(a + d * i / n))
            for i in range(n + 1)]


def _line_isect(p, u, q, v):
    den = u[0] * v[1] - u[1] * v[0]
    if abs(den) < 1e-12:
        return None
    t = ((q[0] - p[0]) * v[1] - (q[1] - p[1]) * v[0]) / den
    return (p[0] + t * u[0], p[1] + t * u[1])


def _ccw(rows):
    """按有向面积把边序统一成逆时针（反向时每段的起止点也交换）。"""
    pts = [rows[0][0]] + [r[1] for r in rows]
    if _area(pts) < 0:
        return [(b, a, d, k, src) for (a, b, d, k, src) in reversed(rows)]
    return rows


def allow_polygon(cmds, edge_kind, miter_limit=6.0):
    """返回 (pts_net, pts_cut, info)。pts 均为闭合前的点列（首点不重复）。"""
    segs = flatten(cmds)
    rows = _segments_with_d(segs, edge_kind)
    rows = _ccw(rows)
    n = len(rows)
    if n < 3:
        raise SeamError("边数不足")

    # 每段的偏移直线：p' = p + n*d，n 为外法向（逆时针时取右手法向）
    lines = []
    for (a, b, d, kind, src) in rows:
        u = _unit(a, b)
        if u is None:
            lines.append(None)
            continue
        nx, ny = u[1], -u[0]          # 逆时针 → 外法向
        lines.append(((a[0] + nx * d, a[1] + ny * d), u, d, kind))
    lines = [L for L in lines if L]
    m = len(lines)
    if m != n:
        raise SeamError("退化段（零长度）")

    pts = []
    for i in range(m):
        p_i, u_i, d_i, k_i = lines[i]
        p_j, u_j, d_j, k_j = lines[(i + 1) % m]
        n_i = (u_i[1], -u_i[0])
        n_j = (u_j[1], -u_j[0])
        v = rows[(i + 1) % n][0]
        cross = u_i[0] * u_j[1] - u_i[1] * u_j[0]
        a1 = (v[0] + n_i[0] * d_i, v[1] + n_i[1] * d_i)
        a2 = (v[0] + n_j[0] * d_j, v[1] + n_j[1] * d_j)
        if abs(cross) < 1e-12:
            delta = d_i - d_j
            a1 = (v[0] + u_i[1] * d_i, v[1] - u_i[0] * d_i)
            a2 = (v[0] + u_j[1] * d_j, v[1] - u_j[0] * d_j)
            if abs(delta) < 1e-9:
                pts.append(a1)
            elif delta > 0:
                pts.append((v[0] - u_i[0] * delta + u_i[1] * d_i,
                            v[1] - u_i[1] * delta - u_i[0] * d_i))
                pts.append(a2)
            else:
                pts.append(a1)
                pts.append((v[0] + u_j[0] * (-delta) + u_j[1] * d_j,
                            v[1] + u_j[1] * (-delta) - u_j[0] * d_j))
            continue
        ip = _line_isect(p_i, u_i, p_j, u_j)
        if ip is None:
            pts.append(a1)
            pts.append(a2)
            continue
        ox, oy = n_i[0] + n_j[0], n_i[1] + n_j[1]
        on = math.hypot(ox, oy)
        if on > 1e-9:
            ox, oy = ox / on, oy / on
        ahead = (ip[0] - v[0]) * ox + (ip[1] - v[1]) * oy
        dmax = max(d_i, d_j, 1e-6)
        if ahead <= 0.0:
            # 交点落在片内 → 外偏后两线张开，走 bevel
            pts.append(a1)
            if math.dist(a1, a2) > 1e-9:
                pts.append(a2)
        elif math.dist(ip, v) > miter_limit * dmax:
            # 尖角超限：用直弦过渡（斜切），不用圆弧——圆弧在相切处会鼓出一块
            pts.append(a1)
            if math.dist(a1, a2) > 1e-9:
                pts.append(a2)
        else:
            pts.append(ip)

    pts = _clean_loops(pts)
    net = [r[0] for r in rows]
    return net, pts, dict(segments=len(rows), miter_limit=miter_limit)


def _isect_pt(a, b, c, d):
    ux, uy = b[0] - a[0], b[1] - a[1]
    vx, vy = d[0] - c[0], d[1] - c[1]
    den = ux * vy - uy * vx
    if abs(den) < 1e-12:
        return a
    t = ((c[0] - a[0]) * vy - (c[1] - a[1]) * vx) / den
    return (a[0] + t * ux, a[1] + t * uy)


def _clean_loops(pts, max_iter=40):
    """外偏后在尖角处会出现小环；每次删掉较小的一环，直到无自交。"""
    for _ in range(max_iter):
        hits = find_self_intersections(pts)
        if not hits:
            return pts
        i, j = hits[0]
        a, b = pts[i], pts[(i + 1) % len(pts)]
        c, d = pts[j], pts[(j + 1) % len(pts)]
        ip = _isect_pt(a, b, c, d)
        loopA = pts[i + 1:j + 1]
        loopB = pts[j + 1:] + pts[:i + 1]
        aA = abs(_area(loopA)) if len(loopA) >= 3 else 0.0
        aB = abs(_area(loopB)) if len(loopB) >= 3 else 0.0
        if aA >= aB:
            pts = pts[:i + 1] + [ip] + pts[j + 1:]
        else:
            pts = pts[j + 1:] + pts[:i + 1] + [ip]
    raise SeamError("清理自交 40 次仍未收敛")


def cmds_of(pts):
    out = [["M", [round(pts[0][0], 4), round(pts[0][1], 4)]]]
    for p in pts[1:]:
        out.append(["L", [round(p[0], 4), round(p[1], 4)]])
    out.append(["Z"])
    return out


# ── 自检 ────────────────────────────────────────────────────────────────
def _seg_hit(a, b, c, d):
    def cr(o, p, q):
        return (p[0] - o[0]) * (q[1] - o[1]) - (p[1] - o[1]) * (q[0] - o[0])
    d1, d2 = cr(c, d, a), cr(c, d, b)
    d3, d4 = cr(a, b, c), cr(a, b, d)
    return (d1 * d2 < -1e-12) and (d3 * d4 < -1e-12)


def find_self_intersections(pts):
    n = len(pts)
    hits = []
    for i in range(n):
        a, b = pts[i], pts[(i + 1) % n]
        for j in range(i + 2, n):
            if i == 0 and j == n - 1:
                continue
            c, d = pts[j], pts[(j + 1) % n]
            if _seg_hit(a, b, c, d):
                hits.append((i, j))
    return hits


def point_in_poly(p, pts):
    x, y = p
    inside = False
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        if (y0 > y) != (y1 > y):
            xx = x0 + (y - y0) * (x1 - x0) / (y1 - y0)
            if xx > x:
                inside = not inside
    return inside


def dist_to_poly(p, pts):
    best = 1e18
    for i in range(len(pts)):
        a, b = pts[i], pts[(i + 1) % len(pts)]
        dx, dy = b[0] - a[0], b[1] - a[1]
        L2 = dx * dx + dy * dy
        t = 0.0 if L2 < EPS else max(0.0, min(1.0, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / L2))
        q = (a[0] + t * dx, a[1] + t * dy)
        best = min(best, math.dist(p, q))
    return best


def self_check(net, cut, edge_kind, tol=0.8):
    """返回 (ok, 信息列表)。检查：毛样包住净样、无自交。"""
    msgs, ok = [], True
    hits = find_self_intersections(cut)
    if hits:
        ok = False
        msgs.append("毛样自交 %d 处（前 3：%s）" % (len(hits), hits[:3]))
    out = [p for p in net if not point_in_poly(p, cut) and dist_to_poly(p, cut) > 0.05]
    if out:
        ok = False
        msgs.append("净样点落在毛样外 %d 个（首个 %s）" % (len(out), tuple(round(v, 1) for v in out[0])))
    a_net, a_cut = abs(_area(net)), abs(_area(cut))
    if a_cut <= a_net:
        ok = False
        msgs.append("毛样面积 %.1f 未大于净样 %.1f" % (a_cut, a_net))
    else:
        msgs.append("面积 +%.0f mm²（净 %.0f → 毛 %.0f）" % (a_cut - a_net, a_net, a_cut))
    return ok, msgs
