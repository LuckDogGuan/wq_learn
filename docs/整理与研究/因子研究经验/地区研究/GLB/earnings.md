# GLB / earnings

**研究机制**　预期与实际偏差、公布时效、事件后反应及跨财季对齐。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MINVOL10M | 5 | 0 | 5 | 44 | 0 | 0 / 0 | 0 / 0 | 0 |
| MINVOL1M | 5 | 0 | 5 | 44 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP3000 | 5 | 1 | 4 | 44 | 5 | 56 / 0 | 0 / 0 | 0 |
| TOPDIV3000 | 5 | 0 | 5 | 44 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP3000 | `earnings3` | 74 | 74 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP3000 | `ern3_all_delay_1_next_interval` | MATRIX | 53 | 0 |
| TOP3000 | `ern3_all_delay_1_next_reptime` | MATRIX | 18 | 0 |
| TOP3000 | `ern3_next_interval` | MATRIX | 1 | 0 |
| TOP3000 | `ern3_next_reptime` | MATRIX | 1 | 0 |
| TOP3000 | `ern3_pre_reptime` | MATRIX | 1 | 0 |

- 常用算子（主类别关联频次）　`ts_backfill` 56、`group_zscore` 27、`group_rank` 21、`group_cartesian_product` 15、`ts_decay_linear` 12、`ts_zscore` 12。
- FULL 失败项　未记录。
- 骨架数　32。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。


## 待验证方向

- 围绕预期与实际偏差、公布时效、事件后反应及跨财季对齐选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| MINVOL10M | `earnings3` | 8 | 0.8597 / 0.9507 |
| MINVOL10M | `earnings_sent_matrix` | 7 | 0.3876 / 1.0 |
| MINVOL1M | `earnings3` | 8 | 0.8597 / 0.9507 |
| MINVOL1M | `earnings_sent_matrix` | 7 | 0.3876 / 1.0 |
| TOP3000 | `earnings_sent_matrix` | 7 | 0.3876 / 1.0 |
| TOP3000 | `earnings7` | 8 | 0.3893 / 0.9507 |
| TOPDIV3000 | `earnings3` | 8 | 0.8597 / 0.9507 |
| TOPDIV3000 | `earnings_sent_matrix` | 7 | 0.3876 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
