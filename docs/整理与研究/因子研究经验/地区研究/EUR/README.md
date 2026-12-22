# EUR 地区研究

按当前目录中的 Universe 分开记录。QUICK 与 FULL 有独立统计；状态缺失、历史字段无法映射和跨类别表达式保留在相应证据表。

| Universe | 主库总任务 | 已完成 QUICK | 已完成 FULL | 未观测 | 跳过（黑榜/重复） |
|---|---:|---:|---:|---:|---:|
| TOP1200 | 38,383 | 13,456 | 3,121 | 3,189 | 18,233 |
| TOP2500 | 13,123 | 10,364 | 1,891 | 663 | 101 |
| TOP400 | 0 | 0 | 0 | 0 | 0 |
| TOP800 | 8 | 0 | 8 | 0 | 0 |
| TOPCS1600 | 0 | 0 | 0 | 0 | 0 |

## 类别目录

| Category | 当前数据集数 | 主库可解析主类别 Alpha | FULL 有检查且零记录 FAIL | Double-2 |
|---|---:|---:|---:|---:|
| [analyst](analyst.md) | 80 | 867 | 0 | 0 |
| [earnings](earnings.md) | 10 | 1,359 | 16 | 0 |
| [fundamental](fundamental.md) | 65 | 336 | 0 | 5 |
| [imbalance](imbalance.md) | 5 | 1,120 | 150 | 0 |
| [insiders](insiders.md) | 15 | 186 | 15 | 0 |
| [institutions](institutions.md) | 10 | 245 | 0 | 0 |
| [macro](macro.md) | 10 | 1,466 | 7 | 0 |
| [model](model.md) | 230 | 8,791 | 158 | 49 |
| [news](news.md) | 100 | 2,030 | 23 | 0 |
| [other](other.md) | 180 | 1,666 | 35 | 0 |
| [pv](pv.md) | 100 | 448 | 0 | 0 |
| [risk](risk.md) | 25 | 1 | 1 | 0 |
| [sentiment](sentiment.md) | 25 | 2,760 | 8 | 0 |
| [socialmedia](socialmedia.md) | 10 | 143 | 6 | 0 |

## 跨类别及未映射

主类别无法确定的已观测表达式 2,360 条。以下为表达式级类别证据，平台 Pyramid 和字段元数据推断口径分别记录。

| Category 组合 | 证据 | 观测数 |
|---|---|---:|
| model+pv | PLATFORM_PYRAMID | 628 |
| model+sentiment | RESOLVED | 290 |
| model+socialmedia | RESOLVED | 284 |
| institutions+model | RESOLVED | 281 |
| model+news | RESOLVED | 252 |
| macro+model | RESOLVED | 231 |
| earnings+model | RESOLVED | 197 |
| imbalance+model | RESOLVED | 168 |
| insiders+model | RESOLVED | 168 |
| model+socialmedia | PARTIAL | 152 |
| other+pv | PLATFORM_PYRAMID | 151 |
| earnings+imbalance+institutions | PLATFORM_PYRAMID | 137 |
| institutions+model | PARTIAL | 136 |
| earnings+model | PLATFORM_PYRAMID | 132 |
| earnings+imbalance+pv | PLATFORM_PYRAMID | 120 |

完整组合见[类别组合表](../../全局覆盖/类别组合.csv)。三类及以上只供复盘或降维重写。

## 历史回测与优化实证补充
> 口径：仅聚合 `.scratch/region_evidence/EUR.json`（来源：全局覆盖 CSV、`OPTIMIZATION_LEDGER.json`、`synced_guangzhou/screen_*.csv`、`alphaforge_v4_runs/*.jsonl`）；快照边界：台账记录截至 2026-12-14、证据包落盘 2026-12-22。以下均为历史回测线索，**不代替现行平台终检**，SC/PC、`/check` 与 OS 结果需重测。

### 1. 去重后的历史实测规模
- 全局覆盖主库（README 既有口径）：TOP1200 38,383 + TOP2500 13,123 + TOP800 8 = 51,514 条任务；类别目录主类别可解析 Alpha 21,418、跨类别未映射 2,360。
- 证据包分类桶：15 桶合计 28,281 条记录（QUICK 23,277 / FULL 5,004），含多批观测，**不等同去重 Alpha**。
- `synced_guangzhou` screen 去重 Alpha：27,411（Sh≥1.25 3,506、Double-2 55）；`alphaforge_v4_runs` 0 条。
- 台账：EFF 37 / INEFF 40（共 77 条）；单轴父子对照 1,251 对（改善 ≥+0.05 108 对、恶化 ≤−0.05 1,069 对，余 74 对小幅或不可比）。

### 2. 高频 FULL 失败项分布（真实计数，降序，单项可重叠）
| 失败项 | 次数 | 失败项 | 次数 |
|---|---:|---|---:|
| LOW_FITNESS | 3,840 | LOW_SHARPE | 3,425 |
| IS_LADDER_SHARPE | 2,660 | LOW_SUB_UNIVERSE_SHARPE | 1,384 |
| LOW_2Y_SHARPE | 1,126 | CONCENTRATED_WEIGHT | 23 |
| HIGH_TURNOVER | 7 | LOW_TURNOVER | 7 |

### 3. 已验证有效/无效杠杆（台账机制，已剥离部署与运维噪声）
- 有效：TOP2500 留池+`adv20` 软门控与交叉分组（EFF-03）；model77×model110 双/三支融合锁 RAM 降 SC/PC（EFF-10、EFF-11）；RAM+`adv20>0.12`+`decay=3..5` 提 Margin（EFF-16、EFF-18）；QUICK→FULL 同参对齐（EFF-28）；techindi 极简模板+尾部压缩（EFF-47、EFF-48、EFF-49）；insiders 纯 2 类 FAST（EFF-74、EFF-79）；TOP1200 三支融合（EFF-54）。
- 无效：TOP2500→TOP1200 缩池（INEFF-03，Sharpe 3.16→1.26 / 2.05→0.76）；硬切 `adv20`（INEFF-07、INEFF-48）；高相关高 Margin 家族 SC/PC 0.99+（INEFF-16）；单字段高 aCnt 拥挤（INEFF-06）；`ts_target_tvr_decay(0.02)`/`hump(0.01)` 过阻尼（INEFF-55）；252 日滚动分位与快慢矩阵未观测（INEFF-04）。

### 4. 配置分布观察（经验倾向，需复验）
- 中性化（已记录 26,923）：SUBINDUSTRY 12,308、COUNTRY 4,282、REVERSION_AND_MOMENTUM 4,052、CROWDING 2,000、FAST 1,469、STATISTICAL 1,054、INDUSTRY 883、SLOW_AND_FAST 875；1,358 条缺失。经验倾向：多国池优先 COUNTRY/RAM/FAST，SUBINDUSTRY 易拥挤。
- Decay（28,262）：0 为 25,064、5 为 1,918、4 为 343、10 为 332、2 为 319、6 为 142、3 为 94、20 为 50。经验倾向：默认 0，晋级再试 3–6。
- Truncation（28,281）：0.04 为 17,227、0.06 为 7,081、0.08 为 3,804、0.05 为 136、0 为 32、0.1 为 1。经验倾向：0.04–0.08 为主，放宽前复验 SC/PC。
- Universe：TOP2500 承接 model/other 主力 FULL，TOP1200 以 QUICK 与跨集双支为主，TOP800 仅 8 条。经验倾向：优先留 TOP2500 做软门控，不以缩池换子池。
- 其他：maxTrade OFF 24,593 / ON 3,688；nanHandling ON 21,220 / OFF 7,061；pasteurization 全 ON。经验倾向：QUICK→FULL 首轮只改模式，不同时动 nanHandling/decay。

> 类别明细：[model](model.md) · [earnings](earnings.md) · [imbalance](imbalance.md) · [news](news.md) · [other](other.md) · [institutions](institutions.md)
