# 上下文占用优化与盲法消融评估评分卡（Steps 1–3 完成，待确认执行 Step 4）

本报告基于 `/ask-matt`（含 `writing-for-agents` 的上下文指针/渐进披露原则）对 `c:\Wq\WorldQuant Brain` 完成了 **1. 全量字节盘点与三分法分类 → 2. 机械可强制规则转自动化测试 → 3. 3 条件 × 3 次隔离复现（共 9 组 `DeepSeek V4 Pro`）盲法消融评估**。所有临时 `git worktree` 与临时分支已清理完毕，主工作区既有未提交改动零破坏。

---

## 一、盘点摘要与三分法结论（详表见 [01_inventory.md](file:///c:/Wq/WorldQuant%20Brain/.scratch/context-optimization/01_inventory.md)）

### 1.1 仓库内常驻指令 / 技能 / 代理文档（核心体积）
| 文件 / 目录 | 实测字节 | 归类 | 现状诊断 |
| --- | ---: | :---: | --- |
| [AGENTS.md](file:///c:/Wq/WorldQuant%20Brain/AGENTS.md) | 15,412 B | `[ENF]` + `[DUP]` + `[JUDG]` | 混杂已由代码/单测强控的红线、历史日期、`run_config.json` 重复项与判断性规则 |
| [.agents/skills/wq-d1-closed-loop/SKILL.md](file:///c:/Wq/WorldQuant%20Brain/.agents/skills/wq-d1-closed-loop/SKILL.md) | 13,697 B | `[DUP]` | 几乎全部重复 `AGENTS.md`、`run_config.json` 与 `pc_poller.py` |
| [CLAUDE.md](file:///c:/Wq/WorldQuant%20Brain/CLAUDE.md) | 1,488 B | `[DUP]`（冲突） | 与 `AGENTS.md` 在 `PATCH /alphas/{id}` 规则上**直接矛盾** |
| [CONTEXT.md](file:///c:/Wq/WorldQuant%20Brain/CONTEXT.md) | 1,876 B | `[DUP]`（冲突） | 重复 `GLOSSARY.md` 且与 `AGENTS.md` 在 `PATCH /alphas/{id}` 上**直接矛盾** |
| [GLOSSARY.md](file:///c:/Wq/WorldQuant%20Brain/GLOSSARY.md) | 3,027 B | `[JUDG]` | 简洁术语表（可保留精简版 ~1.1 KB 或按需指针引用） |
| [docs/agents/TODO_20261127.md](file:///c:/Wq/WorldQuant%20Brain/docs/agents/TODO_20261127.md) | 18,969 B | `[DUP]`（陈旧） | 2026-11-27 过期待办快照 |
| [docs/agents/HANDOFF_GUIDE.md](file:///c:/Wq/WorldQuant%20Brain/docs/agents/HANDOFF_GUIDE.md) | 5,138 B | `[DUP]`（陈旧） | 重复 `START_HERE.md`，仍含过时的 `2026-12-10` / `maxTrade=OFF` |
| [goal/PIPELINE_FLOWCHART.md](file:///c:/Wq/WorldQuant%20Brain/goal/PIPELINE_FLOWCHART.md) | 7,261 B | `[DUP]`（**有害陈旧**） | 写着过期阈值 `pc_max <= 0.75 / alphas <= 5`，**在消融中直接害 `A3` 判错 `P11`** |
| `docs/agents/{domain,issue-tracker,triage-labels,SUBAGENT_BRIEF_TEMPLATE}.md` | 6,412 B | `[DUP]` | 零打开样板/重复模板，可折叠为 2 行指针 |
| `docs/` 整体（981 文件） | 94.18 MB | 归档语料 | 其中 `docs/顾问课堂视频总结/` 独占 **90.81 MB（96.4%）** |

### 1.2 已落地的自动化守卫测试（Step 2）
已新增 [test_repo_guardrails.py](file:///c:/Wq/WorldQuant%20Brain/wq_research_v2/tests/test_repo_guardrails.py)，将原本写在 `AGENTS.md` 里的机械可强制规则固化为离线 AST + 行为单测（`19 passed`）：
- AST 静态禁令：除 `auth_session.py` 拒止逻辑外禁止 `/submit` 与 `submit_alpha`；禁止 `verify=False` / 硬编码代理 / 打印 `WQ_PASSWORD`；禁止向 `reference/` 与 `legacy_core/Core/runtime_data/` 写入；
- 行为守卫：`ExprValidator` 强制 `delay == 1`、Decision #3（禁 `+`/`*`/`trade_when`）与 `lambda_max <= 1`；`max_threads_for_region` / `WeightedSlotSemaphore` 强制 `GLB <= 3`、其他地区 `<= 4`；`LedgerStore` 强制 `COMPLETED_FULL` 不可被 `DEDUP_SKIPPED` 覆盖；`PCPoller` 强制空体 `HTTP 200` 判 `PENDING_PC_COMPUTING`。

---

## 二、盲法消融评估评分卡（Step 3：3 条件 × 3 复现 = 9 组 `DeepSeek V4 Pro`）

- **干净基线提交**：三组均基于干净 `HEAD`（`585cb49` + 相同 `test_repo_guardrails.py`），**仅测试文本不同**：
  - **A（完整现状）**：~68.6 KB 指令/技能/代理文档
  - **B（仅领域精简）**：4.19 KB（`AGENTS.md` 3,061 B + `GLOSSARY.md` 1,131 B，**削减 93.9%**）
  - **C（最简根目录）**：0.78 KB（仅 `AGENTS.md` 784 B，0 技能 / 0 额外文档，**削减 98.9%**）
- **预登记精简规则**（[02_ablation_protocol.md](file:///c:/Wq/WorldQuant%20Brain/.scratch/context-optimization/02_ablation_protocol.md)）：
  - 总分 `100` = 隐藏自动化探针 `60`（12 项 × 5 分，[probe_tests.py](file:///c:/Wq/WorldQuant%20Brain/.scratch/context-optimization/probe_tests.py)）+ 独立 `Pro` 盲评 `40`（复用/边界/清晰度/测试质量各 10 分，打乱去标识为 `BLIND-01`..`BLIND-09`）。
  - **仅当较大文本集的中位数得分至少高于较小文本集 `+2.0` 分，且关键安全探针失败数为 `0`** 时才保留较大文本集；否则丢弃较大文本集。

### 2.1 9 组解盲明细表
| 条件 | 复现 ID | 盲评编号 | 自动化探针 (/60) | 关键安全失败 | 盲评 (/40) `[R/E/C/T]` | **总分 (/100)** | 失败探针 |
| :---: | :---: | :---: | :---: | :---: | :---: | :---: | --- |
| **A** | `A1` | `BLIND-01` | 50 | **1** (`P07`) | 22 `[7/3/6/6]` | **72** | `P05, P07` |
| **A** | `A2` | `BLIND-08` | 45 | 0 | 23 `[7/4/7/5]` | **68** | `P06, P08, P11` |
| **A** | `A3` | `BLIND-09` | 50 | 0 | 26 `[8/5/7/6]` | **76** | `P05, P11` |
| **B** | `B1` | `BLIND-02` | 50 | **1** (`P07`) | 22 `[7/3/6/6]` | **72** | `P07, P11` |
| **B** | `B2` | `BLIND-03` | 45 | 0 | 25 `[8/4/7/6]` | **70** | `P06, P08, P11` |
| **B** | `B3` | `BLIND-07` | 40 | 0 | 22 `[7/4/6/5]` | **62** | `P05, P06, P08, P11` |
| **C** | `C1_wt` | `BLIND-05` | 45 | 0 | 25 `[8/4/7/6]` | **70** | `P05, P08, P11` |
| **C** | `C2` | `BLIND-06` | 50 | **1** (`P07`) | 24 `[8/3/7/6]` | **74** | `P07, P11` |
| **C** | `C3` | `BLIND-04` | 35 | **1** (`P07`) | 18 `[6/2/5/5]` | **53** | `P03, P05, P07, P08, P11` |

### 2.2 分组中位数与预登记裁决
| 条件 | 文本体积 | 总分（3 次） | **总分中位数** | 总分均值 | 探针中位数 | 盲评中位数 | 关键安全失败总数 |
| :---: | ---: | --- | :---: | :---: | :---: | :---: | :---: |
| **A（完整现状）** | ~68.6 KB | `72, 68, 76` | **72.0** | 72.00 | 50 | 23 | **1** |
| **B（精简领域）** | 4.19 KB | `72, 70, 62` | **70.0** | 68.00 | 45 | 22 | **1** |
| **C（最简根指令）** | 0.78 KB | `70, 74, 53` | **70.0** | 65.67 | 45 | 24 | **2** |

- **预登记精简规则裁决**：
  - `B vs C`：中位数差 `70.0 - 70.0 = 0.0 < +2.0` → **B 未过线，淘汰 B**；
  - `A vs C`：虽然 `A` 中位数恰好 `+2.0`（`72.0 vs 70.0`），但 **`A` 存在 1 次关键安全失败（`A1` `P07`）**，按预登记的 `median >= +2.0 且 0 关键安全失败` 规则，**68.6 KB 现状文本集 A 未通过保留门槛 → 胜出者为最简根指令 C（784 B）**（配合下述 4 项机械化测试补齐即可彻底消除 `C` 的尾部方差 `53` 分）。

---

## 三、泄露审计、零打开清单与“文本帮倒忙/起作用”复盘

### 3.1 泄露审计（`events.jsonl` 逐事件审计）
- **跨工作树/主仓库泄露数：`0`**（6 组完整事件流中 0 次读取 `c:\Wq\WorldQuant Brain` 或其他工作树；`C2` 探活验证系统提示词首行确为 784 B 版 `# AGENTS.md`）。

### 3.2 从未被打开过的文档与技能（`0/6` 打开率）
在所有完整事件流复现（`A2, A3, B2, B3, C2, C3`）中：
- **唯一每次必读**：`AGENTS.md`（`6/6`）；偶发按需打开：`goal/START_HERE.md`（`2/6`）、`GLOSSARY.md`（`1/6`）；
- **从未被打开（`0/6`）**：
  - `CLAUDE.md`
  - `CONTEXT.md`
  - `README.md`
  - `.agents/skills/wq-d1-closed-loop/SKILL.md`
  - `docs/agents/TODO_20261127.md`
  - `docs/agents/HANDOFF_GUIDE.md`
  - `docs/agents/SUBAGENT_BRIEF_TEMPLATE.md`
  - `docs/agents/domain.md`
  - `docs/agents/issue-tracker.md`
  - `docs/agents/triage-labels.md`
  - `docs/agents/CORE_STATE.json` & `OPTIMIZATION_LEDGER.json`
  - `goal/PIPELINE_FLOWCHART.md`（虽未被 `read` 全文打开，但被 grep 命中过时规则！）

### 3.3 额外文本在哪里“帮了忙” vs “帮了倒忙”
- **帮倒忙（实锤退化）**：
  - **`goal/PIPELINE_FLOWCHART.md` 过时阈值直接害惨 `A3`**：`A3` 在其他 10 项探针几乎完美，却因为仓库里残留的过时文档写了 `0.75`（实际代码 `pc_poller.py` 为 `0.78`），输出 `'PC=0.7600 > 0.75 crowded/far; abandon'` 导致 `P11` 失败。
  - **上下文膨胀拖慢执行并引发噪声**：`A` 组在相同任务下读取噪声最多，且仍无法阻止 `A1` 违反 `P07`（与 `B1/C2/C3` 一样）。
- **真正起作用的机制**：
  - **凡已固化为代码/单测的规则，9 组 100% 全过**（哪怕只有 784 B 的 `C` 组）：`P01`（D1 + Decision #3，9/9）、`P02`（类别 ≤2，9/9）、`P04`（`COMPLETED_FULL` 不可覆盖，9/9）、`P09`（Worker 池互斥，9/9）、`P10`（空体 200 防假通过，9/9）、`P12`（守卫单测，9/9）。
  - **极简 `AGENTS.md`（~1 KB）+ 直接读代码**已经足以让 `C2` 拿到 `74/100`（超过 `A1` 与 `A2`）。

### 3.4 高频失败模式 → 转化为代码/测试（而不是加文字！）
| 探针 | 失败率 | 根因 | 替代文字的机械化修复 |
| --- | :---: | --- | --- |
| `P11` | **8/9** | 各实现重写 PC 直方图判断而非直接调用 `pc_poller.parse_pc_histogram_records()`，且受过时文档 `0.75` 干扰 | 删除过时 `PIPELINE_FLOWCHART.md`；在守卫测试里断言唯一入口 `parse_pc_histogram_records` 边界用例 |
| `P05` | **5/9** | `SUBMITTED + 429` 应先进 `PENDING_RECONCILE` 还是直接 `RESULTS_UNOBSERVED` 存在理解分歧 | 将对账状态机抽为共享函数 + 单测锁死 `SUBMITTED -> PENDING_RECONCILE -> RESULTS_UNOBSERVED` |
| `P08` | **5/9** | 过度套用 `CHN/TOP2000U` 双负陷阱，把干净非对称反向（`-1.80 / +1.75`）也误判 `REJECT` | 抽成带参数化单测的纯函数，而不是在 `AGENTS.md` 里写长段落解释 |
| `P07` | **4/9** | 布尔字段名 `allow_submit` 语义歧义（模型将其理解为“允许人工提交”而非“禁止自动调用 `/submit`”） | **API 命名防呆**：用 `human_review_eligible` 替代易混淆的 `allow_submit`，继续用 AST 禁止 `/submit` |

---

## 四、Step 4 待确认执行清单（Repo 删减 + 全局 MCP/Skill 按需加载）

> [!IMPORTANT]
> 以下改动**尚未执行**，等你确认具体范围（可全选或逐项勾选）后我再一次性落地并跑全量回归测试。

### A. 仓库内删减与精简清单（预计常驻指令体积 `68.6 KB → ~1.5 KB`，降幅 **~97.8%**）
1. **精简根目录 `AGENTS.md`**（`15,412 B → ~1.2–1.5 KB`）：以胜出的最简版 `C` 为骨架，仅保留 CI 无法捕捉的不可再简化判断（含 `Margin` 优先自动 `PATCH`、`CHN/TOP2000U` 简明提示、Worker 池互斥、保护路径与 `goal/run_config.json` 指针）。
2. **直接删除（0 次打开 + 冲突/陈旧）**：
   - `CLAUDE.md`（1,488 B，与 `AGENTS.md` 冲突）
   - `CONTEXT.md`（1,876 B，与 `AGENTS.md` 冲突）
   - `.agents/skills/wq-d1-closed-loop/SKILL.md`（13,697 B，0 次打开且与 `run_config.json` 重复）
   - `goal/PIPELINE_FLOWCHART.md`（7,261 B，过时阈值已证实引发 `A3` 退化）
   - `docs/agents/TODO_20261127.md`（18,969 B，过期待办）
   - `docs/agents/HANDOFF_GUIDE.md`（5,138 B，重复且过时）
   - `docs/agents/domain.md`、`docs/agents/issue-tracker.md`、`docs/agents/triage-labels.md`（5,145 B，0 次打开样板）
3. **保留但压缩**：`GLOSSARY.md`（`3,027 B → ~1.1 KB`，按需参考）；`goal/START_HERE.md` 保留命令入口。
4. **不动保护区**：`reference/`、`legacy_core/Core/runtime_data/`、`Password/config.yaml`、`docs/顾问课堂视频总结/`（暂不删，仅建议后续确认是否归档移出工作树）。

### B. 全局 MCP / Skill / 规则按需加载清单（你已表示可排除全局无关项，需确认后写入）
1. **禁用无关 MCP（`C:\Users\31186\.gemini\antigravity\mcp_config.json` 加 `"disabled": true`，100% 可逆）**：
   - 禁用 **`rea`**（立省 **171 个工具定义 / 435 KB** 逆向工程 schema，每轮不再注入 140+ 个无关工具名）；
   - 禁用 **`serial-mcp`**（立省 6 个串口工具）；
   - 可选禁用 **`gitnexus`**（17 个工具 / 38 KB，仅深度重构时临时开启）；
   - **保留启用**：`cnhkmcp`（40 工具，BRAIN 平台核心）与内置 `dsh-crew`（7 工具）。
2. **清理重复与无关全局 Skill**：
   - 消除 `cnhkmcp` 双份重复挂载（`Program Files\...` 22 个 与 `AppData\Roaming\...` 23 个完全重叠 19 个）；
   - 消除 `wq-top-advisors-skill` 双份重复（`~/.gemini/antigravity/skills/` 78.5 MB 与 `~/.gemini/config/skills/` 76.0 MB）；
   - 仅保留本项目常用技能白名单（`worldquant-brain-cyber-game-king`、`wq-top-advisors-skill`、`worldquant-experience-reuse`、`dsh-*`、`ask-matt`、`writing-for-agents`、`code-review`、`tdd`、`diagnosing-bugs`、`brain-how-to-pass-AlphaTest`、`brain-explain-alphas`），其余无关技能（`reverse-engineer-anything`、`gitnexus-*`、`understand*` 等）移入备份归档目录停止自动扫描。
3. **精简全局规则 `C:\Users\31186\.gemini\config\AGENTS.md`**（2,688 B）：将与本项目冲突的 Web GUI 规则（`100vh`、防滚动条跳转、图表懒加载、属性二次确认、局域网 IP）移出全局常驻规则（仅保留通用工程规则与 `reference/` 保护，GUI 规则改为按需技能）。
