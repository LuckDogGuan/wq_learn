# GBR / other

**研究机制**　先从数据集说明识别机制，分别验证数值、覆盖及与现有因子独立性。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP700 | 41 | 4 | 37 | 3,614 | 10 | 15 / 73 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP700 | `insider_trx_matrix` | 83 | 83 |
| TOP700 | `dl_riskfree_returns` | 41 | 41 |
| TOP700 | `other250` | 32 | 32 |
| TOP700 | `insider_matrix` | 19 | 19 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP700 | `director_intensity_score` | MATRIX | 19 | 3 |
| TOP700 | `directional_indicator_score` | MATRIX | 83 | 0 |
| TOP700 | `probability_label0_3quantile_20day_eur_ohlc_ma` | 待核 | 11 | 0 |
| TOP700 | `probability_label0_4quantile_20day_eur_ohlcma` | 待核 | 11 | 0 |
| TOP700 | `probability_label1_3quantile_60day_ohlcv` | 待核 | 11 | 0 |

- 常用算子（主类别关联频次）　`ts_backfill` 88、`ts_mean` 49、`group_zscore` 35、`vec_avg` 34、`reverse` 32、`ts_decay_linear` 30。
- FULL 失败项　`LOW_2Y_SHARPE` 73、`LOW_FITNESS` 73、`LOW_SHARPE` 73、`LOW_SUB_UNIVERSE_SHARPE` 32。
- 骨架数　24。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `E5NaERaR` | TOP700 | 1.43 / 0.77 | 5.83 bp | 零记录 FAIL |
| `Wj3XGeWj` | TOP700 | 1.41 / 0.73 | 5.38 bp | 零记录 FAIL |

## 待验证方向

- 围绕先从数据集说明识别机制，分别验证数值、覆盖及与现有因子独立性选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP700 | `other455` | 1500 | 0.9381 / 1.0 |
| TOP700 | `other47` | 18 | 0.5171 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
