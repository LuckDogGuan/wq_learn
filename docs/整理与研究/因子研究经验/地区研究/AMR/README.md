# AMR 地区研究

按当前目录中的 Universe 分开记录。QUICK 与 FULL 有独立统计；状态缺失、历史字段无法映射和跨类别表达式保留在相应证据表。

| Universe | 主库总任务 | 已完成 QUICK | 已完成 FULL | 未观测 | 跳过（黑榜/重复） |
|---|---:|---:|---:|---:|---:|
| TOP600 | 32 | 0 | 24 | 8 | 0 |

## 类别目录

| Category | 当前数据集数 | 主库可解析主类别 Alpha | FULL 有检查且零记录 FAIL | Double-2 |
|---|---:|---:|---:|---:|
| [analyst](analyst.md) | 18 | 0 | 0 | 0 |
| [earnings](earnings.md) | 6 | 0 | 0 | 0 |
| [fundamental](fundamental.md) | 18 | 0 | 0 | 0 |
| [imbalance](imbalance.md) | 1 | 0 | 0 | 0 |
| [insiders](insiders.md) | 2 | 0 | 0 | 0 |
| [institutions](institutions.md) | 2 | 0 | 0 | 0 |
| [macro](macro.md) | 1 | 0 | 0 | 0 |
| [model](model.md) | 61 | 24 | 0 | 0 |
| [news](news.md) | 28 | 0 | 0 | 0 |
| [option](option.md) | 3 | 0 | 0 | 0 |
| [other](other.md) | 28 | 0 | 0 | 0 |
| [pv](pv.md) | 19 | 0 | 0 | 0 |
| [risk](risk.md) | 7 | 0 | 0 | 0 |
| [sentiment](sentiment.md) | 6 | 0 | 0 | 0 |
| [shortinterest](shortinterest.md) | 2 | 0 | 0 | 0 |
| [socialmedia](socialmedia.md) | 1 | 0 | 0 | 0 |

## 跨类别及未映射

主类别无法确定的已观测表达式 0 条。以下为表达式级类别证据，平台 Pyramid 和字段元数据推断口径分别记录。

| Category 组合 | 证据 | 观测数 |
|---|---|---:|

完整组合见[类别组合表](../../全局覆盖/类别组合.csv)。三类及以上只供复盘或降维重写。

该区真实个案、正反方向和门槛变化的进一步证据见[小区与低覆盖类别复盘](../../对话审计/小区与低覆盖类别复盘.md)。

## 历史回测与优化实证补充

- **去重后历史实测规模**：快照口径为 `data/synced_guangzhou/screen_*.csv` 去重 Alpha，合并 `全局覆盖/*.csv`、`OPTIMIZATION_LEDGER.json`、`data/alphaforge_v4_runs/*.jsonl`；本区共 **24** 条唯一实测（QUICK 0 / FULL 24，Universe 均为 TOP600），`Sh ≥ 0.80` 0 条、`Sh ≥ 1.25` 0 条、Double-2 0 条，alphaforge 额外运行 0 条。与上表「已完成 FULL 24」口径一致，主库总任务 32 含 8 条未观测；以上均为历史快照指标，不作为现行终检结论。
- **高频 FULL 失败项（真实计数，分母 24）**：`LOW_2Y_SHARPE` 24、`LOW_FITNESS` 24、`LOW_SHARPE` 24、`LOW_SUB_UNIVERSE_SHARPE` 13。
- **台账 EFF/INEFF 杠杆**：本区 EFF 0 条、INEFF 0 条；暂无受控台账归因，待单轴实测补充（单轴配对样本 0 组）。
- **配置分布观察（经验倾向，需复验）**：全量 24 条均 `decay=0`、`truncation=0.04`、`maxTrade=OFF`、`nanHandling=ON`、`pasteurization=ON`，`maxPosition`/`testPeriod` 未记录（UNKNOWN）；中性化全部为 `SUBINDUSTRY` 24。样本量小且单配置集中，非最优配置证据，需单轴复验。
- **类别分布**：仅 `model` 24 条，其余类别历史实测 0 条。
