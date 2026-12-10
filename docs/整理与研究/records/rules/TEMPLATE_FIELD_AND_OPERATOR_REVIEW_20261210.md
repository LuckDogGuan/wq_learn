# D1 筛查模板、字段与算子复核（2026-12-10）

窗口为 12 月 9 日 08:13 至 12 月 10 日 11:31 CST，接续[上轮复核](TEMPLATE_AUDIT_AND_REGION_REFRESH_20261209.md)。只读广州生产 `sim_tasks` 及同坐标字段快照。以发单时间截窗，模板胜率仅取纯 Stage 1–2 已完成 QUICK 的带符号 Sharpe，排除优化、探针、双支、FULL 和去重项。类别按主字段标记。命中数是表达式条数，字段和模板的贡献需要同字段对照。广州运行目录为 `jobos_theme_mix_20261209`，`rollout_phase=3`，A/B 对照开启。

## 筛查模板与字段

| D1 坐标 | 有效 QUICK | 未观测 / 在途 | Sharpe ≥ 0.80 | Sharpe ≥ 1.25 | 下轮调整依据 |
|---|---:|---:|---:|---:|---|
| EUR/TOP1200 | 443 | 8 / 0 | 9 | 0 | 9 条都来自 `model25/earnings_quality_raw_score`，最高 1.02，字段覆盖率 86.92%，日期覆盖率 100%。Analyst 207 条无 0.80 命中。优先换字段验证 `model25` 盈利质量的近邻，沿用同模板对照。 |
| USA/TOP3000 | 347 | 0 / 0 | 18 | 10 | `option3` 14 条中 8 条达到 1.25，来自 `opt3_volcallotma`（5/7）和 `opt3_volcallitm`（3/7）。`REG-USA-01/02/03` 各有 2 条。另 2 条来自 `earnings_chart_dl` 同一概率字段。 |
| GLB/TOPDIV3000 | 2,023 | 345 / 0 | 181 | 22 | 22 条集中于 `global_seasonal_model` 的 3/71 个字段。前两项是 `pv_dailycal_5d_return_quantile3_prob`（14/19）和 `pv_weekly_event_20d_return_quantile_probs`（6/31）。两项日期覆盖率均为 62.62%，接近 60% 初筛底线。分析 345 条未观测时单独对账。 |
| ASI/MINVOL1M | 772 | 49 / 8 | 23 | 16 | 16 条全部来自 `imbalance5/imb5_score`（16/16，最高 4.17）。平台显示 32,329 条 Alpha、3,470 位用户。可供消融使用，需继续看相关性。其余 756 条没有 1.25 命中，优先找第二个独立字段。 |

- **复核模板排名。** GLB 的 `REG-GLB-03` 为 2/57，`SPC-IMP-06` 为 2/61，`SPC-IMP-08` 为 1/60。三者在 0.80 阶分别为 17、19、19 条，可继续用同字段对照。`REG-ASI-02/03` 为 0/22 和 0/23。样本和字段分布不足以调整黑榜，当前双环记录为 25 个 GOOD、49 个 UNV、26 个已拉黑。
- **同字段、同设置交叉核验。** GLB 的 `pv_dailycal_5d_return_quantile3_prob` 用 `REG-GLB-03` 得到 Sharpe/Fitness 1.56/1.06，用 `SPC-IMP-06` 得到 1.33/0.92。换成 `prob_bucket3_pricevol_monthquarter_20d`，`SPC-IMP-08` 的 1.30/0.93 高于这两套模板。USA 的 `REG-USA-02` 在两个 `option3` 字段上均是 `REG-USA-01/02/03` 中的 Sharpe 和 Fitness 第一，可先保留作字段对照。每个模板和字段组合只有一条 QUICK。
- **用同一批样本检验初筛。** 全窗口统一套用 `Sharpe >= 1.25 && Fitness >= 0.90`，EUR、USA、GLB、ASI 分别为 0、0、5、16 条。只将 Fitness 改到 0.55 后为 0、1、10、16 条。EUR 同时将 Sharpe 改到 0.80 才得到 3 条，且来自同一字段。单放宽 Fitness 对 EUR 没有作用。保留原初筛和正式终检门槛。
- **区分字段可见与入队。** 用 BRAIN API 按地区、宇宙、D1 核对了四区各自的领跑字段。广州仍有旧作业 `S3-GLB-DLRFR-D2-20261209` 因字段快照缺少类别证据冻结，8 条独立处理。新字段入队前须比对对应快照中的字段、数据集和类别。见[字段快照缺口](FIELD_META_SNAPSHOT_GAP_20261209.md)。

## 已有 FULL 的算子对照

USA/TOP3000/D1，`option3/opt3_volcallotma`。下表五条台账设置完全一致，使用 `SUBINDUSTRY`、`decay=0`、`truncation=0.06`、`maxTrade=ON`。简式为 `group_neutralize(ts_rank(ts_backfill(opt3_volcallotma, 21), 66), industry)`。

| Alpha | 相对简式的处理 | Sharpe | Fitness | 换手 | Margin |
|---|---|---:|---:|---:|---:|
| `3q1z0AJz` | 简式 | 1.34 | 0.55 | 36.52% | 3.32 bp |
| `VkZ3JGnw` | `ts_rank` 后插入 10 日线性平滑 | 1.12 | 0.65 | 15.30% | 6.75 bp |
| `58rkWpRM` | `ts_rank` 后插入 20 日线性平滑 | 1.09 | 0.69 | 11.42% | 8.72 bp |
| `leE3XWx8` | 简式外包目标换手 10% | 0.78 | 0.43 | 8.81% | 8.57 bp |
| `GrXeJGVQ` | 简式外包目标换手 5% | 0.60 | 0.31 | 4.79% | 13.78 bp |

目标换手封装真实降低了换手，但两档都拖累 Sharpe 和 Fitness，本字段的冲线版本可以先删它。只删 `ts_decay_linear` 会牺牲 Fitness、换手和 Margin。再看独立的设置对照，简式仅改为设置层 `decay=10`（`783n9zV2`）得到 1.12 / 0.65 / 15.29% / 6.75 bp。改为 `decay=20`（`LLEdJGeL`）得到 1.09 / 0.69 / 11.41% / 8.77 bp。在该字段和其余参数下，可用一处设置替代表达式平滑，其他字段须重测。

## 减法精修入口

已有的 FULL 基线提供真实检查结果。自动精修先做最多两次单算子修改。第一次达标即转正式检查，有改善可在简式上再删一层，退步则回到上一个基线测试另一种删除。两次之后若仍未达标，按现有规则逐项调整设置。每次保留基线 Alpha、原式、删去的算子、前后 Sharpe / Fitness / 换手 / Margin 和检查项。目标失败差距减少至少 10% 或目标已通过，且没有新增硬失败时可以继续。目标差距持平时，只有 Sharpe、Fitness 和 Margin 都持平或提高才保留简式。

本地 `ablate simplify` 可预览删一层和删两层的候选。只删可静态核验的表达式节点，保留原字段集合和 VECTOR 聚合，除法或减法可用保留左侧的对照。JobOS 自动精修适用于现有非对照组的自适应 FULL 链，进行中的广州 A/B 仍按原方案执行。

例如，GLB 母本 `zqgW3gEG` 的 EMEA Sharpe 为 0.92，对照先保留已观察有效的 `group_zscore(..., country)` 和方向，生成仅删 `ts_decay_linear`、仅删 `ts_backfill`、两者一起删的变体。比较时沿用母本 `COUNTRY`、`decay=0`、`truncation=0.06`、`maxTrade=ON`。原批次未观测和资源 FAIL 的记录继续独立对账。见 [GLB 最近批次复核](../../../agy_os_autopilot/specs/20261210_glb_dlrfr_emea_v2/PLAN.md)。

```powershell
$env:PYTHONPATH = 'wq_research_v2/src'
python -m wq_research_v2 ablate simplify --region GLB --universe TOPDIV3000 --expr-a 'reverse(group_zscore(ts_decay_linear(ts_backfill(probability_label0_2quantile_60day_ohlcv_img, 21), 10), country))'
```
