# Taming wave-3 merged evidence (tam24, owner agent-41)

Independent verification of all wave-3 Assembly-CSharp overrides over the clean
post-tam13 baseline (`baseline_wave3`: raw388 + 4 parse fixtures + tam12 253 +
tam13 26 = 388 sources, 271 refs). Host Roslyn csc 10.0.405 via tam13
`compile_real.py`; no Unity/device build claimed.

## Headline

| metric | baseline (after tam13) | merged wave-3 (74 overrides) | delta |
|---|---:|---:|---:|
| errors | 12,849 | 6,256 | -6,593 |
| files with errors | 111 | 37 | -74 |
| zero-error files | 277 | 351 | +74 |
| zero-error + 0 markers (true) | 271 | 345 | +74 |
| active markers | 23,496 | 11,917 | -11,579 |
| hard markers | 0 | 0 | 0 |

- 74/74 canonical overrides compile 0 errors / 0 active markers / 0 hard markers
  in the merged tree; exact delta conservation; 0 regressions in other files;
  the only 74 changed files are exactly the 74 targets.
- 71 owner-branch overrides + 3 helper-only canonical overrides
  (`RageReaction.cs` a42/help-tam20, `WRMY/Opening/OpeningIntro.cs`
  a55/help-tam22, `OptionButtons.cs` a53/help-tam22) + 5 post-owner fidelity
  fixes integrated (M1Massage ctor initializers from a49/help-tam24;
  LockerLobbyReturn saved locals, ArinStandingLook Child deref/ref cache,
  BraPeekSlider annotations from a46/help-tam23 round3; OpeningStageScript
  5 raw-IL defects from a50/help-tam17).
- Non-target cascade improvement: -47 errors across 6 files (ArinRequest -2,
  FaceController -2, LockerMiniGame/ArinLobbyFlow -10, MassageTutorial -18,
  PartCondition -13, SleepCutController -2); 0 marker changes.
- 43 unresolved files remain: 37 error files (6,256 errors) and 6 marker-only
  zero-error files (36 markers). See `blockers.json`, `error_ranking.json`.
- Metric correction: tam13's scalar `275 zero-error+0-marker` is a key-prefix
  artifact; the true baseline intersection is 271 (277 zero-error minus 6
  marker-only files); after wave-3 it is 345 (351 minus the same 6).

## Files

- `compile_before.json`, `compile_after.json` — normalized per-file Roslyn
  errors/markers (post-tam13 baseline; final merged wave-3 tree).
- `verification.json` — full audit: before/after, delta conservation, 74
  per-override rows (sha256/bytes/before/after/HYPOTHESIS/post-owner fix),
  non-target improvements/regressions, fixed single-file checks, remaining list.
- `override_audit.json` — per-override audit table (74 rows).
- `manifest.json` / `candidate_manifest.json` — candidate payload manifest is
  also at `../candidate/taming-overrides/manifest.json` (overlay_revision 5);
  `candidate_manifest.json` hashes all 545 candidate files.
- `blockers.json` — quarantined/rejected candidates,
  post-owner fixes, manifest findings, helper cross-checks, remaining files by
  cluster (tam16/18/19/20/21/22/23 + 6 marker-only files + unassigned 2).
- `error_ranking.json`, `baseline_ranking.json` — remaining/baseline rankings.
- `pushlist.json` — diff vs tam12 candidate base (83a54ad0) and vs MDRG
  `tam12/candidate @ 92e9bda107` (rev4), plus overlay metadata refresh notes.
- `single_file_results_owner_versions.json`, `redflag_scan_owner_versions.json`
  — pre-fix owner-version single-file results and red-flag scan.
- `pair_checks.json` — documented coupling pair compiles (DateSkipController +
  DateSkipSidePanel; SaveLoadPanel + SaveSlot), both clean.
- `optionbuttons_solo_check.json` — tam24 owner solo compile of OptionButtons.cs.
- `candidate_apply_test.json` — apply_taming_overlay.py test proving candidate
  reproduces the verified merged tree.
- `validation.log` — exact counts/commands log.
- `baseline_rebuild_proof.json` — provenance proof of baseline_wave3.
- `wave3_owner_inventory.json` — owner-version override inventory.
- `../tools/` — tam13 calibrated `compile_real.py`, `verify_compile.py`,
  `build_manifest.py` + tam24 drivers (`tam24_build_final.py`,
  `tam24_run_final_verify.py`, `build_candidate.py`).
