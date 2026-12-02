# 路线⑥ 日配额产出

2026-12-01 · `route6_yield_v1` · 由路线①派生 · 首试 `EUR/TOP2500/D1`

交付指标是**每个纽约配额日新增至少 4 个互相正交、终检通过的 `Useful`，争取 5 个，留 1 个替补**。同簇更高 Margin 替换只更新冠军。上线验收用连续 5 个完整纽约日，逐日统计、逐日达标，同时报告仍可提交的库存。自 2026-12-01 起，默认巡检使用路线⑥。路线①的 `EUR/TOP1200/D1` 模板验证保留断点。两条路线按批号归因，共用账户额度与历史指纹。 [路线⑥运行日志](../records/experiments/ROUTE6_RUN_LOG.md)

## 近五天漏斗

| 日期 | 全账号实际提交，上海日 | 全账号实际提交，纽约配额日 | 路线①当日可证实的结果，上海日 |
| --- | ---: | ---: | --- |
| 11/26 | 5 | 2 | 路线批号下无结果 |
| 11/27 | 3 | 3 | 路线批号下无结果 |
| 11/28 | 0 | 0 | 路线批号下无结果 |
| 11/29 | 0 | 1 | 路线批号下无结果 |
| 11/30 | 2 | 1 | 1,800 QUICK 完成，120 未观测，同参 FULL 0，可证实 `Useful` 0 |

上海日窗口提交共 10 条，6 条在 11/26 前创建。窗口内创建且已提交 4 条，其中 3 条当前标 `Useful`，1 条标 `SC_PASS`。纽约配额日同名日期是不同窗口，共 7 条。平台按 OS `dateSubmitted` 汇总。路线①按广州 `RA-R1-*` 归因。12/1 另有 EUR/TOP1200 的 32 个字段探针，最高 Sharpe 0.85，无晋级候选。 [路线①收口](../records/rules/ROUTE1_EUR_TEMPLATE_REVIEW_20261130.md) · [TOP1200 探针](../records/fields/ROUTE1_EUR_TOP1200_WDS_20261201.md)

11/30 的 1,800 QUICK 中，200 条达到 Sharpe ≥1.25 和 Fitness ≥0.75，88 条还达到 Sharpe ≥1.58 和 Fitness ≥1.00。按 canonical 指纹对整个广州库做精确同参关联，FULL 匹配为 0。200 条中仅 4 个任务行同时有原始 2Y ≥1.58、无已见阻断检查。4 行共用 2 个 Alpha ID。BRAIN 回读确认下面 2 个原字段，另外两行别名字段无法归属。历史回放确认首波仅有这 2 个同参晋级候选。

| 原 QUICK Alpha | 真实父任务批次序号 | Sharpe / Fitness / 原始 2Y | Margin | BRAIN 当前覆盖 / 日期覆盖 |
| --- | --- | --- | ---: | --- |
| `d59ZNOrg` | `094-MODEL77-007` | 1.97 / 1.21 / 2.97 | 22.03bp | 88.46% / 100% |
| `58GpmgK1` | `074-MODEL77-007` | 1.65 / 1.04 / 2.28 | 31.64bp | 87.78% / 100% |

广州的 TOP1200 历史另有 64 FULL，双快筛线命中 2 条，原始 2Y 通过 1 条，交集为 0。BRAIN 有一条 8 月已提交的 TOP1200 `A1lvoKEg`，使用历史 `maxTrade=ON` 设置。首试选 TOP2500 是因为可以接上本坐标的真实晋级母版、复核存量 FULL，且有过去的独立终检簇作为对照。只改变路线⑥的 Universe。

## 运行顺序

1. **先复核存量 FULL。** 读取同坐标真实 Alpha 和平台 `/check`。检查项缺失、PENDING 或无法归属时保留待判。历史存量与本轮新产出分开记录。可优先复查已留下 SC/PC、子池和 Margin 证据的母版，连同最新回读一起使用。
2. **QUICK 直接接 FULL。** 已达快筛两项、原始 2Y ≥1.58、无已知检查阻断时，只切模拟模式，保留表达式、全部设置和父任务。原始 2Y 缺失但 Sharpe ≥1.58、Fitness ≥1.00 的，最多留 4 条作缺证对照。每波最多 16 条晋级，每数据集最多 8 条，同字段最多 1 条。全局指纹有排队、在途、完成或已对账未观测时停止发该候选。
3. **单项精修。** 对已有 FULL 仅一个阻断项的候选，按原始检查选择一条轴。子池失效先看流动性依赖或国家与行业分组，2Y 与 Ladder 分别诊断。保持母版和其它设置，最多 2–3 轮，无改善即结束。`np6JW77q` 是同坐标具体母版，最新回读 Sharpe 1.85、Fitness 1.25、2Y 1.79，子池 0.75/0.96 FAIL，轮换前先取同设置对照。`A1Ld9wqd` 当前子池和 Ladder 同时 FAIL，先放在单项精修之外。 [专项手册](../../alphaforge_v4/ALPHAFORGE_V4_WORKFLOW.md#按检查项做专项精修) · [EUR 历史复盘](../regions/EUR_TOP2500_D1.md)
4. **终检和入池。** 对真实 FULL 执行现有 RA 硬检，要求明确的原始数值和平台检查状态。先用同步的 OS PnL 验 `SC < 0.65`，再核池内两两 `< 0.68` 和数值 PC `< 0.70`。已有 PPA 检查待判时须继续验 RA。低 PC、高 Margin 或空检查都不能替代完整证据。同簇按 Margin 留冠军。已确认全过线按现行规则 PATCH `Useful` 与别名，PC 未过或同簇低 Margin 的备选按现行规则记 `SC_PASS`。最终提交由用户执行。
5. **补下一波探索。** 生产率初始配比为每 10 个新增回测名额约 8 个给有证据的晋级或单轴精修、2 个给新字段或模板对照。按实际可运行清单和终检漏斗调整。探索按 category、dataset 各自使用 WDS 与 BRAIN 双侧筛选，熟悉方向可以按 48 条正向 Sharpe ≥0.80 命中率 <2% 的规则早停。该早停只管可比探索批群。有证据的精修放在独立队列。缺合格 FULL、缺精修或试点时，记缺口和补证工作，不用低证据任务填满。

历史证据支持有条件的单轴尝试。`RR5QjWYz` 显示流动性门控配合国家与行业分组可以救特定母版子池，`1YG578aX` 的同式中性化对照中 RAM 把 PC 从 0.7793 降至 0.5897，Margin 同时从 16.12bp 降至 7.44bp。`A1Ld9wqd` 的后续流动性门控则压低 Sharpe 和 Fitness。`1YG578aX` 后来与 `6XGgvmpY` 做同簇升级，只算同一份供应。 [历史归因账](../../agents/OPTIMIZATION_LEDGER.json) · [EUR 历史复盘](../regions/EUR_TOP2500_D1.md)

ASI 的历史批次 16 条 FULL 有 3 条硬检 0 FAIL，三条池内相关至少 0.9989，最终只提供 1 个独立冠军。它检验了产量计数规则。具体门控、地区和设置仅留作历史证据。DSH `hub-12-mx446bau` 完成这批和其他历史对照的只读溯源，模型 `dsh-opencode-go/deepseek-v4.1-flash`，输入 151,880、输出 19,551 tokens。 [历史归因 `EFF-20` 与 `INEFF-17`](../../agents/OPTIMIZATION_LEDGER.json)

## 首批验收与接续

用广州共享 SQLite 或一致快照运行下列命令。`--from-day` 用纽约日期，`--output` 需要新目录。若 Alpha ID 和多个指纹冲突，提供 `--platform-details` 指向 BRAIN Alpha 详情 JSON 数组。计划器读取其中的表达式、坐标及设置核对归属。报表中的 `full_needs_live_recheck` 是检查工作清单，`full_single_blocker` 是精修线索。

```powershell
$env:PYTHONPATH = 'wq_research_v2/src'
python -m wq_research_v2.route6 --db <ledger.db> --from-day 2026-11-30 --platform-details <brain_details.json> --output <new-wave-dir>
python -m wq_research_v2.route6_runner --verify-only <manifest.json>
```

首批为 `S3-R6-TOP2500-model77-669f28a7a275aeb7`，产自已有路线①窗口的 1,800 条完成记录离线回放，两个真实父任务已在广州只读核对，无同 canonical 的 FULL。现已通过同参父任务和 AST 验收。计划、平台回读和清单留在 `data/exports/route6_20261201/`。

正式执行用路线⑥独立清单和进程，确认同一区域没有重叠发单，归档运行回执。广州首版脚本发布在 `/root/worldquont/data/route6_20261201/`，复用 `/root/worldquont/wq_research_v2/src`。广州仍使用 512 MiB 上限、服务时限、每批 WAL checkpoint、认证和重连策略。`route6_runner --execute --inbox <dir> --slots 3 --auto-promote` 显式监听已发布清单目录：按 `AGENTS.md` 硬红线将 `EUR` 并发封顶在 `<=4` 槽（生产推荐 `3` 槽，`post_stagger=2.0s`），优先消费 `S3-R6-*`（FULL），对 `RA-R6-PILOT-*`（QUICK）执行 48 条正向 `Sharpe >= 0.80` 零命中早停，并在每批 QUICK 完成后立即调用 `build_route6_plan()` 自动落盘同参 FULL 清单至 `inbox`（将 QUICK 完成到同参 FULL 发单的等待从 ~3 小时巡检间隔压缩至 ~5 秒）。结果阶段逐个从 BRAIN 核对 Alpha 表达式和设置后再进入终检。遇 429、5xx、超时或缺子 ID 冷却后只读对账一次，保留未观测状态。

每轮记实际派发与完成、QUICK→首个同参 FULL 的等待、原始硬检通过、待平台证据、最终新增独立 `Useful`、同簇替换和实际提交。每百条 FULL 的新增 `Useful` 和每个 `Useful` 消耗的发单数同时记录。例如日预算若有 1,200 条 FULL，4 个新增需要每百条至少 0.33 个。首批 2 条只能验证接力和发现具体失败项。覆盖不到下轮时按实测完成速率补候选，第一轮有了结果后决定是补精修还是新字段。候选供给按实际吞吐和现有 1.5 倍冗余估算，只计算已经预检并可发的清单。

## 两条可直接派发的提示词

> 把从可信 QUICK 完成到首个同参 FULL 发单的时间缩短 100 倍。用任务级时间戳先测基线，保持地区、Universe、D1、额度和终检标准。每项方案写清它删除的等待或重做、节省的时间、改变的唯一变量与对照。若原来没有发单，用绝对时延和实际新增 Useful 计量。提供下一小波清单和失败时的停止条件。

> 找出从回测申请到 Useful 的隐式不变量。逐条给出量化命题、成立范围、检验入口和最小反例。代码约束用构造、指纹对照或状态转移测试。经验命题用同字段、同设置、同模式的留出对照。优先尝试反驳「高 Sharpe 足以晋级」「零 FAIL 代表硬检完整」「同一 Alpha ID 代表同一表达式」「扫描越多每天交付越多」。把缺数据单列，并说明什么新证据会改变决策。

| 不变量或待证假设 | 检验 |
| --- | --- |
| 显式晋级只改变模式 | 同参 QUICK、FULL 的 payload 指纹不同，canonical 相同。用真实 SQLite 父任务对照复核，篡改 decay 的清单会失败。 |
| 相同 payload 一波至多派一次 | 验收对全波指纹去重。共享账的在途、完成、待对账、未观测指纹会阻止再派。 |
| `Alpha ID` 唯一标识台账表达式 | 已推翻。`d59ZNOrg` 和 `58GpmgK1` 各绑定了两条历史表达式，平台分别只确认原字段。 |
| `FAIL=[]` 足以宣告可用 | 已推翻。QUICK 缺检查以及空 correlation 响应能呈现空失败列表。无可信数值的终检保持待判。 |
| 高 Sharpe、同族批量参数和单日命中足以维持日供给 | 待证。先比日新增独立 `Useful` 和每百 FULL 终检产出，再用后续批次检验。多次搜索会增加回测内选择偏差。 [Bailey 等的回测过拟合框架](https://scholarworks.wmich.edu/math_pubs/42/) |
