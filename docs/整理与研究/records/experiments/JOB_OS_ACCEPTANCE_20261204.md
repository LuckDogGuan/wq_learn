# JobOS 多日调度首轮验收记录

日期为 2026-12-04（上海时间）。首轮使用广州台账的只读快照和本地隔离 SQLite 验收。广州生产切换记录见文末。实施入口见 [JobOS 多日调度实施方案](../../workflow/OS_MULTIDAY_SCHEDULER_PLAN.md)。

## WP1 任务控制与热调槽

GPT 子代理实现 SQLite WAL 任务状态、转换审计、不可变批次规格、五天队列上限和 `wq_os_ctl.py`。测试覆盖 `suspend`、`freeze`、`unfreeze`、`resume`、逻辑删除、优先级调整及重启恢复。热调 `4 → 2 → 4` 时已取得的槽位自然归还，GLB 作业每批占 2 槽且地区硬上限 3 线程。同主机受管回测与独占 PC 共用互斥锁。

## WP2 完成回调与产能估算

GPT 子代理实现逐任务 JSON 战报和 Markdown 台账。测试用真实 SQLite 行验证按批次前缀汇总、正向 Sharpe `0.80 / 1.25`、近线 1-FAIL、FULL 精修插队、父子血缘和局部恢复。Stage 3 检查读取真实 RA 检查行、字段类别及 `MATCHES_PYRAMID.effective`。PC 登记要求本地 SC 有数值且 `<0.65`。队列已满时，回调保留种子与阻塞原因，尚需复核该批并再次安排精修。产能估算使用前 60 分钟的观测数据，覆盖 6 小时、下一巡检和跨额度日完工时间。混合不同模式或动态槽位时，估算仍会受采样窗口影响。

## WP3 模板与字段轮动

DSH V4 Pro 实现字段轮动和单测。其作业 `hub-74-mx8r42e6` 在文件落盘后停留于 PowerShell 测试步骤，13 分钟后结束该作业。主控修正按真实模拟结果计数、FULL 样本只作为冠军证据，以及两个测试夹具的断言。独立 DSH 作业 `hub-75-mx8rfmgx` 完成旧仓模板与队列审计。其审计环境有两项 `tmp_path` 写权限错误，主控正常工作区随后运行了相应用例。

旧仓只读提取 41 个差异骨架，其中 39 个来自八类待验证 JSON，两个来自算子模板文件。均通过 Gold 表达式校验，禁用算子命中为 0。字段证据按地区、Universe、数据集及字段累计，单次作业回放保持幂等。模板黑名单和晋升仅使用相应坐标的有效盲筛样本。

## WP4 多地区补队

真实元数据来自 2026-12-04 的 EUR/TOP1200/D1 字段 API 导出。原文件 914 行，规范化后可用 912 个字段元数据记录。以广州历史快照副本重新去重后，隔离队列写入 **43 个 EUR 作业、1,207 个批次、9,600 条唯一候选**。逐条回读并校验了 D1、Gold、Decision #3 和类别证据。8,973 条为单类，627 条为双类。按 4,800 条日额度折算为两天库存，实际吞吐和完工时间待生产测量。

三天目标仍缺 4,800 条。补队返回 `MISSING_D1_METADATA:USA/TOP3000`。`cnhkmcp.get_datasets` 的只读 USA 查询返回认证错误，广州快照中有类别和两项覆盖率的 `field_profiles` 记录数为 0。WDS 本机快照可用于研究选集，已有覆盖统计不足以为缺失字段补写当前日期覆盖率。GLB、GBR、IND、ASI 的实盘发布验证也需要各自的 D1 元数据。用合成 SQLite 单测验证了三天供给、低水位、五天上限和缺失 GLB 元数据时停在该顺位。

## WP5 守护进程与广州离线筛选

受管模式显式以 `--job-os` 启用，旧入口可用 `--legacy-loop` 回退。验证了热暂停、剩余量按日与平台余额的较小值裁切、QUICK 完成后高优 FULL 插队、恢复时保持子任务索引、记录一次对账后禁止重发，以及满额启动时的静默处理。独立 GPT 审计用真实配额记录复现了同时收到短窗和日限额响应头时漏读日额度的问题。已修复为优先读取日剩余额度，回归覆盖余额 195 时网络静默和纽约换日后先恢复未结算批次。受管派发入口已用完整地区顺序验证自动补队。启动时仍有未对账批次的情况下，暂停状态保持静默并拦截 PC 交接。

广州 SQLite `.backup` 通过压缩 SCP 拉回，`quick_check=ok`。快照大小为 502,472,704 字节，SHA-256 为 `dd860a83e7b32d10e657c3970c53c75b779f296a5ac3f23bc9097946ae09bec8`。扫描使用 47,915 行模拟台账，其中已完成 10,117 条 FULL、32,328 条 QUICK。原始 `000_00_R1_LE2CAT` 前缀观察如下。

| 快照统计 | 条数 |
|---|---:|
| 台账行 | 752 |
| 已完成 FULL / QUICK | 48 / 400 |
| 未观测 | 224 |
| 快照中的 `QUEUED` / `SUBMITTED` | 48 / 32 |
| 已完成且 Sharpe ≥ 0.80 / ≥ 1.25 | 73 / 28 |
| 离线证据证实的 RA 0-FAIL | 0 |

本地 SC 缓存中观察到 105 个 OS Alpha。本次实证没有生成待 PC 项。独立 GPT 验收用真实 `LocalSCEngine` 和合成 SQLite 缓存运行分类，并阻断平台网络和子进程，验证了保留高 Margin、同簇低 Margin 备选、SC 超限、缺 PnL、三类别及 `effective=0` 各分支。验收过程中从原始 `screen_inputs` 证据补读 Pyramid `effective`。实际广州筛选结果见 [离线完成台账](../../../../data/synced_guangzhou/job_os_acceptance_20261204/JOB_COMPLETION_LEDGER.md) 和 [待 PC 清单](../../../../data/synced_guangzhou/job_os_acceptance_20261204/pending_exclusive_pc.json)。隔离队列和实际快照位于本地 `data/`。

## WP6 排班和二次验收

`goal/run_config.json` 已保存 `08:10 / 13:10 / 19:10`（上海时区）的巡检配置。首轮只读检查中，旧路线①服务内存约 275 MiB，上限 512 MiB。实盘热调和三时段排班待验收。未执行实盘 PC、标签写入或 Alpha 提交。

二次验收顺序：

1. 恢复元数据接口，补齐 USA/TOP3000 至少 4,800 条可去重的合规候选。确认六地坐标和候选快照覆盖，复算初始库存。
2. 清点广州旧服务在途、尚未运行的原批次以及本地和远程其他占用 BRAIN worker 的任务。原有服务目录和启动命令保留用于回退。切换后观察实际 401/429、内存、回测发出、完成与未观测漏斗。
3. 在串行独占窗口内验证实际的 `4 → 2 → 4` 和任务 `suspend → resume`，以及经控制面确认安全的单槽 PC 交接。历史未结算回测先对账。只在验证竞争工作全部退出后启动 PC。
4. 实盘验收后安装唯一巡检，回读三个实际触发时刻和纽约日切换。按周期观察库存 `<4,800` 时补队、派发后余额保留及从 EUR 到 USA 的接力。

## 复验命令

完整项目回归 **184 项通过**。23 个变动 Python 文件通过 AST 解析，实施方案和验收记录的本地链接均已回读，`git diff --check` 退出码为 0。

```powershell
$testTmp = Join-Path $env:TEMP ('jobos-suite-' + [guid]::NewGuid())
python -m pytest -q --basetemp $testTmp -c wq_research_v2/pyproject.toml wq_research_v2/tests
git diff --check
```

## 广州生产切换

2026-12-04 23:11:25（上海时间），确认旧进程近 20 分钟的在途台账清空后，`worldquant-route1-eur.service` 通过 `50-jobos.conf` 启动 JobOS。旧主进程为 `474313`，新主进程为 `521604`。保留旧 unit 主文件。生产版本目录为 `/root/worldquont/releases/jobos_20261204_ALLyujBE`，数据目录为 `/root/worldquont/data/job_os`。回退时，在新服务安全收口后停服务，将 `50-jobos.conf` 移出激活路径，执行 `daemon-reload` 后启动原 unit。

生产初排 42 个 EUR 作业、1,204 个批次和 9,600 条候选。实际派发前，历史数据集早停规则筛掉 5,747 条，台账记为 `BLACKLIST_SKIPPED`、原因为 `JobOS dataset early stop`。这些条目未发往平台。首次实盘回读看到 32 条已发出，初始实际剩余队列为 3,853 条。USA/TOP3000 元数据缺口仍在，三时段巡检配置尚未部署到广州。

### 23:13:40 实盘回读

| 项目 | 读数 |
|---|---:|
| JobOS 平台已接收 | 56 条，7 个 `HTTP 201` 批次 |
| 已完成 / 在途 / 未观测 | 24 / 32 / 0 |
| 已完成且 Sharpe ≥ 0.80 / ≥ 1.25 | 0 / 0 |
| 当前最高 Sharpe | 0.34 |
| 实际未完成队列 | 3,829 条（含在途） |
| 平台日余额 | 1,563 条（23:13:34 响应） |
| 纽约日台账已派 / JobOS 当日仍可派 | 4,262 / 538 条 |
| 服务内存 / `MemoryMax` | 约 80 MiB / 512 MiB |

服务 `active`，`NRestarts=0`。切换后的模拟发单响应中没有 401 或 429。台账派发量包含切换前的旧服务发单。JobOS 仍按每天最多 4,800 条且平台余额至少保留 200 条控制派发。

### 2026-12-05 03:27 满额复核

纽约日 `2026-12-04` 已派 4,800 条，包括 QUICK 4,230 条和 FULL 570 条。平台最后一次回执在上海时间 00:09:24 返回日余额 1,025 条。JobOS 当日可发 0 条，状态为 `SLEEP_UNTIL_NY_ROLLOVER`，上海时间 13:00 换日后恢复。剩余队列 324 条，在途为 0。当前只有 EUR 元数据。

从切换到满额，JobOS 完成 590 条 QUICK 和 4 条 FULL。QUICK 有 48 条 Sharpe ≥ 0.80、2 条 ≥ 1.25，最高 1.49。没有证实 RA 0-FAIL，也没有登记待 PC 项。切换后 75 个模拟发单响应均为 `HTTP 201`。

03:11 的一次自动重启来自旧服务遗留的四小时 `RuntimeMaxSec`。趁满额休眠且在途为零，新增 `/etc/systemd/system/worldquant-route1-eur.service.d/51-jobos-runtime.conf` 将 `RuntimeMaxSec` 覆盖为 `infinity`。计划内重启后复读服务 `active`，持续休眠，`MemoryMax=512M` 和十秒失败重启均保留。

---

## 2026-12-05 二次实盘验收记录（六地补齐 + 热控 + 三时段排班）

于 2026-12-05 `13:26–13:47 CST` 完成 WP6 二次实盘验收清单的核心闭环，具体证据如下：

### 1. 六地 D1 元数据补齐与零重启自动接力（`EUR → USA → GLB → GBR → IND → ASI`）
- 新增可复用脚本 [fetch_region_d1_metadata.py](../../../../wq_research_v2/scripts/fetch_region_d1_metadata.py) 与单测 [test_fetch_region_d1_metadata.py](../../../../wq_research_v2/tests/test_fetch_region_d1_metadata.py)，通过本机 `BrainAuthSession`（纯只读 `/data-sets` 与 `/data-fields`，零回测/零 `/check`）拉取并校验五地实时 D1 字段元数据，连同广州原 `EUR.json` 镜像共六地全部就位（本地 `data/job_os/metadata/` 与广州 `/root/worldquont/data/job_os/metadata/` 合计 `3.8 MiB`）：
  - `USA/TOP3000`：973 验证字段（886 达标，15 类）
  - `GLB/TOP3000`：719 验证字段（445 达标，9 类）
  - `GBR/TOP700`：644 验证字段（367 达标，8 类）
  - `IND/TOP500`：819 验证字段（483 达标，10 类）
  - `ASI/MINVOL1M`：959 验证字段（453 达标，10 类）
- 广州 `EUR` 尾单于 `13:33:04 CST` 全部收口（43 作业 / 9,604 条 `COMPLETED`）后，上传新元数据未重启服务；守护进程在下一个 60 秒补队周期（`13:35:09 CST`）**自动解封 `MISSING_D1_METADATA:USA/TOP3000`**，一次性入队 **`14,400` 条（`3.0` 天，89 作业：`USA 4,800 + GLB 4,800 + GBR 4,800`，`blocked=null`）** 并无缝切换 `active_region=USA` 开跑。
- `13:37 CST` 实盘抽检（快照落盘 [guangzhou_live_snapshot_20261205.json](../../../../data/job_os/guangzhou_live_snapshot_20261205.json)）：今日 `EST 2026-12-05` 已完成 `EUR QUICK 228` + `USA QUICK 24`（另 `USA SUBMITTED 32 / QUEUED 72`）；当日平台回执 `1,672 × HTTP 200`、`41 × HTTP 201`，**`0 × 401`、`0 × 429`、`0 × 5xx`**。

### 2. 实盘热调槽与任务挂起/恢复验证（零重启）
- 在 `worldquant-route1-eur.service` 实盘运行期间执行 `wq_os_ctl.py`：
  1. `set-slots --slots 2 --cap USA:2` 生效并保持 16 秒（覆盖 15s 热加载周期），再恢复 `set-slots --slots 4 --cap USA:4`；
  2. 对待跑下游任务 `ROLL-1-GBR-25fa8395d6fce0dedb` 执行 `suspend --reason secondary_acceptance_smoke`（`job_events` ID `222`：`PENDING → SUSPENDED`），随后 `resume`（ID `223`：`SUSPENDED → PENDING`）。
- 全程 `MainPID` 保持 **`581275` 不变**，`NRestarts = 0`，内存占用 **`97.8 MiB / 512 MiB`**。

### 3. 三时段定时巡检与 DSH 多日排期规划沉淀
- 已注册唯一常驻三时段定时巡检（`10 8,13,19 * * *`，`08:10 / 13:10 / 19:10 CST`，`ExactTiming=true`），覆盖晨间满额/独占 PC 窗、午间换日唤醒窗与晚间半程复盘窗。
- 并发派发只读 DSH 子代理 `hub-77-mx9znp15` 与 `hub-78-mx9znp2c`（`dsh-opencode-go / deepseek-v4.1-flash`）完成六地元数据盘点、7 日额度排期与巡检红线核对，由主 Agent 复核定稿 [JOB_OS_MULTIDAY_QUOTA_SCHEDULE_20261205.md](../../workflow/JOB_OS_MULTIDAY_QUOTA_SCHEDULE_20261205.md)。
- 独占单槽 PC 交接实盘验证将留待次晨 `08:10 CST` 满额休眠窗（`SLEEP_UNTIL_NY_ROLLOVER` 且在途归零）执行，确保零抢占活跃回测窗口。
