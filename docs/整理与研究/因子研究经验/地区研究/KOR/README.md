# KOR 地区研究

按当前目录中的 Universe 分开记录。QUICK 与 FULL 有独立统计；状态缺失、历史字段无法映射和跨类别表达式保留在相应证据表。

| Universe | 主库总任务 | 已完成 QUICK | 已完成 FULL | 未观测 | 跳过（黑榜/重复） |
|---|---:|---:|---:|---:|---:|
| TOP600 | 1,064 | 832 | 98 | 112 | 22 |

## 类别目录

| Category | 当前数据集数 | 主库可解析主类别 Alpha | FULL 有检查且零记录 FAIL | Double-2 |
|---|---:|---:|---:|---:|
| [analyst](analyst.md) | 17 | 0 | 0 | 0 |
| [earnings](earnings.md) | 1 | 0 | 0 | 0 |
| [fundamental](fundamental.md) | 17 | 72 | 0 | 0 |
| [imbalance](imbalance.md) | 1 | 0 | 0 | 0 |
| [insiders](insiders.md) | 2 | 0 | 0 | 0 |
| [institutions](institutions.md) | 2 | 0 | 0 | 0 |
| [macro](macro.md) | 2 | 0 | 0 | 0 |
| [model](model.md) | 57 | 798 | 0 | 0 |
| [news](news.md) | 24 | 0 | 0 | 0 |
| [other](other.md) | 26 | 60 | 0 | 0 |
| [pv](pv.md) | 18 | 0 | 0 | 0 |
| [risk](risk.md) | 7 | 0 | 0 | 0 |
| [sentiment](sentiment.md) | 6 | 0 | 0 | 0 |
| [shortinterest](shortinterest.md) | 3 | 0 | 0 | 0 |
| [socialmedia](socialmedia.md) | 2 | 0 | 0 | 0 |

## 跨类别及未映射

主类别无法确定的已观测表达式 0 条。以下为表达式级类别证据，平台 Pyramid 和字段元数据推断口径分别记录。

| Category 组合 | 证据 | 观测数 |
|---|---|---:|

完整组合见[类别组合表](../../全局覆盖/类别组合.csv)。三类及以上只供复盘或降维重写。

该区真实个案、正反方向和门槛变化的进一步证据见[小区与低覆盖类别复盘](../../对话审计/小区与低覆盖类别复盘.md)。

## 历史回测与优化实证补充

- **去重后历史实测规模**：快照口径为 `data/synced_guangzhou/screen_*.csv` 去重 Alpha，合并 `全局覆盖/*.csv`、`OPTIMIZATION_LEDGER.json`、`data/alphaforge_v4_runs/*.jsonl`；本区共 **930** 条唯一实测（QUICK 832 / FULL 98，Universe 均为 TOP600），`Sh ≥ 0.80` 36 条、`Sh ≥ 1.25` 0 条、Double-2 0 条，alphaforge 额外运行 0 条。上表主库总任务 1,064 属任务口径，与 930 条去重表达式口径不同；以上均为历史快照指标，不作为现行终检结论。
- **高频 FULL 失败项（真实计数，分母 98）**：`LOW_SHARPE` 98、`LOW_2Y_SHARPE` 85、`LOW_FITNESS` 85、`LOW_SUB_UNIVERSE_SHARPE` 51、`CONCENTRATED_WEIGHT` 29、`LOW_TURNOVER` 13。
- **台账 EFF/INEFF 杠杆**：EFF 0 条、INEFF 1 条（`INEFF-34`，联合 EUR/TOP2500/model77 与 KOR/TOP600/model138）：KOR 侧 `KOR_M138_QUALITY_FREE` 56 条免额 QUICK 初筛仅 1/56 ≥ 0.80（maxSh=0.81、21.83bp，无 ≥1.25），据此早停下线；该杠杆为免额 QUICK 初筛后的早停止损，非正向 EFF。其余暂无受控台账归因，待单轴实测补充（单轴配对样本 0 组）。
- **配置分布观察（经验倾向，需复验）**：全量 930 条均 `decay=0`、`truncation=0.04`、`maxTrade=ON`、`nanHandling=ON`、`pasteurization=ON`，`maxPosition`/`testPeriod` 未记录（UNKNOWN）；中性化 `SUBINDUSTRY` 470、`INDUSTRY` 260、`REVERSION_AND_MOMENTUM` 200。属历史探索集中倾向，非最优配置证据，需单轴复验。
- **类别分布**：`model` 798（QUICK 760 / FULL 38）、`fundamental` 72（全 QUICK）、`other` 60（全 FULL）；`Sh ≥ 0.80` 36 条全部来自 `model`。
