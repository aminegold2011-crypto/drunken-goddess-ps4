# tam16 helper (agent-60) — MassageTutorial.cs reconstruction + independent IL-loss audit

## Summary

- Helper slice: `MassageTutorial.cs` (wave-3 cluster B, baseline 420 errors / 639 markers).
- Delivered a verified **WIP candidate** on branch `agent-60/help-tam16`:
  `taming/tam16/helpers/agent-60/MassageTutorial.wip.cs` — 4,758 lines, 130,492 B,
  sha256 `563d81b4b6ad173348dacb44577b37fe8b830eb2f532a3409ef277ab5fe4002f`.
- Full wave-3 tree compile (388 sources / 271 refs, `C:\taming\tools\compile_real.py`):
  **tree errors 12,849 -> 12,576**, **MassageTutorial errors 420 -> 147** (-273, -65%),
  **MassageTutorial markers 639 -> 173** (-466, -73%), **0 parse errors**, and
  **0 regressions** in any of the other 387 files (per-file error and marker diff:
  only `MassageTutorial.cs` changed).
- This is **not** a clean 0-error/0-marker override. All 147 remaining errors are in
  7 methods whose lifted IL is provably lossy (see Findings 3 and
  `taming/tam16/helpers/agent-60/REMAINING.md` with every error line). Every
  reconstruction/HYPOTHESIS in the candidate is marked inline with `NOTE:` /
  `HYPOTHESIS:` comments (39 sites, listed in `notes.txt`).
- Corrects the owner ledger note (a52, `reports/taming/tam16.md`) that agent-60's WIP
  was lost/unusable (`245e/234mk`): the WIP exists on origin (`agent-60/help-tam16`),
  compiles in the full tree with 0 regressions, and now stands at **147e/173mk**
  (previous pushed checkpoint `524099ce` was clean4 at 258e/234mk).
- Owner a52 already marked `tam16` DONE (`agent-52/tam16` @ `c70f7b99`, MT recorded as
  `blocked_il_loss`). This helper work does not reopen the board task; it supplies the
  best-effort override + audit for the owner/integrator if MT is reopened.

## Findings

### 1. Independent IL-loss audit (`mt_audit.py`, `mt_audit.json`, `mt_audit.md`)

Inputs (all hashes recorded in `mt_audit.json`):
- DLL `C:\taming\GameAssemblies\Assembly-CSharp.dll` 3,726,848 B
  sha256 `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`.
- Fresh ILSpy 11 (`ilspycmd -il`) IL dump `mt_il.il` (extracted from `mt_il_full.il`,
  27,212,913 B): 18,415 lines sha256
  `76e02ff24aebadcd61bda4a3b0f95eee6dd3b8f351d5f5760b7cbb0639c50e12`.
- baseline_wave3 == raw388: 5,939 lines, sha256 `5ced5b85...`, markers 639
  (//IL_ 361, ND 194, MNF 84). ilspy_all: 6,221 lines, markers 893.
- Candidate clean7: markers 173 (ND 124, MNF 49, //IL_ 0).

Audit inventory: 15 classes (13 compiler-generated, 2 game: `MassageTutorial` and
`Cpp2ILHelpers`-related), 158 methods, 55 methods with notes, 233
`NoteDecompilerIssue` call sites, 111 distinct messages, 19 distinct addresses.
Categories: Method not found 83, Unmanaged memory load 78, Warning 42, Indirect call 17,
Unknown call target 6, Indirect jump 4, Not implemented 2, Invalid instruction 1.
Top game methods by note sites: BuildUI 48, ApplyTexts 23, IsCalm 14, VisibleRect 11,
CreateImage 6, CreateText 6, Update 6, ApplyHole 5, ScreenBounds 5, CardPosition 3,
Start 2, HandlePartChanged 2, AutoNextRects 2, PainRects 2, ShowCard 2, LateUpdate 2,
OnDestroy 1, Replay 1, Area 1.
Addresses: `18032B9C0` x20, `18032C370` x20, `18032C750` x20, `18032B9E0` x4,
`180502790` x3, `1807F5DA0` x2, `180512670` x2, `180502850` x2, `1805027D0` x2,
`180502690` x2, `18101C140` x2, then singles `180502750`, `1811B2C80`, `1803B1560`,
`1803EDD20`, `181F45A80`, `1829A72C2`, `1829A72C3`, `1829A72D9`.
Drift: 51 IL note messages/calls are absent from baseline C# (26 `Warning: Method ends
with non empty stack (-28)`, 10 `Warning: 'this' local not found (operand: rcx)`,
6 `Unknown call target operand`, etc.) — i.e. baseline/raw388 and ilspy_all silently
dropped IL diagnostics that are visible in the fresh dump.

### 2. Silent IL-lift defects fixed (they compiled but were semantically wrong)

- **`ClickStep` / `DoStep` wrappers** (`MassageTutorial::ClickStep` IL_0030,
  `DoStep` IL_0030/42/4f): the lifted IL loads uninitialised locals `loc5`/`loc6`/`loc7`
  instead of `ldarg rects/done/phase`, so the iterator fields were always `null`
  (`Func<...> rects2 = default; obj.rects = rects2;`). Reconstructed as direct argument
  assignment (`obj.rects = rects; obj.done = done; obj.phase = phase;`).
- **`Start` / `Replay`**: call site typed the `RemoveAll` predicate `Predicate<object>`
  (CS1661/CS1678) while IL field `<>c::<>9__79_0/80_0` is `Predicate<string>` and
  `seenTutorials` is `List<string>`. Reconstructed as cached static delegate assignment;
  `_003CStart_003Eb__79_0` = `k.StartsWith("massage_")` (HYPOTHESIS from
  `1829A72C2/C3` metadata loads), `_003CReplay_003Eb__80_0` = same predicate.
- **`EndGuide`**: wrote private `ArinRequest.fixedOrder = null` (CS0122); replaced by
  public `SetFixedOrder(null)` (confirmed in raw388 `ArinRequest.cs` line 3654).
- **`Update` / `SetHole`**: lifted `List<T>._size` / `Queue<T>._size` -> `.Count`.
- **`MarkSeen`**: lifted inline `List<string>.Add` internals (`_version/_items/_size/
  AddWithResize`) -> `seenTutorials.Add(key)`.
- **`Area`**: unresolved `Indirect jump: v79 @ rax_v6` on the `auto` delegate path ->
  `return auto();` (HYPOTHESIS marked).
- **`ArousalRects` / `BondRects`**: lifted inline lambdas accessed private
  `MassageGaugeUI` fields; replaced with the canonical cached delegates
  `<>c.<ArousalRects>b__98_0` / `<BondRects>b__99_0` that call public
  `GetArousalRects()` / `GetStatRects()` (raw388 `MassageGaugeUI.cs` confirms both
  public; HYPOTHESIS-equivalent marked).
- **`PickPart`**: reconstructed from IL 10047-10199 (`FindObjectsByType<TargetManager>`
  loop returning `wanted` when active and not `except`, else first other `partKey`).
- **`PainRects`**: IL tail lost after `Invalid instruction: 90 ... 0x180589560`;
  reconstructed by symmetry with intact `StiffRects` as `PartRects(<PainRects>b__113_0)`.
- **`PartRects`**: unresolved indirect call `match @ rcx +18` -> `match(tm.partKey)`;
  exact-type guard `GetType() == typeof(RectTransform)` -> `as RectTransform`
  (both HYPOTHESIS marked).
- **`ClickStep.MoveNext` / `DoStep.MoveNext` / `GuideTip.MoveNext`**: state machines
  reconstructed from IL blocks with `Indirect call` delegate invocations restored
  (`rects?.Invoke()`, `rects()`, `done()`, `phase()`), scrambled dispatch decoded
  (states 1/2/3), and lost ShowCard arguments marked HYPOTHESIS (`key + "_body"`, `false`).
  `GuideTip.MoveNext` also restores the `skipButton.SetActive(false)` /
  `blocker.SetActive(true)` / `WaitForSeconds(0.25f)` / clicked-wait loop and the
  `[MassageTutorial] {0} after guide skipped (skip={1}, seen={2}, targets={3})` debug log
  (lost `il2cpp_value_box` args).
- **`CreateImage` / `CreateText`**: IL expands the `params Type[]` of
  `GameObject(string, params Type[])` with unresolved stelem helpers
  (`@18032B9C0/@18032C370`); real call sequence is intact:
  `new GameObject(name, typeof(RectTransform), typeof(Image|Text))` ->
  `transform.SetParent(parent, false)` -> `GetComponent<Image|Text>()` -> property
  setters (`color/raycastTarget`; `fontSize/color/alignment/supportRichText/
  raycastTarget/horizontalOverflow/verticalOverflow/font` with
  `LanguageManager.GetCurrentFont()` and `Resources.GetBuiltinResource<Font>("LegacyRuntime.ttf")`
  fallback — matches raw388 lines 5860-5895).
- **`ShowCard`**: `string.Format("{0} / {1}", step, total)` restored after lost
  `il2cpp_value_box` calls (HYPOTHESIS marked); `skipButton.SetActive(guideRunning)`,
  `ApplyTexts()`, `cardGroup.alpha = 0f`, `LayoutRebuilder.ForceRebuildLayoutImmediate`,
  `StopCoroutine("CardInRoutine")`, `StartCoroutine("CardInRoutine")` from IL.
- **`AutoNextRects` / `HandlePartChanged`**: reconstructed from IL (`UIManager.NextRect`
  + `TimeGaugeUI` transform `as RectTransform`; `PartCondition.Instance.IsInPain(part)`
  after `Method not found @180502750`; HYPOTHESIS marked).
- **`ctor`**: `dimColor = (Color)0` (int stored into Color in lifted IL) ->
  `default(Color)` with HYPOTHESIS comment (exact RGBA not recoverable).

### 3. Remaining blockers — 147 errors / 173 markers in 7 methods (all IL-loss)

| method | lines | errors | markers | main error codes | IL-loss cause |
|---|---|---:|---:|---|---|
| `BuildUI()` | 2933-3814 | 84 | 63 | CS0030 60, CS0019 13, CS0029 7, CS0266 2, CS0246 1, CS0165 1 | lifted `Type[]`/`Color`/`Vector2` operand corruption (`(nint)typeof(...)`, `(Type[])val`, `(float)val`, `(Color)(obj10 - 80)`), unresolved `@18032B9C0/@18032C370/@18032C750`, `Unsafe.As` compares, `throw type` on `Type` |
| `ApplyTexts()` | 3840-4087 | 25 | 32 | CS0030 17, CS0029 4, CS0266 3, CS0023 1 | `(nint)val`/`(float)color` casts, private field loads via unmanaged memory notes, `obj++` on object |
| `CardPosition(Rect, Vector2)` | 4118-4246 | 13 | 3 | CS0030 9, CS0019 2, CS1510 1, CS0023 1 | `(float)val`/`(float)size` Vector2->float corruption, `num2 ^ -0f` float XOR (sign-bit trick), `Unsafe.As<object,UIntPtr>` compares, uninit `obj` |
| `SetHole(List<RectTransform>)` | 4247-4270 | 1 | 0 | CS0030 1 | IL type-corrupted (`//IL_0053 Expected F4 got I4`, `//IL_00c5 Expected VT got F4`, `//IL_00cf Expected VT got Ref`); `hole = (Rect)num2` not recoverable (`targets.Count` fixed) |
| `ApplyHole(Rect)` | 4271-4382 | 8 | 4 | CS0030 4, CS0019 4 | `(float)Vector2.one * 5000f`, `h.width = (float)Vector2.zero`, `^ -0f` float XORs, lost Rect component operands |
| `ScreenBounds(List<RectTransform>)` | 4399-4563 | 9 | 8 | CS0030 3, CS0019 3, CS0246 1, CS1620 1, CS0103 1 | missing generated closure `_003C_003Ec__DisplayClass126_0` (helper `<ScreenBounds>g__Add|126_0` exists at IL 18066-18385), `(nint)Camera`, `ScreenPointToLocalPointInRectangle` `ref` vs `out`, `Unsafe.As` UIntPtr compares, lost `Add` call |
| `VisibleRect(Graphic)` | 4564-4623 | 7 | 12 | CS0030 5, CS1510 2 | `(nint)typeof(Text)`/`(nint)graphic` compares, `Unsafe.As<object,UIntPtr>(ref (object)num5)` |

Additional non-error markers kept intentionally: `IsCalm` (14 markers: unresolved
`@180502690/@180502790/@1805027D0/@180502850`), `Update` (unresolved static getters),
`FollowSceneFade` (`@1803EDD20`), `LateUpdate` (unmanaged field loads) — they do not
produce compile errors but the referenced methods cannot be recovered from the lifted IL.

### 4. Verification delta (full tree)

- Baseline `C:\taming\baseline_wave3` (`base.json`): 388 sources / 271 refs,
  12,849 errors, 111 files with errors, 277 zero-error files; MT 420 errors / 639 markers.
- Candidate `clean7.cs`: 12,576 errors, 111 files with errors, 277 zero-error files;
  MT 147 errors / 173 markers.
- `verify_delta.json`: tree delta -273; per-file error diffs only
  `MassageTutorial.cs` 420->147; per-file marker diffs only `MassageTutorial.cs`
  639->173; `regressions_other_files` = {}; `regressions_other_files_markers` = {}.
- Caveat: `files_zero_error_zero_markers` (271 base vs 275 cand) is not comparable
  across runs because `compile_real.py` reports error paths with a `tree_abs\` prefix
  while marker keys are relative (this also makes `mt_check.py` print `MT err 0`).
  Use the per-file diff above instead.

## Changes

Branch `agent-60/help-tam16` (2 commits on top of main):
- `524099ce` — checkpoint: `MassageTutorial.wip.cs` = clean4 (258e/234mk), `mt_audit.py`,
  `mt_audit.json`, `mt_audit.md`.
- final deliver commit — updates `MassageTutorial.wip.cs` to clean7 (147e/173mk) and
  refreshes the audit/ledger; adds helper report.

Files in `taming/tam16/helpers/agent-60/`:
| file | bytes | sha256 |
|---|---:|---|
| `MassageTutorial.wip.cs` | 130,492 | `563d81b4b6ad173348dacb44577b37fe8b830eb2f532a3409ef277ab5fe4002f` |
| `REMAINING.md` | 19,510 | `f085a3f4e77815352801380310f6b9b93a3d14d51ca67ecfda6bda8b597b9c43` |
| `mt_audit.py` | 10,506 | `38d93fe86541ab6f7415e532b3a973db53f659ded8cd787cde6d16ad12feb200` |
| `mt_audit.json` | 104,255 | `3c2dc749534bd91e25c4fc7e731a09a7487a64b2ddab0494c796658622b88eb1` |
| `mt_audit.md` | 7,363 | `423dd78b68efac9147d3a948abdda4c9a6053a1e58de16bf96948643b328e89d` |
| `verify_delta.json` | 557 | `56a687ec94c894cea353449799f024a44a8b587287f32ad3dac34bffd5629e01` |
| `notes.txt` | 4,582 | `823c8c6f2a43d2045cd9beb27ff71edad04c3db0612f8550e8909dccbd6fe45f` |

No files outside `taming/tam16/helpers/agent-60/` and this report were changed.
No original game files, binaries or dumps were committed.

## Verification

All commands run on `C:\dgps4-a60` (Windows, Python 3, `C:\taming` wave-3 harness):

1. Reconstruction pipeline (work dir `C:\dgps4-a60\work\tam16`, not committed):
   - `python -X utf8 fix4.py` (clean4 -> clean5; 258e/234mk -> 197e/226mk)
   - `python -X utf8 fix5.py` (clean5 -> clean6; 197e/226mk -> 166e/203mk)
   - `python -X utf8 fix6.py` (clean6 -> clean7; 166e/203mk -> 148e/173mk)
   - `UnityEngine.Debug.Log` qualification in GuideTip (147e/173mk)
2. Full-tree compile:
   `python -X utf8 mt_check.py mt\clean7.cs 15` ->
   `{"rc": 1, "sources": 388, "refs": 271, "errors": 12576, "files_with_errors": 111, "files_zero_error": 277, "files_zero_error_zero_markers": 275}`
   `TOTAL errors 12576 files_with_errors 111 MT err 0 MT markers 173`
   `MT error lines: 147`
   `by code: [('CS0030', 99), ('CS0019', 22), ('CS0029', 11), ('CS0266', 5), ('CS1510', 3), ('CS0246', 2), ('CS0023', 2), ('CS0165', 1), ('CS1620', 1), ('CS0103', 1), ('CS0104', 1)]`
3. Regression delta:
   `python -X utf8 verify_delta.py` -> `base_total_errors 12849`, `cand_total_errors 12576`,
   `tree_delta -273`, `base_files_with_errors 111`, `cand_files_with_errors 111`,
   `regressions_other_files {}`, `regressions_other_files_markers {}`,
   error diffs only `MassageTutorial.cs: 420 -> 147`, marker diffs only
   `MassageTutorial.cs: 639 -> 173`.
4. Independent audit with candidate:
   `python -X utf8 mt_audit.py --candidate mt\clean7.cs --json mt_audit7.json --md mt_audit7.md`
   -> candidate markers 173 (//IL_ 0, ND 124, MNF 49), sha256 `563d81b4...`.
5. Remaining-cluster ledger:
   `python -X utf8 remaining_ledger.py mt\clean7.cs` -> 7 methods, 147 errors; `REMAINING.md`.
6. Baseline for comparison: `C:\taming\baseline_wave3` compiled by the same
   `compile_real.py` (`base.json`: 12,849 errors, 111 files with errors, 277 zero-error
   files, MT 420 errors / 639 markers).
7. Not run here: owner's `verify_override.py` + Roslyn `csaudit` (needs .NET 10 SDK
   built `csaudit.exe`; not built on this VM). Compilation used the same
   `C:\taming\tools\compile_real.py` + `unityrefs\refs2` reference set as the wave-3
   baseline.

## Handoff / Next steps

- If `tam16` is reopened or MT is re-attempted, start from
  `taming/tam16/helpers/agent-60/MassageTutorial.wip.cs` (clean7), not baseline/raw388.
  `REMAINING.md` lists every remaining error line grouped by method.
- Suggested order for the remaining 7 methods:
  1. `VisibleRect` (7e/12mk): rewrite the two `Unsafe.As` compares and `typeof(Text)` /
     `graphic` type checks from IL 16750-16930 (straight-line method).
  2. `ApplyHole` (8e/4mk): decode the `Rect` component operands from IL 15882-16314
     (Vector2 casts and `^ -0f` sign-bit tricks).
  3. `ScreenBounds` (9e/8mk): reconstruct the missing `DisplayClass126_0` closure from
     `<ScreenBounds>g__Add|126_0` IL 18066-18385, fix `ScreenPointToLocalPointInRectangle`
     `out` parameter and the `Add` call.
  4. `CardPosition` (13e/3mk), then `ApplyTexts` (25e/32mk), then `BuildUI` (84e/63mk —
     depends on 8 unresolved addresses and lost `Type[]`/`Color`/`Vector2` operands;
     expect a manual rewrite against IL).
- Do **not** merge `MassageTutorial.wip.cs` as a clean override: it still contains
  124 `NoteDecompilerIssue` calls and 49 `Method not found @` strings and 147 compile
  errors. Any integration must re-run the full-tree compile and confirm 0 regressions.
- Notify owner a52 (`reports/taming/tam16.md`, `taming/tam16/evidence/blockers.*`) that
  agent-60's WIP is on origin at `agent-60/help-tam16` and beats the recorded
  `245e/234mk` state with 147e/173mk and verified 0 regressions.
