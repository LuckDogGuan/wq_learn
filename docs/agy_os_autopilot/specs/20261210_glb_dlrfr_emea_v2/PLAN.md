# Route ⑦ 入队计划：`S3-GLB-DLRFR-EMEA-V2-20261210`

> **2026-12-10 实盘复核**：本目录保留当时 6 条/批的实验规格。广州台账记录该作业 18/18 `RESULTS_UNOBSERVED`。原式直接拆成 4 条/批仍命中已有指纹，`S3-R2-GLB-DLRFR-EMEA-B4-20261210` 12/12 `DEDUP_SKIPPED`。后续 `S3-R3-GLB-DLRFR-EMEA-B4-20261210` 将 `truncation` 单轴调整到 `0.08`，实际发出 3 批、每批 4 条。BRAIN API 确认 3 个父任务均为 `ERROR`、12 个子任务均为 `FAIL`，台账保留 12 条 `RESULTS_UNOBSERVED`。每批上限保持 4 条，平台响应未提供更具体的失败原因。见 [运行配置](../../../../goal/run_config.json)。

- **创建时间（CST）**：2026-12-10 08:16 CST
- **坐标与主题**：`GLB / TOPDIV3000 / D1`（2026-12-07 至 2027-01-03 活跃最高优先主题；`MATCHES_THEMES = 3.4×` + `MATCHES_PYRAMID = 1.2×`，单数据集 ATOM `dl_riskfree_returns`，`category=["other"]`）
- **上轮实测验收（`S3-GLB-DLRFR-EMEA-20261209`，12/18 COMPLETED_FULL）与唯一主卡点**：
  - `-001`（`COUNTRY`, 6/6）与 `-002`（`REVERSION_AND_MOMENTUM`, 6/6）全部 7 分钟内跑通，再出 **2 条双2 + 3.4× 主题 ATOM**（`JjoderW2` Sh=2.37/Fit=2.05/2Y=2.18、`d5YQWvzE` Sh=2.20/Fit=2.00/2Y=2.15），且实证 **`group_zscore(..., country)` 是撬动 `LOW_GLB_EMEA_SHARPE` 的最强单轴杠杆**：
    - `zqgW3gEG`（`COUNTRY`, `group_zscore(..., country)`）：`Sh=1.91, Fit=1.86, TO=12.13%, Mgn=19.56bp, 2Y=2.20, AMER=1.25, APAC=1.97`，**`EMEA = 0.92`（仅差 0.08 过 1.00！）**；较 `SUBINDUSTRY 0.26 -> COUNTRY+subindustry 0.67 -> COUNTRY+sector 0.75 -> COUNTRY+group_neutralize(country) 0.82 -> COUNTRY+group_zscore(country) 0.92` 单调攀升 `+0.66`。
    - `ZYgoQNz1`（`REVERSION_AND_MOMENTUM`, `group_zscore(..., country)`）：`Sh=2.15, Fit=1.83, TO=14.08%, Mgn=14.48bp, 2Y=2.48, AMER=1.38, APAC=1.98`，**`EMEA = 0.86`**（较同档 `subindustry 0.33` 暴涨 `+0.53`）；`xAVnr5Wl`（`signed_power(0.5)`）达 `Sh=2.24, Fit=1.74, EMEA=0.84`。
    - `88VLRVxq`（`COUNTRY`, `group_neutralize(..., country)`）：`Sh=1.99, Fit=2.01, TO=11.94%, Mgn=21.41bp, 2Y=2.19, EMEA=0.82`。
  - **排雷结论（严禁重演）**：
    1. `-003`（`STATISTICAL`, 6/6）全数报 `Sim ERROR: Your simulation probably took too much resource.` → `RESULTS_UNOBSERVED`；且全库历史显示 `GLB/TOPDIV3000` 上 `STATISTICAL (0/6)`、`CROWDING (0/1)`、`SLOW (0/1)` 均易资源超时，本轮**严格锁定高完成率双档 `COUNTRY`（16/18）与 `REVERSION_AND_MOMENTUM`（6/6）**。
    2. `group_cartesian_product(country, sector)` 在 EMEA 小国分桶过细导致 EMEA 跌至 `0.60/0.45`，已排除。
    3. `PC-GLB-PRIORITY-20261209` 因 EMEA < 1.00 被广州挂起留待精修，确认 **`EMEA >= 1.00` 为唯一待破硬闸门**。
- **论坛与经验依据（`forum_kb` + `OPTIMIZATION_LEDGER.json`）**：
  - `42509573118999.qa.md`（SZ83096，91 赞）：机器学习 `probability_label*` 概率输出字段在 GLB 下天然正交，实测 `PC ≈ 0.41–0.48`、`SC ≈ 0.08–0.15`，极具低相关性过线优势；同时平滑窗/截断微调用于临门 0.08 边界冲刺。
  - `EFF-57 / EFF-59`：低滞后平滑（`ts_mean(5/10)`、`ts_decay_linear(5/10/20)`）+ `winsorize(3)` 显著领先长窗；其中 `LLElZEpv`（`ts_mean(5)`）为 QUICK 最高夏普（`-2.21`），`zqgOJxGK`（`ts_mean(5)`）较 `ts_decay_linear(10)` 同步抬升 Sharpe 与 EMEA。
- **控制变量 3×6=18 FULL 设计**（严格对齐 `region_batch_sizes.GLB=6`，全部 `maxTrade="ON"`、`truncation=0.06`、仅用广州 `GLB-TOPDIV3000.json` 已登记 2 个 full-10Y 字段）：
  1. `S3-GLB-DLRFR-EMEA-V2-20261210-001.json`（`COUNTRY`, `decay=0`, 6 FULL）：围绕 `zqgW3gEG`（`EMEA=0.92`）单轴微扫 `group_rank(..., country)`（消除欧洲小国极值偏态）、前置/后置 `winsorize(..., std=3)`（补齐 `-003` 超时未测路径）、低滞后窗与核函数（`ts_decay_linear(5)`、`ts_mean(5)`、`ts_mean(10)`）；
  2. `S3-GLB-DLRFR-EMEA-V2-20261210-002.json`（`COUNTRY`, `decay=5`, 6 FULL）：单轴加 `decay=5` 压低 EMEA 日度噪声并把换手压向/低于 `12.5%` 拐点冲刺 **双2 + `EMEA >= 1.00`**（覆盖 `zqgW3gEG` 原式、`group_rank`、`ts_mean(5)`、`group_rank+ts_mean(5)`、`ts_decay_linear(20)`、`group_scale(..., country)`）；
  3. `S3-GLB-DLRFR-EMEA-V2-20261210-003.json`（`REVERSION_AND_MOMENTUM`, `decay=0`, 6 FULL）：围绕 `ZYgoQNz1`（`Sh=2.15, Fit=1.83, 2Y=2.48, EMEA=0.86`）单轴扫 `group_rank(..., country)`、前置 `winsorize(3)`、`ts_mean(5/10)`、`ts_decay_linear(20)`，以及 >8 算子非 PPA 形态单集双字段 `min(rank(prob0), rank(q5_2))`（`group_rank(..., country)` 避开 PPA 检路径并防 PC 拥挤）。
- **入队方式**：经本地 `ExprValidator` + 广州部署版 `_validate_normal_spec` / `validated_categories` / `sim_tasks` 去重零错预检后，通过标准入口 `scripts/ops/wq_os_ctl.py --ssh guangzhou enqueue --priority 1 --handoff NEXT_BATCH` 入队并保存回执，收执即止不轮询。
