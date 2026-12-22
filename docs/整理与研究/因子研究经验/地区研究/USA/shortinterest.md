# USA / shortinterest

**研究机制**　借券/做空成本、拥挤度、可借额度变动、非线性挤压风险。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1000 | 6 | 0 | 6 | 110 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP200 | 6 | 0 | 6 | 110 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP2000 | 6 | 0 | 6 | 110 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP3000 | 6 | 1 | 5 | 110 | 32 | 1433 / 42 | 112 / 57 | 3 |
| TOP500 | 6 | 0 | 6 | 110 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOPSP500 | 6 | 0 | 6 | 110 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP3000 | `shortinterest29` | 1,970 | 1,970 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP3000 | `shrt29_truemonth_data1` | MATRIX | 79 | 15 |
| TOP3000 | `short_volume_count` | MATRIX | 147 | 8 |
| TOP3000 | `shrt29_monthly_data1` | MATRIX | 73 | 8 |
| TOP3000 | `actual_month_short_volume` | MATRIX | 121 | 5 |
| TOP3000 | `shrt29_monthly_truemonth_data3` | MATRIX | 70 | 5 |

- 常用算子（主类别关联频次）　`ts_backfill` 1,475、`group_zscore` 871、`rank` 556、`min` 521、`group_rank` 354、`ts_zscore` 285。
- FULL 失败项　`HIGH_TURNOVER` 6、`LOW_FITNESS` 5、`CONCENTRATED_WEIGHT` 2、`LOW_2Y_SHARPE` 2、`LOW_SHARPE` 1。
- 骨架数　55。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `LLmPpeam` | TOP3000 | 1.33 / 0.93 | 18.43 bp | 零记录 FAIL |
| `88EmzA1m` | TOP3000 | 1.33 / 0.98 | 17.67 bp | 零记录 FAIL |
| `LLmPn6Ln` | TOP3000 | 1.43 / 1.02 | 16.78 bp | 零记录 FAIL |

## 待验证方向

- 围绕借券/做空成本、拥挤度、可借额度变动、非线性挤压风险选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP1000 | `us_short_sale` | 4 | 1.0 / 1.0 |
| TOP1000 | `shortinterest3` | 31 | 1.0 / 0.9507 |
| TOP200 | `us_short_sale` | 4 | 1.0 / 1.0 |
| TOP200 | `shortinterest3` | 31 | 1.0 / 0.9507 |
| TOP2000 | `us_short_sale` | 4 | 1.0 / 1.0 |
| TOP2000 | `shortinterest3` | 31 | 1.0 / 0.9507 |
| TOP3000 | `us_short_sale` | 4 | 1.0 / 1.0 |
| TOP3000 | `shortinterest3` | 31 | 1.0 / 0.9507 |
| TOP500 | `us_short_sale` | 4 | 1.0 / 1.0 |
| TOP500 | `shortinterest3` | 31 | 1.0 / 0.9507 |
| TOPSP500 | `us_short_sale` | 4 | 1.0 / 1.0 |
| TOPSP500 | `shortinterest3` | 31 | 1.0 / 0.9507 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)

## 历史回测与优化实证补充

> 独立快照补充，不改写上文。快照边界：证据包无统一 `generated_at`，以包内最新时间戳 `2026-12-15T08:40:04Z` 为参考上界；口径为 `category_stats`/优化台账聚合，失败项多标签计数，台账含跨区或跨组合条目。

### 1. 去重后的历史实测规模
- **全局覆盖与台账**：主表 TOP3000 32,273 任务（QUICK 27,055/FULL 4,120）；16 类解析 30,573；EFF 21/INEFF 28；单轴父子 263 对（14 改善/219 恶化）；`synced_guangzhou` 去重 19,118 Alpha（Sh≥1.25 582、Double-2 3）；`alphaforge_v4_runs` 0。
- **shortinterest 本类**：解析 1,475（QUICK 1,433 / FULL 42；Sh≥0.80 112、Sh≥1.25 57；Double-2 3）。

### 2. 高频 FULL 失败项分布（真实计数排序）
- `HIGH_TURNOVER` 6 → `LOW_FITNESS` 5 → `CONCENTRATED_WEIGHT` 2 → `LOW_2Y_SHARPE` 2 → `LOW_SHARPE` 1。

### 3. 已验证有效/无效杠杆
- **EFF 字段与衰减**：`shortinterest29` 用 `shrt29_truemonth_data1` 优于 `monthly_data1`（Fitness +0.05–0.11），与 `close_return_quantile_1_1day` 经 `ts_decay_linear(...,44)` 组合、配 `INDUSTRY` d=8/10、`maxTrade=ON`；`2rX1vR1x` S=1.44/F=1.03/TO=8.08%/Margin=15.76bp（仅小 Sharpe 短板），`O0M1nk0v` d=10 S=1.43/F=1.02/Margin=16.78bp（EFF-73）。
- **旁证（待复验）**：`EFF-90` 将 `us_short_sale` 列为可跨类融合的 0-FAIL 非期权腿，但该条指标与结论字段为空，只能作候选方向。
- **INEFF 多轴扫参**：在 `2rX1vR1x` 上叠加 `signed_power(1.5)`/d66/`ts_zscore(66)`/行业或 `SECTOR`/`STATISTICAL`/tail25，得到 `0mNb7ol2` 1.38/0.95、`O0M1pevY` 1.47/0.80、`88EmzA1m`（SECTOR）1.33/0.98/17.67bp，未稳定超越 EFF-73（INEFF-80）。
- **INEFF 低产与重衰减**：`shortinterest6` 0/64（INEFF-24）；`us_short_sale` 单集仅 Sh 1.17，适合做辅支而非主信号（INEFF-89）；对 US_SHORT SW-02 做 d=15–20 重衰减或内层 `ts_decay(10)` 未形成有效收益（INEFF-96）。
- **通用反例**：`tail(newval=0)` 后外包 `hump`（INEFF-01）、多轴同改（INEFF-02）、外层 TVR/hump（INEFF-97）与同参 FULL 数值不变（INEFF-33/35）均需规避。

### 4. 配置分布观察（经验倾向，需复验）
- 案例可见：有效样本配 `INDUSTRY` d=8/10、`maxTrade=ON`、后置 `ts_decay(44)`；本类最高频 FULL 失败为 `HIGH_TURNOVER` 6，但 d=15–20 重衰减又无效，显示换手控制需落在适中单轴。
- **经验倾向，需复验**：全局队列以 `decay=0`（29,718）、`SUBINDUSTRY`（22,838）、`maxTrade=ON`（19,309）、`truncation=0.06`（19,580）、`nanHandling=OFF`（19,669）为主，属历史搜索偏好，不代表本类最优。
