# EUR/TOP1200/D1 全量 0-FAIL 因子（含 SC/PC 与打标）及可优化近线因子分类总表（2026-12-04）

- **机器可读总表（供下次 Stage 3–4 批量回测直接读取）**：`data/route1_eur_top1200/eur_top1200_categorized_pool_20261204.json`
- **真 RA `0-FAIL` 总计**：`133` 条 ｜ 分层统计：`{'TIER_C2_CHECK_REVEALED_FAIL': 2, 'TIER_X_OVER_2_CATEGORIES': 87, 'TIER_B2_SC_PASS_PC_HIGH': 2, 'TIER_B1_SC_PASS_PC_RESCUE': 4, 'TIER_C_0FAIL_SC_PASS_PENDING_PC': 23, 'TIER_C3_0FAIL_SC_GE65': 15}`
- **可优化近线因子总计**：`499` 条（均保留不弃，按金字塔与失败项归类，待下轮 Stage 3–4 精修）｜ 分层统计：`{'TIER_G_PPA_PASSING_RA_NEAR': 118, 'TIER_E_1FAIL_LOW_FITNESS': 56, 'TIER_D_1FAIL_IS_LADDER': 178, 'TIER_H_SUB_UNIVERSE': 1, 'TIER_F_2FAIL_LADDER_AND_FIT': 140, 'TIER_I_OTHER_NEAR': 6}`
- **自动 PATCH 统计**：`Useful = 12` 条，`SC_PASS = 9` 条（严守红线，未调用 `/submit`）。

## 1. 全 8 金字塔分类汇总

| 金字塔分类 | `0-FAIL` 总数 | `Useful` (`PC<0.70`) | `PC 救援 [0.70,0.78]` | `待补 PC` | 可优化近线因子数 | 代表高 Margin 冠军 |
|---|---:|---:|---:|---:|---:|---|
| **institutions** | 3 | 0 | 0 | 0 | 70 | `LL8o1xza` 15.90bp (Sh=1.76, SC=0.4202, PC=0.621) |
| **socialmedia** | 7 | 0 | 0 | 0 | 62 | `LL8weJ5n` 7.33bp (Sh=2.09, SC=0.5166, PC=0.5168) |
| **macro** | 12 | 0 | 0 | 0 | 40 | `E5mMkzgr` 10.39bp (Sh=1.96, SC=0.3261, PC=None) |
| **insiders** | 31 | 0 | 0 | 0 | 44 | `ZYX9p7bn` 10.03bp (Sh=2.04, SC=0.4474, PC=0.6683) |
| **news** | 15 | 0 | 0 | 0 | 70 | `9qG2rZe9` 5.56bp (Sh=1.98, SC=None, PC=None) |
| **sentiment** | 19 | 0 | 0 | 0 | 57 | `ZYX9KGzx` 12.15bp (Sh=1.86, SC=0.4001, PC=0.6479) |
| **earnings** | 12 | 0 | 4 | 7 | 31 | `58G1wQgo` 18.25bp (Sh=1.58, SC=0.4784, PC=0.8582) |
| **imbalance** | 34 | 0 | 0 | 16 | 125 | `omPRkldn` 15.02bp (Sh=1.60, SC=0.511, PC=0.7838) |

## 2. 已获取真实 PC 的 `0-FAIL` 因子清单（按 Margin 降序）

| Alpha ID | 金字塔 | Margin | Sh / Fit | TO | SC | PC | 标签 / 别名 | 分层 |
|---|---|---:|---|---:|---:|---:|---|---|
| `58G1wQgo` | earnings | 18.25bp | 1.58 / 1.12 | 6.9% | 0.478 | 0.8582 | - | TIER_C2_CHECK_REVEALED_FAIL |
| `LL8o1xza` | institutions | 15.90bp | 1.76 / 1.08 | 5.9% | 0.420 | 0.6210 | `Useful` / `SC 0.420 PC 0.621` | TIER_X_OVER_2_CATEGORIES |
| `omPRkldn` | imbalance | 15.02bp | 1.60 / 1.00 | 6.6% | 0.511 | 0.7838 | `SC_PASS` / `SC 0.511 PC 0.784` | TIER_B2_SC_PASS_PC_HIGH |
| `YPl30dzo` | institutions | 14.15bp | 1.73 / 1.00 | 5.9% | 0.389 | 0.6457 | `SC_PASS` / `SC 0.389 PC 0.646` | TIER_X_OVER_2_CATEGORIES |
| `YPl890RR` | imbalance | 12.65bp | 1.73 / 1.13 | 8.4% | 0.511 | 0.7840 | `SC_PASS` / `SC 0.511 PC 0.784` | TIER_B2_SC_PASS_PC_HIGH |
| `ZYX9KGzx` | sentiment | 12.15bp | 1.86 / 1.15 | 7.9% | 0.400 | 0.6479 | `Useful` / `SC 0.400 PC 0.648` | TIER_X_OVER_2_CATEGORIES |
| `RR5ora3b` | earnings | 11.43bp | 1.74 / 1.08 | 8.5% | 0.477 | 0.7782 | `SC_PASS` / `SC 0.477 PC 0.778` | TIER_B1_SC_PASS_PC_RESCUE |
| `E5mMeZj1` | sentiment | 10.94bp | 1.95 / 1.17 | 8.2% | 0.427 | 0.6078 | `SC_PASS` / `SC 0.427 PC 0.608` | TIER_X_OVER_2_CATEGORIES |
| `RR5v8Nre` | earnings | 10.44bp | 1.82 / 1.15 | 9.6% | 0.474 | 0.7751 | `SC_PASS` / `SC 0.474 PC 0.775` | TIER_B1_SC_PASS_PC_RESCUE |
| `pwWk7zXg` | earnings | 10.44bp | 1.82 / 1.15 | 9.6% | 0.474 | 0.7751 | `SC_PASS` / `SC 0.474 PC 0.775` | TIER_B1_SC_PASS_PC_RESCUE |
| `ZYX9p7bn` | insiders | 10.03bp | 2.04 / 1.44 | 12.7% | 0.447 | 0.6683 | `Useful` / `SC 0.447 PC 0.668` | TIER_X_OVER_2_CATEGORIES |
| `WjYxmdNP` | earnings | 9.31bp | 1.61 / 1.04 | 11.3% | 0.546 | 0.7303 | `SC_PASS` / `SC 0.546 PC 0.730` | TIER_B1_SC_PASS_PC_RESCUE |
| `3qG2jvNQ` | sentiment | 8.96bp | 1.90 / 1.19 | 10.9% | 0.378 | 0.6223 | `Useful` / `SC 0.378 PC 0.622` | TIER_X_OVER_2_CATEGORIES |
| `LL82Y1EL` | insiders | 8.16bp | 2.02 / 1.09 | 8.9% | 0.509 | 0.5100 | `Useful` / `SC 0.509 PC 0.510` | TIER_X_OVER_2_CATEGORIES |
| `gJr5xGRe` | macro | 8.03bp | 1.92 / 1.01 | 8.6% | 0.294 | 0.3494 | `Useful` / `SC 0.294 PC 0.349` | TIER_X_OVER_2_CATEGORIES |
| `LL8weJ5n` | socialmedia | 7.33bp | 2.09 / 1.15 | 10.3% | 0.517 | 0.5168 | `SC_PASS` / `SC 0.517 PC 0.517` | TIER_X_OVER_2_CATEGORIES |
| `d59YK5gE` | imbalance | 7.15bp | 1.80 / 1.08 | 12.6% | 0.420 | 0.6559 | - | TIER_C2_CHECK_REVEALED_FAIL |
| `pwWpnYKo` | macro | 6.56bp | 2.11 / 1.21 | 13.5% | 0.503 | 0.6278 | `Useful` / `SC 0.503 PC 0.628` | TIER_X_OVER_2_CATEGORIES |
| `np6XlP13` | insiders | 5.92bp | 2.04 / 1.11 | 12.9% | 0.325 | 0.3503 | `Useful` / `SC 0.325 PC 0.350` | TIER_X_OVER_2_CATEGORIES |
| `0mGaKVz1` | institutions | 5.57bp | 1.89 / 1.00 | 16.4% | 0.610 | 0.6099 | `Useful` / `SC 0.610 PC 0.610` | TIER_X_OVER_2_CATEGORIES |
| `N1K2rxd8` | news | 5.35bp | 2.27 / 1.17 | 15.5% | - | 0.6963 | - | TIER_X_OVER_2_CATEGORIES |
| `RR5vNj1e` | macro | 4.58bp | 2.12 / 1.01 | 15.1% | 0.494 | 0.5308 | `Useful` / `SC 0.494 PC 0.531` | TIER_X_OVER_2_CATEGORIES |
| `zqAL3P8G` | sentiment | 4.57bp | 2.10 / 1.00 | 16.1% | 0.325 | 0.3252 | `Useful` / `SC 0.325 PC 0.325` | TIER_X_OVER_2_CATEGORIES |
| `QPWoMWAQ` | news | 3.48bp | 2.71 / 1.13 | 28.2% | 0.634 | 0.6336 | `Useful` / `SC 0.634 PC 0.634` | TIER_X_OVER_2_CATEGORIES |

## 3. 各类别 Top 可优化近线因子（下轮 Stage 3–4 优先精修池，全量 499 条见 JSON）

### institutions（近线 `70` 条）
| Alpha ID | Sh / Fit | Margin | TO | 失败项 | 设置 | 建议下轮优化动作 |
|---|---|---:|---:|---|---|---|
| `88GWaR3V` | 1.42 / 0.77 | 10.88bp | 6.8% | `PPA_ONLY` | `FAST d=5 mt=ON` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `RR5x2Eb1` | 1.41 / 0.77 | 13.63bp | 5.5% | `PPA_ONLY` | `FAST d=20 mt=ON` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `YPl321xw` | 1.41 / 0.77 | 12.54bp | 5.9% | `PPA_ONLY` | `FAST d=5 mt=ON` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `np6GZvdM` | 1.41 / 0.77 | 12.08bp | 6.1% | `PPA_ONLY` | `FAST d=10 mt=ON` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `O06dbANg` | 1.41 / 0.77 | 12.06bp | 6.2% | `PPA_ONLY` | `FAST d=5 mt=ON` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `6XG6RQqP` | 1.39 / 0.82 | 14.30bp | 6.2% | `PPA_ONLY` | `REVE d=5 mt=ON` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `58GKaEgo` | 1.38 / 0.76 | 15.13bp | 5.0% | `PPA_ONLY` | `FAST d=5 mt=ON` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `kq8pnMmP` | 1.37 / 0.81 | 16.00bp | 5.4% | `PPA_ONLY` | `REVE d=10 mt=ON` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |

### socialmedia（近线 `62` 条）
| Alpha ID | Sh / Fit | Margin | TO | 失败项 | 设置 | 建议下轮优化动作 |
|---|---|---:|---:|---|---|---|
| `Jj3kl92x` | 2.19 / 1.05 | 4.58bp | 16.1% | `IS_LADDER_SHARPE` | `STAT d=5 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |
| `XgNO1ab0` | 2.16 / 0.64 | 1.77bp | 49.2% | `LOW_FITNESS` | `FAST d=0 mt=OFF` | single-layer decay=5/10 or ts_target_tvr_decay(target_tvr=0.08..0.10) |
| `kq8MRlg8` | 2.13 / 1.33 | 8.63bp | 11.3% | `IS_LADDER_SHARPE` | `FAST d=5 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |
| `P0PbEMrE` | 2.12 / 1.31 | 8.46bp | 11.3% | `IS_LADDER_SHARPE` | `FAST d=5 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |
| `E5m2kQv1` | 2.10 / 0.57 | 1.50bp | 51.3% | `LOW_FITNESS` | `SLOW d=0 mt=OFF` | single-layer decay=5/10 or ts_target_tvr_decay(target_tvr=0.08..0.10) |
| `legYxXAn` | 2.09 / 1.30 | 8.90bp | 10.8% | `IS_LADDER_SHARPE` | `FAST d=0 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |
| `omPX2dGJ` | 2.08 / 1.24 | 7.56bp | 11.7% | `IS_LADDER_SHARPE` | `FAST d=10 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |
| `E5m2kQp1` | 2.08 / 0.58 | 1.54bp | 50.6% | `LOW_FITNESS` | `SLOW d=0 mt=OFF` | single-layer decay=5/10 or ts_target_tvr_decay(target_tvr=0.08..0.10) |

### macro（近线 `40` 条）
| Alpha ID | Sh / Fit | Margin | TO | 失败项 | 设置 | 建议下轮优化动作 |
|---|---|---:|---:|---|---|---|
| `legN7p0n` | 2.36 / 0.96 | 3.33bp | 24.5% | `LOW_FITNESS` | `SLOW d=0 mt=OFF` | single-layer decay=5/10 or ts_target_tvr_decay(target_tvr=0.08..0.10) |
| `pwWpkgzv` | 2.13 / 1.04 | 4.74bp | 14.7% | `IS_LADDER_SHARPE` | `STAT d=0 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |
| `9qG39azq` | 2.10 / 1.29 | 8.10bp | 11.6% | `IS_LADDER_SHARPE` | `FAST d=0 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |
| `1YG2R5mQ` | 1.98 / 1.01 | 5.41bp | 12.1% | `IS_LADDER_SHARPE` | `STAT d=0 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |
| `XgNx1zk0` | 1.94 / 1.00 | 6.01bp | 11.2% | `IS_LADDER_SHARPE` | `STAT d=5 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |
| `E5mMqrdP` | 1.93 / 1.14 | 10.22bp | 8.6% | `IS_LADDER_SHARPE` | `FAST d=10 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |
| `78G2a0lL` | 1.90 / 1.12 | 6.98bp | 12.4% | `IS_LADDER_SHARPE` | `REVE d=0 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |
| `ZYX12q1Y` | 1.87 / 1.10 | 7.51bp | 11.4% | `IS_LADDER_SHARPE` | `REVE d=0 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |

### insiders（近线 `44` 条）
| Alpha ID | Sh / Fit | Margin | TO | 失败项 | 设置 | 建议下轮优化动作 |
|---|---|---:|---:|---|---|---|
| `KPV2Mr01` | 2.14 / 1.31 | 10.91bp | 8.6% | `IS_LADDER_SHARPE` | `FAST d=0 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |
| `akR8d71w` | 2.05 / 1.37 | 11.53bp | 9.7% | `IS_LADDER_SHARPE` | `COUN d=5 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |
| `legNZEjn` | 2.04 / 1.24 | 8.87bp | 10.4% | `IS_LADDER_SHARPE` | `REVE d=5 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |
| `1YG25Oxz` | 2.04 / 1.05 | 5.26bp | 13.3% | `IS_LADDER_SHARPE` | `STAT d=5 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |
| `9qG232Nx` | 2.03 / 1.02 | 5.03bp | 13.9% | `IS_LADDER_SHARPE` | `STAT d=0 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |
| `mLKlkdj2` | 2.01 / 1.15 | 6.55bp | 14.7% | `IS_LADDER_SHARPE` | `COUN d=5 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |
| `vRY7Obbz` | 1.98 / 1.23 | 14.06bp | 6.9% | `IS_LADDER_SHARPE` | `FAST d=5 mt=ON` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |
| `kq8pN11K` | 1.96 / 1.13 | 11.12bp | 7.5% | `IS_LADDER_SHARPE` | `FAST d=5 mt=ON` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |

### news（近线 `70` 条）
| Alpha ID | Sh / Fit | Margin | TO | 失败项 | 设置 | 建议下轮优化动作 |
|---|---|---:|---:|---|---|---|
| `3qGmXg90` | 1.72 / 0.97 | 11.43bp | 7.0% | `PPA_ONLY` | `FAST d=10 mt=ON` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `O06dNK7q` | 1.69 / 0.95 | 9.92bp | 7.9% | `PPA_ONLY` | `FAST d=5 mt=ON` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `O06dNKrq` | 1.58 / 0.90 | 11.60bp | 7.0% | `PPA_ONLY` | `COUN d=5 mt=ON` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `A1Lz5EGE` | 1.56 / 0.55 | 2.52bp | 32.8% | `PPA_ONLY` | `COUN d=0 mt=OFF` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `1YGKR0Xm` | 1.42 / 0.53 | 2.73bp | 26.9% | `PPA_ONLY` | `COUN d=0 mt=OFF` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `2rG2MG26` | 2.45 / 0.92 | 2.82bp | 29.9% | `LOW_FITNESS` | `STAT d=0 mt=OFF` | single-layer decay=5/10 or ts_target_tvr_decay(target_tvr=0.08..0.10) |
| `np6XRdb3` | 2.22 / 1.15 | 5.38bp | 21.0% | `IS_LADDER_SHARPE` | `COUN d=0 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |
| `88G2bOYo` | 2.22 / 1.06 | 4.52bp | 16.6% | `IS_LADDER_SHARPE` | `STAT d=5 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |

### sentiment（近线 `57` 条）
| Alpha ID | Sh / Fit | Margin | TO | 失败项 | 设置 | 建议下轮优化动作 |
|---|---|---:|---:|---|---|---|
| `j2VMb6zQ` | 1.31 / 0.86 | 19.49bp | 5.6% | `PPA_ONLY` | `COUN d=5 mt=OFF` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `np6XvZKz` | 2.21 / 0.98 | 3.91bp | 21.3% | `LOW_FITNESS` | `SLOW d=0 mt=OFF` | single-layer decay=5/10 or ts_target_tvr_decay(target_tvr=0.08..0.10) |
| `legNla9N` | 2.18 / 0.96 | 3.89bp | 21.2% | `LOW_FITNESS` | `SLOW d=0 mt=OFF` | single-layer decay=5/10 or ts_target_tvr_decay(target_tvr=0.08..0.10) |
| `LL82Mg7M` | 2.18 / 0.93 | 3.62bp | 22.5% | `LOW_FITNESS` | `SLOW d=0 mt=OFF` | single-layer decay=5/10 or ts_target_tvr_decay(target_tvr=0.08..0.10) |
| `xAlE6L2W` | 2.17 / 1.01 | 4.35bp | 24.2% | `IS_LADDER_SHARPE` | `COUN d=0 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |
| `1YG2dWPJ` | 2.14 / 0.91 | 3.58bp | 22.5% | `LOW_FITNESS` | `SLOW d=0 mt=OFF` | single-layer decay=5/10 or ts_target_tvr_decay(target_tvr=0.08..0.10) |
| `78GrnkPL` | 2.13 / 1.32 | 8.85bp | 10.8% | `IS_LADDER_SHARPE` | `FAST d=5 mt=OFF` | group_zscore/rank(subindustry) + ts_mean(22) + FAST/SNF/CTY neut |
| `zqALrEp1` | 2.07 / 0.96 | 4.29bp | 16.9% | `LOW_FITNESS` | `STAT d=0 mt=OFF` | single-layer decay=5/10 or ts_target_tvr_decay(target_tvr=0.08..0.10) |

### earnings（近线 `31` 条）
| Alpha ID | Sh / Fit | Margin | TO | 失败项 | 设置 | 建议下轮优化动作 |
|---|---|---:|---:|---|---|---|
| `KPVAr0Aj` | 1.65 / 0.93 | 13.79bp | 5.8% | `PPA_ONLY` | `FAST d=10 mt=ON` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `kq8pg76l` | 1.65 / 0.93 | 12.57bp | 6.3% | `PPA_ONLY` | `FAST d=5 mt=ON` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `1YGRgmeW` | 1.63 / 0.98 | 12.18bp | 7.5% | `PPA_ONLY` | `FAST d=20 mt=OFF` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `omPkev35` | 1.54 / 1.07 | 19.05bp | 6.4% | `PPA_ONLY` | `COUN d=5 mt=OFF` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `ZYX9p00Q` | 1.54 / 1.07 | 19.05bp | 6.4% | `PPA_ONLY` | `COUN d=5 mt=OFF` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `omPXK6LE` | 1.50 / 1.04 | 18.83bp | 6.3% | `PPA_ONLY` | `COUN d=0 mt=OFF` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `MPgvaEOn` | 1.50 / 0.89 | 14.58bp | 6.1% | `PPA_ONLY` | `FAST d=10 mt=ON` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `omPkev9k` | 1.50 / 0.94 | 14.26bp | 6.9% | `PPA_ONLY` | `CROW d=5 mt=OFF` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |

### imbalance（近线 `125` 条）
| Alpha ID | Sh / Fit | Margin | TO | 失败项 | 设置 | 建议下轮优化动作 |
|---|---|---:|---:|---|---|---|
| `LL8zw1we` | 2.25 / 0.96 | 3.65bp | 21.5% | `PPA_ONLY` | `STAT d=0 mt=OFF` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `qM5GplJv` | 2.13 / 0.86 | 3.29bp | 22.3% | `PPA_ONLY` | `STAT d=0 mt=OFF` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `E5mzMExJ` | 1.98 / 0.68 | 2.39bp | 28.2% | `PPA_ONLY` | `STAT d=0 mt=OFF` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `vRYZ2Y63` | 1.94 / 0.99 | 5.25bp | 19.1% | `PPA_ONLY` | `SUBI d=2 mt=OFF` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `xAlV1qpq` | 1.92 / 0.90 | 4.40bp | 23.8% | `PPA_ONLY` | `SUBI d=0 mt=OFF` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `e71GZVvl` | 1.92 / 0.89 | 4.30bp | 21.0% | `PPA_ONLY` | `CROW d=0 mt=OFF` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `GrQzNLxO` | 1.92 / 0.66 | 2.35bp | 28.1% | `PPA_ONLY` | `STAT d=0 mt=OFF` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
| `pwWxvmbb` | 1.89 / 0.99 | 5.48bp | 16.9% | `PPA_ONLY` | `CROW d=2 mt=OFF` | 3-way orthogonal boost + light decay=5 to lift Sh>=1.58 & Fit>=1.0 |
