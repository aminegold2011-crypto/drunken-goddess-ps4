# tam22 — Helper report: agent-47 (StandingFace.cs + HStatus.cs + StatusPageBuilder.cs clean full-file overrides)

Agent: **47** (helper) · Branch: `agent-47/help-tam22` · Task: `tam22` (owner agent-57)
Date: 2027-01-01

## Summary

Delivered three clean, full-file overrides for cluster-H files, each reconstructed from the
recovered `Assembly-CSharp.dll` IL (Cpp2IL-lifted IL + ILSpy 11.3.0.10298 decompilation)
and the raw stripped source signatures/attributes:

| File | Bytes | Lines | SHA-256 | Errors before → after | Active markers before → after |
|---|---:|---:|---|---:|---:|
| `WRMY/Lobby/StandingFace.cs` (Round 1, integrated `eca5ef5f`) | 9,012 | 309 | `1101bdfe8d2bfd6d8f8a55a9d4a499140d0e0e8fb6599e5f08c57223716bfe9a` | 100 → 0 | 163 → 0 |
| `WRMY/Lobby/HStatus.cs` (Round 2) | 17,213 | 620 | `355808a899bd78ba5194e42b9e6a7029e7f01b84d24981e7e2a4b5dedb22b384` | 67 → 0 | 196 → 0 |
| `StatusPageBuilder.cs` (Round 3, root path) | 21,278 | 613 | `9b5ecd90692171c54d41a8f5a8e0b097c479b8c06216254e9002a9a44b398483` | 89 → 0 | 168 → 0 |

Each round was verified independently on the wave-3 merged 388-source baseline with a
full-tree Roslyn compile (271 references), with the override being the only differing
source file in the after tree:

- **StandingFace.cs**: errors **12,849 → 12,749 (-100)**, files_with_errors **111 → 110**,
  files_zero_error **277 → 278**, active markers **23,496 → 23,333 (-163)**, hard markers
  **0 → 0**, **0 regressions in any other file**, 22/22 conservation checks.
- **HStatus.cs**: errors **12,849 → 12,782 (-67)**, files_with_errors **111 → 110**,
  files_zero_error **277 → 278**, active markers **23,496 → 23,300 (-196)**, hard markers
  **0 → 0**, **0 regressions in any other file**, 24/24 conservation checks, and the 16
  baseline `CS0079` diagnostics (including the four `HStatus.Changed` reads) are unchanged.
- **StatusPageBuilder.cs**: errors **12,849 → 12,760 (-89)**, files_with_errors **111 → 110**,
  files_zero_error **277 → 278**, active markers **23,496 → 23,328 (-168)**, hard markers
  **0 → 0**, **0 regressions in any other file**, 24/24 conservation checks; the 4 baseline
  `CS8500` warnings that mentioned `StatusPageBuilder.cs` are also gone.

Zero-error+0-active-marker files, computed from normalized per-file maps, go **271 → 272**
for any single override (+1); the fresh raw compile_real.py scalar matches (271→272),
while the owner-ledger scalar is **275 → 276** from prefix-mismatched error keys (see count
note under Verification).

The overrides are committed in identical canonical and helper-drop copies:
- `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/StandingFace.cs`
- `taming/tam22/helpers/agent-47/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/StandingFace.cs`
- `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/HStatus.cs`
- `taming/tam22/helpers/agent-47/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/HStatus.cs`
- `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/StatusPageBuilder.cs`
- `taming/tam22/helpers/agent-47/Assets/Scripts/Assembly-CSharp/StatusPageBuilder.cs`

Evidence:
- Round 1 canonical `taming/tam22/evidence/agent-47/` (mirrored under
  `taming/tam22/helpers/agent-47/evidence/`): `compile_before.json`, `compile_after.json`,
  `verification.json`, `manifest.json`, `compile_run.txt`,
  `baseline_StandingFace_errors.txt`, `build_evidence.py`.
- Round 2 canonical `taming/tam22/evidence/agent-47/HStatus/` (mirrored under
  `taming/tam22/helpers/agent-47/evidence/HStatus/`): `compile_before.json`,
  `compile_after.json`, `verification.json`, `manifest.json`, `compile_run.txt`,
  `baseline_HStatus_errors.txt` (all 67 baseline error lines), `build_evidence.py`.
- Round 3 canonical `taming/tam22/evidence/agent-47/StatusPageBuilder/` (mirrored under
  `taming/tam22/helpers/agent-47/evidence/StatusPageBuilder/`): `compile_before.json`,
  `compile_after.json`, `verification.json`, `manifest.json`, `compile_run.txt`,
  `baseline_StatusPageBuilder_errors.txt` (all 89 baseline error lines), `build_evidence.py`.
- Helper notes: `taming/tam22/helpers/agent-47/README.md`.

## Findings

### Round 1 — `WRMY/Lobby/StandingFace.cs`

#### Recovered IL source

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

#### Recovered logic (IL-confirmed)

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

#### HYPOTHESIS spots (lift dropped operands / branches; listed in header notes and manifest)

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

### Round 2 — `WRMY/Lobby/HStatus.cs`

#### Recovered IL source

- DLL: same recovered `Assembly-CSharp.dll` (3,726,848 B, SHA-256
  `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`).
- Tools: `ilspycmd` 11.3.0.10298 IL dump `C:\dgps4-a47\work\tam22\HStatus.il`
  (162,078 bytes, 6,139 lines); ILSpy C# decompile
  `C:\taming\ilspy_all\WRMY.Lobby\HStatus.cs` (52,722 bytes, 1,825 lines); raw stripped
  baseline `C:\taming\baseline_wave3\WRMY\Lobby\HStatus.cs` (52,550 bytes, 1,826 lines).
- Method RVAs: `.cctor` 0x1744f4, `add_Changed` 0x171284, `remove_Changed` 0x1713a4,
  `get_Player` 0x1714c4, `Level` 0x171550, `LevelFor` 0x171624, `Ensure` 0x171728,
  `NotifyChanged` 0x171f0c, `OnMassageTouch` 0x171f7c, `OnActionContact` 0x171fec,
  `PartFromMassage` 0x172100, `Apply` 0x172454, `Touch` 0x172838, `IsKissBy` 0x17293c,
  `Kiss` 0x1729d8, `get_Contacts` 0x172ba8, `get_LifeEvents` 0x173358, `OnNewDay` 0x173c1c,
  `ReadCsv` 0x174434, `SplitList` 0x174494.
- Nested iterator state machines: `<ReadCsv>d__38` and `<SplitList>d__39`; reproduced as C#
  `yield` methods preserving the lifted state-machine logic.

#### Recovered logic (IL-confirmed)

- **Constants/fields**: `MaxLevel = 4`, `PublicParts = 3`, `Hand = 0` … `Foot = 7`,
  `LevelAffection = { 0f, 10f, 20f, 30f }`, `PartKeys = { "hand", "shoulder", "back",
  "chest", "thigh", "butt", "pussy", "foot" }`, `MassageWhat = "massage"`; private static
  `Action m_Changed` (`[CompilerGenerated]` backing field for `Changed`), `_contacts`,
  `_lifeEvents`; nested `Contact { parts, lips, tongue, by }` and `LifeEvent { id, parts,
  perYear, min, max }`.
- **Changed** (add 0x171284 / remove 0x1713a4): field-like event compiler pattern over
  `Interlocked.CompareExchange` with `Delegate.Combine`/`Delegate.Remove` retry loops and
  reference-equality comparison; restored as explicit `[CompilerGenerated]` accessors over
  `m_Changed`.
- **get_Player** 0x1714c4: `DataManager.instance == null ? null : DataManager.instance.nowPlayer`.
- **get_Contacts** 0x172ba8: lazy load `Resources.Load<TextAsset>("HStatusContacts")` via
  `ReadCsv`; `row[0]` key, `row[1]` semicolon list (`lips`/`tongue` flags, otherwise
  `Array.IndexOf(PartKeys, token)` + unknown-part warning), `row[2]` `by` default `""`;
  `contact.parts = list.ToArray()`.
- **get_LifeEvents** 0x173358: lazy load `HStatusLifeEvents`; skip rows `<3` cols; `id =
  row[0]`; parts from `row[1]` `SplitList` with unknown-part warning; `perYear =
  float.TryParse(row[2], NumberStyles.Float, CultureInfo.InvariantCulture)`; `min` from
  `row[3]` clamped `>= 1` (default 1); `max` from `row[4]` clamped `>= min` (default min).
- **Level** 0x171550: `p == null -> 1`; `Ensure(p)`; `hsSecurity < 1 -> 1`; `> 4 -> 4`;
  else `hsSecurity`.
- **LevelFor** 0x171624: `num = 1`; for `i = 1..LevelAffection.Length-1` if `!(affection <
  LevelAffection[i])` `num = i + 1`; return `num`.
- **Ensure** 0x171728: ensure `hsTouchCount`/`hsTouchMonth`/`hsTouchDay`/`hsTouchWhat`/
  `hsTouchYear` (null or length != 8) with literals `{62000,154,35,12,41,7,0,23}`,
  `{4,6,6,5,6,3,0,5}`, `{12,10,7,28,3,2,0,30}`, `{"handshake","manager","zipper","stylist",
  "trainer","member","","taping"}` and `year[i] = (what[i] == "massage") ? currentYear : 1`
  (names ensured before the year loop); zero-init `hsCumCount`/`hsCumMl` length 4;
  `hsVersion < 1` migration sets version 1, `orgasms = 1`, `nippleMasturbationCount =
  max(2, ...)`, `hsSecurity >= 1`, removes `"h_status1"` from `eroUnlocked` and
  `eroNoticePending`; `hsVersion < 2` migration sets version 2 and if `hsTouchWhat[2]` empty
  and `hsTouchMonth[2] == 0` sets month 6, day 7, what `"zipper"`.
- **NotifyChanged** 0x171f0c: `m_Changed?.Invoke()`.
- **OnMassageTouch** 0x171f7c: `Contacts.TryGetValue(pose + "/" + key, out value)`;
  `Apply(PartFromMassage(massagePart), value)`.
- **OnActionContact** 0x171fec: if `pairKey` non-empty and `Contacts.TryGetValue(pairKey,
  out contact)` → `Apply(-1, contact)` and return; if `key` empty return; if
  `Contacts.TryGetValue(key, out contact)` → `Apply(-1, contact)`.
- **PartFromMassage** 0x172100: switch mapping `arm→0`, `shoulder→1`, `back`/`waist→2`,
  `chest→3`, `leg→4`, `butt→5`, `groin→6`, default `-1`.
- **Apply** 0x172454: `DataManager.instance == null` or `nowPlayer == null` or
  `(basePart < 0 && c == null)` → return; `Ensure(nowPlayer)`; `basePart >= 0` →
  `Touch(nowPlayer, basePart, "massage", 1)`; if `c != null`: for each part in `c.parts`
  except `basePart` call `Touch(nowPlayer, part, "massage", 1)`; if `IsKissBy(c.by)` lips →
  `Kiss(nowPlayer, false, c.by)`, tongue → `Kiss(nowPlayer, true, c.by)`; final
  `m_Changed?.Invoke()`.
- **Touch** 0x172838: `hsTouchCount[i] = (int)Math.Min(int.MaxValue, (long)hsTouchCount[i] +
  amount)`; sets `hsTouchMonth/Day/Year[i]` to `currentMonth/Day/Year` and `hsTouchWhat[i]`
  to `what`.
- **IsKissBy** 0x17293c: `by == "lips" || by == "tongue" || by == "cock"`.
- **Kiss** 0x1729d8: shallow (`!deep`) increments `hsKissCount` when `< int.MaxValue`, sets
  `hsKissRecentWhat/Year/Month/Day`; deep initializes `hsDeepKissFirst*` when
  `hsDeepKissCount <= 0 || string.IsNullOrEmpty(hsDeepKissFirstWhat)`, increments
  `hsDeepKissCount` when `< int.MaxValue`, sets `hsDeepKissRecent*`.
- **OnNewDay** 0x173c1c: `p == null` return; `Ensure`; `touched = false`; foreach
  `LifeEvent` in `LifeEvents`: skip `parts.Length == 0`; skip unless `Random.value <
  perYear / 365f`; `amount = Random.Range(min, max + 1)`; foreach part `Touch(p, part,
  lifeEvent.id, amount)`; `Debug.Log(string.Format("[HStatus] {0}/{1}: {2} +{3}",
  p.currentMonth, p.currentDay, lifeEvent.id, amount))`; `touched = true`; after loop if
  `touched` `m_Changed?.Invoke()`.
- **ReadCsv** 0x174434 (`<ReadCsv>d__38`): `Resources.Load<TextAsset>(resource)`; null →
  `Debug.LogWarning("[HStatus] Missing Resources/" + resource + ".csv")` and `yield break`;
  `header = true`; split `'\n'` (`None`); trim; skip empty/`#` lines; skip first non-comment
  header row; split `','` (`None`), trim cells; yield rows with `Length > 0 && row[0].Length
  > 0`.
- **SplitList** 0x174494 (`<SplitList>d__39`): split `';'` (`None`), trim, yield non-empty
  entries.

#### HYPOTHESIS spots (listed in header notes and manifest)

1. **Level gate**: lifted IL begins with unresolved `Method not found @1804EC260`, whose
   non-null result gates an immediate return 4. The same target appears in the raw ILSpy
   decompiles of `EroUnlocks.IsUnlocked`, `PCManager`, `FertilityCycle`, `FertilityIcon` and
   `HStatusPage.Refresh`; HYPOTHESIS it is an inactive build/editor unlock-all gate, omitted
   so the shipping `hsSecurity` clamp 1..4 applies.
2. **OnNewDay format args / null checks**: boxed arguments for `string.Format("[HStatus]
   {0}/{1}: {2} +{3}")` lost operand loads (`il2cpp_value_box` unresolved). `{2} =
   lifeEvent.id` (+0x10) and `{3} = amount` are IL-backed; HYPOTHESIS `{0}/{1}` are
   `p.currentMonth`/`p.currentDay` matching the `"M/D"` prefix format. Lifted null-check
   branches on `lifeEvent`/`parts` are Cpp2IL dereference NRE thunks; only
   `parts.Length == 0` is a source-level skip.
3. **Touch widening**: lifted IL stored an `int32` add into an `int64` local then called
   `Math.Min(int64, int64)`. HYPOTHESIS source widened before addition
   (`(long)hsTouchCount[i] + amount`) to saturate at `int.MaxValue` rather than wrap.
4. **get_Player / Apply cleanup**: duplicated lifted null checks and placeholder
   `NullReferenceException` thunks restored to plain guards; unresolved `[1829A6EB7]` note is
   the inlined `IsKissBy` string tests, restored as `if (IsKissBy(c.by))`; lifted dead
   `text`/`what` assignments omitted.
5. **Contacts / LifeEvents offsets**: Cpp2IL lost field operand loads; array length +0x18,
   elements +0x20/0x28/0x30/0x38/0x40 and Contact/LifeEvent field offsets recovered from the
   lift's unmanaged-load notes; parsing, defaults and insertion order match lifted checks.
6. **Changed backing field**: raw field is private static `Action Changed`
   (`[CompilerGenerated]`) with field-like add/remove accessors. Restored as explicit
   accessors over `m_Changed` so external readers keep baseline `CS0079` diagnostics
   (`EroUnlocks.cs` 516/517, `HStatusPage.cs` 162/247).
7. **OnActionContact pairKey**: lifted `TryGetValue` result replaced by a constant; restored
   `!string.IsNullOrEmpty(pairKey) && Contacts.TryGetValue(pairKey, out contact)` precedence.
8. **PartFromMassage hash switch**: lifted string-hash comparisons restored as the equivalent
   switch mapping.
9. **ReadCsv / SplitList state machines**: unresolved compiler-generated iterator calls
   reproduced as C# `yield` methods preserving header skip, `#` comments, Trim, comma/semicolon
   split and non-empty filters.

### Round 3 — `StatusPageBuilder.cs` (root of `Assembly-CSharp`)

#### Recovered IL source

- DLL: same recovered `Assembly-CSharp.dll` (3,726,848 B, SHA-256
  `7AB8169764DB07236536AD198B7B1FD02585D9180608A336DC318C745CC147B9`).
- Tools: `ilspycmd` 11.3.0.10298 IL dump `C:\dgps4-a47\work\tam22\StatusPageBuilder.il`
  (94,254 bytes, 2,993 lines); ILSpy C# decompile
  `C:\dgps4-a47\work\tam22\StatusPageBuilder.ilspy.cs` (47,443 bytes, 1,188 lines; identical
  to `C:\taming\ilspy_all\StatusPageBuilder.cs`); raw stripped baseline
  `C:\taming\baseline_wave3\StatusPageBuilder.cs` (40,743 bytes, 1,103 lines, sha256
  `010598c3aea2447b2de0e5cd83865daa3a875a99600c3d3df36029f5ba12f14b`) for field/method
  signatures and lifted-C# comparison.
- Method RVAs (lifted code size): `Build` 0x25bd8 (3047), `CreateStack` 0x267cc (671),
  `CreateScrollView` 0x26a78 (3649), `AddRow` 0x278c8 (233), `CreateText` 0x279c0 (378),
  `AddVerticalStack` 0x27b48 (193), `NewUiObject` 0x27c18 (497), `.cctor` 0x27e18 (57).
- Member surface preserved exactly (10 constants/statics + 7 methods, same signatures):
  `ScrollbarWidth=8f`, `ScrollbarGap=6f`, `DividerThickness=4f`, `MarkerSize=10f`,
  `MarkerGap=8f`, `MarkerTopOffset=10f`, `EntryTitleGap=6f`, static readonly `ScrollbarColor`,
  `DividerColor`, `MarkerColor`.

#### Recovered logic (IL-confirmed)

- **Build** 0x25bd8: guards `group == null`, `options == null`, `group.transform == null` →
  return null; `labelTemplate = group.transform.Find(options.labelTemplateName)`,
  `valueTemplate = group.transform.Find(options.valueTemplateName)` (transform re-fetched and
  null-checked); if either template is null → `Debug.LogError(string.Concat("[StatusPage] '",
  group.name, "' has no '", options.labelTemplateName, "' / '", options.valueTemplateName,
  "' objects not found."))` and return null (7-element string array confirmed in the lift);
  `foreach (Transform child in group.transform)` → `child.name == options.titleName` calls
  `child.gameObject.SetActive(false)`; `labelTemplate as RectTransform` (null → return null);
  `left = labelRect.anchoredPosition.x - labelRect.pivot.x * labelRect.sizeDelta.x`;
  `top = (1f - labelRect.pivot.y) * labelRect.sizeDelta.y + labelRect.anchoredPosition.y`;
  `options.viewportHeight > 0f ? CreateScrollView(...) : CreateStack(...)`; `if (rows != null)`
  foreach `StatusRow row` → `AddRow(rowParent, row, labelTemplate, valueTemplate, options,
  group.layer)`; return result.
- **CreateStack** 0x267cc: `group == null` → null; `NewUiObject("Rows", group.transform,
  group.layer)` null guards (object + transform as RectTransform); sets `anchorMax`, `anchorMin`,
  `pivot`, `anchoredPosition`, then `o == null` guard; sets `sizeDelta`; `AddVerticalStack(rows,
  o.rowSpacing)` (result unused); `AddComponent<ContentSizeFitter>()` null guard;
  `verticalFit = PreferredSize (2)`; `rowParent = rows.transform`; return rows object.
- **CreateScrollView** 0x26a78: group guard; `NewUiObject("Scroll", ...)` + RectTransform guards;
  root rect stores anchorMax/anchorMin/pivot/anchoredPosition then `o == null` guard; reads
  `o.scrollbarOutsideContent` and `o.viewportHeight`; creates `Viewport` (RectTransform stores,
  `AddComponent<RectMask2D>()`, `AddComponent<Image>()` + color, null guard), `Rows` (stores,
  `AddVerticalStack(rows, o.rowSpacing)`, `AddComponent<ContentSizeFitter>()`,
  `verticalFit = 2`), `Scrollbar` (stores, `AddComponent<Image>()` + color from unresolved
  `[181F44C80]`), `Sliding Area` (anchorMin/anchorMax/offsetMin/offsetMax), `Handle` (sizeDelta/
  anchoredPosition, `AddComponent<Image>()` color `ScrollbarColor`); `Scrollbar` component
  `direction = BottomToTop (2)`, `handleRect = handle`, `targetGraphic = handleImage`,
  `transition = None (0)`; `ScrollRect` component `viewport = viewport`, `m_Content = rows`,
  `m_Horizontal = false` (lifted byte `ldc.i4 256`; raw lifted C# line 883 confirms `false`),
  `m_MovementType = Clamped (2)`, `m_ScrollSensitivity = 30f`, `verticalScrollbar = scrollbar`,
  `verticalScrollbarVisibility = AutoHide (1)`; `rowParent = rows.transform`; return scroll.
- **CreateText** 0x279c0: `template == null` → null; `Object.Instantiate(template.gameObject,
  parent, false)` null guard; `name = objectName`; `SetActive(true)`; `GetComponent<Text>()`
  null guard; `text = content`; `if (fontSize > 0) component.fontSize = fontSize`;
  `AddComponent<LayoutElement>()` null guard; `if (fixedWidth > 0f) { minWidth = fixedWidth;
  preferredWidth = fixedWidth; } flexibleWidth = flexibleWidth; return component`. The lifted
  operand locals (`num`/`num2`/`flexibleWidth2`) map to parameters `fontSize`/`fixedWidth`/
  `flexibleWidth` by position and type.
- **AddVerticalStack** 0x27b48: `go == null` → null; `AddComponent<VerticalLayoutGroup>()` null
  guard; `spacing = spacing`; `childAlignment = UpperLeft`; `childControlWidth = true`;
  `childControlHeight = true`; `childForceExpandWidth = true`; `childForceExpandHeight = false`;
  return group.
- **NewUiObject** 0x27c18: `new GameObject(name, new Type[] { typeof(RectTransform) })`; null
  guards on GameObject and transform; `layer = layer`; `transform.SetParent(parent, false)`;
  return object.
- **AddRow** 0x278c8 prologue only: `NewUiObject("Row", parent, layer)` (layer operand lost →
  pass-through `layer`), reads `row.label` / `row.cellWidths` (popped), `new RectOffset(0, 0,
  top, bottom)`, reads `row.style`, guard `row.style <= StatusRowStyle.Columns (7)` before an
  unresolved 8-way indirect jump table (`ldc.i8 6442450944`).

#### HYPOTHESIS spots (11 HYPOTHESIS-labelled lines in override; listed in header notes and manifest)

1. **`.cctor` colors** 0x27e18: all three `Color` constants were loaded from dropped static
   operands (same unresolved note `[181F44CB0]` repeated). Reconstructed as `ScrollbarColor =
   (1,1,1,0.5)`, `DividerColor = (1,1,1,0.35)` (matches `ActionListPanel.dividerColor = new
   Color(1f,1f,1f,0.35f)`), `MarkerColor = #E0538E` (matches `Hstatus2Manager.FetishTitleColor
   "#E0538E"`).
2. **`CreateScrollView` / `CreateStack` rect geometry**: the lifter replaced every `Vector2`
   operand with one uninitialized local (`ldloc 64` / `default`) and dropped the
   `contentWidth`/`scrollbarInset` loads. Reconstructed as a top-left anchored model:
   `anchorMin = anchorMax = pivot = (0,1)`, `anchoredPosition = (left, top)` on the Scroll root
   (matches `Build`'s left/top extraction); Scroll root size `(contentWidth + (outside ?
   ScrollbarGap + ScrollbarWidth : 0), viewportHeight)`; Viewport `contentWidth × viewportHeight`
   at root top-left; Rows stretch across viewport top (`anchorMin (0,1)`, `anchorMax (1,1)`,
   `pivot (0.5,1)`, zero `sizeDelta`) so `ContentSizeFitter` grows downward; Scrollbar outside
   at `(contentWidth + ScrollbarGap, 0)` or inside top-right with `anchoredPosition.x =
   -scrollbarInset`, size `(ScrollbarWidth, viewportHeight)`; Sliding Area stretches
   `(0,0)-(1,1)` with zero offsets; Handle zero `sizeDelta`/`anchoredPosition` (Scrollbar drives
   anchors in `UpdateVisuals`, matching the two surviving stores on the handle rect).
   `CreateStack` `sizeDelta` reconstructed as `(o.contentWidth, 0f)`.
3. **`CreateScrollView` colors**: Viewport Image color operand lost → `Color.clear` (0,0,0,0);
   Scrollbar track color loaded from unresolved static `[181F44C80]` → `ScrollbarColor` rgb at
   25% alpha `(1,1,1,0.125)`; Handle Image survives as `ScrollbarColor` (two float operands
   carried unresolved Image class offset notes `+2A8`/`+2B0`) → plain `ScrollbarColor`.
4. **`AddRow` eight switch cases**: the indirect jump table was not resolved, so only the
   prologue survived (Row creation, `row.label`/`row.cellWidths` reads, `RectOffset(0,0,top,
   bottom)`, `row.style <= 7` guard). Reconstructed `padding` top = `Mathf.RoundToInt(row.topGap)`
   bottom = 0 and the case bodies from `StatusRow`/`StatusPageOptions` fields, the private
   constants and the row builders in `Hstatus1Manager`/`Hstatus2Manager`:
   - `Inline` / `InlineTop`: `HorizontalLayoutGroup` (padding, spacing 0, MiddleLeft vs
     UpperLeft alignment, childControl W/H, no force-expand) + label (`labelTemplate`,
     `labelColumnWidth`, `labelFontSize`) + value (`valueTemplate`, `contentWidth -
     labelColumnWidth`, `valueFontSize`).
   - `Stacked`: vertical stack + padding; full-width label then value.
   - `Header`: vertical stack + padding; label template at `labelFontSize` bold (`Hstatus2Manager`
     passes label + null value + `topGap 14`).
   - `Body`: vertical stack + padding; text (`row.label ?? row.value`) at `valueFontSize`.
   - `Divider`: `LayoutElement` min/preferred height `DividerThickness`, `flexibleWidth = 1` +
     `Image` with `DividerColor` (`Hstatus2Manager` emits bare `Divider` rows).
   - `Entry`: vertical stack spacing `EntryTitleGap`, left padding `RoundToInt(MarkerSize +
     MarkerGap)`; title (`label`, `labelFontSize`) + description (`value`, `valueFontSize`) when
     non-empty; `ignoreLayout` `Marker` (`MarkerSize` square, `MarkerColor`, anchored top-left
     at `y = -MarkerTopOffset`) (`Hstatus2Manager` Entry rows carry pink title in `label` and
     description in `value`).
   - `Columns`: horizontal layout (padding, spacing 0, MiddleLeft); label cell width
     `row.labelWidth` (fallback `o.labelColumnWidth`); cells for
     `min(cells.Length, cellWidths.Length)` at `row.cellWidths[i]`, `labelFontSize` when
     `cellsAreHeadings` else `valueFontSize`, bold when `cellsAreHeadings`
     (`Hstatus2Manager.Cols` emits labelWidth/cells/cellWidths/cellsAreHeadings/topGap, heading
     rows with empty label and `topGap 1f`, body rows `topGap 0f`; cell widths sum to 590 for
     `contentWidth 600`). Text values null-coalesced to empty string; parent/o null guards added.
5. **`CreateText` mapping/extra guard**: operand locals map to parameter names by position
   (`fontSize`, `fixedWidth`, `flexibleWidth`); kept guard order and added a defensive
   `template.gameObject == null` check before `Instantiate`.

## Changes

- Added round-1 full-file override in two identical copies:
  - `taming/tam22/helpers/agent-47/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/StandingFace.cs`
  - `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/StandingFace.cs`
- Added round-2 full-file override in two identical copies:
  - `taming/tam22/helpers/agent-47/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/HStatus.cs`
  - `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/HStatus.cs`
- Added round-3 full-file override in two identical copies:
  - `taming/tam22/helpers/agent-47/Assets/Scripts/Assembly-CSharp/StatusPageBuilder.cs`
  - `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/StatusPageBuilder.cs`
- Added evidence builder + outputs for each round:
  - `taming/tam22/evidence/agent-47/{build_evidence.py,compile_before.json,compile_after.json,verification.json,manifest.json,compile_run.txt,baseline_StandingFace_errors.txt}` mirrored in `taming/tam22/helpers/agent-47/evidence/`
  - `taming/tam22/evidence/agent-47/HStatus/{build_evidence.py,compile_before.json,compile_after.json,verification.json,manifest.json,compile_run.txt,baseline_HStatus_errors.txt}` mirrored in `taming/tam22/helpers/agent-47/evidence/HStatus/`
  - `taming/tam22/evidence/agent-47/StatusPageBuilder/{build_evidence.py,compile_before.json,compile_after.json,verification.json,manifest.json,compile_run.txt,baseline_StatusPageBuilder_errors.txt}` mirrored in `taming/tam22/helpers/agent-47/evidence/StatusPageBuilder/`
- Regenerated rounds 1-2 evidence (StandingFace and HStatus) on the fresh wave-3 tree
  with the verified compiler path/version (`sdk\10.0.405`, not `11.0.101`), normalized-map
  zero-error+zero-marker counts, raw-scalar reconciliation and corrected StandingFace line
  count (309). Override sources were unchanged (same sha256/bytes).
- Updated `taming/tam22/helpers/agent-47/README.md` and `taming/tam22/helpers/agent-47/helper-report.md`
  (copy of this report) for round 3.
- No other source files, board files, main files, original game binaries/media/IL dumps or
  other agents' work were touched or committed.

## Verification

Harness: `C:\taming\compile_real.py` (rebuilt copy of `taming/tam13/tools/compile_real.py`),
Roslyn `csc.dll` `C:\Program Files\dotnet\sdk\10.0.405\Roslyn\bincore\csc.dll`
(`dotnet csc.dll -version` = `5.9.0-1.26570.119 (13555f31c663b9fca05fc48a172e8be68c334d5c)`),
271 refs (270 Unity 6000.0.85f1 DLLs + `System.Runtime.CompilerServices.Unsafe.dll` sha256
`01748200f2400c742aa689f1f5101bd6298efdfd92c00c18f4fa473847235ba9`). An earlier draft of
this report and evidence metadata mislabelled the csc path as SDK 11.0.101; the evidence
and scripts were regenerated with the verified SDK 10.0.405 path and version above.

### Round 1 — StandingFace.cs

Baseline tree `C:\taming\baseline_wave3` (wave-3 merged baseline, 388 sources); after tree
`C:\dgps4-a47\work\tam22\run_standingface` is a copy of that tree with only
`WRMY/Lobby/StandingFace.cs` replaced. Baseline JSON/log at
`C:\dgps4-a47\work\tam22\baseline.{json,log}`; both compiles invoked with cwd `C:\taming`.
Commands run:
```powershell
python C:\taming\compile_real.py --src C:\taming\baseline_wave3 --log C:\dgps4-a47\work\tam22\baseline.log --json C:\dgps4-a47\work\tam22\baseline.json
python C:\taming\compile_real.py --src C:\dgps4-a47\work\tam22\run_standingface --log C:\dgps4-a47\work\tam22\standingface_after_final.log --json C:\dgps4-a47\work\tam22\standingface_after_final.json
python C:\dgps4-a47\repo\taming\tam22\evidence\agent-47\build_evidence.py `
  --before-json C:\dgps4-a47\work\tam22\baseline.json --after-json C:\dgps4-a47\work\tam22\standingface_after_final.json `
  --before-log C:\dgps4-a47\work\tam22\baseline.log --after-log C:\dgps4-a47\work\tam22\standingface_after_final.log `
  --before-tree C:\taming\baseline_wave3 --after-tree C:\dgps4-a47\work\tam22\run_standingface `
  --override C:\dgps4-a47\repo\taming\tam22\overrides\Assets\Scripts\Assembly-CSharp\WRMY\Lobby\StandingFace.cs `
  --out-dir C:\dgps4-a47\repo\taming\tam22\evidence\agent-47
```

Observed output:
- baseline: `{"rc": 1, "sources": 388, "refs": 271, "errors": 12849, "files_with_errors": 111, "files_zero_error": 277, "files_zero_error_zero_markers": 271}`; markers 23,496; target 100 errors / 163 active markers.
- after: `{"rc": 1, "sources": 388, "refs": 271, "errors": 12749, "files_with_errors": 110, "files_zero_error": 278, "files_zero_error_zero_markers": 272}`; markers 23,333; target 0 errors / 0 active markers / 0 hard markers / 0 compiler log diagnostics.
- per-code delta: `{'CS0019': -4, 'CS0023': -1, 'CS0030': -54, 'CS0037': -21, 'CS0104': -1, 'CS0122': -4, 'CS0266': -9, 'CS1061': -6}`, matching the 100 baseline target errors.
- regressions: error increases `[]`, marker increases `[]`, other zero-status changes `[]`; error decreases `[("WRMY/Lobby/StandingFace.cs", 100, 0)]`, marker decreases `[("WRMY/Lobby/StandingFace.cs", 163, 0)]`.
- conservation checks 22/22 `all_ok=true`; differing files between trees `["WRMY/Lobby/StandingFace.cs"]` (387 other sources byte-identical by recursive SHA-256); parse-error diagnostics 0/0; override active/hard marker scans 0/0; sha256 identical in helper path, canonical override path, and run tree.

### Round 2 — HStatus.cs

Baseline tree `C:\taming\baseline_wave3` (wave-3 merged baseline, 388 sources); after tree
`C:\dgps4-a47\work\tam22\run_hstatus` is a copy with only `WRMY/Lobby/HStatus.cs` replaced by
the candidate. Baseline JSON/log at `C:\dgps4-a47\work\tam22\baseline.{json,log}`; after
compile invoked with cwd `C:\taming` so csc emits absolute paths and per-file keys normalize
cleanly. Commands run:
```powershell
python C:\taming\compile_real.py --src C:\taming\baseline_wave3 --log C:\dgps4-a47\work\tam22\baseline.log --json C:\dgps4-a47\work\tam22\baseline.json
python C:\taming\compile_real.py --src C:\dgps4-a47\work\tam22\run_hstatus --log C:\dgps4-a47\work\tam22\hstatus_after_final.log --json C:\dgps4-a47\work\tam22\hstatus_after_final.json   # cwd C:\taming
python C:\dgps4-a47\repo\taming\tam22\evidence\agent-47\HStatus\build_evidence.py `
  --before-json C:\dgps4-a47\work\tam22\baseline.json --after-json C:\dgps4-a47\work\tam22\hstatus_after_final.json `
  --before-log C:\dgps4-a47\work\tam22\baseline.log --after-log C:\dgps4-a47\work\tam22\hstatus_after_final.log `
  --before-tree C:\taming\baseline_wave3 --after-tree C:\dgps4-a47\work\tam22\run_hstatus `
  --override C:\dgps4-a47\repo\taming\tam22\overrides\Assets\Scripts\Assembly-CSharp\WRMY\Lobby\HStatus.cs `
  --out-dir C:\dgps4-a47\repo\taming\tam22\evidence\agent-47\HStatus
```

Observed output:
- baseline: `{"rc": 1, "sources": 388, "refs": 271, "errors": 12849, "files_with_errors": 111, "files_zero_error": 277, "files_zero_error_zero_markers": 271}`; markers 23,496; target `HStatus.cs` 67 errors / 196 active markers, histogram `CS0019=5, CS0023=3, CS0029=4, CS0030=34, CS0037=1, CS0104=4, CS0122=4, CS0266=6, CS1061=6`.
- after: `{"rc": 1, "sources": 388, "refs": 271, "errors": 12782, "files_with_errors": 110, "files_zero_error": 278, "files_zero_error_zero_markers": 272}`; markers 23,300; target 0 errors / 0 active markers / 0 hard markers / 0 compiler log diagnostics.
- per-code delta: `{'CS0019': -5, 'CS0023': -3, 'CS0029': -4, 'CS0030': -34, 'CS0037': -1, 'CS0104': -4, 'CS0122': -4, 'CS0266': -6, 'CS1061': -6}` (sum -67), exactly matching the baseline target histogram; no `CS0070` changes.
- regressions: error increases `[]`, marker increases `[]`, other zero-status changes `[]`; error decreases `[("WRMY/Lobby/HStatus.cs", 67, 0)]`, marker decreases `[("WRMY/Lobby/HStatus.cs", 196, 0)]`.
- conservation checks 24/24 `all_ok=true`; differing files between trees `["WRMY/Lobby/HStatus.cs"]` (387 other sources byte-identical by recursive SHA-256); parse-error diagnostics 0/0; override active/hard marker scans 0/0; sha256 `355808a899bd78ba5194e42b9e6a7029e7f01b84d24981e7e2a4b5dedb22b384` identical in canonical override, helper copy, and run tree.
- CS0079 preservation: 16 baseline diagnostics / 16 after, identical normalized line sets; `HStatus.Changed` remains at `EroUnlocks.cs` 516/30 and 517/17, and `HStatusPage.cs` 162/27 and 247/27.

### Round 3 — StatusPageBuilder.cs

Baseline tree `C:\taming\baseline_wave3` copied to `C:\dgps4-a47\work\tam22\runs\before` and a
second copy `C:\dgps4-a47\work\tam22\runs\after` with only `StatusPageBuilder.cs` replaced by the
candidate. Baseline marker breakdown of the target source: 100 `//IL_` + 51
`NoteDecompilerIssue` + 17 `Method not found @` = **168 active markers**, 0 hard markers.
Commands run (from `C:\dgps4-a47\work\tam22` for the copies/compiles, from `C:\dgps4-a47` for
the evidence builder):
```powershell
Copy-Item -Recurse C:\taming\baseline_wave3 runs\before
python C:\taming\tools\compile_real.py --src runs\before --log runs\before.log --json runs\before.json
Copy-Item -Recurse C:\taming\baseline_wave3 runs\after
Copy-Item cand\StatusPageBuilder.cs runs\after\StatusPageBuilder.cs -Force
python C:\taming\tools\compile_real.py --src runs\after --log runs\after.log --json runs\after.json
python repo\taming\tam22\evidence\agent-47\StatusPageBuilder\build_evidence.py `
  --before-json C:\dgps4-a47\work\tam22\runs\before.json --after-json C:\dgps4-a47\work\tam22\runs\after.json `
  --before-log C:\dgps4-a47\work\tam22\runs\before.log --after-log C:\dgps4-a47\work\tam22\runs\after.log `
  --before-tree C:\dgps4-a47\work\tam22\runs\before --after-tree C:\dgps4-a47\work\tam22\runs\after `
  --override C:\dgps4-a47\work\tam22\cand\StatusPageBuilder.cs `
  --out-dir C:\dgps4-a47\repo\taming\tam22\evidence\agent-47\StatusPageBuilder
```

Observed output:
- baseline: `{"rc": 1, "sources": 388, "refs": 271, "errors": 12849, "files_with_errors": 111, "files_zero_error": 277, "files_zero_error_zero_markers": 271}` (normalized strict count; raw harness scalar 275); markers 23,496; target `StatusPageBuilder.cs` **89 errors / 168 active markers**, histogram `CS0019=6, CS0030=67, CS0037=5, CS0177=4, CS0266=1, CS1061=4, CS1510=1, CS8172=1`, plus 4 `CS8500` warnings mentioning the target.
- after: `{"rc": 1, "sources": 388, "refs": 271, "errors": 12760, "files_with_errors": 110, "files_zero_error": 278, "files_zero_error_zero_markers": 272}` (raw harness scalar 276); markers 23,328; target **0 errors / 0 active markers / 0 hard markers / 0 compiler log diagnostics / 0 warnings**.
- per-code delta: `{'CS0019': -6, 'CS0030': -67, 'CS0037': -5, 'CS0177': -4, 'CS0266': -1, 'CS1061': -4, 'CS1510': -1, 'CS8172': -1}` (sum -89), exactly matching the baseline target histogram.
- regressions: error increases `[]`, marker increases `[]`, other zero-status changes `[]`; error decreases `[("StatusPageBuilder.cs", 89, 0)]`, marker decreases `[("StatusPageBuilder.cs", 168, 0)]`.
- conservation checks **24/24** `all_ok=true`; differing files between trees `["StatusPageBuilder.cs"]` (387 other sources byte-identical by recursive SHA-256); parse-error diagnostics 0/0; override active/hard marker scans 0/0; sha256 `9b5ecd90692171c54d41a8f5a8e0b097c479b8c06216254e9002a9a44b398483` identical in canonical override, helper copy, and run tree; 11 HYPOTHESIS-labelled lines in the source; evidence mirror 7 files byte-identical.

### Count note — zero-error+zero-marker files

`compile_real.py` computes `files_zero_error_zero_markers` by matching `per_file_errors`
keys against tree-relative `per_file_markers` keys. In the owner-ledger run, the
`per_file_errors` keys carried a `baseline_w3\` prefix, so the match failed for baseline
error files and the scalar counted every zero-marker file, including 4 baseline error files
with zero markers: owner-ledger scalar **275 baseline → 276 after one clean override**
(271 + 4 → 272 + 4). The fresh compiles in this evidence have clean tree-relative error
keys (absolute csc paths normalized by `compile_real.py`), so both the raw scalar and the
normalized-map strict zero-error+0-marker count read **271 baseline → 272** for any
single override. The committed evidence records both values
(`zero_error_zero_marker_reconciliation` in `verification.json`/`manifest.json`, plus
`raw_harness_files_zero_error_zero_markers` in `compile_before/after.json`); errors,
files_with_errors, files_zero_error and active-marker totals are identical under both
conventions.

## Handoff / Next steps

- Owner agent-57: `StandingFace.cs` was already integrated at `eca5ef5f`. For round 2,
  integrate `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/WRMY/Lobby/HStatus.cs`
  over `WRMY/Lobby/HStatus.cs`; expected 67→0 errors and 196→0 active markers, 0 regressions,
  with `HStatus.Changed` CS0079 diagnostics preserved for `EroUnlocks.cs` and `HStatusPage.cs`.
- For round 3, copy `taming/tam22/overrides/Assets/Scripts/Assembly-CSharp/StatusPageBuilder.cs`
  over the merged tree's `StatusPageBuilder.cs` (root of `Assembly-CSharp`, not under
  `WRMY/Lobby/`); expected 89→0 errors and 168→0 active markers, 0 regressions, and the 4
  baseline `CS8500` warnings mentioning the file also clear. Reproduce with
  `taming/tam22/evidence/agent-47/StatusPageBuilder/` (`verification.json` 24/24 checks,
  `compile_before.json`, `compile_after.json`, `manifest.json`).
- If a future higher-fidelity IL source (native decompile or full IL2CPP metadata) becomes
  available, re-check these HYPOTHESIS areas first:
  - HStatus: `Level` `@1804EC260` gate, `OnNewDay` `{0}/{1}` format arguments, `Touch`
    long-widening saturation, `Changed` explicit accessors vs field-like event,
    `OnActionContact` pairKey lookup precedence.
  - StatusPageBuilder: `.cctor` color values, all RectTransform geometry/colors in
    `CreateScrollView` (lost `Vector2`/`Color` operands and `[181F44C80]`), `CreateStack`
    `sizeDelta`, and the entire eight-case `AddRow` switch body (unresolved jump table).
- Round 3 (`StatusPageBuilder.cs`) is the latest deliverable in this branch update; the
  three overrides above are the only files delivered by agent-47.
