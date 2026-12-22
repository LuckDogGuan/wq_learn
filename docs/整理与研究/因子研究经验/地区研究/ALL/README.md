# ALL 地区研究

按当前目录中的 Universe 分开记录。QUICK 与 FULL 有独立统计；状态缺失、历史字段无法映射和跨类别表达式保留在相应证据表。

| Universe | 主库总任务 | 已完成 QUICK | 已完成 FULL | 未观测 | 跳过（黑榜/重复） |
|---|---:|---:|---:|---:|---:|
| LARGE | 0 | 0 | 0 | 0 | 0 |
| MEDIUM | 0 | 0 | 0 | 0 | 0 |
| SMALL | 0 | 0 | 0 | 0 | 0 |

## 类别目录

| Category | 当前数据集数 | 主库可解析主类别 Alpha | FULL 有检查且零记录 FAIL | Double-2 |
|---|---:|---:|---:|---:|
| [analyst](analyst.md) | 27 | 0 | 0 | 0 |
| [earnings](earnings.md) | 9 | 0 | 0 | 0 |
| [fundamental](fundamental.md) | 21 | 0 | 0 | 0 |
| [imbalance](imbalance.md) | 3 | 0 | 0 | 0 |
| [insiders](insiders.md) | 3 | 0 | 0 | 0 |
| [institutions](institutions.md) | 9 | 0 | 0 | 0 |
| [macro](macro.md) | 3 | 0 | 0 | 0 |
| [model](model.md) | 114 | 0 | 0 | 0 |
| [news](news.md) | 51 | 0 | 0 | 0 |
| [other](other.md) | 105 | 0 | 0 | 0 |
| [pv](pv.md) | 45 | 0 | 0 | 0 |
| [risk](risk.md) | 6 | 0 | 0 | 0 |
| [sentiment](sentiment.md) | 18 | 0 | 0 | 0 |
| [socialmedia](socialmedia.md) | 3 | 0 | 0 | 0 |

## 跨类别及未映射

主类别无法确定的已观测表达式 0 条。以下为表达式级类别证据，平台 Pyramid 和字段元数据推断口径分别记录。

| Category 组合 | 证据 | 观测数 |
|---|---|---:|

完整组合见[类别组合表](../../全局覆盖/类别组合.csv)。三类及以上只供复盘或降维重写。

## 历史回测与优化实证汇总（非 CHN）

> 数据源：`.scratch/region_evidence/ALL_OVERVIEW.json`（历史快照）。`CHN` 按项目政策永久排除，不计入本汇总。历史快照仅用于复盘与选题参考，不替代当前 gate 检查。

| Region | Category | EFF 案例 | INEFF 案例 | 单轴配对 | FULL 失败事件 | 去重已同步 Alpha |
|---|---:|---:|---:|---:|---:|---:|
| EUR | 15 | 37 | 40 | 1,251 | 12,472 | 27,411 |
| USA | 16 | 21 | 28 | 263 | 12,276 | 19,118 |
| GLB | 9 | 23 | 21 | 643 | 727 | 3,730 |
| ASI | 11 | 25 | 33 | 107 | 2,221 | 4,923 |
| GBR | 10 | 1 | 1 | 6 | 251 | 609 |
| IND | 11 | 0 | 0 | 4 | 151 | 27 |
| DEU | 4 | 0 | 0 | 0 | 1,476 | 425 |
| KOR | 3 | 0 | 1 | 0 | 361 | 930 |
| HKG | 1 | 0 | 0 | 0 | 299 | 69 |
| AMR | 1 | 0 | 0 | 0 | 85 | 24 |
| **合计** | **81** | **107** | **124** | **2,274** | **30,319** | **57,266** |

- 口径：Category 为已观测类别数；EFF/INEFF 为有效/无效案例；单轴配对、FULL 失败事件、去重已同步 Alpha 均按地区累计。
- 覆盖集中在 EUR / USA / ASI / GLB；DEU、KOR、HKG、AMR 以 FULL 失败证据为主且无 EFF 案例，IND 仅有 4 个单轴配对。
- `alphaforge_runs`：仅 GLB 为 1，其余地区为 0。
- 引用本表时须与各地区 README 及最新 gate 检查（数据可用性、相关性、提交前检查）结果交叉核对。
