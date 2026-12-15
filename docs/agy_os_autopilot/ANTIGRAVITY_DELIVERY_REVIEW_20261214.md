# 12 月 14 日两段 Antigravity 对话复盘

本次只读了两段对话的用户要求和完整答复，并独立核对广州账本、作业报告、Windows 回执及当前源码。以下是讨论依据，执行顺序见[每日交付计划](DAILY_4800_DELIVERY_PLAN_20261214.md)。没有改动调度。

## 两位模型各自补充了什么

| 对话与本地定位 | 主要判断 | 有分歧的建议 |
|---|---|---|
| Claude Opus 5.5 High · ChatGPT Conversation Optimization and Factor Analysis · `b69a2bf5-f3f2-42e4-a2ff-58744813020e`，第 0、44 步 | 先核独立性，再花 FULL 和 PC 额度。优先 E5NNYqp9。按回测排空事件安排终检，早班验收，给每个时段保留业务回执。 | 每日 FULL 硬下限 600–1,000，短期按每周 10 条交付，考虑减少 AI 时段或降档。 |
| Gemini 4 Neon High · ChatGPT Cron Task Optimization Discussion · `4f739164-9eb9-423b-a4ae-c93e3a6a57b3`，第 0、71 步 | 按区域和失败原因拆库存，检查 ATOM 口径、低换手 Fitness、GLB 可用轴和 AUTO-PC 阻塞。优先保证规则晋级在 AI 不可用时继续。 | 每日 FULL 400–800，GLB 默认 COUNTRY，考虑把中午移至 11:00 或 13:20，暂缓大规模 A/B。 |

两段对话沿用了同一份 Codex 计划和部分相同的广州证据，不能当成两次独立实验。Gemini 记录了早班重启，Claude 稍后看到运行中并未重复启动。历史对话中的操作请求不沿用到本次讨论。

## 复核一 · 四区有多少可用线索

12 月 14 日北京时间 10:22 左右，广州 `inventory --category improve --days 30 --limit 12000` 返回 7,015/7,015 条，筛四区为 6,992 条。按地区、simulation_mode、blocker 分组。以下 Sharpe ≥ 1.58 仅用于复刻 Gemini 的观察切片。

| 地区 | QUICK | 其中 Sh ≥ 1.58 | 其中同时为 QUICK_NEEDS_FULL | FULL | 这批 FULL 的库存阻塞项 |
|---|---:|---:|---:|---:|---|
| USA | 214 | 18 | 0 | 31 | 31 条 LOW_FITNESS |
| GLB | 237 | 168 | 48 | 90 | 90 条 LOW_GLB_EMEA_SHARPE |
| EUR | 6,252 | 26 | 3 | 59 | 53 条 IS_LADDER_SHARPE，6 条 LOW_FITNESS |
| ASI | 106 | 58 | 39 | 3 | 3 条 IS_LADDER_SHARPE |
| 合计 | 6,809 | 270 | 90 | 183 | 四区 IMPROVE 内的 FULL |

Gemini 较早读到 6,987 条，其中 265 条高分 QUICK。新快照多 5 条 QUICK。270 条中 180 条另有明确阻塞，剩余 90 条还需查是否已派生、是否重复及是否具备有效资格。库存的 3 条 hard_state=PASS 都在 EUR QUICK。不能据此声称四区全部 FULL 只有 3 条通过，或所有 GLB 都失败。1.58 也不能取代[各区晋级规则](../../wq_research_v2/config/d1_thresholds.json)。

## 复核二 · 自动晋级已经运行，下一步定位损失

纽约日 12 月 7–12 日，按广州 `data/job_os/job_reports/*_summary.json` 的 finished_at、地区和 QUICK 模式汇总。Stage 2 和 seeds 按条，最后三列按父作业。作业内去相似不等于跨作业去重。

| 地区 | QUICK 父作业 | Stage 2 条数 | 去相似后 seeds | 有种子的作业 | ENQUEUED | NO_VALID_STAGE34_BATCH |
|---|---:|---:|---:|---:|---:|---:|
| USA | 151 | 69 | 54 | 48 | 32 | 16 |
| GLB | 287 | 422 | 159 | 46 | 45 | 1 |
| EUR | 275 | 2 | 1 | 1 | 0 | 1 |
| ASI | 193 | 63 | 14 | 10 | 9 | 1 |
| 合计 | 906 | 556 | 228 | 105 | 86 | 19 |

另按 sim_tasks.completed_at_utc 统计同六日四区实际完成 FULL 共 463 条，日均 77.2 条。USA 80、GLB 250、EUR 45、ASI 88。完成时间、父作业结束时间和库存快照是三个不同口径，不能串成同一批次转化率。

- [作业回调](../../wq_research_v2/src/wq_research_v2/job_callback_engine.py)已有自动派生、Fitness 筛选、主字段去重、每作业最多 16 个提名和对照分组。不能归因于 AI 一停就没有 FULL。优先追 19 个无有效批次的作业，其中 16 个在 USA。逐项回放后再判定规则过滤合理、证据缺失或实现异常。
- [调度预算](../../wq_research_v2/src/wq_research_v2/job_os_manager.py)在有可运行 S34 时才为它约束 S12。硬塞配额无法产生合格种子。若单靠当天新增 FULL 达到 2 条，按每天 80、400、800 条估算，分别需 2.5%、0.5%、0.25% 的独立交付率。这个算例不含跨日和存量救援，不是实测成功率。

## 复核三 · 哪些说法需要纠正

| 说法 | 一手证据与结论 |
|---|---|
| 3q113gbz 从未测 PC | daily_final 已有 0.7456，库存为 STALE。改成复核现值，不能当作首测，也不能沿用旧值放行。 |
| ATOM 可能错判 | 9 条 PC_RESCUE 的日终证据为 ATOM、LOW_2Y_SHARPE=PASS，均缺已缓存的成功 detail 读取。包含 MPd1216k、0mxzkZeq。库存却报缺 IS_LADDER_SHARPE。[库存](../../wq_research_v2/src/wq_research_v2/job_os_inventory.py)依赖 detail 分类，[规则](../../wq_research_v2/src/wq_research_v2/alpha_screen_rules.py)另有检查签名推断。已确认展示差异，未证明正式终检误杀；这 9 条历史 PC 也都超线。 |
| 低换手继续加 decay 必然无效 | 换手低于 12.5% 时继续降低换手无法直接改善 Fitness 分母。decay 仍可能改变 Sharpe 和收益。应看单轴实测。 |
| GLB 一律切 COUNTRY | [精修表](../../wq_research_v2/src/wq_research_v2/job_os_refinement.py)已有 EMEA 修复方向。TOPDIV3000 禁用 CROWDING、STATISTICAL、SLOW，当前 PC 参数表只余 REVERSION_AND_MOMENTUM，基线已用时甚至无新设置。COUNTRY 仅做 EMEA 配对试验，不能据库存分布直接设为默认。 |
| requested 有值且 queued=0 就是补队失败 | [补库逻辑](../../wq_research_v2/src/wq_research_v2/multiday_queue.py)先算可补容量，再判断低水位和主题触发。要看是否触发、元数据、可用任务和容量，不能仅看 requested。允许的轮动顺序仍含 GBR、IND，单次暂停存量不足以保证下一次只补四区。 |
| 所有未知都会卡住终检 | [排空条件](../../wq_research_v2/src/wq_research_v2/runtime_control.py)只拦在途、待对账及特定未确认终态。复核时 `S3-REF-e4727b5b71cfbcd779c1-00000` 确属未确认终态。保留原状态，核对现有对账记录，禁止重发或修改终态绕过排空。 |

## 复核四 · 补跑结果与队列风险

- 北京时间 10:02 补跑的 0810 在 10:19:48 取得 `S3-EUR-0MGZ-FIT100-20261214` 的 16 条 S34 入队回执，Windows 最近返回码为 0。可查本机 `data/alphaforge_v4_runs/agy_autopilot_continuous_20261214_020218/JOBOS_RECEIPTS.jsonl`。这只证明交接；Claude 对中午必然冲突的担心未获证实。原母本 0mGZXnR2 的 Fitness 为 0.98，其他 Alpha 的低 PC 不能代替本批实测。
- 10:20 后读取 job_groups，S12 待发 USA 19,200、GLB 242、ASI 95、EUR 1，另有 IND 4,492、GBR 1,758。USA 占四区待发 S12 的 98.3%。S34 另有 EUR 待发 16、ASI 和 GLB 冻结共 24。以上不含 RUNNING，不能与较早 progress 的剩余总数直接相加。
- 10:04:49 的 progress 快照超过 [16 分钟时效](../../scripts/ops/wq_os_ctl.py) 后，账本仍显示 10:19 有回收和新受理。记录快照过期、工作器活动及排空阻塞三项，不自动重启，也不绕过 require-live。官方活动曾达 4,800 后仍有可派余额，不能推定每天 05:00 必有终检空窗。
- 10:26:33 心跳已更新。10:26:40 复查，EUR 这 16 条均为回测 SUBMITTED，尚无完成结果。上述 S3-REF 未确认项仍列在排空阻塞清单中。回测在途不代表因子已提交。
