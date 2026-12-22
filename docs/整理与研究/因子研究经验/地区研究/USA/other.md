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

## 历史回测与优化实证补充

> 独立快照补充，不改写上文。快照边界：证据包无统一 `generated_at`，以包内最新时间戳 `2026-12-15T08:40:04Z` 为参考上界；口径为 `category_stats`/优化台账聚合，失败项多标签计数，台账含跨区或跨组合条目。

### 1. 去重后的历史实测规模
- **全局覆盖与台账**：主表 TOP3000 32,273 任务（QUICK 27,055/FULL 4,120）；16 类解析 30,573；EFF 21/INEFF 28；单轴父子 263 对（14 改善/219 恶化）；`synced_guangzhou` 去重 19,118 Alpha（Sh≥1.25 582、Double-2 3）；`alphaforge_v4_runs` 0。
- **other 本类**：解析 2,693（QUICK 2,431 / FULL 262；Sh≥0.80 161、Sh≥1.25 53；Double-2 0）。

### 2. 高频 FULL 失败项分布（真实计数排序）
- `LOW_FITNESS` 233 → `LOW_SHARPE` 233 → `LOW_2Y_SHARPE` 216 → `LOW_SUB_UNIVERSE_SHARPE` 111 → `HIGH_TURNOVER` 32 → `CONCENTRATED_WEIGHT` 16。

### 3. 已验证有效/无效杠杆
- **EFF 双类融合**：`other545` 作为 0-OS 第二类腿，与期权偏度做 `min(rank,rank)`，外接 `quantile(cauchy)` + `RAM`/`STATISTICAL`；TOP2000 RAM 的 `78vOeL8L` 为 Sh 1.78/Fit 1.75/Margin 19.3bp/SC 0.1739/PC 0.6504，TOP3000 STAT 的 `1YlvrNqW` 为 1.91/1.71/16.0bp/SC 0.2546/PC 0.6910，PC≥0.70 均为 0（EFF-82）。
- **EFF 跨类组合线索**：台账 `EFF-90` 将 `oth566`、`close_return_quantile_1_1day`、`market_relevance_score_16`、`us_short_sale`、`mfrp` 等 0-FAIL 非期权腿做跨类融合，配 `STATISTICAL`/`RAM` + `quantile(gaussian)`；但该条指标与结论字段为空，只能作候选方向，不能视为已验证增益。
- **INEFF 单集文本/嵌入**：`earningscall_embed` 0/48 达 0.80（maxSh 0.40、maxMgn 1.32bp），`ai_news_scores` 0/64（maxSh 0.48），`other496` 0/64（maxSh 0.56）；单集文本嵌入在默认模板下无独立 Alpha（INEFF-32）。
- **INEFF 低命中与弱单支**：`other596` 64 条 QUICK 0 条 ≥0.80、最高 0.37（INEFF-43）；盲扫约 80 条文本/维基/治理/新入库集仅少量弱信号，`other545` 单独 Sh 0.78，但作为第二类腿可融合成功（INEFF-89 → EFF-82）。
- **通用反例**：`tail(newval=0)` 后外包 `hump`（INEFF-01）、多轴同改（INEFF-02）、≤30d 高换手重衰减（INEFF-10）、同参 QUICK→FULL 不改数值（INEFF-33/35）均不因换类而失效。

### 4. 配置分布观察（经验倾向，需复验）
- 案例可见：`other545` 更依赖严格双类融合 + `quantile(cauchy)` + `RAM`/`STATISTICAL`；跨类组合线索用 `STATISTICAL`/`RAM` + `quantile(gaussian)`；单集嵌入/情绪类在默认模板下命中低。
- **经验倾向，需复验**：全局队列以 `decay=0`（29,718）、`SUBINDUSTRY`（22,838）、`maxTrade=ON`（19,309）、`truncation=0.06`（19,580）、`nanHandling=OFF`（19,669）为主，属历史搜索偏好，不能外推为本类最优配置。
