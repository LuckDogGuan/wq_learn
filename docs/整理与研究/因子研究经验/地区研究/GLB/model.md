# GLB / model

**研究机制**　分值背后的经济定义、模型更新与尺度、残差及模型间同质性。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MINVOL10M | 39 | 0 | 39 | 9,992 | 0 | 0 / 0 | 0 / 0 | 0 |
| MINVOL1M | 39 | 0 | 39 | 9,992 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP3000 | 39 | 4 | 35 | 9,992 | 24 | 280 / 16 | 15 / 0 | 0 |
| TOPDIV3000 | 39 | 8 | 31 | 9,992 | 297 | 7583 / 321 | 1772 / 844 | 13 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOPDIV3000 | `global_seasonal_model` | 7,541 | 7,559 |
| TOPDIV3000 | `model109` | 575 | 575 |
| TOPDIV3000 | `predictive_starmine` | 229 | 229 |
| TOPDIV3000 | `model50` | 196 | 196 |
| TOPDIV3000 | `model170` | 122 | 123 |
| TOP3000 | `analyst_revision_horizons` | 116 | 116 |
| TOPDIV3000 | `model307` | 106 | 106 |
| TOPDIV3000 | `model140` | 95 | 95 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOPDIV3000 | `analyst_monthquarter_120d_5bucket_prob_label_3` | MATRIX | 121 | 66 |
| TOPDIV3000 | `pv_dailycal_5d_return_quantile3_prob` | MATRIX | 86 | 66 |
| TOPDIV3000 | `analyst_monthquarter_120d_return_quantile5_score3` | MATRIX | 101 | 55 |
| TOPDIV3000 | `pv_mq_5d_return_quantile4_confscore` | MATRIX | 59 | 54 |
| TOPDIV3000 | `analyst_event_60d_return_quantile5_prob2` | MATRIX | 105 | 49 |

- 常用算子（主类别关联频次）　`ts_backfill` 8,200、`group_zscore` 4,262、`rank` 3,091、`min` 2,726、`ts_zscore` 2,230、`group_rank` 1,914。
- FULL 失败项　`LOW_GLB_EMEA_SHARPE` 67、`LOW_SHARPE` 61、`LOW_FITNESS` 48、`LOW_GLB_AMER_SHARPE` 42、`LOW_SUB_UNIVERSE_SHARPE` 37。
- 骨架数　129。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `7830aM12` | TOPDIV3000 | 1.42 / 1.25 | 25.15 bp | 零记录 FAIL |
| `LLE9QL3m` | TOPDIV3000 | 1.42 / 1.23 | 24.63 bp | 零记录 FAIL |
| `xAVYL7Gq` | TOPDIV3000 | 1.43 / 1.24 | 20.84 bp | 零记录 FAIL |

## 待验证方向

- 围绕分值背后的经济定义、模型更新与尺度、残差及模型间同质性选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| MINVOL10M | `shortinterest7` | 16 | 1.0 / 1.0 |
| MINVOL10M | `model135` | 137 | 1.0 / 1.0 |
| MINVOL1M | `shortinterest7` | 16 | 1.0 / 1.0 |
| MINVOL1M | `model135` | 137 | 1.0 / 1.0 |
| TOP3000 | `model135` | 137 | 1.0 / 1.0 |
| TOP3000 | `shortinterest7` | 16 | 1.0 / 1.0 |
| TOPDIV3000 | `shortinterest7` | 16 | 1.0 / 1.0 |
| TOPDIV3000 | `model135` | 137 | 1.0 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
