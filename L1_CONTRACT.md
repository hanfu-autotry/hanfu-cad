# L1 最小闭环契约（Job + Result）

> vibe 级最小版：**不新增工具、不新增状态文件、不改 UI**。
> 只是在 `adapters.interface_file()` 写出的那份接口 JSON 里多两个顶层字段：`job` 和 `result`。

一份接口 JSON ＝ 一条 Job。harness 在这份 JSON 上把 `result` 填好、把 `job.state` 改一格，就完成回传。
没有单独的派生账本 / 校验单 / 产物包文件：它们并进 `result` 的字段里。

## Job（`job`）

由 `interface_file()` 写入；`result` 初始为全空槽。

| 字段 | 写入时的值 / 含义 |
|---|---|
| `id` | 接口文件的主名，如 `interface_wish_1214-213000` |
| `state` | 初值 `exported`。之后由人或 harness 手工改成 `returned` → `accepted` / `rejected`（不设代码状态机） |
| `created` | `YYYY-MM-DD HH:MM:SS`，与文件顶层 `created` 相同 |
| `kind` | 透传 `interface_file(kind=...)`，如 `wish` / `reverse` |
| `request` | 用户那句话 / 原图路径（原文透传） |
| `pattern_id` | 当前版型 id，可为 null |
| `size` / `sex` | 当前号型 / 性别，可为 null |
| `params` | 本次界面覆写值（`overrides` 的副本），可为 `{}` |
| `interface_file` | 本接口 JSON 的路径 |

## Result（`result`）

`interface_file()` 只放一个**空槽模板**；值由 harness 回填。

| 字段 | 初始 | 回填什么 |
|---|---|---|
| `job_id` | = job.id | 对回本 Job |
| `verdict` | null | 判级：`参数级` / `结构级` / `裁法级` / `无改动` |
| `op` | null | 做了什么（一句话：改夹具 / 改旋钮 / 派生 / 新谱系根…） |
| `parent` | null | 结构级时的父版型 id，否则 null |
| `params_diff` | `{}` | 只列差异：`{key: 新值}` |
| `artifacts` | `[]` | `[{"path": "...", "sha256": "..."}]`（path 相对仓根） |
| `checks` | `[]` | `[{"name": "...", "ok": true, "detail": "..."}]`；跑了什么、结果如何 |
| `note` | `""` | 自由备注 |

**它们替掉上一轮的三样单列物：**

- 派生账本 → `result.verdict + op + parent + params_diff + artifacts`
- 统一校验单 → `result.checks`
- 统一产物包 → `result.artifacts`（path + sha256）

## 唯一流转（手工即可）

1. `interface_file()` 写文件 → `job.state = exported`，`result` 是空槽模板。
2. harness 在同一份 JSON 里填 `result`，把 `job.state` 改 `returned`。
3. 人看过后：可接受 → `job.state = accepted`（需要登记时仍走现有「注册版型」/ `register_pattern`）；不接受 → `rejected`。

## 边界

- 没有新 CLI、没有新目录、没有自动状态机、没有 schema 校验器；这是约定，不是引擎。
- `interface_file()` 只是多带两个字段，原来的 `schema / task / pattern / gates / conventions` 原样不动。
- 不承诺「登记」自动发生；`accepted → registered` 沿用现有注册流程。
