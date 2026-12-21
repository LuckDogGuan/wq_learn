# 地区独立作战档案：`ASI / MINVOL1M / D1`（亚太市场 · 独立 PPA 主题支线）

> **2026-12-18 合并入口**　当前按 Region × Universe × Category 的实测覆盖、候选和待验证研究见 [新版 ASI 地区知识库](../因子研究经验/地区研究/ASI/README.md)。下文为历史研究档案和当时实验/策略记录；当前倍率、准入、门槛、槽位和队列以最新配置及实际证据核验。


## 1. 亚太市场特征与 BRAIN 平台规则
- **市场微观结构**：多国混合市场（日本、香港、台湾、韩国、新加坡等），**必须重视 `COUNTRY` 中性化或 `group_cartesian_product(country, sector)`**，以通过日本子市场检查（`LOW_ASI_JPN_SHARPE ≥ 1.0`）。
- **平台硬规则**：必须开启 **`maxTrade = ON`**、满足 **`Robust Universe ≥ 90%`**；活跃 D1 Power Pool Theme（`7MZJV8A`, `11/23–12/20`），10 个官方推荐集均已验真有权限。
- **分离原则（不与 RA 主线混为一谈）**：本档案作为独立 PPA 支线保留，遵循 [d1_4stage_pipeline.json](../workflow/d1_4stage_pipeline.json) 的 `ppa_d1_standalone` 四阶段流程（`Sharpe ≥ 1.0` + `PPAC < 0.50` + 描述 `≥ 100` 字符 + 打独立标签 `PPA_Useful`），待主线 `DEU` RA 稳定放量后再择机单独启用。
- **核心字段卡**：[FLD-P3-ASI-MINVOL1M-D1.md](../records/fields/FLD-P3-ASI-MINVOL1M-D1.md)（注意 `behavioral_signals` 为已知伪 VECTOR，只测 `vec_avg`）。

- **2026-11-25 19:16（1 小时定时检查 #1 · `ASI / price_signal_dl` 单波爆发 5 条纯正向对称种子！）**：
  - 放宽 `600s` 超时后首波 `31/31` 零漏单完成，单波即出 **`5` 条正向 `POOL_B` 种子**（且正反完全对称验真：`6XG87dkJ = +0.98` vs `omP7keVv = -0.98`！）：**`kq8dY5nz` (`Sh=+1.13, 2Y=+1.40, Fit=0.57`)**、`6XG87dkJ` (`+0.98, 2Y=+0.97`)、`vRYq8P8b` (`+0.96`)、`O06YYNOv` (`+0.83`)、**`legd1PAN` (`+0.82, Margin=+15.28bp` 已过 ASI 15bp 安全垫！)**。
  - **加码方向**：提至全队列第 2 顺位，新增 `ASI_PRICEDL_DUAL_LOWTO`（前置 `ts_mean 22` 低换手高 Margin 变体 + `min(rank(vol), rank(trend))` 同集双支，保持 `maxTrade=ON` + `COUNTRY` + RA 与 PPA 严格隔离）。
- **2026-11-26 19:03（2 小时定时审计 #9 · 多域星阵 `ASI / MINVOL1M` 首波 `QUICK` 狂爆 `8` 条 `0-FAIL` 高质种子，`ASI` 现有 OS=0 天然 `SC=0.000`！）**：
  - **`ASI / MINVOL1M / model39`**（`64 QUICK, 0 unobs`，`7` 条 `0-FAIL`）：`akRqpR1v`（**`24.19bp`**, `Sh=1.98, 2Y=1.96, Fit=1.45, Sub-Uni PASS 1.13/0.58`）、`P0Pdk9Gq`（**`21.32bp`**, `Sh=2.10, 2Y=2.21, Fit=1.45, Sub-Uni PASS 1.19/0.62`）、`vRY3QYjr`（`17.66bp, Sh=2.21, Fit=1.91`）、`RR5nGWmg`（`12.65bp, Sh=2.35, Fit=1.87`）；实时核查 **`SC(ASI)=0.000`**，但单字段原始 `model39` `PC = 0.949–0.981`（后续晋级 `FULL` 必配 `country*industry` + `nonlinear_tail_group` / 跨集 `price_signal_dl` 降 PC！）。
  - **`ASI / MINVOL1M / price_signal_dl`（`Alphas=0` 免额）**：`d59AaaMg`（`normalized_volume_indicator_2`, `RAM d=4`）打出 **`Sh=1.74, 2Y=2.56, Fit=1.00, Sub-Uni PASS 1.19/0.51, fails=[], SC=0.000`**，为下一轮转 `FULL` 实盘冲 `ASI` 首条 `Useful` 的头号低拥挤种子！
- **2026-11-26 21:05（2 小时定时审计 #10 · 抓获两大核心排雷真相：`ASI QUICK` 漏检日本子市场陷阱 + `ASI:2` 导致 53% 停滞误杀！已降回 `ASI:1` + `360s` 并上线 `COUNTRY` 专项诊断）**：
  - **关键排雷 1（`QUICK` vs `FULL` 陷阱，记入 `INEFF-09`）**：`S3-r16` 晋级 `FULL` 实证显示，此前 `QUICK` 看似 `0-FAIL` 的 `ASI/model39` 在 `FULL` 下 **`16/16` 全员触发 `LOW_ASI_JPN_SHARPE (-0.19 ~ +0.35 / 1.00)` + `LOW_ROBUST_UNIVERSE_SHARPE (0.75× / 0.90×)` + `LOW_ROBUST_UNIVERSE_RETURNS`**（虽总 Sharpe 达 `QPWXVaPr 1.91 / 16.51bp`, `9qG0rwZo 1.83 / 17.43bp`）；原因一是 `QUICK` 跳过 ASI 专属子检，二是 `S3-r16` 的 `COUNTRY` 中性化批因并发停滞超时未出结果，仅看到了未去国家暴露的 `SUBINDUSTRY`/`RAM`；`behavioral_signals (d=20)` 跌至 `0.59`、`price_signal_dl (cty d=10)` 跌至 `0.63`。
  - **关键排雷 2（`ASI:2` 停滞根治）**：实测 `ASI:2` + `stall_timeout=240s` 在 30 分钟内造成 `64` 条 `progress=0.35` 误杀（健康 `ASI FULL` 耗时 `249–294s`），且去重前缀导致 `EUR/USA` 两槽闲置；已落地 `collect_balanced_runnable_window()` + **`ASI:1` 永久单槽** + **`stall_timeout=360s`**，并上线控制变量诊断包 **`S3-r17-ASI-M39-JPNFIX`（24 FULL：`COUNTRY` 中性化 × 国家内排序 `group_rank(..., country)` / `country*sector` × `d ∈ {0, 5, 15}`）**，实测验证能否把 `LOW_ASI_JPN_SHARPE` 拉过 `1.00`（若仍 `< 0.70` 立即止损换集）。
- **2026-11-26 23:00（2 小时定时审计 #11 · `ASI/model39` 彻底定案止损，换装低拥挤 `ASI/model25` 纯 `MATRIX`！）**：
  - `S3-r17-ASI-M39-JPNFIX`（`COUNTRY d=0/d=5`）与 `S3-r16-cty` 全部 `FULL` 完成，证实即便在 `COUNTRY` 中性化与国家内排序下 `ASI/model39` 仍仅得 `LOW_ASI_JPN_SHARPE = 0.08–0.36 / 1.00`（日本区结构性无信号），已正式移出主队列停止消耗额度；
  - 立即换入实盘核验的 **`ASI / MINVOL1M / model25`**（50/50 纯 `MATRIX`, `cov=0.804–1.000, aCnt=1..2`, `0 OS -> SC=0.000`, `maxTrade=ON`），保持 `ASI:1` 单槽稳健推进。
- **2026-11-27 00:56（2 小时定时审计 #12 · 🚀 `ASI/model25` 首波大爆发 `51.63bp / Sh=1.91 / 2Y=2.62`！立即转 `S3-r19-ASI-M25-FULL` 核验日本子市场！）**：
  - **首波 `QUICK` 战果（`152 QUICK`，`ev_to_ebitda_relative_score`, `aCnt=1`, `0 OS -> SC=0.000!`）**：
    - **`78GVVzjx`**（`group_rank(ts_decay_linear(ts_backfill(ev_to_ebitda_relative_score, 21), 10), subindustry)`, `COUNTRY d=0, maxTrade=ON`）：**`Margin = 51.63bp`**, **`Sh = 1.91`**, **`2Y = 2.62`**, **`Fit = 1.29`**, **`TO = 2.2%`**（`< 8%` 触发 `SKIP_LOW_TURNOVER` 跳过降换手！）；
    - 同字段多变体全面开花：`d59wlY2g`（`SUBINDUSTRY d=0`, `44.47bp, Sh=1.58, 2Y=2.06, Fit=1.32, TO=3.9%`）、`j2VQdVq5`（`62.96bp, Sh=1.47, 2Y=2.40`）、`ZYXLWXJn`（`103.89bp, Sh=1.34, 2Y=2.02`）。
  - **吸取 `INEFF-09` 教训立即转 `FULL` 实测**：严禁把 `ASI QUICK` 的 `FAIL=[]` 当真 `0-FAIL`，已热部署 **`S3-r19-ASI-M25-FULL`（24 FULL：`COUNTRY d=0` / `SUBINDUSTRY d=0` / `CROWDING d=2`, `maxTrade=ON`）**，覆盖单支 `ev_to_ebitda`（`subindustry`/`industry`/`country*industry`/`country`/`tail25`/`sp1.5`）及双/三支 `ev_to_sales`、`forward_10yr_eps_cagr × industry_credit_risk_percentile`，第一时间验明 **`LOW_ASI_JPN_SHARPE`** 与 **`ROBUST_UNIVERSE`** 真实表现！
- **2026-11-27 02:57（2 小时定时审计 #13 · `ASI/model25` 24/24 `FULL` 零超时验证：日本子市场暴涨至 `0.70–0.89 / 1.00`！+ Phase-2 切入免额 `global_seasonal_model`）**：
  - **`S3-r19-ASI-M25-FULL` 24/24 全部零超时完成**：相比日本死集 `model39`（`JPN=0.08–0.36`），`ASI/model25`（`ev_to_ebitda_relative_score`, `aCnt=1`）在日本区实现质变跃升：**`E5mAewpG`**（`CROWDING d=2`, `sp1.5`）打出 **`49.77bp, Sh=1.73, 2Y=2.05, Fit=1.50, JPN=0.70/1.00, Robust=1.50/1.56（仅差 0.06!）`**；**`Jj3LvpQj`**（`ev_to_ebitda × ev_to_sales`）打出 **`35.54bp, Sh=1.62, 2Y=2.29, JPN=0.81/1.00`**；**`d59w0NZ2`** 达 **`JPN = 0.89 / 1.00`**、`1YG5dzkM` 达 **`0.86 / 1.00`**！保留作为次日常规额度跨集补日本主力；
  - **Phase-2 `Alphas=0` 零额度上新**：接入实盘核验 `cov=1.000, dateCov=1.000` 纯 `MATRIX` 免费集 **`ASI_GLBSEASON_FREE`（`global_seasonal_model`, `maxTrade=ON`）**，保持 `ASI:1` 单槽免额推进。
- **2026-11-27 04:54（2 小时定时审计 #14 · 🔥 `ASI/global_seasonal_model` 免额首波大爆发：`272 QUICK` 狂出 `89` S1 / `39` S2 / `12` S3（`16–38bp, Sh=1.80`）！立即上线 `S3-r21-ASI-GLBSEASON-FREE` 零额度 `FULL`！）**：
  - **首波免额矿脉战果（`0 OS -> SC=0.000`、`cov=1.000, dateCov=1.000`、零每日额度消耗！）**：`rK0kmNY1`（`rev regime_120d_prob0`, `Sh=1.80`）、`wpN6V2Kl`（`16.13bp, Sh=1.67, Fit=1.19`）、`blx30mzK`（**`32.62bp`**, `Sh=1.65, Fit=1.15, TO=3.7%`）、`kq8R5WdK`（**`37.76bp`**, `Sh=1.60, Fit=1.19, TO=3.7%`）、`LL8eeG2n / 3qGddp2O`（`monthquarter_120d_score3`, `Sh=1.57–1.64, 2Y=1.50–1.58, 21.76bp`）、`pwW00x5V`（`20.84bp, Sh=1.61, Fit=1.15`）！
  - **立即热部署 `S3-r21-ASI-GLBSEASON-FREE`（24 FULL `UNUSED_ALPHA0` FREE, `maxTrade=ON`）** + 扩编 **`ASI_GLBSEASON_V2_FREE`**（再增 8 个 `60d/120d` `Alphas=0` 分析师字段）与 **`ASI_MULTIFACT_120D_FREE`（`multifactor_return_pred`, `cov=0.954–0.957`, 8/8 `Alphas=0`）**：第一时间实盘核验 **`LOW_ASI_JPN_SHARPE`** 与 **`ROBUST_UNIVERSE`**，并用 `120d × 60d` 互补双/三支冲刺 `2Y ≥ 1.65` 斩获 `ASI` 首条免费 `Useful`！
- **2026-11-27 06:53（2 小时定时审计 #15 · 🌋 核弹级免额矿脉爆发：`ASI/multifactor_return_pred` 仅 96 `QUICK` 狂出 `Sh=2.87 / 2Y=3.07 / Fit=1.93`（4 条 0-FAIL QUICK）！果断止损 `global_seasonal_model` 并秒发 `S3-r22-ASI-MF120-FREE` `FULL`！）**：
  - **`S3-r21-ASI-GLBSEASON-FREE`（24/24 `FULL` 零超时定案止损，记入 `INEFF-11`）**：虽保住 `Sh=1.65 / 39.1bp`，但 `LOW_ASI_JPN_SHARPE` 仅 `0.14–0.63 / 1.00` 且 `Robust` `0.96–1.04 / 1.48`，立即止损不恋战；
  - **新王登基：`ASI/multifactor_return_pred`（100% `Alphas=0` FREE, `0 OS -> SC=0.000`, `cov=0.954–0.957`）**：仅跑 `96 QUICK` 即爆出 `39` S1 / `28` S2 / `12` S3 + **4 条 `0-FAIL QUICK` 核弹**：**`N1KMgZao`**（`short_term_regime2_60d_single_quantile_pred d10`, **`Sh=2.87, 2Y=3.07, Fit=1.93, TO=12.6%, 9.02bp`**）、**`A1L631kY`**（`analyst_120d × st_r2`, **`Sh=2.35, 2Y=2.30, Fit=1.58, 9.09bp`**）、**`rK0kJx58`**（`m22`, **`Sh=2.15, 2Y=1.87, Fit=1.23, TO=6.9%, 11.81bp`**）、**`WjYkXgEZ`**（`qtile5_class d10`, **`Sh=2.12, 2Y=2.77, Fit=1.25`**）！已秒发 **`S3-r22-ASI-MF120-FREE`（24 FULL 免额，`maxTrade=ON`）** + **`ASI_MF120_V2_FREE`** 直测日本子市场与 `Robust Universe`！
- **2026-11-27 08:52（2 小时定时审计 #16 · 🎉 历史性破壁：`S3-r22` 首次在 `ASI FULL` 批量打穿 `LOW_ASI_JPN_SHARPE >= 1.00`！`A1L67JZg` (`Sh=2.62, PC=0.7084, SC=0.000`) 距 `ASI` 首条 `Useful` 仅差 `1%` Robust + `0.008` PC！）**：
  - **`S3-r22-ASI-MF120-FREE`（24/24 `FULL` 零超时，记入 `EFF-14`）**：**5 条 `FULL` 正式通过 `LOW_ASI_JPN_SHARPE >= 1.00`！**
    - **`A1L67JZg`**（`COUNTRY d=0`, `st_r2_60d d10 subindustry`）：**`Sh=2.62, 2Y=2.71, Fit=1.61, 7.80bp, JPN=PASS, SC=0.000, 远程 PC=0.7084（ge070=3 仅差 0.0084!）`**，仅差 `ROBUST_UNIVERSE(2.10/2.36 = 89.0% vs 90%)`；
    - **`9qGo72A1`**（`CROWDING d=2`）：`Sh=2.13, 2Y=2.26, Fit=1.35, 9.12bp, JPN=PASS, Robust=1.85/1.92, PC=0.8136`（反证 `COUNTRY` 单独砍掉 **`-0.1052` PC**！）；
    - **`N1KMRVqg`**（`COUNTRY d=4`, `anl120 × st_r2`）：**`11.81bp, Sh=2.06, Fit=1.35, JPN=PASS, PC=0.7325`**；`vRY0vo5a` (`10.34bp, JPN=PASS`)、`Jj3lv0Kl` (`9.87bp, JPN=PASS`)；
  - **立即热部署收口包 `S3-r23-ASI-MF120-ROBUST`（24 FULL `NORMAL`, `COUNTRY d={0,2,4}`, `maxTrade=ON`）**：在剩余 `460` 常规额度中立即发射，用 `adv20 > {0.2, 0.3, 0.4}` / `cap > 0.25` 剔除底部非流动微盘股拉过 `Robust ≥ 90%` 并叠加王哥 L6 `tail(0.25, 0.75, 0.5)` 压穿 `PC < 0.68`，直取 **`ASI` 首条全绿 `Useful`**！
- **2026-11-27 10:50（2 小时定时审计 #17 · `S3-r23b` 16/16 + `S3-r23c` 16/16 免额 `FULL` 再出 `6` 条 `JPN PASS` 猛将（`vRY0o3g3 14.41bp / JPN=1.13`、`MPgwVVRL Sh=2.58 / JPN=1.05`、`MPgw26wL Sh=2.44 / JPN=1.03`）！定位 `Robust Ratio = 96.4%` 收口钥匙并秒发 `S3-r23d-ASI-MF120-ROBUST-FREE`！）**：
  - **全天官方回测冲上 `9,268` 条（`206%` 日目标达成，连续 14 小时 `0` 次 `429`！）**：
  - **`S3-r23b-ASI-MF120-SUB-FREE`（16/16 `FULL` 零超时完成）& `S3-r23c-ASI-QTILE5-SUB-FREE`（16/16 `FULL` 零超时完成）受控归因（更新 `EFF-14`）**：
    - **再添 `6` 条 `LOW_ASI_JPN_SHARPE >= 1.00 PASS`（累计 `11` 条过日本子检！）**：
      1. **`vRY0o3g3`**（`COUNTRY d=6`, `anl120 × st_r2 subindustry`）：**`Margin = 14.41bp, Sh = 2.34, 2Y = 1.95, Fit = 1.64, TO = 8.55%, JPN = 1.13 / 1.00 (PASS!)`**；
      2. **`1YGv2QvX`**（`COUNTRY d=6`, `anl120 × st_r2 + tail25 subindustry`）：**`Margin = 13.97bp, Sh = 2.35, 2Y = 2.03, Fit = 1.71, TO = 9.42%, JPN = 1.04 / 1.00 (PASS!)`**；
      3. **`e71AEEoO` / `VkMneejw`**（`COUNTRY d=2`, `anl120 × st_r2`）：**`11.64bp / 11.57bp, Sh = 2.37 / 2.36, Fit = 1.73 / 1.66, JPN = 1.02 / 1.00 (PASS!)`**；
      4. **`MPgwVVRL`**（`COUNTRY d=2`, `st_r2 d10 + tail25 subindustry`）：**`Sh = 2.58, 2Y = 2.63, Fit = 1.65, 8.63bp, JPN = 1.05 / 1.00 (PASS!)`**；
      5. **`MPgw26wL`**（`S3-r23c COUNTRY d=0`, `qtile5 × st_r2 + tail25 subindustry`）：**`Sh = 2.44, 2Y = 2.60, Fit = 1.53, 7.83bp, JPN = 1.03 / 1.00 (PASS!)`**；
    - **关键受控变量发现（为什么 `Robust` 差最后一步？）**：
      - 将线性衰减从 `10d` 拉长至 `15d` + `tail25` + `d=6`（`88GA2dqz Sh=2.52, 11.34bp` & `2rGEeez6 Sh=2.51`）把 `Robust / Limit` 达标率从 `0.884` 推高至 **`0.916 (2.08/2.27)`**、`Robust Returns` 推至 **`0.917 (0.0411/0.0448)`**（`JPN = 0.98–0.99 / 1.00`）；
      - 横向对比 56 条 `FULL` 的 `Robust / Limit` 排名发现：**`9qGo72A1`（`CROWDING d=2`, `st_r2 d10 subindustry`）的 `Robust / Limit` 已高达 `0.964 (1.85 / 1.92)`（仅差 `0.07`！）且 `JPN = 1.02 PASS`！**
  - **立即热部署免额收口包 `S3-r23d-ASI-MF120-ROBUST-FREE`（24 FULL `UNUSED_ALPHA0` FREE, `maxTrade=ON`）**：在 `CROWDING d=6`（在 `9qGo72A1 rob=0.964 + JPN PASS` 基础上叠 `d12/d15/d22 + tail25` 及 `anl120/qtile5` 双支同步冲过 `Robust ≥ 1.00× Limit` 并压 `PC < 0.70`）、`REVERSION_AND_MOMENTUM d=4`（复刻 `EFF-11` 砍 `-0.190` PC 奇效）与 `COUNTRY d=12 tr=0.06` 下立即零额度执行；同时保持 `S3-r23-ASI-MF120-ROBUST`（`adv20/cap` 门控 `NORMAL`）与 `S3-r20-EUR-1YG-HIGHMGN` 置顶待命！
- **2026-11-27 10:03（2 小时定时审计 #17 · 官方日回测突破 `9,028` 且连续 13h+ 零 `429`！`S3-r23b` 16/16 + `S3-r23c` d=0 8/8 `FULL` 实证：纯 `Alphas=0` 再增 6 条 `JPN=PASS`（含 `14.41bp`），但 24/24 全卡 `ROBUST_UNIVERSE`，铁证需 `adv20/cap` 流动性门控收口！）**：
  - **`S3-r23b-ASI-MF120-SUB-FREE`（`d=2`/`d=6` `16/16 FULL` 零超时完成，`d=0` 去重跳过，记入 `INEFF-12`）**：再增 **5 条 `LOW_ASI_JPN_SHARPE=PASS`**：**`MPgwVVRL`**（`d=2, Sh=2.58, 2Y=2.63, Fit=1.65, 8.63bp`）、**`e71AEEoO`**（`d=2, 11.64bp, Sh=2.37, Fit=1.73`）、**`VkMneejw`**（`d=2, 11.57bp, Sh=2.36, Fit=1.66`）、**`1YGv2QvX`**（`d=6, 13.97bp, Sh=2.35, Fit=1.71`）、**`vRY0o3g3`**（`d=6, 14.41bp, Sh=2.34, Fit=1.64`）；另有 `2rGEeez6` (`JPN=0.99/1`)、`88GA2dqz` (`0.98/1`)、`XgNqO56z` (`0.97/1`) 贴边；
  - **`S3-r23c-ASI-QTILE5-SUB-FREE`（`short_term_60d_qtile5_class_pred`：`d=0` 8/8 完成，`d=4` 8 条实时在跑未打断）**：`MPgw26wL` 同样打出 **`Sh=2.44, 2Y=2.60, Fit=1.53, 7.83bp, JPN=PASS`**；
  - **关键定案**：上述 `24/24` 纯免额变体全部仅卡在 `LOW_ROBUST_UNIVERSE_SHARPE`（`82–89%` vs `90%`）与 `LOW_ROBUST_UNIVERSE_RETURNS`，彻底证实纯 `Alphas=0` 调参无法替代流动性门控；静待 `S3-r23c-cty_d4` 收尾后自动切入 **`S3-r23-ASI-MF120-ROBUST`（24 FULL `NORMAL`, `adv20/cap` 门控）** 与 **`S3-r20-EUR-1YG-HIGHMGN`（16 FULL `NORMAL`）**（余 `460` 常规额度 + `13:00 CST` 美东换日新额度）。
- **2026-11-27 12:42（2 小时定时审计 #18 · 🏆 历史性双破壁：`S3-r23d` `vRY0Wdva` 首次在 `ASI FULL` 同时打穿 `LOW_ASI_JPN_SHARPE (1.04/1.00)` 与 `LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO (1.86/1.84)`！官方单日回测飙至 `9,668` 条，立即热部署 `S3-r24-ASI-MF120-D22-LIQ` + `S3-r24b-ASI-MF120-D33-FREE` 决战 `ASI` 首条 `Useful`！）**：
  - **`S3-r23d-ASI-MF120-ROBUST-FREE`（24/24 `FULL` 零超时完成，记入 `EFF-15`）**：
    1. **`vRY0Wdva`**（`REVERSION_AND_MOMENTUM d=4, tr=0.08`, `tail(group_rank(ts_decay_linear(st_r2, 22), subindustry), 0.25, 0.75, 0.5)`）：**`Sh=2.05, 2Y=2.00, Fit=1.33, TO=9.36%, Margin=11.28bp`**，**首次同时通过 `LOW_ASI_JPN_SHARPE (1.04/1.00 PASS)` 与 `LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO (1.86/1.84 PASS)`**！全场仅差唯一最后一项 `LOW_ROBUST_UNIVERSE_RETURNS (0.0432/0.0475)`（差 `0.0043`）！对照同式无 `tail25` 的 `A1L6okwX` (`JPN=0.93 FAIL, RobSh=1.76/1.80 FAIL`) 与 `12d` 的 `omP2xVlb` (`RobSh=1.88/1.94 FAIL`)，铁证 **`d22 + tail(0.25,0.75,0.5)` 同时提 JPN (`+0.11`) 与 RobSh (`+2.7%`)**！
    2. **`zqAaVVVG`**（`CROWDING d=6`, `d22 + tail25`）：**`Margin=13.50bp, Sh=1.97, 2Y=2.15, Fit=1.27, TO=7.71%`**，同样正式通过 **`LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO (1.78/1.77 PASS)`**（`JPN=0.98/1.00`, `RobRet=0.0433/0.0468`）；
    3. **`E5m3926J` / `LL8e02K1`**（`COUNTRY d=12, tr=0.06`, `anl120 × st_r2`）：将 `ASI` 免额 `FULL` Margin 推上 **`19.85bp` / `17.77bp`**（`Sh=2.25/2.29, Fit=1.56/1.65, JPN=1.07/1.04 PASS`）！
    4. **远程 PC 串行实测归因**：`COUNTRY`（`A1L67JZg PC=0.7084, E5m3926J PC=0.7273, ge080=0`）比 `RAM`（`vRY0Wdva PC=0.8004, ge080=1`）和 `CROWDING`（`zqAaVVVG PC=0.8466, ge080=1`）低 **`-0.092 ~ -0.138` PC**！
  - **两项立刻生效的决胜动作**：
    1. **下线 5 个已实证无效的 `INEFF-10/11` 免额扫频包**（`ASI_GLBSEASON_FREE`, `ASI_GLBSEASON_V2_FREE`, `USA_CHARTCNN_FREE`, `USA_OPTCHART_FREE`, `USA_GLBSEASON_20D_FREE`），释放 `472` 条无效排队；
    2. **置顶热部署 `S3-r24-ASI-MF120-D22-LIQ`（24 FULL `NORMAL`：把 `vRY0Wdva` 的 `d22+tail25` / `anl120×st_r2 d15` 锁定在低 PC 的 `COUNTRY d={2,6}` 与 `RAM d=4` 下单轴叠加 `adv20>{0.2,0.3,0.4}` / `cap>0.25` 门控及 `vector_neut(returns, 22)`）+ `S3-r24b-ASI-MF120-D33-FREE`（16 FULL 免额：`d33/d44/m33 + tr=0.04`）**，携手 `S3-r23-ASI-MF120-ROBUST`（24 FULL）与 `S3-r20-EUR-1YG-HIGHMGN`（16 FULL）在 `13:00 CST` 美东换日前后首波全速冲刺！
- **2026-11-27 12:05（2 小时定时审计 #18 · 🏆 历史里程碑：`S3-r23d` 24/24 `FULL` 首破 `JPN + ROBUST_UNIVERSE_SHARPE` 双硬检！全天官方回测飙破 `9,668` 条！抢在 `13:00 CST` 换日前立即发射 `S3-r24` + `S3-r23` + `S3-r20`！）**：
  - **`S3-r23d-ASI-MF120-ROBUST-FREE`（24/24 `FULL` 零超时完成，记入 `EFF-15`）**：
    - **`vRY0Wdva`**（`REVERSION_AND_MOMENTUM d=4`, `tail(group_rank(ts_decay_linear(st_r2, 22), subindustry), 0.25, 0.75, 0.5)`）：**历史首次同时 PASS `LOW_ASI_JPN_SHARPE (1.04/1.00)` 与 `LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO (1.86/1.84 = 90.7%)`！**（`Sh=2.05, 2Y=2.00, Fit=1.33, TO=9.36%, Margin=11.28bp`），全检查表仅余 **1 项** `LOW_ROBUST_UNIVERSE_RETURNS (0.0432/0.0475)`！严格对照证明 `d12 -> d22` 与 `bare -> tail25` 在所有维度上单调同向增效；
    - **`zqAaVVVG`**（`CROWDING d=6`, `d22 + tail25`）：同样 **PASS `RobSh (1.78/1.77 = 90.4%)`**, `13.50bp, 2Y=2.15, JPN=0.98, RobRet=0.0433/0.0468`；
    - **`E5m3926J` / `LL8e02K1`**（`COUNTRY d=12 tr=0.06`, `anl120 × st_r2`）：将 Margin 推至 **`19.85bp / 17.77bp`**, `Sh=2.25/2.29, Fit=1.56/1.65, JPN=1.07/1.04 PASS`！
    - **远程 PC 实测归因**：`COUNTRY`（`A1L67JZg PC=0.7084, ge080=0`；`E5m3926J PC=0.7273, ge080=0`）比 `RAM`（`vRY0Wdva PC=0.8004, ge080=1`）和 `CROWDING`（`zqAaVVVG PC=0.8466, ge080=1`）**暴降 `-0.092 ~ -0.138` PC**！
  - **立即行动（退役 5 个死集 + 调整免额切换阈值 `4000 -> 4160` 抢用换日前 120 常规余量 + 热部署 `S3-r24` / `S3-r24b`）**：
    - 退役 `ASI_GLBSEASON_FREE/V2`、`USA_CHARTCNN_FREE`、`USA_OPTCHART_FREE`、`USA_GLBSEASON_20D_FREE`（已定案 `INEFF-10/11`），停止白耗 `ASI:1` / `USA:2` 并发槽；
    - 新增 **`S3-r24-ASI-MF120-D22-LIQ`（24 FULL `NORMAL`）**：将 `vRY0Wdva` 的冠军 `d22+tail25`（及 `anl120/qtile5 d15`）叠单变量 `adv20>{0.2,0.3,0.4}/cap>0.25`，在 `COUNTRY d={2,6}`（保 `PC < 0.68`）与 `RAM d=4`（配 `vector_neut(returns, 22)` 压 PC）下同步打穿最后 1 项 `RobRet` 冲击 **`ASI` 首条 `Useful`**；
    - 新增 **`S3-r24b-ASI-MF120-D33-FREE`（16 FULL 免额）**：延续 `d22 -> d33/d44/m33 + tr=0.04` 零额度跟进；
    - 将广州 `--alpha0-switch-threshold` 微调至 `4160`（严格维持先 `NORMAL` 后 `Alphas=0` 不混跑），抢在 `13:00 CST` 美东换日前立刻发完 `S3-r24 (24)` + `S3-r23 (24)` + `S3-r20 EUR High-Margin (16)` 共 `64 FULL` 核心收口包！
- **2026-11-27 14:02（2 小时定时审计 #19 · EST `2026-11-26` 官方日回测历史性冲破 `10,020` 条！`S3-r25` 修复 `0.5` 中性基准创 `JPN = 1.17` 新高并标定 `Robust` 截断斜率 → 立即在 EST `2026-11-27` 新日发射 `S3-r26-ASI-MF120-LIQ50-N05` 决胜！）**：
  - **`S3-r25-ASI-MF120-NEUT05`（24/24 `FULL` 零超时完成，记入 `EFF-17`）**：
    - 修复 `if_else(..., 0)` -> `0.5` 后，Sharpe、Fitness、JPN 全面满血恢复：**`pwWQ1QNb`**（`COUNTRY d=0`, `rank(adv20) > 0.25`, `d10+tail25`）创全项目历史最高 **`LOW_ASI_JPN_SHARPE = 1.17 / 1.00 (PASS!)`**（`Sh=2.47, 2Y=2.49, Fit=1.59, RobSh=1.90`）；**`MPg959LL`**（`Sh=2.50, Fit=1.62, JPN=1.10 PASS`）；**`KPVxwxGN` / `LL8Ogqle`**（`rank(adv20) > 0.20`, `d22+tail25`）`10.1–11.6bp`, `JPN=1.01 PASS`, 将 `RobSh/Sh` 与 `RobRet/Ret` 从 `80.2%` 同步推高至 **`83.6%`**（且双双胜过国别分位 `group_rank(adv20, country) > 0.20` 的 `79.8%`！）；
    - 同时 `S3-r24b-cty_d8` 补完：`rK0QQLzd` 打出 **`20.30bp, Sh=2.24, Fit=1.61, JPN PASS`**！
  - **关键发现与立即热部署 `S3-r26-ASI-MF120-LIQ50-N05`（24 FULL `NORMAL`, `COUNTRY d={0,2,4}, maxTrade=ON`）**：`ASI/MINVOL1M` 的 `Robust Universe` 对应全池流动性顶部 `~35–55%`（`RobSh = 1.90` 本身已远超 `1.58`，只是未切掉底部的非 Robust 股拉高了总 Sharpe 分母！）；因此将中性 `0.5` 门控直接推升至 **`rank(adv20) > {0.45, 0.55, 0.65}`**、**`rank(cap) > 0.50`** 及 Decision-#3 **`min(rank(adv20), rank(cap)) > 0.45`**，直取 `Robust ≥ 90%` + `JPN ≥ 1.10` + `COUNTRY PC < 0.68` 全绿通关！
- **2026-11-27 14:47（服务重启巡检补记 · `S3-r26` 实证 `3qGgR3dZ` 创 `JPN = 1.28 / 1.00` 新高 + 全库 700+ `ASI FULL` 挖掘锁定 `false_val ∈ {0.15, 0.22, 0.28}` 插值黄金点 → 秒发 `S3-r27-ASI-MF120-INTERP`！）**：
  - `S3-r26` 完成：单纯在 `false=0.5` 下抬高 `adv20 > 0.45` 将 `JPN` 推上 **`1.28 / 1.00 PASS`**（`3qGgR3dZ Sh=2.44, Fit=1.65`；`omPQN0Rb 12.54bp, JPN=1.05`），但 `RobSh/Sh` 仍停在 `81–84%`；
  - 对照同式 **`2rGPdR1N` / `blx753Y6`（`false = 0.0`：`RobSh = 101.4%–104.1% PASS` + `RobRet = 101.8%–105.2% PASS`，`Fit = 0.87–0.90, JPN = 0.64–0.75`）** vs **`pwWQ1QNb` / `KPVxwxGN`（`false = 0.5`：`JPN = 1.01–1.17 PASS, Fit = 1.41–1.59 PASS`，`minRob = 0.86–0.92`）**，铁证 **`false_val` 负向微倾才是唯一同时打穿 `RobSh` 与 `RobRet` 的连续控制变量**！已热部署 **`S3-r27-ASI-MF120-INTERP`（24 FULL `NORMAL`, `COUNTRY d={0,2,4}`）** 在 `false_val ∈ {0.15, 0.22, 0.28}` 及国别分位 `group_rank(adv20, country) > 0.20/0.25` 上精确插值收口！
- **2026-11-27 16:15（2 小时定时审计 #20 · 🎯 `S3-r27` `A1Lqx17g` 同时打穿 `RobSh (1.70/1.69)`、`RobRet (0.0370/0.0356)`、`Fit (1.06)`、`2Y (2.03)`、`SC (0.000)` 与 `远程 PC (0.6648, ge070=0!)`，距 100% 全绿 `Useful` 仅差 `JPN = 0.97 / 1.00` (`0.03`)！立即热部署 `S3-r28-ASI-MF120-A1LQ-FIN` 窄轴收口！）**：
  - **`S3-r27-ASI-MF120-INTERP`（24/24 `FULL` 零超时完成，记入 `EFF-19` / `INEFF-15`）**：
    1. **`A1Lqx17g`**（`COUNTRY d=4, tr=0.08`, `if_else(rank(adv20) > 0.35, tail(group_rank(ts_decay_linear(st_r2, 15), subindustry), 0.25, 0.75, 0.5), 0.25)`）：**`Sh = 1.88 PASS, 2Y = 2.03 (IS_LADDER 2.03/2.02 PASS), Fit = 1.06 PASS, TO = 8.02%, Margin = 9.88bp, Sub-Uni = 1.41/0.55 PASS, LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO = 1.70/1.69 (100.6% PASS!), LOW_ROBUST_UNIVERSE_RETURNS = 0.0370/0.0356 (103.9% PASS!), 本地 98-OS SC = 0.000 PASS, 远程 PC = 0.6648 (ge070 = 0, ge080 = 0, PC_PASS_STRICT!)`** —— 全场所有指标（含 SC/PC 与双项 Robust）悉数过关，唯独 **`LOW_ASI_JPN_SHARPE = 0.97 / 1.00` 仅差 `0.03`**（同式 `d=0` `0mGnjoJ2` `PC=0.6585` 与 `d=2` `mLKeo3zK` 的 `JPN = 0.98 / 1.00` 仅差 `0.02`）！
    2. **`QPWmYe85` / `6XGgd8qO`**（`COUNTRY d=0/d=2`, `rank(adv20) > 0.25, d10_tail, false=0.28`）：`false = 0.20 -> 0.28` 将 **`JPN` 从 `0.94` 拉升至 `1.04 / 1.00 PASS` & `1.02 / 1.00 PASS`**（`Sh = 2.33/2.28, 2Y = 2.53/2.45, Fit = 1.42/1.38, PC = 0.7104 ge080=0`）；
    3. 国别分位 `group_rank(adv20, country)` 12/12 同时失败于 `JPN`、`RobSh`、`RobRet`，已彻底封存停用。
  - **立即热部署唯一窄轴收口包 `S3-r28-ASI-MF120-A1LQ-FIN`（16 FULL `NORMAL`, `COUNTRY d={3, 4}, tr=0.08, maxTrade=ON`）**：以 **`A1Lqx17g`** 为唯一母版，固定 `rank(adv20) > 0.35` + `d15_tail` 微调 `false ∈ {0.26, 0.27, 0.28}`（用 `+3.9%` 的 `RobRet` 富余换取 `+0.03 ~ +0.06` `JPN` 过线）及 `adv20 > 0.38` × `false ∈ {0.25, 0.26, 0.27}` / `d12..d14`，直冲 **`99 / 100 OS` 首条 `ASI` 全绿 `Useful`**！
- **2026-11-27 18:18（2 小时定时审计 #21 · 🏆 历史性大捷：`S3-r28` 一举轰出 `3` 条 100% 全绿 `0-FAIL` RA FULL 冠军！`akR2rQr9` (`9.94bp, SC 0.000 PC 0.655`) 正式打标 `Useful` 并入库 `OS #99`，携手 `omq9KAO2` 达成 `100 / 100 OS` 里程碑！立即热部署 `S3-r29-ASI-ORTHO-M25-Q5` 冲刺第 2 条正交 `ASI Useful`！）**：
  - **`S3-r28-ASI-MF120-A1LQ-FIN`（16/16 `FULL` 零超时完成，记入 `EFF-20`）**：
    1. **`akR2rQr9`**（`COUNTRY d=4, tr=0.08, maxTrade=ON`, `if_else(rank(adv20) > 0.38, tail(group_rank(ts_decay_linear(ts_backfill(short_term_regime2_60d_single_quantile_pred, 21), 15), subindustry), lower=0.25, upper=0.75, newval=0.5), 0.27)`）：
       - **`Margin = 9.94bp` · `Sh = 1.90 PASS` · `2Y = 2.08 (IS_LADDER 2.08/2.02 PASS)` · `Fit = 1.08 PASS` · `TO = 8.13% PASS` · `Sub-Uni = 1.45/0.56 PASS`**
       - **`LOW_ASI_JPN_SHARPE = 1.02 / 1.00 (PASS!!)`**
       - **`LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO = 1.74 / 1.71 (101.8% PASS!!)`**
       - **`LOW_ROBUST_UNIVERSE_RETURNS = 0.0383 / 0.0364 (105.2% PASS!!)`**
       - **`官方 SC = 0.000 PASS` · `官方 PC = 0.6555 PASS (0 碰撞!)`**
       - 已于 `17:25:38 CST` 正式入库 **`OS #99`**（随后 `GBR/TOP700` `omq9KAO2` 于 `17:27:53 CST` 入库 **`OS #100`**，达成 **`100 / 100 OS`** 里程碑！），并完成平台 **`Useful`** 标签 + 别名 **`SC 0.000 PC 0.655`**（`HTTP 200`）！
    2. **`e718lVlz`**（`COUNTRY d=4, tr=0.08`, `adv20 > 0.38, false = 0.26`）：**`Margin = 9.87bp, Sh = 1.86, 2Y = 2.04, Fit = 1.05, TO = 8.06%, JPN = 1.01/1.00 PASS, RobSh = 1.72/1.67 PASS, RobRet = 0.0380/0.0358 PASS, 0-FAIL`**（验证 `false = 0.26 -> 0.27` 平滑无悬崖；因 `akR2rQr9` 已入 `100-OS` 且 `100-OS SC = 0.9996`，自动打标 **`SC_IS_HIGHT`**）；
    3. **`akR2r631`**（`COUNTRY d=3, tr=0.08`, `adv20 > 0.38, false = 0.27`）：**`Margin = 9.51bp, Sh = 1.89, 2Y = 2.08, Fit = 1.07, TO = 8.48%, JPN = 1.03/1.00 PASS, RobSh = 1.73/1.70 PASS, RobRet = 0.0381/0.0363 PASS, 0-FAIL`**（验证 `d = 3 -> 4` 平滑无悬崖；`100-OS SC = 0.9993` vs `akR2rQr9`，自动打标 **`SC_IS_HIGHT`**）；
    4. 同时在固定 `rank(adv20) > 0.35` 下，`ZYXwRgOx`（`d=4, false=0.27`）与 `XgNwjVda`（`d=4, false=0.28, 10.03bp`）也将 `JPN` 推至 `1.00–1.01 PASS` 且 `RobRet PASS`，证实 **`(adv20 > 0.38, false ∈ {0.26, 0.27})` 是同时锁死 `JPN >= 1.01` + `RobSh >= 1.02x` + `RobRet >= 1.05x` 的黄金甜区**！
  - **立即热部署第 2 波正交冲刺 `S3-r29-ASI-ORTHO-M25-Q5`（16 FULL `NORMAL`）**：经 `100-OS` 实盘检验，`ASI/model25` `ev_to_ebitda_relative_score`（`E5mAewpG 49.77bp`）与 `akR2rQr9` 的 **`100-OS SC = 0.0232`（97.7% 正交！）**、`d59w0NZ2`（`ev_to_ebitda × ev_to_sales 38.32bp, JPN=0.89`）**`100-OS SC = 0.0992`**、同集 `short_term_60d_qtile5_class_pred`（`zqAaLlPO Sh=2.11, 2Y=2.53`）**`100-OS SC = 0.4719 < 0.65`**；立即将 `akR2rQr9` 的冠军门控 `(adv20 > 0.38, d15_tail, false = 0.27)` 移植至上述两大正交信号及跨集双支，冲刺第 2 条高 Margin 正交 `ASI Useful`！
- **2026-11-27 20:15（2 小时定时审计 #22 · `S3-r29` 16/16 `FULL` 归因 & 锁定 `100-OS SC = 0.21–0.36` 且已实证 `JPN = 1.04–1.13 PASS` 的 `anl_120 × st_r2` 正交矿脉 → 秒发 `S3-r30-ASI-ANL120-ORTHO`！）**：
  - **`S3-r29-ASI-ORTHO-M25-Q5`（16/16 `FULL` 零超时完成，记入 `INEFF-18`）**：
    - **`78Gqnr5O`**（`CROWDING d=2`, `if_else(rank(adv20) > 0.38, signed_power(group_zscore(ev_to_ebitda_relative_score, industry), 1.5), 0)`）：对照 `S3-r19` 无门控母版 `E5mAewpG` (`RobSh=1.50/1.56 FAIL`)，叠加 `adv20 > 0.38` 成功将 **`LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO` 推至 `1.61 / 1.59 PASS`**（**`Margin = 45.60bp`**, `Sh = 1.77, 2Y = 2.18, Fit = 1.59, TO = 4.42%, 100-OS SC = -0.0032`），**`Jj30vk2x`**（`st_q5 + adv20 > 0.38`）亦同时通过 **`RobSh (1.10/1.04)` 与 `RobRet (0.0495/0.0453)`**，但二者 standalone 日本子市场信号（`JPN = 0.60–0.91 / 1.00`）仍未过 `1.00`；
  - **关键正交发现与立即热部署 `S3-r30-ASI-ANL120-ORTHO`（16 FULL `NORMAL`, `COUNTRY d={4, 6}, tr=0.08, maxTrade=ON`）**：
    - 经 `100-OS` 全量 PnL 核验，此前在 `S3-r23b/r23d` 中已实证 **`LOW_ASI_JPN_SHARPE = 1.04–1.13 / 1.00 PASS`** 的高 Margin 双支 **`1YGv2QvX` / `vRY0o3g3`（`analyst_120d_single_quantile_pred × short_term_regime2_60d_single_quantile_pred`, `13.97–14.41bp, Sh = 2.34–2.35, Fit = 1.64–1.71`）** 与新入库 `OS #99` `akR2rQr9` 的 **`100-OS SC = 0.3618 < 0.65`（`SC_READY_PASS` 完全正交！）**，且单支 `analyst_120d`（`j2VNLJNW 24.82bp, Sh=1.59, 2Y=1.78`, **`100-OS SC = 0.2137`**）与 `analyst_60d`（`A1LqJmOX 11.00bp`, **`100-OS SC = 0.2489`**）同样高度正交！
    - 立即将 `akR2rQr9` / `e718lVlz` 的通关门控 `if_else(rank(adv20) > {0.35, 0.38}, ..., {0.25, 0.26, 0.27})` 施加于 `1YGv2QvX`（`anl_120 × st_r2 d15/d22 + tail25`）、`anl_60 × st_r2` 与 `anl_120 × anl_60`，直冲第 2 条 **`13–18bp` 正交 `ASI Useful`**！

- **闭环复核补充 [V][C]。** DSH Web Hub 按 Antigravity 已验证的配置使用 `dsh-opencode-go/deepseek-v4.1-flash`、flash、`effort=high`，独立复现 24 条 FULL、唯一一项 FAIL 的母版和已测参数。Windows 拒绝子代理写入此档案；本补充由主 Agent 回写。就 `A1Lqx17g` 而言，`2.03/2.02` 是原始检查 `IS_LADDER_SHARPE`。
- **下一轮主对照 [U]。** `S3-r28-ASI-MF120-A1LQ-FIN` 的本地批次定义已包含所选三点。只用 `cty_d4_t08` 中 `A1/A2/A3` 与既有 `A1Lqx17g`（`false=0.25`）做单轴归因。保持 `rank(adv20)>0.35`、21 日回填、15 日前置平滑、分组和 tail 不变，深度 5 标 `OVER_NESTED_TEMP_PC_FIX`。三点均未同时满足 JPN≥1.00、两项 Robust 各自阈值及其余 RA 硬检时，停止此母版优化。本轮只读核对时，广州 SQLite 尚无 r28 条目，本轮未重复派发。
### 2026-11-27 18:19 · r28 终检复核与 r29 首检

- **[V] r28 完成 16/16 D1 FULL，3 条回测硬检零 FAIL。** `akR2rQr9` 的 Margin 为 9.94bp，JPN 为 1.02/1.00，Robust Sharpe 为 1.74/1.71，Robust Returns 为 0.0383/0.0364。平台已存在 `Useful` 与别名 `SC 0.000 PC 0.655`，北京时间 17:25:38 进入 OS。原始 PC 为 0.6555，官方 `/check` 返回 `ALREADY_SUBMITTED`。当前平台 100 个 OS 与本地缓存逐个匹配，SC 引擎自排除后无同地区对手。
- **[V][C] 原母版窄轴收口。** `adv20>0.35`、`COUNTRY decay=4` 的三个 false 点均有 FAIL。固定 `false=0.27`，把门槛从 0.35 调到 0.38 后，Robust Sharpe 实值维持 1.74，门槛由 1.75 降到 1.71。两条零 FAIL 备选 `e718lVlz` 和 `akR2r631` 的本地 SC 与平台 PC 分别为 0.9996 和 0.9993，池内相关均 ≥0.9989。官方 `/check` 两条均为 HTTP 200 空体，已有 `SC_IS_HIGHT` 标签保留。见 EFF-20、INEFF-17。
- **[V] r29 已由广州启动。** 18:19:10 提交 `COUNTRY decay=4` 的 8 条，`CROWDING decay=2` 的 8 条已排队。均为 ASI/MINVOL1M、D1 FULL NORMAL、truncation 0.08 和该专项的 maxTrade ON。首检完成 0/16，达标 0，待判 16。两组同时变化中性化与 decay，优先同设置对比信号，跨设置差异按组合效应记录。计划在 21:19 前按现有巡检回看；达回测硬检后再进入 Stage 4。

### 2026-11-27 21:18 · r29、r30 闭环

- **[V][C] r29 与 r30 各 16/16 D1 FULL NORMAL 完成，0 条回测硬检全过。** r29 的 16 条均失败于 JPN。r30 于 20:15:30–20:22:34 执行，16 个唯一指纹，16 条同时失败于 JPN、Robust Sharpe 和 Robust Returns。两个批次的表达式均未命中禁用算子。
- **[V][C] r30 门控迁移结束。** 同设置的无门控母版 `1YGv2QvX` 的 JPN 为 1.04。加门控并改内层窗口后的 `Jj309nje` 的 JPN 为 0.78。固定门控后，内层窗口 15→22 日的 `9qGPn9ZK` 将 Margin 从 16.06 提高到 18.57bp，JPN 仅从 0.78 到 0.79，两项 Robust 仍失败。见 INEFF-20。
- **[V] 21:18 仍有 8 条 ASI D1 QUICK Alpha0 在途和 40 条排队。** 广州在常规完成 2,080 条时走了常规队列耗尽的回退分支，低于 4,500 切换线。下轮复核当前队列和额度顺序。两条 ASI FULL 路线本轮均无 Stage 4 候选。
- **2026-11-27 22:12（2 小时定时审计 #23 · `S3-r30` 16/16 `FULL` 归因完成 → 热部署无门控单支 `S3-r31-ASI-ANL120-RAW-FULL`（`j2VNLJNW 24.82bp, 100-OS SC=0.2137`）原式同参转 `FULL`！）**：
  - `S3-r30`（`INEFF-20`）证实 `adv20 > 0.35..0.38` 门控在 `analyst_120d × st_r2` 上会误切日本中盘股（`JPN` 从无门控 `1YGv2QvX` 的 `1.04` 降至 `0.78–0.82`）；
  - 立即停止对 `analyst_120d` 套用流动性门控，上线 **`S3-r31-ASI-ANL120-RAW-FULL-cty_d0_t08`（8 FULL `NORMAL`, `COUNTRY d=0, tr=0.08, maxTrade=ON`）**，将从未跑过 `FULL` 的高 Margin 无门控单支 **`j2VNLJNW`（`group_rank(ts_mean(ts_backfill(analyst_120d_single_quantile_pred, 21), 22), sector)`, `QUICK Sh=1.59, 2Y=1.78, Fit=1.12, TO=4.98%, Margin=24.82bp, 100-OS SC=0.2137`）**、**`d59e8ong`（`analyst_60d m22 sector`, `22.35bp, 100-OS SC=0.2185`）**、**`A1LqJmOX`（`analyst_60d d22 tail25`, `11.00bp, 100-OS SC=0.2489`）**、**`gJr7OY0v`（`analyst_60d_qtile5 m22 sector`, `17.82bp, 100-OS SC=0.2349`）** 直接原式同参切换 `FULL` 实盘检验！

### 2026-11-28 00:13 · Alpha0 快筛与 r31 未观测

- **[V][U] `S3-r31-ASI-ANL120-RAW-FULL-cty_d0_t08` 8 条 D1 FULL NORMAL 全部未观测。** 批次 22:13:04 开始，轮询在 35% 停滞 360 秒，已对账一次，8 条均为 `RESULTS_UNOBSERVED`。同一轮 `S3-r16-ASI-M39-FULL-slow_d0_t08` 也有 8 条同症状。对照 `j2VNLJNW`，原 QUICK 的 `truncation=0.04`、`nanHandling=ON`，FULL 实发为 0.08/OFF，均为 `maxTrade=ON`。策略表现待验证，保留原批次指纹。
- **[V] 21:18 后、22:12:48 重启前共新增 104 条 D1 QUICK Alpha0 结果。** MF120 V2 为 0/48 达 Sharpe 0.80，最高 0.72。原 multifactor 路径为 22/56 达 0.80，11/56 达 1.25，最高 `GrQY81oZ` 的 2.42，最高 Margin 为 `pwWozYN6` 的 17.53bp。两条均是 CROWDING，实际 `maxTrade=ON`。以此次运行坐标保留这些 QUICK 证据，重启后暂未观测到新 Alpha0 提交。
- **2026-11-28 00:22（2 小时定时审计 #24 · 100-OS SC + 远程 PC 直方图锁定两大 `PC_RESCUE_NEAR_SPARSE`（`>=0.80` 碰撞=0）正交母版 `d59AaaMg` (`SC=0.1405, PC ge070=2`) 与 `1YGv2QvX/vRY0o3g3` (`SC=0.3618, PC ge070=6, JPN=1.04–1.13 PASS`) → 秒发 `S3-r32` 16 条零停滞 `FULL` + `ASI/mmp_nlp_sentiment` (`0-OS other 1.3x`)！）**：
  - **排雷归因（记入 `INEFF-23`）**：`S3-r31-ASI-ANL120-RAW-FULL-cty_d0_t08` 因含 5 条 `group_rank(ts_mean(..., 22), sector)` 且在服务重启 16s 后撞上后端残留任务，在 `progress=0.35` 停滞 `360s` 后经 1 次只读对账落入 `RESULTS_UNOBSERVED`（严守红线 #5 不盲重发）；后续 ASI `FULL` 全部锁定已实证 100% 零超时的 `ts_decay_linear(10/15) + subindustry / country*industry`！
  - **重大正交与低 PC 发现（记入 `EFF-23`）**：
    1. **`d59AaaMg`**（`ASI/MINVOL1M/price_signal_dl`, `group_rank(ts_decay_linear(ts_backfill(normalized_volume_indicator_2, 21), 10), group_cartesian_product(country, industry))`, `REVERSION_AND_MOMENTUM d=4, tr=0.04, maxTrade=ON`）：`QUICK Sh=1.74, 2Y=2.56, Fit=1.00, Sub-Uni=1.19/0.51 PASS, TO=16.22%, Margin=6.64bp`，对 `OS #99` `akR2rQr9` 的 **`100-OS SC = 0.1405`（86% 正交！）**，且远程 PC 直方图 **`>=0.70` 仅 `2` 条、`>=0.80` 为 `0` 条（`PC_RESCUE_NEAR_SPARSE`）**！
    2. **`vRY0o3g3` / `1YGv2QvX`**（`ASI/MINVOL1M/multifactor_return_pred`, `anl_120 × st_r2 d10 subindustry`, `COUNTRY d=6, tr=0.08, maxTrade=ON`）：已在 `FULL` 下实证 **`LOW_ASI_JPN_SHARPE = 1.04–1.13 / 1.00 PASS`、`Margin = 13.97–14.41bp`、`Sh = 2.34–2.35`、`Fit = 1.64–1.71`**，对 `akR2rQr9` 的 **`100-OS SC = 0.3618 < 0.65`**，且远程 PC 直方图 **`>=0.70` 仅 `6` 条、`>=0.80` 为 `0` 条（`PC_RESCUE_NEAR_SPARSE`）**！
  - **立即热部署 `S3-r32`（16 FULL `NORMAL`）+ `ASI_MMP_NLP_NORM`（`0-OS other 1.3x` 空白塔）**：
    - **`S3-r32-ASI-PSD-D59-FULL-ram_d4_t04`（8 FULL `NORMAL`, `REVERSION_AND_MOMENTUM d=4, tr=0.04, maxTrade=ON`）**：对 `d59AaaMg` 原式同参转 `FULL` 并测试单轴邻域（`subindustry`、`d15`、`tail25`、`adv20>{0.35,0.38} false=0.27`、`nv2 × nv1/tr4`）；
    - **`S3-r32-ASI-ANL-PSD-GENTLE-cty_d4_t08`（8 FULL `NORMAL`, `COUNTRY d=4, tr=0.08, maxTrade=ON`）**：在 `1YGv2QvX` 上测试不伤日本中盘的超轻流动性门控 `if_else(rank(adv20) > {0.15, 0.20, 0.25}, ..., {0.26, 0.27})` 及跨集双支 **`anl_120 × normalized_volume_indicator_2`**（`subindustry + ts_decay_linear 15`，零 `sector/ts_mean` 停滞！）；
    - **`ASI_MMP_NLP_NORM`（`ASI/MINVOL1M/mmp_nlp_sentiment`, `cov=0.911–1.000, dCov=1.000, aCnt=1..6, maxTrade=ON`）**：同步点亮 `ASI/D1/other (1.3x, 0 OS)` 空白塔！
- **2026-11-28 02:21（2 小时定时审计 #25 · `S3-r32` 16/16 + `S3-r31-ASI` 8/8 `FULL` 全部零超时归因（收口 `price_signal_dl` & `anl_120` 门控，记入 `INEFF-25`）+ 锁定已过日本子检且 `PC >= 0.70` 碰撞 `= 0` 的 `MPgw26wL` (`qtile5 × st_r2`, `100-OS SC=0.5421`) → 秒发 `S3-r33-ASI-MF120-Q5STR2-GATE` `FULL` + `ASI/analyst39` & `ASI/analyst_consensus`！）**：
  - **`S3-r32`（16/16 `FULL`）与 `S3-r31-ASI`（8/8 `FULL`）受控归因（记入 `INEFF-25`）**：
    1. `S3-r32-ASI-PSD-D59-FULL`（8/8 `FULL` 完成）：`d59AaaMg`（`QUICK Sh=1.74`）在 `FULL`（`E5mYMNMG`）下跌至 `Sh=0.71, Fit=0.21, 1.82bp, JPN=0.22/1.00 FAIL`（加 `adv20 > 0.35/0.38` 的 `blxVgJ0R` / `1YG1RO3M` 虽双过 `RobSh+RobRet` 但 `Sh=0.27–0.47`），跨集 `anl_120 × nv2`（`WjYn2KmP` / `qM5vJebK`）亦被拖至 `Sh=1.10–1.19, JPN=-0.14~-0.08`，证实 `ASI/price_signal_dl` 属 `QUICK` 假象，立即收口；
    2. `S3-r31-ASI-ANL120-RAW-FULL`（8/8 `FULL` 完成）：无门控单支 `6XG3LdYG`（`19.27bp, Sh=1.54, 2Y=1.64 PASS, Fit=1.11`）与 `ZYXqvQxx`（`22.98bp, Sh=1.50, Fit=1.03`）在 `FULL` 下 `JPN = 0.52–0.59 / 1.00 FAIL`；而 `S3-r32-ASI-ANL-PSD-GENTLE` 中 `anl_120 × st_r2` 即使在超轻门控 `adv20 > {0.15, 0.20, 0.25}` 下（`XgNPAX6z Sh=2.44, 2Y=2.38, Fit=1.71, 13.49bp`），`JPN` 仍从无门控 `1YGv2QvX` 的 `1.04` 降至 `0.73–0.78`，果断结束 `anl_120` 门控扫描；
  - **重大突破靶点 `MPgw26wL`（记入 `EFF-24`）**：
    - 同步广州 `os_pnl_cache.db` 至 `100/100 OS` 后，实测已在 `FULL` 下通过日本子市场检查的 **`MPgw26wL`（`tail(group_rank(ts_decay_linear(min(rank(ts_backfill(short_term_60d_qtile5_class_pred, 21)), rank(ts_backfill(short_term_regime2_60d_single_quantile_pred, 21))), 10), subindustry), lower=0.25, upper=0.75, newval=0.5)`, `FULL Sh=2.44, 2Y=2.60, Fit=1.53, LOW_ASI_JPN_SHARPE=1.03/1.00 PASS`）** 对 `OS #99` `akR2rQr9` 的 **`100-OS SC = 0.5421 < 0.65`（`SC_READY_PASS`）**，且远程 PC 直方图 **`>=0.70` 碰撞为 `0` 条（`[0.6, 0.7]=6` 条，`PC_PASS_STRICT`！）**！
    - 更关键的是：其左支 `short_term_60d_qtile5_class_pred` 在 `S3-r29`（`Jj30vk2x`）中已实证叠加 `if_else(rank(adv20) > 0.38, ..., 0.27)` 可**同时通过 `RobSh (1.10/1.04)` 与 `RobRet (0.0495/0.0453)`**，右支 `st_r2` 在 `S3-r28`（`akR2rQr9`）中已实证同一门控 **100% 全绿通关 `JPN + RobSh + RobRet`**！
    - 立即热部署 **`S3-r33-ASI-MF120-Q5STR2-GATE-cty_d4_t08`（8 FULL `NORMAL`, `COUNTRY d=4, tr=0.08, maxTrade=ON`）**，在 `MPgw26wL`（`qtile5 × st_r2`）上施加 `if_else(rank(adv20) > {0.30, 0.35, 0.38}, ..., {0.26, 0.27})` × `d10/d15/d22`，同时下线早停 `ASI_MMP_NLP_NORM`（`0/56`）并换入高覆盖纯 `MATRIX` 常规新集 **`ASI_ANL39_STARMINE_NORM`（`analyst39`, `cov=0.871–0.957, maxTrade=ON`）** 与 **`ASI_ANL_CONSENSUS_NORM`（`analyst_consensus`, `valScore=4.0, aCnt=4..17, maxTrade=ON`）**！

- **2026-11-28 03:17 Codex 巡检 [V]**。`S3-r33-ASI-MF120-Q5STR2-GATE-cty_d4_t08` 完成 8/8 D1 FULL NORMAL，实际 `COUNTRY d=4, tr=0.08, nanHandling=OFF, maxTrade=ON`。8 条日本子检均低于 1.00（0.88–0.97）。`0mGd9vJk`→`qM5dvqRE` 仅把低流动性分支从 0.27 改 0.26，Robust Sharpe 1.62/1.63 FAIL→1.60/1.60 PASS，Robust Returns 保持通过，日本子检从 0.93 降至 0.91。按 EFF-25、INEFF-27 结束当前双支门控扫描。
- **[V] r31 同指纹重发**。上次快照中 8 条任务已对账一次并落 `RESULTS_UNOBSERVED`。00:35:47 守护进程再次发出同批 8 条，与上次保存的 SHA-256 指纹逐条一致。当前台账为 8 条 `COMPLETED_FULL`、`reconcile_attempts=0`，8 条日本子检全部失败。守护日志分别载有首次 `done=0 unobs=8` 和第二次 `done=8 unobs=0`。其他两批 `S3-r16-ASI-BEHAV-TOFIX-slow_d5_t08` 与 `RA-v4-ASI_ANL39_STARMINE_NORM-02-anl39_qtotd2eq2-COUNTRY` 各有 8 条停在 35% 后未观测，当前均已对账一次。
- **[V][U] analyst_consensus 保留 `e71Kn6Wg`**。现有 NORMAL QUICK 完成 32 条，8 条 Sharpe≥0.80、3 条≥1.25，16 条排队。代表的 Sharpe 1.78、2Y 1.87、Fitness 1.16、Margin 16.57bp、换手 6.38%。BRAIN 的 100 个 OS ID 与本地缓存一致，对唯一同区 OS 的 SC 为 0.0671（1,022 日重合）。另外两条与代表的四年日收益相关性为 0.8744、0.9211。沿现有队列，到 FULL 时核对日本和 Robust 并保持其余设置一致。analyst39 已完成 48 条，2 条 Sharpe≥1.25，1 批标记在途。
- **2026-11-28 04:16（2 小时定时审计 #26 · `ASI/analyst_consensus` (`e71Kn6Wg Sh=1.78/16.57bp/SC=0.0671/PC ge080=0`) 与 `ASI/analyst39` (`np6oOoRl Sh=1.62/SC=0.0976/PC=0.6172 ge070=0!`) 双双爆发 → 秒发 `S3-r34-ASI-ANLCONS-E71-FULL` `FULL`！）**：
  - **正交与远程 PC 直方图实证（记入 `EFF-26`）**：
    1. **`e71Kn6Wg`**（`ASI/MINVOL1M/analyst_consensus`, `group_rank(ts_zscore(ts_mean(ts_backfill(max_estimate_targetprice_annual12_tribes, 21), 5), 66), subindustry)`, `COUNTRY d=0, tr=0.04, maxTrade=ON`）：`QUICK Sh=1.78, 2Y=1.87, Fit=1.16, TO=6.38%, Margin=16.57bp`，对 `OS #99` `akR2rQr9` 的 **`100-OS SC = 0.0671`（93.3% 正交！）**，远程 PC **`max = 0.7593, >=0.80 碰撞 = 0`**；同集 **`9qGKw1k1`**（`fxadj`）亦达 **`Sh=1.76, 2Y=2.01, Fit=1.16, TO=7.33%, Margin=14.89bp, 100-OS SC=0.1211`**；
    2. **`np6oOoRl`**（`ASI/MINVOL1M/analyst39`, `group_rank(ts_zscore(ts_mean(ts_backfill(anl39_qepsinclxo, 21), 5), 66), subindustry)`, `COUNTRY d=0, tr=0.04, maxTrade=ON`）：`QUICK Sh=1.62, TO=8.09%, 7.51bp`，对 `akR2rQr9` 的 **`100-OS SC = 0.0976`**，且远程 PC **`max = 0.6172, >=0.70 碰撞 = 0`（`PC_PASS_STRICT`！）**；同字段 `10d` 衰减版 **`0mGdKd3r`** 达 **`2Y = 2.16, TO = 2.36%, Margin = 37.34bp, 100-OS SC = -0.0614`**！
  - 立即热部署 **`S3-r34-ASI-ANLCONS-E71-FULL-cty_d0_t04`（8 FULL `NORMAL`, `COUNTRY d=0, tr=0.04, maxTrade=ON`）**，将 `e71Kn6Wg` 与 `9qGKw1k1` 原式同参转 `FULL`，并测试王哥 L6 `tail(0.25, 0.75, 0.5)`、`country*industry`、`adv20 > {0.35, 0.38} false=0.27` 及跨集融合 **`e71Kn6Wg × np6oOoRl (PC=0.6172)` / `0mGdKd3r (2Y=2.16, 37.34bp)`**！
- **2026-11-28 06:20 CST（2小时定时复盘 #27：Phase-2 零额度 `S3-r35-ASI-MF120-CONFGATE-FREE` 8 FULL + `ASI_OTH496_RET_FREE` 0-OS 空白塔热部署）**：
  - `ASI_ANL_CONSENSUS_NORM` 已完成 `120 QUICK`（`22` S1, `6` S2, `2` S3: `e71Kn6Wg Sh=1.78, SC=0.0671`）、`ASI_ANL39_STARMINE_NORM` 已完成 `136 QUICK`（`17` S1, `4` S2, `1` S3: `np6oOoRl Sh=1.62, SC=0.0976, PC=0.6172 ge070=0`）。因 EST `2026-11-27` 已跑满 **`4,504 NORMAL`**（官方 **`4,952`** 条）自动切入 Phase-2 `ALPHA0_EXEMPT_ONLY`，`S3-r34-ASI-ANLCONS-E71-FULL-cty_d0_t04`（8 FULL `NORMAL`）已锁定在常规队列首位待命。
  - 为充分利用 EST `2026-11-27` 剩余 ~6.5 小时的免额窗口（零常规额度消耗），立即热部署：
    1. **`S3-r35-ASI-MF120-CONFGATE-FREE-cty_d4_t08`（8 FULL `UNUSED_ALPHA0`, `COUNTRY d=4, tr=0.08, maxTrade=ON`）**：全部使用 `alphaCount == 0` 免额字段，以 `long_term_120d_5quantile_confidence_score` / `short_term_60d_5quantile_confidence_score` 置信度分位门控（`> 0.35, false=0.27`）及 `other496`（`oth496_returns60_t`, `oth496_returns252_t`）正交双支作用于已过日本子检的 `MPgw26wL`（`JPN=1.03 PASS, SC=0.5421, PC ge070=0`）与 `1YGv2QvX`（`14.41bp, JPN=1.13 PASS, SC=0.3618`）！
    2. **`ASI_OTH496_RET_FREE`（`ASI/MINVOL1M/other496`, 8 个未触达 `alphaCount == 0` 纯 `MATRIX` 字段 `cov=0.941..1.000, dCov=1.000, maxTrade=ON`）**：直攻 `0-OS` 空白 `ASI/D1/other 1.3x` 点塔！
- **2026-11-28 08:15 CST（2小时定时复盘 #28：`S3-r35-ASI` 未观测保护 + `S3-r34-ASI` `nanHandling=ON` 1:1 对齐 + `ASI/KOR` 全新免额 `VECTOR` 活动热部署）**：
  - `S3-r35-ASI-MF120-CONFGATE-FREE-cty_d4_t08`（8 条 `FULL UNUSED_ALPHA0`）经单次只读对账后因平台未返回子 Alpha ID 落入 `RESULTS_UNOBSERVED`（`INEFF-31`，已由 `has_completed_fingerprint` 永久拦截不重发）；`ASI_OTH496_RET_FREE` 完成 `64 QUICK`（`0/64 >= 0.80, maxSh=0.56`）自动早停并下线（`INEFF-32`）。
  - 已将常规队列首位的 **`S3-r34-ASI-ANLCONS-E71-FULL-cty_d0_t04`** 显式对齐为 **`nanHandling="ON", decay=0, truncation=0.04, maxTrade="ON"`**（与 `QUICK` 母版 `e71Kn6Wg` / `9qGKw1k1` 除 `simulationMode` 外 100% 一致，`EFF-28`）。
  - 为 `ASI:1` 与 `KOR:1` 槽位热部署 3 个高覆盖未触达 `alphaCount == 0` 免额活动：**`ASI_AIEQ_VEC_FREE`（`ASI/MINVOL1M/ai_equity_alpha`, 8 字段 `cov=0.970, dCov=0.951, maxTrade=ON`）**、**`KOR_M138_QUALITY_FREE`（`KOR/TOP600/model138`, 8 字段 `cov=0.862, dCov=0.951, maxTrade=ON`, `0-OS` 空白 `KOR` 塔）** 与 **`KOR_AIEQ_VEC_FREE`（`KOR/TOP600/ai_equity_alpha`, 8 字段 `cov=1.000, dCov=0.951, maxTrade=ON`）**！

- **2026-11-28 Codex 复核 [V][U]**。r34 无已发任务。计划 A1/A2 与 `e71Kn6Wg`、`9qGKw1k1` 表达式相同，计划 `nanHandling=OFF`，平台两条 QUICK 母版均为 ON。仅切 FULL 的验真待做。既有 `analyst_consensus` DUAL COUNTRY 00 有 8 条在单次对账后仍无子 ID，标记 `RESULTS_UNOBSERVED`。
- **r35-ASI [V][U]**。06:24:41 由原守护进程提交 8 条 D1 FULL Alpha0。191.8 秒后仍无子 ID，8 个唯一指纹均对账一次，状态 `RESULTS_UNOBSERVED`，门控与融合效果待验（INEFF-31）。沿已有 `ASI_OTH496_RET_FREE` 队列核对正向命中率。

- **2026-11-28 09:20 Codex 巡检 [V][U]**。`ASI_OTH496_RET_FREE` 64 条均未达正向 Sharpe 0.80，最高 0.56，守护已早停。`ASI_AIEQ_VEC_FREE` 新 D1 QUICK `2rGZzJnP` 为 Sh 1.50、Fit 0.87、Margin 52.56bp、换手 1.60%，原始 2Y 0.57。`Jj3XEbgl` 为 1.46/0.90/33.51bp、2Y 1.51，均需继续观察已有队列。S3-r34 本轮日志未见完成记录。既有 r35 单次对账记录保留。
- **2026-11-28 10:18 CST（2小时定时复盘 #29：`ASI_AIEQ_VEC_FREE` 4 条头部种子全员实测 `100-OS SC < 0.18` 且远程 `PC < 0.62 (ge070 = 0, PC_PASS_STRICT!)` → 秒发 100% 同参 `S3-r37-ASI-AIEQ-EXACT-FULL` `8 FULL` 核验日本子市场与 `ASI_AIEQ_VEC_V2_FREE`！）**：
  - **重大双正交发现（`EFF-30`）**：`ASI_AIEQ_VEC_FREE` 已完成 `184 QUICK`（`24` S1, `5` S2, `1` S3），对前 4 条高夏普免额种子执行 `100-OS` 本地 SC 与远程 PC 直方图实测，**4/4 全部同时通过 `100-OS SC < 0.18`（与 `OS #99` `akR2rQr9` 完全正交）与严格远程 `PC < 0.62 (>=0.70 碰撞 = 0 条, PC_PASS_STRICT!)`**：
    1. **`omPzepln`**（`imp4 × bs31 d10 subindustry`, `COUNTRY d=0, tr=0.04, maxTrade=ON`）：`QUICK Sh=1.59, Fit=0.81, TO=5.68%, Margin=11.41bp` | **`100-OS SC = -0.0973`** | **`Remote PC = 0.5968 (ge070 = 0!)`**；
    2. **`E5maYx81`**（`reverse(imp41) industry`, `RAM d=0, tr=0.04, maxTrade=ON`）：`QUICK Sh=1.53, Fit=1.10, TO=14.83%, Margin=10.29bp` | **`100-OS SC = -0.0523`** | **`Remote PC = 0.6196 (ge070 = 0!)`**；
    3. **`2rGZzJnP`**（`imp4 m22 subindustry`, `COUNTRY d=0, tr=0.04, maxTrade=ON`）：`QUICK Sh=1.50, Fit=0.87, TO=1.60%, Margin=52.56bp` | **`100-OS SC = 0.1747`** | **`Remote PC = 0.5372 (ge070 = 0!)`**；
    4. **`Jj3XEbgl`**（`imp4 raw industry`, `COUNTRY d=0, tr=0.04, maxTrade=ON`）：`QUICK Sh=1.46, Fit=0.90, 2Y=1.51, TO=2.81%, Margin=33.51bp` | **`100-OS SC = 0.0966`** | **`Remote PC = 0.4979 (ge070 = 0!)`**！
  - **立即热部署 `S3-r37-ASI-AIEQ-EXACT-FULL-cty_d0_t04`（8 FULL `UNUSED_ALPHA0`）与 `ASI_AIEQ_VEC_V2_FREE`**：
    - 因 ASI `QUICK` 模式不跑 `LOW_ASI_JPN_SHARPE` 与 `ROBUST_UNIVERSE`，`S3-r37-ASI` 100% 锁定 `COUNTRY, decay=0, truncation=0.04, maxTrade="ON", nanHandling="ON"`（与 `QUICK` 母版完全一致，零每日额度消耗！），对 `omPzepln`、`2rGZzJnP`、`Jj3XEbgl`、`E5maYx81` 及王哥 L6 `tail25`、`imp4 × rev(imp41) / bs4` 互补双/三支执行 `FULL` 实盘检验！
    - 同步上线 **`ASI_AIEQ_VEC_V2_FREE`（`ASI/MINVOL1M/ai_equity_alpha` 下一批 8 个未触达 `alphaCount == 0` `VECTOR` 字段 `cov=0.970, dCov=0.951, maxTrade=ON`）**，并下线 `1/56` 自动早停的 `KOR_M138_QUALITY_FREE`（`INEFF-34`）。

### 2026-11-28 12:19 CST · r37 ASI 一次对账后未观测

- [V] `S3-r37-ASI-AIEQ-EXACT-FULL-cty_d0_t04` 计划为 8 条 D1 FULL 免额。广州守护日志记录 546.7 秒、`done=0 / unobs=8`，审计导出记录一次对账后仍未观测，轮询在 0.35 停滞 360 秒。保留原批次，等待台账指纹可读。
- [V][U] 平台确认 A1–A3 的 QUICK 母版 `omPzepln`、`2rGZzJnP`、`Jj3XEbgl` 与计划的 COUNTRY 设置匹配，A4 `E5maYx81` 用 RAM。本批的 JPN、Robust、模式和设置效果均待验证。见 `INEFF-36`。
- [V] `ASI_AIEQ_VEC_V2_FREE` 现有队列仍有完成日志。平台 09:20–12:12:45 按对应字段匹配出 136 条 D1 QUICK，7 条 Sharpe≥0.80，0 条≥1.25，最高 1.12。下一窗口沿既有队列复核。

### 2026-11-28 15:20 CST · r34 ASI 完成，日本子池与 Robust 全批失败

- [V] `S3-r34-ASI-ANLCONS-E71-FULL-cty_d0_t04` 13:12:29 发出、13:17:10 完成。SQLite 8/8 D1 FULL NORMAL，8 个唯一指纹，无未观测。BRAIN 确认 COUNTRY、decay=0、truncation=0.04、nanHandling=ON、maxTrade=ON。A1 `e71Kn6Wg→LL8XEJO9`、A2 `9qGKw1k1→e712NR8l` 的表达式与其余设置一致。Sharpe 分别 1.78→1.63、1.76→1.62，原始 2Y 1.87→1.77、2.01→1.83。后端版本和历史母版的数据快照未知。
- [V] 8 条全有 JPN、Robust Sharpe Ratio 与 Robust Returns FAIL。A6 `P0Plx9qE` 总体 Sharpe 1.93、Fitness 1.34、Margin 17.56bp，JPN 0.46，Robust Sharpe 1.53，只有 Ladder 2.42。相对 A3 的 tail 基线，该门控抬高总体和 Robust Sharpe，同时压低 JPN。A5–A8 均缺独立 2Y。见 `INEFF-38`。
- [V] `ASI_AIEQ_VEC_V2_FREE` 累计 232 条完成，15 条≥0.80，0 条≥1.25，最高 1.16。另有 16 个未观测指纹。15:18 台账中已有常规 `ASI_ANL39_STARMINE_NORM` 为 96 完成、1 条≥0.80、0 条≥1.25、48 排队、8 已提交、8 未观测；`ASI_ANL_CONSENSUS_NORM` 为 80 完成、3 条≥0.80、0 条≥1.25、64 排队、16 未观测。下一窗口随现有常规队列复核。
- [V] r35/r37 ASI 分别为 8 个唯一指纹、各对账一次后未观测。保留原结果。

### 2026-11-28 16:52 CST · 路线 ④ 只读复核

- [V] BRAIN QUICK 母版 `Jj3XEbgl` 原始 2Y 1.51、Fitness 0.90。高 Margin 母版 `2rGZzJnP` 原始 2Y 0.57、Fitness 0.87。两条均已进入 r37 的单次对账范围。保留 `Jj3XEbgl` 作为低 PC、接近 2Y 门槛的参考。
- [V][U] 广州尾日志已见常规进度估计到 696/4500，`api_rem=?`；当前精确台账和额度待核。下一轮筛现有 ASI 常规队列的新种子，正向 Sharpe≥1.25 且指纹可执行时做同参 QUICK→FULL。验原始 2Y、Fitness、JPN 和 Robust。此轮新增回测 0。
- **2026-11-28 17:48 CST（2小时定时复盘 #30：`ASI/analyst39` 新种子 `xAlmXAmn` (`Sh=1.32, 2Y=2.15, 37.12bp`) 100-OS SC 与远程 PC 直方图预检排雷 + 热部署 `ASI_SNT23_PYRAMID_NORM` 纯 `MATRIX` 攻打 `0-OS` `ASI/D1/sentiment 1.4x` 塔！）**：
  - 对 EST `2026-11-28` `ASI_ANL39_STARMINE_NORM`（当日已完成 `248 QUICK`）新产出的唯一 `Sharpe >= 1.25` 种子 **`xAlmXAmn`**（`tail(group_rank(ts_decay_linear(ts_backfill(anl39_qepsinclxo, 21), 22), subindustry), lower=0.25, upper=0.75, newval=0.5)`, `COUNTRY d=0, tr=0.04, maxTrade=ON`, `Sh=1.32, Fit=0.77, 2Y=2.15, TO=2.41%, Margin=37.12bp`）执行 `100-OS` 本地 SC 与远程 PC 直方图预检：虽对 `OS #99` `akR2rQr9` 的 **`100-OS SC = -0.0685 (< 0.65 PASS)`**，但远程 **`PC = 0.7762, >=0.70 碰撞达 24 条（>=0.80 0 条，PC_ABANDON_CROWDED_OR_FAR）`**，按先验 PC 直方图排雷铁律不盲目投入 Stage-3 `FULL`（`EFF-34`）；
  - 同时为即将收尾的 `ASI:1` 常规队列补入实盘 API 核验满覆盖纯 `MATRIX` 新活动 **`ASI_SNT23_PYRAMID_NORM`（`ASI/MINVOL1M/sentiment23`，8 个 `cov=0.956, dCov=1.000, aCnt=2..5, maxTrade=ON` 纯 `MATRIX` 字段，直攻 `0-OS` 空白 `ASI/D1/sentiment 1.4x` 塔）**！

### 2026-11-28 18:20 CST · analyst39 与 analyst_consensus 常规复盘

- [V] 广州 D1 QUICK NORMAL。analyst39 新增完成 160，10 条正向 Sharpe≥0.80、1 条≥1.25；analyst_consensus 新增完成 160，16 条≥0.80、0 条≥1.25。含双支的当日累计分别为 256 与 240。8 条 analyst39、16 条 analyst_consensus 本轮单次对账仍未观测。
- [V] BRAIN 证实 xAlmXAmn 的原始 2Y 为 2.15、Margin 37.12bp、换手 2.30%，Sharpe 1.32、Fitness 0.77 均 FAIL。非空生产直方图确认 PC 0.7762，≥0.70 桶 24 条；BRAIN SC -0.0684。保留该指纹，后续观察现有 consensus 队列。
- [V] sentiment23 常规初筛完成 48，0 条≥0.80，最高 0.61，守护已早停。

### 2026-11-28 21:20 CST · analyst_consensus 常规队列收口

- [V] 18:17:41 后完成 24 条 D1 QUICK NORMAL，实际用 REVERSION_AND_MOMENTUM，0 条正向 Sharpe≥0.80，最高 0.49。全日 264 条（含 32 条双支），19 条≥0.80、0 条≥1.25。21:14:48 无排队或在途，32 条历史未观测、8 条去重，本窗未新增未观测。
- [V] analyst39 新增 16 条、0 条≥0.80，全日 272 条、11 条≥0.80、1 条≥1.25。后续沿守护实际已有队列核对。


### 2026-11-29 00:20 CST · 替代因子候补接续

- [V] 本窗 40 条 D1 NORMAL QUICK，2 条达正向 0.80、0 条达 1.25。其中原 analyst_consensus 最后一批 8 个 ID 早于窗口创建，本窗记完成。守护 00:04:32 首发 `ASI_MF_ALT_RESERVE_NORM`。00:19:33 完成 48，4/1 命中两档，32 排队、8 在途，未见该候补早停。
- [V] 截止后完成的 `qM5nZoXE` 平台 Sharpe 1.38、Fitness 0.73、原始 2Y 0.68，未入精修观察池。七日两档同为 101 个去重母版，均无同参 FULL。

### 2026-11-29 01:43 CST · 替代因子候补收口

- [V] 当日 NORMAL 8 FULL、848 QUICK，Alpha0 24 QUICK。本窗 264、前窗 0，88/0 条每小时，正向 0.80/1.25 为 28/9。候补 `ASI_MF_ALT_RESERVE_NORM` 32 批 256/256 完成、256 个唯一指纹，01:21:32 最后完成，无早停或新未观测。今日排队、在途、待对账均 0，另有 56 条当日未观测和 16 条跨日 Alpha0 在途遗留。
- [V][C] 同式仅切中性化 SUBINDUSTRY→COUNTRY，`qM5nZoXE→blxN2NkK` 的 Sharpe 1.38→1.66、Fitness 0.73→0.83、原始 2Y 0.68→1.10、Margin 5.56→5.00bp。Fitness 和 2Y 仍 FAIL，见 EFF-37、INEFF-45。七日观察池两档均 101 个去重母版，无匹配 FULL。

### 2026-11-29 03:12 CST · 替代因子候补收口复核

- [V] 纽约 11-28 累计 NORMAL 8 FULL、848 QUICK，Alpha0 24 QUICK。本窗 232、前窗 32 条 D1 NORMAL QUICK，每小时 77.33/10.67，命中 26/9。今日排队、在途、待对账均 0，未观测 56，跨日 16 在途。候补仍为 256/256 完成，无早停。已重读 EFF-37、INEFF-45 两条 Alpha，确认单轴和原始检查。七日两档均 101，同参 FULL 为 0。


### 2026-11-29 06:11 CST · 广州常规供给核对

- [V] 纽约 11-28 截止 06:11:35 北京时间，本窗三小时完成 0。累计 8 FULL、848 QUICK NORMAL、24 Alpha0 QUICK。前窗 232 NORMAL QUICK（77.33 条/小时，两档 26/9）。当日排队/在途/待对账/未观测 0/0/0/56（8 FULL、48 QUICK 未观测），跨日 16 在途。替代因子候补 256/256、28/9，已收口。七日观察池 101→101、同参 FULL 0。EFF-37/INEFF-45 复核一致。 原始报告 `guangzhou_review_20261129_061134_2982403_BJT.json`。

### 2026-11-29 09:18 CST · 广州常规供给核对

- [V] 纽约 11-28 截至 09:18:05 北京时间，最近两段三小时均完成 0。累计 NORMAL 8 FULL/848 QUICK、Alpha0 QUICK 24；当日排队/在途/待对账/未观测 0/0/0/56，跨日 0/16。替代因子候补 256/256、两档命中 28/9。七日观察池 101→101，同参 FULL 0。EFF-37/INEFF-45 仍成立。 原始报告 `guangzhou_review_20261129_091805_1401064_BJT.json`。

### 2026-11-29 12:14 CST · 广州常规供给核对

- [V] 纽约 11-28 累计 NORMAL FULL/QUICK 8/848，Alpha0 0/24。两窗均 0，正向两档均 0，今日排队/在途/待对账/未观测 0/0/0/56，其中 8 条 FULL 未观测。跨日 0 排队、16 在途，最老 11-27 04:54:03 北京时间。替代因子候补 256/256，正向两档 28/9。七日观察池 101→101，同参 FULL 0。EFF-37/INEFF-45 平台原始回执复核确认 2Y 0.68→1.10，仍低于 1.58。原始报告 `guangzhou_review_20261129_121444_265.json`。


### 2026-11-29 15:11 CST · 纽约换日常规供给核对

- [V] 纽约 11-29 截至北京时间 15:11:09，NORMAL FULL/QUICK 和 Alpha0 FULL/QUICK 均 0/0。当日排队、在途、待对账、未观测均 0。09:11:09–12:11:09 与 12:11:09–15:11:09 两窗均为 0 完成/小时，QUICK 两档 0/0。跨日账面遗留 0 排队、16 在途，最老发出 11-27 04:54:03（北京）。七日观察池 101→101，同参 FULL 与硬检通过均 0。替代候补收口 256/256，正向两档 28/9。EFF-37/INEFF-45 平台复核维持。 原始报告 guangzhou_review_20261129_151108_6445577_BJT.json。

### 2026-11-29 18:20 CST · 常规供给复核

- [V] 截至北京时间 18:20:15（纽约 11-29 05:20:15），NORMAL FULL/QUICK 和 Alpha0 FULL/QUICK 均 0/0。当日排队、在途、待对账、未观测均 0。12:20:15–15:20:15 和 15:20:15–18:20:15 两窗 FULL/QUICK、每小时完成数及 QUICK 两档命中均为 0。跨日排队/在途 0/16，最老 11-27 04:54:03（北京）。七日观察池 101→101，同参 FULL 与硬检通过均 0。替代候补 256/256，正向两档 28/9。EFF-37/INEFF-45 复核同式切 COUNTRY 的原始 2Y 0.68→1.10，仍低于 1.58。原始报告 `guangzhou_review_20261129_182014_8227321_BJT.json`。

### 2026-11-29 21:20 CST · 常规队列复核

- [V] 截至北京 21:17:46（纽约 11-29 08:17:46），当日 NORMAL 与 Alpha0 的 FULL/QUICK 均 0/0，排队、在途、待对账、未观测均 0。15:17:46–18:17:46 与 18:17:46–21:17:46 两窗 FULL/QUICK、速率和 QUICK 两档命中均为 0。跨日排队/在途 0/16，最老 11-27 04:54:03（北京）。七日母版 101→101，同参 FULL 和硬检均为 0。替代候补 256/256，两档 28/9。EFF-37/INEFF-45 同式 COUNTRY 原始 2Y 0.68→1.10，仍低于 1.58。原始报告 `guangzhou_review_20261129_211745_8249100_BJT.json`。

### 2026-11-30 00:20 CST · 广州常规供给检查

- [V] 截至北京 00:14:20（纽约 11-29 11:14:20），当日 NORMAL 与 Alpha0 的 FULL/QUICK 均为 0/0，排队、在途、待对账、未观测均为 0。北京 11-29 18:14:20–21:14:20 和 21:14:20–次日 00:14:20 两个三小时窗的 FULL/QUICK、每小时完成数、QUICK 正向两档与新增未观测均为 0。跨日排队/在途 0/16，最老 11-27 04:54:03（北京）。七日观察池母版 101→101，同参 FULL 和硬检通过均 0。替代因子候补收口 256/256，两档 28/9，无新接续或早停。EFF-37/INEFF-45 原始 2Y 0.68→1.10，仍低于 1.58。 快照 `guangzhou_review_20261130_001419_7059890_BJT.json`。

### 2026-11-30 03:20 CST · 广州 D1 巡检

- [V] 截止北京 03:18:49、纽约 11-29 14:18:49。纽约日 NORMAL 与 Alpha0 的 FULL/QUICK 均为 0/0，当日排队、在途、待对账、未观测均为 0。前窗北京 11-29 21:18:49–11-30 00:18:49，本窗 00:18:49–03:18:49，两窗 FULL/QUICK、完成速率、QUICK 两档、新增未观测均为 0。跨日排队/在途 0/16，最老发出 11-27 04:54:03（北京）。七日去重母版 101→101，同参 FULL 和硬检通过均为 0。替代因子候补 256/256、两档 28/9，候补收口且无早停。EFF-37 / INEFF-45 平台复核维持。 原始快照 `guangzhou_review_20261130_031848_9341028_BJT.json`。

### 2026-11-30 06:20 CST · 广州 D1 巡检

- [V] 截止北京 06:20:28、纽约 11-29 17:20:28。纽约日 NORMAL 和 Alpha0 各 0 FULL、0 QUICK，排队、在途、待对账、未观测均 0。北京 00:20:28–03:20:28 和 03:20:28–06:20:28 两窗 FULL、QUICK、完成速率、QUICK 两档及新增未观测均为 0。跨日账面排队/在途 0/16，最老发出时间为北京 11-27 04:54:03。七日去重母版 101→101，同参 FULL 和硬检通过均 0。替代候补完成 256/256，命中 28/9。EFF-37/INEFF-45 原始 2Y 0.68→1.10，低于 1.58。 原始快照 `guangzhou_review_20261130_062027_5649360_BJT.json`。


### 2026-11-30 09:20 CST · 广州 D1 巡检

- [V] 截止北京 09:18:25、纽约 11-29 20:18:25。纽约日 NORMAL 和 Alpha0 各 0 FULL、0 QUICK，排队/在途/待对账/未观测均 0。北京 03:18:25–06:18:25 与 06:18:25–09:18:25 两窗 FULL、QUICK、每小时完成、两档正向命中和新增未观测均 0。跨日排队/在途 0/16，最老北京 11-27 04:54:03。七日观察池去重母版 101→101，同参 FULL 和硬检通过均 0。 替代因子候补 256/256，两档 28/9。EFF-37/INEFF-45 原始 2Y 0.68→1.10，两项硬检仍失败。 原始快照 `guangzhou_review_20261130T011824540Z.json`。
