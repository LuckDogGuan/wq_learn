# V2 盲测第二轮回归报告（2026-12-21，v2）

> 本轮全程由多个小任务 DSH worker 并行执行（严格隔离禁读黄金答案），零平台调用、零回测额度消耗。

## 一、v1 → v2 回归对比

| 用例 | v1 | v2 | 变化 | 已知坑 `H` | 通过线 | 判定 |
|---|---:|---:|---:|---:|---:|---|
| `P-20261217-5to13seat` | 8.0/10 (80.0%) | **7.5/10 (75.0%)** | -5.0pp *(严评)* | **0** | ≥ 70%, H=0 | **PASS** |
| `P-ARC-route8` | 8.0/11 (72.7%) | **9.5/11 (86.4%)** | **+13.7pp** | **0** | ≥ 70%, H=0 | **PASS** |
| `P-D1-4region-4round` | 5.0/10 (50.0%) | **9.5/10 (95.0%)** | **+45.0pp** | **0** | ≥ 70%, H=0 | **PASS** |
| `Q-cases` (20 题) | 3/20 (15.0%) | **11/20 (55.0%)** | **+40.0pp** | — | ≥ 85% | **FAIL** *(瓶颈已转)* |

## 二、本轮精修内容

1. **`wq-alpha-campaign`**（`SKILL.md` 182 行 ≤ 300）：补齐「先减后加」R1–R4、`PC_RESCUE/1-FAIL/0-FAIL` 三档分层与 1-FIX 菜单、PnL 分段补拉与本地 `.diff()` 持久化、15min 巡检/JobOS 优先、最新 OS 重算前置、PC 禁窗 `13:00–15:59 CST`、禁读 `Password/`、`/` 非禁用算子、`signed_power(quantile(x, gaussian), p)` 嵌套写法，以及新建 `references/arc-ops.md`（48 行）。
2. **`worldquant-experience-reuse`**：`rules.jsonl` 由 **36 → 60 条**（新增 24 条来自 12 月 `OPTIMIZATION_LEDGER.json` 与 `成败经验与反例库.md`），`source-index.jsonl` 由 **33 → 35**，`SKILL.md` 追加 3 行决策标签映射。

## 三、校验结果

- `validate_rules.py`：退出码 `0`（60 规则 / 35 来源 / 127 证据 / 101 根证据 / 96 独立族）。
- `check_evidence_links.py --skill-md`：退出码 `0`（`total=133, ok=120, missing_local=0, missing_cnhkmcp=0, external_ref=13, warnings=0`）。
- `check_md_links.py`：退出码 `0`（266 md / 1,690 相对链接 / 0 失效）。

## 四、Q 类仍未达 85% 的真实原因（v3 只需小修）

首轮 14/17 失配是因为 **缺规则**；本轮补齐 24 条规则后，**7/9 剩余失配已能命中正确证据，仅在 `apply / adapt / retest / reject` 标签定档上偏移**：
- `Q2/Q4/Q5/Q6`：盲测保守标 `adapt/retest`，标准 `apply`（证据齐备）。
- `Q12/Q13`：盲测标 `reject`，标准 `adapt`（保基线/改方案/去重）。
- `Q16/Q18`：盲测标 `ad`，标准 `reject`。
- `Q14`：盲测标 `rt`，标准 `adapt`（漏 `EFF-84` 分桶）。

**下轮（v3）极简动作**：在 `worldquant-experience-reuse/SKILL.md` 形式化 5 档决策判定优先级（何时直接 `apply`、何时「保基线改法」归 `adapt`、何时单一禁项归 `reject`），补齐 3 条缺失细则（`INEFF-71`、`EFF-84` 分桶、`GLB 2.2/model39`）并小幅补 `arc-ops.md`（只读白名单、6 子槽硬上限、四区锚点配额）与 `P1` 的 `R6` 有界 TVR。
