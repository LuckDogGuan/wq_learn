# 经验边界与证据等级（wq-alpha-campaign）

本文记录试错定下的参数与边界。每条必须写明：适用 Region/Universe/字段类型、样本数或证据来源、证据 Alpha ID、标签。

## 0. 标签与写法约定

- `平台语义（普适）`：算子数学性质、平台公式或项目硬门槛；来源必须是平台定义、`AGENTS.md` 或算子语义，不依赖某次回测。
- `经验倾向（需复验）`：在特定 Region/Universe/Dataset/字段类型/设置下观察到的倾向；必须带样本数与证据来源。
- 单区/单族观察不得写成普适规律。跨区推广前需在至少 2 个市场结构明显不同的地区复验。
- 出现可比反例时标 `conflicted` 并保留双方证据，不覆盖原条目。
- 指标均为会话 `1470435d`（2026-12-17/18）与 `OPTIMIZATION_LEDGER.json` 的历史快照，不代表当前平台状态。
- 算子口径：项目只禁 `+`、`*`、`add`、`multiply`、`trade_when`；`/`（`divide`）不是禁用算子，不要误禁合法除法。

## 1. 参数与机制边界

| 边界 / 规律 | 适用 Region / Universe / 字段类型 | 样本数与来源 | 证据 Alpha ID（前后变化） | 标签 |
|---|---|---|---|---|
| 嵌套写法 `signed_power(quantile(x, gaussian), p)`（等价 `quantile(x, driver="gaussian")`），取 `p=2.0..4.0`、`d=12..15`、`t=0.10`，可同时抬 Margin、降 SC、降 PC（幂次每提高 0.5 约再降 PC 0.05） | EUR/TOP2500；PV 与 MODEL（mdl39 × eb60 × adv20，MATRIX） | n=3 对；1470435d Waves 24–26 | `3qkgpn6z`（PC 0.7411, M 11.9bp, SC 0.402）→ `1YlLY8LX`（sp3.5, PC 0.5445 ge70=0, M 16.0bp, SC 0.218）；`d53ebpWK`（PC 0.8335, M 22.8bp）→ `gJgK6q9O`（RAM sp4.0, PC 0.6323 ge70=0, M 33.4bp）；`0mNdmOrr`（sp2.5、d12、t0.10, PC 0.6461, M 15.1bp） | 经验倾向（需复验） |
| `quantile(gaussian)` 单步压 PC 过 0.70：把外层 `rank` 换为 `quantile(x, gaussian)` 并温和放长 decay，常可把 PC 0.71–0.735（ge70=1..4）压穿 0.70 | 特定样本：GLB/MINVOL1M other335/vwap；EUR PV+MODEL；少量 ASI 对照 | n=3；EFF-83 与 1470435d；样本有限，非普适保证 | `vR2Mr5Yw`（PC 0.7415, ge70=4）→ `xA2M2Gzb`（mt=ON 与 `divide`，PC 0.7178）→ `Wjokv9bQ`（外层 rank 换 gaussian、decay 5→10，PC 0.6891, ge70=0）；EUR `d53gJE6J`（gaussian 配 th5）0-FAIL；ASI `pwMQJWPv` 原 COUNTRY PC=0.8195 → 改 STATISTICAL 配 gaussian PC=0.5569（含中性化切换，非单步归因） | 经验倾向（需复验）；来源为 EUR/GLB 特定样本，非普适保证 |
| 高幂次 `signed_power` 并非处处有利 | ASI/MINVOL1M；USA/TOP2000（同一 O0MKo82R 家族） | n=4；1470435d Waves 25–26 | ASI：`JjWmMRxj`（sp2.2, S 1.91, M 7.6bp, FAIL LOW_ASI_JPN）、`j2PXzN3W`（sp2.8, S 1.46, FAIL LOW_ASI_JPN）；USA/TOP2000：`P0Y6QkYJ`（sp2.0, S 1.84 F 0.91 M 4.9bp, FAIL LOW_FITNESS 与 IS_LADDER）、`XgvLmdvX`（sp2.5, S 1.65 F 0.79, 同样 FAIL） | 经验倾向（需复验）；与 EUR 方向相反，标 conflicted |
| RAM 相对 STATISTICAL 的效果依信号与幂次而变 | EUR/TOP2500；PV 与 MODEL（mdl39 × eb60） | n=3；1470435d Wave 24/26 与 ledger EFF-11 | 同字段对：`3qkgpn6z` STAT PC 0.7411 vs `d53ebpWK` RAM PC 0.8335（RAM 更高）；但配 sp4.0 后 `gJgK6q9O` RAM PC 0.6323、M 33.4bp；`9qdKqZEK` STAT 配 SW-02 PC 0.6545，与 `gJgK6q9O` 相关 0.5356。EFF-11 另一 EUR 家族中 RAM 比 SUBINDUSTRY PC 低约 0.19 | 经验倾向（需复验）；标 conflicted，不可写为「RAM 总降 PC」 |
| FAST 中性化在 ASI/EUR 可提 Margin 或降 SC | ASI/MINVOL1M（pv60r × oth436_divyld）；EUR/TOP2500（mdl39 × eb60） | n=2；1470435d Wave 23/23b | `pwMQJWPv` STAT（S 2.63 F 1.52 M 7.3bp PC 0.5569）→ `88Erm8OX` FAST、sp1.6、d12、t0.10（S 1.96 F 1.22 M 10.0bp PC 0.6464 ge70=0）；`mL0JvKK1` FAST（S 2.49 F 1.91 M 30.8bp, SC 0.436/0.514） | 经验倾向（需复验） |
| CROWDING 易出高 Margin 但 SC/阶梯风险高 | EUR/TOP2500（3qkgpn6z 家族） | n=3；1470435d Waves 20/22/23 | `2rXQgLRP`（M 31.9bp, SC 0.610/0.662, 0-FAIL 但 SC 超线）；`GrKYRQXO`（vector_neut 配 CROWDING, M 31.7bp, SC 0.610/0.664）；`rKNEMQQ8`（tail、hump(0.04)、CROWDING, M 30.8bp, IS_LADDER 1.44 对门槛 1.58 FAIL） | 经验倾向（需复验） |
| SLOW / SLOW_AND_FAST 在本组 EUR 信号上偏弱 | EUR/TOP2500（rKNE / 3q 家族） | n=2；1470435d Wave 21/23 | `gJgwNRNM`（SLOW, S 0.66 F 0.21 M 5.6bp）；`QPNq8WOM`（SLOW_AND_FAST, S 1.08 F 0.44 M 8.2bp） | 经验倾向（需复验）；仅这两个族，不得外推到所有信号 |
| COUNTRY 分组在 ASI 可保护稳健与日本子检，但并非在所有腿上都降 PC | ASI/MINVOL1M（IMBALANCE 与 MODEL、MODEL 与 OTHER）；多国区 | n=2；1470435d Wave 12/16 与 ledger EFF-88/89 | `xA2XamAJ`（FAIL ROBUST）→ `wp2X6dKx`（COUNTRY d10、group_backfill、SW-02, S 2.86 F 1.83 M 8.9bp, 0-FAIL, PC 0.5654）；但 `pwMQJWPv` 原 COUNTRY 版本 PC=0.8195 ge70=146，改 STATISTICAL 配 quantile(gaussian) 后 PC=0.5569 | 经验倾向（需复验）；标 conflicted |
| `quantile(driver=cauchy)` 具有重尾/无限方差语义，动态换手目标函数在极值上会锁死 | 任意 Region；`quantile` 算子语义 | 算子数学语义；1470435d Wave 20 单轴对照 n=1 | `D1_USA_O0MK_cau_tvr5`（`gJgwV82v`, 外层 ts_target_tvr_decay）S=0.16 F=0.03 M=1.2bp vs 母本 `O0MKo82R` S=2.62 F=1.49 M=6.4bp | 平台语义（普适） |
| 动态换手控制包在有界信号外层可提 Margin | USA/EUR 的有界信号（quantile gaussian、tail、signed_power） | n=4；1470435d Waves 20–23 | `d53gJE6J` M 14.3bp（0-FAIL）；`rKNEMQQ8` M 30.8bp（IS_LADDER FAIL）；`XgvP0NN8` M 39.4bp（SC 4Y 0.609 FAIL）；`9qdbOXjV` M 22.5bp（EMEA FAIL） | 经验倾向（需复验） |
| ASI/MINVOL1M 使用 `target_tvr=0.04` 或高幂次（不高于 2.2）易触发 JPN/Robust 失败 | ASI/MINVOL1M（ANALYST/MODEL/OTHER 族） | n=4；1470435d Waves 20/25 | `e7VgZVKN`（S 0.85 M 32.7bp FAIL JPN）、`Vkmqbml5`（S 0.86 M 23.1bp FAIL JPN）、`JjWmMRxj`（sp2.2 S 1.91 FAIL JPN）、`j2PXzN3W`（sp2.8 S 1.46 FAIL JPN）；对照 `88Erm8OX`（sp1.6 S 1.96 F 1.22 通过） | 经验倾向（需复验）；仅 ASI/MINVOL1M |
| `60day_ohlcv_img`（label0 取反）× `fnd44` 低 ac 字段是 GLB 主题集相对低拥挤的组合 | GLB/TOPDIV3000；OTHER 与 FUNDAMENTAL（MATRIX） | n=4；1470435d Waves 21/22/24 | `akQMmzx2`（fnd44_fscore, S 1.75 F 1.34 M 13.0bp, SC 0.471, PC 0.6987 ge70=0）；`npeYGqPM`（wcacc, S 2.06 F 1.73 M 18.6bp, PC 0.7049 ge70=1）；`N1JqZAwp`（S 1.93 F 1.68 M 20.4bp, PC 0.7125 ge70=1）；`ZYdqJr3j`（mjcf, S 2.11 F 1.77 M 19.2bp, SC 0.580/0.553, 与 N1JqZAwp 相关 0.829） | 经验倾向（需复验）；仅一个主题/字段族 |
| 20day_ohlcv_img × fnd44 cashflow 属较早一代 GLB 组合，拥挤度高于 60day | GLB/TOPDIV3000；OTHER 与 FUNDAMENTAL（MATRIX） | n=2；1470435d 及前置审计 | `58AZxa9M`（S 2.60 F 2.26, PC=0.7145 ge70=1）；`npeYGqPM`（20d→60d wcacc 改造后 S 2.06 F 1.73 M 18.6bp, PC=0.7049 ge70=1） | 经验倾向（需复验） |
| 存量 PPA 形态高 Margin 裸因子（16–34bp）多为高拥挤 | ASI/MINVOL1M；USA/TOP3000；低算子数裸因子 | n=6；1470435d Wave 12/16 与独占 PC | `P0Prn02J` 34.1bp PC=0.8235 ge70=85；`j2VNLJNW` 24.8bp PC=0.8823 ge70=258；`e71Kn6Wg` 16.6bp PC=0.7593 ge70=22；`88GdMGNX` 17.7bp PC=0.9789 ge70=969；`0mRzbmRq` 11.6bp PC=0.811 ge70=341；`omJAbAlm` 13.3bp PC=0.7989 ge70=186 | 经验倾向（需复验） |
| PPA 形态（不超过 8 个计数算子、不超过 3 字段）先走 PPA 检查；PPA SC 不低于 0.50 时可能出现伪 Prod Correlation FAIL | 全平台 PPA 与 RA | 平台规则；来源 `AGENTS.md` | 无单轴 Alpha ID（规则条目）；历史候选 `P0Prn02J` 等用于定位 | 平台语义（普适） |
| GLB/TOPDIV3000 易在 EMEA/APAC/AMER 子区或 CONCENTRATED_WEIGHT 失败 | GLB/TOPDIV3000；OTHER/MODEL/FUNDAMENTAL | n=5；1470435d Waves 20–26 | `9qdbOXjV`（S 2.28 F 1.99 M 22.5bp, FAIL EMEA 0.64 对 1.0）；`Wjonrzbx`（S 2.37 F 2.06 M 19.6bp, FAIL EMEA）；`A1rYAkZW`（S 1.62 M 14.9bp, FAIL Sub 与 EMEA）；`kqWXq1Pl`（S 1.52, 多子区 FAIL）；`le52d6n8`（S 1.72, FAIL EMEA/APAC） | 经验倾向（需复验）；缓解手段（country/group_backfill）在 1470435d 尚未单轴验证，标 hypothesis |
| Fitness 拐点：`Fitness = Sharpe × sqrt(收益率绝对值 / max(TVR, 0.125))`；TVR 低于 0.125 后再压换手不再提高 Fitness | 全平台 RA 公式 | 平台公式（`AGENTS.md`）；2 条示例 | 示例：`XgvP0NN8` TVR 3.8% M 39.4bp S 1.94 F 1.51；`O0MKo82R` TVR 17.1% S 2.62 F 1.49 M 6.4bp | 平台语义（普适） |
| Universe 切换不是免费修复：O0MKo82R 迁 TOP2000 加幂次反而失败；EUR/TOP1200 裸配弱字段 S 低于 0.70 | USA/TOP2000 vs TOP3000（O0MKo82R 家族）；EUR/TOP1200（anl10/mdl77） | n=3；1470435d Wave 26 与 INEFF-100 | `O0MKo82R` TOP3000 S 2.62 F 1.49 PASS0 → `P0Y6QkYJ` TOP2000 sp2.0 S 1.84 F 0.91 M 4.9bp FAIL、`XgvLmdvX` sp2.5 S 1.65 F 0.79 FAIL；EUR/TOP1200 A7/A8 信号过弱 S 低于 0.70 | 经验倾向（需复验） |
| `group_backfill(..., industry, 21)` 在 ASI 的稳健与子池上优于普通回填 | ASI/MINVOL1M；IMBALANCE 与 MODEL、MODEL 与 OTHER（MATRIX/VECTOR） | n=3；1470435d Wave 12/16 与 ledger EFF-88/89 | `xA2XamAJ`（FAIL ROBUST）→ `wp2X6dKx`（S 2.86 F 1.83 M 8.9bp, 0-FAIL, PC 0.5654）；`pwMQJWPv`（S 2.63 F 1.52 M 7.3bp, PC 0.5569） | 经验倾向（需复验）；仅 ASI/MINVOL1M 两个族 |
| `vector_neut` 的降 PC/降 SC 效果不稳定 | EUR/TOP2500；ASI/MINVOL1M | n=3；1470435d Wave 23/23b | `GrKYRQXO`（M 31.7bp, SC 0.610/0.664 超线）；`A1rYALeE`（S 1.92 M 13.6bp, SC 0.342/0.343，但与 `0mN9JGxK` 相关 0.967）；`vRp9KR5a`（ASI S 0.85 F 0.43 M 16.1bp, FAIL JPN/ROBUST） | 经验倾向（需复验）；mixed |
| `tail` 截断中段弱信念可提 Margin | GLB/TOPDIV3000、EUR/TOP2500 | n=4；1470435d Waves 20–24 | `akQMmzx2` M 13.0bp；`rKNEMQQ8` M 30.8bp（但 IS_LADDER FAIL）；`N1JqZAwp` M 20.4bp；`ZYdqJr3j` M 19.2bp | 经验倾向（需复验） |
| `quantile(cauchy)` 在 USA 期权偏度对有效，但在 EUR mdl39×eb60 上伴随 Sharpe 下降 | USA/TOP3000（OPTION 与 OTHER）；EUR/TOP2500（PV 与 MODEL） | n=4；1470435d 及前置 | `78vOeL8L`（USA S 1.78 F 1.75 M 19.3bp, PC 0.6504）；`1YlvrNqW`（USA S 1.91 F 1.71 M 16.0bp, PC 0.6910）；EUR `A1rY8qqY`（cau d10, S 1.52 M 16.3bp, FAIL LOW_SHARPE 与 IS_LADDER）对 `3qkgpn6z`（S 1.98）、`6Xo36aLP`（sp1.5 S 1.96 M 13.5bp 0-FAIL） | 经验倾向（需复验）；跨区方向相反，标 conflicted |
| GLB 大批多 Universe/多数据集易 OOM | GLB 全宇宙；多数据集批次 | n=3 失败批（18 子项）与 3 修复批；1470435d Wave 1/6/6B/6C | 无 Alpha ID（批次级证据）：Wave 1 `GLB_B2` 6/6 `too much resources`；Wave 6 `GLB_THEME_BLUE1/2` 6/6 ERROR；改单宇宙、每批不超过 4 条、1–2 数据集后 COMPLETE | 经验倾向（需复验）；环境相关 |
| 单批 420–480s 超时不等于失败，需只读回查 | 长批 GLB/ASI | n=2；1470435d Wave 7/20 | 无 Alpha ID（批次级证据）：Wave 7 `EUR_ZERO_OS_INST_M354` 超过 360s 仍未完成（其余 3 批 138.3/187.3/304.8s）；Wave 20 `ASI_HIGH_MARGIN_DIV` 420s TIMEOUT 后回查 COMPLETE | 经验倾向（需复验） |
| 项目交付门槛：FULL 0-FAIL、SC 不高于 0.60、池内正交低于 0.68、PC 低于 0.70、类别不超过 2、有效 Pyramid | 本项目全部 D1 RA 提交 | 项目硬门槛；来源 `AGENTS.md` 与 `goal/run_config.json` | 无 Alpha ID（门槛定义） | 平台语义（普适） |
| ATOM 与 RA 检查项不对称（单集 ATOM 豁免 IS_LADDER_SHARPE、检 2Y；多集 RA 反之） | 单集 vs 多集 Alpha | 蓝图盲区 A（1470435d 产物）；无单轴 Alpha ID | 无 Alpha ID；使用前须按当前平台文档复核 | 平台语义（普适，待复核） |

## 2. 冲突与反例登记

- RAM 中性化：`EFF-11`（EUR model77 与 model110 族）中 RAM 比 SUBINDUSTRY 低约 0.19 PC；但 1470435d `d53ebpWK` RAM 的 PC=0.8335 高于同字段 `3qkgpn6z` STATISTICAL 的 0.7411。结论：按家族与结构分 scope，标 `conflicted`，不覆盖旧规则。
- `quantile(cauchy)`：USA 期权偏度对（`78vOeL8L`、`1YlvrNqW`）有效；EUR mdl39×eb60 上 `A1rY8qqY` 的 Sharpe 降至 1.52（母本 1.98）。结论：按 Region 与字段族分 scope，标 `conflicted`。
- COUNTRY 中性化：ASI `wp2X6dKx` 借此通过稳健检查；`pwMQJWPv` 却因 COUNTRY 达到 PC=0.8195，改 STATISTICAL 后降至 0.5569。结论：同区不同腿方向相反，标 `conflicted`。
- `signed_power` 高幂次：EUR 可降 PC 提 Margin（`1YlLY8LX`、`gJgK6q9O`）；ASI 触发 JPN 失败（`JjWmMRxj`、`j2PXzN3W`）；USA/TOP2000 触发 Fitness/阶梯失败（`P0Y6QkYJ`、`XgvLmdvX`）。结论：按 Region/池分 scope，标 `conflicted`。
- `vector_neut`：`A1rYALeE` 自身 SC 低；`GrKYRQXO` 高 Margin 但 SC 超线；`vRp9KR5a` 在 ASI 失败。结论：mixed，不可当通用降 PC 工具。
- `SLOW` / `SLOW_AND_FAST`：本组 EUR 两个族偏弱；不外推为所有地区/信号无效（另有 ARC 证据见 `INEFF-105`，属另一证据族）。
- `quantile(gaussian)` 降 PC：EFF-83（GLB/MINVOL1M other335/vwap）与 1470435d（EUR PV+MODEL）特定样本有效；样本量小、未跨区复验，不能当普适保证。

## 3. 复验与升级规则

- 每条 `经验倾向（需复验）` 至少记录：适用坐标、字段类型、样本数、证据 ID；缺任一项不得写入本文。
- 升级为 `cross_region_observed` 需在至少 2 个市场结构明显不同的地区出现同向证据；否则保持 `scope_specific`。
- 出现可比反例时，在原条目追加 `conflicted` 与反例 ID，不删除原边界。
- 新 Alpha 结果只追加到本文与 `OPTIMIZATION_LEDGER.json`；写入 `worldquant-experience-reuse` 须走用户批准的 `refresh` 或提案审批。
