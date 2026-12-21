# USA / model

**研究机制**　分值背后的经济定义、模型更新与尺度、残差及模型间同质性。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1000 | 69 | 0 | 69 | 18,971 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP200 | 69 | 0 | 69 | 18,971 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP2000 | 69 | 0 | 69 | 18,971 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP3000 | 69 | 24 | 45 | 18,971 | 231 | 5492 / 3580 | 1412 / 363 | 0 |
| TOP500 | 69 | 0 | 69 | 18,971 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOPSP500 | 69 | 0 | 69 | 18,067 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP3000 | `model31` | 1,246 | 1,246 |
| TOP3000 | `ai_equity_alpha` | 1,160 | 1,160 |
| TOP3000 | `multifactor_return_pred` | 912 | 912 |
| TOP3000 | `analyst_revision_horizons` | 736 | 736 |
| TOP3000 | `model110` | 416 | 416 |
| TOP3000 | `price_signal_dl` | 398 | 398 |
| TOP3000 | `chart_cnn_alpha` | 384 | 384 |
| TOP3000 | `multi_source_model` | 384 | 384 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP3000 | `mdl31_ab1_ass_tvr_last_qtr` | 待核 | 262 | 108 |
| TOP3000 | `mdl31_ab1_ass_tvr_prior_qtr` | 待核 | 164 | 65 |
| TOP3000 | `long_term_quantile1_r60_pred` | 待核 | 82 | 16 |
| TOP3000 | `analyst_sentiment_score_3` | 待核 | 60 | 16 |
| TOP3000 | `long_term_seasonal_quantile1_r120_pred` | 待核 | 51 | 10 |

- 常用算子（主类别关联频次）　`ts_backfill` 9,072、`group_rank` 5,418、`reverse` 4,234、`ts_decay_linear` 3,915、`ts_mean` 3,410、`group_zscore` 3,273。
- FULL 失败项　`LOW_FITNESS` 3,244、`LOW_SHARPE` 3,229、`LOW_2Y_SHARPE` 2,876、`LOW_SUB_UNIVERSE_SHARPE` 1,555、`IS_LADDER_SHARPE` 202。
- 骨架数　201。最高频结构 `group_rank(ts_decay_linear(ts_backfill(F1,NUM),NUM),group_or_constant)`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `P0PagRWp` | TOP3000 | 1.28 / 0.78 | 72.63 bp | 零记录 FAIL |
| `rK0gOa1m` | TOP3000 | 1.29 / 0.81 | 67.93 bp | 零记录 FAIL |
| `j2VRjoGO` | TOP3000 | 1.27 / 0.79 | 51.29 bp | 零记录 FAIL |

## 待验证方向

- 围绕分值背后的经济定义、模型更新与尺度、残差及模型间同质性选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP1000 | `tech_chart_model` | 384 | 1.0 / 1.0 |
| TOP1000 | `other460` | 2038 | 1.0 / 1.0 |
| TOP200 | `tech_chart_model` | 384 | 1.0 / 1.0 |
| TOP200 | `other460` | 2038 | 1.0 / 1.0 |
| TOP2000 | `other460` | 2038 | 1.0 / 1.0 |
| TOP2000 | `tech_chart_model` | 384 | 1.0 / 1.0 |
| TOP3000 | `tech_chart_model` | 384 | 1.0 / 1.0 |
| TOP3000 | `other460` | 2038 | 1.0 / 1.0 |
| TOP500 | `tech_chart_model` | 384 | 1.0 / 1.0 |
| TOP500 | `other460` | 2038 | 1.0 / 1.0 |
| TOPSP500 | `tech_chart_model` | 384 | 1.0 / 1.0 |
| TOPSP500 | `other460` | 2038 | 1.0 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
