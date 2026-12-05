# -*- coding: utf-8 -*-
"""兼容垫片 —— 实现已收敛到仓库根 `hanfu-kit/pattern_seam.py`（T1-1）。

全仓 7 份 seam.py 原本逐字节相同；现在只留这一份实现，垫片保证
`import seam` / `seam.flatten(cmds)` / `seam.cmds_of(pts)` 原样可用。
"""
import os
import sys

_HERE = os.path.dirname(os.path.abspath(__file__))
_KIT = os.path.join(os.path.dirname(os.path.dirname(_HERE)), "hanfu-kit")
if _KIT not in sys.path:
    sys.path.insert(0, _KIT)

import pattern_seam as _impl  # noqa: E402

sys.modules[__name__] = _impl
