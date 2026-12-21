# GLB 地区研究

按当前目录中的 Universe 分开记录。QUICK 与 FULL 有独立统计；状态缺失、历史字段无法映射和跨类别表达式保留在相应证据表。

| Universe | 主库总任务 | 已完成 QUICK | 已完成 FULL | 未观测 | 跳过（黑榜/重复） |
|---|---:|---:|---:|---:|---:|
| MINVOL10M | 0 | 0 | 0 | 0 | 0 |
| MINVOL1M | 0 | 0 | 0 | 0 | 0 |
| TOP3000 | 5,354 | 1,491 | 68 | 756 | 3,039 |
| TOPDIV3000 | 42,006 | 10,047 | 651 | 8,114 | 23,190 |

## 类别目录

| Category | 当前数据集数 | 主库可解析主类别 Alpha | FULL 有检查且零记录 FAIL | Double-2 |
|---|---:|---:|---:|---:|
| [analyst](analyst.md) | 52 | 1,396 | 0 | 0 |
| [earnings](earnings.md) | 20 | 56 | 0 | 0 |
| [fundamental](fundamental.md) | 40 | 974 | 82 | 12 |
| [insiders](insiders.md) | 4 | 0 | 0 | 0 |
| [institutions](institutions.md) | 8 | 120 | 0 | 0 |
| [macro](macro.md) | 12 | 0 | 0 | 0 |
| [model](model.md) | 156 | 8,200 | 270 | 13 |
| [news](news.md) | 60 | 290 | 0 | 1 |
| [other](other.md) | 100 | 881 | 215 | 16 |
| [pv](pv.md) | 64 | 0 | 0 | 0 |
| [risk](risk.md) | 16 | 102 | 0 | 0 |
| [sentiment](sentiment.md) | 16 | 238 | 0 | 0 |
| [socialmedia](socialmedia.md) | 4 | 0 | 0 | 0 |

## 跨类别及未映射

主类别无法确定的已观测表达式 0 条。以下为表达式级类别证据，平台 Pyramid 和字段元数据推断口径分别记录。

| Category 组合 | 证据 | 观测数 |
|---|---|---:|
| fundamental+model | RESOLVED | 1,380 |
| model+other | RESOLVED | 489 |
| model+other | PLATFORM_PYRAMID | 268 |
| fundamental+model | PLATFORM_PYRAMID | 136 |
| fundamental+other | PLATFORM_PYRAMID | 112 |
| model+sentiment | RESOLVED | 109 |
| analyst+model | RESOLVED | 97 |
| fundamental+other | RESOLVED | 96 |
| analyst+other | RESOLVED | 59 |
| analyst+fundamental | RESOLVED | 37 |
| model+news | RESOLVED | 29 |
| analyst+news | RESOLVED | 22 |
| fundamental+institutions | RESOLVED | 14 |
| fundamental+news | RESOLVED | 13 |
| news+other | RESOLVED | 13 |

完整组合见[类别组合表](../../全局覆盖/类别组合.csv)。三类及以上只供复盘或降维重写。
