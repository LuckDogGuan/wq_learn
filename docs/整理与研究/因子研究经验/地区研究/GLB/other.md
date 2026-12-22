# GLB / other

**研究机制**　先从数据集说明识别机制，分别验证数值、覆盖及与现有因子独立性。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MINVOL10M | 25 | 0 | 25 | 4,268 | 0 | 0 / 0 | 0 / 0 | 0 |
| MINVOL1M | 25 | 0 | 25 | 4,268 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP3000 | 25 | 1 | 24 | 4,268 | 2 | 69 / 0 | 0 / 0 | 0 |
| TOPDIV3000 | 25 | 5 | 20 | 4,268 | 20 | 572 / 240 | 418 / 390 | 16 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOPDIV3000 | `dl_riskfree_returns` | 1,059 | 1,059 |
| TOPDIV3000 | `other635` | 114 | 117 |
| TOPDIV3000 | `other546` | 101 | 101 |
| TOPDIV3000 | `other327` | 96 | 96 |
| TOP3000 | `other546` | 85 | 85 |
| TOPDIV3000 | `stock_cluster_dl` | 85 | 85 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOPDIV3000 | `quantile_label_2bucket_20day_ohlcv_img` | MATRIX | 348 | 300 |
| TOPDIV3000 | `probability_label1_2quantile_20day_ohlcv_img` | MATRIX | 304 | 293 |
| TOPDIV3000 | `probability_label2_3quantile_20day_ohlcv_img` | MATRIX | 72 | 62 |
| TOPDIV3000 | `quantile_label_3bucket_5day_ohlcv_img_2` | MATRIX | 50 | 49 |
| TOPDIV3000 | `probability_label0_2quantile_60day_ohlcv_img` | MATRIX | 74 | 39 |

- 常用算子（主类别关联频次）　`ts_backfill` 881、`group_zscore` 529、`rank` 433、`min` 408、`vec_avg` 265、`ts_zscore` 175。
- FULL 失败项　`LOW_GLB_EMEA_SHARPE` 17、`IS_LADDER_SHARPE` 14、`LOW_SUB_UNIVERSE_SHARPE` 7、`LOW_SHARPE` 2。
- 骨架数　124。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `3q113gbz` | TOPDIV3000 | 1.93 / 1.51 | 22.54 bp | 零记录 FAIL |
| `e7NLqYV6` | TOPDIV3000 | 2.03 / 1.85 | 22.26 bp | 零记录 FAIL |
| `npm57d9d` | TOPDIV3000 | 2.42 / 2.14 | 21.77 bp | 零记录 FAIL |

## 待验证方向

- 围绕先从数据集说明识别机制，分别验证数值、覆盖及与现有因子独立性选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| MINVOL10M | `techindi_model` | 1818 | 0.9744 / 0.9507 |
| MINVOL10M | `other327` | 3 | 0.9732 / 0.9507 |
| MINVOL1M | `techindi_model` | 1818 | 0.9744 / 0.9507 |
| MINVOL1M | `other327` | 3 | 0.9732 / 0.9507 |
| TOP3000 | `techindi_model` | 1818 | 0.9744 / 0.9507 |
| TOP3000 | `other327` | 3 | 0.9732 / 0.9507 |
| TOPDIV3000 | `techindi_model` | 1818 | 0.9744 / 0.9507 |
| TOPDIV3000 | `other455` | 1500 | 0.8975 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)

## 历史回测与优化实证补充

> 口径：本页 `other` 类含 `dl_riskfree_returns` 等；证据包 `GLB.json`（文件快照 2026-12-22，台账最新 2026-12-15），历史观测含旧库/ARC，非平台全量；FULL 失败项为条次计数。RAM=`REVERSION_AND_MOMENTUM`；配置分布为经验倾向，需复验。

### 去重后的历史实测规模
- 本类：已解析 881 条（QUICK 641 / FULL 240）；Sh≥0.80 418、Sh≥1.25 390、Double-2 16；`dl_riskfree_returns` 主库观测 1,059 条。
- 全局口径详见 [README 历史实证补充](README.md#历史回测与优化实证补充)：GLB 全局 12,257 条（QUICK 11,538 / FULL 719）；台账 EFF 23 / INEFF 21；单轴父子对照 643 对（改善 78 / 恶化 328）；`synced_guangzhou` 去重 3,730 条（Sh≥1.25 129、Double-2 1）。

### 高频 FULL 失败项分布（真实计数，降序；证据包列示 4 项）
- `LOW_GLB_EMEA_SHARPE` 17 · `IS_LADDER_SHARPE` 14 · `LOW_SUB_UNIVERSE_SHARPE` 7 · `LOW_SHARPE` 2。

### 已验证有效/无效杠杆（台账 EFF/INEFF，已剥离运维噪声）
- 字段与结构：`dl_riskfree_returns` 概率标签类 `probability_label0_*` 原生负夏普，需显式 `reverse(...)`；物理模板优先低滞后 `ts_decay_linear(5/10)/ts_mean(5/10)` + `winsorize(3)` + sector/country，优于长窗 `ts_zscore(66/126)`（EFF-57）。极简 2–3 算子模板优于 4 层嵌套（EFF-67）；旧低产模板 SPC-IMP-03 0/67、SPC-NEW-GLB-01 0/66（INEFF-58）。
- 中性化与 EMEA：`SUBINDUSTRY`→`COUNTRY` 使 EMEA 0.26→0.67（+0.41）、Sh 2.12→2.29、APAC 1.18→1.96（EFF-59），并进一步至 EMEA 1.18（EFF-62）；内层 `group_zscore(..., country)` 优于 `group_neutralize(..., country)`（+0.10 EMEA）与细分组（EFF-60）。双塔 `min(rank,rank)` 配 COUNTRY 可达 PC 0.693（EFF-63）。
- 降 PC 与 SC：COUNTRY→RAM 使 PC 0.7400→0.6655（EFF-68）且须保留内层 country 分组（EFF-69）；`TIGER-04 ts_regression(...,66,rettype=0)` + `group_rank(country)` 将父相关 0.774 压至 0.1868，EMEA 1.22–1.25，decay 5→10→15 调 Fit/Margin（EFF-66）；De Morgan + RAM d=12 把 SC 0.757 压至 0.6288（EFF-72）；`tail(-0.25,0.25,0)` + RAM d=10 将 PC 0.714→0.6860（EFF-78）；`signed_power(...,2.0)` + COUNTRY d=12 t=0.08 达 F 2.02/PC 0.7187（EFF-77）；`quantile(gaussian)` + decay 10 将 PC 0.7178→0.6891（EFF-83）；低 SC 骨架 RAM d=10–18 压 PC 至 0.61–0.63，d=18 抬 Margin 至 10.43bp（EFF-80）。
- 反例：`ts_regression` `rettype=6` 仅 Sh -0.14、EMEA 0.04、6-FAIL（INEFF-69）；`group_zscore(country*sector)` 使 EMEA -0.32/-0.41（INEFF-60）；`reverse(min(...))` + RAM EMEA 0.90–0.94 低于 min 簇 1.12–1.18（INEFF-76）；高换手 C-1 双 2 仍撞 OS SC=0.7568，decay 10–15 的 SC 0.7138–0.8433（INEFF-78）；COUNTRY 抬 Fitness/Margin 但 PC 0.7203–0.7321 高于 RAM 0.6860（INEFF-82）；`ts_mean(5)` 或 RAM d≥22 使 EMEA 跌至 0.14–0.50/0.32–0.35（INEFF-83）；B-11 在 COUNTRY/RAM 下 EMEA FAIL（INEFF-80，跨类）。EFF-87/91/94 台账缺指标，仅作待复验线索。

### 配置分布观察（经验倾向，需复验）
- 本类无单独设置分布；GLB 全局 95.9% decay=0、95.8% SUBINDUSTRY、96.7% truncation=0.06。有效案例多落在正 decay 5–18、COUNTRY/RAM 与 truncation 0.06/0.08；属稀疏探索经验倾向，需按 Universe 复验。
