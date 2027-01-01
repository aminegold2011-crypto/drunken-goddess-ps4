#!/usr/bin/env python3
"""Normalize compile_real.py JSON per-file keys and compare against baseline.

compile_real.py only relativizes error paths when Roslyn emits absolute paths
(cwd outside the source tree). When cwd is an ancestor of --src Roslyn emits
paths relative to cwd (e.g. work\\tam17\\verify_pne\\WRMY\\...), which makes
per_file_errors keys miss per_file_markers keys (always relpath(src)).

This script maps every error key back to its relpath under src (unique suffix
match against per_file_markers keys), recomputes the summary consistently,
and diffs against the baseline JSON.
"""
import argparse, json, os, sys


def norm_errors(raw, marker_keys):
    mset = set(marker_keys)
    out = {}
    unmapped = []
    for k, v in raw.items():
        kk = k.replace("\\", "/")
        if kk in mset:
            m = kk
        else:
            cands = [mk for mk in mset if kk.endswith("/" + mk)]
            if len(cands) == 1:
                m = cands[0]
            elif len(cands) > 1:
                m = sorted(cands, key=len)[-1]
            else:
                unmapped.append((k, v))
                continue
        out[m] = out.get(m, 0) + v
    return out, unmapped


def summarize(d, norm):
    markers = d["per_file_markers"]
    files = len(markers)
    zero_err = files - len(norm)
    strict = sum(1 for f, mc in markers.items() if mc == 0 and norm.get(f, 0) == 0)
    zero_marker = sum(1 for v in markers.values() if v == 0)
    return {
        "rc": d.get("rc"),
        "sources": d.get("sources"),
        "refs": d.get("refs"),
        "errors": sum(norm.values()),
        "reported_errors": d.get("errors"),
        "files_with_errors": len(norm),
        "files_zero_error": zero_err,
        "files_zero_marker": zero_marker,
        "files_zero_error_zero_markers": strict,
        "markers_total": sum(markers.values()),
        "per_code": d.get("per_code", {}),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--baseline", required=True)
    ap.add_argument("--variant", required=True)
    ap.add_argument("--label", default="variant")
    ap.add_argument("--json-out", default="")
    ap.add_argument("--normalized-out", default="")
    args = ap.parse_args()

    base = json.load(open(args.baseline, encoding="utf-8"))
    var = json.load(open(args.variant, encoding="utf-8"))
    base_norm, base_unmapped = norm_errors(base["per_file_errors"], base["per_file_markers"])
    var_norm, var_unmapped = norm_errors(var["per_file_errors"], var["per_file_markers"])
    base_s = summarize(base, base_norm)
    var_s = summarize(var, var_norm)

    changed = []
    regress_err = []
    regress_mk = []
    for f in sorted(set(base["per_file_markers"]) | set(var["per_file_markers"])):
        be = base_norm.get(f, 0)
        ve = var_norm.get(f, 0)
        bm = base["per_file_markers"].get(f, 0)
        vm = var["per_file_markers"].get(f, 0)
        if be != ve or bm != vm:
            changed.append({"file": f, "errors_before": be, "errors_after": ve,
                            "markers_before": bm, "markers_after": vm,
                            "delta_errors": ve - be, "delta_markers": vm - bm})
            if ve > be:
                regress_err.append({"file": f, "before": be, "after": ve})
            if vm > bm:
                regress_mk.append({"file": f, "before": bm, "after": vm})

    res = {
        "label": args.label,
        "baseline": base_s,
        "variant": var_s,
        "delta": {
            "errors": var_s["errors"] - base_s["errors"],
            "files_with_errors": var_s["files_with_errors"] - base_s["files_with_errors"],
            "files_zero_error": var_s["files_zero_error"] - base_s["files_zero_error"],
            "files_zero_error_zero_markers": var_s["files_zero_error_zero_markers"] - base_s["files_zero_error_zero_markers"],
            "markers_total": var_s["markers_total"] - base_s["markers_total"],
        },
        "conservation": {
            "sum_per_file_delta_errors": sum(c["delta_errors"] for c in changed),
            "sum_per_file_delta_markers": sum(c["delta_markers"] for c in changed),
            "matches_total_delta_errors": sum(c["delta_errors"] for c in changed) == var_s["errors"] - base_s["errors"],
            "matches_total_delta_markers": sum(c["delta_markers"] for c in changed) == var_s["markers_total"] - base_s["markers_total"],
        },
        "changed_files": changed,
        "regressions_errors": regress_err,
        "regressions_markers": regress_mk,
        "unmapped_error_keys": {"baseline": base_unmapped, "variant": var_unmapped},
        "marker_free_files_with_errors_baseline": sorted(
            [f for f, mc in base["per_file_markers"].items() if mc == 0 and base_norm.get(f, 0) > 0]
        ),
        "marker_free_files_with_errors_variant": sorted(
            [f for f, mc in var["per_file_markers"].items() if mc == 0 and var_norm.get(f, 0) > 0]
        ),
    }
    print(json.dumps({k: res[k] for k in ("label", "baseline", "variant", "delta", "conservation")}, indent=1))
    print("changed_files:", len(changed))
    for c in changed:
        print("  ", c)
    print("regressions_errors:", regress_err)
    print("regressions_markers:", regress_mk)
    print("unmapped:", base_unmapped, var_unmapped)
    if args.json_out:
        with open(args.json_out, "w", encoding="utf-8") as fh:
            json.dump(res, fh, indent=1)
    if args.normalized_out:
        var_out = dict(var)
        var_out["per_file_errors"] = dict(sorted(var_norm.items(), key=lambda kv: kv[1]))
        var_out["normalized_summary"] = var_s
        var_out["normalization_note"] = "per_file_errors re-keyed to relpath(src) using per_file_markers keys; see compare_compile.py"
        with open(args.normalized_out, "w", encoding="utf-8") as fh:
            json.dump(var_out, fh, indent=1)
    sys.exit(0)


if __name__ == "__main__":
    main()
