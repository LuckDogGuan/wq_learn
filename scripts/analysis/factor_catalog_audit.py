"""Read-only BRAIN D1 dataset and field inventory. Writes resumable research artifacts."""

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime, timezone
import json
from pathlib import Path
import sys
import time

import requests

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "wq_research_v2" / "src"))
from wq_research_v2.auth_session import BrainAuthSession


def load_rows(path):
    if not path.exists():
        return []
    with path.open(encoding="utf-8") as handle:
        return [json.loads(line) for line in handle if line.strip()]


def append_rows(path, rows):
    with path.open("a", encoding="utf-8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False, separators=(",", ":")) + "\n")


def category_id(value):
    return value.get("id") if isinstance(value, dict) else value


def compact(row, coord, dataset=None):
    keys = ("id", "name", "category", "subcategory", "fieldCount", "coverage",
            "dateCoverage", "alphaCount", "userCount", "type", "pyramidMultiplier",
            "dateCreated", "dateUpdated", "underutilized")
    result = {key: row[key] for key in keys if key in row}
    for key in ("category", "subcategory"):
        result[key] = category_id(result.get(key))
    result.update(region=coord[0], universe=coord[1], delay=1)
    if dataset is not None:
        result["dataset"] = category_id(row.get("dataset")) or dataset
    return result


def fetch(client, coord, endpoint, dataset=None):
    base = dict(instrumentType="EQUITY", region=coord[0], universe=coord[1], delay=1, limit=50)
    if dataset:
        base["dataset.id"] = dataset
    unique = {}
    expected = None
    offset = 0
    issue = None
    pages = 0
    while expected is None or offset < expected:
        for attempt in range(3):
            try:
                response = client.get(endpoint, params={**base, "offset": offset}, timeout=25)
            except requests.RequestException as exc:
                issue = type(exc).__name__
                time.sleep(3 * (attempt + 1))
                continue
            if response.status_code == 429:
                issue = "HTTP 429"
                wait = response.headers.get("Retry-After", "5")
                time.sleep(max(5, float(wait)) if wait.replace(".", "", 1).isdigit() else 5)
                continue
            if response.ok:
                issue = None
                break
            issue = f"HTTP {response.status_code}"
            if response.status_code < 500:
                break
            time.sleep(3 * (attempt + 1))
        if issue:
            break
        payload = response.json()
        total = payload.get("count")
        rows = payload.get("results", [])
        pages += 1
        time.sleep(0.3)
        if expected is None:
            expected = total
        elif total != expected:
            issue = f"count drift {expected}->{total}"
            expected = max(expected, total)
        for row in rows:
            if row.get("id"):
                unique[row["id"]] = compact(row, coord, dataset)
        if not rows:
            if offset < expected:
                issue = "empty page before count"
            break
        offset += len(rows)
        if len(rows) < 50 and offset < expected:
            issue = "short page before count"
            break
    state = dict(region=coord[0], universe=coord[1], dataset=dataset, reported_count=expected,
                 unique_rows=len(unique), pages=pages,
                 complete=expected is not None and expected == len(unique) and not issue,
                 issue=issue, observed_at=datetime.now(timezone.utc).isoformat())
    return list(unique.values()), state


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--datasets-only", action="store_true")
    parser.add_argument("--jobs-file", type=Path,
                        help="Optional JSON list of [region, universe, dataset] in research priority order")
    args = parser.parse_args()
    out = args.output
    out.mkdir(parents=True, exist_ok=True)
    client = BrainAuthSession()
    client.authenticate()
    options = json.loads((out / "options.json").read_text(encoding="utf-8"))
    coords = [(r["Region"], u) for r in options for u in r["Universe"]]
    priority = [("EUR", "TOP1200"), ("EUR", "TOP2500"), ("USA", "TOP3000"),
                ("ASI", "MINVOL1M"), ("GLB", "TOP3000"), ("GLB", "TOPDIV3000"),
                ("GBR", "TOP700"), ("IND", "TOP500"), ("DEU", "TOP500"),
                ("CHN", "TOP2000U"), ("AMR", "TOP600")]
    priority = [coord for coord in priority if coord in coords]
    priority.extend(coord for coord in coords if coord not in priority)
    status_path = out / "progress.jsonl"
    done = {(r["region"], r["universe"], r["dataset"]) for r in load_rows(status_path) if r["complete"]}

    def collect(jobs, endpoint, output):
        with ThreadPoolExecutor(max_workers=args.workers) as pool:
            future_map = {pool.submit(fetch, client, c, endpoint, d): (c, d) for c, d in jobs}
            for future in as_completed(future_map):
                coord, dataset = future_map[future]
                try:
                    rows, state = future.result()
                except (ValueError, KeyError, requests.RequestException) as exc:
                    rows = []
                    state = dict(region=coord[0], universe=coord[1], dataset=dataset,
                                 reported_count=None, unique_rows=0, pages=0, complete=False,
                                 issue=type(exc).__name__, observed_at=datetime.now(timezone.utc).isoformat())
                append_rows(output, rows)
                append_rows(status_path, [state])
                if dataset is None or not state["complete"]:
                    print(f"{coord[0]}/{coord[1]} {dataset or 'datasets'} "
                          f"{state['unique_rows']}/{state['reported_count']} {state['issue'] or 'ok'}", flush=True)

    datasets_path = out / "datasets.jsonl"
    collect([(c, None) for c in priority if (*c, None) not in done], "/data-sets", datasets_path)
    if args.datasets_only:
        return
    datasets = {(row["region"], row["universe"], row["id"]): row for row in load_rows(datasets_path)}
    if args.jobs_file:
        requested = json.loads(args.jobs_file.read_text(encoding="utf-8"))
        jobs = [((r, u), d) for r, u, d in requested if (r, u, d) not in done]
        missing = [(*coord, dataset) for coord, dataset in jobs if (*coord, dataset) not in datasets]
        if missing:
            raise ValueError(f"Unknown dataset coordinates in jobs file: {missing}")
        collect(jobs, "/data-fields", out / "fields.jsonl")
        return
    for coord in priority:
        jobs = [(coord, dataset) for (r, u, dataset), row in datasets.items()
                if (r, u) == coord and (r, u, dataset) not in done]
        # Short catalogs first expose more distinct categories rapidly.
        jobs.sort(key=lambda job: datasets[(*job[0], job[1])].get("fieldCount") or 0)
        collect(jobs, "/data-fields", out / "fields.jsonl")
        print(f"{coord[0]}/{coord[1]} field phase finished, {len(jobs)} datasets", flush=True)


if __name__ == "__main__":
    main()
