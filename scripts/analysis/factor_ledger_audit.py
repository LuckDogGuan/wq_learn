"""Rebuild the read-only factor coverage report from exported audit evidence.

Inputs are CSV/GZIP snapshots and optional paginated field/dataset JSONL files.
No platform calls or writes to simulation ledgers are performed here.
"""
from __future__ import annotations

import argparse
import collections
import csv
import gzip
import json
import pathlib
import sqlite3
import sys

ROOT = pathlib.Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "wq_research_v2" / "src"))
from wq_research_v2.expr_validator import (  # noqa: E402
    BinOpNode, CallNode, IdentNode, LiteralNode, UnaryOpNode, _Parser, tokenize,
    normalize_expression,
)

Counter = collections.Counter
GROUPS = {"country", "currency", "exchange", "market", "sector", "industry", "subindustry",
          "true", "false", "nan", "inf", "none"}
COMPLETE = {"COMPLETED_QUICK", "COMPLETED_FULL"}
METRICS = ("sharpe", "fitness", "turnover", "margin", "returns", "sharpe_2y", "rn_sharpe", "rn_fitness")


def csv_input(directory, stem):
    with gzip.open(directory / (stem + ".csv.gz"), "rt", encoding="utf-8", newline="") as stream:
        yield from csv.DictReader(stream)


def jsonlines(path):
    if path.is_file():
        with path.open(encoding="utf-8") as stream:
            for line in stream:
                if line.endswith("\n") and line.strip():
                    yield json.loads(line)


def read_json(value, default):
    return json.loads(value) if value else default


def number(value):
    return float(value) if value not in ("", None) else None


def csv_output(path, rows, columns=None):
    rows = list(rows)
    if columns is None:
        columns = list(dict.fromkeys(key for row in rows for key in row))
    with path.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns)
        writer.writeheader()
        writer.writerows(rows)


def coord(row):
    return str(row.get("region") or "UNKNOWN"), str(row.get("universe") or "UNKNOWN"), str(row.get("delay", 1))


def category_id(value):
    return value.get("id", "") if isinstance(value, dict) else (value or "")


def load_catalog(snapshot):
    datasets, fields, live_datasets, live_fields = {}, {}, {}, {}
    db = ROOT / "data/wq_v2_ledger.db"
    with sqlite3.connect(db.resolve().as_uri() + "?mode=ro", uri=True) as c:
        for r, u, ds, d, cat in c.execute("SELECT region,universe,dataset_id,delay,category_id FROM legacy_datasets"):
            if cat:
                datasets[(r, u, str(d), ds)] = cat
    for row in csv_input(snapshot, "legacy_remote_datasets"):
        if row["category"]:
            datasets[(*coord(row), row["id"])] = row["category"]
    local_metadata = sorted((ROOT / "data/job_os/metadata").glob("*.json"))
    remote_metadata = sorted((snapshot / "remote_metadata").glob("*.json"))
    for path in local_metadata + remote_metadata:
        blob = json.loads(path.read_text(encoding="utf-8-sig"))
        for row in blob.get("fields", []):
            key = (*coord(blob), row["id"])
            ds = category_id(row.get("dataset"))
            cat = category_id(row.get("category"))
            origin = "guangzhou_metadata" if path in remote_metadata else "historical_metadata"
            fields[key] = (ds, cat, row.get("type", ""), origin)
            if ds and cat:
                datasets[(*coord(blob), ds)] = cat
    for row in jsonlines(snapshot / "catalog/datasets.jsonl"):
        key = (*coord(row), row["id"])
        datasets[key] = category_id(row.get("category"))
        live_datasets[key] = row
    for row in jsonlines(snapshot / "catalog/fields.jsonl"):
        ds = category_id(row.get("dataset"))
        cat = category_id(row.get("category"))
        key = (*coord(row), row["id"])
        fields[key] = (ds, cat, row.get("type", ""), "live_catalog")
        live_fields[key] = row
    by_ds = collections.defaultdict(set)
    for key, cat in datasets.items():
        if cat:
            by_ds[key[-1]].add(cat)
    return datasets, fields, live_datasets, live_fields, by_ds


def analyze_expression(expression):
    """Use the repository lexer and AST, preserving branch/field reuse in skeletons."""
    root = _Parser(tokenize(expression)).parse()
    ops, roles, edges, fields, field_names = Counter(), set(), set(), set(), {}

    def visit(node, parent="", argument="", depth=0):
        if isinstance(node, CallNode):
            name = node.name
            children = list(enumerate(node.args)) + list(node.kwargs.items())
        elif isinstance(node, BinOpNode):
            name = "binary:" + node.op
            children = [(0, node.left), (1, node.right)]
        elif isinstance(node, UnaryOpNode):
            name = "unary:" + node.op
            children = [(0, node.operand)]
        elif isinstance(node, IdentNode):
            if node.name.lower() in GROUPS:
                return "group_or_constant"
            fields.add(node.name)
            return "F" + str(field_names.setdefault(node.name, len(field_names) + 1))
        elif isinstance(node, LiteralNode):
            return "NUM" if isinstance(node.value, (int, float)) else "STR"
        else:
            raise TypeError(type(node))
        ops[name] += 1
        leaf = any(isinstance(child, IdentNode) and child.name.lower() not in GROUPS for _, child in children)
        roles.add((name, "root" if depth == 0 else ("input_adjacent" if leaf else "intermediate")))
        if leaf and depth == 0:
            roles.add((name, "input_adjacent"))
        if parent:
            edges.add((parent, name, str(argument)))
        return name + "(" + ",".join((str(key) + "=" if isinstance(key, str) else "") + visit(child, name, key, depth + 1) for key, child in children) + ")"

    skeleton = visit(root)
    return ops, roles, edges, fields, skeleton


def historical_rows(snapshot):
    for row in csv_input(snapshot, "tasks"):
        row["source"] = "guangzhou_main"
        yield row
    for row in csv_input(snapshot, "isolated_tasks"):
        row["source"] = "guangzhou_asi_isolated"
        yield row
    for row in csv_input(snapshot, "legacy_remote_alphas"):
        if row["type"] != "REGULAR":
            continue
        row.update(source="guangzhou_legacy_archive", expression=row["regular_code"],
                   status="LEGACY_OBSERVED", simulation_mode="LEGACY_ARCHIVE")
        yield row
    for path in sorted(snapshot.glob("*_parents.csv.gz")):
        for raw in csv_input(snapshot, path.name.removesuffix(".csv.gz")):
            receipt = read_json(raw["receipt"], {})
            parent = receipt.get("parent") or {}
            for child in receipt.get("children", []):
                evidence = child.get("evidence") or {}
                if evidence.get("id"):
                    settings = dict(parent.get("settings") or {}, region=evidence.get("region"), universe=child.get("universe"))
                    yield dict(alpha_id=evidence["id"], region=settings["region"], universe=settings["universe"],
                               delay=settings.get("delay"), expression=parent.get("expression", ""),
                               status="ARC_CHILD_OBSERVED", simulation_mode="ARC", source=path.name,
                               settings_json=json.dumps(settings), **{m: evidence.get(m) for m in METRICS})


def is_observed(row):
    return row["status"] in COMPLETE | {"ARC_CHILD_OBSERVED", "LEGACY_OBSERVED"} and number(row.get("sharpe")) is not None


def checks(row):
    items = read_json(row.get("checks_json"), [])
    return items if isinstance(items, list) else items.get("checks", [])


def score_bucket(row):
    sh, fit = number(row.get("sharpe")), number(row.get("fitness"))
    return (int(sh is not None and sh >= 0.8), int(sh is not None and sh >= 1.25),
            int(sh is not None and fit is not None and sh > 2 and fit > 2))


def main(snapshot, out):
    out.mkdir(parents=True, exist_ok=True)
    dsmap, fmap, live_ds, live_fields, by_ds = load_catalog(snapshot)
    allowed = json.loads((ROOT / "wq_research_v2/config/operators_gold_81.json").read_text(encoding="utf-8"))["allowed_operators_gold_81"]
    status, sources, parse_errors, duplicates, raw_regions = Counter(), Counter(), Counter(), Counter(), Counter()
    raw_operator_status, raw_operator_roles, raw_field_status, raw_parse_errors = Counter(), Counter(), Counter(), Counter()
    raw_dataset_status = Counter()
    batch_funnel = collections.defaultdict(Counter)
    batch_coordinates = {}
    union_ids, union_count = set(), Counter()
    duplicate_alpha_variants = []
    main_count, context_count, edge_count, skeletons, settings_count = Counter(), Counter(), Counter(), Counter(), Counter()
    union_skeletons = Counter()
    main_ops, main_op_hits, all_ops, fields_count, dataset_count, field_pairs, categories_pairs = Counter(), Counter(), Counter(), Counter(), Counter(), Counter(), Counter()
    union_field_count, union_dataset_count = Counter(), Counter()
    regional = collections.defaultdict(Counter)
    field_scores = collections.defaultdict(Counter)
    candidate_rows, baselines, linked = [], {}, []
    ast_cache = {}
    main_keys = set()
    all_fields_unmapped = Counter()
    main_full_checks, regional_ops, regional_skeletons, regional_failures = Counter(), Counter(), Counter(), Counter()
    pyramid_counts = Counter()

    def dataset_cat(c, dataset):
        if (*c, dataset) in dsmap:
            return dsmap[(*c, dataset)]
        choices = by_ds.get(dataset, set())
        return next(iter(choices)) if len(choices) == 1 else "UNKNOWN"

    for row in historical_rows(snapshot):
        source = row["source"]
        sources[(source, row.get("status", ""))] += 1
        if source == "guangzhou_main":
            status[row["status"]] += 1
            raw_regions[(*coord(row), row["status"])] += 1
            raw_dataset_status[(*coord(row), row.get("dataset_id") or "UNKNOWN", row["status"])] += 1
            batch_funnel[row["batch_id"]][row["status"]] += 1
            batch_coordinates[row["batch_id"]] = dict(region=row["region"], universe=row["universe"],
                                                      mode=row["simulation_mode"], queue_type=row["queue_type"], source_side=row["source_side"])
            raw_expression = row.get("expression") or ""
            try:
                raw_tree = ast_cache.get(raw_expression)
                if raw_tree is None:
                    raw_tree = analyze_expression(raw_expression)
                    ast_cache[raw_expression] = raw_tree
            except (SyntaxError, RecursionError, ValueError):
                raw_parse_errors[row["status"]] += 1
            else:
                for operator in raw_tree[0]:
                    raw_operator_status[(operator, row["status"])] += 1
                for operator, role in raw_tree[1]:
                    raw_operator_roles[(operator, row["status"], role)] += 1
                for identifier in raw_tree[3]:
                    raw_field_status[(*coord(row), identifier, row["status"])] += 1
        if str(row.get("delay")) != "1" or not is_observed(row):
            continue
        c = coord(row)
        aid = row.get("alpha_id") or ""
        if aid and aid in union_ids:
            duplicates[source] += 1
            if source == "guangzhou_main" and aid in baselines:
                first = baselines[aid]
                old_tree, new_tree = ast_cache.get(first["expression"]), ast_cache.get(row["expression"])
                duplicate_alpha_variants.append(dict(
                    alpha_id=aid, region=row["region"], universe=row["universe"], mode=row["simulation_mode"],
                    first_task_id=first["task_id"], duplicate_task_id=row["task_id"],
                    first_dataset=first["dataset_id"], duplicate_dataset=row["dataset_id"],
                    first_field=first["primary_field_id"], duplicate_field=row["primary_field_id"],
                    first_expression=first["expression"], duplicate_expression=row["expression"],
                    settings_equal=first["settings_json"]==row["settings_json"],
                    metrics_equal=all(number(first.get(k))==number(row.get(k)) for k in METRICS),
                    same_structure=bool(old_tree and new_tree and old_tree[4]==new_tree[4]),
                ))
            continue
        if aid:
            union_ids.add(aid)
        union_count[(source, *c)] += 1
        expr = row.get("expression") or ""
        is_main = source == "guangzhou_main"
        if is_main and aid:
            baselines[aid] = {k: row.get(k) for k in ("region", "universe", "simulation_mode", "expression", "settings_json", "dataset_id", "primary_field_id", "parent_baseline_alpha_id", "parent_quick_task_id", "single_changed_axis", "alpha_id", "task_id", *METRICS)}
            if row.get("parent_baseline_alpha_id") or row.get("parent_quick_task_id"):
                linked.append(baselines[aid])
        try:
            ast = ast_cache.get(expr)
            if ast is None:
                ast = analyze_expression(expr)
                ast_cache[expr] = ast
        except (SyntaxError, RecursionError, ValueError):
            parse_errors[source] += 1
            continue
        ops, roles, edges, field_ids, skeleton = ast
        union_skeletons[skeleton] += 1
        primary_ds = row.get("dataset_id") or ""
        primary_field = row.get("primary_field_id") or ""
        if not primary_ds and primary_field and (*c, primary_field) in fmap:
            primary_ds = fmap[(*c, primary_field)][0]
        primary_cat = dataset_cat(c, primary_ds) if primary_ds else category_id(row.get("category")) or "UNKNOWN"
        actual_cats, actual_ds = set(), set()
        if primary_ds:
            actual_ds.add(primary_ds)
        if primary_cat != "UNKNOWN":
            actual_cats.add(primary_cat)
        unknown_fields = []
        for field in field_ids:
            meta = fmap.get((*c, field))
            if meta:
                ds, cat, typ, origin = meta
                if ds:
                    actual_ds.add(ds)
                if cat:
                    actual_cats.add(cat)
            elif field == primary_field and primary_ds:
                ds, cat, typ, origin = primary_ds, primary_cat, "", "ledger_primary"
            else:
                ds, cat, typ, origin = "", "UNKNOWN", "", "unmapped"
                unknown_fields.append(field)
            union_field_count[(*c, ds, field)] += 1
            if is_main:
                fields_count[(*c, ds, cat, field, typ, origin)] += 1
                s = field_scores[(*c, ds, field)]
                h08, h125, h22 = score_bucket(row)
                s.update({"sh08": h08, "sh125": h125, "double2": h22})
                if origin == "unmapped":
                    all_fields_unmapped[(*c, field)] += 1
        for ds in actual_ds:
            union_dataset_count[(*c, ds)] += 1
            if is_main:
                dataset_count[(*c, ds)] += 1
        all_ops.update(ops.keys())
        if not is_main:
            continue
        observed_checks = checks(row) if row["status"] == "COMPLETED_FULL" else []
        pyramid = next((x for x in observed_checks if x.get("name") == "MATCHES_PYRAMID"), {})
        pyramid_cats = {item["name"].split("/")[-1].lower() for item in pyramid.get("pyramids", [])
                        if isinstance(item.get("name"), str) and item["name"].startswith(c[0] + "/D1/")}
        if pyramid_cats:
            pyramid_counts[(len(pyramid_cats), str(pyramid.get("effective")))] += 1
        if primary_cat == "UNKNOWN":
            established = pyramid_cats or (actual_cats if not unknown_fields else set())
            if established:
                primary_cat = "+".join(sorted(established))
        coord_cat = (*c, primary_cat)
        m = regional[coord_cat]
        m.update({"parsed": 1, "quick": int(row["status"] == "COMPLETED_QUICK"), "full": int(row["status"] == "COMPLETED_FULL")})
        h08, h125, h22 = score_bucket(row)
        m.update({"sh08": h08, "sh125": h125, "double2": h22, "unmapped_expression": int(bool(unknown_fields))})
        batch_funnel[row["batch_id"]].update({"unique_parsed": 1, "sh08": h08, "sh125": h125, "double2": h22})
        if pyramid_cats:
            categories_pairs[(*c, "+".join(sorted(pyramid_cats)), "PLATFORM_PYRAMID")] += 1
        elif unknown_fields:
            categories_pairs[(*c, "+".join(sorted(actual_cats)) or "UNKNOWN", "PARTIAL")] += 1
        else:
            categories_pairs[(*c, "+".join(sorted(actual_cats)) or "UNKNOWN", "RESOLVED")] += 1
        if len(field_ids) > 1:
            field_pairs[(*c, "MULTI_FIELD", len(field_ids))] += 1
        for name, calls in ops.items():
            main_count[name] += calls
            main_ops[name] += 1
            main_op_hits[(name, "sh08")] += h08
            main_op_hits[(name, "sh125")] += h125
            main_op_hits[(name, "double2")] += h22
            regional_ops[(*coord_cat, name)] += 1
        for name, role in roles:
            context_count[(name, role)] += 1
        edge_count.update(edges)
        skeletons[skeleton] += 1
        regional_skeletons[(*coord_cat, skeleton)] += 1
        settings = read_json(row.get("settings_json"), {})
        for key in ("neutralization", "decay", "truncation", "maxTrade", "nanHandling", "pasteurization", "maxPosition", "testPeriod"):
            settings_count[(*c, key, str(settings.get(key, "UNKNOWN")))] += 1
        canon = row.get("canonical_dedup_key") or normalize_expression(expr) + json.dumps(settings, sort_keys=True)
        main_keys.add(canon)
        if row["status"] == "COMPLETED_FULL":
            failures = [x["name"] for x in observed_checks if x.get("result") == "FAIL" and "name" in x]
            main_full_checks.update(failures)
            regional_failures.update((*coord_cat, failure) for failure in failures)
            if observed_checks:
                m["full_with_checks"] += 1
                if not failures:
                    m["full_no_recorded_fail"] += 1
            if len(failures) <= 2 and observed_checks and number(row.get("sharpe")) is not None and number(row["sharpe"]) >= 1.25:
                category_state = ("OVER_TWO_OR_EFFECTIVE_ZERO" if len(pyramid_cats) > 2 or pyramid.get("effective") == 0 else
                                  "PYRAMID_EVIDENCE" if pyramid_cats and pyramid.get("effective") is not None else "CATEGORY_EVIDENCE_PENDING")
                candidate_rows.append({**{k: row.get(k) for k in ("alpha_id", "region", "universe", "dataset_id", "primary_field_id", "expression", "settings_json", *METRICS)},
                                       "category": primary_cat, "pyramid_categories": "+".join(sorted(pyramid_cats)),
                                       "pyramid_effective": pyramid.get("effective"), "category_state": category_state,
                                       "recorded_failures": "|".join(failures), "completed_at_utc": row.get("completed_at_utc")})

    # Historical screen evidence is quoted only with its observation timestamp.
    for endpoint in ("ra_sc", "ra_pc", "ra_final"):
        screen = {}
        for row in csv_input(snapshot, endpoint):
            key = row["alpha_id"]
            if key not in screen or row["observed_at_utc"] >= screen[key]["observed_at_utc"]:
                screen[key] = row
        for candidate in candidate_rows:
            evidence = screen.get(candidate["alpha_id"])
            if evidence:
                candidate[endpoint + "_state"] = evidence["state"]
                candidate[endpoint + "_observed"] = evidence["observed_at_utc"]
                payload = read_json(evidence["evidence_json"], {})
                for k in ("max_corr", "max", "sc", "pc"):
                    if isinstance(payload.get(k), (float, int)):
                        candidate[endpoint + "_value"] = payload[k]

    # Keep explicit parent links and expose mode, settings and axis mismatches.
    task_baselines = {r["task_id"]: r for r in baselines.values() if r.get("task_id")}
    pairs = []
    possible_layer_swaps = []
    for child in linked:
        parent = baselines.get(child.get("parent_baseline_alpha_id")) or task_baselines.get(child.get("parent_quick_task_id"))
        if not parent or child["alpha_id"] == parent["alpha_id"]:
            continue
        a, b = read_json(parent["settings_json"], {}), read_json(child["settings_json"], {})
        changed = sorted(k for k in a.keys() | b.keys() if a.get(k) != b.get(k))
        pair = {"parent": parent["alpha_id"], "child": child["alpha_id"], "region": child["region"], "universe": child["universe"],
                "mode": str(parent["simulation_mode"]) + "→" + str(child["simulation_mode"]), "same_coordinate": parent["region"] == child["region"] and parent["universe"] == child["universe"],
                "declared_axis": child.get("single_changed_axis"), "changed_settings": "|".join(changed),
                "expression_changed": parent["expression"] != child["expression"], "parent_expression": parent["expression"], "child_expression": child["expression"]}
        for metric in METRICS:
            x, y = number(parent.get(metric)), number(child.get(metric))
            pair[metric + "_before"] = x
            pair[metric + "_after"] = y
            pair[metric + "_delta"] = round(y - x, 8) if x is not None and y is not None else None
        pairs.append(pair)
        if pair["same_coordinate"] and pair["mode"] == "FULL→FULL" and not changed and pair["expression_changed"]:
            old_tree, new_tree = ast_cache.get(parent["expression"]), ast_cache.get(child["expression"])
            if old_tree and new_tree and old_tree[0] == new_tree[0] and old_tree[3] == new_tree[3] and old_tree[4] != new_tree[4]:
                possible_layer_swaps.append({**pair, "parent_structure": old_tree[4], "child_structure": new_tree[4]})

    operator_rows = []
    for name in sorted(set(allowed) | set(main_ops) | set(all_ops)):
        operator_rows.append({"operator": name, "project_gold_allowed": name in allowed,
                              "main_observed_expressions": main_ops[name], "main_calls": main_count[name],
                              "root": context_count[(name, "root")], "input_adjacent": context_count[(name, "input_adjacent")],
                              "intermediate": context_count[(name, "intermediate")], "main_sh08": main_op_hits[(name, "sh08")],
                              "main_sh125": main_op_hits[(name, "sh125")], "main_double2": main_op_hits[(name, "double2")],
                              "main_sh08_rate": round(main_op_hits[(name, "sh08")] / main_ops[name], 6) if main_ops[name] else None,
                              "main_sh125_rate": round(main_op_hits[(name, "sh125")] / main_ops[name], 6) if main_ops[name] else None,
                              "all_sources_unique_alpha_expressions": all_ops[name]})
    csv_output(out / "算子层序.csv", operator_rows)
    csv_output(out / "算子任务状态.csv", (dict(operator=o, project_gold_allowed=o in allowed, status=s,
            raw_task_rows=raw_operator_status[(o,s)], root=raw_operator_roles[(o,s,"root")],
            input_adjacent=raw_operator_roles[(o,s,"input_adjacent")], intermediate=raw_operator_roles[(o,s,"intermediate")])
            for o in sorted(set(allowed) | {key[0] for key in raw_operator_status}) for s in sorted(status)))
    csv_output(out / "字段任务状态.csv", (dict(region=r,universe=u,delay=d,field=f,status=s,raw_task_rows=n)
                                            for (r,u,d,f,s),n in sorted(raw_field_status.items())))
    csv_output(out / "数据集任务状态.csv", (dict(region=r,universe=u,delay=d,recorded_dataset_label=ds,status=s,raw_task_rows=n)
                                              for (r,u,d,ds,s),n in sorted(raw_dataset_status.items())))
    csv_output(out / "算子相邻关系.csv", (dict(outer=a, inner=b, argument=k, main_observed=n,
                            reversed_any_argument=sum(edge_count.get((b, a, x), 0) for x in {key[2] for key in edge_count if key[:2] == (b, a)}))
                            for (a, b, k), n in edge_count.most_common()))
    csv_output(out / "表达式骨架.csv", (dict(skeleton=s, main_observed=n) for s, n in skeletons.most_common()))
    csv_output(out / "全历史表达式骨架.csv", (dict(skeleton=s, main_observed=skeletons[s], guangzhou_observed=n) for s, n in union_skeletons.most_common()))
    csv_output(out / "地区类别算子.csv", (dict(region=r, universe=u, delay=d, category=c, operator=o, main_observed=n)
                                        for (r,u,d,c,o),n in sorted(regional_ops.items())))
    csv_output(out / "地区类别骨架.csv", (dict(region=r, universe=u, delay=d, category=c, skeleton=s, main_observed=n)
                                       for (r,u,d,c,s),n in sorted(regional_skeletons.items())))
    csv_output(out / "地区类别失败项.csv", (dict(region=r, universe=u, delay=d, category=c, failure=f, full_fail_count=n)
                                          for (r,u,d,c,f),n in sorted(regional_failures.items())))
    csv_output(out / "地区漏斗.csv", (dict(region=r, universe=u, delay=d, status=s, raw_rows=n)
                                     for (r,u,d,s),n in sorted(raw_regions.items())))
    csv_output(out / "实验批次漏斗.csv", (dict(batch_id=b, **batch_coordinates[b], **dict(m),
            raw_total=sum(m[s] for s in status), observed_task_rows=m["COMPLETED_QUICK"]+m["COMPLETED_FULL"])
            for b,m in sorted(batch_funnel.items())))
    csv_output(out / "配置分布.csv", (dict(region=r, universe=u, delay=d, setting=k, value=v, main_observed=n)
                                     for (r,u,d,k,v),n in sorted(settings_count.items())))
    csv_output(out / "字段使用.csv", (dict(region=r, universe=u, delay=d, dataset=ds, category=ct, field=f, field_type=t, metadata_source=o,
                                     observed=n, all_sources_unique_alpha=union_field_count[(r,u,d,ds,f)], **dict(field_scores[(r,u,d,ds,f)]))
                                     for (r,u,d,ds,ct,f,t,o),n in sorted(fields_count.items())))
    csv_output(out / "全历史字段使用.csv", (dict(region=r, universe=u, delay=d, dataset=ds, field=f,
                                               category=dataset_cat((r,u,d),ds) if ds else "UNKNOWN", observed_unique_alpha=n)
                                               for (r,u,d,ds,f),n in sorted(union_field_count.items())))
    csv_output(out / "类别组合.csv", (dict(region=r, universe=u, delay=d, categories=ct, mapping_state=s, main_observed=n)
                                     for (r,u,d,ct,s),n in sorted(categories_pairs.items())))
    csv_output(out / "单轴父子证据.csv", pairs)
    csv_output(out / "重复Alpha表达式关联.csv", duplicate_alpha_variants)
    csv_output(out / "换层父子候选对照.csv", possible_layer_swaps, list(pairs[0]) + ["parent_structure", "child_structure"])
    csv_output(out / "候选改善线索.csv", sorted(candidate_rows, key=lambda row: (-float(row.get("margin") or 0), row["alpha_id"])))
    csv_output(out / "数据集覆盖.csv", (dict(region=r, universe=u, delay=d, dataset=ds, category=dataset_cat((r,u,d),ds),
                                    main_observed=dataset_count[(r,u,d,ds)], historical_unique_alpha=union_dataset_count[(r,u,d,ds)],
                                    live_field_count=live_ds.get((r,u,d,ds), {}).get("fieldCount", ""), live_dataset_visible=(r,u,d,ds) in live_ds)
                                    for r,u,d,ds in sorted(set(dataset_count)|set(union_dataset_count)|set(live_ds))))
    current_field_rows = []
    for (r,u,d,f), meta in sorted(live_fields.items()):
        ds = category_id(meta.get("dataset"))
        n = union_field_count[(r,u,d,ds,f)] + union_field_count[(r,u,d,"",f)]
        current_field_rows.append(dict(region=r,universe=u,delay=d,dataset=ds,category=category_id(meta.get("category")),field=f,
                                       type=meta.get("type"),coverage=meta.get("coverage"),date_coverage=meta.get("dateCoverage"),
                                       platform_alpha_count=meta.get("alphaCount"), observed_unique_alpha=n))
    csv_output(out / "实时字段覆盖.csv", current_field_rows, list(current_field_rows[0]) if current_field_rows else ["region","universe","delay","dataset","category","field","type","observed_unique_alpha"])
    csv_output(out / "地区类别统计.csv", (dict(region=r,universe=u,delay=d,category=cat,**dict(m)) for (r,u,d,cat),m in sorted(regional.items())))
    csv_output(out / "来源统计.csv", (dict(source=s,status=t,rows=n,duplicate_alpha_ids=duplicates[s]) for (s,t),n in sorted(sources.items())))
    jobs = collections.defaultdict(Counter)
    for row in csv_input(snapshot, "managed_jobs"):
        key = (row["region"], row["universe"], row["stage_band"], row["sim_mode"], row["state"])
        jobs[key]["jobs"] += 1
        jobs[key]["planned_items"] += int(row["planned_items"] or 0)
    csv_output(out / "JobOS作业状态.csv", (dict(region=r, universe=u, stage=s, mode=m, state=t, **dict(v))
                                         for (r,u,s,m,t),v in sorted(jobs.items())))
    daily = Counter((r["ny_day"], r["state"]) for r in csv_input(snapshot,"job_daily"))
    csv_output(out / "JobOS每日终检历史状态.csv", (dict(ny_day=d,state=s,rows=n) for (d,s),n in sorted(daily.items())))
    csv_output(out / "平台活动快照.csv", csv_input(snapshot,"quota_activity"), ["platform_day","activity_count","observed_after_utc"])
    arc_quota = []
    for path in sorted(p for p in snapshot.glob("*_batches.csv.gz") if p.name.startswith(("arc_", "pilot_"))):
        for record in csv_input(snapshot,path.name.removesuffix(".csv.gz")):
            arc_quota.append({"source":path.name, **{k: record[k] for k in ("id","state","size","day","reserved","actual")}})
    csv_output(out / "ARC额度回执.csv", arc_quota)
    historical_matches = []
    for filename, id_key, variant_key in (("待验证实验表达式.csv", "idea_id", "variant"),
                                          ("严格换层扩展实验.csv", "group_id", "arm")):
        experiments = out.parent / filename
        if experiments.is_file():
            with experiments.open(encoding="utf-8-sig", newline="") as stream:
                for row in csv.DictReader(stream):
                    shape = analyze_expression(row["expression"])[4]
                    historical_matches.append(dict(source=filename, idea_id=row[id_key], variant=row[variant_key], skeleton=shape,
                                                   main_observed=skeletons[shape], guangzhou_observed=union_skeletons[shape]))
    if historical_matches:
        csv_output(out / "新骨架历史匹配.csv", historical_matches)
    result = dict(main_status=dict(status), main_parsed=sum(skeletons.values()), main_unique_canonical_keys=len(main_keys),
                  unique_skeletons=len(skeletons), historical_unique_skeletons=len(union_skeletons), top_25_skeletons=sum(n for _,n in skeletons.most_common(25)),
                  top_skeletons=skeletons.most_common(15), main_failures=main_full_checks.most_common(),
                  distinct_observed_alpha_ids=len(union_ids), deduped_observed_by_source=dict(Counter({s:sum(n for k,n in union_count.items() if k[0]==s) for s,*_ in union_count})),
                  parse_errors=dict(parse_errors), duplicate_alpha_ids=dict(duplicates),
                  duplicate_main_different_expression=sum(r["first_expression"]!=r["duplicate_expression"] for r in duplicate_alpha_variants),
                  duplicate_main_same_structure=sum(r["same_structure"] for r in duplicate_alpha_variants),
                  duplicate_main_same_metrics=sum(r["metrics_equal"] for r in duplicate_alpha_variants),
                  main_allowed_operator_observed=sum(main_ops[n]>0 for n in allowed), main_allowed_operator_unseen=[n for n in allowed if not main_ops[n]],
                  main_allowed_operator_attempted_without_observed=[n for n in allowed if not main_ops[n] and any(raw_operator_status[(n,s)] for s in ("COMPLETED_QUICK","COMPLETED_FULL","SUBMITTED","RESULTS_UNOBSERVED","SYNTAX_ERROR"))],
                  raw_expression_parse_errors_by_status=dict(raw_parse_errors),
                  all_sources_allowed_operator_unseen=[n for n in allowed if not all_ops[n]],
                  parent_link_pairs=len(pairs), same_coordinate_full_pairs=sum(p["same_coordinate"] and p["mode"]=="FULL→FULL" for p in pairs),
                  possible_layer_swap_pairs=len(possible_layer_swaps),
                  candidate_improvement_rows=len(candidate_rows), live_datasets=len(live_ds), live_fields=len(live_fields),
                  pyramid_category_evidence=[dict(categories=n,effective=e,full_rows=count) for (n,e),count in sorted(pyramid_counts.items())],
                  scope_notes=["main counts are unique observed Alpha IDs with parseable D1 AST, not raw task rows", "Guangzhou historical union dedup by Alpha ID; source priority main, isolated, remote archive, ARC", "Local data is used solely for historical category/field mapping, not Alpha coverage counts", "skeleton replaces numeric/string constants and group identifiers; preserves operator tree and repeated economic field identity", "operator performance bins are associations, not causal effects", "category mapping partial when identifiers lack metadata"])
    (out / "审计统计.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--snapshot", type=pathlib.Path, required=True)
    parser.add_argument("--out", type=pathlib.Path, required=True)
    args = parser.parse_args()
    main(args.snapshot, args.out)
