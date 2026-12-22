# 稳健性（2Y / 阶梯 / 子区 / 集中度 / 跨池迁移）

> 所属索引：[分类专题总览](README.md)｜权威源：[rules.jsonl](../rules.jsonl)｜收录规则：**8** 条（更新：`2026-12-22`）

## `migration-region-universe-revalidate`
- **等级与状态**：`hypothesis` · `observational` · 置信度 `medium` · 状态 `hypothesis` · 适用范围：delay=1；platform_stage=DISCOVERY,SIMULATION,QUALITY_GATES
- **核心规则**：同 Region 换 Universe 可以用较小验证矩阵起步，但仍需重测；跨 Region 迁移必须重新核对市场结构、字段可用性、operator signature、中性化和完整门槛，不能直接复用参数甜点。
- **复用指引**：把迁移视为新实验；AI 可根据机制缩小矩阵，但必须说明为何可缩小以及当前证据盲区。
- **反例与代价**：['USA TOP3000/TOP1000 的平滑复测未修复 2Y/RN', 'GBR 旧 Antigravity miner 曾假设不存在/错误 Universe，需 live 纠正']

## `cnhkmcp-isladder-threshold-ladder`
- **等级与状态**：`time_sensitive` · `secondary_claim` · 置信度 `high` · 状态 `time_sensitive` · 适用范围：delay=1；goal_program=REGULAR；platform_stage=SUBMISSION_CHECK
- **核心规则**：常规 Alpha 的 IS-Ladder（Check-IS-Sharpe）从 N_YEARS=2 起逐窗迭代：全历史 Sharpe < FAIL_THRESHOLD 直接 FAIL；否则 Sharpe[N] < FAIL_THRESHOLD 判 FAIL，Sharpe[N] > PASS_THRESHOLDS[N] 判 PASS，夹在两者之间则 N+1 继续。D1 门槛：FAIL 1.59；2–5Y 2.38、6Y 2.22、7Y 2.06、8Y 1.90、9Y 1.74、10Y 1.59；D0 对应 2.69 / 3.96 / 3.64 / 3.33 / 3.17 / 2.85 / 2.69。比较符为严格 < / >，恰落阈值上属未决等值情形。
- **复用指引**：提交检查报 IS_LADDER_SHARPE 失败或需复盘某窗口为何 PASS/FAIL 时，用本表逐窗重建；先核对当前平台消息，再决定改单轴。
- **反例与代价**：["source 282 自身 Sharpe 阈值表写 consultant D1 '> 1.58'，而同一文 IS-Ladder 表 D1 FAIL_THRESHOLD=1.59；两数并存，不静默取一", 'source 282 的 0.75/0.85/1.0×ISLadder 状态消息乘数是另一套数值角色，不能与低换手 0.85 混用', 'Help Center 5967408287511 说明 ISLadder 阈值是专有内部计算，公开 FAQ 数字不可当作阈值来源']

## `cnhkmcp-atom-2y-sharpe-alternate-route`
- **等级与状态**：`time_sensitive` · `secondary_claim` · 置信度 `medium` · 状态 `time_sensitive` · 适用范围：delay=1；goal_program=REGULAR；platform_stage=SUBMISSION_CHECK
- **核心规则**：ATOM/Single Dataset Alpha 跳过 IS-Ladder，改为只考核最近 2 年平均 IS Sharpe。cnhkmcp 4.3.18 内两张表冲突且未裁决：source 1157 为 D1 2.38 / D0 3.96；source 1322 为非 CHN D1 1.59 / D0 2.69、CHN D1 2.08 / D0 3.50。两表均保留，不平均、不任选其一；1157 另附的低换手 0.85 注记是否适用于 2Y 门槛未决。
- **复用指引**：先做 ATOM 血缘判定；命中 ATOM 时列出 1157/1322 冲突表与项目 1.58，要求当前平台核验，不擅自选表。
- **反例与代价**：['把 1322 的 1.59 与 1157 的 2.38 平均成 1.985 属编造', '1322 开头把 ATOM 与 Power Pool 并列只针对 IS-Ladder 豁免表述，不能据此推断 ATOM 豁免 Prod-correlation', 'source 6 的 9 字段分组豁免与 1157/1322 的 6 字段清单冲突，需逐项标明']

## `gating-top3000-to-top2000-loses-sharpe`
- **等级与状态**：`scope_specific` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：region=USA；universe=TOP3000,TOP2000；delay=1；goal_program=REGULAR；field_type=MATRIX；operators=signed_power；platform_stage=SIMULATION,QUALITY_GATES
- **核心规则**：在 USA 把为 TOP3000 打造的 O0MKo82R（S=2.62）迁到 TOP2000 并加 signed_power(2.0..2.5) 规避子池失败，Sharpe 反而掉到 1.65–1.84、Fitness 0.79–0.91 且触发 IS_LADDER_SHARPE FAIL；该 Alpha 收益集中在 TOP3000 中小盘腿，换池前须重新验证池依赖。
- **复用指引**：USA 迁池前先判 retest：查 TOP3000 小中盘依赖并做目标池完整门槛；若失 Sharpe 则 reject 该迁池写法。
- **反例与代价**：['EFF-82：USA/TOP2000 的 78vOeL8L S/F 1.78/1.75 M=19.3bp PC=0.6504，说明 TOP2000 也能产出冠军，但那是另一构造', 'md 跨区 model238 反例：同数据集 EUR/TOP2500 与 USA/TOP3000 表现不同，迁移需独立验证']

## `workflow-project-chn-permanent-exclusion`
- **等级与状态**：`scope_specific` · `secondary_claim` · 置信度 `high` · 状态 `active` · 适用范围：region=CHN；universe=TOP2000U；delay=1；goal_program=REGULAR；field_type=MATRIX；platform_stage=SCREENING,SIMULATION,SUBMISSION_CHECK
- **核心规则**：项目当前 D1 研究范围对 CHN 永久排除：不回测、不核对阈值冲突、不计入候选；反例库对 CHN 的实证提示是归因记录稀少、TOP2000U 借券成本会使正反双负且禁止凭历史负 S 自动翻号。
- **复用指引**：遇到 CHN 直接判 reject（不回测、不计候选、不核对阈值）；若用户显式变更策略，再按新授权重新评估。
- **反例与代价**：['md CHN 行仍建议 IND/DEU/KOR/HKG/AMR/CHN 以简单基准作首轮，并被当前 campaign 的 CHN 永久排除覆盖；如策略变化需显式复核', '现有 cnhkmcp 阈值条目中的 CHN 2.07/3.49 与 2.08/3.50 冲突无需在排除期内核对']

## `asi-robust-checks-three-independent-axes`
- **等级与状态**：`scope_specific` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：region=ASI
- **核心规则**：ASI 区域的 Robust Universe Sharpe、Robust Universe Returns 与 Japan Sub-market Sharpe 是三项独立检查，精修须按具体失败项分类处置，不得笼统归为「Robust 失败」。
- **复用指引**：读取具体失败项名称后分流：日本子市场拖累优先查 COUNTRY 中性化与局部字段覆盖，整体 Robust 失败查换手/平滑/离群值。
- **反例与代价**：未区分具体失败子项时，通用调参常对日本单市场失效无能为力

## `subuniverse-and-weight-diagnosis-order`
- **等级与状态**：`cross_region_observed` · `observational` · 置信度 `medium` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：Sub-universe Sharpe 过低或权重过度集中的标准排查顺序：先查覆盖率与缺失（换字段/小窗回填）→ 压极值（rank/group_rank/截断）→ 降权重集中（短窗 hump 或 ts_decay_linear）→ 核对中性化 → 仍失败则果断换池或止损。
- **复用指引**：严格按「覆盖→极值→集中度→中性化」单轴依次验证，换 2 个杠杆仍无明显改善即止损。
- **反例与代价**：在低流动性小票集中度极高时，盲目换更窄池或叠加高幂次可能反而导致双双失败

## `combo-component-os-overlap-and-redundancy`
- **等级与状态**：`cross_region_observed` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：判定组合/SuperAlpha 的 OS 失效前须先核对组件 OS 起算日与回测区间是否重叠（无重叠时 OS=0 非策略失效）；且组合组件并非越多越好，剔除同源高相关腿、精简为更少更优正交腿常能同时抬升 Sharpe/Fitness/Margin 并降换手。
- **复用指引**：先查各组件 OS 起算日覆盖区间；再算组件两两日频 PnL 相关，优先做减法删去同源冗余腿而非堆砌数量。
- **反例与代价**：若多条腿源自同一字段族，组内日 PnL 相关偏高（如中位数 ~0.46），叠加反而稀释组合质量
