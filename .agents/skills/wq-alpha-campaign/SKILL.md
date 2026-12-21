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

## 决策点与 consult/refresh 调用

| 决策点 | 模式 | 带着什么问题去查 | 结果用途 |
|---|---|---|---|
| 库存扫查前 | consult | 目标 Region/Universe/Dataset/字段族的历史有效方向、适用边界、反例 | 排序候选、剔除高拥挤死簇、写入盲区表 |
| 盲区审计与骨架设计前 | consult | 拟试算子、换层、中性化、分布塑形、融合骨架是否已有失败或冲突证据 | 避免重踩；把未验证项标为「待复验」而非「已否决」 |
| 波次结果分流前 | consult | 具体失败项（PC、SC、子区、稳健、阶梯、Fitness、Margin）的既往处置与代价 | 选单轴动作；决定止损或救援 |
| 打标与收尾前 | consult | 本轮新观察是否与既有规则冲突、适用范围与证据等级 | 写 EFF/INEFF；决定是否提案 |
| 用户明确说刷新/整理经验 | refresh | 增量摄取本轮会话与项目记录 | 只更新 `worldquant-experience-reuse` 自身目录；不直接覆盖冲突规则 |

`consult` 只读、不扫历史、不写文件。坐标未知时保留显式未知，不替用户补假设。

## 整轮作战流程

### Step 0 · 开工边界与现场确认

- 输入：`AGENTS.md`、`goal/run_config.json`、`D1_THEME_PRIORITY_CALENDAR.md`、`SUBMITTABLE_ALPHA_INVENTORY.md`、当轮用户目标。
- 动作：确认可跑地区/池/阶段（Stage 1–2 与 Stage 3–4 的差异）、用户排除项、当轮授权范围；确认并发槽与在途模拟；记录后台服务开工前状态。
- 产出：本轮范围卡（Region/Universe/目标席位/限制/授权清单）。
- 停止条件：范围卡里每个坐标都能在 SSOT 文件中找到依据；授权边界写清「可回测 / 可 PATCH / 可提交 / 可停启服务」。
- consult：不调用。

### Step 1 · 库存扫查

- 输入：最新库存文件、最新 OS 池与 PnL 缓存、`OPTIMIZATION_LEDGER.json`。
- 动作：按 `FULL`、0-FAIL 且 0-BLOCK_WARN、类别数、SC、同族聚类、PC 新鲜度分层；把每条候选归入「主推 / 互换备选 / 待复验 / 止损」。
- 产出：候选池表（ID、坐标、指标、SC、PC 时点、失败项、同族关系、证据定位）。
- 停止条件：每条进入视野的候选都有四选一结论和依据；旧标签、旧 PC、QUICK 结果不得当终检。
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
- 动作：对每个 0-FAIL 候选重算最新 OS 池 SC（full 与近 4 年窗口）、与已锁定席位的最大相关、波内两两 `.diff()` 相关；命中同族阈值只留 1 条。
- 产出：PC 候选清单、`DROP_CORR` 原因表、候选间相关矩阵。
- 停止条件：每个 0-FAIL 候选都有 SC（full/4Y）、`max_locked`、波内两两值；未通过者写明是 SC、相关还是类别/失败项。
- consult：阈值或边界有冲突时调用。

### Step 6 · 独占 PC 核验

- 输入：PC 候选清单、0 在途模拟确认、`goal/run_config.json` 的 PC 窗口。
- 动作：严守 `AGENTS.md` 互斥规则；串行独占、按 `Retry-After` 退避；记录 `max`、`ge70`、`ge80` 与耗时；`PENDING`、空 200、429、超时不算通过。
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
| PC ≥ 0.70，`ge70` 小 | 单轴降幂、换中性化、换层、加第二正交腿、融合 | `ge70` 很大或单腿高拥挤 |
| SC 偏高 | 换中性化、加分布塑形、换腿、核对 4Y 窗口 | 多次换轴仍超线 |
| Margin 偏低 | 看换手是否已低于 Fitness 拐点；有界信号外加换手控制、tail、FAST、signed_power | 为提 Margin 触发阶梯/子区失败 |
| 子区/日本/稳健失败 | 换分组与回填、长平滑、门控、COUNTRY 保护 | 单集反复调参 |
| 阶梯/Fitness 失败 | 判断换手与收益率绝对值的拐点，改单轴 | 盲目换池或同时改多轴 |
| 超时/太久 | 读回确认、跳过并保留完成批 | 重复触发同一任务 |
| OOM | 单宇宙、小批、少数据集 | 多宇宙/多 VECTOR 混装 |
| 存量高 Margin 裸因子 | 先新鲜独占 PC | `ge70` 大直接止损 |

## 参考文件

- `references/workflow-details.md`：分波编排、停机/恢复、独占 PC 互斥、两两 `.diff()` 算法、打标与备选、超时跳过。
- `references/checklist-and-branches.md`：开工前强制自检清单（逐项填数）、情况判断分支表（真实案例）、失败做法与用户纠正。
- `references/empirical-boundaries.md`：参数与边界（适用坐标、样本数/来源、证据 ID、平台语义 vs 经验倾向）。
- `references/external-cnhkmcp.md`：cnhkmcp 4.3.18 A/B/C 映射与排除项（由 S3 维护）。

## 会话收尾磨刀步骤

1. 写台账：向 `docs/agents/OPTIMIZATION_LEDGER.json` 追加本轮 EFF/INEFF，沿用现有 schema，写清坐标、受控变更、前后指标、可复用规则或止损原因。
2. 写案例卡：起点状态、用户约束、用户纠正原话、有效动作链、无效动作及原因、结果指标、证据定位（会话/步骤/Alpha ID）。
3. 规则晋级条件：
   - `hypothesis` → `active`：至少 1 次受控单轴对照，或在至少 2 个独立证据族重复出现。
   - `scope_specific` → `cross_region_observed`：在至少 2 个市场结构明显不同的地区出现。
   - 出现可比反例：改为 `conflicted` 并保留双方证据。
4. 不直接覆盖冲突规则：只追加或提案；写入 `worldquant-experience-reuse` 必须走用户批准的 `refresh` 或提案审批。
5. 更新 `references/empirical-boundaries.md` 时，只写有坐标、样本数和 Alpha ID 的条目，保留 `平台语义（普适）` 与 `经验倾向（需复验）` 标签；单区观察不得升级为跨区规律。
6. 核对收尾：后台任务归零、服务状态恢复、作业落盘、未决问题列入清单。
