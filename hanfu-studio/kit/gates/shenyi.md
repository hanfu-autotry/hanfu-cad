# 闸门 · 深衣（`shenyi`）

## 分类

**有原型**：先跑参照闸门，再跑自洽/对账。
- 剪裁图对照（幅数/前中开口/领条）：`（harness 量图：hanfu-studio/kit/sources/02-深衣_古制/剪裁与平铺/fig_深衣型矩领_剪裁与平铺.jpg）`（在 `hanfu-studio/kit/sources/02-深衣_古制/剪裁与平铺/`）｜最近结果：2 段（上衣段 624×2 + 裳段 1248）、裳 6 幅一条带左右折、领口宽 160 / 领条宽 30；V2 领条 1418.2（弦 P→O 止于腰线）

## 跑什么

```bash
cd hanfu-studio
python - <<'PY'
import adapters as A
r = A.generate_all('shenyi', 'V2')
print(r['gates']['summary'])
PY
```

（还没有实测记录：先在 studio 里跑一次「一键生成」）

> 口径：**失败不硬打回**——WARN 只报错示意，人工确认后写 `signoff.json`。