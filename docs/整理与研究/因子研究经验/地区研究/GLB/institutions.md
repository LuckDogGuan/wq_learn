# GLB / institutions

**研究机制**　机构持仓变化、流量与持仓总量之比、机构意见异质性。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MINVOL10M | 2 | 0 | 2 | 17 | 0 | 0 / 0 | 0 / 0 | 0 |
| MINVOL1M | 2 | 0 | 2 | 17 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP3000 | 2 | 2 | 0 | 17 | 12 | 120 / 0 | 0 / 0 | 0 |
| TOPDIV3000 | 2 | 0 | 2 | 17 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP3000 | `institutions18` | 90 | 90 |
| TOP3000 | `institutions6` | 55 | 55 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP3000 | `inst18_fundownershipv2_cur_mv` | MATRIX | 40 | 0 |
| TOP3000 | `aggregate_equity_value_institutions` | MATRIX | 33 | 0 |
| TOP3000 | `inst18_fundownershipv2_cur_holding` | MATRIX | 32 | 0 |
| TOP3000 | `inst18_fundownershipv2_num_held` | MATRIX | 16 | 0 |
| TOP3000 | `aggregate_equity_value_all_owners` | MATRIX | 14 | 0 |

- 常用算子（主类别关联频次）　`ts_backfill` 120、`group_zscore` 62、`group_rank` 43、`group_cartesian_product` 33、`ts_mean` 29、`ts_decay_linear` 27。
- FULL 失败项　未记录。
- 骨架数　41。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。


## 待验证方向

- 围绕机构持仓变化、流量与持仓总量之比、机构意见异质性选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| MINVOL10M | `institutions6` | 11 | 1.0 / 0.9507 |
| MINVOL10M | `institutions18` | 6 | 0.9547 / 0.9507 |
| MINVOL1M | `institutions6` | 11 | 1.0 / 0.9507 |
| MINVOL1M | `institutions18` | 6 | 0.9547 / 0.9507 |
| TOPDIV3000 | `institutions6` | 11 | 1.0 / 0.9507 |
| TOPDIV3000 | `institutions18` | 6 | 0.9547 / 0.9507 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
