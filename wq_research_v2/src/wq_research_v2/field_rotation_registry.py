"""WP3 Field Rotation Registry: per-field evidence scoreboard, auto good/bad marking, and least-recent-use rotation.

Design cues are deliberately borrowed from
:class:`wq_research_v2.blacklist_registry.BlacklistRegistry` (``FAST_DEMOTED`` naming,
audited one-click restore, and the hard rule that *operators are never demoted*), but this
module is intentionally **independent** so it can be snapshotted, synced, and audited offline:

* It is **field-scoped only**.  The unit of rotation is ``(region, universe, dataset_id, field_id)``
  and operators never appear anywhere in the key — they can never be demoted or blacklisted here.
* It persists to a standalone JSON scoreboard (``path``) plus an optional Markdown report
  (``markdown_path``), rather than the shared LedgerStore SQLite.
* ``record_batch`` counts each completed, valid QUICK blind result once. FULL RA passes can
  promote a field without counting towards the blind sample thresholds. A batch is applied once.

The WP3 field-rotation evidence rules (see ``todo/os_multiday_scheduler_implementation_plan.md``):

* ``FAST_DEMOTED``     : ``>= 32`` valid QUICK blind samples and ``0`` positive Sharpe ``>= 0.80``.
* ``FIELD_BLACKLISTED``: ``>= 100`` valid QUICK blind samples, ``0`` Sharpe ``>= 1.25`` and a
  ``>= 0.80`` hit rate ``< 1.5%`` (permanent skip for the same ``(region, universe)``).
* ``GOOD_FIELD``       : ``>= 2`` Sharpe ``>= 1.25`` hits.
* ``CHAMPION_FIELD``   : any ``<= 2``-category true ``0-FAIL`` sample (``ra_pass``).

Status is a **pure function of the evidence counters** (mirroring ``dataset_scoreboard.classify_dataset``),
so a field can naturally progress ``FAST_DEMOTED -> FIELD_BLACKLISTED`` as more evidence accrues, and
``restore()`` resets the evidence window (archiving it for audit) to give the field a fresh chance.

D1-Only: the workspace locks ``delay == 1``; the key intentionally omits ``delay``.
"""

from __future__ import annotations

import datetime
import json
import math
import os
import threading
from pathlib import Path
from typing import Any, Iterable

SCHEMA_VERSION = "field_rotation_v1"

# Evidence thresholds (WP3 field-rotation rules; overridable at construction).
FAST_DEMOTE_MIN_SAMPLES = 32
FIELD_BLACKLIST_MIN_SAMPLES = 100
FIELD_BLACKLIST_HIT_RATE_080_MAX = 0.015  # < 1.5%
GOOD_FIELD_MIN_HITS_125 = 2
SHARPE_080 = 0.80
SHARPE_125 = 1.25

# Ranking priority (lower = better / earlier in rotation).  Operators never appear here.
STATUS_PRIORITY: dict[str, int] = {
    "CHAMPION_FIELD": 0,
    "GOOD_FIELD": 1,
    "ACTIVE": 2,
    "FAST_DEMOTED": 3,
    "FIELD_BLACKLISTED": 4,
}

# Statuses that are NOT eligible for rotation.
_BLOCKED_STATUSES = frozenset({"FAST_DEMOTED", "FIELD_BLACKLISTED"})


def _utc_now() -> str:
    return datetime.datetime.now(datetime.timezone.utc).isoformat()


def _to_utc_iso(value: Any) -> str | None:
    """Normalize a timestamp to a UTC ISO-8601 string so lexicographic sort == chronological sort."""
    if value is None:
        return None
    if isinstance(value, datetime.datetime):
        if value.tzinfo is None:
            value = value.replace(tzinfo=datetime.timezone.utc)
        return value.astimezone(datetime.timezone.utc).isoformat()
    s = str(value).strip()
    if not s:
        return None
    try:
        dt = datetime.datetime.fromisoformat(s.replace("Z", "+00:00"))
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=datetime.timezone.utc)
        return dt.astimezone(datetime.timezone.utc).isoformat()
    except (ValueError, TypeError):
        return s


def _parse_sharpe(value: Any) -> float | None:
    """Coerce a Sharpe to a finite float, else None (defensive against pre-filter mistakes)."""
    if value is None:
        return None
    try:
        f = float(value)
    except (TypeError, ValueError):
        return None
    if not math.isfinite(f):
        return None
    return f


def _norm_scope(region: Any, universe: Any, dataset_id: Any) -> tuple[str, str, str]:
    region = str(region or "").strip().upper()
    universe = str(universe or "").strip().upper()
    dataset_id = str(dataset_id or "").strip()
    if not region or not universe or not dataset_id:
        raise ValueError("region, universe and dataset_id are all required")
    return region, universe, dataset_id


def _norm_field(field_id: Any) -> str:
    field_id = str(field_id or "").strip()
    if not field_id:
        raise ValueError("field_id is required")
    return field_id


def _key(region: str, universe: str, dataset_id: str, field_id: str) -> str:
    return f"{region}|{universe}|{dataset_id}|{field_id}"


def _row_scope(row: Any) -> tuple[str, str, str, str] | None:
    """Extract a normalized ``(region, universe, dataset_id, field_id)`` from a batch row, or None."""
    if not isinstance(row, dict):
        return None
    try:
        region, universe, dataset_id = _norm_scope(
            row.get("region"), row.get("universe"), row.get("dataset_id")
        )
        field_id = _norm_field(row.get("field_id"))
    except ValueError:
        return None
    return region, universe, dataset_id, field_id


class FieldRotationRegistry:
    """JSON-backed per-field rotation pointer and evidence scoreboard with auto good/bad marking."""

    def __init__(
        self,
        path: str | Path,
        markdown_path: str | Path | None = None,
        *,
        fast_demote_min_samples: int = FAST_DEMOTE_MIN_SAMPLES,
        field_blacklist_min_samples: int = FIELD_BLACKLIST_MIN_SAMPLES,
        field_blacklist_hit_rate_080_max: float = FIELD_BLACKLIST_HIT_RATE_080_MAX,
        good_field_min_hits_125: int = GOOD_FIELD_MIN_HITS_125,
    ) -> None:
        self.path = Path(path)
        self.markdown_path = Path(markdown_path) if markdown_path else None
        self.fast_demote_min_samples = int(fast_demote_min_samples)
        self.field_blacklist_min_samples = int(field_blacklist_min_samples)
        self.field_blacklist_hit_rate_080_max = float(field_blacklist_hit_rate_080_max)
        self.good_field_min_hits_125 = int(good_field_min_hits_125)

        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = threading.RLock()
        self._data = self._load()

    # ------------------------------------------------------------------ persistence
    def _load(self) -> dict[str, Any]:
        if self.path.exists():
            try:
                raw = self.path.read_text(encoding="utf-8")
            except OSError:
                raw = ""
            if raw.strip():
                data = json.loads(raw)
                if not isinstance(data, dict):
                    raise ValueError(f"Malformed field rotation scoreboard: {self.path}")
                data.setdefault("fields", {})
                data.setdefault("seen_batch_ids", [])
                return data
        return {
            "schema_version": SCHEMA_VERSION,
            "updated_at": _utc_now(),
            "fields": {},
            "seen_batch_ids": [],
        }

    def _save(self, *, write_md: bool) -> None:
        self._data["schema_version"] = SCHEMA_VERSION
        self._data["updated_at"] = _utc_now()
        tmp = self.path.with_name(self.path.name + ".tmp")
        tmp.write_text(json.dumps(self._data, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
        os.replace(tmp, self.path)
        if write_md and self.markdown_path is not None:
            self._write_markdown()

    # ------------------------------------------------------------------ evidence
    @staticmethod
    def _new_record(region: str, universe: str, dataset_id: str, field_id: str) -> dict[str, Any]:
        return {
            "region": region,
            "universe": universe,
            "dataset_id": dataset_id,
            "field_id": field_id,
            "status": "ACTIVE",
            "blind_samples": 0,
            "sharpe_ge_080": 0,
            "sharpe_ge_125": 0,
            "ra_pass": 0,
            "max_sharpe": None,
            "last_used_at": None,
            "demoted_at": None,
            "demote_reason": None,
            "restored_at": None,
            "restore_reason": None,
            "history": [],
        }

    def _evidence_status(self, rec: dict[str, Any]) -> str:
        """Pure function of the evidence counters — single source of truth for ranking & blocking."""
        bs = int(rec["blind_samples"])
        if int(rec["ra_pass"]) >= 1:
            return "CHAMPION_FIELD"
        if int(rec["sharpe_ge_125"]) >= self.good_field_min_hits_125:
            return "GOOD_FIELD"
        if bs >= self.field_blacklist_min_samples and int(rec["sharpe_ge_125"]) == 0:
            rate = (int(rec["sharpe_ge_080"]) / float(bs)) if bs > 0 else 0.0
            if rate < self.field_blacklist_hit_rate_080_max:
                return "FIELD_BLACKLISTED"
        if bs >= self.fast_demote_min_samples and int(rec["sharpe_ge_080"]) == 0:
            return "FAST_DEMOTED"
        return "ACTIVE"

    def _demote_reason(self, rec: dict[str, Any], status: str) -> str:
        bs = int(rec["blind_samples"])
        if status == "FIELD_BLACKLISTED":
            rate = (int(rec["sharpe_ge_080"]) / float(bs)) if bs > 0 else 0.0
            return (
                f"{bs} valid QUICK blind samples, 0 Sharpe>=1.25, "
                f"Sharpe>=0.80 hit rate {rate * 100:.2f}% < {self.field_blacklist_hit_rate_080_max * 100:.2f}%"
            )
        return f"{bs} valid QUICK blind samples, 0 positive Sharpe>=0.80"

    # ------------------------------------------------------------------ public API
    def ranked_fields(
        self,
        region: str,
        universe: str,
        dataset_id: str,
        field_ids: Iterable[str],
        *,
        last_sent: dict[str, str] | None = None,
    ) -> list[str]:
        """Return *allowed* field IDs ordered by evidence status (best first) then least-recent use.

        ``FAST_DEMOTED`` and ``FIELD_BLACKLISTED`` fields are excluded entirely.  Among the allowed
        fields, ``CHAMPION_FIELD`` / ``GOOD_FIELD`` rank ahead of ``ACTIVE`` (priority entry for
        refinement), and within the same status the field used least recently (or never used) comes
        first so every eligible field is covered evenly.
        """
        region, universe, dataset_id = _norm_scope(region, universe, dataset_id)
        if isinstance(field_ids, str):
            field_ids = [field_ids]

        with self._lock:
            entries: list[tuple[int, str, str]] = []
            seen: set[str] = set()
            for fid in field_ids:
                f = _norm_field(fid)
                if f in seen:
                    continue
                seen.add(f)
                rec = self._data["fields"].get(_key(region, universe, dataset_id, f))
                if rec is None:
                    status = "ACTIVE"
                    last_used = None
                else:
                    status = self._evidence_status(rec)
                    last_used = rec.get("last_used_at")
                if status in _BLOCKED_STATUSES:
                    continue
                if last_sent is not None:
                    last_used = last_sent.get(f)
                entries.append((STATUS_PRIORITY.get(status, 2), last_used or "", f))
            entries.sort(key=lambda e: (e[0], e[1], e[2]))
            return [e[2] for e in entries]

    def record_batch(self, batch_id: str, rows: Iterable[dict[str, Any]]) -> dict[str, Any]:
        """Record completed results once for this batch. FULL rows set blind_sample=False."""
        batch_id = str(batch_id or "").strip()
        if not batch_id:
            raise ValueError("batch_id is required")

        with self._lock:
            seen_batches: list[str] = self._data.setdefault("seen_batch_ids", [])
            if batch_id in seen_batches:
                return {"batch_id": batch_id, "already_recorded": True, "recorded_fields": 0, "skipped_rows": 0, "changes": []}

            agg: dict[str, dict[str, Any]] = {}
            skipped = 0
            for row in rows:
                scope = _row_scope(row)
                if scope is None:
                    skipped += 1
                    continue
                sh = _parse_sharpe(row.get("sharpe"))
                blind = row.get("blind_sample", True) and sh is not None
                champion = bool(row.get("ra_pass"))
                if not blind and not champion:
                    skipped += 1
                    continue
                r, u, d, f = scope
                k = _key(r, u, d, f)
                entry = agg.setdefault(
                    k,
                    {"region": r, "universe": u, "dataset_id": d, "field_id": f, "max_sharpe": None,
                     "blind_samples": 0, "sharpe_ge_080": 0, "sharpe_ge_125": 0, "ra_pass": 0},
                )
                if blind:
                    entry["blind_samples"] += 1
                    entry["sharpe_ge_080"] += sh >= SHARPE_080
                    entry["sharpe_ge_125"] += sh >= SHARPE_125
                    if entry["max_sharpe"] is None or sh > entry["max_sharpe"]:
                        entry["max_sharpe"] = sh
                entry["ra_pass"] += champion

            now = _utc_now()
            changes: list[dict[str, str]] = []
            for k, entry in agg.items():
                rec = self._data["fields"].get(k)
                if rec is None:
                    rec = self._new_record(entry["region"], entry["universe"], entry["dataset_id"], entry["field_id"])
                    self._data["fields"][k] = rec

                old_status = self._evidence_status(rec)
                for count in ("blind_samples", "sharpe_ge_080", "sharpe_ge_125", "ra_pass"):
                    rec[count] += entry[count]
                sh = entry["max_sharpe"]
                if sh is not None and (rec["max_sharpe"] is None or sh > rec["max_sharpe"]):
                    rec["max_sharpe"] = round(sh, 4)

                new_status = self._evidence_status(rec)
                rec["status"] = new_status
                if new_status != old_status:
                    changes.append(
                        {
                            "region": entry["region"],
                            "universe": entry["universe"],
                            "dataset_id": entry["dataset_id"],
                            "field_id": entry["field_id"],
                            "from": old_status,
                            "to": new_status,
                        }
                    )
                    history = rec.setdefault("history", [])
                    if new_status in _BLOCKED_STATUSES:
                        rec["demoted_at"] = now
                        rec["demote_reason"] = self._demote_reason(rec, new_status)
                        history.append({"event": new_status, "at": now, "reason": rec["demote_reason"]})
                    elif new_status in ("GOOD_FIELD", "CHAMPION_FIELD"):
                        reason = (
                            f"{rec['ra_pass']} true 0-FAIL (ra_pass) sample(s)"
                            if new_status == "CHAMPION_FIELD"
                            else f"{rec['sharpe_ge_125']} sample(s) with Sharpe>={SHARPE_125}"
                        )
                        history.append({"event": new_status, "at": now, "reason": reason})

            seen_batches.append(batch_id)
            self._save(write_md=True)
            return {
                "batch_id": batch_id,
                "already_recorded": False,
                "recorded_fields": len(agg),
                "skipped_rows": skipped,
                "changes": changes,
            }

    def mark_used(
        self,
        region: str,
        universe: str,
        dataset_id: str,
        field_id: str,
        *,
        used_at: Any = None,
    ) -> dict[str, Any]:
        """Mark a field as used at generation time, advancing its rotation pointer (``last_used_at``).

        This is distinct from ``record_batch`` (which records completed evidence); callers mark fields
        when a batch of expressions is *generated* so the same fields rotate to the back of the queue.
        """
        return self.mark_fields_used([(region, universe, dataset_id, field_id)], used_at=used_at)[0]

    def mark_fields_used(self, scopes: Iterable[tuple[str, str, str, str]], *, used_at=None) -> list[dict]:
        ts = _to_utc_iso(used_at) if used_at is not None else _utc_now()
        updated = []
        with self._lock:
            for region, universe, dataset, field in scopes:
                r, u, d = _norm_scope(region, universe, dataset)
                f = _norm_field(field)
                key = _key(r, u, d, f)
                rec = self._data["fields"].get(key)
                if rec is None:
                    rec = self._data["fields"][key] = self._new_record(r, u, d, f)
                rec["last_used_at"] = ts
                updated.append(dict(rec))
            self._save(write_md=False)
        return updated

    def restore(
        self,
        region: str,
        universe: str,
        dataset_id: str,
        field_id: str,
        reason: str,
    ) -> dict[str, Any]:
        """One-click audited restore: archive the evidence window and reset the field to ``ACTIVE``.

        A ``reason`` is mandatory (mirrors ``BlacklistRegistry.restore``).  Full history is preserved
        in the field's ``history`` list; counters are reset so the field gets a fresh evidence window
        instead of instantly re-triggering demotion on the next sample.
        """
        region, universe, dataset_id = _norm_scope(region, universe, dataset_id)
        field_id = _norm_field(field_id)
        if not (reason or "").strip():
            raise ValueError("restore reason is required")

        with self._lock:
            k = _key(region, universe, dataset_id, field_id)
            rec = self._data["fields"].get(k)
            if rec is None:
                raise KeyError(f"No field record for {k}")
            now = _utc_now()
            old_status = self._evidence_status(rec)
            rec.setdefault("history", []).append(
                {
                    "event": "RESTORE",
                    "at": now,
                    "reason": reason.strip(),
                    "from_status": old_status,
                    "snapshot": {
                        "blind_samples": rec["blind_samples"],
                        "sharpe_ge_080": rec["sharpe_ge_080"],
                        "sharpe_ge_125": rec["sharpe_ge_125"],
                        "ra_pass": rec["ra_pass"],
                        "max_sharpe": rec["max_sharpe"],
                    },
                }
            )
            rec["status"] = "ACTIVE"
            rec["blind_samples"] = 0
            rec["sharpe_ge_080"] = 0
            rec["sharpe_ge_125"] = 0
            rec["ra_pass"] = 0
            rec["max_sharpe"] = None
            rec["demoted_at"] = None
            rec["demote_reason"] = None
            rec["restored_at"] = now
            rec["restore_reason"] = reason.strip()
            self._save(write_md=True)
            return dict(rec)

    def field_status(self, region: str, universe: str, dataset_id: str, field_id: str) -> str:
        region, universe, dataset_id = _norm_scope(region, universe, dataset_id)
        field_id = _norm_field(field_id)
        with self._lock:
            rec = self._data["fields"].get(_key(region, universe, dataset_id, field_id))
            return self._evidence_status(rec) if rec else "ACTIVE"

    def is_blocked(self, region: str, universe: str, dataset_id: str, field_id: str) -> bool:
        return self.field_status(region, universe, dataset_id, field_id) in _BLOCKED_STATUSES

    def get_field(self, region: str, universe: str, dataset_id: str, field_id: str) -> dict[str, Any] | None:
        region, universe, dataset_id = _norm_scope(region, universe, dataset_id)
        field_id = _norm_field(field_id)
        with self._lock:
            rec = self._data["fields"].get(_key(region, universe, dataset_id, field_id))
            return dict(rec) if rec else None

    def summary(self) -> dict[str, Any]:
        with self._lock:
            counts: dict[str, int] = {s: 0 for s in STATUS_PRIORITY}
            total_samples = 0
            for rec in self._data["fields"].values():
                st = self._evidence_status(rec)
                counts[st] = counts.get(st, 0) + 1
                total_samples += int(rec["blind_samples"])
            return {
                "total_fields": len(self._data["fields"]),
                "total_blind_samples": total_samples,
                "by_status": counts,
            }

    def write_report(self) -> Path | None:
        """(Re)generate the Markdown report, returning its path (or None if no markdown_path)."""
        if self.markdown_path is None:
            return None
        with self._lock:
            self._write_markdown()
        return self.markdown_path

    # ------------------------------------------------------------------ reporting
    def _write_markdown(self) -> None:
        assert self.markdown_path is not None
        self.markdown_path.parent.mkdir(parents=True, exist_ok=True)
        md = self._render_markdown()
        self.markdown_path.write_text(md, encoding="utf-8")

    def _render_markdown(self) -> str:
        s = self.summary()
        lines: list[str] = [
            "# 字段轮动与好坏标记榜单 (Field Rotation Scoreboard)",
            "",
            f"- 更新时间：`{self._data.get('updated_at', '')}`",
            "- 统计口径：仅计**纯一二阶段盲筛 `QUICK`**（调用方预过滤技术错/未观测/Stage-3 FULL），按 "
            "`(region, universe, dataset_id, field_id)` 严格隔离；**算子永不拉黑**。",
            f"- **好字段自动标记**：`≥{self.good_field_min_hits_125}` 条 `Sharpe≥{SHARPE_125}` → `GOOD_FIELD`；任意 `≤2` 类真 `0-FAIL`（`ra_pass`）→ `CHAMPION_FIELD`。",
            f"- **差字段自动拉黑**：`≥{self.fast_demote_min_samples}` 条有效盲筛且 `0` 条正向 `Sharpe≥{SHARPE_080}` → `FAST_DEMOTED`（本轮停用）；"
            f"`≥{self.field_blacklist_min_samples}` 条且 `0` 条 `Sharpe≥{SHARPE_125}` 且 `≥{SHARPE_080}` 命中率 `<{self.field_blacklist_hit_rate_080_max * 100:.2f}%` → `FIELD_BLACKLISTED`（永久跳过，一键恢复）。",
            f"- **全库汇总**：字段 `{s['total_fields']}` ｜ 盲筛样本 `{s['total_blind_samples']}` ｜ "
            f"冠军 `{s['by_status']['CHAMPION_FIELD']}` ｜ 好字段 `{s['by_status']['GOOD_FIELD']}` ｜ "
            f"快降 `{s['by_status']['FAST_DEMOTED']}` ｜ 拉黑 `{s['by_status']['FIELD_BLACKLISTED']}` ｜ 探索中 `{s['by_status']['ACTIVE']}`",
            "",
        ]

        grouped: dict[str, dict[str, dict[str, list[dict[str, Any]]]]] = {}
        for rec in self._data["fields"].values():
            grouped.setdefault(rec["region"], {}).setdefault(rec["universe"], {}).setdefault(rec["dataset_id"], []).append(rec)

        for region in sorted(grouped):
            lines.append(f"## 地区：{region}")
            lines.append("")
            for universe in sorted(grouped[region]):
                for dataset_id in sorted(grouped[region][universe]):
                    recs = grouped[region][universe][dataset_id]
                    recs.sort(key=lambda r: (STATUS_PRIORITY.get(self._evidence_status(r), 2), r["field_id"]))
                    lines.append(f"### `{region} / {universe} / {dataset_id}`（{len(recs)} 字段）")
                    lines.append("")
                    lines.append("| 状态 | 字段 | 盲筛样本 | ≥0.80 (率) | ≥1.25 (率) | 0-FAIL | 最高 Sh | 最近使用 |")
                    lines.append("| --- | --- | ---: | ---: | ---: | ---: | ---: | --- |")
                    for r in recs:
                        st = self._evidence_status(r)
                        bs = int(r["blind_samples"])
                        rate08 = (int(r["sharpe_ge_080"]) / bs * 100) if bs else 0.0
                        rate125 = (int(r["sharpe_ge_125"]) / bs * 100) if bs else 0.0
                        badge = {
                            "CHAMPION_FIELD": "🏆 CHAMPION",
                            "GOOD_FIELD": "🟢 GOOD",
                            "ACTIVE": "⚪ ACTIVE",
                            "FAST_DEMOTED": "🟡 DEMOTED",
                            "FIELD_BLACKLISTED": "⛔ BLACKLISTED",
                        }.get(st, st)
                        lines.append(
                            f"| {badge} | `{r['field_id']}` | {bs} | "
                            f"{r['sharpe_ge_080']} ({rate08:.1f}%) | "
                            f"{r['sharpe_ge_125']} ({rate125:.1f}%) | {r['ra_pass']} | "
                            f"{r['max_sharpe'] if r['max_sharpe'] is not None else '-'} | "
                            f"{r['last_used_at'] or '-'} |"
                        )
                    lines.append("")
        return "\n".join(lines)


__all__ = [
    "FieldRotationRegistry",
    "SCHEMA_VERSION",
    "STATUS_PRIORITY",
    "FAST_DEMOTE_MIN_SAMPLES",
    "FIELD_BLACKLIST_MIN_SAMPLES",
    "FIELD_BLACKLIST_HIT_RATE_080_MAX",
    "GOOD_FIELD_MIN_HITS_125",
    "SHARPE_080",
    "SHARPE_125",
]
