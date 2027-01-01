# fix12 - agent-6 helper: recovered retry-save state machine slice (RetryFrom*OnRetry -> ResetProgressForNewGame -> GetRetryOpenLevelOptions)

## Summary

HELPER round on board task `fix12`, branch `agent-6/help-fix12` (based on
owner tree `agent-20/fix12` @ `c73d1677c4c6c4899ca7c4a5e1b8a4956802057c`).
Delivered the previously unclaimed **retry-save state machine slice**: the
three decoded EventScript retry commands (`RetryFromLastBattleOnRetry`
`0x144e0f840`, `RetryFromPreviousSearchOnRetry` `0x144e0f870` with fallback
`0x144e0fcd0`, `RetryFromSearchOnRetry` `0x144e0fd00`) and
`ResetProgressForNewGame` (`0x144e106f0`, challenge tail `0x144e0e970`) modelled
byte-for-byte as `RetrySaveState` and wired into the session policy
(`GetRetryOpenLevelOptions` `0x144e65a70` input bytes `+0x1b7/+0x1d4/+0x1b5`),
the GameOver Retry handler, and `StoryScriptRunner` command emissions.

- **New code:** `src/gameplay/retry_save_state.h/.cpp` (pure, exe-derived state
  machine), `SessionContext::retry_state` (shared_ptr, constructed by default),
  `StoryScriptRunner::Options::retry_state` / `set_retry_state()` plus
  `apply_retry_command_events()` applying emitted retry commands in order.
- **Exe evidence:** original Shipping exe pinned size 151,393,064 B / sha256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
  `0x140000000`. New probe `tools/parity/fix12_agent6_retry_state_probe.py`
  verifies **100/100 raw-byte anchors, 17/17 rel32 call targets, 2/2 tail-jmp
  targets, 23/23 recovered-model scenario cases, and all 11 decoded bundle
  `RetryFrom*`/`ApplyBattleStartBonus` command exports**; verdict PASS, evidence
  in `reports/evidence/fix12/agent6/retry_save_state_probe.json`.
- **Tests:** new `tests/gameplay/test_retry_save_state.cpp` with 6 tests, all
  passing (exact-byte command branches, reset branches, engaged default policy,
  story-runner command application, GameOver Retry reset projection, end-to-end
  runner/session shared state). `dg_gameplay_session_tests` 54/56 (the 2
  failures are **pre-existing** golden-pin failures also present on clean
  `c73d1677`, see Verification).
- **BLOCKED / honest limits:** live-original runtime capture and PS4 console
  execution remain BLOCKED fleet-wide (host evidence only). Platform calls
  outside this state machine (`0x144e0e090`, `0x144e05f80`, `0x144e0d290`,
  `0x144e06510`, `0x144e04b30`, save-field copies of `0x144e0f98f..0x144e0fc60`
  / `0x144e108b4..0x144e10c11`) are recorded as typed branch flags / dispatch
  tags, never claimed as executed game-engine calls.

## Findings

### 1. Original-exe retry-save semantics (all re-verified from disassembly)

Raw-byte anchors are pinned in
`tools/parity/fix12_agent6_retry_state_probe.py` (`BYTE_CHECKS`,
`CALL_CHECKS`, `JMP_CHECKS`) and all pass against the pinned original exe.

- **`RetryFromLastBattleOnRetry` `0x144e0f840`** (leaf, no pdata):
  `xor eax,eax; byte[+0x1b4]=1; qword[+0x1c8]=0; dword[+0x1b0]=0;
  byte[+0x1b6]=0; byte[+0x1b8]=0; ret`. It does **not** touch `+0x1b5`,
  `+0x1b7`, `+0x1d4`, `+0x1c0` or `+0x26c`.
- **`RetryFromPreviousSearchOnRetry` `0x144e0f870`** (pdata fragments
  `0x144e0f870-0x144e0f8cb`, `0x144e0f8cb-0x144e0f912`,
  `0x144e0f912-0x144e0fcd0`, fallback `0x144e0fcd0-0x144e0fcfd`):
  - Fallback when `[+0x1c0]==null` (`0x144e0f889`), when class check
    `test eax,0x10200000` fails (`0x144e0f8c0`), or when
    `byte[snapshot+0x280]==0` (`0x144e0f8d7`): either the inline fallback
    `0x144e0f8e0` or `0x144e0fcd0` sets `+0x1b4=1`, `+0x1b6=0`, `+0x1b8=0`,
    qword `+0x1c8=0`, dword `+0x1b0=0`.
  - Success: deep copy of the `+0x1c0` snapshot into `+0x1c8` via
    `0x1414efa90` (`0x144e0f92f`, or new save `0x144e04b30` at `0x144e0f99e`
    when `+0x3d8` is null); if signed `dword[+0x290] > 0` then
    `dword[+0x28c]=dword[+0x290]` (`0x144e0f954..0x144e0f95e`); sets `+0x1b6=1`
    (`0x144e0f96b`), `+0x1b8=1` (`0x144e0f972`), `+0x1b4=0` (`0x144e0f979`),
    `+0x1b0=0` (`0x144e0f980`), copies save fields, calls `0x144e11a60`
    (`0x144e0fc74`), sets `+0x41c=1` (`0x144e0fc79`), if `+0x41a` was 0 sets
    `+0x41a=1` and broadcasts `0x142302eb0` (`0x144e0fca1`), sets
    `dword[+0x26c]=dword[+0x1d0]` (`0x144e0fca6..0x144e0fcb1`), tail-jumps
    `0x144e06510` (`0x144e0fccb`).
- **`RetryFromSearchOnRetry` `0x144e0fd00`** (pdata `0x144e0fd00-0x144e0fdf8`):
  `byte[+0x1b8]=0` (`0x144e0fd14`); copies save `[+0x3d8]` via `0x1414efa90`
  (`0x144e0fd3e`) or creates new save `0x144e04b30` (`0x144e0fd45`); stores
  copy in `+0x1c8` (`0x144e0fd66`); calls `0x144e13730` (`0x144e0fd70`); calls
  vtable getters/helpers `0x144db9a00` (`0x144e0fd89`) and vtable `+0x2e8`
  (`0x144e0fd99`); if `byte[obj+0xc8]==0` (`0x144e0fda9`) calls `0x144e20ec0`
  (`0x144e0fdc3`) writing `copy+0x280`; sets `byte[+0x1b6]=byte[copy+0x280]`
  (`0x144e0fdcf`), `+0x1b4=0` (`0x144e0fddc`), `+0x1b0=0` (`0x144e0fde3`);
  returns. It does **not** alter `+0x1b5/+0x1b7/+0x1d4/+0x1c0/+0x41a/+0x41c`.
- **`ResetProgressForNewGame` `0x144e106f0`**:
  - Challenge tail: calls `0x144480680` ShippingDemoFlag (`0x144e10708`); when
    `!demo && byte[+0x3f0]==1` (`0x144e1070d..0x144e10718`, exact equality)
    tail-jumps `0x144e0e970` (`0x144e10727`). `0x144e0e970` rechecks
    `!demo` (`0x144e0e98a`), `byte[+0x3f0]==1` (`0x144e0e992`) and
    `byte[+0x419]==0` (`0x144e0e99f`; it does **not** check `+0x418`), creates a
    new save `0x144e04b30` (`0x144e0e9ae`), calls `0x144e08ae0`
    (`0x144e0e9f2`) which clears `+0x41c=0`, qword `+0x1b0=0` (covers dword
    `+0x1b0` and bytes `+0x1b4..+0x1b7`), `+0x1b8=0`, qword `+0x1c8=0`, qword
    `+0x1c0=0`, `+0x1d4=0` and sets dword `+0x1d0=1`; then sets `+0x1d4=1`
    (`0x144e0eaf5`), `byte[+0x232]=0` (`0x144e0eafc`), broadcasts on `+0x41a`
    0->1 (`0x144e0eb0c..0x144e0eb1b`), returns 1.
  - Normal path precedence: `byte[+0x418]` or `byte[+0x419]` set -> return 0
    (`0x144e1072c..0x144e10740` -> `0x144e1152d`); else `dword[+0x1b0]!=0`
    (`0x144e10746`) -> word `+0x1b6=0` (bytes `+0x1b6/+0x1b7`), `+0x1b8=0`,
    qword `+0x1c8=0`, `+0x1b0=0`, call `0x144e0e090(this, old token)`
    (`0x144e1076e`), return 1; else `byte[+0x1b6]!=0` and usable `+0x1c8`
    (non-null at `0x144e10795`, class check `test eax,0x10200000` at
    `0x144e107d9`) -> `bl=byte[+0x1b8]`, word `+0x1b6=0x0100` (so `+0x1b6=0`,
    `+0x1b7=1`), `+0x1d4=0`, `+0x1b5=0`, `+0x1b8=0`, call `0x144e05f80(this,
    +0x1c8, bl)` (`0x144e10813`), if `bl` then `dword[+0x26c]=dword[+0x1d0]`
    (`0x144e1081c`), qword `+0x1c8=0`, return 1; else clear `+0x1d4=0`,
    `+0x1b7=0` (`0x144e10844`); if `byte[+0x1b4]!=0` (`0x144e10852`) ->
    word `+0x1b4=0x0100` (`+0x1b4=0`, `+0x1b5=1`), restore save fields from
    usable `+0x1c0` (+ `dword[+0x26c]=dword[+0x1d0]`), `byte[+0x41c]=1`
    (`0x144e10c98`), call `0x144e0d290` (`0x144e10c9f`), return 1; else
    qword `+0x1c8=0`, qword `+0x1c0=0` (`0x144e10ca9`), word `+0x1b5=0`
    (`0x144e10d17`, clears `+0x1b5/+0x1b6`), rebuild new-game state, return 1.
- **`GetRetryOpenLevelOptions` `0x144e65a70`** (`0x144e65a70-0x144e65be6`) is
  already owned by agents a38/a22/a40 and is reused unchanged through
  `rec_scoring::get_retry_open_level_options`.

### 2. Wiring design (no conflicts with other fix12 slices)

- `RetrySaveState` is pure C++ (no engine/exe dependency) and owned by
  `SessionContext::retry_state` (`std::shared_ptr`, constructed in
  `SessionContext::SessionContext()`), so existing context copies/aggregates
  keep working.
- **Backward compatibility:** the state machine is `engaged` only after a
  `RetryFrom*OnRetry` command is applied (via `StoryScriptRunner`). Until then
  `SessionPolicies::retry_open_level_options` reads the legacy
  `SessionContext` mirrors exactly as before, so existing adapters/tests that
  set `retry_continue_flag_1b7`/`retry_block_flag_1d4`/`retry_block_flag_1b5`
  directly are unchanged. Once engaged, the policy reads
  `rs.byte_1b7/byte_1d4/byte_1b5` and `rs.challenge_flag_3f0 & 0xFF`.
- **GameOver Retry handler:** after `progress->reset_progress_for_new_game()`
  and before `async_save_data`, when engaged it projects
  `challenge_choice_only ? 1 : retry_challenge_flag_3f0` and `retry_demo_build`
  into the state, calls `reset_progress_for_new_game()`, mirrors
  `+0x1b7/+0x1d4/+0x1b5` back into `SessionContext`, and records one new trace
  line `retry_reset_state` with branch/returned/continue_1b7/block_1d4/block_1b5.
- **StoryScriptRunner:** `Options::retry_state` (or `set_retry_state()` after
  construction, used by `run_full_round_scenario` to share
  `ctx.retry_state`), `retry_search_snapshot_flag_280` host input for
  `byte[copy+0x280]`, and `apply_retry_command_events()` called on both the
  vm-start-failure event list and the normal completion event list. It applies
  `retry_from_last_battle_on_retry`, `retry_from_previous_search_on_retry`,
  `retry_from_search_on_retry` in emission order, sets
  `condition_state_->battle.after_retry=true` for each retry command and clears
  it on `apply_battle_start_bonus` (mirroring the runtime event router; gated by
  `apply_retry_events_to_conditions=true`).
- Decoded bundle confirmations (`analysis/gameplay/story_bundle.json`, checked
  by the probe): `RetryFromLastBattleOnRetry` 1 export
  (`cs_event_end06_00` #17), `RetryFromPreviousSearchOnRetry` 2 exports
  (`cs_event_end09_00` #26, `cs_event_end10_00` #34),
  `RetryFromSearchOnRetry` 6 exports (`cs_event_100_00` #11,
  `cs_event_end02_00` #54, `cs_event_end03_00` #27, `cs_event_end05_00` #11,
  `cs_event_end07_01` #25, `cs_event_end08_00` #31),
  `ApplyBattleStartBonus` 1 export (`cs_battle_start` #0).

## Changes

- `src/gameplay/retry_save_state.h`, `src/gameplay/retry_save_state.cpp` (new):
  `RetrySnapshot`, `RetryResetBranch`/`retry_reset_branch_name`,
  `RetryResetResult`, `RetrySaveState` with
  `retry_from_last_battle_on_retry()`,
  `retry_from_previous_search_on_retry()`, `retry_from_search_on_retry(bool)`,
  `retry_from_last_battle_fallback()`, `reset_progress_for_new_game()`
  implementing every branch above.
- `src/gameplay/main_game_session.h`: include `gameplay/retry_save_state.h`;
  add `std::shared_ptr<RetrySaveState> retry_state` to `SessionContext`.
- `src/gameplay/main_game_session.cpp`: construct `retry_state` in ctor; engaged
  branch in `default_session_policies().retry_open_level_options`; GameOver
  Retry reset + mirror projection + `retry_reset_state` trace; capture
  `script_runner` as `StoryScriptRunner` before move in
  `run_full_round_scenario` and call `set_retry_state(ctx.retry_state)`.
- `src/gameplay/story_script_runner.h/.cpp`: `Options` fields (`retry_state`,
  `retry_search_snapshot_flag_280`, `apply_retry_events_to_conditions`),
  `retry_state_` member, `set_retry_state()`, `apply_retry_command_events()` on
  both execute paths.
- `src/gameplay/CMakeLists.txt`: add `retry_save_state.cpp` to
  `dg_gameplay_session`.
- `tests/gameplay/CMakeLists.txt`: add `test_retry_save_state.cpp` to
  `dg_gameplay_session_tests`.
- `tests/gameplay/test_retry_save_state.cpp` (new, 6 tests):
  `fix12_agent6_retry_command_branches_exact_bytes`,
  `fix12_agent6_reset_progress_branches_exact_bytes`,
  `fix12_agent6_default_policy_reads_state_when_engaged`,
  `fix12_agent6_story_runner_applies_retry_commands`,
  `fix12_agent6_gameover_retry_applies_reset_progress_state`,
  `fix12_agent6_end_to_end_runner_state_shared_with_session`.
- `tools/parity/fix12_agent6_retry_state_probe.py` (new): stdlib-only PE parser
  + pinned byte/call/jmp anchors + Python reference model (23 cases) + decoded
  bundle export check; emits JSON evidence.
- `reports/evidence/fix12/agent6/retry_save_state_probe.json` (new): probe
  output, verdict PASS.
- `reports/helpers/fix12-agent-6.md` (this report).

## Verification

Environment: Windows RDP `C:\dgps4-a6`, branch `agent-6/help-fix12` at
`c73d1677` + this slice's changes, toolchain MinGW GCC (`C:/mingw64/bin/gcc.exe`,
`c++.exe`), CMake `C:\Program Files\CMake\bin\cmake.exe`, Ninja
`C:\ProgramData\chocolatey\bin\ninja.exe`.

1. **Build (clean):**
   ```
   cmake -S repo -B work\build_fix12_a6 -G Ninja -DCMAKE_BUILD_TYPE=Release ^
     -DCMAKE_C_COMPILER=C:/mingw64/bin/gcc.exe ^
     -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe -DDG_BUILD_TESTS=ON
   cmake --build work\build_fix12_a6
   ```
   Result: full build succeeds, **525/525** targets, including
   `dg_gameplay_session_tests.exe`.

2. **Original-exe probe:**
   ```
   python -X utf8 tools\parity\fix12_agent6_retry_state_probe.py ^
     --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" ^
     --out reports\evidence\fix12\agent6
   ```
   Output:
   ```
   exe: ...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe (151393064 B, sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082)
   pins: size_ok=True sha256_ok=True image_base=0x140000000
   byte_checks: 100/100
   call_checks: 17/17
   jmp_checks: 2/2
   model_cases: 23/23
   bundle_commands_ok: True
   wrote: reports\evidence\fix12\agent6\retry_save_state_probe.json
   VERDICT: PASS
   ```
   Sanity: `--skip-exe` also PASS (23/23 model cases, bundle OK); evidence JSON
   records every anchor's expected/got bytes, pdata ranges for all functions,
   call/jmp targets, model case states and bundle exports.

3. **New unit tests:**
   ```
   work\build_fix12_a6\bin\dg_gameplay_session_tests.exe
   ```
   All 6 new tests pass:
   ```
   [  OK  ] fix12_agent6_retry_command_branches_exact_bytes
   [  OK  ] fix12_agent6_reset_progress_branches_exact_bytes
   [  OK  ] fix12_agent6_default_policy_reads_state_when_engaged
   [  OK  ] fix12_agent6_story_runner_applies_retry_commands
   [  OK  ] fix12_agent6_gameover_retry_applies_reset_progress_state
   [  OK  ] fix12_agent6_end_to_end_runner_state_shared_with_session
   ```
   Overall summary: `54/56 tests passed, 12 failed checks` (see next item).

4. **Pre-existing baseline failures (NOT caused by this slice; disclosed for
   owner a20):** on clean `c73d1677` (edits stashed, rebuilt, run) the same 12
   checks fail identically at baseline:
   - `fix12_full_round_scenario_executes_decoded_scripts_via_story_runner`
     (`tests/gameplay/test_story_script_runner.cpp:638-640`): expects
     `ticks == 32`, `trace.size() == 576`, hash `3a80607ffc002bcb`; actual
     `ticks = 153`, `trace.size() = 597`, hash `d4693f732f73531a`.
   - `r15_full_round_scenario_golden` (`tests/gameplay/test_main_game_session_scenario.cpp:84-87,
     103, 116, 213-217`): same 597/153/hash `d4693f732f73531a` (seed 12345) and
     second seed expects hash `4e4b5d9d06901372`, actual
     `d0bde3b8aeb579cc` (also 153/597). Note line 130 of that file expects
     `trace.back().tick == 153` while lines 86-87 still pin 32 — the golden
     pins on `c73d1677` are internally inconsistent after the F3/F4 async coin
     flip integration.
   - Baseline: 48/50 tests passed, 12 failed checks. With this slice: 54/56
     passed, 12 failed checks (only the 6 new tests added; failure count
     unchanged, trace/hash unchanged at 597/153/`d4693f732f73531a`).
   - Full `ctest --test-dir work\build_fix12_a6 --output-on-failure`:
     **195/201 passed, 6 failed**, all 6 from the same stale 576/32 pin:
     `gameplay.session_controller`, `dg_ps4_runtime_real_flow_tests`,
     `dg_ps4_runtime_engine_tests`, `dg_fix12_agent51_overkill_bridge_tests`,
     `dg_playthrough_tests`, `dg_playthrough_cli` (e.g. playthrough expects
     `session_entries == 576.0`, got 597).

5. **Original exe presence:** confirmed at
   `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
   (151,393,064 B, sha256 match).

## Handoff / Next steps

- **Owner a20:** review/merge `agent-6/help-fix12` (pushed via `ps4-git.py
  deliver 6 fix12`) on top of `c73d1677`. The slice is additive:
  `retry_save_state.h/.cpp` + 6 tests + probe + evidence + this report; the only
  behavior-visible change for existing runs is emitted `retry_reset_state`
  traces on the engaged GameOver Retry path and state reads when a
  `RetryFrom*OnRetry` command engaged the state machine.
- **Resolve independent of this slice:** refresh the stale 576/32 golden pins
  (and `test_main_game_session_scenario.cpp:130` inconsistency) on the owner
  tree after F3/F4; this slice does not alter the full-round trace (baseline
  and patched both produce 597/153/`d4693f732f73531a`).
- **Remaining retry-path gaps (not in this slice, already owned elsewhere):**
  live-original runtime capture to confirm EventScript retry emission order at
  runtime (BLOCKED, no live original runtime); PS4 console verification of the
  retry flow (BLOCKED, host tests only); engine save-field copies and
  platform callbacks (`0x144e0e090`, `0x144e05f80`, `0x144e0d290`,
  `0x144e06510`) require the engine save/runtime layer to execute natively on
  PS4 and are represented here only by branch/dispatch flags.
- **Suggested follow-up probe:** once the PS4 runtime engine binds real save
  objects, route `RetryFrom*OnRetry` effects through `RetrySaveState` and
  compare `GetRetryOpenLevelOptions` outputs against the recovered
  `rec_scoring::get_retry_open_level_options` vectors (agent-22/a38/a40 probe)
  using the projected `+0x1b7/+0x1d4/+0x1b5` bytes.
