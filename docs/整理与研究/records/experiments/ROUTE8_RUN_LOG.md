# 路线⑧进度与交接

[运行规则](../../workflow/D1_ARC_ROUTE8_SUBMISSION_PLAN.md) · [研究依据](../../workflow/D1_ARC_ROUTE8_RESEARCH.md) · [验收清单](../../workflow/D1_ARC_ROUTE8_IMPLEMENTATION_CHECKLIST.md) · [ADR-0004](../../../adr/0004-arc-route8-isolation.md)

## 2026-12-16 00:04 上海时间 · 文档复核

基线为 `main@891797b`，开始时工作区干净。范围仅限只读审核和文档补充。未开始开发，也未获准切换或实盘。历史父本 `akxZLY5O` 用于验收设计，不能计为⑧新增。

| 编号 | 单项任务 | 证据或产物 | 状态 |
|---|---|---|---|
| D01 | 确认上轮改动与版本 | `13e6b8d` 初稿、`891797b` 六份文档复核 | 已核对 |
| D02 | 检查 Flash 工具可用性 | deepseek-v4.1-flash，00:04:44 探测通过 | 已核对 |
| D03 | 查父本状态是否有遗漏 | Flash `hub-4-mxowa9x4`，补精选缺证、SC 与 PC 交叉待判、父本其他阻断 | 文档已补 |
| D04 | 查切换中断的恢复顺序 | Flash `hub-3-mxow7248`，补 C1–C4 中断演练及 D1–D3 余额门槛与恢复顺序 | 文档已补，未实测 |
| D05 | 查评估分母和重复计数 | Flash `hub-5-mxowca67` 超时后停止，不再派单。主审独立复核并补三组虚拟算例 | 文档已补，未做系统测试 |
| D06 | 汇总、复核文档和改动范围 | Git 差异检查、五份文档共 65 个本地链接、表格列数 | 通过 |

后续每次记录实际完成时间、证据位置、未决项和下一步。文档审查、离线测试和真实回执分开记，不能互相替代。

## 2026-12-16 00:12 上海时间 · 本轮收口

三项只读委派各一轮，未追加付费模型重试。当前停在实施清单 A 的准备阶段。下一步若进入实施，先补广州服务现场状态、⑦停机前基线和隔离副本回放证据，再决定是否放行。当前没有切换路线、运行模拟或启动后台任务。

## 2026-12-16 00:13 上海时间 · 独立离线开发

- **2026-12-16 00:15:07** A01 · 用户授权离线开发。基线 891797b，启动独立副本回归。AST 护栏、六轮精修各派一名 DeepSeek V4.1 Flash。线上切换和派发保持禁用。

- **2026-12-16 00:18:52** B03–B05 · 已建立只读字段交集和 D1 表达式校验，已实现离线单槽与独立 SQLite 事件流水，已实现父子关联及精选判定，待测试。Flash 护栏任务遇到 Windows ACL 限制，由主审接手。

- **2026-12-16 00:21:13** A02、B02、B07 · 递归护栏及实际 BatchScreen 临时库排除父子本 4/4 通过；离线测试首轮 34/34 通过，含 Flash hub-8-mxowoogj 提供的精选边界用例。采用 hub-7-mxowm21n 返回的纯函数，待验证。

- **2026-12-16 00:22:09** A01 · 隔离副本补齐 WDS、旧模板、静态字段分析模块与空 LedgerStore 后原测试 372/372 通过，耗时 106.42 秒。尚未接触⑦生产库或远端。

- **2026-12-16 00:23:52** B01、B06、B07 · 离线示例 demo_001 经 CLI 实跑 8 父/16 子，6 种研究状态。定向测试 50 项、仓库护栏 4 项通过。六轮用例初始预算过小，调整测试预算后验证第七轮确被拒绝。已开始同一副本全量回归。

- **2026-12-16 00:27:02** B08 新增离线交接判定与 C1–C4、D1 异常模拟，直接运行 ARC 61 项和护栏 4 项合计 65 项通过。环境检查通过，独立副本最后复跑进行中。

- **2026-12-16 00:28:01** 本轮收口，隔离副本全量 376/376（原有 372 个测试名全部保留，仅增加 4 项护栏），独立 ARC 61/61，合计 437 项通过，无跳过。check_env 与 git diff --check 通过。证据 .scratch/arc8_20261216_0013/ 下 baseline-final.log、final-v2.log、final-arc.log。⑦生产代码、脚本和配置 Git 差异为零。停在离线阶段，不启动 C。下一项为在获准范围内核实现场部署与互斥证据、7 档平台许可；真实网络、SC/PC 与自动提交均未验证。

## 2026-12-16 01:40 上海时间 · 核对审查、离线缺陷修复与广州只读盘点

- **对话与规则核对**：已完整梳理本地 Codex 对话（`rollout-2026-12-15T20-19-11-01a279a4-6821-7eb2-baec-caae409953d8.jsonl`）与 BRAIN 官方/管理员 ARC（RAA）规则、仓库 `AGENTS.md` / `ADR-0004` 要求。
- **离线代码核对与修复**（未触及⑦生产代码与配置）：
  1. `arc_route8/ledger.py::_prepare`：先过滤已达 6 轮上限的 `seed`，再执行 `select_batch`，避免列表前部含封存种子时拖垮整批或产生无意义批次插入尝试。
  2. `arc_route8/ledger.py::_collect`：补严 ASI 子本校验，校验 `maxTrade`/`maxPosition` 合法枚举与互斥关系，且 `final="PASS"` 且 ASI 子本在 `included` 中时强制要求 `maxTrade="ON"`。
  3. `arc_route8/screening.py::screen`：当 `final="PASS"` 但 `included` 中全部合格子本均已 `prod_check="FAIL"` 时抛出一致性异常（防止存在第三区待判时错放）。
  4. `arc_route8/screening.py` & `arc_route8/ledger.py::report`：补充 `Child.margin`、`Child.is_double2`，在父本卡输出 `round`、`double2_regions`、`is_double2`、`min_margin` 及 `sealed_seeds`，并按「合格入池子区数 > 双2标记 > 最低 Margin」更新 `retained_by_seed`（保持 `{"parent", "regions"}` 返回结构兼容）。
  5. `arc_route8/tests/test_screening.py` 与 `arc_route8/tests/test_replay.py`：新增上述 4 项修复的单元测试。
- **广州服务器只读现网盘点（2026-12-16 01:36–01:39 CST）**：
  - `worldquant-route1-eur.service`：`active (running)`，⑦ JobOS 运行中（`paused=false`，在途 `SUBMITTED` 4 批 + `RESULTS_UNOBSERVED` 1 批，`api_remaining=4572`、`dispatch_remaining=4364`、`runway_days=4.69`）。
  - `worldquant-q4-ready-review.timer`：`active (waiting)`，下次触发 `2026-12-16 08:20:00 CST`（`.service` 当前 `inactive (dead)`）。
  - `worldquant-alpha-screen.service`：`inactive (dead)`。
  - 本机 Windows 计划任务 `WQ_AGY_Autopilot_0810` / `1200` / `1910`：均为 `Ready`。
  - 预约提交 `6XZ50alp`：当前为 `BLOCKED`（`USEFUL_POOL_CORRELATION_ABOVE_LIMIT`，与 `omRxR3d6` 相关性 `0.9888`）。
  - 广州 `/root/worldquont` 非 git 仓库，Python 版本 `3.13.12`。
- **线上推送与定时检查可行性结论**：当前**不可行**，已保持未推送、未动广州服务、未设无效定时。硬阻断包括：（1）`arc_route8` 仅为离线 JSON 回放原型且护栏禁止网络调用，无在线 `/simulations` 派发器与 7 档平台兼容性验证；（2）⑦ 正在广州 `active (running)` 且存在在途批与 `RESULTS_UNOBSERVED`，按 `ADR-0004` 严禁混跑或未排空启动⑧；（3）阶段 A/B 现场盘点、⑦基线快照与停机/回切预案尚未获准签字放行。

## 2026-12-16 13:16–13:41 上海时间 · 获准暂停⑦、最小路径上线 `arc_route8_live/` 并启动试点

- **⑦ 安全停机与排空基线**：
  - 本地实现隔离在线适配包 `arc_route8_live/`（严格白名单禁止提交/正式检查/`PATCH`），同步更新 `AGENTS.md`（3455 字节）与 `ADR-0004`。
  - 禁用本机 3 个 `WQ_AGY_Autopilot_*` 计划任务（`Disabled`）；停止广州 `worldquant-q4-ready-review.timer`；向⑦下发 `pause-all`。
  - 13:28 CST 4 批在途 `ROLL-5-USA-60d76f1d3e0851e66e-000..003` 全部正常回收后进入 `PAUSED`（`platform_drain_blocker_count=1`，仅余 `2026-12-15` 遗留 `ROLL-4-USA-f1936811b52f5d93fa-003` `RESULTS_UNOBSERVED`）。
  - 13:29 CST 停止 `worldquant-route1-eur.service`，确认 4 个 systemd 单元全部 `inactive` 且无残留 `daemon_ra_runner` 进程，停机基线写入广州 `/root/worldquont/arc_route8_pilot/handoff_20261216/route7_baseline.json`（纽约日 `2026-12-16` 平台当日活动 `used=232`）。
- **部署验证与 `REGION_AGNOSTIC` 传输实测**：
  - 隔离部署至 `/root/worldquont/arc_route8_pilot/`（未改动⑦目录与库），`check_env.py` 与本地 89 项单测及护栏全通过，广州 Python 3.13 导入与离线冒烟通过（广州未预装 `pytest`）。
  - `pilot_20261216_01`（`array` 模式，2 批 × 8 父本）均受理但于约 10.5s 返回 `status=ERROR` / 全 16 子项 `CANCELLED`（0 额度消耗）。
  - 3 组对照探测证实：单条对象 `POST /simulations`（`maxTrade=ON, maxPosition=OFF`）正常完成并产出父本 `j2PEK8LE` 与全部 4 个子本（EUR/GLB/USA/ASI）；2 条 `REGION_AGNOSTIC` 数组在 `progress=0.1` 后即返回 `ERROR`/`CANCELLED`。
- **修复重发 `pilot_20261216_02`（`serial` 模式）**：
  - 为 `arc_route8_live/` 补充 `serial` 分发模式（逻辑批保持 1 外槽 8→7→6、逐条单对象提交并在整批完成后原子入库），重跑 `check_env.py` 与 89 项本地测试全通过。
  - 重建 `/root/worldquont/arc_route8_pilot/snapshot_pilot_02.json`（20 个独立数据集候选，平台当日活动 `236`，`remaining=4564`，`day_budget=160`）。
  - 13:40 CST 启动 `pilot_20261216_02`（`--batches 2 --dispatch-mode serial`，PID `340592`），Batch 1 已 `ACCEPTED`（`https://api.worldquantbrain.com/simulations/4zXJwr6BT4EmbnhxwJfwF3h`），已设每 8 分钟定时巡检（共 3 次）。

## 2026-12-16 13:44:53 上海时间 · 定时巡检 #1（`task-376` 第 1 次）

- **进程与隔离状态**：`pilot_20261216_02` 进程存活（PID `340592`，状态 `S`，已运行 `04:16`），`pilot_run_02.log` 尚无刷出内容（批内逐条串行完成后再汇总落库）。路线⑦ 4 个 systemd 单元（`worldquant-route1-eur.service`、`worldquant-alpha-screen.service`、`worldquant-q4-ready-review.timer`、`worldquant-q4-ready-review.service`）均为 `inactive`。
- **批次与派发档位**：`Batch 1` 状态 `ACCEPTED`，`dispatch_mode=serial`，批规模 `size=8`（无降档），8 个待完成种子为 `analyst10`、`global_seasonal_model`、`model110`、`model140`、`model307`、`ai_factor_transfer`、`analyst_earnings_ibes`、`fundamental17`；`last.progress=2026-12-16T05:44:32.799078+00:00`（13:44:32 CST），`stalled=0`、`reconciled=0`。
- **已完成父/子本与耗时统计**：`pilot_20261216_02_timings.jsonl` 显示批内前 2 条单对象父本已 `COMPLETE`（均 `query_429_count=0`）：
  1. 第 1 条：`72.13s`（`05:40:40.57Z` → `05:41:52.70Z`，`first_progress=0.25s`，`max_gap=10.26s`）；
  2. 第 2 条：`114.04s`（`05:41:55.14Z` → `05:43:49.18Z`，`first_progress=0.25s`，`max_gap=72.22s`）；
  - 前 2 条均值 `93.09s`，第 3 条正在回测中；因 `serial` 模式在整批 8 条结束后原子入库，`arc_route8` 账本当前 `parents=[]`、`failed=[]`，2R/3R/4R 及 Double-2 命中数待 Batch 1 完成后统计。
- **额度与诊断**：`usage["2026-12-16"] = {observed: 0, reserved: 19}`（`actual=null`）；`_diag.jsonl` 与 `_summary.json` 尚未生成（无报错或 429 降档）。

## 2026-12-16 13:52:34 上海时间 · 定时巡检 #2（`task-376` 第 2 次）

- **进程与隔离状态**：`pilot_20261216_02` 进程存活（PID `340592`，状态 `S`，已运行 `11:57`），`pilot_run_02.log` 仍暂无内容。路线⑦ 4 个 systemd 单元均为 `inactive`。
- **批次与派发档位**：`Batch 1` 状态 `ACCEPTED`，`dispatch_mode=serial`，批规模 `size=8`（无降档），`last.progress=2026-12-16T05:52:28.558174+00:00`（13:52:28 CST），`stalled=0`、`reconciled=0`。
- **已完成父/子本与耗时统计**：`pilot_20261216_02_timings.jsonl` 显示批内已有 **5/8 条**单对象父本 `COMPLETE`（全部 `query_429_count=0`），当前正在跑第 6 条：
  - 第 1–5 条耗时：`72.13s`、`114.04s`、`146.15s`、`196.51s`、`166.10s`（均值 **`138.99s`**，区间 `72.13s–196.51s`，`max_progress_gap_sec` 最大 `72.67s`）。
  - 因 `serial` 模式整批结束后原子入库，`arc_route8` 账本仍为 `parents=[]`、`failed=[]`、`pending=8`；2R/3R/4R 与 Double-2 统计待 Batch 1 第 8 条结束后产出。
- **额度与诊断**：`usage["2026-12-16"] = {observed: 0, reserved: 19}`（`actual=null`）；`_diag.jsonl` 与 `_summary.json` 未生成，无异常或 429 降档。

## 2026-12-16 14:00:35 上海时间 · 定时巡检 #3（`task-376` 第 3 次收口与试点全量汇总）

- **进程与隔离状态**：`pilot_20261216_02`（PID `340592`）已退出（`PID_NOT_RUNNING`）；Batch 1 全部 8 条单对象父本已于 13:58 CST 在平台端跑完 `COMPLETE`，但在整批入库前触发 `normalize_batch_receipts` 匹配异常（`ValueError: Could not match simulation 4zXJwr6BT4EmbnhxwJfwF3h to a pending candidate`），进程中断，未继续派发 Batch 2。路线⑦ 4 个 systemd 单元仍全部为 `inactive`，未自动恢复；`task-376` 3 次定时巡检已完成。
- **账本与诊断状态**：
  - `arc_route8` 账本 `last.state = "UNCERTAIN"`（Batch 1, `size=8`, `dispatch_mode=serial`, `last.progress=2026-12-16T05:58:36.748819+00:00`, `parents=[]`, `failed=[]`, `pending=8`, `usage["2026-12-16"]={observed: 0, reserved: 19}`）。
  - `_diag.jsonl` 记录 1 条 `normalize_error`；原始全量回执已安全落盘于广州 `/root/worldquont/arc_route8_pilot/arc_route8_live/runtime/pilot_20261216_02_batch1_raw.json`（217,884 字节，含全部 8 个父本及 28 个子本），未生成 `_summary.json`。
- **异常根因定位（已只读复核 `arc_route8_live/pilot.py` 与原始回执）**：
  - `GET /simulations/{id}` 返回的 `sim.settings` 不含 `simulationMode` 键，而 `GET /alphas/{parent_id}` 返回的 `parent_data.settings` 才包含 `"simulationMode": "FULL"`；`normalize_batch_receipts` 在 `pilot.py:172` 写了 `sim.get("settings") or (parent_data or {}).get("settings")`，因 `sim.settings` 非空而未合并 `parent_data.settings`，导致 `_settings_subset_match` 校验 `simulationMode="FULL"` 时失败。
- **Batch 1 实测结果汇总（解析自 `pilot_20261216_02_batch1_raw.json`）**：
  - **耗时与限流**：8/8 父本均 `COMPLETE`，`query_429_count=0`，单父本耗时依次为 `72.13s`、`114.04s`、`146.15s`、`196.51s`、`166.10s`、`165.31s`、`82.77s`、`113.24s`（均值 **`132.03s`**，区间 `72.13s–196.51s`，Batch 1 总耗时约 `17m54s`）。
  - **父/子本与过线统计**：共完成 **8 父本 / 28 子本**（`analyst10` `gJgANELQ` 2 子、`global_seasonal_model` `ZYd5VrE3` 2 子，其余 6 个种子 `j2PEK8LE`/`wp2mdO25`/`78vA5YkL`/`ZYd5J3Zn`/`j2PE7wGZ`/`LLmjQNo2` 各 4 子）；所有子本 `maxTrade="ON"`，2R/3R/4R 基础过线数均为 **`0`**，Double-2 命中 **`0`**（Batch 1 最高子本为 `fundamental17` `USA/TOP1000` `QPNJ8bgQ`，`Sh=0.76, Fit=0.81, Tvr=0.0631`）。
  - **额度对账**：实时查询 `GET /users/self/activities/simulations` 显示 `2026-12-16` 当日已用 **`264`**（较停机基线 `232` 增加 `32` = 探测 `j2PEK8LE` `4` + Batch 1 28 子本，较 `snapshot_pilot_02.json` 基线 `236` 增加 **`28`**，账实完全一致）。
- **待用户决策**：暂停⑦后当前无任何在跑模拟；请确认下一步是 **（A）修复 `normalize_batch_receipts` 并从本地已落盘 `batch1_raw.json` 回放恢复+优化⑧候选筛选继续跑**，还是 **（B）执行阶段 D 余额对账与恢复路线⑦**。

## 2026-12-16 15:22 上海时间 · 选项 A 专项优化上线并启动 `pilot_20261216_03`（并发 + 华子哥 WDS + 历史 ARC 调参）

- **历史 ARC 盘点与华子哥 WDS 先验导出**：
  - 拉取平台历史 `120` 个 `RA_PARENT` / `365` 个 `RA_CHILD`，前 `30` 个高分父本中 `29/30` 使用 `STATISTICAL`、`30/30` 使用 `maxTrade="OFF", maxPosition="OFF"`，主配 `decay=10`。
  - 新增 `arc_route8_live/wds_arc_priors.py`（只读复用 `wq_research_v2.wds_adapter` 与 `operators_gold_81.json`，零改动⑦代码），从本地 `WebDataScope-1.0.6/data` 编译 4 区（USA/EUR/GLB/ASI）多区 D1 先验 JSON（`183` 个多区数据集、`11,894` 条字段先验，剔除黑名单与 RIC/BBID 映射表及拥挤 `pv1`，按绿区数 / `sharpe_gap_vs_mean` / 蓝海与甜点区 / 低出品率排序，仅在 `STATISTICAL` 与 `REVERSION_AND_MOMENTUM` 间选 WDS 推荐中性化）。
- **两项根因修复与 3 项优化**：
  1. `arc_route8_live/pilot.py` 修复 `normalize_batch_receipts` 合并 `sim.settings` 与 `parent_data.settings`（解决 `sim.settings` 缺 `simulationMode` 导致 `pilot_20261216_02` 入库失败的问题）。
  2. `arc_route8_live/pilot.py` 新增单线程非阻塞有限并发模式 `_run_concurrent_batch`（默认 `--dispatch-mode concurrent --max-concurrency 3 --max-child-slots 8 --poll-interval 3.0`，按子本占槽滚动补位、派发遇 `429` 自动退让降并而不中断整批）。
  3. `arc_route8_live/snapshot_builder.py`：默认改为历史高分参数（`neutralization=STATISTICAL`, `decay=10`, `maxTrade=OFF`, `maxPosition=OFF` + 8 条 Gold-81 历史 ARC 骨架）；`/data-fields` 改用 `order=-alphaCount`、`limit=30`、加 `429` 重试、严滤 `_time`/`_date`/`_status`/`_indicator`/`word_count`/`receivetime`/flag/FX 等元数据字段，并对选中字段逐区精确核验 `exact_regions`（杜绝 recorded vs actual 区域错配）。
- **验证状态**：
  - `python wq_research_v2/check_env.py`（改动后全量跑过 `94 passed`）及最新改后 `python -m pytest arc_route8_live/tests wq_research_v2/tests/test_arc_route8_guardrails.py -v`（`18 passed`）。
- **`pilot_20261216_03` 上线运行**：
  - 构建 `/root/worldquont/arc_route8_pilot/snapshot_pilot_03.json`（`18` 个干净多区信号候选，含 `risk60` `rsk60_crowding`、`other635` `headline_sentiment_score`、`model38` `star_val_implied10_eps_cagr`、`analyst69` `anl69_cps_best_eeps_nxt_yr`、`news17` `nws17_event_sentiment_score`、`model26` `mdl26_ep_yield_smartestimate_fy1` 等，`ny_day=2026-12-16`、`activity=264`、`remaining=4536`）。
  - `15:22 CST` 后台启动 `pilot_20261216_03`（PID `368065`，`--batches 2 --dispatch-mode concurrent --max-concurrency 3 --max-child-slots 8 --poll-interval 3.0`），启动 12s 核验：Batch 1 `state=ACCEPTED`（`size=8`、`reserved=26`、无报错无 diag、路线⑦ 4 个 systemd 单元仍为 `inactive`）。
  - 已设置定时任务 `task-646`（`*/5 * * * *`，共 3 次巡检）。

## 2026-12-16 15:26:31 上海时间 · 定时巡检 #1（`pilot_20261216_03` / `task-646` 第 1 次）

- **进程与隔离状态**：`pilot_20261216_03` 进程存活（PID `368065`，状态 `S`，已运行 `04:32`）。路线⑦ 4 个 systemd 单元全部为 **`inactive`**，未自动恢复。
- **批次、并发与限流自适应实测**：
  - `Batch 1` 状态 `ACCEPTED`，`dispatch_mode=concurrent`（`size=8` 档位），`stalled=0`、`reconciled=0`，最近心跳 `2026-12-16T07:26:19.48Z`（15:26:19 CST）。
  - 并发实测确认：`risk60`（4 子本）与 `model239`（2 子本）于 `07:22:02Z` 同时发出并成功并发（合计 `6` 子槽）。`07:23:36Z` `model239` 完成后（`93.92s`），`07:23:39Z` 在 `risk60` 仍在跑时尝试补发 4 子本 `other635` 触发平台 `429 CONCURRENT_SIMULATION_LIMIT_EXCEEDED`；有限并发调度器安全触发 `post_429_throttle`，将 `other635` 退回队列并将本批有效并发降至 `effective_concurrency=1, effective_child_slots=4`（未丢单、未中断），待 `risk60` 于 `07:26:04Z` 跑完（`241.70s`）后已于 `07:26:19Z` 继续推进第 3 条。
- **已完成父/子本与额度**：`timings.jsonl` 已记录 **2/8** 条单对象父本 `COMPLETE`（`model239` `93.92s`、`risk60` `241.70s`，均值 `167.81s`，`query_429_count=0`）；因整批原子入库，`parents=[]`、`failed=[]`、`pending=8`、`usage["2026-12-16"]={observed: 0, reserved: 26}`，2R/3R/4R 与 Double-2 待 Batch 1 第 8 条完结后汇总。

## 2026-12-16 15:31:38 上海时间 · 定时巡检 #2（`pilot_20261216_03` / `task-646` 第 2 次）

- **进程与隔离状态**：`pilot_03.pid=368065` 存活（状态 `S`，已运行 `09:39`）。路线⑦ 4 个 systemd 单元仍全部为 **`inactive`**。
- **批次、并发与限流状态**：`Batch 1` 状态 `ACCEPTED`（`dispatch_mode=concurrent`、`size=8` 未降档、`stalled=0`、`reconciled=0`），最近心跳 `2026-12-16T07:31:35.43Z`（15:31:35 CST）。自 `07:23:39Z` 自动退让至 `effective_concurrency=1, effective_child_slots=4` 后零新增 `diag` 报错。
- **已完成父/子本与耗时统计**：`timings.jsonl` 已完成 **4/8** 条（全部 `COMPLETE`，`query_429_count=0`）：
  - `model239` `93.92s`、`risk60` `241.70s`、`other635` `185.60s`、`model243` `130.60s`（均值 **`162.96s`**，区间 `93.92s–241.70s`）；当前正推进第 5 条 `other296`。
  - 因整批原子入库，`parents=[]`、`failed=[]`、`pending=8`、`usage["2026-12-16"]={observed: 0, reserved: 26}`，2R/3R/4R 与 Double-2 待 Batch 1 第 8 条完结后产出。

## 2026-12-16 15:36:30 上海时间 · 定时巡检 #3（`pilot_20261216_03` / `task-646` 第 3 次收口）

- **进程与隔离状态**：`pilot_03.pid=368065` **仍存活运行中**（状态 `S`，已运行 `14:31`），`task-646` 3 次定时巡检已全部完成。路线⑦ 4 个 systemd 单元仍全部为 **`inactive`**，未自动恢复。
- **批次与并发状态**：`Batch 1` 状态 `ACCEPTED`（`dispatch_mode=concurrent`、批规模 `8`、批内自动限流后以单槽稳定推进，`stalled=0`、`reconciled=0`），最近心跳 `2026-12-16T07:36:29.10Z`（15:36:29 CST）。自 `07:23:39Z` 的 1 次 `post_429_throttle` 后**零新增报错或 429**。
- **已完成父/子本与耗时统计**：`timings.jsonl` 已完成 **7 / 8** 条（全部 `COMPLETE`，`query_429_count=0`），正在跑第 8 条 `analyst69`（完结后将验证合并回执修复并自动进入 Batch 2）：
  - 7 条耗时：`model239` `93.92s`、`risk60` `241.70s`、`other635` `185.60s`、`model243` `130.60s`、`other296` `126.62s`、`model38` `97.27s`、`news54` `71.56s`（均值 **`135.32s`**，区间 `71.56s–241.70s`；前 2 条并发节省约 `94s`，7 条 / `22` 子本合计墙钟耗时 `14m25s`）。
  - 因 Batch 1 尚余第 8 条待收尾，账本仍为 `parents=[]`、`failed=[]`、`pending=8`、`usage["2026-12-16"]={observed: 0, reserved: 26}`；2R/3R/4R 与 Double-2 统计待 Batch 1 第 8 条入库后统一产出。
- **平台额度精确对账**：实时查询 `ny_2026_12_16_used = 286`（较 `snapshot_pilot_03.json` 基线 `264` 增加 **`+22` 子本** = 已完成的 7 条合计 `2+4+4+4+3+3+2=22` 子本，账实完全一致）。


## 2026-12-16 15:36:15 上海时间 · 定时巡检 #3（`pilot_20261216_03` / `task-646` 第 3 次收口）

- **进程与隔离状态**：`pilot_03.pid=368065` **仍在运行**（状态 `S`，已运行 `14:15`）。路线⑦ 4 个 systemd 单元仍全部为 **`inactive`**，未自动恢复；`task-646` 已完成全部 3 次定时巡检。
- **批次、并发与限流总结**：
  - **Batch 1** 状态 `ACCEPTED`（`dispatch_mode=concurrent`、`size=8` 未降档、`stalled=0`、`reconciled=0`），最近心跳 `2026-12-16T07:35:24.36Z`（15:35:24 CST）。
  - 并发与限流结论：全批仅首轮发生 1 次 `post_429_throttle`（`risk60` 4 子本 + `model239` 2 子本共 6 子槽并发成功；尝试叠加 4 子本 `other635` 达 8 子槽时触发 `CONCURRENT_SIMULATION_LIMIT_EXCEEDED`，调度器自动退让至 `effective_concurrency=1, effective_child_slots=4` 后全程零新增报错）。
- **已完成父/子本、耗时与额度**：
  - `timings.jsonl` 已完成 **6/8** 条单对象父本（均 `COMPLETE`，`query_429_count=0`）：
    - `model239` `93.92s`、`risk60` `241.70s`、`other635` `185.60s`、`model243` `130.60s`、`other296` `126.62s`、`model38` `97.27s`
    - 均值：**`145.95s` / 父本**（区间 `93.92s–241.70s`）；当前正跑 Batch 1 第 7 条 `news54`（余 `analyst69` 及 Batch 2 共 8 条）。
  - 因 Batch 1 尚未满 8 条，账本维持 `parents=[]`、`failed=[]`、`pending=8`、`usage["2026-12-16"]={observed: 0, reserved: 26}`，2R/3R/4R、Double-2 命中与最终额度结算待 Batch 1/2 完结后复核。
- **待用户决策**：继续等待 `pilot_20261216_03` 跑完 Batch 1–2 后验收结果（可再设后续巡检并评估是否调低 `max_child_slots=6` 做 4+2 混排提速），或收完 Batch 1 后执行阶段 D 对账与恢复路线⑦。



## 2026-12-16 15:31:12 上海时间 · 定时巡检 #2（`pilot_20261216_03` / `task-646` 第 2 次）

- **进程与隔离状态**：`pilot_03.pid=368065` 存活（状态 `S`，已运行 `09:12`）。路线⑦ 4 个 systemd 单元全部为 **`inactive`**，未自动恢复。
- **批次与流控状态**：`Batch 1` 状态 `ACCEPTED`，`dispatch_mode=concurrent`（批规模 `8` 未降档，批内沿用 `effective_concurrency=1, effective_child_slots=4` 稳态执行），`_diag.jsonl` 无新增报错，`stalled=0`、`reconciled=0`，最近心跳 `2026-12-16T07:30:47.809682+00:00`（15:30:47 CST）。
- **已完成父/子本与耗时统计**：`timings.jsonl` 新增第 3 条 `other635` 完成（`185.60s`，`07:26:06Z` → `07:29:11Z`，`query_429_count=0`），当前已完结 **3/8** 条（`model239` `93.92s`、`risk60` `241.70s`、`other635` `185.60s`，单父本均值 `173.74s`），第 4 条 `model243` 正在回测中。
- **额度与过线指标**：因整批完成后原子入库，账本仍为 `parents=[]`、`failed=[]`、`pending=8`、`usage["2026-12-16"]={observed: 0, reserved: 26}`；2R/3R/4R 与 Double-2 命中数待 Batch 1 完结后汇总。

## 2026-12-16 16:26 上海时间 · `pilot_20261216_03` 完结并上线持续守护进程 `worldquant-arc-route8.service`

- **`pilot_20261216_03` 终态汇总**：
  - `PID 368065` 已正常退出，`Batch 1` 与 `Batch 2` 全部 **`COMPLETED_FULL`**（`state=READY`，`failed=0`），共完成 **16 父本 / 54 子本**，`usage["2026-12-16"]={observed: 54, reserved: 0}`，`platform_ny_activity_after=318`（`264 + 54`，账实完全一致）。
  - 基础 2R/3R/4R=`0/0/0`，Double-2=`0`；最高表现子本为 `analyst69`（`6XoVqxA7`，`anl69_cps_best_eeps_nxt_yr`）`GLB/TOPDIV3000` `2rXzZEKJ`（`Sh=1.16, Fit=0.60, Tvr=0.1541`）、`ASI/TOP500` `KP5d8ebx`（`Sh=0.94, Fit=0.59, Tvr=0.1361`）。
  - 并发实测确认 BRAIN Gold `REGION_AGNOSTIC` 在途子槽硬上限为 `6`（`4+2=6` 并发零 429，`3+4=7` 与 `4+4=8` 触发 `CONCURRENT_SIMULATION_LIMIT_EXCEEDED`）。
- **⑧ 24×7 持续回测改造与本地验证**：
  - 新增 [daemon.py](../../../arc_route8_live/daemon.py) 与 [worldquant-arc-route8.service](../../../arc_route8_live/worldquant-arc-route8.service)（实验账本 `arc_daemon_v1`），实现：每批前校验路线⑦ 4 单元 `inactive`、按 6 子槽 `first-fit` 装箱并发、自动缓存并按华子哥 WDS 先验滚动补池（183 数据集）、高潜种子（`|Sharpe|>=1.0` 或双区 `>=0.8`）自动 6 轮单轴精修、满额日终休眠跨日自动续跑及 `daemon-ctl pause/resume/status` 启停控制；更新 [ADR-0004](../../../docs/adr/0004-arc-route8-isolation.md)。
  - 本地复跑 `python wq_research_v2/check_env.py` 与 `python -m pytest arc_route8/tests arc_route8_live/tests wq_research_v2/tests/test_arc_route8_guardrails.py wq_research_v2/tests/test_repo_guardrails.py -v` 全通过（**`97 passed in 20.10s`**，零跳过）。
- **广州 systemd 服务上线与首轮核验（16:26 CST）**：
  - 预热 17 个已验数据集到 `daemon_field_cache.json` 并启用 `/etc/systemd/system/worldquant-arc-route8.service`（`enabled` & **`active`**），路线⑦ 4 单元保持 **`inactive`**。
  - `arc_daemon_v1` Batch 1 已于 `16:25:41 CST` 进入 **`ACCEPTED`**（`size=8`、`reserved=27`、`last.progress=16:26:00 CST`，`_diag.jsonl` 零报错、`risk60`+`model239` 按 6 子槽平稳并发）。
  - 已设每 10 分钟定时巡检 `task-774`（共 3 次）。

## 2026-12-16 16:33:55 上海时间 · 持续守护进程巡检 #1（`arc_daemon_v1` / `task-774` 第 1 次）

- **服务与隔离状态**：`worldquant-arc-route8.service` 为 **`active`**，路线⑦ 4 个 systemd 单元保持 **`inactive`**（`daemon_control.json paused=false`）。
- **批次与日志进度**：`Batch 1` 状态 `ACCEPTED`（`size=8`、`reserved=27`、`last.progress=16:33:48 CST`、`stalled=0`、`reconciled=0`）。`arc_daemon.log` 与 `timings.jsonl` 显示批内已完结 **4 / 8** 条（均 `COMPLETE`，`query_429_count=0`）：
  - `model239:mdl239_combo_age` `124.93s`、`risk60:rsk60_crowding` `155.19s`、`other635:headline_sentiment_score` `112.65s`、`model243:mdl243_country_rank` `128.38s`（均值 `130.29s`）。
  - `08:32:25Z` 在跑 3 子本 `other296` 期间尝试叠加 3 子本 `model38` 时出现 1 次 `post_429_throttle`，已安全退回 `model38` 并继续稳定推进。
- **过线统计与额度**：因 Batch 1 尚在收尾（预计第 2 次巡检前入库并开启 Batch 2），账本当前 `parents=[]`、`failed=[]`、`2R/3R/4R` 与 `Double-2` 待整批结束后统计；实时平台日活 `332`（`318 + 14`，剩余配额 `4,268 / 4,600`）。

## 2026-12-16 16:44:31 上海时间 · 持续守护进程巡检 #2（`arc_daemon_v1` / `task-774` 第 2 次）

- **服务与隔离状态**：`worldquant-arc-route8.service` 保持 **`active`**（`daemon_control.json paused=false`）；路线⑦ 4 个 systemd 单元（`worldquant-route1-eur.service`、`worldquant-alpha-screen.service`、`worldquant-q4-ready-review.timer`、`worldquant-q4-ready-review.service`）全部保持 **`inactive`**，未自动恢复。
- **Batch 1 完结入库汇总（`COMPLETED_FULL` / `READY`）**：
  - 批内 **8/8 父本、27/27 子本** 全部 `COMPLETE` 并原子入库（`failed=[]`，`stalled=0`、`reconciled=0`，`usage["2026-12-16"].observed=27`），单父本耗时依次为 `124.93s`、`155.19s`、`112.65s`、`128.38s`、`126.66s`、`92.48s`、`99.50s`、`177.51s`（均值 **`127.16s`**，`query_429_count=0`）。
  - `2R / 3R / 4R = 0 / 0 / 0`，`Double-2 = 0`；全部 8 个父本均产出了 `>=2` 子区（`3+` 子区 `7` 个、`4` 子区 `4` 个）。最高表现子本为 `analyst69:anl69_cps_best_eeps_nxt_yr`（`6XoVpjNL`）：`GLB/TOPDIV3000` `mL0R5mK6`（`Sh=0.65, Fit=0.35, Tvr=0.0548, Ret=0.0364, maxTrade=OFF`）与 `EUR/TOP800` `wp2xaZN5`（`Sh=0.63, Fit=0.36, Tvr=0.0363, Ret=0.0410, maxTrade=OFF`）。
- **自动补池与 Batch 2 进展**：
  - 因 Batch 1 最高 `Sh=0.65` 未达精修阈值（`|Sh|>=1.0` 或双区 `>=0.8`），本轮未触发 `propose_refinements`；守护进程按华子哥 WDS 先验自动扫描并缓存至 **`41`** 个数据集（`daemon_cursor.dataset_idx=41`），补齐 `daemon_snapshot.json`（`17` 个候选，新增 `institutions6`、`pv106`、`model36`、`model31`、`pv37`、`model26`、`news46`、`model238`、`model39`、`news21` 等），于 `16:42:37 CST` 自动发起 **Batch 2**（`2gY4itcL94qcbDA3BGrRi2i`，`state=ACCEPTED`、`size=8`、`reserved=27`）。
  - Batch 2 已有 **2 / 8** 父本在 `6` 子槽并发下率先完成：`model239`（2 子本）`94.60s`、`other635`（4 子本）`105.61s`（`query_429_count=0`）；`16:44:26 CST` 补发 `model243` 时记入 1 次 `post_429`（`CONCURRENT_SIMULATION_LIMIT_EXCEEDED`, `attempt=1, retry_after_sec=15.0`），正在按退让策略安全续跑。
- **平台实时额度对账**：实时查询 `/users/self/activities/simulations` 显示 `2026-12-16` 当日已用 **`351`**（守护进程前基线 `318` + Batch 1 `27` + Batch 2 前 2 条 `6`，账实完全一致），距 `--day-budget 4600` 剩余 **`4,249`**（距 `--daily-cap 4800` 剩余 `4,449`，保留 `200` 缓冲）。

## 2026-12-16 16:53:54 上海时间 · 持续守护进程巡检 #3（`arc_daemon_v1` / `task-774` 第 3 次收口）

- **服务与隔离状态**：`worldquant-arc-route8.service` 保持 **`active`**（`daemon_control.json paused=false`）；路线⑦ 4 个 systemd 单元（`worldquant-route1-eur.service`、`worldquant-alpha-screen.service`、`worldquant-q4-ready-review.timer`、`worldquant-q4-ready-review.service`）全部保持 **`inactive`**，未自动恢复。`task-774` 已完成全部 3 次定时巡检。
- **累计批次与当前进展**：
  - **已入库**：`Batch 1`（`COMPLETED_FULL` / `READY`，**8 父本 / 27 子本**，`2R/3R/4R = 0/0/0`，`Double-2 = 0`，最佳子本 `analyst69` `6XoVpjNL` → `GLB/TOPDIV3000` `mL0R5mK6` `Sh=0.65, Fit=0.35`）。
  - **运行中**：`Batch 2`（`2gY4itcL94qcbDA3BGrRi2i`，`state=ACCEPTED`、`size=8`、`reserved=27`、`stalled=0`、`reconciled=0`，最近进展 `16:52:40 CST`）。
  - **Batch 2 批内完成情况**：`timings.jsonl` 与 `arc_daemon.log` 显示已完结 **5 / 8** 条单对象父本（均 `COMPLETE`，`query_429_count=0`）：
    1. `model239:mdl239_combo_age`（2 子本）`94.60s`
    2. `other635:headline_sentiment_score`（4 子本）`105.61s`
    3. `model243:mdl243_country_rank`（4 子本）`130.67s`
    4. `other296:oth296_sentiment`（3 子本）`145.45s`
    5. `model38:star_val_implied10_eps_cagr`（3 子本）`103.05s`
    - 前 5 条均值 **`115.88s`**（区间 `94.60s–145.45s`）；当前正在回测第 6 条 `analyst69:anl69_cps_best_eeps_nxt_yr`（尚余 `news17`、`institutions6`，完结后整批入库并自动延续下一批）。
  - **限流与异常记录**：`08:44:26Z / 08:44:42Z`（北京时间 `16:44`）`model243` 记入 2 次 `post_429` 重试，`08:47:12Z`（北京时间 `16:47:12`）`model38` 触发 1 次 `post_429_throttle` 并将本批并发降至 `effective_concurrency=1, effective_child_slots=4`，之后零新增报错、零丢单。
- **平台实时额度对账**：实时查询 `/users/self/activities/simulations` 显示 `2026-12-16` 当日已用 **`361`**（`318` 守护进程前基线 + Batch 1 `27` + Batch 2 已完结 5 条 `16`，账实完全一致），距 `--day-budget 4600` 剩余 **`4,239`**（距 `--daily-cap 4800` 剩余 `4,439`，保留 `200` 缓冲）。

## 2026-12-16 18:11 上海时间 · 5–8 天容量升级、四区 0-FAIL 锚点补齐与 Batch 5 恢复上线

- **Batch 4 自然收口与暂停验证**：
  - `Batch 4`（`33E8mW4OY4hIadbxYjPpaCf`）于 `17:43:54 CST` 完整入库 **`COMPLETED_FULL` / `READY`**（`actual=29`、`failed=0`，Batch 1–4 累计 **32 父本 / 0 失败**、`2026-12-16` 账本已用 `112`、`platform_ny_activity=430`、`2R/3R/4R=0/0/0`、`Double-2=0`、`best_sh=1.47` `xA28150w`；Batch 4 内 `other296` `d53VYamj` 录得 `EUR 1.17 / GLB 0.88 / USA 0.89`、`model243` `vRpMZzEv` 录得 `GLB 0.99 / ASI 0.96`、`analyst69` `KP5dvKVp` 录得 `GLB -1.19`），随后守护进程于 `cycle=5` 进入 **`PAUSED`**（`reason="upgrade_5day_pool"`）。
- **四区 0-FAIL 实盘锚点补齐（`GLB/USA/ASI/EUR` 全部 `>= 5`）**：
  - 升级 [proven_anchors.py](../../../../arc_route8_live/proven_anchors.py) 与 [__main__.py](../../../../arc_route8_live/__main__.py)：新增 `--audit-json`（接入 `/root/worldquont/data/submittable_audit_20261216.json`，将非单区图像字段优先前置排序）、`--min-per-region 5` 保底兜底（对不足 5 条的地区自动启用 `0-FAIL & Sharpe>=1.25 & Fitness>=0.55` 补齐）、过滤 `driver=gaussian` 误判字段、支持从已有 `proven_anchors.json` 预置 `lookup_cache` 避免重复请求；同步在 [test_live_adapter.py](../../../../arc_route8_live/tests/test_live_adapter.py) 补充 `test_proven_anchors_audit_json_and_min_per_region_fallback`。
  - 针对首轮 `build-proven-anchors` 仅产 `GLB=0, USA=3, ASI=20, EUR=20`（因 `sim_tasks` 前 60 条 GLB 全含 GLB 单区 `dl_riskfree_returns`），同步更新代码至广州重建并补齐 GLB 非单区多区候选，最终产出 `arc_route8_live/runtime/proven_anchors.json` 共 **`60` 条**已验证多区 0-FAIL Tier-0 锚点：**`GLB: 13 / USA: 7 / ASI: 20 / EUR: 20`**（宇宙分布 `LARGE: 40 / MEDIUM: 8 / SMALL: 12`）。
- **缓存合并、配置升级与 Batch 5 启动核验**：
  - 按 `id` 去重合并 `wds_prewarm_cache.json` → `daemon_field_cache.json`（合并后即刻可用缓存为 `28` 非空数据集 / `108` 多区字段 / `297` 待探父本 + `60` 锚点 = `0.56` 天已缓存量；配合 `183` 个 WDS 数据集 × `SMALL,MEDIUM,LARGE` 三宇宙 × `fields_per_dataset=12` × `--max-explore-rounds 3` + 守护 `scan_chunk=12` 滚动深扫与单轴精修，提供 **5–8 天**连续探索容量）。
  - 同步 [worldquant-arc-route8.service](../../../../arc_route8_live/worldquant-arc-route8.service) 至 `/etc/systemd/system/worldquant-arc-route8.service`，确认路线⑦ 4 个 systemd 单元均为 **`inactive`** 后执行 `systemctl daemon-reload && systemctl restart worldquant-arc-route8.service` 与 `daemon-ctl resume --reason "upgrade_5day_4region_anchors"`。
  - `35s+` 核验：`worldquant-arc-route8.service` 为 **`active`**（`PID 410652`，`paused=false`），`Batch 5`（`48eAj25LF4HL8I1PC3TEwaP`）已 **`ACCEPTED`**（`size=8, reserved=29, activity=430, remaining=4170`），成功注入 **3 条四区 Tier-0 锚点**（GLB `global_seasonal_model` `Wj3v6XGx` `Sh=2.25`、USA `ai_equity_alpha` `88G6KXzX` `Sh=1.68`、ASI `imbalance5` `npm3p6wE` `Sh=4.17`）+ **4 条单轴精修**（`analyst69` `SUBINDUSTRY`、`model243` `FAST`、`other296` `RAM`、`pv106` `decay=17`）+ **1 条新缓存探索种子**（`risk70:current_market_cap_usd`），`_diag.jsonl` 零新增报错。
- **本地最终回归验证**：
  - 末次编辑后运行 `python wq_research_v2/check_env.py` 与 `python -m pytest arc_route8/tests arc_route8_live/tests wq_research_v2/tests/test_arc_route8_guardrails.py wq_research_v2/tests/test_repo_guardrails.py -v`，**`102 passed in 14.77s`**（零跳过）。

## 2026-12-17 14:13 上海时间 · `HALTED_UNCERTAIN` 全链路子代理审计修复、Batch 6 只读结案与 `arc_daemon_v2` 恢复上线

- **异常定位（`arc_daemon_v1` Batch 6）**：
  - `2026-12-16 18:44 CST` Batch 6 的 8 个父本在 BRAIN 全部跑完 `COMPLETE`（实际产出 27 子本，含双 2 命中 `GrKAZYdJ` `GLB Sh=3.10/Fit=2.50` & `ASI Sh=2.82/Fit=2.59`、`j2PR719e` `EUR Sh=2.49/Fit=2.38`、`j2PR7V79` 四区全正 `GLB Sh=3.01`，完整原始回执留存于 `arc_daemon_v1_batch6_raw.json`），但在 `arc_route8/ledger.py::_collect` 记账时触发 `complete:ValueError` 进入 `HALTED_UNCERTAIN`。
  - 直接根因：`proven_anchors.py:303` 对 `cov < 0.50` 静默丢弃区域，导致 `ANCHOR:LARGE:GLB:other335:4bb4dd12`（`oth335_combined_all_region_hedge @ USA/TOP3000` 实测 `cov=0.4624`）被误判为 3 区 `['ASI','EUR','GLB']`，而 BRAIN `region="ALL"` 实跑生成 4 区 `['ASI','EUR','GLB','USA']`。
- **两轮独立子代理审查与全链路修复（严格限定 `arc_route8_live/`，`arc_route8/` 与路线⑦零改动）**：
  - **审计子代理**（`56e8ec5f`）全面排查出 9 类可触发 `UNCERTAIN`/`HALTED_*` 的 P0/P1 隐患；**复审子代理**（`a443e007`）首轮复查再揪出 3 处边界缺陷（分页 `count` 缺失、`dataset_hint` 400 回退、`RUNNING` 非终态误标 `ERROR`、`has_batch` 误过滤本轮新增锚点）及 2 处未使用导入，补修后二次复审给出 **`PASS`**。
  - 核心改动清单：
    1. [snapshot_builder.py](../../../../arc_route8_live/snapshot_builder.py)：`_get_data_fields_page` 在 429/5xx/网络/JSON 重试耗尽时抛 `RuntimeError`（严禁静默返 `[]` 投毒缓存）；新增 `find_exact_field_in_region` 采用 BRAIN 默认相关度排序（避开 `order=-alphaCount` 触发的 `offset>=100` HTTP 400 限制），先按 `dataset.id` 探测（400/404 时回退无 hint），分页严格控制在 `offset < 100`。
    2. [proven_anchors.py](../../../../arc_route8_live/proven_anchors.py)：移除按 `cov < 0.50` 静默丢区逻辑，记录全部存在区域（若某区非 MATRIX/VECTOR 或 `min_cov < 0.10` 则整字段拒绝），表达式空白折叠，并引入 `LOOKUP_SCHEMA_VERSION = 2` 防止复用 v1 脏缓存。
    3. [client.py](../../../../arc_route8_live/client.py)：修复 `POST /simulations` 遇显式 HTTP `401` 时 `max_tries=1` 误抛 `Unreachable` 的缺陷（允许 1 次重鉴权后重试；网络/超时 `RequestException` 仍严格 0 次盲重发）。
    4. [pilot.py](../../../../arc_route8_live/pilot.py)：透传 `expected_fingerprint`、空白归一化表达匹配、`_settings_subset_match` 容忍缺省默认键与浮点容差、修正 `REGULAR_SUBMISSION == "PASS"` 下 `included` 仅收录真正合格子本、防 `None/NaN/Inf/bool` 退化子本崩溃、禁止将非终态 `RUNNING` 伪装为 `ERROR/charged=0`、移除单对象轮询误判 `data.get("children")`、增强 5xx/408/网络瞬态轮询与拉取重试、落盘 `batch{id}_inflight.json` 检查点与入库预检诊断，并新增严格只读 `reconcile_batch`。
    5. [daemon.py](../../../../arc_route8_live/daemon.py) & [__main__.py](../../../../arc_route8_live/__main__.py) & [worldquant-arc-route8.service](../../../../arc_route8_live/worldquant-arc-route8.service)：`propose_refinements` 启用严格同池隔离与跨池字段互斥；新增 `--prior-experiments` 只读读取旧实验账本（`?mode=ro`）实现零重复续跑；新增 `reconcile` 与 `audit-field-cache` CLI 命令；systemd 切换至 `arc_daemon_v2 --prior-experiments arc_daemon_v1`。
    6. [test_live_adapter.py](../../../../arc_route8_live/tests/test_live_adapter.py)：新增 8 项专项单测覆盖上述全部路径并消除历史日期硬编码；`python wq_research_v2/check_env.py`（`AST & security scan passed (121 Python files)`）+ 全量 pytest **`110 passed`**（最新局部回归 `45 passed in 13.40s`）。
- **广州现场执行与恢复核验（14:13 CST）**：
  - 按护栏对 `arc_daemon_v1` Batch 6 执行唯一 1 次只读 `reconcile`（读取本地 `arc_daemon_v1_batch6_raw.json`，零重发），洁净收口为 `RESULTS_UNOBSERVED`（`reconciled=1`），原账本 48 条父本不可变归档。
  - `audit-field-cache` 重核 `daemon_field_cache.json`：**`89 checked / 0 updated / 0 removed / 0 errors`**。
  - 60 条四区 0-FAIL 锚点完成 v2 全量重验（`kept=60 / dropped=0`），**精准揪出并修复全部 3 处缺区隐患**：
    - `ANCHOR:LARGE:GLB:other335:4bb4dd12`：`['ASI','EUR','GLB']` → `['ASI','EUR','GLB','USA']`
    - `ANCHOR:LARGE:USA:model30:f6f620cb`：`['GLB','USA']` → `['ASI','EUR','GLB','USA']`
    - `ANCHOR:LARGE:USA:model30:a94bba51`：`['GLB','USA']` → `['ASI','EUR','GLB','USA']`
  - `worldquant-arc-route8.service`（`arc_daemon_v2`）已启动为 **`active`**，路线⑦ 4 个 systemd 单元保持 **`inactive`**；自动补扫推进至 `dataset_idx=72`（`21` 非空集 / `100` 字段），**Batch 1 已于 `14:10:42 CST` 进入 `ACCEPTED`**（`size=8, reserved=30, V1_V2_FP_OVERLAP=[]` 零重复），`14:12 CST` 前 2 条锚点（`imbalance5` `76.82s`、`ai_equity_alpha` `86.36s`）已 `COMPLETE` 且 `arc_daemon_v2_batch1_inflight.json` 检查点正常落盘，`_diag.jsonl` 零报错。

## 2026-12-19 14:30 上海时间 · Batch 13 缺区结案与 `arc_daemon_v4` 恢复运行

- 广州 v3 服务从 01:32 CST 起停派。原始回执显示 8 个已受理父本均 `COMPLETE`，共 28 个子本；其中 `vRpeqOnG`（`SMALL:other327/oth327_mktcap`）预期 4 区，实得 ASI、EUR、USA。原始缺区诊断、指纹和回执均保留。
- `reconcile --fetch` 原实现有原始回执时不会重读平台，且历史模拟 URL 可返回 HTTP 404。修复为优先使用原始终态模拟回执，再只读刷新父子本详情，阻止已结案批次重复对账。28 个子本的专项复核仍缺 GLB，v3 Batch 13 于 14:28:57 CST 记录为 `RESULTS_UNOBSERVED`（`reconciled=1`，预占 29，实际消耗未确认），保留所有 8 条受理指纹，不修改历史批次。见 `arc_daemon_v3_diag.jsonl` 和 v3 账本 reconcile 事件。
- 恢复前实测路线⑦ 4 个 systemd 单元均 `inactive`，平台纽约日 2026-12-19 消耗为 0；上一纽约日平台总消耗 565。仅在 SMALL 股票池字段缓存中隔离该字段，保留原缓存备份 `daemon_field_cache.json.bak.batch13_20261219`。新实验以 v1、v2、v3 为 prior experiments 去重，沿用既有服务参数。
- 14:30:47 CST `worldquant-arc-route8.service` 启动 `arc_daemon_v4`，首批 8 个父本（预占 31）进入 `ACCEPTED`，与 272 个历史受理指纹交集为 0。14:32:11 CST 检查点确认已受理 2 个父本、回收 1 个父本，v4 尚无诊断错误。已验证本地 ARC 专项及护栏 104 项、引擎全量 378 项测试通过。











## 2026-12-19 14:47 CST · v4 首批真实缺区复核与自动续派修复

- v4 Batch 1 的 8 个父本于 14:45:46 CST 全部回收，重复出现平台地区集合少于预估：`other327:oth327_sirc_lev`（父本 `2rXJRKYx`）计划 ASI/EUR/GLB/USA，平台终态实际 ASI/EUR/USA。
- 在批次边界暂停服务，部署 `ledger.py`、`pilot.py`、`daemon.py` 修复。仅对地区集合不一致且其余证据通过的回执启动一次只读复核。若确认终态父本及其完整子本 ID、身份与股票池一致，但地区仍有差异，单独记录 `REGION_MISMATCH_SKIPPED`（实际消耗、预期与实际地区、原始及复核回执），封存此 seed 并排除精修与绩效统计。未知或缺失回执仍按原护栏阻断。
- 使用新版代码对 Batch 1 唯一一次只读复核于 14:46:37 CST 结算为 `COMPLETED_FULL`（预占 31，实得 30，正常父本 7，缺区封存 1，`reconciled=1`），未重发父本。保留原始 raw 与新 `arc_daemon_v4_batch1_reconciled.json`；生产日志可追溯至 `arc_daemon_v4_diag.jsonl`。
- 14:46:52 CST 恢复服务，路线⑦未运行，Batch 2 于 14:46:54 CST 进入 `ACCEPTED`（8 父本、预占 31）。与 Batch 1 及 v1/v2/v3 历史指纹交集均为 0，已封存的 seed 未进入 Batch 2。新版自动复核、跳过和连续派发分支通过本地专项回归，实际现场手动调用同一复核函数完成结算。
- 测试：ARC 离线、实时适配及仓库护栏 110 项通过；环境扫描通过。仍需保留未知受理、超时未终态等硬停止规则，避免重发或把未知配额写成零。
- 14:48:17 CST 再次实测 Batch 2 已受理 2 个父本、回收第 1 个父本（`COMPLETE`，用时 81.19 秒），服务 `active`，本批诊断错误为 0。
