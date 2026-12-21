# Q 类基准案例（查询类 · 测 worldquant-experience-reuse）

本目录是 Q 类基准：给定坐标 + 问题，检验 `worldquant-experience-reuse` 能否给出与人工审定答案一致的**结论、适用边界、反例与证据**。

## 1. 文件

| 文件 | 可见性 | 内容 |
|---|---|---|
| `questions.jsonl` | 盲测可见 | 每题一行：`id`、`coordinates`、`question`、`category` |
| `golden_answers.jsonl` | **盲测禁看** | 每题一行：`id`、`expected_decision`、`key_scope`、`key_counterexample`、`key_evidence_ids`、`source_locator` |
| `README.md` | 可见 | 本说明 |

## 2. 字段说明

### questions.jsonl
- `id`：`Q-01` .. `Q-20`，与 golden 一一对应。
- `coordinates`：坐标对象（`region`、`universe`、`delay`，可选 `dataset`、`fields`、`operators`、`neutralization`、`parameters`、`goal_program`）。
- `question`：自然语言问题；**不含结论**。
- `category`：题目类别（用于分布统计与归因）。

### golden_answers.jsonl
- `expected_decision`：五选一 —— `apply`（可按条件采用）/ `adapt`（必须改写或限定范围）/ `retest`（需重算/复测）/ `reject`（不可用/应止损）/ `unknown`（证据不足，保持待判）。
- `key_scope`：适用条件与禁用边界。
- `key_counterexample`：至少一个具体反例（Alpha ID / 数值 / 检查名）或等价事实。
- `key_evidence_ids`：引用的台账编号（`EFF-xx`/`INEFF-xx`）或规则 id（`rule:<id>`）。
- `source_locator`：真实源文件相对路径 + 章节/记录编号，供复核。

## 3. 评分（详见根目录 `score_rubric.md` 第 3 节）

单题四元组：`expected_decision`（权重 0.50）、`key_scope`（0.25）、`key_counterexample`（0.25，且需命中至少 1 个 `key_evidence_ids`）。
单题得分不低于 0.75 记为一致；**结论一致率 = 一致题数 / 总题数**，通过线 **≥ 85%**（20 题至少 17 题一致）。

## 4. 类别分布（20 题）

| 类别 | 题数 | 题号 |
|---|---:|---|
| 算子语义（operator_semantics） | 3 | Q-01, Q-02, Q-07 |
| 分布塑形与 PC 降拥挤（distribution_pc） | 2 | Q-03, Q-14 |
| 正交与席位（orthogonality） | 1 | Q-04 |
| 字段语义与 GLB（field_semantics_glb） | 1 | Q-05 |
| 中性化（neutralization） | 3 | Q-06, Q-09, Q-12 |
| PC/SC 证据完整性（pc_evidence） | 3 | Q-08, Q-15, Q-19 |
| Universe 迁移（universe_migration） | 1 | Q-10 |
| 风险与子区检查（risk_checks） | 1 | Q-11 |
| 实验设计与证据计数（experiment_design） | 1 | Q-13 |
| 衰减与平滑（smoothing_decay） | 2 | Q-16, Q-17 |
| 门控与流动性（gating） | 1 | Q-18 |
| 数据预处理与类型（data_preprocess） | 1 | Q-20 |

`expected_decision` 分布：apply 5（Q-02/03/04/05/06）、adapt 5（Q-11/12/13/14/20）、reject 9（Q-01/07/08/09/10/15/16/17/18）、unknown 1（Q-19）、retest 0。以 `golden_answers.jsonl` 实际字段为准。
