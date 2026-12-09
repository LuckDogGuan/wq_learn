# 路线①（`EUR/TOP1200/D1`）≤2 类别合规点塔 & 同数据集经济学成对字段切换计划（2026-12-04）

- **机器可读总计划（已筛选就绪，恢复回测直接切换读取）**：`data/route1_eur_top1200/eur_top1200_le2cat_pair_plan_20261204.json`
- **全量原始字段缓存**：`data/route1_eur_top1200/eur_top1200_unlit_all_fields_20261204.json`（覆盖 `27` 个未点亮数据集、共 `914` 个原始字段）
- **合规红线**：100% 满足 `delay=1`、Gold-81、Decision #3（零 `+`/`*`/`trade_when`）、红线 #8（严格 `1–2` 个类别 -> `MATCHES_PYRAMID.effective >= 1`）。

## 一、三种方式实验编排与配额分配（等 SC/PC 验证收口后切换）

| 方式 | 类别数（`effective`） | 已预筛就绪表达式数 | 覆盖空白塔 | 核心思路 | 建议首轮配额分配 |
|---|---:|---:|---|---|---|
| **方式 A · 同数据集经济学成对字段** (`MODE_A_INTRA_PAIR`) | **1 类 (`effective=1`)** | **160**（来自 **65** 对配对） | 全 8 塔按命中分布 | 同集内 `pos/neg`、`start/stop`、`high/low`、`active/total`、`method1/method2` 等剪刀差/比值 | 40%（先跑 QUICK 初筛，命中 ≥1.25 立刻切同参 FULL） |
| **方式 B · 同类别多腿保守 AND** (`MODE_B_INTRA_CAT_MULTI`) | **1 类 (`effective=1`)** | **50** | 全 8 空白塔 | 复用原 `min(rank(A), rank(B))` 高产骨架，但两条腿锁定在**同一类别**内不同字段/不同数据集 | 25%（单塔纯倍率冲刺，优先 `institutions / socialmedia / news / sentiment`） |
| **方式 C · 严控双类 2–3 腿门控** (`MODE_C_STRICT_2CAT`) | **2 类 (`effective=2`)** | **60** | 全 8 空白塔 × 4 强锚点 | 复刻 `059_HYFIN` 胜出骨架，**硬锁最多 2 类**（即使 3 腿，第 3 腿也只复用这 2 类之一） | 35%（最快出 `0-FAIL` 与高 Ladder，直接对照验证 2 类 vs 原 3 类） |

## 二、8 个未点亮类别字段与经济学配对命中统计

| 空白类别 | 达门槛干净字段数（`cov>=0.42, dCov>=0.60`） | 命中经济学字段对数 | 方式 A 表达式 | 方式 B 表达式 | 方式 C 表达式 |
|---|---:|---:|---:|---:|---:|
| **news** | 279 | 6 | 13 | 8 | 8 |
| **sentiment** | 279 | 39 | 87 | 8 | 8 |
| **earnings** | 49 | 2 | 6 | 8 | 20 |
| **socialmedia** | 2 | 0 | 0 | 1 | 8 |
| **macro** | 5 | 1 | 3 | 8 | 8 |
| **institutions** | 41 | 5 | 15 | 8 | 8 |
| **insiders** | 42 | 12 | 36 | 8 | 8 |
| **imbalance** | 2 | 0 | 0 | 1 | 20 |

## 三、代表性同数据集经济学成对字段样本（方式 A · `effective=1`）

| 类别 | 数据集 | 模式族 | 规则 | 字段 A | 字段 B | 覆盖率 (A/B) | 经济学含义 |
|---|---|---|---|---|---|---:|---|
| sentiment | `sentiment27` | `STEM_HORIZON_DIFF` | `snt27_relpopularity:1_vs_8` | `snt27_relpopularity1` | `snt27_relpopularity08` | 1.00/1.00 | 同词干跨窗口/跨档位结构差 |
| institutions | `institutions6` | `BENCHMARK_RELATIVE` | `institutions/all_owners` | `aggregate_equity_value_institutions` | `aggregate_equity_value_all_owners` | 1.00/1.00 | 机构持股占全体股东比例 |
| institutions | `institutions6` | `BENCHMARK_RELATIVE` | `institutions/all_owners` | `aggregate_share_count_institutions` | `aggregate_share_count_all_owners` | 1.00/1.00 | 机构持股占全体股东比例 |
| institutions | `institutions6` | `POLARITY_SPREAD` | `buyers/sellers` | `count_institutional_buyers_security` | `count_institutional_sellers_security` | 1.00/1.00 | 买方机构/主体数减卖方数 |
| institutions | `institutions6` | `POLARITY_SPREAD` | `acquired/disposed` | `quantity_institutional_shares_acquired` | `quantity_institutional_shares_disposed` | 1.00/1.00 | 增持/买入减减持/卖出净变动 |
| sentiment | `sentiment21` | `DISPERSION_OR_SNR` | `max/min` | `snt21_2neg_max` | `snt21_2neg_min` | 0.93/0.93 | 最大最小极差 |
| sentiment | `sentiment21` | `DISPERSION_OR_SNR` | `mean/std` | `snt21_2neg_mean` | `snt21_2neg_std` | 0.93/0.93 | 均值/标准差信噪比 |
| sentiment | `sentiment21` | `DISPERSION_OR_SNR` | `max/min` | `snt21_2neut_max` | `snt21_2neut_min` | 0.93/0.93 | 最大最小极差 |
| sentiment | `sentiment21` | `DISPERSION_OR_SNR` | `mean/std` | `snt21_2neut_mean` | `snt21_2neut_std` | 0.93/0.93 | 均值/标准差信噪比 |
| institutions | `institutions6` | `POLARITY_SPREAD` | `acquired/disposed` | `market_value_institutional_shares_acquired` | `market_value_institutional_shares_disposed` | 1.00/0.93 | 增持/买入减减持/卖出净变动 |
| news | `news85` | `DISPERSION_OR_SNR` | `highest/lowest` | `sentiment1_highest_score` | `sentiment1_lowest_score` | 0.84/0.84 | 最高分减最低分极差 |
| news | `news85` | `DISPERSION_OR_SNR` | `highest/lowest` | `sentiment2_highest_score` | `sentiment2_lowest_score` | 0.84/0.84 | 最高分减最低分极差 |
| news | `news84` | `DISPERSION_OR_SNR` | `max/min` | `max_primary_sentiment_score_transfer` | `min_primary_sentiment_score_transfer` | 0.80/0.80 | 最大最小极差 |
| news | `news84` | `DISPERSION_OR_SNR` | `max/min` | `max_secondary_sentiment_score_transfer` | `min_secondary_sentiment_score_transfer` | 0.80/0.80 | 最大最小极差 |
| news | `news84` | `DISPERSION_OR_SNR` | `max/min` | `max_sentiment_score_transfer` | `min_sentiment_score_transfer` | 0.80/0.80 | 最大最小极差 |
| insiders | `insider_agg_matrix` | `STEM_HORIZON_DIFF` | `directional_significant_value:1_vs_4` | `directional_significant_value_1` | `directional_significant_value_4` | 0.61/0.61 | 同词干跨窗口/跨档位结构差 |
| insiders | `insider_agg_matrix` | `STEM_HORIZON_DIFF` | `significant_value:1_vs_4` | `significant_value_1` | `significant_value_4` | 0.61/0.61 | 同词干跨窗口/跨档位结构差 |
| insiders | `insider_agg_matrix` | `STEM_HORIZON_DIFF` | `top_directional_significant_value:1_vs_4` | `top_directional_significant_value_1` | `top_directional_significant_value_4` | 0.61/0.61 | 同词干跨窗口/跨档位结构差 |
| insiders | `insider_agg_matrix` | `STEM_HORIZON_DIFF` | `top_significant_value:1_vs_4` | `top_significant_value_1` | `top_significant_value_4` | 0.61/0.61 | 同词干跨窗口/跨档位结构差 |
| insiders | `insider_agg_matrix` | `POLARITY_SPREAD` | `buy/sell` | `avg_buy_shares` | `avg_sell_shares` | 0.61/0.61 | 买卖净流向 |
| earnings | `earnings_sent_matrix` | `POLARITY_SPREAD` | `positive/negative` | `positive_sentiment_probability_3` | `negative_sentiment_probability_3` | 0.51/0.51 | 正负情绪/观点剪刀差 |
| earnings | `earnings_sent_matrix` | `TERM_OR_WINDOW` | `method1/method2` | `sentiment_weighting_method1` | `sentiment_weighting_method2` | 0.51/0.51 | 同源双加权口径分歧 |
| macro | `macro27` | `TERM_OR_WINDOW` | `active/closed` | `avg_days_job_posting_active` | `avg_days_job_posting_closed` | 0.43/0.43 | 在招/活跃周期减关闭周期 |

## 四、后续切换执行步骤（零改造一键切换）

1. **当前阶段（等待 SC/PC 验证收口）**：保持广州回测暂停，不抢占 worker 池；
2. **恢复广州前必备动作**：因账号已修改密码，恢复广州前务必先同步新密码到广州 `/root/worldquont/Password/config.yaml`；
3. **一键切换队列**：从 `eur_top1200_le2cat_pair_plan_20261204.json` 导出 8 条/批的 `EUR/TOP1200/D1` JSON 投递至广州 `normal_inbox/`（Stage 1–2 `QUICK, decay=0, SUBINDUSTRY / COUNTRY / FAST`，Stage 3 命中 `Sh>=1.25` 同参转 `FULL + maxTrade=ON + decay∈{5,10}`）；
4. **终检红线**：全程经过已修复的 `build_eur_top1200_categorized_catalog.py`（硬拦 `>2` 类）与 `autopatch_eur_0fail_tags_20261204.py`（实盘核验 `MATCHES_PYRAMID.effective >= 1`），提交走新版 `scripts/ops/提交因子/submit_alphas_v2.py`。