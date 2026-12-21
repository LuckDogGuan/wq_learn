# USA 地区研究

按当前目录中的 Universe 分开记录。QUICK 与 FULL 有独立统计；状态缺失、历史字段无法映射和跨类别表达式保留在相应证据表。

| Universe | 主库总任务 | 已完成 QUICK | 已完成 FULL | 未观测 | 跳过（黑榜/重复） |
|---|---:|---:|---:|---:|---:|
| TOP1000 | 0 | 0 | 0 | 0 | 0 |
| TOP200 | 0 | 0 | 0 | 0 | 0 |
| TOP2000 | 0 | 0 | 0 | 0 | 0 |
| TOP3000 | 32,273 | 27,055 | 4,120 | 313 | 761 |
| TOP500 | 0 | 0 | 0 | 0 | 0 |
| TOPSP500 | 0 | 0 | 0 | 0 | 0 |

## 类别目录

| Category | 当前数据集数 | 主库可解析主类别 Alpha | FULL 有检查且零记录 FAIL | Double-2 |
|---|---:|---:|---:|---:|
| [analyst](analyst.md) | 150 | 2,568 | 0 | 0 |
| [earnings](earnings.md) | 36 | 1,741 | 19 | 0 |
| [fundamental](fundamental.md) | 138 | 64 | 0 | 0 |
| [imbalance](imbalance.md) | 6 | 149 | 1 | 0 |
| [insiders](insiders.md) | 30 | 1,001 | 21 | 0 |
| [institutions](institutions.md) | 24 | 1,502 | 5 | 0 |
| [macro](macro.md) | 42 | 1,413 | 2 | 0 |
| [model](model.md) | 414 | 9,072 | 324 | 0 |
| [news](news.md) | 156 | 2,578 | 23 | 0 |
| [option](option.md) | 36 | 1,077 | 17 | 0 |
| [other](other.md) | 336 | 2,693 | 29 | 0 |
| [pv](pv.md) | 180 | 1,786 | 2 | 0 |
| [risk](risk.md) | 42 | 136 | 5 | 0 |
| [sentiment](sentiment.md) | 60 | 1,504 | 16 | 0 |
| [shortinterest](shortinterest.md) | 36 | 1,475 | 35 | 3 |
| [socialmedia](socialmedia.md) | 30 | 1,805 | 16 | 0 |

## 跨类别及未映射

主类别无法确定的已观测表达式 0 条。以下为表达式级类别证据，平台 Pyramid 和字段元数据推断口径分别记录。

| Category 组合 | 证据 | 观测数 |
|---|---|---:|
| model+pv | PLATFORM_PYRAMID | 204 |
| earnings+news | RESOLVED | 177 |
| macro+news | RESOLVED | 163 |
| institutions+news | RESOLVED | 154 |
| news+option | RESOLVED | 143 |
| news+shortinterest | RESOLVED | 143 |
| news+other | RESOLVED | 140 |
| analyst+pv | RESOLVED | 135 |
| analyst+socialmedia | RESOLVED | 132 |
| pv+socialmedia | RESOLVED | 129 |
| other+pv | RESOLVED | 125 |
| earnings+macro | RESOLVED | 116 |
| other+socialmedia | RESOLVED | 112 |
| news+pv | RESOLVED | 108 |
| insiders+news | RESOLVED | 106 |

完整组合见[类别组合表](../../全局覆盖/类别组合.csv)。三类及以上只供复盘或降维重写。
