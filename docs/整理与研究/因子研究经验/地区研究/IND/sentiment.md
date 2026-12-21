# IND / sentiment

**研究机制**　方向一致性、事件密度、情绪异常和短期反转/延续。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP500 | 4 | 2 | 2 | 251 | 4 | 128 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP500 | `news_sentiment_transfer` | 79 | 79 |
| TOP500 | `sentiment21` | 66 | 66 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP500 | `news_article_count` | MATRIX | 53 | 0 |
| TOP500 | `snt21_2neg_conf_low` | MATRIX | 41 | 0 |
| TOP500 | `news_sentiment_score` | VECTOR | 26 | 0 |
| TOP500 | `snt21_2neg_conf_up` | MATRIX | 25 | 0 |

- 常用算子（主类别关联频次）　`ts_backfill` 128、`group_zscore` 56、`ts_zscore` 47、`group_rank` 35、`vec_avg` 33、`ts_mean` 28。
- FULL 失败项　未记录。
- 骨架数　48。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。


## 待验证方向

- 围绕方向一致性、事件密度、情绪异常和短期反转/延续选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP500 | `sentiment23` | 105 | 0.7028 / 0.9507 |
| TOP500 | `sentiment26` | 18 | 0.5318 / 0.7202 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
- [该地区及低覆盖类别的 Guangzhou Alpha 实证与探索缺口](../../对话审计/小区与低覆盖类别复盘.md)
