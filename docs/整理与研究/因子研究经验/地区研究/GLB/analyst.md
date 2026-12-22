# GLB / analyst

**研究机制**　预期修正、预测期限滚动、向量分歧及意见覆盖变化。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MINVOL10M | 13 | 0 | 13 | 4,753 | 0 | 0 / 0 | 0 / 0 | 0 |
| MINVOL1M | 13 | 0 | 13 | 4,753 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP3000 | 13 | 4 | 9 | 4,753 | 13 | 252 / 19 | 2 / 0 | 0 |
| TOPDIV3000 | 13 | 6 | 7 | 4,753 | 111 | 1125 / 0 | 8 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOPDIV3000 | `analyst10` | 814 | 814 |
| TOPDIV3000 | `analyst_consensus` | 131 | 131 |
| TOP3000 | `analyst11` | 114 | 114 |
| TOP3000 | `analyst_consensus` | 109 | 109 |
| TOPDIV3000 | `analyst69` | 100 | 100 |
| TOPDIV3000 | `analyst48` | 85 | 85 |
| TOPDIV3000 | `analyst_base_ref` | 57 | 57 |
| TOPDIV3000 | `analyst_factor_signals` | 54 | 54 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOPDIV3000 | `anl48_bdvd_curr_dir_therm` | VECTOR | 85 | 0 |
| TOPDIV3000 | `actual_dividend_value_fxadj_annual12_2` | VECTOR | 67 | 0 |
| TOPDIV3000 | `anl10_cpsfy2_pred_surps_v1_6286` | MATRIX | 63 | 0 |
| TOP3000 | `anl11_1e` | MATRIX | 46 | 0 |
| TOP3000 | `anl11_1g` | MATRIX | 45 | 0 |

- 常用算子（主类别关联频次）　`ts_backfill` 1,396、`vec_avg` 568、`group_zscore` 567、`ts_zscore` 538、`group_rank` 414、`group_neutralize` 283。
- FULL 失败项　`LOW_FITNESS` 19、`LOW_GLB_AMER_SHARPE` 19、`LOW_GLB_APAC_SHARPE` 19、`LOW_GLB_EMEA_SHARPE` 19、`LOW_SHARPE` 19。
- 骨架数　106。最高频结构 `min(rank(group_zscore(ts_backfill(vec_avg(F1),NUM),group_or_constant)),rank(group_zscore(ts_backfill(vec_avg(F2),NUM),group_or_constant)))`。


## 待验证方向

- 围绕预期修正、预测期限滚动、向量分歧及意见覆盖变化选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| MINVOL10M | `analyst10` | 174 | 0.9503 / 1.0 |
| MINVOL10M | `analyst15` | 307 | 0.9367 / 1.0 |
| MINVOL1M | `analyst10` | 174 | 0.9503 / 1.0 |
| MINVOL1M | `analyst15` | 307 | 0.9367 / 1.0 |
| TOP3000 | `analyst69` | 779 | 0.8472 / 1.0 |
| TOP3000 | `analyst_base_ref` | 4 | 0.7695 / 0.9507 |
| TOPDIV3000 | `analyst15` | 307 | 0.9367 / 1.0 |
| TOPDIV3000 | `analyst11` | 235 | 0.7405 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)

## 历史回测与优化实证补充

> 口径：本页 `analyst` 类；证据包 `GLB.json`（文件快照 2026-12-22，台账最新 2026-12-15），历史观测含旧库/ARC，非平台全量；FULL 失败项为条次计数。RAM=`REVERSION_AND_MOMENTUM`；配置分布为经验倾向，需复验。

### 去重后的历史实测规模
- 本类：已解析 1,396 条（QUICK 1,377 / FULL 19）；Sh≥0.80 10、Sh≥1.25 0、Double-2 0；覆盖 TOP3000/TOPDIV3000。
- 全局口径详见 [README 历史实证补充](README.md#历史回测与优化实证补充)：GLB 全局 12,257 条（QUICK 11,538 / FULL 719）；台账 EFF 23 / INEFF 21；单轴父子对照 643 对（改善 78 / 恶化 328）；`synced_guangzhou` 去重 3,730 条（Sh≥1.25 129、Double-2 1）。

### 高频 FULL 失败项分布（真实计数，降序；证据包列示前 6）
- `LOW_FITNESS` 19 · `LOW_GLB_AMER_SHARPE` 19 · `LOW_GLB_APAC_SHARPE` 19 · `LOW_GLB_EMEA_SHARPE` 19 · `LOW_SHARPE` 19 · `LOW_2Y_SHARPE` 18。

### 已验证有效/无效杠杆（台账 EFF/INEFF，已剥离运维噪声）
- 台账未单列 analyst 专属 EFF/INEFF 案例；本类 19/19 FULL 均触发 Sh/Fitness/分区失败且 Sh≥1.25 为 0，暂按低产类别处理。
- 可迁移有效机制（跨类证据，需本类复验）：`SUBINDUSTRY`→`COUNTRY` 与内层 `group_zscore(..., country)` 抬 EMEA（EFF-59/60）；先剥离冗余内层 `group_zscore(subindustry)`（EFF-65）；极简 2–3 算子模板优于 4 层嵌套（EFF-67）；PC 0.72–0.78 时单轴切 RAM 降 PC 并保留内层 country 分组（EFF-68/69），但 `analyst_monthquarter_120d` 类字段切 RAM 易压低 EMEA，须分区验证（EFF-68）。
- 反例（跨类）：`group_zscore(country*sector)` 过细使 EMEA -0.32/-0.41（INEFF-60）；剥除 country 分组 EMEA 0.61–0.69（INEFF-73）；`reverse(min(...))` + RAM EMEA 0.90–0.94（INEFF-76）；同集双视野融合无增益（INEFF-56）。

### 配置分布观察（经验倾向，需复验）
- 本类无单独设置分布；GLB 全局 95.9% decay=0、95.8% SUBINDUSTRY、96.7% truncation=0.06，本类 FULL 仅 19 条。正 decay、COUNTRY/RAM 在本类属稀疏探索区，以上仅为经验倾向，需复验。
