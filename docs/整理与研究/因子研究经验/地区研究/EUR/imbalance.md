# EUR / imbalance

**研究机制**　方向与订单不平衡强度、规模归一、流动性依赖与均值回归。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1200 | 1 | 1 | 0 | 2 | 2 | 558 / 562 | 371 / 233 | 0 |
| TOP2500 | 1 | 0 | 1 | 2 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP400 | 1 | 0 | 1 | 2 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP800 | 1 | 0 | 1 | 2 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOPCS1600 | 1 | 0 | 1 | 2 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP1200 | `imbalance5` | 2,763 | 2,767 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP1200 | `imb5_score` | MATRIX | 2429 | 1118 |
| TOP1200 | `imb5_mktcap` | MATRIX | 337 | 10 |

- 常用算子（主类别关联频次）　`ts_backfill` 952、`group_zscore` 725、`reverse` 565、`rank` 470、`min` 452、`group_rank` 371。
- FULL 失败项　`LOW_FITNESS` 402、`LOW_SHARPE` 387、`IS_LADDER_SHARPE` 356、`LOW_2Y_SHARPE` 56、`LOW_SUB_UNIVERSE_SHARPE` 21。
- 骨架数　218。最高频结构 `if_else(binary:>(rank(F1),NUM),min(rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)),rank(reverse(group_zscore(ts_backfill(F3,NUM),group_or_constant)))),NUM)`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `A1LXP51Q` | TOP1200 | 1.61 / 1.01 | 20.34 bp | IS_LADDER_SHARPE |
| `YPl890eR` | TOP1200 | 1.44 / 0.87 | 18.55 bp | 零记录 FAIL |
| `Jj3aOndn` | TOP1200 | 1.45 / 0.86 | 17.89 bp | 零记录 FAIL |

## 待验证方向

- 围绕方向与订单不平衡强度、规模归一、流动性依赖与均值回归选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP2500 | `imbalance5` | 2 | 0.5545 / 0.9507 |
| TOP400 | `imbalance5` | 2 | 0.5545 / 0.9507 |
| TOP800 | `imbalance5` | 2 | 0.5545 / 0.9507 |
| TOPCS1600 | `imbalance5` | 2 | 0.5545 / 0.9507 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)

## 历史回测与优化实证补充
> 口径：聚合 `.scratch/region_evidence/EUR.json`（全局覆盖 CSV、`OPTIMIZATION_LEDGER.json`、`synced_guangzhou/screen_*.csv`、`alphaforge_v4_runs/*.jsonl`）；快照边界：台账截至 2026-12-14、落盘 2026-12-22。历史指标非现行终检。

### 1. 去重后的历史实测规模
- 证据包 imbalance 桶：1,461 条记录（QUICK 777 / FULL 684）；Sh≥0.80 585、Sh≥1.25 350、Double-2 0；Universe 均为 TOP1200。
- 全局口径：`synced_guangzhou` 去重 Alpha 27,411（Sh≥1.25 3,506、Double-2 55）；台账 EFF 37 / INEFF 40；单轴父子 1,251 对（+108 / −1,069）。

### 2. 高频 FULL 失败项分布（真实计数降序）
| 失败项 | 次数 |
|---|---:|
| LOW_FITNESS | 480 |
| LOW_SHARPE | 447 |
| IS_LADDER_SHARPE | 445 |
| LOW_2Y_SHARPE | 56 |
| LOW_SUB_UNIVERSE_SHARPE | 36 |

### 3. 已验证有效/无效杠杆（台账机制，已剥离运维噪声）
- 有效：imb5×earnings_sent_matrix×news59 三支融合打穿 Ladder → LL8zo9o1（Sh 2.28、Mgn 4.22bp、SC 0.2708、PC 0.4637，EFF-54）；imb5×insiders `significant_value_4` 纯 2 类 FAST d=5 得 A1r1lzrd（Sh 1.91、Mgn 10.08bp、SC 0.4525、PC 0.6855，EFF-79）；risk60+imb5 非对称 scale(1.5/0.5) 得 wp26dE7Y（Sh 2.07、Mgn 12.8bp，EFF-85）；imb5×earn + RAM 在 GBR/TOP700 得 leEzlaze（Sh 1.67、Ladder 1.57，EFF-56）。
- 无效：批量 `maxTrade=ON` 0/392 过 1.58（INEFF-54）；非 ATOM 双支 decay=5 Ladder 仅 1.45–1.53（INEFF-52）；过阻尼 d/tvr/hump 均值 0.37–1.08（INEFF-55）；P0PxAO0W 族均值 1.20、Fitness 上限 0.75（INEFF-57）；REG-EUR-06 将 ts_rank 126→66 使 Sharpe 0.96→0.59、Margin 4.07→1.99bp（INEFF-71）；`ts_regression(66)` 套 imb5 得 Sharpe −0.03（INEFF-70）；imb5×scl12 / imb5×news59 仅 1.27/1.04（INEFF-85）。

### 4. 配置分布观察（经验倾向，需复验）
- 全局设置（证据包未给类别切片）：中性化 SUBINDUSTRY 12,308、COUNTRY 4,282、RAM 4,052、CROWDING 2,000、FAST 1,469、STATISTICAL 1,054；Decay 0 占 25,064（已记录 28,262）；Truncation 0.04/0.06/0.08 为 17,227/7,081/3,804；Universe 以 TOP1200/TOP2500 为主。
- 类别经验倾向：imbalance5 在 TOP1200 以跨集互补腿解决 Ladder；高换手信号才启用 `maxTrade=ON` + tvr decay，避免全批硬限流；FAST/COUNTRY/RAM 需同参对照。

> 返回：[EUR README](README.md) · 关联：[earnings](earnings.md)、[news](news.md)、[insiders](insiders.md)
