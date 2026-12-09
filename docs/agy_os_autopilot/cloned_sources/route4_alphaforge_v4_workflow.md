# 路线 ④：锻造闭环路径（AlphaForge v4.0）

> **路线标识**：`alphaforge_agy_dsh_v4` · 日志前缀 `[TRACK:alphaforge_agy_dsh_v4]`  
> **构建基座**：基于冻结基线 **路线 ①（`baseline_v1`）** 与 `wq_research_v2` D1-Only 引擎扩展，完整落地 [doc/ALPHAFORGE_WORKFLOW_REVIEW_20261128.md](../../doc/ALPHAFORGE_WORKFLOW_REVIEW_20261128.md) 中的 P0 / P1 / P2 工程闭环。  
> **主从编排**：Codex CLI 主控，`dsh_crew` MCP 子代理只读核验，`ExperienceReuser` 按本轮坐标检索历史经验。
> **配置文件**：[alphaforge_v4_config.json](alphaforge_v4_config.json) · **专属运行日志**：[alphaforge_v4_log.md](alphaforge_v4_log.md) · **四条路线总手册**：[TRACKS_AND_LOGS_GUIDE.md](../TRACKS_AND_LOGS_GUIDE.md)

---

## 一、Codex CLI 主控与 DSH 子代理

```mermaid
flowchart TD
    subgraph EXP["历史经验真源（只读自动复用 · ExperienceReuser）"]
        E1["docs/agents/OPTIMIZATION_LEDGER.json<br/>EFF-01..28 / INEFF-01..32+"]
        E2["wq_research_v2/config/reusable_experience_rules.json<br/>IMP-01..06 / 8:2 知识栈 / 模板注册表"]
        E3["sc_pass_pc_rescue_queue.json<br/>历史 Useful/SC_PASS 与 PC 拥挤先验"]
        E4["worldquant-experience-reuse/references/rules.jsonl<br/>跨会话审计规则与反例边界"]
    end

    subgraph CODEX["主控逻辑：Codex CLI"]
        A1["1) 启动<br/>应用 AGENTS.md，读取 forge handoff 摘要，按案例编号查证"]
        A2["2) P0 执行入口硬门禁 (wq_research_v2 forge preflight & funnel)<br/>• 常规完成 <4500 严禁发 UNUSED_ALPHA0<br/>• 拦截 COMPLETED/SUBMITTED/PENDING_RECONCILE/RESULTS_UNOBSERVED 指纹<br/>• 美东平台日对账 + 进度耗时指标 (last_completed / oldest_pending)"]
        A3["3) 方向决策 + 历史经验卡片注入<br/>• 匹配 Region/Universe/Dataset/瓶颈码 -> 生成 <=3.8KB 经验卡<br/>• 核查 PPA-First 结构 (ops<=8 & fields<=3) 与换向预算"]
        A4["5) 主 Agent 独立验真与收口<br/>• 校验 DSH 回执证据 + ExprValidator Gold-81 预检<br/>• Stage 1-2 QUICK / Stage 3-4 强制 FULL (1:1 同参)<br/>• 写回 [有效]/[无效] 至 OPTIMIZATION_LEDGER.json"]
        A5["6) Stage-4 终检 + 三主一备清单 (P2)<br/>• 本地 OS SC <0.65 + 池内正交 <0.68 + 远程 PC <0.70<br/>• 全过线自动 PATCH Useful/SC_PASS + 别名并提示<br/>• 生成 3主+1备 人工复核清单（永不自动 /submit）"]
    end

    subgraph DSH["子代理执行层：DSH Crew MCP (dsh-opencode-go/deepseek-v4.1-flash)"]
        D1["4a) dsh_worker_config + dsh_worker_probe<br/>验证 hub 绑定与工具调用能力"]
        D2["4b) dsh_run_worker / dsh_spawn_worker<br/>• 最多同时 2 组只读研究子代理 (allow_concurrent_cwd=true)<br/>• 每子代理最多 4 轮，保留会话<br/>• 注入自包含简报 + 历史经验卡 + P1 失败反馈包"]
        D3["4c) 输出结构化诊断与单轴可证伪假设<br/>• 严禁同簇重复变体、严禁递归派生子代理、默认只读不改现有文件"]
    end

    EXP --> A3
    A1 --> A2 --> A3 --> D1 --> D2 --> D3 --> A4
    A4 -- "失败归因 + 剩余换向预算 > 0<br/>构造 P1 失败反馈包传回原方向" --> D2
    A4 -- "连续 2 批同因失败 (排除 PENDING/未观测)<br/>封存同族并换向" --> A3
    A4 -- "RA 0-FAIL 达标" --> A5
```

---

## 二、与基础路线（Baseline v1.0）的继承与增量对照

| 维度 | 路线 ① 基础优化路径 (`baseline_v1`) | 路线 ④ 锻造闭环路径 (`alphaforge_agy_dsh_v4`) |
| --- | --- | --- |
| **硬红线与核心引擎** | `delay=1`、禁 `+`/`*`/`trade_when`、Gold-81、零 `/submit`、`GLB<=3`/他区`<=4`、512M RAM、WAL | **100% 继承**，零突破、零自动提交 |
| **主从编排方式** | 人工/通用对话 + 后台守护 | Codex CLI 主控与 `dsh_crew` MCP 子代理（先 probe，最多 2 组只读并发，每组 ≤4 轮） |
| **历史经验复用** | 人工翻阅文档与台账 | `ExperienceReuser` 按坐标和瓶颈检索历史真源，生成经验卡供 Codex CLI 与 DSH 简报使用 |
| **P0 执行入口门禁** | 依赖调度器常规顺序 | `forge preflight` 入口硬拦截：**`NORMAL < 4500` 拒绝 `UNUSED_ALPHA0`**；拦截已终结/未观测指纹重发；美东日漏斗去重对账 |
| **P1 失败回传与换向** | 人工复盘决定是否止损 | **结构化失败反馈包回传原方向**（含低 localSC+高 PC 归因、屏蔽同族变体、单轴可证伪假设）+ **连续 2 批同因失败强制换向**（待判/未观测不计入失败预算） |
| **P1 PPA-First 归因** | 靠人工识别 UI 报错 | `forge ppa-check` 自动统计非豁免算子/字段数，独立保留 403、原始 checks 与 UI `Prod Correlation FAIL` 假象来源 |
| **P2 复核清单与单位产出** | 按 Margin 排序打标 | `forge roster` 编排 **三主一备（3+1）金字塔正交复核清单**（仅人工复核清单，非提交配额）+ 统计每百条 FULL 有效产出与透明拥挤先验 |

---

## 三、标准执行步骤（四步闭环）

### Step 0 · 环境与 P0 入口预检（零回测成本）
```powershell
$env:PYTHONPATH="wq_research_v2\src"

# 1. 查看针对当前坐标与瓶颈的历史经验复用卡
python -m wq_research_v2 forge experience --region USA --universe TOP3000 --dataset ai_equity_alpha --failure HIGH_PC

# 2. P0 执行入口门禁预检（例如核验 NORMAL<4500 拦截 UNUSED_ALPHA0 与表达式 AST/指纹去重）
python -m wq_research_v2 forge preflight --region USA --queue NORMAL --normal-completed 1200 --stage STAGE_3 --mode FULL --expr "group_rank(ts_decay_linear(ts_backfill(x, 21), 10), subindustry)"

# 3. P0/P1/P2 美东平台日漏斗、进度与单位产出审计
python -m wq_research_v2 forge funnel --db data/wq_v2_ledger.db
```

### 三小时巡检

仓库根目录运行广州只读进度报告。

```powershell
Get-Content -Raw -Encoding UTF8 scripts/ops/check_guangzhou_v2.py | ssh -o BatchMode=yes guangzhou '/root/miniconda3/bin/python - --review'
```

以纽约日记录各地区累计，以完成时间比较最近及上一段三小时的 QUICK、FULL 和每小时产量。跨日遗留任务、当日在途、待对账及未观测分别核对。零增量有活动记录时查批次及守护日志，速率变化结合队列供应和在途时间判断。保存原始 JSON，汇报每百条 FULL 的已核硬检通过数及平台确认新增的 Useful 数。

精修观察池按最近七个纽约日离线对照 Sharpe 1.25 与 1.10。两组使用相同的原始 2Y ≥1.58 和 Fitness ≥0.75 条件，记录新增母版、同参 FULL 和硬检命中。广州守护在每个地区原有常规队列之后接续经核验的 NORMAL QUICK 候补，沿用现行额度顺序、早停、指纹去重和地区并发。

GPT 负责复杂归因与方向决策，简单核验默认交 DSH。熟悉地区稳定后可隔一轮做完整复盘，新地区或新思路用最多两小时的单一范围试点。每轮的选择依据到 [运行配置](../../goal/run_config.json) 查看。

广州默认一次运行一个地区。同一地区按现行槽位可并行多个 category。当前地区的可运行批次收口并清点在途后，再按运行配置的地区顺序推进。

### 常规候选接入广州守护

广州守护配置 `--normal-spec-dir /root/worldquont/data/alphaforge_normal_specs` 后，路线 ④ 可交付单个 D1 NORMAL 批次的 JSON。文件名使用 `<batch_id>.json`，每批最多 8 条，批次地区、Universe、Delay 与实际回测设置一致。上传到该目录下的 `.part` 临时文件，再在同一目录重命名为最终文件。批次 ID 和正式文件保持不变，新的候选使用新的批次 ID。

守护在取下一轮批次前读取清单，空闲时每 300 秒检查一次。确认日志出现 `[RA-INBOX] Loaded`，再用广州 SQLite 核对该批次的发出、完成和未观测数。入队时沿用线上常规额度顺序和地区上限。恢复时仅接着派发未发出的任务，已发出或已收口的条目保留在台账中。

### 地区与 Universe 选择

1. 按 Region、Universe、category 和 Dataset 评估方向。先明确盈利机制、受益与受损的公司、预期信号方向及可能失效的市场结构。检查股票池的行业和单股集中度、有效持仓数、流动性与借券条件。市场指数权重提供背景，Alpha 的实际集中度以持仓和平台检查为准。
2. 启用前读取 BRAIN D1 设置和字段元数据，核对数据类别、覆盖及可用历史。候选地区和 Universe 见 [运行配置](../../goal/run_config.json)。新股票池对照固定字段、表达式和其余设置，只改 Universe。每个股票池分开记录样本量、QUICK 初筛、FULL 硬检、未观测和每百条 FULL 的合格产出。
3. 用同口径结果决定继续或降优先级。样本少的股票池标待验证。早停按 **Region × Universe × Dataset** 生效。低产结论留在已验证的范围，跨地区或换股票池重新验证。

| 备选试点 | 研究什么 | 启用条件 |
| --- | --- | --- |
| USA `TOP3000 / TOP1000` | 同一财报质量或分析师预期信号对公司规模的依赖 | 两个股票池均有同字段覆盖，固定中性化、换手相关设置及表达式。 |
| ASI `MINVOL1M / MINVOL10M` | 同一信号对流动性样本的依赖 | 记录国别覆盖。分别核对 JPN、Robust Sharpe、Robust Returns 和交易成本。 |
| HKG `TOP800 / TOP500` | 同一信号在两个股票池的覆盖与集中度差异 | 先核持仓和行业分布，再挑有字段覆盖的 category。 |

台湾是集中度的例子。MSCI Taiwan Index 在 2026-10-30 的台积电权重为 **54.95%**。这支持检验信号是否集中在单股或半导体行业。BRAIN 本轮返回的 D1 设置没有独立 TWN，研究台湾暴露时先核实可用股票池及覆盖。 [MSCI Taiwan Index](https://www.msci.com/indexes/index/915800/msci-taiwan-index)

EUR/model25 的 FULL 对照 qM510o12 与 kq87JlbL 经 BRAIN 核对同表达式、同其余设置。同日 TOP1200 的 Sharpe 为 **0.57**，TOP2500 为 **2.68**。这个母版适合保留宽池基线。广州历史 KOR/TOP600 的 832 条 QUICK 则没有达到 Sharpe 1.25，现有方向优先级可下调，新 category 需各自验证。

首选 Universe 试点候选为 ASI 的 MINVOL1M 与 MINVOL10M。BRAIN 两个池都返回同一字段 `short_term_regime2_60d_single_quantile_pred`，字段覆盖 95.73%，日期覆盖 62.60%。已有 MINVOL1M 的 FULL 母版可作基线。试点只改 Universe，分别核对原始 2Y、JPN、Robust Sharpe、Robust Returns 和成本检查。

### 按检查项做专项精修

以 FULL 原始检查项建分类。记录母版、Region、Universe、Dataset、检查名、实际值、平台门槛和其他检查状态。一个 Alpha 可同时进入多个失败统计。每轮只挑一个主失败项和一个变量，其余失败项保留，复测时核对原先已通过的检查是否退化。巡检 JSON 的 `full_hard_failures_by_universe` 按原始检查名计数。

| 检查项 | 单变量排查方向 |
| --- | --- |
| `LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO` 或同项返回的 `LOW_ROBUST_UNIVERSE_SHARPE` | 核对稳健池和全池 Sharpe、保留比率及门槛。先排查信号集中在低流动性股票还是特定行业，再选一个平滑或流动性参数验证。 |
| `LOW_ROBUST_UNIVERSE_RETURNS` | 核对稳健池收益缺口、全池收益及换手。优先选其他基础检查已通过的母版，试一个能改善收益保留的变量。 |
| `LOW_ASI_JPN_SHARPE` 或其他国别检查 | 核对该市场字段覆盖、信号方向与分组表现。国别中性化和分组方式分别验证。 |
| `LOW_SUB_UNIVERSE_SHARPE` | 在同一主 Universe 内核实信号是否依赖边缘股票。用子池证据决定是否单试权重、流动性或分组处理。 |
| `LOW_2Y_SHARPE`、`IS_LADDER_SHARPE` | 各用原值。最近两年的失效和 Ladder 分段失效分别定位。 |
| `LOW_SHARPE`、`LOW_FITNESS`、换手、集中权重、成本及可投资性 | 按实际失败名分别归因。先定位信号、持仓或交易成本的短板，再做小样本对照。 |
| SC 或 PC | 按 Stage 4 核对有效相关性回执、数值和池内正交，结合 Margin 排序。 |
| 待判定、结果未观测、平台故障 | 走只读对账，记录指纹及状态。策略失败统计和换向预算只计有检查证据的失败。 |

ASI `MINVOL1M` 的 vRY0Wdva 是收益专项母版。BRAIN 返回的 Robust Returns 为 **4.32% / 4.75%**，Robust Sharpe 和 JPN 均通过。P0Plx9qE 同时失败于 Robust Returns、Robust Sharpe 和 JPN，保留三项失败记录。专项对照以各自的实测检查和当期门槛判定。

### Step 1 · 启动 Codex CLI 主控

使用启动器调用 `codex exec`。默认只输出一行摘要，`--show-prompt` 可查看完整提示。正式启动时，启动器设置 Python 模块路径并保留独立的 CLI 日志。
```powershell
# 预览默认启动
python scripts/ops/launch_alphaforge_v4.py

# 只读验收默认路线和 Codex CLI
python scripts/ops/launch_alphaforge_v4.py --verify
# 验收 Codex CLI 内的 DSH 探测和派单
python scripts/ops/launch_alphaforge_v4.py --verify-dsh

# 正式运行一轮
python scripts/ops/launch_alphaforge_v4.py --region USA --universe TOP3000 --dataset ai_equity_alpha --effort high --execute
```

启动器优先使用 Codex 桌面提供的 CLI，终端可用 `--codex-bin` 显式选择安装路径。每次实际启动的 CLI 日志保存在 `data/alphaforge_v4_runs/`，路线回执追加到 [alphaforge_v4_log.md](alphaforge_v4_log.md)。广州台账或配额只取得旧快照时，记录观测时间，等待当日证据再下发回测。

`--verify-dsh` 和 `--execute` 在本次 CLI 进程中授权 DSH 的绑定、探测和单任务派单。交互会话可审批工具调用，无交互 `codex exec` 需要这三项工具级配置。验收通过时退出码为 0，并输出工具事件中的 job ID、实际模型、状态和 token 用量。失败时输出失败步骤，完整事件保存在日志中。

### Step 2 · Codex CLI 调用 DSH 子代理
1. **绑定并探测**：调用 `dsh_worker_config(enabled=true, mode="hub", escalate_on_failure=false)` 核实 `flash` 绑定为 `dsh-opencode-go/deepseek-v4.1-flash`，再调用 `dsh_worker_probe(tier="flash", provider="dsh-opencode-go", model="deepseek-v4.1-flash")` 确认 `tool_call_verified=true`。
2. **生成带历史经验与失败反馈的自包含简报**：
   ```powershell
   python -m wq_research_v2 forge dsh-brief --region USA --universe TOP3000 --dataset ai_equity_alpha --failure HIGH_PC --goal "只读复核 S3-r34 候选 PC 分布与单轴修复可行性" --evidence "C:\Wq\WorldQuant Brain\docs\agents\CORE_STATE.json,C:\Wq\WorldQuant Brain\docs\agents\OPTIMIZATION_LEDGER.json"
   ```
3. **派单与并发边界**：
   - 启动器用 `dsh_run_worker(tier="flash", effort="high", task=...)` 做单任务阻塞核验，由主控写入台账。
   - 交互会话并发派单最多 **2 组只读研究子代理**（`dsh_spawn_worker(..., allow_concurrent_cwd=true)`）。
   - 每个 DSH 子代理最多 **4 轮对话**，达上限停止派发并保留会话与 job ID / provider / model / token 回执。

### Step 3 · 主控独立验真、Stage-4 自动打标与三主一备清单
1. 主控独立核验 DSH 返回的证据位置、指标与表达式（绝不轻信未验证摘要），用 `ExprValidator` 与 `forge ppa-check` 过关后再推进回测（Stage 1–2 允许 `QUICK`，Stage 3–4 强制 `FULL` 且首轮 1:1 保持 QUICK 参数对齐 `EFF-28`）。
2. 若同一方向连续 **2 批**卡在同一策略瓶颈（排除 `PENDING` / `RESULTS_UNOBSERVED` / 429 / 5xx），立即封存同族候选并写入 `OPTIMIZATION_LEDGER.json` 的 `ineffective_cases`，切换正交数据集。
3. 对通过全部 RA 硬检 + 本地 OS `SC < 0.65` + 池内正交 `< 0.68` + 远程数值 `PC < 0.70` 的候选：
   - 按 `Margin (bp)` 降序自动 `PATCH` 标签 **`Useful`** + 别名 `SC 0.xxx PC 0.xxx`（仅 PC 未过或同簇次优打 **`SC_PASS`**）并在回复中向用户提示；
   - 调用 `python -m wq_research_v2 forge roster --input <today_passed.json>` 编排 **三主一备（3 Primary + 1 Backup）** 人工复核清单供用户网页端手工提交（**严禁自动 `/submit`**）；
   - 将本轮 `[有效]/[无效]` 结论追加至 `docs/agents/OPTIMIZATION_LEDGER.json` 与本路线专属日志 [alphaforge_v4_log.md](alphaforge_v4_log.md)。

---

## 四、严禁事项（与工作区红线一致）

1. **严禁**任何形式的自动 `/alphas/{id}/submit` 或绕过人工复核的自动提交。
2. **严禁**把「三主一备」人工复核清单误当作每日强制定额、PPA/SA 槽位或并发线程数。
3. **严禁**在 `NORMAL < 4,500` 完成前混发 `UNUSED_ALPHA0`，严禁重发已记录为 `COMPLETED_*` / `PENDING_RECONCILE` / `RESULTS_UNOBSERVED` 的指纹。
4. **严禁** DSH 子代理递归派生子代理、修改 `reference/` / `legacy_core/Core/runtime_data/` / `Password/config.yaml` 或覆盖 `COMPLETED_FULL` 行。
5. **严禁** 60 秒高频空转轮询；沿用 3–24 小时任务窗口与最长 4 小时一次的轻量巡检节奏。

---

## 五、知识层增强：本地知识库 MCP 的可复用要点（论坛帖 44557921849623，逐点已验证）

> 来源：论坛帖《进一步增强你的AI检索论坛能力——本地知识库MCP构建（附部分代码）》[原文](https://support.worldquantbrain.com/hc/zh-cn/community/posts/44557921849623)。2026-11-28 用 cnhkmcp（brain_client 认证 + Playwright/Chromium + SSO）读取，正文/评论存 [doc/forum_post_44557921849623.md](../../doc/forum_post_44557921849623.md)，逐点验证表见 [doc/本地知识库MCP_路线4_补充分析_20261128.md](../../doc/本地知识库MCP_路线4_补充分析_20261128.md)。属 AGENTS.md 8:2 的「普通论坛资料（20%）」，仅收录已逐点验证的要点，未实证项一律标 P2 待实测。

1. **极致懒加载（✅ 可直接采纳，零成本）**：MCP/知识服务进程启动阶段严禁同步加载重型依赖（torch / 大模型）；工具首次被调用时才惰性初始化，规避 IDE 的 10s MCP 握手超时误判崩溃。路线④新增 MCP 工具或 forge dsh-brief 简报生成器引入模型/大库时强制遵守。
2. **代码保护切块 + 全文反查（✅ 可直接采纳）**：ExperienceReuser 生成经验卡（≤3.8KB）与 DSH 简报时，含代码/表达式的条目按代码块边界切分、严禁硬切；卡片只放摘要，命中后回读完整原文，避免切片丢代码与上下文。
3. **动态采样防信息茧房（✅ 可参考）**：多候选注入时「前 7 核心命中 + 其余随机扩充」混合，避免只回放同一批历史案例。
4. **双表隔离与优先级（✅ 对齐现有 8:2）**：官方规则与社区经验分表隔离、官方最高优先级；与 config knowledge_priority_80_20 一致，普通论坛资料仅 20% 兜底。
5. **API 优先、浏览器兜底（与 AGENTS 2.4 一致）**：论坛/平台数据查询优先用已知 API 或 MCP；API/MCP 无法完成（如受限社区 Zendesk API 返回 401）时才用 Playwright + SSO 兜底。爬取链路已实证可用（本会话抓取本贴成功；scripts/forum_crawl/ + reference/forum/ 同法产出）。
6. **P2 已全部落地 3/3（2026-11-28 更新）**：① LLM 原子化——`scripts/forum_kb/atomize.py` + `ingest_forum.py`（Antigravity CLI `gemini-3.8-flash-medium`，长帖切段）已完成 265 篇 QA；② 向量层——`build_index.py`（lancedb 0.41 + sentence-transformers 6.3 + torch 2.12 CPU，bge-small-zh 512 维）建双表 `wqb_official_guides`（1,928 块）与 `wqb_forum_experiences`（265 篇），中文 BM25 用 ngram(2,3) 分词；③ MCP 服务——`server.py`（FastMCP）暴露 `search_wqb_official_guidelines` / `search_wqb_forum_experience`，官方准则优先 + 候选池随机采样 + 按 ID 回读原文，`verify_mcp.py` stdio 端到端通过。**Windows 特有坑**：进入 anyio 事件循环后再 import numpy/scipy/torch 会卡死扩展 DLL 加载，故 Windows 在事件循环前预导入重库（≈13s 冷启动），Linux 可 `WQB_KB_PRELOAD=0` 走纯懒加载。

