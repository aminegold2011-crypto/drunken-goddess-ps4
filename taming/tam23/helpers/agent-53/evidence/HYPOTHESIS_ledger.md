# tam23 slice A — HYPOTHESIS / IL-loss ledger (agent-53)

Recovered assembly: `C:\taming\GameAssemblies\Assembly-CSharp.dll`, 3,726,848 bytes,
SHA-256 `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`.
Evidence basis: raw Cpp2IL-lifted IL (`work/tam23/il_cache/*.il`) and fresh ILSpy
11.3.0.10298 decompile (`C:\taming\ilspy_all`). This ledger records every value,
call, local, or control-flow detail lost in the lifted IL and restored by a
`HYPOTHESIS` comment in the delivered source. No `HYPOTHESIS` item is presented as
directly observed IL.

## PainFlash.cs (9 HYPOTHESIS tags; 4e0b7989…, 11,410 B, 347 lines)

Recovered method RVAs: Flash `0x828b4`, Play `0x82a74`, Run `0x82b88`, SetAlpha
`0x82bcc`, Create `0x82be8`, EdgeSprite `0x83424`, Edge `0x836e8`, OnDestroy
`0x837bc`, `.ctor` `0x83808`, `<Run>d__12::MoveNext` `0x1d0e18`.

| # | Site | What the lifted IL loses / shows | Restored as (HYPOTHESIS) |
|---|---|---|---|
| 1 | `.ctor` `tint` default | Note `Unmanaged memory load: [181F45AC0]` followed by a zero struct store into `tint` | `Color.white`; a zero alpha tint would make the flash invisible |
| 2 | `<Run>d__12::.ctor` | Raw IL inserts a call to the empty `IDisposable.Dispose()` before storing state | Omitted as a Cpp2IL lifting artifact with no observable effect |
| 3 | `<Run>d__12::MoveNext` null guard | IL compares with raw `ceq` against null (not `UnityEngine.Object.op_Equality`); lifted null path allocates `NullReferenceException` and returns a cast artifact | `if ((object)painFlash == null) return false;` |
| 4 | `Flash()` | IL has `Play`'s body inlined against `s_instance` with loads lost as `Unmanaged memory load ... Behaviour+40/+48`; inlined block ends with a non-empty-stack warning and pops the `StartCoroutine` result without storing `_run` | Delegates to `Play()` |
| 5 | `SetAlpha` | IL only loads `_image` and calls `Graphic::set_color`; the `Color` struct construction is lost | `new Color(tint.r, tint.g, tint.b, a)` |
| 6 | `EdgeSprite` pixel `Color32` | Unresolved `Color32` ctor note at RVA `0x1803EDE40`; pixels array filled with computed alpha only | White RGB with computed alpha |
| 7 | `EdgeSprite` `Sprite.Create` structs | Rect/pivot/border defaults lost (`FullRect` and `0u` are present in IL) | `Rect(0,0,130,130)`, pivot `(0.5,0.5)`, border `Vector4(64,64,64,64)` (= EdgePx on all sides; `130 = 64+2+64`) |
| 8 | `Reset()` | Two lost `Method not found @18032C750` calls before `new NotSupportedException()` | Clean `throw new NotSupportedException()` (matches ILSpy 11) |
| 9 | Nested `<Run>d__12` type / `_003C_003E1__state` | IL visibility is private; untouched `PartCondition.cs` directly constructs the type and sets the state field in an object initializer | `public` nested class and `public` state field so `PartCondition.cs` compiles (cross-file improvement 118→106) |

Intact IL verified against the candidate (no HYPOTHESIS needed): `Play` thickness
clamp `thickness > 1f ? thickness : 1f`, `pixelsPerUnitMultiplier = 64f / num`,
null-skip `StopCoroutine(_run)`, `_run = StartCoroutine(Run())`; `Run` state machine
(`inTime` rise, `outTime` quadratic fall `u*u*peakAlpha`, `SetAlpha(0)`, `_run=null`);
`Create` scan (`MaskArea` under `Body`, valid scene, warning
`"[PainFlash] Canvas/Body/MaskArea not found"`), sibling setup, anchor/pivot/sizeDelta
copies, sibling index +1, `Sliced` (`ldc.i4 1`), `fillCenter=true`, `SetAlpha(0)`;
`Edge`: `t=(distance+0.5f)*0.015625f`, clamped, `t*t*t`; `EdgeSprite` texture
130×130 RGBA32 named `"PainFlashEdge"`, Clamp/Bilinear, 16,900 pixels,
`alpha = 255*(1-(1-Edge(d2))*(1-Edge(d1)))`, `Sprite.Create(..., 100f, 0u,
FullRect, border)`; `OnDestroy` reference equality `s_instance == this`.

## MassageGaugeUI.cs (14 HYPOTHESIS tags; c2ce8e85…, 19,726 B, 692 lines)

Recovered method RVAs: get_Instance `0x6e378`, set_Instance `0x6e390`,
get_RelaxationRect `0x6e3ac`, get_ArousalRect `0x6e4cc`, GetGaugeRects `0x6e5ec`,
GetArousalRects `0x6e8d0`, GetStatRects `0x6ea40`, SetSleepDanger `0x6eb90`, Update
`0x6ec44`, Awake `0x6ed3c`, OnDestroy `0x6ee00`, Start `0x6ee54`, RefreshAll
`0x6ee74`, IncrementRage `0x6f498`, SetRelaxation `0x6f58c`, RelaxationCrossRoutine
`0x6f88c`, SetTolerance `0x6f8f8`, AnimateLevelGauge `0x6f9c0`, LevelGaugeRoutine
`0x6fa54`, SetGauge `0x6fad8`, SetSleepFill `0x6fb80`, UpdateRelaxationLabel
`0x6fd24`, SwapRelaxationLabel `0x6ff30`, SetLabelAlpha `0x6ff80`, FadeText
`0x6ffe8`, AnimateSleepFill `0x70048`, `.ctor` `0x700a4`, `<FadeText>d__58::MoveNext`
`0x1c9de8`, `<AnimateSleepFill>d__59::MoveNext` `0x1ca0f0`,
`<SwapRelaxationLabel>d__56::MoveNext` `0x1ca794`,
`<RelaxationCrossRoutine>d__47::MoveNext` `0x1caaf4`.

| # | Site | What the lifted IL loses / shows | Restored as (HYPOTHESIS) |
|---|---|---|---|
| 1 | `.ctor` `sleepDangerColor` | Lost unmanaged load `[181F45A90]` then `ldc.i4.0` store into the field | `(1, 0.25, 0.25, 1)` from the serialized `MassageRoom.unity` value |
| 2 | `SetSleepDanger(false)` | `set_color` struct lost (uninitialized local 6); IL stores only `Color.r` when `SetSleepDanger(true)` captures the base color | `sleepFillBaseColor` captured on `SetSleepDanger(true)` and restored on false |
| 3 | `Update` blink | Native `Mathf.Sin` lost at `@1803B1560`; `Color.Lerp`/`set_color` struct lost (uninitialized local 18). IL keeps `phase = unscaledTime * sleepDangerBlinkSpeed`, `radians = phase*PI`, `radians+radians`, `+1`, `*0.5`, clamp 0..1 | `pulse = Clamp01((Sin(2*phase*PI)+1)/2)`, `Color.Lerp(sleepFillBaseColor, sleepDangerColor, pulse)` |
| 4 | `RefreshAll` / `SetRelaxation` crossing checks and `SetGauge` durations | Previous `shownRelaxation` snapshot locals lost (IL reloads the field after storing it). `RefreshAll` passes uninitialized local 19 as duration to every `SetGauge` while `SetSleepFill` gets the `duration` argument; `SetRelaxation` passes uninitialized local 20 to `SetGauge` while `SetSleepFill` gets its argument | `previousRelaxation` snapshot; `duration` parameter passed to `SetGauge` |
| 5 | `RelaxationCrossRoutine` | Lost native calls at `@181F44CD0` (two) plus `& 0`; split/delay durations are lost locals | `Mathf.Abs` for the `|from-100|/|from-to|` split; `firstDuration` / `secondDuration` locals; `WaitForSeconds(firstDuration)`; state-1 `SetGauge` gets `secondDuration` |
| 6 | `RefreshAll` rage text | IL compares `rageCount < 3`, stores `ldc.i4 3` in local 6, formats `"{0}/{1}"`, and loses the two `il2cpp_value_box` arguments | `$"{Mathf.Min(rageCount, 3)}/3"` |
| 7 | `SetTolerance` | IL calls `Int32.ToString()` on uninitialized local 8 (`ldloca 8`) | `level.ToString()` |
| 8 | `AnimateLevelGauge` | IL stores uninitialized locals 5/6 into the iterator's `duration` and `onLevelUp` fields (`from`, `amount`, `isM` are stored from arguments) | Delegates with the `duration` and `onLevelUp` parameters |
| 9 | `SetGauge` | IL tests uninitialized local 3 (`local3 < 0`) and calls `SetValue(value, local3)` | Uses the `duration` parameter and its `< 0f` branch |
| 10 | `FadeText` iterator `MoveNext` | `Color.Lerp` lost; `set_color` gets uninitialized local 21 (`ldloca 21`) at both fade/target calls | `alpha = Lerp(start, targetAlpha, Clamp01(timer / duration))` (1f fallback when duration ≤ 0) |
| 11 | `UpdateRelaxationLabel` | IL constructs nullable local 19, then stores `ldc.i4 0` into the field (lost `Nullable<bool>` store) and tests its lost null state (local 10) | `wasUnset = !relaxationLabelShowsSleep.HasValue` before assigning `asleep`; first call snaps, later active changes fade |

Intact IL verified against the candidate (no HYPOTHESIS needed): constructor defaults
`0.3`, `6`, `-1`, `20`, `0.4`, `1`; `SetSleepDanger(true)` base-color capture and
danger toggle; `IncrementRage` (rage loss 20, `SetTolerance` args); `SetRelaxation`
non-crossing path and `SetSleepFill` duration resolution; `LevelGaugeRoutine`
interpolation/level-up invoke; `SwapRelaxationLabel` / `SetLabelAlpha` /
`AnimateSleepFill` iterator logic; `UpdateRelaxationLabel` `sleepAsleep` threshold
and label keys; `SetSleepFill` `target`/`immediate`/duration resolution; `Awake` /
`Start` / `OnDestroy` / `RefreshAll` gauge and rect wiring.

## LockerMiniGame/ArinFaceScript.cs (4 HYPOTHESIS tags; cdc61f23…, 7,150 B, 286 lines)

Recovered method RVAs: `Events` `0x13105c`, `Apply` `0x131138`, `Num` `0x1315c4`,
`Load` `0x131654`, `ParseLine` `0x131a1c`,
`<>c__DisplayClass2_0::<Events>b__0` `0x20dfa0`.

| # | Site | What the lifted IL loses / shows | Restored as (HYPOTHESIS) |
|---|---|---|---|
| 1 | `Apply` options `"blush"` / `"contempt"` | Lifted IL has no store to bool locals 38/39 before they are read in `ArinController.SetExpression(eyebrow, eye, mouth, isBlushing, isContempt)`; only `contempt2` (local 4) and `question` (local 5) are stored | `blush = true` and `contempt = true` when their option strings are present |
| 2 | `Num` null path / `Load` failure returns / `ParseLine` | Cpp2IL lowers failure paths to `NullReferenceException` / `IndexOutOfRangeException` cast artifacts (`Num` allocates a fresh `NullReferenceException` for null input and returns a cast artifact; `Load` returns one for missing `TextAsset`/lines) | `throw new NullReferenceException()` for `Num(null)`; `null` return for `Load` failures; normal-input logic matches ILSpy 11 |
| 3 | `Apply` `"contempt2"` / `"question"` helpers | IL calls `ArinStandingLook::Child(ref field at +104/+112, "Contempt2"/"Question")` and `ArinStandingLook::Show`; those methods are private in `ArinStandingLook` | Private `Child(ref Image, string)` / `Show(Image, bool)` helpers mirror the recovered `ArinStandingLook` bodies (fields `contempt2` / `question`) |
| 4 | Nested closure type / public `Apply` | IL marks the nested display class private; untouched `LockerMiniGame/ArinLobbyFlow.cs` `FaceEvents` directly instantiates `ArinFaceScript._003C_003Ec__DisplayClass2_0` and calls `Apply` | Nested type and `Apply`/`Load` made/kept public (cross-file improvement 84→74) |

Candidate selection: the agent-54 `aafe3dfe` candidate was chosen over the agent-11
candidate because agent-11's fails 4 `CS0122` errors (`ArinStandingLook.Child` and
`Show` are private); agent-54's compiles clean with 0 errors / 0 markers.
