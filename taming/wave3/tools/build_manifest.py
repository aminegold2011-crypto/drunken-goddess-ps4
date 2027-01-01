#!/usr/bin/env python3
"""Build tam13 manifest/ranking/blockers evidence from the Roslyn compile JSONs.

Inputs:
  --evidence-dir  directory containing compile_before.json, compile_after.json, verification.json
  --overrides-dir tam13 override root (taming/overrides/Assets/Scripts/Assembly-CSharp)
Outputs (written into --evidence-dir):
  manifest.json            per-file sha256 + before/after errors/markers + contributor/status
  baseline_ranking.json    fresh combined-tree compile ranking (before tree)
  blockers.json            transparent evidence-backed status for unshipped clusters
"""
import argparse
import hashlib
import json
from pathlib import Path

HELPER_A11 = {
    "LineFormat.cs",
    "MassageActionTable.cs",
    "Reception/Controllers/StrainResolver.cs",
    "SoundManager.cs",
    "TMPro/Examples/Benchmark04.cs",
    "TMPro/Examples/TMP_UiFrameRateCounter.cs",
    "WRMY/Lobby/ArinChat.cs",
    "WRMY/Lobby/LaundryBasketTalk.cs",
    "WRMY/Lobby/MapHitArea.cs",
}
HELPER_A27 = {"ActionListPanel.cs"}
ADAPTATIONS = {
    "ActionListPanel.cs": "owner adaptation: 2 direct reads/writes of private ButtonHoverScale.selectable "
                          "replaced with public SetSelectable(...) calls (same semantics; canonical tam12 "
                          "baseline keeps raw private field where helper's legacy tam02-wip baseline was public)",
    "WRMY/Lobby/LaundryBasketTalk.cs": "owner adaptation: 2 reads of private DialogueManager.isDialogue replaced "
                                       "with public IsOpen property (same semantics; canonical baseline private)",
}


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--evidence-dir", required=True)
    ap.add_argument("--overrides-dir", required=True)
    args = ap.parse_args()
    ev = Path(args.evidence_dir)
    ov = Path(args.overrides_dir)

    before = json.loads((ev / "compile_before.json").read_text(encoding="utf-8"))
    after = json.loads((ev / "compile_after.json").read_text(encoding="utf-8"))
    ver = json.loads((ev / "verification.json").read_text(encoding="utf-8"))

    be, ae = before["per_file_errors"], after["per_file_errors"]
    bm, am = before["per_file_markers"], after["per_file_markers"]

    entries = []
    for p in sorted(ov.rglob("*.cs")):
        rel = p.relative_to(ov).as_posix()
        txt = p.read_text(encoding="utf-8", errors="replace")
        hy = "HYPOTHESIS" in txt
        if rel in HELPER_A27:
            contributor = "agent-27 (helper branch agent-27/help-tam13 @08db98c2ff01a4d5ca8b7c73d91df7f9e180f444)"
        elif rel in HELPER_A11:
            contributor = "agent-11 (helper branch agent-11/help-tam13 @8327f792396889b3cd7b0a50f4c987824e87f7b4)"
        else:
            contributor = "agent-59 (owner)"
        status = "il_reconstructed_with_hypothesis" if hy else (
            "helper_il_reconstructed" if rel in HELPER_A11 or rel in HELPER_A27 else "il_reconstructed")
        entry = {
            "path": rel,
            "override_path": "taming/overrides/Assets/Scripts/Assembly-CSharp/" + rel,
            "sha256": sha256_file(p),
            "bytes": p.stat().st_size,
            "before_errors": be.get(rel, 0),
            "after_errors": ae.get(rel, 0),
            "before_markers": bm.get(rel, 0),
            "after_markers": am.get(rel, 0),
            "status": status,
            "contributor": contributor,
        }
        if rel in ADAPTATIONS:
            entry["owner_adaptation"] = ADAPTATIONS[rel]
        entries.append(entry)

    manifest = {
        "schema": "tam13-override-manifest/2",
        "task": "tam13",
        "branch": "agent-59/tam13",
        "base_branch": "main",
        "baseline_tree": ver["harness"]["baseline_tree"],
        "overrides": entries,
        "override_count": len(entries),
        "clean_override_count": sum(1 for e in entries
                                    if e["after_errors"] == 0 and e["after_markers"] == 0),
        "hypothesis_override_count": sum(1 for e in entries
                                         if e["status"] == "il_reconstructed_with_hypothesis"),
        "contributor_counts": {
            "agent-59": sum(1 for e in entries if e["contributor"].startswith("agent-59")),
            "agent-11": sum(1 for e in entries if e["contributor"].startswith("agent-11")),
            "agent-27": sum(1 for e in entries if e["contributor"].startswith("agent-27")),
        },
        "helper_contributions": {
            "agent-11": {
                "branch": "agent-11/help-tam13",
                "commit": "8327f792396889b3cd7b0a50f4c987824e87f7b4",
                "integrated_files": sorted(HELPER_A11),
                "not_integrated": {
                    "LockerMiniGame/ArinFaceScript.cs": (
                        "helper file compiles to 0/0 only on the legacy tam02-wip_partial baseline where "
                        "ArinStandingLook.Child/Show were publicized; on the canonical tam12 merged baseline "
                        "ArinStandingLook.Child/Show are private and the file gives 4 x CS0122. Kept out of "
                        "taming/overrides (helper copy remains at taming/tam13/helpers/agent-11/ and on the "
                        "helper branch). Next step: recover ArinStandingLook.cs (or use its public SetFace) "
                        "before promoting ArinFaceScript.cs."
                    )
                },
                "owner_adaptations": [
                    "ActionListPanel: helper file + 2 x ButtonHoverScale.selectable -> SetSelectable(...) public API",
                    "LaundryBasketTalk: 2 x DialogueManager.isDialogue -> IsOpen public property",
                ],
            },
            "agent-27": {
                "branch": "agent-27/help-tam13",
                "commit": "08db98c2ff01a4d5ca8b7c73d91df7f9e180f444",
                "integrated_files": sorted(HELPER_A27),
                "owner_adaptations": [
                    "ActionListPanel: 2 x ButtonHoverScale.selectable -> SetSelectable(...) public API"
                ],
            },
        },
        "totals": {
            "before": {k: ver["before"][k] for k in
                       ("errors", "files_with_errors", "files_zero_error_zero_markers", "markers_total")},
            "after": {k: ver["after"][k] for k in
                      ("errors", "files_with_errors", "files_zero_error_zero_markers", "markers_total")},
            "delta": ver["delta"],
            "conservation": ver["conservation"],
            "non_target_error_improvements": ver["non_target_error_improvements"],
        },
    }
    (ev / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")

    ranked = sorted(((be.get(k, 0), bm.get(k, 0), k) for k in
                     set(be) | set(bm) | set(ae) | set(am) if be.get(k, 0) or bm.get(k, 0)),
                    key=lambda t: (-t[0], -t[1], t[2]))
    ranking = {
        "schema": "tam13-baseline-ranking/1",
        "baseline": {
            "sources": before["sources"], "refs": before["refs"],
            "errors": before["errors"], "files_with_errors": before["files_with_errors"],
            "markers_total": sum(bm.values()),
            "files_zero_error_zero_markers": before["files_zero_error_zero_markers"],
        },
        "top_errors": [{"path": k, "errors": e, "markers": m} for e, m, k in ranked[:40] if e > 0],
        "zero_error_marker_only": [{"path": k, "markers": m} for e, m, k in ranked if e == 0 and m > 0],
        "after_top_errors": [
            {"path": k, "errors": after["per_file_errors"].get(k, 0),
             "markers": after["per_file_markers"].get(k, 0)}
            for k in sorted(after["per_file_errors"], key=lambda k: -after["per_file_errors"][k])[:25]],
    }
    (ev / "baseline_ranking.json").write_text(json.dumps(ranking, indent=1), encoding="utf-8")

    def counts(rel):
        return {"before_errors": be.get(rel, 0), "after_errors": ae.get(rel, 0),
                "before_markers": bm.get(rel, 0), "after_markers": am.get(rel, 0)}

    priority = [
        "DemoShowcase.cs", "ArinRequest.cs", "MassageTutorial.cs",
        "Reception/Controllers/ExpressionResolver.cs",
    ]
    blockers = {
        "schema": "tam13-blockers/2",
        "note": "Clusters left without a clean override; raw/baseline files unchanged (after == before except "
                "MassageTutorial.cs -5 cascade from the ActionListPanel.cs override). Counts are from the fresh "
                "388-source combined-tree Roslyn compile.",
        "priority_clusters": [
            {
                "path": rel, **counts(rel),
                "status": "blocked_documented",
                "reason": "Cpp2IL IL loss spread across many methods (unmanaged-memory loads, "
                          "unresolved Method not found calls, indirect jumps/calls, invalid "
                          "instructions). tam09 documented blocker JSONs/notes under "
                          "taming/tam09/evidence/blockers and taming/tam09/notes; tam13 "
                          "helpers a18 (DemoShowcase) and a27 (ArinRequest/MassageTutorial/"
                          "ExpressionResolver; a27 delivered ActionListPanel only) pushed no "
                          "override for these before delivery. No partial/wip file was promoted "
                          "to taming/overrides.",
                "tam09_blocker_reference": rel if rel != "DemoShowcase.cs" else None,
            } for rel in priority
        ],
        "marker_only_not_shipped": [
            {
                "path": "Reception/Data/TouchPoseTable.cs", **counts("Reception/Data/TouchPoseTable.cs"),
                "status": "blocked_documented",
                "reason": "17 markers: //IL_ type-mismatch comments, elided Object..ctor note, and "
                          "6 x unresolved @180552BE0 (Il2CppClass<Object> indirect calls) guarding "
                          "large switch dispatch blocks in Get(); switch tables/calls not recoverable "
                          "from the managed IL dump alone.",
            },
            {
                "path": "Reception/Data/TouchEffectTable.cs", **counts("Reception/Data/TouchEffectTable.cs"),
                "status": "blocked_documented",
                "reason": "8 markers: indirect jump / jump-table notes "
                          "(+45260C/+4524A4/+452524) whose target table contents are not present in "
                          "the managed IL dump; needs native libil2cpp/metadata recovery.",
            },
            {
                "path": "Reception/Data/TouchPermissionTable.cs", **counts("Reception/Data/TouchPermissionTable.cs"),
                "status": "blocked_documented",
                "reason": "5 markers: indirect jump / jump-table notes; table entries not recoverable "
                          "from the managed IL dump alone.",
            },
            {
                "path": "TMPro/TMP_PhoneNumberValidator.cs", **counts("TMPro/TMP_PhoneNumberValidator.cs"),
                "status": "blocked_documented",
                "reason": "3 markers: Validate() body lost (3 invalid jump targets); third-party TMP "
                          "example, not game logic.",
            },
            {
                "path": "PCManager.cs", **counts("PCManager.cs"),
                "status": "blocked_documented",
                "reason": "2 markers: unresolved Method not found @1804EC260 in UpdateIcons demo branch. "
                          "Same address appears in EroUnlocks.IsUnlocked / FertilityCycle / "
                          "HStatus.Level / FertilityIcon (returns object/bool placeholder); target "
                          "method not yet identified.",
            },
            {
                "path": "Cpp2ILInjected/Cpp2ILHelpers.cs", **counts("Cpp2ILInjected/Cpp2ILHelpers.cs"),
                "status": "structural_exception",
                "reason": "Declares NoteDecompilerIssue(string), so it always contains the marker "
                          "substring by definition; not a game source file and cannot be made "
                          "0-marker without breaking raw388 compilation.",
            },
        ],
        "helper_work_not_integrated": [
            {
                "path": "LockerMiniGame/ArinFaceScript.cs",
                "helper": "agent-11", "helper_branch": "agent-11/help-tam13",
                "helper_before_errors": 33, "helper_before_markers": 30,
                "status": "blocked_canonical_baseline_visibility",
                "reason": "Agent-11's clean file targets the legacy tam02-wip_partial baseline where "
                          "ArinStandingLook.Child/Show were publicized. On the canonical tam12 merged "
                          "baseline those methods are private in raw ArinStandingLook.cs, so applying the "
                          "helper file yields 4 x CS0122 (ArinFaceScript.cs lines 122-125). Not promoted to "
                          "taming/overrides; helper original kept at taming/tam13/helpers/agent-11/.",
            },
        ],
        "out_of_scope_tam12_marker_files": [
            {"path": rel, **counts(rel), "owner": "tam12"}
            for rel in ("ActionEntryButton.cs", "ArinNextPanel.cs",
                        "Reception/Controllers/CommandExecutor.cs", "WRMY/Lobby/HStatusPage.cs")
        ],
    }
    (ev / "blockers.json").write_text(json.dumps(blockers, indent=1), encoding="utf-8")
    print("manifest overrides=%d clean=%d hypothesis=%d contributors=%s" % (
        manifest["override_count"], manifest["clean_override_count"],
        manifest["hypothesis_override_count"], manifest["contributor_counts"]))
    print("ranking top errors:", [(r["path"], r["errors"]) for r in ranking["top_errors"][:5]])


if __name__ == "__main__":
    main()
