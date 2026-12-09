# SPC 巡检与 Prompt 优化候选 · 2026-12-03

北京时间 09:24 完成官方 API 回读。`/competitions/spc/submissions` 分页取得 266 条，ID 去重后与 API `count` 一致。`/consultant/boards/spc` 按 `aggregate=user` 分页取得 11 月和 12 月全榜。原始分页汇总、提交列表及权重历史抽查保存在 [本次 API 快照](../../../../data/spc_logs/20261203_check/)。历史对照见 [12 月 2 日记录](spc_update_20261202.md)。

## 今日 SPC 记录

| 榜单 | 账户名次 / 总人数 | 计权 Prompt | 标的数 | 有效 PnL 日 | Scaled Daily PNL | 日名次变化 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 11 月 · 12/02 回读 | 1,332 / 2,557 | 50 | 953 | 21 | 36.04 | +1,191 |
| 11 月 · 12/03 回读 | 1,335 / 2,570 | 50 | 953 | 21 | 34.96 | +1,188 |
| 12 月 · 12/03 首次读到有效成绩 | **1,761 / 1,951** | 50 | **73** | **1** | 74.86 | 0 |

- 12/02 的 12 月榜 `count=0`。今日 12 月全榜 1,951 人均只有 1 个有效 PnL 日，前 50 名的标的数中位数为 583。73 是账户首个有效日的榜单值。昨日 953 来自 11 月的 21 个有效日，两者覆盖窗口不同。
- 今日 50 条 `weight=1.00` 的 R10 版本全部 `Active`，含 DeepSeek R1 的 AM504 `ygkP6Ky`。仍为日更 31 条、周更 19 条。与 12/02 切换后逐 ID 对账，计权 ID、文本、样例、模型和频率一致。266 条全量状态为 `Active` 156、`Unstable Output` 96、`Failed` 14。新增的 49 条 `Unstable Output` 全是昨天被替换的零权重旧版；旧 AM201 `D9qYV1D` 仍为零权重、`Active`。
- 抽查 AM501、AM301、AM504 的单条权重接口，三条最早返回的计权日期均为 `2026-12-03`。AM504 同时列有 12/04 至 12/09 的计划权重。榜单只给有效天数，未披露该日使用的具体 submission ID。R10 的计分表现仍需等更多有效日确认。

## 可优化的 Prompt

| 优先级 | Prompt | API 快照中的具体问题 | 建议调整 |
| --- | --- | --- | --- |
| 1 | **AM501 Short-Term Reversal Asia Pacific** `BV1lVwy` | 文本要求 10 只且单一市场最多 3 只，`sampleOutput` 有 6 只东京 `XTKS`。样例中的台股也未出现在开头列举的市场里。 | 先只改 `sampleOutput` 的标的身份，保留信号、模型、频率和各行数值。保留日本 Nintendo、Sony、Toyota，韩国 Hyundai，香港 AIA，澳洲 CBA。其余四个位置换成韩国 Samsung（`005930 / XKRX`）、NAVER（`035420 / XKRX`）、澳洲 CSL（`CSL / XASX`）、新加坡 DBS（`D05 / XSES`）。新样例按上市市场分布为日本 3、韩国 3、澳洲 2、香港 1、新加坡 1。 |
| 2 | **AM301 Event Sentiment Sector Signals Global** `40OQq8D` | 文本要求至少 6 个国家、5 个行业；样例只有美国、日本、英国、法国、韩国 5 个上市国。 | 先只改一个样例标的。将美国 `TXN / XNAS` 换为德国 `SIE / XETR`（Siemens，`DE0007236101`），补足第 6 个上市国并保留行业分散。 |
| 3 | **AM503 Quality-Momentum** `Bek2mO4`、**AM504 Cash-Backed Value** `ygkP6Ky` | 开头允许亚太及大中华区，主信号实际指定 China/HK。两份样例各 10 只港股、重合 6 只，覆盖边界容易被解读得更宽。 | 先选 AM503 只改文本，把范围写成符合策略及平台资格的中国内地、香港主上市普通股。AM504 暂作同类观察。实际是否扩展到 A 股取决于运行时可用标的。 |

50 条 prompt 均要求预期收益和置信度随排名单调变化，且统一要求置信度 0.55–0.88、收益严格为正。50 份样例的置信度序列完全相同（0.84 递减至 0.56）。500 行样例包含 122 个唯一 `(ISIN, MIC)`，有 5 组共 13 条 prompt 的 10 只样例标的集合完全相同（11 对），例如 AM201/AM204/AM207 和 AM502/AM506/AM510。这些是样例重叠，真实组合持仓未由本次 API 披露。

下一项文本实验可选 DeepSeek V3.2 的 **AM112** `BLVXWL4`，单独验证置信度能否反映实际证据强弱。保留 10 只、7 个键、既有策略和样例，去掉固定的置信度区间与逐名次递减要求。可替换为 `Set confidence_score from the quality and recency of available evidence. Scores may tie. Use a lower score for thinner evidence. Do not invent input data.` 若之后单测收益梯度，继续遵守 `return_prediction` 为有限非负数的 API 约束。[SPC API 字段约束](../../../official_guides/SPC_SUBMISSIONS_API_REFERENCE.md)

09:24 的快照作为修订前基线。组合层面的标的数和成绩按同月、相近有效日比较，单条 prompt 的收益贡献仍缺平台证据。

## 09:37 API 切换回读

| 策略 | 原 ID（权重） | 新 ID（权重 / 状态） | 样例改动 |
| --- | --- | --- | --- |
| AM501 | `BV1lVwy`（`0.00`） | `DNx5ggy`（`1.00` / `Active`） | 日本从 6 只降到 3 只。10 只分布为日本 3、韩国 3、澳洲 2、香港 1、新加坡 1。 |
| AM301 | `40OQq8D`（`0.00`） | `BlpRQ7B`（`1.00` / `Active`） | `TXN / XNAS` 换为 `SIE / XETR`，样例从 5 个上市国增至 6 个。 |

两条新版均以零权重创建，确认 `Active` 后再加权。逐条核对实际提交体，只替换样例里的标的身份，保留 prompt 正文、模型、日更频率和各行的置信度、预测收益与持有期。AM301 的写接口分别返回 200、201、200，随后列表末页读取中断。冷却后只读对账一次，09:37:51 确认旧版已归零、新版计权且 `Active`。

最终 API 全量为 **268 条、50 条计权且全部 `Active`**，其余 48 条计权记录与切换前逐字段一致。AM112 的置信度调整仍是待验证的独立实验。新版本计分效果待月榜增加有效日后复核。[操作流水](../../../../data/spc_logs/20261203_sample_fixes/operations.jsonl) · [最终验收汇总](../../../../data/spc_logs/20261203_sample_fixes/verification.json)
