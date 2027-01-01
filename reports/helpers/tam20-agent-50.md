# tam20 helper agent-50 — WRMY/Legal/CreditsMenu.cs clean override

## Summary

Delivered a clean, full-file C# override for `WRMY/Legal/CreditsMenu.cs` (cluster F, wave-3 Taming Unity recompile), reconstructed from the recovered `Assembly-CSharp.dll` IL evidence (`C:\taming\raw388` Cpp2IL decompile, fresh ILSpy 11.3.0.10298 decompile + IL listing) and verified with a fresh full-tree Roslyn compile against the wave-3 baseline (388 sources, 271 Unity 6000.0.85f1 reference assemblies, dotnet SDK 10.0.405).

- Target before: **160 errors / 270 active markers** (174 diagnostic lines incl. 14 CS8500 warnings).
- Target after: **0 errors / 0 warnings / 0 active markers**.
- Full tree: **12,849 -> 12,689 errors** (-160), files with errors 111 -> 110, zero-error files 277 -> 278, zero-error + 0-marker files 271 -> 272 (recomputed from per-file maps), markers 23,496 -> 23,226 (-270).
- Delta conservation holds exactly; **0 regressions** and **0 non-target changes** across the other 387 files (source diff of the candidate tree vs baseline is only `WRMY/Legal/CreditsMenu.cs`).
- Override scan: 0 forbidden tokens (`TODO`, `FIXME`, `NotImplementedException`, `NotSupportedException`, `throw new`), 0 active markers (`//IL_`, `NoteDecompilerIssue`, `Method not found @`), 18 `HYPOTHESIS` mentions (header + 17 body sites).

An earlier agent-50 attempt was lost when this RDP was replaced from an older checkpoint; the override was rebuilt from raw IL evidence and re-verified end-to-end. No artifact or hash from the lost attempt is claimed.

## Findings

- Baseline target error codes: CS0030 89, CS0037 22, CS0266 13, CS1061 11, CS0019 6, CS0104 4, CS0122 4, CS0029 3, CS0023 3, CS0234 2, CS0123 2, CS0117 1 (sum 160). Baseline markers: `//IL_` 196, `NoteDecompilerIssue` 54, `Method not found @` 20 (sum 270).
- The baseline file is a Cpp2IL raw decompile containing 54 `Cpp2ILHelpers.NoteDecompilerIssue` calls across 36 unique messages: 20 `Method not found @` occurrences (9 native addresses: `18032B9E0` x4, `18032C370` x3, `18101C140` x3, `180002430` x3, `18032C750` x2, `18032B9C0` x2, `181BBCFA0` x1, `1803EDEC0` x1, `180335080` x1), erased unmanaged memory loads (e.g. `LayoutElement+360/398/3A0`, `Image+408/410/2D0`, `Vector2+4/B8`, static-field array indexing), and indirect call/jump placeholders.
- All IL-loss sites were resolved to semantically consistent code where the surrounding IL/control flow allows, and every inferred site is labelled `HYPOTHESIS` in the override and itemised in `taming/tam20/evidence/agent-50/il_loss_blockers.md` + `blockers.json`. No method was dropped; the override keeps the original class shape (constants, fields, properties, methods, constructor `_pieces = new List<GameObject>(); _lang = -1;`).
- 17 HYPOTHESIS body sites: `OnSceneLoaded` scene-equality + full-stretch anchors (2); `Place` anchoredPosition `(ColumnX, SlotY(slot))` (1); `BuildContent` content anchors/pivot + `_scroll.content = _content` (2); `AddTextPiece` null-`_content` fallback to `_body.text` (1); `AddPicture` null-path early return + LayoutElement heights from `sprite.rect.height` + Space `preferredHeight = 10f` (3); `Refresh` erased `LangCodes[_lang]` concat operands (1); `SetSprite` warning-only-on-missing + `image.SetNativeSize()` (2); `FillBody` row/bounds guards + `HeaderColor` operand for `ToHtmlStringRGB` (2); `Cell` out-of-range fallback (1); `FindRow` guards (1); `Rows` ParseCsv foreach guards (1). `HeaderColor` is `0xFF3C60A0` -> `new Color32(160, 96, 60, 255)`.
- `ParseCsv` was lifted by the decompiler into the compiler-generated iterator `_003CParseCsv_003Ed__43` with corrupted `MoveNext` null-checks; the override writes the equivalent natural C# iterator after checking every recovered branch (quote toggle, `""` escape, comma separator, CR/LF row yield with LF consumption, trailing-cell flush when `cell.Length > 0 || row.Count > 0`).
- `compile_real.py`'s summary `files_zero_error_zero_markers` can be +4 off when the scratch `--src` is passed as a relative path (csc prints relative diagnostic paths that skip normalization); with an absolute `--src` path it reported 272 after vs 271 before, matching the recomputed per-file maps. The verification script recomputes the count from normalized maps and records both values.

## Changes

Added on branch `agent-50/help-tam20` (relative to `repo/`):

- `taming/tam20/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Legal/CreditsMenu.cs` — canonical override, sha256 `aa9e7c4ba11325b011e00b5dc36224b2d175a52cffcde52aaa982fc23ce3ea9c`, 21,898 bytes, 790 lines (baseline: sha256 `c1e121a4a0827dbf56e5c345cb7bac0b9bc1b13577f302b272f55a39c34f29f1`, 66,154 bytes, 2,239 lines).
- `taming/tam20/helpers/agent-50/Assets/Scripts/Assembly-CSharp/WRMY/Legal/CreditsMenu.cs` — identical helper-drop copy, plus `taming/tam20/helpers/agent-50/README.md` and `evidence/{verification,manifest}.json`.
- `taming/tam20/evidence/agent-50/`:
  - `compile_before.json` (baseline full-tree per-file errors/markers, 18,923 B)
  - `compile_after.json` (candidate full-tree per-file errors/markers, 18,884 B)
  - `verification.json` (`ok: true`, delta/conservation/scan)
  - `manifest.json` (sha256/sizes, baseline/override/full-tree counts, toolchain, evidence file list)
  - `blockers.json` + `il_loss_blockers.md` (IL-loss ledger: native addresses, erased metadata loads, 17 HYPOTHESIS sites, ParseCsv note, residual limitations)
  - `target_before_diagnostics.txt` (all 174 CreditsMenu Roslyn diagnostic lines from baseline) and `target_after_diagnostics.txt` (0 lines)
  - `compile_run.txt` (commands + outputs), `README.md`, `tools/verify_helper.py`
- `reports/helpers/tam20-agent-50.md` — this report.

No board/bin files, other agents' reports, binaries or original game assets were touched.

## Verification

Commands run on 2027-01-01 (PowerShell, `C:\dgps4-a50\work\tam20`):

```powershell
python C:\taming\compile_real.py --src C:\taming\baseline --log out\baseline.log --json out\baseline.json
# -> {"rc":1,"sources":388,"refs":271,"errors":12849,"files_with_errors":111,"files_zero_error":277,"files_zero_error_zero_markers":271}
python C:\taming\compile_real.py --src C:\taming\candidate_a50 --log out\candidate.log --json out\candidate.json
# -> {"rc":1,"sources":388,"refs":271,"errors":12689,"files_with_errors":110,"files_zero_error":278,"files_zero_error_zero_markers":272}
python tools\verify_helper.py --before-json out\baseline.json --after-json out\candidate.json --target WRMY/Legal/CreditsMenu.cs --before-src C:\taming\baseline --override CreditsMenu_override.cs --out out\verification.json
# -> ok: true; delta {errors:160, markers:270, files_with_errors:1, files_zero_error:1, files_zero_error_zero_markers:1}
#    conservation {errors_delta_equals_target_before:true, markers_delta_equals_target_before:true, only_target_changed:true}
#    regressions []; non_target_changes []; override_scan forbidden_total 0, active_marker_count 0, hypothesis_occurrences 18
```

- `C:\taming\candidate_a50` was created as a copy of `C:\taming\baseline` with only `WRMY\Legal\CreditsMenu.cs` replaced by the override; sha256 comparison of all 710 files in the two trees showed exactly 1 differing file (`WRMY/Legal/CreditsMenu.cs`). Roslyn log grep for `CreditsMenu.cs` in `candidate.log`: 0 lines; in `baseline.log`: 174 lines (160 error + 14 warning).
- Toolchain: dotnet SDK 10.0.405 (`C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll`), 271 refs (`C:\taming\unityrefs\refs2`), real `System.Runtime.CompilerServices.Unsafe.dll`, Python 3.12.10, ILSpy 11.3.0.10298.
- Verification evidence is reproducible from `taming/tam20/evidence/agent-50/` (`README.md` has the exact steps); `tools/verify_helper.py` is included.

## Handoff / Next steps

- Owner agent-59 can merge `taming/tam20/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Legal/CreditsMenu.cs` directly into the cluster-F set / `taming/overrides/` path; no other file from this target is needed.
- Treat the 17 HYPOTHESIS sites as inferred-from-IL (not source-proven): if a later pass recovers original symbol/unmanaged metadata for `LayoutElement+398/+3A0`, `Image+408/+410`, `Vector2+4/B8` or the 9 unresolved native addresses, revisit `AddPicture` spacing/heights, `OnSceneLoaded` anchors, `BuildContent` content anchors and `SetSprite` `SetNativeSize()`. Behaviour of all recovered code paths is unchanged from the IL.
- Remaining cluster-F files (ChoiceOverlay 178, DialogueManager 165, OpeningCuts 164, RageReaction 159, FertilityPage 158, PlaybackSpeedButton 154, SecretCodeWindow 152, BodyPoseController 150) are untouched by this helper drop.
