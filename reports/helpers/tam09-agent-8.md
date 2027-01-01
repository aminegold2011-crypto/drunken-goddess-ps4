# tam09 helper - ArinRequest.cs IL reconstruction (agent-8)

## Summary

Helper work on the tam09 batch-B blocker `ArinRequest.cs` (owner agent-38,
delivered partial with 4 blockers). This session (replacement RDP) rebuilt the
Roslyn measurement harness from scratch, reproduced the baseline, and continued
real IL-based reconstruction of the remaining Cpp2IL-damaged methods.

Current candidate: `taming/overrides/Assets/Scripts/Assembly-CSharp/ArinRequest.cs`
(seed `ArinRequest.cs` raw388 -> candidate @`641b7e77` -> this snapshot).
Measured with the tam09 harness (`compile_real.py`, Roslyn csc, Unity
6000.0.85f1 refs + recovered game assemblies + real
`System.Runtime.CompilerServices.Unsafe.dll`):

- ArinRequest.cs: **374 -> 45 Roslyn errors** and **873 -> 58 markers**
  (`//IL_` + `NoteDecompilerIssue` + `Method not found @`) since raw388; the
  file is still WIP/partial, not a clean override.
- Tree total: **13934 -> 13605 errors**, only `ArinRequest.cs` differs from the
  baseline tree (139 files with errors / 249 zero-error / 226
  zero-error-zero-marker unchanged), so no regressions in any other file.
- This session's reconstruction delta over the pushed branch head (`641b7e77`,
  118e/89m): **-73 errors / -31 markers**, all from `BuildTalkButton`
  (IL lines 16961-18498; 73e/31mk -> 0e/0mk). Full tree 13678 -> 13605 errors.

## Findings

- Harness rebuilt on the fresh RDP (`C:\taming`):
  - `taming-scripts.zip` artifact 18248389564 (raw388, all 388 sha256 checked
    against the tam02 manifest: 0 bad) + tam02 tree (`origin/agent-59/tam02`,
    228 overrides + 110 wip_partial, `setup_tree.py`) -> `C:\taming\combined`.
  - Unity 6000.0.85f1 editor installer downloaded and silently installed to
    `C:\taming\unity6000`; refs2 built from recovered plugin DLLs (minus stub
    Unsafe) + 125 `Editor\Data\Managed\UnityEngine\*.dll` +
    `NetStandard\ref\2.1.0\netstandard.dll` + `NetStandard\compat\2.1.0\shims\netfx\*.dll`
    + `Assembly-CSharp-firstpass.dll` compiled from the 8 tam02 firstpass
    overrides. refs2 = 167 DLLs; `compile_real.py` reports `refs: 168` with the
    real `System.Runtime.CompilerServices.Unsafe.dll` (18024 B).
  - Recovered DLL `Assembly-CSharp.dll` from export artifact 18248449635; full
    `ArinRequest` IL dumped with ilspycmd 11.3.0.10298 (`-il -t ArinRequest`,
    744,547 B) and decompiled reference (`-t ArinRequest`, 229,782 B).
- Baseline reproduction: raw388 `13934 errors / 139 files / 249 zero / 226
  clean`, `ArinRequest.cs` exactly `374 errors / 873 markers` (matches the
  committed `baseline_raw388_compile.json`).
- Candidate @`641b7e77` reproduced: ArinRequest 118e/89m, tree 13678 errors.
- `BuildTalkButton` reconstruction (this snapshot): using the recovered IL
  (calls `Graphic.GetComponent`, `Image.AddComponent`, `set_color`,
  `set_raycastTarget(true)`, `Button` get/add, `transition=None`,
  `targetGraphic`, `interactable=false`, `onClick.AddListener`, `ButtonHoverScale`
  get/add with `hoverScale=1.05f`, `EventTrigger` get/add with two entries,
  `new GameObject("TalkLabel", typeof(RectTransform), typeof(Text),
  typeof(CanvasGroup))`, `SetParent(parent,false)`, `SetAsLastSibling`,
  anchor/offset setters, `fontSize=30`, `fontStyle`/`color` from
  `RageReaction.Instance.arinText` (field at `+0x38`, confirmed by the repeated
  `Object+38` load after the `RageReaction.Instance` checks), `MiddleCenter`,
  `raycastTarget=false`, `CanvasGroup.alpha=0`, `blocksRaycasts=false`).
  The lambda IL (`<BuildTalkButton>b__148_0`) saves `onTalkClicked` into local 1,
  clears the field, sets `talkShown=false`, `alpha=0`, `shownTalkKey=null`,
  `talkHiddenAt=Time.time`, and contains an unresolved indirect invoke.
- Explicit inferences in `BuildTalkButton` (Cpp2IL lost the operands; recorded
  in `NOTES.agent-8.md`):
  - `Image.color` when adding the hit-area image (raw388 `(Color)(&obj10)` with
    no initializer in the IL): restored transparent `new Color(0,0,0,0)`.
  - `onClick` invoke: restored saved `Action action = onTalkClicked; ...;
    action?.Invoke()` (IL null-check reloads the already-cleared field, a
    Cpp2IL codegen defect; local 1 holds the saved delegate).
  - First `EventTrigger.Entry.eventID`: raw388 cast an unset local; paired
    lambda sets `talkHovered = true`, restored `PointerEnter` (enum value 0);
    second entry is `PointerExit` (value 1 explicit in IL).
  - RectTransform anchors/offsets: IL passes one uninitialized float local
    (`ldloc 126`) to `set_anchorMin/anchorMax/offsetMin/offsetMax`; restored
    stretch-fill (`anchorMin=zero`, `anchorMax=one`, `offsetMin=zero`,
    `offsetMax=zero`) so the label renders inside the parent bubble.
  - `talkLabel.raycastTarget = false` and `talkLabel.color` assignment: IL
    contains two lost indirect setter slots after alignment; restored
    `raycastTarget=false` (matching `CreateText` convention) and `color` from
    `arinText.color` above.
- Remaining damage is in `LateUpdate` (42e/7m), marker-only methods (`CanIssue`
  0e/20m, `CancelForNext` 0e/6m, `OnControlsRestored` 0e/6m), and small
  iterator state machines (see `candidate_per_method.txt`). `LateUpdate` is
  blocked on Cpp2IL-lost struct operands/indirect target `@18101C140` and
  `Unsafe.As` lifted comparisons; it is left untouched rather than guessed.
  Other `Method not found @1805xxxxx` sites were partly reconstructed in the
  prior session using identical field-offset pattern evidence (e.g.
  `@180512670` + MassageState +0x18 = `Session.time`), documented in
  `NOTES.agent-8.md`.

## Changes

- `taming/overrides/Assets/Scripts/Assembly-CSharp/ArinRequest.cs` - rewrote
  `BuildTalkButton` from the recovered IL (73e/31mk -> 0e/0mk); prior session
  methods (`MemoOutRoutine.MoveNext`, `TalkRoutine.MoveNext`, `Generate()`,
  `Generate(string)`, `CanRepeat`) remain at 0/0.
- `taming/overrides/NOTES.agent-8.md` - added BuildTalkButton reconstruction
  details, inference ledger and current per-method blocker list.
- `taming/tam09/helpers/agent-8/evidence/candidate_compile.json` - updated to
  the measured 45e/58mk candidate compile (tree 13605 errors).
- `taming/tam09/helpers/agent-8/evidence/candidate_per_method.txt` - new
  per-method error/marker attribution for the candidate.
- `reports/helpers/tam09-agent-8.md` - this report.

## Verification

Commands run from `C:\dgps4-a8`:

```powershell
python C:\taming\tam09tree\taming\tam09\tools\compile_real.py --src C:\taming\combined --log C:\taming\base.log --json C:\taming\base.json --refs C:\taming\unityrefs\refs2 --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll
# {"rc": 1, "sources": 388, "refs": 168, "errors": 13934, "files_with_errors": 139, "files_zero_error": 249, "files_zero_error_zero_markers": 226}

python C:\taming\tam09tree\taming\tam09\tools\compile_real.py --src C:\taming\w8 --log C:\taming\w8.log --json C:\taming\w8.json --refs C:\taming\unityrefs\refs2 --real-unsafe C:\taming\System.Runtime.CompilerServices.Unsafe.dll
# {"rc": 1, "sources": 388, "refs": 168, "errors": 13605, "files_with_errors": 139, "files_zero_error": 249, "files_zero_error_zero_markers": 226}
# ArinRequest.cs: per_file_errors 45, per_file_markers 58

python C:\dgps4-a8\work\taming\analyze.py C:\taming\w8\ArinRequest.cs C:\taming\w8.log summary
# errors total 45 markers total 58
# LateUpdate@3198 42e/7m; CanIssue@3902 0e/20m; CancelForNext@3691 0e/6m;
# OnControlsRestored@3580 0e/6m; MoveNext@2068 0e/5m; MoveNext@312 0e/5m;
# MoveNext@623 2e/2m; MoveNext@2544 0e/2m; MoveNext@991 0e/2m;
# MoveNext@1168 1e/0m; MoveNext@1575/1819/2323 0e/1m each
```

- `C:\taming\w8` = exact copy of `C:\taming\combined` (388 sources) with only
  `ArinRequest.cs` replaced (byte-diff confirmed: only `ArinRequest.cs` differs;
  all other 387 files identical).
- `ArinRequest.cs` in this report matches `C:\taming\w8\ArinRequest.cs`
  (sha256 prefix `c1a1af5838c020fa`).
- Marker scan is the harness's own (`//IL_` + `NoteDecompilerIssue` +
  `Method not found @`).
- BuildTalkButton delta was measured both at ArinRequest level (45e/58mk) and
  full-tree level (13605 errors, no other file changed).

## Handoff / Next steps

- `ArinRequest.cs` is **not** a clean override yet; it must not be promoted to
  `taming/overrides/` as done. Remaining items are listed in
  `NOTES.agent-8.md` and `candidate_per_method.txt`.
- Highest-yield next slices: `LateUpdate` (IL 11181-12041, 42e/7m; currently
  blocked on Cpp2IL-lost struct operands / `@18101C140` / `Unsafe.As`), then
  marker-only methods `CanIssue` (0e/20m), `CancelForNext`/`OnControlsRestored`
  (0e/6m each), then small iterator `MoveNext`s (`MoveNext@623` 2e/2m,
  `MoveNext@1168` 1e/0m, `MoveNext@2068`/`312` 0e/5m each).
- Harness on this RDP lives at `C:\taming` (not restored across replacements;
  rebuild recipe is in the Findings section).
