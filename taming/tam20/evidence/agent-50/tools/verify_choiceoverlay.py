#!/usr/bin/env python3
"""Verify the tam20 agent-50 ChoiceOverlay full-file override.

Compares the wave-3 baseline Roslyn compile JSON with the candidate compile JSON:
before/after per-file error + active-marker counts, sha256, per-file delta
conservation, zero regressions in the other 387 files and forbidden-token scan.

Usage:
  python verify_choiceoverlay.py --before-json baseline.json --after-json candidate.json \
      --before-src C:/taming/baseline_wave3 --target WRMY/Lobby/ChoiceOverlay.cs \
      --override ChoiceOverlay.cs --out verification_choiceoverlay.json
"""
import argparse
import hashlib
import json
import re
from pathlib import Path

MARKERS = ("//IL_", "NoteDecompilerIssue", "Method not found @")
HARD = ("TODO", "FIXME", "NotImplementedException", "NotSupportedException")
MARKER_RX = {
    "//IL_": re.compile(r"//IL_"),
    "NoteDecompilerIssue": re.compile(r"NoteDecompilerIssue"),
    "Method not found @": re.compile(r"Method not found @"),
}


def sha(p):
    return hashlib.sha256(Path(p).read_bytes()).hexdigest()


def norm_key(k):
    kk = k.replace("\\", "/")
    parts = kk.split("/")
    for anchor in ("trees", "baseline_wave3", "baseline_src", "candidate_src", "src"):
        if anchor in parts:
            idx = parts.index(anchor)
            if anchor == "trees":
                return "/".join(parts[idx + 2:])
            return "/".join(parts[idx + 1:])
    return kk


def norm(d, key):
    out = {}
    for k, v in d.get(key, {}).items():
        kk = norm_key(k)
        out[kk] = out.get(kk, 0) + v
    return out


def marker_breakdown(text):
    return {k: len(rx.findall(text)) for k, rx in MARKER_RX.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--before-json", required=True)
    ap.add_argument("--after-json", required=True)
    ap.add_argument("--before-src", required=True)
    ap.add_argument("--target", required=True)
    ap.add_argument("--override", required=True)
    ap.add_argument("--out", default="")
    args = ap.parse_args()

    b = json.load(open(args.before_json, encoding="utf-8"))
    c = json.load(open(args.after_json, encoding="utf-8"))
    be, bm = norm(b, "per_file_errors"), norm(b, "per_file_markers")
    ce, cm = norm(c, "per_file_errors"), norm(c, "per_file_markers")

    target = args.target.replace("\\", "/")
    baseline_path = Path(args.before_src) / target
    override = Path(args.override)
    override_text = override.read_text(encoding="utf-8", errors="replace")
    override_lines = override_text.splitlines()
    baseline_text = baseline_path.read_text(encoding="utf-8", errors="replace")

    target_before_errors = be.get(target, 0)
    target_before_markers = bm.get(target, 0)
    target_after_errors = ce.get(target, 0)
    target_after_markers = cm.get(target, 0)

    all_files = sorted(set(be) | set(ce) | set(bm) | set(cm))
    before_zero_zero = sum(1 for k in all_files if be.get(k, 0) == 0 and bm.get(k, 0) == 0)
    after_zero_zero = sum(1 for k in all_files if ce.get(k, 0) == 0 and cm.get(k, 0) == 0)

    regressions = []
    non_target_changes = []
    for k in all_files:
        if ce.get(k, 0) > be.get(k, 0):
            regressions.append({"file": k, "errors_before": be.get(k, 0), "errors_after": ce.get(k, 0)})
        if cm.get(k, 0) > bm.get(k, 0):
            regressions.append({"file": k, "markers_before": bm.get(k, 0), "markers_after": cm.get(k, 0)})
        if k != target and (ce.get(k, 0) != be.get(k, 0) or cm.get(k, 0) != bm.get(k, 0)):
            non_target_changes.append({
                "file": k,
                "errors_before": be.get(k, 0), "errors_after": ce.get(k, 0),
                "markers_before": bm.get(k, 0), "markers_after": cm.get(k, 0),
            })

    markers_after_in_override = marker_breakdown(override_text)
    hard_tokens = {tok: len(re.findall(re.escape(tok), override_text)) for tok in HARD}
    throw_new = len(re.findall(r"throw new", override_text))
    forbidden_total = sum(markers_after_in_override.values()) + sum(hard_tokens.values()) + throw_new
    hypothesis_lines = [i + 1 for i, l in enumerate(override_lines) if "HYPOTHESIS" in l]

    before_codes = b.get("per_code", {})
    after_codes = c.get("per_code", {})
    code_delta = {}
    for code in sorted(set(before_codes) | set(after_codes)):
        delta = before_codes.get(code, 0) - after_codes.get(code, 0)
        if delta:
            code_delta[code] = {"before": before_codes.get(code, 0), "after": after_codes.get(code, 0), "delta": delta}

    ver = {
        "target": target,
        "baseline_sha256": sha(baseline_path),
        "override_sha256": sha(override),
        "override_bytes": override.stat().st_size,
        "override_lines": len(override_lines),
        "baseline": {
            "lines": len(baseline_text.splitlines()),
            "bytes": baseline_path.stat().st_size,
            "marker_breakdown": marker_breakdown(baseline_text),
            "errors": b["errors"],
            "files_with_errors": b["files_with_errors"],
            "files_zero_error": b["files_zero_error"],
            "files_zero_error_zero_markers": before_zero_zero,
            "files_zero_error_zero_markers_reported": b["files_zero_error_zero_markers"],
            "markers_total": sum(bm.values()),
            "sources": b["sources"],
            "refs": b["refs"],
        },
        "after": {
            "errors": c["errors"],
            "files_with_errors": c["files_with_errors"],
            "files_zero_error": c["files_zero_error"],
            "files_zero_error_zero_markers": after_zero_zero,
            "files_zero_error_zero_markers_reported": c["files_zero_error_zero_markers"],
            "markers_total": sum(cm.values()),
            "sources": c["sources"],
            "refs": c["refs"],
        },
        "target_before": {"errors": target_before_errors, "markers": target_before_markers},
        "target_after": {"errors": target_after_errors, "markers": target_after_markers},
        "delta": {
            "errors": b["errors"] - c["errors"],
            "markers": sum(bm.values()) - sum(cm.values()),
            "files_with_errors": b["files_with_errors"] - c["files_with_errors"],
            "files_zero_error": c["files_zero_error"] - b["files_zero_error"],
            "files_zero_error_zero_markers": after_zero_zero - before_zero_zero,
            "per_code": code_delta,
        },
        "conservation": {
            "errors_delta_equals_target_before": (b["errors"] - c["errors"]) == target_before_errors,
            "markers_delta_equals_target_before": (sum(bm.values()) - sum(cm.values())) == target_before_markers,
            "files_with_errors_delta_equals_1": (b["files_with_errors"] - c["files_with_errors"]) == 1,
            "only_target_changed": len(non_target_changes) == 0 and len(regressions) == 0,
            "other_files_checked": len(all_files) - 1,
        },
        "fixed_error_files": sorted(k for k in all_files if ce.get(k, 0) < be.get(k, 0)),
        "cleared_marker_files": sorted(k for k in all_files if cm.get(k, 0) < bm.get(k, 0)),
        "regressions": regressions,
        "non_target_changes": non_target_changes,
        "override_scan": {
            "active_marker_count": sum(markers_after_in_override.values()),
            "active_markers": markers_after_in_override,
            "hard_tokens": hard_tokens,
            "throw_new": throw_new,
            "forbidden_total": forbidden_total,
            "hypothesis_occurrences": len(re.findall(r"HYPOTHESIS", override_text)),
            "hypothesis_lines": hypothesis_lines,
        },
    }
    ver["ok"] = (
        target_after_errors == 0
        and target_after_markers == 0
        and forbidden_total == 0
        and all(ver["conservation"][k] is True for k in (
            "errors_delta_equals_target_before",
            "markers_delta_equals_target_before",
            "files_with_errors_delta_equals_1",
            "only_target_changed",
        ))
        and not regressions
    )
    text = json.dumps(ver, indent=1)
    if args.out:
        Path(args.out).write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
