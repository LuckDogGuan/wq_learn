# JobOS 多日调度实施方案

实施蓝图和 WP1–WP6 的原始验收要求见 [原始计划](../../../todo/os_multiday_scheduler_implementation_plan.md)。本页记录仓库入口、生产启用条件和回退方法。执行证据见 [首轮验收记录](../records/experiments/JOB_OS_ACCEPTANCE_20261204.md)。

## 队列与额度

- **主题与高最终倍率最高优先（所有路线通用）**：每次补队与派发先读取 `goal/run_config.json -> job_os_policy.active_themes` 与 [主题排程](D1_THEME_PRIORITY_CALENDAR.md)。在有效活动期内（如 `2026-12-07` 至 `2027-01-03` EST 的 `GLB / TOPDIV3000 / D1` 2×–3× 主题），JobOS 默认优先排做高合并倍率主题批次（`priority=1`、单批 4 条、每作业 128 条；`theme=true` 官方 3× 候选与 10 个核定数据集按 `3.4× → 3.3× → 2.4× → 2.3× → 2.2×` 排序，剔除 `techindi_model` 与低覆盖观察池 `finnews_nlp_scores`；主题 `Sh>=1.25, Fit>=0.55` 种子立即以 `priority=1` 抢占晋级 FULL 核验 `MATCHES_THEMES`）。**仅当无有效主题、主题候选已排满或用户明确排除/指定顺序时**，才退回按地区难易与无加成 Pyramid 倍率顺位 `EUR/TOP1200 → USA/TOP3000 → GLB/TOP3000 → GBR/TOP700 → IND/TOP500 → ASI/MINVOL1M` 兜底推进，全程保持 D1。GLB 单批占 2 槽，地区硬上限 3 线程，其他地区 4 线程。
- 每日计划派发上限 4,800，平台日余额到 200 时停发。Stage 1–2 默认用 QUICK、`decay=0` 和 `SUBINDUSTRY`。按地区先安排约 2,000–2,500 条 QUICK 与 1,500–2,000 条 FULL 的软目标，剩余额度由当时可执行阶段使用。所需 4,800 条日用量按 `America/New_York` 日期统计，上海时间冬令时 13:00、夏令时 12:00 换日。
- **8–10 天滚动水位（`< 3` 天自动补队）**：默认排入 **8–10 天量**（目标 `refill_days=9.0` ≈ `43,200` 条，预留 `1.0` 天 = `4,800` 条余量供自动派生的 S3–4 FULL 插队，SQLite 入队执行 **十天硬上限 `max_runway_days=10.0` = `48,000` 条**）。当总队列低于 **三天（`low_waterline_days=3.0` = `< 14,400` 条）** 或有效主题队列低于 **两天（`theme_low_waterline_days=2.0` = `< 9,600` 条）** 时自动补充回 8–10 天水位（主题常备约 6 天 = `28,800` 条）。缺少该地区和 Universe 的 D1 字段分类证据时，补队报告阻塞位置。手动冻结的任务继续保留其容量。
- 每个完成任务生成 JSON 战报和 Markdown 台账。QUICK 合格种子可派生一个优先级更高的 FULL 子任务，固定 `maxTrade=ON` 并比较 `decay=5,10`。实盘 `MATCHES_PYRAMID.effective` 单独取平台记录。通过本地 SC 的合规 FULL 候选登记到独占 PC 队列。

## 在本地验证

从仓库根目录运行。将第二条命令的 SQLite 路径指向可写的台账副本。命令按快照中实际可证明的字段供给排队。

```powershell
python wq_research_v2/scripts/build_multiday_region_queue.py --root data/job_os_staging --import-metadata data/route1_eur_top1200/eur_top1200_unlit_all_fields_20261204.json --metadata-region EUR --metadata-source 'BRAIN data-fields EUR/TOP1200/D1, 2026-12-04'
python wq_research_v2/scripts/build_multiday_region_queue.py --root data/job_os_staging --ledger data/job_os_staging/ledger.db
python scripts/ops/wq_os_ctl.py --db data/job_os_staging/ledger.db --control data/job_os_staging/runtime_control.json --progress data/job_os_staging/progress.json status
python scripts/ops/sync_and_screen_local.py --metadata-root data/job_os_staging
```

`--import-ledger-metadata <SQLite>` 可从现有快照导入有类别、实时覆盖率及日期覆盖率的字段记录。`sync_and_screen_local.py --source <SQLite>` 从本地台账创建一致性快照。筛选输出包括全库和分地区 CSV、待 PC JSON、字段记分板及离线完成台账。正交剪枝使用同地区候选本地 PnL，保留高 Margin，缺数据的行会记录待验证状态。`--sc-cache` 指向含候选和 OS PnL 的 SQLite 缓存。

## 受管服务与回退

第二轮验收时应先验证元数据、初始库存与旧服务在途清点。使用独立部署目录和同一进程池窗口交接。受管服务入口为 `python -m wq_research_v2.daemon_ra_runner --job-os`，可用 `--job-os-dir` 指定数据目录、`--job-os-ledger` 指定台账。服务沿用 `MemoryMax=512M`、`RestartSec=10s`，额度休眠状态通过 `progress.json` 核验。将旧服务命令保存在切换记录中，回退时停止受管服务并以原命令或 `--legacy-loop` 恢复，先清点在途与已完成任务。

切换后，在上海时区只保留一条 JobOS 巡检排班。计划时刻为 `08:10`、`13:10`、`19:10`（`10 8,13,19 * * *`，`ExactTiming=true`）。巡检读取进度与阻塞信息。满额时守护进程按纽约换日日历自动恢复。使用 `wq_os_ctl.py --ssh guangzhou status` 复核部署后的服务状态，热调槽和恢复任务时可用以下命令。

```powershell
python scripts/ops/wq_os_ctl.py --ssh guangzhou set-slots --slots 2 --cap EUR:2
python scripts/ops/wq_os_ctl.py --ssh guangzhou suspend JOB_ID
python scripts/ops/wq_os_ctl.py --ssh guangzhou resume JOB_ID
```

运行独占 PC 前，确认所有主机上的旧回测、独立筛选、PC、人工提交进程及派发定时均已收口。受管守护进程以最新的 `PAUSED` 或 `SLEEP_UNTIL_NY_ROLLOVER` 状态和同机互斥锁交接。`python scripts/ops/wq_os_ctl.py --ssh guangzhou run-pc JOB_ID --confirm-workers-stopped` 只处理登记的 Alpha，使用单槽，关闭 `/check`。正式提交仍由用户通过 [手动提交工具](../../../scripts/ops/提交因子/submit_alphas_v2.py) 操作。
