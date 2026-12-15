# S3-GLB-FND44-PCRESCUE-20261214 · GLB/TOPDIV3000 2.0× 双塔 PC 降维与低拥挤 60D/fnd44 正交冲刺（3×6 = 18 FULL）

- **作业 ID**：`S3-GLB-FND44-PCRESCUE-20261214`
- **路线与批次**：`agy_os_autopilot_v1` · `S34 / FULL` · `priority=1` · `handoff=NEXT_BATCH` · `3×6 = 18 FULL`（对齐 GLB 固定 `3×6` 单波次）
- **坐标与倍率**：`GLB / TOPDIV3000 / D1` · 活跃主题 `GLB_TOPDIV3000_20261207`（2.0× 主题 + `GLB/D1/FUNDAMENTAL` 1.4× / `GLB/D1/OTHER` 1.2×，两类合并有效倍率 ≥2.2×）
- **基线依据**：
  - `kqvvbedO`（`COUNTRY d=10 tr=0.06 maxTrade=ON`）：`Sh=2.04, Fit=1.63, TO=8.95%, Mgn=17.86bp, SubU=1.72 PASS, Lad=2.18 PASS, EMEA=1.20 PASS, SC=0.452` → **唯一阻塞 `PC = 0.7400`**（直方图 `alphas_ge_070=5, alphas_ge_080=0`，判定 `PC_RESCUE_NEAR_SPARSE`）；
  - `3q113gbz`（同簇，`Mgn=22.54bp, TO=6.76%, EMEA=1.14 PASS, SC=0.425`）：`PC = 0.7456`（`alphas_ge_070=4, alphas_ge_080=0`），相对 OS `9q8WWOwx` 相关性仅 `0.452`（完全正交）；
  - 单字段基线实证：`fnd44_cashflow_accruals`（`ac=413`, `+1.09 Sh / 15.96–27.91bp`）、`fnd44_score`（`ac=189`, `+1.02 Sh / 14.26–22.17bp`）、`fnd44_mscore`（`ac=102`, `+0.77 Sh`）均为正向强基本面腿；`probability_label0_2quantile_60day_ohlcv_img`（`ac=409`, 反转后单字段双2 `Sh=2.29/Fit=2.08` 且社区 SZ83096 实证 `PC=0.41–0.48`）与 `quantile_label_5bucket_60day_ohlcv_img_2`（`ac=68`）此前在广州账本中**零次**与 `fnd44_cashflow_accruals`/`fnd44_score` 配对测试 `COUNTRY` FULL。
- **排雷排除**：
  - `EXPANSION.md` #06（`region_value_momentum_rank`）与 #08（`ev_to_ebitda_relative_score`）在广州实盘 `/root/worldquont/data/job_os/metadata/ASI.json` 中**缺失**，若直接投递将复演 `INEFF-65` 瞬时冻结；
  - `EUR 0mGZXnR2` 簇 3 子代 `PC=0.8031–0.8381` 已拥挤止损；`EUR WjYxmdWd` 同族在 `maxTrade=ON` 下夏普塌缩（`INEFF-59`）；`USA` 31 条 FULL 换手深缺口（`Fit<=0.76, Mgn<=4.53bp`）。

## 三批 18 条单轴设计（严格 `<=2` 类：`fundamental + other`，全 `maxTrade="ON"`，零 `+`/`*`/`trade_when`）

### `-001`（6 FULL · `kqvvbedO` `PC=0.7400 -> <0.70` 直接单轴结构降 PC）
1. `GLB_KQV_DUAL_MAX_D10`：对偶最大变换 `reverse(min(rank(reverse(A)), rank(reverse(B))))`（改变尾部分布切入 `PC<0.70`）
2. `GLB_KQV_SP05_D10`：外层 `signed_power(zscore(...), 0.5)`（SZ83096 验证降 PC + 提夏普/Fitness）
3. `GLB_KQV_SP15_D10`：外层 `signed_power(zscore(...), 1.5)`（凸权重重塑）
4. `GLB_KQV_GRANK_D10`：内层 `group_zscore -> group_rank(..., country)`（国家内均匀秩去极值）
5. `GLB_KQV_RAM_D10`：外层中性化 `COUNTRY -> REVERSION_AND_MOMENTUM`（JR23144 验证结构降 PC）
6. `GLB_KQV_TSZ66_D10`：高拥挤 `20day` 腿加 `ts_zscore(..., 66)`（`EFF-61` 同款降 PC `-0.26` 机制）

### `-002`（6 FULL · 替换高拥挤 `20day (ac=1250)` → 低 PC `60day (ac=409 / ac=68)` × `fnd44_cashflow_accruals`）
1. `GLB_60D0_FND44CF_D5`：`reverse(60day_label0)` × `fnd44_cashflow_accruals`（`COUNTRY d=5`）
2. `GLB_60D0_FND44CF_D10`：同式 `COUNTRY d=10`（`kqvvbedO` 直镜像）
3. `GLB_60D0DEC10_FND44CF_D0`：`zqgW3gEG` 原 `ts_decay_linear(60day_label0, 10)` 反转腿 × `fnd44_cashflow_accruals`（`COUNTRY d=0`）
4. `GLB_60D0_FND44CF_DUAL_D5`：对偶最大形态 `reverse(min(rank(60day_label0), rank(reverse(fnd44_cf))))`（`COUNTRY d=5`）
5. `GLB_60D5B2_FND44CF_D5`：蓝海 `quantile_label_5bucket_60day_ohlcv_img_2 (ac=68)` × `fnd44_cashflow_accruals`（`COUNTRY d=5`）
6. `GLB_60D5B2_FND44CF_D10`：同式 `COUNTRY d=10`

### `-003`（6 FULL · 正交低拥挤 `fnd44_score (ac=189)` / `fnd44_mscore (ac=102)` × `60day / 20day` 冲第二独立簇）
1. `GLB_60D0_FND44SCORE_D5`：`reverse(60day_label0)` × `fnd44_score`（`COUNTRY d=5`）
2. `GLB_60D0_FND44SCORE_D10`：同式 `COUNTRY d=10`
3. `GLB_60D5B2_FND44SCORE_D5`：`60day_5bucket_2 (ac=68)` × `fnd44_score`（`COUNTRY d=5`）
4. `GLB_60D2_FND44SCORE_D5`：`probability_label2_3quantile_60day_ohlcv_img` × `fnd44_score`（`COUNTRY d=5`）
5. `GLB_20D1_FND44SCORE_D10`：`20day_label1` × `fnd44_score`（`COUNTRY d=10`，单轴替换 `fnd44` 腿）
6. `GLB_60D0_FND44MSCORE_D5`：`reverse(60day_label0)` × `fnd44_mscore (ac=102)`（`COUNTRY d=5`）

## 停止与验收条件
- 任意 0-FAIL 候选由广州 `AUTO-PC` / 日终流程核验实盘 SC、池内正交与新鲜 PC；
- 若本批 18 条 `PC` 仍普遍 `>= 0.70` 或 `60day+fnd44` 无法同时守住 `EMEA >= 1.00` 与 `Sh >= 1.58`，停止 `dl_riskfree_returns + fundamental44` 邻近微调，转攻独立新数据集对。
