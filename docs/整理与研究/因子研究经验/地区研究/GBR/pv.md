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
