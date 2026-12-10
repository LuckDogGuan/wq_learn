# D1 主题优先排程

活动按生效日期登记。日期以公告的纽约时间为准，上海时间用于安排派发。每次选题、补队、地区切换或晋级，先检查对应窗口是否可执行。

## 活动时间表

| 纽约活动窗口 | 上海时间 | 路线与坐标 | 适用条件和优先级 |
|---|---|---|---|
| **2026-12-07 至 2027-01-03**，含首尾两日 | **2026-12-07 13:00 起，2027-01-04 13:00 截止** | 全线主题最高优先 · `GLB / TOPDIV3000 / D1` | 合格 Alpha 为 Theme **2×**；合格 RAA Child 或使用至少一个平台标记低使用率/`theme=true` 字段的单数据集 Alpha 可到 **3×**（合并 Pyramid 达 **3.2×–3.4×**）。剔除 `techindi_model` 与低覆盖 `finnews_nlp_scores`（最高覆盖 46.2%，留观察池）。JobOS 自动以 `priority=1` 排在所有普通地区任务之前，默认维持 **8–10 天总队列（目标 9 天 = 43,200 条，其中主题常备 ~6 天 = 28,800 条）**，总余量 **< 3 天（或主题余量 < 2 天）** 时自动补入新一波高倍率主题批次。 |
| 10 数据集+官方 3× 扩容 | **2026-12-07 14:00 起持续运行至 2027-01-04** | JobOS · 单批 4 条 / 每作业 128 条 QUICK + 自动晋级 S3/4 FULL | 首选推荐五集 `analyst10 → news36 → model307 → other327 → other546` + 对照五集 `fundamental44 / model140 / model170 / other635 / stock_cluster_dl` + 官方 `theme=true` 高覆盖 3× 字段（实盘已验 333 个达标字段，其中 125 个 3× 候选：49 个 3.4×、76 个 3.3×、171 个 2.4×）。主题 `Sh>=1.25, Fit>=0.55` 种子立即以 `priority=1` 抢占晋级 FULL 核验 `MATCHES_THEMES`。 |

[BRAIN 活动公告](https://platform.worldquantbrain.com/messages/announcements) · [GLB 主题字段筛选](https://platform.worldquantbrain.com/data/data-fields?delay=1&instrumentType=EQUITY&region=GLB&theme=true&universe=TOPDIV3000)

## 候选怎么排

1. **先定候选范围。** 适用于所有路线。按路线门槛、地区授权和用户排除项确定可跑范围。按公告确认主题有效期、账户适用性、Region、Delay、Universe、Alpha 类型及字段条件。用户明确指定运行顺序时，按该顺序在允许范围内执行。
2. **再按完整 Alpha 的最终倍率降序。** 本表的最终倍率指 Theme 与 Pyramid 的合并质量倍率，计算为 `1 + Σ(实际适用倍率 − 1)`。同一活动取实际命中的一个档位。单条 Alpha 混用多个 Pyramid 时，Pyramid 项取最低有效倍率，再参与合并。例：Theme 3×、Pyramid 1.3× 合并为 **3.3×**；Theme 2×、Pyramid 1.4× 合并为 **2.4×**。 [官方主题概览](https://platform.worldquantbrain.com/learn/documentation/themes/overview-themes) · [合并与取低规则](https://support.worldquantbrain.com/hc/zh-cn/community/posts/43529198653719)
3. **回测前用有证据的预估，回测后以实读重排。** 用公告、官方 Theme 字段和当日 Pyramid 倍率估算。3× 字段条件应由官方 Theme 筛选回读佐证。完整 Alpha 回测后，核对适用倍率及 `MATCHES_THEMES`、`MATCHES_PYRAMID`，再决定晋级。倍率相同，优先安排较早到期且来得及收口的活动，再看同口径产出和字段质量。进入终检仍按项目的 RA、SC、正交、PC 和同簇 Margin 规则。
4. **地区难易只兜底。** 无活动加成时继续按可用 Pyramid 倍率排序。排除后没有证据支持的高倍率候选时，再按地区和类别的有效回收、过线率、字段覆盖、流动性及终检成本安排。

## 2026-12-07 至 2027-01-03 · GLB 补筛名单

Steven 和 Phi 推荐的 [流动性研究笔记与补筛 TODO](../../official_guides/GLB_TOPDIV3000_LIQUID_RESEARCH_20261210.md) 收录了宽池历史统计、可补查的数据集和 TOPDIV3000 同口径复验安排。

下表是首批以外的补筛依据，也保留首批数据集用于纵向对照。Pyramid 为 **12 月 7 日开窗前**实查快照。列中的 2× 合并值以完整 Alpha 匹配普通主题档为前提。某字段确认拥有 3× 资格后，按实际可得合并倍率重排。

| 数据集 | 类别 | 可先看的字段 | 标的覆盖 / 日期覆盖 | Pyramid | 2× 档合并预估 |
|---|---|---|---:|---:|---:|
| `analyst10` | Analyst | `anl10_cpsfy2_pred_surps_v1_6286` | 100% / 100% | 1.4× | 2.4× |
| `fundamental44` | Fundamental | `fnd44_working_capital_accruals` | 84.8% / 95.1% | 1.4× | 2.4× |
| `model140` | Model | `mdl140_qes_sinc_neut` | 95.3% / 95.1% | 1.3× | 2.3× |
| `news36` | News | `mws36_sentiment_positive_confidence` | 81.3% / 95.1% | 1.3× | 2.3× |
| `model307` | Model | `mdl307_sales_pct_eu_30` | 89.2% / 100% | 1.3× | 2.3× |
| `model170` | Model | `recent_earnings_momentum_score` | 100% / 90.0% | 1.3× | 2.3× |
| `other327` | Other | `oth327_sirc_sl` | 96.0% / 95.1% | 1.2× | 2.2× |
| `other546` | Other | `oth546_busnet_strength` | 83.1% / 95.1% | 1.2× | 2.2× |
| `other635` | Other | `headline_sentiment_score` | 82.5% / 100% | 1.2× | 2.2× |
| `stock_cluster_dl` | Other | `principal_component_features_12` | 100% / 95.1% | 1.2× | 2.2× |

`analyst10`、`fundamental44` 是补充研究数据集，按公告和完整 Alpha 核对其主题适用倍率。补筛先看单数据集，混合类别遵守每条 Alpha 最多两类上限。

## 调整入口

换主题时先更新活动时间表，再更新对应日期下的候选顺序、倍率证据与下一次派发时间。保留已结束窗口的执行台账。排程表用于本地维护计划，实际生效状态以 JobOS 队列、定时器和读回结果为准。
