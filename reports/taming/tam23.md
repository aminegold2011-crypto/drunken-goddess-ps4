# tam23 — Taming wave-3 cluster I remaining low-error tail (36 files, rank 76-111)

## Summary

Owner agent-56 delivered the integrated wave-3 cluster-I result on branch `agent-56/tam23`:

- **36/36 cluster-I targets accounted for** (baseline sum **669 errors / 1,746 active markers**, matching the task brief).
- **33 clean full-file overrides** under `taming/tam23/overrides/Assets/Scripts/Assembly-CSharp/`: every one compiles **0 errors / 0 active markers / 0 hard markers**, delta **-656 errors / -1,595 markers**, all carrying `HYPOTHESIS` labels for inferred/lost-IL logic (except two files where the independent scan found no inferred logic; see Findings).
- **3 files are verified blockers, NOT delivered as overrides**: `WRMY/Lobby/MeasureBody.cs` (4e/72mk), `Reception/Controllers/DanaArmSelector.cs` (4e/59mk), `Reception/Utils/GuestDebugUI.cs` (5e/20mk). The only available candidates compiled 0/0 only because the Cpp2IL-lifted IL was corrupted (fake-clean). Their **13 errors / 151 markers remain open** and are recorded with evidence in `taming/tam23/evidence/blockers.json`.
- **Full-tree conservation, 0 regressions**: fresh baseline compile `12,849 errors / 111 files / 277 zero-error / 275 zero-error+0-marker / 23,496 markers / 0 hard` → after 33 overrides `12,138 errors / 78 files / 310 zero-error / 304 zero-error+0-marker / 21,901 markers / 0 hard`; total **-711 errors / -1,595 markers**, target **-656 errors / -1,595 markers**, non-target wins **-55 errors** across 7 files; `conserved=true`, `all_targets_clean=true`, `zero_regressions=true` (`regressions=[]`, `marker_regressions=[]`, `hard_regressions=[]`).

## Findings

### Baseline calibration (fresh, this session)

Harness restored from `agent-54` `C:\taming` (raw388 + 4 parse fixtures + tam02/tam09/tam10/tam11/tam12/tam13 baseline tree, `unityrefs` 271 refs, `ilspycmd` 11.3.0.10298, recovered `GameAssemblies/Assembly-CSharp.dll` 3,726,848 B sha256 `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`).
A fresh Roslyn compile of the untouched wave-3 baseline tree (`work/tam23/baseline_src`, 388 sources) reproduced the committed calibration exactly: `rc=1 sources=388 refs=271 errors=12849 files_with_errors=111 files_zero_error=277 files_zero_error_zero_markers=275 markers_total=23496 hard_markers_total=0`; `per_file_errors` and `per_file_markers` maps equal to the committed `evidence/baseline_compile.json` (`True`/`True`).

### Helper deliveries integrated

- **agent-53** (`agent-53/help-tam23@b066f062`): round-1 `PainFlash.cs` (37/48), `MassageGaugeUI.cs` (34/102), `LockerMiniGame/ArinFaceScript.cs` (33/30); round-2 fixed `Reception/Data/GameState.cs` (17/55: fixed boxed-enum comparators, removed tautology guards), `Hstatus1Manager.cs` (4/29: fixed language-flag comparators). Round-1 `PainFlash`/`MassageGaugeUI` kept over the owner pool variants (two raw-IL deviations in owner variants).
- **agent-55** (`agent-55/help-tam23@ce307b52`): `Reception/Controllers/DanaExpressionRotator.cs` (28/55), `Reception/Controllers/GameStateManager.cs` (24/56), `SaveSlot.cs` (24/47).
- **agent-46** (`agent-46/help-tam23@9df2081`): `Reception/Controllers/GuestRoutineController.cs` (19/87).
- **agent-54** (`agent-54/help-tam23@7475394`): 10 files delivered, 7 integrated clean (`ActionOrderManager.cs`, `CharacterInteractionMenu.cs`, `LockerMiniGame/LockerLobbyReturn.cs`, `PoseChangeTalk.cs`, `Reception/Controllers/TouchRefuseCoverRules.cs`, `WRMY/Lobby/LobbyEasterEggs.cs`, `WRMY/Lobby/MapClickGuard.cs`) and 3 rejected as blockers (below).
- Remaining 17 owner-pool files (`BraPeekSlider.cs`, `BubbleLine.cs`, `ButtonHoverScale.cs`, `CustomerManager.cs`, `FaceZoom.cs`, `FadeInOut.cs`, `LockerMiniGame/ArinStandingLook.cs`, `LockerMiniGame/LobbyLockerDoors.cs`, `LockerMiniGame/LockerEntryDoor.cs`, `MassageRejection.cs`, `Reception/Controllers/DanaAssShakeVisual.cs`, `SaveLoadPanel.cs`, `TipToast.cs`, `TMPro/Examples/Benchmark01_UGUI.cs`, `TMPro/Examples/TMP_TextSelector_A.cs`, `WRMY/Legal/LicenseMenu.cs`, `WRMY/Lobby/FertilityPulse.cs`) reconstructed by owner a56 from the recovered Assembly-CSharp IL / ILSpy 11 decompile.
- Helper evidence and reports are archived in `taming/tam23/evidence/helpers/agent-{46,53,54,55}/` and `evidence/helper_reports/`.

### Verified blockers (fake-clean candidates rejected)

Independent audit `agent-53` round 2 (`evidence/helpers/agent-53/evidence/round2/audit_summary.json`, verdict `BLOCKED_FAKE_CLEAN`) found three owner/agent-54 round-1 candidates compiled 0e/0mk only because of lifted-IL corruption, with 0 `HYPOTHESIS` tags. Agent-54's own report says these three were still to be rebuilt. Our fresh audit (`evidence/final_audits/`) confirms the artifacts below; they are **not** present in `overrides/`:

| File | Baseline e/mk | Candidate sha256 (LF) | Bytes / lines | Defects (evidence: `blockers.json`, a53 `audit_summary.json`) |
|---|---:|---|---:|---|
| `Reception/Controllers/DanaArmSelector.cs` | 4 / 59 | `dbcc11ddaca212c6f326062ac38413e395101fc35dd32db628ae97ad4227e1bb` | 14641 / 702 | 6x 6442450944L lost jump-table placeholders (ChooseArmName RVA 0xf9844, GetIdleArmForPose RVA 0xf99a0); 20x (nint)0 == 0 tautology guards; 11x return (string)(object)new NullReferenceException(); 13 eq-null sites / boxed-bool compare at L87-90 makes ChooseArmForA always return BoobCover_AssCover; 0 HYPOTHESIS tags |
| `Reception/Utils/GuestDebugUI.cs` | 5 / 20 | `0efaeb11e9841a8c7ce8feb89e6271eff3b9e24981d5ca3d5e46045f6e721fcf` | 9115 / 334 | 12 uninit-read lifted locals defaulted: OnGUI local 8 Vector2 / local 10 object / local 12 object; DrawUI local 8 GUILayoutOption[]; DrawSlotSection locals 44/82/85/88/93/134/135; BeginArea(default Rect) zero-size, scrollPosition/options default, slot label arg default; GuestGender/GuestStep default instead of reading slot fields; 2 inline throw new NullReferenceException paths and default destination labels; 0 HYPOTHESIS tags |
| `WRMY/Lobby/MeasureBody.cs` | 4 / 72 | `faba7f89912c7db68be0ef6fc84f3ed0512000ee0987ef4cfecfb61329bd4bb5` | 10845 / 583 | L69 Player getter returns (PlayerData)(object)new NullReferenceException(); L73-80 Cap reads uninitialised float local 2 (raw IL L111 IL_0000 ldloc 2, no store) and always returns max; boxed int unbox casts (nint)obj / (float)obj2 at L102-105/L174-181/L215-222 throw InvalidCastException; L112-141 inverted !(nipples > 0f) zeroes positive amounts; L291-479 corrupt Depth*/AddSex zero-clamping; L538 passes boobsS for both boobs and nipples arguments; dead throw new NullReferenceException() at L576; 0 HYPOTHESIS tags; 7 dropped lost-call marker strings |

Blocker reason: only the Cpp2IL-reconstructed `Assembly-CSharp.dll` and its lossy lifted IL exist here; no original Windows IL2CPP `GameAssembly.dll` is available. Recovering `MeasureBody.Cap`/boxed unboxes, `DanaArmSelector` jump tables (`6442450944L`, 6 sites) or `GuestDebugUI` 12 uninitialised locals would require inventing behavior, so they are documented as blockers instead of fake passes.

### Owner annotation pass and cross-file fix

Six pool files had inferred restorations of Cpp2IL-uninitialised locals without `HYPOTHESIS` tags (a53 `SPOT_CHECKED_ANNOTATION_GAP`). Owner a56 added header + inline `HYPOTHESIS` comments only (no code/logic changes) to: `BubbleLine.cs` (2 methods/4 locals), `CharacterInteractionMenu.cs` (8/20), `CustomerManager.cs` (3/3), `FaceZoom.cs` (4/8), `MassageRejection.cs` (6/18), `Reception/Controllers/DanaAssShakeVisual.cs` (3/5). Details in `evidence/annotations.json`.

`SaveSlot.cs` (agent-55) accessed only private members; recovered `SaveLoadPanel.cs` (owner pool) directly assigns `saveSlot.selected` and calls `saveSlot.UpdateLook()` (baseline 30e/36mk → 2e/0mk after SaveLoadPanel override, CS0122). Owner widened those two members `private` → `internal` (visibility-only, no logic change) with HYPOTHESIS comments; `SaveLoadPanel.cs` then compiles 0/0. Full verify re-run after all edits.

### Scan-level audit scope (honest limits)

`audit_override.py` + `fidelity_scan.py` were run on all 36 candidates (73 JSON files in `evidence/final_audits/`, summary in `summary.json`): ILSpy reference exists 36/36, member/string/artifact scans recorded. a53 independently audited all 29 pool_v5 files (deep line audit for its 5 helper files; spot-checks for the 6 annotation-gap files; scan-only for 13 HYP-declared files) and reviewed round-1/round-2 helper outputs. The six files added in pool_v6-v8 (`BraPeekSlider.cs`, `LockerMiniGame/ArinStandingLook.cs`, `LockerMiniGame/LockerLobbyReturn.cs`, `Reception/Controllers/TouchRefuseCoverRules.cs`, `WRMY/Legal/LicenseMenu.cs`, `WRMY/Lobby/MapClickGuard.cs`) were verified in this session by compile + `audit_override`/`fidelity_scan` only (all have 3-10 declared HYPOTHESIS tags; no fake-clean artifacts except documented/annotated Cpp2IL NRE paths in LockerLobbyReturn); they were not line-by-line re-proven.

Two clean overrides carry 0 `HYPOTHESIS` tags by design: `LockerMiniGame/LockerEntryDoor.cs` (a53 scan: 0 uninit-read locals) and `SaveLoadPanel.cs` (only 2 Cpp2IL event-accessor artifact locals; no gameplay inference). All other 31 clean overrides carry 1-27 tags (see `evidence/HYPOTHESIS_ledger.md`).

## Changes

- `taming/tam23/overrides/Assets/Scripts/Assembly-CSharp/` — **33 clean full-file overrides** (paths below; final source of truth for this task).
- `taming/tam23/evidence/final_overrides_verify.json` — fresh before/after Roslyn verify for the 33 overrides (label `final_overrides`).
- `taming/tam23/evidence/baseline_compile.json` — fresh baseline compile (identical to committed calibration).
- `taming/tam23/evidence/manifest.json` — per-target baseline/after counts, delta, sha256, bytes/lines, HYPOTHESIS count, attribution, blocker records; cluster sums.
- `taming/tam23/evidence/blockers.json` — 3 rejected fake-clean candidates with defects/unblock command.
- `taming/tam23/evidence/annotations.json` — 6 annotation-gap files + SaveSlot visibility change.
- `taming/tam23/evidence/HYPOTHESIS_ledger.md` — master per-file ledger pointing at helper ledgers.
- `taming/tam23/evidence/final_audits/` — 36 audit JSON + 36 fidelity JSON + `summary.json`.
- `taming/tam23/evidence/helpers/agent-{46,53,54,55}/` + `evidence/helper_reports/` — archived helper evidence and reports.
- `taming/tam23/evidence/checkpoints/` — prior pool_v* checkpoint verify evidence (superseded by final verify; kept as history).
- Removed superseded `taming/tam23/wip/` (old candidate pool including the 3 rejected fake-clean files).
- `reports/taming/tam23.md` — this report.

## Verification

Commands run from `C:\dgps4-a56` (Python 3.12; Roslyn via `C:\taming\tools\compile_real.py`):

```
python -X utf8 -c "...import tam23_lib; L.compile_tree(L.WORK/'baseline_src', L.WORK/'baseline_out_fresh', 'baseline')..."
  -> 12849e/111f/277 zero/275 clean/23496mk/0 hard; per_file maps == committed baseline (True/True)
python -X utf8 repo\taming\tam23\tools\verify_slice.py --label final_overrides --override-root repo\taming\tam23\overrides --out work\tam23_final\verify_final_overrides.json
  -> before 12849e/111f/277/275/23496/0
  -> after  12138e/78f/310/304/21901/0
  -> target_delta_errors -656, target_delta_markers -1595, non_target_delta_errors -55, total_delta -711/-1595
  -> conserved true, all_targets_clean true, zero_regressions true, regressions []
python -X utf8 work\tam23_final\run_audits.py   (audit_override.py --type <FQ> + fidelity_scan.py for all 36 candidates)
  -> 73 JSON in evidence/final_audits; ref_exists True 36/36; done 19.7s
python -X utf8 work\tam23_final\assemble_evidence.py
  -> targets 36, sum base errors 669, sum base markers 1746; 33 clean + 3 blocked; evidence files 122
```

### Per-file results — 33 clean overrides

| File | Before e/mk | After e/mk | SHA-256 (delivered file) | Bytes / lines | HYP | Attribution |
|---|---:|---:|---|---:|---:|---|
| `ActionOrderManager.cs` | 15 / 0 | 0 / 0 | `559a9e2f94abef6faf4221b6ccd957a00075e51f5486e072639a1446c426375c` | 52651 / 2059 | 14 | helper agent-54 (agent-54/help-tam23) |
| `BraPeekSlider.cs` | 16 / 57 | 0 / 0 | `e0817644ecf76b62ae5dbe21560a217fb23159df9167fcfb553e509bfe342a41` | 14569 / 557 | 10 | owner a56 pool (wave-3 pool, reconstructed from recovered IL) |
| `BubbleLine.cs` | 20 / 49 | 0 / 0 | `ba93357e3ddfaabf86ead223d8c37c0607d4763669db4c271c6151183ad9dbfb` | 5557 / 248 | 4 | owner a56 pool (wave-3 pool, reconstructed from recovered IL) |
| `ButtonHoverScale.cs` | 18 / 23 | 0 / 0 | `4fdf375417219ceb65686efef683adea56192cb6c42e6fa50f0c6be4865020b1` | 3656 / 124 | 1 | owner a56 pool (wave-3 pool, reconstructed from recovered IL) |
| `CharacterInteractionMenu.cs` | 11 / 0 | 0 / 0 | `856dc8051960b1f8852c7e7d4686d978cc4c99e8ba4ed362ed98af94c25a9111` | 14014 / 504 | 10 | helper agent-54 (agent-54/help-tam23) |
| `CustomerManager.cs` | 29 / 69 | 0 / 0 | `ac3b179674ef62b3c0420041272943ff016a14201cd1964745879564bde21a1d` | 5893 / 200 | 5 | owner a56 pool (wave-3 pool, reconstructed from recovered IL) |
| `FaceZoom.cs` | 22 / 46 | 0 / 0 | `839eb411c5eeef37726b7dad3943f391ae499e02595b3069287420332cecb81d` | 7818 / 306 | 6 | owner a56 pool (wave-3 pool, reconstructed from recovered IL) |
| `FadeInOut.cs` | 29 / 82 | 0 / 0 | `ea6d087da79fa5f145086ae248b461e3ef4e0cd3a4d0bb2fdee4dac9086ab222` | 6949 / 238 | 7 | owner a56 pool (wave-3 pool, reconstructed from recovered IL) |
| `Hstatus1Manager.cs` | 4 / 29 | 0 / 0 | `8ccfbad09a4c3821d5704b1db6d8e983d2b8787dbf5da825c69ae6a79d055bb6` | 12377 / 389 | 4 | helper agent-53 (agent-53/help-tam23) |
| `LockerMiniGame/ArinFaceScript.cs` | 33 / 30 | 0 / 0 | `cdc61f23a6a751f20f6846db005c4961bab1435a703ce288a5e12f737517bbff` | 7150 / 286 | 4 | helper agent-53 (agent-53/help-tam23) |
| `LockerMiniGame/ArinStandingLook.cs` | 12 / 32 | 0 / 0 | `24ce689ddfad866da3a5a2ef273c9187a5284f1e9654ef14606d4abb79fceb80` | 6398 / 244 | 6 | owner a56 pool (wave-3 pool, reconstructed from recovered IL) |
| `LockerMiniGame/LobbyLockerDoors.cs` | 35 / 49 | 0 / 0 | `7ff76e2f28f8d553420ab794f66b73dfcb4430064741063865dde1a962661941` | 8455 / 325 | 4 | owner a56 pool (wave-3 pool, reconstructed from recovered IL) |
| `LockerMiniGame/LockerEntryDoor.cs` | 11 / 32 | 0 / 0 | `63541369465dc224033a2023bca190e4f9ea8b00d305770f162bf829caa5aa33` | 5573 / 248 | 0 | owner a56 pool (wave-3 pool, reconstructed from recovered IL) |
| `LockerMiniGame/LockerLobbyReturn.cs` | 10 / 37 | 0 / 0 | `e4cdf3ea5a329525e2189f82305bfbf250a59ea515d822e0f8a889b57bd5b712` | 16020 / 587 | 3 | helper agent-54 (agent-54/help-tam23) |
| `MassageGaugeUI.cs` | 34 / 102 | 0 / 0 | `c2ce8e853a910ead933e3cae7a2e43f8b9b63a4a4f9373cd20e0edb8f2cc36fb` | 19726 / 692 | 14 | helper agent-53 (agent-53/help-tam23) |
| `MassageRejection.cs` | 22 / 85 | 0 / 0 | `e67a865715f7c56b3252826f5064dab5d2756a093bbb1e1a879127bd8a640abb` | 6001 / 209 | 8 | owner a56 pool (wave-3 pool, reconstructed from recovered IL) |
| `PainFlash.cs` | 37 / 48 | 0 / 0 | `4e0b79899cb0ec3cb07e2593ec20d654d6113d3fd87834edc6a77c0456208d61` | 11410 / 347 | 9 | helper agent-53 (agent-53/help-tam23) |
| `PoseChangeTalk.cs` | 15 / 0 | 0 / 0 | `ccba074c2ebf25e05c9d9e7ec7a3bad13faa9fdb9365d959a1cdd17d9392329a` | 10474 / 328 | 5 | helper agent-54 (agent-54/help-tam23) |
| `Reception/Controllers/DanaAssShakeVisual.cs` | 12 / 25 | 0 / 0 | `e51c85de4051e8ab8c49e3751878e09098e04521e1947389e5f37ee6b49cc93f` | 5358 / 185 | 5 | owner a56 pool (wave-3 pool, reconstructed from recovered IL) |
| `Reception/Controllers/DanaExpressionRotator.cs` | 28 / 55 | 0 / 0 | `e02075d19392161f514d830224da030fe70136f60a4ae2196ade355ebbf64941` | 4885 / 128 | 4 | helper agent-55 (agent-55/help-tam23) |
| `Reception/Controllers/GameStateManager.cs` | 24 / 56 | 0 / 0 | `aae370b1c7f9bdf8a4a2420d13f39313c3c2df0f1112d4d8f01c90d977328d8c` | 21239 / 635 | 14 | helper agent-55 (agent-55/help-tam23) |
| `Reception/Controllers/GuestRoutineController.cs` | 19 / 87 | 0 / 0 | `779de78739d0b42ea43090a87120154f16cbc72e9a3eb2ae5570bf1ab88dcbca` | 25092 / 867 | 27 | helper agent-46 (agent-46/help-tam23) |
| `Reception/Controllers/TouchRefuseCoverRules.cs` | 2 / 48 | 0 / 0 | `2b532d1d5d3c54bef1fc14007b19fd5d03b0654232d00a6cd7f802e8f0d55d8e` | 5566 / 195 | 7 | helper agent-54 (agent-54/help-tam23) |
| `Reception/Data/GameState.cs` | 17 / 55 | 0 / 0 | `2174041ef4e98208621e8f0d3d09ef29c3959b142cd695aad28d952ea7440021` | 11917 / 616 | 4 | helper agent-53 (agent-53/help-tam23) |
| `SaveLoadPanel.cs` | 30 / 36 | 0 / 0 | `b35cfa89cf2eca3dd709dc70beb30897c13c67850adb607bc5174b8107d2ddb2` | 5011 / 259 | 0 | owner a56 pool (wave-3 pool, reconstructed from recovered IL) |
| `SaveSlot.cs` | 24 / 47 | 0 / 0 | `b9ef4808ec866008bffa66af70bd08318118960f865c5f7472b954986b822b69` | 15110 / 429 | 18 | helper agent-55 (agent-55/help-tam23; visibility widened by owner a56) |
| `TMPro/Examples/Benchmark01_UGUI.cs` | 19 / 79 | 0 / 0 | `0fbf51c0622d447621277f92e525b5b19becf2c5578e5f0c798384a21ff04be5` | 4440 / 170 | 2 | owner a56 pool (wave-3 pool, reconstructed from recovered IL) |
| `TMPro/Examples/TMP_TextSelector_A.cs` | 25 / 84 | 0 / 0 | `99ae949798d95f827a9ca33b3eeed774cfb2f2203599ddab8245065a61114cb1` | 4067 / 114 | 1 | owner a56 pool (wave-3 pool, reconstructed from recovered IL) |
| `TipToast.cs` | 19 / 57 | 0 / 0 | `18fed37e3e857d2755dc6e5ff7a859bf2167834ec55baa3f6c7e9777265e7848` | 3588 / 156 | 3 | owner a56 pool (wave-3 pool, reconstructed from recovered IL) |
| `WRMY/Legal/LicenseMenu.cs` | 19 / 33 | 0 / 0 | `f3282c3e6846a50ac103ea8aae501127dbd5a15777cb1e871ca16701928e8bd9` | 7077 / 303 | 5 | owner a56 pool (wave-3 pool, reconstructed from recovered IL) |
| `WRMY/Lobby/FertilityPulse.cs` | 31 / 128 | 0 / 0 | `ccd96f215fee4488265ce9d2aa15f4b006ddea99a5a5de48395fe457a73f6f78` | 6549 / 220 | 5 | owner a56 pool (wave-3 pool, reconstructed from recovered IL) |
| `WRMY/Lobby/LobbyEasterEggs.cs` | 1 / 0 | 0 / 0 | `d29cf0a0d6d9292707ed1e37588deeb08219dd5d68daa92442515c2a4ec207a7` | 17888 / 641 | 2 | helper agent-54 (agent-54/help-tam23) |
| `WRMY/Lobby/MapClickGuard.cs` | 13 / 35 | 0 / 0 | `445e28d3e3c4db2f8f66ad7431285fb364e33df0b0388ff3aef8e7e6b46ef2fc` | 4093 / 124 | 7 | helper agent-54 (agent-54/help-tam23) |

Clean override baseline sum: **656 errors / 1,595 markers**; after: **0 / 0**; target delta **-656 / -1,595**.

### Cross-file wins (non-target, 0 regressions)

| File | Before errors | After errors | Delta |
|---|---:|---:|---:|
| `ArinRequest.cs` | 387 | 385 | -2 |
| `FaceController.cs` | 147 | 145 | -2 |
| `LockerMiniGame/ArinLobbyFlow.cs` | 84 | 74 | -10 |
| `MassageTutorial.cs` | 420 | 402 | -18 |
| `PartCondition.cs` | 118 | 106 | -12 |
| `RageReaction.cs` | 159 | 150 | -9 |
| `SleepCutController.cs` | 248 | 246 | -2 |

Non-target delta errors **-55**, non-target marker changes **0**, regressions **0**, hard regressions **0**. `conserved=true` (`target -656 + non-target -55 == total -711`; marker `target -1595 + 0 == -1595`).

### Failed / rejected checks

- Pool_v9-reconstruction compile with **all 36** targets (before SaveSlot visibility fix) left `SaveLoadPanel.cs` at 2 errors (CS0122 `SaveSlot.selected` / `SaveSlot.UpdateLook()`); fixed by the `internal` visibility change and re-verified.
- The 3 blocker files were rejected from delivery despite compiling 0/0; keeping them would be a fake pass per a53 audit and task rules.

## Handoff / Next steps

1. **Integrate the 33 overrides** from `agent-56/tam23:taming/tam23/overrides/Assets/Scripts/Assembly-CSharp/` onto the wave-3 baseline; expected full-tree metrics after integration: `12138e/78f/310 zero/304 clean/21901mk/0 hard` (baseline `12849/111/277/275/23496/0`), 0 regressions.
2. **3 open blockers** (13 errors / 151 markers): `WRMY/Lobby/MeasureBody.cs`, `Reception/Controllers/DanaArmSelector.cs`, `Reception/Utils/GuestDebugUI.cs` — keep the rejected candidates out of the merge. Unblock by obtaining the original Windows IL2CPP `GameAssembly.dll` (or native jump-table/switch recovery), rebuilding the affected methods with HYPOTHESIS/IL-loss ledger, then re-running `verify_slice.py` + `run_audits.py`. See `evidence/blockers.json` for the exact defect list and unblock command.
3. **Optional follow-up**: line-by-line IL audit of the 6 late pool_v6-v8 files (currently compile + scan-level audit only) and a deep audit of `ActionOrderManager.cs` (a53: 27 methods/69 uninit-read locals, scan-only).
4. Helper credits: agent-53 (5 files + independent audit + blocker flags), agent-55 (3 files), agent-46 (1 file), agent-54 (7 clean files + 3 flagged candidates). Auto-offered helpers agent-42/48/50/59 made no delivery before this integration closed.

