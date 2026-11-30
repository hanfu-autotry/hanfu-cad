# -*- coding: utf-8 -*-
"""深衣 V4 / V4B · 裁片组件 → 并入 pieces.json（供 export_dxf.py / 组件库）。

用法（由 hanfu-studio 的 pieces_post 机制调用，吃 HANFU_PARAMS + build_v4.py 产出的 pieces.json）：
    HANFU_PARAMS='{"NECK_MODE":"arc_po",...}' python build_v4.py   # 先出 pieces.json
    python build_pieces_v4.py 深衣_V4_新领口.pieces.json

切分（2026-11-30 补齐，此前只有领片）：
  ① 上衣（中段·对折）  4 幅 × 2×衣长，水平对折成前后；毛样经向上下各 +10
  ② 裳（4 幅·左右折）  4×500 × 裳高；毛样上缘 +10、下摆 +20、两端后中各 +10
  ③ 领片               直条 LEAD_LEN/COLLAR_L × COLLAR_W（collar.py 统一算法）
  ④ 续衽 ×2（仅 V4B）  三角形 O–H–F，左右镜像；下摆 20 / 其余 10（seam.py 分边）

坐标：cmds 用件内坐标（y 向上、原点在件左下），ox/oy 负责在预览画布摆位。
"""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import seam

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "深衣_V4_新领口.pieces.json")
OUT = SRC if os.path.isabs(SRC) else os.path.join(HERE, SRC)
P = json.load(open(OUT, encoding="utf-8"))
Q = P["params"]
R = P["resolved"]
MODE = Q.get("NECK_MODE", "ec")

NECK_W = float(Q["NECK_W"])
A = NECK_W / 2.0                       # 半领口宽 a = SLIT_HALF
Y_FOLD = float(R["Y_FOLD"])            # 肩线布面 y
H = float(R["CLOTH_H"])
W_COLLAR = float(Q.get("COLLAR_W", 30.0))
FAB_W = float(Q["FAB_W"])
N_SHANG = int(Q.get("N_SHANG", 4))
S_HALF = float(R["HALF_S"])            # 1000
SH_HALF = FAB_W * N_SHANG / 2.0        # 裳半宽
SEG = float(R["SEG_MID"])              # 上衣段高 = 2×衣长
SEG_S = float(R["SEG_OUT"])            # 裳高
Y_W = float(R["Y_WAIST"])

SEAM_SA, HEM_SA = 10.0, 20.0


def rect(w, h):
    return [["M", [0.0, 0.0]], ["L", [w, 0.0]], ["L", [w, h]],
            ["L", [0.0, h]], ["Z"]]


def finish(piece):
    xs = [c[1][0] for c in piece["cmds"] if c[0] in ("M", "L")]
    ys = [c[1][1] for c in piece["cmds"] if c[0] in ("M", "L")]
    piece["box"] = [min(xs), min(ys), max(xs), max(ys)]
    return piece


pieces = []

# ── ① 上衣（中段·对折）：毛样＝规整矩形，经向上下各 +10（折后同落腰线）────────
pieces.append(finish(dict(
    name="上衣（中段·对折）", qty=1, ox=100.0, oy=H,
    cmds=[["M", [-S_HALF, -SEAM_SA]], ["L", [S_HALF, -SEAM_SA]],
          ["L", [S_HALF, SEG + SEAM_SA]], ["L", [-S_HALF, SEG + SEAM_SA]], ["Z"]],
    grain=[0, 1],
    notches=[[0.0, 0.0], [-A, SEG / 2], [A, SEG / 2],
             [-S_HALF, SEG / 2], [0.0, SEG / 2], [S_HALF, SEG / 2]],
    seam_info=dict(ok=True, mode="strips", segments=4,
                   msgs=["毛样＝规整矩形，经向上下各 +10（折后同落腰线）；"
                         "净样＝4 幅条带：幅缝各 10、袖口各 20"]),
)))

# ── ② 裳（N 幅·左右折）：毛样上 +10、下摆 +20、两端后中各 +10 ────────────
pieces.append(finish(dict(
    name="裳（%d 幅·左右折）" % N_SHANG, qty=1, ox=2760.0, oy=H,
    cmds=[["M", [-SEAM_SA, -HEM_SA]], ["L", [SH_HALF * 2 + SEAM_SA, -HEM_SA]],
          ["L", [SH_HALF * 2 + SEAM_SA, SEG_S + SEAM_SA]],
          ["L", [-SEAM_SA, SEG_S + SEAM_SA]], ["Z"]],
    grain=[0, 1],
    notches=[[-SH_HALF / 2, SEG_S], [0.0, SEG_S], [SH_HALF / 2, SEG_S],
             [-SH_HALF / 2, 0.0], [0.0, 0.0], [SH_HALF / 2, 0.0]],
    folds=[[-SH_HALF / 2, 0, -SH_HALF / 2, SEG_S],
           [SH_HALF / 2, 0, SH_HALF / 2, SEG_S]],
    note="两侧（±半数幅）折；两端相接＝后中缝；裳前中缝＝衣身前中缝·只不缝合",
    seam_info=dict(ok=True, mode="strips", segments=N_SHANG,
                   msgs=["毛样：上缘 +10、下摆 +20、两端后中各 +10；"
                         "净样＝%d 幅条带：幅缝各 10" % N_SHANG]),
)))

# ── ③ 领片 / ④ 续衽 ─────────────────────────────────────────────────
if MODE == "arc_po":
    lead_len = float(R["LEAD_LEN"])
    w = float(R["COLLAR_W"])
    notch = [float(v) for v in R["LEAD_NOTCH"]]
    pieces.append(finish(dict(
        name="领片（V4B·古制平行领条）", qty=1,
        ox=120.0, oy=H + 120.0,
        cmds=rect(lead_len, w), grain=[1, 0],
        notches=[[0.0, 0.0], [lead_len, 0.0]] +
                [[v, w] for v in notch] + [[lead_len - v, w] for v in notch],
        note="长＝2×(|HF|+|FP′|)+后领宽2a＝%.1f；宽＝领宽%.0f；刀口 F/ P′ 各一组" % (lead_len, w),
    )))
    # 续衽片：三角形 O(0,0)–H(H_X,0)–F(F.x,ARM_Y)；下摆 20 / 其余 10
    hx = float(R["H_X"])
    arm_y = float(R["ARM_Y"])
    y_fold = float(R["Y_FOLD"])
    fpt = (arm_y / y_fold * A, arm_y)
    tri = [(0.0, 0.0), (hx, 0.0), fpt]
    dx0 = min(p[0] for p in tri)
    dy0 = min(p[1] for p in tri)
    tri = [(p[0] - dx0, p[1] - dy0) for p in tri]
    cmds = [["M", list(tri[0])]] + [["L", list(pt)] for pt in tri[1:]] + [["Z"]]
    _p = dict(name="续衽片（V4B·三角形 O-H-F）", qty=2,
              ox=120.0 + lead_len + 160.0, oy=H + 120.0,
              cmds=cmds, grain=[0, 1],
              notches=[list(pt) for pt in tri])
    # 边序：O→H 下摆（20）｜H→F 侧（10）｜F→O 斜襟缘＝接前片（10）
    _p["edge_kind"] = [("free", HEM_SA), ("seam", SEAM_SA), ("seam", SEAM_SA)]
    _net, _cut, _info = seam.allow_polygon(_p["cmds"], _p["edge_kind"])
    _ok, _msgs = seam.self_check(_net, _cut, _p["edge_kind"])
    _p["cmds_cut"] = seam.cmds_of(_cut)
    _p["seam_info"] = dict(ok=_ok, msgs=_msgs, segments=_info["segments"])
    _p["note"] = ("O–H（下摆）%.1f、H–F %.1f、F–O %.1f；左右镜像同形，裁 2 片"
                  % (abs(hx), math.dist((hx, 0.0), fpt), math.dist((0.0, 0.0), fpt)))
    pieces.append(finish(_p))
    if not _ok:
        raise SystemExit("续衽片缝份自检失败：%s" % "；".join(_msgs))
else:
    lead_len = float(R["COLLAR_L"])
    pieces.append(finish(dict(
        name="领片（V4·EC 矩领）", qty=1,
        ox=120.0, oy=H + 120.0,
        cmds=rect(lead_len, W_COLLAR), grain=[1, 0],
        notches=[[0.0, 0.0], [lead_len, 0.0],
                 [lead_len / 2.0 - A, W_COLLAR], [lead_len / 2.0 + A, W_COLLAR]],
        note="EC 交叉领条展开：长=%.1f（collar.py 统一算法），宽=领宽%.0f" % (lead_len, W_COLLAR),
    )))

# ── 净样条带转成**片内坐标**（原来存的是图内坐标，DXF 按片的 ox/oy 摆位会偏）──
for st in P.get("net_strips") or []:
    if st.get("seg") == "up":
        st["y0"] -= Y_W
        st["y1"] -= Y_W
    elif st.get("seg") == "sh":
        st["x0"] += SH_HALF
        st["x1"] += SH_HALF

P["pieces"] = pieces
P["title"] = "深衣 V4%s · 裁片图（%d 片）" % ("B" if MODE == "arc_po" else "", len(pieces))
json.dump(P, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print("已并入 %d 片 → %s" % (len(pieces), OUT))
for p in pieces:
    print("  %-28s box=%s  刀口 %d" % (p["name"], [round(v, 1) for v in p["box"]], len(p["notches"])))
