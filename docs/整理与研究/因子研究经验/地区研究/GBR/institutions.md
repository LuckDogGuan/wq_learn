# GBR / institutions

**研究机制**　机构持仓变化、流量与持仓总量之比、机构意见异质性。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP700 | 5 | 2 | 3 | 66 | 29 | 528 / 3 | 36 / 4 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP700 | `fund_holdings_panel` | 706 | 706 |
| TOP700 | `institutions6` | 143 | 143 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP700 | `boundary_transaction_total` | VECTOR | 82 | 3 |
| TOP700 | `boundary_transaction_total_active` | VECTOR | 83 | 2 |
| TOP700 | `large_trade_count_50bps` | VECTOR | 174 | 0 |
| TOP700 | `boundary_transaction_usd_value` | VECTOR | 51 | 0 |
| TOP700 | `boundary_transaction_usd_value_active` | VECTOR | 51 | 0 |

- 常用算子（主类别关联频次）　`ts_backfill` 531、`vec_avg` 481、`group_zscore` 371、`rank` 245、`min` 239、`ts_decay_linear` 125。
- FULL 失败项　未记录。
- 骨架数　52。最高频结构 `min(rank(group_zscore(ts_backfill(vec_avg(F1),NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `1YOmXEEM` | TOP700 | 1.32 / 0.55 | 3.52 bp | 零记录 FAIL |
| `2r9ZOGlY` | TOP700 | 1.47 / 0.49 | 2.24 bp | 零记录 FAIL |

## 待验证方向

- 围绕机构持仓变化、流量与持仓总量之比、机构意见异质性选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP700 | `institutions4` | 6 | 0.39 / 1.0 |
| TOP700 | `institutions1` | 7 | 0.3118 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
- [该地区及低覆盖类别的 Guangzhou Alpha 实证与探索缺口](../../对话审计/小区与低覆盖类别复盘.md)

## 历史回测与优化实证补充

- 口径与时间边界：聚合历史证据（`全局覆盖` CSV、优化台账、`synced_guangzhou` 去重筛选、单轴父子对照）；统一快照时间未标注，`EFF-56` 记 2026-12-08 16:45 CST。**历史指标仅作线索，不等同现行终检**，复跑前须重查平台检查与相关性；区域汇总见 [README](README.md)。

### 去重后的历史实测规模（`institutions` 口径）

| 口径 | 数值 | 说明 |
|---|---:|---|
| 全局覆盖主库可解析 | 531 | QUICK 528 / FULL 3；与本页《当前覆盖》一致 |
| FULL 失败明细 | 0 | `top_full_failures` 为空；FULL 仅 3 条，覆盖极低，不代表通过 |
| 优化台账 EFF / INEFF | 0 / 0 | 无本类目专属条目；`INEFF-57` 叠加组中的 `insider_matrix` 数据集归 `other`，不属本类目 |
| 单轴父子对照 | 2 组涉及本页条目 | 子样本 `2r9ZOGlY`（simulationMode）、`1YOmXEEM`（decay）均见于下方历史表 |
| `synced_guangzhou` 去重 Alpha | 609（区域） | 区域 Sh≥1.25 38、Double-2 0；类目级未单列 |

### 高频 FULL 失败项（按真实计数排序）

- 证据包未记录本类目 FULL 失败项计数（`top_full_failures` 为空）；仅 3 条 FULL 进入过检查（528 条停在 QUICK），样本不足以形成失败分布，须按现行终检补样复跑。

### 已验证有效/无效杠杆

| 编号 / 样本 | 受控结论 |
|---|---|
| 单轴 `3q1gqM7g→2r9ZOGlY`（同页 Sh=1.47 / Fit=0.49） | `simulationMode` 单轴：Sh 1.66 → 1.47（Δ-0.19），负向 |
| 单轴 `wp3Xpnal→1YOmXEEM`（同页 Sh=1.32 / Fit=0.55） | `decay` 单轴：Sh 1.60 → 1.32（Δ-0.28），负向 |
| 区域单轴汇总 | 6 组中 5 恶化、0 改善；轴分布 decay 4、simulationMode 2；父本类别未在包内标注 |

- 结论：本类目两条历史 FULL 条目均被单轴对照证伪（改 `simulationMode` 与调 `decay` 均走弱），暂未发现正杠杆；暂无受控台账归因（EFF/INEFF 为 0），待单轴实测补充中性化 / truncation / Universe 对照。

### 配置分布观察（经验倾向，需复验）

| 维度 | 历史分布（区域 n=4,623） | 观察（经验倾向，需复验） |
|---|---|---|
| 中性化 | SUBINDUSTRY 4,605；RAM 10；CROWDING 4；其余各 1 | 历史几乎全 SUBINDUSTRY；本类目 528 条 QUICK 基本未分轴验证 |
| Decay | 0: 4,598；4: 20；5: 3；10: 2 | 本类目单轴样本显示调 decay 走弱，倾向保持 0，需复验 |
| Truncation | 0.06: 4,549；0.04: 73；0.08: 1 | 类目内无单列分布，0.06 仅为历史默认事实，非因果 |
| Universe | TOP700 | 仅 TOP700，其他 Universe 未实测 |

- 建议：本类目 FULL 仅 3 条、QUICK 528 条，先补 FULL 覆盖与设置单轴对照，再评估配置杠杆。
