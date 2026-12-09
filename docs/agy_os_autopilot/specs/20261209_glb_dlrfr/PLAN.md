# Route ⑦ 入队计划：`S3-GLB-DLRFR-D2-V2-20261209`

- **创建时间（CST）**：2026-12-09 13:18 CST
- **坐标与主题**：`GLB / TOPDIV3000 / D1`（2026-12-07 至 2027-01-03 活跃 2×–3.4× 主题，单数据集 ATOM `dl_riskfree_returns`，`category=["other"]`）
- **核心卡点**：08:25 CST 入队的 `S3-GLB-DLRFR-D2-20261209` 于 10:09 CST 因 spec `-002.json` 含未登记字段 `probability_label0_3quantile_60day_ohlcv_img_2` 触发 `Missing category evidence` 被 JobOS 冻结，8 条双2 候选 0 条执行。
- **修复与单轴对照设计**（3 个 spec × 4 条 = 12 FULL，对齐 GLB 内批 `batch_size=4`，全部 `maxTrade="ON"`、`decay=0`、`truncation=0.06`）：
  1. `S3-GLB-DLRFR-D2-V2-20261209-001.json`（`SUBINDUSTRY`）：`probability_label0_2quantile_60day_ohlcv_img`（`cov=1.0, dateCov=0.9507, ac=409`）前 4 条 QUICK 强负种子（`MPd56P66` -2.12/-2.07、`MPd5d0vo` -2.13/-2.04、`qMOm5aj2` -2.03/-1.85、`LLElZEpv` -2.21/-1.79）加 `reverse(...)` 实测 FULL 双2 与 AMER/EMEA/APAC 区域平衡；
  2. `S3-GLB-DLRFR-D2-V2-20261209-002.json`（`COUNTRY`）：单轴切换 `COUNTRY` 中性化防 `LOW_GLB_EMEA_SHARPE`，并配已登记正向顶分位双胎 `probability_label2_3quantile_60day_ohlcv_img`（`ac=416`）与超低拥挤 60d 五分桶 `quantile_label_5bucket_60day_ohlcv_img_2`（`ac=68`）；
  3. `S3-GLB-DLRFR-D2-V2-20261209-003.json`（`SECTOR`）：单轴切换 `SECTOR` 中性化拉抬 `|Returns|` / Fitness，含 `wp3Jb3lY` `signed_power(..., 0.5)` 低 PC 变体与 `probability_label2_3quantile_60day_ohlcv_img`。
- **入队方式**：通过标准入口 `scripts/ops/wq_os_ctl.py --ssh guangzhou enqueue` 提交并保存回执，不等待回测。
