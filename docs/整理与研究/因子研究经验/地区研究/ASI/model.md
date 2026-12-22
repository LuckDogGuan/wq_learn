# ASI / model

**研究机制**　分值背后的经济定义、模型更新与尺度、残差及模型间同质性。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| MINVOL10M | 41 | 0 | 41 | 7,220 | 0 | 0 / 0 | 0 / 0 | 0 |
| MINVOL1M | 41 | 10 | 31 | 7,220 | 97 | 3241 / 546 | 1056 / 610 | 7 |
| TOP500 | 41 | 1 | 40 | 7,220 | 1 | 8 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| MINVOL1M | `multifactor_return_pred` | 1,400 | 1,569 |
| MINVOL1M | `global_seasonal_model` | 576 | 576 |
| MINVOL1M | `model25` | 474 | 474 |
| MINVOL1M | `ai_equity_alpha` | 440 | 440 |
| MINVOL1M | `price_signal_dl` | 288 | 288 |
| MINVOL1M | `model39` | 242 | 245 |
| MINVOL1M | `behavioral_signals` | 208 | 208 |
| MINVOL1M | `model307` | 170 | 170 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| MINVOL1M | `short_term_regime2_60d_single_quantile_pred` | 待核 | 272 | 225 |
| MINVOL1M | `short_term_60d_qtile5_class_pred` | 待核 | 72 | 48 |
| MINVOL1M | `ev_to_ebitda_relative_score` | MATRIX | 90 | 46 |
| MINVOL1M | `analyst_120d_single_quantile_pred` | 待核 | 117 | 37 |
| MINVOL1M | `industry_value_momentum_rank_float` | 待核 | 49 | 34 |

- 常用算子（主类别关联频次）　`ts_backfill` 3,795、`group_rank` 2,267、`ts_decay_linear` 1,699、`reverse` 1,622、`ts_mean` 1,335、`group_zscore` 1,313。
- FULL 失败项　`LOW_ASI_JPN_SHARPE` 492、`LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO` 437、`LOW_ROBUST_UNIVERSE_RETURNS` 429、`LOW_SHARPE` 185、`LOW_FITNESS` 184。
- 骨架数　144。最高频结构 `group_rank(ts_decay_linear(ts_backfill(F1,NUM),NUM),group_or_constant)`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `78Gqnr5O` | MINVOL1M | 1.77 / 1.59 | 45.60 bp | LOW_ASI_JPN_SHARPE、LOW_ROBUST_UNIVERSE_RETURNS |
| `rK0QQLzd` | MINVOL1M | 2.24 / 1.61 | 20.30 bp | LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO、LOW_ROBUST_UNIVERSE_RETURNS |
| `E5m3926J` | MINVOL1M | 2.25 / 1.56 | 19.85 bp | LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO、LOW_ROBUST_UNIVERSE_RETURNS |

## 待验证方向

- 围绕分值背后的经济定义、模型更新与尺度、残差及模型间同质性选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| MINVOL10M | `global_seasonal_model` | 681 | 0.9991 / 1.0 |
| MINVOL10M | `model36` | 43 | 0.9746 / 1.0 |
| MINVOL1M | `model36` | 43 | 0.9746 / 1.0 |
| MINVOL1M | `model28` | 125 | 0.9705 / 1.0 |
| TOP500 | `global_seasonal_model` | 681 | 0.9991 / 1.0 |
| TOP500 | `model36` | 43 | 0.9746 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)

## 历史回测与优化实证补充

> 快照与口径：证据包 [ASI.json](../../../../../.scratch/region_evidence/ASI.json)（写入 2026-12-22 13:24，案例正文可考至 2026-12-14）。上文原表与原数字保留；本节取去重快照口径，FULL 失败项按「Alpha×检查项」可重复计数。

**1) 去重后实测规模**

| 指标 | 数值 | 口径 |
|---|---:|---|
| 全局覆盖 | 12,774 | QUICK 8,324 / FULL 696 / 未观测 421 / 跳过 3,324（MINVOL1M 12,766 + TOP500 8） |
| model 类别 | 3,795 | QUICK 3,249、FULL 546、Sh≥0.80 1,056、Sh≥1.25 610、Double-2 7（原表 QUICK 3,241 保留） |
| 台账 EFF / INEFF | 25 / 33 | 本类别直接相关 EFF 16（08/12/13/14/15/17/19/20/23/24/25/30/37/88/89/95）、INEFF 16（09/11/12/13/14/15/17/18/20/23/25/27/31/36/45/59） |
| 单轴父子对照 | 107 对 | 改善 ≥ +0.05 15 对、恶化 ≤ −0.05 77 对、带内 15 对 |
| `synced_guangzhou` 去重 Alpha | 4,923 | Sh≥1.25 613、Double-2 0；`alphaforge_v4_runs` 0 条 |

**2) 高频 FULL 失败项（真实计数降序）**

| 失败项 | 次数 |
|---|---:|
| `LOW_ASI_JPN_SHARPE` | 492 |
| `LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO` | 437 |
| `LOW_ROBUST_UNIVERSE_RETURNS` | 429 |
| `LOW_SHARPE` | 185 |
| `LOW_FITNESS` | 184 |
| `LOW_2Y_SHARPE` | 143 |

**3) 已验证有效 / 无效杠杆**

| 判定 | 机制与反例 | 案例 |
|---|---|---|
| 有效 | 60d/120d regime/quantile 预测：`multifactor_return_pred` QUICK 4 条 0-FAIL（N1KMgZao Sh=2.87/2Y=3.07/Fit=1.93）；`global_seasonal_model` 低换手 3.7%–7.9%、Margin 16–38bp | EFF-12、EFF-13 |
| 有效 | 延长衰减 d10→d15/22 + `tail(0.25,0.75,0.5)`：vRY0Wdva Sh=2.05/2Y=2.00/JPN=1.04/RobSh 90.7% PASS；e718lVlz Sh=1.86/JPN=1.01 | EFF-14、EFF-15、EFF-20 |
| 有效 | `if_else` 流动性门控：[0,1] 值域 false=0.5 使 pwWQ1QNb 达 Sh=2.47/JPN=1.17/RobSh=1.90；后收敛到 false=0.26–0.28、`rank(adv20)>0.38` | EFF-17、EFF-19、EFF-20 |
| 有效 | 低相关预检（100-OS SC + PC 直方图）：d59AaaMg SC=0.1405；MPgw26wL SC=0.5421、ge070=0；`ai_equity_alpha` 4 条 PC<0.62、SC<0.18 | EFF-23、EFF-24、EFF-30 |
| 无效 | ASI QUICK `fails=[]` 不等于 FULL 0-FAIL：`model39` FULL 16/16 败于 JPN（-0.19~0.35）与 Robust；d59AaaMg 1.74→0.71；`model307` 4.52→-0.61~0.57 | INEFF-09、INEFF-25、INEFF-59 |
| 无效 | `global_seasonal_model` 24/24 FULL 败于 JPN 0.14–0.63、Robust 0.96–1.04/1.48、2Y 1.25–1.55；纯 COUNTRY 无流动性门控难独过 Robust≥90% | INEFF-11、INEFF-12 |
| 无效 | false=0 把 [0,1] 剔除股打成满仓空头；false=0.5 高 JPN 不等于 Robust 修复；国别分位门控 12/12 三项全败 | INEFF-13、INEFF-14、INEFF-15 |
| 无效 | 门控不能外推至双支或异质底物；底物 JPN<1.0 时门控无效；15→22 日窗口无法救线；SUBINDUSTRY→COUNTRY 仅个别式抬 Sh（1.38→1.66），2Y/Fitness 仍 FAIL | EFF-37、INEFF-17、INEFF-18、INEFF-20、INEFF-27、INEFF-45 |

**4) 配置分布观察（经验倾向，需复验）**

- 9,020 条样本中 `decay=0` 占 8,578（95.1%），4=157、2=90、5=67、6=42、8=20、10=17、3=25；中性化 `SUBINDUSTRY` 5,646（62.6%）、`COUNTRY` 2,075（23.0%）、`REVERSION_AND_MOMENTUM` 790（8.8%）、`CROWDING` 489（5.4%）。
- `truncation` 0.06/0.04/0.08 = 4,339/4,228/453；`nanHandling` OFF 4,792 / ON 4,228；`testPeriod=P0Y0M` 4,364；`maxTrade=ON`、`pasteurization=ON`、`maxPosition=UNKNOWN` 均 100%。
- 经验倾向，需复验：`top_axes` 66 对中含 decay 组合 41 对、多为大幅负向（d5YlQbmv→E5NrexOJ 4.52→−0.61）；高频集中在 decay=0、SUBINDUSTRY/COUNTRY、0.04/0.06 截断，只说明历史投入偏好而非最优。
