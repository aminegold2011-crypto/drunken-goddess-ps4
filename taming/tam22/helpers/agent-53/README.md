# tam22 helper drop — agent-53

Clean 0-error / 0-active-marker full-file override for cluster H, reconstructed from the
recovered `Assembly-CSharp.dll` IL (Cpp2IL-lifted IL + ILSpy 11.3.0.10298 decompilation)
plus the raw stripped source (field/method signatures and custom attributes). Branch:
`agent-53/help-tam22`.

## Round 1 — `WRMY/Lobby/SpeakerFocus.cs`

- `Assets/Scripts/Assembly-CSharp/WRMY/Lobby/SpeakerFocus.cs` — **107 -> 0 errors**,
  **221 -> 0 active markers**, 12,506 bytes, 425 lines, sha256
  `f7cd10fec169b74f524f874b6a9323888c7be3a0800af8bd84c6bf27a59df3d0`.
- Identical copies committed at:
  - `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/SpeakerFocus.cs`
  - `taming/tam22/helpers/agent-53/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/SpeakerFocus.cs`

Full-tree 388-source Roslyn compile on the wave-3 merged baseline (271 references):
errors **12,849 -> 12,742 (-107)**, files_with_errors **111 -> 110**,
files_zero_error **277 -> 278**, zero-error+zero-marker **271 -> 272 (+1)** strict
normalized maps and raw harness scalar (owner-ledger scalar **275 -> 276**, see count note
in the helper report / `evidence/verification.json`), active markers
**23,496 -> 23,275 (-221)**, hard markers **0 -> 0**, **0 regressions in any other file**
(all 388 per-file error and marker maps diffed), and only `WRMY/Lobby/SpeakerFocus.cs`
differs between the before/after trees. Per-code error delta matches the baseline
`SpeakerFocus.cs` error histogram exactly (CS0030 38, CS0019 23, CS0037 13, CS0266 10,
CS0023 9, CS0117 5, CS1061 3, CS0123 2, CS0234 2, CS1510 2 = 107); 27/27 conservation
checks pass including zero parse-error diagnostics in both full-tree logs.

IL source: recovered `Assembly-CSharp.dll` 3,726,848 bytes, sha256
`7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`; ilspycmd
11.3.0.10298 IL dump (3,127 lines) covers 18 methods + nested `Actor..ctor`:
SetNudge 0x19af50, SetZoom 0x19b01c, GetZoom 0x19b148, Register 0x19b198,
OnSceneLoaded 0x19b1f0, OnEnable 0x19b378, OnDisable 0x19b3ac, OnSpeaker 0x19b3e0,
OnDestroy 0x19b44c, LateUpdate 0x19b55c, Target 0x19be0c, PlayerCastFocused 0x19bf78,
SpeakerCast 0x19bfc4, GetActor 0x19c0a0, Apply 0x19c87c, LoadNames 0x19cb28,
.ctor 0x19ce0c, .cctor 0x19ce7c, Actor..ctor 0x22c4e8.

HYPOTHESIS-labelled spot (header notes of the override and `evidence/manifest.json`):

- `Apply(Actor, float)`: Cpp2IL's lift preserves the method skeleton, the three inlined
  `Mathf.Clamp01` 0..1 bounds tests on `focus`, field accesses
  (`graphics`/`baseColors`/`rect`/`baseScale`/`basePos`/`stageOffset`/`stageScale`), the
  `Zooms`/`Nudges` `TryGetValue` lookups, the `a.rect.rect` read and the setters
  (`Graphic.color`, `localScale`, `anchoredPosition`), but lost every float/vector
  arithmetic operand (Color/Vector3/Vector2 values come from unwritten stack slots/locals).
  Reconstructed from the serialized tooltips and field names:
  - brightness = `Mathf.Lerp(dimBrightness, 1f, focus)` multiplied into rgb, alpha untouched;
  - scale = `a.baseScale * (Mathf.Lerp(dimScale, 1f, focus) * zoom * a.stageScale)`,
    `zoom = Zooms` value or `1f`;
  - position = `a.basePos + a.stageOffset + nudge * focus` with
    `y += Mathf.Lerp(dimOffsetY, 0f, focus)`, `nudge = Nudges` value or `Vector2.zero`.
  - The `a.rect.rect` read had its only use lost in lifting and is not reconstructed.
  - The three clamp sites line up one-to-one with the three Lerp calls.
  - Alternative formulas (e.g. `Color.Lerp`, unweighted nudge, other multiplication order,
    or a rect-height/pivot term from the lost `rect` use) cannot be excluded without the
    original native library or an asset behavior capture; this is documented as a blocker,
    not claimed as exact.

Recovered from IL without formula loss (summary; full list in
`evidence/manifest.json` `il_recovered`):

- Fields/attributes/initializers, including the five `[Tooltip]`/`[Range]` attributes,
  `playerCast = "Player"`, `NamesFile = "Localization/SpeakerNames"`, nested private
  `Actor` class with `focus = 1f` / `stageScale = 1f`.
- `SetNudge`: `offset.sqrMagnitude < 1E-10f` (ldc.r4 9.9999994E-11f) -> `Nudges.Remove`,
  else set. `SetZoom`: inlined `Mathf.Approximately(zoom, 1f)` -> `Zooms.Remove`, else set.
  `GetZoom`: `TryGetValue` ? zoom : `1f`.
- `Register` (`[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]`):
  `UnityAction<Scene, LoadSceneMode> handler = OnSceneLoaded; SceneManager.sceneLoaded -= handler; SceneManager.sceneLoaded += OnSceneLoaded;`.
- `OnSceneLoaded`: `FindObjectsByType<RectTransform>(FindObjectsInactive.Include, FindObjectsSortMode.None)`,
  name `"StandingCG"`, scene equality (missing helper `@181B8AB00` = `Scene.op_Equality`),
  `AddComponent<SpeakerFocus>()` when missing.
- `OnEnable`/`OnDisable`: `DialogueManager.SpeakerChanged += / -= OnSpeaker`.
- `OnSpeaker`: `_speaker = speaker; if (speaker == null) { Suspended = false; Zooms.Clear(); }`.
- `OnDestroy`: reset `stageOffset`/`stageScale`, `Apply(actor, 1f)` for each actor.
- `LateUpdate`: `step = duration > 0f ? Time.unscaledDeltaTime / duration : 1f`;
  child loop; `Target(child.name)` unless `!useFocus || Suspended`; smoothing only when
  `active && actor.wasActive`; `Mathf.MoveTowards(actor.focus, target, step)`;
  `ChatStage.Active || ChatStage.Preview` layouts via `ChatStage.TryGet(child.name, out cast)`
  (`stageOffset = cast.offset`, `stageScale = cast.scale > 0f ? cast.scale : 1f`), reset
  otherwise; `Apply(actor, actor.focus)`. The two missing calls `@1804CDF20` are
  `ChatStage.Active`.
- `Target`: null speaker -> 1, empty speaker -> 0, lazy `LoadNames()`, trim speaker, lookup,
  `(value == playerCast) ? playerCast : value`, case-insensitive prefix match -> 1 else 0.
- `PlayerCastFocused` and `SpeakerCast`: private and uncalled in the class; retained for
  fidelity (`SpeakerCast` lifted NRE "returns" are Cpp2IL artifacts for `return null`).
- `GetActor`: cached actor validation (null graphic -> `Apply(actor, 1f)`, remove, rebuild),
  `as RectTransform`, base scale/pos/colors capture, world-corner min/max `bottomY`/`topY`
  via `InverseTransformPoint` (lift notes had `Unmanaged memory load` placeholders for the
  min/max stores; reproduced as y-range update).
- `LoadNames`: warning string, CSV split on `\n`, skip header, strip `\r`, split `,`,
  cast = col 0 trimmed, aliases = remaining cols split on `|` trimmed, alias -> cast map.

## Round 2 - `OptionButtons.cs`

- `Assets/Scripts/Assembly-CSharp/OptionButtons.cs` - **93 -> 0 errors**,
  **175 -> 0 active markers**, 29,438 bytes, 1,070 lines, sha256
  `f2b2c0dbc612adb7790bd7aa2febb13e99f65941b8ff7111305d1e4c8d322250`.
- Identical copies committed at:
  - `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/OptionButtons.cs`
  - `taming/tam22/helpers/agent-53/Assets/Scripts/Assembly-CSharp/OptionButtons.cs`

Full-tree 388-source Roslyn compile on `baseline_wave3` (271 references): errors
**12,849 -> 12,756 (-93)**, files_with_errors **111 -> 110**, files_zero_error
**277 -> 278**, zero-error+zero-marker **271 -> 272 (+1)** strict normalized maps and fresh
raw harness scalar (owner-ledger convention **275 -> 277** after both agent-53 overrides,
see count note in `evidence/OptionButtons/verification.json`), active markers
**23,496 -> 23,321 (-175)**, hard markers **0 -> 0**, **0 regressions in any other file**
(all 388 per-file error and marker maps diffed), and only `OptionButtons.cs` differs
between the before/after trees. Per-code error delta matches the baseline `OptionButtons.cs`
histogram exactly (CS0122 44, CS0030 23, CS0019 7, CS0266 7, CS1061 4, CS0029 3, CS0023 1,
CS0117 1, CS0165 1, CS0272 1, CS1510 1 = 93); 27/27 conservation checks pass including zero
parse-error diagnostics in both full-tree logs.

IL source: recovered `Assembly-CSharp.dll` 3,726,848 bytes, sha256
`7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`; ilspycmd 11.3.0.10298
IL dump `C:\taming\work_53\OptionButtons.il.txt` (9,645 lines, 291,431 bytes, sha256
`2e8c95f116f51a522a7ec1caccecc231e4c6b0a52aa217b28da9cd079e9f5200`); ILSpy 11.3.0.10298
C# decompile `C:\taming\ilspy_all\OptionButtons.cs` (3,023 lines, 80,423 bytes, sha256
`9ae7db83de0de77d3310af14a11daed403f1f1c5b4327410d25062fb13918fce`); raw stripped source
`baseline_wave3\OptionButtons.cs` (2,967 lines, 72,309 bytes, sha256
`8AC56D966BBC9996057B953E389A119A8DD816A245C82D21F61AE704C1EDC240`; identical to raw388).
Method RVAs, iterator MoveNext RVAs and display-class lambdas are listed in
`evidence/OptionButtons/manifest.json` (`il_source.methods` / `iterator_move_next`).

Recovered from IL without body loss (summary; full list in
`evidence/OptionButtons/manifest.json` `il_recovered`):

- Fields/attributes/defaults including constructor constants: `wakeDozeRelaxation = 95f`
  field initializer; ctor assigns `wakeGaugeDuration = 1f`, `buttonFadeDuration = 0.25f`,
  `requestCostSeconds = 20f`, `earlyMaxChance = 50f`, `midRageBelow = 40f`,
  `midAcceptFrom = 70f`, `lateRouteValue = 100f`, `lateHighArousal = 50f`,
  `sRouteBraS = 40f`, `sRoutePantyS = 60f`, `relaxationLoss = 10f`,
  `refusalRelaxationLoss = 5f`, `arousalGain = 15f`, `faceOutOffset = (-700, 0)` (decoded
  `3291414528` = `0xC42F0000`), `slideOutDuration = 0.35f`, `slideInDuration = 0.5f`,
  `slideStagger = 0.12f`, `slideHoldDuration = 0.25f`.
- `TopOn`/`BottomOn`/`RouteKey`/`GetStage`/`GetVisibleButtonRects` (exact
  `transform.GetType() == typeof(RectTransform)` runtime-type check) / `Awake` /
  `CreateWakeButton` structure / `Update` / `IsHidden` / `FadeButton` state machine (except
  comparison mask) / `SetLabel` / `OnWakeButton` / `WakeUp` / `OnClothesButton` /
  `M1UndressRoutine` / `SRouteRoutine` / `LateRoutine` / `WearRoutine` structure / `Say` /
  `ShowTip` / `SetClothes` / `ApplyUndressStats` / `SlideSwap` structure and ordering /
  `Place` skeleton / `Progress` / `EaseIn` / `EaseOut` / `StartleOnCue`.
- Private cross-file API substitutions: `ClearLine(playerText, false)` +
  `ClearLine(arinText, false)` -> `ClearLines()`; `ShowLineText(...)` ->
  `ShowArinText`/`ShowPlayerText`/`ShowArinLine`/`ShowPlayerLine`; `Finish(true)` ->
  `EndTalk()`; `IsPlaying = true; SetUILocked(true)` -> `BeginTalk()`;
  `uiManager.faceTransform` -> `uiManager.FaceTransform`; `button.m_OnClick` ->
  `button.onClick`.

HYPOTHESIS-labelled spots (header ledger, inline comments, manifest `hypothesis_notes`):

- `UndressRoutine`, `EarlyRoutine`, `MidRoutine`, `WakeRoutine` iterator `MoveNext` bodies
  are absent from the lift (prologues with lost jump targets / indirect jumps). Reconstructed
  as inferred flows from recovered fields, tooltips, sibling `GambleRoulette.Roll`/`LastSuccess`
  (present in `baseline_wave3`) and recovered DLL metadata keys (`undress_early_beg_success(_2)`,
  `undress_early_beg_fail`, `undress_huh`, `undress_intro_first_arin`, `undress_stop_bra_new(_2/_seen)`,
  `undress_stop_panty`, `undress_tip_early`, `wake_1_arin_1`, `wake_2_arin_1/2/3`,
  `wake_3_arin_1/2`); no `undress_mid*` keys exist in DLL metadata, so mid wording is inferred.
- `WearRoutine` boxed `n` in `undress_wear_{n}_{player,arin}` key names (keys
  `undress_wear_2_arin`, `undress_wear_6_arin`, `undress_wear_{0}_arin`, `_player` in metadata);
  `SayParts` boxed suffix `n`.
- `CreateWakeButton` centered `anchoredPosition` midpoint between top/bottom buttons;
  `SlideSwap` lost `Place` vector arguments, lost home fallback (`MousePositionDebug` artifact
  -> `Vector2.zero`) and unresolved indirect `swap` delegate call; `Place` =
  `home + offset * amount`; `FadeButton` `step < Mathf.Abs(delta)` mask;
  constructor `bodyOutOffset` popped constant `3298983936` decodes to `-1300f` ->
  `(-1300, 0)`; lifted NRE/IndexOutOfRange `returns` at `TopOn`/`BottomOn`/`RouteKey`/`GetStage`
  null paths and `GetVisibleButtonRects` loop end replaced by safe defaults/list return.

Evidence (`taming/tam22/evidence/agent-53/OptionButtons/`, mirrored under this drop's
`evidence/OptionButtons/`): `build_evidence.py`, `compile_before.json`, `compile_after.json`,
`verification.json`, `manifest.json`, `compile_run.txt`, `baseline_OptionButtons_errors.txt`.

Count note (same convention as agent-47): `compile_real.py` computes
`files_zero_error_zero_markers` by matching `per_file_errors` keys against tree-relative
`per_file_markers` keys. In the owner-ledger run the error keys carried a `baseline_w3\`
prefix, so the scalar counted every zero-marker file including 4 baseline error files with
zero markers: owner-ledger scalar **275 baseline / 276 after one clean override**
(271 + 4 / 272 + 4). The fresh compiles in this evidence set were run from
`C:\dgps4-a53`, so csc emitted absolute paths, `compile_real.py` normalized them to
tree-relative keys, and the raw scalar matches the strict normalized-map count
**271 baseline -> 272** (+1 for SpeakerFocus.cs). The round-2 `OptionButtons.cs` fresh
compiles also normalized keys: strict maps **271 -> 272** (+1 for OptionButtons.cs alone),
raw scalar matching; the owner-ledger scalar convention adds the same 4 baseline error files
with zero markers, so after both agent-53 overrides it would read **277** (strict 273 + 4;
276 after SpeakerFocus alone). Evidence records normalized map count, raw harness scalar
and owner-ledger scalar.

Evidence:
- Round 1 (`taming/tam22/evidence/agent-53/`, mirrored under this drop's `evidence/`):
  `compile_before.json`, `compile_after.json`, `verification.json`, `manifest.json`,
  `compile_run.txt`, `baseline_SpeakerFocus_errors.txt`, `build_evidence.py`.
- Round 2 (`taming/tam22/evidence/agent-53/OptionButtons/`, mirrored under this drop's
  `evidence/OptionButtons/`): `compile_before.json`, `compile_after.json`,
  `verification.json`, `manifest.json`, `compile_run.txt`,
  `baseline_OptionButtons_errors.txt`, `build_evidence.py`.

Helper report: `reports/helpers/tam22-agent-53.md` (copy: `helper-report.md`).

For owner a57: copy the required paths under `Assets/Scripts/Assembly-CSharp/` over the
merged tree: `WRMY/Lobby/SpeakerFocus.cs` and `OptionButtons.cs`; both apply cleanly on the
wave-3 merged baseline with 0 regressions and no other files were touched.
