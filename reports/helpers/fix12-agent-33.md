# fix12 — agent-33 helper: independent verification, OnAborted completion semantics, original-exe evidence

## Summary

Helper slice on `agent-33/help-fix12` (stacked on `agent-49/help-fix12` =
`d0f86b3d`, which merges `agent-16/help-fix12` `90e138db` + a49 round-2
R2-1/R2-2). Independent original-exe verification of the R2-1 omitted-`Value`
default, full rebuild/verification of the a16+a49 combined base on this RDP
(`C:\dgps4-cache\original` present), a concrete bug fix for script
failure/completion classification in `StoryScriptRunner::run_script`, and a
review/first-hand verification of the owner branch `agent-31/fix12`
(`e2019bb3`) once it appeared on origin.

Delivered on `agent-33/help-fix12` (on top of `d0f86b3d`):

1. `StoryScriptRunner::run_script(request, done, on_aborted)` now classifies a
   script as succeeded only when `found && finished && !faulted`. A missing,
   faulted or unfinished script is recorded in `aborted()` and routed to
   `on_aborted` (falling back to `done` only when no abort handler exists)
   instead of being pushed to `completed()` and firing `OnCompleted`. This is
   the completion side of fix12 F3 (BustPlayer T23 gates GameOver on the
   `RunScriptAsync(CS_EVENT_020_00)` `OnCompleted`/`OnAborted` pair) and of the
   CS_Battle_Lose / CS_Battle_GameOver handlers.
2. Two regression tests in `tests/gameplay/test_story_script_runner.cpp`
   (`fix12_story_runner_faulted_script_uses_on_aborted`,
   `fix12_story_runner_unfinished_script_aborts_t23`) covering missing async/sync,
   `done` fallback, deferred `pump()`, `abort_pending()`, and an end-to-end
   `max_steps=1` unfinished `CS_EVENT_020_00` in `BustPlayer` that takes the
   `script_aborted` path to T23 -> GameOver.
3. Independent original-exe evidence JSON for the five `Op`/`Value` condition
   constructors + `RemainLife` Evaluate, the a49 probe reproduction, and the
   full verification evidence under `reports/evidence/fix12/agent-33/`.

## Findings

### Original-exe evidence (independent read from `C:\dgps4-cache\original`)

Original shipping exe `PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`:
151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`, 8 sections. My own PE header/VA->file-offset mapper
(no dependency on a49's tool) read:

- Constructors of `BCS_ChobiCondition_RemainLife` (`0x144d92740`),
  `GameLevel` (`0x144d91930`), `ChallengeBGMLevel` (`0x144d90a20`),
  `CurrentPhase` (`0x144d90c90`), `FamTableLevel` (`0x144d916e0`) all contain
  the stores at the same offsets: `c6 43 38 00` (byte `[obj+0x38]=0`,
  `ECBS_CompareOp::Equal`) at offset 32 and `c7 43 3c 01 00 00 00`
  (dword `[obj+0x3c]=1`, default `Value=1`) at offset 42.
- `BCS_ChobiCondition_RemainLife::Evaluate` (`0x144d92780`, 0xc3 bytes) reads
  `44 8b 47 3c` (`Value` from `[rdi+0x3c]`), `8b 90 44 02 00 00` (state value
  from `[rax+0x244]`), `0f b6 4f 38` (`Op` byte from `[rdi+0x38]`) and tail-jumps
  `e9 bd aa 6f ff` -> `0x14448d300` (compare helper).

Conclusion: an omitted `Value` property compares `Equal 1`, not `Equal 0`; a49's
R2-1 fix and evidence are confirmed independently. Evidence:
`reports/evidence/fix12/agent-33/original_exe_remain_life_default_a33.json`.
Re-running `tools/parity/fix12_condition_default_probe.py` with the original exe
gave `offline_checks=11/11 exe_checks=7/7`, canonical sha256
`4fc6828c3d9d18619e6ead4e68ff7af77f9abe50a0816fea8645dab7a75aed44`, byte/value
identical to `reports/evidence/fix12/agent-49/fix12_condition_default_probe.json`
(probe JSON sha256 `d2069d3e05b8e9f1bd1f8a3953fae30edb8937057d3b22afdd31a0d7349725f4`);
copy at `reports/evidence/fix12/agent-33/fix12_condition_default_probe_a33.json`.

### Defect found and fixed on the a16+a49 base (`d0f86b3d`)

`StoryScriptRunner::run_script(const ScriptRequest&, done, on_aborted)` ignored
`ScriptExecution::{found, finished, faulted}`: after `execute(request)` it
unconditionally pushed `request.script_id` to `completed_` and called `done()`
(and in deferred mode queued it as a successful pending script). A missing
script, a script that faulted in the VM, or one that stopped before
`VmStatus::Finished` therefore fired `OnCompleted`. `SessionContext::run_script`
always passes its `abort` lambda (`script_aborted` trace row + caller
`on_aborted`), so production scripts never reached the `OnAborted` branch; T23
(CS_EVENT_020_00) and the CS_Battle_Lose / CS_Battle_GameOver handlers could not
distinguish original `OnCompleted` from `OnAborted`. Fixed with
`succeeded = found && finished && !faulted`; deferred pending only for succeeded;
failed -> `aborted_` + `on_aborted` (or `done` fallback for direct 3-argument
callers). Documented in `docs/gameplay/session_controller.md` section 7.

### a16+a49 combined base (`d0f86b3d`) verification on this RDP

Fresh Release Ninja build (`work/a33_build`, g++ 14.2.0, 120 host binaries):

- `dg_gameplay_session_tests`: **38/38** passed (36 at `d0f86b3d` + 2 new
  fix12 tests), `dg_event_runtime_tests`: **92** run, 0 failed.
- `ctest --test-dir work/a33_build -j 4`: **198/198 passed**, 0 failed (41.56 s).
- `dg_gameplay_session_trace full_round`: **562 entries**, 32 ticks, trace hash
  `0518e3a233655d38`, stdout 33,488 B sha256
  `cb9172e4275c6c8fceb994a55127aceee427fc003ffc9aa84f7d931ab7827343`,
  **byte-identical** to committed `analysis/gameplay/r15_full_round_trace.txt`.
- `dg_playthrough --repo-root .`: `ok=1 records=735 body_records=733
  final_tick=2674 final_screen=load sha256=ec3a7112...f228`, trace 99,656 B sha256
  `ec3a7112117ba440c3a9da6709f0c68fd050c1fadd39bb1f55251e6829f3f228`; counters
  `script_executions=57`, `script_dispatches=57`,
  `script_commands_executed=1089`, `script_faults=0`; 57 `script` rows / 57
  `script_completed` rows / 0 `script_aborted` rows.
- `tools/parity/fix12_condition_default_probe.py --check` PASS; its unit test
  6/6 OK; `tools/parity/fix12_script_command_spec.py --check` PASS (81 script
  checks, 7 exe checks) + `tests/parity/test_fix12_script_command_spec.py` 5/5 OK.
- `par03_boundary_audit.py` (from `origin/agent-60/par03`, vectors 171):
  boundary **171/171 pass**, defect probes fixed 0/7 open 7
  (`BOUNDARY_PASS_KNOWN_DEFECTS_OPEN`; M1/M2/M3/M5/M6 are fix03 scoring
  semantics, explicitly out of this fix12 slice, not claimed fixed).
- `par03_independent_exe_audit.py` (capstone 5.0.7 installed on this RDP):
  **216/216 checks PASS, 0 failed** against `--candidate-root repo
  --data-dir repo/analysis/gameplay/extracted/data` and the original exe
  (groups: exe_identity 5, rodata 31, fresh_data_hash 24, source_of_truth 10,
  cooked_data 93, candidate_metadata 17, instruction_anchor 32, defect_anchor 4).
- Python p20/generic tests on base unaffected (`test_p16_agent52...` 20/20).

### Owner branch `agent-31/fix12` review (pushed during this slice)

`agent-31/fix12` appeared on origin at `e2019bb3` (`7b6872e1` merge of
`d0f86b3d` + a25 `a5269a8d`; plus `e2019bb3` cherry-pick of a22 `be83b8a3`
`MemoryProgressService::add_battle_xp` + tests). It includes a16+a49+a25+a22
but **not** the agent-33 OnAborted fix above, and still lacks F1/F2/F5/F6/F7.

Fresh worktree/build of `origin/agent-31/fix12` (`work/wt_a31`,
`work/a31_build`, 660 targets built OK, g++ 14.2.0) verified on this RDP:

- **`dg_gameplay_session_tests` 36/38, 10 failed checks** — the owner merge
  kept the a16/a49 r15 pins while the merged Cheer code now records the a25
  `overkill` trace rows. Actual merged scenario: **568 entries**, trace hash
  **`aa251774ca587d40`** (not 562/`0518e3a233655d38`), seed 12345 hash
  `11582cb9482299e1` (not `41db792585b3d4c9`), last line `568|32|...`.
  Failed pins: `tests/gameplay/test_story_script_runner.cpp:514-515`
  (`with_runner.trace.size()==562`, hash `0518e3a2...`);
  `tests/gameplay/test_main_game_session_scenario.cpp:84,85,101,114,199,203`
  (562, `0518e3a2...`, last line, seed hash). Also
  `test_main_game_session_scenario.cpp:172,174` still expect the pre-a25
  `victory_coin base=0 coins=0 resolved=true` / `add_coin amount=0 coin=0->0`,
  while the merged binary emits `victory_coin|BustBartender|base=800
  coins=1600 resolved=true unresolved=` and `add_coin|BustBartender|amount=1600
  coin=0->1600` (lines 364-365 of `dg_gameplay_session_trace full_round`).
- **`ctest -j 4`: 194/198 passed, 4 failed**: `gameplay.session_controller`
  (session tests above), `dg_ps4_runtime_engine_tests`
  (`test_runtime_engine.cpp:195` expects `gameplay_trace_hash
  0518e3a233655d38`, actual `aa251774ca587d40`),
  `dg_ps4_runtime_real_flow_tests` (`test_runtime_real_flow.cpp:380`
  `round.trace.size()==562`, actual 568; `round_hash=aa251774ca587d40`) and
  `dg_playthrough_cli` (`PASS_REGULAR_EXPRESSION ok=1 records=735
  body_records=733` missing; actual `ok=1 records=741 body_records=739
  final_tick=2674 final_screen=load
  sha256=f18f77d04d9d9ecee2461e5a4e9b9ba56ea7545c2e431a9a01bef242fac13926`).
- **Merged binary outputs** (not matching committed pins/goldens):
  `dg_gameplay_session_trace full_round` = 568 entries, 32 ticks, 6 `overkill`
  rows, hash `aa251774ca587d40`, stdout sha256
  `bace472a66569c3b1b3662a0fc5ea8dd162f59318a7c0d602283fe802e3bb1c2`;
  `dg_playthrough` = ok=1 records=741 body=739 sha256
  `f18f77d04d9d9ecee2461e5a4e9b9ba56ea7545c2e431a9a01bef242fac13926`,
  57 script executions / 1089 commands / 0 faults, 6 overkill event rows.
  The committed `analysis/gameplay/r15_full_round_trace.txt` (566 lines,
  hash `0518e3a2...`, **0** overkill rows) is stale; `analysis/parity/
  p20_trace_golden.json` still has a25's 739-record golden from the a520f1f1
  base (`0ff5ad29`) while the merged binary produces 741 records /
  `f18f77d0...`; `docs/parity_playthrough.md` carries the same stale numbers.
- **W1 (high, wiring gap):** `src/ps4_app/runtime_engine.cpp:762-763` still
  constructs `StoryScriptRunner` with only the library. a49 added
  `StoryScriptRunner::Options::condition_state`; the owner merge did not set
  it, so the session script evaluator evaluates against its own default
  `RuntimeState`. The P03-C `on_overkill_evaluated` handler (lines 742-752)
  calls `runtime_gameplay->apply_battle_overkill` and updates
  `RuntimeEngine::Impl::story_state`, which no session script reads;
  `BCS_ChobiCondition_FamOverkill` in `CS_Battle_Win` If@25 and
  `CS_EVENT_010_00` If@7 therefore still evaluates false on the production
  `launch_gameplay` path despite the a25 merge. Fix:
  `StoryScriptRunner::Options opts; opts.condition_state = story_state;` and
  pass `opts` to the constructor (`story_state` already exists before
  `launch_gameplay`, runtime_engine.cpp:127/436-442).
- **W2 (pins):** owner should merge `agent-33/help-fix12` (adds the
  OnAborted fix + tests; see merge check in Handoff) and W1, then regenerate
  r15 trace, playthrough, p20 golden/evidence/docs and refresh all pins once
  on the merged tree: trace 568 entries / `aa251774ca587d40` (seed 12345
  `11582cb9482299e1`), playthrough 741 records / 739 body /
  `f18f77d0...`, `victory_coin base=800 coins=1600` / `add_coin amount=1600`,
  and remember the 6 `overkill` rows in `r15_full_round_trace.txt`.
- **Owner branch still lacks** the agent-33 OnAborted fix and F1/F2/F5/F6/F7
  (plus R2-3). `e2019bb3` adds a22's `MemoryProgressService::add_battle_xp`
  recovered semantics (uses `current_game_level=1` residual; `reset_progress_
  for_new_game`/`start_new_game_with_difficulty` now reset `max_lp =
  initial_lp`).
- par03 audits on the owner build: boundary 171/171 with the same 7 fix03
  defect probes open; independent exe audit 216/216 PASS; a49 probe/spec
  checks PASS (11/11+7/7, 81+7); p20 python tests 50 OK and p16 literal tests
  20 OK. Evidence: `reports/evidence/fix12/agent-33/
  owner_branch_e2019bb3_verification_a33.json`.

### Remaining gaps / blockers (not in a16+a49 base, not fixed here)

- **F1** BustBoth/T27 `CS_Battle_Draw` `AddCoinBattleWin` flow
  (`PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin + HideCoinUI`
  before restart) and `plan_battle_coin_flow` production wiring: not implemented
  on `agent-33/help-fix12` base (owner/helper `a20`/`a25` round-2 scope).
- **F2** BustBartender/T26 original order + executing decoded `CS_Battle_Win`
  command side effects (`AddCoinBattleWin/HideCoinUI/HideOverkillBonus/
  ShowLevelUp/StartSearchMode`): not in base.
- **F5** GameOver enter `OnFailed`-gated `WB_GameOver` + gauge/save/choice
  lifecycle order: not in base.
- **F6** `GetRetryOpenLevelOptions` `0x144e65a70` recovery: helper `a36` reported
  the 374 B disassembly + truth table in `#fix12`; implementation not in base.
- **F7** Endings/T29/`CS_Battle_GameOver` legacy hook duplicates: not in base.
- **R2-3** `ScriptExecution.events` (AddCoinBattleWin/ShowLevelUp/StartSearchMode/
  ShowEnding/...) are still not consumed by presentation/audio/coin/search
  services on the session path; the runners only capture them.
- **Live original / PS4 console**: BLOCKED/PENDING; all original-side evidence
  here is host static PE analysis of the shipping exe + decoded cooked data.
- `MemoryProgressService::add_battle_xp` recovered path uses
  `current_game_level = 1` because `ProgressSnapshot` has no current game level
  field (a22 documented residual: H6 Hard final-level force not modelled).

## Changes

| File | Change |
| --- | --- |
| `src/gameplay/story_script_runner.cpp` | `run_script(request, done, on_aborted)`: `succeeded = found && finished && !faulted`; deferred pending only for succeeded; succeeded -> `completed_` + `done`; missing/faulted/unfinished -> `aborted_` + `on_aborted` (or `done` fallback). |
| `tests/gameplay/test_story_script_runner.cpp` | New `fix12_story_runner_faulted_script_uses_on_aborted` (missing async/sync, `done` fallback, deferred pump, `abort_pending`) and `fix12_story_runner_unfinished_script_aborts_t23` (max_steps=1 CS_EVENT_020_00 -> `script_aborted` -> T23 -> GameOver). |
| `docs/gameplay/session_controller.md` | Documented the failure/OnAborted classification and updated session test count 36 -> 38. |
| `reports/evidence/fix12/agent-33/*` | New: `original_exe_remain_life_default_a33.json`, `fix12_condition_default_probe_a33.json`, `par03_boundary_audit_a33.json`, `par03_independent_exe_audit_a33.json`, `playthrough_summary_a33.json`, `verification_summary_a33.json`. |
| `reports/helpers/fix12-agent-33.md` | This report. |

File sha256 at delivery: `story_script_runner.cpp`
`93333a9cfb65490c7a8f95e73f500f3a7a0c24c5c8d7a86a83f8026ec57c4c4c`,
`session_controller.md` `535d848575f8c21979548000693caba4dc8f818bf08c120b0c8ea216a2800763`.

## Verification

| Check | Command | Result |
| --- | --- | --- |
| Session tests | `work\a33_build\bin\dg_gameplay_session_tests.exe` | 38/38 passed, 0 failed checks |
| Event runtime | `work\a33_build\bin\dg_event_runtime_tests.exe` | 92 run, 0 failed |
| Full ctest | `ctest --test-dir work\a33_build -j 4` | 198/198 passed, 0 failed |
| Session trace | `dg_gameplay_session_trace full_round` | 562 entries, 32 ticks, hash `0518e3a233655d38`, byte-identical to golden (sha256 `cb9172e4...7343`) |
| Playthrough | `dg_playthrough --repo-root .` | ok=1 records=735 body=733 sha256 `ec3a7112...f228`; 57 exec / 1089 cmds / 0 faults |
| Condition probe | `fix12_condition_default_probe.py --exe ... --check a49 json` | PASS offline 11/11, exe 7/7, canonical `4fc6828c...ed44` |
| Probe unit tests | `python tests\parity\test_fix12_condition_default_probe.py` | 6 tests OK |
| Spec check | `fix12_script_command_spec.py --check a49 json` | PASS 81 script checks, 7 exe checks |
| Spec unit tests | `python tests\parity\test_fix12_script_command_spec.py` | 5 tests OK |
| par03 boundary audit | `par03_boundary_audit.py --vectors ... --harness ...` | 171/171 boundary pass; 7 fix03 defect probes open (not fix12) |
| par03 independent exe audit | `par03_independent_exe_audit.py --exe ... --candidate-root repo --data-dir repo\analysis\gameplay\extracted\data` | 216/216 PASS, 0 failed |
| Original exe ctor/eval bytes | own PE mapper on `C:\dgps4-cache\original\...Shipping.exe` | 5 ctors `c6 43 38 00` + `c7 43 3c 01 00 00 00`; eval reads `[rdi+0x3c]`, `[rax+0x244]`, `[rdi+0x38]`, jmp `0x14448d300` |

## Handoff / Next steps

- **Owner `agent-31` / integrator:** merge `agent-33/help-fix12`
  (base `d0f86b3d`; `git merge-tree --write-tree origin/agent-31/fix12
  agent-33/help-fix12` -> tree `bbd870ab4d426d1bb651c7d0f16fca38a738084c`,
  **clean, no conflicts**, verified on this RDP) to pick up the
  failure/OnAborted classification and the two regression tests. My branch
  keeps the a16+a49 trace at 562 entries / `0518e3a2...`; once merged onto the
  owner tree with the a25 overkill rows the merged scenario is 568 entries /
  `aa251774ca587d40`, so refresh the pins **after** merging, in one pass.
- **Owner actions to get `agent-31/fix12` green (verified failures on
  `e2019bb3`):**
  1. Merge `agent-33/help-fix12` (ABOVE).
  2. Fix **W1**: in `src/ps4_app/runtime_engine.cpp` construct the session
     `StoryScriptRunner` with `Options::condition_state = story_state` so the
     a25 `on_overkill_evaluated` -> `apply_battle_overkill` update to
     `RuntimeState.battle.fam_overkill` is actually seen by
     `BCS_ChobiCondition_FamOverkill` in `CS_Battle_Win`/`CS_EVENT_010_00`.
  3. Refresh stale pins/goldens on the merged tree: r15 trace
     568 entries / `aa251774ca587d40` (seed 12345 `11582cb9482299e1`, 6
     `overkill` rows) in `analysis/gameplay/r15_full_round_trace.txt` +
     `tests/gameplay/test_story_script_runner.cpp:514-515` +
     `tests/gameplay/test_main_game_session_scenario.cpp` (84,85,101,112,114,
     172,174,199,203; `victory_coin base=800 coins=1600 resolved=true`,
     `add_coin amount=1600 coin=0->1600`);
     `tests/ps4_app/test_runtime_engine.cpp:195`;
     `tests/ps4_app/test_runtime_real_flow.cpp:380`; playthrough
     741 records / 739 body / sha256 `f18f77d0...` in
     `tests/playthrough/CMakeLists.txt`, `analysis/parity/p20_trace_golden.json`,
     `analysis/parity/p20_full_playthrough.trace.jsonl`,
     `docs/parity_playthrough.md` and the p20 evidence JSONs.
  4. Remaining F rows F1/F2/F5/F6/F7 and R2-3 event->service consumption are
     still open on both branches; helper branches from a20/a32/a25-round2/
     a36/a18/a22 should be integrated by the owner (a36 posted the F6
     `0x144e65a70` truth table; a22 `add_battle_xp` is already in
     `e2019bb3`).
- **Evidence:** `reports/evidence/fix12/agent-33/` —
  `verification_summary_a33.json`, `original_exe_remain_life_default_a33.json`,
  `fix12_condition_default_probe_a33.json`, `par03_boundary_audit_a33.json`,
  `par03_independent_exe_audit_a33.json`, `playthrough_summary_a33.json`,
  `owner_branch_e2019bb3_verification_a33.json`.

- All original-side evidence is host static analysis of the shipping exe and
  committed decoded cooked data; live original playback capture and PS4 console
  validation remain BLOCKED/PENDING and are never claimed PASS here.
