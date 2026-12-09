# Route ⑦ Handoff · `agy_autopilot_continuous_20261209_001003` (Gen 01 → Gen 02)

> 生成时间：`2026-12-09 08:25 CST` | 路线：`agy_os_autopilot_v1`（仅限 `agy.exe` CLI，仅筛 RA/ATOM，绝不碰 PPA，零自动 `/submit`）

## 1. 当前目标（Goal）
- **主方向**：先筛 EUR 存量普通 Useful 与合规两类混合（<=2 类数据）拿 1 条可交保底，再补单集 ATOM 与活跃 `GLB/TOPDIV3000`（2×–3× 主题，至 2027-01-04 13:00 CST）库存，以正式终检结果滚存 3 条来自不同信号簇的候选（TVR <= 18%、Margin >= 10bp、PC < 0.65 择优，**双2 `Sh>2 & Fit>2` 置顶高亮**）。
- **周期任务**：36h 强制模板总结轮动已于本代完成并落盘 `data/agy_os_autopilot/cadence_state.json`（下次触发约 `2026-12-10 20:23 CST`）。

## 2. 本代已完成与实测数据（Completed & Evidence）
1. **广州 Job-OS 诊断与恢复**：发现广州自 `00:11 CST` 处于 `PAUSED`（`daily_used=2,162/4,800`，剩 `2,638` 额度，0 在途，0 其他进程）。先借排空窗完成独占 PC 核验，再同步模板、入队并 `resume-all` 恢复运行（`max_slots=4, mix=on, batch=8, GLB=4`）。
2. **模板盲筛总结、六区物理升级与双环轮动**（见 `docs/整理与研究/records/rules/TEMPLATE_AUDIT_AND_REGION_REFRESH_20261209.md`）：
   - 刷新后 39.4h 盲筛冠军：`REG-GLB-03` **21.5%**（14/65）、`SPC-IMP-06` **15.5%**（13/84，GLB 19.0%）、`REG-ASI-03` **14.3%**（3/21）、`R1-671ffc575acd` **13.3%**（12/90）、`SPC-IMP-08` **8.0%**（7/88）。
   - 更新 `wq_research_v2/src/wq_research_v2/region_template_adapter.py`：`GLB front_good` → `REG-GLB-03/SPC-IMP-06/SPC-IMP-08/REG-GLB-05`；`ASI front_good` → `REG-ASI-03/02`。
   - 更新 `route1_dual_ring.py`、`wq_research_v2/config/route1_dual_ring_state.json`、路线 ⑦ 副本及广州 `/root/worldquont/data/job_os/route1_dual_ring_state.json`（备份 `.bak_20261209`）：满 100 样本的 `R1-unv-tsr66-m5-ci`（3.5%, 282）、`R1-unv-gscale-dec10-ci`（2.5%, 277）、`R1-unv-avdiff252-sub`（2.4%, 334）晋升 `GOOD_RING`（22→25）；新增 6 个低滞后模板 `R1-rot261209-*`（`UNV` 46→49）；游标推进 `(0,0)→(8,8)`；黑榜维持 26 个，`SPC-IMP-03`(0/67)/`SPC-NEW-GLB-01`(0/66) 列观察尾榜。
3. **独占串行 PC 核验（`max_slots=1`，零 `/check`）与双2 ATOM 挖掘**：
   - `WjYxmdNP`（EUR `earnings+model`，FULL 0-FAIL `Sh=1.61/Fit=1.04/TO=11.26%/Mgn=9.31bp/Lad=2.23`，`SC=0.546`）：实盘 **`PC=0.7303`**，`ge070=2, ge080=0` → `PC_RESCUE_NEAR_SPARSE`。
   - `USA/model31` 存量 ATOM 全数拥挤止损（`INEFF-58`）：`omP5EWYl` PC `0.9318`、`2rGzjlNJ` PC `0.9875`、`MPgR3wQ6` PC `0.8488`（`ge070=53`）。
   - **GLB 双2 ATOM 发现（`EFF-57`）**：`GLB/TOPDIV3000` 单集 `dl_riskfree_returns` 盲筛 `29/52 (55.8%) >=1.25`，`MPd56P66`（`-2.12/-2.07, TO 12.3%, 19.3bp`）、`MPd5d0vo`（`-2.13/-2.04`）、`qMOm5aj2`（`-2.03/-1.85, 22.2bp`）原生负夏普此前 `FULL=0`，已加 `reverse(...)` 并配低拥挤 `probability_label0_3quantile_60day_ohlcv_img_2`（`cov=98.4%, ac=86`）入队。
4. **已入队 3 组 `priority=1` Stage 3–4 FULL（20 条，全 `maxTrade='ON'`，Gold-81 校验通过）**：
   - `S3-EUR-PC-RESCUE-20261209`（8 FULL，`RUNNING`）：`-001/-002` 前 4 条已完工（`YP8NlXvo` 1.36/0.82、`j2onVNjE` 1.23/0.71、`A1enLqlY` 1.20/0.75、`XgVkNwj1` 0.98/0.39），`-003/-004`（`N1L5v29p` `tail25/sp1.5`、`O06dK7Np`/`88GMlPol` `COUNTRY`）在途；
   - `S3-GLB-DLRFR-D2-20261209`（8 FULL，`PENDING` `priority=1`）：`dl_riskfree_returns` `reverse(...)` 单集 ATOM 双2 验证；
   - `S3-USA-TVR-20261209`（4 FULL，`RUNNING`）：`RR9k993b` 单轴降换手（`-001` `d=5` 已完工 `RR9N50Mg` 1.48/0.63/TO 27.1%，`-002/-003/-004` `d=10/20/tvr12` 在途）。
5. **归档与回归验收**：`EFF-57`/`INEFF-58` 已入 `docs/agents/OPTIMIZATION_LEDGER.json`，战报已追加 `docs/agy_os_autopilot/agy_os_autopilot_log.md`；`check_env.py` 全绿，`pytest wq_research_v2/tests` **287 passed**。

## 3. 论坛/历史经验关键结论（Lessons & Constraints）
- **红线**：D1-Only；禁 `+`/`*`/`trade_when`；`lambda_max<=1`；外槽 `<=4`（`GLB<=3`）、内批 `4/6/8`；最多 2 类数据；零 `/submit`；不碰 PPA；PC、回测、`/check` 严格互斥，提交/集中 `/check` 仅限 `20:00–12:45 CST`。
- **关键教训**：
  1. `WjYxmdNP` 在 `maxTrade='ON'` + `ts_target_tvr_decay(0.12)` 下实证过阻尼（TO 压至 6.0–6.4%，Sh 从 1.61 跌至 0.98–1.36，印证 `INEFF-54/55`），后续 EUR/TOP1200 在 `maxTrade='ON'` 下严禁叠加 `tvr=0.12` 降换手，改用 `decay=0` 单层非线性或 `sector`/`COUNTRY`；
  2. `USA/model31` 实盘 PC 已飙升至 `0.85–0.99`，永久止损不再优化；
  3. 筛选 RA 必须同时核硬指标数值（`Sh>=1.58, Fit>=1.0, 2Y/Lad>=1.58`）与 `FAIL+WARNING`，严防 PPA 形态伪 `0-FAIL`（`INEFF-57`）；
  4. `GLB/TOPDIV3000` 概率标签字段（`probability_label0_*`）原生负夏普，盲筛晋级须兼顾 `ABS(Sharpe)` 并合理翻转 `reverse(...)`；
  5. `dsh-crew` MCP 在无头 CLI 下权限被拒，直接用只读脚本本地/SSH 审计即可，切勿尝试绕过。

## 4. 未完成项与 Job-OS 队列状态（Open Items）
- **队列健康**：总余量 `38,317` 条（`7.98` 天，远高于 3 天补队线），`GLB/TOPDIV3000` `18,476` 条（`~3.85` 天），当日剩余可用额度 `2,638`（13:00 CST 纽约换日）。
- **待验收在途 `priority=1` FULL（15 条未完工）**：
  - `S3-EUR-PC-RESCUE-20261209-003/004`（4 条 EUR `risk70+earn` / `risk70+news59`）；
  - `S3-GLB-DLRFR-D2-20261209-001/002/003`（8 条 GLB `dl_riskfree_returns` 单集 ATOM 双2 冲刺）；
  - `S3-USA-TVR-20261209-002/003/004`（3 条 USA `RR9k993b` `d=10/20/tvr12`）。
- **待办**：广州 `jobos_dynbatch_20261208` 已同步新 `route1_dual_ring_state.json`，本地 `region_template_adapter.py` 改动暂仅在本地仓库（若下轮大批量补队前可择机评估是否发新 release）。

## 5. 下一代精确第一步（Exact Next Step）
1. 只读查询广州 SQLite 验收上述 3 组 `priority=1` 作业全部 20 条 FULL 终态（重点看 `S3-GLB-DLRFR-D2-20261209` 的 `Sh/Fit/TO/Mgn/GLB_EMEA/AMER/APAC` 是否跑出**双2 0-FAIL 单集 ATOM**，以及 `S3-EUR-PC-RESCUE-003/004`、`S3-USA-TVR-002..004` 是否过 RA 线）。
2. 若出现真正 RA 0-FAIL（严格核对 `FAIL+WARNING` 及硬指标数值，防 PPA 伪 0-FAIL），在 `12:45 CST` 前（或晚间 `20:00 CST` 后）执行 `pause-all` 确认排空后，单槽串行（`max_slots=1`）核实本地 SC `< 0.65` + 远程 PC `< 0.70`：全过线立即按红线自动 `PATCH` `tags=['Useful']` 与别名 `SC 0.xxx PC 0.xxx`（**双2 置顶高亮**），`finally` 必执行 `resume-all` 并更新台账与日志。
3. 若 `S3-GLB-DLRFR-D2` 过 `Sh/Fit` 但卡 `GLB_EMEA`/`PC`，按单轴控制变量设计第 2 轮精修（或结合 `model307`/`fundamental44` 两类补 EMEA），严禁重复已知 `[无效]` 路径。
