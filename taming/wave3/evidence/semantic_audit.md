# Wave-3 Taming semantic + owner-claim audit (agent-48 helper tam24)

## Scope and limitation

This audit independently reproduces all 71 delivered tam15-tam23 overrides with the tam13-calibrated Roslyn harness. A 0-error / 0-active-marker compile is necessary but not proof of IL/behavioral equivalence. The checks below compare method/type name sets against ILSpy output of the recovered lifted `Assembly-CSharp.dll`, scan for active/hard decompiler markers, forbidden code tokens, empty/stub bodies, throw placeholders, and HYPOTHESIS labels. They do not constitute a Unity playthrough or runtime fidelity proof.

## Independent compile counts

- Baseline (absolute `--src`): 12849 errors / 111 error files / 277 zero-error / 271 zero-error+0-marker / 23496 active markers / 0 hard markers.

- Merged 71-override tree: 6612 errors / 40 error files / 348 zero-error / 342 zero-error+0-marker / 12607 active markers / 0 hard markers.

- The baseline `files_zero_error_zero_markers` value 275 seen in several owner ledgers is a relative-`--src` key-prefix artifact (+4). Absolute `--src` gives 271, the true intersection of zero-error and zero-marker files. Owner final claims for tam15 (278 vs 274), tam16 (276 vs 272), tam18 (275 vs 271) and tam22 (299 vs 295) inherit this +4 offset; all per-file error/marker deltas reproduce exactly.

- 71/71 targets are 0 errors / 0 active markers in the merged tree; 0 regressions; 0 active/hard markers in all 71 files. 69/71 compile standalone clean; 2 are pair-dependent in isolation (`DateSkipController.cs` needs `DateSkipSidePanel.cs`, `SaveLoadPanel.cs` needs `SaveSlot.cs`) and clean together in the merged tree.

## Semantic scan of all 71 overrides

- Active markers: 0; hard markers: 0; forbidden code-token hits: 0.

- HYPOTHESIS label lines: 652 across 71 files. Files with zero HYPOTHESIS: `tam23.LockerMiniGame/LockerEntryDoor.cs`, `tam23.SaveLoadPanel.cs`. Both passed compile/method/token scans, but the absence of HYPOTHESIS labels is a documentation caveat that should be reviewed by the owner/integrator before relying on inferred logic in those two files.

- `throw new` occurrences: 87 in 18 files (most in tam15 DemoShowcase 27 and tam17 OpeningStageScript 31; others are 1-7 per file). These are reconstructed placeholder/exception sites, not decompiler markers, and must be treated as fidelity caveats. None contain active decompiler markers.

- Method-name preservation vs ILSpy: 0 methods missing across 71 files; 12 extra helper/local methods in 7 files:

- `tam17/WRMY/Opening/PlayerNameEntry.cs`: OnEndEdit, OnNo, OnYes
- `tam22/Reception/UI/ObedienceLevelHint.cs`: SnapTier
- `tam22/WRMY/Lobby/AnalPulse.cs`: BilinearVector2
- `tam23/Hstatus1Manager.cs`: Add, Count
- `tam23/LockerMiniGame/ArinFaceScript.cs`: Child, Show
- `tam23/Reception/Controllers/TouchRefuseCoverRules.cs`: BoobPlayCover, MankoPlayCover
- `tam23/WRMY/Lobby/FertilityPulse.cs`: BilinearVector2

- Non-compiler types missing vs ILSpy: 0. Compiler-generated types/iterators collapsed in 28 files (91 generated type entries); this is a disclosed reconstruction pattern (tam20 headers explicitly document iterator replacement), not a literal ILSpy shape match.

- Empty bodies: 42 across 7 benign classes (Dispose, FacePartTransitions, MapManager, MeasureDatabasePage, PlaybackSpeedButton, Row, TMP_TextSelector_A); 36 are `Dispose` iterator/state-machine stubs, remaining are field-initializer constructors or empty container/helper types.

## Deep audit of tam15 + tam20 (9 reconstructed/hand-written files)

- 9 files; 122 HYPOTHESIS lines; 0 active/hard/forbidden tokens; 0 missing methods; 0 non-compiler types missing.

- Override `throw new` token count across these 9 files: 27 vs ILSpy 274. Caveat: tam15 `DemoShowcase.cs` retains 27 `throw new` (20 NRE / 7 NSE tokens) vs ILSpy 14 (19 NRE / 7 NSE tokens) and labels inferred code with 17 HYPOTHESIS lines; tam15 `FacePartTransitions.cs` and `LockerMiniGame/ChangingRoomManager.cs` remove all `throw new` tokens that ILSpy has (136 and 15 respectively), relying on HYPOTHESIS reconstruction; all six tam20 files remove every ILSpy `throw new` token (47/2/35/1/4/20) and collapse compiler-generated iterators as disclosed in their headers.

- 8 empty bodies, all benign: 8 empty bodies: 6 explicit IDisposable.Dispose() iterator stubs in DemoShowcase.cs (ILSpy state-machine shape), FacePartTransitions.cs instance .ctor (field initializers), PlaybackSpeedButton.cs static .ctor (static field initializers)

| file | override lines | override `throw new` | ILSpy `throw new` | NRE tokens ov/ILSpy | NSE tokens ov/ILSpy | HYPOTHESIS lines | empty bodies |
|---|---:|---:|---:|---:|---:|---:|---:|
| `tam15/DemoShowcase.cs` | 1923 | 27 | 14 | 20/19 | 7/7 | 17 | 6 |
| `tam15/FacePartTransitions.cs` | 1051 | 0 | 136 | 0/130 | 0/0 | 15 | 1 |
| `tam15/LockerMiniGame/ChangingRoomManager.cs` | 1884 | 0 | 15 | 0/26 | 0/16 | 10 | 0 |
| `tam20/DialogueManager.cs` | 543 | 0 | 47 | 0/41 | 0/2 | 12 | 0 |
| `tam20/PlaybackSpeedButton.cs` | 424 | 0 | 2 | 0/2 | 0/0 | 15 | 1 |
| `tam20/WRMY/Legal/CreditsMenu.cs` | 790 | 0 | 35 | 0/36 | 0/1 | 18 | 0 |
| `tam20/WRMY/Lobby/ChoiceOverlay.cs` | 311 | 0 | 1 | 0/2 | 0/1 | 14 | 0 |
| `tam20/WRMY/Lobby/SecretCodeWindow.cs` | 387 | 0 | 4 | 0/7 | 0/3 | 11 | 0 |
| `tam20/WRMY/Opening/OpeningCuts.cs` | 767 | 0 | 20 | 0/30 | 0/8 | 10 | 0 |

- Deep-audit verdict: `NO_FAKE_CLEAN_FOUND_WITH_CAVEATS` (no fake-clean found; caveats above stand).

## Owner-claim / metadata discrepancies

- All 71 override `before_errors`, `before_markers`, `after_errors`, `after_markers` claims and all 45 checked HYPOTHESIS counts match independently (0 mismatches).

- Per-tam error/marker totals (tam15..tam23) all independently reproduced. Marker totals match. The 71 override targets eliminate 6,182 baseline errors and 10,889 markers; a further 55 errors are eliminated in 7 non-target files from tam23's slice, with 0 regressions and 0 non-target marker changes. Total delta: -6,237 errors / -10,889 markers.

- `owner_claims_audit.json` records: 6 baseline + 4 final owner zero+0-marker claims with the +4 relative-path offset; tam23 baseline 275 vs its own after 304 (inconsistent with true +33 delta, true baseline 271); tam20 `final_compile.json` field 281 vs manifest/independent 277; tam19 no final deliverables; tam23 33/33 line-count values off by +1 and 7/33 sha256+bytes recorded from CRLF-normalized bytes instead of actual LF blobs (`BubbleLine.cs`, `CharacterInteractionMenu.cs`, `CustomerManager.cs`, `FaceZoom.cs`, `MassageRejection.cs`, `Reception/Controllers/DanaAssShakeVisual.cs`, `SaveSlot.cs`); tam20 6/6 line-count values also +1 with matching sha256/bytes. Candidate payload uses actual extracted LF blobs and matches actual hashes.

## Remaining blockers (40 error files / 6,612 errors / 12,571 markers)

- 23 blocked_il_loss (tam16 2, tam17 2, tam20 3, tam21 13, tam23 3); 5 blocked_documented (tam18); 6 not_delivered_incomplete_owner (tam19); 6 not_il_loss_pending_reconstruction (tam22). Details and owner evidence pointers in `blockers.json`.

- 6 additional zero-error marker-only files carry 36 active markers (6,612-error files have 12,571 markers; total 12,607). They are not in the candidate.

