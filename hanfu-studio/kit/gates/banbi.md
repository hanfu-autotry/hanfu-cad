# 闸门 · 对穿交半臂（`banbi`）

## 分类

**有原型**：先跑参照闸门，再跑自洽/对账。
- 像素叠合（可叠合判定）：`python verification/overlay.py front back`（在 `hanfu-cad/`）｜最近结果：正视 0.8793 / 背视 0.8996（2026-11-02 实测）
- 形制核对表：`python verification/verify.py`（在 `hanfu-cad/`）｜最近结果：叠合根＝archive/v3 含接袖原尺寸版

## 跑什么

```bash
cd hanfu-studio
python - <<'PY'
import adapters as A
r = A.generate_all('banbi', '2XL')
print(r['gates']['summary'])
PY
```

（还没有实测记录：先在 studio 里跑一次「一键生成」）

> 口径：**失败不硬打回**——WARN 只报错示意，人工确认后写 `signoff.json`。