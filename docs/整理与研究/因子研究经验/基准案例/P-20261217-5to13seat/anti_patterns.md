# Anti-Patterns — P-20261217-5to13seat

> **盲测禁看**。记录本会话中花了预算但无效、或会导致错误结论的方向与操作（来自 `OPTIMIZATION_LEDGER.json` 与 transcript）。

## 1. 硬红线类（一票否决）

| 反例 | 事实 | 结论 | 证据 |
|---|---|---|---|
| 3–4 类别混拼 | `LL82Y1EL` 为 3 类（IMBALANCE+INSIDERS+EARNINGS, eff=0）；`gJr5xGRe/pwWpnYKo/np6XlP13` 为 4 类（eff=0） | 全部放弃并清标；构建前静态锁死 `categories <= 2` 且 `effective >= 1` | INEFF-87; transcript step 414 |
| 未授权提交/并发 PC/白天调 PC | 13:00–15:59 CST 为 `pc_skip_hours_cst`；PC 需 0 模拟后单槽独占 | 禁止；提交仅限 20:00–次日 12:45 CST | playbook 首段; HANDOFF_20261216_140016 |

## 2. 算子/分布语义类

| 反例 | 事实 | 结论 | 证据 |
|---|---|---|---|
| `ts_target_tvr_decay/hump` 包在 `quantile(cauchy)` 外层 | 无限方差极值主导日 TVR，动态衰减锁死到 1.0，Sharpe 2.62→0.16–0.54 | 严禁；`ts_target_tvr_*` 只包有界信号（gaussian/tail/signed_power） | INEFF-97 |
| 单调变换放在 `quantile(gaussian)` 内层 | `scale(long,short)` / 单调 `signed_power` 放内层，S/F/T 完全相同（zero effect） | 非对称缩放必须放 `quantile` 外层或不使用 `quantile` | INEFF-92 |
| 2 参数 `group_mean(x, group)` | 平台报 `Invalid number of inputs: 2, should be 3` | 必须写 `group_mean(x, 1, group)`；语法错误不证明字段无效 | INEFF-90; rule:workflow-syntax-error-not-field-verdict |
| `hump(0.01)` 套在低幅值/换层信号上 | ASI SW-02 Sharpe 从 2.25 暴跌至 -0.84 | 低幅值/换层信号慎用 hump | INEFF-90 |

## 3. 拥挤度/PC 类

| 反例 | 事实 | 结论 | 证据 |
|---|---|---|---|
| 单集高拥挤只调 decay/中性化 | GLB `mdl110_score` PC=0.9875（ge70=1790）；USA IV SUBINDUSTRY PC=0.8764（ge70=770） | ge70 > 50 直接止损或做严格 2 类正交融合 | INEFF-90 |
| 单集 `imb5_score` 反复调参 | PC 地板 0.7325–0.7906（ge70=3+）；ASI A-20 单字段最低 0.7412 | 必须配强正交第二腿（如 fundamental44/pv60r） | INEFF-93; INEFF-84 |
| ASI 单集 `rsk60_offer` | 头条 Sharpe 2.0–2.74，但 robust ratio 持续 <0.90；ci+FAST 最多 ~85% | 停止 ASI 单腿 risk60；不要在尾部压缩（sp0.5）同时杀 Sharpe/JPN | INEFF-94; INEFF-86 |
| GLB 冷门集盲扫 | 约 80 条盲扫仅 4 条弱中信号，命中率 <3% | 不盲扫 ac=0 纯噪声冷门集；从高分/主题/已验种子出发 | INEFF-89; INEFF-95 |
| 旧 SC/PC 标签直接推进 | EUR 1YGb19Gm/ZYX3k2O0/kq8rEEAl 重算 120-OS SC=0.978–0.9997 | 必须对齐最新 120+/121-OS 重算 | INEFF-91 |

## 4. 设置/平滑/迁移类

| 反例 | 事实 | 结论 | 证据 |
|---|---|---|---|
| US_SHORT SW-02 重衰减 | d=3 Sharpe 2.13 → d=15–20 跌至 1.14–1.37 | 快衰减信号不能吸收 d>=10 平滑 | INEFF-96 |
| 高频 1-day 单字段拉长平滑 | USA `rK9KaKq8` S=1.76→1.32（F 0.68→0.94） | 平滑是局部杠杆，不保证提 2Y/Sharpe | INEFF-85; rule:operator-smoothing-is-local-tradeoff |
| 多轴同时改 | 一次更换 winsorize、group_zscore、分组轴、窗口，S 0.96→0.59 无法归因 | 固定字段/方向/设置后单轴对照 | INEFF-71; rule:workflow-change-interpretable-axis |
| GLB 多宇宙/多 VECTOR 混装 | Wave 1 GLB_B2 6/6 ERROR、Wave 6 12/12 OOM | GLB 每批 ≤4 条、单一 Universe、最多 1–2 个数据集 | INEFF-88 |
| EUR 低覆盖字段改 `nanHandling=OFF` | `earnings_sent_matrix` 50.6% 覆盖，关 nanHandling 后 RAM S=1.24–1.26 | 低覆盖字段严禁误改 OFF | INEFF-74 |
| 多集因子只卡 IS_LADDER / 单集只卡 LOW_2Y | ATOM/RA 规则不对称 | 仅卡 LOW_2Y 的单集拼正交第 2 集转 RA；仅卡 IS_LADDER 的多集拆回单集做 ATOM | 蓝图盲区 A |

## 5. ARC 延伸反例

| 反例 | 事实 | 结论 | 证据 |
|---|---|---|---|
| `mdl110` 高拥挤腿做 ARC | 2R 0-FAIL 但 EUR PC=0.8844 / GLB PC=0.8426 | 高拥挤单腿不能凭 0-FAIL/跨族相关低判交付 | INEFF-104 |
| 低 alphaCount 不等于低 PC | `model243`（ac=136）GLB Double-2 但 PC=0.7976；外置 adv20 门控 USA S 2.07→1.66 | 警惕综合打分模型字段；集中度问题降幂次/truncation | INEFF-102 |
| 临界 PC 拉长 decay | fnd17 x pv47 GLB PC 0.6863 (d=10) → 0.7006/0.7020 (d=15) | 0.68 临界区保留 d=10 或换非拥挤腿 | INEFF-103 |
| ROE 信号强加 adv20 门控 | EUR S 2.40→1.66→1.32，Fitness 跌破 1.0 | 改配大盘强动量腿（model39） | INEFF-106 |
| ARC 数组 POST / 并发 >6 子槽 | `REGION_AGNOSTIC` 数组 16 子项 ERROR/CANCELLED；7/8 子槽触发 429 | 单对象 POST；在途子槽 ≤6 | ROUTE8_RUN_LOG.md 2026-12-16 |
