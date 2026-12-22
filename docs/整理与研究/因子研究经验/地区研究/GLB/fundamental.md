# GLB / fundamental

**研究机制**　同行相对估值、应计质量、现金流与盈利一致性、报告更新时间。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MINVOL10M | 10 | 0 | 10 | 4,812 | 0 | 0 / 0 | 0 / 0 | 0 |
| MINVOL1M | 10 | 0 | 10 | 4,812 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP3000 | 10 | 1 | 9 | 4,812 | 11 | 316 / 16 | 35 / 0 | 0 |
| TOPDIV3000 | 10 | 2 | 8 | 4,812 | 13 | 552 / 90 | 207 / 116 | 12 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOPDIV3000 | `fundamental44` | 2,085 | 2,091 |
| TOP3000 | `fundamental44` | 343 | 343 |
| TOPDIV3000 | `fundamental72` | 54 | 54 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOPDIV3000 | `fnd44_cashflow_accruals` | MATRIX | 388 | 136 |
| TOPDIV3000 | `fnd44_jones_cf_accruals` | MATRIX | 276 | 73 |
| TOPDIV3000 | `fnd44_perc_accruals` | MATRIX | 201 | 52 |
| TOPDIV3000 | `fnd44_score` | MATRIX | 284 | 47 |
| TOPDIV3000 | `fnd44_mscore` | MATRIX | 252 | 31 |

- 常用算子（主类别关联频次）　`ts_backfill` 974、`group_zscore` 524、`rank` 325、`min` 301、`group_rank` 237、`ts_zscore` 221。
- FULL 失败项　`LOW_GLB_EMEA_SHARPE` 24、`LOW_FITNESS` 18、`LOW_GLB_AMER_SHARPE` 18、`LOW_SHARPE` 18、`LOW_GLB_APAC_SHARPE` 17。
- 骨架数　66。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `3q113gbz` | TOPDIV3000 | 1.93 / 1.51 | 22.54 bp | 零记录 FAIL |
| `npm57d9d` | TOPDIV3000 | 2.42 / 2.14 | 21.77 bp | 零记录 FAIL |
| `zqgl7w3K` | TOPDIV3000 | 2.53 / 2.18 | 19.31 bp | 零记录 FAIL |

## 待验证方向

- 围绕同行相对估值、应计质量、现金流与盈利一致性、报告更新时间选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| MINVOL10M | `fundamental44` | 12 | 0.8191 / 0.9507 |
| MINVOL10M | `fundamental17` | 895 | 0.7441 / 1.0 |
| MINVOL1M | `fundamental44` | 12 | 0.8191 / 0.9507 |
| MINVOL1M | `fundamental17` | 895 | 0.7441 / 1.0 |
| TOP3000 | `fundamental17` | 895 | 0.7441 / 1.0 |
| TOP3000 | `fundamental23` | 1748 | 0.6797 / 1.0 |
| TOPDIV3000 | `fundamental17` | 895 | 0.7441 / 1.0 |
| TOPDIV3000 | `fundamental23` | 1748 | 0.6797 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)

## 历史回测与优化实证补充

> 口径：本页 `fundamental` 类含 `fundamental44` 等；证据包 `GLB.json`（文件快照 2026-12-22，台账最新 2026-12-15），历史观测含旧库/ARC，非平台全量；FULL 失败项为条次计数。RAM=`REVERSION_AND_MOMENTUM`；配置分布为经验倾向，需复验。

### 去重后的历史实测规模
- 本类：已解析 974 条（QUICK 868 / FULL 106）；Sh≥0.80 242、Sh≥1.25 116、Double-2 12；覆盖 TOP3000/TOPDIV3000。
- 全局口径详见 [README 历史实证补充](README.md#历史回测与优化实证补充)：GLB 全局 12,257 条（QUICK 11,538 / FULL 719）；台账 EFF 23 / INEFF 21；单轴父子对照 643 对（改善 78 / 恶化 328）；`synced_guangzhou` 去重 3,730 条（Sh≥1.25 129、Double-2 1）。

### 高频 FULL 失败项分布（真实计数，降序；证据包列示前 6）
- `LOW_GLB_EMEA_SHARPE` 24 · `LOW_FITNESS` 18 · `LOW_GLB_AMER_SHARPE` 18 · `LOW_SHARPE` 18 · `LOW_GLB_APAC_SHARPE` 17 · `LOW_2Y_SHARPE` 16。

### 已验证有效/无效杠杆（台账 EFF/INEFF，已剥离运维噪声）
- 有效：`fundamental44 × dl_riskfree_returns` 双塔在 COUNTRY 下 PC 0.7400 单轴切 RAM 降至 0.6655，Sh 2.04→2.29、Fit 1.63→1.70（EFF-68）；RAM 下保留内层 `group_zscore/group_neutralize(country)` 保 EMEA 1.01–1.18（EFF-69）。先剥离冗余内层 `group_zscore(subindustry/country)`，Fit +0.49、Margin +193%、EMEA 0.78→1.01（EFF-65）。
- 增强与降拥挤：`signed_power(...,2.0)` + COUNTRY d=12 t=0.08 达 S 2.32/F 1.85/EMEA 1.06（EFF-71）；`tail(-0.25,0.25,0)` + RAM d=10 可作跨类降 PC 参考（EFF-78）；De Morgan/正交与低 SC 衰减见跨类 EFF-72/80（需本类复验）。
- 反例：`reverse(min(rank(reverse(...))))` + RAM + 双腿 country 分组 EMEA 0.90–0.94（WARN/FAIL），低于 `min` 簇 1.12–1.18（INEFF-76）；剥除 country 分组的 RAM 变体 EMEA 0.61–0.69（INEFF-73）；`group_zscore(country*sector)` 过细使 EMEA -0.32/-0.41（INEFF-60）；COUNTRY 抬 Fitness/Margin 但 PC 0.7203–0.7321 高于 RAM 0.6860（INEFF-82，跨类）；`ts_mean(5)`/RAM d≥22 伤 EMEA（INEFF-83，跨类）。

### 配置分布观察（经验倾向，需复验）
- 本类无单独设置分布；GLB 全局 95.9% decay=0、95.8% SUBINDUSTRY、96.7% truncation=0.06。台账有效案例多落在正 decay 8–18、COUNTRY/RAM；属稀疏探索经验倾向，需按 Universe 复验。
