# hanfu 状态总表

> 自动生成，**不要手改**。唯一数据源：`hanfu-studio/patterns.json`。
> 重新生成：`python tools/status.py`　·　校验是否过期：`python tools/status.py --check`　·　术语：[GLOSSARY.md](GLOSSARY.md)

## 概览

- 注册项 **12** ｜ 项目 **7** ｜ 口径：默认 **6** ／ 古制 **6**
- 运行方式：make **6** ／ params **6** ｜ 旋钮 **74** 个 ｜ 号型组合 **34** 个
- 有平铺线稿 **5** 个 ｜ 有附加产物 **4** 个

## 版型

| id | 名称 | 口径 | 项目 | 方式 | 入口 | 模式 | 号型（个数） | 平铺 | 附加产物 |
|---|---|---|---|---|---|---|---|---|---|
| banbi | 对穿交半臂 | 默认 | hanfu-cad | make | `pattern/make.py` | artifact、vendor | 女 6 ／ 男 5 | — | — |
| jiexiu | 对穿交接袖 | 默认 | hanfu-jiexiu | make | `pattern/make.py` | artifact、vendor | 女 6 ／ 男 5 | `pattern/assembly.py` | — |
| shenyi | 深衣 | 古制 | hanfu-shenyi | params | `pattern/build_shenyi.py` | V2 | — 1 | — | pieces_dxf、whole_dxf、cmp |
| shenyiv3 | 深衣·窄袖（V3） | 古制 | hanfu-shenyi | params | `pattern/build_v3.py` | V3 | — 1 | — | whole_dxf、cmp |
| shenyiv4 | V4S | 古制 | hanfu-shenyi | params | `pattern/build_v4.py`；V4C→`pattern/build_v4c.py`；V4B→`pattern/build_v4b.py` | V4、V4B、V4C | — 3 | — | pieces_dxf、whole_dxf、cmp |
| zhiling | 原始直领交襟衣 | 古制 | hanfu-shenyi | params | `pattern/build.py` | V1 | — 1 | — | whole_dxf、cmp |
| zhilingv1b | 原始直领交襟衣 V1B（双长） | 古制 | hanfu-shenyi | params | `pattern/build_v1b.py` | V1B | — 1 | — | — |
| zhilingv1c | 原始直领交襟衣 V1C | 古制 | hanfu-shenyi | params | `pattern/build_v1c.py` | V1C | — 1 | — | — |
| minggaojiaoling | 明制高交领（高交领·默认） | 默认 | ming-gaojiaoling | make | `pattern/make.py` | case | — 1 | 同主脚本（平铺线稿） | — |
| tangyuanling | 唐圆领（默认·本案） | 默认 | tang-yuanling | make | `pattern/make.py` | case | — 1 | `pattern/step5.py` | — |
| zhilingduijin | 直领对襟（默认·本案） | 默认 | hanfu-zhidui | make | `pattern/make.py` | case | — 1 | `pattern/flat.py` | — |
| shiyanshuling | 试验竖领浅交襟（竖领·默认） | 默认 | shiyan-shuling | make | `pattern/make.py` | case | — 1 | `pattern/flat_only.py` | — |

## 旋钮 keys

按注册表 `knobs` 的先后顺序；名称、值域、步长、单位也在注册表同一条目里。

| id | 旋钮数 | keys |
|---|---:|---|
| banbi | 8 | `L`、`W_HEM`、`OV`、`Y_ARM`、`SLEEVE_LEN`、`CUFF`、`NECK`、`COL_W` |
| jiexiu | 10 | `L`、`W_HEM`、`OV`、`Y_ARM`、`SLEEVE_LEN`、`CUFF`、`NECK`、`COL_W`、`JS`、`WRIST` |
| shenyi | 4 | `L_BODY`、`GARMENT_L`、`NECK_W`、`COLLAR_W` |
| shenyiv3 | 4 | `L_BODY`、`GARMENT_L`、`NECK_W`、`COLLAR_W` |
| shenyiv4 | 10 | `L_BODY`、`GARMENT_L`、`NECK_W`、`PD`、`COLLAR_W`、`LL_W`、`H_X`、`JS`、`BODY_W`、`SHANG_H` |
| zhiling | 5 | `HALF_L`、`SLEEVE_W`、`BODY_W`、`NECK_W`、`COLLAR_W` |
| zhilingv1b | 5 | `L_BODY`、`JS`、`BODY_W`、`NECK_W`、`COLLAR_W` |
| zhilingv1c | 6 | `L_BODY`、`JL_H`、`JS`、`BODY_W`、`NECK_W`、`COLLAR_W` |
| minggaojiaoling | 9 | `L`、`HALF`、`DARM`、`RISE`、`X_SH`、`SLV`、`SEAM_H`、`NECKW`、`XUR_H` |
| tangyuanling | 5 | `L`、`P_SHIFT`、`COLLAR_W`、`COLLAR_SPLIT`、`XUREN_TILT_DEG` |
| zhilingduijin | 3 | `L`、`NECK_W`、`COLLAR_W` |
| shiyanshuling | 5 | `ARC_R`、`COLLAR_W`、`PLACKET_W`、`XUR`、`JY` |

## 号型明细

- **banbi**：女：XS、S、M、L、XL、2XL ｜ 男：S、M、L、XL、2XL
- **jiexiu**：女：XS、S、M、L、XL、2XL ｜ 男：S、M、L、XL、2XL
- **shenyi**：—：V2
- **shenyiv3**：—：V3
- **shenyiv4**：—：V4、V4B、V4C
- **zhiling**：—：V1
- **zhilingv1b**：—：V1B
- **zhilingv1c**：—：V1C
- **minggaojiaoling**：—：本案
- **tangyuanling**：—：本案
- **zhilingduijin**：—：本案
- **shiyanshuling**：—：本案

## 闸门声明（gates）

以下只抄录注册表 `gates` 已声明的字段，**不是闸门执行结果**。

| id | fab_w | max_panels | min_radius | invariants | parent | seam_ledger | reference |
|---|---:|---:|---:|---|---|---:|---:|
| banbi | 500 | 4 | 10 | lapel(half=135)、piece_names(expect 4 项) | — | 0 | 2 |
| jiexiu | 500 | 4 | 10 | lapel(half=135)、piece_names(expect 4 项) | — | 0 | 1 |
| shenyi | 500 | 4 | 10 | panels(n=4; fab_w=500)、slit(width=160)、piece_names(expect 1 项) | — | 0 | 1 |
| shenyiv3 | 500 | 4 | 10 | panels(n=4; fab_w=500)、slit(width=160)、piece_names(expect 1 项) | — | 0 | 1 |
| shenyiv4 | 500 | 4 | 10 | panels(n=4; fab_w=500)、slit(width=160)、piece_names(expect 1 项) | — | 0 | 1 |
| zhiling | 500 | 4 | 10 | panels(n=2; fab_w=500)、slit(width=160)、piece_names(expect 2 项) | — | 0 | 1 |
| zhilingv1b | 500 | 4 | 10 | panels(n=4; fab_w=500)、slit(width=160)、piece_names(expect 3 项) | — | 0 | 1 |
| zhilingv1c | 500 | 4 | 10 | — | — | 0 | 0 |
| minggaojiaoling | 600 | 4 | 10 | slit(width=274; note=前中开口 274 贯通（＝续衽越中 137 ×2）；前片轮廓上应有 x=±137)、piece_names(expect 6 项) | — | 0 | 1 |
| tangyuanling | 600 | 4 | 10 | — | — | 0 | 1 |
| zhilingduijin | 600 | 4 | 10 | — | — | 0 | 1 |
| shiyanshuling | 600 | 4 | 10 | piece_names(expect 5 项) | — | 0 | 2 |

- `gates.delta`：全部条目为空对象 `{}`，故不单列。

---

本表只复述注册表声明的事实；登记 ≠ 已校验。运行结果看各自验证脚本与 `gates.py`。
