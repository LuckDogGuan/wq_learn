"""Low-memory D1-Only RA Production Runner & Multi-Market Auto-Pivot Daemon for Guangzhou server (1.9 GiB RAM).

Strictly enforces:
- RA-Only D1 pipeline (PPA kept completely separate to avoid complexity/confusion)
- Delay = 1 hard lock, Decision #3 (NO add/multiply/trade_when), Gold 81 operator whitelist
- Hourly Audit #2 Pivot (v4):
  * Upgrades STAGE12_TEMPLATES_8 to 4 pure symmetric pairs (both + and - for 1-op raw industry zscore,
    10d decay subindustry rank, 22d smoothed subindustry zscore, and 66d ts_zscore subindustry rank)
    so neither fundamental level signals (ROA/model25/option) nor TS-change signals miss their sign!
  * Shifts firepower to Tier-1 High-Base institutional heavyweights:
    EUR/model25 (value/momentum/efficiency percentiles, 0 OS),
    USA/option_horizon_decomp (Alphas=0 Put/Call OI & Vol ratios + IV term spreads, 0 OS),
    GLB/model239 + sentiment26 + analyst15 (WDS blue-ocean + 2->3 quick-win),
    ASI/price_signal_dl (8 positive POOL_B seeds), USA/price_signal_dl (10 positive POOL_B seeds),
    DEU/fundamental6 (ROA |Sh|=1.05, 59.8bp Margin), HKG/news_sentiment_dl (+0.95), KOR/equity_forum_data (+0.76).
  * Cuts dead/0-hit directions (CHN/analyst45, DEU/other250, GBR/other250, IND/ai_news_scores).
- Automatic POSITIVE-Sharpe dataset-level early stop (immune to CHN borrow-cost double-negative mirage).
- 8-item Multi-Sim packing, weighted slot concurrency (GLB=2 slots), SQLite WAL checkpoints, zero /submit calls.
"""
from __future__ import annotations

import argparse
import gc
import itertools
import json
import threading
import time
from collections import deque
from contextlib import ExitStack
from dataclasses import asdict
from datetime import UTC, date, datetime, time as day_time, timedelta
from pathlib import Path
from typing import Any, Optional

import requests

from wq_research_v2.alpha_screen_rules import get_d1_profile
from wq_research_v2.auth_session import BiometricsRequiredError, BrainAuthenticationError, BrainAuthSession
from wq_research_v2.batch_audit_logger import build_batch_audit_report, render_batch_audit_markdown
from wq_research_v2.blacklist_registry import BlacklistRegistry
from wq_research_v2.config_loader import LEDGER_DB_PATH
from wq_research_v2.job_os_daily_acceptance import BIG4_REGION_SET
from wq_research_v2.job_os_quota import QUOTA_RESERVATION_SQL
from wq_research_v2.ledger_store import LedgerStore
from wq_research_v2.pc_breakout_lab import S3_ALPHA0_VERIFIED_FIELDS
from wq_research_v2.quota_tracker import NY_TZ, QuotaTracker, current_est_platform_date
from wq_research_v2.ra_evaluator import D1RAEvaluator
from wq_research_v2.runtime_control import DRAIN_CONFIRMED_PREFIX
from wq_research_v2.seed_pruner import PruningConfig, prune_similar_seeds
from wq_research_v2.sim_runner import JOB_OS_COMPLETION_UNCONFIRMED, SimRunner, max_threads_for_region
from wq_research_v2.stage23_refiner import build_all_stage23_refiner_specs

# Default high-Base institutional-alpha-first D1 exploration order (every region tracked independently!)
HIGH_BASE_MULTI_MARKET_ORDER: list[str] = [
    "EUR", "USA", "ASI", "DEU", "HKG", "KOR"
]

# Verified clean D1 RA seed pools (ALL live-checked against cnhkmcp get_datafields on 2026-11-25).
CURATED_RA_D1_CAMPAIGNS: list[dict[str, Any]] = [
    # ==================== AUDIT #23 FRESH NORMAL PURE-MATRIX PYRAMID MINES (EUR/analyst11 + USA/model110 + USA/shortinterest6 + USA/analyst11) ====================
    # ==================== AUDIT #30 EST 2026-11-28 NORMAL PURE-MATRIX REFILL (EUR:2 + USA:2 + ASI:1 + KOR:1) ====================
    # Retired completed EUR_AIFACT_TRANSFER_NORM (432/432 QUICK completed, 19 S1, 2 S2, GrQ6d11O Sh=1.29),
    # completed USA_AIEQ_ALPHA_NORM (440/440 QUICK completed, 67 S1, 26 S2, LL86Rx8e Sh=1.45 RAM PC ge070=2),
    # and auto-stopped USA_SNT23_MATRIX_FREE (0/64 >= 0.80, maxSh=0.37, INEFF-37).
    # Added 6 fresh live-verified high-coverage (cov=0.80..1.00, dCov=0.95..1.00) pure-MATRIX NORMAL campaigns
    # across EUR:2, USA:2, ASI:1, KOR:1 (plus KOR_M31_ERQ_FREE for Phase-2 Alphas=0) to push EST 2026-11-28
    # NORMAL completions from 776 -> 4,500+!
    {
        "campaign_id": "EUR_M50_COUNTRY_NORM",
        "region": "EUR",
        "universe": "TOP2500",
        "dataset_id": "model50",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["SUBINDUSTRY", "COUNTRY"],
        "fields": [
            "country_level_external_financing_score",
            "country_level_analyst_forecast_revision_score",
            "country_level_earnings_valuation_score",
            "country_level_profitability_score",
            "country_level_financial_leverage_score",
            "country_level_fundamental_stability_score",
            "country_level_shareholder_yield_score",
            "country_level_analyst_forecast_dispersion_score",
        ],
    },
    {
        "campaign_id": "EUR_NEWS85_PYRAMID_NORM",
        "region": "EUR",
        "universe": "TOP2500",
        "dataset_id": "news85",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["SUBINDUSTRY", "COUNTRY"],
        "fields": [
            "sentiment2_highest_score",
            "sentiment2_distribution_skewness",
            "sentiment1_distribution_skewness",
            "sentiment_overall_median",
            "sentiment_overall_minimum",
            "sentiment1_median_value",
            "sentiment2_aggregate_total",
            "sentiment1_aggregate_total",
        ],
    },
    {
        "campaign_id": "USA_AIEQ_ALPHA_V2_NORM",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "ai_equity_alpha",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["SUBINDUSTRY", "CROWDING"],
        "fields": [
            "analyst_recommendation_consensus",
            "asset_impairment_risk_score_21",
            "asset_impairment_risk_score_3",
            "business_model_volatility_metric",
            "analyst_earnings_surprise_score",
            "analyst_forecast_change_metric",
            "analyst_opinion_metric_3",
            "analyst_sentiment_score_2",
        ],
    },
    {
        "campaign_id": "USA_OTH596_SENT_NORM",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "other596",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["SUBINDUSTRY", "CROWDING"],
        "fields": [
            "oth596_3neg_conf_low",
            "oth596_3neg_conf_up",
            "oth596_3neg_max",
            "oth596_2neg_conf_low",
            "oth596_2neg_conf_up",
            "oth596_2neg_max",
            "oth596_2neg_median",
            "oth596_2neut_conf_low",
        ],
    },
    {
        "campaign_id": "ASI_SNT23_PYRAMID_NORM",
        "region": "ASI",
        "universe": "MINVOL1M",
        "dataset_id": "sentiment23",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "max_trade": "ON",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "COUNTRY",
        "alt_neuts": ["SUBINDUSTRY", "REVERSION_AND_MOMENTUM"],
        "fields": [
            "snt23_2neut_min_12",
            "snt23_2pos_min_13",
            "snt23_2neut_mean_15",
            "snt23_2neut_median_2",
            "snt23_2pos_conf_low_10",
            "snt23_2pos_mean_1",
            "snt23_3dts_tuen",
            "snt23_2pos_conf_up_11",
        ],
    },
    {
        "campaign_id": "KOR_M109_FUND_NORM",
        "region": "KOR",
        "universe": "TOP600",
        "dataset_id": "model109",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "max_trade": "ON",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "SUBINDUSTRY",
        "alt_neuts": ["INDUSTRY", "REVERSION_AND_MOMENTUM"],
        "fields": [
            "analyst_recommendation_count",
            "analyst_recommendation_diffusion_3m",
            "analyst_ebitda_diffusion_fy1_3m",
            "asset_turnover_change_yoy",
            "analyst_dividend_diffusion_fy1_3m",
            "accruals_percentage_earnings",
            "asset_turnover_ratio_2",
            "analyst_book_value_diffusion_fy1_3m",
        ],
    },
    {
        "campaign_id": "KOR_M31_ERQ_FREE",
        "region": "KOR",
        "universe": "TOP600",
        "dataset_id": "model31",
        "queue_type": "UNUSED_ALPHA0",
        "field_type": "MATRIX",
        "max_trade": "ON",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "SUBINDUSTRY",
        "alt_neuts": ["INDUSTRY", "REVERSION_AND_MOMENTUM"],
        "fields": [
            "cashflow_factor_score_prev_quarter",
            "cashflow_factor_score_prev_year",
            "earnings_quality_raw_score_prev_quarter",
            "earnings_quality_region_rank_prev_quarter",
            "gross_profit_margin_prev_quarter",
            "gross_profit_margin_prev_year",
            "leverage_ratio_prev_quarter",
            "book_value_per_share_prev_year",
        ],
    },
    {
        "campaign_id": "EUR_AIEQ_VEC_FREE",
        "region": "EUR",
        "universe": "TOP2500",
        "dataset_id": "ai_equity_alpha",
        "queue_type": "UNUSED_ALPHA0",
        "field_type": "VECTOR",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["SUBINDUSTRY", "CROWDING"],
        "fields": [
            "analyst_forecast_revision_factor_3",
            "analyst_opinion_metric",
            "analyst_opinion_metric_6",
            "analyst_opinion_metric_8",
            "analyst_sentiment_score_7",
            "analyst_sentiment_score_8",
        ],
    },
    {
        "campaign_id": "USA_ANL10_SURP_FREE",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "analyst10",
        "queue_type": "UNUSED_ALPHA0",
        "field_type": "MATRIX",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["SUBINDUSTRY", "CROWDING"],
        "fields": [
            "anl10_salfq2_pred_surps_v1_969",
            "anl10_prefq2_pred_surps_v1_1347",
            "anl10_preinnovation_score_fy2_1386",
            "anl10_prenormal_increase_fq2_1390",
            "anl10_salinnovate_decrease_fq2_1716",
            "anl10_nerrevise_value_fy2_2001",
            "anl10_nerrevise_ratio_to_consensus_fq2_2016",
            "anl10_nerrevise_ratio_to_close_fy2_2018",
        ],
    },
    {
        "campaign_id": "ASI_AIEQ_VEC_V2_FREE",
        "region": "ASI",
        "universe": "MINVOL1M",
        "dataset_id": "ai_equity_alpha",
        "queue_type": "UNUSED_ALPHA0",
        "field_type": "VECTOR",
        "max_trade": "ON",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "COUNTRY",
        "alt_neuts": ["SUBINDUSTRY", "REVERSION_AND_MOMENTUM"],
        "fields": [
            "asset_impairment_probability_2",
            "asset_liquidity_score_2",
            "asset_utilization_efficiency_score",
            "business_model_clarity_score_3",
            "buzz_trend_metric",
            "combined_technical_indicators_2",
            "analyst_sentiment_score_8",
            "analyst_view_score_2",
        ],
    },
    {
        "campaign_id": "USA_SNT21_MATRIX_FREE",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "sentiment21",
        "queue_type": "UNUSED_ALPHA0",
        "field_type": "MATRIX",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["SUBINDUSTRY", "CROWDING"],
        "fields": [
            "snt21_4neg_conf_low_171",
            "snt21_4neg_min_172",
            "snt21_4neg_median_174",
            "snt21_4neut_median_179",
            "snt21_4neut_conf_up_180",
            "snt21_4neut_max_181",
            "snt21_4dts_tuen_187",
            "snt21_7dts_tuen",
        ],
    },
    {
        "campaign_id": "USA_AIEQ_VEC_FREE",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "ai_equity_alpha",
        "queue_type": "UNUSED_ALPHA0",
        "field_type": "VECTOR",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["SUBINDUSTRY", "CROWDING"],
        "fields": [
            "analyst_forecast_change_metric_21",
            "analyst_forecast_revision_factor_31",
            "asset_impairment_risk_score_42",
            "buzz_intensity_score_61",
            "buzz_trend_metric_3",
            "buzz_trend_metric_4",
            "cashflow_trend_analysis_101",
            "cashflow_trend_analysis_12",
        ],
    },
    {
        "campaign_id": "ASI_AIEQ_VEC_FREE",
        "region": "ASI",
        "universe": "MINVOL1M",
        "dataset_id": "ai_equity_alpha",
        "queue_type": "UNUSED_ALPHA0",
        "field_type": "VECTOR",
        "max_trade": "ON",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "COUNTRY",
        "alt_neuts": ["SUBINDUSTRY", "REVERSION_AND_MOMENTUM"],
        "fields": [
            "asset_impairment_risk_score_4",
            "asset_impairment_risk_score_41",
            "balance_sheet_trend_metric_31",
            "balance_sheet_trend_metric_3",
            "balance_sheet_trend_metric_41",
            "balance_sheet_trend_metric_4",
            "buzz_intensity_score_61",
            "cashflow_trend_analysis_10",
        ],
    },
    {
        "campaign_id": "KOR_AIEQ_VEC_FREE",
        "region": "KOR",
        "universe": "TOP600",
        "dataset_id": "ai_equity_alpha",
        "queue_type": "UNUSED_ALPHA0",
        "field_type": "VECTOR",
        "max_trade": "ON",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "SUBINDUSTRY",
        "alt_neuts": ["INDUSTRY", "REVERSION_AND_MOMENTUM"],
        "fields": [
            "accounting_forensics_factor_41",
            "accruals_contribution_score_5",
            "accruals_contribution_score_51",
            "analyst_forecast_change_metric_2",
            "analyst_forecast_change_metric_21",
            "asset_impairment_risk_score_4",
            "asset_impairment_risk_score_41",
            "balance_sheet_trend_metric_31",
        ],
    },
    {
        "campaign_id": "ASI_ANL39_STARMINE_NORM",
        "region": "ASI",
        "universe": "MINVOL1M",
        "dataset_id": "analyst39",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "max_trade": "ON",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "COUNTRY",
        "alt_neuts": ["SUBINDUSTRY", "REVERSION_AND_MOMENTUM"],
        "fields": [
            "anl39_agrosmgn2",
            "anl39_qtanbvps",
            "anl39_qtotd2eq2",
            "anl39_qepsinclxo",
            "anl39_spvbq",
            "anl39_ptmepsincx",
            "anl39_spvba",
            "anl39_rasv2_atotd2eq",
        ],
    },
    {
        "campaign_id": "ASI_ANL_CONSENSUS_NORM",
        "region": "ASI",
        "universe": "MINVOL1M",
        "dataset_id": "analyst_consensus",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "max_trade": "ON",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "COUNTRY",
        "alt_neuts": ["SUBINDUSTRY", "REVERSION_AND_MOMENTUM"],
        "fields": [
            "min_estimate_fxadj_targetprice_annual12_tribes",
            "median_estimate_fxadj_targetprice_annual12_tribes",
            "median_estimate_targetprice_annual12_tribes",
            "max_estimate_targetprice_annual12_tribes",
            "min_estimate_targetprice_annual12_tribes",
            "max_estimate_fxadj_targetprice_annual12_tribes",
            "mean_estimate_fxadj_targetprice_annual12_tribes",
            "mean_estimate_targetprice_annual12_tribes",
        ],
    },
    # ==================== 10% QUOTA ADMIN ORIGINAL (WL13229/KH94146) CLEAN TEMPLATE A/B BENCHMARK ====================
    {
        "campaign_id": "USA_ADMIN_TPL_BENCH_FREE",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "analyst_revision_horizons",
        "queue_type": "UNUSED_ALPHA0",
        "field_type": "CUSTOM_EXPRS",
        "default_neut": "SUBINDUSTRY",
        "alt_neuts": ["REVERSION_AND_MOMENTUM"],
        "custom_base_exprs": [
            ("adm_avdiff66_epsl", "ts_av_diff(ts_backfill(mean_revisioncluster_revision_pct_quarterly_eps_long, 21), 66)"),
            ("adm_tsrank252_epsl", "ts_rank(ts_backfill(mean_revisioncluster_revision_pct_quarterly_eps_long, 21), 252)"),
            ("adm_tsir22_ebit14", "ts_ir(ts_backfill(analyst_count_lowering_next_year_ebitda_14d_long_2, 21), 22)"),
            ("adm_delta22_upg7", "ts_delta(ts_backfill(analyst_recommendation_upgrades_7d_medium, 21), 22)"),
        ],
    },
    {
        "campaign_id": "EUR_ADMIN_TPL_BENCH_NORM",
        "region": "EUR",
        "universe": "TOP2500",
        "dataset_id": "shortinterest6",
        "queue_type": "NORMAL",
        "field_type": "CUSTOM_EXPRS",
        "default_neut": "SUBINDUSTRY",
        "alt_neuts": ["REVERSION_AND_MOMENTUM"],
        "custom_base_exprs": [
            ("adm_avdiff66_siind", "ts_av_diff(ts_backfill(star_hold_industry_rank, 21), 66)"),
            ("adm_tsrank126_siind", "ts_rank(ts_backfill(star_hold_industry_rank, 21), 126)"),
            ("adm_avdiff66_siglb", "ts_av_diff(ts_backfill(star_hold_global_screening_rank, 21), 66)"),
            ("adm_tsir22_siglb", "ts_ir(ts_backfill(star_hold_global_screening_rank, 21), 22)"),
        ],
    },
    # ==================== AUDIT #15 PHASE-2 WAVE-3 ALPHAS=0 FREE MINES (2026-11-27 06:52 CST) ====================
    # ASI/multifactor_return_pred just exploded (Sh=2.87/2Y=3.07, 4x 0-FAIL QUICK in 96 sims!) and USA hit Sh=1.59!
    # Expand multifactor_return_pred V2 (incl. USA short_term_regime2_quantile1_r60_pred!) + 2 fresh USA NLP Alphas=0 mines!
    {
        "campaign_id": "USA_MF120_V2_FREE",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "multifactor_return_pred",
        "queue_type": "UNUSED_ALPHA0",
        "field_type": "MATRIX",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "SUBINDUSTRY",
        "alt_neuts": ["CROWDING", "REVERSION_AND_MOMENTUM"],
        "fields": [
            "short_term_regime2_quantile1_r60_pred",
            "short_term_quantile5_confidence_r60",
            "short_hedge_quantile5_r60_pred",
            "short_hedge2_quantile5_confidence_r60",
            "short_term_quantile5_confidence_r20",
            "short_hedge2_quantile5_confidence_r20",
            "price_volume_quantile5_confidence_r20",
            "regime4_quantile5_r5_pred",
        ],
    },
    {
        "campaign_id": "ASI_MF120_V2_FREE",
        "region": "ASI",
        "universe": "MINVOL1M",
        "dataset_id": "multifactor_return_pred",
        "queue_type": "UNUSED_ALPHA0",
        "field_type": "MATRIX",
        "max_trade": "ON",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "COUNTRY",
        "alt_neuts": ["SUBINDUSTRY", "CROWDING"],
        "fields": [
            "short_hedge3_60d_single_quantile_pred",
            "short_hedge3_60d_5quantile_confidence",
            "short_hedge3_20d_5quantile_confidence",
            "short_hedge3_5d_5quantile_confidence",
            "short_term_5d_5quantile_confidence_score",
            "regime4_5d_5quantile_pred",
            "regime4_5d_single_quantile_pred",
            "short_horizon_hedge3_5d_5quantile_signal",
        ],
    },
    # Retired at Audit #27 (INEFF-29): USA_FINNEWS_NLP_FREE (2/104 >= 0.80, max=0.81) & USA_MMP_NLP_FREE (1/64 >= 0.80, max=0.84).
    # ==================== AUDIT #14 PHASE-2 WAVE-2 ALPHAS=0 60d/120d FREE MINES (2026-11-27 04:53 CST) ====================
    # ASI/global_seasonal_model exploded on Wave 1 (89 S1 / 39 S2 / 12 S3 >=1.58, 16-38bp!).
    # Expand proven 60d/120d Alphas=0 (alphaCount==0, MATRIX, cov=0.954..1.000) across EUR, USA & ASI at ZERO quota cost!
    {
        "campaign_id": "EUR_GLBSEASON_60D_FREE",
        "region": "EUR",
        "universe": "TOP2500",
        "dataset_id": "global_seasonal_model",
        "queue_type": "UNUSED_ALPHA0",
        "field_type": "MATRIX",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["CROWDING", "COUNTRY"],
        "fields": [
            "pvdaily12m_60d_5bucket_pred",
            "pvweekly_event_60d_5bucket_pred",
            "pvweekly_monthquarter_60d_5bucket_pred",
            "predicted_bucket_pricevol_monthquarter_60d",
            "pvweekly_60d_5bucket_prob_1",
            "pvweekly_60d_5bucket_prob_2",
            "pvweekly_60d_5bucket_confidence_3",
            "pvdaily12m_60d_5bucket_confidence_3",
        ],
    },
    {
        "campaign_id": "USA_MULTIFACT_120D_FREE",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "multifactor_return_pred",
        "queue_type": "UNUSED_ALPHA0",
        "field_type": "MATRIX",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "SUBINDUSTRY",
        "alt_neuts": ["REVERSION_AND_MOMENTUM", "CROWDING"],
        "fields": [
            "long_term_quantile5_r60_pred",
            "long_term_quantile1_r60_pred",
            "long_term_regime2_quantile1_r120_pred",
            "long_term_quantile5_confidence_r120",
            "long_hedge2_quantile5_r120_pred",
            "long_term_seasonal_quantile1_r120_pred",
            "long_term_quantile5_confidence_r60",
            "long_hedge2_quantile5_confidence_r120",
        ],
    },
    # Retired at Audit #18 (INEFF-10/INEFF-11): USA_GLBSEASON_20D_FREE (short 20d noise), ASI_GLBSEASON_V2_FREE
    # & ASI_GLBSEASON_FREE (S3-r21 24/24 FULL proved JPN=0.14..0.63/1.00) so ASI:1 & USA:2 focus on multifactor_return_pred!
    {
        "campaign_id": "ASI_MULTIFACT_120D_FREE",
        "region": "ASI",
        "universe": "MINVOL1M",
        "dataset_id": "multifactor_return_pred",
        "queue_type": "UNUSED_ALPHA0",
        "field_type": "MATRIX",
        "max_trade": "ON",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "COUNTRY",
        "alt_neuts": ["SUBINDUSTRY", "CROWDING"],
        "fields": [
            "analyst_120d_single_quantile_pred",
            "analyst_60d_qtile5_class_pred",
            "analyst_60d_single_quantile_pred",
            "short_term_60d_qtile5_class_pred",
            "short_hedge3_60d_5quantile_pred",
            "short_term_60d_5quantile_confidence_score",
            "long_term_120d_5quantile_confidence_score",
            "short_term_regime2_60d_single_quantile_pred",
        ],
    },
    # Retired at Audit #27 (INEFF-29): EUR_M264_DL_FREE (0/64 >= 0.80, max=0.68) & EUR_OTH460_DL_FREE (1/80 >= 0.80, max=0.80).
    # Retired at Audit #18 (INEFF-10/INEFF-11): USA_OPTCHART_FREE (TO=89-105%), ASI_GLBSEASON_FREE (JPN=0.14-0.63).
    # ==================== AUDIT #11 FRESH ORTHOGONAL PURE-MATRIX NORMAL MINES (USA:2 REFILL + ASI/model25) ====================
    # Added 2026-11-26 22:58 CST: USA had only 7 NORMAL batches left; refill with blank-pyramid pure-MATRIX sets
    # (sentiment 1.5x, other 1.4x, model 1.3x) & replace Japan-dead ASI/model39 (INEFF-09) with ASI/model25!
    {
        "campaign_id": "USA_MULTISRC_NORM",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "multi_source_model",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "template_packs": ["core_50_50", "admin_ts_regime"],
        "default_neut": "SUBINDUSTRY",
        "alt_neuts": ["REVERSION_AND_MOMENTUM", "CROWDING"],
        "fields": [
            "long_term_quantile5_confidence_120d_pred",
            "long_term_regime4_quantile1_60d_pred",
            "price_volume_quantile5_confidence_5d_pred",
            "price_volume_quantile5_confidence_60d_pred",
            "event_embedding_quantile2_confidence_60d_pred",
            "long_term_seasonal_quantile1_120d_pred",
            "long_term_seasonal_quantile1_60d_pred",
        ],
    },
    {
        "campaign_id": "USA_NEWS_TRANS_NORM",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "news_sentiment_transfer",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "template_packs": ["core_50_50", "admin_ts_regime"],
        "default_neut": "SUBINDUSTRY",
        "alt_neuts": ["REVERSION_AND_MOMENTUM", "CROWDING"],
        "fields": [
            "secondary_sentiment_maximum",
            "secondary_sentiment_middle_value",
            "sentiment_score_maximum",
            "primary_sentiment_skewness_2",
            "sentiment_distribution_skewness_2",
            "primary_sentiment_total_2",
            "secondary_sentiment_skewness_2",
            "primary_sentiment_maximum",
        ],
    },
    {
        "campaign_id": "USA_AINEWS_NORM",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "ai_news_scores",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "SUBINDUSTRY",
        "alt_neuts": ["REVERSION_AND_MOMENTUM", "CROWDING"],
        "fields": [
            "negative_sentiment_peak_value_3",
            "neutral_score_average_value_4",
            "neutral_score_average_value_5",
            "neutral_score_confidence_lower_bound_3",
            "neutral_score_confidence_lower_bound_4",
            "neutral_score_confidence_lower_bound_5",
            "neutral_score_confidence_upper_bound_4",
            "negative_score_confidence_upper_bound_4",
        ],
    },
    {
        "campaign_id": "ASI_M25_VALMOM_NORM",
        "region": "ASI",
        "universe": "MINVOL1M",
        "dataset_id": "model25",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "max_trade": "ON",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "COUNTRY",
        "alt_neuts": ["SUBINDUSTRY", "REVERSION_AND_MOMENTUM"],
        "fields": [
            "industry_credit_risk_percentile",
            "industry_price_momentum_percentile",
            "long_term_momentum_percentile",
            "global_momentum_percentile",
            "ev_to_ebitda_relative_score",
            "forward_10yr_eps_cagr",
            "forward_five_year_eps_growth_rate",
            "market_implied_10yr_eps_cagr_3",
        ],
    },
    # ==================== DAY-2 AUDIT #8 PIVOT: TIER-S PURE-MATRIX INSTITUTIONAL MINES (2026-11-26 14:52) ====================
    {
        "campaign_id": "USA_M39_VALMOM_NORM",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "model39",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["CROWDING", "STATISTICAL", "SUBINDUSTRY"],
        "fields": [
            "industry_value_momentum_rank_float_2",
            "global_price_momentum_percentile_3",
            "regional_price_momentum_percentile_3",
            "long_term_price_momentum_score_3",
            "mid_term_price_momentum_score",
            "regional_price_momentum_percentile",
            "global_price_momentum_percentile",
            "long_term_price_momentum_score",
        ],
    },
    {
        "campaign_id": "USA_ANLREV_DIFFUSION_FREE",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "analyst_revision_horizons",
        "queue_type": "UNUSED_ALPHA0",
        "field_type": "MATRIX",
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["CROWDING", "STATISTICAL", "SUBINDUSTRY"],
        "fields": [
            "estimate_diffusion_quarterly_eps_30d_short",
            "mean_revisioncluster_revision_pct_quarterly_eps_long",
            "mean_revisioncluster_revision_pct_quarterly_eps_short",
            "analysts_raising_fy1_ebitda_est_30d_medium",
            "analysts_raising_fq2_eps_est_14d_medium",
            "analysts_raising_fq2_ebitda_est_14d_long",
            "analyst_recommendation_upgrades_7d_medium",
            "pct_change_from_52week_high_long_term",
        ],
    },
    {
        "campaign_id": "EUR_M110_MULTIFACTOR_NORM",
        "region": "EUR",
        "universe": "TOP2500",
        "dataset_id": "model110",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["CROWDING", "COUNTRY", "SUBINDUSTRY"],
        "fields": [
            "mdl110_alternative",
            "mdl110_price_momentum_reversal",
            "mdl110_tree",
            "mdl110_quality",
            "mdl110_value",
            "mdl110_growth",
            "mdl110_analyst_sentiment",
            "mdl110_score",
        ],
    },
    # ==================== DAY-2 AUDIT #9 MULTI-REGION SEED + MULTI-TEMPLATE + ALPHA0 EXPANSION (2026-11-26 16:30) ====================
    # Retired at Audit #27 (INEFF-29): EUR_ANLREV_FREE (0/88 >= 0.80, max=0.64) & USA_BOARDNET_FREE (2/148 >= 0.80, max=0.80).
    # Retired at Audit #18 (INEFF-10): USA_CHARTCNN_FREE (S3-r20 32/32 FULL proved 10Y Sh capped at 1.20).
    {
        "campaign_id": "GLB_M39_VALMOM_NORM",
        "region": "GLB",
        "universe": "TOP3000",
        "dataset_id": "model39",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "COUNTRY",
        "alt_neuts": ["SUBINDUSTRY", "REVERSION_AND_MOMENTUM"],
        "fields": [
            "long_term_price_momentum_score_2",
            "global_price_momentum_percentile_2",
            "regional_price_momentum_percentile_2",
            "region_value_momentum_rank",
            "industry_price_momentum_score_2",
            "mid_term_price_momentum_score_2",
            "region_value_momentum_rank_float",
            "global_value_momentum_rank_float",
        ],
    },
    {
        "campaign_id": "GLB_M110_MULTIFACTOR_NORM",
        "region": "GLB",
        "universe": "TOP3000",
        "dataset_id": "model110",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "template_packs": ["core_50_50", "nonlinear_tail_group"],
        "default_neut": "COUNTRY",
        "alt_neuts": ["SUBINDUSTRY", "REVERSION_AND_MOMENTUM"],
        "fields": [
            "mdl110_alternative",
            "mdl110_tree",
            "mdl110_price_momentum_reversal",
            "mdl110_quality",
            "mdl110_value",
            "mdl110_growth",
            "mdl110_analyst_sentiment",
            "mdl110_score",
        ],
    },
    # Retired at Audit #11 (INEFF-09): ASI/model39 fails LOW_ASI_JPN_SHARPE (0.08..0.36/1.00) across ALL neutralizations;
    # replaced above by ASI_M25_VALMOM_NORM (model25, cov=0.80..1.00, aCnt=1..2).
    {
        "campaign_id": "ASI_ANLREV_FREE",
        "region": "ASI",
        "universe": "MINVOL1M",
        "dataset_id": "analyst_revision_horizons",
        "queue_type": "UNUSED_ALPHA0",
        "field_type": "MATRIX",
        "max_trade": "ON",
        "template_packs": ["core_50_50", "admin_ts_regime"],
        "default_neut": "COUNTRY",
        "alt_neuts": ["SUBINDUSTRY", "REVERSION_AND_MOMENTUM"],
        "fields": [
            "analyst_count_decreasing_current_year_ebitda_30d_medium_3",
        ],
    },
    # Retired at Audit #27 (INEFF-29): KOR_FND93_FREE (0/72 >= 0.80, max=0.52).
    {
        "campaign_id": "EUR_M39_VALMOM_NORM",
        "region": "EUR",
        "universe": "TOP2500",
        "dataset_id": "model39",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["CROWDING", "COUNTRY", "SUBINDUSTRY"],
        "fields": [
            "mdl39_d1_price_mo_long_term_component",
            "mdl39_d1_price_mo_region_rank",
            "regional_price_momentum_percentile_2",
            "mdl39_d1_price_mo_mid_term_component",
            "industry_price_momentum_score_2",
            "mdl39_d1_price_mo_global_rank",
            "long_term_price_momentum_score_2",
            "mdl39_d1_price_mo_short_term_component",
        ],
    },
    {
        "campaign_id": "EUR_ANL39_FUND_NORM",
        "region": "EUR",
        "universe": "TOP2500",
        "dataset_id": "analyst39",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["CROWDING", "COUNTRY", "SUBINDUSTRY"],
        "fields": [
            "anl39_xlcxspemtp",
            "anl39_roxlcxspea",
            "anl39_agrosmgn2",
            "anl39_qtotd2eq2",
            "anl39_atanbvps",
            "anl39_rasv2_atotd2eq",
            "anl39_ghcspea",
            "anl39_agrosmgn",
        ],
    },
    {
        "campaign_id": "EUR_SI6_SMARTHOLD_NORM",
        "region": "EUR",
        "universe": "TOP2500",
        "dataset_id": "shortinterest6",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["CROWDING", "COUNTRY", "SUBINDUSTRY"],
        "fields": [
            "star_hold_global_owner_rank",
            "star_hold_industry_rank",
            "star_hold_region_owner_rank",
            "star_hold_global_screening_rank",
            "star_hold_region_change_rank",
            "star_hold_region_screening_rank",
            "star_hold_global_change_rank",
            "star_hold_region_rank",
        ],
    },
    # ==================== DAY-2 RETAINED ACTIVE CAMPAIGNS (WEAK SETS RETIRED AT AUDIT #8) ====================
    # Retired at Audit #8 (INEFF-05): USA/expected_move (0/64, max=0.76), EUR/model28 (0/32, max=0.66),
    # EUR/predictive_starmine (0/24, max=0.26), EUR/model27 (0/24, max=0.73).
    {
        "campaign_id": "USA_M36_SMARTRATIOS_NORM",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "model36",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["CROWDING", "STATISTICAL", "SUBINDUSTRY"],
        "fields": [
            "default_risk_country_percentile_2",
            "default_risk_sector_percentile_2",
            "default_risk_region_percentile_2",
            "credit_risk_profitability_score",
            "creditworthiness_letter_rating_numeric",
            "default_risk_industry_percentile_2",
            "credit_risk_growth_score",
            "default_risk_global_percentile_2",
        ],
    },
    {
        "campaign_id": "USA_M227_FUNDTRANS_FREE",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "model227",
        "queue_type": "UNUSED_ALPHA0",
        "field_type": "MATRIX",
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["CROWDING", "STATISTICAL", "SUBINDUSTRY"],
        "fields": [
            "total_equity_liabilities_ratio",
            "book_value_per_share_growth",
            "net_sales_revenue_growth",
            "market_capitalization_growth",
            "operating_income_growth_rate",
            "net_income_growth_rate",
            "pretax_income_growth",
            "operating_income_total_capital_ratio",
        ],
    },
    {
        "campaign_id": "USA_ANLREV_HORIZ_FREE",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "analyst_revision_horizons",
        "queue_type": "UNUSED_ALPHA0",
        "field_type": "MATRIX",
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["CROWDING", "STATISTICAL", "SUBINDUSTRY"],
        "fields": [
            "analyst_count_lowering_next_quarter_ebitda_14d_short_2",
            "analyst_count_lowering_next_quarter_ebitda_30d_short_2",
            "analyst_count_lowering_next_quarter_ebitda_7d_long_2",
            "analyst_count_lowering_next_quarter_revenue_14d_short_2",
            "analyst_count_lowering_next_year_ebitda_14d_long_2",
            "analyst_count_lowering_next_year_ebitda_30d_long",
            "analyst_count_lowering_next_year_eps_7d_short_2",
            "analyst_count_lowering_next_year_revenue_30d_short_2",
        ],
    },
    {
        "campaign_id": "EUR_M36_SMARTRATIOS_NORM",
        "region": "EUR",
        "universe": "TOP2500",
        "dataset_id": "model36",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["CROWDING", "COUNTRY", "SUBINDUSTRY"],
        "fields": [
            "creditworthiness_letter_rating_numeric_d1",
            "default_risk_region_percentile_d1_2",
            "default_risk_sector_percentile_d1_2",
            "default_risk_industry_percentile_d1_2",
            "creditworthiness_letter_rating_numeric_main",
            "default_risk_country_percentile_main",
            "default_risk_region_percentile_main",
            "default_risk_sector_percentile_main",
        ],
    },
    # ==================== TIER 1: HIGH-BASE INSTITUTIONAL HEAVYWEIGHTS ====================
    # Retired at Audit #11: EUR/model25 now LIVE in 97 OS (RR5QjWYz); new siblings collide SC=0.77..0.99.
    {
        "campaign_id": "EUR_M238_SMARTHOLDINGS_NORM",
        "region": "EUR",
        "universe": "TOP2500",
        "dataset_id": "model238",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "default_neut": "CROWDING",
        "alt_neuts": ["REVERSION_AND_MOMENTUM", "COUNTRY", "SUBINDUSTRY"],
        "fields": [
            "regional_peer_investment_concentration_rank_d1",
            "global_screening_factor_alignment_rank_d1",
            "regional_change_in_preference_rank_d1",
            "regional_institutional_preference_rank_d1",
            "global_peer_investment_concentration_rank_d1",
            "global_change_in_preference_rank_d1",
            "country_relative_investment_rank_d1",
            "regional_screening_factor_alignment_rank_d1",
        ],
    },
    {
        "campaign_id": "EUR_M77_CAPIQ_NORM",
        "region": "EUR",
        "universe": "TOP2500",
        "dataset_id": "model77",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["CROWDING", "COUNTRY", "SUBINDUSTRY"],
        "fields": [
            "mdl177_pmm_actrtn24m_2",
            "mdl177_pmm_p50_200ratio_2",
            "mdl177_pmm_indrelrtn5d_2",
            "mdl177_pmm_slope52wp_alt",
            "mdl177_dvm_past_alt",
            "mdl177_emm_fc_rev3y2_alt",
            "mdl177_emm_fc_stdevfy1epsp_alt",
            "mdl177_qvm_ev_qvaeur_alt",
        ],
    },
    {
        "campaign_id": "EUR_M77_CAPIQ_V2_NORM",
        "region": "EUR",
        "universe": "TOP2500",
        "dataset_id": "model77",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["CROWDING", "COUNTRY", "SUBINDUSTRY"],
        "fields": [
            "mdl177_qvm_balshtrank_qvaeur_alt",
            "mdl177_qvm_estrevrank_qmaeur_alt",
            "mdl177_qvm_dvm_qvaeur_alt",
            "mdl177_qvm_finstmtrank_qvaeur_alt",
            "mdl177_dvm_roe_alt",
            "mdl177_dvm_ttmgfp_alt",
            "mdl177_emm_fc_epsrm_alt",
            "mdl177_emm_chgepsp_alt",
        ],
    },
    # EUR_OTH455_N2V_NORM retired at 2-Hour Audit #4 (24 FULL, 0 hits, max=0.36).
    {
        "campaign_id": "USA_M28_CREDIT_FREE",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "model28",
        "queue_type": "UNUSED_ALPHA0",
        "field_type": "MATRIX",
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["CROWDING", "SUBINDUSTRY", "INDUSTRY"],
        "fields": [
            "default_risk_industry_percentile_v2",
            "mdl28_sm_structural2_v14_0_0_nd_credit_structural_asset_drift_pct",
            "mdl28_sm_structural2_v14_0_0_nd_credit_structural_asset_volatility_pct",
            "mdl28_sm_structural2_v14_0_0_nd_credit_structural_country_rank",
            "mdl28_sm_structural2_v14_0_0_nd_credit_structural_distance_to_default",
            "mdl28_sm_structural2_v14_0_0_nd_credit_structural_pd_pct",
            "mdl28_sm_structural2_v14_0_0_nd_credit_structural_region_rank",
            "mdl28_sm_structural2_v14_0_0_nd_credit_structural_sector_rank",
        ],
    },
    {
        "campaign_id": "USA_M31_ERQ_V2_NORM",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "model31",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["CROWDING", "SUBINDUSTRY", "INDUSTRY"],
        "fields": [
            "mdl31_ab1_ass_tvr_last_qtr",
            "mdl31_ab1_ass_tvr_prior_y",
            "mdl31_ab1_roe_pct_t4q",
            "mdl31_ab1_roe_pct_last_qtr",
            "mdl31_ab1_gm_pct_last_qtr",
            "mdl31_ab1_acc_prior_qtr",
            "mdl31_ab1_cf_chg_1_qtr",
            "mdl31_ab1_exclusions_chg_1_qtr",
        ],
    },
    {
        "campaign_id": "USA_M31_ERQ_NORM",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "model31",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["CROWDING", "SUBINDUSTRY", "INDUSTRY"],
        "fields": [
            "mdl31_ab1_erq_raw_prior_qtr",
            "mdl31_ab1_erq_re_rk_prior_qtr",
            "mdl31_ab1_erq_re_rk_prior_y",
            "mdl31_ab1_cf_prior_qtr",
            "mdl31_ab1_acc_prior_y",
            "mdl31_ab1_acc_chg_1_qtr",
            "mdl31_ab1_exclusions_prior_qtr",
            "mdl31_ab1_ass_tvr_prior_qtr",
        ],
    },
    {
        "campaign_id": "USA_M30_SMARTEST_NORM",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "model30",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["CROWDING", "SUBINDUSTRY", "INDUSTRY"],
        "fields": [
            "star_eps_surprise_prediction_fq2",
            "star_eps_surprise_prediction_fy2",
            "star_eps_surprise_prediction_fq1",
            "star_eps_smart_estimate_12m",
            "star_eps_smart_estimate_fy1",
            "star_eps_smart_estimate_fy2",
            "star_eps_smart_estimate_fq2",
            "star_eps_analyst_number_fq1",
        ],
    },
    # USA_OTH580_ETF_FREE retired at 2-Hour Audit #4 (48 FULL, 0 hits, max=0.56).
    {
        "campaign_id": "USA_PVTECH_MATRIX_NORM",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "pv_tech_indicators",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["CROWDING", "SUBINDUSTRY", "INDUSTRY"],
        "fields": [
            "price_change_index",
            "price_change_intensity",
            "price_fluctuation_index",
            "price_fluctuation_score",
            "price_movement_index",
            "price_movement_score",
            "price_reversal_index",
            "price_trend_factor",
        ],
    },
    # USA_M68_DREAM_VEC_NORM (56 FULL, max=0.82, 2Y=0.27) & USA_FWDBETA_VEC_NORM (120 FULL, max=0.99, 0>=1.25)
    # retired at 2-Hour Audit #3 in favor of pure-MATRIX USA_OTH580_ETF_FREE (Alphas=0) & USA_PVTECH_MATRIX_NORM (val=6.0).
    {
        "campaign_id": "GLB_M239_SHORT_NORM",
        "region": "GLB",
        "universe": "TOP3000",
        "dataset_id": "model239",
        "queue_type": "NORMAL",
        "field_type": "VECTOR",
        "default_neut": "COUNTRY",
        "alt_neuts": ["SUBINDUSTRY", "REVERSION_AND_MOMENTUM"],
        "fields": [
            "mdl239_combo_loanrate2",
            "mdl239_combo_tickets",
            "mdl239_combo_crossdeltaactivity",
            "mdl239_combo_deltacrossdelta",
            "mdl239_combo_utilisation_x_rate",
            "mdl239_combo_ltdelta",
            "mdl239_combo_deltarate",
            "mdl239_combo_deltaactivity",
        ],
    },
    {
        "campaign_id": "GLB_SNT26_NORM",
        "region": "GLB",
        "universe": "TOP3000",
        "dataset_id": "sentiment26",
        "queue_type": "NORMAL",
        "field_type": "VECTOR",
        "default_neut": "SUBINDUSTRY",
        "alt_neuts": ["COUNTRY", "REVERSION_AND_MOMENTUM"],
        "fields": [
            "snt26_top25pctranking_41",
            "snt26_top75pctranking_44",
            "snt26_top10pctranking_29",
            "snt26_top50pctranking_42",
            "snt26_top50pctrankingavg_37",
            "snt26_topranking_33",
            "snt26_avgranking_40",
        ],
    },
    {
        "campaign_id": "GLB_ANL15_2TO3",
        "region": "GLB",
        "universe": "TOP3000",
        "dataset_id": "analyst15",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["INDUSTRY", "COUNTRY"],
        "fields": [
            "anl15_gr_cal_fy1_3m_chg",
            "anl15_gr_18_m_3m_chg",
            "anl15_gr_cal_fy2_3m_chg",
            "anl15_gr_cal_fy1_mean",
        ],
    },
    {
        "campaign_id": "ASI_PRICEDL_DUAL_LOWTO",
        "region": "ASI",
        "universe": "MINVOL1M",
        "dataset_id": "price_signal_dl",
        "queue_type": "NORMAL",
        "field_type": "CUSTOM_EXPRS",
        "max_trade": "ON",
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["SUBINDUSTRY", "COUNTRY"],
        "custom_base_exprs": [
            ("asi_nv2_m22", "ts_mean(ts_backfill(normalized_volume_indicator_2, 21), 22)"),
            ("asi_nv0_m22", "ts_mean(ts_backfill(normalized_volume_indicator_0, 21), 22)"),
            ("asi_nv1_m22", "ts_mean(ts_backfill(normalized_volume_indicator_1, 21), 22)"),
            ("asi_rt4_m22", "ts_mean(ts_backfill(raw_trend_indicator_4, 21), 22)"),
            (
                "asi_dual_nv2_rt4",
                "min(rank(ts_decay_linear(ts_backfill(normalized_volume_indicator_2, 21), 10)), rank(ts_decay_linear(ts_backfill(raw_trend_indicator_4, 21), 10)))",
            ),
            (
                "asi_dual_nv2_nt5",
                "min(rank(ts_decay_linear(ts_backfill(normalized_volume_indicator_2, 21), 10)), rank(ts_decay_linear(ts_backfill(normalized_trend_indicator_5, 21), 10)))",
            ),
            (
                "asi_dual_nv0_nt3",
                "min(rank(ts_decay_linear(ts_backfill(normalized_volume_indicator_0, 21), 10)), rank(ts_decay_linear(ts_backfill(normalized_trend_indicator_3, 21), 10)))",
            ),
        ],
    },
    {
        "campaign_id": "USA_PRICEDL_TREND_VOL_NORM",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "price_signal_dl",
        "queue_type": "NORMAL",
        "field_type": "CUSTOM_EXPRS",
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["CROWDING", "MARKET"],
        "custom_base_exprs": [
            ("usa_v6_raw", "ts_backfill(raw_volume_indicator_6, 21)"),
            ("usa_rt6_raw", "ts_backfill(raw_trend_indicator_6, 21)"),
            ("usa_rt1_raw", "ts_backfill(raw_trend_indicator_1, 21)"),
            ("usa_rt4_raw", "ts_backfill(raw_trend_indicator_4, 21)"),
            (
                "usa_dual_v6_t6",
                "min(rank(ts_decay_linear(ts_backfill(raw_volume_indicator_6, 21), 10)), rank(ts_decay_linear(ts_backfill(raw_trend_indicator_6, 21), 10)))",
            ),
            (
                "usa_dual_v6_t4",
                "min(rank(ts_decay_linear(ts_backfill(raw_volume_indicator_6, 21), 10)), rank(ts_decay_linear(ts_backfill(raw_trend_indicator_4, 21), 10)))",
            ),
            (
                "usa_dual_v6_t1",
                "min(rank(ts_decay_linear(ts_backfill(raw_volume_indicator_6, 21), 10)), rank(ts_decay_linear(ts_backfill(raw_trend_indicator_1, 21), 10)))",
            ),
            (
                "usa_dual_nv2_t6",
                "min(rank(ts_decay_linear(ts_backfill(normalized_volume_indicator_2, 21), 10)), rank(ts_decay_linear(ts_backfill(raw_trend_indicator_6, 21), 10)))",
            ),
        ],
    },
    # EUR_PRICEDL_NORM retired at 2-Hour Audit #1 (148 FULL completed, 0 >= 1.25, max=1.22, max_fit=0.36).
    # Replaced by EUR_M238_SMARTHOLDINGS_NORM (aCnt=0..3, cov=96.27%) + S3_EUR_M25_PC_CRUSH.
    {
        "campaign_id": "ASI_BEHAV_RA",
        "region": "ASI",
        "universe": "MINVOL1M",
        "dataset_id": "behavioral_signals",
        "queue_type": "NORMAL",
        "field_type": "VECTOR",
        "max_trade": "ON",
        "default_neut": "COUNTRY",
        "alt_neuts": ["SUBINDUSTRY", "REVERSION_AND_MOMENTUM"],
        "fields": [
            "extreme_daily_return_indicator",
            "salience_weighted_return_score",
            "price_path_curvature_measure",
            "visual_price_path_shape_score",
            "chronological_return_sequence_correlation",
            "consecutive_return_streak_length",
        ],
    },
    # ==================== TIER 2: HIGH-MULTIPLIER / PROVEN SEED MARKETS ====================
    {
        "campaign_id": "DEU_FND6_RATIOS",
        "region": "DEU",
        "universe": "TOP500",
        "dataset_id": "fundamental6",
        "queue_type": "NORMAL",
        "field_type": "CUSTOM_EXPRS",
        "default_neut": "SUBINDUSTRY",
        "alt_neuts": ["INDUSTRY", "REVERSION_AND_MOMENTUM"],
        "custom_base_exprs": [
            ("fnd6_roa", "divide(ts_backfill(fnd6_ewq_ibmiiq, 126), abs(ts_backfill(fnd6_cptnewq_atq, 126)))"),
            ("fnd6_roe", "divide(ts_backfill(fnd6_ewq_ibmiiq, 126), abs(ts_backfill(fnd6_ewq_teqq, 126)))"),
            ("fnd6_cash_at", "divide(ts_backfill(fnd6_newq_cheq, 126), abs(ts_backfill(fnd6_cptnewq_atq, 126)))"),
            ("fnd6_gp_at", "divide(ts_backfill(fnd6_gpsa, 126), abs(ts_backfill(fnd6_cptnewq_atq, 126)))"),
            ("fnd6_cf_at", "divide(ts_backfill(fnd6_chechy, 126), abs(ts_backfill(fnd6_cptnewq_atq, 126)))"),
            ("fnd6_rev_at", "divide(ts_backfill(fnd6_revty, 126), abs(ts_backfill(fnd6_cptnewq_atq, 126)))"),
            ("fnd6_lev", "divide(ts_backfill(fnd6_ewq_lltq, 126), abs(ts_backfill(fnd6_cptnewq_atq, 126)))"),
            ("fnd6_intan", "divide(ts_backfill(fnd6_ewq_intanq, 126), abs(ts_backfill(fnd6_cptnewq_atq, 126)))"),
            (
                "fnd6_dual_roa_gp",
                "min(rank(divide(ts_backfill(fnd6_ewq_ibmiiq, 126), abs(ts_backfill(fnd6_cptnewq_atq, 126)))), rank(divide(ts_backfill(fnd6_gpsa, 126), abs(ts_backfill(fnd6_cptnewq_atq, 126)))))",
            ),
            (
                "fnd6_dual_roa_cf",
                "min(rank(divide(ts_backfill(fnd6_ewq_ibmiiq, 126), abs(ts_backfill(fnd6_cptnewq_atq, 126)))), rank(divide(ts_backfill(fnd6_chechy, 126), abs(ts_backfill(fnd6_cptnewq_atq, 126)))))",
            ),
        ],
    },
    {
        "campaign_id": "HKG_NEWSDL_FREE",
        "region": "HKG",
        "universe": "TOP800",
        "dataset_id": "news_sentiment_dl",
        "queue_type": "UNUSED_ALPHA0",
        "field_type": "VECTOR",
        "max_trade": "ON",
        "default_neut": "REVERSION_AND_MOMENTUM",
        "alt_neuts": ["INDUSTRY", "SUBINDUSTRY"],
        "fields": [
            "min_positive_word_sentiment_inferess",
            "positive_word_sentiment_entropy_inferess",
            "positive_word_sentiment_stddev_inferess",
            "text_complexity_score_inferess",
            "sentence_count_inferess",
            "avg_words_per_sentence_inferess",
        ],
    },
    {
        "campaign_id": "KOR_FORUM_NORM",
        "region": "KOR",
        "universe": "TOP600",
        "dataset_id": "equity_forum_data",
        "queue_type": "NORMAL",
        "field_type": "VECTOR",
        "max_trade": "ON",
        "default_neut": "INDUSTRY",
        "alt_neuts": ["REVERSION_AND_MOMENTUM", "SUBINDUSTRY"],
        "fields": [
            "distinct_user_count_per_platform",
            "total_distinct_participants_count",
            "aggregate_comment_volume",
            "aggregate_buy_opinion_score",
            "aggregate_sell_opinion_score",
        ],
    },
]


# Reserve fields were verified on BRAIN and checked against the Guangzhou ledger on 2026-11-28.
NORMAL_RESERVE_CAMPAIGNS: list[dict[str, Any]] = [
    {
        "campaign_id": "USA_M31_ACCOUNTING_RESERVE_NORM",
        "region": "USA",
        "universe": "TOP3000",
        "dataset_id": "model31",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "default_neut": "SUBINDUSTRY",
        "alt_neuts": ["INDUSTRY"],
        "template_packs": ["core_50_50", "admin_ts_regime"],
        "fields": [
            "auditor_switch_indicator_prev_year",
            "exclusion_factor_score_change_1q",
            "exclusion_factor_score_previous_quarter",
            "mdl31_ab1_acc_chg_1_day",
            "mdl31_ab1_cf_chg_1_fy",
            "mdl31_ab1_bv_share_prior_qtr",
            "mdl31_ab1_dse_prior_qtr",
            "mdl31_ab1_dps_last_y",
        ],
    },
    {
        "campaign_id": "ASI_MF_ALT_RESERVE_NORM",
        "region": "ASI",
        "universe": "MINVOL1M",
        "dataset_id": "multifactor_return_pred",
        "queue_type": "NORMAL",
        "field_type": "MATRIX",
        "max_trade": "ON",
        "default_neut": "SUBINDUSTRY",
        "alt_neuts": ["COUNTRY"],
        "template_packs": ["core_50_50", "admin_ts_regime"],
        "fields": [
            "alt2_short_term_hedge_signal_20d_q1",
            "alt2_short_term_hedge_signal_20d_q5",
            "alt2_short_term_hedge_signal_60d_q1",
            "alt2_short_term_hedge_signal_60d_q5",
            "alt3_short_term_hedge_signal_20d_q1",
            "alt_fundamental_pred_120d_q5",
            "alt_fundamental_pred_60d_q1",
            "alt_fundamental_pred_60d_q5",
        ],
    },
]


# 8 clean 5:5 Stage-1/Stage-2 RA templates (4 ADMIN_ORIGINAL : 4 TOP100_2026Q4).
# v4: 4 pure symmetric (+/-) pairs covering:
#   1) 1-op zero-smoothing industry zscore (Guangzhou historical Sh=3.26/Fit=2.77 champion!)
#   2) 22d smoothed subindustry zscore (captures fundamental ROA +1.05/59.8bp & low-TO options!)
#   3) 10d decay subindustry rank (captures USA +1.10/2Y 1.85 & ASI +1.13/2Y 1.40!)
#   4) 66d ts_zscore subindustry rank (captures momentum/change signals!)
# Strictly ZERO add/multiply/trade_when, ZERO decay > 252, ZERO lambda_max > 1.
TEMPLATE_SET_VER = "v4"
STAGE12_TEMPLATES_8: list[dict[str, str]] = [
    {"id": "RA-ADM-01-sub-gz-m22-pos", "side": "ADMIN_ORIGINAL", "author": "WL13229", "fmt": "group_zscore(ts_mean({x}, 22), subindustry)"},
    {"id": "RA-ADM-02-rev-sub-gz-m22", "side": "ADMIN_ORIGINAL", "author": "WL13229", "fmt": "reverse(group_zscore(ts_mean({x}, 22), subindustry))"},
    {"id": "RA-ADM-03-sub-grank-dec10-pos", "side": "ADMIN_ORIGINAL", "author": "WL13229", "fmt": "group_rank(ts_decay_linear({x}, 10), subindustry)"},
    {"id": "RA-ADM-04-rev-sub-grank-dec10", "side": "ADMIN_ORIGINAL", "author": "WL13229", "fmt": "reverse(group_rank(ts_decay_linear({x}, 10), subindustry))"},
    {"id": "RA-TOP-01-sub-grank-z66-pos", "side": "TOP100_2026Q4", "author": "SZ83096", "fmt": "group_rank(ts_zscore(ts_mean({x}, 5), 66), subindustry)"},
    {"id": "RA-TOP-02-rev-sub-grank-z66", "side": "TOP100_2026Q4", "author": "SZ83096", "fmt": "reverse(group_rank(ts_zscore(ts_mean({x}, 5), 66), subindustry))"},
    {"id": "RA-TOP-03-ind-gz-raw-pos", "side": "TOP100_2026Q4", "author": "LD22811", "fmt": "group_zscore({x}, industry)"},
    {"id": "RA-TOP-04-rev-ind-gz-raw", "side": "TOP100_2026Q4", "author": "LD22811", "fmt": "reverse(group_zscore({x}, industry))"},
]

# Extra clean (non-overfit) Admin Original templates from WL13229 & KH94146 posts for continuous validation & 5:5 -> 8:2 transition
ADMIN_WL13229_KH94146_CANDIDATE_TEMPLATES: list[dict[str, str]] = [
    {"id": "RA-ADM-05-sub-gneut-avdiff66-pos", "side": "ADMIN_ORIGINAL", "author": "WL13229", "fmt": "group_neutralize(ts_av_diff({x}, 66), subindustry)"},
    {"id": "RA-ADM-06-rev-sub-gneut-avdiff66", "side": "ADMIN_ORIGINAL", "author": "WL13229", "fmt": "reverse(group_neutralize(ts_av_diff({x}, 66), subindustry))"},
    {"id": "RA-ADM-07-sub-grank-tsrank252-pos", "side": "ADMIN_ORIGINAL", "author": "KH94146", "fmt": "group_rank(ts_rank({x}, 252), subindustry)"},
    {"id": "RA-ADM-08-rev-sub-grank-tsrank252", "side": "ADMIN_ORIGINAL", "author": "KH94146", "fmt": "reverse(group_rank(ts_rank({x}, 252), subindustry))"},
]

# Diverse Stage-1/2 Template Packs (strict 4:4 Admin:Top100, 100% Decision #3 & Gold-81 compliant)
# Enables pairing different curated seed factors with distinct template families (ts-regime vs nonlinear-tail-group).
DIVERSE_STAGE12_TEMPLATE_PACKS: dict[str, list[dict[str, str]]] = {
    "admin_ts_regime": [
        {"id": "RA-TSR-01-sub-grank-avdiff66-pos", "side": "ADMIN_ORIGINAL", "author": "WL13229", "fmt": "group_rank(ts_av_diff({x}, 66), subindustry)"},
        {"id": "RA-TSR-02-rev-sub-grank-avdiff66", "side": "ADMIN_ORIGINAL", "author": "WL13229", "fmt": "reverse(group_rank(ts_av_diff({x}, 66), subindustry))"},
        {"id": "RA-TSR-03-sub-grank-tsrank252-pos", "side": "ADMIN_ORIGINAL", "author": "KH94146", "fmt": "group_rank(ts_rank({x}, 252), subindustry)"},
        {"id": "RA-TSR-04-rev-sub-grank-tsrank252", "side": "ADMIN_ORIGINAL", "author": "KH94146", "fmt": "reverse(group_rank(ts_rank({x}, 252), subindustry))"},
        {"id": "RA-TSR-05-sub-gz-delta22-pos", "side": "TOP100_2026Q4", "author": "ZS59763", "fmt": "group_zscore(ts_delta({x}, 22), subindustry)"},
        {"id": "RA-TSR-06-rev-sub-gz-delta22", "side": "TOP100_2026Q4", "author": "ZS59763", "fmt": "reverse(group_zscore(ts_delta({x}, 22), subindustry))"},
        {"id": "RA-TSR-07-ind-grank-z120-pos", "side": "TOP100_2026Q4", "author": "LD22811", "fmt": "group_rank(ts_zscore({x}, 120), industry)"},
        {"id": "RA-TSR-08-rev-ind-grank-z120", "side": "TOP100_2026Q4", "author": "LD22811", "fmt": "reverse(group_rank(ts_zscore({x}, 120), industry))"},
    ],
    "nonlinear_tail_group": [
        {"id": "RA-NLG-01-tail25-d22-sub-pos", "side": "ADMIN_ORIGINAL", "author": "WL13229", "fmt": "tail(group_rank(ts_decay_linear({x}, 22), subindustry), lower=0.25, upper=0.75, newval=0.5)"},
        {"id": "RA-NLG-02-rev-tail25-d22-sub", "side": "ADMIN_ORIGINAL", "author": "WL13229", "fmt": "reverse(tail(group_rank(ts_decay_linear({x}, 22), subindustry), lower=0.25, upper=0.75, newval=0.5))"},
        {"id": "RA-NLG-03-gneut-dec10-sub-pos", "side": "ADMIN_ORIGINAL", "author": "KH94146", "fmt": "group_neutralize(ts_decay_linear({x}, 10), subindustry)"},
        {"id": "RA-NLG-04-rev-gneut-dec10-sub", "side": "ADMIN_ORIGINAL", "author": "KH94146", "fmt": "reverse(group_neutralize(ts_decay_linear({x}, 10), subindustry))"},
        {"id": "RA-NLG-05-sp15-ind-gz-pos", "side": "TOP100_2026Q4", "author": "SZ83096", "fmt": "signed_power(group_zscore({x}, industry), 1.5)"},
        {"id": "RA-NLG-06-rev-sp15-ind-gz", "side": "TOP100_2026Q4", "author": "SZ83096", "fmt": "reverse(signed_power(group_zscore({x}, industry), 1.5))"},
        {"id": "RA-NLG-07-sec-grank-m22-pos", "side": "TOP100_2026Q4", "author": "SZ83096", "fmt": "group_rank(ts_mean({x}, 22), sector)"},
        {"id": "RA-NLG-08-rev-sec-grank-m22", "side": "TOP100_2026Q4", "author": "SZ83096", "fmt": "reverse(group_rank(ts_mean({x}, 22), sector))"},
    ],
}


def select_stage12_templates(template_ratio: str = "5:5", *, template_pack: str = "core_50_50") -> list[dict[str, str]]:
    """Return 8 Stage-1/2 templates for the requested pack & ratio ('5:5' or '8:2')."""
    pack_key = str(template_pack or "core_50_50").strip()
    if pack_key in DIVERSE_STAGE12_TEMPLATE_PACKS:
        return list(DIVERSE_STAGE12_TEMPLATE_PACKS[pack_key])
    ratio = str(template_ratio or "5:5").strip()
    if ratio == "8:2":
        return STAGE12_TEMPLATES_8[:4] + ADMIN_WL13229_KH94146_CANDIDATE_TEMPLATES[:2] + STAGE12_TEMPLATES_8[4:6]
    return list(STAGE12_TEMPLATES_8)


def resolve_quota_queue_policy(
    day_done: int,
    *,
    normal_done: Optional[int] = None,
    alpha0_switch_threshold: int = 4500,
    daily_target: int = 4500,
    api_remaining: Optional[int] = None,
    has_pending_normal: bool = True,
    has_pending_alpha0: bool = True,
    api_remaining_floor: int = 80,
    allow_alpha0_below_floor: bool = False,
) -> tuple[str, str]:
    """Strictly sequential daily quota policy (NO concurrent mixing of normal & exempt Alphas=0):

    - Phase 1 (`normal_done < alpha0_switch_threshold`, default < 4500):
      Run ONLY `NORMAL` queue (`NORMAL_ONLY`). Do NOT run `UNUSED_ALPHA0` concurrently!
    - Phase 2 (`normal_done >= alpha0_switch_threshold`, or `api_remaining <= api_remaining_floor`
      when `allow_alpha0_below_floor=True`):
      Switch cleanly to `ALPHA0_EXEMPT_ONLY` to run `UNUSED_ALPHA0` exempt Stage 1-2 fields
      (valid until 2026-12-06, 0 quota deduction).
    - When `api_remaining <= api_remaining_floor` (without Alpha0 switch) or queues exhausted: `SLEEP_CAP_REACHED`.
    """
    if api_remaining is not None and int(api_remaining) <= int(api_remaining_floor):
        if allow_alpha0_below_floor and has_pending_alpha0:
            return "ALPHA0_EXEMPT_ONLY", f"api_rem={api_remaining}<={api_remaining_floor} -> Phase-2 ALPHA0_EXEMPT_ONLY (5000满额切免费豁免)"
        return "SLEEP_CAP_REACHED", f"api_rem={api_remaining}<={api_remaining_floor}"
    eff_norm = int(day_done if normal_done is None else normal_done)
    if int(alpha0_switch_threshold) > 0 and eff_norm < int(alpha0_switch_threshold):
        if has_pending_normal:
            return "NORMAL_ONLY", f"normal={eff_norm}<{alpha0_switch_threshold} -> Phase-1 NORMAL_ONLY (先跑满{alpha0_switch_threshold}常规额度再跑豁免)"
        return "SLEEP_CAP_REACHED", f"normal queue exhausted at {eff_norm}<{alpha0_switch_threshold} (awaiting new normal specs; no early Alpha0 fallback)"
    if has_pending_alpha0:
        return "ALPHA0_EXEMPT_ONLY", f"normal={eff_norm}>={alpha0_switch_threshold} -> Phase-2 ALPHA0_EXEMPT_ONLY"
    if eff_norm < int(daily_target) and has_pending_normal:
        return "NORMAL_ONLY", f"no pending Alphas=0; normal={eff_norm}<{daily_target}"
    return "SLEEP_CAP_REACHED", f"normal={eff_norm}/{daily_target} and no pending Alphas=0"


def should_shelve_stalled_seed(
    opt_rounds_completed: int,
    improved_in_recent_rounds: bool,
    *,
    max_opt_rounds: int = 3,
) -> tuple[bool, str]:
    """Stop optimizing after 2-3 rounds without effective improvement; tag for future new methods."""
    if int(opt_rounds_completed) >= int(max_opt_rounds) and not improved_in_recent_rounds:
        return True, "STALLED_DORMANT_AFTER_3_ROUNDS"
    return False, "ACTIVE_ELIGIBLE"


def _wrap_field(field_id: str, field_type: str, backfill_days: int = 21) -> str:
    if field_type == "VECTOR":
        return f"ts_backfill(vec_avg({field_id}), {backfill_days})"
    return f"ts_backfill({field_id}, {backfill_days})"


def build_ra_campaign_specs(
    *,
    campaigns: Optional[list[dict[str, Any]]] = None,
    include_dual_branch: bool = True,
    include_alt_neut: bool = True,
    template_ratio: str = "5:5",
) -> list[dict[str, Any]]:
    """Build deterministic, 5:5 (or 8:2) balanced, Decision-#3 compliant D1 RA specs (8 tasks per batch)."""
    camp_list = campaigns or CURATED_RA_D1_CAMPAIGNS
    templates_8 = select_stage12_templates(template_ratio)
    specs: list[dict[str, Any]] = []

    for camp in camp_list:
        cid = camp["campaign_id"]
        reg = camp["region"]
        uni = camp["universe"]
        ds = camp["dataset_id"]
        qtype = camp["queue_type"]
        ftype = camp["field_type"]
        max_trade = camp.get("max_trade", "OFF")
        neuts = [camp["default_neut"]] + (camp.get("alt_neuts") or [] if include_alt_neut else [])

        if ftype == "CUSTOM_EXPRS":
            base_list = camp.get("custom_base_exprs") or []
            for neut in neuts:
                for c_idx, (name, base_expr) in enumerate(base_list):
                    items = [
                        {
                            "expression": t["fmt"].format(x=base_expr),
                            "template_id": f"{t['id']}_{neut}",
                            "source_side": t["side"],
                            "author_id": t["author"],
                            "dataset_id": ds,
                            "primary_field_id": name,
                        }
                        for t in templates_8
                    ]
                    specs.append({
                        "batch_id": f"RA-{TEMPLATE_SET_VER}-{cid}-{c_idx:02d}-{name}-{neut}",
                        "campaign_id": cid,
                        "hypothesis_id": f"HYP-{cid}",
                        "queue_type": qtype,
                        "source_side": "MIXED_4_4",
                        "region": reg,
                        "universe": uni,
                        "dataset_id": ds,
                        "settings": {
                            "region": reg, "universe": uni, "delay": 1,
                            "neutralization": neut, "decay": 0, "truncation": 0.04,
                            "pasteurization": "ON", "unitHandling": "VERIFY", "nanHandling": "ON",
                            "maxTrade": max_trade, "visualization": False,
                        },
                        "items": items,
                    })
            continue

        fields = camp.get("fields") or []
        pack_names = list(camp.get("template_packs") or ["core_50_50"])
        for pack_name in pack_names:
            pack_templates = select_stage12_templates(template_ratio, template_pack=pack_name)
            pack_prefix = "" if pack_name == "core_50_50" else f"{pack_name[:6]}-"
            for neut in neuts:
                for f_idx, fid in enumerate(fields):
                    wrapped = _wrap_field(fid, ftype)
                    items = [
                        {
                            "expression": t["fmt"].format(x=wrapped),
                            "template_id": f"{t['id']}_{neut}",
                            "source_side": t["side"],
                            "author_id": t["author"],
                            "dataset_id": ds,
                            "primary_field_id": fid,
                        }
                        for t in pack_templates
                    ]
                    specs.append({
                        "batch_id": f"RA-{TEMPLATE_SET_VER}-{cid}-{pack_prefix}{f_idx:02d}-{fid[-16:]}-{neut}",
                        "campaign_id": cid,
                        "hypothesis_id": f"HYP-{cid}",
                        "queue_type": qtype,
                        "source_side": "MIXED_4_4",
                        "region": reg,
                        "universe": uni,
                        "dataset_id": ds,
                        "settings": {
                            "region": reg, "universe": uni, "delay": 1,
                            "neutralization": neut, "decay": 0, "truncation": 0.04,
                            "pasteurization": "ON", "unitHandling": "VERIFY", "nanHandling": "ON",
                            "maxTrade": max_trade, "visualization": False,
                        },
                        "items": items,
                    })

                # Decision #3 canonical dual-branch pairs (same dataset -> keeps ATOM!)
                if pack_name == "core_50_50" and include_dual_branch and len(fields) >= 2:
                    pair_items = []
                    for f1, f2 in list(itertools.combinations(fields[:8], 2))[:8]:
                        w1 = _wrap_field(f1, ftype)
                        w2 = _wrap_field(f2, ftype)
                        expr_a = f"ts_decay_linear({w1}, 10)"
                        expr_b = f"ts_decay_linear({w2}, 10)"
                        pair_items.append({
                            "expression": f"group_rank(min(rank({expr_a}), rank({expr_b})), subindustry)",
                            "template_id": f"RA-DUAL-GRANK-MIN-{neut}",
                            "source_side": "ADMIN_ORIGINAL",
                            "author_id": "WL13229",
                            "dataset_id": ds,
                            "primary_field_id": f1,
                        })
                        pair_items.append({
                            "expression": f"reverse(group_rank(min(rank({expr_a}), rank({expr_b})), subindustry))",
                            "template_id": f"RA-DUAL-REV-GRANK-MIN-{neut}",
                            "source_side": "TOP100_2026Q4",
                            "author_id": "SZ83096",
                            "dataset_id": ds,
                            "primary_field_id": f1,
                        })
                    for chunk_i in range(0, len(pair_items), 8):
                        sub = pair_items[chunk_i : chunk_i + 8]
                        if len(sub) >= 2:
                            specs.append({
                                "batch_id": f"RA-{TEMPLATE_SET_VER}-{cid}-DUAL-{neut}-{chunk_i//8:02d}",
                                "campaign_id": cid,
                                "hypothesis_id": f"HYP-{cid}-DUAL",
                                "queue_type": qtype,
                                "source_side": "MIXED_4_4",
                                "region": reg,
                                "universe": uni,
                                "dataset_id": ds,
                                "settings": {
                                    "region": reg, "universe": uni, "delay": 1,
                                    "neutralization": neut, "decay": 0, "truncation": 0.04,
                                    "pasteurization": "ON", "unitHandling": "VERIFY", "nanHandling": "ON",
                                    "maxTrade": max_trade, "visualization": False,
                                },
                                "items": sub,
                            })

    return specs


def build_normal_reserve_specs(regions: list[str], template_ratio: str) -> list[dict[str, Any]]:
    campaigns = [campaign for campaign in NORMAL_RESERVE_CAMPAIGNS if campaign["region"] in regions]
    if not campaigns:
        return []
    specs = build_ra_campaign_specs(
        campaigns=campaigns, include_dual_branch=False, template_ratio=template_ratio,
    )
    for spec in specs:
        spec["stage12_mode"] = "QUICK"
    return specs


def interleave_specs_by_campaign_waves(
    specs: list[dict[str, Any]],
    *,
    max_slots: int = 4,
    waves_per_turn: int = 1,
) -> list[dict[str, Any]]:
    """Round-robin interleave specs by Region -> Campaign in wave-sized slices."""
    if waves_per_turn <= 0:
        return list(specs)

    by_reg_camps: dict[str, deque[deque[dict[str, Any]]]] = {}
    camp_map: dict[tuple[str, str], deque[dict[str, Any]]] = {}
    reg_order: list[str] = []

    for s in specs:
        reg = str(s["region"]).upper()
        cid = str(s.get("campaign_id") or f"{reg}_{s['dataset_id']}")
        if reg not in by_reg_camps:
            by_reg_camps[reg] = deque()
            reg_order.append(reg)
        key = (reg, cid)
        if key not in camp_map:
            q: deque[dict[str, Any]] = deque()
            camp_map[key] = q
            by_reg_camps[reg].append(q)
        camp_map[key].append(s)

    out: list[dict[str, Any]] = []
    active_regs = deque(reg_order)
    while active_regs:
        reg = active_regs.popleft()
        camp_queues = by_reg_camps[reg]
        while camp_queues and not camp_queues[0]:
            camp_queues.popleft()
        if not camp_queues:
            continue
        q = camp_queues.popleft()
        weight = 2 if reg == "GLB" else 1
        slice_len = max(1, max_slots // weight) * waves_per_turn
        for _ in range(slice_len):
            if q:
                out.append(q.popleft())
        if q:
            camp_queues.append(q)
        if camp_queues:
            active_regs.append(reg)
    return out


def should_early_stop_dataset(
    ledger: LedgerStore,
    *,
    region: str,
    universe: str,
    dataset_id: str,
    min_completed: int = 48,
    min_pos_sharpe: float = 0.80,
    min_hit_rate: float = 0.02,
    strong_pos_sharpe: float = 1.25,
) -> tuple[bool, dict[str, Any]]:
    """Check positive-Sharpe performance in the exact region, universe, and dataset.

    Strictly checks positive Sharpe (not ABS(sharpe)) because high short-borrow-cost regions like CHN
    produce negative Sharpe (-1.5..-2.5) on BOTH +x and -x for zero-alpha noise signals!
    """
    row = ledger._conn.execute(
        """
        SELECT
            COUNT(*) AS completed,
            SUM(CASE WHEN COALESCE(sharpe, -999.0) >= ? THEN 1 ELSE 0 END) AS pos_hits_08,
            SUM(CASE WHEN COALESCE(sharpe, -999.0) >= ? THEN 1 ELSE 0 END) AS pos_hits_strong,
            MAX(sharpe) AS max_pos_sh
        FROM sim_tasks
        WHERE region = ? AND universe = ? AND delay = 1 AND dataset_id = ?
            AND status IN ('COMPLETED_FULL', 'COMPLETED_QUICK')
        """,
        (min_pos_sharpe, strong_pos_sharpe, region.upper(), universe.upper(), dataset_id),
    ).fetchone()
    completed = int(row["completed"] or 0)
    pos_hits_08 = int(row["pos_hits_08"] or 0)
    pos_hits_strong = int(row["pos_hits_strong"] or 0)
    max_pos_sh = round(float(row["max_pos_sh"]), 3) if row["max_pos_sh"] is not None else None
    hit_rate = (pos_hits_08 / completed) if completed > 0 else 0.0
    stats = {
        "completed": completed,
        "hits_08": pos_hits_08,
        "hits_strong": pos_hits_strong,
        "max_pos_sh": max_pos_sh,
        "hit_rate": round(hit_rate, 4),
    }
    if min_completed > 0 and completed >= min_completed and pos_hits_strong == 0 and hit_rate < min_hit_rate:
        return True, stats
    return False, stats


def export_funnel_snapshot(
    ledger: LedgerStore,
    region: str,
    *,
    pruning_config: PruningConfig = PruningConfig(),
) -> Path:
    """Persist non-destructive per-region tiered funnel snapshot + pruned Stage-2/3 seed queue."""
    from wq_research_v2.config_loader import DATA_DIR

    reg = region.upper()
    rows = [
        dict(r)
        for r in ledger._conn.execute(
            """
            SELECT task_id, batch_id, region, dataset_id, primary_field_id, template_id, source_side,
                   alpha_id, expression, sharpe, fitness, turnover, margin, returns, sharpe_2y, status
            FROM sim_tasks
            WHERE region=? AND status IN ('COMPLETED_FULL','COMPLETED_QUICK')
            ORDER BY sharpe DESC
            """,
            (reg,),
        ).fetchall()
    ]
    pools: dict[str, list[dict[str, Any]]] = {
        "POOL_S_SH158_FIT1": [],
        "POOL_A_NEAR_SH125": [],
        "POOL_B_SEED_SH080": [],
        "POOL_FLIP_SH_LT_NEG120": [],
    }
    for r in rows:
        sh = r.get("sharpe")
        fit = r.get("fitness")
        if sh is None:
            continue
        if sh > 1.58 and (fit or 0) > 1.0:
            pools["POOL_S_SH158_FIT1"].append(r)
        elif sh >= 1.25:
            pools["POOL_A_NEAR_SH125"].append(r)
        elif sh > 0.80:
            pools["POOL_B_SEED_SH080"].append(r)
        elif sh < -1.20:
            pools["POOL_FLIP_SH_LT_NEG120"].append(r)

    pruned_s, dropped_s = prune_similar_seeds(pools["POOL_S_SH158_FIT1"], config=pruning_config)
    pruned_a, dropped_a = prune_similar_seeds(pools["POOL_A_NEAR_SH125"], config=pruning_config)
    pruned_b, dropped_b = prune_similar_seeds(pools["POOL_B_SEED_SH080"], config=pruning_config)

    out_path = DATA_DIR / "exports" / f"{reg.lower()}_ra_funnel_latest.json"
    out_path.parent.mkdir(parents=True, exist_ok=True)
    summary = {
        "region": reg,
        "delay": 1,
        "total_completed": len(rows),
        "counts": {k: len(v) for k, v in pools.items()},
        "pruning_config": {
            "jaccard_max": pruning_config.jaccard_max,
            "max_per_field": pruning_config.max_per_field,
            "max_per_dataset": pruning_config.max_per_dataset,
        },
        "pruned_counts": {
            "POOL_S_PRUNED": len(pruned_s),
            "POOL_A_PRUNED": len(pruned_a),
            "POOL_B_PRUNED": len(pruned_b),
            "total_similar_pruned": len(dropped_s) + len(dropped_a) + len(dropped_b),
        },
        "top_pool_s": pruned_s[:50],
        "top_pool_a": pruned_a[:50],
        "top_pool_b": pruned_b[:50],
        "top_pool_flip": pools["POOL_FLIP_SH_LT_NEG120"][:50],
    }
    out_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    try:
        audit_rep = build_batch_audit_report(ledger.db_path)
        (DATA_DIR / "exports" / "batch_audit_latest.json").write_text(
            json.dumps(audit_rep, indent=2, ensure_ascii=False), encoding="utf-8"
        )
        (DATA_DIR / "exports" / "batch_audit_latest.md").write_text(
            render_batch_audit_markdown(audit_rep), encoding="utf-8"
        )
    except Exception:
        pass
    return out_path


def parse_region_caps(spec_str: Optional[str]) -> dict[str, int]:
    """Parse CLI `--region-caps EUR:1,USA:3` into `{region: max_slots}`, hard-clamped to GLB<=3 and other<=4."""
    caps: dict[str, int] = {}
    if not spec_str:
        return caps
    for part in str(spec_str).split(","):
        part = part.strip()
        if ":" not in part:
            continue
        reg, val = part.split(":", 1)
        reg_u = reg.strip().upper()
        try:
            n = int(val.strip())
        except ValueError:
            continue
        if reg_u and n > 0:
            caps[reg_u] = min(n, max_threads_for_region(reg_u))
    return caps


def collect_region_runnable_window(
    queues_by_region: dict[str, deque[dict[str, Any]]],
    region_order: list[str],
    *,
    window_size: int,
    prepare_fn: Any,
) -> list[dict[str, Any]]:
    """Use the first region with runnable work and leave later regions queued."""
    target_n = max(1, int(window_size))
    for region in region_order:
        queue = queues_by_region.get(region)
        window: list[dict[str, Any]] = []
        while queue and len(window) < target_n:
            prepared = prepare_fn(queue.popleft())
            if prepared is not None:
                window.append(prepared)
        if window:
            return window
    return []


def should_stop_rolling_window(
    *,
    window_est_day: str,
    live_est_day: str,
    q_mode: str,
    normal_done: int,
    completed_in_win: int,
    alpha0_switch_threshold: int,
    daily_target: int,
    has_pending_alpha0: bool,
    api_remaining: Optional[int] = None,
    max_batches: Optional[int] = None,
    batches_executed: int = 0,
    api_remaining_floor: int = 80,
    allow_alpha0_below_floor: bool = False,
) -> bool:
    """Stop the current rolling window immediately on EST platform day rollover, quota floor, or phase switch."""
    if live_est_day != window_est_day:
        return True
    if max_batches is not None and batches_executed >= max_batches:
        return True
    if q_mode == "ALPHA0_EXEMPT_ONLY":
        if not allow_alpha0_below_floor and api_remaining is not None and api_remaining <= int(api_remaining_floor):
            return True
        return False
    if api_remaining is not None and api_remaining <= int(api_remaining_floor):
        return True
    threshold = alpha0_switch_threshold if has_pending_alpha0 else daily_target
    return (normal_done + completed_in_win) >= threshold


def load_normal_spec(path: Path, regions: list[str], batch_size: int) -> dict[str, Any]:
    return _validate_normal_spec(json.loads(path.read_text(encoding="utf-8")), path, regions, batch_size)


def _validate_normal_spec(
    spec: Any, path: Path, regions: list[str], batch_size: int,
) -> dict[str, Any]:
    if not isinstance(spec, dict) or spec.get("batch_id") != path.stem:
        raise ValueError("filename must match batch_id")
    if spec.get("queue_type") != "NORMAL" or spec.get("region") not in regions:
        raise ValueError("expected NORMAL and an enabled region")
    mode = spec.get("simulation_mode")
    if mode not in ("QUICK", "FULL") or (path.stem.startswith("S3-") and mode != "FULL"):
        raise ValueError("invalid simulation mode")
    if spec.get("source_side", "MIXED_4_4") not in ("ADMIN_ORIGINAL", "TOP100_2026Q4", "MIXED_4_4"):
        raise ValueError("invalid source_side")
    universe = spec.get("universe")
    dataset = spec.get("dataset_id")
    settings = spec.get("settings")
    items = spec.get("items")
    if not isinstance(universe, str) or not universe or not isinstance(dataset, str) or not dataset:
        raise ValueError("universe and dataset_id are required")
    if not isinstance(settings, dict) or not isinstance(items, list) or not 1 <= len(items) <= min(batch_size, 8):
        raise ValueError("expected settings and one multi-sim batch")
    coordinates = {"region": spec["region"], "universe": universe, "delay": 1}
    if any(settings.get(key) != value for key, value in coordinates.items()):
        raise ValueError("settings must match the batch's D1 coordinates")
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("expression"), str) or item.get("is_ppa"):
            raise ValueError("expected a regular Alpha expression")
        overrides = item.get("settings_override", {})
        if not isinstance(overrides, dict) or any(overrides.get(key, value) != value for key, value in coordinates.items()):
            raise ValueError("settings_override changes the batch coordinates")
    return spec


def load_alpha0_spec(path: Path, regions: list[str], batch_size: int) -> dict[str, Any]:
    spec = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(spec, dict) or spec.get("batch_id") != path.stem:
        raise ValueError("filename must match batch_id")
    if spec.get("queue_type") != "UNUSED_ALPHA0" or spec.get("region") not in regions:
        raise ValueError("expected UNUSED_ALPHA0 and an enabled region")
    mode = spec.get("simulation_mode")
    if mode not in ("QUICK", "FULL") or (path.stem.startswith("S3-") and mode != "FULL"):
        raise ValueError("invalid simulation mode")
    if spec.get("source_side", "MIXED_4_4") not in ("ADMIN_ORIGINAL", "TOP100_2026Q4", "MIXED_4_4"):
        raise ValueError("invalid source_side")
    universe = spec.get("universe")
    dataset = spec.get("dataset_id")
    settings = spec.get("settings")
    items = spec.get("items")
    fac = spec.get("field_alpha_counts")
    if not isinstance(universe, str) or not universe or not isinstance(dataset, str) or not dataset:
        raise ValueError("universe and dataset_id are required")
    if not isinstance(settings, dict) or not isinstance(items, list) or not 1 <= len(items) <= min(batch_size, 8):
        raise ValueError("expected settings and one multi-sim batch")
    if not isinstance(fac, dict) or not fac or any(int(v) != 0 for v in fac.values()):
        raise ValueError("UNUSED_ALPHA0 spec requires non-empty field_alpha_counts with all values == 0")
    coordinates = {"region": spec["region"], "universe": universe, "delay": 1}
    if any(settings.get(key) != value for key, value in coordinates.items()):
        raise ValueError("settings must match the batch's D1 coordinates")
    for item in items:
        if not isinstance(item, dict) or not isinstance(item.get("expression"), str) or item.get("is_ppa"):
            raise ValueError("expected a regular Alpha expression")
        overrides = item.get("settings_override", {})
        if not isinstance(overrides, dict) or any(overrides.get(key, value) != value for key, value in coordinates.items()):
            raise ValueError("settings_override changes the batch coordinates")
    return spec


def run_ra_production_loop(
    *,
    regions: Optional[list[str]] = None,
    max_slots: int = 4,
    max_per_region: int = 2,
    region_caps: Optional[dict[str, int]] = None,
    post_stagger_sec: float = 2.0,
    batch_size: int = 8,
    simulation_mode: str = "FULL",
    stage12_simulation_mode: Optional[str] = None,
    template_ratio: str = "5:5",
    daily_target: int = 4500,
    alpha0_switch_threshold: int = 4500,
    track_name: str = "multi_region_matrix_v2",
    max_batches: Optional[int] = None,
    sleep_between_batches_sec: float = 1.0,
    only_free_alpha0: bool = False,
    round_robin_waves: int = 1,
    early_stop_min_sims: int = 48,
    early_stop_min_pos_sharpe: float = 0.80,
    include_stage23_refiner: bool = True,
    pruning_config: PruningConfig = PruningConfig(),
    normal_spec_dir: Optional[Path] = None,
    alpha0_spec_dir: Optional[Path] = None,
    external_only: bool = False,
    api_remaining_floor: int = 80,
    allow_alpha0_below_floor: bool = False,
) -> dict[str, Any]:
    """Run low-memory D1 RA batches for one region at a time."""
    ledger = LedgerStore()
    quota = QuotaTracker(ledger)
    auth = BrainAuthSession(quota_observer=quota.observe_response)
    bl = BlacklistRegistry(ledger)
    clean_region_caps = {str(k).upper(): int(v) for k, v in (region_caps or {}).items() if int(v) > 0}
    runner = SimRunner(
        auth,
        ledger,
        quota,
        blacklist_registry=bl,
        max_slots=max_slots,
        max_per_region=max_per_region,
        region_caps=clean_region_caps,
        post_stagger_sec=post_stagger_sec,
        max_post_429_retries=0,
        poll_interval_sec=4.0,
        poll_timeout_sec=720.0,
        stall_timeout_sec=360.0,
    )
    evaluator = D1RAEvaluator()

    ordered_regs = [r.strip().upper() for r in regions if r.strip()] if regions else list(HIGH_BASE_MULTI_MARKET_ORDER)
    reg_rank = {r: i for i, r in enumerate(ordered_regs)}
    if external_only:
        specs: list[dict[str, Any]] = []
        reserve_specs: list[dict[str, Any]] = []
    else:
        selected_campaigns = [c for c in CURATED_RA_D1_CAMPAIGNS if c["region"].upper() in reg_rank]
        selected_campaigns.sort(key=lambda c: reg_rank[c["region"].upper()])

        stage1_specs = build_ra_campaign_specs(
            campaigns=selected_campaigns, template_ratio=template_ratio,
        ) if selected_campaigns else []
        refiner_specs: list[dict[str, Any]] = []
        if include_stage23_refiner:
            refiner_specs = [
                s for s in build_all_stage23_refiner_specs()
                if str(s["region"]).upper() in reg_rank
            ]

        # Put Stage-2/3 targeted refinement specs FIRST so proven winners climb 1.0->1.3-1.4->1.6+ immediately!
        specs = refiner_specs + stage1_specs
        if only_free_alpha0:
            specs = [s for s in specs if s.get("queue_type") == "UNUSED_ALPHA0"]
        if round_robin_waves > 0:
            specs = interleave_specs_by_campaign_waves(specs, max_slots=max_slots, waves_per_turn=round_robin_waves)

        reserve_specs = [] if only_free_alpha0 else build_normal_reserve_specs(ordered_regs, template_ratio)
        # Append after interleaving so each region exhausts its primary NORMAL specs first.
        specs.extend(reserve_specs)

    # Build alpha0 map for validation (handles fields, custom_base_exprs, and Stage-2/3 free refiner specs)
    alpha0_map: dict[str, int] = {
        "raw_volume_indicator_6": 0,
        "raw_volume_indicator_3": 0,
        "raw_volume_indicator_5": 0,
        "normalized_volume_indicator_2": 0,
        **S3_ALPHA0_VERIFIED_FIELDS,
    }
    for camp in CURATED_RA_D1_CAMPAIGNS:
        if camp["queue_type"] == "UNUSED_ALPHA0":
            for f in camp.get("fields") or []:
                alpha0_map[f] = 0
            for _, expr in camp.get("custom_base_exprs") or []:
                for tok in expr.replace("(", " ").replace(")", " ").replace(",", " ").split():
                    if tok.startswith((
                        "oth496_",
                        "raw_volume_indicator_",
                        "normalized_volume_indicator_",
                        "put_call_",
                        "implied_volatility_",
                        "mean_revisioncluster_",
                        "analyst_count_lowering_",
                        "analyst_recommendation_",
                    )):
                        alpha0_map[tok] = 0

    auth.authenticate()
    auth.start_background_monitors()
    batches_executed = 0
    total_completed = 0
    gate1_hits = 0
    gate3_hits = 0
    early_stopped_keys: set[tuple[str, str, str]] = set()

    print(
        f"[RA-DAEMON] [TRACK:{track_name}] Started Continuous Rolling D1-Only RA runner | regions={regions or 'HIGH_BASE_ALL'} | specs={len(specs)} | "
        f"reserve_specs={len(reserve_specs)} | region_policy=SINGLE_REGION | "
        f"slots={max_slots} (max_per_region={max_per_region}, region_caps={clean_region_caps or 'default'}) | "
        f"batch={batch_size} | stagger={post_stagger_sec}s | mode={simulation_mode} | daily_target={daily_target} | "
        f"alpha0_after_normal={alpha0_switch_threshold} | early_stop_sims={early_stop_min_sims}",
        flush=True,
    )

    try:
        # The quota policy drains NORMAL before letting any Alpha0 batches run.
        normal_by_reg: dict[str, deque[dict[str, Any]]] = {}
        alpha0_by_reg: dict[str, deque[dict[str, Any]]] = {}
        for s in specs:
            r = str(s["region"]).upper()
            if s.get("queue_type") == "UNUSED_ALPHA0":
                alpha0_by_reg.setdefault(r, deque()).append(s)
            else:
                normal_by_reg.setdefault(r, deque()).append(s)

        built_in_batch_ids = {s["batch_id"] for s in specs}
        seen_spec_files: set[Path] = set()
        seen_alpha0_spec_files: set[Path] = set()

        def _prepare_spec_if_runnable(spec: dict[str, Any]) -> Optional[dict[str, Any]]:
            reg = str(spec["region"]).upper()
            universe = str(spec["universe"]).upper()
            ds = str(spec.get("dataset_id") or "")
            ds_key = (reg, universe, ds)
            if ds_key in early_stopped_keys:
                return None
            stop_now, ds_stats = should_early_stop_dataset(
                ledger,
                region=reg,
                universe=universe,
                dataset_id=ds,
                min_completed=early_stop_min_sims,
                min_pos_sharpe=early_stop_min_pos_sharpe,
            )
            if stop_now:
                early_stopped_keys.add(ds_key)
                print(
                    f"[EARLY-STOP] [TRACK:{track_name}] Demoting weak direction {reg}/{ds}: universe={universe} "
                    f"completed={ds_stats['completed']} pos_hits(sh>={early_stop_min_pos_sharpe})={ds_stats['hits_08']} "
                    f"max_pos_sh={ds_stats['max_pos_sh']} -> pivoting to next dataset/market!",
                    flush=True,
                )
                return None
            is_stage3_spec = str(spec.get("batch_id") or "").startswith("S3-")
            external = spec.get("external", False)
            effective_mode = spec["simulation_mode"] if external else (
                "FULL" if is_stage3_spec else spec.get("stage12_mode") or stage12_simulation_mode or simulation_mode
            ).upper()
            spec_fac = spec.get("field_alpha_counts")
            merged_alpha0 = {**alpha0_map, **{str(k): int(v) for k, v in spec_fac.items()}} if isinstance(spec_fac, dict) else alpha0_map
            bid, runnable, _ = runner.prepare_batch_tasks(
                spec,
                simulation_mode=effective_mode,
                field_alpha_counts=merged_alpha0 if spec["queue_type"] == "UNUSED_ALPHA0" else None,
                resume_queued=external,
            )
            if runnable:
                return {
                    "batch_id": bid, "region": reg, "dataset_id": ds, "tasks": runnable,
                    "external_spec": spec if external else None,
                }
            return None

        # Process in rolling super-windows of 16 specs (up to 128 alphas)
        window_size = max(8, max_slots * 4)
        last_region = None
        quota_exhausted_est_day: Optional[str] = None
        while normal_spec_dir is not None or alpha0_spec_dir is not None or any(normal_by_reg.values()) or any(alpha0_by_reg.values()):
            if normal_spec_dir is not None:
                for path in sorted(normal_spec_dir.glob("*.json")):
                    if path in seen_spec_files:
                        continue
                    seen_spec_files.add(path)
                    try:
                        spec = load_normal_spec(path, ordered_regs, batch_size)
                        if spec["batch_id"] in built_in_batch_ids:
                            raise ValueError("batch_id conflicts with the built-in queue")
                    except (OSError, ValueError) as exc:
                        print(f"[RA-INBOX] Ignored {path.name}: {exc}", flush=True)
                        continue
                    spec["external"] = True
                    normal_by_reg.setdefault(spec["region"], deque()).append(spec)
                    print(f"[RA-INBOX] Loaded {spec['batch_id']} ({len(spec['items'])} NORMAL {spec['simulation_mode']})", flush=True)
            if alpha0_spec_dir is not None:
                for path in sorted(alpha0_spec_dir.glob("*.json")):
                    if path in seen_alpha0_spec_files:
                        continue
                    seen_alpha0_spec_files.add(path)
                    try:
                        spec = load_alpha0_spec(path, ordered_regs, batch_size)
                        if spec["batch_id"] in built_in_batch_ids:
                            raise ValueError("batch_id conflicts with the built-in queue")
                    except (OSError, ValueError) as exc:
                        print(f"[RA-ALPHA0-INBOX] Ignored {path.name}: {exc}", flush=True)
                        continue
                    spec["external"] = True
                    for k, v in spec["field_alpha_counts"].items():
                        alpha0_map[str(k)] = int(v)
                    alpha0_by_reg.setdefault(spec["region"], deque()).append(spec)
                    print(f"[RA-ALPHA0-INBOX] Loaded {spec['batch_id']} ({len(spec['items'])} UNUSED_ALPHA0 {spec['simulation_mode']})", flush=True)
            est_day = current_est_platform_date()
            day_stats = ledger.compute_daily_summary(est_day)
            day_done = int(day_stats.get("full_valid_completed_count", 0)) + int(day_stats.get("quick_screened_count", 0))
            normal_done = int(day_stats.get("normal_completed", 0))
            snapshot = quota.last_snapshot
            last_rem = snapshot.remaining_val if snapshot and snapshot.endpoint == "/simulations" and snapshot.est_platform_date == est_day else None
            if last_rem is None:
                sim_rl = ledger._conn.execute(
                    "SELECT MIN(remaining_val) AS min_rem FROM ratelimit_events "
                    "WHERE est_platform_date=? AND endpoint='/simulations' AND limit_val >= 1000",
                    (est_day,),
                ).fetchone()
                if sim_rl and sim_rl["min_rem"] is not None and int(sim_rl["min_rem"]) <= int(api_remaining_floor):
                    last_rem = int(sim_rl["min_rem"])
            if last_rem is None and normal_done >= 4000:
                recent_429 = ledger._conn.execute(
                    "SELECT COUNT(*) AS c FROM sim_tasks "
                    "WHERE est_platform_date=? AND queue_type='NORMAL' AND error_reason LIKE '%HTTP 429%'",
                    (est_day,),
                ).fetchone()
                if recent_429 and int(recent_429["c"]) >= 16:
                    last_rem = 0
            if quota_exhausted_est_day == est_day:
                last_rem = 0
            has_pending_normal = any(bool(q) for q in normal_by_reg.values())
            has_pending_alpha0 = any(bool(q) for q in alpha0_by_reg.values())
            q_mode, q_reason = resolve_quota_queue_policy(
                day_done,
                normal_done=normal_done,
                alpha0_switch_threshold=0 if only_free_alpha0 else alpha0_switch_threshold,
                daily_target=daily_target,
                api_remaining=last_rem,
                has_pending_normal=has_pending_normal and not only_free_alpha0,
                has_pending_alpha0=has_pending_alpha0,
                api_remaining_floor=api_remaining_floor,
                allow_alpha0_below_floor=allow_alpha0_below_floor,
            )
            if q_mode == "SLEEP_CAP_REACHED":
                print(
                    f"[RA-DAEMON] [TRACK:{track_name}] Daily target/safety cap reached ({q_reason}) on EST {est_day}; sleeping 300s.",
                    flush=True,
                )
                if max_batches is not None:
                    break
                time.sleep(300)
                continue
            if q_mode == "ALPHA0_EXEMPT_ONLY":
                print(
                    f"[RA-DAEMON] [TRACK:{track_name}] Phase-2 Alphas=0 exempt active ({q_reason}).",
                    flush=True,
                )

            if max_batches is not None and batches_executed >= max_batches:
                break

            active_queues = normal_by_reg if q_mode == "NORMAL_ONLY" else alpha0_by_reg
            win_limit = window_size if max_batches is None else min(window_size, max(0, max_batches - batches_executed))
            if win_limit <= 0:
                break
            prepared_window = collect_region_runnable_window(
                active_queues,
                ordered_regs,
                window_size=win_limit,
                prepare_fn=_prepare_spec_if_runnable,
            )

            if not prepared_window:
                if normal_spec_dir is not None or alpha0_spec_dir is not None:
                    if max_batches is not None:
                        break
                    time.sleep(30)
                continue
            active_region = prepared_window[0]["region"]
            if active_region != last_region:
                print(f"[RA-DAEMON] [TRACK:{track_name}] active_region={active_region} phase={q_mode}", flush=True)
                last_region = active_region

            completed_in_win = 0
            consecutive_normal_429 = 0
            touched_regions: set[str] = set()

            def _should_stop_now() -> bool:
                if quota_exhausted_est_day == est_day and q_mode == "NORMAL_ONLY":
                    return True
                rem_snap = quota.last_snapshot
                rem_val = (
                    rem_snap.remaining_val
                    if (rem_snap and rem_snap.endpoint == "/simulations" and rem_snap.est_platform_date == est_day)
                    else None
                )
                return should_stop_rolling_window(
                    window_est_day=est_day,
                    live_est_day=current_est_platform_date(),
                    q_mode=q_mode,
                    normal_done=normal_done,
                    completed_in_win=completed_in_win,
                    alpha0_switch_threshold=alpha0_switch_threshold,
                    daily_target=daily_target,
                    has_pending_alpha0=has_pending_alpha0,
                    api_remaining=rem_val,
                    max_batches=max_batches,
                    batches_executed=batches_executed,
                    api_remaining_floor=api_remaining_floor,
                    allow_alpha0_below_floor=allow_alpha0_below_floor,
                )

            def _on_done(bid: str, reg: str, n_items: int, res: dict[str, int], elapsed: float) -> None:
                nonlocal batches_executed, total_completed, gate1_hits, gate3_hits, completed_in_win
                nonlocal consecutive_normal_429, quota_exhausted_est_day
                batches_executed += 1
                total_completed += res["completed"]
                completed_in_win += res["completed"]
                touched_regions.add(reg)
                if q_mode == "NORMAL_ONLY":
                    if res["completed"] > 0:
                        consecutive_normal_429 = 0
                    elif res["unobserved"] > 0:
                        err_row = ledger._conn.execute(
                            "SELECT 1 FROM sim_tasks WHERE batch_id=? AND error_reason LIKE '%429%' LIMIT 1",
                            (bid,),
                        ).fetchone()
                        if err_row is not None:
                            consecutive_normal_429 += 1
                            if consecutive_normal_429 >= 2:
                                quota_exhausted_est_day = est_day
                                print(
                                    f"[RA-DAEMON] [TRACK:{track_name}] Detected 2 consecutive NORMAL HTTP 429 batches on EST {est_day}; "
                                    f"marking NORMAL quota exhausted to switch cleanly to Phase-2 Alpha0!",
                                    flush=True,
                                )
                rows = ledger._conn.execute(
                    "SELECT task_id, alpha_id, dataset_id, sharpe, fitness, turnover, margin, returns, checks_json "
                    "FROM sim_tasks WHERE batch_id=? AND status IN ('COMPLETED_FULL','COMPLETED_QUICK')",
                    (bid,),
                ).fetchall()
                for r in rows:
                    checks = json.loads(r["checks_json"]) if r["checks_json"] else []
                    ev = evaluator.evaluate(
                        str(r["alpha_id"] or r["task_id"]),
                        region=reg,
                        delay=1,
                        sharpe=r["sharpe"],
                        fitness=r["fitness"],
                        turnover=r["turnover"],
                        margin=r["margin"],
                        returns=r["returns"],
                        is_checks=checks,
                    )
                    if ev.gate_status in ("GATE3_TIER1_PASS", "GATE4_CANDIDATE_FOR_MANUAL_REVIEW"):
                        gate3_hits += 1
                        print(
                            f"  [POOL_S GATE3_PASS!] {reg}/{r['dataset_id']} alpha={r['alpha_id']} "
                            f"Sh={r['sharpe']} Fit={r['fitness']} M={ev.margin_bp}bp",
                            flush=True,
                        )
                    elif ev.gate_status in ("GATE2_IMPROVING", "GATE1_POOL_SH08"):
                        gate1_hits += 1
                        print(
                            f"  [POOL_A/B SEED] {reg}/{r['dataset_id']} alpha={r['alpha_id']} "
                            f"Sh={r['sharpe']} Fit={r['fitness']} M={ev.margin_bp}bp",
                            flush=True,
                        )
                rem_val = quota.last_snapshot.remaining_val if (quota.last_snapshot and quota.last_snapshot.endpoint == "/simulations") else "?"
                print(
                    f"[RA-ROLL] {bid} ({reg} x{n_items} in {elapsed}s): done={res['completed']} unobs={res['unobserved']} | "
                    f"day_est={day_done + completed_in_win}/{daily_target} api_rem={rem_val} | g1={gate1_hits} g3={gate3_hits}",
                    flush=True,
                )
                if batches_executed % 4 == 0:
                    export_funnel_snapshot(ledger, reg, pruning_config=pruning_config)

            runner.run_continuous_rolling_batches(
                prepared_window,
                batch_size=batch_size,
                should_stop=_should_stop_now,
                on_batch_complete=_on_done,
            )
            for prepared in reversed(prepared_window):
                spec = prepared["external_spec"]
                if spec is not None and any(
                    ledger.get_task_status(task["task_id"]) == "QUEUED" for task in prepared["tasks"]
                ):
                    target_q = alpha0_by_reg if spec.get("queue_type") == "UNUSED_ALPHA0" else normal_by_reg
                    target_q.setdefault(prepared["region"], deque()).appendleft(spec)
            for tr in sorted(touched_regions):
                export_funnel_snapshot(ledger, tr, pruning_config=pruning_config)
            gc.collect()
            if sleep_between_batches_sec > 0:
                time.sleep(sleep_between_batches_sec)

        return {
            "batches_executed": batches_executed,
            "total_completed": total_completed,
            "gate1_hits": gate1_hits,
            "gate3_hits": gate3_hits,
            "early_stopped": sorted("/".join(key) for key in early_stopped_keys),
        }
    finally:
        auth.close()
        ledger.close()


def _job_os_usage(ledger: LedgerStore, day: str) -> dict[str, Any]:
    start = date.fromisoformat(day)
    start_utc = datetime.combine(start, day_time.min, NY_TZ).astimezone(UTC).isoformat()
    end_utc = datetime.combine(start + timedelta(days=1), day_time.min, NY_TZ).astimezone(UTC).isoformat()
    with ledger._lock:
        counts = dict(ledger._conn.execute(
            "SELECT simulation_mode, COUNT(*) FROM ("
            "SELECT simulation_mode FROM sim_tasks WHERE submitted_at_utc >= ? AND submitted_at_utc < ? "
            f"AND {QUOTA_RESERVATION_SQL} "
            "UNION ALL SELECT simulation_mode FROM sim_tasks "
            "WHERE est_platform_date = ? AND submitted_at_utc IS NULL AND status IN "
            "('SUBMITTED','PENDING_RECONCILE','COMPLETED_QUICK','COMPLETED_FULL','RESULTS_UNOBSERVED') "
            f"AND {QUOTA_RESERVATION_SQL}) "
            "GROUP BY simulation_mode",
            (start_utc, end_utc, day),
        ).fetchall())
        limit = ledger._conn.execute(
            "WITH events AS (SELECT limit_val, remaining_val, "
            "CASE WHEN json_valid(raw_headers_json) "
            "THEN trim(json_extract(raw_headers_json, '$.\"x-ratelimit-remaining-day\"')) END AS daily "
            "FROM ratelimit_events WHERE est_platform_date=? AND endpoint='/simulations') "
            "SELECT MIN(CASE WHEN daily GLOB '[0-9]*' AND daily NOT GLOB '*[^0-9]*' "
            "THEN CAST(daily AS INTEGER) WHEN limit_val >= 1000 THEN remaining_val END) FROM events",
            (day,),
        ).fetchone()[0]
    stage12, stage34 = counts.get("QUICK", 0), counts.get("FULL", 0)
    return {"stage12": stage12, "stage34": stage34, "total": stage12 + stage34, "api_remaining": limit}


def _job_os_inflight(ledger: LedgerStore, jobs: Any) -> list:
    prefixes = tuple(job.batch_prefix for job in jobs if job.stage_band != "EXCLUSIVE_PC")
    if not prefixes:
        return []
    return [row for row in ledger._conn.execute(
        "SELECT DISTINCT t.batch_id, t.submitted_at_utc, b.progress_url "
        "FROM sim_tasks t JOIN experiment_batches b ON b.batch_id = t.batch_id "
        "WHERE t.status IN ('SUBMITTED','PENDING_RECONCILE')",
    ) if row[0].startswith(prefixes)]


def _recover_job_os_inflight(ledger: LedgerStore, runner: SimRunner, jobs: Any, open_session: Any) -> None:
    for batch_id, submitted, progress_url in _job_os_inflight(ledger, jobs):
        group = [dict(row) for row in ledger._conn.execute(
            "SELECT * FROM sim_tasks WHERE batch_id=? AND submitted_at_utc IS ? "
            "AND status != 'QUEUED' ORDER BY task_id",
            (batch_id, submitted),
        )]
        pending = [row for row in group if row["status"] in ("SUBMITTED", "PENDING_RECONCILE")]
        platform_finished = False
        if progress_url and pending and not any(row["reconcile_attempts"] for row in pending):
            open_session()
            with ledger._conn:
                ledger._conn.executemany(
                    "UPDATE sim_tasks SET status='PENDING_RECONCILE', reconcile_attempts=1 WHERE task_id=?",
                    [(row["task_id"],) for row in pending],
                )
            try:
                response = runner.client.get(progress_url, timeout=30)
                data = response.json() if response.status_code == 200 and (response.text or "").strip() else {}
            except (requests.RequestException, ValueError):
                data = {}
            if isinstance(data, dict) and (data.get("alpha") or data.get("children")):
                platform_finished = True
                runner._ingest_completed_progress(group, data)
            elif isinstance(data, dict):
                platform_finished = str(data.get("status", "")).upper() in {
                    "COMPLETE", "COMPLETED", "ERROR", "FAIL", "FAILED", "CANCELLED", "CANCELED",
                } or data.get("progress") == 1
        for row in pending:
            if ledger.get_task_status(row["task_id"]) in ("SUBMITTED", "PENDING_RECONCILE"):
                reason = ("No result after JobOS restart" if platform_finished
                          else f"{JOB_OS_COMPLETION_UNCONFIRMED}: service restart")
                ledger.mark_reconcile_failed_unobserved(row["task_id"], reason)
        ledger.update_batch_progress(batch_id, "DONE")


_TERMINAL_SIM_STATUSES = {
    "COMPLETE", "COMPLETED", "ERROR", "FAIL", "FAILED", "CANCELLED", "CANCELED", "WARNING",
}


def _auto_confirm_stale_unobserved_blockers(
    ledger: LedgerStore,
    runner: SimRunner,
    open_session: Any,
    *,
    min_age_sec: int = 120,
    expired_500_age_sec: int = 7200,
    zombie_delete_age_sec: int = 1200,
    allow_zombie_cleanup: bool = True,
) -> list[str]:
    """Read-only terminal verification for stale RESULTS_UNOBSERVED drain blockers.

    Preserves RESULTS_UNOBSERVED status immutability and reconcile_attempts <= 1 while
    recording platform terminal evidence in error_reason (matching `wq_os_ctl confirm-drained`)
    so historical 360s stalls, expired HTTP-500 progress URLs, or >20m orphaned zombies
    cannot permanently deadlock EXCLUSIVE_PC or daily_final.
    """
    from wq_research_v2.runtime_control import platform_drain_blockers

    with ledger._lock:
        blockers = platform_drain_blockers(ledger._conn)
    unobserved_batches = [batch_id for batch_id, st in blockers if st == "RESULTS_UNOBSERVED"]
    if not unobserved_batches:
        return []
    now_dt = datetime.now(UTC)
    cutoff_iso = (now_dt - timedelta(seconds=min_age_sec)).isoformat()
    confirmed: list[str] = []
    for batch_id in unobserved_batches:
        with ledger._lock:
            row = ledger._conn.execute(
                """
                SELECT MAX(t.submitted_at_utc) AS last_sub,
                       MIN(CASE WHEN t.error_reason LIKE '%[zombie DELETE OK]%' THEN 1 ELSE 0 END) AS all_deleted,
                       b.progress_url
                FROM sim_tasks t
                LEFT JOIN experiment_batches b ON b.batch_id = t.batch_id
                WHERE t.batch_id = ? AND t.status = 'RESULTS_UNOBSERVED'
                  AND (t.error_reason LIKE ? OR t.error_reason = 'JobOS restart: platform completion unconfirmed')
                """,
                (batch_id, JOB_OS_COMPLETION_UNCONFIRMED + "%"),
            ).fetchone()
        if row is None or not row["last_sub"] or str(row["last_sub"]) > cutoff_iso:
            continue
        try:
            age_sec = max(0.0, (now_dt - datetime.fromisoformat(str(row["last_sub"]))).total_seconds())
        except ValueError:
            age_sec = 0.0
        evidence: str | None = None
        if row["all_deleted"]:
            evidence = "auto zombie DELETE confirmed"
        elif row["progress_url"]:
            url = row["progress_url"]
            try:
                open_session()
                resp = runner.client.get(url, timeout=30)
                if resp.status_code in (404, 410):
                    evidence = f"auto progress HTTP {resp.status_code}"
                elif allow_zombie_cleanup and resp.status_code >= 500 and age_sec >= expired_500_age_sec:
                    evidence = f"auto expired progress HTTP {resp.status_code} (age={int(age_sec)}s)"
                elif resp.status_code == 200 and (resp.text or "").strip():
                    data = resp.json()
                    if isinstance(data, dict):
                        st = str(data.get("status", "")).upper()
                        if st in _TERMINAL_SIM_STATUSES or data.get("progress") == 1 or data.get("alpha") or data.get("children"):
                            evidence = f"auto progress terminal status={st or 'DONE'}"
                        elif allow_zombie_cleanup and age_sec >= zombie_delete_age_sec:
                            del_code = None
                            if hasattr(runner.client, "delete_simulation"):
                                try:
                                    dresp = runner.client.delete_simulation(url, timeout=20)
                                    del_code = dresp.status_code
                                except (requests.RequestException, OSError):
                                    del_code = None
                            if del_code in (200, 204, 404, 410):
                                evidence = f"auto stale zombie DELETE HTTP {del_code} (age={int(age_sec)}s)"
                            elif age_sec >= expired_500_age_sec:
                                evidence = f"auto stale ghost progress={data.get('progress')} after DELETE HTTP {del_code} (age={int(age_sec)}s)"
            except (requests.RequestException, ValueError, OSError):
                continue
        if evidence is None:
            continue
        now_iso = datetime.now(UTC).isoformat()
        with ledger._lock, ledger._conn:
            updated = ledger._conn.execute(
                """
                UPDATE sim_tasks
                SET error_reason = 'JobOS drain confirmed at ' || ? || ': ' || ? || ' | ' || error_reason
                WHERE batch_id = ? AND status = 'RESULTS_UNOBSERVED'
                  AND (error_reason LIKE ? OR error_reason = 'JobOS restart: platform completion unconfirmed')
                """,
                (now_iso, evidence, batch_id, JOB_OS_COMPLETION_UNCONFIRMED + "%"),
            ).rowcount
        if updated:
            confirmed.append(batch_id)
    return confirmed


def _unfreeze_frozen_pc_jobs_after_midnight(
    manager: Any,
    *,
    now_utc: datetime | None = None,
    skip_hours: tuple[int, int] = (13, 15),
) -> list[str]:
    """Automatically unfreeze FROZEN EXCLUSIVE_PC jobs after crossing 00:00 CST midnight.

    Never deletes failed/timed-out PC jobs; leaves them FROZEN until the next CST day
    (00:00 CST) and never unfreezes during the configured afternoon skip window.
    """
    from wq_research_v2.job_os_daily_final import CST, is_pc_skip_window

    current_utc = now_utc or datetime.now(UTC)
    if is_pc_skip_window(current_utc, hours=skip_hours):
        return []
    now_cst = current_utc.astimezone(CST)
    unfrozen: list[str] = []
    for job in manager.list_jobs():
        if job.stage_band != "EXCLUSIVE_PC" or job.state != "FROZEN":
            continue
        try:
            updated_cst = datetime.fromisoformat(job.updated_at).astimezone(CST)
        except (TypeError, ValueError):
            continue
        if now_cst.date() > updated_cst.date():
            try:
                manager.unfreeze_job(job.job_id)
                unfrozen.append(job.job_id)
                print(f"[JOB-OS] Midnight CST auto-unfreeze EXCLUSIVE_PC: {job.job_id}", flush=True)
            except ValueError:
                continue
    return unfrozen


def run_job_os_loop(
    root: Path,
    ledger_path: Path,
    *,
    region_order: tuple[str, ...],
    batch_size: int = 8,
    max_batches: int | None = None,
    post_stagger_sec: float = 2.0,
    early_stop_min_sims: int = 48,
    early_stop_min_pos_sharpe: float = 0.80,
    sleep_sec: float = 15.0,
) -> dict[str, int]:
    """Dispatch managed jobs from the same ledger used by the legacy runner."""
    from wq_research_v2.job_os_manager import JobOSManager, job_schedule_key
    from wq_research_v2.job_callback_engine import JobCallbackEngine
    from wq_research_v2.job_os_daily_final import (
        enable_daily_final_capture, has_work, is_pc_skip_window, is_safe_check_window,
        run_daily_final, tag_observed_pc_alphas,
    )
    from wq_research_v2.job_os_quota import JobOSQuota
    from wq_research_v2.job_os_submission_plan import SubmissionPlan
    from wq_research_v2.multiday_queue import ROLLING_REGION_ORDERS, field_categories, refill_queue, refresh_rotation_pending
    from wq_research_v2.progress_estimator import estimate_progress, next_ny_rollover
    from wq_research_v2.runtime_control import (
        PLATFORM_LOCK_FILENAME, RuntimeControl, WorkerPoolBusyError, exclusive_platform_worker,
        platform_drain_blockers, platform_worker_lock,
    )

    ledger = LedgerStore(ledger_path)
    manager = JobOSManager(ledger_path)
    submissions = SubmissionPlan(ledger_path)
    controls = RuntimeControl(root / "runtime_control.json")
    quota = QuotaTracker(ledger)
    official_quota = JobOSQuota(ledger)
    auth = None
    platform_session = ExitStack()
    runner = SimRunner(
        None, ledger, quota, blacklist_registry=BlacklistRegistry(ledger),
        max_slots=4, max_per_region=4, post_stagger_sec=post_stagger_sec, max_post_429_retries=0,
        poll_interval_sec=4.0, poll_timeout_sec=900.0, stall_timeout_sec=600.0,
        glb_slot_weight=1,
    )
    callbacks = JobCallbackEngine(
        manager, root / "job_reports", inbox_dir=root / "normal_inbox",
        field_categories=lambda region, universe: field_categories(root, region, universe),
        seen_payload=ledger.has_completed_fingerprint,
    )
    positions: dict[str, int] = {}
    totals = {"batches_executed": 0, "total_completed": 0, "total_unobserved": 0, "jobs_completed": 0}
    active_region = None
    active_job_id = None
    active_job_ids: tuple[str, ...] = ()
    last_state = None
    last_progress = float("-inf")
    last_refill = float("-inf")
    refill_status: dict[str, Any] = {}
    last_cap_check: tuple[str, int, float] | None = None
    daily_final: dict[str, Any] = {}
    daily_final_tick = float("-inf")
    last_pc_rescue = float("-inf")
    rotation_waiting: set[str] = set()
    current_rotation = None
    priority_handoff: dict[str, Any] = {}
    exclusive_pc: dict[str, Any] = {}
    pc_retry: tuple[str, float] = ("", 0.0)
    drain_probe_lock = threading.Lock()

    def open_session() -> None:
        nonlocal auth
        if auth is None:
            with ExitStack() as opening:
                opening.enter_context(platform_worker_lock(root / PLATFORM_LOCK_FILENAME))
                session = BrainAuthSession(quota_observer=quota.observe_response)
                opening.callback(session.close, wait_for_monitors=True)
                session.authenticate()
                session.start_background_monitors()
                auth = runner.client = session
                platform_session.enter_context(opening.pop_all())

    def close_session() -> None:
        nonlocal auth
        if auth is not None:
            platform_session.close()
            auth = None

    def set_active_jobs(job_ids: tuple[str, ...]) -> None:
        nonlocal active_job_ids
        for job_id in active_job_ids:
            if job_id not in job_ids and manager.get_job(job_id).state == "RUNNING":
                try:
                    manager.yield_job(job_id, "Dispatch switched at the batch boundary")
                except ValueError:
                    pass
        active_job_ids = job_ids

    def defer_pc(job_id: str, state: str, detail: str) -> None:
        nonlocal exclusive_pc, pc_retry
        exclusive_pc = {"job_id": job_id, "state": state, "detail": detail}
        pc_retry = (job_id, time.monotonic() + 30)

    def priority_scope(
        usage: dict[str, Any],
        control: Any,
        *,
        allow_drain_probe: bool = False,
        probe_session: Any = None,
    ):
        current, urgent_group, pc = manager.priority_focus_group(
            usage, control.budget, region_order, active_job_ids,
            excluded=rotation_waiting, max_slots=control.max_slots,
        )
        if pc is not None:
            skip_hours = getattr(control, "pc_skip_hours_cst", (13, 15))
            if is_pc_skip_window(hours=skip_hours):
                defer_pc(pc.job_id, "DEFERRED_PC_SKIP_WINDOW", f"{skip_hours[0]:02d}:00-{skip_hours[1]:02d}:00 CST")
                pc = None
            elif pc_retry[0] == pc.job_id and time.monotonic() < pc_retry[1]:
                pc = None
            else:
                # Already-posted batches are expected during a wave. Unknown platform terminal
                # results are different: draining this wave cannot make those exclusive-safe.
                with ledger._lock:
                    blockers = platform_drain_blockers(ledger._conn)
                unknown = next((batch for batch, state in blockers if state == "RESULTS_UNOBSERVED"), None)
                if unknown is not None and allow_drain_probe:
                    if drain_probe_lock.acquire(blocking=False):
                        try:
                            if _auto_confirm_stale_unobserved_blockers(
                                ledger, runner, probe_session or open_session
                            ):
                                with ledger._lock:
                                    blockers = platform_drain_blockers(ledger._conn)
                                unknown = next((batch for batch, state in blockers if state == "RESULTS_UNOBSERVED"), None)
                        except WorkerPoolBusyError:
                            pass
                        finally:
                            drain_probe_lock.release()
                if unknown is not None:
                    defer_pc(pc.job_id, "WAITING_FOR_PLATFORM_DRAIN", unknown)
                    pc = None
        if pc is not None:
            mode = pc.resolved_handoff(usage)
            summary = {"job_id": pc.job_id, "mode": mode, "active_job_ids": current}
            if current and mode == "NEXT_JOB" and pc.job_id not in current:
                return current, None, {**summary, "state": "FINISHING_CURRENT_JOB"}
            return (), pc, {**summary, "state": "DRAINING_BEFORE_PC"}
        if not urgent_group:
            return None, None, {}
        modes = [job.resolved_handoff(usage) for job in urgent_group]
        mode = "NEXT_BATCH" if "NEXT_BATCH" in modes else "NEXT_JOB"
        urgent_ids = tuple(job.job_id for job in urgent_group)
        summary = {"job_id": urgent_group[0].job_id, "job_ids": list(urgent_ids), "mode": mode, "active_job_ids": current}
        if current and mode == "NEXT_JOB" and not any(jid in urgent_ids for jid in current):
            return current, None, {**summary, "state": "FINISHING_CURRENT_JOB"}
        return urgent_ids, None, {**summary, "state": "DISPATCH_PRIORITY"}

    def idle(state: str) -> bool:
        nonlocal last_state
        close_session()
        if state != last_state:
            pc = [job.job_id for job in manager.list_jobs() if job.stage_band == "EXCLUSIVE_PC" and job.state == "PENDING"]
            print(f"[JOB-OS] {state}; pending_exclusive_pc={pc}", flush=True)
            last_state = state
        ledger._conn.execute("PRAGMA wal_checkpoint(PASSIVE)")
        if max_batches is not None:
            return False
        time.sleep(sleep_sec)
        return True

    def finish_job(job_id: str, daily_hard_cap: int) -> None:
        current = manager.get_job(job_id)
        if current.state != "RUNNING":
            return
        rollout = controls.load()
        callbacks.on_job_completed(current, daily_hard_cap=daily_hard_cap,
                                   comparison_enabled=rollout.rollout_phase >= 2 and rollout.comparison_enabled,
                                   legacy_refinement=rollout.rollout_phase == 1)
        try:
            manager.complete_job(job_id)
        except ValueError:
            return
        totals["jobs_completed"] += 1
        positions.pop(job_id, None)

    def publish_progress(control: Any, usage: dict[str, Any], state: str, *, force: bool = False) -> None:
        nonlocal last_progress
        now = time.monotonic()
        if not force and now - last_progress < 60:
            return
        rows = dict(ledger._conn.execute(
            "SELECT simulation_mode, COUNT(*) FROM sim_tasks WHERE completed_at_utc >= ? "
            "AND status IN ('COMPLETED_QUICK','COMPLETED_FULL') GROUP BY simulation_mode",
            ((datetime.now(UTC) - timedelta(hours=1)).isoformat(),),
        ).fetchall())
        eligible_jobs = [job for job in manager.list_jobs() if job.region in region_order]
        jobs = sorted(eligible_jobs, key=job_schedule_key(eligible_jobs, region_order))
        rates = {mode: finished / control.max_slots for mode, finished in rows.items()}
        cap = control.budget.daily_hard_cap
        allowance = control.budget.dispatch_allowance("S12", usage, set())
        progress = estimate_progress(jobs, manager.remaining_by_job(), rates, control.max_slots, cap - allowance, cap)
        progress.update(state=state, usage=usage, refill=refill_status, daily_final=daily_final,
                        rollout_phase=control.rollout_phase, comparison_enabled=control.comparison_enabled,
                        batch_size=control.batch_size, region_batch_sizes=control.region_batch_sizes,
                        rotation_waiting=sorted(rotation_waiting),
                        rotation=asdict(control.rotation),
                        startup_reconciliation_pending=recovery_pending and bool(_job_os_inflight(ledger, jobs)),
                        active_region=active_region, active_job_id=active_job_id,
                        active_job_ids=active_job_ids, priority_handoff=priority_handoff, exclusive_pc=exclusive_pc)
        root.mkdir(parents=True, exist_ok=True)
        target = root / "progress.json"
        temporary = root / "progress.json.tmp"
        temporary.write_text(json.dumps(progress, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        temporary.replace(target)
        last_progress = now

    guard_lock = threading.Lock()

    def close_out(day: str, usage: dict[str, Any], control: Any, *, platform_limit_confirmed: bool) -> None:
        nonlocal daily_final, daily_final_tick
        now = datetime.now(UTC)
        start_deadline = next_ny_rollover(now) - timedelta(minutes=10)
        if control.rollout_phase < 3 or not control.daily_final_enabled:
            return
        if current_est_platform_date(now) != day or now >= start_deadline or time.monotonic() - daily_final_tick < 60:
            return
        daily_final_tick = time.monotonic()
        final_started = None
        local_elapsed = 0.0
        try:
            local_started = time.monotonic()
            local_review = run_daily_final(None, root, ledger, day, start_deadline, local_precheck=True)
            if local_review["processed"]:
                local_elapsed = time.monotonic() - local_started
            pending = has_work(root, ledger, day)
            if pending and not platform_limit_confirmed:
                daily_final = {**local_review, "state": "WAITING_FOR_DAILY_LIMIT",
                               "platform_drain_blockers": platform_drain_blockers(ledger._conn)}
                _write_job_os_daily_report(root, ledger, day, usage, daily_final, final_elapsed=local_elapsed)
                return
            inflight = _job_os_inflight(ledger, manager.list_jobs())
            if pending and inflight:
                _recover_job_os_inflight(ledger, runner, manager.list_jobs(), open_session)
                if _job_os_inflight(ledger, manager.list_jobs()):
                    daily_final = {**local_review, "state": "WAITING_FOR_INFLIGHT"}
                    _write_job_os_daily_report(root, ledger, day, usage, daily_final, final_elapsed=local_elapsed)
                    return
            blockers = platform_drain_blockers(ledger._conn)
            if pending and any(st == "RESULTS_UNOBSERVED" for _, st in blockers):
                if _auto_confirm_stale_unobserved_blockers(ledger, runner, open_session):
                    blockers = platform_drain_blockers(ledger._conn)
            if pending and blockers:
                daily_final = {**local_review, "state": "WAITING_FOR_PLATFORM_DRAIN", "batches": blockers}
                _write_job_os_daily_report(root, ledger, day, usage, daily_final, final_elapsed=local_elapsed)
                return
            if not pending:
                daily_final = {**local_review, "platform_drain_blockers": blockers}
            else:
                open_session()
                publish_progress(control, usage, "DAILY_FINALIZING", force=True)
                final_started = time.monotonic()
                daily_final = run_daily_final(auth, root, ledger, day, start_deadline)
        except (WorkerPoolBusyError, requests.RequestException, OSError, ValueError) as exc:
            daily_final = {"state": "PENDING", "ny_day": day, "reason": type(exc).__name__}
            print(f"[JOB-OS] Daily final pending: {type(exc).__name__}", flush=True)
        finally:
            final_elapsed = local_elapsed + (time.monotonic() - final_started if final_started is not None else 0.0)
            close_session()
        _write_job_os_daily_report(root, ledger, day, usage, daily_final, final_elapsed=final_elapsed)
        if control.comparison_enabled:
            callbacks.write_comparison_report()

    try:
        recovery_pending = True
        previous_day = None
        capture_enabled = False
        while max_batches is None or totals["batches_executed"] < max_batches:
            try:
                control = controls.load()
            except (OSError, ValueError, TypeError) as exc:
                if not idle(f"INVALID_RUNTIME_CONTROL ({exc})"):
                    break
                continue
            day = current_est_platform_date()
            if not capture_enabled and control.rollout_phase >= 3 and control.daily_final_enabled:
                enable_daily_final_capture(ledger, day)
                capture_enabled = True
            if previous_day is not None and previous_day != day:
                if control.rollout_phase >= 3 and control.daily_final_enabled:
                    capture = run_daily_final(None, root, ledger, previous_day, datetime.now(UTC))
                    if not daily_final:
                        daily_final = {**capture, "state": "NO_SAFE_WINDOW"}
                closing_usage = official_quota.reconcile(previous_day, _job_os_usage(ledger, previous_day), control.budget)
                if not control.paused:
                    try:
                        open_session()
                        closing_usage.update(official_quota.closing_activity(auth, previous_day))
                    except (WorkerPoolBusyError, requests.RequestException):
                        pass
                _write_job_os_daily_report(root, ledger, previous_day, closing_usage,
                                          daily_final or {"state": "NO_SAFE_WINDOW"})
                daily_final = {}
                daily_final_tick = float("-inf")
                last_pc_rescue = float("-inf")
            previous_day = day
            if control.rotation != current_rotation:
                current_rotation = control.rotation
                rotation_waiting.clear()
            budget = control.budget
            local_usage = _job_os_usage(ledger, day)
            if not control.paused and auth is not None:
                official_quota.refresh(auth, day)
            usage = official_quota.reconcile(day, local_usage, budget)
            gate_key = (day, local_usage["total"])
            daily_balance = local_usage["api_remaining"]
            platform_floor = daily_balance is not None and daily_balance <= max(200, budget.daily_reserve)
            can_reconcile_cap = (not control.paused and not platform_floor
                                 and not budget.dispatch_allowance("S12", usage, set()))
            if can_reconcile_cap and recovery_pending:
                try:
                    _recover_job_os_inflight(ledger, runner, manager.list_jobs(), open_session)
                except WorkerPoolBusyError:
                    if not idle("WAITING_FOR_WORKER_POOL"):
                        break
                    continue
            if (can_reconcile_cap
                    and (last_cap_check is None or last_cap_check[:2] != gate_key
                         or time.monotonic() - last_cap_check[2] >= 300)
                    and not _job_os_inflight(ledger, manager.list_jobs())):
                last_cap_check = (*gate_key, time.monotonic())
                try:
                    open_session()
                    drained_at_cap = (local_usage["total"] if daily_balance is not None
                                      and local_usage["total"] >= budget.daily_hard_cap else None)
                    official_quota.refresh(auth, day, force=True, drained_local_total=drained_at_cap)
                    usage = official_quota.reconcile(day, local_usage, budget)
                except (WorkerPoolBusyError, requests.RequestException):
                    pass
            has_quota = budget.dispatch_allowance("S12", usage, set()) > 0
            if recovery_pending and has_quota and not control.paused:
                try:
                    _recover_job_os_inflight(ledger, runner, manager.list_jobs(), open_session)
                except WorkerPoolBusyError:
                    if not idle("WAITING_FOR_WORKER_POOL"):
                        break
                    continue
                recovery_pending = False
                recovered = manager.recover_running_jobs()
                if recovered:
                    remaining = manager.remaining_by_job()
                    resumed = []
                    for job in recovered:
                        try:
                            manager.start_job(job.job_id)
                        except ValueError:
                            continue
                        if remaining.get(job.job_id) == 0:
                            finish_job(job.job_id, budget.daily_hard_cap)
                        else:
                            resumed.append(job.job_id)
                    active_job_ids = tuple(resumed)
                if current_est_platform_date() != day:
                    continue

            now = datetime.now(UTC)
            submissions.expire(now)
            scheduled = submissions.next_due(now) if not control.paused else None
            if scheduled is not None:
                close_session()
                try:
                    lock_path = root / PLATFORM_LOCK_FILENAME
                    if scheduled["state"] == "QUEUED":
                        if not scheduled["reason"]:
                            _auto_confirm_stale_unobserved_blockers(ledger, runner, open_session, allow_zombie_cleanup=False)
                            close_session()
                        worker = exclusive_platform_worker(lock_path, ledger_path)
                    else:
                        worker = platform_worker_lock(lock_path)
                    with worker:
                        if controls.load().paused:
                            continue
                        publish_progress(control, usage, "SCHEDULED_SUBMISSION", force=True)
                        submission_client = BrainAuthSession(quota_observer=quota.observe_response)
                        try:
                            submission_client.authenticate()
                            submissions.advance(scheduled, submission_client, root)
                        finally:
                            submission_client.close(wait_for_monitors=True)
                except WorkerPoolBusyError as exc:
                    submissions.record(scheduled, scheduled["state"], f"WAITING_FOR_PLATFORM_DRAIN: {exc}", delay=60)
                except (BrainAuthenticationError, BiometricsRequiredError, requests.RequestException, OSError, ValueError) as exc:
                    submissions.record(scheduled, scheduled["state"], type(exc).__name__, delay=60)
                else:
                    continue
                finally:
                    close_session()
            if not control.paused and submissions.awaiting_readback():
                if not idle("WAITING_FOR_SUBMISSION_READBACK"):
                    break
                continue

            focus = None
            previous_handoff = priority_handoff
            if not control.paused:
                _unfreeze_frozen_pc_jobs_after_midnight(
                    manager, skip_hours=getattr(control, "pc_skip_hours_cst", (13, 15)),
                )
                focus, pc_job, priority_handoff = priority_scope(usage, control, allow_drain_probe=True)
                if pc_job is not None:
                    from wq_research_v2.job_os_exclusive_pc import run_managed_pc

                    close_session()
                    try:
                        with exclusive_platform_worker(root / PLATFORM_LOCK_FILENAME, ledger_path):
                            if controls.load().paused:
                                continue
                            set_active_jobs(())
                            active_job_id = active_region = None
                            exclusive_pc = {"job_id": pc_job.job_id, "state": "REFRESHING"}
                            publish_progress(control, usage, "EXCLUSIVE_PC", force=True)
                            receipt = run_managed_pc(manager, pc_job, root)
                            immediate_final = None
                            observed_ids = tuple(
                                aid for aid, obs in (receipt.get("observations") or {}).items()
                                if isinstance(obs, dict) and obs.get("pc") is not None
                            )
                            if observed_ids and control.rollout_phase >= 3 and control.daily_final_enabled:
                                now_utc = datetime.now(UTC)
                                if is_safe_check_window(now_utc) and current_est_platform_date(now_utc) == day:
                                    final_deadline = min(
                                        next_ny_rollover(now_utc) - timedelta(minutes=10),
                                        now_utc + timedelta(seconds=180),
                                    )
                                    if final_deadline > now_utc:
                                        pc_session = BrainAuthSession(quota_observer=quota.observe_response)
                                        try:
                                            pc_session.authenticate()
                                            immediate_final = run_daily_final(
                                                pc_session, root, ledger, day, final_deadline, alpha_ids=observed_ids,
                                            )
                                        except (requests.RequestException, OSError, ValueError) as exc:
                                            immediate_final = {"state": "PENDING", "reason": type(exc).__name__}
                                        finally:
                                            pc_session.close(wait_for_monitors=True)
                                else:
                                    pc_session = BrainAuthSession(quota_observer=quota.observe_response)
                                    try:
                                        pc_session.authenticate()
                                        immediate_final = tag_observed_pc_alphas(
                                            pc_session, root, ledger, day, observed_ids,
                                            deadline=now_utc + timedelta(seconds=max(180, min(600, 15 * len(observed_ids)))),
                                        )
                                    except (requests.RequestException, OSError, ValueError) as exc:
                                        immediate_final = {
                                            "state": "DEFERRED_OUTSIDE_CHECK_WINDOW",
                                            "alpha_ids": list(observed_ids),
                                            "reason": type(exc).__name__,
                                        }
                                    finally:
                                        pc_session.close(wait_for_monitors=True)
                            exclusive_pc = {"job_id": pc_job.job_id, "state": manager.get_job(pc_job.job_id).state,
                                            "receipt": receipt}
                            if immediate_final is not None:
                                exclusive_pc["final"] = immediate_final
                    except WorkerPoolBusyError as exc:
                        defer_pc(pc_job.job_id, "WAITING_FOR_PLATFORM_DRAIN", str(exc))
                    except (requests.RequestException, OSError, ValueError) as exc:
                        pc_state = manager.get_job(pc_job.job_id).state
                        if pc_state in ("PENDING", "RUNNING"):
                            defer_pc(pc_job.job_id, "PC_PENDING", type(exc).__name__)
                        else:
                            exclusive_pc = {"job_id": pc_job.job_id, "state": pc_state, "detail": type(exc).__name__}
                    else:
                        publish_progress(control, usage, "EXCLUSIVE_PC", force=True)
                        continue
                    focus, _, priority_handoff = priority_scope(usage, control)

            if control.paused or not has_quota:
                state = "PAUSED" if control.paused else "SLEEP_UNTIL_NY_ROLLOVER"
                paid_budget_confirmed = usage["quota_source"] == "platform_daily_remaining"
                if can_reconcile_cap and not paid_budget_confirmed and not usage.get("official_activity_fresh"):
                    state = "WAITING_FOR_QUOTA_EVIDENCE"
                if not control.paused and state != "WAITING_FOR_QUOTA_EVIDENCE":
                    platform_goal = (paid_budget_confirmed or (usage["official_activity_fresh"]
                                     and usage["official_activity"] >= budget.daily_hard_cap))
                    close_out(day, usage, control, platform_limit_confirmed=platform_floor or platform_goal)
                    if daily_final.get("state") == "WAITING_FOR_DAILY_LIMIT":
                        state = "WAITING_FOR_DAILY_LIMIT"
                close_session()
                publish_progress(control, usage, state, force=last_state != state)
                if not idle(state):
                    break
                continue

            if control.rollout_phase >= 2 and time.monotonic() - last_pc_rescue >= 60:
                callbacks.enqueue_pc_rescues(day, budget.daily_hard_cap)
                last_pc_rescue = time.monotonic()
            if control.rollout_phase >= 2 and region_order in ROLLING_REGION_ORDERS:
                refreshed = refresh_rotation_pending(manager, root, control.rotation)
                if refreshed:
                    last_refill = float("-inf")
            if control.rollout_phase >= 2 and region_order in ROLLING_REGION_ORDERS and time.monotonic() - last_refill >= 60:
                try:
                    refill_status = refill_queue(
                        manager, root, region_order, ledger, daily_hard_cap=budget.daily_hard_cap,
                        rotation=control.rotation,
                        batch_size_fn=lambda region, _universe: control.effective_batch_size(region),
                        dataset_stopped=lambda region, universe, dataset: should_early_stop_dataset(
                            ledger, region=region, universe=universe, dataset_id=dataset,
                            min_completed=early_stop_min_sims, min_pos_sharpe=early_stop_min_pos_sharpe,
                        )[0],
                    )
                except (OSError, ValueError, KeyError, TypeError) as exc:
                    refill_status = {"blocked": str(exc)}
                last_refill = time.monotonic()
            pc_drain_waiting = (
                exclusive_pc.get("state") == "WAITING_FOR_PLATFORM_DRAIN"
                and any(
                    j.auto_pc and j.stage_band == "EXCLUSIVE_PC" and j.state == "PENDING"
                    for j in manager.list_jobs()
                )
            )
            dispatch_excluded = set(rotation_waiting)
            if pc_drain_waiting:
                all_jobs_now = manager.list_jobs()
                if any(
                    j.state in ("PENDING", "RUNNING") and j.stage_band in ("S12", "S34")
                    and j.region in region_order and j.region != "GLB" and j.job_id not in rotation_waiting
                    for j in all_jobs_now
                ):
                    dispatch_excluded.update(
                        j.job_id for j in all_jobs_now
                        if j.region == "GLB" and j.state in ("PENDING", "RUNNING")
                    )

            if control.multi_region_mix:
                mix_jobs = manager.pick_runnable_jobs_for_mix(
                    usage, budget, region_order, max_slots=control.max_slots, excluded=dispatch_excluded, only=focus,
                )
                if any(j.region == "GLB" for j in mix_jobs):
                    mix_jobs = [mix_jobs[0]] if mix_jobs[0].region == "GLB" else [j for j in mix_jobs if j.region != "GLB"]
            else:
                mix_jobs = []

            if len(mix_jobs) >= 2:
                started_mix = []
                for mjob in mix_jobs:
                    if mjob.state == "PENDING":
                        try:
                            mjob = manager.start_job(mjob.job_id)
                        except ValueError:
                            continue
                    started_mix.append(mjob)
                if len(started_mix) >= 2:
                    set_active_jobs(tuple(mjob.job_id for mjob in started_mix))
                    bands_mix = manager.runnable_bands(region_order, None, excluded=dispatch_excluded, only=focus)
                    total_win = 16 if max_batches is None else min(16, max_batches - totals["batches_executed"])
                    per_job_win = 1 if pc_drain_waiting else max(2, total_win // len(started_mix))
                    per_job_meta: list[tuple[Any, list[dict[str, Any]], list[int], int, int | None]] = []
                    for mjob in started_mix:
                        m_allow = budget.dispatch_allowance(mjob.stage_band, usage, bands_mix)
                        m_start = positions.get(mjob.job_id, 0)
                        m_win, m_idx, m_next, m_paused = _prepare_job_os_window(
                            runner, mjob, m_start, m_allow, per_job_win, batch_size, root,
                            early_stop_min_sims, early_stop_min_pos_sharpe, control.rotation,
                        )
                        if m_win is None:
                            if manager.get_job(mjob.job_id).state in ("PENDING", "RUNNING", "SUSPENDED"):
                                manager.freeze_job(mjob.job_id, "Invalid JobOS batch specification")
                            continue
                        if not m_win:
                            positions[mjob.job_id] = m_paused if m_paused is not None else m_next
                            if m_paused is not None:
                                rotation_waiting.add(mjob.job_id)
                            elif m_next == len(mjob.spec_paths):
                                finish_job(mjob.job_id, budget.daily_hard_cap)
                            continue
                        per_job_meta.append((mjob, m_win, m_idx, m_next, m_paused))

                    if per_job_meta:
                        interleaved: list[dict[str, Any]] = []
                        batch_to_job: dict[str, Any] = {}
                        max_len = max(len(item[1]) for item in per_job_meta)
                        for b_idx in range(max_len):
                            for mjob, m_win, _mi, _mn, _mp in per_job_meta:
                                if b_idx < len(m_win):
                                    entry = m_win[b_idx]
                                    interleaved.append(entry)
                                    batch_to_job[entry["batch_id"]] = mjob

                        eff_caps = dict(control.region_caps)
                        runner.semaphore.set_limits(control.max_slots, max_per_region=4, region_caps=eff_caps)
                        active_job_id = per_job_meta[0][0].job_id
                        active_region = per_job_meta[0][0].region
                        offered_mix = 0

                        running_mix_ids = {item[0].job_id for item in per_job_meta}

                        def mixed_dispatch_state(live_usage):
                            try:
                                latest = controls.load()
                            except (OSError, ValueError, TypeError):
                                return True, None
                            m_caps = dict(latest.region_caps)
                            runner.semaphore.set_limits(latest.max_slots, max_per_region=4, region_caps=m_caps)
                            if (
                                latest.paused
                                or submissions.next_due(datetime.now(UTC)) is not None
                                or current_est_platform_date() != day
                                or latest.multi_region_mix != control.multi_region_mix
                                or latest.batch_size != control.batch_size
                                or latest.region_batch_sizes != control.region_batch_sizes
                                or latest.rollout_phase != control.rollout_phase
                                or latest.rotation != control.rotation
                            ):
                                return True, None
                            target, _, _ = priority_scope(
                                live_usage,
                                latest,
                                allow_drain_probe=(runner.client is not None),
                                probe_session=lambda: None,
                            )
                            return target is not None and not running_mix_ids.issubset(target), target

                        def stop_dispatch_mix() -> bool:
                            return mixed_dispatch_state(usage)[0]

                        if stop_dispatch_mix():
                            continue
                        try:
                            open_session()
                            official_quota.refresh(auth, day)
                            usage = official_quota.reconcile(day, local_usage, budget)
                        except WorkerPoolBusyError:
                            publish_progress(control, usage, "WAITING_FOR_WORKER_POOL", force=last_state != "WAITING_FOR_WORKER_POOL")
                            if not idle("WAITING_FOR_WORKER_POOL"):
                                break
                            continue
                        publish_progress(control, usage, "RUNNING",
                                         force=last_state != "RUNNING" or priority_handoff != previous_handoff)
                        last_state = "RUNNING"

                        def guard_mix(batch_id: str, tasks: list[dict[str, Any]]) -> bool:
                            nonlocal offered_mix
                            with guard_lock:
                                b_job = batch_to_job.get(batch_id)
                                if b_job is None or manager.get_job(b_job.job_id).state != "RUNNING":
                                    return False
                                try:
                                    latest = controls.load().budget
                                except (OSError, ValueError, TypeError):
                                    return False
                                live = _job_os_usage(ledger, day)
                                outstanding_offers = max(0, local_usage["total"] + offered_mix - live["total"])
                                live["stage12" if b_job.stage_band == "S12" else "stage34"] += outstanding_offers
                                live = official_quota.reconcile(day, live, latest, offered=outstanding_offers)
                                stopped, current_focus = mixed_dispatch_state(live)
                                if stopped:
                                    return False
                                live_bands = manager.runnable_bands(
                                    region_order, None, excluded=dispatch_excluded, only=current_focus,
                                )
                                if latest.dispatch_allowance(b_job.stage_band, live, live_bands) < len(tasks):
                                    return False
                                offered_mix += len(tasks)
                                return True

                        def on_batch_complete_mix(bid: str, _reg: str, _n: int, res: dict[str, int], _elapsed: float) -> None:
                            if res.get("completed", 0) <= 0:
                                return
                            b_job = batch_to_job.get(bid)
                            if b_job is not None and b_job.sim_mode == "FULL":
                                try:
                                    callbacks.enqueue_auto_pc_for_batch(b_job, bid, daily_hard_cap=budget.daily_hard_cap)
                                except Exception:
                                    pass

                        summary = runner.run_continuous_rolling_batches(
                            interleaved,
                            batch_size=control.batch_size,
                            region_batch_sizes=control.region_batch_sizes,
                            should_stop=stop_dispatch_mix,
                            pre_post_guard=guard_mix,
                            on_batch_complete=on_batch_complete_mix,
                        )
                        totals["batches_executed"] += summary["batches_done"]
                        totals["total_completed"] += summary["completed"]
                        totals["total_unobserved"] += summary["unobserved"]
                        if summary["errors"]:
                            _recover_job_os_inflight(ledger, runner, [item[0] for item in per_job_meta], open_session)
                        for mjob, m_win, m_idx, m_next, m_paused in per_job_meta:
                            positions[mjob.job_id] = next((
                                index for prepared, index in zip(m_win, m_idx)
                                if prepared["partial"] or any(
                                    ledger.get_task_status(task["task_id"]) == "QUEUED" for task in prepared["tasks"]
                                )
                            ), m_next)
                            if m_paused is not None:
                                positions[mjob.job_id] = min(m_paused, positions[mjob.job_id])
                            if positions[mjob.job_id] == len(mjob.spec_paths):
                                finish_job(mjob.job_id, budget.daily_hard_cap)
                        if not summary["batches_done"] and not stop_dispatch_mix():
                            if not idle("DISPATCH_DEFERRED"):
                                break
                        continue

            job = manager.pick_next_runnable_job(usage, budget, region_order, active_region=active_region,
                                                 excluded=dispatch_excluded, only=focus)
            if job is None:
                publish_progress(control, usage, "WAITING_FOR_JOB", force=last_state != "WAITING_FOR_JOB")
                if not idle("WAITING_FOR_JOB"):
                    break
                continue
            if runner.slot_weight_for_region(job.region) > control.max_slots:
                publish_progress(control, usage, "WAITING_FOR_SLOTS", force=last_state != "WAITING_FOR_SLOTS")
                if not idle("WAITING_FOR_SLOTS"):
                    break
                continue
            if job.state == "PENDING":
                try:
                    job = manager.start_job(job.job_id)
                except ValueError:
                    continue
            set_active_jobs((job.job_id,))
            active_job_id = job.job_id
            active_region = job.region
            bands = manager.runnable_bands(region_order, active_region, excluded=dispatch_excluded, only=focus)
            allowance = budget.dispatch_allowance(job.stage_band, usage, bands)
            window_size = 1 if pc_drain_waiting else (16 if max_batches is None else min(16, max_batches - totals["batches_executed"]))
            start = positions.get(job.job_id, 0)
            window, indices, next_index, first_paused = _prepare_job_os_window(
                runner, job, start, allowance, window_size, batch_size, root,
                early_stop_min_sims, early_stop_min_pos_sharpe, control.rotation,
            )
            if window is None:
                if manager.get_job(job.job_id).state in ("PENDING", "RUNNING", "SUSPENDED"):
                    manager.freeze_job(job.job_id, "Invalid JobOS batch specification")
                continue
            if not window:
                positions[job.job_id] = first_paused if first_paused is not None else next_index
                if first_paused is not None:
                    rotation_waiting.add(job.job_id)
                elif next_index == len(job.spec_paths):
                    finish_job(job.job_id, budget.daily_hard_cap)
                continue

            offered = 0

            def single_dispatch_state(live_usage):
                try:
                    latest = controls.load()
                except (OSError, ValueError, TypeError):
                    return True, None
                runner.semaphore.set_limits(latest.max_slots, max_per_region=4, region_caps=latest.region_caps)
                if (
                    latest.paused or current_est_platform_date() != day
                    or submissions.next_due(datetime.now(UTC)) is not None
                    or runner.slot_weight_for_region(job.region) > latest.max_slots
                ):
                    return True, None
                current_focus, _, _ = priority_scope(
                    live_usage,
                    latest,
                    allow_drain_probe=(runner.client is not None),
                    probe_session=lambda: None,
                )
                chosen = manager.pick_next_runnable_job(live_usage, latest.budget, region_order, active_region=active_region,
                                                         excluded=dispatch_excluded, only=current_focus)
                return (latest.rollout_phase != control.rollout_phase or latest.rotation != control.rotation
                        or latest.multi_region_mix != control.multi_region_mix
                        or latest.batch_size != control.batch_size
                        or latest.region_batch_sizes != control.region_batch_sizes
                        or chosen is None or chosen.job_id != job.job_id
                        or chosen.state != "RUNNING"), current_focus

            def stop_dispatch() -> bool:
                return single_dispatch_state(usage)[0]

            if stop_dispatch():
                continue
            try:
                open_session()
                official_quota.refresh(auth, day)
                usage = official_quota.reconcile(day, local_usage, budget)
            except WorkerPoolBusyError:
                publish_progress(control, usage, "WAITING_FOR_WORKER_POOL", force=last_state != "WAITING_FOR_WORKER_POOL")
                if not idle("WAITING_FOR_WORKER_POOL"):
                    break
                continue
            publish_progress(control, usage, "RUNNING",
                             force=last_state != "RUNNING" or priority_handoff != previous_handoff)
            last_state = "RUNNING"

            def guard(_batch_id: str, tasks: list[dict[str, Any]]) -> bool:
                nonlocal offered
                with guard_lock:
                    try:
                        latest = controls.load().budget
                    except (OSError, ValueError, TypeError):
                        return False
                    live = _job_os_usage(ledger, day)
                    # Offered items may still be between this guard and their durable SUBMITTED rows.
                    outstanding_offers = max(0, local_usage["total"] + offered - live["total"])
                    live["stage12" if job.stage_band == "S12" else "stage34"] += outstanding_offers
                    live = official_quota.reconcile(day, live, latest, offered=outstanding_offers)
                    stopped, current_focus = single_dispatch_state(live)
                    if stopped:
                        return False
                    live_bands = manager.runnable_bands(region_order, active_region, excluded=dispatch_excluded, only=current_focus)
                    if latest.dispatch_allowance(job.stage_band, live, live_bands) < len(tasks):
                        return False
                    offered += len(tasks)
                    return True

            def on_batch_complete_single(bid: str, _reg: str, _n: int, res: dict[str, int], _elapsed: float) -> None:
                if res.get("completed", 0) <= 0:
                    return
                if job.sim_mode == "FULL":
                    try:
                        callbacks.enqueue_auto_pc_for_batch(job, bid, daily_hard_cap=budget.daily_hard_cap)
                    except Exception:
                        pass

            summary = runner.run_continuous_rolling_batches(
                window,
                batch_size=control.batch_size,
                region_batch_sizes=control.region_batch_sizes,
                should_stop=stop_dispatch,
                pre_post_guard=guard,
                on_batch_complete=on_batch_complete_single,
            )
            totals["batches_executed"] += summary["batches_done"]
            totals["total_completed"] += summary["completed"]
            totals["total_unobserved"] += summary["unobserved"]
            if summary["errors"]:
                _recover_job_os_inflight(ledger, runner, [job], open_session)
            positions[job.job_id] = next((
                index for prepared, index in zip(window, indices)
                if prepared["partial"] or any(
                    ledger.get_task_status(task["task_id"]) == "QUEUED" for task in prepared["tasks"]
                )
            ), next_index)
            if first_paused is not None:
                positions[job.job_id] = min(first_paused, positions[job.job_id])
            if positions[job.job_id] == len(job.spec_paths):
                if stop_dispatch() or budget.dispatch_allowance("S12", _job_os_usage(ledger, day), set()) == 0:
                    close_session()
                finish_job(job.job_id, budget.daily_hard_cap)
            if not summary["batches_done"] and not stop_dispatch():
                if not idle("DISPATCH_DEFERRED"):
                    break
        return totals
    finally:
        close_session()
        ledger.close()


def _write_job_os_daily_report(root: Path, ledger: LedgerStore, day: str, usage: dict, decision: dict,
                               *, final_elapsed: float = 0.0) -> None:
    start = date.fromisoformat(day)
    start_utc_dt = datetime.combine(start, day_time.min, NY_TZ).astimezone(UTC)
    end_utc_dt = datetime.combine(start + timedelta(days=1), day_time.min, NY_TZ).astimezone(UTC)
    lo = start_utc_dt.isoformat()
    hi = end_utc_dt.isoformat()
    outcomes = dict(ledger._conn.execute("""
        SELECT t.status, count(*) FROM sim_tasks t
        WHERE t.submitted_at_utc>=? AND t.submitted_at_utc<?
          AND EXISTS (SELECT 1 FROM managed_jobs j WHERE j.sim_mode=t.simulation_mode
                     AND t.batch_id >= j.batch_prefix
                     AND t.batch_id < substr(j.batch_prefix,1,length(j.batch_prefix)-1)
                                      || char(unicode(substr(j.batch_prefix,-1))+1))
        GROUP BY t.status
    """, (lo, hi)))
    drain_confirmed_unobserved = 0
    unconfirmed_unobserved = 0
    for (error_reason,) in ledger._conn.execute("""
        SELECT t.error_reason FROM sim_tasks t
        WHERE t.submitted_at_utc>=? AND t.submitted_at_utc<?
          AND t.status='RESULTS_UNOBSERVED'
          AND EXISTS (SELECT 1 FROM managed_jobs j WHERE j.sim_mode=t.simulation_mode
                     AND t.batch_id >= j.batch_prefix
                     AND t.batch_id < substr(j.batch_prefix,1,length(j.batch_prefix)-1)
                                      || char(unicode(substr(j.batch_prefix,-1))+1))
    """, (lo, hi)):
        reason = str(error_reason or "")
        if reason.startswith(DRAIN_CONFIRMED_PREFIX):
            drain_confirmed_unobserved += 1
        elif (
            reason.startswith(JOB_OS_COMPLETION_UNCONFIRMED)
            or reason == "JobOS restart: platform completion unconfirmed"
        ):
            unconfirmed_unobserved += 1
    sql_lo = (start_utc_dt - timedelta(days=1)).date().isoformat()
    sql_hi = (end_utc_dt + timedelta(days=2)).date().isoformat()
    big4_quick = 0
    big4_full = 0
    other_total = 0
    for region_raw, status, completed_at in ledger._conn.execute("""
        SELECT UPPER(region), status, completed_at_utc
        FROM sim_tasks
        WHERE delay = 1
          AND status IN ('COMPLETED_QUICK', 'COMPLETED_FULL')
          AND completed_at_utc IS NOT NULL
          AND completed_at_utc >= ?
          AND completed_at_utc < ?
    """, (sql_lo, sql_hi)):
        raw_ts = str(completed_at or "").strip()
        if not raw_ts:
            continue
        if raw_ts.endswith("Z"):
            raw_ts = raw_ts[:-1] + "+00:00"
        try:
            comp_dt = datetime.fromisoformat(raw_ts)
        except ValueError:
            continue
        if comp_dt.tzinfo is None:
            comp_dt = comp_dt.replace(tzinfo=UTC)
        else:
            comp_dt = comp_dt.astimezone(UTC)
        if not (start_utc_dt <= comp_dt < end_utc_dt):
            continue
        reg = str(region_raw or "").upper()
        if reg in BIG4_REGION_SET:
            if status == "COMPLETED_FULL":
                big4_full += 1
            else:
                big4_quick += 1
        else:
            other_total += 1
    big4_total = big4_quick + big4_full
    completed_on_ny_day = {
        "big4_quick": big4_quick,
        "big4_full": big4_full,
        "big4_total": big4_total,
        "other_total": other_total,
        "all_total": big4_total + other_total,
    }
    useful = decision.get("new_useful", 0)
    activity = usage.get("official_activity")
    full = outcomes.get("COMPLETED_FULL", 0)
    attempted = sum(outcomes.values())
    unobserved = outcomes.get("RESULTS_UNOBSERVED", 0)
    reconciliation = {
        "drain_confirmed_unobserved": drain_confirmed_unobserved,
        "unconfirmed_unobserved": unconfirmed_unobserved,
        "other_unobserved": max(0, unobserved - drain_confirmed_unobserved - unconfirmed_unobserved),
    }
    reports = root / "job_reports" / "daily"
    reports.mkdir(parents=True, exist_ok=True)
    previous = reports / f"{day}.json"
    previous_elapsed = json.loads(previous.read_text(encoding="utf-8")).get("metrics", {}).get("final_elapsed_seconds", 0) if previous.is_file() else 0
    metrics = {"useful_per_1000_activity": round(useful * 1000 / activity, 4) if activity and usage.get("official_activity_fresh") else None,
               "useful_per_100_full": round(useful * 100 / full, 4) if full else None,
               "unobserved_rate_percent": round(unobserved * 100 / attempted, 4) if attempted else None,
               "final_elapsed_seconds": round(previous_elapsed + final_elapsed, 3)}
    summary = {
        "ny_day": day,
        "usage": usage,
        "outcomes": outcomes,
        "reconciliation": reconciliation,
        "completed_on_ny_day": completed_on_ny_day,
        "final": decision,
        "metrics": metrics,
    }
    lines = [f"# JobOS RA 日结 {day}", "", "| 项目 | 实测 |", "|---|---:|"]
    values = {"官方活动": activity, "台账发单": usage.get("local_total", usage["total"]),
              "官方活动观测时间 UTC": usage.get("official_activity_observed_at_utc"),
              "平台日余额": usage.get("api_remaining"), "有效 QUICK": outcomes.get("COMPLETED_QUICK", 0),
              "有效 FULL": full, "未观测": unobserved,
              "排空已确认未观测（非策略失败）": drain_confirmed_unobserved,
              "排空未确认未观测（阻塞终检）": unconfirmed_unobserved,
              "未观测率 (%)": metrics["unobserved_rate_percent"],
              "实际完成（四区 QUICK）": big4_quick,
              "实际完成（四区 FULL）": big4_full,
              "实际完成（四区合计）": big4_total,
              "实际完成（非四区合计）": other_total,
              "实际完成（全区合计）": completed_on_ny_day["all_total"],
              "终检耗时 (秒)": metrics["final_elapsed_seconds"], "新增独立 Useful": useful,
              "同簇升级": decision.get("same_cluster_upgrades", 0), "PC 待优化": decision.get("pc_rescue", 0),
              "同簇备选": decision.get("cluster_reserve", 0), "终检候选": decision.get("candidates"),
              "待判": decision.get("pending"),
              "终检状态": decision.get("state"), "每千活动新增 Useful": metrics["useful_per_1000_activity"],
              "每百 FULL 新增 Useful": metrics["useful_per_100_full"]}
    lines.extend(f"| {key} | {value if value is not None else '待观测'} |" for key, value in values.items())
    for heading, counts in (("终检分类", decision.get("states")), ("失败与待判原因", decision.get("reasons"))):
        if counts:
            lines.extend(("", f"## {heading}", "", "| 项目 | 数量 |", "|---|---:|"))
            for key, count in sorted(counts.items(), key=lambda item: (-item[1], item[0])):
                label = key.replace("|", r"\|").replace("\n", " ")
                lines.append(f"| {label} | {count} |")
    for suffix, contents in (("json", json.dumps(summary, ensure_ascii=False, indent=2)), ("md", "\n".join(lines))):
        path = reports / f"{day}.{suffix}"
        temporary = path.with_suffix(f".{suffix}.tmp")
        temporary.write_text(contents + "\n", encoding="utf-8")
        temporary.replace(path)


def _prepare_job_os_window(
    runner: SimRunner, job: Any, start: int, allowance: int, window_size: int, batch_size: int,
    root: Path, early_stop_min_sims: int, early_stop_min_pos_sharpe: float, rotation: Any,
) -> tuple[list[dict[str, Any]] | None, list[int], int, int | None]:
    from wq_research_v2.job_os_manager import read_job_spec
    from wq_research_v2.multiday_queue import blocked_rotation_task, load_field_metadata, validated_categories

    prepared, indices = [], []
    index = start
    first_paused = None
    rules = rotation.for_scope(job.region, job.universe)
    profile = get_d1_profile(job.region, universe=job.universe)
    while index < len(job.spec_paths) and allowance and len(prepared) < window_size:
        path = Path(job.spec_paths[index])
        try:
            if index == start:
                field_meta = load_field_metadata(root, job.region, job.universe)
                fields = {key: row.category_id for key, row in field_meta.items()}
            spec = _validate_normal_spec(read_job_spec(job, path), path, [job.region], batch_size)
            if spec["universe"] != job.universe or spec["simulation_mode"] != job.sim_mode:
                raise ValueError("batch differs from its managed job coordinates or mode")
            paused_ids = set()
            for offset, item in enumerate(spec["items"]):
                settings = {**spec["settings"], **item.get("settings_override", {})}
                if type(settings["delay"]) is not int:
                    raise ValueError("delay requires an integer")
                if job.stage_band == "S12" and (
                    settings.get("decay") != 0 or settings.get("neutralization") != "SUBINDUSTRY"
                ):
                    raise ValueError("stage 1-2 requires decay=0 and SUBINDUSTRY neutralization")
                report = runner.validator.validate(item["expression"], settings)
                validated_categories(item["expression"], fields, settings, validator=runner.validator, report=report)
                if job.stage_band == "S34" and settings.get("maxTrade") != "ON":
                    raise ValueError("stage 3-4 requires maxTrade=ON")
                if profile["require_max_trade"] and settings.get("maxTrade") != "ON":
                    raise ValueError(f"{job.region} requires maxTrade=ON")
                if profile["forbid_hump"] and "hump" in report.operators_used:
                    raise ValueError(f"{job.region} forbids hump")
                if settings.get("neutralization") in profile["forbidden_neutralizations"]:
                    raise ValueError(f"{job.region}/{job.universe} forbids {settings['neutralization']} neutralization")
                if blocked_rotation_task(rules, {**item, "dataset_id": item.get("dataset_id") or spec["dataset_id"]},
                                         runner.validator, settings, field_metadata=field_meta, report=report):
                    paused_ids.add(f"{spec['batch_id']}-{offset:03d}")
        except (OSError, KeyError, ValueError, SyntaxError) as exc:
            print(f"[JOB-OS] Freezing {job.job_id}: {path.name}: {exc}", flush=True)
            return None, [], index, first_paused

        batch_id, tasks, _ = runner.prepare_batch_tasks(spec, simulation_mode=job.sim_mode, resume_queued=True)
        if tasks and job.stage_band == "S12" and should_early_stop_dataset(
            runner.ledger, region=job.region, universe=job.universe, dataset_id=spec["dataset_id"],
            min_completed=early_stop_min_sims, min_pos_sharpe=early_stop_min_pos_sharpe,
        )[0]:
            for task in tasks:
                task.update(status="BLACKLIST_SKIPPED", error_reason="JobOS dataset early stop")
                runner.ledger.upsert_sim_task(task)
            tasks = []
        if any(task["task_id"] in paused_ids for task in tasks):
            first_paused = index if first_paused is None else first_paused
            tasks = [task for task in tasks if task["task_id"] not in paused_ids]
        index += 1
        if tasks:
            selected = tasks[:allowance]
            prepared.append({
                "batch_id": batch_id, "region": job.region, "tasks": selected, "partial": len(tasks) > len(selected),
            })
            indices.append(index - 1)
            allowance -= len(selected)
    return prepared, indices, index, first_paused


def main(argv: Optional[list[str]] = None) -> int:
    p = argparse.ArgumentParser(description="Low-memory D1-Only RA multi-market production daemon")
    p.add_argument(
        "--region",
        default=None,
        help="Comma-separated ordered region(s); default high-Base institutional heavyweights first",
    )
    p.add_argument("--slots", type=int, default=4, help="Global concurrent multi-sim threads (2-4 recommended; max 8)")
    p.add_argument("--max-per-region", type=int, default=2, help="Default max concurrent multi-sim threads per region")
    p.add_argument("--region-caps", default="", help="Optional per-region slot overrides, e.g. EUR:1,USA:3")
    p.add_argument("--post-stagger", type=float, default=2.0, help="Min seconds between POST /simulations across threads to prevent burst 429")
    p.add_argument("--batch-size", type=int, default=8, help="Children per multi-sim (Gold max=8)")
    p.add_argument("--mode", default="FULL", choices=["FULL", "QUICK"], help="Stage 3+ simulation mode (default FULL)")
    p.add_argument("--stage12-mode", default=None, choices=["FULL", "QUICK"], help="Optional Stage 1-2 simulation mode (e.g. QUICK for next wave while Stage 3 stays FULL)")
    p.add_argument("--template-ratio", default="5:5", choices=["5:5", "8:2"], help="Stage 1-2 Admin:Top100 template ratio (default 5:5; switch to 8:2 after validation)")
    p.add_argument("--goal-config", default="", help="Optional path to goal/run_config.json to load direction defaults")
    p.add_argument("--daily-target", type=int, default=4500)
    p.add_argument("--alpha0-switch-threshold", type=int, default=4500, help="Finish this many NORMAL sims first (slight overshoot OK), then switch to UNUSED_ALPHA0 exempt fields")
    p.add_argument("--track-name", default="multi_region_matrix_v2", help="Formal track ID printed in logs for 1-to-1 log tracking")
    p.add_argument("--max-batches", type=int, default=None)
    p.add_argument("--only-free-alpha0", action="store_true")
    p.add_argument("--normal-spec-dir", type=Path, help="Directory of NORMAL D1 batch JSON files")
    p.add_argument("--alpha0-spec-dir", type=Path, help="Directory of UNUSED_ALPHA0 D1 batch JSON files")
    p.add_argument("--external-only", action="store_true", help="Run only specs from --normal-spec-dir / --alpha0-spec-dir without built-in campaigns")
    p.add_argument("--round-robin-waves", type=int, default=1, help="Waves per campaign before rotating to next market (0=sequential)")
    p.add_argument("--early-stop-sims", type=int, default=48, help="Min completed sims before auto-stopping a dead dataset (0=disable)")
    p.add_argument("--early-stop-sharpe", type=float, default=0.80, help="Min POSITIVE Sharpe threshold for early-stop hit detection")
    p.add_argument("--prune-jaccard", type=float, default=0.78, help="Max token Jaccard similarity before pruning redundant seeds")
    p.add_argument("--prune-max-per-field", type=int, default=2, help="Max promoted seeds kept per (region, dataset, field)")
    p.add_argument("--prune-max-per-dataset", type=int, default=6, help="Max promoted seeds kept per (region, dataset)")
    p.add_argument("--api-remaining-floor", type=int, default=80, help="Stop NORMAL when live /simulations remaining <= this floor")
    p.add_argument("--alpha0-on-quota-exhausted", action="store_true", help="Switch to FREE Alphas=0 Stage 1-2 queue once NORMAL hits daily_target or api-remaining-floor")
    p.add_argument("--loop", action="store_true", help="Continuously loop across EST platform days")
    scheduler = p.add_mutually_exclusive_group()
    scheduler.add_argument("--job-os", action="store_true", help="Enable the managed multi-day scheduler")
    scheduler.add_argument("--legacy-loop", action="store_true", help="Use the original RA loop")
    p.add_argument("--job-os-dir", type=Path, help="JobOS control, metadata and report directory")
    p.add_argument("--job-os-ledger", type=Path, default=LEDGER_DB_PATH, help="SQLite ledger used by JobOS")
    args = p.parse_args(argv)
    if not args.legacy_loop and (args.job_os or args.job_os_dir is not None):
        from wq_research_v2.multiday_queue import DEFAULT_REGION_ORDER, ROLLING_REGION_ORDERS

        order = tuple(region.strip().upper() for region in args.region.split(",")) if args.region else DEFAULT_REGION_ORDER
        if order not in ROLLING_REGION_ORDERS:
            p.error("JobOS requires EUR,USA,GBR,IND,ASI (or Big4 EUR,USA,GLB,ASI / EUR,USA,ASI) with optional explicit GLB")
        if not 1 <= args.batch_size <= 8:
            p.error("JobOS requires --batch-size in 1..8")
        if args.normal_spec_dir or args.alpha0_spec_dir or args.only_free_alpha0:
            p.error("JobOS takes NORMAL batch paths from its registered jobs")
        result = run_job_os_loop(
            args.job_os_dir or args.job_os_ledger.parent / "job_os", args.job_os_ledger,
            region_order=order, batch_size=args.batch_size, max_batches=args.max_batches,
            post_stagger_sec=args.post_stagger, early_stop_min_sims=args.early_stop_sims,
            early_stop_min_pos_sharpe=args.early_stop_sharpe,
        )
        print("[JOB-OS] Pass finished:", json.dumps(result), flush=True)
        return 0
    if args.normal_spec_dir is not None and (
        args.only_free_alpha0 or not args.normal_spec_dir.is_dir()
    ):
        p.error("--normal-spec-dir must exist and requires the NORMAL queue")
    if args.alpha0_spec_dir is not None and not args.alpha0_spec_dir.is_dir():
        p.error("--alpha0-spec-dir must exist")
    if args.external_only and args.normal_spec_dir is None and args.alpha0_spec_dir is None:
        p.error("--external-only requires --normal-spec-dir and/or --alpha0-spec-dir")

    reg_list = [r.strip().upper() for r in (args.region or ",".join(HIGH_BASE_MULTI_MARKET_ORDER)).split(",") if r.strip()]
    reg_caps = parse_region_caps(args.region_caps)
    p_cfg = PruningConfig(
        jaccard_max=args.prune_jaccard,
        max_per_field=args.prune_max_per_field,
        max_per_dataset=args.prune_max_per_dataset,
    )
    from wq_research_v2.runtime_control import DEFAULT_CONTROL_PATH, PLATFORM_LOCK_FILENAME, platform_worker_lock

    while True:
        with platform_worker_lock(DEFAULT_CONTROL_PATH.parent / PLATFORM_LOCK_FILENAME):
            res = run_ra_production_loop(
                regions=reg_list,
                max_slots=args.slots,
                max_per_region=args.max_per_region,
                region_caps=reg_caps,
                post_stagger_sec=args.post_stagger,
                batch_size=args.batch_size,
                simulation_mode=args.mode,
                stage12_simulation_mode=args.stage12_mode,
                template_ratio=args.template_ratio,
                daily_target=args.daily_target,
                alpha0_switch_threshold=args.alpha0_switch_threshold,
                track_name=args.track_name,
                max_batches=args.max_batches,
                only_free_alpha0=args.only_free_alpha0,
                round_robin_waves=args.round_robin_waves,
                early_stop_min_sims=args.early_stop_sims,
                early_stop_min_pos_sharpe=args.early_stop_sharpe,
                pruning_config=p_cfg,
                normal_spec_dir=args.normal_spec_dir,
                alpha0_spec_dir=args.alpha0_spec_dir,
                external_only=args.external_only,
                api_remaining_floor=args.api_remaining_floor,
                allow_alpha0_below_floor=args.alpha0_on_quota_exhausted,
            )
        print("[RA-DAEMON] Pass finished:", json.dumps(res), flush=True)
        if not args.loop or args.max_batches is not None:
            return 0
        time.sleep(300)


if __name__ == "__main__":
    raise SystemExit(main())
