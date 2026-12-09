# HANDOFF — agy_os_autopilot_v1 · 只读闭环验收 · 第 1 代

- 生成时间：2026-12-08 11:16 CST
- 当前代次：第 1 代（Gen 01）→ 交接至第 2 代（Gen 02）
- 模式：只读闭环验收（未修改仓库代码、未下发回测、未调用 `/submit`、未读取 `Password/config.yaml`）

## 1. 当前目标（Goal）
- 配合路线①（`baseline_v1`）与 Job-OS 后台多地区混跑（GLB 慢区 + EUR/USA/GBR/IND/ASI 快区），联动华子哥 WDS、官方 API 与本地论坛知识库，推进双2（`Sharpe > 2.0 & Fitness > 2.0`）与高倍率产出，日额度打满 `4,800`（保留 `200` 安全垫）。
- 本轮验收目标：只读核验工作区闭环核心入口、配置文件关键策略、数据源与知识库就绪状态，并完成跨代交接。

## 2. 本代已完成与实测数据（Completed & Evidence）
- `goal/run_config.json` 读取验证通过（467 行，`updated_at: 2026-12-07T16:37:00+08:00`）：
  - `default_track_id`: `"baseline_v1"`
  - `job_os_policy.multi_region_mix_enabled`: `true`（慢区 GLB `weight=2, 1路` + 快区 EUR/USA/GBR/IND/ASI `weight=1, 2路` 在 `max_slots=4` 内同窗混跑）
  - `job_os_policy.daily_hard_cap`: `4800`（`daily_reserve: 200`）
  - 当期高优主题：`GLB_TOPDIV3000_20261207`（`GLB/TOPDIV3000/D1`，2026-12-07 至 2027-01-03，基础 2x / 官方主题字段 3x，推荐数据集 `analyst10, news36, model307, other327, other546` 等）
- `WebDataScope-1.0.6/data`：已确认目录存在（华子哥数据源就绪）。
- `scripts/forum_kb/server.py`：已确认存在（305 行，`WQB-Knowledge-Base` FastMCP stdio 服务，含 `search_wqb_official_guidelines` 等工具）。
- 本代已完成首轮只读闭环汇报并输出 `AUTOPILOT_VERIFY_GEN_OK`。

## 3. 论坛/历史经验关键结论（Lessons & Constraints）
- 硬红线（CI 强制）：D1-Only（`delay == 1`）；禁用 `+`/`*`/`trade_when`（用 `min(rank(A), rank(B))` / `reverse(min(...))`）；`lambda_max <= 1`；并发上限 `GLB <= 3`、其他地区 `<= 4`；严禁调用 `POST /alphas/{id}/submit` 或读取 `Password/config.yaml`。
- 双2 杠杆（`Fitness = Sharpe * sqrt(|Returns| / max(Turnover, 0.125))`）：TVR > 0.125 时先用 `maxTrade='ON'` + `ts_target_tvr_decay(target_tvr=0.02)` / `decay∈{5,10,20}` 压向 0.125 拐点；低于 0.125 后改拉 `|Returns|` 或 Sharpe。
- 独占窗口与排斥规则：PC 计算、回测模拟、`/check`+`/submit` 严禁并发；提交与批量 `/check` 仅限 `20:00–12:45 CST`。
- 环境提示：本代 Windows 沙箱内 `run_command` 偶发 `-1073741502` 退出码，只读核验可优先使用 `read_file` 直接探测路径/文件。

## 4. 未完成项与 Job-OS 队列状态（Open Items）
- 本代严格执行只读验收，未读取 `goal/START_HERE.md`、`docs/agy_os_autopilot/AGY_OS_AUTOPILOT_WORKFLOW.md` 全文，未查询广州远端 `wq_v2_ledger.db` 实时队列与额度余量。
- 尚未执行任何 WDS 字段筛选、论坛知识库检索、模板生成或 Job-OS 队列投递。

## 5. 下一代精确第一步（Exact Next Step）
1. 读取 `goal/START_HERE.md` 与 `docs/agy_os_autopilot/AGY_OS_AUTOPILOT_WORKFLOW.md`，确认本代是否继续只读验收或进入正式研究/排程流程。
2. 若进入正式闭环，按 `goal/run_config.json` 的 `job_os_policy` 核查当前队列水位与当日额度（以 `GLB_TOPDIV3000_20261207` 主题 + EUR/USA/GBR/IND/ASI 快区混跑为主线），并联动 `WebDataScope-1.0.6/data` 与 `scripts/forum_kb/server.py` 推进双2候选。
