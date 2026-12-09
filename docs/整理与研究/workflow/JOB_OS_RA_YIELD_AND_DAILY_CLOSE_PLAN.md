# JobOS RA 出货实施手册

以每千条 BRAIN 官方模拟活动新增、且已回读确认的独立 `Useful` 为主指标。JobOS 继续按 EUR、USA、GLB、GBR、IND、ASI 顺位调度，D1、Gold-81、最多两类、地区并发和人工提交规则沿用现有约束。验证记录见 [实施验收](../records/experiments/JOB_OS_RA_YIELD_ACCEPTANCE_20261205.md)。

## 额度对账

2026-12-04 纽约日官方活动为 3,999，广州台账计作发单 4,800，实际结果入库 3,903。旧调度用发单时间戳把 801 条结果未观测和 96 条历史 `SUBMITTED` 也计入同一个停发门槛。

新调度区分官方活动、发单尝试、有效完成、未观测和保留额度。同纽约日活动经过日期、来源和单调性检查，活跃时按五分钟节奏取数。到达本地上限后，先收口在途，再用 4,800 活动目标和平台余额至少留 200 两道限制计算补跑空间。补跑收口且官方活动递增时，刷新补跑基线。官方计数原地不动时继续保留上次预留。已终结未观测指纹保持原状态。用当日实测 3,999 活动、1,025 余额和 96 条待核销预留回放，保守可再派 `min(801 - 96, 1025 - 200) = 705` 条新表达式。这个数字是历史回放，纽约日已关闭。

```mermaid
flowchart TD
    A[检查 BRAIN 活动与平台日余额] --> B{仍可安全派发}
    B -->|有额度及库存| C[继续回测]
    B -->|本地先到 4,800| D[等待在途收口并读官方日活动]
    D -->|余额与活动均允许| E[补派新候选]
    D -->|读数暂缺| F[等待额度证据]
    B -->|活动到目标或余额到保留线| G[等待安全终检窗口]
    B -->|仍有日额度但无库存| H[等待补队并保存候选]
    G -->|到纽约换日| A
```

## 从轮动到出货

```mermaid
flowchart LR
    A[按坐标轮动字段与双环模板] --> B[预检与库存补队]
    B --> C[QUICK 盲筛]
    C --> D[同参 FULL 基线]
    D --> E[单轴精修，最多六轮]
    E --> F[官方活动到目标或到余额保留线，收口在途]
    F --> G[独占 SC、正交、PC、Check]
    G --> H[分类打标并回读]
    H --> I[纽约日日报与次日精修]
```

新队列用每组 16 个 GOOD 和 16 个 UNVERIFIED 的默认配额。数据集轮动，同档字段按实际派发时间排序。字段命中率只使用有效盲筛数据。暂停字段、模板或数据集会从派发前拦截，包含表达式中的次要字段。可主动刷新从未启动的自动队列，游标和重排记录能在中断后重放。

从 QUICK 晋级先保留原表达式和原设置做 FULL 基线，Stage 3–4 强制 `maxTrade=ON`。随后每轮只改一轴，优先解决实际 `LOW_FITNESS`、`LOW_SHARPE` 及仍存在的 Ladder、2Y、子池或换手问题。第五、六轮只给前轮有改善且只剩一个距门槛不超过 10% 的阻断项，或经终检证明处于稀疏 PC 救援范围的种子。轮次沿原始种子和派生链连续计数，达标、连续两轮无改善或跑完第六轮即收口。台账保留父任务、已试设置、对照结果和停止原因。

## 热控命令

```powershell
python scripts/ops/wq_os_ctl.py --ssh guangzhou status
python scripts/ops/wq_os_ctl.py --ssh guangzhou rotation status USA/TOP3000
python scripts/ops/wq_os_ctl.py --ssh guangzhou rotation set USA/TOP3000 --good 24 --unverified 8
python scripts/ops/wq_os_ctl.py --ssh guangzhou rotation pause USA/TOP3000 field FIELD_ID --reason '检查覆盖率'
python scripts/ops/wq_os_ctl.py --ssh guangzhou rotation resume USA/TOP3000 field FIELD_ID
python scripts/ops/wq_os_ctl.py --ssh guangzhou rotation refresh-pending USA/TOP3000
python scripts/ops/wq_os_ctl.py --ssh guangzhou set-final on
python scripts/ops/wq_os_ctl.py --ssh guangzhou set-comparison on
```

每日终检默认开启。`set-final off` 可在验收或回退期间暂停自动终检。配比和终检开关通过运行控制文件加载。现有在途批次先收口，下个作业边界才应用比例。游标在重新生成库存且实际入队后推进。

## 每日终检与标签速查

每天先跑回测。BRAIN 官方活动达到 4,800，或已确认平台日余额触达 200 条保底时，等在途归零再进入独占终检。队列空、模板暂停或暂时无可派额度时，候选仍排队，等待补队或官方额度证据。回测阶段的 FULL 回调只留下硬检证据和终检候选，SC、PC、Check、打标统一在日末。终检没有安全窗口就带到下一次。换日前十分钟停止领新项。终检首次启用日和已捕获日期保存在 SQLite，跨午夜停机后继续捕获启用以来遗漏的受管 FULL。

广州受管回测、独占 PC、线上筛选及手动提交共用同目录 worker 锁。超时后平台仍可能在跑的批次会阻断需要上线的终检项，并以 `WAITING_FOR_PLATFORM_DRAIN` 记录。批次标记跨纽约日保留，状态命令列出具体批次。已有明确 RA 硬检或 Pyramid 失败证据的候选仍可纯本地结案，按具体失败原因入日报。只有已从 BRAIN 或平台支持确认终态时，才可暂停 JobOS 后运行 `confirm-drained BATCH_ID --evidence '平台终态或支持工单'` 写入证据。原指纹和未观测记录继续保留。Windows 手动提交入口转发到广州当前发布目录，`--json-out` 由广州执行端解释。使用浏览器手动提交时，先暂停回测并确认上述收口状态。

| 终检结果 | 平台标签 |
|---|---|
| 真 RA 0 FAIL，SC `< 0.65`，PC `< 0.70` 且池内正交 `< 0.68` | `Useful` + `RA_READY` |
| RA 与 SC 确认，官方证据指向 PC 为唯一阻断 | `SC_PASS` + `RA_PC_RESCUE` |
| FULL 通过 SC、PC 和 Check，同簇已确认更高 Margin 冠军 | `SC_PASS` + `RA_CLUSTER_RESERVE` |
| 缺证据、硬检失败、SC 超限、待回读 | 记录在本地日报 |

每个证实的官方字段类别再加一枚标签。双类 NEWS、MODEL 的主力得到 `Useful`、`RA_READY`、`RA_CAT_NEWS`、`RA_CAT_MODEL`。平台类别、Check 或回读缺证据时先留在本地。别名沿用 `SC 0.xxx PC 0.xxx`。同簇升级先确认新冠军，再调整旧冠军。未证实的历史 `Useful` 保持其现有身份，并继续参与正交筛查。

纽约日日报保存在广州 `data/job_os/job_reports/daily/`。其中包含平台活动和观测时点、实际结果、独立 `Useful`、同簇升级、终检累计运行秒数、未观测率和各待判状态。未观测率以受管已发单记录为分母。日结的每百 FULL 反映该日入账产量与该日已发 FULL 完成量，跨日转化用对照报告归回 FULL 提交日。同簇升级另计。有效对照使用同地区、同 Universe、同期不重叠种子，至少三天、每组 100 条完成 FULL。对照报告位于 `data/job_os/job_reports/RA_REFINEMENT_COMPARISON.json`。

## 发布与回退

先在隔离台账回放配额断点，再用无平台写入的夹具验证轮动和晋级，最后验收终检标签回读。生产从单一受管服务接班开始，确认在途归零和唯一 worker，再依次用 `set-rollout quota`、`set-rollout rotation` 和 `set-rollout full` 放量。功能问题可以先降回上一阶段。若回退到旧发布，先停发并收口，保留台账、报告和新旧发布目录，恢复上一版 systemd 发布路径与对应运行控制文件。已确认的 BRAIN 写入按回读记录保持事实，待回读项继续查证。
