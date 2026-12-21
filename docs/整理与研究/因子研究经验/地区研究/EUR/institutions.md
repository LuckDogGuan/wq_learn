# EUR / institutions

**研究机制**　机构持仓变化、流量与持仓总量之比、机构意见异质性。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1200 | 2 | 2 | 0 | 41 | 29 | 135 / 30 | 0 / 0 | 0 |
| TOP2500 | 2 | 1 | 1 | 41 | 8 | 80 / 0 | 1 / 0 | 0 |
| TOP400 | 2 | 0 | 2 | 41 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP800 | 2 | 0 | 2 | 41 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOPCS1600 | 2 | 0 | 2 | 41 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP1200 | `fund_holdings_panel` | 1,292 | 1,292 |
| TOP1200 | `institutions6` | 461 | 461 |
| TOP2500 | `institutions6` | 80 | 80 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP1200 | `holding_value_distribution_score` | VECTOR | 282 | 124 |
| TOP1200 | `transaction_account_total_active` | VECTOR | 230 | 89 |
| TOP1200 | `security_holding_usd_value` | VECTOR | 216 | 42 |
| TOP1200 | `herfindahl_index_holdings` | VECTOR | 201 | 38 |
| TOP1200 | `mean_security_weight` | VECTOR | 153 | 31 |

- 常用算子（主类别关联频次）　`ts_backfill` 245、`group_zscore` 149、`reverse` 103、`group_rank` 96、`ts_decay_linear` 95、`rank` 70。
- FULL 失败项　`LOW_2Y_SHARPE` 30、`LOW_FITNESS` 30、`LOW_SHARPE` 30、`LOW_SUB_UNIVERSE_SHARPE` 1。
- 骨架数　30。最高频结构 `min(rank(group_zscore(ts_av_diff(ts_backfill(F1,NUM),NUM),group_or_constant)),rank(group_zscore(ts_av_diff(ts_backfill(F2,NUM),NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `O06LZwkJ` | TOP1200 | 1.36 / 0.86 | 29.98 bp | 零记录 FAIL |
| `mLKGb2JX` | TOP1200 | 1.36 / 0.85 | 28.58 bp | 零记录 FAIL |
| `0mGV7kM1` | TOP1200 | 1.38 / 0.86 | 21.45 bp | 零记录 FAIL |

## 待验证方向

- 围绕机构持仓变化、流量与持仓总量之比、机构意见异质性选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP2500 | `fund_holdings_panel` | 30 | 0.8805 / 0.8992 |
| TOP400 | `institutions6` | 11 | 0.9915 / 1.0 |
| TOP400 | `fund_holdings_panel` | 30 | 0.8805 / 0.8992 |
| TOP800 | `institutions6` | 11 | 0.9915 / 1.0 |
| TOP800 | `fund_holdings_panel` | 30 | 0.8805 / 0.8992 |
| TOPCS1600 | `institutions6` | 11 | 0.9915 / 1.0 |
| TOPCS1600 | `fund_holdings_panel` | 30 | 0.8805 / 0.8992 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
