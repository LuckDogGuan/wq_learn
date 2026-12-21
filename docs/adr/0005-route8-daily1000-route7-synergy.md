# ADR-0005 · 路线⑧日限额 1,000 切回路线⑦、动态塔位排除与双向协同

Status: accepted · 2026-12-21 本地代码、单测、systemd 模板与双次定时巡检已就绪；广州服务器当前正由并行对话跑 `arc_unlit_20261221` 精修波次，本 ADR 未触发任何广州服务启停或 BRAIN 请求。

前置依据：[ADR-0004 · 路线⑧ ARC 与路线⑦独立运行](0004-arc-route8-isolation.md)

## 背景

在保持 ADR-0004 硬隔离（`wq_research_v2/src/wq_research_v2/*.py` **0 行改动**、路线⑦数据库不加表、禁止同时运行）的前提下，业务需要把每天纽约配额日的前 ~1,000 个子本预算交给路线⑧（ARC）主攻未点亮塔位，并在达标且排空后自动把剩余额度交回路线⑦回测服务 `worldquant-route1-eur.service`；同时让两条路线沉淀的高 Margin 未亮塔位证据可以安全、只读地双向流转。

## 决策

1. **路线⑧日限额自动切出（`--route8-daily-sim-budget`, 默认 `1000`）**：
   - 在 `arc_route8_live/runtime/route8_daily_budget_state.json` 按纽约日记录 `route8_day_start_activity`。
   - 每批启动前与 `READY` 落账后核对当日路线⑧实际子本消耗：`max(ledger当日SUM(actual), platform_activity - route8_day_start_activity)`。
   - 一旦达标（`>= 1000`）且 `ledger_state == "READY"`（0 在途），写入 `daemon_control.json`（`paused=true`, `reason="daily_budget_1000_handback_route7"`, `handback_ny_day=...`）并调用进程外交接器。
   - 若路线⑧处于 `UNCERTAIN`、`HALTED` 或任一非 `READY` 状态，严禁自动切回路线⑦，仅停机并在心跳标注 `alert="ROUTE8_<state>_NO_AUTO_HANDBACK"`。

2. **动态排除已点亮塔位（含 `model`）与未点亮优先**：
   - CLI 默认 `--exclude-categories model`，并支持读取 `lit_pyramids.json`（实时或缓存快照）动态排除各区已点亮 `(region, category)`。
   - `--priority-categories` 默认：`macro,socialmedia,sentiment,news,earnings,institutions,insiders,shortinterest,risk,analyst,other`。
   - `refresh_daemon_snapshot`、`propose_refinements` 与 `proven_anchors` 注入均过滤 `model` 与全覆盖区域已点亮的候选，并优先排序完全未亮且命中优先级序列的类别。
   - `propose_refinements` 为 `Margin < 10 bp`（`< 0.0010`）的正 Sharpe 种子前置死区提 Margin 分支：`if_else(greater(abs(sig), 0.75), sig, 0)` + `ts_target_tvr_hump(..., lambda_min=0, lambda_max=0.9, target_tvr=0.07)`。

3. **进程外双向安全交接器（`scripts/ops/route8_route7_orchestrator.py`）**：
   - 维护幂等状态机 `route_switch_state.json` 与追加审计 `route_switch_audit.jsonl`（SQLite 独占锁防并发竞争）。
   - `handback-to-route7`：核验路线⑧ `paused=true`、心跳非 `HALTED_*`、账本 `READY`（0 在途）→ 核验平台新鲜额度 → 调用 `wq_os_ctl.py resume-all`（解除 `runtime_control.json` `paused=true`）→ **仅启动 `worldquant-route1-eur.service`**（禁止启动 `worldquant-alpha-screen.service` 与 Q4 审查定时器）。
   - `switch-to-route8`（`worldquant-daily-route-switch.timer`：`OnCalendar=*-*-* 12:50:00 Asia/Shanghai`，`Persistent=false`；EDT 夏令时纽约换日提前至 `12:00 CST`，需同步调至 `11:50:00`）：`pause-all` → 轮询等待路线⑦ `in_flight == 0` 且无 `POST_STARTED/ACCEPTED` 提交预约（超时 15 分钟安全中止不双跑）→ 停止 R7 单元并校验 `check_route7_inactive()` → 等纽约换日并核验新鲜额度 → 解除路线⑧ `paused=false` 并启动 `worldquant-arc-route8.service`。

4. **只读双向协同流水线（`scripts/ops/route7_route8_synergy.py`）**：
   - 正向 `route7-to-route8`：以 `?mode=ro` 扫描路线⑦账本/审计 JSON，剔除 `model` 与已亮类别，导出高 Margin / `0-FAIL` 未亮种子到路线⑧ `proven_anchors` 格式（离线未验证多区的单列 `pending_verify_candidates`）。
   - 反向 `route8-to-route7`：以 `?mode=ro` 扫描 `arc_daemon_v*.sqlite3`，仅提取**恰好 1 个地区 `0-FAIL`**（未达 `>=2` 区 ARC 门槛）且命中未亮塔位的子本，按 `Margin >= 10 bp` 分拆为 `ready_ra_candidates` 与 `margin_opt_candidates`（JSON/MD）。

5. **每日两次（12:00 CST / 00:00 CST）DSH 多子代理只读巡检**：
   - 计划配置：`CRON_TZ=Asia/Shanghai 0 0,12 * * *`（`WorldQuant Daily Route 8/7 Synergy Audit`，新建默认 **DISABLED**，待用户在 Automations 卡片手动启用）。
   - 并发派发 3 路 DSH 只读审计子代理并运行 `route7_route8_synergy.py both`，产物落盘 `data/route_synergy_reports/`。

## 护栏约束

- `wq_research_v2/src/wq_research_v2/*.py` 维持 0 行修改；`test_repo_guardrails.py` 与 `test_arc_route8_guardrails.py` 全部保持绿色。
- 交接器与协同脚本均不含 `/submit`、`/check`、`PATCH`、`verify=False` 或凭据输出。
