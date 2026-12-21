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
