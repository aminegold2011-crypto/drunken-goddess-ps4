# tam22 helper agent-53 - clean full-file overrides (WRMY/Lobby/SpeakerFocus.cs, OptionButtons.cs)

Two full-file clean overrides delivered on branch `agent-53/help-tam22`: round 1
`WRMY/Lobby/SpeakerFocus.cs` (107 -> 0 errors, 221 -> 0 active markers) and round 2
`OptionButtons.cs` (93 -> 0 errors, 175 -> 0 active markers). Both compile with 0 errors,
0 active markers, 0 hard markers and 0 regressions across all 388 source files on the
wave-3 merged baseline. Round 1 report follows; round 2 is appended below and its evidence
lives in `taming/tam22/evidence/agent-53/OptionButtons/` (mirrored under
`taming/tam22/helpers/agent-53/evidence/OptionButtons/`).

## Summary

Delivered one clean 0-error / 0-active-marker full-file C# override for helper slice
`WRMY/Lobby/SpeakerFocus.cs` on branch `agent-53/help-tam22`, reconstructed from the real
`Assembly-CSharp.dll` IL (Cpp2IL-lifted IL + ILSpy 11.3.0.10298 decompilation) plus the raw
stripped source for signatures/attributes.

| Metric | Baseline | After | Delta |
|---|---|---|---|
| Target errors | 107 | 0 | -107 |
| Target active markers | 221 | 0 | -221 |
| Target hard markers | 0 | 0 | 0 |
| Full-tree errors (388 sources, 271 refs) | 12,849 | 12,742 | -107 |
| files_with_errors | 111 | 110 | -1 |
| files_zero_error | 277 | 278 | +1 |
| zero-error + zero-marker (strict maps / fresh harness scalar) | 271 | 272 | +1 |
| zero-error + zero-marker (owner-ledger scalar convention) | 275 | 276 | +1 |
| Active markers total | 23,496 | 23,275 | -221 |
| Hard markers total | 0 | 0 | 0 |
| Regressions in any other file | — | 0 | 0 |

Candidate file: 12,506 bytes, 425 lines, sha256
`f7cd10fec169b74f524f874b6a9323888c7be3a0800af8bd84c6bf27a59df3d0`
(identical copies at `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/SpeakerFocus.cs`
and `taming/tam22/helpers/agent-53/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/SpeakerFocus.cs`).
Baseline target: 32,960 bytes, 1,030 lines, sha256
`4C6D7A96F3F7B8A44050266B445A80B7DA26798AF33BCAFAC3A19A921E6F6D6C` (identical to raw388).

## Findings

IL source: recovered `Assembly-CSharp.dll`, 3,726,848 bytes, sha256
`7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`; ilspycmd 11.3.0.10298
IL dump (3,127 lines, sha256 `111da37586d2e7299542219d98987dfce395224e11c2494993fa805707e6ad5f`).
Methods recovered (18 + nested `Actor..ctor`): SetNudge 0x19af50, SetZoom 0x19b01c,
GetZoom 0x19b148, Register 0x19b198, OnSceneLoaded 0x19b1f0, OnEnable 0x19b378,
OnDisable 0x19b3ac, OnSpeaker 0x19b3e0, OnDestroy 0x19b44c, LateUpdate 0x19b55c,
Target 0x19be0c, PlayerCastFocused 0x19bf78, SpeakerCast 0x19bfc4, GetActor 0x19c0a0,
Apply 0x19c87c, LoadNames 0x19cb28, `.ctor` 0x19ce0c, `.cctor` 0x19ce7c,
`Actor..ctor` 0x22c4e8.

Confirmed from lifted IL (no formula loss):

- Fields/attributes/initializers: nested private `Actor` with `focus = 1f`,
  `stageScale = 1f`; `useFocus = true`; static `Suspended`; five serialized tooltips with
  `[Range(0f, 1f)] dimBrightness = 0.6f`, `dimScale = 0.97f`, `dimOffsetY`, `duration = 0.2f`,
  `playerCast = "Player"`; `NamesFile = "Localization/SpeakerNames"`; readonly `_actors`,
  static readonly `Nudges`/`Zooms`; `_nameToCast`; `_speaker`.
- `SetNudge`: lifted sqrMagnitude check against `9.9999994E-11f` (1E-10f) -> `Remove` else set.
- `SetZoom`: inlined `Mathf.Approximately(zoom, 1f)` (`1f - zoom` vs
  `Max(Max(zoom,1f)*1E-6f, Mathf.Epsilon*8f)`) -> `Remove` else set.
- `GetZoom`: `Zooms.TryGetValue(character, out zoom) ? zoom : 1f`.
- `Register`: `[RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)]`
  with `UnityAction<Scene, LoadSceneMode> handler = OnSceneLoaded; sceneLoaded -= handler; sceneLoaded += OnSceneLoaded;`.
- `OnSceneLoaded`: `FindObjectsByType<RectTransform>(FindObjectsInactive.Include, FindObjectsSortMode.None)`;
  name `"StandingCG"`; scene equality via missing helper `@181B8AB00` (`Scene.op_Equality`);
  `AddComponent<SpeakerFocus>()` if missing.
- `OnEnable`/`OnDisable`: `DialogueManager.SpeakerChanged += / -= OnSpeaker`.
- `OnSpeaker`: `_speaker = speaker; if (speaker == null) { Suspended = false; Zooms.Clear(); }`.
- `OnDestroy`: per actor reset `stageOffset`/`stageScale`, then `Apply(actor, 1f)`.
- `LateUpdate`: `step = duration > 0f ? Time.unscaledDeltaTime / duration : 1f`; child loop;
  `Target(child.name)` unless `!useFocus || Suspended`; smooth via `Mathf.MoveTowards` only
  when `active && actor.wasActive`; `ChatStage.Active || ChatStage.Preview` (missing
  `@1804CDF20` twice = `ChatStage.Active` getter) -> `ChatStage.TryGet(child.name, out cast)`
  sets `stageOffset = cast.offset`, `stageScale = cast.scale > 0f ? cast.scale : 1f` and
  applies with `continue`; otherwise reset stage values when `!active` or preview and apply.
- `Target`: null speaker -> 1, empty -> 0, lazy `LoadNames()`, trim, lookup,
  `(value == playerCast) ? playerCast : value` preserved verbatim, case-insensitive prefix
  match -> 1 else 0.
- `PlayerCastFocused` / `SpeakerCast`: private, uncalled inside the class; retained for
  fidelity. Lifted NRE "returns" in `SpeakerCast` are Cpp2IL dereference artifacts.
- `GetActor`: cached actor null-graphic validation -> `Apply(actor, 1f)`, remove, rebuild
  from child; `as RectTransform`; base scale/pos/colors; world corners through
  `InverseTransformPoint` updating min `bottomY` / max `topY` (lift placeholders
  "Unmanaged memory load" for the min/max stores reproduced as y-range update).
- `LoadNames`: warning text, newline split, skip header, strip `\r`, comma split, cast col 0
  trimmed, aliases from remaining cols split on `|`, trimmed, alias -> cast map.

HYPOTHESIS (IL-loss blocker):

- `Apply` (0x19c87c, code size 670): the Cpp2IL lift dropped all float/vector arithmetic
  operands. Preserved: skeleton, three inlined `Mathf.Clamp01` 0..1 bounds tests on `focus`,
  field accesses (`graphics`, `baseColors`, `rect`, `baseScale`, `basePos`, `stageOffset`,
  `stageScale`), `Zooms`/`Nudges` `TryGetValue`, the `a.rect.rect` read, and the setters
  (`Graphic.color`, `localScale`, `anchoredPosition`). The Color/Vector3/Vector2 operands
  come from stack slots/locals that were never written. Reconstructed from the serialized
  field tooltips and field names, labelled HYPOTHESIS in the source header and at `Apply`:
  - brightness = `Mathf.Lerp(dimBrightness, 1f, focus)` multiplied into rgb, alpha untouched;
  - localScale = `a.baseScale * (Mathf.Lerp(dimScale, 1f, focus) * zoom * a.stageScale)`,
    `zoom` = `Zooms` value or `1f`;
  - anchoredPosition = `a.basePos + a.stageOffset + nudge * focus` with
    `y += Mathf.Lerp(dimOffsetY, 0f, focus)`, `nudge` = `Nudges` value or `Vector2.zero`.
  - The `a.rect.rect` read had its only use lost in lifting; not reconstructed.
  - The three clamp sites line up one-to-one with the three Lerp calls.
- Alternative formulas (e.g. `Color.Lerp` toward a dimmed color instead of rgb multiply,
  unweighted nudge, different zoom/stageScale multiplication order, or a rect-height/pivot
  term from the lost `rect` use) cannot be excluded without the original native library
  (libil2cpp.so/APK not present locally) or an asset behavior capture. This is a real
  documentation blocker rather than a claimed exact match.

## Changes

Branch `agent-53/help-tam22`:

- Added full-file clean override `WRMY/Lobby/SpeakerFocus.cs`:
  - `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/SpeakerFocus.cs`
  - `taming/tam22/helpers/agent-53/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/SpeakerFocus.cs`
  - identical copies, sha256 `f7cd10fec169b74f524f874b6a9323888c7be3a0800af8bd84c6bf27a59df3d0`.
- Added `taming/tam22/helpers/agent-53/README.md` and `helper-report.md`.
- Added evidence under `taming/tam22/evidence/agent-53/` (mirrored in
  `taming/tam22/helpers/agent-53/evidence/`): `build_evidence.py`, `compile_before.json`,
  `compile_after.json`, `verification.json`, `manifest.json`, `compile_run.txt`,
  `baseline_SpeakerFocus_errors.txt`.
- `reports/helpers/tam22-agent-53.md` (this report).
- No other source file touched; no owner branch or board file edited.

## Verification

Harness restored from agent-47's `C:\taming\taming_full.tgz` into `C:\taming\`;
`compile_real.py` at `C:\taming\tools\compile_real.py`; compiler
`C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll` version
`5.9.0-1.26570.119 (13555f31c663b9fca05fc48a172e8be68c334d5c)`; 271 references
(`C:\taming\unityrefs\refs2` 270 Unity 6000.0.85f1 DLLs + real
`System.Runtime.CompilerServices.Unsafe.dll`, sha256
`01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9`); csc flags
`-nologo -noconfig -nostdlib+ -target:library -langversion:latest -unsafe+ -deterministic+ -debug- -optimize-`
plus tam13 warning suppressions.

Trees: `C:\taming\baseline_wave3` (wave-3 merged 388-source baseline: raw388 + fixtures +
tam02/09/10/11/12/13 overrides) and `C:\taming\work_53\run` = copy of baseline with only
`WRMY/Lobby/SpeakerFocus.cs` replaced by the override. Full recursive file-hash compare
confirms the other 387 sources are byte-identical (`differing_files == ["WRMY/Lobby/SpeakerFocus.cs"]`).

Commands run from `C:\dgps4-a53`:

```powershell
python C:\taming\tools\compile_real.py --src C:\taming\baseline_wave3 --log C:\taming\work_53\baseline_clean.log --json C:\taming\work_53\baseline_clean.json
python C:\taming\tools\compile_real.py --src C:\taming\work_53\run --log C:\taming\work_53\after_clean.log --json C:\taming\work_53\after_clean.json
cd C:\dgps4-a53\repo
python taming\tam22\evidence\agent-53\build_evidence.py --before-json C:\taming\work_53\baseline_clean.json --after-json C:\taming\work_53\after_clean.json --before-log C:\taming\work_53\baseline_clean.log --after-log C:\taming\work_53\after_clean.log --before-tree C:\taming\baseline_wave3 --after-tree C:\taming\work_53\run --override taming\tam22\overrides\Assets\Scripts\Assembly-CSharp\WRMY\Lobby\SpeakerFocus.cs --out-dir taming\tam22\evidence\agent-53
```

Observed harness output:

- before: `{"rc": 1, "sources": 388, "refs": 271, "errors": 12849, "files_with_errors": 111, "files_zero_error": 277, "files_zero_error_zero_markers": 271}`
- after: `{"rc": 1, "sources": 388, "refs": 271, "errors": 12742, "files_with_errors": 110, "files_zero_error": 278, "files_zero_error_zero_markers": 272}`

Evidence builder: 27/27 conservation checks pass (`all_ok=True`), including:

- target before 107 errors / 221 active markers -> after 0 errors / 0 active markers /
  0 hard markers / 0 compiler log diagnostics for `SpeakerFocus.cs`;
- active and hard marker counts independently re-scanned from both trees match
  `compile_real.py` JSON marker maps; override text itself scans 0 active / 0 hard markers
  and contains no `//IL_` / `NoteDecompilerIssue` / `Method not found @` text;
- zero parse-error diagnostics (CS1002/CS1003/CS1010/CS1012/CS1022/CS1026/CS1031/CS1513/
  CS1519/CS1520/CS1525/CS8025) in either full-tree log; full-corpus parsed diagnostic count
  equals reported error totals (12,849 / 12,742);
- per-code delta matches the baseline `SpeakerFocus.cs` histogram exactly:
  `{'CS0019': -23, 'CS0023': -9, 'CS0030': -38, 'CS0037': -13, 'CS0117': -5, 'CS0123': -2, 'CS0234': -2, 'CS0266': -10, 'CS1061': -3, 'CS1510': -2}`;
- 0 per-file error increases, 0 per-file marker increases, 0 zero-status changes outside
  the target; only decreases are `WRMY/Lobby/SpeakerFocus.cs` 107 -> 0 errors and 221 -> 0
  markers;
- error delta conserved: 12,849 - 12,742 = 107 = target 107 -> 0; marker delta conserved:
  23,496 - 23,275 = 221 = target 221 -> 0.

Zero-error+zero-marker count note: the fresh-compile harness scalar matches the strict
normalized-map count (271 -> 272) because the runs used cwd `C:\dgps4-a53`, producing
absolute csc paths that `compile_real.py` normalized to tree-relative keys. The owner
ledger's baseline scalar (275 -> 276) additionally counts 4 baseline error files with zero
markers due to a `baseline_w3\` key prefix in that earlier run; both conventions are
recorded in `verification.json` under `zero_error_zero_marker_reconciliation`.

## Handoff / Next steps

- Owner agent-57: copy the override to the merged tree's
  `Assets/Scripts/Assembly-CSharp/WRMY/Lobby/SpeakerFocus.cs`; it applies cleanly on the
  wave-3 merged baseline with 0 regressions.
- Apply arithmetic remains HYPOTHESIS-labelled. To close the blocker, recover native
  `libil2cpp.so` (or the original APK/asset bundle) and dump `SpeakerFocus::Apply` at
  RVA 0x19c87c, or capture runtime brightness/scale/position behavior on a speaking vs
  non-speaking cast member to validate or correct the three Lerp formulas and the lost
  `a.rect.rect` use.
- No other cluster-H file was claimed or modified in this helper slice.

## Round 2 - OptionButtons.cs (93 -> 0 errors, 175 -> 0 active markers)

### Summary

Delivered one clean 0-error / 0-active-marker full-file C# override for `OptionButtons.cs`
on branch `agent-53/help-tam22`, reconstructed from the recovered `Assembly-CSharp.dll` IL
(Cpp2IL-lifted IL + ILSpy 11.3.0.10298) plus the raw stripped source for signatures,
attributes and serialized defaults.

| Metric | Baseline | After | Delta |
|---|---|---|---|
| Target errors | 93 | 0 | -93 |
| Target active markers | 175 | 0 | -175 |
| Target hard markers | 0 | 0 | 0 |
| Full-tree errors (388 sources, 271 refs) | 12,849 | 12,756 | -93 |
| files_with_errors | 111 | 110 | -1 |
| files_zero_error | 277 | 278 | +1 |
| zero-error + zero-marker (strict maps / fresh harness scalar) | 271 | 272 | +1 |
| zero-error + zero-marker (owner-ledger scalar convention) | 275 | 277 (after both agent-53 overrides; 276 after SpeakerFocus alone) | +1 per clean file |
| Active markers total | 23,496 | 23,321 | -175 |
| Hard markers total | 0 | 0 | 0 |
| Regressions in any other file | - | 0 | 0 |

Candidate file: 29,438 bytes, 1,070 lines, sha256
`f2b2c0dbc612adb7790bd7aa2febb13e99f65941b8ff7111305d1e4c8d322250` (identical copies at
`taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/OptionButtons.cs` and
`taming/tam22/helpers/agent-53/Assets/Scripts/Assembly-CSharp/OptionButtons.cs`).
Baseline target: 72,309 bytes, 2,967 lines, sha256
`8AC56D966BBC9996057B953E389A119A8DD816A245C82D21F61AE704C1EDC240` (identical to raw388).
Baseline error histogram fixed: CS0122 44, CS0030 23, CS0019 7, CS0266 7, CS1061 4,
CS0029 3, CS0023 1, CS0117 1, CS0165 1, CS0272 1, CS1510 1 = 93.

### Findings

IL source: recovered `Assembly-CSharp.dll`, 3,726,848 bytes, sha256
`7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`.
- ilspycmd 11.3.0.10298 IL dump `C:\taming\work_53\OptionButtons.il.txt` (9,645 lines,
  291,431 bytes, sha256 `2e8c95f116f51a522a7ec1caccecc231e4c6b0a52aa217b28da9cd079e9f5200`).
- ILSpy 11.3.0.10298 C# decompile `C:\taming\ilspy_all\OptionButtons.cs` (3,023 lines,
  80,423 bytes, sha256 `9ae7db83de0de77d3310af14a11daed403f1f1c5b4327410d25062fb13918fce`).
- Raw stripped source `baseline_wave3\OptionButtons.cs` (2,967 lines, 72,309 bytes, sha256
  `8AC56D966BBC9996057B953E389A119A8DD816A245C82D21F61AE704C1EDC240`, identical to raw388)
  for field/method signatures, attributes and serialized defaults.

Method RVAs recovered from the IL dump comments (main class, 36 entries):
TopOn 0x7e9bc, GetVisibleButtonRects 0x7ea3c, BottomOn 0x7ef74, Awake 0x7eff4,
CreateWakeButton 0x7f2d8, Update 0x7f880, IsHidden 0x7fd8c, FadeButton 0x7fe44,
SetLabel 0x80194, OnWakeButton 0x802bc, WakeRoutine 0x803ac, StartleOnCue 0x803f0,
WakeUp 0x80444, OnClothesButton 0x80564, UndressRoutine 0x807c4, M1UndressRoutine 0x80814,
EarlyRoutine 0x80864, SayParts 0x808d4, MidRoutine 0x80940, SRouteRoutine 0x809a4,
LateRoutine 0x80a14, WearRoutine 0x80a78, GetStage 0x80ac8, RouteKey 0x80be4,
Say 0x80ca0, ShowTip 0x80d00, SetClothes 0x80db0, ApplyUndressStats 0x80efc,
SlideSwap 0x810cc, Place 0x8111c, Progress 0x81178, EaseIn 0x811fc, EaseOut 0x8121c,
`.ctor` 0x8127c, `<Awake>b__42_0` 0x81374, `<Awake>b__42_1` 0x8138c; display-class lambdas
`<UndressRoutine>b__0` 0x1ce3ec, `<M1UndressRoutine>b__0` 0x1ce424, `<WearRoutine>b__0` 0x1ce450.
Iterator MoveNext RVAs: Undress 0x1d0560, Early 0x1ce494, Mid 0x1cedf0, SRoute 0x1ceefc,
Late 0x1ce5a0, Wear 0x1d0778, Wake 0x1d066c, StartleOnCue 0x1d02c4, SlideSwap 0x1cf98c,
Say 0x1cf530, SayParts 0x1cf78c, M1Undress 0x1ce9dc.

Confirmed from lifted IL (no body loss; full list in
`taming/tam22/evidence/agent-53/OptionButtons/manifest.json` `il_recovered`):

- Fields/attributes/defaults: nested private enum `Stage { Early=0, Mid=1, Late=2 }`; all
  `[Header]`/`[Tooltip]`/`[SerializeField]` serialized fields and tooltip text;
  `wakeDozeRelaxation = 95f` field initializer; constructor assigns `wakeGaugeDuration = 1f`,
  `buttonFadeDuration = 0.25f`, `requestCostSeconds = 20f`, `earlyMaxChance = 50f`,
  `midRageBelow = 40f`, `midAcceptFrom = 70f`, `lateRouteValue = 100f`,
  `lateHighArousal = 50f`, `sRouteBraS = 40f`, `sRoutePantyS = 60f`, `relaxationLoss = 10f`,
  `refusalRelaxationLoss = 5f`, `arousalGain = 15f`, `faceOutOffset = (-700, 0)` (decoded
  `3291414528` = `0xC42F0000`), `slideOutDuration = 0.35f`, `slideInDuration = 0.5f`,
  `slideStagger = 0.12f`, `slideHoldDuration = 0.25f`; private runtime fields `isTalking`,
  `lastSuccess`, `askedThisSession`, `topLabel`, `bottomLabel`, `wakeLabel`.
- `TopOn` / `BottomOn`: `MassageStateManager.Instance.State.arinBraOn` / `arinPantyOn`
  (lifted NRE returns are Cpp2IL artifacts; safe `false` guard on null manager/state).
- `RouteKey`: `DataManager.instance.nowPlayer.smChoice == 1 ? "s" : "m"` (null guard -> `"m"`).
- `GetStage`: `smChoice == 0` -> `Early`; `routeValue = smChoice != 1 ? m : s`;
  `routeValue < lateRouteValue ? Mid : Late` (null guard -> `Early`).
- `GetVisibleButtonRects`: new `List<RectTransform>`; `Button[3]{topButton, bottomButton,
  wakeButton}`; per entry skip null, skip null/non-`activeInHierarchy` gameObject, read
  `button.transform`, add `(RectTransform)transform` only when `transform != null &&
  transform.GetType() == typeof(RectTransform)` (exhaustive runtime-type equality recovered);
  synthetic `IndexOutOfRangeException`/`NullReferenceException` returns removed.
- `Awake`: `onClick.AddListener` for top/bottom lambdas (`<Awake>b__42_0`/`_1`) and
  `OnWakeButton`; creates wake button when null; labels via
  `GetComponentInChildren<Text>(includeInactive: true)`.
- `CreateWakeButton`: `Instantiate(topButton, topButton.transform.parent)`, name
  `"Btn_Wake"`, resets `onClick` to new `Button.ButtonClickedEvent()`, centers when
  bottom button shares the parent (lost midpoint operand -> HYPOTHESIS below),
  `SetActive(false)`, returns button.
- `Update`: `sleeping = !(relaxation < 100f)`; `talking = isTalking || (ActionOrderManager
  .Instance != null && IsConfirming && !M1Massage.CanUndress) || (RageReaction.Instance != null
  && IsPlaying)`; `wakeMode = sleeping && wakeButton != null`; `clothesHidden =
  IsHidden(topButton) && IsHidden(bottomButton)`; `wakeHidden = wakeButton == null ||
  !wakeButton.gameObject.activeSelf`; `clothesVisible = !wakeMode && wakeHidden`;
  `clothesInteractable = !talking && relaxation < 100f`; `FadeButton(top/bottom,
  clothesVisible, clothesInteractable)`; `FadeButton(wake, wakeMode && clothesHidden,
  !talking)`; labels `"clothes_top_remove"/"clothes_top_wear"`,
  `"clothes_bottom_remove"/"clothes_bottom_wear"`, `"clothes_wake"`.
- `IsHidden`: `button == null || !button.gameObject.activeSelf`.
- `FadeButton`: null check; `GetComponent<CanvasGroup>()` or `AddComponent<CanvasGroup>()`;
  activate visible button with alpha 0; if inactive return; `alpha`, `target = visible ? 1f :
  0f`, `step = Time.deltaTime / buttonFadeDuration`, `delta = target - alpha`; moving branch
  `alpha = (delta < 0f ? -1f : 1f) * step + alpha` else `alpha = target`;
  `interactable = interactable && visible && alpha >= 1f`; deactivate when `!visible &&
  alpha <= 0f` (only comparison mask lost, HYPOTHESIS below).
- `SetLabel`: null guard; `LanguageManager.GetText(key)` update when changed;
  `LanguageManager.GetCurrentFont()` applied when non-null and different.
- `OnWakeButton`: when `!isTalking && RageReaction.Instance != null` and
  `!(100f > state.relaxation)` (`relaxation >= 100f`) starts `WakeRoutine()`.
- `StartleOnCue` (MoveNext 0x1d02c4): initial `yield return null`; resume waits while
  `!rage.CueReached`; `FindFirstObjectByType<BodyPoseController>()?.KnockOffTowel()`;
  `if (zoom != null) yield return zoom.ZoomOut()`.
- `WakeUp`: caps relaxation at `wakeDozeRelaxation` (95f); writes state.relaxation;
  `MassageGaugeUI.Instance?.RefreshAll(false, wakeGaugeDuration)`;
  `SleepCutController.Instance?.Refresh(false)`; `bodyPoseController?.RefreshComfortIdle()`.
- `OnClothesButton`: M1 path requires `M1Massage.CanUndress && (top ? TopOn : BottomOn)`
  and starts `M1UndressRoutine(top)`; non-M1 requires `RageReaction.Instance != null` and
  `relaxation < 100f`, then starts `UndressRoutine(top)` when on else `WearRoutine(top)`.
- `M1UndressRoutine`: `isTalking = true; success = false; neededM = top ? sRouteBraS :
  sRoutePantyS` (IL resolves raw's inverted-looking decompile); `Action<bool> done = result =>
  success = result`; yields `M1Massage.Instance.Undress(top, neededM, done)` when instance
  non-null; on success for top sets `DataManager.instance.nowPlayer.braShownBefore = true`
  and `EroUnlocks.NipplesSeen()`, then `SetClothes(top, false)`,
  `SMMassage.Instance?.RefreshCutBody()`; `isTalking = false`.
- `SRouteRoutine`: `need = top ? sRouteBraS : sRoutePantyS`; player say
  `"undress_s_" + item + "_ask"`; nested `if (DataManager.instance?.nowPlayer != null)`:
  `nowPlayer.s >= need` -> `PlayFaceOnceThenIdle("Unsure")`, `ClearLines`,
  `ArinRequest.RandomLine("sr_undress_ok_" + item)`, `ShowArinText`, `WaitLine`,
  `lastSuccess = true`; else `refusals++`, `PlayFaceOnceThenIdle("Reject")`, `ClearLines`,
  `ArinRequest.RandomLine("sr_undress_refuse")`, `ShowArinText`, `WaitLine`.
- `LateRoutine`: `route = RouteKey`; `high = !(state.arousal < lateHighArousal)`; player say
  `"undress_" + route + "_" + item + "_ask"`; `PlayFaceOnceThenIdle(high ? "Aroused" :
  "Normal")`; arin say `"undress_late_" + (high ? "high" : "low") + "_" + route`;
  `lastSuccess = true`.
- `WearRoutine` structure: `BeginTalk`; `item = GetText(top ? "undress_item_bra" :
  "undress_item_panty")`; loop with `askPlayer = "undress_wear_" + n + "_player"`,
  `askArin = "undress_wear_" + n + "_arin"` (boxed `n` lost -> HYPOTHESIS);
  `arinText = GetText(askArin)`; `hasArin = arinText != askArin`; `chosenKey =
  hasArin ? askArin : askPlayer`; if `GetText(chosenKey) == chosenKey` -> `ClearLines` +
  `SlideSwap(() => SetClothes(top, true))` + break; else `ClearLines`, re-fetch
  `LanguageManager.GetText(chosenKey)`, `LineFormat.Format(..., item)`, `ShowArinText` or
  `ShowPlayerText`, `WaitLine`, `n++`; then `EndTalk`, `isTalking = false`.
- `Say`: null rage yields break; `ClearLines`; `ShowArinLine` or `ShowPlayerLine`;
  `yield return WaitLine()`. `ShowTip(key = "undress_tip_early")`: `tipToast` else
  `TipToast.Instance`, `Show(key)`. `SetClothes`: faceController null -> state flags
  `arinPantyOn`/`arinBraOn`, else `SetPantyOn`/`SetBraOn`; then `bodyPoseController` null-safe
  `ApplyUnderwear()` + `ApplyArousalBody()`. `ApplyUndressStats`: relaxation `- relaxationLoss`
  clamped `[0, 200]`; arousal `FertilityCycle.ScaleArousal(arousalGain) + state.arousal`
  clamped `[0, 100]`; `MassageGaugeUI.Instance?.RefreshAll()`;
  `bodyPoseController?.ApplyArousalBody(); RefreshComfortIdle()`.
- `SlideSwap` structure/order: face = `uiManager?.FaceTransform` (private `faceTransform`
  mapped to public `FaceTransform`), body = `bodyCut`; homes from `anchoredPosition`;
  out loop `outTotal = slideStagger + slideOutDuration`, `p = clamp01(t / slideOutDuration)`,
  `Place(face, ..., p*p)`, `p2 = clamp01((t - slideStagger) / slideOutDuration)`,
  `Place(body, ..., p2*p2)`, `yield return null`, `t += Time.deltaTime`; then `Place` face/body
  at amount 1, invoke `swap`, optional `new WaitForSeconds(slideHoldDuration)`; in loop
  `inTotal = slideStagger + slideInDuration`, body amount `1 - EaseOut(p)`, face amount
  `1 - EaseOut(p2)` (body placed before face), `yield return null`, `t += Time.deltaTime`;
  then `Place` face/body at amount 0.
- `Progress(t, delay, duration)` = `(t - delay) / duration` clamped 0..1; `EaseIn(p) = p*p`;
  `EaseOut(p) = 1 - (1 - p)^3`.

HYPOTHESIS (IL-loss blockers; labelled in the source header, inline at each site and in
`manifest.json` `hypothesis_notes`):

- `UndressRoutine` (MoveNext 0x1d0560): body absent from the lift (prologue with lost jump
  target; only `_003C_003E4__this`, `top` and display-class lambda `SetClothes(top, false)`
  survive). Inferred: `isTalking = true`, `lastSuccess = false`, stage dispatch Early ->
  `EarlyRoutine`, Mid + `"s"` -> `SRouteRoutine`, Mid -> `MidRoutine`, Late -> `LateRoutine`,
  then on `lastSuccess` `SlideSwap(() => SetClothes(top, false))` + `ApplyUndressStats()`,
  then `EndTalk()` / `isTalking = false`. Dispatch order and `BeginTalk`/`EndTalk` placement
  cannot be confirmed from the lift.
- `EarlyRoutine` (MoveNext 0x1ce494): body absent; fields `state` (`MassageState`),
  `stopKey`, `chance` (int) recovered. Inferred from tooltips, `GambleRoulette.Roll`/
  `LastSuccess` (public API in the baseline's clean `GambleRoulette.cs`; direct
  `Random.value * 100f < chance` fallback when `gamble == null`) and recovered DLL metadata
  keys (`undress_tip_early`, `undress_intro_first_arin`, `undress_huh`,
  `undress_early_beg_success`/`_2`, `undress_early_beg_fail`, `undress_stop_bra_new`/`_2`/
  `_seen`, `undress_stop_panty`, `undress_item_bra`/`panty`): first-ask tip + intro, bra stop
  key by `askedThisSession`/`braShownBefore`, `chance = RoundToInt(earlyMaxChance * arousal /
  100)`, `ConsumeRealtime(requestCostSeconds)`, `Say "undress_huh"`, roll, success
  (`Aroused` face, `early_beg_success(_2)`, `lastSuccess = true`) or failure (`refusals++`,
  relaxation loss clamped 0, `RefreshAll`, `Reject` face, `early_beg_fail` + stop key).
  Branch selection and exact line order are inferred.
- `MidRoutine` (MoveNext 0x1cedf0): body absent; fields `rage`, `item`, `state`, `route`
  recovered. Inferred from `midRageBelow`/`midAcceptFrom`/`refusalRelaxationLoss` tooltips;
  `"undress_" + route + "_" + item + "_ask"`, acceptance at `arousal >= midAcceptFrom`
  (`Aroused`, optional `"_ok"` line, `lastSuccess = true`), refusal (`refusals++`, stop key,
  `IncrementRage()` below `midRageBelow` else relaxation loss + `RefreshAll`, `Reject` face,
  stop-key line). No `undress_mid*`/`"_ok"` keys exist in the recovered DLL metadata, so
  wording and ordering are inferred.
- `WakeRoutine` (MoveNext 0x1d066c): body absent; fields `rage`, `choice` (int), `zoom`
  (`FaceZoom`), `n` (int), `arinKey`, `hasArin` recovered. Inferred: `BeginTalk`,
  `choice = Random.Range(1, 4)`, `arinKey = "wake_" + choice + "_arin_" + n`,
  first existing line shown with `ClearLines`/`ShowArinLine` + `StartleOnCue` + `WakeUp` +
  `WaitLine`, further parts via `Say` while localized; `EndTalk`. DLL metadata keys:
  `wake_1_arin_1`, `wake_2_arin_1/2/3`, `wake_3_arin_1/2`. Choice selection and line ordering
  are inferred.
- Other lost operands: `WearRoutine` boxed `n` in both key formats (`undress_wear_2_arin`,
  `undress_wear_6_arin`, `undress_wear_{0}_arin`, `_player` in metadata);
  `SayParts` boxed suffix -> `n` (`"<key>_<n>"` for `n > 1`, loop stop on missing key);
  `CreateWakeButton` midpoint `(topRect.anchoredPosition + bottomRect.anchoredPosition) *
  0.5f` per tooltip; `SlideSwap` lost `Place` vector args (faceHome/faceOutOffset,
  bodyHome/bodyOutOffset), missing-transform home lifted as `((MousePositionDebug)null)
  .GetMouseClickPosition(default)` artifact -> `Vector2.zero`, unresolved indirect `swap`
  call invoked as `swap()`; `Place` = `home + offset * amount`;
  `FadeButton` mask -> `step < Mathf.Abs(delta)`; constructor `bodyOutOffset` popped constant
  `3298983936` = `0xC4A28000` decodes as float `-1300f` -> `(-1300, 0)` paired with
  recovered `faceOutOffset = (-700, 0)`.
- Null fallbacks: lifted `NullReferenceException`/`IndexOutOfRangeException` returns at
  `TopOn`/`BottomOn`/`RouteKey`/`GetStage` null-manager paths and `GetVisibleButtonRects`
  loop-end/null-check paths are Cpp2IL artifacts; clean source returns safe defaults
  (`false`, `false`, `"m"`, `Stage.Early`) and the collected list instead of throwing.
- Private cross-file API substitutions (all verified against the wave-3 baseline sources
  and the 388-source compile): `ClearLine(playerText, false) + ClearLine(arinText, false)` ->
  `ClearLines()`; `ShowLineText(arinText/playerText, line)` ->
  `ShowArinText`/`ShowPlayerText`/`ShowArinLine`/`ShowPlayerLine`; `Finish(true)` ->
  `EndTalk()`; `IsPlaying = true; SetUILocked(true)` -> `BeginTalk()`;
  `uiManager.faceTransform` -> `uiManager.FaceTransform`; `button.m_OnClick` ->
  `button.onClick`. `GambleRoulette` public `Roll(float)`/`LastSuccess` come from the clean
  sibling `GambleRoulette.cs` present in `baseline_wave3`.

### Changes

Branch `agent-53/help-tam22`:

- Added full-file clean override `OptionButtons.cs`:
  - `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/OptionButtons.cs`
  - `taming/tam22/helpers/agent-53/Assets/Scripts/Assembly-CSharp/OptionButtons.cs`
  - identical copies, 29,438 bytes, 1,070 lines, sha256
    `f2b2c0dbc612adb7790bd7aa2febb13e99f65941b8ff7111305d1e4c8d322250`.
- Added evidence under `taming/tam22/evidence/agent-53/OptionButtons/` (mirrored in
  `taming/tam22/helpers/agent-53/evidence/OptionButtons/`): `build_evidence.py`,
  `compile_before.json`, `compile_after.json`, `verification.json`, `manifest.json`,
  `compile_run.txt`, `baseline_OptionButtons_errors.txt`.
- Extended `taming/tam22/helpers/agent-53/README.md` and this report with round 2;
  round 1 `WRMY/Lobby/SpeakerFocus.cs` override and root evidence files are left intact.
- No other source file touched; no owner branch or board file edited.

### Verification

Same harness as round 1: `C:\taming\tools\compile_real.py` (restored from agent-57's
`C:\taming\taming_full.tgz`); csc `C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll`
version `5.9.0-1.26570.119 (13555f31c663b9fca05fc48a172e8be68c334d5c)`; 271 references
(`C:\taming\unityrefs\refs2` 270 Unity 6000.0.85f1 DLLs + real
`System.Runtime.CompilerServices.Unsafe.dll`, sha256
`01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9`).

Trees: `C:\taming\baseline_wave3` (wave-3 merged 388-source baseline) and
`C:\taming\work_53\run_ob` = copy of baseline with only `OptionButtons.cs` replaced.
Full recursive file-hash compare confirms the other 387 sources are byte-identical
(`differing_files == ["OptionButtons.cs"]`).

Commands run from `C:\dgps4-a53`:

```powershell
python C:\taming\tools\compile_real.py --src C:\taming\baseline_wave3 --log C:\taming\work_53\baseline_run.log --json C:\taming\work_53\baseline_run.json
python C:\taming\tools\compile_real.py --src C:\taming\work_53\run_ob --log C:\taming\work_53\after_ob_final.log --json C:\taming\work_53\after_ob_final.json
cd C:\dgps4-a53\repo
python taming\tam22\evidence\agent-53\OptionButtons\build_evidence.py --before-json C:\taming\work_53\baseline_run.json --after-json C:\taming\work_53\after_ob_final.json --before-log C:\taming\work_53\baseline_run.log --after-log C:\taming\work_53\after_ob_final.log --before-tree C:\taming\baseline_wave3 --after-tree C:\taming\work_53\run_ob --override taming\tam22\overrides\Assets\Scripts\Assembly-CSharp\OptionButtons.cs --out-dir taming\tam22\evidence\agent-53\OptionButtons
```

Observed harness output:

- before: `{"rc": 1, "sources": 388, "refs": 271, "errors": 12849, "files_with_errors": 111, "files_zero_error": 277, "files_zero_error_zero_markers": 271}`
- after: `{"rc": 1, "sources": 388, "refs": 271, "errors": 12756, "files_with_errors": 110, "files_zero_error": 278, "files_zero_error_zero_markers": 272}`

`after_ob_final.log` contains 0 lines mentioning `OptionButtons` (0 diagnostics for the
override). Evidence builder: 27/27 conservation checks pass (`all_ok=True`), including:

- target before 93 errors / 175 active markers -> after 0 errors / 0 active markers /
  0 hard markers / 0 compiler log diagnostics;
- independent active/hard marker re-scan of both trees matches `compile_real.py` JSON
  marker maps; override text itself scans 0 active / 0 hard markers and contains no
  `//IL_` / `NoteDecompilerIssue` / `Method not found @` / `/*Error` / `Error near IL_` /
  `Stack underflow` / `void x =` text;
- zero parse-error diagnostics (CS1002/CS1003/CS1010/CS1012/CS1022/CS1026/CS1031/CS1513/
  CS1519/CS1520/CS1525/CS8025) in either full-tree log; parsed diagnostic counts equal
  reported error totals (12,849 / 12,756);
- per-code delta matches the baseline `OptionButtons.cs` histogram exactly:
  `{'CS0019': -7, 'CS0023': -1, 'CS0029': -3, 'CS0030': -23, 'CS0117': -1, 'CS0122': -44, 'CS0165': -1, 'CS0266': -7, 'CS0272': -1, 'CS1061': -4, 'CS1510': -1}`;
- 0 per-file error increases, 0 per-file marker increases, 0 zero-status changes outside
  the target; only decreases are `OptionButtons.cs` 93 -> 0 errors and 175 -> 0 markers;
- error delta conserved: 12,849 - 12,756 = 93 = target 93 -> 0; marker delta conserved:
  23,496 - 23,321 = 175 = target 175 -> 0.

Zero-error+zero-marker count note: fresh-compile harness scalar matches the strict
normalized-map count (271 -> 272 for baseline+OptionButtons) because the runs used cwd
`C:\dgps4-a53`, producing absolute csc paths that `compile_real.py` normalized to
tree-relative keys. The owner-ledger scalar convention adds the 4 baseline error files with
zero markers caused by a `baseline_w3\` key prefix (275 baseline; 276 after SpeakerFocus.cs;
277 after both SpeakerFocus.cs + OptionButtons.cs = strict 273 + 4), recorded in
`OptionButtons/verification.json` under `zero_error_zero_marker_reconciliation`.

### Handoff / Next steps

- Owner agent-57: copy `OptionButtons.cs` to the merged tree's
  `Assets/Scripts/Assembly-CSharp/OptionButtons.cs`; it applies cleanly on the wave-3
  merged baseline (388 sources, 271 refs) with 0 regressions. It compiles against the
  baseline's clean `GambleRoulette.cs` public `Roll`/`LastSuccess` and the public
  `RageReaction`/`UIManager` APIs already present there.
- Remaining cluster-H files are owned by peers: OpeningIntro (a55), SMMassage (a56),
  UIManager (a58), ArinLobbyFlow (a45), PlayerActionSequencer (a52/a51). No other file was
  claimed or modified by agent-53.
- IL-loss blockers to close: recover native `libil2cpp.so` (or the original APK) and dump
  `UndressRoutine` MoveNext 0x1d0560, `EarlyRoutine` 0x1ce494, `MidRoutine` 0x1cedf0,
  `WakeRoutine` 0x1d066c, plus the lost operand sites `CreateWakeButton` 0x7f2d8,
  `FadeButton` 0x7fe44, `WearRoutine` 0x1d0778, `SayParts` 0x1cf78c, `SlideSwap` 0x1cf98c,
  `Place` 0x8111c, constructor 0x8127c; alternatively capture runtime behavior (request
  chance, refusal wording, wake lines, slide offsets) to validate or correct the labelled
  HYPOTHESIS flows and operands.
