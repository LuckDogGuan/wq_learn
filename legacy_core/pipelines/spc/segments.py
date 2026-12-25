"""Local 14-segment coverage and scoring-hygiene auditor for WorldQuant BRAIN SPC."""
from __future__ import annotations

import json
from collections import Counter, defaultdict
from typing import Any

from legacy_core.pipelines.spc.maintain_spc import STABLE, base_strategy_name

SPC_REGIONS: tuple[str, ...] = ("AMER", "EMEA", "APAC")
SPC_SECTORS: tuple[str, ...] = (
    "Information Technology",
    "Health Care",
    "Financials",
    "Consumer Discretionary",
    "Communication Services",
    "Industrials",
    "Consumer Staples",
    "Energy",
    "Materials",
    "Utilities",
    "Real Estate",
)
SPC_14_SEGMENTS: tuple[str, ...] = SPC_REGIONS + SPC_SECTORS
SEGMENT_CONTRIBUTION_THRESHOLD: float = 0.10
MIN_REQUIRED_SEGMENTS: int = 5
MAX_ACTIVE_PROMPTS: int = 50

MIC_TO_REGION: dict[str, str] = {
    "XNAS": "AMER",
    "XNYS": "AMER",
    "XNGS": "AMER",
    "XNMS": "AMER",
    "XNCM": "AMER",
    "XTSE": "AMER",
    "XMEX": "AMER",
    "BVMF": "AMER",
    "XLON": "EMEA",
    "XETR": "EMEA",
    "XPAR": "EMEA",
    "XSWX": "EMEA",
    "XAMS": "EMEA",
    "XMAD": "EMEA",
    "XMIL": "EMEA",
    "XCSE": "EMEA",
    "XHEL": "EMEA",
    "XSTO": "EMEA",
    "XBRU": "EMEA",
    "XDUB": "EMEA",
    "XOSL": "EMEA",
    "XWBO": "EMEA",
    "XJSE": "EMEA",
    "XTAE": "EMEA",
    "XTKS": "APAC",
    "XHKG": "APAC",
    "XKRX": "APAC",
    "XTAI": "APAC",
    "XASX": "APAC",
    "XSES": "APAC",
    "XSHG": "APAC",
    "XSHE": "APAC",
    "XNSE": "APAC",
    "XBOM": "APAC",
}

ISIN_TO_SECTOR: dict[str, str] = {
    # Australia
    "AU000000BHP4": "Materials",
    "AU000000CBA7": "Financials",
    "AU000000CSL8": "Health Care",
    # Switzerland
    "CH0038863350": "Consumer Staples",
    "CH0012005267": "Health Care",
    "CH0012032048": "Health Care",
    "CH1499059983": "Health Care",
    "CH0244767585": "Financials",
    # China / Hong Kong
    "CNE1000003W8": "Energy",
    "CNE1000002H1": "Financials",
    "CNE100000296": "Consumer Discretionary",
    "CNE1000003G1": "Financials",
    "CNE1000003X6": "Financials",
    "HK0002007356": "Utilities",
    "HK0012000102": "Real Estate",
    "HK0016000132": "Real Estate",
    "HK0388045442": "Financials",
    "HK0823032773": "Real Estate",
    "HK0883013259": "Energy",
    "HK0941009539": "Communication Services",
    "HK0000069689": "Financials",
    "KYG017191142": "Consumer Discretionary",
    "KYG2177B1014": "Real Estate",
    "KYG596691041": "Consumer Discretionary",
    "KYG8208B1014": "Consumer Discretionary",
    "KYG875721634": "Communication Services",
    "KYG9830T1067": "Information Technology",
    # Germany
    "DE0008404005": "Financials",
    "DE000BASF111": "Materials",
    "DE0005557508": "Communication Services",
    "DE0007100000": "Consumer Discretionary",
    "DE0007164600": "Information Technology",
    "DE0007236101": "Industrials",
    "DE0007664039": "Consumer Discretionary",
    # Denmark
    "DK0062498333": "Health Care",
    # Spain
    "ES0144580Y14": "Utilities",
    "ES0148396007": "Consumer Discretionary",
    "ES0113900J37": "Financials",
    # Finland
    "FI0009000681": "Information Technology",
    # France
    "FR0000120073": "Materials",
    "FR0000131104": "Financials",
    "FR0000121014": "Consumer Discretionary",
    "FR0000120321": "Consumer Staples",
    "FR0000120578": "Health Care",
    "FR0000121972": "Industrials",
    "FR0000120271": "Energy",
    # United Kingdom
    "GB0001367019": "Real Estate",
    "GB0009895292": "Health Care",
    "GB0002634946": "Industrials",
    "GB0031348658": "Financials",
    "GB0002875804": "Consumer Staples",
    "GB0007980591": "Energy",
    "GB00BD6K4575": "Consumer Discretionary",
    "GB0002374006": "Consumer Staples",
    "GB00BN7SWP63": "Health Care",
    "GB0005405286": "Financials",
    "GB0008706128": "Financials",
    "GB00B0SWJX34": "Financials",
    "GB00BDR05C01": "Utilities",
    "GB0007099541": "Financials",
    "GB00B2B0DG97": "Industrials",
    "GB0007188757": "Materials",
    "GB00B63H8491": "Industrials",
    "GB00B5ZN1N88": "Real Estate",
    "GB00BP6MXD84": "Energy",
    "GB00BLGZ9862": "Consumer Staples",
    "GB00B10RZP78": "Consumer Staples",
    "GB00BVZK7T90": "Consumer Staples",
    "GB00BH4HKS39": "Communication Services",
    "GB00BYW0PQ60": "Real Estate",
    # Italy
    "IT0003128367": "Utilities",
    "IT0000072618": "Financials",
    "IT0005239360": "Financials",
    # Japan
    "JP3788600009": "Industrials",
    "JP3435000009": "Consumer Discretionary",
    "JP3236200006": "Information Technology",
    "JP3633400001": "Consumer Discretionary",
    "JP3756600007": "Communication Services",
    "JP3902900004": "Financials",
    "JP3802300008": "Consumer Discretionary",
    "JP3436100006": "Communication Services",
    # Korea
    "KR7000660001": "Information Technology",
    "KR7005380001": "Consumer Discretionary",
    "KR7005930003": "Information Technology",
    "KR7035420009": "Communication Services",
    # Netherlands
    "NL0010273215": "Information Technology",
    "NL0011821202": "Financials",
    "NL0000009538": "Health Care",
    # Sweden
    "SE0000108656": "Information Technology",
    # Singapore
    "SG1L01001701": "Financials",
    # Taiwan
    "TW0002317005": "Information Technology",
    "TW0002330008": "Information Technology",
    # United States
    "US0378331005": "Information Technology",
    "US00287Y1091": "Health Care",
    "US00724F1012": "Information Technology",
    "US0231351067": "Consumer Discretionary",
    "US11135F1012": "Information Technology",
    "US0970231058": "Industrials",
    "US0605051046": "Financials",
    "US1729674242": "Financials",
    "US1491231015": "Industrials",
    "US22160K1051": "Consumer Staples",
    "US17275R1023": "Information Technology",
    "US1667641005": "Energy",
    "US2473617023": "Industrials",
    "US3453708600": "Consumer Discretionary",
    "US3696043013": "Industrials",
    "US02079K3059": "Communication Services",
    "US38141G1040": "Financials",
    "US4370761029": "Consumer Discretionary",
    "US4385161066": "Industrials",
    "US4385162056": "Industrials",
    "US4581401001": "Information Technology",
    "US4781601046": "Health Care",
    "US46625H1005": "Financials",
    "US1912161007": "Consumer Staples",
    "US5324571083": "Health Care",
    "US57636Q1040": "Financials",
    "US5801351017": "Consumer Discretionary",
    "US30303M1027": "Communication Services",
    "US58933Y1055": "Health Care",
    "US5949181045": "Information Technology",
    "US6541061031": "Consumer Discretionary",
    "US67066G1040": "Information Technology",
    "US68389X1054": "Information Technology",
    "US7134481081": "Consumer Staples",
    "US7170811035": "Health Care",
    "US7427181091": "Consumer Staples",
    "US8825081040": "Information Technology",
    "US91324P1021": "Health Care",
    "US92826C8394": "Financials",
    "US9311421039": "Consumer Staples",
    "US30233Q1085": "Energy",
    "US30231G1022": "Energy",
    # Expanded OpenFIGI-verified global universe (2026-12-23)
    "AU000000GMG2": "Real Estate",
    "AU000000MQG1": "Financials",
    "AU000000NAB4": "Financials",
    "AU000000RIO1": "Materials",
    "AU000000TLS2": "Communication Services",
    "AU000000WES1": "Consumer Discretionary",
    "AU000000WOW2": "Consumer Staples",
    "CA0084741085": "Materials",
    "CA1363751027": "Industrials",
    "CA1363851017": "Energy",
    "CA29250N1050": "Energy",
    "CA67077M1086": "Materials",
    "CA7800871021": "Financials",
    "CA82509L1076": "Information Technology",
    "CA8911605092": "Financials",
    "CH0011075394": "Financials",
    "CH0012214059": "Materials",
    "CH0012221716": "Industrials",
    "CH0210483332": "Consumer Discretionary",
    "DE0005810055": "Financials",
    "DE0006231004": "Information Technology",
    "DE0007037129": "Utilities",
    "DE0008430026": "Financials",
    "DE000A1ML7J1": "Real Estate",
    "DE000ENAG999": "Utilities",
    "FR0000052292": "Consumer Discretionary",
    "FR0000073272": "Industrials",
    "FR0000120628": "Financials",
    "FR0000120644": "Consumer Staples",
    "FR0000121485": "Consumer Discretionary",
    "FR0000125486": "Industrials",
    "FR0010208488": "Utilities",
    "FR0013326246": "Real Estate",
    "GB0004052071": "Information Technology",
    "GB0004082847": "Financials",
    "GB0007908733": "Utilities",
    "GB00B19NLV48": "Industrials",
    "GB00B1YW4409": "Financials",
    "IE000S9YS762": "Materials",
    "IE00B8KQN827": "Industrials",
    "JE00B4T3BW64": "Materials",
    "JP3122400009": "Information Technology",
    "JP3143600009": "Industrials",
    "JP3371200001": "Materials",
    "JP3463000004": "Health Care",
    "JP3475350009": "Health Care",
    "JP3496400007": "Communication Services",
    "JP3571400005": "Information Technology",
    "JP3726800000": "Consumer Staples",
    "JP3735400008": "Communication Services",
    "JP3890350006": "Financials",
    "JP3893200000": "Real Estate",
    "JP3893600001": "Industrials",
    "JP3898400001": "Industrials",
    "JP3899600005": "Real Estate",
    "JP3910660004": "Financials",
    "JP3970300004": "Industrials",
    "KR7000270009": "Consumer Discretionary",
    "KR7005490008": "Materials",
    "KR7015760002": "Utilities",
    "KR7105560007": "Financials",
    "KR7207940008": "Health Care",
    "NL0000009082": "Communication Services",
    "NL0000009165": "Consumer Staples",
    "NL0000235190": "Industrials",
    "NL0012969182": "Financials",
    "NL0013654783": "Consumer Discretionary",
    "SE0000115446": "Industrials",
    "SE0017486889": "Industrials",
    "TW0002308004": "Information Technology",
    "TW0002412004": "Communication Services",
    "TW0002454006": "Information Technology",
    "US0028241000": "Health Care",
    "US0079031078": "Information Technology",
    "US0091581068": "Materials",
    "US0255371017": "Utilities",
    "US0258161092": "Financials",
    "US03027X1000": "Real Estate",
    "US0382221051": "Information Technology",
    "US0846707026": "Financials",
    "US09062X1037": "Health Care",
    "US09290D1019": "Financials",
    "US09857L1089": "Consumer Discretionary",
    "US1255231003": "Health Care",
    "US12572Q1058": "Financials",
    "US1941621039": "Consumer Staples",
    "US20825C1045": "Energy",
    "US21037T1097": "Utilities",
    "US2441991054": "Industrials",
    "US2546871060": "Communication Services",
    "US26441C2044": "Utilities",
    "US26875P1012": "Energy",
    "US2786421030": "Consumer Discretionary",
    "US29444U7000": "Real Estate",
    "US35671D8570": "Materials",
    "US4612021034": "Information Technology",
    "US46120E6023": "Health Care",
    "US5486611073": "Consumer Discretionary",
    "US6092071058": "Consumer Staples",
    "US64110L1061": "Communication Services",
    "US6516391066": "Materials",
    "US65339F1012": "Utilities",
    "US70450Y1038": "Financials",
    "US74144T1088": "Financials",
    "US74340W1036": "Real Estate",
    "US7475251036": "Information Technology",
    "US7561091049": "Real Estate",
    "US79466L3024": "Information Technology",
    "US8243481061": "Materials",
    "US8288061091": "Real Estate",
    "US8425871071": "Utilities",
    "US8552441094": "Consumer Discretionary",
    "US8725901040": "Communication Services",
    "US8835561023": "Health Care",
    "US9078181081": "Industrials",
    "US92532F1003": "Health Care",
    "US95040Q1040": "Real Estate",
}

STALE_ISIN_REPLACEMENTS: dict[str, str] = {
    "GB00B10RZP78": "ULVR->GB00BVZK7T90",
    "CH0012032048": "ROG->CH1499059983(ROP)",
    "US4385161066": "HON->US4385162056",
    "US30231G1022": "XOM->US30233Q1085",
}


def classify_instrument(isin: str, mic: str) -> tuple[str | None, str | None]:
    """Return (region, gics_sector) for an SPC (isin, mic) pair."""
    return MIC_TO_REGION.get(mic), ISIN_TO_SECTOR.get(isin)


def detect_stale_identifier(isin: str, mic: str, ticker: str = "") -> str | None:
    """Return a concise issue string if (isin, mic) is a known stale corporate-action identifier."""
    if isin in STALE_ISIN_REPLACEMENTS:
        return STALE_ISIN_REPLACEMENTS[isin]
    if isin == "US9311421039" and mic != "XNAS":
        return f"WMT({ticker or 'WMT'})->XNAS(got {mic})"
    return None


def audit_prompt_segments(
    sample_rows: list[dict[str, Any]],
    *,
    threshold: float = SEGMENT_CONTRIBUTION_THRESHOLD,
) -> dict[str, Any]:
    """Evaluate one prompt's sampleOutput against the official 14-segment >=10% rule."""
    n = len(sample_rows)
    counts: Counter[str] = Counter()
    unmapped: list[dict[str, str]] = []
    for row in sample_rows:
        isin = str(row.get("isin") or "")
        mic = str(row.get("mic") or "")
        region, sector = classify_instrument(isin, mic)
        if region:
            counts[region] += 1
        if sector:
            counts[sector] += 1
        if not region or not sector:
            unmapped.append(
                {
                    "isin": isin,
                    "mic": mic,
                    "ticker": str(row.get("ticker") or ""),
                    "missing": "both" if (not region and not sector) else ("region" if not region else "sector"),
                }
            )
    contributed = [seg for seg in SPC_14_SEGMENTS if n > 0 and (counts[seg] / n) >= threshold]
    return {
        "instrument_count": n,
        "contributed_count": len(contributed),
        "contributed_segments": contributed,
        "segment_counts": {seg: counts[seg] for seg in SPC_14_SEGMENTS if counts[seg] > 0},
        "unmapped": unmapped,
    }


def audit_portfolio_scoring(
    submissions: list[dict[str, Any]],
    *,
    model_catalog: dict[str, Any] | None = None,
    threshold: float = SEGMENT_CONTRIBUTION_THRESHOLD,
) -> dict[str, Any]:
    """Audit all weighted SPC prompts for 14-segment eligibility and scoring hygiene."""
    weighted = [r for r in submissions if float(r.get("weight") or 0) > 0]
    weighted.sort(key=lambda r: (base_strategy_name(r.get("name", "")), r.get("id", "")))

    seg_prompts_all: Counter[str] = Counter()
    seg_prompts_active: Counter[str] = Counter()
    seg_weight_all: dict[str, float] = defaultdict(float)
    seg_weight_active: dict[str, float] = defaultdict(float)
    seg_slots_all: Counter[str] = Counter()
    seg_slots_active: Counter[str] = Counter()

    unique_instruments: set[tuple[str, str]] = set()
    instrument_freq: Counter[tuple[str, str]] = Counter()
    stale_prompts: list[dict[str, Any]] = []
    horizon_ge_60: list[str] = []
    constant_horizon: list[str] = []
    negative_return: list[str] = []
    out_of_catalog: list[str] = []
    unmapped_all: list[dict[str, str]] = []
    per_prompt: list[dict[str, Any]] = []

    total_long = 0
    total_short = 0
    verified_menu_count = 0
    web_search_count = 0

    for row in weighted:
        sid = row["id"]
        status = row.get("status") or "Unknown"
        is_active = status in STABLE
        weight = float(row.get("weight") or 0)
        prompt_text = row.get("prompt") or ""

        if model_catalog is not None and row.get("modelFamily") not in model_catalog:
            out_of_catalog.append(sid)

        if (
            "Verified primary listings" in prompt_text
            or "Verified listings (" in prompt_text
            or "Primary listing identities verified" in prompt_text
            or "verified primary listing menu" in prompt_text.lower()
            or "verified primary-listing menu" in prompt_text.lower()
        ):
            verified_menu_count += 1
        if "search the web" in prompt_text.lower() or "web search" in prompt_text.lower():
            web_search_count += 1

        try:
            sample = json.loads(row.get("sampleOutput") or "[]")
            if not isinstance(sample, list):
                sample = []
        except (TypeError, ValueError):
            sample = []

        seg_res = audit_prompt_segments(sample, threshold=threshold)
        unmapped_all.extend(seg_res["unmapped"])

        for seg in seg_res["contributed_segments"]:
            seg_prompts_all[seg] += 1
            seg_weight_all[seg] += weight
            if is_active:
                seg_prompts_active[seg] += 1
                seg_weight_active[seg] += weight
        for seg, cnt in seg_res["segment_counts"].items():
            seg_slots_all[seg] += cnt
            if is_active:
                seg_slots_active[seg] += cnt

        horizons: list[int] = []
        stale_hits: list[str] = []
        has_neg_ret = False
        for item in sample:
            if not isinstance(item, dict):
                continue
            isin = str(item.get("isin") or "")
            mic = str(item.get("mic") or "")
            ticker = str(item.get("ticker") or "")
            unique_instruments.add((isin, mic))
            instrument_freq[(isin, mic)] += 1

            issue = detect_stale_identifier(isin, mic, ticker)
            if issue:
                stale_hits.append(issue)

            h = item.get("investment_horizon")
            if isinstance(h, int):
                horizons.append(h)

            ret = item.get("return_prediction")
            if isinstance(ret, (int, float)) and ret < 0:
                has_neg_ret = True

            conf = item.get("confidence_score")
            if isinstance(conf, (int, float)):
                if conf > 0:
                    total_long += 1
                elif conf < 0:
                    total_short += 1

        if stale_hits:
            stale_prompts.append(
                {
                    "id": sid,
                    "strategy": base_strategy_name(row.get("name", "")),
                    "status": status,
                    "frequency": row.get("updateFrequency"),
                    "issues": stale_hits,
                }
            )
        if horizons and max(horizons) >= 60:
            horizon_ge_60.append(sid)
        if horizons and len(set(horizons)) == 1:
            constant_horizon.append(sid)
        if has_neg_ret:
            negative_return.append(sid)

        per_prompt.append(
            {
                "id": sid,
                "strategy": base_strategy_name(row.get("name", "")),
                "status": status,
                "frequency": row.get("updateFrequency"),
                "weight": weight,
                "segments_count": seg_res["contributed_count"],
                "segments": seg_res["contributed_segments"],
                "stale_count": len(stale_hits),
            }
        )

    covered_all = [seg for seg in SPC_14_SEGMENTS if seg_prompts_all[seg] > 0]
    covered_active = [seg for seg in SPC_14_SEGMENTS if seg_prompts_active[seg] > 0]

    return {
        "threshold": threshold,
        "min_required_segments": MIN_REQUIRED_SEGMENTS,
        "segment_coverage": {
            "all_weighted_covered_count": len(covered_all),
            "all_weighted_eligible": len(covered_all) >= MIN_REQUIRED_SEGMENTS,
            "all_weighted_missing": [seg for seg in SPC_14_SEGMENTS if seg not in covered_all],
            "active_only_covered_count": len(covered_active),
            "active_only_eligible": len(covered_active) >= MIN_REQUIRED_SEGMENTS,
            "active_only_missing": [seg for seg in SPC_14_SEGMENTS if seg not in covered_active],
            "unmapped_count": len(unmapped_all),
            "per_segment": {
                seg: {
                    "all_prompts": seg_prompts_all[seg],
                    "active_prompts": seg_prompts_active[seg],
                    "all_weight": round(seg_weight_all[seg], 2),
                    "active_weight": round(seg_weight_active[seg], 2),
                    "all_inst_slots": seg_slots_all[seg],
                    "active_inst_slots": seg_slots_active[seg],
                }
                for seg in SPC_14_SEGMENTS
            },
        },
        "scoring_hygiene": {
            "weighted_count": len(weighted),
            "max_active_prompts": MAX_ACTIVE_PROMPTS,
            "vacant_slots": max(0, MAX_ACTIVE_PROMPTS - len(weighted)),
            "total_weight": round(sum(float(r.get("weight") or 0) for r in weighted), 2),
            "unique_sample_instruments": len(unique_instruments),
            "total_sample_longs": total_long,
            "total_sample_shorts": total_short,
            "verified_menu_prompts": verified_menu_count,
            "web_search_prompts": web_search_count,
            "stale_identifier_prompt_count": len(stale_prompts),
            "stale_identifier_prompts": stale_prompts,
            "horizon_ge_60_ids": horizon_ge_60,
            "constant_horizon_ids": constant_horizon,
            "negative_return_ids": negative_return,
            "out_of_catalog_model_ids": out_of_catalog,
            "top_repeated_instruments": [
                {"isin": isin, "mic": mic, "count": cnt} for (isin, mic), cnt in instrument_freq.most_common(15)
            ],
        },
        "per_prompt_segments": per_prompt,
    }
