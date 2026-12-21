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
