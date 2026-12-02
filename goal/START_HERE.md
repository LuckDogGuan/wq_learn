# WorldQuant BRAIN D1-Only 启动

## 默认路线 ⑥

应用 `AGENTS.md` 和 `wq-d1-closed-loop`。在 `EUR/TOP2500/D1` 先复查已完成 FULL，再从已核 QUICK 生成同参 FULL 清单。用[路线⑥工作流](../docs/整理与研究/workflow/D1_RA_ROUTE6_YIELD_V1.md)运行只读计划和清单验收。广州发单按路线⑥批次前缀归因，共用台账去重和额度。每三小时从[运行日志](../docs/整理与研究/records/experiments/ROUTE6_RUN_LOG.md)接续，核对服务、结果、额度和下一波可发量，再追加本轮回执。

## 路线 ① 断点

TOP1200 首批诊断服务为 `worldquant-route1-top1200-probes.service`。旧 `RA-R1-20261130-EUR-*` 队列收口见 [EUR 收口与轮动断点](../docs/整理与研究/records/rules/ROUTE1_EUR_TEMPLATE_REVIEW_20261130.md)。恢复路线①时按 [续队、发布与启动验收](../docs/整理与研究/workflow/D1_RA_BASELINE_V1_TEMPLATE_ROTATION_PLAN.md#续队发布与启动验收)。冻结版参数见 [基础版运行手册](../docs/整理与研究/workflow/D1_RA_BASELINE_V1_MANUAL.md)。

路线①固定 `EUR/TOP1200/D1`。启动和自动候补读取 `baseline_v1.universe`，逐批核对批次、设置和逐条覆盖设置。选字段、自动候补和派发前读 [路线①模板轮动与验证计划](../docs/整理与研究/workflow/D1_RA_BASELINE_V1_TEMPLATE_ROTATION_PLAN.md#eur-锁定与字段筛选)，用华子哥 WebDataScope 的同坐标档案在不同 category 和 dataset 间铺开。每个模板至少 100 次有结果且去重的回测，按编号逐个轮动，良好与未验证按回测条数 5:5 分配。

## 路线 ⑤ 暂停

保留 [SuperAlpha 运行手册](../docs/sa_own_35/SA_OWN_35_WORKFLOW.md)、[SA 运行日志](../docs/sa_own_35/sa_own_35_log.md) 和独立台账，等待后续明确指令。

## 显式启动路线 ④

```text
按 wq-d1-closed-loop 启动路线④。应用 AGENTS.md，先读 forge handoff 摘要，按案例编号验真上轮有效和无效结果，再派 DSH 只读核验并确定下一轮的单一变量。保留完整日志和台账。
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
