# ASI / imbalance

**研究机制**　方向与订单不平衡强度、规模归一、流动性依赖与均值回归。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MINVOL10M | 1 | 0 | 1 | 2 | 0 | 0 / 0 | 0 / 0 | 0 |
| MINVOL1M | 1 | 1 | 0 | 2 | 2 | 103 / 64 | 116 / 112 | 11 |
| TOP500 | 1 | 0 | 1 | 2 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| MINVOL1M | `imbalance5` | 316 | 329 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| MINVOL1M | `imb5_score` | MATRIX | 231 | 173 |
| MINVOL1M | `imb5_mktcap` | MATRIX | 90 | 3 |

- 常用算子（主类别关联频次）　`ts_backfill` 167、`group_zscore` 97、`group_cartesian_product` 76、`ts_zscore` 71、`winsorize` 55、`rank` 54。
- FULL 失败项　`LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO` 30、`LOW_ASI_JPN_SHARPE` 24、`IS_LADDER_SHARPE` 22、`LOW_ROBUST_UNIVERSE_RETURNS` 21、`LOW_FITNESS` 8。
- 骨架数　50。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `JjovLXw2` | MINVOL1M | 2.54 / 1.61 | 18.67 bp | LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO |
| `j2orq9Jk` | MINVOL1M | 2.73 / 1.75 | 18.18 bp | LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO、LOW_ROBUST_UNIVERSE_RETURNS |
| `omRrOvAl` | MINVOL1M | 1.89 / 1.09 | 16.46 bp | LOW_ASI_JPN_SHARPE、LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO |

## 待验证方向

- 围绕方向与订单不平衡强度、规模归一、流动性依赖与均值回归选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| MINVOL10M | `imbalance5` | 2 | 0.8698 / 0.9507 |
| TOP500 | `imbalance5` | 2 | 0.8698 / 0.9507 |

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
| imbalance 类别 | 169 | QUICK 103、FULL 66、Sh≥0.80 118、Sh≥1.25 114、Double-2 11（原表 FULL 64 与失败计数 30/21 保留） |
| 台账 EFF / INEFF | 25 / 33 | 本类别直接相关 EFF 5（58/61/76/84/88）、INEFF 3（63/64/93） |
| 单轴父子对照 | 107 对 | 改善 ≥ +0.05 15 对、恶化 ≤ −0.05 77 对、带内 15 对 |
| `synced_guangzhou` 去重 Alpha | 4,923 | Sh≥1.25 613、Double-2 0；`alphaforge_v4_runs` 0 条 |

**2) 高频 FULL 失败项（真实计数降序）**

| 失败项 | 次数 |
|---|---:|
| `LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO` | 31 |
| `LOW_ASI_JPN_SHARPE` | 24 |
| `IS_LADDER_SHARPE` | 22 |
| `LOW_ROBUST_UNIVERSE_RETURNS` | 22 |
| `LOW_FITNESS` | 8 |
| `LOW_SHARPE` | 3 |

**3) 已验证有效 / 无效杠杆**

| 判定 | 机制与反例 | 案例 |
|---|---|---|
| 有效（受限） | 单集 `imb5_score` ATOM 可过 RA 0-FAIL（0mxzkZeq Sh=2.86/Fit=1.23/2Y=1.77/TO=25.77%/Mgn=3.68bp），但 8/8 FULL 的 PC 实测 0.7809–0.8186，须第二类别 | EFF-58、INEFF-64 |
| 有效 | imb5 支路改 `ts_zscore(ts_backfill(imb5_score,21),126/252)` 后与第二高覆盖类别 `min(rank,rank)`：omRgx305 双过 Robust、PC 0.50–0.55、TO=10.88%、READY=1 | EFF-61、EFF-62 |
| 有效 | TO<12.5% 时沿 Returns 分子轴（长窗 `ts_zscore`）优于压分母；raw imb5（vRZvWeb3 Sh=3.00/Robust 2.60/2.70 FAIL）与 1YOzxz8z/N1LRZppo（PC=0.814）均未过 | EFF-61 |
| 有效 | De Morgan 对偶 + RAM d=5：`rsk60_crowding` × imb5 的 78vkRoZO Sh=2.29/Fit=1.03/JPN PASS；正向 min（LLmPY57n 1.83/0.66）JPN FAIL | EFF-76 |
| 观察 | SW-02 换层 `ts_zscore(group_rank(imb5_score, country*industry),66)` + RAM d=10/15：Sh 2.12–2.25、PC=0.7335、ge70=3、120-OS SC=0.4379，接近但未破 0.70 | EFF-84 |
| 无效 | 纯单集 imb5 无第二正交类别（仅 gaussian/decay/COUNTRY 调参）PC 拥挤止损；fnd44×imb5 16/16 FULL RA_PASS=0/16（pwxKzQWb Robust 2.71/2.80、RobRet 0.0509/0.0521） | INEFF-63、INEFF-64、INEFF-93 |
| 待复核 | model+imbalance 的 SW-07 `group_backfill` + gaussian / FAST 换层仅台账简记，缺少指标明细 | EFF-88 |

**4) 配置分布观察（经验倾向，需复验）**

- 9,020 条样本中 `decay=0` 占 8,578（95.1%），其余 4=157、2=90、5=67、6=42、8=20、10=17、3=25；中性化 `SUBINDUSTRY` 5,646（62.6%）、`COUNTRY` 2,075（23.0%）、`REVERSION_AND_MOMENTUM` 790（8.8%）、`CROWDING` 489（5.4%）。
- `truncation` 0.06/0.04/0.08 = 4,339/4,228/453；`nanHandling` OFF 4,792 / ON 4,228；`testPeriod=P0Y0M` 4,364；`maxTrade=ON`、`pasteurization=ON`、`maxPosition=UNKNOWN` 均 100%。
- 经验倾向，需复验：`top_axes` 66 对中含 decay 组合 41 对、多为大幅负向（d5YlQbmv→E5NrexOJ 4.52→−0.61）；高频集中在 decay=0、SUBINDUSTRY/COUNTRY、0.04/0.06 截断，只说明历史投入偏好而非最优。
