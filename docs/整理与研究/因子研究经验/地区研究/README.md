# 地区 × Category 研究索引

基于广州主台账、隔离库、旧服务器库和 Route 8 回执。历史 Alpha 覆盖以广州数据为准。平台目录在本次收窄前已查取得到，用于当前可见数据集的对照。

- [覆盖统计与机器可读表](../全局覆盖/README.md)
- [跨地区成败经验和反例](../成败经验与反例库.md)
- [新骨架及 Idea](../全新骨架与Idea库.md)
- [待验证实验](../待验证实验清单.md)

| Region | 当前目录 Universe | Category 文件 | 主库已观测 |
|---|---|---:|---:|
| [ALL](ALL/README.md) | LARGE, MEDIUM, SMALL | 14 | 0 |
| [AMR](AMR/README.md) | TOP600 | 16 | 24 |
| [ASI](ASI/README.md) | MINVOL10M, MINVOL1M, TOP500 | 16 | 9,020 |
| [CHN](CHN/README.md) | TOP2000U | 12 | 90 |
| [DEU](DEU/README.md) | TOP500 | 16 | 425 |
| [EUR](EUR/README.md) | TOP1200, TOP2500, TOP400, TOP800, TOPCS1600 | 14 | 28,281 |
| [GBR](GBR/README.md) | TOP700 | 16 | 4,623 |
| [GLB](GLB/README.md) | MINVOL10M, MINVOL1M, TOP3000, TOPDIV3000 | 13 | 12,257 |
| [HKG](HKG/README.md) | TOP500, TOP800 | 15 | 69 |
| [IND](IND/README.md) | TOP500 | 15 | 960 |
| [KOR](KOR/README.md) | TOP600 | 15 | 930 |
| [USA](USA/README.md) | TOP1000, TOP200, TOP2000, TOP3000, TOP500, TOPSP500 | 16 | 30,573 |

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
