# USA / earnings

**研究机制**　预期与实际偏差、公布时效、事件后反应及跨财季对齐。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1000 | 6 | 0 | 6 | 588 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP200 | 6 | 0 | 6 | 588 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP2000 | 6 | 0 | 6 | 588 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP3000 | 6 | 1 | 5 | 588 | 46 | 1720 / 21 | 288 / 101 | 0 |
| TOP500 | 6 | 0 | 6 | 588 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOPSP500 | 6 | 0 | 6 | 588 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP3000 | `earnings_chart_dl` | 2,449 | 2,449 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP3000 | `close_return_quantile_1_1day` | MATRIX | 537 | 336 |
| TOP3000 | `prob_quantile_4_bucket_3_20day_return` | MATRIX | 47 | 8 |
| TOP3000 | `prob_quantile_2_bucket_1_5day_return` | MATRIX | 208 | 7 |
| TOP3000 | `prob_quantile_2_bucket_1_5day_volatility` | MATRIX | 47 | 1 |
| TOP3000 | `prob_quantile_2_bucket_1_10day_return` | MATRIX | 19 | 1 |

- 常用算子（主类别关联频次）　`ts_backfill` 1,741、`group_zscore` 1,019、`rank` 608、`min` 562、`group_rank` 425、`ts_zscore` 356。
- FULL 失败项　`LOW_FITNESS` 2、`HIGH_TURNOVER` 1、`IS_LADDER_SHARPE` 1、`LOW_SHARPE` 1。
- 骨架数　55。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `LLmPpeam` | TOP3000 | 1.33 / 0.93 | 18.43 bp | 零记录 FAIL |
| `88EmzA1m` | TOP3000 | 1.33 / 0.98 | 17.67 bp | 零记录 FAIL |
| `LLmPn6Ln` | TOP3000 | 1.43 / 1.02 | 16.78 bp | 零记录 FAIL |

## 待验证方向

- 围绕预期与实际偏差、公布时效、事件后反应及跨财季对齐选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP1000 | `earnings_chart_dl` | 100 | 0.991 / 0.9507 |
| TOP1000 | `earnings4` | 375 | 0.9692 / 0.9507 |
| TOP200 | `earnings_chart_dl` | 100 | 0.991 / 0.9507 |
| TOP200 | `earnings4` | 375 | 0.9692 / 0.9507 |
| TOP2000 | `earnings_chart_dl` | 100 | 0.991 / 0.9507 |
| TOP2000 | `earnings4` | 375 | 0.9692 / 0.9507 |
| TOP3000 | `earnings4` | 375 | 0.9692 / 0.9507 |
| TOP3000 | `earnings_sent_matrix` | 7 | 0.7 / 1.0 |
| TOP500 | `earnings_chart_dl` | 100 | 0.991 / 0.9507 |
| TOP500 | `earnings4` | 375 | 0.9692 / 0.9507 |
| TOPSP500 | `earnings_chart_dl` | 100 | 0.991 / 0.9507 |
| TOPSP500 | `earnings4` | 375 | 0.9692 / 0.9507 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)

## 历史回测与优化实证补充

> 独立快照补充，不改写上文。快照边界：证据包无统一 `generated_at`，以包内最新时间戳 `2026-12-15T08:40:04Z` 为参考上界；口径为 `category_stats`/优化台账聚合，失败项多标签计数，台账含跨区或跨组合条目。

### 1. 去重后的历史实测规模
- **全局覆盖与台账**：主表 TOP3000 32,273 任务（QUICK 27,055/FULL 4,120）；16 类解析 30,573；EFF 21/INEFF 28；单轴父子 263 对（14 改善/219 恶化）；`synced_guangzhou` 去重 19,118 Alpha（Sh≥1.25 582、Double-2 3）；`alphaforge_v4_runs` 0。
- **earnings 本类（证据包 `category_stats`）**：解析 1,750（QUICK 1,720 / FULL 30；Sh≥0.80 297、Sh≥1.25 109；Double-2 0）；与上文既有表口径不同，不改写上文。

### 2. 高频 FULL 失败项分布（真实计数排序）
- `LOW_FITNESS` 2 → `HIGH_TURNOVER` 1 → `IS_LADDER_SHARPE` 1 → `LOW_SHARPE` 1。

### 3. 已验证有效/无效杠杆
- **跨类 EFF 证据**：`close_return_quantile_1_1day` 作为 `shortinterest29` 第二腿，经 `ts_decay_linear(...,44)`、`INDUSTRY` d=8/10、`maxTrade=ON`，得到 S=1.43–1.44/F=1.02–1.03/Margin=15.76–16.78bp（仅小 Sharpe 短板）（EFF-73）。
- **EFF 候选线索**：`EFF-90` 将 `close_return_quantile_1_1day` 纳入非期权跨类融合，配 `STATISTICAL`/`RAM` + `quantile(gaussian)`；但该条指标与结论字段为空，仅作候选，不计作已验证增益。
- **INEFF 拥挤**：`earnings_chart_dl × twitter_sentiment_l2` 的 `JjWVvx3l` 已 0-FAIL、Sh 1.58/Fit 1.18/TO 12.68%/Margin 11.23bp，但 PC=0.8658 拥挤（INEFF-81），说明高单集质量仍需过 PC 终检。
- **INEFF 错误增强**：在 `close_return_quantile_1_1day` 1-day 主腿上套 66d `ts_regression` 使 Sharpe 转负 -0.14/-0.20 且 3–4 项 FAIL（INEFF-70）；单字段加 `ts_mean`/`ts_decay_linear` 10/15/22 虽将 TO 44.8%→12.6%、Fit 0.68→0.94，但 Sh 1.76→1.32，属换手取舍而非纯增益（INEFF-85）。
- **通用反例**：外层 TVR/hump 套 `quantile(cauchy)`（INEFF-97）、`TOP2000+signed_power` 救 sub-universe（INEFF-101）、同参 FULL 不改数值（INEFF-33/35）均需规避。

### 4. 配置分布观察（经验倾向，需复验）
- 案例可见：`INDUSTRY` d=8、`ts_decay(44)`、`signed_power(1.5)`、truncation 0.08 出现在 HIGH-PC 候选（INEFF-81）；换手平滑可大幅降 TO 但常牺牲 Sharpe（INEFF-85），需按目标指标单轴权衡。
- **经验倾向，需复验**：全局队列以 `decay=0`（29,718）、`SUBINDUSTRY`（22,838）、`maxTrade=ON`（19,309）、`truncation=0.06`（19,580）、`nanHandling=OFF`（19,669）为主，属历史搜索偏好，不代表本类最优。
