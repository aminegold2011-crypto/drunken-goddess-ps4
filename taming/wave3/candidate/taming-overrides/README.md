# Taming repair overlay (wave-3 merged candidate, overlay revision 5)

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

Final payload: **540 files, 5026495 bytes** (add 95, replace 445,
deletions 6) + `deletions.json`, `manifest.json`,
`README.md` = 543 files in `taming-overrides/`.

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
