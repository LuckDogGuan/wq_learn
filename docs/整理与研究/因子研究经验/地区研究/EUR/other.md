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
