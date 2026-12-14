# hanfu-kit · 出图内核（唯一实现）

给版型子程序共用的两个模块。**这里只有"怎么画"，没有"画什么"**——
几何仍在各自的 `pattern/*.py`，本目录不 import 任何项目代码。

| 文件 | 作用 |
|---|---|
| `pattern_kit.py` | 裁片图排版 ＋ SVG / `pieces.json` 输出（原 `sheet.py` 母本，收敛为一份） |
| `pattern_seam.py` | 分边缝份：净样 → 毛样外偏（原 7 份 `seam.py` 的同一份实现） |

## 各子程序怎么接

所有 7 个子程序都有 `pattern/seam.py` 垫片；默认口径的 6 个项目还各有一份 `pattern/sheet.py` 垫片（`hanfu-shenyi` 没有 sheet.py）：

```python
import pattern_kit as _impl
sys.modules[__name__] = _impl      # 让 import sheet 拿到的是同一份实现
```

于是 `import sheet` / `sheet.write_sheet(...)` / `sheet.GAP = 420` 全部照旧有效，
但实现只有一份。改行为请改本目录，**不要再拷贝到项目里**。

## 两个口径

1. **画布按内容算**：`place()` 在多档行宽里挑成品面积最小的一版，`write_sheet()`
   据此算总宽高（且不小于图签里最长那句说明文字）。以前恒为 `MAXW + 2·MARGIN = 3240`。
2. **毛样压点**：`simplify()` 用 Douglas–Peucker，保证简化后任一原点到新折线的
   距离 ≤ `eps`（默认 0.02 mm）。段数大降，形状误差有严格上界。

## 自检

```bash
python tools/check_kit.py
```

断言垫片一致、压点误差上界、衣身长派生关系、缝份自检。
