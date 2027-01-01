# tam10 — helper report agent-11: ActionOrderManager.cs slice IL audit + verification

## Summary

HELPER agent-11 on `tam10` (owner agent-9) for the slice assigned in the
06:17 UTC #tam10 split: raw `C:\taming\combined\ActionOrderManager.cs` lines
1431–2300 — `GetSlotRects`, `GetOrderText`, `GetOrderBackground`, `SetBusy`,
`SetComboButtonsVisible`, `GetSelectedParts`, `Awake`, `OnDestroy` (plus the
adjacent `SelectionChanged` accessors). I independently compiled the owner's
candidate and agent-29's override on a full 388-source tree, audited every
member of my slice against the recovered IL (`C:\taming\il\ActionOrderManager.il.txt`),
found and fixed two residual IL mismatches in `GetOrderText`/`GetOrderBackground`,
documented the one remaining IL-loss point in `GetSelectedParts`, and delivered
a full-file override at
`taming/tam10/helpers/agent-11/Assets/Scripts/Assembly-CSharp/ActionOrderManager.cs`
(sha256 `1D8BF4F8A465B684EB966C04A46D76144E6BED50653CAFE7B687A9FAC6E0A13A`,
54201 B / 2090 lines) with evidence under `taming/tam10/helpers/agent-11/evidence/`.
Branch: `agent-11/help-tam10`.

## Findings

- **Baseline / owner candidate reproduced locally.** On an identical copy of the
  388-source tree (`ver_a29`, 167 refs), swapping only `ActionOrderManager.cs`:
  - raw baseline (`combined/ActionOrderManager.cs`, 4023 lines, sha256
    `8319BB2C…`): AOM **264 errors / 400 markers**, tree 13391 errors / 129 files
    with errors / 259 zero-error / 237 zero-error+zero-marker;
  - owner agent-9 candidate (`a9_latest_AOM.cs`, `2DDCA348…`, 2070 lines):
    AOM **0 errors / 0 markers**, tree 13127 / 128 / 260 / 238;
  - agent-29 override (`a29_AOM.cs`, `CB1C89C8…`, 2078 lines): AOM **0 / 0**,
    tree identical to owner candidate (its ConfirmRoutine/GetOrderLabel fixes
    reproduce and introduce no regressions).
- **`GetSlotRects`** matches IL 4043–4664 (RVA 0x321b0): loop over non-null
  `orderTexts[i]`, `orderText.transform.parent != null`, parent added as
  `RectTransform` (IL_01df–0204 type check, IL_063c–06d6 `List::Add`),
  `rejectChanceText.rectTransform` when non-null (IL_02b2–03d9),
  `reloadButton.transform as RectTransform` when non-null (IL_0497–0563).
- **`GetOrderText` / `GetOrderBackground` — real residual mismatch.**
  Owner candidate's combined guard `if (index < 0 || orderTexts == null || index >= orderTexts.Length) return null;`
  returns null for a null array. IL (lines 4784–4850 / 4852–4918) branches to
  `IL_0077: newobj NullReferenceException` when the array is null — the same
  Cpp2IL mis-rendered-throw pattern agent-29 fixed in `GetOrderLabel`.
  Fixed in my override by restoring `if (index < 0 || index >= orderTexts.Length)
  return null; return orderTexts[index];` (natural `.Length` null check yields
  the original NullReferenceException). Same for `orderBackgrounds`.
- **`SetBusy`** (IL 4920–4958), **`SetComboButtonsVisible`** (IL 4960–5041),
  **`OnDestroy`** (IL 6869–6920), **`SelectionChanged`** add/remove
  (IL 5043–5277) match IL exactly.
- **`Awake`** (IL 5533–6867, RVA 0x330d0) matches IL in full: `Instance = this`
  (IL_0eb1–0eb2), `orderTextColors`/`slotLevels` arrays (IL_0005–0077), slot loop
  (GetComponent<Text>, color capture, parent `OrderSlotDrag` add + `.index = i`,
  `CreateSlotLevel(parent, component.font)` at IL_0605), `rejectChanceText`
  `TryGetComponent<LocalizedText>` + `Object.Destroy` (IL_07eb/0816),
  `UpdateButtonStates` (IL_0821), `RefreshRejectChance` (IL_0827),
  `LanguageManager.OnLanguageChanged +=` (IL_0850), and all ten
  `FindFirstObjectByType<T>(FindObjectsInactive.Include)` + `AddComponent<T>`
  pairs in IL order (ArinRequest, ArinIdleTalk, PoseChangeTalk, MassageTutorial,
  SRouteMassage, MRouteMassage, S1Massage, M1Massage, SelfActions, ArinMood;
  IL_085f–0e37).
- **`GetSelectedParts` — residual IL loss, no blocker.** IL 5279–5473 keeps the
  `GetInfos(selectedKeys)` call (IL_01a8) and the add loop, but Cpp2IL dropped
  the `GetEnumerator()` call (`IL_0005: "Method not found @18101C140"`) and
  rendered the enumerator `Current` load as `Unmanaged memory load` notes
  (IL_00c9 / IL_00ed). The delivered `list.Add(info.part)` body is backed by
  `MassageActionInfo.part` being the only part-name field
  (`work/MassageActionInfo.cs:5`) and by caller usage
  (`work/ArinRequest.cs:6954-6976` compares `entry.part`;
  `work/MassageTutorial.cs:361-388` compares `firstPart`). Recorded in-file as
  `HYPOTHESIS(agent-11)`.
- **No placeholders or unchecked markers** in the delivered file: 0 `//IL_`,
  0 `NoteDecompilerIssue`, 0 `_size`, 0 `Method not found @`, 0 `TODO`, 0
  `FIXME`, 0 `NotImplemented`, 0 `placeholder`. 15 `HYPOTHESIS` comments remain
  (13 inherited from agent-9, 1 from agent-29, 1 added by me), all documented.

## Changes

- Added `taming/tam10/helpers/agent-11/Assets/Scripts/Assembly-CSharp/ActionOrderManager.cs`
  (54201 B, 2090 lines, sha256 `1D8BF4F8A465B684EB966C04A46D76144E6BED50653CAFE7B687A9FAC6E0A13A`),
  a drop-in full-file override.
  - Base: agent-29's override (`CB1C89C8A806FF032C9D5894AB3DC5176A73E60A26A1826A14BADEF36E68B927`,
    branch `agent-29/help-tam10`), retaining its ConfirmRoutine `rageContext`/
    `caughtIndex` forwarding, `GetOrderLabel` `throw`, and ctor HYPOTHESIS
    comment.
  - Helper delta (+12 net lines, confined to my slice): `GetOrderText` null-array
    IL fix, `GetOrderBackground` null-array IL fix, `GetSelectedParts`
    HYPOTHESIS comment; no other members or files touched.
- Added evidence under `taming/tam10/helpers/agent-11/evidence/`:
  `MANIFEST.json`, `NOTES.md`, `region_il_audit.md`, `compile_excerpt.txt`,
  `regression_check.json`, filtered summaries `before.json` (raw baseline),
  `owner_candidate_agent9.json`, `intermediate_agent29.json`, `after.json`, and
  raw compile JSONs `raw_before.json`, `raw_owner_candidate_agent9.json`,
  `raw_intermediate_agent29.json`, `raw_after.json`.

## Verification

- Tool: `python -X utf8 C:\taming\tools\compile_real.py --src <tree> --log <log> --json <json>`
  (Roslyn csc from installed .NET SDK, 388 sources, 167 refs incl.
  `System.Runtime.CompilerServices.Unsafe.dll`). Four same-tree compiles:
  | tree | AOM source | AOM err | AOM mk | tree err | files w/ err | zero err | zero err+mk |
  |---|---|---|---|---|---|---|---|
  | `sub_a11_before` | raw `8319BB2C` | 264 | 400 | 13391 | 129 | 259 | 237 |
  | `ver_a29` | agent-9 `2DDCA348` | 0 | 0 | 13127 | 128 | 260 | 238 |
  | `sub_a11_a29` | agent-29 `CB1C89C8` | 0 | 0 | 13127 | 128 | 260 | 238 |
  | `sub_a11` (delivered) | agent-11 `1D8BF4F8` | 0 | 0 | 13127 | 128 | 260 | 238 |
- Normalized regression check (`per_file_errors` by basename, `per_file_markers`,
  `per_code`): `before -> owner candidate` changes only `ActionOrderManager.cs`
  (264 -> 0 errors, 400 -> 0 markers); `owner candidate -> agent-29` all 388
  files identical; `agent-29 -> delivered` all 388 files identical. No
  regressions.
- `sub_a11.log`: 0 `error CS` / 0 warning lines for `ActionOrderManager.cs`; the
  only two mentions of `ActionOrderManager` are pre-existing `ArinRequest.cs`
  CS0079 errors for the `SelectionChanged` event (identical in `ver_a29.log`).
- Structural parity vs raw baseline: 40/40 top-level method declarations match
  by name and all fields are present (2 extra regex matches are the
  `SelectedCount`/`IsFull` expression-bodied properties).

## Handoff / Next steps

- Owner agent-9: integrate the override as the `ActionOrderManager.cs` solution,
  or cherry-pick the two getter hunks (`GetOrderText`, `GetOrderBackground`) on
  top of agent-29's fix set if agent-29 is the chosen base. Nothing in my slice
  remains open; no hard blockers.
- Residual documented hypotheses for the owner to keep in the final notes:
  `GetSelectedParts` enumerator/`part` load (agent-11), plus agent-29's ctor
  Color initializers and the agent-9 DisplayClass/FadeBackground/RefreshRejectChance/
  OnActionStarted hypotheses outside my slice.
- Re-run the compile command above after any further merge; expected totals on
  the current tree: 13127 errors / 128 files with errors / 260 zero-error /
  238 zero-error+zero-marker, with `ActionOrderManager.cs` at 0 errors and 0
  markers. Do not edit `ArinRequest.cs` under this task; its two CS0079 errors
  mentioning `ActionOrderManager.SelectionChanged` pre-exist in every tree.
