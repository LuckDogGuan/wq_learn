# 中性化、分组与风险模型

> 所属索引：[分类专题总览](README.md)｜权威源：[rules.jsonl](../rules.jsonl)｜收录规则：**10** 条（更新：`2026-12-22`）

## `neutralization-is-field-scope-dependent`
- **等级与状态**：`scope_specific` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：region=GBR；universe=TOP700；delay=1；goal_program=RA_RESEARCH；dataset=model26；fields=mdl26_stm_prc_rt_fy1_rnngs；field_type=MATRIX；operators=ts_zscore,rank,ts_mean,quantile；neutralization=MARKET,SUBINDUSTRY,NONE；platform_stage=SIMULATION,RISK_NEUTRALIZED_GATES
- **核心规则**：Neutralization 对原始和风险中性指标的影响依赖 Region、Universe、字段族和表达式；不能把 SUBINDUSTRY 等设置写成通用降 PC 或提 Sharpe 规则。
- **复用指引**：把 neutralization 当独立实验轴；迁移到新 Region/Universe 时重测完整 gate profile 和 PC。
- **反例与代价**：['GBR qMNZ SUBINDUSTRY raw Sharpe 2.54–2.60 但 RN Fitness 0.89–0.93 失败；NONE 出现 Short Count=0']

## `neutralization-same-field-ram-vs-statistical-sw02-split`
- **等级与状态**：`same_region_transferable` · `controlled_comparison` · 置信度 `medium` · 状态 `active` · 适用范围：region=EUR；delay=1；goal_program=REGULAR；dataset=model26,model39；fields=mdl39_score,avg_pct_change_estimate_year_ebitda_60d；field_type=MATRIX；operators=ts_zscore,group_rank,signed_power,quantile；neutralization=REVERSION_AND_MOMENTUM,STATISTICAL；platform_stage=SIMULATION,QUALITY_GATES,CORRELATION
- **核心规则**：同一 EUR PV+MODEL 双腿字段可裂变为两个正交交付位：一支锁 RAM + signed_power(4.0)，另一支用 STATISTICAL + SW-02 ts_zscore(group_rank(eb60, subindustry), 66) + signed_power(2.0)；实测日频 .diff() 相关 0.5356（<=0.60），得到 gJgK6q9O（33.4bp, PC=0.6323）与 9qdKqZEK（S=2.00, 12.0bp, PC=0.6545）两个 EUR Useful。
- **复用指引**：对同字段候选先记录母本与 axes，再单轴测 RAM vs STATISTICAL+SW-02 与幂次；当前相关和 PC 合格才判 apply，否则 retest/adapt。
- **反例与代价**：['INEFF-93：ASI 单字段 imb5_score 只做调参无法裂变，PC 卡在 0.7325–0.7906', 'md 位置变化归因缺口：严格同字段同算子换层可匹配父子为 0 条，历史方向改善多含多变量']

## `neutralization-asi-fast-raises-margin-lowers-pc`
- **等级与状态**：`scope_specific` · `controlled_comparison` · 置信度 `medium` · 状态 `active` · 适用范围：region=ASI；universe=MINVOL1M；delay=1；goal_program=REGULAR；dataset=other436；fields=price_volume_60d_regress_return_pred,oth436_divyld；field_type=MATRIX；operators=group_backfill,signed_power,quantile；neutralization=FAST,STATISTICAL；platform_stage=SIMULATION,QUALITY_GATES
- **核心规则**：ASI/MINVOL1M 的 pv60r×oth436 家族上，把 STATISTICAL 换成 FAST 并配 signed_power(1.6) + d=12 + t=0.10，可使 Margin +37%（7.3→10.0bp）、PC=0.6464、SC=0.264，且与 wp2X6dKx 相关从 0.3420 降至 0.2257；但仍须同时过日本子市场与 robust 检查。
- **复用指引**：先在当前 ASI 双腿家族做 FAST vs STATISTICAL 单轴，记录 Margin、PC、JPN、Robust；仅当四项均不退化才可沿用。
- **反例与代价**：['INEFF-86：ASI/MINVOL1M 纯 rsk60 单集在 FAST 下最优 Vkm91Xq8 仅 Robust 84.4%/85.0%，仍失败', 'INEFF-99：ASI 上过激 target_tvr/sp 会伤日本子市场']

## `neutralization-eur-slow-and-fast-weak`
- **等级与状态**：`cross_region_observed` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：region=EUR,GLB；universe=TOP1200,LARGE；delay=1；goal_program=REGULAR；dataset=model26,model77,pv47；fields=avg_pct_change_estimate_year_ebitda_60d,pv47_spret；field_type=MATRIX；neutralization=SLOW,SLOW_AND_FAST,STATISTICAL,REVERSION_AND_MOMENTUM,FAST；platform_stage=SIMULATION,QUALITY_GATES
- **核心规则**：SLOW / SLOW_AND_FAST 中性化在 EUR/TOP1200 与 ARC 双腿截面上偏弱：EUR 测试 Sharpe 仅 0.00–1.08；ARC eb60×pv47 在 SLOW_AND_FAST 下从 2.46/1.97 崩到 0.56/0.28。EUR/ARC 应先比较 STATISTICAL/RAM/FAST，不要因名称含 FAST 就默认稳健。
- **复用指引**：遇到 SLOW/SLOW_AND_FAST 先判 retest：用当前同式与 STATISTICAL/RAM/FAST 跑单轴；若同样抽干则 reject 该中性化。
- **反例与代价**：['EFF-06/EFF-18 显示 decay 与中性化轴在其他骨架可抬 Margin，但那是 decay 而非 SLOW 中性化', '本结论只针对 EUR/ARC 已测样本']

## `neutralization-glb-critical-pc-lock-ram-not-country`
- **等级与状态**：`cross_region_observed` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：region=GLB,EUR；universe=TOPDIV3000,TOP2500；delay=1；goal_program=REGULAR；dataset=fundamental44,dl_riskfree_returns,model77,model110；field_type=MATRIX；neutralization=REVERSION_AND_MOMENTUM,COUNTRY,SUBINDUSTRY；platform_stage=SIMULATION,QUALITY_GATES,CORRELATION
- **核心规则**：GLB/TOPDIV3000 在 PC 处于 0.65–0.72 临界区时，应锁定 REVERSION_AND_MOMENTUM (RAM) 作为交付中性化；切 COUNTRY 虽能把 Margin 推到 15–17bp、Fitness 破双 2，但会把 PC 比同式 RAM 抬高约 +0.04~+0.10（C-2 0.686→0.720/0.732；C-2c 0.614→0.712 ge70=1），导致无法过 PC<0.70。
- **复用指引**：临界 PC 的 GLB 因子先锁 RAM 并做 COUNTRY/SUBINDUSTRY 单轴对照；若切 COUNTRY 使 PC>=0.70，判 reject 或改换非拥挤腿。
- **反例与代价**：['INEFF-82：C-2 COUNTRY d=12/15 PC=0.7203/0.7321，C-2c COUNTRY d=20 PC=0.7115 ge70=1 均失败', 'EFF-68 也提示 RAM 对 analyst_monthquarter_120d 易压低 EMEA，必须分区验证']

## `neutralization-glb-emea-hard-check-preserve-country-group`
- **等级与状态**：`same_region_transferable` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：region=GLB；universe=TOPDIV3000；delay=1；goal_program=REGULAR；dataset=fundamental44,dl_riskfree_returns；field_type=MATRIX；operators=group_zscore,group_neutralize,ts_mean；neutralization=REVERSION_AND_MOMENTUM,COUNTRY,STATISTICAL；platform_stage=SIMULATION,QUALITY_GATES
- **核心规则**：GLB 精修必须把 LOW_GLB_EMEA_SHARPE 当阻塞硬检：RAM 下保留内层 group_zscore(..., country) 是保 EMEA>=1.00 的必需条件（保留组 EMEA 1.01–1.18 PASS；剥除后 0.47–0.69 阻塞）；且 <=8 算子 PPA 形态会把 EMEA<1.00 伪装成 WARNING，不能只看 fails 列表。
- **复用指引**：GLB 任何 RAM 精修都先保留内层 country 分组并核 EMEA；出现 LOW_GLB_EMEA_SHARPE<1.00 即判 adapt 或 reject，不因 PPA WARNING 放行。
- **反例与代价**：['INEFF-73：无 country 分组切 RAM 后 EMEA 0.47–0.69 全阻塞', 'INEFF-76：reverse(min(rank(reverse(...)))) 即使带 country 分组 EMEA 仍 0.77–0.94', 'INEFF-83：Wj3vPRVo 加 ts_mean(5) 4/4 EMEA 0.14–0.50；RAM d=22/25 EMEA 0.32–0.35']

## `small-group-neutralize-concentration-trap`
- **等级与状态**：`universal_by_definition` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：在成分股仅 2~3 只的细分组内，group_rank 会输出固定 0/1 极值，group_zscore 会除以极小标准差，导致资金集中到极少数标的并触发权重集中风险；分组变换前须核查组内样本量。
- **复用指引**：对中小股票池或交叉分组先检查组内有效标的数；样本过稀时放粗分组层级或改用全市场/行业级中性化。
- **反例与代价**：在大盘宽池（TOP3000）中大多数 subindustry 样本充足，但在 TOP500/TOP600 或交叉分组中高频触发

## `raw-vs-risk-neutralized-dual-check`
- **等级与状态**：`cross_region_observed` · `controlled_comparison` · 置信度 `high` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：原始 Sharpe/Fitness 高不代表可提交：风险中性化后 Sharpe/Margin 可能明显崩塌（尤其绝对估值水平类因子），且权重集中告警可能持续，必须同时核查原始与风险中性化诊断指标。
- **复用指引**：每次评估同时看原始与风险中性化留存率；若估值水平因子在风险中性后 Margin 崩塌，改写为边际变化、行业相对化或换分母。
- **反例与代价**：行业中性化不等同于风险因子中性化，过行业中性仍可能在风险中性诊断下失守

## `regression-neut-factor-isolation`
- **等级与状态**：`universal_by_definition` · `formal_definition` · 置信度 `high` · 状态 `active` · 适用范围：通用/未限坐标
- **核心规则**：用 regression_neut 从质量等目标信号中剔除估值等已知风格暴露取残差，可避免把便宜误当高质量；但必须检查残差与原始目标信号的相关性，防止把目标 Alpha 一并剔除。
- **复用指引**：回归中性化前先对两腿做同尺度标准化，并对照原始信号与残差的相关性及指标留存。
- **反例与代价**：若两腿原始量纲未先标准化（如均先 group_zscore），回归斜率会被大尺度离群值主导

## `glb-neutralization-prior-vs-controlled`
- **等级与状态**：`conflicted` · `controlled_comparison` · 置信度 `medium` · 状态 `conflicted` · 适用范围：region=GLB,EUR
- **核心规则**：【冲突仲裁】早期观测曾概括全球多市场池主力中性化为 SLOW_AND_FAST/CROWDING，但受控实验在临界 PC 区间显示锁定 RAM 更稳、且 EUR 上 SLOW_AND_FAST 偏弱；地区中性化口诀仅作待验假设，须按字段族与 PC 区间受控对比。
- **复用指引**：先按现有受控基线（如临界 PC 优先试 RAM 并保留必要国家分组）测试，再以单轴 A/B 比较 SLOW_AND_FAST，不预设单一必选方案。
- **反例与代价**：早期宽池观察中 SLOW_AND_FAST 曾对部分高风格暴露因子有效，但不能推广为 GLB 通用硬规
