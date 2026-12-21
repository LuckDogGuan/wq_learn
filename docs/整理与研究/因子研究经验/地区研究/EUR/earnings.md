# EUR / earnings

**研究机制**　预期与实际偏差、公布时效、事件后反应及跨财季对齐。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1200 | 2 | 2 | 0 | 73 | 30 | 1262 / 97 | 81 / 6 | 0 |
| TOP2500 | 2 | 0 | 2 | 73 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP400 | 2 | 0 | 2 | 73 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP800 | 2 | 0 | 2 | 73 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOPCS1600 | 2 | 0 | 2 | 73 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP1200 | `earnings_sent_matrix` | 3,549 | 3,551 |
| TOP1200 | `earnings6` | 116 | 116 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP1200 | `sentiment_weighting_method2` | MATRIX | 2393 | 1164 |
| TOP1200 | `sentiment_weighting_method1` | MATRIX | 438 | 49 |
| TOP1200 | `negative_sentiment_probability_3` | MATRIX | 232 | 5 |
| TOP1200 | `overall_sentiment_score` | MATRIX | 136 | 5 |
| TOP1200 | `positive_sentiment_probability_3` | MATRIX | 171 | 1 |

- 常用算子（主类别关联频次）　`ts_backfill` 1,271、`reverse` 654、`group_rank` 640、`group_zscore` 583、`group_cartesian_product` 436、`ts_zscore` 382。
- FULL 失败项　`LOW_FITNESS` 81、`LOW_SHARPE` 81、`IS_LADDER_SHARPE` 58、`LOW_2Y_SHARPE` 23、`LOW_SUB_UNIVERSE_SHARPE` 16。
- 骨架数　167。最高频结构 `group_rank(ts_av_diff(ts_backfill(F1,NUM),NUM),group_or_constant)`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `WjYZVbYx` | TOP1200 | 1.27 / 0.82 | 29.27 bp | 零记录 FAIL |
| `N1KGpQQX` | TOP1200 | 1.39 / 0.93 | 28.04 bp | 零记录 FAIL |
| `E5mjlb7J` | TOP1200 | 1.29 / 0.83 | 27.95 bp | 零记录 FAIL |

## 待验证方向

- 围绕预期与实际偏差、公布时效、事件后反应及跨财季对齐选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP2500 | `earnings6` | 66 | 0.8203 / 0.6624 |
| TOP2500 | `earnings_sent_matrix` | 7 | 0.5062 / 1.0 |
| TOP400 | `earnings6` | 66 | 0.8203 / 0.6624 |
| TOP400 | `earnings_sent_matrix` | 7 | 0.5062 / 1.0 |
| TOP800 | `earnings6` | 66 | 0.8203 / 0.6624 |
| TOP800 | `earnings_sent_matrix` | 7 | 0.5062 / 1.0 |
| TOPCS1600 | `earnings6` | 66 | 0.8203 / 0.6624 |
| TOPCS1600 | `earnings_sent_matrix` | 7 | 0.5062 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
