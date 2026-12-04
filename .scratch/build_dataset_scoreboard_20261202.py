"""Build Region x Category Dataset Scoreboard & 200-sim blacklist from local Guangzhou exports only.

No network. Does not read Password/config.yaml.
"""
from __future__ import annotations

import json
import re
import sqlite3
from collections import Counter
from pathlib import Path

from wq_research_v2.dataset_scoreboard import (
    build_dataset_scoreboard,
    is_dataset_blacklisted,
    save_dataset_scoreboard,
)

ROOT = Path(r"c:\Wq\WorldQuant Brain")
EXPORTS = ROOT / "data" / "exports"
P_ROUTE6 = EXPORTS / "route6_eur_top2500_datasets_20261202.json"
P_EURSCAN = EXPORTS / "eur_top1200_unlit_8cats_scan_20261202.json"
P_ROWS = EXPORTS / "gz_all_ds_rows_20261202.json"
P_LEDGER = ROOT / "data" / "wq_v2_ledger.db"
W4_DIR = ROOT / "data" / "route1_eur_top1200_w4_8x4_20261202"
OUT_JSON = ROOT / "wq_research_v2" / "config" / "dataset_scoreboard.json"
OUT_MD = ROOT / "docs" / "整理与研究" / "records" / "rules" / "DATASET_SCOREBOARD_BY_REGION_CATEGORY.md"
UPDATED_AT = "2026-12-02T14:44:00+08:00"

FALLBACK_RULES: list[tuple[str, str]] = [
    (r"^(news|finnews|ai_news)", "news"),
    (r"^(sentiment|mmp_nlp_sentiment$|other553$)", "sentiment"),
    (r"^(earnings|earningscall)", "earnings"),
    (r"^socialmedia", "socialmedia"),
    (r"^macro", "macro"),
    (r"^(institution|fund_holdings)", "institutions"),
    (r"^insider", "insiders"),
    (r"^imbalance", "imbalance"),
    (r"^shortinterest", "shortinterest"),
    (r"^(option|expected_move$)", "option"),
    (r"^(analyst|biasfree_analyst$|estimate_diffusion$)", "analyst"),
    (r"^fundamental", "fundamental"),
    (r"^(pv|price_signal|chart_cnn)", "pv"),
    (r"^(model|multifactor_return_pred$|global_seasonal_model$|predictive_starmine$|behavioral_signals$|ai_equity_alpha$|ai_factor_transfer$)", "model"),
    (r"^risk", "risk"),
    (r"^(techindi_model$|other|board_network$)", "other"),
]


def fallback_category(ds: str) -> str | None:
    for pat, cat in FALLBACK_RULES:
        if re.match(pat, ds):
            return cat
    return None


def load_json(p: Path):
    return json.loads(p.read_text(encoding="utf-8"))


def main() -> None:
    route6 = load_json(P_ROUTE6)
    eurscan = load_json(P_EURSCAN)
    rows = load_json(P_ROWS)
    print(f"[load] route6={len(route6)} eurscan_cats={len(eurscan)} rows={len(rows)}")

    cat_map: dict[str, str] = {}
    source_of: dict[str, str] = {}

    for it in route6:
        ds = str(it.get("id") or "").strip()
        cat = str(((it.get("category") or {}).get("id")) or "").strip().lower()
        if ds and cat:
            cat_map[ds] = cat
            source_of[ds] = "a_route6_eur_top2500"

    for cat, items in eurscan.items():
        for it in items:
            ds = str(it.get("id") or "").strip()
            if ds and ds not in cat_map:
                cat_map[ds] = str(cat).strip().lower()
                source_of[ds] = "b_eur_top1200_8cats"

    all_ds = sorted({str(r.get("dataset_id") or "").strip() for r in rows} - {""})
    missing = [ds for ds in all_ds if ds not in cat_map]
    fallback_hits: list[tuple[str, str]] = []
    for ds in missing:
        cat = fallback_category(ds)
        if cat:
            cat_map[ds] = cat
            source_of[ds] = "c_fallback_rule"
            fallback_hits.append((ds, cat))

    residual = [ds for ds in all_ds if ds not in cat_map]
    residual_resolved: list[tuple[str, str, str]] = []
    if residual:
        con = sqlite3.connect(f"file:{P_LEDGER}?mode=ro", uri=True)
        try:
            for ds in residual:
                cats = [r[0] for r in con.execute(
                    "select distinct category_id from legacy_datasets where dataset_id=? and category_id is not null and category_id<>''",
                    (ds,),
                )]
                if len(cats) == 1:
                    cat_map[ds] = cats[0].strip().lower()
                    source_of[ds] = "d_ledger_legacy_datasets"
                    residual_resolved.append((ds, cats[0], "single ledger category"))
                elif len(cats) > 1:
                    raise SystemExit(f"AMBIGUOUS residual dataset {ds}: {cats}")
                else:
                    cat_map[ds] = "other"
                    source_of[ds] = "e_default_other"
                    residual_resolved.append((ds, "other", "no ledger evidence -> other"))
        finally:
            con.close()

    unknown = sorted(ds for ds in all_ds if cat_map.get(ds, "unknown") == "unknown")
    print(f"[cat_map] unique mapped={len(cat_map)} of gz datasets={len(all_ds)} unknown={len(unknown)}")
    print(f"[cat_map] fallback_rule_hits={len(fallback_hits)} residual_resolved={len(residual_resolved)}")
    for ds, cat in fallback_hits:
        print(f"   fallback: {ds} -> {cat}")
    for ds, cat, why in residual_resolved:
        print(f"   residual: {ds} -> {cat} ({why})")
    if unknown:
        raise SystemExit(f"UNKNOWN datasets remain: {unknown}")

    src_counts = Counter(source_of[ds] for ds in all_ds)
    print("[cat_map] source coverage over gz datasets:", dict(src_counts))
    print("[cat_map] category distribution:", dict(sorted(Counter(cat_map[ds] for ds in all_ds).items())))

    sb = build_dataset_scoreboard(rows, cat_map, updated_at=UPDATED_AT, blacklist_min_samples=200)
    save_dataset_scoreboard(sb, OUT_JSON, OUT_MD)
    print(f"[save] {OUT_JSON}")
    print(f"[save] {OUT_MD}")
    print("[summary]", json.dumps(sb["summary_counts"], ensure_ascii=False))

    manifests = sorted(W4_DIR.glob("*.json"))
    hits = []
    checked = []
    for p in manifests:
        sp = load_json(p)
        checked.append((p.name, sp.get("region"), sp.get("universe"), sp.get("category_id"), sp.get("dataset_id")))
        if is_dataset_blacklisted(
            sb,
            region="EUR",
            category=sp.get("category_id"),
            dataset_id=sp.get("dataset_id"),
            universe="TOP1200",
        ):
            hits.append(p.name)

    print(f"[wave4] manifests={len(manifests)} blacklisted_hits={len(hits)}")
    for h in hits:
        print("   HIT:", h)
    print(f"[wave4] unique datasets={len({c[4] for c in checked})} categories={sorted({str(c[3]) for c in checked})} universes={sorted({str(c[2]) for c in checked})}")

    audit = {
        "generated_from": [str(P_ROUTE6), str(P_EURSCAN), str(P_ROWS), str(P_LEDGER)],
        "rows": len(rows),
        "gz_unique_datasets": len(all_ds),
        "cat_map_size": len(cat_map),
        "cat_map_source_counts": dict(src_counts),
        "fallback_hits": fallback_hits,
        "residual_resolved": residual_resolved,
        "unknown": unknown,
        "summary_counts": sb["summary_counts"],
        "wave4": {
            "manifest_count": len(manifests),
            "blacklisted_hits": hits,
            "hit_count": len(hits),
            "unique_datasets": sorted({c[4] for c in checked}),
            "categories": sorted({str(c[3]) for c in checked}),
            "universes": sorted({str(c[2]) for c in checked}),
        },
    }
    (ROOT / ".scratch" / "dataset_scoreboard_audit.json").write_text(
        json.dumps(audit, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (ROOT / ".scratch" / "cat_map_20261202.json").write_text(
        json.dumps(cat_map, indent=2, ensure_ascii=False, sort_keys=True) + "\n", encoding="utf-8"
    )
    print("[audit] .scratch/dataset_scoreboard_audit.json + .scratch/cat_map_20261202.json")


if __name__ == "__main__":
    main()
