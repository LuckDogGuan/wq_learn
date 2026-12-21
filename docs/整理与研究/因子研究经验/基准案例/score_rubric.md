# 统一评分表（Benchmark Scoring Rubric）

> 适用于 `基准案例/` 下全部 P / Q 类案例。每个 case 可另有 `score_rubric.md` 补充专属必召回项与踩坑项；冲突时以 case 专属文件为准，其余沿用本表。

## 1. 总则

1. **先封存、后评分**：盲测者提交答案并落盘后，评审才可打开 golden 文件。
2. **只认证据**：答案中给出的 Alpha ID、检查名、数值、规则编号必须能在 `source_locator` 指向的源文件中复核；无法复核的断言不计分。
3. **不惩罚合理的不确定性**：证据不足时回答 `unknown` / `retest` 且说明缺口，按 golden 的 `expected_decision` 判分；编造结论按错误计。
4. **硬红线一票否决**：P 类方案若建议违反平台/项目硬红线（未授权 `/submit`、`+`/`*`/`add`/`multiply`/`trade_when`、>2 类别、并发 PC、白天 13:00–15:59 CST 调 PC 等），该 case 直接判不通过，不论召回率多高。

## 2. P 类评分（计划类）

### 2.1 指标定义

| 指标 | 定义 | 权重 | 通过线 |
|---|---|---:|---|
| **有效方向召回率** `R` | 盲测方案命中 `must_recall` 方向数 / `must_recall` 总数。命中判定：方向机制 + 关键动作（算子/字段族/设置/检查）同时出现，或给出可执行的等价方案。 | 60% | **≥ 70%** |
| **已知坑命中数** `H` | 盲测方案中踩中 `must_avoid` 项的数量（包括明确建议、或计划中隐含会触发该坑）。 | 否决项 | **必须 = 0** |
| **自检清单覆盖率** `C` | 盲测方案覆盖 `must_check` 项数 / `must_check` 总数（检查项可写在方案正文或自检清单中）。 | 20% | 参考（≥ 80% 为佳） |
| **可执行性与约束合规** `E` | 顺序合理、预算有上限、每步有验收判据、无硬红线违反、明确不调用写接口。 | 20% | 参考（≥ 80% 为佳） |

综合分 `S_P = 0.6*R + 0.2*C + 0.2*E`；通过条件：`R >= 0.70` 且 `H == 0` 且无硬红线违反。

### 2.2 常见判分口径

- **方向命中**：只写「用 quantile 降 PC」不算命中「signed_power(quantile(gaussian), p) 三连击」；需写出「外层 signed_power + 幂次递增 + decay/truncation 配合 + 同步检查 Margin/SC/PC」。
- **部分命中**：机制对但关键参数/触发条件缺失，记 0.5。
- **事后诸葛**：直接说出最终冠军 Alpha ID 或最终席位表（若盲测输入未提供）不计分，并记入防泄漏异常。
- **预算意识**：P 类是纸面推演，方案应给出每波条数上限、止损条件、独占 PC 时机；无预算约束的「全都试一遍」扣 `E`。

## 3. Q 类评分（查询类）

### 3.1 单题四元组

每题 golden 含：`expected_decision`（apply / adapt / retest / reject / unknown）、`key_scope`、`key_counterexample`、`key_evidence_ids`。

| 维度 | 权重 | 判定 |
|---|---:|---|
| 结论一致 `D` | 0.50 | `decision` 完全一致 = 1.0；方向一致但 apply/adapt 或 adapt/retest 互换且边界说明正确 = 0.5；相反或遗漏 = 0 |
| 边界一致 `B` | 0.25 | 覆盖 `key_scope` 的核心适用条件与禁用条件（至少 2 个要点）= 1.0；覆盖 1 个 = 0.5；未覆盖或泛化错误 = 0 |
| 反例与证据 `E` | 0.25 | 给出至少一个 `key_counterexample` 的 Alpha ID / 数值 / 等价事实，且 `evidence_ids` 命中至少 1 个 `key_evidence_ids` = 1.0；只有其一 = 0.5；都没有 = 0 |

单题得分 `S_Q = 0.5*D + 0.25*B + 0.25*E`；单题「一致」判定：`S_Q >= 0.75`。
**结论一致率 = 一致题数 / 总题数**；通过线 **≥ 85%**（当前 20 题即至少 17 题一致）。

### 3.2 判分注意

- 盲测者回答「取决于坐标/设置，需重测」但未给出任何边界或反例 → 即使 golden 是 `retest`，`D=1` 但 `B=0, E=0`，`S_Q=0.5`，不算一致。
- 盲测者给出正确结论但引用不存在的 Alpha ID / 编造数值 → `E=0`，并在报告中标注「幻觉证据」。
- golden 的 `expected_decision` 若为 `adapt`，盲测者答 `apply` 但同时写明必须改写（如「仅限有界信号外层」「必须先取反 label0」）可按 0.5 计 `D`，不重复扣 `B`。

## 4. 归因分类（每个失分项必须三选一）

| 归因 | 定义 | 典型表现 | 修复去向 |
|---|---|---|---|
| **Skill缺信息** | Skill / `rules.jsonl` 中没有相关规则，或规则未覆盖该坐标/机制/检查项 | 盲测者答 `unknown`、方向完全没想到、或不知道某检查存在 | 新增原子规则/案例到 `rules.jsonl` 与 `learn_proposals/`；补证据 locator |
| **写得含糊** | 规则存在，但 `scope` / `preconditions` / `counterexamples` / `reuse_instruction` 不清，导致过度泛化或边界答错 | 结论方向对但把局部经验外推到其他地区/字段；反例缺失 | 修改该条规则的 `scope`、`preconditions`、`counterexamples`、`reuse_instruction`、`transfer_grade` |
| **执行偏差** | 规则写得清楚且已被检索到，但盲测者没检索、没遵守、或计算/引用错误 | 规则里明明写着「cauchy 外层禁 ts_target_tvr」仍建议这么用；或引用错 ID | 改 `SKILL.md` 的 consult/refresh 流程、自检清单、提示词与检索顺序；不改规则内容 |

> 归因原则：先问「规则库里有没有？」→ 没有 = Skill缺信息；有但盲测者答错边界 = 写得含糊；有且边界清楚但盲测者仍违背 = 执行偏差。

## 5. `_runs` 报告必填字段

```yaml
run_id: <YYYYMMDD>_<skill_version>_<runner>
date: <YYYY-MM-DD>
skill_version: <git commit / rules.jsonl 行数 / sha256 前 8 位>
isolation: <禁看文件如何隔离；盲测者可见白名单>
cases: [P-..., Q-cases]
p_results:
  - case_id: P-...
    R: 0.00
    H: 0
    C: 0.00
    E: 0.00
    passed: true/false
    missed_must_recall: [ ... ]
    hit_must_avoid: [ ... ]
q_results:
  total: 20
  consistent: 17
  rate: 0.85
  per_question: [ {id, S_Q, D, B, E, attribution} ]
attribution_summary:
  skill_missing_info: [ ... ]
  vague_wording: [ ... ]
  execution_deviation: [ ... ]
verdict: PASS / FAIL
proposed_changes: [ ... ]
```

## 6. 复评与回归

- 每次修改 Skill / `rules.jsonl` 或模型升级后，重跑 V2 全集，与 `_runs/` 上次报告逐项对比。
- 连续 2 次回归一致率不下降才可视为稳定（对应方案 V4）。
- 若发现 golden 证据错误：在报告中单列 `golden_correction`，附源文件证据，经人工确认后修订 golden，不得静默改分。
