# 四大地区（GLB / EUR / USA / ASI）全量可优化因子排队清单（2026-12-15）

> **实战手册与全区 `Useful` 总账**：分类优化手法、避坑红线与最新 16 条纯 `SC<=0.60` `Useful`（+25 条 `SC60_BACKUP`）清单见 [ALPHA_OPTIMIZATION_PLAYBOOK.md](file:///c:/Wq/WorldQuant%20Brain/docs/整理与研究/workflow/ALPHA_OPTIMIZATION_PLAYBOOK.md)。  
> **编制原则**：全库无遗漏盘点 `wq_v2_ledger.db` 近 14 天全部可优化 FULL 因子，按「距离落地最近 & 未点亮金字塔优先」分为 **Tier-A (`PC_RESCUE`, 27 个)**、**Tier-B (`1-FAIL` 临门一脚, 30 个)**、**Tier-C (`0-FAIL` 减法提质/冲双 2, 30 个)**。  
> **执行纪律（2026-12-15 升级）**：
> 1. **3 大方向 × 6–8 个大胆假设/轮**：每轮最多锁定 3 个大方向因子，每个方向给出 6–8 个不同轴的变体（大胆假设、小心求证，贴合 6/8 并发批次）。
> 2. **单因子最多优化 4 轮（而非 2 轮）**：以前一个因子一般只优化 2 轮就停手，现升级为**单因子给足最多 4 轮不同轴迭代**（第 1 轮先减法/中性化/decay → 第 2 轮非线性压缩 `tail25`/`signed_power` 或时间窗平滑 → 第 3 轮跨腿/正交腿替换或 Tiger-04 残差 → 第 4 轮精细组合与双 2/降 PC 冲刺），不因前 1–2 轮未过就轻言放弃；并记录每个因子的已跑轮次（`R1/4` ~ `R4/4`）。

---

## 一、Tier-A：`PC_RESCUE` 全量排队（27 个 · 全部 0-FAIL + SC PASS，仅差 `PC < 0.70`）

> **最高优先级**：离直接打标 `Useful` 只差把 `PC` 压穿 `0.70`。按 `PC` 距 `0.70` 缺口与未点亮倍率排序：

| 队序 | Alpha ID | 地区 | 类别（★=未点亮） | Sharpe | Fitness | TVR | Margin | 当前设置 | SC | 当前 PC | 缺口 | 计划优化手法 & 状态 |
|---:|---|---|---|---:|---:|---:|---:|---|---:|---:|---:|---|
| **A-01** | `E5NNYqp9` | GLB | `[model, other]` | 2.53 | 1.75 | 24.2% | 9.62 bp | `COUNTRY d=0` | 0.625 | **0.7118** | **0.012** | ✅ **同簇已提交 OS**：`MPdvX6br` (`SC 0.543 PC 0.682 Useful`) 已入 `OS`，原表达式 `E5NNYqp9` (`SC=0.976`) 与 `mLdEqb12` (`SC=0.737`) 均与 `OS` 撞车；正交后继改由 **`B-01 zqgl5XeO` (`SC=0.508`)** 接棒（第 11 轮在跑） |
| **A-02** | `WjYxmdWd` | EUR | `[earnings★, model]` | 1.65 | 1.08 | 11.7% | 9.12 bp | `RAM d=0` | 0.600 | **0.7295** | **0.030** | ❌ **已退库（结构性封顶）**：`R3/4` (`S3-R9-EUR-A02-WJYX-R3OF4`) 已恢复 `nanHandling=ON`，经累计 >25 个 `maxTrade=ON` 变体，最优 `pwMqApKj` (`FAST d=0`) 仅 `1.61/0.97/Lad 0.99`（基线 `1.65/1.08` 依赖 `mt=OFF`），止损转向 `B-04`/`B-06`/`B-07`！ |
| **A-03** | `1YOAwX9k` | GLB | `[fundamental, other]` | 1.96 | 1.47 | 8.5% | 16.68 bp | `COUNTRY d=10` | 0.437 | **0.7380** | **0.038** | 同簇已由 `6XZ50alp` (`15.02bp Useful`) / `omRxR3d6` (`14.43bp Useful`) 接棒 ✅ |
| **A-04** | `d5YrjbVw` | GLB | `[fundamental, other]` | 2.05 | 1.63 | 9.1% | 17.48 bp | `COUNTRY d=10` | 0.452 | **0.7393** | **0.039** | 同簇已由 `6XZ50alp` / `omRxR3d6` 升级 ✅ |
| **A-05** | `kqvvbedO` | GLB | `[fundamental, other]` | 2.04 | 1.63 | 9.0% | 17.86 bp | `COUNTRY d=10` | 0.452 | **0.7400** | **0.040** | ✅ **已完成**：衍生 `XgVA7bQz` (`Useful`, `M=12.41bp`, `PC=0.666`) |
| **A-06** | `VkZb7a98` | GLB | `[fundamental, other]` | 2.10 | 1.75 | 9.5% | 18.36 bp | `COUNTRY d=10` | 0.461 | **0.7433** | **0.043** | ✅ **已完成**：切 `RAM d=10` → **`kqvzv1Ak` (`Useful`, S 2.32/F 1.80/M 12.71bp, SC 0.466 PC 0.660)** |
| **A-07** | `3q113gbz` | GLB | `[fundamental, other]` | 1.93 | 1.51 | 6.8% | **22.54 bp** | `COUNTRY d=10` | 0.425 | **0.7456** | **0.046** | ✅ **已完成**：切 `RAM d=10` → **`omRxR3d6` (`Useful`, M 14.43bp, PC 0.669)** + **`6XZ50alp` (`Useful`, M 15.02bp, SC 0.440 PC 0.661)**！ |
| **A-08** | `1YO8RAoQ` | GLB | `[fundamental, other]` | 2.17 | 1.69 | 13.6% | 12.17 bp | `COUNTRY d=5` | 0.535 | **0.7458** | **0.046** | 纯减法版，切 `RAM d=5/10`（待重测避开未观测） |
| **A-09** | `akeeMwe2` | GLB | `[fundamental, other]` | 2.17 | 1.71 | 13.5% | 12.46 bp | `COUNTRY d=5` | 0.482 | **0.7570** | **0.057** | 切 `RAM d=5`（与 A-03~08 同簇，按 Margin 择优） |
| **A-10** | `JjooYnQO` | GLB | `[fundamental, other]` | 2.12 | 1.71 | 10.2% | 16.03 bp | `COUNTRY d=0` | 0.462 | **0.7577** | **0.058** | 切 `RAM d=0/5`（同簇备选） |
| **A-11** | `N1LdOdrg` | GLB | `[model, other]` | 2.28 | 1.49 | 22.2% | 8.56 bp | `COUNTRY d=5` | 0.507 | **0.7691** | **0.069** | 纯减法升至 `RR9Ovnpg` (M 13.17bp)；待试 `RAM`+`tail25` |
| **A-12** | `0mxzkZeq` | ASI | `[imbalance★]` | 2.86 | 1.23 | 25.8% | 3.68 bp | `SUBINDUSTRY d=0` | 0.527 | **0.7809** | **0.081** | **已跑 `R1/4` (`SC_PASS`)**：`0mx1r1zv` (`RAM d=2`, `SC 0.438 PC 0.793`)；双腿版已由 **B-14 `O0RlXG3Y`/`ake59101`/`9q8NOpe2` 3/3 `Useful`** 打穿！ |
| **A-13** | `O0RXGlad` | GLB | `[fundamental, other]` | 1.90 | 1.50 | 9.1% | 16.96 bp | `COUNTRY d=10` | 0.425 | **0.7837** | **0.084** | 同簇已由 `6XZ50alp` / `omRxR3d6` 升级 ✅ |
| **A-14** | `XgVdkXM5` | GLB | `[model, other]` | 2.16 | 1.90 | 12.3% | **15.78 bp** | `COUNTRY d=5` | 0.534 | **0.7901** | **0.090** | **已跑 `R1/4` (`SC_PASS`)**：`leEoMVOA` (`tail25 COUNTRY d=5`, M 15.85bp, EMEA 1.25, `SC 0.393 PC 0.801`)，待 `R2/4` 换副腿/TIGER-04 |
| **A-15** | `d5YROZ1J` | ASI | `[imbalance★]` | 2.56 | 1.32 | 16.0% | 5.29 bp | `SUBINDUSTRY d=0` | 0.535 | **0.7915** | **0.092** | 同 ASI `imbalance5` 簇，优先看 `0mx1r1zv` PC 或换双腿融合 |
| **A-16** | `JjovxGQn` | ASI | `[imbalance★]` | 2.58 | 1.35 | 15.5% | 5.49 bp | `SUBINDUSTRY d=5` | 0.535 | **0.7941** | **0.094** | 同 A-15 |
| **A-17** | `qMO6WN0O` | ASI | `[imbalance★]` | 2.35 | 1.30 | 11.8% | 6.48 bp | `SUBINDUSTRY d=10` | 0.515 | **0.7952** | **0.095** | 同 A-15 |
| **A-18** | `RR9gNMno` | GLB | `[other]` | 2.84 | 1.10 | 48.2% | 2.97 bp | `SUBINDUSTRY d=0` | 0.629 | **0.8024** | **0.102** | 单字段极简模板，需配低拥挤第二腿 + `d=5~10` 降 PC |
| **A-19** | `xAVpwKnN` | EUR | `[news★, risk]` | 1.72 | 1.01 | 7.1% | 12.12 bp | `FAST d=5` | 0.442 | **0.8031** | **0.103** | ❌ **已跑满 `R4/4` 止损**：`R12` 测 De Morgan/`tail25`/`mdl39`/`ci` 最优 `rKN1ApNd` (`FAST d=5 tail25`) 达 `1.73/0.98/11.59bp`（距 `F=1.0` 差 `0.02`），`xA2KROVw` `1.69/0.95`，替换副腿均掉回 `F<1.0`，结束 4 轮 |
| **A-20** | `N1LRZppo` | ASI | `[imbalance★]` | 2.84 | 1.57 | 15.4% | 6.11 bp | `COUNTRY d=3` | 0.474 | **0.8135** | **0.114** | 同 A-15 |
| **A-21** | `O0Rx3p9R` | ASI | `[imbalance★]` | 2.71 | 1.41 | 16.5% | 5.42 bp | `COUNTRY d=4` | 0.550 | **0.8142** | **0.114** | 同 A-15 |
| **A-22** | `1YOzxz8z` | ASI | `[imbalance★]` | 2.93 | 1.29 | 25.1% | 3.85 bp | `COUNTRY d=0` | 0.544 | **0.8143** | **0.114** | 同 A-15 |
| **A-23** | `npm57d9d` | GLB | `[fundamental, other]` | **2.42** | **2.14** | 9.0% | **21.77 bp** | `COUNTRY d=10` | 0.441 | **0.8184** | **0.118** | 🔥 **双 2 核弹 (`R9B` 回收 · `R10` 转战正交 `min()` 簇)**：`S3-R9B` (`3+3` 安全拆分 `6/6` 跑通!) 得 `QPN1XNXG` (`2.54/2.08/13.46bp, EMEA 0.94 WARN`) 与 `QPN1XNdG` (`2.50/2.06, EMEA 0.90 FAIL`)，确认 `reverse(min(reverse()))` 在 `RAM` 下 `EMEA<=0.94`；**第 10 轮改锚定已证 `EMEA 1.12-1.18 PASS` 且 `PC=0.6655 Useful` 的正向 `min()` 簇 (`kqvzv1Ak 2.32/1.80, 12.71bp`)，叠加 `sp1.5/2.0/2.5 + tail25/30 + t=0.08` 冲双 2 `Useful`！** |
| **A-24** | `P0xOVppJ` | ASI | `[imbalance★]` | 2.59 | 1.41 | 14.2% | 5.96 bp | `COUNTRY d=6` | 0.542 | **0.8186** | **0.119** | 同 A-15 |
| **A-25** | `kqv6egLO` | EUR | `[news★, risk]` | 1.76 | 1.01 | 6.5% | 12.74 bp | `FAST d=10` | 0.460 | **0.8192** | **0.119** | ❌ **已跑满 `R4/4` 止损**：与 `A-19` 同族，`R12` 全部 `mt=ON` 替换副腿/De Morgan 均 `F<=0.98`，4 轮结案 |
| **A-26** | `783Rqk1Z` | EUR | `[news★, risk]` | 1.76 | 1.03 | 7.0% | 12.25 bp | `FAST d=5` | 0.450 | **0.8381** | **0.138** | 同 A-25 |
| **A-27** | `MPd1216k` | GLB | `[other]` | **2.35** | **2.18** | 14.9% | 17.23 bp | `COUNTRY d=0` | 0.352 | **0.8385** | **0.139** | **双 2 单字段**：必配低拥挤正交第二腿才能压 PC |

---

## 二、Tier-B：`1-FAIL` 临门一脚全量排队（30 个代表家族 · 全部 S >= 1.96）

> **第二优先级**：只差最后 1 项体检（很多仅差 `0.01~0.06`！），且包含大量 **EUR 未点亮类别（`sentiment`/`macro`/`socialmedia`/`insiders`/`news`）**！

| 队序 | Alpha ID | 地区 | 数据集 / 主字段（★=未点亮） | S / F / TVR / M | 当前设置 | 唯一失败项 | 缺口 | 计划单轴突破手法 |
|---:|---|---|---|---:|---|---|---|---|
| **B-01** | `zqgl5XeO` | GLB | `dl_riskfree_returns / q2b_20d` | 2.17 / 1.73 / 13.7% / 12.8bp | `COUNTRY d=5` | `IS_LADDER_SHARPE:1.58` | **差 0.01!** | ✅ **`R1/4` 首战通关 (`0-FAIL`)**：`d=5→3` 产出 **`KP5K82g1`** (`2.21/1.67/11.46bp`) 与 **`mL0PzlK5`** (`2.22/1.67/11.30bp`) 双双过 `ra_hard`，已入 `15:05 CST` 独占 PC 验真清单！ |
| **B-02** | `RR55m1Ed` | EUR | `techindi_model / prob_4q_b0` | 2.10 / **0.99** / 27.6% / 4.5bp | `COUNTRY d=2` | `LOW_FITNESS:0.99` | **差 0.01!** | `d=2→5` 降 TVR 直接过 `F>1.0` |
| **B-03** | `rK00Kwrj` | EUR | `techindi_model / prob_4q_b0` | 2.23 / 1.05 / 30.3% / 4.4bp | `COUNTRY d=2` | `IS_LADDER_SHARPE:1.57` | **差 0.02!** | `d=2→4` 或减法去嵌套 |
| **B-04** | `np6XvZKz` | EUR | `mix_sentiment27★ / snt27_relpopularity1` | 2.21 / **0.98** / 21.3% / 3.9bp | `SLOW d=0` | `LOW_FITNESS:0.98` | **差 0.02!** | **已跑 `R3/4` (`S3-R10-EUR-B04`)**：`1YlqVgPm` (`snt27 + method1, FAST d=2, nan=ON`) 抬至 **`S=1.51 / F=0.82 / M=12.54bp`**（`snt27 + mws59` 仅 `0.74`）；待 `R4/4` 换强副腿冲 `S>=1.58 & F>=1.0` |
| **B-05** | `KPvAg7wx` | GLB | `dl_riskfree_returns / prob1_20d` | 2.29 / 1.68 / 14.8% / 10.8bp | `RAM d=3` | `IS_LADDER_SHARPE:1.56` | **差 0.03!** | `d=3→5` 或纯减法（待排） |
| **B-06** | `QPWAmXGM` | EUR | `mix_socialmedia★ / entity_employee_count` | 1.98 / 1.17 / 10.9% / 7.9bp | `FAST d=0` | `IS_LADDER_SHARPE:1.56` | **差 0.03!** | **已跑 `R1/4` (`S3-R10-EUR-B06`)**：纯 2 类 `wp28OpE5` (`imb5 + emp`, `FAST d=2`) 达 `1.31/0.64`，`YPEjnPvv` (`mdl39 + emp`) `1.16/0.61`；待 `R2/4` 换强副腿/平滑 |
| **B-07** | `legN7p0n` | EUR | `mix_macro27★ / mcr27_normalizedflag` | 2.36 / **0.96** / 24.5% / 3.3bp | `SLOW_AND_FAST d=0` | `LOW_FITNESS:0.96` | **差 0.04!** | **已跑 `R3/4` (`S3-R11-EUR-B07`)**：纯 2 类最优 `9qdza08q` (`mdl39 + mcr27`, `FAST d=2`, `1.41/0.83/14.56bp`)，其余 `imb5`/`snt2` 仅 `0.99-1.36` |
| **B-08** | `KPV2Mr01` | EUR | `mix_insiders★ / significant_value_4` | 2.14 / 1.31 / 8.6% / 10.9bp | `FAST d=0` | `IS_LADDER_SHARPE:1.54` | **差 0.05!** | **已跑 `R1/4` 强进展！**：纯 2 类 `mt=ON` 首战 **`N1JXpbMp`** (`imb5 × sig4`, `FAST d=2`) 达 **`S=1.76 / F=0.99 / M=8.45bp`**（距 `F=1.0` 仅差 `0.01`！），**`omJ1KNOk`** (`rsk70 × sig4`) `3Y Ladder=1.49`（仅差 `0.09`）；`R15` 已排 `R2/4` 联动 `B-12` (`sentiment_weighting_method2 × sig4`) |
| **B-09** | `58G5K0Pz` | EUR | `news59★ / imb5_score` | 2.16 / 1.10 / 21.8% / 5.2bp | `COUNTRY d=0` | `IS_LADDER_SHARPE:1.54` | **差 0.05!** | **EUR 未点亮 `news 1.4x`**：`d=0→3/5` |
| **B-10** | `pwWpkgzv` | EUR | `mix_macro27★ / mcr27_normalizedflag` | 2.13 / 1.04 / 14.7% / 4.7bp | `STATISTICAL d=0` | `IS_LADDER_SHARPE:1.53` | **差 0.06!** | 换合规中性化 + `d=2` |
| **B-11** | `QPOwnm6W` | GLB | `dl_riskfree_returns / prob0_60d` | 2.24 / 1.73 / 17.3% / 11.9bp | `COUNTRY d=5` | `LOW_GLB_EMEA_SHARPE:0.94` | **差 0.06!** | ❌ **`R12` 证伪**：`2rX1JYLY` (`RAM d=8`, `2.42/1.72`)、`88EmnwQz` (`COUNTRY d=3`, `2.28/1.66`) 3/3 仍卡 `LOW_GLB_EMEA_SHARPE`，结构性 EMEA 偏弱 |
| **B-12** | `vRY7Obbz` | EUR | `mix_insiders★ / 3w_imbe` | 1.98 / 1.23 / 6.9% / 14.1bp | `FAST d=5` | `IS_LADDER_SHARPE:1.52` | **差 0.07!** | 调 `d=2` 或去多余嵌套 |
| **B-13** | `2rG2MG26` | EUR | `news59★ / mws59_event_time_value` | 2.45 / 0.92 / 29.9% / 2.8bp | `STATISTICAL d=0` | `LOW_FITNESS:0.92` | 差 0.08 | `d=0→5` 降 TVR 提 F 过 1.0 |
| **B-14** | `9q876RQ1` | ASI | `fundamental44 / fnd44_factor_benford` | **3.04** / **1.89** / 12.8% / 7.8bp | `FAST d=0` | `ROBUST_UNIV:2.69` | ✅ **已完成** | ✅ **3/3 全中 `Useful`！** 改 `country*industry` (`ci`) 3/3 过稳健宇宙：**`O0RlXG3Y`** (`COUNTRY d=3`, **M 11.74bp, PC 0.668 `Useful`**)、**`ake59101`** (`FAST d=2`, **S 2.91/F 1.78, PC 0.673 `Useful`**)、**`9q8NOpe2`** (`RAM d=2`, **PC 0.614 `Useful`**)！ |
| **B-15** | `A1eovonQ` | ASI | `imbalance5★ / imb5_score` | 2.62 / 1.63 / 11.8% / 8.2bp | `COUNTRY d=0` | `ROBUST_UNIV:2.31` | 已证需 `ci` | 已由 `0mx1r1zv` (`ci` + `RAM d=2`, 0-FAIL) 接棒 |
| **B-16~30** | `88G2bOYo`, `xAlE6L2W`, `Jj3kl92x`, `kq8pN11K`, `YPl96lOJ`, `A1LLovRX`, `9qGGzx9x`, `zqAAnV6K`, `blxxYgjK`, `2rGG398P`, `LL88Gpm6`, `XgNVgEo1`, `XgNO1ab0`, `58G2ajrN`, `A1emOaee` | EUR / ASI | `news59` / `sentiment27` / `socialmedia` / `insiders` / `techindi_model` / `risk60` | S 1.96~3.04 | 见全库清单 | `IS_LADDER` / `LOW_SUB_UNIV` / `LOW_FITNESS` / `LOW_ASI_JPN` | 缺口 0.1~0.5 | 排在 B-01~B-14 之后，按需补全字段类别元数据后以「先减后加」推进 |

---

## 三、Tier-C：`0-FAIL` 减法提质 / 冲双 2 / 降换手排队（30 个代表家族）

| 分组 | 代表 Alpha ID | 地区 | 数据集 / 类别 | S / F / TVR / M | 优化目标 |
|---|---|---|---|---:|---|
| **C-1 冲双 2 (`F>2.0`)** | `E5NNYLQK`, `KPvvqQgz`, `1YOrd6vX`, `zqglmXao` | GLB | `global_seasonal_model × dl_riskfree_returns` | S 2.38~3.29 / F 1.60~1.92 / TVR 23~29% | ✅ **`R12` De Morgan + `RAM` 破 SC 撞车！**：`GrKqM7b0` (`RAM d=12`, **`S=2.65/F=1.84/M=9.59bp`, `0-FAIL`, `SC=0.6288 < 0.65`** 已即时打标 `SC_PASS`，入 `15:05 CST` PC 验真清单)；`78vka2Nx` (`COUNTRY d=12`, `SC=0.6870`) 已打标 `SC_IS_HIGHT` 放弃 |
| **C-2 GLB 换手过重** | `783e16j5`, `88VMQP3v`, `Wj3vPRVo`, `783eZrzO` | GLB | `global_seasonal_model` / `dl_riskfree_returns` | S 1.76~2.84 / TVR 13~64% | 纯减法 + `COUNTRY/RAM d=5~10` |
| **C-3 ASI 双类组合** | `YP8gVVEA` | ASI | `imbalance5★ + fundamental44` | S 2.67 / F 1.56 / TVR 12.4% / M 6.9bp | ✅ **已在 `OS`（已提交）**，结案 |
| **C-4 EUR 多类别 0-FAIL** | `legNd797` (`news★`), `omPkYLwl` (`insiders★`), `gJr0mkMl` (`macro★`), `ZYX9ZJzY` (`socialmedia★`), `3qG2R0vQ` (`sentiment★`), `pwWpln7o` (`earnings★`), `0mGaKVz1` (`institutions★`), `O06zdPl1`, `wpNNaEN1`, `GrQ726rO`, `3qGmXg90`, `XgN3nJY0` | EUR | 多类未点亮组合 | S 1.65~2.82 / F 0.97~1.49 | 拆 3 类为合规 2 类 + 减法去冗余 `group_zscore` + 扫 `d=2~5` |
| **C-5 USA 高换手未点亮** | `VkZMoAww` (`news_sentiment_dl★`), `9q8lmoje`/`GrX9YEXG`/`kqvY0dpP`/`58rrkK2N`/`blJrEWEp`/`MPdZ7deL` (`shortinterest29`), `rK9KaKq8` (`earnings★`), `vRZPrgAa` (`twitter_sentiment★`) | USA | 未点亮 `sentiment`/`news`/`earnings`/`socialmedia★` + `shortinterest` | S 1.67~1.78 / F 0.49~0.68 / TVR 39~58% | ✅ **`vRZPrgAa` (`socialmedia★`) `R1/4` 首战通关 `0-FAIL`！**：**`JjWVvx3l`** (`signed_power(min(market_relevance_score_16, ts_decay_linear(crq1,44)), 1.5)`, `INDUSTRY d=8 t=0.08`) 达 **`S=1.58 / F=1.18 / T=12.68% / M=11.23bp / SC=0.4729`**，已即时打标 `SC 0.473 PC NA` + `SC_PASS` 并已进入广州 `AUTO-PC-B` 独占 PC 队列！`VkZMoAww` 已 4 轮收官；`shrt29` `R2/4` 封顶 `S=1.47` |

---

## 四、2026-12-15 已完成交付与定时逐批推进排期

### 4.1 今日已完成并自动 `PATCH` 打标的因子总账（截至 `12:20 CST`）
- ✅ **新增 `Useful`（共 7 个，全部 `0-FAIL` + `SC < 0.65` + `PC < 0.70 (ge70=0)`）**：
  - **GLB `[fundamental, other]`（4 个，`RAM d=10` 4/4 全破 PC）**：`6XZ50alp` (**M 15.02bp**, `SC 0.440 PC 0.661`)、`omRxR3d6` (**M 14.43bp**, EMEA 1.18, `SC 0.459 PC 0.669`)、`kqvzv1Ak` (S 2.32/F 1.80, M 12.71bp, `SC 0.466 PC 0.660`)、`0mx1An61` (S 2.40/F 1.77, `SC 0.455 PC 0.641`) —— 加上早先 `XgVA7bQz` (12.41bp) 与独立 `[model, other]` `MPdvX6br` (11.12bp, `SC 0.543 PC 0.682`)。
  - **ASI 未点亮 `[fundamental, imbalance★]`（3 个，`ci` 3/3 全过稳健宇宙并全破 PC）**：`O0RlXG3Y` (**M 11.74bp**, `SC 0.486 PC 0.668`)、`ake59101` (**S 2.91/F 1.78**, `SC 0.472 PC 0.673`)、`9q8NOpe2` (`SC 0.452 PC 0.614`)。
- ✅ **新增 `SC_PASS`（均已自动标注 `SC 0.xxx PC 0.xxx`）**：
  - **GLB 双 2 核弹（距 `Useful` 仅 `ge70=1` / `0.0062`！）**：`vRZW7n1d` (`S 2.60/F 2.09/15.38bp`, **`PC 0.7062`**)、`KPvWAYJz` (`PC 0.7119`)、`E5N9n0VJ` (`S 2.60/F 2.26/16.92bp`, `PC 0.7145`)、`zqgl7w3K` (`19.31bp`, `PC 0.7187`)；以及 `LLE0zgGe` (`COUNTRY`, `22.05bp`, `PC 0.824`)、`3q18Pa90`、`N1LYzgbL`、`leEoMVOA`。
  - **USA 未点亮 `earnings★ 1.3x`（4 轮救活收官）**：`2r93V9Nb` (`F 1.22, M 13.69bp, SC 0.523 PC 0.865`)、`RR9Gx98d` (`F 1.23`)、`zqglEO6d` (`S 1.64, F 1.16`)。
  - **ASI 单字段**：`0mx1r1zv` (`SC 0.438 PC 0.793`)。

### 4.2 当前第 10–11 轮进度（2026-12-15 13:55 CST 更新 · 已开启每 15 分钟自动巡检）
- **第 10 轮已全部收官（22/22 `COMPLETED_FULL` ✅ 零 OOM）**：
  1. **`S3-R10-GLB-D2-KQVMIN3X2`（5/6 `ra_hard PASS`）**：`0mNbnod2` (`p=2.0, d=10, t=0.08`) 达 **`S=2.32 / F=1.85 / R=8.02% / M=12.68bp / EMEA=1.06 PASS`**（`p=2.5` 达 `F=1.85` 饱和且 `EMEA=0.99`），确认正向 `min()` 簇在 `RAM` 下 `F` 封顶 `1.85`（同簇已由 `6XZ50alp 15.02bp Useful` 占领）。
  2. **`S3-R10-EUR-B04-NP6X-R3OF4`**：`1YlqVgPm` (`snt27 + sentiment_weighting_method1`, `FAST d=2`) 抬至 `S=1.51 / F=0.82 / M=12.54bp`（较 `R1 1.39/0.76` 续升），`snt27 + mws59` 仅 `0.74`。
  3. **`S3-R10-EUR-B06-QPWX-R1OF4`**：`wp28OpE5` (`imb5 + emp`, `FAST d=2`) 达 `1.31/0.64`，`YPEjnPvv` (`mdl39 + emp`) `1.16/0.61`。
- **第 11 轮已入队起跑（3 大方向 × 20 FULL，`priority=1`）**：
  1. **`S3-R11-GLB-C1-D2-3X2-20261215`**（`C-1` 双 2 核弹突破，6 FULL `3+3`）：基于 `KPvvqQgz` (`S=3.23/F=1.87/T=29.2%`)、`1YOrd6vX`、`zqglmXao` 改 `group_zscore(..., country)` + `RAM/COUNTRY d=10/12/15` 压 TVR 向 12.5% 拐点直冲 **`Fitness > 2.10` 双 2 `Useful`**。
  2. **`S3-R10-GLB-B01-ZQGL3X2-20261215`**（`B-01 R1/4`, 6 FULL `3+3`）：`zqgl5XeO` (`SC=0.508`, `Ladder=1.58` 仅差 `0.01`) 测 `COUNTRY d=3/5 + tail25` 与 `RAM d=5`。
  3. **`S3-R11-EUR-B07-LEG7-R3OF4-20261215`**（`B-07 R3/4`, 8 FULL）：EUR 未点亮 `macro★ 1.2x` 纯 2 类 + `ts_ir(126) + ci` + `nanHandling="ON"`。

### 4.3 第 12–15 轮自动推进与独占 PC 验真（2026-12-15 15:18 CST 更新）
- **第 14 轮新突破（`USA C-5 vRZPrgAa` 未点亮 `socialmedia★` `R1/4` 直接通关 `0-FAIL`！）**：
  - 🔥 **`JjWVvx3l`** (`signed_power(..., 1.5)`, `INDUSTRY d=8 t=0.08`): **`S=1.58 / F=1.18 / T=12.68% / M=11.23bp / R=7.12% / ra_hard=PASS`**, **`SC=0.4729`** -> 已即时打标 `SC 0.473 PC NA` + `SC_PASS` 并由广州 `AUTO-PC-B` 自动接管独占 PC 验真！
- **独占 PC 状态（`15:04–15:14 CST`）**：
  - BRAIN `/correlations/prod` 处于刚出 `13:00–15:00` 维护窗口后的异步计算态（全员返回空 200 `PENDING_PC_COMPUTING`）；广州守护进程已于 `15:00 CST` 自动生成并串行运行 `AUTO-PC-B-*` 独占 PC 任务（覆盖 `vRpK0AEz`、`0mNbnod2`、`1Ylq6vLm`、`KP5K82g1`、`mL0PzlK5`、`GrKqM7b0`、`JjWVvx3l`），后续定时巡检直接收割 `screen_reads` 已观测 PC 并自动 `PATCH` `Useful` / `SC_PASS`，不再手工暂停抢锁。
  - 已修复 `S3-R15-EUR-B08` 的 `dataset_id`（`insiders → insiders5`）并重投 **`S3-R15B-EUR-B08-INSID-R2OF4-20261215`**（8 FULL）。
- **在跑 / 排队（`priority=1` FIFO）**：`AUTO-PC-B-S3-R12-GLB-C1-ORTHO3X2-001`（收尾）→ `AUTO-PC-B-S3-R14-USA-C5-TWIT-R1OF4-001`（**`JjWVvx3l` USA 未点亮 `socialmedia★`**）→ `S3-R14-GLB-A27-D2ORTHO3X2` (`A-27` 幸存者) → `S3-R15-GLB-C2-D2TVR3X2` (`C-2a` 幸存者)。（已即时撤销落选剪枝族的 `S3-R15B-EUR-B08` 与 `S3-R15B-EUR-C4`）

---

## 五、全量前置剪枝与正交幸存者总账（2026-12-15 16:20 CST · 杜绝重复做工！）

> **执行规则（永久固化 · 2026-12-15 17:35 升级）**：所有待优化种子在进入仿真前，必须先跑**日频收益（`.diff()`）三层前置剪枝**并即时 `PATCH` BRAIN `SC` 标签：
> 1. **OS SC `> 0.60`** → 直接淘汰（不新开优化；此前已优化出可提交的 `0-FAIL` 且 `0.60 < SC < 0.70 & PC < 0.70` 统一打标 **`SC60_BACKUP`** 作为兜底备选池）；
> 2. **与全库 `Useful` 池日频收益相关 `>= 0.68`** → 直接淘汰（避免产出同簇重复）；
> 3. **队内日频收益聚类 `>= 0.68`** → 每簇仅保留 1 个代表种子（优先 `mt=ON` + 高 `Fitness/Sharpe`）。

### 5.1 剪枝统计（59 个剩余种子 → **淘汰 44 个 / 74.6%**，新打标 `SC` **41 个**，仅留 **15 个真·正交幸存者**）
- **OS `SC >= 0.65` / 已入 `OS`/`Useful` 淘汰（16 个）**：`B-02 RR55m1Ed (0.973)`、`B-03 rK00Kwrj (0.945)`、`B-06 QPWAmXGM (0.667)`、`B-08 KPV2Mr01 (0.729)`、`B-17 xAlE6L2W (0.697)`、`B-21 A1LLovRX (0.736)`、`B-22 9qGGzx9x (0.795)`、`B-24 blxxYgjK (0.667)`、`B-25 2rGG398P (0.823)`、`B-27 XgNVgEo1 (0.783)`、`C-4a legNd797 (0.748)`、`C-4b omPkYLwl (0.710)`、`C-4h O06zdPl1 (0.663)`、`C-4g 0mGaKVz1 (Useful)`、`C-4i wpNNaEN1 (OS)`、`C-4l XgN3nJY0 (OS)`。
- **与全库 `Useful` 池日频相关 `>= 0.68` 淘汰（14 个）**：`A-08/09/10` (`0.797–0.833 vs omRxR3d6`)、`B-04 np6XvZKz (0.820 vs np6XlP13)`、`B-07 legN7p0n (0.715 vs RR5vNj1e)`、`B-09 58G5K0Pz (0.714 vs pwWpnYKo)`、`B-10 pwWpkgzv (0.986 vs RR5vNj1e)`、`B-13 2rG2MG26 (0.778 vs QPWoMWAQ)`、`B-16 88G2bOYo (0.758)`、`B-18 Jj3kl92x (0.744)`、`B-20 YPl96lOJ (0.953)`、`C-4c gJr0mkMl (0.972)`、`C-4d ZYX9ZJzY (0.829)`、`C-4e 3qG2R0vQ (0.863)`。
- **队内聚类重复 `>= 0.68` 淘汰（14 个）**：`A-14/B-05/A-18` (`0.718–0.754 vs MPd1216k`)、`C-2b 88VMQP3v (0.822 vs 783e16j5)`、`C-2d 783eZrzO (0.959 vs Wj3vPRVo)`、`C-4k (0.730 vs vRY7Obbz)`、`C-4j (0.986 vs pwWpln7o)`、`C-5b vRZPrgAa (0.715 vs rK9KaKq8)`、`A-15/16/17/21/22/24` (`0.844–0.899 vs N1LRZppo`)。

### 5.2 仅剩 15 个真·正交幸存者（后续只围绕此表推进！）
| 地区 | 队序 | Alpha ID | `mt` | S / F / M | OS SC | `Useful` 池最大日频相关 | 状态 / 优先级 |
|---|---|---|---:|---|---:|---:|---|
| **GLB** | `A-27` | `MPd1216k` | `ON` | `2.35 / 2.18 / 17.2bp` | `0.640` | `0.668 (omRxR3d6)` | ❌ **新规 `SC > 0.60` 淘汰**（不再继续优化） |
| **GLB** | `C-2a` | `783e16j5` / `88VMQP3v` | `ON` | `2.84 / 1.21 / 3.6bp` | `0.619` | `0.239 (omRxR3d6)` | 🏆 **衍生子代全部 `SC <= 0.60` 且已落地全新正交 `Useful`！**：**`RRlRjrez`** (`tail25 RAM d=10 t=0.08`, **`SC=0.520 PC=0.686 Useful`**)；`R19` 另产 2 条双 2 `0-FAIL`（**`blrlkOkp`** `SC 0.582`、**`gJgJOw6g`** `SC 0.583`）+ `E585WY7K` (`SC 0.551`) + `j2P2RWvQ` (`SC 0.580`) 正在实测 PC；原高 SC 母版不再新开优化 |
| **GLB** | `A-11` | `N1LdOdrg` | `ON` | `2.28 / 1.49 / 8.6bp` | `0.507` | `0.345 (omRxR3d6)` | ❌ **R20B/R21 结案**：`gJgJ9xpK` (`COUNTRY d=12`, `16.02bp SC 0.504 PC 0.767`) 与 `qMYMLkP1` (`RAM d=12 sp2`, `PC 0.751`) 均 `PC>0.70`，`npepvXMx` 与 `RRlRjrez` 相关 `0.711` 剪枝 |
| **GLB** | `C-2c` | `Wj3vPRVo` | `ON` | `1.78 / 1.30 / 10.7bp` | `0.358` | `0.268 (omRxR3d6)` | 🏆 **已落地全新超正交 GLB `Useful`！**：`R22/R24` 保留 RAW 切 `RAM d=18` 产出簇冠军 **`0mNOmQw2`** (**`1.92/1.30/10.43bp, SC 0.347, PC 0.614 ge70=0, U=0.248 Useful`**，已升级替代 `KP5PVPXg 8.12bp`)；`COUNTRY d=20` `RRljjnZg` (`15.04bp`) 实测 `PC=0.712 (ge70=1)` 已打标 `PC_IS_HIGHT` |
| **EUR** | `B-12` | `vRY7Obbz` | `ON` | `1.98 / 1.23 / 14.1bp` | `0.438` | `0.518 (pwWpnYKo)` | 🏆 **已落地全新正交 EUR `insiders5★` `Useful`！**：纯 2 类 `[imbalance, insiders★]` `mt=ON` 簇冠军 **`A1r1lzrd`** (`FAST d=5`, **`1.91/1.11/10.08bp, SC 0.453, PC 0.686 ge70=0, U=0.452 Useful`**) + 亚军 `npepgqLl` (`9.24bp, PC 0.689`) / `gJgJ1G2M` (`8.44bp, PC 0.640`) |
| **EUR** | `B-19` | `kq8pN11K` | `ON` | `1.96 / 1.13 / 11.1bp` | `0.594` | `0.570 (pwWpnYKo)` | 同 `B-12` `insiders5★` 簇，已由 `A1r1lzrd` (`10.08bp Useful`) 点亮 ✅ |
| **EUR** | `B-23` | `zqAAnV6K` | `OFF` | `3.02 / 1.49 / 4.9bp` | `0.444` | `0.031 (RR5vNj1e)` | 超正交（需测 `mt=ON`） |
| **EUR** | `C-4f`/`B-26`/`B-29`/`B-28` | `pwWpln7o` / `LL88Gpm6` / `58G2ajrN` / `XgNO1ab0` | `OFF` | `2.07–2.47` | `0.425–0.527` | `0.143–0.664` | 备选（均需测 `mt=ON`） |
| **USA** | `C-5a` | `rK9KaKq8` | `ON` | `1.76 / 0.68 / 3.0bp` | `0.420` | `0.000 (无)` | `R22` (`earnings_chart_dl` 降换手冲 `F>=1.0`) 已入队 `PENDING` |
| **USA** | `C-5c` | `9q8lmoje` | `ON` | `1.78 / 0.55 / 1.9bp` | `0.402` | `0.000 (无)` | 已跑 `R1/R2`，待换强副腿 |
| **ASI** | `A-20` | `N1LRZppo` | `ON` | `2.84 / 1.57 / 6.1bp` | `0.474` | `0.313 (ake59101)` | 6 簇合一唯一代表 |
| **ASI** | `B-30` | `A1emOaee` | `ON` | `1.97 / 0.69 / 2.5bp` | `0.067` | `0.403 (9q8NOpe2)` | ❌ **已跑满 `R4/4` 止损**：最优 `RRlR13jb`/`pwMwPejv` (`2.46/1.10`) 结构性卡在 `IS_LADDER_SHARPE=1.58` |
