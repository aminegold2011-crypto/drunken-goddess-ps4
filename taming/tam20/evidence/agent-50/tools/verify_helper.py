#!/usr/bin/env python3
"""Verify a tam20 helper full-file override: before/after compile stats, marker
counts, delta conservation, regressions and hard-marker scan.

Usage:
  python verify_helper.py --before-json out/baseline.json --after-json out/candidate.json \
      --target WRMY/Legal/CreditsMenu.cs --before-src baseline_src --override CreditsMenu_override.cs \
      --out out/verification.json
"""
import argparse
import collections
import hashlib
import json
import re
from pathlib import Path


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def norm(d):
    out_errors = {}
    out_markers = {}
    for k, v in d.get("per_file_errors", {}).items():
        kk = k.replace("\\", "/")
        for prefix in ("baseline_src/", "candidate_src/", "src/"):
            if kk.startswith(prefix):
                kk = kk[len(prefix):]
        out_errors[kk] = v
    for k, v in d.get("per_file_markers", {}).items():
        kk = k.replace("\\", "/")
        for prefix in ("baseline_src/", "candidate_src/", "src/"):
            if kk.startswith(prefix):
                kk = kk[len(prefix):]
        out_markers[kk] = v
    return out_errors, out_markers


MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD = ("TODO", "FIXME", "NotImplementedException", "NotSupportedException")
MARKER_RX = {
    "//IL_": re.compile(r"//IL_"),
    "NoteDecompilerIssue": re.compile(r"NoteDecompilerIssue"),
    "Method not found @": re.compile(r"Method not found @"),
}


def marker_breakdown(text):
    return {k: len(rx.findall(text)) for k, rx in MARKER_RX.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--before-json", required=True)
    ap.add_argument("--after-json", required=True)
    ap.add_argument("--target", required=True)
    ap.add_argument("--before-src", required=True)
    ap.add_argument("--after-src", default="")
    ap.add_argument("--override", required=True)
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    b = json.load(open(args.before_json, encoding="utf-8"))
    c = json.load(open(args.after_json, encoding="utf-8"))
    be, bm = norm(b)
    ce, cm = norm(c)

    target = args.target.replace("\\", "/")
    before_src = Path(args.before_src) / target
    override = Path(args.override)
    override_text = override.read_text(encoding="utf-8", errors="replace")
    override_lines = override_text.splitlines()
    baseline_text = before_src.read_text(encoding="utf-8", errors="replace")

    target_before_errors = be.get(target, 0)
    target_before_markers = bm.get(target, 0)
    target_after_errors = ce.get(target, 0)
    target_after_markers = cm.get(target, 0)

    # Recompute zero-error/zero-marker counts from the normalized per-file maps.
    # (The compile_real.py summary field can miscount when csc prints relative
    # diagnostic paths, so verification uses the normalized maps directly.)
    all_files = sorted(set(bm) | set(cm))
    before_zero_zero = sum(1 for k in all_files if be.get(k, 0) == 0 and bm.get(k, 0) == 0)
    after_zero_zero = sum(1 for k in all_files if ce.get(k, 0) == 0 and cm.get(k, 0) == 0)

    regressions = []
    non_target_changes = []
    for k in sorted(set(be) | set(ce)):
        if ce.get(k, 0) > be.get(k, 0):
            regressions.append({"file": k, "errors_before": be.get(k, 0), "errors_after": ce.get(k, 0)})
        if k != target and ce.get(k, 0) != be.get(k, 0):
            non_target_changes.append({"file": k, "errors_before": be.get(k, 0), "errors_after": ce.get(k, 0)})
    for k in sorted(set(bm) | set(cm)):
        if cm.get(k, 0) > bm.get(k, 0):
            regressions.append({"file": k, "markers_before": bm.get(k, 0), "markers_after": cm.get(k, 0)})
        if k != target and cm.get(k, 0) != bm.get(k, 0):
            non_target_changes.append({"file": k, "markers_before": bm.get(k, 0), "markers_after": cm.get(k, 0)})

    markers_after_in_override = marker_breakdown(override_text)
    hard_tokens = {tok: len(re.findall(re.escape(tok), override_text)) for tok in HARD}
    throw_new = len(re.findall(r"throw new", override_text))
    forbidden_total = sum(markers_after_in_override.values()) + sum(hard_tokens.values()) + throw_new
    hypothesis_occurrences = len(re.findall(r"HYPOTHESIS", override_text))
    hypothesis_comment_lines = [i + 1 for i, l in enumerate(override_lines) if "HYPOTHESIS" in l]

    ver = {
        "target": target,
        "baseline_sha256": sha(before_src),
        "override_sha256": sha(override),
        "override_bytes": override.stat().st_size,
        "override_lines": len(override_lines),
        "baseline": {
            "lines": len(baseline_text.splitlines()),
            "bytes": before_src.stat().st_size,
            "marker_breakdown": marker_breakdown(baseline_text),
            "errors": b["errors"],
            "files_with_errors": b["files_with_errors"],
            "files_zero_error": b["files_zero_error"],
            "files_zero_error_zero_markers": before_zero_zero,
            "files_zero_error_zero_markers_reported": b["files_zero_error_zero_markers"],
            "markers_total": sum(bm.values()),
        },
        "after": {
            "errors": c["errors"],
            "files_with_errors": c["files_with_errors"],
            "files_zero_error": c["files_zero_error"],
            "files_zero_error_zero_markers": after_zero_zero,
            "files_zero_error_zero_markers_reported": c["files_zero_error_zero_markers"],
            "markers_total": sum(cm.values()),
        },
        "target_before": {"errors": target_before_errors, "markers": target_before_markers},
        "target_after": {"errors": target_after_errors, "markers": target_after_markers},
        "delta": {
            "errors": b["errors"] - c["errors"],
            "markers": sum(bm.values()) - sum(cm.values()),
            "files_with_errors": b["files_with_errors"] - c["files_with_errors"],
            "files_zero_error": c["files_zero_error"] - b["files_zero_error"],
            "files_zero_error_zero_markers": after_zero_zero - before_zero_zero,
        },
        "conservation": {
            "errors_delta_equals_target_before": (b["errors"] - c["errors"]) == target_before_errors,
            "markers_delta_equals_target_before": (sum(bm.values()) - sum(cm.values())) == target_before_markers,
            "only_target_changed": len(non_target_changes) == 0 and len(regressions) == 0,
        },
        "fixed_error_files": sorted(k for k in set(be) | set(ce) if ce.get(k, 0) < be.get(k, 0)),
        "cleared_marker_files": sorted(k for k in set(bm) | set(cm) if cm.get(k, 0) < bm.get(k, 0)),
        "regressions": regressions,
        "non_target_changes": non_target_changes,
        "override_scan": {
            "active_marker_count": sum(markers_after_in_override.values()),
            "active_markers": markers_after_in_override,
            "hard_tokens": hard_tokens,
            "throw_new": throw_new,
            "forbidden_total": forbidden_total,
            "hypothesis_occurrences": hypothesis_occurrences,
            "hypothesis_lines": hypothesis_comment_lines,
        },
    }
    ver["ok"] = (
        target_after_errors == 0
        and target_after_markers == 0
        and forbidden_total == 0
        and ver["conservation"]["errors_delta_equals_target_before"]
        and ver["conservation"]["markers_delta_equals_target_before"]
        and ver["conservation"]["only_target_changed"]
        and not regressions
    )
    text = json.dumps(ver, indent=1)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
