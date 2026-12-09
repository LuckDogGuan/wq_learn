# WorldQuant BRAIN 多日操作系统级任务调度与自动闭环实施计划（JobOS v1.0）

> **用途**：本文件既是 `/plan` 审批蓝图，也是后续**跨会话一键启动与分子代理并行实施**的真源计划文档（审批通过后同步落盘一份至仓库 `docs/整理与研究/workflow/OS_MULTIDAY_SCHEDULER_PLAN.md`）。  
> **适用红线**：100% 继承 `AGENTS.md` 硬红线——严格 `delay=1`、Decision #3（永久禁 `+`/`*`/`trade_when`）、红线 #8（`≤ 2` 数据类别 / `MATCHES_PYRAMID.effective >= 1`）、零自动 `/submit`、PC/回测/提交三者互斥、非提交不无端 `/check`、`GLB <= 3` 线程、他区 `<= 4` 线程、广州 `< 512M` RAM、零修改 `legacy_core/`。

---

## Goal Description

将当前依赖单批次人工投递的广州路线①守护进程，升级为**类操作系统（OS）级多日任务调度与闭环系统（JobOS）**：

1. **多日多任务队列（每次排约 3 天、低于 1 天自动补 3 天、绝不超 5 天）**：一次性排入约 **`3` 天量**（约 `14,400` 条 `≤ 2` 类合规表达式），当剩余可跑余量跌破 **`< 1` 天（`< 4,800` 条）** 时触发补队再添 **`+3` 天量**（使总余量始终稳在 `3–4` 天、严守 `≤ 5` 天上限），严格按用户指定地区顺序 **`EUR > USA > GLB > GBR > IND > ASI`** 接力推进（其他未列出地区一律不跑）；
2. **类 OS 进程生命周期控制（硬编码参数化 CLI，零重启热生效）**：支持对任意任务执行 **`enqueue`（入队）/ `suspend`（挂起）/ `freeze`（冻结）/ `resume`（恢复）/ `delete`（删除）/ `reprioritize`（改优先级/插队）/ `set-slots`（动态热调槽位 `1..4`，`GLB <= 3`）**；
3. **动态派生与优先级抢占插队（1-B 全自动开跑 + 完整台账）**：
   - 例：已排 `Job 1 (5,000)`、`Job 2 (3,000)`、`Job 3 (4,000)`；
   - `Job 1` 跑完触发**纯硬编码确定性回调 `on_job_completed`**，精确输出「总数 / 耗时 / 过 1 阶 (`Sh>=0.80`) / 过 2 阶 (`Sh>=1.25`) / 过 3 阶 (`≤2` 类真 `0-FAIL`)」明细；
   - 若发现可优化种子，**自动生成 `Job 4`（Stage 3–4 FULL 优化）并提权插队到 `Job 1` 之后、`Job 2` 之前直接开跑**；若产生真 `0-FAIL` 且本地 `SC < 0.65` 因子，**自动登记 `Job 5`（独占窗口单槽 `PC` 查询，`max_slots=1, check=OFF`）**，待回测暂停或满额休眠窗独占执行；
4. **弹性日额区间（只限大概范围，留足动态微调空间）**：
   - 每日总预算 `4,800 / 5,000`（**每天固定保留 `200` 机动安全垫**，`api_remaining_floor = 200`）；
   - **Stage 1–2（`QUICK`）软范围**：`2,000 – 2,500` 条/天；
   - **Stage 3–4（`FULL, maxTrade=ON`）软范围**：`1,500 – 2,000` 条/天；
   - 余下 `300 – 800` 条作为自适应弹性池，根据当日命中率自动倾斜给高产阶段；跑满 `4,800` 后自动静音休眠至次日纽约换日 `13:00 CST`；
5. **模板双环持续轮动（含旧仓差异模板注入）+ 字段轮动与自动好坏标记/拉黑**；
6. **本地离线同步筛选分类（复用已找回的 `alpha_screen_cli.py`）**：一键安全快照拉取广州 SQLite 至本地，**全程离线运行**分类与本地 SC（零 `/check`、零抢占广州 worker 池）；
7. **三时段固定巡检**：**早 `08:10 CST`、下午 `13:10 CST`（纽约换日后 10 分钟）、晚 `19:10 CST`**（`10 8,13,19 * * *`，`ExactTiming=true`），满额休眠期不空转，可顺畅衔接次日 `13:10 CST` 启动。

---

## User Review Required

> [!IMPORTANT]
> **请重点确认以下 3 项关键边界（确认后即进入编码与部署）**：
> 1. **关于 `GLB` 启用范围（与 `AGENTS.md` 硬红线 #7 对齐）**：`AGENTS.md` 原默认不跑 `GLB` 除非用户明确指定；你已明确在多日顺位中指定 `EUR > USA > GLB > GBR > IND > ASI`，本计划将在 `run_config.json` 中显式登记此顺位，并在代码层**永久硬锁 `GLB <= 3` 线程（每批占 2 槽）**，且仅在 `EUR` 与 `USA` 当前任务跑完后才顺延进入 `GLB`。
> 2. **关于 `Job 5`（PC 查询任务）与回测的严格互斥**：`Job 4`（Stage 3–4 优化）可在 `Job 1` 完成后**立即插队开跑**（同属回测）；而 `Job 5`（单槽 PC 查询）因与回测共享平台 worker 池，**默认采用「互斥独占模式」**——仅在当日回测达 `4,800` 休眠窗（如 `08:10–13:00 CST`）或手动将回测切为 `PAUSED` 时启动，绝不与回测并发！若你希望 `Job 5` 在 `Job 4` 结束后立即**自动暂停回测 30 分钟跑 PC、跑完再自动恢复回测**，请在反馈中注明（默认先采用“休眠窗独占 + 手动触发”更稳妥，避免在当前平台 PC 集群降级期白白停掉回测）。
> 3. **本地筛选分类脚本确认**：已为你找回此前忘记路径的本地/广州筛选代码——位于 [alpha_screen_cli.py](file:///c:/Wq/WorldQuant%20Brain/wq_research_v2/src/wq_research_v2/alpha_screen_cli.py) 与 [alpha_screening.py](file:///c:/Wq/WorldQuant%20Brain/wq_research_v2/src/wq_research_v2/alpha_screening.py)。本计划将其封装为本地一键命令 `sync_and_screen_local.py`，**强制关闭 `--live`（零 `/check` 调用）**，完全在本地完成同步、分类、本地 SC 和报表导出。

---

## System Architecture

```mermaid
flowchart TD
    subgraph CTL["外部控制面 (硬编码 CLI + 热加载 JSON)"]
        CLI["wq_os_ctl.py<br/>enqueue / suspend / freeze / resume<br/>delete / reprioritize / set-slots / status"]
        CFG["runtime_control.json<br/>每 15s 热加载 (无需重启)"]
    end

    subgraph OS["广州多日任务调度内核 (JobOS · <250M RAM)"]
        TQM["TaskQueueManager (SQLite managed_jobs)<br/>• 优先级堆 + 地区瀑布 EUR>USA>GLB>GBR>IND>ASI<br/>• 软预算引擎: S1-2 (2000-2500) / S3-4 (1500-2000) / 留200<br/>• 满额自动休眠至 13:00 CST 换日唤醒"]
        SEM["WeightedSlotSemaphore.set_limits()<br/>• 热调 1..4 槽 (GLB<=3, 他区<=4)<br/>• 降槽等在途自然收口，绝不强杀"]
        ROT["轮动与注册表层<br/>• 模板双环 (GOOD/UNV + legacy差异模板)<br/>• 字段轮动 (GOOD_FIELD 标记 / 差字段自动拉黑)"]
        CB["硬编码回调 on_job_completed(job)<br/>• 0 LLM 确定性统计: 总数/耗时/过1阶/过2阶/过3阶<br/>• 写入 job_reports/*.json + JOB_COMPLETION_LEDGER.md<br/>• 自动派生 Job4 (S3-4 FULL 插队开跑) + Job5 (待独占PC)"]
    end

    subgraph LOCAL["本地离线同步筛选 & 人工提交端"]
        SYNC["sync_and_screen_local.py<br/>• sqlite3 .backup + scp 快照拉回本地<br/>• 离线运行 alpha_screen_cli (无 --live / 零 /check)<br/>• 本地 105-OS SC + <=2类分类总表"]
        PC["pc_batch_harvester.py<br/>• 互斥独占 / max_slots=1 / check=OFF"]
        SUB["submit_alphas_v2.py<br/>• 本地SC -> 远端SC/Check -> Check -> Submit"]
    end

    CLI --> CFG --> TQM
    ROT --> TQM --> SEM
    SEM --> CB
    CB -- "高优插队 Job4 (S3-4 FULL)" --> TQM
    CB -- "登记 Job5 (独占PC队列)" --> PC
    TQM -. "本地只读快照同步" .-> SYNC
    SYNC --> PC --> SUB
```

---

## Proposed Changes

按依赖顺序拆分为 **6 个独立工作包（WP1–WP6）**，天然支持**主 Agent + DSH 子代理并行实施**（所有文件均在 `wq_research_v2/`、`scripts/ops/`、`goal/`、`docs/` 下，**零修改 `legacy_core/`**）：

---

### Component 1 · OS 级任务状态机与热调槽内核（WP1 · 主 Agent 主导）

#### [MODIFY] [sim_runner.py](file:///c:/Wq/WorldQuant%20Brain/wq_research_v2/src/wq_research_v2/sim_runner.py)
- 在 `WeightedSlotSemaphore` 新增线程安全热调方法 `set_limits(max_slots: int, max_per_region: int | None = None, region_caps: dict[str, int] | None = None)`：
  - 始终通过 `max_threads_for_region()` 强制封顶（`GLB <= 3`、其他地区 `<= 4`）；
  - 调大槽位时增加 `_available` 并调用 `_cond.notify_all()` 立即放行等待线程；
  - 调小槽位时允许 `_available` 暂为负值（不强杀在途回测），待在途 `release()` 归还后自然收敛至新上限。

#### [NEW] `wq_research_v2/src/wq_research_v2/job_os_manager.py`
- 硬编码总管类 `JobOSManager`，基于 SQLite WAL 新增 `managed_jobs` 表与 `job_events` 审计表：
  - **完整 OS 状态机**：
    - `PENDING`（就绪排队）
    - `RUNNING`（执行中）
    - `SUSPENDED`（挂起：保留进度，随时 `resume` 续跑）
    - `FROZEN`（冻结：禁止自动恢复或插队抢占，需显式 `unfreeze`）
    - `COMPLETED`（已完成并执行过回调）
    - `DELETED`（逻辑删除归档，保留 SQLite `COMPLETED_FULL` 历史行永不抹除）
  - **核心参数化 API**：
    - `enqueue_job(job_id, name, region, universe, stage_band, sim_mode, batch_prefix, planned_items, priority=100, parent_job_id=None, auto_derive_s3=True)`
    - `suspend_job(job_id, reason)` / `freeze_job(job_id, reason)` / `resume_job(job_id)` / `delete_job(job_id)` / `set_priority(job_id, new_priority)`
    - `pick_next_runnable_job(daily_usage, budget_cfg, region_order)`：按「当前活跃地区优先 → 优先级升序（数字越小越高，如自动派生 `Job 4` 默认 `priority=10` 抢占 `Job 2/3` 的 `priority=100`）→ 阶段软预算合规」选取下一个 Job；
  - **弹性日额预算控制器 `DailyStageBudget`**：
    - 默认参数（全部可外部 JSON/CLI 修改）：`daily_hard_cap=4800`、`daily_reserve=200`、`stage12_min=2000`、`stage12_max=2500`、`stage34_min=1500`、`stage34_max=2000`；
    - 当 `stage12` 达 `2,500` 上限时自动把额度让给 `stage34`（如 `Job 4`）；若 `stage34` 队列暂无任务，允许弹性池在 `4,800` 内继续推进 `stage12` 不浪费额度。

#### [NEW] `wq_research_v2/src/wq_research_v2/runtime_control.py` & `scripts/ops/wq_os_ctl.py`
- 热控制文件 `data/route1_eur_top1200/runtime_control.json`（每 15s 由守护进程原子读取），支持参数化命令行一键操作（兼容本地直控与 `--ssh guangzhou` 远控）：
  ```powershell
  python scripts/ops/wq_os_ctl.py status                         # 查看所有 Job 状态、进度、6h估算、预计天数
  python scripts/ops/wq_os_ctl.py set-slots --slots 2 --cap EUR:2 # 无重启热调槽位
  python scripts/ops/wq_os_ctl.py pause-all / resume-all         # 安全暂停/恢复（腾出池子跑PC或提交）
  python scripts/ops/wq_os_ctl.py suspend JOB_002                # 挂起任务2
  python scripts/ops/wq_os_ctl.py freeze JOB_003                 # 冻结任务3
  python scripts/ops/wq_os_ctl.py reprioritize JOB_004 --prio 5  # 提权插队
  python scripts/ops/wq_os_ctl.py delete JOB_009                 # 删除未跑任务
  python scripts/ops/wq_os_ctl.py set-budget --s12 2000:2500 --s34 1500:2000 --reserve 200
  ```

---

### Component 2 · 硬编码完成回调、自动派生 `Job 4/5` 与进度估算器（WP2 · 主 Agent + DSH 协作）

#### [NEW] `wq_research_v2/src/wq_research_v2/job_callback_engine.py`
- 纯确定性硬编码回调 `on_job_completed(job, ledger, os_mgr)`（0 LLM 依赖）：
  1. **硬编码聚合漏斗与耗时**：从 `sim_tasks` 按 `batch_prefix` 精确计算：
     - `planned_total / completed / dedup_skipped / unobserved / failed`
     - `started_at / finished_at / elapsed_minutes / throughput_per_hour`
     - **过 1 阶段（正向 `Sh >= 0.80`）**：条数、命中率、Top 5 ID
     - **过 2 阶段（正向 `Sh >= 1.25`）**：条数、命中率、晋级种子明细（自动 `seed_pruner` Jaccard 去重）
     - **过 3 阶段（真 RA `0-FAIL` 且 `category_count <= 2` / `effective >= 1`）**：条数 + 完整指标清单（Margin / Sh / Fit / TO / 金字塔）
  2. **自动落盘战报与台账**：
     - 写入 `data/job_os/reports/<job_id>_summary.json`；
     - 自动追加一行结构化记录至 `docs/整理与研究/records/experiments/JOB_COMPLETION_LEDGER.md`；
  3. **自动派生并插队（用户选定 1-B）**：
     - **派生 `Job 4`（Stage 3–4 FULL 优化）**：当上游 `QUICK` Job 产出 `>= 1` 条过 2 阶段种子（或近线 1-FAIL）且 `auto_derive_s3=True` 时，调用硬编码精修生成器（锁定 `≤ 2` 类、`FULL`、`maxTrade="ON"`、`decay ∈ {5, 10}` + 优势中性化），生成批次 JSON 写入 `normal_inbox/`，并以 **`priority = max(1, parent.priority - 10)`** 自动入队抢占后续低优 Job 直接开跑，同时在 `job_events` 与 `JOB_COMPLETION_LEDGER.md` 留下完整父子血缘记录；
     - **登记 `Job 5`（PC 查询任务）**：当 `FULL` Job 产出真 `≤ 2` 类 `0-FAIL` 且本地 `SC < 0.65` 因子时，自动写入 `PENDING_EXCLUSIVE_PC` 队列（供休眠窗或暂停回测后 `pc_batch_harvester --slots 1` 单槽无 `/check` 收割）。

#### [NEW] `wq_research_v2/src/wq_research_v2/progress_estimator.py`
- 硬编码进度、6 小时产能与多日排期估算器：
  - 基于近 60 分钟实际每槽吞吐（`QUICK` 与 `FULL` 分别滑动平均），输出：
    - 当前 Job 剩余条数 & 预计完工时刻（CST）；
    - 下一巡检窗（早 `08:10` / 午 `13:10` / 晚 `19:10`）前预计能完成的条数与 Job 列表；
    - 当日 `4,800` 额度预计打满时刻；打满后距离次日 `13:00 CST` 换日的可用静音时长（可供独占 PC 收割）；
    - 全队列剩余可跑天数与**低水位补队触发器（`low_waterline_days = 1.0`，即 `< 4,800` 条）**：一旦剩余余量 `< 1` 天，立即告警/自动触发下一轮 **`+3` 天（`~14,400` 条）** 计划生成并入队，同时硬约束入队后总余量不超过 `5` 天。

---

### Component 3 · 模板双环增强（旧仓差异模板筛选注入）+ 字段轮动与自动好坏标记（WP3 · DSH 筛选审计 + 主 Agent 集成）

#### [NEW] `wq_research_v2/src/wq_research_v2/legacy_template_harvester.py`
- **只读扫描** `legacy_core/Core/factor/templates/forum_catalog/分类模板/待验证/*/templates.json`（8 大类）及 `all_operator_templates.py`（绝不修改 `legacy_core/` 任何文件）：
  1. 标准化占位符（`{x}`）与窗口参数（`ts_decay_linear ∈ {5, 10, 20}`）；
  2. 100% 过 Gold-81 `ExprValidator` + Decision #3 过滤（剔除所有含 `+`/`*`/`trade_when` 或无权限算子的模板）；
  3. 计算与现有 `route1_dual_ring_state.json`（GOOD / UNV / BLACKLISTED / STAGE3_ONLY）的 AST/Token Jaccard 相似度，**只筛选结构差异度高（`max_jaccard < 0.65`）且未拉黑的全新骨架**；
  4. 批量注入 `route1_dual_ring_state.json` 的 `UNVERIFIED` 环，配合 `good_cursor / unv_cursor` 持续轮动，满 100 盲筛样本自动晋升 `GOOD` 或拉黑 `BLACKLISTED_STAGE12`。

#### [NEW] `wq_research_v2/src/wq_research_v2/field_rotation_registry.py`
- 统一管理 `(region, universe, dataset_id, field_id)` 轮动指针与好坏自动判定（对接既有 `BlacklistRegistry`，**严禁拉黑算子**）：
  - **字段轮动**：按 `last_used_at` + 状态权重轮动，确保同一数据集下所有达标字段均匀覆盖，避免反复死磕少数热点字段；
  - **差字段自动拉黑**：
    - `>= 32` 条有效盲筛且 `0` 条正向 `Sh >= 0.80` → 自动标 `FAST_DEMOTED`（本轮停用，记档原因）；
    - `>= 100` 条有效盲筛且 `0` 条 `Sh >= 1.25` 且 `Sh >= 0.80` 命中率 `< 1.5%` → 自动标 `FIELD_BLACKLISTED`（同 `(region, universe)` 永久跳过，支持一键恢复）；
  - **好字段自动标记**：
    - 产出 `>= 2` 条 `Sh >= 1.25` → 标 `GOOD_FIELD`；
    - 产出任意 `≤ 2` 类真 `0-FAIL` → 标 `CHAMPION_FIELD`（优先进入同集经济学成对与严控双类精修池）；
  - 持久化落盘至 `wq_research_v2/config/field_scoreboard.json` 与 `docs/整理与研究/records/rules/FIELD_SCOREBOARD_BY_REGION.md`。

---

### Component 4 · 3 天滚动多地区队列生成器（`< 1` 天自动补 `+3` 天，`EUR > USA > GLB > GBR > IND > ASI`）（WP4 · DSH 辅助元数据筛选 + 主 Agent 生成）

#### [NEW] `wq_research_v2/scripts/build_multiday_region_queue.py`
- 硬编码参数化滚动排程脚本（默认 `--target-days 3.0 --low-waterline-days 1.0 --max-runway-days 5.0`），按用户指定地区顺位 **`EUR > USA > GLB > GBR > IND > ASI`**（严格排除其他地区）每次生成约 **`3` 天量（`~14,400` 条）**；当现有队列剩余 `< 1` 天（`< 4,800` 条）时再自动补齐 `+3` 天量（始终不超 5 天）：
  - **Region 1 · `EUR/TOP1200/D1`**（首批 Day 1–2 主力，承接当前在跑 `000_00_R1_LE2CAT`）：
    - 方式 A（同集经济学成对 `effective=1`）+ 方式 B（同类多腿 `effective=1`）+ 方式 C（严控双类 `effective=2`）+ 新注入旧仓差异模板双环轮动；
  - **Region 2 · `USA/TOP3000/D1`**（Day 2–3 接力）：同集经济学配对 + `field_rotation_registry` 未拉黑高覆盖蓝海字段 + 严控 `≤ 2` 类双环；
  - **Region 3 · `GLB/TOP3000/D1`**（后续补队接力，代码硬锁 `GLB <= 3` 线程 / 2 槽每批）：严选高覆盖 `GLB` 蓝海数据集经济学配对 + 模板双环；
  - **Region 4–6 · `GBR/TOP700` → `IND/TOP500` → `ASI/MINVOL1M`**（后续 3 天滚动补队接力）：按相同硬门禁（Gold-81 + `delay=1` + `≤ 2` 类 + 字段/模板轮动）预排标准 Job，任一地区跑完/早停即自动顺延切换下一地区。

---

### Component 5 · 守护进程集成 + 本地一键离线同步筛选（WP5 · 主 Agent 主导）

#### [MODIFY] [daemon_ra_runner.py](file:///c:/Wq/WorldQuant%20Brain/wq_research_v2/src/wq_research_v2/daemon_ra_runner.py)
- 接入 `JobOSManager`、`RuntimeControl`（每 15s 热加载 `slots / global_state / job_overrides`）、`DailyStageBudget`（`1-2阶 2000-2500 / 3-4阶 1500-2000 / 每日留 200`）与 `on_job_completed` 硬编码回调；
- 当日触达 `4,800` 或 `api_remaining <= 200` 时自动切入 `SLEEP_UNTIL_NY_ROLLOVER (13:00 CST)` 静音待命（不发任何 API 请求），`13:00 CST` 纽约换日自动清零日计数并唤醒续跑下一 Job；
- 保留 `--legacy-loop` 兼容开关，确保随时可一键回退冻结基线版。

#### [NEW] `scripts/ops/sync_and_screen_local.py`
- 复用已找回的 [alpha_screen_cli.py](file:///c:/Wq/WorldQuant%20Brain/wq_research_v2/src/wq_research_v2/alpha_screen_cli.py) 与 [build_eur_top1200_categorized_catalog.py](file:///c:/Wq/WorldQuant%20Brain/wq_research_v2/scripts/build_eur_top1200_categorized_catalog.py)，实现**本地一键同步与全离线筛选分类**：
  1. 在广州执行只读 `sqlite3 .backup` 生成一致性快照 → `scp` 拉回本地 `data/synced_guangzhou/wq_v2_ledger.db`（零锁库、零影响广州回测）；
  2. 本地离线调用 `alpha-screen scan`（**严禁 `--live`，零 `/check` 调用**）+ `LocalSCEngine`（105-OS 本地 SC + Margin 优先两两正交剪枝）+ Redline #8（`≤ 2` 类拦截）；
  3. 自动刷新分地区分类总表、更新 `field_scoreboard.json` 与 `JOB_COMPLETION_LEDGER.md`，并输出最新待 PC 清单（供独占窗口 `pc_batch_harvester --slots 1` 使用）。

---

### Component 6 · 配置同步、三时段定时排班与文档沉淀（WP6 · DSH + 主 Agent 验收）

#### [MODIFY] [goal/run_config.json](file:///c:/Wq/WorldQuant%20Brain/goal/run_config.json)
- 写入 `job_os_policy`（地区顺位 `EUR > USA > GLB > GBR > IND > ASI`、滚动排队水位线 `refill_days=3.0 / low_waterline_days=1.0 / max_runway_days=5.0`、弹性日额 `S12: 2000-2500 / S34: 1500-2000 / reserve: 200`、三时段巡检 `10 8,13,19 * * *`、`ExactTiming=true`、自动派生 `Job 4/5` 规则）。

#### [NEW] `docs/整理与研究/workflow/OS_MULTIDAY_SCHEDULER_PLAN.md`
- 审批通过后将本计划连同快速启动指令（`wq_os_ctl.py` / `sync_and_screen_local.py` / `submit_alphas_v2.py`）永久归档至仓库，方便你后续任意会话直接一句“按 `OS_MULTIDAY_SCHEDULER_PLAN.md` 启动/巡检”即可续接。

---

## Subagent Dispatch & Parallelism Plan（分子代理并行分工）

严格遵循你的 DSH 派单原则（**只派简单、路径与接口 100% 明确的机械任务，复杂编排与最终验收归主 Agent**）：

| 工作包 | 负责方 | 并发方式 | 明确边界与输入接口 |
|---|---|---|---|
| **WP3a · 旧仓差异模板提取脚本 + 单测** | **DSH 子代理 1** (`flash`) | 与 WP3b 并行 | 只读 `legacy_core/Core/factor/templates/forum_catalog/分类模板/待验证/*/templates.json`，对照 `route1_dual_ring_state.json` 输出 `legacy_template_harvester.py` + `test_legacy_template_harvester.py` |
| **WP3b · 字段轮动与好坏标记模块 + 单测** | **DSH 子代理 2** (`flash`) | 与 WP3a 并行 | 对照既有 `blacklist_registry.py` 接口，编写独立 `field_rotation_registry.py` + `test_field_rotation_registry.py` |
| **WP2b · 6 小时进度与配额估算器 + 单测** | **DSH 子代理 3** (`flash`) | 独立单文件 | 编写纯函数模块 `progress_estimator.py` + `test_progress_estimator.py` |
| **WP1 · `JobOSManager` + 热调槽 `WeightedSlotSemaphore` + `wq_os_ctl.py`** | **主 Agent** | 独占修改核心引擎 | 涉及 SQLite 并发事务、热信号量锁与 `daemon_ra_runner.py` 集成 |
| **WP2a & WP5 · 回调自动派生 `Job 4/5` + `sync_and_screen_local.py`** | **主 Agent** | 集成核心闭环 | 联动 `JobOSManager`、`alpha_screen_cli.py`、`LocalSCEngine` 与广州部署 |
| **WP4 & WP6 · 3–5 天多地区队列生成 + 广州平滑上线 + 三时段定时切换** | **主 Agent + DSH 合规审计** | 上线前双检 | 全量包 `ExprValidator` + `≤ 2` 类 + `GLB <= 3` 复核后灰度上线 |

---

## Verification Plan

### Automated Tests（全部落盘 `wq_research_v2/tests/`）
执行全套自动化单测（含 AST 与静态依赖核查）：
```powershell
& "C:\Program Files\Python312\python.exe" -m pytest `
  wq_research_v2/tests/test_job_os_manager.py `
  wq_research_v2/tests/test_runtime_control_and_slots.py `
  wq_research_v2/tests/test_job_callback_and_estimator.py `
  wq_research_v2/tests/test_legacy_template_harvester.py `
  wq_research_v2/tests/test_field_rotation_registry.py `
  wq_research_v2/tests/test_sync_and_screen_local.py `
  wq_research_v2/tests/test_daemon_ra_runner.py `
  wq_research_v2/tests/test_route1_dual_ring.py `
  wq_research_v2/tests/test_pc_batch_harvester.py `
  wq_research_v2/tests/test_submit_alphas_v2.py `
  wq_research_v2/tests/test_static_imports.py
```
核心必测验收点：
1. **热调槽与硬上限**：动态从 `4 → 2 → 4` 不死锁、不丢任务；尝试将 `GLB` 设为 `4` 被硬封顶为 `3`；
2. **OS 状态机与抢占插队**：`suspend / freeze / resume / delete / reprioritize` 全部幂等持久化；模拟 `Job 1` 完成后自动生成高优 `Job 4` 并插队至 `Job 2` 之前；
3. **软日额与留 200**：模拟完成 `4,800` 或 `api_rem=195` 后立即停止发单并转入 `SLEEP_UNTIL_NY_ROLLOVER`；
4. **模板/字段轮动与黑名单**：验证旧仓模板零 `+`/`*`/`trade_when`、高差异度准入；差字段自动降权/拉黑、好字段标 `GOOD_FIELD`、算子永不拉黑；
5. **本地离线筛选零 `/check`**：验证 `sync_and_screen_local.py` 全程 `0` 平台网络调用（仅 SSH 快照拉库 + 本地离线分类与本地 SC）。

### Manual Verification（上线实盘验收）
1. 在本地先跑一遍 `sync_and_screen_local.py` 核对当前广州已完成的 `000_00_R1_LE2CAT` 战绩与分类报表；
2. 部署升级后的 `wq_research_v2` 到广州并热启，使用 `wq_os_ctl.py status` 核对 3–5 天队列、6 小时进度估算与内存 `< 250M / 512M`；
3. 实盘演练一次热调槽（`set-slots 4 → 2 → 4`）与一次任务挂起/恢复（`suspend → resume`），确认零重启生效、零 429/401；
4. 清理旧定时任务，建立唯一三时段定时任务（`10 8,13,19 * * *`，`ExactTiming=true`）。
