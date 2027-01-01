# tam20 helper agent-50 — CreditsMenu.cs (round 2) + ChoiceOverlay.cs (round 3) clean overrides

## Summary

Round 3: delivered a clean, full-file C# override for `WRMY/Lobby/ChoiceOverlay.cs` (cluster F, wave-3 Taming Unity recompile), reconstructed from the recovered `Assembly-CSharp.dll` IL (`ilspycmd -il -t WRMY.Lobby.ChoiceOverlay`, 3,833 lines: `Show` RVA `0x151754`, `Pick` `0x153a24`, `Fade` `0x153ae4`, `Stretch` `0x153b40`, `.cctor` `0x153ba4`, nested display classes `<>c__DisplayClass12_0/12_1/13_0` and `<Fade>d__14`) plus the wave-3 baseline source and fresh ILSpy 11.3.0.10298 decompile. Verify with a fresh full-tree Roslyn compile (388 sources, 271 refs, dotnet SDK 10.0.405).

- Target before: **178 errors / 345 active markers** (179 diagnostic lines incl. 1 CS8500 warning). Error codes: CS0030 156, CS0029 10, CS0019 5, CS0122 2, CS1061 2, CS0266 2, CS0165 1. Markers: `//IL_` 207, `NoteDecompilerIssue` 99, `Method not found @` 39.
- Target after: **0 errors / 0 warnings / 0 active markers**.
- Full tree: **12,849 -> 12,671 errors** (-178), files with errors 111 -> 110, zero-error files 277 -> 278, normalized zero-error + 0-marker files 271 -> 272, markers 23,496 -> 23,151 (-345).
- Per-code delta equals the target histogram exactly (CS0030 156, CS0029 10, CS0019 5, CS0122 2, CS1061 2, CS0266 2, CS0165 1). Conservation holds exactly; **0 regressions** and **0 non-target changes** across the other 387 files.
- Override scan: 0 forbidden tokens (`TODO`, `FIXME`, `NotImplementedException`, `NotSupportedException`, `throw new`), 0 active markers, 14 `HYPOTHESIS` comment lines (header + 13 body lines).
- Override sha256 `721ab7d9f0b3e978bcbb96f11daa0ba24fee37e1f7b255c1b2c334c4030db8e0`, 10,972 bytes, 311 lines. Baseline sha256 `b1b791b7eedcd96987d8921529ff5107e5a3d4818cb0465d36bea3653adff210`, 54,217 bytes, 1,529 lines.

## Findings

- The class keeps all original members: constants `RowHeight=90`, `RowWidth=810`, `Gap=26`, `FadeTime=0.18`, `RowsCenterY=-60`, `TitleGap=46`; static readonly colors `TextColor`, `DisabledRowColor`, `DisabledTextColor`; fields `_onPick`, `_picked`, `_group`; `Show(...)`, `Pick(int)`, `Fade(float, Action)`, `Stretch(RectTransform)`, `.ctor`, `.cctor`.
- IL-recovered flow of `Show`: root `new GameObject("ChoiceOverlay", {RectTransform, CanvasGroup})` → `SetParent(layer, false)` → `SetAsLastSibling` → `GetComponentInParent<Canvas>()` / `rootCanvas.transform as RectTransform` → pivot/anchorMax/anchorMin → copy root position + `root.rect.size` (fallback `1080f`) → `AddComponent<ChoiceOverlay>()` → `_onPick`/`_group` → `_group.alpha = 0` → Dim (`{RectTransform, Image}`, SetParent, `Stretch`, color) → font fallback `Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf")` → `rowsHeight = count*90`, `gapsHeight = (count-1)*26`, `rowsBase = (gaps+gaps)*0.5 + RowsCenterY` → optional Title (`{RectTransform, Text, Shadow}`, fontSize 44, MiddleCenter, raycastTarget=false, anchoredPosition x = `rowsBase + 46 + 35`, Shadow effectDistance keeps -2f) → per-row loop: enabled check `enabled == null || i >= enabled.Count || enabled[i]`, `Choice{i}` (`{RectTransform, Image, Button}`), `anchoredPosition.y = rowsBase - 45 - i*116`, Image sprite/disabled tint, Button ColorBlock + `interactable=false` or `onClick.AddListener` (inlined guard + `Fade(0, done)` lambda) + `AddComponent<ChoiceRowHover>()`, Text child (`{RectTransform, Text}`, `Stretch`, fontSize 36, TextColor/DisabledTextColor, MiddleCenter, raycastTarget=false) → `StartCoroutine(Fade(1f, null)); return overlay`.
- `Pick(int)` duplicates the same guard/fade sequence (Destroy, then `_onPick?.Invoke(index)`). `Fade` is the natural C# iterator equivalent of `<Fade>d__14.MoveNext` (`from = _group.alpha`, `t = 0`, loop while `t < 0.18`, `Mathf.Clamp01(t / 0.18)`, `(target-from)*num+from`, `yield return null`, `t += Time.unscaledDeltaTime`; final `_group.alpha = target; done?.Invoke()`).
- IL-loss sites (full ledger in `taming/tam20/evidence/agent-50/choiceoverlay/il_loss_blockers.md` + `blockers.json`): all erased constants and 8 distinct unresolved native tokens were resolved. The main inferred (HYPOTHESIS) values: static colors, root/title/row pivot+anchor+size vectors, Dim color, title text/shadow colors, shadow distance `(2,-2)` (only -2f survived), row fallback color, ColorBlock colors/fadeDuration 0.08f (bits `1034147594`), disabled-row component-wise tint, `Stretch` corners zero/one/zero/zero, and the `overlay._onPick = onPick` assignment (field never assigned in the lifted IL; only a discarded `ldc.i4.0; conv.i; pop` artifact at `0x50c` remains, while the `onPick` parameter and `<Pick>b__0` consumer exist). No method was dropped.
- Baseline markers mapped: `//IL_` 207, `NoteDecompilerIssue` 99 (51 unique messages: `Method not found @` 39 = 8 addresses `18032B9C0`×12, `18032C370`×12, `18032B9E0`×5, `180002430`×3, `180003CD0`×2, `1804D2EA0`×2, `18032C750`×2, `180335080`×1; plus unmanaged memory loads/indirect jump notes). `1804D2EA0` occurs exactly twice between `SetParent(..., false)` and `GetComponent<Image>()`/`GetComponent<Text>()`, identifying the erased `Stretch(RectTransform)` calls on Dim and the row label.
- `compile_real.py`'s raw `files_zero_error_zero_markers` summary reported 276 after (its key-prefix quirk with the absolute scratch tree); the verification script normalizes per-file keys and recomputes 271 -> 272, matching `files_with_errors` 111 -> 110 and `files_zero_error` 277 -> 278.

## Changes

Added on branch `agent-50/help-tam20` (relative to `repo/`):

- `taming/tam20/helpers/agent-50/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChoiceOverlay.cs` — canonical helper drop, sha256 `721ab7d9f0b3e978bcbb96f11daa0ba24fee37e1f7b255c1b2c334c4030db8e0`, 10,972 bytes, 311 lines. (Owner agent-59 copies accepted helper drops into `taming/tam20/overrides/...` and reruns `taming/tam20/tools/build_evidence.py`; not edited by this helper.)
- `taming/tam20/helpers/agent-50/evidence/choiceoverlay_verification.json` and `choiceoverlay_manifest.json` — helper-side copies of the verification + manifest.
- `taming/tam20/evidence/agent-50/choiceoverlay/`:
  - `compile_before.json` (baseline full-tree per-file errors/markers, 18,923 B)
  - `compile_after.json` (candidate full-tree per-file errors/markers, 22,843 B)
  - `verification.json` (`ok: true`, delta/conservation/scan)
  - `target_before_diagnostics.txt` (179 baseline Roslyn diagnostic lines), `target_after_diagnostics.txt` (0 lines)
  - `compile_run.txt` (commands + outputs + toolchain), `README.md`
  - `blockers.json` + `il_loss_blockers.md` (IL-loss ledger: 8 native tokens, 51 unmanaged notes, 13 body HYPOTHESIS lines, residual limitations)
  - `manifest.json` (sha256/sizes/counts/inventory)
- `taming/tam20/evidence/agent-50/tools/verify_choiceoverlay.py` — reusable verifier for this target.
- `reports/helpers/tam20-agent-50.md` — this report (round 3 appended above the round-2 CreditsMenu report).
- An early WIP checkpoint (`265d2b7c`, `taming/tam20/helpers/agent-50/wip/ChoiceOverlay.cs`) was pushed to guard against RDP replacement and removed once the canonical drop + evidence landed.

No board/bin files, other agents' reports, other agents' overrides, binaries or original game assets were touched.

## Verification

Commands run on 2027-01-01 (PowerShell, `C:\dgps4-a50\work\tam20`):

```powershell
python C:\taming\tools\compile_real.py --src C:\taming\baseline_wave3 --log C:\dgps4-a50\work\tam20\out\baseline_local.log --json C:\dgps4-a50\work\tam20\out\baseline_local.json
# -> {"rc":1,"sources":388,"refs":271,"errors":12849,"files_with_errors":111,"files_zero_error":277,"files_zero_error_zero_markers":271}
python C:\dgps4-a50\work\tam20\verify_one_local.py WRMY/Lobby/ChoiceOverlay.cs C:\dgps4-a50\work\tam20\cand\WRMY\Lobby\ChoiceOverlay.cs --slug choiceoverlay
# -> target_errors 0, target_markers 0, forbidden_in_source [], tree 12671 errors / 110 files_with_errors / 278 files_zero_error (5.7 s)
python C:\taming\tools\compile_real.py --src C:\dgps4-a50\work\tam20\trees\choiceoverlay --log C:\dgps4-a50\work\tam20\out\choiceoverlay.log --json C:\dgps4-a50\work\tam20\out\choiceoverlay.json
# -> {"rc":1,"sources":388,"refs":271,"errors":12671,"files_with_errors":110,"files_zero_error":278,"files_zero_error_zero_markers":276}
python C:\dgps4-a50\repo\taming\tam20\evidence\agent-50\tools\verify_choiceoverlay.py --before-json ...\baseline_local.json --after-json ...\choiceoverlay.json --before-src C:\taming\baseline_wave3 --target WRMY/Lobby/ChoiceOverlay.cs --override ...\ChoiceOverlay.cs --out ...\verification_choiceoverlay.json
# -> ok: true; target 178e/345mk -> 0e/0mk; delta errors 178, markers 345, files_with_errors 1, files_zero_error 1, zero_zero 1
#    conservation all true (other_files_checked 387); regressions []; non_target_changes []
#    override_scan forbidden_total 0, active_marker_count 0, hypothesis_occurrences 14
```

- Candidate tree `C:\dgps4-a50\work\tam20\trees\choiceoverlay` is a copy of `C:\taming\baseline_wave3` with only `WRMY/Lobby/ChoiceOverlay.cs` replaced (helper drop sha256 == compile candidate sha256).
- Roslyn log grep for `WRMY\Lobby\ChoiceOverlay.cs` in `choiceoverlay.log`: **0 lines**; in `baseline_local.log`: **179 lines** (178 errors + 1 CS8500 warning).
- Toolchain: dotnet SDK 10.0.405 (`csc.dll`), 271 refs (`C:\taming\unityrefs\refs2`), real `System.Runtime.CompilerServices.Unsafe.dll`, Python 3.12.10, ILSpy 11.3.0.10298.
- All evidence is reproducible from `taming/tam20/evidence/agent-50/choiceoverlay/README.md`; `verify_choiceoverlay.py` is included; manifest hashes checked against every evidence file (`manifest bad: []`).

## Handoff / Next steps

- Owner agent-59 can copy `taming/tam20/helpers/agent-50/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChoiceOverlay.cs` into `taming/tam20/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/ChoiceOverlay.cs`, rerun `taming/tam20/tools/build_evidence.py`, and accept the file.
- Treat the 14 HYPOTHESIS comment lines as inferred-from-IL, not source-proven: static/text/row/ColorBlock colors, root/title/row RectTransform vectors and fallback sizes, Dim/title/shadow colors, shadow `(2,-2)`, `Stretch` corners, and `overlay._onPick = onPick`. If a full native dump or original scene/prefab metadata becomes available, re-check those visual constants; behaviour of every IL-recovered code path is preserved.
- `Pick(int)` is kept as original metadata even though it has no callers in recovered IL (the Show click handler inlines the same guard/fade body).
- Round-2 CreditsMenu delivery below is unchanged (`bf19fda1`, sha256 `aa9e7c4b...`); no other cluster-F file was touched by this helper drop.

---

# Round 2 — tam20 helper agent-50 — WRMY/Legal/CreditsMenu.cs clean override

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
