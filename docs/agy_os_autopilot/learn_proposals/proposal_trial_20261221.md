# 经验增量扫描试跑提案（2026-12-21）

> **状态标注**：试跑提案，未合入 L1，未推进水位。
> **抽取方式**：确定性规则抽取（无外部 LLM、无网络请求、无平台接口调用、原始会话只读）。
> **来源索引**：`C:\Wq\WorldQuant Brain\docs\整理与研究\因子研究经验\对话审计\对话来源索引.jsonl`
> **水位文件**：`C:\Wq\WorldQuant Brain\docs\整理与研究\因子研究经验\对话审计\增量水位.json`（`schedule_enabled=false`；未创建或修改任何定时任务）
> **空闲门槛**：2.0 小时；**本次水位推进**：否

## 1. 运行摘要

- 生成时间（UTC）：`2026-12-21T08:30:11.091050+00:00`
- 候选会话总数：924；命中：3；跳过：921
- 试跑覆盖会话数（低于/等于水位，仅 dry-run 纳入）：3
- 文本线索：原始 1024 条 → 去重后 1016 条（SHA-256 标准化指纹移除 8 条重复）
- 试跑指定会话：
  - `1470435d-5dfa-4917-9bb6-573cca9c4fdb`
  - `46a4bfda-a435-4c94-ad67-889baa469212`
  - `cb468e45-65db-4a0a-b58a-64c674dfc5a3`
- 跳过原因统计：
  - `excluded_id`：4
  - `processed_not_updated`：917

### 1.1 水位快照

| 来源 | 水位 last_event_timestamp | 已处理会话数 | 本次是否推进 |
| --- | --- | ---: | --- |
| `codex` | `2026-12-15T16:28:14+00:00` | 378 | 否（dry-run） |
| `antigravity_desktop` | `2026-12-18T01:30:27.504690+00:00` | 206 | 否（dry-run） |
| `antigravity_cli` | `2026-12-16T04:18:28.539729+00:00` | 336 | 否（dry-run） |

### 1.2 会话命中与去重统计

| 会话 ID | 来源 | 标题 | 最后事件 (UTC) | 空闲(h) | 消息(user/assistant) | 纠正 | 有效 | 无效 | 规则候选 | Alpha ID | 指标 | 原始→去重 |
| --- | --- | --- | --- | ---: | --- | ---: | ---: | ---: | ---: | ---: | ---: | --- |
| `46a4bfda-a435-4c94-ad67-889baa469212` | `antigravity_desktop` | WQ D1 四大地区4轮制优化与双2突破续跑 | `2026-12-16T06:01:26.055884+00:00` | 122.48 | 19/95 | 17 | 171 | 19 | 25 | 128 | 291 | 528→526 |
| `cb468e45-65db-4a0a-b58a-64c674dfc5a3` | `antigravity_desktop` | ChatGPT本地对话内容梳理与ARC提交 | `2026-12-17T06:13:45.033993+00:00` | 98.27 | 18/62 | 8 | 36 | 15 | 20 | 24 | 25 | 105→105 |
| `1470435d-5dfa-4917-9bb6-573cca9c4fdb` | `antigravity_desktop` | WorldQuant Alpha Optimization And Brainstorming | `2026-12-18T01:30:27.504690+00:00` | 79.0 | 16/129 | 12 | 96 | 9 | 32 | 141 | 228 | 391→385 |

## 2. 会话案例卡

### 案例卡 1：WQ D1 四大地区4轮制优化与双2突破续跑（`46a4bfda-a435-4c94-ad67-889baa469212`）

| 元数据 | 值 |
| --- | --- |
| 来源 | `antigravity_desktop` |
| 会话 ID | `46a4bfda-a435-4c94-ad67-889baa469212` |
| 最后事件 (UTC) | `2026-12-16T06:01:26.055884+00:00` |
| 空闲时长 | 122.48 h |
| 消息统计 | user 19 / assistant 95（总 114） |
| 原始定位 | `C:\Users\31186\.gemini\antigravity\conversations\46a4bfda-a435-4c94-ad67-889baa469212.db` |
| 试跑覆盖 | 是（低于/等于当前水位，仅 dry-run 试跑纳入） |
| 指纹去重 | 原始 528 → 去重后 526（移除 2） |

#### 起点状态

请先完整读取交接文档 @.scratch/handoffs/HANDOFF_20261215_124302_f5ac4047.md（绝对路径：`C:/Wq/WorldQuant Brain/.scratch/handoffs/HANDOFF_20261215_124302_f5ac4047.md`，来源会话：`f5ac4047-9139-4345-9793-1be6d7bb65a7`）。 核对其中「当前目标」「关键决策与约束」「未完成项」后，直接按「下一步行动」无缝继续执行。

定位：`step:0`

#### 用户约束
- 修改筛选规则sc大于0.6的都不要了，但是之前优化出来能提交的 sc>0.6 pc < 0.7 的也可以标记一下，实在没得交了我就交这几个了（`step:685`，fp:`79b2bee72f1d`）
- 你要区分好，有的因子是同族，好几个因子只能挑选一个提交，也要说明，有的sc/pc 好久之前获取的，也得刷新 一下，目前还运行剩余了一些因子没有总结，也能总结一下，对应的定时任务有总结好。（`step:1051`，fp:`91a52001b68f`）
- 慢慢来，先不急完成。（`step:1051`，fp:`03b319a1204a`）

#### 用户纠正（原话线索）
- 开启定时继续优化回测（`step:386`，fp:`358a25322e84`）
- "C:\Wq\WorldQuant Brain\docs\整理与研究\workflow\OPTIMIZABLE_ALPHA_BACKLOG.md" 剩余的也要继续（`step:386`，fp:`d263633a1883`）
- SC 降不下来直接放弃即可（`step:426`，fp:`ce8132d5256c`）
- SC 计算了就得标记 name 和 tag ！（`step:440`，fp:`3c60eebb6c3c`）
- 按照你目前的逻辑来说，就应该在前期先做一个筛选，剪枝，sc 本地查询，将一些类似的因子在这一步就晒出去！（`step:592`，fp:`ccb28a66ffa6`）
- 不然后面出了能用的因子，也是重复做工！（`step:592`，fp:`e122200605e4`）
- 修改筛选规则sc大于0.6的都不要了，但是之前优化出来能提交的 sc>0.6 pc < 0.7 的也可以标记一下，实在没得交了我就交这几个了（`step:685`，fp:`79b2bee72f1d`）
- 2 然后刷新对应的文档，对应的优化过程和经验都要保存到本地，方便后续的使用，最好言简意赅，分类说明，能马上知道是如何优化的！（`step:995`，fp:`7c093d78244b`）

#### 有效动作线索
- 方向 1（双 2 终极 `R4/4`）：`S3-R9-GLB-D2-NPM-RAM-20261215-001`（6 FULL，保留 `group_zscore(..., country)` + `RAM d=10` + `fnd44_{cashflow,jones_cf,yoon_wc,modified_jones_cf}_accruals` + `sp0.5`/`tail25`）（`step:183`，fp:`305e61c367ca`）
- 3. **当前动作**：已将广州 `runtime_control.json` 置为 `"paused": true`，正在等待最后一波在途 `THEME-10-GLB-e2bcfde7214f6c6776-p8-002`（6 条）排空进入 `PAUSED`（约 90 秒后唤醒），随后立即执行单槽独占 SC+PC 核验（`blrYlEZr` + `S3-R8B` 双 2 候选），再入队第 9 轮并恢复调度。（`step:183`，fp:`523d4897a516`）
- **方向 1（双 2 `R4/4` 终极突破 · `RUNNING`）**：`S3-R9-GLB-D2-NPM-RAM-20261215`（6 FULL，`group_zscore(..., country)` 保 `EMEA>=1.00` + `RAM d=10` + `sp0.5`/`tail25` + 低拥挤 `fnd44_{jones_cf,yoon_wc,modified_jones_cf}_accruals`）。（`step:221`，fp:`9d34e3978f77`）
- 3. **第 10 轮预备就绪（待第 9 轮出结果后动态择优入队）**：已在广州写盘并通过 22/22 静态与去重校验（`valid=True, dedup=0`）：`S3-R10-GLB-B01-ZQGL-R1OF4`（6 FULL，`B-01` 仅差 `0.01`）、`S3-R10-EUR-B04-NP6X-R3OF4`（8 FULL，未点亮 `sentiment★ 1.4x`）、`S3-R10-EUR-B06-QPWX-R1OF4`（8 FULL，未点亮 `socialmedia★ 1.2x`）。（`step:221`，fp:`239d29441bf2`）
- 对比历史成功批次 `S3-R3-GLB-MGN22-RAM`（3 条同容器 `3/3 COMPLETED_FULL`），已立即新建并入队 **`S3-R9B-GLB-D2-NPM3X2-20261215`**（`priority=1`，拆分为 `3+3` 两批 `-001.json` + `-002.json`，`d=8/12`，6/6 `valid=True, dedup=0`），将单容器内存负载减半。（`step:235`，fp:`b4c909a20463`）
- BRAIN 平台上 `S3-R9-EUR-A02-WJYX-R3OF4-20261215` 8/8 已落库（最高 `pwMqApKj` `S=1.61 / F=0.97 / T=7.21% / M=12.66bp`，`FAST d=0 nan=ON mt=ON`），此前 6 条 GLB 内存超限批次（`S3-R9-GLB-D2-NPM-RAM` 与 `S3-R9-GLB-A01-E5NN-R2OF4`）确认未在平台生成 Alpha。（`step:308`，fp:`c2616587c34d`）
- **第 10 轮候选 Spec 已就绪并完成前置校验**：`/root/worldquont/data/job_os/manual_priority_20261214/` 下的 `S3-R10-GLB-B01-ZQGL3X2-20261215-001/-002`（3+3=6 条）、`S3-R10-EUR-B04-NP6X-R3OF4-20261215-001`（8 条）和 `S3-R10-EUR-B06-QPWX-R1OF4-20261215-001`（8 条）均已通过 `ExprValidator` 语法校验且账本去重 `dup=0`。（`step:308`，fp:`cc6148e45309`）
- 已收割并分析 **`S3-R9B-GLB-D2-NPM3X2-20261215`** 结果、同步完成规则库更新，并已将 **第 10 轮** 3 大方向（22 条 FULL）全部通过校验并入队起跑：（`step:361`，fp:`1f7469fa436e`）

#### 无效动作线索
- **关键定位**：该批均剥除了 `group_zscore(..., country)`，导致全部卡在 `LOW_GLB_EMEA_SHARPE`（`0.47–0.69`，其中 5 条因 ≤8 算子呈 `WARNING`、1 条 `FAIL`，均会被 `evaluate_ra_hard` 拦截）；（`step:183`，fp:`468ec2c1d1fc`）
- 正在等待 `THEME-10-GLB-e2bcfde7214f6c6776-p8-002`（已运行近 10 分钟，预计 30 秒内完成/超时排空）进入 `PAUSED`，定时器唤醒后立即执行独占 SC+PC 核验与第 9 轮入队。（`step:191`，fp:`b3a712983ebf`）
- | `GrKqJK85` (`S3-R9B-002`) | `yoon_wc_accruals`, `RAM d=12 + sp0.5` | `2.56` | `1.93` | `9.99%` | `14.18 bp` | `EMEA 0.77 FAIL` / **`Lad 3.15`** | 同上 |（`step:361`，fp:`53b5da56f095`）
- | **Dir 2 EUR `B-04 R3/4`** (`sentiment★ 1.4x`) | `np6XvZKz` (`2.21/0.98`, 3类 `mt=OFF`) / `R1 d5YN9XXE` (`1.39/0.76`) | **`1YlqVgPm`** (`snt27 + method1`, `FAST d=2 nan=ON`) | **`1.51`** (+0.12) | **`0.82`** (+0.06) | `5.87%` | `12.54 bp` | `Lad 1.29 WARN` | `FAIL`（`snt27 + mws5…（`step:406`，fp:`7c5d25ef2777`）
- | **Dir 3 EUR `B-06 R1/4`** (`socialmedia★ 1.2x`) | `QPWAmXGM` (`1.98/1.17`, 3类 `mt=OFF`) | **`wp28OpE5`** (`imb5 + emp`, `FAST d=2`) / `YPEjnPvv` (`mdl39 + emp`) | `1.31` / `1.16` | `0.64` / `0.61` | `8.33%` | `7.22 bp` | `Lad 0.50` / `0.90` | `FAIL`（纯 2 类 `mt=ON` 需在 `R2/4` 换强副…（`step:406`，fp:`bc855bde93a3`）
- | `blrYMW3Z` | `RAM d=15`, `gz(country)` | `2.67` | `2.05` | `15.81%` | `11.78 bp` | `0.99 WARN` | `FAIL` | `0.7138` (`SC_READY_HIGH`) |（`step:425`，fp:`56d3c6f80cdd`）
- 已严格落实 **「SC 降不下来直接放弃」** 铁律（`C-1` 原 `KPvvqQgz` 簇 `vRpK9Jgz/le5L238n` 已止损，第 12 轮仅做一次 De Morgan + 换 `fnd44` 腿正交测试，若 SC 仍 `>= 0.65` 直接弃置转战新家族）。（`step:434`，fp:`91c41d26ef78`）
- 已清理 **2 个无效 `AUTO-PC-B` 任务**（`S3-R11-GLB-C1-D2-3X2-001/002`，对应 3 个已放弃的 `SC_IS_HIGHT >= 0.75` 因子），避免浪费约 40 分钟独占 PC 轮询时间。（`step:569`，fp:`4b1c5d8ceba1`）

#### 规则候选线索（未入 L1）
- 已收割并分析 **`S3-R9B-GLB-D2-NPM3X2-20261215`** 结果、同步完成规则库更新，并已将 **第 10 轮** 3 大方向（22 条 FULL）全部通过校验并入队起跑：（`step:361`，fp:`1f7469fa436e`）
- 使用线上同源 `wq_research_v2.alpha_screen_rules.ra_hard` 核对近 72 小时未验真因子后，确认 `ZYgOvEv8`、`N1LYlbEq`、`QPOp55pK` 均因 `LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO` / `LOW_ROBUST_UNIVERSE_RETURNS` `FAIL` 拦截，而 `QPN1XNXG` 因 `LOW_GLB_EMEA_SHARPE`（`0.94`）阻塞。（`step:385`，fp:`fdb77bc7d2e1`）
- **真实 0-FAIL / 0 阻塞且满足区域 Margin 门槛的待验 PC 候选**：GLB **`kqvzv1Ak`**（`2.32/1.80, M=12.71bp, SC=0.4655`）与 USA **`2r93V9Nb`**（`1.60/1.22, M=13.69bp, SC=0.5358`）、`RR9Gx98d`、`zqglEO6d`、`A1eo5kWe`（`PPAC=0.4889`）。（`step:385`，fp:`a8aba1a7accc`）
- **出 `13:00–15:00 CST` PC 禁区后，立即 `paused=true` 排空广州仿真，对所有 `ra_hard=PASS` & `SC < 0.65` 候选（`GrKqM7b0`、`KP5K82g1`、`mL0PzlK5`、`0mNbnod2`、`vRpK0AEz` + 新达标者）跑独占 `max_slots=1` `/correlations/prod` + 自动 `PATCH` `Useful`/`SC_PASS`（双 2 优先置顶），`finally` 恢复 `paused=false`**。（`step:524`，fp:`98f67fce0b32`）
- 已清理 **2 个无效 `AUTO-PC-B` 任务**（`S3-R11-GLB-C1-D2-3X2-001/002`，对应 3 个已放弃的 `SC_IS_HIGHT >= 0.75` 因子），避免浪费约 40 分钟独占 PC 轮询时间。（`step:569`，fp:`4b1c5d8ceba1`）
- 已立即清除多余字段并恢复标准 schema，守护进程已于 **`15:34:34 CST`** 瞬时恢复运行！（`step:581`，fp:`f37913a47ee3`）

#### 指标与 ID 线索
**Alpha ID（待台账核实）**：
- `O0M1Obwg`（待台账核实；`step:183`）上下文：S3-R8B-GLB-D2-FINAL006-20261215` 已全部完结（`6/6 COMPLETED_FULL`）**： - `O0M1Obwg`（`2.68 / 2.02 / 11.40bp`）、`VkmvV2qw`（`2.59 / 2.03 / 14.68bp`）、`E58Z1gY9`（`2.51 / 2.13 / 19.04bp`）、`
- `VkmvV2qw`（待台账核实；`step:183`）上下文：完结（`6/6 COMPLETED_FULL`）**： - `O0M1Obwg`（`2.68 / 2.02 / 11.40bp`）、`VkmvV2qw`（`2.59 / 2.03 / 14.68bp`）、`E58Z1gY9`（`2.51 / 2.13 / 19.04bp`）、`58AZxa9M`（`2.60 / 2.26 / 16.92bp`）、`
- `E58Z1gY9`（待台账核实；`step:183`）上下文：M1Obwg`（`2.68 / 2.02 / 11.40bp`）、`VkmvV2qw`（`2.59 / 2.03 / 14.68bp`）、`E58Z1gY9`（`2.51 / 2.13 / 19.04bp`）、`58AZxa9M`（`2.60 / 2.26 / 16.92bp`）、`blrYXoMr`（`2.58 / 2.20 / 16.16bp`）、`
- `58AZxa9M`（待台账核实；`step:183`）上下文：mvV2qw`（`2.59 / 2.03 / 14.68bp`）、`E58Z1gY9`（`2.51 / 2.13 / 19.04bp`）、`58AZxa9M`（`2.60 / 2.26 / 16.92bp`）、`blrYXoMr`（`2.58 / 2.20 / 16.16bp`）、`kqWxd1bg`（`2.54 / 1.98 / 17.61bp`）。
- `kqWxd1bg`（待台账核实；`step:183`）上下文：AZxa9M`（`2.60 / 2.26 / 16.92bp`）、`blrYXoMr`（`2.58 / 2.20 / 16.16bp`）、`kqWxd1bg`（`2.54 / 1.98 / 17.61bp`）。 - **关键定位**：该批均剥除了 `group_zscore(..., country)`，导致全部卡在 `LOW_GLB_EMEA_S
- `kqvzv1Ak`（待台账核实；`step:183`）上下文：valuate_ra_hard` 拦截）；而保留 `group_zscore(..., country)` 的 `npm57d9d` / `kqvzv1Ak` / `omRxR3d6` / `blrYlEZr` 均可过 `EMEA >= 1.00`。 2. **第 9 轮（3 大方向 × 6–8 变体）已全部在广州写盘并通过静态与去重校验（20/20 `
- `omRxR3d6`（待台账核实；`step:183`）上下文：rd` 拦截）；而保留 `group_zscore(..., country)` 的 `npm57d9d` / `kqvzv1Ak` / `omRxR3d6` / `blrYlEZr` 均可过 `EMEA >= 1.00`。 2. **第 9 轮（3 大方向 × 6–8 变体）已全部在广州写盘并通过静态与去重校验（20/20 `valid=True, d
- `E5NNYqp9`（待台账核实；`step:183`）上下文：n_wc,modified_jones_cf}_accruals` + `sp0.5`/`tail25`） - 方向 2（`A-01 E5NNYqp9` `R2/4`）：`S3-R9-GLB-A01-E5NN-R2OF4-20261215-001`（6 FULL，保 `country` 分组 + `d=5/10/15` + `tail25`/`sp
- `mLdEqb12`（待台账核实；`step:221`）上下文：9 R2/4` · `PENDING`）**：`S3-R9-GLB-A01-E5NN-R2OF4-20261215`（6 FULL，基于 `mLdEqb12` `F=1.96/EMEA=1.01/SC=0.737` 扫 `d=10/15 + tail25/sp0.5` 及 `analyst_monthquarter_120d` 换腿）。 - **方
- `QPN1XNdG`（待台账核实；`step:361`）上下文：.46 bp` | `EMEA 0.94 WARN` / `Lad 2.31` | 双 2 达标但 `EMEA<1.00` 阻塞 | | `QPN1XNdG` (`S3-R9B-001`) | 同表达式切 `RAM d=12 + tail25` | `2.50` | `2.06` | `10.60%` | `15.98 bp` | `EMEA 0.90
- `GrKqJK85`（待台账核实；`step:361`）上下文：06` | `10.60%` | `15.98 bp` | `EMEA 0.90 FAIL` / `Lad 2.25` | 同上 | | `GrKqJK85` (`S3-R9B-002`) | `yoon_wc_accruals`, `RAM d=12 + sp0.5` | `2.56` | `1.93` | `9.99%` | `14.18 bp` |
- `XgVA7bQz`（待台账核实；`step:361`）上下文：**`1.80`** | `11.84%` | **`12.71 bp`** | **`EMEA 1.12 PASS`** | **同簇 `XgVA7bQz` 已获 `PC=0.6655 Useful`** | | 退库 `WjYxmdWd` (`A-02 R3/4`) | 恢复 `nan=ON + mt=ON`（`pwMqApKj`, `FAST d=
- `np6XvZKz`（待台账核实；`step:361`）上下文：R3OF4-20261215`**（`8 FULL` `PENDING`）：EUR 未点亮 `sentiment★ 1.4x`（`B-04 np6XvZKz R3/4`），纯 2 类 + `group_zscore` + `nanHandling="ON"`。 3. **`S3-R10-EUR-B06-QPWX-R1OF4-20261215`**（`8
- `MPdvX6br`（待台账核实；`step:371`）上下文：zv1Ak` (`GLB`, `2.32/1.80, M=12.71bp, EMEA=1.12`)**：`SC = 0.4655`（vs `MPdvX6br`），`PPAC = 0.2174`；且与同簇已标 `Useful` 的 `XgVA7bQz`（`12.41bp`）/`omRxR3d6`（`14.43bp`）相关性为 `0.9756–0.9928`
- `2r93V9Nb`（待台账核实；`step:371`）上下文：Ak`**：两者互相关仅 `0.6088`（`< 0.68` 正交簇），`QPN1XNXG` 本地 `SC = 0.4734`。 - **`2r93V9Nb` (`USA`, `1.60/1.22, M=13.69bp`)**：`SC = 0.5358`（vs `xARZ27Vw`）；同批 `A1eo5kWe`（`1.60/1.16, M=10.59bp
- `xARZ27Vw`（待台账核实；`step:371`）上下文：`。 - **`2r93V9Nb` (`USA`, `1.60/1.22, M=13.69bp`)**：`SC = 0.5358`（vs `xARZ27Vw`）；同批 `A1eo5kWe`（`1.60/1.16, M=10.59bp`）`PPAC = 0.4889 < 0.50`。 - **`N1LYlbEq` / `ZYgOvEv8` (`ASI`)*
- `A1eo5kWe`（待台账核实；`step:371`）上下文：b` (`USA`, `1.60/1.22, M=13.69bp`)**：`SC = 0.5358`（vs `xARZ27Vw`）；同批 `A1eo5kWe`（`1.60/1.16, M=10.59bp`）`PPAC = 0.4889 < 0.50`。 - **`N1LYlbEq` / `ZYgOvEv8` (`ASI`)**：`SC = 0.462 /
- `N1LYlbEq`（待台账核实；`step:371`）上下文：w`）；同批 `A1eo5kWe`（`1.60/1.16, M=10.59bp`）`PPAC = 0.4889 < 0.50`。 - **`N1LYlbEq` / `ZYgOvEv8` (`ASI`)**：`SC = 0.462 / 0.464`（受 `Margin < 15.0bp` 约束待观察）。 目前第 10 轮首批 `S3-R10-GLB-D2
- `ZYgOvEv8`（待台账核实；`step:371`）上下文：kWe`（`1.60/1.16, M=10.59bp`）`PPAC = 0.4889 < 0.50`。 - **`N1LYlbEq` / `ZYgOvEv8` (`ASI`)**：`SC = 0.462 / 0.464`（受 `Margin < 15.0bp` 约束待观察）。 目前第 10 轮首批 `S3-R10-GLB-D2-KQVMIN3X2-20
- `QPOp55pK`（待台账核实；`step:385`）上下文：alpha_screen_rules.ra_hard` 核对近 72 小时未验真因子后，确认 `ZYgOvEv8`、`N1LYlbEq`、`QPOp55pK` 均因 `LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO` / `LOW_ROBUST_UNIVERSE_RETURNS` `FAIL` 拦截，而 `QPN1XNXG`
- （另有 108 个 Alpha ID 线索，未在卡片中展开）

**指标片段**：
- `O0M1Obwg`（`2.68 / 2.02 / 11.40bp`）、`VkmvV2qw`（`2.59 / 2.03 / 14.68bp`）、`E58Z1gY9`（`2.51 / 2.13 / 19.04bp`）、`58AZxa9M`（`2.60 / 2.26 / 16.92bp`）、`blrYXoMr`（`2.58 / 2.20 / 16.16bp`）、`kqWxd1bg`（`2.54 / 1.98 / 17.61bp`）。（`step:183`，fp:`3d552560c1af`）
- 方向 3（`A-02 WjYxmdWd` EUR 未点亮 `earnings★ 1.2x` `R3/4`）：`S3-R9-EUR-A02-WJYX-R3OF4-20261215-001`（8 FULL，恢复 `nanHandling="ON"` 匹配 50.6% 覆盖度 + `RAM/FAST` + `method1`/`positive_sentiment_probability_3`）（`step:183`，fp:`d88b65f28edd`）
- 正在等待 `THEME-10-GLB-e2bcfde7214f6c6776-p8-002`（已运行近 10 分钟，预计 30 秒内完成/超时排空）进入 `PAUSED`，定时器唤醒后立即执行独占 SC+PC 核验与第 9 轮入队。（`step:191`，fp:`b3a712983ebf`）
- **方向 2（`A-01 E5NNYqp9 R2/4` · `PENDING`）**：`S3-R9-GLB-A01-E5NN-R2OF4-20261215`（6 FULL，基于 `mLdEqb12` `F=1.96/EMEA=1.01/SC=0.737` 扫 `d=10/15 + tail25/sp0.5` 及 `analyst_monthquarter_120d` 换腿）。（`step:221`，fp:`047bd04cd254`）
- **方向 3（`A-02 WjYxmdWd` EUR 未点亮 `earnings★ 1.2x R3/4` · `PENDING`）**：`S3-R9-EUR-A02-WJYX-R3OF4-20261215`（8 FULL，针对 50.6% 覆盖率恢复 `nanHandling="ON"` + `RAM/FAST d=0/2` + `sentiment_weighting_method1`/`positive_sentiment_probability_3`）。（`step:221`，fp:`66460d9cc1b4`）
- BRAIN 平台上 `S3-R9-EUR-A02-WJYX-R3OF4-20261215` 8/8 已落库（最高 `pwMqApKj` `S=1.61 / F=0.97 / T=7.21% / M=12.66bp`，`FAST d=0 nan=ON mt=ON`），此前 6 条 GLB 内存超限批次（`S3-R9-GLB-D2-NPM-RAM` 与 `S3-R9-GLB-A01-E5NN-R2OF4`）确认未在平台生成 Alpha。（`step:308`，fp:`c2616587c34d`）
- | 基线 `npm57d9d` (`A-23`) | `COUNTRY d=10`, `reverse(min(reverse(gz(country))))` | `2.42` | `2.14` | `9.02%` | `21.77 bp` | `EMEA 1.08 PASS` / `Lad 2.13` | `PC=0.8184 (PC_RESCUE)` |（`step:361`，fp:`e5e2d7ffdd84`）
- | `QPN1XNXG` (`S3-R9B-001`) | 同表达式切 `RAM d=8`（`3+3` 防 OOM 成功） | `2.54` | `2.08` | `12.69%` | `13.46 bp` | `EMEA 0.94 WARN` / `Lad 2.31` | 双 2 达标但 `EMEA<1.00` 阻塞 |（`step:361`，fp:`bfd21421ee0e`）
- | `QPN1XNdG` (`S3-R9B-001`) | 同表达式切 `RAM d=12 + tail25` | `2.50` | `2.06` | `10.60%` | `15.98 bp` | `EMEA 0.90 FAIL` / `Lad 2.25` | 同上 |（`step:361`，fp:`c78dd69022ba`）
- | `GrKqJK85` (`S3-R9B-002`) | `yoon_wc_accruals`, `RAM d=12 + sp0.5` | `2.56` | `1.93` | `9.99%` | `14.18 bp` | `EMEA 0.77 FAIL` / **`Lad 3.15`** | 同上 |（`step:361`，fp:`53b5da56f095`）

#### 证据定位
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:0`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:183`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:191`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:221`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:235`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:308`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:361`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:371`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:385`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:386`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:406`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:412`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:425`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:426`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:434`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:440`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:447`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:449`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:510`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:524`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:532`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:555`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:569`
- `antigravity_desktop:46a4bfda-a435-4c94-ad67-889baa469212@step:581`
- （共 93 条证据定位，此处展示前 24 条）

#### 待人工审阅确认项
- [ ] 128 个 Alpha ID 线索逐一到台账核实（卡片内均标注 待台账核实）。
- [ ] 有效/无效动作线索仅为文本片段，需对照原始回测或任务记录确认因果关系。
- [ ] 规则候选需人工拆分原子 claim、确认抽象层与适用范围后，再决定是否提交 L1 审批。
- [ ] 用户纠正原话需回看上下文，区分通用约束与一次性指令。
- [ ] 已按标准化 SHA-256 指纹合并 2 条重复线索，请确认无信息丢失。
- [ ] 本卡片未合入 L1，也未推进水位。

### 案例卡 2：ChatGPT本地对话内容梳理与ARC提交（`cb468e45-65db-4a0a-b58a-64c674dfc5a3`）

| 元数据 | 值 |
| --- | --- |
| 来源 | `antigravity_desktop` |
| 会话 ID | `cb468e45-65db-4a0a-b58a-64c674dfc5a3` |
| 最后事件 (UTC) | `2026-12-17T06:13:45.033993+00:00` |
| 空闲时长 | 98.27 h |
| 消息统计 | user 18 / assistant 62（总 80） |
| 原始定位 | `C:\Users\31186\.gemini\antigravity\conversations\cb468e45-65db-4a0a-b58a-64c674dfc5a3.db` |
| 试跑覆盖 | 是（低于/等于当前水位，仅 dry-run 试跑纳入） |
| 指纹去重 | 原始 105 → 去重后 105（移除 0） |

#### 起点状态

梳理本地chatgpt 的对话内容 梳理 ARC 提交要求， 核对修改运行的结果，要能完成对应的要求，如果可行的话推送到服务器运行测试，并定时3次检查运行结果。

定位：`step:0`

#### 用户约束
- 按照你的逻辑 先暂停路线7，用最小路径完成路线8的运行，后续在来想办法优化。（`step:111`，fp:`21293d3e6454`）

#### 用户纠正（原话线索）
- 本地codex应用的对话（`step:10`，fp:`e21e0fd1212b`）
- 按照你的逻辑 先暂停路线7，用最小路径完成路线8的运行，后续在来想办法优化。（`step:111`，fp:`21293d3e6454`）
- 选项a即可，然后速度要上来，参数可以稍微修改一下，可以参考历史的arc 运行记录，也是有运行出蛮多不错的因子的，也能看华子哥本地插件的数据要专项优化（`step:430`，fp:`8e47ca6ec11e`）
- 继续，要完成自动化运行（`step:748`，fp:`1d7ab25ca3ad`）
- 再次就检查一下，是否有启动，要多来点，4-5天的量，都安排上去（`step:843`，fp:`fe6b89a79de1`）
- 在添加一个建议，可以查看运行的glb usa asi eur 能提交的几个因子模板，这样起码有能交的1个，反推过去只要另外一个地区过线即可！（`step:911`，fp:`abb79e42a748`）
- 继续检查剩余的个数（`step:1026`，fp:`c5cdd087ce08`）
- 按照要求修复，要拿出子代理检查核对 HALTED_UNCERTAIN 安全停机的bug要修复（`step:1047`，fp:`d3b7a7ec9a31`）

#### 有效动作线索
- 1. **ARC（RAA）规则摸底**：通过 `cnhkmcp` 读取 `region-agnostic-alpha` 与 `consultant-submission-tests` 官方文档，并用真实历史父本 `akxZLY5O` 及其 4 个子本（`leKO8qPA`、`786bZAR5`、`d51VOXJX`、`QPKk3JRr`）验证父子双向结构与 `OUTSIDE_REGULAR_TYPE` 隔离。（`step:107`，fp:`efc47157f5ba`）
- | **子本基础门槛** | **至少 2 个**子本同时通过：`Sharpe >= 1.58`、`Fitness >= 1.0`、`2Y ladder Sharpe >= 1.58`、子池 Sharpe、SC 通过；（`step:107`，fp:`e10506d49896`）
- | **父本 PC 与终检** | 上述合格子本中**至少 1 个通过 Prod Correlation**（全不过则父本不可交；（`step:107`，fp:`aaf0766483ca`）
- 否则所有通过上述门槛的子本随父本一并提交） | 仓库精选要求：合格入池子本 `SC <= 0.60`、同区独立池 `< 0.68`、与⑦同区候选 `< 0.68`、至少 1 个子本数值 `PC < 0.70`；（`step:107`，fp:`924da236ee8c`）
- 双 2（`Sharpe > 2.0 & Fitness > 2.0`）置顶；（`step:107`，fp:`e235aea8d21a`）
- 仅当剩余有效候选不足整批且包含已耗尽种子时返回 `"six rounds exhausted"`。（`step:107`，fp:`4acbb2f0096b`）
- 3. **父本 `PASS` 时的入池子本 PC 一致性校验（[screening.py](file:///c:/Wq/WorldQuant%20Brain/arc_route8/screening.py) `screen`）**（`step:107`，fp:`3be40f665b4e`）
- 原实现在“存在第 3 个待判地区且 `final="PASS"`、但 `included` 内全部子本 `prod_check="FAIL"`”时会退回 `ARC_FINAL_PENDING`。（`step:107`，fp:`51bda9252790`）

#### 无效动作线索
- 3. **规则细化**：明确外槽固定 `1`、内批固定 `8 → 7 → 6`、`ALL / D1 / FULL`、两区立即保留排终检、三区优选、同种子最多 6 轮精修、先试 `SMALL` 池、GLB 在 `2027-01-04 13:00 CST` 主题窗口内允许（排除 `techindi_model` 与 `finnews_nlp_scores`）。（`step:107`，fp:`ec0be5e94558`）
- 原实现先 `select_batch` 再 `INSERT INTO batches` 后检查 6 轮上限，导致候选池前部若含已达 6 轮的种子会直接报错或整批中断。（`step:107`，fp:`38f6b640f269`）
- 原实现只检查 `(maxTrade=="ON") == (maxPosition=="ON")`，未校验枚举值缺失（可能因 `KeyError` 隐式报错）及官方“ASI 提交必须 `maxTrade=ON`”约束。（`step:107`，fp:`fb5047327872`）
- 预约提交 `6XZ50alp` 为 `BLOCKED`（与 `omRxR3d6` 相关性 `0.9888`）。（`step:107`，fp:`28bb501c0917`）
- 已完成第一步：本地实现独立在线试点适配包 `arc_route8_live/`（严格白名单禁止提交/正式检查/`PATCH`、自动构建跨区候选快照与 1 外槽顺序执行）、补充护栏与单测（87 项本地测试与 `check_env.py` 均通过），并同步更新 `AGENTS.md`（3455 字节）与 `ADR-0004`。（`step:247`，fp:`f4bb040da85a`）
- [client.py](file:///c:/Wq/WorldQuant%20Brain/arc_route8_live/client.py)：严格限制 HTTP 方法与路径白名单，禁止任何提交、正式检查及属性 `PATCH`，`POST /simulations` 断线/超时绝不盲目重发。（`step:380`，fp:`a73dfaf95428`）
- [snapshot_builder.py](file:///c:/Wq/WorldQuant%20Brain/arc_route8_live/snapshot_builder.py)：实时查询 `ALL/SMALL/D1` 四区交集字段（自动排除 `techindi_model`、`finnews_nlp_scores`）及当日活动额度，经 [planning.py](file:///c:/Wq/WorldQuant%20Brain/arc_route8/planning.py) 校验后输出快照。（`step:380`，fp:`53c99a5de957`）
- **异常根因定位**（100% 保留了原始数据，无算力浪费）：（`step:429`，fp:`e23268a5d4b4`）

#### 规则候选线索（未入 L1）
- 已完成本地 Codex 对话梳理、ARC 提交规则核对、离线代码审查与修复，以及广州服务器现网只读盘点。（`step:107`，fp:`26b1dad9f9bf`）
- 1. **ARC（RAA）规则摸底**：通过 `cnhkmcp` 读取 `region-agnostic-alpha` 与 `consultant-submission-tests` 官方文档，并用真实历史父本 `akxZLY5O` 及其 4 个子本（`leKO8qPA`、`786bZAR5`、`d51VOXJX`、`QPKk3JRr`）验证父子双向结构与 `OUTSIDE_REGULAR_TYPE` 隔离。（`step:107`，fp:`efc47157f5ba`）
- 3. **规则细化**：明确外槽固定 `1`、内批固定 `8 → 7 → 6`、`ALL / D1 / FULL`、两区立即保留排终检、三区优选、同种子最多 6 轮精修、先试 `SMALL` 池、GLB 在 `2027-01-04 13:00 CST` 主题窗口内允许（排除 `techindi_model` 与 `finnews_nlp_scores`）。（`step:107`，fp:`ec0be5e94558`）
- 二、ARC（RAA）提交要求与仓库规则核对（`step:107`，fp:`8c899cc699e8`）
- | **子本基础门槛** | **至少 2 个**子本同时通过：`Sharpe >= 1.58`、`Fitness >= 1.0`、`2Y ladder Sharpe >= 1.58`、子池 Sharpe、SC 通过；（`step:107`，fp:`e10506d49896`）
- 否则所有通过上述门槛的子本随父本一并提交） | 仓库精选要求：合格入池子本 `SC <= 0.60`、同区独立池 `< 0.68`、与⑦同区候选 `< 0.68`、至少 1 个子本数值 `PC < 0.70`；（`step:107`，fp:`924da236ee8c`）

#### 指标与 ID 线索
**Alpha ID（待台账核实）**：
- `akxZLY5O`（待台账核实；`step:107`）上下文：region-agnostic-alpha` 与 `consultant-submission-tests` 官方文档，并用真实历史父本 `akxZLY5O` 及其 4 个子本（`leKO8qPA`、`786bZAR5`、`d51VOXJX`、`QPKk3JRr`）验证父子双向结构与 `OUTSIDE_REGULAR_TYPE` 隔离。 2. **路线⑧
- `leKO8qPA`（待台账核实；`step:107`）上下文：a` 与 `consultant-submission-tests` 官方文档，并用真实历史父本 `akxZLY5O` 及其 4 个子本（`leKO8qPA`、`786bZAR5`、`d51VOXJX`、`QPKk3JRr`）验证父子双向结构与 `OUTSIDE_REGULAR_TYPE` 隔离。 2. **路线⑧隔离设计**：经 Claude 交叉评审
- `786bZAR5`（待台账核实；`step:107`）上下文：ltant-submission-tests` 官方文档，并用真实历史父本 `akxZLY5O` 及其 4 个子本（`leKO8qPA`、`786bZAR5`、`d51VOXJX`、`QPKk3JRr`）验证父子双向结构与 `OUTSIDE_REGULAR_TYPE` 隔离。 2. **路线⑧隔离设计**：经 Claude 交叉评审后放弃“修改 JobO
- `d51VOXJX`（待台账核实；`step:107`）上下文：ssion-tests` 官方文档，并用真实历史父本 `akxZLY5O` 及其 4 个子本（`leKO8qPA`、`786bZAR5`、`d51VOXJX`、`QPKk3JRr`）验证父子双向结构与 `OUTSIDE_REGULAR_TYPE` 隔离。 2. **路线⑧隔离设计**：经 Claude 交叉评审后放弃“修改 JobOS 主循环/共库”的方
- `QPKk3JRr`（待台账核实；`step:107`）上下文：` 官方文档，并用真实历史父本 `akxZLY5O` 及其 4 个子本（`leKO8qPA`、`786bZAR5`、`d51VOXJX`、`QPKk3JRr`）验证父子双向结构与 `OUTSIDE_REGULAR_TYPE` 隔离。 2. **路线⑧隔离设计**：经 Claude 交叉评审后放弃“修改 JobOS 主循环/共库”的方案，在 [0004-a
- `6XZ50alp`（待台账核实；`step:107`）上下文：ndows 计划任务 `WQ_AGY_Autopilot_0810` / `1200` / `1910` 均为 `Ready`；预约提交 `6XZ50alp` 为 `BLOCKED`（与 `omRxR3d6` 相关性 `0.9888`）。 - `/root/worldquont` 非 Git 仓库（Python `3.13.12`），不能直接 `g
- `omRxR3d6`（待台账核实；`step:107`）上下文：lot_0810` / `1200` / `1910` 均为 `Ready`；预约提交 `6XZ50alp` 为 `BLOCKED`（与 `omRxR3d6` 相关性 `0.9888`）。 - `/root/worldquont` 非 Git 仓库（Python `3.13.12`），不能直接 `git push/pull` 同步。 3. **阶段
- `j2PEK8LE`（待台账核实；`step:368`）上下文：`POST /simulations`（`maxTrade=ON, maxPosition=OFF`）在约 95s 正常完成并产出父本 `j2PEK8LE` 与全部 4 个子本（EUR/GLB/USA/ASI）； - 2 条 `REGION_AGNOSTIC` 数组在 `progress=0.1` 后立即返回 `status=ERROR` / `CAN
- `ZYd5VrE3`（待台账核实；`step:429`）上下文：部 `maxTrade="ON"`；`analyst10` `gJgANELQ` 2 子、`global_seasonal_model` `ZYd5VrE3` 2 子；`model110` `j2PEK8LE`、`model140` `wp2mdO25`、`model307` `78vA5YkL`、`ai_factor_transfer` `ZYd5J3
- `wp2mdO25`（待台账核实；`step:429`）上下文：obal_seasonal_model` `ZYd5VrE3` 2 子；`model110` `j2PEK8LE`、`model140` `wp2mdO25`、`model307` `78vA5YkL`、`ai_factor_transfer` `ZYd5J3Zn`、`analyst_earnings_ibes` `j2PE7wGZ`、`fundamen
- `78vA5YkL`（待台账核实；`step:429`）上下文：ZYd5VrE3` 2 子；`model110` `j2PEK8LE`、`model140` `wp2mdO25`、`model307` `78vA5YkL`、`ai_factor_transfer` `ZYd5J3Zn`、`analyst_earnings_ibes` `j2PE7wGZ`、`fundamental17` `LLmjQNo2` 各 4
- `ZYd5J3Zn`（待台账核实；`step:429`）上下文：LE`、`model140` `wp2mdO25`、`model307` `78vA5YkL`、`ai_factor_transfer` `ZYd5J3Zn`、`analyst_earnings_ibes` `j2PE7wGZ`、`fundamental17` `LLmjQNo2` 各 4 子）。 - **2R / 3R / 4R 基础过线数**：均
- `j2PE7wGZ`（待台账核实；`step:429`）上下文：` `78vA5YkL`、`ai_factor_transfer` `ZYd5J3Zn`、`analyst_earnings_ibes` `j2PE7wGZ`、`fundamental17` `LLmjQNo2` 各 4 子）。 - **2R / 3R / 4R 基础过线数**：均为 **`0`**（各父本均为 `0/2` 或 `0/4`）。 -
- `LLmjQNo2`（待台账核实；`step:429`）上下文：nsfer` `ZYd5J3Zn`、`analyst_earnings_ibes` `j2PE7wGZ`、`fundamental17` `LLmjQNo2` 各 4 子）。 - **2R / 3R / 4R 基础过线数**：均为 **`0`**（各父本均为 `0/2` 或 `0/4`）。 - **Double-2 命中数**：**`0`**（各
- `QPNJ8bgQ`（待台账核实；`step:429`）上下文：RELATION` 均为 `PENDING`；Batch 1 最高表现子本为 `fundamental17` `USA/TOP1000` `QPNJ8bgQ`，`Sh=0.76, Fit=0.81, Tvr=0.0631`）。 - **平台额度精确对账**： - 实时查询 `GET /users/self/activities/simulations
- `6XoVqxA7`（待台账核实；`step:780`）上下文：律**：基础 `2R/3R/4R = 0/0/0`，`Double-2 = 0`；Batch 1–2 最高子本为 `analyst69`（`6XoVqxA7`）`GLB/TOPDIV3000` `2rXzZEKJ`（`Sh=1.16, Fit=0.60, Tvr=0.1541`）及 `ASI/TOP500` `KP5d8ebx`（`Sh=0.94, Fi
- `2rXzZEKJ`（待台账核实；`step:780`）上下文：ouble-2 = 0`；Batch 1–2 最高子本为 `analyst69`（`6XoVqxA7`）`GLB/TOPDIV3000` `2rXzZEKJ`（`Sh=1.16, Fit=0.60, Tvr=0.1541`）及 `ASI/TOP500` `KP5d8ebx`（`Sh=0.94, Fit=0.59`）。实测定位 BRAIN Gold `RE
- `KP5d8ebx`（待台账核实；`step:780`）上下文：OPDIV3000` `2rXzZEKJ`（`Sh=1.16, Fit=0.60, Tvr=0.1541`）及 `ASI/TOP500` `KP5d8ebx`（`Sh=0.94, Fit=0.59`）。实测定位 BRAIN Gold `REGION_AGNOSTIC` 在途子槽上限为 **`6`**（`4+2=6` 并发零 429，`3+4=7` / `
- `6XoVpjNL`（待台账核实；`step:825`）上下文：*Double-2 = `0`**。 - 最高表现因子：`analyst69:anl69_cps_best_eeps_nxt_yr`（`6XoVpjNL`），最佳子本为 `GLB/TOPDIV3000` `mL0R5mK6`（`Sh=0.65, Fit=0.35, Tvr=0.0548, Ret=0.0364, maxTrade=OFF`）及 `EU
- `mL0R5mK6`（待台账核实；`step:825`）上下文：yst69:anl69_cps_best_eeps_nxt_yr`（`6XoVpjNL`），最佳子本为 `GLB/TOPDIV3000` `mL0R5mK6`（`Sh=0.65, Fit=0.35, Tvr=0.0548, Ret=0.0364, maxTrade=OFF`）及 `EUR/TOP800` `wp2xaZN5`（`Sh=0.63, Fit=
- （另有 4 个 Alpha ID 线索，未在卡片中展开）

**指标片段**：
- 依据 `KH94146` 官方解析贴 [Region Agnostic Alpha 全解析](file:///c:/Wq/WorldQuant%20Brain/reference/forum/admin_posts/KH94146/Region%20Agnostic%20Alpha%20全解析%20%20老Alpha重跑ARC候选脚本%20%20ARC2026参赛攻略置顶的_43410200668823.md)、Codex 会话保存的官方教程响应，以及 [D1_ARC_ROUTE8_SUBMISSION_PLAN.md](file:///c:/Wq/W…（`step:107`，fp:`d5bffdbe0ac2`）
- | **子本基础门槛** | **至少 2 个**子本同时通过：`Sharpe >= 1.58`、`Fitness >= 1.0`、`2Y ladder Sharpe >= 1.58`、子池 Sharpe、SC 通过；（`step:107`，fp:`e10506d49896`）
- 否则所有通过上述门槛的子本随父本一并提交） | 仓库精选要求：合格入池子本 `SC <= 0.60`、同区独立池 `< 0.68`、与⑦同区候选 `< 0.68`、至少 1 个子本数值 `PC < 0.70`；（`step:107`，fp:`924da236ee8c`）
- 双 2（`Sharpe > 2.0 & Fitness > 2.0`）置顶；（`step:107`，fp:`e235aea8d21a`）
- **异常根因定位**（100% 保留了原始数据，无算力浪费）：（`step:429`，fp:`e23268a5d4b4`）
- Batch 1 最高表现子本为 `fundamental17` `USA/TOP1000` `QPNJ8bgQ`，`Sh=0.76, Fit=0.81, Tvr=0.0631`）。（`step:429`，fp:`2be7fffd895f`）
- 已完成全部 94 项本地测试与 `check_env` 验证（100% 通过），正在生成华子哥 WDS 先验 JSON 并打包部署包，完成后立即推送至广州构建 `snapshot_pilot_03.json`。（`step:556`，fp:`24d611d248a5`）
- 1. **继续路线⑧观察与调优**：约 2 分钟后查验 Batch 1 入库成绩（2R/3R/4R、Double-2、各区 Sharpe/Fitness）并跟踪 Batch 2，后续可基于本次实测将 `--max-child-slots` 默认值由 `8` 调优为 **`6`**（兼顾 `2+4`/`3+3` 并发提速与避免 `4+4` 触发 429）；（`step:677`，fp:`a130c870e5ab`）
- 正在执行全量环境检查与 97 项单元测试及护栏验证（包含新增的 `daemon` / 6 子槽 `first-fit` 并发 / 6 轮自动精修单测），等待测试完成后继续部署守护进程。（`step:721`，fp:`cd4a3fc63e73`）
- [daemon.py](file:///c:/Wq/WorldQuant%20Brain/arc_route8_live/daemon.py) & [worldquant-arc-route8.service](file:///c:/Wq/WorldQuant%20Brain/arc_route8_live/worldquant-arc-route8.service)：独立 24×7 连续回测守护进程，每批前强制核查路线⑦ 4 个 systemd 单元 `inactive` 与账本 `READY`，自动按华子哥 WDS 先验滚动补池并缓存已验字段，对高…（`step:747`，fp:`fb4c9707c7d8`）

#### 证据定位
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:0`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:10`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:107`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:111`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:247`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:368`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:380`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:429`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:430`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:556`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:561`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:581`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:586`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:610`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:616`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:660`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:677`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:721`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:747`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:748`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:766`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:780`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:825`
- `antigravity_desktop:cb468e45-65db-4a0a-b58a-64c674dfc5a3@step:842`
- （共 39 条证据定位，此处展示前 24 条）

#### 待人工审阅确认项
- [ ] 24 个 Alpha ID 线索逐一到台账核实（卡片内均标注 待台账核实）。
- [ ] 有效/无效动作线索仅为文本片段，需对照原始回测或任务记录确认因果关系。
- [ ] 规则候选需人工拆分原子 claim、确认抽象层与适用范围后，再决定是否提交 L1 审批。
- [ ] 用户纠正原话需回看上下文，区分通用约束与一次性指令。
- [ ] 本卡片未合入 L1，也未推进水位。

### 案例卡 3：WorldQuant Alpha Optimization And Brainstorming（`1470435d-5dfa-4917-9bb6-573cca9c4fdb`）

| 元数据 | 值 |
| --- | --- |
| 来源 | `antigravity_desktop` |
| 会话 ID | `1470435d-5dfa-4917-9bb6-573cca9c4fdb` |
| 最后事件 (UTC) | `2026-12-18T01:30:27.504690+00:00` |
| 空闲时长 | 79.0 h |
| 消息统计 | user 16 / assistant 129（总 145） |
| 原始定位 | `C:\Users\31186\.gemini\antigravity\conversations\1470435d-5dfa-4917-9bb6-573cca9c4fdb.db` |
| 试跑覆盖 | 是（低于/等于当前水位，仅 dry-run 试跑纳入） |
| 指纹去重 | 原始 391 → 去重后 385（移除 6） |

#### 起点状态

c:\Wq\WorldQuant Brain\docs\整理与研究\workflow\SUBMITTABLE_ALPHA_INVENTORY.md 找到5个不互斥能提交的因子，可以优化筛选。扩大范围查看。先暂停当前的 jobos8 的任务。 不要着急下结论，算子是否都试过了，数据处理算子有哪些不要遗漏，是否都尝试了在不同层尝试了吗 算子是否可以用在不同的层，换层尝试了吗，全新骨架提出了有多少，idea有没有做发散性思维，发散了多少全新的想法，数据字段都尝试了吗 这只是一小部分思考，我肯定有非常多没有考虑到的地方，你不要遗漏帮我补充完

定位：`step:0`

#### 用户约束
- 先暂停当前的 jobos8 的任务。（`step:0`，fp:`e692a02f1a94`）
- 不要着急下结论，算子是否都试过了，数据处理算子有哪些不要遗漏，是否都尝试了在不同层尝试了吗 算子是否可以用在不同的层，换层尝试了吗，全新骨架提出了有多少，idea有没有做发散性思维，发散了多少全新的想法，数据字段都尝试了吗 这只是一小部分思考，我肯定有非常多没有考虑到的地方，你不要遗漏帮我补充完（`step:0`，fp:`074609a8a7b5`）
- IND / KOR / DEU 不看 其他都同意（`step:85`，fp:`5f3ca2a0d1f5`）
- PC查询不限制时间，当前就你在回测，方向运行（`step:169`，fp:`86882da04053`）
- categories 》2 的不要加入进来，先提交一个 LL82Y1EL。（`step:204`，fp:`79d26f35a61d`）
- 其他的能提交的个数不限制5个，最少10个，你能做出几个来就做出几个来，以4个大地区为主。（`step:204`，fp:`3c1bafe2e2e1`）

#### 用户纠正（原话线索）
- 先暂停当前的 jobos8 的任务。（`step:0`，fp:`e692a02f1a94`）
- 不要着急下结论，算子是否都试过了，数据处理算子有哪些不要遗漏，是否都尝试了在不同层尝试了吗 算子是否可以用在不同的层，换层尝试了吗，全新骨架提出了有多少，idea有没有做发散性思维，发散了多少全新的想法，数据字段都尝试了吗 这只是一小部分思考，我肯定有非常多没有考虑到的地方，你不要遗漏帮我补充完（`step:0`，fp:`074609a8a7b5`）
- IND / KOR / DEU 不看 其他都同意（`step:85`，fp:`5f3ca2a0d1f5`）
- PC查询不限制时间，当前就你在回测，方向运行（`step:169`，fp:`86882da04053`）
- categories 》2 的不要加入进来，先提交一个 LL82Y1EL。（`step:204`，fp:`79d26f35a61d`）
- 其他的能提交的个数不限制5个，最少10个，你能做出几个来就做出几个来，以4个大地区为主。（`step:204`，fp:`3c1bafe2e2e1`）
- 总结上述的优化记录和可能的方式，优化项和排除项。（`step:414`，fp:`599c34d0b762`）
- LL82Y1EL 放弃 我后续会进行 压缩（`step:414`，fp:`72ff0b958a2a`）

#### 有效动作线索
- **选项 A（稳健优先，推荐）**：先对昨晚 `arc_route8` 新出的 5 条 0-FAIL（含双 2 `1Ylbr1aK`、`58A0XM6n` 及低 SC `ASI` 芽 `blrZwO8q`）+ 轨道 B 的 5 组高赔率 **1-FIX 种子**（含 `USA` 期权双 2 `gJalp3wO` 49.6bp、`GLB` 主题双 2 `zqgl7w3K`、`GBR` `RR5jkxVj`、`IND` 0-OS `d5Y9djEg`、`EUR` `zqAAnV6K`）拉取实时 PnL 核对精确 SC，并同步启动**轨道 B 单轴 FULL…（`step:84`，fp:`9708461d9e3e`）
- 3. **是否允许把 `1Ylbr1aK` / `58A0XM6n` 等 `arc_route8` 新产出的双 2 因子直接补跑 `maxTrade="ON"` FULL 复验**，作为本次 5 席位的高优冲刺候选？（`step:84`，fp:`9e513ff51217`）
- **高优低 SC 跨区种子全部确认过线（彼此相关 `< 0.25`）**：`1Ylbr1aK` (`GLB` 双 2, **`OS_SC=0.365`**)、`gJalp3wO` (`USA` 期权双 2 49.6bp, **`OS_SC=0.395`**)、`blrZwO8q` (`ASI` `0-FAIL mt=ON`, **`OS_SC=0.517`**)、`9qd1ORJx` (`EUR`, **`OS_SC=0.363`**)、`zqAAnV6K` (`EUR`, **`OS_SC=0.444`**)、`RR5jkxVj/KPVlwA78`…（`step:135`，fp:`f9fd03a98591`）
- **当前在途**：**Wave 1（`USA_B1: 8`、`GLB_B2: 6`、`EUR_B3: 8`、`GBR_B4: 8`，共 30 条 FULL 均已通过 `ExprValidator` 10 项硬检）** 正在广州 4 槽并发回测中。（`step:135`，fp:`cd665de1cb64`）
- Wave 1（轨道 B · 30 条 FULL）已收口，首波即斩获 3 条全新的 `USA` `0-FAIL` / `0-BLOCK_WARN` / `maxTrade=ON` 50bp+ 高分因子（均已通过 119-OS 精确 SC 复核）**：（`step:154`，fp:`fe182eaa7cf3`）
- **发现**：`USA` 换层版 `SW-03` (`vRp0NOZQ`) 冲到 **双 2 (`S=2.22, F=2.32`)** 仅差 `adv20` 门控；（`step:154`，fp:`775db2ad16ab`）
- 当前在途**：**Wave 2（轨道 C · 28 条 FULL：全新骨架 `vec_stddev/vec_max/days_from_last_change/group_backfill/densify(bucket)/vector_neut` × 换层 × WDS 蓝海集 `USA/model239`、`USA/pv20`、`GLB/model243`、`EUR/risk60`、`ASI/pv29` 统计分组 + `USA` 双 2 冲刺）** 正在 4 槽并发回测中，完工后自动汇总并视结果补最后 1 轮或 15:55 前收口准备 **16:00…（`step:154`，fp:`b1c12dd180d3`）
- Wave 2 已收口，直接斩获 1 条全新的 `USA`「双 2 优秀因子（`DOUBLE2_EXCELLENT`）」**：（`step:168`，fp:`30a2c16a2b7d`）

#### 无效动作线索
- 已按要求完全排除 `IND / KOR / DEU`，并已完成 **Step 1（实时 PnL / 119-OS 精确 SC 前置剪枝）** 与 **Wave 1（轨道 B · 30 条 FULL 精准抢救与 `maxTrade=ON` 复验）** 投递：（`step:135`，fp:`c23d0ea39b9a`）
- 直接淘汰高 SC 撞车项：`9q876RQ1` (`OS_SC=0.805`)；（`step:135`，fp:`3aa2b454a120`）
- Wave 8 (32 FULL disjoint 2-category orthogonal fusions across `EUR`, `USA`, and `ASI`, strictly `<= 2` categories) is currently running with a 420s per-batch timeout, and Wave 9 (24 precision PC knockout variants targeting those exact `1–4` peer seeds) is staged right behind it.…（`step:367`，fp:`129842446808`）
- `EUR/TOP2500` `wp26dE7Y` (`RISK/rsk60 + IMBALANCE/imb5` + `asym scale`): **`S=2.07 F=1.11 M=12.8bp`** (`FAIL=[]`, only `IS_LADDER_SHARPE` warning!（`step:377`，fp:`c3afb8644c1d`）
- Wave 9 (24 precision PC knockout sims targeting our `1–4` peer seeds in `GLB/USA/ASI`) is running now (with a 420s timeout), and Wave 10 (28 finishers for the 4 Wave 8 leads + OOM-proof `GLB/TOPDIV3000` `anl10+fnd44`/`o54+fnd44`) is staged immediately behind it. Waiting for Wave…（`step:377`，fp:`bff84df53a57`）
- 建议您先执行 **`/compact`** 清理上下文，同时告知我 `LL82Y1EL` 是否放弃；（`step:413`，fp:`6ff1f3891d54`）
- 1. **`LL82Y1EL` 放弃与清标已执行**：已在平台移除 `LL82Y1EL`（3 类）及同簇 4 类 `gJr5xGRe / pwWpnYKo / np6XlP13` 的 `Useful` 标签（均 `HTTP 200`）；（`step:424`，fp:`d9003b8a1d76`）
- 完整总账报告：[optimization_playbook_10plus_le2cat.md](file:///C:/Users/31186/.gemini/antigravity/brain/1470435d-5dfa-4917-9bb6-573cca9c4fdb/optimization_playbook_10plus_le2cat.md)（完整收录 Waves 1–10 共 314 条 `FULL` 实盘与 2,406 条扫库记录、5 大已证降 PC/提质核心优化方法、全维度算子/换层/设置杠杆、四大区待攻数据源，以及硬规则/工程/高 SC 高…（`step:424`，fp:`63f59a766226`）

#### 规则候选线索（未入 L1）
- **选项 A（稳健优先，推荐）**：先对昨晚 `arc_route8` 新出的 5 条 0-FAIL（含双 2 `1Ylbr1aK`、`58A0XM6n` 及低 SC `ASI` 芽 `blrZwO8q`）+ 轨道 B 的 5 组高赔率 **1-FIX 种子**（含 `USA` 期权双 2 `gJalp3wO` 49.6bp、`GLB` 主题双 2 `zqgl7w3K`、`GBR` `RR5jkxVj`、`IND` 0-OS `d5Y9djEg`、`EUR` `zqAAnV6K`）拉取实时 PnL 核对精确 SC，并同步启动**轨道 B 单轴 FULL…（`step:84`，fp:`9708461d9e3e`）
- 是否优先锁定 **5 个不同地区（或 4 地区 + 1 正交机制）**来天然压低彼此相关性（实测跨区两两相关仅 `-0.16 ~ +0.06`），并优先保住当前 **2×–3× 主题**的 `GLB/TOPDIV3000` 与 **0-OS 蓝海区**（如 `IND / KOR / DEU`）？（`step:84`，fp:`abe9f80d55f3`）
- **关键新发现**：`EUR/risk60` 首次使用**非对称 `scale(longscale=1.3, shortscale=0.7)`** (`e7VAzMll`) 较常规做法跃升 +0.60 Sharpe（`0.68→1.36`）且 `0-FAIL` 仅差 Sharpe 门槛；（`step:168`，fp:`e9c102879342`）
- 已全部完成三波控制变量优化/新骨架实测与**单槽独占（`max_slots=1`）全量今日新鲜 PC 实测**，成功为您锁定 **6 个（5 主力 + 1 超清替补）真正互不互斥、全绿可提交的因子**（全部已按规则自动 `PATCH` 更新 `Useful` 与今日最新 `SC 0.xxx PC 0.xxx` 别名，**未触发任何自动提交**；（`step:201`，fp:`9bad946bf822`）
- > **选 5 个建议**：按 Margin 降序直接取 **#1 `6XZ50alp` + #2 `LL82Y1EL` + #3 `gJr5xGRe` + #4 `1Yjer68J` + #5 `pwWpnYKo`**；（`step:201`，fp:`1ec68818eb2a`）
- `RRlRjrez` 今日实测 PC 从 12-15 的 `0.686` 微漂至 **`0.7107`**（`>=0.70` 桶仅 **1 条**），已改标 `SC_PASS` 避免撞线；（`step:201`，fp:`9b8ad17cf929`）

#### 指标与 ID 线索
**Alpha ID（待台账核实）**：
- `1Ylbr1aK`（待台账核实；`step:84`）上下文：怎么分配？** - **选项 A（稳健优先，推荐）**：先对昨晚 `arc_route8` 新出的 5 条 0-FAIL（含双 2 `1Ylbr1aK`、`58A0XM6n` 及低 SC `ASI` 芽 `blrZwO8q`）+ 轨道 B 的 5 组高赔率 **1-FIX 种子**（含 `USA` 期权双 2 `gJalp3wO` 49.6bp、`
- `58A0XM6n`（待台账核实；`step:84`）上下文：- **选项 A（稳健优先，推荐）**：先对昨晚 `arc_route8` 新出的 5 条 0-FAIL（含双 2 `1Ylbr1aK`、`58A0XM6n` 及低 SC `ASI` 芽 `blrZwO8q`）+ 轨道 B 的 5 组高赔率 **1-FIX 种子**（含 `USA` 期权双 2 `gJalp3wO` 49.6bp、`GLB` 主题双 2
- `blrZwO8q`（待台账核实；`step:84`）上下文：`arc_route8` 新出的 5 条 0-FAIL（含双 2 `1Ylbr1aK`、`58A0XM6n` 及低 SC `ASI` 芽 `blrZwO8q`）+ 轨道 B 的 5 组高赔率 **1-FIX 种子**（含 `USA` 期权双 2 `gJalp3wO` 49.6bp、`GLB` 主题双 2 `zqgl7w3K`、`GBR` `RR5jkxV
- `gJalp3wO`（待台账核实；`step:84`）上下文：及低 SC `ASI` 芽 `blrZwO8q`）+ 轨道 B 的 5 组高赔率 **1-FIX 种子**（含 `USA` 期权双 2 `gJalp3wO` 49.6bp、`GLB` 主题双 2 `zqgl7w3K`、`GBR` `RR5jkxVj`、`IND` 0-OS `d5Y9djEg`、`EUR` `zqAAnV6K`）拉取实时 PnL 核对精
- `zqgl7w3K`（待台账核实；`step:84`）上下文：B 的 5 组高赔率 **1-FIX 种子**（含 `USA` 期权双 2 `gJalp3wO` 49.6bp、`GLB` 主题双 2 `zqgl7w3K`、`GBR` `RR5jkxVj`、`IND` 0-OS `d5Y9djEg`、`EUR` `zqAAnV6K`）拉取实时 PnL 核对精确 SC，并同步启动**轨道 B 单轴 FULL 抢救（~4
- `RR5jkxVj`（待台账核实；`step:84`）上下文：IX 种子**（含 `USA` 期权双 2 `gJalp3wO` 49.6bp、`GLB` 主题双 2 `zqgl7w3K`、`GBR` `RR5jkxVj`、`IND` 0-OS `d5Y9djEg`、`EUR` `zqAAnV6K`）拉取实时 PnL 核对精确 SC，并同步启动**轨道 B 单轴 FULL 抢救（~48–64 条）** + **轨道
- `d5Y9djEg`（待台账核实；`step:84`）上下文：`gJalp3wO` 49.6bp、`GLB` 主题双 2 `zqgl7w3K`、`GBR` `RR5jkxVj`、`IND` 0-OS `d5Y9djEg`、`EUR` `zqAAnV6K`）拉取实时 PnL 核对精确 SC，并同步启动**轨道 B 单轴 FULL 抢救（~48–64 条）** + **轨道 C 首批全新换层/未测算子骨架小试点（~64
- `zqAAnV6K`（待台账核实；`step:84`）上下文：、`GLB` 主题双 2 `zqgl7w3K`、`GBR` `RR5jkxVj`、`IND` 0-OS `d5Y9djEg`、`EUR` `zqAAnV6K`）拉取实时 PnL 核对精确 SC，并同步启动**轨道 B 单轴 FULL 抢救（~48–64 条）** + **轨道 C 首批全新换层/未测算子骨架小试点（~64–128 条）**，15:55 前
- `np6XlP13`（待台账核实；`step:84`）上下文：te8` PnL 核 SC，直接等到 **16:00 CST** 用单槽独占刷轨道 A 现成库存的最小 PC 清单（`LL82Y1EL`、`np6XlP13`、`LL8VlGQ1`、`1Yjer68J`、`blrZwO8q`、`6XKVKnbY`）凑齐 5 个。 2. **对最终 5 个席位的地区/倍率偏好**： - 是否优先锁定 **5 个不同
- `LL8VlGQ1`（待台账核实；`step:84`）上下文：SC，直接等到 **16:00 CST** 用单槽独占刷轨道 A 现成库存的最小 PC 清单（`LL82Y1EL`、`np6XlP13`、`LL8VlGQ1`、`1Yjer68J`、`blrZwO8q`、`6XKVKnbY`）凑齐 5 个。 2. **对最终 5 个席位的地区/倍率偏好**： - 是否优先锁定 **5 个不同地区（或 4 地区 +
- `1Yjer68J`（待台账核实；`step:84`）上下文：6:00 CST** 用单槽独占刷轨道 A 现成库存的最小 PC 清单（`LL82Y1EL`、`np6XlP13`、`LL8VlGQ1`、`1Yjer68J`、`blrZwO8q`、`6XKVKnbY`）凑齐 5 个。 2. **对最终 5 个席位的地区/倍率偏好**： - 是否优先锁定 **5 个不同地区（或 4 地区 + 1 正交机制）**来
- `6XKVKnbY`（待台账核实；`step:84`）上下文：现成库存的最小 PC 清单（`LL82Y1EL`、`np6XlP13`、`LL8VlGQ1`、`1Yjer68J`、`blrZwO8q`、`6XKVKnbY`）凑齐 5 个。 2. **对最终 5 个席位的地区/倍率偏好**： - 是否优先锁定 **5 个不同地区（或 4 地区 + 1 正交机制）**来天然压低彼此相关性（实测跨区两两相关仅 `-
- `9q876RQ1`（待台账核实；`step:135`）上下文：LL 精准抢救与 `maxTrade=ON` 复验）** 投递： - **前置剪枝实测关键发现**： - 直接淘汰高 SC 撞车项：`9q876RQ1` (`OS_SC=0.805`)；`58A0XM6n` (`OS_SC=0.624`) 改用 `vector_neut` / 换层去相关。 - **高优低 SC 跨区种子全部确认过线（彼此相关
- `9qd1ORJx`（待台账核实；`step:135`）上下文：OS_SC=0.395`**)、`blrZwO8q` (`ASI` `0-FAIL mt=ON`, **`OS_SC=0.517`**)、`9qd1ORJx` (`EUR`, **`OS_SC=0.363`**)、`zqAAnV6K` (`EUR`, **`OS_SC=0.444`**)、`RR5jkxVj/KPVlwA78` (`GBR`, **`OS
- `KPVlwA78`（待台账核实；`step:135`）上下文：`, **`OS_SC=0.363`**)、`zqAAnV6K` (`EUR`, **`OS_SC=0.444`**)、`RR5jkxVj/KPVlwA78` (`GBR`, **`OS_SC=0.544~0.561`**)。 - **当前在途**：**Wave 1（`USA_B1: 8`、`GLB_B2: 6`、`EUR_B3: 8`、`GBR_B4:
- `npe0NA63`（待台账核实；`step:154`）上下文：-BLOCK_WARN` / `maxTrade=ON` 50bp+ 高分因子（均已通过 119-OS 精确 SC 复核）**： - **`npe0NA63`**（`USA/TOP3000` 期权隐含波动率偏度 `adv20>0.35`）：**`S=1.96, F=2.30, TVR=7.0%, M=49.5bp`**，实测 **`OS_SC=0.388
- `le5xWM58`（待台账核实；`step:154`）上下文：, TVR=7.0%, M=49.5bp`**，实测 **`OS_SC=0.388`**，与所有跨区锚点相关 `< 0.25`！ - **`le5xWM58`**（同源 **`quantile(cauchy)`** 尾部版本）：**`S=1.77, F=2.40, TVR=8.3%, M=55.3bp`**，实测 **`OS_SC=0.310`**（天然
- `vRp0NOZQ`（待台账核实；`step:154`）上下文：.3bp`**，实测 **`OS_SC=0.310`**（天然低 PC 备选）。 - **发现**：`USA` 换层版 `SW-03` (`vRp0NOZQ`) 冲到 **双 2 (`S=2.22, F=2.32`)** 仅差 `adv20` 门控；另发现 `GLB` 多宇宙混装会导致容器 OOM，已在 Wave 2 改为单宇宙独立 4 条批。 **当
- `e7VAzMll`（待台账核实；`step:168`）上下文：现**：`EUR/risk60` 首次使用**非对称 `scale(longscale=1.3, shortscale=0.7)`** (`e7VAzMll`) 较常规做法跃升 +0.60 Sharpe（`0.68→1.36`）且 `0-FAIL` 仅差 Sharpe 门槛；`ASI/mdl110` 的 `SW-03` 换层与统计分组冲到 `S=2.66
- `pwM0P2kV`（待台账核实；`step:183`）上下文：Wave 3（24 条 FULL）已全部收口，12/24 过线（含 `USA` 期权双 2 `pwM0P2kV` 55.3bp / `RRlXVOoz` `STATISTICAL` 双 2 `SC=0.247`、`GLB` 双 2 `e7VAbOAg`、`ASI` `akQJbNzw` / `P0Ye2nzw
- （另有 121 个 Alpha ID 线索，未在卡片中展开）

**指标片段**：
- **选项 A（稳健优先，推荐）**：先对昨晚 `arc_route8` 新出的 5 条 0-FAIL（含双 2 `1Ylbr1aK`、`58A0XM6n` 及低 SC `ASI` 芽 `blrZwO8q`）+ 轨道 B 的 5 组高赔率 **1-FIX 种子**（含 `USA` 期权双 2 `gJalp3wO` 49.6bp、`GLB` 主题双 2 `zqgl7w3K`、`GBR` `RR5jkxVj`、`IND` 0-OS `d5Y9djEg`、`EUR` `zqAAnV6K`）拉取实时 PnL 核对精确 SC，并同步启动**轨道 B 单轴 FULL…（`step:84`，fp:`9708461d9e3e`）
- **选项 C（零新回测，纯刷现成库）**：不发任何新回测，先拉 `arc_route8` PnL 核 SC，直接等到 **16:00 CST** 用单槽独占刷轨道 A 现成库存的最小 PC 清单（`LL82Y1EL`、`np6XlP13`、`LL8VlGQ1`、`1Yjer68J`、`blrZwO8q`、`6XKVKnbY`）凑齐 5 个。（`step:84`，fp:`39be366ed294`）
- 请告诉我您的选择（或补充您想重点深挖的算子/地区/数据集），我立即按节奏推进并在 **16:00 CST 后** 帮您完成最小 PC 终审锁定 5 个不互斥可交因子。（`step:84`，fp:`c87da4fbe7c3`）
- 直接淘汰高 SC 撞车项：`9q876RQ1` (`OS_SC=0.805`)；（`step:135`，fp:`3aa2b454a120`）
- **高优低 SC 跨区种子全部确认过线（彼此相关 `< 0.25`）**：`1Ylbr1aK` (`GLB` 双 2, **`OS_SC=0.365`**)、`gJalp3wO` (`USA` 期权双 2 49.6bp, **`OS_SC=0.395`**)、`blrZwO8q` (`ASI` `0-FAIL mt=ON`, **`OS_SC=0.517`**)、`9qd1ORJx` (`EUR`, **`OS_SC=0.363`**)、`zqAAnV6K` (`EUR`, **`OS_SC=0.444`**)、`RR5jkxVj/KPVlwA78`…（`step:135`，fp:`f9fd03a98591`）
- Wave 1（轨道 B · 30 条 FULL）已收口，首波即斩获 3 条全新的 `USA` `0-FAIL` / `0-BLOCK_WARN` / `maxTrade=ON` 50bp+ 高分因子（均已通过 119-OS 精确 SC 复核）**：（`step:154`，fp:`fe182eaa7cf3`）
- **`npe0NA63`**（`USA/TOP3000` 期权隐含波动率偏度 `adv20>0.35`）：**`S=1.96, F=2.30, TVR=7.0%, M=49.5bp`**，实测 **`OS_SC=0.388`**，与所有跨区锚点相关 `< 0.25`！（`step:154`，fp:`1e30055afc84`）
- **`le5xWM58`**（同源 **`quantile(cauchy)`** 尾部版本）：**`S=1.77, F=2.40, TVR=8.3%, M=55.3bp`**，实测 **`OS_SC=0.310`**（天然低 PC 备选）。（`step:154`，fp:`e90bacaed820`）
- **发现**：`USA` 换层版 `SW-03` (`vRp0NOZQ`) 冲到 **双 2 (`S=2.22, F=2.32`)** 仅差 `adv20` 门控；（`step:154`，fp:`775db2ad16ab`）
- 🌟 **`qMYbWkLK`**（`USA/TOP3000`, `maxTrade=ON`, `FULL`）：**`S=2.04, F=2.40, TVR=7.0%, M=49.4bp`**，`0-FAIL / 0-BLOCK_WARN`，实测 **`OS_SC=0.392`**，与全跨区锚点相关 `< 0.25`！（`step:168`，fp:`2bee6b684903`）

#### 证据定位
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:0`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:84`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:85`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:135`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:154`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:168`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:169`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:174`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:183`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:201`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:204`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:233`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:298`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:305`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:356`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:367`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:377`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:390`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:406`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:413`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:414`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:424`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:427`
- `antigravity_desktop:1470435d-5dfa-4917-9bb6-573cca9c4fdb@step:446`
- （共 93 条证据定位，此处展示前 24 条）

#### 待人工审阅确认项
- [ ] 141 个 Alpha ID 线索逐一到台账核实（卡片内均标注 待台账核实）。
- [ ] 有效/无效动作线索仅为文本片段，需对照原始回测或任务记录确认因果关系。
- [ ] 规则候选需人工拆分原子 claim、确认抽象层与适用范围后，再决定是否提交 L1 审批。
- [ ] 用户纠正原话需回看上下文，区分通用约束与一次性指令。
- [ ] 已按标准化 SHA-256 指纹合并 6 条重复线索，请确认无信息丢失。
- [ ] 本卡片未合入 L1，也未推进水位。


## 3. 人工审批与后续动作（均未执行）

- [ ] 人工逐条审阅案例卡，对 Alpha ID 与指标线索回查原始台账/回测记录。
- [ ] 仅将确认后的原子规则候选另行提交 L1 审批；本工具不写 `rules.jsonl`、不自动合入 L1。
- [ ] 水位推进需人工确认后显式运行 `--advance-watermark`（本次未执行）。
- [ ] 用户明确决策：暂不开启 Windows 计划任务、cron、automation 或任何 scheduler（`schedule_enabled=false`）。
