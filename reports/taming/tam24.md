# tam24 — Taming wave-3 independent verification + merged candidate bundle (overlay rev 5)

Owner: agent-41 (`agent-41/tam24`, base main `613896ee`). Date: 2027-01-01.
Bundle: `taming/wave3/candidate/` (545 files, 5,090,445 B), `taming/wave3/evidence/`,
`taming/wave3/tools/`. Host Roslyn harness only (no Unity/device build claimed).

## Summary

Independently rebuilt the clean post-tam13 baseline (`raw388` + 4 parse fixtures +
tam12 253 Assembly-CSharp overrides + tam13 26 = 710 files, 0 diffs vs canonical
branches), recompiled every wave-3 candidate with the calibrated tam13 Roslyn
harness (Roslyn csc 10.0.405, 388 sources, 271 refs), audited all hashes,
HYPOTHESIS labels, blobs and blocker claims, and built ONE merged candidate
overlay + evidence bundle for the phone integrator.

- **Canonical merged wave-3 set: 74 full-file overrides** — 71 owner-branch
  overrides + 3 helper-only canonical overrides (`RageReaction.cs`,
  `WRMY/Opening/OpeningIntro.cs`, `OptionButtons.cs`) + **5 post-owner fidelity
  fixes** (M1Massage ctor initializers; LockerLobbyReturn + ArinStandingLook +
  BraPeekSlider round-3; OpeningStageScript 5 raw-IL defects).
- **Baseline → merged (388 sources):** 12,849 → **6,256** errors (−6,593),
  111 → **37** files with errors, 277 → **351** zero-error files, 271 → **345**
  true zero-error+0-marker files, 23,496 → **11,917** active markers (−11,579),
  **0 hard markers**. Exact conservation: target −6,546 e / −11,579 mk,
  non-target cascade −47 e / 0 mk. **0 regressions**, only the 74 target files
  changed, **74/74 targets clean** (0 e / 0 mk / 0 hard, 0 active markers).
- **43 unresolved files remain**: 37 error files (6,256 errors) + 6 marker-only
  zero-error files (36 markers). All documented in `evidence/blockers.json` and
  `evidence/error_ranking.json`.
- **Verdict: PASS WITH FINDINGS.** No fake-clean or stub override was accepted.
  Three tam23 fake-clean candidates were rejected/quarantined; tam19's delivery
  was found invalid (0 overrides, stub report); tam18's 0-override blocker
  delivery verified truthful; tam22 owner delivered 24/30 and two late helper
  files (`OpeningIntro.cs`, `OptionButtons.cs`) were integrated (26/30 verified).

## Findings

### 1. Baseline and tam13 metric correction
Fresh normalized baseline: **12,849 errors / 111 files with errors / 277
zero-error / 271 true zero-error+0-marker / 23,496 active markers / 0 hard
markers**. tam13's scalar `275` zero-error+0-marker is a key-prefix artifact;
the true intersection is 271 = 277 zero-error minus 6 marker-only files
(`Cpp2ILInjected/Cpp2ILHelpers.cs` 1, `PCManager.cs` 2,
`Reception/Data/TouchEffectTable.cs` 8, `TouchPermissionTable.cs` 5,
`TouchPoseTable.cs` 17, `TMPro/TMP_PhoneNumberValidator.cs` 3 = 36 markers).
After wave-3 the true metric is **345** (351 − the same 6). Independently
confirmed by a42/a43/a46/a48/a49.

### 2. Canonical wave-3 set — 74 overrides, 0 active markers
| task | files | Δerrors | Δmarkers | HYPOTHESIS lines | notes |
|---|---:|---:|---:|---:|---|
| tam15 | 3 | −1,472 | −1,950 | 42 | owner `agent-49/tam15` |
| tam16 | 1 | −403 | −717 | 33 | owner `agent-52/tam16` |
| tam17 | 2 | −574 | −1,020 | 57 | includes a50 OpeningStageScript fix |
| tam20 | 7 | −1,132 | −1,980 | 94 | 6 owner + helper RageReaction.cs |
| tam21 | 2 | −265 | −493 | 30 | owner `agent-60/tam21` |
| tam22 | 26 | −2,044 | −3,824 | 232 | 24 owner + OpeningIntro + OptionButtons; M1Massage fixed |
| tam23 | 33 | −656 | −1,595 | 227 | 3 round-3 fixes applied |
| **total** | **74** | **−6,546** | **−11,579** | **715** | 74/74 clean in merged tree |

Per-file before/after/sha256/bytes/provenance/HYPOTHESIS counts are in
`evidence/override_audit.json` and `evidence/verification.json`.

### 3. Post-owner fidelity fixes (5)
All verified against raw388/ILSpy and single-file + merged clean (0 e / 0 mk /
0 hard, 0 regressions):
- **`M1Massage.cs`** (`agent-49/help-tam24 @ 3e88496d`, sha256
  `1d0a855d9268…`, 17,552 B; replaces owner `31a0a173…` 101e/241mk): owner
  dropped `.ctor` field initializers (raw388 lines 1947-1953: `actions = new
  List<M1Action>()`, `undressPushed = new bool[2]`), leaving readonly fields
  null → runtime NullReferenceException in `LoadTable()`/`Begin()`. a42/a49/a46
  independently found it. a49's report hash `629edad9…` is the CRLF variant;
  committed LF blob `1d0a855d…` is canonical. a42's explicit-ctor alternative is
  equally valid.
- **`LockerMiniGame/LockerLobbyReturn.cs`** (`agent-46/help-tam23` round3,
  `6bb49e99…`, 18,049 B; replaces owner `e4cdf3ea…`): round-3 captures
  `LockerFlow.Pending` before clearing to None and saves `fadeDuration`/
  `moveDuration` before zeroing (owner re-read cleared/zeroed values; raw388 IL
  RVA 0x1388fc / 0x139150 / 0x139378). a46 report hash `68815e1b…` is a CRLF
  variant.
- **`LockerMiniGame/ArinStandingLook.cs`** (`agent-46/help-tam23` round3,
  `8a0e78f3…`, 7,444 B; replaces owner `24ce689d…`): `Child()` direct
  `base.transform` deref guard alignment (RVA 0x135064) + ref Image cache store.
- **`BraPeekSlider.cs`** (`agent-46/help-tam23` round3, `11c08c65…`, 15,522 B;
  replaces owner `e0817644…`): annotation/HYPOTHESIS comments only (logic
  identical).
- **`WRMY/Lobby/OpeningStageScript.cs`** (`agent-50/help-tam17 @ a8ded440`,
  sha256 `c671ba3a…`, 78,859 B; replaces owner `930a4bfd…` 76,762 B): owner
  compiled clean but had 5 raw-IL-confirmed defects — `Switch` bool boxing made
  Sway always run (RVA 0x1629d8, confirmed directly by tam24: IL computes
  `ldarg sway; ldarg on; and; ldc.i4 0; ceq; brtrue ret`, no boxing); Jolt and
  Whoosh Nudge got default/zeroed transforms instead of stored basePos (RVA
  0x227800 / 0x228ca8; offset math remains HYPOTHESIS); `ApplyEffect` warning
  printed an empty line (RVA 0x164918); `ShakesOnEntry` returned true when
  `IndexOf == -1` (RVA 0x165608, confirmed by tam24 IL). Independently confirmed
  by a55/help-tam17 (`e5b2a27e`) and a46/help-tam24; compile metrics unchanged
  (0e/0mk, delta conserved).

### 4. Helper-only canonical overrides (3)
- **`RageReaction.cs`** (`agent-42/help-tam20 @ 825f78e8`, sha `83b9d677…`,
  26,195 B, 14 HYP lines): absent from owner tam20 `24e86cee`; target
  159e/278mk → 0/0, only non-target cascade PartCondition 118→117. 43/43 outer
  methods, 38 fields, 14 properties preserved; Play state machine jump table is
  IL-lost → natural-yield HYPOTHESIS reconstruction. Included, flagged
  high-hypothesis.
- **`WRMY/Opening/OpeningIntro.cs`** (`agent-55/help-tam22 @ acbc15d7`, sha
  `a20e28e4…`, 31,863 B, 23 HYP lines): absent from owner tam22 `f2b69142`;
  112e/237mk → 0/0, 0 cascade; verified by a55/a42/a49/a46.
- **`OptionButtons.cs`** (`agent-53/help-tam22 @ e1f74b7a`, sha `f2b2c0db…`,
  29,438 B, 1,070 lines, 10 HYP lines): delivered 19:48Z after owner tam22
  froze; 93e/175mk → 0/0; solo compile 12,756e/110f/23,321mk, 0 regressions;
  restores all 20 ctor assignments (`faceOutOffset=(-700,0)`,
  `bodyOutOffset=(-1300,0)`, etc.) plus all scalar defaults. Verified solo by
  tam24 and independently by a46.

### 5. Rejected / quarantined candidates (not in candidate)
tam23 helper round-1 candidates compile 0e/0mk **only** because Cpp2IL-lifted IL
was corrupted; rejected as fake-clean and left as blockers:
- `WRMY/Lobby/MeasureBody.cs` (baseline 4e/72mk; artifact `faba7f89…`, 0 HYP;
  corrupt NRE getter, uninitialized Cap local).
- `Reception/Controllers/DanaArmSelector.cs` (4e/59mk; `dbcc11dd…`; 6 lost
  `6442450944L` switch placeholders, 20 `(nint)0 == 0` guards, 11 synthetic
  NREs, 0 HYP).
- `Reception/Utils/GuestDebugUI.cs` (5e/20mk; 2 NRE + 7 `= default;`).
a46 recompiled all three confirming fake-clean 12,836e/108f/280/274/23,345mk;
a54/a56 independently agreed. All excluded from the candidate.

### 6. Delivery and blocker truthfulness findings
- **tam19 invalid delivery:** 0 overrides on `agent-47/tam19 @ e7681a66`, no
  `blockers.json`, 19-line / 879-char stub report with "(pending …)" sections,
  no helper branches, yet board marked done ("auto: validated idle delivery").
  All 6 cluster-E files remain untouched at baseline: `ResultPanel.cs`
  216e/338mk, `WRMY/Lobby/HStatusPage.cs` 212e/412mk,
  `WRMY/Lobby/TimeSlotCard.cs` 203e/311mk, `ArinMood.cs` 184e/361mk,
  `WRMY/Lobby/ProfileArinLook.cs` 182e/302mk, `S1Massage.cs` 181e/202mk
  (total 1,178e/1,926mk). Must be reopened.
- **tam18 truthful blocked:** 0 overrides, `evidence/blockers.json` documents 5
  cluster-D files with verified counts: `WRMY/Legal/BuyFullVersionMenu.cs`
  269e/395mk, `SleepCutController.cs` 248e/391mk, `TooltipPanel.cs` 248e/440mk,
  `VoiceReferenceReel.cs` 230e/310mk, `LockerMiniGame/LockerGameManager.cs`
  217e/536mk (216 hard IL-loss notes). Manifest hashes are stale by CRLF/LF
  conversion only (a42).
- **tam22 owner shortfall:** owner `f2b69142` froze at 24 overrides and board
  done at 19:17Z was premature. With late `OpeningIntro.cs` + `OptionButtons.cs`,
  26/30 are verified here. 4 remain: `SMMassage.cs` 109e/174mk, `UIManager.cs`
  103e/169mk, `LockerMiniGame/ArinLobbyFlow.cs` 74e/146mk (baseline 84e/146mk,
  −10 cascade), `Reception/Controllers/PlayerActionSequencer.cs` 59e/209mk.
- **tam20 residual:** 6 owner + RageReaction = 7 merged;
  `BodyPoseController.cs` 150e/177mk and `WRMY/Lobby/FertilityPage.cs`
  158e/282mk remain (PartCondition listed under tam21). a47 `FaceController.cs`
  is a visibility-only companion for a future tam21 delivery, not merged now.
- **tam16 residual:** `CommandExecutor.cs` 422e/1,476mk and
  `MassageTutorial.cs` 402e/639mk (after −18 cascade) remain blocked.
- **tam21 residual:** 2/15 delivered (SensitivityPage, MeasureDatabasePage);
  13 remain blocked, including `GuestController.cs` 150e/271mk,
  `SelfActions.cs` 149e/363mk, `FaceController.cs` 145e/185mk,
  `PartCondition.cs` 105e/194mk (after −13 cascade), `SRouteMassage.cs`
  140e/253mk, etc.
- **Unassigned residuals:** `ArinRequest.cs` 385e/873mk (baseline 387, −2
  cascade) and `Reception/Controllers/ExpressionResolver.cs` 288e/543mk.
- **Stale manifest hashes:** tam23 owner `evidence/manifest.json` and
  `final_overrides_verify.json` have 7 stale sha256/byte entries vs committed
  blobs (`BubbleLine`, `CharacterInteractionMenu`, `CustomerManager`, `FaceZoom`,
  `MassageRejection`, `Reception/Controllers/DanaAssShakeVisual`, `SaveSlot`).
  Owner blobs are authoritative and compile clean. tam18 manifest hashes differ
  by CRLF/LF only. Canonical hashes here are computed from committed git blobs.
- **Coupling pairs:** `Lobby/DateSkip/DateSkipController.cs` solo has 9 CS0122
  and needs its documented `DateSkipSidePanel.cs` partner; `SaveLoadPanel.cs`
  solo has 2 CS0122 (CS0272) and needs owner `SaveSlot.cs`'s `internal`
  widening. Pair compiles both clean: DateSkip pair tree 12,642e/23,127mk, 0
  regressions; SaveLoad pair tree 12,795e/23,413mk, 0 regressions. Note a55's
  `SaveSlot.cs` is the older `private` variant and must NOT replace owner
  `SaveSlot.cs`.
- **Semantic red-flag triage:** final 74 overrides contain 0 active markers
  (`//IL_`, `NoteDecompilerIssue`, `Method not found @`), 0 hard markers, 715
  HYPOTHESIS label lines; only `LockerMiniGame/LockerEntryDoor.cs` and
  `SaveLoadPanel.cs` have 0 HYPOTHESIS lines and are exact-logic/visibility
  recoveries independently confirmed by a43's semantic audit. `NotSupportedException`
  occurrences are iterator Reset/Dispose; "placeholder/stub" strings are UI text
  or comments; `IsNotImplemented`-style drafts were not included.

## Changes

Committed on `agent-41/tam24` (text/source/derived evidence only; no original
binaries or media; no board/session files touched):

- `taming/wave3/candidate/` — merged candidate: `taming-overrides/` (540 payload
  files, 4,905,146 B = 95 add + 445 replace + 6 deletions; tam12 rev-3 base +
  tam13 26 + 74 wave-3 overrides, root `manifest.json` overlay_revision 5 /
  schema `taming-override-manifest/1`, `README.md`, `deletions.json`),
  `scripts/taming/apply_taming_overlay.py` (sha256
  `8a82c17e327e…`, identical to tam12 candidate),
  `.github/workflows/taming-ios.yml` (sha256 `1afae8137035…`, identical tam12
  layout reference; MDRG already carries tam14's newer workflow).
- `taming/wave3/evidence/` — `compile_before.json` (normalized baseline),
  `compile_after.json` (normalized merged), `verification.json` (full before/
  after, delta conservation, 74 per-override rows, non-target improvements/
  regressions, 5 fixed single-file checks, remaining list), `override_audit.json`
  (74-row table), `manifest` (`../candidate/taming-overrides/manifest.json`,
  sha256 `30819730…`), `candidate_manifest.json` (all 545 candidate file
  hashes), `baseline_ranking.json`, `error_ranking.json`, `blockers.json`,
  `pushlist.json`, `validation.log`, `README.md`, `pair_checks.json`,
  `optionbuttons_solo_check.json`, `candidate_apply_test.json`,
  `single_file_results_owner_versions.json`,
  `redflag_scan_owner_versions.json`, `baseline_rebuild_proof.json`,
  `wave3_owner_inventory.json`.
- `taming/wave3/tools/` — tam13 calibrated `compile_real.py`
  (`511469e61e98…`), `verify_compile.py`, `build_manifest.py`, plus tam24
  reproducible drivers `build_candidate.py`, `tam24_build_final.py`,
  `tam24_run_final_verify.py`, `tam24_build_evidence.py`,
  `tam24_verify_candidate.py`, `tam24_solo_optionbuttons.py`,
  `tam24_redflag_scan.py`.
- `reports/taming/tam24.md` — this report.

## Verification

Commands (RDP `C:\dgps4-a41`, harness `C:\taming`, clone
`C:\dgps4-a41\repo`; full logs in `evidence/validation.log`):

- Harness restored from `agent-53:C:/taming/taming_full.tgz`; baseline
  `C:\taming\baseline_wave3` rebuilt from raw388 + 4 parse fixtures + tam12 253
  + tam13 26 = 710 files; byte-diff vs canonical branches = 0
  (`evidence/baseline_rebuild_proof.json`).
- `python C:\taming\tools\compile_real.py --src C:\taming\baseline_wave3 --log … --json …`
  → rc=1, sources=388, refs=271, **errors=12849, files_with_errors=111,
  files_zero_error=277, true zero_error+0markers=271, markers=23496, hard=0**.
- Single-file compiles over baseline (73 owner/helper collected candidates):
  71/73 clean solo; `DateSkipController` 9e CS0122 and `SaveLoadPanel` 2e CS0122
  are the two documented pairs (both pair-clean). Helper-only `OptionButtons.cs`
  solo: 93e/175mk → 0e/0mk, tree 12,756e/110f/23,321mk, 0 regressions. Five
  post-owner fixed files solo: `BraPeekSlider` 16e/57mk→0, `ArinStandingLook`
  12e/32mk→0, `LockerLobbyReturn` 10e/37mk→0, `M1Massage` 101e/241mk→0,
  `OpeningStageScript` 302e/627mk→0 — all 0 hard, 0 non-target regressions.
- `python work\tam24\run_final_verify.py` → merged tree compile of all 74
  canonical overrides over baseline_wave3:
  - BEFORE: 12,849 e / 111 f / 277 zero / 271 true zz / 23,496 mk / 0 hard
  - AFTER: **6,256 e / 37 f / 351 zero / 345 true zz / 11,917 mk / 0 hard**
  - DELTA: **−6,593 e / −74 f / +74 zero / +74 true zz / −11,579 mk / 0 hard**
  - Conservation: target error delta −6,546, non-target error improvement 47
    (ArinRequest 387→385, FaceController 147→145, ArinLobbyFlow 84→74,
    MassageTutorial 420→402, PartCondition 118→105, SleepCutController
    248→246), `error_delta_conserved=true`; target marker −11,579, non-target 0,
    `marker_delta_conserved=true`; zero regressions (errors/markers/hard);
    exactly 74 files differ from baseline_wave3 and they are exactly the 74
    targets; 74/74 targets clean; `all_checks_pass=true`.
  - Pair checks: DateSkipController+DateSkipSidePanel clean (tree 12,642e/
    23,127mk, 0 reg); SaveLoadPanel+SaveSlot clean (tree 12,795e/23,413mk,
    0 reg).
- Candidate apply test `python taming/wave3/candidate/scripts/taming/apply_taming_overlay.py taming-overrides <empty UnityProject> --manifest …`
  → rc=0, `overlay OK: files=540 bytes=4905146 deletions=0 already_missing=6`;
  346 Assembly-CSharp .cs files applied; 0 hash mismatches vs overlay; applying
  candidate over baseline_wave3 reproduces the verified merged tree with
  **0 .cs diffs** (`evidence/candidate_apply_test.json`).
- Independent helper cross-checks all reproduce these numbers: a43/a48 all-71 =
  12,849→6,612 e / 12,607 mk, 71/71 clean, conservation exact; a49 all-73 =
  6,349 e / 12,092 mk; a42 25 tam22 = 10,898 e / 19,847 mk; a46 recommended
  74 = **6,256 e / 37 f / 351 / 345 / 11,917 mk / 0, 74/74 clean**, exact match
  to this owner result; all confirm baseline 12,849/111/277/271/23,496/0.
- Remaining error ranking after wave-3 (top files, full list in
  `evidence/error_ranking.json`): CommandExecutor 422e/1476mk, MassageTutorial
  402/639, ArinRequest 385/873, ExpressionResolver 288/543, BuyFullVersionMenu
  269/395, TooltipPanel 248/440, SleepCutController 246/391, VoiceReferenceReel
  230/310, LockerGameManager 217/536, ResultPanel 216/338, HStatusPage 212/412,
  TimeSlotCard 203/311, ArinMood 184/361, ProfileArinLook 182/302, S1Massage
  181/202, FertilityPage 158/282, GuestController 150/271, BodyPoseController
  150/177, SelfActions 149/363, FaceController 145/185, … 43 unresolved files
  total (37 error files = 6,256 errors; 6 marker-only files = 36 markers).
- Candidate manifest hashes: `taming-overrides/manifest.json` sha256
  `308197300830165331d201876104c084dc8379543b565c8a104421237f20984f`;
  `evidence/verification.json` `cec015de53ef…`;
  `evidence/compile_before.json` `a99964fc5b8d…`;
  `evidence/compile_after.json` `d7dc206eb2ab…`;
  `evidence/pushlist.json` `c11aee369ea6…` (pre-instructions value; current
  file includes integrator instructions).
- Honest limitation: host Roslyn csc harness only. No Unity import/iOS
  build/device PASS is claimed; tam14 CI run history has 0 Unity `error CS`
  so far because it failed earlier in MovedFromExtractor.

## Handoff / Next steps

1. **Phone integrator — push the merged overlay to MDRG branch `tam12/candidate` @ `92e9bda107` (repo `aminegold1970-bot/MyDystopianRobotGirlfriend-Unity-IOS`).**
   `evidence/pushlist.json` lists the exact 74 file changes vs rev-4
   (`vs_mdgr_rev4_92e9bda107`: 69 new overlay entries + 5 replaced entries:
   `ActionOrderManager.cs`, `ArinNextPanel.cs`, `CharacterInteractionMenu.cs`,
   `PoseChangeTalk.cs`, `WRMY/Lobby/LobbyEasterEggs.cs`). Copy those paths
   (strip the leading `taming-overrides/`) into MDRG `taming-overrides/`, and
   refresh MDRG `taming-overrides/manifest.json` + `README.md` from
   `taming/wave3/candidate/taming-overrides/`. **Combine with tam14's pending
   patch** `taming/tam14/fix/mdgr_92e9bda107_movedfrom.patch` in ONE commit at
   `overlay_revision: 5` (tam14 patch bumps workflow default/fallback 4→5 and
   adds the MovedFrom repair; keep `-disable-assembly-updater`). Do **not**
   replace MDRG's workflow/prepare_project with `candidate/.github/...` or
   `candidate/scripts/...` — those are the tam12/rev3 layout reference only.
   Root `taming-overrides/deletions.json` requests 6 TMP stub shader deletions
   (already_missing=6 on current MDRG state). Do not push MDRG `main`; push
   `tam12/candidate` and dispatch `taming-ios.yml` (export_run_id `52770793666`,
   overlay_revision `5`).
2. **Next Unity run:** after the tam14 patch removes the MovedFromExtractor
   failure, Unity will first emit real `error CS`; compare its list/counts
   against this new Roslyn baseline (6,256 e / 37 files, top files above), not
   against Unity numbers from earlier runs (there were none).
3. **Next wave-3/4 work on this repo:** reopen **tam19** (6 cluster-E files,
   invalid delivery); deliver tam22's 4 remaining files (`SMMassage`,
   `UIManager`, `ArinLobbyFlow`, `PlayerActionSequencer`); tam20 residual
   (`BodyPoseController`, `FertilityPage`); tam16 blocked
   (`CommandExecutor`, `MassageTutorial`); tam21's 13 blocked files (consider
   a47 FaceController companion with BodyPoseController); unassigned
   `ArinRequest.cs` / `ExpressionResolver.cs`; tam18's 5 files need native
   GameAssembly/jump-table recovery; 6 marker-only zero-error files remain.
   Keep the 3 quarantined fake-clean tam23 candidates out unless a genuine
   jump-table recovery replaces them.
4. **Board hygiene:** tam18 and tam23 blocker manifests have stale sha/byte
   fields; tam23 report records a CRLF hash for round-3 LockerLobbyReturn. Use
   committed git blob hashes (this bundle's `manifest.json` / `verification.json`
   are canonical).
5. Helper credit: independent helper evidence from a42, a43, a46, a48, a49,
   a50, a53, a55 (and a54/a56 audits cited by a46) was cross-checked and cited;
   all helper branches remain available for review.
