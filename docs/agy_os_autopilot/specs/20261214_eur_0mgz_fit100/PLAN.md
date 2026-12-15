# Route ⑦ 入队计划：`S3-EUR-0MGZ-FIT100-20261214`

- **创建时间（CST）**：2026-12-14 10:15 CST（`STANDARD_AUTONOMOUS_OPTIMIZATION`，距上次模板轮动 `0.86h`；快照 `2026-12-14T09:53:52+08:00`，`daily_used=756/4,800`，`dispatch_remaining=4,044`，`api_remaining=4,244`，`official_activity=4,883`，总余量 `25,917` 条 / `runway=5.40d`，`refill_needed=false`）
- **坐标与类型**：`EUR / TOP1200 / D1` · 合规两类点塔（`news` + `risk`，`2.0×` Tower）· `2 × 8 = 16 FULL`，`priority=1`，`handoff=NEXT_BATCH`
- **为什么本轮锁定单一主卡点「`0mGZXnR2`（`news59 + risk70`）`LOW_FITNESS = 0.98 / 1.00` 仅差 `0.02` 临门一脚冲线」**：
  1. **当日独立可交库存缺口 `0/2`**：账内唯一 `READY=1`（`omRgx305`）已实证与 OS `YP8gVVEA` 相关性 `0.8725` 失效；`pc-review` 16 条全为 `STALE` 且多数 PC 超线或同簇；广州当前 S34 队列待发为 `0`，距 `12:45 CST` 安全窗截止仅约 2.5 小时。
  2. **`0mGZXnR2` 具备四区最高过线赔率 × 低 PC 风险**：
     - 基线实证：`Sh=1.73 PASS`, `Sub=1.42/1.06 PASS`, `IS_LADDER_SHARPE=2.15/2.02 (4Y) PASS`, `TO=6.96% PASS`, `Margin=11.59bp (>=10bp)`, `CONCENTRATED_WEIGHT PASS`, `maxTrade="ON"`, `MATCHES_PYRAMID PASS`（`EUR/D1/NEWS + EUR/D1/RISK`），唯一失败项为 `LOW_FITNESS = 0.98 / 1.00`（仅差 `0.02`）。
     - 蓝海正交：`mws59_event_time_value` 在 `LL8zo9o1` 实测 `PC=0.4637`（`>=0.60` 桶为 `0`），且 `rsk70_mfm2_euetrd_shortint` 不在 `LL8zo9o1` 中，两类混排既正交 OS 又规避 `dl_riskfree_returns` / 纯 `imb5` 拥挤带。
     - 物理杠杆明确：因 `TO=6.96% < 12.5%` 拐点，公式 `Fitness = Sharpe * sqrt(|Returns| / max(TO, 0.125))` 分母锁死在 `0.125`，此前 `0mGZXnR2 / 3qGmXg90 / O06dNK7q` 全部停留在 `truncation=0.06` 与 `FAST`，从未测试 `truncation=0.08/0.10`、`signed_power(1.5/2.0)`、释放 `decay=0` 或较宽中性化（`SLOW_AND_FAST / RAM / SECTOR / INDUSTRY`）等收益分子杠杆；只需 `|Returns|` 抬升 `~4.1%` 或 `Sharpe +0.04` 即可突破 `Fit >= 1.00` 并触发广州 `AUTO-PC` 变现。
     - 同步排除低效路径：USA `close_return_quantile_1_1day` 经实查 20 条 FULL 证实平滑降换手后 `Sharpe` 跌至 `1.22–1.28`、`Fitness` 天花板 `0.76`，本轮不盲投。
  3. **严格单轴控制变量 `2 × 8 = 16 FULL` 规格**（全 `delay=1`, `maxTrade="ON"`, `nanHandling="OFF"`, `lambda_max=1`, 零 `+`/`*`/`trade_when`, `<=2` 类, 100% 命中广州 `EUR.json`）：
     - **`-001.json`（8 FULL，纯设置层单轴收益/中性化杠杆，围绕精确 `0mGZXnR2` 表达式 `E0`）**：
       1. `EUR_0MGZ_TR08`：`truncation 0.06 -> 0.08`
       2. `EUR_0MGZ_TR10`：`truncation 0.06 -> 0.10`
       3. `EUR_0MGZ_D0`：`decay 5 -> 0`（释放与 `tvr=0.10` 的双重平滑）
       4. `EUR_0MGZ_D10`：`decay 5 -> 10`（顺 `O06dNK7q -> 3qGmXg90 -> 0mGZXnR2` 单调增益）
       5. `EUR_0MGZ_NEUT_SF`：`neutralization FAST -> SLOW_AND_FAST`
       6. `EUR_0MGZ_NEUT_RAM`：`neutralization FAST -> REVERSION_AND_MOMENTUM`
       7. `EUR_0MGZ_NEUT_SECTOR`：`neutralization FAST -> SECTOR`
       8. `EUR_0MGZ_NEUT_INDUSTRY`：`neutralization FAST -> INDUSTRY`
     - **`-002.json`（8 FULL，单轴表达式层收益放大 / TVR 目标 / 窗长与分组微调）**：
       9. `EUR_0MGZ_SP15`：外层 `signed_power(E0, 1.5)`
       10. `EUR_0MGZ_SP20`：外层 `signed_power(E0, 2.0)`
       11. `EUR_0MGZ_TVR05`：`target_tvr 0.10 -> 0.05`
       12. `EUR_0MGZ_TVR15`：`target_tvr 0.10 -> 0.15`
       13. `EUR_0MGZ_TVRHUMP10`：`ts_target_tvr_decay -> ts_target_tvr_hump(..., target_tvr=0.10)`
       14. `EUR_0MGZ_MWS126`：`mws59` `ts_av_diff` 窗长 `66 -> 126`
       15. `EUR_0MGZ_RSK_SECTOR`：`rsk70` 内层分组 `industry -> sector`
       16. `EUR_3QGM_TR08`：无 TVR 母体 `3qGmXg90`（`Fit=0.97, TO=7.01%, Mgn=11.43bp, Lad=2.12`）单轴 `truncation 0.06 -> 0.08`
- **入队前必做四重预检**：本地 `ExprValidator` + 广州实盘 `_validate_normal_spec` + 广州 `EUR.json` `validated_categories` + `LedgerStore.has_completed_fingerprint` 查重（要求 `errs=0, fp_dups=0`），并通过 `wq_os_ctl.py --ssh guangzhou status --summary --require-live` 复核服务后经标准入口 `enqueue` 提交并收执结束本轮。
