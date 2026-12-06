# 闸门 · 对穿交接袖（`jiexiu`）

## 分类

**有原型**：先跑参照闸门，再跑自洽/对账。
- 形制核对表（接袖版）：`python verification/verify.py`（在 `hanfu-jiexiu/`）｜最近结果：28 项全过、FAILS 0（2026-11-02）

## 跑什么

```bash
cd hanfu-studio
python - <<'PY'
import adapters as A
r = A.generate_all('jiexiu', '2XL')
print(r['gates']['summary'])
PY
```

（还没有实测记录：先在 studio 里跑一次「一键生成」）

> 口径：**失败不硬打回**——WARN 只报错示意，人工确认后写 `signoff.json`。