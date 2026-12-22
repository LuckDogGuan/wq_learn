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

## 历史回测与优化实证补充

> 快照与口径：证据包 [ASI.json](../../../../../.scratch/region_evidence/ASI.json)（写入 2026-12-22 13:24，案例正文可考至 2026-12-14）。上文原表与失败计数（FULL 37、30/14 等）保留；本节取去重快照口径，FULL 失败项按「Alpha×检查项」可重复计数。

**1) 去重后实测规模**

| 指标 | 数值 | 口径 |
|---|---:|---|
| 全局覆盖 | 12,774 | QUICK 8,324 / FULL 696 / 未观测 421 / 跳过 3,324 |
| fundamental 类别 | 682 | QUICK 635、FULL 47、Sh≥0.80 64、Sh≥1.25 50、Double-2 6 |
| 台账 EFF / INEFF | 25 / 33 | 本类别直接相关 EFF-61、EFF-62；INEFF-63（INEFF-62 含 fnd44+imb5 单轴复核） |
| 单轴父子对照 | 107 对 | 改善 ≥ +0.05 15 对、恶化 ≤ −0.05 77 对、带内 15 对 |
| `synced_guangzhou` 去重 Alpha | 4,923 | Sh≥1.25 613、Double-2 0；`alphaforge_v4_runs` 0 条 |

**2) 高频 FULL 失败项（真实计数降序）**

| 失败项 | 次数 |
|---|---:|
| `LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO` | 35 |
| `LOW_ROBUST_UNIVERSE_RETURNS` | 19 |
| `LOW_ASI_JPN_SHARPE` | 6 |
| `IS_LADDER_SHARPE` | 1 |
| `LOW_FITNESS` | 1 |
| `LOW_SHARPE` | 1 |

**3) 已验证有效 / 无效杠杆**

| 判定 | 机制与反例 | 案例 |
|---|---|---|
| 有效 | `fundamental44` × `imbalance5` 跨集融合：imb5 支路先 `ts_zscore(ts_backfill(imb5_score,21),126/252)` 再 `min(rank,rank)`；omRgx305 双过 Robust、PC 0.50–0.55、READY=1（2.0x Tower） | EFF-61、EFF-62 |
| QUICK 线索 | `top_candidates` 前 20 中 19 条含 `fundamental44`（14 条单集 + 5 条与 imbalance5 组合）：Sh 2.62–3.17、Fit 1.77–2.12、TO 7.1%–12.9%、Margin 7.8–15.7bp，均待 FULL 复验 | top_candidates 快照 |
| 无效 | S3-R4-ASI-FND44IMB5 16/16 FULL RA_PASS=0/16：Robust 比值天花板（pwxKzQWb 2.71/2.80、RobRet 0.0509/0.0521；9q876RQ1 2.69/2.74；O0RxmjGY 2.68/2.71；j2orwgQo 2.57/2.58）；Ladder VkZ3lKMG 0.89、YP8gkAdv 0.77 | INEFF-63 |
| 无效 | 对 fnd44+imb5 母本 j2orQwbE、xAVdaz8n、blJd3PZZ 单轴截断 0.06→0.04、decay 0→3 未修复 Robust；risk 单集 pwxKO2ao 的 RobSh 1.40/1.58 仍 FAIL | INEFF-62 |

**4) 配置分布观察（经验倾向，需复验）**

- 9,020 条样本中 `decay=0` 占 8,578（95.1%），其余 4=157、2=90、5=67、6=42、8=20、10=17、3=25；中性化 `SUBINDUSTRY` 5,646（62.6%）、`COUNTRY` 2,075（23.0%）、`REVERSION_AND_MOMENTUM` 790（8.8%）、`CROWDING` 489（5.4%）。
- `truncation` 0.06/0.04/0.08 = 4,339/4,228/453；`nanHandling` OFF 4,792 / ON 4,228；`testPeriod=P0Y0M` 4,364；`maxTrade=ON`、`pasteurization=ON`、`maxPosition=UNKNOWN` 均 100%。
- 经验倾向，需复验：`top_axes` 66 对中含 decay 组合 41 对、多为大幅负向（d5YlQbmv→E5NrexOJ 4.52→−0.61）；高频集中在 decay=0、SUBINDUSTRY/COUNTRY、0.04/0.06 截断，只说明历史投入偏好而非最优。
