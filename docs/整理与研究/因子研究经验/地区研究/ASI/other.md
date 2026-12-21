# ASI / other

**研究机制**　先从数据集说明识别机制，分别验证数值、覆盖及与现有因子独立性。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MINVOL10M | 27 | 0 | 27 | 2,638 | 0 | 0 / 0 | 0 / 0 | 0 |
| MINVOL1M | 27 | 2 | 25 | 2,638 | 14 | 120 / 0 | 0 / 0 | 0 |
| TOP500 | 27 | 0 | 27 | 2,638 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| MINVOL1M | `other496` | 64 | 64 |
| MINVOL1M | `mmp_nlp_sentiment` | 56 | 56 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| MINVOL1M | `avg_hold_topic_score` | 待核 | 16 | 0 |
| MINVOL1M | `average_overweight_mention_score` | 待核 | 8 | 0 |
| MINVOL1M | `avg_insider_trading_topic_score` | 待核 | 8 | 0 |
| MINVOL1M | `bearish_topic_sum_bbgnews` | 待核 | 8 | 0 |
| MINVOL1M | `buy_recommendation_mention_sum` | 待核 | 8 | 0 |

- 常用算子（主类别关联频次）　`ts_backfill` 120、`group_rank` 64、`reverse` 60、`group_zscore` 56、`ts_mean` 56、`ts_decay_linear` 36。
- FULL 失败项　未记录。
- 骨架数　10。最高频结构 `group_rank(ts_decay_linear(ts_backfill(F1,NUM),NUM),group_or_constant)`。


## 待验证方向

- 围绕先从数据集说明识别机制，分别验证数值、覆盖及与现有因子独立性选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| MINVOL10M | `dl_riskfree_returns` | 57 | 1.0 / 0.9507 |
| MINVOL10M | `acquisition_model` | 15 | 0.9177 / 0.9507 |
| MINVOL1M | `dl_riskfree_returns` | 57 | 1.0 / 0.9507 |
| MINVOL1M | `acquisition_model` | 15 | 0.9177 / 0.9507 |
| TOP500 | `dl_riskfree_returns` | 57 | 1.0 / 0.9507 |
| TOP500 | `acquisition_model` | 15 | 0.9177 / 0.9507 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
