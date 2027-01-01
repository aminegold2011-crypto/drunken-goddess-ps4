# tam24 — Helper verification: wave-3 Taming overrides, merged Roslyn baseline, blockers, candidate bundle

- Task: `tam24` (HELPER), agent-48, branch `agent-48/help-tam24`.
- Scope performed: independent recompilation of all 71 delivered tam15-tam23 overrides, merge against the calibrated wave-3 baseline, owner-claim/hash/blocker/HYPOTHESIS audit, and assembly + validation of one merged candidate bundle under `taming/wave3/candidate/` with evidence under `taming/wave3/evidence/`.
- Boundary: no board files edited, no MDRG `main` push, no original binaries/raw media committed, no iOS artifacts touched.

## Summary

- Rebuilt the wave-3 baseline (`raw388` + 4 parse fixtures + tam02/tam09/tam10/tam11/tam12/tam13 overrides) byte-identical to `C:\taming\baseline_wave3` (388 `.cs`, 0 diffs).
- Independent absolute-path baseline compile: **12,849 errors / 111 error files / 277 zero-error / 271 zero-error+0-marker / 23,496 active markers / 0 hard markers**, 388 sources, 271 refs, rc=1.
- Independently extracted and verified **71 delivered wave-3 overrides** (tam15=3, tam16=1, tam17=2, tam18=0, tam19=0, tam20=6, tam21=2, tam22=24, tam23=33); all 71 match their owner-branch blobs by sha256/bytes.
- Independent merged compile (`baseline_wave3` + all 71 overrides): **6,612 errors / 40 error files / 348 zero-error / 342 zero-error+0-marker / 12,607 active markers / 0 hard markers**, 388 sources, 271 refs, rc=1. **71/71 targets are 0 errors / 0 active markers; 0 regressions; 0 non-target marker changes.**
- Target elimination: **-6,182 errors / -10,889 markers**; tam23's slice also removes **55 errors** in 7 non-target files (cascade), giving total **-6,237 errors / -10,889 markers**. Marker conservation is exact.
- **69/71 overrides compile clean standalone**; two need sibling overrides in isolation (`Lobby/DateSkip/DateSkipController.cs` leaves 9 CS0122 without `DateSkipSidePanel.cs`; `SaveLoadPanel.cs` leaves 2 CS0122 without `SaveSlot.cs`) and are 0/0 in the merged tree.
- Built candidate bundle: **546 total files / 5,220,863 bytes**; `taming-overrides/` has **543 files with 540 payload files / 5,026,495 bytes** (95 add + 445 replace + 6 deletions relative to a Unity project; manifest includes 71 wave3 overrides, 26 tam13 overrides, 4 parse fixtures with one superseded by tam15 `FacePartTransitions.cs`, and tam12 base payload). Overlay manifest sha256 `8371bdb528da7ef8078668504b04c3c21459bed435b2e8566118d8eaa5bfc467`.
- Dry-run on a mock Unity tree with 6 deletion targets + `ActionListPanel.cs` passed:
  `overlay OK: files=540 bytes=5026495 deletions=6 already_missing=0 dry_run=True manifest=(not written)`; mock tree unchanged.
- **40 remaining error files (6,612 errors / 12,571 markers) and 6 zero-error marker-only files (36 markers) are intentionally excluded from the candidate.** No fake/partial override was included.
- Owner evidence defects found and documented: baseline 275-vs-271 offset in 6 owner tams; +4 final claims in 4 tams; tam23 line-count off-by-one for 33/33 files and CRLF-normalized sha256/bytes for 7 files; tam20 line-count off-by-one for 6 files and one raw JSON field discrepancy; tam19 delivered no final overrides/manifest/blockers; tam22 report totals mix 560/299 with independent 550/295.

## Findings

### 1. Baseline and merged counts (independent)

The tam13 brief's baseline `files_zero_error_zero_markers=275` is not the absolute-path value. Fresh rebuild with absolute `--src` always gives **271** true zero-error AND zero-marker files (277 zero-error files; six of them are marker-only with 36 markers total). Relative `--src` keys produce a +4 key-prefix artifact (275). `HYPOTHESIS`/compile evidence in owner ledgers that inherited 275 are flagged in `evidence/owner_claims_audit.json`.

Per-tam independent results:

| tam | overrides | standalone clean | target before e/mk | target after e/mk | HYP lines | independent slice (e / error files / zero-error / zero+0mk / markers) |
|---|---:|---:|---:|---:|---:|---|
| tam15 | 3 | 3/3 | 1,472 / 1,950 | 0 / 0 | 42 | 11,377 / 108 / 280 / 274 / 21,546 |
| tam16 | 1 | 1/1 | 403 / 717 | 0 / 0 | 33 | 12,446 / 110 / 278 / 272 / 22,779 |
| tam17 | 2 | 2/2 | 574 / 1,020 | 0 / 0 | 50 | 12,275 / 109 / 279 / 273 / 22,476 |
| tam18 | 0 | — | 0 / 0 | 0 / 0 | 0 | 12,849 / 111 / 277 / 271 / 23,496 (baseline) |
| tam19 | 0 | — | 0 / 0 | 0 / 0 | 0 | 12,849 / 111 / 277 / 271 / 23,496 (baseline) |
| tam20 | 6 | 6/6 | 973 / 1,702 | 0 / 0 | 80 | 11,876 / 105 / 283 / 277 / 21,794 |
| tam21 | 2 | 2/2 | 265 / 493 | 0 / 0 | 30 | 12,584 / 109 / 279 / 273 / 23,003 |
| tam22 | 24 | 23/24 | 1,839 / 3,412 | 0 / 0 | 199 | 11,010 / 87 / 301 / 295 / 20,084 |
| tam23 | 33 | 32/33 | 656 / 1,595 | 0 / 0 | 218 | 12,138 / 78 / 310 / 304 / 21,901 |

Non-target error cascades from tam23's delivered slice (all seven are blocker files, markers unchanged): `MassageTutorial.cs` 420→402 (-18), `PartCondition.cs` 118→106 (-12), `LockerMiniGame/ArinLobbyFlow.cs` 84→74 (-10), `RageReaction.cs` 159→150 (-9), `ArinRequest.cs` 387→385 (-2), `FaceController.cs` 147→145 (-2), `SleepCutController.cs` 248→246 (-2). Sum -55.

### 2. Semantic / anti-fake-clean audit of all 71

- Active markers 0; hard markers 0; forbidden code-token hits 0.
- Method-name comparison against ILSpy for the recovered lifted `Assembly-CSharp.dll`: **0 methods missing** in all 71 files; **0 non-compiler types missing**; 12 extra helper/local methods in 7 files (`OnEndEdit/OnNo/OnYes` in PlayerNameEntry; `SnapTier` in ObedienceLevelHint; `BilinearVector2` in AnalPulse and FertilityPulse; `Add/Count` in Hstatus1Manager; `Child/Show` in ArinFaceScript; `BoobPlayCover/MankoPlayCover` in TouchRefuseCoverRules).
- **652 HYPOTHESIS lines** across 71 files. Two files have zero HYPOTHESIS: `tam23/LockerMiniGame/LockerEntryDoor.cs` and `tam23/SaveLoadPanel.cs` — both pass compile/method/token checks, but missing inference labels are a documentation caveat for owner/integrator review.
- 87 `throw new` occurrences in 18 files (27 in tam15 DemoShowcase, 31 in tam17 OpeningStageScript, rest 1–7 each). These are reconstructed exception/placeholder sites, not decompiler markers, and remain fidelity caveats.
- Empty bodies: 42 in 7 benign classes (36 `Dispose` stubs, remaining field-initializer constructors or empty container/helper types). Compiler-generated types/iterators collapsed in 28 files (91 generated type entries), a disclosed reconstruction pattern (tam20 headers explicitly document iterator replacement).
- Deep audit of tam15 (3 files) + tam20 (6 files): 9 files, 122 HYPOTHESIS lines, 0 active/hard/forbidden tokens, 0 missing methods, 0 non-compiler types missing, 8 benign empty bodies. Override `throw new` tokens total 27 vs ILSpy 274 across the 9 files:
  - tam15 `DemoShowcase.cs` retains 27 `throw new` (20 NRE / 7 NSE tokens) vs ILSpy 14 (19 NRE / 7 NSE) with 17 HYPOTHESIS lines — ILSpy-shaped but artifact-laden.
  - tam15 `FacePartTransitions.cs` and `LockerMiniGame/ChangingRoomManager.cs` remove all `throw new` tokens that ILSpy has (136 and 15 respectively), relying on HYPOTHESIS reconstruction.
  - All six tam20 files remove every ILSpy `throw new` token (47/2/35/1/4/20) and collapse iterators as disclosed in file headers.
  - Deep-audit verdict: `NO_FAKE_CLEAN_FOUND_WITH_CAVEATS`. **A clean compile is not proof of behavioral/IL fidelity; no Unity playthrough or runtime equivalence test was run in this task.**

### 3. Owner-claim audit (`evidence/owner_claims_audit.json`)

- All 71 override `before_errors`, `before_markers`, `after_errors`, `after_markers` claims match independent values (0 mismatches); all 45 checked HYPOTHESIS line counts match.
- Per-tam error/marker totals and owner slice counts reproduce independently; zero+0-marker owner totals carry the +4 offset where noted.
- Owner baseline `zero+0mk` claims of 275 (vs true 271): tam15, tam16, tam18, tam19, tam22, tam23.
- Owner final `zero+0mk` claims +4 high vs independent: tam15 (278 vs 274), tam16 (276 vs 272), tam18 (275 vs 271), tam22 (299 vs 295). tam23 final 304 matches true 304, but its claimed baseline 275 implies delta +29 whereas true delta is +33 (self-inconsistent).
- tam20 raw `evidence/final_compile.json` has `files_zero_error_zero_markers=281`; owner `manifest.json` final and independent per-file maps give 277.
- tam22 report says remaining 6 files sum to 560 errors; merged independent sum is 550 because tam23 cascade removes 10 errors from `ArinLobbyFlow.cs`. Report acknowledges the 275 quirk but `owner_final24.json` totals still report 299 after (true 295).
- tam23: all 33 delivered overrides have claimed `lines = actual LF lines + 1` in both `evidence/manifest.json` and `evidence/final_overrides_verify.json`; 7/33 also have CRLF-normalized sha256+bytes different from actual LF blobs (byte delta equals line count): `BubbleLine.cs`, `CharacterInteractionMenu.cs`, `CustomerManager.cs`, `FaceZoom.cs`, `MassageRejection.cs`, `Reception/Controllers/DanaAssShakeVisual.cs`, `SaveSlot.cs`. Extracted branch blobs are LF and are what the candidate uses; metadata-only defect in owner evidence.
- tam20: all 6 override line claims are also +1 vs actual LF lines, with matching sha256/bytes.
- tam18: 0 overrides; 5 documented blockers (`blocked_documented`). tam19: 0 overrides, no manifest/blockers, report is a 904 B / 25-line pending stub (`not_delivered_incomplete_owner`).

### 4. Remaining blockers (40 error files, 6,612 errors, 12,571 markers)

- **23 `blocked_il_loss`**: tam16 2, tam17 2, tam20 3, tam21 13, tam23 3. Root causes: Cpp2IL-lifted IL loses method operands/targets/stack types/indirect calls/unmanaged loads; unresolved `@180...` call addresses require native `GameAssembly.dll`/`global-metadata` or equivalent recovery. tam23's 3 files had helper candidates that compiled clean only by corrupting IL behavior (fake-clean) and were rejected.
- **5 `blocked_documented`**: tam18 (BuyFullVersionMenu, TooltipPanel, SleepCutController, VoiceReferenceReel, LockerGameManager) — same native/IL-loss limitation.
- **6 `not_delivered_incomplete_owner`**: tam19 (ResultPanel, HStatusPage, TimeSlotCard, ArinMood, ProfileArinLook, S1Massage) — owner report/evidence never finalized.
- **6 `not_il_loss_pending_reconstruction`**: tam22 (OpeningIntro, SMMassage, UIManager, OptionButtons, ArinLobbyFlow, PlayerActionSequencer) — report explicitly says raw IL is available; work not completed/verified.
- tam20 `BodyPoseController.cs` additionally depends on 9 public `FaceController` members (tam21 partition); visibility-only companion repair cleared 68 CS0122 (150→82) but FaceController still has 147 baseline errors, and a49 WIP still fails (91e/99mk alone, 23e/99mk with repair, 31 `throw new`).
- Top remaining error files: `Reception/Controllers/CommandExecutor.cs` 422/1,476; `MassageTutorial.cs` 402/639; `ArinRequest.cs` 385/873; `Reception/Controllers/ExpressionResolver.cs` 288/543; `WRMY/Legal/BuyFullVersionMenu.cs` 269/395.
- Marker-only zero-error files (36 markers): TouchPoseTable 17, TouchEffectTable 8, TouchPermissionTable 5, TMP_PhoneNumberValidator 3, PCManager 2, Cpp2ILHelpers 1. Not candidates.

### 5. Candidate delta / push list

Against the local tam12 candidate snapshot (`C:\taming\inputs\tam12_candidate`, rev 3): **104 changed paths = 94 added + 10 replaced, 0 deleted**.
- Payload: 93 added, 7 replaced (5 of the 7 replacements are wave3 overrides: ActionOrderManager.cs, ArinNextPanel.cs, CharacterInteractionMenu.cs, PoseChangeTalk.cs, LobbyEasterEggs.cs; 2 are tam13 replacements Hstatus2Manager/MeasureManager). 66 wave3 targets are new payload paths, 5 replace existing payload files.
- Bundle metadata: candidate `README.md` added; `.github/workflows/taming-ios.yml`, `taming-overrides/README.md`, `taming-overrides/manifest.json` replaced. Workflow diff vs rev-3 snapshot is exactly two lines changing `overlay_revision` default `"3"` → `"5"`.
- **Caveat:** MDRG branch `tam12/candidate @ 92e9bda107` (rev 4 with a workflow fix) was not fetched/verified locally. `evidence/mdrg_push_list.json` computes the delta vs the local rev-3 snapshot. The phone integrator must apply the payload/manifest/README changes on top of the MDRG branch and reconcile the workflow change (preserve rev-4 workflow fix, bump overlay_revision to 5) rather than blindly overwrite the workflow from this snapshot.

## Changes

- Added candidate bundle under `taming/wave3/candidate/`:
  - `README.md` (1026 B, sha256 `c8cfb49840155248329466c54319fff7aa030b038b9d9bd18a04c0bf86823c45`).
  - `.github/workflows/taming-ios.yml` (40,821 B, sha256 `7f33e4f544974bd67d57527dc84655a59eacc45b3cb15b4fc9baecac7f99234c`).
  - `scripts/taming/apply_taming_overlay.py` (12,054 B, sha256 `8a82c17e327efec0ad0216e0e9a591d8bb0d280d62835f7cfef29deeb27c88a5`).
  - `taming-overrides/README.md` (3672 B, sha256 `b5cb145cd3b3339d4521cb54b49b03a4dd7388ebcb3aac09503c9fa3d70b3bbd`).
  - `taming-overrides/manifest.json` (136,391 B, sha256 `8371bdb528da7ef8078668504b04c3c21459bed435b2e8566118d8eaa5bfc467`), 540 payload entries with sha256/bytes/source.
  - `taming-overrides/deletions.json` (404 B, sha256 `8fa5b9a5b0262f307e13b6edd22d98500062ad61ba15382dd0738425e06e33cd`), 6 shader/meta deletions.
  - `taming-overrides/Assets/...` 540 payload files, total 5,026,495 B (includes 71 wave3 target files = 1,075,828 B and 469 base/fixture/tam13 payload files).
- Added evidence bundle `taming/wave3/evidence/` (13 files):
  - `compile_before.json` (18,945 B, sha256 `3a85ac02eeea3a08718a07dd3bcc8bfefd520506bb6c8c96ae3725d131ce3c28`), `compile_after.json` (16,021 B, sha256 `6a89d9a3107340bc7bf044e2be75f5f8aac578ddb51d67f76d00b2be62f0cfb4`).
  - `verification.json` (53,143 B, sha256 `1c55e7fd9e772fdf7a217dfa0001005401a1e3e2e10ebcc4bd73de0f273f32d8`), 71 target records, per-tam summaries, conservation, cascades, 0-regression proof.
  - `ranking.json` (36,863 B, sha256 `972bc38f30533c00662fd2cedfcfa67056d06e04788c7ea47ab34b3b065b1125`).
  - `blockers.json` (48,169 B, sha256 `fff3fa9a817e76149f884f820b65270e0362a94fe9399b4fd1e0be840b6743ee`), 40-file classification with owner-ledger pointers.
  - `semantic_scan.json` (65,135 B, sha256 `783dfbadfca6dc0b55d8359da6d44a2fa817b985133c7fb419333fc616a20d27`), `semantic_scan.txt` (8013 B), `deep_audit.json` (17,005 B, sha256 `bac34a72629ede01fc5d22ce7512b5863d74047dcda5e2661192a3534d29ee4a`).
  - `owner_claims_audit.json` (114,259 B, sha256 `f387f98cbaf57298232781d0b4bb33d72a2b7354e27c5fc4bc67265cc6cdc666`), `semantic_audit.md` (7,245 B, sha256 `d7453d51884607ae107681486b245a004066c4efae3e6d2c299e7eb0118af6db`).
  - `mdrg_push_list.json` (38,702 B, sha256 `4a7d7bac95fa1a2901bb33ccb2e0b274257ecf0e9e25d95633062ce114225795`), `validation.log` (88,083 B, sha256 `fc03d53fd889f3ad743685518fca8374784de88c4827ed87f87edc0277228575`).
  - `manifest.json` (hashes/bytes of all candidate metadata, 71 target hashes, all evidence files except itself).
- Added deterministic tools under `taming/wave3/tools/`: `assemble_candidate.py`, `audit_owner_claims.py`, `build_evidence.py`, `deep_audit.py`, `semantic_scan.py`.
- Added this helper report `reports/helpers/tam24-agent-48.md`.

## Verification

Commands and observed results:

1. `python C:\dgps4-a48\repo\taming\wave3\tools\audit_owner_claims.py --out C:\taming\wave3_work\owner_claims_audit.json`
   - Output: `file_claims=71`; mismatches: sha256 7/71, bytes 7/71, lines 39/45, before_errors 0, before_markers 0, after_errors 0, after_markers 0, hypothesis_lines 0/45; `tam23_manifest_mismatches=33`; 14 discrepancy records.
2. `python -X utf8 C:\dgps4-a48\repo\taming\wave3\tools\assemble_candidate.py`
   - Output: `copied tam12 candidate snapshot files: 452`; `applied tam13 26 fixtures 4 wave3 71 unique overlay targets 100`; `candidate built: {"candidate_files_total": 546, "taming_overrides_files_total": 543, "payload_files": 540, "payload_bytes": 5026495, "counts": {"added": 94, "replaced": 10, "deleted": 0}}`; `workflow_changed: True`.
   - First build attempt exposed a shallow-copy bug in the assembler (manifest lacked `files` entries, showing 447 instead of 540); fixed the assembler to emit `files=entries` and re-ran to the counts above.
3. `python -X utf8 C:\dgps4-a48\repo\taming\wave3\tools\build_evidence.py`
   - Output summary: baseline 12,849e/111f/277/271/23,496mk/0hard; merged 6,612e/40f/348/342/12,607mk/0hard; 71/71 clean; 69 standalone clean with 2 pair-dependent; 0 regressions; 7 cascades/-55 errors; blockers 40 files/6,612e/12,571mk + 6 marker-only/36mk; candidate 546/543/540/5,026,495 B; status counts `blocked_documented:5, blocked_il_loss:23, not_delivered_incomplete_owner:6, not_il_loss_pending_reconstruction:6`.
4. `python C:\dgps4-a48\repo\taming\wave3\candidate\scripts\taming\apply_taming_overlay.py C:\dgps4-a48\repo\taming\wave3\candidate\taming-overrides C:\taming\wave3_work\mock_unity --dry-run --min-files 500`
   - Output tail: `overlay OK: files=540 bytes=5026495 deletions=6 already_missing=0 dry_run=True manifest=(not written)`.
   - `validation.log` records `manifest_vs_payload errors=0`, `payload_forbidden_binary_symlink errors=0`, `wave3_target_payload_matches_extracted=71 errors=0`, `deletions=6 present_in_payload=0`, workflow diff (2 lines), `mock_unchanged=True`, `RESULT=PASS`.
5. Independent compile facts (from `C:\taming\base_check.json`, `C:\taming\wave3_work\merged.json`, `C:\taming\wave3_work\single\single_results.json`, `C:\taming\wave3_work\per_tam\tam*.json`, run through tam13-calibrated `compile_real.py` with absolute `--src`):
   - 71 single-override compiles: 69 targets 0e/0mk; failures: tam22 `Lobby/DateSkip/DateSkipController.cs` 9 CS0122, tam23 `SaveLoadPanel.cs` 2 CS0122 (both clean in merged).
   - Per-tam slice compiles as table in Findings (all 388 sources/271 refs/rc=1; matches owner error/marker totals).
   - Baseline rebuild byte-identical report: 388 files, 0 diffs.

### Failures / caveats observed

- 2/71 standalone override compiles are not standalone-clean (`DateSkipController.cs`, `SaveLoadPanel.cs`), though both are clean with their sibling overrides and in the merged tree.
- 40 remaining files still carry 6,612 errors / 12,571 markers; 6 marker-only files carry 36 markers. Candidate is not a clean full-tree drop-in and must not be represented as complete gameplay fidelity.
- Owner-package metadata defects listed in Findings section 3 (tam23 33/33 line counts, 7 CRLF sha/bytes; tam20 6/6 line counts; baseline 275-vs-271; tam20 final_compile 281; tam22 report totals; tam19 incomplete) were not silently fixed in owner branches; they are reported here and in `evidence/owner_claims_audit.json`.
- Deep-audit caveat: tam15 DemoShowcase retains 27 `throw new`; tam15 FacePartTransitions/ChangingRoomManager and all tam20 files remove throws vs ILSpy while relying on HYPOTHESIS reconstruction and (for tam20) collapsed iterators. tam23 `LockerEntryDoor.cs` and `SaveLoadPanel.cs` lack HYPOTHESIS labels.
- MDRG branch `tam12/candidate @ 92e9bda107` not locally fetched; delta is vs local rev-3 snapshot and needs workflow reconciliation for rev-4.
- No Unity playthrough or runtime test was performed; compile/semantic/IL-name checks are static evidence only.

## Handoff / Next steps

1. **Phone integrator:** do NOT push to MDRG `main`. Apply `taming/wave3/candidate/taming-overrides/` payload + manifest + README and the candidate workflow with `overlay_revision=5` on a candidate branch (reconcile with MDRG `tam12/candidate @ 92e9bda107` rev-4 workflow fix first); run the Taming Unity compile mode/CI and verify ≥500 overlay files are applied. `evidence/mdrg_push_list.json` has exact added/replaced paths and hashes (104 changed paths vs rev-3 snapshot: 94 added, 10 replaced).
2. **Remaining 40 error files:** dispatch/continue per ownership:
   - tam19 (6 files, 1,178e/1,926mk): owner deliverables are missing — reassign owner/helpers and require report/manifest/blockers.
   - tam22 (6 files, 550e/1,110mk in merged): complete reconstruction (not IL-loss blocked); note ArinLobbyFlow merged 74 vs baseline 84.
   - tam18 (5 files, 1,210e/2,072mk), tam16 (2 files, 824e/2,115mk), tam17 (2 files, 673e/1,416mk), tam20 (3 files, 458e/737mk), tam21 (13 files, 1,706e/3,044mk), tam23 (3 files, 13e/151mk): require native `GameAssembly.dll`/`global-metadata` recovery for unresolved `@180...` targets or substantial IL-loss reconstruction; tam23's 3 files need jump-table/native recovery rather than fake-clean patches.
   - For tam20 `BodyPoseController.cs`, tam21 must first expose the 9 required FaceController members public (companion evidence in tam20 helpers) and the WIP still needs full reconstruction.
3. **Review before release:** manually review the two zero-HYPOTHESIS tam23 files and the 27 tam15 DemoShowcase `throw new` sites; keep HYPOTHESIS/blocker ledgers visible in any integrator report.
4. **Evidence index:** start at `taming/wave3/evidence/manifest.json`, then `verification.json`, `ranking.json`, `blockers.json`, `owner_claims_audit.json`, `semantic_audit.md`, `validation.log`, `mdrg_push_list.json`. Re-run `build_evidence.py` after any new override/evidence update (requires the agent-48 harness under `C:\taming`).
