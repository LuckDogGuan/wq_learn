# GLB 地区研究

按当前目录中的 Universe 分开记录。QUICK 与 FULL 有独立统计；状态缺失、历史字段无法映射和跨类别表达式保留在相应证据表。

| Universe | 主库总任务 | 已完成 QUICK | 已完成 FULL | 未观测 | 跳过（黑榜/重复） |
|---|---:|---:|---:|---:|---:|
| MINVOL10M | 0 | 0 | 0 | 0 | 0 |
| MINVOL1M | 0 | 0 | 0 | 0 | 0 |
| TOP3000 | 5,354 | 1,491 | 68 | 756 | 3,039 |
| TOPDIV3000 | 42,006 | 10,047 | 651 | 8,114 | 23,190 |

## 类别目录

| Category | 当前数据集数 | 主库可解析主类别 Alpha | FULL 有检查且零记录 FAIL | Double-2 |
|---|---:|---:|---:|---:|
| [analyst](analyst.md) | 52 | 1,396 | 0 | 0 |
| [earnings](earnings.md) | 20 | 56 | 0 | 0 |
| [fundamental](fundamental.md) | 40 | 974 | 82 | 12 |
| [insiders](insiders.md) | 4 | 0 | 0 | 0 |
| [institutions](institutions.md) | 8 | 120 | 0 | 0 |
| [macro](macro.md) | 12 | 0 | 0 | 0 |
| [model](model.md) | 156 | 8,200 | 270 | 13 |
| [news](news.md) | 60 | 290 | 0 | 1 |
| [other](other.md) | 100 | 881 | 215 | 16 |
| [pv](pv.md) | 64 | 0 | 0 | 0 |
| [risk](risk.md) | 16 | 102 | 0 | 0 |
| [sentiment](sentiment.md) | 16 | 238 | 0 | 0 |
| [socialmedia](socialmedia.md) | 4 | 0 | 0 | 0 |

## 跨类别及未映射

主类别无法确定的已观测表达式 0 条。以下为表达式级类别证据，平台 Pyramid 和字段元数据推断口径分别记录。

| Category 组合 | 证据 | 观测数 |
|---|---|---:|
| fundamental+model | RESOLVED | 1,380 |
| model+other | RESOLVED | 489 |
| model+other | PLATFORM_PYRAMID | 268 |
| fundamental+model | PLATFORM_PYRAMID | 136 |
| fundamental+other | PLATFORM_PYRAMID | 112 |
| model+sentiment | RESOLVED | 109 |
| analyst+model | RESOLVED | 97 |
| fundamental+other | RESOLVED | 96 |
| analyst+other | RESOLVED | 59 |
| analyst+fundamental | RESOLVED | 37 |
| model+news | RESOLVED | 29 |
| analyst+news | RESOLVED | 22 |
| fundamental+institutions | RESOLVED | 14 |
| fundamental+news | RESOLVED | 13 |
| news+other | RESOLVED | 13 |

完整组合见[类别组合表](../../全局覆盖/类别组合.csv)。三类及以上只供复盘或降维重写。

## 历史回测与优化实证补充

> 口径与边界：证据包 `GLB.json`（文件快照 2026-12-22，台账最新案例 2026-12-15）；全局覆盖、台账与广州同步三套口径分列；历史观测含旧库/ARC，非平台全量；FULL 失败项为条次计数，单 Alpha 可多条；RAM=`REVERSION_AND_MOMENTUM`。

### 去重后的历史实测规模
- 全局覆盖：12,257 条已解析主类别观测（QUICK 11,538 / FULL 719，9 个有观测类别之和，与设置分布 12,257 条一致）；与上方主库任务数（TOP3000 5,354 / TOPDIV3000 42,006）口径不同。
- 台账与对照：`OPTIMIZATION_LEDGER` EFF 23 / INEFF 21（44 条去重案例）；单轴父子对照 643 对（改善 ≥+0.05 78、恶化 ≤-0.05 328；主轴 decay 295、simulationMode 100、neutralization 66）。
- 广州同步去重：`synced_guangzhou` 3,730 条去重 Alpha（Sh≥1.25 129、Double-2 1）；`alphaforge` 1 run（Sh≥1.25 0）。

### 高频 FULL 失败项分布（真实计数，降序；证据包列示 10 项）
- `LOW_GLB_EMEA_SHARPE` 143 · `LOW_SHARPE` 117 · `LOW_FITNESS` 102 · `LOW_GLB_AMER_SHARPE` 93 · `LOW_GLB_APAC_SHARPE` 85 · `LOW_2Y_SHARPE` 75 · `LOW_SUB_UNIVERSE_SHARPE` 67 · `IS_LADDER_SHARPE` 32 · `CONCENTRATED_WEIGHT` 9 · `HIGH_TURNOVER` 4。

### 已验证有效/无效杠杆（台账 EFF/INEFF，已剥离运维噪声）
- 中性化与 EMEA：`SUBINDUSTRY`→`COUNTRY` 把 EMEA 从 0.26 抬至 0.67 且保双 2（EFF-59/60）；内层 `group_zscore(..., country)` 优于 `group_neutralize(..., country)`（+0.10 EMEA）与更细分组（EFF-60）；但 COUNTRY 常抬 PC，RAM 更利降 PC（INEFF-82）。
- 降 PC 与正交：COUNTRY→RAM 在 PC 0.7400→0.6655 同时 Sh 2.04→2.29（EFF-68），但须保留内层 country 分组，否则 EMEA 0.61–0.69 失败（EFF-69、INEFF-73/76）；TIGER-04 `ts_regression(...,66,lag=0,rettype=0)` 把父相关 0.774 压至 0.1868（EFF-66），`rettype=6` 仅 Sh -0.14（INEFF-69）；De Morgan + RAM d=12 把 SC 0.757 压至 0.6288（EFF-72），高换手 C-1 双 2 仍撞 OS SC（INEFF-78）。
- 表达式结构：先剥离冗余内层 `group_zscore(subindustry/country)`，Fit +0.49、Margin +193%、EMEA 0.78→1.01（EFF-65）；极简 2–3 算子模板优于 4 层嵌套（EFF-67）；`probability_label0_*` 原生负夏普，需显式 `reverse(...)`（EFF-57）；`signed_power` 在 2.0 见 Fitness 拐点、2.5 伤 EMEA（EFF-71/77）；`tail(-0.25,0.25,0)` + RAM d=10 可破 PC<0.70（EFF-78）；外层 `quantile(gaussian)` + decay 10 压 PC（EFF-83）；低 SC 骨架 RAM d=18 抬 Margin 过 10bp（EFF-80）。
- 反例：单集 `global_seasonal_model` 同集 min/reverse-min 融合反降 Sh 至 1.11–1.27、EMEA 0.06–0.24（INEFF-56）；`group_zscore(country*sector)` 过细使 EMEA -0.32/-0.41（INEFF-60）；`ts_mean(5)` 或 RAM d≥22 在低 SC 骨架伤 EMEA（INEFF-83）。广州服务器/JobOS/Route7-8/429/席位等运维记录均已剔除。

### 配置分布观察（经验倾向，需复验）
- 历史配置高度集中默认值：decay=0 11,749（可解析 12,252 的 95.9%，decay>0 合计 503）；`SUBINDUSTRY` 11,742（95.8%）、`COUNTRY` 311、`RAM` 164；truncation=0.06 11,852（96.7%）、0.04 351、0.08 54；maxTrade=ON 11,906、nanHandling=OFF 11,906、pasteurization=ON 12,257；maxPosition 全为 UNKNOWN。
- 观察：默认档位占绝对多数属筛选覆盖惯性，不能证明最优；台账有效案例多落在正 decay（5–18）、COUNTRY/RAM 与 truncation 0.06/0.08 的稀疏区间。以上仅为经验倾向，需按类别与 Universe 复验。
