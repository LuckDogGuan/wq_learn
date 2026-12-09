# 路线 ⑦：全自动 AGY+JobOS 锻造学习闭环运行日志

> **日志标识**：`[TRACK:agy_os_autopilot_v1]`  
> **配置文件**：[agy_os_autopilot_config.json](agy_os_autopilot_config.json) · **工作流文档**：[AGY_OS_AUTOPILOT_WORKFLOW.md](AGY_OS_AUTOPILOT_WORKFLOW.md)

---

## 2026-12-08 · 路线 ⑦ 建档与闭环初始化

- `[TRACK:agy_os_autopilot_v1]` 基于 **路线 ①（`baseline_v1` + JobOS 后台服务）** 与 **路线 ④（`alphaforge_agy_dsh_v4` + 经验复用 + 论坛知识库）** 独立克隆融合建档，不破坏原有路线。
- 新增 Job-OS 多地区混跑开关（`wq_os_ctl.py set-mix on/off`），解决 `GLB` 慢区单跑阻塞 4,800 日额的问题。
- 接入 `agy.exe` 无头闭环外控（30% 上下文自动写交接文档 → 自动调用 `/learn` 归档学习提案 → 全新 0% 会话 `@HANDOFF` 续跑 → 统一输出 `TIMELINE.md`）。

---

## 2026-12-08 · Q4 策略与候选核查

- 路线 ⑦保留 36 小时模板轮动节拍，首要精修目标为滚存不同信号簇的每日可交候选。终检批次与正式过线库存以运行台账为准。
- ARC 作为单独试点，外层 1 槽，内批 6 或 8，先用 6。等待两端常规回测和检查排空后才开启。平台兼容性待验证。
- 计划收录官方社区资料与 VF 复盘引用，记录本日库存核查和次序。[Q4 执行计划](../整理与研究/workflow/Q4_2026_COMBINE_ATOM_RAA_EXECUTION_PLAN.md)

---

## 2026-12-09 08:25 CST · 模板强制轮动 + 独占 PC 排雷 + GLB 双2 ATOM 与 EUR/USA `priority=1` 精修

- `[TRACK:agy_os_autopilot_v1]` **状态诊断与恢复**：广州 JobOS 自 `00:11 CST` 处于 `PAUSED`（`daily_used=2,162/4,800`，剩 `2,638` 额度，`runway_days=7.98`，无其他活跃进程）。先借排空窗完成单槽串行独占 PC 复核（零 `/check`、零 `/submit`），再完成模板同步、入队与 `resume-all` 恢复运行（`max_slots=4, mix=on, batch=8, GLB=4`）。
- `[TRACK:agy_os_autopilot_v1]` **强制任务① 模板审计与双环轮动**（详见 `docs/整理与研究/records/rules/TEMPLATE_AUDIT_AND_REGION_REFRESH_20261209.md`）：
  - 刷新后 39.4h 盲筛低滞后模板爆发：`REG-GLB-03` **21.5%**（14/65）、`SPC-IMP-06` **15.5%**（13/84，GLB 19.0%）、`REG-ASI-03` **14.3%**（3/21）、`SPC-IMP-08` **8.0%**（7/88）；已将 `REG-GLB-03/SPC-IMP-06/SPC-IMP-08` 晋升 `GLB front_good`，`REG-ASI-03/02` 晋升 `ASI front_good`（`region_template_adapter.py`）。
  - 满 100 样本的 `R1-unv-tsr66-m5-ci`（3.5%, 282）、`R1-unv-gscale-dec10-ci`（2.5%, 277）、`R1-unv-avdiff252-sub`（2.4%, 334）正式晋升 `GOOD_RING`（`22 -> 25`）；新增 6 个低滞后轮动模板 `R1-rot261209-*`，游标推进至 `(8, 8)` 并同步广州；`SPC-IMP-03`（0/67）与 `SPC-NEW-GLB-01`（0/66）挂观察尾榜（未满 100 不误拉黑）。
- `[TRACK:agy_os_autopilot_v1]` **强制任务② 存量独占 PC 核验与双2 线索**：
  - `WjYxmdNP`（EUR 两类 `earnings+model`，FULL 0-FAIL `Sh=1.61/Fit=1.04/Lad=2.23`，`SC=0.546`）实盘 **`PC=0.7303`** 且 `ge070=2, ge080=0` → **`PC_RESCUE_NEAR_SPARSE`**（已入队单轴降 PC）。
  - `USA/model31` 存量 ATOM（`omP5EWYl` PC `0.9318`、`2rGzjlNJ` PC `0.9875`、`MPgR3wQ6` PC `0.8488/ge070=53`）全数命中 `PC_ABANDON_CROWDED_OR_FAR`，果断止损（`INEFF-58`）。
  - **高能发现（双2 ATOM）**：`GLB/TOPDIV3000` 活跃主题单数据集 `dl_riskfree_returns` 盲筛 `29/52 (55.8%) >=1.25`（`MPd56P66 -2.12/-2.07 TO 12.3% 19.3bp`、`MPd5d0vo -2.13/-2.04`、`qMOm5aj2 -2.03/-1.85 22.2bp`），因负号未自动进 FULL，已翻转 `reverse(...)` 并配低拥挤 `q3(ac=86)` 双胎入队。
- `[TRACK:agy_os_autopilot_v1]` **已入队 `priority=1` Stage 3–4 FULL（共 20 条，全 `maxTrade='ON'`，通过 Gold-81 校验）**：
  1. `S3-EUR-PC-RESCUE-20261209`（8 FULL）：`WjYxmdNP` 单轴降 PC（`sp0.5`/`sp1.5`/`sector`/`SLOW_AND_FAST`）+ `N1L5v29p`（`tail25`/`sp1.5`）+ `O06dK7Np`/`88GMlPol` `COUNTRY` FULL 复验；
  2. `S3-GLB-DLRFR-D2-20261209`（8 FULL）：`dl_riskfree_returns` `reverse(...)` 单集 ATOM 双2 冲刺（含 `SUBINDUSTRY`/`COUNTRY`/`RAM` 与低拥挤 `q3`）；
  3. `S3-USA-TVR-20261209`（4 FULL）：`RR9k993b`（`Sh=1.72, Lad=2.75 PASS, TO=56%`）单轴降换手（`d=5/10/20` + `tvr=0.12`）。
- `[TRACK:agy_os_autopilot_v1]` **下轮观察点**：11:50 / 13:10 CST 巡检 20 条 `priority=1` FULL 回收，若 `S3-GLB-DLRFR-D2` 跑出双2 0-FAIL 或 `S3-EUR-PC-RESCUE` 过线，立即排空窗核实 SC/PC 自动 `PATCH` 置顶高亮。

---

## 2026-12-09 13:19 CST · 常规巡检 + ASI `0mxzkZeq` RA 0-FAIL 破冰 + GLB 双2 活跃主题解冻重投 (`S3-GLB-DLRFR-D2-V2-20261209`)

- `[TRACK:agy_os_autopilot_v1]` **队列与额度巡检**：广州 JobOS `RUNNING`（`paused=false, max_slots=4, mix=on, batch=8, GLB=4`），13:00 CST 换日后 `daily_used=49/4,800`（余 `4,751`），队列余量 `31,950` 条 / `8.20` 天（`runway_days=6.66d`，GLB `12,827` / EUR `9,600` / USA `4,994` / ASI `4,528`），无需 S12 补队。11:50 终检复核正式 `READY=0`（`job_os_daily_final`: `QUEUED=152`, `RA_BLOCKED=96`；排空门禁 `194 RESULTS_UNOBSERVED`）。
- `[TRACK:agy_os_autopilot_v1]` **已回收 FULL 与新破冰**：
  - **真 RA 0-FAIL ATOM 破冰（`EFF-58`）**：`ASI/MINVOL1M` `imbalance5` 单集 ATOM **`0mxzkZeq`**（13:09 CST 完工）打出 **`Sh=2.86, Fit=1.23, 2Y=1.77, SubU=1.60/0.84, JPN=1.43/1.00, Robust=2.70/2.57, Pyr=PASS (1.0x), RA_ISSUES=0`**（`TO=25.77%, Mgn=3.68bp`），交由广州日终流程自动核验 SC/PC。
  - **旧 `priority=1` 回收与排雷（`INEFF-59`）**：`S3-EUR-Q4-REGULAR-PAIR-20261209`（4 FULL，最高 `e7NL7wWz` Sh=1.65/Fit=0.93/Lad=1.32）、`S3-EUR-PC-RESCUE-20261209`（8 FULL，最高 `pwxnW1lg` Sh=1.61/Fit=0.89，`WjYxmdNP` 4 降 PC 变体跌至 Sh=0.98–1.36）、`S3-USA-TVR-20261209`（4 FULL，`RR9k993b` 降换手后 Sh 跌至 1.22–1.48/Fit 0.63–0.75）合计 16/16 未过 RA；同时确认 `ASI/model307`（QUICK Sh=4.52）在 FULL 塌缩至 Sh=-0.61..0.57，止损排除。
  - **主卡点定位**：08:25 入队的活跃 2×–3.4× 主题双2 冲刺作业 `S3-GLB-DLRFR-D2-20261209` 于 10:09 CST 因 spec `-002.json` 含未登记字段 `probability_label0_3quantile_60day_ohlcv_img_2` 触发 `Missing category evidence` 被 **`FROZEN`**（0/8 执行）。
- `[TRACK:agy_os_autopilot_v1]` **标准入口已入队（1 项，3×4=12 FULL，`priority=1`）**：
  - **Job ID**：`S3-GLB-DLRFR-D2-V2-20261209` | **地区/池**：`GLB/TOPDIV3000` | **状态**：`PENDING`（`2026-12-09T05:19:07Z` 收执）
  - **设计**：仅使用广州 `GLB-TOPDIV3000.json` 已登记的 3 个 full-10Y（`dateCoverage=0.9507`）`dl_riskfree_returns` 字段（`probability_label0_2quantile_60day_ohlcv_img` 反转 + 原生正向顶分位 `probability_label2_3quantile_60day_ohlcv_img` + 超低拥挤 `ac=68` `quantile_label_5bucket_60day_ohlcv_img_2`），覆盖 `SUBINDUSTRY`/`COUNTRY`/`SECTOR` 三档中性化防 `LOW_GLB_EMEA_SHARPE` 并冲刺双2 + `TO<=18%` + `Mgn>=10bp`；全部 12 条已通过本地 `ExprValidator` 与广州原版 `validated_categories` / `_validate_normal_spec` 零错零重复预检。
- `[TRACK:agy_os_autopilot_v1]` **下轮观察点**：下次定时巡检读回 `S3-GLB-DLRFR-D2-V2-20261209` 12 条 FULL 实测（重点核 `EMEA/AMER/APAC` 分区夏普与 `MATCHES_THEMES`），并核对 `0mxzkZeq` 的广州日终 SC/PC 进展。

---

## 2026-12-09 13:35 CST · 16 条 FULL 复核收口 + GLB 双2 V2 规格复验与队首前插 + 终检管线停摆定位

- `[TRACK:agy_os_autopilot_v1]` **16 条 `priority=1` FULL 复核收口（`INEFF-59` 口径一致，0/16 过 RA）**：
  - `S3-EUR-PC-RESCUE-20261209` 8/8 完成：`pwxnW1lg` 1.61/0.89（`LOW_FITNESS`+`Lad 1.35` 双 FAIL）、`Wj3NYWpZ` 1.52/0.85，`YP8NlXvo`/`j2onVNjE`/`A1enLqlY` 仅 WARNING 且 `Sh<1.58`；
  - `S3-USA-TVR-20261209` 4/4 完成：`RR9N50Mg` 1.48/0.63(TO 27.1%) → `KPvnV8gz` 1.39/0.71(18.0%) → `783xG1q5` 1.28/0.75(11.6%) → `kqvn8Qpl` 1.22/0.70(10.5%)，降换手把 Sharpe 同步压垮，`Fit` 天花板 0.75；
  - **不触发排空窗、不 PATCH**（无 `Sh>=1.58 & Fit>=1.0 & 2Y/Lad>=1.58` 三项齐过者）。
- `[TRACK:agy_os_autopilot_v1]` **`S3-GLB-DLRFR-D2-V2-20261209` 规格复验通过（12/12）**：用广州部署版（`releases/jobos_dynbatch_20261208`）原版 `_validate_normal_spec` + `validated_categories` + `ExprValidator` 逐条预检，12 条全部 `cats=('other',)`、`maxTrade=ON`、`GLB/TOPDIV3000/FULL` 坐标一致，**不会再触发 `Invalid JobOS batch specification`**。前代 `-002.json` 的 `probability_label0_3quantile_60day_ohlcv_img_2` 在 `GLB-TOPDIV3000.json` 中确认**不存在**（臆造后缀字段）。
- `[TRACK:agy_os_autopilot_v1]` **调度缺口与前插处置**：部署版 daemon 的 `managed_jobs` **无 `handoff` 列**（本地 `044029f` 的 `NEXT_JOB` 交接语义未上线），V2 虽 `priority=1` 但 `created_at=12-09T05:19Z` 排在 77 条 12-08 的 `THEME-16-GLB-*`（≈9.5k items，@25/h ≈16 天）之后。
  - 处置：**仅改 1 行** `created_at='2026-12-08T08:30:44.800000+00:00'`，并写 `job_events` `PRIORITY_JUMP` 留痕（原值已归档），使 V2 成为 GLB 队首 `priority=1`；预计在 `THEME-16-GLB-9b4333882d1c3277c7`（128 items，ETA ≈18:10 CST）批次边界接管，20:05 窗口自动化负责复核后**恢复原 `created_at`**。
  - **13:34:43 CST 实测接管**：V2 已 `RUNNING`，`-001` 4 条 `SUBMITTED`、`-002/-003` 排队，混合波恢复到 `ROLL-2-USA` + `ROLL-2-ASI` 并行，无新 `Freezing`。
  - **更正（同日 13:50）**：前一轮判定的"`probability_label0_3quantile_60day_ohlcv_img_2` 属臆造字段"**不成立**。平台 `/data-fields` 实存该字段（`cov=0.9842, ac=86, uc=48`）；真因是 `GLB-TOPDIV3000.json` 快照只收录了 `dl_riskfree_returns` 的 **12/20** 个字段。详见 `docs/整理与研究/records/rules/FIELD_META_SNAPSHOT_GAP_20261209.md`，`TOWER-S3-EUR/GBR-UNLIT-R1` 的历史冻结同源。
- `[TRACK:agy_os_autopilot_v1]` **关键管线发现：SC/PC 终检已停摆**：
  - `worldquant-alpha-screen.service` 自 12-04 停服，`sc_evaluations` / `screen_ra_sc` / `screen_ra_pc` / `screen_tag_sync` 对 12-08 后新因子**零记录**；广州 `COMPLETED_FULL` 存量 **10,356** 条（ASI 550 条中 326 条 `Sh>=1.4`）却无一条走完终检 → 瓶颈已从"回测产能"转移到"交付转化"。
  - 复核 `0mxzkZeq`（`EFF-58`）：`Sh=2.86 / Fit=1.23 / **LOW_2Y_SHARPE=1.77 PASS** / 0 FAIL`，是全库唯一**硬指标三项齐过**的候选，仅 `POOL_ORTHOGONAL 1.5/1.58` 一项 WARNING → 定为**首选交付**。
  - 备选：`xAVPaOlp` 2.99/1.40（2Y 1.18 WARN）、`leEzlaze` GBR 1.67/1.07（Lad 1.57）、`P0xl3jaE` GBR 1.59/1.14（2Y 0.80）。
- `[TRACK:agy_os_autopilot_v1]` **20:00 窗口已排程**：计划书 `docs/整理与研究/workflow/PC_VERIFY_20261209_2000.md`，一次性自动化 `c811604b-eaa7-4d40-b183-37358d56d935` @ `2026-12-09 20:05 CST`（先验收 GLB V2 12 条 FULL 判双2，再 `pause-all → 排空 → --check-only → pc check → tag apply`，`finally resume-all`，并恢复 V2 `created_at`）。全程零 `/submit`、零 `/check`（当前不在窗口）。
