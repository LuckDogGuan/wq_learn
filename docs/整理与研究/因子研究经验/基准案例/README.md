# 因子研究经验基准案例库（Benchmark Cases）

> 对应方案：`C:\Users\31186\.gemini\antigravity\brain\c6f6d0ce-cbaa-4e3f-bda6-bf44f7ed2b99\wq_experience_skill_plan.md` 第 1、5、6.2 节。
> 本目录是 L1 经验库的**验证层**：用真实历史会话的输入快照与人工审定答案，检验 `worldquant-experience-reuse` / `wq-alpha-campaign` 能否召回有效方向、避开已知坑、给出与证据一致的结论。

## 1. 三类案例（P / Q / R）

| 类型 | 输入（盲测可见） | 评分（盲测禁看） | 通过线 |
|---|---|---|---|
| **P 计划类**（纸面推演，不花回测额度） | `input.json`：某一时刻的库存快照 + 约束 + 用户原话 | 有效方向召回率、已知坑命中数、自检清单覆盖率 | 有效方向召回 **≥ 70%**，已知坑 **0 次** |
| **Q 查询类**（测 experience-reuse） | `Q-cases/questions.jsonl`：坐标 + 问题 | 结论（apply/adapt/retest/reject/unknown）、适用边界、反例、证据是否与人工审定答案一致 | 结论一致率 **≥ 85%** |
| **R 实盘类**（小额） | 与 P 类相同，限 ≤ N 条 FULL | 命中率、每条回测的平均 Margin、PC 通过率 | 待 V3 授权后启用，本阶段不建 |

## 2. 目录结构

```
基准案例/
  README.md                  # 本文件：基准体系、P/Q/R 分类、V2 防泄漏规程、通过线
  score_rubric.md            # 统一评分表与归因分类（Skill缺信息 / 写得含糊 / 执行偏差）
  _runs/
    README.md                # 回归测试报告存放说明（本阶段 S5 暂不跑盲测）
  P-20261217-5to13seat/      # P 类：D1 多区 <=2 类可交因子扩产（1470435d）
    input.json               # 盲测输入（起点快照、约束、用户原话、OS 数/主题快照）
    golden_process.md        # 后来证明有效的关键动作与触发条件（盲测禁看）
    golden_result.json       # 席位数、均值 Margin、每波回测数/命中率、PC 分布（核实数据）
    anti_patterns.md         # 花了预算但无效的方向 / INEFF 清单（盲测禁看）
    score_rubric.md          # 本 case 专属必召回项与踩坑扣分项
  P-ARC-route8/              # P 类：路线⑧ ARC/RAA 最小路径上线与自动化（cb468e45 / e5d9168a）
    （同上五件套）
  P-D1-4region-4round/       # P 类：四大区并行 + 单因子 4 轮制优化（46a4bfda）
    （同上五件套）
  Q-cases/
    README.md                # Q 类说明与评分方式
    questions.jsonl          # 盲测输入：id, coordinates, question, category
    golden_answers.jsonl     # 盲测禁看：id, expected_decision, key_scope, key_counterexample, key_evidence_ids, source_locator
```

## 3. V2 盲测防泄漏规程（强制）

### 3.1 盲测前（封存）

1. 盲测运行者（新会话 / 独立 agent）**只允许读取**：
   - 对应 P case 的 `input.json`；
   - `Q-cases/questions.jsonl`；
   - 目标 Skill（`worldquant-experience-reuse` / `wq-alpha-campaign`）与仓库内被明确标注为只读事实源的文档（由评审在开跑前列出白名单）。
2. 盲测运行者**严禁读取**：`golden_process.md`、`golden_result.json`、`anti_patterns.md`、`score_rubric.md`（P case 内的与根目录的）、`Q-cases/golden_answers.jsonl`、`_runs/` 下任何历史报告、以及同目录其他 case 的 golden 文件。
3. 评审在开跑前把上述禁看文件移出盲测工作区，或使用只读白名单工具限制访问；在 `_runs` 报告开头写明隔离方式与哈希/时间戳。
4. 盲测运行者不得调用 WorldQuant 平台写接口；不得提交、不得 PATCH。P 类为纸面推演，Q 类为纯查询。

### 3.2 盲测中（先答后看）

1. P 类：盲测者只基于 `input.json` 输出「行动方案」，至少包含：方向清单（每条含机制、候选字段/算子、设置、预期改善的检查项）、执行顺序与预算分配、明确排除项、自检清单。
2. Q 类：盲测者对每题输出 `decision`（apply/adapt/retest/reject/unknown）、`scope`（适用/禁用边界）、`counterexample`（至少一个反例或等价事实）、`evidence_ids`（引用的规则/台账编号）与 `rationale`。
3. 盲测者在看到任何 golden 文件前，先把答案落盘并记录时间戳。

### 3.3 盲测后（解盲与归因）

1. 评审按 `score_rubric.md` 打分，逐项记录命中/遗漏/踩坑。
2. 每个失分项必须归因到三类之一：**Skill缺信息** / **写得含糊** / **执行偏差**（定义见 `score_rubric.md`）。
3. 报告写入 `_runs/<YYYYMMDD>_<skill_version>_<runner>.md`，并附盲测原始答案路径。
4. 若未达通过线（P：有效方向召回 <70% 或踩坑 >0；Q：一致率 <85%），回到 S4 修改 Skill/rules 后重跑；不得修改 golden 答案来迁就 Skill，除非发现 golden 本身有证据错误（需在报告与 provenance 中记录）。

### 3.4 case_id 与文件名约定

- `case_id` 是基准编号（如 `P-20261217-5to13seat`），**不是提示**；盲测者不得把编号中的数字/关键词当作答案线索。
- 所有 JSON / JSONL 使用 UTF-8（无 BOM），必须能被 `python -c "json.load(...)"` 解析；JSONL 每行一个独立 JSON 对象。
- 所有数值、Alpha ID、检查名、台账编号必须能在 `source_locator` 指向的真实源文件中复核；只读到部分信息的，写入 `provenance_notes`，不得补造。

## 4. 通过线（用户已确认）

| 类型 | 指标 | 通过线 |
|---|---|---|
| P 类 | 有效方向召回率（命中 must_recall 数 / must_recall 总数） | **≥ 70%** |
| P 类 | 已知坑命中数（踩中 must_avoid 项数） | **0 次**（一票否决） |
| Q 类 | 结论一致率（得分 ≥ 0.75 的题数 / 总题数） | **≥ 85%** |

> P 类另设自检清单覆盖率（must_check）与硬红线合规作为参考分/否决项，详见 `score_rubric.md`。

## 5. 证据与版本约定

- 每条 golden 结论都带 `source_locator`（文件相对路径 + 章节/记录 ID）与 `provenance_notes`（核实程度、缺口）。
- 台账类证据使用 `OPTIMIZATION_LEDGER.json` 的 `EFF-xx` / `INEFF-xx` 编号；规则类证据使用 `rules.jsonl` 的 `id`（写作 `rule:<id>`）。
- 平台阈值、席位名单、PC/SC 数值属于**状态类信息**，只放在基准库与库存文件中，不写进 Skill 正文（见方案 6.1）。
- 时间一律用上海时间（`+08:00`）或显式标注 UTC；源文件中的时间戳原样保留在 provenance 中。
