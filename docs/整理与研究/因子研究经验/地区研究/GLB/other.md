# GLB / other

**研究机制**　先从数据集说明识别机制，分别验证数值、覆盖及与现有因子独立性。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MINVOL10M | 25 | 0 | 25 | 4,268 | 0 | 0 / 0 | 0 / 0 | 0 |
| MINVOL1M | 25 | 0 | 25 | 4,268 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP3000 | 25 | 1 | 24 | 4,268 | 2 | 69 / 0 | 0 / 0 | 0 |
| TOPDIV3000 | 25 | 5 | 20 | 4,268 | 20 | 572 / 240 | 418 / 390 | 16 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOPDIV3000 | `dl_riskfree_returns` | 1,059 | 1,059 |
| TOPDIV3000 | `other635` | 114 | 117 |
| TOPDIV3000 | `other546` | 101 | 101 |
| TOPDIV3000 | `other327` | 96 | 96 |
| TOP3000 | `other546` | 85 | 85 |
| TOPDIV3000 | `stock_cluster_dl` | 85 | 85 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOPDIV3000 | `quantile_label_2bucket_20day_ohlcv_img` | MATRIX | 348 | 300 |
| TOPDIV3000 | `probability_label1_2quantile_20day_ohlcv_img` | MATRIX | 304 | 293 |
| TOPDIV3000 | `probability_label2_3quantile_20day_ohlcv_img` | MATRIX | 72 | 62 |
| TOPDIV3000 | `quantile_label_3bucket_5day_ohlcv_img_2` | MATRIX | 50 | 49 |
| TOPDIV3000 | `probability_label0_2quantile_60day_ohlcv_img` | MATRIX | 74 | 39 |

- 常用算子（主类别关联频次）　`ts_backfill` 881、`group_zscore` 529、`rank` 433、`min` 408、`vec_avg` 265、`ts_zscore` 175。
- FULL 失败项　`LOW_GLB_EMEA_SHARPE` 17、`IS_LADDER_SHARPE` 14、`LOW_SUB_UNIVERSE_SHARPE` 7、`LOW_SHARPE` 2。
- 骨架数　124。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `3q113gbz` | TOPDIV3000 | 1.93 / 1.51 | 22.54 bp | 零记录 FAIL |
| `e7NLqYV6` | TOPDIV3000 | 2.03 / 1.85 | 22.26 bp | 零记录 FAIL |
| `npm57d9d` | TOPDIV3000 | 2.42 / 2.14 | 21.77 bp | 零记录 FAIL |

## 待验证方向

- 围绕先从数据集说明识别机制，分别验证数值、覆盖及与现有因子独立性选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| MINVOL10M | `techindi_model` | 1818 | 0.9744 / 0.9507 |
| MINVOL10M | `other327` | 3 | 0.9732 / 0.9507 |
| MINVOL1M | `techindi_model` | 1818 | 0.9744 / 0.9507 |
| MINVOL1M | `other327` | 3 | 0.9732 / 0.9507 |
| TOP3000 | `techindi_model` | 1818 | 0.9744 / 0.9507 |
| TOP3000 | `other327` | 3 | 0.9732 / 0.9507 |
| TOPDIV3000 | `techindi_model` | 1818 | 0.9744 / 0.9507 |
| TOPDIV3000 | `other455` | 1500 | 0.8975 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
