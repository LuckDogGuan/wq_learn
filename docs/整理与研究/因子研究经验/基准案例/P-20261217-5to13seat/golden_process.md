# Golden Process — P-20261217-5to13seat

> **盲测禁看**。本文记录 2026-12-17/18 会话 `1470435d-5dfa-4917-9bb6-573cca9c4fdb` 中后来被证明有效的关键动作、触发条件与证据定位。

## 1. 起点判断（先审计，不急于挑 5 个）

1. 先按用户要求暂停 `jobos8`，确认 0 后台模拟在跑；把「找 5 个」当作下限而非终点。
2. 不直接沿用库存标签：用 `119 OS + 1,464 pnl_series` 对 `2,600` 条 IS 库存做**最新 OS 日频 SC 重算**与跨区两两相关矩阵（`.diff()` 日收益）。
   - 证据：`HANDOFF_20261216_140016_46a4bfda.md`；`optimization_playbook_10plus_le2cat.md` 首段；transcript step 135。
3. 先做**前置剪枝**：高 SC 撞车项直接淘汰（如 `9q876RQ1` OS_SC=0.805）；对高 SC 但机制强的种子改用 `vector_neut`/换层去相关（如 `58A0XM6n` OS_SC=0.624）。证据：transcript step 135。
4. 对全历史 162,383 条回测做覆盖审计，定位 5 个结构性盲区：算子覆盖（18/81 活跃）、`vec_*` 只用 `vec_avg`、层序 99.87% 为 `OUTER_GROUP(INNER_TS)`、骨架前 25 条占 54.2%、设置层锁死 `SUBINDUSTRY`/decay=0。证据：`历史基线/20261217_五席蓝图原始记录.md` 第一节。

## 2. 关键有效动作链

### 阶段 A：精准抢救 + 新骨架发散（Waves 1–10）

1. **轨道 B（1-FIX 单轴抢救）**：对仅差 1 项阻塞检查的种子，每个只改 1 个杠杆（`adv20` 门控、切 universe、换中性化、ATOM→RA 规则、换层）。Wave 1 30 条即出 3 条 USA 0-FAIL（`npe0NA63` S=1.96/F=2.30/M=49.5bp/OS_SC=0.388；`le5xWM58` cauchy 版 S=1.77/F=2.40/M=55.3bp/OS_SC=0.310）。证据：transcript step 135/154。
2. **轨道 C（新骨架 × 未测算子 × 换层 × 蓝海集）**：`vec_stddev/vec_max/days_from_last_change/group_backfill/ts_regression/densify(bucket)/vector_neut` + SW-01..10 换层；蓝海集 `USA/model239,pv20`、`GLB/model243`、`EUR/risk60`、`ASI/pv29`。Wave 2 斩获 USA 双 2 `qMYbWkLK`（2.04/2.40/49.4bp/OS_SC=0.392）；发现 `EUR/risk60` 非对称 `scale(long=1.3, short=0.7)` 单步 +0.60 Sharpe。证据：transcript step 154/168；`OPTIMIZATION_LEDGER.json#EFF-85`。
3. **单槽独占 PC 实测**：每波收口后确认 0 模拟，`max_slots=1` 逐条测 PC；用 `ge70` 桶大小决定抢救/止损。Wave 3 后锁定 6 条互不互斥（两两 ≤0.505）。证据：transcript step 183/201。
4. **关键分支：categories > 2 一票否决**。`LL82Y1EL`（3 类）与 `gJr5xGRe/pwWpnYKo/np6XlP13`（4 类）虽低 SC/低 PC，仍按用户口径全部放弃并清标。证据：transcript step 414；`OPTIMIZATION_LEDGER.json#INEFF-87`。
5. **ATOM→RA 规则红利**：仅卡 `LOW_2Y_SHARPE` 的单集因子拼入正交第 2 数据集转 RA；仅卡 `IS_LADDER_SHARPE` 的多集因子拆回最强单集做 ATOM。证据：`历史基线/20261217_五席蓝图原始记录.md` 盲区 A。
6. **`quantile(gaussian)` 作为单步降 PC 杠杆**：把外层 `rank` 换成 `quantile(..., driver="gaussian")` + 温和放长 decay，常可把 PC 0.710–0.735 直接压过 <0.70（如 `vR2Mr5Yw` PC=0.7415 → `Wjokv9bQ` PC=0.6891）。证据：`OPTIMIZATION_LEDGER.json#EFF-83`。
7. **`quantile(cauchy)` + 严格 2 类融合**：USA 期权偏度单集 ge70=770，用 `other545`（0-OS 第 2 类）+ `quantile(cauchy)` + RAM/STATISTICAL 压到 ge70=0（`78vOeL8L` PC=0.6504、`1YlvrNqW` PC=0.6910，相关 0.5752）。证据：`OPTIMIZATION_LEDGER.json#EFF-82`。
8. **动态波动率分桶**：`densify(bucket(rank(ts_std_dev(returns,22)), range="0,1,0.2"))` 把 USA 期权簇 ge70 从 770 压至 2。证据：`#EFF-84`。

### 阶段 B：121-OS 重算与互斥矩阵（Waves 11–19）

1. 每波结果统一算 `121-OS SC`（Full/4Y）与对已锁定席位的最大相关 `maxLk`；SC>0.60 或 maxLk 超线的直接淘汰。
2. 平台自动打标 `Useful`/`SC_PASS`/`PC_IS_HIGHT` 与本地台账同步；`EFF-82..86`、`INEFF-87..91` 写入 `OPTIMIZATION_LEDGER.json`。证据：transcript step 424/702；`optimization_playbook_10plus_le2cat.md`。
3. 关键止损：`mdl110` 单/融合 PC 0.84–0.88；ASI 单集 `rsk60_offer` robust ratio <0.90；GLB 冷门盲扫 <3% 命中；US_SHORT 重衰减 Sharpe 崩；`imb5` 单集 PC 地板 0.73–0.79。证据：`#INEFF-89..96`。

### 阶段 C：高 Margin 冲击（Waves 20–26）

1. **`signed_power(quantile(..., driver="gaussian"), p=2.0..4.0)` + decay 12–15 + truncation 0.10 三连击**：p 每 +0.5 约降 PC `-0.05`，同时抬 Margin、降 SC。`3qkgpn6z (PC=0.741, 11.9bp) → 1YlLY8LX (sp3.5, PC=0.545, 16.0bp)`；`d53ebpWK (PC=0.834, 22.8bp) → gJgK6q9O (sp4.0, PC=0.6323, 33.4bp)`。证据：`#EFF-92`。
2. **`ts_target_tvr_hump/decay` 只包有界信号**：包在 `quantile(gaussian)`/`tail`/`signed_power` 外层可把 TVR 压到 3.6–4.8%、Margin 拉到 30.8–39.4bp；**严禁包在 `quantile(cauchy)` 外层**（动态衰减被无限方差极值锁死，Sharpe 2.62→0.16–0.54）。证据：`#EFF-96`、`#INEFF-97`。
3. **同一对 EUR 字段做双席正交裂变**：`RAM + sp4.0`（`gJgK6q9O` 33.4bp）vs `STATISTICAL + SW-02(ts_zscore(group_rank(eb60, subindustry), 66)) + sp2.0`（`9qdKqZEK` 12.0bp），两两相关 0.5356 ≤0.60。证据：`#EFF-93`。
4. **`60day_ohlcv_img (label0 取反) × fnd44_fscore`**：比 `20day_ohlcv_img × cashflow_accruals` 拥挤度低 3–8 倍，与 `wp2XaZ06` 相关仅 0.3293，锁定第 3 席 GLB/TOPDIV3000 主题（`akQMmzx2` 13.0bp，PC=0.6987）。证据：`#EFF-94`。
5. **`FAST` 中性化在 ASI**：`88Erm8OX` Margin +37%（7.3→10.0bp）、PC=0.6464、与 `wp2X6dKx` 相关从 0.3420 降到 0.2257。证据：`#EFF-95`。
6. **`vector_neut` + `tail` + `sp2.5` + d=16（ARC 延伸）**：两大家族同步抬 Margin、提 Fitness、压 PC。证据：`#EFF-100`。

### 阶段 D：13 席锁定与交付验证

- 13 席全部满足：FULL 0-FAIL/0-BLOCK_WARN、严格 ≤2 类（effective≥1）、121-OS SC ≤0.536、新鲜独占 PC <0.70（ge70=0）、13×13 两两日频相关 ≤0.5658（76/78 ≤0.3420）。
- 全量 13 席均值 Margin 11.52bp（Top-5 18.74bp，最高 33.4bp）。证据：`optimization_playbook_10plus_le2cat.md` 第一节与第二节矩阵。

### 阶段 E：ARC 延伸（2026-12-18，Wave 1–3）

1. 先做 294 个平台 `RA_PARENT` / 937 个 `RA_CHILD` 与 13 席四区覆盖交集审计；确认 `dl_riskfree_returns/techindi_model/oth566/us_short_sale/option8` 等单区字段不能跑 ARC。
2. 平台硬规则：`POST /simulations` 必须单对象（`REGION_AGNOSTIC` 数组会 ERROR/CANCELLED）；Gold 在途子槽硬上限 6；`maxTrade/maxPosition=OFF`（ASI 自动 ON）；PC 只查 `RA_CHILD`。
3. Wave 1–3 共 35 父本 / 122 子本，6 个父本达 ≥2 区 0-FAIL：首个可提交保底冠军 `N1J6jL2p`（GLB `rKNLz90j` 0-FAIL，PC=0.6863 ge70=0；EUR PC=0.7504 未过）；Wave 3 产出 4 个双区 0-FAIL 父本（`QPNjKLXr`、`mL0Amp8X`、`qMYdWVnK`、`LLm6ZY0m`）。证据：`HANDOFF_20261218_132440_1470435d.md`；`scratch/arc_wave1..3_results.json`；`#EFF-97..101`。

## 3. 触发条件表（If → Then）

| 触发条件 | 动作 |
|---|---|
| 候选仅差 1 项阻塞检查 | 单轴 1-FIX 抢救，每因子只改一个杠杆 |
| 候选 categories > 2 | 立即放弃，不因 SC/PC 好而保留 |
| 单集高拥挤（ge70 > 50） | 不再调 decay/中性化，直接止损或做严格 2 类正交融合 |
| PC 在 0.70–0.78 且 ge70 桶 ≤10 | 可抢救：`quantile(gaussian)`、`signed_power` 提幂、`vector_neut`、换层 |
| PC 0.710–0.735 且 ge70=1..4 | 单步把外层 `rank` 换 `quantile(gaussian)` + 温和放长 decay |
| 已过 0-FAIL 但 Margin 低 | 在有界信号外层加 `ts_target_tvr_hump/decay`；或 `signed_power(quantile(gaussian), p)` 提幂 |
| 要降 SC 且保 Margin | 121-OS 重算 + 两两相关矩阵；同族只留 1 席；跨区 0-OS 天然正交 |
| 13:00–15:59 CST | 不调 PC；先跑回测/离线审计 |
| 0 模拟在跑且需 PC | `max_slots=1` 单槽独占逐条查，记录 ge70/ge80 |
| ARC 选腿 | 字段四区交集 ≥2；单对象 POST；每批 6 子槽；PC 只查 `RA_CHILD` |

## 4. 证据定位

- 会话：`C:\Users\31186\.gemini\antigravity\brain\1470435d-5dfa-4917-9bb6-573cca9c4fdb\.system_generated\logs\transcript.jsonl`（step 0/85/135/154/168/183/201/424/702/791/805/820/832/845/863/869/875/887/917/1061/1085/1110/1126）
- 总账：`optimization_playbook_10plus_le2cat.md`（13 席表、13×13 矩阵、Waves 20–26 规律）
- 蓝图：`alpha_5slot_deep_audit_and_expansion_blueprint.md`
- 台账：`docs/agents/OPTIMIZATION_LEDGER.json`（EFF-82..100、INEFF-87..106）
- 历史基线：`docs/整理与研究/因子研究经验/历史基线/20261217_五席蓝图原始记录.md`
- 结果 JSON：`1470435d/scratch/wave4_full_28_results.json`、`wave21..26_results.json`、`arc_wave1..3_results.json`
