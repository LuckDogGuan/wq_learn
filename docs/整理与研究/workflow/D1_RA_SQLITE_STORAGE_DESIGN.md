# 广州 D1 回测台账与备份设计

2026-12-01

广州继续使用现有 `wq_v2_ledger.db`。任务、原始回测结果、失败原因和对账状态保留在原库。日常查询按路线、批次、数据集和字段定位，只在展开单次回测时加载原始设置和检查项。

## 当前环境和备份

| 项目 | 核验结果 |
| --- | --- |
| 磁盘和内存 | 根分区 50G，巡检时可用约 14G。内存 1.9 GiB，`/swapfile` 8 GiB，观测到约 149 MiB 正在使用 |
| SQLite | 已通过腾讯云 Ubuntu 镜像安装 `sqlite3` 命令行包 `3.37.2-2ubuntu0.8`，系统 Python 3.10 也有 SQLite 模块 |
| 主库 | `/root/worldquont/data/wq_v2_ledger.db`，116,117,504 字节（111 MiB） |
| 同机备份 | `/root/worldquont/backups/wq_v2_ledger-20261201.db`。复制时路线①服务无在途进程，WAL 为空。复制前后原库与备份的 SHA-256 均为 `65dc447ebc3c1fdac03e7cccd3a5bc17186c243d00a30f0fed10141a6b460cfa`。安装后对主库和备份分别执行只读 `quick_check`，均返回 `ok`，各有 27,921 条回测任务 |
| 磁盘清理 | 已逐个移除 OpenAI 和 C/C++ 的两个 VSIX 下载包缓存，约 495 MiB。两套对应安装目录均已回读 |

在线运行时用 Python `Connection.backup()` 导出一致的数据库副本，备份后用 `quick_check`、`foreign_key_check` 和逐状态计数验收。归档记录保留时间、数据库版本、SHA-256、各模式记录数和关键状态计数。本机定期滚动留存，至少一份校验过的副本放在另一台机器。广州 SFTP 下载本轮被审批拒绝，当前备份位于广州同一磁盘。[Python sqlite3](https://docs.python.org/3/library/sqlite3.html) · [SQLite Online Backup](https://www.sqlite.org/backup.html) · [WAL](https://www.sqlite.org/wal.html)

## 主键和记录关系

```mermaid
flowchart LR
    B["experiment_batches<br/>批次、路线、研究坐标"] -->|"1 对多 · batch_id"| T["sim_tasks<br/>表达式、设置、状态、回测指标"]
    F["field_profiles<br/>地区、Universe、D1、数据集、字段"] -.->|"同一研究坐标"| T
    T -.->|"parent_quick_task_id 有证据时关联"| T
    T -->|"可空 alpha_id"| A["BRAIN Alpha<br/>平台标识"]
    A -->|"1 对多 · alpha_id"| S["sc_evaluations<br/>SC 快照"]
    A -->|"至多 1 个当前队列项"| P["pc_poll_queue<br/>PC 待查或当前结论"]
    T --> D["按平台日及研究坐标汇总"]
```

- `task_id` 是每条回测台账的主键。`payload_fingerprint` 负责回测去重和档案复核，同一指纹的历史记录保留。`alpha_id` 可空。历史中存在同一个 Alpha ID 对应多种载荷的候选记录，关联前核对平台表达式和设置，列表明确显示未核实关联。
- `batch_id` 已有外键。首期复用 `parent_quick_task_id` 做 QUICK→FULL 的自连接，只展示有证据的父记录。字段画像按 `region, universe, delay, dataset_id, field_id` 对齐，历史字段缺口留空。若多字段表达式的追踪量上升，再考虑任务和字段的多对多表。
- 新批次入库时登记路线、category 和 dataset。存量通过有证据的清单或运行记录补齐，来源不明的留为未知。保留原始模板 ID，稳定模板编号的归属另作可追溯映射，避免改写旧结果。
- `COMPLETED_FULL` 永久保留。队列重复启动时，已完成结果和已结束对账的记录仍由原写入规则保护。早停、未观测、技术失败和指标失败独立统计。现有 `LedgerStore` 继续是任务写入入口。

## 分页、索引和体积

批次清单按 `batch_id` 取当前页，列表读取任务 ID、状态和少量指标。诊断详情按 `task_id` 加载 settings 和 checks JSON。巡检按完成时间做 3 小时窗口，纽约平台日单独用于计费和日汇总。

首期在备份副本验证这两个索引。现有 Alpha ID 和指纹索引继续服务平台回读及去重。

```sql
CREATE INDEX idx_sim_batch_task ON sim_tasks(batch_id, task_id);

CREATE INDEX idx_sim_recent_completed
ON sim_tasks(region, delay, completed_at_utc)
WHERE status IN ('COMPLETED_QUICK', 'COMPLETED_FULL');
```

用本地台账结构和 10 万条合成任务测试。两条查询返回结果一致，查询计划从扫描变为按批次或时间范围检索。两个索引合计增加约 6.2 MiB。时延来自本地内存副本的 41 次重复查询。

| 查询 | 加索引前 P95 | 加索引后 P95 |
| --- | ---: | ---: |
| 一个批次的任务页 | 13.24 ms | 0.006 ms |
| 一个地区的六小时完成窗口 | 11.65 ms | 0.227 ms |

本地真实副本只有 16 条 `sim_tasks`，因此上线前用广州备份复测体积、真实查询时延和写入开销。先加索引和只读查询。按周记录主库、WAL 和原始检查 JSON 的大小变化，确认存在显著重复后再试设置去重或压缩归档。SC 的 PnL 缓存和路线⑤各用现有独立库。[EXPLAIN QUERY PLAN](https://www.sqlite.org/eqp.html)

## 广州磁盘清理

剩余大头是 VS Code Server 版本和扩展（合计 8.5G 的目录）、Conda 软件包缓存（2.0G）以及 `/tmp/wq-gui-deploy.tar.gz`（716 MiB）。先确认当前 VS Code 版本及回滚使用情况，再处理可重装的旧版本。Conda 先列出可再下载的安装包。部署压缩包须确认内容有可恢复副本再删除。活跃交换文件、回测台账、WAL、部署备份和受保护目录均作为保留数据。

生产执行沿用 WAL checkpoint 要求和 512 MiB 服务限制。确认实库索引命中并核对查询结果后，在空闲窗口做增量变更。备份恢复验收后再启用滚动保留策略。
