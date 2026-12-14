# -*- coding: utf-8 -*-
"""STATUS.md 生成 / 校验：只把 hanfu-studio/patterns.json 的声明排成表。

唯一数据源是注册表；这里不推几何、不跑闸门、不下评价。

用法（在本仓任意目录）：
    python tools/status.py            # 重新生成仓库根的 STATUS.md
    python tools/status.py --check    # 只校验；缺失或过期返回 1
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
REG_PATH = os.path.join(ROOT, "hanfu-studio", "patterns.json")
OUT_PATH = os.path.join(ROOT, "STATUS.md")


def load():
    with open(REG_PATH, encoding="utf-8") as fh:
        return json.load(fh)


def _esc(value):
    return str(value).replace("|", "\\|").replace("\n", " ")


def _join(items, sep="、"):
    return sep.join(str(x) for x in items)


def _sizes_brief(sizes):
    return " ／ ".join("%s %d" % (sex, len(names or [])) for sex, names in (sizes or {}).items()) or "—"


def _sizes_detail(sizes):
    parts = ["%s：%s" % (sex, _join(names, "、")) for sex, names in (sizes or {}).items()]
    return " ｜ ".join(parts) or "—"


def _entry(spec):
    out = "`%s`" % spec.get("script", "")
    scripts = ((spec.get("run") or {}).get("scripts") or {})
    for mode, path in scripts.items():
        out += "；%s→`%s`" % (mode, path)
    return out


def _flat(flat):
    if not flat:
        return "—"
    if "from_build" in flat:
        return "同主脚本（%s）" % _esc(flat.get("from_build"))
    if "script" in flat:
        return "`%s`" % _esc(flat.get("script"))
    return "有声明"


def _inv_label(inv):
    nm = str(inv.get("name", "?"))
    rest = []
    for k, v in inv.items():
        if k in ("name", "expect"):
            continue
        rest.append("%s=%s" % (k, v))
    if "expect" in inv:
        rest.append("expect %d 项" % len(inv.get("expect") or []))
    return nm + ("(" + "; ".join(rest) + ")" if rest else "")


def _parent(v):
    if v in (None, "", {}):
        return "—"
    return "`%s`" % _esc(json.dumps(v, ensure_ascii=False) if not isinstance(v, str) else v)


def render(reg):
    pats = reg.get("patterns") or []
    projects = sorted({p.get("project", "") for p in pats if p.get("project")})
    cuts = Counter(p.get("cut") for p in pats)
    kinds = Counter(((p.get("run") or {}).get("kind") or "?") for p in pats)
    knobs = sum(len(p.get("knobs") or []) for p in pats)
    combos = sum(sum(len(v or []) for v in (p.get("sizes") or {}).values()) for p in pats)
    n_flat = sum(1 for p in pats if p.get("flat"))
    n_extras = sum(1 for p in pats if p.get("extras"))

    L = []
    A = L.append
    A("# hanfu 状态总表")
    A("")
    A("> 自动生成，**不要手改**。唯一数据源：`hanfu-studio/patterns.json`。")
    A("> 重新生成：`python tools/status.py`　·　校验是否过期：`python tools/status.py --check`　·　术语：[GLOSSARY.md](GLOSSARY.md)")
    A("")
    A("## 概览")
    A("")
    A("- 注册项 **%d** ｜ 项目 **%d** ｜ 口径：默认 **%d** ／ 古制 **%d**"
      % (len(pats), len(projects), cuts.get("默认", 0), cuts.get("古制", 0)))
    A("- 运行方式：make **%d** ／ params **%d** ｜ 旋钮 **%d** 个 ｜ 号型组合 **%d** 个"
      % (kinds.get("make", 0), kinds.get("params", 0), knobs, combos))
    A("- 有平铺线稿 **%d** 个 ｜ 有附加产物 **%d** 个" % (n_flat, n_extras))
    A("")
    A("## 版型")
    A("")
    A("| id | 名称 | 口径 | 项目 | 方式 | 入口 | 模式 | 号型（个数） | 平铺 | 附加产物 |")
    A("|---|---|---|---|---|---|---|---|---|---|")
    for p in pats:
        A("| %s | %s | %s | %s | %s | %s | %s | %s | %s | %s |" % (
            _esc(p.get("id", "")),
            _esc(p.get("label", "")),
            _esc(p.get("cut", "")),
            _esc(p.get("project", "")),
            _esc((p.get("run") or {}).get("kind", "")),
            _entry(p),
            _esc(_join([m.get("id", "") for m in (p.get("modes") or [])], "、") or "—"),
            _esc(_sizes_brief(p.get("sizes"))),
            _esc(_flat(p.get("flat"))),
            _esc(_join([x.get("id", "") for x in (p.get("extras") or [])], "、") or "—"),
        ))
    A("")
    A("## 旋钮 keys")
    A("")
    A("按注册表 `knobs` 的先后顺序；名称、值域、步长、单位也在注册表同一条目里。")
    A("")
    A("| id | 旋钮数 | keys |")
    A("|---|---:|---|")
    for p in pats:
        ks = [k.get("key", "") for k in (p.get("knobs") or [])]
        A("| %s | %d | %s |" % (_esc(p.get("id", "")), len(ks),
                                  _esc(_join(["`%s`" % x for x in ks], "、") if ks else "—")))
    A("")
    A("## 号型明细")
    A("")
    for p in pats:
        A("- **%s**：%s" % (p.get("id", ""), _esc(_sizes_detail(p.get("sizes")))))
    A("")
    A("## 闸门声明（gates）")
    A("")
    A("以下只抄录注册表 `gates` 已声明的字段，**不是闸门执行结果**。")
    A("")
    A("| id | fab_w | max_panels | min_radius | invariants | parent | seam_ledger | reference |")
    A("|---|---:|---:|---:|---|---|---:|---:|")
    for p in pats:
        g = p.get("gates") or {}
        inv = _join([_inv_label(x) for x in (g.get("invariants") or [])], "、") or "—"
        A("| %s | %s | %s | %s | %s | %s | %d | %d |" % (
            _esc(p.get("id", "")),
            _esc(g.get("fab_w", "—")),
            _esc(g.get("max_panels", "—")),
            _esc(g.get("min_radius", "—")),
            _esc(inv),
            _parent(g.get("parent")),
            len(g.get("seam_ledger") or []),
            len(g.get("reference") or []),
        ))
    A("")
    nonempty_delta = [p.get("id", "") for p in pats if (p.get("gates") or {}).get("delta")]
    if nonempty_delta:
        A("- `gates.delta` 非空：%s" % _join(nonempty_delta, "、"))
    else:
        A("- `gates.delta`：全部条目为空对象 `{}`，故不单列。")
    A("")
    A("---")
    A("")
    A("本表只复述注册表声明的事实；登记 ≠ 已校验。运行结果看各自验证脚本与 `gates.py`。")
    A("")
    return "\n".join(L).replace("\r", "")


def main(argv=None):
    ap = argparse.ArgumentParser(description="生成 / 校验 hanfu 的 STATUS.md（源：hanfu-studio/patterns.json）")
    ap.add_argument("--check", action="store_true", help="只校验，不写；缺失或过期返回 1")
    args = ap.parse_args(argv)
    text = render(load())
    if args.check:
        old = None
        if os.path.exists(OUT_PATH):
            with open(OUT_PATH, encoding="utf-8", newline="") as fh:
                old = fh.read()
        if old == text:
            print("OK: STATUS.md is up to date")
            return 0
        print("STALE: STATUS.md 缺失或与 patterns.json 不一致；请运行 python tools/status.py")
        return 1
    with open(OUT_PATH, "w", encoding="utf-8", newline="\n") as fh:
        fh.write(text)
    print("wrote STATUS.md (%d patterns)" % len(load().get("patterns") or []))
    return 0


if __name__ == "__main__":
    sys.exit(main())
