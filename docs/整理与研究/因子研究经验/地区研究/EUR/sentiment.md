# EUR / sentiment

**研究机制**　方向一致性、事件密度、情绪异常和短期反转/延续。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1200 | 5 | 4 | 1 | 356 | 106 | 2636 / 52 | 167 / 33 | 0 |
| TOP2500 | 5 | 1 | 4 | 356 | 8 | 72 / 0 | 0 / 0 | 0 |
| TOP400 | 5 | 0 | 5 | 356 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP800 | 5 | 0 | 5 | 356 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOPCS1600 | 5 | 0 | 5 | 356 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP1200 | `sentiment27` | 3,494 | 3,494 |
| TOP1200 | `sentiment21` | 215 | 215 |
| TOP2500 | `sentiment21` | 72 | 72 |
| TOP1200 | `sentiment26` | 69 | 69 |
| TOP1200 | `other553` | 48 | 48 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP1200 | `snt27_relpopularity1` | VECTOR | 764 | 218 |
| TOP1200 | `snt27_top75pctrankingavg` | VECTOR | 245 | 31 |
| TOP1200 | `snt27_wq_pit` | VECTOR | 257 | 28 |
| TOP1200 | `snt27_top50pctrankingavg` | VECTOR | 338 | 26 |
| TOP1200 | `snt27_topranking` | VECTOR | 245 | 22 |

- 常用算子（主类别关联频次）　`ts_backfill` 2,760、`vec_avg` 2,524、`group_zscore` 1,302、`group_rank` 1,176、`group_cartesian_product` 1,057、`reverse` 894。
- FULL 失败项　`LOW_FITNESS` 35、`IS_LADDER_SHARPE` 34、`LOW_SHARPE` 23、`LOW_2Y_SHARPE` 4。
- 骨架数　169。最高频结构 `min(rank(group_zscore(ts_backfill(vec_avg(F1),NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `KPVoNMAz` | TOP1200 | 1.25 / 0.81 | 25.55 bp | 零记录 FAIL |
| `j2VMb6zQ` | TOP1200 | 1.31 / 0.86 | 19.49 bp | 零记录 FAIL |
| `d59MbrMx` | TOP1200 | 1.52 / 0.9 | 17.24 bp | 零记录 FAIL |

## 待验证方向

- 围绕方向一致性、事件密度、情绪异常和短期反转/延续选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP1200 | `sentiment7` | 24 | 0.0625 / 1.0 |
| TOP2500 | `sentiment27` | 30 | 0.9427 / 1.0 |
| TOP2500 | `other553` | 73 | 0.5458 / 1.0 |
| TOP400 | `sentiment21` | 210 | 0.9659 / 1.0 |
| TOP400 | `sentiment27` | 30 | 0.9427 / 1.0 |
| TOP800 | `sentiment21` | 210 | 0.9659 / 1.0 |
| TOP800 | `sentiment27` | 30 | 0.9427 / 1.0 |
| TOPCS1600 | `sentiment21` | 210 | 0.9659 / 1.0 |
| TOPCS1600 | `sentiment27` | 30 | 0.9427 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
