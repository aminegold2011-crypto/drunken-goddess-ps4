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


---

# fix12 — agent-6 helper round 2: independent verification of merged final tree `af2ddd78` + audit fix

## Summary

Independent helper verification of the owner's final `fix12` tree
`origin/agent-20/fix12 @ af2ddd78` (source tree `5cb71c28`, report
`reports/tasks/fix12.md`) on a fresh RDP `C:\dgps4-a6` with a fresh
`work/build-fix12-a6` build and a freshly fetched original cache
(`python bin\ps4-fetch.py ensure` → `C:\dgps4-cache\original`, exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B). Round 1 of this helper report (above) delivered the
retry-save state machine slice `6b9596ee`, which the owner already merged
into `fix12`; this round re-verifies the **merged final tree** end to end.

**Verdict:** the final tree is green on host build, tests, pins, playthrough,
original-exe probes and scoring conformance (all re-run below with exact
outputs). **One concrete defect found and fixed on this helper branch:**
`tools/gameplay/fix12a_agent28_abort_callback_audit.py` failed **44/45
(exit 1)** on the merged final tree because its `gameover_callbacks_shared_completion`
check still required the fix12a-slice 5-argument `CS_Battle_GameOver` call;
fix12b F5 merged the 6-argument call with distinct `OnFailed` (`on_done`).
**One integration gap left for the owner (non-behavioral):** fix12b's final
tip `2d999c83` (duplicate-`DG_TEST` guard + corrected `reports/tasks/fix12b.md`)
is not merged; the final tree carries the older `40c8da8b` report and no
`tools/gameplay/check_duplicate_dg_tests.py`. I verified the final tree has
0 duplicate `DG_TEST` names (459 distinct / 143 files) and the guard extracted
from `2d999c83` passes on the final tree. No fake passes or placeholders were
found; all owner-claimed hashes were reproduced exactly.

Full structured results: `reports/evidence/fix12/agent-6/verify_summary_a6.json`.

## Findings

### A6-FIX12-1 (FIXED on helper branch) — a28 abort-callback audit regressed on merged tree

- On `af2ddd78`, `python tools\gameplay\fix12a_agent28_abort_callback_audit.py`
  printed `44/45 checks passed` and exited 1:
  `[FAIL] gameover_callbacks_shared_completion: complete=on_done aborted=on_done (Kismet all callbacks -> @508)`.
- Root cause: `src/gameplay/main_game_session.cpp:3095` (fix12b F5 a21 OnFailed
  routing, `1ea063f7`) calls
  `ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{}, on_done, on_done)`
  (6 args, distinct OnFailed `@384 → @407 → shared @508`), while the audit
  check at `tools/gameplay/fix12a_agent28_abort_callback_audit.py:470`
  required `len(a) == 5`. This matches the risk agent-31 flagged in `#fix12`
  at 11:11:51Z; a47's 45/45 evidence was measured on fix12a's `c3eaa84a`
  before fix12b merged.
- Fix: accept 5 args (legacy fix12a slice: no `on_failed`, runner fallback)
  **or** 6 args with `a[5] == "on_done"` (merged final), never another
  handler; detail now reports `failed=` and `argc=`; classification text
  updated to `abort/complete/failed=shared @508 completion block`. Added
  `tests/parity/test_fix12a_agent28_abort_callback_audit_final.py` (3 tests:
  real tree 45/45 with 6-arg GameOver, wrong `OnFailed=ScriptDone{}` rejected
  with exit 1, 5-arg legacy shape still accepted).
- Evidence: `reports/evidence/fix12/agent-6/a28_abort_audit_final_a6.json`
  (45/45, check detail `complete=on_done aborted=on_done failed=on_done
  (Kismet all callbacks -> @508; argc=6)`).

### A6-FIX12-2 (OPEN for owner, docs/tooling only) — fix12b final tip `2d999c83` not merged

- `git merge-base --is-ancestor origin/agent-13/fix12b af2ddd78` → false.
  The owner merged fix12b at `40c8da8b` and manually dropped the duplicate F5
  test in `8f8587f4`; `reports/tasks/fix12b.md` on the final tree is
  byte-identical to the `40c8da8b` version (contains the stale claim that
  `40c8da8b` builds cleanly and lacks a45/a42's `IsLevelUpOnly` exe-evidence
  correction, a44's F5 audit static-list limitation and the pre-existing
  `ShowLevelUp`/`ShowGrowthScreen`/generated-data residuals). File
  `tools/gameplay/check_duplicate_dg_tests.py` from `2d999c83` is also absent.
- Independent check on final tree: my own scan found **459 `DG_TEST` names,
  459 distinct, 0 duplicates** across 143 test files, so this is not a
  behavior/build issue. The guard extracted from `2d999c83` (`git show
  2d999c83:tools/gameplay/check_duplicate_dg_tests.py`) run with
  `--repo-root C:\dgps4-a6\work\wt_fix12_a6 --json` reports `ok: true,
  459/459 distinct`. Recommendation: owner cherry-picks the guard tool +
  corrected `fix12b.md` from `2d999c83` (do **not** take `e3bfee98`'s
  `docs/parity_playthrough.md` row, which is superseded by the final
  refreshed row).

### A6-FIX12-3 (documented environment prerequisite) — parity suite needs capstone/pefile when original exe is cached

- On this bare RDP after fetching `C:\dgps4-cache\original` but before
  installing `capstone`/`pefile`, `python -m unittest discover -s tests\parity
  -p "test_*.py"` ran **407 tests with 1 failure**:
  `test_fix12_agent40_retry_writers_probe.test_full_exe_check_when_original_available`
  (generated probe `writer_scan=SKIPPED / No module named 'capstone'` vs the
  committed reference `available=True`, so canonical sha differs).
- After `python -m pip install capstone pefile` (capstone metadata 5.0.9,
  `capstone.__version__ == 5.0.7`, pefile 2024.8.26), the owner tree gives
  **407 tests OK (skipped=4)** and this helper branch gives **410 tests OK
  (skipped=4)**. The owner's "407 OK" claim is reproducible once these two
  packages are installed; it should be recorded as a verification
  prerequisite alongside the original-exe cache.

### Verified-correct items (no defect found)

- Fresh clean cmake configure (`-G Ninja -DCMAKE_BUILD_TYPE=Release
  -DCMAKE_CXX_COMPILER=g++`, g++ 14.2.0, CMake 3.31.6, Python 3.12.10) and
  `cmake --build work\build-fix12-a6 -j 8`: exit 0, 673 targets, all targets
  linked. `ctest --test-dir work\build-fix12-a6 --output-on-failure -j 8`:
  **205/205 passed** (17.20 s). `dg_gameplay_session_tests.exe`: **69/69
  tests passed, 0 failed checks**.
- Pin consistency: `python tools\parity\fix12_pin_consistency_audit.py
  --repo-root . --build-dir work\build-fix12-a6` → `verdict=PASS`, **40 pins
  checked, 0 stale/missing**, 3 artifacts OK, 10 advisory legacy literals
  outside refreshed files. Running the same tool **with `--refresh`** on the
  detached final tree left `git status --porcelain` **empty**, proving the
  "single pin regeneration" is idempotent/consistent on `af2ddd78`.
- Committed artifact hashes all match the owner report exactly:
  `analysis/gameplay/r15_full_round_trace.txt` 37,580 B sha256
  `4417b1ab7c413e494a58e9f52f5be95bf6a094f9b80d6d9c3bed40472ee91ec2`;
  `analysis/parity/p20_full_playthrough.trace.jsonl` 106,429 B sha256
  `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`;
  `analysis/parity/p20_trace_golden.json` 2,624 B sha256
  `7e396fa501613d6c7bd70723d2026c204c309f67a7c47ab559c87c05d5f3e107`;
  `analysis/parity/p20_agent21_reference_flow_evidence.json` 7,960 B sha256
  `00012d1fdae07d327da79cf9060c80b3dc6c37619cb7e9d19f3761b8f4906ec5`;
  `analysis/parity/p20_av_cue_table.json` 25,213 B sha256
  `5c38fa85d3e4673ab0ca9f325ae587b1425e187e7822a691fd504bc08efff052`.
- Fresh `dg_playthrough.exe --repo-root . ...` → `ok=1 records=770
  body_records=768 final_tick=2795 final_screen=load
  sha256=a079ce1b...`; `p20_trace_tool.py validate` and `check-golden` PASS;
  `run_parity.py validate` VALID 770 records / 12 screens; determinism
  across committed trace + fresh trace `identical=true`;
  `p20_agent31_acceptance.py run --runs 2` PASS (`identical=True`,
  `['a079ce1b...','a079ce1b...']`); `p20_agent9_host_integration_check.py`
  with `--build-dir` PASS 10/10 `failed=[] skipped=[] gaps=[]`;
  `p20_agent35_acceptance_audit.py` verdict PASS;
  `p20_agent47_scoring_flow_audit.py` 79/79 PASS; reference flow 818 records,
  146,463 B, sha256 `e11f4bbe...`, 63/63 oracle checks, 2 deterministic runs.
- `par03_boundary_audit.py`: boundary 171/171 (178 checks), defect probes
  fixed 7/7, open=0, `BOUNDARY_PASS`. `par03_independent_exe_audit.py` against
  original exe: **216/216 PASS** (candidate_metadata 17/17, cooked_data 93/93,
  defect_anchor 4/4, exe_identity 5/5, fresh_data_hash 24/24,
  instruction_anchor 32/32, rodata 31/31, source_of_truth 10/10).
- Original-exe / decoded-bundle probes re-run on `af2ddd78` with the
  original cache + capstone 5.0.7/pefile/unicorn 2.1.4:
  `fix12_agent6_retry_state_probe.py --exe` PASS (bytes 100/100, calls 17/17,
  jmps 2/2, model 23/23, bundle ok); `fix12a_agent52_polarity_bridge_audit.py`
  42/42 PASS; `fix12_agent53_f2_markfamwon_polarity_audit.py --exe` 36/36
  PASS; `fix12_script_command_spec.py --exe` 81/81 + 7/7 PASS;
  `fix12_condition_default_probe.py --exe` 11/11 + 7/7 PASS;
  `fix12_agent57_overkill_exe_audit.py` PASS; `fix12_agent57_overkill_branch_audit.py`
  on `analysis/gameplay/event_scripts_decoded.json` (3,447,156 B sha
  `4033434e...`) 17/17 PASS; `fix12_agent57_event_id_audit.py` PASS;
  `fix12d_agent49_ending_fade_dedup_exe.py` 22/22 PASS;
  `fix12a_agent19_result_command_audit.py` PASS (1 run, 7 checks, 0
  mismatches, trace hash `84d8b725fc947348`); `fix12_agent6_coin_flow_order_audit.py`
  93/93 PASS; `fix12_agent9_save_load_f2_f7_audit.py --repo-root . --build-dir`
  26/26 PASS skipped=0; `fix12_agent22_retry_open_level_options.py --exe`
  PASS (u16 vectors 10/10); `fix12_agent40_retry_writers_probe.py --exe`
  PASS (named 7/7, bytes 115/115, calls 19/19, pdata 9/9, xrefs 10/10,
  writer scan 10/10); `fix12a_agent56_restart_audit.py --exe` exit 0;
  `fix12_agent36_p16_corpus_anchors.py --exe` exit 0 / pass;
  `fix12_f5_evidence_audit.py` 154/154 PASS; `p07_validate.py --exe` OVERALL
  PASS (vectors 476/476, dossier 30/30, constants 111/111, exe 88/88 +
  14/14).
- Scoring conformance on the final tree harness
  (`dg_p16_agent5_scoring_conformance.exe`):
  `fix12_agent43_cpp_exe_scoring_conformance.py` → **193/193 MATCH**, 5
  documented `add_coin` early-out `rax` register residuals (coin state/flags/
  events identical). Fresh Unicorn emulation
  (`python -X utf8 reports\evidence\fix12\agent43\cpp_probe43.py`) →
  `SUMMARY {'MATCH': 197} total 197`; generated JSON is content-identical to
  the committed `cpp_probe43_results.json` (only CRLF↔LF working-copy diff,
  restored with `git checkout`).
- Honest residuals confirmed as still BLOCKED (not claimed PASS):
  `B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`, PS4 hardware
  0/12; plus Ending_02 `CS_EVENT_100_00` optional follow-up,
  `ShowGrowthScreen` unhandled, `growth_is_level_up_only` no production
  writer, `Delay(5.0)` collapsed to tick 1, HideEnding/SetBGMVolume durations
  not modeled.

## Changes

Branch `agent-6/help-fix12` (round 1 commit `6b9596ee` was merged by the owner;
the branch is now based on the verified owner head `af2ddd78` plus one commit):

- `tools/gameplay/fix12a_agent28_abort_callback_audit.py` — accept 5-arg
  (fix12a slice) or 6-arg with `failed == on_done` (merged fix12b F5) for
  `GameOverState` `CS_Battle_GameOver`; detail includes `failed=` and `argc=`;
  classification text includes failed; docstring updated.
- `tests/parity/test_fix12a_agent28_abort_callback_audit_final.py` (new, 3
  tests) — real-tree 45/45 + 6-arg GameOver site assertions, wrong-OnFailed
  negative control (exit 1, 44/45), 5-arg legacy control.
- `reports/evidence/fix12/agent-6/a28_abort_audit_final_a6.json` — fresh
  45/45 audit JSON on the merged final tree.
- `reports/evidence/fix12/agent-6/verify_summary_a6.json` — structured
  verification ledger (commands, counts, hashes, findings).
- `reports/helpers/fix12-agent-6.md` — appended this round-2 section
  (round-1 report preserved verbatim above).

No C++ source, pins, traces, goldens or original game files were modified;
`fix12_pin_consistency_audit.py` still reports PASS 40/40 on this branch.

## Verification

Environment: fresh RDP `C:\dgps4-a6`, Windows, MinGW g++ 14.2.0, CMake
3.31.6, Ninja, Python 3.12.10; `pip install capstone pefile unicorn` (not
vendored; versions above). Original cache fetched with
`python bin\ps4-fetch.py ensure` (107 files).

Commands run from `C:\dgps4-a6` (build/worktree `work\wt_fix12_a6` checked
out detached at `af2ddd78`; build dir `work\build-fix12-a6`):

```powershell
git worktree add --detach work\wt_fix12_a6 af2ddd78
cmake -S work\wt_fix12_a6 -B work\build-fix12-a6 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++
cmake --build work\build-fix12-a6 -j 8                                # exit 0, 673 targets
ctest --test-dir work\build-fix12-a6 --output-on-failure -j 8         # 205/205 passed (17.20s)
work\build-fix12-a6\bin\dg_gameplay_session_tests.exe                 # 69/69, 0 failed checks
# from work\wt_fix12_a6:
python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir C:\dgps4-a6\work\build-fix12-a6
#   verdict=PASS pins: 40 checked, 0 stale/missing, 3 artifacts OK, 10 advisory legacy
python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir ... --refresh
git status --porcelain                                                # empty (refresh idempotent)
python tools\parity\par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness ...\dg_p16_agent5_scoring_conformance.exe
#   boundary=171/171 pass, defect_probes_fixed=7/7 open=0 verdict=BOUNDARY_PASS
python tools\parity\par03_independent_exe_audit.py --exe <orig exe> --candidate-root . --data-dir analysis\gameplay\extracted\data
#   checks=216 passed=216 failed=0 verdict=PASS
work\build-fix12-a6\bin\dg_playthrough.exe --repo-root . --out ... --trace ... ; p20_trace_tool.py validate/check-golden/determinism
#   ok=1 records=770 body=768 final_tick=2795 final_screen=load sha256=a079ce1b...; determinism identical=true
python tools\parity\p20_agent31_acceptance.py run --runner-cmd '[...dg_playthrough.exe...]' --runs 2  # PASS, identical=True
python tools\parity\p20_agent9_host_integration_check.py --repo . --playthrough-exe ... --boot-harness-exe ...\dg_boot_harness_cli.exe --work-dir ... --build-dir ... --out ...
#   PASS checks=10 failed=[] skipped=[] gaps=[]
python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --build-dir work\build-fix12-a6 ...
#   818 records 146463 bytes sha256=e11f4bbe... runs=2 deterministic=true checks=63 passed
python tools\parity\fix12_agent43_cpp_exe_scoring_conformance.py --probe-results reports\evidence\fix12\agent43\cpp_probe43_results.json --harness ...\dg_p16_agent5_scoring_conformance.exe --out ... --exe <orig exe>
#   summary {'MATCH': 193} register_residuals 5 MISMATCHES: (empty)
python -X utf8 reports\evidence\fix12\agent43\cpp_probe43.py                # SUMMARY {'MATCH': 197} total 197
python -m unittest discover -s tests\parity -p "test_*.py"             # bare RDP w/ exe but no capstone: 407 tests, 1 FAIL (a40 probe writer_scan SKIPPED); after pip capstone pefile: 407 OK (skipped=4)
# on helper branch C:\dgps4-a6\repo after fix + new tests:
python tools\gameplay\fix12a_agent28_abort_callback_audit.py --json reports\evidence\fix12\agent-6\a28_abort_audit_final_a6.json   # 45/45 checks passed, exit 0
python -m unittest tests.parity.test_fix12a_agent28_abort_callback_audit_final -v   # Ran 3 tests OK
python -m unittest discover -s tests\parity -p "test_*.py"             # Ran 410 tests OK (skipped=4)
python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir work\build-fix12-a6   # verdict=PASS pins: 40 checked, 0 stale
```

Additional original-exe probes listed under Findings were all run from
`work\wt_fix12_a6` with `--exe
C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
and passed with counts as quoted there (details in
`reports/evidence/fix12/agent-6/verify_summary_a6.json`).

## Handoff / Next steps

- Owner a20: cherry-pick this round-2 commit (a28 audit fix + 3 tests +
  evidence; no source/pin change) onto `agent-20/fix12` before `validate/done`
  so the committed abort-callback audit exits 0 on the final tree.
- Owner a20 / a13: cherry-pick `2d999c83`'s `tools/gameplay/check_duplicate_dg_tests.py`
  and corrected `reports/tasks/fix12b.md` (A6-FIX12-2); final tree already
  has 459/459 unique `DG_TEST` names and final refreshed docs.
- Verification consumers: install `capstone` and `pefile` (plus `unicorn`
  if re-running the emulation probe) whenever `C:\dgps4-cache\original` is
  populated, otherwise `test_fix12_agent40_retry_writers_probe` fails on
  `writer_scan=SKIPPED`.
- Residual blockers stay truthfully BLOCKED until a live original/PS4 capture
  exists: `B_RUNTIME_CAPTURE`, `B_BP_BYTECODE`, `B_RETRY_OPTION_BYTES`,
  PS4 hardware 0/12.
