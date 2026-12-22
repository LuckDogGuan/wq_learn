# IND 地区研究

按当前目录中的 Universe 分开记录。QUICK 与 FULL 有独立统计；状态缺失、历史字段无法映射和跨类别表达式保留在相应证据表。

| Universe | 主库总任务 | 已完成 QUICK | 已完成 FULL | 未观测 | 跳过（黑榜/重复） |
|---|---:|---:|---:|---:|---:|
| TOP500 | 9,993 | 929 | 36 | 36 | 8,992 |

## 类别目录

| Category | 当前数据集数 | 主库可解析主类别 Alpha | FULL 有检查且零记录 FAIL | Double-2 |
|---|---:|---:|---:|---:|
| [analyst](analyst.md) | 13 | 128 | 0 | 0 |
| [earnings](earnings.md) | 3 | 64 | 0 | 0 |
| [fundamental](fundamental.md) | 12 | 224 | 0 | 0 |
| [imbalance](imbalance.md) | 1 | 85 | 0 | 0 |
| [insiders](insiders.md) | 2 | 0 | 0 | 0 |
| [institutions](institutions.md) | 1 | 64 | 0 | 0 |
| [macro](macro.md) | 1 | 0 | 0 | 0 |
| [model](model.md) | 42 | 0 | 0 | 0 |
| [news](news.md) | 22 | 56 | 0 | 0 |
| [option](option.md) | 2 | 0 | 0 | 0 |
| [other](other.md) | 20 | 27 | 0 | 0 |
| [pv](pv.md) | 13 | 56 | 0 | 0 |
| [risk](risk.md) | 4 | 64 | 0 | 0 |
| [sentiment](sentiment.md) | 4 | 128 | 0 | 0 |
| [shortinterest](shortinterest.md) | 1 | 64 | 0 | 0 |

## 跨类别及未映射

主类别无法确定的已观测表达式 0 条。以下为表达式级类别证据，平台 Pyramid 和字段元数据推断口径分别记录。

| Category 组合 | 证据 | 观测数 |
|---|---|---:|
| fundamental+imbalance | RESOLVED | 10 |
| earnings+fundamental | RESOLVED | 8 |
| fundamental+shortinterest | RESOLVED | 8 |
| analyst+fundamental | RESOLVED | 6 |
| fundamental+news | RESOLVED | 6 |
| fundamental+sentiment | RESOLVED | 6 |
| analyst+sentiment | RESOLVED | 5 |
| fundamental+institutions | RESOLVED | 5 |
| fundamental+risk | RESOLVED | 5 |
| analyst+imbalance | RESOLVED | 4 |
| analyst+institutions | RESOLVED | 4 |
| analyst+risk | RESOLVED | 4 |
| fundamental+pv | RESOLVED | 4 |
| imbalance+news | RESOLVED | 4 |
| imbalance+sentiment | RESOLVED | 4 |

完整组合见[类别组合表](../../全局覆盖/类别组合.csv)。三类及以上只供复盘或降维重写。

该区真实个案、正反方向和门槛变化的进一步证据见[小区与低覆盖类别复盘](../../对话审计/小区与低覆盖类别复盘.md)。

## 历史回测与优化实证补充

> 口径与时间边界：取自历史回测证据包（全局覆盖 CSV、`OPTIMIZATION_LEDGER.json`、`synced_guangzhou/screen_*.csv`、`alphaforge_v4_runs/*.jsonl`）。包内无起止日期，时间边界为**截至快照时点 2026-12-22 13:24:39 的历史累计**，不可细分区间；QUICK 与 FULL 独立统计，960 条为可解析类别记录、跨类别表达式可重复计数，未做全局表达式去重。

### 1) 去重后的历史实测规模（口径混合，不可相加）

- 全局覆盖（主库任务级，TOP500）：总任务 9,993；已完成 QUICK 929 / FULL 36；未观测 36；跳过（黑榜/重复）8,992。
- 证据包可解析主类别 Alpha：960（QUICK 929 + FULL 31）；与全局覆盖 FULL 36 差 5 条未归属类别，待核。
- 优化台账 EFF / INEFF：0 / 0（无受控归因条目）。
- 单轴父子对照：4 组；改善 ≥ +0.05 为 0 组，恶化 ≤ -0.05 为 1 组；轴分布 decay 2、simulationMode 1、truncation 1；证据包未落盘对照样例。
- `synced_guangzhou` 去重 Alpha：27（包内唯一按 Alpha 去重口径；Sh ≥ 1.25 为 0、Double-2 为 0）；AlphaForge runs 0。

### 2) 高频 FULL 失败项分布（31 条 FULL，合计 151 次失败检查，单条可命中多项）

| 失败项 | 次数 | 占 FULL |
|---|---:|---:|
| LOW_ROBUST_UNIVERSE_SHARPE | 29 | 93.5% |
| LOW_2Y_SHARPE | 27 | 87.1% |
| LOW_FITNESS | 27 | 87.1% |
| LOW_SHARPE | 27 | 87.1% |
| CONCENTRATED_WEIGHT | 24 | 77.4% |
| LOW_SUB_UNIVERSE_SHARPE | 17 | 54.8% |

- 失败全部来自 [other](other.md)（147 次 / 27 条 FULL）与 [imbalance](imbalance.md)（4 次 / 4 条 FULL）；其余 9 个可解析类别 FULL 为 0，`insiders`、`macro`、`model`、`option` 无解析记录。

### 3) 已验证有效 / 无效杠杆

- 有效杠杆：无（台账 EFF 0）。
- 无效 / 负向：1 组单轴对照恶化 ≤ -0.05（轴与表达式未落盘），另 3 组落在 ±0.05 内，不构成有效结论。
- 结论：**暂无受控台账归因，待单轴实测补充**。

### 4) 配置分布观察（经验倾向，需复验）（分母 960 条可解析记录）

- 单点 100%：neutralization=SUBINDUSTRY 960、pasteurization=ON 960、maxPosition=UNKNOWN 960；无对照，不可视为最优。
- decay：0 为 958、5 为 1、10 为 1，衰减维度基本未探索。
- truncation：0.06 为 932、0.04 为 28，高度集中。
- maxTrade / nanHandling / testPeriod：ON 933 / OFF 933 / P0Y0M 933 与 OFF 27 / ON 27 / UNKNOWN 27 三组同数出现，疑同批旧记录，彼此共线不可单独归因。
- 上述分布主要反映模板默认与批量跑批惯性，属「经验倾向，需复验」；`decay=0`、`SUBINDUSTRY`、`truncation=0.06` 需补单轴对照。
