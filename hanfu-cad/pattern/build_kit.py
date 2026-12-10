# -*- coding: utf-8 -*-
"""banbi · kit 格式子程序（试验）—— 出图改走 hanfu-kit，几何仍由本体 build.py 算。

**结构参考 hanfu-shenyi 的 V4B / V4C**：不在本体里改，而是在同一项目里再挂一个
"变体脚本"（build_v4b.py / build_v4c.py 之于 build_v4.py）。本文件之于 build.py 同理：

    build.py    本体：几何 + 自带出图器（不动）
    build_kit.py 子：吃本体的 PIECES，换 kit 出图（sheet.write_sheet ＋ pieces.json）

第一步只做"格式换轨"：几何、片名、缝份、尺寸标注全部沿用本体，产物与本体逐片对账。
前后连裁等口径改动，等这一步对上了再做。

    python pattern/build_kit.py --sex 男 --size M --out out_kit
"""
import argparse
import json
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import sizing          # noqa: E402
import sheet           # noqa: E402   （垫片 → hanfu-kit/pattern_kit.py）


def _merged_body(pieces, L):
    """前后连裁（照 jiexiu 的 build_kit 同一口径）：衣身片沿肩线镜像，同时左右镜像，
    与后片半合并成一条闭合轮廓；片＝右半，整块 ×2。"""
    from shapely.geometry import Polygon
    from shapely.ops import unary_union
    import sheet as _sh

    front = next(p for p in pieces if p["name"] == "前片")
    back = next(p for p in pieces if p["name"].startswith("后片"))

    def flip(cs):
        # 后片半与衣身片不在同一侧：既沿肩线镜像（y），又左右镜像（x），否则后片左右颠倒
        return [["Z"] if c[0] == "Z" else [c[0]] + [[-q[0], 2.0 * L - q[1]] for q in c[1:]] for c in cs]

    def poly(cs):
        return Polygon([tuple(q) for q in _sh.sample(cs, 48)]).buffer(0)

    u = unary_union([poly(front["cmds"]), poly(flip(back["cmds"]))])
    if u.geom_type == "MultiPolygon":
        u = max(u.geoms, key=lambda g: g.area)
    pts = [list(q) for q in u.exterior.coords]

    # 右边缘沿对折线平移（保持平行）：前片右边缘 → 后片右边缘的位置，后片右边缘 → 前片右边缘的位置
    # 与 jiexiu 同步：平移量固定 50（前片右边缘整体左移 50、后片右边缘整体右移 50）
    # 折线处 banbi 的「前片顶边右端」与「后片底边右端」是同一个点（x=0），
    # 必须先把它拆成两个点（前 −50 / 后 +50），否则台阶只有一侧、后片边缘接不上。
    D = 50.0
    idx = [i for i, q in enumerate(pts) if abs(q[1] - L) < 0.01 and abs(q[0]) < 0.01]
    if idx:
        i0 = idx[0]
        pts[i0] = [D, L]                     # 折线处：后片右边缘端点 → +50
        pts.insert(i0 + 1, [-D, L])          # 折线处：前片右边缘端点 → −50（台阶 100）
    for q in pts:
        if q[1] < L - 0.5 and q[0] > 50.0:
            q[0] -= D                        # 前片右边缘整段（折线端已处理，这里管下摆端）
        elif abs(q[0]) < 0.01 and q[1] > L + 0.01:
            q[0] += D                        # 后片右边缘：整段平行右移

    cmds = [["M", pts[0]]] + [["L", q] for q in pts[1:]] + [["Z"]]
    ek = []
    ys = [q[1] for q in pts]
    ymin, ymax = min(ys), max(ys)
    for i in range(1, len(pts)):
        m = 0.5 * (pts[i - 1][1] + pts[i][1])
        ek.append("free" if (m < ymin + 6.0 or m > ymax - 6.0) else "seam")
    return dict(name="衣身（前后连裁·右半）", qty=2, cmds=cmds, edge_kind=ek,
                grain=[0, 1], notches=[],
                dims=[("L", [0.0, 0.0], [0.0, 2.0 * L], "前后总长 %.0f" % (2.0 * L))],
                note="前后连裁：沿肩线镜像 ＋ 左右镜像；右边缘按对折线平移；×2 左右镜像"), u.area


def main():
    ap = argparse.ArgumentParser(description="banbi · kit 格式子程序")
    ap.add_argument("--sex", default="男", choices=["女", "男"])
    ap.add_argument("--size", default="M")
    ap.add_argument("--height", type=float, default=None)
    ap.add_argument("--bust", type=float, default=None)
    ap.add_argument("--ease", default="合体", choices=list(sizing.EASE))
    ap.add_argument("--profile", default=None, choices=list(sizing.PROFILES))
    ap.add_argument("--params", default=None)
    ap.add_argument("--out", default=os.path.join(os.path.dirname(HERE), "out_kit"))
    ap.add_argument("--no-dxf", action="store_true")
    a = ap.parse_args()

    profile = a.profile or ("artifact" if a.sex == "女" else "vendor")
    p = sizing.params(sex=a.sex, size=a.size, height=a.height, bust=a.bust,
                      ease=a.ease, profile=profile)
    if a.params:
        ov = json.loads(a.params)
        bad = sorted(set(ov) - set(p))
        if bad:
            raise SystemExit("未知参数 %s" % "、".join(bad))
        p.update({k: float(v) for k, v in ov.items()})

    # —— 领口方案：**"A + 门襟外移 95" 已定**（2026-12-07 用户裁定，B/C 作废）——
    #   基准＝A（后片颈点保持 95，前后顶边在 0…X_SHLD 整条重合，折线一路通到袖口）；
    #   再把**门襟线整体向最近袖口方向平移 95**（线平移，不是点）：
    #       旧 (0,L) → (LAP_DX,0)          ＝ 781.8 长、9.9°
    #       新 (-95,L) → (LAP_DX-95,0)     平行、同长同角
    #   效果：前片**减少**一条 95 宽的条带（≈ 95 × 781.8 = 72 291 mm²），
    #         后片与后中缝（x=0）**完全不动**（前片怎么滑都碰不到后片）。
    #   合并片面积 661 128 → 588 837（实测 Δ −72 291）。
    #   折线处留 95 台阶：前片顶边到 x=+95（镜像后），后中仍在 x=0 —— 这一段按片内线处理。
    NECK_SCHEME = "A95"
    # **旋钮挂钩**（2026-12-07 定）：studio 的「领口宽 NECK」旋钮 = 门襟边缘移动距离的两倍。
    #   NECK=190 → 移动 95（＝后片颈点 NECK/2，两者同一个数，天然同步）。
    #   改旋钮：后片颈点跟着变 NECK/2，门襟边缘也移动同样的距离 —— 一个数管两处，不再分叉。
    NECK_SHIFT = float(p["NECK"]) / 2.0

    # —— 口径（2026-12-07 用户标准，history 遗留项）——
    #   ① 肩线一定平：肩线本来就 y=L，不动；
    #   ② 袖子下边缘翻折后齐平：由袖口竖边（x=X_CUFF）保证，镜像后同点；
    #   ③ 袖子上边缘**抹平与肩线齐平**：TILT_DEG 0.8°→0，袖上缘变成 y=L 的水平线。
    #   袖口高 CUFF 不变（Y_CUFF_BOT = Y_CUFF_TOP − CUFF，跟着上缘一起上移）。
    p["TILT_DEG"] = 0.0

    # —— 让本体按这套参数跑一遍，只为拿到它的片表（几何一行不改）——
    tmp = os.path.join(a.out, "_本体")
    os.makedirs(tmp, exist_ok=True)
    sink = os.path.join(tmp, "本体.svg")
    os.environ["HANFU_PARAMS"] = json.dumps(p, ensure_ascii=False)
    os.environ["HANFU_OUT"] = sink
    import build                                    # noqa: E402  本体（导入即执行）
    pieces = build.PIECES

    # —— 前后连裁：用连裁衣身替换「前片 ＋ 后片半」（其余小件原样）——
    body, body_area = _merged_body(pieces, float(p["L"]))
    pieces = [body] + [q for q in pieces if not (q["name"] == "前片" or q["name"].startswith("后片"))]

    os.makedirs(a.out, exist_ok=True)
    tag = a.size or "%dx%d" % (a.height, a.bust)
    stem = os.path.join(a.out, "对穿交_右衽_裁片图_%s_%s" % (profile, tag.replace("/", "-")))
    info = sheet.write_sheet(
        p, pieces, stem + ".svg",
        "对穿交 · 明制 鸟衔花枝纹缎夹袄（右衽）裁片图",
        "依据：无锡七房桥钱樟夫妇墓出土实物 · 中国丝绸博物馆修复报告　｜　单位 mm　｜"
        "含缝份（接布 10／自由边 20／折边 0）　｜　单层　｜　半臂短袖　｜　kit 格式",
        ["本体几何 ＋ hanfu-kit 出图（build_kit.py，参考 V4B/V4C 的挂法）：片表、缝份、刀口、"
         "布纹、尺寸标注全部沿用 build.py，只换排版与图签",
         "衣长 %.0f　｜　平铺摆宽 %.0f（放量 %.2f）　｜　单边摆宽 %.0f　｜　交叠 %.0f　｜　袖口 %.0f"
         % (p["L"], p["W_HEM"], p["EASE"], p["W_HEM"] / 2 * p["EASE"] + p["OV"] / 2, p["OV"], p["CUFF"]),
         "注：本体的缝线层（STITCH，后中缝那条）kit 暂不画；折线/对折线走 fold 字段"])

    print(json.dumps(dict(svg=info["svg"], pieces_json=info["side"], canvas=info["size"],
                          pieces=info["pieces"]), ensure_ascii=False, indent=1))

    if not a.no_dxf:
        dxf = stem + ".dxf"
        py = os.environ.get("HANFU_PY") or sys.executable
        import subprocess
        r = subprocess.run([py, os.path.join(HERE, "export_dxf.py"), info["side"], dxf],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        print(("DXF → %s" % dxf) if r.returncode == 0 else ("DXF 失败：" + (r.stderr or r.stdout)[-300:]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
