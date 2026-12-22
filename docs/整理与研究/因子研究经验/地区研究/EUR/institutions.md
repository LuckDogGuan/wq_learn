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

## 历史回测与优化实证补充
> 口径：聚合 `.scratch/region_evidence/EUR.json`（全局覆盖 CSV、`OPTIMIZATION_LEDGER.json`、`synced_guangzhou/screen_*.csv`、`alphaforge_v4_runs/*.jsonl`）；快照边界：台账截至 2026-12-14、落盘 2026-12-22。历史指标非现行终检。

### 1. 去重后的历史实测规模
- 证据包 institutions 桶：754 条记录（QUICK 575 / FULL 179）；Sh≥0.80 280、Sh≥1.25 117、Double-2 0；覆盖 TOP1200/TOP2500。
- 全局口径：`synced_guangzhou` 去重 Alpha 27,411（Sh≥1.25 3,506、Double-2 55）；台账 EFF 37 / INEFF 40；单轴父子 1,251 对（+108 / −1,069）。

### 2. 高频 FULL 失败项分布（真实计数降序）
| 失败项 | 次数 |
|---|---:|
| LOW_FITNESS | 114 |
| LOW_SHARPE | 103 |
| IS_LADDER_SHARPE | 85 |
| LOW_SUB_UNIVERSE_SHARPE | 32 |
| LOW_2Y_SHARPE | 30 |

### 3. 已验证有效/无效杠杆（台账机制，已剥离运维噪声）
- 无效：EUR/institutions6 80 条 QUICK 仅 1 条≥0.80（max 0.80）并早停（INEFF-26）；无先验冷门盲扫中 institutions6、fund_holdings_panel 未产出≥1.25 命中（INEFF-89）；mix_institutions 与 imbalance5 混跑 248 条 FULL 均值 Sharpe 最高约 1.08，过阻尼组合降至 0.37（INEFF-55）。
- 有效：本类别在证据包中无独立 EFF 案例；跨类别可迁移的同参配对（EFF-16、EFF-28）、留池软门控（EFF-03）与高 2Y 辅支（EFF-54）只能算待本类复验线索，不能视为已证结论。

### 4. 配置分布观察（经验倾向，需复验）
- 全局设置（证据包未给类别切片）：中性化 SUBINDUSTRY 12,308、COUNTRY 4,282、RAM 4,052、CROWDING 2,000、FAST 1,469、STATISTICAL 1,054；Decay 0 占 25,064（已记录 28,262）；Truncation 0.04/0.06/0.08 为 17,227/7,081/3,804；Universe 以 TOP1200/TOP2500 为主。
- 类别经验倾向：institutions6/fund_holdings_panel 单集直出命中偏弱，优先级应低于跨集辅支；若重启，保持 decay/truncation 单轴对照并先过 100 样本线。

> 返回：[EUR README](README.md) · 关联：[model](model.md)、[other](other.md)
