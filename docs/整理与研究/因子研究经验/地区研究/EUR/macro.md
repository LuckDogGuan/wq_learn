# EUR / macro

**研究机制**　宏观数据更新、国家内相对差异、地区共同暴露及状态切换。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1200 | 2 | 2 | 0 | 34 | 18 | 1438 / 28 | 82 / 4 | 0 |
| TOP2500 | 2 | 0 | 2 | 34 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP400 | 2 | 0 | 2 | 34 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP800 | 2 | 0 | 2 | 34 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOPCS1600 | 2 | 0 | 2 | 34 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP1200 | `macro27` | 2,427 | 2,427 |
| TOP1200 | `macro10` | 40 | 40 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP1200 | `mcr27_normalizedflag` | VECTOR | 803 | 205 |
| TOP1200 | `mcr27_unmapped_location` | VECTOR | 364 | 76 |
| TOP1200 | `avg_days_job_posting_active` | VECTOR | 357 | 34 |
| TOP1200 | `avg_days_job_posting_closed` | VECTOR | 85 | 5 |
| TOP1200 | `mcr27_bigdrpbrksflag` | VECTOR | 181 | 4 |

- 常用算子（主类别关联频次）　`ts_backfill` 1,466、`vec_avg` 1,426、`group_rank` 746、`reverse` 735、`group_cartesian_product` 625、`group_zscore` 590。
- FULL 失败项　`LOW_FITNESS` 21、`LOW_SHARPE` 21、`LOW_2Y_SHARPE` 12、`IS_LADDER_SHARPE` 9、`CONCENTRATED_WEIGHT` 2。
- 骨架数　149。最高频结构 `reverse(group_zscore(ts_av_diff(ts_backfill(vec_avg(F1),NUM),NUM),group_or_constant))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `VkZAM99b` | TOP1200 | 1.39 / 0.74 | 9.22 bp | 零记录 FAIL |
| `zqglAM6R` | TOP1200 | 1.34 / 0.7 | 8.83 bp | 零记录 FAIL |
| `d59YK5gE` | TOP1200 | 1.8 / 1.08 | 7.15 bp | 零记录 FAIL |

## 待验证方向

- 围绕宏观数据更新、国家内相对差异、地区共同暴露及状态切换选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP2500 | `macro27` | 33 | 0.3273 / 0.9507 |
| TOP2500 | `macro10` | 1 | 1.0 /  |
| TOP400 | `macro27` | 33 | 0.3273 / 0.9507 |
| TOP400 | `macro10` | 1 | 1.0 /  |
| TOP800 | `macro27` | 33 | 0.3273 / 0.9507 |
| TOP800 | `macro10` | 1 | 1.0 /  |
| TOPCS1600 | `macro27` | 33 | 0.3273 / 0.9507 |
| TOPCS1600 | `macro10` | 1 | 1.0 /  |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
