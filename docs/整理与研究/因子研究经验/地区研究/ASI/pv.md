# ASI / pv

**研究机制**　价格动量与反转、量价协同、流动性、波动和交易成本。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MINVOL10M | 19 | 0 | 19 | 3,351 | 0 | 0 / 0 | 0 / 0 | 0 |
| MINVOL1M | 19 | 2 | 17 | 3,351 | 20 | 128 / 0 | 0 / 0 | 0 |
| TOP500 | 19 | 0 | 19 | 3,351 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| MINVOL1M | `pv1` | 311 | 324 |
| MINVOL1M | `continuation_score` | 134 | 134 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| MINVOL1M | `adv20` | MATRIX | 278 | 143 |
| MINVOL1M | `cap` | MATRIX | 36 | 12 |
| MINVOL1M | `ascending_channel_similarity_dispersion` | MATRIX | 87 | 0 |
| MINVOL1M | `ascending_channel_similarity_maximum_h40w` | MATRIX | 22 | 0 |
| MINVOL1M | `ascending_channel_similarity_middle` | MATRIX | 2 | 0 |

- 常用算子（主类别关联频次）　`ts_backfill` 128、`group_zscore` 57、`ts_zscore` 32、`group_rank` 28、`ts_decay_linear` 28、`group_neutralize` 26。
- FULL 失败项　未记录。
- 骨架数　38。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `zqgR7KwG` | MINVOL1M | 1.89 / 1.69 | 59.72 bp | LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO、LOW_ROBUST_UNIVERSE_RETURNS |
| `A1e7XjYW` | MINVOL1M | 1.92 / 1.78 | 59.59 bp | LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO、LOW_ROBUST_UNIVERSE_RETURNS |
| `QPO9RZq5` | MINVOL1M | 1.37 / 1.08 | 51.11 bp | LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO、LOW_ROBUST_UNIVERSE_RETURNS |

## 待验证方向

- 围绕价格动量与反转、量价协同、流动性、波动和交易成本选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| MINVOL10M | `univ1` | 3 | 1.0 / 1.0 |
| MINVOL10M | `pv106` | 29 | 1.0 / 1.0 |
| MINVOL1M | `univ1` | 3 | 1.0 / 1.0 |
| MINVOL1M | `pv106` | 29 | 1.0 / 1.0 |
| TOP500 | `univ1` | 3 | 1.0 / 1.0 |
| TOP500 | `pattern_scores` | 504 | 1.0 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
