# EUR / analyst

**研究机制**　预期修正、预测期限滚动、向量分歧及意见覆盖变化。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1200 | 16 | 5 | 11 | 8,251 | 9 | 235 / 0 | 3 / 0 | 0 |
| TOP2500 | 16 | 8 | 8 | 8,251 | 62 | 608 / 24 | 10 / 0 | 0 |
| TOP400 | 16 | 0 | 16 | 8,251 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP800 | 16 | 0 | 16 | 8,251 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOPCS1600 | 16 | 0 | 16 | 8,251 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP2500 | `analyst15` | 200 | 200 |
| TOP2500 | `analyst39` | 128 | 128 |
| TOP2500 | `analyst10` | 104 | 104 |
| TOP1200 | `analyst10` | 73 | 73 |
| TOP2500 | `analyst_consensus` | 72 | 72 |
| TOP1200 | `analyst_factor_signals` | 67 | 67 |
| TOP1200 | `analyst_consensus` | 65 | 65 |
| TOP2500 | `analyst11` | 56 | 56 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP1200 | `anl10_smartest_tbv_ff` | MATRIX | 49 | 0 |
| TOP1200 | `eps_revision_magnitude` | MATRIX | 46 | 0 |
| TOP1200 | `dilution_adjustment_ratio` | MATRIX | 45 | 0 |
| TOP1200 | `estimate_count_current_period_targetprice_annual12_tribes` | MATRIX | 45 | 0 |
| TOP2500 | `anl39_xlcxspemtp` | 待核 | 30 | 0 |

- 常用算子（主类别关联频次）　`ts_backfill` 859、`group_zscore` 405、`group_rank` 387、`reverse` 316、`ts_decay_linear` 303、`ts_mean` 302。
- FULL 失败项　`LOW_FITNESS` 24、`LOW_SHARPE` 24、`LOW_2Y_SHARPE` 23、`LOW_SUB_UNIVERSE_SHARPE` 11。
- 骨架数　67。最高频结构 `group_zscore(ts_mean(ts_backfill(F1,NUM),NUM),group_or_constant)`。


## 待验证方向

- 围绕预期修正、预测期限滚动、向量分歧及意见覆盖变化选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP1200 | `analyst45` | 61 | 1.0 / 0.9507 |
| TOP1200 | `analyst39` | 24 | 0.8755 / 0.9507 |
| TOP2500 | `analyst45` | 61 | 1.0 / 0.9507 |
| TOP2500 | `analyst69` | 813 | 0.648 / 1.0 |
| TOP400 | `analyst45` | 61 | 1.0 / 0.9507 |
| TOP400 | `analyst11` | 445 | 0.8489 / 1.0 |
| TOP800 | `analyst45` | 61 | 1.0 / 0.9507 |
| TOP800 | `analyst11` | 445 | 0.8489 / 1.0 |
| TOPCS1600 | `analyst45` | 61 | 1.0 / 0.9507 |
| TOPCS1600 | `analyst11` | 445 | 0.8489 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
