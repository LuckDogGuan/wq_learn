# EUR / model

**研究机制**　分值背后的经济定义、模型更新与尺度、残差及模型间同质性。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1200 | 46 | 6 | 40 | 9,242 | 16 | 230 / 66 | 44 / 3 | 0 |
| TOP2500 | 46 | 22 | 24 | 9,242 | 368 | 6900 / 1587 | 1704 / 1005 | 49 |
| TOP400 | 46 | 0 | 46 | 9,242 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP800 | 46 | 1 | 45 | 9,242 | 1 | 0 / 8 | 0 / 0 | 0 |
| TOPCS1600 | 46 | 0 | 46 | 9,242 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP2500 | `model77` | 1,719 | 1,719 |
| TOP2500 | `model25` | 1,400 | 1,400 |
| TOP1200 | `model39` | 1,394 | 1,394 |
| TOP2500 | `model238` | 960 | 960 |
| TOP1200 | `model25` | 886 | 886 |
| TOP2500 | `global_seasonal_model` | 712 | 712 |
| TOP2500 | `model110` | 608 | 608 |
| TOP2500 | `ai_equity_alpha` | 576 | 576 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP1200 | `mdl39_d1_val_mo_region_rank` | MATRIX | 1130 | 451 |
| TOP2500 | `value_momentum_region_percentile` | 待核 | 246 | 222 |
| TOP2500 | `mdl177_dvm_ttmgfp_alt` | 待核 | 124 | 102 |
| TOP1200 | `earnings_quality_raw_score` | MATRIX | 656 | 76 |
| TOP2500 | `mdl177_qvm_dvm_qvaeur_alt` | 待核 | 92 | 56 |

- 常用算子（主类别关联频次）　`ts_backfill` 8,791、`group_rank` 4,615、`reverse` 4,149、`group_zscore` 3,860、`ts_decay_linear` 3,163、`ts_mean` 2,944。
- FULL 失败项　`LOW_FITNESS` 1,346、`LOW_SHARPE` 1,293、`LOW_SUB_UNIVERSE_SHARPE` 902、`LOW_2Y_SHARPE` 843、`IS_LADDER_SHARPE` 345。
- 骨架数　225。最高频结构 `reverse(group_zscore(ts_mean(ts_backfill(F1,NUM),NUM),group_or_constant))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `6XG8EML5` | TOP2500 | 2.66 / 2.31 | 60.53 bp | LOW_SUB_UNIVERSE_SHARPE |
| `P0PWAd9W` | TOP2500 | 2.73 / 2.31 | 54.98 bp | LOW_SUB_UNIVERSE_SHARPE |
| `KPV0VvZp` | TOP2500 | 1.7 / 1.03 | 52.92 bp | LOW_SUB_UNIVERSE_SHARPE |

## 待验证方向

- 围绕分值背后的经济定义、模型更新与尺度、残差及模型间同质性选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP1200 | `model354` | 236 | 1.0 / 1.0 |
| TOP1200 | `model264` | 1393 | 1.0 / 1.0 |
| TOP2500 | `analyst_earnings_ibes` | 42 | 0.9976 / 0.9507 |
| TOP2500 | `model243` | 4 | 0.7494 / 1.0 |
| TOP400 | `model354` | 236 | 1.0 / 1.0 |
| TOP400 | `model264` | 1393 | 1.0 / 1.0 |
| TOP800 | `model354` | 236 | 1.0 / 1.0 |
| TOP800 | `other460` | 1393 | 1.0 / 1.0 |
| TOPCS1600 | `shortinterest6` | 11 | 1.0 / 1.0 |
| TOPCS1600 | `model264` | 1393 | 1.0 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
