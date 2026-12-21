# EUR / socialmedia

**研究机制**　关注度与方向分离、异常传播速度、向量分歧及覆盖稀疏。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1200 | 2 | 2 | 0 | 51 | 9 | 131 / 12 | 11 / 1 | 0 |
| TOP2500 | 2 | 0 | 2 | 51 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP400 | 2 | 0 | 2 | 51 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP800 | 2 | 0 | 2 | 51 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOPCS1600 | 2 | 0 | 2 | 51 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP1200 | `socialmedia12` | 1,455 | 1,455 |
| TOP1200 | `socialmedia15` | 80 | 80 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP1200 | `entity_total_revenue` | VECTOR | 392 | 159 |
| TOP1200 | `scl12_buzz` | MATRIX | 402 | 101 |
| TOP1200 | `scl12_sentiment` | MATRIX | 369 | 76 |
| TOP1200 | `entity_employee_count` | VECTOR | 304 | 63 |
| TOP1200 | `scl15_litigation` | VECTOR | 16 | 0 |

- 常用算子（主类别关联频次）　`ts_backfill` 143、`group_rank` 92、`vec_avg` 88、`reverse` 68、`group_cartesian_product` 56、`ts_decay_linear` 56。
- FULL 失败项　`IS_LADDER_SHARPE` 6、`LOW_FITNESS` 6、`LOW_SHARPE` 6。
- 骨架数　43。最高频结构 `group_rank(ts_zscore(ts_decay_linear(ts_backfill(vec_avg(F1),NUM),NUM),NUM),group_cartesian_product(group_or_constant,group_or_constant))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `wp28OpE5` | TOP1200 | 1.31 / 0.64 | 7.22 bp | 零记录 FAIL |
| `A1L26Jxw` | TOP1200 | 1.26 / 0.68 | 5.90 bp | 零记录 FAIL |

## 待验证方向

- 围绕关注度与方向分离、异常传播速度、向量分歧及覆盖稀疏选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP2500 | `socialmedia12` | 6 | 0.7836 / 0.9507 |
| TOP2500 | `socialmedia15` | 45 | 0.3424 / 1.0 |
| TOP400 | `socialmedia12` | 6 | 0.7836 / 0.9507 |
| TOP400 | `socialmedia15` | 45 | 0.3424 / 1.0 |
| TOP800 | `socialmedia12` | 6 | 0.7836 / 0.9507 |
| TOP800 | `socialmedia15` | 45 | 0.3424 / 1.0 |
| TOPCS1600 | `socialmedia12` | 6 | 0.7836 / 0.9507 |
| TOPCS1600 | `socialmedia15` | 45 | 0.3424 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
