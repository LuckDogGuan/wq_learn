# S3-R28-ASI-OTH335-MGN15-20261224 · ASI/MINVOL1M `other335`（未亮塔 `ASI/D1/OTHER` · 纯 ATOM）提 Margin 冲双2 精修计划

- **Track**: `agy_os_autopilot_v1`
- **Date**: `2026-12-24 12:15 CST`
- **Target Scope**: `ASI / MINVOL1M / D1` · Dataset `other335`（`category = other`，单集纯 ATOM，`lit_pyramids.json` 确认 `ASI/D1/OTHER` 未亮塔 `<3`，`pyramidMultiplier = 1.3×`）
- **Job ID**: `S3-R28-ASI-OTH335-MGN15-20261224`
- **Batch**: `1 × 8 = 8 FULL`（`priority=1, handoff=AUTO`，因 `daily_used=4,262 > 3,000` 自动走 `NEXT_BATCH` 抢占）

## 一、主卡点归因与立项依据

1. **已证 0-FAIL 母本与未亮塔高倍率**：
   - `2026-12-24 01:25–01:30 UTC` `ROLL-7-ASI-008-S34` 刚产出两条全新纯 ATOM `0-FAIL`（`0` 关键警告，JPN/ROBUST/2Y 全过）：
     - `j2P7b8kZ`（`oth335_combined_all_region_mind`，`SUBINDUSTRY d=5 t=0.08 mt=ON`）：`Sh=3.03, Fit=1.82, 2Y=2.06, TO=15.1%, Mgn=7.22bp`；
     - `pwMLOz6j`（同式 `d=10`）：`Sh=2.73, Fit=1.70, 2Y=1.91, TO=11.7%, Mgn=8.25bp`；
     - 同家族低拥挤兄弟 `wp2d5Ndp`（`oth335_hc_combined_all_region_mind`, `alphaCount=5,115` 较 `linear` 24,943 低 5 倍）：`d=0` 已达 `0-FAIL`（`Sh=2.82, Fit=1.28, 2Y=1.78, Mgn=4.13bp`）。
   - `winsorize(group_zscore(..., group_cartesian_product(country, industry)), std=3)` 结构在 `other335` 上 `4/4` 全部通过 `LOW_ASI_JPN_SHARPE` 与 `LOW_ROBUST_UNIVERSE_SHARPE`。
2. **唯一核心卡点**：
   - `j2P7b8kZ`/`pwMLOz6j` 仅因 `ts_zscore(66)` 与 `SUBINDUSTRY` 导致换手偏高（`11.7–15.1%`）、Margin 停留在 `7.22–8.25bp`（低于 ASI 12bp 保底与 15bp PRIMARY 线），Fitness `1.82` 距双2（`>2.00`）仅差 `0.18`。
   - 同期未晋级 QUICK `mL0v3nr6`（去 `ts_zscore` 水平态）在 `d=0` 即达 **`Sh=3.00, Fit=2.23 [双2], Mgn=11.11bp`**，`ZYd9E6bd` 达 **`Mgn=20.75bp`**。
3. **复用历史有效杠杆（避坑 `INEFF-115`/`116`）**：
   - 复用 `EFF-109`（`ts_target_tvr_decay(target_tvr=0.06)` 降换手抬 Margin 进 PRIMARY）与 `EFF-113`（保留 `quantile(..., driver="gaussian")` + 外层死区 `abs(q)>0.6` 同步提 Margin 并前置破 PC `<0.70`）；
   - 严守纯 ATOM（不加 `adv20` 以免污染为 `other+pv` 2 类并丢掉 ATOM 资格）。

## 二、8 条控制变量变体矩阵

| # | Template ID | 母本 | 单轴改动 | 中性化 / Decay / Trunc | 预期验收目标 |
|---|---|---|---|---|---|
| 1 | `R28_MIND_J2P7_TVR06_SUB` | `j2P7b8kZ` | 外包 `ts_target_tvr_decay(target_tvr=0.06)` | `SUBINDUSTRY / 0 / 0.08` | 0-FAIL，TO→6%，Mgn ≥ 15bp，Fit→2.0 |
| 2 | `R28_MIND_J2P7_TVR04_SUB` | `j2P7b8kZ` | 收紧 `target_tvr=0.04` | `SUBINDUSTRY / 0 / 0.08` | 0-FAIL，测试 Mgn 18–22bp 边际收益 |
| 3 | `R28_MIND_J2P7_QDZ06_TVR06` | `j2P7b8kZ` | `quantile(gaussian)` + `abs(q)>0.6` 死区 + `tvr=0.06`（`EFF-113`） | `SUBINDUSTRY / 0 / 0.08` | 0-FAIL，前置降 PC `<0.70` + Mgn ≥ 15bp |
| 4 | `R28_MIND_J2P7_FAST_TVR06` | `j2P7b8kZ` | 中性化 `SUBINDUSTRY→FAST` + `tvr=0.06`（`EFF-112`） | `FAST / 0 / 0.08` | 0-FAIL，风控降拥挤 + 提 Sh/Fit |
| 5 | `R28_MIND_J2P7_CTY_TVR06` | `j2P7b8kZ` | 中性化 `SUBINDUSTRY→COUNTRY` + `tvr=0.06` | `COUNTRY / 0 / 0.08` | 0-FAIL，释放总收益冲双2 + Mgn ≥ 18bp |
| 6 | `R28_MIND_LEVEL_CI_TVR06` | `mL0v3nr6` | 水平态升级 `country×industry` + `winsorize(3)` + `tvr=0.06` | `SUBINDUSTRY / 0 / 0.08` | 0-FAIL，继承 JPN/Robust 并冲双2 + ≥18bp |
| 7 | `R28_HCMIND_WP2D_TVR06` | `wp2d5Ndp` | 低拥挤 `hc_mind`（`a=5,115`）+ `tvr=0.06` | `SUBINDUSTRY / 0 / 0.08` | 0-FAIL，低拥挤字段 Mgn 4.1→13–16bp |
| 8 | `R28_HCMIND_LEVEL_QDZ06_TVR06` | `wp2d5Ndp` | 低拥挤 `hc_mind` 水平态 + `country×industry` + `abs(q)>0.6` + `tvr=0.06` | `SUBINDUSTRY / 0 / 0.08` | 0-FAIL，双防高 PC + 高 Margin PRIMARY |

## 三、止损与验收准则

- **晋级条件**：FULL `0-FAIL` 且 `0` 关键警告（`2Y >= 1.58`, `JPN >= 1.0`, `ROBUST PASS`），`Margin >= 15bp`（ASI PRIMARY，保底 `>= 12bp`），优先冲刺 **双2 (`Sh > 2 & Fit > 2`)**；交由广州日终流程核验 SC/PC 与自动 `Useful` 打标。
- **止损条件**：若本轮 `8/8` 均无法在 `0-FAIL` 下将 `Margin` 抬升至 `>= 12bp`（或后续 PC 验证 `other335` 单腿拥挤 `>= 0.78` 且 `ge70 >= 5`），则转入「双正交未亮塔融合（`other335` × 另一 ASI 未亮类别）」或切换下一未亮类别。
