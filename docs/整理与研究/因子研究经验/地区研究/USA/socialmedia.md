# USA / socialmedia

**研究机制**　关注度与方向分离、异常传播速度、向量分歧及覆盖稀疏。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1000 | 5 | 0 | 5 | 232 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP200 | 5 | 0 | 5 | 232 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP2000 | 5 | 0 | 5 | 232 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP3000 | 5 | 1 | 4 | 232 | 48 | 1788 / 17 | 74 / 32 | 0 |
| TOP500 | 5 | 0 | 5 | 232 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOPSP500 | 5 | 0 | 5 | 232 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP3000 | `twitter_sentiment_l2` | 2,346 | 2,346 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP3000 | `market_relevance_score_16` | MATRIX | 92 | 29 |
| TOP3000 | `market_relevance_score_12` | MATRIX | 65 | 3 |
| TOP3000 | `market_relevance_score_13` | MATRIX | 65 | 3 |
| TOP3000 | `market_relevance_score_14` | MATRIX | 65 | 3 |
| TOP3000 | `market_relevance_score_15` | MATRIX | 65 | 3 |

- 常用算子（主类别关联频次）　`ts_backfill` 1,805、`group_zscore` 1,040、`rank` 627、`min` 580、`group_rank` 442、`ts_zscore` 380。
- FULL 失败项　`IS_LADDER_SHARPE` 1、`LOW_FITNESS` 1、`LOW_SHARPE` 1。
- 骨架数　51。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `d5YNJYZE` | TOP3000 | 1.32 / 1.06 | 14.25 bp | 零记录 FAIL |
| `2r93V9Nb` | TOP3000 | 1.6 / 1.22 | 13.69 bp | 零记录 FAIL |
| `Jjo6aov2` | TOP3000 | 1.51 / 1.13 | 13.32 bp | 零记录 FAIL |

## 待验证方向

- 围绕关注度与方向分离、异常传播速度、向量分歧及覆盖稀疏选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP1000 | `socialmedia8` | 4 | 0.9999 / 1.0 |
| TOP1000 | `socialmedia12` | 18 | 0.9855 / 1.0 |
| TOP200 | `socialmedia8` | 4 | 0.9999 / 1.0 |
| TOP200 | `socialmedia12` | 18 | 0.9855 / 1.0 |
| TOP2000 | `socialmedia8` | 4 | 0.9999 / 1.0 |
| TOP2000 | `socialmedia12` | 18 | 0.9855 / 1.0 |
| TOP3000 | `socialmedia8` | 4 | 0.9999 / 1.0 |
| TOP3000 | `socialmedia12` | 18 | 0.9855 / 1.0 |
| TOP500 | `socialmedia8` | 4 | 0.9999 / 1.0 |
| TOP500 | `socialmedia12` | 18 | 0.9855 / 1.0 |
| TOPSP500 | `socialmedia8` | 4 | 0.9999 / 1.0 |
| TOPSP500 | `socialmedia12` | 18 | 0.9855 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
