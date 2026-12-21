# IND / shortinterest

**研究机制**　借券/做空成本、拥挤度、可借额度变动、非线性挤压风险。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP500 | 1 | 1 | 0 | 3 | 3 | 64 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP500 | `shortinterest5` | 84 | 84 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP500 | `max_price_increase_ratio` | MATRIX | 30 | 3 |
| TOP500 | `max_price_decrease_ratio` | MATRIX | 53 | 1 |
| TOP500 | `price_limit_condition` | MATRIX | 1 | 0 |

- 常用算子（主类别关联频次）　`ts_backfill` 64、`group_zscore` 27、`ts_zscore` 24、`group_rank` 17、`ts_mean` 13、`group_neutralize` 12。
- FULL 失败项　未记录。
- 骨架数　26。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `88VGKYpv` | TOP500 | 1.68 / 1.38 | 21.85 bp | LOW_ROBUST_UNIVERSE_SHARPE |
| `YP8l2vlJ` | TOP500 | 1.68 / 1.38 | 21.85 bp | LOW_ROBUST_UNIVERSE_SHARPE |

## 待验证方向

- 围绕借券/做空成本、拥挤度、可借额度变动、非线性挤压风险选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
- [该地区及低覆盖类别的 Guangzhou Alpha 实证与探索缺口](../../对话审计/小区与低覆盖类别复盘.md)
