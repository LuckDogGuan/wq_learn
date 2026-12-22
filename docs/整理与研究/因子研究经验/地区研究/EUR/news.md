# EUR / news

**研究机制**　新信息冲击、新闻数量与情绪分歧、信息衰减、覆盖偏差。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1200 | 20 | 17 | 3 | 922 | 111 | 1579 / 267 | 218 / 116 | 0 |
| TOP2500 | 20 | 3 | 17 | 922 | 15 | 184 / 0 | 0 / 0 | 0 |
| TOP400 | 20 | 0 | 20 | 922 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP800 | 20 | 0 | 20 | 922 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOPCS1600 | 20 | 0 | 20 | 922 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP1200 | `news59` | 1,597 | 1,597 |
| TOP1200 | `news54` | 401 | 401 |
| TOP1200 | `news17` | 152 | 152 |
| TOP1200 | `news85` | 121 | 121 |
| TOP1200 | `news46` | 104 | 104 |
| TOP1200 | `news20` | 103 | 103 |
| TOP1200 | `news76` | 88 | 88 |
| TOP1200 | `news38` | 72 | 72 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP1200 | `mws59_event_time_value` | VECTOR | 1416 | 507 |
| TOP1200 | `mws54_keydevelopments_headline` | VECTOR | 208 | 21 |
| TOP1200 | `mws59_event_fiscal_year` | VECTOR | 175 | 20 |
| TOP1200 | `mws54_keydevelopments_situation` | VECTOR | 188 | 15 |
| TOP1200 | `mws46_ravenpack_mean_nip` | MATRIX | 64 | 9 |

- 常用算子（主类别关联频次）　`ts_backfill` 1,838、`vec_avg` 1,636、`group_zscore` 916、`group_rank` 881、`group_cartesian_product` 842、`reverse` 826。
- FULL 失败项　`LOW_FITNESS` 207、`LOW_SHARPE` 176、`IS_LADDER_SHARPE` 172、`LOW_SUB_UNIVERSE_SHARPE` 64、`LOW_2Y_SHARPE` 59。
- 骨架数　267。最高频结构 `group_zscore(ts_av_diff(ts_backfill(vec_avg(F1),NUM),NUM),group_or_constant)`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `A1e8JRwg` | TOP1200 | 1.69 / 0.97 | 16.13 bp | LOW_FITNESS、IS_LADDER_SHARPE |
| `kqv6egLO` | TOP1200 | 1.76 / 1.01 | 12.74 bp | 零记录 FAIL |
| `783Rqk1Z` | TOP1200 | 1.76 / 1.03 | 12.25 bp | 零记录 FAIL |

## 待验证方向

- 围绕新信息冲击、新闻数量与情绪分歧、信息衰减、覆盖偏差选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP1200 | `news48` | 22 | 0.6326 / 0.9507 |
| TOP1200 | `news21` | 47 | 0.5266 / 0.9507 |
| TOP2500 | `news59` | 2 | 0.9505 / 0.9507 |
| TOP2500 | `news54` | 40 | 0.9002 / 1.0 |
| TOP400 | `news59` | 2 | 0.9505 / 0.9507 |
| TOP400 | `news54` | 40 | 0.9002 / 1.0 |
| TOP800 | `news59` | 2 | 0.9505 / 0.9507 |
| TOP800 | `news54` | 40 | 0.9002 / 1.0 |
| TOPCS1600 | `news59` | 2 | 0.9505 / 0.9507 |
| TOPCS1600 | `news54` | 40 | 0.9002 / 1.0 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)

## 历史回测与优化实证补充
> 口径：聚合 `.scratch/region_evidence/EUR.json`（全局覆盖 CSV、`OPTIMIZATION_LEDGER.json`、`synced_guangzhou/screen_*.csv`、`alphaforge_v4_runs/*.jsonl`）；快照边界：台账截至 2026-12-14、落盘 2026-12-22。历史指标非现行终检。

### 1. 去重后的历史实测规模
- 证据包 news 桶：2,128 条记录（QUICK 1,819 / FULL 309）；Sh≥0.80 306、Sh≥1.25 173、Double-2 0；覆盖 TOP1200/TOP2500。
- 全局口径：`synced_guangzhou` 去重 Alpha 27,411（Sh≥1.25 3,506、Double-2 55）；台账 EFF 37 / INEFF 40；单轴父子 1,251 对（+108 / −1,069）。

### 2. 高频 FULL 失败项分布（真实计数降序）
| 失败项 | 次数 |
|---|---:|
| LOW_FITNESS | 237 |
| LOW_SHARPE | 194 |
| IS_LADDER_SHARPE | 193 |
| LOW_SUB_UNIVERSE_SHARPE | 64 |
| LOW_2Y_SHARPE | 59 |
| CONCENTRATED_WEIGHT | 5 |

### 3. 已验证有效/无效杠杆（台账机制，已剥离运维噪声）
- 有效：news59（2Y 2.20–2.33）作为第 3 支高 2Y 分支融入 imb5×earn 打穿 Ladder → LL8zo9o1（Sh 2.28、SC 0.2708、PC 0.4637，EFF-54）；COUNTRY 对 news59 提效，高 2Y 高换手 ATOM 苗子 kq8GmZGd（Sh 1.50、2Y 2.20）可配 `maxTrade=ON`+tvr decay（EFF-53）。
- 无效：news84 单字段 64 QUICK 最高 Sh 0.36（INEFF-19）；news85 72 QUICK 最高 0.55（INEFF-43）；news20/17/23/7 与 sentiment21/other553/socialmedia15 408 条 Alphas=0 初筛最高仅 0.52–0.66（INEFF-51）；news85/84/76 在 W5 0 条≥1.25（INEFF-52）；news59+risk70 簇 PC 0.8031–0.8381 拥挤（INEFF-68）；A-19/A-25 R4/4 无改善且 PC 0.80（INEFF-79）；`mws59_event_time_value` 纯 2 类融合仅 1.04/0.45（INEFF-85）。

### 4. 配置分布观察（经验倾向，需复验）
- 全局设置（证据包未给类别切片）：中性化 SUBINDUSTRY 12,308、COUNTRY 4,282、RAM 4,052、CROWDING 2,000、FAST 1,469、STATISTICAL 1,054；Decay 0 占 25,064（已记录 28,262）；Truncation 0.04/0.06/0.08 为 17,227/7,081/3,804；Universe 以 TOP1200/TOP2500 为主、TOP800 仅 8 条。
- 类别经验倾向：news 类在 TOP1200 多以 `vec_avg`/`ts_backfill` 构第一腿并作跨集高 2Y 辅支；单字段直出命中率低；news59 需避开 risk70 拥挤簇并重核 SC/PC 碰撞。

> 返回：[EUR README](README.md) · 关联：[earnings](earnings.md)、[imbalance](imbalance.md)
