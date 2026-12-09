# 多日盲筛模板总结、红黑榜与分地区物理适配刷新报告（2026-12-07）

> **统计口径**：基于广州生产 SQLite 台账截至 `2026-12-07 16:18 CST` 的全量多日 D1 盲筛数据（`Stage 1–2 QUICK` 共覆盖 350 个模板、50,000+ 条回测，严格剥离 `Stage 3–4 FULL` 精修样本以杜绝幸存者偏差）。  
> **子代理协作**：由主 Agent 导出真实统计快照 [ring42_audit_20261207.json](../../../../data/job_os/ring42_audit_20261207.json) 与 [template_audit_20261207.json](../../../../data/job_os/template_audit_20261207.json)，并发调用 **TraeWork `deepseek-v4.1-flash`**（盘点红黑榜）与 **TraeWork `DeepSeek-V4-Pro`**（设计六地物理适配骨架），经主 Agent 逐条复核 Gold-81 `ExprValidator` 与市场微观结构后定稿并刷入广州。  
> **规则坚守**：永不拉黑任何算子（仅按坐标/骨架拉黑低效模板）；严格 D1-Only；零 `+` / `*` / `trade_when`；`ts_decay_linear` 窗口锁定 `{5, 10, 20}`；`ASI` 禁用 `hump()`。

---

## 一、有用模板总结（红榜：保留与新晋 `GOOD_RING`，共 22 个）

### 1. 本次从 `UNVERIFIED_RING` 新晋升的 9 个冠军/高产模板（盲筛 223–262 样本）

| 排名 | 模板 ID | 骨架公式（`{x}` 已含 `ts_backfill`） | 全局 `≥1.25` | 全局 `≥0.80` | 分区亮点与有效原因 |
|---:|---|---|---:|---:|---|
| 1 | **`R1-unv-gscale-z66-sub`** | `group_scale(ts_zscore({x}, 66), subindustry)` | **5.5%** (14/256) | **7.4%** (19/256) | **全榜第一**：EUR 8.0%、USA 4.1%、GBR 10.0%；`group_scale` 保留截面幅值且抗极端值 |
| 2 | **`R1-unv-winz126-sub`** | `winsorize(group_zscore(ts_zscore({x}, 126), subindustry), std=3)` | **4.0%** (9/223) | **8.1%** (18/223) | 半年时序标准化 + 3σ 截尾，EUR 5.7%、USA 3.3% 双强 |
| 3 | **`R1-unv-gneut-z66-ind`** | `group_neutralize(ts_zscore({x}, 66), industry)` | **3.7%** (9/242) | **9.1%** (22/242) | `≥0.80` 命中率全榜前二，EUR 4.5%、USA 4.2% 极度均衡 |
| 4 | **`R1-unv-tsr66-sub`** | `group_rank(ts_rank({x}, 66), subindustry)` | **3.1%** (8/262) | **7.3%** (19/262) | 双重非参数排序抗肥尾，USA 4.1%、EUR 3.0% |
| 5 | **`R1-unv-dec5-gneut-ci`** | `group_neutralize(ts_decay_linear({x}, 5), GCP(country, industry))` | **2.7%** (6/226) | **8.4%** (19/226) | **多国 EUR 利器**（EUR 5.7% / 15.7%），单国 USA 仅 0.8% → 已按地区物理隔离 |
| 6 | **`R1-unv-sp05-gz-ci`** | `signed_power(group_zscore({x}, GCP(country, industry)), 0.5)` | **2.4%** (6/255) | **8.2%** (21/255) | EUR `≥0.80` 达 18.8%、`max_sh 2.18`；已限定多国 EUR/ASI 使用 |
| 7 | **`R1-unv-tsm5-gz-sub`** | `group_zscore(ts_mean({x}, 5), subindustry)` | **2.1%** (5/243) | **7.0%** (17/243) | 短窗 5 日平滑去噪，EUR 4.5% |
| 8 | **`R1-unv-tail25-z66-sub`** | `tail(group_rank(ts_zscore({x}, 66), subindustry), 0.25, 0.75, 0.5)` | **2.1%** (5/243) | **4.9%** (12/243) | **USA 专用高产**（USA 4.2% `≥1.25`），聚焦头尾 25% 强信号 |
| 9 | **`R1-unv-sp05-dec10-sub`** | `signed_power(group_zscore(ts_decay_linear({x}, 10), subindustry), 0.5)` | **1.9%** (5/261) | **5.4%** (14/261) | 10 日线性衰减 + 0.5 次幂压缩尾部，EUR 4.0% |

### 2. 继续保留在 `GOOD_RING` 的 13 个核心主力模板

| 模板 ID | 骨架公式 | 全局 `≥1.25` | 全局 `≥0.80` | 备注（地区物理分工） |
|---|---|---:|---:|---|
| **`R1-unv-winz66-ci`** | `winsorize(group_zscore(ts_zscore({x}, 66), GCP(country, industry)), std=3)` | **3.4%** (14/415) | **9.4%** (39/415) | 仅多国 EUR/ASI（禁用单国 USA 与全球 GLB） |
| **`R1-0254eecbb6c2`** | `rank(ts_zscore({x}, 66))` | **3.4%** (18/534) | **7.3%** (39/534) | **全区通用轻量冠军**，USA 达 4.8% `≥1.25` |
| **`R1-87deda3f768e`** | `signed_power(group_zscore({x}, industry), 1.5)` | **3.1%** (10/327) | **6.1%** (20/327) | `max_sh 2.37`，EUR 6.6%、GBR 10% |
| **`R1-30d0f2820363`** | `group_zscore({x}, industry)` | **2.8%** (9/324) | **5.6%** (18/324) | 极简高产，`max_sh 2.34`，GLB 负载最低（20% err） |
| **`R1-7b66bd1fc394`** | `group_neutralize(ts_decay_linear({x}, 10), subindustry)` | **2.7%** (9/329) | **5.2%** (17/329) | 低换手（均 TO ~16%），EUR 6.6% |
| **`R6-PB-ADM-01`** | `group_zscore(ts_decay_linear({x}, 20), GCP(country, industry))` | **2.1%** (7/332) | **6.0%** (20/332) | **仅限多国 EUR/ASI**（EUR 4.7%；GLB 错误 46% 已屏蔽） |
| **`R1-6f14bfbb61ee`** | `group_rank(ts_zscore({x}, 120), industry)` | **2.1%** (7/333) | **7.2%** (24/333) | 均衡全能，USA 3.0% / 7.1% |
| `R1-7de0cbb25b20` | `group_rank(ts_av_diff({x}, 66), subindustry)` | 1.8% (6/334) | 7.5% (25/334) | USA 2.9%，稳健高 0.80 命中 |
| `R1-0211769e031b` | `group_rank(ts_rank({x}, 252), subindustry)` | 1.2% (4/330) | 7.3% (24/330) | 年线分位对照 |
| `R1-cf85c9c0a40e` | `group_zscore(ts_av_diff({x}, 66), subindustry)` | 1.1% (7/649) | 5.2% (34/649) | 轻量（GLB 仅 17% err） |
| `R1-671ffc575acd` | `group_zscore(ts_mean({x}, 22), subindustry)` | 0.9% (3/331) | 5.7% (19/331) | 月度均值基准 |
| `R1-4ac476ab662b` | `group_zscore(ts_delta({x}, 22), subindustry)` | 0.9% (3/325) | 5.5% (18/325) | 月度变化基准 |
| `R1-43dff8d9cd31` | `group_rank(ts_zscore(ts_mean({x}, 5), 66), subindustry)` | 0.9% (3/334) | 5.1% (17/334) | 短平滑+中期标准化（USA 1.8%） |

---

## 二、无用/低产模板总结（黑榜：本次新增拉黑 15 个，累计拉黑 26 个）

> 以下模板全部在 **230–649 条真实盲筛样本** 下证实 `≥1.25` 为 `0` 或极低（`0.3%–0.6%`），或同时在 `GLB` 触发 `30%–35%` 资源超限，本次全部移出双环并写入 `BLACKLISTED_STAGE12_TEMPLATES`：

### 1. 从旧 `UNVERIFIED_RING` 直接拉黑的 9 个零/极低产模板

| 模板 ID | 样本数 | `≥1.25` | `≥0.80` | GLB 资源报错 | 拉黑根因 |
|---|---:|---:|---:|---:|---|
| `R1-unv-tsir252-ci` | 230 | **0 (0.0%)** | 1 (0.4%) | 23% | 年线信息比过度平滑，几乎零信号（`max_sh 0.90`） |
| `R1-unv-dlt22-dec10-ci` | 344 | **0 (0.0%)** | 6 (1.7%) | 27% | 二次衰减+差分信噪比崩塌（`max_sh 0.93`） |
| `R1-unv-dlt66-gz-ci` | 241 | **0 (0.0%)** | 4 (1.7%) | **35%** | 季度差分+GCP 负载重且 0 命中 |
| `R1-unv-tsir126-ci` | 252 | **0 (0.0%)** | 9 (3.6%) | 22% | 252 条盲筛零 1.25 突破 |
| `R1-unv-tsstd-ratio-sub` | 239 | **0 (0.0%)** | 7 (2.9%) | **35%** | 20 日衰减+252 日 zscore 过滞后且重负载 |
| `R1-unv-tsir66-sub` | 248 | 1 (0.4%) | 4 (1.6%) | 25% | `ts_ir` 全系列在盲筛下系统性弱于 `ts_zscore` |
| `R1-unv-tssum22-gz-sub` | 256 | 1 (0.4%) | 14 (5.5%) | **35%** | EUR 0/100，已被 `ts_mean(5/22)` 全面替代 |
| `R1-unv-tail25-m22-ci` | 242 | 1 (0.4%) | 7 (2.9%) | 30% | `tail + GCP` 双重收缩样本后 1.25 枯竭 |
| `R1-031ae307d101` | 360 | 2 (0.6%) | 15 (4.2%) | 32% | EUR 0/206、仅出异常尖峰且 GLB 高报错 |

### 2. 从旧 `GOOD_RING` 降级淘汰并拉黑的 6 个低产旧主力

| 模板 ID | 样本数 | `≥1.25` | `≥0.80` | GLB 资源报错 | 淘汰根因 |
|---|---:|---:|---:|---:|---|
| `R6-PB-TOP-03` | 331 | 1 (**0.3%**) | 11 (3.3%) | **35%** | `GCP(country, subindustry)` 网格过稀（EUR 0/123） |
| `R1-2c69f8a9bfcc` | 335 | 1 (**0.3%**) | 19 (5.7%) | 30% | EUR 0/127，被 `group_neutralize(ts_decay_linear, subindustry)` 完胜 |
| `R1-e094ac0913a7` | 322 | 1 (**0.3%**) | 18 (5.6%) | 21% | EUR 0/113，tail+decay10 过度压制高 Sharpe |
| `R6-PB-TOP-01` | 321 | 1 (**0.3%**) | 21 (6.5%) | 23% | EUR 0/113，`max_sh` 仅 `1.26` |
| `R1-unv-tsr252-d10-ci` | 448 | 2 (**0.4%**) | 20 (4.5%) | 17% | 大样本验证后仅 0.45%，远低于新晋冠军 |
| `R1-00755cf191e1` | 649 | 4 (**0.6%**) | 24 (3.7%) | 19% | 649 样本全面落伍 |

---

## 三、分地区物理意义适配机制与 26 个新模板（代码层自动执行）

已新增模块化引擎 [region_template_adapter.py](../../../../wq_research_v2/src/wq_research_v2/region_template_adapter.py)（单测 [test_region_template_adapter.py](../../../../wq_research_v2/tests/test_region_template_adapter.py)）并接入 [multiday_queue.py](../../../../wq_research_v2/src/wq_research_v2/multiday_queue.py)，每次生成主题或地区批次时**按市场微观结构物理规律自动过滤与注入**：

| 地区 / 股票池 | 物理市场结构特征 | 自动屏蔽的不适配模板 | 新增物理适配专属模板（全部通过 Gold-81 `ExprValidator`） |
|---|---|---|---|
| **`GLB`** (`TOPDIV3000` / `TOP3000`) | 40+ 国跨国 3,000 股；`country×industry/subindustry` 产生数千极稀网格并致 30–46% `too much resource` 报错 | 屏蔽 `GCP(country, subindustry)`、`GCP(country, industry)` 及 `>4` 层重嵌套 | **6 个轻量跨国骨架**：`REG-GLB-01..04`（`sector` 级 `ts_zscore`/`ts_av_diff`/`ts_decay_linear`/`group_neutralize`）+ **`REG-GLB-05..06`**（纯 `country` 级剥离国别汇率宏观漂移） |
| **`USA`** (`TOP3000`) | 单一国家深度 3,000 股；`country` 为常数无经济区分力（实证 `ci` 仅 0.6–0.8% vs `subindustry` 3.0–4.8%） | 屏蔽一切含 `country` 分组模板 | **4 个深度细分骨架**：`REG-USA-01` `group_scale(ts_rank(126), subindustry)`、`REG-USA-02` `group_neutralize(ts_rank(66), industry)`、`REG-USA-03` `winsorize(group_zscore(ts_rank(126), industry), std=3)`、`REG-USA-04` `tail(group_rank(ts_delta(22), subindustry), 0.20, 0.80, 0.5)` |
| **`EUR`** (`TOP1200` / `TOP2500`) | 约 15 国泛欧跨境市场；实证 `country×industry` 为王（3.9%–5.7%），但 `country×subindustry` 过稀（0/123） | 屏蔽 `GCP(country, subindustry)` | **4 个泛欧国别×行业骨架**：`REG-EUR-01..04`（`ts_av_diff(ts_decay_linear(10), 66)`、`group_neutralize(ts_rank(66))`、`winsorize(group_zscore(ts_rank(126)))`、`signed_power(group_scale(ts_zscore(66)), 0.5)` 全配 `GCP(country, industry)`） |
| **`GBR`** (`TOP700`) | 700 股紧凑单国市场；`country` 冗余、`subindustry` 桶过窄（均值仅 4–8 股，原始 zscore 噪声大） | 屏蔽 `country` 及未截尾原始 `group_zscore(..., subindustry)` | **4 个紧凑宽分组骨架**：`REG-GBR-01..04`（`sector` / `industry` + `winsorize(3)` / `signed_power(0.5)` / `group_neutralize` / `tail(0.25, 0.75)`） |
| **`IND`** (`TOP500`) | 500 股新兴单国市场；高散户波动与肥尾，`subindustry` 桶极窄（2–5 股） | 屏蔽 `country` 及原始 `group_zscore(..., subindustry)` | **4 个新兴抗肥尾骨架**：`REG-IND-01` `winsorize(group_zscore(ts_mean(10), sector), std=3)`、`REG-IND-02..04`（`sector`/`industry` + 10/22 日平滑 + `tail`/`signed_power`） |
| **`ASI`** (`MINVOL1M`) | 日韩台港澳新多国亚太；历史实证 `_COUNTRY` 命中 `16.8%–26.1%`；`MINVOL1M` 严禁 `hump()` | 屏蔽 `hump(` 与 `GCP(country, subindustry)` | **4 个亚太国别骨架**：`REG-ASI-01/03`（纯 `country` 中性化与 3σ 截尾）+ `REG-ASI-02/04`（`GCP(country, sector)` 兼顾国别隔离与桶宽） |

---

## 四、基于 SPC Rank #6 经验的弱模板改造（8 条 `SPC-IMP`）与新模板开发（7 条 `SPC-NEW`）

> **方法论来源**：对照本账号 `JG81923` 在 12 月 SPC 榜跃升 **第 6 / 2,495 名** 的 50 条计权策略蓝图（见 [spc_update_20261205.md](../experiments/spc_update_20261205.md)、[spc_horizon60_20261203.md](../experiments/spc_horizon60_20261203.md) 与提取快照 [spc_50_weighted_strategies_20261207.json](../../../../data/job_os/spc_50_weighted_strategies_20261207.json)）：**全部 50 条计权策略的 `investment_horizon` 均 `< 60` 交易日（日更 4–36 天、周更 40–56 天）**，且高频采用「短窗波动率标准化（5/10/20 日）+ 前置 `winsorize(3)` 抑极值 + `group_scale`/`group_neutralize` 保留幅值 + 地区适配广域分组」。
> 由 **TraeWork `DeepSeek-V4-Pro`** 针对性定向改造 8 个典型失败模板并开发新骨架，再由主 Agent 复核消除了 `SPC-IMP-08` 与 `SPC-IMP-05` 的数学等价性（`ts_zscore(ts_sum)` 等价于 `ts_zscore(ts_mean)`）、将 `SPC-NEW-GLB-01` 切至 `country` 轴增强正交性、并补齐 `SPC-NEW-IND-01` 实现 6 大地区全覆盖。

### 1. 弱模板针对性改善（8 条 `SPC-IMP-01..08`）

| 新 ID | 改造自失败模板 | SPC 借鉴 | 改造后公式 | 适配地区 | 改造要点（治本根因） |
|---|---|---|---|---|---|
| **`SPC-IMP-01`** | `R1-unv-tsir252-ci` (0/230) | `AM112` | `group_neutralize(ts_ir({x}, 20), sector)` | `GLB/GBR/IND/ASI` | 252d 超长窗缩至 **20d** 短窗，去 `ci` 改 `sector` 消 GLB 报错 |
| **`SPC-IMP-02`** | `R1-unv-dlt22-dec10-ci` (0/344) | `AM113` | `group_neutralize(ts_zscore(ts_delta({x}, 5), 20), sector)` | `GLB/EUR/GBR/IND/ASI` | 去除双滞后，改 **5d 波动率标准化速度** + `sector` 剥离 |
| **`SPC-IMP-03`** | `R1-unv-dlt66-gz-ci` (0/241, 35% err) | `AM308` | `group_neutralize(ts_zscore(ts_delta({x}, 20), 20), sector)` | `GLB/EUR/GBR/IND` | 66d 裸差分改 20d 归一化速度 + `sector`，根治 35% GLB 报错 |
| **`SPC-IMP-04`** | `R1-unv-tsstd-ratio-sub` (0/239, 35% err) | `AM112` | `group_scale(winsorize(ts_zscore(ts_decay_linear({x}, 10), 20), std=3), subindustry)` | `USA` | 252d 比值缩至 10d 衰减+20d 标准化+3σ 截尾，`group_scale` 保幅值 |
| **`SPC-IMP-05`** | `R1-unv-tail25-m22-ci` (1/242) | `AM307` | `group_neutralize(ts_zscore(ts_mean({x}, 10), 20), sector)` | `GLB/GBR/IND/ASI` | 移除破坏性 `tail` 硬截断与 `ci`，保留 10d 均值 20d 标准化幅值 |
| **`SPC-IMP-06`** | `R6-PB-TOP-03` (1/331, 35% err) | `AM304` | `group_zscore(winsorize(ts_mean({x}, 10), std=3), sector)` | `GLB/GBR/IND/ASI` | 用 `sector`+前置 3σ 截尾替代极稀 `country*subindustry` 消 35% 超时 |
| **`SPC-IMP-07`** | `R1-2c69f8a9bfcc` (1/335) | `AM113` | `group_scale(ts_decay_linear({x}, 10), subindustry)` | `USA` | 以 `group_scale` 替代平权 `rank` 保留头部强信号幅值 |
| **`SPC-IMP-08`** | `R1-unv-tssum22-gz-sub` (1/256, 35% err) | `AM309` | `group_scale(winsorize(ts_sum({x}, 20), std=3), country)` | `GLB/ASI/EUR` | 20d 累计量经 3σ 截尾后 `country` 缩放（避开 `ts_zscore` 抵消 `ts_sum` 及裸 `subindustry` 异常） |

### 2. 新开发 SPC 短周期专属模板（7 条 `SPC-NEW-*`，覆盖全 6 地区）

| 新 ID | 适配地区 | SPC 借鉴 | 骨架公式 | 设计逻辑 |
|---|---|---|---|---|
| **`SPC-NEW-GLB-01`** | `GLB` | `AM301` | `group_neutralize(winsorize(ts_zscore(ts_delta({x}, 5), 20), std=3), country)` | 5 日事件/情绪冲击 3σ 截尾 + 纯 `country` 剥离，对齐全球主题新闻/宏观轮动 |
| **`SPC-NEW-GLB-02`** | `GLB` | `AM308` | `group_scale(ts_zscore(ts_decay_linear({x}, 10), 20), sector)` | 10 日线性衰减 + 20 日标准化 + `sector` 缩放，捕捉业绩与预期收敛 |
| **`SPC-NEW-USA-01`** | `USA` | `AM112` | `group_scale(winsorize(ts_zscore(ts_delta({x}, 5), 20), std=3), subindustry)` | 美股 5 日流动性/残差短周期反转，深度 `subindustry` 保幅值 |
| **`SPC-NEW-EUR-01`** | `EUR` | `AM207` | `group_scale(winsorize(ts_zscore(ts_decay_linear({x}, 10), 20), std=3), sector)` | 欧洲短窗 `sector` 缩放衰减，与泛欧主力 `ci` 模板形成正交互补 |
| **`SPC-NEW-GBR-01`** | `GBR` | `AM407` | `group_neutralize(winsorize(ts_zscore(ts_decay_linear({x}, 20), 20), std=3), industry)` | 英国 20 日衰减稳健复利结构，`industry` 中性化避开 700 股窄桶 |
| **`SPC-NEW-IND-01`** | `IND` | `AM506` | `group_scale(winsorize(ts_zscore(ts_mean({x}, 10), 20), std=3), sector)` | 印度 10 日平滑 + 3σ 截尾 + `sector` 缩放，抑制新兴市场散户肥尾 |
| **`SPC-NEW-ASI-01`** | `ASI` | `AM506` | `group_scale(winsorize(ts_zscore(ts_delta({x}, 5), 20), std=3), sector)` | 亚太 5 日行业恐慌反转/预期上修短窗模板，严格零 `hump()` |

---

## 五、实盘刷新与验证记录（2026-12-07 16:48 CST 已验真）

- **本地真源**：
  - [route1_dual_ring_state.json](../../../../wq_research_v2/config/route1_dual_ring_state.json)（`good=22`、`unv=46`［5 保留 + 26 物理适配 + 8 SPC 改造 + 7 SPC 新开发］、`blacklisted=26`）
  - [region_template_adapter.py](../../../../wq_research_v2/src/wq_research_v2/region_template_adapter.py)、[route1_dual_ring.py](../../../../wq_research_v2/src/wq_research_v2/route1_dual_ring.py)、[multiday_queue.py](../../../../wq_research_v2/src/wq_research_v2/multiday_queue.py)
  - 回归单测：[test_region_template_adapter.py](../../../../wq_research_v2/tests/test_region_template_adapter.py) + 全量 `wq_research_v2/tests` **`267 passed in 48.08s`**、`git diff --check` 零告警。
- **广州生产无损切换与实盘验真**：
  - **新发布目录**：`/root/worldquont/releases/jobos_tpl_refresh_20261207`（旧版 `jobos_theme10d_20261207` 与 `previous_50_jobos_theme10d.conf` 完整保留供秒级回滚）。
  - **零丢单切换**：`pause-all` 排空当日最后 `8 → 0` 条在途后，逻辑删除 `926` 个未启动的旧模板 `PENDING S12` 作业（保留全部在跑/已完成历史与 `EXCLUSIVE_PC`），原子替换 `/root/worldquont/data/job_os/route1_dual_ring_state.json` 并归零六地模板游标，重启生效。
  - **服务健康**：`ActiveState=active`、`MainPID=1449514`、`NRestarts=0`、`MemoryCurrent=136.8 MB`（`<512M`）、`/authentication 201`、`/simulations 201`、`api_remaining=4,320/5,000`（`0×401`、`0×429`）。
  - **队列重排验真**：`remaining_items=43,200`（`runway_days=9.0`、`blocked=None`），其中 **`THEME-2-GLB-*` 共 `115` 作业 / `14,597` 条**：
    - 黑榜命中 **`0`**、`GCP(country, industry/subindustry)` 重网格 **`0`**；
    - `REG-GLB-01..06` 物理适配骨架 **`1,992` 条**（每骨架 `332` 条，兼顾 `sector` 与 `country`）；
    - `SPC-NEW-GLB-01/02` + `SPC-IMP-01/02/03/05/06/08` 短周期骨架 **`2,656` 条**（每骨架 `332` 条）；
    - `USA/GBR/IND` 抽检 `country=0`、`ASI` 抽检 `hump=0`、`EUR` 已覆盖 `REG-EUR-01..04` + `SPC-NEW-EUR-01` + `SPC-IMP-02/03/08`。
