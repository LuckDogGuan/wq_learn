# 2026-12-12 AGY 补做模板复盘

## 触发与统计口径

本轮 36 小时复盘已到期。广州双环记录最后一次人工刷新为 12 月 9 日 08:20 CST，生产记录仍为 GOOD 25、UNVERIFIED 49、黑榜 26、游标 8/8。本机 `cadence_state.json` 的 `last_sprint_run_id=unit_test_run` 来自测试使用默认路径，不能作为生产完成证据。根因见 `test_agy_autopilot_and_mix.py` 中对 `AutopilotConfig` 的构造及生产启动器写入节律状态的条件。

20:55 CST 左右读取广州生产 `wq_v2_ledger.db`，从上次审计观察点 12 月 9 日 08:13 CST 起，保留 `NORMAL`、D1、`COMPLETED_QUICK`、Sharpe 非空且通过 `is_blind_stage12_task` 的 9,242 条。双环内 9,177 条，另 65 条有模板 ID 但不在双环。用 `|Sharpe|` 给盲筛线索排序，负向线索仍需测同坐标反向。黑榜判定用历史累计样本，复用 `evaluate_stage12_template_status`。

## 模板收口

| 坐标 | 模板 | 新窗口绝对 Sharpe ≥ 1.25 | 累计绝对 Sharpe ≥ 1.25 | 处置 |
| --- | --- | ---: | ---: | --- |
| GLB / TOPDIV3000 | `REG-GLB-04` | 22/117（18.8%） | 23/184（12.5%） | 下一轮同坐标优先 |
| GLB / TOPDIV3000 | `REG-GLB-06` | 21/117（17.9%） | 22/182（12.1%） | 下一轮同坐标优先 |
| GLB / TOPDIV3000 | `REG-GLB-05` | 19/121（15.7%） | 20/185（10.8%） | 保留作对照 |
| GLB / TOPDIV3000 | `REG-GLB-01` | 20/129（15.5%） | 21/185（11.4%） | 保留作对照 |
| USA / TOP3000 | `REG-USA-02`、`REG-USA-03` | 各 5/70（7.1%） | — | 延续双模板对照 |
| ASI / MINVOL1M | `SPC-NEW-ASI-01` | 5/28（17.9%） | — | 继续收样 |

EUR/TOP1200 本期没有单模板满 20 条，沿用现有轮动。未发现活跃双环候选达到新增黑榜条件。`REG-GLB-04`、`REG-GLB-06` 等已达到仓库晋升数值门槛，地区排序仅应用于本次有证据的坐标。

## 候选字段池

下表从广州的 D1 元数据按 `dateCreated` 降序、覆盖率 ≥0.80、所在坐标的台账未记录为主字段、每数据集先取一条筛出。覆盖率为字段元数据 `coverage`。全部来自 12 月 5–8 日已登记快照。GLB 剩余最高排序的两个未作主字段条目分别为币种码和 CUSIP 标识，本轮去掉。

| 坐标 | 可用于下一轮验证的字段 | 日期 / 覆盖率 |
| --- | --- | --- |
| EUR / TOP1200 | `probability_label0_5quantile_20day_eur_ohlcma`（`dl_riskfree_returns`）；`revenue_y1_estimate_skewness`（`analyst_factor_signals`） | 2026-03-01 / 1.0000、0.9321 |
| USA / TOP3000 | `secondary_sentiment_average_value`（`news81`）；`prob_quantile_3_bucket_1_20day_return`（`earnings_chart_dl`） | 2026-03-01 / 1.0000、1.0000 |
| ASI / MINVOL1M | `ascending_scallop_similarity_minimum_h40w`（`continuation_score`）；`secondary_sentiment_middle_value`（`news_sentiment_transfer`） | 2026-03-01 / 1.0000、0.9592 |

已补做模板证据整理和字段候选池。广州生产游标与环顺序待真实轮动批次采用时推进，节律状态以该轮执行证据为准。点塔精修通过 [GLB JobOS 入队回执](../specs/20261212_glb_d2_tower/receipt.json) 追踪。
