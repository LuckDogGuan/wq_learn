# D1 因子「先减后加」与虎哥残差 (`TIGER-04`) 固化 SOP 与模板/字段手册

> **最后更新**：2026-12-15  
> **适用范围**：WorldQuant BRAIN D1 (`delay=1`) 四大主地区（`GLB` / `EUR` / `USA` / `ASI`）  
> **核心纪律**：**先做减法去噪，再精准做加法；严格控制变量前后对照（A/B）；每轮锁定最多 3 个大方向 × 6–8 个大胆假设；单因子最多给足 4 轮不同轴迭代（不因前 1–2 轮失败轻言放弃）；只要计算了 SC/PC 无论过与不过必须立刻 `PATCH` `name` 与 `tag`（`Useful` / `SC_PASS` / `SC_FAIL`）防重复计算。**

---

## 一、标准作业流程（SOP）

```mermaid
flowchart LR
    A["1. 诊断原因子/模板<br/>识别多余嵌套算子"] --> B["2. 先做减法 (A/B对照)<br/>剥离 group_zscore/winsorize/多余平滑"]
    B --> C{"指标/Margin/EMEA 提升?"}
    C -- "是" --> D["3. 精准做加法 (单轴)<br/>只加 1 个有效轴: decay / country / TIGER-04"]
    C -- "否 (如慢信号)" --> E["保留原轻量包装<br/>只调 decay/中性化"]
    D --> F["4. 独占窗口验 PC + SC<br/>排空仿真池 -> PC < 0.70 & SC < 0.65"]
    F --> G["5. 自动打标 & 入账<br/>Useful / SC_PASS + OPTIMIZATION_LEDGER"]
```

### 1.1 「先减后加」操作清单
1. **第一刀（必砍高噪声算子）**：
   - 剥离 GLB 双支表达式中每个分支强行套上的 `group_zscore(..., subindustry)`（会严重吃掉跨行业收益和 EMEA Sharpe）。
   - 剥离有界算子（`ts_rank`、`group_rank`）或 `group_scale` 外层冗余的 `winsorize(..., std=3)`。
   - 剥离 S12 模板中 4 层嵌套的 `ts_delta + ts_zscore + winsorize + group_neutralize` 死结构。
2. **第二刀（回归极简骨架）**：
   - 双支融合骨架：`min(rank(ts_backfill(A, 21)), rank(ts_backfill(B, 21)))`（负向腿加 `reverse(...)`）。
   - 单支快筛骨架：`rank(ts_decay_linear({x}, 10))` 或 `group_rank(ts_decay_linear({x}, 10), country)`。
3. **第三刀（精准单轴做加法，每轮只改 1–2 个参数）**：
   - **提 EMEA（GLB）**：仅加 `group_zscore(..., country)` 或切 `neutralization=COUNTRY / REVERSION_AND_MOMENTUM`。
   - **提 Fitness / Margin**：按 `Fitness = Sharpe * sqrt(|Returns| / max(TVR, 0.125))`，将 TVR 压向 `0.125` 拐点（20d 中频信号用 `decay=5~10`；1d 超短频信号用 `decay=2~3`，切忌 `d=10` 过衰减）。
   - **破 PC 墙（PC 卡在 0.72~0.80）**：对 **20d+ 中频强独立主腿**，切换 **虎哥模板 `TIGER-04`**（回归残差 `rettype=0`）。

---

## 二、S12 模板前后对照实测与黑名单说明

### 2.1 S12 新旧模板同字段 A/B 实测验收表（全部 `SUBINDUSTRY d=0`, `QUICK`）

| 地区 / 验证字段 | 旧模板（已淘汰/修正） | 新模板（已验收部署） | 旧 S / F / TVR | 新 S / F / TVR | 实测结论与说明 |
|---|---|---|---:|---:|---|
| **GLB** `mq60` | `SPC-NEW-GLB-01` (4层嵌套, 0/953命中) | **`SPC-NEW-GLB-03`**: `rank(ts_decay_linear({x}, 10))` | `-0.42 / -0.05 / 72.1%` | **`+1.20 / +0.74 / 14.5%`** | **大胜**：极简 2 算子，Sharpe 2.9x、Fitness 15x、换手降 80% |
| **GLB** `img60` | `SPC-NEW-GLB-01` | **`SPC-NEW-GLB-03`**: `rank(ts_decay_linear({x}, 10))` | `-0.27 / -0.02 / 76.1%` | **`-2.11 / -1.73 / 12.0%`** | **大胜**：`|S|` 7.8x、`|F|` 86x（`label0` 为反向信号） |
| **GLB** `mq60` | `SPC-IMP-03` (`ts_delta+ts_zscore`, 0/1359) | **`SPC-IMP-03-SUB`**: `group_rank(ts_decay_linear({x}, 10), country)` | `-0.11 / -0.01 / 59.9%` | **`+1.17 / +0.66 / 16.0%`** | **大胜**：去差分+标准化噪声，`|S|` 10.6x、`|F|` 66x |
| **EUR** `imb5_score` | `REG-EUR-01` (双平滑+ci, 0/218) | **`REG-EUR-05`**: `group_zscore(ts_decay_linear({x}, 10), country)` | `0.32 / 0.08 / 8.27%` | **`1.04 / 0.51 / 5.78%`** | **大胜**：去双平滑与稀疏 ci，Sharpe 3.25x、Margin 6.0x |
| **EUR** `imb5_score` | `SPC-NEW-EUR-01` (4层叠压, 0/219) | **`SPC-NEW-EUR-02`**: `group_rank(ts_decay_linear({x}, 5), ci)` | `-0.18 / -0.03 / 12.95%` | **`+0.87 / +0.36 / 6.74%`** | **大胜**：彻底救活死模板 |
| **EUR** `imb5_score` | `REG-EUR-04` 旧 (`signed_power(group_scale(...), 0.5)`) | **`REG-EUR-04` 新**: `signed_power(group_zscore(ts_zscore({x},66),ci), 0.5)` | `0.26 / 0.06 / 11.51%` | **`0.58 / 0.19 / 11.30%`** | **修复有效**：修正非负 `group_scale` 致 `signed_power` 退化，S 2.2x |
| **EUR** `imb5_score` | `REG-EUR-03` (`winsorize(group_zscore(ts_rank(x,126),ci),3)`) | **`REG-EUR-06`**: `group_zscore(ts_rank({x}, 126), ci)` | `0.96 / 0.40 / 10.91%` | *(A/B 抓出 `66d+country` 回退至 0.59，已修正保留 `126d+ci` 仅去 `winsorize`)* | **A/B 护栏立功**：保住 `126d+ci` 截面幅值优势 |

### 2.2 永久黑名单与语义拦截（已写入代码并部署广州）
- **`route1_dual_ring.py` (`BLACKLISTED_STAGE12_TEMPLATES`, 31 个)**：新增拉黑 5 个实证 0.00% 命中模板：`SPC-IMP-03` (0/1,359)、`SPC-NEW-GLB-01` (0/953)、`SPC-NEW-EUR-01` (0/219)、`REG-EUR-01` (0/218)、`REG-EUR-03` (0/220)。
- **`legacy_template_harvester.py` (`_SEMANTIC_BLOCK_RE`)**：自动拦截无现实意义的截面常量（`group_count`/`group_sum`/`group_mean`）、`bucket(`、`days_from_last_change(`、`ts_count_nans(`、嵌套 `ts_backfill(`、定义域 NaN 算子（`log`/`sqrt`/`inverse`）、硬编码 `> 5`、`rank(group_rank(...))` 及 `>= 504` 超长窗。

---

## 三、虎哥双字段回归模板 (`TIGER-04`, 源自 `ZZ13271`) 说明书

- **标准表达式**：`group_rank(ts_regression(rank(ts_backfill(A, 21)), rank(ts_backfill(B, 21)), 66, lag=0, rettype=0), {group})`
- **核心机制**：在 66 日时序窗口上将主信号 `A` 对背景信号 `B` 做回归并取**残差 (`rettype=0`)**，剥离 `A` 中与 `B` 共线的拥挤部分。
- **实测战果**：
  - `wp37eKkQ` (`min(rank,rank)`, PC `0.774`) → **`O0RL2Ex1`** (`d=5`, S `2.28`, EMEA `1.22`, 0-FAIL) → **`Wj3Zvpnj`** (`d=10`, S `2.05`, F `1.33`, M `8.41 bp`, EMEA **`1.25`**, 0-FAIL) → **`2r9g37QJ`** (`d=15`, S `1.96`, F `1.38`, M `9.99 bp`, EMEA `1.22`, 0-FAIL)。
  - **最震撼特征**：与原父因子 `wp37eKkQ` 的相关性从 `1.00` **暴降至 `0.1868`**（与 `MPdvX6br` 仅 `0.3419`，与 `XgVA7bQz` 仅 `0.2471`）！
- **严格适用边界（禁止乱用）**：
  - ✅ **适用**：主腿 `A` 自身为 **20d+ 中频强独立信号**（单字段 `|S| >= 1.8`）+ 副腿 `B` 为慢速背景信号。
  - ❌ **严禁使用**：
    1. `rettype=6`（残差标准差）用于有界概率/模型字段 → 实测 `58rm2ok6` S=`-0.14` (6-FAIL)，纯白噪声。
    2. 主腿 `A` 为 **1-day 超短频**（如 USA `close_return_quantile_1_1day`）或**稀疏事件**（如 EUR `imb5_score`）→ 实测 `3q1K8EaX`/`ake05NNv`/`d5YMNO5Y` S=`-0.20 ~ -0.03`，纯白噪声。

---

## 四、核心高价值字段与 4 大地区未点亮类别手册

### 4.1 GLB/TOPDIV3000 已验证强字段（含方向与最优配对）
| 字段 ID | 数据集 / 类别 | 含义与方向 | 最佳配对与配置 | 实测代表作 |
|---|---|---|---|---|
| `probability_label1_2quantile_20day_ohlcv_img` | `dl_riskfree_returns` (`other`) | 20日K线图预测上涨概率（正向 `+`） | 与 `pv_mq_5d`、`fnd44_jones_cf_accruals`、`analyst_event_60d` 配对；**必须去 `group_zscore(..., subindustry)`**，用 `COUNTRY` / `REVMOM` + `d=3~10` | `MPdvX6br` (S 2.44, F 1.82, PC 0.682 Useful)；`1YO8RAoQ` (S 2.17, F 1.69, M 12.17bp)；`Wj3Zvpnj` (`TIGER-04`, EMEA 1.25) |
| `quantile_label_2bucket_20day_ohlcv_img` | `dl_riskfree_returns` (`other`) | 20日K线图二分类标签（正向 `+`） | 与 `analyst_monthquarter_120d_5bucket_prob_label_3` 或 `fnd44_jones_cf_accruals` 配对，纯减法 + `COUNTRY d=10` | `RR9Ovnpg` (S 2.14, F 1.74, M 13.17bp, EMEA 1.11) |
| `probability_label0_2quantile_60day_ohlcv_img` | `dl_riskfree_returns` (`other`) | 60日K线图下跌概率（**反向 `reverse`**） | 慢信号，配 `analyst_monthquarter_120d` 或 `fnd44`，`COUNTRY d=10` | `9q8eRe7o` (S 1.88, F 1.63, M 15.21bp, EMEA 1.03) |
| `fnd44_jones_cf_accruals` | `fundamental44` (`fundamental`) | Jones 现金流应计项（正向 `+`） | 绝佳正交基本面腿，但**严禁套 `group_zscore(..., subindustry)`**，纯减法后 Margin 翻 2–3 倍 | `1YO8RAoQ` (M 12.17bp, `cMP=0.620`) |
| `analyst_event_60d_return_quantile5_prob2` | `global_seasonal_model` (`model`) | 60日分析师事件收益概率（正向 `+`） | `min(rank,rank)` 易撞 PC 0.77，但做 **`TIGER-04` 副腿**时产出超低相关高 EMEA 冠军 | `2r9g37QJ` / `Wj3Zvpnj` (`cWp37=0.187`) |

### 4.2 四大地区未点亮（0 alpha）高倍率类别与优先突破口
| 地区 | 未点亮高倍率类别 | 首批验证字段与当前状态 | 下一步聚焦动作 |
|---|---|---|---|
| **EUR (`TOP1200`)** | `news(1.4)`, `sentiment(1.4)`, `earnings(1.2)`, `insiders(1.1)`, `imbalance(1.0)` | `imb5_score` (`imbalance`) + `significant_value_4` (`insiders`, `reverse`) → **`P0xRkZQW`** (S 1.52, M 10.11bp, TVR 7.65%, 0-FAIL) | `S3-UNLIT-TUNE-EUR-20261215` 正在跑 `d=0/2` 与 `COUNTRY d=2` 冲线 |
| **USA (`TOP3000`)** | `sentiment(1.5)`, `other(1.4)`, `earnings(1.3)`, `option(1.3)`, `news(1.2)`, `insiders(1.1)` | `headline_news_count_normalized` (`news`) + `close_return_quantile_1_1day` (`earnings`) → **`MPdEJbKn`** (0-FAIL, `d=10` 过衰减) | `S3-UNLIT-TUNE-USA-20261215` 正在跑 `d=2/3` 与 `INDUSTRY d=2` 冲线 |
| **ASI (`MINVOL1M`)** | `analyst(1.5)`, `sentiment(1.4)`, `news(1.3)`, `other(1.3)`, `shortinterest(1.3)`, `institutions(1.2)` | 历史 `imbalance5/imb5_score` QUICK 曾打 S=4.17；`sentiment23`/`institutions6`/`shortinterest5` 因旧早停缓存跳过 | 下轮用新减法模板清理旧早停后单集重启快筛 |
| **GLB (`TOPDIV3000`)** | `news(1.3)`, `sentiment(1.3)`, `earnings(1.1)`, `macro(1.1)` | `sentiment22` (`cov=1.00, alphas=1`)、`news7` (`cov=1.00`) 因旧早停缓存跳过 | 同上，单集绕过旧早停后用 `SPC-NEW-GLB-03` 首筛 |
