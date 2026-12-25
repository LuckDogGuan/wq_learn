# WorldQuant BRAIN D1 Margin 提升优化手册（Margin ≥ 10 bp 实战指南）

> **适用范围**：D1 `REGULAR`（RA）与 `REGION_AGNOSTIC`（ARC）因子；硬约束：`Margin ≥ 10.0 bp`（`0.0010`），零 `+`/`*`/`trade_when`，`lambda_max ≤ 1`，每条 ≤2 个数据类别。
>
> **核心公式**：
> $$\text{Margin} = \frac{2 \times \text{Returns}}{\text{Turnover}}$$
> 提升 Margin 本质上只有两条路：**① 剔除无收益/弱信号的交易股票（压低无效换手、把权重集中到高赔率尾部）**；**② 剥离过度平滑或低效算子（在不拉高换手的前提下释放 Returns）**。

---

## 一、五级实战提 Margin 杠杆（按实测收益与副作用排序）

### 杠杆 1：剥离冗余 `quantile(..., driver="gaussian")` → 改 `signed_power(subtract(x, 0.5), p)`（**最有效、副作用最低**）
- **原理**：对 `min(rank(A), rank(B))` 或 `[0, 1]` 秩信号套 `quantile(..., driver="gaussian")` 会把中间 60% 的弱信号拉成高斜率线性区，导致大量无 alpha 的中间股票天天来回换手、稀释单位换手收益；改用 `signed_power(subtract(x, 0.5), p)`（`p ∈ [1.6, 2.2]`）会在 `0.5` 附近自然形成平坦死区、把仓位集中在高确定性两翼。
- **实测战果（2026-12-21 Wave 13–14）**：
  - `58ANMg2n` → **`omJovjav`**（`USA/SHORTINTEREST`）：剥离 `quantile` 改 `signed_power(..., 2.0)` + 分支 B 切 `subindustry`，**Margin `9.51 → 10.74 bp`**，Sharpe `1.60 → 1.74`，PC `0.7005 → 0.6844`（全绿可交）。
  - `d53eZgNJ` → **`ZYdm32dQ`**（`USA/SHORTINTEREST+EARNINGS`）：剥离 `quantile` 改 `signed_power(..., 1.8)`，**Margin `7.24 → 17.11 bp`**（+136%），`0-FAIL`。
  - `N1JkAVGo` → **`kqWJeL5l`**（`USA/SOCIALMEDIA`）：剥离 `quantile` 改 `signed_power(..., 2.0)`，**Margin `8.87 → 10.33 bp`**，Sharpe 稳在 `1.94`。
- **注意**：`p > 2.2` 容易触碰 `CONCENTRATED_WEIGHT`（尤其在 `TOP700` / `MINVOL1M` 等小池），建议从 `1.6 → 1.8 → 2.0` 递增测试。

### 杠杆 2：显式死区门控 `if_else(greater(abs(z), thr), z, 0)`（**直接筛除无收益交易股票**）
- **原理**：在 `zscore` / 去均值信号上直接把 `|z| <= thr`（例如 `thr ∈ [0.15, 0.25]` 对应 `rank-0.5`，或 `thr ∈ [0.6, 0.9]` 对应标准正态 `zscore`）置 `0`，彻底不交易中间噪音股票。
- **实测战果**：
  - ARC **`MPe3LYkM`**（`imb5_score × rsk60_offer`）：叠加 `|z| > 0.8` 死区 + `ts_target_tvr_hump(0.08)`，ASI 子本 `9qdW7xgV` 达 **`M = 10.80 bp`**（`0-FAIL`），EUR 子本 `A1rv7V6g` 达 **`M = 9.51 bp / Sh = 2.03`**（`PC = 0.5550`）。
  - `58ANMg2n` 死区版 **`Vkmdlrm8`**（`|x - 0.5| > 0.15` + `signed_power(2.0)`）：**Margin `9.51 → 10.48 bp`**（`0-FAIL`）。
- **注意**：死区阈值过大（如 `z > 1.2`）会触发 `LOW_SUB_UNIVERSE_SHARPE` 或权重集中失败，必须搭配 `truncation ∈ [0.04, 0.08]` 兜底。

### 杠杆 3：`ts_target_tvr_hump(..., lambda_min=0, lambda_max=0.9, target_tvr=...)`（**精准锁换手降摩擦**）
- **原理**：相比固定 `ts_decay_linear` 无差别拖慢信号（导致 Returns 和 Turnover 同比例下降、Margin 不升反降），`ts_target_tvr_hump` 只在换手超标时施加局部阻尼，保住核心 Alpha 收益的同时把 `Turnover` 压到 `0.07–0.11` 黄金区间（注意 `lambda_max <= 1` 护栏，推荐 `0.85–0.90`）。
- **适用场景**：
  - 信号本身 Sharpe 高（`> 1.9`）但换手偏高（`0.16–0.28`）、Margin 卡在 `6–9 bp` 的短中期事件/不平衡因子（如 `imb5`、`snt`、`news`）。
  - `target_tvr` 推荐从 `0.08 → 0.10 → 0.12` 扫频，避免低于 `0.06` 导致信号滞后、Sharpe 崩塌。

### 杠杆 4：Settings 联合微调（`decay` / `truncation` / `neutralization` / `maxTrade`）
- **`truncation`**：从 `0.01–0.02` 放宽至 `0.04–0.08`（单票权重上限放开，允许高置信度尾部贡献更高 Returns，通常能直接带来 `+1.5 ~ +3.0 bp` Margin，同时检查 `CONCENTRATED_WEIGHT`）。
- **`decay`**：
  - 对高频/中频信号（`T > 0.18`），小幅加 `decay = 4 → 8 → 12` 可降换手提 Margin；
  - 对已经内置长 `ts_decay_linear(22..44)` 的信号，**反向降低 `decay`（如 `14 → 6` 或 `0`）** 反而能释放被过度平滑掉的 Returns、拉高 Margin。
- **`neutralization`**：
  - 过细的中性化（如 `SUBINDUSTRY`）有时会切掉跨行业真实收益，放宽到 `INDUSTRY` / `SECTOR` / `REVERSION_AND_MOMENTUM` / `FAST` 可在保 Sharpe 下提升 Returns 与 Margin；
  - 反之，若主分支是全市场拥挤信号，把**内部 `group_zscore` 切到 `subindustry`**（如 `omJovjav`）既能提纯信号又能同时降 PC。

### 杠杆 5：算子精简与信号层级校验（**避坑准则**）
- **不要对稀疏事件/情绪打分盲目加长平滑**：实测 `N1JkAVGo` 中对 `market_relevance_score_16` 加 `ts_decay_linear(15)` 或 `ts_zscore(66)` 会导致 Sharpe 从 `1.95` 暴跌至 `0.83 / 1.37`；保留原 `rank(ts_backfill(field, 21))` 即可。
- **不要为了提 Margin 引入第 3 个数据类别**（如顺手乘 `adv20`/`returns` 破掉 ≤2 类别红线）；优先在现有 1–2 个类别内用非线性重塑 + 死区 + 换手锁完成提 Margin。
- **检查 `Fitness` 与 `Margin` 的联动**：`Fitness = Sharpe * sqrt(|Returns| / max(Turnover, 0.125))`；把 `Turnover` 压向 `0.10–0.125` 拐点且用 `signed_power`/死区保住 `|Returns|`，往往能**同步抬升 Margin 与 Fitness**（甚至冲刺 Double-2）。

---

## 二、标准排查与提 Margin 决策树（单轮 6–8 变体模板）

遇到 **`0-FAIL` 但 `Margin < 10.0 bp`** 的候选时，按以下固定顺序生成 1 轮（6–8 条）对照变体：

1. **变体 1–2（去冗余非线性）**：剥离 `quantile(..., "gaussian")`，改为 `signed_power(subtract(x, 0.5), 1.8)` 与 `2.0`。
2. **变体 3–4（死区过滤噪音）**：加入 `if_else(greater(abs(x), thr), x, 0)`（秩信号 `thr=0.15/0.20`，zscore 信号 `thr=0.7/0.85`）。
3. **变体 5–6（换手锁）**：外层包 `ts_target_tvr_hump(..., lambda_min=0, lambda_max=0.9, target_tvr=0.08/0.10)`。
4. **变体 7–8（Settings 释放）**：放宽 `truncation`（`0.06` 或 `0.08`）+ 调整 `decay` 或 `neutralization`（同时兼顾降 PC）。

> 每次只动 1–2 个杠杆，结果统一记录至 `docs/agents/OPTIMIZATION_LEDGER.json`（标 `[有效]` / `[无效]`）。
