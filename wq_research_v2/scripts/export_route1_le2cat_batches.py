#!/usr/bin/env python3
"""Export Route 1 (EUR/TOP1200/D1) <=2-category & intra-dataset economic pair batches.

Strictly enforces:
  - settings.delay == 1 (D1-Only)
  - Decision #3 (ZERO +, *, trade_when) & Gold-81 ExprValidator PASS
  - Redline #8 (100% category_count <= 2 -> MATCHES_PYRAMID.effective >= 1)
  - Stage 1-2 QUICK (decay=0, maxTrade=OFF) + Stage 3 FULL pilot (decay=5, maxTrade=ON)
  - File prefix '000_00_R1_LE2CAT-' so daemon_ra_runner runs these FIRST in normal_inbox/
"""
from __future__ import annotations

import hashlib
import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "wq_research_v2" / "src"))
sys.path.insert(0, str(REPO_ROOT / "wq_research_v2" / "scripts"))

from build_eur_top1200_categorized_catalog import detect_all_categories
from wq_research_v2.expr_validator import ExprValidator

PLAN_JSON = REPO_ROOT / "data" / "route1_eur_top1200" / "eur_top1200_le2cat_pair_plan_20261204.json"
OUT_DIR = REPO_ROOT / "data" / "route1_eur_top1200" / "le2cat_batches_20261204"
OUT_ZIP = REPO_ROOT / "data" / "route1_eur_top1200" / "route1_eur_top1200_le2cat_pair_20261204.zip"


def base_settings(neut: str, decay: int, max_trade: str, trunc: float = 0.06) -> dict:
    return {
        "instrumentType": "EQUITY",
        "region": "EUR",
        "universe": "TOP1200",
        "delay": 1,
        "decay": decay,
        "neutralization": neut,
        "truncation": trunc,
        "pasteurization": "ON",
        "unitHandling": "VERIFY",
        "nanHandling": "OFF",
        "maxTrade": max_trade,
        "language": "FASTEXPR",
        "visualization": False,
        "testPeriod": "P0Y0M",
    }


def main() -> None:
    plan = json.loads(PLAN_JSON.read_text(encoding="utf-8"))
    cands = plan["candidates"]
    val = ExprValidator()

    mode_a = [c for c in cands if c["mode"] == "MODE_A_INTRA_PAIR"]
    mode_b = [c for c in cands if c["mode"] == "MODE_B_INTRA_CAT_MULTI"]
    mode_c = [c for c in cands if c["mode"] == "MODE_C_STRICT_2CAT"]

    # Interleave Mode A across categories so high-value institutions/insiders/news/earnings/macro run immediately
    priority_cat_order = ["institutions", "earnings", "insiders", "news", "macro", "socialmedia", "sentiment", "imbalance"]
    mode_a.sort(key=lambda c: (
        priority_cat_order.index(c["categories"][0]) if c["categories"][0] in priority_cat_order else 99,
        c["datasets"][0],
        c["expression"],
    ))
    mode_b.sort(key=lambda c: (
        priority_cat_order.index(c["categories"][0]) if c["categories"][0] in priority_cat_order else 99,
        c["expression"],
    ))
    mode_c.sort(key=lambda c: (
        min(priority_cat_order.index(x) if x in priority_cat_order else 99 for x in c["categories"]),
        c["expression"],
    ))

    # Build item pools: (group_tag, sim_mode, neut, decay, max_trade, cand_list)
    specs: list[tuple[str, str, str, int, str, list[dict]]] = []

    # 1) Immediate FULL pilot (12 batches = 96 FULL, maxTrade=ON, decay=5):
    #    Top Mode A pairs (institutions6, insiders, news85/84, earnings, macro27, sentiment27) + top Mode C 2-cat
    top_full_a = [c for c in mode_a if c["categories"][0] in ("institutions", "earnings", "insiders", "news", "macro")][:32]
    top_full_c = mode_c[:32]
    specs.append(("01_FULL_PAIR", "FULL", "COUNTRY", 5, "ON", top_full_a))
    specs.append(("02_FULL_PAIR", "FULL", "FAST", 5, "ON", top_full_a[:16]))
    specs.append(("03_FULL_2CAT", "FULL", "REVERSION_AND_MOMENTUM", 5, "ON", top_full_c))
    specs.append(("04_FULL_2CAT", "FULL", "FAST", 5, "ON", top_full_c[:16]))

    # 2) Mode A QUICK sweep across 3 proven neutralizations (decay=0, maxTrade=OFF)
    for neut in ("SUBINDUSTRY", "COUNTRY", "FAST"):
        specs.append((f"10_Q_PAIR_{neut[:4]}", "QUICK", neut, 0, "OFF", mode_a))

    # 3) Mode B (same-category multi-leg, effective=1) QUICK sweep across 3 neutralizations
    for neut in ("COUNTRY", "FAST", "REVERSION_AND_MOMENTUM"):
        specs.append((f"20_Q_1CAT_{neut[:4]}", "QUICK", neut, 0, "OFF", mode_b))

    # 4) Mode C (strict 2-category 2-3 leg, effective=2) QUICK sweep across 4 neutralizations
    for neut in ("COUNTRY", "FAST", "SLOW", "REVERSION_AND_MOMENTUM"):
        specs.append((f"30_Q_2CAT_{neut[:4]}", "QUICK", neut, 0, "OFF", mode_c))

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    for old in OUT_DIR.glob("*.json"):
        old.unlink()

    seen_dedup: set[tuple[str, str, int, str, str]] = set()
    batches: list[dict] = []
    stats = Counter()
    batch_seq = 0

    for group_tag, sim_mode, neut, decay, max_trade, clist in specs:
        st = base_settings(neut, decay, max_trade)
        valid_items = []
        for c in clist:
            expr = c["expression"]
            # Hard Redline #8 check (both planner metadata AND regex detector)
            assert int(c["category_count"]) <= 2, f"Plan cat_count > 2: {c}"
            det_cats = detect_all_categories(expr)
            assert len(det_cats) <= 2, f"Regex detected >2 cats ({det_cats}): {expr}"
            # Hard Decision #3 & Gold-81 check
            rep = val.validate(expr, st)
            assert rep.valid, f"ExprValidator failed: {rep.errors} | {expr}"
            dedup_key = (sim_mode, neut, decay, max_trade, expr)
            if dedup_key in seen_dedup:
                continue
            seen_dedup.add(dedup_key)
            valid_items.append(c)

        # Emit full 8-item batches
        for i in range(0, len(valid_items), 8):
            chunk = valid_items[i : i + 8]
            if len(chunk) < 8:
                continue
            batch_seq += 1
            cat0 = chunk[0]["categories"][0]
            ds_tag = f"le2cat_{chunk[0]['mode'].lower()}_{cat0}"
            bid = f"000_00_R1_LE2CAT-20261204-{batch_seq:03d}-{group_tag}"
            batch_obj = {
                "batch_id": bid,
                "queue_type": "NORMAL",
                "region": "EUR",
                "universe": "TOP1200",
                "delay": 1,
                "dataset_id": ds_tag,
                "simulation_mode": sim_mode,
                "settings": st,
                "items": [
                    {
                        "task_id": f"{bid}_i{idx:02d}",
                        "expression": item["expression"],
                        "primary_field_id": item["fields"][0],
                        "template_id": f"LE2CAT_{item['mode']}_{item['family']}",
                        "categories": list(item["categories"]),
                        "category_count": int(item["category_count"]),
                        "settings_override": {
                            "decay": decay,
                            "neutralization": neut,
                            "maxTrade": max_trade,
                        },
                    }
                    for idx, item in enumerate(chunk, start=1)
                ],
            }
            (OUT_DIR / f"{bid}.json").write_text(json.dumps(batch_obj, indent=2, ensure_ascii=False), encoding="utf-8")
            batches.append(batch_obj)
            stats[f"{sim_mode}_batches"] += 1
            stats[f"{sim_mode}_items"] += len(chunk)
            for item in chunk:
                stats[f"mode:{item['mode']}"] += 1
                stats[f"cat_cnt:{item['category_count']}"] += 1

    with zipfile.ZipFile(OUT_ZIP, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for p in sorted(OUT_DIR.glob("*.json")):
            zf.write(p, arcname=p.name)

    sha256 = hashlib.sha256(OUT_ZIP.read_bytes()).hexdigest()
    print(f"Exported {len(batches)} batches ({stats['QUICK_items'] + stats['FULL_items']} sims) -> {OUT_ZIP}")
    print(f"SHA-256: {sha256}")
    print("Stats:", json.dumps(dict(stats), ensure_ascii=False))


if __name__ == "__main__":
    main()
