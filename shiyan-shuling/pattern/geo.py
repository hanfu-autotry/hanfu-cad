# -*- coding: utf-8 -*-
"""试验竖领浅交襟 · 前片几何（逐步构建）

底：**厂商基准**（hanfu-cad 的 vendor profile，男 M）**模板原衣长 L=770**。
    「衣长缩短 5cm」的改动已撤销，L 不再覆盖。由 `hanfu-cad/pattern/build.py`
    按 sizing.params(男, M, vendor) 原参数生成，结果冻结在本目录
    `_base_vendor_L770.pieces.json`，**只读**。
    **不再使用文物基准**（artifact：衣长 825 / 肩点 560 / 领缘 40 / 门襟偏 9.3°）。

坐标：服饰坐标，x 向右、y 向上，原点 = 后中缝 ∩ 下摆中心。单位 mm。

第 1 步：解析构造 P1、P2（a、b 待定，不从截图量）。
第 2 步：赋值 VP2 = 5cm = 50mm（沿门襟边）；VP1 = 后领口半宽 95mm ⇒ a = 95、b = 50。
         （2026-11-29 修订：原「VP1 = VP2 = 5cm ⇒ a = b = 50」作废。领条后段 P₁→P₁′
          必须等于后片后领口 2×95 = 190，P₁ 因此由后领口反推，不由 5cm 约束定。）
第 3 步：连接 P1P2 作为「新领口」；前片左右镜像同步，按前片 + 后片出平铺线稿（为第 4 步备图）。
         **2026-11-11 11:48 修正**：P1P2 改为**圆心角 60°** 的解析圆弧（P₁/P₂ 端点不动、
         弦长不变 ⇒ R = 弦长 = 76.5732mm，圆心由弦解析确定、取凹向下摆一支）。
第 4 步：上领子；领子＝等高 30mm 连续竖起，A 在 P₁ 右上方；
         **2026-11-11 11:48 修正**：上领缘采用**直线折线** B→A→A′→B′（撤销三段圆弧），
         下缘＝第 3 步 60° 弧。
第 5 步：领子按衣片分三块（①左襟 / ②后片 / ③右襟＝左襟镜像），
         边缘曲线用出图脚本的三次贝塞尔 C，面积＝格林线积分。
第 6 步：根据共边把领条做成**一条带状**——三段沿共边 P₁A / P₁′A′ 翻折展开相接，
         两端 P₂B / P₂′B′ 分开、**首尾不接**，展开后不自交。
         定稿落成模板 `pattern/_tpl.pieces.json`（由 `pattern/save_template.py` 生成）。

注意（模板本身的不平行，未自行修正）：build.py 的 grain 硬编码 9.3° 方向
（那是文物基准 L=825 的门襟偏角），而门襟边方向由 (LAP_DX, L) 决定；
厂商基准 L=770 时 θ=9.9443°，两者仍不平行，见 GRAIN_CROSS。
"""
import json
import math
import os

import seam    # 分边缝份（毛样＝净样外扩）
import sheet   # 出图脚本：复用 sample() 的贝塞尔采样做面积数值交叉验证（不修改它）

HERE = os.path.dirname(os.path.abspath(__file__))
TPL_PATH = os.path.join(HERE, "_base_vendor_L770.pieces.json")
TPL = json.load(open(TPL_PATH, encoding="utf-8"))

# ── 旋钮（studio 的 patterns.json knobs；子程序用 HANFU_PARAMS 收覆盖）──────────
# 父程序 make.py 在 import 之前把 --params 写进 HANFU_PARAMS；这里在**模块加载时**
# 一次性解析，后面的常数（ARC_RADIUS / COLLAR_H / KNOB_XUR / KNOB_JY）全部由它派生，
# 所以改旋钮＝按同一套解析式重新算一遍，不是「先画好再挪数」。
# 值域与 patterns.json 的 knobs 一一对应；CLI 传越界值直接报错，不静默夹紧。
KNOB_DEFS = {
    "ARC_R":    dict(label="领口弧半径 r", default=180.0, min=120.0, max=400.0),
    "COLLAR_W": dict(label="领条宽（＝立起高）", default=30.0, min=20.0, max=60.0),
    "PLACKET_W": dict(label="门襟缘边宽（单层）", default=30.0, min=10.0, max=60.0),
    "XUR":      dict(label="续衽越中量", default=135.0, min=0.0, max=300.0),
    "JY":       dict(label="襟点 J 高度", default=60.0, min=0.0, max=400.0),
}


def _read_knobs():
    """HANFU_PARAMS → 旋钮值；未知键 / 越界都在加载期报错（不造假滑杆）。"""
    raw = os.environ.get("HANFU_PARAMS") or "{}"
    try:
        ov = json.loads(raw)
    except ValueError:
        raise SystemExit("HANFU_PARAMS 不是合法 JSON：%r" % raw)
    if not isinstance(ov, dict):
        raise SystemExit("HANFU_PARAMS 必须是 JSON 对象")
    bad = sorted(set(ov) - set(KNOB_DEFS))
    if bad:
        raise SystemExit("未知旋钮 %s；这个版型可用：%s"
                         % ("、".join(bad), "、".join(sorted(KNOB_DEFS))))
    out = {}
    for k, d in KNOB_DEFS.items():
        v = float(ov.get(k, d["default"]))
        if not (d["min"] - 1e-9 <= v <= d["max"] + 1e-9):
            raise SystemExit("旋钮 %s=%.1f 超出范围 [%.0f, %.0f]"
                             % (k, v, d["min"], d["max"]))
        out[k] = v
    return out


_KNOB = _read_knobs()


def knob(key):
    """当前旋钮值（模块加载时已按值域校验）。"""
    return _KNOB[key]


def knob_params():
    """回给父程序做滑杆基准：当前几何真正在用的四个旋钮值。"""
    return dict(ARC_R=ARC_RADIUS, COLLAR_W=COLLAR_H, PLACKET_W=KNOB_PLACKET_W,
                XUR=KNOB_XUR, JY=KNOB_JY)


# ---- 口径 ----
PROFILE = "vendor"      # 厂商基准（不是 artifact 文物基准）
SIZE = "M"              # 厂商表为男装，默认中码
L_VENDOR = 770.0        # 厂商基准 M 模板原衣长（衣长改动已撤销）


# ── 袖上缘抬到肩线（用户 2026-12-08 22:1x 令）────────────────────────
# 用户：「上边缘（包括袖口）应该是和肩线共线的直线」「全部抬到 770」。
# 模板的上缘在袖口端有一段塌陷（袖口上角 y=746.3、折点 y=766.58，比肩线低 3.4），
# 合片后 x=530 处冒出一个 +3.42 的凸台，把袖口切成 793.7 / 746.3 两段。
# 处理：把「|x| ≥ 500 且 y > 700」的点（含三次贝塞尔控制点，即折点那一小段）全部抬到 y=L，
#       于是袖口上角 =(550, 770)、折点 =(530, 770)，上缘成为 y=770 的一条直线。
SLEEVE_TOP_XMIN = 500.0
SLEEVE_TOP_YLO = 700.0


def _flatten_sleeve_top(cmds, y=None, xmin=SLEEVE_TOP_XMIN, ylo=SLEEVE_TOP_YLO):
    """把袖上缘（含袖口上角、折点及其中间控制点）全部抬到肩线 y=L。"""
    y = float(TPL["params"]["L"]) if y is None else float(y)
    out = []
    for c in cmds:
        if c[0] == "Z":
            out.append(["Z"])
            continue
        pts = []
        for q in c[1:]:
            x, yy = q[0], q[1]
            if abs(x) >= xmin and yy > ylo:
                yy = y
            pts.append([x, yy])
        out.append([c[0]] + pts)
    return out


def front_piece():
    """只读地取模板前片（深拷贝，绝不写回模板）；袖上缘已抬到肩线。"""
    for p in TPL["pieces"]:
        if p["name"] == "前片":
            q = json.loads(json.dumps(p))
            q["cmds"] = _flatten_sleeve_top(q["cmds"])
            return q
    raise KeyError("模板里没有「前片」")


def back_piece():
    """只读地取模板「后片半」（深拷贝，绝不写回模板）；袖上缘已抬到肩线。"""
    for p in TPL["pieces"]:
        if p["name"] == "后片半":
            q = json.loads(json.dumps(p))
            q["cmds"] = _flatten_sleeve_top(q["cmds"])
            return q
    raise KeyError("模板里没有「后片半」")


_FRONT = front_piece()
_BACK = back_piece()
_P = TPL["params"]

# ---- 已知量（全部来自模板参数，没有一个是量图量来的） ----
L        = _P["L"]            # 770  衣长（模板原值）= 顶边 y
LAP_DX   = _P["OV"] / 2.0    # 135  门襟边越中量
X_SHLD   = _P["X_SHLD"]      # 285  肩点（顶边左端 |x|）
NECK     = _P["NECK"]        # 190  本步不用，留档
OV       = _P["OV"]          # 270  交叠


def _unit(v):
    n = math.hypot(v[0], v[1]) or 1.0
    return (v[0] / n, v[1] / n)


# ---- 三个顶点：顶边（肩线）两端 + 门襟边下端 ----
V = (0.0, L)                  # 顶边右端 = 门襟边上端 = 前中缝顶点
S = (-X_SHLD, L)              # 肩点，顶边左端
H = (LAP_DX, 0.0)            # 门襟边下端（越中 LAP_DX）

# ---- 两条边的方程（P1、P2 各自所在的直线） ----
E_TOP = (-1.0, 0.0)                          # 顶边单位方向：V → S
U_LAP = _unit((H[0] - V[0], H[1] - V[1]))   # 门襟边单位方向：V → H
LEN_TOP = math.dist(V, S)                     # 285
LEN_LAP = math.dist(V, H)                     # √(770²+135²) = 781.74…
THETA   = math.degrees(math.atan2(LAP_DX, L))    # 9.9443°
# 续衽左缘方向（2026-12-09 用户定）：**平行于原生前片外缘**，但在**续衽那一侧**取镜像方向 ——
#   「如果是右片续衽，应该相对垂线向左偏，反之同理」。
#   原生前片外缘 V(0,770)→H(135,0) 的方向为 (+0.17269, −0.98498)（向下偏右）；
#   续衽在 x<0 一侧（右片外襟），取 (−0.17269, −0.98498)（向下偏左），与 ming 的 HH1 同向（越往下越外）。
XUREN_EDGE_DIR = (-U_LAP[0], U_LAP[1])
ANGLE_V = 90.0 + THETA                       # 顶边与门襟边在 V 处夹角 = 99.9443°

# 模板布纹：build.py 硬编码的 9.3° 方向，与厂商基准门襟边不平行。
GRAIN = tuple(_FRONT["grain"])
GRAIN_CROSS = GRAIN[0] * U_LAP[1] - GRAIN[1] * U_LAP[0]


# ---- 第 1 步：P1、P2 的解析构造 ----
#   P1(a) = V + a·E_TOP ,  a ∈ [0, LEN_TOP] ,  a 待定
#   P2(b) = V + b·U_LAP ,  b ∈ [0, LEN_LAP] ,  b 待定
def P1(a):
    return (V[0] + a * E_TOP[0], V[1] + a * E_TOP[1])


def P2(b):
    return (V[0] + b * U_LAP[0], V[1] + b * U_LAP[1])


def _cross(u, v):
    return u[0] * v[1] - u[1] * v[0]


def line_param(p0, d0, p1, d1):
    """解析求交：直线 p0+s·d0 与 p1+t·d1 → (s, t)；平行/重合返回 None。
    纯 2×2 线性方程组（克拉默法则），不做数值搜索、不量图。"""
    den = _cross(d0, d1)
    if abs(den) < 1e-12:
        return None
    w = (p1[0] - p0[0], p1[1] - p0[1])
    return (_cross(w, d1) / den, _cross(w, d0) / den)


def construct_from_neckline(Q, d):
    """构造法则（第 1 步只定义，不调用）：
    后续一旦给定领口线 ℓ（过 Q、方向 d），
        P1 = ℓ ∩ 顶边   → a
        P2 = ℓ ∩ 门襟边 → b
    两点随即由解析求交唯一确定，不需要任何量图。"""
    r1 = line_param(V, E_TOP, Q, d)
    r2 = line_param(V, U_LAP, Q, d)
    if r1 is None or r2 is None:
        return None
    P2v = P2(r2[0])
    # 2026-12-07 第 1 步（用户令）：把领口弧的**下端点 P₂ 移到中缝 x=0**，圆心角可随之变。
    P2v = (0.0, P2v[1])
    return dict(a=r1[0], b=r2[0], P1=P1(r1[0]), P2=P2v)


# ---- 第 1 步数据：符号点，value 一律 null ----
def step1_data():
    return {
        "step": 1,
        "scope": "02 前片 ×2（只做前片）",
        "basis": {
            "profile": PROFILE, "size": SIZE,
            "L_vendor": L_VENDOR, "L": L,
            "template": os.path.basename(TPL_PATH),
            "note": "厂商基准男 M 模板原衣长 770；衣长缩短 5cm 的改动已撤销，L 未覆盖；由 build.py 生成",
            "readonly": True, "geometry_changed": False,
        },
        "vertices": {
            "V": {"xy": list(V), "meaning": "顶边右端 = 门襟边上端 = 前中缝顶点"},
            "S": {"xy": list(S), "meaning": "肩点，顶边左端"},
            "H": {"xy": list(H), "meaning": "门襟边下端（越中 LAP_DX）"},
        },
        "edges": {
            "top": {"from": list(V), "to": list(S), "unit_dir": list(E_TOP),
                    "length": LEN_TOP,
                    "equation": "y = L = %.0f, x ∈ [%.0f, 0]" % (L, -LEN_TOP)},
            "lap": {"from": list(V), "to": list(H), "unit_dir": list(U_LAP),
                    "length": LEN_LAP,
                    "equation": "P = V + b·(%.0f,−%.0f)/%.4f, b ∈ [0, %.2f]"
                                % (LAP_DX, L, LEN_LAP, LEN_LAP)},
        },
        "derived": {
            "theta_deg": THETA,
            "theta_note": "atan(LAP_DX/L)；标称 9.3° 是文物基准 L=825 的门襟偏角，也是 build.py 硬编码的 grain 方向",
            "angle_at_V_deg": ANGLE_V,
            "grain": list(GRAIN),
            "grain_cross_with_lap": GRAIN_CROSS,
            "grain_parallel_to_lap": abs(GRAIN_CROSS) < 1e-3,
            "grain_note": "布纹仍是 build.py 硬编码的 9.3° 方向，与厂商基准 L=770 的门襟边不平行；未自行修正",
        },
        "points": {
            "P1": {"on": "顶边（肩线）", "expr": "V + a·(-1, 0)",
                   "param": "a", "range": [0.0, LEN_TOP],
                   "value": None, "status": "待定：本步不赋值"},
            "P2": {"on": "门襟边", "expr": "V + b·u_lap",
                   "param": "b", "range": [0.0, LEN_LAP],
                   "value": None, "status": "待定：本步不赋值"},
        },
        "construction": {
            "rule": "给定领口线 ℓ: X = Q + s·d，"
                    "P1 = ℓ∩顶边、P2 = ℓ∩门襟边，由 2×2 线性方程组解析求交",
            "function": "geo.construct_from_neckline(Q, d)",
            "optional_constraint": "若后续要求 |VP1| = |VP2| = r，则 a = b = r（单参数），本步不预设",
        },
        "note": "位置不从截图量；a、b 未赋值。图上的空心点是示意占位，非定量。",
    }


# ---- 片表：前片几何原样，只加标记供出图 ----
def sheet_pieces():
    """给 sheet.write_sheet 的片表。cmds 直接搬模板，一处不改。"""
    p = front_piece()
    p["marks"] = [[list(V), list(S)], [list(V), list(H)]]
    p["aux"] = []
    for q in (V, S, H):
        p["aux"] += [[(q[0] - 12, q[1]), (q[0] + 12, q[1])],
                     [(q[0], q[1] - 12), (q[0], q[1] + 12)]]
    demo_a = LEN_TOP * 0.5
    demo_b = LEN_LAP * 0.5
    p["points"] = [
        (P1(demo_a)[0], P1(demo_a)[1], "P₁ (a 待定)"),
        (P2(demo_b)[0], P2(demo_b)[1], "P₂ (b 待定)"),
        (V[0], V[1], "V"),
        (S[0], S[1], "S"),
        (H[0], H[1], "H"),
    ]
    p["dims"] = [
        ("top", list(V), list(S), "a ∈ [0, %.0f]" % LEN_TOP),
        ("lap", list(V), list(H), "b ∈ [0, %.0f]" % LEN_LAP),
    ]
    p["note"] = ""
    return [p], dict(demo_a=demo_a, demo_b=demo_b)


# ---- 第 2 步（用户 2026-11-10 20:33 令；2026-11-29 修订）：给 a、b 赋值 ----
# E_TOP 与 U_LAP 都是单位向量 ⇒ 参数 a、b 本身就是 V→P 的距离。
#   b = |VP₂| = 50：沿门襟边，前中领深 5cm，口径不变。
#   a = |VP₁| = **后领口半宽**（模板实际值 95）：领条后段 P₁→P₁′ 必须与后片后领口
#       全长 2×95 = 190 等长；若沿用 5cm(a=50)，领条后段只有 100，缝到肩点就断。
FRONT_NECK_DROP = 50.0      # |VP₂| = 5cm（沿门襟边）


def back_neck_half():
    """后片后领口半宽：模板「后片半」顶边上，从后中 x=0 到肩颈点的那一段长度。
    只认水平 L 段且有一端落在 x=0，避免把肩线/侧缝算进来。"""
    cur, best = None, 0.0
    for c in _BACK["cmds"]:
        k = c[0]
        if k == "M":
            cur = tuple(c[1])
            continue
        if k == "L":
            nxt = tuple(c[1])
        elif k == "C":
            nxt = tuple(c[3])
        else:
            continue
        if (k == "L" and abs(nxt[1] - cur[1]) < 1e-6
                and min(abs(cur[0]), abs(nxt[0])) < 1e-6):
            best = max(best, math.dist(cur, nxt))
        cur = nxt
    if best <= 0.0:
        raise ValueError("模板「后片半」顶边找不到从后中出发的领口段")
    return best


BACK_NECK_HALF = back_neck_half()          # 95.0，模板「后片半」实测


def points_resolved(a=BACK_NECK_HALF, b=FRONT_NECK_DROP):
    """把两个赋值代入第 1 步的参数化定义，得到两点的确定坐标。
    P1(a)/P2(b) 的定义本身一个字都没改。"""
    _p2 = P2(b)
    # 2026-12-07 第 1 步（用户令）：领口弧的**下端点 P₂ 移到中缝 x=0**（圆心角随端点变）。
    _p2 = (0.0, _p2[1])
    return dict(a=a, b=b, P1=P1(a), P2=_p2,
                constraint="VP₂ = 5cm；VP₁ = 后领口半宽 %.0f（后片 2×%.0f = %.0f 为准）"
                           % (a, a, 2.0 * a),
                implies="a = %.0f（由后领口反推）, b = %.0f" % (a, b))


def sheet_pieces_step2():
    """第 2 步片表：前片几何仍原样，只把 P1/P2 落在确定位置并标注取值。"""
    p = front_piece()
    p["marks"] = [[list(V), list(S)], [list(V), list(H)]]
    p["aux"] = []
    for q in (V, S, H):
        p["aux"] += [[(q[0] - 12, q[1]), (q[0] + 12, q[1])],
                     [(q[0], q[1] - 12), (q[0], q[1] + 12)]]
    r = points_resolved()
    p["points"] = [
        (r["P1"][0], r["P1"][1], "P₁ · VP₁=95（后领口半宽）", -300, -36),
        (r["P2"][0], r["P2"][1], "P₂ · VP₂=50", 36, 70),
        (V[0], V[1], "V", 22, -44),
        (S[0], S[1], "S", 0, 44),      # 放到顶边下方，避开 P₁ 的长标签
        (H[0], H[1], "H", 20, -20),
    ]
    p["dims"] = []
    p["note"] = ""
    return [p]


# ---- 第 3 步（用户 2026-11-10 令）：连接 P1P2 作为「新领口」，前片左右镜像同步 ----
# **2026-11-11 11:48 修正**：P₁P₂ 改为**圆心角 60°** 的解析圆弧（用户令）。
#   端点 P₁/P₂ 不动（第 2 步 a=b=50 未改）⇒ 弦长 c=76.5732 不变；
#   c = 2R·sin30° = R ⇒ **R = c = 76.5732mm**（不再是 VP₁=50），弧长 = R·π/3 = 80.1873。
#   圆心在弦中垂线上，由弦心距 d=R·cos30° 解析确定；取「弧中点 y 较小」的一支
#   ＝**凹向下摆**（承 23:23 口径）。左片圆心 = 右片关于 x=0 镜像，两段**不共圆**、
#   在中缝 x=0 相交于 y≈722.8002（几何必然，非 bug）。
# 「前片左右镜像同步」：前片 ×2 是关于前中缝 x=0 的左右镜像两片，
# 新领口在两片上各有一条（P₁→P₂ 与 P₁′→P₂′）。左右镜像同步、旧边虚线标注均不变；
# 裁片 cmds 一处未改。采样折线只是出图离散化，不是新增控制点。
def mirror_x(p):
    """关于前中缝 x=0 镜像（左右片同步用）"""
    return (-p[0], p[1])


def mirror_cmds(cmds):
    """把整条 cmds 路径关于 x=0 镜像（M/L/C/Q 的 x 全取负，Z 保留）"""
    out = []
    for c in cmds:
        k = c[0]
        if k == "Z":
            out.append(["Z"])
        elif k in ("M", "L"):
            out.append([k, [-c[1][0], c[1][1]]])
        elif k == "C":
            out.append(["C", [-c[1][0], c[1][1]], [-c[2][0], c[2][1]],
                        [-c[3][0], c[3][1]]])
        elif k == "Q":
            out.append(["Q", [-c[1][0], c[1][1]], [-c[2][0], c[2][1]]])
    return out


# ---- 第 3 步修正 ②（用户 2026-12-08 20:53 令）：领口弧改画法 ——「圆心落在过 P₁ 的水平线上」----
# 用户口径（原文）：「P1P2位置不要动，我们更改弧线的绘制模式，P1向左半径r距离得到O_f，
#                    然后画圆经过P2，从而得到P1P2弧。O_f的坐标x<0」
#
# 落成解析式（端点 P₁、P₂ 一个都不动）：
#   「P₁ 向左量半径 r 得到 O_f」的几何含义＝ **O_f→P₁ 是水平方向**（半径落在 P₁ 的
#   水平线上）⇒ 弧在 P₁ 处的切线严格竖直。于是 O_f 的纵坐标就是 y₁，横坐标由
#   「同一个圆既过 P₁ 又过 P₂」解析解出：
#       O_f = (ox, y₁) ,  h = y₁ − y₂
#       |O_f−P₁|² = |O_f−P₂|²   ⇒   ox = (x₂² + h² − x₁²) / (2·(x₂ − x₁))
#   半径 R = |ox − x₁|（r 不再自由，被这两点锁死）。**「圆心角 60°」这个自由参数就此取消**：
#   弧＝两点 ＋ 圆心所在直线 y=y₁，唯一确定。
#   实算：O_f = (−34.7345, 770)、R = 60.2655、圆心角 125.1948°、弧长 131.6838、弦 107.0068。
#
#   ⚠ 一个必须讲清的事实：解出来的 O_f 落在 P₁ 的**右**侧（−95 < −34.73 < 0）。
#     以 P₁ 左侧距 r 的点为圆心、半径 r 的圆，最右只到 x = x₁ = −95，
#     永远够不到 P₂(x=0)；所以「O_f 在 P₁ 左侧」与「圆过 P₂」不能同时成立，
#     满足「O_f 在 P₁ 水平线上且过 P₁P₂」的圆只有这一个（x<0 成立，只是不在 P₁ 左侧）。
#
#   弧取劣弧（125.19° < 180°，从 P₁ 的极角 180° 逆时针经 270° 到 P₂ 的 305.19°）。
#   由此 P₂ 处切线与水平成 35.19°、与竖直成 54.81°；弧在 x=−34.73 处下探到
#   y = 709.7345，**比 P₂ 低 11.0167mm** —— 左右镜像后前中会形成一个 11mm 的小尖。
ARC_SAMPLES = 64
# 半径 r 旋钮（用户 2026-12-08 21:0x：「P1向左半径r距离得到O_f」「O_f不必与P1等高」
#                       「P2 和 P1 都必定在右半圆上」）
#   r = |O_f P₁| = |O_f P₂| ⇒ O_f 必在弦 P₁P₂ 的**垂直平分线**上；「O_f 在左边」取左上一支。
#   「P₁、P₂ 都在右半圆上」⇔ O_f.x ≤ 0 ⇔ **r ≥ ARC_R_MIN**（=116.25099）。
#   旋钮默认 None ⇒ 取临界值 ARC_R_MIN：O_f.x=0（仍满足 x≤0 的边界），
#   P₂ 恰好落在圆的最低点、P₂ 处切线水平 ⇒ 左右两条弧合成**同一个圆**，前中没有折角。
# 2026-12-08 21:4x 用户令：「可以调大 R 使得产物美观」
#   r 由 120 调到 **180**（圆整值）：弦高 8.36、弧长 108.65、P2 端面偏左上 10.07°。
#   r 越大：领口越平（极限＝弦 107.0068）、P2 端面越斜（极限 27.40°）、领条越短。
ARC_RADIUS = knob("ARC_R")   # 旋钮：半径 r（默认 180；下限 ARC_R_MIN，见下方校验）


def arc_family(r_min_only=True):
    """领口弧的一族解：返回 (下半界的 O_f, R, 垂直平分线方向 u)，供出图/核对。"""
    r = points_resolved()
    p1 = (-r["P1"][0], r["P1"][1])                   # 右片视角：P₁ 在 x>0
    p2 = (r["P2"][0], r["P2"][1])
    c = math.dist(p1, p2)
    M = ((p1[0] + p2[0]) / 2.0, (p1[1] + p2[1]) / 2.0)
    u = (-(p2[1] - p1[1]) / c, (p2[0] - p1[0]) / c)  # 垂直平分线方向
    if u[0] > 0.0:
        u = (-u[0], -u[1])                           # 取向左（x 减小）那支
    s = -M[0] / u[0]                                 # 令 O_f.x = 0 的参量
    R = math.hypot(c / 2.0, s)
    return (M[0] + s * u[0], M[1] + s * u[1]), R, u


ARC_R_MIN_CENTER, ARC_R_MIN, ARC_BISECTOR = arc_family()

if ARC_RADIUS is not None and ARC_RADIUS < ARC_R_MIN - 1e-6:
    raise SystemExit("领口弧半径 r=%.3f 小于下限 %.3f：O_f 会落到中缝右侧，"
                     "P₁/P₂ 不再都在右半圆上" % (ARC_RADIUS, ARC_R_MIN))


def _arc_geometry(r=None):
    """由「端点 P₁/P₂ 不动 ＋ |O_f P₁|＝|O_f P₂|＝r」解析出圆心/半径/极角。

    O_f 取弦 P₁P₂ 垂直平分线上**向左**那一支（x 减小、y 增大）。
    r 不给 ⇒ 用旋钮 ARC_RADIUS，再不然取下限 ARC_R_MIN（O_f.x=0）。
    纯公式，不量图。"""
    rr = points_resolved()
    p0, p1 = tuple(rr["P1"]), tuple(rr["P2"])
    c = math.dist(p0, p1)
    R = ARC_R_MIN if r is None else float(r)
    if ARC_RADIUS is not None and r is None:
        R = float(ARC_RADIUS)
    M = ((p0[0] + p1[0]) / 2.0, (p0[1] + p1[1]) / 2.0)
    u = (-(p1[1] - p0[1]) / c, (p1[0] - p0[0]) / c)   # 内部（镜像侧）坐标 ⇒ 取 x 增大那支
    if u[0] < 0.0:
        u = (-u[0], -u[1])
    half = c / 2.0
    if R < half - 1e-9:
        raise ValueError("半径 r=%.4f 小于半弦 %.4f，过 P₁P₂ 的圆不存在" % (R, half))
    s = math.sqrt(max(0.0, R * R - half * half))
    C = (M[0] + s * u[0], M[1] + s * u[1])
    R = math.hypot(p0[0] - C[0], p0[1] - C[1])
    d = math.dist(C, M)
    a0 = math.atan2(p0[1] - C[1], p0[0] - C[0])
    a1 = math.atan2(p1[1] - C[1], p1[0] - C[0])
    da = (a1 - a0 + math.pi) % (2.0 * math.pi) - math.pi   # 劣弧

    def apex():
        return (C[0] + (R / d) * (M[0] - C[0]), C[1] + (R / d) * (M[1] - C[1]))

    return dict(P1=list(p0), P2=list(p1), chord=c, R=R, chord_dist=d,
                center=list(C), apex=list(apex()),
                start_deg=math.degrees(a0), end_deg=math.degrees(a1),
                sweep_deg=math.degrees(da),
                arc_length=R * abs(da), sagitta=R - d,
                midpoint=list(M), normal=list(u),
                construction="O_f 在弦 P₁P₂ 的垂直平分线上、向左一支，|O_f P₁|=|O_f P₂|=r；"
                             "r 取 ARC_RADIUS（下限 %.4f 保证 P₁P₂ 都在右半圆上）" % ARC_R_MIN)


_ARC = _arc_geometry()
ARC_R = _ARC["R"]
ARC_CENTER = tuple(_ARC["center"])
ARC_CHORD_DIST = _ARC["chord_dist"]
ARC_SAGITTA = _ARC["sagitta"]
ARC_LENGTH = _ARC["arc_length"]
ARC_START_DEG = _ARC["start_deg"]
ARC_END_DEG = _ARC["end_deg"]
ARC_SWEEP = _ARC["sweep_deg"]
ARC_SWEEP_DEG = abs(ARC_SWEEP)


def arc_polyline(n=ARC_SAMPLES):
    """右片新领口圆弧的解析采样点列 P₁ → P₂（圆心 ARC_CENTER、R=ARC_R）。
    极角从 ARC_START_DEG 扫过 ARC_SWEEP（≈125.19°）；只是等角离散化供出图，
    不引入任何新控制点。首末点直接取解析端点 P₁/P₂，避免 cos/sin 的浮点尾差。"""
    a0 = math.radians(ARC_START_DEG)
    da = math.radians(ARC_SWEEP)
    pts = [[ARC_CENTER[0] + ARC_R * math.cos(a0 + da * i / n),
            ARC_CENTER[1] + ARC_R * math.sin(a0 + da * i / n)]
           for i in range(n + 1)]
    pts[0] = list(_ARC["P1"])
    pts[-1] = list(_ARC["P2"])
    return pts


def segment_p1p2():
    """右片新领口：圆心角 60° 的解析圆弧（P₁→P₂，凹向下摆）。
    length/chord = 两点直线距离（弦长）；samples 是出图采样折线，不是几何控制点。"""
    a, b = _ARC["P1"], _ARC["P2"]
    return dict(
        shape="圆弧（用户 2026-12-08 20:53 令：圆心 O_f 在过 P₁ 的水平线上、圆过 P₁P₂；"
              "P₁ 处切线竖直，弧＝劣弧 %.4f°）" % abs(ARC_SWEEP),
        P1=list(a), P2=list(b),
        length=_ARC["chord"], chord=_ARC["chord"],
        radius=ARC_R, center=list(ARC_CENTER),
        sweep_deg=ARC_SWEEP, start_deg=ARC_START_DEG, end_deg=ARC_END_DEG,
        arc_length=ARC_LENGTH, sagitta=ARC_SAGITTA,
        chord_dist=ARC_CHORD_DIST, apex=list(_ARC["apex"]),
        sagitta_dir="圆心在 P₁ 右侧、弦之上；弧自 P₁ 竖直向下起，经最低点 (−34.73, 709.73) 升到 P₂",
        unit_dir=list(_unit((b[0] - a[0], b[1] - a[1]))),
        midpoint=list(_ARC["midpoint"]),
        samples=arc_polyline(),
    )


def segment_p1p2_pair():
    """左右镜像同步的两条 60° 圆弧。左片 = 右片关于 x=0 的镜像：
    圆心也要镜像（不再共圆心），半径/弧长/矢高完全相同，没有独立新参数。"""
    right = segment_p1p2()
    left = dict(right)
    left["P1"] = list(mirror_x(tuple(right["P1"])))
    left["P2"] = list(mirror_x(tuple(right["P2"])))
    left["center"] = list(mirror_x(tuple(right["center"])))
    left["apex"] = list(mirror_x(tuple(right["apex"])))
    left["midpoint"] = list(mirror_x(tuple(right["midpoint"])))
    left["unit_dir"] = [-right["unit_dir"][0], right["unit_dir"][1]]
    left["start_deg"] = -right["start_deg"]
    left["end_deg"] = -right["end_deg"]
    left["sweep_deg"] = -right["sweep_deg"]
    left["samples"] = [list(mirror_x(tuple(q))) for q in right["samples"]]
    return dict(right=right, left=left)


def _ek_panel(cmds):
    """衣身片（前/后）：下摆与袖口（含两角圆角）＝free 20，其余 seam 10。"""
    xs = []
    for c in cmds:
        if c[0] == "M":
            xs.append(c[1][0])
        elif c[0] in ("L", "C"):
            xs.extend(q[0] for q in c[1:])
    mx = max(abs(v) for v in xs) or 1.0

    def f(i, a, b):
        midx, midy = (a[0] + b[0]) / 2.0, (a[1] + b[1]) / 2.0
        if midy < 70.0 and abs(b[0] - a[0]) > abs(b[1] - a[1]):
            return "free"                                # 下摆
        if abs(midx) > 0.8 * mx and 580.0 < midy < 762.0:
            return "free"                                # 袖口 + 两角圆角
        return "seam"
    return f


def sheet_pieces_step3():
    """第 3 步片表：前片左右两片（镜像同步），各带一条新领口**圆弧**（采样折线）。
    左片只对右片做镜像变换，没有新增几何；两片 qty 各 1（合计模板的 ×2）。"""
    pair = segment_p1p2_pair()

    def one(side, seg, flip):
        p = front_piece()
        p["name"] = "前片（%s）" % side
        p["qty"] = 1
        # 新领口弧（P₁→P₂）并进轮廓：M=P₁ → 弧采样点 → P₂ → H → 下摆… → S → 直边回 P₁
        base = p["cmds"]
        arc = [list(q) for q in pair["right"]["samples"]]   # 弧一律用右片（未镜像）几何
        new = [["M", arc[0]]] + [["L", q] for q in arc[1:]]
        new += [list(c) for c in base[1:-2]]          # H → … → S
        new.append(["Z"])
        p["cmds"] = new
        if flip:
            p["cmds"] = mirror_cmds(p["cmds"])
            p["grain"] = [-p["grain"][0], p["grain"][1]]
            p["notches"] = [[-n[0], n[1]] for n in p["notches"]]
        # V 已不是裁片顶点（被领口弧切掉），不再画 V→S / V→H 的模板旧边与 V 十字
        marks = []
        aux = []
        for q in (S, H):
            aux += [[(q[0] - 12, q[1]), (q[0] + 12, q[1])],
                    [(q[0], q[1] - 12), (q[0], q[1] + 12)]]
        if flip:
            marks = [[list(mirror_x(q)) for q in m] for m in marks]
            aux = [[list(mirror_x(q)) for q in m] for m in aux]
        p["marks"] = [[list(q) for q in m] for m in marks]
        p["aux"] = [[list(q) for q in m] for m in aux]
        # 领口弧已经并进 cmds，不再另画 LINK/旧边虚线
        p["links"] = []
        p["dashed"] = []
        P1, P2 = seg["P1"], seg["P2"]
        vx, vy = V if not flip else mirror_x(V)
        sx, sy = S if not flip else mirror_x(S)
        hx, hy = H if not flip else mirror_x(H)
        # P₁/V 标签抬到顶边上方 100mm：片名（LABEL 图层）在点标签之后绘制，
        # 镜像片片名较长，若标签停在 −40 会被片名盖住。
        p["points"] = [
            (P1[0], P1[1], "P₁" if not flip else "P₁′", -96 if not flip else 24, -100),
            (P2[0], P2[1], "P₂" if not flip else "P₂′", 40 if not flip else -118, 62),
            (sx, sy, "S" if not flip else "S′", 0, 44),
            (hx, hy, "H" if not flip else "H′", 20, -20),
        ]
        # 领口弧两端对位刀口（P₁ 弧起、P₂ 与门襟边交点）；坐标一律取右片再镜像
        for q in (pair["right"]["P1"], pair["right"]["P2"]):
            qq = mirror_x(q) if flip else q
            p.setdefault("notches", []).append([round(qq[0], 4), round(qq[1], 4)])
        p["dims"] = []
        p["note"] = ""
        return p

    return [one("右", pair["right"], False), one("左·镜像", pair["left"], True)]


# ---- 第 4 步（22:15–22:19 令；2026-11-11 11:48 修正）：上领子 ----
# 口径：
#   ① P₁A 为领高，暂取 3cm = 30mm（可调）；
#   ② B 在「直线」HP₂ 上，**不是线段** H→P₂；
#   ③ 领子带子：起点边 P₂B，经过 P₁A，终点边 P₂′B′；
#   ④ 左右镜像同步；
#   ⑤ **2026-11-11 11:48 用户修正**：「P1P2 为圆心角 60 度的弧，A 依然右上角，上领缘采用直线」
#        · 第 3 步新领口改为圆心角 60° 的解析圆弧（端点 P₁/P₂ 不动、R=弦长=76.5732mm）；
#        · A 仍在 P₁ 右上方，四个端点 A/B/A′/B′ 与四条 30mm 宽度边全部不动；
#        · **上领缘采用直线**（撤销 01:13 的三段圆弧）：B→A→A′→B′ 为三段直线折线；
#        · 领子下缘＝第 3 步 60° 弧（红线复用，不重复描）。
#   ⑥ 参考图（ref/ 三张实物照，11:42 归档）：领子为等宽、边缘以直线段为主的竖起带；
#      本步只按用户给的解析指令落地，**不从照片量取任何数值**。
# 解析推导（不量图）：
#   w = −U_LAP；mirror(w) 向上偏右 9.944294°；
#   B  = P₂ + h·w         = V + 20u = (3.453812, 750.300478)
#   A  = P₁ + h·mirror(w) = (−44.819281, 799.549284)   ← P₁ 右上方
#   A′ = mirror_x(A)、B′ = mirror_x(B)；A—A′ = 89.638562mm；A/A′ 在顶边之上 29.549284mm。
COLLAR_H = knob("COLLAR_W")   # 旋钮：领条宽（＝立起高；裁宽＝2×）
# 门襟缘边宽另有独立旋钮 PLACKET_W（单层宽），不再跟领条宽绑定


def collar_dir():
    """领高方向 w = −U_LAP（沿门襟边直线指向 V，向上偏左 9.944294°）。
    由「B 在直线 HP₂ 上」唯一确定：P₂B ∥ w。"""
    return (-U_LAP[0], -U_LAP[1])


def collar_dir_A():
    """P₁A 的方向 = mirror_x(w)（向上偏右 9.944294°）＝用户「A 在 P₁ 右上方」。
    左右镜像同步下唯一不引入新参数的解析方向：A′ = mirror_x(A) ⇒ P₁′A′ ∥ w。"""
    return mirror_x(collar_dir())


def collar_points(h=COLLAR_H):
    """领子连续条带（左右镜像同步）——**上领缘直线折线 · A 在 P₁ 右上方**。

    第 3 步新领口（圆心角 60° 的解析圆弧、凹向下摆）＝领子下缘，出图复用红线、不重复描；
    11:48 令「上领缘采用直线」⇒ 上缘 B→A→A′→B′ 为三段直线折线（不是圆弧）；
    四个端点 A/B/A′/B′、四条 30mm 宽度边全部不动 ⇒ 竖起 29.55mm、
    A 在 P₁ 右上方、B 在直线 HP₂ 上全部保住。裁片 cmds 一字未改；未推断第 5 步。
    """
    r = points_resolved()
    P1, P2 = tuple(r["P1"]), tuple(r["P2"])
    P1p, P2p = mirror_x(P1), mirror_x(P2)
    w, wA = collar_dir(), collar_dir_A()

    def up(q, d):
        return (q[0] + h * d[0], q[1] + h * d[1])

    B = up(P2, w)               # 仍在直线 HP₂ 上，P₂ 之上
    A = up(P1, wA)              # P₁ 右上方（用户令）
    Ap, Bp = mirror_x(A), mirror_x(B)
    lower = [P2, P1, P1p, P2p]
    upper = [B, A, Ap, Bp]                 # 上领缘＝直线折线（4 端点）
    pair = segment_p1p2_pair()
    r_arc = [tuple(q) for q in pair["right"]["samples"]]
    l_arc = [tuple(q) for q in pair["left"]["samples"]]
    lower_path = list(reversed(r_arc)) + [P1p] + l_arc[1:]
    upper_path = [list(q) for q in upper]   # 直线折线（无中间采样点）

    return dict(
        h=h,
        mode="上领缘直线折线 · A 在 P₁ 右上方（P₁P₂ 圆心角 60° 弧）", concentric=False,
        dir=list(w), dir_A=list(wA), dir_left=list(mirror_x(w)),
        lower=[list(q) for q in lower],
        upper=[list(q) for q in upper],
        lower_path=[list(q) for q in lower_path],
        upper_path=upper_path,
        outline=[list(q) for q in (lower + list(reversed(upper)))],
        P1=list(P1), P2=list(P2), P1p=list(P1p), P2p=list(P2p),
        A=list(A), B=list(B), Ap=list(Ap), Bp=list(Bp),
        width_edges=[[list(a), list(b)] for a, b in
                     [(P2, B), (P1, A), (P1p, Ap), (P2p, Bp)]],
        width_edge_dirs=[list(w), list(wA), list(w), list(mirror_x(w))],
        inner_edges=[[list(P1), list(A)], [list(P1p), list(Ap)]],
        rise_above_top=A[1] - V[1],
        AA=Ap[0] - A[0],
        arc=dict(
            mode="第 3 步 P₁P₂＝圆心角 60° 的解析圆弧（凹向下摆）作为下缘；上领缘＝直线折线",
            neckline_sweep_deg=pair["right"]["sweep_deg"],
            neckline_radius=pair["right"]["radius"],
            neckline_center=pair["right"]["center"],
            neckline_arc_length=pair["right"]["arc_length"],
            neckline_chord=pair["right"]["chord"],
            neckline_sagitta=pair["right"]["sagitta"],
            lower="下缘 = 第 3 步两条 60° 圆弧（圆心互为镜像）+ 顶边中段直线；出图复用红线，不重复描",
            upper="上缘 = 直线折线 B→A→A′→B′（11:48 令「上领缘采用直线」）；四个端点全不动",
            width_edges="四条宽度边各 30mm：P₂B ∥ w、P₁A ∥ mirror(w)、P₁′A′ ∥ w、P₂′B′ ∥ mirror(w)",
            sync="左右镜像同步；四个端点与四条宽度边未改；裁片 cmds 未改",
        ),
    )


# ---- 第 5 步（用户 2026-11-11 14:24 / 14:35 修正令）：领子按衣片分三块，各自积分面积 ----
# 用户令（原文）：「算出前片左襟领子形状，边缘曲线，积分得到面积，
#                 算出后片领子形状，边缘曲线，积分得到面积，
#                 右襟前片由左襟镜像得到」
#            「用贝塞尔近似，出图用什么你就用什么」
# 明确否定：等宽直条领条（12:29 旧版）、立裁法向贴附（绿色对比图）、
#           前中交叠量 / 将军饮马反射展开（14:24 前一轮探查方向）、
#           把弧边退化成采样折线（14:35 纠正）。
# 硬口径：「这不是立裁，这是平裁」「上身立起，平铺平面」
#        ⇒ 领条是**平面区域**，没有三维曲面 / 法向偏移 / 可展性假设。
#
# 分块：第 4 步那条「一条连续竖起」领子，按 inner_edges（P₁A / P₁′A′）分成三块平面区域：
#   ① 前片左襟领子（基准，未镜像）：下缘＝右 60° 弧 P₂→P₁；上缘＝直线 A→B；
#      宽度边＝P₁A；端头＝B→P₂
#   ② 后片领子：下缘＝后颈直线 P₁→P₁′；上缘＝直线 A′→A；宽度边＝P₁′A′、A→P₁
#      ⇒ 梯形（上窄下宽）
#   ③ 前片右襟领子 ＝ ① 关于 x=0 镜像（mirror_cmds 已支持 C 的 x 取负）
#   三块沿 P₁A / P₁′A′ 共边拼接＝第 4 步一条连续竖起领子；穿着时左右襟在前中
#   交叠（空间遮挡折叠），平铺裁片各自独立，不扣减交叠（用户「关键不是交叠量」）。
#
# 边缘曲线的数学定义（用户 14:35 令）：
#   60° 圆弧 → **三次贝塞尔 C**（sheet.py 的 path_d / sample / mirror_cmds 原生支持 C；
#   模板前片、后片半各带 5 条 C）。控制点由解析式 k=4/3·tan(Δθ/4) + 旋转 θa 得到，
#   端点精确落在 P₁/P₂。裁片轮廓 cmds 只含 M / L / C / Z，**不用采样折线**。
#   直线边 → L。
#
# 面积＝½ ∮(x dy − y dx)（格林公式线积分），对**这套 cmds 曲线**精确解析积分：
#   直线段 ∫ = x_a·y_b − x_b·y_a
#   三次贝塞尔段：P(t)=Σ a_i t^i（幂基），
#     ∫₀¹(x y′ − y x′)dt = Σ_{i=0..3} Σ_{j=1..3} (a_xi·a_yj − a_yi·a_xj)·j/(i+j)
#   另用 sheet.sample(cmds, 4096) 的点列做鞋带公式独立数值交叉验证。
#   积分、出图、裁片三者统一到同一套贝塞尔曲线，不再各说各话。
COLLAR_STRIP_NAME = "领条"
COLLAR_REGION_NAMES = ("领条·左襟", "领条·后片", "领条·右襟·镜像")
BEZIER_SAMPLES = 4096          # 仅用于数值交叉验证 / 周长，不是几何控制点


def arc_to_cubic(ta, tb, nseg=1):
    """圆弧（圆心 ARC_CENTER、R=ARC_R、极角 ta→tb）→ nseg 段三次贝塞尔控制点。
    每段扫角 φ=(tb−ta)/nseg，标准系数 k=4/3·tan(φ/4)；端点精确落在解析圆弧上。
    返回 [[P0,P1,P2,P3], ...]（局部单位弧已旋转 θa + 平移圆心）。"""
    C = ARC_CENTER
    out = []
    for s in range(nseg):
        a0 = ta + (tb - ta) * s / nseg
        phi = (tb - ta) / nseg
        k = 4.0 / 3.0 * math.tan(phi / 4.0)
        cp_, sp_ = math.cos(phi), math.sin(phi)
        Q = [(1.0, 0.0), (1.0, k),
             (cp_ + k * sp_, sp_ - k * cp_), (cp_, sp_)]
        ca, sa = math.cos(a0), math.sin(a0)
        out.append([(C[0] + ARC_R * (q[0] * ca - q[1] * sa),
                     C[1] + ARC_R * (q[0] * sa + q[1] * ca)) for q in Q])
    return out


def _bezier_power(ctrl):
    """三次贝塞尔 → 幂基 P(t)=a0+a1·t+a2·t²+a3·t³（x、y 各 4 系数）。"""
    P0, P1, P2, P3 = ctrl
    return [(P0[d],
             3.0 * (P1[d] - P0[d]),
             3.0 * (P0[d] - 2.0 * P1[d] + P2[d]),
             -P0[d] + 3.0 * P1[d] - 3.0 * P2[d] + P3[d]) for d in (0, 1)]


def _bezier_green(ctrl):
    """三次贝塞尔段 ∫(x dy − y dx) 的**精确解析积分**（幂基多项式有限和）。
    x y′ − y x′ = Σ_{i,j}(a_xi·a_yj − a_yi·a_xj)·j·t^(i+j−1)，∫₀¹ = j/(i+j)。"""
    ax, ay = _bezier_power(ctrl)
    I = 0.0
    for i in range(4):
        for j in range(1, 4):
            I += (ax[i] * ay[j] - ay[i] * ax[j]) * j / (i + j)
    return I


def _line_green(a, b):
    """直线段 ∫(x dy − y dx) = x_a·y_b − x_b·y_a（解析精确）。"""
    return a[0] * b[1] - b[0] * a[1]


def _shoelace(pts):
    p = list(pts)
    if p[0] != p[-1]:
        p.append(p[0])
    return 0.5 * abs(sum(p[i][0] * p[i + 1][1] - p[i + 1][0] * p[i][1]
                         for i in range(len(p) - 1)))


def _bezier_radial_error(ctrl, n=BEZIER_SAMPLES):
    """单段三次贝塞尔近似圆弧的最大径向偏差 | |P(t)−C| − R |（量化「近似」精度）。"""
    P0, P1, P2, P3 = ctrl
    C = ARC_CENTER
    mx = 0.0
    for i in range(n + 1):
        t = i / n
        mt = 1.0 - t
        x = mt ** 3 * P0[0] + 3 * mt * mt * t * P1[0] + 3 * mt * t * t * P2[0] + t ** 3 * P3[0]
        y = mt ** 3 * P0[1] + 3 * mt * mt * t * P1[1] + 3 * mt * t * t * P2[1] + t ** 3 * P3[1]
        mx = max(mx, abs(math.hypot(x - C[0], y - C[1]) - ARC_R))
    return mx



ARC_NSEG = 3          # 领口弧 → 三次贝塞尔的段数（125.19° 单段径向误差 6.13mm，3 段 0.007mm）


def _cub_green(segs):
    """多段三次贝塞尔 ∫(x dy − y dx) 之和（每段解析积分）。"""
    return sum(_bezier_green(c) for c in segs)


def _cub_rev(segs):
    """多段贝塞尔的走向反转：段序倒过来，且每段内部控制点倒过来。"""
    return [list(reversed(c)) for c in reversed(segs)]


def _arc_radial_error(segs):
    return max(_bezier_radial_error(c) for c in segs)


def collar_regions():
    """第 5 步核心：领子按衣片分三块，各自「形状 + 边缘曲线 + 积分面积」。
    纯解析，不量图、不引入新参数；右襟块严格取左襟块关于 x=0 的镜像。"""
    cp = collar_points()
    P1, P2, P1p, P2p = (tuple(cp[k]) for k in ("P1", "P2", "P1p", "P2p"))
    A, B, Ap = (tuple(cp[k]) for k in ("A", "B", "Ap"))
    ta = math.radians(ARC_END_DEG)      # P₂ 极角
    tb = math.radians(ARC_START_DEG)    # P₁ 极角 ⇒ Δθ = −125.19°
    cub = arc_to_cubic(ta, tb, ARC_NSEG)   # 多段（每段 41.7°，径向误差 0.007mm）

    def L(a, b, name):
        return dict(kind="L", a=a, b=b, name=name)

    def C(ctrl, name):
        return dict(kind="C", ctrl=ctrl, name=name)

    # ① 前片左襟领子（基准）
    e_left = [C(cub, "下缘 右 60° 弧 P₂→P₁（三次贝塞尔）"),
              L(P1, A, "宽度边 P₁A"),
              L(A, B, "上缘 A→B（直线）"),
              L(B, P2, "端头 B→P₂")]
    # ② 后片领子
    e_back = [L(P1, P1p, "下缘 后颈直线 P₁→P₁′"),
              L(P1p, Ap, "宽度边 P₁′A′"),
              L(Ap, A, "上缘 A′→A（直线）"),
              L(A, P1, "宽度边 A→P₁")]

    def mirror_edge(e):
        if e["kind"] == "L":
            return L(mirror_x(e["a"]), mirror_x(e["b"]), e["name"] + "（镜像）")
        return C([[mirror_x(q) for q in seg] for seg in e["ctrl"]],
                 e["name"] + "（镜像）")

    # ③ 前片右襟领子 ＝ ① 镜像
    e_right = [mirror_edge(e) for e in e_left]

    def green(edges):
        I = 0.0
        for e in edges:
            I += _line_green(e["a"], e["b"]) if e["kind"] == "L" else _cub_green(e["ctrl"])
        return 0.5 * abs(I)

    def to_cmds(edges, start):
        cmds = [["M", list(start)]]
        for e in edges:
            if e["kind"] == "L":
                cmds.append(["L", list(e["b"])])
            else:
                for c in e["ctrl"]:
                    cmds.append(["C", list(c[1]), list(c[2]), list(c[3])])
        cmds.append(["Z"])
        return cmds

    def edge_desc(e):
        d = dict(kind=e["kind"], name=e["name"])
        if e["kind"] == "L":
            d.update(a=list(e["a"]), b=list(e["b"]),
                     length=math.dist(e["a"], e["b"]), equation="L 直线段（幂基一次）")
        else:
            d.update(ctrl=[[list(q) for q in seg] for seg in e["ctrl"]],
                     nseg=len(e["ctrl"]),
                     equation="C 三次贝塞尔（k=4/3·tan(Δθ/4)，端点精确；分段数 nseg）")
        return d

    def build(name, edges, start, role, mirror_of=None):
        cmds = to_cmds(edges, start)
        area = green(edges)
        pts = sheet.sample(cmds, BEZIER_SAMPLES)
        area_num = _shoelace(pts)
        perim = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))
        return dict(
            name=name, role=role, mirror_of=mirror_of,
            edges=[edge_desc(e) for e in edges],
            cmds=cmds,
            start=list(start),
            perimeter=perim,
            area=area,
            area_numeric=area_num,
            area_diff=area - area_num,
            curve_definition="三次贝塞尔 C + 直线 L；与 sheet.py 出图定义一致（M/L/C/Z）",
        )

    regions = [
        build(COLLAR_REGION_NAMES[0], e_left, P2, "前片左襟领子（基准，未镜像）"),
        build(COLLAR_REGION_NAMES[1], e_back, P1, "后片领子（梯形，上窄下宽）"),
        build(COLLAR_REGION_NAMES[2], e_right, mirror_x(P2),
              "前片右襟领子（＝左襟关于 x=0 镜像）", mirror_of=COLLAR_REGION_NAMES[0]),
    ]
    ci = collar_integral()
    total = sum(r["area"] for r in regions)
    return dict(
        method="领子按衣片分三块平面区域；每块边缘曲线由第 3/4 步解析几何给出；"
               "面积＝½∮(x dy−y dx)（格林公式线积分，贝塞尔段用幂基解析积分）",
        curve="三次贝塞尔 C（k=4/3·tan(Δθ/4)）+ 直线 L；cmds 只含 M/L/C/Z",
        flat_cut=True,
        note="平裁：上身立起是空间遮挡折叠，裁片本身是平面；无三维法向 / 可展性假设",
        arc_approx=dict(
            sweep_deg=ARC_SWEEP_DEG, R=ARC_R, chord=cp["arc"]["neckline_chord"],
            k=4.0 / 3.0 * math.tan((tb - ta) / 4.0),
            nseg=len(cub),
            control_points=[list(q) for q in cub[0]],
            max_radial_error_mm=_arc_radial_error(cub),
            analytic_arc_length=ARC_LENGTH,
        ),
        regions=regions,
        area_total=total,
        area_total_numeric=sum(r["area_numeric"] for r in regions),
        area_total_diff=total - sum(r["area_numeric"] for r in regions),
        join="三块沿 P₁A / P₁′A′ 共边拼接＝第 4 步一条连续竖起领子；"
             "穿着时左右襟在前中交叠，平铺裁片各自独立，不扣减交叠量",
        old_strip_area=ci["area"],
        old_strip_area_note="12:29 旧版「等宽直条 L×h」，已被用户否定，仅作差量对照",
        area_diff_vs_old=total - ci["area"],
    )


def collar_integral():
    """装领线 ∫ds 数据（**保留作对照，不再是领条裁片依据**）。
    【定位变更 2026-11-11 14:24】用户否定「等宽直条」：∫ds 本身无误，
    但不能用 L×h 当裁片；领条改为三块平面区域，各自对边缘曲线作面积分。
    本函数只保留装领线弧长 L、特征点累积弧长 s、旧直条面积，供差量对照。
    纯函数，不量图、不引入任何新参数。"""
    cp = collar_points()
    right_arc = ARC_LENGTH                        # ∫R dθ，R=弦长、θ=π/3
    back = cp["P1p"][0] - cp["P1"][0]             # 后颈段 |P₁P₁′| = 100
    left_arc = ARC_LENGTH                         # 左片 = 右片 x=0 镜像，弧长相同
    L = right_arc + back + left_arc

    # 独立数值线积分：沿 lower_path 的解析采样折线逐段累加 |Δ|
    lp = [tuple(q) for q in cp["lower_path"]]
    ds_num = sum(math.dist(lp[i], lp[i + 1]) for i in range(len(lp) - 1))
    # 上缘（竖起投影）线积分，仅作对照，不进裁片
    up = [tuple(q) for q in cp["upper_path"]]
    upper_num = sum(math.dist(up[i], up[i + 1]) for i in range(len(up) - 1))

    # 特征点的弧长坐标 s（累积 ∫ds），按装领线走向 P₂ → P₁ → P₁′ → P₂′
    stations = [
        dict(name="P₂B", s=0.0, xy=[0.0, 0.0],
             role="起点边 P₂B（右侧前中）"),
        dict(name="P₁A", s=right_arc, xy=[right_arc, 0.0],
             role="右 60° 弧结束 / 后颈段起点；对位刀口"),
        dict(name="P₁′A′", s=right_arc + back, xy=[right_arc + back, 0.0],
             role="后颈段结束 / 左 60° 弧起点；对位刀口"),
        dict(name="P₂′B′", s=L, xy=[L, 0.0],
             role="终点边 P₂′B′（左侧前中）"),
    ]
    # 格林公式对领条长方形作面积积分 ½∮(x dy − y dx) 校验
    rect = [(0.0, 0.0), (L, 0.0), (L, COLLAR_H), (0.0, COLLAR_H)]
    area_green = abs(sum(rect[i][0] * rect[(i + 1) % 4][1]
                         - rect[(i + 1) % 4][0] * rect[i][1]
                         for i in range(4))) / 2.0

    return dict(
        method="沿装领线作线积分 ∫ds（三段：弧 / 直线 / 弧）；无新参数、不量图",
        segments=[
            dict(name="右 60° 弧 P₂→P₁", kind="arc",
                 integral="∫R dθ = R·π/3", value=right_arc,
                 R=ARC_R, sweep_deg=ARC_SWEEP_DEG),
            dict(name="后颈直线 P₁→P₁′", kind="line",
                 integral="∫ds = |P₁P₁′|", value=back),
            dict(name="左 60° 弧 P₁′→P₂′", kind="arc",
                 integral="右片关于 x=0 镜像 ⇒ 弧长相同", value=left_arc),
        ],
        length=L,
        length_numeric_ds=ds_num,
        numeric_diff=ds_num - L,
        upper_projection_length=upper_num,
        upper_minus_lower=upper_num - ds_num,
        width=COLLAR_H,
        width_source="第 4 步 COLLAR_H：四条宽度边各 30mm、等高连续竖起",
        area=L * COLLAR_H,
        area_green=area_green,
        stations=stations,
        strip_shape="【已作废·仅作对照】12:29 旧版等宽直条 L×h；用户 14:24 否定，领条改为三块平面区域",
        upper_note="第 4 步上缘直线折线是竖起 / 交叠投影，线积分 %.6f mm，不进平铺裁片" % upper_num,
        template_collar_note="模板「领缘条」1740×70 属旧领口（贯通门襟），本裁片图不采用",
    )


def collar_strip_pieces(regions=None):
    """领条＝三块平面裁片（前片左襟 / 后片 / 前片右襟＝左襟镜像）。
    每片 cmds 由 M/L/C/Z 组成（曲边是三次贝塞尔），**不是等宽直条、不用采样折线**；
    grain 沿用模板「领缘条」[1,0]。片内 note 写积分面积（≤16 字）。"""
    rg = regions or collar_regions()
    tpl_collar = next(p for p in TPL["pieces"] if p["name"] == "领缘条")
    out = []
    for r in rg["regions"]:
        out.append({
            "name": r["name"], "qty": 1,
            "cmds": json.loads(json.dumps(r["cmds"])),
            "grain": list(tpl_collar["grain"]),
            "notches": [],
            "marks": [],
            "aux": [],
            "points": [],
            "dims": [],
            "note": "A=%.2f mm²" % r["area"],
            "links": [], "dashed": [],
        })
    return out


def sheet_pieces_step5():
    """完整裁片图：前片 2 + 后片 2 + 领条 3 = **7 片**。
    前片沿用第 3 步片表（新领口红弧、旧边虚线、cmds 与模板逐项相同）；
    后片两片只对模板「后片半」做镜像变换；领条三块是新增（平面曲边区域，非等宽直条）。
    前 / 后片几何始终未改（geometry_changed=False）。"""
    pieces = sheet_pieces_step3()

    rb = back_piece()
    rb["name"] = "后片（右·半）"
    rb["qty"] = 1
    rb["marks"] = []
    rb["aux"] = []
    rb["points"] = []
    rb["dims"] = []
    rb["note"] = ""
    # 肩颈点刀口：后领口末端 (后领口半宽, 顶边)，与领条后段端头、前片领口弧起点三方对位
    rb["notches"] = [list(n) for n in rb["notches"]] + [[BACK_NECK_HALF, L]]
    lb = json.loads(json.dumps(rb))
    lb["name"] = "后片（左·半·镜像）"
    lb["cmds"] = mirror_cmds(rb["cmds"])
    lb["grain"] = [-rb["grain"][0], rb["grain"][1]]
    lb["notches"] = [[-n[0], n[1]] for n in rb["notches"]]
    pieces += [rb, lb]

    pieces += collar_strip_pieces()
    return pieces


# ---- 第 6 步（重做 2026-11-11 16:00）：领条＝一条带状，三段沿共边相接、首尾不接 ----
# 15:58 用户否定上一版（三块拼成自交闭合轮廓、视觉两层）：
#   「产物不会是这种两层的不明物体，而是一条由三部分组成的带状领子」
# 16:00 补充：「首尾相接 领条首尾不想接」⇒ 领条两端 P₂B / P₂′B′ 分开、不相接（不绕成环）。
#
# 做法＝沿共边依次**翻折展开**（刚性铰接，每段形状严格不变）：
#   段 1（左襟）不动；
#   段 2（后片）关于直线 P₁A 反射；
#   段 3（右襟）先随段 2 用同一反射，再关于**反射后的** P₁′A′ 反射。
# 反射是等距变换 ⇒ 边长 / 角度 / 面积全部不变（不拉伸、不近似、不量图）。
# 展开后三段沿 x 依次排开：段 3′ x[-220.6,-129.1]／段 2′ x[-144.0,-44.8]／段 1 x[-50,8.6]，
# 只在共边 P₁A、P₁′A′（各 30mm）处相接 ⇒ **不自交**，两端自然分开。
BAND_NAME = "领条"


def _seg_cross(p1, p2, p3, p4):
    """两线段严格相交（不含端点相切）时的交点，否则 None。用于如实记录自交。"""
    def cr(a, b, c):
        return (b[0] - a[0]) * (c[1] - a[1]) - (b[1] - a[1]) * (c[0] - a[0])
    d1, d2 = cr(p3, p4, p1), cr(p3, p4, p2)
    d3, d4 = cr(p1, p2, p3), cr(p1, p2, p4)
    if ((d1 > 0 > d2) or (d1 < 0 < d2)) and ((d3 > 0 > d4) or (d3 < 0 < d4)):
        t = d1 / (d1 - d2)
        return (p1[0] + t * (p2[0] - p1[0]), p1[1] + t * (p2[1] - p1[1]))
    return None


def _refl_pt(p, a, b):
    """点 p 关于过 a、b 的直线作镜像（等距变换）。"""
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy)
    dx, dy = dx / n, dy / n
    vx, vy = p[0] - a[0], p[1] - a[1]
    d = vx * dx + vy * dy
    return (a[0] + 2.0 * d * dx - vx, a[1] + 2.0 * d * dy - vy)


def _refl_cmds(cmds, a, b):
    """整条 cmds 关于直线 a—b 镜像（M/L/C 的点与控制点全部反射，Z 保留）。"""
    out = []
    for c in cmds:
        if c[0] == "Z":
            out.append(["Z"])
        elif c[0] in ("M", "L"):
            out.append([c[0], list(_refl_pt(c[1], a, b))])
        elif c[0] == "C":
            out.append(["C", list(_refl_pt(c[1], a, b)),
                        list(_refl_pt(c[2], a, b)), list(_refl_pt(c[3], a, b))])
    return out


def collar_band():
    """第 6 步核心：三段沿共边翻折展开成**一条开放的带状裁片**（首尾不接）。
    纯解析：反射是等距变换，段形状 / 面积严格不变。"""
    rg = collar_regions()
    cp = collar_points()
    P1, P2, P1p, P2p = (tuple(cp[k]) for k in ("P1", "P2", "P1p", "P2p"))
    A, B, Ap, Bp = (tuple(cp[k]) for k in ("A", "B", "Ap", "Bp"))
    regs = rg["regions"]
    c1, c2, c3 = [json.loads(json.dumps(r["cmds"])) for r in regs]

    # 段 2 关于 P₁A 反射；段 3 先同反射、再关于反射后的 P₁′A′ 反射
    c2r = _refl_cmds(c2, P1, A)
    P1p_r, Ap_r = _refl_pt(P1p, P1, A), _refl_pt(Ap, P1, A)
    c3r = _refl_cmds(_refl_cmds(c3, P1, A), P1p_r, Ap_r)

    P2p_r = _refl_pt(_refl_pt(P2p, P1, A), P1p_r, Ap_r)
    Bp_r = _refl_pt(_refl_pt(Bp, P1, A), P1p_r, Ap_r)
    Ap_r2 = _refl_pt(_refl_pt(Ap, P1, A), P1p_r, Ap_r)

    ta, tb = math.radians(ARC_END_DEG), math.radians(ARC_START_DEG)
    cub_r = arc_to_cubic(ta, tb, ARC_NSEG)               # P₂→P₁（多段）
    cub_l = [[mirror_x(q) for q in seg] for seg in cub_r]          # P₂′→P₁′
    cub3 = [[_refl_pt(_refl_pt(q, P1, A), P1p_r, Ap_r)
             for q in seg] for seg in _cub_rev(cub_l)]  # P₁′→P₂′（反射两次）

    edges = [
        dict(kind="C", a=P2, b=P1, ctrl=cub_r, name="下缘 段① 领口弧 P₂→P₁"),
        dict(kind="L", a=P1, b=P1p_r, name="下缘 段② 后颈直线 P₁→P₁′"),
        dict(kind="C", a=P1p_r, b=P2p_r, ctrl=cub3, name="下缘 段③ 领口弧 P₁′→P₂′"),
        dict(kind="L", a=P2p_r, b=Bp_r, name="端头 段③ P₂′→B′"),
        dict(kind="L", a=Bp_r, b=Ap_r, name="上缘 段③ B′→A′"),
        dict(kind="L", a=Ap_r, b=A, name="上缘 段② A′→A"),
        dict(kind="L", a=A, b=B, name="上缘 段① A→B"),
        dict(kind="L", a=B, b=P2, name="端头 段① B→P₂"),
    ]

    cmds = [["M", list(P2)]]
    for e in edges:
        if e["kind"] == "L":
            cmds.append(["L", list(e["b"])])
        else:
            for c in e["ctrl"]:
                cmds.append(["C", list(c[1]), list(c[2]), list(c[3])])
    cmds.append(["Z"])

    joints = [math.dist(edges[i - 1]["b"], edges[i]["a"]) for i in range(len(edges))]
    joints_max = max(joints)

    I = 0.0
    for e in edges:
        I += _line_green(e["a"], e["b"]) if e["kind"] == "L" else _cub_green(e["ctrl"])
    area_signed = 0.5 * I

    pts = sheet.sample(cmds, BEZIER_SAMPLES)
    if pts[0] != pts[-1]:
        pts.append(pts[0])
    area_numeric = _shoelace(pts)
    perim = sum(math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1))

    # 自交（应为 0）：展开后不自交是关键判据
    co = sheet.sample(cmds, 256)
    if co[0] != co[-1]:
        co.append(co[0])
    nseg = len(co) - 1
    raw = []
    for i in range(nseg):
        for j in range(i + 2, nseg):
            if i == 0 and j == nseg - 1:
                continue
            x = _seg_cross(co[i], co[i + 1], co[j], co[j + 1])
            if x is not None:
                raw.append(x)
    uniq = []
    for x in raw:
        if not any(math.dist(x, u) < 0.5 for u in uniq):
            uniq.append(x)

    segs = [
        dict(name="段① 前片左襟", idx=1, area=regs[0]["area"], cmds=c1,
             role="基准，未镜像；下缘右 60° 弧、上缘 A→B"),
        dict(name="段② 后片", idx=2, area=regs[1]["area"], cmds=c2r,
             role="关于 P₁A 反射展开；下缘后颈直线、上缘 A′→A"),
        dict(name="段③ 前片右襟", idx=3, area=regs[2]["area"], cmds=c3r,
             role="两次反射展开；＝段① 的镜像"),
    ]
    seams = [
        dict(name="共边 P₁A（段①|段②）", a=P1, b=A, length=math.dist(P1, A)),
        dict(name="共边 P₁′A′（段②|段③）", a=P1p_r, b=Ap_r, length=math.dist(P1p_r, Ap_r)),
    ]
    ends = [
        dict(name="端头 B→P₂（段①）", a=B, b=P2, length=math.dist(B, P2)),
        dict(name="端头 P₂′→B′（段③）", a=P2p_r, b=Bp_r, length=math.dist(P2p_r, Bp_r)),
    ]

    def edesc(e):
        d = dict(kind=e["kind"], name=e["name"], a=list(e["a"]), b=list(e["b"]))
        if e["kind"] == "L":
            d.update(length=math.dist(e["a"], e["b"]))
        else:
            d.update(ctrl=[list(q) for q in e["ctrl"]])
        return d

    return dict(
        name=BAND_NAME,
        method="三段沿共边 P₁A / P₁′A′ 依次翻折展开（刚性铰接）：段①不动、段②关于 P₁A 反射、"
               "段③两次反射；展开成一条开放带状裁片，两端 P₂B / P₂′B′ 分开、首尾不接",
        basis="第 3/4/5 步解析几何；反射为等距变换，无拉伸/无近似/不量图、无新参数",
        edges=[edesc(e) for e in edges],
        edge_count=len(edges),
        joints_max=joints_max,
        cmds=cmds,
        segments=segs,
        seams=seams,
        ends=ends,
        area_total=rg["area_total"],
        area_signed=area_signed,
        area_numeric=area_numeric,
        area_diff=abs(area_signed) - area_numeric,
        perimeter=perim,
        self_intersection_count=len(uniq),
        self_intersections=[list(x) for x in uniq],
        flat_cut=True,
        curve_definition="三次贝塞尔 C + 直线 L；cmds 只含 M/L/C/Z，与 sheet.py 出图定义一致",
        P1=list(P1), P2=list(P2), P1p=list(P1p), P2p=list(P2p), A=list(A), B=list(B),
        P1p_r=list(P1p_r), Ap_r=list(Ap_r), P2p_r=list(P2p_r), Bp_r=list(Bp_r),
        regions_area=[r["area"] for r in regs],
    )


# ── 领条：照 ming-gaojiaoling 的「领缘条」算法移植（2026-12-08 用户令）──────
# ming 的做法（geo.py 第 749–774 行）：
#   领缘条＝**一条矩形**，长＝领口周长（左右两段 L 弧＋后领段），
#   裁宽＝成品宽 ×2（沿中线对折），对折线画在 width/2 处，布纹沿条长。
#   长度不是量出来的，是**由领口线反推**——所以领条永远跟领口等长。
# 本版竖领的适配：
#   · 领口周长 ＝ 右 60° 弧（P2→P1）＋ 后领口直线（P1→P1′，=2×95）＋ 左 60° 弧（P1′→P2）
#     ＝ 2×ARC_LENGTH ＋ 190 ＝ 414.1144；
#   · 成品宽沿用本版口径 COLLAR_H＝30 ⇒ 裁宽 60，对折线在 30；
#   · 四条边都装领/相接（缝份 10），对折线进 FOLD 图层（ming 把上缘标成 fold，这里不沿用：
#     那条边其实也要缝到领口另一侧）。
# ── 上领条（ming 式原位装领）2026-12-08 21:2x 用户令 ─────────────────
# 用户：「仿照 ming-gaojiaoling 方法上领条……过 P2 点外边缘应当往左上」。
# ming 的做法（ming/flat.py 的 collar_band，见 out/平铺线稿_预览.png）：
#   内缘 ＝ 领口线 L 本身（前弧段 ＋ 后领口段）；
#   外缘 ＝ 前弧段的同心圆 R−C（法向等宽 C），到颈侧点后**直线连到后中顶点 (0, L+C)**；
#   端面 ＝ 端点处沿衣片边线截外缘（ming 用 HH1）。
#   领条整体画在**衣片外侧**（不在领洞里）：前弧段往圆心 o 那一侧、后段往上。
# 本版照此办理（C = COLLAR_H = 30）：
#   内缘：P2 →(R 弧)→ P1 → 后领口直线 y=L → 后中
#   外缘：P2o = O + (R−30)·(P2−O)/R → (半径 90 的弧)→ P1o →(直线)→ (0, L+30)
#   端面：P2 → P2o（沿 P2 的半径）
#         实算 P2o = (0.4839, 750.7474)（内部镜像侧）；右片视角镜像后 = (−0.4839, 750.7474)
#         ⇒ 端面自 P2 起偏**左上** 0.92°，正合用户「过 P2 点外边缘往左上」。
#   后中：两半在 x=0、y∈[L, L+30] 正好共边（内缘到 (0,L)、外缘到 (0,L+30)）。
#   注：外缘从 P1o 到 (0,L+30) 是直线 ⇒ 后领口这一段领宽由 30 略收窄到 30（中点约 25），
#       与 ming 的「颈侧点收窄、后中收成顶点」同一手法；换来的好处是整条领条不自交。
def collar_band_2d(w=None, n=48):
    """ming 式上领条的两半（内部镜像侧坐标）。返回点列、关键点、面积。"""
    w = COLLAR_H if w is None else float(w)
    O = ARC_CENTER
    R = ARC_R
    R2 = R - w
    rr = points_resolved()
    P1 = tuple(rr["P1"])
    P2 = tuple(rr["P2"])
    y_back = L + w
    a0 = math.atan2(P1[1] - O[1], P1[0] - O[0])
    a1 = math.atan2(P2[1] - O[1], P2[0] - O[0])
    sw = (a1 - a0 + math.pi) % (2.0 * math.pi) - math.pi
    inner = [(O[0] + R * math.cos(a0 + sw * i / n), O[1] + R * math.sin(a0 + sw * i / n))
             for i in range(n + 1)]
    inner[0] = list(P1)
    inner[-1] = list(P2)
    u2 = ((P2[0] - O[0]) / R, (P2[1] - O[1]) / R)
    P2o = (O[0] + R2 * u2[0], O[1] + R2 * u2[1])
    P1o = (O[0] + R2 * math.cos(a0), O[1] + R2 * math.sin(a0))
    outer = [(O[0] + R2 * math.cos(a0 + sw * i / n), O[1] + R2 * math.sin(a0 + sw * i / n))
             for i in range(n + 1)]
    outer[0] = list(P1o)
    outer[-1] = list(P2o)
    apex = (0.0, y_back)
    poly = ([tuple(q) for q in reversed(inner)]        # P2 → P1
            + [(0.0, L), apex]                          # 后领口内缘 → 后中顶点
            + [tuple(q) for q in outer])                # P1o →(直线)→ … → P2o
    # 闭合边 P2o → P2 ＝ 端面
    area = _shoelace(poly)
    half = dict(poly=poly, inner=inner, outer=outer,
                P1=P1, P2=P2, P2o=P2o, P1o=P1o, apex=apex,
                area=area, end_face=[list(P2), list(P2o)],
                end_face_len=math.dist(P2, P2o),
                back_in=[list(P1), [0.0, L]], back_out=[list(P1o), list(apex)])
    left = dict(half)
    left["poly"] = [(-q[0], q[1]) for q in half["poly"]]
    left["inner"] = [[-q[0], q[1]] for q in half["inner"]]
    left["outer"] = [[-q[0], q[1]] for q in half["outer"]]
    left["P1"] = (-P1[0], P1[1])
    left["P2"] = (-P2[0], P2[1])
    left["P2o"] = (-P2o[0], P2o[1])
    left["P1o"] = (-P1o[0], P1o[1])
    left["apex"] = [-apex[0], apex[1]]
    left["end_face"] = [[-P2[0], P2[1]], [-P2o[0], P2o[1]]]
    left["back_in"] = [[-P1[0], P1[1]], [0.0, L]]
    left["back_out"] = [[-P1o[0], P1o[1]], [-apex[0], apex[1]]]
    return dict(w=w, R=R, R2=R2, O=O, y_back=y_back, halves=[half, left],
                area_half=area, area_total=2.0 * area,
                area_rect=collar_neck_length() * w,
                end_face_len=half["end_face_len"], P2o=list(P2o), P1o=list(P1o),
                apex=apex)

# ── 上领条 ②（shenyi 古制式：连续等距 ＋ 后领带 miter 转角）2026-12-08 21:5x 用户令 ──
# 用户：「参考 shenyi（古制）系列的领条算法，让领条连续等距，在这种情况下，
#        后片两边应该有转角，而不是现在这样与前分离」。
#
# shenyi 的口径（hanfu-shenyi/pattern/collar.py）：
#   领条 ＝ 与襟缘**平行的等宽带**；到肩线处**转折**成后领带；
#   「顶半宽由 miter 闭式解出」⇒ 转角处不是随便切一刀，而是两条等距边的交点。
# 本版照此办理（带宽 w = COLLAR_H = 30）：
#   ＊ 前弧带：内缘＝领口弧（R），外缘＝同心 R−w；
#   ＊ 后领带：内缘＝后领口直线 y=L，外缘＝平行线 y=L+w；
#   ＊ **转角**：后领带上缘的两个端点 = 偏心圆（圆心 O_f、半径 R−w）与 y=L+w 的交点，
#        半宽 xm 由 miter 闭式解出：xm = O_f.x + √((R−w)² − (L+w−O_f.y)²)；
#        从 P1(95,770) 到 (xm, L+w) 的那条斜边就是「转角边」（后片两侧的转角）。
#   实算：xm = 81.9997（内部镜像侧 −81.9997），后领带下宽 190、上宽 163.999。
#   领条展开长不变：2×(R 弧长) + 190 = 407.2972。
def collar_band_shenyi(w=None, n=96):
    """shenyi 式连续等距领条（内部镜像侧坐标）：前弧带 ＋ 后领带梯形，miter 转角。"""
    w = COLLAR_H if w is None else float(w)
    O = ARC_CENTER
    R = ARC_R
    R2 = R - w
    ytop = L + w
    dy = ytop - O[1]
    dx = math.sqrt(max(0.0, R2 * R2 - dy * dy))
    xm = O[0] - dx                       # 内部侧取 x 较小的一支（＝右片视角的 +82）
    rr = points_resolved()
    P1 = tuple(rr["P1"])
    P2 = tuple(rr["P2"])
    P1p = (-P1[0], P1[1])
    a1 = math.atan2(P1[1] - O[1], P1[0] - O[0])
    a2 = math.atan2(P2[1] - O[1], P2[0] - O[0])
    sw = (a2 - a1 + math.pi) % (2.0 * math.pi) - math.pi
    inner = [(O[0] + R * math.cos(a1 + sw * i / n), O[1] + R * math.sin(a1 + sw * i / n))
             for i in range(n + 1)]
    inner[0] = list(P1)
    inner[-1] = list(P2)
    outer = [(O[0] + R2 * math.cos(a1 + sw * i / n), O[1] + R2 * math.sin(a1 + sw * i / n))
             for i in range(n + 1)]
    sec = [tuple(q) for q in inner] + [tuple(q) for q in reversed(outer)]
    sec_l = [(-q[0], q[1]) for q in sec]
    trap = [P1, (xm, ytop), (-xm, ytop), P1p]
    return dict(w=w, R=R, R2=R2, ytop=ytop, miter_half=xm,
                top_w=2.0 * abs(xm), bot_w=2.0 * BACK_NECK_HALF,
                corner_r=(xm, ytop), corner_l=(-xm, ytop),
                slant_r=[list(P1), [xm, ytop]], slant_l=[[-P1[0], P1[1]], [-xm, ytop]],
                sector_r=sec, sector_l=sec_l, trapezoid=[list(q) for q in trap],
                arc_len=ARC_LENGTH, outer_arc_len=ARC_LENGTH * R2 / R,
                length=2.0 * ARC_LENGTH + 2.0 * BACK_NECK_HALF,
                note="前弧带（R−w 同心）＋ 后领带梯形，转角＝偏心圆∩y=L+w 的 miter 交点")

def collar_neck_length():
    """领口周长（与领口同一套几何）：2×弧长 ＋ 后领口。"""
    return 2.0 * ARC_LENGTH + 2.0 * BACK_NECK_HALF


def collar_strip(w=None):
    """竖领领条（ming 领缘条算法的移植）：矩形条，长＝领口周长，宽＝2×成品宽。"""
    w = COLLAR_H if w is None else float(w)
    Ln = collar_neck_length()
    cut_w = 2.0 * w
    corner = [(0.0, 0.0), (Ln, 0.0), (Ln, cut_w), (0.0, cut_w)]
    s_sh1 = ARC_LENGTH                       # 肩点 P1（右）
    s_mid = ARC_LENGTH + BACK_NECK_HALF      # 后中
    s_sh2 = ARC_LENGTH + 2.0 * BACK_NECK_HALF  # 肩点 P1′
    return dict(width=w, cut_w=cut_w, length=Ln, corner=corner,
                fold=[[0.0, w], [Ln, w]],
                neck=dict(arc=ARC_LENGTH, back=2.0 * BACK_NECK_HALF,
                          total=Ln, check=abs(Ln - (2.0 * ARC_LENGTH + 190.0))),
                notches=[[0.0, 0.0], [s_sh1, 0.0], [s_mid, 0.0], [s_sh2, 0.0], [Ln, 0.0]],
                marks=[[[0.0, w], [Ln, w]]],
                cmds=[["M", list(corner[0])], ["L", list(corner[1])],
                      ["L", list(corner[2])], ["L", list(corner[3])], ["Z"]],
                edge_kind=["seam", "seam", "seam", "seam"],
                note="矩形领条：长 %.2f（＝领口周长 2×%.3f＋190）／裁宽 %.0f（成品 %.0f，中线对折）"
                     % (Ln, ARC_LENGTH, cut_w, w))


def collar_band_piece(band=None):
    """领条裁片：ming 领缘条算法的移植（矩形、长＝领口周长、宽＝2×30、中线对折）。"""
    st = collar_strip() if band is None else band
    p = dict(name="领条", qty=1,
             cmds=json.loads(json.dumps(st["cmds"])),
             grain=[1.0, 0.0],
             edge_kind=list(st["edge_kind"]),
             fold=[list(st["fold"])],
             notches=[list(q) for q in st["notches"]],
             marks=[], aux=[], points=[], links=[], dashed=[],
             dims=[("L", [0.0, 0.0], [st["length"], 0.0], "领条长 %.2f（＝领口周长）" % st["length"]),
                   ("L", [st["length"], 0.0], [st["length"], st["cut_w"]],
                    "裁宽 %.0f ＝ 2×%.0f" % (st["cut_w"], st["width"]))],
             note=st["note"])
    p["meta"] = dict(length=st["length"], width=st["width"], cut_w=st["cut_w"],
                     arc=st["neck"]["arc"], back=st["neck"]["back"],
                     area=st["length"] * st["cut_w"])
    return p


def _with_seam(p):
    net, cut, info = seam.allow_polygon(p["cmds"], p["edge_kind"])
    ok, msgs = seam.self_check(net, cut, p["edge_kind"])
    p["cmds_cut"] = seam.cmds_of(cut)
    p["seam_info"] = dict(ok=ok, msgs=msgs, segments=info["segments"])
    return p


# ── 前后连裁（2026-12-07，照 ming / zhidui / tang 的同一口径）──────────
def merged_body_piece():
    """前片（右）镜像到 +x ＋ 后片（右·半）上下颠倒，沿共边（袖上缘＋肩线）
    去掉缝份、合二为一。片＝右半；左半镜像得到。门襟缘边/领条另出，不并进来。"""
    fr = next(p for p in sheet_pieces_step3() if p["name"].startswith("前片（右）"))["cmds"]
    bk = back_piece()["cmds"]
    F = mirror_cmds(fr)
    B = [[c[0]] + [[q[0], q[1]] for q in c[1:]] if c[0] != "Z" else ["Z"] for c in bk]

    # 袖上缘拉平：已在 front_piece()/back_piece() 里由 _flatten_sleeve_top 统一抬到 y=L
    # （下面这条判据只对未抬平的旧数据兜底，正常不再触发）
    for chain in (F, B):
        for c in chain:
            if c[0] == "C" and abs(c[3][0] - 530.0) < 1e-6 and abs(c[3][1] - (L - 3.4)) < 0.5:
                c[3][1] = L

    def mir(p):
        return [round(p[0], 4), round(2.0 * L - p[1], 4)]

    def mseg(c):
        return ["Z"] if c[0] == "Z" else [c[0]] + [mir(q) for q in c[1:]]

    def rev(c, start):
        return ["L", [start[0], start[1]]] if c[0] == "L" else \
               ["C", list(c[2]), list(c[1]), [start[0], start[1]]]

    # 2026-12-07 第 2 步（用户令）：门襟边改为**过 P₂ 的竖线、止于下摆**（x=0，不再有越中量）
    # 2026-12-08：门襟下端＝**中缝下端点 (0,0)**。动点 J 与「前片外缘 P2–J–左缘」
    # 属于**续衽**（另出一片、沿这条中缝缝上来），不改变原生前片的左缘。
    i_flap = next(i for i, c in enumerate(F) if c[0] == "L" and abs(c[1][0] + 135.0) < 1e-6)   # 门襟 L
    F[i_flap][1] = [0.0, 0.0]
    F[i_flap - 1][1] = [F[i_flap - 1][1][0], F[i_flap - 1][1][1]]
    i_hem = i_flap + 1                                                                          # 摆 C
    startsF = [tuple(F[0][1])] + [tuple(F[i][-1]) for i in range(0, len(F) - 1)]
    startsB = [tuple(B[0][1])] + [tuple(B[i][-1]) for i in range(0, len(B) - 1)]

    cmds = [["M", list(F[i_flap][1])]]                    # ① 门襟下角 (-135,0)
    cmds.append(["L", list(F[i_flap - 1][1])])            # ② 门襟边（反向）
    for i in range(i_flap - 2, -1, -1):                   # ③ 领口弧（反向，含起点 F[0]）
        cmds.append(["L", list(F[i][1])])
    cmds.append(["L", [0.0, L]])                          # ④ 后领口
    cmds.append(["L", [0.0, 2.0 * L]])                    # ⑤ 后中缝
    for i in range(1, 6):                                 # ⑥ 后摆/侧/腋/袖底 → 袖口下角
        cmds.append(mseg(B[i]))
    cmds.append(mseg(B[6]))                               # ⑦ 后袖口
    _i8 = len(cmds)
    cmds.append(mseg(B[7]))                               # ⑧ 后袖口上角 → 折点
    _i9 = len(cmds)
    cmds.append(rev(F[i_flap + 7], startsF[i_flap + 7]))  # ⑨ 前袖口上角（反向）
    cmds.append(rev(F[i_flap + 6], startsF[i_flap + 6]))  # ⑩ 前袖口
    for i in (i_flap + 5, i_flap + 4, i_flap + 3, i_flap + 2, i_hem):
        cmds.append(rev(F[i], startsF[i]))                # ⑪ 前袖底→腋→侧→摆
    cmds.append(["Z"])

    ek = (["seam"]                                    # 门襟边
          + ["seam"] * (i_flap - 1)                   # 领口弧（F[i_flap-2..0] 反向）
          + ["seam", "seam"]                          # 后领口 / 后中缝
          + ["free", "seam", "seam", "seam", "seam"]  # 后摆 / 侧 / 腋 / 袖底×2
          + ["free", ("free", 0.0), ("free", 0.0), "free"]   # 后袖口 / 上角（折点，不放缝份）/ 前上角 / 前袖口
          + ["seam", "seam", "seam", "seam", "free"]) # 前袖底×2 / 腋 / 侧 / 前摆
    # 2026-12-08：袖上缘（含袖口、折点）全部抬到 y=L 后，⑧⑨ 退化成 y=L 上「出去再回来」
    # 的一段零宽凸台 ⇒ 直接删掉两段，袖口边变成 (550, L) → (550, 626.3) 一条连续竖线。
    if all(abs(q[1] - L) < 1e-9 for c in (cmds[_i8], cmds[_i9]) for q in c[1:]):
        del cmds[_i9]
        del cmds[_i8]
        del ek[_i9 - 1]
        del ek[_i8 - 1]
    n = sum(1 for c in cmds if c[0] in ("L", "C"))
    assert len(ek) == n, "边表 %d ≠ 可画段 %d" % (len(ek), n)

    fold = [[[550, L], [285, L], [95, L]]]        # 折线延伸到袖口端 (550, L)
    p = dict(name="衣身（前后连裁·右半）", qty=1, cmds=cmds, edge_kind=ek,
             grain=[0, 1], notches=[], fold=fold,
             dims=[("L", [0.0, 0.0], [0.0, 2.0 * L], "前后总长 %.0f" % (2.0 * L))],
             note="前后连裁：袖上缘＋肩线＝折线（无肩缝）；后中与镜像片拼合")
    p = _with_seam(p)
    left = json.loads(json.dumps(p))
    left["cmds"] = mirror_cmds(p["cmds"])
    left["cmds_cut"] = mirror_cmds(p["cmds_cut"])     # 毛样直接镜像，不重算（重算会在折点尖角处崩）
    left["name"] = "衣身（前后连裁·左半·镜像）"
    left["fold"] = [[[-q[0], q[1]] for q in mk] for mk in fold]
    left["dims"] = []
    left["note"] = "右半的镜像；后中与右半拼合（后中缝不另画）"
    return p, left


def sheet_pieces_step6():
    """完整裁片图：前片 2 + 后片 2 + 领条 1（一条带状，三段）+ 门襟缘边 1（qty=2）= **6 片**。

    门襟缘边为试验竖领**通用构件**（见 placket_facing_piece），2026-11-23 并入定稿片表，
    使 studio 视图与排料/DFF 都能看到它；几何只读、不影响其余 5 片。
    """
    # 2026-12-07 前后连裁：前片（右）＋ 后片（右·半）合二为一 → 衣身右半 ＋ 左半（镜像）
    body, body_l = merged_body_piece()
    body["notches"] = [[BACK_NECK_HALF, L]]

    cb = collar_band_piece()          # 领条：ming 领缘条算法移植（矩形，长＝领口周长）
    pf = placket_facing_piece()
    out = [body, body_l, _with_seam(cb), _with_seam(pf)]
    # 2026-12-08 收尾：续衽（外襟）——J=(0,0) 时退化为零宽，此版没有续衽
    xu = xuren_piece()
    if xu is not None:
        out += [xu[0], xu[1]]
    return out



# ---- 试验竖领通用构件：门襟缘边（wrap the lap edge with a rectangular strip）----
# 用户 2026-11-23：「补充一个试验竖领通用的东西：门襟缘边，宽度同后领条宽。」
# 用户 2026-12-07：「确保门襟缘边算法——无论门襟如何改变，都是沿门襟缝好包裹边缘的矩形布条。」
#
# 口径（纯解析，不量图、不读模板常数）：
#   · **缝从当前几何取**：lap_seam_points() 直接沿连裁衣身走——门襟下角 H → 领口下端点 P₂。
#     门襟怎么改（竖／斜／带弧），这条缝就怎么改；缘边的长度**只**由它决定。
#   · **条永远是矩形**：长 L ＝ 门襟缝展开长，宽 W ＝ (外+内)×COLLAR_H ＝ 60。
#     门襟变，只有 L 变；矩形性质与门襟形状无关（带弧时 L 取弧长，条仍是直条）。
#   · **对折边 ＝ 门襟缝本身**：条对折后 30 落在门襟外、30 落在门襟内，
#     两半把布边夹在中间 ⇒ 「包裹边缘」的几何本义。对折处不加缝份（fold＝0）。
#   · 布纹 ∥ 条长（带状片一律如此，承 2026-11-23 口径）。
PLACKET_OUT = 1          # 门襟外侧占几个「领条宽」
PLACKET_IN = 1           # 门襟内侧占几个「领条宽」
KNOB_PLACKET_W = knob("PLACKET_W")   # 单层宽（旋钮）
PLACKET_W = KNOB_PLACKET_W * (PLACKET_OUT + PLACKET_IN)   # 裁片总宽＝2×单层宽
PLACKET_END_ALLOW = 0.0  # 两端余量（默认 0：净长正好等于门襟缝长）
PLACKET_ARC_N = 16       # 门襟缝若带弧，采样段数（只影响展长精度）
PLACKET_NSEG = 4         # 矩形四条边（cmds 用 4 点 + Z）


def lap_seam_points(body=None):
    """门襟缝（右半片）的实际折线：门襟下角 H → 领口下端点 P₂。

    不从常数 V/H 取，也不从模板取——**直接从当前连裁衣身**读：
    merged_body_piece() 的第 0 段（M＝门襟下角）起，逐段走到 P₂ 为止。
    所以门襟几何一改，这里的缝与长度自动跟着改。
    """
    # 2026-12-08 收尾（用户令）：门襟缘边**只包 P2–J 这一段**，
    # 过 J 的左缘（2026-12-09 前为「垂线」）不包。J=(0,0) 时 P2–J 就是那条竖线，长度仍是 720.7512。
    _e = lap_edge()
    _p2 = tuple(points_resolved()["P2"])
    _pts = [_p2, tuple(_e["J"])]
    _out = [_pts[0]]
    for q in _pts[1:]:
        if math.dist(_out[-1], q) > 1e-9:
            _out.append(q)
    return _out


def _lap_seam_from_body(body=None):
    if body is None:
        body, _unused_left = merged_body_piece()
    cmds = body["cmds"]
    _p2 = tuple(points_resolved()["P2"])
    pts = [tuple(cmds[0][1])]
    for c in cmds[1:]:
        if c[0] == "L":
            pts.append(tuple(c[1]))
        elif c[0] == "C":
            p0 = pts[-1]
            p1, p2c, p3 = tuple(c[1]), tuple(c[2]), tuple(c[3])
            for i in range(1, PLACKET_ARC_N + 1):
                t = i / float(PLACKET_ARC_N)
                mt = 1.0 - t
                pts.append((mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0]
                            + 3 * mt * t * t * p2c[0] + t ** 3 * p3[0],
                            mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1]
                            + 3 * mt * t * t * p2c[1] + t ** 3 * p3[1]))
        else:
            break
        if math.dist(pts[-1], _p2) < 1e-6:
            break
    return pts


def lap_seam_length(pts=None, body=None):
    """门襟缝展开长（直边＝直线长；带弧＝折线长）。"""
    q = list(pts) if pts is not None else lap_seam_points(body)
    return sum(math.dist(q[i], q[i + 1]) for i in range(len(q) - 1))


# ── 襟点 J：门襟边下端的**动点**（2026-12-08 用户令）──────────────────────
# 用户：「在 P2 由旋钮传参固定的情况下，让点（现在过 P2 垂线交于下摆的那个点）可以移动
#        （不限在下摆上。例外襟也就是右片，范围是左片整个区域）」
# 本步**只构造这个点**：位置由参数给，合法范围＝**左片**（对面那半片）的区域；
# 边的接法（门襟边怎么连、中缝、续衽）与缘边一概不动。
# 两个旋钮（2026-12-08 用户令：J 的位置由两个旋钮调控）
KNOB_XUR = knob("XUR")    # 越中量：J 向 −x 移动多少毫米（默认 135 ＝ 与门襟越中 135 同量；0 ⇒ 无续衽）
KNOB_JY = knob("JY")      # J 的高度：毫米（默认 60；最低 0＝落在摆线上，此时无续衽）
LAP_END = (0.0, 0.0)      # 兼容旧名：＝P₂ 垂线与下摆的交点（默认）
LAP_END_FRONT_Y = L       # 前片段的上界（y ≤ L 为前襟，其上为后片部分）
# 2026-12-08 用户令：「区域限定在前襟」⇒ 默认只在前襟那一段（y ≤ L）里跑。
LAP_END_REGION = "front"


def lap_end(j=None):
    """襟点 J：门襟边的下端。

    不给参数时由**两个旋钮**算：J = (−KNOB_XUR, KNOB_JY)。
    默认 KNOB_XUR=135、KNOB_JY=60 ⇒ J=(−135, 60)：越中 135（与门襟越中同量）、
    抬到起翘 60（0 会落在摆线上，判越界）。
    """
    if j is not None:
        return (float(j[0]), float(j[1]))
    return (-float(KNOB_XUR), float(KNOB_JY))


def lap_end_region(part=None, body=None):
    """襟点 J 的允许区域＝**左片**（对面那半片）的轮廓。

    part="all"   → 整片（连裁后含后片部分，y 0…2L）
    part="front" → 只取前襟那一段（y ≤ L）
    返回闭合点列（首尾不重复），供点是否在内、以及出图用。
    """
    part = LAP_END_REGION if part is None else part
    if body is None:
        body, _l = merged_body_piece()
    poly = [(-q[0], q[1]) for q in _sample_closed(body["cmds"])]
    if part == "all":
        return poly
    if part != "front":
        raise ValueError("part 只能是 'all' 或 'front'")
    try:
        from shapely.geometry import Polygon as _Pg, box as _box
        g = _Pg(poly).buffer(0).intersection(_box(-1e6, -1e6, 1e6, LAP_END_FRONT_Y))
        if g.is_empty:
            return []
        rings = [g] if g.geom_type == "Polygon" else list(g.geoms)
        best = max(rings, key=lambda r: r.area)
        return [(float(x), float(y)) for x, y in best.exterior.coords[:-1]]
    except Exception:
        return [(x, y) for x, y in poly if y <= LAP_END_FRONT_Y + 1e-9]


def lap_end_ok(p=None, part=None, tol=0.0):
    """J 是否落在允许区域内（**含边界**；tol>0 允许外扩 tol 毫米）。"""
    q = lap_end(p)
    poly = lap_end_region(part)
    if not poly:
        return False
    try:
        from shapely.geometry import Polygon as _Pg, Point as _Pt
        return _Pg(poly).buffer(0).buffer(tol).covers(_Pt(q))     # covers：含边界
    except Exception:
        inside = False
        for i in range(len(poly)):
            x0, y0 = poly[i]
            x1, y1 = poly[(i + 1) % len(poly)]
            if (y0 > q[1]) != (y1 > q[1]):
                xx = x0 + (q[1] - y0) * (x1 - x0) / (y1 - y0)
                if xx > q[0]:
                    inside = not inside
        return inside


# ── P2–J：门襟边，**直线**一等实体（2026-12-08 用户定：参照 ming 的 L 的处理）──
# 与 ming 的对应关系：
#   ming 的 L（领口线）＝圆 (o,R) 上的弧，由它派生 P1′＝L∩中缝、Γ_C＝R−C 等；
#   ming 的前片外缘＝heel→P2 的一条**直线**，用 u_edge＝_unit(heel,P2p) 表达，
#     续衽左缘 HH1 ∥ 它、P0＝HH1∩L 圆、按弧长比例 _t_p0 切边表。
#   本版型的 P2–J 就是同一类东西：**一条直线**（端点 P2 由旋钮固定、J 是动点），
#   也按同样方式「处理」——给单位方向 u、长度、与中缝/领口弧的交点、等距平行线、
#   以及沿线分割参数，供后面的缘边、续衽、中缝各自取用。
def lap_edge(j=None):
    """门襟边 P2→J（直线）及其派生量。

    返回 dict：
      P2, J        端点（P2 由旋钮定；J 是动点，范围见 lap_end_ok）
      u            单位方向（P2→J）
      length       |P2J|
      deg          相对竖直向下（−y）的偏角，正值向 −x（越中）
      mid_hit      与中缝 x=0 的**另一个**交点（一般 None：线段只在中缝上有一点＝P2）
      neck_hits    与领口弧圆的交点（除 P2 外；一般 None）
      parallel(d)  向衣身内侧等距 d 的平行线（d 默认 30＝缘边宽），返回两点
      inside_frac  线段落在「前襟·左片」区域内的比例（1.0 ＝ 整段都在里面）
      ok           J 是否合法（在允许区域内）
    """
    import math as _m
    P2_ = tuple(points_resolved()["P2"])
    J_ = lap_end(j)
    dx, dy = J_[0] - P2_[0], J_[1] - P2_[1]
    n = _m.hypot(dx, dy)
    if n < 1e-9:
        raise ValueError("襟点 J 与 P2 重合，门襟边无长度")
    u = (dx / n, dy / n)
    deg = _m.degrees(_m.atan2(-u[0], -u[1]))      # 与「竖直向下」的夹角，向 −x 为正

    # 与中缝 x=0 的交点（除起点 P2 外）
    mid_hit = None
    if abs(u[0]) > 1e-12:
        t = -P2_[0] / u[0]
        if 1e-9 < t < 1.0 - 1e-9:
            mid_hit = (P2_[0] + u[0] * t, P2_[1] + u[1] * t)

    # 与领口弧圆的交点（除 P2 外）
    neck_hits = []
    try:
        arc = _arc_geometry()
        ox, oy = arc["center"]
        R = arc["R"]
        fx, fy = P2_[0] - ox, P2_[1] - oy
        b = 2.0 * (fx * u[0] + fy * u[1])
        c = fx * fx + fy * fy - R * R
        disc = b * b - 4.0 * c
        if disc >= 0.0:
            for t in ((-b + _m.sqrt(disc)) / 2.0, (-b - _m.sqrt(disc)) / 2.0):
                if 1e-6 < t <= 1.0 + 1e-9:
                    neck_hits.append((P2_[0] + u[0] * t, P2_[1] + u[1] * t))
    except Exception:
        pass

    # 向衣身内侧的平行线（右半片：内侧＝+x 那侧）
    nrm = (u[1], -u[0])
    try:
        if not lap_end_ok((P2_[0] + nrm[0] * 5.0, P2_[1] + nrm[1] * 5.0), "all"):
            nrm = (-nrm[0], -nrm[1])
    except Exception:
        pass

    def parallel(d=COLLAR_H):
        return [(P2_[0] + nrm[0] * d, P2_[1] + nrm[1] * d),
                (J_[0] + nrm[0] * d, J_[1] + nrm[1] * d)]

    # 线段落在前襟·左片区内的比例
    inside = 0.0
    try:
        from shapely.geometry import Polygon as _Pg, LineString as _Ls
        poly = _Pg(lap_end_region("front")).buffer(0)
        seg = _Ls([P2_, J_])
        L = seg.length or 1.0
        inside = poly.intersection(seg).length / L
    except Exception:
        inside = float("nan")

    return dict(P2=P2_, J=J_, u=u, length=n, deg=deg,
                mid_hit=mid_hit, neck_hits=neck_hits,
                nrm=nrm, parallel=parallel, inside_frac=inside,
                ok=lap_end_ok(J_))


# ── 续衽片（2026-12-08 用户令）────────────────────────────────────────
# 用户：「前片外缘的构造：过 J 作垂线交于下摆。垂线 ＋ P2J 就是前片外缘。
#        过 P2 的垂线就是中缝——缝合续衽（P2-J-垂线-中缝 所围）与原生前片。」
#        「下摆：对于外襟（右片续衽）就是其下摆的延长线，反之同理」（下摆重合）。
#
# **2026-12-09 用户令**：「原先 J 作垂线交下摆，现在改为和 ming-gaojiaoling 一样的作平行线交下摆；
#   P2J 不动，改的就是 J 作垂线交下摆的那条垂线；平行的对象是**原生前片外缘**（＝模板门襟边 V→H，U_LAP）」。
#   ming 的做法（ming/geo.py 611–621）：续衽左缘 HH1 过 H、平行于原左外缘 u_edge，与下摆交于 H1。
#   本版照此：③ 改为「过 J 平行于原生前片外缘的直线」，与左半下摆交于 F；
#   方向取**续衽那一侧**（x<0 的右片外襟 ⇒ 向下偏左，越往下越外），左片镜像自动「反之同理」。
#
# 所以续衽＝由四条边围成的区域（右片续衽在 x<0 一侧）：
#   ① 中缝   (0,0) → P2      ＝ x=0，与原生前片的左缘共边（缝上去）
#   ② 外缘   P2 → J          ＝ 直线（lap_edge）
#   ③ 左缘   J → F           ＝ 过 J 且 **∥ 原生前片外缘（U_LAP）** 的直线，F＝它与下摆的交点
#   ④ 下摆   F → (0,0)       ＝ **前片下摆的延长**（镜像过来的同一段三次曲线）
#   （③ 在 2026-12-08 版里是「过 J 的垂线」，已作废。）
# 下摆一段直接取前片下摆曲线的子段（de Casteljau 切），不是另画一条。
def front_hem_cubic():
    """前片（右半）下摆的三次曲线：返回 ((P0,C1,C2,P3), 方向) —— 从 x 大处走到 (0,0)。"""
    body, _l = merged_body_piece()
    cur = None
    for c in body["cmds"]:
        if c[0] in ("M", "L"):
            cur = tuple(c[1])
        elif c[0] == "C":
            p3 = tuple(c[3])
            if cur is not None and abs(p3[0]) < 1e-9 and abs(p3[1]) < 1e-9:
                return (tuple(cur), tuple(c[1]), tuple(c[2]), p3)
            cur = p3
        elif c[0] == "Z":
            break
    raise ValueError("连裁衣身里找不到前摆三次曲线（末段应终于 (0,0)）")


def left_hem_cubic():
    """左半片的下摆＝前片下摆的**延长**：关于 x=0 镜像并反向 ⇒ 从 (0,0) 走到 −x 侧。"""
    P0, C1, C2, P3 = front_hem_cubic()
    # 反向＋镜像：新起点＝原终点的镜像 (0,0)，新终点＝原起点的镜像 (−399,60)
    return ((0.0, 0.0), (-C2[0], C2[1]), (-C1[0], C1[1]), (-P0[0], P0[1]))


def _bz_pt(c, t):
    P0, C1, C2, P3 = c
    mt = 1.0 - t
    a, b, cc, d = mt ** 3, 3 * mt * mt * t, 3 * mt * t * t, t ** 3
    return (a * P0[0] + b * C1[0] + cc * C2[0] + d * P3[0],
            a * P0[1] + b * C1[1] + cc * C2[1] + d * P3[1])


def _bz_split(c, t):
    """de Casteljau 在 t 处切开：返回 (前段, 后段)，每段都是 (P0,C1,C2,P3)。"""
    P0, C1, C2, P3 = c
    a = (P0[0] + (C1[0] - P0[0]) * t, P0[1] + (C1[1] - P0[1]) * t)
    b = (C1[0] + (C2[0] - C1[0]) * t, C1[1] + (C2[1] - C1[1]) * t)
    e = (C2[0] + (P3[0] - C2[0]) * t, C2[1] + (P3[1] - C2[1]) * t)
    ab = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
    be = (b[0] + (e[0] - b[0]) * t, b[1] + (e[1] - b[1]) * t)
    m = (ab[0] + (be[0] - ab[0]) * t, ab[1] + (be[1] - ab[1]) * t)
    return (P0, a, ab, m), (m, be, e, P3)


def hem_point_at_x(x, cubic=None):
    """左半片下摆上 x 坐标＝给定值的点（x 单调，二分）。返回 (点, t)。"""
    c = cubic or left_hem_cubic()
    if not (c[3][0] - 1e-9 <= x <= 1e-9):
        raise ValueError("x=%.3f 超出下摆曲线的范围 [%.1f, 0]" % (x, c[3][0]))
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = 0.5 * (lo + hi)
        if _bz_pt(c, mid)[0] > x:
            lo = mid
        else:
            hi = mid
    t = 0.5 * (lo + hi)
    return _bz_pt(c, t), t


def hem_hit_dir(origin, d, cubic=None):
    """从 origin 沿方向 d 的射线与左半下摆（三次曲线）的交点。

    返回 (交点, 曲线参数 s, 射线参数 t)。下摆 x 单调，叉积只过一次零 ⇒ 扫 + 二分求根。
    """
    c = cubic or left_hem_cubic()
    n = math.hypot(d[0], d[1]) or 1.0
    dx, dy = d[0] / n, d[1] / n

    def f(s):
        b = _bz_pt(c, s)
        return (b[0] - origin[0]) * dy - (b[1] - origin[1]) * dx

    N = 2000
    s_prev, f_prev = 0.0, f(0.0)
    for i in range(1, N + 1):
        sp = i / float(N)
        fp = f(sp)
        if (f_prev <= 0.0 <= fp) or (fp <= 0.0 <= f_prev):
            lo, hi = s_prev, sp
            for _ in range(80):
                mid = 0.5 * (lo + hi)
                if (f(lo) <= 0.0) == (f(mid) <= 0.0):
                    lo = mid
                else:
                    hi = mid
            ss = 0.5 * (lo + hi)
            b = _bz_pt(c, ss)
            t = (b[0] - origin[0]) * dx + (b[1] - origin[1]) * dy
            if t > 0.0:
                return b, ss, t
        s_prev, f_prev = sp, fp
    raise ValueError("射线 d=%s 与下摆没有交点" % (d,))


def xuren_piece(j=None, name="续衽"):
    """续衽裁片（右片的外襟侧，落在 x<0）：中缝＋外缘(P2–J)＋左缘(∥原生前片外缘)＋下摆延长。

    J 在中缝上（J.x=0）时区域退化为零宽，返回 None（＝此版没有续衽）。
    """
    e = lap_edge(j)
    P2_, J_ = e["P2"], e["J"]
    if abs(J_[0]) < 1e-6:
        return None
    if not e["ok"]:
        if J_[1] <= 1e-6:        # JY=0：J 在摆线上/略低，视为无续衽
            return None
        raise ValueError("襟点 J %s 不在允许区域内（前襟·左片）" % (J_,))
    hem = left_hem_cubic()
    # 2026-12-09：③ 由「过 J 的垂线」改为「过 J ∥ 原生前片外缘（取续衽那一侧的镜像方向 XUREN_EDGE_DIR）」⇒ 与下摆交于 F
    F, t0, _t_ray = hem_hit_dir(J_, XUREN_EDGE_DIR, hem)
    if J_[1] <= F[1] + 1e-9:
        return None          # J 落在摆线上/下：视为无续衽（JY=0 合法）
    head, _tail = _bz_split(hem, t0)          # head：(0,0) → F 那一段
    # ④ 下摆：F → (0,0)，即 head 反向（控制点对调）
    cmds = [["M", [0.0, 0.0]],
            ["L", [P2_[0], P2_[1]]],           # ① 中缝
            ["L", [J_[0], J_[1]]],             # ② 外缘 P2→J
            ["L", [F[0], F[1]]],               # ③ 左缘 J→F（∥ 原生前片外缘）
            ["C", [head[2][0], head[2][1]], [head[1][0], head[1][1]],
                  [head[0][0], head[0][1]]],   # ④ 下摆 F→(0,0)（反向）
            ["Z"]]
    # 中缝接前片 10；P2–J 上缘边（缘边只包这一段）⇒ 接布 10；
    # 左缘、下摆不包缘边 ⇒ 自由边 20
    ek = ["seam", "seam", "free", "free"]
    pts = _sample_closed(cmds)
    area = _shoelace(pts)
    p = dict(name=name, qty=1, cmds=cmds, edge_kind=ek, grain=[0, 1],
             notches=[[0.0, 0.0]], dims=[], aux=[], marks=[], dashed=[],
             note="中缝接前片；外缘＝P2–J＋过 J 平行原生前片外缘的左缘；下摆＝前片下摆的延长")
    p["meta"] = dict(J=list(J_), F=list(F), P2=list(P2_), t_hem=t0,
                     len_mid=math.dist((0.0, 0.0), P2_), len_edge=e["length"],
                     len_drop=J_[1] - F[1], len_left=math.dist(J_, F), area=area, deg=e["deg"])
    p = _with_seam(p)
    left = json.loads(json.dumps(p))
    left["cmds"] = mirror_cmds(p["cmds"])
    left["cmds_cut"] = mirror_cmds(p["cmds_cut"])
    left["name"] = name + "（左·镜像）"
    left["meta"]["J"] = [-J_[0], J_[1]]
    left["meta"]["F"] = [-F[0], F[1]]
    left["notches"] = [[-0.0, 0.0]]
    return p, left


def placket_facing(width=None, sides=(PLACKET_OUT, PLACKET_IN),
                   end_allow=PLACKET_END_ALLOW, seam=None):
    """门襟缘边几何：一条**矩形**布条。

    局部坐标（片自身）：s 沿条长 0→L；t 沿条宽 0→W。
      · t = 0 的一边 ＝ **对折边 ＝ 门襟缝**（对折处正包住门襟的布边，不另加缝份）；
      · t = W 的一边 ＝ 自由边（折后离门襟缝 30mm，两面各一条）；
      · s = 0 / s = L 两端 ＝ 下摆端 / 领口端。
    长 L ＝ 门襟缝展开长（＋2×end_allow），宽 W ＝ (外+内)×width。

    **朝向（2026-12-08 回滚）**：条向门襟缝的**内侧**（右半片的 +x）展开 ——
    对折边贴在门襟缝上，两层布都伸进自己那半片 30；这是用户 2026-12-08
    「还是上一版好（方向向内）」确认的口径，向外那版已回滚。
    """

    w = KNOB_PLACKET_W if width is None else float(width)
    o, i = sides
    W = w * (o + i)
    pts = list(seam) if seam is not None else lap_seam_points()
    L_seam = lap_seam_length(pts=pts)
    L = L_seam + 2.0 * end_allow
    corner = [(0.0, 0.0), (L, 0.0), (L, W), (0.0, W)]
    return dict(
        kind="wrap", width=w, sides=[o, i], W=W, L=L, len_seam=L_seam,
        end_allow=end_allow, corner=corner,
        fold_edge=[corner[0], corner[1]],      # 对折边（＝门襟缝，fold 0）
        free_edge=[corner[3], corner[2]],      # 自由边
        ends=[[corner[0], corner[3]], [corner[1], corner[2]]],
        cmds=[["M", list(corner[0])], ["L", list(corner[1])],
              ["L", list(corner[2])], ["L", list(corner[3])], ["Z"]],
        seam=[list(p) for p in pts],
        side="in",                           # 条伸向门襟缝内侧（自己那半片）
        note="矩形布条：长 %.2f（＝门襟缝长）／宽 %.1f（%.0f 外 ＋ %.0f 内）；对折边即门襟缝"
             % (L, W, w * o, w * i))


def placket_facing_arc(width=None):
    """门襟缘边顶弧（左襟，J 在 −x 侧）：P2 所在领口弧与「距缝 width」平行线的交点 Q。

    返回 dict：P2/J/u/n/width/Q、garment（P2→Q 的圆弧点）、local（(s,t)：s 沿 P2→J，t 沿外法向）。
    平铺用 width＝单层宽；裁片用 width＝总宽（2×单层）裁顶边。
    """
    w = KNOB_PLACKET_W if width is None else float(width)
    P2 = tuple(points_resolved()["P2"])
    J = tuple(lap_end())
    ux, uy = J[0] - P2[0], J[1] - P2[1]
    L = math.hypot(ux, uy) or 1.0
    u = (ux / L, uy / L)
    n = (-u[1], u[0])
    _ref = J[0] if abs(J[0]) > 1e-9 else -1.0
    if n[0] * _ref < 0:                 # 外法向＝离中缝那侧（XUR=0 时按左襟取 −x）
        n = (-n[0], -n[1])
    arc = _arc_geometry()
    ox, oy = arc["center"]
    R = arc["R"]
    A = (P2[0] + n[0] * w, P2[1] + n[1] * w)
    fx, fy = A[0] - ox, A[1] - oy
    b = 2.0 * (fx * u[0] + fy * u[1])
    c = fx * fx + fy * fy - R * R
    d = b * b - 4.0 * c
    if d < 0.0:
        return None

    def ang(p):
        return math.degrees(math.atan2(p[1] - oy, p[0] - ox)) % 360.0

    aP1, aP2 = ang(tuple(arc["P1"])), ang(P2)
    while aP1 > aP2:                    # 左襟：弧角从 P1 到 P2 递减
        aP1 -= 360.0
    cands = []
    for t in ((-b + math.sqrt(d)) / 2.0, (-b - math.sqrt(d)) / 2.0):
        p = (A[0] + u[0] * t, A[1] + u[1] * t)
        s = (p[0] - P2[0]) * u[0] + (p[1] - P2[1]) * u[1]
        a = ang(p)
        while a > aP2 + 1e-9:
            a -= 360.0
        if aP1 - 1e-6 <= a <= aP2 + 1e-6:
            cands.append((abs(s), s, p, a))
    if not cands:
        return None
    cands.sort()
    _as, sQ, Q, aQ = cands[0]
    N = 16
    garment, local = [], []
    for i in range(N + 1):
        a = aP2 + (aQ - aP2) * i / float(N)
        p = (ox + R * math.cos(math.radians(a)), oy + R * math.sin(math.radians(a)))
        s = (p[0] - P2[0]) * u[0] + (p[1] - P2[1]) * u[1]
        t = (p[0] - P2[0]) * n[0] + (p[1] - P2[1]) * n[1]
        garment.append(p)
        local.append((s, t))
    return dict(P2=P2, J=J, u=u, n=n, width=w, Q=Q, sQ=sQ,
                garment=garment, local=local, arc_length=abs(aQ - aP2) * math.pi / 180.0 * R)

def _garment_ref():
    """「衣身侧」参考多边形＝前片（右半）∪ 续衽 —— 缘边要往这一侧包。"""
    from shapely.geometry import Polygon as _Pg
    body, _l = merged_body_piece()
    poly = _Pg(_sample_closed(body["cmds"])).buffer(0)
    try:
        xu = xuren_piece()
        if xu is not None:
            poly = poly.union(_Pg(_sample_closed(xu[0]["cmds"])).buffer(0))
    except Exception:
        pass
    return poly


def _normal_points_outside(p, n, d=6.0, ref=None):
    """p + d·n 是否落在「衣身侧」之外（用来给内侧法向定方向）。"""
    try:
        from shapely.geometry import Point as _Pt
        poly = ref if ref is not None else _garment_ref()
        q = (p[0] + n[0] * d, p[1] + n[1] * d)
        return not poly.covers(_Pt(q))
    except Exception:
        return False


def placket_band(seam=None, facing=None):
    """把缘边按「对折边贴住门襟缝」摊回衣身坐标系（出图／核对包裹范围用）。

    条向门襟缝**内侧**（右半片的 +x）展开，两半都在自己那半片里。
    返回 quads（每段一个矩形块，净宽 W）、fold_line（＝门襟缝）、
    free_line（自由边落位）、area（＝L×W）。
    """
    f = facing or placket_facing(seam=seam)
    pts = [tuple(q) for q in (seam if seam is not None else f["seam"])]
    W = f["W"]
    quads, free_pts = [], []
    _ref = _garment_ref()
    for a, b in zip(pts[:-1], pts[1:]):
        d = (b[0] - a[0], b[1] - a[1])
        n = math.hypot(*d)
        if n < 1e-9:
            continue
        u = (d[0] / n, d[1] / n)
        # 内侧法向：与方向垂直的两支里取「指向衣身」那支（与缝合方向正反无关）
        nrm = (u[1], -u[0])
        if _normal_points_outside(a, nrm, ref=_ref):
            nrm = (-nrm[0], -nrm[1])
        q = [tuple(a), tuple(b),
             (b[0] + W * nrm[0], b[1] + W * nrm[1]),
             (a[0] + W * nrm[0], a[1] + W * nrm[1])]
        quads.append(q)
        free_pts.append([q[2], q[3]])
    return dict(facing=f, quads=quads, fold_line=pts, free_line=free_pts,
                W=W, L=f["L"], area=f["L"] * W)


def _sample_closed(cmds, n=24):
    """cmds → 闭合折线点列（C 按 n 等分采样）；只用于面积／相交核对，不参与出图。"""
    out, cur = [], None
    for c in cmds:
        if c[0] in ("M", "L"):
            cur = tuple(c[1])
            out.append(cur)
        elif c[0] == "C":
            p0, p1, p2, p3 = cur, tuple(c[1]), tuple(c[2]), tuple(c[3])
            for i in range(1, n + 1):
                t = i / float(n)
                mt = 1.0 - t
                out.append((mt ** 3 * p0[0] + 3 * mt * mt * t * p1[0]
                            + 3 * mt * t * t * p2[0] + t ** 3 * p3[0],
                            mt ** 3 * p0[1] + 3 * mt * mt * t * p1[1]
                            + 3 * mt * t * t * p2[1] + t ** 3 * p3[1]))
            cur = p3
    return out


def placket_coverage(band=None):
    """缘边摊开后落在哪：返回 (落在「衣身侧」的比例, 落到衣身外的比例, 带面积)。

    「衣身侧」＝前片（右半）∪ 续衽 —— 缘边就是往这一侧包的。
    J=(0,0) 时没有续衽，衣身侧＝前片，比例仍是 0.9986（缺口＝条端头越过下摆弧的边角）。
    """
    from shapely.geometry import Polygon as _Pg
    from shapely.ops import unary_union as _union
    b = band or placket_band()
    ref = _garment_ref()
    bd = _union([_Pg(q).buffer(0) for q in b["quads"]])
    a = bd.area or 1.0
    inside = bd.intersection(ref).area / a
    return (inside, 1.0 - inside, a)


def placket_facing_piece(facing=None, width=None, name="门襟缘边"):
    """门襟缘边裁片（qty=2）：长＝P2–J，宽＝2×单层宽；**领口端随 P2 所在弧线**。

    边序：0 对折边(=门襟缝) / 1 下摆端 / 2 自由边 / 3 领口弧形端。
    布纹 ∥ 条长（片内 x 轴）。
    """
    f = facing or placket_facing(width=width)
    L, W = f["L"], f["W"]
    fa = placket_facing_arc(W)
    if fa is not None:
        loc = fa["local"]                       # (s,t)：P2(0,0) → Q(sQ,W)
        sQ = loc[-1][0]
        pts = [(0.0, 0.0), (L, 0.0), (L, W), (sQ, W)]
        pts += [(s, t) for s, t in reversed(loc[1:-1])]
        top_arc = float(fa["arc_length"])
        top_ext = -sQ
    else:
        pts = [(0.0, 0.0), (L, 0.0), (L, W), (0.0, W)]
        top_arc, top_ext = 0.0, 0.0
    cmds = [["M", [0.0, 0.0]]] + [["L", [s, t]] for s, t in pts[1:]] + [["Z"]]
    I = sum(_line_green(pts[i], pts[(i + 1) % len(pts)]) for i in range(len(pts)))
    area_green = abs(0.5 * I)
    area_shoelace = _shoelace(pts)
    p = dict(
        name=name, qty=2,
        cmds=cmds,
        grain=[1.0, 0.0],
        edge_kind=["fold"] + ["seam"] * (len(cmds) - 2),
        fold=[[[0.0, 0.0], [L, 0.0]]],
        notches=[[0.0, 0.0], [L, 0.0]],
        marks=[],
        dims=[("L", [0.0, 0.0], [L, 0.0], "门襟缝长 %.2f（对折边）" % L),
              ("L", [L, 0.0], [L, W], "条宽 %.1f ＝ %.0f 外 ＋ %.0f 内"
                                     % (W, f["width"] * f["sides"][0], f["width"] * f["sides"][1]))],
        aux=[], points=[], links=[], dashed=[],
        note="门襟缘边：长 %.2f（P2–J）／宽 %.1f；领口端随 P2 所在弧（补长/截去 %.2f）；"
             "对折边＝门襟缝，布纹 ∥ 条长" % (L, W, top_ext),
    )
    p["_verify"] = dict(area_green=area_green, area_shoelace=area_shoelace,
                        L=L, W=W, len_seam=f["len_seam"],
                        cmds_only_MLCZ=all(c[0] in ("M", "L", "C", "Z") for c in cmds),
                        fold_len=math.dist((0.0, 0.0), (L, 0.0)),
                        top_arc=top_arc, top_ext=top_ext, n_pts=len(pts),
                        top_is_arc=bool(fa is not None))
    return p


def placket_facing_selftest(facing=None, piece=None, verbose=True):
    """门襟缘边自检：矩形、长＝当前门襟缝、宽＝2×领条宽、对折边＝缝、镜像、qty。

    第 5 项是**算法不变量**：拿三条完全不同的门襟缝（竖／斜／折线）各做一条缘边，
    要求「全是矩形、同宽、长只跟缝长走」——这就是「无论门襟如何改变」的机器证明。
    """
    f = facing or placket_facing()
    p = piece or placket_facing_piece(f)
    v = p["_verify"]
    oks = []

    def ck(nm, cond, extra=""):
        good = bool(cond)
        oks.append(good)
        if verbose:
            print("  %s %s %s" % ("PASS" if good else "FAIL", nm, extra))
        return good

    ck("★ 长 ＝ 当前门襟缝长（end_allow=0 时严格相等）",
       abs(f["L"] - f["len_seam"] - 2.0 * f["end_allow"]) < 1e-9,
       "L=%.4f 缝=%.4f" % (f["L"], f["len_seam"]))
    ck("★ 宽 ＝ 2×门襟单层宽 ＝ %.0f" % PLACKET_W, abs(f["W"] - PLACKET_W) < 1e-9,
       "%.1f" % f["W"])
    ck("★ 对折边长度 ＝ 长（折线整条贴住门襟缝）",
       abs(v["fold_len"] - f["L"]) < 1e-9, "%.4f" % v["fold_len"])
    ck("★ 领口端＝P2 所在弧（点列 > 4）",
       v["top_is_arc"] and v["n_pts"] > 4,
       "n=%d 弧长=%.2f 补/截=%.2f" % (v["n_pts"], v["top_arc"], v["top_ext"]))
    ck("★ 顶弧长 > 0；面积＝格林＝鞋带",
       v["top_arc"] > 0 and abs(v["area_green"] - v["area_shoelace"]) < 1e-6
       and v["area_green"] > 0, "%.1f mm²" % v["area_green"])
    ck("★ cmds 只含 M/L/C/Z", v["cmds_only_MLCZ"])
    ck("★ qty=2（左右各一）", p["qty"] == 2)

    # —— 朝向：条必须摊在门襟缝**外侧**，压住对面那半片 ——
    try:
        ins, outs, ba = placket_coverage()
    except Exception as exc:                     # shapely 缺席时跳过，不假装通过
        ck("★ 朝向＝门襟缝内侧（往衣身侧包）", False, "shapely 不可用：%s" % exc)
    else:
        ck("★ 朝向＝门襟缝内侧：≈100% 落在衣身侧（前片∪续衽）",
           ins > 0.995,
           "衣身侧 %.4f ／外 %.4f（带 %.0f mm²；缺口＝条端头越过下摆弧的边角）"
           % (ins, outs, ba))

    # —— 算法不变量：门襟怎么改，条都是同宽的矩形 ——
    syn = {
        "竖直": [(0.0, 0.0), (0.0, 720.7512)],
        "斜 10°": [(0.0, 0.0), (127.0, 720.7512)],
        "折线": [(0.0, 0.0), (70.0, 360.0), (0.0, 720.7512)],
    }
    rows = []
    for k, s in syn.items():
        ff = placket_facing(seam=s)
        cc = [tuple(q) for q in ff["corner"]]
        ee = [math.dist(cc[i], cc[(i + 1) % 4]) for i in range(4)]
        dd = [sum((cc[(i + 1) % 4][j] - cc[i][j]) * (cc[(i + 2) % 4][j] - cc[(i + 1) % 4][j])
                  for j in (0, 1)) for i in range(4)]
        rows.append((k, abs(ee[0] - lap_seam_length(pts=s)) < 1e-9, ff["W"],
                     all(abs(t) < 1e-9 for t in dd)))
    ck("★ 不变量：门襟竖/斜/折 → 都是矩形、同宽、长＝缝长",
       all(ok and abs(w - PLACKET_W) < 1e-9 and rect for _k, ok, w, rect in rows),
       "/".join("%s:%.1f×%.1f" % (k, wh, lap_seam_length(pts=s))
                for (k, _o, wh, _r), s in zip(rows, syn.values())))
    return sum(oks), len(oks) - sum(oks)
