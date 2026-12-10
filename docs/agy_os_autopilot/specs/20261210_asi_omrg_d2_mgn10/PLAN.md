# Route ⑦ 入队计划：`S3-ASI-OMRG-D2-MGN10-20261210`

- **创建时间（CST）**：2026-12-10 19:20 CST（`STANDARD_AUTONOMOUS_OPTIMIZATION`，距上次模板轮动 `34.73h`；今日已用 `1,090/4,800`，`dispatch_remaining=3,710`，总余量 `22,869` 条 / `6.31d`，`refill_needed=false`）
- **坐标与类型**：`ASI / MINVOL1M / D1` · 合规两类点塔（`2.0×` Tower）· `2 × 8 = 16 FULL`，`priority=1`，`handoff=NEXT_BATCH`
- **为什么本轮锁定单一主卡点 `omRgx305 双2 + Margin>=10bp 升级 & 正交第二簇拓展`**：
  1. **规避 GLB 批8 平台资源报错**：过去 3 小时（`08:00Z–11:12Z`）`GLB/TOPDIV3000` `batch=8` QUICK 仍有 `284/628 (45.2%)` 命中 `Sim ERROR: Your simulation probably took too much resource.`，GLB FULL 仅 1 条/批跑通（`KPvGR5rp`, `ZYgEzM5d`）；反观 `ASI/MINVOL1M` 今日 3 批 28 条 S34 FULL 完成率 **100% (28/28)**、零资源报错，每批 3–5 分钟完结。
  2. **今日实证突破与纯 ATOM 排雷（`EFF-61` / `INEFF-64`）**：
     - 纯单集 `imbalance5` ATOM（`0mxzkZeq`, `1YOzxz8z`, `JjovxGQn`, `qMO6WN0O`, `d5YROZ1J`, `O0Rx3p9R`, `P0xOVppJ`, `N1LRZppo`）虽然 8 条全过 RA 0-FAIL，但广州 `job_os_daily_final` 实测 **`PC = 0.7809–0.8186`（`PC_ABANDON_CROWDED_OR_FAR`）**，确认单集 `imb5` 拥挤止损；
     - 而将 `ts_zscore(ts_backfill(imb5_score, 21), 126/66)` 与 `fnd44_factor_benford` 用 `min(rank(...), rank(...))` 组合后，**同时打穿 Robust 硬线（`+0.09` 冗余）与 PC 拥挤壁垒（直降 `-0.26` 至 `0.50–0.55`，`>=0.60` 桶为 `0`！）**，已产出 **3 条 `0-FAIL + PC_PASS_STRICT + 2.0× Tower`** 候选待今晚 `20:00 CST` 广州日终终检：
       - **`omRgx305`**：`Sh=2.88, Fit=1.77, TO=10.88%, Mgn=8.70bp, Lad=2.16/2.02, JPN=1.58, Rob=2.68/2.59, SC=0.138, PC=0.5509`（`PRECHECK_USEFUL`）；
       - **`YP8gVVEA`**：`Sh=2.67, Fit=1.56, TO=12.42%, Mgn=6.90bp, SC=0.170, PC=0.5266`（`PRECHECK_USEFUL`）；
       - **`2r9Ngg65`**：`Sh=2.44, Fit=1.35, TO=12.34%, Mgn=6.22bp, SC=0.187, PC=0.5041`（`CLUSTER_RESERVE`）。
  3. **精确主卡点**：`omRgx305` 距 **双2（`Fit > 2.00`）仅差 `0.23`**、距 **Q4 优选 `Margin >= 10bp` 仅差 `1.30bp`**；由 `Fitness = Sharpe * sqrt(|Returns| / max(TO, 0.125))` 可知当前 `TO=10.88% < 12.5%` 分母锁死，必须单轴抬升 `|Returns|`（更长稳态窗 `252/504`、降过度平滑 `d=0`、尾部信念加权 `signed_power(1.5/2.0)`、宽分组/宽中性化 `sector/SECTOR`）或温和降 `TO` 至 `~8.5%`（`d=5`）冲过 `>=10bp`；同时复用该「`imb5 ts_zscore(126)` + `min(rank, rank)`」已证范式，向 3 个高 Margin 正交集（`model39` 17.7bp / `model25` 51.6bp / `risk60` 59.6bp）拓展第二正交低 PC 点塔簇。
- **控制变量 `2 × 8 = 16 FULL` 设计**（全 `maxTrade="ON"`、零 `+`/`*`/`trade_when`、零 `hump`、每条严格 `<= 2` 类）：
  1. `S3-ASI-OMRG-D2-MGN10-20261210-001.json`（8 FULL，严格单轴围绕 `omRgx305` 冲双2 + `Mgn >= 10bp`）：
     - `OMRG_W252`：`imb5` `ts_zscore` 窗长 `126 -> 252`（保 Robust 过线同时抬 `|Returns|` 降 `TO`）；
     - `OMRG_W504`：`imb5` `ts_zscore` 窗长 `126 -> 504`（精准桥接 `omRgx305` 与 `vRZvWeb3` 双2 14.4bp 帕累托前沿）；
     - `OMRG_D0`：`decay 3 -> 0`（复刻 `pwxKzQWb` `d=0` `+0.11 Fit` 增益）；
     - `OMRG_D5`：`decay 3 -> 5`（温和压 `TO -> ~8.5%` 直推 `Mgn > 10.5bp`）；
     - `OMRG_SP15`：外层 `signed_power(min(rank, rank), 1.5)`（集中双确认高信念权重抬 `|Returns|`）；
     - `OMRG_SP20`：外层 `signed_power(min(rank, rank), 2.0)`（测 `|Returns|` 峰值与集中度边界）；
     - `OMRG_NEUT_SECTOR`：中性化 `COUNTRY -> SECTOR`（更宽中性化释放收益分子）；
     - `OMRG_GRP_SECTOR`：内层分组 `industry -> sector`（顺应 `industry > country*industry` 的宽分组增益）。
  2. `S3-ASI-OMRG-D2-MGN10-20261210-002.json`（8 FULL，4 条高胜率双2/低 SC 变体 + 4 条第二正交高 Margin 低 PC 簇）：
     - `OMRG_W252_D0` / `OMRG_W252_D5`：`W252` 配 `d=0`（冲双2）与 `d=5`（冲 `Mgn >= 12bp`）；
     - `OMRG_TSR126`：`ts_rank(ts_backfill(imb5_score, 21), 126)` 秩平稳替代，降极值噪声保 Robust + 降 SC/PC；
     - `OMRG_DUAL_MAXRANK`：`reverse(min(rank(reverse(A)), rank(reverse(B))))` 对偶多头峰值结构（天然低 SC 互补簇）；
     - `ORTHO_M39_REG_IMB126`：`model39` (`region_value_momentum_rank_float`, 正向 `17.7bp`) × `imb5(126)`（`model+imbalance` 2.0×）；
     - `ORTHO_M39_IND_IMB126`：`model39` (`industry_value_momentum_rank_float`, 正向 `Sh=2.35`) × `imb5(126)`；
     - `ORTHO_M25_EV_IMB126`：`model25` (`ev_to_ebitda_relative_score`, 正向 `51.6bp`) × `imb5(126)`；
     - `ORTHO_RSK60_IMB126`：`risk60` (`reverse(vec_avg(lending_fee_bid_rate))`, `59.6bp`) × `imb5(126)`（修复 `E5Nejj8P` Robust `1.72/1.83` 近线）。
- **入队方式**：经本地 `ExprValidator` + 广州实盘 `load_normal_spec` / `validated_categories` + `sim_tasks` 去重零错预检后，上传至 `/root/worldquont/data/job_os/normal_inbox/`，由标准入口 `wq_os_ctl.py --ssh guangzhou enqueue` 入队收执即止。
