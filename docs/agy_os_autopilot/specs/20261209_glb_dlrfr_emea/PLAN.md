# Route ⑦ 入队计划：`S3-GLB-DLRFR-EMEA-20261209`

- **创建时间（CST）**：2026-12-09 19:20 CST
- **坐标与主题**：`GLB / TOPDIV3000 / D1`（2026-12-07 至 2027-01-03 活跃最高优先主题；`MATCHES_THEMES = 3.4×` + `MATCHES_PYRAMID = 1.2×`，单数据集 ATOM `dl_riskfree_returns`，`category=["other"]`）
- **上轮实测与唯一卡点定位**：
  - `S3-GLB-DLRFR-D2-V2-20261209` 回收 8/12 COMPLETED_FULL（`-003` `SECTOR` 4 条 `RESULTS_UNOBSERVED`），已跑出 **3 条双2（`Sh>2.0 & Fit>2.0`）+ 3.4× 主题 + `2Y>2.13 PASS` 单数据集 ATOM**：
    - `e7NLdvAd`（`COUNTRY`）：`Sh=2.29, Fit=2.08, TO=12.31%, Mgn=16.77bp, 2Y=2.50 PASS, SubU=1.70 PASS, AMER=1.43 PASS, APAC=1.96 PASS, EMEA=0.67 (WARN)`
    - `58rMqmrz`（`SUBINDUSTRY`）：`Sh=2.12, Fit=2.06, TO=12.15%, Mgn=19.43bp, 2Y=2.13 PASS, AMER=1.80, APAC=1.18, EMEA=0.26 (WARN)`
    - `zqgOJx2K`（`SUBINDUSTRY`）：`Sh=2.12, Fit=2.02, TO=12.24%, Mgn=18.57bp, 2Y=2.13 PASS, AMER=1.79, APAC=1.18, EMEA=0.27 (WARN)`
    - `qMOgP3bO`（`COUNTRY`）：`Sh=2.01, Fit=1.92, TO=12.11%, Mgn=18.81bp, 2Y=2.31 PASS, AMER=1.25, APAC=1.90, EMEA=0.75 (WARN)`
    - `QPOE2gm5`（`COUNTRY`, 低拥挤 `ac=68` `quantile_label_5bucket_60day_ohlcv_img_2`）：`Sh=1.91, Fit=1.38, TO=15.56%, Mgn=10.49bp, 2Y=2.07 PASS, AMER=1.20, APAC=1.98, EMEA=0.41 (WARN)`
  - **关键排雷**：历史 100 条 GLB FULL 核验 `LOW_GLB_EMEA_SHARPE` 有 66 条标 `FAIL`（仅短式 PPA 形态显示 `WARNING`），说明 **`EMEA >= 1.00` 是 GLB RA 提交硬闸门**。当前 `qMOgP3bO`（`EMEA=0.75`）与 `e7NLdvAd`（`EMEA=0.67`）距 `1.00` 仅差 `0.25–0.33`，且切换 `SUBINDUSTRY -> COUNTRY` 已实证将 EMEA 抬升 `+0.41..+0.48`（`0.26->0.67`、`0.27->0.75`）。
- **论坛与历史经验依据（`forum_kb` + `OPTIMIZATION_LEDGER.json`）**：
  - `36682204275863.qa.md`（SZ83096）：GLB 上外层 `signed_power(x, 0.5)` 同配置协同提升 Sharpe/Fitness/Margin/2Y 并降 PC（`-0.034`）；`STATISTICAL` 控 PC 最强且 Fitness 最高；`COUNTRY` 抬 Margin 但严禁浪费配额调 `truncation`（non-binding），严禁使用 `ts_target_tvr_decay`（破坏 2Y）。
  - `32223192365207.qa.md`（JR23144）：GLB/TOPDIV3000 上切换 `REVERSION_AND_MOMENTUM` 可带来结构性降 PC，同时剥离反转/动量风格暴露。
  - `INEFF-56`：`global_seasonal_model` 单集 EMEA 天花板死卡 `<=0.24`，本轮不碰 `global_seasonal_model`，集中火力攻克已达 `EMEA=0.75` 且双2 的 `dl_riskfree_returns`。
- **控制变量 3×6=18 FULL 设计**（严格对齐广州 `region_batch_sizes.GLB=6`，全部 `maxTrade="ON"`、`decay=0`、`truncation=0.06`、仅使用广州 `GLB-TOPDIV3000.json` 已登记的 2 个 full-10Y 字段）：
  1. `S3-GLB-DLRFR-EMEA-20261209-001.json`（`COUNTRY`, 6 FULL）：验证内层分组切 `country` / `country*sector`（消除美股主导截面缩放对欧洲国家的压缩）、外层 `signed_power(0.5)`，以及单数据集双字段 `min(rank(reverse(prob0)), rank(q5_2))`（>8 算子彻底避开 PPA 形态伪 PC FAIL 陷阱且降 PC）；
  2. `S3-GLB-DLRFR-EMEA-20261209-002.json`（`REVERSION_AND_MOMENTUM`, 6 FULL）：验证风险模型中性化剥离欧洲风格回撤并大幅降 PC（覆盖 `subindustry` / `sector` / `country` / `country*sector` / `signed_power(0.5)` / `ac=68` 双胎）；
  3. `S3-GLB-DLRFR-EMEA-20261209-003.json`（`STATISTICAL`, 6 FULL）：验证统计风险中性化（SZ83096 最高 Fitness + 最低 PC 档位）配合内层 `country` / `country*sector` / `winsorize(ts_decay_linear(20), 3)` 与单数据集 `min(rank, rank)` 融合。
- **入队方式**：经本地 `ExprValidator` + 广州部署版 `_validate_normal_spec` / `validated_categories` / `sim_tasks` 去重零错预检后，通过标准入口 `scripts/ops/wq_os_ctl.py --ssh guangzhou enqueue --priority 1 --handoff AUTO` 入队并保存回执，不轮询等待回测。
