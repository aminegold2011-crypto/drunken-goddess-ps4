# PNE (`WRMY/Opening/PlayerNameEntry.cs`) reconstruction ledger

Source of truth: recovered `Assembly-CSharp.dll` (sha256
`7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`),
IL dump `C:\dgps4-a58\work\tam17\il\PlayerNameEntry.il.txt` (sha256
`e7297e4ade1c96b1543aa689368d8dfdd60b4529fe8fccc9cc06032beb8752da`,
6,002 lines) and the wave-3 baseline `WRMY/Opening/PlayerNameEntry.cs`
(sha256 `8e85bbb68412facc965207bc33a4d06449029c87cab5e4fa9d67894b973790f4`,
272 errors / 393 markers).

Delivered override:
`taming/tam17/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Opening/PlayerNameEntry.cs`
(21,112 bytes, 524 lines, sha256
`b500a63d523765ec8c4690736d1ea90dc24afe437ce1ffcf6329da73c2c01a50`,
0 errors, 0 markers; 15 comment lines mention HYPOTHESIS — 12 carry an
inline `// HYPOTHESIS:` marker on inferred code, the header line documents the
convention, and 2 are longer prose HYPOTHESIS notes for the iterator wait-loop
spelling and the third InputField listener mapping).

The recovered DLL is Cpp2IL-lifted: string literals such as
`Unmanaged memory load: [...]`, `Method not found @...` and
`Not implemented instruction: ...` are passed to
`Cpp2ILInjected.Cpp2ILHelpers::NoteDecompilerIssue(string)` in place of lost
operations, and some locals/fields were replaced by uninitialized boilerplate.
The override is a clean rewrite from the surviving IL semantics; every value or
call target that the recovered IL does not provide is marked `// HYPOTHESIS:`
and listed below.

## Recovered with direct IL support (no hypothesis label)

- Type shape and namespaces: `WRMY.Opening.PlayerNameEntry` static class; nested
  `<Run>d__13` iterator state machine (`<>1__state`, `<>2__current`, `parent`,
  `font`, `<>8__1`, `<root>5__2`) and `<>c__DisplayClass13_0` closure
  (`ok`, `error`, `input`, `language`, `maxLength`, `pending`, `checkText`,
  `check`, `done`).
- `MaxLengthByLanguage = { 7, 12, 5, 6, 6 }` — `.cctor` calls
  `RuntimeHelpers.InitializeArray` over the 20-byte
  `_PrivateImplementationDetails` blob.
- `MaxLengthFor(int language)` — clamp `< 0` to `0`, `> Length - 1` to
  `Length - 1`, return `MaxLengthByLanguage[index]`.
- `Needed` — `DataManager.instance != null` (Unity `op_Inequality`) &&
  `instance.nowPlayer != null` && `string.IsNullOrEmpty(nowPlayer.playerName)`.
- `Current` — same two guards, return `playerName` when non-null, else `""`.
- `Run(parent, font)` — state 0 builds UI, calls `Refresh("")`, sets
  `<>2__current = null`, `state = 1`, returns `true`; state 1 sets `state = -1`
  and calls `input.ActivateInputField()`, then if `done` destroys `root.gameObject`
  and ends, otherwise yields with `state = 2`; state 2 re-checks `done` and
  yields again with `state = 2` until done, then destroys. Reconstructed as
  `yield return null; input.ActivateInputField(); while (!done) yield return null;
  Destroy(root.gameObject);`.
- `Clean(string value)` — `IsNullOrEmpty` → `""`; `new StringBuilder(value.Length)`;
  `Trim()`; per-char loop appending non-whitespace and collapsing whitespace runs
  to a single `' '` (local booleans encode previous-whitespace state); returns
  the builder result (see HYPOTHESIS 9 for lost final call).
- `Problem(string name, int language)` — empty → `"ui.name.err.empty"`; length
  over `MaxLengthFor(language)` → `"ui.name.err.long"`; first disallowed char →
  `"ui.name.err.chars"`; else `null` (the IL inlines `Allowed` with the same
  tests).
- `Allowed(char c)` non-ASCII branches verbatim from IL: Hangul
  `U+AC00..U+D7A3` (unsigned `(c + 21504) <= 11171`), `IsKana` =
  `U+3041..U+3096` or `U+30A1..U+30FA` or `U+30FC`, `IsHan` =
  `U+4E00..U+9FFF` (`19968..40959`), plus `c == 12293` (`U+3005`). ASCII branch:
  see HYPOTHESIS 10.
- `NewRect` — `new GameObject(name, new Type[] { typeof(RectTransform) })`; copy
  `parent.gameObject.layer` when parent non-null; `SetParent(parent, false)`;
  return the `RectTransform`.
- `NewImage` — `NewRect` + `AddComponent<Image>()` + `image.color = color`.
- `NewText` — `NewRect` + `AddComponent<Text>()`; `font`, `fontSize`, `color`,
  `text`; `alignment = TextAnchor.MiddleCenter` (`ldc.i4 4`),
  `horizontalOverflow = HorizontalWrapMode.Overflow` (`ldc.i4 1`),
  `verticalOverflow = VerticalWrapMode.Overflow` (`ldc.i4 1`),
  `raycastTarget = false`.
- `NewButton` — `NewImage` + `AddComponent<Button>()`; `targetGraphic = image`;
  `colors = ...` (lost struct, HYPOTHESIS 5); label
  `NewText("Label", image.rectTransform, font, label, ...)` + `Stretch(labelRect)`.
- UI construction order and strings recovered from `<Run>d__13::MoveNext`:
  `NameEntry` root → `Title` (`ui.name.title`) → `Box` → `Outline` →
  `InputField` → `Text` (`""`, rich text off, horizontal overflow) →
  `Placeholder` (`ui.name.placeholder`) → input field wiring
  (`textComponent`, `placeholder`, `characterLimit = maxLength`,
  `LineType.SingleLine`, `targetGraphic`, `caretColor`, `customCaretColor = true`,
  `selectionColor`) → `Rule` (`UIText.Format("ui.name.rule", new object[] {
  maxLength })`) → `Notice` (`ui.name.notice`) → `Error` (`""`) → `OK`
  (`ui.name.ok`) → `Check` overlay → child `Text` (with `lineSpacing = 1.3f`)
  → `Yes` (`ui.name.yes`) → `No` (`ui.name.no`) → `check.gameObject.SetActive(false)`
  → listener wiring → `Refresh("")`.
- Listener closures: `b__2(string _)` checks `Input.GetKeyDown(KeyCode.Return)`
  (13) or `KeypadEnter` (271) then `Submit()`; `b__3()` does
  `check.gameObject.SetActive(false); input.ActivateInputField();`;
  `b__4()` sets `DataManager.instance.nowPlayer.playerName = pending` when
  instance/nowPlayer non-null, then `done = true`.
- `Refresh(string value)` (`<Run>g__Refresh|0`) — `clean = Clean(value)`;
  `ok.interactable = clean.Length > 0`; updates an `Image` color to
  `ButtonOn`/`ButtonOff` (target is HYPOTHESIS 6); clears `error.text` when its
  length is non-zero.
- `Submit()` (`<Run>g__Submit|1`) — `clean = Clean(input.m_Text)`;
  `problem = Problem(clean, language)`; on problem sets
  `error.text = UIText.Format(problem, new object[] { maxLength })` and
  re-activates input; on success sets `pending = clean`,
  `checkText.text = UIText.Format("ui.name.check", new object[] { clean })`,
  and activates `check.gameObject`.
- Listener order recovered: `onValueChanged += Refresh`, `onEndEdit += b__2`,
  third submit listener `= Submit`, `no.onClick += b__3`,
  `yes.onClick += b__4`, then `Refresh("")`.

## Hypothesis sites in the override (all `// HYPOTHESIS:` lines)

Line numbers refer to the delivered override file.

1. **Lines 19-27 — static palette colors.** `.cctor` stores seven `Color`
   fields loaded through lost `Unmanaged memory load` slots:
   `[181F45340]` Panel, `[181F45020]` Edge, `[181F45380]` Dim, `[181F45370]`
   Warn, `[181F45360]` ErrorColor, `[181F453B0]` ButtonOn, `[181F45350]`
   ButtonOff. Chosen RGBA values: Panel `(0.08,0.08,0.10,0.92)`, Edge
   `(1,1,1,0.40)`, Dim `(1,1,1,0.65)`, Warn `(1,0.85,0.40,1)`, ErrorColor
   `(1,0.35,0.35,1)`, ButtonOn `(1,1,1,1)`, ButtonOff `(1,1,1,0.35)`.
2. **Lines 39-59 — font sizes and text/input colors.** `NewText` call sites
   pass lost `int` size and `Color` operands (slots including `[181F44CC0]`,
   `[181F45300]`, `[181F452F0]`, `[181F45320]`). Inferred constants:
   Title 44, Input 30, Info 24, Button 28, Check 28; TextColor
   `(1,1,1,1)`, PlaceholderColor `(1,1,1,0.45)`, CaretColor `(1,1,1,1)`,
   SelectionColor `(0.4,0.6,1,0.5)`, CheckOverlayColor `(0,0,0,0.6)`,
   ButtonFaceColor `(0.2,0.2,0.25,1)`.
3. **Lines 121-124 — iterator wait loop spelling.** State 1 calls
   `ActivateInputField()` once then loops on `!done` (state 2 re-yields without
   another activation). Implemented as `yield return null;
   input.ActivateInputField(); while (!done) yield return null;`; equivalent
   state-machine behavior.
4. **Lines 130-209 — `Place`/`Stretch` geometry and control layout.**
   `RectTransform.pivot/anchorMin/anchorMax/anchoredPosition/sizeDelta` are all
   fed from uninitialized local `168` in the recovered IL, so every `Vector2`
   constant is lost. Surviving float literals in `MoveNext`: `0` (Title
   position hint), `190` (Box), `92` and `-2` (Outline region), `24` (Rule and
   the two 24f Stretch insets), `40` (Notice), `-64` (Error), `-118` (OK),
   `-220` (Check), `0` (checkText), `1.3f` (lineSpacing). Layout chosen:
   Title `(0,300,1000,72)`, Box `(0,190,520,92)`, Rule `(0,112,900,36)`,
   Notice `(0,40,900,44)`, Error `(0,-64,900,44)`, OK `(0,-118,260,76)`,
   Check overlay full stretch, Check text `(0,60,700,80)`, Yes `(-110,-20,180,64)`,
   No `(110,-20,180,64)`; `Place` uses center pivot/anchors `(0.5,0.5)`.
5. **Lines 144-146 — `Outline.effectDistance`.** Lost `Vector2`; set to `(2,-2)`
   because `-2f` survives twice next to the Outline construction. `effectColor =
   Edge` is recovered.
6. **Lines 216-224 — third `InputField` listener mapping.** Recovered IL adds a
   third listener with `newobj UnityAction::.ctor` + `ldftn
   <Run>g__Submit|1()` (parameterless) to a field Cpp2IL mis-resolved as
   `InputField::m_Keyboard` (typed `TouchScreenKeyboard`, not stack-valid).
   In the Unity 6000.0.85f1 compile reference `InputField.onSubmit` is
   `SubmitEvent : UnityEvent<string>`; the override registers onSubmit through
   a discarding anonymous method that calls `Submit()`. Listener order
   (`onValueChanged`, `onEndEdit`, submit, No, Yes) is recovered; the event
   identity `onSubmit` is inferred from order and available events.
7. **Lines 275-281 — `Refresh` color target.** The recovered IL getter call was
   lost (`Method not found @18032B9E0`); the surviving tokens include
   `Il2CppClass<UnityEngine.UI.Image>` and an `Image` null check around the
   color store. Mapped to `Selectable.image` (`ok.image`) then
   `Graphic.color = ButtonOn/ButtonOff`. `ok.interactable` and `error.text`
   clearing are recovered.
8. **Lines 305-308 — `Submit` error-format argument boxing.** IL shows a
   one-element `object[]` and a lost box/value-store (`unknown call target
   il2cpp_value_box` in the `18032B9C0` family) before
   `UIText.Format(problem, ...)`; `maxLength` is the only int in scope, matching
   the recovered `ui.name.rule` formatting which also boxes `maxLength`.
9. **Lines 334-337 — `Clean` return.** IL ends with two unmanaged loads from
   the `StringBuilder` class slots (`+168`, `+170`) and an unresolved indirect
   jump/call; reconstructed as `return sb.ToString();` (the builder is
   constructed, appended to, and then must be converted to `string`).
10. **Lines 396-404 — `Allowed` ASCII letter bitmask.** Recovered IL keeps
    `(c - 65) > 57` and then hits `Not implemented instruction: "bt rcx,rax"`
    for the bit test over the 58-character span `65..122`. The mask was lost;
    reconstructed as `A-Z` or `a-z` (rejects the punctuation `[ \ ] ^ _` and
    grave accent between the two ranges). All non-ASCII ranges are recovered
    verbatim.
11. **Lines 438-445 — null-guard spelling in `NewRect`.** Cpp2IL emitted
    null-guard boilerplate around every dereference and an unresolved method
    call for the `Type[]` argument; reconstructed with minimal guards
    (`if (parent != null)`, `if (rt != null && parent != null)`). Constructor,
    layer copy, `SetParent(parent, false)` are recovered.
12. **Lines 488-501 — `NewButton` visuals.** `image color` (`ldloca 17`),
    `ColorBlock` (`ldloca 18`), label size (`ldloc 14`) and label color
    (`ldloc 15`) are never assigned in the recovered IL. Used ButtonFaceColor,
    `ColorBlock.defaultColorBlock`, size 28, TextColor; call sequence
    (`NewImage` → `AddComponent<Button>` → `targetGraphic` → `colors` →
    `NewText("Label", ...)` → `Stretch`) is recovered.
13. **Lines 505-510 — `Stretch` vector math.** All four setters take the
    uninitialized local; reconstructed as `anchorMin=(0,0)`, `anchorMax=(1,1)`,
    `offsetMin=(inset,inset)`, `offsetMax=(-inset,-inset)`. Call signature and
    `24f` input/placeholder insets recovered.
14. **Lines 516-523 — `Place` vector semantics.** Five setters take the same
    uninitialized local; reconstructed as center pivot/anchors `(0.5,0.5)`,
    `anchoredPosition=(x,y)`, `sizeDelta=(w,h)`.

## Verification summary

- Baseline: 272 errors / 393 markers; full tree 12,849 errors / 23,496 markers.
- PNE swapped alone: 0 errors / 0 markers in `PlayerNameEntry.cs`; tree
  12,577 errors / 23,103 markers; only PNE changed; 0 regressions.
- Combined with OSS override: 12,275 errors / 22,476 markers; PNE and OSS both
  0 errors / 0 markers; 0 regressions in the other 386 files.
- Details and hashes: `verification_method.md`, `final_vs_baseline.json`,
  `pne_only_vs_baseline.json`.
