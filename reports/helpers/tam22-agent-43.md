# tam22 — Helper report: agent-43 (MRouteMassage.cs clean full-file override)

Agent: **43** (helper) · Branch: `agent-43/help-tam22` · Task: `tam22` (owner agent-57)
Base: `origin/main` `613896ee` · Date: 2027-01-01

## Summary

Delivered one clean, full-file override of `MRouteMassage.cs` reconstructed from the
recovered `Assembly-CSharp.dll` IL (Cpp2IL-lifted IL + ILSpy 11.3.0.10298 decompilation)
and the raw stripped source signatures/tooltips:

| File | Bytes | Lines | SHA-256 | Errors before -> after | Active markers before -> after |
|---|---:|---:|---|---:|---:|
| `MRouteMassage.cs` | 18,128 | 466 | `940c8114916a50b370c48607f674a8860073e5bfd83b905779452b9021d5f073` | 84 -> 0 | 195 -> 0 |

Full-tree 388-source Roslyn compile on the wave-3 merged baseline (271 references):
**12,849 -> 12,765 errors (-84)**, files_with_errors **111 -> 110**, zero-error files
**277 -> 278**, zero-error+0-active-marker files **271 -> 272**, active markers
**23,496 -> 23,301 (-195)**, hard markers **0 -> 0**, **0 regressions in any other file**.
Per-code delta matches the baseline `MRouteMassage.cs` error histogram exactly
(CS0030 41, CS0019 17, CS1061 13, CS0266 5, CS0122 3, CS0104 2, CS0117 2, CS0165 1 = 84)
and 21/21 conservation checks pass.

The override is committed in two identical copies:
- `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/MRouteMassage.cs` (canonical)
- `taming/tam22/helpers/agent-43/Assets/Scripts/Assembly-CSharp/MRouteMassage.cs` (helper drop)

Evidence at `taming/tam22/evidence/agent-43/MRouteMassage/` (mirrored under
`taming/tam22/helpers/agent-43/evidence/MRouteMassage/`):
`compile_before.json` (sha256 `aaee35f5...b29220`), `compile_after.json` (sha256
`01b7ac6d...f957e22`), `verification.json` (sha256 `3da475d6...f08a1a`),
`manifest.json` (sha256 `ba8b3f64...75d482`), `compile_run.txt`,
`baseline_MRouteMassage_errors.txt` (all 84 baseline error lines), and
`build_evidence.py` (reproducible evidence builder).

## Findings

### Recovered IL source

- DLL: Cpp2IL-recovered `Assembly-CSharp.dll`, 3,726,848 B, SHA-256
  `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9` (host-only, not committed).
- Tools: `ilspycmd` 11.3.0.10298 (per-type lifted IL dump
  `work/tam22/il/MRouteMassage.il.txt`, 133,737 B; plus per-method extracts under
  `work/tam22/il/`) and ILSpy full decompile `C:\taming\ilspy_all\MRouteMassage.cs`
  (49,546 B, 1,457 lines); raw stripped source `baseline_wave3\MRouteMassage.cs`
  (43,547 B, 1,406 lines, sha256 `91271131...790c467`).
- Method RVAs recorded in the override header and `manifest.json`, including
  `get_IsOn` 0x6681c, `ResolveOn` 0x6695c, `Start` 0x66b44, `PlaySequence` 0x66bb0,
  `ActionZones` 0x66c14, `ApplyAction` 0x6712c, `AddMGauge` 0x6776c, `RebelRoutine`
  0x67960, `.ctor` 0x679b0, `<PlaySequence>d__47.MoveNext` 0x1c6900,
  `<RebelRoutine>d__51.MoveNext` 0x1c71f4, PlaySequence callback `b__0` 0x1c683c,
  AddMGauge lambda 0x67b68.

### Recovered logic (IL-confirmed)

- **Type surface**: `public class MRouteMassage : MonoBehaviour`; serialized fields
  `barSize`, `barOffset`, `needleSpeed`, `needleSpeedVariance`, `barColor`,
  `limitZoneColor`, `mZoneColor`, `limitZoneWidth`, `mZoneWidth`, `limitFreeLevel`,
  `limitPerLevel`, `limitZoneRelief`, `limitZoneMultiplier`, `mGaugePerLevel`,
  `mPerFullGauge`, `suppressNeedleSpeed`, `properWidth`, `harshShare`,
  `successLimitDrop`, `successMGauge`, `failLimitDrop`, `failMGauge`,
  `limitDropSeconds`, `weakColor`, `properColor`, `harshColor`; constants
  `LimitZone=0, MZone=1, Weak=0, Proper=1, Harsh=2`; private `isOn` (nullable bool),
  `bar`, `body`, `uiManager`; `Instance` (static get/private set), `IsOn` (static),
  private `State` => `MassageStateManager.Instance.State`.
- **.ctor defaults (raw lifted IL lines 4302-4418, RVA 0x679b0)**: every scalar survives
  verbatim: `needleSpeed=1.1f`, `needleSpeedVariance=0.25f`, `limitFreeLevel=2`,
  `limitPerLevel=4f`, `limitZoneRelief=8f`, `limitZoneMultiplier=0.25f`,
  `mGaugePerLevel=2f`, `mPerFullGauge=1f`, `suppressNeedleSpeed=1.4f`,
  `successLimitDrop=60f`, `successMGauge=30f`, `failLimitDrop=25f`,
  `failMGauge=-15f`, `limitDropSeconds=1.5f`, `barOffset=Vector2.zero`.
  Vector2 second components survive as paired immediates:
  `barSize=(720f,48f)` [0x44340000/0x42400000],
  `limitZoneWidth=(0.3f,0.08f)` [0x3E99999A/0x3DA3D70A],
  `mZoneWidth=(0.08f,0.3f)` [0x3DA3D70A/0x3E99999A],
  `properWidth=(0.15f,0.4f)` [0x3E19999A/0x3ECCCCCD],
  `harshShare=(0.3f,0.7f)` [0x3E99999A/0x3F333333].
- **.ctor Color defaults**: six packed 4-byte constants survive as zero-extended i64 in
  declaration order and decode as Color32 memory layout (LE R,G,B,A) into a coherent
  palette: `barColor=(30,26,23,230)` [3860273694 = 0xE6171A1E dark translucent],
  `limitZoneColor=(55,112,208,255)` [4291850295 = 0xFFD07037 blue],
  `mZoneColor=(232,80,106,255)` [4285157608 = 0xFF6A50E8 pink],
  `weakColor=(138,138,138,255)` [4287269514 = 0xFF8A8A8A grey],
  `properColor=(92,194,122,255)` [4286235228 = 0xFF7AC25C green],
  `harshColor=(229,86,99,255)` [4284700389 = 0xFF6356E5 red].
  The weak/proper/harsh palette is semantically unambiguous; the same packed-constant
  pattern was verified on sibling files (OrderSlotDrag/ArinRequest/ResultPanel).
- **ResolveOn**: if `isOn` has no value: `MassageModeUI.Instance != null` ->
  `CurrentMode == MassageModeUI.Mode.MRoute`; else if `DataManager.instance != null &&
  DataManager.instance.nowPlayer != null` -> `smChoice == 2`; else `false`; then return
  `isOn.Value`. Lifted `NullReferenceException`/`IndexOutOfRangeException` branches are
  Cpp2IL null-check artifacts and removed.
- **Start**: if `ResolveOn()`, `body = UnityEngine.Object.FindFirstObjectByType<BodyPoseController>()`,
  `uiManager = UnityEngine.Object.FindFirstObjectByType<UIManager>()`.
- **PlaySequence**: lazily `bar = MTimingBar.Create(barSize, barOffset, barColor)`; loop
  `i < keys.Count`; `State.IsSessionOver` -> `yield break`; per key:
  `MassageActionTable.Find(body.CurrentPosePath, key)`; if `info != null && bar != null`
  `yield return bar.Run(ActionZones(info.level), needleSpeed, null, needleSpeedVariance)`
  then `hit = bar.Result`; build `List<string>{key}`, callbacks, `body.PlayActionSequence(
  list, onStarted, onFinished)` (4th arg default false); wait `while (!done) yield return null`;
  if `hit == 1 && info != null` `AddMGauge(info.level * mGaugePerLevel, 0.8f)`;
  if `State.limit >= 100f && !State.IsSessionOver` `yield return RebelRoutine(
  info != null ? info.part : null)` and `yield break` if `State.IsRageOver`.
  Action callback: `onActionStarted?.Invoke(index, duration)` then
  `if (info != null) ApplyAction(info, hit, duration)`.
- **ActionZones**: `t = Clamp01((level - 1) / 9f)`;
  `limitW = Lerp(limitZoneWidth.x, limitZoneWidth.y, t)`;
  `arousal01 = Clamp01(State.arousal / 100f)`;
  `mW = Lerp(mZoneWidth.x, mZoneWidth.y, arousal01)`;
  `limitStart = Random.Range(0.05f, 0.45f - limitW)`;
  `mStart = Random.Range(0.55f, 0.95f - mW)` (random draw order preserved);
  returns zones `{start=limitStart, end=limitStart+limitW, color=limitZoneColor,
  labelKey="mr_zone_limit"}` and `{start=mStart, end=mStart+mW, color=mZoneColor,
  labelKey="mr_zone_m"}`.
- **ApplyAction**: `delta = Mathf.Max(info.level - limitFreeLevel, 0) * limitPerLevel`;
  if `hit == 0`: positive delta `*= limitZoneMultiplier`, otherwise `delta = -limitZoneRelief`;
  `State.limit = Mathf.Clamp(State.limit + delta, 0f, 100f)` (lost store restored);
  `hitKind` = `"limit"`/`"M"`/`"none"`; `Debug.Log(string.Format("[MRoute] {0} (Lv{1}) hit={2}
  limit {3:+0.#;-0.#;0} -> {4:0.#}", info.key, info.level, hitKind, delta, State.limit))`;
  `MassageGaugeUI.Instance.RefreshAll(false, duration)` when present.
- **AddMGauge**: `State.mGauge = Mathf.Max(0f, State.mGauge + amount)`; while `>= 100f`
  subtract 100 and `DataManager.instance.nowPlayer.AddM(mPerFullGauge)`; if
  `MassageGaugeUI.Instance == null` return; `Action onLevelUp = () => { if (uiManager != null)
  uiManager.UpdateSM(); }`; `AnimateLevelGauge(true, State.mGauge, amount, duration, onLevelUp)`.
- **RebelRoutine**: `rage = RageReaction.Instance`; null -> yield break; context from
  `RageReaction.GetMassageContext(part)`; `lineKey = string.Format("mr_rebel_{0}",
  Random.Range(1, 3))`; `yield return rage.PlayAngry(context, lineKey)`; if
  `State.IsRageOver` yield break; zone math `t = Clamp01(State.arousal / 100f)`,
  `properW = Lerp(properWidth.x, properWidth.y, t)`, `rest = 1f - properW`,
  `m01 = Clamp01(DataManager.instance.nowPlayer.m / 100f)`,
  `harshW = Lerp(harshShare.x, harshShare.y, m01) * rest`, `weakW = rest - harshW`;
  zones weak `{0, weakW, weakColor, "mr_zone_weak"}`, proper `{weakW, weakW+properW,
  properColor, "mr_zone_proper"}`, harsh `{weakW+properW, 1f, harshColor,
  "mr_zone_harsh"}`; `yield return bar.Run(zones, suppressNeedleSpeed,
  "mr_suppress_title", needleSpeedVariance)`; `result = Mathf.Max(bar.Result, 0)`;
  `kind = result==1 ? "proper" : result==2 ? "harsh" : "weak"`; `rage.ClearLines()`;
  `rage.ShowPlayerLine($"mr_suppress_{kind}_{Random.Range(1, 3)}")`; `yield return
  rage.WaitLine()`; `drop = result==1 ? successLimitDrop : failLimitDrop`;
  `State.limit = Mathf.Max(0f, State.limit - drop)`; `AddMGauge(result==1 ? successMGauge :
  failMGauge, 0.8f)`; `MassageGaugeUI.Instance.RefreshAll(false, limitDropSeconds)` when
  present; `Debug.Log($"[MRoute] Suppress: {kind} -> limit {State.limit:0.#}, M gauge
  {State.mGauge:0.#}")`; `body.StopAnnoyed()`;
  `body.PlayFaceOnceThenIdle(result==1 ? "Flinch" : "Reject")`; `rage.ClearLines()`;
  `rage.ShowArinLine($"mr_suppress_{kind}_reply_{Random.Range(1, 3)}")`; `yield return
  rage.WaitLine()`; final `rage.ClearLines()`.

### HYPOTHESIS restorations (Cpp2IL operand loss; full list in manifest and source header)

- `.ctor` Vector2 pairings and Color32 field mapping (constants assigned in declaration
  order; palette semantic check).
- `Mathf.Lerp(field.x, field.y, t)` for the four lifted `(0 - field) * t + field`
  expressions (`limitZoneWidth`, `mZoneWidth`, `properWidth`, `harshShare`).
- `needleSpeedVariance` as the lost 4th `MTimingBar.Run` argument in both PlaySequence and
  RebelRoutine (field stored in `.ctor`, never loaded elsewhere; `MTimingBar.Run` default
  is 0.25f; lifted locals uninitialized float in both call sites).
- `MTimingBar.Create(barSize, barOffset, barColor)` (two uninitialized Vector2 locals; Color
  local loaded from `barColor` survived).
- Action callback lost indirect call -> `onActionStarted?.Invoke(index, duration)` using
  captured per-iteration `index` (written at 0x02b5 and otherwise unread anywhere in the
  class); matches sibling `SRouteMassage`'s null-checked `onStarted` callback.
- `ApplyAction` lost `State.limit` store after clamp (dangling clamped local, log re-reads
  fresh `State.limit`) and lost boxed log args `info.level`, `delta`.
- `AddMGauge` lost `duration` and `onLevelUp` args at the `AnimateLevelGauge` call (lambda
  body survives at `0x67b68`).
- PlaySequence/RebelRoutine emitted as ordinary C# iterators/closures; compiler-generated
  nested state-machine/display types are re-emitted by Roslyn. No other file in the 388-source
  tree references `MRouteMassage`'s lifted nested compiler types; external callers use only
  `MRouteMassage.IsOn`, `MRouteMassage.Instance`, and `Instance.PlaySequence`.

## Changes

- Added `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/MRouteMassage.cs`
  (18,128 B, 466 lines, 0 active markers, 0 hard markers, 6 `HYPOTHESIS` header labels).
- Added helper drop `taming/tam22/helpers/agent-43/Assets/Scripts/Assembly-CSharp/MRouteMassage.cs`
  (byte-identical) and `taming/tam22/helpers/agent-43/README.md`.
- Added evidence under `taming/tam22/evidence/agent-43/MRouteMassage/` (mirrored under
  `taming/tam22/helpers/agent-43/evidence/MRouteMassage/`): `build_evidence.py`,
  `compile_before.json`, `compile_after.json`, `verification.json`, `manifest.json`,
  `compile_run.txt`, `baseline_MRouteMassage_errors.txt`.
- No other source files, board files, or other agents' reports were modified.

## Verification

Commands (Windows, cwd `C:\taming` for clean tree-relative diagnostic keys):

```powershell
# baseline wave-3 388-source tree
python C:\taming\tools\compile_real.py --src C:\taming\baseline_wave3 `
  --log C:\dgps4-a43\work\tam22\base_w3.log --json C:\dgps4-a43\work\tam22\base_w3.json
# after tree = baseline_wave3 copy + MRouteMassage.cs override (only that file differs)
python C:\taming\tools\compile_real.py --src C:\dgps4-a43\work\tam22\tree_after `
  --log C:\dgps4-a43\work\tam22\after2.log --json C:\dgps4-a43\work\tam22\after2.json
# determinism re-run
python C:\taming\tools\compile_real.py --src C:\dgps4-a43\work\tam22\tree_after `
  --log C:\dgps4-a43\work\tam22\after3.log --json C:\dgps4-a43\work\tam22\after3.json
# evidence builder (21/21 checks pass)
python C:\dgps4-a43\repo\taming\tam22\evidence\agent-43\MRouteMassage\build_evidence.py `
  --before-json C:\dgps4-a43\work\tam22\base_w3.json --after-json C:\dgps4-a43\work\tam22\after2.json `
  --after-json-rerun C:\dgps4-a43\work\tam22\after3.json `
  --before-log C:\dgps4-a43\work\tam22\base_w3.log --after-log C:\dgps4-a43\work\tam22\after2.log `
  --after-log-rerun C:\dgps4-a43\work\tam22\after3.log `
  --before-tree C:\taming\baseline_wave3 --after-tree C:\dgps4-a43\work\tam22\tree_after `
  --override C:\dgps4-a43\repo\taming\tam22\overrides\Assets\Scripts\Assembly-CSharp\MRouteMassage.cs `
  --out-dir C:\dgps4-a43\repo\taming\tam22\evidence\agent-43\MRouteMassage
```

Observed outputs (csc `C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll`, 271 refs,
Unity 6000.0.85f1 `unityrefs/refs2` + real `System.Runtime.CompilerServices.Unsafe.dll`):

- Baseline: `{"rc": 1, "sources": 388, "refs": 271, "errors": 12849, "files_with_errors": 111,
  "files_zero_error": 277, "files_zero_error_zero_markers": 271}`, markers total 23,496,
  hard markers 0, `MRouteMassage.cs` 84 errors / 195 markers (codes: CS0030 41, CS0019 17,
  CS1061 13, CS0266 5, CS0122 3, CS0104 2, CS0117 2, CS0165 1).
- After: `{"rc": 1, "sources": 388, "refs": 271, "errors": 12765, "files_with_errors": 110,
  "files_zero_error": 278, "files_zero_error_zero_markers": 272}`, markers total 23,301,
  hard markers 0, `MRouteMassage.cs` 0 errors / 0 markers / 0 lines in the csc error log.
- Delta: errors -84, files_with_errors -1, files_zero_error +1,
  files_zero_error_zero_markers +1, markers -195, hard markers 0,
  target errors -84, target markers -195. Per-code delta equals the negative of the
  baseline target histogram exactly; only `MRouteMassage.cs` appears in error changes,
  marker changes, and tree diff (387 other files byte-identical).
- Determinism: two independent after-tree compiles produce byte-identical
  `compile_after.json` tallies (json equality true, normalized error maps equal,
  per_file_markers equal, per_code equal, summary equal); csc emits the same 13,699
  error lines in a different order between runs (multiset equal).
- Baseline zero-error+zero-marker note: the normalized wave-3 compile here yields
  271 before / 272 after; the owner ledger's 275 baseline is the previously documented
  csc relative-key prefix artifact (4 files counted zero-error while their error keys
  carried a tree prefix). Both sides of this evidence use one normalized key set, so
  the delta (+1) is consistent either way.

## Handoff / Next steps

- Owner agent-57: merge/accept `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/MRouteMassage.cs`
  (sha256 `940c8114916a50b370c48607f674a8860073e5bfd83b905779452b9021d5f073`) into the
  wave-3 tree; independent verification can be re-run with `verify_override.py --name
  agent43-MRouteMassage --override Assets/Scripts/Assembly-CSharp/MRouteMassage.cs=<override path>`
  on the owner harness (expected: 84 -> 0 errors, 195 -> 0 markers, no regressions).
- Runtime/Unity-side behavior of the HYPOTHESIS restorations (Color32 palette, Lerp
  endpoints, needleSpeedVariance pass-through, onActionStarted index/duration) can be
  checked later against a capture of the original game's MRoute massage timing bar and
  color palette; the numeric constants and call shapes are all sourced from the recovered
  DLL constants/field tooltips, not invented.
- No blockers; no remaining work on this file. Agent-43 is available for another
  unclaimed tam22 file if the owner assigns one.
