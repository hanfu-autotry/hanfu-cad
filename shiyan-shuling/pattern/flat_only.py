# -*- coding: utf-8 -*-
"""试验竖领浅交襟 · 成衣平铺（带领，studio「平铺线稿」视图入口）

    HANFU_FLAT_OUT=<path.svg> python pattern/flat_only.py

画的是**成品平铺**：后片整片外轮廓 ＋ 两条前襟边 ＋ 新领口弧 ＋ 竖起的领子（上缘 B→A→A′→B′
与四条 30mm 宽度边），白底纯墨、不加步骤标题/说明/红蓝辅助线。
几何全部取自 step4 的 CP / RIGHT / LEFT 与 geo（与第 4、第 6 步同一套），本文件只负责画。
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
sys.path.insert(0, HERE)

import geo        # noqa: E402
import sheet      # noqa: E402
import step4      # noqa: E402

INK = "#1a1a1a"
GRAY = "#6f6f6f"


def _tx(W, H, OX, OY):
    def TX(q):
        return (OX + q[0], OY - q[1])
    return TX


def _poly(pts, width, tx, color=INK, dash=None):
    d = "M " + " L ".join("%.1f %.1f" % tx(p) for p in pts)
    da = ' stroke-dasharray="%s"' % dash if dash else ""
    return ('<path d="%s" fill="none" stroke="%s" stroke-width="%.1f" '
            'stroke-linejoin="round" stroke-linecap="round"%s/>' % (d, color, width, da))


def build(out_svg):
    W, H = 2200.0, 1500.0
    OX, OY = W / 2.0, 1120.0
    TX = _tx(W, H, OX, OY)

    half = sheet.sample(geo.back_piece()["cmds"], 32)
    whole = half + list(reversed([(-x, y) for x, y in half]))
    L = max(y for _, y in whole)
    HW = max(x for x, _ in whole)

    # 襟点 J：由旋钮 JY（高度）与 XUR（越中量）决定；左右各一个（J / J′）
    _J = geo.lap_end()
    JX, JY = abs(float(_J[0])), float(_J[1])
    Jp = (JX, JY)          # J′（右）
    Jm = (-JX, JY)         # J（左）
    V = geo.V
    R2, L2 = step4.RIGHT["P2"], step4.LEFT["P2"]
    CP = step4.CP

    # 旧边 V→P₁ / V→P₂ 在成品上不存在：外轮廓在这两段断开（不画）
    solid_d, _dash = sheet.split_polyline(
        whole, [[V, step4.LEFT["P1"]], [step4.RIGHT["P1"], V]], TX)

    s = ['<?xml version="1.0" encoding="UTF-8"?>',
         '<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" '
         'viewBox="0 0 %d %d">' % (W, H, W, H),
         '<rect width="100%" height="100%" fill="#ffffff"/>',
         '<text x="56" y="62" font-family="sans-serif" font-size="38" '
         'font-weight="600" fill="%s">试验竖领浅交襟 · 成衣平铺（带领）</text>' % INK,
         '<text x="56" y="102" font-family="sans-serif" font-size="22" fill="%s">'
         '净版 · mm · 1:1　｜　后片整片 ＋ 前襟边 ＋ 新领口弧 ＋ 竖起领带</text>' % GRAY]

    # 1 后片整片外轮廓（旧门襟边处断开）
    s.append('<path d="%s" fill="none" stroke="%s" stroke-width="2.6" '
             'stroke-linejoin="round"/>' % (solid_d, INK))
    # 2 后中缝
    s.append(_poly([(0, 0), (0, L)], 1.6, TX, INK, "26 14"))  # 黑虚线内部线
    # 3 两条前襟边（成品边：P₂→J / P₂→J′，随 JY/XUR 旋钮移动）
    s.append(_poly([R2, Jp], 3.0, TX))
    s.append(_poly([L2, Jm], 3.0, TX))
    # 3b 过 J 的外边缘：J→F（∥ 原生前片外缘，交下摆），左右各一条
    try:
        _xur = geo.xuren_piece()
    except Exception:
        _xur = None
    if _xur:
        _F = tuple(_xur[0]["meta"]["F"])
        _Fp = tuple(_xur[1]["meta"]["F"])
        s.append(_poly([Jm, _F], 3.0, TX))
        s.append(_poly([Jp, _Fp], 3.0, TX))
    # 3c 门襟缘边：每个 P₂–J **只在外侧** 30mm（单层宽旋钮）；领口端随 P2 所在弧补/截
    _w = geo.KNOB_PLACKET_W
    _fa = geo.placket_facing_arc(_w)
    for _mirror in (False, True):
        _p2 = (0.0, float(geo.V[1] - 49.25))
        _j = Jp if _mirror else Jm
        _dx, _dy = _j[0] - _p2[0], _j[1] - _p2[1]
        _ln = math.hypot(_dx, _dy) or 1.0
        _nx, _ny = -_dy / _ln, _dx / _ln
        _ref = (1.0 if _mirror else -1.0) if abs(_j[0]) < 1e-9 else _j[0]
        if _nx * _ref < 0:
            _nx, _ny = -_nx, -_ny
        _b2 = (_j[0] + _nx * _w, _j[1] + _ny * _w)
        if _fa is not None:
            _Q = (-_fa["Q"][0], _fa["Q"][1]) if _mirror else tuple(_fa["Q"])
            _arc = [((-p[0], p[1]) if _mirror else p) for p in _fa["garment"]]
            s.append(_poly([_Q, _b2], 2.6, TX))       # 自由边：Q→J+w
            s.append(_poly(_arc, 2.6, TX))            # 领口端：沿 P2 弧
        else:
            _a2 = (_p2[0] + _nx * _w, _p2[1] + _ny * _w)
            s.append(_poly([_a2, _b2], 2.6, TX))
            s.append(_poly([_p2, _a2], 2.6, TX))
        s.append(_poly([_j, _b2], 2.6, TX))           # 下摆端封口
    # 5 领子：两个闭合环（2026-12-12 用户定）
    #    ① A–D–F–G–A：A–D → D–F → F–G → G–A（右前领口弧收口）
    #    ② C–B–A–E–C：C–B → B–A（左前领口弧）→ A–E → E–C
    #    不再画 C–D、C–F、E–F
    A = tuple(step4.RIGHT["P2"])
    B = tuple(step4.RIGHT["P1"])      # (-95, 770) 左肩颈
    C = tuple(CP["A"])                # (-89.8, 799.5)
    D = tuple(CP["B"])                # (-5.2, 750.3)
    E = tuple(CP["Bp"])               # (5.2, 750.3)
    F = tuple(CP["Ap"])               # (89.8, 799.5)
    G = tuple(step4.LEFT["P1"])       # (95, 770) 右肩颈
    s.append(_poly([A, D, F, G], 3.0, TX))              # ① 三条直边
    s.append(_poly(step4.LEFT["samples"], 3.0, TX))     # ① G→A 右前领口弧
    s.append(_poly([C, B], 3.0, TX))                    # ② C–B
    s.append(_poly(step4.RIGHT["samples"], 3.0, TX))    # ② B→A 左前领口弧
    s.append(_poly([A, E, C], 3.0, TX))                 # ② A–E、E–C
    s.append(_poly([C, F], 3.0, TX))                    # ③ C–F（后领上缘，2026-12-12 用户补）

    # 5b 襟点 J / J′（小圆点＋标签，随旋钮移动）
    _jdy = -30 if JY < 30 else 26
    for _p, _lab, _dx, _dy in ((Jp, "J′", 12, _jdy), (Jm, "J", -34, _jdy)):
        _x, _y = TX(_p)
        s.append('<circle cx="%.1f" cy="%.1f" r="5" fill="#ffffff" stroke="%s" '
                 'stroke-width="2"/>' % (_x, _y, INK))
        s.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="22" '
                 'fill="%s">%s</text>' % (_x + _dx, _y + _dy, INK, _lab))

    # 6 100mm 标尺
    bx, by = 56.0, H - 56.0
    s.append('<g id="SCALE" stroke="%s" stroke-width="2.2" fill="none">' % INK)
    for k in range(11):
        hh = 28 if k % 5 == 0 else 15
        s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (bx + k * 100, by, bx + k * 100, by - hh))
    s.append('  <path d="M %.1f %.1f L %.1f %.1f"/>' % (bx, by, bx + 1000, by))
    s.append('</g>')
    s.append('<text x="%.1f" y="%.1f" font-family="sans-serif" font-size="20" fill="%s">'
             '100mm 校验标尺</text>' % (bx, by + 30, INK))
    s.append('</svg>')

    os.makedirs(os.path.dirname(out_svg) or ".", exist_ok=True)
    with open(out_svg, "w", encoding="utf-8") as fh:
        fh.write("\n".join(s))
    return out_svg


def main():
    out = os.environ.get("HANFU_FLAT_OUT") or os.path.join(ROOT, "out", "平铺线稿.svg")
    fn = build(out)
    print(json.dumps({"svg": fn, "canvas": [2200, 1500], "flat": True,
                      "collar": True}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    sys.exit(main())
