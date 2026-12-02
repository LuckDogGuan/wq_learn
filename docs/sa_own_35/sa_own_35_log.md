# 路线 ⑤：SuperAlpha 独立路线（SuperAlpha Own v1.0）专属运行日志

> **规则**：本日志仅记录路线 ⑤ 的启动回执、额度预算、SA 回测批次、断点续传与只读 status/ammo 查询结果。全局可复用经验同步写回 [OPTIMIZATION_LEDGER.json](../agents/OPTIMIZATION_LEDGER.json)。

## 2026-11-28 · 路线 ⑤ 初始化建档

- `[TRACK:super_alpha_own_v1]` **初始化完成**：基于路线④（`alphaforge_agy_dsh_v4`）工程闭环 + 王哥/贺六浑/管理员 SuperAlpha 方法论，完成路线 ⑤ 建档。
- **额度预算**：SA `400/天`（硬上限）· RA 主线 `4,200/天`（`daily_target`/`alpha0_switch_threshold` 由 4,500 下调）· 合计 4,600 ≤ 5,000，安全垫 400。
- **代码落地**：
  - SA runner：`wq_research_v2/src/wq_research_v2/sa_runner.py`（`type=SUPER` 单发、`MAX_WORKERS=3`、断点续传、reconcile-once、绝不 `/submit`）
  - CLI：`python -m wq_research_v2 sa {preview,run,resume,status,ammo}`
  - 独立台账：`data/sa_own_ledger.db`（严禁写主线 `wq_v2_ledger.db`）
  - 单测：`wq_research_v2/tests/test_sa_runner.py`
- **当前状态**：`READY_FOR_MANUAL_LAUNCH`（不干扰广州正在运行的路线②主守护进程；SA 需 ≥100 OS 解锁，status 查询确认后手动启动）。

## 2026-11-28 17:58 CST · 单条平台验收

- [V] 账号为 GOLD。显式过滤 `type=REGULAR&status=ACTIVE` 返回全账号 100 条，EUR D1 有 20 条。原查询的 10,000 含未提交记录，不能视为解锁证据。
- [V] 预览生成 EUR/TOP2500 D1 的 `SUPER` payload。单条实跑 `SA-EUR-OWN-20261128-001-000` 返回 HTTP 400，未取得模拟或 Alpha ID，独立台账保留 `RESULTS_UNOBSERVED`。只读 `OPTIONS /simulations` 只有 `REGULAR` 与 `REGION_AGNOSTIC`，选腿接口返回 HTTP 403。当前账号尚未验证可运行 SuperAlpha，未重发，未提交。
- [V] CLI 修复 SA 和 RA 台账隔离，`status` 显示平台能力，`run` 在没有 `SUPER` 时于 POST 前退出。`resume` 当前列出未结任务，自动恢复轮询待实现。
- [V] DSH 已完成独立只读核验，确认 `resume` 只打印待处理任务。Job `hub-14-mx08g1q0`，`dsh-opencode-go/deepseek-v4.1-flash`，`done`，输入 12,537 / 输出 13,979 tokens，读取 2 次。

## 2026-11-30 10:53 CST · 切换路线⑤与首对 SA 回测

- [V] BRAIN 账号 GOLD，101 条 `ACTIVE` D1 Regular，`OPTIONS /simulations` 已开放 `SUPER`。Codex 原三小时路线④巡检改为路线⑤每 35 分钟，回读状态 `ACTIVE`。广州当时在执行独立路线① `RA-R1-20261130-EUR-*`。
- [V] BRAIN `/simulations/super-selection` 按 EUR/D1 查询。严格条件 `0.1 < prod_correlation < 0.6` 联合其他约束返回 0 条，`own` 返回 21 条。首批 `SA-EUR-OWN-20261130-BASELINE` 在 EUR/TOP2500 D1 用 `own`、等权、中性化 `SUBINDUSTRY`，只切 `componentActivation`。回测 2/2 完成，0 未观测。规格和 BRAIN 明细存 `data/sa_own_runs/`，任务写独立 SA 台账。
- [V] IS `legWJPE2`，Sharpe 3.73、Fitness 3.24、Margin 18.60 bp、换手 10.12%。官方终检两项相关性待判定，Selection 和 Combo 两段说明各低于平台 100 字符要求。OS `0mGpn2xv`，Sharpe 0、换手 0、BookSize 0。SA 回测止于 2023-12-31，21 条 EUR 组件均从 2024-01-01 开始 OS，当前数据无法评价样本外表现。标签与提交均为 0。
- [V][C] USA/D1 `own && (os_start_date < '2024-01-01')` 经 BRAIN 预查正好 16 条，均从 2023-01-21 开始 OS。待广州 EUR 批次收口后，优先用这组组件在 USA/TOP3000 做同参等权 IS/OS 小试点。EUR 组件或回测窗口更新后复核重叠，避免在同窗口重发。
- [V] DSH 只读核验 `hub-34-mx2o1xap`，`dsh-opencode-go/deepseek-v4.1-flash`，`done`，输入 17,270 / 输出 5,338 tokens。复核了台账、IS/OS 唯一变量和 `resume` 的限制。

## 2026-11-30 11:18 CST · 停止旧 RA 守护并实际切换到 SA

- [V] 上轮只切换了 Codex 巡检。广州独立 `worldquant-v2-deu-ra.service` 仍在从 EUR RA 队列发单，SA 巡检的 USA 试点在等这批 RA 收口。
- [V] 广州 systemd 在 11:09:30 停止 RA 守护，回读 `inactive / MainPID=0 / disabled`。停机快照有 72 条当日 QUICK 尚未发、16 条记为已发。BRAIN 回读该时间窗出现 8 条 EUR QUICK，另 8 条暂未核实。保留原 RA 台账，证据存 `data/sa_own_runs/ra_shutdown_20261130_review.json` 和 `ra_shutdown_20261130_final_alphas.json`。
- [V] 11:18 使用已预查的 16 条早起算组件发出 `SA-USA-OWN-EARLYOS-PILOT` 的两条 USA/TOP3000 D1 `SUPER`，等权，仅比较 IS/OS 激活。每 35 分钟的路线⑤巡检已回读为 `ACTIVE`，提示词接续实跑批次。
- [V] DSH `hub-35-mx2ovubm`，`dsh-opencode-go/deepseek-v4.1-flash`，`done`，输入 2,968 / 输出 3,511 tokens。独立复核了 USA 试点的 D1、组件范围和唯一变量。
- [V] USA 两条于 11:20 完成，2/2、0 未观测。BRAIN 回读 IS `N1Kb63pL` 与 OS `YPlvmYLR`，均为 `SUPER / USA / TOP3000 / D1 / FULL`。两条 Sharpe 1.24、Fitness 0.84、Margin 21.33 bp、换手 5.31%。平台终检均有 Sharpe、Fitness、子股票池 Sharpe（−0.32）和 IS Ladder 失败，另有说明长度失败和相关性待定。IS 与 OS 的汇总指标完全相同，后续先核年度收益差异。无达标标签。证据为 `data/sa_own_runs/SA-USA-OWN-EARLYOS-PILOT-evidence.json`。

## 2026-11-30 11:27 CST · 35 分钟巡检，USA 实际收益覆盖核验

- [V] BRAIN 与独立台账的本纽约日（2026-11-29）4 条已完成 SA 一一相符，均为 D1 SUPER FULL，均已记入上轮路线日志。相对 09:17 定时基点新增完成 4 条，本轮再发 0 条。复用 USA 试点 2 条，达标 0、在途 0、4 条相关性待回、新增未观测 0、历史已对账未观测 1，新增 SA_Useful 0，PATCH 与 submit 均为 0。
- [V] USA/TOP3000 的 IS `N1Kb63pL` 与 OS `YPlvmYLR` 仅改 `componentActivation`，指纹分别为 `sa:242ecec82b053f0853594638375ec3349698018c24ee3f9d174b0b6c7b7d8f7f`、`sa:13a8d1f578dcb0d3630612b21295af10c5ce0b430305c9f93c4dec310f266f8b`。BRAIN 实际组腿相同，均为 16 条 ACTIVE、自有、D1 Regular，OS 起算均为 2023-01-21。两条 PnL、Daily PnL 的 2,494 行和 Yearly Stats 的 10 行逐行相同。仅 2023-01-24 至 2023-12-29 的 236 个交易日有非零 Daily PnL，2023 年度 Sharpe 1.18、Fitness 0.76。
- [V] USA 两条汇总均为 Sharpe 1.24、Fitness 0.84、Margin 21.33 bp、换手 5.31%。官方 `/check` 各有 6 FAIL、6 PASS、2 PENDING、1 WARNING。Sharpe 1.24/1.58、Fitness 0.84/1.00、子股票池 Sharpe −0.32/0.54、IS Ladder 0/1.58，另有两项说明长度 FAIL、SC/PC PENDING。台账内嵌检查是结果快照，终检取候选自身的官方 `/check` 回执。
- [V][C] USA 16 条组件与回测窗口有约一年的重叠，`own && (os_start_date < '2022-01-03')` 在 USA D1 预查 0 腿。持有当前基线，暂缓换中性化、Selection limit 或组合权重，等平台回测尾日或组件起算覆盖变化后再核两年 Ladder。EUR/TOP2500 仍为 21 腿，全部从 2024-01-01 开始，超过 SA 的 2023-12-31 回测尾日。EUR IS `legWJPE2` 为 Sharpe 3.73、Fitness 3.24、Margin 18.60 bp、换手 10.12%，两项说明长度 FAIL、SC/PC PENDING；OS `0mGpn2xv` 无有效收益，Sharpe/换手/BookSize 均为 0，Fitness 缺值。仅监测 EUR 覆盖变化。
- [V] 纽约当日 BRAIN 共享回测活动为 201，全账户已建 SUPER 4 条，与 SA 台账一致，SA 上限 400。当日最近已知共享额度响应为北京时间 11:09:18 的 4,809/5,000；现时 4,799 是按平台活动折算的名义余量。
- [V][U] 广州 RA 服务回读 `inactive / disabled / MainPID=0`。平台在停机核对窗出现 16 条 EUR/TOP2500 D1 QUICK，包含此前已知的 8 条及另外 8 个 ID。另 8 条创建于 11:09:02，早于停机快照里 16 条 SUBMITTED 的最早提交时间 11:09:06。自动审批拒绝本轮广州远端 SQLite 读取，后 8 个 ID 与余下 8 个停机台账任务的逐条对应未证实。72 条排队和历史台账保留。
- [V] DSH Hub / flash / high 绑定和工具调用探测通过。只读 Job `hub-36-mx2pdxoq`，会话 `session-224df12c-bc76-4ba2-ac18-832ab0998655`，`dsh-opencode-go/deepseek-v4.1-flash`，`done`，输入 27,528、输出 9,925、推理 0 tokens，11 次工具调用。主 Agent 对照平台组腿、PnL 和官方检查补齐本地快照缺项。证据在 `data/sa_own_runs/sa_review_20261130T032352Z_platform.json`、`sa_review_20261130T032503Z_coverage.json`、`sa_review_20261130T032503Z_summary.json`。


## 2026-11-30 12:04 CST · 35 分钟巡检，核实停机前 RA 批次

- [V] 纽约平台日 2026-11-29，BRAIN 与独立台账均为 4 条已完成 D1 SUPER FULL。新增完成 0、达标 0、在途 0、相关性待回 4、新增未观测 0、历史已单次对账未观测 1、SA_Useful 0。共享活动 201，其中 SUPER 4/400，共享名义余量 4,799。最近已知共享响应头北京时间 11:09:18 余 4,809/5,000。回测、PATCH、submit 均为 0。
- [V] USA/TOP3000 复用等权试点 N1Kb63pL（IS）及 YPlvmYLR（OS），唯一变量是激活设置。实际同组 16 条自有 D1 组件均从 2023-01-21 起进入 OS。Sharpe 1.24、Fitness 0.84、Margin 21.33 bp、换手 5.31%。今天两条官方均为 6 FAIL、2 PENDING，其中子股票池 Sharpe −0.32/0.54，两年 Ladder 0/1.58。已存两组 PnL 等值，非零收益仅覆盖 2023-01-24 至 12-29 的 236 个交易日。2022-01-03 前起算组件仍为 0，暂缓变更 Selection、limit、中性化或 Combo。
- [V] EUR/TOP2500 观察基线 legWJPE2（IS）及 0mGpn2xv（OS）。IS Sharpe 3.73、Fitness 3.24、Margin 18.60 bp、换手 10.12%；OS Sharpe、Margin、换手均 0，Fitness 缺值。21 条实际组件均从 2024-01-01 起 OS，回测止于 2023-12-31，没有交集。IS 两项描述仍 FAIL，SC/PC 待回。
- [V][U] 广州旧 RA 守护仍为 inactive / disabled / MainPID=0。停机窗 16 条平台结果逐式逐设置归属。较早 8 条是停机前已完成的 RA-R1-20261130-EUR-021-MODEL25；后 8 条是 RA-R1-20261130-EUR-023-MODEL25。停机快照最早发单之后仅查到后 8 条。停机时记录已发 16 条，另 8 条仍未核到平台结果，72 条排队保留。
- [V] DSH Hub / flash / high 绑定、探测和实际派发通过。hub-37-mx2qmhd4（session-1a8f154b-f6b0-4b91-85ff-7bc5c9e20416），dsh-opencode-go/deepseek-v4.1-flash，done，输入 37,786、输出 12,396、推理 0 tokens，15 次工具调用。证据 data/sa_own_runs/sa_review_20261130T040419Z_summary.json。


## 2026-11-30 12:38 CST · 路线⑤ SA 巡检，USA 首次回传数值相关性

- [V] 纽约平台日 2026-11-29，台账和 BRAIN 同为 4 条已完成 D1 SUPER FULL。新增完成 0、达标 0、在途 0、待对账 0、官方 SC/PC 待回 4、新增未观测 0、历史已单次对账未观测 1、SA_Useful 0。BRAIN 当日共享活动 201、SUPER 4/400。按活动折算共享余量 4,799，最近已知额度头为北京时间 11:09:18 的 4,809/5,000。本轮回测、PATCH、submit 均为 0。
- [V] USA/TOP3000 复用等权 IS `N1Kb63pL` 与 OS `YPlvmYLR`。两条指纹与原台账一致，仅变 `componentActivation`。均为同组 16 条自有 D1 组件，Sharpe 1.24、Fitness 0.84、Margin 21.33 bp、换手 5.31%。IS 原始 PC 首次回传 0.7824、SC 0.3510。其余三条的两个相关性端点均为 HTTP 200 空体。数值回传后复查官方 `/check`，四条 SC/PC 仍均为 PENDING。USA 每条 6 FAIL，包括子股票池 Sharpe −0.32/0.54 和两年 Ladder 0/1.58。
- [V][C] USA 全部 16 腿从 2023-01-21 起 OS，2022-01-03 前起算的 D1 own 组件仍为 0。已保存的两条 Daily PnL 共 2,494 行相同，2023-01-24 至 12-29 仅 236 个非零交易日。年度表 10 行均标 IS，SA 顶层 `os` 为空，现有输出只证实组腿窗口重叠及相同收益序列。继续观察两年覆盖或回测末日，暂缓 Selection、limit、中性化及 Combo 变体。
- [V][C] EUR/TOP2500 的 21 条实际腿均从 2024-01-01 起 OS，SA 止于 2023-12-31。IS `legWJPE2` 的 Sharpe 3.73、Fitness 3.24、Margin 18.60 bp、换手 10.12%，官方两项说明长度 FAIL。OS `0mGpn2xv` Sharpe、Margin、换手均为 0，Fitness 缺值，官方 5 FAIL、3 ERROR。继续监测窗口重叠。
- [V][U] 广州旧 RA 守护回读 inactive / disabled / MainPID=0。停机快照记已发 16 条，平台在最早发单时间以后仍只有 8 个结果，与 `RA-R1-20261130-EUR-023-MODEL25` 逐式逐设置一致。余下 8 条提交结果待证，72 条历史排队留存。
- [V] DSH Hub / flash / high 绑定、探测和实际派单通过。只读 Job `hub-38-mx2rvqky`，会话 `session-cfbdd8e9-8a2e-4624-8ec4-a2b8ad205424`，`dsh-opencode-go/deepseek-v4.1-flash`，done，输入 54,898、输出 17,307、推理 0 tokens、28 次工具调用。证据 `data/sa_own_runs/sa_review_20261130T043728Z_summary.json` 及其引用的原始响应。

## 2026-11-30 13:13 CST · 路线⑤ SA 巡检，纽约平台日切换

- [V] 纽约日期已切到 2026-11-30。BRAIN 当日活动无回测记录，平台与台账均观察到 0/400 条当日 SA。11-29 收盘观察到共享活动 201、SUPER 4 条，新日共享额度响应头未回。历史 4 条 D1 SUPER FULL 与 BRAIN ID 一致，5 条台账指纹均重算一致。新增完成 0、达标 0、在途 0、待对账 0、待检查 4、新增未观测 0、历史已单次对账未观测 1、SA_Useful 0。回测、PATCH、submit 各 0。
- [V] USA/TOP3000 的 `N1Kb63pL`（IS）和 `YPlvmYLR`（OS）复用 `SA-USA-OWN-EARLYOS-PILOT`，唯一变量是 `componentActivation`。两条均为 16 条相同自有 D1 腿、OS 起算 2023-01-21，Sharpe 1.24、Fitness 0.84、Margin 21.33 bp、换手 5.31%。官方各 6 FAIL、2 PENDING，子股票池 Sharpe −0.32/0.54、IS Ladder 0/1.58。此前保存的等值 PnL 只有 236 个非零交易日。BRAIN 预查早于 2022-01-03 的腿 0，本轮无证据支持发单。
- [V] EUR/TOP2500 的 `legWJPE2`（IS）和 `0mGpn2xv`（OS）实际组腿相同，21 条均于 2024-01-01 进入 OS，SA 回测截至 2023-12-31；预查截止前 OS 腿为 0。IS 的 Sharpe 3.73、Fitness 3.24、Margin 18.60 bp、换手 10.12%，两项说明长度 FAIL。OS 的 Sharpe、Margin、换手均为 0，Fitness 缺值，官方 5 FAIL、3 ERROR、3 PENDING。
- [V] 4 条的原始 SC/PC 此轮均为 HTTP 200 空体，官方均维持 PENDING。保留 12:38 巡检中 `N1Kb63pL` 的 PC 0.7824、SC 0.3510 历史回执。下一轮继续核 USA 两年覆盖、EUR 窗口重叠和官方检查变化。
- [V][U] 广州旧 RA 守护 `inactive / disabled / MainPID=0`。停机前记录已发 16 条，BRAIN 复核仍为 `RA-R1-20261130-EUR-023-MODEL25` 已核 8 个 ID，余 8 条未核到结果。72 条排队记录留存。
- [V] DSH Hub / flash / high 绑定、工具调用探测和真实派发通过。只读 Job `hub-39-mx2t4ksq`（`session-8977d0e3-9eec-4a93-bbb2-a04ada4493f3`），`dsh-opencode-go/deepseek-v4.1-flash`，`done`，输入 11,732、输出 8,959、推理 0 tokens，3 次工具调用。主 Agent 用 WAL 可见的只读台账重算指纹，并对照 BRAIN。证据 `data/sa_own_runs/sa_review_20261130T051253Z_summary.json` 及引用的原始回执。

## 2026-11-30 13:17–13:21 CST · legWJPE2 单独优化

- [V] 只运行母版 `legWJPE2` 派生的 EUR/TOP2500 D1 FULL。批次 `SA-EUR-legWJPE2-20261130-N1`，3/3 完成，0 失败、0 未观测。平台逐条核对 `own`、等权与完整设置，唯一变量为组合层中性化。纽约平台日 2026-11-30，本批发出前 SA 在途 0、已完成 0。35 分钟巡检已限定此母版及派生候选。
- [V] 母版 SUBINDUSTRY，Sharpe 3.73、Fitness 3.24、Margin 18.60 bp、换手 10.12%，子股票池 Sharpe 2.17/1.94，IS Ladder 4.16/2.02。
- [有效][V] COUNTRY `blxQbPqN` 为本批优先等候终检候选，Sharpe 4.16、Fitness 3.77、Margin 21.00 bp、换手 9.79%，回撤 3.12%→2.93%。子股票池 2.28/2.16，门槛余量从 0.23 缩至 0.12，IS Ladder 4.15/2.02。INDUSTRY `blxQbPbm` 的 Sharpe 3.83、Fitness 3.42、Margin 20.35 bp、换手 9.80%，子股票池 2.18/1.99，余量 0.19，保留作对照。
- [无效][V] STATISTICAL `legWv7E7` 的 Sharpe 4.38、IS Ladder 4.29/2.02，子股票池 2.21/2.28 FAIL，Margin 10.44 bp，Fitness 3.16，换手 14.37%。该中性化单轴未改善本轮综合交付条件。
- [V][U] 三条官方 SC/PC 均 PENDING，原始相关性 HTTP 200 空体，Selection/Combo 两段说明均 0/100 字符。现有 21 条 EUR 自有组件从 2024-01-01 起 OS，回测止于 2023-12-31。样本外未覆盖，`SA_Useful` 0。原始证据存 `data/sa_own_runs/SA-EUR-legWJPE2-20261130-N1-evidence.json`。
- [V] DSH 只读 `hub-40-mx2tf72b`，`dsh-opencode-go/deepseek-v4.1-flash`，done，输入 24,157 / 输出 26,911 tokens。复核母版设置、原始检查及 OS 覆盖。

## 2026-11-30 13:24–13:33 CST · legWJPE2 续优化与王哥流程归因

- [V] 两轮合计新增 4 条 EUR/TOP2500 D1 SUPER FULL，4/4 完成、0 回测错误、0 未观测。先以 COUNTRY、等权、21 腿的 `blxQbPqN` 为对照，只变 `decay=2/5/10`。再以 `decay=10` 的 `ZYXEAx18` 为对照，只变 Selection。BRAIN 回读设置、表达式和组腿全部与各轮设计一致。
- [有效][V] `GrQGO6No` / `rK02eLna` / `ZYXEAx18` 分别为 decay 2/5/10。Sharpe 4.07/3.88/3.71，Fitness 3.65/3.40/3.17，Margin 24.41/29.53/34.17 bp，换手 8.24%/6.49%/5.34%。相比 decay 0，decay 10 换手 9.79%→5.34%、收益 10.28%→9.13%、Margin 21.00→34.17 bp。10/10 年 Margin 上升，9/10 年 PnL 下降，2579 日组合 PnL 相关 0.9752。平滑带来的实证收益是每单位交易额效率，代价是总体 Sharpe、Fitness、收益下降。
- [V] 按王哥 [Selection v2.5](https://support.worldquantbrain.com/hc/zh-cn/community/posts/35576207047447) 的关键假设前移、[高质量组腿筛选](https://support.worldquantbrain.com/hc/zh-cn/community/posts/32034293019671) 的分层方法和[鲁棒性检验](https://support.worldquantbrain.com/hc/zh-cn/community/posts/31183763704727) 的单项扰动。实际 21 腿中 12 条使用 `cashflow_op`，其中 7 条同时用 `accounts_payable_notes`。按匹配的 2,578 个 IS 交易日计算，缓存覆盖 20/21 条。7 条组内 21 对日 PnL 相关中位数 0.460，和其余可用组腿交叉 91 对的中位数 0.085。它说明本窗现金流及应付款结构的重叠，组件缓存与整条 SA 的官方 SC/PC 各自记录。
- [有效][V] 先提出只去同时使用两字段的 7 腿可缓解结构重复，仍保留其余 14 腿；BRAIN 预查与实际成员完全一致。只变 Selection 的 `pwWNvwMv` 相对 `ZYXEAx18`，Sharpe 3.71→3.97、Fitness 3.17→3.70、Margin 34.17→36.69 bp、收益 9.13%→10.84%、换手 5.34%→5.91%。逐年净 PnL 9/10 年提高，Sharpe 和 Margin 各 8/10 年提高。子股票池 2.19/2.06 PASS，余量由 0.11 至 0.13。代价为回撤 3.34%→3.63%、IS Ladder 4.01→3.91（门槛 2.02，仍 PASS）。
- [V][U] COUNTRY 相对原始 SUBINDUSTRY 按同一组腿比较，8/10 年 Sharpe 提升，2021–22 贡献约 76% 的净 IS PnL 增量。当前 `pwWNvwMv` 为 IS Margin 首选，`blxQbPqN` 保留作收益曲线与敏感性对照。官方 SC/PC 仍 PENDING，两段说明长度未通过；14 条腿的 OS 起算均为 2024-01-01，SA 回测止于 2023-12-31，暂无 `SA_Useful`。
- [V] DSH 只读 `hub-41-mx2tqthk`，`dsh-opencode-go/deepseek-v4.1-flash`，done，输入 14,691 / 输出 8,310 tokens。原始证据位于 `data/sa_own_runs/` 下本轮 D1/A1 的 evidence、annual 和 cached-is-leg-pnl 文件。


## 2026-11-30 13:47 CST · 路线⑤巡检，pwWNvwMv 首次返回 SC

- [V] 纽约平台日 2026-11-30。相对上一轮巡检新增核验 7 条已完成，N1/D1/A1 分别 3/3、3/3、1/1，BRAIN 与 SA 台账 ID 完全一致，当日共享活动 7、SA 7/400，共享名义余量 4,993。EUR 本线累计完成 9，8 条 IS 待终检，1 条历史 OS 基线无有效覆盖。达标、在途、待对账、新增未观测、打标各 0。历史单次对账未观测 1 条。本轮回测、PATCH、submit 各 0。
- [V] 核验 EUR/TOP2500 D1 SUPER FULL 的全部实际设置、组腿及指纹。N1 只改中性化，COUNTRY `blxQbPqN` 的 Sharpe 4.16、Fitness 3.77、Margin 21.00 bp、换手 9.79%、21 腿，子池 2.28/2.16、Ladder 4.15/2.02。STATISTICAL `legWv7E7` 的子池 2.21/2.28 FAIL。D1 只改 decay；A1 `pwWNvwMv` 相对 `ZYXEAx18` 只改 Selection，减至 14 腿，Sharpe 3.71→3.97、Fitness 3.17→3.70、Margin 34.17→36.69 bp、换手 5.34%→5.91%，子池余量 0.11→0.13，Ladder 4.01→3.91，门槛 2.02，均通过。相对原母版 `legWJPE2`，Margin 18.60→36.69 bp，子池余量 0.23→0.13。
- [V][U] `pwWNvwMv` 原始自相关端点首次回传 SC 0.6000，PC 仍为 HTTP 200 空体。官方原始检查先报 SC/PC PENDING，两段说明长度均为 0/100、FAIL，随后复查官方检查为 HTTP 200 空体并带 Retry-After。其他本线 SA 的两个相关性端点均为空体。标签未变。
- [V][C] 实际 21/14 腿均于 2024-01-01 进入 OS，SA 均截至 2023-12-31。BRAIN 当前账户 EUR D1 ACTIVE Regular 有 22 条，新增 `A1Gn8ELY` 同日进入 OS。Selection 的 region 查询返回 USA 腿，覆盖判断以实际组腿及逐条验证地区的账户列表为准。保留 `pwWNvwMv` 作为 IS Margin 首选、`blxQbPqN` 作对照。下一轮先看官方 SC/PC 与 OS 重叠，再决定是否继续单轴试验。
- [V] DSH Hub / flash / high 只读核验 `hub-42-mx2udq9m`，`dsh-opencode-go/deepseek-v4.1-flash`，done，输入 42,678、输出 22,889、推理 0 tokens、14 次工具调用。证据 `data/sa_own_runs/sa_review_20261130T054754Z_eur_summary.json` 及引用回执。

## 2026-11-30 13:43 起 · legWJPE2 提交准备与 PC 专项

- [V] BRAIN 为 `pwWNvwMv` 写入名称 `EUR D1 Own Cash Flow Diversification`，Selection/Combo 英文描述 226/249 字符，HTTP 200 且回读一致。表达式、模拟设置和标签经读取核对。后续官方检查的两项描述长度失败消失。
- [V] 原始相关性端点回传 SC 0.6000、PC 0.7199，MCP 独立聚合确认 PC 超 0.70 门槛。PC 直方图在 0.70–0.80 有 2 个生产 Alpha，0.80 以上为 0。BRAIN `/check` 其余数值硬项已过，当时 SC ERROR、PC PENDING，保存两套证据。历史空体轮询不覆盖该正式数值。
- [V] BRAIN EUR 自有 D1 组腿在试验前新增 `A1Gn8ELY`，其 OS 起始仍是 2024-01-01。原预查发现成员变化后退出。后续使用可验证的唯一字段 `equity_total_reported` 固定原始 14 腿，再分别移除实际 SC 前两名之一或两名，重做预查得到严格匹配的 13/12 腿。只变 Selection，其他设置继续使用现有 COUNTRY、等权、decay 10。批次 `SA-EUR-legWJPE2-20261130-PC1`。
- [V][U] BRAIN 当前 EUR D1 中 SA 回测截止前可启动 OS 的组件数仍为 0；原生 `OPTIONS /simulations` 未列 `startDate/endDate` 可设项。现有 35 分钟巡检已补充按 `Retry-After` 轮询和优先跟进提交候选的口径。
- [V] DSH 只读任务 `hub-43-mx2ufz29`（`dsh-opencode-go/deepseek-v4.1-flash`，done，输入 58,545 / 输出 17,634 tokens）确认两段描述回读、OS 覆盖情况及空体轮询约束。主控保留更晚的实际 SC/PC 和终检证据。
- [V] PC1 两条已完成，未观测 0，模拟轮询出现 ProxyError/SSLError 后各做一次只读对账得到结果。平台回读组腿、组合、设置与预查均一致。13 腿 `wpNaNWe2` Sharpe 4.09、Fitness 3.87、Margin 35.54 bp，12 腿 `QPWGWRZ5` Sharpe 4.10、Fitness 3.92、Margin 34.89 bp。两条核心数值检查均无 FAIL。
- [V][U] `wpNaNWe2` 已补齐名称和 Selection/Combo 说明（249/260 字符，写后回读），原始 SC 从母版 0.6000 降到 0.5523。14:01 首轮结束时，BRAIN 两条 PC 及 12 腿版 SC 仍返回计算中，13 腿版官方 `/check` 仍为 200 空体和 Retry-After。35 分钟巡检已优先接续这两个真实 ID。PC1 原始证据为 `data/sa_own_runs/SA-EUR-legWJPE2-20261130-PC1-20261130T060132Z-evidence.json`。
- [V] 13 腿 `wpNaNWe2` 的原始 PC 回传 0.7109，距 BRAIN 0.70 门槛 0.0109；比原候选低 0.0090。0.70–0.80 仍 2 个生产 Alpha。官方同次 `/check` 其余核心项通过，相关性暂为 SC ERROR、PC PENDING。保存 `wpNaNWe2-20261130T060224Z-pc1-priority.json`，保留原始 SC、PC 与官方综合状态。
- [V] 单项 PC2 从 12 腿 `QPWGWRZ5` 只再去掉使用 `depre_amort` 的 `A1GOeX7R`，预查、平台回读都确认为 11 腿，组合和设置相同。新候选 `2rGpXxkx`，Sharpe 4.13、Fitness 3.98、Margin 33.98 bp、换手 6.82%，子股票池 2.29/2.15、IS Ladder 4.04/2.02，核心数值检查全过。证据 `SA-EUR-legWJPE2-20261130-PC2-20261130T060935Z-evidence.json`。
- [V] 已写回并回读 12 腿 `QPWGWRZ5` 的名称及英文说明（237/251 字符），其他属性按读取核对。每 35 分钟巡检优先接续 12 和 11 腿候选的原始相关性与官方终检。
- [有效][V] 12 腿 `QPWGWRZ5` 原始端点回传 SC 0.5241、PC 0.6961，均低于 0.70，MCP 综合预检 `all_passed=true`。相对 14 腿 PC 下降 0.0238。应用页面与 API 均回读已保存的名称及两段说明。Sharpe 4.10、Fitness 3.92、Margin 34.89 bp、换手 6.55%、子股票池 2.28/2.13、IS Ladder 4.01/2.02。
- [V][U] 用 Chrome BRAIN 页面点击独立 Check Submission，先获得 10 PASS、2 WARNING、1 ERROR、1 PENDING。分别刷新相关性后页面显示 SC 0.5241 和 PC 0.6961。重载并复查，仍显示 Cannot submit Alpha: 1 tests failed，Submit Alpha 禁用。具体错误 Self-correlation check error，生产相关性检查仍 PENDING。14:15 API 回查吻合（SC ERROR、PC PENDING、额度 PASS）。已找到双相关性数值达线的候选，平台正式放行仍待核实。
- [V][U] 11 腿 `2rGpXxkx` 原始 SC 0.5246，PC 继续返回 Retry-After，留作备选。两条新候选的现有证据未确认可提交，未加 `SA_Useful`。优先核官方提交检查是否同步，保持 35 分钟巡检。原始相关性与 UI 检查后的 API 整体回执见 `data/sa_own_runs/legWJPE2-current-readiness-20261130T061050Z.json` 与 `legWJPE2-20261130T061548Z-after-ui-check.json`。
