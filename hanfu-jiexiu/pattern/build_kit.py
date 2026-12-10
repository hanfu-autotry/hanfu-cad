# -*- coding: utf-8 -*-
"""jiexiu · kit 格式子程序（照 banbi 的 build_kit.py 同一挂法：V4B/V4C 式）

本体 build.py 不动；本脚本吃它的 PIECES，换 sheet.write_sheet 出图。
口径与 banbi 一致：
  · 肩线一定平；袖下边缘翻折齐平；**袖上缘抹平与肩线齐平**（TILT_DEG 0.8→0）
  · 前后连裁方案 A95：**领口宽 NECK 旋钮 = 门襟边缘移动距离×2**（NECK/2）
接袖片（×4）照旧出，怎么处理等下一步指示。

    python pattern/build_kit.py --sex 男 --size M --out out_kit
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import sizing          # noqa: E402
import sheet           # noqa: E402



def _merged_body(pieces, L):
    """前后连裁：取衣身片（前片）沿上边缘（y=L）镜像得到上半部分，合成一条闭合轮廓。
    片＝右半；整块 ×2（左右镜像）。上边缘必须是水平直线（TILT_DEG=0 已保证）。"""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    import sheet as _sh

    front = next(p for p in pieces if p["name"] == "前片")
    back = next(p for p in pieces if p["name"].startswith("后片"))
    def flip(cs):
        # 后片半与衣身片不在同一侧：既沿肩线镜像（y），又要左右镜像（x），否则后片左右颠倒
        return [["Z"] if c[0] == "Z" else [c[0]] + [[-q[0], 2.0 * L - q[1]] for q in c[1:]] for c in cs]
    def poly(cs):
        return Polygon([tuple(q) for q in _sh.sample(cs, 48)]).buffer(0)
    u = unary_union([poly(front["cmds"]), poly(flip(back["cmds"]))])
    if u.geom_type == "MultiPolygon":
        u = max(u.geoms, key=lambda g: g.area)
    pts = [list(q) for q in u.exterior.coords]
    # 右边缘沿对折线平移（保持平行）：
    #   前片右边缘（折线处 x=50 → 0，下摆处 x=135 → 85）＝把这段直线整体左移 50
    #   后片右边缘（x=0 的竖直边，y 800…1600）＝整体右移 50
    for q in pts:
        if abs(q[1] - L) < 0.01 and abs(q[0] - 50.0) < 0.01:
            q[0] -= 50.0
        elif q[1] < 0.01 and abs(q[0] - 135.0) < 0.01:
            q[0] -= 50.0
        elif abs(q[0]) < 0.01 and q[1] >= L - 0.01:
            q[0] += 50.0
    cmds = [["M", pts[0]]] + [["L", q] for q in pts[1:]] + [["Z"]]
    # 边工艺：贴下摆的段 free，其余 seam（袖口/门襟后续再细分）
    import math
    ys = [q[1] for q in pts]
    ymin, ymax = min(ys), max(ys)
    ek = []
    for i in range(1, len(pts)):
        a, b = pts[i - 1], pts[i]
        m = 0.5 * (a[1] + b[1])
        ek.append("free" if (m < ymin + 6.0 or m > ymax - 6.0) else "seam")
    return dict(name="衣身（前后连裁·右半）", qty=2, cmds=cmds, edge_kind=ek,
                grain=[0, 1], notches=[],
                dims=[("L", [0.0, 0.0], [0.0, 2.0 * L], "前后总长 %.0f" % (2.0 * L))],
                note="前后连裁：沿上边缘镜像；×2 左右镜像"), u.area

def main():
    ap = argparse.ArgumentParser(description="jiexiu · kit 格式子程序")
    ap.add_argument("--sex", default="男", choices=["女", "男"])
    ap.add_argument("--size", default="M")
    ap.add_argument("--height", type=float, default=None)
    ap.add_argument("--bust", type=float, default=None)
    ap.add_argument("--ease", default="合体", choices=list(sizing.EASE))
    ap.add_argument("--profile", default=None, choices=list(sizing.PROFILES))
    ap.add_argument("--params", default=None)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(HERE), "out_kit"))
    a = ap.parse_args()

    profile = a.profile or "vendor"
    p = sizing.params(sex=a.sex, size=a.size, height=a.height, bust=a.bust,
                      ease=a.ease, profile=profile)
    if a.params:
        ov = json.loads(a.params)
        bad = sorted(set(ov) - set(p))
        if bad:
            raise SystemExit("未知参数 %s" % "、".join(bad))
        p.update({k: float(v) for k, v in ov.items()})

    p["TILT_DEG"] = 0.0                 # 袖上缘抹平（用户标准③）
    p["NECK_SHIFT"] = float(p["NECK"]) / 2.0   # 领口宽旋钮 → 门襟边缘移动距离×2

    os.makedirs(a.out, exist_ok=True)
    tmp = os.path.join(a.out, "_本体")
    os.makedirs(tmp, exist_ok=True)
    os.environ["HANFU_PARAMS"] = json.dumps(p, ensure_ascii=False)
    os.environ["HANFU_OUT"] = os.path.join(tmp, "本体.svg")
    import build
    pieces = build.PIECES
    body, body_area = _merged_body(pieces, float(p["L"]))
    # 用连裁衣身替换「前片 + 后片半」（接袖×4 及其它小件原样）
    pieces = [body] + [q for q in pieces
                       if not q["name"].startswith(("前片", "后片"))]
    print("连裁衣身面积 %.0f（前 %.0f + 后 %.0f = %.0f）"
          % (body_area,
             sum(1 for _ in ()) or __import__("shapely").geometry.Polygon(
                 [tuple(q) for q in sheet.sample(next(x for x in build.PIECES if x["name"] == "前片")["cmds"], 48)]).area,
             __import__("shapely").geometry.Polygon(
                 [tuple(q) for q in sheet.sample(next(x for x in build.PIECES if x["name"].startswith("后片"))["cmds"], 48)]).area,
             0))

    tag = a.size or "%dx%d" % (a.height, a.bust)
    stem = os.path.join(a.out, "对穿交_接袖_裁片图_%s_%s" % (profile, tag.replace("/", "-")))
    info = sheet.write_sheet(
        p, pieces, stem + ".svg",
        "对穿交 · 接袖版（右衽）裁片图",
        "依据：厂商实物表（男女同款同一套板型）　｜　单位 mm　｜"
        "含缝份（接布 10／自由边 20／折边 0）　｜　kit 格式",
        ["本体几何 ＋ hanfu-kit 出图（build_kit.py，与 banbi 同一挂法）",
         "衣长 %.0f　｜　通袖 %.0f　｜　接袖长 %.0f　｜　腕口 %.0f"
         % (p["L"], 2 * (p["X_SHLD"] + p["SLEEVE_LEN"] + p["JS"]), p["JS"], p["CUFF"]),
         "口径：肩线平／袖下缘翻折齐平／袖上缘抹平 0°；领口宽旋钮 = 门襟边缘移动×2"])
    print(json.dumps(dict(svg=info["svg"], pieces_json=info["side"], canvas=info["size"],
                          pieces=info["pieces"]), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
