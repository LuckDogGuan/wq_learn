# WorldQuant BRAIN 路线与日志手册

> **最后更新**：`2026-11-28 08:50 CST`  
> **用途**：记录研究路线的名称、使用场景、额度与终检规则，以及对应的运行入口、日志和台账。

---

## 一、当前活跃路线与归档说明

| 路线编号与正式名称 | 英文 / 日志标识 (`track_id`) | 核心定位与使用场景 | 配置与流程真源 | **一一对应台账与日志（绝不混写）** | 平台标签区分 |
| --- | --- | --- | --- | --- | --- |
| **路线 ①：基础优化路径** | `baseline_v1`<br>(`Baseline v1.0`) | **广州 Job-OS 底座与回退基准**：双环模板（22 GOOD / 46 UNV / 26 黑名单）+ 六区物理适配 + 多日队列。可独立修改而不影响路线 ⑦。 | [d1_ra_baseline_v1_frozen.json](file:///c:/Wq/WorldQuant%20Brain/docs/整理与研究/workflow/d1_ra_baseline_v1_frozen.json)<br>[D1_RA_BASELINE_V1_MANUAL.md](file:///c:/Wq/WorldQuant%20Brain/docs/整理与研究/workflow/D1_RA_BASELINE_V1_MANUAL.md) | • 冻结基线节点：`git commit 50939d68`<br>• 日志前缀：`[TRACK:baseline_v1]` | `Useful` / `SC_PASS` |
| **路线 ④：锻造闭环路径** | `alphaforge_agy_dsh_v4`<br>(`AlphaForge v4.0`) | **Codex CLI + DSH 独立锻造线**：P0/P1/P2 门禁、失败回传、`ExperienceReuser` 经验复用与三主一备清单。可独立修改而不影响路线 ⑦。 | [alphaforge_v4_config.json](file:///c:/Wq/WorldQuant%20Brain/docs/alphaforge_v4/alphaforge_v4_config.json)<br>[ALPHAFORGE_V4_WORKFLOW.md](file:///c:/Wq/WorldQuant%20Brain/docs/alphaforge_v4/ALPHAFORGE_V4_WORKFLOW.md)<br>[launch_alphaforge_v4.py](file:///c:/Wq/WorldQuant%20Brain/scripts/ops/launch_alphaforge_v4.py) | • 独立 SQLite：`data/alphaforge_v4_ledger.db`<br>• 专属运行日志：[alphaforge_v4_log.md](file:///c:/Wq/WorldQuant%20Brain/docs/alphaforge_v4/alphaforge_v4_log.md) | `Useful` / `SC_PASS` + 别名 `SC 0.xxx PC 0.xxx` |
| **路线 ⑤：SuperAlpha 独立路线（暂停备用）** | `super_alpha_own_v1`<br>(`SuperAlpha Own v1.0`) | **完全隔离的 SuperAlpha 回测线**：`type=SUPER` 单发、SA `400/天` 上限，当前暂停等待显式指令。 | [sa_own_config.json](file:///c:/Wq/WorldQuant%20Brain/docs/sa_own_35/sa_own_config.json)<br>[SA_OWN_35_WORKFLOW.md](file:///c:/Wq/WorldQuant%20Brain/docs/sa_own_35/SA_OWN_35_WORKFLOW.md) | • 独立 SQLite：`data/sa_own_ledger.db`<br>• 专属运行日志：[sa_own_35_log.md](file:///c:/Wq/WorldQuant%20Brain/docs/sa_own_35/sa_own_35_log.md) | 手动提交 SA |
| **路线 ⑥：日配额产出路线** | `route6_yield_v1` | 从路线 ① 派生：`EUR/TOP2500/D1` 历史 FULL 复核与 QUICK 同参晋级。 | [路线⑥工作流](整理与研究/workflow/D1_RA_ROUTE6_YIELD_V1.md) | 共用 SQLite 指纹与额度；`S3-R6-*` / `RA-R6-PILOT-*` | `Useful` / `SC_PASS` |
| **路线 ⑦：AGY+JobOS 全自动学习闭环（主力新线）** | `agy_os_autopilot_v1` | **独立复制融合路线 ①+④**（源码副本见 `docs/agy_os_autopilot/cloned_sources/`，后续改路线 ① 或 ④ 互不干扰）：`agy` CLI 30% 自动交接换新会话 + 自动 `/learn` + `dsh-flash`/`dsh-pro`/`127.0.0.1:7863` 动态子代理 + Job-OS 多地区混跑打满 4,800 日额 + 仅筛 RA/ATOM（不动 PPA）。 | [agy_os_autopilot_config.json](agy_os_autopilot/agy_os_autopilot_config.json)<br>[AGY_OS_AUTOPILOT_WORKFLOW.md](agy_os_autopilot/AGY_OS_AUTOPILOT_WORKFLOW.md)<br>[launch_agy_autopilot.py](../scripts/ops/launch_agy_autopilot.py) | • 专属运行日志：[agy_os_autopilot_log.md](agy_os_autopilot/agy_os_autopilot_log.md)<br>• 过程总览：`data/alphaforge_v4_runs/<run_id>/TIMELINE.md`<br>• 经验写回：`docs/agents/OPTIMIZATION_LEDGER.json` | `Useful` / `SC_PASS`（仅 RA/ATOM，双2 置顶高亮，永不自动 `/submit`） |

> **已归档路线（`2026-12-08`）**：原路线 ②（`multi_region_matrix_v2`）与原路线 ③（`asi_isolated`）已归档至 [docs/archive/legacy_tracks/](archive/legacy_tracks/README.md)，不再参与日常调度。

---

## 二、全路线共用操作规则

### 1. 通用降换手规则（所有流程必做，低换手跳过）

代码固化于 `wq_research_v2.ra_evaluator.evaluate_turnover_action()`，综合「王哥 Skill + 黄金顾问团 + BRAIN AlphaTest（`Fitness = Sharpe × sqrt(|Returns| / max(Turnover, 0.125))`）」与 Decision #3 红线：

| 换手率区间 (`Turnover`) | 判定动作 | 具体操作要求 |
| --- | --- | --- |
| **`TO < 8%` (`< 0.08`)** | **`SKIP_LOW_TURNOVER`（跳过！）** | **严禁再做降换手操作**（不套 `hump` / `ts_target_tvr_decay` / 拉大 `decay`），避免稀释 Sharpe 或触发 `LOW_TURNOVER (< 1%)` 失败。 |
| **`8% ≤ TO ≤ 18%`** | **`KEEP_NORMAL`（保持）** | 健康区间，不强制降换手；仅当 `Fitness < 1.0` 且 `TO > 12.5%` 时可单轴轻测 `decay ∈ {2, 4, 5}`。 |
| **`TO > 18%` (`> 0.18`)** | **`REDUCE_HIGH_TURNOVER`（必降换手）** | 按单变量控制法依次尝试：① **参数平滑** `decay ∈ {0, 5, 20}`（王哥防断崖检验）；② **前置/融合后平滑** `ts_decay_linear(..., 10/22)` 或 `ts_mean(..., 5/10/22)`；③ **软调仓约束** `ts_target_tvr_decay(..., lambda_min=0, lambda_max=0.9, target_tvr=0.08..0.15)`（严禁 `lambda_max > 1`）；④ **温和防抖** `hump(..., hump=0.01)`（**红线：外层已含 `tail(..., newval=0)` 时严禁套 `hump`，ASI `MINVOL1M` 亦慎用 `hump`**）。**永久禁用 `trade_when`**。 |

### 2. 严格先后次序：先跑满 `4,200` 常规额度，再考虑 `Alphas=0` 豁免字段（不混跑）

代码固化于 `wq_research_v2.daemon_ra_runner.resolve_quota_queue_policy()` 与双队列分离调度（`normal_specs` 与 `alpha0_specs` 独立游标）：
- **阶段一（当日 `NORMAL` 已完成 `< 4,200`）**：锁定 **`NORMAL_ONLY`**，仅执行常规字段与 Stage-3 精修队列，**不同步混跑 `UNUSED_ALPHA0`**（在途批次结束时略微超过 `4,200` 无妨）；
- **阶段二（当日 `NORMAL` 已完成 `≥ 4,200`）**：常规额度任务完成后，自动切入 **`ALPHA0_EXEMPT_ONLY`**，开始运行 `UNUSED_ALPHA0`（`Alphas=0` 免额字段，免费期至 `2026-12-06`），直至免额队列跑完或 `API remaining ≤ 80` 安全休眠。

### 3. 适度放宽 PC 分布表准入，多给 1 轮专项优化机会

代码固化于 `wq_research_v2.pc_poller.parse_pc_histogram_records()`：
- 主力 **`Useful`** 交付门槛仍保持 **`PC < 0.70`**（严控低相关性交付质量）；
- **放宽进入专项降 PC 的门槛（多优化 1 轮）**：
  - `pc_max` 上限：`0.75 → 0.78`；
  - `≥ 0.70` 碰撞生产因子总数：`≤ 5 → ≤ 10`；
  - `≥ 0.80` 桶碰撞数：`0 → ≤ 2`；
  - 专项降 PC 最多轮次：**`2 轮 → 3 轮`**（比之前多优化 1 轮）；超过 3 轮无改善或明显拥挤（`pc_max > 0.78` 或 `≥ 0.70` 碰撞 `> 10`）再归档 `PC_STUCK_DORMANT` 休眠。

### 4. 地区并发线程上限红线（代码与文档双重强制）

代码固化于 `wq_research_v2.sim_runner.WeightedSlotSemaphore`（`MAX_THREADS_GLB = 3`、`MAX_THREADS_OTHER_REGION = 4`）及 `daemon_ra_runner.parse_region_caps()`：
- **`GLB` 地区**：最多 **`3` 个并发线程**（即使命令行传入更大值也会被自动截断至 `3`）；
- **其他所有地区**（`USA / EUR / ASI / KOR / DEU / HKG / GBR / CHN / IND / AMR`）：最多 **`4` 个并发线程**（即使命令行传入更大值也会被自动截断至 `4`）。

### 5. 全指标过线自动 `PATCH` 标签/别名规则（无需事前询问，事后提示）

- 只要候选因子通过全部参数与硬检门槛（RA `0 FAIL` + `SC < 0.65` + 池内正交 + `PC < 0.70` 打 **`Useful`**；同簇出现更高 `Margin` 冠军则自动升级替换并将旧版降为 **`SC_PASS`**；仅 PC 未过者打 **`SC_PASS`**，统一写别名 `SC 0.xxx PC 0.xxx`），**直接自动执行 `PATCH /alphas/{id}` 修改标签与别名，随后在汇报中向用户提示已修改内容即可，无需再事前询问确认**；
- **红线不变**：任何情况下**严禁自动调用 `POST /alphas/{id}/submit`**（最终提交仍完全由用户本人操作）。

---

## 三、如何快速切换或调用某条路线

- **继续「多域星阵路径」**：在启动口令里明确指定路线 ②。广州现有守护仍按已有部署运行。
- **回退「基础优化路径」**：按 [D1_RA_BASELINE_V1_MANUAL.md](file:///c:/Wq/WorldQuant%20Brain/docs/整理与研究/workflow/D1_RA_BASELINE_V1_MANUAL.md) 恢复广州启动命令至 `EUR,USA` 冻结版参数。
- **人工单启「亚太孤岛实验线」**：在对话中明确指示“按「亚太孤岛实验线」独立配置启动 `ASI-D1` 探索（落盘 `data/asi_isolated_ledger.db` 并记录至 `asi_experiment_log.md`）”。
- **显式启动路线 ④「锻造闭环路径」**。入口、验收命令和日志位置见 [START_HERE.md](../goal/START_HERE.md)。
- **当前默认路线 ⑥「日配额产出路线」**。在 EUR/TOP2500/D1 每 3 小时巡检，按 [路线⑥运行日志](整理与研究/records/experiments/ROUTE6_RUN_LOG.md) 接续。路线①和⑤的断点见 [启动指南](../goal/START_HERE.md)。
