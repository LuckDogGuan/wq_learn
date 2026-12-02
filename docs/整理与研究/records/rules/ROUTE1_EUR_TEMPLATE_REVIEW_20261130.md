# 路线① EUR 模板筛选 · 2026-11-30

管理员论坛、王哥 Skill、顾问资料和各地区 RA 实现的模板总数另见 [全库模板盘点](GLOBAL_TEMPLATE_INVENTORY_20261130.md)。

## 续跑范围

- 北京时间 14:23:41，广州恢复 `RA-R1-20261130-EUR-*`。原计划 240 批、1,920 条，EUR/TOP2500 单地区，`model25` 122 批、`model77` 118 批。沿用原表达式、D1 NORMAL QUICK、`SUBINDUSTRY`、`decay=0`、`truncation=0.04`、`maxTrade=OFF`。这批是路线①停机前的快筛，冻结基础版的 FULL 历史结果作为另一个观察口径。
- 原系统服务的修改和启动由广州 SSH 策略限制。本轮使用 `worldquant-route1-resume.service` 用户级临时服务，四槽、512 MiB、最长四小时，沿用同一 runner、清单和 SQLite 台账。旧系统服务保持停用。Codex 既有巡检 `worldquant-d1` 改为路线①每三小时。路线⑤停止发单与巡检。
- 恢复前台账 168 QUICK 完成、16 已发、72 已物化排队。`023-MODEL25` 的 8 条通过平台原父任务、子任务以及逐式逐设置复核，补记 QUICK 完成。`022-MODEL77` 的父任务同样显示 COMPLETE，却返回了八个较早的其他字段结果，逐式匹配为 0。八条按单次对账记 `RESULTS_UNOBSERVED`。两批均不重发，明细见 `data/alphaforge_v4_runs/20261130_eur_baseline_refill/route1-recovered-022-023.json`。
- 首次复核于 14:27:40。累计 224 QUICK 完成，32 在途、48 已物化排队、8 未观测。续跑新增完成 48 条，其中 9 条 Sharpe ≥ 0.80、4 条 ≥ 1.25。续跑后未见队列外发单或 HTTP 429，平台最近回执日限额 5,000、余 4,934。
- 14:30:21 复核。累计 264 QUICK 完成，32 在途、8 已物化排队、8 未观测。续跑新增完成 88 条，其中 20 条 Sharpe ≥ 0.80、9 条 ≥ 1.25。续跑后未见队列外发单或 HTTP 429，平台最近回执余 4,894。路线⑤独立台账为 14 条完成、1 条历史未观测、0 条在途。
- 14:34:35 复核。累计 328 QUICK 完成，32 在途、72 已物化排队、8 未观测。四个时序模板族的本轮结果尚未回收。

## 模板范围与首轮结论

清单中有 16 个模板 ID。正向和反向合为一族，共 8 族。每个字段取已完成正反方向中较高的有符号 Sharpe，同地区、Universe、数据集、字段和完整模拟参数做配对。核心包计划 180 个字段，时序包计划 60 个字段，这 60 个字段均有核心包配对。统计区分 QUICK 与 FULL，排除精修批。技术未观测及方向不齐的组不进入模板配对。`x` 代表本批先做 21 天回填后的字段。

截至 14:34，核心包 `model25` 21 个、`model77` 20 个完整 QUICK 配对字段。首轮判断为 **有价值的快筛骨架 2 族、局部可用 1 族、当前用法偏弱 1 族、等待本批结果 4 族**。两档计数分别为 Sharpe ≥ 0.80 与 ≥ 1.25。按正反方向各算一个 ID，总数 16，已回结果的 8 个 ID 中有 3 个达到 1.25，均为反向。

| 模板族 | 仓库登记来源 | `model25` 两档 / 21 | `model77` 两档 / 20 | 首轮判断 |
| --- | --- | ---: | ---: | --- |
| `RA-TOP-03/04` · 原值行业 `group_zscore(x, industry)` | LD22811 | 14 / 14 | 10 / 6 | 两集均有重复命中，优先保留为主力对照 |
| `RA-TOP-01/02` · 5 日均值、66 日时序标准分、子行业排名 | SZ83096 | 14 / 11 | 2 / 2 | `model25` 效果较稳定，`model77` 中目前有两个字段过线 |
| `RA-ADM-01/02` · 22 日均值、子行业 `group_zscore` | 管理员 WL13229 | 0 / 0 | 10 / 2 | `model77` 局部可用，`model25` 本窗偏弱 |
| `RA-ADM-03/04` · 10 日线性衰减、子行业排名 | 管理员 WL13229 | 14 / 0 | 7 / 0 | 21 个字段有初筛信号，当前未打到 1.25，仅保留作对照观察 |
| `RA-TSR-01/02` · 66 日均值偏离、子行业排名 | 管理员 WL13229 | 待完成 | 待完成 | 历史 `model77` 11 个匹配设置组，最高 0.53 |
| `RA-TSR-03/04` · 252 日时序排名、子行业排名 | 管理员 KH94146 | 待完成 | 待完成 | 同上，历史最高 0.63 |
| `RA-TSR-05/06` · 22 日变化、子行业 `group_zscore` | 王哥 ZS59763 的 ATLAS 方法衍生 | 待完成 | 待完成 | 同上，历史最高 0.64 |
| `RA-TSR-07/08` · 120 日时序标准分、行业排名 | LD22811 | 待完成 | 待完成 | 同上，历史最高 0.49 |

历史 `model77` 时序包证据仅有 11 个完整设置组，四族全低于 0.80。同字段核心包仅一个组有任一族达到 0.80，因此这段历史只支持该字段组合整体偏弱。历史同设置组可能包含同一字段的不同中性化。单独看的历史 FULL 中，`RA-TOP-03/04` 在 `model25`、`model77` 的 Sharpe ≥ 1.25 命中为 6/18、5/11 组。历史字段范围与本轮不同，以上只作旁证。本轮 QUICK 尚未给出同参 FULL 或 RA 终检通过证据。

## 八族历史盘点与改良对照

广州 D1 台账按八种精确基式核对，包含正反方向和 21 日 MATRIX 回填，排除精修及额外变形。**仅看 Sharpe ≥ 1.25，有 7/8 族在某个场景命中。同时要求 Fitness ≥ 0.75，有 4/8 族命中，均为核心包。** 四个时序族的历史最高 Sharpe 依次为 1.56、1.49、1.40、1.21，各有 142 条 QUICK 记录，达到两项门槛的记录均为 0。这是历史命中情况，地区和设置按各自记录解读。

已查实 **3 个模板族有同字段、同设置、只改一处表达式后跨过 Sharpe 1.25 的案例**。其中 1 族的改版同时达到 Sharpe ≥ 1.25、Fitness ≥ 0.75。记录中的 Alpha ID 可定位原始回执。

| 原模板与数据 | 改良 | Sharpe | Fitness | ID |
| --- | --- | --- | --- | --- |
| WL13229 的 22 日平滑子行业 `group_zscore`，EUR/TOP2500/model77 财报排序字段，QUICK | `ts_mean` 的窗口缩到 5 日。10、15 日也过 Sharpe 1.25 | 1.22 → 1.44（10、15 日为 1.35、1.28） | 0.75 → 0.96 | `xAlwe16b` → `0mGpqWeK` |
| WL13229 的 10 日衰减后子行业排名，USA/TOP3000/analyst_revision_horizons 季度 EPS 上修字段，QUICK | 在衰减前加 `ts_rank(x,252)` | 0.97 → 1.41 | 0.44 → 0.74 | `6XGxvZ5O` → `RR5nb5oj` |
| SZ83096 的 5 日均值、66 日时序标准分、子行业排名，同一 USA 字段，QUICK | 在 5 日均值前加 `ts_av_diff(x,66)`。加 `ts_rank(x,252)` 也过 Sharpe 1.25，达到 1.27 | 1.19 → 1.36 | 0.54 → 0.65 | `omP2MRxJ` → `2rGbwx98` |

第一族另有同设置 FULL 对照，5→3 日时 Sharpe 1.44→1.51、Fitness 0.96→1.03、2Y 2.43→2.45，低 Sharpe 和子股票池仍有 FAIL。`legWZRVA` → `RR5mLk8n`。后两族的 USA 对照通过逐式、完整设置复核，旧台账引用的 `A1LMJpeg` 来自另一个字段和不同设置，比较使用上表重新找到的同字段基线。

全仓另有 224 个已登记的旧论坛模板。2026-10-12 旧审计及本次 D1 台账均没有 `admin.catalog.*` 精确 ID 结果，它们的逐模板有效数仍待核。见 [224 个模板的历史审计](../../../memory/empirical_reviews/20261012_224模板服务器结果_README.md)。

## 来源核验

模板归属以派发清单的 `author_id` 和 [runner 实际模板定义](../../../../wq_research_v2/src/wq_research_v2/daemon_ra_runner.py#L1333) 为准。该清单的 `canonical_post_id` 未填写，以下原文支持方法归属，精确公式均以仓库实际实现为准。独立 Stage 0 的近似 22 日平滑骨架另归王哥 `S0-T2`，本轮 `RA-ADM-01/02` 仍按派发归属 WL13229。

- 管理员 WL13229 的 [Machine Alpha 模板基础](https://support.worldquantbrain.com/hc/zh-cn/community/posts/24497520676119) 与 [衰减和换手研究](https://support.worldquantbrain.com/hc/zh-cn/community/posts/43567319117079)。
- 管理员 KH94146 的 [单数据集 Alpha 技巧](https://support.worldquantbrain.com/hc/zh-cn/community/posts/26120715229463)。
- Top100 的 [LD22811 挖掘经验](https://support.worldquantbrain.com/hc/zh-cn/community/posts/40929650605207) 和 [SZ83096 D1 复盘](https://support.worldquantbrain.com/hc/zh-cn/community/posts/42509573118999)。
- 王哥 [ATLAS Skill](<C:/Users/31186/.gemini/config/skills/worldquant-brain-cyber-game-king/SKILL.md>) 中的时序层与行业分组层。
- 只读溯源复核 `hub-45-mx2vpybj`，`dsh-opencode-go/deepseek-v4.1-flash`，状态 done，输入 100,994、输出 22,358、推理 0 tokens。主 Agent 独立核对实际队列清单、来源存档及广州任务级数据。

当前记录为阶段性盘点。终稿以 240 批完成、早停或技术未观测收口后导出的同设置配对为准。相关性和 FULL 硬检各自保留结果，模板启停按 [ADR-0003](../../../adr/0003-template-screening-and-mutation-before-reuse.md) 取证。

## 17:08 收口复盘与 5:5 接续

旧清单 240 批均已收口，台账记录 1,800 条 `COMPLETED_QUICK`、120 条 `RESULTS_UNOBSERVED`，在途和待对账各 0。重启后新增 1,624 条完成，最后一次完成于 16:33。重启后 `/simulations` 未见 HTTP 429。最近纽约当日额度响应为 16:31 的 HTTP 201，日限额 5,000、余 3,286。

| 数据集 | QUICK 完成 | 未观测 | Sharpe ≥ 0.80 | Sharpe ≥ 1.25 | Sharpe ≥ 1.25 且 Fitness ≥ 0.75 |
| --- | ---: | ---: | ---: | ---: | ---: |
| `model25` | 928 | 48 | 255 | 166 | 101 |
| `model77` | 872 | 72 | 229 | 112 | 99 |
| 合计 | 1,800 | 120 | 484 | 278 | 200 |

上表按广州台账原始任务行计。在这批里，616 个完成行的 Alpha ID 在当前快照与已有历史快照中对应多个不同指纹。开始累计 100 次时先分开搁置这些行，待按平台表达式确认。按当前可归属结果，8 个骨架均达到 100 次，核心四族各 184 条，时序四族各 112 条。全库初始进度表共 570 个骨架，255 个有可归属结果，22 个累计达到 100 次。初始进度包含旧快照和本批收口结果，有 460 个 Alpha ID 的交叉指纹待核，逐模板缺口见 `data/exports/route1_template_rotation_progress_20261130.json`。

按同设置有完整模板结果的字段看，`model25` 的核心包里原值行业 `group_zscore` 在 86 个字段中有 47 个达到 Sharpe 1.25。两包同时完成的 30 个字段中，252 日时序排名模板在 16 个字段上超过其余模板至少 0.05 Sharpe。`model77` 的核心包里原值行业 `group_zscore` 在 80 个字段中命中 42。在两包均完成的 28 个字段中，原值行业 `group_zscore` 有 9 个、王哥 22 日变化＋子行业 `group_zscore` 有 8 个字段超过其余模板至少 0.05。上述比较为台账快筛统计。BRAIN 逐条核对了两个数据集的最高 Alpha，`omPq8vVv` 为 Sharpe 3.51、Fitness 3.09，`2rGpY2q5` 为 2.56、2.42，两条均未通过 `LOW_SUB_UNIVERSE_SHARPE`。

新轮动首批 `RA-R1-ROTATION-20261130-EUR-001-MODEL25` 的 8 条本地清单通过 AST 和广州两类指纹核对。4 条以已有同坐标结果支持的 252 日时序排名和 120 日时序标准分为对照，4 条来自尚待验证的非线性和分组模板，4 个字段分别共享设置。原拟用 `model77` 的 8 条均有历史命中，已排除。广州 SFTP 上传被自动审批拒绝，首批尚未发出，新轮动发单和完成均为 0，两个队列断点未推进。

Codex 每 3 小时定时任务状态为 `ACTIVE`，提示词已采用每模板 100 次、逐个轮动及 5:5 配额。该工具未提供立即执行模式，17:08 启动的巡检在本会话执行。DSH 只读核验 `hub-3-mx31psfr` 已完成，实际 `dsh-opencode-go/deepseek-v4.1-flash`，输入 13,397、输出 1,405 tokens。原始快照见 `data/alphaforge_v4_runs/20261130_eur_baseline_refill/route1-template-final.json`。

## 17:32 巡检与下一批断点

广州 SQLite 以 `mode=ro` 的等效 CLI 只读方式打开，确认 WAL 模式。路线①旧 EUR 清单收口结果仍为 240 批、1,800 条 QUICK 完成与 120 条已单次对账的未观测，排队、在途、待对账均为 0。未观测包括 80 条读取超时，502、504、连接失败、进度停滞、父任务串回历史子项各 8 条。服务 `worldquant-route1-resume.service` 已退出，PID 为 0。

| 地区 | 14:32:26–17:32:26 NORMAL QUICK / FULL | 同窗 ALPHA0 QUICK / FULL | 同窗新增未观测 | 跨日其他批次排队 / 账面已发 |
| --- | ---: | ---: | ---: | ---: |
| EUR | 1,496 / 0 | 0 / 0 | 112 | 104 / 55 |
| USA | 0 / 0 | 0 / 0 | 0 | 24 / 16 |
| ASI | 0 / 0 | 0 / 0 | 0 | 0 / 16 |
| KOR | 0 / 0 | 0 / 0 | 0 | 0 / 32 |
| DEU | 0 / 0 | 0 / 0 | 0 | 0 / 32 |
| IND | 0 / 0 | 0 / 0 | 0 | 0 / 3 |
| AMR、CHN、GBR、GLB、HKG（各区） | 0 / 0 | 0 / 0 | 0 | 0 / 0 |

新增 1,496 条中 187 条同时达到 Sharpe 1.25 和 Fitness 0.75。纽约 11 月 30 日累计 NORMAL QUICK 1,624 条，FULL 完成 0，另有 FULL 去重跳过 8 条。最近额度头为北京时间 16:31:39 的 HTTP 201，余 3,286 / 5,000，近窗无 429。在途列为跨日旧任务的账面状态，平台实时状态仍未经复查。无新 FULL 终检候选，本轮 PATCH 与提交均为 0。

按实际表达式和完整设置重算指纹。样本优先归属精确登记骨架，找不到精确骨架时才采用原有的输入回填适配规则。每个指纹全库只归属一次。570 个登记骨架中，246 个有结果（18,383 QUICK、6,378 FULL），19 个满 100 次。126 个至少一次同时达到快筛两项线，120 个已有结果但尚未命中，324 个无可计结果。上述命中数适用于快筛观察。截至本轮，逐模板匹配对照和可执行性仍需按研究坐标确认。保留上轮 22 个的统计快照供追溯。

BRAIN 回读确认 `6XGpk2VG`、`2rGpY2q5`、`E5mG9YYG` 分别对应 086、086、088 批的原字段。148、148、156 批的别名字段记录分别共用上述 ID，另做待证。三个已确认指纹纳入重算，尚有 457 个冲突 ID 待回读。另复核 EUR/model77 同字段、同设置的单轴改良，QUICK 将均值窗 22→5 日时 Sharpe 1.22→1.44、Fitness 0.75→0.96（`xAlwe16b` → `0mGpqWeK`）。FULL 将均值窗 5→3 日时 Sharpe 1.44→1.51、Fitness 0.96→1.03、原始 2Y 2.43→2.45（`legWZRVA` → `RR5mLk8n`）。3 日窗的 LOW_SHARPE 和 LOW_SUB_UNIVERSE_SHARPE 仍为 FAIL。

下批本地清单为 USA/TOP3000/`ai_equity_alpha` 的 `RA-R1-ROTATION-20261130-USA-001-AI-EQUITY-ALPHA-BUZZ`。以两条市场关注度字段、12 与 15 日两个窗口做四组同字段同设置配对，检验关注度变化经衰减和分组后的横截面信号。字段覆盖 88.01%，日期覆盖 95.07%，VECTOR 只用 `vec_avg`。已验证良好池的 `R1-4481f708df40`（WL13229，`RA-NLG-01`）有 71 个样本，缺 29。22 日窗的基线 `QPWlvggW`、`E5maQZ1J` 已核实，Sharpe/Fitness 分别为 1.68/1.16、1.25/0.80。未验证池的 `R1-cf85c9c0a40e`（KH94146，`RA-NLG-03`）有 70 个样本，缺 30。它在同坐标的 10 条历史结果中无两项同时达线。

8 条 D1 NORMAL QUICK 均通过现有清单入口和 AST 检查，广州两类指纹与批次 ID 无命中。广州自动审批拒绝了本轮的首份 MATRIX 清单上传。重新计数后，MATRIX 两骨架已满 100，后续使用当前 VECTOR 清单。两池计划各 4 条，本轮和累计实际均为 0 / 0，实际比例与偏差暂无法计算。两个断点均保留在各自首项。现有旧 EUR 多模板清单留作历史预检记录。

逐模板断点与逐指纹样本见 `data/exports/route1_template_rotation_state_20261130_1730.json` 和同时间的 `route1_template_rotation_samples_20261130_1730.jsonl`。DSH `hub-4-mx328mvk` 已完成，实际模型为 `dsh-opencode-go/deepseek-v4.1-flash`，输入 27,452、输出 9,722、推理 0 tokens。其旧快照计数和缺分池断点结论已复核。标准 8 条按 4+4 分配符合计划。

## 用户指令 · 路线①锁定 EUR

用户明确要求后续只运行 EUR，按不同 category 用华子哥 WebDataScope 筛选字段。以上 USA 候选已撤下，两池断点仍待 EUR 合格候选实际分配。按 [EUR 锁定与字段筛选](../../workflow/D1_RA_BASELINE_V1_TEMPLATE_ROTATION_PLAN.md#eur-锁定与字段筛选) 接续。

### 华子哥 WDS 初筛与当前字段核验

只筛 EUR D1。WDS 归档的 IS 数据截至 2026-02-19，OS 数据截至 2025-10-19。先取 WDS 前 20 个数据集，再按 BRAIN 当前返回的 category 和 Universe 验证。以下均为 EUR/TOP2500 的 D1 MATRIX。

| Category / dataset | 当前字段与覆盖 | 接续依据 |
| --- | --- | --- |
| model / `model238` | `regional_peer_investment_concentration_rank_d1` 覆盖 96.25%、日期覆盖 95.07%、Alpha 0。 `global_screening_factor_alignment_rank_d1` 覆盖 96.27%、日期覆盖 95.07%、Alpha 1。44/44 个返回字段达到覆盖门槛。 | 优先看风格契合度与同业持仓拥挤。历史同坐标 NORMAL QUICK 216 条、两项快筛命中 18，FULL 240 条、命中 14。先对照已归属样本与指纹，再按 NORMAL/ALPHA0 次序选字段和配两池。 |
| news / `news46` | `mws46_ravenpack_mean_nip` 覆盖 90.81%、日期覆盖 95.07%、Alpha 27。11 个返回字段中 7 个达到覆盖门槛。 | 以新闻冲击为研究假设，先检查 D1 更新频率与同坐标对照，保留在筛选队列。广州暂无该坐标完成样本。 |
| analyst / `analyst10` | `anl10_cpxrevise_ratio_to_consensus_fy2` 覆盖 83.58%、日期覆盖 100%、Alpha 24。返回的 50 个字段中 34 个达到覆盖门槛。 | 广州旧坐标的 64 条 QUICK 只有 1 条达到 Sharpe 0.80，符合早停条件。保留旧筛法证据，只有新的字段机制及匹配对照成立时重新考虑。 |

`fundamental86`、`risk60`、`model239`、`insiders12` 在本次 TOP2500 和 TOP1200 的 MATRIX 查询均为空。 `news21` 在 TOP2500 达到覆盖门槛的字段是会议日期编码，此轮跳过。广州路线①服务未在运行，轮动台账仍为零发单。

## 20:20 巡检 · EUR 两池等待配对

北京时间 17:20–20:20，BRAIN 返回新建 IS、OS 各 0。20:21 广州用户级路线①服务停机、PID 0，旧系统服务 `worldquant-v2-deu-ra.service` 停用且 PID 0，内存上限仍为 512 MiB。主库和 runner 日志最后写入 16:33，WAL 大小为 0，最后写入 17:08。由这些证据推断本窗 EUR 的 NORMAL/ALPHA0 各 0 QUICK、0 FULL、0 新增未观测，对下列各 category 和数据集均未见增量。广州自动审批拒绝本轮只读 SQL 和 SQLite 快照下载，任务级增量、旧在途和新额度未直接复查。沿用最近已核实的额度响应，16:31:39 HTTP 201，余额 3,286/5,000，纽约 11 月 30 日 NORMAL QUICK 1,624，NORMAL FULL 和 ALPHA0 均为 0。原 240 批累计 1,800 QUICK、120 条已单次对账未观测，原清单无待对账或在途。另有旧 EUR 批次账面排队 104、已发 55，平台实时状态待核。

完整登记仍为 570 骨架，246 个有样本，19 个满 100。历史至少一次同时达到 Sharpe 1.25、Fitness 0.75 的有 126 个，其中 17 个已满 100。余下 444 个中，120 个已有结果且尚无两项同时达线，324 个无可计结果。全库去重 QUICK 18,383、FULL 6,378，累计缺口 52,708，457 个指纹冲突 Alpha ID 待核。跨坐标快筛命中单独留存，分池资格继续看目标研究坐标的对照证据。

WDS 用 2026-02-19 IS、2025-10-19 OS 快照。交叉核对 EUR D1 归档中的 19 个精确 Universe × dataset 坐标和现有样本；这些坐标里，已有快筛达线的模板均已满 100。BRAIN 回读支持 EUR D1 TOP2500、TOP1200 和下表拟用中性化设置。三小时增量与历史样本分别留证。

| Category / 坐标 | WDS 与 BRAIN 字段 | 历史 QUICK / FULL · 同时过快筛线 | 本轮判断 |
| --- | --- | --- | --- |
| model / `model238` TOP2500 | WDS 第 12，Sharpe 高于地区均值 0.0536，产率 2.07%。44/44 MATRIX 达覆盖门槛。地区同业机构持仓集中度字段 96.25% / 95.07%，Alpha 0。全球风格契合度 96.27% / 95.07%，Alpha 1。 | 216 / 240 · 18 / 14 | 持仓偏好与风格契合度的 FULL 历史对照可复用，TOP2500 逐字段 WDS 归档待补。 |
| news / `news46` TOP1200 | WDS 第 10，Sharpe 高于地区均值 0.0584，产率 4.23%。7/11 MATRIX 达覆盖线。新闻冲击 `mean_nip` 为 90.81% / 95.07%、Alpha 1，WDS 为周频且分布漂移 0.5542。 `sum_ssc` 和 `sum_relevance` 更稳定，零值占比分别 90.39% 和 87.22%。 | 0 / 0 · 0 / 0 | 有精确档案，缺同坐标良好池对照；优先保留冲击和关注度假设。TOP2500 的逐字段 WDS 档案待补。 |
| model / `model25` TOP1200 | 有同 Universe 归档，WDS 第 56，产率 37.43%，Sharpe 低于地区均值 0.0344。 | 0 / 16 · 0 / 2 | 两条命中归属的骨架已满 100，暂无需补量的良好池对照。 |
| analyst / `analyst10` TOP2500 | WDS 地区级第 19，沿用原覆盖复核。 | 64 / 0 · 0 / 0 | Sharpe ≥ 0.80 为 1/64，保留早停。 |

两个分池断点保留。旧 USA 候选的两个编号只作撤下前的历史记录，当前 EUR 下一批和两个池的可派候选均为空。本轮和累计已发均为 0/0，有结果完成均为 0/0，实际比例与偏差不可计算。新增批次、待对账、PATCH、提交均为 0。

| 新回读的历史 FULL 对照 | 只改一项 | 结果 |
| --- | --- | --- |
| `model238` · `R1-173bbd0c1768` · PC26B-E5/E6，92 FULL，缺 8 | `xAlXxJwN` → `j2VNZqlQ`，流动性门槛 0.12→0.08，完整设置一致 | Sharpe 1.32→1.38，Fitness 0.82→0.86，Margin 10.75→11.20 bp，四项硬检仍 FAIL。记 EFF-39。 |
| `model238` · `R1-eb0788fbf0a9` · S388G-TOP-04，18 QUICK + 24 FULL，缺 58 | `78GbxbA1` → `RR5QNdmo`，表达式不变，模拟 decay 2→4 | Sharpe 1.73→1.66，Fitness 0.99→0.93，原始 2Y 2.21→2.16，Margin 6.92→7.31 bp。子池和 Fitness 仍 FAIL。记 INEFF-47。 |

`model77` 窗口改良 EFF-38 再次回读一致。派发条件仍是 EUR 同模式 4+4、逐字段 WDS 证据及广州实时额度、指纹和在途复核。逐模板来源、指纹和进度沿用 17:30 快照。本轮差量证据及 DSH 回执见 `data/exports/route1_eur_rotation_review_20261130_2020.json`。

DSH Hub `hub-5-mx38j5n4` 已完成，实际模型 `dsh-opencode-go/deepseek-v4.1-flash`，输入 57,652、输出 23,796、推理 0 tokens。主 Agent 复核 DSH 给出的模板计数和 `model238` 的 216 条 QUICK、18 条命中，确认五个 QUICK 骨架均已满 100。旧逐条样本未保存队列类型，坐标表只按 QUICK/FULL 计数。

## 23:20 巡检 · 广州 WAL 直查与历史 FULL 对照

北京时间 20:18:09–23:19:19，BRAIN 新建 IS/OS 各 0。广州通过只读 SQLite 直接核对 WAL 可见台账。EUR 本窗 NORMAL、ALPHA0 的 QUICK/FULL、新增未观测及 HTTP 429 均为 0。原清单 240 批仍为 1,800 QUICK（model25 928、model77 872）、120 个已单次对账的未观测（48、72），在途和待对账各 0。纽约 11 月 30 日 NORMAL QUICK 完成 1,624（832、792），未观测 112（48、64），FULL 和 ALPHA0 完成均为 0。最近有效额度头仍是北京时间 16:31:39 的 HTTP 201，余 3,286/5,000，本窗没有较新额度头。路线①用户服务 inactive/PID 0，旧系统服务 inactive/disabled/PID 0。其他 EUR 历史批次账面留有 104 条排队、55 条已发 FULL，涉及 8 个已发批次，实时平台状态待核。

模板登记 570 个，246 个有结果，19 个满 100。全库按指纹去重确认 18,383 QUICK、6,378 FULL，缺口 52,708，457 个冲突 Alpha ID 待回读。历史快筛两项同时达线 126 个（满 100 的 17 个），其余 444 个含 120 个有样本但未达两项线和 324 个无可计样本。各研究坐标另行判断良好池资格。证据文件逐项列出 19 个满 100 的骨架、来源及 EUR 坐标表现。

| Category / 坐标 | 本窗增量 | 核验与接续 |
| --- | ---: | --- |
| model / model238 TOP2500 | 0 | WDS 地区级第 12，产率 2.07%，Sharpe 高于地区均值 0.0536。BRAIN 44/44 MATRIX 达覆盖线，持仓集中度字段 Alpha 0、风格契合度 Alpha 1。TOP2500 逐字段 WDS 档案仍缺。 |
| model / model25 TOP1200、TOP2500；model77 TOP2500 | 0 | model25 的 WDS 精确档案只有 TOP1200，当地 FULL 命中骨架均已满 100。TOP2500 两集保留下面的 FULL 对照，逐字段 WDS 档案仍缺。 |
| news / news46 TOP1200 | 0 | WDS 第 10，产率 4.23%；BRAIN 7/11 MATRIX 达覆盖线。优先跟踪新闻冲击与关注度字段，同坐标无良好池对照。 |
| analyst / analyst11 TOP1200 | 0 | WDS 地区级第 120，产率 66.30%，Sharpe 低于地区均值 0.1922。行业内税项相对位置字段 `anl11_cit1reg_industryperc` 月频、有单边分布，漂移 0.2092；BRAIN 为 MATRIX，覆盖 88.52%、日期覆盖 95.07%、Alpha 1。缺当地对照，低优先。 |
| analyst / analyst10 TOP2500 | 0 | 原方案 1/64 达 Sharpe 0.80，维持早停。 |
| shortinterest / shortinterest6 TOP2500 | 0 | BRAIN 11/11 MATRIX 达覆盖线，缺精确 WDS 逐字段档案。尚缺样本的 QUICK 骨架只有一次两项达线。 |

WDS 使用 2026-02-19 IS、2025-10-19 OS 快照，19 个带逐字段档案的 EUR D1 坐标均为 TOP1200。本轮同模式 4+4 合格配对为空。良好池和未验证池本轮及累计均为 0/0 条已发、0/0 条有结果，实际占比与偏差无分母。两个断点保留，本轮发批、PATCH 与提交均为 0。

| 对照 | 唯一变化与结果 | 终检缺口 |
| --- | --- | --- |
| EFF-40 · model77 · `3qGrkk5P` → `xAl8Jl3J` | 模拟中性化 CROWDING → REVERSION_AND_MOMENTUM。Sharpe 1.54→2.09、Fitness 0.96→1.14，Margin 7.75→5.94 bp | 子池 Sharpe 0.63/1.09、IS Ladder 1.45/1.58 仍 FAIL |
| EFF-41 · model25 · `P0PWxQvM` → `d59XowoJ` | 模拟中性化 INDUSTRY → SUBINDUSTRY。Sharpe 1.54→1.69、Fitness 0.99→1.12、Margin 19.64→20.40 bp | 子池 Sharpe 0.67/0.88、原始 2Y 0.76/1.58 仍 FAIL |

DSH `hub-6-mx3ez9qt` 完成只读计数核验，实际模型 `dsh-opencode-go/deepseek-v4.1-flash`，输入 29,295、输出 8,953、推理 0 tokens。其回执列出的旧 USA 编号是已撤下的历史候选，EUR 两池断点未推进。逐模板、SQL、字段及 BRAIN 原始设置证据见 `data/exports/route1_eur_rotation_review_20261130_2320.json`。


## 02:20 巡检 · EUR 坐标交叉核验（2026-12-01）

北京时间 11 月 30 日 23:20 至 12 月 1 日 02:20，BRAIN 新建 IS、OS 各 0，补查 23:19:19 至 02:26:20 仍各 0。广州 02:26 的路线①用户服务 inactive/PID 0，旧 runner disabled/inactive/PID 0。主库与 runner 日志仍最后写于11 月 30 日 16:33，WAL 仍为 0 字节、最后写于 17:08。文件状态与 BRAIN 一致，支持推断本窗各 EUR category 的 NORMAL/ALPHA0 QUICK/FULL 和未观测新增均为 0。当前主机缺少 `sqlite3`，自动审批拒绝只读 Python SQL 和快照下载，本轮无法逐任务直查或确认当窗 429。上一轮 WAL 直查的纽约 11 月 30 日累计为 1,624 NORMAL QUICK，其余 0。最近已核额度头为11 月 30 日 16:31:39 HTTP 201，余 3,286/5,000。

原 `RA-R1-20261130-EUR-*` 240 批的上轮直查结果维持归档：model25 完成 928 QUICK、48 未观测，model77 完成 872 QUICK、72 未观测。120 条均已各对账一次，原批无在途或待对账，未重发。另外的旧 EUR 批次账面有 104 排队、55 已发 FULL，实时平台状态待核。

独立核对逐样本文件的 D1 设置、模式与全局唯一指纹。570 个骨架中 246 个有样本，19 个满 100。历史至少一次同时达到 Sharpe 1.25、Fitness 0.75 的有 126 个，其中 17 个已满 100。120 个有样本但未同时达线，324 个无样本。可归属样本 QUICK 18,383、FULL 6,378，距离每骨架 100 次累计差 52,708，457 个冲突 Alpha ID 待回读。逐模板来源、研究坐标和既有样本见 17:30 轮动快照。历史筛选命中单列，良好池资格按拟跑坐标判断。

| Category / 坐标 | WDS 与 BRAIN 交叉核验 | 入队判断 |
| --- | --- | --- |
| model / model25 TOP1200 | 19 个有逐字段档案的 EUR D1 坐标交集里，仅该坐标有可归属结果（16 FULL、2 条快筛达线）。平台回读两条均为 `R1-87deda3f768e`，骨架已满 100。达线字段 `value_momentum_region_percentile` 当前覆盖 94.67% / 100%、Alpha 1，历史 WDS 字段表无此项。 | 没有可用于本轮补量的良好池配对。 |
| model / model238 TOP2500 | WDS 地区第 12、产率 2.07%、Sharpe 较均值高 0.0536。BRAIN 44/44 MATRIX 覆盖达线。优先字段为地区机构持仓集中度和全球风格契合度。 | TOP2500 的逐字段 WDS 档案仍缺。 |
| news / news46 TOP1200 | WDS 地区第 10、产率 4.23%，BRAIN 7/11 MATRIX 达线。新闻冲击 `mean_nip` 覆盖 90.81% / 95.07%、Alpha 1。 | 缺同坐标良好池对照。 |
| news / news50 TOP1200 | WDS 地区第 58，产率 2.75%，Sharpe 较均值低 0.0496。新闻实体事件数可检验关注度；`mws50_rp_story_event_count` WDS 分布漂移 0.1107，BRAIN 为 VECTOR，78.63% / 95.07%、Alpha 4。 | 保留待核；多实体取值需先按 VECTOR 规则验证，且缺同坐标对照。 |
| news / news31 TOP1200 | 新闻新颖度字段 `nws31_d1_noveltycounts` 的 WDS 漂移 0.1752，BRAIN 为多窗口 VECTOR，覆盖 90.95%、Alpha 1、日期覆盖未返回。 | 日期覆盖和向量语义待核。 |
| fundamental / fundamental6 TOP1200 | 税前经营结果方向以季度 `fnd6_cptnewq_ibq` 核对，WDS 地区第 129，字段漂移 0.5639。BRAIN 覆盖 50% / 100%、Alpha 326。 | 不通过覆盖门槛。 |
| analyst / analyst14 TOP1200 | 分析师评级 `anl14_meanrating` 的 WDS 漂移 0.0891。BRAIN 覆盖 50% / 100%、Alpha 346。 | 不通过覆盖门槛。 |

WDS 快照 IS 2026-02-19、OS 2025-10-19。其余坐标维持上轮结论，`analyst10/TOP2500` 维持早停。新轮动无合格 EUR 4+4。两池本轮和累计各 0/0 发出、0/0 有结果，实际占比与偏差无分母，两个断点保留。发批、PATCH 和提交均为 0。

新复核 EFF-42。`EUR/TOP2500/model25`、`R1-881728c66027`、`value_momentum_region_percentile` 的两组历史 FULL，平台设置各组完全一致，仅放宽流动性门槛。STATISTICAL 组 0.55→0.40（`gJrO75mQ`→`0mG3nGJ2`），Sharpe 1.58→2.22、Fitness 0.83→1.38、Margin 5.52→7.82 bp。CROWDING 组 0.55→0.35（`88G9kw2a`→`np6JGN2l`），Sharpe 1.53→2.17、Fitness 1.01→1.63、Margin 10.67→14.20 bp。两组子池绝对 Sharpe 均上升，平台限值也上升，改后分别 1.02/1.15 与 1.07/1.13，均 FAIL。改后原始 LOW_2Y_SHARPE 未返回。结论限于该字段及两套设置。

完整证据见 `data/exports/route1_eur_rotation_review_20261201_0220.json`。

DSH `hub-7-mx3lnn1c` 完成。实际模型 `dsh-opencode-go/deepseek-v4.1-flash`，Hub/flash/high，输入 64,031、输出 25,173、推理 0 tokens，35 次工具调用。其不足 100 模板未见当地双达线与主核验一致。逐样本与 BRAIN 回读确认 model25 的两条命中同属一个已满 100 的骨架，且 EFF-41 来自 TOP2500，不能作为 TOP1200 的可派证据。

## 05:20 巡检 · EUR 字段与历史对照（2026-12-01）

北京时间 02:20–05:20，BRAIN 新建 IS、OS 各 0，补查至约 05:30 仍各 0。05:32 广州路线①服务 inactive、PID 0，旧 runner disabled、inactive。主库及空 WAL 的 SHA-256 与上轮一致，runner 日志无新写入。三项证据支持本窗 EUR 各 category 的 NORMAL/ALPHA0 QUICK/FULL 和未观测增量均为 0。远端本轮缺少 `sqlite3`，无 SQL 直查或新额度头。11 月 30 日纽约平台日最后直查共 1,624 NORMAL QUICK（model25 832、model77 792），最近已知额度头 11 月 30 日 16:31:39 余 3,286/5,000。本窗 429 未直查。

原清单 240 批维持收口，model25 完成 928 QUICK、48 未观测，model77 完成 872 QUICK、72 未观测。120 条均已各对账一次。原清单在途和待对账各 0。本轮未发生重发。另有历史 EUR FULL 104 条账面排队、55 条账面已发，平台当前状态待验。

逐样本重核 D1、全库去重指纹和模板编号。570 个骨架中 246 个有结果，19 个满 100、227 个有样本但未满、324 个无样本。126 个曾同时达到 Sharpe 1.25 和 Fitness 0.75，其中 17 个满 100。120 个有样本但尚未同时达线。累计 18,383 QUICK、6,378 FULL，缺 52,708 个样本，457 个冲突 Alpha ID 待核。EUR 共 7,359 个归属样本，WDS 19 个精确坐标交集只有 model25/TOP1200 的 16 FULL。

| Category / 坐标 | 本轮核对 | 入队判断 |
| --- | --- | --- |
| model / model238 TOP2500 | WDS 地区产率 2.07%，Sharpe 较地区均值高 0.0536。当前共有 44 个 MATRIX 达覆盖门槛。机构风格契合度字段覆盖 96.27% / 95.07%、Alpha 1，同侪集中度 96.25% / 95.07%、Alpha 0。已归属 FULL 240 条，两项快筛达线 14 条，其中 8 条属于不足 100 的骨架。 | 两个优先字段的同坐标 WDS 分布仍缺。 |
| news / news46 TOP1200 | WDS 有 29 个精确字段。BRAIN 7/11 MATRIX 达覆盖线，`mws46_ravenpack_mean_nip`、`mws46_ravenpack_sum_nip`、`mws46_ravenpack_sum_story_count` 均为 90.81% / 95.07%、Alpha 1。历史分布漂移分别 0.5542、0.0193、0.1385，零比例分别 0.03%、90.21%、56.26%。 | 保留新闻冲击与新闻频次假设，等待同坐标良好池对照。 |
| other / other395 TOP1200 | WDS 有 210 个精确字段，最高近期覆盖 66.6%。BRAIN 当前 MATRIX、VECTOR 均返回 0。 | 本轮候选未过覆盖门槛。 |
| analyst / analyst10 TOP2500 | 原方案 1/64 达 Sharpe 0.80。 | 维持早停。 |

WDS 快照 IS 2026-02-19、OS 2025-10-19。EUR 仍无合格 4+4。良好池与未验证池本轮及累计都各 0 条已发、0 条有结果。实际占比和偏差无分母，两池断点保留，下一批待定。新增批次、PATCH 和提交均 0。

EFF-43 在 model238/TOP2500 的两组 D1 FULL 历史回测中，组内同式且完整设置仅将中性化由 `REVERSION_AND_MOMENTUM` 改为 `COUNTRY`。交叉分组 `vRYaLkwd`→`gJr71nvg` 的 Sharpe 0.91→1.32、Fitness 0.39→0.82、Margin 5.50→13.68 bp，仍有四项 FAIL。行业分组 `np6wgKxM`→`QPWmawe5` 的 Sharpe 1.16→1.50、Fitness 0.64→1.09、Margin 10.03→21.10 bp，仍有 Sharpe、子池及 Ladder 三项 FAIL，其中 Ladder 由三年档 PASS 转为两年档 1.57/1.58 FAIL。原始 `LOW_2Y_SHARPE` 未单独返回。

DSH `hub-8-mx3s7vp2` 完成只读核验，实际模型 `dsh-opencode-go/deepseek-v4.1-flash`，Hub/flash/high，输入 27,903、输出 6,640、推理 0 tokens，8 次工具调用。主核验校正其 EUR 样本范围描述。完整证据见 `data/exports/route1_eur_rotation_review_20261201_0520.json`。


## 08:20 巡检 · EUR 轮动与 FULL 改良（2026-12-01）

北京时间 05:20–08:20 及补查至约 08:27，BRAIN 新建 IS/OS 均为 0。广州两个 runner 均 inactive、PID 0，主库及空 WAL 的 SHA-256 与上轮一致，日志无续写。各 EUR category 的 NORMAL/ALPHA0 QUICK/FULL 和未观测增量据此推断均为 0。远端缺少 `sqlite3`，本轮没有 WAL SQL 直查或新额度头，429 无法直查。纽约 11 月 30 日的最近直查为 1,624 NORMAL QUICK，最近额度头为北京时间 11 月 30 日 16:31:39，余 3,286/5,000。历史 104 条账面排队、55 条账面已发 FULL 的实时状态待核。

原 240 批维持收口。model25 为 928 QUICK、48 已单次对账未观测，model77 为 872 QUICK、72 已单次对账未观测。该批在途和待对账均为 0。

重扫 24,761 个唯一 D1 指纹。登记 570 个骨架，246 个有结果，19 个达 100 次，缺 52,708 条。累计 18,383 QUICK 和 6,378 FULL。126 个历史上至少一次同时达到快筛两项线，其中 17 个达 100 次。另有 120 个有样本但未双达线，324 个无样本，457 个冲突 Alpha ID 尚待核。全 EUR 归属 7,359 个样本，与 WDS 的 19 个精确坐标仅交集 model25/TOP1200 的 16 FULL。

| Category / EUR 坐标 | 优先字段与入队依据 |
| --- | --- |
| model / model238 TOP2500 | 44/44 MATRIX 达覆盖门槛。机构风格契合度 96.27% / 95.07%、Alpha 1，同侪持仓集中度 96.25% / 95.07%、Alpha 0。待同坐标逐字段 WDS。 |
| news / news46 TOP1200 | 7/11 MATRIX 达覆盖门槛。优先冲击字段 `mws46_ravenpack_mean_nip` 覆盖 90.81% / 95.07%、Alpha 1，WDS 地区产率 4.23%。缺同坐标匹配良好池。 |
| news / news17 TOP1200 | 分析师升降级字段当前覆盖 66.75%。事件情绪 VECTOR 覆盖 78.11% / 100%、Alpha 1，WDS 近期覆盖 88.47%、漂移 0.0734。待核向量语义与同坐标良好池。 |
| analyst / analyst16 TOP1200 | WDS 一致预期样本数字段近期覆盖 98.97%，当前 BRAIN MATRIX/VECTOR 均无返回。 |
| model / model25 TOP1200 | 回读 `vRYq23qw` 和 `A1LWvQoE`，同式不同设置，Sharpe 均 1.26、Fitness 0.81/0.85，原始 2Y 分别为 0.85、0.76。均属已累计 948 样本的 `R1-87deda3f768e`，所用字段缺逐字段 WDS。 |
| analyst / analyst10 TOP2500 | 历史 QUICK 仅 1/64 达 Sharpe 0.80，维持早停。 |

WDS 快照 IS 2026-02-19、OS 2025-10-19。本轮无合格 EUR 4+4。两池本轮及累计均为 0/0 已发、0/0 有结果，占比和偏差无分母。两个断点保留，实际派发、PATCH、提交均为 0。

EFF-44 复核两组 model25/TOP2500 历史 D1 FULL。CROWDING 组把流动性排名门槛从 0.55 降到 0.40（`RR5Q02Gn` → `ZYX3klw3`），Sharpe 1.57→2.19、Fitness 1.05→1.67、Margin 9.92→13.11 bp，原始数值 SC 与 PC 均由 0.7226 升到 0.7824。COUNTRY 组从 0.50 降到 0.35（`qM51Lrwv` → `6XG8dVNJ`），Sharpe 1.97→2.39、Fitness 1.69→2.19、Margin 18.82→22.41 bp，子池 1.19/1.02 PASS→1.22/1.24 FAIL。两组各自的完整设置一致，四条均无独立 LOW_2Y_SHARPE 回执。

DSH `hub-9-mx3yjohp` 完成只读核验。Hub/flash/high，实际模型 `dsh-opencode-go/deepseek-v4.1-flash`，输入 82,004、输出 30,042、推理 0 tokens，42 次工具调用。主核验确认两条 TOP1200 Alpha 的平台设置，并保留在其他合格 EUR 坐标接续的可能。 完整证据 `data/exports/route1_eur_rotation_review_20261201_0820.json`。
