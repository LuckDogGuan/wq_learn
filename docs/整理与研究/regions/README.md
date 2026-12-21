# D1 地区研究目录（当前入口）

2026-12-18 合并至 [因子研究经验 · 地区×类别](../因子研究经验/地区研究/README.md)。该目录按每个当前 Region、Universe 和实际 Category 展示广州有效因子观测、失败项、骨架、字段和待验证研究方向。平台当前可见坐标为 29 个 D1 EQUITY 组合（26 个实际地区座标及 ALL 合成坐标的 3 个 Universe）。

- [研究全局状态与盲区](../因子研究经验/README.md)
- [当前数据集目录与字段证据](../因子研究经验/数据目录/README.md)
- [历史有效回测统计](../因子研究经验/全局覆盖/README.md)
- [地区间可复用经验与反例](../因子研究经验/成败经验与反例库.md)
- [研究骨架及可执行实验清单](../因子研究经验/待验证实验清单.md)

## 地区历史证据入口

| 地区 | 当前分类研究 | 历史档案（含原始时间、样例、策略日志） |
|---|---|---|
| USA | [USA](../因子研究经验/地区研究/USA/README.md) | [USA/TOP3000](USA_TOP3000_D1.md) |
| EUR | [EUR](../因子研究经验/地区研究/EUR/README.md) | [EUR/TOP2500](EUR_TOP2500_D1.md) |
| GLB | [GLB](../因子研究经验/地区研究/GLB/README.md) | [GLB/TOP3000](GLB_TOP3000_D1.md) |
| ASI | [ASI](../因子研究经验/地区研究/ASI/README.md) | [ASI/MINVOL1M](ASI_MINVOL1M_D1.md) |
| CHN | [CHN](../因子研究经验/地区研究/CHN/README.md) | [CHN/TOP2000U](CHN_TOP2000U_D1.md) |
| DEU | [DEU](../因子研究经验/地区研究/DEU/README.md) | [DEU/TOP500](DEU_TOP500_D1.md) |
| GBR | [GBR](../因子研究经验/地区研究/GBR/README.md) | [GBR/TOP700](GBR_TOP700_D1.md) |
| HKG | [HKG](../因子研究经验/地区研究/HKG/README.md) | [HKG/TOP800](HKG_TOP800_D1.md) |
| KOR | [KOR](../因子研究经验/地区研究/KOR/README.md) | [KOR/TOP600](KOR_TOP600_D1.md) |
| IND | [IND](../因子研究经验/地区研究/IND/README.md) | [IND/TOP500](IND_TOP500_D1.md) |
| AMR | [AMR](../因子研究经验/地区研究/AMR/README.md) | [AMR/TOP600](AMR_TOP600_D1.md) |
| ALL（ARC 合成坐标） | [ALL](../因子研究经验/地区研究/ALL/README.md) | [ARC/源统计](../因子研究经验/全局覆盖/来源统计.csv) |

原有 [地区与 Universe 说明](../../archive/整理与研究/regions/REGION_AND_UNIVERSE_GUIDE.md) 保留市场机制和历史兼容性记录。具体运行约束以仓库 `AGENTS.md`、`goal/run_config.json`、有效主题、当前平台 setting options 为准，历史档案中的倍率、OS、槽位、队列及免额度状态需按时间复核。GLB 单区固定 3×6，只有当前主题允许或用户明确指定才运行，历史小区探索安排不视为现行授权。
