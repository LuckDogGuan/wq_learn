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
