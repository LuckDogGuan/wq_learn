# ASI / model

**研究机制**　分值背后的经济定义、模型更新与尺度、残差及模型间同质性。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MINVOL10M | 41 | 0 | 41 | 7,220 | 0 | 0 / 0 | 0 / 0 | 0 |
| MINVOL1M | 41 | 10 | 31 | 7,220 | 97 | 3241 / 546 | 1056 / 610 | 7 |
| TOP500 | 41 | 1 | 40 | 7,220 | 1 | 8 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| MINVOL1M | `multifactor_return_pred` | 1,400 | 1,569 |
| MINVOL1M | `global_seasonal_model` | 576 | 576 |
| MINVOL1M | `model25` | 474 | 474 |
| MINVOL1M | `ai_equity_alpha` | 440 | 440 |
| MINVOL1M | `price_signal_dl` | 288 | 288 |
| MINVOL1M | `model39` | 242 | 245 |
| MINVOL1M | `behavioral_signals` | 208 | 208 |
| MINVOL1M | `model307` | 170 | 170 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| MINVOL1M | `short_term_regime2_60d_single_quantile_pred` | 待核 | 272 | 225 |
| MINVOL1M | `short_term_60d_qtile5_class_pred` | 待核 | 72 | 48 |
| MINVOL1M | `ev_to_ebitda_relative_score` | MATRIX | 90 | 46 |
| MINVOL1M | `analyst_120d_single_quantile_pred` | 待核 | 117 | 37 |
| MINVOL1M | `industry_value_momentum_rank_float` | 待核 | 49 | 34 |

- 常用算子（主类别关联频次）　`ts_backfill` 3,795、`group_rank` 2,267、`ts_decay_linear` 1,699、`reverse` 1,622、`ts_mean` 1,335、`group_zscore` 1,313。
- FULL 失败项　`LOW_ASI_JPN_SHARPE` 492、`LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO` 437、`LOW_ROBUST_UNIVERSE_RETURNS` 429、`LOW_SHARPE` 185、`LOW_FITNESS` 184。
- 骨架数　144。最高频结构 `group_rank(ts_decay_linear(ts_backfill(F1,NUM),NUM),group_or_constant)`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `78Gqnr5O` | MINVOL1M | 1.77 / 1.59 | 45.60 bp | LOW_ASI_JPN_SHARPE、LOW_ROBUST_UNIVERSE_RETURNS |
| `rK0QQLzd` | MINVOL1M | 2.24 / 1.61 | 20.30 bp | LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO、LOW_ROBUST_UNIVERSE_RETURNS |
| `E5m3926J` | MINVOL1M | 2.25 / 1.56 | 19.85 bp | LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO、LOW_ROBUST_UNIVERSE_RETURNS |

## 待验证方向

- 围绕分值背后的经济定义、模型更新与尺度、残差及模型间同质性选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| MINVOL10M | `global_seasonal_model` | 681 | 0.9991 / 1.0 |
| MINVOL10M | `model36` | 43 | 0.9746 / 1.0 |
| MINVOL1M | `model36` | 43 | 0.9746 / 1.0 |
| MINVOL1M | `model28` | 125 | 0.9705 / 1.0 |
| TOP500 | `global_seasonal_model` | 681 | 0.9991 / 1.0 |
| TOP500 | `model36` | 43 | 0.9746 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
