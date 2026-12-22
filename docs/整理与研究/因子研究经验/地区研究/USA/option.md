# USA / option

**研究机制**　隐含波动率偏斜、期限结构、看涨看跌差及隐含和实现波动差。

## 当前覆盖

当前字段总量采用已核对数据集目录中的 `fieldCount` 声明，历史字段数采用广州台账中已映射的去重字段 ID。字段分页仅完成局部样本，历史字段数不能直接视为当前可用字段的精确覆盖率。

| Universe | 当前可见集 | 当前集且广州有观测 | 当前集未见广州观测 | 目录声明字段数 | 广州已映射字段数 | 主类别 QUICK / FULL | Sh ≥ 0.80 / ≥ 1.25 | Double-2 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| TOP1000 | 6 | 0 | 6 | 619 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP200 | 6 | 0 | 6 | 619 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP2000 | 6 | 0 | 6 | 619 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOP3000 | 6 | 1 | 5 | 619 | 14 | 1044 / 33 | 171 / 62 | 0 |
| TOP500 | 6 | 0 | 6 | 619 | 0 | 0 / 0 | 0 / 0 | 0 |
| TOPSP500 | 6 | 0 | 6 | 619 | 0 | 0 / 0 | 0 / 0 | 0 |

## 已观测证据

按广州主库已观测表达式统计。一个表达式包含多个字段或数据集时可在多条数据集计数中出现。

| Universe | Dataset | 主库观测 Alpha | 含广州旧库/ARC 的观测 |
|---|---|---:|---:|
| TOP3000 | `option3` | 1,558 | 1,558 |

| Universe | 字段 | 类型证据 | 表达式数 | Sh ≥ 1.25 |
|---|---|---|---:|---:|
| TOP3000 | `opt3_volcallotma` | MATRIX | 99 | 17 |
| TOP3000 | `opt3_volcallatm` | MATRIX | 262 | 15 |
| TOP3000 | `opt3_volcallotmb` | MATRIX | 252 | 13 |
| TOP3000 | `opt3_volcallitm` | MATRIX | 130 | 11 |
| TOP3000 | `opt3_openintecallatm` | MATRIX | 120 | 2 |

- 常用算子（主类别关联频次）　`ts_backfill` 1,077、`group_zscore` 683、`rank` 494、`min` 476、`group_rank` 226、`ts_zscore` 160。
- FULL 失败项　`LOW_FITNESS` 16、`LOW_SHARPE` 16、`LOW_2Y_SHARPE` 12、`IS_LADDER_SHARPE` 4、`LOW_SUB_UNIVERSE_SHARPE` 1。
- 骨架数　48。最高频结构 `min(rank(group_zscore(ts_backfill(F1,NUM),group_or_constant)),rank(group_zscore(ts_backfill(F2,NUM),group_or_constant)))`。

## 历史改善线索

以下为历史 FULL 条目，按 Margin 排序且平台当时记录类别数符合要求。历史检查与相关性需重新确认。

| Alpha | Universe | Sh / Fit | Margin | 当时记录失败项 |
|---|---|---|---:|---|
| `3q1z0AJz` | TOP3000 | 1.34 / 0.55 | 3.32 bp | 零记录 FAIL |
| `P0YQlzOq` | TOP3000 | 1.31 / 0.53 | 3.30 bp | 零记录 FAIL |

## 待验证方向

- 围绕隐含波动率偏斜、期限结构、看涨看跌差及隐含和实现波动差选取可解释基线；独立对照数据质量、顺序和设置。
- 在广州有完整观测的字段上先做控制变量；类型、字段类别及可用性需在新实验前检查。
- 以下是目录内未匹配到广州已观测数据集的候选。仅按目录覆盖质量排序，仍需检查拥挤度、时间特性和经济含义。

| Universe | Dataset | 字段声明数 | Coverage / DateCoverage |
|---|---|---:|---|
| TOP1000 | `option9` | 74 | 0.9817 / 0.9507 |
| TOP1000 | `option40` | 208 | 0.9755 / 0.9507 |
| TOP200 | `option9` | 74 | 0.9817 / 0.9507 |
| TOP200 | `option40` | 208 | 0.9755 / 0.9507 |
| TOP2000 | `option9` | 74 | 0.9817 / 0.9507 |
| TOP2000 | `option40` | 208 | 0.9755 / 0.9507 |
| TOP3000 | `option9` | 74 | 0.9817 / 0.9507 |
| TOP3000 | `option40` | 208 | 0.9755 / 0.9507 |
| TOP500 | `option9` | 74 | 0.9817 / 0.9507 |
| TOP500 | `option40` | 208 | 0.9755 / 0.9507 |
| TOPSP500 | `option9` | 74 | 0.9817 / 0.9507 |
| TOPSP500 | `option40` | 208 | 0.9755 / 0.9507 |

## 详细证据

- [数据集逐项覆盖](../../全局覆盖/数据集覆盖.csv)
- [字段历史使用](../../全局覆盖/全历史字段使用.csv)
- [算子与骨架](../../全局覆盖/地区类别算子.csv) · [骨架](../../全局覆盖/地区类别骨架.csv)
- [成败经验与反例](../../成败经验与反例库.md) · [实验清单](../../待验证实验清单.md)

## 历史回测与优化实证补充

> 独立快照补充，不改写上文。快照边界：证据包无统一 `generated_at`，以包内最新时间戳 `2026-12-15T08:40:04Z` 为参考上界；口径为 `category_stats`/优化台账聚合，失败项多标签计数，台账含跨区或跨组合条目。

### 1. 去重后的历史实测规模
- **全局覆盖与台账**：主表 TOP3000 32,273 任务（QUICK 27,055/FULL 4,120）；16 类解析 30,573；EFF 21/INEFF 28；单轴父子 263 对（14 改善/219 恶化）；`synced_guangzhou` 去重 19,118 Alpha（Sh≥1.25 582、Double-2 3）；`alphaforge_v4_runs` 0。
- **option 本类**：解析 1,077（QUICK 1,044 / FULL 33；Sh≥0.80 171、Sh≥1.25 62；Double-2 0）。

### 2. 高频 FULL 失败项分布（真实计数排序）
- `LOW_FITNESS` 16 → `LOW_SHARPE` 16 → `LOW_2Y_SHARPE` 12 → `IS_LADDER_SHARPE` 4 → `LOW_SUB_UNIVERSE_SHARPE` 1。

### 3. 已验证有效/无效杠杆
- **EFF 双类融合**：期权偏度 `iv_call_60 - iv_put_60` 与 0-OS `other545` 严格双类融合，配 `quantile(cauchy)` + `RAM`/`STATISTICAL`；`78vOeL8L`（TOP2000 RAM）Sh 1.78/Fit 1.75/Margin 19.3bp/SC 0.1739/PC 0.6504，`1YlvrNqW`（TOP3000 STAT）Sh 1.91/Fit 1.71/Margin 16.0bp/SC 0.2546/PC 0.6910，PC≥0.70 均为 0（EFF-82）。
- **EFF 动态分桶**：期权偏度改用动态波动率分桶 `densify(bucket(rank(ts_std_dev(returns,22)),0,1,0.2))` + `STATISTICAL` + `signed_power(2)`，PC≥0.70 从 770 压至 2、PC 0.7271、PC≥0.80 为 0、SC 0.250、Sh 1.71/Fit 1.58/Margin 17.1bp；单用尚未破 PC<0.70，需再叠加双类融合或 `quantile`（EFF-84）。
- **INEFF 无方向/高换手**：`expected_move` 0/64（max 0.76），纯期权绝对预期振幅无方向性，不宜作独立主信号（INEFF-05）；`option_chart_model` 虽 maxSh 1.41，但换手 89%–105%、2Y 0.99–1.17，不宜单打（INEFF-10）。
- **旁证与通用反例**：`other545` 单支 Sh 仅 0.78，作为第二类腿才转有效（INEFF-89 → EFF-82）；`tail(newval=0)` 后外包 `hump`（INEFF-01）、多轴同改（INEFF-02）、外层 TVR/hump（INEFF-97）与同参 FULL 数值不变（INEFF-33/35）均需规避。

### 4. 配置分布观察（经验倾向，需复验）
- 案例可见：有效路径集中于 `quantile(cauchy)`/`RAM`/`STATISTICAL`、动态波动率分桶、`signed_power(2)` 与严格双类融合；原始期权单集易在 `LOW_FITNESS`/`LOW_SHARPE`/`LOW_2Y_SHARPE` 失败。
- **经验倾向，需复验**：全局队列以 `decay=0`（29,718）、`SUBINDUSTRY`（22,838）、`maxTrade=ON`（19,309）、`truncation=0.06`（19,580）、`nanHandling=OFF`（19,669）为主，属历史搜索偏好，不代表期权类最优。
