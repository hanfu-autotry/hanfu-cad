# -*- coding: utf-8 -*-
"""tuyang 旋钮联动后的布清单重算（布面尺寸 / 轮廓 / 布面→分层图页面仿射）。

原则（2026-12-21 用户口径）：
  * 不另造几何：分层图本身由 layer/*.py 按旋钮现算；这里只把「布 → 层」的落位随
    新版型参数/几何重新算一遍（沿用 modes.py 的同一套口径，常量换成参数/派生量，
    以及从重出的分层图取层外接框/分段外接框）。
  * 古制：布面 1:1 mm 贴到分层图页面（线性部分不变），只随肩线/下摆/袖底/领口几何平移；
    对折片的后半 = 前半映射沿肩线镜像（平移 f−h）；接襕/领条按各自公式。
  * 默认 4 个：衣身布面就是版型坐标（线性不变、原点在下摆），后半镜像；其余裁片本来
    就按所属层的 (子) 路径外接框 cover，直接随新层框重算。
"""
from __future__ import annotations

import math

import modes as _static


def _aff(a, b, c, d, e, f):
    """统一 affine = (a,b,c,d,e,f)：px = a*u + b*v + e ; py = c*u + d*v + f。"""
    return (float(a), float(b), float(c), float(d), float(e), float(f))


def _rect(w, h):
    return [[(0.0, 0.0), (w, 0.0), (w, h), (0.0, h)]]


def _bbox_aff(w, h, bb):
    x0, y0, x1, y1 = [float(v) for v in bb]
    return _aff((x1 - x0) / float(w), 0.0, 0.0, (y1 - y0) / float(h), x0, y0)


def _vert_aff(w, C, x0, x1, y0, y1):
    """旧 _vert_aff：u 沿长度从下(y1)向上(y0)，v∈[0,C] 铺满 x0..x1（领条外露面）。"""
    w = float(w)
    return _aff(0.0, (float(x1) - float(x0)) / float(C),
                -(float(y1) - float(y0)) / w, 0.0, float(x0), float(y1))


def _cloth(cid, name, w, h, occs, outline=None, warp="v"):
    occ = [dict(layer=l, affine=a) for l, a in occs if a is not None]
    return dict(id=cid, name=name, w=float(w), h=float(h), warp=warp,
                outline=outline if outline is not None else _rect(float(w), float(h)),
                occurrences=occ)


# ── 从重出的分层图取几何外接框 ───────────────────────────────────────
def _path_bbox(path):
    pts = [pt for ring in path for pt in ring]
    if not pts:
        return None
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    return (min(xs), min(ys), max(xs), max(ys))


def _layer_bbs(parsed, key):
    ly = next((l for l in parsed["layers"] if l["key"] == key), None)
    if not ly:
        return []
    return [b for b in (_path_bbox(p) for p in ly["paths"]) if b]


def layer_bbox(parsed, key, path=None):
    bbs = _layer_bbs(parsed, key)
    if not bbs:
        return None
    if path is not None:
        return bbs[path] if path < len(bbs) else None
    return (min(b[0] for b in bbs), min(b[1] for b in bbs),
            max(b[2] for b in bbs), max(b[3] for b in bbs))


def _need(parsed, key, path=None):
    bb = layer_bbox(parsed, key, path)
    if bb is None:
        raise KeyError("重出的分层图里没有层 %s%s" % (key, "" if path is None else "[%d]" % path))
    return bb


# ── 领条公用（V1/V1B/V2/V3，与 collar.py 同一公式）─────────────────────
def _collar_top_half(a, ytop, C):
    n = math.hypot(a, ytop)
    if ytop <= 1e-9:
        return a
    k = ytop / n - (1.0 - a / n) * (a / ytop)
    return max(0.5, a - k * C)


def _collar_std(cid, name, a, hem_y, shoulder_y, cx, C):
    yspan = abs(float(shoulder_y) - float(hem_y))
    n = math.hypot(a, yspan)
    total = 2.0 * n + 2.0 * a
    shift = C * n / yspan
    th = _collar_top_half(a, yspan, C)
    s_back = (th + a - shift) / (2.0 * a)
    dxn = a / n
    dyn = (float(shoulder_y) - float(hem_y)) / n
    s = shift / C
    u0 = n + 2.0 * a
    aff_in = _aff(-dxn, -s, dyn, 0.0, cx + shift, hem_y)
    aff_out = _aff(-dxn, s, -dyn, 0.0,
                   cx + a + dxn * u0 - shift, shoulder_y + dyn * u0)
    aff_back = _aff(s_back, 0.0, 0.0, -1.0, cx - s_back * (n + a), shoulder_y)
    return _cloth(cid, name, total, 2.0 * C, [
        ("collar_inner", aff_in),
        ("collar_back", aff_back),
        ("collar_outer", aff_out),
    ], warp="u")


def _p(res, key, default=None):
    v = res.get(key, default)
    return float(v) if isinstance(v, (int, float)) else default


# ── 古制各模式 ────────────────────────────────────────────────────────
def _build_v1(parsed, params, res):
    ib = _need(parsed, "inner")
    main_ox, flat_top, F = ib[2], ib[1], ib[3]
    w = _p(res, "FAB_W", 500.0)
    L = _p(res, "HALF_L", F - flat_top)
    h = _p(res, "CLOTH_H", 2.0 * L) + 40.0
    f_front = F + 20.0
    f_back = f_front - h
    a = float(params["NECK_W"]) / 2.0
    C = float(params["COLLAR_W"])
    cloths = [
        _cloth("inner_L", "内侧布·左", w, h, [
            ("inner", _aff(1, 0, 0, -1, main_ox - w, f_front)),
            ("back", _aff(1, 0, 0, 1, main_ox - w, f_back)),
        ]),
        _cloth("inner_R", "内侧布·右", w, h, [
            ("outer", _aff(1, 0, 0, -1, main_ox, f_front)),
            ("back", _aff(1, 0, 0, 1, main_ox, f_back)),
        ]),
        _collar_std("collar", "领条", a, F, flat_top, main_ox, C),
    ]
    return cloths


def _build_four(parsed, params, res, v4=False):
    """V1B / V4：四块布双长＋领条（V1B 领条走标准领条；V4 领条按层框）。"""
    ib = _need(parsed, "inner")
    main_ox, flat_top, F = ib[2], ib[1], ib[3]
    FAB = _p(res, "FAB_W", 500.0)
    XS = _p(res, "X_SPLIT", 500.0)
    L = _p(res, "L_BODY", F - flat_top)
    JS = _p(res, "JS", 0.0)
    in_h = _p(res, "CLOTH_H", 2.0 * L) + 40.0
    out_h = _p(res, "OUT_H", 2.0 * JS) + 20.0
    f_in = F + 20.0
    f_out = flat_top + JS + 10.0
    cloths = [
        _cloth("inner_L", "内侧布·左", FAB, in_h, [
            ("inner", _aff(1, 0, 0, -1, main_ox - FAB, f_in)),
            ("back", _aff(1, 0, 0, 1, main_ox - FAB, f_in - in_h)),
        ]),
        _cloth("inner_R", "内侧布·右", FAB, in_h, [
            ("outer", _aff(1, 0, 0, -1, main_ox, f_in)),
            ("back", _aff(1, 0, 0, 1, main_ox, f_in - in_h)),
        ]),
        _cloth("outer_L", "外侧布·左", FAB, out_h, [
            ("inner", _aff(1, 0, 0, -1, main_ox - XS - FAB, f_out)),
            ("back", _aff(1, 0, 0, 1, main_ox - XS - FAB, f_out - out_h)),
        ]),
        _cloth("outer_R", "外侧布·右", FAB, out_h, [
            ("outer", _aff(1, 0, 0, -1, main_ox + XS, f_out)),
            ("back", _aff(1, 0, 0, 1, main_ox + XS, f_out - out_h)),
        ]),
    ]
    a = float(params["NECK_W"]) / 2.0
    C = float(params["COLLAR_W"])
    if v4:
        cw = _p(res, "COLLAR_L", 2.0 * math.hypot(a, L) + 2.0 * a)
        ch = 2.0 * C
        bi = _need(parsed, "collar_inner")
        bb = _need(parsed, "collar_back")
        bo = _need(parsed, "collar_outer")
        cloths.append(_cloth("collar", "领条", cw, ch, [
            ("collar_inner", _vert_aff(cw, C, bi[0], bi[2], bi[1], bi[3])),
            ("collar_back", _bbox_aff(cw, ch, bb)),
            ("collar_outer", _vert_aff(cw, C, bo[0], bo[2], bo[1], bo[3])),
        ], warp="u"))
    else:
        cloths.append(_collar_std("collar", "领条", a, F, flat_top, main_ox, C))
    return cloths


def _build_v1c(parsed, params, res):
    ib = _need(parsed, "inner")
    main_ox, flat_top = ib[2], ib[1]
    L = _p(res, "L_BODY", 480.0)
    JL = _p(res, "JL_H", 345.0)
    JS = _p(res, "JS", 313.0)
    BODY_W = _p(res, "BODY_W", 500.0)
    FAB = _p(res, "FAB_W", 500.0)
    hem = flat_top + L
    in_h = _p(res, "CLOTH_H", 2.0 * L) + 40.0
    out_h = _p(res, "OUT_H", 2.0 * JS) + 20.0
    f_out = flat_top + JS + 10.0
    # 内侧布×2
    cloths = [
        _cloth("inner_L", "内侧布·左", FAB, in_h, [
            ("inner", _aff(1, 0, 0, -1, main_ox - FAB, hem + 20.0)),
            ("back", _aff(1, 0, 0, 1, main_ox - FAB, hem + 20.0 - in_h)),
        ]),
        _cloth("inner_R", "内侧布·右", FAB, in_h, [
            ("outer", _aff(1, 0, 0, -1, main_ox, hem + 20.0)),
            ("back", _aff(1, 0, 0, 1, main_ox, hem + 20.0 - in_h)),
        ]),
        _cloth("outer_L", "外侧布·左", FAB, out_h, [
            ("inner", _aff(1, 0, 0, -1, main_ox - 1000.0, f_out)),
            ("back", _aff(1, 0, 0, 1, main_ox - 1000.0, f_out - out_h)),
        ]),
        _cloth("outer_R", "外侧布·右", FAB, out_h, [
            ("outer", _aff(1, 0, 0, -1, main_ox + 500.0, f_out)),
            ("back", _aff(1, 0, 0, 1, main_ox + 500.0, f_out - out_h)),
        ]),
    ]
    # 接襕（净长 4×BODY_W，高 JL_H；毛样另加 10/20 缝份）
    jl_w = _p(res, "JL_CUT_L", 4.0 * BODY_W + 40.0)
    jl_h = _p(res, "JL_CUT_H", JL + 30.0)
    sx = (2.0 * BODY_W + 20.0) / jl_w
    aff_jl = _aff(sx, 0.0, 0.0, 1.0, main_ox - BODY_W - 10.0, hem - 10.0)
    cloths.append(_cloth("jielan", "接襕", jl_w, jl_h, [
        ("inner", aff_jl), ("outer", aff_jl), ("back", aff_jl),
    ], warp="u"))
    # 领条（沿接襕两边各延长 JL_H；标准片段同 collar.py）
    a = float(params["NECK_W"]) / 2.0
    C = float(params["COLLAR_W"])
    n = math.hypot(a, L)
    shift = C * n / L
    ext = JL
    total = 2.0 * (n + ext) + 2.0 * a
    u0 = ext + n
    bbcb = layer_bbox(parsed, "collar_back")
    Wb = (bbcb[2] - bbcb[0]) if bbcb else (2.0 * max(1.0, a - shift))
    s_back = (Wb + (2.0 * a - 2.0 * shift)) / (4.0 * a)
    affs = [
        ("collar_inner", _aff(0.0, -1.0, -1.0, 0.0, main_ox + C, hem + ext)),
        ("collar_inner", _aff(-a / n, -shift / C, -L / n, 0.0,
                              main_ox + shift + (a / n) * ext, hem + (L / n) * ext)),
        ("collar_back", _aff(s_back, 0.0, 0.0, -1.0,
                             main_ox - s_back * (u0 + a), flat_top)),
        ("collar_outer", _aff(-a / n, shift / C, L / n, 0.0,
                              main_ox + a + (a / n) * (u0 + 2.0 * a) - shift,
                              flat_top - (L / n) * (u0 + 2.0 * a))),
        ("collar_outer", _aff(0.0, 1.0, 1.0, 0.0, main_ox - C, hem - (total - ext))),
    ]
    cloths.append(_cloth("collar", "领条", total, 2.0 * C, affs, warp="u"))
    return cloths


def _build_v23(parsed, params, res, mode):
    ib = _need(parsed, "inner")
    main_ox, flat_top, F = ib[2], ib[1], ib[3]
    L = _p(res, "L_BODY", 624.0 if mode != "V3" else 195.0)
    HALF_S = _p(res, "HALF_S", 1000.0)
    FAB = _p(res, "FAB_W", 500.0)
    SH = _p(res, "SHANG_H", F - flat_top - L)
    N_SH = float(params.get("N_SHANG", 6 if mode != "V3" else 4))
    HEM_HALF = _p(res, "HEM_HALF", 540.0 if mode != "V3" else 500.0)
    # 上衣（中段对折）
    top_w = 2.0 * HALF_S
    top_h = 2.0 * L + 20.0
    f_top = flat_top + L + 10.0
    cloths = [
        _cloth("top", "上衣（中段·对折）", top_w, top_h, [
            ("inner", _aff(1, 0, 0, -1, main_ox - HALF_S, f_top)),
            ("outer", _aff(1, 0, 0, -1, main_ox - HALF_S, f_top)),
            ("back", _aff(1, 0, 0, 1, main_ox - HALF_S, f_top - top_h)),
        ]),
    ]
    # 裳（左右折）
    sk_w = N_SH * FAB + 20.0
    sk_h = SH + 30.0
    sx = 2.0 * HEM_HALF / max(1.0, N_SH * FAB)
    aff_sk = _aff(sx, 0.0, 0.0, -1.0, main_ox - sx * sk_w / 2.0, F + 20.0)
    cloths.append(_cloth("skirt", "裳（左右折）", sk_w, sk_h, [
        ("inner", aff_sk), ("outer", aff_sk), ("back", aff_sk),
    ]))
    # 领条：V2 弦到腰线(y=Y_WAIST)；V3 弦到下摆(y=0)（同 build_v3）
    a = float(params["NECK_W"]) / 2.0
    C = float(params["COLLAR_W"])
    if mode == "V3":
        hem_y = F
    else:
        hem_y = flat_top + L
    cloths.append(_collar_std("collar", "领条", a, hem_y, flat_top, main_ox, C))
    return cloths


def _build_v4c(parsed, params, res):
    # 层 inner 有两条 path：衣身 + 接襕段；衣身 path 在肩线上方（ymin 最小）
    bbs = _layer_bbs(parsed, "inner")
    if len(bbs) >= 2:
        bbs = sorted(bbs, key=lambda b: b[1])
        body_bb, _ = bbs[0], bbs[1]
    elif bbs:
        body_bb = bbs[0]
    else:
        raise KeyError("重出的 V4C 分层图里没有 inner 层")
    main_ox, flat_top = body_bb[2], body_bb[1]
    L = _p(res, "L_BODY", 825.0)
    JS = _p(res, "JS", 313.0)
    FAB = _p(res, "FAB_W", 500.0)
    BODY_W = _p(res, "BODY_W", 500.0)
    HX = _p(res, "H_X", -270.0)
    F = flat_top + L
    in_h = _p(res, "CLOTH_H", 2.0 * L)
    out_h = _p(res, "OUT_H", 2.0 * JS)
    f_out = flat_top + JS
    cloths = [
        _cloth("inner_L", "内侧布·左", FAB, in_h, [
            ("inner", _aff(1, 0, 0, -1, main_ox - 500.0, F)),
            ("back", _aff(1, 0, 0, 1, main_ox - 500.0, F - in_h)),
        ]),
        _cloth("inner_R", "内侧布·右", FAB, in_h, [
            ("outer", _aff(1, 0, 0, -1, main_ox, F)),
            ("back", _aff(1, 0, 0, 1, main_ox, F - in_h)),
        ]),
        _cloth("outer_L", "外侧布·左", FAB, out_h, [
            ("inner", _aff(1, 0, 0, -1, main_ox - 1000.0, f_out)),
            ("back", _aff(1, 0, 0, 1, main_ox - 1000.0, f_out - out_h)),
        ]),
        _cloth("outer_R", "外侧布·右", FAB, out_h, [
            ("outer", _aff(1, 0, 0, -1, main_ox + 500.0, f_out)),
            ("back", _aff(1, 0, 0, 1, main_ox + 500.0, f_out - out_h)),
        ]),
    ]
    a = float(params["NECK_W"]) / 2.0
    C = float(params["COLLAR_W"])
    dx = a - HX
    n = math.hypot(dx, L)
    shift = C * n / L
    cw = _p(res, "LEAD_LEN", 2.0 * n + 2.0 * a)
    ch = C  # 与静态口径一致：V4C 领条布面高＝一个成品宽（外露面）
    bbcb = layer_bbox(parsed, "collar_back")
    Wb = (bbcb[2] - bbcb[0]) if bbcb else (2.0 * a - 2.0 * shift)
    s_back = (Wb + (2.0 * a - 2.0 * shift)) / (4.0 * a)
    u_mid = n + a
    aff_col = [
        ("collar_outer", _aff(dx / n, shift / C, -L / n, 0.0,
                              main_ox + HX - shift, F)),
        ("collar_back", _aff(s_back, 0.0, 0.0, -1.0,
                             main_ox - s_back * u_mid, flat_top)),
        ("collar_inner", _aff(dx / n, -shift / C, L / n, 0.0,
                              main_ox - a + shift, flat_top)),
    ]
    cloths.append(_cloth("collar", "领条", cw, ch, aff_col, warp="u"))
    # 接襕：铺满下摆带（按 back 层的接襕段外接框）
    bb_back = _layer_bbs(parsed, "back")
    jl_bb = None
    if len(bb_back) >= 2:
        cand = [b for b in bb_back if abs(b[1] - flat_top) > 1.0]
        jl_bb = cand[0] if cand else None
    if jl_bb is None:
        jl_bb = layer_bbox(parsed, "back", 1)
    jl_w = _p(res, "SHANG_L", 4.0 * BODY_W + 2.0 * abs(HX))
    jl_h = _p(res, "SHANG_H", 120.0)
    if jl_bb is None:
        jl_bb = (main_ox - BODY_W, F, main_ox + BODY_W, F + jl_h)
    aff_jl = _bbox_aff(jl_w, jl_h, jl_bb)
    cloths.append(_cloth("jielan", "接襕", jl_w, jl_h, [
        ("inner", aff_jl), ("outer", aff_jl), ("back", aff_jl),
    ], warp="v"))   # V4C 接襕按本版 grain [0,1]（沿 v 高）
    # 续衽三角 ×2（O(0,0) / H(|H_X|,0) / P(w,L_BODY)）
    hx_abs = abs(HX)
    xw = hx_abs + a
    xh = L
    tri = [[(hx_abs, 0.0), (xw, xh), (0.0, 0.0)]]
    cloths.append(_cloth("xuren_in", "续衽·内襟", xw, xh, [
        ("inner_xuren", _aff(1.0, -(xw + a) / xh, 0.0, -1.0, main_ox, F)),
    ], outline=tri))
    cloths.append(_cloth("xuren_out", "续衽·外襟", xw, xh, [
        ("outer_xuren", _aff(-1.0, (xw + a) / xh, 0.0, -1.0, main_ox, F)),
    ], outline=tri))
    return cloths


# ── 默认 4 个 ─────────────────────────────────────────────────────────
DEF_CFG = {
    "明制高交领": dict(OX=1300.0, OY=1400.0, paths={
        "xuren_o": {"outer_xuren": 0},
        "xuren_i": {"inner_xuren": 0},
        "collar": {"collar_back": 0, "collar_inner": 0, "collar_outer": 0},
    }),
    "唐圆领": dict(OX=1100.0, OY=1250.0, paths={
        "collar": {"collar_back": 0, "collar_inner": 0, "collar_outer": 0},
        "xuren_1": {"outer_xuren": 0},
        "xuren_2": {"inner_xuren": 0},
    }),
    "直领对襟": dict(OX=1100.0, OY=1090.0, paths={
        "collar": {"collar_back": 0, "collar_inner": 0, "collar_outer": 0},
    }),
    "竖领浅交襟": dict(OX=1100.0, OY=1120.0, paths={
        "collar": {"collar_back": 0, "collar_inner": 0, "collar_outer": 0},
        "placket_in": {"collar_inner": 1},
        "placket_out": {"collar_outer": 1},
        "xuren_o": {"outer_xuren": 0},
        "xuren_i": {"inner_xuren": 0},
    }),
}


def _build_default(mode_key, parsed, params, res):
    cfg = DEF_CFG[mode_key]
    OX, OY = cfg["OX"], cfg["OY"]
    if "L" in params:
        L = float(params["L"])
    else:
        L = float(_static.get(mode_key)["cloths"][0]["h"]) / 2.0
    ib = _need(parsed, "inner")
    ob = _need(parsed, "outer")
    wL = OX - ib[0]
    wR = ob[2] - OX
    h = 2.0 * L
    out = [
        _cloth("body_R", "衣身·右半", wR, h, [
            ("outer", _aff(1, 0, 0, -1, OX, OY)),
            ("back", _aff(1, 0, 0, 1, OX, OY - h)),
        ]),
        _cloth("body_L", "衣身·左半", wL, h, [
            ("inner", _aff(1, 0, 0, -1, OX - wL, OY)),
            ("back", _aff(1, 0, 0, 1, OX - wL, OY - h)),
        ]),
    ]
    static_cloths = _static.get(mode_key)["cloths"]
    for sc in static_cloths:
        cid = sc["id"]
        if cid in ("body_R", "body_L"):
            continue
        idxmap = cfg["paths"].get(cid, {})
        occs = []
        for occ in sc["occurrences"]:
            lk = occ["layer"]
            pi = idxmap.get(lk, 0)
            bbs = _layer_bbs(parsed, lk)
            if not bbs:
                continue
            if pi >= len(bbs):
                pi = 0
            occs.append((lk, _bbox_aff(sc["w"], sc["h"], bbs[pi])))
        out.append(dict(id=cid, name=sc["name"], w=sc["w"], h=sc["h"],
                        warp=sc.get("warp", "v"),
                        outline=sc["outline"], occurrences=[
                            dict(layer=l, affine=a) for l, a in occs]))
    return out


# ── 入口 ──────────────────────────────────────────────────────────────
def rebuild_cloths(mode_key, parsed, params, resolved=None):
    """按当前参数/新分层图重算布清单（id 与默认态一致，保留现有图样状态）。"""
    res = dict(resolved or {})
    params = dict(params or {})
    if mode_key == "V1":
        cloths = _build_v1(parsed, params, res)
    elif mode_key == "V1B":
        cloths = _build_four(parsed, params, res, v4=False)
    elif mode_key == "V4":
        cloths = _build_four(parsed, params, res, v4=True)
    elif mode_key == "V1C":
        cloths = _build_v1c(parsed, params, res)
    elif mode_key in ("V2", "V3", "V4B"):
        cloths = _build_v23(parsed, params, res, mode_key)
    elif mode_key == "V4C":
        cloths = _build_v4c(parsed, params, res)
    elif mode_key in DEF_CFG:
        cloths = _build_default(mode_key, parsed, params, res)
    else:
        raise KeyError("未知版型：%s" % mode_key)
    names = {c["id"]: c["name"] for c in _static.get(mode_key)["cloths"]}
    for c in cloths:
        if c["id"] in names:
            c["name"] = names[c["id"]]
    return cloths
