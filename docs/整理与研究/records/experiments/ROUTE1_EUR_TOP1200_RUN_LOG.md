# 路线①（`baseline_v1` · `EUR/TOP1200/D1`）未点亮类别点亮与 5:5 多模板轮动运行日志

## 2026-12-02 09:24–09:45 · 正式切换回路线① + 盘点 8 个 0-OS 空白类别 + 上线 1,008 条 `Alphas=0` 豁免与 3,000 条常规 5:5 多模板轮动队列

### 1. 遵循用户新指令与 OS 缓存同步
- **OS 缓存同步**：已同步 `data/sc_cache_v2/os_pnl_cache.db` 至 **103/103**（纳入用户已提交的 `wpNNaEN1`）。
- **明确纪律固化至 `goal/run_config.json`（`default_track_id = "baseline_v1"`）**：
  1. 停止对用户已提交类别（`other [5 OS] / fundamental [14 OS] / pv [11 OS] / model [2 OS] / analyst [1 OS] / risk [1 OS]`）重复挖掘与反复优化；
  2. 若候选因子 PC 无法降低即果断止损，不再多轮死磕 PC；
  3. 专心在 **`EUR/TOP1200/D1`** 点亮 **8 个 `0 OS` 空白类别**：`news (1.4×)`、`sentiment (1.4×)`、`socialmedia (1.2×)`、`earnings (1.2×)`、`macro (1.2×)`、`institutions (1.1×)`、`insiders (1.1×)`、`imbalance (1.0×)`；
  4. 在 **`2026-12-06`** 免额截止前，充分优先用 **`Alphas=0` 豁免字段（`UNUSED_ALPHA0`）** 多模板轮动验证，并做好 5:5 轮动与归因记录。

### 2. 代码升级与测试验证
- 升级 `wq_research_v2/src/wq_research_v2/daemon_ra_runner.py`（本地与广州 SHA-256 均为 `fe0ddc835e6fc2eed26697d3de14836d2c4f5bcf3a97a2ecdf0945bff6123b6f`）：
  - 新增 `load_alpha0_spec()` 与 `--alpha0-spec-dir`：支持独立加载经严格纯度校验（`field_alpha_counts` 全为 `0`、`delay == 1`）的 `UNUSED_ALPHA0` 外部多模板清单，在常规额度跑满后自动切入 Phase-2 免费运行，并在 **13:00 CST 纽约换日**时自动中断免额并切回 `NORMAL_ONLY`。
  - 新增 `--external-only`：严格隔离历史内建队列，确保路线①绝不混入旧 `TOP2500 / model / other / USA / ASI` 活动。
- 单测验收：`pytest wq_research_v2/tests/test_daemon_ra_runner.py wq_research_v2/tests/test_static_imports.py` **15/15 PASS**。

### 3. 双队列发布（`route1_eur_top1200_20261202.zip`，SHA-256 `2b34e89ac10694a765af305baf8407d9befbccf2d178e9f75147fc1e154d231a`）
- **立即开跑的 `Alphas=0` 免费豁免队列（`alpha0_inbox/`）**：**126 批 = 1,008 条 `UNUSED_ALPHA0 QUICK`**（18 个实盘核验 `alphaCount == 0` 真实经济字段，覆盖 `news` [`news20/17/23/7`]、`sentiment` [`sentiment21/other553`]、`socialmedia` [`socialmedia15`]，配 `SUBINDUSTRY / COUNTRY / REVERSION_AND_MOMENTUM` 三中性化 + `R1PA/R1PB/R1PC` 12 模板严格 4+4 轮动，0 消耗常规额度）。
- **13:00 CST 纽约换日自动接棒的常规队列（`normal_inbox/`）**：**375 批 = 3,000 条 `NORMAL QUICK`**（超 1.5 倍冗余，覆盖 `news / sentiment / insiders / institutions / socialmedia / macro / imbalance` 7 个未点亮类别，每模板预计累计 ≥250 条去重样本，严格 4+4 轮动）。
- **定时守护已切换**：已停止旧路线⑥服务与定时任务，启动 **`worldquant-route1-eur.service`**（`--region EUR --slots 3 --external-only --alpha0-switch-threshold 4110 --daily-target 4200 --loop`, `MemoryMax=512M`, `RuntimeMaxSec=14400`），并挂载新版每 3 小时守护定时任务（`task-669`，`0 */3 * * *`）。
- **上线实盘验真回执（09:44:09–09:44:15 CST）**：
  - 进程状态：`worldquant-route1-eur.service` `active (running)`，`MainPID=3819612`，内存 `68.6 MiB / 512 MiB`；已加载 `alpha0_inbox` **126 批（1,008 条）** 与 `normal_inbox` **375 批（3,000 条）**；
  - 实时发单与豁免确权：成功进入 `Phase-2 ALPHA0_EXEMPT_ONLY`，3 槽并发发出 `RA-R1-A0-20261202-000/001/002-R1PA-SUB-NEWS20`（24 条 `UNUSED_ALPHA0`），连续 3 条 **`HTTP 201`**，平台额度头返回 **`5,000 / 5,000`（实证 0 扣减免额豁免生效！）**。
- **09:50 CST 首轮定时巡检核验（`task-669` iter-1）**：
  - 首批 5 批 `NEWS20`（40 条 `UNUSED_ALPHA0 QUICK`）已全部零异常完成（`done=40, unobs=0, 0×429`, `maxSh=0.47`，`R1-4481f708df40 / R1-00755cf191e1 / R1-ac2aaf89c616 / R1-cf85c9c0a40e` 各完成 10 条 5:5 对照）；`news17`（16 条）与 `news23`（8 条）已在途，近 6 次 `/simulations` 均返回 `HTTP 201` 且 `remaining=5,000/5,000`；
  - 本地独立全量合规核验（注：DSH `dsh_run_worker` 本次 3 分钟超时，已由本地脚本全量复核替代）：`alpha0_inbox` 126 批（`504 GOOD + 504 UNVERIFIED`）与 `normal_inbox` 375 批（`1,500 GOOD + 1,500 UNVERIFIED`）全部满足 `EUR/TOP1200/D1`、0 禁用算子、0 已提交类别与精确 5:5 配额。
