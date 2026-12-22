# 相关性（PC / SC / PPAC）降相关与止损

> 所属索引：[分类专题总览](README.md)｜权威源：[rules.jsonl](../rules.jsonl)｜收录规则：**25** 条（更新：`2026-12-22`）

## `correlation-require-numeric-pc`
- **等级与状态**：`cross_region_observed` · `observational` · 置信度 `high` · 状态 `time_sensitive` · 适用范围：region=GBR,USA,EUR；universe=TOP700,TOP3000,TOP2500；delay=1；goal_program=RA_RESEARCH,REGULAR；platform_stage=PRODUCTION_CORRELATION,SUBMISSION_CHECK
- **核心规则**：empty checks 的 all_passed=true、float(None)、缺 schema/max/records 或详情页 PENDING 都不是数值 PC 证据；没有 production.max_correlation 等可核验数值时保持 PC=PENDING。
- **复用指引**：报告 numeric PC、阈值、来源与观察时间；没有数值就明确 blocked/pending，不推断零或通过。
- **反例与代价**：['qMNZ 系列 SELF/PRODUCTION 多次 all_passed=true 但 checks 为空；PC 仍不可验证', '某些 Alpha 详情 PENDING 时 submission check 可返回具体 PC，说明详情状态也不能单独判断']

## `correlation-low-pc-not-alpha-quality`
- **等级与状态**：`cross_region_observed` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：region=USA,EUR；universe=TOP3000,TOP2500；delay=1；goal_program=REGULAR,RA_RESEARCH；dataset=shortinterest3；fields=shrt3_utilizationpercent_units；field_type=VECTOR；platform_stage=QUALITY_GATES,PRODUCTION_CORRELATION
- **核心规则**：降低或通过 PC 只是单一目标；若 Sharpe、Fitness、2Y、风险中性或其他硬门槛崩溃，不能把该表达式列为可用候选。
- **复用指引**：联合优化 PC 与完整 gate profile；将低 PC/低质量样本保留为反例而非推荐。
- **反例与代价**：['le3wLNJ5 PC=0.6882 但 Sharpe=0.11、Fitness=0.04、2Y=0.37', '58k23a0z PC=0.6051 但 Margin、Cluster、Ladder 等硬项失败']

## `correlation-zero-os-not-zero-pc`
- **等级与状态**：`time_sensitive` · `observational` · 置信度 `high` · 状态 `time_sensitive` · 适用范围：region=GBR；universe=TOP700；delay=1；goal_program=RA_RESEARCH；dataset=model26；field_type=MATRIX；platform_stage=PRODUCTION_CORRELATION
- **核心规则**：OS 列表为空或比较宇宙不可用只说明当前无法构造生产相关性证据，不代表 PC=0。
- **复用指引**：把比较宇宙与 PC 数值分开记录；要求数值 payload 才能下结论。
- **反例与代价**：['OS 后来恢复到 38 条，但 endpoint 仍不返回数值 PC']

## `parameter-gbr-long-lookback-lowered-pc`
- **等级与状态**：`scope_specific` · `controlled_comparison` · 置信度 `medium` · 状态 `active` · 适用范围：region=GBR；universe=TOP700；delay=1；goal_program=RA_RESEARCH；dataset=model26,analyst7；fields=mdl26_sm_frwrd_p_stm_fy1,est_12m_ebt_raisednum_4wks,est_12m_ebt_lowerednum_4wks,rec_raisednum_4wks,rec_lowerednum_4wks；field_type=MATRIX；operators=ts_zscore,rank,subtract；neutralization=INDUSTRY；platform_stage=SIMULATION,PRODUCTION_CORRELATION
- **核心规则**：在 2026-08 GBR model26 p_stm 与分析师净修订混合族中，把 p_stm zscore 窗口从 64 延长到 120/250 与更低 PC 同时出现；这是局部受控结果，不是 ts_zscore 长窗的通用规律。
- **复用指引**：仅作该 GBR 混合族 warm start；先复核 alpha IDs、gate profile 与当前 PC，再考虑其它 Region。
- **反例与代价**：['该方向不能推广到分析师 count 单信号；其 ts_zscore(64) 在同文件中破坏横截面信号']

## `cnhkmcp-self-correlation-cutoff-sharpe-exception`
- **等级与状态**：`time_sensitive` · `secondary_claim` · 置信度 `high` · 状态 `time_sensitive` · 适用范围：delay=1；goal_program=REGULAR；platform_stage=PRODUCTION_CORRELATION,SUBMISSION_CHECK
- **核心规则**：Self-correlation 门槛为 PnL 相关 < 0.7，或候选 Sharpe 至少比被相关的自有已提交 Alpha 高 10%；source 6 示例：对照 Sharpe 3.18 时候选需 ≥ 3.5。Self correlation 按四年窗口计算，inner correlation 按所选 Alpha PnL 时间交集计算，两者不可混用；相关性是 PnL 序列相关，不是公式相似度。
- **复用指引**：SC 偏高时先算 10% 例外线，再按论点代价排序考虑换等价字段/相似算子/分组中性化；不要只微调参数。
- **反例与代价**：['公式不同但 PnL 高度相关仍会失败（Help Center 5974824159895）', '把四年窗口与 inner 交集窗口混用会算错比较区间', '把负相关自动视为可接受没有普适依据，需看市场与符号行为']

## `cnhkmcp-prod-correlation-cutoff-powerpool-exemption`
- **等级与状态**：`time_sensitive` · `secondary_claim` · 置信度 `high` · 状态 `time_sensitive` · 适用范围：delay=1；goal_program=REGULAR,POWER_POOL；platform_stage=PRODUCTION_CORRELATION,SUBMISSION_CHECK
- **核心规则**：Consultant 的 Prod-correlation 需 ≤ 0.7；若存在 > 0.7 的相关 Alpha，候选 Sharpe 必须至少比其高 10%。Power Pool Alpha 明确豁免 Prod-correlation；ATOM 是否豁免原文未明说，按未决处理。Prod 比较池是 BRAIN 全部已提交 Alpha，consultant 前无法完整观测。
- **复用指引**：Step 6 独占 PC 核验只认 live 数值；离线报告写清比较池不可见，ATOM 豁免标未决，Power Pool 豁免按原文。
- **反例与代价**：['把 Power Pool 的明确豁免推广到 ATOM 无原文依据', '1323 开头把 ATOM 与 Power Pool 并列只针对 IS-Ladder 豁免语境，不等于 ATOM 豁免 Prod']

## `cnhkmcp-powerpool-selfcorrelation-05-persistent-pool`
- **等级与状态**：`time_sensitive` · `secondary_claim` · 置信度 `high` · 状态 `time_sensitive` · 适用范围：delay=1；goal_program=POWER_POOL；platform_stage=PRODUCTION_CORRELATION,SUBMISSION_CHECK
- **核心规则**：Power Pool Alpha 的 self-correlation 门槛为 < 0.5，比普通 < 0.7 更严；且一旦把 Alpha 标记为 power pool，即使之后取消标记，它仍留在 self-correlation 比较池中。
- **复用指引**：遇到 Power Pool 候选先用 <0.5 自查；标签决策要当作持久池成员决策记录。
- **反例与代价**：['把普通 self < 0.7 套到 Power Pool 会漏掉 0.5–0.7 区间的超标']

## `cnhkmcp-forum-powerpool-selfcorr-masked-as-prodcorr`
- **等级与状态**：`time_sensitive` · `secondary_claim` · 置信度 `medium` · 状态 `time_sensitive` · 适用范围：delay=1；goal_program=POWER_POOL；platform_stage=SUBMISSION_CHECK
- **核心规则**：论坛案例（JR23144，post 32223192365207）：Power Pool Alpha 的 Power Pool 相关 0.6104 已超 0.5，但平台返回的是 'Prod correlation 0.9311 is above cutoff of 0.7 and Sharpe not better by 10.0% or more.' 的 FAIL；作者结论是系统借用 Prod-correlation 名义卡住 Power Pool 相关性。遇到豁免 Prod 的 Power Pool 候选却报 ProdCorr FAIL 时，应回查与既有 Power Pool Alpha 的相关是否 > 0.5。
- **复用指引**：只在 Power Pool 候选且报 ProdCorr FAIL 时作为排查假设；先查 Power Pool 相关，再谈降 Prod 相关。
- **反例与代价**：['若 Power Pool 相关 <= 0.5，则该解释不成立，需回到真实 Prod 相关']

## `cnhkmcp-forum-test-period-50pct-drop-indicator`
- **等级与状态**：`time_sensitive` · `secondary_claim` · 置信度 `medium` · 状态 `time_sensitive` · 适用范围：delay=1；goal_program=REGULAR；platform_stage=QUALITY_GATES
- **核心规则**：论坛经验（post 22205077935895，经 holdout skill 收录）：训练/测试 80-20 切分是常用起点（5 年 IS 取 1 年测试）；若测试期绩效指标（Sharpe、Fitness 等）相对训练期下降超过 50%，可能提示过拟合；也可用 20%/30%/40% 多个测试期增强信心。该 50% 是社区经验指标，不是正式检验。
- **复用指引**：揭示测试期后先记录训练/测试对比；若跌幅 > 50%，按过拟合风险升级复核，而非直接改参数救测试期。
- **反例与代价**：['测试期下降 < 50% 不代表无过拟合；> 50% 也不自动等于过拟合', '把 50% 当作正式统计检验会过度自信']

## `cnhkmcp-eligibility-audience-type-scope-conflicts`
- **等级与状态**：`time_sensitive` · `secondary_claim` · 置信度 `high` · 状态 `time_sensitive` · 适用范围：delay=1；goal_program=REGULAR；platform_stage=SCREENING,SUBMISSION_CHECK
- **核心规则**：提交资格必须先按 audience（general/consultant）、alpha type（regular/ATOM/RA）、region/universe 建适用性矩阵；general 与 consultant 阈值不可合并（source 6：general Fitness >1.3 D0 / >1 D1、Sharpe >2 D0 / >1.25 D1；source 282：consultant Fitness >1.5 D0 / >1 D1、Sharpe >2.69 D0 / >1.58 D1）。source 282 内部 1.58 与 IS-Ladder 1.59 并存；CHN 605 的 D1 2.07 / D0 3.49 与 713/282 的 2.08 / 3.50 并存，均不合并。
- **复用指引**：Step 0/6 建立资格矩阵；遇到 1.25/1.58/1.59 冲突时按矩阵逐项列出来源，不做四舍五入或择优。
- **反例与代价**：['把 general 的 Sharpe >1.25 套到 consultant', '把 RA 的 2Y ladder 1.58 套到普通 regular', '把 Cluster Test 当阻塞测试（source 282 明确为 classification only）']

## `fusion-60day-ohlcv-img-label0-fnd44-low-crowding`
- **等级与状态**：`scope_specific` · `controlled_comparison` · 置信度 `medium` · 状态 `active` · 适用范围：region=GLB；universe=TOPDIV3000；delay=1；goal_program=REGULAR；dataset=other,fnd44；fields=60day_ohlcv_img,fnd44_fscore,fnd44_working_capital_accruals；field_type=MATRIX；operators=tail,signed_power,quantile,ts_zscore,group_rank；neutralization=STATISTICAL,REVERSION_AND_MOMENTUM；platform_stage=SIMULATION,QUALITY_GATES,CORRELATION
- **核心规则**：GLB/TOPDIV3000 将 20day_ohlcv_img(label1) 换成 60day_ohlcv_img(label0 取反)，与低 alphaCount 的 fnd44 字段（fnd44_fscore ac=79 / fnd44_working_capital_accruals ac=51）融合并加 tail + signed_power，可做出低拥挤第三席：akQMmzx2 S=1.75 F=1.34 M=13.0bp SC=0.471 PC=0.6987，与 wp2XaZ06 相关 0.3293；wcacc 变体 Margin 18.6–21.8bp（ge70=1..3）。
- **复用指引**：作为蓝海候选先判 retest：当前独占 PC、SC、子区与换手全部复核；PC 已贴线则 adapt 换幂次或加第二腿。
- **反例与代价**：['EFF-87 的 20day_ohlcv_img(label1)+SW-02+quantile 是另一层序，A1rqK72Q PC 0.6725，说明层序与窗口需分开对照', 'INEFF-95：GLB 盲融合冷门字段 S=-0.19..1.53 且子区失败']

## `fusion-top2000-other545-cauchy-low-crowding`
- **等级与状态**：`same_region_transferable` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：region=USA；universe=TOP2000,TOP3000；delay=1；goal_program=REGULAR；dataset=option9,other545；fields=iv_call_60,iv_put_60,oth545_score；field_type=MATRIX；operators=min,rank,quantile,group_rank,ts_zscore,vec_avg；neutralization=REVERSION_AND_MOMENTUM,STATISTICAL；platform_stage=SIMULATION,QUALITY_GATES,CORRELATION
- **核心规则**：USA/TOP2000 与 TOP3000 上舍弃 adv20 腾出第 2 类别位，将期权偏度(iv_call_60 - iv_put_60)与 0-OS 动量 other545 做 min(rank, rank) 融合，外包 quantile(driver='cauchy') + RAM/STATISTICAL d=10 mt=ON，可把期权簇 PC>=0.70 碰撞从 770 压到 0，产出 78vOeL8L（S/F 1.78/1.75, M=19.3bp, SC=0.1739, PC=0.6504）与 1YlvrNqW（1.91/1.71, M=16.0bp, SC=0.2546, PC=0.6910），两者直接相关 0.5752。
- **复用指引**：USA 高拥挤单集可按此骨架试第二类+cauchy，但先判 retest；若三项同时变化，必须补单轴拆解再判 apply。
- **反例与代价**：['INEFF-81：USA 单集高拥挤 earnings_chart_dl×twitter_sentiment_l2 0-FAIL 但 PC=0.8658，直接止损', 'INEFF-64：纯单集 ASI imb5 ATOM PC 0.78–0.82，单轴调参无法破线']

## `fusion-eur-rsk60-asymmetric-scale-top2500`
- **等级与状态**：`scope_specific` · `controlled_comparison` · 置信度 `medium` · 状态 `active` · 适用范围：region=EUR；universe=TOP2500,TOP1200；delay=1；goal_program=REGULAR；dataset=risk60,imbalance5；fields=rsk60_offer,imb5_score,value_momentum_region_percentile；field_type=MATRIX；operators=vec_avg,scale,min,rank；neutralization=STATISTICAL；platform_stage=SIMULATION,QUALITY_GATES
- **核心规则**：EUR/TOP2500 高借券/右偏风险字段 vec_avg(rsk60_offer) 需用非对称 scale(longscale=1.5, shortscale=0.5) + STATISTICAL 才能释放 Alpha（单集 Sharpe 0.85→1.51），再与 imb5_score 或 value_momentum_region_percentile 做严格 2 类融合可达 S 1.79–2.07、M 12.8–29bp；切到 TOP1200 会损失 0.5+ Sharpe。
- **复用指引**：EUR rsk60 类右偏字段先判 retest：确认池为 TOP2500、scale 在排序外，并当前复核子池与 PC。
- **反例与代价**：['INEFF-92：若把非对称 scale 放在 quantile 内则完全无效', '切到 TOP1200 损失 0.5+ Sharpe（EFF-85 注）']

## `crowding-asi-rsk60-robust-below-90-stop-loss`
- **等级与状态**：`scope_specific` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：region=ASI；universe=MINVOL1M；delay=1；goal_program=REGULAR；dataset=risk60；fields=rsk60_offer,rsk60_last；field_type=MATRIX；operators=signed_power,group_rank；neutralization=STATISTICAL,COUNTRY,REVERSION_AND_MOMENTUM,CROWDING,FAST；platform_stage=SIMULATION,QUALITY_GATES
- **核心规则**：ASI/MINVOL1M 纯单集 rsk60_offer/last 借券费即使在 STATISTICAL/COUNTRY/RAM/CROWDING 或 FAST 下做出 S=2.0–2.74，也持续卡在 LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO<0.90（最优 Vkm91Xq8 的 Robust 仅 84.4%/85.0%）；signed_power(0.5)/group_rank 还会同步毁掉信号与日本子市场，应止损，不再单腿重复优化。
- **复用指引**：纯 ASI risk60 单集出现 Robust<0.90 即判 reject/止损；若想继续 ASI，应改换双类别正交融合并重新验证。
- **反例与代价**：['EFF-88：ASI 两类别融合 wp2X6dKx 修复 LOW_ROBUST_UNIVERSE FAIL→PASS0（S=2.86, F=1.83, M=8.9bp, PC=0.5654），说明问题在纯单集 rsk60 结构', 'EFF-95：同区双腿 FAST+sp1.6 达到 0-FAIL，并非所有 ASI 因子都失败']

## `crowding-composite-score-low-ac-high-pc`
- **等级与状态**：`scope_specific` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：region=GLB,USA；universe=LARGE；delay=1；goal_program=REGULAR；dataset=model243,pv47；fields=mdl243_region_rank；field_type=VECTOR；operators=vec_avg,vec_stddev,if_else,rank；platform_stage=SIMULATION,QUALITY_GATES
- **核心规则**：筛选 ARC 蓝海字段不能只看低 alphaCount：本质为综合打分模型的字段（如 4R model243 / StarMine Combined Alpha Model，alphaCount=136）可做出 GLB 双 2 的 0-FAIL（0mNd20Wr S=3.07/F=2.07/M=9.1bp），但 15:00 实测 GLB PC=0.7976 FAIL；外层再套 adv20>0.30 门控会把 USA Sharpe 从 2.07 拖到 1.66 且仍触发 CONCENTRATED_WEIGHT。
- **复用指引**：低 alphaCount 字段先判 retest：查是否为综合打分模型、跑独占 PC 与集中度；PC>=0.70 时判 reject/adapt，不因 0-FAIL 放行。
- **反例与代价**：['INEFF-104：高拥挤 mdl110 双腿 88ErpgK7 虽 2R 0-FAIL 且跨族正交，PC 仍 EUR=0.8844/GLB=0.8426', 'EFF-85 等低 alphaCount 独立风险字段仍可有效，说明本条针对综合打分模型而非所有低 ac 字段']

## `crowding-ppa-vault-high-margin-singles-high-pc`
- **等级与状态**：`cross_region_observed` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：region=ASI,USA；universe=MINVOL1M,TOP3000；delay=1；goal_program=REGULAR；field_type=MATRIX；neutralization=INDUSTRY；platform_stage=QUALITY_GATES,CORRELATION,SUBMISSION_CHECK
- **核心规则**：存量 PPA 形态的 2–4 算子高 Margin 单集（ASI raw 16.6–34.1bp）在独占 PC 实测下全部高度拥挤（PC=0.7593–0.8823, ge70=22..258）；USA 也有 0-FAIL 但 PC=0.8658 的案例（JjWVvx3l）。高 Margin 单集本身不是可交付证据，必须先做独占 PC 与正交融合。
- **复用指引**：遇到存量 PPA 高 Margin 单集先判 retest：查当前独占 PC；PC>=0.70 判 reject（除非有明确正交改造方案）。
- **反例与代价**：['EFF-95：ASI 双腿 FAST+sp1.6 把 Margin 提到 10.0bp 同时 PC=0.6464，证明高 Margin 在正交融合后仍可用', 'EFF-96：EUR bounded target_tvr 把 Margin 抬到 30.8–39.4bp，但仍需另做 PC 处理']

## `parameter-critical-pc-decay-elongation-drift`
- **等级与状态**：`scope_specific` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：region=GLB；universe=LARGE；delay=1；goal_program=REGULAR；dataset=fnd17,pv47；fields=fnd17_rhsfcfmtt,pv47_spret；field_type=MATRIX；operators=tail；neutralization=STATISTICAL；platform_stage=SIMULATION,QUALITY_GATES,CORRELATION
- **核心规则**：当 ARC 基础家族 PC 处于约 0.68 临界区时，把 decay 从 10 拉长到 15、truncation 从 0.08 提到 0.10（及 tail20）会把 PC 推穿 0.70（N1J6jL2p 0.6863 PASS→LLm6ZY0m 0.7006 FAIL→QPNjKLXr 0.7020 FAIL，约 +0.015）；优先保留 d=10 原型或改换非拥挤腿。
- **复用指引**：临界 PC 家族改 decay 前先判 retest；若拉长 decay 后 PC>=0.70，判 adapt 回 d=10 或换腿，不靠继续调参硬冲。
- **反例与代价**：['EFF-18：EUR/TOP2500 decay 4→6 Margin 9.60→10.65bp、TO 8.98%→7.89%、S 2.06→2.00，0 FAIL；但不能推定 PC 安全', 'EFF-06：ts_target_tvr_decay(0.08) 反而把 PC 0.7531→0.6989，说明要看具体机制']

## `crowding-single-field-tuning-pc-floor-needs-second-leg`
- **等级与状态**：`scope_specific` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：region=ASI；universe=MINVOL1M；delay=1；goal_program=REGULAR；dataset=imbalance5；fields=imb5_score；field_type=MATRIX；operators=ts_zscore,group_rank,quantile,signed_power,hump；neutralization=COUNTRY,REVERSION_AND_MOMENTUM,FAST；platform_stage=SIMULATION,QUALITY_GATES,CORRELATION
- **核心规则**：单字段高拥挤（如 ASI imb5_score）靠 SW-02、quantile(gaussian)、decay、COUNTRY 单轴调参只能把 PC 压到约 0.73–0.79 地板，无法破 0.70：INEFF-93 卡在 0.7325–0.7906；INEFF-84 压到 0.7412 仍失败；纯 imb5 ATOM 8/8 为 0.7809–0.8186。必须引入第 2 正交类别或独立信息腿（如 wp2X6dKx PC=0.5654）。
- **复用指引**：单字段 ASI imb5 先判 retest/adapt：若单轴调参 PC 仍>0.70，停止补扫，改双类别正交融合；满 4 轮仍卡单一硬检则止损。
- **反例与代价**：['EFF-88：ASI 跨类别融合 wp2X6dKx（pv60r+imb5）PC=0.5654、S=2.86/F=1.83/M=8.9bp、PASS0', 'EFF-89：pv60r+oth436 从 COUNTRY 切 STATISTICAL+quantile(gaussian)，PC 0.8195→0.5569', 'INEFF-90：hump(0.01) 会把 ASI SW-02 Sharpe 从 2.25 打到 -0.84']

## `ledger-ineff71-targeted-subtraction-preserve-window-zscore`
- **等级与状态**：`scope_specific` · `controlled_comparison` · 置信度 `medium` · 状态 `active` · 适用范围：region=EUR；universe=TOP1200；delay=1；goal_program=REGULAR；dataset=imbalance5；field_type=MATRIX；operators=winsorize,group_zscore,group_rank,ts_rank；platform_stage=SIMULATION
- **核心规则**：做减法精修时应精准剥离冗余算子（如外层 winsorize），保留有效回看窗口与组内 zscore 幅值；在 EUR/TOP1200 imbalance5 上把 winsorize(group_zscore(ts_rank(x,126), ci), 3) 一次性同时改为 group_rank(ts_rank(x,66), country) 会导致明显回退。
- **复用指引**：对已观察基线做过度减法时不要直接否定整个因子，应判 adapt：只剥离冗余算子、保留有效窗口与幅值并做单轴 A/B。
- **反例与代价**：['INEFF-71：S 0.96 -> 0.59, F 0.40 -> 0.19, M 4.07bp -> 1.99bp']

## `linear-normalize-no-pc-reduction`
- **等级与状态**：`cross_region_observed` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：仅在表达式外层套线性标准化包裹（如 normalize）不会降低 Prod Correlation，因为平台计算截面相关性时已做等价标准化处理。
- **复用指引**：降 PC 优先使用非线性塑形（signed_power/quantile）、换中性化、换层（SW）、残差化或换正交字段腿，而非线性包裹。
- **反例与代价**：仅当上游存在极端离群且伴随限幅/非线性截断时才可能产生微小排序变化

## `ts-arg-extremum-pc-drop-tradeoff`
- **等级与状态**：`cross_region_observed` · `controlled_comparison` · 置信度 `medium` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：用极值出现位置类时间距离算子（如 ts_arg_max/ts_arg_min）替换数值水平信号可显著压低 Prod Correlation，但会把信号机制从数值水平改为极值距今天数，必须独立复验 Sharpe 与稳健性。
- **复用指引**：仅作为独立骨架分支验证，验证时重新检查逻辑自洽性、Sharpe、2Y 与子池表现，不视作保原逻辑的参数微调。
- **反例与代价**：在慢变基本面字段上直接套短窗 ts_arg_max 易产生大量并列或退化值

## `pnl-pairwise-corr-intersection-rule`
- **等级与状态**：`universal_by_definition` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：候选间与本地自相关性必须基于累计 PnL 一阶差分（.diff()）后的日频收益，按日期交集计算皮尔逊相关并要求充足共同有效观测（如 >= 252 交易日）；观测不足应标待定，严禁错位对齐或补零。
- **复用指引**：先 .diff() 得日频 PnL，按日期交集对齐并检查共同有效点数，不足时标待定不强行下结论。
- **反例与代价**：直接对累计 PnL 算相关会严重高估相关性；补零对齐会人为扭曲皮尔逊系数

## `hard-gates-not-weighted-score`
- **等级与状态**：`universal_by_definition` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：硬门槛（Sharpe/Fitness/Turnover/Sub-universe/2Y/SC/PC 等）必须作为通过门禁而非加权评分项；把硬门槛混入加权总分会让明确失败的候选凭单项高 Margin 拿到高分，误导搜索与模板排序。
- **复用指引**：先按硬门槛分层（0-FAIL / 1-FAIL / PC临界 / 淘汰），仅在同一合格档位内再按 Margin、Fitness 或未点亮类目排序。
- **反例与代价**：无门禁的线性加权打分常使高换手、高 PC 或零空头候选排在队列前列

## `positive-control-and-scoped-retirement`
- **等级与状态**：`universal_by_definition` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：对新字段或新结构做小规模探针时必须包含阳性对照（阳性对照正常时零通过才判假设弱，否则先排流程/数据故障）；早期小样本停跑仅作临时降级，永久停用必须限定精确作用域并累计足够去重样本。
- **复用指引**：探针批内置 1 条已知基线阳性对照；停用记录强制绑定 (Region, Universe, Delay, Field/Method) 精确作用域。
- **反例与代价**：未设阳性对照时，单批全 FAIL 可能只是设置枚举错误或数据断更

## `quick-full-unbiased-prescreen-and-raw-precision`
- **等级与状态**：`universal_by_definition` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：表达式与全部设置严格一致时，QUICK 与 FULL 核心指标一致，可作无偏预筛；所有门槛比较必须使用平台原始数值精度（严禁用四舍五入展示值判过线）；API 的 x-ratelimit-*（配额）、Retry-After（轮询间隔）与 429 并发上限三者语义分离。
- **复用指引**：QUICK→FULL 晋级逐条回读完整设置确认无漂移；门槛一律用原始浮点比较；按响应头区分并发限流、单任务退避与配额。
- **反例与代价**：将 429 CONCURRENT_SIMULATION_LIMIT_EXCEEDED 误当配额耗尽会过早停跑；用显示两位小数判 0.70/1.58 会误放行或误杀近线候选
