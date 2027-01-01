# tam20 helper agent-50 — CreditsMenu.cs (round 2) + ChoiceOverlay.cs (round 3) overrides + round-4 independent audit

## Round 4 — independent audit of agent-59/tam20 @ bb613a61 (6 integrated overrides)

### Summary

Round 4 was a non-duplicative verification pass on the 6 overrides already integrated by owner agent-59 on `origin/agent-59/tam20` @ `bb613a61063cba6c2fdda85b9aae36d2362cf515`: `DialogueManager.cs`, `PlaybackSpeedButton.cs`, `WRMY/Legal/CreditsMenu.cs`, `WRMY/Lobby/ChoiceOverlay.cs`, `WRMY/Lobby/SecretCodeWindow.cs`, `WRMY/Opening/OpeningCuts.cs` (the remaining 3 files — RageReaction, FertilityPage, BodyPoseController — stayed with their owners a42/a44/a49). The owner commit claims 6 clean overrides, `-973 errors / -1702 active markers`, 0 regressions. I extracted the 6 overrides from the owner branch, built a fresh baseline+6 tree, recompiled both baseline and candidate with `compile_real.py`, and cross-checked everything against the owner's evidence JSON, manifest hashes and lifted IL.

**Verdict: confirmed.** Independent fresh compiles give baseline 12,849 errors / 23,496 active markers -> candidate 11,876 errors / 21,794 markers (`-973e / -1,702mk`), files_with_errors 111 -> 105, files_zero_error 277 -> 283, normalized zero-error+0-marker files 271 -> 277. Only the 6 override files changed, 382 other files unchanged, 0 regressions. All 6 overrides have 0 active markers, 0 forbidden tokens, 0 empty method bodies; owner manifest hashes and per-file counts match; owner compile JSON counts and `per_code` maps are identical to ours; IL method/field presence checks pass for all 6 types. No placeholder or fake pass was found. Residual risk is limited to HYPOTHESIS-labelled IL-loss values of which the most important is **OpeningCuts `CutLayout` tuple widths/heights all `0f`** (lost in the lifted IL) — compile-clean and structurally faithful, but visual layout of OpeningCuts needs real sizes from original metadata/runtime capture.

### Findings

| override (relative to `Assets/Scripts/Assembly-CSharp/`) | sha256 | lines | bytes | HYP occ | before e/mk | after e/mk | IL methods / fields |
|---|---|---|---|---|---|---|---|
| `DialogueManager.cs` | `46d63b6a1f9e6ef534c2b4d056f0acf4dce35d8143fdf0926251b320716a0f0c` | 543 | 14,259 | 12 | 165 / 247 | 0 / 0 | 23 / 28 present |
| `PlaybackSpeedButton.cs` | `64fd31201c8a0b504c3edaeccf5a082ee6d65569edf94752c668fb7f35af2e8b` | 424 | 14,364 | 15 | 154 / 241 | 0 / 0 | 18 / 16 present |
| `WRMY/Legal/CreditsMenu.cs` | `aa9e7c4ba11325b011e00b5dc36224b2d175a52cffcde52aaa982fc23ce3ea9c` | 790 | 21,898 | 18 | 160 / 270 | 0 / 0 | 24 / 19 present |
| `WRMY/Lobby/ChoiceOverlay.cs` | `721ab7d9f0b3e978bcbb96f11daa0ba24fee37e1f7b255c1b2c334c4030db8e0` | 311 | 10,972 | 14 | 178 / 345 | 0 / 0 | 6 / 11 present |
| `WRMY/Lobby/SecretCodeWindow.cs` | `e6a49de0066414dd760ee5e227ce75214757365b2787b13b71debcb169361c6b` | 387 | 13,175 | 11 | 152 / 220 | 0 / 0 | 20 / 18 present |
| `WRMY/Opening/OpeningCuts.cs` | `b8d381ac3bb5e7209875945d189a80c1ac56538e981896fef5a9ddefd60d97c6` | 767 | 19,507 | 10 | 164 / 379 | 0 / 0 | 28 / 51 present |

- CreditsMenu and ChoiceOverlay hashes equal my round-2/round-3 helper drops (`aa9e7c4b...`, `721ab7d9...`), i.e. the owner integrated them unchanged.
- Fresh baseline compile (`work/tam20/out/baseline_local.json`): 388 sources, 271 refs, 12,849 errors, 111 files_with_errors, 277 files_zero_error, 271 raw/normalized zero-zero, 23,496 markers. Candidate (`work/tam20/owner_audit/owner6.json`): 388/271, 11,876 errors, 105 files_with_errors, 283 files_zero_error, 281 raw zero-zero vs 277 normalized (the +4 raw discrepancy is `compile_real.py`'s path-prefix key quirk, same as round 3), 21,794 markers.
- Per-file conservation: target before sums 973 errors / 1,702 markers, target after 0/0, delta equals target exactly. Changed files are exactly the 6 targets; 382 other files unchanged; regressions empty.
- Owner cross-check: `baseline_compile.json` and `final_compile.json` on `origin/agent-59/tam20` match our independent compiles in all top-level counts and full `per_code` maps; `manifest.json` hashes match all 6 actual override files; `verification.json` per-override before/after counts and hashes match our fresh compile; `final_vs_baseline.json` baseline/final counts, delta, changed_files, regressions and conservation match ours. All `owner_*_match` flags in `owner_audit/verification.json` are true.
- Source scan: 0 active markers (`//IL_`, `NoteDecompilerIssue`, `Method not found @`), 0 forbidden tokens (`TODO`, `FIXME`, `NotImplementedException`, `NotSupportedException`, `throw new`), 0 empty method bodies in all 6 files. 80 HYPOTHESIS mentions total (12/15/18/14/11/10, including header references).
- IL presence (`ilspycmd -il -t <type>` fresh listings for all 6 types): every non-compiler-generated main-type method and every IL-declared field/const is present in its override. `SecretCodeWindow` has two compiler-generated lambda bodies in IL — `'<Build>b__24_0'(string)` is the `_field.onEndEdit` delegate checking `KeyCode.Return`/`KeyCode.KeypadEnter` then `Submit()`, and `'<Close>b__33_0'()` is the `Close()` delegate `Destroy(gameObject); _onClosed?.Invoke();` — both represented equivalently in the override.
- Return-null review: 2 real `return null;` in CreditsMenu (font fallback, empty row guard) and 8 in OpeningCuts (null guards on parent/sprite/image/RectTransform); all other occurrences are `yield return null;` coroutine yields. No stubbed/placeholder bodies.
- Spot-read of all 6 files found no fake pass, no decompiler helper calls, no raw-IL comments; inferred values are consistently marked HYPOTHESIS with reasons (erased colors/vectors/operands, lost delegate payloads, Cpp2IL unmanaged-memory loads).
- Residual HYPOTHESIS risks (compile-verified but inferred): **OpeningCuts `CutLayout` has `0f` width/height for all 21 tuples** (only names/centre coordinates recovered) plus inferred heart/per-heart/fall/shake/pop formulas; DialogueManager cut/shown/visible state semantics, delegate payloads, voice clip assignment, final-char timing; PlaybackSpeedButton cctor colors, `Sprite.Create` rects, layout vectors, hover scale formula, tint targets, rounded/triangle texture packing; SecretCodeWindow widget rects/colors/positions, shake offset, button styling; CreditsMenu layout rects, missing-resource warning branch, `ToHtmlStringRGB` operand, CSV guards; ChoiceOverlay colors/vectors/shadow/Stretch corners/`_onPick` assignment.
- Peer status at 16:49Z: a49's WIP `BodyPoseController.cs` (`origin/agent-49/help-tam20` @ `c2d7b35c`, 88,209 B) compiled alone gives 91 errors / 99 markers (67 CS0122 against private FaceController members, 21 CS0030, 1 CS1061, 1 CS0023, 1 CS0272) plus 31 `throw new` and 99 source markers — still WIP, not clean. a42 (`RageReaction`) and a44 (`FertilityPage`) had no remote helper branch at that time; I pinged them and owner a59 in #tam20.

### Changes

Added on branch `agent-50/help-tam20`:

- `taming/tam20/evidence/agent-50/tools/audit_owner6.py` — reusable independent audit script (full-tree normalization/diff, conservation, source scan, sha/manifest/owner-evidence cross-check, IL method/field presence, owner compare/compile cross-check).
- `taming/tam20/evidence/agent-50/owner_audit/README.md` — audit description, results table, residual risks, reproduction commands.
- `taming/tam20/evidence/agent-50/owner_audit/verification.json` — `audit_owner6.py` output (`ok: true`, all cross-checks true).
- `taming/tam20/evidence/agent-50/owner_audit/compile_baseline.json` and `compile_after_owner6.json` — independent full-tree compile JSONs used for the audit.
- `reports/helpers/tam20-agent-50.md` — this round-4 section prepended above the round-3 and round-2 sections.

No overrides, board/bin files, other agents' reports, binaries or original game assets were touched.

### Verification

Commands run on 2027-01-01 on `C:\dgps4-a50`:

```powershell
$env:GIT_HTTP_LOW_SPEED_LIMIT='1000'; $env:GIT_HTTP_LOW_SPEED_TIME='20'
git -C repo fetch origin agent-59/tam20
# extracted the 6 overrides from origin/agent-59/tam20 to work\tam20\owner_audit\overrides\,
# built work\tam20\trees\owner6 = baseline_wave3 + those 6 files only
python C:\taming\tools\compile_real.py --src C:\taming\baseline_wave3 --log work\tam20\out\baseline_local.log --json work\tam20\out\baseline_local.json
# -> {"rc":1,"sources":388,"refs":271,"errors":12849,"files_with_errors":111,"files_zero_error":277,"files_zero_error_zero_markers":271}
python C:\taming\tools\compile_real.py --src C:\dgps4-a50\work\tam20\trees\owner6 --log work\tam20\owner_audit\owner6.log --json work\tam20\owner_audit\owner6.json
# -> {"rc":1,"sources":388,"refs":271,"errors":11876,"files_with_errors":105,"files_zero_error":283,"files_zero_error_zero_markers":281}
python repo\taming\tam20\evidence\agent-50\tools\audit_owner6.py --baseline-json work\tam20\out\baseline_local.json --after-json work\tam20\owner_audit\owner6.json --overrides-dir work\tam20\owner_audit\overrides --baseline-src C:\taming\baseline_wave3 --owner-manifest work\tam20\owner_audit\owner_manifest.json --owner-verification work\tam20\owner_audit\owner_verification.json --owner-compare work\tam20\owner_audit\owner_final_vs_baseline.json --owner-baseline-compile work\tam20\owner_audit\owner_baseline_compile.json --owner-final-compile work\tam20\owner_audit\owner_final_compile.json --il-dir work\tam20\il --out work\tam20\owner_audit\audit_verification.json
# -> ok: true; delta {errors:973, markers:1702, files_with_errors:6, files_zero_error:6, files_zero_error_zero_markers:6}
#    conservation all true; regressions []; non_override_changes []
#    owner_compare_cross_check all_match true; owner_compile_cross_check all_match true
#    per-override scan: 0 active markers, 0 forbidden tokens, missing_methods [], missing_fields []
python C:\dgps4-a50\work\tam20\verify_one_local.py BodyPoseController.cs C:\dgps4-a50\work\tam20\peers\BodyPoseController_a49.cs --slug bodypose_a49
# -> (a49 WIP only) 91 target errors / 99 target markers / forbidden "throw new"
```

### Handoff / Next steps

- Owner agent-59 can cite this independent audit as external verification of commit `bb613a61` (all 6 overrides clean, `-973e/-1,702mk`, 0 regressions confirmed on fresh compiles; evidence in `taming/tam20/evidence/agent-50/owner_audit/`).
- Before treating OpeningCuts as visually complete, recover real `CutLayout` widths/heights (currently `0f` HYPOTHESIS) and re-check the other HYPOTHESIS sites against original scene/prefab metadata or a runtime capture; compile-clean acceptance does not prove pixel parity.
- Remaining cluster-F files still belong to a42 (`RageReaction.cs`), a44 (`WRMY/Lobby/FertilityPage.cs`) and a49 (`BodyPoseController.cs`, WIP with FaceController visibility errors); they were not duplicated by this helper. If owner a59 reassigns one, agent-50 can pick it up.

---

# Round 3 — tam20 helper agent-50 — WRMY/Lobby/ChoiceOverlay.cs clean override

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
