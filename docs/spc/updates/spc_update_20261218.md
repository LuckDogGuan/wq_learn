# SPC 巡检记录 · 2026-12-18

北京时间 22:31，通过本地 SPC 脚本完成官方 API 只读采集。全量核验 296 条提交和 2,777 个榜单账户，记录数及唯一 ID 数均等于 API 返回的 `count`。与 12 月 15 日相比，296 条提交的 ID、权重、Prompt、样例、模型、频率及最后修改时间全部一致。 [全量快照](../../../data/spc_logs/20261218_check/223133/) · [API 摘要](../snapshots/20261218/spc_summary_20261218.json)

## 榜单与运行状态

| 指标 | 12 月 15 日 | 12 月 18 日 | 变化 |
| --- | ---: | ---: | --- |
| 个人名次 / 总人数 | 2,615 / 2,664 | 2,751 / 2,777 | 名次后移 136，人数增加 113 |
| 有效 PnL 天数 | 9 | 13 | +4 |
| 标的数字段 | 1,109 | 1,473 | API 字段名称变化 |
| API `scaledDailyPnl` | 46.44 | 28.70 | -17.74 |
| API `dailyRankChange` | -12 | -26 | -14 |
| 计权提交 | 49 | 49 | 0 |
| 日更 Active | 30/30 | 30/30 | 0 |
| 周更 Active | 0/19 | 12/19 | +12 |
| 周更 Unstable Output | 18 | 7 | -11 |
| 周更 Failed | 1 | 0 | -1 |

标的数字段由 `totalInstruments` 改为 `instruments`，新增 `segments=14`。两次数值差为 364，口径是否完全相同尚待官方确认。有效 PnL 天数增加，账户相对排名仍处于榜单末端。 [12 月 15 日记录](spc_update_20261215.md)

## 19 条计权周更逐条核对

| 策略 | ID | 12 月 15 日 | 12 月 18 日 |
| --- | --- | --- | --- |
| AM101 | `yvwzwQB` | Unstable Output | Unstable Output |
| AM104 | `4JMvnnD` | Unstable Output | Active |
| AM109 | `BLVdgv4` | Unstable Output | Active |
| AM110 | `yQZ9nMB` | Unstable Output | Active |
| AM111 | `D9Z79q4` | Unstable Output | Active |
| AM204 | `D9Z6Y14` | Unstable Output | Unstable Output |
| AM205 | `yajEAOB` | Unstable Output | Active |
| AM206 | `40OMAKD` | Unstable Output | Active |
| AM208 | `yQZlMXB` | Unstable Output | Unstable Output |
| AM304 | `DrpzYmy` | Unstable Output | Unstable Output |
| AM305 | `4ZPl6ZB` | Unstable Output | Unstable Output |
| AM306 | `yEOegPD` | Unstable Output | Active |
| AM310 | `yzKRPRB` | Unstable Output | Active |
| AM401 | `ypY1ZvB` | Unstable Output | Active |
| AM405 | `yEOegRD` | Unstable Output | Active |
| AM408 | `B3Q6wg4` | Unstable Output | Unstable Output |
| AM502 | `y856b7B` | Unstable Output | Unstable Output |
| AM504 | `DG13xQy` | Failed | Active |
| AM508 | `ynxOQaD` | Unstable Output | Active |

相对 12 月 9 日，周更 Active 从 0 恢复至 12（63.2%）。12 月 10 日曾重点排查的 AM205、AM310、AM401、AM504、AM508 当前计权版本全部 Active。

## 重点提交与模型

| 提交 | API 状态 | 权重 |
| --- | --- | ---: |
| AM407 旧版 `BLVXjL4` | Failed | 0.00 |
| AM101 旧版 `yvwzwQB` | Unstable Output | 1.00 |
| AM101 候选清单版 `BV1Gq5y` | Active | 0.00 |
| AM504 旧版 `DG13xQy` | Active | 1.00 |
| AM504 V3.2 版 `41kz66B` | Active | 0.00 |

AM504 旧版恢复，两个零权重周更候选的权重历史仍为空，接口未提供逐次生成记录，实际试跑完成情况尚待确认。AM407 仍为禁用状态，本地修订稿尚未提交。 [权重历史](../../../data/spc_logs/20261218_check/223133/weight_histories.json) · [AM407 修订稿](../../../data/spc_logs/20261212_am407_review/am407_retest_payload.json)

模型目录从 43 降至 33，移除了 9 个 Claude 模型和 GPT 4o。49 条计权提交所用模型均仍在目录内。12 月 10 日替换 Claude 的 21 条全部 Active（12 条日更、9 条周更）。 [模型目录](../snapshots/20261218/model_catalog.json)

## 分析与建议

- 42/49 条计权提交为 Active，已无计权 Failed。恢复跨多个模型，期间配置一致，平台运行状态变化值得继续观察，具体恢复原因未确认。
- 剩余 7 条周更中，6 条采用 DeepSeek V3.2、1 条采用 Gemini 3.8 Flash；同型号周更分别另有 5 条和 5 条 Active。AM101、AM208、AM304 的样例涉及此前已确认的旧 ISIN，其余 4 条暂未识别该问题。当前 20 条涉及已确认旧标识的计权提交中，17 条 Active、3 条 Unstable Output。优先逐条验证证券标识与真实市场、输出一致性，避免虚构 ISIN/MIC，现有数据不足以归因。
- AM504 优先保留已恢复的旧版。AM101 候选继续等待实际周更生成证据，AM407 单独使用本地修订稿进行后续验证。
- 有效 PnL 天数增长但名次下滑，说明运行状态改善尚未体现为榜单改善。建议先观察下一次榜单更新和周更结果，再据实际产出决定权重安排。

本次仅更新本地记录，线上提交配置未修改。
