#!/usr/bin/env python3
"""Build tam18 blockers.json + manifest.json from blocker_analysis, trial3 notes and verification."""
import argparse
import hashlib
import json
from pathlib import Path

FILE_ORDER = [
    "WRMY/Legal/BuyFullVersionMenu.cs",
    "SleepCutController.cs",
    "TooltipPanel.cs",
    "VoiceReferenceReel.cs",
    "LockerMiniGame/LockerGameManager.cs",
]

REASONS = {
    "WRMY/Legal/BuyFullVersionMenu.cs": (
        "269 baseline Roslyn errors / 395 markers. Cpp2IL-lifted IL loses 81 decompiler-note sites: "
        "32 unresolved calls (6 distinct @180... stubs, including @181BBCFA0 in OnSceneLoaded, "
        "@1803EDEC0 in BuildButton/Refresh, @18101C140 in FillBody and repeated type-init stubs "
        "@18032B9C0/@18032B9E0/@18032C370), 5 indirect calls through unresolved vtable/class slots, "
        "and 44 unmanaged-memory field loads (mostly Boxed Style/Color struct reads). "
        "Mechanical normalization (ilspy_all + norm_ilspy: strip //IL_, rewrite (Type)(ref x), backing fields) "
        "still leaves 259 errors / 114 markers with 0 non-target regressions; no clean 0/0 file exists, so no partial override was promoted."
    ),
    "SleepCutController.cs": (
        "248 baseline Roslyn errors / 391 markers. Cpp2IL-lifted IL loses 85 decompiler-note sites: "
        "24 unresolved calls (10 distinct @180... stubs incl. @1803B3430 in UpdateHeartbeat, "
        "@1803EDE40 in PrepareHeartbeat, @1804E8E70 in RefreshList/ZoomBody/UpdateHeartbeat, "
        "@180502710, @181B31120, plus type-init/Reset stubs), 3 indirect calls (incl. RefreshButtonLabels), "
        "and 58 unmanaged-memory loads. Mechanical normalization leaves 302 errors / 124 markers "
        "with 0 non-target regressions; no clean 0/0 file exists, so no partial override was promoted."
    ),
    "TooltipPanel.cs": (
        "248 baseline Roslyn errors / 440 markers. Cpp2IL-lifted IL loses 126 decompiler-note sites: "
        "48 unresolved calls (type-init/exception stubs @18032B9C0/@18032B9E0/@18032C370 repeated across "
        "Build/AddTitle/AddDot/AddDivider/AddBullet/NewBullet/NewText, plus @180003030), 2 indirect jumps "
        "(AddDot/AddDivider), and 76 unmanaged-memory loads (Style struct offsets +10/+20/+30/+40/+50/+58, "
        "Color locals at rbp_v1, Image/Graphic class slots). Mechanical normalization still leaves "
        "240 errors / 174 markers with 0 non-target regressions; no clean 0/0 file exists, so no partial override was promoted."
    ),
    "VoiceReferenceReel.cs": (
        "230 baseline Roslyn errors / 310 markers. Cpp2IL-lifted IL loses 110 decompiler-note sites: "
        "20 unresolved calls (real lost calls @180ED5740 in SetUpFace, @18149E770 x3 and @180C6BDF0 in FaceFor, "
        "@181007A10 x3 in Run-coroutine path, @18032C750 Reset stubs x12), 2 indirect calls, 1 indirect jump "
        "(StopRunning), and 87 unmanaged-memory loads (state-machine fields, FaceFor regex groups, "
        "PhraseTimes list/dict accesses, static init). Mechanical normalization still leaves 232 errors / "
        "136 markers with 0 non-target regressions; no clean 0/0 file exists, so no partial override was promoted."
    ),
    "LockerMiniGame/LockerGameManager.cs": (
        "217 baseline Roslyn errors / 536 markers. Cpp2IL-lifted IL loses 142 decompiler-note sites: "
        "72 unresolved calls (9 distinct @180... stubs incl. @1803B1560 in Update/UpdateScrewVisuals/UpdateDanger, "
        "@1804910F0, @18049CD00, @1804A2640 in UpdateCarry, @181B31120 in UpdateTick, repeated type-init/Reset stubs), "
        "5 indirect calls, 2 indirect jumps (SetState + a MoveNext coroutine), and 63 unmanaged-memory loads. "
        "Mechanical normalization leaves 295 errors / 231 markers with 0 non-target regressions; no clean 0/0 "
        "file exists, so no partial override was promoted."
    ),
}


def sha256_file(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--analysis", required=True)
    ap.add_argument("--verification", required=True)
    ap.add_argument("--trial3-notes", required=True)
    ap.add_argument("--evidence-dir", required=True)
    ap.add_argument("--overrides-dir", required=True)
    ap.add_argument("--helper-status", default=None, help="optional JSON with helper branch status")
    args = ap.parse_args()

    analysis = json.loads(Path(args.analysis).read_text(encoding="utf-8"))
    verification = json.loads(Path(args.verification).read_text(encoding="utf-8"))
    t3notes = json.loads(Path(args.trial3_notes).read_text(encoding="utf-8"))
    ev = Path(args.evidence_dir)
    ov = Path(args.overrides_dir)
    helpers = json.loads(Path(args.helper_status).read_text(encoding="utf-8")) if args.helper_status else {}

    files = {}
    for rel in FILE_ORDER:
        a = analysis[rel]
        t = verification["targets"].get(rel, {})
        files[rel] = {
            "path": rel,
            "sha256_baseline": a["sha256_baseline"],
            "bytes": a["bytes"],
            "lines": a["lines"],
            "before_errors": t.get("before_errors", a["before_errors"]),
            "before_markers": t.get("before_markers", a["before_markers"]),
            "before_hard_markers": t.get("before_hard", 0),
            "after_errors": t.get("after_errors", a["before_errors"]),
            "after_markers": t.get("after_markers", a["before_markers"]),
            "after_hard_markers": t.get("after_hard", 0),
            "override_applied": bool(t.get("override_applied", False)),
            "status": "blocked_documented",
            "reason": REASONS[rel],
            "marker_breakdown": a["marker_breakdown"],
            "note_categories": a["note_categories"],
            "hard_note_count": a["hard_note_count"],
            "unresolved_addresses": a["unresolved_addresses"],
            "hard_notes": a["hard_notes"],
            "methods_with_loss_notes": a["methods_with_loss_notes"],
            "best_effort_normalized": {
                **a["best_effort_normalized"],
                "note_categories": t3notes[rel]["note_categories"],
                "note_calls": t3notes[rel]["note_calls"],
            },
        }

    blockers = {
        "schema": "tam18-blockers/1",
        "task": "tam18",
        "baseline": {
            "tree": verification["harness"]["baseline_tree"],
            "matches_expected_wave3": verification["harness"]["baseline_matches_expected_wave3"],
            "before": verification["before"],
        },
        "note": (
            "No clean 0-error / 0-active-marker full-file override could be produced for the five cluster-D files. "
            "All five remain at their verified wave-3 baseline counts (no partial/WIP override promoted; overrides/ is empty). "
            "Every file has Cpp2IL IL-loss notes (unresolved Method not found @180... calls, indirect calls/jumps, "
            "unmanaged-memory loads); the unique @180... call targets cannot be resolved from the provided lifted "
            "Assembly-CSharp.dll alone because no native libil2cpp binary/global-metadata is available on the RDP. "
            "Removing NoteDecompilerIssue calls or inventing the lost logic would be a fake pass, so files are documented as blocked."
        ),
        "overrides_delivered": [],
        "files": files,
        "helpers": helpers,
    }
    (ev / "blockers.json").write_text(json.dumps(blockers, indent=1), encoding="utf-8")

    overrides = sorted(str(p.relative_to(ov)).replace("\\", "/") for p in ov.rglob("*.cs")) if ov.is_dir() else []
    manifest = {
        "schema": "tam18-manifest/1",
        "task": "tam18",
        "baseline": verification["before"],
        "after": verification["after"],
        "delta": verification["delta"],
        "overrides_delivered": overrides,
        "overrides_count": len(overrides),
        "blocked_files": {
            rel: {
                "sha256_baseline": files[rel]["sha256_baseline"],
                "before_errors": files[rel]["before_errors"],
                "before_markers": files[rel]["before_markers"],
                "after_errors": files[rel]["after_errors"],
                "after_markers": files[rel]["after_markers"],
                "status": files[rel]["status"],
            } for rel in FILE_ORDER
        },
        "target_files_sha256": {rel: files[rel]["sha256_baseline"] for rel in FILE_ORDER},
        "evidence_files": {},
        "tools": {},
    }
    for p in sorted(ev.rglob("*")):
        if p.is_file() and p.name != "manifest.json" and p.suffix != ".gz":
            manifest["evidence_files"][p.relative_to(ev).as_posix()] = {
                "bytes": p.stat().st_size, "sha256": sha256_file(p)
            }
    tools_dir = ev.parent / "tools"
    if tools_dir.is_dir():
        for p in sorted(tools_dir.rglob("*")):
            if p.is_file() and p.name != "manifest.json":
                manifest["tools"][p.relative_to(tools_dir).as_posix()] = {
                    "bytes": p.stat().st_size, "sha256": sha256_file(p)
                }
    (ev / "manifest.json").write_text(json.dumps(manifest, indent=1), encoding="utf-8")
    print("wrote blockers.json files=%d and manifest.json overrides=%d" % (len(files), len(overrides)))


if __name__ == "__main__":
    main()
