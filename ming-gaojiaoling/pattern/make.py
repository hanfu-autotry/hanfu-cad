# -*- coding: utf-8 -*-
"""
明制高交领 · 一键出图

  python make.py --size 本案 --out ../out
  python make.py --sex 女 --size 本案 --out out/本案

产物（写进 --out 目录）：
  明制高交领_<size>.svg          裁片图（1:1，mm）
  明制高交领_<size>.pieces.json  几何侧车（studio 读它做排料/DXF）
  明制高交领_<size>.dxf          裁片 DXF
"""
import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import geo
import sheet
import flat
import geo as _g

TP = _g.TPL["params"]

SIZES = {"本案": geo.CASE}

# 可被 --params 覆盖的键＝CASE 里的数值项（TIE_L 这类元组不在此列）
NUM_KEYS = {k: v for k, v in geo.CASE.items() if isinstance(v, (int, float))}


def dxf_python():
    """找一个装了 ezdxf 的解释器：环境变量 → 自己 → 随包 runtime → envs/default"""
    cands = [os.environ.get("HANFU_PY"), sys.executable,
             os.path.join(os.path.dirname(HERE), "..", "hanfu-studio", "dist", "runtime", "python.exe"),
             os.path.join(os.path.expanduser("~"), ".workbuddy", "binaries", "python",
                          "envs", "default", "Scripts", "python.exe")]
    for c in cands:
        if not c or not os.path.exists(c):
            continue
        try:
            r = subprocess.run([c, "-c", "import ezdxf"], capture_output=True, timeout=60)
            if r.returncode == 0:
                return c
        except Exception:
            continue
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--sex", default="女")
    ap.add_argument("--size", default="本案")
    ap.add_argument("--out", default=os.path.join(os.path.dirname(HERE), "out"))
    ap.add_argument("--no-dxf", action="store_true")
    ap.add_argument("--params", default=None,
                    help='旋钮覆盖（JSON），如 \'{"L":860,"JS":300}\'；在 CASE 上覆写')
    ap.add_argument("--dump-params", action="store_true",
                    help="只打印当前 CASE（JSON，供界面滑杆取基准），不出图")
    a = ap.parse_args()

    case = dict(SIZES.get(a.size, geo.CASE))
    case["name"] = a.size
    ov = json.loads(a.params) if a.params else {}
    bad = sorted(set(ov) - set(NUM_KEYS))
    if bad:
        raise SystemExit("未知参数 %s；这个版型可用：%s"
                         % ("、".join(bad), "、".join(sorted(NUM_KEYS))))
    case.update({k: float(v) for k, v in ov.items()})
    d = geo.derive(case)
    if a.dump_params:
        print(json.dumps(dict(kind="params", sex=a.sex, size=a.size,
                              params={k: case[k] for k in NUM_KEYS}), ensure_ascii=False))
        return 0
    os.makedirs(a.out, exist_ok=True)
    stem = os.path.join(a.out, "明制高交领_%s" % a.size)

    sheet_data = geo.pieces(d)
    cw = next(p for p in sheet_data if p["name"].startswith("续衽"))["meta"]["collar_w"]
    info = sheet.write_sheet(
        d, sheet_data, stem + ".svg",
        "明制高交领 · 裁片图 · %s" % a.size,
        "底片＝jiexiu 模板后片　｜　含缝份（接布 10／自由边 20）　mm　｜　%s装"
        % a.sex,
        ["衣身（前后连裁·右半）×1 ＋ 左半（镜像）×1：前片 ＋ 后片（上下颠倒）沿共边（肩线＋袖上缘）合二为一；"
         "折线在片内，无肩缝、无袖上缝；后中两片拼合（后中缝不另画）",
         "前领口：领口宽 %.0f ／ 深 %.0f；上缘＝领口线 L 弧（P1→P 145.7）" % (_g.FRONT_NECK_W, _g.FRONT_NECK_D),
         "续衽（中缝左边）×1：右缘＝中缝（与前片共边）；上缘＝L′（领条外缘弧 A′→X 331.6 ＋ 水平段 X→P1′ 108.3）；"
         "左缘＝HH1（A′→H1 516.4，上段接领条 10、下段门襟止口 20）",
         "领缘条（高交领·全衣一条）×1：成品宽 %.1f、裁宽 %.1f（×2 沿中线对折，点划线）；"
         "长＝2×(P0→P 的 L 弧)＋后领段" % (cw, 2 * cw),
         "画法：黑实线＝毛样（含缝份）｜蓝虚线＝净样｜橙虚线＝对折线（肩线＝前后片共边，不是缝）；"
         "缝份：接布 10、自由边（下摆/袖口）20、折边 0",
         "本版共 5 片（衣身右半 ／ 衣身左半·镜像 ／ 续衽 ／ 内襟续衽 ／ 领缘条）"])

    flatfig, collar_svg, collar_len = flat.write(d, os.path.join(a.out, "平铺线稿.svg"))

    dxf = None
    py = None if a.no_dxf else dxf_python()
    if py:
        dxf = stem + ".dxf"
        r = subprocess.run([py, os.path.join(HERE, "export_dxf.py"), info["side"], dxf],
                           capture_output=True, text=True, encoding="utf-8", errors="replace")
        if r.returncode != 0:
            print("  ! DXF 失败：%s" % (r.stderr or r.stdout)[-300:])
            dxf = None

    print(json.dumps(dict(size=a.size, sex=a.sex, svg=info["svg"], pieces_json=info["side"],
                          dxf=dxf, canvas=info["size"],
                          pieces=info["pieces"]), ensure_ascii=False, indent=1))
    return 0


if __name__ == "__main__":
    sys.exit(main())
