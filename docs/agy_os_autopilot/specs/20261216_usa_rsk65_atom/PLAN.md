# S3-R27-USA-RSK65-ATOM-20261216 精修方案（USA / TOP3000 / risk65 单集 ATOM）

- **制定时间**：`2026-12-16 12:12 CST`（Route ⑦ `agy_os_autopilot_v1` 第 1 代常规轮）
- **目标地区与坐标**：`USA / TOP3000 / D1 / FULL / maxTrade=ON / nanHandling=OFF`
- **母本基线（广州账本 `COMPLETED_QUICK`，原生强负夏普被自动晋级漏掉，全库 `USA risk65` `0` 条 FULL）**：
  - `d5YkKvrj`（`rsk65_mfm_etfm3_dsrt_intermediate`，`ts_decay_linear(5) + ci`，`SUBINDUSTRY d=0`）：`S=-1.84 / F=-0.84 / Ret=-15.83% / TVR=75.61% / M=-4.19bp / 2Y=-1.99 / SubUniv=-1.70`
  - `58rnjYln`（`rsk65_mfm_etfm3_dsrt_intermediate`，`ts_rank(ts_decay_linear(10), 252) + ci`，`SUBINDUSTRY d=0`）：`S=-1.76 / F=-0.76 / Ret=-10.25% / TVR=55.60% / M=-3.69bp / 2Y=-1.84`
  - 兄弟低拥挤字段 `rsk65_mfm_etfm4_dsrt_intermediate`（广州 `USA.json` 已验：`coverage=1.0, dateCoverage=0.9507, userCount=87, alphaCount=97`，`leEpAoNe` `S=-1.76 / 2Y=-1.84`）。
- **战略与正交性依据**：
  - 上轮 `S3-R26-ASI-RSK60-ATOM-20261216`（8/8 `COMPLETED_FULL`）确认纯 `ASI/risk60` 借券费结构性卡 `ROBUST_UNIV`（8/8 FAIL，记 `INEFF-86` 止损），目前广州队列 **`PENDING S34 = 0`**，且过去 2 小时 `POST /simulations` **`243×201 / 0×429`** 通道全绿。
  - 当前全区有效库存中 **`USA Useful = 0`、`USA READY = 0`**，亟需在 USA 开拓与已拥挤 `earnings_chart_dl`（`PC=0.865`, `INEFF-81`）完全正交的新簇；本批为纯单数据集 **`risk65` ATOM**（仅 1 类 `risk`），跳过 `IS_LADDER_SHARPE` 而验 `LOW_2Y_SHARPE`（母本 `|2Y| = 1.84–1.99 >> 1.58`、`SubUniv = 1.70 >> 0.80`），且 `etfm4` 仅 `alphaCount=97` 具备极佳低 PC 潜力。
- **卡点与单轴假设（`HIGH_TURNOVER` + `LOW_FITNESS` → 单轴降换手）**：
  - `d5YkKvrj` 在 `d=0` 下年化收益高达 **`15.83%`**，仅因 `TVR=75.61%` 略超 `70%` 并将 Fitness 压至 `0.84`（距 `1.00` 仅差 `0.16`）；同时 QUICK 历史显示纯长窗均值 `ts_mean(10)`/`ts_sum(22)` 会把 Sharpe 压至 `0.95–1.12`，故严禁重度均线平滑，改用**轻量设置层 `decay=2/4/6`** 与 **王哥推荐自适应 `ts_target_tvr_decay(lambda_min=0, lambda_max=1, target_tvr=0.12/0.20)`**（保留极端特质收益反转尖峰、仅压低置信日内换手），单轴测算若 `TO` 降至 `25–45%` 且 `Ret` 守住 `11–14%`，`Fitness` 可直冲 `1.05–1.30+` 并同步拉升 Margin。

## 8 变体控制变量矩阵（1 批 × 8 FULL）

| 序号 | Template ID | 改动轴 | 中性化 / Decay / Trunc | 预期验证点 |
|---:|---|---|---|---|
| 1 | `R27_USA_RSK65_M3_D2_SUB` | `d5YkKvrj` 翻转 + 轻度 `decay=2` | `SUBINDUSTRY / d=2 / tr=0.06` | 最小衰减压 `TO<70%`（~45%）并测 `Fit>=1.00` |
| 2 | `R27_USA_RSK65_M3_D4_SUB` | `d5YkKvrj` 翻转 + `decay=4` | `SUBINDUSTRY / d=4 / tr=0.06` | 扫 `decay=4` 兼顾 `Fit>1.05` 与 `TO~30-35%` |
| 3 | `R27_USA_RSK65_M3_D6_SUB` | `d5YkKvrj` 翻转 + `decay=6` | `SUBINDUSTRY / d=6 / tr=0.06` | 探测 `decay` 收益/夏普拐点 |
| 4 | `R27_USA_RSK65_M3_D4_TR08_SUB` | `d5YkKvrj` 翻转 + `decay=4` + 单轴 `truncation=0.08` | `SUBINDUSTRY / d=4 / tr=0.08` | 放宽截断抬升 `|Returns|` 分子推高 Fitness |
| 5 | `R27_USA_RSK65_M3_TVR20_SUB` | `d5YkKvrj` 翻转 + `ts_target_tvr_decay(..., target_tvr=0.20)` | `SUBINDUSTRY / d=0 / tr=0.06` | 自适应降换手至 `~20%` 保留反转尖峰冲高 `Fit/Mgn` |
| 6 | `R27_USA_RSK65_M3_TVR12_SUB` | `d5YkKvrj` 翻转 + `ts_target_tvr_decay(..., target_tvr=0.12)` | `SUBINDUSTRY / d=0 / tr=0.06` | 逼近 `0.125` Fitness 拐点与 Q4 `TO<=18%` / `Mgn>=10bp` |
| 7 | `R27_USA_RSK65_M3_TSR252_D4_SUB` | `58rnjYln` 翻转（`ts_rank(252)` 波动归一）+ `decay=4` | `SUBINDUSTRY / d=4 / tr=0.06` | 检验低原生换手结构（`55.6%`）在 `d=4` 下的过线率 |
| 8 | `R27_USA_RSK65_M4_TVR15_IND` | 低拥挤兄弟字段 `etfm4 (ac=97)` + `tvr=0.15` + `INDUSTRY` | `INDUSTRY / d=0 / tr=0.06` | 跨字段低 PC 潜力 + 宽中性化验证 |

## 止损与验收规则
- 下次巡检读回全部 8 条 `FULL` 结果，核对 `LOW_SHARPE`、`LOW_FITNESS`、`HIGH_TURNOVER`、`LOW_SUB_UNIVERSE_SHARPE`、`LOW_2Y_SHARPE`、`CONCENTRATED_WEIGHT`；
- 任意过线 `0-FAIL` 交由广州日终流程核验 SC/PC；若 8/8 在 `decay=2/4/6` 与 `ts_target_tvr_decay(0.12/0.20)` 下均因快衰减导致 `Sh<1.58` 或 `Fit<1.00`，则 `R1` 即止损 `risk65` 单腿路线（避免重演 `other551` / `crq1` 单字段平滑陷阱）。
