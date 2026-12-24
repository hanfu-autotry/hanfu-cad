# tuyang · 分层图按布上色/上图（轻量 GUI）

> 目标：在 `layer/` 现成的分层图上，**按布**逐块指定纯色或任意图片（PNG / JPG / SVG / 剪贴板），
> 实时看整衣上图效果，导出 SVG / PNG（所见即所得）。
> 基础＝分层图；只换各布的填充、只按旋钮让 layer 脚本重算分层图，不自己重做版型几何。
> **2026-12-24 显示口径**：保留**衣身黑色实线**（轮廓/拼缝/领条边/襟缘线）；黑虚线、灰线仍去；
> 古制 V 领不显示 V 口实线，改显示按遮挡裁过的领条内缘虚线（Y 边缘线）；V4C 保留 V 形斜缝灰虚线；
> 默认 3 个有续衽的（明制高交领/唐圆领/竖领浅交襟）按定义补「原生前片↔续衽」拼缝黑虚线；
> 衣身内文字全去（内/外襟大字、点位、尺寸说明），点位圆圈、V4C 剪口 ×、100mm 标尺也去；
> 只保留页面标题、底部图例与说明＋衣身黑实线；预览与导出 PNG/SVG 一致。**旋钮**：每个版型的可调参数在窗口左栏可用，
> 改值即调 `layer/*.py` 按新参数重算分层图并重算各布落位。

## 口径（ASK_user 逐条定下）

- **清单按「布」列**（不是层）：布和层不是一一对应（V1：内侧布×2＋领条 → 内襟/外襟/后片/三档领带）。
- **图样跟布走**：纹样铺在布面（布面 local mm 坐标，同 pieces.json），不是把一张图摊在整件衣服上。
- **cover 基准＝毛样（含缝份）**；`内侧布` 500×1288/1690 …（见 `modes.py` 每块布 `w,h,outline`）。
- **图竖＝经向（2026-12-21 用户定）**：每块布带 `warp`（`u`／`v`），取**各版自身** pieces 的 `grain`：
  `[0,1]` → 经沿布高 `v`（衣身、续衽、接襕 V4C…）；`[1,0]` → 经沿布宽 `u`（领条、V1C 接襕、门襟缘边…）。
  图上方沿**裁片图 grain 正向**（服装 `+y` 向上 / `+x` 向右）：纵向布在页面上正立（局部 `v` 朝下的 bbox 映射布取 `−v` 为上）；
  横向条状布（领条/接襕/缘边）整图转 90° 沿条长铺（top 沿 `+u`）。V4C 接襕按本版 grain `[0,1]`（与 V1C 独立，不互套）。
  翻转 `flip` 取该布首段 occurrence affine 的行列式奇偶，使首段不镜像；对折/镜像段（back 等）自然随布面镜像（真布翻面）。
  V4C 领条三段仿射奇偶不一致按「保持现有几何」（后领段自然镜像）。
  选图/粘贴时自动按经纬定朝向；左栏「**按经纬重置朝向**」按钮可把当前布的图重算回默认 cover＋朝向；之后仍可拖/滚轮缩放/旋转微调。
- **只有一条折线＝肩线**：前半打前片层，后半跨肩线镜像打 `back` 层；不分古制/默认，同一条规则。
- **领条**：毛样长条（宽 60，外露面 30），三段 occurrence 沿领口路线展开
  → `collar_inner` / `collar_back` / `collar_outer`；其余布按各自 occurrence 落层。
- **交互**：画布直接操作——左键拖（平移）、滚轮（缩放）、Shift+滚轮 / 右键拖（旋转）。
- **选色面板 / 吸色器（2026-12-21 用户定）**：「选色…」弹小面板＝色板（8×5）＋hex 输入＋预览色块；
  **吸管：画布**（点吸管后面板收起、鼠标移上画布实时显示色块与 hex；左键点一下取色，右键/Esc 取消）；
  **吸管：屏幕**（临时隐藏窗口，用 Windows GDI `GetPixel` 取屏幕任意位置像素；左键取色、右键/Esc 取消；
  启动 GUI 前设 DPI 感知以对齐物理像素）；吸到色**直接赋给当前布**并关闭面板；另有「更多颜色…」（系统色盘）与确定/取消。
- **底图**：直接读 `layer/*.svg`（现成分层图，排除 `旧版备份/`）；层序/遮挡原样；
  显示只留标题/图例/说明（见下「显示口径」）。
- **显示口径（2026-12-24 用户改定）**：保留**衣身黑色实线**（stroke 近黑、无 `stroke-dasharray` 的描边 path：
  `FLAT`/`FSEAM`/`FCOLLAR`/`CENTER`/`COLLAR`/`COLLAR_BAND_FLAT`/`VISIBLE_FLAT`/`JIELAN_FLAT`/…，默认 4 图的顶层
  线稿 path 也一样）；黑虚线、灰线仍去。衣身内文字全去（`LAYER_NAMES` 的「内襟」「外襟」大字、点位字母、
  尺寸说明）；点位圆圈、V4C 剪口×（`MARK_FLAT`）、100mm 标尺（`SCALE` 及唐圆领那个无 id 标尺组）也去。
  保留：页面标题、底部图例 `LAYER_LEGEND`、说明 `LAYER_NOTES`＋衣身黑实线。
  预览、导出 PNG、导出 SVG 都按此（`core.clean_svg_text`）。
- **Y 边缘线（2026-12-24 用户定）**：古制 V 领 6 个（V1/V1B/V1C/V2/V3/V4B）**不显示 V 口两条实线**
  （FSEAM/CENTER 里的 sw3 两条）；改显示领条内缘的 16 10 虚线，但人不能透视：内襟领条内缘只画到
  与外襟内缘线的交点，外襟内缘线一直到底（外襟压内襟）→ 合起来是 **Y**（`core._v_y_group`）。
  V4 矩领不动。V4C 另把 `NECKCUT_FLAT` 两条灰虚线（原生前片↔续衽的 V 形斜缝）原样保留。
- **中缝/斜缝＝原生前片↔续衽的拼缝（2026-12-24 用户定，按定义算、不看标注文字）**：默认系列有续衽的
  3 个（明制高交领 / 唐圆领 / 竖领浅交襟）用两层多边形的**共享边界**求拼缝 → 黑虚线 `TUYANG_XUREN_SEAM`
  （`core._xuren_seam_d`）；无续衽的直领对襟没有。V4C 用原有 `NECKCUT_FLAT` 灰虚线，不重复画。
- **旋钮**：左栏「旋钮（联动重算分层图）」逐项 = 注册表 `knobs` 中该模式基准真给出的键（同 studio 口径，
  默认值问子程序）。拖动/输入改动后自动调 `layer/*.py`（`HANFU_PARAMS`＋`HANFU_LAYER_OUT`＋`--no-png`）
  重出分层图，并用新参数/派生量重算各布的尺寸、轮廓与布面→页面仿射（`dyn_modes.py`）；改回默认值或点「重置」
  即回原静态分层图。布的图样/颜色状态按布 id 保留。
- **输出**：实时预览 ＋ 导出 PNG（宽 2000 px）＋ 导出 SVG（图片 base64 内嵌，只含标题/图例/说明）。
- **程序形态**：独立轻量 Tkinter 窗口（`tuyang.py`），可 PyInstaller 打包 exe。
- **性能与流畅度（2026-12-21，严格零回归）**：
  - `core.compose`：层蒙版/布轮廓∩层蒙版按分辨率缓存（同一 parsed 的 LRU 3 档）；每层只在其外接框 tile 上合成；
    每块布的图片只 transform 到蒙版外接框，非当前布的投影按状态签名缓存；overlay 按 parsed 内存缓存。
    预览热合成约 20ms（旧 200ms），拖动临时帧约 25ms 且不再触发 Edge 渲染卡顿。
  - overlay（标题/图例/说明）后台线程用 Edge 渲精确分辨率（锁串行）：模式切换/旋钮重算先出即时帧，
    渲完主线程自动补精确帧；最终帧与同步渲染逐像素一致。拖动临时帧优先复用更大缓存缩图。
  - 旋钮重算（build＋layer 子进程）放后台线程，界面不冻结；同值结果缓存；快速连改排队取最新；过期结果丢弃；
    失败弹窗并回滚到已应用值。默认系列 `--dump-params` 结果按项目文件 mtime/大小做磁盘缓存。
  - **不弹命令行窗**：tuyang.exe 是 `--windowed` 窗口程序；它起的全部子进程（knobs 的 build/layer/probe python、
    core 的 Edge 无头）在 Windows 上统一加 `CREATE_NO_WINDOW` + `STARTUPINFO(wShowWindow=SW_HIDE)`，
    改旋钮 / 切默认版型 / overlay 后台渲染都不会闪黑框。
  - 回归：`--selftest-knobs` 的 24 张 PNG 与优化前逐字节一致；12 个默认导出 SVG 哈希一致。
  - **第二轮零回归算法优化（2026-12-22）**：
    - 层蒙版缓存裁切后的 `(bbox, L)`，bbox 同帧复用；不再每帧 `getbbox()`／`crop(lbb)`。
    - 布轮廓投影改为**局部 bbox 光栅化**（`occ_mask_crop`），布∩层蒙版直接缓存裁切结果；
      层蒙版也只留裁切结果。V4C 预览档 L 蒙版缓存约 5.1MB→0.66MB，新分辨率重建 18ms→6.1ms。
    - overlay 只在**非白 y 条带**上 `multiply`（全白行乘 255 恒等），逐像素等价；条带按 overlay 图缓存在 `img.info`。
    - 画布吸管不再每次 `convert("RGB")` 拷贝（`_cur_pil` 本就是 RGB）。
    - 实测（V4C / V1 / 明制高交领 预览档）：热合成 16.8/15.4/23.8ms → **6.6/5.8/8.7ms**；拖动临时帧 7.3/7.3/11.8ms → **3.2/3.5/5.5ms**。
    - 回归：24 张 selftest PNG（默认＋旋钮）逐字节一致；12 个默认导出 SVG＋36 个多尺度 compose 哈希一致；496 组蒙版逐像素等价检查全过。
  - **第三轮：脏区增量（2026-12-24，向 O(1) 走）**：
    - 以前改一块布/拖动一帧都整页 `compose`：每层重建 tile、所有布重贴、overlay 整页乘、PhotoImage 整张重建。
    - core：`compose_region(..., box)` 只重算 box∩层 bbox 的 tile，只碰该层与 box 相交的 occurrence（同层序/同布序/同蒙版，与整页 `compose` 逐字节一致）；
      `cloth_dirty_box`＝该布 occurrence 的「布轮廓∩层蒙版」bbox 并集（只由几何决定，移/转/缩/换图/清除同一块）；
      `_mode_index` 把每帧 层×布×occ 扫描换成 layer→occ 索引；`_combo_mask`/`_paint_for`/`_ensure_layer_mask` 是整页与脏区共用的蒙版/投影缓存。
    - GUI：`_compose` 记下当前帧的 parsed/mode/scale/overlay 口径（exact/reuse/none）；`set_color`/`set_image`/重置朝向/清除走
      `_update_regions` → `compose_region` → `_cur_pil.paste` → Tk photo `copy` 只贴脏区（同一个 PhotoImage，不再整张重建）；
      拖动/滚轮缩放/右键旋转的 `_recompose_fast` 也先走 `_update_regions`（全分辨率、逐像素一致），不可用时才退回旧 0.62 降档快帧。
    - 实测（1150 宽预览，12 模式中位，含 Tk 重绘；拖一块有图的布 1mm/帧）：旧 0.62 整页快帧 16.5–29.3ms → 脏区增量 2.4–13.8ms（平均 3.8×）；
      V4C 18.1→4.2ms、V1 22.6→5.2ms、明制高交领 24.8→11.0ms、唐圆领 28.9→7.3ms、直领对襟 24.8→13.8ms（最大布 14.5% 页面积）。
      成本 ∝ 脏区面积 × 相交层/布；不再随整页面积、布数×层数增长。
    - 回归：`--selftest` 新增脏区自检（12 模式每块布 bbox＋改一块图布后再验）全过，`compose_region` 与整页 `compose` 逐字节一致；
      重跑 `--selftest-knobs` 后 48 个产物里 40 个与旧基线同哈希，8 个差异已用旧 compose 逐字节对照，系上一轮 seam 后 knob 未重跑（明制/唐 knob）＋ 13:26 竖领层图改动（竖领默认＋knob），非本轮引入。

## 文件

| 文件 | 作用 |
|---|---|
| `tuyang.py` | Tkinter GUI（旋钮区可滚动＋选色面板/吸色器＋按经纬重置朝向按钮）＋ `--selftest` / `--selftest-knobs` 无界面自检 |
| `core.py` | 分层图 SVG 解析、显示口径过滤、按经纬的图片默认朝向（`default_placement`/`warp_top_dir`）、布面→页面合成（Pillow）、SVG/PNG 导出（含 flip）、Edge 无头渲染 |
| `modes.py` | 版型→默认布清单 ＋ 默认布面仿射映射 |
| `knobs.py` | 读注册表旋钮/默认值；调 layer 脚本按旋钮重算分层图（子进程用仓内 runtime） |
| `dyn_modes.py` | 按重算后的分层图与新参数重算布：w/h/outline 与 occurrences 仿射 |
| `out/` | 导出/自检输出（`_selftest_*.png`＝默认态；`_selftest_*_knob.png`＝旋钮联动样张） |

## 跑

用带 Tk＋Pillow＋PyInstaller 的 Python 3.12 解释器（本机即 DSH 的 tk runtime）：

```powershell
& <tk-python> tuyang\tuyang.py                 # GUI
& <tk-python> tuyang\tuyang.py --selftest        # 自检：12 模式默认态合成＋导出到 tuyang/out/
& <tk-python> tuyang\tuyang.py --selftest-knobs  # 另加：12 模式各一组旋钮 → 重算分层图＋重算布落位＋导出
& <tk-python> tuyang\build_exe.py                # 打 exe → tuyang\dist\tuyang.exe
```

渲染 PNG 的线稿 overlay / 标题图例用 Edge 无头（同 `hanfu-shenyi/pattern/preview.py`），结果缓存在系统临时目录 `tuyang_cache/`
（缓存键带 overlay 内容 hash，旋钮重算后自动刷新）。

## 已接版型（全部 12 张分层图）

| 版型 | 布清单（按 pieces 的 component 逐块；qty=2 拆块） | 状态 |
|---|---|---|
| **V1** | 内侧布·左/右、领条 | ✅ |
| **V1B** | 内侧布·左/右、外侧布·左/右、领条 | ✅ |
| **V1C** | 内侧布·左/右、外侧布·左/右、接襕、领条 | ✅ |
| **V2** | 上衣（中段·对折）、裳（左右折）、领条 | ✅ |
| **V3** | 上衣（中段·对折）、裳（左右折）、领条 | ✅ |
| **V4** | 内侧布·左/右、外侧布·左/右、领条 | ✅ |
| **V4B** | 暂同 V2（分层图是 V2 副本） | ✅ |
| **V4C** | 内侧布·左/右、外侧布·左/右、领条、接襕、续衽·内/外 | ✅ |
| **明制高交领** | 衣身·右半/左半、续衽（中缝左）、内襟续衽（镜像）、领缘条 | ✅ |
| **唐圆领** | 衣身·右半/左半、领条、前片续衽·1/2 | ✅ |
| **直领对襟** | 衣身·右半/左半、领条 | ✅ |
| **竖领浅交襟** | 衣身·右半/左半、领条、门襟缘边·内/外、续衽·外/内 | ✅ |

> banbi / jiexiu 是早期产物，不列入范围。全部 12 个由 `tuyang.py --selftest`（默认态）与
> `--selftest-knobs`（各一组旋钮联动）跑通（`out/_selftest_<slug>.png`、`out/_selftest_<slug>_knob.png`）。
> 落位口径：照 V1 做法——对折片前半→前片层 / 后半镜像→`back` 层；领条→三档领带；接襕/续衽/裳/上衣等按层区域 bbox 或仿射落位，层多边形只做裁剪遮挡，不推导复杂几何。
> 旋钮联动后：古制按参数/派生量重算（V1/V1B/V1C/V2/V3/V4/V4B/V4C 各有同一套公式，除 V4C 领条/接襕取重算后层子路径外接框）；
> 默认 4 个衣身布随层半宽/衣长重算，续衽/领条/门襟缘边随各自所属层（子）路径外接框重算。

## 数据结构（modes.py）

- 布：`{id, name, w, h, outline, occurrences:[{layer, affine}]}`
  - `outline`：毛样外轮廓（布面 local mm，`u` 横、`v` 沿经向向下）；
  - `affine = (a,b,c,d,e,f)`：`px = a*u + b*v + e ; py = c*u + d*v + f`（布面 → 分层图页面 mm）；
  - `layer`：`layer` 图里 `LAYER_<KEY>` 的小写 key（`back` / `collar_back` / `inner` / `collar_inner` / `outer` / `collar_outer` …）。
- 状态（GUI 内）：每块布 `{color, img, cu, cv, wmm, hmm, rot, flip}`——图片在布面 mm 里的中心/尺寸/旋转/翻转，
  默认 `default_placement(cloth, img)`＝按经纬朝向＋等比 cover 布面毛样 bbox（返回 `cu,cv,wmm,hmm,rot,flip`）。
  布定义另带 `warp`（`u`/`v`，经向轴）。
- 合成：层序 bottom→top；每层先铺原层色，再按布把图/色用「布轮廓投影 ∩ 层多边形」蒙版盖上，
  最后乘 overlay（标题/图例/说明＋衣身黑实线；文字仍去）。
