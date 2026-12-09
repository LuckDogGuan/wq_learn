# SPC 巡检记录 · 2026-12-09

北京时间 `13:56–13:58` 通过官方 API 完成全量只读巡检与本地留档（零写入），快照统一保存在 [data/spc_logs/20261209_check/](../../../../data/spc_logs/20261209_check/)。

## 12 月全榜 · API 回读

全量分页拉取 `GET /consultant/boards/spc?board=202612&aggregate=user`，共 **2,506 人**（与 `count=2506` 一致）。账号 `JG81923` 当前为 **第 8 名 / 2,506**（12 月 5 日为第 6 名 / 2,495，小幅回落 2 名，仍稳居前 10）。

| 巡检时间（BJT） | 账户名次 / 总人数 | 计权 Prompt | 标的数 | 有效 PnL 日 | API Scaled Daily PNL | 日名次变化 |
| --- | ---: | ---: | ---: | ---: | ---: | ---: |
| 2026-12-03 09:24 | 1,761 / 1,951 | 50 | 73 | 1 | 74.86 | 0 |
| 2026-12-05 18:48 | **6 / 2,495** | 50 | 504 | 2 | 59.88 | +1 |
| 2026-12-09 13:57 | **8 / 2,506** | 50 | **719** | 2 | 0 | 0 |

### 12 月榜前 10 摘录

| Rank | User | Prompts | Total Instruments | Valid PNL Days | University | Country |
| ---: | --- | ---: | ---: | ---: | --- | --- |
| 1 | `DL39417` | 50 | 620 | 2 | National Taiwan Normal University | TW |
| 2 | `HY64336` | 50 | 980 | 3 | Kyung Hee University | KR |
| 3 | `CM31430` | 50 | 556 | 3 | Harbin Institute of Technology | CN |
| 4 | `NN13042` | 50 | 712 | 3 | Naresuan University | TH |
| 5 | `QB37368` | 50 | 825 | 3 | Tianjin University | CN |
| 6 | `SS35873` | 48 | 652 | 4 | MIT World Peace University | IN |
| 7 | `NN34908` | 33 | 84 | 3 | Kisii University | KE |
| **8** | **`JG81923`** | **50** | **719** | **2** | **Harbin Institute of Technology** | **CN** |
| 9 | `BM26900` | 50 | 526 | 3 | Machakos university | KE |
| 10 | `PB79169` | 30 | 1,600 | 3 | University of Edinburgh | CN |

- 本次全榜 2,506 人的 `scaledDailyPnl` 与 `dailyRankChange` 均为 `0`（与 [SPC 月榜计分口径](../guides/SPC_SCORING_20261127.md) 记录的平台字段表现一致）。
- 前 50 名中 `validPnlDays` 分布为：4 日 13 人、3 日 32 人、2 日 5 人（含第 1 名 `DL39417` 与第 8 名 `JG81923`）。账户标的数较 12 月 5 日由 504 增至 **719（+215）**。

## 计权提交状态 · 关键发现（日更 vs 周更完全分层）

`GET /competitions/spc/submissions` 全量分页取回 **273 条**（`Active` 137 / `Unstable Output` 120 / `Failed` 16）；`OPTIONS` 仍为 **43 个模型**。计权的 **50 个 ID 与 12 月 5 日完全一致**，权重均为 `1.00`，样例持有期 `>= 60` 日仍为 0 条。

较 12 月 5 日（计权 50 条 `0 Active / 45 Unstable / 5 Failed`），今日状态已显著恢复为 **`31 Active / 18 Unstable Output / 1 Failed`**，且呈现出 **100% 按更新频率分层**：

| 更新频率 | 计权数 | `Active` | `Unstable Output` | `Failed` | 说明 |
| --- | ---: | ---: | ---: | ---: | --- |
| `daily`（日更） | 31 | **31** | 0 | 0 | **全部恢复稳定**，含 12/05 曾 `Failed` 的 AM501 `DNx5ggy`、AM301 `BlpRQ7B`、AM407 `BLVXjL4`、AM507 `BKl838D` |
| `weekly`（周更） | 19 | **0** | **18** | **1** | **全部仍未恢复**，唯一仍 `Failed` 的是 AM504 `DG13xQy`（`us.deepseek.r1-v1:0`） |

### 按模型家族分布（50 条计权）

| `modelFamily` | 总计 | `Active` | `Unstable Output` | `Failed` |
| --- | ---: | ---: | ---: | ---: |
| `deepseek.v3.2` | 16 | 9 | 7 | 0 |
| `us.anthropic.claude-fable-5` | 10 | 5 | 5 | 0 |
| `us.anthropic.claude-opus-4-8` | 8 | 6 | 2 | 0 |
| `gemini-3.8-flash` | 5 | 4 | 1 | 0 |
| `us.anthropic.claude-sonnet-5` | 3 | 1 | 2 | 0 |
| `zai.glm-5` | 3 | 2 | 1 | 0 |
| `moonshotai.kimi-k2.5` | 2 | 2 | 0 | 0 |
| `qwen.qwen3-235b-a22b-2507-v1:0` | 2 | 2 | 0 | 0 |
| `us.deepseek.r1-v1:0` | 1 | 0 | 0 | **1** |

### 唯一 `Failed` 与 18 条 `Unstable Output` 清单（全为 `weekly`）

- **`Failed`（1 条）**：`DG13xQy`（`AM504 CHN Cash-Backed Value Convergence`，`us.deepseek.r1-v1:0`，`weekly`）
- **`Unstable Output`（18 条，全为 `weekly`）**：
  - USA：`yvwzwQB` (AM101)、`yEOaO9D` (AM104)、`ynxz9aD` (AM109)、`DNxj07y` (AM110)、`Blpzd8B` (AM111)
  - Europe：`D9Z6Y14` (AM204)、`4bGWnry` (AM205)、`yW1XMND` (AM206)、`yQZlMXB` (AM208)
  - Global：`DrpzYmy` (AM304)、`4ZPl6ZB` (AM305)、`yajP6wB` (AM306)、`ywKJPQy` (AM310)
  - GBR：`ypY1ZvB` (AM401)、`yEOa19D` (AM405)、`B3Q6wg4` (AM408)
  - Asia：`y856b7B` (AM502)、`ynxOQaD` (AM508)

> 50 条计权提交的单条权重历史（`GET /competitions/spc/submissions/{id}`）已全量留档至 `weighted_weight_histories.json`，各条均含 `2026-12-03/04/07/08/09`（`DG13xQy` 含至 `2026-12-10`）的 `weight=1.0` 记录。

## 后续建议与一键复查命令

1. **首要观察/候选修复**：唯一仍 `Failed` 的 `DG13xQy`（AM504，`us.deepseek.r1-v1:0`，`weekly`），若下一次周更周期后仍为 `Failed`，可优先切换为 `daily` + 稳态模型（如 `deepseek.v3.2` / `us.anthropic.claude-opus-4-8`）。
2. **周更批量观察**：其余 18 条 `weekly` 均为 `Unstable Output` 而 31 条 `daily` 全部 `Active`，建议先观察下一次周更触发后是否集体转 `Active`；若长期停留在 `Unstable Output`，可分批将高频价值策略改为 `daily`（按安全替换顺序：`50→49` → `weight=0.00` 试跑确认 `Active` → 先旧归零再新激活）。
3. **后续一键全量 API 快照命令**（新增脚本 [snapshot_spc.py](../../../legacy_core/pipelines/spc/snapshot_spc.py)）：

```powershell
python legacy_core/pipelines/spc/snapshot_spc.py --board 202612 --log data/spc_logs/<YYYYMMDD>_check --prev docs/spc/snapshots/20261209/spc_summary_20261209.json --export-docs docs/spc/snapshots/<YYYYMMDD>
```

## 本次本地与入库 API 留档清单

- 入库轻量快照（`docs/spc/snapshots/20261209/`）：[spc_summary_20261209.json](../snapshots/20261209/spc_summary_20261209.json)、[board_202612_top20.json](../snapshots/20261209/board_202612_top20.json)、[board_options.json](../snapshots/20261209/board_options.json)、[model_catalog.json](../snapshots/20261209/model_catalog.json)
- 本地全量原始快照（`data/spc_logs/20261209_check/`，已被 `.gitignore` 过滤）：`board_202612_full.json`、`snapshot_20261209_135614.json`、`weighted_weight_histories.json`、`options.json`、`agreement.json`、`user_competitions.json`
- 上一次巡检：[spc_update_20261205.md](spc_update_20261205.md)
