# Anti-Patterns — P-ARC-route8

> **盲测禁看**。记录路线⑧上线与自动化过程中已验证无效/危险的做法。

## 1. 隔离与安全类

| 反例 | 事实 | 结论 | 证据 |
|---|---|---|---|
| 路线⑦未排空就启动⑧ | ⑦有 4 批在途 + 1 条 RESULTS_UNOBSERVED；ADR-0004 要求显式切换、先排空 | 必须先 pause-all → 回收在途 → 停 4 单元 → 写基线 | ADR-0004; ROUTE8_RUN_LOG.md 2026-12-16 13:16 节 |
| 试点调用 /submit、/check 或 PATCH | 试点规则明确禁止；只读白名单 | 保持只读；提交/终检另立 ADR | D1_ARC_ROUTE8_SUBMISSION_PLAN.md §5 |
| 自动恢复路线⑦ | 4 个 systemd 单元必须保持 inactive | 不自动回切；由运行负责人决定 | HANDOFF_20261216_174115_cb468e45.md §3 |
| 用离线 demo 证明线上已排空/已通过 | arc_route8/ 只处理本地 JSON；example.json 为合成数据 | 离线证据与 live 证据分开报告 | arc_route8/README.md |

## 2. 平台传输/并发类

| 反例 | 事实 | 结论 | 证据 |
|---|---|---|---|
| REGION_AGNOSTIC 数组 POST | 2 批 x 8 全部 ERROR/CANCELLED（约 10.5s，0 额度）；单对象 POST 正常 | 必须单对象串行/受控并发提交 | ROUTE8_RUN_LOG.md 2026-12-16 13:40 节 |
| 并发 >6 子槽 | 4+2=6 OK；3+4=7、4+4=8 触发 429 CONCURRENT_SIMULATION_LIMIT_EXCEEDED | 在途子槽硬上限 6；429 自动降档 | ROUTE8_RUN_LOG.md 2026-12-16 15:26/16:26 节 |
| 受理不明/超时后拆批重发 | 违反只读对账一次规则 | 记 RESULTS_UNOBSERVED 并阻断派发 | D1_ARC_ROUTE8_SUBMISSION_PLAN.md §3 |
| 对 RA_PARENT 查 PC | 父本返回 HTTP 400；PC 只能查 RA_CHILD | 只对合格子本查 PC；13:00–15:00 CST 跳过窗口 | OPTIMIZATION_LEDGER.json#EFF-98 |

## 3. 回执/账本类

| 反例 | 事实 | 结论 | 证据 |
|---|---|---|---|
| 只读 sim.settings 做匹配 | sim.settings 缺 simulationMode，导致 8 父/28 子全部 COMPLETE 却入库失败（UNCERTAIN） | 合并 sim.settings 与 parent_data.settings；保留原始回执 | ROUTE8_RUN_LOG.md 2026-12-16 14:00 节 |
| cov < 0.50 静默丢地区 | other335 预估 3 区实得 4 区 → _collect ValueError → HALTED_UNCERTAIN，27 子本无法结算 | 记录全部存在区域；仅非 MATRIX/VECTOR 或 min_cov<0.10 才拒绝整字段；schema v2 | ROUTE8_RUN_LOG.md 2026-12-17 14:13 节 |
| 平台实际地区少于预估仍照常结算 | v3 Batch 13 与 v4 Batch 1 重复出现缺区 | 只读复核后记 REGION_MISMATCH_SKIPPED，封存 seed、不重发 | ROUTE8_RUN_LOG.md 2026-12-19 节 |
| 覆盖已完成批次 / 重放同指纹 | COMPLETED_FULL 不可变；v1/v2/v3/v4 用 prior-experiments 去重 | 只追加；同指纹不重复派发 | ROUTE8_RUN_LOG.md 2026-12-17 节 |

## 4. 策略与预算类

| 反例 | 事实 | 结论 | 证据 |
|---|---|---|---|
| 盲扫冷门集 / 多 VECTOR 混装 | GLB 冷门盲扫 <3% 命中；多 VECTOR/多宇宙混装 OOM | 从高分/主题/已验锚点出发；GLB 每批 <=4 条、单一 Universe、<=1–2 数据集 | INEFF-88/89/95 |
| 高拥挤单腿做 ARC | mdl110 2R 0-FAIL 但 EUR PC=0.8844 / GLB PC=0.8426 | 不能凭 0-FAIL/跨族相关低判交付 | INEFF-104 |
| 低 alphaCount 当低 PC | model243（ac=136）GLB Double-2 但 PC=0.7976 | 警惕综合打分模型字段 | INEFF-102 |
| 临界 PC 拉长 decay | fnd17 x pv47 GLB PC 0.6863 (d=10) → 0.7006/0.7020 (d=15) | 保留 d=10 或换非拥挤腿 | INEFF-103 |
| SLOW_AND_FAST / adv20 强门控 | ARC 上 SLOW_AND_FAST 把 S 2.46/1.97 打到 0.56/0.28；ROE adv20 门控 S 2.40→1.32 | 避免；改换强动量腿 | INEFF-105/106 |
