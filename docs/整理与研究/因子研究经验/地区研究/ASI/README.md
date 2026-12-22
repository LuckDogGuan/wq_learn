# ASI 地区研究

按当前目录中的 Universe 分开记录。QUICK 与 FULL 有独立统计；状态缺失、历史字段无法映射和跨类别表达式保留在相应证据表。

| Universe | 主库总任务 | 已完成 QUICK | 已完成 FULL | 未观测 | 跳过（黑榜/重复） |
|---|---:|---:|---:|---:|---:|
| MINVOL10M | 0 | 0 | 0 | 0 | 0 |
| MINVOL1M | 12,766 | 8,316 | 696 | 421 | 3,324 |
| TOP500 | 8 | 8 | 0 | 0 | 0 |

## 类别目录

| Category | 当前数据集数 | 主库可解析主类别 Alpha | FULL 有检查且零记录 FAIL | Double-2 |
|---|---:|---:|---:|---:|
| [analyst](analyst.md) | 39 | 3,223 | 0 | 0 |
| [broker](broker.md) | 3 | 0 | 0 | 0 |
| [earnings](earnings.md) | 3 | 0 | 0 | 0 |
| [fundamental](fundamental.md) | 33 | 672 | 6 | 4 |
| [imbalance](imbalance.md) | 3 | 167 | 22 | 11 |
| [insiders](insiders.md) | 6 | 0 | 0 | 0 |
| [institutions](institutions.md) | 6 | 280 | 0 | 0 |
| [macro](macro.md) | 3 | 0 | 0 | 0 |
| [model](model.md) | 123 | 3,795 | 3 | 7 |
| [news](news.md) | 66 | 112 | 0 | 0 |
| [other](other.md) | 81 | 120 | 0 | 0 |
| [pv](pv.md) | 57 | 128 | 0 | 0 |
| [risk](risk.md) | 12 | 335 | 0 | 0 |
| [sentiment](sentiment.md) | 21 | 112 | 0 | 0 |
| [shortinterest](shortinterest.md) | 3 | 64 | 0 | 0 |
| [socialmedia](socialmedia.md) | 15 | 0 | 0 | 0 |

## 跨类别及未映射

主类别无法确定的已观测表达式 0 条。以下为表达式级类别证据，平台 Pyramid 和字段元数据推断口径分别记录。

| Category 组合 | 证据 | 观测数 |
|---|---|---:|
| model+pv | PLATFORM_PYRAMID | 184 |
| analyst+fundamental | RESOLVED | 119 |
| analyst+pv | RESOLVED | 83 |
| analyst+risk | RESOLVED | 81 |
| analyst+imbalance | RESOLVED | 61 |
| analyst+model | RESOLVED | 47 |
| fundamental+imbalance | PLATFORM_PYRAMID | 47 |
| fundamental+risk | RESOLVED | 38 |
| fundamental+institutions | RESOLVED | 35 |
| analyst+institutions | RESOLVED | 31 |
| imbalance+risk | PLATFORM_PYRAMID | 28 |
| analyst+sentiment | RESOLVED | 25 |
| fundamental+imbalance | RESOLVED | 22 |
| analyst+news | RESOLVED | 19 |
| fundamental+pv | RESOLVED | 18 |

完整组合见[类别组合表](../../全局覆盖/类别组合.csv)。三类及以上只供复盘或降维重写。

## 历史回测与优化实证补充

> 快照与口径：证据包 [ASI.json](../../../../../.scratch/region_evidence/ASI.json)（文件写入 2026-12-22 13:24；案例正文可考至 2026-12-14）。上文原表与数字保持不变；本节为去重快照口径，FULL 失败项按「Alpha×检查项」可重复计数。

**1) 去重后历史实测规模**

| 指标 | 数值 | 口径 |
|---|---:|---|
| 全局覆盖任务 | 12,774 | MINVOL1M 12,766 + TOP500 8；QUICK 8,324 / FULL 696 / 未观测 421 / 跳过 3,324 |
| 类别可解析 Alpha | 9,020 | 11 个有观测类别去重合计（Sh≥0.80 1,405、Sh≥1.25 820、Double-2 24）；原表合计 9,008，差异来自 fundamental、imbalance 时点口径 |
| 台账 EFF / INEFF | 25 / 33 | `optimization_ledger` 去重案例，见 [OPTIMIZATION_LEDGER.json](../../../../agents/OPTIMIZATION_LEDGER.json) |
| 单轴父子对照 | 107 对 | 改善 ≥ +0.05 共 15 对，恶化 ≤ −0.05 共 77 对，带内 15 对 |
| `synced_guangzhou` 去重 Alpha | 4,923 | `screen_*.csv` 去重；Sh≥1.25 613、Double-2 0；`alphaforge_v4_runs` 0 条 |

**2) 高频 FULL 失败项（真实计数降序）**

| 排名 | 失败项 | 次数 | 排名 | 失败项 | 次数 |
|---:|---|---:|---:|---|---:|
| 1 | `LOW_ASI_JPN_SHARPE` | 543 | 6 | `LOW_2Y_SHARPE` | 143 |
| 2 | `LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO` | 539 | 7 | `LOW_SUB_UNIVERSE_SHARPE` | 50 |
| 3 | `LOW_ROBUST_UNIVERSE_RETURNS` | 506 | 8 | `IS_LADDER_SHARPE` | 49 |
| 4 | `LOW_FITNESS` | 193 | 9 | `CONCENTRATED_WEIGHT` | 9 |
| 5 | `LOW_SHARPE` | 189 | | | |

**3) 已验证有效 / 无效杠杆（已剥离运维事件）**

| 判定 | 机制与反例 | 案例 |
|---|---|---|
| 有效 | 60d/120d 长周期预测（`multifactor_return_pred`、`global_seasonal_model`）：低换手 3.7%–7.9% + 高 Margin 16–38bp，优于 5d/30d 高换手图谱 | EFF-12、EFF-13 |
| 有效 | 延长线性衰减（10d→15d/22d）+ `tail(0.25,0.75,0.5)`：同向抬升 JPN、RobSh、RobRet、2Y、Fitness | EFF-14、EFF-15 |
| 有效 | 流动性门控 `if_else(rank(adv20)>0.25~0.38, x, 0.26~0.27)`；[0,1] 值域 false 分支必须填 0.5 而非 0 | EFF-17、EFF-19、EFF-20 |
| 有效 | 跨集 `min(rank,rank)` 融合与 De Morgan 对偶：同步压 PC 并破日本子池 | EFF-61、EFF-76 |
| 无效 | 把 ASI QUICK 的 `fails=[]` 当 0-FAIL：QUICK 不跑 JPN/Robust，FULL 仍全员失败 | INEFF-09、INEFF-11、INEFF-25 |
| 无效 | 纯 COUNTRY 无流动性门控难独过 Robust≥90%；false=0.5 高 JPN 不等于 Robust 修复 | INEFF-12、INEFF-14、INEFF-15 |
| 无效 | 单支门控外推双支/异质底物；底物未过 JPN 时门控无效，且禁止与 decay/窗口改动混为单轴 | INEFF-17、INEFF-18、INEFF-20、INEFF-27 |
| 无效 | 单集 ATOM 拥挤或 FULL 塌缩：纯 imb5 PC 0.781–0.819；`price_signal_dl` 与 `model307` 塌缩 | INEFF-25、INEFF-59、INEFF-64 |

**4) 配置分布观察（经验倾向，需复验）**

- 9,020 条样本：`decay=0` 8,578（95.1%；`decay` 共 8,996 条），4=157、2=90、5=67、6=42、8=20、10=17、3=25；中性化 `SUBINDUSTRY` 5,646（62.6%）、`COUNTRY` 2,075（23.0%）、`REVERSION_AND_MOMENTUM` 790（8.8%）、`CROWDING` 489（5.4%），其余 19 条。
- `truncation` 0.06 占 4,339（48.1%）、0.04 占 4,228（46.9%）、0.08 占 453（5.0%）；`nanHandling` OFF 4,792 / ON 4,228；`testPeriod=P0Y0M` 4,364（48.4%）；`maxTrade=ON`、`pasteurization=ON`、`maxPosition=UNKNOWN` 均 100%。
- 经验倾向，需复验：`top_axes` 列出的 66 对中 `decay` 单轴 21 对居首、含 decay 组合 41 对，多呈大幅负向（`d5YlQbmv→E5NrexOJ` Sh 4.52→−0.61）；`SUBINDUSTRY→COUNTRY` 3 对未见稳定增益。频次只反映历史投入，不代表最优配置。
