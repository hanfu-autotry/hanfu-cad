# -*- coding: utf-8 -*-
"""L2 最小 schema 校验：pieces.json 与 patterns.json 的旋钮表。

不是 JSON Schema 全量校验，只查「能被父程序/排料/出图消费」所依赖的最小结构：

pieces.json
  顶层：params(dict) / resolved(dict) / canvas([两个有限数]) / pieces(非空 list)
  每片：name(非空 str) / qty(正整数) / cmds(非空指令表，末项 Z)
        grain([两个有限数]) / notches(list of [x,y])
        box([四个有限数]) / ox,oy(有限数)
  cmds 指令：M,L -> 1 个点；Q -> 2 个点；C -> 3 个点；Z -> 无点。
  有更丰富的可选字段（cmds_cut / seam_info / marks ...）不在最小 schema 内，
  不要求所有版型都有；只校验这里列出的公共必需项。

旋钮表（hanfu-studio/patterns.json 的 patterns[].knobs）
  每个 pattern 的 id 非空且不重复；knobs 为 list；每项字段：
  key(非空且 pattern 内唯一) / label(非空 str) / min,max(有限数, min <= max)
  / step(数, >0) / unit(str, 可为空)。

用法（仓库根）：
  python tools/check_schema.py
  python tools/check_schema.py --knobs-only
  也可给若干 pieces.json 路径代替默认扫描。
"""
import argparse
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REG = os.path.join(ROOT, "hanfu-studio", "patterns.json")
SKIP_DIRS = {".git", "dist", "__pycache__"}


def _finite(x):
    return isinstance(x, (int, float)) and not isinstance(x, bool) and math.isfinite(x)


def _pt(q):
    return isinstance(q, list) and len(q) == 2 and all(_finite(v) for v in q)


def _check_cmds(cmds):
    if not isinstance(cmds, list) or not cmds:
        return "cmds 不是非空 list"
    for j, c in enumerate(cmds):
        if not isinstance(c, list) or not c or not isinstance(c[0], str):
            return "cmds[%d] 不是 [op, ...]" % j
        op = c[0]
        if op == "Z":
            if len(c) != 1:
                return "cmds[%d] Z 带点" % j
        elif op == "M" or op == "L":
            if len(c) != 2 or not _pt(c[1]):
                return "cmds[%d] %s 点不是 [x,y]" % (j, op)
        elif op == "Q":
            if len(c) != 3 or not all(_pt(v) for v in c[1:]):
                return "cmds[%d] Q 不是 2 个点" % j
        elif op == "C":
            if len(c) != 4 or not all(_pt(v) for v in c[1:]):
                return "cmds[%d] C 不是 3 个点" % j
        else:
            return "cmds[%d] 未知指令 %r" % (j, op)
    if cmds[-1][0] != "Z":
        return "cmds 末项不是 Z（未闭合）"
    return None


def check_pieces(doc):
    """返回错误字符串 list。"""
    e = []
    if not isinstance(doc, dict):
        return ["顶层不是 object"]
    for k in ("params", "resolved"):
        if not isinstance(doc.get(k), dict):
            e.append("顶层 %s 不是 dict" % k)
    cv = doc.get("canvas")
    if not (isinstance(cv, list) and len(cv) == 2 and all(_finite(x) for x in cv)):
        e.append("顶层 canvas 不是两个有限数")
    ps = doc.get("pieces")
    if not isinstance(ps, list) or not ps:
        e.append("顶层 pieces 不是非空 list")
        return e
    for i, p in enumerate(ps):
        tag = "pieces[%d]" % i
        if not isinstance(p, dict):
            e.append(tag + " 不是 object")
            continue
        nm = p.get("name")
        if not isinstance(nm, str) or not nm:
            e.append(tag + ".name 不是非空 str")
        else:
            tag = "pieces[%d](%s)" % (i, nm)
        qty = p.get("qty")
        if not (isinstance(qty, int) and not isinstance(qty, bool) and qty >= 1):
            e.append(tag + ".qty 不是正整数")
        fault = _check_cmds(p.get("cmds"))
        if fault:
            e.append(tag + "." + fault)
        gr = p.get("grain")
        if not (isinstance(gr, list) and len(gr) == 2 and all(_finite(x) for x in gr)):
            e.append(tag + ".grain 不是两个有限数")
        ns = p.get("notches")
        if not isinstance(ns, list) or not all(_pt(n) for n in ns):
            e.append(tag + ".notches 不是 [[x,y],...]")
        bx = p.get("box")
        if not (isinstance(bx, list) and len(bx) == 4 and all(_finite(x) for x in bx)):
            e.append(tag + ".box 不是四个有限数")
        if not _finite(p.get("ox")) or not _finite(p.get("oy")):
            e.append(tag + ".ox/oy 不是有限数")
    return e


def check_knob_table(reg):
    e = []
    pats = reg.get("patterns") if isinstance(reg, dict) else None
    if not isinstance(pats, list):
        return ["patterns.json 没有 patterns list"]
    seen_ids = set()
    for spec in pats:
        sid = spec.get("id") if isinstance(spec, dict) else None
        if not isinstance(sid, str) or not sid:
            e.append("pattern id 不是非空 str")
            continue
        if sid in seen_ids:
            e.append("%s: id 重复" % sid)
        seen_ids.add(sid)
        ks = spec.get("knobs")
        if not isinstance(ks, list):
            e.append("%s: knobs 不是 list" % sid)
            continue
        seen_keys = set()
        for j, k in enumerate(ks):
            tag = "%s.knobs[%d]" % (sid, j)
            if not isinstance(k, dict):
                e.append(tag + " 不是 object")
                continue
            key = k.get("key")
            if not isinstance(key, str) or not key:
                e.append(tag + ".key 不是非空 str")
            elif key in seen_keys:
                e.append("%s: key 重复 %s" % (sid, key))
            else:
                seen_keys.add(key)
            if not isinstance(k.get("label"), str) or not k.get("label"):
                e.append(tag + ".label 不是非空 str")
            for fld in ("min", "max", "step"):
                if not _finite(k.get(fld)):
                    e.append(tag + "." + fld + " 不是有限数")
            if _finite(k.get("min")) and _finite(k.get("max")) and k["min"] > k["max"]:
                e.append(tag + " min > max")
            if _finite(k.get("step")) and k["step"] <= 0:
                e.append(tag + " step <= 0")
            if not isinstance(k.get("unit"), str):
                e.append(tag + ".unit 不是 str")
    return e


def find_pieces_files(root):
    out = []
    for cur, dirs, files in os.walk(root):
        dirs[:] = [d for d in dirs if d not in SKIP_DIRS]
        for fn in files:
            if fn.endswith(".pieces.json"):
                out.append(os.path.join(cur, fn))
    return sorted(out)


def main(argv=None):
    ap = argparse.ArgumentParser(description="L2 最小 schema 校验：pieces.json + 旋钮表")
    ap.add_argument("--knobs-only", action="store_true", help="只校验 patterns.json 的旋钮表")
    ap.add_argument("paths", nargs="*", help="要校验的 pieces.json（默认：扫全仓，排除 dist/.git）")
    a = ap.parse_args(argv)

    with open(REG, encoding="utf-8") as fh:
        reg = json.load(fh)
    ke = check_knob_table(reg)
    for m in ke:
        print("FAIL knobs: " + m)
    nk = sum(len(s.get("knobs") or []) for s in (reg.get("patterns") or []) if isinstance(s, dict))
    print("knobs: %s（%d 旋钮）" % ("OK" if not ke else "FAIL", nk))

    if not a.knobs_only:
        paths = a.paths or find_pieces_files(ROOT)
        pfail = 0
        for p in paths:
            try:
                with open(p, encoding="utf-8") as fh:
                    doc = json.load(fh)
                errs = check_pieces(doc)
            except Exception as ex:
                errs = ["读取/解析失败: %s" % ex]
            if errs:
                pfail += 1
                print("FAIL " + os.path.relpath(p, ROOT))
                for x in errs[:12]:
                    print("    " + x)
        print("pieces: %s（%d 个文件）" % ("OK" if not pfail else "FAIL", len(paths)))
        if pfail:
            return 1
    return 1 if ke else 0


if __name__ == "__main__":
    sys.exit(main())
