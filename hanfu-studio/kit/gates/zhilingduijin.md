# 闸门 · 直领对襟（默认·本案）（`zhilingduijin`）

## 分类

**有原型**：先跑参照闸门，再跑自洽/对账。
- 裁片自检：`python pattern/step2.py`（在 `hanfu-zhidui/`）｜最近结果：领条 1817.7×30 ／ 开领宽 160 ／ 前襟 828.9 ／ 立起 30＝带宽（2026-11-18）

## 跑什么

```bash
cd hanfu-studio
python - <<'PY'
import adapters as A
r = A.generate_all('zhilingduijin', '本案')
print(r['gates']['summary'])
PY
```

（还没有实测记录：先在 studio 里跑一次「一键生成」）

> 口径：**失败不硬打回**——WARN 只报错示意，人工确认后写 `signoff.json`。