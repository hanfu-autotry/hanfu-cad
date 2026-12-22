# hanfu-studio · 版型工作台（框架层）

**这里没有几何。** 它是壳：选型 → 参数 → 预览 → 排料 → 导出，出图一律调用各项目**已有的**
`pattern/*.py`。几何知识留在版型自己的程序里。

---

## 1 口径

裁法只有两种，名字固定为 **默认** 与 **古制**（旧文档里的"分裁/通裁"已全部改名）：

| | **默认** | **古制** |
|---|---|---|
| 版型是什么 | 一组裁片，每片一条闭合轮廓 | 一块布 ＋ 折叠序列（段 / 折线 / 剪口） |
| DXF | 每片一条轮廓 | **整衣一片**连续闭合外轮廓，折线剪口另设图层 |
| 图纸 | 裁片图（各片排开标尺寸） | 顺序图（材料→对折→剪开→压领→平铺） |
| 参数 | 号型 / 基准档 / 放量 ＋ 旋钮（在推导值上覆写） | 夹具 ＋ 旋钮 |
| 组件库里是 | **裁片**（piece） | **区块**（block，无独立裁片） |

两套底层逻辑不同，**不硬合并**：壳只认「脚本 ＋ 参数 ＋ 产物」。
选型树按 **项目 → 口径 → 版型** 分组。

### 三条父子契约

1. `kind=make`：`--sex {sex} --size {size} --out {out}`，可加 `--params <json>` / `--dump-params`；
2. `kind=params`：`HANFU_PARAMS` ＋ `HANFU_OUT` 环境变量；
3. 子程序回传 `<产物>.pieces.json`（轮廓 / 布纹 / 刀口 / 片名 / box），父程序据此排料与出 DXF。

### 裁片图统一出图口径

`sheet.write_sheet()`（唯一实现在仓库根 `hanfu-kit/pattern_kit.py`，默认口径各项目 `pattern/sheet.py` 是垫片）：自动排版、
图层固定 `OUTLINE / NOTCH / MARK / AUX_PATH / GRAIN / DIM / LABEL / BLOCK / SCALE`、
带图签与 100mm 标尺。**不要手搓 polygon + 填充**（老版型陆续改成这套）。

---

## 2 四个核心功能（＝四层结构）

> **名称说明**：② 叫「图形化编剧参数**子程序**」，这个"子程序"指**本软件内部的功能模块**
> （负责把参数编成命令行）；与"版型子程序"（`hanfu-cad` 这些目录）**不是一回事**，不改名。

| 层 | 做什么 | 在哪 |
|---|---|---|
| ① 极简 SVG 预览 | **矢量**直画到 Canvas（不转 PNG）：滚轮缩放、拖拽平移、图层开关、点选组件高亮 | `svgview.py` |
| ② 图形化编剧参数子程序 | 参数滑杆＋数值框，改完即时重绘；旋钮统一走 `--params` 覆写到子程序推导值上，可一键重置 | `studio.py` 参数区 ＋ `adapters._args` |
| ③ 选型编辑组件库 | 版型树 → 号型 → 组件树（裁片/区块），点组件＝预览里高亮 | `studio.py` 左栏 ＋ `library/` |
| ④ 图形化父程序 | 顶栏「逆向 / 许愿 → 接口文件」「一键生成」，承载状态并交接给 harness（**通用全能**：逆向 / 复制 / 改动 / 增删查改 / 实验新版型 / 快速出图） | `studio.py` 顶栏 ＋ `adapters.py` |

**父程序的产出物是"程序"，不是图纸**（通用全能：输入不限，出口只有可下厂图纸）：
实物 / 官图 / 手绘 / 号型表 → 量图 → 版型程序；
一句话需求 → 判级（参数级 / 结构级 / 裁法级）→ 改夹具 / 派生程序 / 新谱系根；
已有版型 → 复制 / 改动 / 增删查改 → 新版型或新图。
判定与派生由 harness（AI 会话）执行，软件只承载状态、导出接口文件。
接口文件里的 `job` / `result` 两个顶层字段＝最小闭环契约，见根目录 `L1_CONTRACT.md`。

---

## 3 选型与参数

- 树：`项目（N）→ 口径（N）→ 版型 → 模式`。点模式节点＝直接切到那一档。
- **号型**：`kind=make` 按 `sex × size` 取；**模式**：make 档为说明性（如「本案」），
  params 档的模式就是夹具 id（V1/V2/V3）。
- **旋钮**：`patterns.json` 的 `knobs`，值域/步长/单位都在里面。滑杆基准由
  `adapters.probe_params()` 调子程序 `--dump-params` **现问**，父程序不另存尺码表。
- 改号型/模式/参数只重绘几何，**手工摆放保留**；切版型才清空布局。

---

## 4 预览与手工排料（只改摆放，不碰几何）

- **移动**：点中裁片拖动，轮廓与邻近的缝线/刀口/尺寸/文字一起走；空白处拖动＝平移画布。
- **新建 / 复制粘贴**：组件库下方「新建」输入 `宽×高`；`Ctrl+C / Ctrl+V` 副本偏移 40mm。
- **重置**：清掉所有移动、新建、复制。
- **归属**：SVG 里 `<片名>_ot` 是锚，其它层按最近裁片框归组；`BLOCK / SCALE` 与标题栏不动。
- **缝份**：净版 / 5 / 10 / 15 mm，用 shapely 做闭合轮廓外偏移（尖角斜接）。
- **导出排料**：「导出排料」→ `out/排料_<版型>_<号型>_<时间>/手工排料_*.dxf`；
  图层 `CUT_裁剪 / GRAIN_布纹 / NOTCH_刀口 / TEXT_文字 / DIM_标注`，选缝份时另有 `NET_净样`。
- **布局工程**：「保存 / 打开布局」→ `out/layouts/*.layout.json`，记录版型、号型、模式、参数、
  缝份、每个组件位移、新建/复制组件（含真实裁片定义）与图层可见性；打开时先恢复上下文再渲染。
- **边界**：排料 DXF 是"按当前版型程序几何排料"，不会把移动/新增写回版型程序的几何。
- **导出产物**：写 `out/exports/<版型>_<号型>/`，含子程序产物 ＋ 手工布局 SVG/PNG ＋ 排料 DXF。

---

### 4.1 视图模式（净版 / 含缝份 / 平铺线稿）

预览上方「视图」一排按钮，切的是**同一套参数**的不同画法；旋钮一动，当前视图跟着重算：

| 视图 | 怎么来 | 适用 |
|---|---|---|
| **含缝份** | 主裁片图全显：毛样实线（OUTLINE）＋ 净样蓝虚线（NET） | 全部版型 |
| **净版** | 只留净样层（NET；古制按 `NET*` 前缀），并把净样画成**黑色实线**；毛样层（OUTLINE / `CUT*`）隐藏 | 有独立净样线的版型；没有就提示"净版＝轮廓" |
| **平铺线稿** | 成衣态线稿，按注册表 `spec["flat"]` 取（见下） | ming / jiexiu / tang / zhidui / shiyan；其余置灰 |
| **分层图** | 古制 V4C 已接：注册表 `shenyiv4.layer` → `layer/make_v4c_layer.py`（按当前参数现算，**随旋钮联动**；彩色层色，不压黑白；只读视图） | **仅 `shenyiv4` 的 V4C**（V4/V4B 暂无） |

`spec["flat"]` 两种来源：

- `{"from_build": "平铺线稿"}` —— 主脚本同一次出图里顺带写的 SVG（ming），直接复用，零额外进程；
- `{"script": "pattern/flat.py", "argstyle": "--sex {sex} --size {size}"}` —— 项目自己的 flat / assembly 脚本。
  父程序把它当子进程跑，传三样东西：
  1. `HANFU_PARAMS`：**当前号型/基准/放量的完整参数表 ＋ 界面旋钮覆盖值**（所以平铺图也吃旋钮）；
  2. `HANFU_FLAT_OUT`：平铺 SVG 的目标路径；`HANFU_FLAT_DIR`：中间产物目录（shiyan 这类顺带出图的）；
  3. `HANFU_ASM_OUT` / `HANFU_ASM_TMP`：jiexiu assembly 专用，避免它再自建临时目录。

**黑白口径**：studio 显示与「导出产物」里的 SVG 一律压成白底纯墨——描边统一 `#1a1a1a`、非白填充去掉、线型（虚线/点线）保留；子程序单独运行时仍保留自己的配色。净版视图在此之上把净样层改成黑实线。

**边界**：平铺线稿是**只读视图**——不参与排料、不能保存布局工程、不能导出排料 DXF；要排料先切回「含缝份 / 净版」。

**分层图（2026-12-18 接入；同日推广到全部古制）**：
- 注册表：shenyi→V2、shenyiv3→V3、shenyiv4→V4/V4B/V4C、zhiling→V1、zhilingv1b→V1B、zhilingv1c→V1C 都声明 `layer.sizes`。V4C 用 `layer/make_v4c_layer.py`；其余 7 个用 `layer/make_guzhi_layer.py`；`shenyiv4.layer.scripts` 按号型选脚本（V4/V4B→guzhi，V4C→v4c）。 V4B 2026-12-19 暂行：shenyiv4.run.scripts.V4B=pattern/build_v4b.py（build_shenyi.py 的独立副本，fixture 同 V2），六层、无续衽，等另一 agent 重构。
- `adapters.layer_svg()` 把 `HANFU_PARAMS`（probe_params＋界面 overrides）、`HANFU_LAYER_OUT` 和 `HANFU_LAYER_SIZE` 交给对应 layer 脚本（V4C 走 make_v4c_layer.py，其余走 make_guzhi_layer.py --no-png ／ HANFU_LAYER_SIZE）；脚本内部现调对应 build_* 取得成衣平铺线稿，再按层序铺层色（V4C：8 组含续衽；V4B 暂行=6 组；其余 6 组）（后片→后领梯形→内襟→[内襟续衽深蓝]→内襟领带较深绿→外襟→[外襟续衽深红]→外襟领带浅绿；方括号只 V4C）。
- 旋钮/号型/模式一变，`studio._on_param()` 清 `_layer` 缓存并在 debounce 后 `render()`；`_work()` 里 `want_layer` 再调 `A.layer_svg`，所以拖动滑杆时分层图跟着重算。
- 返回的是**彩色** SVG（不走 `lineart_svg`，否则 layer 的 fill 会被抹掉）；布局里的层清单是 `LAYER_*`（可单独显隐）。
- 只读：和平铺线稿一样不参与排料、不能保存布局工程/导出排料 DXF；`Ctrl+4` 是「分层图」快捷键。
- **SvgView 不解析 `<g transform>`**：layer 图不能靠 transform 平移平铺块；V4C 用 viewBox 的 y0 偏移取景，所有元素都在同一套原坐标里（否则 studio 只显示标题+图例、主图空白）。
- **平铺线型统一（2026-12-19）**：古制各 build 的平铺块已从源头改为黑色线稿、按 V4C 可见边原则：外轮廓、外露襟缘/V口、领片顶边实线；拼幅缝/中缝/领条内缘等内线虚线。V4C 原样（仅它保留有续衽的淡灰 V 口）；V4 矩形领口内部四边虚线、领带可见边实线。V1C 层色坐标锚点已改回 FLAT_H=480（接襕 345 为下方延长），不再整体错位。
- **默认系列分层图（2026-12-19）**：只为明制高交领、唐圆领、直领对襟、竖领浅交襟注册 `layer`（sizes=["本案"]，分别对应 layer/make_minggaojiaoling_layer.py 等 4 个脚本；banbi/jiexiu 按用户定不做）。三段底色沿用旧图（后片灰→内襟浅蓝→外襟浅红）；**2026-12-19 用户修正：领条＋门襟缘边统一 V4C 三档绿（后领段最深绿、内襟段较深绿、外襟段浅绿），续衽统一深色（内襟深蓝、外襟深红）**，都随所在襟、不算独立裁片层。脚本先取对应成衣平铺净版线稿（black/outer solid/inner dashed）再在底色后注入层色。
- **默认平铺线型统一（2026-12-19）**：改 ming-gaojiaoling/pattern/flat.py、tang-yuanling/pattern/step5.py、hanfu-zhidui/pattern/flat.py、shiyan-shuling/pattern/flat_only.py：黑色线稿、外露轮廓/襟缘/领缘实线、内部/被遮线/中缝虚线；旧彩色辅助标注/填充在新平铺线稿中去掉（蓝/红/绿/橙工艺色不再作线色）。
- **古制穿法说明（2026-12-19 补）**：读取 layer/旧版备份/ 的旧图原文补回 8 张古制分层图（V1/V1B/V2/V3/V4/V4B/V4C，及无旧图的 V1C 按 V1/V1B 拟写）；V4B 暂行＝V2 副本，按用户定改用 V2 口径（平铺对襟、交襟闭合；本项目无系带纽扣），旧 V4B arc_po 穿法句作废。

> 竖领（shiyanshuling）的平铺线稿是**成衣平铺**：后片整片 ＋ 两条前襟边（P₂→J / P₂→J′）＋ 过 J 的外边缘（J→F / J′→F′）＋ 门襟缘边（**每个 P₂–J 只在其衣身外侧**＝离中缝那侧，单层宽由独立旋钮 `PLACKET_W` 控制；内襟/外襟各一条；领口端随 P2 所在弧补长/截去）＋ 两个闭合领环——**① A–D–F–G–A**（G→A 走右前领口弧）、**② C–B–A–E–C**（B→A 走左前领口弧）＋ **③ C–F**（后领上缘）；删掉 C–D / E–F（2026-12-12 用户定）。

> 古制 **V1（2026-12-20 改）**：去掉外侧布，只留**内侧布×2**（每幅 500，通袖 **1000**）；新增旋钮 **`SLEEVE_W` 袖宽**（100–500，默认 313，肩线→袖底＝折后袖口高）与 **`BODY_W` 衣身宽**（250–500，默认 500，袖底以下单侧半宽）；平铺/分层图改用 `bodywide.flat_cmds` 同 V1B 的口径。同日 **V4 ec** 按用户更正改 **V1B 四块布双长** 基底（内侧布×2＋外侧布×2、通袖 2000、无裳；`L_BODY` 770／`JS` 195／`BODY_W` 500），EC 矩领几何不变、前中 x=0 从 DD′ 到摆仍开口；V4 的 `build_v4.py` 自带 pieces（`pieces_post.V4=null`），`whole_dxf` 用 `export_dxf_whole_v4.py`。
> 古制 V1B / V1C / V4C：幅宽固定 500（内外布宽旋钮已移除）；通袖＝4 幅 × 500 ＝ 2000。2026-12-18 新增**衣身宽 `BODY_W`** 旋钮（袖底以下单侧半宽，默认 500、袖底及以上仍 500）：V1B 250–500、V1C 250–500、V4C 300–500（H_X 须在内）；袖底平面以下内侧布外缘收窄、只圆内凹转角（毛样 R=min(30,500−BODY_W)，净样同心 R+10）。联动：V1C 接襕净长＝4×BODY_W（默认 2000）；V4C 裳长＝4×BODY_W＋2|H_X|（默认 2540）、裳高上限仍 500。

## 5 组件库（studio 自有资产）

- 打开「共享库」自动收集**所有已注册项目**的组件：默认口径 → 项目裁片；古制 → 项目区块
  （上衣/裳·前/裳·后/领条 这类功能区块）。
- 目录缓存 `library/_project_catalog.json`，项目脚本 mtime 变化自动失效重建；项目默认组件**不能删**。
- **裁法隔离**：默认只与默认互通，古制只在古制内部互通；跨口径插入会被拒绝。
- **存 / 插**：「存入当前选中组件」→ `library/<id>/`（`component.json` + `versions/1.json` + `thumb.png`）；
  「插入到当前布局」＝**引用实例**（记 `library_id + version + source + kind`），可「断开引用」保留几何快照。
- **不做自动参数适配**：跨版型插入后按当前版型手动调整。
- 接口文件里多一个 `library` 字段，列出当前布局的库引用。

---

## 6 注册版型

左栏「注册版型」→ 填 **项目目录 + 脚本 + 运行方式**（+ 模式/号型或夹具）→「预检」逐条核对：

| 预检项 | 判据 |
|---|---|
| 项目目录 / 脚本存在 | 目录与脚本文件都在 |
| 脚本语法 | `py_compile` 可编译 |
| 运行方式 | `make` 或 `params` |
| argstyle 占位 | 只允许 `{sex} {size} {out} {profile} {ease}` |
| 模式 / 号型 | make：`sexes` 非空且 `sizes[sex]` 非空、argstyle 含 `{out}`；params：模式＝夹具键、号型＝夹具键 |
| id | 未被占用 |

**预检不过不写入**。写入＝`patterns.json` 加一条 `custom: true`（**只登记，不复制源码**）；
`adapters.unregister_pattern()` 可注销，内置版型拒绝注销。注册完立刻能走预览 / 一键生成 / 形制核对。

### 注册表从哪读（2026-11-09 修，别踩回去）

`adapters.registry_file()`：

- **源码运行** → 本目录 `patterns.json`；
- **打包（frozen）** → 从 exe 所在目录**往上找 5 级** `patterns.json`（命中 `<ws>/hanfu-studio/patterns.json`），
  找不到才退回随包 `_MEIPASS` 副本；
- `register / unregister` 同源；打包且只能写到 `_MEIPASS` 时**直接报错**（写进临时目录重启即丢）。

> 曾经的 bug：固定读 `HERE/patterns.json`。打包后 `HERE` 是解包临时目录，读的是**打包那一刻**的旧快照；
> 而 `projects.json` 是实时读的 → 新注册的版型查不到，被 `projects()` 静默过滤 → 项目显示成**空项目**。

---

## 7 项目管理（studio 可写）

- **内置项目**：由 `patterns.json` 按 `project` 字段派生，只读；「另存为」可复制成自建项目（只复制引用）。
- **自建项目**：登记在 `hanfu-studio/projects.json`（运行时状态，**不入库**，含本机路径），
  项目目录内有 `project.json` 清单。可新建（可勾初始版型）/ 重命名 / 更改目录（只改登记路径）/
  添加·移除版型 / 另存为 / 打开目录 / 删除。
- 项目**只组织已注册版型**，不复制/不生成源码；空项目在树里显示「空项目」。
- **删除**：先弹「确认文件」列出目录内全部将被删除的文件与总大小，勾选确认后才删；
  只删带匹配 `project.json` 的目录，受保护路径（workspace 根、`hanfu-studio`、各已注册项目目录）不删。
- 引用其他项目的版型源码不在项目目录里，删项目不动它们。

---

## 8 批量生成 / 一键生成

- **批量**：顶栏「批量生成」或 `python batch_cli.py all`。默认口径＝模式(基准) × 放量 × 号型；
  古制＝每个夹具一套。落到 `out/batch/<版型>/<模式_性别_号型>/`，内含
  `SVG / pieces.json / DXF（古制另含整衣 DXF）/ 尺码表（默认）/ 形制核对/` ＋ 顶层 `批量清单.md`。
- **一键**：`adapters.generate_all()` → 出图 → 落盘全套 → 返回清单。

---

## 9 CAD 协同（SVG / DXF 导入导出）

独立窗口，不改造版型程序，专门和外部 CAD 换图纸。

- **导入**：SVG 按 `<g id="图层">` 读入；DXF 走 `dxf_io.py`（ezdxf 子进程），读
  LWPOLYLINE/POLYLINE/SPLINE/ARC/CIRCLE/ELLIPSE/LINE/TEXT/MTEXT，INSERT 递归展开，
  按 `$INSUNITS` 折 mm，图层/颜色/文字保留，曲线按 0.5mm 采样。
- **修改**：拖拽移动整个图层、复制图层、删除＝删手工副本 / 隐藏原图层；隐藏图层不写出。
- **导出**：SVG 按图层写 `<g id="图层">`；DXF 写 LWPOLYLINE/LINE/CIRCLE/TEXT ＋ 旁挂 `.scene.json`。
- 默认落 `out/interop/`；GUI 进程不 import ezdxf，全交给 `dxf_io.py` 子进程。
- **边界**：第一版是图层级修改，还没有逐点改曲线与圆弧保真回写。

---

## 10 日志与自检

- **日志**：`logs/studio-YYYY-MM-DD.log`（打包后写 `%LOCALAPPDATA%\hanfu-studio\logs`）。
  每次出图/产物/导出/异常一行，脚本失败连 stderr 全文一起记；顶栏「日志」可直接打开。
- **自检**：`python selftest.py [版型id]` 走完所有版型 × 号型 × 产物，结果写进同一份日志。
- **打包版 CLI 自检**（都不开窗）：
  - `--check-library` → `out/library_check.txt`（首行 `OK components=N`）
  - `--check-projects` → `out/projects_check.txt`（首行 `OK projects=N`）
  - `--check-cad <x.dxf>` → `out/cad_check.txt`
  - `--batch <版型id>` → `out/batch/...`

---

## 11 目录

```
hanfu-studio/
  studio.py       tkinter 界面（左选型/号型/组件，中预览，右参数）
  adapters.py     适配层：调脚本出 SVG、注册表、项目、组件库、批量/一键（无几何）
  svgview.py      矢量预览 / 手工排料（移动、新建、复制粘贴）
  layout_dxf.py   排料 DXF 生成（ezdxf；缝份用 shapely，独立子进程）
  dxf_io.py       CAD 协同：DXF ↔ SVG / 场景 JSON（ezdxf 子进程）
  gates.py        形制核对（闸门）
  library/        组件库（每个组件一个目录；_project_catalog.json 是缓存）
  patterns.json   版型注册表（源）
  projects.json   自建项目登记（运行时生成，不入库）
  config.json     解释器与默认版型
  build_exe.py    PyInstaller 打包
  selftest.py / batch_cli.py / shot.py
```

## 12 跑 / 打包

```bash
<python> studio.py            # 需要带 tkinter 的解释器
<python> build_exe.py         # → dist\hanfu-studio.exe（打包后自动备 runtime\）
```

exe 里不带几何，照样调用各项目 `pattern/*.py`，所以项目要留在原位（与 exe 同一仓）。
解释器顺序见 `adapters.python_exe()`：`HANFU_PY` → 随包 `runtime\` → `config.json` → 本机 venv → `sys.executable`。

**构建指纹 / 验收**：`build_exe.py` 成功后会写 `dist/hanfu-studio.build.json`（`SOURCE_FILES` 的 sha256、构建时间、git head），并调用 `stage_runtime()`。**2026-12-18 起 `SOURCE_FILES` 也包含 `patterns.json`（注册表）与 `config.json`**——以前只算 6 个 .py，改了旋钮表推不动指纹，旧 exe 会被误判为一致。另：`dist/patterns.json` 曾残留 12-12 的旧副本，而 frozen 的 `registry_file()` 优先读 exe 旁/上层的 `patterns.json`，于是界面一直显示旧旋钮；该副本现已删除，冻版会读到仓库当前 `hanfu-studio/patterns.json`（找不到才回退到 exe 内嵌的当前副本）。不要再往 `dist/` 放 `patterns.json` 旧副本。重打后从仓库根跑：

```bash
<python> tools/check_studio_build.py   # manifest.source_hash == 当前源码？+ 实际跑 exe --check-handoff 验 job/result
```

exe 落后于源码或被手改会返回 1。另：`<python> studio.py --ui-actions` 打印可自动化动作表（JSON）：

| 快捷键 | 动作 | UI_ACTIONS id |
|---|---|---|
| Ctrl+1 | 含缝份 | view.cut |
| Ctrl+2 | 净版 | view.net |
| Ctrl+3 | 平铺线稿 | view.flat |
| Ctrl+G | 一键生成 | action.generate_all |
| Ctrl+H | 逆向 / 许愿 → 接口文件 | action.handoff |

焦点在输入框时快捷键让给输入框（同 Ctrl+C / Ctrl+V）。

> **重打包的坑**：PyInstaller 覆盖 `dist/hanfu-studio.exe` 时走 `os.remove`，会被沙箱 safe-delete 拦
> （`Some operations were aborted`），且 exe 正在运行时删不掉（可重命名不可删）。
> 做法：先 `mv dist/hanfu-studio.exe dist/_old.exe` 再打包。

## 13 接一个新版型

在 `patterns.json` 加一条（或走界面的「注册版型」）：

```json
{ "id": "...", "label": "...", "cut": "默认|古制",
  "project": "hanfu-xxx", "script": "pattern/make.py",
  "run": { "kind": "make|params", "argstyle": "--sex {sex} --size {size} --out {out}" },
  "sexes": ["—"], "sizes": { "—": ["本案"] },
  "modes": [ { "id": "case", "label": "本案", "note": "..." } ],
  "ease": ["合体"],
  "knobs": [ { "key": "NECK_W", "label": "开领宽", "min": 80, "max": 240, "step": 10, "unit": "mm" } ],
  "flat": { "script": "pattern/flat.py" },      // 可选：平铺线稿来源（from_build 或 script）
  "gates": { "fab_w": 600.0, "max_panels": 4, "min_radius": 10, "invariants": [], "reference": [] },
  "product": "...", "knob_note": "..." }
```

- `kind=make` 走号型；`kind=params` 走夹具 ＋ 旋钮。**两条都不用改脚本**——这是"迁移"而非"重做"的前提。
- `make` 也能挂旋钮：父程序把覆盖值拼成 `--params <json>`，子程序在"号型推导值"上覆写。
- 子程序侧只需要两件事：① 认 `--sex/--size/--out`（或环境变量）；② 回传 `.pieces.json`。
  默认口径照 `ming-gaojiaoling/pattern/make.py` 当模板，出图统一走 `sheet.write_sheet()`。
