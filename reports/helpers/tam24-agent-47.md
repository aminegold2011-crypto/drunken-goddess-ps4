# tam24 — Independent wave-3 override audit + merged candidate bundle (helper agent-47)

## Summary

Independent recompilation and audit of all 71 delivered wave-3 Taming overrides against the
post-tam13 clean baseline (388 sources, 271 refs), a hardened merged wave-3 candidate tree
(73 overrides) and full evidence bundle delivered on branch `agent-47/help-tam24`
(base main `613896ee`).

- **All 71 owner overrides compile clean in the merged tree** (0 errors / 0 active markers /
  0 hard markers each): tam15 3, tam16 1, tam17 2, tam20 6, tam21 2, tam22 24, tam23 33;
  tam18 and tam19 delivered 0 overrides.
- **Merged candidate (73 overrides = 66 owner-identical + 5 verified replacements + 2
  helper-only clean overrides)**: baseline 12,849 errors / 111 files with errors / 277
  zero-error / **271** true zero-error+0-marker / 23,496 markers / 0 hard -> **6,349 errors /
  38 files with errors / 350 zero-error / 344 zero-error+0-marker / 12,092 markers / 0 hard**.
  Delta **-6,500 errors / -11,404 markers**, exact per-file conservation, **0 regressions**
  (error/marker/hard), 0 non-target marker changes; non-target error improvements -47 across
  7 files. **73/73 targets 0e/0mk/0hard.**
- **CRITICAL FINDING — quarantined tam22 owner `M1Massage.cs`**: owner override (sha256
  `31a0a17393f4d6e44976c11e69ee43ca3b931692d2f3eee8939d0b3922694fa4`, 17,396 B) dropped the
  raw388 baseline constructor (baseline lines 1947-1953: `actions = new List<M1Action>();
  undressPushed = new bool[2]; base..ctor();`), leaving `private readonly List<M1Action>
  actions;` and `private readonly bool[] undressPushed;` uninitialized while `LoadTable()`
  calls `actions.Add(...)` and `Begin()` writes `undressPushed[0/1]` -> runtime
  `NullReferenceException` despite 0e/0mk compile (fake-clean). Candidate replaces it with a
  ctor-restored variant (sha256 `8e0c1c6db83e33c5bb01e0d53a0103419d0a0f54aef32835d9ebdb8cb9bea312`,
  17,488 B); original archived under `taming/wave3/evidence/quarantine/`.
- **Hardened helper integrations** (compile-verified here, identical aggregate totals to the
  plain 71/73 merges): tam23 round3 `BraPeekSlider.cs`, `LockerMiniGame/ArinStandingLook.cs`,
  `LockerMiniGame/LockerLobbyReturn.cs` (fixes 4 saved-local defects; a54 annotated copy);
  agent-50/help-tam17 OSS fix candidate `WRMY/Lobby/OpeningStageScript.cs` (5 IL mismatch fixes);
  helper-only clean `RageReaction.cs` (a42/help-tam20) and `WRMY/Opening/OpeningIntro.cs`
  (a55/help-tam22). Owner originals archived + patches included.
- **Rejected fake-clean (excluded)**: tam23 `WRMY/Lobby/MeasureBody.cs` (4e/72mk), `Reception/
  Controllers/DanaArmSelector.cs` (4e/59mk), `Reception/Utils/GuestDebugUI.cs` (5e/20mk) —
  13e/151mk residual, rejected by a53 round2 / owner / a54.
- **Deliverables**: `taming/wave3/candidate/taming-overrides/` (539 overlay files, 4,875,874 B,
  overlay_revision 5) + `taming/wave3/candidate/scripts/taming/apply_taming_overlay.py`;
  `taming/wave3/overrides/Assets/Scripts/Assembly-CSharp/` (73 override mirror);
  `taming/wave3/evidence/` (before/after JSON, verification, manifest, baseline_ranking,
  blockers, quarantine, patches, claims_check, audit_scan, pushlist, tam12_comparison,
  validation.log, gzipped logs); `taming/wave3/tools/verify_wave3.py`; `taming/wave3/README.md`.
- **vs tam12 base (agent-38/tam12 @ 83a54ad056 overlay rev3)**: **99 overlay files change**
  (92 added = 24 tam13 + 68 wave-3; 7 modified = 2 tam13 + 5 wave-3). Overlay entries 447 ->
  539; bytes 3,778,058 -> 4,875,874. MDRG `tam12/candidate @ 92e9bda107` (rev4) was not
  fetchable from this RDP; workflow intentionally not bundled to avoid overwriting its Unity
  workflow fix.
- **Verdict: PASS WITH FINDINGS**; host Roslyn only, no Unity/iOS device build claimed.

## Findings

### 1. Baseline metric bug (275 vs 271) and independent baseline reproduction

Fresh baseline compile with tam13 calibrated `C:\taming\tools\compile_real.py` (sha256
`511469e61e98c1c59e2d1377cae1e7147dbe8ba71ffc3d64b1d504a3aeb0fe7a`) and refs
`C:\taming\unityrefs\refs2` reproduced: 388 sources, 271 refs, 12,849 errors, 111 error files,
277 zero-error, 23,496 markers / 113 marker files, 0 hard markers, 0 hard files. The tam13
scalar `files_zero_error_zero_markers: 275` is inflated because `per_file_errors` keys use
`after_src\...` backslashes (and relative paths when cwd is not neutral) while
`per_file_markers` keys are forward-slash relative; true per-file intersection = **271**
(confirmed independently by a41/a42/a43/a48/a49/a50/a54). My tool normalizes both key sets.

### 2. Independent per-task results (73-file candidate, normalized keys)

| task | files | HYPOTHESIS occ | baseline e / mk (targets) | after e / mk | target delta e / mk |
|---|---:|---:|---:|---:|---:|
| tam15 | 3 | 42 | 1,472 / 1,950 | 0 / 0 | -1,472 / -1,950 |
| tam16 | 1 | 33 | 403 / 717 | 0 / 0 | -403 / -717 |
| tam17 | 2 | 57 | 574 / 1,020 | 0 / 0 | -574 / -1,020 |
| tam20 | 7 (+1 helper RageReaction) | 94 | 1,132 / 1,980 | 0 / 0 | -1,132 / -1,980 |
| tam21 | 2 | 30 | 265 / 493 | 0 / 0 | -265 / -493 |
| tam22 | 25 (+1 helper OpeningIntro) | 222 | 1,951 / 3,649 | 0 / 0 | -1,951 / -3,649 |
| tam23 | 33 | 228 | 656 / 1,595 | 0 / 0 | -656 / -1,595 |
| **total** | **73** | **706** | **6,453 / 11,404** | **0 / 0** | **-6,453 / -11,404** |

- 71-file owner-only merge (`owner71`): after **6,612e / 40 fwe / 348 zero-error / 342
  zero+0mk / 12,607 mk / 0 hard**, delta -6,237e/-10,889mk (target -6,182/-10,889; non-target
  -55e/0mk across 7 files), conserved, 0 regressions. Matches helper a43's independent numbers.
- Plain 73 merge without round3/OSS (`all73`/`fixed73`): after **6,349e / 38 fwe / 350 zero /
  344 zero+0mk / 12,092 mk / 0 hard**, same as final candidate (round3/OSS refinements change
  no diagnostics). Matches helper a49's all-73 fixed numbers.
- The 5 replaced owner files (all compile clean; owner originals in quarantine archive, diffs
  in `evidence/patches/`):
  - `M1Massage.cs` (tam22): owner `31a0a173...` -> candidate `8e0c1c6d...` (ctor restore;
    a49/help-tam24 field-initializer equivalent `1d0a855d...` also clean);
  - `WRMY/Lobby/OpeningStageScript.cs` (tam17): owner `930a4bfdf4ed...` -> a50 fix
    `c671ba3a16fa...` (78,859 B; Switch sway bool test, Jolt jitter/teleport, etc. per
    `taming/tam17/helpers/agent-50/evidence/review_findings.md`);
  - `BraPeekSlider.cs` (tam23): owner -> a46 round3 `11c08c65ac88...` (HYPOTHESIS annotations);
  - `LockerMiniGame/ArinStandingLook.cs` (tam23): owner -> a46 round3 `8a0e78f39242...`
    (Child()/annotation refinement);
  - `LockerMiniGame/LockerLobbyReturn.cs` (tam23): owner -> a54 annotated round3
    `a0ca899a4957...` (fixes 4 saved-local defects: Pending captured before clear; fadeDuration
    saved before zeroing; plus annotation; a46 base `6bb49e99147a...`).
- 2 helper-only clean overrides added (not in owner branches): `RageReaction.cs` sha
  `83b9d677211b33c41cdd7a25bc384fafa4d392f2c535f4494309c99fbba98a19` (26,195 B, a42/help-tam20
  @825f78e8; baseline 159e/278mk -> 0/0); `WRMY/Opening/OpeningIntro.cs` sha
  `a20e28e4fb06e4dcfa365ccc3487f3ca8288226d11057be7fd2ddc7409ef91cb` (31,863 B, a55/help-tam22
  @acbc15d7; 112e/237mk -> 0/0).
- Cross-file coupling: 69/71 owner overrides are solo-clean; documented pairs `DateSkipController`
  + `DateSkipSidePanel` (9 CS0122 solo) and `SaveLoadPanel` + `SaveSlot` (2 CS0122 solo) both
  members are included and clean in merged tree (consistent with a43).

### 3. Evidence cross-check (owner claims vs independent compile)

`evidence/claims_check.json` compares all 71 owner target before/after error+marker counts
against the owner evidence JSONs (tam15 verification, tam16 final verification, tam17 manifest,
tam20 manifest, tam21 roslyn verification, tam22 owner_final24, tam23 manifest): **71/71 claims
found, 0 count mismatches**. **7 tam23 owner-annotated files have stale manifest sha256/bytes**
(claimed vs actual delivered branch blob; all delivered blobs compile 0e/0mk):
`BubbleLine.cs`, `CharacterInteractionMenu.cs`, `CustomerManager.cs`, `FaceZoom.cs`,
`MassageRejection.cs`, `Reception/Controllers/DanaAssShakeVisual.cs`, `SaveSlot.cs` (same 7
found by a43/a54). My manifest hashes are computed from the actual bytes.

### 4. Static / semantic audit

`evidence/audit_scan.json` over the 73 candidate files: 0 active markers (`//IL_`,
`NoteDecompilerIssue`, `Method not found @`), 0 hard markers (`/*Error`, `Error near IL_`,
`Stack underflow`, `void x =`), HYPOTHESIS labels in **71/73 files (706 occurrences)**; the 2
without (`LockerMiniGame/LockerEntryDoor.cs`, `SaveLoadPanel.cs`) are exact/visibility-only
recoveries per tam23. Uninitialized-readonly heuristic flags none (M1Massage fixed).
Token triage: `return null;` are guards/iterator yields; `NotSupportedException` are canonical
compiler-generated iterator `Reset()` throws; `NullReferenceException` are pre-existing
Cpp2IL null-check lifts; no TODO/FIXME/NotImplementedException placeholders. Constructor-drop
audit of baseline explicit ctors found 12 overrides without the literal ctor; 11 preserve
baseline values via field initializers (verified `DateSkipSidePanel.localized`,
`MassageModeUI.savedActive/savedPositions`, `SpeakerFocus._actors`, `OpeningCuts` fields,
ArinNextPanel/ModeRuleHint color fields), only M1Massage failed.

### 5. Incomplete / blocked work found (see `evidence/blockers.json`, `quarantine.json`)

- **tam19 incomplete**: board marked done at 14:18Z with 0 overrides, no blockers.json/manifest/
  verification-after, report `reports/taming/tam19.md` is a 904-byte pending stub. 6 cluster-E
  files untouched: `ResultPanel.cs` 216e/338mk, `WRMY/Lobby/HStatusPage.cs` 212/412,
  `WRMY/Lobby/TimeSlotCard.cs` 203/311, `ArinMood.cs` 184/361, `WRMY/Lobby/ProfileArinLook.cs`
  182/302, `S1Massage.cs` 181/202 (1,178e baseline). Reopen/dispatch owner.
- **tam22 only 24/30 delivered**: remaining 5 undelivered (~448e/873mk baseline): `SMMassage.cs`
  109/174, `UIManager.cs` 103/169, `OptionButtons.cs` 93/175, `LockerMiniGame/ArinLobbyFlow.cs`
  74/146 (-10 after tam23 visibility), `Reception/Controllers/PlayerActionSequencer.cs` 59/209;
  plus `OpeningIntro.cs` resolved by a55 helper candidate (now in candidate).
- **IL-loss blockers**: tam16 2 files (`CommandExecutor` 422/1476, `MassageTutorial` 402/639
  after -18) + `MeasureDetailPage` clean; tam17 2 files (`ArinRequest` 385/873 after -2,
  `ExpressionResolver` 288/543; 38+29 blocked methods); tam18 5 files (`BuyFullVersionMenu`
  269/395, `TooltipPanel` 248/440, `SleepCutController` 246/391 after -2, `VoiceReferenceReel`
  230/310, `LockerGameManager` 217/536; 216 hard-loss notes); tam20 2 blockers (`FertilityPage`
  158/282, `BodyPoseController` 150/177); tam21 13 blocked files with transparent IL-loss
  ledger (incl. `GuestController` 150/271, `SelfActions` 149/363, `FaceController` 145/185,
  `SRouteMassage` 140/253, `PartCondition` 105/194, etc.); tam23 3 rejected fake-clean
  (`MeasureBody` 4/72, `DanaArmSelector` 4/59, `GuestDebugUI` 5/20).
- **Residual after candidate**: 44 files = 38 error files / 6,349 errors + 6 marker-only
  zero-error files / 36 markers (`Cpp2ILHelpers.cs` 1, `PCManager.cs` 2, `TouchEffectTable.cs`
  8, `TouchPermissionTable.cs` 5, `TouchPoseTable.cs` 17, `TMP_PhoneNumberValidator.cs` 3);
  0 hard markers. Top 15 by errors: CommandExecutor 422, MassageTutorial 402, ArinRequest 385,
  ExpressionResolver 288, BuyFullVersionMenu 269, TooltipPanel 248, SleepCutController 246,
  VoiceReferenceReel 230, LockerGameManager 217, ResultPanel 216, WRMY/Lobby/HStatusPage 212,
  TimeSlotCard 203, ArinMood 184, ProfileArinLook 182, S1Massage 181.
- **Rejected fake-clean (excluded from candidate, archived in evidence/quarantine/files/rejected/)**:
  tam23 `MeasureBody.cs` (`faba7f89...`), `DanaArmSelector.cs` (`dbcc11dd...`),
  `GuestDebugUI.cs` (`0efaeb11...`): 0e/0mk compile only from corrupt lifted IL; main defects
  documented in tam23 blockers + a53 round2 audit (uninitialized locals, cast-NRE,
  tautology guards, always-wrong coverage arm, 0 HYPOTHESIS tags).
- **Unintegrated work notes**: a54/a55 annotation-only variants for the 7 stale-hash tam23 files
  not substituted (owner branch blobs used, compile clean); a49 `fixes/M1Massage.cs`
  (`1d0a855d...`) equivalent to candidate ctor fix; a56 `LobbyLockerDoors.cs` etc. not needed.

## Changes

All under `repo/` on branch `agent-47/help-tam24` (no changes to MDRG, main, board, other
agents' branches, no game binaries/media):

- `taming/wave3/candidate/taming-overrides/` — merged overlay (539 asset files, 4,875,874 B):
  tam12 base 447 files minus 7 replaced + 92 added (24 tam13 + 68 wave-3), overlay_revision 5,
  updated `manifest.json` (sha256/bytes/source per file, summary), `README.md`,
  unchanged `deletions.json` (6 TMP stub shader/.meta paths).
- `taming/wave3/candidate/scripts/taming/apply_taming_overlay.py` — patched tam12 overlay
  runner (support root deletions.json). Workflow `.github/workflows/taming-ios.yml` omitted on
  purpose (MDRG rev4 fix should not be overwritten).
- `taming/wave3/overrides/Assets/Scripts/Assembly-CSharp/` — 73 override mirror (hashes match
  candidate + manifest).
- `taming/wave3/evidence/` — `compile_before.json`, `compile_after.json`, `verification.json`
  (per-file deltas, conservation, reference runs owner71/all73/fixed73/q72/merged_final/
  merged_oss), `manifest.json` (73-file manifest + task totals), `baseline_ranking.json`,
  `blockers.json`, `quarantine.json` + `quarantine/files/` (5 owner originals + 3 rejected
  candidates), `patches/` (5 unified diffs + README), `claims_check.json`, `audit_scan.json`,
  `pushlist.json`, `tam12_comparison.json`, `compile_before.log.gz`, `compile_after.log.gz`,
  `validation.log`, `README.md`.
- `taming/wave3/tools/verify_wave3.py` — deterministic verifier (hash/evidence checks +
  optional full Roslyn recompile + normalization + conservation/regression checks).
- `taming/wave3/README.md`, `reports/helpers/tam24-agent-47.md`.
- Work artifacts kept outside git in `C:\dgps4-a47\work\tam24\` (audit scripts, set trees,
  compile runs).

## Verification

Host Windows RDP `C:\dgps4-a47`; `compile_real.py` sha256
`511469e61e98c1c59e2d1377cae1e7147dbe8ba71ffc3d64b1d504a3aeb0fe7a`; csc
`C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll`; recovered DLL sha256
`7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`; Python 3.12.10.

```text
python taming\wave3\tools\verify_wave3.py --check-only
EVIDENCE CHECK PASS: 73/73 clean targets, 539 overlay entries, 0 markers/0 hard,
+92/-7 changed vs tam12 base (99), conservation true

python taming\wave3\tools\verify_wave3.py --work C:\dgps4-a47\work\tam24\repo_verify_run --out ...\out
EVIDENCE CHECK PASS (same)
RUN: python C:\taming\tools\compile_real.py --src ...\repo_verify_run\after_src --log ...
     --json ... --refs C:\taming\unityrefs\refs2 --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll
BASELINE: {'errors': 12849, 'files_with_errors': 111, 'files_zero_error': 277,
           'files_zero_error_zero_markers': 271, 'markers_total': 23496, 'hard_markers_total': 0}
RECOMPILED: {'errors': 6349, 'files_with_errors': 38, 'files_zero_error': 350,
             'files_zero_error_zero_markers': 344, 'markers_total': 12092, 'hard_markers_total': 0}
RECOMPILE CHECK PASS: {"targets_clean": 73, "delta_errors": -6500, "delta_markers": -11404,
"non_target_error_delta": -47, "non_target_marker_delta": 0, "conservation_ok": true}
```

Additional runs (all via `work/tam24/w3verify.py`, full 388-source trees, normalized keys):
`owner71` 6,612e/40f/348z/342z0/12,607mk delta -6,237/-10,889 conserved 0 reg; `all73` and
`fixed73` 6,349e/38f/350z/344z0/12,092mk delta -6,500/-11,404 conserved 0 reg; `merged_final`
and `merged_oss` same as final; `q72` (without M1Massage) 6,450e/39f/349z/343z0/12,333mk delta
-6,399/-11,163; `tam22_24` 11,010e/87f/301z/295z0/20,084mk delta -1,839/-3,412; `tam22_25` (with
OpeningIntro) 10,898e/86f/302z/296z0/19,847mk delta -1,951/-3,649; `rage_only` 12,689e/110f/
272z/23,218mk delta -160/-278 (collateral PartCondition 118->117); `opening_only` OpeningIntro
112e/237mk -> 0/0. Owner-vs-actual claims: 71/71 counts match, 7 stale sha; audit scan 0
markers / 0 hard / 71-73 HYPOTHESIS files 706 occ. Independent agreement: a43 owner71 numbers,
a49 all73 fixed numbers, a42 tam22 24/24 + OpeningIntro 25/25 numbers all match mine.
Not claimed: Unity Editor import/compile, iOS export, or device run (host Roslyn only).

## Handoff / Next steps

1. **Phone integrator (MDRG push — not main)**:
   - Target branch `tam12/candidate @ 92e9bda107` (currently overlay_revision 4 + Unity
     workflow fix; not fetchable from this RDP). **Do not overwrite `.github/workflows/taming-ios.yml`**;
     keep the rev4 workflow fix and bump `overlay_revision` 4 -> 5.
   - Replace/merge `taming-overrides/` from `taming/wave3/candidate/taming-overrides/` (539
     asset entries, 4,875,874 B, `deletions.json` unchanged). Copy
     `scripts/taming/apply_taming_overlay.py` if not already identical.
   - **99 overlay files change vs tam12 candidate**: 92 added (tam13 24 + wave-3 68) and 7
     modified (`Hstatus2Manager.cs`, `MeasureManager.cs`, `ActionOrderManager.cs`,
     `ArinNextPanel.cs`, `CharacterInteractionMenu.cs`, `PoseChangeTalk.cs`,
     `WRMY/Lobby/LobbyEasterEggs.cs`); exact hashes in `evidence/pushlist.json`.
     Metadata files updated: `taming-overrides/manifest.json` (overlay_revision 5) + `README.md`.
   - Dispatch `.github/workflows/taming-ios.yml` with `export_run_id=52770793666`,
     `overlay_revision=5`; verify Unity compile + iOS export artifacts. The MDRG push must be
     done by the phone integrator (this RDP's git credential has pull-only MDRG access per
     tam12 report).
2. **Owner a41 / integrator branch hygiene**: quarantine the tam22 `M1Massage.cs` override and
   land ctor fix `8e0c1c6db83e...` (or a49's `1d0a855d...`) in tam22; land the 4 verified
   helper fixes (OSS a50 `c671ba3a...`, LLR/ArinStandingLook/BraPeekSlider round3) or accept
   this candidate tree verbatim; add helper-only `RageReaction.cs` + `OpeningIntro.cs`; refresh
   the 7 stale tam23 manifest sha256/bytes entries; record the true baseline zero+0mk = 271 in
   tam24 evidence (not 275).
3. **Reopen / dispatch tam19** (0 overrides, stub report, 6 cluster-E files 1,178e baseline:
   `ResultPanel`, `WRMY/Lobby/HStatusPage`, `WRMY/Lobby/TimeSlotCard`, `ArinMood`,
   `WRMY/Lobby/ProfileArinLook`, `S1Massage`). Dispatch next-wave recovery for tam22's 5
   undelivered files and tam20's `FertilityPage`/`BodyPoseController`; remaining 44 residual
   files listed with clusters in `evidence/blockers.json` (top blockers: CommandExecutor,
   MassageTutorial, ArinRequest, ExpressionResolver, tam18 5 files, tam21 13 files, tam23 3
   rejected fake-clean).
4. **Re-verify any change** with `python taming\wave3\tools\verify_wave3.py --check-only` and
   a full rerun with `--work <dir>` on the `C:\taming` Roslyn harness; require 73/73 clean,
   conservation true, 0 regressions, 0 hard markers.
