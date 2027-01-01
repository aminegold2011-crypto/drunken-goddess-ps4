#!/usr/bin/env python3
"""Normalize csc relative-path keys (cwd-relative) to tree-relative posix keys and
recompute true per-file conservation for the audit_late.py compile runs."""
import json, re, sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from audit_late import compare, collect, ls_cs, blob, A43_REV, A43_CS_PREFIX, LATE, OUT, metrics

TREE = {
    "compile_before": "before",
    "solo_RageReaction": "solo_RageReaction",
    "solo_WRMY_Opening_OpeningIntro": "solo_WRMY_Opening_OpeningIntro",
    "solo_OptionButtons": "solo_OptionButtons",
    "solo_M1Massage_fix": "solo_M1Massage_fix",
    "all71_owner": "all71_owner",
    "all73_fixed": "all73_fixed",
    "all74_fixed": "all74_fixed",
    "cand_a43_asis": "cand_a43_asis",
    "cand_a43_patched": "cand_a43_patched",
}


def normalize(name, treename):
    j = json.loads((OUT / (name + ".json")).read_text(encoding="utf-8"))
    fixed = {}
    for k, v in j["per_file_errors"].items():
        kk = k.replace("\\", "/")
        marker = "/trees/%s/" % treename
        if marker in kk:
            kk = kk.split(marker, 1)[1]
        fixed[kk] = v
    j["per_file_errors_raw_keys"] = j["per_file_errors"]
    j["per_file_errors"] = fixed
    fz = sum(1 for k in j["per_file_markers"] if fixed.get(k, 0) == 0 and j["per_file_markers"][k] == 0)
    j["files_with_errors"] = len(fixed)
    j["files_zero_error"] = j["sources"] - len(fixed)
    j["files_zero_error_zero_markers"] = fz
    j["normalization"] = "cwd-relative per_file_errors keys stripped at '/trees/%s/'" % treename
    (OUT / ("norm_" + name + ".json")).write_text(json.dumps(j, indent=1), encoding="utf-8")
    return j


def main():
    norm = {n: normalize(n, t) for n, t in TREE.items()}
    before = norm["compile_before"]
    owner, late = collect()
    a43_rels = set(full[len(A43_CS_PREFIX):] for full in ls_cs(A43_REV, A43_CS_PREFIX.rstrip("/")))
    late_src = {
        "RageReaction.cs": "agent-42/help-tam20",
        "WRMY/Opening/OpeningIntro.cs": "agent-55/help-tam22",
        "OptionButtons.cs": "agent-53/help-tam22",
    }
    owner_src = {rel: rev for rel, (rev, full) in owner.items()}
    runs = {
        "solo_RageReaction": ({"RageReaction.cs"}, late_src),
        "solo_WRMY_Opening_OpeningIntro": ({"WRMY/Opening/OpeningIntro.cs"}, late_src),
        "solo_OptionButtons": ({"OptionButtons.cs"}, late_src),
        "solo_M1Massage_fix": ({"M1Massage.cs"}, {"M1Massage.cs": "agent-49/help-tam24 fix"}),
        "all71_owner": (set(owner), owner_src),
        "all73_fixed": (set(owner) | {"RageReaction.cs", "WRMY/Opening/OpeningIntro.cs", "M1Massage.cs"},
                        {**owner_src, **late_src, "M1Massage.cs": "agent-49/help-tam24 fix"}),
        "all74_fixed": (set(owner) | set(late_src) | {"M1Massage.cs"},
                        {**owner_src, **late_src, "M1Massage.cs": "agent-49/help-tam24 fix"}),
        "cand_a43_asis": (set(a43_rels), {r: "agent-43/help-tam24 candidate" for r in a43_rels}),
        "cand_a43_patched": (set(a43_rels) | set(late_src),
                             {**{r: "agent-43/help-tam24 candidate" for r in a43_rels}, **late_src, "M1Massage.cs": "agent-49/help-tam24 fix"}),
    }
    summary = {}
    for name, (targets, srcmap) in runs.items():
        res = compare(before, norm[name], targets, srcmap)
        res["tree"] = name
        res["applied_overrides"] = len(targets)
        (OUT / ("verification_%s.json" % name)).write_text(json.dumps(res, indent=1), encoding="utf-8")
        c = res["conservation"]
        summary[name] = {
            "before": {k: res["before"][k] for k in ("errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "markers_total", "hard_markers_total")},
            "after": {k: res["after"][k] for k in ("errors", "files_with_errors", "files_zero_error", "files_zero_error_zero_markers", "markers_total", "hard_markers_total")},
            "delta": res["delta"],
            "conservation": c,
            "targets_clean": res["targets_clean_zero_err_zero_markers_zero_hard"],
            "targets_total": res["applied_overrides"],
            "target_error_delta": c["sum_target_error_delta"],
            "target_marker_delta": c["sum_target_marker_delta"],
            "non_target_error_improvements": res["non_target_error_improvements"],
            "non_target_marker_improvements": res["non_target_marker_improvements"],
            "regressions": len(res["error_regressions"]) + len(res["marker_regressions"]) + len(res["hard_marker_regressions"]),
            "targets_with_remaining": res["targets_with_remaining"],
            "compile_seconds": json.loads((OUT / (name + ".json")).read_text(encoding="utf-8")).get("compile_seconds"),
        }
        print("%-32s %5d->%5d err (%+d) f %3d->%2d zero+0mk %3d->%3d mk %5d->%5d | target dE %+6d dM %+6d | ntE %+4d ntM %+4d | clean %d/%d | reg %d | conserved=%s" % (
            name, summary[name]["before"]["errors"], summary[name]["after"]["errors"], summary[name]["delta"]["errors"],
            summary[name]["before"]["files_with_errors"], summary[name]["after"]["files_with_errors"],
            summary[name]["before"]["files_zero_error_zero_markers"], summary[name]["after"]["files_zero_error_zero_markers"],
            summary[name]["before"]["markers_total"], summary[name]["after"]["markers_total"],
            c["sum_target_error_delta"], c["sum_target_marker_delta"],
            c["sum_non_target_error_delta"], c["sum_non_target_marker_delta"],
            res["targets_clean_zero_err_zero_markers_zero_hard"], len(targets), summary[name]["regressions"],
            c["all_deltas_conserved_with_0_regressions"]))
    (OUT / "verification_summary.json").write_text(json.dumps(summary, indent=1), encoding="utf-8")

    # target deltas for late files and M1Massage in each run
    late_deltas = {}
    for name in ("solo_RageReaction", "solo_WRMY_Opening_OpeningIntro", "solo_OptionButtons", "solo_M1Massage_fix", "all73_fixed", "all74_fixed", "cand_a43_patched"):
        v = json.loads((OUT / ("verification_%s.json" % name)).read_text(encoding="utf-8"))
        for rel in ("RageReaction.cs", "WRMY/Opening/OpeningIntro.cs", "OptionButtons.cs", "M1Massage.cs"):
            if rel in v["targets"]:
                late_deltas.setdefault(rel, {})[name] = v["targets"][rel]
    (OUT / "late_target_deltas.json").write_text(json.dumps(late_deltas, indent=1), encoding="utf-8")
    for rel, d in late_deltas.items():
        for name, t in d.items():
            print("  %-30s %-32s before %3de/%3emk -> after %de/%dmk (dE %+d dM %+d)" % (rel, name, t["before_errors"], t["before_markers"], t["after_errors"], t["after_markers"], t["delta_errors"], t["delta_markers"]))


if __name__ == "__main__":
    main()
