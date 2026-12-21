# USA / other

**研究机制**　先从数据集说明识别机制，分别验证数值、覆盖及与现有因子独立性。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1000 | 56 | 0 | 56 | 9,203 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP200 | 56 | 0 | 56 | 9,203 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP2000 | 56 | 0 | 56 | 9,203 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP3000 | 56 | 9 | 47 | 9,203 | 107 | 2431 / 262 | 161 / 53 | 0 |
| TOP500 | 56 | 0 | 56 | 9,203 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOPSP500 | 56 | 0 | 56 | 9,203 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP3000 | `news_sentiment_dl` | 2,279 | 2,279 |
| TOP3000 | `ai_news_scores` | 432 | 432 |
| TOP3000 | `finnews_nlp_scores` | 104 | 104 |
| TOP3000 | `forum_sentiment` | 96 | 96 |
| TOP3000 | `news_sentiment_nlp` | 80 | 80 |
| TOP3000 | `mmp_nlp_sentiment` | 64 | 64 |
| TOP3000 | `other596` | 64 | 64 |
| TOP3000 | `earningscall_embed` | 48 | 48 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP3000 | `mean_negative_word_sentiment_mtnews` | VECTOR | 77 | 12 |
| TOP3000 | `negative_sentiment_peak_value_3` | 待核 | 90 | 11 |
| TOP3000 | `max_positive_word_sentiment_inferess` | VECTOR | 154 | 2 |
| TOP3000 | `avg_syllables_per_word_djnews` | VECTOR | 113 | 2 |
| TOP3000 | `avg_words_per_sentence_inferess` | VECTOR | 100 | 2 |

- 常用算子（主类别关联频次）　`ts_backfill` 2,693、`vec_avg` 1,913、`group_zscore` 1,383、`group_rank` 934、`rank` 711、`min` 655。
- FULL 失败项　`LOW_FITNESS` 233、`LOW_SHARPE` 233、`LOW_2Y_SHARPE` 216、`LOW_SUB_UNIVERSE_SHARPE` 111、`HIGH_TURNOVER` 32。
- 骨架数　80。最高频结构 `min(rank(group_zscore(ts_backfill(vec_avg(F1),NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `9q8Nm2KK` | TOP3000 | 1.25 / 0.73 | 6.83 bp | 零记录 FAIL |
| `LLE0r2qv` | TOP3000 | 1.31 / 0.68 | 5.36 bp | 零记录 FAIL |
| `YP8lZ8QM` | TOP3000 | 1.44 / 0.6 | 3.48 bp | 零记录 FAIL |

## 待验证方向

- 围绕先从数据集说明识别机制，分别验证数值、覆盖及与现有因子独立性选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP1000 | `other566` | 51 | 1.0 / 1.0 |
| TOP1000 | `other635` | 9 | 0.9929 / 1.0 |
| TOP200 | `other566` | 51 | 1.0 / 1.0 |
| TOP200 | `other635` | 9 | 0.9929 / 1.0 |
| TOP2000 | `other566` | 51 | 1.0 / 1.0 |
| TOP2000 | `other635` | 9 | 0.9929 / 1.0 |
| TOP3000 | `other566` | 51 | 1.0 / 1.0 |
| TOP3000 | `other635` | 9 | 0.9929 / 1.0 |
| TOP500 | `other566` | 51 | 1.0 / 1.0 |
| TOP500 | `other635` | 9 | 0.9929 / 1.0 |
| TOPSP500 | `other566` | 51 | 1.0 / 1.0 |
| TOPSP500 | `other635` | 9 | 0.9929 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
