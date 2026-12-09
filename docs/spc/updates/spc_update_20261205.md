# SPC 巡检记录 · 2026-12-05

## 12 月全榜 · 18:48:36 API 回读

默认 BRAIN 客户端登录返回 `HTTP 401`。随后沿用现有 BRAIN 登录会话，直接读取官方 `/consultant/boards/spc?board=202612&aggregate=user&limit=10`。API 返回 `count=2495` 和账号 `JG81923` 的 `rank=6`，与用户看到的榜单一致。

| Rank | User | Prompts | Change in Daily Rank | Scaled Daily PNL | Total Instruments | Valid PNL Days |
| ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: |
| **6** | `JG81923` | 50 | 1 | 59.88 | 504 | 2 |

与 12 月 3 日的同月快照相比，名次从 1,761 / 1,951 到 **6 / 2,495**，标的从 73 增至 504（+431），有效 PnL 日从 1 到 2。榜单自己的日名次变化字段为 `1`。[官方榜单 API](https://api.worldquantbrain.com/consultant/boards/spc?board=202612&aggregate=user&limit=10) · [前 10 名 API 字段摘录](../../../../data/spc_logs/20261205_check/184836/december_board_top10.json)

## 计权提交状态 · 18:48:55 API 回读

`GET /competitions/spc/submissions` 全量分页取回 **273 条**，计数及 ID 去重一致。计权的 50 个 ID 与 12 月 3 日下午修订后的基线完全一致，权重均为 `1.00`。**其中 `Active` 0 条、`Unstable Output` 45 条、`Failed` 5 条**。仍为日更 31 条、周更 19 条，计权样例中持有期达到 60 个交易日的为 0 条。

| 状态 | 本次涉及的版本 |
| --- | --- |
| `Failed` | AM501 `DNx5ggy`、AM301 `BlpRQ7B`、AM504 `DG13xQy`、AM407 `BLVXjL4`、AM507 `BKl838D` |
| `Unstable Output` | 其余 45 条，含持有期新版 AM401 `ypY1ZvB`、AM310 `ywKJPQy`、AM508 `ynxOQaD`、AM205 `4bGWnry`，以及 AM112 `BLVXWL4` |

AM501 与 AM301 的旧版均为 `Unstable Output`、零权重。状态变化同时覆盖 43 条未参加 12 月 3 日这两轮修订的计权记录。榜单提供账户计分，提交列表提供当前输出状态，两项回读都应保留。失稳原因及单条 Prompt 的榜单贡献待查。[全量分页审计摘要](../../../../data/spc_logs/20261205_check/184836/submissions_audit.json)

## 最近一次已核实的基线

| 项目 | 12 月 3 日已确认 |
| --- | --- |
| 12 月榜 · 09:24 | 第 **1,761 / 1,951**，73 个标的、1 个有效 PnL 日，Scaled Daily PNL 74.86 |
| 计权记录 · 下午持有期修订后 | 全量 273 条，计权 **50 条且全部 `Active`**，日更 31 条、周更 19 条 |
| 样例修订 | AM501 `DNx5ggy`，AM301 `BlpRQ7B`。两条回读权重均为 `1.00` |
| 持有期修订 | AM401 `ypY1ZvB`、AM310 `ywKJPQy`、AM508 `ynxOQaD`、AM504 `DG13xQy`、AM205 `4bGWnry`。5 条均已计权，样例持有期为 40–56 交易日；50 条计权记录中持有期达到 60 日的为 0 条 |

[12 月 3 日榜单与样例修订](spc_update_20261203.md) · [持有期修订记录](spc_horizon60_20261203.md) · [持有期修订 API 回读](../../../../data/spc_logs/20261203_horizon_fix/fix_result.json)
