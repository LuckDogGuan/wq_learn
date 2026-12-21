# GLB / sentiment

**研究机制**　方向一致性、事件密度、情绪异常和短期反转/延续。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MINVOL10M | 4 | 0 | 4 | 447 | 0 | 0 / 0 | 0 / 0 | 0 |
| MINVOL1M | 4 | 0 | 4 | 447 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP3000 | 4 | 2 | 2 | 447 | 9 | 136 / 16 | 8 / 0 | 0 |
| TOPDIV3000 | 4 | 2 | 2 | 447 | 3 | 86 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOPDIV3000 | `sentiment21` | 140 | 140 |
| TOP3000 | `sentiment22` | 106 | 106 |
| TOP3000 | `sentiment26` | 64 | 64 |
| TOPDIV3000 | `sentiment22` | 53 | 53 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOPDIV3000 | `snt21_4neut_conf_up_420` | MATRIX | 140 | 3 |
| TOP3000 | `snt22_2dts_gen_399` | MATRIX | 49 | 0 |
| TOP3000 | `snt22_2dts_sop_387` | MATRIX | 39 | 0 |
| TOPDIV3000 | `snt22_3neut_max_350` | MATRIX | 33 | 0 |
| TOP3000 | `snt26_top25pctranking_41` | VECTOR | 24 | 0 |

- 常用算子（主类别关联频次）　`ts_backfill` 238、`group_zscore` 100、`group_rank` 95、`ts_zscore` 68、`vec_avg` 68、`ts_mean` 59。
- FULL 失败项　`LOW_2Y_SHARPE` 16、`LOW_FITNESS` 16、`LOW_GLB_EMEA_SHARPE` 16、`LOW_SHARPE` 16、`LOW_GLB_APAC_SHARPE` 15。
- 骨架数　57。最高频结构 `group_rank(ts_av_diff(ts_backfill(F1,NUM),NUM),group_or_constant)`。


## 待验证方向

- 围绕方向一致性、事件密度、情绪异常和短期反转/延续选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| MINVOL10M | `sentiment21` | 210 | 0.9128 / 1.0 |
| MINVOL10M | `sentiment22` | 210 | 0.6927 / 0.9003 |
| MINVOL1M | `sentiment21` | 210 | 0.9128 / 1.0 |
| MINVOL1M | `sentiment22` | 210 | 0.6927 / 0.9003 |
| TOP3000 | `sentiment21` | 210 | 0.9128 / 1.0 |
| TOP3000 | `other553` | 10 | 0.5973 /  |
| TOPDIV3000 | `other553` | 10 | 0.5973 /  |
| TOPDIV3000 | `sentiment26` | 17 | 1.0 /  |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
