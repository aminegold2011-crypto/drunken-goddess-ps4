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
---

# Round 2 - independent pool_v5 reproduction, IL fidelity audit, and two fixed full-file overrides (helper agent-53)

## Summary

Round 2 independently reproduced owner a56's `pool_v5` candidate pool (29 files,
`origin/agent-56/tam23:taming/tam23/wip/cand_pool`), audited all 29 against raw
Cpp2IL-lifted IL and ILSpy 11, and delivered **two new fixed full-file overrides**
that replace defective owner pool versions:

| File | Before err / mk | After err / mk | SHA-256 | Bytes / lines | HYPOTHESIS tags | Status |
|---|---:|---:|---|---:|---:|---|
| `Reception/Data/GameState.cs` | 17 / 55 | **0 / 0** | `1524c97435f2aa026db1894700a582abc0fc9533edcbea96bd6132762933c3e7` | 12532 / 616 | 4 | FIXED, delivered (replaces pool `f14e16f5...`) |
| `Hstatus1Manager.cs` | 4 / 29 | **0 / 0** | `54302792b918b7b56673e732317d0bf758ec1e09d808be672e53306eec343570` | 12765 / 389 | 4 | FIXED, delivered (replaces pool `541d0891...`) |

The audit also found **three owner pool files that compile 0 errors / 0 markers but
are fake-clean IL corruption** (zero HYPOTHESIS tags, severe lifted-IL artifacts):
`WRMY/Lobby/MeasureBody.cs`, `Reception/Controllers/DanaArmSelector.cs`, and
`Reception/Utils/GuestDebugUI.cs`. They must **not** be merged as completed work;
they are evidence-backed blockers requiring the original native binary /
jump-table recovery.

Round-1 deliverables are unchanged and remain the files to integrate over the
owner pool variants for `PainFlash.cs` and `MassageGaugeUI.cs` (two minor raw-IL
deviations in the owner pool copies were confirmed); `ArinFaceScript.cs` is
byte-identical between round 1 and the owner pool.

All five helper overrides in `taming/tam23/helpers/agent-53/Assets/Scripts/Assembly-CSharp/`
compile clean on a freshly rebuilt wave-3 tree: before `12849` errors / `111`
files with errors / `277` zero-error / `275` zero-error+zero-marker / `23496`
markers / `0` hard markers; after `12684` / `106` / `282` / `280` / `23232` / `0`.
Total delta `-165` errors, `-264` markers; `all_targets_clean=true`,
`zero_regressions=true`, `regressions=[]`.

## Findings

### Independent pool_v5 reproduction (29 files)

Reproduced by applying the exact 29 owner pool files to the calibrated wave-3
tree (`work/tam23/pool_v5_cand`, verify label `a53_pool_v5_fixed`), matching the
owner's per-target fields and deltas:

- Before: `errors=12849`, `files_with_errors=111`, `files_zero_error=277`,
  `files_zero_error_zero_markers=275`, `markers_total=23496`,
  `hard_markers_total=0`.
- After: `errors=12216`, `files_with_errors=82`, `files_zero_error=306`,
  `files_zero_error_zero_markers=300`, `markers_total=22079`,
  `hard_markers_total=0`.
- Total delta: `-633` errors, `-1417` markers. Target delta `-578` errors /
  `-1417` markers; all 29 targets 0 errors / 0 markers.
- Non-target wins (`-55` errors total, 0 marker changes): `ArinRequest.cs` -2,
  `FaceController.cs` -2, `LockerMiniGame/ArinLobbyFlow.cs` -10,
  `MassageTutorial.cs` -18, `PartCondition.cs` -12, `RageReaction.cs` -9,
  `SleepCutController.cs` -2. 0 regressions.

Combining owner pool_v5 with the two fixed overrides swapped in
(`work/tam23/pool_v5_plus_a53fixes`) yields identical aggregate results
(`12216` errors, `-633` / `-1417`, target `-578` / `-1417`, 0 regressions);
target field diffs are only the `GameState.cs` and `Hstatus1Manager.cs`
sha256/bytes/lines/text_scan entries. Evidence:
`evidence/round2/independent_pool_v5_repro.json`,
`evidence/round2/combined_pool_v5_plus_a53_fixes_verify.json`.

### Delivered fixes (2 files)

**`Reception/Data/GameState.cs`** (owner pool `f14e16f5...`, 10604 B, 17E/55M -> 0/0):

- Fixed IL-proven enum comparator bug in `IsBoobOrNippleMasturbating` (RVA
  `0xe0128`) and `IsPussyMasturbating` (RVA `0xe01bc`): raw IL does integer
  `sub 5; ceq 0`, but owner emitted `object obj = currentMasturbation - 5;
  return obj == null` (boxed int is never null, so enum value 5
  `NipplePussy` returned false). Fixed to
  `currentMasturbation == MasturbationType.NipplePussy` in the else branch
  (returns true for 1/3/4/5 and 2/4/5 respectively).
- Removed two tautological `(nint)0 == 0 { _ = 1; }` guards (owner L460/L580;
  raw lost `Unmanaged memory load [1829A699A]`).
- Labelled HYPOTHESIS: `FormatOrgasm` lost boxed argument (raw `ldstr
  "{0:F1}%"` + uninitialized local 8; restored `$"{orgasm:F1}%"`), and
  `ChangeArousal` lost clamp comparison (raw local 1 uninitialized gates
  assignments of `100`/`0`; restored clamp `[0,100]`). Kept owner HYPOTHESIS
  L273 (`route1Status == GuestRoute1Status.AtCounter`) and L559
  (`ApplyWaitDecay` lost `@180405B020` -> `Mathf.RoundToInt`). 4 HYPOTHESIS tags.
- Note: raw `ChangeArousal` inlines threshold logic and private
  `CheckArousalThreshold` has zero call sites in lifted `GameState.il`; owner's
  call `CheckArousalThreshold(prev, num)` was kept.

**`Hstatus1Manager.cs`** (owner pool `541d0891...`, 10563 B, 4E/29M -> 0/0):

- Fixed IL-proven language flag bug in `UpdateHstatus1` (RVA `0x1fbb4`): raw
  IL selects JP with `num == 0` and EN/KR/TW/CN with locals comparing
  `num - 1/2/3/4 == 0`; owner emitted `object obj = num - k; obj == null`
  (boxed int never null), so only JP was active. Fixed to `num == 1..4`
  (`activeEn`/`activeKr`/`activeTw`/`activeCn`).
- Removed four dead `return (string[][])(object)new IndexOutOfRangeException()`
  fallbacks (owner L72/87/102/117; array length always 1 so bounds branch is
  always true).
- Labelled HYPOTHESIS: `UpdateHstatus1` local 14 `Vector2` uninitialized and
  read 3x (IL L619; default `(0,0)` anchors); `CollectRows` (RVA `0x1fe34`,
  3694 B, 58 locals) local 58 `ref` display class uninitialized read 13x (IL
  L1048), ILSpy failed, rewrite uses the 14 `ldstr` keys present in raw IL
  (`hstatus1.label.*` + `status.times`); `g__Add|42_0` locals 0-4 and 10
  uninitialized (IL L2735-2763); `LastMasturbation` (RVA `0x20cb0`, 1465 B,
  58 locals) local 45 object uninitialized (IL L2450). Row composition/order/
  topGap remain unverified. 4 HYPOTHESIS tags.

### Blocked fake-clean pool candidates (must NOT merge as done)

| File | Pool SHA-256 | Lines / B | HYP | Defects (evidence in `audit_summary.json`, `artifact_lines_deep5.json`, `uninit_read_locals_all29.json`) |
|---|---|---:|---:|---|
| `WRMY/Lobby/MeasureBody.cs` | `faba7f89912c7db68be0ef6fc84f3ed0512000ee0987ef4cfecfb61329bd4bb5` | 583 / 10845 | 0 | `L69` Player getter returns `(PlayerData)(object)new NullReferenceException()`; `L73-80` `Cap` reads uninitialized float local 2 (Raw IL L111 `IL_0000: ldloc 2`, no store) so always returns `max`; `L102-105`/`L174-181`/`L215-222` box an int then cast `(nint)obj`/`(float)obj2` (InvalidCastException, verified with compiled C# check); `L112-141` inverted `!(nipples > 0f)` zeroes positive amounts; corrupt Depth/AddSex zeroing (L291-479); `L538` passes `boobs` for both params; dead throw L576; 7 dropped lost-call marker strings; 0 HYP. |
| `Reception/Controllers/DanaArmSelector.cs` | `dbcc11ddaca212c6f326062ac38413e395101fc35dd32db628ae97ad4227e1bb` | 702 / 14641 | 0 | Verbatim ILSpy minus notes: 6x `6442450944L` jump-table placeholders (ChooseArmName RVA `0xf9844`, GetIdleArmForPose RVA `0xf99a0` raw IL has unmanaged load + indirect jump); 20x `(nint)0 == 0`; 11x `return (string)(object)new NullReferenceException()`; 13 eq-null sites; boxed bool compare at `L87-90` (`isCoveringBoobs & isCoveringAss` boxed object `== null` always false) makes `ChooseArmForA` always return `BoobCover_AssCover`; additional boxed compares at L205-208/245-251/296-308/374-377/475-481; IL locals 9-18 are object. |
| `Reception/Utils/GuestDebugUI.cs` | `0efaeb11e9841a8c7ce8feb89e6271eff3b9e24981d5ca3d5e46045f6e721fcf` | 334 / 9115 | 0 | ILSpy defaults for 8 uninit-read locals: OnGUI local 8 Vector2 (IL L63), local 10 object (L72), DrawUI local 8 GUILayoutOption[] (L149), DrawSlotSection locals 44/82/85/88/93/134/135 (IL L348/757/626/673x2/782/361/365); `L23` BeginArea(default Rect) zero-size; `L25` scroll default; `L42` options default; `L64-65` slot label arg default; `L68-72` gender/step local defaults instead of reading slot fields; `L166`/`L190` inline throw NRE; `L196-202` default destination labels. 0 HYP. |

Blockers: no original Windows IL2CPP binary (`GameAssembly.dll`) is available in
this workspace; only the Cpp2IL-reconstructed `Assembly-CSharp.dll` and lifted
IL exist. `MeasureBody` cap local, `DanaArmSelector` indirect jumps/jump table,
and `GuestDebugUI` lost locals cannot be truthfully recovered from reconstructed
IL alone; need native binary / binary jump-table recovery.

### Owner variants vs verified round-1 files (keep round-1)

- `PainFlash.cs`: owner pool `8859f9d0...` (9873 B, 329 lines) vs round-1
  `4e0b7989...` (11410 B, 347 lines). Only code difference: owner uses
  `painFlash == null` (Unity `op_Equality`) while raw `MoveNext` IL uses direct
  `ldfld <>4__this; ldc.i4 0; ceq` (PainFlash.il L144-149) with no
  `op_Equality` call in `MoveNext`. Keep round-1 file.
- `MassageGaugeUI.cs`: owner pool `1634654d...` (14946 B, 636 lines) vs round-1
  `c2ce8e85...` (19726 B, 692 lines). Owner adds an extra
  `if (relaxationSleepFill != null)` guard in `Update`; raw `Update` (RVA
  `0x6ec44`, MassageGaugeUI.il L3456-3459) loads `relaxationSleepFill` and
  calls `Graphic::set_color` with no null test (while `SetSleepDanger`, RVA
  `0x6eb90`, does test `op_Inequality`). Keep round-1 file.
- `ArinFaceScript.cs`: byte-identical `cdc61f23...` (7150 B, 286 lines) in
  round 1 and owner pool; already deep-audited round 1.

### Remaining 22 pool files: scan verdicts (not full semantic proof)

All 29 pool targets compile 0 errors / 0 markers. Uninit-read local scan across
dumped IL: 27/29 files have at least one uninit-read local in their dumped type
methods; only `LockerEntryDoor.cs` and `DanaArmSelector.cs` have zero (the
latter's corruption is type-mismatch/jump-table). Artifact scan flagged 11
files; non-deep flags were inspected and are benign (standard
`IEnumerator.Reset` NotSupportedException in
LockerEntryDoor/Benchmark01_UGUI/ActionOrderManager, `color == null` false
positive on string parameter in BubbleLine, `(nint)` only in comment in
DanaExpressionRotator, etc.). Per-file verdict counts:

- `SPOT_CHECKED_ANNOTATION_GAP` (6): `CharacterInteractionMenu.cs`,
  `MassageRejection.cs`, `BubbleLine.cs`, `FaceZoom.cs`,
  `Reception/Controllers/DanaAssShakeVisual.cs`, `CustomerManager.cs`.
  Spot-checked methods match raw IL/ref structure/conditions/strings; each has
  uninit-read locals restored without HYPOTHESIS tags (e.g.
  CharacterInteractionMenu 8 methods/20 locals incl. lost
  `Input.mousePosition` Vector2 and boxed Format args; MassageRejection 6
  methods/18 locals incl. dropped `@180003CD0` calls restored as
  `MassageLevelEffects.Get`/`ModifyEffect`; BubbleLine 2/4; FaceZoom 4/8;
  DanaAssShakeVisual 3/5; CustomerManager 3/3). Annotate or deep-audit before
  calling verified.
- `PASS_WITH_DECLARED_HYPOTHESIS_SCAN_ONLY` (13): `ActionOrderManager.cs`
  (14 HYP, heavy corruption 27 methods/69 uninit locals), `ButtonHoverScale.cs`
  (1 HYP, 3/4), `FadeInOut.cs` (7 HYP, 4/8), `LobbyLockerDoors.cs` (4 HYP,
  2/2), `PoseChangeTalk.cs` (5 HYP, 3/6), `DanaExpressionRotator.cs` (3 HYP,
  1/1), `GameStateManager.cs` (12 HYP, 5/14), `SaveSlot.cs` (7 HYP, 6/13),
  `TMPro/Examples/Benchmark01_UGUI.cs` (2 HYP, 1/2),
  `TMPro/Examples/TMP_TextSelector_A.cs` (1 HYP, 1/2), `TipToast.cs` (3 HYP,
  1/1), `WRMY/Lobby/FertilityPulse.cs` (5 HYP, 2/7),
  `WRMY/Lobby/LobbyEasterEggs.cs` (2 HYP, 8/18). Compile+artifact+string+uninit
  scan only; not line-audited.
- `PASS_SCAN_ONLY` (2): `LockerMiniGame/LockerEntryDoor.cs` (sole exception is
  standard `Reset` NotSupportedException), `SaveLoadPanel.cs` (2 event accessor
  uninit locals). Not line-audited.
- `ROUND1_IDENTICAL` (1): `LockerMiniGame/ArinFaceScript.cs`.

String diffs checked across all 29 (`evidence/round2/string_diff_r2.json`):
ActionOrderManager candidate `{arg}` restorations match raw IL format literals
`{0}`/`{1}`/`{2}` (IL L7578/7678/8537/10242); CharacterInteractionMenu dropped
literal `Approach/Dana/arin_waiting` is present in the call target
`dialogueTrigger.Approach_Dana_ArinWaiting()` (IL RVA `0xb5c0`); GameState
`{arg:F1}%` -> `{orgasm:F1}%`; Hstatus1Manager adds 14 raw-IL-backed keys;
FadeInOut adds an inspector warning; ArinFaceScript string noise is comment
reflow. No lost gameplay string found except the documented marker removals.

## Changes

- Added `taming/tam23/helpers/agent-53/Assets/Scripts/Assembly-CSharp/Reception/Data/GameState.cs`
  (12,532 B, sha256 `1524c974...`; 4 HYPOTHESIS tags, fixed enum comparators,
  tautology guards removed, hypotheses labelled).
- Added `taming/tam23/helpers/agent-53/Assets/Scripts/Assembly-CSharp/Hstatus1Manager.cs`
  (12,765 B, sha256 `54302792...`; 4 HYPOTHESIS tags, fixed language flags,
  dead cast returns removed, hypotheses labelled).
- Added round-2 evidence under `taming/tam23/helpers/agent-53/evidence/round2/`:
  `audit_summary.json` (29-file verdicts, defects, metrics),
  `independent_pool_v5_repro.json`,
  `combined_pool_v5_plus_a53_fixes_verify.json`,
  `helper_5files_verify.json`, `artifact_scan_r2.json`,
  `artifact_lines_deep5.json`, `uninit_read_locals_all29.json`,
  `string_diff_r2.json`, `HYPOTHESIS_ledger_round2.md`.
- Appended this round-2 section to `reports/helpers/tam23-agent-53.md`.
- Did not modify owner pool files or any other agent's branch/report. Round-1
  overrides (`PainFlash.cs`, `MassageGaugeUI.cs`, `LockerMiniGame/ArinFaceScript.cs`)
  and evidence unchanged.

## Verification

Commands run from `C:\dgps4-a53`:

1. `python work\tam23\verify_slice.py --label a53_pool_v5_fixed --override-root
   work\tam23\pool_v5_cand --out work\tam23\verify\pool_v5_a53.json
   --also-before` -> 12849/111/277/275/23496/0 before;
   12216/82/306/300/22079/0 after; `-633` errors / `-1417` markers; all 29
   targets 0/0; 0 regressions; 7 non-target wins (-55 errors). Matches owner
   pool_v5 per-target fields.
2. `python work\tam23\verify_slice.py --label a53_pool_v5_plus_fixes
   --override-root work\tam23\pool_v5_plus_a53fixes --out
   work\tam23\verify\pool_v5_plus_fixes.json --also-before` -> identical
   aggregate numbers; only GameState + Hstatus1Manager target fields differ
   (sha/bytes/lines/text_scan); 0 regressions.
3. `python work\tam23\verify_slice.py --label a53_helper_v2 --override-root
   C:\dgps4-a53\repo\taming\tam23\helpers\agent-53 --out
   work\tam23\verify\helper_v2.json --also-before` -> before
   `12849 / 111 / 277 / 275 / 23496 / 0`; after
   `12684 / 106 / 282 / 280 / 23232 / 0`; total delta `-165` errors / `-264`
   markers; 5 targets 0/0 (`PainFlash` 37/48, `MassageGaugeUI` 34/102,
   `ArinFaceScript` 33/30, `GameState` 17/55, `Hstatus1Manager` 4/29);
   non-target `-40` errors (ArinLobbyFlow -10, MassageTutorial -18,
   PartCondition -12); `all_targets_clean=true`, `zero_regressions=true`,
   `regressions=[]`.
4. Raw IL dump and audit: `ilspycmd -il -t <type>` against
   `C:\taming\GameAssemblies\Assembly-CSharp.dll` (SHA-256 `7AB81697...`);
   29/29 pool target types dumped; static uninit-local/artifact/string scans
   and ILSpy 11 cross-checks recorded in `evidence/round2/`.
5. Repo override copies verified byte-identical to the compiled
   `work/tam23/r2_fix2_cand` files (sha256 equality true for both).

## Handoff / Next steps

- Owner `a56`: integrate `Reception/Data/GameState.cs` and
  `Hstatus1Manager.cs` from `agent-53/help-tam23` **in place of** the pool_v5
  versions (same paths; verified clean, contains the fixes). Use all five files
  under `taming/tam23/helpers/agent-53/Assets/Scripts/Assembly-CSharp/` when
  assembling the helper set; keep round-1 `PainFlash.cs` and
  `MassageGaugeUI.cs` over the owner variants; `ArinFaceScript.cs` is identical.
- Do **not** mark `WRMY/Lobby/MeasureBody.cs`,
  `Reception/Controllers/DanaArmSelector.cs`, or
  `Reception/Utils/GuestDebugUI.cs` as done in the integrated report: they are
  fake-clean Cpp2IL artifacts (0 errors/0 markers, 0 HYPOTHESIS) with the
  concrete defects listed above. Keep them OPEN/BLOCKED until native binary /
  jump-table recovery is available; compile cleanliness alone is not evidence
  of faithful behavior.
- For the six `SPOT_CHECKED_ANNOTATION_GAP` files and the 15 scan-only files,
  do not present the scan as full semantic verification; annotate the
  uninitialized-local restorations with HYPOTHESIS or perform line-by-line IL
  audits, prioritising `ActionOrderManager.cs` (27 methods / 69 uninit locals,
  14 HYP including 4 Color defaults).
- No unresolved items in round-2 deliverables beyond the clearly labelled
  HYPOTHESIS sites (4 in GameState, 4 in Hstatus1Manager) documented in
  `evidence/round2/HYPOTHESIS_ledger_round2.md`; all 5 helper files compile
  0 errors / 0 active markers / 0 hard markers with 0 regressions.
