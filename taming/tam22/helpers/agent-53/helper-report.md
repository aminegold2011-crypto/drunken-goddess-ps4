# tam22 helper agent-53 — WRMY/Lobby/SpeakerFocus.cs clean override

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
