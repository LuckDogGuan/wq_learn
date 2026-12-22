# ASI / risk

**研究机制**　风险暴露剥离、残差、市场状态、持仓集中度与风险收益权衡。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MINVOL10M | 4 | 0 | 4 | 97 | 0 | 0 / 0 | 0 / 0 | 0 |
| MINVOL1M | 4 | 2 | 2 | 97 | 10 | 306 / 29 | 31 / 26 | 0 |
| TOP500 | 4 | 0 | 4 | 97 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| MINVOL1M | `risk60` | 402 | 402 |
| MINVOL1M | `risk68` | 72 | 72 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| MINVOL1M | `rsk60_crowding` | VECTOR | 80 | 24 |
| MINVOL1M | `lending_fee_bid_rate` | VECTOR | 113 | 18 |
| MINVOL1M | `rsk60_offer` | VECTOR | 60 | 5 |
| MINVOL1M | `rsk60_datatime` | VECTOR | 96 | 4 |
| MINVOL1M | `rsk60_last` | VECTOR | 53 | 1 |

- 常用算子（主类别关联频次）　`ts_backfill` 335、`vec_avg` 274、`group_zscore` 154、`ts_decay_linear` 87、`ts_zscore` 80、`group_neutralize` 75。
- FULL 失败项　`LOW_ROBUST_UNIVERSE_RETURNS` 28、`LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO` 28、`LOW_ASI_JPN_SHARPE` 13。
- 骨架数　81。最高频结构 `min(rank(group_zscore(ts_backfill(vec_avg(F1),NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `npm8Vjvx` | MINVOL1M | 1.66 / 1.52 | 78.61 bp | LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO、LOW_ROBUST_UNIVERSE_RETURNS |
| `1YOzVQYK` | MINVOL1M | 1.77 / 1.57 | 77.46 bp | LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO、LOW_ROBUST_UNIVERSE_RETURNS |
| `pwxKO2ao` | MINVOL1M | 1.76 / 1.55 | 69.43 bp | LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO、LOW_ROBUST_UNIVERSE_RETURNS |

## 待验证方向

- 围绕风险暴露剥离、残差、市场状态、持仓集中度与风险收益权衡选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| MINVOL10M | `risk68` | 5 | 0.989 / 0.9507 |
| MINVOL10M | `risk70` | 79 | 0.9015 / 1.0 |
| MINVOL1M | `risk70` | 79 | 0.9015 / 1.0 |
| MINVOL1M | `risk72` | 8 | 0.453 / 1.0 |
| TOP500 | `risk68` | 5 | 0.989 / 0.9507 |
| TOP500 | `risk70` | 79 | 0.9015 / 1.0 |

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
| risk 类别 | 335 | QUICK 306、FULL 29、Sh≥0.80 31、Sh≥1.25 26、Double-2 0 |
| 台账 EFF / INEFF | 25 / 33 | 本类别直接相关 EFF-76；INEFF-62、INEFF-64、INEFF-84、INEFF-86、INEFF-94 |
| 单轴父子对照 | 107 对 | 改善 ≥ +0.05 15 对、恶化 ≤ −0.05 77 对、带内 15 对 |
| `synced_guangzhou` 去重 Alpha | 4,923 | Sh≥1.25 613、Double-2 0；`alphaforge_v4_runs` 0 条 |

**2) 高频 FULL 失败项（真实计数降序）**

| 失败项 | 次数 |
|---|---:|
| `LOW_ROBUST_UNIVERSE_RETURNS` | 28 |
| `LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO` | 28 |
| `LOW_ASI_JPN_SHARPE` | 13 |

**3) 已验证有效 / 无效杠杆**

| 判定 | 机制与反例 | 案例 |
|---|---|---|
| 有效 | `rsk60_crowding` × `imb5` 改用 De Morgan 对偶 `reverse(min(rank(reverse(rsk60_ci)), rank(reverse(imb5_126_ci))))` + RAM d=5：78vkRoZO Sh=2.29/Fit=1.03/M=4.02bp/JPN PASS；正向 min（LLmPY57n 1.83/0.66）JPN FAIL | EFF-76 |
| QUICK 线索 | `risk60` 单条 A1e7XjYW Sh=1.92/Fit=1.78/Margin 59.59bp/TO=3.6%，高 Margin 但尚未经 FULL 复验 | top_candidates 快照 |
| 无效 | `rsk60_offer`/`rsk60_last` 借券费翻转后单集 FULL 仍败于 Robust：npeJxnkl 1.72/1.50（Rob 1.38/1.55 FAIL）、Vkm91Xq8 1.99/1.70（Rob 1.68/1.79 FAIL）、0mNlOA9r sp0.5 1.37/1.00（JPN 0.82、Rob 1.06/1.23 FAIL） | INEFF-86 |
| 无效 | `rsk60_offer` 跨 STATISTICAL/COUNTRY/RAM/CROWDING 与 winsorize(std=2) 无救 | INEFF-94 |
| 无效 | B-30 扫描 rsk60 衰减 d3/5/10、中性化、t=0.06/0.08、tail25/sp1.25：RRlR13jb 2.46/1.10（Ladder 1.58 FAIL）、6XoXrLrY 2.61/1.18（Ladder 1.50 FAIL）；A-20 N1LRZppo PC 0.814→pwMwpPNo PC 0.7412 仍超线 | INEFF-84 |
| 无效 | risk60 市值/流动性门控 12 FULL RA_PASS=0/12 | INEFF-64 |
| 无效 | risk 单集 ATOM 截断 0.06→0.04、decay 0→3：pwxKO2ao RobSh 1.40/1.58、mLdV2ML5 1.40/1.57、1YOzVQYK 1.39/1.59（RobRet 0.0819/0.0877、0.0819/0.0881） | INEFF-62 |

**4) 配置分布观察（经验倾向，需复验）**

- 9,020 条样本中 `decay=0` 占 8,578（95.1%），其余 4=157、2=90、5=67、6=42、8=20、10=17、3=25；中性化 `SUBINDUSTRY` 5,646（62.6%）、`COUNTRY` 2,075（23.0%）、`REVERSION_AND_MOMENTUM` 790（8.8%）、`CROWDING` 489（5.4%）。
- `truncation` 0.06/0.04/0.08 = 4,339/4,228/453；`nanHandling` OFF 4,792 / ON 4,228；`testPeriod=P0Y0M` 4,364；`maxTrade=ON`、`pasteurization=ON`、`maxPosition=UNKNOWN` 均 100%。
- 经验倾向，需复验：`top_axes` 66 对中含 decay 组合 41 对、多为大幅负向（d5YlQbmv→E5NrexOJ 4.52→−0.61）；高频集中在 decay=0、SUBINDUSTRY/COUNTRY、0.04/0.06 截断，只说明历史投入偏好而非最优。
