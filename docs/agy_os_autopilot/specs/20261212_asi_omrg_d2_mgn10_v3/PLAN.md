# ASI 双塔 decay 对照

12 月 11 日午间交接留下 V3 精修。晚间定时任务因广州心跳过期止步。V2 作业的 16 条回测全为 `RESULTS_UNOBSERVED`，广州台账保留原指纹。本轮准备 4 条新的 `ASI/MINVOL1M/D1`、`NORMAL/S34/FULL` 常规 RA 规格。

| 已完成 FULL 母本 | 原设定与证据 | 本轮变体 |
| --- | --- | --- |
| `omRgx305` | `decay=3`、`truncation=0.08`、COUNTRY，Sharpe 2.88、Fitness 1.77、换手 10.88%、Margin 8.70bp、原始 checks 0 FAIL | `decay=2/4`，分别测试略微放松和加强平滑对收益、换手与 Margin 的影响 |
| `pwxKzQWb` | `decay=0`、`truncation=0.06`、COUNTRY，Sharpe 3.11、Fitness 2.12、换手 10.72%、Margin 10.80bp，Robust Sharpe/Returns 两项 FAIL | `decay=2/4`，核对能否保留双2和 Margin 并改善 Robust |

两组复用实盘完整表达式和设置，只改变 `decay`。两母本均用 `fundamental44` 的 `fnd44_factor_benford` 和 `imbalance5` 的 `imb5_score`，首个字段覆盖率为 0.8750，第二个为 0.8698，`dateCoverage` 均为 0.9507。两组同源，结果按各自母本对拍。4 条表达式均符合平台 PPA-first 短式形态，按 RA 指标与正式门槛核验。

12 月 12 日晚，广州部署版 `_validate_normal_spec` 以每批上限 4 验过整份规格，`validated_categories` 用实盘 `metadata/ASI.json` 确认 4/4 为 `fundamental+imbalance`。两个母本的表达式与完整设置重算后匹配台账两种指纹。4 个新指纹彼此不同，对 V2 的 16 个指纹及广州 `sim_tasks` 全状态精确和规范化查重均零匹配，目标 `managed_jobs` 作业 ID 和批次前缀亦未登记。

| 变体 | 精确 payload fingerprint |
| --- | --- |
| `OMRG_V3_D2` | `813939bcece987db92c39e078193925066b536a5fd243c87b165c0c36e13d34b` |
| `OMRG_V3_D4` | `0b74a73fb9a93e3c6a5d7eec72d7b5eb301bd762518a6ae534003cdfe36b091f` |
| `PWX_V3_D2` | `44fa9780db0cfadcebef4a296dd68ab95311ab677e2d01dc66a063d94c840ee8` |
| `PWX_V3_D4` | `2e07f7b8af047a71a812eb9e190d8b23faaccc4b5bd312e2403a09c04152884a` |

20:59:42 CST，广州 JobOS 接收 `S3-ASI-OMRG-D2-MGN10-V3-20261212`，单批 4 条，`priority=1`、`NEXT_BATCH`。入队前复核广州服务正常、近 30 分钟 32 次回测发单受理且 429 为 0，远端规格 SHA256 为 `1980e63152ee76ba59692ece9c236d8f6993fea41afbb22555c6b1cc77624c7e`，与本地一致。台账读回 `PENDING`，尚无回测明细，等待当前 GLB 独占波次收口。[CLI 入队回执](receipt.json)
