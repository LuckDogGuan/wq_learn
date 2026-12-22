# EUR / earnings

**研究机制**　预期与实际偏差、公布时效、事件后反应及跨财季对齐。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1200 | 2 | 2 | 0 | 73 | 30 | 1262 / 97 | 81 / 6 | 0 |
| TOP2500 | 2 | 0 | 2 | 73 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP400 | 2 | 0 | 2 | 73 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP800 | 2 | 0 | 2 | 73 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOPCS1600 | 2 | 0 | 2 | 73 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP1200 | `earnings_sent_matrix` | 3,549 | 3,551 |
| TOP1200 | `earnings6` | 116 | 116 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP1200 | `sentiment_weighting_method2` | MATRIX | 2393 | 1164 |
| TOP1200 | `sentiment_weighting_method1` | MATRIX | 438 | 49 |
| TOP1200 | `negative_sentiment_probability_3` | MATRIX | 232 | 5 |
| TOP1200 | `overall_sentiment_score` | MATRIX | 136 | 5 |
| TOP1200 | `positive_sentiment_probability_3` | MATRIX | 171 | 1 |

- 常用算子（主类别关联频次）　`ts_backfill` 1,271、`reverse` 654、`group_rank` 640、`group_zscore` 583、`group_cartesian_product` 436、`ts_zscore` 382。
- FULL 失败项　`LOW_FITNESS` 81、`LOW_SHARPE` 81、`IS_LADDER_SHARPE` 58、`LOW_2Y_SHARPE` 23、`LOW_SUB_UNIVERSE_SHARPE` 16。
- 骨架数　167。最高频结构 `group_rank(ts_av_diff(ts_backfill(F1,NUM),NUM),group_or_constant)`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `WjYZVbYx` | TOP1200 | 1.27 / 0.82 | 29.27 bp | 零记录 FAIL |
| `N1KGpQQX` | TOP1200 | 1.39 / 0.93 | 28.04 bp | 零记录 FAIL |
| `E5mjlb7J` | TOP1200 | 1.29 / 0.83 | 27.95 bp | 零记录 FAIL |

## 待验证方向

- 围绕预期与实际偏差、公布时效、事件后反应及跨财季对齐选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP2500 | `earnings6` | 66 | 0.8203 / 0.6624 |
| TOP2500 | `earnings_sent_matrix` | 7 | 0.5062 / 1.0 |
| TOP400 | `earnings6` | 66 | 0.8203 / 0.6624 |
| TOP400 | `earnings_sent_matrix` | 7 | 0.5062 / 1.0 |
| TOP800 | `earnings6` | 66 | 0.8203 / 0.6624 |
| TOP800 | `earnings_sent_matrix` | 7 | 0.5062 / 1.0 |
| TOPCS1600 | `earnings6` | 66 | 0.8203 / 0.6624 |
| TOPCS1600 | `earnings_sent_matrix` | 7 | 0.5062 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)

## 历史回测与优化实证补充
> 口径：聚合 `.scratch/region_evidence/EUR.json`（全局覆盖 CSV、`OPTIMIZATION_LEDGER.json`、`synced_guangzhou/screen_*.csv`、`alphaforge_v4_runs/*.jsonl`）；快照边界：台账截至 2026-12-14、落盘 2026-12-22。历史指标非现行终检。

### 1. 去重后的历史实测规模
- 证据包 earnings 桶：3,183 条记录（QUICK 1,726 / FULL 1,457）；Sh≥0.80 1,679、Sh≥1.25 1,034、Double-2 0；Universe 均为 TOP1200。
- 全局口径：`synced_guangzhou` 去重 Alpha 27,411（Sh≥1.25 3,506、Double-2 55）；台账 EFF 37 / INEFF 40；单轴父子 1,251 对（+108 / −1,069）。

### 2. 高频 FULL 失败项分布（真实计数降序）
| 失败项 | 次数 |
|---|---:|
| IS_LADDER_SHARPE | 1,156 |
| LOW_FITNESS | 1,122 |
| LOW_SHARPE | 952 |
| LOW_SUB_UNIVERSE_SHARPE | 137 |
| LOW_2Y_SHARPE | 23 |
| CONCENTRATED_WEIGHT | 6 |

### 3. 已验证有效/无效杠杆（台账机制，已剥离运维噪声）
- 有效：跨集三支融合 imbalance5×earnings_sent_matrix×news59 打穿 Ladder 1.56/1.58，诞生 LL8zo9o1（Sh 2.28、SC 0.2708、PC 0.4637，EFF-54）；COUNTRY 对 earnings_sent_matrix 提效，同式切 RAM 可再降 PC ~0.25（EFF-53、EFF-54）；同数据集双支保持 SINGLE_DATA_SET ATOM 豁免（EFF-52）；同参配对+按换手分流 `maxTrade`/`ts_target_tvr_decay`（EFF-52）。
- 无效：earnings_sent_matrix×model39 基线 WjYxmdWd（1.65/1.08/Ladder 2.24）依赖 `nanHandling=ON`+`maxTrade=OFF`，改 `nanHandling=OFF` 或 `maxTrade=ON` 后退化至 1.24–1.61、Ladder 0.99–1.55（INEFF-74、INEFF-77）；CROWDING 融合 000_S3-15 最高仅 0.38（INEFF-53）；批量 `maxTrade=ON` 0/392 过 1.58（INEFF-54）；`hump(0.01)`/`tvr=0.02` 过阻尼均值 0.37–1.08（INEFF-55）；非 ATOM 双支 decay=5 仍卡 Ladder 1.45–1.53（INEFF-52）；32 条 EUR FULL 0/32 过线（INEFF-57）。

### 4. 配置分布观察（经验倾向，需复验）
- 全局设置（证据包未给类别切片）：中性化 SUBINDUSTRY 12,308、COUNTRY 4,282、RAM 4,052、CROWDING 2,000、FAST 1,469、STATISTICAL 1,054；Decay 0 占 25,064（已记录 28,262）；Truncation 0.04/0.06/0.08 为 17,227/7,081/3,804；Universe 以 TOP1200/TOP2500 为主。
- 类别经验倾向：earnings_sent_matrix 在 TOP1200 优先 COUNTRY 与 ATOM 同集双支；IS_LADDER 为第一瓶颈，先补高 2Y 分支再谈降换手；`nanHandling` 与 `maxTrade` 必须同参对照。

> 返回：[EUR README](README.md) · 关联：[imbalance](imbalance.md)、[news](news.md)
