# IND / analyst

**研究机制**　预期修正、预测期限滚动、向量分歧及意见覆盖变化。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP500 | 13 | 2 | 11 | 4,215 | 4 | 128 / 0 | 1 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP500 | `analyst45` | 78 | 78 |
| TOP500 | `analyst_consensus` | 68 | 68 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP500 | `absolute_price_change_today_2` | VECTOR | 52 | 1 |
| TOP500 | `actual_bvps_value_annual12` | VECTOR | 41 | 0 |
| TOP500 | `actual_bvps_value_annual12_tribes` | VECTOR | 27 | 0 |
| TOP500 | `aggregate_realized_unrealized_return` | VECTOR | 26 | 0 |

- 常用算子（主类别关联频次）　`ts_backfill` 128、`vec_avg` 128、`group_zscore` 54、`ts_zscore` 47、`group_rank` 35、`ts_mean` 28。
- FULL 失败项　未记录。
- 骨架数　26。最高频结构 `min(rank(group_zscore(ts_backfill(vec_avg(F1),NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。


## 待验证方向

- 围绕预期修正、预测期限滚动、向量分歧及意见覆盖变化选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP500 | `analyst44` | 546 | 0.8343 / 1.0 |
| TOP500 | `analyst39` | 35 | 0.8445 / 0.9507 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
- [该地区及低覆盖类别的 Guangzhou Alpha 实证与探索缺口](../../对话审计/小区与低覆盖类别复盘.md)
