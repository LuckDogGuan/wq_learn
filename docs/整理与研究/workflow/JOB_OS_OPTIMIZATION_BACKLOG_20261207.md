# JobOS 多日调度器优化清单与巡检手册（2026-12-07）

> **基线采集时间**：`2026-12-07 09:28 CST`  
> **广州生产版本**：`jobos_glb_theme_20261206_Rv5Rd8Lt`（`worldquant-route1-eur.service`，`rollout_phase=3`，`daily_final_enabled=true`，`comparison_enabled=true`）  
> **运行健康度**：`SLEEP_UNTIL_NY_ROLLOVER`（今日已满额休眠），内存 `196.1 MiB / 512.0 MiB`，服务自 `2026-12-06 16:02:41 CST` 稳定运行、无意外重启；待跑库存 `15,360` 条（`3.2` 天跑道）。  
> **关联手册**：[JobOS 多日调度实施方案](OS_MULTIDAY_SCHEDULER_PLAN.md) · [JobOS RA 出货实施手册](JOB_OS_RA_YIELD_AND_DAILY_CLOSE_PLAN.md) · [多日滚动排期](JOB_OS_MULTIDAY_QUOTA_SCHEDULE_20261205.md) · [GLB TOPDIV3000 主题复验](../records/experiments/GLB_TOPDIV3000_THEME_AND_QUOTA_20261206.md)

---

## 一、实盘基线对比（EST 纽约日 `2026-12-04` 至 `2026-12-06`）

| 指标（按平台纽约日） | 2026-12-04（切换首日） | 2026-12-05 | 2026-12-06（最新） | 现状诊断 |
|---|---:|---:|---:|---|
| BRAIN 官方活动 | 3,999 | 4,784 | **4,800** | 额度对账与补派已能精准打满 4,800 |
| 台账发单尝试 | 4,800 | 4,920 | 5,072 | 含 508 未观测触发补派 |
| 有效 `QUICK` 完成 | 3,494 | 4,655 | 4,563 | 吞吐稳定（USA ~448–623/h） |
| 有效 `FULL` 完成 | 409 | 96 | **1** | **漏斗断裂**：Stage 1–2 强种子未晋级 S3–4 |
| 未观测条数 / 未观测率 | 801 / 16.7% | 169 / 3.435% | **508 / 10.0158%** | **491 条（96.7%）来自 `GLB/TOP3000`** |
| `QUICK` 强种子（`Sharpe ≥ 1.25` / `≥ 1.58`） | EUR 439 / 54 | USA 112 / 80 | **USA 65/47 + GBR 16/8 + GLB 1/1** | 强种子充足，但 `0 / 81`（USA+GBR）过 S3–4 门槛 |
| 终检候选 / 新增独立 `Useful` | — / 0 | 95（全 `RA_BLOCKED`）/ **0** | 1（`RA_BLOCKED`）/ **0** | A/B 对照中 `TREATMENT = 0`，尚无实盘出货 |
| 平台收口阻断（`platform_drain_blockers`） | — | 3 批 | **累计 34 批** | 32 批 GLB + 1 批 S3-GLB + 1 批 USA。需要平台 worker 的终检、PC 和提交受阻 |

本轮通过广州日结与只读 SQLite 复核 12 月 5、6 日，12 月 4 日列保留原切换基线。

---

## 二、优化项总览 Checklist

| 编号 | 优先级 | 状态 | 目标文件 / 对象 | 核心预期收益 |
|---|---|---|---|---|
| `P0-1` | **P0** | 本地实现 · 历史回放 | [job_callback_engine.py](../../../wq_research_v2/src/wq_research_v2/job_callback_engine.py) | 按换手折算 QUICK 晋级资格。12 月 6 日 USA/GBR 合计提名 `0 → 34` |
| `P0-2` | **P0** | 本地实现 | [job_os_manager.py](../../../wq_research_v2/src/wq_research_v2/job_os_manager.py) | 旧轮优先，保留主题抢占和同轮同区 FULL 优先 |
| `P0-3` | **P0** | 小批本地实现 · 34 批待证 | [multiday_queue.py](../../../wq_research_v2/src/wq_research_v2/multiday_queue.py) · [job_callback_engine.py](../../../wq_research_v2/src/wq_research_v2/job_callback_engine.py) | GLB/TOP3000 新生成批次最多 4 条。逐批保留平台完成证据门禁 |
| `P1-1` | **P1** | 延后 | [job_os_refinement.py](../../../wq_research_v2/src/wq_research_v2/job_os_refinement.py) | 先获得晋级修复后的两臂样本，再决定要试的表达式单轴 |
| `P1-2` | **P1** | 定时器已核 · 本地重跑保护 · 待首窗 | [activate_glb_topdiv_theme.py](../../../scripts/ops/activate_glb_topdiv_theme.py) · 主题定时器 | 重跑 `activate` 保留已登记规格，首窗发单及 `MATCHES_THEMES` 倍率待回收 |
| `P2-1` | **P2** | 本地实现 · 生产快照验证 | [wq_os_ctl.py](../../../scripts/ops/wq_os_ctl.py) | `status --summary` 将同一份快照的输出从 `1,350,774` 压至 `6,518` 字节 |
| `P2-2` | **P2** | 默认地区已对齐 · PC 保留待执行 | [run_config.json](../../../goal/run_config.json) · [START_HERE.md](../../../goal/START_HERE.md) | 默认不选 GLB，广州服务通过显式参数启用六地。`PC-EUR-PROBE-20261206` 仍为 `PENDING` |
| `P2-3` | **P2** | 已盘点 · 待分类归档 | 本地 Git 分支 `codex/local-sc-ppac-speedup` | 开工时有 15 个已修改文件及 38 个未跟踪文件，含本清单和其他工作 |

---

## 三、逐项优化详单

### P0-1：修复 `QUICK` 晋级 S3–4 的 `fitness >= 0.90` 误杀门槛

- **实盘证据**：
  - `2026-12-06` 纽约日有效 `FULL` 仅跑了 **`1` 条**（设计软目标 `1,500–2,000` 条/天），且 A/B 对照中 `TREATMENT` 为 **`0` 条**。
  - SQLite 统计显示当日 `USA` 有 **65 条 `Sharpe ≥ 1.25`**（均值换手 `0.885`、均值 Fitness `0.446`，`fitness ≥ 0.90` 为 **`0`**）、`GBR` 有 **16 条 `Sharpe ≥ 1.25`**（均值换手 `0.381`、均值 Fitness `0.522`，`fitness ≥ 0.90` 为 **`0`**）。绝大多数 `ROLL-2-USA` 任务战报均返回 `"stage34_derivation": "NO_VALID_STAGE34_BATCH"`。
  - 唯一漏过 `0.90` 的是 `GLB/TOP3000` 的 `news59 / mws59_event_fiscal_year`（`QUICK Sharpe 3.80 / Fitness 15.07 / TO 0.071`），转 `FULL` 后暴跌至 `Sharpe 0.37`（疑似日历/年份退化字段）。
- **源码根因**：
  - [job_callback_engine.py](../../../wq_research_v2/src/wq_research_v2/job_callback_engine.py#L131-L141) 在 `QUICK`（Stage 1–2 锁定 `decay=0`）直接采用 `fitness_min = 0.9 * RA_threshold(1.0) = 0.90` 作为派生硬门槛。
  - 根据平台公式 $\text{Fitness} = \text{Sharpe} \times \sqrt{|\text{Returns}| / \max(\text{Turnover}, 0.125)}$，`decay=0` 时的高换手会把未平滑强种子的 Fitness 压低 2–3 倍，导致真正高 Sharpe 种子被 100% 拦在门外，只有低换手退化字段能漏过去。
- **改造方案**：
  1. 保留各地区原 Fitness 门槛。仅对 `Sharpe ≥ 1.25` 且 `turnover > 0.25` 的 QUICK 候选，允许用 $\text{Fitness} \times \sqrt{\min(\text{TO}, 1.5) / 0.125}$ 达到同一提名门槛。公式假设收益和 Sharpe 保持，用于提名。FULL 验收继续使用平台返回的实际指标。
  2. 将提名筛选放在派生剪枝之前，避免落选种子占住合格同类种子的位置。沿用已有近线逻辑、每字段一条、每 Job 最多 16 个种子及 A/B 分组。年份字段只有一例转 FULL 后回落，暂不设置按名称惩罚的规则。
- **验收标准**：
  - 按纽约日发单时间只读读取生产 SQLite，使用 JobOS 类别、Pyramid、剪枝和每 Job 限额复算。12 月 5 日 USA 为 `1 → 42`，12 月 6 日 USA 为 `0 → 33`、GBR 为 `0 → 1`。计数为去重后的提名种子，后续还需分臂、入队和完成 FULL。
  - 门槛敏感性复算中，GBR 的 16 条强种子在 `turnover > 0.40` 时有 1 条通过 Fitness 筛选，降到 `>0.25` 后有 9 条。两档剪枝后均为 1 条独立提名，说明同字段重复限制对本样本比阈值更有影响。
  - 发布后按 `RA_REFINEMENT_COMPARISON.json` 核对两臂实际 FULL、RA 失败分布和每百 FULL `Useful` 产出。`1,500–2,000` 条/天仍是预算目标，当前样本不足以预测吞吐。

---

### P0-2：修复地区调度饥饿（防止 `Cycle N+1` 永久插队 `Cycle N`）

- **实盘证据**：
  - `2026-12-06` 跑完 `ROLL-1-GLB` 后，系统刚刚切到 `ROLL-1-GBR` 跑完第 1 个任务（49 条，`36` 条 `≥0.80`、`16` 条 `≥1.25`，命中率高达 `32.7%`）。
  - 随后触发 `< 4,800` 低水位补队，[multiday_queue.py](../../../wq_research_v2/src/wq_research_v2/multiday_queue.py#L178-L181) 入队了 `ROLL-2-USA`（1,038 条）、`ROLL-1-IND`（4,800 条）、`ROLL-1-ASI`（4,800 条）。
  - 调度器立即从 `GBR` 跳回 `ROLL-2-USA`，把剩余的 **`GBR (4,751)`、`IND (4,800)`、`ASI (4,800)`** 全部晾在 `PENDING` 队列里。只要每次补队在 `USA` 方向补充新库存，`GBR/IND/ASI` 就会无限期饥饿。
- **源码根因**：
  - [job_os_manager.py](../../../wq_research_v2/src/wq_research_v2/job_os_manager.py#L408-L418) 中 `_runnable_jobs(self, region_order, active_region, excluded=())` 接收了 `active_region` 参数但函数体内**完全未使用**；
  - 函数每次都从 `region_order` 下标 `0`（`EUR → USA → GLB → GBR → IND → ASI`）扫描首个有可执行任务的地区，完全不区分 `ROLL-1` 与 `ROLL-2` 轮次。
- **改造方案**：
  1. 先保留 `priority == 1` 紧急任务的地区抢占，再按 `(轮次, 地区顺序)` 选择常规作业。同轮同区仍按 priority 派发，派生 S34 延续父任务轮次。普通队列的所有可运行阶段均参与日预算，旧轮的阶段预算用完时可转到仍有额度的作业。
  2. 补队的地区库存按滚动 S12 汇总，避免 S34 派生占用 S12 的单区备料额度。地区抢占和阶段预算仍使用同一候选集。
- **验收标准**：
  - 单测验证 `ROLL-1-GBR`、`ROLL-1-IND`、`ROLL-1-ASI` 在 `ROLL-2-USA` 存在时仍按 `Cycle 1` 顺位先跑完；
  - 单测验证旧轮只剩 S34、新轮有 S12 时，S34 达到当日阶段预算后可选择 S12，避免轮次排序把另一阶段挡在预算视野外。
  - 广州队列快照的只读回放中，生产版首选 `ROLL-2-USA-042e7e899628761512`，本地修正版首选 `ROLL-1-GBR-92f3689635c531a6c1`。
  - 广州上线后 `active_region` 在 `USA` 清完或轮次约束生效后能正常完成 `GBR → IND → ASI` 一轮闭环。

---

### P0-3：治理 `GLB` 高未观测率（OOM / `0.35` 卡死）与 34 批终检/提交死锁

- **实盘证据**：
  - `2026-12-06` 共产生 `508` 条 `RESULTS_UNOBSERVED`（`10.02%`），其中 **`491` 条（`96.7%`）来自 `GLB/TOP3000`**（`264` 条 `Sim ERROR: Your simulation probably took too much resource.` + `227` 条 `Poll stalled at progress=0.35 for 360s`）。
  - `GLB` 未观测重灾区高度集中：
    - 按纽约日发单时间复算：`JOBOS_MODE_C_STRICT_2CAT` 为 `145/252` 未观测（57 资源错误 + 88 卡死，`57.5%`），其他模板合计 `346/978`（`35.4%`）。这个对比没有控制数据集和字段，足以支持减载试验。
    - 按数据集：`fundamental44`（237 条：160 OOM + 77 卡死）、`institutions6`（64 条）、`institutions18`（56 条）、`sentiment22`（40 条）、`news73`（40 条）、`news59`（39 条）。
  - 更严重的是，截至 `2026-12-07 09:28 CST`，`progress.json` 和 `2026-12-06.json` 已累计 **`34` 批 `platform_drain_blockers`**（32 批 `ROLL-1-GLB-*` + 1 批 `S3-ROLL-1-GLB-*` + 1 批 `ROLL-2-USA-e0d7998ad28fb599ec-002`）。只要这些阻断标记还在，日末独占终检一旦遇到需要上线查 SC/PC/Check/PATCH 的合格因子，就会直接停在 **`WAITING_FOR_PLATFORM_DRAIN`**，同时也会拦住手动提交入口。
- **源码根因**：
  1. `multiday_queue.py` 允许常规 GLB 库存使用双腿 `JOBOS_MODE_C_STRICT_2CAT`，同一 MultiSim 原先最多 8 条。历史结果显示双腿模板的未观测率更高，其因果效果尚需在同规格下核对。
  2. `sim_runner.py` 的托管路径禁用自动 DELETE。线上 34 批共 260 条记录均无 `zombie DELETE OK`。台账有进度地址，现有记录缺少平台终态，批次年龄和本地休眠不足以证明平台已释放 worker。
- **改造方案**：
  1. 新生成的 `GLB/TOP3000` 滚动和派生批次最多 4 条，生成时分配独立 batch ID，保持每个批次的进度地址和重启对账对应。已登记规格按其哈希执行，TOPDIV3000 主题沿用自身批次配置。
  2. 第一轮只改批大小。按 `(universe, template, dataset)` 留分母，有条件时与同模板同数据集做对照，再决定是否使用已有模板暂停或收紧库存比例。
  3. 历史阻断只在有对应 BRAIN 终态或支持工单证据时，暂停 JobOS 后逐批 `confirm-drained`。沿用只对账一次规则和 PC、回测、提交互斥门禁。
- **验收标准**：
  - 补队单测验证 GLB/TOP3000 的 8 条候选分成两个独立登记批次，每批 4 条。
  - 实盘按同一纽约日发单定义记录未观测率、每小时完成量和按模板分类的失败。原基线为 `491/1230 = 39.9%`，`<8%` 为目标。
  - 34 批保持待证，清零时间取决于逐批证据取得情况。

---

### P1-1：扩充 Stage 3–4 单轴精修的“表达式层”工具箱

- **实盘证据**：
  - `2026-12-05` 日结 `final.reasons` 中的 `95` 条 FULL 候选均为 `RA_BLOCKED`。终检归因计数为 `LOW_FITNESS`（**93**）、`LOW_SHARPE`（**89**）、`IS_LADDER_SHARPE`（**49**）、`CONCENTRATED_WEIGHT`（2）、`HIGH_TURNOVER`（2）、`LOW_SUB_UNIVERSE_SHARPE`（1）。此处使用日结终检归因，单条候选可能命中多个原因。
- **源码根因**：
  - [job_os_refinement.py](../../../wq_research_v2/src/wq_research_v2/job_os_refinement.py#L7-L18) 的 `SUPPORTED_AXES` 目前**只改设置层 3 个字段**：`decay ∈ {5, 10, 20}`、`neutralization ∈ {SECTOR, MARKET, CROWDING, STATISTICAL, REVERSION_AND_MOMENTUM}`、`truncation ∈ {0.04, 0.03}`，完全没有表达式层算子改写。
  - 精修计划和失败回退目前都使用设置字段。启用表达式轴前，需要保存表达式基线，覆盖普通精修和 PC 救援调用点，并在允许的轮次内选择该轴。当前 RA 路径使用 `IS_LADDER_SHARPE`，`LOW_2Y_SHARPE` 属于 ATOM 检查分支。
- **改造方案**：
  - 待 P0-1 上线回收可归因的 `TREATMENT` 样本，再从 [run_config.json](../../../goal/run_config.json) 现有工具箱挑一个表达式单轴。95 条 RA 失败发生在治疗组样本不足时，无法据此给表达式工具排序。
  - 备选方案需遵守 Decision #3、每轮单轴、至多 6 轮、低于 8% 跳过降换手和 `lambda_max <= 1`：
    - 针对 `HIGH_TURNOVER / LOW_FITNESS`：新增表达层单轴 `ts_target_tvr_decay(expr, lambda_min=0, lambda_max=1, target_tvr=0.02)`（以及备选 `target_tvr=0.05`）、`ts_decay_linear(expr, 10)`、`hump(expr, hump=0.01)`（仅限无 `tail(..., newval=0)` 外壳且非 `ASI/MINVOL1M`）；
    - 针对 `LOW_2Y_SHARPE / IS_LADDER_SHARPE`：新增 `ts_mean(expr, 22)` 时序平滑轴与 `group_zscore / group_rank(..., subindustry)` 截面稳健化对照轴；
    - 写入 `spec` 的 `refinement` 血缘中以支持 `ExprValidator` 校验与多轮不重复回放。
- **验收标准**：
  - 在 `test_job_os_refinement.py` 中覆盖新表达层轴的合法性、Gold-81 校验及“最多 6 轮 / 连续 2 轮无改善止损”；
  - 对比 `RA_REFINEMENT_COMPARISON.json` 中 `TREATMENT` 相对 `CONTROL` 的每百 FULL `Useful` 产出提升。

---

### P1-2：`GLB/TOPDIV3000` 主题首窗实时验收（今日 `13:00:30 CST`）

- **实盘背景**：
  - 主题窗口为纽约日 `2026-12-07` 至 `2027-01-03`，定时器 `worldquant-glb-topdiv-theme-20261207.timer` 将于 **`2026-12-07 13:00:30 CST`** 触发 [activate_glb_topdiv_theme.py](../../../scripts/ops/activate_glb_topdiv_theme.py)，把 `GLB-TOPDIV-THEME-20261207-BASE` 以 `priority=1` 插入 JobOS，并按 `theme=true` 自动补选合格字段（`model140 / other635 / model170`）。
  - 12 月 7 日上午通过广州 `systemctl` 确认 `OnCalendar=2026-12-07 13:00:30 Asia/Shanghai`、`Persistent=yes`，守护进程参数明确包含 GLB。首批发单、回收及倍率需等待窗口开始。
  - 本地修复已覆盖激活脚本重跑。基础作业一旦登记，再次 `activate` 跳过基础规格写入，保护已绑定哈希。`prepare` 仅用于登记前备料。
- **验收要点**：
  1. `13:10 CST` 巡检时核实：定时器触发成功、主题批次成功以 `priority=1` 抢占开跑、纽约日额度已重置且无 `401/429`；
  2. 核对首波 `GLB/TOPDIV3000` 的 `QUICK` 回收与未观测率；
  3. 晋级 `FULL` 后用 Alpha 详情中的 `MATCHES_THEMES` 核验实际倍率。`theme=true` 字段筛选只用于备料，`2×/3×` 以完整 Alpha 的平台回读为准。
  4. 激活器只在入队时检查有效期。主题若到 `2027-01-04 13:00` 上海时间仍有剩余作业，按排程暂停主题派发并切回常规队列。

---

### P2-1：为 `wq_os_ctl.py status` 增加 `--summary` 轻量摘要模式

- **现状痛点**：
  - [wq_os_ctl.py](../../../scripts/ops/wq_os_ctl.py#L237-L258) 执行 `status` 时会完整序列化所有历史与待跑 `managed_jobs`（含全部 `spec_paths` 与 `spec_hashes` 数组）以及全量 `progress.jobs`，单次输出体积达 **`1.35 MB` JSON**，极易造成命令行或 AI 上下文截断，且无法一眼看清各地区/阶段剩余量。
- **改造方案**：
  - 已新增 `status --summary`，保留原 `status` 格式。摘要保留 `runtime`、进度和额度，将作业按 `(state, region, universe, stage_band)` 聚合，列出阻断总数与前 10 条。用广州同一份只读快照验证，摘要保留 `3.2` 天跑道及 `34` 个阻断数，体积缩小约 `99.5%`。要求严格只读时沿用第 2、5 层，CLI `status` 仍会初始化本地台账结构。

---

### P2-2：清理遗留挂起项并统一配置/文档口径

- **具体问题**：
  1. 生产台账确认 `PC-EUR-PROBE-20261206` 为 `PENDING`。保留任务，等待平台阻断证据与独占窗口。`EXCLUSIVE_PC` 不参与模拟派发。
  2. `default_track_id=baseline_v1` 用于默认研究路线，保留路线①的 EUR 锁定。广州服务通过显式 `--region EUR,USA,GLB,GBR,IND,ASI` 启用六地。JobOS 的本地默认命令和补队不选 GLB，显式授权后可加入，已补充接班文档。

---

### P2-3：整理并归档本地未提交代码

- **现状**：审查开工时 `codex/local-sc-ppac-speedup` 有 **15 个已修改文件和 38 个未跟踪文件**，同时包含 JobOS 基线、筛选、SC/PC 和研究资料。
- **归档口径**：按功能域核对归属并逐批暂存。广州现有发布目录是当前生产基线，混合工作树不能据此一并认定为同一版本。

---

## 四、5 层实盘巡检速查手册（全程只读 · 零干扰）

接手巡检或排查异常时，按以下从浅到深的 5 层顺序执行（严禁在活跃回测期并发跑 PC、严禁非提交前无端调用 `/check`）：

### 第 1 层：服务存活、内存与定时器
```powershell
ssh guangzhou 'systemctl status worldquant-route1-eur.service --no-pager -n 15; systemctl list-timers --all --no-pager | grep -i worldquant || true'
```
关注点：`Active: active (running)`、`Memory < 512.0M`、重启次数无异常增长、定时器下次触发时刻。

### 第 2 层：读取 `progress.json` 核心摘要（过滤大列表）
```powershell
$py = @'
import json, pathlib
p = json.loads(pathlib.Path('/root/worldquont/data/job_os/progress.json').read_text(encoding='utf-8'))
for k, v in p.items():
    if k == 'jobs':
        print(f'jobs_count: {len(v)}')
    elif k == 'daily_final' and isinstance(v, dict):
        print('daily_final:', {fk: (f'<{len(fv)} blockers>' if fk == 'platform_drain_blockers' else fv) for fk, fv in v.items()})
    else:
        print(f'{k}: {json.dumps(v, ensure_ascii=False)}')
'@
$py | ssh guangzhou "/root/miniconda3/bin/python -"
```
关注点：`state`、`runway_days`（`<1.0` 触发补队）、`usage.official_activity / api_remaining / dispatch_remaining`、`active_region / active_job_id`、`refill.blocked`、`daily_final.state`。

### 第 3 层：日结战报、A/B 对照与任务台账尾部
```powershell
ssh guangzhou 'cd /root/worldquont/data/job_os/job_reports && ls -lt daily/ | head -n 6; latest=$(ls -t daily/*.md | head -n 1); test -z "$latest" || cat "$latest"; test ! -f RA_REFINEMENT_COMPARISON.json || cat RA_REFINEMENT_COMPARISON.json'
```
关注点：官方活动是否打满 `4,800`、FULL 数量是否正常、未观测率是否超 `5%`、终检分类与失败原因、`TREATMENT` 对照样本是否增长。

### 第 4 层：控制面与轮动游标检查
```powershell
python scripts/ops/wq_os_ctl.py --ssh guangzhou rotation status USA/TOP3000
python scripts/ops/wq_os_ctl.py --ssh guangzhou rotation status GLB/TOP3000
```
部署摘要版本后可使用 `python scripts/ops/wq_os_ctl.py --ssh guangzhou status --summary`。发布前仍可用第 2 层的只读 JSON 巡检。

### 第 5 层：只读 SQLite 台账深度诊断（抓漏斗与卡死根因）
```powershell
$py = @'
import sqlite3
from datetime import datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo
conn = sqlite3.connect('file:/root/worldquont/data/wq_v2_ledger.db?mode=ro', uri=True)
conn.row_factory = sqlite3.Row
ny = ZoneInfo('America/New_York')
today = datetime.now(ny).date()

print('=== 1. MANAGED_JOBS ===')
for r in conn.execute("SELECT state, region, universe, stage_band, priority, count(*) as cnt, sum(planned_items) as planned FROM managed_jobs GROUP BY state, region, universe, stage_band, priority ORDER BY state, priority, region"):
    print(dict(r))

managed_day = """
    FROM sim_tasks t
    WHERE t.submitted_at_utc>=? AND t.submitted_at_utc<?
      AND EXISTS (SELECT 1 FROM managed_jobs j WHERE j.sim_mode=t.simulation_mode
        AND t.batch_id>=j.batch_prefix
        AND t.batch_id<substr(j.batch_prefix,1,length(j.batch_prefix)-1)
            || char(unicode(substr(j.batch_prefix,-1))+1))
"""
print('=== 2. JOBOS FUNNEL AND TOP UNOBSERVED REASONS (LAST 3 NY DAYS) ===')
for age in range(3):
    day = today - timedelta(days=age)
    lo, hi = (datetime.combine(d, time(), ny).astimezone(timezone.utc).isoformat()
              for d in (day, day + timedelta(days=1)))
    print(day.isoformat())
    for r in conn.execute(f"""
        SELECT t.region, t.simulation_mode, t.status, count(*) AS cnt,
               sum(CASE WHEN t.sharpe >= 0.80 THEN 1 ELSE 0 END) AS sh080,
               sum(CASE WHEN t.sharpe >= 1.25 THEN 1 ELSE 0 END) AS sh125
        {managed_day}
        GROUP BY t.region, t.simulation_mode, t.status
        ORDER BY t.region, t.simulation_mode, t.status
    """, (lo, hi)):
        print(dict(r))
    for r in conn.execute(f"""
        SELECT t.region, t.dataset_id, substr(coalesce(t.error_reason,''), 1, 100) AS reason,
               count(*) AS cnt
        {managed_day} AND t.status='RESULTS_UNOBSERVED'
        GROUP BY t.region, t.dataset_id, reason
        ORDER BY cnt DESC LIMIT 10
    """, (lo, hi)):
        print(dict(r))
'@
$py | ssh guangzhou "/root/miniconda3/bin/python -"
```
离线 SC 和正交校验属于另一个操作步骤。使用已有本地快照的命令如下，输出写入本地 `data/synced_guangzhou`：
```powershell
$env:PYTHONPATH = 'wq_research_v2/src'
python scripts/ops/sync_and_screen_local.py --source 'C:\path\to\ledger-snapshot.db' --metadata-root data/job_os
```

---

## 五、推荐实施顺序与部署红线

1. **核对本地回归与发布基线**。本轮从仓库根目录运行 `python -m pytest -q wq_research_v2/tests`，共享工作树最终一轮 253 项通过，`git diff --check` 和本轮改动的 Python 文件 AST 检查通过。按功能划分混合工作树，发布记录写明相对广州现有 release 的差异。
2. **窗口内发布并逐批确认**。发布时核对平台和广州在途，沿用独立发布目录与回退指针。每个历史阻断持有 BRAIN 终态或支持回复后才逐批执行 `confirm-drained`。
3. **检查首窗与派发效果**。主题窗口开启后核对激活、QUICK 回收及满足资格的 FULL 倍率。修复上线后分别检查旧轮收口、GLB 小批未观测率与 A/B 终检产出。
4. **用两臂数据决定下轮单轴**。候选按真实失败项和缺口排序，每次只改一个表达式参数或设置，保留原始 lineage 与既有止损条件。
5. **不可逾越的红线**：严格 D1-Only（`delay == 1`）、永久禁止 `+ / * / trade_when`、单条信号最多 `2` 个数据类别、绝不自动调用 `POST /alphas/{id}/submit`、`GLB` 最多 `3` 线程 / 其他地区最多 `4` 线程、PC / 回测 / 提交三者严格互斥。

---

## 六、2026-12-07 上午上线与阻断核销验收记录

- **代码收尾与本地验收**：
  - 提取公共函数 `job_schedule_key`（[job_os_manager.py](../../../wq_research_v2/src/wq_research_v2/job_os_manager.py#L185-L194)），将 [daemon_ra_runner.py](../../../wq_research_v2/src/wq_research_v2/daemon_ra_runner.py#L2531-L2532) 生成 `progress.json` 的排序键与实际调度对齐，并在 [test_job_os_manager.py](../../../wq_research_v2/tests/test_job_os_manager.py#L160-L168) 新增单测覆盖；
  - 本地全量回归 **`254 passed in 63.51s`**，AST 与 `git diff --check` 全部通过；
  - 54 个 JobOS 相关改动与文档已干净提交至 `codex/local-sc-ppac-speedup`（commit `a4e8626`，未含 `.scratch/` 实验目录）。
- **广州生产发布与回退指针**：
  - 于休眠窗口（`SLEEP_UNTIL_NY_ROLLOVER`，受管在途 `0`）部署新 release：`/root/worldquont/releases/jobos_p0_fix_20261207_zJ8praRo`；
  - 同步更新 `/etc/systemd/system/worldquant-route1-eur.service.d/50-jobos.conf` 与 `/etc/systemd/system/worldquant-glb-topdiv-theme-20261207.service` 的 `WorkingDirectory` 指向新目录；回退备份保存于新 release 目录内（`previous_50_jobos.conf`、`previous_theme.service`、`previous_runtime.json`，原版目录为 `jobos_glb_theme_20261206_Rv5Rd8Lt`）；
  - 重启后服务 `active (running)`（Main PID `1354483`，内存约 `58.4 MiB / 512 MiB`，`NRestarts = 0`）；
  - 运行 `python scripts/ops/wq_os_ctl.py --ssh guangzhou status --summary` 验证通过：输出紧凑摘要（`remaining_days = 3.2`，`rollout_phase = 3`，`state = SLEEP_UNTIL_NY_ROLLOVER`），且 `progress.json` 首列排队已由旧 `ROLL-2-USA-*` 切换为 `ROLL-1-GBR-92f3689635c531a6c1`。
- **34 批历史阻断只读查验与合规核销**：
  - 对全部 34 批 `platform_drain_blockers` 逐批串行只读 `GET <progress_url>`（0.5s 间隔，零 `POST` / 零 `/check` / 零 `DELETE`）：
    - **已核销 `11` 批（`88` 条 `sim_tasks`）**：`3` 批返回 `HTTP 200 status=COMPLETE`（`ROLL-1-GLB-4420126d60216d8743-000`、`ROLL-1-GLB-d26480491dfdec7426-004`、`ROLL-2-USA-e0d7998ad28fb599ec-002`），`8` 批返回 `HTTP 404`（平台已过期清理）；在 `pause-all` 确认 `PAUSED` 后逐批执行 `confirm-drained` 写入观测证据，并立即 `resume-all` 恢复 `SLEEP_UNTIL_NY_ROLLOVER`；
    - **保留未核销 `23` 批**：`18` 批仍返回 `HTTP 200 + Retry-After: 5.0`（`progress = 0.9 / 0.8 / 0.1`），`5` 批返回 `HTTP 500`（含 `S3-ROLL-1-GLB-331d535f018ec3a85e-S34-00001` 与 4 批 `ROLL-1-GLB-*`）；
  - 核销后复查 `status --summary`：`platform_drain_blocker_count` 已由 **`34` 降至 `23`**，剩余 23 批在确认平台终态或支持工单前继续按红线保留门禁。
