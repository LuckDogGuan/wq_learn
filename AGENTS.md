# WorldQuant BRAIN Workspace — AGENTS.md

仅记录不可逾越的红线、实证避坑点与关键真源路径（目录说明见 [README.md](README.md)）。

## 1. 硬红线（严禁违反）

1. **严格 D1-Only**：全链路锁定 `settings.delay == 1`，严禁任何 `Delay = 0 (D0)` 回测。
2. **Decision #3 算子永久禁令**：永久禁止 `add (+)`、`multiply (*)`、`trade_when`；双分支融合统一用 `min(rank(expr_A), rank(expr_B))` / `reverse(min(...))`。
3. **绝不自动提交 & 标签/别名/Margin 优先铁律（全过线自动 PATCH）**：永不调用 `POST /alphas/{id}/submit`。全部条件通过（RA 硬检 `0 FAIL` + `SC < 0.65` + 池内正交 + `PC < 0.70`）打 **`Useful`** 标签（独立 PPA 线打 **`PPA_Useful`**）；**凡通过 RA 硬检且 `SC < 0.65` 者统一写别名 `SC 0.xxx PC 0.xxx`**（仅 PC 未过者或同簇低 Margin 备选打 **`SC_PASS`**）；**其他条件全通过时严格优先保留 `Margin` 越高越好的因子**；**只要指标与参数全部过线，直接自动执行 `PATCH /alphas/{id}` 修改标签/别名（含同簇高 Margin 升级替换）并在回复中向用户提示，无需事前询问**。
4. **硬保护只读资产与已完成台账**：严禁删除/改写 `legacy_core/Core/runtime_data/`（1,532 文件）、`reference/`（静态参考库）；严禁读取/打印/提交 `Password/config.yaml`；SQLite `COMPLETED_FULL` 行永久不可被重启去重（`DEDUP_SKIPPED`）覆盖。
5. **只对账一次、绝不盲重发**：遇 `429 / 5xx / 超时 / 缺子 ID` 仅存指纹标 `PENDING_RECONCILE`，冷却后只读对账 1 次，仍未观测落 `RESULTS_UNOBSERVED`。
6. **无 GUI、广州低内存（1.9 GiB RAM）与地区并发线程上限**：不建本地 Web GUI；后台任务必配 SQLite WAL Checkpoint、10m 认证刷新、10s 重连、流式低内存扫描与 `MemoryMax=512M`；**地区并发硬上限：`GLB` 最多 `3` 个线程，其他所有地区最多 `4` 个线程**（代码层 `WeightedSlotSemaphore` 与 `parse_region_caps` 强制封顶）；新模块必配 `tests/` 单测与 AST 校验。
7. **GLB 仅限明确指定**：默认研究队列、补队和定时巡检派发均不跑 `GLB`。只有用户明确要求本轮跑 `GLB` 时才启用，仍遵守最多 3 个线程。
8. **单条信号类别上限**：单条信号最多混用 2 个不同的数据类别（categories）。混用 3 个及以上类别的信号不会被记录。
9. **时效主题与最终倍率优先**：选题、补队、跨区派发和晋级前，先核对[主题排程](docs/整理与研究/workflow/D1_THEME_PRIORITY_CALENDAR.md)中的有效期、资格和地区授权。可执行的当期主题优先于常规队列，主题候选按完整 Alpha 的合并倍率从高到低。活动到期按排程切回常规，D1、地区限制、质量门槛和平台互斥照常执行。

## 2. 核心研究与平台避坑要点（防止再次错过）

1. **7 层概念严禁混为一谈**（官方术语表：[BRAIN_OFFICIAL_GLOSSARY.md](docs/official_guides/BRAIN_OFFICIAL_GLOSSARY.md)）：
   `Dataset（数据集）` ≠ `Data Field（数据字段）` ≠ `Operator（算子，永不拉黑）` ≠ `Template（模板）` ≠ `Expression（表达式）` ≠ `Simulation Settings（设置）` ≠ `Alpha`。
2. **8:2 查资料优先级 + 可复用自动化规则 + 批次台账复盘**：
   - **严格 8:2 资料优先级**：遇到提效/降 PC/排雷问题，**80% 优先查阅「王哥 skill（`worldquant-brain-cyber-game-king`）+ Top100 黄金顾问（`wq-top-advisors-skill`）+ 管理员原创发帖」**；**仅当前三者无法解决时，才用 20% 查阅普通论坛资料**；
   - **可复用经验与动态微调真源**：筛选/提效/模板规则固化在 [REUSABLE_D1_RA_EXPERIENCE_PLAYBOOK.md](docs/整理与研究/records/rules/REUSABLE_D1_RA_EXPERIENCE_PLAYBOOK.md) 与 [reusable_experience_rules.json](wq_research_v2/config/reusable_experience_rules.json)；除 RA 硬门槛外，小范围参数（`decay`/`truncation`/窗口/中性化/剪枝）可多轮微调，且**数据集优先、持续试新集**；
   - **研究储备与分组复筛**：补队、候选不足或复盘时读取[仓库研究记忆](docs/memory/D1_RESEARCH_MEMORY.md)，按可跑天数补充储备，按地区、股票池、Delay 和类别调整候选初筛并记录专项复验；
   - **每批必记漏斗与好坏复盘**：通过 `wq_research_v2/batch_audit_logger.py` 自动记录每批（地区/字段/模板/一二三阶段过关数）与过好/过差/超时批次根因至 [batch_audit_ledger.md](docs/整理与研究/records/experiments/batch_audit_ledger.md) 及 [sc_pass_pc_rescue_queue.json](docs/整理与研究/records/experiments/sc_pass_pc_rescue_queue.json)；
   - 默认一次运行一个地区。同一地区可以并行多个 category，分别记批次、进度与早停结果。当前地区可运行批次收口、在途清点后再切下一地区。各地区独立建档，全量结果落盘 SQLite。执行顺序见 [运行配置](goal/run_config.json)，地区档案见 [regions](docs/整理与研究/regions/README.md)。
   - **路线①例外**：当前锁定 EUR，只有用户明确下令才可切区。选字段、补队和派发前读 [EUR 锁定与字段筛选](docs/整理与研究/workflow/D1_RA_BASELINE_V1_TEMPLATE_ROTATION_PLAN.md#eur-锁定与字段筛选)。
   - 地区与 Universe 的研究优先级按经济解释、市场结构、数据覆盖和同口径产出决定。Stage 3 按平台原始检查项选专项母版，技术未观测单独对账。选区和专项规则见 [AlphaForge 手册](docs/alphaforge_v4/ALPHAFORGE_V4_WORKFLOW.md#地区与-universe-选择)。
3. **RA 与 PPA 彻底分离 + 平台 PPA-First 四大陷阱**（四阶段流程：[d1_4stage_pipeline.json](docs/整理与研究/workflow/d1_4stage_pipeline.json) · [网页版](docs/整理与研究/workflow/d1_4stage_pipeline.html)）：
   - 先跑通简单的 RA 四阶段主线，不与 PPA 混用；
   - 满足 PPA 结构（≤8 唯一算子［`ts_backfill`/`group_backfill` 豁免］、≤3 唯一字段［分组字段豁免］）时系统默认**先跑 PPA 检查**；若因 **PPA 自相关 ≥ 0.50**（且 Sharpe 未高出 +10%）失败回退 RA 也失败，UI 常报错 **`Prod Correlation FAIL`**，实为假象；
   - 移除 `PowerPoolSelected` 标签不会退出 PPA 自相关池；
   - Pure PPA 强制要求英文描述 `≥100` 字符、匹配当期 Power Pool Theme（国家级 RA 主题无效；部分 `PPA+ATOM` 在非主题区也会被拦）、满 3 月限 `≤1/天、≤10/月`；同时过 RA 则自动 Hybrid，通常不占 Pure PPA 配额。
4. **API / MCP 优先与相关性假阳性红线**：
   - 平台任务优先通过已知 API 读取数据，或使用支持所需操作的 MCP 接口。只有 API 和 MCP 均无法完成时，才使用浏览器。需要发现尚未记录的接口时，可用 `chrome-devtools` MCP 核验请求，确认后改用 API。
   - 全量离线 API（123 接口）与算子（167 个）真源：[WQAPI_HUALABTECH_REFERENCE.md](docs/official_guides/WQAPI_HUALABTECH_REFERENCE.md)；
   - `AQP202611` 实证 `submissions=false`，加标签即参赛。`GET /users/self/activities/simulations` 查询每日实际回测数。SPC 接口见 [SPC_SUBMISSIONS_API_REFERENCE.md](docs/official_guides/SPC_SUBMISSIONS_API_REFERENCE.md)；
   - **`cnhkmcp:check_correlation` 空体假通过陷阱**：遇 `HTTP 200` 空体误返 `all_passed: true`，严禁轻信，统一用 `wq_research_v2/pc_poller.py`（标 `PENDING_PC_COMPUTING`）；
   - **PC / 回测 / 提交三者互斥、广州全停与「非提交不无端 `/check`」铁律**：计算 PC（`/correlations/prod`）、回测模拟（`/simulations`）与因子提交（`/check` + `/submit`）共享平台 worker 池，**严禁同时进行**！启动专心 PC 获取前必须核查并暂停本地及远程广州服务器上的全部回测/筛选/其他任务（确认 0 个 WorldQuant 进程与定时器在跑）；无特殊要求时**默认单槽串行逐条获取 PC（`max_slots=1`）**；**除非是为了正式 `submit` 或遇紧急排障，严禁无端调用 `GET /alphas/{id}/check`**（`pc_batch_harvester` 默认关闭 `/check`：`check_fallback_interval_sec=0, verify_check_on_pass=false`），完整「本地 SC → 远端 SC → Check → Submit」流水线统一放在新版 `scripts/ops/提交因子/submit_alphas_v2.py` 中执行；
   - 本地 SC 统一用全量同步的 `data/sc_cache_v2/os_pnl_cache.db` 并做 `N×N` 池内两两正交剪枝（`<0.68`）。
5. **实证失败教训（[guangzhou_history_postmortem.md](docs/整理与研究/records/experiments/guangzhou_history_postmortem.md) & [t0_calibration_report.md](docs/整理与研究/records/rules/t0_calibration_report.md)）**：
   - 严禁无上限爬山、`ts_decay_linear(..., >252)` 与 `ts_target_tvr_decay(..., lambda_max > 1)`；
   - 生产直跑 `FULL`（`QUICK` 仅快 8% 且丢 `rn_sharpe`）；
   - 阶段 3 必先修 **`LOW_2Y_SHARPE ≥ 1.58`**（历史占 49% 失败），首选实证冠军分组算子 `group_zscore`/`group_rank`/`group_neutralize(..., subindustry)` 与前置平滑（`ts_mean 22`/`ts_decay_linear 10`）；
   - **`CHN/TOP2000U` 融券双负假象**：因 A 股高融券成本（~4–6%/年），零信号在 `+x` 与 `reverse(x)` 上可同时打出 `-1.5 ~ -2.5` Sharpe（如 `other496` 实测 `+x=-2.26` 且 `-x=-1.95`）！严禁单看负 Sharpe 误判翻转，早停与筛选须以**正向 Sharpe**及正反对称差为准；
   - `Alphas=0` 免每日额度窗口于 **`2026-12-06`** 冻结截止；`2Y Test (testPeriod='P2Y0M0D')` 暂不开启（定于 **`2026-12-10`** 尝试）；`maxTrade` 改为分阶段固定流程（一阶段可 `OFF`，**二至四阶段默认开启 `maxTrade='ON'`**）；凭据加载须以 `Password/config.yaml` 优先于环境变量。

## 3. 跨 AI 工具续接与「主 Agent + 子 Agent」控制变量闭环 (`wq-d1-closed-loop`)

- **精简启动**：新会话或 `/compact` 后按 [START_HERE.md](goal/START_HERE.md) 启动。默认路线由 [运行配置](goal/run_config.json) 决定。路线⑤用 [SA 手册](docs/sa_own_35/SA_OWN_35_WORKFLOW.md) 和独立台账接续。路线④先读 `forge handoff`，再从 [核心状态](docs/agents/CORE_STATE.json) 和 [归因台账](docs/agents/OPTIMIZATION_LEDGER.json) 取需要复核的条目。
- **基础版/通用版冻结真源**：当前已跑通 `4,893 FULL/天` 的稳定流水线已完整冻结于 [d1_ra_baseline_v1_frozen.json](docs/整理与研究/workflow/d1_ra_baseline_v1_frozen.json) 与 [D1_RA_BASELINE_V1_MANUAL.md](docs/整理与研究/workflow/D1_RA_BASELINE_V1_MANUAL.md)；任何流程修改若劣化可一键回退。
- **任务时长、动态定时排班与防空转铁律**：常规任务按预计工作量和运行强度设计为 **3–24 小时**，活跃运行期间相邻巡检最多间隔 **3–4 小时**；**严禁死守 24 小时无差别 `0 */3 * * *` 导致满额休眠期空转或错过换日节点**！定时任务必须按**纽约换日时间（冬令时 `13:00 CST` / 夏令时 `12:00 CST`）与当前批次预计完工时刻**动态排班（如活跃窗 `10 13,15,18,21,0 * * *` 配 `ExactTiming=true`，满额无免额任务时跳过 `00:30–13:00 CST` 静音休眠）；一旦任务阶段、批次 ETA 或配额状态变化，必须主动 `manage_task(kill)` 取消旧定时并重建唯一新定时（始终只保留 **1 个** 定时任务且 Prompt 同步最新规则）。具体口径见 [闭环技能](.agents/skills/wq-d1-closed-loop/SKILL.md) 与 [运行配置](goal/run_config.json)。
- **DSH 并发分工与耐心等待纪律（简单重复交 DSH，复杂决策归主 Agent）**：
  - **严格分工**：简单、重复、机械、可独立验收的任务（清单/台账/压缩包红线审计、模板/数据集分类与黑名单临界核对、配置/字段/状态盘点、单文件机械改动与补充单测）默认交由 **DSH 子代理**；复杂分析与核心决策（跨类别/跨区取舍、经济假设与因子构思、Stage 3 瓶颈归因与控制变量优化、终检放行/止损拍板、核心流程改动）由**主 Agent**负责并复核 DSH 产物。
  - **并发派发（2–3 路）与耐心等待**：只读检查/统计/分类优先用 **`dsh_spawn_worker`** 一次性并发派发 **2–3 个**独立任务并设 **`allow_concurrent_cwd: true`**（写任务严禁并发写同仓）；DSH 响应偏慢属常态（常见 `60–180s`），用 **`dsh_worker_result(wait_seconds=120)`** 耐心等待（单次 ≤120s 防 MCP 超时），勿过早取消。配置与细则见 [运行配置](goal/run_config.json)（`subagent_profile`）及 `dsh-playbook` skill。
- **主从闭环与阶段纪律**：
  1. **种子筛选固化**：严格执行华子哥 WDS 四差距 + 顾问课堂 53 课规则（[worldquant-classroom-reference](docs/顾问课堂视频总结/worldquant-classroom-reference/SKILL.md) / `field_screener.py`：选新集/`Alphas=0`、明确经济假设、`cov>=0.75`、`dateCov>=0.60`、必要时 6 步探查字段真实更新频率）。
  2. **Stage 1–2 标准化快筛**：一二阶段严格锁定 `decay=0`、`neutralization=SUBINDUSTRY`，支持开启 `FAST/QUICK` 模式（`simulationMode="QUICK", testPeriod="P0Y0M"`）初筛与 `seed_pruner.py`（`jaccard=0.78`）剪枝；**`maxTrade` 固定流程：一阶段初筛可不开（`maxTrade="OFF"`），二至四阶段默认全部开启 `maxTrade="ON"`**。
  3. **Stage 3–4 强制 `FULL` + `maxTrade="ON"` 配多方式降换手 + 控制变量法**：Stage 3 严禁 `FAST/QUICK`；**三四阶段固定开启 `maxTrade="ON"` 并按需单轴选用 Gold-81 降换手工具箱**——① `decay ∈ {5, 10, 20}`（一二阶段锁定 `decay=0`，衰减算子如 `ts_decay_linear` 窗口亦默认 `{5, 10, 20}`）；② 自适应 TVR 首选 `ts_target_tvr_decay(alpha, lambda_min=0, lambda_max=1, target_tvr=0.02)` 与备选 `ts_target_tvr_hump`（严守 `lambda_max <= 1`）；③ `ts_decay_linear(5/10/20)` / `ts_mean(5/10/20)` / `ts_backfill` 消稀疏假换手；④ `hump(0.01)` 死区去抖（禁 `tail(..., newval=0)` 外套与 `ASI MINVOL1M`）；⑤ 流动性分层衰减 `if_else(rank(adv20)>0.5, ts_decay_linear(x,5), ts_decay_linear(x,20))`、`winsorize`/`tail`/`truncation` 压极值、`bucket` 分档及宽中性化切换（全套 9 法与 `0.125` 拐点见 [run_config.json](goal/run_config.json) `universal_turnover_policy`；`TO < 8%` 跳过降换手，永久禁 `trade_when` 及 Gold 无权限的 `ts_target_tvr_delta_limit`/`hump_decay`/`ts_decay_exp_window`）；子 Agent 每轮只改 1–2 个参数，嵌套 `>=5` 层标 `OVER_NESTED_TEMP_PC_FIX`；下轮必先验真并将 **`[有效] xxx 情况有效`** / **`[无效] yyy 情况无效`** 写入 [OPTIMIZATION_LEDGER.json](docs/agents/OPTIMIZATION_LEDGER.json)。

## Agent skills

### Issue tracker

Local markdown: specs and tickets live under `.scratch/<feature>/` (tracked by git). See `docs/agents/issue-tracker.md`.

### Triage labels

Default five roles (`needs-triage`, `needs-info`, `ready-for-agent`, `ready-for-human`, `wontfix`), used only for tickets, never for Alpha tags. See `docs/agents/triage-labels.md`.

### Domain docs

Single-context: root `GLOSSARY.md` + `docs/adr/`. See `docs/agents/domain.md`.
