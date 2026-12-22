# Fitness、Margin、Turnover、Decay 与截断

> 所属索引：[分类专题总览](README.md)｜权威源：[rules.jsonl](../rules.jsonl)｜收录规则：**12** 条（更新：`2026-12-22`）

## `parameter-qmnz-concentration-family`
- **等级与状态**：`scope_specific` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：region=GBR；universe=TOP700；delay=1；goal_program=RA_RESEARCH；dataset=model26；fields=mdl26_stm_prc_rt_fy1_rnngs,mdl26_frwrd_p_stm_fy1；field_type=MATRIX；operators=ts_zscore,quantile,winsorize,ts_mean,rank；neutralization=MARKET；platform_stage=SIMULATION,CONCENTRATION,PRODUCTION_CORRELATION
- **核心规则**：在 GBR/TOP700/model26 的 qMNZ 同族中，保留负向 ts_zscore 后接 quantile/winsorize 与短 ts_mean，多组 decay/window 能改善集中度并保留基础指标；具体数值只可作该族起点，且当时 numeric PC 未观察。
- **复用指引**：只在同族复现实验中把这些参数作 warm start；换 Region/Universe/field 时重新扫描，不外推最佳数值。
- **反例与代价**：['短 mean 可改善 concentration 但不一定通过 2Y/RN', 'SUBINDUSTRY 分支 RN Fitness 失败']

## `cnhkmcp-isladder-low-turnover-085-pass-only`
- **等级与状态**：`time_sensitive` · `secondary_claim` · 置信度 `high` · 状态 `time_sensitive` · 适用范围：delay=1；goal_program=REGULAR；platform_stage=SUBMISSION_CHECK
- **核心规则**：IS-Ladder 低换手调整：当 Alpha 换手率 < 30% 时，仅 PASS_THRESHOLDS 乘以 0.85，FAIL_THRESHOLD 不乘。该 0.85 与状态消息表的 0.75/0.85/1.0×ISLadder 乘数是不同数值角色，不可互换。
- **复用指引**：重建阶梯时把低换手 0.85 单独列一列，只缩放 PASS 列；不要把它和状态消息乘数混算。
- **反例与代价**：['把 0.85 同时乘到 FAIL_THRESHOLD 会把 D1 1.59 降为 1.3515，属误用', '把状态消息的 0.75/0.85/1.0 与低换手 0.85 混用会重复缩放']

## `cnhkmcp-forum-tvr-decay-turnover-reduction`
- **等级与状态**：`time_sensitive` · `secondary_claim` · 置信度 `medium` · 状态 `time_sensitive` · 适用范围：region=USA；delay=1；goal_program=REGULAR；operators=ts_target_tvr_decay；platform_stage=SCREENING
- **核心规则**：论坛案例（OB53521，post 31002256151831）：初始 Turnover 62% 的 USA 因子经 ts_target_tvr_decay 优化后降到 27%，Margin 升到 10%，Fitness 与 Drawdown 略改善，Return 降 3%，Performance Comparison 可加分从 2000+ 降到 1800。作者还报告：对每个参数都套 op 反而 IS 表现变差，只用一个 ts_target_tvr_ op 仍不满意，后配合 maxTrade。
- **复用指引**：当换手是主要瓶颈且项目允许该算子时，可做单轴 ts_target_tvr_decay 对照；记录换手/Margin/Return 三方交换，不把案例数字当承诺。
- **反例与代价**：['全参数套 op 的过度优化版本 IS 表现更差', '不能把 62%→27% 当作任何候选都能复现的承诺']

## `cnhkmcp-decay-sensitivity-coarse-grid-heuristic`
- **等级与状态**：`time_sensitive` · `secondary_claim` · 置信度 `medium` · 状态 `time_sensitive` · 适用范围：delay=1；goal_program=REGULAR；platform_stage=SCREENING
- **核心规则**：参数敏感性启发式（source 277 经 holdout skill 收录）：decay 从 1 改到 5 可以接受，但从 5 改到 6 这类细调很可能是在过拟合；建议用粗网格（5, 20, 60, 120, 252 天）而非 37、14 这类细值，并做敏感性分析确认所选值不是过拟合点。
- **复用指引**：参数轴只做粗网格敏感性对照，并把选值理由写成经济/换手理由，不写'回测更高'。
- **反例与代价**：['把 5 vs 6 当成正式检验', 'source 277 的 new-high/Sharpe30/OSTEST 旧规则不作现代门槛']

## `distribution-bounded-target-tvr-margin`
- **等级与状态**：`cross_region_observed` · `controlled_comparison` · 置信度 `medium` · 状态 `active` · 适用范围：region=EUR,USA；universe=TOP1200,TOP2500,TOP3000；delay=1；goal_program=REGULAR；field_type=MATRIX；operators=ts_target_tvr_hump,ts_target_tvr_decay,quantile,tail；neutralization=CROWDING,FAST,REVERSION_AND_MOMENTUM；platform_stage=SIMULATION,QUALITY_GATES
- **核心规则**：对外层已是有界分布（如 quantile(gaussian) 或 tail）的信号，可在最外层用 ts_target_tvr_hump / ts_target_tvr_decay 动态控换手：EUR/TOP2500 示例把 TVR 压到 3.6%–4.8% 并抬升 Margin 到 30.8–39.4bp；但该操作主要改善换手与 Margin，PC/SC 与子池仍须独立复核。
- **复用指引**：仅当外层有界时判 retest/apply；先测 TVR、Margin、PC/SC 与子池，PC 未过 0.70 不得只因 Margin 高就判 apply。
- **反例与代价**：['EFF-96 的 EUR 高 Margin 仍注明需结合 signed_power/STATISTICAL/RAM 清 PC', 'INEFF-99：ASI/MINVOL1M 用 ts_target_tvr_hump(0.04) 过冻结日本股票，触发 LOW_ASI_JPN_SHARPE / LOW_ROBUST_UNIVERSE', 'INEFF-97：quantile(cauchy) 外层套 ts_target_tvr_* 直接崩盘']

## `parameter-sw02-fast-decay-no-long-decay`
- **等级与状态**：`scope_specific` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：region=USA；universe=TOP3000；delay=1；goal_program=REGULAR；dataset=shortinterest29,crq1；fields=shrt29_truemonth_data1,us_short_sale,crq1；field_type=MATRIX；operators=ts_zscore,group_rank,ts_decay_linear；platform_stage=SIMULATION,QUALITY_GATES
- **核心规则**：SW-02 时序换层腿（如 USA US_SHORT short-sale ratio）衰减快，不能沿用慢基本面配置：US_SHORT SW-02 在 d=3 时 Sharpe=2.13，加重衰减到 d=15..20 或内层 ts_decay_linear(10) 后 Sharpe 崩至 1.14–1.37。
- **复用指引**：SW-02 快腿先判 retest：以短 decay 基线逐档验证；若长 decay 使 Sharpe 明显下滑则 reject 长衰减写法。
- **反例与代价**：['EFF-19：ASI multifactor_return_pred 通过调整 false=0.28 改善 JPN，而非靠长 decay；说明快腿应调机制而非重平滑', 'md 中 GLB 慢腿整式外包 ts_decay_linear(10) 有正例，说明本条只针对 SW-02 快腿']

## `gating-eur-adv20-hard-gate-destroys-fitness`
- **等级与状态**：`same_region_transferable` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：region=EUR；universe=LARGE,TOP2500；delay=1；goal_program=REGULAR；dataset=fundamental23,pv47,model238；fields=pv47_spret；field_type=MATRIX；operators=if_else,rank；neutralization=STATISTICAL；platform_stage=SIMULATION,QUALITY_GATES
- **核心规则**：EUR 中小盘/基本面信号（如 fnd23 ROE × pv47_ss）外层加 adv20>0.25..0.35 硬门控，虽可治愈 Sub-Universe，但会把 EUR Sharpe 从 2.40 稀释到 1.66（Fit=0.79）/1.32（Fit=0.60），跌破 Fitness>=1.0；应改配大盘强动量腿，而不是粗暴缩池。
- **复用指引**：EUR 加 adv20 前先判 retest：逐档测 Sharpe/Fitness/Sub-Universe；若 Fitness<1.0 则 adapt 换强动量腿或放弃该门控。
- **反例与代价**：['EFF-97：ARC 跨区双腿 eb60×pv47_ss + adv20>0.25..0.35 + STATISTICAL 做到 EUR JjWmNqXO S=2.67 PC=0.5236、GLB ZYdxb6WZ S=2.03 PC=0.6629，说明门控好坏取决于骨架', 'INEFF-48：EUR model238 adv20>0.35..0.45 硬切把 S 1.67 砸到 0.78–1.06']

## `ledger-ineff106-eur-adv20-gate-destroys-fitness-pair-model39`
- **等级与状态**：`scope_specific` · `controlled_comparison` · 置信度 `medium` · 状态 `active` · 适用范围：region=ALL,EUR,GLB；universe=LARGE；delay=1；goal_program=REGION_AGNOSTIC；dataset=fundamental23,pv47,model39；fields=adv20；field_type=MATRIX；operators=if_else；platform_stage=SIMULATION
- **核心规则**：在 ALL/LARGE 上给基本面 ROE×pv47_ss（fnd23 ROE 在 EUR 中小盘弹性显著）强加外层 adv20>0.25..0.35 门控，虽能修复 EUR Sub-Universe 但会把 EUR Sharpe 从 2.40 稀释至 1.32–1.66 并跌破 Fitness>=1.0（GLB 仍保持 2.21–2.26）；应改配大盘强动量腿（如 model39）而非硬加 adv20 门控。
- **复用指引**：若询问是否给 EUR 基本面/ROE 信号强加 adv20 门控修 Sub-Universe，判 reject（该单改已证实毁 EUR Fitness），并提示替代路径：改配大盘强动量腿（如 model39）。
- **反例与代价**：['INEFF-106：vRpzAJAd -> omJzZRnE / VkmlR3V5，EUR Sharpe 2.40 -> 1.66(Fit=0.79) -> 1.32(Fit=0.60)；改配 model39 -> rKNz9wod 11.4bp 2R 0-FAIL']

## `margin-and-fitness-turnover-kink`
- **等级与状态**：`universal_by_definition` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：由定义 Margin = 2×Returns/Turnover 与 Fitness = Sharpe×sqrt(|Returns|/max(Turnover, 0.125))：当 Turnover > 12.5% 时保 |Returns| 降换手可同时抬 Margin 与 Fitness；一旦 Turnover <= 12.5%，继续压换手不再缩小 Fitness 分母，须转向提升 |Returns| 或 Sharpe。
- **复用指引**：先看当前 Turnover 相对 0.125 的位置：高于 0.125 优先控无效换手；低于等于 0.125 停止加平滑，转向剥离过度平滑、放宽中性化/截断或聚焦高置信尾部以抬 |Returns|。
- **反例与代价**：若 Returns 与 Turnover 同比例下降，Margin 不会改善且 Fitness 可能反降

## `hump-vs-coarse-target-tvr`
- **等级与状态**：`same_region_transferable` · `controlled_comparison` · 置信度 `medium` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：温和降换手时，按截面权重尺度在外层加 hump(阈值) 常能显著压低 Turnover、抬升 Margin 与降 Drawdown 而仅小幅影响 Sharpe，往往比强行压低 ts_target_tvr_decay 更保截面离散度；使用前须区分 hump 与 ts_target_tvr_hump 签名。
- **复用指引**：优先在有界截面输出上单轴测试小档 hump（如 0.005~0.01），并与 ts_decay_linear / target_tvr 做同参对照。
- **反例与代价**：ts_target_tvr_decay(target_tvr=0.20/0.25) 虽把换手压至 11%~15%，但曾观测破坏截面离散度并显著拉低 Sharpe

## `decay-coarse-grid-vs-cliff-diagnostic`
- **等级与状态**：`cross_region_observed` · `observational` · 置信度 `medium` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：【冲突仲裁】Decay 扫频应坚持粗网格（如 0/3/5/10/20）避免 5→6 细调过拟合；仅当粗档明显胜出且需检验参数断崖敏感性时，才允许在其邻域做小范围稳健性诊断，且以稳健性而非微小 Sharpe 增量决定取舍。
- **复用指引**：先粗档扫频锁定区间；只有需要确认参数平原宽窄时才做邻域诊断，绝不把细扫当作提分刷榜手段。
- **反例与代价**：在邻域细扫中追逐 +0.02 Sharpe 极易导致样本外衰减

## `truncation-inactive-below-max-weight`
- **等级与状态**：`universal_by_definition` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：当 truncation 阈值高于信号实际最大单票权重时是无响应旋钮；且当权重集中失败源于有效覆盖或有效持仓数不足时，单靠硬截断无法消除集中度风险，必须先提升覆盖与信号广度。
- **复用指引**：调 truncation 前先看当前最大单票权重，确保阈值低于当前峰值；若伴随低覆盖/少持仓，先补覆盖、做秩变换或轻平滑再配合截断。
- **反例与代价**：有效持仓数极少的稀疏信号即使将 truncation 压低，仍因持仓广度不足触发集中度或子池失败
