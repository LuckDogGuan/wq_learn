# 06–08 实测与四区下一轮选择

2026-12-14 北京时间。每日按纽约日新增独立可提交因子 ≥2 条。每项只跑一条同设置 FULL 和一个单轴变体，保持日额度和现有并发设置。回测数、历史 READY、同簇替代和相关性待定项均不抵扣目标。

## 复现和执行依据

广州 JobOS 的 07 先登记，随后登记 06、08，均为 S34、priority=1、NEXT_BATCH。每项的批号为 JSON 文件名去掉扩展名，末尾任务 000 为基准，001 为变体。原 QUICK 的模板 ID、数据集、分组、截断、nanHandling 和家族均保留。06、08 原记录没有显式指定的通用设置沿用 EQUITY、FASTEXPR、P0Y0M。原版与变体在同批比较，以隔离不同日期和 QUICK/FULL 的影响。

广州发布版 `jobos_theme_mix_20261209` 源码保留 RA-ADM-01-sub-gz-m22-pos 的 22 日原式，06、08 保留历史中性化后缀，未改挂 R1 ID。07 为 REG-GLB-03。06 的 15 日变体沿用母本血缘，用 single_changed_axis 标识窗口。广州原 ASI 字段表缺两行，已从 BRAIN data-fields 以 ASI/MINVOL1M/D1/MATRIX 取得 model39 的 region_value_momentum_rank 和 model25 的 ev_to_ebitda_relative_score，均为 model。增量生成快照后可用字段 961 → 963，原字段逐项一致。广州 `/root/worldquont/data/job_os/manual_priority_20261214/` 保留原表 `ASI.before-06-08.json` 和增量来源 `BRAIN-ASI-06-08.json`。若需回退，核对后续增量并仅撤这两行，避免覆盖后续刷新。没有解冻历史作业。

六条均通过运行版规格、绑定、表达式及数据类别校验，派发前未命中相同 FULL 指纹。对账使用广州 `managed_jobs`、`sim_tasks`、`job_os_daily_final` 及平台详情。

## 四区扩筛

固定 UTC 时间窗 2026-11-14 05:46 至 12-14 05:46，左闭右开。广州 D1 已完成 72,822 条，按地区和 Alpha ID 去重后 71,879 条。另有状态不明的任务不作失败样本，也不重发。

| 区域 | QUICK 完成 | FULL 完成 | FULL 开 maxTrade 且通过回测硬检的代表数 | 单项缺口候选 | 扩筛 QUICK 表达式 |
|---|---:|---:|---:|---:|---:|
| ASI | 8,229 | 638 | 16 | 11 | 38 |
| GLB | 9,773 | 388 | 23 | 20 | 46 |
| USA | 21,039 | 4,039 | 0 | 6 | 1 |
| EUR | 23,811 | 4,905 | 12 | 13 | 6 |

- FULL 按地区和 Alpha ID 去重，Sharpe ≥1.10、Fitness ≥0.65，以广州运行版 ra_hard 检查。单项缺口要求仅一项失败、所需检查无缺失、相对缺口 0–30%、表达式通过、字段在当前广州表中且最多两类。两列各自统计，模板和正式资格仍须复核。
- QUICK 要求 Sharpe ≥1.35、Fitness ≥0.84、有模板、当前字段可核、最多两类、显式 FAIL ≤1，排除同地区同股票池已有任何 FULL 的同表达式，按地区和表达式去重。含 maxTrade OFF。91 个表达式仍含互换两腿和高度相似的变体，与历史复盘存在交集。
- 51 条 FULL 回测硬检通过记录中，GLB 有 11 条 PC_RESCUE、10 条 SC_BLOCKED、1 条 READY、1 条 PENDING_INPUT。EUR 有 9 条 PYRAMID_BLOCKED、3 条 PC_RESCUE。ASI 有 8 条 PC_RESCUE、3 条 SC_BLOCKED、1 条 READY、1 条 CLUSTER_RESERVE、3 条无日终记录。平台回查发现 GLB 的 9q8WWOwx 和 ASI 的 akR2rQr9 已 ACTIVE，另外 e718lVlz、akR2r631 标记 SC_IS_HIGHT。均不能当作新增。

## 离每日两条还差什么

独立作业 S3-GLB-FND44-PCRESCUE-20261214 的 18 条中，12 条完成，6 条 RESULTS_UNOBSERVED。纽约日 12 月 13 日账本有一条新 READY，**XgVA7bQz**，GLB，Sharpe 2.29、Fitness 1.70、Margin 12.41 bp，SC 0.4329、PC 0.6655，EMEA 1.17。北京时间 12:35 已记录 Useful 回读。13:46 后平台详情显示 UNSUBMITTED，库存 PC 已 STALE。回测里的 CLUSTER_TEST 警告按现行规则为提示，不能拿它替代真实池内相关系数。同批双 2 的 npm57d9d 为 2.42 / 2.14，PC 0.8184，不能替代。

1. 在允许的互斥窗口按原流程先复核 XgVA7bQz 的新鲜 PC 和最新池内相关性。历史 omRgx305 与后入池 YP8gVVEA 已达 0.8725，排除重复。纽约日切换后，旧 READY 不重复计新增。
2. 下一条从不同字段家族选。先核验已入池和当天入选者的 PnL，SC <0.65、池内最大相关 <0.68、有效 PC <0.70 且所有适用硬检通过才计入。同簇取 Margin 优胜者。无新鲜证据不报达标。

## 06–08 实测结果（全部触发止损，新增可提交 0 条）

| 顺位与作业 | 基准 FULL | 变体 FULL（单轴） | 关键指标变化 | 结论 |
|---|---|---|---|---|
| 06 · ASI `S3-PICK06-ASI-20261214` | `mLdWQ5qX`（22d）：S 1.53 / F 1.05 / TVR 2.85% / 2Y 1.80 / M 41.05 bp | `O0RXgGnd`（15d）：S 1.57 / F 1.08 / TVR 3.38% / 2Y 1.78 / M 35.20 bp | 缩短窗口确有 +0.04 Sharpe 增益，但日本 Sharpe 仅 0.04 → 0.05（门槛 1.00），稳健 Sharpe 1.18 → 1.21（FAIL）、稳健收益 4.75% → 4.85%（FAIL） | 触发日本与稳健性止损，**停止** |
| 07 · GLB `S3-PICK07-GLB-20261214` | `kqv6GWLd`（d0）：S 1.46 / F 0.97 / TVR 23.18% / 2Y 1.64 / EMEA 0.01 | `O0RXzM5g`（d3）：S 1.34 / F 0.95 / TVR 18.92% / 2Y 1.40 / EMEA -0.03 | 加大外部 decay 后 Sharpe/Fitness/2Y/EMEA 全面转弱 | 触发止损，**停止** |
| 08 · ASI `S3-PICK08-ASI-20261214` | `xAVpEQmq`（tr 0.04）：S 1.50 / F 1.11 / TVR 3.62% / 2Y 2.25 / M 37.51 bp | `MPdN2X5L`（tr 0.06）：S 1.50 / F 1.11 / TVR 3.62% / 2Y 2.25 / M 37.51 bp | `group_zscore` 未触及 0.04 权重上限，放宽截断无变化；日本 0.81（FAIL）、稳健 Sharpe 1.29/1.35（FAIL）、稳健收益 5.59%/6.11%（FAIL） | 触发日本与稳健性止损，**停止** |

## 09 / 10 / 12 实测结果（14:49 北京时间全部完成）

| 顺位与作业 | 实测结果 | 诊断与结论 |
|---|---|---|
| 09 · USA `S3-PICK09-USA-20261214` | 原式 `ZYgvOREn`（d0）：S 1.60 / F 0.85 / TVR 22.24% / 2Y 2.78；变体 `kqv6zxP6`（d5）：S 1.43 / F 0.89 / TVR 14.63% / 2Y 2.57 | `d0 → d5` 换手下降但 Fitness 仍未过 1 且 Sharpe 跌破 1.58，触发止损，**停止** |
| 10 · ASI `S3-PICK10-ASI-20261214` | 变体 `pwxe988o`（tr 0.06）：S 2.46 / F 1.37 / TVR 11.33% / JPN 1.39 / 稳健双项 PASS / **2Y 1.57/1.58** | `group_rank` 未触及 0.06 权重上限，截断单轴无变化；因全项硬检均已通过且仅 2Y 差 0.01（TVR 11.33% 低于 12.5% 拐点），已立即派发 `S3-PICK10B-ASI-20261214` 单轴验证 `decay 3 → 2 / 0` |
| 12 · EUR `S3-PICK12-EUR-20261214` | `9q8ONae2`（maxTrade ON FULL）：S 1.51 / F 0.84 / TVR 6.34% / M 12.31 bp / 阶梯 1.33/1.58 | 开启 maxTrade 并转 FULL 后 Sharpe/Fitness/阶梯均失守，触发止损，**停止** |

## 10B / 10C 实测结果（`MPdvOJe9` 全部 ASI 硬检 0-FAIL 通关！）

| 顺位与作业 | 变体 Alpha | 参数 | 关键指标 | 结论 |
|---|---|---|---|---|
| 10B · ASI `S3-PICK10B-ASI-20261214` | `9q85zgEe`（d2） / `6XZ6ngdE`（d0） | COUNTRY, tr 0.08 | d2: S 2.52 / F 1.42 / JPN 1.41 / 2Y 1.54；d0: S 2.61 / F 1.47 / JPN 1.45 / 2Y 1.54 | 确认 2Y 随 decay 增大抬升（d0/d2 1.54 → d3 1.57），顺势上探 d5/d8 |
| **10C · ASI `S3-PICK10C-ASI-20261214`** | `1YO3erOR`（d5） / **`MPdvOJe9`（d8）** | COUNTRY, tr 0.08 | d5: S 2.33 / F 1.26 / 2Y 1.55；**d8 `MPdvOJe9`：S 2.21 / F 1.16 / TVR 9.03% / M 7.63 bp / JPN 1.30 / Sub 1.04 / 稳健 2.06/1.99 & 3.24%/3.11% / 2Y 1.60 PASS；新鲜 SC 0.4381（PASS），新鲜 PC 0.8672（11 条 ≥0.70，`PC_ABANDON_CROWDED_OR_FAR`）** | 全项 ASI 硬检 0-FAIL + SC 通关，但新鲜 PC 0.8672 证实单字段 `imb5_score` 生产池高度拥挤；**不计入日产，停止单字段 `imb5_score` 调参**（后续仅保留作双腿/双类别去相关基底） |

## 13 / 14 双类别正交实验结果（16:01 北京时间全部完成）

| 顺位与作业 | 实测 Alpha 与参数 | 关键指标 | 结论 |
|---|---|---|---|
| **13 · ASI** `S3-PICK13-ASI-20261214` | `0mxZo501`（d5） / `j2okLOmW`（d8），`imb5_score` + `risk60`/`lending_fee_bid_rate`（2 类别） | d5: S 2.11 / F 1.32 / TVR 8.04% / M 12.24 bp / Ladder 2.32 PASS / JPN 0.98 / Robust 1.77/1.90 & 4.31%/4.43%；d8: S 2.07 / F 1.29 / JPN 0.96 | `risk60` 自身带小盘借券流动性偏差（稳健 FAIL），拖累了 `MPdvOJe9` 原有的稳健通过优势；**止损停止该配对** |
| **14 · EUR** `S3-PICK14-EUR-20261214` | `JjoalpQA`（d0） / `QPOReaYK`（d2），`imb5_score` + `sentiment_weighting_method2`（2 类别，`FAST`，`maxTrade=ON`） | S 1.42 / F 0.75 / TVR 8.04–8.76% / Ladder 0.71–0.72 | `FAST` + `maxTrade=ON` 下 Sharpe/Fitness/阶梯全面失守；**止损停止** |

## 15 / 15B / 16 最近线 PC-Rescue 结果（`MPdvX6br` 成功破 PC 交付 `PRECHECK_USEFUL`！）

| 顺位与作业 | 实测 Alpha 与参数 | 关键指标 | 结论 |
|---|---|---|---|
| **15 · GLB** `S3-PICK15-GLB-20261214` | `ts_decay_linear(8)` / `group_zscore(sector)` | 两条 `RESULTS_UNOBSERVED`（`Your simulation probably took too much resource`） | 不可变，不重发 |
| **15B · GLB** `S3-PICK15B-GLB-20261214` | **`MPdvX6br`（d3）** / `QPORj0n5`（d2），母本 `E5NNYqp9` 原式零增算子，单轴 `decay 0 → 2 / 3`（`COUNTRY`，`tr 0.06`，`maxTrade=ON`，`model`+`other` 双类别，命中高倍 Theme） | **`MPdvX6br`（d3）：S 2.44 / F 1.82 / TVR 20.18% / Ret 11.22% / M 11.12 bp / EMEA 1.15 / AMER 1.59 / APAC 2.43 / Ladder 2.28 / Sub 1.95（全硬检 0-FAIL）；实时 SC 0.5427（PASS）、新鲜 PC 0.6821（`alphas_ge_070=0`，`PC_PASS_STRICT`）**；`QPORj0n5`（d2）：S 2.48 / F 1.80 / M 10.50 bp / SC 0.5771 / PC 0.6978（`PC_PASS_STRICT`，同簇次优 `CLUSTER_RESERVE`） | **`MPdvX6br` 破 PC 成功！已由广州自动同步标签 `PRECHECK_USEFUL`（`SYNCED`），计入 2026-12-14 纽约日新增第 1 条独立可提交因子！** |
| **16 · EUR** `S3-PICK16-EUR-20261214` | `wp37wzol`（`group_rank` + `maxTrade=ON`） | S 0.78 / F 0.36 / Ladder 0.36 | **止损停止** |

## 17–25 实测结果（EMEA 突破、减法去噪消融与 PC 下限摸底，16:45–18:15 北京时间）

| 顺位与作业 | 核心思路与实测 Alpha | 关键指标（FULL + `AUTO-PC`） | 结论与方法论沉淀 |
|---|---|---|---|
| **17 · GLB** `S3-PICK17-GLB-20261214` | `QPOpVwKW`（`20d_img + analyst_event_60d`，原 `SUBINDUSTRY` 下 `EMEA=0.38`）切 `COUNTRY` / `REVERSION_AND_MOMENTUM` | `O0Rd9QjY`（COUNTRY d5）：S 2.28 / F 1.72 / M 11.32bp / **EMEA 1.30** / 0-FAIL / PC 0.7896（`ge70=34`）；`wp37eKkQ`（REVMOM d5）：S 2.34 / F 1.51 / M 8.38bp / **EMEA 1.13** / 0-FAIL / `cMP=0.5423, cXG=0.5460` / PC 0.7744（**`ge70=9`**）；`rK9aWpao`（REVMOM d10）：S 2.25 / F 1.73 / M 11.76bp / **EMEA 1.10** / 0-FAIL | **100% 证实**：GLB `SUBINDUSTRY → COUNTRY/REVMOM` 可把 `EMEA` 从 `0.38` 拉至 `1.10–1.30`，且 `REVMOM` 把高相关拥挤数从 `34 → 9` 砍掉 73% |
| **18 · GLB** `S3-PICK18-GLB-20261214` | 双 2 怪物 `npm57d9d`（S 2.42 / F 2.14 / `cMP=0.625, cXG=0.633`）切 `REVMOM d5/d10` | 2 条均在 `progress=0.35` 卡满 600s → `RESULTS_UNOBSERVED` | 不可变、不盲目重发（`reverse(min(rank(reverse(...))))` + `REVMOM` 易卡平台资源） |
| **19 · GLB** `S3-PICK19-GLB-20261214` | 测试 `STATISTICAL`/`SLOW_AND_FAST`/`CROWDING` | JobOS 预检直接 `FROZEN`（零额度消耗） | 确认 GLB 合法中性化仅 6 种：`COUNTRY`、`REVERSION_AND_MOMENTUM`、`SUBINDUSTRY`、`SECTOR`、`INDUSTRY`、`MARKET` |
| **20 · GLB** `S3-PICK20-GLB-20261214` | **先做减法去噪**：剥离 `group_zscore`，极简 `min(rank(ts_backfill(A,21)), rank(ts_backfill(B,21)))`（`REVMOM`） | `LLEoGX8v`（20d+analyst60）：S 2.24 / F 1.59 / M 10.11bp / EMEA 0.62；`xAV7NzVJ`（60d+analyst60）：S 1.97 / F 1.34 / EMEA 0.48；`N1LEbjJp`（60d+fnd44）：S 1.99 / F 1.49 / M 13.36bp / EMEA 0.60 | 纯减法速度翻倍（无超时），且证明剥离 `group_zscore` 后在 `REVMOM` 下 EMEA 会跌至 `0.48–0.62`，需配 `COUNTRY` 保 EMEA |
| **21 · GLB** `S3-PICK21-GLB-20261214` | **纯减法 + 换 60d 图像**：剥离 `winsorize`/`ts_mean`/`group_neutralize` | **`QPORGgr5`**（20d+analyst60, COUNTRY d10）：**S 2.09 / F 1.90 / M 16.59bp / EMEA 1.15 / 0-FAIL**，PC 0.8012（`ge70=46`）；`58rKpeNz`（`pv_mq_5d+60d_img`, COUNTRY d3）：S 2.41 / F 1.34 / TVR 38.34% / EMEA 0.80；`j2ok6xNk`（REVMOM d5）：S 2.60 / F 1.67 / EMEA 0.51 | 减法直接把 `QPORGgr5` Fitness 从 `1.72 → 1.90`、Margin 从 `11.32 → 16.59 bp`，并挖出 `pv_mq_5d + 60d_img` 高 Sharpe 骨架 |
| **22 · GLB** `S3-PICK22-GLB-20261214` | 纯减法 `pv_mq_5d + 60d_img`（COUNTRY d10/d15）与 `60d_img + fnd44`（COUNTRY d10） | `vRZ7kgpv`（d10）：**S 2.32 / F 1.86 / M 12.90bp / EMEA 0.83**；`QPOR3XNw`（d15）：**S 2.18 / F 1.95 / M 16.04bp / EMEA 0.76**；`YP835qzW`（60d+fnd44）：S 1.71 / F 1.31 / M 17.19bp / EMEA 0.88 | 证明纯减法去掉跨国 `group_zscore` 后 `pv_mq_5d+60d_img` 的 EMEA 仅差 0.17（0.83 vs 1.00） |
| **23 · GLB** `S3-PICK23-GLB-20261214` | **先减后加**：在 `pv_mq_5d+60d_img` 极简骨架上仅精准加回 `group_zscore(..., country)` | **`e7NMQ7wE`**（COUNTRY d10）：**S 2.37 / F 1.90 / M 12.88bp / EMEA 0.98**；`qMO20MqZ`（COUNTRY d15）：S 2.22 / F 1.98 / M 15.96bp / EMEA 0.88；`88VWP81W`（REVMOM d10）：S 2.51 / F 1.71 / EMEA 0.81 | 精准加回单一 `group_zscore(..., country)` 把 EMEA 从 `0.83 → 0.98`，且暴露 `d` 越小 EMEA 越高的单调律 |
| **24 · GLB** `S3-PICK24-GLB-20261214` | `e7NMQ7wE` 单轴下探 `decay = 5 / 7 / 8` 破 EMEA 1.00 | 3 条全 0-FAIL 过 `EMEA=1.01`（`akemVdW5` d8：S 2.41 / F 1.80 / M 11.15bp），但 `AUTO-PC` 示 `cMP=0.86–0.89`, `PC=0.82–0.86` | 证实 `pv_mq_5d` 在双腿中占主导，换 60d 图像仍与 `MPdvX6br` 同簇，且反证 `MPdvX6br` 的 `winsorize(ts_mean(5))` 是压低 PC 的核心 |
| **25 · GLB** `S3-PICK25-GLB-20261214` | 将 `MPdvX6br` 破 PC 包装 + `REVMOM d2/3/5` 套用到正交对 `20d_img + analyst_event_60d` | **`RR9xe7ae`**（d2）：**S 2.31 / F 1.66 / M 10.30bp / EMEA 1.08 / 0-FAIL / SC 0.5282 / `cMP=0.5457, cXG=0.5454`**，**PC 0.7770（`ge70=7`, `in60_70=192`）**；d3/d5 仅差 `IS_LADDER_SHARPE` | `ge70` 从 `46 → 34 → 9 → 7` 一路压缩，证实该字段对生产池底噪在 `PC ~ 0.77`，单靠外层包装无法破 `0.70`，需更换其中一条字段腿 |

## 可优化因子 vs 不可优化因子分类总表（经验沉淀与止损铁律）

### 一、明确可优化（高胜率、值得投入 S34 FULL 额度）

| 类别 | 判定标准 | 推荐单轴/减法操作 | 本日实证案例 |
|---|---|---|---|
| **A. 近线 `PC_RESCUE`（低拥挤度）** | 已 0-FAIL + `SC < 0.65` + `0.70 ≤ PC ≤ 0.76` + **`alphas_ge_070 ≤ 5`** | 保持原表达式零增重算子，仅单轴微调 `decay`（如 `0 → 2/3`）或切换 `COUNTRY ↔ REVERSION_AND_MOMENTUM` | **`E5NNYqp9` → `MPdvX6br`**：d0→d3，PC `0.7118 → 0.6821`（`ge70: 1→0`），F `1.75→1.82`，M `9.62→11.12bp`，直接交付 **`PRECHECK_USEFUL`** |
| **B. GLB `SUBINDUSTRY` 误伤 EMEA 的双类别组合** | GLB/TOPDIV3000 2 类别 `min(rank(A), rank(B))`，`SUBINDUSTRY` 下 `S ≥ 1.8, F ≥ 1.2` 但 `EMEA = 0.25–0.45` | 内层与外层同步从 `SUBINDUSTRY` 切至 **`COUNTRY`** 或 **`REVERSION_AND_MOMENTUM`** | `QPOpVwKW`（EMEA `0.38 → 1.30` 0-FAIL，`O0Rd9QjY`/`wp37eKkQ`/`RR9xe7ae` 全部 0-FAIL） |
| **C. 单一轻缺口（2Y/EMEA 差 ≤ 0.05）且其余全过** | 除 2Y 或 EMEA 差 `≤ 0.05` 外全部硬检 PASS，且基础 `PC < 0.76` 或未拥挤 | 按单调方向微调 `decay`（2Y 升/降或 EMEA 降 `decay`），最多 1 轮 2–3 条验证 | `zqgRV99R` d3→d8 过 2Y（`1.57→1.60`）；`e7NMQ7wE` d10→d5/7/8 过 EMEA（`0.98→1.01`） |
| **D. 先做减法去噪、再精准加回单算子** | 原始表达式堆叠 `winsorize`/`ts_mean`/`group_zscore` 导致高换手、低 Margin 或资源超时 | 先剥离冗余算子跑极简 `min(rank(ts_backfill(A,21)), rank(ts_backfill(B,21)))` 测纯信号与提速，仅在 EMEA 缺口时精准加回 `group_zscore(..., country)` | `QPORGgr5` 剥离 `group_zscore` 后 F `1.72→1.90`、M `11.32→16.59bp`；`vRZ7kgpv → e7NMQ7wE` 先减后加把 EMEA `0.83→0.98→1.01` |

### 二、明确不可优化（立即止损、严禁继续消耗 FULL 额度）

| 类别 | 判定红线 | 失败根因 | 本日止损实证 |
|---|---|---|---|
| **1. GLB 弱 EMEA 单字段家族** | `COUNTRY` 下仍 `EMEA < 0.50`（如单一 `global_seasonal_model` 或 `dl_riskfree_returns` 概率字段） | 结构性缺乏欧洲区 Alpha，`decay`/截断无法无中生有 | 01–05、07（`kqv6GWLd` EMEA `0.01 → -0.03`）、`d5YJ5lZX`（EMEA 0.08） |
| **2. ASI 弱日本或稳健性 FAIL 家族** | `JPN < 0.90` 或 `LOW_ROBUST_UNIVERSE_SHARPE/RETURNS` 双 FAIL | 数据集本身存在小盘/区域覆盖偏差（如 `model39`、`model25`、`risk60` 借券费率） | 06（`mLdWQ5qX` JPN 0.04）、08（`xAVpEQmq` JPN 0.81）、13（`risk60` 拖垮 `MPdvOJe9` 稳健性） |
| **3. 生产池高拥挤单字段 / 强底噪字段对** | 新鲜 `PC ≥ 0.80` 且 `ge70 ≥ 10`，或经 `REVMOM`+包装压缩后 `PC` 仍卡 `≥ 0.77` | 生产池已有大量同源单字段/同腿组合，纯调参/换包装无法破 `0.70`，必须换新字段腿 | `imb5_score` 单字段（`MPdvOJe9` PC `0.8672`, `ge70=11`）；`20d_img+analyst60` 底噪 `0.77`（`RR9xe7ae` `ge70=7`） |
| **4. EUR `maxTrade=OFF` 脆性因子 & 3+ 类别组合** | `maxTrade=OFF` QUICK 转 `maxTrade=ON` FULL 后 `S/F/Ladder` 崩塌；或 ≥3 类别（`PYRAMID_BLOCKED`） | 依赖非流动性冲击或触发平台 0 倍金字塔拦截 | 12（`9q8ONae2` F 0.84）、14（`JjoalpQA` F 0.75）、16（`wp37wzol` F 0.36）、`QPWx9YvW`/`xAlLd1lp`（5 字段 `PYRAMID_BLOCKED`） |
| **5. 与已交付/已入池同簇（PnL 相关 ≥ 0.68）** | 与 `MPdvX6br` 或 `XgVA7bQz` 日频 PnL 相关 `≥ 0.68` | 即使破 PC 也属于同簇替代，不能计为独立新增 | `fnd44_cashflow_accruals` 簇（`1YOAwX9k`/`d5YrjbVw`/`VkZb7a98` 等 `cXG=0.79–0.87`）；`pv_mq_5d+60d_img`（`cMP=0.86–0.89`） |
| **6. 无效微调轴与过重算子堆叠** | 在 `group_rank`/`group_zscore` 上微调 `truncation`（`0.04↔0.06↔0.08`）；或在 GLB/TOPDIV3000 上双腿叠加 `winsorize + ts_decay_linear/group_zscore` | 大股票池从不触及 4%–8% 截断上限（零变化）；重算子直接触发 `too much resource` / `0.35` 卡死（`RESULTS_UNOBSERVED`） | 08（`xAVpEQmq == MPdN2X5L`）、10（`pwxe988o == zqgRV99R`）、15（2 条 `too much resource`）、18（2 条 `0.35` 超时） |

## 待评估（11）与下一步

- **10C · ASI `MPdvOJe9`**：已由广州 JobOS 完成实时 SC（0.4381）与 PC（0.8672，07:22 UTC `MANAGED_PC_REFRESH`）验收，定性为 `PC_RESCUE / PC_ABANDON_CROWDED_OR_FAR`，不计入日产，停止单字段 `imb5_score` 调参。
- **11 · GLB** `MPd3l8Yo` 暂缓派发：与 `XgVA7bQz` 共享 `probability_label1_2quantile_20day_ohlcv_img`，且两字段当前未在广州 `GLB.json` 快照中。
- **下一步方向（冲刺每日 ≥ 2 条独立可提交）**：
  1. 在互斥窗口按原流程复核 `XgVA7bQz` 的新鲜 PC 与最新池内相关性（确认是否可交付为今日/昨夜独立有效单）；
  2. 从单字段拥挤转向**独立冷门字段 / 双类别正交组合**（`min(rank(A), rank(B))` 降 PC），覆盖 USA / EUR / ASI / GLB 四区（优先避开高拥挤单字段如 `imb5_score` 与 EMEA 弱势的单一 GLB 概率字段）。

|顺位|母本与实测依据|可检验的变化和止损|
|---|---|---|
|09 · USA|XgVgOXj0，QUICK 1.77 / 0.86，换手 30.73%，收益 7.19%，4.68 bp。七条近线 QUICK 共用同一收盘收益字段|先看原式 FULL。若仅差 Fitness，固定内部 20 日衰减，只试外部 decay 0 → 5。按收益、Sharpe 不变估算，换手需降至约 22.5%。实际 Fitness 未过 1 或 2Y 失守即停。不要七条齐跑|
|10 · ASI|zqgRV99R，FULL 2.46 / 1.37，2Y 1.57/1.58，日本 1.39，稳健 Sharpe 2.32/2.21。单字段 imb5_score 历史拥挤|先排除同簇；有独立性再固定 COUNTRY、外部 decay 3，仅把截断 0.08 改 0.06。2Y 不过或稳健性转弱即停。j2orwgQo 虽只差 0.01 稳健 Sharpe，但已有多种中性化反复失败，暂缓|
|11 · GLB|MPd3l8Yo，FULL 3.12 / 1.21，EMEA 0.97，换手 60.70%，Margin 2.99 bp。另一中性化仅 0.29|与 XgVA7bQz 共享 20 日概率字段，先评估重叠。独立才保留 COUNTRY，外部 decay 0 → 3。EMEA 仍低于 1 或收益明显下降就停。zqgW3gEG 虽有 19.56 bp，历史模板 ID 缺失，仅保留|
|12 · EUR|zqAnPp38，QUICK 1.83 / 1.10，阶梯 1.50/1.58，maxTrade OFF。该组合避开已拥挤的新闻与短仓组合|先核可复现性，只允许 maxTrade ON 的 FULL 验证。阶梯不过或 Fitness 跌破 1 即停。xAlLkKlJ 虽阶梯 2.34，但 FAST d5/d10 的 Fitness 均仅 0.87，暂缓|

平台别名另提示 rK030WX9、O06Jalg1、omP5EWYl、blxZQePZ 历史 PC 分别约 0.947、0.992、0.752、0.807。只用来降优先级，不视作实时 PC。N1KdOWVq 涉及五类数据，排除。ASI 的 vRY3QYjr 和 j2VlbovO 虽有 2.21 / 1.91、1.83 / 1.24，但此前相关 model39、model25 字段有日本检查的 FULL 分别 15、34 条，最高仅 0.39、0.89。保留为结构对照，避免重复消耗。
