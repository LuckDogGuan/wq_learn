"""Unit tests for WP3 Field Rotation Registry (evidence scoreboard + least-recent-use rotation).

All tests write to isolated pytest ``tmp_path`` files — no shared config/docs are touched.
"""
from __future__ import annotations

import json

from wq_research_v2.field_rotation_registry import FieldRotationRegistry


def _row(region="EUR", universe="TOP1200", dataset_id="news84", field_id="f1", sharpe=0.50, ra_pass=False):
    return {
        "region": region,
        "universe": universe,
        "dataset_id": dataset_id,
        "field_id": field_id,
        "sharpe": sharpe,
        "ra_pass": ra_pass,
    }


def _fill(registry, dataset_id, field_id, n, sharpe=0.50, ra_pass=False, region="EUR", universe="TOP1200", prefix="b"):
    """Record ``n`` single-row batches (one per batch) for a field, returning the last result."""
    last = None
    for i in range(n):
        last = registry.record_batch(
            f"{prefix}-{i}",
            [_row(region=region, universe=universe, dataset_id=dataset_id, field_id=field_id, sharpe=sharpe, ra_pass=ra_pass)],
        )
    return last


# --------------------------------------------------------------------------- rotation ordering


def test_ranked_fields_excludes_blocked_and_orders_by_status_then_least_recent_use(tmp_path):
    reg = FieldRotationRegistry(tmp_path / "scoreboard.json")

    # Build evidence:
    #   champ  -> CHAMPION_FIELD (one ra_pass)
    #   good   -> GOOD_FIELD     (two >= 1.25)
    #   act_recent / act_never / act_old -> ACTIVE
    #   demoted -> FAST_DEMOTED (32 x 0 hits >= 0.80)
    #   banned  -> FIELD_BLACKLISTED (100 x 0 hits >= 1.25, 0 hits >= 0.80)
    reg.record_batch("c", [_row(field_id="champ", sharpe=0.30, ra_pass=True)])
    reg.record_batch("g1", [_row(field_id="good", sharpe=1.40)])
    reg.record_batch("g2", [_row(field_id="good", sharpe=1.50)])
    reg.record_batch("a1", [_row(field_id="act_recent", sharpe=0.60)])
    reg.record_batch("a2", [_row(field_id="act_old", sharpe=0.60)])
    _fill(reg, "news84", "demoted", 32, sharpe=0.50)
    _fill(reg, "news84", "banned", 100, sharpe=0.50, prefix="bl")

    # Simulate usage order: act_recent used most recently, act_old used earlier, act_never untouched.
    reg.mark_used("EUR", "TOP1200", "news84", "act_old", used_at="2026-01-01T00:00:00+00:00")
    reg.mark_used("EUR", "TOP1200", "news84", "act_recent", used_at="2026-01-02T00:00:00+00:00")

    ids = ["banned", "demoted", "act_recent", "act_old", "act_never", "good", "champ"]
    ranked = reg.ranked_fields("eur", "top1200", "news84", ids)

    # blocked fields excluded
    assert "banned" not in ranked
    assert "demoted" not in ranked
    # champion before good before active
    assert ranked.index("champ") < ranked.index("good")
    assert ranked.index("good") < ranked.index("act_never")
    # among ACTIVE: never-used before least-recently-used
    assert ranked.index("act_never") < ranked.index("act_old") < ranked.index("act_recent")
    assert set(ranked) == {"champ", "good", "act_never", "act_old", "act_recent"}


def test_ranked_fields_unknown_fields_are_active_and_never_used(tmp_path):
    reg = FieldRotationRegistry(tmp_path / "scoreboard.json")
    ranked = reg.ranked_fields("EUR", "TOP1200", "news84", ["z", "a", "m"])
    assert ranked == ["a", "m", "z"]


# --------------------------------------------------------------------------- record_batch idempotency


def test_record_batch_counts_simulations_and_is_idempotent_per_batch(tmp_path):
    reg = FieldRotationRegistry(tmp_path / "scoreboard.json")

    # Three simulations of the same field are three blind results.
    res = reg.record_batch(
        "batch-1",
        [
            _row(field_id="f1", sharpe=0.60),
            _row(field_id="f1", sharpe=1.30),
            _row(field_id="f1", sharpe=0.70),
        ],
    )
    assert res["recorded_fields"] == 1
    rec = reg.get_field("EUR", "TOP1200", "news84", "f1")
    assert rec["blind_samples"] == 3
    assert rec["sharpe_ge_125"] == 1
    assert rec["sharpe_ge_080"] == 1

    # Re-recording the same batch_id must be a no-op
    res2 = reg.record_batch("batch-1", [_row(field_id="f1", sharpe=0.60)])
    assert res2["already_recorded"] is True
    assert reg.get_field("EUR", "TOP1200", "news84", "f1")["blind_samples"] == 3


def test_record_batch_skips_malformed_rows(tmp_path):
    reg = FieldRotationRegistry(tmp_path / "scoreboard.json")
    res = reg.record_batch(
        "batch-2",
        [
            _row(field_id="f1", sharpe=0.55),
            {"region": "EUR", "universe": "TOP1200", "dataset_id": "news84"},  # missing field_id
            "not-a-dict",
            None,
        ],
    )
    assert res["recorded_fields"] == 1
    assert res["skipped_rows"] == 3
    assert reg.get_field("EUR", "TOP1200", "news84", "f1")["blind_samples"] == 1


# --------------------------------------------------------------------------- auto good/bad marking


def test_fast_demoted_at_32_zero_hits(tmp_path):
    reg = FieldRotationRegistry(tmp_path / "scoreboard.json")
    _fill(reg, "news84", "f1", 31, sharpe=0.50)
    assert reg.field_status("EUR", "TOP1200", "news84", "f1") == "ACTIVE"
    _fill(reg, "news84", "f1", 1, sharpe=0.50, prefix="x")
    assert reg.field_status("EUR", "TOP1200", "news84", "f1") == "FAST_DEMOTED"
    assert reg.is_blocked("EUR", "TOP1200", "news84", "f1") is True
    rec = reg.get_field("EUR", "TOP1200", "news84", "f1")
    assert rec["demote_reason"]
    assert any(h["event"] == "FAST_DEMOTED" for h in rec["history"])


def test_field_blacklisted_at_100_zero_hits_125_and_low_hit_rate(tmp_path):
    reg = FieldRotationRegistry(tmp_path / "scoreboard.json")
    _fill(reg, "news84", "f1", 100, sharpe=0.50)
    assert reg.field_status("EUR", "TOP1200", "news84", "f1") == "FIELD_BLACKLISTED"
    assert reg.is_blocked("EUR", "TOP1200", "news84", "f1") is True
    rec = reg.get_field("EUR", "TOP1200", "news84", "f1")
    assert any(h["event"] == "FIELD_BLACKLISTED" for h in rec["history"])


def test_blacklist_requires_low_hit_rate_080(tmp_path):
    # 100 samples with 2 hits >= 1.25 -> GOOD, never blacklisted
    reg = FieldRotationRegistry(tmp_path / "scoreboard.json")
    for i in range(100):
        sh = 1.30 if i < 2 else 0.50
        reg.record_batch(f"b-{i}", [_row(field_id="f1", sharpe=sh)])
    assert reg.field_status("EUR", "TOP1200", "news84", "f1") == "GOOD_FIELD"


def test_good_field_at_two_hits_ge_125(tmp_path):
    reg = FieldRotationRegistry(tmp_path / "scoreboard.json")
    reg.record_batch("b0", [_row(field_id="f1", sharpe=1.30)])
    assert reg.field_status("EUR", "TOP1200", "news84", "f1") == "ACTIVE"
    reg.record_batch("b1", [_row(field_id="f1", sharpe=1.40)])
    assert reg.field_status("EUR", "TOP1200", "news84", "f1") == "GOOD_FIELD"
    assert reg.is_blocked("EUR", "TOP1200", "news84", "f1") is False


def test_champion_field_on_ra_pass(tmp_path):
    reg = FieldRotationRegistry(tmp_path / "scoreboard.json")
    reg.record_batch("b0", [_row(field_id="f1", sharpe=0.20, ra_pass=True)])
    assert reg.field_status("EUR", "TOP1200", "news84", "f1") == "CHAMPION_FIELD"


def test_champion_never_demoted_even_with_low_sharpe(tmp_path):
    # A true 0-FAIL can coexist with low/negative Sharpe; champion must win over demotion.
    reg = FieldRotationRegistry(tmp_path / "scoreboard.json")
    _fill(reg, "news84", "f1", 40, sharpe=-0.10, ra_pass=True)
    assert reg.field_status("EUR", "TOP1200", "news84", "f1") == "CHAMPION_FIELD"
    assert reg.is_blocked("EUR", "TOP1200", "news84", "f1") is False


# --------------------------------------------------------------------------- restore


def test_restore_resets_evidence_window_with_audit(tmp_path):
    reg = FieldRotationRegistry(tmp_path / "scoreboard.json")
    _fill(reg, "news84", "f1", 100, sharpe=0.50)
    assert reg.field_status("EUR", "TOP1200", "news84", "f1") == "FIELD_BLACKLISTED"

    reg.restore("EUR", "TOP1200", "news84", "f1", reason="single-param rescue validated")
    assert reg.field_status("EUR", "TOP1200", "news84", "f1") == "ACTIVE"
    assert reg.is_blocked("EUR", "TOP1200", "news84", "f1") is False
    rec = reg.get_field("EUR", "TOP1200", "news84", "f1")
    assert rec["blind_samples"] == 0
    assert rec["restore_reason"] == "single-param rescue validated"
    restore_events = [h for h in rec["history"] if h["event"] == "RESTORE"]
    assert restore_events and restore_events[-1]["snapshot"]["blind_samples"] == 100


def test_restore_requires_reason_and_known_field(tmp_path):
    reg = FieldRotationRegistry(tmp_path / "scoreboard.json")
    import pytest

    with pytest.raises(ValueError):
        reg.restore("EUR", "TOP1200", "news84", "f1", reason="   ")
    with pytest.raises(KeyError):
        reg.restore("EUR", "TOP1200", "news84", "missing", reason="oops")


# --------------------------------------------------------------------------- mark_used


def test_mark_used_advances_rotation_pointer(tmp_path):
    reg = FieldRotationRegistry(tmp_path / "scoreboard.json")
    reg.mark_used("EUR", "TOP1200", "news84", "f1", used_at="2026-01-01T00:00:00+00:00")
    reg.mark_used("EUR", "TOP1200", "news84", "f2", used_at="2026-01-03T00:00:00+00:00")

    # f1 least recently used -> comes first
    assert reg.ranked_fields("EUR", "TOP1200", "news84", ["f2", "f1"]) == ["f1", "f2"]
    assert reg.get_field("EUR", "TOP1200", "news84", "f1")["last_used_at"] == "2026-01-01T00:00:00+00:00"


# --------------------------------------------------------------------------- persistence


def test_persistence_and_reload(tmp_path):
    p = tmp_path / "scoreboard.json"
    md = tmp_path / "FIELD_SCOREBOARD_BY_REGION.md"
    reg = FieldRotationRegistry(p, md)
    _fill(reg, "news84", "f1", 2, sharpe=1.40)
    _fill(reg, "news84", "f2", 32, sharpe=0.50, prefix="f2")
    reg.mark_used("EUR", "TOP1200", "news84", "f1")

    # Reload from disk in a fresh instance
    reg2 = FieldRotationRegistry(p, md)
    assert reg2.field_status("EUR", "TOP1200", "news84", "f1") == "GOOD_FIELD"
    assert reg2.field_status("EUR", "TOP1200", "news84", "f2") == "FAST_DEMOTED"
    assert reg2.get_field("EUR", "TOP1200", "news84", "f1")["blind_samples"] == 2
    assert reg2.get_field("EUR", "TOP1200", "news84", "f1")["last_used_at"]

    # Idempotency survives reload (seen_batch_ids persisted)
    res = reg2.record_batch("b-0", [_row(field_id="f1", sharpe=1.40)])
    assert res["already_recorded"] is True

    data = json.loads(p.read_text(encoding="utf-8"))
    assert data["schema_version"] == "field_rotation_v1"


def test_markdown_report_is_written(tmp_path):
    p = tmp_path / "scoreboard.json"
    md = tmp_path / "report.md"
    reg = FieldRotationRegistry(p, md)
    _fill(reg, "news84", "f1", 2, sharpe=1.40)
    reg.record_batch("b-champ", [_row(field_id="f2", sharpe=0.30, ra_pass=True)])

    text = md.read_text(encoding="utf-8")
    assert "Field Rotation Scoreboard" in text
    assert "CHAMPION" in text and "GOOD" in text
    assert "news84" in text


def test_ranked_fields_accepts_single_string(tmp_path):
    reg = FieldRotationRegistry(tmp_path / "scoreboard.json")
    assert reg.ranked_fields("EUR", "TOP1200", "news84", "f1") == ["f1"]
