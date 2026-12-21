# EUR 地区研究

按当前目录中的 Universe 分开记录。QUICK 与 FULL 有独立统计；状态缺失、历史字段无法映射和跨类别表达式保留在相应证据表。

| Universe | 主库总任务 | 已完成 QUICK | 已完成 FULL | 未观测 | 跳过（黑榜/重复） |
|---|---:|---:|---:|---:|---:|
| TOP1200 | 38,383 | 13,456 | 3,121 | 3,189 | 18,233 |
| TOP2500 | 13,123 | 10,364 | 1,891 | 663 | 101 |
| TOP400 | 0 | 0 | 0 | 0 | 0 |
| TOP800 | 8 | 0 | 8 | 0 | 0 |
| TOPCS1600 | 0 | 0 | 0 | 0 | 0 |

## 类别目录

| Category | 当前数据集数 | 主库可解析主类别 Alpha | FULL 有检查且零记录 FAIL | Double-2 |
|---|---:|---:|---:|---:|
| [analyst](analyst.md) | 80 | 867 | 0 | 0 |
| [earnings](earnings.md) | 10 | 1,359 | 16 | 0 |
| [fundamental](fundamental.md) | 65 | 336 | 0 | 5 |
| [imbalance](imbalance.md) | 5 | 1,120 | 150 | 0 |
| [insiders](insiders.md) | 15 | 186 | 15 | 0 |
| [institutions](institutions.md) | 10 | 245 | 0 | 0 |
| [macro](macro.md) | 10 | 1,466 | 7 | 0 |
| [model](model.md) | 230 | 8,791 | 158 | 49 |
| [news](news.md) | 100 | 2,030 | 23 | 0 |
| [other](other.md) | 180 | 1,666 | 35 | 0 |
| [pv](pv.md) | 100 | 448 | 0 | 0 |
| [risk](risk.md) | 25 | 1 | 1 | 0 |
| [sentiment](sentiment.md) | 25 | 2,760 | 8 | 0 |
| [socialmedia](socialmedia.md) | 10 | 143 | 6 | 0 |

## 跨类别及未映射

主类别无法确定的已观测表达式 2,360 条。以下为表达式级类别证据，平台 Pyramid 和字段元数据推断口径分别记录。

| Category 组合 | 证据 | 观测数 |
|---|---|---:|
| model+pv | PLATFORM_PYRAMID | 628 |
| model+sentiment | RESOLVED | 290 |
| model+socialmedia | RESOLVED | 284 |
| institutions+model | RESOLVED | 281 |
| model+news | RESOLVED | 252 |
| macro+model | RESOLVED | 231 |
| earnings+model | RESOLVED | 197 |
| imbalance+model | RESOLVED | 168 |
| insiders+model | RESOLVED | 168 |
| model+socialmedia | PARTIAL | 152 |
| other+pv | PLATFORM_PYRAMID | 151 |
| earnings+imbalance+institutions | PLATFORM_PYRAMID | 137 |
| institutions+model | PARTIAL | 136 |
| earnings+model | PLATFORM_PYRAMID | 132 |
| earnings+imbalance+pv | PLATFORM_PYRAMID | 120 |

完整组合见[类别组合表](../../全局覆盖/类别组合.csv)。三类及以上只供复盘或降维重写。
