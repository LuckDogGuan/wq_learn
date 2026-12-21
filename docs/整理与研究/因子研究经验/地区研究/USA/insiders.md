# USA / insiders

**研究机制**　内部人交易方向、首次发生与时间距离、交易量和金额尺度。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1000 | 5 | 0 | 5 | 185 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP200 | 5 | 0 | 5 | 185 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP2000 | 5 | 0 | 5 | 185 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP3000 | 5 | 1 | 4 | 185 | 17 | 976 / 25 | 61 / 34 | 0 |
| TOP500 | 5 | 0 | 5 | 185 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOPSP500 | 5 | 0 | 5 | 185 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP3000 | `insider_agg_matrix` | 1,461 | 1,461 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP3000 | `top_significant_value_1` | MATRIX | 175 | 6 |
| TOP3000 | `top_directional_significant_value_1` | MATRIX | 77 | 5 |
| TOP3000 | `top_directional_significant_value_4` | MATRIX | 73 | 3 |
| TOP3000 | `top_directional_significant_value_3` | MATRIX | 72 | 3 |
| TOP3000 | `top_directional_significant_value_2` | MATRIX | 71 | 3 |

- 常用算子（主类别关联频次）　`ts_backfill` 1,001、`group_zscore` 619、`rank` 400、`min` 379、`group_rank` 242、`ts_zscore` 168。
- FULL 失败项　`LOW_FITNESS` 4、`HIGH_TURNOVER` 3、`IS_LADDER_SHARPE` 1、`LOW_SHARPE` 1。
- 骨架数　49。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `e7N1zxbd` | TOP3000 | 1.5 / 0.63 | 3.49 bp | 零记录 FAIL |
| `QPOnAqzg` | TOP3000 | 1.48 / 0.62 | 3.46 bp | 零记录 FAIL |
| `omRPxZX2` | TOP3000 | 1.49 / 0.62 | 3.46 bp | 零记录 FAIL |

## 待验证方向

- 围绕内部人交易方向、首次发生与时间距离、交易量和金额尺度选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP1000 | `board_gov_stats` | 46 | 0.9197 / 1.0 |
| TOP1000 | `insiders3` | 61 | 0.7392 / 1.0 |
| TOP200 | `board_gov_stats` | 46 | 0.9197 / 1.0 |
| TOP200 | `insiders3` | 61 | 0.7392 / 1.0 |
| TOP2000 | `board_gov_stats` | 46 | 0.9197 / 1.0 |
| TOP2000 | `insiders3` | 61 | 0.7392 / 1.0 |
| TOP3000 | `board_gov_stats` | 46 | 0.9197 / 1.0 |
| TOP3000 | `insiders3` | 61 | 0.7392 / 1.0 |
| TOP500 | `board_gov_stats` | 46 | 0.9197 / 1.0 |
| TOP500 | `insiders3` | 61 | 0.7392 / 1.0 |
| TOPSP500 | `board_gov_stats` | 46 | 0.9197 / 1.0 |
| TOPSP500 | `insiders3` | 61 | 0.7392 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
