---
name: wq-alpha-campaign
description: 编排 WorldQuant BRAIN D1 Alpha 整轮作战：库存扫查、盲区审计与发散自检、发散骨架设计、分波 FULL 回测、SC 与两两 .diff() 相关筛选、独占 PC 核验、打标与收尾磨刀。Use when starting or continuing a multi-wave Alpha campaign, deciding the next wave after results return, triaging PC/SC/Margin/sub-universe/robustness failures, or closing a session into the optimization ledger and a case card.
---

# WorldQuant Alpha Campaign

## 定位与边界

- 本 Skill 只回答「这一轮怎么打」：顺序、分流、停止条件、收尾。它不持有经验真相源，也不定义平台硬约束。
- 经验是否适用、证据多强、反例是什么 → 调用 `worldquant-experience-reuse` 的 `consult`；只有用户明确要求「刷新/整理经验」时才用 `refresh`。入口：`.agents/skills/worldquant-experience-reuse/SKILL.md`。
- cnhkmcp 4.3.18 的 A/B/C 映射、版本锁定与排除项 → `references/external-cnhkmcp.md`。只引用其 A 类流程骨架与 B 类已审规则；C 类内容与项目禁用语法不引入。
- 平台硬约束与交付门槛 → `AGENTS.md`（D1、算子白名单、类别上限、独占互斥、提交权限、自动打标规则）。本 Skill 不复制，只引用。
- 会过时的状态一律去文件读取，不写进本 Skill：
  - 库存与候选清单：`docs/整理与研究/workflow/SUBMITTABLE_ALPHA_INVENTORY.md`
  - 运行配置、并发槽、PC 窗口与调度：`goal/run_config.json`
  - 主题窗口、倍率与排除数据集：`docs/整理与研究/workflow/D1_THEME_PRIORITY_CALENDAR.md`
  - 历史有效/无效归因：`docs/agents/OPTIMIZATION_LEDGER.json`
  - 经验库导航与反例：`docs/整理与研究/因子研究经验/README.md`、`docs/整理与研究/因子研究经验/成败经验与反例库.md`
- 平台写操作（回测、PATCH、提交、服务停启）以当轮用户授权为准；旧会话授权不继承，默认只读。
- **只读安全**：默认只读——不提交、不触碰 OS（已提交/生产池）、不写平台标签；**严禁读取/打印 `Password/`** 或凭证配置；日志与回执脱敏。
- **时段硬边界**：PC 查询避开 `13:00–15:59 CST`；提交与批 `/check` 仅 `20:00–12:45 CST`（细节以当轮 `goal/run_config.json` 与 `AGENTS.md` 为准，旧会话豁免不继承）。
- **算子口径**：只禁 `+`、`*`、`add`、`multiply`、`trade_when`；`/`（`divide`）**不是**禁用算子，方向反转用 `reverse`，不因误禁砍掉合法候选。
- **CHN 永久排除**：不回测、不核对阈值、不计入候选（见 `references/checklist-and-branches.md`）。

## 决策点与 consult/refresh 调用

| 决策点 | 模式 | 带着什么问题去查 | 结果用途 |
|---|---|---|---|
| 库存扫查前 | consult | 目标 Region/Universe/Dataset/字段族的历史有效方向、适用边界、反例 | 排序候选、剔除高拥挤死簇、写入盲区表 |
| 盲区审计与骨架设计前 | consult | 拟试算子、换层、中性化、分布塑形、融合骨架是否已有失败或冲突证据 | 避免重踩；把未验证项标为「待复验」而非「已否决」 |
| 波次结果分流前 | consult | 具体失败项（PC、SC、子区、稳健、阶梯、Fitness、Margin）的既往处置与代价 | 选单轴动作；决定止损或救援 |
| 打标与收尾前 | consult | 本轮新观察是否与既有规则冲突、适用范围与证据等级 | 写 EFF/INEFF；决定是否提案 |
| 用户明确说刷新/整理/二次启动经验 | refresh | 按 `.agents/skills/worldquant-experience-reuse/references/incremental-refresh-sop.md` 执行 6 步增量闭环 | 增量更新通用规则、7 大分类专题与双账本（冲突才定向重开回查），不直接覆盖冲突规则 |

`consult` 只读、不扫历史、不写文件。坐标未知时保留显式未知，不替用户补假设。

## 核心作战 SOP（每轮必用）

### 先减后加 SOP（R1→R4，单因子 4 轮制）

先做减法找真信号，再做精准加法。**严格 A/B 单轴对照**：固定母本，一次只改一轴；合并变体必须拆解归因；同族邻近变体只算 1 次独立证据。

| 轮 | 主题 | 动作要点 |
|---|---|---|
| R1 | 减法剥离（冗余/中性化/decay） | 剥离保序冗余（如 `quantile` 内的 `rank`/`zscore`/单调 `signed_power`）、过强嵌套与过度平滑；中性化与 decay 在本轮做减法扫频；逐项确认哪层真正贡献指标 |
| R2 | 非线性/平滑 | 在精简母本上加 `signed_power`、`quantile(gaussian)`、`tail`、`hump`、`ts_decay_linear`；换手控制只包在有界信号外层（`quantile(gaussian)`/`tail`/`signed_power`） |
| R3 | 换腿/残差 | 换字段腿、换中性化、换层（SW-01..SW-10）、`vector_neut`/`subtract` 残差化；单轴替换并留母本对照 |
| R4 | 组合冲刺 | 只在 R1–R3 留下稳定强腿后做严格 ≤2 类融合（`min`/`max`/`divide`/`subtract`/`vector_neut`）；禁用 `+`、`*`、`add`、`multiply`、`trade_when` |

- 轮次纪律：每轮不超过 3 个方向 × 6–8 个变体，记录 `R1/4`…`R4/4`；**满 4 轮或连续两轮无改善即止损**。
- SC 前置：算完 SC 立即回写 name/tag，SC 降不下来直接放弃，避免重复计算。

### 三档分层与优先级

| 档位 | 入档条件 | 首选动作 | 止损/退出 |
|---|---|---|---|
| `PC_RESCUE` | 0-FAIL 且 SC 合格；PC 临界（如 0.70 ≤ max ≤ 0.78 且 ge70 小）或高收益近线 | 先减后加 R1→R2：`signed_power` 提幂、`quantile(gaussian)`、换中性化、SW-02 换层；再 R3 换腿/残差 | `ge70` 大或 max>0.80；或 R1→R2 两轮无改善 |
| `1-FAIL` | 仅 1 项 check 失败且其余指标有余量 | 走下方 1-FIX 单轴菜单，每因子只改 1 个杠杆 | 换 2 个杠杆仍失败或触发新失败 |
| `0-FAIL` 提质 | 0-FAIL 且 0-BLOCK_WARN（阻塞 Warning 视同 FAIL） | 向 Double-2/高 Margin/未点亮金字塔/更低相关提质，仍走先减后加 | 提质导致 0-FAIL 丢失则回退母本 |

- 优先级：**高收益近线**（高 Margin、仅差一项）与**未点亮金字塔**（**铁律：未点亮塔 = 当前已提交数量 `< 3`，即 `0 / 1 / 2` 条均不算点亮，仅 `>= 3` 条才算点亮**；按平台 `/users/self/activities/pyramid-alphas` 实时读取，优先冲刺 `2/3` 仅差 1 条点亮与高倍率 `1/3`、`0/3` 塔格，不写死名单）优先分配精修轮次与预算。
- **各地区双档 Margin 纪律**（SSOT 见 `AGENTS.md` 与 `goal/run_config.json` 的 `regional_margin_two_tier_policy`，**不阻断自动化回测**）：优化与交付排序优先追求各地区常规主力 Margin（`USA>=10bp`、`EUR>=12bp`、`GLB/GBR/DEU/HKG/JPN/KOR/TWN>=12–15bp`、`ASI/IND>=15bp` 且 `IND` 控低换手，换手优先 `5%–20%`），并按本地已验单轴杠杆（`signed_power(quantile(gaussian))`、有界外层 `ts_target_tvr_decay/hump`、`tail`、非 ASI 温和 `hump`、`FAST/COUNTRY`、粗网格 `decay`）提 Margin；但凡 `FULL 0-FAIL + SC<=0.60 + PC<0.70` 命中未点亮塔而 Margin 低于成本底线（`USA 6bp / EUR·GLB·GBR·小国 10bp / ASI 12bp / IND 15bp`）者**一律保留不弃**，标明 `LOW_MARGIN_TOWER_ONLY` 作点塔专用并可视预算做单轴提 Margin 精修。
- **硬门槛门禁纪律**：硬门槛（Sharpe/Fitness/TVR/Sub-universe/2Y/SC/PC）只作分档门禁而非加权评分项；新字段/新结构探针必须内置 1 条阳性对照（阳性对照正常时零通过才判假设弱）；小样本停跑仅作临时降级，停用须绑定精确作用域（Region/Universe/Delay/Field/Method）。
- **ASI 三项独立稳健检查**：Robust Sharpe、Robust Returns 与 Japan Sub-market Sharpe 须按具体失败项分流，不得笼统归为 Robust 失败。
- FULL 0-FAIL 是终检口径；QUICK 在严格同参时可作无偏预筛，不得当交付依据；近线门槛一律用平台原始浮点精度判定。

### 1-FIX 单轴精准抢救菜单（仅差 1 项检查）

每因子只改一个杠杆，保留母本对照；一次未过即记录，不叠加多轴：

1. **adv20 门控**：用 `if_else`/`bucket`/`densify` 对低流动性段做门控（不用乘性/加性运算）。
2. **换 universe**：先单测池作用；不盲目换池（`O0MKo82R` 迁 TOP2000 加幂次反失败）。
3. **换中性化**：STATISTICAL/RAM/FAST/COUNTRY/SUBINDUSTRY 单轴切换。
4. **ATOM→RA**：单集拼第 2 类转多集 RA（≤2 类），先按当前平台文档复核 ATOM/RA 检查项不对称。
5. **换层**：SW-01..SW-10 单次换位。

### 执行纪律：15 分钟巡检与 JobOS 优先

- 每 15 分钟巡检一次：汇总各批状态、完成/失败/在途数、耗时与预算余量；**批次完成即自动汇总落盘**，不等整波。
- 异常（超时/429/5xx/OOM）一律回到正常分流逻辑：只读回查、按预算跳过或拆小批，不临场盲目重发。
- **执行优先走 JobOS**（作业提交、轮询、窗口让位、账实对账）；JobOS 不可用或用户另行指示时才退回直接调用，并记录任务 ID 与结果映射。

## 整轮作战流程

### Step 0 · 开工边界与现场确认

- 输入：`AGENTS.md`、`goal/run_config.json`、`D1_THEME_PRIORITY_CALENDAR.md`、`SUBMITTABLE_ALPHA_INVENTORY.md`、当轮用户目标。
- 动作：确认可跑地区/池/阶段（Stage 1–2 与 Stage 3–4 的差异）、用户排除项、当轮授权范围；确认并发槽与在途模拟；记录后台服务开工前状态；确认时段窗口与只读边界（不读 `Password/`、PC 避开 `13:00–15:59 CST`）。
- 产出：本轮范围卡（Region/Universe/目标席位/限制/授权清单）。
- 停止条件：范围卡里每个坐标都能在 SSOT 文件中找到依据；授权边界写清「可回测 / 可 PATCH / 可提交 / 可停启服务」。
- consult：不调用。

### Step 1 · 库存扫查

- 输入：最新库存文件、最新 OS 池与 PnL 缓存、`OPTIMIZATION_LEDGER.json`。
- 动作：先做**重算前置**——用最新 OS 池日频 PnL 重算 SC 与两两相关，高 SC 撞车先剪枝，不沿用旧标签；再按 `FULL`（QUICK 仅预热）、0-FAIL 且 0-BLOCK_WARN（阻塞 Warning 视同 FAIL）、类别数、SC、同族聚类（同族相关超阈值只留 1 条）、PC 新鲜度分层；把每条候选归入「主推 / 互换备选 / 待复验 / 止损」。
- 产出：候选池表（ID、坐标、指标、SC full/4Y、PC 时点、失败项、同族关系、证据定位、重算池日期与池大小）。
- 停止条件：每条进入视野的候选都有四选一结论和依据，且 SC/相关已按最新 OS 池重算；旧标签、旧 PC、QUICK 结果不得当终检。
- consult：调用一次，按坐标与字段族查历史结论和反例。

### Step 2 · 盲区审计与发散自检

- 输入：库存扫查结果、最近归因、字段与算子元数据。
- 动作：打开 `references/checklist-and-branches.md` 的开工清单，逐项打勾并填具体数量/覆盖率：算子覆盖、数据处理与缺失时效算子、向量聚合、换层、全新骨架、发散想法、数据字段、中性化谱系、decay/truncation/universe、方向与取反、分布塑形、融合骨架、动态换手、类别与合规。
- 产出：覆盖表、本轮必测空白项（每项对应可执行实验行）、consult 结论摘要。
- 停止条件：清单每项都有数字或明确覆盖率；每个空白项都转成表达式候选或写明本轮不做的理由。
- consult：对空白项与拟试轴调用，标注「已有反例 / 可迁移 / 需复验」。

### Step 3 · 发散骨架设计

- 输入：空白项、蓝海字段/低拥挤集、历史强种子。
- 动作：按 `references/checklist-and-branches.md` 的骨架与换层清单发散；每条候选写清坐标、有效类别数不超过 2、字段类型、经济机制、单轴变量、与已锁定席位的差异轴、预期失败项。
- 产出：候选表达式清单（逐条通过 ExprValidator，记录校验结果与警告）。
- 停止条件：每条候选能通过校验，且能说清「改的是哪一轴」；拒绝多轴同时改却无法归因的候选。
- consult：调用一次，核对骨架/字段的可迁移性与反例。

### Step 4 · 分波 FULL 回测

- 输入：通过校验的表达式清单。
- 动作：按 `references/workflow-details.md` 的批大小、单宇宙、数据集数量、并发槽规则分波提交 FULL；每批轮询到终态，保存原始 wave_results。
- 产出：`waveN_results.json`、每批状态、失败项、错误信息、可观测 Alpha ID。
- 停止条件：波内每批都有终态或 TIMEOUT 记录；超时/停滞按预算跳过，未观测标 `RESULTS_UNOBSERVED`，不盲目重发；该波排空后才进入终检。
- consult：不调用（执行层）。

### Step 5 · SC 与两两 .diff() 相关筛选

- 输入：wave_results、最新 OS 池、已锁定席位 PnL。
- 动作：**PnL 分段补拉与本地持久化**——拉取失败/截断时按日期区间分段补拉（只补缺口），成功后本地持久化日频 PnL（OS 池与候选 pnl_series，键含 Alpha ID、池日期与窗口）；对累计 PnL 做 `.diff()` 得日频变化，再按日频序列重算最新 OS 池 SC（full 与近 4 年窗口）、与已锁定席位的最大相关、波内两两相关；命中同族阈值只留 1 条；算完 SC 立即回写 name/tag，SC 降不下来直接放弃。
- 产出：PC 候选清单、`DROP_CORR` 原因表、候选间相关矩阵、本地 PnL 缓存指针。
- 停止条件：每个 0-FAIL 候选都有 SC（full/4Y）、`max_locked`、波内两两值；未通过者写明是 SC、相关还是类别/失败项。
- consult：阈值或边界有冲突时调用。

### Step 6 · 独占 PC 核验

- 输入：PC 候选清单、0 在途模拟确认、`goal/run_config.json` 的 PC 窗口。
- 动作：严守 `AGENTS.md` 互斥规则；PC 查询避开 `13:00–15:59 CST`，提交/批 `/check` 仅 `20:00–12:45 CST`；单槽串行独占、按 `Retry-After` 退避；记录 `max`、`ge70`、`ge80` 与耗时；`PENDING`、空 200、429、超时不算通过。
- 产出：PC 实测表（OBSERVED / PENDING_PC_COMPUTING / 通过 / 止损）。
- 停止条件：每个候选有 OBSERVED 结果或明确的 PENDING 状态；通过者 `max < 0.70` 且按项目门槛 `ge70 = 0`；临界者可留作单轴救援但不占席位。
- consult：不调用。

### Step 7 · 打标、互换备选与收尾磨刀

- 输入：PC 通过清单、干扰矩阵、全部候选状态、开工前服务状态。
- 动作：按当轮授权 PATCH 标签与命名；保留互换备选；刷新 playbook/库存/归因；把服务恢复到开工前或用户要求的状态。
- 产出：交付清单、备选清单、失败清单、更新后的 ledger、案例卡。
- 停止条件：所有通过者已打标；所有近失有标签与原因；所有被跳过的批次/候选有记录；服务状态与开工前对齐；收尾磨刀步骤完成。
- consult：调用一次，确认新观察的证据等级与是否冲突。

## 失败分流速查

门槛以 `AGENTS.md` 与 `goal/run_config.json` 为准；详细分支与真实案例见 `references/checklist-and-branches.md`，适用边界见 `references/empirical-boundaries.md`。

| 现象 | 首选动作 | 止损信号 |
|---|---|---|
| PC ≥ 0.70，`ge70` 小 | `PC_RESCUE`：先减后加 R1→R2（`signed_power` 提幂、`quantile(gaussian)`、换中性化、换层），再 R3 换腿/残差 | `ge70` 很大或单腿高拥挤 |
| 仅差 1 项 check（`1-FAIL`） | 走 1-FIX 单轴菜单：adv20 门控 / 换 universe / 换中性化 / ATOM→RA / 换层，一次一轴 | 换 2 个杠杆仍失败或引发新失败 |
| 0-FAIL 高收益近线 / 未点亮金字塔 | 优先进入 `PC_RESCUE`/提质轮次；金字塔按平台当前分布实时读取 | 踩多轴或为提质丢掉 0-FAIL |
| SC 偏高 | 换中性化、加分布塑形、换腿、核对 4Y 窗口 | 多次换轴仍超线 |
| Margin 偏低 | 看换手是否已低于 Fitness 拐点；有界信号外加换手控制、tail、FAST、signed_power | 为提 Margin 触发阶梯/子区失败 |
| 子区/日本/稳健失败 | 换分组与回填、长平滑、门控、COUNTRY 保护 | 单集反复调参 |
| 阶梯/Fitness 失败 | 判断换手与收益率绝对值的拐点，改单轴 | 盲目换池或同时改多轴 |
| 超时/太久 | 读回确认、跳过并保留完成批 | 重复触发同一任务 |
| OOM | 单宇宙、小批、少数据集 | 多宇宙/多 VECTOR 混装 |
| 存量高 Margin 裸因子 | 先新鲜独占 PC | `ge70` 大直接止损 |

## 参考文件

- `references/workflow-details.md`：分波编排、停机/恢复、先减后加 R1–R4、三档分层与 1-FIX、PnL 分段补拉与本地持久化、15 分钟巡检与 JobOS 优先、独占 PC 互斥与时段硬边界、两两 `.diff()` 算法、打标与备选、超时跳过。
- `references/checklist-and-branches.md`：开工前强制自检清单（逐项填数）、情况判断分支表（真实案例）、失败做法与用户纠正。
- `references/empirical-boundaries.md`：参数与边界（适用坐标、样本数/来源、证据 ID、平台语义 vs 经验倾向）。
- `references/arc-ops.md`：路线⑧等系统上线类任务专属核验点（回执合并 `sim.settings` 与 `parent_data.settings`、WDS 先验与多区 0-FAIL 锚点交集、跨日日预算与平台 activity 账实对账、`SMALL→MEDIUM→LARGE` 溢出、离线测试与在线隔离）。
- `references/external-cnhkmcp.md`：cnhkmcp 4.3.18 A/B/C 映射与排除项（由 S3 维护）。

## 会话收尾磨刀步骤

1. 写台账：向 `docs/agents/OPTIMIZATION_LEDGER.json` 追加本轮 EFF/INEFF，沿用现有 schema，写清坐标、受控变更、前后指标、可复用规则或止损原因。
2. 写案例卡：起点状态、用户约束、用户纠正原话、有效动作链、无效动作及原因、结果指标、证据定位（会话/步骤/Alpha ID）。
3. 规则晋级条件：
   - `hypothesis` → `active`：至少 1 次受控单轴对照，或在至少 2 个独立证据族重复出现。
   - `scope_specific` → `cross_region_observed`：在至少 2 个市场结构明显不同的地区出现。
   - 出现可比反例：改为 `conflicted` 并保留双方证据。
4. 不直接覆盖冲突规则：只追加或提案；写入 `worldquant-experience-reuse` 必须走用户批准的 `refresh` 6 步增量闭环（详见 `.agents/skills/worldquant-experience-reuse/references/incremental-refresh-sop.md`）或提案审批。
5. 更新 `references/empirical-boundaries.md` 时，只写有坐标、样本数和 Alpha ID 的条目，保留 `平台语义（普适）` 与 `经验倾向（需复验）` 标签；单区观察不得升级为跨区规律。
6. 核对收尾：后台任务归零、服务状态恢复、作业落盘、未决问题列入清单。
