#!/usr/bin/env python3
"""P03-A agent-1 coverage / dedup / triviality audit of the p07 vector corpus.

Reads analysis/gameplay/scoring_vectors.json and scoring_recovered.json only.
"""
import collections
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EVID = Path(__file__).resolve().parent


def canon(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def trivial_kind(e):
    if e is None:
        return "null"
    if e is False:
        return "false"
    if e is True:
        return None  # positive boolean expectation is not trivial
    if isinstance(e, (int, float)) and not isinstance(e, bool) and e == 0:
        return "zero"
    if e == "":
        return "empty_string"
    if e == []:
        return "empty_list"
    if e == {}:
        return "empty_object"
    return None


def main():
    doc = json.loads((ROOT / "analysis/gameplay/scoring_vectors.json").read_text(encoding="utf-8"))
    dossier = json.loads((ROOT / "analysis/gameplay/scoring_recovered.json").read_text(encoding="utf-8"))
    vecs = doc["vectors"]
    ids = [v["id"] for v in vecs]
    id_set = set(ids)
    runners = collections.Counter(v["runner"] for v in vecs)

    exact = collections.defaultdict(list)
    ridup = collections.defaultdict(list)
    for v in vecs:
        exact[(v["runner"], canon(v["inputs"]), canon(v["expected"]))].append(v["id"])
        ridup[(v["runner"], canon(v["inputs"]))].append((v["id"], canon(v["expected"])))
    exact_dups = [g for g in exact.values() if len(g) > 1]
    conflicting_inputs = [k for k, g in ridup.items() if len({e for _, e in g}) > 1]
    same_inputs = [g for g in ridup.values() if len(g) > 1]

    dossier_refs = set()
    per_item = {}
    for item_id, item in dossier["items"].items():
        vs = list(item.get("vectors", []))
        per_item[item_id] = {"count": len(vs), "status": item.get("status"), "blockers": item.get("blockers", [])}
        dossier_refs.update(vs)
    missing_refs = sorted(dossier_refs - id_set)
    unreferenced = sorted(id_set - dossier_refs)

    unit_counts = collections.Counter()
    unit_runners = collections.defaultdict(set)
    for v in vecs:
        for u in v.get("units", []):
            unit_counts[u] += 1
            unit_runners[u].add(v["runner"])

    # triviality / polarity
    trig = collections.defaultdict(collections.Counter)
    per_runner_trivial = collections.defaultdict(collections.Counter)
    for v in vecs:
        k = trivial_kind(v["expected"])
        if k:
            trig[k][v["runner"]] += 1
            per_runner_trivial[v["runner"]][k] += 1
    trivial_total = sum(sum(c.values()) for c in trig.values())

    bool_polarity = {}
    for v in vecs:
        if isinstance(v["expected"], bool):
            bool_polarity.setdefault(v["runner"], {"true": 0, "false": 0})
            bool_polarity[v["runner"]]["true" if v["expected"] else "false"] += 1
    skewed_bool = {
        r: p for r, p in bool_polarity.items()
        if p["true"] == 0 or p["false"] == 0 or (min(p.values()) == 1 and sum(p.values()) >= 3)
    }

    all_trivial_runners = [
        r for r in runners
        if sum(per_runner_trivial[r].values()) == runners[r]
    ]
    units_without_non_trivial = []
    for u in sorted(unit_counts):
        bad = True
        for v in vecs:
            if u in v.get("units", []) and trivial_kind(v["expected"]) is None:
                bad = False
                break
        if bad:
            units_without_non_trivial.append(u)

    # numeric/rng-style boundary hints: min/max magnitudes in inputs
    bool_runners_positive = {r: p["true"] for r, p in bool_polarity.items()}

    report = {
        "vectors": len(vecs),
        "unique_ids": len(id_set),
        "runners": len(runners),
        "runner_counts": dict(sorted(runners.items(), key=lambda kv: (-kv[1], kv[0]))),
        "units": len(unit_counts),
        "unit_counts": dict(sorted(unit_counts.items())),
        "unit_runner_counts": {u: len(rs) for u, rs in sorted(unit_runners.items())},
        "duplicate_exact_full_vectors": len(exact_dups),
        "duplicate_runner_input_groups": len(same_inputs),
        "conflicting_same_runner_input_diff_expected": len(conflicting_inputs),
        "dossier": {
            "items": len(per_item),
            "referenced_unique_vectors": len(dossier_refs),
            "missing_from_corpus": missing_refs,
            "unreferenced_corpus_vectors": len(unreferenced),
            "referenced_total_refs": sum(x["count"] for x in per_item.values()),
        },
        "triviality": {
            "total_falsy_or_empty_expected": trivial_total,
            "by_kind": {k: {"total": sum(c.values()), "runners": dict(c)} for k, c in trig.items()},
            "runners_all_trivial": all_trivial_runners,
            "units_without_non_trivial_vector": units_without_non_trivial,
        },
        "boolean_polarity": bool_polarity,
        "boolean_polarity_skewed": skewed_bool,
    }
    out = EVID / "vector_coverage_audit.json"
    out.write_text(json.dumps(report, indent=2, ensure_ascii=False), encoding="utf-8")
    print(f"[coverage] vectors={len(vecs)} unique_ids={len(id_set)} runners={len(runners)} units={len(unit_counts)}")
    print(f"[dedup] exact_dups={len(exact_dups)} duplicate_runner_inputs={len(same_inputs)} conflicting={len(conflicting_inputs)}")
    print(f"[dossier] items={len(per_item)} referenced_unique={len(dossier_refs)} missing={len(missing_refs)} unreferenced={len(unreferenced)}")
    print(f"[triviality] falsy/empty_expected={trivial_total}/{len(vecs)} runners_all_trivial={len(all_trivial_runners)} units_no_non_trivial={units_without_non_trivial}")
    for k, c in report["triviality"]["by_kind"].items():
        print(f"  kind {k}: {c['total']} -> {c['runners']}")
    print("[boolean polarity]")
    for r, p in sorted(bool_polarity.items()):
        print(f"  {r}: true={p['true']} false={p['false']}")
    print(f"[boolean skew] {json.dumps(skewed_bool, ensure_ascii=False)}")
    print(f"[report] {out}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
