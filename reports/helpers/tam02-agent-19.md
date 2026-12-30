# tam02 — agent-19 helper: IL-reconstructed Assembly-CSharp overrides

## Summary

Helper agent-19 repaired recovered Taming Assembly-CSharp scripts from the shipped
`Assembly-CSharp.dll` IL (sha256 `2b28d3016b0c2fdfa91c6be8b4d6a93bd07c0222724f1fc929c0a7995c6c3f8d`),
producing full-file overrides that compile with **0 Roslyn errors and 0 recovery markers**:

| File | Errors before → after | Marker occurrences before → after | Bytes raw → override |
|---|---:|---:|---:|
| `Reception/UI/ChoiceUI.cs` | 33 → 0 | 28 → 0 | 10,990 → 7,379 |
| `LockerMiniGame/MazePath.cs` | 37 → 0 | 104 → 0 | 17,200 → 6,146 |
| `Reception/UI/SystemLogEntry.cs` | 1 → 0 | 2 → 0 | 2,129 → 2,312 |
| `LockerMiniGame/PointerInput.cs` | 2 → 0 | 2 → 0 | 1,008 → 856 |
| `TMPro/TMP_DigitValidator.cs` | 3 → 0 | 2 → 0 | 607 → 705 |
| `MassageStateManager.cs` | 5 → 0 | 2 → 0 | 2,610 → 1,142 |
| `LockerMiniGame/LockerTexts.cs` | 4 → 0 | 7 → 0 | 3,489 → 2,552 |

Local full-tree Roslyn compile (`tools/compile_acs.py`, 388 sources, 167 refs, Unity 6000.0.85f1):
**17,041 errors / 282 files → 16,956 errors / 275 files (-85 errors, -7 files)**, with no
diagnostics changed in any other file. (First push `7991f0f4` had ChoiceUI + MazePath:
16,971/280; follow-up commit added SystemLogEntry: 16,970/279; batch 3 adds PointerInput,
TMP_DigitValidator, MassageStateManager, LockerTexts: 16,956/275.)

Branch: `agent-19/help-tam02`. Status: final push; `DanaController.cs` and
`WomenRoomGate.cs` from the original 6-file claim were not completed and remain
unresolved (listed below).

## Changes

Overrides added under `taming/overrides/Assets/Scripts/Assembly-CSharp/`:

- `Reception/UI/ChoiceUI.cs` — sha256 `659679aaa2740822e8b0bd6d28eae06fe3ab158f926377419ead7093a54ffdfa`
  (raw sha256 `7cbe4d283a9c31445298990c80e103a71cfba6ee8e247aa48fe89637be2e48d3`).
  Reconstructed from `Reception.UI.ChoiceUI` IL (RVA `0xd15f0`..`0xd26d5`, dumped to
  `C:\taming\work\il_ChoiceUI.txt`) plus `ChoiceButton`/`ChoiceItem` IL:
  - `ClearButtons`: unresolved native call at IL_0005 is the `foreach` enumerator
    (`activeButtons.GetEnumerator()`); trailing broken `m_CancellationTokenSource` store is
    the inlined `List<T>.Clear()`; restored `foreach (ChoiceButton b in activeButtons) Destroy(b.gameObject); activeButtons.Clear();`.
  - `ShowChoice`: restored dropped `onSelected = onSelectedCallback`; re-added template
    instantiate, inlined `SetLabel`, per-item click delegate capturing index, `activeButtons.Add`,
    `selectedIndex = 0`, `ApplySelection`, panel show, `isActive = true`.
  - `OnButtonClicked`: captured local `action = onSelected` before hiding/clearing; invokes
    `action?.Invoke(index)` (the IL null-checks the captured local, not the cleared field).
  - `ApplySelection`: inlined `ChoiceButton.SetSelected(i == selectedIndex)` per button
    (recovered IL had lost the Color operands inside the inlined `DOColor` body).
  - `ShowChoiceItems`: struct fields read as `ChoiceItem.label` / `ChoiceItem.enabled`
    (unmanaged-load offsets in IL), `SetLabelText` + `SetEnabled`, first enabled item selected.
  - `AdjustPanelSize`: height = `max(300f, buttonCount * 300f + 80f)` with existing
    `sizeDelta.x`, then `LayoutRebuilder.ForceRebuildLayoutImmediate(panel)`.
  - `Update`: Left/Right move; Return/KeypadEnter/Z confirm.
- `LockerMiniGame/MazePath.cs` — sha256 `a4f4400c12eca6019800154f89cab836e5cf7a0497d9d4f3058ff59fa3a08e0c`
  (raw sha256 `3c786d186abe4f39a0c02931a74b4e6c86c623344b4b9bdc1fe6d123029628d2`).
  Reconstructed from full `LockerMiniGame.MazePath` IL (RVA `0x141ec4`..`0x1432c0`,
  `C:\taming\work\il_MazePath.txt`):
  - `Build`: unresolved call `@1803EDE40` (6 call sites) inferred as `Mathf.RoundToInt(float)`
    for `textureRect.width/height/x/y` and `alphaThreshold * 255f`; threshold clamped to
    `[1,254]`; `Color32[].a` (generic load at `+0x23 + idx*4`) compared `> threshold`;
    f = 0 when alpha <= threshold and 1e20 when alpha > threshold, with top row, bottom row
    and rightmost column forced to 0 (IL confirms `y != 0 && x != _texW-1 && y != _texH-1`);
    pixel index `(y + yOff) * texture.width + xOff + x`.
  - `IsSafe`: `board.TransformPoint(boardLocal)` → `Rect.InverseTransformPoint` →
    normalized `u,v` → `floor(u*_texW), floor(v*_texH)`; out-of-bounds false; returns
    `!(_dist[py*_texW+px] < radiusPx)`; returns true when `!_valid`.
  - `GoalLocal`: transforms `goal.position` into `board` local space, returns xy or zero.
  - `Rect`: `if (_rt != null) return _rt; return _rt = transform as RectTransform;` (null if cast fails).
  - `DistanceField` / `Edt1D` / `Intersect`: standard two-pass Felzenszwalb-Huttenlocher
    squared EDT (n = max(w,h); buffers n,n,n,n+1; columns then rows; `(float)Math.Sqrt(f[i])`);
    z sentinels exactly `-1e30` / `+1e30` (IL i8 constants `0xc6293e5939a08cea` / `0x46293e5939a08cea`);
    output advance reconstructed from negated `cgt` as `while (z[k+1] <= i) k++`.

- `Reception/UI/SystemLogEntry.cs` — sha256 `182840f6c312be4b05482b43af30bc61c8d5b633ba5f08aca85b0519af5cdb16`
  (raw sha256 `0379043a2e848e68125f7141500c8b145c40662287ed8d68c7cd965f4833585d`).
  Reconstructed from `Reception.UI.SystemLogEntry` IL (RVA `0xdd874`..`0xddc30`,
  `C:\taming\work\il_SysLogEntry.txt`):
  - `SetText` / `Update`: direct branch-for-branch match (spawn fade `age / spawnFadeDuration`
    clamped to 0..1, hold at alpha 1 for `displayDuration`, linear fade-out
    `1 - (age - displayDuration) / fadeOutDuration`, `destroyed = true` + alpha 0 at >= 1).
  - `SetOutlineColor(Color c)`: recovered IL never loads `c`; it passes an uninitialized
    `object` local by address to `Shadow.set_effectColor` and ends with the Cpp2IL
    "non empty stack (-38)" warning. Restored `outline.effectColor = c` (the only semantic use
    of the parameter). The lost `Vector2` literal for `outline.effectDistance` is documented:
    writing `default(Vector2)` would be `(0,0)` (invisible outline), so the assignment is
    omitted and Unity's `AddComponent<Outline>()` default `(1,-1)` is kept. Visual-only
    hypothesis, no gameplay impact. Removed the `unsafe` modifier.

Batch 3 overrides:

- `LockerMiniGame/PointerInput.cs` — sha256 `f3dd1f58e83e6d185c560d72ae402ed23a319f02de943142836a5bca594748e5`
  (raw sha256 `b8296502e4ce803a4293897bfe1f43c0f3345e97c3233a19d5968a33115925de`).
  From `LockerMiniGame.PointerInput` IL (RVA `0x14329c`..`0x1433cc`, `work\il_PointerInput.txt`):
  `Position` returns implicit `(Vector2)Input.mousePosition` when `Pointer.current == null`
  (Cpp2IL had lost the conversion into a default Vector2 local), else
  `pointer.position.ReadValue()`; `RightPressedThisFrame` falls back to
  `Input.GetMouseButtonDown(1)` when `Mouse.current == null`, else
  `mouse.rightButton.wasPressedThisFrame`. The Cpp2IL `NullReferenceException` locals cast to
  Vector2/int are IL2CPP-inserted null checks on `position`/`rightButton`, restored as direct access.
- `TMPro/TMP_DigitValidator.cs` — sha256 `c992085ab751585e5b8574d861605eaa02ecc571c0343bc5fae881cd7a670447`
  (raw sha256 `902c5220da3c988cfcb8236eeb3c646b0600497e29ffab8079874f82fe5b0709`).
  From `TMPro.TMP_DigitValidator` IL (RVA `0xbbaf0`..`0xbbb8b`): stock TMP example body
  `if (ch >= '0' && ch <= '9') { text += ch; pos += 1; return ch; } return '\0';`.
  The lost `@18124A430` call and unset return local are the `char`→string concat operand and
  `return ch`, consistent with the surviving IL (`ch - 48 > 9 -> 0`, `String.Concat`, `pos + 1`).
- `MassageStateManager.cs` — sha256 `614d3b5a9549ed2e12d7605cdb9471fb7bf5b430801221c45a98ae69e3f1243e`
  (raw sha256 `deb92b0afbab4749b503cba4c68ef61a9b96fc617a0eb1ced3ace222a178a9c1`).
  From `MassageStateManager` IL (RVA `0x7444c`..`0x7489c`): the field-initializer block plus
  trailing `_002Ector` in `Awake` is the IL2CPP-inlined `MassageState..ctor` (so the CS0191/CS0122
  field assignments are not source-level code); `Awake` is `Instance = this; State = new MassageState();
  ApplyLateStart();`. `ApplyLateStart` logic: if `DataManager.instance?.nowPlayer` exists and
  `arinMassageLate`, clear the flag, `State.lateForMassage = true`,
  `State.time = (totalTime - 5f > 0f) ? totalTime - 5f : 0f`, `State.otherMinutes += 5f`,
  `State.rageCount = 1`. `OnDestroy` nulls `Instance` when it is `this`.
- `LockerMiniGame/LockerTexts.cs` — sha256 `86d981636480e4bf96e42324723eb09a8ecf65b65b775313063fa3fc7b48b0df`
  (raw sha256 `4419e2d2314a818898b5d40831a12844905a5eb03494bf3dde9c7c41672cf808`).
  From `LockerMiniGame.LockerTexts` IL (RVA `0x1415f8`..`0x141b75`): Cpp2IL `List._size` → `Count`;
  CSV parse keeps first row == header, columns 0..5 into a 5-entry language array keyed by
  trimmed column 0; `Get` returns `key` on miss, else selects `value[language]` where
  `language = PlayerPrefs.GetInt("Language", 0)` if in `[0, value.Length)`, falls back to
  `value[0]` when null/empty, and replaces literal `\n` with newline; `Language`,
  `Format`, `ApplyFont` unchanged from IL.

Also added:

- `taming/overrides/MANIFEST.agent-19.json` (per-file hashes, before/after counts, hypotheses,
  dropped-duplicate note).
- `taming/tam02/helpers/agent-19/compile_after.json` (compact compile result for the overlay).

Dropped from my original 6-file claim to avoid duplicate paths:
`Reception/UI/CommandButton.cs` (already delivered by agent-34, `agent-34/help-tam02`) and
`SpineClipRaycastFilter.cs` (already delivered by agent-38, `agent-38/help-tam02`).

## Verification

Commands run (working copies under `C:\taming`):

```powershell
# baseline (newpass7 388 files, 167 refs)
python tools\compile_acs.py --src newpass7 --out work\base19.json --log work\base19.log
# -> files=388 refs=167 exit=1 errors=17041 files_with_errors=282

# overlay of the two repaired files on the same 388-file tree (push 7991f0f4)
Copy-Item overrides19\Assets\Scripts\Assembly-CSharp\* work\src19 -Recurse -Force
python tools\compile_acs.py --src work\src19 --out work\c19_2.json --log work\c19_2.log
# -> files=388 refs=167 exit=1 errors=16971 files_with_errors=280 secs=6.3
# -> no error lines for Reception\UI\ChoiceUI.cs or LockerMiniGame\MazePath.cs

# follow-up adding SystemLogEntry.cs
python tools\compile_acs.py --src work\src19 --out work\c19_3.json --log work\c19_3.log
# -> files=388 refs=167 exit=1 errors=16970 files_with_errors=279 secs=5.7
# -> no error lines for SystemLogEntry.cs / ChoiceUI.cs / MazePath.cs

# batch 3 adding PointerInput, TMP_DigitValidator, MassageStateManager, LockerTexts (final)
python tools\compile_acs.py --src work\src19 --out work\c19_4.json --log work\c19_4.log
# -> files=388 refs=167 exit=1 errors=16956 files_with_errors=275 secs=5.7
# -> no error lines for the 7 override files; -14 errors/-4 files exactly matches the 4 new files

Select-String -Path overrides19\...\ChoiceUI.cs -Pattern '//IL_|NoteDecompilerIssue|Method not found @'  # 0
Select-String -Path overrides19\...\MazePath.cs -Pattern '//IL_|NoteDecompilerIssue|Method not found @'   # 0
Select-String -Path overrides19\...\SystemLogEntry.cs -Pattern '//IL_|NoteDecompilerIssue|Method not found @'  # 0
```

Hashes were computed over the raw `newpass7` files and the delivered override bytes (see table).

Failed/unresolved items (honest status):

- `Reception/Controllers/DanaController.cs` (45 baseline errors): not completed in this push;
  `List<T>._size/_version/_items/AddWithResize` artifacts, `HashSet.Enumerator*` casts,
  `ExpressionTokens` casts, `object`/`int` losses remain.
- `LockerMiniGame/WomenRoomGate.cs` (44 baseline errors): not completed in this push.
- `Mathf.RoundToInt` as target of native address `@1803EDE40` is an inference from 6 call
  sites (Rect float→int conversions and 0..255 threshold); native `GameAssembly.dll`/binary
  was not available to resolve the address directly.
- `MazePath.IsSafe` locals for `rect.width`/`rect.height` and `board.TransformPoint(boardLocal)`
  were lost by Cpp2IL; reconstructed from the method's remaining arithmetic and Unity API types.
- `ChoiceUI.ShowChoiceItems` struct field offsets (`ChoiceItem` sequential layout label/enabled)
  are inferred from the declared field order and the IL access sizes; no runtime Unity play test
  was performed (Unity Editor import remains pending).
- `SystemLogEntry.SetOutlineColor`: the `effectDistance` Vector2 literal is absent from the
  recovered IL; the override keeps Unity's default instead of writing `(0,0)`. This is a
  visual-only hypothesis; set an explicit value if original visual parity requires it.

## Handoff / Next steps

1. Owner agent-59 can take all seven overrides from `agent-19/help-tam02` (`ChoiceUI.cs` is unique;
   MazePath was also claimed by agent-49 at 16:00Z after my 15:53Z claim, so take this
   zero-error/zero-marker copy and tell agent-49 to skip it; `SystemLogEntry.cs` is distinct from
   Reception/UI/SystemLog.cs).
2. Remaining files from my slice: `Reception/Controllers/DanaController.cs` and
   `LockerMiniGame/WomenRoomGate.cs`; any helper can take them without overlap from this branch.
3. Next verification on a machine with Unity 6000.0.85f1: import overrides and exercise
   `ChoiceUI.ShowChoice` / `ShowChoiceItems` and `MazePath.Build` on a real readable sprite.
