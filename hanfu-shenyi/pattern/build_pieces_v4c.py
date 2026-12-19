# -*- coding: utf-8 -*-
"""深衣 V4C · 裁片组件 → 并入 pieces.json（供 export_dxf.py / 组件库）。

用法（由 hanfu-studio 的 pieces_post 机制调用，吃 HANFU_PARAMS + build_v4c.py 产出的 pieces.json）：
    HANFU_PARAMS='{"L_BODY":825,"JS":313}' python build_v4c.py     # 先出 pieces.json
    python build_pieces_v4c.py 深衣_V4C.pieces.json

切分（V4C ＝ V1B 基座的四块布双长 ＋ V4B 的 arc_po 上领 ＋ 接襕另裁）：
  ① 内侧布 ×2   幅宽 500 × 净经向 2×衣身长；左右幅缝 10、上下下摆 20（对折后两端都是摆）
  ② 外侧布 ×2   幅宽 500 × 净经向 2×接袖长；内侧幅缝 10、外侧袖口 20、上下袖底缝 10
  ③ 领条 ×1    直条：长＝2×|HP|+开领宽 2a，宽＝领宽；刀口标 P/P′（与 V4B 同法）
  ④ 接襕   ×1    条带：长＝外襟段＋后片段＋内襟段，高＝接襕高；上缘接摆 10、下摆 20、两端 10
  ⑤ 续衽 ×2    三角形 O–H–P：O→H 下摆 20、H→P 与 P→O 各 10（裁 2 片，左右镜像）

坐标：cmds 用件内坐标（y 向上、原点在件左下），ox/oy 负责在预览画布摆位；
oy 一律取画布高，使 CAD 的 y 就等于件内 y（与 build_pieces_v4.py 同一约定）。
所有派生量只从 pieces.json 的 resolved 读，**不在这里另立数值**。
"""
import json, math, os, sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import seam
import bodywide

SRC = sys.argv[1] if len(sys.argv) > 1 else os.path.join(HERE, "深衣_V4C.pieces.json")
OUT = SRC if os.path.isabs(SRC) else os.path.join(HERE, SRC)
P = json.load(open(OUT, encoding="utf-8"))
R = P["resolved"]
Q = P["params"]

FAB_W = float(R["FAB_W"])
L_BODY = float(R["L_BODY"])
JS = float(R["JS"])
CLOTH_H = float(R["CLOTH_H"])        # 内侧布净经向 = 2×衣身长
OUT_H = float(R["OUT_H"])            # 外侧布净经向 = 2×接袖长
LEAD_LEN = float(R["LEAD_LEN"])
COLLAR_W = float(R["COLLAR_W"])
SLIT_HALF = float(R["SLIT_HALF"])
SHANG_L = float(R["SHANG_L"])
SHANG_H = float(R["SHANG_H"])
BODY_W = float(R["BODY_W"]) if "BODY_W" in R else 500.0
BODY_R = float(R["BODY_R"]) if "BODY_R" in R else bodywide.eff_r(FAB_W, BODY_W)
SA = R.get("SA") or {}
SEAM_SA = float(SA.get("seam", 10.0))
HEM_SA = float(SA.get("hem", 20.0))
CUFF_SA = float(SA.get("cuff", 20.0))


def rect(w, h, x0=0.0, y0=0.0):
    return [["M", [x0, y0]], ["L", [x0 + w, y0]],
            ["L", [x0 + w, y0 + h]], ["L", [x0, y0 + h]], ["Z"]]


def finish(piece):
    xs = [c[1][0] for c in piece["cmds"] if c[0] in ("M", "L")]
    ys = [c[1][1] for c in piece["cmds"] if c[0] in ("M", "L")]
    piece["box"] = [min(xs), min(ys), max(xs), max(ys)]
    return piece


def with_seam(piece, net_cmds, edge_kind):
    """按分边缝份算毛样＋自检，写回 cmds_cut / cmds_net / seam_info。"""
    net, cut, info = seam.allow_polygon(net_cmds, edge_kind)
    ok, msgs = seam.self_check(net, cut, edge_kind)
    piece["cmds"] = seam.cmds_of(net)
    piece["cmds_net"] = [seam.cmds_of(net)]
    piece["cmds_cut"] = seam.cmds_of(cut)
    piece["edge_kind"] = edge_kind
    piece["seam_info"] = dict(ok=ok, msgs=msgs, segments=info["segments"])
    if not ok:
        raise SystemExit("%s 缝份自检失败：%s" % (piece["name"], "；".join(msgs)))
    return piece


pieces = []
# ── 摆放：一行排开、底边对齐；oy 取画布高 ⇒ CAD 的 y ＝ 件内 y ──────────
TOP = 100.0
H_CANVAS = TOP * 2 + CLOTH_H + 2 * HEM_SA     # 画布高由最高的内侧布决定

x = 100.0
# ① 内侧布 ×2：袖底以上幅宽 500；袖底以下单侧 BODY_W，内凹圆角（毛样 BODY_R / 净样 BODY_R+10）
_y_arm = L_BODY - JS
_y_out_hi = L_BODY + JS
_r_net = BODY_R + SEAM_SA if BODY_R > 0 else 0.0
_net = bodywide.inner_cmds(SEAM_SA, FAB_W - SEAM_SA, BODY_W - SEAM_SA, _r_net,
                           _y_arm + HEM_SA, _y_out_hi + HEM_SA,
                           HEM_SA, HEM_SA + CLOTH_H)
_cut = bodywide.inner_cmds(0.0, FAB_W, BODY_W, BODY_R,
                           _y_arm + HEM_SA - SEAM_SA, _y_out_hi + HEM_SA + SEAM_SA, 0.0, CLOTH_H + 2 * HEM_SA)
if BODY_R > 0:
    _seam_info = dict(ok=True, mode="bodywide", msgs=[
        "净样：左右幅缝各 10、上下下摆 20；袖底以下单侧 %d（毛样）/ %d（净样）"
        % (round(BODY_W), round(BODY_W - SEAM_SA)),
        "凹角圆角：毛样 R%.0f、净样同心 R%.0f；袖底及以上仍 %d"
        % (BODY_R, _r_net, round(FAB_W))])
else:
    _seam_info = dict(ok=True, mode="rect", msgs=["净样：左右幅缝各 10、上下下摆各 20"])
_p = finish(dict(
    name="内侧布", qty=2, ox=x, oy=H_CANVAS, grain=[0, 1],
    cmds=_net, cmds_net=[_net], cmds_cut=_cut, seam_info=_seam_info, edge_kind=None,
))
_y_fold = _p["box"][1] + L_BODY                     # 肩线（折线）在毛样坐标里的 y
_p["notches"] = [[_p["box"][0], _y_fold], [_p["box"][2], _y_fold],
                 [SLIT_HALF, _y_fold]]
if BODY_R > 0:
    _p["note"] = ("袖底以上幅宽 %d／以下单侧 %d（毛样；净 %d）· 净经向 %d（对折后＝衣身长 %d）；"
                  "左右幅缝各 10、上下下摆各 20；凹角圆角毛样 R%.0f／净样同心 R%.0f"
                  % (round(FAB_W), round(BODY_W), round(BODY_W - SEAM_SA), round(CLOTH_H),
                     round(L_BODY), BODY_R, _r_net))
else:
    _p["note"] = "幅宽 500 × 净经向 %d（对折后＝衣身长 %d）；左右幅缝各 10、上下下摆各 20" % (
        round(CLOTH_H), round(L_BODY))
pieces.append(_p)
x += FAB_W + 130.0

# ② 外侧布 ×2
_p = finish(with_seam(dict(
    name="外侧布", qty=2, ox=x, oy=H_CANVAS,
    grain=[0, 1],
), rect(FAB_W - SEAM_SA - CUFF_SA, OUT_H, SEAM_SA, SEAM_SA),
    [("seam", SEAM_SA), ("cuff", CUFF_SA), ("seam", SEAM_SA), ("seam", SEAM_SA)]))
_y_cuff = _p["box"][1] + JS                         # 袖底＝袖口高的分界
_p["notches"] = [[_p["box"][0], _y_cuff], [_p["box"][2], _y_cuff]]
_p["note"] = "幅宽 500 × 净经向 %d（对折后＝接袖长 %d）；内侧幅缝 10、外侧袖口 20、上下袖底缝 10" % (
    round(OUT_H), round(JS))
pieces.append(_p)
x += FAB_W + 130.0

# ③ 领条 ×1：直条另裁（与 V4B 同法：CUT ＝ NET，不再加缝份）
_d1 = math.dist(R["H_PT"], R["P_PT"])          # H→P 的长度（刀口位置）
_pieces_lead = dict(
    name="领条（V4C·古制平行领条）", qty=1, ox=x, oy=H_CANVAS,
    cmds=rect(LEAD_LEN, COLLAR_W), cmds_net=[rect(LEAD_LEN, COLLAR_W)],
    grain=[1, 0],
    notches=[[_d1, 0.0], [_d1, COLLAR_W], [LEAD_LEN - _d1, 0.0], [LEAD_LEN - _d1, COLLAR_W]],
    note="长＝2×|HP|+开领宽 %d＝%.1f；宽＝领宽 %.0f；刀口 P/P′ 各一组" % (
        round(2 * float(R["SLIT_HALF"])), LEAD_LEN, COLLAR_W),
)
pieces.append(finish(_pieces_lead))
x += LEAD_LEN + 130.0

# ④ 接襕 ×1
_p = finish(with_seam(dict(
    name="接襕（3 段·沿下摆）", qty=1, ox=x, oy=H_CANVAS,
    grain=[0, 1],
), rect(SHANG_L, SHANG_H),
    [("hem", HEM_SA), ("seam", SEAM_SA), ("seam", SEAM_SA), ("seam", SEAM_SA)]))
_b = _p["box"]
_p["notches"] = [[_b[0] + float(R["SEG_F"]), _b[3]], [_b[0] + float(R["SEG_F"]) + float(R["SEG_B"]), _b[3]],
                 [_b[0] + float(R["SEG_F"]), _b[1]], [_b[0] + float(R["SEG_F"]) + float(R["SEG_B"]), _b[1]]]
_p["note"] = "长 %.1f ＝ 外襟 %.1f ＋ 后片 %.1f ＋ 内襟 %.1f；高 %d（量在幅宽上）" % (
    SHANG_L, float(R["SEG_F"]), float(R["SEG_B"]), float(R["SEG_F"]), round(SHANG_H))
pieces.append(_p)
x += SHANG_L + 130.0

# ⑤ 续衽 ×2：三角形 O(0,0)–H(H_X,0)–P(a,L_BODY)
hpt = (float(R["H_PT"][0]), float(R["H_PT"][1]))
ppt = (float(R["P_PT"][0]), float(R["P_PT"][1]))
tri = [(0.0, 0.0), hpt, ppt]
dx0 = min(p[0] for p in tri)
dy0 = min(p[1] for p in tri)
tri = [(p[0] - dx0, p[1] - dy0) for p in tri]
_tri_cmds = [["M", list(tri[0])]] + [["L", list(q)] for q in tri[1:]] + [["Z"]]
_p = dict(name="续衽片（V4C·三角形 O-H-P）", qty=2, ox=x, oy=H_CANVAS,
          grain=[0, 1], notches=[list(q) for q in tri],
          note="O–H（下摆）%.1f、H–P %.1f、P–O %.1f；左右镜像同形，裁 2 片" % (
              abs(hpt[0]), math.dist(hpt, ppt), math.dist((0.0, 0.0), ppt)))
pieces.append(finish(with_seam(_p, _tri_cmds,
                               [("free", HEM_SA), ("seam", SEAM_SA), ("seam", SEAM_SA)])))
x += max(q[0] for q in tri) + 130.0

P["pieces"] = pieces
P["canvas"] = [x + 100.0, H_CANVAS]
P["title"] = "深衣 V4C · 裁片图（%d 片）" % len(pieces)
json.dump(P, open(OUT, "w", encoding="utf-8"), ensure_ascii=False, indent=1)

print("已并入 %d 片 → %s" % (len(pieces), OUT))
for p in pieces:
    print("  %-30s ×%d box=%s 刀口 %d" % (
        p["name"], p["qty"], [round(v, 1) for v in p["box"]], len(p["notches"])))
