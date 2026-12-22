# USA 地区研究

按当前目录中的 Universe 分开记录。QUICK 与 FULL 有独立统计；状态缺失、历史字段无法映射和跨类别表达式保留在相应证据表。

| Universe | 主库总任务 | 已完成 QUICK | 已完成 FULL | 未观测 | 跳过（黑榜/重复） |
|---|---:|---:|---:|---:|---:|
| TOP1000 | 0 | 0 | 0 | 0 | 0 |
| TOP200 | 0 | 0 | 0 | 0 | 0 |
| TOP2000 | 0 | 0 | 0 | 0 | 0 |
| TOP3000 | 32,273 | 27,055 | 4,120 | 313 | 761 |
| TOP500 | 0 | 0 | 0 | 0 | 0 |
| TOPSP500 | 0 | 0 | 0 | 0 | 0 |

## 类别目录

| Category | 当前数据集数 | 主库可解析主类别 Alpha | FULL 有检查且零记录 FAIL | Double-2 |
|---|---:|---:|---:|---:|
| [analyst](analyst.md) | 150 | 2,568 | 0 | 0 |
| [earnings](earnings.md) | 36 | 1,741 | 19 | 0 |
| [fundamental](fundamental.md) | 138 | 64 | 0 | 0 |
| [imbalance](imbalance.md) | 6 | 149 | 1 | 0 |
| [insiders](insiders.md) | 30 | 1,001 | 21 | 0 |
| [institutions](institutions.md) | 24 | 1,502 | 5 | 0 |
| [macro](macro.md) | 42 | 1,413 | 2 | 0 |
| [model](model.md) | 414 | 9,072 | 324 | 0 |
| [news](news.md) | 156 | 2,578 | 23 | 0 |
| [option](option.md) | 36 | 1,077 | 17 | 0 |
| [other](other.md) | 336 | 2,693 | 29 | 0 |
| [pv](pv.md) | 180 | 1,786 | 2 | 0 |
| [risk](risk.md) | 42 | 136 | 5 | 0 |
| [sentiment](sentiment.md) | 60 | 1,504 | 16 | 0 |
| [shortinterest](shortinterest.md) | 36 | 1,475 | 35 | 3 |
| [socialmedia](socialmedia.md) | 30 | 1,805 | 16 | 0 |

## 跨类别及未映射

主类别无法确定的已观测表达式 0 条。以下为表达式级类别证据，平台 Pyramid 和字段元数据推断口径分别记录。

| Category 组合 | 证据 | 观测数 |
|---|---|---:|
| model+pv | PLATFORM_PYRAMID | 204 |
| earnings+news | RESOLVED | 177 |
| macro+news | RESOLVED | 163 |
| institutions+news | RESOLVED | 154 |
| news+option | RESOLVED | 143 |
| news+shortinterest | RESOLVED | 143 |
| news+other | RESOLVED | 140 |
| analyst+pv | RESOLVED | 135 |
| analyst+socialmedia | RESOLVED | 132 |
| pv+socialmedia | RESOLVED | 129 |
| other+pv | RESOLVED | 125 |
| earnings+macro | RESOLVED | 116 |
| other+socialmedia | RESOLVED | 112 |
| news+pv | RESOLVED | 108 |
| insiders+news | RESOLVED | 106 |

完整组合见[类别组合表](../../全局覆盖/类别组合.csv)。三类及以上只供复盘或降维重写。

## 历史回测与优化实证补充

> 独立快照补充，不改写上文既有表。来源：全局覆盖 CSV、优化台账、`synced_guangzhou` 筛查与 `alphaforge_v4_runs`；快照边界：证据包无统一 `generated_at`，以包内最新时间戳 `2026-12-15T08:40:04Z` 为参考上界，此后变化未纳入。失败项为多标签计数，同一条 Alpha 可命中多项；台账条目含跨区/跨组合案例，不等同纯 USA 单集计数。

### 1. 去重后的历史实测规模
- **全局覆盖（主表口径）**：TOP3000 主库 32,273 任务；已完成 QUICK 27,055、FULL 4,120；未观测 313、跳过 761。
- **分类解析（证据包 `category_stats` 合计）**：16 类 30,573 条（QUICK 26,498 / FULL 4,075；Sh≥0.80 2,795、Sh≥1.25 801；Double-2 3）。
- **台账与单轴对照**：EFF 21 / INEFF 28（去重案例 ID）；单轴父子 263 对（改善 ≥+0.05 14 对、恶化 ≤-0.05 219 对）；主要轴 `decay` 175、`simulationMode` 22、`decay|neutralization` 18、`expression` 12、`neutralization` 10。
- **`synced_guangzhou` 去重规模**：19,118 个唯一 Alpha（Sh≥1.25 582、Double-2 3）；`alphaforge_v4_runs` 0 条。

### 2. 高频 FULL 失败项分布（真实计数排序）
- `LOW_FITNESS` 3,537 → `LOW_SHARPE` 3,514 → `LOW_2Y_SHARPE` 3,110 → `LOW_SUB_UNIVERSE_SHARPE` 1,669 → `IS_LADDER_SHARPE` 243 → `CONCENTRATED_WEIGHT` 116 → `HIGH_TURNOVER` 56 → `LOW_TURNOVER` 31。

### 3. 已验证有效/无效杠杆
- **EFF 核心机制**：融合后置 `ts_decay_linear(...,22)` 同提 Margin/2Y/Fitness 并微降 PC（EFF-01）；临界 PC 区单步 L6 `tail(0.25,0.75,0.5)` 降相关（EFF-02）；低拥挤跨集融合 + `vector_neut` 解 PC/SC 撞车（EFF-04）；单轴放慢 `vector_neut` 22→66d 或加 `ts_target_tvr_decay(0.08)` 降换手、提 Margin（EFF-05/06）；中性化（`RAM` 相对 `SUBINDUSTRY`/`CROWDING`）显著改变 PC，但 2Y/换手方向因字段而异（EFF-26/27/29/31/35）；动态波动率分桶、SW-02 与严格双类融合可压高相关（EFF-82/84）；`shortinterest29` 用 `truemonth` + 后置 `ts_decay(44)` 稳过 Fitness（EFF-73）。
- **INEFF 反例**：`tail(newval=0)` 后外包 `hump` 破坏截面多空（INEFF-01）；多变量同改无法归因且误切样本（INEFF-02）；单维信用/期权绝对振幅缺方向性（INEFF-05）；中小盘驱动信号硬加流动性门控无效（INEFF-07）；≤30d 高换手图谱重衰减损全期 Sharpe（INEFF-10）；分支融合可能低于单支（INEFF-30）；同参 QUICK→FULL 不改数值，不能由 WARNING/PENDING 推断过关（INEFF-33/35）；`CROWDING` 在该批弱于 `RAM`（INEFF-42）；高 Margin 单集仍可因 PC 0.85–0.99 失效（INEFF-58/81）；`close_return_quantile` 1-day 主腿加 66d 回归转负（INEFF-70）；重衰减、外层 TVR/hump 与 `TOP2000+signed_power` 救援未见稳定收益（INEFF-96/97/101）。
- **研究纪律**：每轮只动少量轴并保留父子对照；先做单轴/单支验证再融合；数值、官方检查与 PC/SC 终检均通过后再进入下一步。

### 4. 配置分布观察（经验倾向，需复验）
- 全局已观测：`SUBINDUSTRY` 22,838、`REVERSION_AND_MOMENTUM` 3,800、`CROWDING` 2,700、`STATISTICAL` 593、`INDUSTRY` 559；`decay=0` 29,718（非零主为 4/5/6/2/10/3/8）；`truncation=0.06` 19,580、`0.04` 10,658、`0.08` 335；`maxTrade=ON` 19,309；`nanHandling=OFF` 19,669；`P0Y0M` 19,309；`pasteurization=ON` 30,573。
- **经验倾向，需复验**：上述分布受历史搜索空间与默认配置影响，不代表因果最优；单轴对照 219/263 恶化，默认堆叠与重衰减应逐项复验，优先保留单轴显著改善的配置。
