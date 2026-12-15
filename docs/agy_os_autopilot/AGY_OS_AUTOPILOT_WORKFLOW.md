# 路线 ⑦：全自动 AGY+JobOS 锻造学习闭环（`agy_os_autopilot_v1`）

> 2026-12-14 起按[每日交付计划](DAILY_4800_DELIVERY_PLAN_20261214.md)安排研究。4,800 条回测按稳定基线监测，新增回测只考虑 USA、GLB、EUR、ASI。每天新增独立可提交因子的最低目标按 2 → 3 → 4 条逐级提高。逐条优化、逐条复核，未达当期目标继续补不同簇的候选。额外质量升级后置，ARC 暂缓。见[两段 Antigravity 对话复盘与实测依据](ANTIGRAVITY_DELIVERY_REVIEW_20261214.md)。本轮仅更新计划，线上队列和定时配置未切换。

> **来源**：独立复制融合 **路线 ①（基础优化 + JobOS 后台服务）** + **路线 ④（AlphaForge 经验复用 + DSH + 论坛知识库）**，所有基线与规则文件已独立拷贝至 `docs/agy_os_autopilot/cloned_sources/`，后续单独修改路线 ① 或路线 ④ 均互不干扰。  
> **配置文件**：[agy_os_autopilot_config.json](agy_os_autopilot_config.json) · **专属日志**：[agy_os_autopilot_log.md](agy_os_autopilot_log.md) · **启动器**：[launch_agy_autopilot.py](../../scripts/ops/launch_agy_autopilot.py)

---

> [!CAUTION]
> **仅限 `agy.exe` CLI 运行（严禁在 Antigravity 桌面版直接启动）**：由于 Antigravity 桌面版不支持全自动压缩与无头自动换代，在桌面版中直接启动路线 ⑦ 时必须立即提示「无法在桌面版启动」并拒绝执行，统一改由 Windows 计划任务或本机终端调用 `scripts/ops/launch_agy_autopilot.py`（底层仅使用 `agy.exe`）。

## 一、闭环架构

- **每 36 小时更新模板并精修候选**（`ATOM_BIG4_THEME_FIRST`，`priority=1`）
  1. **模板总结、新字段抽样与强制轮动**：复盘最新盲筛红黑榜，拉黑低产模板与映射表伪集（含 `analyst11` 等），按 `dateCreated` 降序 + `coverage>=0.80` 补入新字段并推进双环游标；
  2. **每日可交候选**先查四区最新库存、已入池状态及独立性。先收已有 FULL 和近线候选，再查自动晋级遗漏。每确认一条都加入当日对照池，补下一个不同簇。额外交付偏好参见 [Q4 2026 执行计划](../整理与研究/workflow/Q4_2026_COMBINE_ATOM_RAA_EXECUTION_PLAN.md)，后备库存与当日新增分列，由用户手动提交。

1. **数据源闭环**
   - **华子哥 WDS**：`WebDataScope-1.0.6/data`（蓝海字段、覆盖率与四差距初筛）
   - **官方 BRAIN API / `cnhkmcp`**：字段元数据、数据集覆盖、回测进度、相关性与金字塔状态
   - **论坛与官方知识库**：`scripts/forum_kb/server.py`（265 篇 Top100 QA + 1,928 块官方准则）+ `cnhkmcp` 实时检索
   - **历史经验与模板真源**：`ExperienceReuser` + `OPTIMIZATION_LEDGER.json` + 独立副本 `docs/agy_os_autopilot/cloned_sources/route1_dual_ring_state.json`（及线上最新双环登记）
2. **动态分级子代理（按难度切档，降低主模型额度损耗）**
   - **轻任务首选 `dsh-flash`（`dsh_crew` `tier=flash` / `deepseek-v4.1-flash`）**：只读核验、台账/红黑榜计数、WDS 字段过滤、日志摘要（最多 2–3 路只读并发，每路 ≤4 轮）。
   - **重任务切换 `dsh-pro`（`dsh_crew` `tier=pro` / `deepseek-v4-pro`）**：复杂 Stage 3–4 瓶颈归因（双2 杠杆、降 PC、六区物理模板设计）、多文件改写与排障。
   - **本地溢出兜底 `workbuddy-local`（`http://127.0.0.1:7863/v1`）**：凭据仅存仓库外 `~/.gemini/config/workbuddy_local.env`（严禁入库）；当 DSH 额度吃紧或 429 时，探测 `127.0.0.1:7863/v1` 可用后动态切入 `workbuddy/deepseek-v4-pro` / `flash` 接力。
2. **后台 Job-OS 多地区混跑（解决 GLB 慢、打满 4,800 日额）**
   - 开启混跑：`python scripts/ops/wq_os_ctl.py [--ssh guangzhou] set-mix on`
   - 常规回测外层总计最多 4 槽。GLB 单独运行固定 3×6。其他大区内批 4/6/8。仅在 GLB 高倍率主题活跃或用户点名时调度 GLB。
   - ARC 是人工独占试点。四个子区共用该账号回测资源，每次最多 1 个外槽，内批为 6 或 8。先暂停并排空本机和广州的常规回测、PC 与提交前检查，整批确认终态后再放下批。
3. **AGY CLI 全自动执行与自动学习**
   - Windows 定时任务先用 `python scripts/ops/wq_os_ctl.py --ssh guangzhou status --summary --require-live` 核对服务和快照，再启动 `agy.exe`。服务异常或快照过期时，在 `scheduler.log` 记录 `WAITING_JOBOS` 并结束该轮。入队前再核对服务，每轮最多交接一个已校验的 QUICK/FULL 作业。
   - 巡检分别记录快照时间、JobOS 派发余额、平台请求头当日最低余额、官方活动计数和正式终检状态。`Useful` 预检标签与 `READY` 台账状态分别汇报。
   - 广州 JobOS 接管取队列、回测切换与日终终检。路线⑦的控制入口拒绝暂停、恢复、运行独占 PC 和修改线上调度；已收到入队回执时，本轮直接收尾。回执不明确时按原 job ID 核对，下一巡检再读进展。
   - 常规 `agy.exe` 单轮上限 25 分钟。SSH 使用本机配置、非交互连接，单次请求上限 30 秒。换代交接固定五节、最多 40 行，保留作业 ID、回执、实证与下一步。
   - `EXCLUSIVE_PC` 是单独的人工排障入口。常规精选走 `S34/FULL`，广州日终流程在确认回测额度与在途收口后处理正式检查。ARC 也由人工单独安排。
   - **单轮定时模式**（Windows 当前触发时间 `08:10 / 12:00 / 19:10 CST`）：`--mode once --execute`
   - **连续无人值守模式**：`--mode continuous --max-generations 4 --max-hours 4 --execute`
   - **上下文与学习治理**：每轮实时读取 `antigravity-cli/brain/<cid>/.../transcript.jsonl`，达到 **30%**（或单代轮次上限）自动：① 写回 `[有效]/[无效]` 至 `OPTIMIZATION_LEDGER.json` 并生成 `docs/agy_os_autopilot/handoffs/HANDOFF_*.md`；② 自动调用无头 **`/learn`** 并将 `learning_proposal.md` 归档至 `data/alphaforge_v4_runs/<run_id>/learn_proposals/`；③ 自动重启全新 0% `agy.exe` 会话并 `@HANDOFF_*.md` 续跑。
4. **随时查看历史全过程**
   - 每次运行在 `data/alphaforge_v4_runs/<run_id>/` 自动生成 **`TIMELINE.md`**（含每代会话 ID、峰值上下文、交接文档、`/learn` 提案、逐轮摘要）与 `state.json`。
   - 入队成功即时保存 **`JOBOS_RECEIPTS.jsonl`**。`COMPLETED_QUEUE_HANDOFF` 表示广州已回执，回测结果由后续巡检读回。AGY 首轮超时记录为 `FAILED_TIMEOUT`，已收到的回执仍可查询。
   - 今日保底计划和后续核对入口见 [2026-12-09 五节交接](HANDOFF_20261209_Q4_READY.md)。
   - 跨区候选、点塔线索及高优先级切换参见 [JobOS 因子分类与优先交接](JOBOS_INVENTORY_AND_PRIORITY.md)。
   - 本机速报为 `docs/agy_os_autopilot/LATEST_STATUS.md`，启动与每轮结束后自动刷新。

- **提交筛选边界**：仅筛选 **RA** 或 **ATOM**（单数据集）；**未明确说明开启 PPA 时严禁触碰或改动 PPA**；全过线自动 `PATCH` 标签与别名（**双2 `Sh>2 & Fit>2` 置顶高亮**），任何情况下严禁自动调用 `/submit`。

---

## 二、快速启动命令

```powershell
# 1. 预览配置与首代提示词（0 成本）
python scripts/ops/launch_agy_autopilot.py --direction "EUR/GLB 混跑补队并冲刺双2因子"

# 2. 只读 2 代闭环实机验收（验证 Gen1 -> HANDOFF -> /learn -> Gen2 @HANDOFF，0 回测 0 提交）
python scripts/ops/launch_agy_autopilot.py --verify

# 3. 单轮正式执行（适合每天 3 次定时）
python scripts/ops/launch_agy_autopilot.py --mode once --execute --direction "<你的方向>" --materials "<可选参考文件路径>"

# 4. 连续全自动执行（启动一次，30% 自动交接 + /learn + 换新会话续跑）
python scripts/ops/launch_agy_autopilot.py --mode continuous --max-generations 4 --max-hours 4 --execute --direction "<你的方向>"
```
