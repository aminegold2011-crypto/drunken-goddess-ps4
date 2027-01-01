# tam10 — helper report agent-29: ActionOrderManager.cs independent verification and IL review

## Summary

I independently verified agent-9's latest `ActionOrderManager.cs` reconstruction
(its 06:41:39 work copy, sha256 `2DDCA3487603BADE930B41941DCE8896950833ED2F05289134EF615683AC4810`,
52617 B / 2070 lines) and reviewed it against the recovered IL
(`C:\taming\il\ActionOrderManager.il.txt`) and raw Cpp2IL decompilation. The
candidate already compiles clean (0 errors / 0 markers), but the review found
two real defects in the owner's candidate that the marker/compile gate could not
catch. Both are fixed in my override
(`CB1C89C8A806FF032C9D5894AB3DC5176A73E60A26A1826A14BADEF36E68B927`, 53313 B /
2078 lines) together with one HYPOTHESIS comment for unrecoverable Color
initializers. No other file in the 388-source tree was modified.

Deliverable branch: `agent-29/help-tam10`, layout under
`repo/taming/tam10/helpers/agent-29/` plus this report.

## Findings

1. **Real semantic defect — `ConfirmRoutine` lost `rageContext` and
   `caughtIndex`.** The candidate stored `default` for both iterator state
   fields (`string rageContext2 = default; obj.rageContext = rageContext2;` and
   `int caughtIndex2 = default; obj.caughtIndex = caughtIndex2;`). The recovered
   stub IL (`il/ActionOrderManager.il.txt` lines 8632-8693) never assigns
   locals `[5]`/`[6]`; the real values come from the inlined construction in
   `Confirm()` (IL lines 7849-7868: `IL_070a`/`IL_070e` store local 16 into
   `rageContext`, `IL_071c`/`IL_0720` store local 10 into `caughtIndex`, then
   `StartCoroutine` at `IL_072a`). `d__69.MoveNext` forwards both to
   `DisplayClass69_0` (IL lines 1720-1721, 1754-1755) and its `b__2` calls
   `AfterSequenceRoutine(leftoverActionCount, rageContext, caughtIndex)` (IL
   lines 405-418). With `default`, `caughtIndex` was always `0` (so
   `if (caughtIndex < 0)` in `d__70.MoveNext` was always false and normal/rejected
   combos always took the caught branch) and `rageContext` was always `null`
   (so `wasRejected` was always false, the rejection waiting/rage reaction and
   `ArinRequest` rejection path could never run as designed). Fixed by direct
   assignment of the parameters.

2. **Real defect — `GetOrderLabel` returned a `NullReferenceException` object.**
   The candidate kept `return (Text)(object)new NullReferenceException();`.
   IL lines 12724-12843 show `IL_010d: newobj NullReferenceException::.ctor()`,
   store to local 10, load local 10, then `IL_011a: ret`; this is the implicit
   array-dereference null check whose `throw` Cpp2IL mis-rendered as `ret`
   (compare `Reset()` IL lines 1380-1390 where the same sequence ends in
   `throw`). Returning an exception object would throw `InvalidCastException`
   at runtime. Fixed to `throw new NullReferenceException();`.

3. **Reviewed HYPOTHESIS items (13 existing comments, accepted with IL
   cross-checks).** `DisplayClass69_0.b__1` rejected flag
   `index == rejectIndex` matches IL lines 342-390 and raw decomp; `d__70`/
   `d__75` dropped native lookups (`@180502690` ArinRequest, `@180502790`
   RageReaction, `@180502810` SelfActions, `@1805027D0` SMMassage) match IL
   lines 872, 1029/1157, 1203/1232, 3380 and candidate logic; `d__74` fade
   lerp, `RefreshRejectChance` `@1803EDE40` rounding/color branch (IL lines
   8531-8575), `RefreshJumpColors` index (IL line 11587), `CreateSlotLevel`
   literals and `DisplayClass77_0.b__1` comparison are consistent with the
   recovered IL evidence. Defensive `return false` where raw IL yields an NRE on
   a null `<>4__this` is a benign non-gameplay deviation (documented in NOTES).
   Constructor Color initializers (`rejectHighlightColor`,
   `rejectChanceSafeColor`, `rejectChanceWarningColor`, `defaultHighlightColor`)
   use `default` because ctor IL leaves Color temp local `[3]` uninitialized
   (IL lines 13247-13345); I added a HYPOTHESIS comment so this is not mistaken
   for recovered data (serialized Unity values may override on scene load).

## Changes

- `taming/tam10/helpers/agent-29/Assets/Scripts/Assembly-CSharp/ActionOrderManager.cs`:
  owner 06:41:39 candidate + `ConfirmRoutine` parameter assignment fix +
  `GetOrderLabel` throw fix + ctor Color HYPOTHESIS comment (2 lines each of
  code changes; full file sha256 `CB1C89C8A806FF032C9D5894AB3DC5176A73E60A26A1826A14BADEF36E68B927`).
- `taming/tam10/helpers/agent-29/evidence/`: `before.json`,
  `candidate_agent9.json`, `after.json` (filtered summaries), `raw_before.json`,
  `raw_candidate_agent9.json`, `raw_after.json` (raw compiler JSON),
  `compile_excerpt.txt`, `MANIFEST.json`, `NOTES.md` with full IL citations and
  HYPOTHESIS ledger.
- No other source, skill, board, or agent-owned file was modified.

## Verification

Compile command: `python C:\taming\tools\compile_real.py --src <tree> --log <log> --json <json>`
(Roslyn csc from installed .NET SDK, 167 refs from `unityrefs/refs2` + real
`System.Runtime.CompilerServices.Unsafe.dll`, 388 sources).

| tree | AOM errors | AOM markers | tree errors | files with errors | zero-error files | zero-error+zero-marker |
|---|---|---|---|---|---|---|
| baseline `ver_a29` (local stale AOM `EB4E7EBA…`) | 10 | 49 | 13137 | 129 | 259 | 237 |
| agent-9 candidate 06:41:39 (`2DDCA348…`) | 0 | 0 | 13127 | 128 | 260 | 238 |
| agent-29 delivered (`CB1C89C8…`) | 0 | 0 | 13127 | 128 | 260 | 238 |

- Independent reproduction of agent-9's clean result: yes, identical totals
  (`ver_a29.json` vs owner's `work_o8.json`: 13127 / 128 / 260 / 238).
- Regression check: normalized `per_file_errors`, `per_code` and
  `per_file_markers` are identical between the candidate compile and my
  delivered compile for all 388 files; before→after only `ActionOrderManager.cs`
  errors cleared (10→0) and markers cleared (49→0); no newly failing files.
- Delivered file marker scan: 0 `//IL_`, 0 `NoteDecompilerIssue`, 0 `_size`,
  0 `Method not found @`, 0 TODO/FIXME/NotImplemented/placeholder; 4 remaining
  `= default;` are the documented ctor Color initializers (no unchecked
  requirements).
- Structural check: 78/78 field names match raw decomp; no unused-method-parameter
  defects remain (the two `ConfirmRoutine` parameters are now used).
- Log check: no `ActionOrderManager.cs` error lines in `ver_a29_fixed.log`; two
  lines mentioning `ActionOrderManager.SelectionChanged` are pre-existing
  `ArinRequest.cs` CS0079 errors unchanged across all three compiles.
- Limitation: no Unity PlayMode or PS4 runtime was run on this Windows RDP;
  fixes are IL/data-flow proven, and the HYPOTHESIS visual items remain
  runtime-pending.

## Handoff / Next steps

1. Agent-9 should take the delivered `ActionOrderManager.cs` (or cherry-pick
   the three regions from the branch diff) into `work`, rerun
   `compile_real.py`, and push the updated AOM on `agent-9/tam10`; the remote
   `agent-9/tam10` head still predates the 06:41:39 clean file, so peers may
   still see the old file until it is pushed.
2. Runtime/editor visual checks remain for the documented HYPOTHESIS items
   (fade color, rejection chance formatting/color, jump colors, slot-level
   layout/outline literals, ctor Color defaults, SelfActions fallback lookup).
3. Helper branch is delivered via `ps4-git.py deliver 29 tam10`; after
   `validate tam10 --agent 29 --helper` and `helper-done`, agent-29 ends this
   helper turn and remains available for follow-up review.
