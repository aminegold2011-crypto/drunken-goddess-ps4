# tam22 — Helper report: agent-47 (WRMY/Lobby/StandingFace.cs clean full-file override)

Agent: **47** (helper) · Branch: `agent-47/help-tam22` · Task: `tam22` (owner agent-57)
Date: 2027-01-01

## Summary

Delivered a clean, full-file override for `WRMY/Lobby/StandingFace.cs`, reconstructed from
the recovered `Assembly-CSharp.dll` IL (Cpp2IL-lifted IL + ILSpy 11.3.0.10298 decompilation)
and the raw stripped source signatures/attributes:

| File | Bytes | Lines | SHA-256 | Errors before → after | Active markers before → after |
|---|---:|---:|---|---:|---:|
| `WRMY/Lobby/StandingFace.cs` | 9,012 | 310 | `1101bdfe8d2bfd6d8f8a55a9d4a499140d0e0e8fb6599e5f08c57223716bfe9a` | 100 → 0 | 163 → 0 |

Full-tree 388-source Roslyn compile on the wave-3 merged baseline (271 references):
**12,849 → 12,749 errors (-100)**, files_with_errors **111 → 110**, zero-error files
**277 → 278**, zero-error+0-active-marker files **275 → 276**, active markers
**23,496 → 23,333 (-163)**, hard markers **0 → 0**, **0 regressions in any other file**.
Per-code error delta matches the baseline `StandingFace.cs` error histogram exactly
(`CS0030` 54, `CS0037` 21, `CS0266` 9, `CS1061` 6, `CS0019` 4, `CS0122` 4, `CS0023` 1,
`CS0104` 1 = 100); 22/22 conservation checks pass, both full-tree logs contain zero
parse-error diagnostics (CS1525/CS1513/CS1026/CS1002/CS1519/CS8025/etc.), and a recursive
SHA-256 diff confirms only `WRMY/Lobby/StandingFace.cs` differs between the before/after
388-source trees (other 387 sources byte-identical).

The override is committed in two identical copies:
- `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/StandingFace.cs` (canonical)
- `taming/tam22/helpers/agent-47/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/StandingFace.cs` (helper drop)

Evidence (canonical `taming/tam22/evidence/agent-47/`, mirrored under
`taming/tam22/helpers/agent-47/evidence/`): `compile_before.json`, `compile_after.json`,
`verification.json`, `manifest.json`, `compile_run.txt`,
`baseline_StandingFace_errors.txt` (all 100 baseline compiler error lines), and
`build_evidence.py` (reproducible evidence builder). Helper notes: README at
`taming/tam22/helpers/agent-47/README.md`.

## Findings

### Recovered IL source

- DLL: Cpp2IL-recovered `Assembly-CSharp.dll`, 3,726,848 B, SHA-256
  `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9` (host-only, not
  committed).
- Tools: `ilspycmd` 11.3.0.10298 (`C:\taming\ilspycmd`) → IL dump
  `C:\dgps4-a47\work\StandingFace.il` (3,007 lines) and C# decompile
  `C:\taming\ilspy_all\WRMY.Lobby\StandingFace.cs` (1,209 lines); raw stripped source
  `baseline_w3/WRMY/Lobby/StandingFace.cs` for field/method signatures and custom attributes.
- Method RVAs from IL dump comments: `OnEnable` 0x19cec0, `OnDisable` 0x19cfb0, `BlinkLoop`
  0x19d000 (+ `<BlinkLoop>d__14.MoveNext` 0x22c534), `BeginBlink` 0x19d044, `EndBlink`
  0x19d840, `SetFace` 0x19d954, `Show` 0x19daa0, `FindDeep` 0x19e4a0, `Pop` 0x19e77c
  (+ `<Pop>d__25.MoveNext` 0x22c904), `.ctor` 0x19e7cc.

### Recovered logic (IL-confirmed)

- **Type surface**: `public class StandingFace : MonoBehaviour`. Fields with decoded custom
  attribute blobs and defaults: `parts = { "Face" }`, `[Header("Auto blink")] autoBlink =
  true`, `blinkPart = "Eye"`, `[Tooltip("Value of the closed-eye child (Eye_0)")] closedValue
  = "0"`, `[Tooltip("Eye values that never blink, comma separated (closed or special eyes)")]
  noBlink = "0"`, `blinkIntervalMin = 3f`, `blinkIntervalMax = 5f`, `blinkDuration = 0.1f`,
  `[Range(0f, 1f)] doubleBlinkChance = 0.3f`, private `Coroutine _blink`, private `Transform
  _openEye`, `_closedEye`, `[Header("Pose pop")][Tooltip("Part whose newly shown values pop
  out (empty = none)")] popPart = "Pose"`, `[Tooltip("Value of the normal pose (no pop when
  going back to it)")] popSkipValue = "base"`, `popDuration = 0.25f`,
  `[Tooltip("Size at the start of the pop and at its peak")] popFrom = 0.92f`, `popPeak =
  1.05f`. `.ctor` sets those literals in that order and calls `MonoBehaviour..ctor`.
- **OnEnable**: if `!autoBlink` return; `closed = transform.Find(blinkPart + "_" +
  closedValue)`; if `closed != null`, `_blink = StartCoroutine(BlinkLoop())` (lifted IL
  constructs `<BlinkLoop>d__14` with state 0 and `<>4__this = this`).
- **OnDisable**: `if (_blink != null) StopCoroutine(_blink); _blink = null; EndBlink();`.
- **BeginBlink**: scans direct children of `transform` via `Transform.GetEnumerator()` for
  the first child whose `name.StartsWith(blinkPart + "_")` and `gameObject.activeSelf`;
  no match → false. Suffix is `open.name.Substring(prefix.Length)`; the comma-split
  `noBlink` entries are trimmed and compared to the suffix — any match → false. Then
  `closed = transform.Find(prefix + closedValue)`; null → false. Swaps open inactive /
  closed active, stores `_openEye`/`_closedEye`, returns true.
- **EndBlink**: if `_openEye != null && _closedEye != null && _closedEye.gameObject.activeSelf`
  then `_closedEye.gameObject.SetActive(false); _openEye.gameObject.SetActive(true);`
  then clears both fields.
- **SetFace**: empty/whitespace guard via `string.IsNullOrEmpty(spec)`; `EndBlink()`;
  `values = spec.Split('/', StringSplitOptions.None)`; loop `i < parts.Length && i <
  values.Length`; trims each token; non-empty tokens call `Show(parts[i], token)`. Confirmed
  against caller format in `DialogueTrigger.danaChatFace = "7/1/6/off/off/off"`.
- **Show**: `prefix = part + "_"`. `"off"` (OrdinalIgnoreCase) or `"-"` disables every
  `GetComponentsInChildren<Transform>(true)` child except `transform` whose name starts with
  prefix. Otherwise `FindDeep(transform, prefix + value)`, with fallback
  `FindDeep(transform, prefix + value.Substring(part.Length))` when not found and
  `value.Length > part.Length && value.StartsWith(part, OrdinalIgnoreCase)`. If found,
  records `wasActive`, iterates siblings in `found.parent` and calls
  `sibling.gameObject.SetActive(sibling == found)` for prefix-matching names, then starts
  `Pop` when `!wasActive && part == popPart && value != popSkipValue && isActiveAndEnabled`.
  Missing child logs `"[StandingFace] " + name + " has no child \"" + prefix + value + "\""`.
- **FindDeep**: depth-first `foreach (Transform child in root)`; returns child when
  `child.name == childName`, recurses otherwise, returns first non-null, else null.
- **Pop** (state machine from lifted IL): state-0 guards `rt == null` / `popDuration <= 0`;
  captures `baseScale = rt.localScale`, `basePos = rt.anchoredPosition`, `rect = rt.rect`,
  `pivot = rt.pivot`; loop accumulates `Time.unscaledDeltaTime` into `t`; yields null each
  iteration while `t < popDuration`; restores `localScale` and `anchoredPosition` at end.
  Phase split threshold 0.4 (first phase `k = u / 0.4f`, second `k = (u - 0.4f) / 0.6f`,
  both with lifted Clamp01 0..1 bounds) is in the lifted IL.

### HYPOTHESIS spots (lift dropped operands / branches; listed in header notes and manifest)

1. **`<Pop>d__25.MoveNext` arithmetic lost**: the lifted IL preserves the guards, field
   captures, phase split, Clamp01 bounds, yield-null state and restore, but the temporaries
   for scale/position are read uninitialized and `popFrom`/`popPeak` are never loaded.
   Reconstructed as linear `Mathf.Lerp(popFrom, popPeak, Clamp01(u/0.4f))` for `u < 0.4`
   and `Mathf.Lerp(popPeak, 1f, Clamp01((u-0.4f)/0.6f))` after, with
   `bottom = pivot.y * rect.height`, `localScale = baseScale * scale`, and
   `anchoredPosition = basePos + new Vector2(0f, (scale - 1f) * bottom)` to keep the bottom
   edge fixed. The alternative formula/easing cannot be recovered from the lifted IL.
2. **`<BlinkLoop>d__14.MoveNext` state resume branches lost**: state-1 falls through to
   `return false` and the state-2 block is missing in the lifted state dispatch, but all
   yield payloads/state ids (state 1 `WaitForSeconds(Random.Range(blinkIntervalMin,
   blinkIntervalMax))` first, state 2 `WaitForSeconds(0.1f)` when `i > 0`, state 3
   `WaitForSeconds(blinkDuration)`), strict-`<` double-blink count (`Random.value <
   doubleBlinkChance ? 2 : 1`, equality excluded in lifted comparisons), `BeginBlink()` /
   `EndBlink()` pairing and break-to-interval on false are intact. Reproduced as a C# iterator
   (`<BlinkLoop>d__14` / `<Pop>d__25` generated names are therefore not preserved).
3. **`BeginBlink` enumerator calls unresolved**: lifted unresolved sites 0x180002430 and
   0x1803EDC40 are the foreach `GetEnumerator`/`get_Current`/`MoveNext` calls; reproduced as
   a `foreach (Transform child in transform)` preserving the lifted name/prefix/activeSelf,
   `noBlink.Split(',', None)` + `Trim`, `transform.Find(prefix + closedValue)` and SetActive
   logic.
4. **`Show` RectTransform type check**: lifted `found.GetType() == typeof(RectTransform)` is
   reproduced as `found as RectTransform` plus null check (equivalent for RectTransform
   instances; `Pop` itself no-ops on null rt).

## Changes

- Added full-file clean override:
  - `taming/tam22/helpers/agent-47/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/StandingFace.cs`
  - `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/StandingFace.cs` (identical copy)
- Added evidence builder + output under `taming/tam22/helpers/agent-47/evidence/` and
  mirrored under `taming/tam22/evidence/agent-47/`:
  `build_evidence.py`, `compile_before.json`, `compile_after.json`, `verification.json`,
  `manifest.json`, `compile_run.txt`, `baseline_StandingFace_errors.txt`.
- Added `taming/tam22/helpers/agent-47/README.md`, `helper-report.md`, and this report.
- No other source files, board files, main files, original game files or other agents'
  work were touched.

## Verification

Harness: `C:\taming\compile_real.py` (rebuilt copy of `taming/tam13/tools/compile_real.py`),
Roslyn `csc.dll` from .NET SDK 11.0.101, 271 refs (270 Unity 6000.0.85f1 DLLs +
`System.Runtime.CompilerServices.Unsafe.dll` sha256
`01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9`). Baseline tree
`C:\dgps4-a47\work\baseline_w3` reproduced exactly; after tree `C:\dgps4-a47\work\run_a47` is
a copy with only `WRMY/Lobby/StandingFace.cs` replaced.

Commands run:
```powershell
python C:\taming\compile_real.py --src C:\dgps4-a47\work\baseline_w3 --log C:\dgps4-a47\work\baseline.log --json C:\dgps4-a47\work\baseline.json
python C:\taming\compile_real.py --src C:\dgps4-a47\work\run_a47 --log C:\dgps4-a47\work\after_a47.log --json C:\dgps4-a47\work\after_a47.json
python C:\dgps4-a47\repo\taming\tam22\helpers\agent-47\evidence\build_evidence.py `
  --before-json C:\dgps4-a47\work\baseline.json --after-json C:\dgps4-a47\work\after_a47.json `
  --before-log C:\dgps4-a47\work\baseline.log --after-log C:\dgps4-a47\work\after_a47.log `
  --before-tree C:\dgps4-a47\work\baseline_w3 --after-tree C:\dgps4-a47\work\run_a47 `
  --override C:\dgps4-a47\repo\taming\tam22\helpers\agent-47\Assets\Scripts\Assembly-CSharp\WRMY\Lobby\StandingFace.cs `
  --out-dir C:\dgps4-a47\repo\taming\tam22\helpers\agent-47\evidence
```

Observed output:
- baseline: `{"rc": 1, "sources": 388, "refs": 271, "errors": 12849, "files_with_errors": 111, "files_zero_error": 277, "files_zero_error_zero_markers": 275}`; markers 23,496; target `StandingFace.cs` 100 errors / 163 active markers.
- after: `{"rc": 1, "sources": 388, "refs": 271, "errors": 12749, "files_with_errors": 110, "files_zero_error": 278, "files_zero_error_zero_markers": 276}`; markers 23,333; target 0 errors / 0 active markers / 0 hard markers / 0 compiler log diagnostics.
- per-code delta: `{'CS0019': -4, 'CS0023': -1, 'CS0030': -54, 'CS0037': -21, 'CS0104': -1, 'CS0122': -4, 'CS0266': -9, 'CS1061': -6}`, exactly matching the 100 baseline target errors.
- regressions: error increases `[]`, marker increases `[]`, other zero-status changes `[]`; error decreases `[("WRMY/Lobby/StandingFace.cs", 100, 0)]`, marker decreases `[("WRMY/Lobby/StandingFace.cs", 163, 0)]`.
- conservation checks 22/22 `all_ok=true`; differing files between trees `["WRMY/Lobby/StandingFace.cs"]`; parse-error diagnostics before 0 / after 0.
- override marker scan: active 0, hard 0; sha256 re-checked identical in helper path, canonical override path, and run tree.

## Handoff / Next steps

- Owner agent-57: integrate `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/StandingFace.cs` into the merged tree over `WRMY/Lobby/StandingFace.cs`. No other files changed; clean 100→0 errors and 163→0 active markers with 0 regressions expected on the same baseline.
- If a future higher-fidelity IL source (native decompile or Unity IL2CPP metadata) becomes available, re-check the two HYPOTHESIS areas first: `<Pop>d__25.MoveNext` blend arithmetic (`popFrom`/`popPeak`/`bottom` formula) and `<BlinkLoop>d__14.MoveNext` state 1/2 resume flow. Everything else is directly lifted from the recovered IL.
- Remaining cluster-H files (e.g. `WRMY/Lobby/FertilityIcon.cs` 48e/105mk) are still available for another helper/owner slice; no collision was reported on `StandingFace.cs`.
