# -*- coding: utf-8 -*-
"""古制「衣身宽」：袖底以下衣身收窄的公共几何（V1B / V1C / V4C 共用）。

口径（2026-12-18 用户定）：
  · 旋钮 BODY_W ＝ 袖底平面以下衣身的**单侧半宽**（从中心到外缘，mm）；默认 500。
  · 袖底平面及以上完全不动：衣身半宽仍 FAB_W（500），外侧布/袖/领/裳的计算基准不变。
  · 袖底平面（折后 y＝衣身长−接袖长）以下：内侧布外缘收窄到 BODY_W，
    以袖底平面对称地在展开的内侧布上下各形成一个台阶；台阶的内凹转角倒圆角。
  · 圆角半径：毛样轮廓固定名义 R=FILLET_R=30mm；可收窄量不足 30 时取 FAB_W−BODY_W
    （收到 500 即无台阶、无圆角）；净样＝毛样向内让 10 的同心圆角（半径 R+10）。
  · 只圆内凹转角（袖底水平边与收窄后竖边的交角）；台阶外侧的凸折点是袖底/接袖缝的
    延续，不另加圆角。

坐标：设计坐标 x=0 为中缝、y 向上、y=0 为下摆净线；内侧布毛样在 y 两端各多 20 下摆缝份。
所有单位为 mm。本模块只给几何（cmds 折线/三次贝塞尔），不做 IO。
"""
FILLET_R = 30.0
_K = 0.5522847498307936          # 90° 圆弧三次贝塞尔控制柄系数


def eff_r(F, W, R=FILLET_R, limit=None):
    """毛样凹角的有效圆角半径：默认名义 R；收窄量 F−W 不足、或竖向余量 limit（＝Y_ARM）不足时随之缩小；
    W=F（无台阶）时为 0。"""
    r = min(float(R), float(F) - float(W))
    if limit is not None:
        r = min(r, float(limit))
    return max(0.0, r)


def inner_rim_cmds(x_wide, x_narrow, r, y_lo, y_hi, y_bot, y_top, side=1):
    """内侧布**外缘**（不含中缝侧内边、不含上下摆边）的开放路径，自下而上。
    用于主图细灰 FREEEDGE，以及拼装整衣轮廓。side=-1 为沿中缝镜像。"""
    s = 1 if side >= 0 else -1
    def P(x, y): return [s * x, y]
    if x_narrow >= x_wide - 1e-9:
        return [["M", P(x_wide, y_bot)], ["L", P(x_wide, y_top)]]
    if r <= 1e-9:
        return [["M", P(x_narrow, y_bot)], ["L", P(x_narrow, y_lo)], ["L", P(x_wide, y_lo)],
                ["L", P(x_wide, y_hi)], ["L", P(x_narrow, y_hi)], ["L", P(x_narrow, y_top)]]
    cx = x_narrow + r
    k = _K
    return [
        ["M", P(x_narrow, y_bot)],
        ["L", P(x_narrow, y_lo - r)],
        ["C", P(x_narrow, y_lo - r + k * r), P(cx - k * r, y_lo), P(cx, y_lo)],
        ["L", P(x_wide, y_lo)],
        ["L", P(x_wide, y_hi)],
        ["L", P(cx, y_hi)],
        ["C", P(cx - k * r, y_hi), P(x_narrow, y_hi + (1.0 - k) * r), P(x_narrow, y_hi + r)],
        ["L", P(x_narrow, y_top)],
    ]


def inner_cmds(x_in, x_wide, x_narrow, r, y_lo, y_hi, y_bot, y_top, side=1, close=True):
    """内侧布半片闭合轮廓（毛样 cut 或净样 net 同一公式）的 cmds：
    M/L/C/Z，列表坐标；side=+1 为右片（x≥x_in），side=-1 为镜像左片。
    x_in＝贴中缝那条内边的 x（毛样 0／净样 SEAM_SA）。
    """
    s = 1 if side >= 0 else -1
    def P(x, y): return [s * x, y]
    cmds = [["M", P(x_in, y_bot)]]
    if x_narrow >= x_wide - 1e-9:
        cmds += [["L", P(x_wide, y_bot)], ["L", P(x_wide, y_top)], ["L", P(x_in, y_top)]]
    elif r <= 1e-9:
        cmds += [["L", P(x_narrow, y_bot)], ["L", P(x_narrow, y_lo)], ["L", P(x_wide, y_lo)],
                 ["L", P(x_wide, y_hi)], ["L", P(x_narrow, y_hi)], ["L", P(x_narrow, y_top)],
                 ["L", P(x_in, y_top)]]
    else:
        cx = x_narrow + r
        k = _K
        cmds += [
            ["L", P(x_narrow, y_bot)],
            ["L", P(x_narrow, y_lo - r)],
            ["C", P(x_narrow, y_lo - r + k * r), P(cx - k * r, y_lo), P(cx, y_lo)],
            ["L", P(x_wide, y_lo)],
            ["L", P(x_wide, y_hi)],
            ["L", P(cx, y_hi)],
            ["C", P(cx - k * r, y_hi), P(x_narrow, y_hi + (1.0 - k) * r), P(x_narrow, y_hi + r)],
            ["L", P(x_narrow, y_top)],
            ["L", P(x_in, y_top)],
        ]
    if close:
        cmds.append(["Z"])
    return cmds


def inner_outline_points(x_in, x_wide, x_narrow, r, y_lo, y_hi, y_bot, y_top, n=12):
    """整片内侧布（右片+镜像左片，沿中缝共边）的闭合外轮廓采样点（不重复首尾）。
    供整衣 DXF/SVG、对照图等把曲线按折线输出的场合。"""
    right = sample(inner_cmds(x_in, x_wide, x_narrow, r, y_lo, y_hi, y_bot, y_top, side=1, close=True), n)
    left = sample(inner_cmds(x_in, x_wide, x_narrow, r, y_lo, y_hi, y_bot, y_top, side=-1, close=True), n)
    # right: 底中→右外→顶中；left: 底中→左外→顶中
    pts = right[:-1] + list(reversed(left))[:-1]
    return pts


def flat_cmds(half_s, y_arm, y_top, W, F, r):
    """成衣平铺（前/后片在肩上，平铺轮廓）的闭合轮廓 cmds 列表：
    通袖半宽 half_s（1000）→ 袖底 y_arm → 袖底以下衣身半宽 W（含凹角圆角 r，与 inner 同心同径）。
    W=F、r=0 即原来的直角 T 形轮廓。"""
    k = _K
    if r <= 1e-9 or W >= F - 1e-9:
        return [["M", [-half_s, y_arm]], ["L", [-half_s, y_top]], ["L", [half_s, y_top]],
                ["L", [half_s, y_arm]], ["L", [W, y_arm]], ["L", [W, 0.0]],
                ["L", [-W, 0.0]], ["L", [-W, y_arm]], ["Z"]]
    cx = W + r
    return [
        ["M", [-half_s, y_arm]], ["L", [-half_s, y_top]], ["L", [half_s, y_top]],
        ["L", [half_s, y_arm]], ["L", [cx, y_arm]],
        # 右凹角：上切点(cx,y_arm) → 左切点(W,y_arm-r)，圆心(cx,y_arm-r)
        ["C", [cx - k * r, y_arm], [W, y_arm - r + k * r], [W, y_arm - r]],
        ["L", [W, 0.0]], ["L", [-W, 0.0]], ["L", [-W, y_arm - r]],
        # 左凹角：右切点(-W,y_arm-r) → 上切点(-cx,y_arm)，圆心(-cx,y_arm-r)
        ["C", [-W, y_arm - r + k * r], [-cx + k * r, y_arm], [-cx, y_arm]],
        ["L", [-half_s, y_arm]], ["Z"],
    ]


def sample(cmds, n=12):
    """M/L/C/Z（列表坐标）→ 折线点列。每段三次贝塞尔取 n 等分（含终点）。"""
    pts, cur = [], None
    for c in cmds:
        k = c[0]
        if k == "M":
            cur = (float(c[1][0]), float(c[1][1])); pts.append(cur)
        elif k == "L":
            cur = (float(c[1][0]), float(c[1][1])); pts.append(cur)
        elif k == "C":
            p0 = cur; p1, p2, p3 = c[1], c[2], c[3]
            for i in range(1, n + 1):
                t = i / float(n); mt = 1.0 - t
                pts.append((mt**3*p0[0] + 3*mt*mt*t*p1[0] + 3*mt*t*t*p2[0] + t**3*p3[0],
                            mt**3*p0[1] + 3*mt*mt*t*p1[1] + 3*mt*t*t*p2[1] + t**3*p3[1]))
            cur = (float(p3[0]), float(p3[1]))
        elif k == "Z":
            pass
    out = []
    for q in pts:
        if not out or abs(q[0] - out[-1][0]) > 1e-9 or abs(q[1] - out[-1][1]) > 1e-9:
            out.append(q)
    if len(out) > 1 and abs(out[0][0] - out[-1][0]) <= 1e-9 and abs(out[0][1] - out[-1][1]) <= 1e-9:
        out.pop()
    return out


def svg_path(cmds, fx, fy, fmt="%.2f"):
    """cmds → SVG path d 字符串（fx/fy 把件内坐标映射到页面）。"""
    out = []
    for c in cmds:
        k = c[0]
        if k in ("M", "L"):
            out.append(k + " " + " ".join(fmt % v for v in (fx(c[1][0]), fy(c[1][1]))))
        elif k == "C":
            out.append("C " + " ".join(fmt % v for v in (
                fx(c[1][0]), fy(c[1][1]), fx(c[2][0]), fy(c[2][1]), fx(c[3][0]), fy(c[3][1]))))
        elif k == "Z":
            out.append("Z")
    return " ".join(out)
