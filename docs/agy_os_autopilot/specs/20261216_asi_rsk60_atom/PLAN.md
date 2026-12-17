# S3-R26-ASI-RSK60-ATOM-20261216 精修方案（ASI / MINVOL1M / risk60 单集 ATOM）

- **制定时间**：`2026-12-16 08:22 CST`（Route ⑦ `agy_os_autopilot_v1` 第 1 代常规轮）
- **目标地区与坐标**：`ASI / MINVOL1M / D1 / FULL / maxTrade=ON / nanHandling=OFF`
- **母本基线（广州账本 `COMPLETED_QUICK`，原生强负夏普被自动晋级遗漏，全库 `0` 条 FULL）**：
  - `1YOPmrpK`（`rsk60_offer`，`ci`，`SUBINDUSTRY d=0`）：`S=-1.72 / F=-1.50 / TVR=3.76% / M=-50.54bp / 2Y=-2.01 / SubUniv=-1.33 / CW=PASS`
  - `RR9lA6Wb`（`rsk60_last`，`ci`，`SUBINDUSTRY d=0`）：`S=-1.74 / F=-1.55 / TVR=6.07% / M=-32.62bp / 2Y=-1.94 / SubUniv=-1.37 / CW=PASS`
- **战略与正交性依据**：
  - 当前广州队列 `PENDING S34 = 0`，且 `dispatch_remaining = 3,944`（`api_remaining = 4,152`），处于全量盲筛空转阶段。
  - ASI 现有 `Useful` 仅 2 条（`9q8NOpe2` / `ake59101`，均为 `[fundamental, imbalance]`）；本批为纯单数据集 **`risk60` ATOM（仅 1 类 `risk`）**，与现有池 100% 异类正交，跳过 `IS_LADDER_SHARPE` 而验 `LOW_2Y_SHARPE`（母本 `|2Y| = 1.94–2.01 >> 1.58`），且原生 `TVR = 3.8%–6.1% <= 18%`、`Margin = 32–51 bp >> 10 bp`，完全贴合 Q4 择优门槛。
- **论坛与历史台账约束（严禁重复已知 `[无效]` 路径）**：
  - `data/forum_kb/qa/29083873126551.qa.md`：借券费率类高度偏态数据严禁套用 `winsorize`（会截断尾部真信号导致 Sharpe 断崖下跌）。
  - `INEFF-62` / `INEFF-64`：仅测过 `lending_fee_bid_rate` 的 `subindustry`/`country` 线性 `group_neutralize` 及 `adv20`/`cap` 门控（且 `RAM`/`FAST` 落入未观测），卡在 `LOW_ROBUST_UNIVERSE_SHARPE`；未测 `rsk60_offer`/`rsk60_last`、未测 `group_cartesian_product(country, industry)` (`ci`) + `group_rank`/`signed_power(..., 0.5)`。
  - `run_config.json` `low_turnover_rule`：换手率 `< 8%` 锁定 `decay=0`，禁止强行加 `decay`/`hump`/`tvr_decay`。

## 8 变体控制变量矩阵（1 批 × 8 FULL）

| 序号 | Template ID | 改动轴 | 中性化 / Decay / Trunc | 预期验证点 |
|---:|---|---|---|---|
| 1 | `R26_ASI_RSK60_OFFER_CI_SUB_D0` | `1YOPmrpK` 原式 `reverse()` + `FULL` | `SUBINDUSTRY / d=0 / tr=0.06` | 建立 `rsk60_offer` + `ci` 精确 FULL 基线 |
| 2 | `R26_ASI_RSK60_OFFER_CI_CTY_D0` | 单轴中性化 `SUBINDUSTRY -> COUNTRY` | `COUNTRY / d=0 / tr=0.06` | 验证 `COUNTRY` 对 `ASI_JPN` 与 `ROBUST_UNIV` 提升 |
| 3 | `R26_ASI_RSK60_OFFER_CI_RAM_D0` | 单轴中性化 `SUBINDUSTRY -> RAM` | `REVERSION_AND_MOMENTUM / d=0 / tr=0.06` | 验证 `RAM` 降 PC 与稳健性表现 |
| 4 | `R26_ASI_RSK60_OFFER_CI_FAST_D0` | 单轴中性化 `SUBINDUSTRY -> FAST` | `FAST / d=0 / tr=0.06` | 参照 `B-14 ake59101` 验证 `FAST` 稳健性 |
| 5 | `R26_ASI_RSK60_OFFER_CI_SP05_CTY_D0` | 单轴非线性凹压缩 `signed_power(..., 0.5)`（无 `winsorize`） | `COUNTRY / d=0 / tr=0.06` | 保留极端借券费排序与尾部方向，同时压制小盘极端权重冲破 `ROBUST_UNIV` |
| 6 | `R26_ASI_RSK60_OFFER_CI_GRANK_CTY_D0` | 单轴截面 `group_neutralize -> group_rank(..., ci)` | `COUNTRY / d=0 / tr=0.06` | 均匀化跨股权重分布，彻底消除小盘高费率离群值对 `ROBUST_UNIV` 的破坏 |
| 7 | `R26_ASI_RSK60_LAST_CI_CTY_D0` | 兄弟字段 `RR9lA6Wb` (`rsk60_last`) `reverse()` + `COUNTRY` | `COUNTRY / d=0 / tr=0.06` | 跨字段验证 `rsk60_last` 稳健性与收益 |
| 8 | `R26_ASI_RSK60_LAST_CI_GRANK_RAM_D0` | 兄弟字段 `rsk60_last` + `group_rank(..., ci)` + `RAM` | `REVERSION_AND_MOMENTUM / d=0 / tr=0.06` | 低 PC + 稳健性联合最优候选 |

## 止损与验收规则
- 下次巡检读回全部 8 条 `FULL` 结果，逐条核对 `LOW_2Y_SHARPE`、`LOW_ASI_JPN_SHARPE`、`LOW_ROBUST_UNIVERSE_SHARPE.WITH_RATIO`、`LOW_ROBUST_UNIVERSE_RETURNS`；
- 任意过线 `0-FAIL` 交由广州 `AUTO-PC` / 日终流程核验 SC/PC；若 8/8 均在 `group_rank`/`signed_power(0.5)` 下仍结构性卡 `ROBUST_UNIV` 且无单轴改善，则在 `R2/4` 止损或改配低拥挤正交第二腿（严禁盲目叠加 `winsorize` 或 `hump`）。
