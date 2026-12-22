# DEU / fundamental

**研究机制**　同行相对估值、应计质量、现金流与盈利一致性、报告更新时间。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP500 | 12 | 1 | 11 | 2,098 | 0 | 0 / 48 | 2 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP500 | `fundamental6` | 48 | 48 |

- 常用算子（主类别关联频次）　`abs` 48、`divide` 48、`ts_backfill` 48、`reverse` 24、`ts_mean` 24、`group_zscore` 20。
- FULL 失败项　`LOW_FITNESS` 48、`LOW_SHARPE` 48、`LOW_2Y_SHARPE` 47、`LOW_SUB_UNIVERSE_SHARPE` 25、`CONCENTRATED_WEIGHT` 6。
- 骨架数　12。最高频结构 `group_neutralize(ts_rank(ts_decay_linear(divide(ts_backfill(F1,NUM),abs(ts_backfill(F2,NUM))),NUM),NUM),group_or_constant)`。


## 待验证方向

- 围绕同行相对估值、应计质量、现金流与盈利一致性、报告更新时间选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP500 | `fundamental22` | 1 | 0.69 / 1.0 |
| TOP500 | `fundamental45` | 12 | 0.269 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
- [该地区及低覆盖类别的 Guangzhou Alpha 实证与探索缺口](../../对话审计/小区与低覆盖类别复盘.md)

## 历史回测与优化实证补充

- **去重后历史实测规模**：`data/synced_guangzhou/screen_*.csv` 去重口径（合并 `全局覆盖/*.csv`、`OPTIMIZATION_LEDGER.json`、`data/alphaforge_v4_runs/*.jsonl` 快照）；本类别 **48** 条，全部 FULL（QUICK 0），Universe 均为 TOP500；`Sh ≥ 0.80` 2 条、`Sh ≥ 1.25` 0 条、Double-2 0 条，alphaforge 额外运行 0 条。均为历史快照指标，不作为现行终检结论。
- **高频 FULL 失败项（真实计数，分母 48）**：`LOW_FITNESS` 48、`LOW_SHARPE` 48、`LOW_2Y_SHARPE` 47、`LOW_SUB_UNIVERSE_SHARPE` 25、`CONCENTRATED_WEIGHT` 6。
- **台账 EFF/INEFF 杠杆**：本区 EFF 0 条、INEFF 0 条；暂无受控台账归因，待单轴实测补充（单轴配对样本 0 组）。
- **配置分布观察（经验倾向，需复验）**：地区级快照（425 条）均 `decay=0`、`truncation=0.04`、`maxTrade=OFF`、`nanHandling=ON`、`pasteurization=ON`，`maxPosition`/`testPeriod` 未记录（UNKNOWN）；中性化 `SUBINDUSTRY` 321、`INDUSTRY` 104。属历史集中倾向，非最优配置证据，需单轴复验。
