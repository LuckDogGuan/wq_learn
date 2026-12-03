---
name: wq-d1-closed-loop
description: "WorldQuant BRAIN D1-Only RA 跨 AI 工具通用闭环技能（主 Agent 方向决策 + 子 Agent 控制变量优化 + 自动精简上下文）。在启动新一轮因子挖掘、2小时定时复盘、切换 AI 工具或执行 /compact 后调用。"
---

# WorldQuant BRAIN D1-Only 跨工具闭环技能 (`wq-d1-closed-loop`)

本技能以本地状态接续「采集 → Stage 1–2 快筛剪枝 → Stage 3 控制变量精修 → Stage 4 终检打标 → 有效/无效归因」。

## 1. 启动第一步：只读加载轻量核心上下文（防上下文爆炸）

1. 应用 `AGENTS.md`。按 `goal/START_HERE.md` 和 `goal/run_config.json` 的 `default_track_id` 接续。路线⑤读取 [SA 手册](../../../docs/sa_own_35/SA_OWN_35_WORKFLOW.md) 和独立台账，沿用本技能的 DSH 巡检步骤。显式启动路线④时，运行 `forge handoff` 并使用 [AlphaForge SOP](../../../docs/alphaforge_v4/ALPHAFORGE_V4_WORKFLOW.md)。
2. 核验摘要所指的上轮批次及 `case_id`，按需抽读 `CORE_STATE.json` 和 `OPTIMIZATION_LEDGER.json` 的原始条目。派单时只取 `goal/run_config.json` 的 `subagent_profile`。运行日志、完整台账和历史对话留存，遇具体证据缺口再查询。

> 若后续流程修改效果不如预期，随时对照或回退至冻结基准版：`docs/整理与研究/workflow/d1_ra_baseline_v1_frozen.json` 与 `docs/整理与研究/workflow/D1_RA_BASELINE_V1_MANUAL.md`。

## 2. 主 Agent + 子 Agent 闭环四步法

### 每轮定时巡检 · DSH 派单

GPT 主控复杂归因、研究决策和流程变更。计数、字段与指纹等可独立验收的简单事项默认交 DSH 子代理，按运行配置的 `subagent_profile` 分工。

1. 加载 `goal/run_config.json` 的 `subagent_profile`。本轮先用 `dsh_worker_config` 将会话绑定到指定 Hub 路由，设置 `mode=hub`、`enabled=true`、`escalate_on_failure=false`，确认 flash 绑定是 `default_provider/default_model`。调用 `dsh_worker_probe` 验证同一模型的工具调用。
2. 探测通过后，每轮至少调用一次 `dsh_run_worker`（`tier=flash`、`effort=high`），按[子代理简报模板](../../../docs/agents/SUBAGENT_BRIEF_TEMPLATE.md)派发真实的只读核验。轻量检查可委托核对当前批次设置、计数或指纹；没有新批次时取首个可推进的 `pending` 项。广州或平台不可用时派发本地只读任务。
3. 主 Agent 独立核对回执和证据，再汇报并在巡检记录保存 DSH job ID、实际 provider/model、最终状态和返回的 token 用量。只有真实任务回执可记作已执行。若绑定、探测或派单失败，记录失败步骤和具体工具错误，由主 Agent 继续其他可核验事项，本轮分开标明 DSH 状态。

### 任务时长、动态定时排班与长任务轻量检查

创建或更新定时巡检时，按 `goal/run_config.json` 的 `schedule_and_redundancy` 执行：

- **动态排班与防空转铁律**：严禁死守 24 小时无差别 `0 */3 * * *`（会导致满额休眠期无效空转、且错过换日与批次收网节点）。定时必须对齐**纽约换日时间（冬令时 `13:00 CST` / 夏令时 `12:00 CST`）**及当前在跑批次预计完工时间，默认活跃窗 `10 13,15,18,21,0 * * *`（配 `ExactTiming=true` 零抖动），满额无免费队列时跳过 `00:30–13:00 CST` 静音休眠。当任务阶段、批次 ETA、剩余配额或用户指令变化时，必须主动 `manage_task(kill)` 取消旧定时并重建唯一新定时（始终仅保留 **1 个** 活跃定时任务，且 Prompt 同步最新规则）。
- 按运行配置的 `direction.region_execution_rule` 同时只推进一个地区。该地区可并行多个 category。切换前清点已发、完成与未观测，巡检仍逐区留存计数。
- 结合工作量和运行强度，为每个常规任务安排 **3–24 小时**。开工时记录开始时间、计划结束时间、批次范围、预期运行方式和本轮通过条件。
- 新地区或新思路可用 **最多 2 小时**做单一范围试点。按 `task_windows` 记录基线、限额和停止时间，截止即停止新增派发并核对结果。优先在熟悉地区当前队列、额度和并发留有余量时启用。
- 活跃运行期预计超过 **6 小时**时，开工后的首次检查和相邻检查的间隔均不得超过 **4 小时**；满额休眠期无需空转检查，待换日窗口（如 `13:10 CST`）再唤醒。
- 熟悉地区按 `stable_region_review` 决定是否隔一轮做完整复盘。发现停滞、设置偏离或数量异常时当轮恢复完整复盘。
- 轻量检查只读核对批次及设置是否与计划一致、已完成数量、满足本轮条件的数量。查广州台账和配额时按 `goal/run_config.json` 的 `quota_alpha0_switch.inspection` 调用广州 SSH MCP。待判定单列。发现停滞、设置偏离或数量异常时记录具体差异，避免重复派发。完整归因和终检按下面的闭环步骤执行。

### Step A · 主 Agent 验真上轮结果并输出「有效 / 无效」归因
1. 按 `goal/run_config.json` 的 `quota_alpha0_switch.inspection` 通过广州 SSH MCP 只读查询最新完成批次和配额。本地 `data/wq_v2_ledger.db` 可用于核对已同步的历史批次。
2. 与母版基线（Parent Baseline）对比，复核已有归因的编号，只将新的归因追加至 `docs/agents/OPTIMIZATION_LEDGER.json`：
   - **`[有效] xxx 的情况是有效的`**：写明在什么 Region/Dataset/母版上，单改了哪 1–2 个参数，使 Sharpe / 2Y / Fitness / Margin / PC 改善了多少；
   - **`[无效] yyy 的情况是无效的`**：写明什么改动导致指标劣化或超时，提取禁止重演规则。
3. 对任何新产出的 RA 硬检 `0-FAIL` 候选，立即按 Stage-4 规程执行：
   - 同步最新全量 OS（`LocalSCEngine.sync_os_alphas(client)`）算本地 SC `< 0.65`；
   - 按 **`Margin (bp)` 降序** 做池内两两正交剪枝（`< 0.68`）；
   - 串行查远程 PC（`pc_poller.py` 调用 `GET /alphas/{id}/correlations/prod` 解析 `records: [[min, max, alphas], ...]` 范围分布表）与官方 `/check`：
     - **严控 `PC < 0.70` & 过线自动 PATCH**：仅当 `pc_max < 0.70`（且 RA 0-FAIL + SC < 0.65 + 池内正交最高 Margin）才打主力 **`Useful`** + 别名 `SC 0.xxx PC 0.xxx`；**只要全部指标与参数过线，直接自动执行 `PATCH /alphas/{id}` 打标/改别名（含同簇高 Margin 自动升级替换，旧版降为 `SC_PASS`）并在回复中向用户提示，无需事前询问**（**仍绝对禁止调用 `POST /alphas/{id}/submit`**）；若 `PC >= 0.70` 即使触发 `+10%` Sharpe 官方豁免也建议少交（标记 `PC_EXEMPT_HIGH_PC_HOLD`）；
     - **PC 范围分布表定量判据（`parse_pc_histogram_records` · 已适当放宽多优化 1 轮）**：若 `0.70 <= pc_max <= 0.78` 且 `>= 0.70` 桶内生产因子总数 `alphas <= 10`、`>= 0.80` 桶 `alphas <= 2`，判定 `PC_RESCUE_NEAR_SPARSE`，值得回 Stage 3 专项优化 **`2–3` 轮（最多 3 轮）**；若 `>= 0.70` 区间数据很多（`alphas > 10`）或 `>= 0.80` 桶 `> 2` 或 `pc_max > 0.78` 或优化满 `3` 轮无改变，判定 `PC_ABANDON_CROWDED_OR_STALLED`，果断放弃继续压 PC，打 `SC_PASS` + 内部标记 `PC_STUCK_DORMANT` 休眠归档（严禁调 `/submit`）。

### Step B · 种子因子（Seed Factor）采集与 Stage 1–2 标准化快筛

补队、换地区或换 Universe 前，按 [地区与 Universe 选择](../../../docs/alphaforge_v4/ALPHAFORGE_V4_WORKFLOW.md#地区与-universe-选择) 核平台设置、市场结构、字段覆盖及可比漏斗。为新坐标写出经济假设，只在证据支持时启用短试点。
1. **种子筛选固定规则**（`wq_research_v2/src/wq_research_v2/field_screener.py` · 融合华子哥四差距 + 顾问课堂 53 课 `worldquant-classroom-reference`）：
   - **选新集/低拥挤**：优先 `Alphas=0` 免额集（`2026-12-06` 截止）或 `aCnt <= 10` 或 WDS 产率 `osis/info < 10%` & `Sharpe > region_mean`；
   - **选有经济含义与高倍率塔**：先明确经济假设与预期正负方向，瞄准 `Value Factor > $1.5` 空白/高倍率金字塔；
   - **硬覆盖与类型门槛**：`coverage >= 0.75`（优选 `>= 0.80`）、`dateCoverage >= 0.60`（`>= 5–8` 年）、纯 `MATRIX` 优先（伪单值 `VECTOR` 只测 `vec_avg`），剔除元数据陷阱与黑名单；
   - **陌生字段 6 步探查**：必要时用 `build_datafield_inspection_probes()` 在 `Neutralization=NONE, Decay=0, testPeriod=P0Y0M` 下查真实非零覆盖与更新频率（`ts_std_dev(x, 5/22/66) != 0`）。
2. **Stage 1–2 标准化默认设置与 `FAST/QUICK` 模式**：
   - **一阶段与二阶段严格锁定 `decay = 0`**、默认 **`neutralization = "SUBINDUSTRY"`**、**`testPeriod = "P0Y0M"`**；**`maxTrade` 固定流程：一阶段初筛可 `OFF`，二至四阶段默认全部开启 `maxTrade = "ON"`**（仅 `2Y Test` 暂不开启，定于 **`2026-12-10`** 尝试）；
   - **阶段 1 与阶段 2 允许使用 `FAST/QUICK` 模式**（`simulationMode="QUICK", visualization=false`）加速初筛；
   - 满 48 条正向 `Sh >= 0.80` 命中率 `< 2%` 自动早停；晋级种子经 `seed_pruner.py`（`jaccard_max=0.78, max_per_field=2, max_per_dataset=6`）去重并做本地 SC `< 0.68` 初筛。

### Step C · 主 Agent 派发子 Agent 执行 Stage 3 控制变量优化（强制 `FULL` 模式）

专项精修先按 [原始检查项](../../../docs/alphaforge_v4/ALPHAFORGE_V4_WORKFLOW.md#按检查项做专项精修) 找到失败母版和对照。一个 Alpha 可有多个失败项，每轮只针对一个主失败项和一个变量。
1. 进入 Stage 3（`POOL_A` 种子 `Sh >= 1.25` 冲刺 `0-FAIL`）**严禁使用 `FAST/QUICK` 模式，强制锁定 `simulationMode="FULL"`**。
2. 主 Agent 按 `goal/run_config.json` 的 `subagent_profile` 通过 DSH Crew MCP 完成探测，再向子 Agent 下达明确指令：
   - 冻结母版核心字段，**每轮只允许修改 1–2 个参数（控制变量法）**；
   - **标准参数轮询序列**：
     - 轴 1（Decay 轮询）：全局 `decay` 集合严格限定为 **`{0, 5, 10, 20}`**——一二阶段只跑 `decay=0`，**三阶段及以后按需轮询 `{5, 10, 20}`**（对照 `decay=0` 基线防断崖）；对应衰减算子（如 `ts_decay_linear`）窗口亦默认取 **`{5, 10, 20}`**；
     - 轴 2（Neutralization 轮询）：固定最优 Decay，轮询 `SUBINDUSTRY` → `INDUSTRY` / `REVERSION_AND_MOMENTUM` / `CROWDING` / `STATISTICAL`；
     - 轴 3（单一短板手术 & **通用降换手 9 法工具箱**）：按 8:2 优先级（80% 王哥 + Top100 顾问 + 管理员/课堂53课）针对唯一 FAIL 项做单步改造；**Stage 2–4 固定开启 `maxTrade="ON"`** 且**所有流程必须检查换手率（`evaluate_turnover_action`）**：若 `TO > 18%` 则按单变量控制法从 **Gold-81 降换手 9 法**中逐项验证——① `maxTrade="ON"`；② `decay ∈ {5, 10, 20}`；③ 首选 `ts_target_tvr_decay(alpha, lambda_min=0, lambda_max=1, target_tvr=0.02)`；④ `ts_target_tvr_hump`；⑤ `ts_decay_linear(5/10/20)`；⑥ `ts_mean(5/10/20)`/`ts_sum`+`ts_backfill` 消稀疏假换手；⑦ `hump(0.01)`（无 `tail(newval=0)` 且非 `ASI`）；⑧ 流动性分层衰减 `if_else(rank(adv20)>0.5, ts_decay_linear(x,5), ts_decay_linear(x,20))` + `winsorize`/`tail`/`truncation`；⑨ `bucket` 分档或切宽中性化（`COUNTRY`/`SECTOR`/`MARKET`/`CROWDING`/`SLOW`）。永久禁 `trade_when`、`lambda_max>1` 及 Gold 无权限算子（`ts_target_tvr_delta_limit`/`hump_decay`/`ts_decay_exp_window`/`ts_median`）；**若 `TO < 8%`（或 `TO <= 12.5%` Fitness 地板拐点且无需提 Margin）则跳过降换手**。
   - **2–3 轮止损休眠铁律（`should_shelve_stalled_seed`）**：若某种子连续专一优化 **2–3 轮** 仍无有效提升，立刻停止消耗额度，打上 `STALLED_DORMANT_AFTER_3_ROUNDS` 标签连同瓶颈原因归档，留待未来找到新优化方法再定向唤醒。
    - **DSH 派单**：按 [子代理简报模板](../../../docs/agents/SUBAGENT_BRIEF_TEMPLATE.md) 执行。同一个子代理负责同一项简单核验，默认只回传结果。确需文件时，只能新建派单明确指定的路径。每个子代理最多 4 轮，达到上限后停止派发并保留会话与对话。GPT 复核证据、负责复杂归因、确定方向并落账。探测失败时记录 MCP 返回的具体错误，由主 Agent 继续能独立验真的工作。
    - **证据分级**：结论一律标 `[V]` 已验证 / `[R]` 有报告未复核 / `[C]` 条件成立 / `[U]` 未验证，写账本时必须带标与适用坐标（见 `docs/agents/TODO_20261127.md` §0）。
    - **无新指令时**：按 `docs/agents/TODO_20261127.md` 自上而下执行第一个 `pending` 项，做完立即标记。
3. **嵌套层数治理**：
   - 调用 `compute_expression_nesting_metrics(expr)` 检查 `operator_count` 与 `nesting_depth`；
   - 优先保持 `operator_count <= 6`、`nesting_depth <= 4`；若 `nesting_depth >= 5` 或 `operator_count >= 7`，必须打上 `OVER_NESTED_TEMP_PC_FIX` 标签并完整记录每一层参数。

### Step D · 状态回写与上下文收敛
每轮结束时，更新 `docs/agents/CORE_STATE.json`、`docs/agents/OPTIMIZATION_LEDGER.json` 及对应地区档案（`docs/整理与研究/regions/*.md`），向用户汇报：
1. 上轮验证结论（**哪些有效 `[有效]`、哪些无效 `[无效]`**）；
2. 新增 `Useful`（按 Margin 降序）与 `SC_PASS` 清单；
3. 下轮主 Agent 锁定的 1–2 个控制变量优化方向。
