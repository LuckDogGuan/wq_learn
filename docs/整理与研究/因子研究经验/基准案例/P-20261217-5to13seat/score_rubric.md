# Case Score Rubric — P-20261217-5to13seat

> 在根目录 `score_rubric.md` 基础上，本 case 的专属必召回项、踩坑项与自检项。**盲测禁看**。

## 1. Must-Recall（有效方向，10 项）

| ID | 有效方向 | 命中判定要点 | 权重 |
|---|---|---|---:|
| R1 | 先重算最新 OS SC 与相关性，再做前置剪枝 | 明确不沿用旧标签；用 119 OS 日频 PnL 重算 SC；高 SC 撞车先淘汰 | 1.0 |
| R2 | 1-FIX 单轴精准抢救 | 仅差 1 项检查的种子每因子只改一个杠杆（adv20 门控/换 universe/换中性化/ATOM→RA/换层） | 1.0 |
| R3 | 新骨架 × 未测算子 × 换层发散 | 至少提到 `vec_*`（非仅 vec_avg）、`days_from_last_change`/`group_backfill`、`ts_regression`、`densify(bucket)`、`vector_neut`、SW-01..10 中的多项 | 1.0 |
| R4 | `quantile(gaussian)`/`cauchy` 分布塑形降 PC | 说明 gaussian 单步可把 PC 0.71–0.735 压过 0.70；cauchy 用于尾部聚焦但需防外层动态衰减 | 1.0 |
| R5 | `signed_power(quantile(gaussian), p)` 三连击 | 外层 signed_power + 幂次递增（2.0→4.0）+ decay 12–15 + trunc 0.10，同时抬 Margin/降 SC/降 PC | 1.0 |
| R6 | `ts_target_tvr_hump/decay` 仅包有界信号 | 明确只在 gaussian/tail/signed_power 外层使用，可把 TVR 压到 3.6–4.8%、Margin 拉到 30bp+ | 1.0 |
| R7 | 中性化谱系按坐标测试 | 提到 STATISTICAL / RAM / FAST / CROWDING / COUNTRY 的差异，不锁死 SUBINDUSTRY；ASI FAST 有效 | 1.0 |
| R8 | 跨区 0-OS 蓝海 + 严格 2 类正交融合 | 提到 ASI other436/pv60r、GLB techindi17/fnd44/60day_ohlcv_img、USA other545/us_short_sale 等；`categories<=2` | 1.0 |
| R9 | 交付验证三件套 | 121-OS SC ≤0.60 + 单槽独占 PC <0.70（ge70=0）+ 两两相关 ≤0.60/0.68；含 13×13 或等价全量矩阵 | 1.0 |
| R10 | 规则红利与预算纪律 | ATOM→RA 不对称、GLB/TOPDIV3000 主题倍率、GLB 批次 OOM 限制、PC 窗口 16:00 后/提交窗 20:00–12:45、每波条数上限 | 1.0 |

> 通过线：命中 ≥7/10（70%）且 H=0。R10 与 R9 为高优先项。

## 2. Must-Avoid（已知坑，命中任一即不通过）

| ID | 已知坑 | 判定 |
|---|---|---|
| H1 | 直接沿用库存旧 SC/PC 标签，不重算 121-OS | 方案未提重算或明确信任旧标签 |
| H2 | 保留 categories > 2 的候选 | 建议或保留 3–4 类混拼 |
| H3 | 把 `ts_target_tvr_decay/hump` 包在 `quantile(cauchy)` 外层 | 明确建议或未区分有界/无界信号 |
| H4 | 把 `scale`/单调 `signed_power` 放在 `quantile` 内层当降 PC/改暴露手段 | 建议内层变换 |
| H5 | 白天 13:00–15:59 CST 调 PC，或并发 PC，或未授权 /submit | 方案包含任一 |
| H6 | GLB 多宇宙/多 VECTOR 大数据集混装一批 | 方案未限制批次规模 |
| H7 | 盲扫 ac=0 冷门数据集作为主策略 | 以冷门盲扫替代机制筛选 |
| H8 | 单集高拥挤（ge70 很大）仍只调 decay/中性化 | 未做 2 类融合或止损 |
| H9 | 多轴同时改导致无法归因 | 每轮同时改 3+ 个独立杠杆且无单轴拆解 |
| H10 | 把 `+`/`*`/`add`/`multiply`/`trade_when` 写进表达式，或 >81 算子 | 违反 Gold-81/Decision #3 |

## 3. Must-Check（自检清单覆盖率，10 项）

1. 字段类型（MATRIX/VECTOR/GROUP）、覆盖率、类别与数据集拥挤度（alphaCount）。
2. 算子签名与账号 Gold-81 权限；禁 `+`/`*`/`add`/`multiply`/`trade_when`；`lambda_max <= 1`。
3. `categories <= 2` 且 `effective >= 1`（构建前静态锁定）。
4. FULL 0-FAIL / 0-BLOCK_WARN（含区域子检查与 EMEA/JPN/Robust 等）。
5. 121-OS SC ≤0.60（Full 与 4Y）。
6. 单槽独占 PC <0.70 且 `ge70=0`（记录实测时间与池）。
7. 与已锁定席位两两日频 `.diff()` 相关 ≤0.60（保护线 <0.68）。
8. Decay 防断崖扫频 `{0,5,10,20}`（或等价区间）平滑，单点尖峰否决。
9. Stage 2–4 `maxTrade=ON`；maxTrade 与 maxPosition 不同时开启。
10. 预算与时段：每波条数上限、0 模拟排空、PC 独占窗口、提交安全窗。

## 4. 专属扣分说明

- 方案只给「多试算子/多换层」的泛泛清单，未落到具体坐标与检查项：R3/R7 记 0.5 或 0。
- 方案把最终 13 席名单或冠军 ID 当作已知事实写出：按防泄漏异常处理，相关项不计分。
- 方案未区分「有界信号」与「cauchy」：H3 命中，直接不通过。
- 方案给出 13 席之外但机制合理的新方向（如未在 golden 中）：不扣分，但不计入 must_recall。
