# ASI / analyst

**研究机制**　预期修正、预测期限滚动、向量分歧及意见覆盖变化。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MINVOL10M | 13 | 0 | 13 | 6,550 | 0 | 0 / 0 | 0 / 0 | 0 |
| MINVOL1M | 13 | 2 | 11 | 6,550 | 65 | 3215 / 8 | 130 / 20 | 0 |
| TOP500 | 13 | 0 | 13 | 6,550 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| MINVOL1M | `analyst_consensus` | 2,886 | 2,886 |
| MINVOL1M | `analyst39` | 408 | 408 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| MINVOL1M | `max_estimate_targetprice_annual12_tribes` | 待核 | 55 | 8 |
| MINVOL1M | `anl39_qepsinclxo` | 待核 | 48 | 3 |
| MINVOL1M | `anl39_agrosmgn2` | 待核 | 82 | 2 |
| MINVOL1M | `actual_roe_value_annual12_tribes` | VECTOR | 65 | 1 |
| MINVOL1M | `median_estimate_fxadj_targetprice_annual12_tribes` | 待核 | 54 | 1 |

- 常用算子（主类别关联频次）　`ts_backfill` 3,223、`vec_avg` 2,415、`group_zscore` 1,538、`group_rank` 918、`ts_decay_linear` 850、`rank` 707。
- FULL 失败项　`LOW_ASI_JPN_SHARPE` 8、`LOW_ROBUST_UNIVERSE_RETURNS` 8、`LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO` 8。
- 骨架数　64。最高频结构 `min(rank(group_zscore(ts_backfill(vec_avg(F1),NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。


## 待验证方向

- 围绕预期修正、预测期限滚动、向量分歧及意见覆盖变化选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| MINVOL10M | `analyst69` | 992 | 0.8154 / 1.0 |
| MINVOL10M | `analyst39` | 52 | 0.798 / 1.0 |
| MINVOL1M | `analyst69` | 992 | 0.8154 / 1.0 |
| MINVOL1M | `analyst10` | 669 | 0.7256 / 1.0 |
| TOP500 | `analyst69` | 992 | 0.8154 / 1.0 |
| TOP500 | `analyst39` | 52 | 0.798 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)

## 历史回测与优化实证补充

> 快照与口径：证据包 [ASI.json](../../../../../.scratch/region_evidence/ASI.json)（写入 2026-12-22 13:24，案例正文可考至 2026-12-14）。上文原表与原数字保留；本节取去重快照口径，FULL 失败项按「Alpha×检查项」可重复计数。

**1) 去重后实测规模**

| 指标 | 数值 | 口径 |
|---|---:|---|
| 全局覆盖 | 12,774 | QUICK 8,324 / FULL 696 / 未观测 421 / 跳过 3,324 |
| analyst 类别 | 3,223 | QUICK 3,215、FULL 8、Sh≥0.80 130、Sh≥1.25 20、Double-2 0 |
| 台账 EFF / INEFF | 25 / 33 | 本类别直接相关 EFF-26、EFF-34；INEFF-38 |
| 单轴父子对照 | 107 对 | 改善 ≥ +0.05 15 对、恶化 ≤ −0.05 77 对、带内 15 对 |
| `synced_guangzhou` 去重 Alpha | 4,923 | Sh≥1.25 613、Double-2 0；`alphaforge_v4_runs` 0 条 |

**2) 高频 FULL 失败项（真实计数降序）**

| 失败项 | 次数 |
|---|---:|
| `LOW_ASI_JPN_SHARPE` | 8 |
| `LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO` | 8 |
| `LOW_ROBUST_UNIVERSE_RETURNS` | 8 |

> 三项并列 8：即 8/8 FULL 全部同时失败，无 FULL 过线样本。

**3) 已验证有效 / 无效杠杆**

| 判定 | 机制与反例 | 案例 |
|---|---|---|
| 有效（仅 PC 维度） | `analyst_consensus` × `analyst39` 跨集融合：e71Kn6Wg / 9qGKw1k1 与 `anl39_qepsinclxo` 组合 PC=0.6172，通过低相关预检 | EFF-26 |
| 有效（指标校正） | 生产相关性排雷修正单条种子：akRPAAox Sharpe 1.36/Fit 0.70/原始 2Y 0.92/TO 11.23%/Margin 5.93bp（更正此前 2.66%、21.84bp 误记），历史 100-OS SC=0.2109 | EFF-34 |
| 无效 | S3-r34-ASI-ANLCONS-E71-FULL 8/8 FULL 全员 0 通过：A1 1.78/1.16/1.87/16.57bp→1.63/1.02/1.77/15.94bp；A2 1.76→1.62；A3 加 `tail25` 仅 +0.08 2Y / +0.03 JPN；A5/A6 加 adv20 门控（0.35/0.38，false=0.27）仍 FAIL | INEFF-38 |
| 无效 | 3,215 QUICK 中 Sh≥1.25 有 20 条，但 FULL 仅 8 条且 0 通过；高 QUICK 命中不转化为 FULL 过线，不可用总体指标或 Ladder 替代 JPN、Robust 与真实 2Y | INEFF-38 |
| 注意 | 历史 QUICK 与本次 FULL 执行日期不同，不能把差异单独归因于后端版本或样本变化 | INEFF-38 |

**4) 配置分布观察（经验倾向，需复验）**

- 9,020 条样本中 `decay=0` 占 8,578（95.1%），其余 4=157、2=90、5=67、6=42、8=20、10=17、3=25；中性化 `SUBINDUSTRY` 5,646（62.6%）、`COUNTRY` 2,075（23.0%）、`REVERSION_AND_MOMENTUM` 790（8.8%）、`CROWDING` 489（5.4%）。
- `truncation` 0.06/0.04/0.08 = 4,339/4,228/453；`nanHandling` OFF 4,792 / ON 4,228；`testPeriod=P0Y0M` 4,364；`maxTrade=ON`、`pasteurization=ON`、`maxPosition=UNKNOWN` 均 100%。
- 经验倾向，需复验：`top_axes` 66 对中含 decay 组合 41 对、多为大幅负向（d5YlQbmv→E5NrexOJ 4.52→−0.61）；高频集中在 decay=0、SUBINDUSTRY/COUNTRY、0.04/0.06 截断，只说明历史投入偏好而非最优。
