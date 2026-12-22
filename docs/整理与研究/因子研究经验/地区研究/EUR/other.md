# EUR / other

**研究机制**　先从数据集说明识别机制，分别验证数值、覆盖及与现有因子独立性。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1200 | 36 | 2 | 34 | 3,841 | 3 | 108 / 0 | 0 / 0 | 0 |
| TOP2500 | 36 | 5 | 31 | 3,841 | 128 | 1294 / 264 | 331 / 250 | 0 |
| TOP400 | 36 | 0 | 36 | 3,841 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP800 | 36 | 0 | 36 | 3,841 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOPCS1600 | 36 | 0 | 36 | 3,841 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP2500 | `techindi_model` | 1,214 | 1,214 |
| TOP2500 | `dl_riskfree_returns` | 224 | 224 |
| TOP1200 | `dl_riskfree_returns` | 65 | 65 |
| TOP2500 | `ai_news_scores` | 64 | 64 |
| TOP1200 | `stock_cluster_dl` | 62 | 62 |
| TOP2500 | `news_sentiment_dl` | 32 | 32 |
| TOP2500 | `other455` | 24 | 24 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP2500 | `probability_fourth_quantile_one_day_bucket_zero_14` | 待核 | 91 | 64 |
| TOP2500 | `tm_18_r1_r5_r10_rh_ah3_glb_d1_r1_q3_p2` | 待核 | 59 | 53 |
| TOP2500 | `tm_15_r1_r5_r10_rh_glb_d1_r5_q4_p3` | 待核 | 48 | 44 |
| TOP2500 | `probability_fifth_bucket_one_day_label_one_18` | 待核 | 32 | 11 |
| TOP2500 | `probability_fourth_quantile_one_day_bucket_three_14` | 待核 | 17 | 11 |

- 常用算子（主类别关联频次）　`ts_backfill` 1,666、`group_rank` 912、`ts_decay_linear` 821、`reverse` 803、`group_zscore` 766、`ts_mean` 700。
- FULL 失败项　`LOW_FITNESS` 165、`LOW_SUB_UNIVERSE_SHARPE` 151、`IS_LADDER_SHARPE` 105、`LOW_SHARPE` 92、`LOW_2Y_SHARPE` 73。
- 骨架数　114。最高频结构 `group_rank(ts_zscore(ts_decay_linear(ts_backfill(F1,NUM),NUM),NUM),group_cartesian_product(group_or_constant,group_or_constant))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `88GGl5WX` | TOP2500 | 1.84 / 1.01 | 5.98 bp | 零记录 FAIL |
| `MPgg7MvM` | TOP2500 | 1.72 / 0.91 | 5.58 bp | LOW_FITNESS、IS_LADDER_SHARPE |
| `2rGG1xpw` | TOP2500 | 1.96 / 1.02 | 5.45 bp | LOW_SUB_UNIVERSE_SHARPE、LOW_2Y_SHARPE |

## 待验证方向

- 围绕先从数据集说明识别机制，分别验证数值、覆盖及与现有因子独立性选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP1200 | `other455` | 1500 | 0.9599 / 1.0 |
| TOP1200 | `techindi_model` | 798 | 0.9999 / 0.9507 |
| TOP2500 | `news_sentiment_nlp` | 23 | 0.9134 / 1.0 |
| TOP2500 | `search_interest` | 5 | 0.7815 / 1.0 |
| TOP400 | `other455` | 1500 | 0.9599 / 1.0 |
| TOP400 | `techindi_model` | 798 | 0.9999 / 0.9507 |
| TOP800 | `other455` | 1500 | 0.9599 / 1.0 |
| TOP800 | `techindi_model` | 798 | 0.9999 / 0.9507 |
| TOPCS1600 | `other455` | 1500 | 0.9599 / 1.0 |
| TOPCS1600 | `techindi_model` | 798 | 0.9999 / 0.9507 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)

## 历史回测与优化实证补充
> 口径：聚合 `.scratch/region_evidence/EUR.json`（全局覆盖 CSV、`OPTIMIZATION_LEDGER.json`、`synced_guangzhou/screen_*.csv`、`alphaforge_v4_runs/*.jsonl`）；快照边界：台账截至 2026-12-14、落盘 2026-12-22。历史指标非现行终检。

### 1. 去重后的历史实测规模
- 证据包 other 桶：1,666 条记录（QUICK 1,402 / FULL 264）；Sh≥0.80 331、Sh≥1.25 250、Double-2 0；覆盖 TOP1200/TOP2500。
- 全局口径：`synced_guangzhou` 去重 Alpha 27,411（Sh≥1.25 3,506、Double-2 55）；台账 EFF 37 / INEFF 40；单轴父子 1,251 对（+108 / −1,069）。

### 2. 高频 FULL 失败项分布（真实计数降序）
| 失败项 | 次数 |
|---|---:|
| LOW_FITNESS | 165 |
| LOW_SUB_UNIVERSE_SHARPE | 151 |
| IS_LADDER_SHARPE | 105 |
| LOW_SHARPE | 92 |
| LOW_2Y_SHARPE | 73 |
| HIGH_TURNOVER | 1 |

### 3. 已验证有效/无效杠杆（台账机制，已剥离运维噪声）
- 有效：techindi_model 极简 4 层模板 `group_rank(ts_zscore(ts_decay_linear(ts_backfill(x,21),10),126), country*subindustry)` 126 条中 21 条≥0.80、12 条≥1.25（EFF-47）；后置行业中性门控 `if_else(rank(adv20)>0.45, group_neutralize(min(rank(A),rank(B)), industry), 0)` + COUNTRY d=2 tr=0.06 + `tail(0.20,0.80,0.5)` 得 zqAgqzRd（Sh 2.31、Sub 1.31/1.20、SC 0.1974、PC 0.6864，EFF-48、EFF-49）；轻门控 `adv20>0.15` 修 Sub-Uni（EFF-46）；1 日分位字段短衰减 d=2..3 配 126d ts_rank（EFF-45）。
- 无效：波动率缩放 `divide(ts_mean(x,10), ts_std_dev(returns,22))` 最高 Sh 0.77（INEFF-49）；wpNNaEN1 第 3 轮降 PC 反升至 0.718–0.730（INEFF-49）；值域 [-1,0] 的 reverse+adv20 门控用 0.5 中性值错位 0/70（INEFF-50）；PPA-First `fails=[]` 但 IS_LADDER WARNING 的假通过需拦截（INEFF-50）；ai_news_scores 0/64 最高 0.48（INEFF-32）；other596 0/64 最高 0.37（INEFF-43）；other553 最高 0.62（INEFF-51）；冷门集盲扫仅弱信号（INEFF-89）。

### 4. 配置分布观察（经验倾向，需复验）
- 全局设置（证据包未给类别切片）：中性化 SUBINDUSTRY 12,308、COUNTRY 4,282、RAM 4,052、CROWDING 2,000、FAST 1,469、STATISTICAL 1,054；Decay 0 占 25,064（已记录 28,262）；Truncation 0.04/0.06/0.08 为 17,227/7,081/3,804；Universe 以 TOP2500 为主、TOP1200 次之。
- 类别经验倾向：techindi_model 的 tm_* 在 TOP2500 优先 COUNTRY d=2、tr=0.06、短 decay 2–3；门控中性值必须与信号值域一致（0 与 0.5 不可混用）；高换手模板再评估 tvr decay。

> 返回：[EUR README](README.md) · 关联：[model](model.md)、[news](news.md)
