# 工作流细节（wq-alpha-campaign）

本文是 `SKILL.md` 的执行层展开。阈值与硬约束以 `AGENTS.md` 和当轮 `goal/run_config.json` 为准；本文只写流程、算法与操作边界。

## 1. 分波 FULL 回测编排

### 1.1 批次设计约束

- 先校验再提交：每条表达式及 settings 先过 ExprValidator；任一 INVALID 先修再发。Wave 6B 曾因 `ts_decay_linear(group_rank(...))` 触发 WL13229 的 `dense=false` 陷阱整批被拒，改为 `group_zscore` 后通过。
- 批大小：USA/EUR/ASI 常规每批 4–8 条；GLB 严格每批不超过 4 条、单一 Universe、最多加载 1–2 个数据集（OOM 实证见第 7 节）。
- 槽位：并发批数不超过 `goal/run_config.json` 与 `AGENTS.md` 允许的并发上限（1470435d 实跑为 4 槽）。
- 单批单宇宙：不混装多个 Universe；避免同批加载多个 VECTOR 大数据集。
- Payload 固定项：type=REGULAR，instrumentType=EQUITY，delay=1，pasteurization=ON，unitHandling=VERIFY，nanHandling 按字段稀疏度默认 OFF（稀疏事件字段可单轴测 ON），language=FASTEXPR，visualization=False，testPeriod=P0Y0M，maxTrade 按阶段规则（Stage 2 及以上 通常 ON；Stage 1–2 按 AGENTS.md）。
- 合规：只用当前合法算子白名单；类别数不超过 2；满足 `lambda_max <= 1` 与 AGENTS.md 的其他硬约束。

### 1.2 执行循环

1. 批量 `POST /simulations`（多 payload 一次提交），记录 `Location`。
2. 轮询 `GET Location`：读取 `status`；`COMPLETE / WARNING / ERROR / FAIL` 为终态；遵守 `Retry-After`。
3. 终态后逐个 `GET children`，再读 simulation 与 alpha details：settings、`is.sharpe / fitness / turnover / returns / margin`、`checks`、`MATCHES_PYRAMID` 的 effective 与 pyramids、`regular.code`。
4. 落盘 `waveN_results.json`：batch、status、loc、elapsed、results[]（label、sim_status、alpha_id、region、universe、neutralization、decay、expr、sharpe、fitness、turnover、returns、margin、pyramids、effective、fails、warns、message）。
5. ERROR/TIMEOUT 的子项不是 0 分因子，记为错误或未观测，不进入 SC/PC 流程。

### 1.3 每批超时预算

- 默认单批预算 420–480s（Wave 20/21 使用 420s/480s 与 420s）。
- 超时返回 TIMEOUT 时不重发；后续只读 GET 回查 Location。若回查已 COMPLETE，按正常结果回收（Wave 20 `ASI_HIGH_MARGIN_DIV` 在 420s 超时后回查为 COMPLETE）。
- 整波轮询任务长时间无进展且用户明确说跳过时，取消轮询，保留已完成批次，继续后续流程（Wave 7：3/4 批分别在 138.3s、187.3s、304.8s 完成，`EUR_ZERO_OS_INST_M354` 超过 360s 仍未完成；用户第 343 步说「跳过它，太久了也」，随后取消 task-337 并只读回收已完成 3 批）。

### 1.4 Wave 发现触发条件

上一波回收后，命中任一条件即设计下一波，并把触发依据写入 wave 记录：

1. PC 临界：0-FAIL 且 `0.70 <= max <= 0.78`、`ge70 <= 10`，具备单轴救援空间。例：Wave 23 后回收出 3 条 PC 0.7025 / 0.7049 / 0.7125（均 ge70=1）的种子，触发 Wave 24；Wave 24 发现 `signed_power(..., 2.5)` 配 d=12/t=0.10 可把 PC 压低约 0.095，触发 Wave 25；Wave 25 观察到幂次每提高 0.5 约降 PC 0.05，触发 Wave 26。
2. SC 临界：0-FAIL 但 full 或 4Y SC 超过 0.60。例：Wave 22 `2rXQgLRP` SC=0.610/0.662，直接触发 Wave 23 的 SC 修复批（signed_power、vector_neut、FAST、SW-02）。
3. 单一失败项且指标有富余：IS_LADDER_SHARPE、LOW_FITNESS、LOW_SUB_UNIVERSE_SHARPE、LOW_ASI_JPN_SHARPE、LOW_ROBUST_UNIVERSE、LOW_GLB_EMEA/AMER/APAC、CONCENTRATED_WEIGHT 之一失败，但 Sharpe/Margin 有余量，可做单轴修复。
4. 新机制在单坐标出强种子：新字段族、换层、中性化、分布塑形或融合骨架出现 0-FAIL 或高 Margin/低相关，立即在同一字段族做窄轴外推。
5. 用户目标变化：补地区席位、冲整体 Margin、扩席位数量、ARC 可跑性等，以当轮用户消息为准。
6. 新字段/新数据集证据：小样本确认的 `group_backfill`、FAST、CROWDING、60day_ohlcv_img × fnd44、signed_power 等进入下一波扩展。

不触发下一波的情形：只有无失败项定位的参数微调；或当前波未排空（必须 0 在途才能进入 PC）。

## 2. 停机/恢复服务流程概念

- 适用：后台调度守护进程或定时任务与本轮共享模拟槽时。
- 开工：
  1. 读 `goal/run_config.json` 与 `AGENTS.md`，确认服务/调度地位及授权要求；只读查看服务状态。
  2. 若服务在跑且本轮需要独占模拟槽或 PC，先取得当轮用户授权；停止对应服务并确认 `inactive`，记录服务名与时间。
  3. 确认在途模拟排空为 0 后再开始 PC。
- 收尾：
  1. 先把服务恢复到开工前状态（或用户明确要求的状态），确认 `active (running)` 与进程存在。
  2. 若用户明确要求「完成后启动任务 8 / 运行 ARC」，照做并回报状态；否则不擅自改服务。
- 不硬编码服务名、主机或 PID；以 `goal/run_config.json`、`AGENTS.md` 和当轮现场为准。
- 服务停启不等于提交授权；本流程不调用 `/submit`，也不修改平台提交计划。

## 3. 独占 PC 互斥规则（引用 AGENTS.md）

- 互斥集合：PC 查询、`/simulations`、`/check` 与 `/submit` 互斥（见 `AGENTS.md`）。
- PC 前必须排空本地与广州模拟任务；同一时刻只允许 1 个 PC 候选查询在跑（`max_slots=1`）。
- 窗口：PC 可查时段以 `goal/run_config.json` 与 `AGENTS.md` 为准；当轮用户明确豁免时按用户指令执行（1470435d 第 169 步用户原话：「PC查询不限制时间，当前就你在回测，方向运行」），旧会话豁免不继承。
- 查询方式：
  1. `GET /alphas/{id}/correlations/prod`；首次 GET 触发异步计算。
  2. 200 且 body 非空：取 `max`、`min`、`records`（桶 [min,max,count]），统计 `ge70`、`ge80`。
  3. 200 空 body：`PENDING_PC_COMPUTING`，按 `Retry-After` 等待重查；不得判通过或失败（可参考 `scripts/tools/corr_map.py`、`scripts/tools/poll_corr.py` 的读法）。
  4. 429：按 `Retry-After` 退避，不并发重试。
  5. 单条预算 120–240s；超时标 PENDING/超时，跳到下一条。
- 判定：`max < 0.70` 且 `ge70 == 0` 为通过（叠加当前 `AGENTS.md` 门槛）；`0.70 <= max <= 0.78` 且 `ge70 <= 10` 可留作单轴救援（如 `3qkgpn6z` 0.7411/ge70=1、`npeYGqPM` 0.7049/ge70=1）；`ge70` 大（如 22–969）或 max>0.80 直接止损。
- 失败/异常：HTTP 400（如 ARC 父本查 PC 曾出现）先核对是否应查 RA_CHILD；5xx 重试一次；仍失败记未观测。
- 严禁把 PENDING、429、超时、空 200 当通过；严禁在 PC 查询进行中启动 simulations 或 /check。

## 4. 两两 `.diff()` 相关计算方法

- 目的：用日频 PnL 变化衡量候选之间、候选与已锁定席位/当前 OS 池的独立性，避免累计 PnL 相关的伪高相关。
- 输入：每条 Alpha 的 PnL 序列（日期、累计 PnL），来自最新 OS 池缓存（如 `data/sc_cache_v2/os_pnl_cache.db`）或 wave 回传 PnL。
- 步骤：
  1. 日度化：对累计 PnL 做 `.diff().dropna()`（首日丢弃）；日期统一并排序。
  2. 对齐：两序列按共同日期 inner join；候选对 OS 池要求共同样本至少 200 天（近 4 年窗口至少 150 天可作辅助）；不足则跳过并记录。
  3. 清洗：剔除 NaN/Inf；任一侧标准差为 0 跳过。
  4. 计算 Pearson 相关（日频变化）；对每条候选计算 full 窗口最大相关与近 4 年窗口最大相关，取 `SC = max(full, 4Y)`（按当前项目口径），记录命中的 ID。
  5. 与已锁定席位逐条算 `max_locked`；波内候选做两两矩阵；同族阈值（如 >0.60 同族只留 1 条）以当前 `AGENTS.md` 与当轮规则为准。
- 输出：候选表（SC full / SC 4Y / 命中 ID / max_locked / 命中 ID）、两两矩阵、DROP 列表与原因。
- 注意：不同池版本、不同样本窗口的相关不可直接比较；每次重算记录池日期与池大小（写进本次结果文件，不写死进 Skill）。跨区因子天然近正交（历史观察跨区两两约 -0.16 至 0.06，仅作经验提示，需复验）。

## 5. 打标与互换备选保留原则

- 通过者（当前门槛：0-FAIL、SC 不超过 0.60、池内正交低于 0.68、PC 低于 0.70、类别不超过 2、有效 Pyramid）按当轮授权 PATCH `Useful` 并命名 `SC 0.xxx PC 0.xxx`（PPA 用 `PPA_Useful`）。
- PC 不低于 0.70 的 runner-up，或通过 PC 但同簇已有更优者，标 `SC_PASS`；历史 0.60 至 0.70 SC 且 PC 低于 0.70 的归 `SC60_BACKUP`（兜底，按 `AGENTS.md`）。
- 互换备选：同族及跨族低相关、高 Margin、可替换的备选全部保留并写明替换关系与边际变化。例：`88Erm8OX`（ASI FAST，10.0bp，PC=0.6464，与 `wp2X6dKx` 相关 0.2257）可替换 `pwMQJWPv`（7.3bp，两者相关 0.738），用于提高 Margin 并降低 ASI 内部相关；`QPNjMrVW`（EUR RAM sp3.5，32.3bp，PC=0.664）作为 `gJgK6q9O` 同族次优保留。
- 排序优先：按当轮用户目标（如整体 Margin、主题倍率、地区覆盖、Double-2 潜力）排序；不要因单一低指标丢掉整体更优组合。
- 标签只用于检索与排序，不替代当前 checks/SC/PC/类别资格证据。
- PATCH 失败（如 HTTP 400）记录并重试一次；不要因标签失败把 Alpha 当不可交。

## 6. 超时跳过与重试规则

- 单批预算 420–480s；超时等于暂停等待，不重发。
- 整任务无进展（如 360s 系统提示仍未完成）且用户明确说跳过时，取消轮询任务，只读回收已完成批次，继续其他批次。
- 重试上限：
  - 平台瞬态错误（429/5xx/网络）：只读重试最多 1 次；仍失败标 `RESULTS_UNOBSERVED`（`AGENTS.md`）。
  - 明确未提交（POST 失败且无 Location）：可重发一次。
  - 已取得 Location 的批次：只读 GET，不重发。
- PC 单条 120–240s；超时记 PENDING，不阻塞整轮。
- 被跳过的候选/批次在收尾时列入未观测/未决清单，不写成无效。

## 7. OOM 防护与批次拆分

- 证据：Wave 1 `GLB_B2`（6 条、跨 Universe/多数据集）6/6 返回 `Your simulation probably took too much resources`；Wave 6 `GLB_THEME_BLUE1`、`GLB_THEME_BLUE2`（各 6 条、同批加载 4–6 个数据集）6/6 均为 ERROR。
- 修复：Wave 6B/6C 改为单一 Universe、每批不超过 4 条、最多 1–2 个数据集（尤其避免多 VECTOR 集混装），后续 GLB 批次均为 COMPLETE。
- 执行顺序：先按 Universe 与数据集分组拆批，再校验表达式，最后提交；同批内不混装多个 Universe。
- 出现 OOM 的处理：不重发同 payload；拆成更小、单宇宙、少数据集的批次后重跑；原 ERROR 子项标为环境错误而非策略失败。
