# WorldQuant BRAIN D1 因子优化实战手册（言简意赅 · 分类速查）

> **用途**：沉淀 2026-12-14 ~ 12-15 多轮全自动实战中经实盘回测与官方 PC 验证的**可复用优化套路、避坑红线与最新全区可提交 `Useful` 总账**，便于后续人机协作一眼定位“遇到什么问题 → 用什么手法 → 何时止损”。  
> **配套账本**：明细实验对照见 [OPTIMIZATION_LEDGER.json](file:///c:/Wq/WorldQuant%20Brain/docs/agents/OPTIMIZATION_LEDGER.json)（`EFF-74..81` / `INEFF-77..85`），排队池见 [OPTIMIZABLE_ALPHA_BACKLOG.md](file:///c:/Wq/WorldQuant%20Brain/docs/整理与研究/workflow/OPTIMIZABLE_ALPHA_BACKLOG.md)。

---

## 一、起跑前铁律：三层前置剪枝 + 即时打标（省 75% 无效算力）

任何种子在排入优化仿真前，必须按顺序过以下三关（**严禁对累计 PnL 直接算相关，必须用 `.diff()` 日频收益、近 1008 个交易日**）：

1. **OS 自相关关（`SC <= 0.60`）**：用 `LocalSCEngine` 本地算 OS SC，`> 0.60` 直接淘汰，不浪费后续回测与 PC 额度（此前已产出的 `0-FAIL` 且 `0.60 < SC < 0.70 & PC < 0.70` 统一打标 **`SC60_BACKUP`** 留作兜底，绝不混入 `Useful`）。
2. **`Useful` 池日频正交关（`< 0.68`）**：与同地区 BRAIN 全部 `Useful` 算 `.diff()` 日频收益相关，`>= 0.68` 直接淘汰（例：`npepvXMx` 与 `RRlRjrez` 日频相关 `0.711` 被拦截，零 PC 浪费）。
3. **队内去重聚类关（`< 0.68`）**：待优化队列内部两两算日频相关，`>= 0.68` 归为一簇，**每簇仅留 1 个代表**（优先 `maxTrade=ON` + 高 `Fitness/Sharpe`）。实测 59 个种子一次剪掉 44 个（**74.6%**）。
4. **即时 `PATCH` 纪律**：每算完一次 SC，**立刻 `PATCH`** BRAIN `name="SC 0.xxx PC ..."` 与 `tags`（`SC_PASS` / `SC_IS_HIGHT` / `Useful` / `SC60_BACKUP`），避免下次重复计算；严禁触碰 `stage == "OS"`。

---

## 二、按「病症」分类的实证有效手法（对照即用）

| 病症 / 目标 | 首选单轴手法（先易后难） | 实盘验证案例（改前 → 改后） | 适用边界 / 注意事项 |
|---|---|---|---|
| **1. `0-FAIL` 但 `PC = 0.70~0.76` 卡线** | **① `COUNTRY/SUB` 切 `RAM` (`REVERSION_AND_MOMENTUM`)**<br>**② 同 `RAM` 外包 `tail(..., -0.25, 0.25, 0)` + `d=10`** | • GLB `A-06/07`: `COUNTRY` `PC 0.74` → `RAM d=10` **`6XZ50alp`** (`15.02bp, PC 0.661`) / **`omRxR3d6`** (`14.43bp, PC 0.669`)<br>• GLB `C-2`: `RRlJOqbo` (`RAM d=8, PC 0.714`) → 加 `tail25 + d=10` 得 **`RRlRjrez`** (**`PC 0.6860 ge70=0 Useful`**)<br>• GLB `C-2c`: `Wj3vPRVo` (`SUB d=10`) → `RAM d=18` 得 **`0mNOmQw2`** (**`10.43bp, PC 0.6135 ge70=0 Useful`**) | GLB 交付首选 `RAM`；`COUNTRY` 虽能拉高 Margin 但稳定抬高 PC `+0.04~+0.10`（`RRljjnZg` `15.04bp` 实测 `PC 0.712`）。 |
| **2. 换手过高（`TVR > 25%`）导致 `Fitness` / `Margin` 低** | **① 腿内加 `ts_mean(..., 5)`**<br>**② 阶梯拉大 `decay`（`5→10→12→18`）逼近 `12.5%` 拐点** | • GLB `C-2`: `88VMQP3v` (`T=60.8%, F=1.10`) → `ts_mean(5)+d=10` 降到 `T=13.6%, F=1.94, M=14.80bp`<br>• GLB `C-2c`: `KP5PVPXg` (`RAM d=10, 8.12bp`) → `RAM d=18` **`0mNOmQw2`** (`T=10.94%, M=10.43bp`) | **反例**：GLB `subindustry` 截面双腿加 `ts_mean(5)` 或 `d>=22` 会打穿 `EMEA`（跌至 `0.14–0.50`）；高频 1d 单字段纯平滑会杀伤 Sharpe。 |
| **3. 冲双 2（`S > 2.0 & F > 2.0`）或拉高 `Margin`** | **`signed_power(..., 1.5 / 2.0)` + `trunc=0.08` + 合适 `decay`** | • GLB `C-2`: `MPejEq38` (`2.26/1.94/14.80bp`) → `sp2.0 + d=12` 得 **`XgvgmqKm`** (**`2.28/2.02 [双2]/15.72bp, ge70: 4→1`**)、`blrlkOkp` (`2.28/2.03`) | 若 `COUNTRY` 下冲双 2 卡在 `PC 0.72`，优先保留同簇 `RAM` 版落袋 `Useful`。 |
| **4. EUR 多类别/超限冗余（3–4 类且 `IS_LADDER` 微差）** | **做减法！拆解为合规纯 2 类（核心主腿 × 强互补腿），扫 `FAST d=2/3/5` (`mt=ON`)** | • EUR `B-12`: `vRY7Obbz`（4 类, `IS_LADDER=1.52 FAIL`）→ 拆为纯 2 类 `imb5_score × ts_mean(significant_value_4, 10)`, `FAST d=5` → **`A1r1lzrd`** (**`1.91/1.11/10.08bp, SC 0.453, PC 0.686 Useful`**，点亮 EUR `insiders★`!) | 拆掉多类垃圾腿往往同时过 `IS_LADDER`、降 `SC`、降 `PC`；EUR 中 `insiders5` 显著强于 `news59/scl12`。 |
| **5. ASI `ROBUST_UNIV` / `ASI_JPN` 失败** | **① 分组改 `group_cartesian_product(country, industry)` (`ci`)**<br>**② 正向 `min()` 改 De Morgan `reverse(min(rank(reverse(A)), rank(reverse(B))))`** | • ASI `B-14`: 改 `ci` 直接 3/3 全中 `Useful`（`O0RlXG3Y 11.74bp` / `ake59101 2.91/1.78` / `9q8NOpe2 9.36bp`）<br>• ASI `B-30`: 正向 `min()` 7/7 死于 `ASI_JPN` → 改 De Morgan `78vkRoZO` 跃升 `2.29/1.03` 直过 `ASI_JPN` | ASI 单字段 `imb5_score` 靠非线性最多压 PC 至 `0.74`，必须配正交第二腿才能破 `0.70`。 |
| **6. 同簇多条过 `PC < 0.70`** | **每簇只留 Top-1 `Margin`（双 2 优先）打 `Useful`，其余降为 `SC_PASS`** | • EUR `insiders★`: `npepgqLl` (`9.24bp`) → 自动升级为 **`A1r1lzrd`** (`10.08bp`)<br>• GLB `C-2c`: `KP5PVPXg` (`8.12bp`) → 自动升级为 **`0mNOmQw2`** (`10.43bp`) | 保持 `Useful` 池 100% 簇内正交，提交不内耗。 |

---

## 三、必须立刻止损的 6 条红线（拒绝沉没成本）

1. **OS `SC > 0.60` 或与 `Useful` 池日频相关 `>= 0.68`** → **立刻放弃**，绝不花轮次硬压 SC。
2. **单因子满 4 轮（`R4/4`）仍卡同一项硬检** → **立刻退库**（已证：`EUR A-19/A-25` 卡 `F<=0.98`、`ASI B-30` 卡 `Ladder=1.58`、`EUR A-02` 依赖 `mt=OFF`）。
3. **远程 `PC >= 0.78` 严重拥挤** → 仅调中性化/decay 难以拉穿 `0.70`，直接换正交第二腿或止损（已证：`USA JjWVvx3l PC=0.866`、`ASI A-20` 单字段 `PC=0.741–0.814`）。
4. **GLB 含 `country` 分组批次严禁单批 `>= 6` 并发** → 必须 **`3+3` 安全拆分**，彻底杜绝后端 OOM / `RESULTS_UNOBSERVED`。
5. **JobOS 规格两处必检**：`queue_type` 必须为 `"NORMAL"`，单条设置覆写键名必须为 `"settings_override"`（且写入后必跑 `mgr.read_job_spec` 预检）；`runtime_control.json` 严禁写入任何额外字段。
6. **严禁 `tail(..., newval=0)` 外套 `hump`**（会锁死 0 区仓位导致 Sharpe 腰斩），严禁每轮同时改 3 个以上变量。

---

## 四、当前全区可提交 `Useful` 总账（2026-12-15 22:53 CST 实时回读 · 共 16 条纯 `SC <= 0.60`）

> 全部 **`0-FAIL` + `SC <= 0.60` + 官方 `PC < 0.70 (ge70=0)` + 簇内正交**，可直接按地区/主题优先提交；另存 **`25` 条 `SC60_BACKUP`**（`EUR 3 + GBR 22`，均为 `0-FAIL` 且 `0.60 < SC < 0.70 & PC < 0.70`）作为实在缺弹药时的兜底池。

### 1. GLB（4 条 · 全部 `mt=ON` + `RAM`）
| 排序 | Alpha ID | Name (`SC / PC`) | S / F / TVR / Margin | 中性化 / Decay | 备注 |
|---:|---|---|---:|---|---|
| 1 | **`6XZ50alp`** | `SC 0.440 PC 0.661` | **2.11 / 1.50 / 8.45% / 15.02 bp** | `RAM d=10` | `[fundamental, other]` 最高 Margin |
| 2 | **`omRxR3d6`** | `SC 0.459 PC 0.669` | **2.22 / 1.62 / 9.26% / 14.43 bp** | `RAM d=10` | `[fundamental, other]` 高 Fitness / EMEA 强 |
| 3 | **`0mNOmQw2`** | `SC 0.347 PC 0.614` | **1.92 / 1.30 / 10.94% / 10.43 bp** | `RAM d=18` | 🔥 **今晚新落地** · 超低 SC + 超正交 (`U=0.248`) |
| 4 | **`RRlRjrez`** | `SC 0.520 PC 0.686` | **2.27 / 1.59 / 15.25% / 9.75 bp** | `RAM d=10` | 🔥 **今日新落地** · `tail25` 破 PC 新簇 |

### 2. EUR（8 条 · 今晚点亮未点亮 `insiders★`）
| 排序 | Alpha ID | Name (`SC / PC`) | S / F / TVR / Margin | 中性化 / Decay / `mt` | 备注 |
|---:|---|---|---:|---|---|
| 1 | **`A1r1lzrd`** | `SC 0.453 PC 0.686` | **1.91 / 1.11 / 8.32% / 10.08 bp** | `FAST d=5 mt=ON` | 🔥 **今晚新落地** · 点亮未点亮 `insiders★` + EUR 最高 Margin！ |
| 2 | `3qG2jvNQ` | `SC 0.378 PC 0.622` | 1.90 / 1.19 / 10.87% / 8.96 bp | `COUNTRY d=0 mt=OFF` | 存量正交 |
| 3 | `LL82Y1EL` | `SC 0.509 PC 0.510` | 2.02 / 1.09 / 8.88% / 8.16 bp | `SLOW d=10 mt=OFF` | 存量正交 |
| 4 | `gJr5xGRe` | `SC 0.294 PC 0.349` | 1.92 / 1.01 / 8.62% / 8.03 bp | `SLOW d=5 mt=OFF` | 超低 SC/PC |
| 5 | `pwWpnYKo` | `SC 0.503 PC 0.628` | 2.11 / 1.21 / 13.52% / 6.56 bp | `FAST d=5 mt=OFF` | 存量正交 |
| 6 | `np6XlP13` | `SC 0.325 PC 0.350` | 2.04 / 1.11 / 12.86% / 5.92 bp | `SLOW_AND_FAST d=10 mt=OFF` | 超低 SC/PC |
| 7 | `RR5vNj1e` | `SC 0.494 PC 0.531` | 2.12 / 1.01 / 15.14% / 4.58 bp | `STATISTICAL d=5 mt=OFF` | 存量正交 |
| 8 | `zqAL3P8G` | `SC 0.325 PC 0.325` | 2.10 / 1.00 / 16.15% / 4.57 bp | `STATISTICAL d=5 mt=OFF` | 超低 SC/PC |

### 3. ASI（2 条 · 全部 `mt=ON` · 未点亮 `imbalance★`）
| 排序 | Alpha ID | Name (`SC / PC`) | S / F / TVR / Margin | 中性化 / Decay | 备注 |
|---:|---|---|---:|---|---|
| 1 | **`9q8NOpe2`** | `SC 0.452 PC 0.614` | **2.45 / 1.48 / 9.74% / 9.36 bp** | `RAM d=2` | `[fundamental, imbalance★]` 最高 Margin + 最低 PC |
| 2 | **`ake59101`** | `SC 0.472 PC 0.673` | **2.91 / 1.78 / 10.67% / 8.76 bp** | `FAST d=2` | `[fundamental, imbalance★]` 极高 Sharpe/Fitness |

### 4. GBR（2 条）
| 排序 | Alpha ID | Name (`SC / PC`) | S / F / TVR / Margin | 中性化 / Decay / `mt` |
|---:|---|---|---:|---|
| 1 | `1Yjer68J` | `SC 0.493 PC 0.685` | 2.21 / 1.28 / 40.56% / 6.66 bp | `MARKET d=5 mt=OFF` |
| 2 | `rKdK3gKd` | `SC 0.178 PC 0.553` | 1.75 / 1.01 / 22.95% / 6.65 bp | `CROWDING d=0 mt=OFF` |

### 5. 兜底备选池 `SC60_BACKUP`（25 条 · `0.60 < SC < 0.70 & PC < 0.70`）
- **EUR（3 条）**：`ZYX9p7bn`（`10.03bp`, `SC 0.652 PC 0.668`）、`0mGaKVz1`（`5.57bp`）、`QPWoMWAQ`（`3.48bp`）。
- **GBR（22 条）**：头部 `RRARLqWa`（`7.31bp`）、`E5RdbW00`（`6.81bp`）、`QPK8kzap`（`6.74bp`）、`vR2Q9MaQ`（`6.71bp`）等，已全部打标 `SC60_BACKUP` 留档备用。
