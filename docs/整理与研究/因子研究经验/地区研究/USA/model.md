# USA / model

**研究机制**　分值背后的经济定义、模型更新与尺度、残差及模型间同质性。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1000 | 69 | 0 | 69 | 18,971 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP200 | 69 | 0 | 69 | 18,971 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP2000 | 69 | 0 | 69 | 18,971 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP3000 | 69 | 24 | 45 | 18,971 | 231 | 5492 / 3580 | 1412 / 363 | 0 |
| TOP500 | 69 | 0 | 69 | 18,971 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOPSP500 | 69 | 0 | 69 | 18,067 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP3000 | `model31` | 1,246 | 1,246 |
| TOP3000 | `ai_equity_alpha` | 1,160 | 1,160 |
| TOP3000 | `multifactor_return_pred` | 912 | 912 |
| TOP3000 | `analyst_revision_horizons` | 736 | 736 |
| TOP3000 | `model110` | 416 | 416 |
| TOP3000 | `price_signal_dl` | 398 | 398 |
| TOP3000 | `chart_cnn_alpha` | 384 | 384 |
| TOP3000 | `multi_source_model` | 384 | 384 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP3000 | `mdl31_ab1_ass_tvr_last_qtr` | 待核 | 262 | 108 |
| TOP3000 | `mdl31_ab1_ass_tvr_prior_qtr` | 待核 | 164 | 65 |
| TOP3000 | `long_term_quantile1_r60_pred` | 待核 | 82 | 16 |
| TOP3000 | `analyst_sentiment_score_3` | 待核 | 60 | 16 |
| TOP3000 | `long_term_seasonal_quantile1_r120_pred` | 待核 | 51 | 10 |

- 常用算子（主类别关联频次）　`ts_backfill` 9,072、`group_rank` 5,418、`reverse` 4,234、`ts_decay_linear` 3,915、`ts_mean` 3,410、`group_zscore` 3,273。
- FULL 失败项　`LOW_FITNESS` 3,244、`LOW_SHARPE` 3,229、`LOW_2Y_SHARPE` 2,876、`LOW_SUB_UNIVERSE_SHARPE` 1,555、`IS_LADDER_SHARPE` 202。
- 骨架数　201。最高频结构 `group_rank(ts_decay_linear(ts_backfill(F1,NUM),NUM),group_or_constant)`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `P0PagRWp` | TOP3000 | 1.28 / 0.78 | 72.63 bp | 零记录 FAIL |
| `rK0gOa1m` | TOP3000 | 1.29 / 0.81 | 67.93 bp | 零记录 FAIL |
| `j2VRjoGO` | TOP3000 | 1.27 / 0.79 | 51.29 bp | 零记录 FAIL |

## 待验证方向

- 围绕分值背后的经济定义、模型更新与尺度、残差及模型间同质性选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP1000 | `tech_chart_model` | 384 | 1.0 / 1.0 |
| TOP1000 | `other460` | 2038 | 1.0 / 1.0 |
| TOP200 | `tech_chart_model` | 384 | 1.0 / 1.0 |
| TOP200 | `other460` | 2038 | 1.0 / 1.0 |
| TOP2000 | `other460` | 2038 | 1.0 / 1.0 |
| TOP2000 | `tech_chart_model` | 384 | 1.0 / 1.0 |
| TOP3000 | `tech_chart_model` | 384 | 1.0 / 1.0 |
| TOP3000 | `other460` | 2038 | 1.0 / 1.0 |
| TOP500 | `tech_chart_model` | 384 | 1.0 / 1.0 |
| TOP500 | `other460` | 2038 | 1.0 / 1.0 |
| TOPSP500 | `tech_chart_model` | 384 | 1.0 / 1.0 |
| TOPSP500 | `other460` | 2038 | 1.0 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)

## 历史回测与优化实证补充

> 独立快照补充，不改写上文。快照边界：证据包无统一 `generated_at`，以包内最新时间戳 `2026-12-15T08:40:04Z` 为参考上界；口径为 `category_stats`/优化台账聚合，失败项多标签计数，台账含跨区或跨组合条目。

### 1. 去重后的历史实测规模
- **全局覆盖与台账**：主表 TOP3000 32,273 任务（QUICK 27,055/FULL 4,120）；16 类解析 30,573；EFF 21/INEFF 28；单轴父子 263 对（14 改善/219 恶化）；`synced_guangzhou` 去重 19,118 Alpha（Sh≥1.25 582、Double-2 3）；`alphaforge_v4_runs` 0。
- **model 本类**：解析 9,072（QUICK 5,492 / FULL 3,580；Sh≥0.80 1,412、Sh≥1.25 363；Double-2 0）。

### 2. 高频 FULL 失败项分布（真实计数排序）
- `LOW_FITNESS` 3,244 → `LOW_SHARPE` 3,229 → `LOW_2Y_SHARPE` 2,876 → `LOW_SUB_UNIVERSE_SHARPE` 1,555 → `IS_LADDER_SHARPE` 202 → `CONCENTRATED_WEIGHT` 98。

### 3. 已验证有效/无效杠杆
- **EFF 结构/衰减**：双支融合后置 `ts_decay_linear(...,22)` 提升 Sh 1.72→1.75、2Y 2.36→2.56、Margin 17.58→20.19bp、PC 0.7055→0.7020（EFF-01）；临界 PC 区加 L6 `tail(0.25,0.75,0.5)` 使 PC 0.7031→0.6936 且 d=0/2/4 稳定 0-FAIL（EFF-02）；低拥挤跨集（model30/28）+ `STATISTICAL` + `vector_neut(returns,22)` 将 OS SC 0.536→0.3443、Sh 至 1.83（EFF-04）；`vector_neut` 22→66d 或后置 decay 22→33/44 提 Margin/2Y 但稀释全期 Sh（EFF-05/06）；单轴 `ts_target_tvr_decay(0.08)` 将 Margin 7.99→10.28bp 并降低换手（EFF-06；证据包原字段在 8 后截断）。
- **EFF 模板/中性化**：`analyst_revision_horizons` 上 `ts_rank(252)`（Sh 1.41/2Y 2.23）与 `ts_av_diff(66)`（1.36/2.15）优于默认模板 1.28（EFF-07）；`ai_equity_alpha` 上 `RAM` 较 `SUBINDUSTRY` 把 PC≥0.70 从 439 压至 2、SC 0.6340→0.4754（EFF-26/27），但 2Y 与换手方向因字段而异：`buzz_trend` 2Y 0.77→0.55（EFF-29）；三组中性化对照中部分字段 2Y -0.36→0.17、TO 14.19→11.23%、Margin 6.04→7.46bp，但九条均未过 RA（EFF-35/INEFF-42）；`SUBINDUSTRY→INDUSTRY` 可提 Sh/Fit/Margin 但 2Y 1.47→1.28（EFF-36/INEFF-44）。
- **INEFF 反例**：`tail(newval=0)` 后外包 `hump` 使 Sh 1.83→0.83、Fit 1.11→0.31（INEFF-01）；同时改时序窗/门控/decay 使 `price_signal_dl` Sh 1.51→0.77（INEFF-02）；双支 `anlrev` maxSh 1.22 低于单支 1.41，`vector_neut` 窗口拉到 44d 反降 Sh（INEFF-07）；30d `chart_cnn_alpha` 重衰减虽提 2Y 但全期 Sh 1.45→1.20，高换手图表模型不宜单打（INEFF-10）；单维信用模型适合正交辅支而非独立主信号（INEFF-05）。
- **INEFF 饱和/拥挤/无效改动**：`model31` 饱和簇与高 Margin 单集仍可 PC 0.85–0.99 拥挤（INEFF-26/58）；分支融合降 Sh（INEFF-30）；同参 QUICK→FULL 数值不变、2Y 仍不足（INEFF-33/35/39）；反向翻转无持续性（INEFF-41）；`CROWDING` 弱于 `RAM`（INEFF-42）；`SLOW_AND_FAST` 无有效观测（INEFF-07）；重衰减 SW-02（INEFF-96）、外层 TVR/hump（INEFF-97）、`TOP2000+signed_power` 救 sub-universe（INEFF-101）均未形成稳定收益；4 条 USA 优先 FULL 0/4 过线（INEFF-59）。

### 4. 配置分布观察（经验倾向，需复验）
- 案例可见：`model31` 常用 `SUBINDUSTRY` + 后置 decay/22d + L6 tail；`ai_equity_alpha` 对照集中于 `SUBINDUSTRY`/`RAM`/`CROWDING`/`STATISTICAL`、d=0/4/6、truncation 0.04/0.06；`vector_neut` 参考窗 22–33d、`ts_target_tvr_decay` 0.08。
- **经验倾向，需复验**：全局队列以 `decay=0`（29,718）、`SUBINDUSTRY`（22,838）、`maxTrade=ON`（19,309）、`truncation=0.06`（19,580）为主，属历史搜索偏好；本类单轴对照 219/263 恶化，提示默认堆叠与重衰减需逐项复验。
