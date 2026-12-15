# SPC 巡检记录 · 2026-12-15

北京时间 01:36，通过本地 SPC 脚本对官方 API 完成只读采集。全量核验 296 条提交、2,664 个榜单账户，记录数与唯一 ID 数均等于 API 返回的 `count`。与上一份入档快照相比，提交 ID 和权重全部一致。 [本地全量快照](../../../data/spc_logs/20261215_check/) · [API 摘要](../snapshots/20261215/spc_summary_20261215.json)

## 榜单与计权状态

| 指标 | 12 月 13 日 23:05 | 12 月 15 日 01:36 |
| --- | ---: | ---: |
| 个人名次 / 总人数 | 2,615 / 2,664 | 2,615 / 2,664 |
| 有效 PnL 天数 | 9 | 9 |
| 标的数 | 1,109 | 1,109 |
| API `scaledDailyPnl` | 46.44 | 46.44 |
| 计权日更 | 1 Active、28 Unstable Output、1 Failed | 30 Active |
| 计权周更 | 18 Unstable Output、1 Failed | 18 Unstable Output、1 Failed |

29 条计权日更恢复为 Active，包括此前 Failed 的 AM409 `yvwverB`。原已 Active 的 AM501 `DNx5ggy` 保持 Active。19 条计权周更逐条状态相同，唯一 Failed 是 AM504 旧版。 [12 月 13 日基线](spc_update_20261213.md)

## 重点提交

| 提交 | API 状态 | 权重 |
| --- | --- | ---: |
| AM407 旧版 `BLVXjL4` | Failed | 0.00 |
| AM101 旧版 `yvwzwQB` | Unstable Output | 1.00 |
| AM101 候选清单版 `BV1Gq5y` | Active | 0.00 |
| AM504 旧版 `DG13xQy` | Failed | 1.00 |
| AM504 V3.2 版 `41kz66B` | Active | 0.00 |

AM407 修订稿仍在本地。AM101 和 AM504 两条零权重周更试跑的权重历史均为空，API 没有返回逐次生成记录，尚无法判断是否完成周更。 [AM407 修订稿](../../../data/spc_logs/20261212_am407_review/am407_retest_payload.json) · [权重历史](../../../data/spc_logs/20261215_check/weight_histories.json)

## 分析

计权提交的 Prompt、样例、模型和频率均与上次一致。12 月 10 日替换 Claude 的 21 条中，12 条日更全部 Active，9 条周更全部 Unstable Output。带已确认旧证券标识的 12 条计权日更也全部 Active。以上变化按更新频率分层，现有数据不足以确定恢复原因，也无法解释榜单表现。

建议保留当前计权安排。下一次复核优先看 19 条周更是否开始恢复，并用实际生成结果评估 AM101、AM504 的试跑。AM407 修订稿单独验证，便于确认改动效果。本次仅更新本地归档。
