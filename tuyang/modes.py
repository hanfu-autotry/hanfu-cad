# -*- coding: utf-8 -*-
"""tuyang 版型→布 清单与布面映射（布面 local mm → 分层图页面坐标）。

用户口径（2026-12-21）：
  * 布清单＝各版 pieces.json 的 component（qty=2 拆成单独的块，如 ·左/·右、·1/·2）；
  * 每块布一个/多个 occurrence（层 key, affine），照 V1 做法：affine 把布面 (u,v) 映到分层图
    页面坐标，渲染时层多边形只做裁剪/遮挡；不再推导折叠/分段等几何关系。
  * 衣身/内侧布/外侧布这类对折片：前半打前片层、后半关于肩线镜像打 back 层。
  * 领条：三段（collar_inner / collar_back / collar_outer）沿领口路线；其它裁片按层 bbox 落位。

affine = (a,b,c,d,e,f)：px = a*u + b*v + e ; py = c*u + d*v + f。
"""
from __future__ import annotations

import math


def _aff(a, b, e, c, d, f):
    return (a, b, c, d, e, f)


def _rect(w, h):
    return [[(0.0, 0.0), (w, 0.0), (w, h), (0.0, h)]]


def _bbox_aff(w, h, bbox):
    """布面 [0,w]×[0,h] 铺到页面 bbox=(x0,y0,x1,y1)。"""
    x0, y0, x1, y1 = bbox
    return _aff((x1 - x0) / float(w), 0.0, x0, 0.0, (y1 - y0) / float(h), y0)


def _vert_aff(w, h, x0, x1, y0, y1):
    """布面 (u 沿长度, v 横向) 竖着铺到页面 bbox：u→py（自下而上），v→px（取 v∈[0,30] 外露面）。"""
    return _aff(0.0, (x1 - x0) / 30.0, x0, -(y1 - y0) / float(w), 0.0, y1)


def _cloth(cid, name, w, h, occs, outline=None, warp="v"):
    """warp: 经向轴（'v' = grain [0,1] 沿布高；'u' = grain [1,0] 沿布宽/条长）。"""
    return dict(id=cid, name=name, w=float(w), h=float(h), warp=warp,
                outline=outline if outline is not None else _rect(w, h),
                occurrences=[dict(layer=l, affine=a) for l, a in occs])


def _collar_cloth(cid, name, a_x, hem_y, shoulder_y, cx, x_half, shift_x, s_back, bottom_back_y):
    """领条（毛样 total×60，外露面宽 30）：O=(cx,hem_y) → P=(cx+x_half,shoulder_y)，三段。
    v∈[0,60]（0..30 外露面：v=30 贴襟缘/折边，v=0 内缘）。"""
    n = math.hypot(float(x_half), float(shoulder_y - hem_y))
    total = 2.0 * n + 2.0 * a_x
    s = float(shift_x) / 30.0
    dxn, dyn = x_half / n, (shoulder_y - hem_y) / n   # (P−O)/n（dy 负=向上）
    aff_in = (-dxn, -s, dyn, 0.0, cx + shift_x, hem_y)
    u0 = n + 2.0 * a_x
    aff_out = (-dxn, s, -dyn, 0.0,
               cx + x_half + dxn * u0 - shift_x,
               shoulder_y + dyn * u0)
    u_mid = n + a_x
    aff_back = (s_back, 0.0, 0.0, -1.0, cx - s_back * u_mid, bottom_back_y)
    return _cloth(cid, name, total, 60.0, [
        ("collar_inner", aff_in),
        ("collar_back", aff_back),
        ("collar_outer", aff_out),
    ], warp="u")


# ── V1 · 原始直领交襟衣（内侧布×2＋领条）────────────────────────────
def _mode_v1():
    hem, cx = 2822.0, 1200.0
    n = math.hypot(80.0, 624.0)
    shift = 30.0 * n / 624.0
    cloths = [
        _cloth("inner_L", "内侧布·左", 500.0, 1288.0, [
            ("inner", _aff(1, 0, 700.0, 0, -1, 2842.0)),
            ("back", _aff(1, 0, 700.0, 0, 1, 1554.0)),
        ]),
        _cloth("inner_R", "内侧布·右", 500.0, 1288.0, [
            ("outer", _aff(1, 0, 1200.0, 0, -1, 2842.0)),
            ("back", _aff(1, 0, 1200.0, 0, 1, 1554.0)),
        ]),
        _collar_cloth("collar", "领条", 80.0, hem, 2198.0, cx, 80.0, shift,
                      (107.2 + 99.5) / 2.0 / 160.0, 2198.0),
    ]
    return dict(name="深衣 V1", slug="v1", svg="深衣_V1_分层图.svg", cloths=cloths)


# ── V1B · 四块布双长（内侧布×2＋外侧布×2＋领条）────────────────────
def _mode_v1b():
    hem, cx = 3865.0, 1700.0
    n = math.hypot(80.0, 825.0)
    shift = 30.0 * n / 825.0
    cloths = [
        _cloth("inner_L", "内侧布·左", 500.0, 1690.0, [
            ("inner", _aff(1, 0, 1200.0, 0, -1, 3885.0)),
            ("back", _aff(1, 0, 1200.0, 0, 1, 2195.0)),
        ]),
        _cloth("inner_R", "内侧布·右", 500.0, 1690.0, [
            ("outer", _aff(1, 0, 1700.0, 0, -1, 3885.0)),
            ("back", _aff(1, 0, 1700.0, 0, 1, 2195.0)),
        ]),
        _cloth("outer_L", "外侧布·左", 500.0, 646.0, [
            ("inner", _aff(1, 0, 700.0, 0, -1, 3363.0)),
            ("back", _aff(1, 0, 700.0, 0, 1, 2717.0)),
        ]),
        _cloth("outer_R", "外侧布·右", 500.0, 646.0, [
            ("outer", _aff(1, 0, 2200.0, 0, -1, 3363.0)),
            ("back", _aff(1, 0, 2200.0, 0, 1, 2717.0)),
        ]),
        _collar_cloth("collar", "领条", 80.0, hem, 3040.0, cx, 80.0, shift,
                      (105.54 + 99.72) / 2.0 / 160.0, 3040.0),
    ]
    return dict(name="深衣 V1B", slug="v1b", svg="深衣_V1B_分层图.svg", cloths=cloths)


# ── V1C · V1B 拷贝派生：单幅长上限＋接襕＋领条延长 ────────────────────
def _mode_v1c():
    # 平铺：肩线 y=2500，下摆 y=2980（衣身 480），袖底 y=2813（袖 313）；接襕带 y 2980..3325
    cloths = [
        _cloth("inner_L", "内侧布·左", 500.0, 1000.0, [
            ("inner", _aff(1, 0, 1200.0, 0, -1, 3000.0)),
            ("back", _aff(1, 0, 1200.0, 0, 1, 2000.0)),
        ]),
        _cloth("inner_R", "内侧布·右", 500.0, 1000.0, [
            ("outer", _aff(1, 0, 1700.0, 0, -1, 3000.0)),
            ("back", _aff(1, 0, 1700.0, 0, 1, 2000.0)),
        ]),
        _cloth("outer_L", "外侧布·左", 500.0, 646.0, [
            ("inner", _aff(1, 0, 700.0, 0, -1, 2823.0)),
            ("back", _aff(1, 0, 700.0, 0, 1, 2177.0)),
        ]),
        _cloth("outer_R", "外侧布·右", 500.0, 646.0, [
            ("outer", _aff(1, 0, 2200.0, 0, -1, 2823.0)),
            ("back", _aff(1, 0, 2200.0, 0, 1, 2177.0)),
        ]),
        # 接襕 2040×375（净 2000×345）：整条铺下摆带 x1200..2200，y2980..3325；层内裁剪各段
        _cloth("jielan", "接襕", 2040.0, 375.0, [
            ("inner", _aff(0.5, 0, 1190.0, 0, 1, 2970.0)),
            ("outer", _aff(0.5, 0, 1190.0, 0, 1, 2970.0)),
            ("back", _aff(0.5, 0, 1190.0, 0, 1, 2970.0)),
        ], warp="u"),
    ]
    # 领条 1823.24×60：两侧各延长 345（沿接襕端边竖下）
    a_x, ext = 80.0, 345.0
    n = math.hypot(80.0, 480.0)
    total = 2.0 * (n + ext) + 2.0 * a_x
    shift = 30.0 * n / 480.0
    s_back = ((109.18 + 99.18) / 2.0) / 160.0
    u0 = ext + n
    affs = [
        # inner 延长段：u∈[0,ext] → 竖带 x 1700..1730, y 3325→2980
        ("collar_inner", _aff(0.0, -1.0, 1730.0, -1.0, 0.0, 3325.0)),
        # inner 弦段：u∈[ext,ext+n]：O(1700,2980)→P′(1620,2500)
        ("collar_inner", _aff(-80.0 / n, -shift / 30.0, 1700.0 + shift + (80.0 / n) * ext,
                              -480.0 / n, 0.0, 2980.0 + (480.0 / n) * ext)),
        # 后颈梯形 u∈[ext+n, ext+n+160]
        ("collar_back", _aff(s_back, 0.0, 1700.0 - s_back * (u0 + 80.0), 0.0, -1.0, 2500.0)),
        # outer 弦段 u∈[u0+160, +n]：P(1780,2500)→O(1700,2980)
        ("collar_outer", _aff(-80.0 / n, shift / 30.0, 1780.0 + (80.0 / n) * (u0 + 160.0) - shift,
                              480.0 / n, 0.0, 2500.0 - (480.0 / n) * (u0 + 160.0))),
        # outer 延长段 u∈[total-ext, total]：竖带 x 1670..1700, y 2980→3325
        ("collar_outer", _aff(0.0, 1.0, 1670.0, 1.0, 0.0, 2980.0 - (total - ext))),
    ]
    cloths.append(_cloth("collar", "领条", total, 60.0, affs, warp="u"))
    return dict(name="深衣 V1C", slug="v1c", svg="深衣_V1C_分层图.svg", cloths=cloths)


# ── V2 · 深衣宽袖（上衣 2000×1248 对折＋裳 3000×1248 左右折＋领条）────
def _mode_v2(slug="v2", name="深衣 V2", svg="深衣_V2_分层图.svg"):
    hem, cx = 5488.0, 1950.0
    n = math.hypot(80.0, 624.0)
    shift = 30.0 * n / 624.0
    cloths = [
        _cloth("top", "上衣（中段·对折）", 2000.0, 1268.0, [
            ("inner", _aff(1, 0, 950.0, 0, -1, 4250.0)),
            ("outer", _aff(1, 0, 950.0, 0, -1, 4250.0)),
            ("back", _aff(1, 0, 950.0, 0, 1, 2982.0)),
        ]),
        _cloth("skirt", "裳（左右折）", 3020.0, 1278.0, [
            ("inner", _aff(0.36, 0, 1406.4, 0, -1, 5508.0)),
            ("outer", _aff(0.36, 0, 1406.4, 0, -1, 5508.0)),
            ("back", _aff(0.36, 0, 1406.4, 0, -1, 5508.0)),
        ]),
        _collar_cloth("collar", "领条", 80.0, 4240.0, 3616.0, cx, 80.0, shift,
                      (107.2 + 99.5) / 2.0 / 160.0, 3616.0),
    ]
    return dict(name=name, slug=slug, svg=svg, cloths=cloths)


# ── V3 · 深衣窄袖（上衣 2000×390＋裳 2000×575＋领条）──────────────────
def _mode_v3():
    n = math.hypot(80.0, 770.0)
    shift = 30.0 * n / 770.0
    cloths = [
        _cloth("top", "上衣（中段·对折）", 2000.0, 410.0, [
            ("inner", _aff(1, 0, 550.0, 0, -1, 2290.0)),
            ("outer", _aff(1, 0, 550.0, 0, -1, 2290.0)),
            ("back", _aff(1, 0, 550.0, 0, 1, 1880.0)),
        ]),
        _cloth("skirt", "裳（左右折）", 2020.0, 605.0, [
            ("inner", _aff(0.5, 0, 1045.0, 0, -1, 2875.0)),
            ("outer", _aff(0.5, 0, 1045.0, 0, -1, 2875.0)),
            ("back", _aff(0.5, 0, 1045.0, 0, -1, 2875.0)),
        ]),
        _collar_cloth("collar", "领条", 80.0, 2855.0, 2085.0, 1550.0, 80.0, shift,
                      (105.92 + 99.68) / 2.0 / 160.0, 2085.0),
    ]
    return dict(name="深衣 V3", slug="v3", svg="深衣_V3_分层图.svg", cloths=cloths)


# ── V4 · EC 交叉矩领（V1B 四块布双长基底：内侧布×2＋外侧布×2＋领条）──
def _mode_v4():
    cloths = [
        _cloth("inner_L", "内侧布·左", 500.0, 1580.0, [
            ("inner", _aff(1, 0, 1200.0, 0, -1, 3720.0)),
            ("back", _aff(1, 0, 1200.0, 0, 1, 2140.0)),
        ]),
        _cloth("inner_R", "内侧布·右", 500.0, 1580.0, [
            ("outer", _aff(1, 0, 1700.0, 0, -1, 3720.0)),
            ("back", _aff(1, 0, 1700.0, 0, 1, 2140.0)),
        ]),
        _cloth("outer_L", "外侧布·左", 500.0, 410.0, [
            ("inner", _aff(1, 0, 700.0, 0, -1, 3135.0)),
            ("back", _aff(1, 0, 700.0, 0, 1, 2725.0)),
        ]),
        _cloth("outer_R", "外侧布·右", 500.0, 410.0, [
            ("outer", _aff(1, 0, 2200.0, 0, -1, 3135.0)),
            ("back", _aff(1, 0, 2200.0, 0, 1, 2725.0)),
        ]),
        # 领条 1708.3×60：三档领带（EC 矩领带形状复杂，按层 bbox 落位）
        _cloth("collar", "领条", 1708.3, 60.0, [
            ("collar_inner", _vert_aff(1708.3, 60.0, 1620.0, 1730.0, 2926.9, 3700.0)),
            ("collar_back", _bbox_aff(1708.3, 60.0, (1620.0, 2900.0, 1780.0, 2930.0))),
            ("collar_outer", _vert_aff(1708.3, 60.0, 1670.0, 1780.0, 2926.9, 3700.0)),
        ], warp="u"),
    ]
    return dict(name="深衣 V4", slug="v4", svg="深衣_V4_分层图.svg", cloths=cloths)


# ── V4C · 四块布双长＋arc_po 上领＋接襕＋续衽×2 ─────────────────────
def _mode_v4c():
    # 平铺：肩线 4410，下摆 5235（825），袖底 4723（Y_ARM=512）；接襕带 y 5235..5355（高 120）
    n = math.hypot(350.0, 825.0)
    shift = 30.0 * n / 825.0
    s_back = ((120.28 + 94.82) / 2.0) / 160.0
    collar_affs = [
        # u∈[0,n]：H(1430,5235)→P(1780,4410)，带在弦左（−x）
        ("collar_outer", _aff(350.0 / n, shift / 30.0, 1430.0 - shift, -825.0 / n, 0.0, 5235.0)),
        # 后领梯形 u∈[n,n+160]
        ("collar_back", _aff(s_back, 0.0, 1700.0 - s_back * (n + 80.0), 0.0, -1.0, 4410.0)),
        # u∈[n+160,2n+160]：P′(1620,4410)→H′(1970,5235)，带在弦右（+x）
        ("collar_inner", _aff(350.0 / n, -shift / 30.0, 1620.0 + shift, 825.0 / n, 0.0, 4410.0)),
    ]
    tri = [[(270.0, 0.0), (350.0, 825.0), (0.0, 0.0)]]
    cloths = [
        _cloth("inner_L", "内侧布·左", 480.0, 1650.0, [
            ("inner", _aff(500.0 / 480.0, 0, 1200.0, 0, -1, 5235.0)),
            ("back", _aff(500.0 / 480.0, 0, 1200.0, 0, 1, 3585.0)),
        ]),
        _cloth("inner_R", "内侧布·右", 480.0, 1650.0, [
            ("outer", _aff(500.0 / 480.0, 0, 1700.0, 0, -1, 5235.0)),
            ("back", _aff(500.0 / 480.0, 0, 1700.0, 0, 1, 3585.0)),
        ]),
        _cloth("outer_L", "外侧布·左", 470.0, 626.0, [
            ("inner", _aff(500.0 / 470.0, 0, 700.0, 0, -1, 4723.0)),
            ("back", _aff(500.0 / 470.0, 0, 700.0, 0, 1, 4410.0)),
        ]),
        _cloth("outer_R", "外侧布·右", 470.0, 626.0, [
            ("outer", _aff(500.0 / 470.0, 0, 2200.0, 0, -1, 4723.0)),
            ("back", _aff(500.0 / 470.0, 0, 2200.0, 0, 1, 4410.0)),
        ]),
        _cloth("collar", "领条", 2.0 * n + 160.0, 30.0, collar_affs, warp="u"),
        # 接襕 2540×120：整条铺下摆带 x1200..2200, y5235..5355；层内裁剪各段
        _cloth("jielan", "接襕", 2540.0, 120.0, [
            ("inner", _bbox_aff(2540.0, 120.0, (1200.0, 5235.0, 2200.0, 5355.0))),
            ("outer", _bbox_aff(2540.0, 120.0, (1200.0, 5235.0, 2200.0, 5355.0))),
            ("back", _bbox_aff(2540.0, 120.0, (1200.0, 5235.0, 2200.0, 5355.0))),
        ]),
        _cloth("xuren_in", "续衽·内襟", 350.0, 825.0, [
            ("inner_xuren", _aff(1.0, -430.0 / 825.0, 1700.0, 0.0, -1.0, 5235.0)),
        ], outline=tri),
        _cloth("xuren_out", "续衽·外襟", 350.0, 825.0, [
            ("outer_xuren", _aff(-1.0, 430.0 / 825.0, 1700.0, 0.0, -1.0, 5235.0)),
        ], outline=tri),
    ]
    return dict(name="深衣 V4C", slug="v4c", svg="深衣_V4C_分层图.svg", cloths=cloths)


# ── 默认 4 个（衣身前后连裁×2 ＋ 各自裁片）─────────────────────────────
def _mode_ming():
    cloths = [
        _cloth("body_R", "衣身·右半", 840.0, 1690.0, [
            ("outer", _aff(1, 0, 1300.0, 0, -1, 1400.0)),
            ("back", _aff(1, 0, 1300.0, 0, 1, -290.0)),
        ]),
        _cloth("body_L", "衣身·左半", 840.0, 1690.0, [
            ("inner", _aff(1, 0, 460.0, 0, -1, 1400.0)),
            ("back", _aff(1, 0, 460.0, 0, 1, -290.0)),
        ]),
        _cloth("xuren_o", "续衽（中缝左边）", 572.0, 650.0, [
            ("outer_xuren", _bbox_aff(572.0, 650.0, (728.0, 685.0, 1300.0, 1400.0))),
        ]),
        _cloth("xuren_i", "内襟续衽（镜像）", 572.0, 650.0, [
            ("inner_xuren", _bbox_aff(572.0, 650.0, (1300.0, 685.0, 1872.0, 1400.0))),
        ]),
        _cloth("collar", "领缘条", 1448.5, 173.4, [
            ("collar_back", _bbox_aff(1448.5, 173.4, (1235.0, 468.3, 1365.0, 555.0))),
            ("collar_inner", _bbox_aff(1448.5, 173.4, (1235.0, 468.3, 1723.6, 946.4))),
            ("collar_outer", _bbox_aff(1448.5, 173.4, (876.4, 468.3, 1365.0, 946.4))),
        ], warp="u"),
    ]
    return dict(name="明制高交领", slug="ming", svg="明制高交领_分层图.svg", cloths=cloths)


def _mode_tang():
    cloths = [
        _cloth("body_R", "衣身·右半", 417.5, 1600.0, [
            ("outer", _aff(1, 0, 1100.0, 0, -1, 1250.0)),
            ("back", _aff(1, 0, 1100.0, 0, 1, -350.0)),
        ]),
        _cloth("body_L", "衣身·左半", 417.5, 1600.0, [
            ("inner", _aff(1, 0, 682.5, 0, -1, 1250.0)),
            ("back", _aff(1, 0, 682.5, 0, 1, -350.0)),
        ]),
        _cloth("collar", "领条", 662.7, 140.0, [
            ("collar_back", _bbox_aff(662.7, 140.0, (1011.6, 415.0, 1188.4, 485.0))),
            ("collar_inner", _bbox_aff(662.7, 140.0, (1011.6, 415.0, 1188.4, 565.0))),
            ("collar_outer", _bbox_aff(662.7, 140.0, (1011.6, 415.0, 1188.4, 565.0))),
        ], warp="u"),
        _cloth("xuren_1", "前片续衽·1", 272.1, 800.0, [
            ("outer_xuren", _bbox_aff(272.1, 800.0, (827.9, 450.0, 1100.0, 1250.0))),
        ]),
        _cloth("xuren_2", "前片续衽·2", 272.1, 800.0, [
            ("inner_xuren", _bbox_aff(272.1, 800.0, (1100.0, 450.0, 1372.1, 1250.0))),
        ]),
    ]
    return dict(name="唐圆领", slug="tang", svg="唐圆领_分层图.svg", cloths=cloths)


def _mode_zhidui():
    cloths = [
        _cloth("body_R", "衣身·右半", 825.0, 1650.0, [
            ("outer", _aff(1, 0, 1100.0, 0, -1, 1090.0)),
            ("back", _aff(1, 0, 1100.0, 0, 1, -560.0)),
        ]),
        _cloth("body_L", "衣身·左半", 825.0, 1650.0, [
            ("inner", _aff(1, 0, 275.0, 0, -1, 1090.0)),
            ("back", _aff(1, 0, 275.0, 0, 1, -560.0)),
        ]),
        _cloth("collar", "领条", 1817.7, 60.0, [
            ("collar_back", _bbox_aff(1817.7, 60.0, (1020.0, 235.0, 1180.0, 265.0))),
            ("collar_inner", _bbox_aff(1817.7, 60.0, (1020.0, 235.0, 1129.9, 1090.0))),
            ("collar_outer", _bbox_aff(1817.7, 60.0, (1070.1, 235.0, 1180.0, 1090.0))),
        ], warp="u"),
    ]
    return dict(name="直领对襟", slug="zhidui", svg="直领对襟_分层图.svg", cloths=cloths)


def _mode_shiyan():
    cloths = [
        _cloth("body_R", "衣身·右半", 550.0, 1540.0, [
            ("outer", _aff(1, 0, 1100.0, 0, -1, 1120.0)),
            ("back", _aff(1, 0, 1100.0, 0, 1, -420.0)),
        ]),
        _cloth("body_L", "衣身·左半", 550.0, 1540.0, [
            ("inner", _aff(1, 0, 550.0, 0, -1, 1120.0)),
            ("back", _aff(1, 0, 550.0, 0, 1, -420.0)),
        ]),
        _cloth("collar", "领条", 407.3, 60.0, [
            ("collar_back", _bbox_aff(407.3, 60.0, (1005.0, 320.4, 1195.0, 350.0))),
            ("collar_inner", _bbox_aff(407.3, 60.0, (1005.0, 320.4, 1100.0, 399.2))),
            ("collar_outer", _bbox_aff(407.3, 60.0, (1100.0, 320.4, 1195.0, 399.2))),
        ], warp="u"),
        _cloth("placket_in", "门襟缘边·内", 683.0, 60.0, [
            ("collar_inner", _bbox_aff(683.0, 60.0, (935.6, 391.5, 1100.0, 1060.0))),
        ], warp="u"),
        _cloth("placket_out", "门襟缘边·外", 683.0, 60.0, [
            ("collar_outer", _bbox_aff(683.0, 60.0, (1100.0, 391.5, 1264.4, 1060.0))),
        ], warp="u"),
        _cloth("xuren_o", "续衽·外襟", 144.3, 720.8, [
            ("outer_xuren", _bbox_aff(144.3, 720.8, (955.7, 399.2, 1100.0, 1120.0))),
        ]),
        _cloth("xuren_i", "续衽·内襟", 144.3, 720.8, [
            ("inner_xuren", _bbox_aff(144.3, 720.8, (1100.0, 399.2, 1244.3, 1120.0))),
        ]),
    ]
    return dict(name="竖领浅交襟", slug="shiyan", svg="竖领浅交襟_分层图.svg", cloths=cloths)


MODES = {
    "V1": _mode_v1(),
    "V1B": _mode_v1b(),
    "V1C": _mode_v1c(),
    "V2": _mode_v2(),
    "V3": _mode_v3(),
    "V4": _mode_v4(),
    "V4B": _mode_v2(slug="v4b", name="深衣 V4B（暂同 V2 副本）", svg="深衣_V4B_分层图.svg"),
    "V4C": _mode_v4c(),
    "明制高交领": _mode_ming(),
    "唐圆领": _mode_tang(),
    "直领对襟": _mode_zhidui(),
    "竖领浅交襟": _mode_shiyan(),
}


def get(mode_key):
    return MODES[mode_key]
