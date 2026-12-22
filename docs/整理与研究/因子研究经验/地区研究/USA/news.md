# USA / news

**研究机制**　新信息冲击、新闻数量与情绪分歧、信息衰减、覆盖偏差。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1000 | 26 | 0 | 26 | 2,548 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP200 | 26 | 0 | 26 | 2,548 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP2000 | 26 | 0 | 26 | 2,548 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP3000 | 26 | 2 | 24 | 2,548 | 46 | 2542 / 36 | 103 / 42 | 0 |
| TOP500 | 26 | 0 | 26 | 2,548 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOPSP500 | 26 | 0 | 26 | 2,548 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP3000 | `news81` | 1,666 | 1,666 |
| TOP3000 | `news84` | 1,510 | 1,510 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP3000 | `headline_news_count_normalized` | MATRIX | 121 | 7 |
| TOP3000 | `skew_secondary_sentiment_score_transfer` | MATRIX | 64 | 4 |
| TOP3000 | `headline_news_item_count` | MATRIX | 63 | 3 |
| TOP3000 | `news_item_count_transfer` | MATRIX | 158 | 2 |
| TOP3000 | `headline_sentiment_minimum` | MATRIX | 98 | 2 |

- 常用算子（主类别关联频次）　`ts_backfill` 2,578、`group_zscore` 1,611、`rank` 1,089、`min` 1,039、`group_rank` 575、`vec_avg` 510。
- FULL 失败项　`LOW_FITNESS` 13、`LOW_SHARPE` 13、`IS_LADDER_SHARPE` 12、`LOW_SUB_UNIVERSE_SHARPE` 2。
- 骨架数　96。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `58rnRMQn` | TOP3000 | 1.42 / 0.57 | 3.18 bp | 零记录 FAIL |
| `vRZYn88b` | TOP3000 | 1.26 / 0.47 | 2.75 bp | 零记录 FAIL |
| `YP8LZQbq` | TOP3000 | 1.31 / 0.48 | 2.64 bp | 零记录 FAIL |

## 待验证方向

- 围绕新信息冲击、新闻数量与情绪分歧、信息衰减、覆盖偏差选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP1000 | `news46` | 91 | 0.9847 / 1.0 |
| TOP1000 | `news36` | 29 | 0.9558 / 1.0 |
| TOP200 | `news46` | 91 | 0.9847 / 1.0 |
| TOP200 | `news36` | 29 | 0.9558 / 1.0 |
| TOP2000 | `news46` | 91 | 0.9847 / 1.0 |
| TOP2000 | `news36` | 29 | 0.9558 / 1.0 |
| TOP3000 | `news46` | 91 | 0.9847 / 1.0 |
| TOP3000 | `news36` | 29 | 0.9558 / 1.0 |
| TOP500 | `news46` | 91 | 0.9847 / 1.0 |
| TOP500 | `news36` | 29 | 0.9558 / 1.0 |
| TOPSP500 | `news46` | 91 | 0.9847 / 1.0 |
| TOPSP500 | `news36` | 29 | 0.9558 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)

## 历史回测与优化实证补充

> 独立快照补充，不改写上文。快照边界：证据包无统一 `generated_at`，以包内最新时间戳 `2026-12-15T08:40:04Z` 为参考上界；口径为 `category_stats`/优化台账聚合，失败项多标签计数，台账含跨区或跨组合条目。

### 1. 去重后的历史实测规模
- **全局覆盖与台账**：主表 TOP3000 32,273 任务（QUICK 27,055/FULL 4,120）；16 类解析 30,573；EFF 21/INEFF 28；单轴父子 263 对（14 改善/219 恶化）；`synced_guangzhou` 去重 19,118 Alpha（Sh≥1.25 582、Double-2 3）；`alphaforge_v4_runs` 0。
- **news 本类**：解析 2,578（QUICK 2,542 / FULL 36；Sh≥0.80 103、Sh≥1.25 42；Double-2 0）。

### 2. 高频 FULL 失败项分布（真实计数排序）
- `LOW_FITNESS` 13 → `LOW_SHARPE` 13 → `IS_LADDER_SHARPE` 12 → `LOW_SUB_UNIVERSE_SHARPE` 2。

### 3. 已验证有效/无效杠杆
- **证据边界**：台账未收录 USA `news81`/`news84` 主类的独立 EFF/INEFF 条目；以下仅列邻近新闻证据与跨类机制，迁移到本类前需复验，避免把 `news_sentiment_dl` 等归入 `other` 类的结果误记为本类。
- **邻近反例**：EUR/`news85` 72 条（含 8 条双支）0 条 ≥0.80、最高 0.55（INEFF-43）；大范围盲扫含 `news_sentiment_dl`/`news_sentiment_nlp` 等文本集，约 80 条仅少量弱信号（INEFF-89）。
- **可迁移 EFF 假设（未在本类验证）**：融合后置 `ts_decay_linear(...,22)`（EFF-01）、临界 PC 区 L6 `tail(0.25,0.75,0.5)`（EFF-02）、低拥挤跨集 + `vector_neut`（EFF-04）、单轴 `ts_target_tvr_decay(0.08)`（EFF-06）可优先做单轴对照。
- **通用反例**：`tail(newval=0)` 后外包 `hump`（INEFF-01）、多轴同改（INEFF-02）、≤30d 高换手重衰减（INEFF-10）、同参 QUICK→FULL 不改数值（INEFF-33/35）均须规避。

### 4. 配置分布观察（经验倾向，需复验）
- 证据包未给 news 主类独立设置分布；本类 FULL 失败集中于 `LOW_FITNESS`/`LOW_SHARPE`/`IS_LADDER_SHARPE`，提示单类信号偏弱，宜先验证时序模板与正交辅支。
- **经验倾向，需复验**：全局队列以 `decay=0`（29,718）、`SUBINDUSTRY`（22,838）、`maxTrade=ON`（19,309）、`truncation=0.06`（19,580）、`nanHandling=OFF`（19,669）、`pasteurization=ON`（30,573）为主，属历史搜索偏好，不能外推为本类最优。
