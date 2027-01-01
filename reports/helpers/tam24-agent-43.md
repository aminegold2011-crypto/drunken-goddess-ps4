# tam24 — Independent wave-3 override audit, merged candidate and evidence (helper agent-43)

## Summary

Independent audit of all 71 wave-3 Taming overrides on the post-tam13 baseline
(388 sources, 271 Roslyn refs) using the recovered `Assembly-CSharp` IL
(`baseline_wave3` / `ilspy_all`), plus a clean merged candidate tree and
evidence bundle on branch `agent-43/help-tam24` (base main `613896ee`).

- **71/71 wave-3 overrides compile with 0 errors / 0 active markers / 0 hard
  markers in the merged tree.** Target files: tam15 3, tam16 1, tam17 2,
  tam20 6, tam21 2, tam22 24, tam23 33; tam18 and tam19 delivered 0 overrides.
- **Baseline → merged**: 12,849 → **6,612** errors; 111 → 40 error files;
  277 → **348** zero-error files; 271 → **342** true zero-error+0-marker files;
  23,496 → **12,607** markers; 113 → 46 marker files; **0 hard markers** both
  ends. Delta **-6,237 errors / -10,889 markers**.
- **Exact conservation**: target baseline sum 6,182 errors / 10,889 markers;
  non-target delta -55 errors / 0 markers across 7 files; -6,237 == -6,182 +
  -55 and -10,889 == -10,889 + 0. Every task's observed delta matches its
  branch-reported delta (tam15 -1472/-1950, tam16 -403/-717, tam17 -574/-1020,
  tam20 -973/-1702, tam21 -265/-493, tam22 -1839/-3412, tam23 target
  -656/-1595 plus -55 non-target = full -711/-1595).
- **Solo/marginal audit (142 extra compiles)**: 69/71 overrides are
  independently 0e/0mk against baseline; the 2 non-solo-clean overrides are
  documented cross-file pairs inside one task each, and all 71 are 0e/0mk in
  the merged tree with no non-target regression.
- **Deliverables**: `taming/wave3/candidate/` (merged overlay, 542 files;
  537 overlay entries, 4,811,369 B) and `taming/wave3/evidence/` (before/after
  JSON, per-file audit, solo/marginal summary, blockers, push list, candidate
  manifest, tools). `pushlist.json`: **97 files change vs the tam12 candidate
  base** (90 added, 7 modified = tam13 26 + wave-3 71).
- **Verdict: PASS WITH FINDINGS** — no fake-clean or stub override found among
  the 71; findings are 2 documented coupling pairs, 7 stale tam23 manifest
  hashes, the tam13 zero-zero scalar bug (275 vs true 271), and 46 residual
  unresolved files documented for the next wave. No Unity/device build claimed.

## Findings

### 1. Baseline and metric correction

The restored harness (`C:\taming`, from `agent-57` `taming_full.tgz`, 43,244,804 B)
reproduced the calibrated post-tam13 baseline exactly: 388 sources, 271 refs,
12,849 errors, 111 error files, 277 zero-error files, 23,496 markers in 113
files, 0 hard markers. `tam13`'s `compile_real.py` run from a non-neutral cwd
emits relative `per_file_errors` keys while `per_file_markers` keys are
absolute, so its reported `files_zero_error_zero_markers` scalar (275) is
understated; the true baseline count is **271**. Running `compile_real.py`
with a neutral cwd (`C:\taming\runs\_neutral_cwd`) and normalizing/checking
absolute keys gives 271 baseline and **342** merged. `baseline_wave3` tree
sha256 `820c15ca9c9a1d5f729cad5618f1ee1d54ce5706589b16e13c28868102d853ab`;
`compile_real.py` sha256 `511469e61e98c1c59e2d1377cae1e7147dbe8ba71ffc3d64b1d504a3aeb0fe7a`.

### 2. Independent scope and provenance

All 9 wave-3 dependency branches were fetched and every override file was
extracted from its canonical task branch (`taming/<task>/overrides/Assets/Scripts/Assembly-CSharp/...`),
not from owner claims. All **71/71 extracted files are byte-identical to the
committed branch blobs**. They were compiled as delivered; line endings/newlines
were unchanged. The audit driver `audit_compile.py` compiles with the
unmodified tam13 `compile_real.py` in a neutral cwd, normalizes per-file keys,
verifies key membership against the 388 source list, and scans hard markers
(`/*Error`, `Error near IL_`, `Stack underflow`, `void x =`) separately.

### 3. Per-task results (merged tree)

| task | overrides | lines | HYPOTHESIS occurrences | target baseline e/mk | target after | target delta | branch claim |
|---|---:|---:|---:|---:|---:|---:|---|
| tam15 | 3 | 4,858 | 42 | 1,472 / 1,950 | 0 / 0 | -1,472 / -1,950 | matches |
| tam16 | 1 | 1,455 | 33 | 403 / 717 | 0 / 0 | -403 / -717 | matches |
| tam17 | 2 | 3,620 | 50 | 574 / 1,020 | 0 / 0 | -574 / -1,020 | matches |
| tam20 | 6 | 3,222 | 80 | 973 / 1,702 | 0 / 0 | -973 / -1,702 | matches |
| tam21 | 2 | 1,333 | 30 | 265 / 493 | 0 / 0 | -265 / -493 | matches |
| tam22 | 24 | 10,274 | 199 | 1,839 / 3,412 | 0 / 0 | -1,839 / -3,412 | matches |
| tam23 | 33 | 12,900 | 218 | 656 / 1,595 | 0 / 0 | -656 / -1,595 (+ -55e non-target) | full -711 / -1,595 matches |
| **total** | **71** | **37,662** | **652** | **6,182 / 10,889** | **0 / 0** | **-6,182 / -10,889 (+ -55e)** | **all match** |

### 4. Cross-file coupling (solo/marginal audit)

69/71 overrides compile 0e/0mk when soloed onto baseline. The two exceptions
are explicitly documented by their owners and both members are included:

- **tam22 pair**: `Lobby/DateSkip/DateSkipController.cs` solo = **9 CS0122
  errors** because it calls `DateSkipSidePanel.style`, `CreateRect`,
  `BuildMemo`, `BuildStatus`, `BuildButtons`, `HandleLanguageChanged`,
  `skipButton`, `saveButton`, `workButton`, which the tam22
  `DateSkipSidePanel.cs` override widens to internal. The tam22 report/evidence
  (`owner_dateskip_pair_a51.json`) verifies them as a pair. SidePanel solo is
  0e/0mk; reverting SidePanel from merged gives the controller 9 errors;
  reverting the controller gives 96 errors (SidePanel alone removes 9 from 105).
- **tam23 pair**: `SaveLoadPanel.cs` solo = **2 CS0122 errors**
  (`SaveSlot.selected`, `SaveSlot.UpdateLook()`), resolved by tam23
  `SaveSlot.cs` widening those members private → internal (documented in tam23
  report with HYPOTHESIS comments). SaveSlot solo is 0e/0mk; reverting SaveSlot
  from merged gives SaveLoadPanel 2 errors; reverting SaveLoadPanel gives
  SaveSlot 21 errors (baseline 24, SaveLoadPanel removes 3).

Other solo/marginal coupling is beneficial and non-regressing: 8 overrides
(tam22 DateSkipSidePanel and 7 tam23 files: BubbleLine, ButtonHoverScale,
ArinFaceScript, MassageGaugeUI, PainFlash, SaveLoadPanel, SaveSlot) resolve
accessibility errors in 7 **non-target** baseline files (-55 errors, 0 marker
change total); in the merged tree those 7 files are the only non-target changes
(ArinRequest -2, FaceController -2, ArinLobbyFlow -10, MassageTutorial -18,
PartCondition -12, RageReaction -9, SleepCutController -2). No non-target file
regressed; no hard markers appeared in any solo/marginal tree.

### 5. Semantic / fake-clean audit

`semantic_audit.py` scanned all 71 overrides against baseline and ILSpy:
69/71 contain `HYPOTHESIS` labels (652 occurrences total); the 2 without
(`LockerMiniGame/LockerEntryDoor.cs`, `SaveLoadPanel.cs`) are exact/visibility
recoveries with no inferred logic. All raw suspicious tokens were triaged as
benign compiler/IL-lift artifacts, not stubs:

- `NotSupportedException` (54 occurrences across 13 files): standard C#
  compiler-generated `Reset()` of `yield` iterators; ILSpy shows the same throw.
- `NullReferenceException` throws in `DemoShowcase`/`OpeningStageScript` etc.:
  Cpp2IL lifted null-check paths preserved from the decompiled body, not
  placeholder returns.
- `placeholder`/`stub`/`unimplemented` (49 tokens in comments/UI/dialogue
  strings, e.g. `"ui.placeholder"` / `Text placeholder` fields): no stub method
  bodies.
- Missing nested compiler classes in source (`_003C...` iterator/closure
  classes) are generated by csc at compile time; override source writes the
  corresponding `IEnumerator`/lambdas (e.g. tam15 ChangingRoomManager FadeInText,
  tam23 FadeInOut FadeIn/FadeOutAndLoad) and compiles 0e.
- Empty-looking constructors in `MapManager`, `FacePartTransitions`,
  `PlaybackSpeedButton`, `MeasureDatabasePage` use inline field initializers
  equivalent to ILSpy's constructor stores; `DialogueManager`'s
  `SpeakerChanged/PauseMarkReached/LineTyped` are field-like events (declared
  at lines 115–119) implementing the ILSpy events.

Spot-checks against original IL/ILSpy confirmed semantic equivalence of the
main wrapper deviations:

- `ActionOrderManager.cs` (tam23): calls `ArinRequest.Instance.NagBeforeCombo()`
  which ILSpy `ArinRequest.NagBeforeCombo()` (L4432) implements as
  `new _003CNagBeforeCombo_003Ed__103(0){_003C_003E4__this=this}`, identical to
  the inline state-machine construction ILSpy shows in `ActionOrderManager`
  L616-622 with `Instance__BackingField`; `OnComboFinished()` =
  `if (WillJudge()) Judge()`; `OnActionPlayed(part, rejected)` matches ILSpy
  entry counting.
- `CharacterInteractionMenu.cs` (tam23): `OnChat_Arin()` calls
  `dialogueTrigger.Chat_Arin()` whose ILSpy body is the same switch as CIM's
  inlined IL; `OnApproach_Dana()` tail calls
  `dialogueTrigger.Approach_Dana_ArinWaiting()` which nulls
  `OnDialogueLineStart`/`OnDialogueEnd` and shows
  `"Approach/Dana/arin_waiting"` exactly as ILSpy inlines; `FadeOutAndLoadScene`
  matches ILSpy `FadeInOut.FadeOutAndLoadScene` (`!isLoading` guard, set flag,
  `StopAllCoroutines`, `StartCoroutine(FadeOutAndLoad(sceneName))`).
- `PoseChangeTalk.cs` (tam23): uses `RageReaction.ClearLines()` (clears
  playerText+arinText), `ShowArinText(line)` (= `ShowLineText(arinText,line)`),
  `EndTalk()` (= `Finish(unlockUI:true)`); all match ILSpy.
- `LobbyEasterEggs.cs` (tam23): uses `DialogueManager.IsOpen`, which ILSpy
  defines as `=> isDialogue`.

Residual dependency note: tam23 `CharacterInteractionMenu` compiles against
the baseline raw `DialogueTrigger.cs` public wrappers (file still has 118
errors, not overridden in wave 3); if a future `DialogueTrigger` override
changes those wrappers, CIM behavior follows. ILSpy currently shows the same
logic in both places.

### 6. Hash and manifest audit

71/71 branch blobs match the audited files; 64/71 manifest/report sha256 claims
match those blobs. **7 tam23 `evidence/manifest.json` sha256/bytes entries are
stale** relative to the committed tam23 override files (owner post-manifest
edits; manifest bytes are larger than actual blobs):

- `BubbleLine.cs` (actual sha256 `95d6b52adabc8bc8a795826dfd53085a3302dfca7095f549953a307a1005c800`)
- `CharacterInteractionMenu.cs` (`7dc56cf989f80eb6d837ddb5661ca47c40ab6f5dd84b009d5c9bf8806ce5a48c`)
- `CustomerManager.cs` (`0fed63a66b28c00fac036be695c0ded02a53db60ffccadbd44b13d865e3d2397`)
- `FaceZoom.cs` (`ff51d7ca0d85884f03d56fb173ab82f8ca55a9b1d6644b0cf417c8d2fa905ade`)
- `MassageRejection.cs` (`50f71458a898e56a385f976f6ccf84c0939ec27ff6b094432fb954cdad791b07`)
- `Reception/Controllers/DanaAssShakeVisual.cs` (`d268c282c4d5c5c8f2c961e81e9d006c2916b7ceb9114c9eece1c9d830717e1e`)
- `SaveSlot.cs` (`55d033bf5bc40304c526406c9bb7ad075e1e5ec9228161d2218fc7a3f957909f`)

The committed branch blobs are authoritative, were independently compiled
0e/0mk here, and all 71 actual hashes are recorded in
`taming/wave3/evidence/override_audit.json` and `candidate_manifest.json`.
Integrator should use the wave3 hashes or ask owner a56 to regenerate the
tam23 manifest.

### 7. Merged candidate composition and push list

`taming/wave3/candidate/` was built deterministically: copy
`agent-38/tam12` `taming/tam12/candidate @ 83a54ad0` (overlay revision 3,
export run 52770793666, 447 manifest entries, 3,778,058 B), overlay tam13's 26
overrides, overlay the 71 wave3 overrides. Validation: the 272 prior-overlay
`.cs` files are byte-identical to `baseline_wave3`; the 71 differing overlay
`.cs` files are exactly the 71 wave3 targets and byte-match their branch blobs.
Final overlay: **537 entries, 4,811,369 B** (95 add / 442 replace) plus the
original 6 TMP shader deletions; updated `taming-overrides/README.md` and
`manifest.json` (`overlay_revision: 5`). Candidate tree: 542 files.

Diff vs the tam12 candidate base: **97 files** — 90 added, 7 modified. Modified
files: 5 wave3 overrides replacing existing tam12/wave-2 files
(`ActionOrderManager.cs`, `ArinNextPanel.cs`, `CharacterInteractionMenu.cs`,
`PoseChangeTalk.cs`, `WRMY/Lobby/LobbyEasterEggs.cs`) and 2 tam13 overrides
(`Hstatus2Manager.cs`, `MeasureManager.cs`). By source task: tam13 26,
tam15 3, tam16 1, tam17 2, tam20 6, tam21 2, tam22 24, tam23 33. Exact list in
`taming/wave3/evidence/pushlist.json`. Note: the MDRG repo branch
`tam12/candidate @ 92e9bda107` is not in this repository; the diff is computed
against `agent-38/tam12` candidate HEAD 83a54ad0 (the tam12 report says the
MDRG branch contains the same merged candidate plus the Unity workflow fix), so
the integrator should re-verify the 97 paths against the MDRG branch before
pushing.

### 8. Residual blockers (not wave-3 regressions)

46 files remain unresolved in the merged tree: **40 error files (6,612
errors)** and **6 zero-error marker-only files (36 markers: TouchPoseTable 17,
TouchEffectTable 8, TouchPermissionTable 5, TMP_PhoneNumberValidator 3,
PCManager 2, Cpp2ILHelpers 1)**. Top remaining error files: CommandExecutor
422e/1476mk, ArinRequest 385e/873mk, MassageTutorial 402e/639mk,
ExpressionResolver 288e/543mk, LockerGameManager 217e/536mk, TooltipPanel
248e/440mk, BuyFullVersionMenu 269e/395mk, SleepCutController 246e/391mk,
HStatusPage 212e/412mk, ResultPanel 216e/338mk. Full list in
`taming/wave3/evidence/blockers.json`.

- tam18: 0 overrides; all 5 targets documented IL-loss blockers.
- tam19: 0 overrides delivered; all 6 targets remain in the error list.
- tam23: 3 candidates rejected as fake-clean and excluded —
  `WRMY/Lobby/MeasureBody.cs` (4e/72mk), `Reception/Controllers/DanaArmSelector.cs`
  (4e/59mk), `Reception/Utils/GuestDebugUI.cs` (5e/20mk); baseline counts
  unchanged and blockers recorded.
- tam16/tam20/tam21/tam22 partial blockers remain as documented in their own
  task evidence.

## Changes

- Added `taming/wave3/candidate/` — merged overlay tree (542 files):
  tam12 candidate base + tam13 26 overrides + 71 wave-3 overrides; updated
  `taming-overrides/README.md` and `taming-overrides/manifest.json`
  (overlay_revision 5, 537 entries, 4,811,369 B); retained
  `scripts/taming/apply_taming_overlay.py`, workflow and `deletions.json`.
- Added `taming/wave3/evidence/`: `compile_before.json`, `compile_after.json`,
  `verification.json`, `override_audit.json`, `solo_marginal_summary.json`,
  `blockers.json`, `pushlist.json`, `candidate_manifest.json`,
  `semantic_audit.json`, `audit_compile.log`, `tools/audit_compile.py`,
  `tools/semantic_audit.py`, `README.md`.
- Added `taming/wave3/README.md`.
- Added `reports/helpers/tam24-agent-43.md` (this report).
- No changes to `main`, board files, other agents' branches/files, or MDRG.

## Verification

Exact commands/data (all run locally on `C:\dgps4-a43\repo` and `C:\taming`,
branch `agent-43/help-tam24`):

- Harness restored from `agent-57` `C:\taming\taming_full.tgz` (43,244,804 B);
  verified 388 baseline `.cs`, 388 raw388, 271 refs, 388 ILSpy files.
- Baseline compile via neutral-cwd `compile_real.py` (sha256 `511469e6...`):
  388 sources / 271 refs / 12,849 errors / 111 error files / 277 zero-error /
  **271** true zero-error+0-marker / 23,496 markers / 113 marker files /
  0 hard markers. All 9 task branches fetched; 71 override files extracted;
  0 duplicate paths; all 71 byte-identical to branch blobs.
- Merged compile: 388 sources / 271 refs / **6,612 errors** / 40 error files /
  348 zero-error / **342** true zero-error+0-marker / **12,607 markers** /
  46 marker files / **0 hard markers**; every one of 71 targets present in
  `per_file_errors`/`per_file_markers` with 0.
- Solo compile (71 trees): 69/71 targets 0e/0mk; 2 coupled targets as above
  (9e and 2e, 0 markers); 0 hard markers in all 71 solo trees; solo
  conservation held for all 71 (target delta + non-target delta = tree delta).
- Marginal compile (71 trees: merged minus one override reverted to baseline):
  68/71 targets restored exactly to baseline; 3 expected pair deviations
  (DateSkipController 96 vs 105, SaveLoadPanel 28 vs 30, SaveSlot 21 vs 24);
  9 non-target coupling entries all explained by documented pairs or the 7
  beneficial accessibility files; 0 hard markers in all marginal trees.
- Global conservation: errors -6,237 = -(6,182 target) + (-55 non-target);
  markers -10,889 = -(10,889 target) + 0. Per-task claims all match (see table).
- Hash/claim audit: 71/71 branch blobs match; 64/71 claims match; 7 stale
  tam23 manifest entries listed above.
- Semantic scan: 71 files, 69 with HYPOTHESIS (652 occurrences), 2 zero
  (LockerEntryDoor, SaveLoadPanel); all suspicious tokens triaged benign;
  wrapper spot-checks against ILSpy recorded in `verification.json`.
- Evidence JSON parsed and cross-checked: `candidate_manifest.json` 542 files;
  overlay manifest 537 entries / 4,811,369 B (add 95 / replace 442);
  `pushlist.json` 97 (added 90 / modified 7); `override_audit.json` 71 rows;
  `blockers.json` 46 remaining rows (40 error + 6 marker-only).
- Not done / not claimed: no Unity iOS build, no device/runtime test, and no
  direct fetch of the MDRG repository branch `tam12/candidate @ 92e9bda107`
  (push list computed against this repo's `agent-38/tam12` candidate tree).

## Handoff / Next steps

1. **Owner a41 / integrator**: integrate `taming/wave3/candidate/taming-overrides/`
   (or cherry-pick the branch files) into the wave-3 deliverable; use
   `taming/wave3/evidence/pushlist.json` as the exact 97-file push list vs the
   tam12 candidate (90 add, 7 modify). Re-verify against MDRG `tam12/candidate`
   @ 92e9bda107 before pushing; do not push MDRG main from this helper branch.
2. **Fix tam23 evidence manifest**: 7 sha256/bytes entries are stale vs the
   committed branch blobs; either regenerate the tam23 manifest or instruct
   the integrator to use `taming/wave3/evidence/override_audit.json` /
   `candidate_manifest.json` hashes (the stale entries are listed in
   `verification.json`).
3. **Update task-level metric wording**: baseline true
   zero-error+0-marker is 271 (not 275); merged true count is 342. Keep
   neutral-cwd execution or normalize per-file keys in any tam24 verification
   rerun.
4. **Next wave dispatch**: 46 unresolved files remain (40 error files /
   6,612 errors + 6 marker-only files / 36 markers). Prioritize the top error
   files listed in `blockers.json`; tam18's 5 blockers, tam19's 6 targets, and
   tam23's 3 rejected fake-clean candidates (MeasureBody, DanaArmSelector,
   GuestDebugUI) need native IL/jump-table recovery rather than reconstruction
   guesses. Keep the documented tam22 DateSkip pair and tam23 SaveLoad pair
   together in any future overlay.
5. **Outstanding verification**: host Roslyn compile is clean for all 71
   targets and the merged tree; Unity iOS compile and device/emulator
   validation of the merged candidate remain for the pipeline/console stage.
