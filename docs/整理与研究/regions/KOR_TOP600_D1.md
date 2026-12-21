# 地区独立作战档案：`KOR / TOP600 / D1`（韩国市场 · `1.6×` 空白行为金融探针）

> **2026-12-18 合并入口**　当前按 Region × Universe × Category 的实测覆盖、候选和待验证研究见 [新版 KOR 地区知识库](../因子研究经验/地区研究/KOR/README.md)。下文为历史研究档案和当时实验/策略记录；当前倍率、准入、门槛、槽位和队列以最新配置及实际证据核验。


- **宇宙范围**：合法 D1 仅 **`TOP600`**（唯一主池）。
- **市场与规则**：单一市场（不支持 `COUNTRY`），常规 D1 门槛（`Sh>1.58, Fit>1.0, 2Y>1.58`, 经验 `M≥10bp`），1 并发槽；账号当前 **`0` OS**，6 大主塔全享 **`1.6×`**。
- **微观结构**：韩国股市（KOSPI/KOSDAQ）散户交易占比极高、主题轮动与社交论坛情绪强烈，行为金融偏差（外推/显著性/连涨反转）与论坛多空情绪具有突出的本土定价 alpha。
- **首轮实盘核验探针（2026-11-25 `cnhkmcp`）**：
  - **`behavioral_signals`**（`model` **`1.6×`**, `VECTOR` [单值伪 VECTOR，强制只用 `vec_avg`], `cov=86.8%`, `dCov=0.9507`）：`visual_price_path_shape_score` (`aCnt=0`), `consecutive_return_streak_length` (`aCnt=0`), `extreme_daily_return_indicator` (`aCnt=1`), `chronological_return_sequence_correlation` (`aCnt=3`), `price_path_curvature_measure` (`aCnt=5`), `salience_weighted_return_score` (`aCnt=7`) *(严禁裸排 `total_equity_market_value_usd`)*。
  - **`equity_forum_data`**（`other` **`1.6×`**, `VECTOR`, `cov=89.5%`, `dCov=0.9507`）：`distinct_user_count_per_platform` (`aCnt=0`), `total_distinct_participants_count` (`aCnt=2`), `aggregate_comment_volume` (`aCnt=3`), `aggregate_buy_opinion_score` (`aCnt=6`), `aggregate_sell_opinion_score` (`aCnt=7`)。
- **独立漏斗快照**：`data/exports/kor_ra_funnel_latest.json`。

- **2026-11-25 19:16（1 小时定时检查 #1）**：`KOR / behavioral_signals` 完成 `38` 条 `0` 命中（最高 `+0.52`），已止损停跑，KOR 直切散户论坛情绪 **`equity_forum_data`**（`1.6×`）。

- **2026-11-28 09:20 Codex 巡检 [V]**。守护日志确认 KOR/model138 免额线 56 条完成，1 条正向 Sharpe≥0.80（1.79%），最高 0.81，已触发早停。平台 `6XGqboq5` 的 Sharpe 0.81、Margin 21.83bp。后续由现有守护队列切换活动。
- **2026-11-28 17:48 CST（2小时定时复盘 #30：为 `KOR:1` 补入纯 `MATRIX` 常规新集 `KOR_M109_FUND_NORM` (`model109`, `1.6x`) 与 Phase-2 100% 免额集 `KOR_M31_ERQ_FREE` (`model31`, `cov=1.000, aCnt=0`)！）**：
  - 经 BRAIN `/data-fields` 实盘核验，为 `0-OS` 空白 `KOR/TOP600`（全塔 `1.6×` 倍率）补入两大高覆盖纯 `MATRIX` 机构数据集：① 常规队列 **`KOR_M109_FUND_NORM`（`KOR/TOP600/model109`，8 个分析师预期扩散与周转率 `MATRIX` 字段 `cov=0.802..0.907, dCov=0.951, aCnt=0..4, maxTrade=ON`）**；② Phase-2 免额队列 **`KOR_M31_ERQ_FREE`（`KOR/TOP600/model31` StarMine Earnings Quality，8 个 `alphaCount == 0` 纯 `MATRIX` 字段 `cov=1.000, dCov=1.000, maxTrade=ON`）**！

### 2026-11-28 18:20 CST · model109 常规快筛

- [V] model109 当日完成 24 条 D1 QUICK NORMAL，1 条正向 Sharpe≥0.80、0 条≥1.25，最高 0.90（pwW1GaEv）。8 条排队、8 条在途，另 8 个唯一指纹因轮询卡在 0.35 达 360 秒而单次对账仍未观测。

### 2026-11-28 21:20 CST · model109 在途与单次对账

- [V] D1 QUICK NORMAL 本窗新增 296 条、13 条正向 Sharpe≥0.80、0 条≥1.25。全日完成 320 条，14 条≥0.80。BRAIN 确认最高 `MPgKokKz` 的总体 Sharpe 1.10、Fitness 0.77、原始 2Y 1.72，仍有两项基础 FAIL。
- [V] 年度换手变化 RAM 与预期扩散 INDUSTRY 两批各 8 条停在进度 0.35 达 360 秒。16 个唯一指纹各对账一次，仍未观测。全日未观测 24 条。21:14:48 有 80 排队、8 已发、0 待对账，21:20–次日 00:20 沿这条现有队列继续。


### 2026-11-29 00:20 CST · model109 常规收口

- [V] 本窗 88 条 D1 NORMAL QUICK，6 条达正向 0.80、0 条达 1.25。当天 model109 完成 408，20/0 命中，24 条未观测留原记录。最后一批 21:59:55 完成，当日无排队或在途，旧 11-25 的 32 条 FULL 另计。守护日志显示 1,904 NORMAL 时因常规队列断档休眠。
- [V][U] 七日 Sharpe 1.25→1.10 多 1 个母版（0→1）。`MPgKokKz` 平台 Sharpe 1.10、Fitness 0.77、原始 2Y 1.72，同参 FULL 待验。

### 2026-11-29 01:43 CST · 常规队列已收口

- [V] 累计 NORMAL 408 QUICK、Alpha0 16 QUICK。最近三小时 0，前窗 232（77.33 条/小时）。守护队列已收口，今日排队、在途、待对账均 0，当日未观测仍 24。旧日 32 条 FULL 在途单列。
- [V][U] 七日观察池放宽后仍仅 `MPgKokKz` 一条，Sharpe 1.10、Fitness 0.77、原始 2Y 1.72，无匹配 FULL，留待同地区续接。

### 2026-11-29 03:12 CST · 常规收口后空闲

- [V] 纽约 11-28 累计 NORMAL 408 QUICK、Alpha0 16 QUICK。本窗 0、前窗 96 条 QUICK，每小时 0/32。今日排队、在途、待对账均 0，未观测 24，跨日 32 条 FULL 在途遗留。七日观察池 0→1，同参 FULL 为 0，`MPgKokKz` 的平台原始 2Y 1.72 已复核。


### 2026-11-29 06:11 CST · 广州常规供给核对

- [V] 纽约 11-28 截止 06:11:35 北京时间，本窗三小时完成 0。累计 408 NORMAL QUICK、16 Alpha0 QUICK，前窗也为 0。当日排队/在途/待对账/未观测 0/0/0/24，跨日 32 FULL 在途。七日观察池 0→1、同参 FULL 0。 原始报告 `guangzhou_review_20261129_061134_2982403_BJT.json`。

### 2026-11-29 09:18 CST · 广州常规供给核对

- [V] 纽约 11-28 截至 09:18:05 北京时间，最近两段三小时均完成 0。累计 NORMAL QUICK 408、Alpha0 QUICK 16；当日排队/在途/待对账/未观测 0/0/0/24，跨日 0/32（旧 FULL）。七日观察池 0→1，新增母版的 BRAIN 原始 2Y 为 1.72，同参 FULL 0。 原始报告 `guangzhou_review_20261129_091805_1401064_BJT.json`。

### 2026-11-29 12:14 CST · 广州常规供给核对

- [V] 纽约 11-28 累计 NORMAL FULL/QUICK 0/408，Alpha0 0/16。两窗均 0，正向两档均 0，今日排队/在途/待对账/未观测 0/0/0/24，跨日 0 排队、32 在途，最老 11-25 20:20:12 北京时间。七日观察池 0→1，同参 FULL 0。原始报告 `guangzhou_review_20261129_121444_265.json`。

### 2026-11-29 15:11 CST · 纽约换日常规供给核对

- [V] 纽约 11-29 截至北京时间 15:11:09，NORMAL FULL/QUICK 和 Alpha0 FULL/QUICK 均 0/0。当日排队、在途、待对账、未观测均 0。09:11:09–12:11:09 与 12:11:09–15:11:09 两窗均为 0 完成/小时，QUICK 两档 0/0。跨日账面遗留 0 排队、32 在途，最老发出 11-25 20:20:12（北京）。七日观察池 0→1，同参 FULL 与硬检通过均 0。单地区接续顺序下本区空闲。 原始报告 guangzhou_review_20261129_151108_6445577_BJT.json。

### 2026-11-29 18:20 CST · 常规供给复核

- [V] 截至北京时间 18:20:15（纽约 11-29 05:20:15），NORMAL FULL/QUICK 和 Alpha0 FULL/QUICK 均 0/0。当日排队、在途、待对账、未观测均 0。12:20:15–15:20:15 和 15:20:15–18:20:15 两窗 FULL/QUICK、每小时完成数及 QUICK 两档命中均为 0。跨日排队/在途 0/32，最老 11-25 20:20:12（北京）。七日观察池 0→1，同参 FULL 与硬检通过均 0。本区按单地区研究顺序空闲。原始报告 `guangzhou_review_20261129_182014_8227321_BJT.json`。

### 2026-11-29 21:20 CST · 常规队列复核

- [V] 截至北京 21:17:46（纽约 11-29 08:17:46），当日 NORMAL 与 Alpha0 的 FULL/QUICK 均 0/0，排队、在途、待对账、未观测均 0。15:17:46–18:17:46 与 18:17:46–21:17:46 两窗 FULL/QUICK、速率和 QUICK 两档命中均为 0。跨日排队/在途 0/32，最老 11-25 20:20:12（北京）。七日母版 0→1，同参 FULL 和硬检均为 0。按单地区顺序空闲。原始报告 `guangzhou_review_20261129_211745_8249100_BJT.json`。

### 2026-11-30 00:20 CST · 广州常规供给检查

- [V] 截至北京 00:14:20（纽约 11-29 11:14:20），当日 NORMAL 与 Alpha0 的 FULL/QUICK 均为 0/0，排队、在途、待对账、未观测均为 0。北京 11-29 18:14:20–21:14:20 和 21:14:20–次日 00:14:20 两个三小时窗的 FULL/QUICK、每小时完成数、QUICK 正向两档与新增未观测均为 0。跨日排队/在途 0/32，最老 11-25 20:20:12（北京）。七日观察池母版 0→1，同参 FULL 和硬检通过均 0。原有方向保持空闲，新增观察池母版 MPgKokKz 的原始 2Y 为 1.72。 快照 `guangzhou_review_20261130_001419_7059890_BJT.json`。

### 2026-11-30 03:20 CST · 广州 D1 巡检

- [V] 截止北京 03:18:49、纽约 11-29 14:18:49。纽约日 NORMAL 与 Alpha0 的 FULL/QUICK 均为 0/0，当日排队、在途、待对账、未观测均为 0。前窗北京 11-29 21:18:49–11-30 00:18:49，本窗 00:18:49–03:18:49，两窗 FULL/QUICK、完成速率、QUICK 两档、新增未观测均为 0。跨日排队/在途 0/32，最老发出 11-25 20:20:12（北京）。七日去重母版 0→1，同参 FULL 和硬检通过均为 0。本轮常规接续在 EUR，KOR 处于计划空闲。 原始快照 `guangzhou_review_20261130_031848_9341028_BJT.json`。

### 2026-11-30 06:20 CST · 广州 D1 巡检

- [V] 截止北京 06:20:28、纽约 11-29 17:20:28。纽约日 NORMAL 和 Alpha0 各 0 FULL、0 QUICK，排队、在途、待对账、未观测均 0。北京 00:20:28–03:20:28 和 03:20:28–06:20:28 两窗 FULL、QUICK、完成速率、QUICK 两档及新增未观测均为 0。跨日账面排队/在途 0/32，最老发出时间为北京 11-25 20:20:12。七日去重母版 0→1，同参 FULL 和硬检通过均 0。增量母版 `MPgKokKz` 的平台原始 2Y 为 1.72，尚无同参 FULL。 原始快照 `guangzhou_review_20261130_062027_5649360_BJT.json`。


### 2026-11-30 09:20 CST · 广州 D1 巡检

- [V] 截止北京 09:18:25、纽约 11-29 20:18:25。纽约日 NORMAL 和 Alpha0 各 0 FULL、0 QUICK，排队/在途/待对账/未观测均 0。北京 03:18:25–06:18:25 与 06:18:25–09:18:25 两窗 FULL、QUICK、每小时完成、两档正向命中和新增未观测均 0。跨日排队/在途 0/32，最老北京 11-25 20:20:12。七日观察池去重母版 0→1，同参 FULL 和硬检通过均 0。 当日空闲，继续按单地区顺序等待。 原始快照 `guangzhou_review_20261130T011824540Z.json`。
