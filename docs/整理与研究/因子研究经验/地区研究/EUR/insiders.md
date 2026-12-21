# EUR / insiders

**研究机制**　内部人交易方向、首次发生与时间距离、交易量和金额尺度。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1200 | 3 | 1 | 2 | 51 | 24 | 163 / 23 | 37 / 19 | 0 |
| TOP2500 | 3 | 0 | 3 | 51 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP400 | 3 | 0 | 3 | 51 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP800 | 3 | 0 | 3 | 51 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOPCS1600 | 3 | 0 | 3 | 51 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP1200 | `insider_agg_matrix` | 744 | 746 |
| TOP1200 | `insiders5` | 20 | 20 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP1200 | `significant_value_4` | MATRIX | 314 | 184 |
| TOP1200 | `significant_value_2` | MATRIX | 112 | 29 |
| TOP1200 | `significant_value_1` | MATRIX | 124 | 25 |
| TOP1200 | `directional_indicator_2` | MATRIX | 76 | 10 |
| TOP1200 | `avg_secondary_top_buy_shares` | MATRIX | 7 | 1 |

- 常用算子（主类别关联频次）　`ts_backfill` 186、`reverse` 95、`group_zscore` 94、`group_rank` 92、`ts_decay_linear` 79、`group_cartesian_product` 72。
- FULL 失败项　`LOW_FITNESS` 8、`IS_LADDER_SHARPE` 5、`LOW_SHARPE` 5、`LOW_2Y_SHARPE` 3、`LOW_SUB_UNIVERSE_SHARPE` 1。
- 骨架数　24。最高频结构 `group_zscore(ts_decay_linear(subtract(ts_backfill(F1,NUM),ts_backfill(F2,NUM)),NUM),group_or_constant)`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `GrQ7v7dG` | TOP1200 | 1.25 / 0.82 | 14.84 bp | 零记录 FAIL |
| `88Emzpqq` | TOP1200 | 1.64 / 0.89 | 12.32 bp | LOW_FITNESS、IS_LADDER_SHARPE |
| `9q8ONae2` | TOP1200 | 1.51 / 0.84 | 12.31 bp | 零记录 FAIL |

## 待验证方向

- 围绕内部人交易方向、首次发生与时间距离、交易量和金额尺度选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP1200 | `insiders1` | 9 | 0.5512 / 0.9507 |
| TOP1200 | `insiders12` | 8 | 0.2008 / 1.0 |
| TOP2500 | `insider_agg_matrix` | 34 | 0.6116 / 0.9507 |
| TOP2500 | `insiders1` | 9 | 0.5512 / 0.9507 |
| TOP400 | `insider_agg_matrix` | 34 | 0.6116 / 0.9507 |
| TOP400 | `insiders1` | 9 | 0.5512 / 0.9507 |
| TOP800 | `insider_agg_matrix` | 34 | 0.6116 / 0.9507 |
| TOP800 | `insiders1` | 9 | 0.5512 / 0.9507 |
| TOPCS1600 | `insider_agg_matrix` | 34 | 0.6116 / 0.9507 |
| TOPCS1600 | `insiders1` | 9 | 0.5512 / 0.9507 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
