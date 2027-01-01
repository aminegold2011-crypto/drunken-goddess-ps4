#!/usr/bin/env python3
"""agent-55 tam21 helper verification: baseline vs SensitivityPage.cs override.

Compares the two compile_real.py result JSONs, checks per-file conservation
across all 388 sources, scans the override for forbidden/hard markers, and
emits a machine-readable evidence JSON + text summary.
"""
import hashlib
import json
import sys
from pathlib import Path

MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD_MARKERS = ("/*Error", "Error near IL_", "Stack underflow", "void x =")
TARGET = "WRMY/Lobby/SensitivityPage.cs"


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def norm(k, tree_name):
    k = k.replace("\\", "/")
    for prefix in (tree_name + "/",):
        if k.startswith(prefix):
            k = k[len(prefix):]
    if "/" + tree_name + "/" in k:
        k = k.split("/" + tree_name + "/", 1)[1]
    return k


def load(path, tree_name):
    d = json.loads(Path(path).read_text(encoding="utf-8"))
    errs = {norm(k, tree_name): v for k, v in d.get("per_file_errors", {}).items()}
    marks = {norm(k, tree_name): v for k, v in d.get("per_file_markers", {}).items()}
    return d, errs, marks


def main():
    base_json, cand_json, base_tree, cand_tree, out_json, out_txt = sys.argv[1:7]
    b, be, bm = load(base_json, "baseline")
    c, ce, cm = load(cand_json, "cand")

    keys = sorted(set(be) | set(ce) | set(bm) | set(cm))
    changed = []
    for k in keys:
        before = [be.get(k, 0), bm.get(k, 0)]
        after = [ce.get(k, 0), cm.get(k, 0)]
        if before != after:
            changed.append({"file": k, "errors_before": before[0], "errors_after": after[0],
                            "markers_before": before[1], "markers_after": after[1]})

    target_file = Path(cand_tree) / TARGET
    target_text = target_file.read_text(encoding="utf-8", errors="replace")
    marker_counts = {m: target_text.count(m) for m in MARKERS}
    hard_counts = {m: target_text.count(m) for m in HARD_MARKERS}
    base_file = Path(base_tree) / TARGET

    # Tree diff: which files differ between baseline and cand
    diffs = []
    for p in sorted(Path(cand_tree).rglob("*.cs")):
        rel = p.relative_to(cand_tree).as_posix()
        bp = Path(base_tree) / rel
        if not bp.exists() or sha256_file(bp) != sha256_file(p):
            diffs.append(rel)

    ev = {
        "task": "tam21",
        "helper": "agent-55",
        "target": TARGET,
        "baseline": {
            "errors": b["errors"], "files_with_errors": b["files_with_errors"],
            "markers_total": sum(bm.values()),
            "files_zero_error_zero_markers": b["files_zero_error_zero_markers"],
            "target_errors": be.get(TARGET, 0), "target_markers": bm.get(TARGET, 0),
            "target_sha256": sha256_file(base_file) if base_file.exists() else None,
            "target_bytes": base_file.stat().st_size if base_file.exists() else None,
        },
        "candidate": {
            "errors": c["errors"], "files_with_errors": c["files_with_errors"],
            "markers_total": sum(cm.values()),
            "files_zero_error_zero_markers": c["files_zero_error_zero_markers"],
            "target_errors": ce.get(TARGET, 0), "target_markers": cm.get(TARGET, 0),
            "target_sha256": sha256_file(target_file), "target_bytes": target_file.stat().st_size,
            "target_forbidden_marker_counts": marker_counts,
            "target_hard_marker_counts": hard_counts,
            "target_hypothesis_comments": target_text.count("HYPOTHESIS"),
        },
        "delta": {
            "errors": c["errors"] - b["errors"],
            "markers": sum(cm.values()) - sum(bm.values()),
            "files_with_errors": c["files_with_errors"] - b["files_with_errors"],
            "zero_error_zero_marker_files": c["files_zero_error_zero_markers"] - b["files_zero_error_zero_markers"],
            "expected_errors": -be.get(TARGET, 0),
            "expected_markers": -bm.get(TARGET, 0),
        },
        "conservation": {
            "changed_files": changed,
            "only_target_changed": len(changed) == 1 and changed[0]["file"] == TARGET,
            "tree_diff_files": diffs,
            "only_target_file_differs": diffs == [TARGET],
            "non_target_error_delta": sum(x["errors_after"] - x["errors_before"] for x in changed if x["file"] != TARGET),
            "non_target_marker_delta": sum(x["markers_after"] - x["markers_before"] for x in changed if x["file"] != TARGET),
        },
        "verdict": None,
    }
    ok = (
        ev["candidate"]["target_errors"] == 0
        and ev["candidate"]["target_markers"] == 0
        and all(v == 0 for v in marker_counts.values())
        and all(v == 0 for v in hard_counts.values())
        and ev["conservation"]["only_target_changed"]
        and ev["conservation"]["only_target_file_differs"]
        and ev["delta"]["errors"] == ev["delta"]["expected_errors"]
        and ev["delta"]["markers"] == ev["delta"]["expected_markers"]
    )
    ev["verdict"] = "PASS" if ok else "FAIL"
    Path(out_json).write_text(json.dumps(ev, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    lines = [
        "tam21 agent-55 verification: %s" % ev["verdict"],
        "target: %s" % TARGET,
        "baseline: errors=%d files_with_errors=%d markers=%d zero_err_zero_mk=%d | target errors=%d markers=%d sha256=%s" % (
            ev["baseline"]["errors"], ev["baseline"]["files_with_errors"], ev["baseline"]["markers_total"],
            ev["baseline"]["files_zero_error_zero_markers"], ev["baseline"]["target_errors"],
            ev["baseline"]["target_markers"], ev["baseline"]["target_sha256"]),
        "candidate: errors=%d files_with_errors=%d markers=%d zero_err_zero_mk=%d | target errors=%d markers=%d sha256=%s" % (
            ev["candidate"]["errors"], ev["candidate"]["files_with_errors"], ev["candidate"]["markers_total"],
            ev["candidate"]["files_zero_error_zero_markers"], ev["candidate"]["target_errors"],
            ev["candidate"]["target_markers"], ev["candidate"]["target_sha256"]),
        "delta: errors=%+d (expected %+d) markers=%+d (expected %+d) files_with_errors=%+d zero_err_zero_mk=%+d" % (
            ev["delta"]["errors"], ev["delta"]["expected_errors"], ev["delta"]["markers"],
            ev["delta"]["expected_markers"], ev["delta"]["files_with_errors"],
            ev["delta"]["zero_error_zero_marker_files"]),
        "conservation: changed_files=%d only_target_changed=%s tree_diff=%s" % (
            len(changed), ev["conservation"]["only_target_changed"], diffs),
        "non_target deltas: errors=%d markers=%d" % (
            ev["conservation"]["non_target_error_delta"], ev["conservation"]["non_target_marker_delta"]),
        "target marker counts: %s" % marker_counts,
        "target hard marker counts: %s" % hard_counts,
        "HYPOTHESIS comments in target: %d" % ev["candidate"]["target_hypothesis_comments"],
    ]
    txt = "\n".join(lines) + "\n"
    Path(out_txt).write_text(txt, encoding="utf-8")
    print(txt, end="")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
