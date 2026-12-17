# WorldQuant BRAIN D1 全区真正可交因子盘点与同族聚类总账（2026-12-16 13:55 CST 实证版）

> **生成依据**：实时扫库 **2,600** 条 `stage=IS` 因子（快照已备份至广州 `/root/worldquont/data/submittable_audit_20261216.json`），全部净因子的日频 PnL 已完整缓存至本机 [os_pnl_cache.db](file:///c:/Wq/WorldQuant%20Brain/data/sc_cache_v2/os_pnl_cache.db)（`119` 条 OS + `1,464` 条 `pnl_series`，0 缺失）。  
> **严格四重过滤口径**：
> 1. **`FULL` 全量校验过关**：`checks` 中必须包含 `REGULAR_SUBMISSION`（剔除 **147** 条仅跑过 7 项检查的 `QUICK` 未验证因子）。
> 2. **`0-FAIL & 0-BLOCK_WARN`**：`FAIL=0` 且不含任何阻塞性 `WARNING`（`IS_LADDER_SHARPE`、`LOW_GLB_EMEA/AMER/APAC_SHARPE`、`LOW_2Y_SHARPE`、`LOW_SUB_UNIVERSE_SHARPE`、`LOW_ASI_JPN_SHARPE`、`LOW_ROBUST_UNIVERSE_*`、`CONCENTRATED_WEIGHT`、`LOW_SHARPE`、`LOW_FITNESS`、`LOW_TURNOVER`、`HIGH_TURNOVER`、`LOW_RETURNS`）。  
>    - 注：平台提示性 `INFO_WARN`（`MATCHES_COMPETITION`、`MATCHES_THEMES`、`CLUSTER_TEST`、`POOL_ORTHOGONAL`、`HT_TURNOVER`、`HT_HIGH_TURNOVER_RETURNS_RATIO`、`HT_*`）**不阻塞常规提交**。
> 3. **最新本地 OS `SC` 重算（对齐 119 条 OS 池，近 4 年 `.diff()` 日频）**：主池硬上限 **`SC <= 0.60`**；历史 **`0.60 < SC < 0.70 & PC < 0.70`** 归入兜底池 **`SC60_BACKUP`**。
> 4. **同族聚类规则（`.diff()` 日频 `corr > 0.60` 为一族）**：同族内因高度同源 **只能挑选 1 个提交**，避免自互斥/内耗；同时剔除“同族内已有兄弟因子实测 `PC >= 0.70`”的未测簇，避免浪费慢速 PC 额度。

---

## 一、总览：2,600 条 IS 库分层过滤漏斗

| 层级 | 数量 | 说明 |
|---|---:|---|
| 实时拉取去重 D1 `IS` 总量 | **2,600** | `Useful 16` + `SC60_BACKUP 25` + `SC_PASS 261` + 各区高分 |
| 剔除 `FAIL > 0` / `BLOCK_WARN > 0` | **-1,952** | `HAS_FAIL=1,177`、`BLOCKED_WARN=775`（含原 3 条伪 `Useful`） |
| 剔除仅 `QUICK`（`n_checks=7`）未过 `FULL` | **-147** | `GLB 86 / ASI 32 / EUR 22 / IND 7`（未过地区与稳定性全检） |
| 剔除重算最新 `SC >= 0.70` | **-171** | 含原 ASI `Useful` **`ake59101`**（因新 OS `O0RlXG3Y` 致 `SC=0.917`） |
| **`FULL` 且 `0-BLOCK_WARN` 且 `SC < 0.70` 有效候选** | **330** | **`USA 94 / GBR 98 / EUR 76 / GLB 52 / ASI 10 / IND 0`** |
| 排除已知 `PC >= 0.70` 及同簇已死家族 | **→ 仅剩 7 个可战簇** | `GLB-C01` 立即可交；`EUR-C01 / GBR-C01` 需最后刷新过期 PC；另 4 个独立未测小簇 |

---

## 二、现在真正可考虑提交的清单（按地区 · 分同族呈现）

> 图标说明：**✅ 立即可交**（`0-BLOCK_WARN + SC<=0.60 + 新鲜PC<0.70`）；**🟡 待最后刷 PC**（`PC` 过期或缺失，同族无高 PC 死亡记录，排在最后用 JobOS 刷新）；**📦 兜底可用 (`SC60_BACKUP`)**（`0.60 < SC < 0.70 & PC < 0.70`）。

### 1. GLB（最清晰：1 个主力大簇立即可交 + 1 个直连近邻 + 2 个旧参数小簇待测 PC）

| 簇号 | 状态 | 首选推荐 ID | S / F / TVR / Margin | 最新 SC | PC（日期/状态） | 设置 (`Neut / d / mt / Univ`) | 同族互斥成员（`corr > 0.60`，只能选 1 个） |
|---|---|---|---:|---:|---|---|---|
| **`GLB-C01`** | **✅ 立即可交 (`Useful`)** | **`6XZ50alp`** | **2.11 / 1.50 / 8.5% / 15.02bp** | **0.440** | **0.661** (`FRESH 12-14`) | `RAM d=10 mt=ON` (`TOPDIV3000`) | **共 45 条同族只能交 1 条**：`omRxR3d6` (`r=0.989, 14.43bp, PC 0.669`)、`vRpK0AEz` (`r=0.947, 14.36bp, PC 0.641`)、`XgvjqaZa` (`r=0.961, 13.02bp, PC 0.668`)、`1Ylq6vLm` (`r=0.952, 12.71bp, PC 0.660`)、`E58Z3Qn1` (`r=0.944, 11.88bp, PC 0.671`) 等，已全部降标 `SC_PASS` |
| *`GLB-C01` 桥接子支* | *⚠️ 近邻注意 (`SC_PASS`)* | **`RRlRjrez`** | **2.27 / 1.59 / 15.2% / 9.75bp** | **0.520** | **0.686** (`FRESH 12-15`) | `RAM d=10 mt=ON` (`TOPDIV3000`) | 与 **`6XZ50alp` 直接日频相关仅 `0.558 <= 0.60`**（仅通过未提交的中间因子 `MPd1216k` `r=0.670` 连通）。若**不交 `MPd1216k`**，技术上可与 `6XZ50alp` 并交，属 `0.558` 温和近邻 |
| `GLB-C02` | 🟡 待最后刷 PC | `6XKVKnbY` | 2.85 / 1.51 / 13.3% / 5.60bp | **0.250** | `MISSING` | `STATISTICAL d=25 mt=OFF` (`MINVOL1M`, 2026-10-01) | 同族 2 条：`vR2M28ow` (`r=0.831, S=4.32, 3.71bp`)。注：旧版 `STATISTICAL + mt=OFF`，`PATCH` 接口曾返 `HTTP 400` |
| `GLB-C03` | 🟡 待最后刷 PC | `vR2Mr5Yw` | 3.01 / 1.48 / 12.6% / 4.86bp | **0.464** | `MISSING` | `STATISTICAL d=5 mt=OFF` (`MINVOL1M`, 2026-10-01) | 独立 1 条，同为旧版 `STATISTICAL + mt=OFF` |

- *已排除的 GLB 死簇*：`GLB-C04`（`GrKqM7b0` `PC=0.739`）、`GLB-C05`（`Wj3Zvpnj` `PC=0.826`）。

### 2. EUR（1 个主战老簇需刷新 12-03 过期 PC + 1 个兜底独立小簇）

| 簇号 | 状态 | 首选推荐 ID | S / F / TVR / Margin | 最新 SC | PC（日期/状态） | 设置 (`Neut / d / mt`) | 同族互斥与直连近邻明细 |
|---|---|---|---:|---:|---|---|---|
| **`EUR-C01`** | **🟡 PC 过期 (`Useful`, 需最后刷新)** | **`LL82Y1EL`** | **2.02 / 1.09 / 8.9% / 8.16bp** | **0.509** | `0.510` (**`STALE 12-03`**) | `SLOW d=10 mt=OFF` (`TOP1200`) | **全联通簇共 58 条**（同族只能交 1 条，含 `ZYX9p7bn` `SC=0.652`、`3qG2jvNQ` 升至 `SC=0.609`、`QPWoMWAQ` `SC=0.634`）。见下方**直连矩阵注记** |
| **`EUR-C03`** | **📦 兜底独立簇 (`SC60_BACKUP`)** | **`0mGaKVz1`** | 1.89 / 1.00 / 16.4% / 5.57bp | **0.610** | `0.610` (`STALE 12-03/15`) | `RAM d=10 mt=OFF` (`TOP1200`) | 独立 1 条（与 `LL82Y1EL` 日频相关 `0.527 <= 0.60`） |

- **重要注记：`EUR-C01` 内部 6 条历史 `SC<=0.60` 成员的真实两两日频相关矩阵**（`EUR-C01` 是因中间 58 个 `SC_PASS` 变体桥接而成，若只看这几条核心成员本身直接两两相关）：
  - `np6XlP13` ↔ `zqAL3P8G` = **`0.680 > 0.60`**（互拆其一，留 `np6XlP13`）
  - `pwWpnYKo` ↔ `RR5vNj1e` = **`0.621 > 0.60`**（互拆其一，留 `pwWpnYKo`）
  - **其余核心子集 `{LL82Y1EL (8.16bp), gJr5xGRe (8.03bp, SC 0.578), pwWpnYKo (6.56bp, SC 0.559), np6XlP13 (5.92bp, SC 0.384)}` 相互直接相关仅 `0.308 ~ 0.503`**！但它们当前 PC 全部停留在 **`2026-12-03`**（已过 13 天），**必须最后重刷一次最新 PC 确认依然 `< 0.70` 再提交**。
- *已排除的 EUR 死簇*：`EUR-C02`（`ZYXV0G3Y` `12.46bp`，同簇 5 个兄弟已测 `PC=0.756~0.838`）、`EUR-C04~C06`（`d59KLNoK` `PC=0.954`、`O06Jalg1` `PC=0.992`、`O06YJa9J` `PC=0.926`）。

### 3. GBR（1 个主力簇需刷新 11-10 过期 PC + 1 个高潜力低 SC 新簇待首测 PC + 1 个兜底簇）

| 簇号 | 状态 | 首选推荐 ID | S / F / TVR / Margin | 最新 SC | PC（日期/状态） | 设置 (`Neut / d / mt / Univ`) | 同族互斥明细（`corr > 0.60`，只能选 1 个） |
|---|---|---|---:|---:|---|---|---|
| **`GBR-C01`** | **🟡 PC 过期 (`Useful`, 需最后刷新)** | **`1Yjer68J`** | **2.21 / 1.28 / 40.6% / 6.66bp** | **0.536** *(原 0.493)* | `0.685` (**`STALE 11-10`**) | `MARKET d=5 mt=OFF` (`TOP700`) | **共 44 条同族**（只能选 1 条！包含同族 `P0MJnAmw` 等 `6.13bp`、以及 **`16` 条同族 `SC60_BACKUP`** 如 `P057wamJ/GrmlkNo5 6.52bp` 等，全部 `r=0.88~1.00`，不能与 `1Yjer68J` 并交） |
| **`GBR-C04`** | **🟡 高优先首测 PC (`SC_PASS`)** | **`LL8VlGQ1`** | **2.09 / 1.22 / 32.6% / 6.76bp** | **0.153** | `MISSING`（全簇未测） | `SUBINDUSTRY d=6 mt=OFF` (`TOP700`, 1-field PPA-shaped) | **共 7 条同族**：`d59kdglw (6.67bp)`、`wpNKLOJv (6.55bp)`、`KPVlkqwE (6.48bp)` 等，簇内 `r=0.89~0.99`。`SC` 极低（`0.153`），最后刷 PC 首选 |
| **`GBR-C05`** | **📦 兜底独立簇 (`SC60_BACKUP`)** | **`RRARLqWa`** | 1.86 / 1.12 / 22.0% / 7.31bp | **0.675** | `0.561` (`12-15`) | `CROWDING d=0 mt=OFF` (`TOP700`) | **共 7 条同族**：含 **`rKdK3gKd`**（原标 `Useful` `0.178`，实测最新 `SC=0.648`，与 `RRARLqWa` `r=0.973`）、`E5RdbW00`、`QPK8kzap`、`vR2Q9MaQ`、`leMeXGNx`、`JjQ9EzGW`（全部只能交 1 条） |

- *已排除的 GBR 死簇*：`GBR-C02`（`1YGknEYQ` `18.44bp`，同簇 11 个兄弟已测 `PC=0.744~0.865`）、`GBR-C03`（`2rG8ZR8Z`，同簇 `9qGZKb3o` `r=1.000` 已测 `PC=0.826`）、`GBR-C06`（`LL8VRmX6` `PC=0.705`）。

### 4. USA / ASI / IND 现状（极度缺可用弹药）

- **USA（0 个新鲜可交）**：
  - `USA-C01`（`WjPZV5RZ` `n=65`）：同簇 **38 个成员**已测 `PC = 0.772~0.984`（`KPmdEWM1 r=0.978 PC=0.829`），全簇 PC 已死。
  - `USA-C03`（`MP6e1wYa` `PC=0.865`）、`USA-C04`（`2r93V9Nb` `PC=0.865`）：PC 全部失败。
  - 仅剩 `USA-C02` **`leKO8qPA`**（`2.73/1.57/6.60bp, SC 0.514, PC=MISSING, n=4`），但使用旧版 `STATISTICAL + mt=OFF + *` 乘法（`PATCH` 曾 `HTTP 400`），暂作末尾待测参考。
- **ASI（当前 0 个 `FULL` 可交）**：
  - 全区 10 个 `FULL CLEAN & SC<0.70` 全部落在 `ASI-C01`（`MPdvOJe9` 等），已测 `PC = 0.78~0.87`。
  - 原 `ake59101`（`2.91/1.78/8.76bp`）因 2026-12-15 提交的 `O0RlXG3Y` 入驻 OS 池，导致最新 `SC` 飙升至 **`0.917`**，已降标 `SC_IS_HIGHT` 彻底出局。
- **IND（0 个 `FULL` 可交）**：7 条高分全为 `QUICK`（`n_checks=7`），未过 `FULL` 检验。

---

## 三、已剔除的 3 条带阻塞 Warning 原 `Useful` 因子（不可直接提交）

| Alpha ID | 地区 | Metrics (`S / F / TVR / Margin`) | 最新 SC / 原 PC | 阻塞性 Warning（不可交原因） | 新标签 | 同族替代情况 |
|---|---|---|---|---|---|---|
| **`A1r1lzrd`** | EUR | `1.91 / 1.11 / 8.3% / 10.08bp` | `0.453 / 0.686` | **`IS_LADDER_SHARPE (1.01 / 1.58)`** | `BLOCK_WARN` | 同族干净兄弟 `np6X5PRz / zqALnb1R` 最新 `SC=0.726~0.733`（超线无替代） |
| **`0mNOmQw2`** | GLB | `1.92 / 1.30 / 10.9% / 10.43bp` | `0.347 / 0.614` | **`LOW_GLB_EMEA_SHARPE (0.41 / 1.00)`** | `BLOCK_WARN` | 仅 1 条边际干净兄弟 `omRxNZMm`（`3.98bp, SC 0.495, r=0.611`, 未测 PC） |
| **`9q8NOpe2`** | ASI | `2.45 / 1.48 / 9.7% / 9.36bp` | **`0.882`** / `0.614` | **`IS_LADDER_SHARPE (1.40 / 1.58)` + 最新 `SC=0.882`（受 `O0RlXG3Y` 撞车）** | `BLOCK_WARN`, `SC_IS_HIGHT` | 同族全线 `SC=0.74~0.92`（已失效） |

---

## 四、最后再查的最小「PC 刷新清单」（遵嘱放到最后，暂未发起任何远程 PC 请求）

> 因当前为 `13:xx CST`（处于 `pc_skip_hours_cst=[13,15]` 禁查时段）且广州正在执行 `arc_route8_pilot`，本轮**未调用任何 `/correlations/prod` 或 `/check`**。待 `arc_route8_pilot` 结束且在 **`16:00 CST` 后（或 `/check` 合规窗 `20:00–12:45 CST`）**，仅需用 JobOS `EXCLUSIVE_PC` 刷以下 **极简 4~7 条**（彻底跳过已知同族高 PC 死簇）：
1. **必刷（过期 `Useful` 首选 + 首测低 SC 簇代表，3 条）**：`LL82Y1EL`（EUR-C01, `PC=0.510 STALE 12-03`）、`1Yjer68J`（GBR-C01, `PC=0.685 STALE 11-10`）、`LL8VlGQ1`（GBR-C04, `SC=0.153 PC=MISSING`）。
2. **可选增补（`EUR-C01` 直连低相关子集刷新 + 旧 `STATISTICAL` 试水，4 条）**：`gJr5xGRe`、`pwWpnYKo`、`np6XlP13`（EUR-C01 直连 `<0.51`，PC 过期 `12-03`）、`6XKVKnbY`（GLB-C02, `SC=0.250`）。

---

## 五、2026-12-16 凌晨至今未汇总跑批 & 全部定时任务总表

### 1. 12-16 未汇总跑批实况
- **广州原生 `ROLL-*` 夜间至今吞吐（`2026-12-16 00:00 ~ 13:29 CST`）**：
  - 累计完结 **393** 个 Job：`USA S12 QUICK` **206 批**（5,443 条完成 + 24 条 `RESULTS_UNOBSERVED` 平台错误）、`USA S34` **5 批**、`IND S12 QUICK` **122 批**（其中 **3,689 条触发黑名单自动跳过 `BLACKLIST_SKIPPED`**，仅 2 条实测）、`GBR S12 QUICK` **55 批**（1,339 条）、`GBR S34` **3 批**、`ASI S34` **1 批**、`GLB EXCLUSIVE_PC` **1 批**。
  - `AUTO-PC-B-S3-R10-GLB-D2-KQVMIN3X2-20261215-002` 于 `00:03 CST` 跑通（`vRpK0AEz PC 0.6412`、`XgvjqaZa PC 0.6676`、`E58Z3Qn1 PC 0.6711`，全部与 `6XZ50alp` `r=0.94~0.96` 同族）。
  - `AUTO-PC-B-S3-R21-EUR-B12-INSID2C-20261215-001` 于 `00:20 CST` 因单批 `UNOBSERVED` 正常重回 `FROZEN`。
  - **S34 结果**：`ROLL-5-GBR-...-S34-REF-REF` (`1Ylk8moJ S=1.28 F=0.73`) 与 `ROLL-4-USA-...-S34*`（`npexXAZ3 S=1.60 F=0.45`、`RRlj7wjj S=1.54 F=0.56` 等）均未达 S34 门槛；剩余原生队列：**`485` 个 `USA S12 QUICK` 待跑**（`13,152` 项）。
- **本机 Windows Autopilot 上午两次出队批（`08:10` & `12:00`）**：
  - `08:10`（`agy_autopilot_continuous_20261216_001010`）→ `S3-R26-ASI-RSK60-ATOM-20261216`（8 项）：**0/8 过关**（全部 `FAIL LOW_ROBUST_UNIVERSE_*`）。
  - `12:00`（`agy_autopilot_continuous_20261216_040012`）→ `S3-R27-USA-RSK65-ATOM-20261216`（8 项）：**0/8 过关**（最高 `88EoR3Po S=1.43 F=0.75`）。

### 2. 全部定时任务与守护进程状态
| 任务来源 | 名称 / 表达式 | 调度时间 / 当前状态 | 说明 |
|---|---|---|---|
| **广州 JobOS 守护服务** | `worldquant-route1-eur.service` | **`inactive (dead)`（`13:29:20 CST` 被停止）** | `13:25:31 CST` `runtime_control.json` 被设 `paused: true`，`13:29:20 CST` 服务被停，`13:33 CST` 起广州正在运行 **`arc_route8_pilot`**（当前不主动重启以免冲突） |
| **本机 Windows 任务计划** | `WQ_AGY_Autopilot_0810` | `Ready`（下次 `2026/12/17 08:10`） | 今日 `08:10` 已执行 `S3-R26` |
| **本机 Windows 任务计划** | `WQ_AGY_Autopilot_1200` | `Ready`（下次 `2026/12/17 12:00`） | 今日 `12:00` 已执行 `S3-R27` |
| **本机 Windows 任务计划** | `WQ_AGY_Autopilot_1910` | `Ready`（下次 **`2026/12/16 19:10`**） | 今晚 `19:10` 将再次触发 Route 7 派单 |
| **Antigravity 15 分钟巡检** | 原 `task-1039` (`*/15 * * * *`) | **因本地服务重启已停止** | 为避免与 `arc_route8_pilot` 抢占冲突，暂未恢复自动重启 JobOS，待确认后重挂 |
