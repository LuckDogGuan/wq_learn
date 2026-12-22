# IND / other

**研究机制**　先从数据集说明识别机制，分别验证数值、覆盖及与现有因子独立性。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP500 | 20 | 1 | 19 | 1,100 | 4 | 0 / 27 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP500 | `ai_news_scores` | 27 | 27 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP500 | `negative_score_median_value_4` | MATRIX | 10 | 0 |
| TOP500 | `negative_score_minimum_value_4` | MATRIX | 8 | 0 |
| TOP500 | `negative_score_maximum_value_2` | MATRIX | 5 | 0 |
| TOP500 | `negative_score_median_value_5` | MATRIX | 4 | 0 |

- 常用算子（主类别关联频次）　`ts_backfill` 27、`ts_mean` 18、`group_rank` 10、`reverse` 10、`ts_zscore` 10、`ts_decay_linear` 9。
- FULL 失败项　`LOW_2Y_SHARPE` 27、`LOW_FITNESS` 27、`LOW_SHARPE` 27、`LOW_ROBUST_UNIVERSE_SHARPE` 25、`CONCENTRATED_WEIGHT` 24。
- 骨架数　11。最高频结构 `group_neutralize(ts_rank(ts_decay_linear(ts_backfill(F1,NUM),NUM),NUM),group_or_constant)`。


## 待验证方向

- 围绕先从数据集说明识别机制，分别验证数值、覆盖及与现有因子独立性选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP500 | `mmp_nlp_sentiment` | 521 | 0.9593 / 1.0 |
| TOP500 | `other323` | 11 | 0.9996 / 0.9507 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)

## 历史回测与优化实证补充

> 口径与时间边界：取自历史回测证据包；包内无起止日期，时间边界为**截至快照时点 2026-12-22 13:24:39 的历史累计**；品类切片按已观测表达式计，可跨类别重复。区域总账见 [README](README.md)。

### 1) 去重后的历史实测规模

- 本品类观测：27 条，全部 FULL（QUICK 0），TOP500，均落在 `ai_news_scores`（含广州旧库/ARC 27 条）。
- 全局覆盖（主库任务级，TOP500）：总任务 9,993；QUICK 929 / FULL 36；未观测 36；跳过 8,992。
- 优化台账 EFF / INEFF：0 / 0（区域总账，未按品类拆分）。
- 单轴父子对照：区域 4 组（改善 ≥ +0.05 共 0 组、恶化 ≤ -0.05 共 1 组），未按品类拆分。
- `synced_guangzhou` 去重 Alpha：区域 27 条（Sh ≥ 1.25 为 0、Double-2 为 0）；与本类 27 条 FULL 数量一致，但证据包未给 ID 交集，不作等同。

### 2) 高频 FULL 失败项分布（27 条 FULL，合计 147 次失败检查，单条可命中多项）

| 失败项 | 次数 | 占本类 FULL |
|---|---:|---:|
| LOW_2Y_SHARPE | 27 | 100% |
| LOW_FITNESS | 27 | 100% |
| LOW_SHARPE | 27 | 100% |
| LOW_ROBUST_UNIVERSE_SHARPE | 25 | 92.6% |
| CONCENTRATED_WEIGHT | 24 | 88.9% |
| LOW_SUB_UNIVERSE_SHARPE | 17 | 63.0% |

- 2Y Sharpe、Fitness、Sharpe 三项 27/27 全集命中，属系统性未达标；`CONCENTRATED_WEIGHT` 24/27、`LOW_SUB_UNIVERSE_SHARPE` 17/27 指向权重集中与子样本失效，应优先排查结构、样本覆盖与集中度，而非逐个调参。

### 3) 已验证有效 / 无效杠杆

- 本类无台账归因条目（EFF 0 / INEFF 0），区域 4 组单轴对照未拆分到品类。
- 结论：**暂无受控台账归因，待单轴实测补充**。

### 4) 配置分布观察（经验倾向，需复验）

- 区域 960 条可解析记录中：neutralization=SUBINDUSTRY、pasteurization=ON、maxPosition=UNKNOWN 均为 960（单点 100%，无对照）。
- maxTrade=OFF、nanHandling=ON、testPeriod=UNKNOWN 各 27 条，与本类 FULL 27 条同数，疑同批旧记录，需核 ID 交集；三者同步变化，共线不可单独归因。
- decay=0 占 958、truncation=0.06 占 932，主要为模板默认与批量惯性；上述均属「经验倾向，需复验」。
