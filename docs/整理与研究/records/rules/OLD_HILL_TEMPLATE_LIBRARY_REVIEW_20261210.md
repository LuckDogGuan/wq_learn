# 旧爬山模板入库与去留清单

**记录日期：2026-12-10。核对状态：未开始。**

优先纳入 EUR/MODEL 二阶段的细行业组标准化、组内排序和母式组中性化。稳健归一化作为同范围的辅助对照。GLB 的 10 日衰减适合给现有衰减家族补充历史证据。其余有效实例留在各自原坐标；低效桶按地区、类别、阶段和参数从旧模板导入候选中移出。

本文使用旧爬山五版汇总、差模板日志证据，以及由有序批次断点、同期日志、检查点和结果缓存对应的 11 条实跑记录。旧台账的改善按去重母本计数，完整结果数可以大于母本数。汇总的历史硬门槛通过与日志的旧阶段 PASS 各沿用原口径。以下条目为模板库整理结论。

## 可纳入模板库

| 表达式与参数 | 入库位置和适用条件 | 旧台账与逐条证据 |
|---|---|---|
| `group_zscore(x, subindustry)` | **优先登记为 EUR/MODEL 精修候选。** `x` 取 MATRIX 字段。第一适用范围为 EUR/TOP2500/D1，以 `model26` 同类字段为证据起点。 | EUR/MODEL 二阶段改善 **22/22**。`E5QmL7aP → d5a9vlnK` [L1 第 68 行]，Sharpe **1.76→2.42**，Fitness **1.13→1.76**，Margin **15.74→16.86 bp**。 |
| `group_rank(x, subindustry)` | **登记为组内排序对照。** EUR/TOP2500/D1、MODEL、MATRIX，同一母本或同字段口径下用于比较 2Y 与 Margin 的取舍。现有 `RA-ADM-03-sub-grank-dec10-pos` 是带衰减的复合骨架，可关联证据，单算子形态仍单独描述。 | 旧台账改善 **21/21**。`E5QmL7aP → 3q0GJnaO` [L1 第 40 行]，2Y Sharpe **2.11→2.44**，Margin **15.74→13.20 bp**。 |
| `group_neutralize(B, subindustry)` | **登记为母本组处理对照。** `B` 是已成形的母式。先限 EUR/TOP2500/D1、MODEL，组轴确实需要调整时使用。 | 旧台账改善 **14/15**。`E5QmL7aP → E5QmxrqP` [L1 第 75 行]，Sharpe **1.76→1.96**、Fitness **1.13→1.29**，Margin **15.74→15.72 bp**，SC 缺失。 |
| `normalize(pasteurize(x))` | **纳入低优先的归一化对照。** 先限 EUR/TOP2500/D1、MODEL 的 MATRIX。保留完整两层结构以及当时 `pasteurization=ON` 的设置背景。 | 旧台账改善 **7/8**。`E5QmL7aP → d5a9vlEK` [L1 第 26 行]，Fitness **1.13→1.64**、Margin **15.74→16.99 bp**、换手 **6.59%→9.99%**。样本规模小于前三项。 |
| `ts_decay_linear(B, 10)` | **并入现有衰减家族的历史证据。** 已成形的 GLB/TOPDIV3000/D1、ANALYST 母式用于平滑对照。现有 `REG-GLB-03` 等包含 10 日衰减，可附证据，保留“整式外包衰减”与“复合初筛骨架”的区别。GLB 沿用现有主题或用户请求的准入。 | GLB/ANALYST 二阶段 10 日档改善 **6/6**。`vRkKMJEr → vRkKP6Lr` [L5 第 40 行]，Sharpe **1.23→1.46**、Fitness **0.60→1.00**，改后 **19.17 bp、6.15%**，为旧二阶段 PASS。 |

EUR/MODEL 的五条精修实例使用 `FAST`、设置层 `decay=4`、`truncation=0.01`、`maxTrade=OFF`，同期 SC 均缺失。三种组处理在旧汇总中保住已有门槛的比例较高，但旧总分中位数均下降。入库位置为定向精修或对照，现行初筛轮动和正式检查使用各自口径。旧 `FAST` 等设置作为历史坐标随例保存。

[现行双环条目](../../../../wq_research_v2/config/route1_dual_ring_state.json) · [现行经验库](../../../../wq_research_v2/config/reusable_experience_rules.json) · [现行 FULL 算子对照](TEMPLATE_FIELD_AND_OPERATOR_REVIEW_20261210.md)

## 只保留在原坐标

| 表达式和参数 | 已观察范围 | 保留理由和证据 |
|---|---|---|
| `ts_decay_linear(B, 5)` | GLB/TOPDIV3000/D1、ANALYST、二阶段 | 作为 10 日档的同母本对照。旧汇总 **6/6** 改善，两档可能共用母本。`vRkKMJEr → j235OxZ9` [L5 第 33 行]，改后 **1.42 / 0.96、约 12 bp、9.59% 换手**，旧二阶段 PASS。同母本 10 日在已观察指标上更好。 |
| `ts_decay_linear(x, 10)` | EUR/TOP2500/D1、MODEL、二阶段，输入为原始字段 | `advanced.decay_linear` 为 **2/8** 个母本改善。`E5QmL7aP → xAvl5mPl` [L1 第 33 行]，Fitness **1.13→1.54**、Margin **15.74→17.07 bp**，换手升至 **9.50%**。只作为本坐标的平滑或换手代价对照。 |
| `rank(x)` 与 `ts_rank(x, 66)` | EUR/TOP1200/D1、OTHER、一阶段，`techindi_model` | 旧汇总分别改善 **9/13、3/12**。`ak18AxWv → wpZ195ex` [L3 第 134 行] 与 `→ A1NbQn3g` [L3 第 141 行] 的 Sharpe 分别 **1.22→1.41、1.22→1.32**。前者保留作本坐标截面基线，66 日排名保留作次要对照。 |
| `rank(B)` | EUR/TOP2500/D1、OTHER、一阶段，`techindi_model` | 旧 `economic.cross_sectional_strength` 改善 **8/22**。`pwjNJ7Gx → omL3PkGb` [L4 第 48 行]，Sharpe **2.42→2.45**、Fitness **0.75→0.76**，2Y 和 Margin 仍未过旧阶段门槛。保留外层 rank 这个具体变体，与直接 `rank(x)` 分开。 |
| `ts_target_tvr_decay(zscore(ts_delta(x, 66)), target_tvr=0.08)`，母式窗口 `22` | USA/TOP2000/D1、MODEL、二阶段，`model194`、`altman_z_score_bankruptcy_risk` | 旧窗口补位桶 **4 条 / 2 个母本 / 2 个改善**。`ZY02Zow8 → GrdMVxJo` [L2 第 73 行]，Margin **4.80→约 7 bp**、换手 **16.67%→5.88%**，Sharpe **3.91→3.51**、Fitness **1.92→1.47**，SC 缺失。只作 Margin 专项历史例。 |
| `post.decay` 的 `d=2/5`、`group_neutralize(B, subindustry)` | GBR/OTHER、二阶段 | 旧汇总分别改善 **2/4、3/5、3/5**。只留该范围的弱证据；这三桶缺少本清单中可逐条关联的 Alpha 和完整式。 |
| 旧模型短窗衰减、短均值 | GBR/TOP700/D1、`model38`、MATRIX | v1 的 17 个桶累计记录 **822 次历史硬门槛通过**，改善计数均为零。仅留同坐标的历史参照，跨桶共享母本的程度未知。 |

USA 的窗口变体保留原母式里的目标换手封装。现行 USA/TOP3000、`option3` 的 FULL 对照另有 `leE3XWx8`、`GrXeJGVQ`，其目标换手封装降低换手同时拖累 Sharpe、Fitness。两个坐标各保留自己的效果判断。

## 从旧模板导入候选中淘汰

| 适用的负样本范围 | 表达式与参数 | 实跑证据与处置 |
|---|---|---|
| GBR/UNKNOWN、一阶段 | `ts_delta(x, d)`，`d=10/22/66` | 分别 **0/116、0/118、0/113** 个母本改善，淘汰该范围的旧信息变化桶。 |
| GBR/UNKNOWN、一阶段 | `ts_mean(x, d)`，`d=22/66/120` | 各 **0/115** 改善，淘汰该范围的旧持续性桶。 |
| GBR/UNKNOWN、一阶段 | `reverse(ts_delta(x, 5))`；`rank(x)` | 分别 **0/112、0/108** 改善。同一 `rank` 在 EUR/OTHER 有正例，按原桶处理。 |
| EUR/MODEL、二阶段 | `group_rank(x, industry)`；`group_neutralize(B, industry)` | 分别 **0/9、0/8** 改善，从这批旧模板的导入候选中移出，对应 `subindustry` 桶另有正向证据。 |
| GLB/ANALYST、一阶段 | `ts_zscore(x, d)`，`d=22/66/120`；`ts_delta(ts_delta(x,d),d)`，`d=10/22/66`；另有 `rank(x)` 和 `ts_delta(x,22)` | 历史偏离分别 **0/21、0/24、0/20**；双差分分别 **0/19、0/22、0/19**；排名和 22 日变化分别 **0/23、0/17**。淘汰范围限此前分析字段和一阶段桶。 |
| GBR/UNKNOWN、二阶段 | `ts_av_diff(B, 66)` | **28 条 / 23 母本 / 1 改善**，Margin 变化中位 **−1.025 bp**，淘汰该桶的默认 Margin 补位。 |
| USA/MODEL、三阶段 | `margin.fallback.probe.neighbor.time_window.0`，动态修改第一个候选窗口 | **14 条 / 7 母本 / 1 改善**，**13 条换手失效**，Margin 变化中位 **−3.65 bp**。旧 GBR 日志里引用的 `14/1` 来自这个 USA 三阶段桶，不能替代 USA 二阶段的正例。 |

淘汰对象按表内坐标、阶段、模板名和实际参数定位。历史模板学习中的低优先或停用标签与现行双环黑榜分别保留。其余证据不足的桶、SC/PC 缺失和未观测记录不计入负表现分母。

## 有代码但缺少完整历史结果

| 旧候选 | 表达式与参数 | 适用设想和结果 |
|---|---|---|
| `hu_ge.series2_residual_stddev` | `ts_regression(ts_zscore(a, d), ts_zscore(b, d), d, lag=0, rettype=6)`，`d=120/252，lag=0，rettype=6` | 同数据集、具有经济关系的两个 MATRIX 输入。 五份旧汇总中找到的完整结果为 0 条。 |
| `hu_ge.series2_beta_lagged` | `ts_regression(ts_zscore(a, d), ts_zscore(b, d), d, lag=5, rettype=2)`，`d=120/252，lag=5，rettype=2` | 同数据集、具有经济关系的两个 MATRIX 输入。 五份旧汇总中找到的完整结果为 0 条。 |
| `margin.distribution_winsorize.2` | `winsorize(x, std=3)`，`std=3` | 第二批，原代码要求有集中度证据。 五份旧汇总中找到的完整结果为 0 条。 |
| `margin.distribution_neutralize.2` | `group_neutralize(x, industry)`，`group=industry` | 第二批 Margin 分布修复。与已实跑的普通 post.group_neutralize 用途不同。 五份旧汇总中找到的完整结果为 0 条。 |
| `margin.turnover_decay.d10` | `ts_decay_linear(x, 10)`，`d=10` | 第二批高换手 Margin 路由。与已有实跑的 advanced.decay_linear 或 post.decay 分开。 五份旧汇总中找到的完整结果为 0 条。 |
| `margin.active_return.d120` | `ts_av_diff(x, 120)`，`d=120` | 第二批活跃收益路由。 五份旧汇总中找到的完整结果为 0 条。 |

## 11 条实跑记录和原始定位

母本和改后 ID 均来自旧记录。指标列的顺序为 Sharpe / Fitness / 2Y Sharpe / Margin bp / 换手。`缺` 表示现有记录中该项缺失，`约` 表示来自日志显示精度。阶段状态为当时日志值。

### L1 EUR TOP2500 E5QmL7aP

字段 `model26/mdl26_ep_yield_smartestimate_fy1`。D1，旧阶段 2，`FAST`，设置层 `decay=4`，`truncation=0.01`，`maxTrade=OFF`。

母式 `group_zscore(ts_backfill(group_rank(mdl26_ep_yield_smartestimate_fy1, market), 5), industry)`。母本指标 **1.76 / 1.13 / 2.11 / 15.74 / 6.59%**。指标来源为同一母式和该批完整设置在 history_v4.7.json 的精确缓存键；母本表另有不同时间点的 2Y、Margin、换手。

日志 `/root/worldquont/爬山代码/hill_climbing_v4.7/2026-11-18/16-17-34_3382152/E5QmL7aP_hill_climbing_v4.7.log`。批次时间 `2026-11-21T08:37:57+08:00`。母本断点 `/root/worldquont/爬山代码/hill_climbing_v4.7/E5QmL7aP_checkpoint_v4.7.json`。

| 模板和参数 | 完整改后表达式 | 改后 Alpha ID | 改后指标 | 旧阶段状态和日志行 |
|---|---|---|---|---|
| `fundamental.group_zscore`，`group=subindustry` | `group_zscore(mdl26_ep_yield_smartestimate_fy1, subindustry)` | `d5a9vlnK` | 2.42 / 1.76 / 2.27 / 16.86 / 7.84% | `PENDING`，第 68 行 |
| `cross.group_rank`，`group=subindustry` | `group_rank(mdl26_ep_yield_smartestimate_fy1, subindustry)` | `3q0GJnaO` | 2.10 / 1.32 / 2.44 / 13.20 / 7.48% | `PENDING`，第 40 行 |
| `post.group_neutralize`，`group=subindustry` | `group_neutralize(group_zscore(ts_backfill(group_rank(mdl26_ep_yield_smartestimate_fy1, market), 5), industry), subindustry)` | `E5QmxrqP` | 1.96 / 1.29 / 2.24 / 15.72 / 6.85% | `PENDING`，第 75 行 |
| `cross.robust_normalize` | `normalize(pasteurize(mdl26_ep_yield_smartestimate_fy1))` | `d5a9vlEK` | 1.99 / 1.64 / 2.14 / 16.99 / 9.99% | `PENDING`，第 26 行 |
| `advanced.decay_linear`，`d=10` | `ts_decay_linear(mdl26_ep_yield_smartestimate_fy1, 10)` | `xAvl5mPl` | 1.91 / 1.54 / 2.17 / 17.07 / 9.50% | `PENDING`，第 33 行 |

### L2 USA TOP2000 ZY02Zow8

字段 `model194/altman_z_score_bankruptcy_risk`。D1，旧阶段 2，`SUBINDUSTRY`，设置层 `decay=0`，`truncation=0.05`，`maxTrade=OFF`。

母式 `ts_target_tvr_decay(zscore(ts_delta(altman_z_score_bankruptcy_risk, 22)), target_tvr=0.08)`。母本指标 **3.91 / 1.92 / 3.91 / 4.80 / 16.67%**。指标来源为SQLite candidates 顶层源母本指标；没有用后来被改写的 best_stats 作为改前数据。

日志 `/root/worldquont/爬山代码/hill_climbing_v4.7/2026-09-02/09-32-57_2870855/ZY02Zow8_hill_climbing_v4.7.log`。批次时间 `2026-09-07T03:36:55+08:00`。母本断点 `/root/worldquont/爬山代码/hill_climbing_v4.7/ZY02Zow8_checkpoint_v4.7.json`。

| 模板和参数 | 完整改后表达式 | 改后 Alpha ID | 改后指标 | 旧阶段状态和日志行 |
|---|---|---|---|---|
| `margin.fallback.probe.neighbor.time_window.0`，`position=0，target_type=time_window，ts_delta_window_before=22，ts_delta_window_after=66，target_tvr=0.08` | `ts_target_tvr_decay(zscore(ts_delta(altman_z_score_bankruptcy_risk, 66)), target_tvr=0.08)` | `GrdMVxJo` | 3.51 / 1.47 / 缺 / 约 7.00 / 5.88% | `PENDING`，第 73 行 |

### L3 EUR TOP1200 ak18AxWv

字段 `techindi_model/predicted_fifth_quantile_ten_day_return_15`、`techindi_model/predicted_first_quantile_five_day_return_15`。D1，旧阶段 1，`FAST`，设置层 `decay=6`，`truncation=0.08`，`maxTrade=ON`。

母式 `ts_decay_linear(group_zscore(subtract(predicted_fifth_quantile_ten_day_return_15, predicted_first_quantile_five_day_return_15), subindustry), 5)`。母本指标 **1.22 / 0.56 / 缺 / 缺 / 缺**。指标来源为SQLite candidates 顶层源母本指标；没有用后来被改写的 best_stats 作为改前数据。

日志 `/root/worldquont/爬山代码/hill_climbing_v4.7/2026-09-19/20-28-11_508217/ak18AxWv_hill_climbing_v4.7.log`。批次时间 `2026-09-20T08:53:14+08:00`。母本断点 `/root/worldquont/爬山代码/hill_climbing_v4.7/ak18AxWv_checkpoint_v4.7.json`。

| 模板和参数 | 完整改后表达式 | 改后 Alpha ID | 改后指标 | 旧阶段状态和日志行 |
|---|---|---|---|---|
| `stage0.cross_sectional_rank` | `rank(predicted_fifth_quantile_ten_day_return_15)` | `wpZ195ex` | 1.41 / 0.68 / 1.76 / 4.59 / 15.25% | `PENDING`，第 134 行 |
| `stage0.time_series_rank`，`d=66` | `ts_rank(predicted_fifth_quantile_ten_day_return_15, 66)` | `A1NbQn3g` | 1.32 / 0.57 / 缺 / 约 4.00 / 16.25% | `PENDING`，第 141 行 |

### L4 EUR TOP2500 pwjNJ7Gx

字段 `techindi_model/predicted_third_quantile_one_day_return_15`。D1，旧阶段 1，`SLOW`，设置层 `decay=5`，`truncation=0`，`maxTrade=OFF`。

母式 `zscore(quantile(predicted_third_quantile_one_day_return_15))`。母本指标 **2.42 / 0.75 / 缺 / 1.91 / 47.88%**。指标来源为SQLite candidates 顶层源母本指标；没有用后来被改写的 best_stats 作为改前数据。

日志 `/root/worldquont/爬山代码/hill_climbing_v4.7/2026-09-19/20-28-11_508217/pwjNJ7Gx_hill_climbing_v4.7.log`。批次时间 `2026-09-21T08:46:59+08:00`。母本断点 `/root/worldquont/爬山代码/hill_climbing_v4.7/pwjNJ7Gx_checkpoint_v4.7.json`。

| 模板和参数 | 完整改后表达式 | 改后 Alpha ID | 改后指标 | 旧阶段状态和日志行 |
|---|---|---|---|---|
| `economic.cross_sectional_strength` | `rank(zscore(quantile(predicted_third_quantile_one_day_return_15)))` | `omL3PkGb` | 2.45 / 0.76 / 缺 / 约 2.00 / 47.50% | `FAIL`，第 48 行 |

### L5 GLB TOPDIV3000 vRkKMJEr

字段 `analyst69/anl69_analyst_best_eeps_nxt_yr`。D1，旧阶段 2，`INDUSTRY`，设置层 `decay=0`，`truncation=0.08`，`maxTrade=OFF`。

母式 `rank(group_rank(min(max(ts_delta(anl69_analyst_best_eeps_nxt_yr, 120), -3), 64), subindustry))`。母本指标 **1.23 / 0.60 / 缺 / 缺 / 缺**。指标来源为SQLite candidates 顶层源母本指标；没有用后来被改写的 best_stats 作为改前数据。

日志 `/root/worldquont/爬山代码/hill_climbing_v4.7/2026-09-02/09-32-57_2870855/vRkKMJEr_hill_climbing_v4.7.log`。批次时间 `2026-09-02T10:11:25+08:00`。母本断点 `/root/worldquont/爬山代码/hill_climbing_v4.7/vRkKMJEr_checkpoint_v4.7.json`。

| 模板和参数 | 完整改后表达式 | 改后 Alpha ID | 改后指标 | 旧阶段状态和日志行 |
|---|---|---|---|---|
| `post.decay`，`d=5` | `ts_decay_linear(rank(group_rank(min(max(ts_delta(anl69_analyst_best_eeps_nxt_yr, 120), -3), 64), subindustry)), 5)` | `j235OxZ9` | 1.42 / 0.96 / 缺 / 约 12.00 / 9.59% | `PASS`，第 33 行 |
| `post.decay`，`d=10` | `ts_decay_linear(rank(group_rank(min(max(ts_delta(anl69_analyst_best_eeps_nxt_yr, 120), -3), 64), subindustry)), 10)` | `vRkKP6Lr` | 1.46 / 1.00 / 1.69 / 19.17 / 6.15% | `PASS`，第 40 行 |

### 黑榜分桶的样例与 Alpha 索引

每行展开式与 Alpha ID 都来自同一个历史桶。Alpha ID 是该桶的证据索引。完整原始出处为 `/root/worldquont/Core/factor/templates/forum_catalog/差模板日志证据.json`，其事件来源为旧 `events_v5.jsonl`。其中 USA/MODEL 三阶段的 `14/1` 也见 `2026-10-12/21-04-06_3927583/mLgxE56X_hill_climbing_v4.7.log` 第 19 行。

| 区域 / 类别 / 阶段 | 参数 | 实跑式样例 | 桶内 Alpha ID 索引 |
|---|---|---|---|
| USA/MODEL/3 | `margin.fallback.probe.neighbor.time_window.0`，`position=0，target_type=time_window` | `ts_delay(ts_target_tvr_decay(scale(ts_delta(cash_equivalents_to_liabilities_ratio, 5)), target_tvr=0.08), 2)` | `3q9age9P`、`58QaNkQX`、`E5vrPQ20` |
| EUR/MODEL/2 | `post.group_neutralize`，`group=industry` | `group_neutralize(ts_backfill(sector_relative_investment_rank, 5), industry)` | `0mR819v6`、`0mR9dn96`、`0mRQGQqr` |
| EUR/MODEL/2 | `cross.group_rank`，`group=industry` | `group_rank(sector_relative_investment_rank, industry)` | `1YxQxMNK`、`3q963zkZ`、`883qlOGm` |
| GBR/UNKNOWN/1 | `economic.cross_sectional_strength` | `rank(group_zscore(ts_delta(winsorize(sharesout, std=3), 5) - ts_delta(winsorize(close, std=3), 10), subindustry))` | `0mRXaJ7K`、`0mRgjW01`、`0mRjnqp8` |
| GBR/UNKNOWN/1 | `economic.persistence`，`d=22` | `ts_mean(group_zscore(ts_delta(winsorize(sharesout, std=3), 5) - ts_delta(winsorize(close, std=3), 10), subindustry), 22)` | `0mRXzqap`、`0mRYo3d8`、`0mRdEnjv` |
| GBR/UNKNOWN/1 | `economic.information_change`，`d=66` | `ts_delta(group_zscore(ts_delta(winsorize(sharesout, std=3), 5) - ts_delta(winsorize(close, std=3), 10), subindustry), 66)` | `0mRdkr1G`、`1YxKj5EM`、`1YxPRm8R` |
| GBR/UNKNOWN/1 | `economic.information_change`，`d=22` | `ts_delta(group_zscore(ts_delta(winsorize(sharesout, std=3), 5) - ts_delta(winsorize(close, std=3), 10), subindustry), 22)` | `0mRdXvO2`、`0mRkRO61`、`0mRkZQN2` |
| GBR/UNKNOWN/1 | `economic.information_change`，`d=10` | `ts_delta(group_zscore(ts_delta(winsorize(sharesout, std=3), 5) - ts_delta(winsorize(close, std=3), 10), subindustry), 10)` | `0mRraG26`、`1YxNYawM`、`2rOqVZ6P` |
| GBR/UNKNOWN/1 | `economic.persistence`，`d=66` | `ts_mean(group_zscore(ts_delta(winsorize(sharesout, std=3), 5) - ts_delta(winsorize(close, std=3), 10), subindustry), 66)` | `0mRNpnlG`、`0mRRY7Wq`、`0mRY0okK` |
| GBR/UNKNOWN/1 | `economic.persistence`，`d=120` | `ts_mean(group_zscore(ts_delta(winsorize(sharesout, std=3), 5) - ts_delta(winsorize(close, std=3), 10), subindustry), 120)` | `0mRddeMr`、`1YxZYQwQ`、`1YxxE7QX` |
| GBR/UNKNOWN/1 | `economic.short_reversal`，`d=5` | `reverse(ts_delta(group_zscore(ts_delta(winsorize(sharesout, std=3), 5) - ts_delta(winsorize(close, std=3), 10), subindustry), 5))` | `1YxO2ZGX`、`2rOjL5b5`、`2rOnJRwJ` |
| GLB/ANALYST/1 | `economic.historical_surprise`，`d=66` | `ts_zscore(ts_quantile(vec_sum(min_estimate_eps_annual12), 5), 66)` | `1YwrR0nk`、`2rO1k7ZJ`、`3ql8aRXg` |
| GLB/ANALYST/1 | `economic.cross_sectional_strength` | `rank(ts_quantile(vec_sum(min_estimate_eps_annual12), 5))` | `1YwrY6Jm`、`58lXANl6`、`A1loqm5Y` |
| GLB/ANALYST/1 | `economic.information_acceleration`，`d=22` | `ts_delta(ts_delta(ts_quantile(vec_sum(min_estimate_eps_annual12), 5), 22), 22)` | `1Ywr1owJ`、`1YwrR0ak`、`2rlYGK0P` |
| GLB/ANALYST/1 | `economic.historical_surprise`，`d=22` | `ts_zscore(ts_quantile(vec_sum(min_estimate_eps_annual12), 5), 22)` | `0mw1eEX8`、`6Xl5QNYP`、`6Xl5kLgG` |
| GLB/ANALYST/1 | `economic.historical_surprise`，`d=120` | `ts_zscore(ts_quantile(vec_sum(min_estimate_eps_annual12), 5), 120)` | `1YwrY67X`、`2rl3Qvl8`、`6Xl5VGAJ` |
| GLB/ANALYST/1 | `economic.information_acceleration`，`d=10` | `ts_delta(ts_delta(ts_quantile(vec_sum(min_estimate_eps_annual12), 6), 10), 10)` | `2rl3NjPw`、`6Xl5QNaP`、`9qXNqgRK` |
| GLB/ANALYST/1 | `economic.information_acceleration`，`d=66` | `ts_delta(ts_delta(ts_quantile(vec_sum(min_estimate_eps_annual12), 6), 66), 66)` | `0mwJG80v`、`58lPjzRk`、`88lMQ6o7` |
| GLB/ANALYST/1 | `economic.information_change`，`d=22` | `ts_delta(ts_quantile(vec_sum(min_estimate_eps_annual12), 5), 22)` | `0mwJ5N98`、`1YwM315k`、`6Xlkogrp` |

## 待办核对

**状态：未开始。** 以下条目登记供后续核对，模板库是否调整由后续决策记录。

- [ ] **核对 11 条历史记录的对应关系。** 按批次断点与日志逐项对齐母本和改后 Alpha ID、表达式、字段、Universe、D1 设置、指标精度及 SC/PC 缺项。记录有差异的来源。
- [ ] **核对红榜的现有模板库归属。** 对照同式、复合骨架和精修角色，记录拟合并的条目、拟单列的对照和仅留原坐标的样例。保留 EUR/MODEL 与 GLB/ANALYST 的适用边界。
- [ ] **核对黑榜的适用范围。** 对照模板 ID、参数、地区、类别和阶段，保留 `industry` 与 `subindustry` 的差异，以及 USA 二阶段正例和三阶段低效桶的独立口径。
- [ ] **汇总核对结果供决定。** 记录采纳、留原坐标、淘汰或证据不足的结论，以及对应 Alpha ID、日志行号和旧阶段门槛状态。

另见 [5-Skill 与路线⑦计划的待办核对](../../../5-skills/5SKILL_VS_ROUTE7_EVALUATION_AND_DECISION_20261210.md#七待办核对未开始)。

## 数据来源

- 逐条实跑表达式和指标来自广州归档 `/root/worldquont/maintenance-archives-20261210/hill-source_state_v6.sqlite3.zst` 的 `batches` 与 `candidates` 表，以及本文件逐例列出的日志、检查点和 `history_v4.7.json` 缓存。
- 五版历史覆盖和样本计数来自广州 `/root/worldquont/Core/runtime_data/template_usage/summary.csv` 及 `summary_v2.csv` 至 `summary_v5.csv`。
- [仓库留存的差模板日志证据](../../../../legacy_core/Core/factor/templates/forum_catalog/差模板日志证据.json) 与 [旧模板登记和改善统计口径](../../../../legacy_core/Core/factor/template_usage.py#L965)。

