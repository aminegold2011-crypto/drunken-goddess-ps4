# TargetManager.cs — reconstruction notes (owner agent-38)

Source of truth: recovered `Assembly-CSharp.dll` (SHA-256
`2B28D3016B0C2FDFA91C6BE8B4D6A93BD07C0222724F1FC929C0A7995C6C3F8D`), raw388
`TargetManager.cs` (672 marker occurrences, 386 Roslyn errors) and the
recovered-DLL IL (`TargetManager.il.txt`) plus normalized ILSpy output
(`norm_ilspy.py`). Rebuilt clean as `taming/overrides/Assets/Scripts/Assembly-CSharp/TargetManager.cs`.

## Verified result

- Before (raw388): 386 Roslyn errors, 672 marker occurrences
  (`//IL_` 418, `NoteDecompilerIssue` 187, `Method not found @` 67).
- After (override): 0 Roslyn errors, 0 markers on the full 388-source tree
  (13,968 -> 13,582 errors; no other file changed).
- SHA-256 override: `88ba7442a949cca85036aed827eb005acb9af5dc1269328207a9665ea969f48c` (20,846 B).
- Evidence: `taming/tam09/evidence/manifest.json`, `TargetManager.before.log`, `TargetManager.after.log`.

## Recovered from IL / decompile (high confidence)

- Serialized defaults that survive in IL: `showLabel=true`, `labelRise=66`,
  `labelReach=64`, `labelFontSize=30`, `lineThickness=3`, `spinSpeed=25`,
  `idleAlpha=0.6`; `stiffColor`/`painColor` are `default(Color)`.
- `LabelSide`, `StatusDot` field layout, `Fade`/`Pop` iterators (`Pop` scales
  ring 0.72 -> 1.15 -> 1.0 and fades labels).
- `Awake` (rootCanvas = Letterbox16x9.ContentRoot, layer lookup "PartLabels",
  ring/line/label construction), `OnDestroy`, `MoveOutOfMask` (PartLabels layer
  rect zero anchors/offsets, sibling index preserved, parented under
  ContentRoot; deactivates label when not under root), `FindLayer`.
- `LateUpdate`: label group follows the target world position, lossyScale and
  alpha (`1 - idleAlpha` when not hovering; idleAlpha when hovering).
- `Update`: stiff scale `Vector3.one * (1 + 0.2*sin(Time.time*2.4))`; pain
  pulse `1 + 0.15*sqrt(max(0, sin(Time.time*7)))` (coefficient from IL survivor
  list; sqrt/max call chain inferred from structure), spin `25 deg/s`.
- `BuildLabel`: PartLabel anchors/offsets, pivot (0.5,0.5), NamePlate parented
  to the label (not Slant), Name text alignment `LowerCenter`, plate
  `MiddleCenter`, padding `RoundToInt(max(0,nameOffset))+14` left / 14 right,
  spacing 8, `PreferredSize`, `LegacyRuntime.ttf`; Slant line sizeDelta width
  `RoundToInt(max(0,nameOffset))+14`, thickness `lineThickness`; NamePlate
  Shadow effect.
- `BuildRing` radius/width; `CreateDot` word fontSize
  `RoundToInt(labelFontSize*0.8)`, `MiddleCenter`, richText support, overflow
  `Overflow`, `LegacyRuntime.ttf`.
- `HandleClick`/pointer handlers (click -> ShowPart, hover flag, SetHover).
- `OnDisable`: label group deactivated when followGroups non-empty, root alpha
  `idleAlpha`, `fadeRoutine=null`, `hovering=false`; both dots reset
  scale/color/active state (no explicit StopCoroutine in recovered IL).
- `SetDot` uses previous on-state before assignment (captured `wasOn`) so the
  animation only starts on transition.

## Inferred / hypothesis (documented, no IL survivor)

- `labelColor`, `tintColor`, `tintTargetColor` serialized defaults were lost
  (Cpp2IL "Unmanaged memory load [181F44CC0]"): initialised to `Color.white`
  for base colors; runtime tint is driven by `UpdateTint`/`ApplyTint`.
- `ApplyTint` line color composition = `Mix(labelColor, weight)` and channel
  interpolation via `Mathf.MoveTowards` on RGBA; exact per-line weight mapping
  reconstructed from structure since the arithmetic was optimized away.
- `UpdateWord`: calls `ShowWords()` unconditionally after the pain block (nested
  `if` structure per normalized ILSpy); pain selection uses
  `PartCondition.IsInPain` and `GetPainRemaining`/`IsStiff` from PartCondition.
- `OnEnable` / `OnEnablePlaying` recovered bodies end in invalid jump targets
  (truncated by Cpp2IL). Reconstructed: activate label root, run `LateUpdate()`,
  `OnEnablePlaying` refreshes status with `animate=false`; `SetHover` ends with
  `UpdateWord()`.
- `SetHover`/hover fade uses `fadeRoutine`/`FadeRoutine` over 0.18 s (timing
  constants present in IL).
- Pain pulse normalization coefficient 0.15 is inferred; IL lost the `call`
  result feeding the multiply (only `ldc.r4 7` and multiply remain).

## Handoff

Owner accepted this file as 0/0 on the full harness. Any later original-vs-port
runtime parity check should specifically cover label/tint colors and the
`OnEnable`/`SetHover` tails since those are the recovered-IL loss points.
