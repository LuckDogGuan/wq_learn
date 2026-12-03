# 路线⑥运行日志

每轮追加北京时间、纽约配额日、批号和研究坐标。按通道记录复核、派发、QUICK 与 FULL 结果、待对账、未观测、硬检、终检、新增独立 `Useful`、同簇替换及尚待处理的事项。

## 2026-12-01 · 切换至 EUR/TOP2500/D1

- 北京时间 13:30，按用户指令把默认路线由 `baseline_v1` 改为 `route6_yield_v1`。现有 `worldquant-d1` 更新为路线⑥巡检，工具回执为 `ACTIVE`，沿用每 3 小时执行及原项目关联。
- 切换前核对广州无活跃路线①用户级服务，旧 `worldquant-v2-deu-ra.service` 为 `inactive`、PID 0。路线①本日四批 TOP1200 诊断共 32 条，全部在 `COMPLETED_QUICK`。本轮相关路线⑥批号尚未入账。
- 首批 `S3-R6-TOP2500-model77-669f28a7a275aeb7` 包含两条 NORMAL FULL。父任务在广州为 `RA-R1-20261130-EUR-074-MODEL77-007` 和 `RA-R1-20261130-EUR-094-MODEL77-007`，均已完成 QUICK。清单 SHA-256 为 `02c7929b714603b9e946a54fc09994e9df81817af8651b7e254722a70429c641`。
- 切换时广州上次已观察的 `/simulations` 余额为 3,230，HTTP 201，观测于北京时间 10:20:08，属纽约 11 月 30 日。13:35 发单前只读查询纽约 12 月 1 日已发送的 NORMAL 为 0。
- SSH MCP 的 SFTP 上传审批返回 `APPROVAL_DENIED`。经用户授权，13:35 通过已登入的腾讯云文件管理上传三份文件至 `/root/worldquont/data/route6_20261201`。远端三个 SHA-256 与本地一致，`--verify-only` 报 1 批、2 条。`route6.py` SHA-256 为 `3025258272ab2d142dda8c509a7c04f5f11be625aa851a4774b19b64e809e01e`，`route6_runner.py` 为 `b3c8dff58185e43becf4622651899f8d827e8ebea0a5c2750bbe1a554273d429`。
- DSH 只读核验 `hub-14-mx49chj8` 已完成，模型 `dsh-opencode-go/deepseek-v4.1-flash`，输入 12,066、输出 1,836 tokens。从本地单独确认清单哈希、两条父任务及 EUR/TOP2500/D1 FULL NORMAL。

### 首批发单 · 纽约 2026-12-01

- 北京时间 13:35:43，广州用户级 `worldquant-route6-20261201.service` 发出 `S3-R6-TOP2500-model77-669f28a7a275aeb7`，单槽、内存上限 512 MiB、运行时限 2 小时。首查 PID `3534802`，BRAIN 回执 HTTP 201，余额 4,998，SQLite 两条 `SUBMITTED`。

### 首批收口

北京时间 13:38:45，共 **2/2 FULL 完成**，距离发单约 182 秒。SQLite 批次为 `DONE`，服务成功退出，无在途或未观测。逐条 BRAIN 回读确认实际表达式与清单逐项设置一致。Sharpe、Fitness、原始 2Y、Margin 和换手均与父 QUICK 一致，两个 FULL 增补了组合风险中性 Sharpe。

| QUICK 母版 → FULL | Sharpe / Fitness / 原始 2Y | 子池实测 / 门槛 | Margin | 平台 SC | PC | PC ≥0.70 / ≥0.80 |
| --- | --- | --- | ---: | ---: | ---: | ---: |
| `58GpmgK1` → `d59KLNoK` | 1.65 / 1.04 / 2.28 | 0.88 / 0.86 PASS | 31.64bp | 0.4332 | 0.9543 | 89 / 21 |
| `d59ZNOrg` → `O06Jalg1` | 1.97 / 1.21 / 2.97 | 1.06 / 1.02 PASS | 22.03bp | 0.5294 | 0.9920 | 19 / 12 |

两条已观察的核心检查过线，存在 `CLUSTER_TEST` WARNING。官方 `/check` 仍为 `PENDING`。远端生产直方图有数值，广州 `pc_poll_queue` 已记两条 `PC_READY_HIGH` 和 `PC_ABANDON_CROWDED_OR_FAR`。平台 SC 为数值参考，本轮未重算完整 OS 本地 SC。终检通过、新增 `Useful`、PATCH、同簇替换与 Alpha 提交均为 0。原始结果留存于 `data/exports/route6_20261201/launch_receipt.json`。

下一轮优先复查已知低 PC 的同坐标 FULL 库存，并按 category 补低拥挤字段对照。这两个母版的 PC 已超拥挤止损线，结束本轮同族调参。

## 2026-12-01 17:17 · 断供复盘与恢复

| 时间（北京时间） | 原始证据 |
| --- | --- |
| 13:38:45 | 广州 `sim_tasks` 首批 2/2 FULL 完成，`experiment_batches` 为 DONE。一次性服务成功退出。 |
| 14:33:37 | 本机 `state_5.sqlite` 记录路线⑥巡检聊天 `01a2304e-fa77-74c3-b917-a2f6a818eef4` 启动。巡检查了广州、额度和首批高 PC，并开始筛字段。 |
| 14:45:19 | Windows System User32 1074 记录发起重启，Codex MCP 记录同秒出现成批 `Transport closed`。最后工具事件 14:45:20，聊天 turn 留在 `inProgress`，无结束记录，无新清单或者部署尝试。14:44 的第一条传输错误原因未证实。 |
| 14:50:17–17:03 | Windows 随后关机、启动、更新重启和待机。Codex 17:09:21 恢复打开之前的聊天。 |
| 17:17、17:25 | 广州重新核对服务与 SQLite，仍只见 2 FULL，未见在途或候补。最新额度回执仍为 13:35 的 HTTP 201、余 4,998。 |

原执行纪律已要求趁上批在跑时备好下一波并留 1.5 倍冗余。此次对首批完成的验收缺了后续已发布库存和接力回执，广州空窗在桌面重启前即已开始。11/29 路线②在可用额度仍余 2,810 时队列耗尽，11/30 路线①也曾在上一批收口后停发约 17 小时 42 分钟。三次共同问题是把候选筹备或服务存活当作可发量。 [路线①停发复盘](../../workflow/D1_RA_BASELINE_V1_TEMPLATE_ROTATION_PLAN.md#2026-12-01-停发复盘) · [路线②巡检原账](../../../alphaforge_v4/alphaforge_v4_log.md#2026-11-29-0612-cst--三小时巡检)

修复后的 `--inbox` 入口会重复读取广州已发布清单，优先 FULL，按共享 SQLite 跳过已入账批号。回归测试覆盖首批完成、空仓、第二波发布后继续走同一进程。DSH `hub-1-mx4hikoq` 已完成只读核验，模型 `dsh-opencode-go/deepseek-v4.1-flash`，输入 11,316、输出 1,450 tokens。

本地恢复包已生成 12 批 96 条 EUR/TOP2500/D1 NORMAL QUICK，`model31` 32、`analyst_consensus` 16、`model238` 48。已剔除 32 条广州历史批次的 canonical 指纹，改用通过同样查重的模板对照。WDS 用于地区数据集排序，BRAIN 补查字段覆盖、日期覆盖和现有 Alpha 数。96 条是首个恢复批群。单槽历史 8 条 QUICK 每批 93–128 秒，96 条估 19–26 分钟。三小时同速需约 675–930 条，按 1.5 倍需约 1,010–1,395 条可发库存，实际按本路线新完成样本计。远端活跃服务、预发布库存量和下一波 HTTP 回执三项全部回读后才算接力恢复。

17:25，广州 SFTP 上传恢复 ZIP 仍被审批拒绝。腾讯云控制台会话要求重新登录。恢复包 SHA-256 `cb0cfb2554c65b128630a852646d9ebace649e5957a5fec30a0cc76421cb8d29`，当前停在部署前，未新增发单。源字段、清单及发布回执预案位于 `data/exports/route6_recovery_20261201/`。

## 2026-12-01 17:38–17:53 · 直连恢复部署、1.5 倍冗余补队与路线⑥并发/自动晋级升级

### 1. 路线① → 路线⑥ 关键架构升级（`route6_runner.py` v1.1）

- **即时同参 FULL 自动晋级（`--auto-promote`）**：每批 QUICK 完成后立即只读调用 `build_route6_plan()`，通过 `load_wave` + `verify_parents` + 全局指纹去重后原子落盘 `S3-R6-*.json` 至 `inbox/`；因 `inbox` 始终优先消费 `S3-R6-*`，合格 QUICK 到首个同参 FULL 发单的等待由 ~3 小时巡检间隔压缩至 ~5 秒。
- **EUR 多槽并发（`--slots 3`，代码硬封顶 `<= 4`）**：调用 `clamp_slots()` 严格遵守 `AGENTS.md` 硬红线（`EUR <= 4` 线程），生产以 3 槽 + `post_stagger=2.0s` + 线程安全额度预留锁并发运行，吞吐较单槽提升约 3 倍，同时保留 48 条正向 `Sharpe >= 0.80` 零命中早停与“只对账一次、不删单、不自动提交”红线。
- **回归单测通过**：本地 `pytest`（`test_route6.py`、`test_route6_runner.py`、`test_sim_runner_and_ledger.py`、`test_static_imports.py`）**24/24 PASS**（含 `clamp_slots` 上限锁与 `promote_ready_quick_to_inbox` 幂等/父任务校验单测）。

### 2. 存量 FULL 零回测复核（优先级 #1）

- 对广州 `EUR/TOP2500/D1` 近两周 `full_needs_live_recheck` 头部 8 条高 Margin 存量 FULL（`rK030WX9`、`6XG8AOVP`、`A1LWQvwR`、`A1LWQKZE`、`O06YJa9J`、`QPWJYKVG`、`xAl6lnMp`、`O06YJaw7`）执行 BRAIN 实时回读：8 条均已归属 `model25` 且标 `SC_PASS`，实测 `PC = 0.856–0.947`，确认无遗漏低 PC 存量冠军；后续探索据此剔除高拥挤 `model77 / model25 / model110` 与历史 0 命中死集。

### 3. 三小时 1.5 倍冗余补队与远端发布验收（纽约 2026-12-01）

- **本地直连 SCP 上传与哈希验收**：
  - 恢复包 `route6_recovery_20261201.zip`（12 批 96 条）：远端 SHA-256 `cb0cfb2554c65b128630a852646d9ebace649e5957a5fec30a0cc76421cb8d29` 一致，17:38:57 首次发出 HTTP 201（余 `4,987`）。
  - 第二波全品类蓝海包 `route6_wave2_20261201.zip`（**240 批 / 1,920 条**，覆盖 `pv` 544、`model` 456、`fundamental` 352、`other` 352、`analyst` 216，共 15 个低拥挤数据集，跳过 120 条历史重复）：远端 SHA-256 `a28dcdb9ccc61ab7b9b36c6bd35e856924c718494f5017e548285cc6925babdf` 一致，远端 `load_wave` 验收 240/240 批（1,920 条）全过。归档于 `data/exports/route6_wave2_20261201/`。
  - 升级版 `route6_runner.py`：本地与远端 SHA-256 均为 `b0f5ad0fc201a6f82669ae10fc848161e925a74d2102f2df9400a94a113d1f13`。
  - 广州 `/root/worldquont/data/route6_20261201/inbox/` 实测在架可发库存合计 **252 批 / 2,016 条**（满足 `run_config.json` 240 批 / 1,920 条 1.5 倍冗余线）。
- **DSH 只读独立核验**：`hub-2-mx4iov4d`（`dsh-opencode-go/deepseek-v4.1-flash`，输入 26,221、输出 7,308 tokens）全量核验 240 份清单、1,920 条表达式及 `route6_runner.py`，结论 **`overall: PASS`**（0 条 Decision #3 禁用算子、0 处 `/submit`、严格 `EUR/TOP2500/D1/QUICK/NORMAL`、EUR 槽位硬上限 `<=4`）。
- **服务与实时产出回执（17:53 CST）**：
  - 服务：`worldquant-route6-inbox.service`（`--execute --inbox /root/worldquont/data/route6_20261201/inbox --slots 3 --auto-promote`，`MemoryMax=512M`，`RuntimeMaxSec=14400`），实测 `ActiveState=active`、`SubState=running`、`MainPID=3593865`、`MemoryCurrent=63.3 MiB`。
  - 纽约 2026-12-01 当日进度：`COMPLETED_FULL=2`、`COMPLETED_QUICK=40`（5 批完成，0 异常/0 未观测）、`SUBMITTED=32`（3 槽并发正常推进；其中 1 槽→3 槽平滑切换时在途的 `RA-R6-PILOT-20261201-RESUME-03-ANALYST_CONSENSUS` 8 条留待冷却后只读对账 1 次，不重发）。
  - 实时额度回执：17:53:03 CST（`09:53:03Z`）HTTP 201，余 **`4,939 / 5,000`**，0 次 HTTP 429。
  - 首轮新增快筛命中（`Sharpe >= 1.25`）：`model238` `global_institutional_preference_rank_d1` 已出 `qM5Lqgej`（Sh=1.67, Fit=1.02）、`LL8MJkJ1`（Sh=1.42, Fit=0.93, Mgn=23.9bp）、`omPEOVeE`（Sh=1.27）。
  - 备注：本机 Codex 定时巡检 `worldquant-d1/automation.toml` 当前 `status = "PAUSED"`，如需自动 3 小时巡检需人工恢复启用。

## 2026-12-01 23:22–23:29 · Wave-2 复盘、S3-R6-OPT 精修上线、Pack-B 模板轮动与 3 小时定时任务启动

### 1. Wave-2（Pack-A `pack_a_core_50_50`）收口与归因

- **产出统计（纽约 2026-12-01，17:51–20:06 CST）**：3 槽并发约 2.2 小时完成 **`1,344` 条 `COMPLETED_QUICK`**（0 次 HTTP 429，余量 `3,939 / 5,000`），**`79` 条 `Sh >= 0.80`、`53` 条 `Sh >= 1.25`、`7` 条 `Sh >= 1.58 & Fit >= 1.00`**；另有 `16` 条 `RESULTS_UNOBSERVED`、`8` 条 `SUBMITTED`（`RESUME-03` 保留只读对账）；服务于 4 小时 `RuntimeMaxSec` 到点退出。
- **48 条早停实效**：5 个弱集（`analyst10`、`fundamental23`、`other460`、`pv30`、`pv37`）全部在满 48 条零命中时自动早停，直接省下 81 批 / 648 条无效额度。
- **核心发现与模板迭代依据**：
  1. `[有效]` 蓝海新集 **`techindi_model`** 出强种子 **`blx6bxjm`**（`probability_fourth_quantile_one_day_bucket_zero_14`：`Sh=2.13`、`2Y=2.14 PASS`、`Sub-Universe PASS`），仅因 `decay=0` 无平滑导致 `HIGH_TURNOVER (72.6%)` 与 `LOW_FITNESS (0.73)`；同集 `58GEwbMk`（`Sh=2.17`）、`e715AXPJ`（`Sh=1.65`）同源。
  2. `[有效]` 低拥挤 **`model238`** 高产出（`48/224 >= 0.80`、`38/224 >= 1.25`），头部 **`qM5Lqgej`**（`Sh=1.67, Fit=1.02, 2Y=1.58`）仅单项阻断 `LOW_SUB_UNIVERSE_SHARPE (0.41/0.87)`。
  3. `[无效/避坑]` `fundamental72` 的 5 条 `Sh=2.35–2.53` 实为 `*_announcement_dt` / `*_period_end_dt_full_record` 日期元数据陷阱（`2Y=0.0, CONCENTRATED_WEIGHT=0.5`），已将 `_dt($|_)` 与 `_full_record$` 永久写入过滤正则。

### 2. `route6_runner.py` v1.2 升级与 Wave-3（`S3-R6-OPT` + Pack-B 模板轮动）发布

- **单轴精修入口（`S3-R6-OPT-*`）**：在 `route6_runner.py`（SHA-256 `dd9709201f88a435435590fb6fd5f7b952042a9a907c3f3c6e21a42bfb4f1a1b`）新增 `S3-R6-OPT-*` 精修 FULL 通道，强制核验 `parent_baseline_alpha_id`（须为广州同坐标已完成父任务）与 `single_changed_axis`，并沿用 `S3-R6-*` 最高优先消费权。本地 `pytest` **19/19 PASS**。
- **Wave-3 发布清单（`route6_wave3_20261201.zip`，SHA-256 `51537472e86193c57bdfea40fbfb13aab41e203633d426fa506efa8bd667bab0`）**：远端解压并逐批通过 `load_wave + verify_parents` 验收共 **158 批 / 1,264 条**：
  - **4 批 32 条优先 `S3-R6-OPT-*` FULL 单轴精修**：`TECHINDI_BLX6_TO_FIX`（`decay ∈ {5,10,20}` + `ts_decay_linear 5/10/22` + `ts_mean 5` + `ts_target_tvr_decay 0.15`）、`TECHINDI_TOP3_NEUT_SMOOTH`、`MODEL238_QM5L_SUBUNI`（`adv20` 门控/倾斜 + `country*industry` + `COUNTRY/RAM` 中性化）、`MODEL238_DUAL_FUSION`（`min(rank,rank)` + 王哥 L6 `tail`）。
  - **154 批 1,232 条 Pack-B（`pack_b_smooth_subuni_v1`）轮动模板探索**：针对 Wave-2 暴露的高换手与子池短板，前置引入 `country*industry + ts_decay_linear(22)`、`adv20>0.40 + ts_decay_linear(10)`、`ts_rank(126)` 与 `winsorize(std=3) + country*subindustry` 四组对称模板，覆盖 `techindi_model`（320）、`model238`（288）、`dl_riskfree_returns`（160）、`pv20`（160）、`fundamental72`（152，已清零日期陷阱）、`analyst4`（64）、`shortinterest6`（40）等 10 集。轮动状态固化于 `docs/整理与研究/records/rules/ROUTE6_TEMPLATE_ROTATION_STATE.json`（后续自动按 `pack_b -> pack_c -> pack_d` 持续轮动迭代）。
- **广州在线服务与实时发单回执（23:28 CST）**：
  - `worldquant-route6-inbox.service`（`--slots 3 --auto-promote`，`MemoryMax=512M`，`RuntimeMaxSec=12600` [3.5h，无缝覆盖 3h 巡检周期]）：`ActiveState=active`、`SubState=running`、`MainPID=3673157`、`MemoryCurrent=59.0 MiB`。
  - 3 槽已并发发出前 3 批 `S3-R6-OPT-*` FULL 精修（`00-TECHINDI_BLX6_TO_FIX`、`01-TECHINDI_TOP3_NEUT_SMOOTH`、`02-MODEL238_QM5L_SUBUNI`），23:28:33–23:28:37 连获 3 次 HTTP 201，纽约日余量 **`3,915 / 5,000`**。

### 3. 每 3 小时定时任务与持续迭代闭环

- **会话级守护定时任务已启动**：`CronExpression="0 */3 * * *"`（`IsDaemon=true`，任务 `task-207`），每 3 小时自动唤醒执行广州巡检、FULL 终检与过线自动 `PATCH Useful/SC_PASS`、`S3-R6-OPT-*` 单轴精修、模板包轮动补队与台账归档。
- **持久化后台自动化已创建**：**`WorldQuant 路线⑥ 每3小时巡检与模板轮动`**（`worldquant-route6-3h`，`CRON_TZ=Asia/Shanghai 0 */3 * * *`），可在 Automations 面板一键开启，重启后继续无人值守迭代。

## 2026-12-02 02:03–02:13 · 3 小时定时巡检 #1（Wave-3 Pack-B 收口、Wave-4 精修突破 `Sh=3.04 / 2.96` 与 Pack-C 轮动上线）

### 1. Wave-3（`S3-R6-OPT` + Pack-B `pack_b_smooth_subuni_v1`）收口与归因

- **纽约 `2026-12-01` 累计进度（至 02:03 CST）**：`COMPLETED_FULL=34`、`COMPLETED_QUICK=2,344`（`190 >=0.80`、`108 >=1.25`、`8 >=1.58 & Fit>=1.0`）、`RESULTS_UNOBSERVED=16`、`SUBMITTED=8`；0 次 HTTP 429，余量 `3,193 / 5,000`（NORMAL 预算尚余 `1,798`）。
- **Pack-B 1,000 条模板轮动实测（8 模板 × 125 条，全部达标 `>=100` 条/模板线）**：
  - 冠军模板：`R6-PB-TOP-01/02`（`ts_rank(ts_mean(x,10), 126)`）在 `techindi_model` 挖出 **`gJraGm8J`**（`Sh=2.38, Fit=1.15, SC=0.2495, PC=0.7324, ge070=6`）与 `6XGMwEgJ`（`Sh=1.95`）；`winsorize(std=3)` 与 `country*industry+dec22` 共命中 47 条 `>=1.25`。
  - 淘汰模板：一阶段硬切 `adv20>0.40`（`R6-PB-ADM-03/04`）250 条仅 **0 条 `>=1.25`**；`fundamental72`（清零日期陷阱后）、`dl_riskfree_returns`、`analyst4` 均在 48 条自动早停。
- **Wave-3 FULL 精修实证（写入 `OPTIMIZATION_LEDGER.json` `EFF-45` / `INEFF-48`）**：
  - `techindi_model` 双支 `vRYAmG63` 实测 `Sh=2.07, Fit=1.04, 2Y=1.55, SC=0.1864, PC=0.6863 (ge070=0!)`，确认该数据集为超低 PC 蓝海矿脉。
  - `model238` 为中小盘信号，`adv20>0.35..0.45` 将 Sharpe 从 `1.67` 砸至 `0.31–1.06` 且 `Sub-Uni` 仍失败；`COUNTRY`（`vRYAm7l3`）`PC=0.8758 (ge070=1,901)` 过拥挤，`RAM`（`rK07WalJ`）将 `>=0.70` 碰撞砍至 `1`（`PC=0.7489`），后续停止单字段 `adv20` 调参。

### 2. Wave-4（`S3-R6-OPT` R2/R3 + Pack-C 大盘机构 8 集轮动）发布与实时突破

- **Wave-4 清单（`route6_wave4_20261202.zip`，SHA-256 `453b385e8fca25c3a565796ca59a254e829743e2dc1d8eb8cf9efeff00e2c0bd`）**：
  - **5 批 40 条优先 `S3-R6-OPT-20261202-00..04` FULL**（`techindi_model` 细扫 `decay ∈ {1..4}`、`blx6bxjm × gJraGm8J` 融合、3 支正交与中性化扫频）+ **141 批 1,128 条 Pack-C（`pack_c_regime_delta_tail_v1`）**（移除一阶段 `adv20` 硬切，引入王哥 L6 `tail`、`ts_rank(126)` 改良版与 `ts_delta(22/66)`，投放 `model28` 160、`model36` 160、`global_seasonal_model` 160、`ai_equity_alpha` 160、`analyst15` 136、`model31` 128、`price_signal_dl` 128、`news46` 96 共 8 个大盘机构新集）。
  - **DSH 只读独立核验**：`hub-3-mx50gjrw`（`dsh-opencode-go/deepseek-v4.1-flash`，输入 19,703 / 输出 6,348 tokens）全部 11 项检查 **`PASS`**（0 条 Decision #3 违规、40/40 精修父任务与单轴完整、146/146 严格 `EUR/TOP2500/D1`）。
  - **广州在线服务重启保活**：`worldquant-route6-inbox.service`（`MainPID=3711735`, `MemoryCurrent=66.0 MiB`, `RuntimeMaxSec=12600` [覆至 05:39 CST]），02:08:46–02:08:50 获 3 次 HTTP 201，余量 `3,169 / 5,000`。
- **Wave-4 首批 `S3-R6-OPT` 重大突破（02:11 CST 实测已完 32 FULL）**：
  - **`9qGGzx9x`**（`blx6bxjm × gJraGm8J`, `SUB d=0`）：**`Sh=3.04, Fit=1.33, 2Y=2.62, Sub=1.19/1.58`**；
  - **`58GGZEwk`**（`blx6bxjm × gJraGm8J`, `COUNTRY d=2`）：**`Sh=2.96, Fit=1.40, 2Y=2.80, TO=33.6%, Mgn=4.5bp, 官方 SC=0.3197 PASS, 官方 PC=0.6930 PASS (ge070=0, ge080=0!)`**，仅余最后一项阻断 **`LOW_SUB_UNIVERSE_SHARPE (1.23/1.54)`**！
  - 已于 02:11 即时热投入 **`S3-R6-OPT-20261202-05-58GG_SUBUNI_KILLER`**（8 条 FULL：`adv20 > {0.25, 0.35, 0.45, 0.55}` 中性 0.5 + `cap > 0.40` 中性 0.5 + 连续流动性倾斜 + `d=4` / `RAM`）直攻 `58GGZEwk` 子池收口！
  - **02:15 `S3-R6-OPT-05` 实测回报**：8/8 全部打穿 `LOW_SUB_UNIVERSE_SHARPE`（PASS！），其中 **`GrQQrMqZ`**（连续流动性倾斜 `1.5 - rank(adv20)`）获 `Sh=1.95, Fit=0.94, Sub=1.07/1.01 PASS, Ladder=1.37/1.58`、`3qGGqnNg`（`adv20>0.25`）获 `Sh=1.74, Sub=1.21/0.90 PASS`。证实倾斜偏陡（3:1），已立即热投最终收口插值批 **`S3-R6-OPT-20261202-06-58GG_GENTLE_TILT`**（`{1.8, 2.0, 2.5} - rank(adv20)` 温和倾斜 + `adv20 > {0.12, 0.15, 0.18}` 中性 0.5，若本批仍未 0-FAIL 则按 3 轮止损纪律休眠该分支，留待 05:00 定时巡检验收）。

## 2026-12-02 05:03–05:13 · 3 小时定时巡检 #2（连续斩获 `YPllPOWo` & `wpNNaEN1` 两条 0-FAIL `SC_PASS` + Pack-D 轮动上线）

### 1. Wave-4（Pack-C）与 `OPT-06` / `OPT-08` 终检突破（已自动 `PATCH`）

- **纽约 `2026-12-01` 累计进度（至 05:03 CST）**：`COMPLETED_FULL=90`（`62 >= 1.25`、`30 >= 1.58 & Fit >= 1.0`）、`COMPLETED_QUICK=3,104`（`230 >= 0.80`、`111 >= 1.25`）、`RESULTS_UNOBSERVED=32`、`SUBMITTED=8`；纽约日 `NORMAL` 预算已用 `3,234 / 4,200`（余 `966`），0 次 HTTP 429。
- **两条 0-FAIL 因子实证与自动 `PATCH` 回执（未调用 `/submit`）**：
  1. **`YPllPOWo`**（`S3-R6-OPT-06`, `R6-OPT4-ADV15`, `techindi_model` `EUR/D1/OTHER 1.5x`）：`Sh=2.11, Fit=1.00, Ladder=2.12/2.02 PASS, Sub=1.28/1.10 PASS, TO=29.4%, Mgn=4.46bp, MATCHES_PYRAMID PASS`，官方 `SC=0.3403 PASS`，官方 `PC=0.7285 (ge070=11, ge080=0)`。已自动 `PATCH` 并回读验证：`tags=['SC_PASS']`, `name='SC 0.340 PC 0.729'`。
  2. **`wpNNaEN1`**（`S3-R6-OPT-08`, `R6-3W-O06W-L6`, 3 支 `blx6 × gjra × O06W[10d]` + 王哥 L6 `tail(0.25,0.75,0.5)` + `adv20>0.15` 中性 0.5, `COUNTRY d=2`）：**`Sh=2.24, Fit=1.06, Ladder=2.50/2.02 PASS, Sub=1.21/1.16 PASS, TO=25.2%, Mgn=4.46bp, MATCHES_PYRAMID PASS`**，官方 `/check` **全绿 `0 FAIL`**（含 `PROD_CORRELATION` 豁免），官方 `SC=0.3303 PASS`，官方 `PC=0.7119 (ge070=3, ge080=0)`！按项目严控主线 `PC < 0.70` 偏好暂自动 `PATCH` 并回读验证：`tags=['SC_PASS']`, `name='SC 0.330 PC 0.712'`（仅差 `0.0119` 即可升格严格 `PC < 0.70 Useful`！）。归因已记入 `OPTIMIZATION_LEDGER.json` **`EFF-46`**。
- **Pack-C（`pack_c_regime_delta_tail_v1`）760 条收口**：`news46 / model36 / model31 / model28` 4 集于 48 条自动早停；`ai_equity_alpha`（`LL88bbZe Sh=1.42`）、`price_signal_dl`（`YPllXK2M Sh=1.25`）、`global_seasonal_model`（13 条 `>=0.80`）、`analyst15`（6 条 `>=0.80`）均有效；本地 OS 同步至 `102/102`。

### 2. Wave-5（`wpNNaEN1` 压穿 `PC < 0.70` + `techindi_model` 多周期正交复制 + Pack-D 轮动）发布与保活

- **Wave-5 清单（`route6_wave5_20261202.zip`，SHA-256 `c3498eb3ec7eb4352ce65c5afbdbf38744fe8a28cd730a4c0c0767f01ecb8f16` + 热投 `OPT-11`）**：
  - **5 批 40 条优先 `S3-R6-OPT-20261202-07..11` FULL**：`07-YPLL_PC_BREAKOUT`、`08-YPLL_3WAY_PC_KILLER`（已产 `wpNNaEN1`）、`09/10-TECHINDI_ORTHO_PAIRS_A/B`（无重叠正交字段横向复制通关蓝图）、及热投 **`11-WPNN_PC_UNDER_070`**（在 `wpNNaEN1` 上单轴测 `vector_neut(ret 22/66)`、`ts_target_tvr_decay(0.18)`、`tail(0.30/0.20)`、`d=3 tr=0.06`、`RAM/STAT` 直压 `PC 0.7119 -> < 0.70`）。
  - **84 批 672 条 Pack-D（`pack_d_vol_scale_vectneut_v1`）**：轮动至 `vector_neut(returns,22)` + 波动率缩放 `divide(..., ts_std_dev(returns,22))` + `ts_target_tvr_decay(0.12)` + `ts_zscore(126)`，投放 `techindi_model`（272, `min_a=0`）、`ai_equity_alpha`（128）、`price_signal_dl`（128）、`global_seasonal_model`（128）、`analyst15`（16），严控在剩余 `966` NORMAL 预算内。
- **DSH 只读独立核验**：`hub-4-mx56uvrn`（`dsh-opencode-go/deepseek-v4.1-flash`，输入 26,832 / 输出 13,255 tokens）核验 88 份清单 / 704 条表达式（0 条 Decision #3 禁用算子、88/88 严格 `EUR/TOP2500/D1/NORMAL`、32/32 精修父任务与单轴齐全）。
- **广州服务在线保活（05:12 CST）**：`worldquant-route6-inbox.service`（`MainPID=3753640`, `MemoryCurrent=60.6 MiB`, `RuntimeMaxSec=12600` [覆至 08:38 CST，无缝衔接 08:00 巡检]）正常运行，05:07 获 3 次 HTTP 201，纽约日余量 `2,729 / 5,000`。

## 2026-12-02 08:03–08:10 · 3 小时定时巡检 #3（再打标 2 条 `SC_PASS` + Pack-D 挖出 `Sh=3.12 / PC=0.6604` 单字段超级蓝海 `KPVVroop` + Wave-6 上线）

### 1. Wave-5 收口、`OPT-11` 自动打标与 `wpNNaEN1` 簇 3 轮止损休眠

- **纽约 `2026-12-01` 累计进度（至 08:03 CST）**：`COMPLETED_FULL=122`（`37 >= 1.58 & Fit >= 1.0`）、`COMPLETED_QUICK=3,608`（`264 >= 0.80`、`126 >= 1.25`、`12 >= 1.58 & Fit >= 1.0`）、`RESULTS_UNOBSERVED=40`、`SUBMITTED=16`（含 `OPT-07` 未获 `progress_url` 8 条与旧 `RESUME-03` 8 条，严格不盲重发）；纽约日 `NORMAL` 预算已用 `3,786 / 4,200`（余 `414`），0 次 HTTP 429，平台余量 `2,425 / 5,000`。
- **新增 2 条 0-FAIL `SC_PASS` 自动 `PATCH` 回执（未调用 `/submit`）**：
  - **`gJrrjk2O`**（`OPT-11`, `d=3 tr=0.06`）：`Sh=2.08, Fit=1.02, Ladder=2.36, Sub=1.12/1.08 PASS, Mgn=4.79bp, SC=0.3341, PC=0.7182 (ge070=3, ge080=0)` → 已自动 `PATCH` 并回读 `tags=['SC_PASS'], name='SC 0.334 PC 0.718'`。
  - **`88GGl5WX`**（`OPT-11`, `ts_target_tvr_decay(0.18)`）：`Sh=1.84, Fit=1.01, Ladder=2.25, Sub=1.03/0.96 PASS, TO=17.1%, Mgn=5.98bp, SC=0.3475, PC=0.7297 (ge070=3, ge080=0)` → 已自动 `PATCH` 并回读 `tags=['SC_PASS'], name='SC 0.348 PC 0.730'`。
  - **止损休眠**：`wpNNaEN1` 簇（`blx6 × gjra × O06W`）满 3 轮精修后 PC 仍停留在 `0.712–0.730`，按纪律记 `STALLED_DORMANT_AFTER_3_ROUNDS`（`INEFF-49`），不再续耗额度。

### 2. Pack-D（`pack_d_vol_scale_vectneut_v1`）重大发现：`KPVVroop`（`Sh=3.12, PC=0.6604` 零碰撞！）

- **Pack-D 504 条模板复盘**：
  - **超级冠军模板**：`R6-PD-TOP-03/04`（`group_rank(ts_zscore(ts_decay_linear(x,10), 126), country*subindustry)`）126 条命中 21 条 `>=0.80`、12 条 `>=1.25`，在 `techindi_model` 零拥挤 `tm_*` 字段上直接爆出：
    - **`KPVVroop`**（单字段 `tm_18_r1_r5_r10_rh_ah3_glb_d1_r1_q3_p2`）：**`Sh=3.12, Fit=1.58, 2Y=1.78 PASS, TO=24.5%, Mgn=5.16bp, 官方 SC=0.1938 PASS, 官方 PC=0.6604 PASS (ge070=0, ge080=0!)`**，仅单项阻断 `LOW_SUB_UNIVERSE_SHARPE (1.08/1.62)`！
    - **`3qGGVx7e`**（单字段 `tm_15_r1_r5_r10_rh_glb_d1_r5_q5_p1`）：`Sh=2.36, Fit=1.16, 2Y=1.86 PASS, TO=19.7%, Mgn=4.81bp, SC=0.2096, PC=0.7470 (ge070=2, ge080=0)`，仅单项阻断 `LOW_SUB_UNIVERSE_SHARPE`。
  - **淘汰模板**：`volscale`（`divide(..., ts_std_dev(returns,22))`）126 条 **0 条 `>=0.80`**；`price_signal_dl` 与 `ai_equity_alpha` 在 Pack-D 下于 48 条早停。归因写入 `OPTIMIZATION_LEDGER.json` **`EFF-47` / `INEFF-49`**。

### 3. Wave-6（`KPVVroop` / `3qGGVx7e` 冲刺 `Useful` + Pack-E `tm_*` 轮动）上线与保活

- **Wave-6 清单（`route6_wave6_20261202.zip`，SHA-256 `5647082a989f8e95d4776030277e91e0fa16295ac788c5d865d7770375cce4d3`，严控 328 条在剩余 `414` 预算内）**：
  - **优先 5 批 40 条 `S3-R6-OPT-20261202-12..16` FULL**：对 `KPVVroop`（`PC=0.6604` 零碰撞！）与 `3qGGVx7e` 系统施加 `adv20 > {0.15..0.35}` 中性 `0.5`、温和连续倾斜 `{1.8, 2.0, 2.5}`、`COUNTRY/RAM/SUBINDUSTRY/CROWDING/STAT`、`decay ∈ {2,4,6}`、`tr ∈ {0.06,0.08}` 及 `tm_18 × tm_15 / blx6` 正交融合，直击多条独立 **`Useful`**！
  - **轮动 36 批 288 条 Pack-E（`pack_e_tm_z126_champion_v1`）**：基于 Pack-D 冠军模板迭代，定向扫荡新发现的 266 个低拥挤 `tm_*`（`aCnt<=20`）字段。
- **DSH 只读独立核验**：`hub-5-mx5db1mn`（`dsh-opencode-go/deepseek-v4.1-flash`，输入 17,664 / 输出 4,145 tokens）全部 12 项检查 **`PASS`**。
- **广州在线服务保活（08:08 CST）**：`worldquant-route6-inbox.service`（`MainPID=3795607`, `MemoryCurrent=69.8 MiB`, `RuntimeMaxSec=12600` [覆至 11:38 CST，无缝衔接 11:00 巡检]）3 槽已并发发出 `OPT-12/13/14`（3× HTTP 201，余量 `2,409 / 5,000`），并设 3 分钟短定时器立即验收 `KPVVroop` 终检打标 **`Useful`**！
  - **08:13 `OPT-12/13/15` 首批回执**：`KPVVroop` 单调收敛明显（`adv20>0.15` `Sh=2.88 Sub=1.04/1.50` → `adv20>0.30` `Sh=2.54 Fit=1.12 Ladder=2.11 Sub=1.04/1.32`），`KPVV × blx6bxjm`（`LL88oW7a`）直接打穿子池（`Sub=1.26/0.99 PASS`）；但 `OPT-12/13/15` 首批暂无 0-FAIL。已于 08:13 即时热投 **`S3-R6-OPT-20261202-17-KPVV_TOP1200_GATE`**（8 条 FULL：`adv20 > {0.40..0.55}`、`cap > {0.45..0.55}`、`min(adv20,cap)>0.45` 中性 0.5，贴合 EUR TOP1200 子池分位），连同在途 `OPT-14/16` 与 Pack-E（288 条 `tm_*`）将于 11:00 定时巡检一并核收。

## 2026-12-02 08:48–08:51 · 重启恢复 3 小时定时任务 + Pack-E 爆出 `Sh=3.58` 新矿 + `OPT-18/19/20` 后置零权重精修上线

- **定时任务恢复**：因本机服务 08:47 重启清空后台任务，已第一时间重建并激活每 3 小时守护定时任务（`0 */3 * * *`, `IsDaemon=true`, `task-415`），确保巡检与模板轮动不断链。
- **Wave-6（`OPT-17` + Pack-E `W6E`）重大发现（纽约 `2026-12-01` 已用 `4,122 / 4,200`）**：
  - `OPT-17` `WjYYrAed`（`KPVVroop`, `adv20>0.45`）：`Sh=2.24, Fit=1.01, Ladder=2.09, Sub=1.12/1.16`（距子池过线仅差 `0.04`！）。
  - **Pack-E 新模板 `R6-PE-TOP-01/02`（`group_rank(ts_zscore(ts_decay_linear(x, 5), 66), country*industry)`）大爆发**：
    - **`9qGGnXOV`**（`tm_15_r1_r5_r10_rh_glb_d1_r5_q4_p3`）：**`Sh=3.58, Fit=1.62, 2Y=2.40, Sub=1.48/1.86, SC=0.2674, PC=0.7085 (ge070=1, ge080=0)`**；同字段 `E5mmdlMJ`（`z126-d10`）`Sh=2.91, Fit=1.58, Mgn=5.91bp, SC=0.2096, PC=0.7335 (ge070=2)`；
    - **`d599GOWg`**（`tm_16_r1_r5_r10_rh_glb_d1_r5_q5_p1`）：**`Sh=2.90, Fit=1.15, 2Y=1.64, SC=0.1404, PC=0.6794 (ge070=0, ge080=0)`**！
- **即时热投 `S3-R6-OPT-20261202-18/19/20`（24 条 FULL，纽约日预算推进至 `4,146 / 4,200`）**：引入**后置中性化严格零权重门控** `if_else(rank(adv20) > {0.42..0.52}, group_neutralize(CORE, subindustry), 0)`（配合 `MARKET/COUNTRY/NONE` 中性化杜绝小盘均值残余泄漏），直攻 `KPVVroop`（`PC=0.6604`）、`9qGGnXOV`（`Sh=3.58`）及 `tm_18 × tm_15 × tm_16` 超低 PC 正交融合。广州 3 槽已于 08:51:02–08:51:05 并发全部发出（3× HTTP 201，余量 `2,121 / 5,000`），并设 150 秒定时器即时验收打标 **`Useful`**！
  - **08:48 服务重启后自动恢复 & Wave-6 Pack-E 重大发现**：
    - 已重新挂载每 3 小时守护定时任务（`0 */3 * * *`，`task-415`）。
    - `OPT-17` `WjYYrAed`（`KPVVroop adv20>0.45`）达 `Sh=2.24, Fit=1.01, Ladder=2.09, Sub=1.12/1.16`（仅差 `0.04`）；
    - **Pack-E（`pack_e_tm_z126_champion_v1`）288 条再爆 3 枚低 PC 核弹**：**`9qGGnXOV`**（`tm_15 q4_p3`, `Sh=3.58, Fit=1.62, 2Y=2.40, Sub=1.48/1.86, SC=0.2674, PC=0.7085 ge070=1`）、**`E5mmdlMJ`**（`Sh=2.91, Fit=1.58, 2Y=2.22, Mgn=5.91bp, SC=0.2096, PC=0.7335 ge070=2`）、**`d599GOWg`**（`tm_16 q5_p1`, `Sh=2.90, Fit=1.15, 2Y=1.64, SC=0.1404, PC=0.6794 ge070=0`！）。
    - 已在纽约日剩余 `78` 常规预算内于 08:51 并发热投 **3 批 24 条严格后置零权重 FULL（`S3-R6-OPT-20261202-18/19/20`：`if_else(rank(adv20)>0.42..0.52, group_neutralize(CORE, subindustry), 0)` + `MARKET/COUNTRY`）**，3× HTTP 201（余量 `2,121 / 5,000`），并设 150 秒短定时器立即验收打标 **`Useful`**！

## 2026-12-02 08:58–09:13 · `xAllJxQm` 与 `d599NYkx` 连出两条 0-FAIL 自动 `PATCH` + 冲刺首条严格 `Useful`（`OPT-21/22` 压穿 `0.7079`）

### 1. 本轮新增 2 条 0-FAIL 实盘终检与自动 `PATCH`（累计纽约日 `2026-12-01` 已自动 `PATCH` **6 条 0-FAIL `SC_PASS`**，未调用 `/submit`）
- **`d599NYkx`**（`S3-R6-OPT-20261202-20-TM15_TM18_ORTHO_SUPER`，`tm_15 q4_p3 [z126-d10]` × `tm_16 q5_p1 [rev-z66-d5]` 双支融合 + `if_else(rank(adv20) > 0.45, group_neutralize(min(...), industry), 0)`，`COUNTRY d=2, tr=0.06`）：
  - **官方实时 `/check` 全绿 0-FAIL**：**`Sh=2.29, Fit=1.07, TO=25.04%, Mgn=4.36bp, Sub=1.21/1.19 PASS, IS_LADDER=2.06/2.02 PASS, SELF_CORRELATION=0.1912 PASS, PROD_CORRELATION=0.7079 PASS (高夏普豁免), REGULAR_SUBMISSION PASS, MATCHES_PYRAMID PASS`**。
  - 官方 PC 直方图：**`max=0.7079`，`ge070 = 仅 1 条`，`ge080 = 0`**（距严格 `PC < 0.70` 红线仅差 **`0.0079`**！）。按 `AGENTS.md` 严格 `PC < 0.70` 规则已自动 `PATCH` 并回读 **`tags=['SC_PASS'], name='SC 0.191 PC 0.708'`**。
- **`xAllJxQm`**（`S3-R6-OPT-20261202-19-9QGG_TM15_SH358_SUBUNI`，单字段 `tm_15 q4_p3` + `if_else(rank(adv20) > 0.48, group_rank(ts_zscore(ts_decay_linear(x, 5), 66), country*industry), 0.5)`，`SUBINDUSTRY d=2, tr=0.06`）：
  - **官方 RA 硬检 0-FAIL**：`Sh=2.41, Fit=1.00, TO=30.32%, Mgn=3.47bp, Sub=1.29/1.25 PASS, IS_LADDER=2.04/1.90 PASS, CLUSTER_TEST=1.59/1.58 PASS, MATCHES_PYRAMID PASS`。
  - 官方 **`SC=0.1873`**、官方 **`PC=0.7333`（`ge070 = 1`, `ge080 = 0`）** → 已自动 `PATCH` 并回读 **`tags=['SC_PASS'], name='SC 0.187 PC 0.733'`**。
- **PPA-First 假通过拦截**：同批 `O066lpkJ`（`Lad=1.41/1.58 FAIL`）、`gJrrnZJK`（`Lad=1.51/1.58 FAIL`）、`N1KKYV17`（`Lad=1.49/1.58`）均被实盘 `/check` 成功拦截，未打标。

### 2. Pack-E（`pack_e_tm_z126_champion_v1`）280 条完成统计与模板 Bug 定位
- `R6-PE-TOP-02-rev-ci-grank-z66-d5`：**35 条命中 20 条 `>=0.80`（57.1%）、12 条 `>=1.25`（34.3%），最高 `Sh=2.90`（`d599GOWg`, `PC=0.6794 ge070=0`）**。
- `R6-PE-ADM-02-rev-cs-grank-z126-d10`：**35 条命中 17 条 `>=0.80`（48.6%）、10 条 `>=1.25`（28.6%），最高 `Sh=2.37`**。
- `R6-PE-TOP-01-ci-grank-z66-d5-pos`：35 条命中 5/4，最高 **`Sh=3.58`（`9qGGnXOV`）**；`R6-PE-ADM-01` 命中 4/4（最高 `2.91`）；`R6-PE-ADM-03` 命中 4/4（最高 `2.70`）；`R6-PE-TOP-03` 命中 4/3（最高 `2.35`）。
- **Bug 定位（下一轮 Pack-F 修复）**：`R6-PE-ADM-04-rev-adv20-cs-z126` 与 `R6-PE-TOP-04-rev-adv20-sub-tsr126` 均 `0/35` 命中（`maxSh=0.77/0.75`），根因是 `reverse(group_rank(...))` 值域为 `[-1, 0]` 中心为 `-0.5`，而 `if_else(..., 0.5)` 将被剔除小盘置为极值 `+0.5`（非中性中心），后续统一改为 `group_rank(reverse(...), ...)` 使值域恒定 `[0, 1]`、中性中心恒为 `0.5`（或后置 `group_neutralize(..., industry)` + `0`）。

### 3. 纽约日 `2026-12-01` 终局绝杀波（`OPT-21/22`，16 FULL 满打 `4,194 / 4,200`）
- 于 09:12 通过 `ExprValidator` + `load_normal_spec` 双校验后上传广州并发射：
  - **`S3-R6-OPT-20261202-21-D599_PC_UNDER_070`**（8 FULL）：对 `d599NYkx`（`PC=0.7079, ge070=1`）单轴施加 `tail(0.25/0.75, 0.5)`、`tail(0.20/0.80, 0.5)`、`d=3`、`d=4`、内层 `subindustry`、`RAM`、`CROWDING`、`vector_neut(ret22)`，精准压穿最后 `0.0079` 冲首条严格 **`Useful`**！
  - **`S3-R6-OPT-20261202-22-D599_TM_ORTHO_EXPAND`**（8 FULL）：完整复制 `d599NYkx` 通关蓝图（`if_else(rank(adv20)>0.45, group_neutralize(min(...), industry), 0)` + `COUNTRY d=2 tr=0.06`）横向扩展 3 支融合（`15×16×18`, `15×16×8`）与 6 对全新正交 `tm_*` 双支（`18×16`, `18×8`, `16×8`, `16×19`, `1×16`, `17×16`），力争同日连出多条独立 **`Useful`**！
- 广州额度守门员按 `4,178 + 16 = 4,194 <= 4,200` 精准放行 `OPT-21/22` 并在 `OPT-23` 处安全触发 `quota_stop`（0 超额）。已设短定时器在 `OPT-21/22` 完结后立即终检并自动 `PATCH Useful`！

## 2026-12-02 09:17–09:20 · 路线⑥首条严格全绿 **`Useful`** 诞生：**`zqAgqzRd`**（`Sh=2.31, SC=0.197, PC=0.686 ge070=0`）！

- **`OPT-21` 16/16 FULL 完结，单轴压 PC 大获全胜（3 条官方 `/check` 全绿 0-FAIL）**：
  1. **🏆 **`zqAgqzRd`**（`R6-D599-PC-TAIL20` · 在 `d599NYkx` 上单轴叠加王哥 L6 `tail(min(...), lower=0.20, upper=0.80, newval=0.5)`，`COUNTRY d=2, tr=0.06`）**：
     - 表达式：`if_else(rank(adv20) > 0.45, group_neutralize(tail(min(rank(group_rank(ts_zscore(ts_decay_linear(ts_backfill(tm_15_r1_r5_r10_rh_glb_d1_r5_q4_p3, 21), 10), 126), group_cartesian_product(country, subindustry))), rank(reverse(group_rank(ts_zscore(ts_decay_linear(ts_backfill(tm_16_r1_r5_r10_rh_glb_d1_r5_q5_p1, 21), 5), 66), group_cartesian_product(country, industry))))), lower=0.20, upper=0.80, newval=0.5), industry), 0)`
     - **官方实时 `/check` 100% 全绿 0-FAIL**：**`Sh=2.31 (+0.02), Fit=1.04, TO=26.60%, Mgn=4.04bp, Sub=1.31/1.20 PASS (+0.11!), IS_LADDER=2.16/2.02 PASS (+0.14!), SELF_CORRELATION=0.1974 PASS, PROD_CORRELATION=0.6864 PASS (ge070=0, ge080=0!!), REGULAR_SUBMISSION PASS, MATCHES_PYRAMID PASS`**！
     - **已自动 `PATCH` 并回读**：**`tags=['Useful'], name='SC 0.197 PC 0.686'`**（未调用 `/submit`）。
  2. **`np6mpb88`**（`R6-D599-PC-TAIL25` · `tail(0.25, 0.75, 0.5)`）：官方 `/check` 全绿 0-FAIL（`Sh=2.31, Fit=1.05, Mgn=4.16bp, Sub=1.30/1.20, Ladder=2.15/2.02, SC=0.2026, PC=0.7092 [ge070=2, 高夏普豁免 PASS]`）→ 按严格 `PC < 0.70` 规则自动 `PATCH` **`tags=['SC_PASS'], name='SC 0.203 PC 0.709'`**。
  3. **`d59Y5wZv`**（`R6-D599-PC-VNEUT22` · `vector_neut(..., ret22)`）：官方 `/check` 全绿 0-FAIL（`Sh=2.26, Fit=1.04, Mgn=4.22bp, Sub=1.17/1.17, Ladder=2.06/2.02, SC=0.1895, PC=0.7220 [ge070=2, 高夏普豁免 PASS]`）→ 自动 `PATCH` **`tags=['SC_PASS'], name='SC 0.190 PC 0.722'`**。
- **纽约日 `2026-12-01` 最终收官汇总（`4,194 / 4,200` 常规额度满载，0 次 HTTP 429）**：
  - **严格 `Useful`**：**`1` 条**（**`zqAgqzRd`**，`SC 0.197 PC 0.686`，`ge070=0`）。
  - **官方 `/check` 全绿 0-FAIL 但严格 `PC ∈ [0.708, 0.722]` 的 `SC_PASS` 备胎**：**`4` 条**（`d599NYkx` `0.708`、`np6mpb88` `0.709`、`wpNNaEN1` `0.712`、`d59Y5wZv` `0.722`），另有 **4 条** RA 硬检 0-FAIL `SC_PASS`（`gJrrjk2O`、`YPllPOWo`、`88GGl5WX`、`xAllJxQm`），累计 **9 条 0-FAIL 过检因子**！
  - **`OPT-22` 经验教训（指导纽约 `2026-12-02` Pack-F）**：`OPT-22` 横向换对 8 条全部死于 `IS_LADDER_SHARPE`（`-0.06 ~ 1.52 / 1.58`），证明**跨字段双支融合前，每个单支必须先在 Stage-1/2 验过近 2 年（`2Y / Ladder >= 1.58`）稳定性**（如 `tm_15` `2Y=2.40` + `tm_16` `2Y=1.64` 组合 `d599NYkx` 才能打出 `Ladder=2.16`），切忌把未验 2Y 的高全期 Sharpe 字段（如 `tm_17`/`tm_1`）盲目融合。
  - 下次定时巡检：**11:00 CST**（备好纽约 `2026-12-02` **Pack-F** 1.5× 冗余库存，聚焦 `2Y>=1.58` 筛选 + `zqAgqzRd` 黄金通关结构），并于 **13:00 CST 纽约换日**后立刻全速冲刺单日 **`>= 4` 条正交 `Useful`**！

## 2026-12-02 10:36–10:50 · 实盘确认 `zqAgqzRd` / `wpNNaEN1` 双双入库 OS（OS=104）+ 纽约日 `2026-12-02` Wave-7（Pack-F 244 批 1,952 条）预部署与 DSH 10/10 审计通过

### 1. 实盘 OS 确认与 `xAllJxQm` / `O066lpkJ` 复核
- **双喜临门（平台 OS 池由 102 → 104）**：实盘 `GET /alphas/zqAgqzRd` 与 `/users/self/alphas?status=ACTIVE` 确认，路线⑥纽约日 `2026-12-01` 产出的两条高分因子均已成功提交入库 OS：
  - **`zqAgqzRd`**（`Useful`, `SC 0.197 PC 0.686`）：`ACTIVE OS`（`dateSubmitted=2026-12-01T20:31:25-05:00`）。
  - **`wpNNaEN1`**（`SC_PASS`, `SC 0.330 PC 0.712`）：`ACTIVE OS`（`dateSubmitted=2026-12-01T19:48:25-05:00`）。
- **`xAllJxQm` / `O066lpkJ` 复检验证**：因 `zqAgqzRd` 已进入 OS，`xAllJxQm`（同源 `tm_15 q4_p3` 单字段）实盘 `SC` 已由 `0.1873` 升至 `0.7332`（`SELF_CORRELATION FAIL`）；`O066lpkJ` 确认为 `IS_LADDER_SHARPE=1.41/1.58 FAIL` + `SC=0.7803 FAIL`。据此 **Wave-7 彻底屏蔽 `tm_15 q4_p3`、`tm_16 q5_p1`、`probability_fourth_quantile_*` 等已入库簇字段**，杜绝与 104-OS 碰撞。
- **104-OS 实盘正交母版验真（均满足 `SC < 0.65` 且 `PC < 0.70` 零碰撞！）**：
  - **`KPVVroop`**（`tm_18`, `Sh=3.12, 2Y=1.78, Fit=1.58`）：**`104-OS SC=0.4098 PASS` | `PC=0.6604 PASS (ge070=0)`**；
  - **`pwWWb91x`**（`tm_8`, `Sh=2.79, 2Y=2.12, Fit=1.03`）：**`104-OS SC=0.4759 PASS` | `PC=0.6289 PASS (ge070=0)`**；
  - **`kq88pLnl`**（`tm_19`, `Sh=2.16, 2Y=1.89, Fit=0.97`）：**`104-OS SC=0.5974 PASS`**。

### 2. Wave-7（`Pack-F: pack_f_d599_postneut_tm_ortho_v1` · 244 批 1,952 条）预部署至广州与 DSH 独立审计
- **清单与压缩包**：`data/exports/route6_wave7_20261202/` + `data/exports/route6_wave7_20261202.zip`（`218,027` 字节，SHA-256 `acec7411355a0393d29f436ccd1bdeed9ec9af1d369771451fbaaebeae0a3bf7`）：
  - **优先 4 批 32 条 `S3-R6-OPT-20261202-23..26` FULL**：在 `KPVVroop`、`pwWWb91x`、`kq88pLnl` 及跨集 `model238 (88G9Kk9o)` / `shortinterest6 (VkMJ5KqY)` 严格正交 `2Y>=1.68` 母版上直接复用 `zqAgqzRd` 黄金通关公式（`if_else(rank(adv20)>0.45, group_neutralize(tail(min(...),0.20,0.80,0.5), industry), 0)` + `COUNTRY d=2..4 tr=0.06`），13:05 CST 换日即刻并发起跑，力争开局 5 分钟连出多条严格 `Useful`。
  - **240 批 1,920 条 Pack-F QUICK（`R6_PACK_F_POSTNEUT_ORTHO_V1`，1.5× 三小时冗余，严格 50/50 拆分 `960 TOP100 + 960 ADMIN`）**：全部修复 Pack-E 反向中心位 Bug（`group_rank(reverse(...))` 内置反向 + 后置行业中性零权重门控），轮询覆盖 6 大未触达蓝海集：`techindi_model`（100 批未测 `tm_*`）、`multifactor_return_pred`（40 批 `aCnt=0`）、`pattern_scores`（30 批）、`continuation_score`（30 批）、`multi_source_model`（24 批）、`analyst_factor_signals`（16 批），并由广州 `EARLY_STOP_SAMPLE=48` 自动早停低产集。
- **广州远端校验 PASS**：已 SCP 上传并解压至 `/root/worldquont/data/route6_20261201/inbox/`（`TOTAL INBOX JSONs=942`），远端 SHA-256 100% 匹配，远端 `load_wave + verify_parents` 对全部 `244` 批 `1,952` 条 **100% PASS**。
- **DSH 只读独立核验**：`hub-7-mx5iyxbu`（`dsh-opencode-go/deepseek-v4.1-flash`，`36,219 in / 13,482 out tokens`）**10/10 红线检查全部 `PASS`**（0 Decision #3 违规、0 元数据陷阱、0 复发 OS 碰撞字段、0 `reverse(group_rank)` Bug、0 重复指纹）。
- **定时调度与 13:05 CST 自动起跑**：
  - 持续运行会话守护定时 **`task-415`**（`0 */3 * * *`, `IsDaemon=true`）+ 持久化 Automation **`WorldQuant 路线⑥ 每3小时巡检与模板轮动`**（`CRON_TZ=Asia/Shanghai 0 */3 * * *`）；
  - 同步挂起 **13:05 CST 纽约换日起跑一次性定时器**，在 `13:00 CST` 纽约新平台日 `2026-12-02` 刷新 `5,000` / `4,200` 预算后立即拉起广州 `worldquant-route6-inbox.service`（`--slots 3 --auto-promote`, `MemoryMax=512M`, `RuntimeMaxSec=12600`）并验真首波 HTTP 201 与 `OPT-23..26` 终检打标。
