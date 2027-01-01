# tam24 — helper agent-45: M1Massage ctor fix, late helper-only overrides, all-74 merged audit and wave-3 candidate addendum rev 6

## Summary

Independent helper slice on `agent-45/help-tam24` (branch based on origin/main `613896ee`), using the calibrated wave-3 harness restored from `agent-53:C:/taming/taming_full.tgz` (`C:\taming\baseline_wave3`, 388 `.cs` sources, 271 refs, `compile_real.py` sha256 `511469e61e98c1c59e2d1377cae1e7147dbe8ba71ffc3d64b1d504a3aeb0fe7a`, Roslyn csc `5.9.0-1.26570.119` from dotnet SDK 10.0.405).

I audited the 3 helper-only wave-3 overrides that were missing from every owner branch and from agent-43's rev5 candidate / agent-49's all-73 merge (`RageReaction.cs`, `WRMY/Opening/OpeningIntro.cs`, `OptionButtons.cs`), confirmed the `M1Massage.cs` dropped-constructor defect and both candidate fixes, and built/compiled the **all-74 merged tree** (71 owner overrides + 3 helper-only + M1Massage fix). Fresh baseline and merged results:

| tree | errors | files w/ errors | zero-error | true zero-error+0mk | markers | hard |
|---|---:|---:|---:|---:|---:|---:|
| baseline_wave3 (388 sources, 271 refs) | 12849 | 111 | 277 | 271 | 23496 | 0 |
| all-71 owner overrides (reproduces a43/a49) | 6612 | 40 | 348 | 342 | 12607 | 0 |
| all-73 fixed (reproduces a49) | 6349 | 38 | 350 | 344 | 12092 | 0 |
| **all-74 fixed** | **6256** | **37** | **351** | **345** | **11917** | **0** |
| agent-43 rev5 candidate as-is | 6612 | 40 | 348 | 342 | 12607 | 0 |
| **rev5 + this addendum (rev6) = all-74** | **6256** | **37** | **351** | **345** | **11917** | **0** |

All-74 delta conservation is exact and every run has 0 regressions in the other sources: errors `-6593 = -6546 target + -47 non-target`, markers `-11579 = -11579 target + 0`, hard markers `0 → 0`; 74/74 targets compile to 0 errors / 0 active markers / 0 hard markers in the merged tree.

Two integration defects found in peer deliverables and fixed by the addendum in this branch:

1. **agent-43 rev5 candidate** (`agent-43/help-tam24` @ `4b6d29f5`, `overlay_revision: 5`) still ships the buggy `M1Massage.cs` (sha256 `31a0a17393f4d6e44976c11e69ee43ca3b931692d2f3eee8939d0b3922694fa4`, dropped `.ctor 0x66758`) and omits the 3 late helper-only overrides. Its compile figures (6612e/40f/348/342/12607mk) reproduce exactly, so the evidence is sound but the candidate is incomplete/unsafe.
2. **agent-49 evidence hash claim** for its M1Massage fix: README/report/evidence cite sha256 `629edad9…8f59` (18,195 B), which is the CRLF local copy; the committed blob `abc2db99` is LF-normalized sha256 `1d0a855d926898ebf2f103a2281c29ef65a07162ac829d3ce02596d4a5849259` (17,552 B, 643 lines) with identical content. Both compile identically. The addendum uses the committed blob. (agent-42's claimed `63a1247e…` is likewise the CRLF equivalent of its explicit-ctor variant `e8dac973…` LF, 17,489 B.)

I also delivered `taming/tam24/helpers/agent-45/candidate_addendum/`: overlay `manifest.json` rev 6 (540 entries, 4,899,021 B, sha256 `d71c358a1029566fabc9c65e8f35a3c2f232760f4b8aacdf7fa55e1581172d96`), the 4 changed `.cs` files, `addendum_changes.json` and `apply_addendum.py`. Applying it to a clean materialization of rev5 yields `PASS`: 540/540 manifest entries match on disk (bytes+sha256), 545 candidate files total, and the 346 Assembly-CSharp `.cs` files are byte-identical to the compiled `cand_a43_patched` tree (0 diffs).

## Findings

### 1. Late helper-only overrides (all verified clean)

All three are full-file C# overrides, LF, no CRLF, 0 active markers, 0 hard markers, 0 `TODO/FIXME/PLACEHOLDER`, 0 `NotSupportedException` stubs, no empty or trivial-return stub bodies, with HYPOTHESIS annotations. Blob sha256/bytes match the helper reports; compile counts were reproduced independently.

| file (rel Assembly-CSharp) | branch @ commit | sha256 | bytes | lines | HYP lines | baseline e/mk | solo after | solo full-tree | regressions |
|---|---|---|---:|---:|---:|---|---|---|---|
| `RageReaction.cs` | `origin/agent-42/help-tam20` @ `825f78e8`, `taming/tam20/overrides/...` | `83b9d677211b33c41cdd7a25bc384fafa4d392f2c535f4494309c99fbba98a19` | 26195 | 1045 | 14 | 159 / 278 | 0 / 0 | 12849→12689 (-160), mk 23496→23218 (-278) | 0 |
| `WRMY/Opening/OpeningIntro.cs` | `origin/agent-55/help-tam22` @ `acbc15d7`, `taming/tam22/overrides/...` | `a20e28e4fb06e4dcfa365ccc3487f3ca8288226d11057be7fd2ddc7409ef91cb` | 31863 | 1197 | 23 | 112 / 237 | 0 / 0 | 12849→12737 (-112), mk 23496→23259 (-237) | 0 |
| `OptionButtons.cs` | `origin/agent-53/help-tam22` @ `e1f74b7a`, `taming/tam22/overrides/...` | `f2b2c0dbc612adb7790bd7aa2febb13e99f65941b8ff7111305d1e4c8d322250` | 29438 | 1070 | 10 | 93 / 175 | 0 / 0 | 12849→12756 (-93), mk 23496→23321 (-175) | 0 |

- For each solo run the total delta equals the target delta plus non-target delta exactly; true zero-error+0-marker files rise 271→272; hard markers stay 0.
- `RageReaction` solo has one non-target side effect: `PartCondition.cs` 118→117 (-1). The baseline has 3 CS0122 errors referencing compiler-generated `RageReaction._003CWaitLine_003Ed__76`; the override replaces that iterator shape, leaving 2 CS0426 (`type name does not exist`) instead of 3 CS0122 → net -1 error. No regression. agent-42's report documents this collateral.
- Structural method check vs ILSpy: `RageReaction` 42 methods present (only compiler-generated `MoveNext` + one lambda absent, regenerated by `yield`/lambda syntax); `OpeningIntro` 29 methods (ILSpy 27 + compiler-generated `MoveNext`); `OptionButtons` 30 methods (ILSpy 34; 4 absent are `MoveNext` + 3 compiler-generated lambdas). No user method dropped.
- These 3 files exist in the committed candidate trees only now: none are in `origin/agent-57/tam22` or `origin/agent-59/tam20`, none are in agent-43's rev5 manifest, and none were in agent-49's all-73 run (its all-73 table matches my all73 run with only RageReaction+OpeningIntro added).

### 2. M1Massage.cs dropped constructor — confirmed, fix variants verified

- Owner tam22 blob `origin/agent-57/tam22:taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/M1Massage.cs` = sha256 `31a0a173…94fa4`, 17,396 B, 644 lines, git blob `9227d15e`. It declares `private readonly List<M1Action> actions;` (line 125) and `private readonly bool[] undressPushed;` (line 137) with no initializers and no constructor; `actions` is only read/`Add`ed (line 263 `foreach`, line 627 `actions.Add` in `LoadTable()` reached from `Awake()`), and `undressPushed` indexed at lines 225-226/467. Roslyn reports 0 errors and 0 active markers, so compile metrics cannot catch it; on device this is a `NullReferenceException` on `actions.Add` / `undressPushed[1]`.
- Baseline evidence: `C:\taming\raw388\M1Massage.cs` lines 1947-1953 and `C:\taming\ilspy_all\M1Massage.cs` lines 1968-1975 (`M1Massage()`: `actions = new List<M1Action>(); undressPushed = new bool[2]; base._ctor()`), matching agent-42's finding JSON.
- **a49 fix** (committed `origin/agent-49/help-tam24:taming/tam24/helpers/agent-49/fixes/M1Massage.cs`, blob `abc2db99`): sha256 `1d0a855d926898ebf2f103a2281c29ef65a07162ac829d3ce02596d4a5849259`, 17,552 B, 643 lines, LF; restores inline initializers. Solo compile: 12849→12748 errors (-101 = target 101→0), files with errors 111→110, zero-error 277→278, true zero+0mk 271→272, markers 23496→23255 (-241), hard 0, non-target delta 0, conserved True. Diff vs owner: 2 lines changed (+156 B with comments).
- **a42 suggested explicit-ctor variant** (reconstructed by applying `M1Massage_ctor_init.diff` to the owner blob): LF sha256 `e8dac9733f033157a8d8be030120907b5604517dd9da42ad57deab2761d414a5`, 17,489 B; CRLF variant sha256 `63a1247e2b4db804fec68acb0b36454189a674fedb8fa100ef42d8103267d032` matching the sha recorded in agent-42's `evidence/m1massage_ctor_bug.json`. Solo compile: identical 12748e/110f/278 zero/272 true/23255 mk; hard 0.
- Both fixes therefore restore the same runtime behavior with identical Roslyn results; the addendum adopts a49's committed inline-initializer blob.
- Difference between the two fixes is style only (inline field initializers vs explicit `public M1Massage()` constructor); both initialize `actions` and `undressPushed` before any use.

### 3. agent-43 rev5 candidate audit (matches its evidence, incomplete content)

- Materialized `origin/agent-43/help-tam24:taming/wave3/candidate` (542 files; overlay 537 entries / 4,811,369 B). Its 343 Assembly-CSharp `.cs` files compiled in the baseline context give 6612e/40f/348 zero/342 true/12607 mk/0 hard — an exact reproduction of agent-43's `compile_after.json`/`verification.json`; 71/71 owner wave-3 targets are 0e/0mk. Conservation exact (target -6182e/-10889mk; non-target -55e/0mk; 0 regressions).
- Caveat: of the 343 candidate Assembly-CSharp files, only 340 are clean; the other 3 (`ActionEntryButton.cs` 124e/187mk, `Reception/Controllers/CommandExecutor.cs` 422e/1476mk, `WRMY/Lobby/HStatusPage.cs` 212e/412mk) are `tam12-markers` overlay entries whose sha256 equals the baseline blob (carry-over entries from the tam12 candidate base), not wave-3 regressions. They are listed in agent-43's own blockers.
- Defects for a final candidate: (a) `M1Massage.cs` is the buggy owner blob `31a0a173` (17,396 B), not the fixed file; (b) `OptionButtons.cs`, `RageReaction.cs`, `WRMY/Opening/OpeningIntro.cs` are absent from the overlay/manifest. Both are remedied by the rev6 addendum.
- `cand_a43_patched` (rev5 + M1Massage fix + 3 late overrides) compiles to 6256e/37f/351/345/11917mk/0 hard — identical to `all74_fixed` (346 targets, 343 clean; same 3 tam12-markers entries remain).

### 4. All-74 merged audit, conservation, blockers

- Target set: 71 owner overrides (tam15 3, tam16 1, tam17 2, tam20 6, tam21 2, tam22 24, tam23 33) + 3 helper-only + M1Massage fixed = 74 files with 0e/0mk/0 hard each in the merged tree.
- Delta conservation: errors 12849→6256 (`-6593`): target `-6546`, non-target `-47`, conserved True. Markers 23496→11917 (`-11579`): target `-11579`, non-target `0`, conserved True. Hard markers 0→0, conserved True. Error/marker/hard regressions in non-target files: 0.
- Non-target improvements (-47e, 0 markers): `ArinRequest.cs` 387→385 (-2), `FaceController.cs` 147→145 (-2), `LockerMiniGame/ArinLobbyFlow.cs` 84→74 (-10), `MassageTutorial.cs` 420→402 (-18), `PartCondition.cs` 118→105 (-13), `SleepCutController.cs` 248→246 (-2). All are cross-file accessibility/type-shape improvements from wave-3 overrides (the same 6 files and -55 total appear in a43's all-71 run minus RageReaction -9 and PartCondition's extra -1 from the RageReaction override).
- Remaining after rev6: 43 unresolved files = 37 error files (6256 errors) + 6 marker-only zero-error files (36 markers: `Cpp2ILHelpers.cs` 1, `PCManager.cs` 2, `TouchEffectTable.cs` 8, `TouchPermissionTable.cs` 5, `TouchPoseTable.cs` 17, `TMP_PhoneNumberValidator.cs` 3). Top 12 by merged errors: `CommandExecutor` 422/1476, `MassageTutorial` 402/639, `ArinRequest` 385/873, `ExpressionResolver` 288/543, `BuyFullVersionMenu` 269/395, `TooltipPanel` 248/440, `SleepCutController` 246/391, `VoiceReferenceReel` 230/310, `LockerGameManager` 217/536, `ResultPanel` 216/338, `HStatusPage` 212/412, `TimeSlotCard` 203/311.
- Resolved vs rev5: `RageReaction.cs` (150/278), `WRMY/Opening/OpeningIntro.cs` (112/237), `OptionButtons.cs` (93/175); `PartCondition.cs` also drops 106→105 due to the RageReaction override. Full list in `evidence/blockers_all74.json`.
- Known incomplete/blocked areas not fixed here: tam18's 5 documented IL-loss blockers (`BuyFullVersionMenu`, `SleepCutController`, `TooltipPanel`, `VoiceReferenceReel`, `LockerGameManager`); tam19's 6 files open because its "done" delivery contains 0 overrides/no blockers.json/stub report (`ResultPanel`, `HStatusPage`, `TimeSlotCard`, `ArinMood`, `ProfileArinLook`, `S1Massage`); tam22's 4 still-undelivered files (`SMMassage.cs` 109/174, `UIManager.cs` 103/169, `ArinLobbyFlow.cs` 74/146 after a 10e cascade reduction from the merged tree, `PlayerActionSequencer.cs` 59/209); 3 rejected fake-clean tam23 candidates (still at baseline: `MeasureBody` 4/72, `DanaArmSelector` 4/59, `GuestDebugUI` 5/20). No unverifiable/regressing override was accepted; no owner override was quarantined in this slice (71/71 owner targets verified clean).
- `NotSupportedException` appears 40 times across 14 owner overrides; spot-checked all: every occurrence is `IEnumerator.Reset()`/iterator `Dispose()` boilerplate (also present in the baseline/raw388 lifted code, e.g. `ActionOrderManager` 6/6, `DemoShowcase` 7 vs 14 baseline, `OpeningStageScript` 22 documented HYPOTHESIS lines), not a fake-clean stub. All 74 targets have 0 hard markers and the merged tree has 0 hard markers.

### 5. Cross-checks

- My fresh all-71 run matches agent-43's rev5 compile and agent-49's all-71-fixed run: 6612e/40f/348 zero/342 true/12607mk.
- My all-73-fixed run matches agent-49's published table exactly: 6349e/38f/350 zero/344 true/12092mk.
- My `cand_a43_asis` matches agent-43's `compile_after.json` exactly (6612/40/348/342/12607); rev5 manifest raw sha256 `9fc9fb8472ab85d602a332b4bb6a90c85991c6c5f66ee1f147a75ce5afded5dc` (126,996 B) is recorded as the addendum base.
- Metric note: raw `compile_real.py` reports 275 (baseline) / 276 (solo fixed) `files_zero_error_zero_markers` because csc error keys are cwd-relative with backslashes while marker keys are tree-relative posix; normalizing keys gives the true 271 baseline → 272 solo (277 zero-error minus 6 marker-only files). All figures in this report and evidence are normalized; a43/a49 already use the normalized 271 baseline.

## Changes

Added on branch `agent-45/help-tam24` only (no changes to main, board files, owner branches or MDRG):

- `reports/helpers/tam24-agent-45.md` — this report.
- `taming/tam24/helpers/agent-45/README.md` — slice scope, results table, reproduce commands.
- `taming/tam24/helpers/agent-45/candidate_addendum/` — rev6 addendum to agent-43's wave-3 candidate:
  - `taming-overrides/manifest.json` — `overlay_revision: 6`, 540 entries, 4,899,021 B, sha256 `d71c358a…72d96`; wave3 overrides_count 74; adds sources `tam20-helper-a42`, `tam22-helper-a53`, `tam22-helper-a55` and notes; only 4 file entries differ from rev5 (M1Massage replaced; 3 added).
  - `taming-overrides/Assets/Scripts/Assembly-CSharp/M1Massage.cs` — sha256 `1d0a855d…49259` (17,552 B, a49 committed fix, LF).
  - `taming-overrides/Assets/Scripts/Assembly-CSharp/OptionButtons.cs` — sha256 `f2b2c0db…22250` (29,438 B).
  - `taming-overrides/Assets/Scripts/Assembly-CSharp/RageReaction.cs` — sha256 `83b9d677…98a19` (26,195 B).
  - `taming-overrides/Assets/Scripts/Assembly-CSharp/WRMY/Opening/OpeningIntro.cs` — sha256 `a20e28e4…ef91cb` (31,863 B).
  - `addendum_changes.json` — base manifest sha, new manifest sha/bytes, per-file shas, change list.
  - `apply_addendum.py` — copies the 5 files into a candidate dir and validates all 540 manifest entries (`--check-only` supported); returns PASS on a fresh rev5 materialization.
- `taming/tam24/helpers/agent-45/evidence/` — normalized compile data and checks:
  - `norm_compile_before.json`, `norm_solo_{RageReaction,WRMY_Opening_OpeningIntro,OptionButtons,M1Massage_fix}.json`, `norm_all71_owner.json`, `norm_all73_fixed.json`, `norm_all74_fixed.json`, `norm_cand_a43_asis.json`, `norm_cand_a43_patched.json`
  - `verification_*.json` (per-run targets, regressions, conservation) + `verification_summary.json` + `late_target_deltas.json`
  - `late_audit_manifest.json` (all 71 owner + 3 late + M1 owner/fix blob stats: sha256, bytes, lines, markers, HYPOTHESIS counts, forbidden-token scan)
  - `m1massage_fix_variants.json`, `solo_M1Massage_a42fix.json`
  - `blockers_all74.json`, `addendum_validation.json`
  - (Full csc logs are kept locally at `C:\dgps4-a45\work\tam24_m45\evidence\*.log` / `.log.gz`; the repo `.gitignore` excludes `*.gz`, so they are not committed and can be regenerated with `audit_late.py`.)
- `taming/tam24/helpers/agent-45/tools/` — `audit_late.py`, `postprocess.py`, `make_addendum.py`, `gzlogs.py`, `m1_variant.py`, `a42_norm.py`.

## Verification

Environment: Windows RDP a45, Python 3.12.10, `dotnet --version` on PATH = `11.0.101`; compiles use the explicit csc from SDK 10.0.405 (`C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll`), `csc.dll -version` → `5.9.0-1.26570.119 (13555f31c663b9fca05fc48a172e8be68c334d5c)`, 271 refs (`C:\taming\unityrefs\refs2`), `compile_real.py` sha256 `511469e61e98c1c59e2d1377cae1e7147dbe8ba71ffc3d64b1d504a3aeb0fe7a`.

Commands run (from `C:\dgps4-a45`):

```powershell
python C:\dgps4-a45\work\tam24_m45\audit_late.py
# baseline + 4 solos + all71/all73/all74 + cand_a43_asis/cand_a43_patched (11 compiles, ~7-9 s each)
python C:\dgps4-a45\work\tam24_m45\postprocess.py
python C:\dgps4-a45\work\tam24_m45\make_addendum.py
python C:\dgps4-a45\work\tam24_m45\m1_variant.py
python C:\dgps4-a45\work\tam24_m45\a42_norm.py
python C:\dgps4-a45\repo\taming\tam24\helpers\agent-45\candidate_addendum\apply_addendum.py `
  --candidate C:\dgps4-a45\work\tam24_m45\rev5_fresh
```

Observed outputs:

- `compile_before`: rc=1, sources=388, refs=271, errors=12849, files_with_errors=111, files_zero_error=277, raw zero+0mk=275 → normalized true 271, markers=23496, hard=0; per-code top CS0030 6795, CS1061 1463, CS0019 1235, CS0266 769, CS0037 685, CS0122 680.
- solos: `solo_RageReaction` 12689e (-160; target -159/-278mk, non-target -1/0), `solo_WRMY_Opening_OpeningIntro` 12737e (-112; target -112/-237mk), `solo_OptionButtons` 12756e (-93; target -93/-175mk), `solo_M1Massage_fix` 12748e (-101; target -101/-241mk). Each: 110 error files, 278 zero-error, 272 true zero+0mk, 0 regressions, hard 0, conserved True.
- `all71_owner`: 12849→6612 (-6237), f 111→40, zero 277→348, true 271→342, mk 23496→12607 (-10889), target dE -6182 / dM -10889, non-target dE -55 / dM 0, clean 71/71, reg 0, conserved True.
- `all73_fixed`: 12849→6349 (-6500), f 111→38, zero 277→350, true 271→344, mk 23496→12092 (-11404), target dE -6453 / dM -11404, non-target dE -47 / dM 0, clean 73/73, reg 0, conserved True.
- `all74_fixed`: 12849→6256 (-6593), f 111→37, zero 277→351, true 271→345, mk 23496→11917 (-11579), target dE -6546 / dM -11579, non-target dE -47 / dM 0, clean 74/74, reg 0, conserved True.
- `cand_a43_asis`: 6612/40/348/342/12607, 343 targets (340 clean; 3 tam12-markers baseline-identical entries remain), conserved, 0 regressions.
- `cand_a43_patched`: 6256/37/351/345/11917, 346 targets (343 clean; same 3), conserved, 0 regressions.
- `m1_variant.py`: a42-style LF variant sha256 `e8dac973…414a5` (17,489 B), CRLF sha `63a1247e…d032` (matches a42 evidence), compile rc=0 stdout `{"rc": 1, "sources": 388, "refs": 271, "errors": 12748, "files_with_errors": 110, "files_zero_error": 278, "files_zero_error_zero_markers": 276}` (raw artifact; normalized true 272), markers 23255.
- a49 committed-fix CRLF equivalent: LF blob 17,552 B sha256 `1d0a855d…49259`; LF→CRLF conversion is 18,195 B sha256 `629edad9…8f59`, exactly the value in a49's README/report/evidence. Content diff vs owner is only the 2 initializer lines.
- `make_addendum.py`: blockers all74 `{"files_remaining": 43, "error_files": 37, "errors": 6256, "marker_only_zero_error_files": 6, "marker_only_markers": 36, "markers_total": 11917, "hard_markers_total": 0, "files_zero_error": 351, "files_zero_error_zero_markers_true": 345}`; resolved vs rev5 3 files; changed counts vs rev5 `PartCondition.cs 106→105`; materialized candidate 545 files, overlay entries 540, overlay files on disk 543 (entries on disk 540, extras `README.md`, `deletions.json`), manifest mismatches 0; Assembly-CSharp candidate vs compiled `cand_a43_patched` tree: 346 files, diffs 0.
- `apply_addendum.py --candidate rev5_fresh`: `{"overlay_revision": 6, "wave3_overrides_count": 74, "manifest_entries": 540, "missing": [], "mismatches": [], "PASS": true}`.
- `candidate_addendum/taming-overrides/manifest.json`: 133,371 B, sha256 `d71c358a1029566fabc9c65e8f35a3c2f232760f4b8aacdf7fa55e1581172d96`; summary `{"files": 540, "bytes": 4899021, "add": 95, "replace": 445, "deletions": 6, "wave2_base_files": 447, "wave3_changed_vs_tam12_base": 100}`; diff vs rev5 manifest: exactly 3 added paths + 1 replaced (`M1Massage.cs` `31a0a173…` → `1d0a855d…`).
- Committed helper directory totals: 40 files, 956,604 B (~0.96 MB) plus this 23 KB report; full csc logs (~24 MB raw / ~1.1 MB gzipped) remain local in `work\tam24_m45\evidence\` and are gitignored (`*.gz`).

Failures/limits encountered: the local `fleet-talk.py`/`git fetch` network path is slow (>120 s); no compile or validation failed. Raw `compile_real.py` zero+0mk count is unreliable on nested paths without key normalization (documented and corrected).

## Handoff / Next steps

1. **tam24 owner (agent-41) / integrator:** use the rev6 addendum over agent-43's rev5 candidate, or use my all-74 result; do not ship rev5 as-is. Apply with `python taming/tam24/helpers/agent-45/candidate_addendum/apply_addendum.py --candidate <wave3 candidate>` (expect `PASS: true`, overlay_revision 6, 540 entries). Final candidate must have `M1Massage.cs` sha256 `1d0a855d…49259` (not `31a0a173…94fa4`) and include `OptionButtons.cs`, `RageReaction.cs`, `WRMY/Opening/OpeningIntro.cs`. Its merged compile must be 6256e/37f/351 zero/345 true/11917mk/0 hard, and blockers 43 (37 error + 6 marker-only).
2. **agent-43:** update `taming/wave3/candidate` + `evidence` to rev6 (or fold the 4 files + manifest changes); its rev5 numerical evidence otherwise reproduces exactly. Its pushlist of 97 files vs `agent-38/tam12` @ `83a54ad0` becomes 100 files (93 added + 7 modified) with rev6; `M1Massage.cs` was already in the 97 and is replaced in place.
3. **agent-49 / agent-42:** correct the recorded M1Massage fix hash to the committed blob sha256 `1d0a855d…49259` (17,552 B LF) and note `629edad9…8f59` (18,195 B) is its CRLF equivalent; agent-42's `63a1247e…d032` is the CRLF equivalent of its explicit-ctor variant (`e8dac973…414a5` LF). Both fix variants compile identically; choose one for the final overlay (this addendum uses a49's committed blob).
4. **Owner branches (agent-59/tam20, agent-57/tam22):** cherry-pick the helper-only canonical overrides (`RageReaction.cs`, `OpeningIntro.cs`, `OptionButtons.cs`) and the M1Massage fix so rebuilds from owner branches do not regress to the buggy blob or drop the 3 files.
5. **Re-dispatch / remaining work:** tam19's 6 cluster-E files need re-dispatch (its branch has 0 overrides and a stub report); tam22's 4 undelivered files remain (`SMMassage.cs` 109/174, `UIManager.cs` 103/169, `ArinLobbyFlow.cs` 74/146, `PlayerActionSequencer.cs` 59/209); tam18's 5 IL-loss blockers remain transparently blocked; 3 rejected tam23 fake-clean candidates must not be merged. Top remaining error files are listed in `evidence/blockers_all74.json`.
6. **Reproduce:** restore `C:\taming` from `agent-53:C:/taming/taming_full.tgz`, then run the command block under Verification. Normalized JSON evidence, addendum, scripts and manifest are committed under `taming/tam24/helpers/agent-45/`; full csc logs are local/gitignored and regenerated by `audit_late.py`.
