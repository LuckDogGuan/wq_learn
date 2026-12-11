# Route ⑦ 入队计划：`S3-ASI-OMRG-D2-MGN10-V2-20261211`

- **创建时间（CST）**：2026-12-11 08:20 CST（`STANDARD_AUTONOMOUS_OPTIMIZATION`，快照 `2026-12-11T07:59:37+08:00`，今日 `daily_used=4,208/4,800`，`dispatch_remaining=592`，`api_remaining=4,826`，`official_activity=1,692`，总余量 `20,217` 条 / `5.76d` / `runway=4.21d`，`refill_needed=false`）
- **坐标与类型**：`ASI / MINVOL1M / D1` · 合规两类点塔 · `2 × 8 = 16 FULL`，`priority=1`，`handoff=NEXT_BATCH`
- **为什么本轮锁定单一主卡点「解冻重投 `omRgx305` 双2 + `Margin >= 10bp` 升级 & 实盘目录已验正交低 PC 点塔簇」**：
  1. **昨日主攻冻结根因已定位（`0/16` 未执行）**：2026-12-10 19:21 CST 入队的 `S3-ASI-OMRG-D2-MGN10-20261210` 于 `2026-12-10T15:16:27Z` 启动 0.09s 即被广州 JobOS 冻结（`Invalid JobOS batch specification`），原因为 `-002.json` 中 3 个 `model39/model25` 字段（`region_value_momentum_rank_float`, `industry_value_momentum_rank_float`, `ev_to_ebitda_relative_score`）未登记在广州实盘 `/root/worldquont/data/job_os/metadata/ASI.json`（961 字段）中；而 `-001.json` 全部 8 条及 `-002.json` 前 4 条 + `risk60` 均 100% 通过实盘 `validated_categories`，**16 条实验迄今 1 条未跑**。
  2. **正式可交库存已破冰 + GLB 批8 通道仍有资源报错与 429**：
     - **`omRgx305`**（`ASI/MINVOL1M`, `fundamental44+imbalance5`, `2.0×` 塔）已于 `2026-12-10T15:35:43Z` 通过广州正式终检成为唯一 **`READY = 1`**（`Sh=2.88, Fit=1.77, TO=10.88%, Mgn=8.70bp, SC=0.138, PC=0.5509`，`readback_tags=['RA_CAT_FUNDAMENTAL', 'RA_CAT_IMBALANCE', 'RA_READY', 'Useful']`）；
     - 过去 6 小时 `GLB/TOPDIV3000` 虽在 1–2 条小批自动精修（`S3-REF-*`）中跑通 15/19 FULL 并出双2 `MPd1216k`（`Sh=2.35, Fit=2.18, Mgn=17.23bp, EMEA=1.18 PASS`），但其 **`PC=0.8385`**（`PC_RESCUE`, `rescue_eligible=False`），且 GLB `batch=8` QUICK 仍出现 `1,448` 次 `HTTP 429` + `584` 次 `Sim ERROR: Your simulation probably took too much resource.`，在 `GLB_batch=8` 线上配置下暂不人工投递 8 条批 GLB FULL。
     - 反观 `ASI/MINVOL1M` 批 8 FULL 100% 稳定完结，且距 `13:00 CST` 换日尚余 `dispatch_remaining=592`，`16 FULL` 可于换日前全数跑完并进入晚间日终终检。
  3. **精确控制变量 `2 × 8 = 16 FULL` 设计**（全 `maxTrade="ON"`、零 `+`/`*`/`trade_when`、零 `hump`、每条严格 `<= 2` 类、100% 通过广州 `/root/worldquont/data/job_os/metadata/ASI.json` 实盘 `validated_categories`）：
     - **`-001.json`（8 FULL，单轴围绕 `omRgx305` 攻克双2 `Fit>2.00` + `Margin>=10bp`）**：
       1. `OMRG_W252`：`imb5` `ts_zscore` 窗长 `126 -> 252`；
       2. `OMRG_W504`：`imb5` `ts_zscore` 窗长 `126 -> 504`；
       3. `OMRG_D0`：`decay 3 -> 0`（沿 `pwxKzQWb` `+0.11 Fit` 增益）；
       4. `OMRG_D5`：`decay 3 -> 5`（温和压 `TO -> ~8.5%` 抬 `Mgn >= 10.5bp`）；
       5. `OMRG_SP15`：外层 `signed_power(..., 1.5)`（`TO < 0.125` 拐点下集中权重抬 `|Returns|` 分子）；
       6. `OMRG_SP20`：外层 `signed_power(..., 2.0)`；
       7. `OMRG_NEUT_SECTOR`：中性化 `COUNTRY -> SECTOR`；
       8. `OMRG_GRP_SECTOR`：内层分组 `industry -> sector`。
     - **`-002.json`（8 FULL，4 条高胜率双2/低 SC 变体 + 4 条 `ASI.json` 已验正交点塔簇）**：
       9. `OMRG_W252_D0`：`W252 + d=0`（双2 领跑）；
       10. `OMRG_W252_D5`：`W252 + d=5`（`Mgn >= 12bp` 领跑）；
       11. `OMRG_TSR126`：`ts_rank(ts_backfill(imb5_score, 21), 126)` 秩平稳低 SC/PC 变体；
       12. `OMRG_DUAL_MAXRANK`：`reverse(min(rank(reverse(A)), rank(reverse(B))))` 对偶多头峰值低 SC 簇；
       13. `ORTHO_SI5_MAXDEC_IMB126`：`shortinterest5` (`max_price_decrease_ratio`，QUICK `3q1zQG16` 双2 `Sh=3.62, Fit=2.45, Mgn=9.15bp`) × `ts_zscore(imb5_score, 126)`（`industry`, `COUNTRY d=3 tr=0.08`, `imbalance+shortinterest`）；
       14. `ORTHO_SI5_MAXDEC_IMB252_D5`：`shortinterest5` × `ts_zscore(imb5_score, 252)`（`COUNTRY d=5 tr=0.08`, 降 `TO` 推 `Mgn >= 11bp` + 保 Robust）；
       15. `ORTHO_RSK60_IMB126`：`risk60` (`reverse(vec_avg(lending_fee_bid_rate))`, `59.6bp` 底仓) × `ts_zscore(imb5_score, 126)`（`industry`, `COUNTRY d=3 tr=0.08`, `imbalance+risk`，将 `E5Nejj8P` 从 `66+country*industry` 升级至 `omRgx305` 已证范式）；
       16. `ORTHO_RSK60_IMB252`：`risk60` × `ts_zscore(imb5_score, 252)`（`industry`, `COUNTRY d=3 tr=0.08`, `imbalance+risk`）。
- **入队前必做四重预检**：本地 `ExprValidator` + 广州实盘 `daemon_ra_runner._validate_normal_spec` + 广州实盘 `ASI.json` `validated_categories` + `sim_tasks` `dups=0` 查重，全部 16/16 零错零重后再经 `wq_os_ctl.py --ssh guangzhou enqueue` 入队收执即止。
