# WorldQuant BRAIN D1-Only 启动

默认路线以 [运行配置](run_config.json) 的 `default_track_id` 为准。启动前应用 [AGENTS.md](../AGENTS.md)。

接班广州现有服务时，先只读核对 `worldquant-route1-eur.service` 的发布目录、JobOS 参数和运行状态。研究路线默认值与广州服务启动参数分别生效。地区列表用于限定授权范围和倍率证据不足时兜底，获本轮授权后方可纳入 GLB。启动验收同时核对部署版的实际选单顺序。

选题、补队、派发或晋级时，所有路线默认按完整 Alpha 的最终倍率降序。有效主题计入加成，无主题时比较 Pyramid。用户指定顺序优先，排除后没有高倍率候选时按地区难易接续。调整入口为 [D1 主题优先排程](../docs/整理与研究/workflow/D1_THEME_PRIORITY_CALENDAR.md)。

检查储备、调整初筛门槛或准备二次优化时，读取 [D1 仓库研究记忆](../docs/memory/D1_RESEARCH_MEMORY.md)。

研究经验、地区类别、历史算子与字段覆盖、新骨架、实验清单以 [因子研究经验知识库](../docs/整理与研究/因子研究经验/README.md) 为统一入口。先定位实际广州观察和反例，再按现行运行配置确定本轮计划。

王哥 Skill、管理员原帖和 `cnhkmcp` 配置优先查看 [本地资料与配置](../docs/整理与研究/records/rules/CNHKMCP_WORKFLOW_SKILLS_OPTIMIZATION_20261126.md#代理共用入口)。

## 路线 ① · 基础优化

在 `EUR/TOP1200/D1` 从[路线①运行日志](../docs/整理与研究/records/experiments/ROUTE1_EUR_TOP1200_RUN_LOG.md)接续。先核对广州服务、纽约日额度和在途批次，再根据 [运行配置](run_config.json) 决定巡检或派发。选字段、补队和派发前读[续队与启动验收](../docs/整理与研究/workflow/D1_RA_BASELINE_V1_TEMPLATE_ROTATION_PLAN.md#续队发布与启动验收)，按 `baseline_v1` 读取双环登记和数据集筛选规则。冻结参数见[基础版运行手册](../docs/整理与研究/workflow/D1_RA_BASELINE_V1_MANUAL.md)。

## 路线 ⑥ · 产出优化

在 `EUR/TOP2500/D1` 从[路线⑥运行日志](../docs/整理与研究/records/experiments/ROUTE6_RUN_LOG.md)接续。按[路线⑥工作流](../docs/整理与研究/workflow/D1_RA_ROUTE6_YIELD_V1.md)复查已完成 FULL，再从已核 QUICK 生成同参 FULL 清单。广州发单按路线⑥批次前缀归因，共用台账去重和额度。

## 路线 ⑤ 暂停

保留 [SuperAlpha 运行手册](../docs/sa_own_35/SA_OWN_35_WORKFLOW.md)、[SA 运行日志](../docs/sa_own_35/sa_own_35_log.md) 和独立台账，等待后续明确指令。

## 路线 ⑧ · ARC 独立运行与日限额双向协同

遵循 [ADR-0004](../docs/adr/0004-arc-route8-isolation.md) 与 [ADR-0005](../docs/adr/0005-route8-daily1000-route7-synergy.md)（`wq_research_v2/src/wq_research_v2/*.py` 0 行改动）。每日纽约日路线⑧前 `1,000` 个子本预算主攻未点亮塔位（默认排除 `model` 并读取 `lit_pyramids.json` 动态排除已亮类别，含 `< 10 bp` 死区提 Margin 分支）；达标且 `READY` 0 在途后由进程外交接器 [route8_route7_orchestrator.py](../scripts/ops/route8_route7_orchestrator.py) 解除路线⑦ `paused=true` 并仅启动 `worldquant-route1-eur.service`。次日 `12:50 CST` 定时器（`scripts/ops/systemd/worldquant-daily-route-switch.timer`，EDT 夏令时改 `11:50`）安全排空路线⑦后切回路线⑧。双向只读协同导出见 [route7_route8_synergy.py](../scripts/ops/route7_route8_synergy.py)；规范与样本见 [路线规则](../docs/整理与研究/workflow/D1_ARC_ROUTE8_SUBMISSION_PLAN.md)、[研究依据](../docs/整理与研究/workflow/D1_ARC_ROUTE8_RESEARCH.md) 与 [实施验收清单](../docs/整理与研究/workflow/D1_ARC_ROUTE8_IMPLEMENTATION_CHECKLIST.md)。

## 显式启动路线 ④

```text
启动路线④。应用 AGENTS.md，先读 forge handoff 摘要，按案例编号验真上轮有效和无效结果，再派 DSH 只读核验并确定下一轮的单一变量。保留完整日志和台账。
```

在仓库根目录执行。主控用 Codex CLI，子代理用 DSH。

```powershell
# 一行预览
python scripts/ops/launch_alphaforge_v4.py
# 只读验收 Codex CLI 和启动摘要
python scripts/ops/launch_alphaforge_v4.py --verify
# 从 Codex CLI 验收 DSH 工具链，成功时输出真实 job 回执
python scripts/ops/launch_alphaforge_v4.py --verify-dsh
# 正式运行一轮
python scripts/ops/launch_alphaforge_v4.py --execute
```

在现有 AI 会话中只读接手时，先生成摘要。

```powershell
$env:PYTHONPATH = 'wq_research_v2/src'
python -m wq_research_v2 forge handoff
```

指定地区、宇宙或数据集时，追加 `--region`、`--universe`、`--dataset`。切换路线时在口令里写明路线编号。默认路线以 [运行配置](run_config.json) 为准。

原始 CLI 日志保存在 `data/alphaforge_v4_runs/`。回执和上轮结论继续追加到 [路线 ④ 日志](../docs/alphaforge_v4/alphaforge_v4_log.md) 与 [归因台账](../docs/agents/OPTIMIZATION_LEDGER.json)。各路线入口见 [路线与日志指南](../docs/TRACKS_AND_LOGS_GUIDE.md)。
