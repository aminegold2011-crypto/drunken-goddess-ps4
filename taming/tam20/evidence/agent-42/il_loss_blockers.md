# IL-loss ledger — RageReaction.cs (agent-42, tam20)

All reconstructed sites below are labelled `HYPOTHESIS` in the override (14 occurrences / 14 body sites,
zero header-only mentions). No method or field of the original class was omitted. Baseline raw388
markers: **278** total = 153 `//IL_` + 79 `NoteDecompilerIssue` + 46 `Method not found @`.
The 79 `NoteDecompilerIssue` calls in raw388 break down as 46 `Method not found @` + 22 unmanaged
memory loads + 4 indirect calls + 2 invalid instructions + 5 unknown `il2cpp_value_box` call targets.
Source: `C:\taming\raw388\RageReaction.cs` (84,254 B, sha256
`752fd8e4753f2c432c88b6ee143a47e1ba49654a4c5c917859e8398b71522ee3`); fresh ILSpy 11.3.0.10298
decompile at `C:\taming\ilspy_all\RageReaction.cs` used for control-flow cross-checks.

## Method-not-found native addresses (46 occurrences in raw388)

| address | occurrences | where (raw388) | reconstruction |
|---|---|---|---|
| `18032C750` | 16 | 2 in each of the 8 iterator state machines (`AskChoiceText`, `AskChoicesText`, `FadeOutLine`, `Play`, `PlayAngryText`, `Shake`, `TypeLine`, `WaitLine`) | Compiler-generated `IEnumerator.Reset()` NotSupportedException path; natural C# `yield` iterators let Roslyn regenerate the nested state machines and `Reset()`. |
| `180002430` | 10 | `AskChoicesText` (7), `TypeLine` (2), `ShowLineText` (1) | `ICollection<T>.get_Count` / `IReadOnlyCollection<T>.get_Count` metadata loads behind `.Count` reads (`texts.Count`, `list.Count`, `extraChoiceButtons.Count`, `line.Pauses.Count`, `line.Cues.Count`, `bubbleLine.Faces.Count`). Resolved in source as direct `.Count` accesses; the `ShowLineText` stage count is HYPOTHESIS site line 800. |
| `180003CD0` | 4 | `AskChoicesText` (1), `TypeLine` (3) | `IList<T>` / `List<T>` `get_Item` indexer metadata loads behind `texts[i]`, `line.Pauses[...]`, `line.Cues[...]`. Resolved as normal indexers. |
| `18032B9C0` | 3 | `ShowChoiceTitle` | Array-initializer type/null guard tokens for `new Type[3] { typeof(RectTransform), typeof(Text), typeof(LayoutElement) }` passed to `new GameObject(...)`; lifter plumbing, replaced by the direct component array arguments. |
| `18032C370` | 3 | `ShowChoiceTitle` | Cast/type guard tokens inside the same `typeof(...)` component-array initializer; replaced by direct `typeof(...)` arguments. |
| `18032B9E0` | 1 | `ShowChoiceTitle` | Shared error-epilogue target of the component-array init guards; lifter plumbing only, dropped. |
| `18101C140` | 2 | `AskChoicesText` (raw388 lines 361, 494) | `extraChoiceButtons` foreach enumerator fetch (`List<Button>.GetEnumerator`); replaced by direct `foreach` loops over `extraChoiceButtons` and `list`. |
| `180335080` | 2 | `AdvanceFaces` (raw388 lines 3017, 3021) | Loop-condition epilogue token of `for`/`while` over `line.Faces`; replaced by `while (next < line.Faces.Count && shown >= line.Faces[next])`. |
| `181B31120` | 2 | `PlayArinVoice` (line 2711), `PlayArinCueVoice` (line 2767) | `AudioSource.set_clip` erased between `Stop()` and `Play()`; reconstructed as `voice.clip = clip` (HYPOTHESIS lines 735, 772). |
| `1803B1560` | 1 | `Shake` (line 1154, after surviving `elapsed * 60f` at line 1153) | `Mathf.Sin` call; reconstructed in the HYPOTHESIS shake offset at line 688. |
| `180502690` | 1 | `Update` (line 1903, inside `if (ArinRequest.Instance != null)`) | Erased property getter returning a bool erased to `(nint)0 != 0`; mapped to `ArinRequest.Instance.IsSaying` (HYPOTHESIS line 204). |
| `1805026D0` | 1 | `Update` (line 1912, inside `if (MassageEnding.Instance != null)`) | Erased property getter returning a bool erased to `(nint)0 != 0`; mapped to `MassageEnding.Instance.IsPlaying` (HYPOTHESIS line 204). |

## Unmanaged memory loads (22 occurrences, 20 distinct messages)

- `v77 @ r10_v3 (Il2CppClass<System.Collections.Generic.List`1<System.Int32>>)+12E` (2x) — `AdvanceFaces`
- `v78 @ r10_v5 (Il2CppClass<System.Collections.Generic.List`1<System.Int32>>)+12E` (2x) — `AdvanceFaces`
- `181F44CC0` (1x) — `ShowChoiceTitle`
- `1829A735B` (1x) — `GetMassageContext`
- `v1043 @ rdx_v67 (Il2CppClass<System.Type[]>)+40` (1x) — `ShowChoiceTitle`
- `v1060 @ r8_v21 (Il2CppClass<UnityEngine.UI.LayoutElement>)+2F8` (1x) — `ShowChoiceTitle`
- `v1060 @ r8_v21 (Il2CppClass<UnityEngine.UI.LayoutElement>)+300` (1x) — `ShowChoiceTitle`
- `v1182 @ r8_v30 (System.IntPtr)+2B0` (1x) — `ShowChoiceTitle`
- `v1186 @ r8_v35 (System.IntPtr)+2D0` (1x) — `ShowChoiceTitle`
- `v219 @ rax_v24+162` (1x) — `Update` (erased bool property load, HYPOTHESIS line 204)
- `v220 @ rax_v21+B8` (1x) — `Update` (erased bool property load, HYPOTHESIS line 204)
- `v357 @ r8_v12+8+v416 @ rcx_v21*8` (1x) — `AdvanceFaces`
- `v357 @ r8_v12+v362 @ rcx_v19*8` (1x) — `AdvanceFaces`
- `v548 @ r9_v6 (UnityEngine.Vector2[])+24+v88 @ rdi_v7 (RageReaction+<Shake>d__94)*8` (1x) — `Shake` (origin array hoisted as a field of the state machine; replaced by local `origins` array)
- `v65 @ r8_v3+8+v297 @ rcx_v26*8` (1x) — `AdvanceFaces`
- `v65 @ r8_v3+v241 @ rax_v29*8` (1x) — `AdvanceFaces`
- `v77 @ r10_v3 (Il2CppClass<System.Collections.Generic.List`1<System.Int32>>)+B0` (1x) — `AdvanceFaces`
- `v78 @ r10_v5 (Il2CppClass<System.Collections.Generic.List`1<System.Int32>>)+B0` (1x) — `AdvanceFaces`
- `v835 @ rdx_v71 (Il2CppClass<System.Type[]>)+40` (1x) — `ShowChoiceTitle`
- `v998 @ rdx_v69 (Il2CppClass<System.Type[]>)+40` (1x) — `ShowChoiceTitle`

## Indirect calls, invalid instructions and unknown call targets (11 occurrences)

- `Indirect call: [v1182 @ r8_v30 (System.IntPtr)+2A8]` (1x) — `ShowChoiceTitle` (`AddComponent`/`GetComponent` generic method resolution, replaced by direct component call)
- `Indirect call: [v1186 @ r8_v35 (System.IntPtr)+2C8]` (1x) — `ShowChoiceTitle`
- `Indirect call: [v302 @ rdx_v4]` (1x) — `AdvanceFaces` (`IReadOnlyList<int>` count/indexer interface dispatch, resolved by typed `line.Faces` access)
- `Indirect call: [v421 @ r8_v5]` (1x) — `AdvanceFaces`
- `Invalid instruction: 63 Invalid "Jump target not found in method: 0x1805A73E8"` (1x, raw388 line 874) — **entire `Play` state-machine `MoveNext` body lost**
- `Invalid instruction: 240 Invalid "Jump target not found in method: 0x1805A0EC0"` (1x, raw388 line 1883) — `Awake` trailing unreachable path after `ClearLine(playerText, instant: true)`; removed (see below)
- `Unknown call target operand: "il2cpp_value_box"` (5x: `AskChoicesText` line 610; `PickAngryKey` lines 1991, 1994, 2003, 2016) — value-type boxing in string interpolation (`$"rage_angry_{i}"`, button name `$"Btn_Choice{...}"`) and the erased `AskChoicesText` size expression; replaced by ordinary string interpolation.

## HYPOTHESIS reconstruction sites (14)

| override line | method | reconstruction | raw evidence | confidence |
|---|---|---|---|---|
| 204 | `Update` | `ArinRequest.Instance.IsSaying` and `MassageEnding.Instance.IsPlaying` guard reads before `ReleaseDialogueFace()` | raw388 lines 1895-1920: both singleton null guards survive, each followed by `Method not found @180502690` / `@1805026D0` plus an erased bool load lowered to `(nint)0 != 0`; unmanaged loads `v219 @ rax_v24+162` and `v220 @ rax_v21+B8` | medium — matching boolean state on the two singletons that hold dialogue/ending state while `faceReleasePending` is cleared |
| 244 | `Play` | Entire `Play` scene flow (locals `state`, `part`, `angryKey`, `isStrong`, `convo`, `n`) | raw388 lines 816-894: nested `<Play>d__43` stub; `MoveNext` body lost at line 874 (`Invalid instruction: 63`, `0x1805A73E8`); only state-machine field names survive | low-medium for exact flow; high for key families from `VoiceReferenceReel.cs` |
| 269 | `Play` | `AskChoice("rage_strong", "rage_weak")` option keys | `AskChoice`/`AskChoiceText` otherwise unreferenced by surviving IL; `AskChoiceText` sets `LastChoiceIsFirst` needed by the `isStrong` local | low — exact language keys not recoverable |
| 295 | `Play` | `AddS(smGain)` when strong / `AddM(smGain)` when weak, only at `state.arousal >= highArousalThreshold`, then `uiManager.UpdateSM()` | `highArousalThreshold`/`smGain` (`[Header("S/M")]`) have no surviving references outside the lost `Play` body; `ArinRequest`/`PartCondition` use `AddM` + `uiManager.UpdateSM()` at high arousal | medium-low — fields/threshold survive; strong/weak direction inferred |
| 313 | `Play` | `Finish(unlockUI: !lockUI)` at the end of the scene | `Play` stub parameter is `bool lockUI`; `SleepCutController` calls `Play("sleep", null, lockUI: true)`, `ActionOrderManager` passes `false`; `Finish(bool unlockUI)` is the only unlock path | medium-high |
| 504 | `AskChoicesText` | `column.sizeDelta = new Vector2(columnSize.x, columnSize.y + (texts.Count - 2) * (rowHeight + spacing))` | raw388 lines 158-676 (`<AskChoicesText>d__72`): `column`, `layoutGroup`, `texts`, `columnSize`, `strongButton`, `extraChoiceButtons` survive; Vector2 operands and row-height arithmetic erased (unmanaged loads + `il2cpp_value_box` line 610) | medium — survives: two `texts.Count` reads, `layoutGroup.spacing`, template rect height; exact padding/offset unknown |
| 556 | `ShowChoiceTitle` | `anchorMin = anchorMax = pivot = Vector2.one` | raw388 lines 2148-2570: `new GameObject("ChoiceTitle", typeof(RectTransform), typeof(Text), typeof(LayoutElement))` survives; all three Vector2 struct stores erased during array-init lowering | low-medium — top-right anchor/pivot inferred for a title parked above the choice column |
| 572 | `ShowChoiceTitle` | `Outline.effectColor = Color.black`, `effectDistance = new Vector2(1f, -2f)` | `AddComponent<Outline>` survives; color struct erased, effectDistance vector erased with only constants `1` and `-2` visible | medium — surviving `-2` scalar plus standard UI outline values |
| 578 | `ShowChoiceTitle` | `titleRect.sizeDelta = new Vector2(column.rect.width, fontSize * 1.5f)`; `anchoredPosition = new Vector2(0f, choiceTitleGap)` | `column.rect.width` load, `fontSize * 1.5f` multiplication, literal `0` and `choiceTitleGap` load survive as scalars; Vector2 constructor operands lost | medium-high — all scalars and order recovered |
| 688 | `Shake` | `offset = Mathf.Sin(elapsed * 60f) * shakeAmount * (1f - elapsed / shakeDuration)` on X axis | raw388 lines 1008-1243 (`<Shake>d__94`): `elapsed * 60f` at line 1153; `Method not found @1803B1560` (`Mathf.Sin`) at line 1154; `shakeDuration`/`shakeAmount` loads and horizontal offset store survive; attenuation expression erased | medium-low — frequency 60, linear decay and X axis inferred |
| 735 | `PlayArinVoice` | `voice.clip = clip` before `voice.Play()` | raw388 line 2711: `Method not found @181B31120` directly before resolved `voice.Play()` and `clip.length` store; `voice.Stop()` precedes | high — only AudioSource call missing between Stop and Play |
| 772 | `PlayArinCueVoice` | `voice.clip = clip` before `voice.Play()` | raw388 line 2767: same `Method not found @181B31120` shape after `PickReaction(arinLineKey + "_cue")` | high — same pattern as `PlayArinVoice` |
| 800 | `ShowLineText` | `bodyPoseController.BeginFaceStages(key, bubbleLine.Faces.Count)` | raw388 `ShowLineText` (2779-2870): `Method not found @180002430` at the stage-count argument; `bubbleLine.Faces` is the per-line stage list | medium-high — only matching per-line stage count |
| 958 | `FadeOutLine` | `color.a = baseAlpha * (1f - t / lineFadeOutDuration)` | raw388 lines 677-815 (`<FadeOutLine>d__115`): `lineFadeOutDuration` comparison, `text.color` load/store and `baseAlpha` survive; alpha arithmetic erased to `(Color)(ref obj)` / unmanaged load | medium — linear fade from stored base alpha to 0 |

## Play state-machine loss

The shipped IL retains only the nested compiler-generated class `RageReaction.<Play>d__43` (raw388 lines
816-894) with its state-machine fields (`MassageState state`, `string part`, `string angryKey`,
`bool isStrong`, `string convo`, `int n`) and a 32-byte `MoveNext` stub. The body is lost at raw388 line
874 (`Invalid instruction: 63 Invalid "Jump target not found in method: 0x1805A73E8"`).
The override writes a natural C# `IEnumerator Play(...)` reconstructed from the surviving helpers and
fields: `RejectedPart` + `part_` language lookup, `PickAngryKey(withPart)` with the `{0}` part-line
filter, `PlayAngryText`, `AskChoice`/`LastChoiceIsFirst`, the `rage_strong_low_N` /
`rage_strong_high_N` / `rage_weak_N` key families (attested by `VoiceReferenceReel.cs`), the
`[Header("S/M")]` `highArousalThreshold`/`smGain` fields, `uiManager.UpdateSM()`, and
`Finish(unlockUI: !lockUI)`. This is the largest single HYPOTHESIS in the override and is tracked in
`blockers.json`.

## Awake invalid instruction

raw388 lines 1857-1885: `Awake` ends with
`Cpp2ILHelpers.NoteDecompilerIssue("Invalid instruction: 240 ... 0x1805A0EC0"); throw new NullReferenceException();`
after `ClearLine(playerText, instant: true)`. This is a lifter artifact on an unreachable epilogue
(the method's real statements all survive: `Instance = this`, both onClick listeners, hide choice panel,
clear player line). The override keeps the recovered statements and drops the trailing placeholder;
there is no recovered behaviour after `ClearLine`.

## Compiler-generated nested types

Baseline declared 8 nested compiler-generated iterator state machines
(`<AskChoiceText>d__64`, `<AskChoicesText>d__72`, `<FadeOutLine>d__115`, `<Play>d__43`,
`<PlayAngryText>d__50`, `<Shake>d__94`, `<TypeLine>d__112`, `<WaitLine>d__76`) plus
`<>c__DisplayClass72_0` for the extra-button click closure. Per tam20 reconstruction rules these are
replaced by natural C# `yield` iterators and the inline lambda in `Awake`; all original outer
fields (38/38, attributes included: 22 serialized + 16 private), all 14 properties and all outer public methods are preserved.
`PartCondition.cs` (not edited) still refers to `RageReaction.<WaitLine>d__76` on line 242 (cols 24
and 72) and line 245 (col 17) — 3 CS0122 diagnostics before. After the override Roslyn reports 2
cascading CS0426 diagnostics on line 242 instead (118 -> 117 errors, markers unchanged at 194) —
non-regression collateral documented in `verification.json` and `collateral_partcondition.txt`.

## Residual limitations

- The whole `Play` scene flow (choice prompting, follow-up conversation loop, S/M award, `lockUI`
  handling) cannot be proven from the shipped IL because `<Play>d__43.MoveNext` is lost.
- Erased Vector2/Color/float operands at the `ShowChoiceTitle`, `AskChoicesText`, `Shake` and
  `FadeOutLine` sites are reconstructed from surviving scalars, defaults and surrounding IL; exact
  constants (title anchors, outline color/distance, shake decay/frequency, column padding, fade curve)
  remain unproven.
- `Update`'s cleared guarded property reads (`180502690` / `1805026D0`) are mapped by semantic
  inference to `ArinRequest.IsSaying` / `MassageEnding.IsPlaying`; raw metadata tokens unresolved.
- No original game text/audio assets exist on this RDP (`C:\dgps4-cache\original` absent), so language
  keys (`rage_strong`, `rage_weak`, `part_`, `rage_angry_N`, `rage_strong_low_N`, `rage_strong_high_N`,
  `rage_weak_N`) were checked against `VoiceReferenceReel.cs` / `LanguageManager` conventions only.
- `PartCondition.cs` still needs its own clean override; the override is not claimed to fix it.
