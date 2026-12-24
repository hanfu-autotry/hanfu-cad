# 分层图（layer/）

旧 `_layer/` 已改名为 `layer/`（2026-12-18 用户指令：标题的下划线删掉）；
原 11 张旧分层图全部移到 `layer/旧版备份/` 作参考（旧 V4C 还是旧几何/旧称「裳」）。
`layer/` 现在有全部 **古制 8 个模式** ＋ **默认系列 4 个**（明制高交领、唐圆领、直领对襟、试验竖领浅交襟）的 studio 联动分层图；banbi、jiexiu 按用户 2026-12-19 指示不管不做。

**2026-12-18 已接 studio（全部古制）**：所有 cut=古制 的号型都在 registry 声明 `layer.sizes`：shenyi→V2、shenyiv3→V3、shenyiv4→V4/V4B/V4C、zhiling→V1、zhilingv1b→V1B、zhilingv1c→V1C。V4C 仍用 `layer/make_v4c_layer.py`；其余 7 个走 `layer/make_guzhi_layer.py`（`shenyiv4.layer.scripts` 按号型挑脚本）。`Ctrl+4`/「分层图」；`adapters.layer_svg()` 传 `HANFU_PARAMS`+`HANFU_LAYER_OUT`+`HANFU_LAYER_SIZE`，旋钮一动就清缓存重算。studio 里返回**彩色** SVG（不走 lineart_svg）；当前是只读视图。

**合法性以主图为准（2026-12-18 用户定）**：分层图不再用 shapely `is_valid` 另设硬门槛；平铺/净版/含缝份能出，分层图就同形出。高 `COLLAR_W`/窄 `NECK_W` 时复刻的 `collar_top` 可能被 shapely 判自交，也照样按原坐标画。

**studio 渲染坑（2026-12-18 修）**：studio 的 `SvgView` 不解析 `<g transform>`，曾导致 V4C 分层图只剩标题和图例、主图空白。现层图不使用组平移：平铺块保持 `build_v4c` 的原坐标，标题/图例/注释也搬到同一坐标系，SVG 用 `viewBox="0 {shift} 3400 {view_h}"` 取景（`hanfu-shenyi/pattern/preview.py` 同步支持非零 viewBox 原点）。以后做分层图也别依赖组 transform。

## 文件

| 文件 | 作用 |
|---|---|
| `layerlib.py` | 通用分层图标注内核（`LayerPaint`、`fills_svg`、`legend_svg`、`path_d`） |
| `make_v4c_layer.py` | 古制 V4C 的层几何 + 合成脚本（第一个样板） |
| `make_guzhi_layer.py` | 古制 V1/V1B/V1C/V2/V3/V4/V4B 的层几何 + 合成；V4B 暂行按 V2 模板 |
| `default_layers.py` | 默认系列共用包装：注入层色、画布扩高、层名/图例/说明、PNG 输出 |
| `make_minggaojiaoling_layer.py` | 明制高交领：后片/内襟/外襟三层（续衽随襟） |
| `make_tangyuanling_layer.py` | 唐圆领：后片/内襟/外襟三层（续衽、领带随襟） |
| `make_zhilingduijin_layer.py` | 直领对襟：后片/内襟/外襟三层（无续衽） |
| `make_shiyanshuling_layer.py` | 竖领浅交襟：后片/内襟/外襟三层（续衽/门襟缘边随襟） |
| `深衣_V4C_分层图.svg` / `.png` | 新分层图（缺省 1720 px 宽） |
| `旧版备份/` | 旧 11 张 PNG（不删） |

## 通用算法（标注，不是再裁一次）

用户口径：**基础就是成衣平铺图，没有进一步裁剪；主要靠标注。**

1. 用 `build_v4c.py`（与 studio 同一默认 fixture，可 `--params` 覆盖）现算：拿 ⑤ 成衣平铺的线稿块 + `resolved` + `canvas`。
2. 各版型给**有序的层 spec**：`LayerPaint(key, name, color, [shapely polygons…])`，顺序＝从底到顶。
3. `layerlib.fills_svg` 只按顺序把**整片层色**铺在底层（后画覆盖先画；**不做布尔差集**，上层自然盖住下层）。
4. 原样把成衣平铺线稿叠回层色之上（外实内虚/淡虚线仍在），再加层名、色块图例、裁片映射文字。
5. `preview.py` 渲染 PNG；SVG 保留。

这样「几何一动/旋钮一动」仍能重算；版型间只换 layer spec（默认系列按各自旧图/裁片口径单独实现，见下）。

## 古制 V4C 的层（2026-12-18 第二版：领子三档绿＋续衽深色）

层序（下→上）：
**后片（灰）→ 后领梯形（最深绿，随后片最底）→ 内襟原生（浅蓝）→ 内襟续衽（深蓝）→ 内襟领带（较深绿）→ 外襟原生（浅红）→ 外襟续衽（深红）→ 外襟领带（浅绿）**。
上层盖住下层；看到的色＝覆盖后的可见色。

- **后片** = 对折后的后半整片（`flat_poly`）＋ 接襕整条（`-W..W`）。最底，只在 V 口等被前片让出的地方露出（灰 `#c3c2bf`）。
- **内襟原生** = 左前片（按 O–P′ 线切出的左半）＋ 接襕内襟段（H′ 一侧到左摆）；浅蓝 `#acc5df`。
- **外襟原生** = 右前片（按 O–P 线切出的右半）＋ 接襕外襟段（H 一侧到右摆）；浅红 `#e3b8ac`。
- **续衽（有续衽时填较深同色）**：内襟续衽 `O-H′-P′`＝较深蓝 `#5c8fbc`（随内襟，被外襟压）；外襟续衽 `O-H-P`＝较深红 `#b75b50`（随外襟）。接襕仍随襟的浅色，不加深。
- **领子＝浅/较深/最深三档绿，各领带依附所在襟的层，不是全局最上层**：
  - 外襟领带（含外襟边 H→P 的闭合领带块）＝**浅绿** `#cfe5b5`，随外襟层（压内襟）；
  - 内襟领带（镜像，含 H′→P′）＝**较深绿** `#93c17d`，随内襟层（被外襟压）；
  - 后领梯形 `A–B–H–F`＝**最深绿** `#4f7f5c`，随后片放最底；
  - 三块来自 AF、BH 补齐后的领条带（`v4c_collar_parts()`），合计=原领条带并集。
- `BODY_W<500` 时按 `bodywide.flat_cmds` 的收窄＋圆角轮廓重新切左/右前片；左右分界分别是 O–P′ / O–P，两线之间的 V 口留给最底的后片露出。

## 其它 7 个古制模式（2026-12-18，统一 V4C 口径）

用户定：**所有都是有领条的；统一 V4C 口径**（有续衽就分深色、有领条就做三档绿并随襟）；V1C 没旧 layer 图，按 V1B 同法自行推。旧 11 张图仅作「后片/内襟/外襟、开口在哪」的参照，不照抄旧的「领条不算层」。

| 模式 | 底图脚本 | 新分层 SVG / PNG |
|---|---|---|
| V1 | build.py | 深衣_V1_分层图 |
| V1B | build_v1b.py | 深衣_V1B_分层图 |
| V1C | build_v1c.py | 深衣_V1C_分层图 |
| V2 | build_shenyi.py | 深衣_V2_分层图 |
| V3 | build_v3.py | 深衣_V3_分层图 |
| V4 | build_v4.py（ec；2026-12-20 起 V1B 四块布双长基底，无裳） | 深衣_V4_分层图 |
| V4B | build_v4b.py（2026-12-19 暂行：build_shenyi.py 独立副本） | 深衣_V4B_分层图 |
| V4C | build_v4c.py | 深衣_V4C_分层图（原 make_v4c_layer.py） |

共用的层序（下→上，实际有几层出几层）：
**后片 → 后领梯形（最深绿）→ 内襟原生 → [内襟续衽（深蓝）] → 内襟领带（较深绿）→ 外襟原生 → [外襟续衽（深红）] → 外襟领带（浅绿）**。
2026-12-19 起 **V4B 暂行＝深衣 V2 的独立副本**：注册仍是 `shenyiv4/V4B`，脚本 `pattern/build_v4b.py` 整体拷贝 `build_shenyi.py`（V4B fixture 也取 V2 的 624/1872/6幅），故 V4B 现在是六层、无续衽；等另一位 agent 重构后再换回。所以本批除 V4C 外都不出续衽深色层（只有 V4C 有 inner/outer_xuren）。所有 7 个都有领条三档绿：领带随所在襟的层（外压内），后领梯形随后片放最底。V4（矩领 EC）的领带几何复刻 build_v4 的 `_BANDS` 左/右带＋`_SHOULDER` 顶梯形，新领口 PP′D′D 从前襟层挖空让后片露出。
## 平铺线型统一（2026-12-19 用户定）

按 **V4C 可见边原则**改各 build 的平铺块：黑色线稿，外实线、内虚线。
- V1/V1B/V1C/V2/V3（V4B＝V2 副本同步）：FLAT 外轮廓＋领片顶部梯形/三角＋两条襟缘弦／V 口（P→O、P′→O）实线；拼幅缝、中缝、领条内缘（含 V1C 沿接襕延长段）、V1C 接襕前中 O→O′ 虚线。V1C 点位圆圈/字母由红改黑。
- V4（ec）：外轮廓实线；拼幅缝、中缝黑虚线；矩形领口 P→D／P′→D′／D→D′ 是被领带压住的内部线→黑虚线；领带可见带边实线，肩段隐藏线虚线；删旧红/绿颜色。
- V4C 原样：只它保留淡灰短虚线 V 口（有续衽特例）；其余无续衽，V 口＝襟缘用黑实线。
- V1C 分层坐标：build 的 FLAT_H=480 是 y 锚点（y=0→flat_top+480），接襕 345 是 y<0 向下延长；make_guzhi_layer.py 把锚点(_flat_height)和总高(_flat_extent=825)分开，层色/图例不再错位。

- V1/V1B/V3：左右前片按 P′→O / P→O 的 V 口一分为二，V 口留白露后片；V1C 还有下方接襕，左右各随内/外襟（不分深色），V 口＋中缝下部切开，领条内缘沿接襕端边延长 JL_H 后转竖直到新下摆。
- V2：V 弦止于腰线 O，腰线以下中缝竖直；内/外襟在腰线以下各含半边下裳。
- V1/V1B/V1C/V4 的平铺轮廓要走 bodywide.flat_cmds（BODY_W 收窄＋圆角）24 段采样；V1C 拼上 JL_H 高的接襕矩形。（2026-12-20 V1 去掉外侧布、加 SLEEVE_W＋BODY_W；V4 改 V1B 四块布双长基底、无裳，也并入这一口径。V4 的 EC 矩领层几何保持 `_v4_ec_collar` 原样，前中开口仍留。）
- 颜色、lineart `viewBox` y0 取景、图例/说明/（除 V1C 外的）大号「内襟」「外襟」层名，和 V4C 同源。V1C 的 build 在接襕上方有原说明文字，层名会撞字，所以 V1C 不放大号层名（图例里有）。


## 默认系列 4 个（2026-12-19）

用户定：**banbi、jiexiu 不管不做**；只做明制高交领、唐圆领、直领对襟、试验竖领浅交襟。
2026-12-19 用户修正：默认4版的三层底色沿用旧图（后片灰／内襟浅蓝／外襟浅红），但**领条、门襟缘边统一为 V4C 的绿色三档分层，续衽统一为深色**：
**后片（灰）→ 后领段（最深绿）→ 内襟原生（浅蓝）→ [内襟续衽（较深蓝）] → 内襟领条/门襟缘边（较深绿）→ 外襟原生（浅红）→ [外襟续衽（较深红）] → 外襟领条/门襟缘边（浅绿）**；上层盖住下层。领条/缘边随所在襟色、不算独立裁片层；续衽随襟但用深色。

| 模式 | 分层脚本 | 层几何口径 |
|---|---|---|
| 明制高交领 | `make_minggaojiaoling_layer.py` | `back_full = 后片右半∪镜像`；`inner = nei`、`inner_xuren = nei_xur`、`outer = front`、`outer_xuren = xur`。领缘条按 2026-12-19 用户口径分三块：**外领＝A′A–P→Pu（+Pu→A′）**（浅绿）、**后领＝Pu–P–P_L 三角**（最深绿）、**内领＝镜像外领 P_L–Pu–A′_R–A_R**（较深绿）。必须补 Pu–P、Pu–P_L 两条边；旧版按 y=L 切是错的。 |
| 唐圆领 | `make_tangyuanling_layer.py` | 前片/续衽拆开：内襟原生＋镜像续衽；领带取 `full_collar_data` 三段（①外浅绿／②后领最深绿／③内较深绿；①③平面重合，内先外后）。back=整片。 |
| 直领对襟 | `make_zhilingduijin_layer.py` | 整片轮廓＝后片整片；按 V 口弦 Q→P/P′ 切右半→外襟、左半→内襟，V 开口露后片灰；无续衽。领条五块：右前襟带＋右三角→外浅绿，左前襟带＋左三角→内较深绿，后片梯形→最深绿。 |
| 竖领浅交襟 | `make_shiyanshuling_layer.py` | 后片整片灰；右前片＝右半外轮廓减右半新领口碗形；续衽外深红(x<0)／内深蓝(镜像)，`XUR=0/JY=0` 时自动无续衽。领条填色三块 **2026-12-24 用户修正（只改填色，不动 geo/flat_only 线条）**：后片领条最深绿＝`B–G–F–C`（不变）；内襟领条较深绿＝`A→左领口弧→B→C→E→A`（末端 `E→A`）；外襟领条浅绿＝`A→右领口弧→G→F→D→A`（末端 `D→A`）；即两块前领条的内侧端点 D/E 对调，两块会相交压叠，上层顺序仍为内襟→外襟。两条门襟缘边随襟：内襟较深绿、外襟浅绿；其他色块不动。 |

**默认平铺线型也从源头统一为黑色线稿、外实线内虚线**（用户 2026-12-19 选）：
- `ming-gaojiaoling/pattern/flat.py`：去掉旧灰蓝/红点颜色；后片、内襟、内襟续衽黑虚线，外襟/外露边由 union 边黑实线盖回；领缘条黑实线；A/A′ 点位黑。
- `tang-yuanling/pattern/step5.py`：去掉彩色诊断标注和淡填充，重画为净版线稿：外襟/外露轮廓/领带黑实线，内襟镜像/后片/被遮线/中缝黑虚线。
- `hanfu-zhidui/pattern/flat.py`：外轮廓/襟边/领条已黑实线，中缝黑虚线；布纹辅助线由灰改黑虚线。
- `shiyan-shuling/pattern/flat_only.py`：整件黑色线稿；中缝由灰改黑虚线；外轮廓/襟缘/领圈/门襟缘边界实线。

**古制穿法说明恢复（2026-12-19）**：
- 用户要求读取 `旧版备份/` 旧图原文补回：V1/V1B/V2/V3/V4/V4C 以及 V4B 旧注已写入 `make_guzhi_layer.py::WEAR` / `make_v4c_layer.py::notes`。
- V4B 现已暂行＝V2 独立副本（无续衽），其原图 arc_po 交领穿法句作废；按用户定用 V2 口径“平铺对襟、交襟闭合；本项目无系带纽扣”。
- V1C 无旧图，按 V1/V1B 同款的“平铺＝对襟、交襟不是裁法”拟写；保留“实物应有、本项目未配”等原注。
## 命令

```powershell
& hanfu-studio\dist\runtime\python.exe layer\make_v4c_layer.py
& hanfu-studio\dist\runtime\python.exe layer\make_guzhi_layer.py --mode V2
# 模式：V1/V1B/V1C/V2/V3/V4/V4B；studio 内调用时用环境变量 HANFU_LAYER_SIZE
& hanfu-studio\dist\runtime\python.exe layer\make_v4c_layer.py --params '{"BODY_W":400}' --out layer\深衣_V4C_分层图_B400
```

输出默认覆盖 `layer/深衣_V4C_分层图.svg` / `.png`；旧版在同名 `旧版备份/` 下。

默认系列：
```powershell
& hanfu-studio\dist\runtime\python.exe layer\make_minggaojiaoling_layer.py
& hanfu-studio\dist\runtime\python.exe layer\make_tangyuanling_layer.py
& hanfu-studio\dist\runtime\python.exe layer\make_zhilingduijin_layer.py
& hanfu-studio\dist\runtime\python.exe layer\make_shiyanshuling_layer.py
```
分别输出 `layer/明制高交领_分层图`、`唐圆领_分层图`、`直领对襟_分层图`、`竖领浅交襟_分层图` 的 `.svg/.png`。