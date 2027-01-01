#!/usr/bin/env python3
"""Assemble the merged wave-3 Taming overlay candidate (tam12 candidate base +
tam13 26 + 4 parse fixtures + 71 wave-3 overrides) under repo/taming/wave3/candidate
and compute the exact delta/push list vs the tam12 candidate snapshot (overlay rev 3).

Run on the agent-48 harness where:
  C:/taming/inputs/tam12_candidate  <- origin/agent-38/tam12:taming/tam12/candidate
  C:/taming/inputs/tam13            <- origin/agent-59/tam13:taming/overrides/Assets/Scripts/Assembly-CSharp
  C:/taming/parse_fixtures          <- canonical 4 parse fixtures
  C:/taming/wave3_extract/tamNN     <- origin/agent-XX/tamNN:taming/tamNN/overrides/Assets/Scripts/Assembly-CSharp
"""
import hashlib, json, shutil, sys
from pathlib import Path

REPO = Path(r"C:\dgps4-a48\repo")
TAMING = Path(r"C:\taming")
BASE = TAMING / "inputs" / "tam12_candidate"
OUT = REPO / "taming" / "wave3" / "candidate"
INFO = TAMING / "wave3_work" / "candidate_info.json"
CS = "Assets/Scripts/Assembly-CSharp"
TAMS = [15, 16, 17, 18, 19, 20, 21, 22, 23]


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()


def copy_tree_clean(src, dst):
    if dst.exists():
        shutil.rmtree(dst)
    dst.mkdir(parents=True)
    n = 0
    for p in sorted(src.rglob("*")):
        if p.is_file():
            rel = p.relative_to(src)
            t = dst / rel
            t.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(p, t)
            n += 1
    return n


def overlay(src_root, dst_root, source, applied):
    n = 0
    for p in sorted(src_root.rglob("*.cs")):
        rel = p.relative_to(src_root).as_posix()
        dst = dst_root / rel
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(p, dst)
        applied[CS + "/" + rel] = {"source": source, "sha256": sha(dst), "bytes": dst.stat().st_size}
        n += 1
    return n


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    n = copy_tree_clean(BASE, OUT)
    print("copied tam12 candidate snapshot files:", n)

    # bump overlay revision in workflow defaults 3 -> 5 (MDRG branch already has rev4)
    wf = OUT / ".github" / "workflows" / "taming-ios.yml"
    wtext = wf.read_text(encoding="utf-8")
    if 'default: "3"' not in wtext:
        print("ERROR: expected workflow default overlay_revision 3")
        sys.exit(2)
    wtext = wtext.replace('default: "3"', 'default: "5"', 1)
    wtext = wtext.replace("OVERLAY_REVISION: ${{ inputs.overlay_revision || '3' }}",
                          "OVERLAY_REVISION: ${{ inputs.overlay_revision || '5' }}", 1)
    wf.write_text(wtext, encoding="utf-8", newline="\n")

    ov = OUT / "taming-overrides"
    applied = {}

    # 1) tam13 26 overrides
    n13 = overlay(TAMING / "inputs" / "tam13" / "Assets" / "Scripts" / "Assembly-CSharp",
                  ov / CS, "tam13", applied)
    # 2) 4 parse fixtures (from tam02 wip_partial per tam13 README)
    nfx = overlay(TAMING / "parse_fixtures" / "Assets" / "Scripts" / "Assembly-CSharp",
                  ov / CS, "parse-fixtures", applied)
    # 3) wave-3 overrides tam15..tam23 (in numeric order; no target collisions)
    nw3 = 0
    w3_by_tam = {}
    for t in TAMS:
        root = TAMING / "wave3_extract" / f"tam{t}" / "Assets" / "Scripts" / "Assembly-CSharp"
        if not root.is_dir():
            continue
        k = overlay(root, ov / CS, f"tam{t}", applied)
        w3_by_tam[f"tam{t}"] = k
        nw3 += k
    print("applied tam13", n13, "fixtures", nfx, "wave3", nw3, "unique overlay targets", len(applied))

    # 4) rebuild taming-overrides/manifest.json from the final tree
    base_manifest = json.loads((BASE / "taming-overrides" / "manifest.json").read_text(encoding="utf-8"))
    base_by_path = {e["path"]: e for e in base_manifest["files"]}
    payload = []
    for top in ("Assets", "Packages", "ProjectSettings"):
        root = ov / top
        if root.is_dir():
            for p in sorted(root.rglob("*")):
                if p.is_file():
                    payload.append(p.relative_to(ov).as_posix())
    payload.sort()
    entries = []
    by_source = {}
    add = replace = 0
    total_bytes = 0
    for rel in payload:
        p = ov / rel
        b = p.stat().st_size
        total_bytes += b
        if rel in applied:
            ap = applied[rel]
            src = ap["source"]
            h = ap["sha256"]
        elif rel in base_by_path:
            src = base_by_path[rel].get("source", "tam12")
            h = sha(p)
        else:
            print("ERROR: payload file not in base manifest or overlays:", rel)
            sys.exit(3)
        if rel in base_by_path:
            action = base_by_path[rel].get("action", "replace")
        else:
            # Every wave-3/fixture/tam13 overlay addition is a reconstructed
            # Assembly-CSharp.cs script that already exists in the Unity project,
            # so the apply step replaces it (action is informational metadata).
            action = "replace"
        if action == "add":
            add += 1
        else:
            replace += 1
        by_source[src] = by_source.get(src, 0) + 1
        entries.append({"path": rel, "action": action, "bytes": b, "sha256": h, "source": src})
    new_manifest = dict(base_manifest)
    new_manifest["schema"] = "taming-override-manifest/1"
    new_manifest["task"] = "tam24-wave3"
    new_manifest["overlay_revision"] = 5
    new_manifest["generated_by"] = "taming/wave3/tools/assemble_candidate.py (agent-48 help-tam24)"
    new_manifest["files"] = entries
    srcs = dict(base_manifest.get("sources", {}))
    srcs["tam13"] = "agent-59/tam13 @ d25b476cd938dda4d7cf0a745922eca7babb7ee5 (26 clean Assembly-CSharp overrides)"
    srcs["parse-fixtures"] = "canonical 4 parse fixtures (from tam02 wip_partial, per tam13 README)"
    srcs["tam15"] = "agent-49/tam15 @ c296697752fa0c44b533b5dbe23e62fa177b8a58 (3 clean overrides)"
    srcs["tam16"] = "agent-52/tam16 @ c70f7b998ae2b858ad5861954dd2585d19db74ad (1 clean override)"
    srcs["tam17"] = "agent-58/tam17 @ 34908707c27f8bb94677ac30c1942169d8bb3240 (2 clean overrides)"
    srcs["tam20"] = "agent-59/tam20 @ 24e86cee23a16540ce8208a9640dacefc0a21f6c (6 clean overrides)"
    srcs["tam21"] = "agent-60/tam21 @ dd894f7bac6948c246bce8cbfb92497aa45971b1 (2 clean overrides)"
    srcs["tam22"] = "agent-57/tam22 @ f2b6914208c381eebcae4059816f64ef065d1cd6 (24 clean overrides)"
    srcs["tam23"] = "agent-56/tam23 @ 6e3d23c65d1869bf5ccc1403ac9dbb2caadb572b (33 clean overrides)"
    new_manifest["sources"] = srcs
    # Keep only labels whose described file is still the tam12 marker-fix payload.
    final_source = {e["path"]: e["source"] for e in entries}
    new_manifest["labels"] = {
        k: v for k, v in base_manifest.get("labels", {}).items()
        if final_source.get(k) == base_by_path.get(k, {}).get("source")
    }
    new_manifest["summary"] = {
        "files": len(entries),
        "bytes": total_bytes,
        "add": add,
        "replace": replace,
        "deletions": len(base_manifest.get("deletions", [])),
        "by_source": dict(sorted(by_source.items())),
        "wave3_overrides": nw3,
    }
    (ov / "manifest.json").write_text(json.dumps(new_manifest, indent=2) + "\n", encoding="utf-8", newline="\n")

    # 5) README files
    readme = f"""# Taming repair overlay (wave-3 merged candidate, overlay revision 5)

Merged text-only overlay for the Taming Massage Parlor Unity export (run `52770793666`,
MDRG base `4fcdb108046176bd626e7ed0981ce727f546e13f`). Built by
`taming/wave3/tools/assemble_candidate.py` (agent-48, tam24 helper) from:

- the tam12 candidate overlay revision 3 (`agent-38/tam12` @ `83a54ad0`) - 447 payload files
  (tam02/tam04/tam05/tam09/tam10/tam11/tam12-markers, 6 TMP shader deletions);
- the 26 tam13 clean Assembly-CSharp overrides (`agent-59/tam13` @ `d25b476c`);
- the 4 canonical parse fixtures (from tam02 wip_partial; used by the wave-3 baseline);
- the 71 independent-verified wave-3 clean overrides: tam15 (3), tam16 (1), tam17 (2),
  tam20 (6), tam21 (2), tam22 (24), tam23 (33). tam18/tam19 delivered no overrides
  (documented IL-loss blockers only).

Final payload: **{len(entries)} files, {total_bytes} bytes** (add {add}, replace {replace},
deletions {len(base_manifest.get('deletions', []))}) + `deletions.json`, `manifest.json`,
`README.md` = {len(entries) + 3} files in `taming-overrides/`.

## Verification (independent, agent-48 / tam24)

On the 388-source wave-3 baseline tree the merged overlay compiles with Roslyn csc to
**6,612 errors / 40 files with errors / 348 zero-error files / 342 zero-error + 0-marker /
12,607 active markers / 0 hard markers** (baseline: 12,849 / 111 / 277 / **271** / 23,496 / 0;
the historical "275" zero+0-marker figure is a relative-path key artifact of
compile_real.py, true intersection is 271 = 277 - 6 marker-only files).
All 71 wave-3 target files compile 0 errors / 0 active markers; deltas are conserved exactly
(-6,237 errors = -6,182 target - 55 non-target cascades; -10,889 markers) with 0 regressions.
Exact per-file hashes, counts, ownership and blocker evidence are in the DG fleet repo
`taming/wave3/evidence/` (compile_before.json, compile_after.json, verification.json,
ranking.json, blockers.json, manifest.json, owner_claims_audit.json, validation.log).

## Labels and fidelity caveats (preserved from owner branches)

- `// HYPOTHESIS:` comments mark inferred logic wherever the Cpp2IL-lifted IL lost operands,
  call targets or layout constants; 652 HYPOTHESIS comment lines across 69/71 overrides.
  `LockerMiniGame/LockerEntryDoor.cs` and `SaveLoadPanel.cs` have none (ILSpy-shaped bodies
  with no inferred blocks). They are documented per owner in `taming/wave3/evidence/blockers.json`.
- tam15 overrides are clean-compile but partial-IL-fidelity (DemoShowcase 26 blocker sites:
  2 body-lost MoveNext stubs, 6 partial IL loss, 1 pseudo-IL stack-arg damage, 17 isolated
  notes; FacePartTransitions 168 note sites; ChangingRoomManager 4 lost iterator stubs etc.).
  tam20/tam22/tam23 overrides carry HYPOTHESIS sites where IL was lost; tam16
  MeasureDetailPage has 33 HYPOTHESIS lines and one blocked guard noted inline.
- tam10 `Reception/Controllers/OrderMenuBuilder.cs` remains PARTIAL (from tam12 README);
  Wave-3 overrides do not replace it.
- 40 files in clusters tam16-tam23 remain transparent blockers / pending helpers (see
  evidence/blockers.json) and are intentionally NOT shipped as overrides. tam19 delivered no
  overrides and no final blocker ledger (report still marked pending); those 6 files are
  listed from the baseline ranking/notes.

## Apply (MDRG Taming iOS branch)

```sh
python3 scripts/taming/apply_taming_overlay.py taming-overrides UnityProject --manifest overlay-manifest.json
python3 scripts/taming/validate_taming_project.py UnityProject --json-out project-preflight.json
```

The workflow default `overlay_revision` is bumped to `5` to invalidate the Unity Library
cache. Never push this overlay to MDRG main; apply on the tam12/candidate branch / CI PR.
"""
    (ov / "README.md").write_text(readme, encoding="utf-8", newline="\n")
    cand_readme = f"""# Taming wave-3 merged candidate (agent-48 / tam24 helper)

Complete MDRG `tam12/candidate`-layout overlay bundle:

- `taming-overrides/` - merged overlay (Assets/, Packages/, ProjectSettings/,
  deletions.json, manifest.json, README.md): **{len(entries)} payload files** ({total_bytes} bytes).
- `scripts/taming/apply_taming_overlay.py` - unchanged from tam12 candidate rev 3.
- `.github/workflows/taming-ios.yml` - overlay_revision default bumped 3 -> 5 (for cache
  invalidation; the MDRG branch is already at rev 4).

Delta vs `agent-38/tam12` candidate snapshot (rev 3): see `../evidence/mdrg_push_list.json`
(exact add/replace list with sha256/bytes). Do not push to MDRG main; push to a candidate
branch and run the workflow `mode=compile` first, then `mode=build` once clean.

Independent verification: 71/71 wave-3 targets 0 errors / 0 markers in the 388-source tree;
merged tree 6,612 errors / 40 error files / 348 zero-error files / 342 zero+0-marker /
12,607 markers / 0 hard markers; 0 regressions. Full evidence: `../evidence/`.
"""
    (OUT / "README.md").write_text(cand_readme, encoding="utf-8", newline="\n")

    # 6) compute delta vs tam12 candidate snapshot (tam12/candidate rev3 tree)
    base_files = {p.relative_to(BASE).as_posix(): p for p in BASE.rglob("*") if p.is_file()}
    out_files = {p.relative_to(OUT).as_posix(): p for p in OUT.rglob("*") if p.is_file()}
    added, replaced, deleted = [], [], []
    for rel in sorted(set(base_files) | set(out_files)):
        if rel in out_files and rel not in base_files:
            added.append({"path": rel, "sha256": sha(out_files[rel]), "bytes": out_files[rel].stat().st_size})
        elif rel in base_files and rel not in out_files:
            deleted.append({"path": rel})
        elif sha(base_files[rel]) != sha(out_files[rel]):
            replaced.append({"path": rel, "sha256": sha(out_files[rel]),
                             "bytes": out_files[rel].stat().st_size,
                             "old_sha256": sha(base_files[rel])})
    src_map = {}
    for e in entries:
        src_map["taming-overrides/" + e["path"]] = e["source"]
    for item in added + replaced:
        item["source"] = src_map.get(item["path"], "bundle-metadata")
    info = {
        "snapshot": str(BASE),
        "snapshot_note": "local extraction of origin/agent-38/tam12:taming/tam12/candidate (rev 3; MDRG branch tam12/candidate @ 92e9bda107 is rev 4 with a workflow fix)",
        "candidate_files_total": len(out_files),
        "taming_overrides_files_total": len([r for r in out_files if r.startswith("taming-overrides/")]),
        "payload_files": len(entries),
        "payload_bytes": total_bytes,
        "payload_manifest_sha256": sha(ov / "manifest.json"),
        "payload_sha256sums": {e["path"]: e["sha256"] for e in entries},
        "workflow_changed": sha(OUT / ".github/workflows/taming-ios.yml") != sha(BASE / ".github/workflows/taming-ios.yml"),
        "added": added,
        "replaced": replaced,
        "deleted": deleted,
        "counts": {"added": len(added), "replaced": len(replaced), "deleted": len(deleted)},
        "overlay_revision": 5,
    }
    INFO.write_text(json.dumps(info, indent=1), encoding="utf-8", newline="\n")
    print("candidate built:", json.dumps({k: info[k] for k in ("candidate_files_total", "taming_overrides_files_total", "payload_files", "payload_bytes", "counts")}))
    print("workflow_changed:", info["workflow_changed"])


if __name__ == "__main__":
    main()
