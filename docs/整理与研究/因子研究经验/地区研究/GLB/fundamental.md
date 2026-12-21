# GLB / fundamental

**研究机制**　同行相对估值、应计质量、现金流与盈利一致性、报告更新时间。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MINVOL10M | 10 | 0 | 10 | 4,812 | 0 | 0 / 0 | 0 / 0 | 0 |
| MINVOL1M | 10 | 0 | 10 | 4,812 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP3000 | 10 | 1 | 9 | 4,812 | 11 | 316 / 16 | 35 / 0 | 0 |
| TOPDIV3000 | 10 | 2 | 8 | 4,812 | 13 | 552 / 90 | 207 / 116 | 12 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOPDIV3000 | `fundamental44` | 2,085 | 2,091 |
| TOP3000 | `fundamental44` | 343 | 343 |
| TOPDIV3000 | `fundamental72` | 54 | 54 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOPDIV3000 | `fnd44_cashflow_accruals` | MATRIX | 388 | 136 |
| TOPDIV3000 | `fnd44_jones_cf_accruals` | MATRIX | 276 | 73 |
| TOPDIV3000 | `fnd44_perc_accruals` | MATRIX | 201 | 52 |
| TOPDIV3000 | `fnd44_score` | MATRIX | 284 | 47 |
| TOPDIV3000 | `fnd44_mscore` | MATRIX | 252 | 31 |

- 常用算子（主类别关联频次）　`ts_backfill` 974、`group_zscore` 524、`rank` 325、`min` 301、`group_rank` 237、`ts_zscore` 221。
- FULL 失败项　`LOW_GLB_EMEA_SHARPE` 24、`LOW_FITNESS` 18、`LOW_GLB_AMER_SHARPE` 18、`LOW_SHARPE` 18、`LOW_GLB_APAC_SHARPE` 17。
- 骨架数　66。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `3q113gbz` | TOPDIV3000 | 1.93 / 1.51 | 22.54 bp | 零记录 FAIL |
| `npm57d9d` | TOPDIV3000 | 2.42 / 2.14 | 21.77 bp | 零记录 FAIL |
| `zqgl7w3K` | TOPDIV3000 | 2.53 / 2.18 | 19.31 bp | 零记录 FAIL |

## 待验证方向

- 围绕同行相对估值、应计质量、现金流与盈利一致性、报告更新时间选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| MINVOL10M | `fundamental44` | 12 | 0.8191 / 0.9507 |
| MINVOL10M | `fundamental17` | 895 | 0.7441 / 1.0 |
| MINVOL1M | `fundamental44` | 12 | 0.8191 / 0.9507 |
| MINVOL1M | `fundamental17` | 895 | 0.7441 / 1.0 |
| TOP3000 | `fundamental17` | 895 | 0.7441 / 1.0 |
| TOP3000 | `fundamental23` | 1748 | 0.6797 / 1.0 |
| TOPDIV3000 | `fundamental17` | 895 | 0.7441 / 1.0 |
| TOPDIV3000 | `fundamental23` | 1748 | 0.6797 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
