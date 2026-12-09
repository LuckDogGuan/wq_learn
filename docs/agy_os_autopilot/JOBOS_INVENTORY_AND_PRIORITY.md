# JobOS 因子分类与优先交接

广州账本已经有 QUICK/FULL 回测数据、候选终检及部分相关性记录。统一查询直接使用这些证据，可按地区和股票池筛选。四个大区 USA、EUR、GLB、ASI 优先。其他地区达到正式门槛时，仍进入候选。点塔要核对各候选的有效 Pyramid 证据和数据类别，已点亮数量以平台当前记录为准。

## 分类查询

```powershell
python scripts/ops/wq_os_ctl.py --ssh guangzhou inventory --category ready
python scripts/ops/wq_os_ctl.py --ssh guangzhou inventory --category tower
python scripts/ops/wq_os_ctl.py --ssh guangzhou inventory --category improve --region EUR --universe TOP1200 --limit 10
python scripts/ops/wq_os_ctl.py --ssh guangzhou inventory --category pc-review
```

`ready` 读取有正式证据的账内库存。`tower` 查看有有效 Pyramid 证据和已核字段类别的点塔线索。`improve` 读取已回收、还有具体可改善项的候选。`pc-review` 列出需要补读、等待回执或已有高 PC 证据的候选。`hold` 查看有门槛或证据缺项的库存。执行提交前应读回当前平台状态，操作者手动确认提交。

## 优先作业如何切换

| 模式 | 新作业何时接手 | 当前作业 |
| --- | --- | --- |
| `NEXT_JOB` | 当前正在执行的 managed job 完成后 | 剩下 100 条也按原作业完成，受预算和现有闸门约束 |
| `NEXT_BATCH` | 停止续发，等待已发的一批或几批收口后 | 尚未发出的部分仍在队列中，优先作业结束后按调度续跑 |
| `AUTO` | 当前纽约日已用回测数 **大于 3,000** 或获准自动运行的优先 PC 作业时使用 `NEXT_BATCH`，其余用 `NEXT_JOB` | `3,000` 本身属于 `NEXT_JOB` |

```powershell
python scripts/ops/wq_os_ctl.py --ssh guangzhou reprioritize MY-FULL-JOB --prio 1 --handoff NEXT_BATCH
python scripts/ops/wq_os_ctl.py --ssh guangzhou reprioritize MY-FULL-JOB --prio 1 --handoff NEXT_JOB
```

也可以在 `enqueue` 时通过 `--priority 1 --handoff AUTO` 指定。这里的收口针对已向平台发出的批次。JobOS 保留未发任务，继续遵守日额度、地区槽位以及专用检查门禁。

## 刷新 PC

```powershell
python scripts/ops/wq_os_ctl.py --ssh guangzhou enqueue PC-REFRESH-20261209 --region EUR --universe TOP1200 --stage-band EXCLUSIVE_PC --sim-mode PC --batch-prefix PC-REFRESH-20261209 --planned-items 1 --alpha-id ALPHA_ID --priority 1 --confirm-workers-stopped
```

由操作者确认两端所有 JobOS 之外的回测、相关性和正式检查工作器保持停止，再登记自动刷新。JobOS 排空并取得独占锁后单槽读取 PC。有未确认平台终态时，状态会显示阻塞，JobOS 继续安排常规回测。刷新结果进入相关性证据缓存，并留 `data/job_os/exclusive_pc/<job_id>/refresh.json`。空 HTTP 200 显示计算中；到期仍无数值时，该作业留给人工核对。正式 SC、Check、标签和提交各走原入口。
