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
