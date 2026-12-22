# GBR / pv

**研究机制**　价格动量与反转、量价协同、流动性、波动和交易成本。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP700 | 16 | 2 | 14 | 2,800 | 168 | 3345 / 3 | 186 / 19 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP700 | `pattern_scores` | 3,452 | 3,452 |
| TOP700 | `pv29` | 87 | 87 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP700 | `common_gap_up_mean_simscore_lookback120` | MATRIX | 47 | 16 |
| TOP700 | `avg_similarity_downward_symmetrical_triangle` | MATRIX | 41 | 1 |
| TOP700 | `avg_similarity_continuation_rising_wedge_120` | MATRIX | 34 | 1 |
| TOP700 | `downward_gap_break_max_similarity_40d` | MATRIX | 5 | 1 |
| TOP700 | `adaptive_similarity_upward_gap_pattern` | MATRIX | 77 | 0 |

- 常用算子（主类别关联频次）　`ts_backfill` 3,348、`group_zscore` 1,920、`rank` 1,167、`min` 1,078、`ts_zscore` 842、`ts_decay_linear` 764。
- FULL 失败项　未记录。
- 骨架数　29。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `1Ylk8moJ` | TOP700 | 1.28 / 0.73 | 8.68 bp | 零记录 FAIL |
| `mL0wnjdx` | TOP700 | 1.42 / 0.86 | 8.56 bp | 零记录 FAIL |
| `Wjo12J2x` | TOP700 | 1.53 / 0.96 | 7.98 bp | 零记录 FAIL |

## 待验证方向

- 围绕价格动量与反转、量价协同、流动性、波动和交易成本选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP700 | `pv30` | 240 | 0.8274 / 1.0 |
| TOP700 | `pv109` | 26 | 0.3319 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
- [该地区及低覆盖类别的 Guangzhou Alpha 实证与探索缺口](../../对话审计/小区与低覆盖类别复盘.md)

## 历史回测与优化实证补充

- 口径与时间边界：聚合历史证据（`全局覆盖` CSV、优化台账、`synced_guangzhou` 去重筛选、单轴父子对照）；统一快照时间未标注，`EFF-56` 记 2026-12-08 16:45 CST。**历史指标仅作线索，不等同现行终检**，复跑前须重查平台检查与相关性；区域汇总见 [README](README.md)。

### 去重后的历史实测规模（`pv` 口径）

| 口径 | 数值 | 说明 |
|---|---:|---|
| 全局覆盖主库可解析 | 3,348 | QUICK 3,345 / FULL 3；占区域主库解析量 3,348 / 4,623 |
| FULL 失败明细 | 0 | `top_full_failures` 为空；FULL 仅 3 条，不代表通过 |
| 优化台账 EFF / INEFF | 0 / 0 | 无 `pv` 专属条目；`EFF-56`、`INEFF-57` 未引用 `pattern_scores` / `pv29` |
| 单轴父子对照 | 0 组 | 区域 6 组对照未归因到本类目 |
| `synced_guangzhou` 去重 Alpha | 609（区域） | 区域 Sh≥1.25 38、Double-2 0；类目级未单列 |

### 高频 FULL 失败项（按真实计数排序）

- 证据包未记录本类目 FULL 失败项计数（`top_full_failures` 为空）；3,348 条中仅 3 条 FULL，历史以 QUICK 为主，失败项分布待补 FULL 后统计。

### 已验证有效/无效杠杆

- 暂无受控台账归因，待单轴实测补充：本类目无 EFF/INEFF，也不在 6 组单轴父子对照内。
- 历史候选仅作线索：`Wjo12J2x`（Sh 1.53 / Fit 0.96，Margin 7.98 bp）、`mL0wnjdx`（Sh 1.42 / Fit 0.86，Margin 8.56 bp）为高分 FULL 样本，未做受控变体对照。
- 跨类背景：本区 `pv` 与其他类别共现频繁（`institutions+pv` 342、`model+pv` 237、`news+pv` 114、`analyst+pv` 78、`insiders+pv` 78、`other+pv` 77、`pv+shortinterest` 43），复用前需验证独立性。

### 配置分布观察（经验倾向，需复验）

| 维度 | 历史分布（区域 n=4,623） | 观察（经验倾向，需复验） |
|---|---|---|
| 中性化 | SUBINDUSTRY 4,605；RAM 10；CROWDING 4；其余各 1 | 历史几乎全 SUBINDUSTRY；本类目无分轴样本 |
| Decay | 0: 4,598；4: 20；5: 3；10: 2 | 历史以 0 为主，类目内未单列 |
| Truncation | 0.06: 4,549；0.04: 73；0.08: 1 | 0.06 为事实标准；类目内无单列分布，非因果 |
| Universe | TOP700 | 仅 TOP700，证据包全量落在 TOP700 |

- 建议：`pv` 覆盖最广但几乎停在 QUICK，优先对 `pattern_scores` 做 FULL 补样与中性化 / decay / truncation 单轴对照。
