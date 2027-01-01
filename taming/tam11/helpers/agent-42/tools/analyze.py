#!/usr/bin/env python3
"""Compare compile_real.py --json outputs against a baseline.

Usage: python analyze.py <baseline.json> <label=path.json> [...]
Normalizes per-file error keys by stripping the first path component (source root).
Markers are keyed by relative path with '/' or by basename in compile_real.py output.
"""
import json
import os
import sys

TARGETS = [
    "GambleRoulette.cs",
    "Reception/Controllers/TouchMenuBuilder.cs",
    "WRMY/VersionLabel.cs",
    "WRMY/Lobby/LobbyEasterEggs.cs",
    "WRMY/Lobby/HintTooltip.cs",
    "PoseChangeTalk.cs",
    "LockerMiniGame/LockerHotspot.cs",
    "Reception/UI/StatusHeartsUI.cs",
    "Reception/UI/HeartGauge.cs",
    "LockerMiniGame/LockerCutscene.cs",
]


def norm_errors(d):
    out = {}
    for k, v in d.get("per_file_errors", {}).items():
        rel = k.split("\\", 1)[1] if "\\" in k else k
        out[rel.replace("/", "\\")] = v
    return out


def find_marker(d, name):
    want = name.replace("\\", "/")
    found = None
    for k, v in d.get("per_file_markers", {}).items():
        kk = k.replace("\\", "/")
        if kk == want or kk.endswith("/" + want) or kk == os.path.basename(want):
            found = v
            break
    return found


def main():
    base = json.load(open(sys.argv[1], encoding="utf-8"))
    bfe = norm_errors(base)
    summary = {}
    for arg in sys.argv[2:]:
        label, path = arg.split("=", 1)
        d = json.load(open(path, encoding="utf-8"))
        fe = norm_errors(d)
        reg, fix = [], []
        for k in sorted(set(fe) | set(bfe)):
            bv, v = bfe.get(k, 0), fe.get(k, 0)
            if v > bv:
                reg.append({"file": k, "base": bv, "now": v})
            elif v < bv:
                fix.append({"file": k, "base": bv, "now": v})
        targets = {}
        for name in TARGETS:
            rel = name.replace("/", "\\")
            targets[name] = {
                "errors_baseline": bfe.get(rel, 0),
                "errors_now": fe.get(rel, 0),
                "markers_baseline": find_marker(base, name),
                "markers_now": find_marker(d, name),
            }
        # marker-only changes (files whose marker count changed but are not targets)
        marker_fix, marker_reg = [], []
        all_marker_keys = set()
        for src in (base, d):
            for k in src.get("per_file_markers", {}):
                all_marker_keys.add(k.replace("\\", "/"))
        for k in sorted(all_marker_keys):
            bv = find_marker(base, k)
            v = find_marker(d, k)
            if bv is None or v is None:
                continue
            if v > bv:
                marker_reg.append({"file": k, "base": bv, "now": v})
            elif v < bv:
                marker_fix.append({"file": k, "base": bv, "now": v})
        summary[label] = {
            "errors": d["errors"],
            "errors_delta": d["errors"] - base["errors"],
            "files_with_errors": d["files_with_errors"],
            "files_zero_error": d["files_zero_error"],
            "files_zero_error_zero_markers": d["files_zero_error_zero_markers"],
            "regressions": reg,
            "newly_fixed": fix,
            "marker_regressions": marker_reg,
            "marker_fixes": marker_fix,
            "targets": targets,
        }
    json.dump(summary, sys.stdout, indent=1)
    print()


if __name__ == "__main__":
    main()
