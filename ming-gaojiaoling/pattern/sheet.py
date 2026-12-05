# -*- coding: utf-8 -*-
"""兼容垫片 —— 实现已收敛到仓库根 `hanfu-kit/pattern_kit.py`（T1-1）。

保留本文件是为了**不改任何调用点**：`import sheet`、`sheet.write_sheet(...)`、
`sheet.GAP = 420.0` 这类写法全部继续有效 —— 下面把本模块整体顶替成 pattern_kit，
所以属性读写落在同一份实现上。
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_KIT = os.path.join(os.path.dirname(os.path.dirname(_HERE)), "hanfu-kit")
if _KIT not in sys.path:
    sys.path.insert(0, _KIT)

import pattern_kit as _impl  # noqa: E402

sys.modules[__name__] = _impl
