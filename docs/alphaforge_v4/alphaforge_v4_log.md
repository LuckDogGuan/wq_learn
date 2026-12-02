# 路线 ④：锻造闭环路径（AlphaForge AGY-DSH v4.0）专属运行日志

> **日志标识**：`[TRACK:alphaforge_agy_dsh_v4]`  
> **配套配置**：[alphaforge_v4_config.json](alphaforge_v4_config.json) · **标准 SOP**：[ALPHAFORGE_V4_WORKFLOW.md](ALPHAFORGE_V4_WORKFLOW.md)  
> **规则**：本日志仅记录路线 ④ 的启动回执、P0 预检/漏斗核对、DSH 子代理派单回执（job ID / provider / model / status / tokens）、失败反馈与换向判定、以及三主一备人工复核清单。全局可复用 `[有效]/[无效]` 经验同步写回 [OPTIMIZATION_LEDGER.json](../agents/OPTIMIZATION_LEDGER.json) 以供四条路线共享复用。

---

## 2026-11-28 · 路线 ④ 初始化建档

- `[TRACK:alphaforge_agy_dsh_v4]` **初始化完成**：基于路线 ① 冻结基线（`baseline_v1`）与 [doc/ALPHAFORGE_WORKFLOW_REVIEW_20261128.md](../../doc/ALPHAFORGE_WORKFLOW_REVIEW_20261128.md) 完成路线 ④ 建档与工程落地。
- **已落盘模块**：
  - 历史经验复用引擎：`wq_research_v2/src/wq_research_v2/experience_reuser.py`（接入 `OPTIMIZATION_LEDGER.json`、`reusable_experience_rules.json`、`sc_pass_pc_rescue_queue.json`、`worldquant-experience-reuse/references/rules.jsonl`）
  - 路线 ④ 核心门禁/漏斗/反馈/3+1 清单与编排：`wq_research_v2/src/wq_research_v2/alphaforge_v4.py`
  - 统一 CLI 子命令：`python -m wq_research_v2 forge {experience|preflight|funnel|ppa-check|dsh-brief|agy-cmd|roster}`
  - Antigravity CLI 启动器：`scripts/ops/launch_alphaforge_v4.py`（默认 dry-run，检测到 `agy.exe` 后可 `--execute`）
- **当前状态**：`READY_FOR_MANUAL_LAUNCH`（不干扰广州正在运行的路线 ② `multi_region_matrix_v2` 主守护进程）。

## 2026-11-28 16:52 CST · 默认路线与 Codex CLI 只读验收

- `[TRACK:alphaforge_agy_dsh_v4]` 路线 ④ 已设为仓库启动默认，主控切为 Codex CLI。启动器优先选桌面随附版本。PATH 上的 0.133.0 对默认模型和 `gpt-5.4-mini` 均报 `model_not_in_accessible_catalog`。
- [V] 桌面 CLI 0.171.0-alpha.13.2 使用 `gpt-6.2-sol` 读出默认路线及 EFF-29／INEFF-38，退出码 0，回执 `ALPHAFORGE_VERIFY_OK`。原始日志 `data/alphaforge_v4_runs/20261128T085100.561157Z.log`。
- [V][U] `--verify-dsh` 读到相同启动摘要，内层 `dsh_worker_config` 需要审批，当前策略 `never`，退出码 1。该次没有 probe 或 worker 回执。原始日志 `data/alphaforge_v4_runs/20261128T085206.725241Z.log`。
- [V] 外层 Codex 会话已完成 DSH 探测和独立任务。Job `hub-11-mx05snxj`，session `session-83f26c14-a6ff-4496-a3f0-c6f304d53ac8`，`dsh-opencode-go/deepseek-v4.1-flash`，`done`，输入 5754／输出 3318 tokens。仅复核既有案例；子代理实际读了 3 次，超出简报的 2 次上限。
- [V] Antigravity 默认与轻量模型均返回个人额度 HTTP 429。保留原始日志 `20261128T084103.254276Z.log` 与 `20261128T084354.698669Z.log`。
- [V][U] EFF-29/30 的 USA RAM 把 ≥0.70 PC 碰撞从 1,080 降至 1，但原始 2Y 0.77→0.55。INEFF-38/39 各 8 条 FULL 均无 RA 硬检通过，USA 4 条官方判定仍待定且已观察指标低于门槛。广州允许的只读尾日志显示估计进度 696/4500，实时额度值未观测。下一轮从现有 ASI 常规队列选择新种子，仅切 QUICK→FULL，核对 2Y、Fitness、JPN、Robust。r37 未观测指纹保留。本轮新回测、打标、提交均为 0。

## 2026-11-28 17:07 CST · Codex CLI 内部 DSH 验收

- [V] 原命令复现 `dsh_worker_config` 需要审批，而非交互 CLI 的全局审批策略为 `never`。同一 CLI 只给该工具加进程级授权后，返回 `mode=hub`、`hub_reachable=true`。原始日志 `20261128T090157.279455Z.log` 和 `dsh-approval-probe-20261128.jsonl`。
- [V] 三步工具授权后，首次派单 `hub-12-mx06pnyf` 虽返回 `done`，实际读取 0 次。该 worker 通过终端读取文件，简报禁止终端，验收退出 1。原始日志 `20261128T090440.765411Z.log`。
- [V] `python scripts/ops/launch_alphaforge_v4.py --verify-dsh` 退出 0。结构化事件依次记录绑定成功、`tool_call_verified=true` 和 Job `hub-13-mx06roht`（session `session-60dcdf89-0bd6-4cb8-864d-82fa60d3a1a8`），`dsh-opencode-go/deepseek-v4.1-flash`，`done`，输入 1386／输出 116 tokens。Worker 执行 1 次指定只读命令，回传 `alphaforge_agy_dsh_v4`。原始日志 `data/alphaforge_v4_runs/20261128T090616.194098Z.log`。

## 2026-11-28 17:28 CST · 知识层补充：本地知识库 MCP 帖子逐点验证

- `[TRACK:alphaforge_agy_dsh_v4]` 按用户要求用 cnhkmcp 读取论坛帖 44557921849623《进一步增强你的AI检索论坛能力——本地知识库MCP构建（附部分代码）》：brain_client Basic 认证成功（has_jwt=true），Playwright/Chromium + /hc/zh-cn/signin SSO 后抓取正文 9007 字、2 评论、4 图，落盘 doc/forum_post_44557921849623.md/.json。Zendesk 社区 API 直读返回 401（受限社区），故走 cnhkmcp Playwright 兜底（符合 AGENTS 2.4「API 优先、浏览器兜底」）。
- 逐点验证与可直接采纳要点见 doc/本地知识库MCP_路线4_补充分析_20261128.md；WORKFLOW 新增「五、知识层增强」：可直接采纳「极致懒加载 / 代码保护切块+全文反查 / 动态采样 / 双表隔离 / API 优先」，LanceDB+BGE 向量层与 LLM QA 标 P2 待实测。本轮 0 回测、0 打标、0 提交。

## 2026-11-28 17:52 CST · 知识层 P2 落地：LLM 原子化 + 向量库

- `[TRACK:alphaforge_agy_dsh_v4]` 按用户要求落地两个 P2 项：① **LLM 原子化**——旧 `gemini` npm CLI 已弃用（IneligibleTierError），改用 Antigravity CLI `agy.exe`（1.5.19）的 `gemini-3.8-flash-medium`；脚本 `scripts/forum_kb/atomize.py` 把帖子 44557921849623 原子化为 8 对 QA（`data/forum_kb/qa/44557921849623.qa.md`）。② **向量库**——已装 `lancedb 0.41.0` + `sentence-transformers 6.3.0` + `torch 2.12.0+cpu`；`BAAI/bge-small-zh-v1.5`（512 维，CPU 0.1s/篇）嵌入 + LanceDB `wqb_forum_experiences` 表（含 FTS 倒排索引）+ 混合检索 `search(query_type="hybrid").text(q).vector(qv)` 验证通过（`scripts/forum_kb/build_index.py`）。本轮 0 回测、0 打标、0 提交。

## 2026-11-28 19:40 CST · 知识层 P2 收口 3/3：Top100 全量原子化 + 官方双表 + FastMCP 双工具

- `[TRACK:alphaforge_agy_dsh_v4]` 按用户要求继续 P2 剩余 1/3 并推 GitHub：① **批量原子化**——新增 `ingest_forum.py`（并发 6、断点续跑、失败重试），`reference/forum/top100_2026Q4` 全量 264 篇 + 原帖 1 篇 = **265 篇 QA**；首轮 15 篇因 Windows 命令行 32K 上限报 `WinError 206`，改为长帖按段落切段再合并（`MAX_INPUT_CHARS=18_000`）后全部补齐。② **官方层入库**——新增 `ingest_official.py`（代码保护切块；管理员帖限 10 块/篇、跳过 >300KB 合辑），`wqb_official_guides` **1,928 块**（官方准则 92 + 管理员帖 1,836）。③ **MCP 服务**——新增 `server.py`（FastMCP stdio）：`search_wqb_official_guidelines`（先官方准则后管理员帖、注入当日日期）、`search_wqb_forum_experience`（候选池 30 → 前 7 核心 + 随机采样 → 按帖子 ID 回读 `reference/forum` 原文），`verify_mcp.py` 端到端通过（握手 + 两工具命中 + 7 篇全文反查）。
- 三个实测坑已写进 `scripts/forum_kb/README.md`：LanceDB 0.41 `table_names()→list_tables()` / `create_fts_index→create_index(FTS)`；默认 simple 分词器中文 BM25 零命中 → `FTS(base_tokenizer="ngram", 2~3)`；**Windows 进入 anyio 事件循环后再 import numpy/scipy/torch 永久卡死扩展 DLL 加载** → Windows 在事件循环前预导入重库（≈13s 冷启动），Linux/macOS `WQB_KB_PRELOAD=0` 纯懒加载。
- 单测 `scripts/forum_kb/tests` **15 passed**（切块/QA 校验/长帖切段合并/批量计划/MCP 装配/AST 懒加载红线），`wq_research_v2/tests` 77 passed 无回归。本轮 0 回测、0 打标、0 提交；LanceDB 与 QA 产物在 `data/`（gitignore），入库仅代码与文档。

## 2026-11-28 23:27 CST · 三小时巡检产出复核

- [V] Forge handoff 指向路线 ④，最新检查快照为 21:14:48。广州实际批量执行日志标识为 `multi_region_matrix_v2`。该快照在纽约平台日 11 月 28 日记 1,856 条完成，其中 16 FULL，96 条未观测另计。广州守护随后报 1,944 条日进度，常规队列在 1,904/4,500 条时耗尽并开始休眠。BRAIN 从快照切点后返回 88 条 KOR QUICK，其中 6 条 Sharpe ≥0.80、0 条 ≥1.25。广州 MCP 自动审批拒绝本轮 SQLite 查询，更新后的精确额度和待判定数待核。
- [V][C] EFF-33 原始 CLI 日志确认 `hub-13-mx06roht` 实际读取一次。EFF-34 对 `akRPAAox` 复核 BRAIN SC 0.2104 和非空生产直方图 PC 0.6359，≥0.70 桶为 0，四项 RA 检查失败。部署后跨纽约日的实跑仍待验证。
- [V] BRAIN 明细确认 EFF-35 / INEFF-42 三组各三条同式 QUICK 对照仅变中性化。RAM 切 SUBINDUSTRY 后 2Y、Margin 均升，换手均降，三组 2Y 最高 0.26。CROWDING 三组总体 Sharpe 均降。该窗 USA AIEQ V2 巡检计数为 368 条，55 条达 0.80、7 条达 1.25，48 条双支内 0 条达 1.25。7 个 ID 逐条复核，Fitness 0.65–0.78，原始 `LOW_2Y_SHARPE` −0.73–0.26。INEFF-41 同式反转的 Sharpe 1.37→−1.37、原始 2Y −0.36→0.36。INEFF-43 由守护原始日志确认 EUR/news85 为 0/72、USA/other596 为 0/64，均已早停。
- [V] DSH 绑定与探测成功。`hub-17-mx0k9rm0`（`session-489fb6eb-fcd4-4da3-98ec-9cee27dd9ebe`），`dsh-opencode-go/deepseek-v4.1-flash`，Hub / flash / high / done。北京时间 23:24:35–23:26:10，一轮，4 次工具调用，输入 20,466、输出 9,919、推理 0 tokens。复核了案例计数和 T03 代码，历史行取 `checks_json` 原始 `LOW_2Y_SHARPE`。
- [C] 下一轮建议只用历史 D1 QUICK 结果比较精修候选的 Sharpe 下限 1.25 与 1.10，两组均固定原始 2Y ≥1.58、Fitness ≥0.75。`MPgKokKz` 的平台原始值为 Sharpe 1.10、2Y 1.72、Fitness 0.77，适合作为检查筛选规则的样例。候选的实际 FULL 转化待验。本轮追加巡检回执，新增回测、标签、提交均为 0。

## 2026-11-29 00:00 CST · 巡检与常规候补更新

- [V][C] 广州只读台账近七个纽约日按原始 LOW_2Y_SHARPE ≥1.58、Fitness ≥0.75 重筛。Sharpe 1.25 组按 EUR/USA/ASI/KOR 为 43/8/101/0。把下限放到 1.10 后分别多 1/1/0/1 个去重母版，总数 152→155。新增为 xAlwe16b、QPWqKVO5、MPgKokKz，均无同参 FULL 配对。保留离线对照口径，实际晋级效果待验。
- [V] 保存广州原始快照 `data/alphaforge_v4_runs/inspect-20261129T000035729.json`。纽约日 11 月 28 日共完成 1,944 条，EUR/USA/ASI/KOR 分别 192/712/616/424。最近三小时每小时完成数分别 0/0/0/34.67，上一段为 29.33/152/26.67/101.33。快照的当日活动队列均已耗尽，跨日遗留单列。最近三小时没有 FULL，硬检转化率不适用。
- [V] 常规候补为 USA/TOP3000/model31 会计质量与 ASI/MINVOL1M/multifactor_return_pred 替代因子，各 256 条 D1 QUICK。BRAIN 核验 16 个 MATRIX 字段的覆盖、日期覆盖、AlphaCount，广州核对 512 个指纹无既有任务，并完成 AST 校验。按地区原常规队列耗尽后接续。广州守护 00:01:28 重启为 active，启动载入 64 批候补。原远端文件备份于 /root/worldquont/data/ops-backup-ra-20261129.JsmK3M。
- [V] WorldQuant D1 每三小时闭环巡检已更新为 ACTIVE。回读确认原频率、模型、强度和项目配置一致。巡检同时记录地区产能、异常状态、每百条已完成 FULL 的已核硬检通过数、平台确认新增 Useful 数，以及两档离线筛选结果。
- [V] 北京时间 00:06:58，广州台账确认候补已完成 USA 32 条、ASI 8 条，均为 NORMAL QUICK。另有 USA 16 条和 ASI 8 条在途。
- [V] 定时任务已刷新 GPT 主控复杂任务、DSH 默认核验的分工。熟悉地区连续两次轻检稳定后，完整复盘最多间隔六小时，每三小时继续轻检。新地区或新想法可用最多两小时试点，先确认熟悉地区的队列、额度及并发有余量。
- [V] DSH `hub-18-mx0lrdlt` 使用 `dsh-opencode-go/deepseek-v4.1-flash` 完成只读复核，2 次工具调用，输入 10,133、输出 2,501 tokens。回执独立核对了四区累计、离线新增母版和试点时长。仓库 79 项测试、Python AST 和技能校验均通过。

## 2026-11-29 01:41 CST · 单地区执行默认规则

- [V] 默认按 EUR → USA → ASI → KOR 推进，一次只运行一个地区。同一地区可以在现行槽位内跑多个 category，按 category 记录进度和早停结论。规则写入 AGENTS、运行配置、闭环技能及定时提示。
- [V] 79 项测试通过。广州验证了单地区窗口和同地区多数据集的选择顺序，当日 0 在途及待对账后重启。守护状态 active，启动日志确认 `region_policy=SINGLE_REGION`。原服务文件保留于 /root/worldquont/data/ops-backup-ra-single-region.zeYDWD。台账当日 NORMAL 完成 2,416 条，当前存量常规队列已耗尽。
- [V] 通过现有定时任务提前触发一轮。北京时间 01:42:31 的本机自动化事件确认 `worldquant-d1` 已启动，会话 `01a22340-5b44-75f1-8d4b-bda1a7201681`。首轮启动后恢复每三小时原调度，回读确认提示、项目、模型和 ACTIVE 状态。

## 2026-11-29 01:51 CST · 地区选择和专项精修规则

- [V] BRAIN 核验 D1 候选 Region/Universe。新增 HKG、DEU、GBR、IND、AMR、CHN 到试点备选。EUR/model25 的 qM510o12 与 kq87JlbL 同日表达式、除 Universe 外的设置一致。TOP1200 与 TOP2500 的 Sharpe 为 0.57 与 2.68，原始 2Y 为 0.60 与 2.84。ASI/MINVOL1M、MINVOL10M 的候选字段覆盖 0.9573、日期覆盖 0.626。试点效果待运行验证。
- [V] ASI/MINVOL1M 的 vRY0Wdva 仅明确 FAIL Robust Returns，实际 0.0432、门槛 0.0475。其 JPN 和 Robust Sharpe 均 PASS。P0Plx9qE 三项分别 FAIL。巡检按 Universe 记录原始失败名。技术未观测继续单列。
- [V] 广州收到早停坐标补丁，备份 /root/worldquont/data/ops-backup-ra-universe.nq6ZG3。线上只读验证 EUR/news85 的 TOP2500 为 72 条且早停，TOP1200 为 0 条且未触发早停。确认当前无在途和待对账后于 01:51:26 重启并回读 active。定时任务已更新并回读原频率。
- [V] DSH `hub-21-mx0pi0oh`，`dsh-opencode-go/deepseek-v4.1-flash`，3 次工具调用，输入 16,546、输出 4,758 tokens。复核了备选、Universe 早停范围及原始失败名，发现 IND/AMR 备用映射缺项，已补齐。79 项测试通过，未新增试点回测。



## 2026-11-29 00:20 CST · 三小时完整巡检

- [V] 广州快照截止北京时间 11-29 00:15:28，纽约 11-28 11:15:28。当前窗为北京时间 11-28 21:15:28 至 11-29 00:15:28，上一窗为 11-28 18:15:28 至 21:15:28。原始 JSON 为 `guangzhou_review_20261129_001527_7397895_BJT.json`，同名 `_queues`、`_validation`、`_platform_dsh` 位于 `data/alphaforge_v4_runs/`。使用仓库 Python 入口完成 Forge handoff，复核上轮 EFF-35、INEFF-41–43 的已有实跑证据，INEFF-40 实际换日待 11-29 13:00。
- [V] 当天 2,064 完成（NORMAL 16 FULL + 2,008 QUICK，Alpha0 40 QUICK）。当前窗 208 条 D1 NORMAL QUICK、208 个唯一指纹，禁用算子和设置偏差均为 0。上一窗 776 条同模式。当天 96 条未观测，本窗新增 0，保留已对账指纹。HTTP 201 配额头 00:13:56 余 3,194/5,000，reset 45,964 秒，台账当天 0 条 429。

| 地区 | 今日 NORMAL FULL/QUICK | 今日 Alpha0 FULL/QUICK | 今日排队/在途/待对账/未观测 | 跨日排队/在途 | 本窗 QUICK/FULL | 前窗 QUICK/FULL | 本窗/前窗每小时完成 | 本窗 QUICK ≥0.80/≥1.25 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| EUR | 0/192 | 0/0 | 0/0/0/0 | 104/55 | 0/0 | 40/0 | 0/13.33 | 0/0 |
| USA | 8/784 | 0/0 | 0/0/0/16 | 24/16 | 80/0 | 392/0 | 26.67/130.67 | 7/0 |
| ASI | 8/624 | 0/24 | 0/8/0/56 | 0/16 | 40/0 | 48/0 | 13.33/16.00 | 2/0 |
| KOR | 0/408 | 0/16 | 0/0/0/24 | 0/32 | 88/0 | 296/0 | 29.33/98.67 | 6/0 |

- [V] 截止时唯一当日活动是在途 ASI 8 条，最老 00:13:56，约 92 秒。跨日共 247 条账面遗留（128 排队、119 在途、0 待对账），最老为 EUR 11-25 18:18:03 提交的 FULL。EUR 当前无可运行常规项。KOR model109 最后一批 21:59:55 完成，守护在 1,904 NORMAL 时因队列断档休眠 300 秒一轮。00:01:28 启动后 active，线上 4 总槽、EUR:2/USA:2/ASI:1/KOR:1、MemoryMax 512 MiB，仍在 NORMAL，门槛 4,500。本轮低速对应常规供给中断及候补刚接续，ASI 当日在途尚无长时间卡住证据。
- [V] 启动日志载入 64 批候补，既有装载验收每区 32 批、256 条。USA 会计候补 00:02:16 首发，ASI 原常规最后 8 条完成后 00:04:32 首发替代因子候补。00:19:33 各自已完成 104/48 条，达 0.80 为 11/4、达 1.25 为 0/1，已物化排队 40/32、在途 16/8。服务日志暂无两条候补早停。较强的 ASI `qM5nZoXE` 在 00:15:38 完成，平台 Sharpe 1.38、Fitness 0.73、原始 2Y 0.68，未到精修观察条件。USA `78GxE0JZ→N1Kn9OOL` 同式只切中性化，Sharpe 1.06→1.18、Fitness 0.47→0.59、Margin 12.56→16.16bp，2Y 1.47→1.28，双方三项基础 FAIL。记 EFF-36、INEFF-44。
- [V][U] 本窗无 FULL，每百条 FULL 已核硬检通过率不适用。BRAIN 按创建口径获 208 个唯一 IS、0 OS。与台账完成口径匹配 200 个 ID。台账独有 8 个 ASI ID 于 11-28 17:53:48 已创建，00:04:32 记完成，已逐 ID 回查。平台独有 8 个 ASI ID 00:15:27 创建、00:15:38 落账。窗口内已核的新建或新完成 Alpha 中新增 Useful 为 0，既有 Alpha 全账户改标指标待定，BRAIN `order=-dateModified` 对 IS/OS 均 HTTP 400。
- [V][U] 七个纽约日（11-22 至 11-28 截止）按原始 LOW_2Y_SHARPE ≥1.58、Fitness ≥0.75，独立 SQL 复算。EUR、USA、ASI、KOR 的去重母版从 Sharpe≥1.25 的 43/8/101/0 变为 ≥1.10 的 44/9/101/1。新增 `xAlwe16b`、`QPWqKVO5`、`MPgKokKz` 已逐一核验平台原始 2Y 2.32、1.75、1.72。两档各区已有同参 FULL 与已核硬检通过均为 0，实际晋级效果待验。
- [V] DSH `hub-19-mx0m3r2y`（`session-f2914c66-0823-41fa-87a5-43cd8c90d61c`），`dsh-opencode-go/deepseek-v4.1-flash`，Hub / flash / high / done。绑定与 probe 成功，00:15:53–00:17:47，一轮，输入 25,584、输出 9,618、推理 0 tokens，8 次工具调用（简报为 6）。独立核对两窗、跨日和离线口径。候补实际运行由主 Agent 补证。
- [C] 00:20–03:20 沿既有 USA 会计质量、ASI 替代因子两条常规候补，复核两档正向命中、未观测和早停。EUR/KOR 暂空闲。巡检额外回测、PATCH 和 submit 均为 0。

## 2026-11-29 01:43 CST · 常规候补收口巡检

- [V] 北京时间 11-29 01:43:12（纽约 11-28 12:43:12）广州 SQLite 只读快照为 `data/alphaforge_v4_runs/guangzhou_review_20261129_014311_9693238_BJT.json`，同名 `_queues`、`_platform_dsh`、`_candidates` 保存批次、平台和候选证据。两段等长窗为北京时间 11-28 19:43:12–22:43:12 和 22:43:12–11-29 01:43:12。Forge handoff 通过仓库 Python 入口执行，并复核 EFF-36、INEFF-44，BRAIN 同式仅变中性化和指标一致。
- [V] 纽约 11-28 台账累计 2,456 完成，NORMAL 2,416（16 FULL、2,400 QUICK），Alpha0 40 QUICK。本窗 512 条均为 D1 NORMAL QUICK，512 个唯一指纹，AST 校验无禁用算子。对 00:15:28 快照实际新增 392 条（USA 168、ASI 224）。当日 0 排队、0 在途、0 待对账，104 未观测。跨日遗留 128 排队、119 在途，最老为 EUR 11-25 18:18:03 CST 提交。01:19:20 的 HTTP 201 额度剩 2,810/5,000，reset 42,040 秒，台账当日 0 次 429。

| 地区 | 今日 NORMAL FULL/QUICK | 今日 Alpha0 FULL/QUICK | 今日 排队/在途/待对账/未观测 | 跨日 排队/在途 | 本窗 QUICK/FULL | 前窗 QUICK/FULL | 本窗/前窗每小时完成 | 本窗 QUICK ≥0.80/≥1.25 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| EUR | 0/192 | 0/0 | 0/0/0/0 | 104/55 | 0/0 | 0/0 | 0/0 | 0/0 |
| USA | 8/952 | 0/0 | 0/0/0/24 | 24/16 | 248/0 | 24/0 | 82.67/8.00 | 31/2 |
| ASI | 8/848 | 0/24 | 0/0/0/56 | 0/16 | 264/0 | 0/0 | 88.00/0 | 28/9 |
| KOR | 0/408 | 0/16 | 0/0/0/24 | 0/32 | 0/0 | 232/0 | 0/77.33 | 0/0 |

- [V] USA 会计候补 32 批共 256 个指纹，248 完成、31/2 命中两档，00:47:13 最后完成。余 8 指纹为 `RA-v4-USA_M31_ACCOUNTING_RESERVE_NORM-admin_-07-1_ab1_dps_last_y-INDUSTRY`，子 Alpha ID 缺失，均已对账一次，保留原结果。ASI 替代因子候补 32 批、256/256 完成、28/9 命中两档，01:21:32 最后完成。两条候补均收口且无早停。ASI 本窗其余 8 条来自候补开始前的常规批次。
- [V] 守护 01:41:01 重启后 active，启动日志证实 SINGLE_REGION、4 总槽、EUR:2/USA:2/ASI:1/KOR:1、512 MiB。该进程在 2,416 NORMAL 时因无可运行常规项按 300 秒间隔休眠，离线上 4,500 切换点 2,084 条。旧日在途是账面遗留。当前停滞归因于队列断供。INEFF-40 部署后实际换日待 13:00。
- [V] ASI `qM5nZoXE→blxN2NkK` 同式只切模拟中性化 SUBINDUSTRY→COUNTRY，Sharpe 1.38→1.66，Fitness 0.73→0.83，原始 LOW_2Y_SHARPE 0.68→1.10，Margin 5.56→5.00bp。原始 2Y 和 Fitness 仍未过检。其余 ASI≥1.25 中两条原始 2Y 达标，Fitness 仅 0.45、0.37。USA 两条≥1.25 的原始 2Y 1.38、1.55，Fitness 0.68、0.67。见 EFF-37、INEFF-45。
- [V][U] 本窗无 FULL，每百条 FULL 已核硬检率不适用。BRAIN 504 个新建 IS、0 OS，504 个 ID 与台账一致。另 8 个台账 ID 均为 11-28 17:53:48 CST 已创建的 ASI 批次，逐条核实无标签。已核 512 条窗口结果新增 Useful 为 0，既有 Alpha 的全账户改标指标待定。新增 FULL、巡检派发、PATCH、submit 均为 0。
- [V][U] 纽约 11-22 至 11-28 的离线回放固定原始 LOW_2Y_SHARPE≥1.58、Fitness≥0.75。Sharpe 1.25→1.10 后去重母版 EUR 43→44、USA 8→10、ASI 101→101、KOR 0→1。相对上轮多 USA `leg76Oxn`，BRAIN 为 1.21/0.78/1.72，另三项沿用同窗既核证据。两档各区同参 FULL 与已核硬检均为 0，晋级表现待验。
- [V] DSH `hub-20-mx0p8dnc`，`session-0189cfad-ccf6-4487-8ad0-5e8ece62fbe7`，`dsh-opencode-go/deepseek-v4.1-flash`，Hub / flash / high / done。绑定和 probe 已核，01:43:28–01:46:06，一轮，输入 26,112、输出 15,529、推理 0 tokens、13 次工具调用。主 Agent 更正回执中 USA 低档新增的时间顺序和可运行供给的口径，以原始快照及守护日志为准。
- [C] 按地区顺序准备 `RA-v4-EUR_M77_FINSTMT_MEAN_NORM-20261129` 8 条 D1 NORMAL QUICK，计划窗口 03:20–06:20，实际开始待装载。母版 `xAlwe16b`，仅变 ts_mean 窗口，字段已核、候选 AST 通过、广州严格与同参等价指纹均无历史命中。清单保存在同名 `_candidates.json`。此批只覆盖一个方向，当前使用量和常规供给留作下轮接续。

## 2026-11-29 03:12 CST · 常规候补收口后的完整巡检

- [V] 广州 SQLite 快照截止北京时间 11-29 03:12:03、纽约 11-28 14:12:03。原始报告 `data/alphaforge_v4_runs/guangzhou_review_20261129_031202_2536579_BJT.json`，同名 `_ledger`、`_platform_dsh` 附批次、BRAIN 及 DSH 回执。北京时间前窗为 11-28 21:12:03–11-29 00:12:03，本窗为 00:12:03–03:12:03。两窗各三小时，距 01:43 巡检累计新增 0。
- [V] 纽约 11-28 共完成 2,456 条（NORMAL 16 FULL、2,400 QUICK，Alpha0 40 QUICK）。本窗 400 条均为 D1 NORMAL QUICK，50 批、400 个唯一指纹、0 禁用算子。当前无排队、在途及待对账，104 未观测。本窗 8 条 USA 缺子 ID，00:45:47 发出且各已对账一次。跨日遗留 128 排队、119 在途、0 待对账，账面最老是 EUR 11-25 18:18:03。最近 HTTP 201 于 01:19:20 余 2,810/5,000，台账当日 429 为 0。

| 地区 | 当日 NORMAL FULL/QUICK | 当日 Alpha0 FULL/QUICK | 当日 排队/在途/待对账/未观测 | 跨日 排队/在途 | 本窗 QUICK/FULL | 前窗 QUICK/FULL | 本窗/前窗每小时 | 本窗 QUICK ≥0.80/≥1.25 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| EUR | 0/192 | 0/0 | 0/0/0/0 | 104/55 | 0/0 | 0/0 | 0/0 | 0/0 |
| USA | 8/952 | 0/0 | 0/0/0/24 | 24/16 | 168/0 | 80/0 | 56/26.67 | 24/2 |
| ASI | 8/848 | 0/24 | 0/0/0/56 | 0/16 | 232/0 | 32/0 | 77.33/10.67 | 26/9 |
| KOR | 0/408 | 0/16 | 0/0/0/24 | 0/32 | 0/0 | 96/0 | 0/32 | 0/0 |

- [V] USA 会计候补 248/256 完成，两档 31/2，最后结果 00:47:13。ASI 替代因子候补 256/256 完成，两档 28/9，最后结果 01:21:32。均已收口且无早停。守护 01:51:26 重启后 active，单地区模式，4 总槽、EUR:2/USA:2/ASI:1/KOR:1、512 MiB。常规在 2,416/4,500 断供并每 300 秒休眠，可运行供给为 0，切换点缺 2,084 条。旧日账面遗留未计供给。INEFF-40 部署后换日验收仍待 11-29 13:00。
- [V] 服务启动参数为 4,500，`goal/run_config.json` 记录的门槛为 4,200。本轮缺口和调度阶段采用服务实参。
- [V][U] BRAIN 创建日窗口 400 个 IS、0 个 OS，400 个 IS 均匹配广州完成 ID，已核结果上新增 Useful 为 0。既有 Alpha 全账户改标待定。本窗无 FULL，硬检通过率不适用，Stage 4 候选、额外回测、PATCH、submit 均为 0。
- [V] Forge handoff 后复核 EFF-37、INEFF-45。BRAIN 显示 `qM5nZoXE→blxN2NkK` 只切 SUBINDUSTRY→COUNTRY，Sharpe 1.38→1.66、Fitness 0.73→0.83、原始 2Y 0.68→1.10，Margin 5.56→5.00bp。COUNTRY 的总体 Sharpe 过线，Fitness 和 2Y 仍 FAIL，未得到新的独立对照。
- [V][U] 七纽约日 11-22 至 11-28 固定原始 LOW_2Y_SHARPE≥1.58、Fitness≥0.75。Sharpe 1.25→1.10 后去重母版 EUR 43→44、USA 8→10、ASI 101→101、KOR 0→1，四条新增均已复查平台原始 2Y；两档各区同参 FULL 和硬检通过均为 0，晋级效果待验。
- [V] DSH `hub-22-mx0seud5`、`session-9fb7e3c0-3a20-4cf0-a69d-a6ef8cb244af`，`dsh-opencode-go/deepseek-v4.1-flash`，Hub / flash / high / done。绑定、probe 和真实任务均完成。北京时间 03:12:28–03:14:30，一轮，输入 27,854、输出 14,207、推理 0 tokens、6 次工具调用。独立复核快照、七日对照及 EUR 同式单轴设置。
- [V][C] EUR/TOP2500 的旧计划清单 `guangzhou_review_20261129_014311_9693238_BJT_candidates.json` 复用。BRAIN 字段覆盖 82.59%、日期覆盖 100%，同坐标历史 24 条 QUICK 中 12 条≥0.80，最高 1.90。8 条仅变 `ts_mean` 窗（5/10/15/33/44/55/66/88），D1 NORMAL QUICK，AST 和两种指纹复算一致。截至 03:14:58 广州无命中批次、严格指纹或同参等价键。现有守护仅从内置计划生成队列，无外部 spec 装载参数。独立 `sim run` 会直接派发。本轮仍为准备状态，继续保留 03:20–06:20 计划窗和同区两档、Fitness、原始 2Y 验收条件。


## 2026-11-29 06:11 CST · NORMAL 断供完整巡检

- [V] 广州 SQLite 截止北京时间 06:11:35（纽约 11-28 17:11:35）。原始报告 `data/alphaforge_v4_runs/guangzhou_review_20261129_061134_2982403_BJT.json`，同名 `_ledger` 和 `_platform_dsh` 附独立 SQL、候选查重、BRAIN 和 DSH 回执。北京时间本窗 03:11:35–06:11:35，前窗 00:11:35–03:11:35。对 03:12 快照新增 0。
- [V] 纽约 11-28 累计 2,456 完成，NORMAL 16 FULL/2,400 QUICK，Alpha0 0 FULL/40 QUICK。10 条去重跳过单列。104 未观测中 ASI 有 8 FULL、其余为 QUICK。跨日遗留 128 排队、119 在途、0 待对账，账面最老为 EUR 11-25 18:18:03 FULL。没有当日在途或待对账。

| 地区 | 当日 NORMAL FULL/QUICK | 当日 Alpha0 FULL/QUICK | 当日 排队/在途/待对账/未观测 | 跨日 排队/在途 | 本窗 QUICK/FULL | 前窗 QUICK/FULL | 本窗/前窗每小时 | 本窗 QUICK ≥0.80/≥1.25 | 前窗两档 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| EUR | 0/192 | 0/0 | 0/0/0/0 | 104/55 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |
| USA | 8/952 | 0/0 | 0/0/0/24 | 24/16 | 0/0 | 168/0 | 0/56 | 0/0 | 24/2 |
| ASI | 8/848 | 0/24 | 0/0/0/56 | 0/16 | 0/0 | 232/0 | 0/77.33 | 0/0 | 26/9 |
| KOR | 0/408 | 0/16 | 0/0/0/24 | 0/32 | 0/0 | 0/0 | 0/0 | 0/0 | 0/0 |

- [V] 前窗 400 条均 D1 NORMAL QUICK。USA 会计候补 248/256、命中 31/2、末次完成 00:47:13，8 个缺子 Alpha ID 的指纹已单次对账。ASI 替代因子候补 256/256、28/9、末次完成 01:21:32。两条方向均收口且无早停。本窗没有新未观测。
- [V] 守护保持 01:51:26 启动的进程，4 总槽、EUR:2/USA:2/ASI:1/KOR:1、SINGLE_REGION、512 MiB。06:12:15 日志确认 2,416 NORMAL 后无可运行项，每 300 秒休眠，离运行切换点 4,500 差 2,084 条。运行配置文档是 4,200，本轮使用线上实参。最新额度回执为 01:19:20 的 HTTP 201，余 2,810/5,000，reset 42,040 秒；当前额度无更新，纽约日台账 0 次 429。INEFF-40 实际换日验收仍待北京时间 13:00。
- [V][U] 平台同一三小时按创建时间查询为 0 IS、0 OS，已核窗口新增 Useful 0，既有 Alpha 全账户改标待定。无 FULL，硬检通过率不适用。Stage 4 候选、额外回测、PATCH、submit 均为 0。
- [V] Forge handoff 经仓库 Python 入口完成。重核 EFF-37/INEFF-45，ASI `qM5nZoXE→blxN2NkK` 只切 SUBINDUSTRY→COUNTRY，总体 Sharpe 1.38→1.66、Fitness 0.73→0.83、原始 2Y 0.68→1.10、Margin 5.56→5.00bp。Fitness 0.83/1.00 和 2Y 1.10/1.58 仍 FAIL，无新增独立对照。
- [V][U] 七个纽约日 11-22 至 11-28 固定原始 LOW_2Y_SHARPE≥1.58、Fitness≥0.75。Sharpe 1.25→1.10 的去重母版 EUR 43→44、USA 8→10、ASI 101→101、KOR 0→1，共增加 4，逐一复核平台原始 2Y。同参 FULL/硬检通过在两档各区均为 0，晋级效果待验。
- [V][C] 复用 EUR/TOP2500/model77 的 `RA-v4-EUR_M77_FINSTMT_MEAN_NORM-20261129`，沿同区财报排名信号测试收益方向对平滑期的敏感度。BRAIN 字段覆盖 82.59%、日期覆盖 100%，同字段历史 24 条有 12 条达正向 0.80。固定母版设置和 EUR/TOP2500 原股票池，8 条只变 `ts_mean` 窗。AST 及两种指纹均通过，06:14:47 广州无匹配批次或指纹。线上守护帮助确认无外部 spec 装载参数，06:20–09:20 留作接续窗口，计划尚未启动。
- [V] DSH `hub-23-mx0ythsz` / `session-32170ffa-5511-4b45-b5a3-21cec8d6f574`，`dsh-opencode-go/deepseek-v4.1-flash`，Hub / flash / high / done，06:11:50–06:13:03。一轮只读，输入 18,229、输出 11,386、推理 0 tokens，5 次工具调用。DSH 找到 CORE_STATE 汇总滞后 392 条 NORMAL，主 Agent 核对台账并同步为 2,456 总完成、2,416 NORMAL。

## 2026-11-29 09:18 CST · NORMAL 断供完整巡检

- [V] 广州只读 SQLite 截止北京时间 09:18:05（纽约 11-28 20:18:05）。当前三小时 06:18:05–09:18:05，前窗 03:18:05–06:18:05。原始报告 `data/alphaforge_v4_runs/guangzhou_review_20261129_091805_1401064_BJT.json`，同名 `_ledger` 和 `_platform_dsh` 保存批次/指纹及平台、守护、DSH 回执。
- [V] 纽约 11-28 累计 2,456 完成，NORMAL 16 FULL/2,400 QUICK，Alpha0 0 FULL/40 QUICK。最近两窗均完成 0，新增未观测 0。当日 104 未观测（8 FULL、96 QUICK）、10 去重。跨日遗留 128 排队、119 在途，最老 EUR FULL 为 11-25 18:18:03 北京时间；今日待对账与跨日待对账均为 0。

| 地区 | 当日 NORMAL FULL/QUICK | 当日 Alpha0 FULL/QUICK | 当日 排队/在途/待对账/未观测 | 跨日 排队/在途 | 本窗/前窗完成 | 本窗/前窗每小时 | 两窗各自 QUICK ≥0.80/≥1.25 |
|---|---:|---:|---:|---:|---:|---:|---:|
| EUR | 0/192 | 0/0 | 0/0/0/0 | 104/55 | 0/0 | 0/0 | 0/0 |
| USA | 8/952 | 0/0 | 0/0/0/24 | 24/16 | 0/0 | 0/0 | 0/0 |
| ASI | 8/848 | 0/24 | 0/0/0/56 | 0/16 | 0/0 | 0/0 | 0/0 |
| KOR | 0/408 | 0/16 | 0/0/0/24 | 0/32 | 0/0 | 0/0 | 0/0 |

- [V] 守护 active，PID 2703991，01:51:26 启动，单地区、4 槽、EUR:2/USA:2/ASI:1/KOR:1、512 MiB。09:17:16 守护日志仍在 2,416 NORMAL 后因供给耗尽每 300 秒休眠。线上切换点 4,500，常规缺口 2,084；配置文档写 4,200。最近额度回执为北京时间 01:19:20，HTTP 201，余 2,810/5,000，reset 42,040 秒。纽约日 /simulations 429 为 0，当前实时余额未观测。USA 会计候补 248/256、31/2，8 条缺子 ID 各已对账一次；ASI 替代因子候补 256/256、28/9。两条已收口。
- [V][U] BRAIN 按窗口创建时间为 0 IS、0 OS，已核本窗新增 Useful 0，既有 Alpha 改标待定。无新 FULL，每百条已核 RA 硬检通过率不适用。Stage 4 候选、额外回测、PATCH、submit 均为 0。
- [V] 复核 EFF-37/INEFF-45。ASI `qM5nZoXE→blxN2NkK` 的同式同参只切 SUBINDUSTRY→COUNTRY，总体 Sharpe 1.38→1.66、Fitness 0.73→0.83、原始 2Y 0.68→1.10，Margin 5.56→5.00bp。Fitness 0.83/1.00 与 2Y 1.10/1.58 仍 FAIL。已有归因维持。
- [V][U] 纽约 11-22 至 11-28 固定原始 LOW_2Y_SHARPE≥1.58 和 Fitness≥0.75，Sharpe 下限 1.25→1.10 的去重母版 EUR 43→44、USA 8→10、ASI 101→101、KOR 0→1。重查新增 4 条 BRAIN 原始 2Y，分别为 2.32、1.72、1.75、1.72；各区两档同参 FULL 和硬检通过均为 0，晋级效果待验。
- [V][C] `RA-v4-EUR_M77_FINSTMT_MEAN_NORM-20261129` 继续沿 EUR/TOP2500/model77 财报排名信号，只改 `ts_mean` 窗。平台字段覆盖 82.59%、日期覆盖 100%，8 条重跑 AST 校验与两类指纹复算。09:20:13 广州批次、严格指纹和同参等价指纹均无匹配；线上 --help 无外部 spec 装载参数。09:20–12:20 接续核对可运行供给和装载，13:00 北京时间后验证真实换日的 NORMAL 优先。
- [V] DSH `hub-24-mx15hqgl`、`session-49b8443f-1673-422c-bc1f-5131482e5bac`，`dsh-opencode-go/deepseek-v4.1-flash`，Hub / flash / high / done。绑定和 probe 通过，09:18:38–09:20:07，一轮，输入 24,814、输出 12,401、推理 0 tokens、7 次工具调用。独立复核快照计数与候选单变量；主 Agent 用广州只读明细核实批次和指纹。

## 2026-11-29 12:14 CST · NORMAL 断供完整巡检

- [V] 广州 D1 只读快照截止 12:14:45 北京时间，纽约 11-28 23:14:45。当前窗 09:14:45–12:14:45，前窗 06:14:45–09:14:45。原始报告 `data/alphaforge_v4_runs/guangzhou_review_20261129_121444_265.json`，同名 `_ledger` 与 `_platform_dsh` 保存批次和平台回执。两窗四区 FULL、QUICK、完成速率及正向 Sharpe ≥0.80/1.25 命中均为 0。无新未观测。当日去重 10 条另计。

| 地区 | NORMAL FULL/QUICK | Alpha0 FULL/QUICK | 当日排队/在途/待对账/未观测 | 跨日排队/在途 | 最老跨日在途（北京） |
|---|---:|---:|---:|---:|---|
| EUR | 0/192 | 0/0 | 0/0/0/0 | 104/55 | 11-25 18:18:03 |
| USA | 8/952 | 0/0 | 0/0/0/24 | 24/16 | 11-28 00:25:22 |
| ASI | 8/848 | 0/24 | 0/0/0/56 | 0/16 | 11-27 04:54:03 |
| KOR | 0/408 | 0/16 | 0/0/0/24 | 0/32 | 11-25 20:20:12 |
| 合计 | 16/2,400 | 0/40 | 0/0/0/104 | 128/119 | 11-25 18:18:03 |

- [V] 广州守护 active，PID 2703991，单地区、4 共享槽、EUR:2/USA:2/ASI:1/KOR:1，内存上限 512 MiB。12:17:17 增写日志确认常规和已装载候补断供，常规 2,416/4,500，缺 2,084，每 300 秒休眠。实际进程切换实参 4,500，配置文档 4,200。01:19:20 的 HTTP 201 是最后额度回执，余 2,810/5,000，纽约日 /simulations 429 为 0。实时额度待观测。
- [V] USA 会计候补 31 批完整、1 批缺子 ID，248/256，QUICK 两档 31/2，8 个指纹已经单次对账。ASI 替代因子候补 32 批完成，256/256，两档 28/9，最新批 `RA-v4-ASI_MF_ALT_RESERVE_NORM-admin_-07-ntal_pred_60d_q5-COUNTRY` 于 01:21:32 完成。两个方向均收口。
- [V][U] BRAIN 本窗按创建时间查询 0 IS/0 OS，已核范围 0 新增 Useful。全账户既有 Alpha 改标待定。本窗无 FULL，硬检通过率不适用。巡检回测、PATCH、submit 均为 0。
- [V] 原始 BRAIN 回执复核 EFF-37/INEFF-45。ASI `qM5nZoXE→blxN2NkK` 仅改中性化为 COUNTRY，Sharpe 1.38→1.66、Fitness 0.73→0.83、原始 2Y 0.68→1.10，Margin 5.56→5.00bp，Fitness 和 2Y 仍 FAIL。既有归因维持。
- [V][U] 纽约 11-22 至 11-28 固定原始 LOW_2Y_SHARPE≥1.58、Fitness≥0.75。Sharpe 下限由 1.25 降至 1.10 后，去重母版 EUR 43→44、USA 8→10、ASI 101→101、KOR 0→1。独立 SQL 复核 canonical key 和同参 FULL。新增 4 条 BRAIN 原始 2Y 分别为 2.32、1.72、1.75、1.72，各区两档同参 FULL 和硬检通过均为 0。晋级效果待验。
- [V][C] EUR/TOP2500/model77 的财报排名信号沿同一股票池继续准备。正向研究假设是固定财报排名方向和行业内比较，检验较长平滑是否保留信号。字段覆盖 82.59%，日期覆盖 100%，历史同字段 24 条中 12 条正向 Sharpe≥0.80。既有 `RA-v4-EUR_M77_FINSTMT_MEAN_NORM-20261129` 的 8 条 D1 NORMAL QUICK 只改 `ts_mean` 窗（5/10/15/33/44/55/66/88）。AST 与两类指纹均通过，12:17:44 广州批次及指纹无匹配。线上守护帮助无外部 spec 装载参数。12:20–15:20 为接续核查窗口，候选待装载。
- [V][U] 换日和候补的两项本地定向测试通过。实际纽约 11-29 日从北京时间 13:00 开始，INEFF-40 待用换日后实际首批发出时间、队列类型和额度回执验收。
- [V] DSH `hub-25-mx1bsnoj` / `session-26dc88c7-38de-48cc-a723-b01ecf95abd7`，`dsh-opencode-go/deepseek-v4.1-flash`，Hub / flash / high / done。输入 32,262、输出 21,661、推理 0 tokens，15 次调用，一轮。主 Agent 补做广州只读 SQL、BRAIN 和守护实参复核。

## 2026-11-29 15:11 CST · 纽约新日与 NORMAL 断供复盘

- [V] 截止北京时间 15:11:09，纽约 11-29 02:11:09。当前窗 12:11:09–15:11:09，前窗 09:11:09–12:11:09。两窗四区完成速率和正向 Sharpe≥0.80/1.25 两档命中均为 0，无新增未观测。原始报告 data/alphaforge_v4_runs/guangzhou_review_20261129_151108_6445577_BJT.json，同名 _ledger、_platform_dsh 保存证据。

| 地区 | NORMAL FULL/QUICK | Alpha0 FULL/QUICK | 当日排队/在途/待对账/未观测 | 跨日排队/在途 | 最老跨日在途（北京） | 本窗 FULL/QUICK | 前窗 FULL/QUICK |
|---|---:|---:|---:|---:|---|---:|---:|
| EUR | 0/0 | 0/0 | 0/0/0/0 | 104/55 | 11-25 18:18:03 | 0/0 | 0/0 |
| USA | 0/0 | 0/0 | 0/0/0/0 | 24/16 | 11-28 00:25:22 | 0/0 | 0/0 |
| ASI | 0/0 | 0/0 | 0/0/0/0 | 0/16 | 11-27 04:54:03 | 0/0 | 0/0 |
| KOR | 0/0 | 0/0 | 0/0/0/0 | 0/32 | 11-25 20:20:12 | 0/0 | 0/0 |
| 合计 | 0/0 | 0/0 | 0/0/0/0 | 128/119 | 11-25 18:18:03 | 0/0 | 0/0 |

- [V][U] 广州守护 active，01:51:26 起，单地区，4 槽、EUR:2/USA:2/ASI:1/KOR:1，512 MiB。15:12:17 日志仍按 0/4,500 休眠，配置文档为 4,200。纽约旧日收盘 2,456 完成（16 FULL NORMAL、2,400 QUICK NORMAL、40 QUICK Alpha0），保留 104 条未观测。INEFF-40 已核实空队列换日。守护日志显示纽约日 11-29 的 NORMAL 计数归零。截至 15:14:10，13:00 后无新发批次或 /simulations 回执。活跃派发跨日时的队列切换、首批 NORMAL 和实时额度待验。
- [V] USA 会计候补收口 248/256、31/2，8 条缺子 ID 已单次对账。ASI 替代候补收口 256/256、28/9。无新接续和早停。
- [V][U] BRAIN 本窗新建 0 IS/0 OS，已核范围新增 Useful 0，既有 Alpha 改标待定。无 FULL，硬检通过率不适用。巡检回测、PATCH、submit 均 0。
- [V] EFF-37/INEFF-45 原始平台回执复核维持。同式只切 COUNTRY，Sharpe 1.38→1.66、Fitness 0.73→0.83、原始 2Y 0.68→1.10、Margin 5.56→5.00bp。Fitness 和 2Y 仍 FAIL。
- [V][U] 纽约 11-23 至 11-29，固定原始 2Y≥1.58、Fitness≥0.75，Sharpe 下限 1.25→1.10 去重母版 EUR 43→44、USA 8→10、ASI 101→101、KOR 0→1。新增四条的原始 2Y 已用 BRAIN 验明，各区两档同参 FULL、硬检通过均 0。
- [V][C] 继续保留 EUR/TOP2500/model77 单轴候选。字段覆盖 82.59%/日期覆盖 100%，既有同字段 24 条中 12 条达到正向 0.80。8 条 AST 与两类指纹复算通过，15:14:10 广州无匹配。线上守护没有外部 spec 参数，候选待装载。15:20–18:20 核查实际装载、首个 NORMAL 批次和额度回执。
- [V] DSH hub-26-mx1i3y9b / session-851b85f9-a026-4e27-9993-95081a05a965，dsh-opencode-go/deepseek-v4.1-flash，Hub / flash / high / done，一轮，输入 17,630、输出 12,691、推理 0 tokens，6 次工具调用。核对两个三小时窗和 T05 基线。T05 复核前 CORE_STATE 22,823 B、OPTIMIZATION_LEDGER 96,423 B，独立索引与归档待完成。主 Agent 已复验广州 SQL、守护日志与平台结果。

## 2026-11-29 18:20 CST · 广州常规队列断供复盘

- [V] 广州原始快照截止北京 18:20:15.737、纽约 05:20:15.737（纽约平台日 11-29）。本窗 15:20:15–18:20:15，前窗 12:20:15–15:20:15。四区两窗完成速率均为 0 条/小时，QUICK 正向 ≥0.80 / ≥1.25 两档均为 0 / 0，无新增未观测。证据 `guangzhou_review_20261129_182014_8227321_BJT.json`、同名 `_ledger.json` 与 `_platform_dsh.json`。

| 地区 | 当日 NORMAL FULL/QUICK | 当日 Alpha0 FULL/QUICK | 当日排队/在途/待对账/未观测 | 跨日排队/在途 | 最老跨日在途（北京） | 本窗 / 前窗 FULL/QUICK |
|---|---:|---:|---:|---:|---|---:|
| EUR | 0/0 | 0/0 | 0/0/0/0 | 104/55 | 11-25 18:18:03 | 0/0 / 0/0 |
| USA | 0/0 | 0/0 | 0/0/0/0 | 24/16 | 11-28 00:25:22 | 0/0 / 0/0 |
| ASI | 0/0 | 0/0 | 0/0/0/0 | 0/16 | 11-27 04:54:03 | 0/0 / 0/0 |
| KOR | 0/0 | 0/0 | 0/0/0/0 | 0/32 | 11-25 20:20:12 | 0/0 / 0/0 |
| 合计 | 0/0 | 0/0 | 0/0/0/0 | 128/119 | 11-25 18:18:03 | 0/0 / 0/0 |

- [V][U] 广州守护 active，单地区、4 总槽（EUR:2/USA:2/ASI:1/KOR:1）、512 MiB。18:17:17 明确在 NORMAL 0/4,500 后因可运行常规及已装载候补耗尽休眠 300 秒，配置文档为 4,200。跨日账面遗留仍在。18:23:13 查新日无新派发或额度回执。最新有额度头的 HTTP 201 是旧日 01:19:20 CST，余 2,810/5,000。INEFF-40 空队列换日已核，活跃派发换日及新日首批 NORMAL 仍待验。纽约 11-28 收盘 16 FULL NORMAL、2,400 QUICK NORMAL、40 QUICK Alpha0、104 未观测。
- [V] USA model31 会计候补 248/256，31/2 命中，8 个缺子 ID 已按指纹对账一次。ASI 替代候补 256/256，28/9 命中。两条均收口，本窗无接续或早停。
- [V][U] BRAIN 两窗新建 Alpha 均为 0 IS/0 OS。已核范围新增 Useful 为 0，既有 Alpha 的历史改标待定。没有 FULL，硬检通过率不适用，无待查的新 FULL。回测、PATCH、submit 均 0。
- [V] EFF-37/INEFF-45 同式只切 COUNTRY，Sharpe 1.38→1.66，Fitness 0.73→0.83，原始 2Y 0.68→1.10，Margin 5.56→5.00bp。Fitness 达 0.75 观察池下限，2Y 未达 1.58，平台 Fitness 1.00 和 2Y 硬检继续 FAIL。
- [V][U] 纽约 11-23 至 11-29 的七日对照固定原始 LOW_2Y_SHARPE≥1.58 和 Fitness≥0.75。Sharpe 下限 1.25→1.10，去重母版 EUR 43→44、USA 8→10、ASI 101→101、KOR 0→1。四条增量的 BRAIN 原始 2Y 为 2.32、1.72、1.75、1.72。各区两档同参 FULL 和硬检通过均为 0。
- [V][C] 继续保留 EUR/TOP2500/model77 的 8 条 D1 NORMAL QUICK。字段覆盖 82.59% / 日期覆盖 100%，同字段历史 24 条中 12 条正向 ≥0.80。检验财报排序信号在同业内、固定方向下的平滑敏感度。仅改 `ts_mean`，AST 和两类指纹复算通过，18:23:13 无批次或指纹命中。线上守护未提供外部 spec 装载参数。18:20–21:20 为接续核查窗，准备上限 8 条，实跑待装载。
- [V] DSH `hub-27-mx1ouzew` / `session-cab35614-497c-4bd5-be09-97ffcf3d04ca`，`dsh-opencode-go/deepseek-v4.1-flash`，Hub / flash / high / done，一轮，输入 17,025、输出 12,079、推理 0 tokens，6 次工具调用。主 Agent 独立确认 T05 的全量机器读者与手册引用。归档与独立索引仍待验收。

## 2026-11-29 21:20 CST · 广州常规队列断供复盘

- [V] 原始快照截止北京 21:17:46.797、纽约 11-29 08:17:46.797。前窗 15:17:46–18:17:46，本窗 18:17:46–21:17:46（北京）。两窗完成速率及 QUICK 正向 Sharpe ≥0.80 / ≥1.25 命中均为 0，无新增未观测。证据 `guangzhou_review_20261129_211745_8249100_BJT.json`、同名 `_ledger.json` 与 `_platform_dsh.json`。

| 地区 | 当日 NORMAL FULL/QUICK | 当日 Alpha0 FULL/QUICK | 当日排队/在途/待对账/未观测 | 跨日排队/在途 | 最老跨日在途（北京） | 本窗 / 前窗 FULL/QUICK |
|---|---:|---:|---:|---:|---|---:|
| EUR | 0/0 | 0/0 | 0/0/0/0 | 104/55 | 11-25 18:18:03 | 0/0 / 0/0 |
| USA | 0/0 | 0/0 | 0/0/0/0 | 24/16 | 11-28 00:25:22 | 0/0 / 0/0 |
| ASI | 0/0 | 0/0 | 0/0/0/0 | 0/16 | 11-27 04:54:03 | 0/0 / 0/0 |
| KOR | 0/0 | 0/0 | 0/0/0/0 | 0/32 | 11-25 20:20:12 | 0/0 / 0/0 |
| 合计 | 0/0 | 0/0 | 0/0/0/0 | 128/119 | 11-25 18:18:03 | 0/0 / 0/0 |

- [V][U] 广州守护 active，单地区，4 槽、地区上限 EUR:2/USA:2/ASI:1/KOR:1，512 MiB。21:17:17 守护记录常规和已装载候补耗尽，NORMAL 0/4,500 后每 300 秒休眠，配置文档为 4,200。21:22:29 当日无新发批次或额度头。最近有额度头的回执属旧纽约日，北京 01:19:20 HTTP 201 余 2,810/5,000。INEFF-40 空队列换日已核，活跃派发换日及新日首批 NORMAL 待验。纽约 11-28 收盘 16 NORMAL FULL、2,400 NORMAL QUICK、40 Alpha0 QUICK、104 未观测。
- [V] USA 会计候补 248/256，正向两档 31/2，8 个缺子 ID 已单次对账。ASI 替代因子候补 256/256，正向两档 28/9。两条均已收口，本窗无新接续或早停。
- [V][U] BRAIN 两窗均新建 0 IS/0 OS，已核范围新增 Useful 为 0，既有 Alpha 改标待定。没有 FULL，硬检通过率不适用，终检候选为 0。额外回测、PATCH、submit 均为 0。
- [V] EFF-37/INEFF-45 复核原式和平台设置只差中性化，COUNTRY 的 Sharpe 1.66、Fitness 0.83、原始 2Y 1.10。原始 2Y 由 0.68 提高，仍低于 1.58，Fitness 低于平台硬检 1.00。无新的独立归因。
- [V][U] 纽约 11-23 至 11-29，固定原始 LOW_2Y_SHARPE≥1.58 和 Fitness≥0.75。Sharpe 下限 1.25→1.10 去重母版 EUR 43→44、USA 8→10、ASI 101→101、KOR 0→1。四条新增的原始 2Y 再验为 2.32、1.72、1.75、1.72，两档同参 FULL 和硬检通过均为 0。
- [V][C] EUR/TOP2500/model77 复用 xAlwe16b。固定财报排序信号的同业分组与方向，仅测试 ts_mean 时长。字段覆盖 82.59%/日期覆盖 100%，同主字段历史 24 条正向两档 12/7。8 条 D1 NORMAL QUICK 的 AST 与两类指纹通过，21:22:29 无命中。已保存独立 `RA-v4-EUR_M77_FINSTMT_MEAN_NORM-20261129_spec.json`，线上守护缺外部 spec 入口，新日额度头待观测。21:20–次日00:20 继续核对装载、首批 NORMAL 和额度。
- [V] DSH hub-28-mx1v7m13 / session-3a629917-32cf-4725-b9e7-5991eeaa312a，dsh-opencode-go/deepseek-v4.1-flash，Hub / flash / high / done，一轮，北京 21:18:36–21:22:18，输入 61,387、输出 23,068、推理 0 tokens，39 次工具调用。核对四区和 T05。主 Agent 复核全量检索 82 案例，保存 1,054 B 索引预览。T05 的归档和运行时切换待验证。

## 2026-11-30 00:20 CST · 广州常规队列断供复盘

- [V] 快照截止北京时间 00:14:20.694，纽约 11-29 11:14:20.694。前窗北京 11-29 18:14:20–21:14:20，本窗 21:14:20–次日 00:14:20。两窗速率、QUICK 正向 Sharpe ≥0.80/≥1.25 和新增未观测均为 0。证据 `guangzhou_review_20261130_001419_7059890_BJT.json` 及同名 `_ledger.json`、`_platform_dsh.json`。

| 地区 | 当日 NORMAL FULL/QUICK | 当日 Alpha0 FULL/QUICK | 当日排队/在途/待对账/未观测 | 跨日排队/在途 | 最老跨日在途（北京） | 本窗 / 前窗 FULL/QUICK |
|---|---:|---:|---:|---:|---|---:|
| EUR | 0/0 | 0/0 | 0/0/0/0 | 104/55 | 11-25 18:18:03 | 0/0 / 0/0 |
| USA | 0/0 | 0/0 | 0/0/0/0 | 24/16 | 11-28 00:25:22 | 0/0 / 0/0 |
| ASI | 0/0 | 0/0 | 0/0/0/0 | 0/16 | 11-27 04:54:03 | 0/0 / 0/0 |
| KOR | 0/0 | 0/0 | 0/0/0/0 | 0/32 | 11-25 20:20:12 | 0/0 / 0/0 |
| 合计 | 0/0 | 0/0 | 0/0/0/0 | 128/119 | 11-25 18:18:03 | 0/0 / 0/0 |

- [V][U] 广州守护 active，单地区、4 总槽，地区上限 EUR:2/USA:2/ASI:1/KOR:1，512 MiB。北京 00:17:17 守护仍因常规和已装载候补耗尽在 NORMAL 0/4,500 后休眠 300 秒，文档阈值 4,200。00:17:05 当日无新批次或 /simulations 回执。最后额度头属旧纽约日，北京 11-29 01:19:20 HTTP 201 余 2,810/5,000。活跃派发跨日、首批 NORMAL 与当日实时额度待验。
- [V] USA 会计候补 248/256，正向两档 31/2，8 条缺子 ID 已对账一次。ASI 替代候补 256/256，正向两档 28/9。候补均收口，无新接续或早停。
- [V][U] 两窗 BRAIN 0 IS/0 OS 新建，已核新增 Useful 为 0，既有 Alpha 改标待定。本窗无 FULL，硬检通过率不适用，Stage 4 新候选为 0。回测、PATCH、submit 均为 0。
- [V] EFF-37/INEFF-45 同式仅中性化切 COUNTRY。Sharpe 1.38→1.66，Fitness 0.73→0.83，原始 2Y 0.68→1.10，Margin 5.56→5.00bp。原始 2Y 和平台 Fitness 硬检仍失败，归因维持。
- [V] 纽约 11-23 至 11-29，固定原始 LOW_2Y_SHARPE≥1.58、Fitness≥0.75 时，Sharpe 下限 1.25→1.10 的去重母版 EUR 43→44、USA 8→10、ASI 101→101、KOR 0→1。四条新增原始 2Y 为 2.32/1.72/1.75/1.72。各区两档同参 FULL 与硬检通过均为 0。
- [V][C] EUR/TOP2500/model77 复用 xAlwe16b，固定财报排序字段、同业分组和方向，只测试平滑窗口 5/10/15/33/44/55/66/88。字段覆盖 82.59%/日期覆盖 100%，同字段 NORMAL QUICK 历史 24 条，两档 12/7。AST 与两类指纹通过，00:17:05 无批次或指纹命中。线上启动参数和帮助均无外部 spec 装载参数。00:20–03:20 继续核查，准备上限 8 条，实跑待装载。
- [V] DSH `hub-29-mx21i6mc` / `session-4ce04759-f47b-49c8-8804-49f71ea80b9e`，`dsh-opencode-go/deepseek-v4.1-flash`，Hub / flash / high / done，一轮，输入 34,719、输出 20,707、推理 0 tokens，27 次工具调用。 主 Agent 验证 T05 的 1,261 B 近期索引与临时归档的实际读取结果，正式切换仍待办。

## 2026-11-30 03:20 CST · 广州 D1 RA 完整巡检

- [V] 快照截止北京 03:18:49.964834、纽约 11-29 14:18:49.964834。前窗为北京 11-29 21:18:49–11-30 00:18:49，本窗为 00:18:49–03:18:49。原始报告 `guangzhou_review_20261130_031848_9341028_BJT.json`，03:21:00 的独立 SQLite 对账及平台、DSH 回执见同名 `_ledger.json`、`_platform_dsh.json`。

| 地区 | 当日 NORMAL FULL/QUICK | 当日 Alpha0 FULL/QUICK | 当日排队/在途/待对账/未观测 | 跨日排队/在途 | 最老跨日发出（北京） | 前窗→本窗 FULL/QUICK | 条/小时 前→本 | QUICK 两档 前→本 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EUR | 0/0 | 0/0 | 0/0/0/0 | 104/55 | 11-25 18:18:03 | 0/0→0/0 | 0→0 | 0/0→0/0 |
| USA | 0/0 | 0/0 | 0/0/0/0 | 24/16 | 11-28 00:25:22 | 0/0→0/0 | 0→0 | 0/0→0/0 |
| ASI | 0/0 | 0/0 | 0/0/0/0 | 0/16 | 11-27 04:54:03 | 0/0→0/0 | 0→0 | 0/0→0/0 |
| KOR | 0/0 | 0/0 | 0/0/0/0 | 0/32 | 11-25 20:20:12 | 0/0→0/0 | 0→0 | 0/0→0/0 |

- [V][U] 两窗新增未观测均为 0。跨日 128 排队、119 在途属历史账面遗留。03:17:17 守护日志显示常规和已装载候补耗尽，NORMAL 0/4,500，休眠 300 秒。守护 active，单地区、总 4 槽、512 MiB。运行参数 4,500，配置文档 4,200。03:21:00 当前纽约日无派发、无 `/simulations` 回执或 429。最后有效额度头属旧日，北京 11-29 01:19:20 HTTP 201，余 2,810/5,000。INEFF-40 活跃派发换日、首批 NORMAL 和当前日实报额度待验。
- [V] USA 会计候补 248/256，QUICK 两档 31/2，8 条缺子 ID 已单次对账。ASI 替代候补 256/256，两档 28/9。两个候补均收口，无新接续或早停。
- [V][U] BRAIN 两窗各 0 个新建 IS/OS，确认范围新增 Useful 为 0，旧 Alpha 改标待定。本窗无 FULL，硬检通过率不适用。Stage 4 新候选 0，本轮回测、PATCH、submit 均为 0。
- [V] EFF-37 与 INEFF-45 复核。ASI MINVOL1M 同式只切 COUNTRY，Sharpe 1.38→1.66、Fitness 0.73→0.83、原始 2Y 0.68→1.10，Margin 5.56→5.00 bp。原始 2Y 和 Fitness 平台硬检仍失败，无新独立归因。
- [V] 最近七个纽约日 11-23 至 11-29，固定原始 2Y≥1.58、Fitness≥0.75。Sharpe 下限 1.25→1.10 的去重母版 EUR 43→44、USA 8→10、ASI 101→101、KOR 0→1。四条新增 BRAIN 原始 2Y 分别为 2.32/1.72/1.75/1.72。四区两档同参 FULL 和硬检通过均为 0。
- [V][C] EUR/TOP2500/model77 复用 xAlwe16b，8 条 D1 NORMAL QUICK 只变 `ts_mean` 窗（5/10/15/33/44/55/66/88）。字段覆盖 82.59% / 日期 100%，历史同字段 24 条、两档 12/7。AST 核准，03:21:00 批次及两类指纹无命中。线上帮助无外部 spec 装载入口。03:20–06:20 为接续核查窗，待装载后核对两档、Fitness、原始 2Y 和首批 NORMAL 的实际派发。
- [V] DSH `hub-30-mx283d5t` / `session-403b9e24-95ab-4331-b025-296e4f9d30c8`，`dsh-opencode-go/deepseek-v4.1-flash`，Hub / flash / high / done，一轮，03:19:13–03:22:11。输入 51,613、输出 19,389、推理 0 tokens，24 次工具调用。主 Agent 核对独立 SQLite、平台、路由回执及 T05 索引 SHA。T05 更新接手指南，13 个相对链接和 11 个定向测试通过，正式读取入口切换待办。

## 2026-11-30 06:20 CST · 广州 D1 RA 完整巡检

- [V] 原始快照 `guangzhou_review_20261130_062027_5649360_BJT.json`，截止北京 06:20:28.653917、纽约 11-29 17:20:28.653917。前窗北京 00:20:28–03:20:28，本窗 03:20:28–06:20:28。同名 `_ledger.json` 保存 06:24:13 SQLite 核对，`_platform_dsh.json` 保存平台与 DSH 回执。

| 地区 | NORMAL FULL/QUICK | Alpha0 FULL/QUICK | 当日排队/在途/待对账/未观测 | 跨日排队/在途 | 最老跨日发出（北京） | 前窗→本窗 FULL/QUICK | 条/小时 前→本 | QUICK 两档 前→本 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EUR | 0/0 | 0/0 | 0/0/0/0 | 104/55 | 11-25 18:18:03 | 0/0→0/0 | 0→0 | 0/0→0/0 |
| USA | 0/0 | 0/0 | 0/0/0/0 | 24/16 | 11-28 00:25:22 | 0/0→0/0 | 0→0 | 0/0→0/0 |
| ASI | 0/0 | 0/0 | 0/0/0/0 | 0/16 | 11-27 04:54:03 | 0/0→0/0 | 0→0 | 0/0→0/0 |
| KOR | 0/0 | 0/0 | 0/0/0/0 | 0/32 | 11-25 20:20:12 | 0/0→0/0 | 0→0 | 0/0→0/0 |

- [V][U] 两窗无新增未观测。跨日 128 排队、119 在途为账面遗留。06:22:17 守护仍 active，单地区、4 槽、512 MiB，常规及已装载候补耗尽，NORMAL 0/4,500 后休眠 300 秒。文档阈值 4,200。06:24:13 当日无发批、`/simulations` 回执或 429。旧日最后有效额度头为北京时间 11-29 01:19:20，HTTP 201 余 2,810/5,000。INEFF-40 已核空队列换日，活跃派发换日和首批 NORMAL 待验。
- [V] USA 会计候补 248/256，两档 31/2。8 条缺子 ID 已单次对账。ASI 替代候补 256/256，两档 28/9。两条候补均收口，未触发早停。
- [V][U] 两窗 BRAIN 各 0 新建 IS/OS，已核新增 Useful 为 0，既有 Alpha 改标待定。无 FULL，每百条硬检通过率不适用。新增回测、PATCH、submit 均为 0。
- [V] EFF-37/INEFF-45 同式仅切 COUNTRY，Sharpe 1.38→1.66、Fitness 0.73→0.83、原始 2Y 0.68→1.10、Margin 5.56→5.00bp。原始 2Y 和平台 Fitness 仍 FAIL，原归因维持。
- [V] 七纽约日 11-23 至 11-29，固定原始 LOW_2Y_SHARPE≥1.58、Fitness≥0.75。Sharpe 下限 1.25→1.10 后去重母版 EUR 43→44、USA 8→10、ASI 101→101、KOR 0→1。4 条增量原始 2Y 为 2.32/1.72/1.75/1.72。四区两档同参 FULL 与硬检通过均 0。
- [V][C] EUR/TOP2500/model77 复用 `xAlwe16b`，8 条 D1 NORMAL QUICK 只变 `ts_mean` 窗（5/10/15/33/44/55/66/88），检验同业财报排序在不同平滑速度下是否保留正向信号。字段覆盖 82.59%/日期 100%，历史同字段 24 条，两档 12/7。06:24:13 AST 通过，批次与两类指纹无匹配。线上守护无外部 spec 装载参数。独立 sim CLI 会直接发批。06:20–09:20 保留 EUR 单地区，复核装载、首批 NORMAL、额度和两档命中。
- [V] DSH `hub-31-mx2eld6m` / `session-2a8e61b1-e146-4082-9edd-903d8165acb9`，`dsh-opencode-go/deepseek-v4.1-flash`，Hub / flash / high / done，一轮，输入 39,378、输出 9,963、推理 0 tokens，10 次工具调用。绑定与探测通过。T05 复核运行时入口，13 项定向测试通过，正式拆分与切换待办。


## 2026-11-30 09:20 CST · 广州 D1 RA 完整巡检

- [V] 原始快照 `guangzhou_review_20261130T011824540Z.json`，截止北京 09:18:25.759364、纽约 11-29 20:18:25.759364。前窗北京 03:18:25–06:18:25，本窗 06:18:25–09:18:25。同名 `_ledger.json` 保存 09:21:15 SQLite 核对，`_platform_dsh.json` 保存平台、服务和 DSH 回执。

| 地区 | NORMAL FULL/QUICK | Alpha0 FULL/QUICK | 当日排队/在途/待对账/未观测 | 跨日排队/在途 | 最老跨日发出（北京） | 前窗→本窗 FULL/QUICK | 条/小时 前→本 | QUICK 两档 前→本 |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| EUR | 0/0 | 0/0 | 0/0/0/0 | 104/55 | 11-25 18:18:03 | 0/0→0/0 | 0→0 | 0/0→0/0 |
| USA | 0/0 | 0/0 | 0/0/0/0 | 24/16 | 11-28 00:25:22 | 0/0→0/0 | 0→0 | 0/0→0/0 |
| ASI | 0/0 | 0/0 | 0/0/0/0 | 0/16 | 11-27 04:54:03 | 0/0→0/0 | 0→0 | 0/0→0/0 |
| KOR | 0/0 | 0/0 | 0/0/0/0 | 0/32 | 11-25 20:20:12 | 0/0→0/0 | 0→0 | 0/0→0/0 |

- [V][U] 两窗无新增未观测，跨日账面遗留 128 排队、119 在途。09:22:17 守护 active，单地区、4 槽、512 MiB，常规和已装载候补耗尽，NORMAL 0/4,500 后休眠 300 秒。配置文档为 4,200。09:21:15 纽约 11-29 无派发以及 `/simulations` 回执，旧日最后额度头为北京 11-29 01:19:20，HTTP 201 余 2,810/5,000。这是重启前的快照口径。
- [V] USA 会计候补收口 248/256，两档 31/2，8 条缺子 ID 已单次对账。ASI 替代候补收口 256/256，两档 28/9。未发现新的接续批次。
- [V][U] BRAIN 两窗合计 0 新建 IS/OS，已核范围新增 Useful 0，既有 Alpha 改标待定。无 FULL，硬检通过率不适用。Stage 4 无新候选，本次巡检主动派发、PATCH、submit 均为 0。
- [V] EFF-37/INEFF-45 平台复核，同式仅改模拟中性化 SUBINDUSTRY→COUNTRY，原始 2Y 0.68→1.10，Fitness 0.73→0.83，两项硬检仍 FAIL。无新独立对照。
- [V] 最近七纽约日 11-23 至 11-29，固定原始 2Y≥1.58、Fitness≥0.75，Sharpe 下限 1.25→1.10 后去重母版 EUR 43→44、USA 8→10、ASI 101→101、KOR 0→1。四条增量原始 2Y 为 2.32/1.72/1.75/1.72，各区两档同参 FULL、硬检通过均 0。
- [V][C] 保留 EUR/TOP2500/model77。财报排序平滑窗口是唯一变量，母版 xAlwe16b。字段覆盖 82.59%，日期覆盖 100%，同字段历史 24 条正向命中 12/7。09:21:15 已核 8 条 D1 NORMAL QUICK AST 无报错，批次和两类指纹 0 匹配。本地现有 `--normal-spec-dir` 装载功能以批次 ID 为文件名的副本验证通过，09:21 时线上入口尚未启用。
- [V] DSH hub-32-mx2kxvww，dsh-opencode-go/deepseek-v4.1-flash，Hub / flash / high / done，输入 78425、输出 28399、推理 0 tokens，40 次工具调用。 本地守护与广州报告共 12 项定向测试通过。T05 正式分离和切换仍待办。
- [V] 快照后复查。09:24:02 广州守护重启并启用 --normal-spec-dir；线上文件 SHA 与本地 spec 一致，09:24:19 发出 8 条 EUR/TOP2500/model77 D1 NORMAL QUICK，09:24:20 HTTP 201 余 4,992/5,000。09:27:16 批次 8/8 完成，0 在途，0 待对账，0 未观测，两档正向命中 8/3。首批 NORMAL 与当前纽约日额度已核，活跃运行跨日仍待验。 8 条 FULL 去重行均能关联独立 COMPLETED_FULL 原条目。09:24 上线由既有运维完成，本轮只读验收。
- [V] 09:27:49 二次原始快照见同名前缀 `_post_restart.json`。滚动本窗 EUR 0 FULL/8 QUICK、2.67 条/小时、两档 8/3，前窗 0。其余三区仍为 0，四区无当日任务在途或待对账。USA 2 条和 EUR 8 条 FULL 去重行无提交。第二份七日观察池 EUR 46→47，其余三区不变，各区匹配 FULL 和硬检通过仍为 0。
- [V] EFF-38/INEFF-46。八条 BRAIN 结果与母版 xAlwe16b 设置一致，表达式仅变 ts_mean 窗。5/10/15 窗 0mGpqWeK、np6N9bZd、LL8GWxgv 达观察池；5 窗 Sharpe 1.44、Fitness 0.96、原始 2Y 2.43，Margin 44.47bp。33–88 窗全部低于观察池 Sharpe 1.25 与 Fitness 0.75。八条均有 LOW_SHARPE、LOW_FITNESS、LOW_SUB_UNIVERSE_SHARPE FAIL，新 Useful 0。


## 2026-11-30 09:27 CST · 路线 ④ 常规候选接续验收

- [V] 按用户指定使用本机免密 SSH 与 SCP。程序和服务原件备份在广州 `/root/worldquont/data/ops-backup-ra-inbox.cQKY8Y/previous/`。81 项本地测试通过，本地与广州的 AST 和候选校验通过。
- [V] 广州守护 09:24:02 在原服务上启用 `--normal-spec-dir /root/worldquont/data/alphaforge_normal_specs`。单地区运行，4 总槽，地区上限 EUR:2/USA:2/ASI:1/KOR:1，内存上限 512 MiB。09:27:45 回读 active，启动后自动重启 0 次。
- [V] `RA-v4-EUR_M77_FINSTMT_MEAN_NORM-20261129` 在接入前无匹配批次或指纹。北京时间 09:24:19 发出 8 条 EUR/TOP2500/model77 D1 NORMAL QUICK，09:24:20 平台返回 HTTP 201，余 4,992/5,000。平台回读 COMPLETE 和 8 个子任务，广州 SQLite 于 09:26:55 全部落账。该平台日发出 8、完成 8、未观测 0、HTTP 429 为 0。
- [V][C] 8 条正向 Sharpe ≥0.80，3 条 ≥1.25。台账的 Sharpe/Fitness/2Y 分别为 `0mGpqWeK` 1.44/0.96/2.43、`np6N9bZd` 1.35/0.87/2.42、`LL8GWxgv` 1.28/0.80/2.39。09:20 巡检的快照后复查确认三条进入精修观察池。
- [V] 首批收口后，守护在 8/4,500 等待后续常规清单。线上切换点仍是 4,500，配置文档为 4,200。该批验收覆盖入队、发出和完成，持续补队及整日吞吐待观测。

- [V][C] 09:29:10 广州守护再次报 NORMAL 8/4,500 后休眠。按缺口准备 `S3-20261130-EUR-M77-FINSTMT-MEAN-SHORT-LOW-SHARPE.json`，单地区 EUR/TOP2500/model77，5 条 D1 NORMAL FULL。5 日窗只切 FULL 做同参基线，3/4/6/7 日对照只变平滑窗，主查 LOW_SHARPE≥1.58，随批复核原始 2Y、Fitness、Sub-Universe。09:30:08 广州 AST 和两类指纹复核通过。5 日仅与已完成 QUICK 桥接，四个新窗无匹配。待装载，线上无同名文件及批次。

## 2026-11-30 10:24 CST · 接续派发 5 条 FULL

- [V] 北京时间 10:19:33，距首批完成 52 分 38 秒。广州仍只完成 8 条 NORMAL QUICK，目录仅有首批清单。后续 5 条 FULL 已在本机准备，广州无同名批次或严格指纹。5 日窗的同参匹配仅为既有 QUICK。
- [V] 10:20:27 经 SCP 发布既有 `S3-20261130-EUR-M77-FINSTMT-MEAN-SHORT-LOW-SHARPE` 清单，未重启守护。10:22:29 守护自动取走，BRAIN 返回 HTTP 201，余 4,987/5,000。10:24:07 落账 5/5 FULL，未观测 0，最高 Sharpe 1.51，5 条均有硬检 FAIL。纽约 11-29 当日共完成 13 条，HTTP 429 为 0。守护继续等待新常规清单。


## 2026-11-30 10:34 CST · 按流程 ① 补足常规快筛队列

- [V] 10:26:48 台账 13 条完成，守护无可运行常规清单。此前两批共 13 条只覆盖同一方向的试跑与精修，无法支撑 3–4 小时的连续派发。
- [V][C] 广州最近 412 个 EUR/TOP2500 的 8 条 NORMAL QUICK 完成批次，中位 128 秒，p25 为 103 秒。EUR 2 个槽下，240 批估计可覆盖 3 小时 26 分至 4 小时 16 分。10:34 起跑，预计北京时间约 14:00–14:50 收口，实际以早停、耗时和换日回执为准。
- [V] 复用流程 ① 的 8 条常规快筛方式，采用仓库现有 core_50_50 和 admin_ts_regime 模板包。EUR/TOP2500 单地区，model25 122 批、model77 118 批，共 180 个首次纳入的 MATRIX 字段和 1,920 条 D1 NORMAL QUICK。字段来自 BRAIN /data-fields，覆盖率 ≥0.75、日期覆盖 ≥0.60。广州逐条 AST 复核通过，两类指纹无历史或批内命中。清单与字段快照位于 `data/alphaforge_v4_runs/20261130_eur_baseline_refill/`。
- [V] 10:33:10 发布 240 份 JSON。10:34:09 守护加载 240 批，两批 16 条进入平台，HTTP 201。10:36:13 首批 8/8 完成，随后自动补至两个在途批次，10:36:38 台账有 8 完成、16 在途、104 已物化排队，余 224 批已装入守护。实际换日和全窗吞吐待观测。
- [V] DSH 只读独立核验 `hub-33-mx2nfhx4`，`dsh-opencode-go/deepseek-v4.1-flash`，Hub / flash / high / done，2 次工具调用，输入 9,304、输出 8,561 tokens。主 Agent 以线上两批同时在途核实 EUR 2 槽，并复核广州原始台账。

