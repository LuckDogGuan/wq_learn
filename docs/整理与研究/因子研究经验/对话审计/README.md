# Codex 与 Antigravity 全历史对话证据复盘（2026-12-18）

## 使用本库

对话提供研究假设、原始操作定位、失败原因和验证线索。最终因子数据以本次广州数据库只读导出中的 Alpha ID、任务 ID、表达式、设置及原始结果为准。过去的 `Useful`、0-FAIL、PC/SC 描述属于当时的观察，须结合当前门禁判断。

- [对话总结账本](对话总结账本.jsonl) 与 [文档总结账本](文档总结账本.jsonl) 逐条标记项目下全部 Codex/Antigravity 对话（1,415 条）与全仓 Markdown 文档（1,015 份）的总结状态与指纹；处于 `summarized` / `covered_by_local_doc` / `duplicate_absorbed` / `screened_project_only` / `screened_no_signal` / `external_deferred` 且指纹未变者永久跳过，**仅在新旧通用规则冲突时通过 `conflict_reopen` 定向回查**。
- [总结进度总览](总结进度总览.md) 与 [按来源拆分明细清单](清单/清单_Codex.md)（含 AGY Desktop / AGY CLI 本地关联 / 本地文档去重分卷）提供人类可读看板。
- [对话覆盖统计](对话覆盖统计.json) 记录各来源的覆盖、角色、研究主题和重复记录。
- [对话来源索引](对话来源索引.jsonl) 按会话 UUID 记录原文件路径、读取状态、角色统计、解析异常和 artifact 文件名。
- [研究消息索引](研究消息索引.jsonl) 提供会话 UUID、JSONL 行号、AGY step 号或 FTS 分块、消息角色、主题、地区及股票池关键词、指纹与广州 Alpha ID 匹配线索。
- [广州对照案例证据](广州对照案例证据.jsonl) 保存代表性案例的 Alpha ID、任务 ID、完整表达式和设置、指标、原始检查以及历史 SC/PC 记录状态。
- [归因台账对话关联索引](归因台账对话关联索引.jsonl) 将现有 187 个优化归因条目与历史对话内的条目编号、广州 Alpha ID 连接。160 个条目有对话定位，135 个存在明确编号提及，144 个条目涉及可在广州找到的 Alpha ID。编号提及和 ID 同现只是线索，不能代表独立复现实验。
- [重点经验与反例](重点经验与反例.md) 记录经过广州台账复核的适用边界及后续研究方向。
- [小区与低覆盖类别复盘](小区与低覆盖类别复盘.md) 补齐 GBR、IND、KOR、CHN、HKG、DEU、AMR 的低覆盖类、父子反例和方向对照。

## 范围与口径

使用 Codex `state_5.sqlite` 中历史工作区 `cwd` 或 `git_origin_url` 含 WorldQuant 的会话定位。Antigravity 使用 `conversation_summaries.db` 中 `workspace_uris` 含 WorldQuant 的会话定位，并分别访问 `antigravity`、`antigravity-cli` 的原始容器。

本次对话本身和截止时间后生成的 Codex 子代理会话排除，以避免研究审计自循环。历史工作区迁移前的路径仍包含在索引。读取归档只在内存流式解压，原始文件未改动。摘要文件名、消息角色和定位哈希保留，正文、内部推理、凭据及工具终端原始日志不进入知识库。

| 来源 | 历史关联会话 | 原始读取方式 |
| --- | ---: | --- |
| Codex | 378 | 18 个普通 JSONL，360 个 Zstandard 压缩 JSONL |
| Antigravity Desktop | 206 | 195 个 trajectory SQLite；11 个旧 `.pb` 由 FTS 用户/助手正文分块补读 |
| Antigravity CLI | 336 | 336 个 trajectory SQLite |
| **合计** | **920** | 909 个原始容器，11 个 FTS 降级读取 |

首次盘点的 379 条 Codex 项目关联索引包含当前审计会话；运行期间增加的代理会话也排除。542 条 Antigravity 索引均成功定位。旧 PB 的 FTS 分块保留了用户与助手文本，未证明其原始工具结果完整可恢复。SQLite trajectory 采用已核实的用户、助手、代理消息及现代工具结果字段。旧工具类型、opaque artifact、摘要内引用的远端原始大日志仍可能存在未解析内容，不能据此宣布全历史原始工具证据完备。详细主题数据以 JSON 统计为准。

对话去重按角色与标准化消息文本的 SHA-256 指纹完成。相似表达未强制归并为同一经验。对话中反复报告的同一实验以广州台账 ID/表达式/设置为事实去重键。主题命中允许一条消息出现多个分类，不能相加作为独立 Idea 或回测数。

| 来源 | 原始行或 step/FTS 分块数 | 命中研究主题且去重后的记录 | 至少命中一次的会话 |
| --- | ---: | ---: | ---: |
| Codex | 412,207 | 13,657 | 369/378 |
| Antigravity Desktop | 173,749 | 10,501 | 196/206 |
| Antigravity CLI | 2,991 | 1,269 | 334/336 |
| 总计 | 588,947 | 25,427 | 899/920 |

共去除 752 条同角色完全重复的研究命中，获得 77 条会话中的 589 行指标对照候选。对话解析时报错数为零。SQLite 的统计来自当前读取快照，仍在进行的历史会话可能继续增长。自动主题匹配可能含候选、已知方法复述或运行排障，指标候选也包含比较条件不完整的行。本次对照案例按广州任务证据挑选。

助手研究主题命中分布可作为历史关注点线索。数据集/字段 6,965、交付/筛选 6,416、失败 5,170、适应度与夏普 4,077、换手与衰减 3,589、相关性 3,550、稳健性 2,694、分组 2,565、骨架 Idea 2,184、预处理 1,920、设置 1,653、时序 1,132、条件组合 963、横截面 778、向量 637、换层及消融 536。实际算子和结构覆盖另需台账 AST 统计。

## 检索示例

查找所有含换层/消融的已索引消息，以及与 Guangzhou Alpha ID 联合定位的助手报告（使用 Python 逐行读取 JSONL）：

```python
import json
from pathlib import Path

path = Path("docs/整理与研究/因子研究经验/对话审计/研究消息索引.jsonl")
with path.open(encoding="utf-8") as file:
    for line in file:
        item = json.loads(line)
        if item["role"] == "assistant" and "layer_swap_ablation" in item["topics"]:
            print(item["system"], item["id"], item["locator"], item.get("remote_alpha_ids_mentioned", []))
```

可复现读取入口见仓库 `scripts/analysis/factor_history_audit.py`；使用 Zstandard 解压依赖及广州只读任务导出 `tasks.csv.gz`（同 scratch 上一级）。运行生成索引后，需要人工将候选指标描述与原始台账配对，并记录未确认事项。

## 旧研究摘要与报告在本库的统一定位

以下来源保留历史观察时点、独有证据和原始定位。今后的因子研究使用当前知识库的地区、类别、算子、反例和实验入口，涉及旧实验则回链其原始报告。相同 Alpha ID、任务或批次出现在多个文档时只构成一次事实；历史策略建议以现行规则和本次复核为准。未实际完成的模板、自动晋级、PC、相关性和提交状态仍保留原时点不确定性。

| 旧资料与时点 | 独有证据/差异 | 当前归并入口 |
| --- | --- | --- |
| [两段 Antigravity 对话复盘 2026-12-14](../../../agy_os_autopilot/ANTIGRAVITY_DELIVERY_REVIEW_20261214.md) | Claude `b69a2bf5-f3f2-42e4-a2ff-58744813020e` step 0/44；Gemini `4f739164-9eb9-423b-a4ae-c93e3a6a57b3` step 0/71。两者共用 Codex 计划和部分广州证据。12-14 10:22 CST 的 IMPROVE 库存共有 7015 个，四区 6992 个；作为历史切片保留。 | [对话来源索引](对话来源索引.jsonl)、[研究消息索引](研究消息索引.jsonl)，按原 UUID/step 获取不同建议及真实数据来源。 |
| [四区 183 条 FULL 复盘](../../../agy_os_autopilot/FULL_183_REVIEW_20261214.md)；[90 条 QUICK 复核](../../../agy_os_autopilot/QUICK_90_REVIEW_20261214.md) | 同一 12-14 10:34:56 CST IMPROVE 快照的两个子集，前者按原检查值与门槛、后者按父 Alpha/去模式指纹与主字段回查此前 FULL；未确认正式资格。 | [重点经验与反例](重点经验与反例.md)、[广州全局覆盖数据](../全局覆盖/)、后续按各区真实硬门槛判断。 |
| [19 个未派生 FULL 的 QUICK 作业](../../../agy_os_autopilot/QUICK_19_REVIEW_20261214.md) | 纽约日 12-07 至 12-12 的父作业、20条 Stage 2 记录、19条报告种子及未生成 FULL 的检查链。与 90/183 个库存切片不可直接相加。 | [广州全局覆盖数据](../全局覆盖/)，以父任务、原始晋级条件和最终终态研究漏斗。 |
| [广州精修复盘 2026-12-15](../../../agy_os_autopilot/GUANGZHOU_REFINEMENT_REVIEW_20261215.md) | R3/R4/R5 真实母本、EMEA 与 Margin 取舍、新回测返回时点，最后一次读取时仍有 30 条待回收及 ASI 冻结证据。 | [重点经验与反例](重点经验与反例.md)、[单轴父子证据](../全局覆盖/单轴父子证据.csv)；未回收不可计作失败因子。 |
| [AGY 补做模板复盘 2026-12-12](../../../agy_os_autopilot/catchup/TEMPLATE_REVIEW_20261212.md) | 36 小时轮动、生产 GOOD/UNVERIFIED/黑榜快照，串联 12-09 观测。 | [广州全局覆盖数据](../全局覆盖/)及当前模板/结构统计，历史轮动不是独立回测。 |
| [模板轮动 12-07](../../records/rules/TEMPLATE_AUDIT_AND_REGION_REFRESH_20261207.md)、[12-09](../../records/rules/TEMPLATE_AUDIT_AND_REGION_REFRESH_20261209.md)、[12-10 字段与算子复盘](../../records/rules/TEMPLATE_FIELD_AND_OPERATOR_REVIEW_20261210.md)、[12-10 旧爬山模板库](../../records/rules/OLD_HILL_TEMPLATE_LIBRARY_REVIEW_20261210.md) | 各历史截点和文献模板 ID/来源，初筛模板胜率按当次样本口径（QUICK、纯模板/同字段对照等），旧爬山的登记、部署与首次有效调用分开。 | [全局覆盖](../全局覆盖/)、[算子知识库](../算子知识库/)，新统计以实际任务、结构及分层为分母。 |
| [RA 产出和研究效率复盘 12-04](../../records/experiments/D1_RA_YIELD_AND_PERFORMANCE_REVIEW_20261204.md)、[D1 闭环复核 11-27](../../../D1_CLOSED_LOOP_REVIEW_20261127.md) | 纽约平台日、去重指纹、QUICK/FULL 候选转化、Sharpe 区间难度历史样本。11-27 当时 IS 切片剔除了 CHN/AMR/DEU/IND。 | [广州全局覆盖数据](../全局覆盖/)，统一分母和当前地区范围。 |
| [管理员 224 模板审计 10-12](../../../memory/empirical_reviews/20261012_RA_admin_templates_README.md)、[10-12 广州实跑核查](../../../memory/empirical_reviews/20261012_224模板服务器结果_README.md) | 966 个来源实例凝成 224 个模板；历史核查 20:53 CST 精确匹配 `admin.catalog.*` 为 0，不能把部署/注册当作回测实证。 | [算子知识库](../算子知识库/)及[全局覆盖](../全局覆盖/)的实际 AST/任务统计，可按模板 ID 回溯。 |
| [早期优化指南 8-02 至 8-04](../../../archive/memory/empirical_reviews/Master_Optimization_Guide.md)、[USA D1 优化复盘 8-02](../../../memory/empirical_reviews/优化复盘_20260802/README.md) | 旧市场经验、降 PC 取舍及字段黑名单的当时规则；部分长窗、算子和禁用结论需重新核权限及适用性。历史摘要中个别全称结论不能推广到新字段和不同层。 | [重点经验与反例](重点经验与反例.md)、[小区复盘](小区与低覆盖类别复盘.md)、[算子知识库](../算子知识库/)。 |
| [AlphaForge 文章与流程建议 11-28](../../../../doc/ALPHAFORGE_WORKFLOW_REVIEW_20261128.md) | YL96878 的作者披露与原公开文章，保留原文来源和当时效果描述。 | 作为研究流程和机制假设来源；广州任务的实际收益另行验证。 |

历史记录的当前导航不应把旧摘要与新一轮实测分别计数。该映射不修改或删除原始争议、日志及证据；有明确新数据的旧结论修订见本库各专题。
