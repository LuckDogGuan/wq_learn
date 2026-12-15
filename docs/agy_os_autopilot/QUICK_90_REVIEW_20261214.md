# 12 月 14 日 90 条高分 QUICK 逐条复核

**建议只保留 4 条待验证基线。** GLB 先验证 `mLdg7az2`，`RR9bJZ71` 和 `d5Yb2K1Y` 各代表一个不同字段。ASI 只保留 `xAV2zA1m`，并与已完成的同字段对照比较。EUR 三条均已有符合自动晋级设置的 FULL。四条提名均无正式资格或相关性结论。

## 样本与证据

- 沿用两段 Antigravity 对话复盘的 90 条。读取 `.scratch/review_20261214/inventory.json`（12 月 14 日北京时间 10:34:56 观测），筛四区、`QUICK_NEEDS_FULL`、`Sharpe ≥ 1.58`、`completed_at_utc < 02:21:00Z`，得到 GLB 48、ASI 39、EUR 3、USA 0。该快照在截点后没有新增符合这组筛选条件的记录。90 条中，87 条库存硬检状态为 `PENDING`，EUR 三条为 `PASS`。
- 北京时间 10:38 前后，只读查询广州 `data/wq_v2_ledger.db`。在这三组相同地区、股票池、D1 坐标的 5,125 条 FULL 任务中回查父 Alpha、QUICK task、去模式指纹、标准化表达式、登记族和主字段。另核对广州的待发、运行、暂停和冻结 FULL 规格，以及本机 `data/wq_v2_ledger.db`、`data/synced_guangzhou/wq_v2_ledger.db` 的同表达式记录。结论限于已查到的台账和规格。 [库存定义](../../wq_research_v2/src/wq_research_v2/job_os_inventory.py)
- 同设置以 `canonical_dedup_key` 为准，该指纹忽略模式和可视化。自动晋级另会把 `maxTrade` 设为 `ON`，所以 EUR 的历史结果按晋级后的设置匹配。交换同一 `min` 的两条腿仍是同一计算。共享数据字段、骨架或接近的 QUICK 指标用于选择代表，独立性仍需 FULL 后的 SC、池内相关和 PC 证据。 [去重指纹](../../wq_research_v2/src/wq_research_v2/expr_validator.py) · [自动晋级](../../wq_research_v2/src/wq_research_v2/job_callback_engine.py)

| 去向 | GLB | ASI | EUR | 合计 |
|---|---:|---:|---:|---:|
| 同表达式已有已完成 FULL，使用现有证据 | 20 | 8 | 3 | 31 |
| 同表达式已尝试，只有 `RESULTS_UNOBSERVED` | 5 | 0 | 0 | 5 |
| `min` 两腿互换，与已测 ASI 项等价 | 0 | 1 | 0 | 1 |
| 模板区域状态 `BLACKLIST_STAGE12` | 2 | 0 | 0 | 2 |
| 建议保留一条基线作验证 | 3 | 1 | 0 | 4 |
| 同字段或同结构储备 | 18 | 29 | 0 | 47 |
| **合计** | **48** | **39** | **3** | **90** |

31 条中，15 条已有原参数 FULL、3 条已有自动开启 `maxTrade` 的 FULL、13 条已有同表达式参数变体的 FULL。已有变体仍可能缺原参数对照，本轮依其历史失败或待核证据判断优先级。5 条未观测终态中，4 条已触及原参数，1 条只有 decay 变体。此次检索未见 90 条的新增直连在途或冻结规格。`COMPLETED_FULL` 表示回测已完成，仍需查看日终证据。

## 4 条保留基线

| 优先 | QUICK Alpha · 账本任务 | 表达式 | Sh / Fit / 2Y / Margin | 依据与验收 |
|---|---|---|---|---|
| GLB 1 | `mLdg7az2` · `THEME-18-GLB-e96dca609b917bd2c4-p8-005-003` | `group_zscore(winsorize(ts_decay_linear(ts_backfill(probability_label1_2quantile_20day_ohlcv_img, 21), 10), std=3), sector)` | 2.40 / 2.27 / 2.47 / 0.001783 | 4 个同字段候选中 Fitness、2Y 优于高 Margin 近邻 `A1e0zxal`，保留双 2 代表。既有 `VkZ6zNlb` 分支基线 EMEA 0.93/1.00，COUNTRY 分支 EMEA 1.18 但 PC 0.8385。同主字段 5 个已有日终 PC 的不同式为 0.7400–0.8385，正式验收同时看 EMEA 和独立性。 |
| GLB 2 | `RR9bJZ71` · `THEME-18-GLB-d7a26dd71ef8004011-p8-004-003` | `group_zscore(winsorize(ts_mean(ts_backfill(quantile_label_2bucket_20day_ohlcv_img, 21), 10), std=3), sector)` | 2.27 / 1.85 / 1.93 / 0.001392 | 同字段高 Margin 近邻中 Fit 较高，且与 decay 分支有明确表达式差别。同主字段 10 个已完成 FULL 的其他表达式，日终已观测 EMEA 最高 0.71。先测此单字段基线的 EMEA。 |
| GLB 3 | `d5Yb2K1Y` · `THEME-18-GLB-d7a26dd71ef8004011-p8-010-001` | `group_neutralize(ts_decay_linear(ts_backfill(quantile_label_3bucket_5day_ohlcv_img_2, 21), 10), subindustry)` | 2.12 / 1.56 / 2.26 / 0.001077 | 在这个 5 日标签的 4 条中 Sharpe、Fit、2Y 均最高，Margin 超过本区研究参考值 0.0009。9 个已完成同主字段的其他表达式中，日终已观测 EMEA 最高 0.56，因此排序最后。 |
| ASI 1 | `xAV2zA1m` · `ROLL-3-ASI-835ae852d3ca30d212-000-004` | `group_neutralize(winsorize(ts_decay_linear(ts_backfill(imb5_score, 21), 10), std=3), group_cartesian_product(country, industry))` | 2.49 / 1.62 / 1.62 / 0.001742 | 同字段未直接试过者中兼顾 2Y 与区内 Margin 参考值 0.0015。比较同表达式底层、少一层 winsorize 的 `YP8g5g3o`，其 FULL 在日本、稳健 Sharpe、稳健收益三项失败。该对照足以否决同字段扩散，仍可用一条验证 winsorize 是否真带来地区稳健增量。 |

四条账本均保存表达式和完整设置。对应地区、股票池为 GLB/TOPDIV3000 和 ASI/MINVOL1M，设置均为 D1、SUBINDUSTRY、decay 0、truncation 0.06、maxTrade ON。首次基线只把 `simulationMode` 改为 `FULL`，沿用原始其余设置，以账本任务中的 `settings_json` 为准。GLB 三条均为单一 `other` 类别，ASI 为 `imbalance`，都需回查各自当前字段、主题资格和正式检查。优先观察 GLB 三区硬检及 ASI 日本和稳健检查，达到 RA/ATOM 条件后才进入相关性验收。结果只对这组表达式和坐标有效。 [地区门槛](../../wq_research_v2/config/d1_thresholds.json) · [活跃主题配置](../../goal/run_config.json)

## 全部 90 条去向

ID 在以下各区表内各出现一次。FULL 证据列的其他 ID 为对子，不计入样本。GLB 下表的 EMEA 门槛为 1.00。`RESULTS_UNOBSERVED` 按账本终态留存。

### GLB/TOPDIV3000 · 48 条

| QUICK Alpha ID | 数量 | 去向与证据 |
|---|---:|---|
| `mLdg7az2` · `RR9bJZ71` · `d5Yb2K1Y` | 3 | 保留上表三条不同字段基线。 |
| `A1e0zxal` · `YP85zamo` | 2 | 概率标签 20 日近邻，随 `mLdg7az2` 储备。`A1e0zxal` 的 Margin 只领先 0.000023，Fitness 和 2Y 较低。 |
| `E5NpZ0lm` · `rK9O16ja` · `88Vjmk3m` · `qMOxKkjv` | 4 | 2 桶 20 日标签，均无同表达式 FULL。分别保留低换手、长均值和 decay 结构记录，先看 `RR9bJZ71` 的地区结果。 |
| `Wj3bELeQ` · `QPOb1YvX` · `88Vjmvvm` | 3 | 3 桶 5 日标签，均无同表达式 FULL。先看同字段 `d5Yb2K1Y`；`Wj3bELeQ` 虽有更高 Margin，Sharpe 1.67 留给 FULL 的余量较小。 |
| `O0RrXLW1` · `2r9OxeVP` | 2 | 对应 5 日与 20 日同系列概率字段。`R1-43dff8d9cd31` 已标为该坐标 `BLACKLIST_STAGE12`，保留证据。 |
| `VkZ6zNlb` | 1 | 原参数 `3q19JrmX` EMEA 0.93；COUNTRY `MPd1216k` 的 PC 0.8385。 |
| `LLENw3Ra` · `ZYgbnzE1` · `1YOXz90k` | 3 | 已有 `ZYgARJJ1`/`leEKLq2n`、`e7NbQgOz`/`P0x2gKeL`、`6XZjK6pp`，日终 EMEA 阻塞。第二个还遇到梯检，第三个另有 COUNTRY 未观测。 |
| `3q1oQRbZ` · `vRZbzQkA` · `Wj3OVKKk` | 3 | 现金流应计分支有 4 个同式 FULL 均卡 EMEA；`fnd44_score` 分支已有 `783REbkv`、`A1e8ZrNl` 已完成 FULL，日终仍为 `QUEUED`；`fnd44_mscore` 分支的 `A1eVv3Zd`、`Wj3OLPvd`、`blJ66Kml`、`MPdY6109` 四种中性化均卡 EMEA。 |
| `j2o8A1w9` · `j2o8AZpW` · `zqgbzwnV` · `j2o8bK0o` | 4 | 季末、星期、月份、周序号共用价格标签，QUICK Sharpe 2.76–2.77、换手 44.51%–44.52%。已测 `0mxrrpP6`、`akexx1Rv`、`mLd6OW8K`、`Wj3eKqEG`/`e7NQe666` 均卡 EMEA；月份 COUNTRY `mLd62za5` 的 SC 0.7221。 |
| `wp3bxq7Q` · `vRZ2rdxz` · `qMO0161A` | 3 | 原参数 `88VPAxLo`、`e7NQQ33l`、`E5NR3PKL` 均卡 EMEA。后两者的 COUNTRY 变体存在 SC 0.7572–0.9742 的实测。 |
| `2r9m7jZJ` · `pwx57oWj` · `Wj3e905O` | 3 | 条件概率兄弟有 `xAVbN2QJ`、`MPd3GeXk`、`JjoQGWXn` 的 decay 10 FULL，均卡 EMEA。各自 decay 5 已尝试但未观测。 |
| `LLEZx3b2` · `3q1oJpmO` · `e7NQA8XJ` | 3 | 已有 `9q8WgYNe`/`LLEZO55e`、`58rE2bAN`、`0mxro27k`/`MPd3l86o`，日终均卡 EMEA。后两者另有参数变体未观测。 |
| `A1eNRwkY` · `gJXZP5O0` · `7836d0Y1` · `rK9eAVZ9` | 4 | 原参数 FULL 未观测。任务依次为 `S3-THEME-18-GLB-d7a26dd71ef8004011-S34-00000-000`、`S3-THEME-18-GLB-44c06bab290859ca7e-S34-00002-000`、同批 `-002`、同批 `-001`。 |
| `qMOxn6KK` | 1 | decay 5、10 均已尝试且未观测，QUICK Fitness 1.00。任务为 `S3-THEME-18-GLB-82c159ace7c6e5980a-S34-00000-000`、`S3-THEME-18-GLB-82c159ace7c6e5980a-S34-00001-000`。 |
| `QPOKLpGQ` · `mLdoVeeK` | 2 | 日历事件强度和分析师概率两腿无同式 FULL，均复用主价格标签，QUICK Margin 分别为 0.000428、0.000411。同登记族已完成其他 FULL，先看可验证的单字段代表与既有 EMEA 结果。 |
| `3q1Vz1bQ` · `Wj3e93jZ` | 2 | 同基础价格标签与 5 日 3 桶概率衍生，两条均无同式 FULL，Margin ≤0.000407。4 桶近邻的 FULL 已卡 EMEA。 |
| `LLEZjdWn` · `xAVb8qZq` · `88VPoXkv` | 3 | 20/60 日置信桶分支无同式 FULL。5 日置信桶近邻已有 FULL，原参数卡 EMEA，部分 COUNTRY 变体卡 SC。 |
| `kqvgmMll` · `LLEZx3O9` | 2 | 20 日价格预测值或预测桶，两条均无同式 FULL。复用主价格标签，Margin ≤0.000383；5 日预测桶近邻已卡 EMEA。 |

### ASI/MINVOL1M · 39 条

同主字段 `imb5_score` 有 29 条已完成 FULL。在有相关正式证据的对子中，单字段多次卡低两年 Sharpe、日本或稳健项，已有过硬检的分支也出现多条 PC 超线。双腿 `imb5_score + fnd44_factor_benford` 的另一种结构 `YP8gVVEA` 有低相关证据但状态为 `CLUSTER_RESERVE`，其结果不能移植到这批。

| QUICK Alpha ID | 数量 | 去向与证据 |
|---|---:|---|
| `xAV2zA1m` | 1 | 保留上表的一条基线。 |
| `1YOJkYOK` · `pwx8YwMj` · `YP8EkPMJ` | 3 | 原参数 `1YOzxz3z`、`N1LRQbeL`、`e7NVqmVg` 均卡日本 Sharpe、稳健 Sharpe 和稳健收益。 |
| `KPvklP5x` | 1 | 同式 decay 5 的 `pwxKPKLq` 卡日本和两项稳健检查，先用已有结果。 |
| `leEQboQ2` · `58raWxKo` · `npm3p6wE` | 3 | 原参数 `vRZvkNO3` 稳健 Sharpe 2.20/2.21，`xAVPaOlp` 2Y 为 1.18/1.58，`0mxzkZeq` PC 0.7809。同式其他五条已完成变体的 PC 为 0.7941–0.8186。 |
| `vRZ5bMbw` | 1 | 同式已有 10 条完成、7 条未观测、1 条去重跳过，已有配置多卡稳健 Sharpe 或梯检。`j2orwgQo` 稳健 Sharpe 2.57/2.58。 |
| `Wj391XgQ` | 1 | `vRZ5bMbw` 的 `min` 两腿互换，同设置、同指标。一并回看上行证据。 |
| `vRZeg8XA` · `6XZavEwJ` · `783J78mv` · `0mxe0882` · `88VadMam` · `E5NgX9rm` | 6 | 无同式 FULL。低换手平滑或分组变体的 Margin 高，但 QUICK 2Y 只有 1.05–1.17。前两条 Sh/TV 接近且共享字段，先等同字段代表的硬检。 |
| `zqgOqAQ1` · `qMOYzMxV` · `omRJzmW2` · `VkZO1k58` · `vRZe3WeA` · `gJXgPJbK` | 6 | 无同式 FULL。5/10 日衰减、跨组或缩放分支，2Y 为 1.07–1.20。以同字段、同衰减主线的 `xAV2zA1m` 验证一条。 |
| `rK9AK06o` · `wp3LpNwd` · `kqv1ld6d` | 3 | 无同式 FULL，有双 2 QUICK；2Y 分别 1.24、1.13、0.83，Margin 都低于 0.0015。两条行业 zscore 只差 signed power。 |
| `d5YEAQxx` · `O0RbE997` · `omR3MYY5` · `kqvQEqOO` · `j2o9bgZQ` · `P0xv0PrM` | 6 | 无同式 FULL。长窗排序、差分和标准化均复用 `imb5_score`，Margin 0.000333–0.000578。`P0xv0PrM` 2Y 恰为 1.58、换手 40.72%，低于优先代表的风险收益组合。 |
| `1YOJYG6Q` · `VkZO1kzJ` · `P0xv0PjM` · `xAVPgqJq` · `omRVmPw2` · `wp3nMelx` · `1YOaQgdX` · `O0RoQ0V1` | 8 | 无同式 FULL。标准化、区间压尾和长窗分组结构，2Y 为 1.03–1.44，Margin ≤0.000484。同字段已有高重合风险，保留结构和窗口作参照。 |

### EUR/TOP1200 · 3 条

| QUICK Alpha ID | 数量 | 去向与证据 |
|---|---:|---|
| `O06dK7Np` · `zqAlYPEX` | 2 | 同一 short interest × earnings sentiment 表达式，分别为 COUNTRY、FAST，QUICK 均是 maxTrade OFF。标准晋级的 ON 对照分别为 `GrXnQgOG`（Sh 1.45 / Fit 0.83，另卡梯检）、`N1L5v29p`（1.63 / 0.91，另卡梯检）。该表达式已有 9 条已完成 FULL 和 6 条去重跳过；9 条中最高 Fit 0.93。 |
| `88GMlPol` | 1 | short interest × 财年新闻字段。ON 条件下已有 `vRZ5YO2G`，Sh 1.42 / Fit 0.77 / 梯检 1.08，三项均失败。 |

[返回两段 Antigravity 对话复盘](ANTIGRAVITY_DELIVERY_REVIEW_20261214.md)
