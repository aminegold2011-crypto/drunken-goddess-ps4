#!/usr/bin/env python3
"""agent-55 independent tam17 comparison: per-file conservation, regressions,
and marker scans for owner tree vs a50 OSS fix tree (tam17 helper review).

Usage (paths to compile_real.py JSON outputs):
  python compare_compile.py --baseline baseline.json \
      --owner owner_final.json --fix a50fix_final.json \
      --owner-pne path/to/PlayerNameEntry.cs --owner-oss path/to/OpeningStageScript.cs \
      --fix-oss path/to/a50/OpeningStageScript.cs
"""
import argparse
import json

TARGETS = [
    "WRMY/Opening/PlayerNameEntry.cs",
    "WRMY/Lobby/OpeningStageScript.cs",
]
MARKERS = ["//IL_", "NoteDecompilerIssue", "Method not found @"]


def load(path):
    with open(path, encoding="utf-8") as fh:
        return json.load(fh)


def metrics(d):
    return {
        "errors": d["errors"],
        "files_with_errors": d["files_with_errors"],
        "files_zero_error": d["files_zero_error"],
        "files_zero_error_zero_markers": d["files_zero_error_zero_markers"],
        "markers_total": sum(d["per_file_markers"].values()),
        "sources": d["sources"],
        "refs": d["refs"],
    }


def compare(a, b):
    res = {
        "targets": {},
        "sum_err_delta": 0,
        "sum_mk_delta": 0,
        "tree_err_delta": b["errors"] - a["errors"],
        "tree_mk_delta": sum(b["per_file_markers"].values())
        - sum(a["per_file_markers"].values()),
        "other_err_changes": [],
        "other_mk_changes": [],
    }
    keys = (
        set(a["per_file_errors"])
        | set(b["per_file_errors"])
        | set(a["per_file_markers"])
        | set(b["per_file_markers"])
    )
    for k in sorted(keys):
        ae = a["per_file_errors"].get(k, 0)
        be = b["per_file_errors"].get(k, 0)
        am = a["per_file_markers"].get(k, 0)
        bm = b["per_file_markers"].get(k, 0)
        if k in TARGETS:
            res["targets"][k] = {
                "errors_before": ae,
                "errors_after": be,
                "markers_before": am,
                "markers_after": bm,
            }
        if ae != be:
            res["sum_err_delta"] += be - ae
            if k not in TARGETS:
                res["other_err_changes"].append([k, ae, be])
        if am != bm:
            res["sum_mk_delta"] += bm - am
            if k not in TARGETS:
                res["other_mk_changes"].append([k, am, bm])
    res["conservation"] = (
        res["sum_err_delta"] == res["tree_err_delta"]
        and res["sum_mk_delta"] == res["tree_mk_delta"]
    )
    res["zero_regressions"] = (
        not res["other_err_changes"] and not res["other_mk_changes"]
    )
    return res


def scan(path):
    text = open(path, encoding="utf-8").read()
    lines = text.splitlines()
    return {
        "path": path,
        "bytes": len(text.encode("utf-8")),
        "lines": len(lines),
        "markers": {m: text.count(m) for m in MARKERS},
        "hypothesis_lines": sum(1 for l in lines if "HYPOTHESIS" in l),
        "equals_default_lines": [
            i + 1 for i, l in enumerate(lines) if "= default" in l
        ],
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--owner", required=True)
    ap.add_argument("--fix", required=True)
    ap.add_argument("--owner-pne", required=True)
    ap.add_argument("--owner-oss", required=True)
    ap.add_argument("--fix-oss", required=True)
    args = ap.parse_args()
    base, own, fix = load(args.baseline), load(args.owner), load(args.fix)
    out = {
        "baseline": metrics(base),
        "owner": metrics(own),
        "a50fix": metrics(fix),
        "baseline_to_owner": compare(base, own),
        "baseline_to_a50fix": compare(base, fix),
        "owner_to_a50fix": compare(own, fix),
        "scans": {
            "owner_pne": scan(args.owner_pne),
            "owner_oss": scan(args.owner_oss),
            "a50fix_oss": scan(args.fix_oss),
        },
    }
    print(json.dumps(out, indent=2))
    assert out["baseline_to_owner"]["conservation"]
    assert out["baseline_to_owner"]["zero_regressions"]
    assert out["baseline_to_a50fix"]["conservation"]
    assert out["baseline_to_a50fix"]["zero_regressions"]
    assert out["owner_to_a50fix"]["zero_regressions"]
    assert out["owner"]["errors"] == out["a50fix"]["errors"]
    assert out["owner"]["markers_total"] == out["a50fix"]["markers_total"]


if __name__ == "__main__":
    main()
