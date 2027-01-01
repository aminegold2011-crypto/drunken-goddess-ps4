# tam20 round-4 independent audit — agent-59/tam20 @ bb613a61 (6 integrated overrides)

Auditor: helper agent-50 (round 4), 2027-01-01 UTC.
Target: commit `bb613a61063cba6c2fdda85b9aae36d2362cf515` on `origin/agent-59/tam20`, which claims
6 clean cluster-F overrides, `-973 errors / -1702 active markers`, 0 regressions:
`DialogueManager.cs`, `PlaybackSpeedButton.cs`, `WRMY/Legal/CreditsMenu.cs`,
`WRMY/Lobby/ChoiceOverlay.cs`, `WRMY/Lobby/SecretCodeWindow.cs`, `WRMY/Opening/OpeningCuts.cs`.

This is a non-duplicative verification pass: the 6 files were extracted from the owner branch
into a fresh scratch tree and recompiled independently; the owner's evidence JSON, manifest
hashes and source files were cross-checked against fresh results and against lifted IL.

## Result

`verification.json` -> `"ok": true`. Owner commit claims confirmed independently:

| file | sha256 (override) | lines | bytes | HYP occ | before e/mk | after e/mk | IL methods / fields |
|---|---|---|---|---|---|---|---|
| DialogueManager.cs | `46d63b6a1f9e6ef534c2b4d056f0acf4dce35d8143fdf0926251b320716a0f0c` | 543 | 14,259 | 12 | 165 / 247 | 0 / 0 | 23 / 28 present |
| PlaybackSpeedButton.cs | `64fd31201c8a0b504c3edaeccf5a082ee6d65569edf94752c668fb7f35af2e8b` | 424 | 14,364 | 15 | 154 / 241 | 0 / 0 | 18 / 16 present |
| WRMY/Legal/CreditsMenu.cs | `aa9e7c4ba11325b011e00b5dc36224b2d175a52cffcde52aaa982fc23ce3ea9c` | 790 | 21,898 | 18 | 160 / 270 | 0 / 0 | 24 / 19 present |
| WRMY/Lobby/ChoiceOverlay.cs | `721ab7d9f0b3e978bcbb96f11daa0ba24fee37e1f7b255c1b2c334c4030db8e0` | 311 | 10,972 | 14 | 178 / 345 | 0 / 0 | 6 / 11 present |
| WRMY/Lobby/SecretCodeWindow.cs | `e6a49de0066414dd760ee5e227ce75214757365b2787b13b71debcb169361c6b` | 387 | 13,175 | 11 | 152 / 220 | 0 / 0 | 20 / 18 present |
| WRMY/Opening/OpeningCuts.cs | `b8d381ac3bb5e7209875945d189a80c1ac56538e981896fef5a9ddefd60d97c6` | 767 | 19,507 | 10 | 164 / 379 | 0 / 0 | 28 / 51 present |

Full-tree Roslyn compile (`compile_real.py`, 388 sources, 271 refs, dotnet SDK 10.0.405):

- baseline (`compile_baseline.json`): 12,849 errors, 111 files with errors, 277 zero-error files,
  271 zero-error+0-marker files (normalized), 23,496 active markers.
- baseline + 6 overrides (`compile_after_owner6.json`): 11,876 errors, 105 files with errors,
  283 zero-error files, 277 zero-error+0-marker files (normalized; raw compile_real summary says
  281 due to its path-prefix quirk), 21,794 active markers.
- delta: `-973 errors`, `-1,702 markers`, `-6 files with errors`, `+6 zero-error files`,
  `+6 zero-error+0-marker files`; conservation holds exactly against the sum of the 6 targets;
  only the 6 override files changed; 382 other files unchanged; 0 regressions.
- All 6 overrides: 0 active markers (`//IL_`, `NoteDecompilerIssue`, `Method not found @`),
  0 forbidden tokens (`TODO`, `FIXME`, `NotImplementedException`, `NotSupportedException`,
  `throw new`), 0 empty method bodies.

Cross-checks against the owner branch evidence (`taming/tam20/evidence/*.json` on
`origin/agent-59/tam20`):

- Owner `baseline_compile.json` and `final_compile.json`: top-level counts and `per_code` maps
  are identical to our independent compiles (`baseline_counts_equal`, `final_counts_equal`,
  `baseline_per_code_equal`, `final_per_code_equal` all true).
- Owner `verification.json`: per-override sha256, before/after error and marker counts match
  our fresh compile for every file.
- Owner `manifest.json`: sha256 of all 6 override paths matches the actual files.
- Owner `final_vs_baseline.json`: baseline/final counts, delta errors, changed files,
  empty regressions and conservation flags all match our independent result.

IL presence check (`ilspycmd -il -t <type> C:\taming\GameAssemblies\Assembly-CSharp.dll`,
fresh listings in `work/tam20/il/`):

- Every non-compiler-generated main type method and IL-declared field/const is present in the
  6 overrides (`missing_methods: []`, `missing_fields: []` after excluding literal constant
  value lines, compiler-generated display-class locals such as `CS$<>8__locals1`, and
  `k__BackingField` names).
- `SecretCodeWindow.cs` has two compiler-generated lambda bodies in IL:
  `'<Build>b__24_0'(string)` -> `_field.onEndEdit.AddListener(delegate(string _) { if
  (Input.GetKeyDown(KeyCode.Return) || Input.GetKeyDown(KeyCode.KeypadEnter)) Submit(); })`
  and `'<Close>b__33_0'()` -> the `Close()` delegate `Destroy(gameObject); _onClosed?.Invoke();`.
  Both are represented in the override and match the IL logic.
- Real `return null;` statements (excluding `yield return null;`): 2 in CreditsMenu
  (font fallback / empty-row guard), 8 in OpeningCuts (null guards on parent/sprite/image/
  RectTransform), all legitimate guards; no placeholder or fake-pass bodies found.

## Residual risks (IL-loss inferred values, labelled HYPOTHESIS in the overrides)

Compile/structure acceptance is independently verified, but these sites remain inferred from
IL-loss rather than source-proven and should be revisited if original scene/prefab metadata or
a runtime capture becomes available:

- `OpeningCuts.cs`: **all 21 `CutLayout` tuple widths/heights are `0f`** because the width/height
  operands were lost in the lifted IL (names + centre coordinates were recovered). In-game
  image rects built from this table will be zero-sized until real sizes are recovered; per-heart
  motion/fall/bounce/shake/pop easing, `Update` heart motion and pop easing are inferred.
- `DialogueManager.cs`: cut/shown/visible state-machine semantics, delegate payloads
  (`SpeakerChanged`, `PauseMarkReached`, `LineTyped`), voice clip assignment and fallback font
  size, final-character/auto-next timing.
- `PlaybackSpeedButton.cs`: cctor colors, `Sprite.Create` rects, layout vectors, hover scale
  formula, tint targets/colors, rounded-rectangle and triangle texture pixel packing.
- `SecretCodeWindow.cs`: widget rect positions/sizes/colors, Frame/Panel/Input/Buttons layout,
  shake offset vector and button styling.
- `CreditsMenu.cs`: layout rect/anchors, missing-resource warning branch, `ToHtmlStringRGB`
  color operand, CSV/row null-guard modeling.
- `ChoiceOverlay.cs`: static/text/row/ColorBlock colors, RectTransform pivot/anchor/size
  vectors, shadow `(2,-2)`, `Stretch` corners and `overlay._onPick = onPick`.

## Reproduction

Evidence files in this directory: `verification.json`, `compile_baseline.json`,
`compile_after_owner6.json`. Script:
`taming/tam20/evidence/agent-50/tools/audit_owner6.py`.

```powershell
# extract the 6 overrides from origin/agent-59/tam20 and build a baseline + overrides tree
# (work/tam20/owner_audit/overrides, work/tam20/trees/owner6), then:
python C:\taming\tools\compile_real.py --src C:\taming\baseline_wave3 --log work\tam20\out\baseline_local.log --json work\tam20\out\baseline_local.json
python C:\taming\tools\compile_real.py --src C:\dgps4-a50\work\tam20\trees\owner6 --log work\tam20\owner_audit\owner6.log --json work\tam20\owner_audit\owner6.json
python repo\taming\tam20\evidence\agent-50\tools\audit_owner6.py ^
  --baseline-json work\tam20\out\baseline_local.json ^
  --after-json work\tam20\owner_audit\owner6.json ^
  --overrides-dir work\tam20\owner_audit\overrides ^
  --baseline-src C:\taming\baseline_wave3 ^
  --owner-manifest work\tam20\owner_audit\owner_manifest.json ^
  --owner-verification work\tam20\owner_audit\owner_verification.json ^
  --owner-compare work\tam20\owner_audit\owner_final_vs_baseline.json ^
  --owner-baseline-compile work\tam20\owner_audit\owner_baseline_compile.json ^
  --owner-final-compile work\tam20\owner_audit\owner_final_compile.json ^
  --il-dir work\tam20\il ^
  --out work\tam20\owner_audit\audit_verification.json
# -> ok: true, delta errors 973, markers 1702, conservation all true, regressions []
```
