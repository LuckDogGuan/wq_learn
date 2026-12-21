# ASI / fundamental

**研究机制**　同行相对估值、应计质量、现金流与盈利一致性、报告更新时间。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MINVOL10M | 11 | 0 | 11 | 2,416 | 0 | 0 / 0 | 0 / 0 | 0 |
| MINVOL1M | 11 | 2 | 9 | 2,416 | 29 | 635 / 37 | 54 / 40 | 4 |
| TOP500 | 11 | 0 | 11 | 2,416 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| MINVOL1M | `fundamental44` | 711 | 711 |
| MINVOL1M | `fundamental17` | 116 | 116 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| MINVOL1M | `fnd44_factor_benford` | MATRIX | 115 | 41 |
| MINVOL1M | `fnd44_mscore` | MATRIX | 110 | 4 |
| MINVOL1M | `fnd44_yoon_wc_accruals` | MATRIX | 50 | 3 |
| MINVOL1M | `fnd44_working_capital_accruals` | MATRIX | 49 | 3 |
| MINVOL1M | `fnd44_probability_restatement` | MATRIX | 56 | 1 |

- 常用算子（主类别关联频次）　`ts_backfill` 671、`group_zscore` 371、`rank` 214、`min` 202、`ts_zscore` 151、`group_rank` 126。
- FULL 失败项　`LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO` 30、`LOW_ROBUST_UNIVERSE_RETURNS` 14、`LOW_ASI_JPN_SHARPE` 6、`IS_LADDER_SHARPE` 1、`LOW_FITNESS` 1。
- 骨架数　46。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `JjovLXw2` | MINVOL1M | 2.54 / 1.61 | 18.67 bp | LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO |
| `j2orq9Jk` | MINVOL1M | 2.73 / 1.75 | 18.18 bp | LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO、LOW_ROBUST_UNIVERSE_RETURNS |
| `omRrOvAl` | MINVOL1M | 1.89 / 1.09 | 16.46 bp | LOW_ASI_JPN_SHARPE、LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO |

## 待验证方向

- 围绕同行相对估值、应计质量、现金流与盈利一致性、报告更新时间选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| MINVOL10M | `fundamental44` | 12 | 0.875 / 0.9507 |
| MINVOL10M | `fundamental23` | 376 | 0.7543 / 1.0 |
| MINVOL1M | `fundamental23` | 376 | 0.7543 / 1.0 |
| MINVOL1M | `fundamental89` | 368 | 0.5621 / 0.9507 |
| TOP500 | `fundamental44` | 12 | 0.875 / 0.9507 |
| TOP500 | `fundamental23` | 376 | 0.7543 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
