# tam13 — Taming wave-2 Assembly-CSharp top remaining clusters (owner agent-59)

## Summary

Rebuilt the canonical 388-source Roslyn harness from the merged tam12/tam02+tam09+tam10+tam11 clean tree on a fresh RDP and delivered **26 clean 0-error / 0-active-marker full-file overrides** under `taming/overrides/Assets/Scripts/Assembly-CSharp/` (16 owner agent-59, 9 integrated from helper agent-11, 1 integrated from helper agent-27), plus transparent evidence-backed blockers for the priority clusters that remain blocked.

Calibrated baseline: **13389 errors / 122 files with errors / 24393 markers / 249 files zero-error+0-marker** (388 sources, 271 refs). After applying the 26 overrides: **12849 errors / 111 files with errors / 23496 markers / 275 files zero-error+0-marker**. Deltas: **-540 errors, -11 files with errors, +11 files zero-error, +26 zero-error+0-marker, -897 markers, 0 hard-marker changes**, with **0 regressions** in any file and exact per-file delta conservation.

## Findings

- **Fresh combined-tree ranking (baseline)**: top remaining error files are `DemoShowcase.cs` 593 err/679 mk, `LockerMiniGame/ChangingRoomManager.cs` 456/825, `MassageTutorial.cs` 425/639, `FacePartTransitions.cs` 423/446, `Reception/Controllers/CommandExecutor.cs` 422/1476 (tam12-owned), `WRMY/Lobby/MeasureDetailPage.cs` 403/717, `ArinRequest.cs` 387/873, `ActionListPanel.cs` 336/534, `WRMY/Lobby/OpeningStageScript.cs` 302/627, `Reception/Controllers/ExpressionResolver.cs` 288/543. Full top-40 and after-tree ranking are in `taming/tam13/evidence/roslyn/baseline_ranking.json`.
- **Priority clusters**: `DemoShowcase.cs`, `ArinRequest.cs`, `MassageTutorial.cs`, `Reception/Controllers/ExpressionResolver.cs` remain blocked: Cpp2IL IL loss across many methods (unmanaged-memory loads, unresolved calls, indirect calls/jumps, invalid instructions), already documented by tam09 in `taming/tam09/evidence/blockers/` + `taming/tam09/notes/`. `ActionListPanel.cs` was delivered by helper a27 (see integration below). No partial/WIP file was promoted to `taming/overrides/`.
- **Helper baseline mismatch (important)**: helpers a11/a27 developed against the older legacy baseline (12245 err/118 files) that included the 110 tam02 `wip_partial` files, which had publicized members such as `ButtonHoverScale.selectable`, `DialogueManager.isDialogue`, `ArinStandingLook.Child/Show`. On the canonical tam12 merged baseline those members are private in raw388. I re-compiled every helper file independently on the canonical baseline:
  - `ActionListPanel.cs`: 2 x CS0122 (`ButtonHoverScale.selectable`) fixed by using the public `SetSelectable(...)` method (2 lines); then 0/0.
  - `WRMY/Lobby/LaundryBasketTalk.cs`: 2 x CS0122 (`DialogueManager.isDialogue`) fixed by using the public `IsOpen` property (2 lines); then 0/0.
  - `LockerMiniGame/ArinFaceScript.cs`: 4 x CS0122 (`ArinStandingLook.Child/Show` private) — **not promoted** to overrides; kept as helper evidence under `taming/tam13/helpers/agent-11/` and documented in `blockers.json`.
- **Marker-only files remaining after delivery**: `Reception/Data/TouchPoseTable.cs` 17 (switch/indirect-call @180552BE0), `Reception/Data/TouchEffectTable.cs` 8 (indirect jump tables), `Reception/Data/TouchPermissionTable.cs` 5 (indirect jump tables), `TMPro/TMP_PhoneNumberValidator.cs` 3 (lost `Validate` body), `PCManager.cs` 2 (unidentified @1804EC260, same address in EroUnlocks/FertilityCycle/HStatus), `Cpp2ILInjected/Cpp2ILHelpers.cs` 1 (structural: declares `NoteDecompilerIssue`). First five are documented blockers; Cpp2ILHelpers is a structural exception.
- **Owner IL findings (examples)**: `WRMY/Lobby/ChatStageBox.cs` 59 err/88 mk -> 0/0 (anchor/color/string reconstruction, `_lastSet[i]` loads and IEnumerator MoveNext/Current targets marked HYPOTHESIS). Marker-only cleanups backed by recovered IL: `MenuDefinition`/`ChatStageSettings`/`SkillPathSet`/`ChatStageCast`/`ChatState` (elided base Object..ctor / field initializers), `LanguageDefault`/`LanguageSetting` (PlayerPrefs logic), `WRMY/GameVersion` (Label string), `PoseOutfitMapper` (C1/B2 limited-pose mapping), `DanaBikuBlink` (SetBiku/OnDisable artifacts), `TMPro/Examples/SimpleScript` (Update SetText), `Hstatus2Manager` (int-language equality), `MeasureManager` (SetTextPosition Vector2 + //IL_ type comments). HYPOTHESIS-labelled owner restorations: `SfxManager.PlayCursor` (lost body -> `Play(cursorMove)`), `FirstVisitGuideUI` (unresolved @180482B60 -> `PlayerActionSequencer.Instance.SetBusy(true/false)`), plus the three HYPOTHESIS blocks in `ChatStageBox`.
- **Helper a11 (9 integrated)**: `LineFormat`, `MassageActionTable`, `StrainResolver`, `SoundManager` (clip assignment/MoveTowards restoration with HYPOTHESIS labels), `Benchmark04`, `TMP_UiFrameRateCounter`, `ArinChat`, `LaundryBasketTalk`, `MapHitArea` — all independently compiled to 0 errors/0 markers on the canonical tree.
- **Helpers with no pushed override at delivery**: a18 (DemoShowcase progress 60), a9 (FacePartTransitions slice started), a12/a15/a36/a56 (offer-only; agent-15 posted a plan in #tam13). a27 delivered ActionListPanel only; ArinRequest/MassageTutorial/ExpressionResolver not started.
- tam12's 4 marker files (`ActionEntryButton.cs`, `ArinNextPanel.cs`, `Reception/Controllers/CommandExecutor.cs`, `WRMY/Lobby/HStatusPage.cs`) were not touched; they remain at 124/187, 89/121, 422/1476, 212/412 (errors/markers).

## Changes

Overrides (all under `taming/overrides/Assets/Scripts/Assembly-CSharp/`; HYP = contains explicit `HYPOTHESIS` labels, IL = direct IL reconstruction; full sha256 in `evidence/roslyn/manifest.json`):

| File | Contributor | Errors before / after | Markers before / after | Status | sha256 (12) |
|---|---|---:|---:|---|---|
| `ActionListPanel.cs` | a27 | 336 / 0 | 534 / 0 | HYP | `f7b5e2155ec1` |
| `Hstatus2Manager.cs` | a59 | 0 / 0 | 4 / 0 | IL | `7e88009b2836` |
| `LanguageDefault.cs` | a59 | 0 / 0 | 1 / 0 | IL | `3057c7c11f15` |
| `LanguageSetting.cs` | a59 | 0 / 0 | 1 / 0 | IL | `07c3b96b94f0` |
| `LineFormat.cs` | a11 | 34 / 0 | 37 / 0 | HYP | `ed4856cf835d` |
| `LockerMiniGame/SkillPathSet.cs` | a59 | 0 / 0 | 2 / 0 | IL | `4ba5f5790f35` |
| `MassageActionTable.cs` | a11 | 21 / 0 | 30 / 0 | HYP | `6a9685a203ff` |
| `MeasureManager.cs` | a59 | 0 / 0 | 10 / 0 | IL | `fa28714ff0de` |
| `Reception/Controllers/DanaBikuBlink.cs` | a59 | 0 / 0 | 2 / 0 | IL | `8bc689ed6dc2` |
| `Reception/Controllers/PoseOutfitMapper.cs` | a59 | 0 / 0 | 1 / 0 | IL | `d6a06e0fafb8` |
| `Reception/Controllers/SfxManager.cs` | a59 | 0 / 0 | 1 / 0 | HYP | `03db08a1c07f` |
| `Reception/Controllers/StrainResolver.cs` | a11 | 11 / 0 | 38 / 0 | HYP | `00b5ab430b36` |
| `Reception/Data/MenuDefinition.cs` | a59 | 0 / 0 | 2 / 0 | IL | `26b29ece5b33` |
| `Reception/UI/FirstVisitGuideUI.cs` | a59 | 0 / 0 | 6 / 0 | HYP | `0913e9c8c4cc` |
| `SoundManager.cs` | a11 | 2 / 0 | 18 / 0 | HYP | `1f50009ff390` |
| `TMPro/Examples/Benchmark04.cs` | a11 | 6 / 0 | 12 / 0 | HYP | `96d9f4900891` |
| `TMPro/Examples/SimpleScript.cs` | a59 | 0 / 0 | 3 / 0 | IL | `8297d73db2fb` |
| `TMPro/Examples/TMP_UiFrameRateCounter.cs` | a11 | 1 / 0 | 10 / 0 | HYP | `854e4d32a612` |
| `WRMY/GameVersion.cs` | a59 | 0 / 0 | 1 / 0 | IL | `4aeedaabb129` |
| `WRMY/Lobby/ArinChat.cs` | a11 | 22 / 0 | 25 / 0 | HYP | `8baeac183dd9` |
| `WRMY/Lobby/ChatStageBox.cs` | a59 | 59 / 0 | 88 / 0 | HYP | `051b9f83a172` |
| `WRMY/Lobby/ChatStageCast.cs` | a59 | 0 / 0 | 3 / 0 | IL | `3f9ac8ccbb3d` |
| `WRMY/Lobby/ChatStageSettings.cs` | a59 | 0 / 0 | 2 / 0 | IL | `c4e632231a32` |
| `WRMY/Lobby/ChatState.cs` | a59 | 0 / 0 | 4 / 0 | IL | `9a9d4484e11f` |
| `WRMY/Lobby/LaundryBasketTalk.cs` | a11 | 33 / 0 | 31 / 0 | HYP | `143e97dee4bb` |
| `WRMY/Lobby/MapHitArea.cs` | a11 | 10 / 0 | 31 / 0 | HYP | `02e908536340` |

- `taming/tam13/tools/compile_real.py` (copy of calibrated Roslyn compiler harness), `verify_compile.py` (two-tree before/after compile + per-file conservation + hard-marker scan), `build_manifest.py` (manifest/ranking/blockers generator).
- `taming/tam13/evidence/roslyn/{compile_before.json,compile_after.json,compile_before.log.gz,compile_after.log.gz,verification.json,manifest.json,baseline_ranking.json,blockers.json}`.
- `taming/tam13/helpers/agent-11/` and `agent-27/` (README, helper report, received source files, helper manifests/logs) and `taming/tam13/README.md`.

## Verification

Commands run (from `C:\dgps4-a59\repo` / `C:\dgps4-a59\work\tam13`):

```powershell
python taming\tam13\tools\verify_compile.py --raw388 C:\taming\raw388 `
  --fixture-dir C:\taming\parse_fixtures `
  --baseline tam02=work\tam13\inputs\tam02_clean --baseline tam09=work\tam13\inputs\tam09 `
  --baseline tam10=work\tam13\inputs\tam10 --baseline tam11=work\tam13\inputs\tam11 `
  --baseline tam12=work\tam13\inputs\tam12_cand `
  --tam13-overrides taming\overrides\Assets\Scripts\Assembly-CSharp `
  --work work\tam13\verify_work --out-dir taming\tam13\evidence\roslyn
python taming\tam13\tools\build_manifest.py `
  --evidence-dir taming\tam13\evidence\roslyn `
  --overrides-dir taming\overrides\Assets\Scripts\Assembly-CSharp
```

Exact outputs recorded in `verification.json` / `compile_*.json`:
- Harness: 388 sources, 271 refs (166 Unity 6000.0.85f1 DLLs + real `System.Runtime.CompilerServices.Unsafe.dll` sha256 `01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9`), 4 parse fixtures, baseline overrides applied in order tam02/tam09/tam10/tam11 then tam12 (later wins): final surviving counts tam02=2, tam12=253 (tam09/10/11 files are contained in the later-applied tam12 candidate), total baseline tree 388 sources.
- Before: `{"rc":1,"sources":388,"refs":271,"errors":13389,"files_with_errors":122,"files_zero_error":266,"files_zero_error_zero_markers":249,"markers_total":24393,"hard_markers_total":0}`.
- After: `{"rc":1,"sources":388,"refs":271,"errors":12849,"files_with_errors":111,"files_zero_error":277,"files_zero_error_zero_markers":275,"markers_total":23496,"hard_markers_total":0}`.
- Delta: `{"errors":-540,"files_with_errors":-11,"files_zero_error":11,"files_zero_error_zero_markers":26,"markers":-897,"hard_markers":0}`.
- Conservation: `{"total_error_delta":-540,"sum_target_error_delta":-535,"sum_non_target_error_delta":-5,"error_delta_conserved":true,"total_marker_delta":-897,"sum_target_marker_delta":-897,"sum_non_target_marker_delta":0,"marker_delta_conserved":true,"hard_marker_delta_conserved":true,"zero_regressions":true,"zero_marker_regressions":true,"zero_hard_marker_regressions":true,"all_deltas_conserved_with_0_regressions":true}`.
- Clean targets: **26 / 26** (`targets_clean_zero_err_zero_markers_zero_hard` = 26); the single non-target change is `MassageTutorial.cs` 425 -> 420 errors (-5 cascade from the `ActionListPanel.cs` override, no marker change).
- Per-file marker scan of all 26 overrides: 0 occurrences of `//IL_`, `NoteDecompilerIssue`, `Method not found @`; no `TODO`/`FIXME`/`NotImplementedException`/`throw new` placeholders (helper and owner files scanned; scan output in manifest builder logic and session log).

Failures/limitations observed:
- Earlier trial with unmodified helper `ActionListPanel.cs` + `ArinFaceScript.cs` + `LaundryBasketTalk.cs` on the canonical baseline gave 2/4/2 CS0122 errors respectively; resolved by public-API swaps for the first two and dropping `ArinFaceScript.cs` (documented blocker, not clean).
- No Unity Editor/runtime compile or gameplay pass was performed; all results are host Roslyn compile + marker scans against the recovered assembly sources, and inferred constants/branches are explicitly labelled HYPOTHESIS.
- `tam09`-documented priority blockers (DemoShowcase/ArinRequest/MassageTutorial/ExpressionResolver) could not be closed this session; helper branches a18/a9/a12/a15/a36/a56 pushed no source override before delivery.

## Handoff / Next steps

1. **Priority clusters still blocked (fresh counts)**: `DemoShowcase.cs` 593 err/679 mk (helper a18 active at progress 60), `ArinRequest.cs` 387/873 (needs IL recovery per tam09 blocker notes; helper a27 did not start it), `MassageTutorial.cs` 420/639 (after -5 cascade; tam09 blocker), `Reception/Controllers/ExpressionResolver.cs` 288/543 (tam09 blocker: `GetSubmissionLevel` imul ecx, jump tables, `@180552BE0`, `[1829A6AD5]`). Use `evidence/roslyn/baseline_ranking.json` for next targets: `LockerMiniGame/ChangingRoomManager.cs` 456/825, `FacePartTransitions.cs` 423/446 (helper a9 started), `WRMY/Lobby/MeasureDetailPage.cs` 403/717, `WRMY/Lobby/OpeningStageScript.cs` 302/627.
2. **Helper ArinFaceScript.cs**: integrate only after reconstructing `ArinStandingLook.cs` (or switching to its public `SetFace` once its lost bool operands are recovered); helper file has 33->? /30 markers on legacy baseline, 4 x CS0122 on canonical tree.
3. **Marker-only blockers**: recover jump-table contents for `TouchPoseTable.cs`, `TouchEffectTable.cs`, `TouchPermissionTable.cs` from native libil2cpp/metadata (managed IL dump has only indirect-jump notes); identify `@1804EC260` for `PCManager.cs`/`EroUnlocks`/`FertilityCycle`/`HStatus`; `TMP_PhoneNumberValidator.Validate` needs IL recovery. `Cpp2ILHelpers.cs` is a structural exception (declares the marker API).
4. **Do not touch tam12's marker files** — remaining counts: `ActionEntryButton.cs` 124/187, `ArinNextPanel.cs` 89/121, `Reception/Controllers/CommandExecutor.cs` 422/1476, `WRMY/Lobby/HStatusPage.cs` 212/412.
5. Re-run `verify_compile.py` + `build_manifest.py` after any further override additions; keep the calibrated baseline inputs (`raw388`, 4 parse fixtures, tam02/tam09/tam10/tam11/tam12 overrides) and the 271 refs unchanged for comparable counts.
