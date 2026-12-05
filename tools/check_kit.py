# -*- coding: utf-8 -*-
"""出图内核自检（hanfu-kit 收敛后的回归闸门）。

    python tools/check_kit.py

四组断言，只用标准库：
  1) 垫片一致：4 份 pattern/sheet.py、7 份 pattern/seam.py 必须逐字相同；
  2) 压点误差：pattern_kit.simplify 的结果偏离原折线 <= eps；
  3) 衣身长派生：唐圆领在 L=700/800/950 下，后片顶边 == L、腋深恒定、摆弧不动；
  4) 缝份自检：唐圆领默认参数下每片 seam_info.ok 为真。
"""
import hashlib
import importlib
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
WS = os.path.dirname(HERE)
KIT = os.path.join(WS, "hanfu-kit")
sys.path.insert(0, KIT)

SHEET_PROJECTS = ["ming-gaojiaoling", "hanfu-zhidui", "tang-yuanling", "shiyan-shuling"]
SEAM_PROJECTS = ["ming-gaojiaoling", "hanfu-zhidui", "tang-yuanling",
                 "shiyan-shuling", "hanfu-cad", "hanfu-jiexiu", "hanfu-shenyi"]

fails = []


def check(name, fn):
    try:
        detail = fn()
        print("  PASS  %-28s %s" % (name, detail or ""))
        return True
    except Exception as e:
        fails.append((name, e))
        print("  FAIL  %-28s %s" % (name, e))
        return False


def shims_identical():
    def digest(rel):
        return hashlib.sha256(open(os.path.join(WS, rel), "rb").read()).hexdigest()
    for kind, projects in (("sheet.py", SHEET_PROJECTS), ("seam.py", SEAM_PROJECTS)):
        seen = {digest(os.path.join(p, "pattern", kind)) for p in projects}
        if len(seen) != 1:
            raise AssertionError("%s 有 %d 种不同内容" % (kind, len(seen)))
    return "%d 份 sheet.py ／ %d 份 seam.py 内容一致" % (
        len(SHEET_PROJECTS), len(SEAM_PROJECTS))


def simplify_error():
    import pattern_kit as pk
    eps = 0.02
    # 2000 点铺一段圆弧：相邻点的弦高远小于 eps，压点应当删掉大部分
    pts = [(400.0 * math.cos(math.pi * i / 2000.0),
            300.0 * math.sin(math.pi * i / 2000.0)) for i in range(2001)]
    out = pk.simplify(pts, eps)
    worst = 0.0
    for p in pts:
        d = min(pk._pt_seg_dist(p, out[i], out[i + 1]) for i in range(len(out) - 1))
        worst = max(worst, d)
    if worst > eps + 1e-9:
        raise AssertionError("最大偏差 %.6f > eps %.6f" % (worst, eps))
    return "%d 点 → %d 点，最大偏差 %.6f mm" % (len(pts), len(out), worst)


def _load_geo(project):
    """按项目名加载它的 geo 模块（同名模块，所以每次都要清掉缓存）。"""
    d = os.path.join(WS, project, "pattern")
    sys.path.insert(0, d)
    for name in ("geo", "seam"):
        sys.modules.pop(name, None)
    mod = importlib.import_module("geo")
    sys.path.remove(d)
    return mod


def _flat(cm):
    out = []
    for c in cm:
        if c[0] in ("M", "L"):
            out.append([c[0]] + [list(q) for q in c[1:]])
        elif c[0] == "C":
            out.append(["C"] + [list(q) for q in c[1:4]])
    return out


def garment_length_drives_back():
    """两套已接线身长的版型：后片顶边 == L、腋深恒定、摆弧不动。"""
    cases = [
        ("tang-yuanling", lambda g, L: g.derive(dict(g.CASE, L=L))),
        ("hanfu-zhidui", lambda g, L: g.params({"L": L})),
    ]
    detail = []
    for project, make_d in cases:
        g = _load_geo(project)
        base = _flat(g.back_cmds(make_d(g, 800.0 if project.startswith("tang") else 825.0))[:2])
        for L in (700.0, 800.0, 950.0):
            d = make_d(g, L)
            cm = g.back_cmds(d)
            ys = []
            for c in cm:
                if c[0] in ("M", "L"):
                    ys.append(c[1][1])
                elif c[0] == "C":
                    ys.extend(q[1] for q in c[1:4])
            if abs(max(ys) - L) > 1e-6:
                raise AssertionError("%s L=%.0f 后片顶边 %.6f" % (project, L, max(ys)))
            if abs((L - d["Y_ARM"]) - g.ARM_DEPTH) > 1e-6:
                raise AssertionError("%s L=%.0f 腋深变了" % (project, L))
            if _flat(cm[:2]) != base:
                raise AssertionError("%s L=%.0f 摆弧被动了" % (project, L))
        detail.append("%s(腋深 %.1f)✓" % (project.split("/")[-1], g.ARM_DEPTH))
    return " | ".join(detail)


def seam_self_check():
    geo = _load_geo("tang-yuanling")
    d = geo.derive(dict(geo.CASE))
    bad = []
    for p in geo.sheet_pieces(d):
        info = p.get("seam_info") or {}
        if not info.get("ok"):
            bad.append("%s:%s" % (p["name"], info.get("msgs")))
    if bad:
        raise AssertionError("；".join(bad)[:300])
    return "全部裁片毛样/净样自检通过"


def main():
    print("hanfu-kit 自检（%s）" % KIT)
    check("垫片一致性", shims_identical)
    check("压点误差上界", simplify_error)
    check("后片长度由衣身长决定", garment_length_drives_back)
    check("缝份自检", seam_self_check)
    print()
    if fails:
        print("FAIL %d 项" % len(fails))
        return 1
    print("OK 4/4")
    return 0


if __name__ == "__main__":
    sys.exit(main())
