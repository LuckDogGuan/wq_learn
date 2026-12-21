# Golden Process — P-ARC-route8

> **盲测禁看**。记录会话 `cb468e45-65db-4a0a-b58a-64c674dfc5a3`（2026-12-16）与其接续会话 `e5d9168a-208c-43c8-9873-5fbe35e4e147` 中，把路线⑧（ARC/RAA）从离线原型推进到持续自动回测的关键动作与触发条件；并用仓库 `D1_ARC_ROUTE8_SUBMISSION_PLAN.md`、`arc_route8/README.md`、`ROUTE8_RUN_LOG.md` 交叉核实。

## 1. 先保护路线⑦（ADR-0004 隔离）

1. **不借空档、不自动回切**：同一账号只运行一条路线；切换必须显式，先拦新触发/续发，等在途批回收后再停。
2. 实际操作：向路线⑦下发 `pause-all`；13:28 CST 4 批在途 `ROLL-5-USA-*` 回收后进入 `PAUSED`（仍余 1 条 `RESULTS_UNOBSERVED` 遗留）；13:29 CST 停止 `worldquant-route1-eur.service`，确认 4 个 systemd 单元全部 `inactive`；禁用 Windows 3 个 `WQ_AGY_Autopilot_*` 计划任务与广州 `worldquant-q4-ready-review.timer`；写入停机基线（纽约日 2026-12-16 `used=232`）。
3. 证据：`ROUTE8_RUN_LOG.md` 2026-12-16 13:16–13:41 节；`HANDOFF_20261216_174115_cb468e45.md` §3。

## 2. 先离线、再线上（最小路径）

1. **离线回放原型**：`arc_route8/` 只处理本地 JSON、不调用 BRAIN；用 `example.json` 实跑 8 父/16 子、6 种研究状态；6 轮上限、状态机、SC/PC/相关性与交付判定均有单测；隔离副本全量 376/376、ARC 61/61、护栏 4/4，合计 437 项通过。
2. **只读现场盘点**：确认路线⑦正在广州 `active`，且存在在途批与 `RESULTS_UNOBSERVED`，按 ADR-0004 严禁混跑；确认 `arc_route8` 只是离线原型、无在线派发器，因此当时「直接推送运行」不可行，先停在准备阶段并报告硬阻断。
3. **独立在线适配包** `arc_route8_live/`：与 `arc_route8/`、路线⑦生产代码完全隔离；严格白名单禁止 `/submit`、`/check`、`PATCH`；部署到广州 `/root/worldquont/arc_route8_pilot/`（非 git 目录，Python 3.13）。

## 3. 平台传输/并发实测与修复（关键转折）

1. **数组 POST 失败**：`pilot_20261216_01` 用 `REGION_AGNOSTIC` 数组（2 批 × 8）→ 约 10.5s 返回 `status=ERROR`、16 子项全部 `CANCELLED`、0 额度消耗。3 组对照证明：**单条对象 `POST /simulations` 正常完成并产出父本+4 子本**，2 条数组在 `progress=0.1` 即 ERROR。→ 改为 `serial` 单对象提交。
2. **Gold 在途子槽硬上限 = 6**：`4+2=6` 并发零 429；`3+4=7` 与 `4+4=8` 触发 `429 CONCURRENT_SIMULATION_LIMIT_EXCEEDED`。→ 调度器实现有限并发 + `post_429_throttle` 自动降档（`effective_concurrency=1, effective_child_slots=4`），不丢单、不中断整批。
3. **回执归一化缺陷**：`pilot_20261216_02` Batch 1 8 父/28 子全部 `COMPLETE`，但入库时 `normalize_batch_receipts` 报 `Could not match simulation ... to a pending candidate`；根因是 `GET /simulations/{id}` 的 `sim.settings` 不含 `simulationMode`，而 `GET /alphas/{parent_id}` 的 `parent_data.settings` 才含 `"simulationMode": "FULL"`。→ 修复为合并 `sim.settings` 与 `parent_data.settings` 后再做子集匹配；原始回执安全落盘（217,884 字节）后回放恢复。
4. 证据：`ROUTE8_RUN_LOG.md` 2026-12-16 13:40–15:36 节；transcript step 430–678。

## 4. 从试点到 24×7 守护进程

1. **`pilot_20261216_03`**：`concurrent` 模式，Batch 1–2 全部 `COMPLETED_FULL` / `READY`，16 父本 / 54 子本，`failed=0`，账实对账 `264+54=318`；但 `2R/3R/4R = 0/0/0`、Double-2 = 0，最高子本 `analyst69` `GLB/TOPDIV3000` Sh=1.16。
2. **持续守护** `arc_route8_live/daemon.py` + `worldquant-arc-route8.service`（账本 `arc_daemon_v1`）：
   - 每批前校验路线⑦ 4 单元 `inactive`；
   - 6 子槽 first-fit 装箱并发；429 退避降档；
   - WDS 先验自动补池（183 个多区数据集、11,894 条字段先验，剔除黑名单/拥挤 `pv1`）；
   - 高潜种子（`|Sharpe|>=1.0` 或双区 `>=0.8`）自动 6 轮单轴精修；
   - 满额日终休眠、跨日自动续跑；`daemon-ctl pause/resume/status`。
3. 结果：Batch 1 8 父/27 子、Batch 1–4 累计 32 父/0 失败、`best_sh=1.47`；本地回归 `102 passed`。
4. 证据：`ROUTE8_RUN_LOG.md` 2026-12-16 16:26–18:11 节；`HANDOFF_20261216_174115_cb468e45.md`。

## 5. 5–8 天容量与四区 0-FAIL 锚点反推

1. **容量升级**：`--universes SMALL,MEDIUM,LARGE --fields-per-dataset 12 --max-explore-rounds 3` + 守护 `scan_chunk=12` 滚动深扫；合并 `wds_prewarm_cache.json` → `daemon_field_cache.json`（28 非空集/108 字段/297 待探父本/60 锚点 = 0.56 天已落盘；按前 30 集 36.7% 命中率推算 5–8 天）。
2. **四区 0-FAIL 锚点反推**：新增 `proven_anchors.py`，从路线⑦库只读 URI 提取 GLB/USA/ASI/EUR 的 0-FAIL 因子，按中性化映射与目标池四区 `/data-fields` 交集核验；`--audit-json` + `--min-per-region 5` 保底；最终产出 **60 条**多区 0-FAIL 锚点：**GLB 13 / USA 7 / ASI 20 / EUR 20**；宇宙分布 LARGE 40 / MEDIUM 8 / SMALL 12。
3. **Batch 5 注入**：3 条四区 Tier-0 锚点（GLB `global_seasonal_model` Wj3v6XGx Sh=2.25、USA `ai_equity_alpha` 88G6KXzX Sh=1.68、ASI `imbalance5` npm3p6wE Sh=4.17）+ 4 条单轴精修 + 1 条新缓存探索种子。
4. 证据：`ROUTE8_RUN_LOG.md` 2026-12-16 18:11 节；`e5d9168a` transcript step 158。

## 6. HALTED_UNCERTAIN 根因与修复

1. **现象**：`arc_daemon_v1` Batch 6 的 8 父本在平台全部 `COMPLETE`（27 子本，含双 2 `GrKAZYdJ` GLB S=3.10/F=2.50 与 ASI S=2.82/F=2.59、`j2PR719e` EUR 2.49/2.38、`j2PR7V79` 四区全正 GLB 3.01），但记账时 `ledger.py::_collect` 抛 `complete:ValueError` 进入 `HALTED_UNCERTAIN`。
2. **根因**：`proven_anchors.py` 对 `cov < 0.50` 静默丢弃区域，使 `ANCHOR:LARGE:GLB:other335:4bb4dd12` 被误判为 3 区 `['ASI','EUR','GLB']`，而平台 `region=ALL` 实际产出 4 区 `['ASI','EUR','GLB','USA']`。
3. **修复**：移除 `cov<0.50` 静默丢区，改为记录全部存在区域（仅当非 MATRIX/VECTOR 或 `min_cov<0.10` 才拒绝整字段）；`LOOKUP_SCHEMA_VERSION=2` 防复用 v1 脏缓存；对 v1 Batch 6 只读 `reconcile` 一次 → `RESULTS_UNOBSERVED`（不重发）；v2 重验 60 条锚点 `kept=60/dropped=0`，修正 3 处缺区；v2 服务恢复 `active`。
4. **后续（仓库记录，超出两会话范围）**：v3 Batch 13 与 v4 Batch 1 仍出现平台实际地区少于预估；新增 `REGION_MISMATCH_SKIPPED` 只读复核分支，封存 seed、不重发。
5. 证据：`ROUTE8_RUN_LOG.md` 2026-12-17 14:13 节、2026-12-19 14:30/14:47 节；transcript step 1047 及后续。

## 7. 触发条件表

| 触发条件 | 动作 |
|---|---|
| 路线⑦仍在跑/有在途批 | 先 pause-all → 等在途回收 → 停 4 单元 → 写基线；不得混跑 |
| 离线原型未过护栏/单测 | 不上线；先补离线回放与护栏 |
| 数组 REGION_AGNOSTIC POST 返回 ERROR/CANCELLED | 改单对象串行提交 |
| 并发触发 429 CONCURRENT_SIMULATION_LIMIT_EXCEEDED | 自动降档（effective_concurrency=1, slots=4），不丢单 |
| 整批完成但 normalize 匹配失败 | 保留原始回执；修复 settings 合并；只读回放，不重发 |
| 平台受理不明 / 超时 / 缺 ID | 只读 reconcile 一次；仍不明记 RESULTS_UNOBSERVED 并阻断后续派发 |
| 预估地区与平台实际地区不一致 | 复核父/子本 ID 与池；确认后记 REGION_MISMATCH_SKIPPED 并封存 seed |
| 候选不足 / 需要 4–5 天容量 | 多宇宙溢出 + WDS 先验补池 + 6 轮精修 + 缓存预热 |
| 需要至少一区过线反推另一区 | 从路线⑦只读提取四区 0-FAIL 锚点，按字段四区交集核验后注入 |
| 试点/守护运行 | 禁止 /submit、/check、PATCH；禁止自动恢复路线⑦ |

## 8. 证据定位

- 会话：`cb468e45-65db-4a0a-b58a-64c674dfc5a3/.system_generated/logs/transcript.jsonl`（step 0/10/111/430/678/748/843/911/1026/1047）；`e5d9168a-208c-43c8-9873-5fbe35e4e147/.system_generated/logs/transcript.jsonl`（step 0/158）
- 交接：`.scratch/handoffs/HANDOFF_20261216_174115_cb468e45.md`
- 规则：`docs/整理与研究/workflow/D1_ARC_ROUTE8_SUBMISSION_PLAN.md`、`D1_ARC_ROUTE8_RESEARCH.md`、`docs/adr/0004-arc-route8-isolation.md`
- 原型：`arc_route8/README.md`、`arc_route8/example.json`
- 运行日志：`docs/整理与研究/records/experiments/ROUTE8_RUN_LOG.md`（2026-12-16 至 2026-12-19）
- 台账：`docs/agents/OPTIMIZATION_LEDGER.json`（EFF-97..101、INEFF-102..106）
