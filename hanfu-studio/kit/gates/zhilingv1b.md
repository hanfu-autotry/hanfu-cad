# 闸门 · 原始直领交襟衣 V1B（双长）（`zhilingv1b`）

## 分类

**有原型**：先跑参照闸门，再跑自洽/对账。
- 三步图对照：`（harness 量图：hanfu-studio/kit/sources/03-原始直领交襟衣_古制/三步图/fig_原始直领交襟衣_三步.png）`（在 `hanfu-studio/kit/sources/03-原始直领交襟衣_古制/三步图/`）｜最近结果：前中开口 160 贯通、领条＝平行弦的等带宽 30（立起≡带宽）

## 跑什么

```bash
cd hanfu-studio
python - <<'PY'
import adapters as A
r = A.generate_all('zhilingv1b', 'V1B')
print(r['gates']['summary'])
PY
```

（还没有实测记录：先在 studio 里跑一次「一键生成」）

> 口径：**失败不硬打回**——WARN 只报错示意，人工确认后写 `signoff.json`。