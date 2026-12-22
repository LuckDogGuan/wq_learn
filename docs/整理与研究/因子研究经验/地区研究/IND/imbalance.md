# IND / imbalance

**研究机制**　方向与订单不平衡强度、规模归一、流动性依赖与均值回归。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP500 | 1 | 1 | 0 | 2 | 2 | 81 / 4 | 35 / 19 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP500 | `imbalance5` | 100 | 100 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP500 | `imb5_score` | MATRIX | 48 | 19 |
| TOP500 | `imb5_mktcap` | MATRIX | 54 | 0 |

- 常用算子（主类别关联频次）　`ts_backfill` 85、`group_zscore` 47、`rank` 29、`min` 27、`ts_zscore` 24、`group_rank` 18。
- FULL 失败项　`LOW_ROBUST_UNIVERSE_SHARPE` 4。
- 骨架数　26。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `YP8lP5Gv` | TOP500 | 1.58 / 1.29 | 30.00 bp | LOW_ROBUST_UNIVERSE_SHARPE |
| `omRP1wxv` | TOP500 | 1.64 / 1.36 | 26.76 bp | LOW_ROBUST_UNIVERSE_SHARPE |
| `88VGKYpv` | TOP500 | 1.68 / 1.38 | 21.85 bp | LOW_ROBUST_UNIVERSE_SHARPE |

## 待验证方向

- 围绕方向与订单不平衡强度、规模归一、流动性依赖与均值回归选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)
- [该地区及低覆盖类别的 Guangzhou Alpha 实证与探索缺口](../../对话审计/小区与低覆盖类别复盘.md)

## 历史回测与优化实证补充

> 口径与时间边界：取自历史回测证据包；包内无起止日期，时间边界为**截至快照时点 2026-12-22 13:24:39 的历史累计**；品类切片按已观测表达式计，可跨类别重复。区域总账见 [README](README.md)。

### 1) 去重后的历史实测规模

- 本品类观测：85 条（QUICK 81 / FULL 4），TOP500；Sh ≥ 0.80 共 35 条、Sh ≥ 1.25 共 19 条、Double-2 为 0；数据集 `imbalance5` 广州观测 100 条（含旧库/ARC 100）。
- 全局覆盖（主库任务级，TOP500）：总任务 9,993；QUICK 929 / FULL 36；未观测 36；跳过 8,992。
- 优化台账 EFF / INEFF：0 / 0（区域总账，未按品类拆分）。
- 单轴父子对照：区域 4 组（改善 ≥ +0.05 共 0 组、恶化 ≤ -0.05 共 1 组；轴为 decay 2、simulationMode 1、truncation 1），未按品类拆分。
- `synced_guangzhou` 去重 Alpha：区域 27 条（全局 Sh ≥ 1.25 为 0、Double-2 为 0），证据包未给出本类去重计数。

### 2) 高频 FULL 失败项分布（4 条 FULL，合计 4 次失败检查）

| 失败项 | 次数 | 占本类 FULL |
|---|---:|---:|
| LOW_ROBUST_UNIVERSE_SHARPE | 4 | 100% |

- 4/4 全集命中，本类 FULL 唯一卡点为跨 Universe 稳健性；结合「历史改善线索」中 3 条 Sharpe 1.58–1.68、Margin 21.85–30 bp 记录仍卡同一项，说明仅抬高单 Universe Sharpe 不足以过检，需对子样本/多 Universe 稳健性做单轴实测。
- 特征观察（非受控，属「经验倾向，需复验」）：`imb5_score` 48 条中 19 条达 Sh ≥ 1.25，`imb5_mktcap` 54 条中 0 条，Sharpe 信号集中于 score。

### 3) 已验证有效 / 无效杠杆

- 本类无台账归因条目（EFF 0 / INEFF 0）；区域共享的 1 组恶化对照未标注品类。
- 结论：**暂无受控台账归因，待单轴实测补充**。

### 4) 配置分布观察（经验倾向，需复验）

- 区域 960 条可解析记录呈模板集中：SUBINDUSTRY 960、pasteurization=ON 960、maxPosition=UNKNOWN 960；decay=0 共 958、truncation=0.06 共 932。
- 本类未单独记录配置切片；沿用区域分布仅作「经验倾向，需复验」，不能据此认定 0 衰减或 0.06 截断最优。
