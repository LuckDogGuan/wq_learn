# USA / shortinterest

**研究机制**　借券/做空成本、拥挤度、可借额度变动、非线性挤压风险。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1000 | 6 | 0 | 6 | 110 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP200 | 6 | 0 | 6 | 110 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP2000 | 6 | 0 | 6 | 110 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP3000 | 6 | 1 | 5 | 110 | 32 | 1433 / 42 | 112 / 57 | 3 |
| TOP500 | 6 | 0 | 6 | 110 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOPSP500 | 6 | 0 | 6 | 110 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP3000 | `shortinterest29` | 1,970 | 1,970 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP3000 | `shrt29_truemonth_data1` | MATRIX | 79 | 15 |
| TOP3000 | `short_volume_count` | MATRIX | 147 | 8 |
| TOP3000 | `shrt29_monthly_data1` | MATRIX | 73 | 8 |
| TOP3000 | `actual_month_short_volume` | MATRIX | 121 | 5 |
| TOP3000 | `shrt29_monthly_truemonth_data3` | MATRIX | 70 | 5 |

- 常用算子（主类别关联频次）　`ts_backfill` 1,475、`group_zscore` 871、`rank` 556、`min` 521、`group_rank` 354、`ts_zscore` 285。
- FULL 失败项　`HIGH_TURNOVER` 6、`LOW_FITNESS` 5、`CONCENTRATED_WEIGHT` 2、`LOW_2Y_SHARPE` 2、`LOW_SHARPE` 1。
- 骨架数　55。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `LLmPpeam` | TOP3000 | 1.33 / 0.93 | 18.43 bp | 零记录 FAIL |
| `88EmzA1m` | TOP3000 | 1.33 / 0.98 | 17.67 bp | 零记录 FAIL |
| `LLmPn6Ln` | TOP3000 | 1.43 / 1.02 | 16.78 bp | 零记录 FAIL |

## 待验证方向

- 围绕借券/做空成本、拥挤度、可借额度变动、非线性挤压风险选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP1000 | `us_short_sale` | 4 | 1.0 / 1.0 |
| TOP1000 | `shortinterest3` | 31 | 1.0 / 0.9507 |
| TOP200 | `us_short_sale` | 4 | 1.0 / 1.0 |
| TOP200 | `shortinterest3` | 31 | 1.0 / 0.9507 |
| TOP2000 | `us_short_sale` | 4 | 1.0 / 1.0 |
| TOP2000 | `shortinterest3` | 31 | 1.0 / 0.9507 |
| TOP3000 | `us_short_sale` | 4 | 1.0 / 1.0 |
| TOP3000 | `shortinterest3` | 31 | 1.0 / 0.9507 |
| TOP500 | `us_short_sale` | 4 | 1.0 / 1.0 |
| TOP500 | `shortinterest3` | 31 | 1.0 / 0.9507 |
| TOPSP500 | `us_short_sale` | 4 | 1.0 / 1.0 |
| TOPSP500 | `shortinterest3` | 31 | 1.0 / 0.9507 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
