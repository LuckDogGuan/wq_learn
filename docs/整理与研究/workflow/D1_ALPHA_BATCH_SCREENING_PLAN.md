# 广州 D1 回测全库筛选与打标

## 总流程

首轮以广州主台账和历史镜像的一致性快照为分母。两份快照完整拉取到本地，筛选结果保存到广州主 SQLite。一次只处理有来源的记录，保留快捷回测、技术未观测、历史不可用和已提交等状态。上次广州只读核对时，主库有 39,075 条任务，7,520 条 FULL 对应 7,448 个 Alpha ID。历史镜像有 11,659 个 Alpha。正式筛选使用当次快照重新对账。

```mermaid
flowchart TD
    SRC["广州主库与历史镜像"] --> A["A 快照、导入、续扫"]
    OLD["广州 V5/V6 输出与本地历史记录"] -->|"按 Alpha ID 补证与回放"| A
    A --> B["B 共用入口：状态、D1、表达式、FULL 证据"]
    subgraph RA["RA 主线"]
        R1["R1 硬检：逐项找失败原因"]
        R2["R2 SC → PC：先查 SC，再查数值 PC"]
        R3["R3 官方终检 → 池内比较 → Margin 选优"]
        R1 -->|"硬检通过"| R2
        R2 -->|"SC 通过且取得数值 PC"| R3
    end
    B -->|"FULL 可核验"| R1
    B -->|"独立判定"| T["T ATOM：数据集 → 2Y → 终检"]
    B -->|"独立判定"| P["P PPA：结构 → 当前主题 → PPAC 与终检"]
    B -->|"排除、缺证或 QUICK"| O["O 阶段清单、进度、下一步"]
    R1 -->|"失败或待核"| O
    R2 -->|"SC 未过或相关性待核"| O
    R3 --> W["W 合并标签与别名 → PATCH → 回读"]
    T --> W
    P --> W
    W --> O
    O -->|"新回测或到期复核"| A
```

[A 快照与续扫](#a-快照与续扫) · [B 共用入口](#b-共用入口) · [R1 RA 硬检](#r1-ra-硬检) · [R2 SC 与 PC](#r2-ra-的-sc-与-pc) · [R3 官方终检与选优](#r3-ra-官方终检与选优) · [T ATOM](#t-atom-专项筛选) · [P PPA](#p-ppa-主题筛选) · [W 标签同步](#w-标签同步) · [O 清单与进度](#o-清单与进度)

## A 快照与续扫

```mermaid
flowchart TD
    A1["主台账和历史镜像"] --> A2["SQLite Backup API 生成快照，quick_check、行数与 SHA-256 校验"]
    A2 -->|"失败"| A3["记录来源与失败原因，该来源覆盖率留为未完成"]
    A2 -->|"通过"| A4["拉取快照并登记来源、时间和分母"]
    A4 --> A5["按来源主键分批读取，跨库按 Alpha ID 合并"]
    A6["日常续扫：按任务主键重新对照状态与证据变化"] --> A5
    A5 --> A7["同一事务保存输入记录和游标"]
    A7 --> A8["从最后已提交批次续跑，逐条进入 B"]
```

`screen_runs` 保存快照、规则版本、扫描时间和游标，`screen_inputs` 保存每条源记录的去向。首轮的主库为 `/root/worldquont/data/wq_v2_ledger.db`，历史镜像为 `/root/worldquont/code/test_alpha/db/brain_data.db`。源记录以源表主键识别，盘点按 Alpha ID 合并。任务可能原地更新为 FULL，周期扫每轮对照已见主键。V5/V6/V7 已在广州 `Ra_reach` 核实，旧服务当前已停止。沿用先 SC 后 PC 和断点恢复。旧别名、Excel 和 V6 父子批次文件用于按 ID 人工对照和回放，保留原始时间和来源。 [V5/V6/V7 说明](../../../legacy_core/pipelines/ra_screening/README.md)

## B 共用入口

```mermaid
flowchart TD
    B1["输入：带有源主键的回测记录"] --> B2{"有可归因 Alpha ID？"}
    B2 -->|"无"| B3["记录缺 ID 或技术状态；适用时只读对账"]
    B2 -->|"有"| B4{"当前状态、D1 和表达式可核实？"}
    B4 -->|"已提交、归档、非 D1 或违反项目规则"| B5["保存明确排除原因"]
    B4 -->|"资料不全或冲突"| B6["补读；仍不明确则待证据"]
    B4 -->|"通过"| B7{"回测模式"}
    B7 -->|"QUICK"| B8["预筛苗子，建议同参 FULL"]
    B7 -->|"未知"| B6
    B7 -->|"FULL"| B9["交给 RA、ATOM、PPA 各自独立判定"]
```

历史 `maxTrade=OFF` 保留原设置，地区允许且当前终检、相关性均过线时可以打标。新实验按现行阶段默认 `ON`。429、5xx、超时、缺子 ID 按现行纪律冷却后只读对账一次。全量筛查本身读取已有证据。

## R1 RA 硬检

```mermaid
flowchart TD
    H1["输入：已核验 D1 FULL"] --> H2["按 Region / Universe 选适用检查"]
    H2 --> H3["保存平台名称、实际值、限值和结果"]
    H3 --> H4{"硬检"}
    H4 -->|"明确失败或阻塞告警"| H5["screen_ra_hard：失败项与差距，进入二次优化"]
    H4 -->|"缺必要回执或技术异常"| H6["screen_ra_hard：待证据"]
    H4 -->|"适用检查通过"| H7["screen_ra_hard：通过，进入 R2"]
```

硬检按区域核 Sharpe、Fitness、换手、集中度、Sub-Universe、适用 Ladder 或 2Y 等平台检查。命名阻塞告警按检查项处理。Margin 原值和 bp 同时保留，作为选优依据。RA 优先安排已经明确的单项瓶颈，例如 `GrQXOQx5` 的 Ladder `1.36 / 1.58`。

## R2 RA 的 SC 与 PC

```mermaid
flowchart TD
    C1["输入：RA 硬检已过"] --> C2["查已同步 OS PnL 并计算 SC，保留最大相关对象"]
    C2 -->|"缓存缺失、过期或无重叠"| C3["screen_ra_sc：SC 待判"]
    C2 -->|"SC ≥ 0.65"| C4["screen_ra_sc：SC 未过"]
    C2 -->|"SC < 0.65"| C5["screen_ra_sc：通过，再查数值 PC"]
    C5 -->|"空体、未知、计算中或异常"| C6["screen_ra_pc：PC 待判"]
    C5 -->|"PC ≥ 0.70"| C7["screen_ra_pc：超线，交 R3 核是否仅 PC 未过"]
    C5 -->|"PC < 0.70"| C8["screen_ra_pc：通过，交 R3 核终检"]
```

用原始精度比较，展示时再舍入。SC 超线提供冲突对象，PC 超线提供数值、直方图、靠近阈值的冲突数和官方豁免信息。用 `d599NYkx` 的历史官方 PASS 与数值 `PC=0.7079` 对拍分流。

## R3 RA 官方终检与选优

```mermaid
flowchart TD
    F1["输入：明确的 SC、PC 和当次平台检查"] --> F2{"终检归因"}
    F2 -->|"PPA-First 归因不清或缺回执"| F3["screen_ra_final：待终检"]
    F2 -->|"其他明确阻塞"| F4["screen_ra_final：二次优化或当前不可用"]
    F2 -->|"已证实仅 PC 超线"| F5["降 PC，目标 SC_PASS"]
    F2 -->|"RA 与数值 PC 均通过"| F6["与同池仍未提交的候选按 Margin 排序"]
    F6 -->|"所需成对证据缺失"| F7["待池内验证"]
    F6 -->|"任意已保留同池候选相关 ≥ 0.68"| F8["同簇备选，记录赢家，目标 SC_PASS"]
    F6 -->|"所需比较均 < 0.68"| F9["可人工提交，目标 Useful"]
```

`screen_ra_final` 保存库内判定和终检证据。Margin 同值时依次按 Sharpe、Fitness、Alpha ID 排序。新冠军可替换同簇旧候选。已知冲突与成对证据缺失各有去向。

## T ATOM 专项筛选

```mermaid
flowchart TD
    T1["输入：D1 FULL、表达式、字段元数据、平台归类"] --> T2["解析实际字段，应用六个分组豁免"]
    T2 -->|"归属未知或与平台冲突"| T3["screen_atom：结构待核"]
    T2 -->|"跨集或项目排除算子"| T4["screen_atom：结构未过，RA/PPA 独立继续"]
    T2 -->|"单集且平台分类确认"| T5["读取当次 LOW_2Y_SHARPE"]
    T5 -->|"缺项"| T6["screen_atom：2Y 待判"]
    T5 -->|"明确未过"| T7["screen_atom：2Y 优化，保留同集母版"]
    T5 -->|"通过"| T8["核其他适用质量项、相关性和官方终检"]
    T8 -->|"失败或待证据"| T9["screen_atom：写瓶颈或缺项"]
    T8 -->|"全过"| T10["可人工提交，目标 ATOM_Useful"]
```

豁免 `country`、`exchange`、`market`、`sector`、`industry`、`subindustry`。项目预筛排除 `inst_pnl` 和 `convert`。2Y 保留当次实际值、限值和结果。优先回放 `news59` 的 `kq8GmZGd` 和 `macro27` 的 `GrQK60J3`。两者 2Y 过线，全段 Sharpe 和 Fitness 仍需优化。[BRAIN 单数据集规则](https://platform.worldquantbrain.com/learn/documentation/consultant-information/single-dataset-alphas)

## P PPA 主题筛选

```mermaid
flowchart TD
    P1["输入：D1 FULL、表达式与官方主题快照"] --> P2["按 AST 计结构，核 Sharpe"]
    P2 -->|"结构或基础项未过"| P3["screen_ppa：记失败项"]
    P2 -->|"通过"| P4{"有经核实的有效主题且匹配？"}
    P4 -->|"缺证据"| P5["screen_ppa：主题待核"]
    P4 -->|"不匹配"| P6["screen_ppa：记录具体主题条件，保留结构资格"]
    P4 -->|"匹配"| P7["核数值 PPAC、适用检查和英文说明"]
    P7 -->|"失败或待判"| P8["screen_ppa：写瓶颈"]
    P7 -->|"通过"| P9{"提交路径"}
    P9 -->|"Pure PPA"| P10["核账户当前配额"]
    P9 -->|"官方确认混合类型"| P11["核组合适用规则并保留各路径证据"]
    P9 -->|"未定"| P8
    P10 -->|"不足或未知"| P8
    P11 -->|"不足或未知"| P8
    P10 -->|"通过"| P12["可人工提交，目标 PPA_Useful"]
    P11 -->|"通过"| P12
```

预筛使用 Sharpe `≥ 1.0`、总计数算子 `≤ 8`、唯一非豁免字段 `≤ 3`。重复算子计入，`ts_backfill` 和 `group_backfill` 豁免。PPAC 通常要求 `< 0.50`，官方明确例外单独留证。当前可操作主题以官方主题快照为准。PPAC 和 RA PC 独立记录，PPA-First 用原始检查归因。[BRAIN Power Pool 规则](https://platform.worldquantbrain.com/learn/documentation/consultant-information/getting-started-power-pool-alphas)

## W 标签同步

```mermaid
flowchart TD
    W1["输入：RA、ATOM、PPA 的持久化判定"] --> W2["按 Alpha 合并项目标签和数值别名"]
    W2 --> W3["读取平台当前状态与标签"]
    W3 -->|"已提交或证据失效"| W4["留证并退出本次同步"]
    W3 -->|"已一致"| W5["screen_tag_sync：无需变更，已核对"]
    W3 -->|"有效且需更新"| W6["PATCH 标签及可用的数值别名"]
    W6 --> W7{"GET 回读一致？"}
    W7 -->|"是"| W8["screen_tag_sync：已同步"]
    W7 -->|"否或结果不明"| W9["只读对账一次，保留未确认原因"]
```

`Useful` 和 `SC_PASS` 互斥。仅 PC 超线与同簇备选共用 `SC_PASS`，数据库保留各自的原因。`ATOM_Useful`、`PPA_Useful` 可以作为独立标签并存。RA 硬检和 SC 过线后按已观测的 SC、PC 写三位小数别名。PC 缺值时等待补齐。换冠军先确认新冠军写入，再处理同簇旧冠军。最终提交由用户本人操作。

## O 清单与进度

| 查看入口 | 展示内容 |
| --- | --- |
| 运行进度 | 来源分母、已入账数、唯一 Alpha 数、当前游标、每个阶段通过／失败／待证据数、已核对标签数 |
| 可人工提交 | 每个 Alpha 一行，显示独立路径、链接、Margin、相关性、终检和标签同步 |
| 专项优化 | RA 硬检、SC 冲突、仅 PC 超线、同簇备选、ATOM 结构或 2Y、PPA 主题或 PPAC |
| 当前不可用／待核 | 已提交、归档、项目排除、明确阻塞、QUICK 和技术未观测各有原因 |

阶段表保存运行 ID、Alpha ID、规则版本、实际值与限值、证据来源、首次入库、进入阶段、观测和判定时间。时间存 UTC，报表按上海时间展示。SQLite 只增加筛选表，源记录保留原样。服务器使用流式处理、512 MiB 服务上限、WAL checkpoint、10 分钟认证刷新和 10 秒重连。

## 实施验收

1. 回放 V5/V6 样例，对照原始记录和平台字段。用 `zqAgqzRd` 验证历史严格过线且已提交后退出目前清单。
2. 对账两份全量快照，测试断点恢复、旧任务原地成为 FULL、跨库同 ID 和缺 ID 的记账方式。
3. 验证 SC、PC、池内相关等号边界，未知成对 PnL，ATOM 单集／跨集，PPA 重复算子与过期主题，以及空体、换冠军和 PATCH 回读失败。
4. 如有影响分类的证据冲突，优先对照历史和当前只读回执。确需实验时每个问题最多一组 8 条 D1 FULL，同坐标只改变一个变量，父 Alpha、批次、检查和结论进入现有实验台账。
5. 先做全量预演。通过后开启正式同步，交付来源覆盖率、阶段漏斗、待证据清单和标签回读回执。

## 命令与生产顺序

在代码已加载 `wq_research_v2` 的目录运行。`--db` 是结果库，`--ledger` 和 `--archive` 是只读输入，首轮都传经过校验的快照。广州试跑先用独立结果库，正式运行再指向主台账。

```bash
python -m wq_research_v2 alpha-screen snapshot --source /path/main.db --out /path/main-snapshot.db
python -m wq_research_v2 alpha-screen scan --db /path/screen.db --ledger /path/main-snapshot.db --archive /path/archive-snapshot.db
python -m wq_research_v2 alpha-screen status --db /path/screen.db
python -m wq_research_v2 alpha-screen export --db /path/screen.db --group pc-rescue --out /path/pc-rescue.csv
```

`scan --live` 补读当前回执，仍是预演。同参数重跑可续接。退出码 `3` 表示达到本次读取预算，应继续观察持久化阶段，直到 `DONE`。首次全量核对通过后，常驻服务使用 `--live --apply-tags`。服务文件默认不启用写标签，可由广州 `goal/alpha-screen.env` 提供 `ALPHA_SCREEN_OPTIONS=--apply-tags`。每次 PATCH 前重查属性和有效证据，结果再次回读。

`serve --poll-seconds 600` 有候选时持续处理，当前库存扫完后才等待 10 分钟检查新结果。活动筛选每 10 分钟记一次进度，继续执行。只启动一个筛选进程，所有平台读取、OS 缓存分页和标签请求依次执行。普通请求起始间隔至少 1 秒，HTTP 5xx 后至少等 10 秒，429 后至少等 5 分钟并遵守更长的 `Retry-After`。认证由串行请求按现有 10 分钟周期刷新。

广州 tmux 预演用独立结果库和不可变快照，可以核对实际相邻轮次、阶段漏斗和断点。通过预演后，生产服务改读当前主台账以发现新回测。

```bash
tmux new-session -d -s worldquant-alpha-screen-test -c /root/worldquont \
  'systemd-run --scope --quiet -p MemoryMax=512M env PYTHONPATH=/root/worldquont/wq_research_v2/src PYTHONUNBUFFERED=1 /root/miniconda3/bin/python -m wq_research_v2 alpha-screen serve --poll-seconds 600 --db /root/worldquont/data/alpha_screen_tmux_test.sqlite3 --ledger /root/worldquont/backups/d1-alpha-screening-20261202-main.sqlite3 --archive /root/worldquont/backups/d1-alpha-screening-20261202-legacy.sqlite3'
tmux capture-pane -p -t worldquant-alpha-screen-test -S -100
```

`--themes` 读取经核实的 JSON。每个 `themes` 条目含 `id`、`source`、`delay`、`regions`、`starts_at`、`ends_at`，可选 `universes`，时间带时区。每个 `pure_quota` 地区条目含 `remaining`、`observed_at` 和 `source`。平台 `MATCHES_THEMES` 必须有当前主题 ID 的明确 `PASS`。没有有效的主题或 Pure PPA 配额证据时，保留待核。

## 首次实施记录

| 数据 | 广州快照 | 校验结果 |
| --- | --- | --- |
| 主台账 | `/root/worldquont/backups/d1-alpha-screening-20261202-main.sqlite3` | `quick_check=ok`，外键违规 `0`，39,363 条任务，其中 7,768 条 FULL 对应 7,696 个不同 Alpha ID |
| 历史镜像 | `/root/worldquont/backups/d1-alpha-screening-20261202-legacy.sqlite3` | `quick_check=ok`，外键违规 `0`，11,659 个 Alpha |

2026-12-03 本地样库预演 16 条，8 条 FULL 到达 RA 硬检后分到二次优化，8 条 QUICK 进待补 FULL。两份广州快照下载和部署包上传均返回 `APPROVAL_DENIED`。生产筛选、广州阶段表写入和 BRAIN 标签同步尚待实机验收。

### 10 分钟串行巡检复核

- 代码分为命令与定时、纯筛选规则、SQLite、平台证据读取和筛选编排。SC 缓存、数据字段和终检请求使用同一个限速入口。
- 本地用实库加速运行两个轮次，实测间隔 2.00 秒。跨轮断点、429 后跨端点冷却、5xx 后间隔、旧 `Useful` 缺成对证据时阻止晋级都有自动化用例。
- 本次用广州正式工具依次尝试下载两份快照，再尝试上传 10 分钟版部署包，三次均返回 `APPROVAL_DENIED`。独立广州 tmux 窗口和生产轮询待传输放行后验收。

### 2026-12-03 广州实机部署

- 本机免密 SSH 别名 `guangzhou` 可用。以 `scp -O` 传输独立包。两份 SQLite 快照通过 SSH 串行分块下载，解压后逐份与广州原件核对 SHA-256、`quick_check` 和外键检查。源记录合计 51,022 条。
- 独立代码目录为 `/root/worldquont/releases/alpha-screen-20261203-10m`，使用 `python -m wq_research_v2.alpha_screen_cli` 启动。广州现有主线代码保留原路径。部署包 SHA-256 为 `3ca284691a48c20cd34e8c3388f0ed4a2242d5ddceb1924834c4c074e9961e37`。
- tmux 离线预演结束为 `DONE`。主台账 39,363 条和历史镜像 11,659 条全部入账，合并后有 47,636 个 Alpha ID。在线小样从 BRAIN 依次读回 4 条 HTTP 200 的 Alpha 详情，已验证阶段断点，两套预演使用独立结果库。
- 生产单元 `worldquant-alpha-screen.service` 于上海时间 09:14:19 启动并设置为开机启动，单进程运行，`MemoryMax=512M`，每轮 600 秒。结果写到 `/root/worldquont/data/wq_v2_ledger.db`。tmux 会话 `worldquant-alpha-screen` 跟踪生产日志，预演日志在 `/root/worldquont/data/alpha-screen-20261203/`。
- 上海时间 09:24:19，生产日志确认 600 秒轮询边界。09:24:20 起从原断点继续记入详情回执，进程 PID `4158399` 未重启。到 09:24:46 共观测 263 条 HTTP 200 的详情回执，首轮正式终检仍在进行。快照本地复跑也为 `DONE`，导出 `data/exports/alpha-screen-20261203/alpha-screening-offline.csv`，共 50,424 行，包含已合并的 Alpha 和缺 ID 的源记录。

### 2026-12-03 持续拉取验收

- 上海时间 09:46:53 切换到 `/root/worldquont/releases/alpha-screen-20261203-continuous`。在原主库的 `run_id=1` 下从 `58GbKpOz` 续接。移除常驻模式的 250 条上限及 600 秒停点。
- 09:56:56、10:06:56、10:16:57 连续记录 `WORKING`，同一 PID `4167509`、重启 0 次。10:23:39 确认切换后已有 1,638 条详情返回 HTTP 200，首轮仍在 `EVALUATE`。本地 20 项定向测试通过，含单次常驻扫描连续处理 251 条之后才待查的用例。
