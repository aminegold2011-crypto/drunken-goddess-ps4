# tam23 — Wave-3 slice A clean full-file overrides (helper agent-53)

## Summary

Helper delivery for `tam23` **slice A**: **3 full-file Assembly-CSharp C# overrides**
that compile with **0 Roslyn errors, 0 active recovery markers and 0 hard markers**
on a freshly rebuilt wave-3 tree (raw 388 Cpp2IL sources + 4 parse fixtures +
tam02/09/10/11/12/13 overrides), with per-file before/after counts, delta
conservation, and **0 regressions** in all other files.

| File | Before err / mk | After err / mk | SHA-256 | Bytes / lines | HYPOTHESIS tags | Provenance |
|---|---:|---:|---|---:|---:|---|
| `PainFlash.cs` | 37 / 48 | **0 / 0** | `4e0b79899cb0ec3cb07e2593ec20d654d6113d3fd87834edc6a77c0456208d61` | 11410 / 347 | 9 | a15 tam13 reconstruction, re-audited and updated by a53 |
| `MassageGaugeUI.cs` | 34 / 102 | **0 / 0** | `c2ce8e853a910ead933e3cae7a2e43f8b9b63a4a4f9373cd20e0edb8f2cc36fb` | 19726 / 692 | 14 | a46 tam02 `fabe80a0f6` via a15 tam13 `b7b4c906`, re-audited/annotated by a53 |
| `LockerMiniGame/ArinFaceScript.cs` | 33 / 30 | **0 / 0** | `cdc61f23a6a751f20f6846db005c4961bab1435a703ce288a5e12f737517bbff` | 7150 / 286 | 4 | a54 `aafe3dfe` exact candidate, independently audited/annotated by a53 |

Deliverables are on branch `agent-53/help-tam23`:

- `taming/tam23/helpers/agent-53/Assets/Scripts/Assembly-CSharp/PainFlash.cs`
- `taming/tam23/helpers/agent-53/Assets/Scripts/Assembly-CSharp/MassageGaugeUI.cs`
- `taming/tam23/helpers/agent-53/Assets/Scripts/Assembly-CSharp/LockerMiniGame/ArinFaceScript.cs`
- `taming/tam23/helpers/agent-53/evidence/{slice_compile.json, manifest.json, HYPOTHESIS_ledger.md, audit_PainFlash.json, audit_MassageGaugeUI.json, audit_ArinFaceScript.json, fidelity_PainFlash.json, fidelity_MassageGaugeUI.json, fidelity_ArinFaceScript.json}`
- `reports/helpers/tam23-agent-53.md` (this report)

Recovered reference: `C:\taming\GameAssemblies\Assembly-CSharp.dll`, 3,726,848 B,
SHA-256 `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`;
audited against raw Cpp2IL-lifted IL (`work/tam23/il_cache`) and ILSpy 11.3.0.10298
decompile (`C:\taming\ilspy_all`). No original game binaries, DLLs, media, or
secrets are committed.

## Findings

### Baseline calibration (fresh tree)

- Baseline application counts: fixtures 4, tam02 228, tam09 2, tam10 12, tam11 10,
  tam12 253, tam13 26.
- Before compile: `rc=1, sources=388, refs=271, errors=12849,
  files_with_errors=111, files_zero_error=277, files_zero_error_zero_markers=275,
  markers_total=23496, hard_markers_total=0`. This matches the wave-3 baseline
  calibration (12,849 errors / 111 files). Per-file counts here are measured on this
  calibrated tree, so they can differ from tam13's earlier tree (for example
  PainFlash 37 vs 32, MassageGaugeUI 34 vs 23).

### PainFlash.cs — audited every method against raw IL and ILSpy 11

Recovered RVAs: `Flash 0x828b4`, `Play 0x82a74`, `Run 0x82b88`, `SetAlpha 0x82bcc`,
`Create 0x82be8`, `EdgeSprite 0x83424`, `Edge 0x836e8`, `OnDestroy 0x837bc`,
`.ctor 0x83808`, `<Run>d__12::MoveNext 0x1d0e18`.

- Confirmed exact IL match for `Play` (thickness clamp >1f, `pixelsPerUnitMultiplier
  = 64f / num`, null-skip `StopCoroutine(_run)`, `StartCoroutine(Run())`), `Run`
  iterator state machine, `SetAlpha` field/struct shape, `Create` (`FindObjectsByType
  <RectTransform>(Include, None)`, `MaskArea` under `Body`, valid scene, warning
  string, sibling index +1, `Sliced` = `ldc.i4 1`, `fillCenter=true`, `SetAlpha(0)`),
  `Edge` (`t=(distance+0.5f)*0.015625f`, clamp, `t*t*t`), `EdgeSprite` texture setup
  (130×130 RGBA32 `"PainFlashEdge"`, Clamp/Bilinear, 16,900 pixels, alpha formula),
  `OnDestroy` (`s_instance == this`), and `.ctor` numeric defaults.
- Changes made this session after the IL audit: `MoveNext` null guard changed from
  Unity `op_Equality` to lifted-IL reference `ceq` semantics (`(object)painFlash ==
  null`); added HYPOTHESIS comments for the iterator `.ctor` spurious `Dispose()` pop
  and for the lifted null path; documented that inlined `Flash` IL pops the
  `StartCoroutine` result (non-empty-stack warning, no `_run` store); documented
  `Reset`'s two lost `Method not found @18032C750` calls; documented why the nested
  `<Run>d__12` type and `_003C_003E1__state` are `public` (untouched `PartCondition.cs`
  constructs the type and sets the field in an object initializer).
- `audit_override.py`: types 2/2, methods 11/13 (extra `StopCoroutine` call and a
  second iterator `MoveNext`; 0 reference members missing), fields 14/14; 0 TODO/FIXME/
  NotImplementedException; the single `empty_method_body` is the same empty
  `IDisposable.Dispose()` present in the reference (`ref_suspicious.empty_method_body
  = 1`). Reference has 13 `NoteDecompilerIssue`, 77 `//IL_` comments, 3 `Method not
  found @` tokens; override has 0 of each. `NotSupportedException` count 1 vs
  reference 2 is ILSpy's temp-variable rewrite (`NotSupportedException ex = new ...;
  throw ex`), behaviorally identical.

### MassageGaugeUI.cs — audited every method against raw IL and ILSpy 11

Recovered RVAs: get_Instance `0x6e378`, set_Instance `0x6e390`, get_RelaxationRect
`0x6e3ac`, get_ArousalRect `0x6e4cc`, GetGaugeRects `0x6e5ec`, GetArousalRects
`0x6e8d0`, GetStatRects `0x6ea40`, SetSleepDanger `0x6eb90`, Update `0x6ec44`, Awake
`0x6ed3c`, OnDestroy `0x6ee00`, Start `0x6ee54`, RefreshAll `0x6ee74`, IncrementRage
`0x6f498`, SetRelaxation `0x6f58c`, RelaxationCrossRoutine `0x6f88c`, SetTolerance
`0x6f8f8`, AnimateLevelGauge `0x6f9c0`, LevelGaugeRoutine `0x6fa54`, SetGauge
`0x6fad8`, SetSleepFill `0x6fb80`, UpdateRelaxationLabel `0x6fd24`,
SwapRelaxationLabel `0x6ff30`, SetLabelAlpha `0x6ff80`, FadeText `0x6ffe8`,
AnimateSleepFill `0x70048`, `.ctor 0x700a4`.

- All candidate method logic matches recovered IL where IL is intact (`Awake`,
  `OnDestroy`, `Start`, `IncrementRage`, `LevelGaugeRoutine`, `SwapRelaxationLabel`,
  `SetLabelAlpha`, `AnimateSleepFill`, iterator `MoveNext`s, `SetSleepFill` duration
  resolution, ctor defaults `0.3, 6, -1, 20, 0.4, 1`, `RefreshAll`/`SetRelaxation`
  structure, `UpdateRelaxationLabel` thresholds/labels).
- Lost-local / lost-call sites confirmed in raw IL and labelled HYPOTHESIS (11 items
  in the header ledger; 14 tags including header/inline repeats):
  1. `.ctor` `sleepDangerColor`: lost `Unmanaged memory load: [181F45A90]` then zero
     store; restored `(1, 0.25, 0.25, 1)` from `MassageRoom.unity`.
  2. `SetSleepDanger(false)`: `set_color` struct lost (uninitialized local 6);
     restored from base color captured on `SetSleepDanger(true)`.
  3. `Update` blink: `Mathf.Sin` lost at `@1803B1560` and `Color.Lerp`/local 18
     lost; IL keeps phase/radians/sum/`+1`/`*0.5`/clamp; restored `Sin(2*phase*PI)`
     pulse and `Color.Lerp`.
  4. `RefreshAll` crossing checks: `shownRelaxation` snapshot local lost (IL reloads
     field at `IL_006b/008b/00cf/00d5/01a5` after storing it); restored
     `previousRelaxation`. `RefreshAll` passes uninitialized local 19 as `SetGauge`
     duration while `SetSleepFill` gets `duration`; `SetRelaxation` passes
     uninitialized local 20; restored as the `duration` parameter.
  5. `RelaxationCrossRoutine`: lost native calls `@181F44CD0` (`Mathf.Abs`), lost
     split/delay durations restored as `firstDuration`/`secondDuration`.
  6. `RefreshAll` rage label: IL compares `rageCount < 3`, stores `ldc.i4 3` to local
     6, formats `"{0}/{1}"` with two lost `il2cpp_value_box` args; restored
     `$"{Mathf.Min(rageCount, 3)}/3"`.
  7. `SetTolerance`: `Int32.ToString()` on uninitialized local 8 (`ldloca 8`);
     restored `level.ToString()`.
  8. `AnimateLevelGauge`: uninitialized locals 5/6 stored to iterator
     `duration`/`onLevelUp` fields; restored from parameters.
  9. `SetGauge`: uninitialized local 3 (`local3 < 0`) passed to `SetValue(value,
     local3)`; restored from `duration` parameter.
  10. `FadeText::MoveNext`: lost `Color.Lerp`; `set_color` passed uninitialized local
      21 at `IL_0168`/`IL_01dc`; restored `Lerp(start, targetAlpha, Clamp01(timer /
      duration))` with `1f` fallback.
  11. `UpdateRelaxationLabel`: nullable local 19 constructed then `ldc.i4 0` stored
      to field (lost `Nullable<bool>` store) and lost null-state test (local 10);
      restored `wasUnset = !relaxationLabelShowsSleep.HasValue` path.
- Changes this session: added provenance/RVA header, the full HYPOTHESIS ledger, and
  inline HYPOTHESIS comments at each lost-local site. Carried method bodies were not
  changed.

### LockerMiniGame/ArinFaceScript.cs — candidate selection + audit

Recovered RVAs: `Events 0x13105c`, `Apply 0x131138`, `Num 0x1315c4`, `Load
0x131654`, `ParseLine 0x131a1c`, `<>c__DisplayClass2_0::<Events>b__0 0x20dfa0`.

- Candidate selection: agent-54's `aafe3dfe` ArinFaceScript compiles 0/0; agent-11's
  candidate fails 4 `CS0122` errors because it calls private
  `ArinStandingLook.Child`/`Show`. Agent-54's private `Child`/`Show` helpers mirror
  the recovered `ArinStandingLook` bodies.
- Independent raw-IL audit: `Apply` calls `ArinStandingLook::Child(ref field at
  offset +104/+112, "Contempt2"/"Question")` and `ArinStandingLook::Show`; lifted IL
  stores only `contempt2` (local 4) and `question` (local 5), while locals 38/39
  (`blush`/`contempt`) have no stores before being passed to
  `ArinController.SetExpression(eyebrow, eye, mouth, isBlushing, isContempt)`. The
  `blush = true` / `contempt = true` restoration is therefore labelled HYPOTHESIS.
- `Num` null path lowers to a freshly allocated `NullReferenceException` cast
  artifact; `Load` failure returns lower to NRE artifacts; `ParseLine` normal logic
  matches ILSpy 11. `Num` restores `throw new NullReferenceException()` and `Load`
  restores `null` returns (HYPOTHESIS in header/inline).
- Nested closure type is `public` (IL: private) because untouched
  `LockerMiniGame/ArinLobbyFlow.cs` `FaceEvents` instantiates
  `ArinFaceScript._003C_003Ec__DisplayClass2_0` and calls `Apply` directly.
- `audit_override.py`: types 2/2, fields 4/4, 0 TODO/FIXME, no IL markers; method
  name multiset differences are only the two extra private helpers (`Child`, `Show`)
  and lexical count of inlined `Apply` occurrences in the ILSpy output.

### Cross-file coupling (non-target improvements, 0 regressions)

| File | Before err | After err | Delta | Why |
|---|---:|---:|---:|---|
| `LockerMiniGame/ArinLobbyFlow.cs` | 84 | 74 | -10 | `FaceEvents` now resolves public `ArinFaceScript._003C_003Ec__DisplayClass2_0` / `Apply` |
| `MassageTutorial.cs` | 420 | 402 | -18 | Resolves restored `MassageGaugeUI` members instead of raw failing class |
| `PartCondition.cs` | 118 | 106 | -12 | Inlined PainFlash sequence now resolves public nested `<Run>d__12` ctor/state |

No non-target file changed marker counts and no file regressed.

## Changes

- Added `taming/tam23/helpers/agent-53/Assets/Scripts/Assembly-CSharp/PainFlash.cs`
  (11,410 B, sha256 `4e0b79899cb0ec3cb07e2593ec20d654d6113d3fd87834edc6a77c0456208d61`).
- Added `taming/tam23/helpers/agent-53/Assets/Scripts/Assembly-CSharp/MassageGaugeUI.cs`
  (19,726 B, sha256 `c2ce8e853a910ead933e3cae7a2e43f8b9b63a4a4f9373cd20e0edb8f2cc36fb`).
- Added `taming/tam23/helpers/agent-53/Assets/Scripts/Assembly-CSharp/LockerMiniGame/ArinFaceScript.cs`
  (7,150 B, sha256 `cdc61f23a6a751f20f6846db005c4961bab1435a703ce288a5e12f737517bbff`).
- Added evidence under `taming/tam23/helpers/agent-53/evidence/`:
  `slice_compile.json` (fresh before/after full-tree compile + per-target scan),
  `manifest.json` (provenance, hashes, conservation, baseline/after metrics),
  `HYPOTHESIS_ledger.md` (every lost-IL restoration), plus `audit_*.json` and
  `fidelity_*.json` from the audit tools.
- Added `reports/helpers/tam23-agent-53.md`.
- Repo override copies verified byte-identical to the verified
  `work/tam23/slice_a` inputs (sha256 equality `True` for all three).
- No placeholder/stub methods, no partial files, no original game binaries/assets.

## Verification

Commands run from `C:\dgps4-a53` with Python 3.12 and Roslyn
`C:\taming\tools\compile_real.py` (`C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll`):

1. `python work\tam23\prepare_slice.py` rebuilt `work\tam23\slice_a` from the
   audited sources (3 files).
2. `python work\tam23\verify_slice.py --label slice_a --override-root
   C:\dgps4-a53\work\tam23\slice_a --out C:\dgps4-a53\work\tam23\verify\slice_a.json
   --also-before`:
   - Before: `errors=12849`, `files_with_errors=111`, `files_zero_error=277`,
     `files_zero_error_zero_markers=275`, `markers_total=23496`,
     `hard_markers_total=0`, `rc=1`, `sources=388`, `refs=271`.
   - After: `errors=12705`, `files_with_errors=108`, `files_zero_error=280`,
     `files_zero_error_zero_markers=278`, `markers_total=23316`,
     `hard_markers_total=0`, `rc=1`, `sources=388`, `refs=271`.
   - Target delta: `-104` errors, `-180` markers
     (`PainFlash.cs` 37/48→0/0, `MassageGaugeUI.cs` 34/102→0/0,
     `ArinFaceScript.cs` 33/30→0/0).
   - Conservation: `target_delta_errors=-104`, `non_target_delta_errors=-40`,
     `total_delta_errors=-144`, `conserved=true`; non-target markers `-0`;
     `all_targets_clean=true`; `zero_regressions=true`; `regressions=[]`,
     `marker_regressions=[]`, `hard_regressions=[]`.
3. `python work\tam23\audit_override.py --override
   slice_a\Assets\Scripts\Assembly-CSharp\<file> --rel <rel> --type <type> --cache
   il_cache --json verify\audit_<file>.json` for all 3 files (results summarized in
   Findings; 0 TODO/FIXME, 0 active IL markers, 0 `NoteDecompilerIssue`, HYPOTHESIS
   tags 9 / 14 / 4).
4. `python work\tam23\fidelity_scan.py --override
   slice_a\Assets\Scripts\Assembly-CSharp\<file> --rel <rel>` for all 3 files; string
   literal differences are only the removed Cpp2IL lost-call marker strings and
   comment/help text (e.g. dropped `Method not found @...` /
   `Unmanaged memory load: ...` tokens; no gameplay string dropped).
5. Delivery: `python bin\ps4-git.py deliver 53 tam23 "..."` commits and pushes
   branch `agent-53/help-tam23`; `fleet-board.py validate tam23 --agent 53 --helper`
   and `helper-done tam23 --agent 53 --note "..."` are run from the workspace after
   the push (see handoff).

## Handoff / Next steps

- Owner `a56`: integrate the three files from `agent-53/help-tam23` (slice A) into
  the tam23 integrated tree; they are independent of the other slices except for
  cross-file improvements already measured above.
- Known IL-loss inferences needing no code action but available for scene/asset
  cross-check: PainFlash `tint=Color.white`, `EdgeSprite` rect/pivot/border, and the
  10 MassageGaugeUI lost-locals families are all listed with exact IL evidence in
  `evidence/HYPOTHESIS_ledger.md`; MassageGaugeUI `sleepDangerColor` is backed by
  the `MassageRoom.unity` serialized value `(1, 0.25, 0.25, 1)`.
- Nothing is blocked in slice A; all three targets compile clean with 0 markers and
  zero regressions.
