# GLB/D1 TOPDIV3000 流动性 Alpha 研究笔记

2026-12-10 读取 Steven 和 Phi 在 BRAIN 社区推荐的专题及其全部 5 篇帖子。适用坐标为 `GLB / TOPDIV3000 / D1`。活动窗口、排程和倍率证据见 [D1 主题优先排程](../整理与研究/workflow/D1_THEME_PRIORITY_CALENDAR.md)。[Liquid Specialization 专题](https://support.worldquantbrain.com/hc/en-us/community/topics/43665628449175-Liquid-Specialization)

**下一轮补库先回查 `chart_cnn_alpha`、`model135`、`model138`**，再从 `intraday_pv_feats` 补短周期候选。先确认目标池可用性、覆盖、`theme=true` 和倍率，再选少量字段验证。`dl_riskfree_returns` 接续已有专项，`global_seasonal_model` 留作 EMEA 短板对照。 [数据集统计原帖](https://support.worldquantbrain.com/hc/en-us/community/posts/43665640199063-ROBUST-DATASETS-FOR-LIQUID-UNIVERSE) · [DLRFR 专项](../agy_os_autopilot/specs/20261210_glb_dlrfr_emea_v2/PLAN.md) · [优化台账 INEFF-56](../agents/OPTIMIZATION_LEDGER.json)

## 数据集表怎么用

作者在约 9,000 只股票的 `GLB / MINVOL1M` 宽池上，用简单单字段模板、20 日回填和 `COUNTRY` 或做过单位处理的 `INDUSTRY` 中性化筛选。原文标注样本为 2014–2023（9 年），另建议复查 2023–2024 SemiOS。表内 `覆盖≥4,000` 是满足该持仓数条件的字段比例，条件按 `long_count + short_count` 计算。`子池 Sharpe ≥0.8` 是历史模板命中率，可以作为高流动性子池迁移的初筛线索。`约束 Sharpe` 对应 MaxTrade 约束表现，`风险中性 Sharpe` 对应风险中性化表现。地区列可帮助判断收益是否偏在 AMER、APAC 或 EMEA。新增候选的 TOPDIV3000 字段覆盖、D1 表现和倍率仍待实读。 [数据集统计原帖](https://support.worldquantbrain.com/hc/en-us/community/posts/43665640199063-ROBUST-DATASETS-FOR-LIQUID-UNIVERSE)

| 研究数据集 | 样本字段数 | 覆盖 ≥4,000 | 子池 Sharpe ≥0.8 | 约束 Sharpe ≥0.8 | 风险中性 Sharpe ≥0.8 | AMER / APAC / EMEA Sharpe ≥0.5 |
|---|---:|---:|---:|---:|---:|---:|
| `chart_cnn_alpha` | 1,041 | 100% | 40% | 73% | 52% | 61% / 78% / 62% |
| `model135` | 137 | 100% | 36% | 43% | 41% | 72% / 60% / 69% |
| `model138` | 240 | 100% | 27% | 61% | 75% | 60% / 78% / 82% |
| `intraday_pv_feats` | 586 | 97% | 17% | 20% | 40% | 29% / 48% / 48% |
| `dl_riskfree_returns`（已有专项） | 57 | 100% | 72% | 75% | 95% | 70% / 89% / 72% |
| `global_seasonal_model`（已有对照） | 690 | 98% | 41% | 62% | 50% | 66% / 73% / 55% |
| `pv1`（对照） | 17 | 100% | 6% | 24% | 65% | 59% / 71% / 41% |

- **同池实测优先。** `dl_riskfree_returns` 已有较强候选，专项记录中 EMEA 最接近过线的样本为 0.92。`global_seasonal_model` 在已观察的 16 条单集 FULL 对照中，EMEA 只有 0.06–0.24，且已测过 `INDUSTRY` 和 `COUNTRY`。保留这些证据用于选题，避免重复测试相同的信号族和设置。 [DLRFR 专项](../agy_os_autopilot/specs/20261210_glb_dlrfr_emea_v2/PLAN.md) · [优化台账 INEFF-56](../agents/OPTIMIZATION_LEDGER.json)
- 现有补筛名单的 10 个数据集，在这张历史单字段表里的 `子池 Sharpe ≥0.8` 都是 0%。其中多组只有 3–19 个历史字段。继续用现有轮次做对照，等 `TOPDIV3000 / D1` 同口径收口后再调整优先级。`analyst_consensus` 历史子池列也是 0%，仓库此前仍查到该集有当期主题标记的字段，说明两者需要分别核对。 [数据集统计原帖](https://support.worldquantbrain.com/hc/en-us/community/posts/43665640199063-ROBUST-DATASETS-FOR-LIQUID-UNIVERSE) · [仓库开窗回读记录](../整理与研究/records/experiments/GLB_TOPDIV3000_THEME_AND_QUOTA_20261206.md#2026-12-07-开窗回读与排序偏差)
- `pv47` 和 `model243` 的子池命中率均为 100%，样本分别只有 2 和 8 个字段，留作小样本观察。`option4`、`option8` 一类通常要用两个字段才能成信号，可用同数据集双字段另做对照。`techindi_model` 继续按本期排程排除。`model77` 在原帖发布时因数据问题被剔除，考虑恢复前先查平台状态。 [数据集统计原帖](https://support.worldquantbrain.com/hc/en-us/community/posts/43665640199063-ROBUST-DATASETS-FOR-LIQUID-UNIVERSE)

## 五篇帖子里的实操要点

- **把子池、约束及风险中性结果一起用于初筛**。作者在答疑里优先建议换信号实现以降低相关性，并提醒混入低倍率 Pyramid 数据可能压低最终倍率。当前主题资格以本期字段及完整 Alpha 检查为准。 [数据集统计与作者回复](https://support.worldquantbrain.com/hc/en-us/community/posts/43665640199063-ROBUST-DATASETS-FOR-LIQUID-UNIVERSE)
- **优先找有明确可用时间的信号**，包括价量、新闻、情绪、期权、财报、分析师更新或订单流。按 D1 核对实际可用时间。用同一表达式先看宽池里的流动性子集，再在目标池直接复验。指南建议对照较宽股票池、不同成本或约束与留出期，检查覆盖和集中度。检查表以有效股票覆盖 90%+ 为目标，`rank`、`sign` 后表现衰减超 70%，或留出期衰减超 50%，需要复查过拟合。 [流动性 Alpha 研究指南](https://support.worldquantbrain.com/hc/en-us/community/posts/43898627018391-Guide-to-Liquid-Universe-Research-and-Building-Robust-Liquid-Alphas)
- **低覆盖字段可参考作者的探索口径**。作者用 `long_count + short_count` 约 50% 作个人探索下限，配合回填，并举 TOP500 至少 250 只的例子。把它作为观察低覆盖事件字段的参考，指南的 90% 则用于评价覆盖质量。两者均为研究建议。答疑中关于 Fitness、收益和 PC 的数字来自 USA/EUR 主题语境，本仓库继续按现有终检规则处理达标和 Double-2 候选。 [专题答疑](https://support.worldquantbrain.com/hc/en-us/community/posts/43665687337367-FEEL-FREE-TO-DISCUSS-AND-ASK-QUESTIONS-ABOUT-LIQUID-UNIVERSE)
- **做行业中性化前先处理币种差异**。作者认为 `INDUSTRY` 可能改善跨国同业及跨市场多地上市证券的头寸一致性，帖子未附量化对照。GLB 原币金额先转换为跨国可比口径，例如用单字段时序排名或使用同币种字段构造无量纲比率，再固定表达式做中性化对照。 [TOPDIV3000 行业中性化](https://support.worldquantbrain.com/hc/en-us/community/posts/45402262900375-INDUSTRY-NEUTRALIZATION-IN-TOPDIV3000-MAY-HAVE-HIGHER-YIELD) · [BRAIN 跨币种处理](https://support.worldquantbrain.com/hc/en-us/community/posts/19381139332503--GLB-Theme-On-Dealing-With-FX-In-Multi-Currency-Regions)
- **字段列表齐全后还要核对覆盖**。字段数差异帖的发帖人后来确认遇到了限流。回帖给出 ASI 实例，列表一致，目标池的零覆盖字段却更多。实际筛选时核对分页完整性、目标池标的覆盖、日期覆盖及回填后的持仓数。 [字段可用性讨论](https://support.worldquantbrain.com/hc/en-us/community/posts/44923400854167-Why-Do-More-Liquid-Universes-Have-Fewer-Available-Data-Fields)

## TODO

- [ ] **P0 · 建目标池短名单。** 用 Data Explorer 或字段 API，在 `GLB / TOPDIV3000 / D1 / EQUITY` 回查上表前 4 个候选集的字段类型、标的覆盖、日期覆盖、主题标记和当期 Pyramid。每个数据集先选 1–2 个经济含义清晰的字段，记录查询日期、字段 ID、潜在合并倍率，按现有排程排序。
- [ ] **P1 · 与既有名单做同口径 QUICK。** 下次补库时为短名单及现有名单对照字段使用相同窗口、模板和初筛设置，比较单字段水平与变化，保留有依据的正反方向。记录已观察结果数、Sharpe、Fitness、Margin、换手和覆盖，按数据集统计晋级率，未观测批次单独记录。
- [ ] **P1 · 测行业中性化。** 从晋级 Stage 3–4 的字段挑 1–2 个已具备跨币种可比性的信号，保留原设置基线，固定表达式、窗口及其他参数，单轴比较 `INDUSTRY`、`COUNTRY`。回收 Margin、约束 Sharpe、风险中性 Sharpe、地区表现和权重集中度，记录有效或无效。
- [ ] **P2 · 对入围 Alpha 补 FULL 稳健性证据。** 固定表达式做更宽 GLB 池和目标池对照，检查子池 Sharpe、近两年或留出期、`rank`/`sign` 衰减与约束后的表现。记录两边的有效持仓，避免把覆盖变化解读成信号衰减。回读 `MATCHES_THEMES`、`MATCHES_PYRAMID`，按最终实得倍率及现有 RA、SC、正交、PC 和同簇 Margin 规则处理。

首轮优先保留单数据集实现以便验证 3× 条件。每条信号仍最多两类数据，回测与终检沿用仓库现有门禁。记录建议放回 [主题实验记录](../整理与研究/records/experiments/GLB_TOPDIV3000_THEME_AND_QUOTA_20261206.md)。
