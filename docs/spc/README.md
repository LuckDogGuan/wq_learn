# SPC（Systematic Predictions Challenge）统一归档中心

本目录集中存放 WorldQuant BRAIN SPC 相关的全部文档、历次巡检记录与轻量级 API 结构化快照；执行代码与单测统一位于 `legacy_core/pipelines/spc/` 与 `tests/unit/`；大体积原始分页 JSON 留存本地 `data/spc_logs/`（已由 `.gitignore` 过滤，不提交大文件）。

## 最新状态（2026-12-13 23:05，北京时间）

- 12 月个人榜 **第 2,615 名 / 2,664 人**，有效 PnL 9 天，1,109 个标的，与 12 月 12 日一致。
- 49 条计权提交中，日更 30 条有 1 Active、28 Unstable Output、1 Failed。周更 19 条有 18 Unstable Output、1 Failed。
- [12 月 13 日巡检与分析](updates/spc_update_20261213.md) · [最新 API 摘要](snapshots/20261213/spc_summary_20261213.json)

## 目录结构

| 路径 | 内容 |
| --- | --- |
| [guides/](guides/) | 官方口径、Submissions API 参考与历次接口核验（`SPC_SUBMISSIONS_API_REFERENCE.md`、`SPC_SCORING_20261127.md`、`API_实时核验_*.md`） |
| [updates/](updates/) | 历次 SPC 巡检与修订记录 |
| [snapshots/](snapshots/) | 入库留存的轻量级 API 结构化汇总（单日 `< 60 KB`，含 50 条计权明细、Top 20 榜单、榜单枚举与 43 模型目录） |
| [../../legacy_core/pipelines/spc/](../../legacy_core/pipelines/spc/) | 维护与采集脚本：`maintain_spc.py`、`snapshot_spc.py` |
| [../../tests/unit/](../../tests/unit/) | 离线单元测试：`test_spc_maintenance.py`、`test_spc_snapshot.py` |
| `data/spc_logs/`（本地忽略） | 全量提交与榜单、需跟踪的权重历史、操作日志 |

## 后续一键 API 巡检与留档

```powershell
# 一键拉取最新 SPC 全量 API 快照到本地 data/spc_logs/，并同步轻量汇总到 docs/spc/snapshots/
python legacy_core/pipelines/spc/snapshot_spc.py `
  --board 202612 `
  --log data/spc_logs/<YYYYMMDD>_check `
  --prev docs/spc/snapshots/<上一快照日期>/spc_summary_<上一快照日期>.json `
  --export-docs docs/spc/snapshots/<YYYYMMDD>
```
