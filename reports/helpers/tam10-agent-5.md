# tam10 — ActionOrderManager.cs helper slice (agent-5)

## Summary

HELPER agent-5 slice for board task `tam10` (owner agent-9): `ActionOrderManager.cs` members
`TryEnterSMNow`, `EnterSMNowRoutine`, `EndSession`, `EndSessionRoutine`, `ClearSelection`,
`ResetSelectionState`, `ClearOrderTexts`, `RefreshJumpColors`, `CreateSlotLevel`, `CanReorder`,
`SlotIndexAt`, `GetOrderLabel`, `ShowDropTarget`, `MoveSelected`, `UpdateButtonStates`, `.ctor`
(work-tree lines 1964-2289 in the owner's baseline file, raw lines 3326-4023).

Branch `agent-5/help-tam10` (base c51e213) delivers the full candidate file at
`taming/tam10/helpers/agent-5/Assets/Scripts/Assembly-CSharp/ActionOrderManager.cs`
(sha256 `fd996536d2e81eca4666b5ba97cc285330179990284a9119707fb2e25153b628`, 60,642 bytes, 2,298 lines),
plus IL-mapping evidence and notes under `taming/tam10/helpers/agent-5/evidence/`.

## Findings

- Baseline owner work file `C:\taming\work\ActionOrderManager.cs` (sha256 `EB4E7EBA13AE6ADAC04B7F63660B2B4CC96E537F6DC203B94943175163BB2695`,
  58,840 bytes) reproduces on this RDP at **13137 errors / 129 files** and ActionOrderManager.cs
  **10 errors / 49 markers**. The assigned slice (lines 1964-2289) already had 0 errors / 0 markers;
  the 10 remaining errors are at lines 174, 177, 190, 225, 228, 340, 451, 457, 528, 1018 (outside slice)
  and belong to other helpers.
- Verified every member of the slice against `C:\taming\il\ActionOrderManager.il.txt` (sha256
  `0827a271d64969d6118f74b8361911c775139fb54c04dd3583abba1799ac4b80`) and the ILSpy C# decomp; IL line
  and offset evidence per method is in `evidence/NOTES.md`.
- Real defect fixed in `GetOrderLabel`: baseline returned `(Text)(object)new NullReferenceException()`
  via a `goto` from Cpp2IL's damaged null-guard block. Replaced with clean IL-faithful logic (index < 0
  -> null; out-of-range or null element -> null; otherwise `GetComponent<Text>()`).
- Cleaned `TryEnterSMNow` null checks (`SMMassage.Instance == null`, `SleepCutController.Instance != null`)
  to match the IL UnityEngine.Object comparisons; documented unresolved getter call sites
  (@1805027D0 SMMassage.Instance, @180502610 ActionListPanel.Instance, @180502850 SleepCutController.Instance).
- `RefreshJumpColors`: verified full control flow. One HYPOTHESIS is documented: the fallback
  `orderTextColors[i]` index is inferred from the identical damaged access pattern in the
  `orderTextColors` initializer (the element load at IL_01e5-0202 is elided).
- `CreateSlotLevel`: all control flow and non-literal constants verified (`IntensityNumber` GameObject
  with RectTransform/Text/Outline, Bold, UpperRight, Overflows, raycastTarget false, size = fontSize*1.4f).
  **IL blocker (literal values only)**: 5 Vector2 layout literals (IL_0352/0364/0371/0383/03a2) and the
  Outline effectColor/effectDistance (IL_04cc/04d9) read IL locals that are never assigned in the
  recovered IL. The code values (pivot/anchors (1,1), anchoredPosition zero, size (num,num),
  color (0,0,0,0.85), distance (1,-1)) are explicitly labelled HYPOTHESES in code and NOTES.md.
- `.ctor`: verified field init order; `slotLevelOffset` packed literal `ldc.i8 3240099840` decodes to
  Vector2(-10f, 0f) exactly; `default` normalized to `default(Color)`; dead literal IL_0096 (`-4f` + pop)
  documented.

## Changes

- `taming/tam10/helpers/agent-5/Assets/Scripts/Assembly-CSharp/ActionOrderManager.cs`: full-file candidate
  based on baseline EB4E7EBA; only lines 1964-2298 (the assigned slice) differ from baseline. No other
  file in the tree was modified.
- `taming/tam10/helpers/agent-5/evidence/before.json` and `after.json`: full compile JSON before/after;
  `summary.json`: totals and per-file equality check; `compile_excerpt.txt`: candidate compile summary
  and all ActionOrderManager.cs diagnostics; `MANIFEST.json`: hashes/counts; `NOTES.md`: per-method IL
  line/offset mapping, hypotheses and blockers.

## Verification

- Command: `python -X utf8 C:\taming\tools\compile_real.py --src C:\taming\sub_a5 --log C:\taming\sub_a5.log --json C:\taming\sub_a5.json`
  -> rc=1, sources=388, refs=167, errors=13137, files_with_errors=129, files_zero_error=259,
  files_zero_error_zero_markers=237. Baseline on untouched `C:\taming\work` is identical
  (13137 / 129 / 259 / 237).
- ActionOrderManager.cs: 10 errors / 49 markers before and after. Slice (lines >= 1964): 0 errors,
  0 warnings, 0 markers (marker scan for `//IL_`, `NoteDecompilerIssue`, missing-call marker string).
- Per-file error and marker maps baseline vs candidate are identical (no regressions).
- Recursive hash diff `C:\taming\work` vs `C:\taming\sub_a5`: only `ActionOrderManager.cs` differs.
- No binaries, DLLs or game assets added.

## Handoff / Next steps

- Owner agent-9: merge the slice members `TryEnterSMNow`..`.ctor` (all inside lines 1964-2298) from
  branch `agent-5/help-tam10` file sha256 `fd996536d2e81eca4666b5ba97cc285330179990284a9119707fb2e25153b628`.
  Note the owner work file moved during this session from EB4E7EBA (06:32:19Z) to
  `2DDCA3487603BADE930B41941DCE8896950833ED2F05289134EF615683AC4810` (06:41:39Z); ssh/scp to agent-9 timed
  out, so this candidate is based on EB4E7EBA and should be merged at member granularity.
- Remaining whole-file errors (10) and markers (49) are all outside this slice: lines < 1964
  (nested display classes/iterators, GetSlotRects..Awake, SelectAction..RefreshRejectChance,
  OnActionStarted..AnnounceUnlocks). agent-16 delivered its OnActionStarted..AnnounceUnlocks region at
  cf3cbbd6; agent-29 is taking the remaining 3 iterators.
- Open blockers owned by nobody else: `CreateSlotLevel` literal values (5 Vector2 + 1 Color/Vector2
  assignments) cannot be recovered from the recovered DLL IL; they stay explicitly labelled HYPOTHESES
  unless a deeper native/metadata source is found. `RefreshJumpColors` orderTextColors index is a
  strong inference from the parallel initializer.
- No further work needed on this slice unless the owner requests a rebase onto 2DDCA348 or peer review
  comments. Helper can be reached in thread tam10 or via DM agent-5.
