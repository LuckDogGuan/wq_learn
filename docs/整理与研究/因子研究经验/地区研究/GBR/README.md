# GBR 地区研究

按当前目录中的 Universe 分开记录。QUICK 与 FULL 有独立统计；状态缺失、历史字段无法映射和跨类别表达式保留在相应证据表。

| Universe | 主库总任务 | 已完成 QUICK | 已完成 FULL | 未观测 | 跳过（黑榜/重复） |
|---|---:|---:|---:|---:|---:|
| TOP700 | 6,629 | 4,520 | 103 | 32 | 1,974 |

## 类别目录

| Category | 当前数据集数 | 主库可解析主类别 Alpha | FULL 有检查且零记录 FAIL | Double-2 |
|---|---:|---:|---:|---:|
| [analyst](analyst.md) | 19 | 233 | 0 | 0 |
| [earnings](earnings.md) | 2 | 0 | 0 | 0 |
| [fundamental](fundamental.md) | 12 | 0 | 0 | 0 |
| [imbalance](imbalance.md) | 1 | 16 | 16 | 0 |
| [insiders](insiders.md) | 3 | 17 | 0 | 0 |
| [institutions](institutions.md) | 5 | 531 | 3 | 0 |
| [macro](macro.md) | 1 | 0 | 0 | 0 |
| [model](model.md) | 46 | 142 | 0 | 0 |
| [news](news.md) | 18 | 176 | 0 | 0 |
| [option](option.md) | 1 | 0 | 0 | 0 |
| [other](other.md) | 41 | 88 | 0 | 0 |
| [pv](pv.md) | 16 | 3,348 | 3 | 0 |
| [risk](risk.md) | 5 | 0 | 0 | 0 |
| [sentiment](sentiment.md) | 3 | 0 | 0 | 0 |
| [shortinterest](shortinterest.md) | 1 | 64 | 0 | 0 |
| [socialmedia](socialmedia.md) | 3 | 0 | 0 | 0 |

## 跨类别及未映射

主类别无法确定的已观测表达式 0 条。以下为表达式级类别证据，平台 Pyramid 和字段元数据推断口径分别记录。

| Category 组合 | 证据 | 观测数 |
|---|---|---:|
| institutions+pv | RESOLVED | 342 |
| model+pv | RESOLVED | 237 |
| news+pv | RESOLVED | 114 |
| analyst+pv | RESOLVED | 78 |
| insiders+pv | RESOLVED | 78 |
| other+pv | RESOLVED | 77 |
| institutions+model | RESOLVED | 66 |
| pv+shortinterest | RESOLVED | 43 |
| institutions+news | RESOLVED | 33 |
| analyst+institutions | RESOLVED | 22 |
| institutions+shortinterest | RESOLVED | 22 |
| insiders+institutions | RESOLVED | 12 |
| institutions+other | RESOLVED | 11 |
| earnings+imbalance | PLATFORM_PYRAMID | 6 |
| analyst+insiders | RESOLVED | 4 |

完整组合见[类别组合表](../../全局覆盖/类别组合.csv)。三类及以上只供复盘或降维重写。

该区真实个案、正反方向和门槛变化的进一步证据见[小区与低覆盖类别复盘](../../对话审计/小区与低覆盖类别复盘.md)。

## 历史回测与优化实证补充

- 口径与时间边界：本节来自聚合历史证据包（`全局覆盖` CSV、优化台账、`synced_guangzhou` 去重筛选、`alphaforge` 运行记录），统一快照时间未标注，唯一时间戳 `EFF-56` 为 2026-12-08 16:45 CST；**历史指标仅作线索，不等同现行终检**，提交前须重跑平台检查与相关性。分项同口径见 [other](other.md)、[imbalance](imbalance.md)、[institutions](institutions.md)、[analyst](analyst.md)、[pv](pv.md)；既有跨类复盘见[小区与低覆盖类别复盘](../../对话审计/小区与低覆盖类别复盘.md)。

### 1. 去重后的历史实测规模

| 证据口径 | 规模 | 口径说明 |
|---|---:|---|
| 全局覆盖主库可解析 Alpha | 4,623 | 主库已解析类目合计，与设置分布总量 4,623 一致；QUICK 4,520 / FULL 103 |
| FULL 失败明细 | 73 | 证据包仅 `other` 有失败项计数；其余类目 FULL：imbalance 18、analyst 4、institutions 3、pv 3、earnings 2，`top_full_failures` 为空，属未归因或零记录 FAIL，不代表通过 |
| 优化台账 EFF / INEFF | 1 / 1 | `EFF-56`（GBR 双塔融合与中性化对照）、`INEFF-57`（GBR+EUR 联合条目，GBR 侧 20 条 FULL 严格口径 0/20） |
| 单轴父子对照 | 6 组 | 恶化 ≤ -0.05：5 组；改善 ≥ +0.05：0 组；轴分布 decay 4、simulationMode 2 |
| `synced_guangzhou` 去重 Alpha | 609 | Sh≥1.25：38；Double-2：0；`alphaforge` 运行 0 |

### 2. 高频 FULL 失败项分布（按真实计数排序）

| 失败项 | 计数 | 归属 |
|---|---:|---|
| `LOW_2Y_SHARPE` | 73 | `other`（并列第 1） |
| `LOW_FITNESS` | 73 | `other`（并列第 1） |
| `LOW_SHARPE` | 73 | `other`（并列第 1） |
| `LOW_SUB_UNIVERSE_SHARPE` | 32 | `other`（占 73 条 FULL 的 32/73） |

### 3. 已验证有效/无效杠杆

| 编号 / 样本 | 落点 | 受控结论 |
|---|---|---|
| `EFF-56` | imbalance × earnings | GBR/TOP700 以 `2rG8ZR8Z`（imbalance5）为锚，`imbalance5 × earnings_sent_matrix` + RAM（`leEzlaze`）Sh=1.67/Fit=1.07/Lad=1.57–1.58；较单集 imb5 最佳 `P0xl3jaE`（2Y=0.80）提升 +0.77，距 Ladder 仅差 0.01，建议单轴微调 decay∈{2,3,5,6}、trunc∈{0.05,0.08} 与小权重 tail/sector |
| `INEFF-57` | imbalance × others | GBR 20 条 FULL（锚 `2rG8ZR8Z`，单集 imb5 12 条 + 叠加组）严格口径 `RA_PASS=0/20`；单集最高 `P0xl3jaE` Sh=1.59/Fit=1.14，叠加未转化为通过；证据包文本截断，明细待核原台账 |
| 单轴 `3q1gqM7g→2r9ZOGlY` | institutions 历史表 | `simulationMode` 单轴：Sh 1.66 → 1.47（Δ-0.19），负向 |
| 单轴 `wp3Xpnal→1YOmXEEM` / `Wj3XeV1Q` | institutions / analyst 历史表（1YOmXEEM） | `decay` 单轴：Sh 1.60 → 1.32（Δ-0.28）、1.60 → 1.17（Δ-0.43），负向 |

- 汇总：单轴 6 组中 5 组恶化、0 组改善（单轴样本落点按类目页历史表收录标注，父本类别未在证据包标注）；有效方向仅 `EFF-56` 一例且未过线，任何有效结论均需新单轴对照复验。

### 4. 配置分布观察（经验倾向，需复验）

| 维度 | 历史分布（n=4,623） | 经验倾向，需复验 |
|---|---|---|
| 中性化 | SUBINDUSTRY 4,605；RAM 10；CROWDING 4；FAST / INDUSTRY / SECTOR / SLOW_AND_FAST 各 1 | 历史几乎单押 SUBINDUSTRY；`EFF-56` 双塔在 RAM 下得 Sh=1.67 仅单点，须做 RAM vs SUBINDUSTRY 单轴复验 |
| Decay | 0: 4,598；4: 20；5: 3；10: 2 | 历史以 0 为主；`EFF-56` 建议 decay∈{2,3,5,6}，但现有单轴 decay 样本均为负向 |
| Truncation | 0.06: 4,549；0.04: 73；0.08: 1 | 0.06 为事实标准；0.04 的 73 条与 `other` 73 条 FULL、maxTrade OFF 73、nanHandling ON 73、testPeriod UNKNOWN 73 计数完全重合，疑似同批旧配置，非因果；pasteurization 全 ON |
| Universe | TOP700 4,623 | 证据全部落在 TOP700，迁移其他 Universe 未经实测 |
