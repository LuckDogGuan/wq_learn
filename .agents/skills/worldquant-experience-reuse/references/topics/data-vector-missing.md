# 数据质量、VECTOR、缺失回填与时效

> 所属索引：[分类专题总览](README.md)｜权威源：[rules.jsonl](../rules.jsonl)｜收录规则：**3** 条（更新：`2026-12-22`）

## `data-eur-low-coverage-nanhandling-maxtrade-ceiling`
- **等级与状态**：`scope_specific` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：region=EUR；universe=TOP1200；delay=1；goal_program=REGULAR；dataset=earnings_sent_matrix,model39；fields=mdl39_score；field_type=MATRIX；neutralization=REVERSION_AND_MOMENTUM,FAST,SECTOR,COUNTRY；platform_stage=SIMULATION,QUALITY_GATES
- **核心规则**：EUR/TOP1200 低覆盖率字段（earnings_sent_matrix 约 50.6% 覆盖）必须保持 nanHandling=ON；关闭 nanHandling 会使 RAM Sharpe 从 1.65 掉到 1.24–1.26。当基线依赖 maxTrade=OFF 才能维持 T>11% 与 Fitness>=1.0 时，S34 强制 maxTrade=ON 下经 FAST/RAM/SECTOR/COUNTRY 仍卡 F<=0.97、Lad<=1.09，应止损退库，不再追加变体。
- **复用指引**：低覆盖字段先判 retest：保持 nanHandling=ON 并单轴测 maxTrade；若 mt=ON 下 Fitness<=0.97 且 Ladder 也卡，判 reject 退库。
- **反例与代价**：['INEFF-74 中 FAST+nanOFF 3q188z8g 虽 S=1.61 但 Lad=0.99 WARN；历史 FAST+nanON pwWpln7o 2.07/1.32 Lad=1.20 WARN，仍不如 RAM+nanON WjYxmdWd 1.65/1.08 Lad=2.24 PASS', 'md 第 66 行：EUR earnings_sent_matrix 约50.6%覆盖，nanHandling 需与回填方式一起对照']

## `sparse-field-light-preprocessing`
- **等级与状态**：`cross_region_observed` · `observational` · 置信度 `medium` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：对原本稀疏的事件或新字段叠加密集差分、长回填或复杂多层预处理会严重稀释原始信号；稀疏字段更适合作为条件门控或轻预处理输入，且 group_backfill、days_from_last_change、ts_count_nans、last_diff_value 各司其职。
- **复用指引**：先查字段覆盖率与更新频率；稀疏字段优先轻预处理或作条件门控，需要时效信息时显式利用 days_from_last_change / last_diff_value。
- **反例与代价**：长窗 ts_backfill 虽抬高覆盖，但会把陈旧过期信息反复广播并拉高同族相关性

## `no-future-backfill-and-ast-field-extraction`
- **等级与状态**：`universal_by_definition` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：预期修正与财报类信号须确认字段定义与发布日期（point-in-time），严禁用未来财报值回填过去；从表达式提取字段与数据集归属须基于 AST 排除算子/关键字，且金字塔类目归属以平台 Alpha 详情匹配结果为准。
- **复用指引**：所有表达式字段统计走 AST 白名单剥离算子与参数名；平台类目与主题资格以实时详情与当期公告为准。
- **反例与代价**：直接用正则抽单词常把 hump/vec_avg/last_diff_value 误当字段名导致数据集查询静默为空；分组字段（country/sector/subindustry 等）不新增 Category
