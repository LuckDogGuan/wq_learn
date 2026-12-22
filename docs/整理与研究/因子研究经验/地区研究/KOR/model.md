# KOR / model

**研究机制**　分值背后的经济定义、模型更新与尺度、残差及模型间同质性。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP600 | 57 | 4 | 53 | 8,227 | 27 | 760 / 38 | 36 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP600 | `model109` | 408 | 408 |
| TOP600 | `ai_equity_alpha` | 296 | 296 |
| TOP600 | `model138` | 56 | 56 |
| TOP600 | `behavioral_signals` | 38 | 38 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP600 | `analyst_recommendation_count` | 待核 | 82 | 0 |
| TOP600 | `accounting_forensics_factor_41` | 待核 | 66 | 0 |
| TOP600 | `analyst_recommendation_diffusion_3m` | 待核 | 54 | 0 |
| TOP600 | `accruals_percentage_earnings` | 待核 | 48 | 0 |
| TOP600 | `analyst_book_value_diffusion_fy1_3m` | 待核 | 48 | 0 |

- 常用算子（主类别关联频次）　`ts_backfill` 798、`group_rank` 432、`reverse` 396、`vec_avg` 390、`ts_decay_linear` 330、`ts_mean` 298。
- FULL 失败项　`LOW_2Y_SHARPE` 38、`LOW_FITNESS` 38、`LOW_SHARPE` 38、`LOW_SUB_UNIVERSE_SHARPE` 20。
- 骨架数　42。最高频结构 `group_rank(ts_decay_linear(ts_backfill(vec_avg(F1),NUM),NUM),group_or_constant)`。


## 待验证方向

- 围绕分值背后的经济定义、模型更新与尺度、残差及模型间同质性选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP600 | `model243` | 4 | 1.0 / 1.0 |
| TOP600 | `model36` | 43 | 0.9911 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
- [该地区及低覆盖类别的 Guangzhou Alpha 实证与探索缺口](../../对话审计/小区与低覆盖类别复盘.md)

## 历史回测与优化实证补充

- **去重后历史实测规模**：`data/synced_guangzhou/screen_*.csv` 去重口径（合并 `全局覆盖/*.csv`、`OPTIMIZATION_LEDGER.json`、`data/alphaforge_v4_runs/*.jsonl` 快照）；本类别 **798** 条（QUICK 760 / FULL 38），Universe 均为 TOP600；`Sh ≥ 0.80` 36 条、`Sh ≥ 1.25` 0 条、Double-2 0 条，alphaforge 额外运行 0 条。均为历史快照指标，不作为现行终检结论。
- **高频 FULL 失败项（真实计数，分母 38）**：`LOW_2Y_SHARPE` 38、`LOW_FITNESS` 38、`LOW_SHARPE` 38、`LOW_SUB_UNIVERSE_SHARPE` 20。
- **台账 EFF/INEFF 杠杆**：EFF 0 条、INEFF 1 条（`INEFF-34`）：KOR 侧关联 `model138` 的 `KOR_M138_QUALITY_FREE` 56 条免额 QUICK 初筛，仅 1/56 ≥ 0.80（maxSh=0.81、21.83bp，无 ≥1.25），已早停下线；属负向止损杠杆，非正向 EFF。其余暂无受控台账归因，待单轴实测补充（单轴配对样本 0 组）。
- **配置分布观察（经验倾向，需复验）**：地区级快照（930 条）均 `decay=0`、`truncation=0.04`、`maxTrade=ON`、`nanHandling=ON`、`pasteurization=ON`，`maxPosition`/`testPeriod` 未记录（UNKNOWN）；中性化 `SUBINDUSTRY` 470、`INDUSTRY` 260、`REVERSION_AND_MOMENTUM` 200。属历史集中倾向，非最优配置证据，需单轴复验。
