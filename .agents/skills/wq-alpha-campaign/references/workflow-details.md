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
7. 分层信号：`PC_RESCUE` / `1-FAIL` / `0-FAIL` 提质分层（见第 8–9 节）；高收益近线（高 Margin、仅差一项）与未点亮金字塔优先分配精修轮次与预算。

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
- 窗口硬边界：PC 查询避开 `13:00–15:59 CST`；提交与批 `/check` 仅 `20:00–12:45 CST`（以当轮 `goal/run_config.json` 与 `AGENTS.md` 为准）。当轮用户明确豁免时按当轮原话执行并记录时间；旧会话豁免不继承。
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
- PnL 分段补拉与本地持久化：
  1. 拉取失败、截断、429/5xx 或超时：按日期区间分段补拉，记录已成功区间，只补缺口；遵守 `Retry-After`；仍失败段标未观测，不当 0。
  2. 成功后本地持久化日频 PnL（OS 池与候选 pnl_series），键含 Alpha ID、池日期与窗口；增量更新，避免每次全量重拉。
  3. 每次重算记录池日期与池大小（写入结果文件，不写死进 Skill）；SC 与两两相关一律基于本地持久化日频 PnL 重算，不沿用旧标签。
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

## 8. 先减后加 SOP（R1→R4，单因子 4 轮制）

原则：先做减法找真信号，再做精准加法；**严格 A/B 单轴对照**——固定母本，一次只改一轴，合并变体必须拆解归因；同族邻近变体只算 1 次独立证据。

| 轮 | 主题 | 动作要点 |
|---|---|---|
| R1 | 减法剥离（冗余/中性化/decay） | 剥离保序冗余（如 `quantile` 内的 `rank`/`zscore`/单调 `signed_power`）、过强嵌套与过度平滑；中性化与 decay 做减法扫频；逐项确认哪层真正贡献指标 |
| R2 | 非线性/平滑 | 在精简母本上加 `signed_power`、`quantile(gaussian)`、`tail`、`hump`、`ts_decay_linear`；换手控制只包在有界信号外层（`quantile(gaussian)`/`tail`/`signed_power`），严禁包在 `quantile(cauchy)` 外层 |
| R3 | 换腿/残差 | 换字段腿、换中性化、换层（SW-01..SW-10）、`vector_neut`/`subtract` 残差化；单轴替换并留母本对照 |
| R4 | 组合冲刺 | 仅在 R1–R3 留下稳定强腿后做严格 ≤2 类融合（`min`/`max`/`divide`/`subtract`/`vector_neut`）；禁用 `+`、`*`、`add`、`multiply`、`trade_when` |

- 轮次预算：每轮不超过 3 个方向 × 6–8 个变体；记录 `R1/4`…`R4/4`；**满 4 轮或连续两轮无改善即止损**，不无限堆变体。
- 每轮保留母本，记录 A/B 前后指标（Sharpe、Fitness、Margin、TVR、SC、PC、checks、金字塔）；合并变体必须另做单轴拆解才可归因。
- SC 前置：算完 SC 立即回写 name/tag，SC 降不下来直接放弃，避免重复计算。

## 9. 三档分层、优先级与 1-FIX 单轴菜单

| 档位 | 入档条件 | 首选动作 | 止损/退出 |
|---|---|---|---|
| `PC_RESCUE` | 0-FAIL 且 SC 合格；PC 临界（如 0.70 ≤ max ≤ 0.78 且 ge70 小）或高收益近线 | R1→R2 单轴减压：`signed_power` 提幂、`quantile(gaussian)`、换中性化、SW-02 换层；再 R3 换腿/残差 | `ge70` 大或 max>0.80；或 R1→R2 两轮无改善 |
| `1-FAIL` | 仅 1 项 check 失败且其余指标有余量 | 1-FIX 单轴精准菜单（每因子只改 1 个杠杆） | 换 2 个杠杆仍失败或触发新失败 |
| `0-FAIL` 提质 | 0-FAIL 且 0-BLOCK_WARN（阻塞 Warning 视同 FAIL） | 向 Double-2/高 Margin/未点亮金字塔/更低相关提质，仍走先减后加 | 提质导致 0-FAIL 丢失则回退母本 |

优先级：高收益近线（高 Margin、仅差一项）与未点亮金字塔（按平台当前金字塔分布实时读取，不写死名单）优先；同层内先做能直接转 PC 的候选。

### 1-FIX 菜单（仅差 1 项检查，每次只改一个杠杆）

| 杠杆 | 典型适用 | 操作要点 | 风险/反例 |
|---|---|---|---|
| adv20 门控 | 子池、稳健、流动性相关 FAIL | 用 `if_else`/`bucket`/`densify` 对低流动性段做门控（不用乘性/加性运算） | 门控过严压 Sharpe；需单轴对照 |
| 换 universe | 子区/阶梯/覆盖相关 FAIL | 先单测池作用，再决定换池 | `O0MKo82R` 迁 TOP2000 加幂次反失败 |
| 换中性化 | PC/SC/子区相关 FAIL | STATISTICAL/RAM/FAST/COUNTRY/SUBINDUSTRY 单轴切换 | 同区不同腿方向可相反，必须实测 |
| ATOM→RA | 单集检查不对称或阶梯/2Y FAIL | 单集拼第 2 类转多集 RA（≤2 类） | 先按当前平台文档复核 ATOM/RA 检查项不对称 |
| 换层 | 信号位置/换手/子区 FAIL | SW-01..SW-10 单次换位 | 多轴换层无法归因 |

纪律：每因子一次只改一个杠杆，保留母本；一次未过即记录，不叠加多轴；同族多胞不作为多次独立验证计数。

## 10. 15 分钟巡检与 JobOS 优先

- 巡检节奏：批次在跑时每 15 分钟汇总一次（各批状态、完成/失败/在途数、耗时、预算余量）；**批次完成即自动汇总该批并落盘**，不等整波。
- 异常处理：超时先只读回查 Location；429/5xx 只读重试最多 1 次；OOM 拆成单宇宙、小批、少数据集；仍无观测标 `RESULTS_UNOBSERVED`；异常一律回到正常分流逻辑，不临场盲目重发。
- JobOS 优先：作业提交、轮询、PC/提交窗口让位与平台 activity 账实对账优先走 JobOS；JobOS 不可用或用户另行指示时才直接调用，并记录 JobOS 任务 ID 与结果映射。
- 交付与预算纪律：每波条数上限、0 在途才能进 PC、独占单槽 PC；不并发 PC，不在禁窗调 PC。

## 11. 硬边界：时段、只读与凭证

- PC 查询避开 `13:00–15:59 CST`；提交与批 `/check` 仅 `20:00–12:45 CST`（以当轮 `goal/run_config.json` 与 `AGENTS.md` 为准，旧会话豁免不继承）。
- 默认只读：不提交、不触碰 OS、不写平台标签，除非当轮明确授权。
- **严禁读取/打印 `Password/`** 或凭证配置；凭证只由环境/配置注入；日志、回执、结果文件统一脱敏。
- 算子口径：项目只禁 `+`、`*`、`add`、`multiply`、`trade_when`；`/`（`divide`）不是禁用算子，方向反转用 `reverse`。
