# SPC（Systematic Predictions Challenge）统一归档中心

本目录集中存放 WorldQuant BRAIN SPC 相关的全部文档、历次巡检记录与轻量级 API 结构化快照；执行代码与单测统一位于 `legacy_core/pipelines/spc/` 与 `tests/unit/`；大体积原始分页 JSON 留存本地 `data/spc_logs/`（已由 `.gitignore` 过滤，不提交大文件）。

## 最新状态（2026-12-21 14:40，北京时间）

- 12 月榜单接口 `/consultant/boards/spc?board=202612` 本次巡检期间返回 `HTTP 504`（最近可读快照为 12 月 18 日：第 2,751 名 / 2,777 人，有效 PnL 13 天，`instruments=1,473`，`segments=14`）。
- 平台于 2026-12-21 12:15 正式公告 `Segments` 规则（需覆盖 14 个细分领域中至少 5 个，单条提示词标的占比 ≥ 10% 即贡献）；本轮核查发现旧版 49 条样例缺 `Real Estate`（13/14），AM504 旧版 `DG13xQy` 已被平台自动清零，AM405 `yEOegRD` 转为 `Failed`。
- 本轮已通过 API 完成 AM208（`ydk92w4`）、AM304（`BLV8Pe4`）、AM405（新建 `4xO2QND`）、AM504（新建 `4OQMk7B`）四条核验清单版切换/补位（各 `0.50` 权重试跑）：总计 `301` 条提交、`50/50` 满额计权（`36 Active / 14 Unstable Output / 0 Failed`，权重合计 `46.75`），**14 细分领域覆盖（全量与仅 Active 样例）均达 `14/14`（补齐 `Real Estate`）**。
- [12 月 21 日巡检与评分细化记录](updates/spc_update_20261221.md) · [最新 API 摘要](snapshots/20261221/spc_summary_20261221.json)

### 上一轮记录（2026-12-18 22:38，北京时间）

- AM101 使用核验标的清单版替换旧版（`0.50` 权重，本周已进入计权周期且为 18 条周更中唯一保持 `Active`）；AM407 新版 `yEOmZJD`（`0.25` 权重）首日运行保持 `Active`。
- [12 月 18 日巡检与分析](updates/spc_update_20261218.md) · [12 月 18 日修改核验记录](updates/spc_rank_optimization_20261218.md)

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
