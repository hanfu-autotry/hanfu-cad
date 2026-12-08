# -*- coding: utf-8 -*-
"""试验竖领浅交襟 · 一键出图（studio 契约入口）

    python pattern/make.py --size 本案 --out out
    python pattern/make.py --size 本案 --out out --dump-params

产物（写进 `--out` 目录）：
    竖领浅交襟_<size>.svg          裁片图（1:1，mm；6 片）
    竖领浅交襟_<size>.pieces.json  几何侧车（studio 读它做排料 / DXF）

口径：底＝厂商基准半臂 L770（`_base_vendor_L770.pieces.json`，**只读**）；
领条＝**一条带状**——三段①前片左襟 / ②后片 / ③前片右襟沿共边 P₁A / P₁′A′ 相接，
两端 P₂B / P₂′B′ 分开、**首尾不接**；展开为沿共边翻折（刚性），不自交。
门襟缘边＝**通用构件**（`geo.placket_facing_piece`）：沿**当前**门襟缝包裹边缘的
**矩形布条**——长＝门襟缝展开长（门襟怎么改就怎么变），宽＝2×后领条宽（30 外＋30 内），
对折边即门襟缝、两层都伸到**缝外**去盖对面那半片（越中量由此而来）；左右各一（qty=2）。
本版型是**定稿几何（第 6 步）**，暂无旋钮；`--params` 只接受空对象。
"""
import argparse
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)
import geo
import sheet

NAME = "竖领浅交襟"
SIZES = {"本案": dict(L=geo.L)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sex", default="男")
    ap.add_argument("--size", default="本案")
    ap.add_argument("--out", default=os.path.join(ROOT, "out"))
    ap.add_argument("--params", default=None, help="旋钮覆盖（JSON）；本版型暂无旋钮")
    ap.add_argument("--dump-params", action="store_true",
                    help="只打印当前参数（JSON，供界面滑杆取基准），不出图")
    a = ap.parse_args()

    if a.size not in SIZES:
        raise SystemExit("未知号型 %s；本版型可用：%s" % (a.size, "、".join(SIZES)))
    ov = json.loads(a.params) if a.params else {}
    if ov:
        raise SystemExit("本版型暂无旋钮（定稿几何）；未知参数：%s" % "、".join(sorted(ov)))
    if a.dump_params:
        print(json.dumps(dict(kind="params", sex=a.sex, size=a.size, params={}),
                         ensure_ascii=False))
        return 0

    strip = geo.collar_strip()          # 领条＝ming 领缘条算法移植
    pieces = geo.sheet_pieces_step6()
    os.makedirs(a.out, exist_ok=True)
    stem = os.path.join(a.out, "%s_%s" % (NAME, a.size))

    sheet.GAP = 420.0   # 仅排料间距；不碰几何、不改 sheet.py
    info = sheet.write_sheet(
        dict(L=geo.L, ARC_R=geo.ARC_R, ARC_SWEEP_DEG=geo.ARC_SWEEP_DEG,
             COLLAR_H=geo.COLLAR_H, COLLAR_LEN=round(strip["length"], 3),
             COLLAR_CUTW=strip["cut_w"], AREA=round(strip["length"] * strip["cut_w"], 3)),
        pieces, stem + ".svg",
        "试验竖领浅交襟 · 裁片图 · %s" % a.size,
        "底＝厂商基准半臂 L770（只读）　｜　含缝份（接布 10／自由边 20）　mm　｜　领条＝矩形条（长＝领口周长、宽＝2×30 中线对折，照 ming 领缘条算法）",
        ["前片 ×2（右 / 左·镜像）：顶边末端换成领口弧（弧即裁片边），其余边与模板逐项相同",
         "领口：圆心角 60° 弧 P₁→P₂，R＝弦长 %.1f、弧长 %.1f；P₁ 由后领口半宽 %.0f 反推"
         % (geo.ARC_R, geo.ARC_LENGTH, geo.BACK_NECK_HALF),
         "后片半 ×2（右 / 左·镜像）：模板「后片半」原样 + 关于 x=0 镜像；肩颈点打对位刀口",
         "领条 ×1：矩形条 长 %.2f（＝2×弧 %.3f ＋ 后领口 %.0f）／裁宽 %.0f＝2×%.0f；"
         "中线对折（橙虚线），刀口：两端·两肩点·后中"
         % (strip["length"], strip["neck"]["arc"], strip["neck"]["back"],
            strip["cut_w"], strip["width"]),
         "门襟缘边 ×2：矩形布条 长＝P2–J %.2f（只包这一段）、宽 60＝30 外＋30 内；"
         "对折边＝P2–J（橙虚线 fold 0）；布纹∥条长" % geo.placket_facing()["L"],
         "续衽 ×2：中缝接前片（seam 10）／P2–J 上缘边（seam 10）／左缘（∥原生前片外缘）与下摆自由（20）；"
         "襟点 J 由旋钮 XUR=%.0f、JY=%.0f 调控（0/0 时无续衽）"
         % (getattr(geo, "KNOB_XUR", 0.0), getattr(geo, "KNOB_JY", 0.0)),
         "实线毛样／蓝虚线净样；领条长与领口周长严格相等（%.4f）" % strip["length"]])

    print(json.dumps(dict(size=a.size, sex=a.sex, svg=info["svg"], pieces_json=info["side"],
                          canvas=info["size"], pieces=info["pieces"]),
                     ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
