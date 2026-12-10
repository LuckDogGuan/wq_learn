# `5skill.txt` 评估与路线 ⑦（`agy_os_autopilot_v1`）借鉴决策清单

> **文档日期**：`2026-12-10`  
> **当前状态**：`PENDING_USER_DECISION`（**仅评估与备选留档，尚未修改任何代码、规则或线上配置**）  
> **对照来源**：
> - 外部方案：`docs/5-skills/5skill.txt`（JX84394 / 兔子哥 5-Skill 工作流 + 28 批实战日志与 60 条社区回复）
> - 本方基线：路线 ⑦ `agy_os_autopilot_v1`（`docs/agy_os_autopilot/AGY_OS_AUTOPILOT_WORKFLOW.md`、`docs/agy_os_autopilot/agy_os_autopilot_config.json`、`goal/run_config.json`、`wq_research_v2/src/wq_research_v2/`）

---

## 一、核心结论速览

`5skill.txt` 的核心价值不是“单次挖矿吞吐”，而是**将研发经验、过拟合红线和失败记忆从口头 Prompt 下沉为可重复执行的机器门禁**（“文档只是建议，Hook/代码才是约束”），尤其在**提交前近 3 年 Regime 稳健性审计**与**反同质化结构破局**上极具参考价值。

对比我们现有的路线 ⑦ + 广州 JobOS：
- **工程吞吐、多区混跑、自动换代学习、静态语法/算子拦截**方面，路线 ⑦ 已明显领先；
- **提交前 OS 存活率审计、AST 形状多样性门禁、超线性凸性降 PC、News/饱和集差异化打法、WDS 分布驱动预处理**方面，有 6 个高价值借鉴点值得分步验证后决定是否启用；
- 同时有 5 个点与路线 ⑦ 红线、上下文预算或拥挤控制存在冲突，**明确标记为不建议启用**。

---

## 二、一页总览决策表（供后续勾选启用）

### A. ✅ 建议启用（按 ROI 优先级排序）

| 编号 | 建议项 | 优先级 | 决策状态 | 核心解决的问题 | 验证成本 | 涉及路线 ⑦ 模块 |
| :---: | --- | :---: | :---: | --- | :---: | --- |
| **REC-01** | **近 3 年 Regime 稳健性审计 + Risk-Neutralized 触发器** | **P0** | `[ ] 待决定` | 拦截“IS 过线、OS 崩盘”的衰减/单年驱动因子；避免老历史误杀真信号；保护 Combine | **0 回测额度**（离线/只读复盘） | `alpha_screen_rules.py`、`job_os_daily_final.py`、`ra_evaluator.py` |
| **REC-02** | **AST 形状签名（`shape_signature`）批次防单调门禁 + 骨架级失败记忆** | **P0** | `[ ] 待决定` | 解决同批 4/8 条同构导致 ProdCorr 齐撞墙；防止换代后重复烧同一失效骨架 | **8–16 FULL**（小对照） | `expr_validator.py`、`stage23_refiner.py`、`experience_reuser.py` |
| **REC-03** | **超线性凸性降 PC（`signed_power > 1`）+ 结构优先失败路由表** | **P1** | `[ ] 待决定` | 突破 `PC 0.70~0.78` 瓶颈（实证降幅远大于换腿/调参）并辅助抬升 `\|Returns\|` 冲双 2 | **4–8 FULL**（单轴槽位） | `pc_breakout_lab.py`、`stage23_refiner.py` |
| **REC-04** | **S12 特化双分支：News 5 家族×6 桶 & 饱和数据集 4 槽假说对照** | **P1** | `[ ] 待决定` | 攻克 EUR/USA 未点亮 `news/sentiment`；在 `>=10K` 饱和集 1 批证伪伪信号止血 | **≤2 小时小试点** | `route1_dual_ring.py`、`ablation_engine.py` |
| **REC-05** | **WDS 中性化样本量门槛上调（`n>=50/100`）+ 字段分布→预处理自动路由** | **P1** | `[ ] 待决定` | 消除小样本中性化先验误导；让 WDS 字段体检直接指导窗口/回填/水平 vs 变化量 | **0 回测额度**（离线回测） | `wds_adapter.py`、`field_screener.py` |
| **REC-06** | **每日滚存 3 条候选的本地「两两 PnL 互相关矩阵」仲裁** | **P2** | `[ ] 待决定` | 防止“跨数据集/跨类目但实盘高相关（如 `0.766`）”的假分散拖累 Combine | **0 回测额度**（`sc_local.py`） | `sc_local.py`、终检汇总报表 |

---

### B. ❌ 不建议启用（明确排除，防破坏现有优势）

| 编号 | 5-skills 原做法 | 标记结论 | 核心排除理由 | 安全折中/替代方案 |
| :---: | --- | :---: | --- | --- |
| **NO-01** | 允许表达式使用 `+` / `*` / `add` / `multiply` / `trade_when` | **❌ 禁止启用** | 直接违背本仓库 CI 强锁的 Decision #3 红线；容易引入量纲/单位污染、阶跃过拟合与换手异常 | 坚持使用 `min(rank(A), rank(B))`、`reverse(min(...))`、`max(...)`、`subtract(...)` 与 `if_else(...)` |
| **NO-02** | 按 `alphaCount` 降序优先选高使用率字段起手（`research #14`） | **❌ 不建议直接启用** | 热门数据集的高 `alphaCount` 字段是 ProdCorr 撞车重灾区（如 `USA/model31` 实测 `PC 0.85~0.99`） | **降级为只读参考**：仅用 Top `alphaCount` 字段理解数据集主经济轴，实际挖掘选同轴低拥挤字段或非对称/凸性结构 |
| **NO-03** | 每次稳健性审计前实时搜 30+ 篇论坛（`robustness Phase A`） | **❌ 不建议启用** | 路线 ⑦ 有严格 **30% 上下文换代阈值**，每次现抓 30 篇会瞬间打爆上下文并严重拖慢自动化巡检 | 保持现有本地 `forum_kb`（265 篇 Top100 QA + 1,928 块官方准则）+ `ExperienceReuser` 定期增量刷新 |
| **NO-04** | 机械套用“算子数 `<= 5` 才算好因子”硬红线 | **❌ 不建议硬启用** | 路线 ⑦ 仅筛 RA/ATOM，存在 **PPA-First 陷阱**（`<=8` 计入算子且 `<=3` 字段会先走 PPA 校验，导致假 `Prod Correlation FAIL` 或 GLB `EMEA` 仅显 WARNING） | 算子简洁度仅作软参考，严格服从本仓 RA/ATOM/PPA 结构隔离规则 |
| **NO-05** | 引入第 5 个 Skill（`alpha-template-labs-data-analysis`） | **❌ 暂不启用** | 面向 Brain Labs 的 Python Alpha 前置分析，依赖 Labs 单并发锁与远程 Notebook，与当前 D1 FASTEXPR RA/ATOM 主线无关 | 保留归档；仅当未来显式开启 Python Alpha 路线时再单独评估 |

---

### C. ℹ️ 路线 ⑦ 已具备或已领先的能力（无需重复引入）

| 能力模块 | 5-skills 做法 | 路线 ⑦ 现状（无需重做） |
| --- | --- | --- |
| **幽灵算子与参数签名拦截** | 开工调 `get_operators` 对表 | `expr_validator.py` 已内置 Gold-81 AST 静态解析器，覆盖幽灵算子黑名单与参数签名/红线校验（更早、更严） |
| **Failed RA / PPA 严格计数** | 从 `is.checks` 过滤非 `PASS/PENDING` | `alpha_screen_rules.py` 已实现 `BLOCKING_WARNING_CHECKS` + `ra_hard()` + ATOM/RA/PPA 分离判定 |
| **WDS 离线数据包三层解包** | `tools/webdata_quality.py` | `wds_adapter.py` + `field_screener.py` 已解包 `osis_data.bin` / `info_data.bin` / 20-bin 漂移 / 中性化统计 |
| **换手率与 Fitness 拐点法则** | 手工按 `Fitness = Sharpe * sqrt(Ret/TO)` 降换手 | `ra_evaluator.evaluate_turnover_action()` 已固化 `0.125` 拐点、`TO < 8%` 跳过及 9 级单轴降换手梯队 |
| **多区并发与无人值守闭环** | 单会话交互式 MCP（~280 sims/次） | 广州 JobOS 4,800/日混跑 + `agy_autopilot.py` 30% 自动交接 + `/learn` + 独占 PC/提交窗口互斥 |

---

## 三、✅ 建议启用的 6 个点（详细说明与验证设计）

### REC-01【P0 · 强烈建议优先验证】：近 3 年 Regime 稳健性审计 + Risk-Neutralized 触发器

- **来源依据**：`5skill.txt` 的 `brain-alpha-robustness`（Phase B/C 判定表）+ 华子哥 `background.js:327` 注释。
- **路线 ⑦ 现状缺口**：
  1. 当前 `alpha_screen_rules.py` 与 `job_os_daily_final.py` 的核心过线标准是「硬检 0-FAIL + 全历史厂字型（`MIN_ACTIVE_YEARS = 8` / 200 天平盘）+ SC < 0.65 + PC < 0.70」，过线直接按 `Margin` 标 `Useful`。
  2. **缺口 A（漏网过拟合）**：未在终检自动评估「近 3 年逐年是否全正」「近 1 年是否已衰减（Decay Ratio）」「近 3 年 Sharpe 稳定性（CV）」「Risk-Neutralized 表现」「`performance_comparison` 池边际贡献」，存在“IS 达标、OS 掉队拖累 Combine”的风险。
  3. **缺口 B（老历史误杀）**：`MIN_ACTIVE_YEARS = 8` 按全 10 年历史一刀切，可能误杀早期数据覆盖弱、但近 3 年持续强健的新机制/新数据源信号。
- **建议启用后的具体规则（轻量、不耗回测额度）**：
  1. 仅对已过硬检的候选调 1 次 `get_alpha_yearly_stats` + 读 `get_alpha_details` 内的 Risk-Neutralized 字段，按**平台最新 3 个完整 IS 年（随 rolling 自动对齐）**计算：
     - **近 3 年逐年 Sharpe**：3 年均 `> 0.30`（出现负年直接降级，不推主力 `Useful`）；
     - **Decay Ratio** = `最近 1 年 Sharpe / 全期 Sharpe`：`< 0.30` 判定信号已衰减（阻断或降级为观察）；`0.30~0.50` 标软警告；`>= 0.50` 通过；
     - **近 3 年 CV_Sharpe** = `std(近 3 年 Sharpe) / mean(近 3 年 Sharpe)`：`< 0.40` 优，`0.40~0.60` 软警告，`>= 0.60` 降级；
     - **厂字型分级处理**：3 年前的老年份平盘降级为 `soft-flag` 备注（不再单独一票否决）；**近 3 年内**出现平盘年（`|Sharpe| < 0.3`）则严格拦截。
  2. **Risk-Neutralized 派生触发**：若某候选在传统中性化下接近过线或已过线，且 `risk_neutralized` 的 Sharpe 与 Fitness 均高于本体，自动建议/派发一轮该区允许的风险族中性化（`REVERSION_AND_MOMENTUM` / `FAST` / `SLOW`，严格排除 GLB `TOPDIV3000` 禁用的 `STATISTICAL`/`CROWDING`/`SLOW`）。
  3. **1 句话经济故事**：仅在最终交付清单（推给用户手交的 3 条滚存候选）强制附 1 句清晰经济逻辑说明。
- **验证方法与验收标准**：
  - **验证（0 额度）**：抽取历史已提交 OS 因子 + 近期待审 FULL 因子，离线计算上述 4 个指标，检验“稳健性 PASS 组”与“预警/降级组”在 OS Sharpe / Combine 贡献上的显著差异。

---

### REC-02【P0 · 强烈建议优先验证】：AST 形状签名（`shape_signature`）门禁 + 骨架级失败记忆

- **来源依据**：`5skill.txt` 的 `brain-alpha-orchestrator` 第 13 步（`check_batch`）+ `brain-alpha-robustness` Phase D（`failure_memory`）。
- **路线 ⑦ 现状缺口**：
  1. 当前黑名单粒度为「模板 ID（`route1_dual_ring.py`）」和「数据集（`dataset_scoreboard.py`）」，以及偏向自然语言复盘的 `OPTIMIZATION_LEDGER.json`。
  2. 同一个 batch（4/8 条）里经常出现同一种对称抽象骨架仅微调窗口或中性化，导致整批 ProdCorr 高度一致地撞墙（如 `WjYxmdNP`、`USA/model31` 案例）。
- **建议启用后的具体规则（严守 Decision #3）**：
  1. 基于 `expr_validator.py` 已有 AST 解析器，增加只读函数 `extract_shape_signature(ast)`：输出五元组 `(outer_wrapper, combiner, pre_op_family_a, pre_op_family_b, window_bucket)`。
  2. **批次防单调门禁**：S12 探索批与 Stage 3 降 PC 冲刺批入队前检查——同批 `4/8` 条至少包含 `>= 2` 种不同 `shape_signature`，强制混入**非对称预处理形状**（如单边 `ts_zscore`/`ts_rank` 配原始字段，或 `rank(A)` 与 `group_rank(B, g)` 的跨层 `min`/`subtract` 组合）。
  3. **结构化 Failure Memory**：在本地台账增加 `(region, universe, dataset_id, shape_signature)` 的连续失败计数与冷却标记，在 `ExperienceReuser` 注入给下一代 `agy.exe` 的上下文卡片中直接前置避坑。
- **验证方法与验收标准**：
  - **验证（8–16 FULL）**：对当前 `PC_RESCUE_NEAR_SPARSE`（`0.70 <= PC <= 0.78`）候选做单轴对照：对照组走常规窗口/中性化微调，实验组强制切换 `shape_signature`（非对称预处理/跨层组合），比较平均 PC 降幅与 Sharpe 留存率。

---

### REC-03【P1 · 建议验证】：超线性凸性降 PC（`signed_power > 1`）+ 结构优先的失败动作路由表

- **来源依据**：`5skill.txt` 实战第 18–20 批（`signed_power^3` 令 ProdCorr `0.829 -> 0.593`）、`brain-alpha-repair` `repair-order.md` 及评论区 LY43440/WL20457 经验。
- **路线 ⑦ 现状缺口**：
  1. 当前 `pc_breakout_lab.py` 和 Stage 3 精修偏爱 `signed_power(..., 0.5)` 等凹性变换，极少测试**居中后的超线性凸性变换**（如 `signed_power(subtract(group_rank(x, g), 0.5), 2 或 3)`）。
  2. 失败记录主要沉淀为文本教训，尚缺少“失败原因 → 下一轮首选结构动作”的硬排序路由。
- **建议启用后的具体规则**：
  1. 在 `PC_RESCUE_NEAR_SPARSE` 和双 2 收益分子杠杆工具箱中，新增 **超线性凸性单轴槽位**：`signed_power(subtract(group_rank(x, g), 0.5), 2)` 与 `signed_power(..., 3)`（同步监控 `CONCENTRATED_WEIGHT` 与 `LOW_SUB_UNIVERSE_SHARPE`）。
  2. 固化 Stage 3 修复顺序：**结构/凸性/非对称 > 覆盖与换手 > 参数微调（decay/truncation/neut）**，把“结构性修改”放在“参数微调”之前。
  3. 为每类核心失败（`HIGH_PC`、`LOW_GLB_EMEA_SHARPE`、`HIGH_TURNOVER`、`LOW_SUB_UNIVERSE`、`LOW_FITNESS`）建立明确的 `Failure -> Next Action` 映射，避免 AI 反复在无效轴上原地打转。
- **验证方法与验收标准**：
  - **验证（4–8 FULL）**：在下一轮 EUR/USA/GLB 降 PC 精修批中预留 2–4 槽位做 `signed_power(centered, 2/3)` 单轴实测，观察 PC 是否下降 `>= 0.10` 且不触发 `CONCENTRATED_WEIGHT` FAIL。

---

### REC-04【P1 · 建议验证】：S12 特化双分支（News 5 家族×6 桶 & 饱和数据集 4 槽假说对照）

- **来源依据**：`5skill.txt` 的 `brain-alpha-orchestrator` 第 15/15a 步、`brain-alpha-research` 第 10/13 步、`brain-alpha-repair` News 专属 6 步。
- **路线 ⑦ 现状缺口**：
  1. `run_config.json` 中 EUR 未点亮优先类位居前列的是 `news`、`sentiment`、`socialmedia`，通用 8×4 双环模板（偏基本面/模型长窗）在新闻情绪类上往往水土不服。
  2. 对社区累计提交 `>= 10K` 的饱和大数据集继续铺盲筛模板，容易产生高 PC 假种子并浪费日额。
- **建议启用后的具体规则**：
  1. **News/Sentiment 特化通道**：当数据集类别属于 `news`/`sentiment`/`socialmedia` 时，先按 5 家族（`Direction / Attention / Dispersion / Event_type / Peer_context`）归类字段，严禁同批堆砌 3 个纯方向字段；优先测试**离散度（Dispersion）/ 关注度异常**与**情绪反向定价（`reverse`）**，缩短窗口（避开基本面式 126d/252d 长窗）。
  2. **饱和数据集（`>= 10K` 社区 alpha）假说优先 4 槽对照**：单批 4 条固定编排为 `Primary（主假说） + Ablation（去门控/去外层） + Control（基准对照） + Variant（微调）`。若 Primary 与 Control 几乎无差或假信号，1 批即判死止损，不再浪费 30–40 条精修。
- **验证方法与验收标准**：
  - **验证（≤2 小时小试点）**：在 EUR 未点亮 `news`/`sentiment` 甜点区选 1 个数据集，对照常规双环 vs「5 家族配对 + 离散度/反向 + 4 槽对照」，验收 `>=1.25` 种子命中率与 FULL 存活率。

---

### REC-05【P1 · 建议验证】：WDS 中性化样本量校准（`min_count: 20 -> 50/100`）+ 分布形态驱动预处理

- **来源依据**：`5skill.txt` 过程教训第 1/2/4/6 条 + `repair` 第 2b 步。
- **路线 ⑦ 现状缺口**：
  1. `wds_adapter.py` 的 `extract_top_neutralizations()` 默认 `min_count = 20`，5-skills 实战表明 `n = 37~51` 的小样本中性化先验翻车率极高，`n >= 100` 才可靠。
  2. WDS 离线数据包里的字段分布形态（偏度、离散性、更新频率、覆盖率）目前主要用于 Stage 0 淘汰过滤，尚未映射为 Stage 1/3 的预处理起点。
- **建议启用后的具体规则**：
  1. 将 WDS 中性化先验推荐门槛分层：`n >= 100` 为强先验、`50 <= n < 100` 为弱参考、`< 50` 不采信；并严禁将风险族中性化（`FAST`/`R&M`/`STATISTICAL`）跨数据集盲移植。
  2. 建立 WDS 分布特征 → 预处理建议映射：
     - 重偏度 → 优先 `rank`/`winsorize`；
     - 月频/季频低频更新 → 窗口下限锁定 `>= 21d`；
     - 覆盖率 `0.40~0.75` 且经济逻辑强的字段 → 不直接一刀切丢弃，强制配 `ts_backfill` 探测；
     - 借券/模型标签等水平意义明确的字段 → 优先测**水平量（level）**，再对照变化量（delta）。
- **验证方法与验收标准**：
  - **验证（0 额度）**：用本地 WDS 数据与广州历史 FULL 实盘库做离线回测，比较 `min_count=20` vs `50` vs `100` 推荐中性化的实际过线率与 Sharpe 提升。

---

### REC-06【P2 · 建议轻量启用】：滚存 3 条候选的本地「两两 PnL 互相关矩阵」仲裁

- **来源依据**：`5skill.txt` 实战总结与过程教训第 10 条（做空供需 × 价值跨类目互相关实测 `0.766`）。
- **路线 ⑦ 现状缺口**：虽然终检有 `PAIR_LIMIT = 0.68` 池内正交校验，但在路线 ⑦ 每日汇总“3 条不同信号簇候选”给用户手动提交时，仍易按数据集/类目名称直觉判断独立性。
- **建议启用后的具体规则**：
  - 复用零额度的 `sc_local.py`，在每日精选滚存 3 条候选汇报中，固定附带一张 `N×N` 两两 PnL 互相关矩阵；只有两两互相关 `< 0.50`（理想 `< 0.40`）的候选才标为“真独立风格簇”供连续提交，降低 Combine 同质化回撤风险。
- **验证方法与验收标准**：
  - **验证（0 额度）**：对现有库存中分属不同数据集的 `Useful`/`SC_PASS` 候选直接跑一次本地互相关矩阵，核查是否存在“跨数据集但高相关（`> 0.60`）”的隐形撞车对。

---

## 四、❌ 不建议启用的 5 个点（详细原因与边界）

### NO-01【❌ 禁止启用】：放开 `+` / `*` / `add` / `multiply` / `trade_when`
- **5-skills 做法**：`brain-alpha-research` 与模板库允许 `add`/`multiply`/`trade_when`。
- **不建议启用的原因**：
  1. 违背本仓库 CI 强检的 **Decision #3**（`test_repo_guardrails.py`、`expr_validator.py`）；
  2. `add`/`multiply` 在不同量纲字段间极易触发 `UNITS` 警告与极值主导；`trade_when` 极易制造虚假高 Sharpe 与换手畸变。
- **本方坚守方案**：继续使用 `min(rank(A), rank(B))`、`reverse(min(...))`、`max(...)`、`subtract(...)` 与显式条件 `if_else(...)`。

### NO-02【❌ 不建议直接启用】：按 `alphaCount` 降序把最高使用率字段作为默认挖掘种子
- **5-skills 做法**：`brain-alpha-research` 第 14 步要求按 `alphaCount` 降序排 Top 30 字段直接作为冷启动种子。
- **不建议直接启用的原因**：
  1. 虽然在陌生数据集上确实更容易出高 IS Sharpe，但极易一头扎进 ProdCorr 拥挤死区（与我们 `USA/model31` 实测 `PC 0.85~0.99` 的教训直接对应）；
  2. 与我们 `field_screener.py` 的蓝海低拥挤导向（`max_field_alpha_count` / WDS 甜点区）直接冲突。
- **安全折中方案**：仅把 Top `alphaCount` 字段当成**“读懂该数据集核心经济轴的说明书”**（例如发现某 analyst 集最强轴是资产负债表而非 EPS），真正下场挖掘时仍优先取同经济轴上的低拥挤/近亲字段，或必须叠加非对称/凸性结构降 PC。

### NO-03【❌ 不建议启用】：每次稳健性审计前实时搜索 30+ 篇论坛（`robustness Phase A`）
- **5-skills 做法**：要求每次跑 `brain-alpha-robustness` 都先实时搜 5 组关键词、拉 `>= 30` 篇帖子并读 Top 3 全文。
- **不建议启用的原因**：
  1. 路线 ⑦ 的 `agy.exe` 无人值守闭环设置了严格的 **30% 上下文自动换代线**（`context_threshold_ratio: 0.30`），单次审计读 15 篇长帖会直接耗干上下文、触发无意义换代；
  2. 我们已建成本地 `scripts/forum_kb/server.py`（265 篇 Top100 QA + 1,928 块官方准则）和 `ExperienceReuser`，重复实时爬取边际收益极低。
- **本方坚守方案**：维持“低频定期增量更新本地知识库”，单轮审计仅查本地结构化规则与定点检索。

### NO-04【❌ 不建议硬启用】：把“算子数 `<= 5`”当成一票否决硬红线
- **5-skills 做法**：在 `brain-alpha-robustness` 判定表中将 `<= 5` 算子作为 PASS、6–7 标 CONDITIONAL、8 标复杂度警告。
- **不建议硬启用的原因**：
  1. 本方路线 ⑦ 明确只筛 **RA / ATOM**（不碰 PPA），而平台存在 **PPA-First 陷阱**：当计入算子 `<= 8` 且字段 `<= 3` 时，平台会优先走 PPA 规则，导致非 PPA 路径出现假 `Prod Correlation FAIL` 或让 `LOW_GLB_EMEA_SHARPE` 只显 `WARNING` 掩盖实质 FAIL；
  2. 在部分 Stage 3 精修（如 GLB `dl_riskfree_returns`）中，刻意构造 `> 8` 算子结构反而是避开 PPA 陷阱的合规手段。
- **本方坚守方案**：控制合理复杂度与嵌套深度（如 `recommended_max_nesting_depth: 4`）作为软约束，严禁把 `<= 5` 算子设为会与 RA/PPA 隔离冲突的硬阻断。

### NO-05【❌ 暂不启用】：引入第 5 个 Skill（`alpha-template-labs-data-analysis`）
- **5-skills 做法**：用 Brain Labs 远程 Notebook 对 `MATRIX` 原始面板做 Python Alpha 前置体检。
- **不建议启用的原因**：当前路线 ⑦ 为 **D1-Only FASTEXPR RA/ATOM** 主线，未启用 Python Alpha；Labs 单并发锁和手工粘贴流程也无法接入广州 JobOS 自动化队列。
- **本方坚守方案**：暂不引入，待未来明确启动 Python Alpha 路线后再单独评估。

---

## 五、推荐的最小成本验证路线图（供后续执行）

若决定先验真再启用，建议按以下 3 步顺序推进（均不破坏现有主线）：

1. **阶段 1 · 零回测成本离线验证（覆盖 `REC-01`、`REC-05`、`REC-06`）**
   - 对库存已提交/待审 FULL 因子离线跑一遍「近 3 年 Regime 稳健性打分」与「本地两两互相关矩阵」；
   - 用 WDS 本地数据与广州历史 FULL 实盘库离线对照 `min_count=20 vs 50 vs 100` 的中性化推荐命中率。
2. **阶段 2 · 小额度 Stage 3 A/B 对照（覆盖 `REC-02`、`REC-03`，消耗 8–16 FULL）**
   - 在现有 `PC_RESCUE_NEAR_SPARSE`（`0.70 <= PC <= 0.78`）候选上，同批对照「常规调参」vs「`shape_signature` 非对称变换 + `signed_power(centered, 2/3)` 凸性变换」。
3. **阶段 3 · 2 小时 S12 小试点（覆盖 `REC-04`）**
   - 在 EUR 未点亮 `news`/`sentiment` 甜点区选 1 个数据集，按 `run_config.json` 2 小时小试点规范，对比「通用双环」vs「5 家族配对 + 离散度/反向 + 4 槽对照实验」。

---

## 六、用户最终决策记录区（待填写）

- **已批准启用的项目**：`（待填写，例如 REC-01 / REC-02 ...）`
- **暂缓或放弃的项目**：`（待填写）`
- **批准日期与备注**：`（待填写）`

## 七、待办核对（未开始）

**状态：未开始。** 保留 `PENDING_USER_DECISION`。下列待办按第五节的三个阶段登记，等用户明确启动后再执行。

- [ ] **阶段 1 · `REC-01`**：核对稳健性审计的样本范围、最近三个完整 IS 年的定义、指标缺失口径，以及 Risk-Neutralized 触发条件。将拟统计的 OS Sharpe 和 Combine 贡献写入核对结果。
- [ ] **阶段 1 · `REC-05`**：核对 WDS 样本量 `20 / 50 / 100` 的可比分母、字段分布特征，以及拟对照的既有 FULL 指标。
- [ ] **阶段 1 · `REC-06`**：核对滚存候选的 PnL 日期对齐、有效重合期与两两相关输出口径。
- [ ] **阶段 2 · `REC-02`、`REC-03`**：核对形状签名与凸性修复各自的对照组、单轴变量和预算，明确 PC、Sharpe 留存与集中度检查的记录方式。
- [ ] **阶段 3 · `REC-04`**：核对 News／Sentiment 的字段家族、对照编排、试点数据集，以及 QUICK 命中与 FULL 存活的分母。
- [ ] **核对总结与决策**：按 `REC-01` 至 `REC-06` 回填证据与处理建议，沿用第四节 `NO-01` 至 `NO-05` 的排除边界，在第六节登记用户最终决定。

另见 [旧爬山红黑榜的待办核对](../整理与研究/records/rules/OLD_HILL_TEMPLATE_LIBRARY_REVIEW_20261210.md#待办核对)。
