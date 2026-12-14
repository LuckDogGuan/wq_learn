# Route ⑦ 入队计划：`S3-GLB-D2-TOWER-20261212`

- **创建时间（CST）**：2026-12-12 08:22 CST
- **坐标与主题**：`GLB / TOPDIV3000 / D1`（2026-12-07 至 2027-01-03 活跃最高优先主题；`MATCHES_THEMES = PASS` + `MATCHES_PYRAMID = PASS`，2.0× 双塔：`GLB/D1/OTHER + GLB/D1/MODEL` 与 `GLB/D1/OTHER + GLB/D1/FUNDAMENTAL`，两类合规且非 PPA 形态）
- **上轮实证与唯一主卡点**：
  1. 广州 2026-12-11 18:15 CST 定档 `GLB 3×6` 后，近 3 小时（22Z/23Z/00Z）**零 HTTP 429**、GLB FULL 完成率 **85–95%**，队列中 **`PENDING S34 = 0`**，当日 `stage34` 仅用 `149 / 1,500–2,000`、`dispatch_remaining = 2,774`（距 13:00 CST 换日 ~4.6h）。
  2. 2026-12-11 夜间自动精修首次打出 **`9q8WWOwx`**（`global_seasonal_model + dl_riskfree_returns`, `COUNTRY, decay=0, tr=0.06`）：**0-FAIL + `PRECHECK_USEFUL`**（`Sh=3.13, Fit=1.21, TO=60.84%, Mgn=3.01bp, Lad=3.79/2.37, AMER=2.05, EMEA=1.03 PASS, APAC=2.63, SC=0.268, PC=0.693`）及同族 **`xAVbwzrl`**（`Sh=3.06, Fit=1.17, TO=60.69%, Mgn=2.93bp, EMEA=1.02 PASS, PC=0.7043`）——两者均**从未测过 `decay>0` 或 TVR/平滑降换手**，`TO≈61%` 是拉低 `Fitness`（1.21→冲>2.0 双2）与 `Margin`（3.0bp→冲>=10bp）的唯一瓶颈。
  3. 同步新出正交基本面+ML 双塔强种 **`KPvJxgAg`**（`dl_riskfree_returns + fundamental44`, `SUBINDUSTRY, decay=10`：**双2 `Sh=2.52, Fit=2.00`, `TO=9.74%, Mgn=16.11bp, Lad=2.45/2.02`**）与 **`mLdoeYzx`**（`d=5`, `Sh=2.64, Fit=1.97, TO=14.74%, Mgn=11.14bp`），仅因使用 `SUBINDUSTRY` 卡在 `EMEA=0.44`，**从未测过 `COUNTRY` 中性化或 `group_zscore/group_neutralize(..., country)`**（`EFF-60/62` 已实证该单轴可抬升 EMEA `+0.50~+0.75` 且 `MPd1216k` 已破 `1.18 PASS`）。
- **排雷与护栏遵守**：
  - 严禁 `STATISTICAL`/`CROWDING`/`SLOW`（`INEFF-60` GLB 资源超时）；全批次锁定高完成率 `COUNTRY`。
  - 严禁 `+`/`*`/`trade_when`/`lambda_max>1`；`decay ∈ {0, 5, 10}`；全开 `maxTrade="ON"`、`truncation=0.06`；单批固定 **6 条**（`3×6=18 FULL`）；全部 4 个字段已核验登记于广州 `metadata/GLB-TOPDIV3000.json`（覆盖率 84.8%–99.9%，全 MATRIX，杜绝 `INEFF-65`）。
- **3×6 = 18 FULL 控制变量设计**：
  1. `-001.json`（`COUNTRY`, `decay=5`, `tr=0.06`, 6 FULL）：① `9q8WWOwx` 单轴 `decay=0→5`；② `xAVbwzrl` 单轴 `decay=0→5`；③ `9q8WWOwx` + 内层 `country` 分组；④ `xAVbwzrl` + 内层 `country` 分组；⑤ `mLdoeYzx`（`fnd44+dlrfr`, `d=5`）单轴 `SUBINDUSTRY→COUNTRY`；⑥ `mLdoeYzx` + `COUNTRY` + 内层 `country` 分组。
  2. `-002.json`（`COUNTRY`, `decay=10`, `tr=0.06`, 6 FULL）：① `9q8WWOwx` 单轴 `decay=0→10` 逼近 `12.5%` 换手拐点冲双2+10bp；② `xAVbwzrl` 单轴 `decay=0→10`；③ `9q8WWOwx` `d=10` + 内层 `country`；④ `KPvJxgAg`（双2 `Sh=2.52/Fit=2.00/TO=9.74%/Mgn=16.11bp`）单轴 `SUBINDUSTRY→COUNTRY`；⑤ `KPvJxgAg` + `COUNTRY` + 内层 `country`；⑥ `MPd1216k` 破线核（`group_neutralize(winsorize(ts_mean(...,5),3),country)`）× `fnd44_cashflow_accruals`（`d=10` 降 PC + 稳 EMEA + 保双2）。
  3. `-003.json`（`COUNTRY`, `decay=0`, `tr=0.06`, 6 FULL）：① `9q8WWOwx` 外层 `ts_target_tvr_decay(..., lambda_min=0, lambda_max=1, target_tvr=0.12)`；② `9q8WWOwx` `target_tvr=0.15`；③ `xAVbwzrl` `target_tvr=0.15`；④ `9q8WWOwx` 内层 `ts_decay_linear(...,5)` + `group_zscore(...,country)`（L2→L4 无 rank 外平滑）；⑤ `9q8WWOwx` 复用 `MPd1216k` 核（`ts_mean(5)+winsorize(3)+group_neutralize(country)`）；⑥ `MPd1216k` 核 × `fnd44_cashflow_accruals`（`d=0` 无 decay 对照）。
- **入队方式**：经本地 `ExprValidator` + 广州 live `_validate_normal_spec` / `validated_categories` / `sim_tasks` 去重零错校验后，通过 `scripts/ops/wq_os_ctl.py --ssh guangzhou enqueue --priority 1 --handoff NEXT_BATCH` 标准入口入队，收执即止不轮询。
