# 研究方法论、对照纪律与平台语义

> 所属索引：[分类专题总览](README.md)｜权威源：[rules.jsonl](../rules.jsonl)｜收录规则：**17** 条（更新：`2026-12-22`）

## `math-abs-intermediate-sign`
- **等级与状态**：`universal_by_definition` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：operators=abs
- **核心规则**：abs(x) 在定义域内产生非负中间值，但不能单凭该节点断言最终表达式或投资组合必然单边暴露。
- **复用指引**：先画清后续算子与持仓构造，再判断暴露；不要把 abs 当作绩效或单边性的经验保证。
- **反例与代价**：['后续 negation、subtract、neutralization 或组合可恢复有符号输出']

## `math-log-domain-before-skew`
- **等级与状态**：`universal_by_definition` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：operators=log
- **核心规则**：把 log 当作右偏数据候选变换前，必须先确认算子变体、定义域、零负值和缺失值处理；其对 Sharpe 或稳定性的效果仍需回测。
- **复用指引**：先做域检查和缺失值计划，再把 log 与原始/稳健替代变换作受控比较。
- **反例与代价**：['含零或负值的数据不能直接套用普通自然对数']

## `workflow-change-interpretable-axis`
- **等级与状态**：`cross_region_observed` · `observational` · 置信度 `high` · 状态 `active` · 适用范围：region=USA,GBR；universe=TOP3000,TOP700；delay=1；goal_program=REGULAR,RA_RESEARCH；field_type=MATRIX,VECTOR；platform_stage=SIMULATION
- **核心规则**：优先用可解释的单轴或小矩阵对照归因参数、结构和中性化效果；多轴同时变化只能形成候选，不能可靠解释原因。
- **复用指引**：允许 AI 为探索设计小矩阵，但报告时逐轴归因；不可归因的批次仅保留为候选证据。
- **反例与代价**：['同批改变符号、字段、窗口和中性化时无法判断失败来源']

## `platform-unobserved-reconcile-once`
- **等级与状态**：`cross_region_observed` · `observational` · 置信度 `high` · 状态 `active` · 适用范围：region=USA,GBR,GLB；universe=TOP3000,TOP700,TOPDIV3000；delay=1；goal_program=REGULAR,RA_RESEARCH；platform_stage=SIMULATION,RECONCILIATION
- **核心规则**：429、超时、代理/认证故障、缺 Alpha ID 或空响应属于可观测性问题；冷却后按精确 payload 只读对账一次，仍无结果则保留 RESULTS_UNOBSERVED 且不重发。
- **复用指引**：严格区分 creation state 与 result state；对账后无结果不算正例或反例，也不得再次发送同一 payload。
- **反例与代价**：['延迟 Alpha 可在一次对账中出现，必须按 child 单独判定而不能整批统一失败']

## `workflow-gate-before-expensive-checks`
- **等级与状态**：`cross_region_observed` · `observational` · 置信度 `high` · 状态 `active` · 适用范围：region=USA,GBR,GLB；universe=TOP3000,TOP700,TOPDIV3000；delay=1；goal_program=REGULAR,RA_RESEARCH；platform_stage=QUALITY_GATES,ROBUSTNESS,CORRELATION,PROPERTY_SETUP
- **核心规则**：先要求可归因 Alpha ID 与完整基础、2Y/test-period 和风险中性指标；早期硬门槛缺失或失败时，不运行 robust、严格过拟合、PC 或属性设置。
- **复用指引**：复用流程，不硬编码阈值；先读当前 RA/PPA/Regular 规则版本。
- **反例与代价**：['PROD_CORRELATION=PENDING 的基础失败 Alpha 并不因此成为候选']

## `evidence-near-variants-one-family`
- **等级与状态**：`cross_region_observed` · `observational` · 置信度 `high` · 状态 `active` · 适用范围：region=GLB,GBR,USA；delay=1；platform_stage=EVIDENCE_REVIEW
- **核心规则**：同一父表达式的邻近窗口、参数扫描、重复执行或跨 Codex/Antigravity/项目镜像只算一个证据家族；保留所有 locator，但不增加独立验证次数。
- **复用指引**：以 root_evidence_id 和 independence_group 计数；不要以文件数、Alpha 数或助手数量计数。
- **反例与代价**：['GLB pv47_spret 多个变体 PPAC >0.9，不能当作多样化候选', 'qMNZ 项目记录与 Codex rollout 总结指向同一平台批次']

## `platform-live-state-over-local-index`
- **等级与状态**：`time_sensitive` · `observational` · 置信度 `high` · 状态 `time_sensitive` · 适用范围：region=GBR,GLB,USA；delay=1；goal_program=REGULAR,PPA,RA_RESEARCH；platform_stage=DISCOVERY,EXPRESSION_VALIDATION,SCREENING
- **核心规则**：字段可用性、operator signature、Universe/neutralization 枚举、Alpha 状态与规则版本必须以当前平台或现行规则核验；本地 CSV、缓存、旧脚本和摘要仅用于发现与恢复。
- **复用指引**：先用本地资料定位候选，再 live verify；无法验证时写明时点和盲区，不填补事实。
- **反例与代价**：['GBR 旧 miner 混入错误 Universe 假设', 'Antigravity task 与 DB payload 的 GLB/EUR 内容错位', 'PPA cap 归属经 live 查询从待定修正为 PV1 排除']

## `workflow-goal-program-gates-versioned`
- **等级与状态**：`time_sensitive` · `observational` · 置信度 `high` · 状态 `time_sensitive` · 适用范围：region=GLB,GBR,USA,EUR；delay=1；goal_program=REGULAR,RA_RESEARCH,PPA,POWER_POOL；platform_stage=SCREENING,QUALITY_GATES,SUBMISSION_CHECK
- **核心规则**：RA、Regular、PPA/Power Pool 的门槛、允许字段、中性化和相关性含义不可互换；读取当前 goal program、主题有效期和规则版本后再判定。
- **复用指引**：在报告中写出 goal program、规则文件/版本、观察日期；没有当前证据时标 time_sensitive/PENDING。
- **反例与代价**：['2026-07-31 PPA 规则按 PV1/MODEL110 排除和主题检查，不能直接替代 RA 的 Margin/2Y/PC gate', '普通 correlation check 不能替代 Power Pool 专属检查']

## `safety-explicit-write-authorization-is-current`
- **等级与状态**：`universal_by_definition` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：platform_stage=SIMULATION,SUBMISSION,PROPERTY_SETUP,AUTOMATION
- **核心规则**：历史对话中的提交、模拟、属性修改或自动化授权不延续到当前任务；每次外部写操作都需要当前明确授权，Skill consult 本身从不构成授权。
- **复用指引**：默认只读；如用户只问建议或复用经验，停在候选与最小验证计划。
- **反例与代价**：['Ai_Work 文件中的历史已授权提交不能授权未来会话']

## `workflow-local-validation-not-platform-proof`
- **等级与状态**：`cross_region_observed` · `observational` · 置信度 `high` · 状态 `active` · 适用范围：region=USA,GBR,GLB；delay=1；goal_program=REGULAR,RA_RESEARCH,PPA；platform_stage=LOCAL_VALIDATION,SIMULATION,PRODUCTION_CORRELATION,SUBMISSION
- **核心规则**：py_compile、单测、git diff --check、本地相关性或缓存能证明本地产物质量，但不能证明平台 Alpha 已创建、指标完整、PC 有数值或提交状态已改变。
- **复用指引**：分别报告 local validation 与 live verification；当前平台事实必须重新只读核验。
- **反例与代价**：['本地筛选代码测试通过时 live 网络/PC 仍可能 PENDING', 'Skill 校验通过不等于规则中的历史 Alpha 当前仍有效']

## `cnhkmcp-holdout-freeze-before-reveal`
- **等级与状态**：`time_sensitive` · `secondary_claim` · 置信度 `high` · 状态 `time_sensitive` · 适用范围：delay=1；goal_program=REGULAR；platform_stage=SCREENING,SUBMISSION_CHECK
- **核心规则**：留出验证纪律：在揭示指定测试段之前冻结表达式、设置与选择标准，并记录冻结时点；任何在揭示后才选的版本属于新设计周期。若测试段已被先前模拟、揭示或提交看过，立即标为已污染，不得重新当作未触碰留出集。
- **复用指引**：Step 0 写清 Train/Test 协议与冻结时点；Step 5/7 若发现测试段已暴露，标 contaminated 并改走前向证据或新设计。
- **反例与代价**：['把已看过测试期的候选换名后当新候选', '在测试期揭示后继续按测试期指标调参再宣称通过']

## `cnhkmcp-controlled-multisim-one-variable-design`
- **等级与状态**：`time_sensitive` · `secondary_claim` · 置信度 `high` · 状态 `time_sensitive` · 适用范围：delay=1；goal_program=REGULAR；platform_stage=EXPRESSION_VALIDATION,SIMULATION
- **核心规则**：受控 multi-sim 批次设计：每个变体必须有明确假设与唯一改动维度，无假设或无改动维度的变体应移出批次而不是凑数；同一批共享 REGION/DELAY/LANGUAGE/INSTRUMENT TYPE，跨边界需拆批；失败成员记为失败而非低绩效观测；批次设计不自动提交赢家。
- **复用指引**：Step 3 每条候选写清唯一改动轴；Step 4 分批保持共享设置一致；结果表保留失败与错误类。
- **反例与代价**：['同一批同时改 region 和 delay 导致无法归因', '把失败成员当作低绩效参数观测', "把'最多 8 个 Multi-Simulation × 10 Alpha'历史 UI 说法当作当前容量规则"]

## `cnhkmcp-extra-rubric-second-gate`
- **等级与状态**：`time_sensitive` · `secondary_claim` · 置信度 `high` · 状态 `time_sensitive` · 适用范围：delay=1；goal_program=REGULAR；platform_stage=QUALITY_GATES,SUBMISSION_CHECK
- **核心规则**：brain-alpha-judge 的 extra-standard-rubric 是平台硬检查之后的第二道闸，回答'现在值不值得提交'：输出 BLOCK / REVIEW / READY；缺证据（无经济解释、无分散/相关性说明、无过拟合证据、无覆盖/换手说明、无质量优先理由）通常不得 READY。
- **复用指引**：Step 7 对每个平台通过候选跑一次 extra rubric；READY 才进提交候选，REVIEW 留作备选并写清缺口。
- **反例与代价**：['平台 0-FAIL 但只为凑数量提交 → REVIEW/BLOCK', '把 rubric 里的 XX42289 self<0.4 或 SuperAlpha 经验当项目门槛（属 C 类排除）']

## `distribution-cauchy-outer-ts-target-tvr-ban`
- **等级与状态**：`cross_region_observed` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：region=USA,ASI,EUR；delay=1；goal_program=REGULAR；field_type=MATRIX；operators=quantile,ts_target_tvr_decay,ts_target_tvr_hump；platform_stage=SIMULATION,QUALITY_GATES
- **核心规则**：最外层使用 quantile(..., driver='cauchy') 时，禁止再在其外包 ts_target_tvr_decay 或 ts_target_tvr_hump 等目标换手算子；Cauchy 极端值主导日换手计算，会把动态衰减压到 1.0，使 Sharpe 从 2.62 崩至 0.16–0.54。
- **复用指引**：先查 AST 最外层是否为 ts_target_tvr_* 且内层为 quantile(cauchy)；命中则判 adapt（改写层序）或 reject 当前写法，并在当前候选复测。
- **反例与代价**：['INEFF-90：hump(0.01) 也能重创低幅值/换层信号，ASI SW-02 Sharpe 2.25→-0.84，需单独对照']

## `distribution-asi-target-tvr-signed-power-ceiling`
- **等级与状态**：`scope_specific` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：region=ASI；universe=MINVOL1M；delay=1；goal_program=REGULAR；field_type=MATRIX；operators=ts_target_tvr_hump,signed_power,quantile；neutralization=FAST,STATISTICAL；platform_stage=SIMULATION,QUALITY_GATES
- **核心规则**：ASI/MINVOL1M 上不宜施加过紧的 ts_target_tvr_hump(0.04) 或 signed_power>=2.2：会过度冻结日本流动性股票并触发 LOW_ASI_JPN_SHARPE / LOW_ROBUST_UNIVERSE 失败；已观察的可行上限是 signed_power<=1.6 与较温和的目标换手。
- **复用指引**：在 ASI/MINVOL1M 先以 sp<=1.6、温和 target_tvr 跑基线，同时看 JPN、Robust 与 PC；出现 LOW_ASI_JPN_SHARPE 或 ROBUST<0.90 判 adapt 或 reject。
- **反例与代价**：['EFF-95 同为 ASI/MINVOL1M 的 pv60r×oth436 家族用 signed_power(1.6) 把 Margin 从 7.3bp 抬到 10.0bp 且 PC=0.6464，说明并非所有非线性都禁', 'INEFF-86 中 signed_power(0.5) 又同时摧毁 Sharpe 与 JPN（0mNlOA9r S=1.37），幂次方向也需对照']

## `distribution-signed-power-quantile-gaussian-slope`
- **等级与状态**：`same_region_transferable` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：region=EUR；delay=1；goal_program=REGULAR；dataset=model26,model39；fields=mdl39_score,avg_pct_change_estimate_year_ebitda_60d；field_type=MATRIX；operators=signed_power,quantile；neutralization=STATISTICAL,REVERSION_AND_MOMENTUM；platform_stage=SIMULATION,QUALITY_GATES
- **核心规则**：外层 signed_power(quantile(..., driver='gaussian'), p) 在 EUR PV+MODEL 上呈近似线性权衡：p 每 +0.5 约带来 PC -0.05，同时降 SC 并抬 Margin；p=3.5–4.0 可把 PC 0.741/0.834 压到 0.545/0.632，并提高 Margin，但需复核换手与子池门槛。
- **复用指引**：在 EUR PV+MODEL 可用 sp 阶梯做 PC-Margin 曲线；到其他地区先视为 hypothesis，必须当前回测验证，不可把 -0.05/0.5 当常数。
- **反例与代价**：['INEFF-99：ASI/MINVOL1M 的 signed_power>=2.2 触发 LOW_ASI_JPN_SHARPE / LOW_ROBUST_UNIVERSE', 'md 相关性重塑条：顾问 SZ83096 的 signed_power 案例 PC .751→.69 属非完全配对历史案例，不能当必然降 PC 证明']

## `ledger-eff84-dynamic-vol-bucket-and-sw02-decongestion`
- **等级与状态**：`cross_region_observed` · `controlled_comparison` · 置信度 `medium` · 状态 `active` · 适用范围：region=USA,ASI；universe=TOP3000,MINVOL1M；delay=1；goal_program=REGULAR；dataset=option9,imbalance5；field_type=MATRIX；operators=densify,bucket,rank,ts_std_dev,ts_zscore,group_rank；neutralization=STATISTICAL,REVERSION_AND_MOMENTUM；platform_stage=SIMULATION,CORRELATION_CHECK
- **核心规则**：动态波动率分桶 densify(bucket(rank(ts_std_dev(returns,22)), range="0,1,0.2")) 与 SW-02(OUTER_TS(INNER_GROUP)) 换层可大幅打碎静态行业中性拥挤度（将 ge70 压至仅 2–3 条），再配合 quantile(gaussian) 或第 2 类正交融合冲击 PC < 0.70。
- **复用指引**：面对静态行业中性高拥挤信号时判 adapt：优先用动态波动率分桶 densify(bucket) 或 SW-02 换层打碎拥挤，再配 gaussian 或二类融合。
- **反例与代价**：['EFF-84 中 USA blrpwrbp PC=0.7271、ASI 9qdoxw0r PC=0.7335（ge70 降至 2–3，但仍需临门一脚降 PC）']
