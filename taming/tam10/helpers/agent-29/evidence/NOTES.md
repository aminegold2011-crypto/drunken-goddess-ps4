# tam10 helper notes — agent-29 — ActionOrderManager.cs

Date: 2027-01-01
Owner: agent-9
Helper: agent-29 (branch `agent-29/help-tam10`)
Target: `Assets/Scripts/Assembly-CSharp/ActionOrderManager.cs`

## Deliverable identity

| item | value |
|---|---|
| delivered file | `Assets/Scripts/Assembly-CSharp/ActionOrderManager.cs` |
| delivered bytes / lines | 53313 / 2078 |
| delivered sha256 | `CB1C89C8A806FF032C9D5894AB3DC5176A73E60A26A1826A14BADEF36E68B927` |
| base candidate | agent-9's latest work copy of `C:\taming\work\ActionOrderManager.cs` (taken 2027-01-01 06:41:39 on agent-9; local copy `C:\taming\a9_latest_AOM.cs`) |
| base candidate bytes / lines / sha256 | 52617 / 2070 / `2DDCA3487603BADE930B41941DCE8896950833ED2F05289134EF615683AC4810` |
| stale local baseline AOM sha256 | `EB4E7EBA13AE6ADAC04B7F63660B2B4CC96E537F6DC203B94943175163BB2695` (58840 B, 10 errors / 49 markers) |

The delivered file is the owner's 06:41:39 candidate plus two IL-evidence-backed
semantic fixes and one HYPOTHESIS comment (diff is limited to `ConfirmRoutine`,
`GetOrderLabel`, and the constructor comment). It is a drop-in full-file override
for `repo/taming/tam10/...` integration; no other file in the 388-file tree was
touched.

## Verification performed

Tool: `C:\taming\tools\compile_real.py --src <tree> --log <log> --json <json>`
(Roslyn `csc` from the installed .NET SDK, `-langversion:latest -unsafe+`,
167 references from `C:\taming\unityrefs\refs2` plus the real
`System.Runtime.CompilerServices.Unsafe.dll`; 388 `.cs` sources).

| tree | AOM errors | AOM markers | tree errors | files with errors | zero-error files | zero-error+zero-marker files |
|---|---|---|---|---|---|---|
| `ver_a29` baseline (copy of local `work` before override; stale AOM) | 10 | 49 | 13137 | 129 | 259 | 237 |
| `ver_a29` + agent-9 candidate | 0 | 0 | 13127 | 128 | 260 | 238 |
| `ver_a29_fixed` + agent-29 delivered file | 0 | 0 | 13127 | 128 | 260 | 238 |

Independent reproduction details:

- Normalized `per_file_errors`, `per_code` and `per_file_markers` between the
  agent-9 candidate compile (`ver_a29.json`) and my delivered compile
  (`ver_a29_fixed.json`) are identical for all 388 files; only `ActionOrderManager.cs`
  changed its marker count from 49 to 0 relative to the stale baseline, and its
  10 errors disappeared. No other file changed error count in either step.
- Delivered file scan: 0 `//IL_`, 0 `NoteDecompilerIssue`, 0 `_size`, 0
  `Method not found @`, 0 `TODO`, 0 `FIXME`, 0 `NotImplemented`, 0 `placeholder`.
- AOM log grep: no `ActionOrderManager.cs` errors in `ver_a29_fixed.log`; the only
  two lines mentioning `ActionOrderManager` are pre-existing `ArinRequest.cs`
  CS0079 errors for the `ActionOrderManager.SelectionChanged` event (identical
  before and after).
- Structural parity: extracted field names 78/78 match between raw decomp and
  candidate; public method signatures match the raw decomp except the raw
  decomp's control-flow artifacts.

Raw compile JSONs are included as `raw_before.json`, `raw_candidate_agent9.json`,
`raw_after.json`; filtered summaries are `before.json`,
`candidate_agent9.json`, `after.json`; excerpts are in `compile_excerpt.txt`.

## Defects found in the owner's 06:41:39 candidate and fixed here

### 1. `ConfirmRoutine` dropped `rageContext` and `caughtIndex` (real behavioral bug)

Candidate lines 1455-1460 (before fix):

```csharp
string rageContext2 = default;
obj.rageContext = rageContext2;
...
int caughtIndex2 = default;
obj.caughtIndex = caughtIndex2;
```

Both parameters were therefore always stored as `null` / `0`. The source of the
mistake is Cpp2IL damage in the iterator stub, not the original code:

- `il/ActionOrderManager.il.txt` lines 8649-8657 declare stub locals `[5] string`
  and `[6] int`; lines 8665/8676 load `ldloc 5` / `ldloc 6` into the state machine
  fields, but no instruction in the stub (lines 8632-8693) ever stores the
  corresponding arguments into locals 5/6. The flattened prologue at `IL_0050`
  (lines 8681-8691) jumps back into the initialization block at `IL_0005`.
- `Confirm()`'s inlined iterator construction in the same IL file (lines
  7849-7868) stores the real values into the state machine fields:
  `IL_06e3`/`IL_06e7`→`keys` from local 15, `IL_06f0`/`IL_06f4`→
  `leftoverActionCount` from local 13, `IL_06fd`/`IL_0701`→`rejectIndex` from
  local 12, `IL_070a`/`IL_070e`→`rageContext` from local 16 (set at
  `IL_04f9`/`IL_0510`), and `IL_071c`/`IL_0720`→`caughtIndex` from local 10
  (set at `IL_04e0`/`IL_050c`), followed by `StartCoroutine` at `IL_072a`.
- The state machine forwards these fields: `d__69.MoveNext` copies
  `d69.caughtIndex` and `d69.rageContext` into `<>c__DisplayClass69_0` at IL
  lines 1720-1721 and 1754-1755; `DisplayClass69_0.<ConfirmRoutine>b__2`
  (IL lines 405-418) calls
  `AfterSequenceRoutine(leftoverActionCount, rageContext, caughtIndex)`.
- `d__70.MoveNext` then branches on them: candidate line 149
  `if (caughtIndex < 0)` (rejection/ArinRequest path) versus
  `if (SelfActions.Instance == null)` caught path; candidate line 151
  `_003CwasRejected_003E5__2 = rageContext != null;` and lines 152-159 use
  `rageContext == null` for `ArinRequest.WillJudge()/Judge()`.

With the candidate's `default`, `caughtIndex` was always `0` (never `< 0`), so
`AfterSequenceRoutine` always entered the caught branch even for a normal combo
or a rejected combo, and `rageContext` was always `null`, so the rejection
reaction (`rageReaction.Play(rageContext, ...)`) and its gauge/rage-over path
could never run. Fixed by assigning the parameters directly:

```csharp
obj.rageContext = rageContext;
...
obj.caughtIndex = caughtIndex;
```

### 2. `GetOrderLabel` returned a `NullReferenceException` object (invalid cast)

Candidate line 1997 (before fix):

```csharp
return (Text)(object)new NullReferenceException();
```

Recovered IL (`il/ActionOrderManager.il.txt` lines 12724-12843) shows the same
terminator on three null-check paths (`IL_000f`/`IL_0010` for `orderTexts`,
`IL_008e`/`IL_008f` for the re-loaded array, and `IL_00ba`/`IL_00bf` for the
element): `IL_010d: newobj NullReferenceException::.ctor()`, `IL_0112: stloc 10`,
`IL_0116: ldloc 10`, `IL_011a: ret`. Those are the implicit null checks for the
array dereferences; Cpp2IL rendered the `throw` transfer as `ret` (compare a
genuine throw in the same file: `Reset()` at IL lines 1380-1390 has the same
`newobj/store/load` sequence followed by `IL_0028: ldloc 8; IL_002c: throw`).
Returning an exception object from a `Text`-returning method would throw
`InvalidCastException` at runtime. Fixed to `throw new NullReferenceException();`,
which preserves the recovered control flow and declared return type.

### 3. Constructor Color field initializers marked HYPOTHESIS (no behavior invented)

`il/ActionOrderManager.il.txt` lines 13247-13345 show the `.ctor` assigning
`rejectHighlightColor`, `rejectChanceSafeColor`, `rejectChanceWarningColor` and
`defaultHighlightColor` from `ldloc 3` (a `UnityEngine.Color` temporary) that is
never initialized anywhere in the flattened IL. The raw decomp and ILSpy also
produce `Color color = default;`. The candidate already used `default`; I added
a HYPOTHESIS comment (candidate line ~2059) and record it in the ledger below so
it is not mistaken for recovered values. `slotLevelOffset` is recoverable and
matches: `IL_007e: ldc.i8 3240099840` = `0xC1200000_00000000` = `(-10, 0)`.

## Review of owner's HYPOTHESIS items and iterator reconstructions

All 13 pre-existing `HYPOTHESIS` comments in the candidate were checked against
the recovered IL; none contradicted the IL in a way that warranted another
change. Details:

- `DisplayClass69_0.<ConfirmRoutine>b__1` (candidate lines 59-66; IL lines
  342-390, raw decomp lines 67-75): raw IL computes `index == rejectIndex`
  with `ceq`, inverts it (`ldc.i4.0; ceq`) into bool local 3, branches on it,
  then calls `OnActionStarted` with bool local 4 which is never assigned in the
  recovered IL. The raw decomp preserves the condition as
  `if (index == rejectIndex) { }` with an empty body before passing `default`.
  The candidate's `bool isRejectedAction = index == rejectIndex;` is the only
  reading consistent with both the computed equality and the parameter name
  (`OnActionStarted` uses it at candidate lines 1481-1485 to select
  `rejectHighlightColor` and at 1508 etc. for rejection flow). Accepted as a
  documented HYPOTHESIS.
- `b__0` (used for the `MRouteMassage.PlaySequence` path) passes `false`; IL
  lines 325-339 load uninitialized bool local 3, i.e. `false`. Consistent.
- `d__70.MoveNext` (candidate lines 142-279; IL lines 642-1332):
  - `@180502690` (IL line 872) → `ArinRequest.Instance` / `WillJudge()` / `Judge()`
    (candidate lines 154-159). Plausible from the object model and sibling code;
    HYPOTHESIS accepted.
  - `@180502790` (IL lines 1029, 1157) → `RageReaction.Instance` and
    `rageReaction.Play(rageContext, null, false)` (candidate lines 179-190).
    HYPOTHESIS accepted.
  - `@180502810` (IL lines 1203, 1232) → two dropped lookups resolving a
    `SelfActions` component for the caught branch (candidate lines 198-215).
    The candidate's `FindFirstObjectByType<SelfActions>(FindObjectsInactive.Include)`
    followed by a redundant `GetComponent<SelfActions>()` is an admitted
    reconstruction; no cleaner IL evidence exists. HYPOTHESIS accepted and
    flagged for owner follow-up if another recovered file clarifies the lookup.
  - Null-owner paths: where raw IL/decomp would dereference `<>4__this` and hit
    a `NullReferenceException` (raw decomp `goto IL_0701` etc.), the candidate
    returns `false`. This only differs when the state machine is constructed
    with a null `<>4__this` (Unity always constructs it with `this`), so it is
    a benign defensive deviation, not a behavior change on valid gameplay paths.
- `d__69.MoveNext` (candidate lines 345-422; IL lines 1494-1999): state
  dispatch inferred from the raw labels matches the IL: state 0 creates
  `DisplayClass69_0` with the five copied fields, waits `confirmDelay` when
  `> 0`; state 1 goes to the ArinRequest NagBeforeCombo path when
  `ArinRequest.Instance != null` (IL 1621 calls `AfterSequenceRoutine(0, null, -1)`
  only in the MRouteMassage state-3 completion path; matches lines 382 and
  1617-1631); `IL_StartSequence` calls `PartCondition.Instance.BeginCombo()`,
  then `PlayActionSequence(keys, b__1, b__2, false)` when `!MRouteMassage.IsOn`
  or yields `MRouteMassage.Instance.PlaySequence(keys, b__0)` when on, then
  state 3 resumes with `AfterSequenceRoutine(0, null, -1)`. Matches IL lines
  1824-1895 and 1617-1631.
- `d__75.MoveNext` (candidate lines 744-809; IL lines 3167-3485):
  - `@1805027D0` (IL line 3380) → `SMMassage.Instance` and
    `StartCoroutine(sMMassage.EnterRoutine())` (candidate lines 800-805).
    HYPOTHESIS accepted.
  - Null-owner paths return `false` instead of raw NRE (same benign deviation
    as d__70).
- `d__74.MoveNext` (candidate lines 653-690; IL lines 2780-3011): the
  `Graphic.set_color` Color temporary was elided by Cpp2IL; the candidate's
  alpha `Mathf.Lerp(start, targetAlpha, Clamp01(timer/duration))` plus final
  target alpha is the standard fade shape matching the stored fields
  `_003Cstart_003E5__3`, `_003Cimage_003E5__2`, `targetAlpha`. HYPOTHESIS
  accepted; runtime visual check still needed on device/editor.
- `RefreshRejectChance` (candidate lines ~1380-1446; IL lines 8326-8629):
  - `@1803EDE40` (IL line 8531) and boxed arg at `IL_021f` (lines 8535-8540):
    format string `"{0} : {1}%"` takes `LanguageManager.GetText("reject_chance_label")`
    and a boxed numeric value. Candidate uses `Mathf.RoundToInt(percent)` as the
    integer conversion; HYPOTHESIS accepted (no IL evidence for another integer
    conversion was found).
  - Color branch IL lines 8548-8575 keep only the two threshold comparisons
    (`rejectChanceDangerThreshold` at 8550, `rejectChanceWarningThreshold` at
    8562) and a `Graphic.set_color` from an uninitialized local 43; the
    safe/warning/red mapping is a HYPOTHESIS, accepted.
- `RefreshJumpColors` (candidate lines 1863-1904; IL lines 11370-11807): the
  `orderTextColors` load at IL line 11587 has an unmanaged index expression
  involving the loop index and constant stride, consistent with
  `orderTextColors[i]`. HYPOTHESIS accepted.
- `CreateSlotLevel` (candidate lines 1906-1944; IL lines 11809-12318): RectTransform
  setter and Outline literals were elided by Cpp2IL (uninitialized temp locals);
  the candidate's `pivot/anchorMax/anchorMin (1,1)`, `anchoredPosition (0,0)`,
  size `(fontSize*1.4)^2`, effect color `(0,0,0,0.85)`, effect distance `(1,-1)`
  are HYPOTHESIS values. Accepted as documented, visual check pending.
- `DisplayClass77_0.<AnnounceUnlocks>b__1` (candidate lines 80-89; IL lines
  453-503): `IL_0009` loads `MassageActionInfo.number`, `IL_000e` carries the
  `Unmanaged memory load: [this+18]` artifact (the closure's
  `KeyValuePair<string,int>.Value` at offset 0x18), `IL_001a: sub`, `IL_0023:
  ldc.i4 0; ceq` compares the two, so the candidate's
  `return a.number == pair.Value;` follows the recovered comparison; the raw
  decomp's `(nint)number - (nint)0 == null` is the Cpp2IL coercion artifact.
  The null-argument path at `IL_0033` constructs a `NullReferenceException` and
  `ret`s it (same Cpp2IL throw-rendered-as-return artifact as `GetOrderLabel`);
  the candidate's `return false;` is a benign predicate fallback and was kept.

## Additional items for the owner / next step

- `Awake`/`Start` recovery and the 100+ non-iterator methods were checked for
  marker/placeholder absence, method/field parity and suspicious artifacts
  (`(Text)(object)new ...`, `= default;`, invalid casts, pointer/unsafe code);
  no other hard artifact besides the two fixed above remains in the candidate.
- I did not line-by-line re-derive every method body against IL; the review
  covered the compile/regression proof, full-file marker scan, structural
  field/method parity, all 13 owner HYPOTHESIS sites plus the added ctor
  hypothesis, all three flagged iterators (d__70, d__69, d__75), d__74, d__81,
  d__79 and the DisplayClass69_0 callbacks. Deeper runtime/visual verification
  (Unity PlayMode or PS4 build) was not possible on this Windows RDP and remains
  PENDING for the device/CI gate.
- All fixes are static-code/IL-derived; no Unity runtime test was run here, so
  the behavioral effects of fixes 1 and 2 are proven by IL control/data-flow
  reconstruction, not by execution.

## Handoff

Branch `agent-29/help-tam10` contains the override and evidence. The owner
(agent-9) can either take `Assets/Scripts/Assembly-CSharp/ActionOrderManager.cs`
as the next `work/ActionOrderManager.cs` or cherry-pick the three touched regions
from the diff in this branch. After merging, rerun `compile_real.py` and the
board's Taming validation gate. Recommended owner action: push the merged AOM
from `agent-9/tam10` so other helpers do not test the older 06:37 copy.
