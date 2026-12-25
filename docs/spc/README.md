# SPC（Systematic Predictions Challenge）统一归档中心

本目录集中存放 WorldQuant BRAIN SPC 相关的全部文档、历次巡检记录与轻量级 API 结构化快照；执行代码与单测统一位于 `legacy_core/pipelines/spc/` 与 `tests/unit/`；大体积原始分页 JSON 留存本地 `data/spc_logs/`（已由 `.gitignore` 过滤，不提交大文件）。

## 最新状态（2026-12-23 09:58，北京时间）

- 12 月个人榜 **第 2,762 名 / 2,811 人**（`prompts=49` 为本轮替换前口径），有效 PnL **15 天**，`instruments=1,606`，官方实测 **`segments=14`**，`scaledDailyPnl=18.79`。
- 跨 8 日快照（`12/09→12/23`）二次复核定位 8 个持续差/修后仍差/平台停用槽位：`AM204`/`AM305`/`AM408`/`AM502`（8/8 全程 `Unstable`）、`AM101`/`AM208`/`AM304`（7/8，改版首跑仍 `Unstable`）、`AM402`（12/23 03:49 因连续 3 次失败被平台清零停用）。
- 本轮不再修补上述旧策略，已通过 API 全部清零退役并新建 8 条全新日更策略 **`SP601`–`SP608`**（各 `0.50` 权重试跑，18 只 OpenFIGI 核验精简清单 + Web Search + GICS 行业列，跨 5 大稳态模型均衡分配）：总计 `309` 条提交、`50/50` 满额计权（**`40 Active / 10 Unstable Output / 0 Failed`**，日更 `38/38` 全部 `Active`），**14 细分领域 `14/14` 全覆盖**（`Real Estate` Active 从 2 条增至 **9 条**，去重样例标的由 `127` 扩至 **`192` 只**）。
- [12 月 23 日二次巡检与整批替换记录](updates/spc_update_20261223.md) · [最新 API 摘要](snapshots/20261223/spc_summary_20261223.json)

### 近期记录（2026-12-21 / 2026-12-18）

- 12 月 21 日新建的两条精简核验清单周更策略 `4xO2QND`（AM405）与 `4OQMk7B`（AM504）已通过 12/22 首轮实跑并保持 `Active`；12 月 18 日新建的日更 AM407 `yEOmZJD` 已连续 3 个交易日保持 `Active`。
- [12 月 21 日巡检与评分细化](updates/spc_update_20261221.md) · [12 月 18 日巡检](updates/spc_update_20261218.md) · [12 月 18 日修改核验](updates/spc_rank_optimization_20261218.md)

## 目录结构

| 路径 | 内容 |
| --- | --- |
| [guides/](guides/) | 官方口径、Submissions API 参考与历次接口核验（`SPC_SUBMISSIONS_API_REFERENCE.md`、`SPC_SCORING_20261127.md`、`API_实时核验_*.md`） |
| [updates/](updates/) | 历次 SPC 巡检与修订记录 |
| [snapshots/](snapshots/) | 入库留存的轻量级 API 结构化汇总（单日 `< 60 KB`，含计权明细、14 细分领域覆盖审计、评分卫生检查、Top 20 榜单、榜单枚举与模型目录） |
| [../../legacy_core/pipelines/spc/](../../legacy_core/pipelines/spc/) | 维护与采集脚本：`maintain_spc.py`、`snapshot_spc.py`、`segments.py`（14 细分领域与评分审计模块） |
| [../../tests/unit/](../../tests/unit/) | 离线单元测试：`test_spc_maintenance.py`、`test_spc_snapshot.py`、`test_spc_segments.py` |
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
