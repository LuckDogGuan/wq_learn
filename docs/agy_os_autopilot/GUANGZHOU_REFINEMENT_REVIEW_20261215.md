# 广州精修结果与下一轮对照方案

广州结果截止在最后一次读取各作业的时点，主批最新回收观测为 **北京时间 10:54:53**。GLB 高 Margin 的 R3 本轮 **3/3 已回收**，两个同式 RAM 子代通过 EMEA，但 Margin 分别从 18.36、22.54 bp 降到 12.71、14.43 bp，暂缺数值 PC。按用户最新指示，停止后续轮询。

## 广州作业回收

范围为 12 月 15 日相关定向 FULL 作业，含上一晚的双未点亮试验、08:10 GLB 专项、会话内 R3／R4 和首次核查已存在的 R5。已在运行的主题滚动和自动产生的无关作业不进入此表。时间用北京时间。作业结束后仍以子任务终态认定回测是否收到。

| Job ID | 作业状态 | 计划 | FULL / 去重 / 未观测 / 其它任务 | 结束时间 |
|---|---|---:|---|---|
| `S3-UNLIT-USA-20261215` | 已结束 | 4 | 4 / 0 / 0 / 0 | 00:31:38 |
| `S3-UNLIT-EUR-20261215` | 已结束 | 4 | 4 / 0 / 0 / 0 | 00:31:38 |
| `S3-UNLIT-TUNE-EUR-20261215` | 已结束 | 3 | 3 / 0 / 0 / 0 | 01:42:46 |
| `S3-UNLIT-TUNE-USA-20261215` | 已结束 | 3 | 3 / 0 / 0 / 0 | 01:42:46 |
| `S3-GLB-RAM-D2-ORTHO-20261215` | 已结束 | 18 | 12 / 0 / 6 / 0 | 08:43:33 |
| `S3-EUR-NEWS-PCRESCUE-20261215` | 已结束 | 3 | 2 / 1 / 0 / 0 | 10:18:16 |
| `S3-GLB-XGVD-PCRESCUE-20261215` | 已结束 | 3 | 3 / 0 / 0 / 0 | 10:22:13 |
| `S3-ASI-UNLIT-OTHER-20261215` | 已结束 | 3 | 3 / 0 / 0 / 0 | 10:18:16 |
| `S3-R2-EUR-WJYX-20261215` | 已结束 | 3 | 2 / 1 / 0 / 0 | 10:25:04 |
| `S3-R3-GLB-MGN22-RAM-20261215` | 已结束 | 3 | 3 / 0 / 0 / 0 | 10:54:28 |
| `S3-R3-EUR-KQV-FAST-20261215` | 已结束 | 3 | 2 / 1 / 0 / 0 | 10:38:36 |
| `S3-R3-ASI-9Q87-ROBUST-20261215` | 冻结 | 3 | 0 / 0 / 0 / 0，另 3 条尚无任务行 | — |
| `S3-R4-GLB-D2PC-20261215` | 待启动 | 6 | 0 / 0 / 0 / 0，另 6 条尚无任务行 | — |
| `S3-R4-EUR-UNLIT8-20261215` | 已结束 | 8 | 8 / 0 / 0 / 0 | 10:44:02 |
| `S3-R4-USA-UNLIT6-20261215` | 已结束 | 6 | 6 / 0 / 0 / 0 | 10:44:02 |
| `S3-R5-EUR-KQV-R3OF4-20261215` | 待启动 | 8 | 0 / 0 / 0 / 0，另 8 条尚无任务行 | — |
| `S3-R5-EUR-UNLIT-R2OF4-20261215` | 待启动 | 8 | 0 / 0 / 0 / 0，另 8 条尚无任务行 | — |
| `S3-R5-USA-UNLIT-R2OF4-20261215` | 待启动 | 8 | 0 / 0 / 0 / 0，另 8 条尚无任务行 | — |

在停止跟踪前，R4 GLB 和此前已排入的 3 个 R5 作业尚无子任务结果，共 30 条。另有 ASI 冻结 3 条，守护日志明确为三类别预检拦截。此次工作只使用现有的回执与账本。

## 下一轮验证草案

三条母本各列 8 个变体，已有的基线直接复用。全部沿用原地区和股票池，使用 D1、FULL 和 `maxTrade=ON`。轮次从一个母本的前一轮可归属实测继续，单母本上限四轮。相同母本、同一参考设置下只有一个变化的格子配对比较。

| 母本与下一轮 | 8 个变体 | 如何判读 |
|---|---|---|
| **USA `vRZPrgAa` · R2 可补对照** | 固定 SUBINDUSTRY、tr 0.06。四种表达式各测 d2、d5。① 只保留社媒腿分组。② 只保留收益腿分组。③ 只保留社媒腿分组，收益腿用 10 日线性平滑。④ 只保留收益腿分组，在该腿分组之前加 10 日线性平滑。 | 与历史 `vRZPrZ1a`（同式 d10）及 `58rPJEan` 比。重点看收益、Ladder、Sharpe 与 Fitness 能否随换手下降同步保持。约 15% 的换手是保持 `vRZPrZ1a` 收益与 Sharpe 时的估算目标。先读取现有 R5，再决定是否执行补对照。 |
| **EUR `np6XvZKz` · R2 可补对照** | 固定 SLOW、tr 0.06。四种合法表达式各测 d0、d2。① 财报×情绪，保留两腿原包装。② 财报×新闻，保留两腿原包装。③ 情绪×新闻，保留两腿原包装。④ 财报×情绪，仅去掉两腿分组，保留其它操作。 | 首先测哪两腿保得住收益，再比较①与④及同式两档 decay。旧三类 `maxTrade=OFF` 母本只作为历史基线。已有 R5 新闻配对使用不同包装，可以提供补充对照。 |
| **ASI `9q876RQ1` · 首轮** | 以 FAST、d0、tr 0.08 原双腿为对照。①–③ 只改 d1、d2、d3。④–⑤ 只改 tr 到 0.06、0.05。⑥ 只去基本面腿的分组。⑦ 只去失衡腿的分组。⑧ 只切 COUNTRY，d0 与 tr 0.08 保持。 | 逐条看稳健 Sharpe **与该条的门槛**、稳健收益及 JPN；先保住原来的 S/F 质量。冻结批的 adv20 属第三类，后续两腿分别保留 fundamental 和 imbalance。 |

USA 的社媒腿使用 `market_relevance_score_16`，收益腿使用 `close_return_quantile_1_1day`，均保留 21 日回填。这里的分组是母本的腿内 `group_zscore(..., subindustry)`。EUR 三条腿分别沿用母本的 `sentiment_weighting_method1`、`snt27_relpopularity1` 和 `mws59_event_time_value`，保留各自原有方向、回填、时间窗及必要的向量聚合。ASI 两腿为 `fnd44_factor_benford` 和 `imb5_score`，保留回填和融合方式。

24 个变体的表达式和设置通过本地静态校验。广州字段快照确认每项使用两类。以 10:51 左右的账本按完整载荷指纹和去重键核对，24 项均无命中。

## 按母本追踪的前后数据

指标顺序为 **Sharpe / Fitness / 换手 / Margin（bp）/ 收益**。检查列显示实测值／当次门槛。SC／PC 取最后一条已有日终数值。回收表中的 `QUEUED` 是日终状态。R5 原规格缺母本字段，标 `推定` 的项目按字段和前一轮表达式归属。R3 和 R4 在回收前已并行排定的同母本 GLB 试验合为一轮。去重、冻结和未观测均保留其实际状态。

### USA `vRZPrgAa`

原基线 **1.67 / 0.65 / 39.39% / 2.99 / 5.89%**。设置 SUBINDUSTRY / d5 / tr 0.06 / MT ON。检查 Fitness 0.65/1.00 WARNING。SC / PC — / —。日终 `RA_BLOCKED`。

首轮各版同时改单腿包装、内部平滑和外部 decay。`58rPJEan` 留作结构对照。旧同式 `vRZPrZ1a` 的 d10 也有价值，S/F/TVR/M 为 1.59/0.74/27.20%/4.32 bp，收益 5.88%，母本收益 5.89%，历史 Ladder 1.49/1.58。后续拆一条腿的分组并控制快腿窗，观察能否同时保住收益和 Ladder。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| R1 | `S3-R4-USA-UNLIT6 001-003` | `R4_USA_VRZP_MEAN5_SUB_D3` | `QPOw0v5g` · `COMPLETED_FULL` | SUBINDUSTRY / d3 / tr 0.06 / MT ON | 1.47 / 0.60 / 34.02% / 3.32 / 5.65% | Sharpe 1.47/1.58 WARNING；Fitness 0.60/1.00 WARNING |
| R1 | `S3-R4-USA-UNLIT6 001-004` | `R4_USA_VRZP_DEC10_SUB_D2` | `58rPJEan` · `COMPLETED_FULL` | SUBINDUSTRY / d2 / tr 0.06 / MT ON | 1.61 / 0.68 / 34.00% / 3.60 / 6.11% | Fitness 0.68/1.00 WARNING |
| R1 | `S3-R4-USA-UNLIT6 001-005` | `R4_USA_VRZP_MEAN5_RAM_D3` | `j2oqaY99` · `COMPLETED_FULL` | RAM / d3 / tr 0.06 / MT ON | 1.00 / 0.37 / 33.82% / 2.69 / 4.55% | Sharpe 1.00/1.58 WARNING；Fitness 0.37/1.00 WARNING；Ladder 1.57/1.58 WARNING |
| R2（推定） | `S3-R5-USA-UNLIT-R2OF4 001-000` | `r2_sm20_sub_d3` | `PENDING` | SUBINDUSTRY / d3 / tr 0.06 / MT ON | — | — |
| R2（推定） | `S3-R5-USA-UNLIT-R2OF4 001-001` | `r2_sm20_sub_d5` | `PENDING` | SUBINDUSTRY / d5 / tr 0.06 / MT ON | — | — |
| R2（推定） | `S3-R5-USA-UNLIT-R2OF4 001-002` | `r2_sm30_sub_d5` | `PENDING` | SUBINDUSTRY / d5 / tr 0.06 / MT ON | — | — |
| R2（推定） | `S3-R5-USA-UNLIT-R2OF4 001-003` | `r2_sm20_ind_d5` | `PENDING` | INDUSTRY / d5 / tr 0.06 / MT ON | — | — |
| R2（推定） | `S3-R5-USA-UNLIT-R2OF4 001-004` | `r2_sm20_sec_d5` | `PENDING` | SECTOR / d5 / tr 0.06 / MT ON | — | — |
| R2（推定） | `S3-R5-USA-UNLIT-R2OF4 001-005` | `r2_sm20_tail25_sub_d5` | `PENDING` | SUBINDUSTRY / d5 / tr 0.06 / MT ON | — | — |

### EUR `np6XvZKz`

原基线 **2.21 / 0.98 / 21.26% / 3.91 / 4.16%**。设置 SLOW / d0 / tr 0.06 / MT OFF。检查 Fitness 0.98/1.00 FAIL。SC / PC —。

旧基线 `maxTrade=OFF, nanHandling=ON` 且含财报、情绪、新闻三类。首轮最好的 `d5YN9XXE` 同涨 Margin、同跌 Sharpe 与 Fitness，无法分离类别裁剪、交易设置、分组与 decay。保留原腿的三种合法两类组合，按同一设置做对照。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| R1 | `S3-R4-EUR-UNLIT8 001-000` | `R4_EUR_ES_SUB_SUBIND_D5` | `vRZWYq8z` · `COMPLETED_FULL` | SUBINDUSTRY / d5 / tr 0.06 / MT ON | 1.02 / 0.53 / 3.92% / 17.43 / 3.42% | Sharpe 1.02/1.58 WARNING；Fitness 0.53/1.00 WARNING；Ladder 0.91/1.58 WARNING |
| R1 | `S3-R4-EUR-UNLIT8 001-001` | `R4_EUR_ES_SUB_RAM_D5` | `Wj3vYqMo` · `COMPLETED_FULL` | RAM / d5 / tr 0.06 / MT ON | 0.63 / 0.28 / 4.18% / 11.89 / 2.49% | Sharpe 0.63/1.58 FAIL；Fitness 0.28/1.00 FAIL；Ladder 0.81/1.58 FAIL |
| R1 | `S3-R4-EUR-UNLIT8 001-002` | `R4_EUR_ES_SUB_CTY_D5` | `2r93G00b` · `COMPLETED_FULL` | COUNTRY / d5 / tr 0.06 / MT ON | 0.83 / 0.46 / 3.19% / 24.58 / 3.92% | Sharpe 0.83/1.58 FAIL；Fitness 0.46/1.00 FAIL；Ladder 0.99/1.58 FAIL |
| R1 | `S3-R4-EUR-UNLIT8 001-003` | `R4_EUR_ES_TAIL25_FAST_D5` | `d5YN9XXE` · `COMPLETED_FULL` | FAST / d5 / tr 0.06 / MT ON | 1.39 / 0.76 / 5.63% / 13.35 / 3.76% | Sharpe 1.39/1.58 WARNING；Fitness 0.76/1.00 WARNING；Ladder 1.46/1.58 WARNING |
| R2（推定） | `S3-R5-EUR-UNLIT-R2OF4 001-000` | `r2_news_sent_slow_d2` | `PENDING` | SLOW / d2 / tr 0.06 / MT ON | — | — |
| R2（推定） | `S3-R5-EUR-UNLIT-R2OF4 001-001` | `r2_news_sent_sf_d2` | `PENDING` | SLOW_AND_FAST / d2 / tr 0.06 / MT ON | — | — |
| R2（推定） | `S3-R5-EUR-UNLIT-R2OF4 001-002` | `r2_news_sent_fast_d2` | `PENDING` | FAST / d2 / tr 0.06 / MT ON | — | — |
| R2（推定） | `S3-R5-EUR-UNLIT-R2OF4 001-003` | `r2_news_sent_tail25_slow_d3` | `PENDING` | SLOW / d3 / tr 0.06 / MT ON | — | — |
| R2（推定） | `S3-R5-EUR-UNLIT-R2OF4 001-007` | `r2_news_earn_slow_d2` | `PENDING` | SLOW / d2 / tr 0.06 / MT ON | — | — |

### ASI `9q876RQ1`

原基线 **3.04 / 1.89 / 12.77% / 7.76 / 4.95%**。设置 FAST / d0 / tr 0.08 / MT ON。检查 JPN 1.31/1.00 ✓；稳健 Sharpe 2.69/2.74 FAIL。SC / PC — / —。日终 `RA_BLOCKED`。

原两腿基本面×失衡。稳健 Sharpe 检查 2.69/2.74；冻结批的 adv20 是第三类 `pv`，零条运行。原式历史 COUNTRY tr0.06 的 `blJd3PZZ` 为 2.98/1.95，但终检 RA_BLOCKED。后续先用原字段做单轴稳健性诊断。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| 冻结，轮次未消耗 | `S3-R3-ASI-9Q87-ROBUST 001-000` | `subtract_gz_subind_country_d5_asi_robust` | `FROZEN` | COUNTRY / d5 / tr 0.06 / MT ON | — | — |
| 冻结，轮次未消耗 | `S3-R3-ASI-9Q87-ROBUST 001-001` | `add_adv20_gate_fast_d3_asi_robust` | `FROZEN` | COUNTRY / d5 / tr 0.06 / MT ON | — | — |
| 冻结，轮次未消耗 | `S3-R3-ASI-9Q87-ROBUST 001-002` | `neut_fast_to_ram_d5_asi_robust` | `FROZEN` | COUNTRY / d5 / tr 0.06 / MT ON | — | — |

### USA `VkZMoAww`

原基线 **1.78 / 0.49 / 58.04% / 1.54 / 4.46%**。设置 SUBINDUSTRY / d0 / tr 0.06 / MT ON。检查 Fitness 0.49/1.00 WARNING。SC / PC — / —。日终 `RA_BLOCKED`。

`2r935Anb` 把 TVR 58.04% 压至 25.33%、Margin 1.54 提到 3.17 bp，Sharpe 降到 1.32。历史同式 d5 和 d10 的 S/F 分别是 1.54/0.56 和 1.44/0.60。留弱样本储备，后续只在有保持新闻收益的结构假设时续研。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| R1 | `S3-R4-USA-UNLIT6 001-000` | `R4_USA_VKZM_MEAN5_SUB_D3` | `leEoaAzn` · `COMPLETED_FULL` | SUBINDUSTRY / d3 / tr 0.06 / MT ON | 1.25 / 0.47 / 26.27% / 2.81 / 3.69% | Sharpe 1.25/1.58 WARNING；Fitness 0.47/1.00 WARNING |
| R1 | `S3-R4-USA-UNLIT6 001-001` | `R4_USA_VKZM_DEC10_SUB_D2` | `2r935Anb` · `COMPLETED_FULL` | SUBINDUSTRY / d2 / tr 0.06 / MT ON | 1.32 / 0.53 / 25.33% / 3.17 / 4.01% | Sharpe 1.32/1.58 WARNING；Fitness 0.53/1.00 WARNING |
| R1 | `S3-R4-USA-UNLIT6 001-002` | `R4_USA_VKZM_MEAN5_RAM_D3` | `xAVJvrmn` · `COMPLETED_FULL` | RAM / d3 / tr 0.06 / MT ON | 0.62 / 0.19 / 25.57% / 1.81 / 2.32% | Sharpe 0.62/1.58 FAIL；Fitness 0.19/1.00 FAIL；Sub 0.23/0.27 FAIL；Ladder 1.01/1.58 FAIL |
| R2（推定） | `S3-R5-USA-UNLIT-R2OF4 001-006` | `r2_ot20_sub_d5` | `PENDING` | SUBINDUSTRY / d5 / tr 0.06 / MT ON | — | — |
| R2（推定） | `S3-R5-USA-UNLIT-R2OF4 001-007` | `r2_ot30_ind_d5` | `PENDING` | INDUSTRY / d5 / tr 0.06 / MT ON | — | — |

### EUR `legN7p0n`

原基线 **2.36 / 0.96 / 24.54% / 3.33 / 4.08%**。设置 SLOW_AND_FAST / d0 / tr 0.06 / MT OFF。检查 Fitness 0.96/1.00 FAIL。SC / PC —。

旧基线的 `maxTrade=OFF, nanHandling=ON`。首轮最佳 `VkZAM99b` 抬 Margin 到 9.22 bp，但 Ladder 仅 0.24/1.58。R5 试的是新闻×宏观新组合。尚有保留原宏观腿分组和方向、与不含新闻的伙伴配对的对照空间。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| R1 | `S3-R4-EUR-UNLIT8 001-004` | `R4_EUR_IM_SUB_SUBIND_D5` | `d5YN9XXK` · `COMPLETED_FULL` | SUBINDUSTRY / d5 / tr 0.06 / MT ON | 1.05 / 0.51 / 6.87% / 8.66 / 2.97% | Sharpe 1.05/1.58 WARNING；Fitness 0.51/1.00 WARNING；Ladder -0.20/1.58 WARNING |
| R1 | `S3-R4-EUR-UNLIT8 001-005` | `R4_EUR_IM_SUB_FAST_D5` | `VkZAM99b` · `COMPLETED_FULL` | FAST / d5 / tr 0.06 / MT ON | 1.39 / 0.74 / 7.59% / 9.22 / 3.50% | Sharpe 1.39/1.58 WARNING；Fitness 0.74/1.00 WARNING；Ladder 0.24/1.58 WARNING |
| R1 | `S3-R4-EUR-UNLIT8 001-006` | `R4_EUR_IM_SUB_RAM_D5` | `YP8RlrKq` · `COMPLETED_FULL` | RAM / d5 / tr 0.06 / MT ON | 0.95 / 0.46 / 7.06% / 8.15 / 2.87% | Sharpe 0.95/1.58 FAIL；Fitness 0.46/1.00 FAIL；Ladder -0.37/1.58 FAIL |
| R1 | `S3-R4-EUR-UNLIT8 001-007` | `R4_EUR_IM_AVDIFF_FAST_D5` | `zqglAM6R` · `COMPLETED_FULL` | FAST / d5 / tr 0.06 / MT ON | 1.34 / 0.70 / 7.71% / 8.83 / 3.40% | Sharpe 1.34/1.58 WARNING；Fitness 0.70/1.00 WARNING；Ladder 0.24/1.58 WARNING |
| R2（推定） | `S3-R5-EUR-UNLIT-R2OF4 001-004` | `r2_news_macro_sf_d2` | `PENDING` | SLOW_AND_FAST / d2 / tr 0.06 / MT ON | — | — |
| R2（推定） | `S3-R5-EUR-UNLIT-R2OF4 001-005` | `r2_news_macro_slow_d2` | `PENDING` | SLOW / d2 / tr 0.06 / MT ON | — | — |
| R2（推定） | `S3-R5-EUR-UNLIT-R2OF4 001-006` | `r2_news_macro_fast_d3` | `PENDING` | FAST / d3 / tr 0.06 / MT ON | — | — |

### EUR `kqv6egLO`

原基线 **1.76 / 1.01 / 6.45% / 12.74 / 4.11%**。设置 FAST / d10 / tr 0.06 / MT ON。检查 —。SC / PC 0.4602 / 0.8192。日终 `PC_RESCUE`。

首轮 RAM d5 命中历史 `QPOpmK25`（1.38/0.71）；第二轮纯删目标换手包裹命中历史 `3qGmXg90`（1.72/0.97）。`783eYd31` 的实际改动为删目标换手算子再加 tail，Fitness 从 1.01 到 0.98。R5 已覆盖两腿分组的组合删减与 tail 的部分配对。剩余机制是只换风险腿并控制原新闻腿及 FAST，必要时比较与超线生产因子的共同收益来源。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| R1 | `S3-EUR-NEWS-PCRESCUE 001-000` | `neut_fast_to_ram_pc_rescue` | `DEDUP_SKIPPED` | RAM / d5 / tr 0.06 / MT ON | — / — / — / — / — | — |
| R1 | `S3-EUR-NEWS-PCRESCUE 001-001` | `subtract_tvr_decay_and_gz_ram_d5` | `9q8NWmV9` · `COMPLETED_FULL` · `QUEUED` | RAM / d5 / tr 0.06 / MT ON | 1.11 / 0.53 / 7.03% / 8.22 / 2.89% | Sharpe 1.11/1.58 WARNING；Fitness 0.53/1.00 WARNING；Ladder 1.45/1.58 WARNING；— / — |
| R1 | `S3-EUR-NEWS-PCRESCUE 001-002` | `subtract_and_crowding_pc_rescue` | `rK9ZeV59` · `COMPLETED_FULL` · `QUEUED` | CROWDING / d5 / tr 0.06 / MT ON | 0.42 / 0.13 / 8.04% / 3.18 / 1.28% | Sharpe 0.42/1.58 FAIL；Fitness 0.13/1.00 FAIL；Ladder 0.40/1.58 FAIL；— / — |
| R2 | `S3-R3-EUR-KQV-FAST 001-000` | `subtract_redundant_ts_target_tvr_decay_keep_fast` | `DEDUP_SKIPPED` | FAST / d10 / tr 0.06 / MT ON | — / — / — / — / — | — |
| R2 | `S3-R3-EUR-KQV-FAST 001-001` | `subtract_tvrdec_add_tail25_keep_fast` | `783eYd31` · `COMPLETED_FULL` | FAST / d10 / tr 0.06 / MT ON | 1.70 / 0.98 / 7.37% / 11.24 / 4.14% | Fitness 0.98/1.00 FAIL |
| R2 | `S3-R3-EUR-KQV-FAST 001-002` | `subtract_tvrdec_add_sp05_keep_fast` | `1YOrWgOK` · `COMPLETED_FULL` | FAST / d10 / tr 0.06 / MT ON | 1.66 / 0.89 / 6.91% / 10.35 / 3.58% | Fitness 0.89/1.00 FAIL；Ladder 1.40/1.58 FAIL |
| R3（推定） | `S3-R5-EUR-KQV-R3OF4 001-000` | `r3_sub_av_fast_d10` | `PENDING` | FAST / d10 / tr 0.06 / MT ON | — | — |
| R3（推定） | `S3-R5-EUR-KQV-R3OF4 001-001` | `r3_sub_av_fast_d5` | `PENDING` | FAST / d5 / tr 0.06 / MT ON | — | — |
| R3（推定） | `S3-R5-EUR-KQV-R3OF4 001-002` | `r3_sub_av_tail25_fast_d10` | `PENDING` | FAST / d10 / tr 0.06 / MT ON | — | — |
| R3（推定） | `S3-R5-EUR-KQV-R3OF4 001-003` | `r3_sub_av_tail25_sf_d10` | `PENDING` | SLOW_AND_FAST / d10 / tr 0.06 / MT ON | — | — |
| R3（推定） | `S3-R5-EUR-KQV-R3OF4 001-004` | `r3_sub_zs_fast_d10` | `PENDING` | FAST / d10 / tr 0.06 / MT ON | — | — |
| R3（推定） | `S3-R5-EUR-KQV-R3OF4 001-005` | `r3_sub_zs_tail25_fast_d10` | `PENDING` | FAST / d10 / tr 0.06 / MT ON | — | — |
| R3（推定） | `S3-R5-EUR-KQV-R3OF4 001-006` | `r3_gz_tail25_fast_d5` | `PENDING` | FAST / d5 / tr 0.06 / MT ON | — | — |
| R3（推定） | `S3-R5-EUR-KQV-R3OF4 001-007` | `r3_gz_tail25_sf_d10` | `PENDING` | SLOW_AND_FAST / d10 / tr 0.06 / MT ON | — | — |

### EUR `WjYxmdWd`

原基线 **1.65 / 1.08 / 11.70% / 9.12 / 5.34%**。设置 RAM / d0 / tr 0.06 / MT OFF。检查 —。SC / PC 0.6002 / 0.7295。日终 `PC_RESCUE`。

母本 RAM d0 的历史 PC 0.7295 对应 `maxTrade=OFF, nanHandling=ON`。本轮 d3 子代为 ON/OFF，无法把跌幅单独归因给 decay。尾裁命中历史 `O0RmpjKd`（1.24/0.71）。历史同式 FAST d5/d10 的生产设置基线为 1.57/0.94、1.55/0.92。优先查同式 RAM d0 的 ON 基线和字段合规，再谈表达式优化。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| R1 | `S3-R2-EUR-WJYX 001-000` | `decay_0_to_3_eur_unlit_earnings` | `MPdJ0Zxa` · `COMPLETED_FULL` | RAM / d3 / tr 0.06 / MT ON | 1.26 / 0.73 / 5.64% / 15.00 / 4.23% | Sharpe 1.26/1.58 WARNING；Fitness 0.73/1.00 WARNING；Ladder 1.54/1.58 WARNING |
| R1 | `S3-R2-EUR-WJYX 001-001` | `add_tail25_pc_rescue_eur_unlit_earnings` | `DEDUP_SKIPPED` | RAM / d0 / tr 0.06 / MT ON | — / — / — / — / — | — |
| R1 | `S3-R2-EUR-WJYX 001-002` | `subtract_gz_industry_eur_unlit_earnings` | `LLE05rpa` · `COMPLETED_FULL` | RAM / d2 / tr 0.06 / MT ON | 0.93 / 0.54 / 5.30% / 16.07 / 4.26% | Sharpe 0.93/1.58 FAIL；Fitness 0.54/1.00 FAIL |

### GLB `XgVdkXM5`

原基线 **2.16 / 1.90 / 12.32% / 15.78 / 9.72%**。设置 COUNTRY / d5 / tr 0.06 / MT ON。检查 EMEA 1.21/1.00 ✓。SC / PC 0.5338 / 0.7901。日终 `PC_RESCUE`。

同母本 COUNTRY d5 的 `leEoMVOA` 同时删分组去极值并加 tail，Margin +0.07 bp、EMEA 1.21→1.25；官方 PC 0.7901→0.8011、超线生产因子 28→77。这条只改善局部指标。RAM 两条跌破 Ladder。R4 的 d10 属于在前一批回收基础上的又一轮；后续若仍需结构救援，单腿改信息来源优先于继续扫 decay。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| R1 | `S3-GLB-XGVD-PCRESCUE 001-000` | `neut_country_to_ram_d5` | `GrXZgwax` · `COMPLETED_FULL` · `QUEUED` | RAM / d5 / tr 0.06 / MT ON | 2.24 / 1.67 / 14.05% / 11.10 / 7.80% | Ladder 1.54/1.58 FAIL；EMEA 1.06/1.00 ✓；— / — |
| R1 | `S3-GLB-XGVD-PCRESCUE 001-001` | `neut_country_to_ram_d10_double2` | `88VMvz9a` · `COMPLETED_FULL` · `QUEUED` | RAM / d10 / tr 0.06 / MT ON | 2.19 / 1.73 / 11.49% / 13.59 / 7.81% | Ladder 1.43/1.58 FAIL；EMEA 1.00/1.00 ✓；— / — |
| R1 | `S3-GLB-XGVD-PCRESCUE 001-002` | `subtract_gn_winz_add_tail25_cty_d5` | `leEoMVOA` · `COMPLETED_FULL` · `PC_RESCUE` | COUNTRY / d5 / tr 0.06 / MT ON | 2.11 / 1.88 / 12.88% / 15.85 / 10.21% | EMEA 1.25/1.00 ✓；0.5263 / 0.8011 |
| R2 | `S3-R4-GLB-D2PC 001-005` | `R4_GLB_LEEO_TAIL25_CTY_D10`，参照 `leEoMVOA` | `PENDING` | COUNTRY / d10 / tr 0.06 / MT ON | — | — |

### GLB `3q113gbz`

原基线 **1.93 / 1.51 / 6.76% / 22.54 / 7.62%**。设置 COUNTRY / d10 / tr 0.06 / MT ON。检查 EMEA 1.14/1.00 ✓。SC / PC 0.4249 / 0.7456。日终 `PC_RESCUE`。

与 `VkZb7a98` 属同方向的不同母本，分别记谱系。R3 与 R4 规格均在 R3 回收前定稿，合并为同一轮的并行补测。后续先对照 `XgVA7bQz` 的同簇证据，能过终检的较高 Margin 子代才有升级价值。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| R1 | `S3-R3-GLB-MGN22-RAM 001-001` | `neut_country_to_ram_d10_3q11_22bp` | `omRxR3d6` · `COMPLETED_FULL` | RAM / d10 / tr 0.06 / MT ON | 2.22 / 1.62 / 9.26% / 14.43 / 6.68% | EMEA 1.18/1.00 ✓ |
| R1 | `S3-R3-GLB-MGN22-RAM 001-002` | `subtract_gn_gz_add_tail25_ram_d10` | `LLE0EgQv` · `COMPLETED_FULL` | RAM / d10 / tr 0.06 / MT ON | 2.18 / 1.68 / 9.26% / 16.10 / 7.45% | EMEA 0.84/1.00 WARNING |
| R1 补测 | `S3-R4-GLB-D2PC 001-002` | `R4_GLB_3Q11_SUB_SP05_RAM_D10` | `PENDING` | COUNTRY / d10 / tr 0.06 / MT ON | — | — |
| R1 补测 | `S3-R4-GLB-D2PC 001-003` | `R4_GLB_3Q11_MEAN10_RAM_D10` | `PENDING` | COUNTRY / d10 / tr 0.06 / MT ON | — | — |

### GLB `VkZb7a98`

原基线 **2.10 / 1.75 / 9.47% / 18.36 / 8.70%**。设置 COUNTRY / d10 / tr 0.06 / MT ON。检查 EMEA 1.17/1.00 ✓。SC / PC 0.4613 / 0.7433。日终 `PC_RESCUE`。

首轮 R3/R4 对照同母本 RAM d10 与 tail20。若已收齐且同簇没有升级余量，保留这组隔离 tail 的对照，下一轮只考虑改变基本面腿信息。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| R1 | `S3-R3-GLB-MGN22-RAM 001-000` | `neut_country_to_ram_d10_vkzb_18bp` | `kqvzv1Ak` · `COMPLETED_FULL` | RAM / d10 / tr 0.06 / MT ON | 2.32 / 1.80 / 11.84% / 12.71 / 7.53% | EMEA 1.12/1.00 ✓ |
| R1 补测 | `S3-R4-GLB-D2PC 001-004` | `R4_GLB_VKZB_TAIL20_RAM_D10` | `PENDING` | COUNTRY / d10 / tr 0.06 / MT ON | — | — |

### GLB `npm57d9d`

原基线 **2.42 / 2.14 / 9.02% / 21.77 / 9.81%**。设置 COUNTRY / d10 / tr 0.06 / MT ON。检查 EMEA 1.08/1.00 ✓。SC / PC 0.4407 / 0.8184。日终 `PC_RESCUE`。

母本双 2；08:10 两个 RAM 变体历史终态为未观测。R4 已安排固定 COUNTRY d10 的纯化结构与 tail、signed power 组合，后续同设置补纯减法控制或换一条正交腿需先核已有指纹。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| 早期尝试 | `S3-GLB-RAM-D2-ORTHO 002-000` | `EFF65_strip_group_zscore_on_npm57d9d_dual_max_plus_RAM_d10` | `RESULTS_UNOBSERVED` | RAM / d10 / tr 0.06 / MT ON | — / — / — / — / — | — |
| 早期尝试 | `S3-GLB-RAM-D2-ORTHO 002-001` | `RAM_d10_tr08_D2_return_boost_bypass_unobs_tr06` | `RESULTS_UNOBSERVED` | RAM / d10 / tr 0.08 / MT ON | — / — / — / — / — | — |
| R1 | `S3-R4-GLB-D2PC 001-000` | `R4_GLB_NPM57_SUB_TAIL25_CTY_D10` | `PENDING` | COUNTRY / d10 / tr 0.06 / MT ON | — | — |
| R1 | `S3-R4-GLB-D2PC 001-001` | `R4_GLB_NPM57_SUB_SP05_CTY_D10` | `PENDING` | COUNTRY / d10 / tr 0.06 / MT ON | — | — |

### ASI `6XZ6ngdE`

原基线 **2.61 / 1.47 / 12.91% / 6.37 / 4.12%**。设置 COUNTRY / d0 / tr 0.08 / MT ON。检查 JPN 1.45/1.00 ✓；2Y 1.54/1.58 WARNING。SC / PC — / —。日终 `QUEUED`。

`0mx1r1zv` 保留 `ci`，同时换 RAM、d2、tr 0.06。账本 raw 2Y 1.40/1.58。另两条纯 country 构型需看稳健性。想辨识 ci 的贡献时，同一个设置下做成对的 ci／country，优先解决 2Y。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| R1 | `S3-ASI-UNLIT-OTHER 001-000` | `subtract_ci_to_country_asi_d0` | `A1eovonQ` · `COMPLETED_FULL` · `QUEUED` | COUNTRY / d0 / tr 0.06 / MT ON | 2.62 / 1.63 / 11.76% / 8.18 / 4.81% | JPN 1.37/1.00 ✓；稳健 Sharpe 2.31/2.36 FAIL；2Y 0.89/1.58 WARNING；— / — |
| R1 | `S3-ASI-UNLIT-OTHER 001-001` | `subtract_ci_to_country_asi_d3` | `88VMPMnm` · `COMPLETED_FULL` · `QUEUED` | COUNTRY / d3 / tr 0.06 / MT ON | 2.47 / 1.49 / 10.36% / 8.75 / 4.53% | JPN 1.28/1.00 ✓；稳健 Sharpe 2.16/2.22 FAIL；2Y 0.91/1.58 WARNING；— / — |
| R1 | `S3-ASI-UNLIT-OTHER 001-002` | `neut_country_to_ram_asi_d2` | `0mx1r1zv` · `COMPLETED_FULL` · `QUEUED` | RAM / d2 / tr 0.06 / MT ON | 2.51 / 1.39 / 12.71% / 6.10 / 3.87% | JPN 1.36/1.00 ✓；2Y 1.40/1.58 WARNING；— / — |

### GLB `MPdvX6br`

原基线 **2.44 / 1.82 / 20.18% / 11.12 / 11.22%**。设置 COUNTRY / d3 / tr 0.06 / MT ON。检查 EMEA 1.15/1.00 ✓。SC / PC 0.5427 / 0.6821。日终 `QUEUED`。

08:10 单变量 d10 产出双 2 `P0xkn3zx`，日终 SC_BLOCKED。与 d5、RAM 等先看实际 SC 和池内证据。迁移到 analyst120d 产出 `XgVdkXM5`，已作为新字段母本单列。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| R1 | `S3-GLB-RAM-D2-ORTHO 001-000` | `decay_3_to_5_for_TVR_le18_D2_and_PC_lt065` | `rK9ZblGj` · `COMPLETED_FULL` · `SC_BLOCKED` | COUNTRY / d5 / tr 0.06 / MT ON | 2.39 / 1.87 / 17.87% / 12.25 / 10.95% | EMEA 1.13/1.00 ✓；0.9821 / — |
| R1 | `S3-GLB-RAM-D2-ORTHO 001-001` | `decay_3_to_10_fitness_kink_D2_and_Mgn14` | `P0xkn3zx` · `COMPLETED_FULL` · `SC_BLOCKED` | COUNTRY / d10 / tr 0.06 / MT ON | 2.27 / 2.01 / 13.31% / 15.69 / 10.45% | EMEA 1.01/1.00 ✓；0.8789 / — |
| R1 | `S3-GLB-RAM-D2-ORTHO 001-002` | `neutralization_COUNTRY_to_REVERSION_AND_MOMENTUM_EFF68` | `N1LYnrzE` · `COMPLETED_FULL` · `SC_BLOCKED` | RAM / d3 / tr 0.06 / MT ON | 2.77 / 1.77 / 21.57% / 8.14 / 8.78% | EMEA 1.16/1.00 ✓；0.8339 / — |
| R1 | `S3-GLB-RAM-D2-ORTHO 001-003` | `RAM_plus_decay_5_low_TVR_low_PC` | `wp305lPp` · `COMPLETED_FULL` · `SC_BLOCKED` | RAM / d5 / tr 0.06 / MT ON | 2.71 / 1.81 / 19.26% / 8.93 / 8.60% | EMEA 1.13/1.00 ✓；0.8130 / — |
| R1 | `S3-GLB-RAM-D2-ORTHO 001-004` | `RAM_plus_decay_10_fitness_kink` | `mLdEqb12` · `COMPLETED_FULL` · `SC_BLOCKED` | RAM / d10 / tr 0.06 / MT ON | 2.61 / 1.96 / 14.82% / 11.34 / 8.40% | EMEA 1.01/1.00 ✓；0.7373 / — |
| R1 | `S3-GLB-RAM-D2-ORTHO 001-005` | `dual_max_tail_inversion_for_D2` | `1YOrodPz` · `COMPLETED_FULL` · `QUEUED` | COUNTRY / d5 / tr 0.06 / MT ON | 2.09 / 1.57 / 17.65% / 11.32 / 9.99% | Ladder 1.18/1.58 FAIL；EMEA 1.06/1.00 ✓；— / — |
| R1 | `S3-GLB-RAM-D2-ORTHO 003-003` | `transfer_MPdvX6br_lowPC_skeleton_to_anl120d_ac2` | `XgVdkXM5` · `COMPLETED_FULL` · `PC_RESCUE` | COUNTRY / d5 / tr 0.06 / MT ON | 2.16 / 1.90 / 12.32% / 15.78 / 9.72% | EMEA 1.21/1.00 ✓；0.5338 / 0.7901 |

### GLB `XgVA7bQz`

原基线 **2.29 / 1.70 / 11.05% / 12.41 / 6.86%**。设置 RAM / d10 / tr 0.06 / MT ON。检查 EMEA 1.17/1.00 ✓。SC / PC 0.4329 / 0.6655。日终 `READY`。

08:10 保持包装做基本面腿替换，`0mx1An61` 的 EMEA 实测 0.80/1.00。它的 Sharpe 提升与区域质量问题同时存在，先处理地区缺口。原母本的 READY 来自历史日终。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| R1 | `S3-GLB-RAM-D2-ORTHO 003-000` | `swap_fnd44_leg_to_low_crowding_working_capital_accruals_ac51` | `KPvWnxQp` · `COMPLETED_FULL` · `QUEUED` | RAM / d10 / tr 0.06 / MT ON | 1.99 / 1.42 / 11.16% / 11.37 / 6.34% | EMEA 0.72/1.00 WARNING；— / — |
| R1 | `S3-GLB-RAM-D2-ORTHO 003-001` | `swap_fnd44_leg_to_mscore_ac102` | `58rPLNeX` · `COMPLETED_FULL` · `QUEUED` | RAM / d10 / tr 0.06 / MT ON | 2.02 / 1.45 / 11.22% / 11.50 / 6.45% | EMEA 0.72/1.00 WARNING；— / — |
| R1 | `S3-GLB-RAM-D2-ORTHO 003-002` | `swap_fnd44_leg_to_yoon_wc_accruals_ac123` | `0mx1An61` · `COMPLETED_FULL` · `QUEUED` | RAM / d10 / tr 0.06 / MT ON | 2.40 / 1.77 / 11.18% / 12.21 / 6.83% | EMEA 0.80/1.00 WARNING；— / — |

### USA `j2onOmlZ`

原基线 **2.22 / 0.52 / 121.72% / 1.10 / 6.68%**。设置 SUBINDUSTRY / d0 / tr 0.06 / MT ON。检查 Fitness 0.52/1.00 FAIL。SC / PC —。

纯减法和虎哥残差均弱。留作短频残差反例，有信息来源或窗口机制变化才复评。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| R1 | `S3-UNLIT-USA 001-000` | `subtract_gz_subind_and_decay10` | `omRbxn3v` · `COMPLETED_FULL` · `QUEUED` | SUBINDUSTRY / d10 / tr 0.06 / MT ON | 1.06 / 0.41 / 26.00% / 2.96 / 3.85% | Sharpe 1.06/1.58 WARNING；Fitness 0.41/1.00 WARNING；— / — |
| R1 | `S3-UNLIT-USA 001-001` | `tiger04_resid_earn_insid_d10` | `3q1K8EaX` · `COMPLETED_FULL` · `QUEUED` | SUBINDUSTRY / d10 / tr 0.06 / MT ON | -0.14 / -0.02 / 15.33% / -0.43 / -0.33% | Sharpe -0.14/1.58 FAIL；Fitness -0.02/1.00 FAIL；Ladder -0.60/1.58 FAIL；— / — |

### USA `kqvE2ZNz`

原基线 **2.16 / 0.48 / 109.02% / 1.00 / 5.46%**。设置 SUBINDUSTRY / d0 / tr 0.06 / MT ON。检查 Fitness 0.48/1.00 FAIL。SC / PC —。

`MPdEJbKn` 二轮外部 d10→d2/d3 的 Sharpe 有所回升，换手由 23.07% 放大到 41.58%–49.17%，Fitness 反降。保留为快腿平滑对照，后续应拆内部平滑与全局 decay。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| R1 | `S3-UNLIT-USA 001-002` | `subtract_gz_subind_and_decay10_news_earn` | `MPdEJbKn` · `COMPLETED_FULL` · `QUEUED` | SUBINDUSTRY / d10 / tr 0.06 / MT ON | 1.20 / 0.51 / 23.07% / 3.67 / 4.23% | Sharpe 1.20/1.58 WARNING；Fitness 0.51/1.00 WARNING；— / — |
| R1 | `S3-UNLIT-USA 001-003` | `tiger04_resid_news_earn_d10` | `ake05NNv` · `COMPLETED_FULL` · `QUEUED` | SUBINDUSTRY / d10 / tr 0.06 / MT ON | -0.20 / -0.03 / 22.22% / -0.39 / -0.44% | Sharpe -0.20/1.58 FAIL；Fitness -0.03/1.00 FAIL；Ladder -0.72/1.58 FAIL；— / — |
| R2 | `S3-UNLIT-TUNE-USA 001-000` | `decay_10_to_2_usa_news_earn`，参照 `MPdEJbKn` | `1YOM6ooM` · `COMPLETED_FULL` · `QUEUED` | SUBINDUSTRY / d2 / tr 0.06 / MT ON | 1.41 / 0.43 / 49.17% / 1.84 / 4.53% | Sharpe 1.41/1.58 WARNING；Fitness 0.43/1.00 WARNING；— / — |
| R2 | `S3-UNLIT-TUNE-USA 001-001` | `decay_10_to_3_usa_news_earn`，参照 `MPdEJbKn` | `gJX27mxm` · `COMPLETED_FULL` · `QUEUED` | SUBINDUSTRY / d3 / tr 0.06 / MT ON | 1.33 / 0.43 / 41.58% / 2.09 / 4.34% | Sharpe 1.33/1.58 WARNING；Fitness 0.43/1.00 WARNING；— / — |
| R2 | `S3-UNLIT-TUNE-USA 001-002` | `neut_subind_to_industry_d2_usa_news_earn`，参照 `MPdEJbKn` | `2r9YPvJx` · `COMPLETED_FULL` · `QUEUED` | INDUSTRY / d2 / tr 0.06 / MT ON | 1.44 / 0.47 / 48.47% / 2.14 / 5.17% | Sharpe 1.44/1.58 WARNING；Fitness 0.47/1.00 WARNING；— / — |

### EUR `QPOReaYK`

原基线 **1.42 / 0.75 / 8.04% / 8.62 / 3.47%**。设置 FAST / d2 / tr 0.06 / MT ON。检查 Sharpe 1.42/1.58 WARNING；Fitness 0.75/1.00 WARNING；Ladder 0.71/1.58 WARNING。SC / PC — / —。日终 `QUEUED`。

原 1day／事件型方向的残差变体表现弱。保留为模板边界对照。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| R1 | `S3-UNLIT-EUR 001-000` | `subtract_gz_industry_eur_imb_earn` | `e7NYX97J` · `COMPLETED_FULL` · `QUEUED` | SUBINDUSTRY / d5 / tr 0.06 / MT ON | 0.96 / 0.46 / 6.33% / 9.28 / 2.93% | Sharpe 0.96/1.58 FAIL；Fitness 0.46/1.00 FAIL；Ladder 0.16/1.58 FAIL；— / — |
| R1 | `S3-UNLIT-EUR 001-001` | `tiger04_resid_eur_imb_earn` | `d5YMNO5Y` · `COMPLETED_FULL` · `QUEUED` | SUBINDUSTRY / d5 / tr 0.06 / MT ON | -0.03 / 0.00 / 10.49% / -0.16 / -0.08% | Sharpe -0.03/1.58 FAIL；Fitness 0.00/1.00 FAIL；Sub -0.06/-0.02 FAIL；Ladder -0.52/1.58 FAIL；— / — |

### EUR `pwWezbbo`

原基线 **2.80 / 1.49 / 19.99% / 5.65 / 5.65%**。设置 FAST / d0 / tr 0.06 / MT OFF。检查 —。SC / PC —。

`P0xRkZQW` 二轮 d0/d2 的 Fitness 低于 d5；COUNTRY d2 抬 Margin 同时降低 Sharpe。保留结构，有可解释的未试单腿变化再续。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| R1 | `S3-UNLIT-EUR 001-002` | `subtract_3cat_to_2cat_eur_imb_insid` | `P0xRkZQW` · `COMPLETED_FULL` · `QUEUED` | SUBINDUSTRY / d5 / tr 0.06 / MT ON | 1.52 / 0.85 / 7.65% / 10.11 / 3.87% | Sharpe 1.52/1.58 WARNING；Fitness 0.85/1.00 WARNING；Ladder 0.47/1.58 WARNING；— / — |
| R2 | `S3-UNLIT-TUNE-EUR 001-000` | `decay_5_to_0_eur_imb_insid`，参照 `P0xRkZQW` | `LLEQOpon` · `COMPLETED_FULL` · `QUEUED` | SUBINDUSTRY / d0 / tr 0.06 / MT ON | 1.47 / 0.80 / 9.78% / 7.63 / 3.73% | Sharpe 1.47/1.58 WARNING；Fitness 0.80/1.00 WARNING；Ladder 0.42/1.58 WARNING；— / — |
| R2 | `S3-UNLIT-TUNE-EUR 001-001` | `decay_5_to_2_eur_imb_insid`，参照 `P0xRkZQW` | `3q1Ng7mO` · `COMPLETED_FULL` · `QUEUED` | SUBINDUSTRY / d2 / tr 0.06 / MT ON | 1.49 / 0.82 / 8.93% / 8.46 / 3.77% | Sharpe 1.49/1.58 WARNING；Fitness 0.82/1.00 WARNING；Ladder 0.46/1.58 WARNING；— / — |
| R2 | `S3-UNLIT-TUNE-EUR 001-002` | `neut_subind_to_country_d2_eur_imb_insid`，参照 `P0xRkZQW` | `XgV0Xp3X` · `COMPLETED_FULL` · `QUEUED` | COUNTRY / d2 / tr 0.06 / MT ON | 1.38 / 0.84 / 8.17% / 11.41 / 4.66% | Sharpe 1.38/1.58 WARNING；Fitness 0.84/1.00 WARNING；Ladder -0.06/1.58 WARNING；— / — |

### EUR `legNd797`

原基线 **2.82 / 1.20 / 27.07% / 3.64 / 4.92%**。设置 SLOW_AND_FAST / d0 / tr 0.06 / MT OFF。检查 —。SC / PC —。

当前提交规格的合法两类裁剪掉分，保留历史；其他两类搭配可从原腿经济含义出发重新拆解。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| R1 | `S3-UNLIT-EUR 001-003` | `subtract_3cat_to_2cat_eur_earn_news` | `kqvwzVEL` · `COMPLETED_FULL` · `QUEUED` | SUBINDUSTRY / d5 / tr 0.06 / MT ON | 0.50 / 0.17 / 8.15% / 3.56 / 1.45% | Sharpe 0.50/1.58 FAIL；Fitness 0.17/1.00 FAIL；Ladder 0.56/1.58 FAIL；— / — |

### GLB `1YO8RAoQ`

原基线 **2.17 / 1.69 / 13.55% / 12.17 / 8.25%**。设置 COUNTRY / d5 / tr 0.06 / MT ON。检查 EMEA 1.01/1.00 ✓。SC / PC 0.5353 / 0.7458。日终 `PC_RESCUE`。

08:10 两项 RAM 方向均未观测，保留原来 `COUNTRY d5` 的基线和未观测终态；下一轮使用确实不同的合法变化前先核同簇与历史。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| 早期尝试 | `S3-GLB-RAM-D2-ORTHO 002-002` | `neutralization_COUNTRY_to_REVERSION_AND_MOMENTUM_PC_0746_rescue` | `RESULTS_UNOBSERVED` | RAM / d5 / tr 0.06 / MT ON | — / — / — / — / — | — |
| 早期尝试 | `S3-GLB-RAM-D2-ORTHO 002-003` | `RAM_plus_decay_10_jones_accruals` | `RESULTS_UNOBSERVED` | RAM / d10 / tr 0.06 / MT ON | — / — / — / — / — | — |

### GLB `O0RXGlad`

原基线 **1.90 / 1.50 / 9.13% / 16.96 / 7.75%**。设置 COUNTRY / d10 / tr 0.06 / MT ON。检查 EMEA 1.20/1.00 ✓。SC / PC 0.4251 / 0.7837。日终 `PC_RESCUE`。

08:10 两项 RAM 方向均未观测。缺回执保留为未知，后续结构假设先与已有 `XgVA7bQz` 的日频收益核重。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| 早期尝试 | `S3-GLB-RAM-D2-ORTHO 002-004` | `neutralization_COUNTRY_to_REVERSION_AND_MOMENTUM_fnd44_score_PC_rescue` | `RESULTS_UNOBSERVED` | RAM / d10 / tr 0.06 / MT ON | — / — / — / — / — | — |
| 早期尝试 | `S3-GLB-RAM-D2-ORTHO 002-005` | `EFF65_strip_group_zscore_plus_RAM_d10` | `RESULTS_UNOBSERVED` | RAM / d10 / tr 0.06 / MT ON | — / — / — / — / — | — |

### GLB `N1LdOdrg`

原基线 **2.28 / 1.49 / 22.19% / 8.56 / 9.49%**。设置 COUNTRY / d5 / tr 0.06 / MT ON。检查 EMEA 1.15/1.00 ✓。SC / PC 0.5066 / 0.7691。日终 `PC_RESCUE`。

换入既有两腿骨架得到 `zqgl5XeO`，本轮同步观察 Ladder。后续同设置只替换一条字段，以免把模板迁移和缩放混在一起。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| R1 | `S3-GLB-RAM-D2-ORTHO 003-004` | `transfer_MPdvX6br_lowPC_skeleton_to_N1LdOdrg_pair` | `zqgl5XeO` · `COMPLETED_FULL` · `QUEUED` | COUNTRY / d5 / tr 0.06 / MT ON | 2.17 / 1.73 / 13.71% / 12.76 / 8.74% | Ladder 1.58/1.58 FAIL；EMEA 1.13/1.00 ✓；— / — |

### GLB `e7NMQ7wE`

原基线 **2.37 / 1.90 / 18.13% / 12.88 / 11.67%**。设置 COUNTRY / d10 / tr 0.06 / MT ON。检查 EMEA 0.98/1.00 WARNING。SC / PC — / —。日终 `QUEUED`。

换骨架得到 `QPOwnm6W`。需要回看 EMEA 的原始值与当次门槛，先做一组可归因的小范围对照。

| 母本轮次 | 作业与序号 | 实际改动标识 | 子代与状态 | 设置 | S / F / TVR / M / R | 检查与 SC / PC |
|---|---|---|---|---|---|---|
| R1 | `S3-GLB-RAM-D2-ORTHO 003-005` | `transfer_MPdvX6br_lowPC_EMEA_pass_skeleton_to_60d_lowPC_leg` | `QPOwnm6W` · `COMPLETED_FULL` · `QUEUED` | COUNTRY / d5 / tr 0.06 / MT ON | 2.24 / 1.73 / 17.34% / 11.90 / 10.32% | EMEA 0.94/1.00 FAIL；— / — |

## 取数与边界

查询使用广州 `data/wq_v2_ledger.db` 的只读连接，对照 `managed_jobs`、`sim_tasks`、`job_os_daily_final`、各作业规格和回收报告。未运行新回测、相关性检测、打标或提交。广州仍可按已有队列自主处理。计划模板只完成本地静态和历史指纹核对。
