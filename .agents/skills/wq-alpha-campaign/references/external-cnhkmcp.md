# cnhkmcp 4.3.18 外部来源映射（A/B/C）

> **唯一版本**：`cnhkmcp == 4.3.18`。
> **唯一根路径**：`C:\Users\31186\AppData\Roaming\Python\Python312\site-packages\cnhkmcp\`。
> **明确排除**：本机 Program Files 下的旧版 3.1.11 安装不读取、不引用、不作为任何证据来源（全局只看 4.3.18）。
> **只读边界**：本文件只登记路径与已审结论，不复制 cnhkmcp 全文；不修改 cnhkmcp 包目录；不调用任何 WorldQuant 平台接口。
> **项目覆盖原则**：项目硬门槛以 `AGENTS.md`、`goal/run_config.json`、`wq_research_v2/config/operators_gold_81.json`、`wq_research_v2/config/d1_thresholds.json` 为准；cnhkmcp 只提供流程骨架与已审外部证据（`basis=secondary_claim`）。

## 0. 版本锁定与核实记录

- 版本证据 1：`...\site-packages\cnhkmcp-4.3.18.dist-info\METADATA` → `Name: cnhkmcp` / `Version: 4.3.18`。
- 版本证据 2：`...\site-packages\cnhkmcp\__init__.py` → `__version__ = "4.3.18"`。
- 包内规模（2026-12-21 只读统计）：`untracked/skills/` 下 115 个 skill 目录、118 个 `SKILL.md`；全包 853 个 `.md` 文件。
- 核验脚本：`scripts/analysis/check_cnhkmcp_version.py`（默认锁定 4.3.18 与上述根路径，支持 `--cnhkmcp-root` / `--expected-version` / `--doc` 覆盖）。
- 单元测试：`tests/test_cnhkmcp_version.py`。
- 核验方式：只读 `dist-info/METADATA`、`__init__.py` 文本与 Markdown 表格，**不 import cnhkmcp**（其 `__init__.py` 会拉起平台连接模块），不产生平台副作用。

## 1. A 类：直接引用（不复制全文）

> 使用方式：在作战 Skill 的对应节点写一句「本步骤采用 cnhkmcp 4.3.18 的 `<skill>` 方法」，并引用下表路径。只引用方法，不复制正文。

| ID | Skill / 文件 | 相对路径（cnhkmcp 根） | 存在性 | 一句话用途 | 在我们作战流程的哪个节点采用 |
|---|---|---|---|---|---|
| A1 | `brain-research-controlled-multisim` | `untracked/skills/brain-research-controlled-multisim/SKILL.md` | 存在 | 多 Alpha 对照批次设计：每变体一个假设与唯一改动维度、共享 REGION/DELAY/LANGUAGE/INSTRUMENT TYPE、结果表与失败记录、不自动提交赢家。 | Step 3 发散骨架设计 → Step 4 分波 FULL 回测（批次设计）；Step 5 相关筛选前统一对照口径 |
| A2 | `brain-research-holdout-validation` | `untracked/skills/brain-research-holdout-validation/SKILL.md` | 存在 | 训练/留出切分、冻结时点、暴露记录与污染标记；测试期回撤只作过拟合指标而非正式检验。 | Step 0 开工边界（确定 Train/Test 协议与冻结时点）→ Step 5/7 终检与收尾 |
| A3 | `brain-alpha-judge` / extra-standard-rubric | `untracked/skills/brain-alpha-judge/references/extra-standard-rubric.md` | 存在 | 平台硬检查之后的第二道质量闸：BLOCK / REVIEW / READY，缺证据通常不得 READY。 | Step 7 打标、互换备选与收尾磨刀（提交前质量复核） |
| A4 | `brain-research-ladder-trace` | `untracked/skills/brain-research-ladder-trace/SKILL.md` | 存在 | 按 N_YEARS 逐窗重建 IS-Ladder 的 PASS/FAIL 决策；低换手 0.85 只作用于 PASS_THRESHOLDS。 | Step 5 SC 与相关筛选 / 失败分流（阶梯、IS_LADDER_SHARPE 失败时） |
| A5 | `brain-research-eligibility-routing` | `untracked/skills/brain-research-eligibility-routing/SKILL.md` | 存在 | 按 audience（general/consultant）、alpha type（regular/ATOM/RA）、region 建适用性矩阵，保留冲突阈值不合并。 | Step 0 开工边界 → Step 6 独占 PC 核验 / 提交资格判定 |
| A6 | `brain-research-correlation-novelty` | `untracked/skills/brain-research-correlation-novelty/SKILL.md` | 存在 | 区分 self/prod/inner/Power Pool 相关口径，判断「改这条」还是「换想法」，并给出按论点代价排序的降相关手段。 | Step 5 SC 与两两 `.diff()` 相关筛选 → Step 6 独占 PC 核验 |
| A7 | `wq-brain-alpha-optimization-v1`（仅流程骨架） | `untracked/skills/wq-brain-alpha-optimization-v1/SKILL.md` | 存在 | 只借用「冻核 → 本地校验 → multi-sim → 诊断 → 低相关筛选」骨架；固定 8 条/轮、允许乘 -1 与 `trade_when` 等本地 profile 一律不采用。 | Step 3 → Step 4 → Step 5 的单轮迭代骨架 |

### A7 骨架覆盖说明（必须写清）

- **借用**：冻结基线核心字段/数据集 → 模拟前本地校验 → 批量 multi-sim → 结果诊断（负信号、`operatorCount`、FAIL、相关性）→ 低相关筛选。
- **用项目硬门槛覆盖，不借用**：
  - 每轮固定 8 条候选 → 项目按 `goal/run_config.json` 槽位与 `references/workflow-details.md` 分波，不凑数。
  - `multiply(-1, expr)` 反转负信号 → 项目禁用 `+`、`*`、`add`、`multiply`；方向反转只用 `reverse` 等 81 白名单算子。
  - Theme A 的 `trade_when` 等条件模板 → 项目禁用 `trade_when`。
  - `operatorCount <= 8` 本地 profile → 项目以 `operators_gold_81.json`、`lambda_max <= 1` 与 `AGENTS.md` 硬约束为准。
  - 单一 `PROD correlation < 0.7` 目标 → 项目还要求 `SC <= 0.60`、池内正交 `< 0.68`、独占 PC `< 0.70`。
  - 其 `Sharpe > 1.58 / Fitness > 1.0 / Turnover 1%–40%` 只是该 skill 的本地 profile，不作为项目交付门槛。
- **不采用的 A7 配套文件**：`examples.md`（含 `LLbaqEqa` 个案与 8 条配额）、`reference.md` 的 Theme A–F 配额与负信号翻转规则。

## 2. B 类：已抽取为规则（草稿）

- 草稿文件：`.scratch/work_s3/cnhkmcp_b_rules_draft.jsonl`（15 条原子规则，全部 `basis=secondary_claim`、`generality=time_sensitive`、`status=time_sensitive`，均带 `observed_at` 与 `cnhkmcp==4.3.18:<相对路径>`）。
- 合入目标：`.agents/skills/worldquant-experience-reuse/references/rules.jsonl`（由协调者合入；S3 不触碰 S2 目录）。
- 校验：`.scratch/work_s3/validate_b_rules_draft.py` 复刻 `rule-schema.md` 全部必填字段与枚举，并核对 evidence 路径在 4.3.18 根下真实存在。
- **合入注意**：`worldquant-experience-reuse/scripts/validate_rules.py` 要求 `evidence.source` 在 `source-index.jsonl` 中存在（或以 `D:\` 开头）。本批草稿统一写 `cnhkmcp==4.3.18:<相对路径>`，合入时需在 `source-index.jsonl` 增补对应 `source_id`，否则原校验器会报 `unknown source`。

| 规则 ID | 来源路径（cnhkmcp 4.3.18 相对路径） | 备注 |
|---|---|---|
| `cnhkmcp-isladder-threshold-ladder` | `untracked/skills/brain-research-ladder-trace/references/M02-is-ladder-282.md`；`.../M02-regular-alpha-1323.md` | D1/D0 全阶梯表 + N=2 起严格不等式迭代；两文同表交叉印证 |
| `cnhkmcp-isladder-low-turnover-085-pass-only` | `.../M02-is-ladder-282.md`；`.../M02-regular-alpha-1323.md` | 换手 <30% 仅 PASS×0.85，FAIL 不乘；与状态消息 0.75/0.85/1.0 区分 |
| `cnhkmcp-atom-2y-sharpe-alternate-route` | `.../M01-atom-alternate-route-1157-1322.md`；`untracked/skills/brain-research-atom-integrity/SKILL.md` | 1157（D1 2.38/D0 3.96）与 1322（非 CHN 1.59/2.69；CHN 2.08/3.50）冲突保留；项目 SSOT 另记 1.58 |
| `cnhkmcp-self-correlation-cutoff-sharpe-exception` | `untracked/skills/brain-research-correlation-novelty/references/M02-correlation-6-282-1323.md`；`.../SKILL.md` | self <0.7 或 Sharpe 高 10%（3.18→3.5 示例）；四年窗口 vs inner 交集 |
| `cnhkmcp-prod-correlation-cutoff-powerpool-exemption` | `.../M02-correlation-6-282-1323.md`；`.../S280-prod-correlation.md` | prod ≤0.7 或 +10%；Power Pool 明确豁免；ATOM 豁免未决；无 live 检查标 blocked |
| `cnhkmcp-powerpool-selfcorrelation-05-persistent-pool` | `.../M02-correlation-6-282-1323.md` | Power Pool self <0.5；取消标签后仍留在 self 比较池 |
| `cnhkmcp-forum-powerpool-selfcorr-masked-as-prodcorr` | `untracked/skills/brain-alpha-judge/data/forum_corpus/post_32223192365207.md` | 论坛案例：Power Pool 相关 0.6104 → 返回 ProdCorr 0.9311 FAIL（2025-05-20） |
| `cnhkmcp-forum-tvr-decay-turnover-reduction` | `untracked/skills/brain-alpha-judge/data/forum_corpus/post_31002256151831.md` | 论坛案例：Turnover 62%→27%，Margin 10%，Return -3%，加分 2000+→1800（2025-03-28） |
| `cnhkmcp-holdout-freeze-before-reveal` | `untracked/skills/brain-research-holdout-validation/SKILL.md`；`.../references/forum-22205077935895.md` | 揭示前冻结；揭示后才选属新周期；复用留出集标 contaminated |
| `cnhkmcp-forum-test-period-50pct-drop-indicator` | `.../brain-research-holdout-validation/SKILL.md`；`.../references/forum-22205077935895.md` | 80-20 切分、测试期跌幅 >50% 过拟合警示、20/30/40% 多测试期（社区经验） |
| `cnhkmcp-decay-sensitivity-coarse-grid-heuristic` | `.../brain-research-holdout-validation/references/0277-os-and-sharpe.md`；`.../SKILL.md` | decay 1→5 可、5→6 疑过拟合；粗网格 5/20/60/120/252 天 |
| `cnhkmcp-controlled-multisim-one-variable-design` | `untracked/skills/brain-research-controlled-multisim/SKILL.md`；`.../references/S285-multi-alpha-simulation.md` | 每变体一个假设/单轴；共享四设置；失败即失败；不自动提交赢家 |
| `cnhkmcp-extra-rubric-second-gate` | `untracked/skills/brain-alpha-judge/references/extra-standard-rubric.md`；`.../SKILL.md` | 平台硬检查后的第二道闸；BLOCK/REVIEW/READY；缺证据不得 READY |
| `cnhkmcp-eligibility-audience-type-scope-conflicts` | `untracked/skills/brain-research-eligibility-routing/SKILL.md` | general vs consultant；282 内部 1.58 vs 1.59；CHN 2.07/3.49 vs 2.08/3.50 均不合并 |
| `cnhkmcp-optimization-skeleton-project-override` | `untracked/skills/wq-brain-alpha-optimization-v1/SKILL.md`；`.../reference.md` | 只借五步骨架；8 条配额、`multiply(-1)`、`trade_when`、operatorCount≤8 等全部被项目门槛覆盖 |

## 3. C 类：明确排除及原因

| 类别 | cnhkmcp 4.3.18 中的位置（仅登记，不采用） | 排除原因 |
|---|---|---|
| C1 D0 / SuperAlpha / Python Alpha | `untracked/skills/brain-research-d0-transfer/SKILL.md`；`untracked/skills/brain-research-superalphas-and-combos/SKILL.md`；`untracked/skills/brain-research-modern-mining-and-python/SKILL.md`；`untracked/skills/brain-research-python-alpha-contract/SKILL.md`；`untracked/APP/quantflow/research_skills/qf-brain-research-method/SKILL.md` | 项目硬约束 D1 only，排除 D0、SuperAlpha、Python Alpha；相关阈值与流程不适用于本项目 |
| C2 含 `+`、`*`、`add`、`multiply`、`trade_when` 的模板 | `untracked/skills/wq-brain-alpha-optimization-v1/reference.md`（`multiply(-1, expr)`、Theme A `trade_when`）；`untracked/APP/trailSomeAlphas/skills/template_final_enhance/op总结.md`（`add`/`multiply` 线性组合）；`untracked/skills/brain-research-operators-and-fastexpr/references/operator_sequencing_and_tips.md` | 项目禁用 `+`、`*`、`add`、`multiply`、`trade_when`（含乘 -1）；相关模板一律不得引入 |
| C3 104 算子全集 / 算子 JSON 全量导入 | `knowledge/*_operators.json`（4.3.18 实测 9 个文件共 102 条）；`untracked/AI桌面插件/knowledge/*_operators.json`（同内容副本）；`untracked/skills/brain-research-operators-and-fastexpr/references/operators_catalog.md` | 项目只允许 `wq_research_v2/config/operators_gold_81.json` 的 81 个算子；不得全量引入包内算子库或 104 算子表 |
| C4 `wqb` exact-4 / 90 天滚动硬禁 / 轮换 universe 与 playbook | `untracked/AI打工人/ai-worker-skill/wqb-alpha-repair/SKILL.md`、`wqb-batch-runner/SKILL.md`、`wqb-hypothesis-designer/SKILL.md`、`wqb-robustness-audit/SKILL.md`（exact-4）；`wqb-field-explorer/SKILL.md`（rolling last 90 days hard-ban）；`wqb-memory-writer/SKILL.md`（playbook rotation pointer） | 批大小与槽位由项目 `goal/run_config.json` 与波次编排决定；项目不做 90 天硬禁字段，也不做轮换 universe / playbook 指针 |
| C5 `self < 0.4` / 字段 > 3 | `untracked/skills/brain-alpha-judge/references/extra-standard-rubric.md`（XX42289 `self_correlation < 0.4` 为 SuperAlpha 选择纪律）；`untracked/skills/brain-alpha-judge/data/forum_corpus/post_28966942842263.md`（SuperAlpha select `self_correlation<0.4`）；`untracked/AI打工人/ai-worker-skill/wqb-anti-overfit-gate/SKILL.md`（`unique fields > 3`） | 项目门槛是 SC ≤ 0.60 + 池内正交 < 0.68 + 独占 PC < 0.70，每信号最多 2 个数据类别；0.4 属 SuperAlpha 语境且 SuperAlpha 已排除；字段 > 3 是 wqb 本地 profile |
| C6 自动循环提交 / auto-submit | `untracked/APP/brain-orchestrator/RALPH_LOOP_ARCHITECTURE.md`（Automated daily iterative research loop until submission target met）；`untracked/AI打工人/ai-worker-skill/wqb-alpha-fusion/SKILL.md`（Auto-submit S8）；`untracked/AI打工人/ai-worker-skill/SKILL.md`（S8 auto-submit） | 项目自动提交仅限 JobOS（`submission-plan` 在最终闸门与排空之后、单次尝试、只读对账）；禁止任何自动循环提交 |
| C7 其余未列入 A/B 的 skill 与 APP 目录 | `untracked/skills/` 其余约 100+ skill；`untracked/APP/brain-alpha-judge/outputs/`；`untracked/APP/brain-orchestrator/`；`untracked/APP/quantflow/`；`untracked/AI桌面插件/`；`vector_db/` | 默认不引入；需要新增 A 类或 B 类时，必须先在本文件登记路径、核实存在性并重跑核验脚本 |
| C8 外部阈值/论坛案例升格 | 上述所有 cnhkmcp 阈值与论坛案例 | 一律 `secondary_claim` + `time_sensitive` + `observed_at` + 版本路径；不得当作项目硬门槛或跨区普适规则；项目门槛只认 `AGENTS.md` / `run_config.json` / `wq_research_v2/config` |

## 4. 升级与维护流程

1. cnhkmcp 升级后先运行 `python "scripts\analysis\check_cnhkmcp_version.py"`；版本不符或 A 类路径缺失会输出 `WARNING` 并以非零码退出。
2. 非零退出时：暂停引用 A/B 类内容，逐项重读新版对应文件，更新本文件的版本号、A 类路径、B 类 `observed_at` 与草稿规则。
3. 运行 `python -m pytest "tests\test_cnhkmcp_version.py" -v` 确认核验逻辑仍通过。
4. B 类规则只产出草稿，不直接写 `.agents\skills\worldquant-experience-reuse\`；由协调者审批后合入并同步 `source-index.jsonl`。
