# 闸门 · 明制高交领（高交领·默认）（`minggaojiaoling`）

## 分类

**有原型**：先跑参照闸门，再跑自洽/对账。
- 拼合自检：`python pattern/check.py`（在 `ming-gaojiaoling/`）｜最近结果：领条 1178.3×97.1／B 重合／6 片全 PASS（2026-11-08）

## 跑什么

```bash
cd hanfu-studio
python - <<'PY'
import adapters as A
r = A.generate_all('minggaojiaoling', '本案')
print(r['gates']['summary'])
PY
```

（还没有实测记录：先在 studio 里跑一次「一键生成」）

> 口径：**失败不硬打回**——WARN 只报错示意，人工确认后写 `signoff.json`。