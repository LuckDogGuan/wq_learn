# 多日盲筛模板总结、红黑榜与双环轮动刷新报告（2026-12-09）

> **统计口径**：基于广州生产 SQLite 台账截至 `2026-12-09 08:13 CST` 的纯一二阶段盲筛数据（`Stage 1–2 QUICK`，严格剔除 `Stage 3–4 FULL`、`BLACKLIST_SKIPPED` 与双支精修），重点复盘 `2026-12-07 16:48 CST` 刷新后 39.4 小时的新增实盘命中率与累计大样本统计。
> **规则坚守**：严格 D1-Only；零 `+` / `*` / `trade_when`；永不拉黑算子；满 100 次盲筛且 `0 >= 1.25` 且 `<= 1.5% >= 0.80` 才拉黑。

---

## 一、刷新后 39.4 小时核心发现与红榜晋升

### 1. 刷新后盲筛命中率领跑梯队（`>= 2026-12-07 16:48 CST`）

| 排名 | 模板 ID | 来源环 | 样本 (`ok`) | `>= 1.25` | `>= 0.80` | 最高 `|Sharpe|` | 覆盖地区 | 处置 |
|---:|---|---|---:|---:|---:|---:|---|---|
| 1 | **`REG-GLB-03`** | `UNV` | 65 | **14 (21.5%)** | **25 (38.5%)** | 2.13 | `GLB` | **晋升 `GLB` 物理 `front_good` 首位** |
| 2 | **`SPC-IMP-06`** | `UNV` | 84 | **13 (15.5%)** | **28 (33.3%)** | 2.47 | `GLB,GBR,ASI` | **晋升 `GLB` 物理 `front_good`（GLB 12/63=19.0%）** |
| 3 | **`REG-ASI-03`** | `UNV` | 21 | **3 (14.3%)** | 3 (14.3%) | 2.87 | `ASI` | **晋升 `ASI` 物理 `front_good` 首位** |
| 4 | **`R1-671ffc575acd`** | `GOOD` | 90 | **12 (13.3%)** | **27 (30.0%)** | 2.13 | `GLB,USA,ASI` | 重排至 `GOOD_RING` 第 1 位 |
| 5 | **`R1-7b66bd1fc394`** | `GOOD` | 86 | **11 (12.8%)** | **24 (27.9%)** | 2.12 | `GLB,GBR,USA,ASI` | 重排至 `GOOD_RING` 第 2 位 |
| 6 | **`R1-unv-tsm5-gz-sub`** | `GOOD` | 88 | **11 (12.5%)** | **29 (33.0%)** | 2.21 | `GLB,USA,ASI` | 重排至 `GOOD_RING` 第 3 位 |
| 7 | **`REG-ASI-02`** | `UNV` | 17 | **2 (11.8%)** | 3 (17.6%) | 4.18 | `ASI` | **晋升 `ASI` 物理 `front_good` 第 2 位** |
| 8 | **`R1-30d0f2820363`** | `GOOD` | 78 | **9 (11.5%)** | **21 (26.9%)** | 2.20 | `GLB,GBR,USA,ASI` | 重排至 `GOOD_RING` 第 4 位 |
| 9 | **`SPC-IMP-08`** | `UNV` | 88 | **7 (8.0%)** | **29 (33.0%)** | 2.16 | `GLB,EUR,ASI` | **晋升 `GLB` `front_good`（GLB 6/61=9.8%）** |

> **机制归因**：低滞后平滑（`ts_decay_linear(10)` / `ts_mean(5/10/22)`）+ 前置 `winsorize(3)` + `sector`/`subindustry`/`country` 广域分组在 `GLB/TOPDIV3000` 及多地区盲筛中全面领跑（`10%–21.5%`），远超长窗 `ts_zscore(126)` / `ts_delta(20)`（`0%–1.5%`）。

### 2. 满 100 次大样本正式晋升 `GOOD_RING` 的 3 个模板（`GOOD_RING` `22 -> 25`）

| 模板 ID | 骨架公式 | 累计 `ok` | `>= 1.25` | `>= 0.80` | 最高 `|Sharpe|` |
|---|---|---:|---:|---:|---:|
| **`R1-unv-tsr66-m5-ci`** | `group_rank(ts_rank(ts_mean({x}, 5), 66), GCP(country, industry))` | 282 | **10 (3.5%)** | 35 (12.4%) | 3.19 |
| **`R1-unv-gscale-dec10-ci`** | `group_scale(ts_decay_linear({x}, 10), GCP(country, industry))` | 277 | **7 (2.5%)** | **46 (16.6%)** | 2.65 |
| **`R1-unv-avdiff252-sub`** | `group_rank(ts_av_diff({x}, 252), subindustry)` | 334 | **8 (2.4%)** | 32 (9.6%) | 3.79 |

---

## 二、黑榜核查与观察名单（严格遵守满 100 样本拉黑铁律）

- 本轮核查全量 `GOOD_RING`（22）与 `UNVERIFIED_RING`（46）：**无新增满足 `ok >= 100` 且 `0 >= 1.25` 且 `<= 1.5% >= 0.80` 的模板**，累计拉黑维持 **26** 个（含 `BLACKLISTED_STAGE12_TEMPLATES` 全量历史黑榜）。
- **低产观察尾榜（未满 100 暂不误杀，继续监控至满 100）**：
  - `SPC-IMP-03`：`0/67 (0.0%) >= 1.25`，`2/67 (3.0%) >= 0.80`，`max = 1.07`；
  - `SPC-NEW-GLB-01`：`0/66 (0.0%) >= 1.25`，`2/66 (3.0%) >= 0.80`，`max = 1.09`；
  - `R1-cf85c9c0a40e`（累计 `19/746 = 2.5%`）与 `R1-0211769e031b`（累计 `11/428 = 2.6%`）调整至 `GOOD_RING` 末尾。

---

## 三、本轮新增 6 个低滞后轮动模板（`R1-rot261209-*`）与游标推进

沿用刷新后冠军基因（`ts_decay_linear(5/10)` / `ts_mean(5)` + `winsorize(3)` + `sector`/`country`/`subindustry`/`ci`），全部通过 Gold-81 `ExprValidator` 与六区物理适配检查：

| 新模板 ID | 适配地区 | 骨架公式 | 设计逻辑 |
|---|---|---|---|
| `R1-rot261209-glb-dec5-sec` | `GLB,EUR,GBR,IND,ASI` | `group_zscore(ts_decay_linear({x}, 5), sector)` | `REG-GLB-03`（21.5%）的 5 日更快短窗对照 |
| `R1-rot261209-glb-winz-dec10-sec` | `GLB,GBR,IND,ASI` | `group_zscore(winsorize(ts_decay_linear({x}, 10), std=3), sector)` | 融合 #1 `REG-GLB-03` + #2 `SPC-IMP-06` 双冠结构 |
| `R1-rot261209-glb-gscale-dec10-sec` | `GLB,GBR,IND,ASI` | `group_scale(ts_decay_linear({x}, 10), sector)` | 保留幅值的 `group_scale` 行业大类对照 |
| `R1-rot261209-glb-winz-m5-cty` | `GLB,EUR,ASI` | `group_neutralize(winsorize(ts_mean({x}, 5), std=3), country)` | `SPC-IMP-06` 跨国纯国别轴正交变体 |
| `R1-rot261209-usa-winz-dec10-sub` | `USA` | `group_scale(winsorize(ts_decay_linear({x}, 10), std=3), subindustry)` | USA 深度细分行业 3σ 截尾缩放 |
| `R1-rot261209-eur-winz-dec10-ci` | `EUR,ASI` | `group_neutralize(winsorize(ts_decay_linear({x}, 10), std=3), GCP(country, industry))` | 欧洲 `country×industry` 3σ 截尾衰减 |

- **双环游标与真源同步**：`good_cursor: 0 -> 8`、`unv_cursor: 0 -> 8`，已同步至本地 [route1_dual_ring_state.json](../../../../wq_research_v2/config/route1_dual_ring_state.json)、路线 ⑦ 副本 [route1_dual_ring_state.json](../../../agy_os_autopilot/cloned_sources/route1_dual_ring_state.json) 及广州 `/root/worldquont/data/job_os/route1_dual_ring_state.json`（保留 `.bak_20261209` 备份）。
- **六区物理适配器更新**：[region_template_adapter.py](../../../../wq_research_v2/src/wq_research_v2/region_template_adapter.py) 已将 `GLB front_good` 升级为 `REG-GLB-03 / SPC-IMP-06 / SPC-IMP-08 / REG-GLB-05`，`ASI front_good` 升级为 `REG-ASI-03 / REG-ASI-02`。
