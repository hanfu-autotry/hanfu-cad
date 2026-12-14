# tools/golden/geo · geo.py 金样

由 `tools/check_geo.py --update-golden` 生成，源是这四个默认版型 **geo.py 默认参数下返回的完整 pieces** 的规范化 JSON：

- `minggaojiaoling.json`（`geo.pieces(geo.derive(CASE))`）
- `tangyuanling.json`（同 `make.py` 的默认参数，含自动取值的 `XUREN_TILT_DEG`）
- `zhilingduijin.json`（`geo.sheet_pieces(geo.step2_pieces(q), step=2, q=q)`）
- `shiyanshuling.json`（默认 HANFU_PARAMS 下的 `geo.sheet_pieces_step6()`）

规范化：`sort_keys=True`、`indent=1`、UTF-8、LF；callable 的 `edge_kind` 记作 `"<callable>"`。
`INDEX.json` 记每份的 sha256 与 bytes。

## 用法

```bash
<python> tools/check_geo.py              # 金样比对 + 逐旋钮 min/max 边界扫档
<python> tools/check_geo.py --golden     # 只比金样
<python> tools/check_geo.py --sweep      # 只扫边界（22 旋钮 × 2 = 44 次）
<python> tools/check_geo.py --update-golden   # 确认几何改动后才重建
```

边界扫档只判：能返回非空 pieces、每片有 name/cmds、数字有限。不要求和金样一致，也不是全组合扫。
2026-12-14：44/44 通过（修掉 minggaojiaoling NECKW=130 与 tangyuanling P_SHIFT=80 两处零长重复段之后）。
