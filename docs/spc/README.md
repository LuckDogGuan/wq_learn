# SPC（Systematic Predictions Challenge）统一归档中心

本目录集中存放 WorldQuant BRAIN SPC 相关的全部文档、历次巡检记录与轻量级 API 结构化快照；执行代码与单测统一位于 `legacy_core/pipelines/spc/` 与 `tests/unit/`；大体积原始分页 JSON 留存本地 `data/spc_logs/`（已由 `.gitignore` 过滤，不提交大文件）。

## 最新状态（2026-12-09 13:57 BJT）

- **12 月全榜**：账号 `JG81923` **第 8 名 / 2,506 人**（12/05 为第 6 名 / 2,495 人），`Prompts = 50`，`Total Instruments = 719`（较 12/05 `+215`），`Valid PNL Days = 2`。
- **50 条计权状态**：`31 Active / 18 Unstable Output / 1 Failed`，呈现 100% 频率分层（31 条 `daily` 全部 `Active`；19 条 `weekly` 含 18 条 `Unstable Output` 与 1 条 `Failed`——AM504 `DG13xQy`）。
- 详见最新巡检：[updates/spc_update_20261209.md](updates/spc_update_20261209.md) · [snapshots/20261209/spc_summary_20261209.json](snapshots/20261209/spc_summary_20261209.json)。

## 目录结构

| 路径 | 内容 |
| --- | --- |
| [guides/](guides/) | 官方口径、Submissions API 参考与历次接口核验（`SPC_SUBMISSIONS_API_REFERENCE.md`、`SPC_SCORING_20261127.md`、`API_实时核验_*.md`） |
| [updates/](updates/) | 历次 SPC 巡检与修订记录（2026-11-27 至 2026-12-09） |
| [snapshots/](snapshots/) | 入库留存的轻量级 API 结构化汇总（单日 `< 60 KB`，含 50 条计权明细、Top 20 榜单、榜单枚举与 43 模型目录） |
| [../../legacy_core/pipelines/spc/](../../legacy_core/pipelines/spc/) | 维护与采集脚本：`maintain_spc.py`、`snapshot_spc.py` |
| [../../tests/unit/](../../tests/unit/) | 离线单元测试：`test_spc_maintenance.py`、`test_spc_snapshot.py` |
| `data/spc_logs/`（本地忽略） | 全量原始分页 JSON（完整 273 条 submissions、完整 2,500+ 人榜单、50 条权重历史、操作日志） |

## 后续一键 API 巡检与留档

```powershell
# 一键拉取最新 SPC 全量 API 快照到本地 data/spc_logs/，并同步轻量汇总到 docs/spc/snapshots/
python legacy_core/pipelines/spc/snapshot_spc.py `
  --board 202612 `
  --log data/spc_logs/<YYYYMMDD>_check `
  --prev docs/spc/snapshots/20261209/spc_summary_20261209.json `
  --export-docs docs/spc/snapshots/<YYYYMMDD>
```
