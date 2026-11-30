# -*- coding: utf-8 -*-
"""裁片几何（pieces.json）→ DXF（mm，CAD 可直接打开）"""
import json, os, math, sys

try:
    import ezdxf
    from ezdxf.enums import TextEntityAlignment
except ImportError:
    print("需要 ezdxf：pip install ezdxf")
    sys.exit(2)

CUT, NET, GRAIN, NOTCH, TEXT, DIM = ("CUT_毛样", "NET_净样", "GRAIN_布纹",
                                     "NOTCH_刀口", "TEXT_文字", "DIM_标注")


def sample(cmds, n=40):
    """M/L/C/Q/Z → 折线点列（服饰坐标，y 向上）"""
    pts, cur = [], None
    for c in cmds:
        k = c[0]
        if k == "M":
            cur = c[1]; pts.append(cur)
        elif k == "L":
            cur = c[1]; pts.append(cur)
        elif k == "C":
            p0 = cur; p1, p2, p3 = c[1], c[2], c[3]
            for i in range(1, n + 1):
                t = i / n; mt = 1 - t
                pts.append((mt**3*p0[0] + 3*mt*mt*t*p1[0] + 3*mt*t*t*p2[0] + t**3*p3[0],
                            mt**3*p0[1] + 3*mt*mt*t*p1[1] + 3*mt*t*t*p2[1] + t**3*p3[1]))
            cur = p3
        elif k == "Q":
            p0 = cur; c1, p3 = c[1], c[2]
            for i in range(1, n + 1):
                t = i / n
                pts.append(((1-t)**2*p0[0] + 2*(1-t)*t*c1[0] + t*t*p3[0],
                            (1-t)**2*p0[1] + 2*(1-t)*t*c1[1] + t*t*p3[1]))
            cur = p3
        elif k == "Z":
            pass
    return pts


def svg_to_cad(p, X, Y):
    """SVG 平移坐标 → CAD 坐标（y 翻回向上，原点左下）"""
    ox, oy = p["ox"], p["oy"]
    return X - ox, oy - Y


def build(src_json, out_dxf):
    d = json.load(open(src_json, encoding="utf-8"))
    W, H = d["canvas"]
    doc = ezdxf.new("R2010", setup=True)
    doc.units = ezdxf.units.MM
    doc.header["$INSUNITS"] = 4          # 毫米
    doc.header["$MEASUREMENT"] = 1       # 公制
    for name, col in ((CUT, 7), (NET, 5), (GRAIN, 8), (NOTCH, 1), (TEXT, 3), (DIM, 4)):
        doc.layers.add(name, color=col, linetype="DASHED" if name == NET else "CONTINUOUS")
    # 中文必须走 TrueType，默认 txt.shx 无汉字字形 → 打开是 "??"
    doc.styles.add("CN", font="simsun.ttc")
    msp = doc.modelspace()

    # 净样（成衣边）条带：上衣段/裳段各自的幅条，按所属片的 ox/oy 摆位
    strips = d.get("net_strips") or []
    y_w = (d.get("resolved") or {}).get("Y_WAIST", 0.0)
    for p in d["pieces"]:
        seg = "up" if "上衣" in p["name"] else ("sh" if "裳" in p["name"] else None)
        if not seg:
            continue
        for st in (x for x in strips if x.get("seg") == seg):
            quad = [(st["x0"] + p["ox"], H + st["y1"] - p["oy"]),
                    (st["x1"] + p["ox"], H + st["y1"] - p["oy"]),
                    (st["x1"] + p["ox"], H + st["y0"] - p["oy"]),
                    (st["x0"] + p["ox"], H + st["y0"] - p["oy"])]
            msp.add_lwpolyline(quad, close=True, dxfattribs={"layer": NET})

    for p in d["pieces"]:
        seg = "up" if "上衣" in p["name"] else ("sh" if "裳" in p["name"] else None)
        pts = sample(p.get("cmds_cut") or p["cmds"])
        # SVG 坐标 → CAD：先平移，再把 y 翻到 "H - y"
        cad = [(x + p["ox"], H + y - p["oy"]) for (x, y) in pts]
        msp.add_lwpolyline(cad, close=True, dxfattribs={"layer": CUT})
        if p.get("cmds_net"):          # 单幅片自带净样环（V1B）
            for ring in p["cmds_net"]:
                msp.add_lwpolyline([(x + p["ox"], H + y - p["oy"]) for (x, y) in sample(ring)],
                                   close=True, dxfattribs={"layer": NET})
        elif not any(x.get("seg") == seg for x in strips):
            msp.add_lwpolyline([(x + p["ox"], H + y - p["oy"]) for (x, y) in sample(p["cmds"])],
                               close=True, dxfattribs={"layer": NET})

        # 布纹线
        bx0, by0, bx1, by1 = p["box"]
        if p.get("grain_at"):
            gx_, gy_ = p["grain_at"]
            gX, gY = gx_ + p["ox"], H + gy_ - p["oy"]
        else:
            gX, gY = (bx0 + bx1) / 2 + p["ox"], H + (by0 + by1) / 2 - p["oy"]
        gdx, gdy = p["grain"]
        nn = math.hypot(gdx, gdy) or 1
        gdx, gdy = gdx / nn, gdy / nn
        L = 320.0
        a = (gX - gdx * L / 2, gY - gdy * L / 2)
        b = (gX + gdx * L / 2, gY + gdy * L / 2)
        msp.add_line(a, b, dxfattribs={"layer": GRAIN})
        nx, ny = -gdy, gdx
        for sgn in (+1, -1):
            msp.add_line(b, (b[0] - gdx * 30 + sgn * nx * 12, b[1] - gdy * 30 + sgn * ny * 12),
                         dxfattribs={"layer": GRAIN})

        # 刀口
        for nx, ny in p["notches"]:
            X, Y = nx + p["ox"], H - (-ny + p["oy"])
            msp.add_line((X - 10, Y - 10), (X + 10, Y + 10), dxfattribs={"layer": NOTCH})
            msp.add_line((X - 10, Y + 10), (X + 10, Y - 10), dxfattribs={"layer": NOTCH})

        # 片名
        msp.add_text("%s ×%d" % (p["name"], p["qty"]),
                     height=35,
                     dxfattribs={"layer": TEXT, "style": "CN"}).set_placement(
            (bx0 + p["ox"], H + by1 - p["oy"] + 20), align=TextEntityAlignment.LEFT)

    # 100mm 校验标尺
    x0, y0 = 40, -60
    msp.add_line((x0, y0), (x0 + 1000, y0), dxfattribs={"layer": DIM})
    for k in range(11):
        hh = 26 if k % 5 == 0 else 14
        msp.add_line((x0 + k * 100, y0), (x0 + k * 100, y0 + hh), dxfattribs={"layer": DIM})
    msp.add_text("100mm 校验标尺 · 单位 mm · CUT 毛样（含缝份）／NET 净样（成衣边）· %s" % d.get("title", ""),
                 height=35, dxfattribs={"layer": TEXT, "style": "CN"}).set_placement((x0, y0 - 70))

    doc.saveas(out_dxf)
    return len(d["pieces"]), (W, H)


def _guess_src():
    """没给参数时：优先 HANFU_OUT 目录里的 *.pieces.json（studio 的产物目录），
    否则退回落在本目录的默认件。"""
    import glob
    ho = os.environ.get("HANFU_OUT")
    if ho:
        d = ho if os.path.isdir(ho) else os.path.dirname(ho)
        hits = sorted(glob.glob(os.path.join(d, "*.pieces.json")))
        if hits:
            return hits[0]
    return "对穿交_右衽_裁片图.pieces.json"


if __name__ == "__main__":
    src = sys.argv[1] if len(sys.argv) > 1 else _guess_src()
    if len(sys.argv) > 2:
        out = sys.argv[2]
    else:
        dst = os.environ.get("HANFU_OUT") or ""
        out = (dst if dst.lower().endswith(".dxf") else
               os.path.join(dst if dst and os.path.isdir(dst) else os.path.dirname(src) or ".",
                            os.path.basename(src).replace(".pieces.json", ".dxf")))
    n, size = build(src, out)
    # 预览 PNG：拿同目录的平铺 SVG 渲染（extras 前置会先生成 sheet.svg）
    png = out.replace(".dxf", "_preview.png")
    svg = out.replace(".dxf", ".svg")
    try:
        if os.path.exists(svg):
            sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
            from preview import render
            render(svg, png, scale=0.35)
    except Exception as e:
        print("预览 PNG 失败（DXF 已出）：%s" % e)
    print(json.dumps({"dxf": out, "png": png if os.path.exists(png) else "",
                      "pieces": n, "canvas_mm": [round(size[0]), round(size[1])]},
                     ensure_ascii=False))
