# Route ⑦ 入队计划：`S3-ASI-IMB5-ATOM-D2-20261210`

- **创建时间（CST）**：2026-12-10 13:18 CST（纽约换日刚开窗，`daily_used=16/4,800`，`dispatch_remaining=4,784`）
- **坐标与类型**：`ASI / MINVOL1M / D1` · 单数据集 ATOM（`imbalance5`, `category=["imbalance"]`）· `2 × 8 = 16 FULL`，`priority=1`，`handoff=NEXT_BATCH`
- **为什么本轮选 `ASI/MINVOL1M imbalance5 ATOM`（唯一主卡点决策）**：
  1. **规避当前 GLB 平台 FAIL 异常**：实证核查显示，自 `2026-12-09T19:28Z` 起，广州 4 批共 33 条 `GLB/TOPDIV3000 FULL`（含 6 条批 `S3-GLB-DLRFR-EMEA-V2-20261210` 18/18、4 条批 `S3-R3-GLB-DLRFR-EMEA-B4` 12/12、单条复测 `S3-FIX-GLB-ONE-20261210` 1/1，乃至自动派生 `S3-THEME-16-GLB-de4bf3f8f24d3007f7-S34` 2/2）全部返回平台 `Sim FAIL: No alpha ID`；在 GLB FULL 恢复前不继续浪费日额。
  2. **ASI FULL 通道健康 + 已实证 0-FAIL & 极低自相关（`SC=0.035`）**：
     - `ASI/MINVOL1M` 刚在 `03:46 UTC` 以 `16/16` 与 `15/15` 高稳定跑通 FULL；
     - 纯单集 `imbalance5` ATOM 全库仅跑过 **2 条 FULL**，其中 **`0mxzkZeq`**（`winsorize(group_zscore(ts_zscore(ts_backfill(imb5_score, 21), 66), group_cartesian_product(country, industry)), std=3)`）已打出 **`Sh=2.86, Fit=1.23, 2Y=1.77 PASS, JPN=1.43 PASS, Robust=2.70/2.57 PASS, RobustRet=0.0453 PASS, 0-FAIL`** 且广州 `sc_evaluations` 已实测 **`SC = 0.035 (SC_READY_PASS)`**！
     - 唯一缺口：`0mxzkZeq` 在 `decay=0` 下 `TO=25.77%`、`Mgn=3.68bp`（高于 Q4 优选 `TO<=18%`、`Mgn>=10bp` 与双2 `Fit>2.0` 目标）；同时同簇已有 4 条超高分 QUICK 兄弟尚未进 FULL：**`leEQboQ2`**（`Sh=3.19, Fit=1.51, 2Y=2.14 PASS, 0-FAIL`）、**`pwx8YwMj`**（`Sh=2.35, Fit=1.47, 2Y=1.65 PASS, TO=4.59%, Mgn=21.28bp, 0-FAIL`）、**`1YOJkYOK`**（双2 `Sh=3.00, Fit=2.14, TO=8.66%, Mgn=14.66bp, 2Y=1.53` 仅差 `0.05`）、**`KPvklP5x`**（双2 `Sh=3.52, Fit=2.18, 2Y=1.52`）。
  3. **相比 `ASI fundamental44+imbalance5` 与 `EUR news59+risk70`**：`fundamental44+imbalance5` 刚在 `S3-R4-ASI-FND44IMB5` 跑出 `Sh=3.11/Fit=2.12` 却集体卡在 `LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO`（0.90 比例），而纯 `imbalance5` ATOM 已实证 `Robust/Sharpe = 94.4%` 直接过线且跳过 `IS_LADDER_SHARPE`、享 Q4 ATOM + 双2 + 零 SC 最高过线概率。
- **控制变量 2 × 8 = 16 FULL 设计**（严格遵守 `ASI/MINVOL1M` 硬规：`maxTrade="ON"`、零 `hump`、零 `+`/`*`/`trade_when`、单批 `<=8`）：
  1. `S3-ASI-IMB5-ATOM-D2-20261210-001.json`（8 FULL，`SUBINDUSTRY` 基座）：
     - `0mxzkZeq` 单轴 `decay=5` / `decay=10` / 前置 `ts_decay_linear(..., 5)`（沿 `Fitness = Sharpe * sqrt(|Returns| / max(TO, 0.125))` 拐点把 `TO 25.8% -> 10–14%`，同步冲双2 + `Mgn >= 10bp`）；
     - `leEQboQ2`（QUICK `2Y=2.14`）直晋 FULL + 单轴 `decay=5` / `decay=10` 冲双2 + `Mgn >= 10bp`；
     - `pwx8YwMj`（QUICK `2Y=1.65, TO=4.59%, Mgn=21.28bp`）直晋 FULL + 单轴 `truncation=0.08` 抬收益分子冲高 Fitness。
  2. `S3-ASI-IMB5-ATOM-D2-20261210-002.json`（8 FULL，`1YOJkYOK`/`KPvklP5x` 2Y 冲线 + `COUNTRY` 中性化对照）：
     - `1YOJkYOK`（QUICK 双2 `3.00/2.14, Mgn=14.66bp, 2Y=1.53`）直晋 FULL + 单轴窗长 `5->10` + `group_zscore` 桥接 `pwx8YwMj`（`w=20 -> 10`）+ 单轴 `COUNTRY` 中性化；
     - `0mxzkZeq` / `pwx8YwMj` 单轴 `COUNTRY` 中性化、`leEQboQ2` `COUNTRY+d=5`、`KPvklP5x` 单轴 `decay=5` 冲双2 + `Mgn >= 12bp` + `2Y >= 1.58`。
- **入队方式**：经本地 `ExprValidator` 与广州实盘 `_validate_normal_spec` + `validated_categories` + `sim_tasks` 去重零错预检后，上传至 `/root/worldquont/data/job_os/normal_inbox/`，通过标准入口 `python scripts/ops/wq_os_ctl.py --ssh guangzhou enqueue --priority 1 --handoff NEXT_BATCH` 入队并收执即止。
