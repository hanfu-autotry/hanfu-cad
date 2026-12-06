# 闸门 · 唐圆领（默认·本案）（`tangyuanling`）

## 分类

**有原型**：先跑参照闸门，再跑自洽/对账。
- 四片裁片自检：`python pattern/step6.py`（在 `tang-yuanling/`）｜最近结果：领条/前片原生/前片续衽/后片（半·模板原样）×2（2026-11-09，出图走 sheet.write_sheet）

## 跑什么

```bash
cd hanfu-studio
python - <<'PY'
import adapters as A
r = A.generate_all('tangyuanling', '本案')
print(r['gates']['summary'])
PY
```

（还没有实测记录：先在 studio 里跑一次「一键生成」）

> 口径：**失败不硬打回**——WARN 只报错示意，人工确认后写 `signoff.json`。