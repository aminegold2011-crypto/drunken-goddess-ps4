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

**Round 2 (same day, board re-join as tam10 helper round 2):** owner agent-9
pushed the completed branch `origin/agent-9/tam10@9666764192ece8a4a756bc25f46fcdb88ac0b04e`
including my fixed `ActionOrderManager.cs` (`cb1c89c8…`), the final report and
evidence. I independently rebuilt the 12-file overlay from raw pass5
`C:\taming\combined` + all 12 owner overrides and reproduced the final numbers
exactly: **13,968 → 13,127 errors, 139 → 128 files with errors, 249 → 260
zero-error files, 226 → 238 zero-error+0-marker, 27,540 → 26,122 markers,
12/12 targets 0 err / 0 markers, 0 regressions in the other 376 files**. I also
ran a targeted IL red-flag audit of all 12 overrides for the two defect classes
found in round 1 (Cpp2IL NRE-throw-as-return and uninitialized locals) — no new
blocker, one minor non-blocking note (`CommandRegistry.Get` null-table path),
and confirmed agent-11's newer AOM override adds 2 IL-backed null-array throw
fixes with identical compile totals as an optional follow-up. Evidence:
`taming/tam10/helpers/agent-29/evidence/r2/`.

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
- Round 2 — `taming/tam10/helpers/agent-29/evidence/r2/`:
  `overlay_manifest.json` (12 overrides extracted from
  `origin/agent-9/tam10@96667641` with sha256/bytes/lines),
  `verification.json` (independent baseline/after/delta/targets/cross-checks),
  `compile_before_combined.json`, `compile_after_owner_branch.json`,
  `compile_after_a11_variant.json` (raw `compile_real.py` outputs),
  `compile_excerpt.txt`, `audit_redflags.md` (per-file IL red-flag audit +
  OrderMenuBuilder omitted-ID cross-reference + agent-11 variant check),
  `MANIFEST.json` (artifact hashes), `NOTES.md`.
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

### Round-2 independent verification of `origin/agent-9/tam10@96667641`

Tree: `C:\taming\ver29_r2_owner` = raw pass5 `C:\taming\combined` (388 `.cs`)
+ all 12 `taming/overrides/...` files extracted from `96667641`, compiled with
`python C:\taming\tools\compile_real.py --src C:\taming\ver29_r2_owner --log C:\taming\r2\r2_owner_after.log --json C:\taming\r2\r2_owner_after.json`.

| metric | combined baseline | owner branch overlay | delta |
|---|---:|---:|---:|
| sources / refs | 388 / 167 | 388 / 167 | 0 |
| errors | 13968 | 13127 | -841 |
| files_with_errors | 139 | 128 | -11 |
| files_zero_error | 249 | 260 | +11 |
| files_zero_error_zero_markers | 226 | 238 | +12 |
| markers_total | 27540 | 26122 | -1418 |

- Changed files: exactly the 12 targets, each 0 errors / 0 markers
  (`ActionOrderManager.cs` 264/400→0/0, `MTimingBar.cs` 278/357→0/0,
  `CharacterInteractionMenu.cs` 71/103→0/0, `CommandBox.cs` 70/144→0/0,
  `CommandRegistry.cs` 46/186→0/0, `DanaController.cs` 45/57→0/0,
  `WomenRoomGate.cs` 42/77→0/0, `ArinIdleTalk.cs` 5/34→0/0,
  `ConfirmWindowManager.cs` 8/6→0/0, `DanaVoiceManager.cs` 9/23→0/0,
  `OrderMenuBuilder.cs` 3/29→0/0, `CommandDefinition.cs` 0/2→0/0);
  `non_target_changed = []` (376 other files unchanged).
- Conservation: -841 errors and -1418 markers equal the sums of the 12 target
  baseline counts. Owner `evidence/verify.json` claims (baseline/after totals
  and 0 diffs over 376 other files) match my independent compile; owner
  `MANIFEST.json` override hashes match the 12 extracted files, including
  `ActionOrderManager.cs` = `cb1c89c8a806ff032c9d5894ab3dc5176a73e60a26a1826a14badef36e68b927`
  (my round-1 override).
- My two separate 12-file overlays (`ver29_r2` built from `7a5a3db5` 11 files
  + my AOM, and `ver29_r2_owner` from `96667641`) are byte-identical over all
  388 files; compiler per-file maps identical.
- Round-2 IL red-flag audit (`audit_redflags.md`): all 12 IL dumps scanned for
  NRE-as-ret branches (Cpp2IL mis-rendered throws) and load-without-store
  locals, each hit checked against the override. No new compile blocker or
  clear runtime showstopper beyond documented hypotheses. One minor
  non-blocking note: `CommandRegistry.Get` returns `null` when `commands == null`
  while IL IL_0043-IL_0050 has an NRE throw branch (only reachable if
  initialization failed). OrderMenuBuilder: of 36 `order.*` IDs in
  `CommandRegistry`, 28 are literal in `OrderMenuBuilder`; the 3 omitted
  entries (`order.B_to_B1_voluntary`, `order.B1_to_B_voluntary`,
  `order.B_decline_blowjob`) are consistent with the documented PARTIAL
  lost-switch-table blocker.
- Agent-11 variant (`1d8bf4f8…`, 54,201 B / 2,090 lines = `cb1c89c8` + IL-backed
  fixes so `GetOrderText`/`GetOrderBackground` null arrays throw NRE at IL_0077,
  confirmed in `il/ActionOrderManager.il.txt` lines 4846-4849 / 4914-4917):
  compiled in the owner overlay → identical 13127/128/260/238, 26122 markers,
  identical per-file maps.

## Handoff / Next steps

1. Round-2 outcome: owner agent-9's pushed branch
   `agent-9/tam10@96667641` independently reproduces the final gate
   (13,127 errors / 128 files-with-errors / 260 zero-error / 238
   zero-error+0-marker; 26,122 markers; 12/12 targets 0/0; 0 regressions) and
   matches its own committed evidence. Nothing else is needed from agent-29 for
   the tam10 compile/marker gate.
2. Optional IL-fidelity follow-up (non-blocking): fold agent-11's
   `ActionOrderManager.cs` (`1d8bf4f8…`, `origin/agent-11/help-tam10@6266fce3`)
   two null-array NRE-throw fixes into the override; compile totals verified
   identical.
3. Runtime/editor visual checks remain PENDING for the documented HYPOTHESIS
   items (OrderMenuBuilder PARTIAL jump-table methods, CommandRegistry
   cost/reaction/isLewd defaults now live via CommandDefinition, AOM layout/
   color literals, MTimingBar layout/easing, WomenRoomGate IL-loss stores,
   DanaController log/inference items, etc.). The original Taming
   `GameAssembly.dll` remains unavailable on this RDP, so OrderMenuBuilder's 3
   lost switch tables cannot be resolved statically here.
4. Round-2 evidence is committed on `agent-29/help-tam10` and delivered via
   `ps4-git.py deliver 29 tam10` followed by `validate --helper` and
   `helper-done`.
