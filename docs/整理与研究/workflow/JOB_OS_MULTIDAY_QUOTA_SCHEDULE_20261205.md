# JobOS 多日滚动排期、主题最高优先与 8–10 天水位规划（2026-12-07 更新版）

> **2026-12-07 核心升级（已同步写入 `AGENTS.md` 硬红线 #9 与 `goal/run_config.json`）**：
> 1. **主题与高最终倍率最高优先（所有路线默认）**：在当期主题有效期内（`2026-12-07` 至 `2027-01-03` EST，持续至 2027 年初），全线默认优先排跑 **`GLB / TOPDIV3000 / D1`（2×–3× 主题，合并倍率 `2.2×–3.4×`，`priority=1`，严守 `GLB <= 3` 线程 / 单批 4 条）**；实盘已拉齐 **10 个核定数据集（首选推荐 5 集 `analyst10 / news36 / model307 / other327 / other546` + 对照 5 集 `fundamental44 / model140 / model170 / other635 / stock_cluster_dl`）+ 官方 `theme=true` 高覆盖 3× 字段共 `333` 个达标字段（其中 `125` 个官方 3× 候选：`3.4×` 49 个、`3.3×` 76 个、`2.4×` 171 个；已剔除 `techindi_model` 与低覆盖观察池 `finnews_nlp_scores`）**。仅当无有效主题、主题已排满或用户明确排除/指定顺序时，才按地区难易顺位 `EUR > USA > GLB > GBR > IND > ASI` 兜底。
> 2. **8–10 天滚动水位（`< 3` 天自动补队）**：默认排量升级为 **`8–10` 天**（`refill_days = 9.0` ≈ `43,200` 条，硬上限 `max_runway_days = 10.0` = `48,000` 条，预留 `4,800` 条余量供自动派生的 S3–4 FULL 抢占插队）；总余量 **`< 3.0` 天（`< 14,400` 条）** 或有效主题余量 **`< 2.0` 天（`< 9,600` 条）** 时自动补入新一波高倍率主题与兜底批次。
>
> **历史编制基线**：2026-12-05 初版由主 Agent 并发派发 DSH 子代理（`hub-77-mx9znp15`、`hub-78-mx9znp2c`）盘点六地元数据定稿；2026-12-07 增补 `GLB-TOPDIV3000` 主题元数据 [glb_topdiv3000_theme_summary_20261207.json](../../../data/job_os/metadata/glb_topdiv3000_theme_summary_20261207.json)。

---

## 一、六地优先级与 D1 元数据就绪总表

严格遵循用户核定地区顺位 **`EUR > USA > GLB > GBR > IND > ASI`**（其他未列出地区一律不跑），全部锁定 `delay = 1`、Gold-81 算子集、Decision #3（禁 `+`/`*`/`trade_when`）及 `≤ 2` 数据类别（`MATCHES_PYRAMID.effective >= 1`）。六地元数据已全部部署至广州 `/root/worldquont/data/job_os/metadata/`（共 `3.8 MiB`）并镜像至本地 `data/job_os/metadata/`。

| 顺位 | 地区 / Universe / Delay | 并发硬上限 | 已验证字段数（raw） | 达标字段数（`cov≥0.75 & dateCov≥0.60`） | 覆盖类别数与 Top3 类别 | 广州当前队列状态（2026-12-05 13:37 CST） |
|---:|---|---:|---:|---:|---|---|
| **1** | `EUR / TOP1200 / D1` | `≤ 4` 线程 | 912（914） | 见 12-04 导出 | 未点亮 8 类（news/sentiment/earnings 等） | **Cycle 1 COMPLETED**（43 作业 / 9,604 条） |
| **2** | `USA / TOP3000 / D1` | `≤ 4` 线程 | 973（973） | 886 | 15 类：sentiment 173、pv 150、earnings 100 | **RUNNING** 1 作业(256) + **PENDING** 32 作业(4,544) = **4,800** |
| **3** | `GLB / TOP3000 / D1` | **`≤ 3` 线程**（2 槽/批） | 719（728） | 445 | 9 类：analyst 179、model 126、sentiment 76 | **PENDING** 28 作业 = **4,800** |
| **4** | `GBR / TOP700 / D1` | `≤ 4` 线程 | 644（644） | 367 | 8 类：pv 190、news 57、analyst 33 | **PENDING** 28 作业 = **4,800** |
| **5** | `IND / TOP500 / D1` | `≤ 4` 线程 | 819（829） | 483 | 10 类：analyst 213、sentiment 128、fundamental 48 | **元数据已就绪**（待 `<1` 天低水位自动补队入列） |
| **6** | `ASI / MINVOL1M / D1` | `≤ 4` 线程 | 959（961） | 453 | 10 类：pv 150、fundamental 120、sentiment 68 | **元数据已就绪**（待 `<1` 天低水位自动补队入列） |

---

## 二、未来 7 日滚动排期与额度分配规划（EST 2026-12-05 至 2026-12-11）

### 1. 日额硬规则与弹性分配（`goal/run_config.json -> job_os_policy`）

- **单日硬上限**：`4,800 / 5,000`（平台日余额触及 **`200`** 自动停发，进入 `SLEEP_UNTIL_NY_ROLLOVER`，待上海时间 `13:00 CST` 纽约换日自动唤醒）；
- **阶段软区间**：
  - **Stage 1–2（`QUICK`，`decay=0`，`SUBINDUSTRY`）**：`2,000 – 2,500` 条/天；
  - **Stage 3–4（`FULL`，`maxTrade=ON`，`decay ∈ {5,10}`）**：`1,500 – 2,000` 条/天（由完成回调自动派生 `priority = parent - 10` 抢占插队）；
  - **弹性缓冲**：`300 – 800` 条/天（当 S3–4 暂无派生任务时，允许在 `4,800` 上限内平滑让渡给 S1–2，防止额度浪费）；
- **滚动补队水位**：剩余可跑量 **`< 4,800`（`< 1.0` 天）** 时自动补 **`+3.0` 天（`+14,400` 条）**，硬锁总库存 **`≤ 5.0` 天（`24,000` 条）**。

### 2. 逐日排期推演（按满额 `4,800/天` 吞吐口径）

| 平台日（EST） | 日额上限 / 保底留余 | 阶段配比目标（S1-2 / S3-4 / 弹性） | 主推进地区与关键动作 | 预计日末库存与自动补队触发 |
|---|---:|---|---|---|
| **12-05 (Day 1)** | `4,800 / 200` | `2,000–2,500 / 1,500–2,000 / 300–800` | `EUR` 228 条已收口 → **`USA/TOP3000`** 全速运行 + 自动派生 S3–4 FULL 插队 | 初始 `14,400`（USA/GLB/GBR 各 4,800）→ 日末余约 `9,800–11,500` |
| **12-06 (Day 2)** | `4,800 / 200` | `2,000–2,500 / 1,500–2,000 / 300–800` | `USA` 收口 → 自动切入 **`GLB/TOP3000`**（硬锁 `≤3` 线程）；**`Alphas=0` 免额窗口截止** | 日末余约 `5,000–7,000`（视 S3–4 派生占比动态浮动） |
| **12-07 (Day 3)** | `4,800 / 200` | `2,000–2,500 / 1,500–2,000 / 300–800` | `GLB` 收口 → 切入 **`GBR/TOP700`** | **触发低水位 `< 4,800`**：自动补 **`+14,400`**（`IND 4,800 → ASI 4,800 → Cycle 2 EUR 4,800`），峰值 `≤ 19,200`（严守 `≤ 24,000`） |
| **12-08 (Day 4)** | `4,800 / 200` | `2,000–2,500 / 1,500–2,000 / 300–800` | `GBR` 收口 → 切入 **`IND/TOP500`** | 库存约 `12,000–14,400`（3 天安全垫） |
| **12-09 (Day 5)** | `4,800 / 200` | `2,000–2,500 / 1,500–2,000 / 300–800` | `IND` 收口 → 切入 **`ASI/MINVOL1M`** | 库存约 `7,200–9,600` |
| **12-10 (Day 6)** | `4,800 / 200` | `2,000–2,500 / 1,500–2,000 / 300–800` | `ASI` 收口 → 进入 **`Cycle 2 EUR/TOP1200`**（新模板+轮动字段）；**计划评估开启 `testPeriod='P2Y0M0D'`（2Y Test）** | 若库存跌破 `< 4,800`，自动触发 Cycle 2 第二波补队（`Cycle 2 EUR 4,800 → USA 4,800 → GLB 4,800`） |
| **12-11 (Day 7)** | `4,800 / 200` | `2,000–2,500 / 1,500–2,000 / 300–800` | 持续推进 `Cycle 2 EUR → USA` 闭环，根据字段记分板自动拉黑差字段、晋升好字段 | 库存维持 `3–4` 天滚动水位 |

> **说明**：若每日因高命中派生大量 S3–4 FULL 任务（例如每日 S1–2 仅消耗 `2,000–2,500`），则单轮 14,400 S1–2 队列可支撑约 **5–6 天**，低水位触发自动后移，系统仍严格按 `< 4,800` 实时触发，绝不会出现提前超补或断粮。

---

## 三、三时段定时巡检 SOP（`10 8,13,19 * * *`，`ExactTiming=true`）

本会话已安装唯一常驻三时段定时巡检（`Asia/Shanghai`：`08:10 / 13:10 / 19:10 CST`）：

| 巡检时刻（CST） | 核心核查内容 | 补队 / 离线筛选 | 独占 PC 窗口判断 |
|---|---|---|---|
| **08:10（晨间）** | 核查昨夜是否已满额进入 `SLEEP_UNTIL_NY_ROLLOVER`、在途是否归零、内存 `< 512M`、`NRestarts=0`、昨日 `JOB_COMPLETION_LEDGER.md` 战果 | 允许本地离线 `sync_and_screen_local.py`（零 `/check`） | **最佳独占 PC 窗口**：若确认广州处于 `SLEEP_UNTIL_NY_ROLLOVER`（在途=0）且本地/远程均无其他回测进程，可启动 `max_slots=1` 单槽 PC（须在 `13:00 CST` 换日前收口） |
| **13:10（午间·换日+10m）** | 核查 `13:00 CST` 纽约换日是否自动唤醒、`api_remaining` 是否重置回 `~5,000`、首波 `HTTP 201` 是否 0×401/0×429、低水位补队有无 `refill.blocked` | 确认自动补队正常；必要时补充新元数据 | 活跃回测期，**严禁并发跑 PC 或 `/check`** |
| **19:10（晚间·半程复盘）** | 核查当日半程已用额度、6 小时产能估算、S1/S2 命中率与自动派生的 S3–4 FULL 进度、字段/模板黑名单变化 | 如有新完成的 FULL 批次，可执行本地离线筛选更新本地 SC 池 | 活跃回测期，**严禁并发跑 PC 或 `/check`** |

---

## 四、独占单槽 PC 窗口与红线边界

1. **三方互斥**：计算 PC（`/correlations/prod`）、回测模拟（`/simulations`）、因子提交（`/check` + `/submit`）共享平台 worker 池，**严禁并发**；
2. **启动门槛**：仅在广州状态为 `PAUSED` 或 `SLEEP_UNTIL_NY_ROLLOVER`、在途数为 `0`、本地与远程 0 个其他 WorldQuant 进程时，才允许启动单槽 PC（`max_slots=1`、`check=false`）；
3. **非提交不无端 `/check` & 绝不自动提交**：正式 `本地SC → 远端SC → Check → Submit` 仅在人工执行 [submit_alphas_v2.py](../../../scripts/ops/提交因子/submit_alphas_v2.py) 时调用；
4. **当前待复测 PC 的 7 条合规 EUR 候选（`≤ 2` 类 + 真 `0-FAIL` + 105-OS `SC < 0.65`）**：
   - `WjYxmdWd`（EUR/TOP1200，`EARNINGS+MODEL`，`effective=2`）
   - `d59KLNoK`、`kqavqErl`、`YPa8PLK6`、`d5a9GANE`、`vRAZRwMv`、`rK79Kp39`（EUR/TOP2500，`MODEL`，`effective=1`）

---

## 五、常用运维速查命令

### 1. 广州 JobOS 远程热控（零重启生效，固定使用 `C:\Windows\System32\OpenSSH\ssh.exe`）
```powershell
# 查看当前状态 / 进度 / 队列
& "C:\Windows\System32\OpenSSH\ssh.exe" guangzhou 'cat /root/worldquont/data/job_os/progress.json'

# 热调槽位（GLB 硬封顶 <= 3，他区 <= 4）
& "C:\Windows\System32\OpenSSH\ssh.exe" guangzhou 'PYTHONPATH=/root/worldquont/releases/jobos_20261204_ALLyujBE/wq_research_v2/src /root/miniconda3/bin/python /root/worldquont/releases/jobos_20261204_ALLyujBE/scripts/ops/wq_os_ctl.py --db /root/worldquont/data/wq_v2_ledger.db --control /root/worldquont/data/job_os/runtime_control.json --progress /root/worldquont/data/job_os/progress.json set-slots --slots 2 --cap USA:2'

# 挂起 / 恢复 / 改优先级（数字越小越优先）
# 将 set-slots 替换为：suspend <JOB_ID> --reason ... / resume <JOB_ID> / freeze <JOB_ID> / reprioritize <JOB_ID> --prio 5 / pause-all / resume-all
```

### 2. 本地离线同步筛选（零 `/check`、零影响广州回测）
```powershell
$env:PYTHONPATH = 'wq_research_v2/src'
& "C:\Program Files\Python312\python.exe" scripts/ops/sync_and_screen_local.py --metadata-root data/job_os
```

### 3. 刷新多地区 D1 元数据（纯只读 `/data-sets` & `/data-fields`）
```powershell
$env:PYTHONPATH = 'wq_research_v2/src'
& "C:\Program Files\Python312\python.exe" wq_research_v2/scripts/fetch_region_d1_metadata.py --regions USA,GLB,GBR,IND,ASI
```
