# 开工前自检清单与情况判断分支（wq-alpha-campaign）

本文配合 `SKILL.md` 的 Step 2–Step 7 使用。每轮开工前逐项填写：每项必须打勾并填具体数量或覆盖率，空项视为本轮自检未完成。案例证据均来自会话 `1470435d-5dfa-4917-9bb6-573cca9c4fdb`（2026-12-17/18）原始 transcript、Wave 脚本/结果与 `docs/agents/OPTIMIZATION_LEDGER.json`，是历史快照，不代表当前平台状态。

## 1. 开工前强制自检清单

### 1.1 算子覆盖（全部合法算子）

- [ ] 合法算子覆盖数：____ / 81；未覆盖算子清单与原因：____；证据文件：____
- [ ] 合法白名单核对：只用当前白名单算子；无 `AGENTS.md` 禁止语法；`lambda_max <= 1`；每条过 ExprValidator。
- [ ] 数据处理 / 缺失 / 时效算子（逐项填本轮尝试数）：
  - `ts_backfill` ____；`group_backfill` ____；`pasteurize` ____；`is_nan` ____；`ts_count_nans` ____；`last_diff_value` ____；`days_from_last_change` ____；`kth_element` ____。
- [ ] VECTOR 算子（仅对真多值 VECTOR 集；逐项填数）：`vec_avg` ____；`vec_stddev` ____；`vec_range` ____；`vec_max` ____；`vec_min` ____；`vec_count` ____；`vec_sum` ____；已排除的伪单值向量集：____。
- [ ] 时序 / 回归 / 动力学算子（逐项填数）：`ts_regression` ____；`ts_corr` ____；`ts_covariance` ____；`ts_arg_max`/`ts_arg_min` ____；`ts_max_diff` ____；`ts_returns` ____；`ts_kurtosis` ____；`ts_std_dev` ____；`ts_scale` ____；`ts_step` ____；`ts_ir` ____；`ts_delta` ____；`ts_zscore` ____；`ts_rank` ____；`ts_decay_linear` ____；`ts_mean`/`ts_sum` ____。
- [ ] 分组 / 截面 / 融合算子（逐项填数）：`group_mean`（3 参数）____；`group_std_dev` ____；`group_sum` ____；`group_count` ____；`vector_neut` ____；`subtract` ____；`divide` ____；`max` ____；`min` ____；`if_else` ____；逻辑/比较算子 ____；`bucket` ____；`densify` ____；`group_zscore`/`group_rank`/`group_neutralize`/`group_scale` ____；`rank`/`zscore`/`normalize`/`winsorize` ____；`reverse`/`abs`/`log`/`sqrt`/`power`/`sign` ____。
- [ ] 分布 / 换手算子（逐项填数）：`quantile`（gaussian）____；`quantile`（cauchy）____；`tail` ____；`signed_power` ____；`scale` ____；`hump` ____；`ts_target_tvr_decay` ____；`ts_target_tvr_hump` ____。
- [ ] 本轮新试算子数：____；仍为 0 次的算子及本轮不做的理由：____。

### 1.2 换层自检

- [ ] 8 层作用域（L0 原始/向量、L1 缺失时效、L2 尺度分布、L3 静态/动态分组、L4 时序、L5 交互正交、L6 门控与换手、L7 平台设置）每层是否试过位置交换：____
- [ ] 10 种换层尝试数：SW-01 `ts_delta(group_zscore)` ____；SW-02 `ts_zscore(group_rank)` ____；SW-03 `ts_decay_linear(group_zscore)` ____；SW-04 `ts_ir(group_neutralize)` ____；SW-05 `group_zscore(winsorize)` ____；SW-06 `group_zscore(signed_power)` ____；SW-07 `group_backfill` ____；SW-08 后置 `ts_decay_linear(min(...))` ____；SW-09 动态分桶 ____；SW-10 内嵌 `vector_neut` ____。
- [ ] 外层分组内层时序 与 外层时序内层分组 的本轮覆盖数：____；本轮换层候选数：____。
- [ ] `ts_decay_linear` 内是否误套未配 `dense=true` 的 `rank`/`group_rank`（WL13229 陷阱）：____（是/否）；处理：____。

### 1.3 全新骨架与发散想法

- [ ] 本轮全新骨架数（非参数微调）：____；逐个列名：____。应覆盖 8 条正交思路中的至少 3 类：向量分歧/关注度、事件新鲜度/缺失度、换层相对轨迹、期限结构/波动缩放、几何正交/回归、动态分组/机制切换、行业溢出/非对称、非 `min` 融合。
- [ ] 发散想法总数：____；按 8 条思路分别填：① 向量分歧 ____；② 事件时效/缺失 ____；③ 换层轨迹 ____；④ 期限/波动 ____；⑤ 正交/回归 ____；⑥ 动态分组/机制 ____；⑦ 行业溢出/非对称 ____；⑧ 蓝海字段/新集 ____。
- [ ] 想法转化为表达式数：____；通过 ExprValidator 数：____；进入 FULL 数：____。
- [ ] 是否只围绕单一母本做参数微调：____（是/否）；若是，本轮补充的独立骨架数：____。

### 1.4 数据字段覆盖

- [ ] 本轮覆盖 Region/Universe/Dataset/字段数：____；相对上轮新增字段数：____。
- [ ] 0-OS 蓝海集尝试数：____；未测字段原因：____。
- [ ] 字段核对：类型（MATRIX/VECTOR/GROUP）、coverage/dateCoverage、alphaCount、是否真多值 VECTOR、是否命中 trap field patterns（见 `wq_research_v2/config` 与 `AGENTS.md`）。逐项结果：____。
- [ ] 同数据集近义字段是否被当作独立 Idea 计数：____（是/否）；若合并，实际独立 Idea 数：____。

### 1.5 中性化谱系（逐项填本轮尝试数）

- [ ] `REVERSION_AND_MOMENTUM`（RAM）：____
- [ ] `STATISTICAL`：____
- [ ] `FAST`：____
- [ ] `CROWDING`：____
- [ ] `COUNTRY`（多国区）：____
- [ ] `SLOW`：____
- [ ] `SLOW_AND_FAST`：____
- [ ] `SUBINDUSTRY`（基线）：____
- [ ] 对照项：`INDUSTRY` ____；`SECTOR` ____；`MARKET` ____；`NONE` ____。
- [ ] 覆盖谱系：____ / 12；本轮因中性化改变而 SC/PC 明显变化的候选与数值：____。

### 1.6 设置层（decay / truncation / universe / 开关）

- [ ] decay 扫频：`{0, 5, 10, 12, 15, 20}` 中本轮尝试值：____；至少连续 3 点无断崖验证：____（候选 ID 与数值：____）。
- [ ] truncation 扫频：`{0.04, 0.06, 0.08, 0.10}` 尝试值：____；当前最佳：____。
- [ ] Universe 覆盖：本区可跑池已测：____；未测池及原因：____（可用池以当前平台 options 与 `goal/run_config.json` 为准，不在此写死）。
- [ ] maxTrade：Stage 2 及以上 是否 ON：____；Stage 1–2 是否符合阶段规则：____。
- [ ] pasteurization：默认 ON；是否单轴测过 OFF：____。
- [ ] nanHandling：稀疏事件/低覆盖字段是否测过 ON：____。

### 1.7 方向、分布塑形、融合、动态换手、合规

- [ ] 信号方向/取反：`reverse` 与正负方向是否都试过：____；**CHN 永久不回测、直接排除**（亦不花精力核对 CHN 阈值冲突）。
- [ ] 分布塑形尝试数：`quantile(gaussian)` ____；`quantile(cauchy)` ____；`tail` ____；`signed_power` ____；`scale` ____；`winsorize` ____；`normalize` ____；是否检查保序变换放在 `quantile` 前导致冗余（INEFF-92）：____。
- [ ] 融合骨架尝试数：`min` ____；`max` ____；`subtract` ____；`divide` ____；`vector_neut` ____；`group_backfill 配 group_zscore` ____；`bucket` 配 `densify` ____；`if_else` ____；SW-02 ____；SW-07 ____；是否已摆脱单一 `min`：____。
- [ ] 动态换手尝试数：`ts_target_tvr_decay` ____；`ts_target_tvr_hump` ____；`hump` ____；是否只包在有界信号（gaussian/tail/signed_power）外层：____；`target_tvr` 尝试值：____；是否避开 cauchy 外层与 ASI 0.04：____。
- [ ] 类别与合规：每条有效类别数不超过 2：____；GLB 是否只在主题 opt-in 或用户要求时跑：____；全部过 ExprValidator：____；`lambda_max <= 1`：____；无禁用语法（只禁 `+`、`*`、`add`、`multiply`、`trade_when`；`/` 不是禁用算子）：____；未读取/打印 `Password/`：____。
- [ ] 本轮 consult 调用：____ 次；被否决的规则/原因：____；标记为待复验的边界：____。

## 2. 情况判断与处理分支表

> 阈值以当前 `AGENTS.md` 与 `goal/run_config.json` 为准；下方指标为会话 1470435d 历史快照，用于说明前后变化，不是当前状态。

### 2.1 PC 不低于 0.70

| 触发条件 | 处理动作（按序，单轴） | 真实案例与前后指标（1470435d） |
|---|---|---|
| `0.70 <= max <= 0.78` 且 `ge70 <= 10` | 1) 加 `signed_power` 幂次（先提高 0.5 一档）；2) 换中性化（STATISTICAL / RAM / COUNTRY / FAST）；3) SW-02 换层；4) 加 `quantile(gaussian)` 或 `vector_neut`；5) 加第二正交类别/腿 | `3qkgpn6z`（EUR/TOP2500, STATISTICAL d=5, t=0.08）：S=1.98 F=1.09 M=11.9bp, SC=0.402, PC=0.7411 ge70=1 → `1YlLY8LX`（sp3.5, d=15, t=0.10）：PC=0.5445 ge70=0, M=16.0bp, SC=0.218。`d53ebpWK`（EUR, RAM d=10, t=0.08）：S=1.70 F=1.13 M=22.8bp, SC=0.589, PC=0.8335 ge70=12 → `gJgK6q9O`（RAM sp4.0, d=15, t=0.10）：S=1.63 F=1.42 M=33.4bp, SC=0.355/0.395, PC=0.6323 ge70=0（PC −0.2012） |
| 换中性化与分布塑形可整体翻盘 | 先查单腿是否高拥挤；切 STATISTICAL/COUNTRY/FAST 并配合 `quantile(gaussian)` 或 `signed_power` | `pwMQJWPv`（ASI pv60r × oth436_divyld，原 COUNTRY）：PC=0.8195 ge70=146 → 改 STATISTICAL 配 quantile(gaussian)：PC=0.5569 ge70=0, S=2.63 F=1.52 M=7.3bp, SC=0.206 |
| `ge70` 大（>10，尤其 >50）或 max>0.80 | 直接止损，换字段族或重建双腿；不在单腿调参上继续消耗 PC 额度 | `WjoK9eRj` PC=0.7953 ge70=871；`0mRzbmRq` PC=0.811 ge70=341；`GrGWWAKo` PC=0.802 ge70=56；`npNaKe6l` PC=0.8002 ge70=77；RA 重建的 `omJAbAlm` 仍 PC=0.7989 ge70=186 |
| 临界差 0.0025–0.0125（ge70=1） | 保留标 `SC_PASS`；用下一波做单轴救援或换字段，不直接占席位 | `npeYGqPM` 18.6bp PC=0.7049 ge70=1；`0mN9JGxK` 15.6bp PC=0.7025 ge70=1；`N1JqZAwp` 20.4bp PC=0.7125 ge70=1；换字段后 `akQMmzx2`（fnd44_fscore）PC=0.6987 ge70=0, S=1.75 F=1.34 M=13.0bp, SC=0.471 |

### 2.2 SC 偏高（full 或近 4 年窗口超过 0.60）

| 触发条件 | 处理动作（按序，单轴） | 真实案例与前后指标（1470435d） |
|---|---|---|
| 0-FAIL 但 SC 超线 | 先分清是 full 还是 4Y 超线；换中性化（FAST/STATISTICAL）、加 `signed_power`、`vector_neut`、换腿或 SW-02 换层；同步核对池内正交 | `2rXQgLRP`（EUR, CROWDING 配 ts_target_tvr_hump(0.05)）：S=1.97 F=1.40 TVR=4.0% M=31.9bp, 0-FAIL, SC=0.610/0.662 → DROP；其 sp2.0 子代 `XgvP0NN8`：S=1.94 F=1.51 M=39.4bp, SC=0.546/0.609（4Y 仍超线）→ DROP；`GrKYRQXO`（vector_neut 配 CROWDING）：S=1.97 F=1.39 M=31.7bp, SC=0.610/0.664 → DROP |
| 换中性化有效 | 优先 FAST 或 STATISTICAL，配合有界信号 | `mL0JvKK1`（EUR, FAST）：S=2.49 F=1.91 TVR=4.8% M=30.8bp, SC=0.436/0.514 → PASS；同波 `9qdbnGdq`（SW-02 配 CROWDING）：S=1.90 F=1.30 M=28.3bp, SC=0.514/0.567，与 `mL0JvKK1` 两两相关 0.555 |
| 连续 2 次单轴仍 4Y 超线 | 止损，不进入 PC | 同上 `XgvP0NN8`、`GrKYRQXO` |

### 2.3 Margin 偏低

| 触发条件 | 处理动作（按序，单轴） | 真实案例与前后指标（1470435d） |
|---|---|---|
| 0-FAIL 但 Margin 低于当轮目标 | 先看换手是否低于 Fitness 拐点 0.125：高于拐点优先降换手（decay、ts_target_tvr_decay/hump 包有界信号、hump）；低于拐点则改提收益率绝对值（truncation、放宽中性化、tail、signed_power、FAST） | `pwMQJWPv`（ASI STATISTICAL）：S=2.63 F=1.52 M=7.3bp, SC=0.206, PC=0.5569 → 同族 `88Erm8OX`（FAST、sp1.6、d=12、t=0.10）：S=1.96 F=1.22 M=10.0bp, SC=0.264, PC=0.6464 ge70=0；与 `wp2X6dKx` 相关 0.2257（`pwMQJWPv` 为 0.3420） |
| 有界信号外加换手控制有效 | 只在 `quantile(gaussian)` / `tail` / `signed_power` 外层使用换手控制 | `3qkgpn6z` M=11.9bp → `d53gJE6J`（gaussian 配 th5）：S=2.01 F=1.11 TVR=5.3% M=14.3bp, 0-FAIL；`6Xo36aLP`（sp1.5）：S=1.96 F=1.13 TVR=6.2% M=13.5bp, 0-FAIL |
| 提 Margin 触发其他失败 | 停止该轴，回到单轴基线；不因单指标牺牲交付资格 | `rKNEMQQ8`（tail、ts_target_tvr_hump(0.04)、CROWDING）：M=30.8bp 但 IS_LADDER=1.44（门槛 1.58）FAIL；`XgvP0NN8`：M=39.4bp 但 4Y SC=0.609 超线；可用对照 `mL0JvKK1`（FAST）：S=2.49 F=1.91 M=30.8bp, SC=0.436/0.514 |

### 2.4 LOW_ASI_JPN_SHARPE

| 触发条件 | 处理动作（按序，单轴） | 真实案例与前后指标（1470435d） |
|---|---|---|
| ASI/MINVOL1M 触发 LOW_ASI_JPN_SHARPE | 先查是否 `target_tvr=0.04` 过度冻结或 sp 过高；改用 `group_backfill(..., industry, 21)`、COUNTRY 分组保护、`tail(0.25, 0.75, 0.5)`、长 decay；或 FAST 配 sp1.6 | `e7VgZVKN`（C2_ASI_ev_trib_cau4, target_tvr=0.04）：S=0.85 F=0.65 TVR=4.4% M=32.7bp, FAIL LOW_SHARPE/LOW_FITNESS/IS_LADDER/LOW_ASI_JPN/ROBUST；`Vkmqbml5`（C4_ASI_a120_trib_th4, target_tvr=0.04）：S=0.86 F=0.58 M=23.1bp, FAIL LOW_ASI_JPN 等；`O0MqXMkb`（C1_ASI_ev_trib_sp15）：S=1.18 F=0.70 M=8.7bp, FAIL LOW_ASI_JPN/ROBUST；`1YlLqYoW`（FAST sp1.6）：S=2.36 F=1.40 M=7.0bp 仅 FAIL LOW_ASI_JPN |
| 通过对照 | 回填与分组保护优先 | `88Erm8OX`（ASI FAST sp1.6 d12 t0.10）通过；`wp2X6dKx`（pv60r `group_backfill` 配 SW-02 imb5 与 quantile(gaussian), COUNTRY d10）：S=2.86 F=1.83 M=8.9bp, 0-FAIL, PC=0.5654 |

### 2.5 IS_LADDER_SHARPE 失败

| 触发条件 | 处理动作（按序，单轴） | 真实案例与前后指标（1470435d） |
|---|---|---|
| 阶梯检查 FAIL 或阻塞 WARNING | 查是否换手压制过强、幂次过高或切池导致；先减 ts_target_tvr 压制强度、改 signed_power 档位、换中性化/换腿；ATOM/RA 不对称规则可作方向，但须按当前平台文档复核；不盲目换 Universe | `rKNEMQQ8`（EUR tail、ts_target_tvr_hump(0.04)、CROWDING）：S=1.83 F=1.21 TVR=3.6% M=30.8bp, IS_LADDER=1.44（门槛 1.58）FAIL；`P0Y6QkYJ`（USA/TOP2000 O0MKo82R sp2.0）：S=1.84 F=0.91 TVR=19.2% M=4.9bp, FAIL LOW_FITNESS 与 IS_LADDER；`XgvLmdvX`（sp2.5）：S=1.65 F=0.79 M=4.6bp 同样失败；对照原 `O0MKo82R` USA/TOP3000：S=2.62 F=1.49 TVR=17.1% M=6.4bp, PASS0 |
| 多集/单集规则不对称 | 先核对当前 ATOM 与 RA 各自的检查项，再决定加法（拼第 2 集转 RA）或减法（拆回单集做 ATOM） | 来源：蓝图盲区 A（会话 1470435d 产物，无单轴 Alpha ID）；标记为平台语义（需以当前平台/项目文档复核），不得直接当经验规律 |

### 2.6 LOW_FITNESS

| 触发条件 | 处理动作（按序，单轴） | 真实案例与前后指标（1470435d） |
|---|---|---|
| Fitness 失败或警告 | 用 Fitness = Sharpe × sqrt(收益率绝对值 / max(TVR, 0.125)) 判断拐点：TVR > 0.125 时降 TVR（decay、换手控制）；TVR ≤ 0.125 时提 Sharpe 或收益率绝对值（truncation、少平滑、宽中性化、尾部放大）；禁止盲目再压换手 | `omJA0QQ6`（EUR 3q sub_ttvr4）：S=1.61 F=0.82 TVR=4.8% M=13.4bp, FAIL LOW_FITNESS、LOW_SUB_UNIVERSE、IS_LADDER；`LLmqv161`（EUR ttvrd4）：S=1.81 F=0.99 TVR=4.9% M=15.2bp, FAIL LOW_FITNESS；`MPeqEqp8`（USA d53e sp1.5 d8）：S=1.65 F=0.95 M=8.2bp, FAIL LOW_FITNESS；正例 `XgvP0NN8` TVR=3.8% M=39.4bp S=1.94 F=1.51；`mL0JvKK1` TVR=4.8% M=30.8bp S=2.49 F=1.91 |

### 2.7 LOW_ROBUST_UNIVERSE（含 WITH_RATIO 与 RETURNS）

| 触发条件 | 处理动作（按序，单轴） | 真实案例与前后指标（1470435d） |
|---|---|---|
| ASI/MINVOL1M 的 ROBUST 检查失败 | 用 `group_backfill(..., industry, 21)` 替代普通回填；COUNTRY 分组保护；长 decay；`tail(0.25, 0.75, 0.5)`；按需加 adv20 门控；不要单集反复调参 | `xA2XamAJ`（ASI SW-02 imb5 与 pv60r）：S=2.65 F=1.67 M=8.4bp, FAIL ROBUST(WITH_RATIO) 与 ROBUST_RETURNS → `wp2X6dKx`（pv60r group_backfill 配 SW-02 imb5 与 quantile(gaussian), COUNTRY d10）：S=2.86 F=1.83 M=8.9bp, 0-FAIL, SC=0.2557, PC=0.5654 ge70=0；反例 `XgvPAvY5`（ASI a120 与 o436 动态分桶）：S=1.47 F=0.99 M=22.2bp, FAIL LOW_ASI_JPN、ROBUST×2；`vRp9KR5a`：S=0.85 F=0.43 M=16.1bp, 多项 FAIL 含 ROBUST |

### 2.8 超时 / 太久跳过

| 触发条件 | 处理动作 | 真实案例与前后指标（1470435d） |
|---|---|---|
| 单批超过 420–480s、系统提示 360s 仍运行、或用户明确说太久/跳过 | 标 TIMEOUT/未观测；只读 GET 回查 Location；仍未完成则跳过并保留已完成批次；不重发同 payload；把跳过项写入未决清单 | Wave 7 `EUR_ZERO_OS_INST_M354` 在 360s 后仍运行，其余 3 批 138.3s / 187.3s / 304.8s 完成；用户第 343 步「跳过它，太久了也」后取消轮询并只读回收 3 批。Wave 20 `ASI_HIGH_MARGIN_DIV` 420s TIMEOUT 后回查为 COMPLETE。PC 响应 `d59AaaMg` 104.3s，常见 5–7s；空 200 记为 PENDING_PC_COMPUTING |

### 2.9 OOM（too much resources）

| 触发条件 | 处理动作 | 真实案例与前后指标（1470435d） |
|---|---|---|
| 批 ERROR 且子项 message 含 `too much resources` | 判为环境错误，不归因策略；拆成单 Universe、每批 ≤4 条、≤2 数据集后重跑；不重发原 payload | Wave 1 `GLB_B2`（6 条、跨 Universe/多数据集）6/6 返回 `Your simulation probably took too much resources`；Wave 6 `GLB_THEME_BLUE1`、`GLB_THEME_BLUE2`（各 6 条、多数据集）6/6 ERROR；Wave 6B/6C 单宇宙 ≤4 条后 COMPLETE |

### 2.10 存量 PPA 形态假高 Margin 拥挤陷阱

| 触发条件 | 处理动作 | 真实案例与前后指标（1470435d） |
|---|---|---|
| 存量 16–34bp 高 Margin 裸因子（≤8 算子、≤3 字段，PPA 形态） | 先核对 PPA 资格与当前 Power Pool 规则；先新鲜独占 PC，再决定是否重建为 RA；`ge70` 大直接止损，不占席位；注意 PPA SC 不低于 0.50 时可能出现伪 Prod Correlation FAIL（AGENTS.md） | `P0Prn02J`（ASI 34.1bp, S=1.82 F=1.61, SC=0.344）→ PC=0.8235 ge70=85 ge80=5；`j2VNLJNW`（ASI 24.8bp, S=1.59 F=1.12, SC=0.366）→ PC=0.8823 ge70=258 ge80=34；`e71Kn6Wg`（ASI 16.6bp, S=1.78 F=1.16, SC=0.354）→ PC=0.7593 ge70=22；`88GdMGNX`（ASI 17.7bp, S=2.21 F=1.91, SC=0.387）→ PC=0.9789 ge70=969；`0mRzbmRq`（USA M=11.6bp, SC=0.520/0.558）→ PC=0.811 ge70=341；重建 RA `omJAbAlm`（M=13.3bp）仍 PC=0.7989 ge70=186 |

### 2.11 三档分层、优先级与 1-FIX 单轴精准抢救（仅差 1 项检查）

| 档位 | 入档条件 | 首选动作 | 止损 |
|---|---|---|---|
| `PC_RESCUE` | 0-FAIL 且 SC 合格；PC 临界或高收益近线 | 先减后加 R1→R2（`signed_power` 提幂、`quantile(gaussian)`、换中性化、SW-02 换层），再 R3 换腿/残差 | `ge70` 大或 max>0.80；或两轮无改善 |
| `1-FAIL` | 仅 1 项 check 失败且其余指标有余量 | 1-FIX 菜单，每因子只改 1 个杠杆 | 换 2 个杠杆仍失败或引发新失败 |
| `0-FAIL` 提质 | 0-FAIL 且 0-BLOCK_WARN（阻塞 Warning 视同 FAIL） | 向 Double-2/高 Margin/未点亮金字塔/更低相关提质 | 提质丢掉 0-FAIL 则回退母本 |

- 优先级：高收益近线 > 未点亮金字塔（按平台当前金字塔分布实时读取，不写死名单）> 其余；同层先做可直接转 PC 的候选。
- 1-FIX 菜单（一次一轴，保留母本对照）：① adv20 门控（`if_else`/`bucket`/`densify` 门控低流动性段，不用乘性/加性运算）；② 换 universe（先单测池作用）；③ 换中性化（STATISTICAL/RAM/FAST/COUNTRY/SUBINDUSTRY 单轴）；④ ATOM→RA（单集拼第 2 类转多集 RA，先复核 ATOM/RA 检查项不对称）；⑤ 换层（SW-01..SW-10 单次换位）。
- 轮次纪律：单因子 4 轮制（R1 减法/中性化/decay → R2 非线性/平滑 → R3 换腿/残差 → R4 组合冲刺），每轮不超过 3 方向 × 6–8 变体；满 4 轮或连续两轮无改善止损。

## 3. 失败做法与用户纠正清单

### 3.1 失败做法（做法 | 原因与真实反例 | 正确做法）

| 失败做法 | 原因 / 真实反例（1470435d 与 ledger） | 正确做法 |
|---|---|---|
| 把 `ts_target_tvr_decay/hump` 包在 `quantile(..., driver=cauchy)` 外层 | 柯西重尾极值触发动态换手锁死：`D1_USA_O0MK_cau_tvr5`（`gJgwV82v`）S=0.16 F=0.03 TVR=7.9% M=1.2bp，而母本 `O0MKo82R` 为 S=2.62 F=1.49 M=6.4bp（INEFF-97） | 只包在有界信号（`quantile(gaussian)`、`tail`、`signed_power`）外层 |
| ASI 使用 `target_tvr=0.04` | 冻死日本液态标的：`e7VgZVKN` M=32.7bp 但 S=0.85，`Vkmqbml5` M=23.1bp 但 S=0.86，均 FAIL `LOW_ASI_JPN_SHARPE`（INEFF-99） | ASI 避开 0.04；优先 `group_backfill`、COUNTRY、长 decay、`tail(0.25,0.75,0.5)`、FAST 配 sp1.6 |
| 存量 PPA 形态高 Margin 裸因子直接当可交 | `P0Prn02J` 34.1bp PC=0.8235 ge70=85；`j2VNLJNW` 24.8bp PC=0.8823 ge70=258；`e71Kn6Wg` 16.6bp PC=0.7593 ge70=22（INEFF-98） | 先查 PPA 资格，再新鲜独占 PC；`ge70` 大直接止损 |
| 加入有效类别数超过 2 的候选 | 用户第 204 步原话：「categories 》2 的不要加入进来」；`2rGpXxkx` 因类别/空式被剔除 | 每条先核 `MATCHES_PYRAMID` 有效类别数不超过 2 |
| 跑 IND / KOR / DEU | 用户第 85 步原话：「IND / KOR / DEU 不看 其他都同意」 | 本轮不跑这三区；0-OS 蓝海改用用户允许的区 |
| 急于下结论；没看全算子、数据处理算子、换层、新骨架、发散想法、数据字段就收敛 | 用户在第 0、204、733、937 步反复原话：「不要着急下结论，算子是否都试过了，数据处理算子有哪些不要遗漏，是否都尝试了在不同层尝试了吗 算子是否可以用在不同的层，换层尝试了吗，全新骨架提出了有多少，idea有没有做发散性思维，发散了多少全新的想法，数据字段都尝试了吗」 | 每轮按本文件第 1 节逐项填数量/覆盖率后才允许收敛 |
| `O0MKo82R` 硬迁 USA/TOP2000 并加 sp 不低于 2.0 | `P0Y6QkYJ`（sp2.0）S=1.84 F=0.91 M=4.9bp，`XgvLmdvX`（sp2.5）S=1.65 F=0.79 M=4.6bp，均 FAIL `LOW_FITNESS` 与 `IS_LADDER_SHARPE`；原 USA/TOP3000 `O0MKo82R` 为 S=2.62 F=1.49 PASS0（INEFF-101） | 换池前先单测 Universe 作用；幂次提升需同时守住 Fitness 与阶梯 |
| EUR/TOP1200 裸配 `anl10`（ac=6）/ `mdl77`（ac=2）；SLOW / SLOW_AND_FAST | 信号过弱 S 低于 0.70（INEFF-100，Wave 20 A7/A8）；同轮 `gJgwNRNM`（SLOW）S=0.66 F=0.21、`QPNq8WOM`（SLOW_AND_FAST）S=1.08 F=0.44 | 弱字段先做单区基线验证；SLOW 系列不作为首选中性化 |
| 单集高拥挤只调 decay；单集 imb5 反复调参 | `WjoK9eRj` PC=0.7953 ge70=871；`0mRzbmRq` PC=0.811 ge70=341；单集 imb5 SW-02 调参 PC 0.7325–0.7906（INEFF-90/93） | 换中性化、加第二正交类别、换层或融合；不要单腿盲调 |
| `ts_decay_linear` 直接包未配 `dense=true` 的 `rank`/`group_rank` | Wave 6B 两条表达式被 ExprValidator 拒：`ts_decay_linear(rank(...), d)` 默认 `dense=false` 把 NaN 拉成 0 | 把 `ts_decay_linear` 放进 `rank`/`group_zscore` 内，或改用 `group_zscore` |
| `group_mean(x, group)` 两参数写法 | 平台报 `Invalid number of inputs: 2, should be 3`（INEFF-90） | 写 `group_mean(x, 1, group)` |
| 负 Sharpe 直接 `reverse` 翻号 | CHN/TOP2000U 借券成本约 4–6%/年，正反双负（`AGENTS.md`） | 先核对成本与真实信号，不因负 Sharpe 自动翻号 |
| 用 QUICK、旧 PC 或历史标签当终检 | 2,406 条历史候选重算最新 OS 池后 SC=0.978–0.9997 撞车（INEFF-91） | 必须 FULL、最新 OS 池重算 SC、新鲜独占 PC |
| 一轮同时改多个参数/多轴 | 多轴变更无法归因（INEFF-71） | 固定基线，单轴对照，合并变体补拆解 |
| 引入项目禁用语法或 cnhkmcp C 类模板（线性加乘、条件交易、D0/SuperAlpha/Python、104 算子全集、自动提交等） | 项目只允许 81 合法算子与 D1；C 类内容与硬约束冲突（`AGENTS.md`；`references/external-cnhkmcp.md`） | 只用当前合法白名单；外部内容按 A/B/C 映射表取舍 |
| 把 `/`（除法）误当禁用算子而砍掉合法候选 | 项目只禁 `+`、`*`、`add`、`multiply`、`trade_when`；`/` 与 `divide` 合法 | 复核禁用清单，保留合法除法 |
| PnL 拉取失败不补拉、不落盘，每次全量重抓 | 数据缺口使 SC/相关不可比，重复拉取浪费预算 | 按日期区间分段补拉只补缺口，本地持久化日频 PnL 后 `.diff()` 计算 |
| 白天 `13:00–15:59 CST` 查 PC，或在 `20:00–12:45 CST` 外批 `/check`/提交 | 违反时段硬边界与独占互斥 | 避开禁窗；PC 最后查且单槽独占 |
| 读取/打印 `Password/` 或把凭证写进日志/回执 | 安全红线（`AGENTS.md`） | 只由环境/配置注入，输出统一脱敏 |
| 写死动态席位名单或 OS 池规模等易过时数值 | 状态会过时 | 一律去 SSOT/平台实时读取（`run_config.json`、最新 OS 池） |

### 3.2 用户关键决策原话（按会话步骤）

- 第 0 步：找到 5 个不互斥能提交的因子，可以优化筛选，扩大范围查看；先暂停当前 jobos8；不要着急下结论（后接 6 项发散自检原话）。
- 第 85 步：「IND / KOR / DEU 不看 其他都同意」。
- 第 169 步：「PC查询不限制时间，当前就你在回测，方向运行」。
- 第 204 步：「categories 》2 的不要加入进来，先提交一个 LL82Y1EL。其他的能提交的个数不限制5个，最少10个，你能做出几个来就做出几个来，以4个大地区为主。」并再次附上 6 项发散自检原话。
- 第 343 步：「跳过它，太久了也」。
- 第 414 步：「LL82Y1EL 放弃 我后续会进行 压缩」。
- 第 427 步：「继续后续的任务，完成后，启动 任务8，运行arc。」
- 第 733 步：「在补一波 EUR 3qkgpn6z (ge70=1) 再补一波冲击 11–13 席。然后能否往高margin 冲击呢？只要整体的margin 高就行了，其余几个低点是没事的。」并再次附上 6 项发散自检原话。
- 第 914 步：「在13个因子的基础上，结合对应的历史运行arc 筛选出可以优化的因子等，我们专心先运行出第一个能提交的 arc 因子。」
- 第 1127 步：「不能跑arc的给我注明一下是那几个，方便我查看」。
