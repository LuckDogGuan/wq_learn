# 算子语义、量纲与换层

> 所属索引：[分类专题总览](README.md)｜权威源：[rules.jsonl](../rules.jsonl)｜收录规则：**15** 条（更新：`2026-12-22`）

## `workflow-preserve-expression-direction`
- **等级与状态**：`scope_specific` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：region=GBR；universe=TOP700；delay=1；goal_program=REGULAR,RA_RESEARCH；dataset=model26；fields=mdl26_sm_frwrd_p_stm_fy1；field_type=MATRIX；operators=ts_zscore,rank,quantile；neutralization=MARKET；platform_stage=SIMULATION
- **核心规则**：对基线做结构或参数突变时，先核对整体符号与经济方向；意外删掉负号会把反向因子误记成优化失败。
- **复用指引**：在生成批次前规范化表达式并显式比较 sign/economic direction；方向变化应作为独立 mutation_axis。
- **反例与代价**：['qMNZ9aMA 首批七个变体删去负号后 Sharpe 约从正 2.3 变为负 2.31']

## `operator-smoothing-is-local-tradeoff`
- **等级与状态**：`cross_region_observed` · `observational` · 置信度 `high` · 状态 `active` · 适用范围：region=USA,GBR；universe=TOP3000,TOP700；delay=1；goal_program=REGULAR,RA_RESEARCH；field_type=MATRIX,VECTOR；operators=ts_mean,ts_decay_linear；platform_stage=SIMULATION,QUALITY_GATES
- **核心规则**：ts_mean 或 ts_decay_linear 常能降低换手或集中度，但不保证提升 2Y Sharpe、风险中性表现或完整门槛；把它们视为局部杠杆而非通用增益。
- **复用指引**：把 smoothing 作为待验证的交易特性调节器，同时检查完整门槛；不要写成 ts_mean 必降 TV 或必升 Sharpe。
- **反例与代价**：['GBR qMNZ 的 ts_mean 通过集中度但多次跌破 2Y/RN 门槛', 'USA 多字段平滑提高 Fitness/Margin 但 2Y 与 RN 仍失败']

## `semantic-vector-reduce-for-scalar-operators`
- **等级与状态**：`time_sensitive` · `observational` · 置信度 `high` · 状态 `time_sensitive` · 适用范围：region=USA,GBR,GLB；delay=1；field_type=VECTOR；operators=vec_avg,rank,ts_mean,ts_zscore；platform_stage=EXPRESSION_VALIDATION,SIMULATION
- **核心规则**：VECTOR 字段进入仅接受标量/MATRIX 输入的算子前需要语义合适的向量归约；vec_avg 是常见选项，但归约选择本身不会创造 Alpha。
- **复用指引**：先查实时签名，再根据经济含义选择 vec_avg/其他 reducer；把类型修复与绩效优化分开记录。
- **反例与代价**：['字段目录显示 MATRIX 但平台执行报告 event input 的案例说明目录类型不总等于算子兼容性']

## `workflow-syntax-error-not-field-verdict`
- **等级与状态**：`cross_region_observed` · `observational` · 置信度 `high` · 状态 `active` · 适用范围：region=USA,GLB；universe=TOP3000,TOPDIV3000；delay=1；goal_program=REGULAR,PPA；field_type=MATRIX,EVENT,VECTOR；operators=hump,rank,ts_mean；neutralization=REVERSION_AND_MOMENTUM；platform_stage=EXPRESSION_VALIDATION,SIMULATION
- **核心规则**：表达式语法、枚举或输入类型错误只证明该模板/调用无效，不证明字段、数据集或经济假说无效。
- **复用指引**：标记 SYNTAX_ERROR/contract error，窄修一次后再评估；不要计入字段淘汰的有效失败样本。
- **反例与代价**：['USA board_network 修正 hump 参数后可执行但策略仍失败，证明语法与绩效是两层结论', 'GLB RAM 字面量需改为 REVERSION_AND_MOMENTUM']

## `cnhkmcp-optimization-skeleton-project-override`
- **等级与状态**：`time_sensitive` · `secondary_claim` · 置信度 `high` · 状态 `time_sensitive` · 适用范围：delay=1；goal_program=REGULAR；platform_stage=SCREENING,EXPRESSION_VALIDATION,SIMULATION
- **核心规则**：wq-brain-alpha-optimization-v1 只借用'冻结核心字段/数据集 → 模拟前本地校验 → multi-sim 批量回测 → 诊断负信号/operatorCount/FAIL/相关性 → 低相关筛选'流程骨架；其本地 profile（每轮固定 8 条、允许 multiply(-1) 反转、Theme 含 trade_when、operatorCount≤8、Sharpe>1.58/Fitness>1.0/Turnover 1%–40%、PROD<0.7）全部用项目硬门槛覆盖，不作为项目规则。
- **复用指引**：只把五步骨架写进作战流程；每轮候选的算子、类别数、批大小、相关阈值全部读项目 SSOT。
- **反例与代价**：['照搬 multiply(-1, expr) 或 trade_when Theme A 会直接违反项目禁用算子', '照搬 operatorCount≤8 与项目 81 算子/lambda_max≤1 口径不同', '把 skill 的 Sharpe>1.58/Fitness>1.0/Turnover 1%–40% 当作项目交付门槛']

## `distribution-monotone-inner-transform-redundant-before-quantile`
- **等级与状态**：`universal_by_definition` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：delay=1；goal_program=REGULAR；field_type=MATRIX；operators=quantile,scale,signed_power；platform_stage=EXPRESSION_VALIDATION,SIMULATION
- **核心规则**：当内层变换严格保序且缺失值与并列处理不变时，把 scale(longscale, shortscale) 或单调 signed_power 放在 quantile(..., driver='gaussian') 之前不改变排序，S/F/T 可完全相同；非对称 scale 或幂变换应放在 quantile 外层或去掉 quantile 后再对照。
- **复用指引**：构建表达式时先做 AST 可交换/冗余检查；需要非对称幅值时把 scale/signed_power 放在 quantile 外或去掉 quantile，再跑单轴对照。
- **反例与代价**：['INEFF-92：scale 或 signed_power 放在 quantile(gaussian) 内，9qdgoamx/N1JkMg8w/2rXPb0RP 的 S/F/T 完全相同', 'md 跨地区反例：保序变换置于 quantile 前被实测为冗余']

## `platform-glb-container-batch-and-operator-limits`
- **等级与状态**：`time_sensitive` · `controlled_comparison` · 置信度 `medium` · 状态 `time_sensitive` · 适用范围：region=GLB；universe=TOPDIV3000,MINVOL1M；delay=1；goal_program=REGULAR；field_type=MATRIX,VECTOR；operators=ts_regression,ts_decay_linear,group_zscore,group_neutralize；neutralization=COUNTRY,REVERSION_AND_MOMENTUM；platform_stage=SIMULATION,RECONCILIATION
- **核心规则**：GLB/TOPDIV3000 的 Multi-Sim/FULL 容器纪律：每批 <=4 条、单一 Universe、最多加载 1–2 个数据集（避免多 VECTOR 集混装）；FULL 批次禁打包 ts_regression(...,66)，也不要在 6 条满载容器内叠加 ts_decay_linear + group_zscore/带 country 分组，否则触发 600s 停滞、OOM 或 RESULTS_UNOBSERVED。
- **复用指引**：提交 GLB 前按当前平台限额检查批大小、宇宙与数据集数；任务若需改写则判 adapt（拆批/删算子），不要把资源失败计入因子负面结论。
- **反例与代价**：['INEFF-88：拆为单宇宙 <=4 且最多 1–2 数据集后 Wave 6B/9/10 100% COMPLETE', 'INEFF-75：12/12 RESULTS_UNOBSERVED 因 6 条容器叠加 country 分组；拆 3+3 是要求']

## `expr-vs-settings-rescue-tracks`
- **等级与状态**：`universal_by_definition` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：表达式算子修改与 Simulation Settings 修改是两条不同作用层与成本的优化轨道：算子级占复杂度预算但可在中性化前处理离群值与分布，设置级不占算子预算但仅作用于最终输出权重。
- **复用指引**：上游异常/量纲问题优先走表达式内预处理；尾部轻度限幅与组合平滑优先先试设置层单轴对照。
- **反例与代价**：当原始分布本身极度偏态或含零分母时，单改 truncation/decay 无法替代上游预处理

## `layer-order-ts-cs-and-group-semantics`
- **等级与状态**：`universal_by_definition` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：时序与横截面/分组/裁剪/回填算子的先后顺序改变计量含义（如 ts_zscore(rank(x)) ≠ rank(ts_zscore(x))，group_zscore(winsorize(x)) ≠ winsorize(group_zscore(x))）；唯 pasteurize 与 ts_mean 在 pasteurization=ON 时可能等价。
- **复用指引**：固定字段与设置，每次只交换相邻两层并记录指标与失败项变化；先检查设置层是否已使两臂等价。
- **反例与代价**：pasteurize(ts_mean(x)) 与 ts_mean(pasteurize(x)) 在设置 pasteurization=ON 时可能完全同解，不构成独立增益

## `group-operators-distinct-axes`
- **等级与状态**：`universal_by_definition` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：group_zscore(x,g)（组内幅值标准化）、group_rank(x,g)（组内排序分位）与 group_neutralize(x,g)（仅去组均值）是三个不同精修轴，不可互相当作同一种组中性化微调。
- **复用指引**：固定分组字段与外层设置，分别与基线做单轴对照，明确记录换手、集中度与相关性变化。
- **反例与代价**：小样本分组内 group_zscore 与 group_rank 均可能引发极端权重集中

## `rank-dead-wrappers-and-short-count-zero`
- **等级与状态**：`universal_by_definition` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：rank(x) 输出已有界非负 [0,1] 且保序：外层套 sign、二次 rank 或无约束 scale 属无效死算子；且非负输出若不中心化或组内重建多空，易导致 Short Count = 0 无法提交。
- **复用指引**：检查并删除 rank 外的冗余保序算子；遇到 Short Count=0 时改用中心化、ts_zscore/ts_quantile 或组内标准化重建多空。
- **反例与代价**：在市场中性化=NONE 或部分过滤门控后，纯 rank 输出会保留全多头零空头

## `tail-vs-winsorize-and-sign-turnover`
- **等级与状态**：`universal_by_definition` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：tail 是严格中段区间替换（保留两端、清零/替换中间），与 winsorize 的压尾去极值机制相反；sign 输出 +1/-1/0 易因频繁过零抬高换手；densify 输出仍为 GROUP 类型不可直接作权重。
- **复用指引**：去极值用 winsorize，聚焦尾部用 tail 并同步核查有效持仓与集中度；慎用 sign；densify 仅作 group 参数输入。
- **反例与代价**：对低覆盖字段叠加激进 tail 阈值可能触发权重集中与子池失败

## `divide-and-return-positive-floor`
- **等级与状态**：`universal_by_definition` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：除法与收益率滞后分母必须按字段量纲设显式正值下限或先有界化（rank/ts_rank/ts_scale），防止极小/零分母产生 INF 与极端权重；要求严格正输入的算子须在输入端保正而非仅护分母。
- **复用指引**：按字段量纲设正下限或优先对分子/分母分别做标准化与有界化；带可选位置参数算子优先使用命名关键字参数。
- **反例与代价**：仅保护输出分母无法修复几何均值/对数类算子对非正输入的定义域拒绝

## `regression-and-macro-dynamic-beta`
- **等级与状态**：`universal_by_definition` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：ts_regression/ts_corr/ts_covariance 须显式指定 rettype 并核查自变量方差非零；宏观变量须构造动态敏感度（滚动相关或回归 beta）而非静态暴露；区间宽度与波动分位宜作状态条件而非方向信号。
- **复用指引**：把「关系水平」与「关系稳定性」、波动窗口与历史分位窗口分开单轴对照；宏观字段强制用滚动敏感度表达。
- **反例与代价**：ts_max-ts_min 或 ts_std_dev 分位直接做方向信号往往只暴露于低波/高波风险因子

## `signed-power-and-cauchy-weight-shaping`
- **等级与状态**：`universal_by_definition` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：分布塑形算子作用机制各异：quantile(..., driver=cauchy) 拉开尾部权重常助降相关，normalize 保留幅值分布，scale(longscale,shortscale) 构造非对称多空，均须在最终中性化后核查实际权重与集中度。
- **复用指引**：在有界信号外做分布塑形，并与 truncation、权重集中及 PC/SC 联动复核。
- **反例与代价**：不加截断的 cauchy 映射常直接触发 CONCENTRATED_WEIGHT 失败
