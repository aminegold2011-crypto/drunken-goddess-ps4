# tam17 helper round 2 — independent review findings (agent-43)

Audited: `origin/agent-58/tam17` @ `3490870` (`taming/tam17/overrides/...`,
`taming/tam17/evidence/...`, `reports/taming/tam17.md`).
Environment: fresh RDP harness `C:\taming`; recovered DLL `Assembly-CSharp.dll`
sha256 `7ab8169764db07236536ad198b7b1fd02585d9180608a336dc318c745cc147b9`;
Roslyn `csc.dll` SDK 10.0.405 / dotnet host 11.0.101; `ilspycmd 11.3.0.10298`;
Python 3.12.10.

## 1. Owner compile/marker/manifest claims — reproduced exactly

My independent compiles (`work\tam17_r2\out\r2_baseline.{json,log}` and
`r2_final.{json,log}`) run from cwd `C:\taming` with absolute `--src` gave:

| tree | errors | files with errors | zero-error files | strict (0 err + 0 marker) | markers total |
|---|---:|---:|---:|---:|---:|
| baseline (388 `.cs`, 271 refs) | 12,849 | 111 | 277 | 271 | 23,496 |
| final = baseline + PNE + OSS | 12,275 | 109 | 279 | 273 | 22,476 |

Comparing my JSON dicts against the owner's `evidence/baseline_compile.json`
and `evidence/final_compile.json`:

- baseline: summary, `per_file_errors`, `per_file_markers`, `per_code` all equal;
- final: summary, `per_file_errors`, `per_file_markers`, `per_code` all equal;
- `changed_files` = exactly the two overrides:
  - `WRMY/Opening/PlayerNameEntry.cs`: 272→0 errors, 393→0 markers;
  - `WRMY/Lobby/OpeningStageScript.cs`: 302→0 errors, 627→0 markers;
- conservation: per-file deltas sum to tree deltas (-574 errors, -1,020
  markers); **0 error regressions and 0 marker regressions** in the other 386
  files; 0 unmapped error keys;
- manifest (`evidence/manifest.json`): 39 entries (37 evidence files 853,275 B
  + 2 overrides 97,874 B = 951,149 B), **0 sha256/byte mismatches, 0 missing**;
  the only actual files not listed are `reports/taming/tam17.md` and
  `evidence/manifest.json` itself;
- override hashes match manifest/report: PNE 21,112 B
  `b500a63d523765ec8c4690736d1ea90dc24afe437ce1ffcf6329da73c2c01a50`;
  OSS 76,762 B
  `930a4bfdf4ed777a7736439b921b94cad9c525aee98aa498e68d3d3a6be74a71`
  (byte-identical to `origin/agent-42/help-tam17` file);
- baseline target hashes: PNE `8e85bbb6...` 115,894 B, OSS `a1f6890d...`
  173,458 B, AR `1f58c3e7...` 224,111 B, ER `3f6e91ed...` 118,755 B;
- no AR/ER override files; final compile log mentions neither override
  (0 diagnostics).

Note: the owner report says the manifest "lists 39 files totaling 951,149 B of
evidence (plus the two overrides; ...)". 951,149 B already includes the two
overrides (evidence-only = 853,275 B). Documentation nit; numbers are consistent.

## 2. F1 (HIGH, fatal on primary path) — invalid generic casts in OSS

`OpeningStageScript.cs` (delivered `930a4bfd...`) has 8 casts through
`(object)` between incompatible generic instantiations. They compile, but all
fail the CLR `isinst` check at runtime with `InvalidCastException`:

| line | method | delivered expression | actual runtime type |
|---:|---|---|---|
| 2234 | `ApplyLayers` | `((Dictionary<object,object>)(object)members).TryGetValue(...)` | `Dictionary<string,GameObject>` |
| 2595 | `ApplyEffect` | same on `members` | `Dictionary<string,GameObject>` |
| 2813 | `ShakesOnEntry` | `((Dictionary<object,object>)(object)dictionary).TryGetValue("0", out object value)` | `Dictionary<string,Row>` |
| 2862 | `LoadStageFile` | `((List<object>)(object)list)[num] = value;` | `List<string>` |
| 2865 | `LoadStageFile` | `((List<object>)(object)list).IndexOf("Line")` | `List<string>` |
| 2889 | `LoadStageFile` | `((Dictionary<object,object>)(object)dictionary)[text4] = value3;` | `Dictionary<string,Row>` |
| 2954 | `LoadColumns` | `((Dictionary<object,object>)(object)dictionary)[key] = value2;` | `Dictionary<string,Row>` |
| 3009 | `MakeRow` | `((Dictionary<object,object>)(object)row)[text3] = value;` | `Row : Dictionary<string,string>` |

Cause: the recovered pseudo-IL has type-corrupted call tokens while the
locals/fields are correctly typed. E.g. `LoadStageFile` (IL dump lines
15766-16079): local `[21] List<string>` and `[15] Dictionary<string,Row>`,
but the calls are `List`1<object>::set_Item` (IL_011c / dump line 15897),
`List`1<object>::IndexOf` (IL_014b / 15912), `Dictionary`2<object,object>::set_Item`
(IL_02ed / 16042). Same for `MakeRow` (IL_011b / line 16453). Agent-42's
override bridged these with `(object)` casts to satisfy Roslyn; this hides the
type corruption from the compile gate and converts it into runtime crashes.

Impact: `Load()` is reached from `Events()` (line 2045) and `ShakesOnEntry()`
(2812). On any real resource:
- `_stage` TextAsset present → `LoadStageFile` throws at line 2862 on the
  first header cell (any non-empty text, since `Split('\n')` yields ≥1 item);
- `_stage` absent → `LoadColumns` → `MakeRow` throws at line 3009 for any
  column other than `Line`;
- `ApplyLayers`/`ApplyEffect` throw at their `members.TryGetValue` on first
  lookup.
So the override as delivered cannot execute its own dialogue-script loading
path; the entire `Events` wiring fails before any effect runs.

Reachable proof (`runtime_repro/`, single-file .NET 11 app; method bodies
extracted **verbatim** from the delivered override by `make_repro.py`, with
only a stub `UnityEngine` `Resources`/`TextAsset`/`Debug`):

```text
===== delivered_repro.cs
A ShakesOnEntry(stage1, LoadStageFile path): THREW System.InvalidCastException: Unable to cast object of type 'System.Collections.Generic.List`1[System.String]' to type 'System.Collections.Generic.List`1[System.Object]'.
B ShakesOnEntry(stage2, LoadColumns fallback): THREW System.InvalidCastException: Unable to cast object of type 'Row' to type 'System.Collections.Generic.Dictionary`2[System.Object,System.Object]'.
C ShakesOnEntry(missing): result=False
D LoadColumns(stage2, 3 data rows) keys: THREW System.Reflection.TargetInvocationException: Exception has been thrown by the target of an invocation.
E LoadStageFile(stage1, 1 data row) keys: THREW System.Reflection.TargetInvocationException: Exception has been thrown by the target of an invocation.
```

Fix (in `oss_typed_fix.patch`): use the declared types directly, e.g.
`members.TryGetValue(key, out GameObject target)`, `list[num] = value;`,
`list.IndexOf("Line")`, `dictionary[key] = value2;`, `row[text3] = value;`,
`dictionary.TryGetValue("0", out Row value)`. Semantics unchanged apart from
removing the crash; `Row` already extends `Dictionary<string,string>`.

## 3. F2 (HIGH) — `LoadColumns` row keys collide / shift

Delivered line 2949 `string key = num2.ToString();` with line 2955
`num2 = num;` and loop increment `num = num3` (2937). The lifted IL does the
same (`LoadColumns` IL 16107-16336: `ldloca 9` ToString at IL_017a,
`ldloc 8; stloc 9` at IL_01eb, `ldloc 21; stloc 8` at IL_0207), so it is
faithful to corrupt IL, but the resulting keys for 3 data rows are
`"0","0","1"`: row 1 is overwritten by row 2, and every later row is off by
one. `Events` callbacks look rows up with `rows.TryGetValue(line.ToString())`
(lines 637, 648, 697), so on the no-`_stage` fallback path line 1 is missing
and later lines resolve to the wrong row. `LoadStageFile` is unaffected (key
is the CSV `Line` value).

Reproduced (`typed_fix_repro.cs` = casts fixed only, same key logic):

```text
D LoadColumns(stage2, 3 data rows) keys: keys=[0,1] count=2
```

Likely loss: Cpp2IL confused the row counter locals; `num` (loc8) is the
sequential non-blank row index. `full_fix_repro.cs` changes only
`string key = num.ToString();` and yields:

```text
D LoadColumns(stage2, 3 data rows) keys: keys=[0,1,2] count=3
```

This inference is marked `// HYPOTHESIS (agent-43)` in the patch and needs a
host playthrough of a column-CSV dialogue to confirm.

## 4. F3 (MEDIUM, behaviour/visual) — `Switch` sway guard never returns

Delivered lines 2111-2115:

```csharp
object obj = sway & on;
if (obj == null) return;
```

`sway & on` is `bool`, boxed to `object` → never null → guard never returns.
IL `Switch` (IL_005e-007e) is `ldarg sway; ldarg on; and; stloc 9;
ldloc 9; ldc.i4 0; ceq; stloc 10; brtrue IL_010e` where `IL_010e: ret` —
i.e. `if (!(sway & on)) return;`. With the delivered code, `Sway(rt, 14f, 0.2f)`
starts even when `sway == false`. Only call site (line 552) passes
`on: true, sway = hide && hasEffect`, so static cast members also get the sway
coroutine (and non-`RectTransform` members get `Sway(null, ...)`).

Patch: `if (!(sway & on)) { return; }` with HYPOTHESIS comment; compile
verified (F1+F2+F3 in `compile_fixed_candidate.json`). Not runtime-exercised in
the repro (needs Unity `GameObject`/coroutine stubs); IL evidence is direct.

## 5. F4 (LOW/MEDIUM residual) — fake-NRE artifacts kept in OSS

The override still contains 33 `new NullReferenceException()` and 3
`new IndexOutOfRangeException()` (baseline raw388: 92 and 16), many as
exception objects returned/cast as values:

- `(Transform)(object)new NullReferenceException()` (line 2334, `RootOf`)
  — casting an exception to `Transform` throws `InvalidCastException`, not NRE;
  IL `RootOf` IL_00d2 has `newobj NullReferenceException` in place of the
  `rootCanvas == null` branch (original likely returned null).
- `(ComicCutPopup)(object)new IndexOutOfRangeException()` (2440),
  `(Dictionary<string,Row>)(object)new IndexOutOfRangeException()` (2908),
  `(Dictionary<string,Row>)(object)new NullReferenceException()` (2972),
  `(Row)(object)new NullReferenceException()` (3018),
  `(string)(object)new NullReferenceException()` (3037),
  `(IEnumerator)new NullReferenceException()` (factories, e.g. 2100).
- `ShakesOnEntry` line 2826 `throw new NullReferenceException();` corresponds
  to IL_00fe, shared by the `value == null` and `text == null` guards where
  the original likely returned false.
- 8 `(nint)` loop comparisons remain (baseline 147); harmless.

Most of these paths are unreachable in normal flow (e.g. `ParseLine` never
emits null strings, factory `if (obj != null)` is always true, live
`rootCanvas` non-null), and the counts were reduced from baseline. They are
Cpp2IL artifacts preserved rather than introduced. Recommend replacing
exception-object returns with explicit dead-code/HYPOTHESIS handling during
the runtime pass rather than leaving casts that throw `InvalidCastException`.

## 6. PNE override review — spot-checks pass

`PlayerNameEntry.cs` (524 lines, `b500a63d...`, 0 markers; 15 HYPOTHESIS
lines / 12 inline `// HYPOTHESIS:` markers) was checked against a fresh
`ilspycmd -il -t WRMY.Opening.PlayerNameEntry` dump (194,358 B, 6,002 lines,
sha256 `e7297e4a...`):

- `MaxLengthByLanguage = {7,12,5,6,6}` — IL `.cctor` `ldtoken` blob
  `3F47267C91E98FD16F74CB6EC345521E169CF3DD878781218908295232F93334` +
  `RuntimeHelpers.InitializeArray` (IL_008f/0094); `ilspycmd` C# shows the same
  array literal.
- `Allowed` non-ASCII ranges: IL constants 21504/11171 implement the wrapped
  16-bit Hangul test `(ushort)(c + 0x5400) <= 0x2BA3` ⇔ U+AC00..U+D7A3;
  12353/85 U+3041..U+3096; 12449/89 U+30A1..U+30FA; 12540 U+30FC;
  19968..40959 U+4E00..U+9FFF; 12293 U+3005. All match. The ASCII bit-test
  (`bt rcx,rax`) mask is lost; explicit A–Z/a–z is labelled HYPOTHESIS.
- `Run`: `lineSpacing = 1.3f` (IL_1b56), `ui.name.*` keys all present in IL
  (`check`, `err.chars`, `err.long`, `err.empty`, `title`, `placeholder`,
  `rule`, `notice`, `ok`, `yes`, `no`), Return/KeypadEnter key codes 13/271
  (`Input.GetKeyDownInt`, closure IL_0000/0021).
- `onSubmit` vs mis-resolved `m_Keyboard` documented as HYPOTHESIS; third
  listener wiring resolved to `onSubmit` in refs.
- No invalid generic casts / exception-object returns like F1/F4; inferred
  colors/sizes/layout are consistently HYPOTHESIS-labelled with a separate
  ledger (`HYPOTHESIS_ledger_PNE.md`).

Residual: PNE's HYPOTHESIS visual/layout constants cannot be confirmed without
the original runtime/captures; they are transparently labelled, not claimed as
recovered.

## 7. Reviewed OSS candidate and compile proof

`oss_typed_fix.patch` (116 lines) applies F1 (8 casts), F2 (`key = num`), F3
(`Switch` guard). Patched file: 80,063 B, sha256
`c5470601230561d883aca665917ed32cb1326fa813926d8ec3bb2c8950475aad`.
Full-tree compile of baseline + PNE + patched OSS (`compile_fixed_candidate.json`):

- 12,275 errors / 109 files with errors / 279 zero-error / 273 strict;
- `per_file_errors`, `per_file_markers`, `per_code` identical to the delivered
  final tree; OSS file 0 errors / 0 markers; 0 log lines mention either override.

## 8. Verdict and residual limits

- Compile/marker/hash/conservation/manifest claims in the owner delivery are
  reproduced exactly.
- The OSS override is **not runtime-correct as delivered** (F1 fatal; F2
  wrong dialogue row mapping on fallback; F3 guard never returns). The owner
  report's "independently verified" wording covers compile/marker/hash only;
  no runtime/playthrough evidence exists in the owner delivery (agent-42's
  report explicitly deferred runtime comparison to owner/CI).
- PNE override passes IL spot-checks; HYPOTHESIS items remain documented.
- Limits: `C:\dgps4-cache\original` is absent on this RDP, so no original-game
  runtime trace/capture comparison was possible. The runtime repro compiles
  verbatim override excerpts against stub UnityEngine types on .NET 11; CLR
  generic-invariance/boxing semantics are language-mandated and identical on
  Unity Mono/IL2CPP, but a real Unity host playthrough after applying the
  patch is still required for final acceptance.
