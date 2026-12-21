# 回归测试报告存放说明（`_runs/`）

本目录存放 V2 盲测 / V4 周期回归的报告，每次运行一份，**只追加、不改写历史报告**。

## 文件命名

```
<YYYYMMDD>_<skill_version>_<runner>_<case_set>.md
```

示例：`20261225_wq-exp-v1_rules21_agentA_P3Q20.md`

- `skill_version`：`rules.jsonl` 行数 + sha256 前 8 位，或 Skill 所在 git commit。
- `runner`：执行盲测的模型/会话标识（不含任何 golden 信息）。
- `case_set`：如 `P3Q20`、`P3-only`、`Q-only`。

## 必填章节

1. **运行信息**：日期、skill 版本、模型、隔离方式（禁看文件清单、可见白名单、封存哈希）。
2. **防泄漏声明**：盲测者是否在提交答案前接触过任何 golden 文件；异常情况如实记录。
3. **P 类结果**：每个 case 的 `R / H / C / E`、遗漏的 `must_recall`、踩中的 `must_avoid`、是否通过。
4. **Q 类结果**：逐题 `S_Q / D / B / E`、一致题数、一致率、是否通过。
5. **归因汇总**：按 `Skill缺信息 / 写得含糊 / 执行偏差` 三类列出失分项与证据。
6. **结论**：PASS / FAIL；是否回到 S4 修改 Skill/rules。
7. **后续动作**：具体改动提案（文件 + 条目 + 负责人）。
8. **附件**：盲测原始答案文件路径（建议放 `.scratch/` 或本目录 `attachments/`，不入 Skill）。

## 当前状态（阶段 S5）

- **尚未运行盲测**。本阶段只建立基准案例库、评分表与防泄漏规程。
- 首次 V2 盲测在 S5 验收后由主会话安排新会话执行；报告写入本目录。
- 本阶段不调用任何 WorldQuant 平台接口，不产生回测消耗。

## 目录约定

- 报告正文：`_runs/<run_id>.md`
- 原始答案（可选）：`_runs/attachments/<run_id>/`（仅存盲测输出，不含 golden）
- 禁止把 `golden_answers.jsonl`、`golden_process.md` 或 `golden_result.json` 复制进 `_runs/`。
