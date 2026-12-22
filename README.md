# 汉服 CAD · 单仓（父程序 + 六个子程序 + 一个试验版型）

**通用全能，最适合快速上手的汉服开发工具**：逆向 / 复制 / 改动 / 增删查改 / 实验新版型 / 快速出图都可以；
输入不限（实物照片 / 官图 / 手绘 / 号型表 / 一句话需求 / 已有版型），出口只有一种——可下厂的净版图纸。

一个仓装两样东西：**父程序（壳）**、**子程序（版型程序）**。

| 目录 | 角色 | 一句话 |
|---|---|---|
| **`hanfu-kit/`** | 出图内核 | 裁片图排版 ＋ 缝份的**唯一实现**；默认口径项目的 `pattern/sheet.py` 与各项目的 `pattern/seam.py` 只是垫片 |
| **`hanfu-studio/`** | **父程序** | 图形化版型工作台：选型 / 参数 / 预览 / 手工排料 / 组件库 / 注册 / CAD 协同。**不含几何**，出图一律调子程序的脚本 |
| `hanfu-cad/` | 子程序 | **对穿交半臂**（钱樟墓夹袄，11 码） |
| `hanfu-jiexiu/` | 子程序 | **对穿交接袖**（长袖，女 6 码 / 男 5 码） |
| `hanfu-shenyi/` | 子程序 | **深衣** V2 宽袖 / V3 窄袖 ＋ **原始直领交襟衣** V1 |
| `ming-gaojiaoling/` | 子程序 | **明制高交领**（用户手绘标准图，单号「本案」） |
| `tang-yuanling/` | 子程序 | **唐圆领**（逐步绘图定稿，单号「本案」） |
| `hanfu-zhidui/` | 子程序 | **直领对襟**（以半臂后片为底，照原始直领的口径开领装领，单号「本案」） |
| `shiyan-shuling/` | 试验版型（已注册） | **试验竖领浅交襟**（以厂商基准半臂为底逐步构造；领口＝「O_f 在弦 P₁P₂ 垂直平分线上、半径 r=180」的圆弧；领条＝矩形条 407.2972×60（长＝领口周长，中线对折），照 ming 领缘条算法；门襟缘边＝只包 P₂–J 的矩形条；单号「本案」） |

| **`layer/`** | 视觉资料 | **分层图**（古制 V4C 样板已出 `layer/深衣_V4C_分层图.png`；旧 11 张在 `layer/旧版备份/`）；脚本也在这里 |

## 口径

裁法只有两种，名字就是这两个词：

| 口径 | 版型是什么 | DXF | 图纸 |
|---|---|---|---|
| **默认** | 一组裁片，每片一条闭合轮廓 | 每片一条轮廓 | 裁片图（各片排开标尺寸） |
| **古制** | 一块布 ＋ 折叠序列（段 / 折线 / 剪口） | **整衣一片**连续闭合外轮廓，折线剪口另设图层 | 顺序图（材料 → 对折 → 剪开 → 压领 → 平铺） |

两套底层逻辑不同，**不硬合并**：几何留在各自项目里，壳只认「脚本 ＋ 参数 ＋ 产物」。

已注册版型（`hanfu-studio/patterns.json`，共 12 个）：

| id | 口径 | 项目 | 脚本 | 号型 |
|---|---|---|---|---|
| `banbi` | 默认 | `hanfu-cad` | `pattern/make.py` | 女 XS–2XL ／ 男 S–2XL |
| `jiexiu` | 默认 | `hanfu-jiexiu` | `pattern/make.py` | 女 XS–2XL ／ 男 S–2XL |
| `shenyi` | 古制 | `hanfu-shenyi` | `pattern/build_shenyi.py` | V2 |
| `shenyiv3` | 古制 | `hanfu-shenyi` | `pattern/build_v3.py` | V3 |
| `zhiling` | 古制 | `hanfu-shenyi` | `pattern/build.py` | V1 |
| `zhilingv1b` | 古制 | `hanfu-shenyi` | `pattern/build_v1b.py` | V1B（双长） |
| `zhilingv1c` | 古制 | `hanfu-shenyi` | `pattern/build_v1c.py` | V1C（衣身 480 ＋ 接襕 345） |
| `shenyiv4` | 古制 | `hanfu-shenyi` | `pattern/build_v4.py`（V4C→`pattern/build_v4c.py`） | V4 ／ V4B ／ V4C |
| `minggaojiaoling` | 默认 | `ming-gaojiaoling` | `pattern/make.py` | 本案 |
| `tangyuanling` | 默认 | `tang-yuanling` | `pattern/make.py` | 本案 |
| `zhilingduijin` | 默认 | `hanfu-zhidui` | `pattern/make.py` | 本案 |
| `shiyanshuling` | 默认 | `shiyan-shuling` | `pattern/make.py` | 本案（试验） |

> `shiyanshuling` 是**试验版型**：定稿几何（第 6 步），**已挂 5 个旋钮**——领口弧半径 `ARC_R`、
> 领条宽 `COLLAR_W`、门襟缘边宽 `PLACKET_W`、续衽越中量 `XUR`、襟点高 `JY`（在 `geo.py` 加载期按旋钮重算，不造假滑杆）。
> 模板 `pattern/_tpl.pieces.json`（`shuling-v1`）。说明见 `shiyan-shuling/使用说明.md`。

> `zhilingv1c` 是 2026-12-11 在古制-V1 系列下新建的派生版型：单幅长上限 100cm ⇒ 衣身 480，
> 下摆另接**接襕**（净 2000×345）把总衣长补回 825；领条用缘边算法沿接襕两边各延长 345 ⇒ 1823.24。
> 说明见 `hanfu-shenyi/V1C_使用说明.md`。

> 2026-12-20 起 `zhiling` **V1** 去掉外侧布：只留**内侧布×2**（每幅 500 → 通袖 1000）；新增旋钮
> **`SLEEVE_W` 袖宽**（默认 313，100–500：肩线→袖底＝折后袖口高）与 **`BODY_W` 衣身宽**
> （默认 500，250–500：袖底以下单侧半宽，毛样；圆角同 V1B）。
>
> 同日 **V4 ec**（`shenyiv4` 的 V4）按用户更正改 **V1B 四块布双长** 基底：内侧布×2＋外侧布×2、通袖 2000、无裳、`L_BODY` 770、`JS` 195、`BODY_W` 500（复用原旋钮）；
> EC 矩领几何不变（Y_FOLD 770／Y_ARM 575 同旧值），前中 x=0 从 DD′ 到摆开口不缝合。V4B/V4C 不动。

## 父-子关系（别改口径）

`hanfu-studio` 是**父程序**，各版型目录（`hanfu-*` 六个 ＋ 试验版型 `shiyan-shuling`）是**子程序**：父程序**调用**它们、
**从属**关系成立，但**目录独立、代码不搬进 studio、子程序仍能单独跑**。
这不是合并、不是 vendoring、不是冻结。

三条契约（已在代码里成立）：

1. `make` 号型档：`--sex {sex} --size {size} --out {out}`（可加 `--params <json>` / `--dump-params`）；
2. `params` 夹具档：`HANFU_PARAMS` ＋ `HANFU_OUT` 环境变量；
3. 子程序回传 `<产物>.pieces.json`（裁片轮廓 / 布纹 / 刀口 / 片名），父程序据此排料与出 DXF。

**出图口径统一**：默认口径的裁片图走 `sheet.write_sheet()`。实现只有一份，在 **`hanfu-kit/pattern_kit.py`**，
默认口径各项目的 `pattern/sheet.py` 只是把它顶替成 `sheet` 的垫片（同理 `seam.py` → `hanfu-kit/pattern_seam.py`；古制 `hanfu-shenyi` 没有 `sheet.py`，其图纸由项目自己出），
**不要再往项目里拷**；改行为改 `hanfu-kit/`。图层固定为 `OUTLINE / NOTCH / MARK / AUX_PATH / GRAIN / DIM / LABEL / BLOCK / SCALE`，
带图签与 100mm 标尺。不要手搓 polygon + 填充。

**版型之间不去重（2026-12-14 批示）**：每个版型项目自洽独立，拷到别处另立一份版型——**允许且鼓励**。上面「不要再往项目里拷」只指 hanfu-kit 的共用实现，不针对版型间的拷贝。

## 从哪读起

0. `STATUS.md` —— 从 `hanfu-studio/patterns.json` 自动生成的事实总表（`python tools/status.py` 生成，`--check` 校验是否过期）；`GLOSSARY.md` —— 口径字典
1. `hanfu-studio/README.md` —— 父程序手册：四层结构、父子契约、注册版型、项目管理、组件库、排料、打包
2. 各子程序自己的 `README.md` / `pattern/使用说明.md` —— 这一版的版型口径与量图依据
3. `L1_CONTRACT.md` —— vibe 级最小 Job / Result 契约（`interface_file()` 写出的 `job` / `result` 两个字段）

单个版型看它自己目录里的 `README.md`（或 `pattern/使用说明.md`）。

改完注册表后跑 `python tools/status.py` 重新生成 `STATUS.md`；`python tools/status.py --check` 可检查它是否过期。**本页或任何文档若与注册表 / `STATUS.md` 冲突，以注册表为准。**

## 子程序里的三类文件（读代码前先分清）

1. **版型程序本体** —— `pattern/*.py`。父-子关系**只对这类成立**。
2. **各项目自己长出来的验证脚本与参考** —— `verification/`、`sources/`、`archive/`。史料，父程序不依赖。
3. **为接通父程序而改/加进去的东西** —— `export_dxf_whole*.py`、`pattern/sheet.py`、派生量重算等。

## 发行包（换台电脑双击即用）

```
hanfu-studio.exe        主程序（单文件）
runtime\                 随包 Python 3.13（embeddable + ezdxf/numpy/Pillow/shapely/fontTools）
```

- 出图 / 出 DXF 靠 `runtime\python.exe` 跑子程序脚本。解释器解析顺序：
  `HANFU_PY` → 随包 `runtime\` → `config.json` 的 python → 本机 venv → `sys.executable`。
- 重建：`python hanfu-studio/build_exe.py`（会顺带调 `tools/stage_runtime.py` 备运行时）。
- **exe 里不带几何，也不该"锁死"版型清单**：`patterns.json` 打包后仍从仓库读（见
  `adapters.registry_file()`），所以新注册版型不必重新打包。

## 跑

```bash
# 父程序（本机带 tkinter 的解释器）
<python> hanfu-studio/studio.py

# 自检（所有版型 × 号型 × 产物，结果写 logs/）
<python> hanfu-studio/selftest.py

# L2 回归：4 个 geo.py 版型的金样 + 旋钮边界扫档
<python> tools/check_geo.py

# L2 最小 schema 校验（全仓 *.pieces.json + 旋钮表）
<python> tools/check_schema.py

# Studio 构建一致性：exe ↔ 源码指纹 + 实际跑 exe --check-handoff（job/result）
<python> tools/check_studio_build.py
```

> `patterns.json` 的 `workspace` 指向本仓根（写成相对 `".."`）；换机或改目录只改这一个值。

## 信息安全（提交前自动拦）

- **闸门**：`tools/check_secrets.py` 扫暂存区（本机用户名路径、工作区绝对路径、token、
  `skey`、私钥、`password=`/`api_key=` 赋值、`.env`/`*.pem`/`id_rsa`、页面快照等），命中**阻止提交**。
- 装法（克隆后做一次）：`git config core.hooksPath .githooks`；推前可全量扫：`--history`。
- 规矩：**页面快照不入库**；文档/生成物不写本机绝对路径；`dist/`、`out/`、`projects.json` 等运行时产物一律 ignore。
- 素材图的 EXIF 属原拍摄方，为不损失量图精度不重编码；对外分发请自行去元数据。

## 许可

代码 MIT（见 `hanfu-cad/LICENSE`）。`sources/` 下的图片版权归原权利方，仅作研究与比对留证。
