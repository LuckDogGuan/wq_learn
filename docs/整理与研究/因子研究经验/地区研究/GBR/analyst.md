# GBR / analyst

**研究机制**　预期修正、预测期限滚动、向量分歧及意见覆盖变化。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP700 | 19 | 3 | 16 | 3,993 | 11 | 233 / 0 | 44 / 16 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP700 | `analyst47` | 143 | 143 |
| TOP700 | `analyst9` | 134 | 134 |
| TOP700 | `analyst48` | 56 | 56 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP700 | `anl47_indicator` | MATRIX | 143 | 23 |
| TOP700 | `anl9_consensusv2span_dataitemvalue` | VECTOR | 51 | 0 |
| TOP700 | `anl9_consensusv2span_effectivetime` | VECTOR | 51 | 0 |
| TOP700 | `anl48_bbpdiip` | VECTOR | 43 | 0 |
| TOP700 | `anl9_consensusv2span_incomeebt_dataitemvalue` | VECTOR | 30 | 0 |

- 常用算子（主类别关联频次）　`ts_backfill` 233、`vec_avg` 183、`group_zscore` 117、`group_rank` 86、`group_cartesian_product` 68、`ts_decay_linear` 51。
- FULL 失败项　未记录。
- 骨架数　79。最高频结构 `min(rank(group_zscore(ts_backfill(vec_avg(F1),NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `6XZq9MqJ` | TOP700 | 1.35 / 0.76 | 8.40 bp | 零记录 FAIL |
| `pwxzl51o` | TOP700 | 1.41 / 0.86 | 8.35 bp | 零记录 FAIL |
| `1YOmXEEM` | TOP700 | 1.32 / 0.55 | 3.52 bp | 零记录 FAIL |

## 待验证方向

- 围绕预期修正、预测期限滚动、向量分歧及意见覆盖变化选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP700 | `analyst7` | 502 | 0.7526 / 1.0 |
| TOP700 | `analyst93` | 100 | 0.5926 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
- [该地区及低覆盖类别的 Guangzhou Alpha 实证与探索缺口](../../对话审计/小区与低覆盖类别复盘.md)

## 历史回测与优化实证补充

- 口径与时间边界：聚合历史证据（`全局覆盖` CSV、优化台账、`synced_guangzhou` 去重筛选、单轴父子对照）；统一快照时间未标注，`EFF-56` 记 2026-12-08 16:45 CST。**历史指标仅作线索，不等同现行终检**，复跑前须重查平台检查与相关性；区域汇总见 [README](README.md)。

### 去重后的历史实测规模（`analyst` 口径）

| 口径 | 数值 | 说明 |
|---|---:|---|
| 全局覆盖主库可解析 | 237 | 证据包 QUICK 233 / FULL 4；本页《当前覆盖》记 233 / 0，差异保留原表待核 |
| FULL 失败明细 | 0 | `top_full_failures` 为空；FULL 仅 4 条，不代表通过 |
| 优化台账 EFF / INEFF | 0 专属 / 2 涉及 | `analyst47` 作为 `EFF-56`、`INEFF-57` 的 GBR 叠加组件出现，无本类目单独受控条目 |
| 单轴父子对照 | 1 组涉及本页条目 | 子样本 `1YOmXEEM`（decay，Sh 1.60→1.32）见于下方历史表 |
| `synced_guangzhou` 去重 Alpha | 609（区域） | 区域 Sh≥1.25 38、Double-2 0；类目级未单列 |

### 高频 FULL 失败项（按真实计数排序）

- 证据包未记录本类目 FULL 失败项计数（`top_full_failures` 为空）；4 条 FULL 样本不构成分布（233 条停在 QUICK），需按现行终检补样复跑。

### 已验证有效/无效杠杆

| 编号 / 样本 | 受控结论 |
|---|---|
| `EFF-56`（`analyst47` 叠加分支） | GBR `imbalance5 × earnings_sent_matrix` 叠加族含 `+analyst47` 分支，但未给出 `analyst` 单独贡献或单轴对照，不作为本类目有效证据 |
| `INEFF-57`（叠加组） | GBR 20 条 FULL 严格口径 `RA_PASS=0/20`，叠加组未放大通过数；`analyst47` 贡献同样未拆分 |
| 单轴 `wp3Xpnal→1YOmXEEM`（同页 Sh=1.32 / Fit=0.55） | `decay` 单轴：Sh 1.60 → 1.32（Δ-0.28），负向；父本类别未在包内标注 |

- 结论：暂无受控台账归因，待单轴实测补充（`analyst47` 单独加权与覆盖 / 分歧字段的单轴对照）。

### 配置分布观察（经验倾向，需复验）

| 维度 | 历史分布（区域 n=4,623） | 观察（经验倾向，需复验） |
|---|---|---|
| 中性化 | SUBINDUSTRY 4,605；RAM 10；CROWDING 4；其余各 1 | 历史几乎全 SUBINDUSTRY；本类目无分轴样本 |
| Decay | 0: 4,598；4: 20；5: 3；10: 2 | 唯一涉本类目的单轴样本调 decay 走弱，倾向保持 0，需复验 |
| Truncation | 0.06: 4,549；0.04: 73；0.08: 1 | 类目内无单列分布，0.06 仅为历史默认事实，非因果 |
| Universe | TOP700 | 仅 TOP700，其他 Universe 未实测 |

- 建议：先补 FULL 样本，再做 `analyst47` 权重与中性化 / decay 的单轴对照。
