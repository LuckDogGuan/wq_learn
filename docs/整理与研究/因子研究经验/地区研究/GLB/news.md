# GLB / news

**研究机制**　新信息冲击、新闻数量与情绪分歧、信息衰减、覆盖偏差。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MINVOL10M | 15 | 0 | 15 | 418 | 0 | 0 / 0 | 0 / 0 | 0 |
| MINVOL1M | 15 | 0 | 15 | 418 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP3000 | 15 | 2 | 13 | 418 | 7 | 160 / 1 | 1 / 1 | 1 |
| TOPDIV3000 | 15 | 2 | 13 | 418 | 8 | 129 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOPDIV3000 | `news36` | 119 | 119 |
| TOP3000 | `news73` | 92 | 92 |
| TOP3000 | `news59` | 90 | 90 |
| TOPDIV3000 | `news7` | 50 | 50 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP3000 | `mws59_event_fiscal_year` | VECTOR | 61 | 1 |
| TOPDIV3000 | `mws36_sentiment_positive_confidence` | VECTOR | 48 | 0 |
| TOP3000 | `nws73_djnsubject` | VECTOR | 39 | 0 |
| TOP3000 | `mws59_event_time_value` | VECTOR | 29 | 0 |
| TOPDIV3000 | `mws36_novelty` | VECTOR | 29 | 0 |

- 常用算子（主类别关联频次）　`ts_backfill` 290、`vec_avg` 240、`group_zscore` 125、`group_rank` 94、`ts_zscore` 88、`ts_decay_linear` 53。
- FULL 失败项　`CONCENTRATED_WEIGHT` 1、`LOW_2Y_SHARPE` 1、`LOW_FITNESS` 1、`LOW_GLB_AMER_SHARPE` 1、`LOW_GLB_APAC_SHARPE` 1。
- 骨架数　71。最高频结构 `min(rank(group_zscore(ts_backfill(vec_avg(F1),NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。


## 待验证方向

- 围绕新信息冲击、新闻数量与情绪分歧、信息衰减、覆盖偏差选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| MINVOL10M | `news73` | 22 | 1.0 / 0.9507 |
| MINVOL10M | `news59` | 2 | 0.9736 / 0.9507 |
| MINVOL1M | `news73` | 22 | 1.0 / 0.9507 |
| MINVOL1M | `news59` | 2 | 0.9736 / 0.9507 |
| TOP3000 | `news48` | 22 | 0.8543 / 0.9507 |
| TOP3000 | `news76` | 6 | 1.0 / 0.7965 |
| TOPDIV3000 | `news73` | 22 | 1.0 / 0.9507 |
| TOPDIV3000 | `news59` | 2 | 0.9736 / 0.9507 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
