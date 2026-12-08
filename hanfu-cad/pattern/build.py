# -*- coding: utf-8 -*-
"""
对穿交（钱氏墓/钱樟夫妇墓 鸟衔花枝纹缎夹袄）裁片图生成器
右衽 · 单层 · 净版 · 单位 mm

量纲锚点：中国丝绸博物馆修复报告实测
  半臂：袖长 265 / 袖口 195 / 衣长 825 / 摆宽 1150（放量 0.92）/ 单边 710 / 交叠 270
推定（图上标注但几何不自洽，已单列待确认）：
  腋深 395（=衣长-袖根）· 袖根高 395 · 接袖位 600 · 门襟偏角 9.3° · 袖中线偏 5°
"""
import math, os, json, sys

# 随包运行时（isolated 模式）不会把脚本目录放进 sys.path，这里显式加一次
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import seam

# ---- 尺寸参数：可由环境变量 HANFU_PARAMS(JSON) 覆盖，供 sizing.py 一键换码 ----
_DEF = dict(L=825.0, W_HEM=1250.0, EASE=0.92, X_ARM=411.24, Y_ARM=512.0,
            X_SHLD=560.0, SLEEVE_LEN=265.0, CUFF=195.0, NECK=190.0,
            OV=270.0, HEM_RISE=60.0, TILT_DEG=0.0, COL_W=40.0)
P = dict(_DEF)
P.update(json.loads(os.environ.get("HANFU_PARAMS", "{}")))

L          = P["L"]
W_HEM      = P["W_HEM"]
EASE       = P["EASE"]
X_ARM      = P["X_ARM"]
Y_ARM      = P["Y_ARM"]
X_SHLD     = P["X_SHLD"]
SLEEVE_LEN = P["SLEEVE_LEN"]
CUFF       = P["CUFF"]
NECK       = P["NECK"]
OV         = P["OV"]
HEM_RISE   = P["HEM_RISE"]
COL_W      = P["COL_W"]

HALF   = W_HEM / 2.0 * EASE   # 侧缝
X_CUFF = X_SHLD + SLEEVE_LEN  # 袖口外端
S      = 2 * X_CUFF           # 通袖
X_SEAM = min(600.0, X_CUFF)   # 仅作参考线（小码时袖口可能不足 600）
TILT   = math.radians(P["TILT_DEG"])
LAP_DX = OV / 2.0             # 门襟边越中量
NECK_DIP = 0.0
P_HEM  = 760.0                # 兼容旧字段


Y_TOP = L + NECK_DIP


def sleeve_y(x):
    """袖上缘：自肩点起微下垂 0.8°"""
    return Y_TOP - (abs(x) - X_SHLD) * math.tan(TILT)


Y_CUFF_TOP = sleeve_y(X_CUFF)
Y_CUFF_BOT = Y_CUFF_TOP - CUFF

# 袖底弧：腋点 → 下垂低点 → 袖口下缘（官图实测为深凹弧，非常见直线）
U_P0 = (X_ARM, Y_ARM)
U_P1 = (X_ARM + 0.3611 * (X_CUFF - X_ARM), Y_ARM + 0.2105 * (Y_CUFF_BOT - Y_ARM))
U_P2 = (X_ARM + 0.7947 * (X_CUFF - X_ARM), Y_ARM + 0.7018 * (Y_CUFF_BOT - Y_ARM))
U_P3 = (X_CUFF, Y_CUFF_BOT)


def under_y(x, n=400):
    """袖底弧在给定 |x| 处的高度"""
    x = abs(x)
    pts = [_bez(*U_P0, *U_P1, *U_P2, *U_P3, t=i / n) for i in range(n + 1)]
    for (px_, py_) in pts:
        if px_ >= x:
            return py_
    return pts[-1][1]


def _bez(x0, y0, x1, y1, x2, y2, x3, y3, t=0.5):
    mt = 1 - t
    x = mt**3*x0 + 3*mt*mt*t*x1 + 3*mt*t*t*x2 + t**3*x3
    y = mt**3*y0 + 3*mt*mt*t*y1 + 3*mt*t*t*y2 + t**3*y3
    return (x, y)


# ---------- 裁片定义（服饰坐标：x 向右，y 向上，原点=后中缝∩下摆中心） ----------
def _tan(seg, t0=0.0, t1=1.0, h=0.002):
    """三次贝塞尔在参数 t 处的单位切矢"""
    a = _bez(seg[0], seg[1], seg[2], seg[3], max(0.0, t0 - h))
    b = _bez(seg[0], seg[1], seg[2], seg[3], min(1.0, t1 + h))
    return _unit(a, b)


def _cut_at(seg, target, from_end=True, r=40.0, n=4000):
    """在距端点 r 处切分，返回 (保留段, 切点, 切点切矢)"""
    t = 0.0 if not from_end else 1.0
    for i in range(1, n):
        tt = (1 - i / n) if from_end else (i / n)
        q = _bez(seg[0], seg[1], seg[2], seg[3], tt)
        if math.hypot(q[0] - target[0], q[1] - target[1]) >= r:
            t = tt
            break
    if from_end:
        head, _ = split_cubic(seg[0], seg[1], seg[2], seg[3], t)
        return head, head[3], _tan((head[0], head[1], head[2], head[3]), 1.0, 1.0)
    head, _ = split_cubic(seg[0], seg[1], seg[2], seg[3], t)
    return head, head[3], _tan((head[0], head[1], head[2], head[3]), 1.0, 1.0)


def blend(A, tA, B, tB, k=0.92):
    """G1 三次混合：两端切线分别与相邻段一致 → 无折角"""
    d = math.hypot(B[0] - A[0], B[1] - A[1]) / 3.0 * k
    c1 = (A[0] + tA[0] * d, A[1] + tA[1] * d)
    c2 = (B[0] - tB[0] * d, B[1] - tB[1] * d)
    return ("C", c1, c2, B)


def _unit(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy) or 1.0
    return (dx / n, dy / n)


def _off(p, d, r):
    return (p[0] + d[0] * r, p[1] + d[1] * r)


def _bez(p0, p1, p2, p3, t):
    mt = 1 - t
    return (mt**3*p0[0] + 3*mt*mt*t*p1[0] + 3*mt*t*t*p2[0] + t**3*p3[0],
            mt**3*p0[1] + 3*mt*mt*t*p1[1] + 3*mt*t*t*p2[1] + t**3*p3[1])


def split_cubic(p0, p1, p2, p3, t):
    """de Casteljau 精确分割：返回两段三次贝塞尔"""
    def lerp(a, b, u):
        return (a[0] + (b[0] - a[0]) * u, a[1] + (b[1] - a[1]) * u)
    a = lerp(p0, p1, t); b = lerp(p1, p2, t); c = lerp(p2, p3, t)
    d = lerp(a, b, t); e = lerp(b, c, t)
    f = lerp(d, e, t)
    return (p0, a, d, f), (f, e, c, p3)


# 袖底弧：先按 接袖线 精确切分，两片共用同一段曲线 → 无缝、无折线
# 腋点 G1 过渡半径（消除尖角，版型上等价于腋下小圆角）
R_ARM_F = 45.0


def refresh_derived():
    """袖底弧控制点 / 腋点 / 袖口变更后重算全部派生量。
    拟合（fit.py）或逆向注入参数后必须调用，否则裁片函数读到的还是导入时的旧值。"""
    global _T_, U_SEAM, _IN_A, _IN_B, _T_ARM, U_ARM, _SP1, _SP2
    _T_ = 1.0
    for _i in range(1, 4001):
        if _bez(U_P0, U_P1, U_P2, U_P3, _i / 4000)[0] >= X_SEAM:
            _T_ = _i / 4000
            break
    _T_ = _T_ if _T_ else 1.0
    U_SEAM = _bez(U_P0, U_P1, U_P2, U_P3, _T_)
    _IN_A, _IN_B = split_cubic(U_P0, U_P1, U_P2, U_P3, _T_)

    # 腋下圆角：在袖底弧上取距腋点 R 的点 B，弧本身从 B 起算，保证 C1 无缝
    _T_ARM = 1.0
    for _i in range(1, 4001):
        _p = _bez(U_P0, U_P1, U_P2, U_P3, _i / 4000)
        if math.hypot(_p[0] - U_P0[0], _p[1] - U_P0[1]) >= R_ARM_F:
            _T_ARM = _i / 4000
            break
    U_ARM = _bez(U_P0, U_P1, U_P2, U_P3, _T_ARM)
    _SP1, _SP2 = split_cubic(U_P0, U_P1, U_P2, U_P3, _T_ARM)


refresh_derived()


def _arm_junction(sx):
    """返回 (A=侧缝终点, 腋点, B=袖底弧起点)"""
    arm = (sx * X_ARM, Y_ARM)
    din = _unit(arm, (sx * HALF, 20))
    return _off(arm, din, R_ARM_F), arm, (sx * U_ARM[0], U_ARM[1])


def _under_cmds(sx, x_to):
    """袖底弧：从腋下圆角终点 B 走到 x_to，输出精确贝塞尔命令"""
    p0, p1, p2, p3 = _SP2
    if abs(abs(p3[0]) - abs(x_to)) > 0.5:
        tt = None
        for i in range(1, 4000):
            if abs(_bez(p0, p1, p2, p3, i / 4000)[0]) >= abs(x_to):
                tt = i / 4000
                break
        if tt:
            head, _ = split_cubic(p0, p1, p2, p3, tt)
            p0, p1, p2, p3 = head
    return [("C", (sx * p1[0], p1[1]), (sx * p2[0], p2[1]), (sx * p3[0], p3[1]))]


def _sleeve_end(sx):
    """袖底弧（腋下圆角终点 → 袖口下缘前 R 处）"""
    R = 20.0
    head, A_c, tA_c = _cut_at(_SP2, (X_CUFF, Y_CUFF_BOT), True, R)
    p0, p1, p2, p3 = head
    return ([("C", (sx * p1[0], p1[1]), (sx * p2[0], p2[1]), (sx * A_c[0], A_c[1]))],
            (sx * A_c[0], A_c[1]), (sx * tA_c[0], tA_c[1]))


def _cuff_top(sx):
    """袖口竖边 → 袖口上角 → 袖上缘 → 肩点。

    2026-12-08 用户令（与 shuling 同口径）：「上边缘（包括袖口）应该是和肩线共线的直线」。
    原实现是 R=20 圆角 + TILT 0.8°：上角落在 L−20、折点落在 L−3.4（厂商男 M 实测 3.42），
    现改为**直角**，上缘直接就是 y=L 的水平线；TILT_DEG 同步归零（见 _DEF）。"""
    # 段数保持 3（原 L + 圆角C + L）：中间插一个共线点，下游按位置取段的代码不受影响。
    return [("L", (sx * X_CUFF, Y_CUFF_TOP)),
            ("L", (sx * (X_CUFF - 10.0), L)),
            ("L", (sx * X_SHLD, L))]


def back_half():
    """后片半（×2 镜像，后中缝对折）——半臂短袖，袖底斜下并入侧缝"""
    hem = ((0, 0), (200, 5), (400, 30), (HALF, HEM_RISE))
    R = 70.0
    d_side = _unit((HALF, HEM_RISE), (X_ARM, Y_ARM))
    arm = (X_ARM, Y_ARM)
    A_a = _off(arm, d_side, -R)
    B_a = (U_ARM[0], U_ARM[1])
    tB_a = _tan(_SP2, 0.0, 0.0)
    tail, A_c, tA_c = _sleeve_end(1.0)
    cmds = [("M", (0, 0)), ("C", hem[1], hem[2], hem[3]),
            ("L", A_a), blend(A_a, d_side, B_a, tB_a)]
    cmds += tail
    cmds += [blend(A_c, tA_c, (X_CUFF, Y_CUFF_BOT + 20.0), (0.0, 1.0))]
    cmds += _cuff_top(1.0)
    cmds += [("L", (NECK / 2, L)), ("L", (0, L)), ("Z",)]
    return {
        "name": "后片半", "qty": 2, "grain": (0, 1), "cmds": cmds,
        "seams": [[(0, 0), (0, L)]],
        "notches": [arm, (0, 0)],
        "dims": [("L", (0, 0), (0, L), "后中长 %d" % round(L)),
                 ("L", (0, HEM_RISE), (HALF, HEM_RISE), "摆半宽 %d / 起翘 %d" % (round(HALF), round(HEM_RISE))),
                 ("L", (X_ARM, Y_ARM), (X_ARM, L), "腋深 %d" % round(L - Y_ARM)),
                 ("L", (X_CUFF + 45, Y_CUFF_BOT), (X_CUFF + 45, Y_CUFF_TOP), "袖口 %d" % round(CUFF))],
    }


def front_panel():
    """前片（×2 镜像；右衽时穿着者左片为外襟）——半臂短袖"""
    hem = ((LAP_DX, 0), (-200, 5), (-400, 30), (-HALF, HEM_RISE))
    R = 70.0
    d_side = _unit((-HALF, HEM_RISE), (-X_ARM, Y_ARM))
    arm = (-X_ARM, Y_ARM)
    A_a = _off(arm, d_side, -R)
    B_a = (-U_ARM[0], U_ARM[1])
    tb = _tan(_SP2, 0.0, 0.0)
    tail, A_c, tA_c = _sleeve_end(-1.0)
    cmds = [("M", (0, L)), ("L", (LAP_DX, 0)), ("C", hem[1], hem[2], hem[3]),
            ("L", A_a), blend(A_a, d_side, B_a, (-tb[0], tb[1]))]
    cmds += tail
    cmds += [blend(A_c, tA_c, (-X_CUFF, Y_CUFF_BOT + 20.0), (0.0, 1.0))]
    cmds += _cuff_top(-1.0)
    cmds += [("L", (0, L)), ("Z",)]
    return {
        "name": "前片", "qty": 2, "grain": (math.sin(math.radians(9.3)), -math.cos(math.radians(9.3))),
        "cmds": cmds,
        "seams": [],
        "notches": [arm],
        "dims": [("L", (-HALF, -60), (LAP_DX, -60), "单边摆宽 %d" % round(HALF + LAP_DX)),
                 ("L", (LAP_DX, -130), (0, -130), "越中 %d" % round(LAP_DX)),
                 ("A", (0, L), (LAP_DX, 0), "门襟偏 9.3°")],
    }


def collar_band(width=None):
    """领缘条（领襟一体，直丝）：前门襟 825×2 + 后领弧 ≈200，整条不断开。

    成品宽 C = COL_W；**裁宽 = 2C**，沿长度中线对折（中线只画不裁，缝份 0）。
    """
    finish = width or 40.0
    width = 2.0 * finish
    total = 2 * L + 200.0
    return {
        "name": "领缘条", "qty": 1, "grain": (1, 0),
        "cmds": [("M", (0, 0)), ("L", (total, 0)), ("L", (total, width)), ("L", (0, width)), ("Z",)],
        "seams": [],
        "marks": [[(0.0, finish), (total, finish)]],
        "notches": [(L, 0), (L + 200, 0)],
        "dims": [("L", (0, -70), (total, -70), "总长 %d × 裁宽 %d（成品 %d，沿点划线对折）"
                  % (round(total), round(width), round(finish)))],
    }


def triangle(h, w=95.0, name="三角拼接"):
    return {
        "name": name, "qty": 1, "grain": (0, 1),
        "cmds": [("M", (0, 0)), ("L", (w, 0)), ("L", (0, h)), ("Z",)],
        "seams": [], "notches": [], "dims": [("L", (-60, 0), (-60, h), "高 %d " % h)],
    }


def tie(length=200.0, width=20.0):
    return {
        "name": "系带", "qty": 2, "grain": (1, 0),
        "cmds": [("M", (0, 0)), ("L", (length, 0)), ("L", (length, width)), ("L", (0, width)), ("Z",)],
        "seams": [], "notches": [],
        "dims": [("L", (0, -60), (length, -60), "裁 %d×%d（成品 %d×%d，四边各放 10）"
                  % (round(length + 20), round(width + 20), round(length), round(width)))],
    }


def hem_facing(length=None, width=30.0):
    length = length or (2 * HALF)
    return {
        "name": "下摆绢衬条", "qty": 1, "grain": (1, 0),
        "cmds": [("M", (0, 0)), ("L", (length, 0)), ("L", (length, width)), ("L", (0, width)), ("Z",)],
        "seams": [], "notches": [],
        "dims": [("L", (0, -60), (length, -60), "裁 %d×%d（成品 %d×%d，四边各放 10）"
                  % (round(length + 20), round(width + 20), round(length), round(width)))],
    }


PIECES = [
    back_half(),
    front_panel(),
    collar_band(COL_W),
    triangle(170, name="三角拼接 A"),
    triangle(140, name="三角拼接 B"),
    tie(),
    hem_facing(),
]


# ---------- 分边缝份（接布 10 / 自由边 20 / 折边 0；小构件按工艺逐边写） ----------
# 边序＝可画段顺序（L/C 各一段，Z 收尾也算一段），与 seam.flatten 一一对应。
#   后片半：摆 20｜侧缝 10｜腋弧 10｜袖底 10｜袖口圆角 10｜袖口 20｜袖口上角 10｜袖上缘 10｜肩线 10｜后领口 10｜后中缝 10
#   前片  ：门襟边 10（领缘条沿整条门襟缝上去，不是自由边）｜摆 20｜侧缝 10｜腋弧 10｜袖底 10｜袖口圆角 10｜袖口 20｜袖口上角 10｜袖上缘 10｜肩线＋领口 10
#   领缘条：装领边 10｜端 10｜对折边 0｜端 10
#   小构件：三角 3 边、系带 4 边、绢衬条 4 边，都是「要缝的边」= 10（无对折边，裁宽即含两侧缝份）
EDGE_KIND = {
    "后片半": ["free", "seam", "seam", "seam", "seam", "free", "seam", "seam", "seam", "seam", "seam"],
    "前片": ["seam", "free", "seam", "seam", "seam", "seam", "free", "seam", "seam", "seam"],
    "领缘条": ["seam", "seam", "fold", "seam"],
    "三角拼接 A": ["seam", "seam", "seam"],
    "三角拼接 B": ["seam", "seam", "seam"],
    "系带": ["seam", "seam", "seam", "seam"],
    "下摆绢衬条": ["seam", "seam", "seam", "seam"],
}

for _p in PIECES:
    _p["edge_kind"] = EDGE_KIND[_p["name"]]
    _net, _cut, _cinfo = seam.allow_polygon(_p["cmds"], _p["edge_kind"])
    _ok, _msgs = seam.self_check(_net, _cut, _p["edge_kind"])
    _p["cmds_cut"] = seam.cmds_of(_cut)          # 毛样（含缝份）
    _p["seam_info"] = dict(ok=_ok, msgs=_msgs, segments=_cinfo["segments"])
    if not _ok:
        raise SystemExit("缝份自检失败 %s：%s" % (_p["name"], "；".join(_msgs)))


# ---------- 几何工具 ----------
def flat(cmds):
    """把 cmds 展开成带控制点的点列表（y 取反，转 SVG 坐标）"""
    pts = []
    for c in cmds:
        if c[0] == "M":
            pts.append((c[1][0], -c[1][1]))
        elif c[0] == "L":
            pts.append((c[1][0], -c[1][1]))
        elif c[0] == "C":
            for p in c[1:]:
                pts.append((p[0], -p[1]))
        elif c[0] == "Q":
            for p in c[1:]:
                pts.append((p[0], -p[1]))
    return pts


def bbox(cmds):
    pts = flat(cmds)
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return min(xs), min(ys), max(xs), max(ys)


def poly_svg(cmds, ox, oy):
    """cmds → SVG 坐标的采样折线（用 seam.flatten 的采点，C 已按弦高离散）"""
    pts = []
    for a, b, seg in seam.flatten(cmds):
        if not pts:
            pts.append((a[0] + ox, oy - a[1]))
        for q in seg[1:]:
            pts.append((q[0] + ox, oy - q[1]))
    return pts


def _inside(pt, pts):
    x, y = pt
    ins = False
    for i in range(len(pts)):
        x0, y0 = pts[i]
        x1, y1 = pts[(i + 1) % len(pts)]
        if (y0 > y) != (y1 > y):
            if x0 + (y - y0) * (x1 - x0) / (y1 - y0) > x:
                ins = not ins
    return ins


def _ray_span(a, d, pts):
    """从 a 沿 ±d 到轮廓的距离（负向, 正向）"""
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
    return (0.0 if tm > 1e8 else tm), (0.0 if tp > 1e8 else tp)


def _seg_dist(pt, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    L2 = dx * dx + dy * dy
    t = 0.0 if L2 < 1e-12 else max(0.0, min(1.0, ((pt[0] - a[0]) * dx + (pt[1] - a[1]) * dy) / L2))
    return math.dist(pt, (a[0] + t * dx, a[1] + t * dy))


def grain_anchor(p, poly):
    """优先 grain_at；否则取 bbox 中心，不在片内就沿中线扫"""
    if p.get("grain_at"):
        return (p["grain_at"][0] + p["_ox"], p["_oy"] - p["grain_at"][1])
    x0, y0, x1, y1 = p["_box"]
    cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    if _inside((cx, cy), poly):
        return cx, cy
    ys = [q[1] for q in poly]
    for frac in (0.5, 0.4, 0.6, 0.3, 0.7):
        yy = min(ys) + (max(ys) - min(ys)) * frac
        row = sorted(q[0] for q in poly if abs(q[1] - yy) < 2.0)
        if len(row) >= 2:
            return (row[0] + row[-1]) / 2.0, yy
    return cx, cy


def avoid_marks(anchor, d, p, poly, gap=26.0):
    """纱向线与对折线重合时沿法向挪开（仍须落在片内）"""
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
                if _inside(cand, poly):
                    return cand
    return anchor


def grain_shift(a, b, d, p, poly, gap=40.0):
    """纱向线与某条尺寸线平行且贴得太近时，整体沿法向让开（两端仍须在片内）。"""
    nx, ny = -d[1], d[0]
    L = math.dist(a, b)
    for dm in p.get("dims") or []:
        if dm[0] != "L":
            continue
        q = ((dm[1][0] + dm[2][0]) / 2.0 + p["_ox"],
             p["_oy"] - (dm[1][1] + dm[2][1]) / 2.0)
        dist = abs((q[0] - a[0]) * nx + (q[1] - a[1]) * ny)
        t = (q[0] - a[0]) * d[0] + (q[1] - a[1]) * d[1]
        if dist >= gap or not (-20.0 <= t <= L + 20.0):
            continue
        for sgn in (1, -1):
            na = (a[0] + nx * gap * 1.4 * sgn, a[1] + ny * gap * 1.4 * sgn)
            nb = (b[0] + nx * gap * 1.4 * sgn, b[1] + ny * gap * 1.4 * sgn)
            if _inside(na, poly) and _inside(nb, poly):
                return na, nb
    return a, b


def path_d(cmds, ox, oy):
    out = []
    for c in cmds:
        if c[0] == "M":
            out.append("M %.1f %.1f" % (c[1][0] + ox, -c[1][1] + oy))
        elif c[0] == "L":
            out.append("L %.1f %.1f" % (c[1][0] + ox, -c[1][1] + oy))
        elif c[0] == "C":
            a, b, e = c[1], c[2], c[3]
            out.append("C %.1f %.1f %.1f %.1f %.1f %.1f" % (
                a[0] + ox, -a[1] + oy, b[0] + ox, -b[1] + oy, e[0] + ox, -e[1] + oy))
        elif c[0] == "Q":
            a, e = c[1], c[2]
            out.append("Q %.1f %.1f %.1f %.1f" % (a[0] + ox, -a[1] + oy, e[0] + ox, -e[1] + oy))
        elif c[0] == "Z":
            out.append("Z")
    return " ".join(out)


# ---------- 排版 ----------
GAP = 160.0
MARGIN = 120.0
MIN_SLOT = 340.0
MAXW = 2100.0

placed = []
cur_x = MARGIN
cur_y = MARGIN
row_h = 0.0

for p in PIECES:
    x0, y0, x1, y1 = bbox(p.get("cmds_cut") or p["cmds"])
    w, h = x1 - x0, y1 - y0
    slot = max(w, MIN_SLOT)
    if cur_x + slot > MAXW + MARGIN and cur_x > MARGIN:
        cur_x = MARGIN
        cur_y += row_h + GAP
        row_h = 0.0
    ox = cur_x - x0
    oy = cur_y - y0
    p["_ox"], p["_oy"] = ox, oy
    p["_box"] = (cur_x, cur_y, cur_x + w, cur_y + h)
    p["_slot"] = (cur_x, cur_x + slot)
    placed.append(p)
    cur_x += slot + GAP
    row_h = max(row_h, h)

BODY_H = cur_y + row_h
TITLE_H = 380.0
TOTAL_W = MAXW + MARGIN
TOTAL_H = BODY_H + MARGIN + 120.0 + TITLE_H

# ---------- SVG ----------
BLACK = "#1a1a1a"
RED = "#c0392b"
BLUE = "#1f5fa8"
GRAY = "#8a8a8a"

s = []
s.append('<?xml version="1.0" encoding="UTF-8"?>')
s.append('<svg xmlns="http://www.w3.org/2000/svg" width="%dmm" height="%dmm" viewBox="0 0 %d %d">' % (TOTAL_W, TOTAL_H, TOTAL_W, TOTAL_H))
s.append('<title>对穿交 · 钱氏墓 鸟衔花枝纹缎夹袄 · 裁片图（右衽·单层·净版·mm）</title>')
s.append('<rect width="100%" height="100%" fill="#ffffff"/>')
s.append('<defs><marker id="ga" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6"'
         ' orient="auto-start-reverse"><path d="M1 1L9 5L1 9" fill="none" stroke="%s" stroke-width="1.2"/></marker></defs>' % BLACK)
s.append('<g id="NET" stroke="%s" stroke-width="1.4" fill="none" stroke-dasharray="16 10">' % BLUE)
for p in placed:
    s.append('  <path d="%s"/>' % path_d(p["cmds"], p["_ox"], p["_oy"]))
s.append('</g>')

s.append('<g id="OUTLINE" stroke="%s" stroke-width="2" fill="none" stroke-linejoin="round">' % BLACK)
for p in placed:
    s.append('  <path id="%s_ot" data-qty="%d" d="%s"/>' % (p["name"], p["qty"],
             path_d(p.get("cmds_cut") or p["cmds"], p["_ox"], p["_oy"])))
s.append('</g>')

s.append('<g id="STITCH" stroke="%s" stroke-width="1.2" fill="none" stroke-dasharray="18 8">' % BLUE)
for p in placed:
    for seg in p["seams"]:
        s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (seg[0][0] + p["_ox"], -seg[0][1] + p["_oy"],
                                                             seg[1][0] + p["_ox"], -seg[1][1] + p["_oy"]))
s.append('</g>')

s.append('<g id="FOLD" stroke="%s" stroke-width="1.8" fill="none" stroke-dasharray="30 8 6 8">' % BLUE)
for p in placed:
    for mk in p.get("marks") or []:
        s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (
            mk[0][0] + p["_ox"], -mk[0][1] + p["_oy"],
            mk[-1][0] + p["_ox"], -mk[-1][1] + p["_oy"]))
s.append('</g>')

s.append('<g id="GRAIN" stroke="%s" stroke-width="1.4" fill="%s">' % (BLACK, BLACK))
for p in placed:
    gx, gy = p["grain"]
    n = math.hypot(gx, gy) or 1.0
    gx, gy = gx / n, -gy / n                     # 服装 y 向上 → 页面 y 向下
    poly = poly_svg(p.get("cmds_cut") or p["cmds"], p["_ox"], p["_oy"])
    ax, ay = grain_anchor(p, poly)
    ax, ay = avoid_marks((ax, ay), (gx, gy), p, poly)
    tm, tp = _ray_span((ax, ay), (gx, gy), poly)
    ln = min(max(120.0, 0.62 * (tm + tp)), 520.0)
    sm = min(ln * 0.5, max(20.0, tm - 20.0))
    sp = min(ln * 0.5, max(20.0, tp - 20.0))
    a = (ax - gx * sm, ay - gy * sm)
    b = (ax + gx * sp, ay + gy * sp)
    a, b = grain_shift(a, b, (gx, gy), p, poly)
    s.append('  <path d="M %.1f %.1f L %.1f %.1f" marker-start="url(#ga)" marker-end="url(#ga)"/>'
             % (a[0], a[1], b[0], b[1]))
    rot = math.degrees(math.atan2(gy, gx))
    if rot > 90:
        rot -= 180
    elif rot < -90:
        rot += 180
    _nx0, _ny0, _nx1, _ny1 = bbox(p["cmds"])
    if min(_nx1 - _nx0, _ny1 - _ny0) >= 120:
        mx, my = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0    # 字落在让开后的线中段
        s.append('  <text x="%.1f" y="%.1f" font-size="22" text-anchor="middle" stroke="none"'
                 ' opacity="0.85" transform="rotate(%.1f %.1f %.1f)">经向</text>'
                 % (mx + 2, my - 6, rot, mx + 2, my - 6))
s.append('</g>')

s.append('<g id="NOTCH" stroke="%s" stroke-width="2.4">' % RED)
for p in placed:
    for n in p["notches"]:
        nx, ny = n[0] + p["_ox"], -n[1] + p["_oy"]
        s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (nx - 9, ny - 9, nx + 9, ny + 9))
s.append('</g>')

s.append('<g id="DIM" stroke="%s" stroke-width="0.9" fill="%s" font-family="sans-serif" font-size="26">' % (GRAY, GRAY))
for p in placed:
    for d in p["dims"]:
        a, b, txt = d[1], d[2], d[3]
        ax, ay = a[0] + p["_ox"], -a[1] + p["_oy"]
        bx, by = b[0] + p["_ox"], -b[1] + p["_oy"]
        if d[0] == "L":
            s.append('  <path d="M %.1f %.1f L %.1f %.1f" marker-start="url(#a)" marker-end="url(#a)"/>' % (ax, ay, bx, by))
            mx, my = (ax + bx) / 2, (ay + by) / 2
            rot = math.degrees(math.atan2(by - ay, bx - ax))
            vert = abs(rot) > 45
            if vert:
                rot += 180 if rot > 0 else 0
            tx = mx + (20 if vert else 0)
            ty2 = my - (0 if vert else 20)
            s.append('  <text x="%.1f" y="%.1f" text-anchor="middle" transform="rotate(%.1f %.1f %.1f)">%s</text>' % (tx, ty2, rot, mx, my, txt))
        else:
            s.append('  <text x="%.1f" y="%.1f" text-anchor="middle" fill="%s">%s</text>' % ((ax + bx) / 2 + 30, (ay + by) / 2, RED, txt))
s.append('</g>')

s.append('<g id="LABEL" fill="%s" font-family="sans-serif">' % BLACK)
for i, p in enumerate(placed):
    sx0, sx1 = p["_slot"]
    x0, y0 = p["_box"][0], p["_box"][1]
    s.append('  <text x="%.1f" y="%.1f" font-size="30" font-weight="500">%02d %s ×%d</text>' % (x0, y0 - 30, i + 1, p["name"], p["qty"]))
s.append('</g>')

# ---------- 图框 + 100mm 校验标尺 ----------
ty = BODY_H + MARGIN            # 与片区留出一整条 MARGIN，给最下一排的尺寸文字
s.append('<g id="BLOCK" stroke="%s" stroke-width="1.6" fill="none">' % BLACK)
s.append('  <rect x="%.1f" y="%.1f" width="%.1f" height="%.1f"/>' % (MARGIN, ty, TOTAL_W - 2 * MARGIN, TITLE_H - 80))
s.append('</g>')
s.append('<g font-family="sans-serif" fill="%s">' % BLACK)
s.append('  <text x="%.1f" y="%.1f" font-size="38" font-weight="500">对穿交 · 明制 鸟衔花枝纹缎夹袄（右衽）裁片图</text>' % (MARGIN + 30, ty + 60))
s.append('  <text x="%.1f" y="%.1f" font-size="26">依据：无锡七房桥钱樟夫妇墓出土实物 · 中国丝绸博物馆修复报告   ｜   单位 mm   ｜   含缝份（接布 10／自由边 20／折边 0）   ｜   单层   ｜   半臂短袖   ｜   v6.0</text>' % (MARGIN + 30, ty + 105))
s.append('  <text x="%.1f" y="%.1f" font-size="26">衣长 %d   ｜   平铺摆宽 %d（放量 %.2f）   ｜   单边摆宽 %d   ｜   交叠 %d   ｜   袖口 %d</text>' % (
    MARGIN + 30, ty + 145, round(L), round(2 * HALF), EASE,
    round(HALF + LAP_DX), round(2 * LAP_DX), round(CUFF)))
s.append('</g>')
bx0 = MARGIN + 30
by0 = ty + 235
s.append('<g id="SCALE" stroke="%s" stroke-width="2" fill="none">' % BLACK)
for k in range(11):
    hh = 26 if k % 5 == 0 else 14
    s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (bx0 + k * 100, by0, bx0 + k * 100, by0 - hh))
s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (bx0, by0, bx0 + 1000, by0))
s.append('</g>')
s.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="24" fill="%s">100mm 校验标尺（打印后实测，误差应 ≤0.5mm）</text>' % (bx0, by0 + 42, BLACK))

s.append('<defs><marker id="a" viewBox="0 0 10 10" refX="5" refY="5" markerWidth="6" markerHeight="6" orient="auto-start-reverse"><path d="M1 1L9 5L1 9" fill="none" stroke="%s" stroke-width="1.2"/></marker></defs>' % GRAY)
s.append('</svg>')

out_dir = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "pattern")
os.makedirs(out_dir, exist_ok=True)
fp = os.environ.get("HANFU_OUT") or os.path.join(out_dir, "对穿交_右衽_裁片图.svg")
os.makedirs(os.path.dirname(fp), exist_ok=True)
open(fp, "w", encoding="utf-8").write("\n".join(s))

# ---- 供 CAD 出图使用的几何侧车（JSON） ----
_side = fp.rsplit(".", 1)[0] + ".pieces.json"
json.dump({
    "params": P,
    "resolved": {"L": L, "HALF": HALF, "X_ARM": X_ARM, "Y_ARM": Y_ARM, "X_SHLD": X_SHLD,
                 "X_CUFF": X_CUFF, "SLEEVE_LEN": SLEEVE_LEN, "CUFF": CUFF,
                 "Y_CUFF_TOP": Y_CUFF_TOP, "Y_CUFF_BOT": Y_CUFF_BOT,
                 "NECK": NECK, "OV": OV, "LAP_DX": LAP_DX, "HEM_RISE": HEM_RISE},
    "canvas": [TOTAL_W, TOTAL_H],
    "pieces": [{"name": p["name"], "qty": p["qty"], "ox": p["_ox"], "oy": p["_oy"],
                "box": list(p["_box"]), "cmds": p["cmds"], "cmds_cut": p["cmds_cut"],
                "edge_kind": p["edge_kind"], "seam_info": p["seam_info"],
                "grain": list(p["grain"]), "grain_at": list(p["grain_at"]) if p.get("grain_at") else None,
                "notches": [list(n) for n in p["notches"]]} for p in placed],
}, open(_side, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

info = {
    "file": fp, "size": [round(TOTAL_W, 1), round(TOTAL_H, 1)],
    "params": {"L": L, "S": S, "W_HEM": W_HEM, "P_HEM": P_HEM, "OV": OV, "CUFF": CUFF,
               "NECK": NECK, "X_ARM": X_ARM, "Y_ARM": Y_ARM, "X_SEAM": X_SEAM,
               "X_CUFF": X_CUFF, "LAPEL_ANGLE": 9.3, "TILT": 5.0},
    "pieces": [{"name": p["name"], "qty": p["qty"], "w": round(p["_box"][2] - p["_box"][0], 1),
                "h": round(p["_box"][3] - p["_box"][1], 1)} for p in placed],
}
print(json.dumps(info, ensure_ascii=False, indent=1))
