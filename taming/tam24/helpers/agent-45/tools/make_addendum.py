#!/usr/bin/env python3
"""Build the wave-3 candidate addendum (4 files + patched overlay manifest rev 6),
the all-74 blockers/ranking JSON, and validate the patched manifest against a
materialized agent-43 candidate tree."""
import hashlib, json, shutil, subprocess, sys
from pathlib import Path

WORK = Path(r"C:\dgps4-a45\work\tam24_m45")
OUT = WORK / "evidence"
ADD = WORK / "addendum"
REPO = Path(r"C:\dgps4-a45\repo")
A43_REV = "origin/agent-43/help-tam24"
A43_PREFIX = "taming/wave3/candidate/"


def git_bytes(args):
    r = subprocess.run(["git", "-C", str(REPO)] + args, capture_output=True)
    if r.returncode != 0:
        raise RuntimeError(r.stderr.decode("utf-8", "replace"))
    return r.stdout


def blob(rev, path):
    return git_bytes(["cat-file", "blob", "%s:%s" % (rev, path)])


def sha(b):
    return hashlib.sha256(b).hexdigest()


CS = "Assets/Scripts/Assembly-CSharp/"
LATE = {
    CS + "OptionButtons.cs": ("origin/agent-53/help-tam22", "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/OptionButtons.cs", "tam22-helper-a53"),
    CS + "RageReaction.cs": ("origin/agent-42/help-tam20", "taming/tam20/overrides/Assets/Scripts/Assembly-CSharp/RageReaction.cs", "tam20-helper-a42"),
    CS + "WRMY/Opening/OpeningIntro.cs": ("origin/agent-55/help-tam22", "taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Opening/OpeningIntro.cs", "tam22-helper-a55"),
}
M1_FIX = ("origin/agent-49/help-tam24", "taming/tam24/helpers/agent-49/fixes/M1Massage.cs")


def main():
    man = json.loads((WORK / "a43_manifest.json").read_text(encoding="utf-8"))
    files = {f["path"]: f for f in man["files"]}
    changes = {}

    # 1) M1Massage ctor fix
    fix = blob(*M1_FIX)
    old = files[CS + "M1Massage.cs"]
    assert old["sha256"] == "31a0a17393f4d6e44976c11e69ee43ca3b931692d2f3eee8939d0b3922694fa4", old
    new = {"path": CS + "M1Massage.cs", "action": "replace", "bytes": len(fix), "sha256": sha(fix),
           "source": "tam22", "note": "tam24 addendum: ctor 0x66758 field-init fix (a49 fix / a42 finding); owner blob 31a0a173 had uninitialized readonly actions+undressPushed"}
    files[CS + "M1Massage.cs"] = new
    changes[CS + "M1Massage.cs"] = {"change": "modified", "old": old, "new": new}
    # 2) late helper-only overrides
    for path, (rev, full, source) in LATE.items():
        data = blob(rev, full)
        assert path not in files, path
        entry = {"path": path, "action": "replace", "bytes": len(data), "sha256": sha(data), "source": source}
        files[path] = entry
        changes[path] = {"change": "added", "new": entry}

    new_files = sorted(files.values(), key=lambda f: f["path"])
    man["files"] = new_files
    man["overlay_revision"] = 6
    man["generated_by"] += "; rev6 addendum by agent-45 tam24 helper: +3 late helper-only overrides (OptionButtons a53, RageReaction a42, OpeningIntro a55) and M1Massage ctor fix (a49)"
    for k, v in {
        "tam20-helper-a42": "agent-42/help-tam20 (RageReaction.cs clean override, helper-only canonical; not on agent-59/tam20 owner branch)",
        "tam22-helper-a53": "agent-53/help-tam22 @ e1f74b7a (OptionButtons.cs clean override, helper-only; not on agent-57/tam22 owner branch)",
        "tam22-helper-a55": "agent-55/help-tam22 @ acbc15d7 (WRMY/Opening/OpeningIntro.cs clean override, helper-only; not on agent-57/tam22 owner branch)",
    }.items():
        man["sources"][k] = v

    from collections import Counter
    by_src = Counter(f["source"] for f in new_files)
    act = Counter(f["action"] for f in new_files)
    total_bytes = sum(f["bytes"] for f in new_files)
    man["summary"] = {
        "files": len(new_files), "bytes": total_bytes, "add": act.get("add", 0), "replace": act.get("replace", 0),
        "deletions": len(man["deletions"]), "by_source": dict(sorted(by_src.items())),
        "wave2_base_files": man["summary"].get("wave2_base_files", 447),
        "wave3_changed_vs_tam12_base": man["summary"]["wave3_changed_vs_tam12_base"] + 3,
    }
    w3 = man["wave3"]
    w3["overrides_count"] = 74
    w3["overrides_by_task"]["tam20-helper-a42"] = 1
    w3["overrides_by_task"]["tam22-helper-a53"] = 1
    w3["overrides_by_task"]["tam22-helper-a55"] = 1
    w3["compiled_metrics"] = {"sources": 388, "refs": 271, "errors_before": 12849, "errors_after": 6256,
                              "markers_before": 23496, "markers_after": 11917, "hard_markers": 0,
                              "files_with_errors_before": 111, "files_with_errors_after": 37,
                              "files_zero_error_after": 351, "files_zero_error_zero_markers_after": 345,
                              "files_zero_error_zero_markers_before_true": 271,
                              "delta_errors": -6593, "delta_markers": -11579}
    w3["notes"] = list(w3.get("notes", [])) + [
        "rev6 (agent-45): M1Massage.cs replaced with ctor-fix blob sha256 1d0a855d926898eb (owner tam22 blob 31a0a173 dropped .ctor 0x66758 -> runtime NRE, found by a42/a49); Roslyn metrics unchanged by the fix.",
        "rev6 (agent-45): +3 verified late helper-only overrides (RageReaction a42, OptionButtons a53, WRMY/Opening/OpeningIntro a55); all-74 merged compile 6256e/37f/351 zero/345 true zero+0mk/11917mk/0 hard, exact conservation, 0 regressions.",
        "tam18/tam19 delivered no overrides; tam19 is an invalid placeholder done record (0 overrides, no blockers.json) and its 6 cluster-E files remain open.",
        "OptionButtons/RageReaction/OpeningIntro are helper-only deliveries not merged into their owner branches (agent-59/tam20, agent-57/tam22) as of 2027-01-01T20:00Z.",
    ]

    # write addendum tree
    if ADD.exists():
        shutil.rmtree(ADD)
    (ADD / "taming-overrides").mkdir(parents=True)
    payload = {CS + "M1Massage.cs": fix}
    for path, (rev, full, source) in LATE.items():
        payload[path] = blob(rev, full)
    for path, data in payload.items():
        p = ADD / "taming-overrides" / path
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(data)
    (ADD / "taming-overrides" / "manifest.json").write_text(json.dumps(man, indent=1) + "\n", encoding="utf-8")
    (ADD / "addendum_changes.json").write_text(json.dumps({
        "schema": "tam24-wave3-addendum/1",
        "base": "agent-43/help-tam24 taming/wave3/candidate (overlay_revision 5, manifest sha256 %s)" % sha((WORK / "a43_manifest.json").read_bytes()),
        "new_overlay_revision": 6,
        "new_manifest_sha256": sha((ADD / "taming-overrides" / "manifest.json").read_bytes()),
        "new_manifest_bytes": (ADD / "taming-overrides" / "manifest.json").stat().st_size,
        "changes": changes,
        "addendum_file_sha256": {p.name: sha(p.read_bytes()) for p in sorted((ADD / "taming-overrides").rglob("*.cs"))},
        "apply": "copy addendum/taming-overrides/* over <wave3 candidate>/taming-overrides/ (4 .cs files + manifest.json), or run apply_addendum.py --candidate <wave3 candidate>",
    }, indent=1) + "\n", encoding="utf-8")

    # ---------- blockers / ranking from norm_all74_fixed ----------
    j = json.loads((OUT / "norm_all74_fixed.json").read_text(encoding="utf-8"))
    pe, pm = j["per_file_errors"], j["per_file_markers"]
    err_files = sorted(pe.items(), key=lambda kv: (-kv[1], kv[0]))
    marker_only = sorted(k for k in pm if pe.get(k, 0) == 0 and pm[k] > 0)
    remaining = [{"file": k, "errors": v, "markers": pm.get(k, 0)} for k, v in err_files]
    remaining += [{"file": k, "errors": 0, "markers": pm[k], "marker_only_zero_error": True} for k in marker_only]
    old = json.loads((WORK / "a43_blockers.json").read_text(encoding="utf-8"))
    old_map = {r["file"]: r for r in old["remaining"]}
    new_map = {r["file"]: r for r in remaining}
    resolved = [{"file": k, "old": old_map[k], "new": new_map.get(k, {"errors": 0, "markers": 0})} for k in old_map if k not in new_map]
    still = [{"file": k, "old_errors": old_map[k]["errors"], "old_markers": old_map[k]["markers"],
              "new_errors": new_map[k]["errors"], "new_markers": new_map[k]["markers"]}
             for k in old_map if k in new_map and (old_map[k]["errors"] != new_map[k]["errors"] or old_map[k]["markers"] != new_map[k]["markers"])]
    blockers = {
        "schema": "tam24-wave3-blockers-addendum/1",
        "base_candidate": "agent-43/help-tam24 wave3 rev5 (71 overrides): 46 remaining (40 error files/6612e + 6 marker-only/36mk)",
        "summary": {"files_remaining": len(remaining), "error_files": len(err_files), "errors": sum(v for _, v in err_files),
                    "marker_only_zero_error_files": len(marker_only), "marker_only_markers": sum(pm[k] for k in marker_only),
                    "markers_total": sum(pm.values()), "hard_markers_total": j.get("hard_markers_total", 0),
                    "files_zero_error": j["sources"] - len(err_files),
                    "files_zero_error_zero_markers_true": sum(1 for k in pm if pe.get(k, 0) == 0 and pm[k] == 0)},
        "resolved_vs_rev5": resolved,
        "changed_counts_vs_rev5": still,
        "remaining": remaining,
        "next_dispatch_hint_top12": [{"file": k, "errors": v, "markers": pm.get(k, 0)} for k, v in err_files[:12]],
        "rejected_fake_clean_candidates": old.get("rejected_fake_clean_candidates"),
        "no_overrides_tasks": old.get("no_overrides_tasks"),
        "tam19_note": "tam19 (agent-47/tam19 @ e7681a66) is an invalid placeholder: 0 overrides, no blockers.json, 19-line pending report; its 6 cluster-E files (ResultPanel 216/338, HStatusPage 212/412, TimeSlotCard 203/311, ArinMood 184/361, ProfileArinLook 182/302, S1Massage 181/202) are counted as open, not blocked.",
        "still_open_tam22_helpers": {
            "SMMassage.cs": "109e/174mk baseline; helper a56 not delivered on origin",
            "UIManager.cs": "103e/169mk baseline; helper a58 not delivered on origin",
            "LockerMiniGame/ArinLobbyFlow.cs": "84e/146mk baseline; helper a45 not delivered on origin (10e cascade already fixed by merged tree -> 74e in rev5)",
            "Reception/Controllers/PlayerActionSequencer.cs": "59e/209mk baseline; helper a52 not delivered on origin",
        },
    }
    (OUT / "blockers_all74.json").write_text(json.dumps(blockers, indent=1) + "\n", encoding="utf-8")
    print("blockers all74:", json.dumps(blockers["summary"]))
    print("resolved vs rev5:", [(r["file"], r["old"]["errors"], r["old"]["markers"]) for r in resolved])
    print("changed counts vs rev5:", still)
    print("top12:", [(x["file"], x["errors"], x["markers"]) for x in blockers["next_dispatch_hint_top12"]])
    print("marker-only:", [(k, pm[k]) for k in marker_only])

    # ---------- materialize agent-43 candidate from git and apply addendum ----------
    mat = WORK / "materialized_candidate"
    if mat.exists():
        shutil.rmtree(mat)
    mat.mkdir(parents=True)
    out = git_bytes(["ls-tree", "-r", "--name-only", A43_REV, "--", "taming/wave3/candidate"])
    paths = [p for p in out.decode("utf-8").splitlines() if p]
    for full in paths:
        rel = full[len(A43_PREFIX):]
        data = blob(A43_REV, full)
        dst = mat / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        dst.write_bytes(data)
    # apply addendum
    for p in (ADD / "taming-overrides").rglob("*"):
        if p.is_file():
            rel = p.relative_to(ADD)
            dst = mat / rel
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(p.read_bytes())
    # validate manifest against materialized files
    m2 = json.loads((mat / "taming-overrides/manifest.json").read_text(encoding="utf-8"))
    bad = []
    for f in m2["files"]:
        p = mat / "taming-overrides" / f["path"]
        if not p.exists():
            bad.append((f["path"], "missing")); continue
        b = p.read_bytes()
        if len(b) != f["bytes"] or sha(b) != f["sha256"]:
            bad.append((f["path"], "sha/bytes mismatch", len(b), f["bytes"], sha(b)[:12], f["sha256"][:12]))
    overlay_files_total = sum(1 for p in (mat / "taming-overrides").rglob("*") if p.is_file())
    overlay_root_extras = sorted(p.name for p in (mat / "taming-overrides").iterdir() if p.is_file() and p.name != "manifest.json")
    overlay_entries_on_disk = sum(1 for p in (mat / "taming-overrides").rglob("*")
                                  if p.is_file() and p.relative_to(mat / "taming-overrides").as_posix() in {f["path"] for f in m2["files"]})
    print("materialized candidate: %d files, overlay entries %d, overlay files on disk %d (entries on disk %d, extras %s), manifest mismatches %d" % (
        sum(1 for p in mat.rglob("*") if p.is_file()), len(m2["files"]), overlay_files_total, overlay_entries_on_disk,
        overlay_root_extras, len(bad)))
    # compare Assembly-CSharp tree with cand_a43_patched compile tree
    tree = WORK / "trees/cand_a43_patched"
    cs_root = mat / "taming-overrides/Assets/Scripts/Assembly-CSharp"
    diffs = []
    for p in cs_root.rglob("*.cs"):
        rel = p.relative_to(cs_root)
        if not (tree / rel).exists():
            diffs.append(("missing_in_tree", str(rel))); continue
        if p.read_bytes() != (tree / rel).read_bytes():
            diffs.append(("content_diff", str(rel)))
    print("Assembly-CSharp candidate vs compiled cand_a43_patched tree: %d files, diffs %d %s" % (
        sum(1 for _ in cs_root.rglob("*.cs")), len(diffs), diffs[:5]))
    validation = {
        "schema": "tam24-wave3-addendum-validation/1",
        "materialized_files": sum(1 for p in mat.rglob("*") if p.is_file()),
        "overlay_entries": len(m2["files"]),
        "overlay_files_total": overlay_files_total,
        "overlay_entries_on_disk": overlay_entries_on_disk,
        "overlay_root_extras": overlay_root_extras,
        "manifest_mismatches": bad,
        "overlay_revision": m2["overlay_revision"],
        "wave3_overrides_count": m2["wave3"]["overrides_count"],
        "manifest_summary": m2["summary"],
        "cs_tree_vs_compiled_patched_tree": {"files": sum(1 for _ in cs_root.rglob("*.cs")), "diffs": diffs},
        "all74_compiled_metrics": json.loads((OUT / "verification_all74_fixed.json").read_text(encoding="utf-8"))["after"] | {"delta": json.loads((OUT / "verification_all74_fixed.json").read_text(encoding="utf-8"))["delta"]},
    }
    (OUT / "addendum_validation.json").write_text(json.dumps(validation, indent=1) + "\n", encoding="utf-8")


if __name__ == "__main__":
    main()
