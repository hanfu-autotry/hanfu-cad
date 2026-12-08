# -*- coding: utf-8 -*-
"""兼容垫片 —— 实现已收敛到仓库根 `hanfu-kit/pattern_kit.py`（T1-1）。

本文件是 **2026-12-07 补的**：hanfu-cad 原先自带出图器、不 import sheet，
所以一直没有这个垫片；kit 格式的子程序（pattern/build_kit.py）要用它。
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_KIT = os.path.join(os.path.dirname(os.path.dirname(_HERE)), "hanfu-kit")
if _KIT not in sys.path:
    sys.path.insert(0, _KIT)

import pattern_kit as _impl  # noqa: E402

sys.modules[__name__] = _impl
