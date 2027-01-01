# fix12d — F7 residual fix: decoded ending-effect timeline + Ending_02 suppression (helper agent-11)

## Summary

Helper deliverable for **fix12d** (owner agent-60) on branch
`agent-11/help-fix12d`. Base is the required fix12d slice base
`origin/agent-20/fix12` @ `c73d1677` (a57 R3 F3/F4/F5/F7 + F1/F2 union);
the F7 residual patch from `agent-11/help-fix12` @ `853bae1e` was cherry-picked
cleanly onto that base as **`bb4b8fa6`** (no conflicts; the only extra changes
in this follow-up commit are this report and the fix12d evidence files).

It closes the two F7 residuals from agent-35's cross-review of a60/a57 F7
(also flagged by agent-50 in #fix12 at 09:11Z):

1. **Ending_02 no longer receives Ending_01's decoded ending commands.**
   `StoryScriptRunner` used to apply `CS_Battle_GameOver`'s decoded effects to
   `Ending_02`, producing `achieved=[1,2]` plus the defeat `WB_Ending`
   (`END_HEADING_BAD`) overlay while `MemoryScriptRunner` yielded `[2]`. The
   inherited-family sync `CS_Battle_GameOver` call is still recorded once
   (sync call count and trace unchanged), but its decoded effects are
   suppressed for `ending_id != 1`.
2. **Decoded wait boundaries now run on the state-machine clock.**
   `ShowEnding` -> `FadeIn` -> `SetBGMVolume` -> `Wait(2.0)` -> `WaitNext` ->
   `HideEnding` previously all fired in the construct call, so `WB_Ending` was
   shown and hidden on the same tick and `set_bgm_volume` was dropped.
   Wait/script-time/movie-time (positive seconds) and UI wait barriers now
   accumulate a delay and queue later effects; due effects flush from state
   updates/events/pump with `current_seconds = sm.elapsed()`. `SetBGMVolume`
   emits `bgm_volume` 0.30 on the presentation sink. `GameOverState` follows
   the same clock.

Fresh verification on `bb4b8fa6` (c73d1677 + patch):

- Independent a23 lifecycle probe v2: **61/61 PASS** (F1/F2 47/47, F5 8/8,
  F7 6/6) — the F7 fix preserves the full c73d1677 F1/F2 union result.
- `dg_gameplay_session_tests.exe`: **50/52 tests passed, 12 failed checks**;
  all 12 failed checks are the pre-existing stale r15 pin assertions inherited
  from `c73d1677` (they expect the old 576-row/32-tick/`3a80607ffc002bcb`
  trace while the actual c73d1677 trace is 597 rows/153 ticks/`d4693f732f73531a`;
  same stale pins reported by agent-18/agent-45). All F7 tests pass.
- New tick-level timing probe: `Ending_01` keeps `WB_Ending` visible and hides
  it once at tick 127; `Ending_02` achieves `[2]` with no `WB_Ending` events;
  `GameOverState` also hides `WB_Ending` at tick 127.
- `dg_gameplay_session_trace.exe full_round`: 597 entries, 153 ticks, hash
  `d4693f732f73531a` (seed 12345: `d0bde3b8aeb579cc`), identical to the
  independently reported c73d1677 actual — the F7 patch adds no trace rows.
  r15/p20 pin regeneration remains the final integrator's one-time step per the
  fix12 split brief.

Full-tree verification of the same patch on the a57 R3 base (`853bae1e`) is in
`reports/helpers/fix12-agent-11.md` and `reports/evidence/fix12/agent-11/`:
session tests 50/50, ctest 201/201, r15 589/`571eb369dfbe3c52` and p20 762/
`1f0bf01b...` byte-identical, p07 `OVERALL PASS`, par03 boundary 171/171 and
independent exe audit 216/216.

## Findings

### Defect 1 — Ending_02 applied Ending_01's decoded ending effects

- `run_ending_family()` invokes `ctx.run_script("CS_Battle_GameOver", false)`
  for both `Ending_01` and `Ending_02`. With `StoryScriptRunner`,
  `SessionContext::apply_script_execution_effects()` replayed every decoded
  output event regardless of ending id.
- Original data evidence (`analysis/gameplay/story_bundle.json` sha256
  `07185bc0...`, committed copy extracted in
  `reports/evidence/fix12/agent-11/cs_battle_gameover_decoded_a11.txt`):
  `CS_Battle_GameOver` order is export 0 `AchieveEnding(EndingID=1)`, export 4
  `ShowEnding(T_ENDING_000, END_HEADING_BAD, END_000, END_000_VOICE)`, export 1
  `FadeIn(0.5)`, export 3 `SetBGMVolume(0.3, Duration 0.3)`, export 18
  `CBS_Command_Wait(Seconds=2.0)`, export 5 `WaitNext`, export 2
  `HideEnding(FadeSeconds=0.3, KeepBackSeconds=0.2)`.
- `analysis/gameplay/bar_state_machine_recovered.json` (sha256 `16080438...`)
  records `Ending_02` as CDO-only (`Ending ID=2`, `通常勝利`, 2 exports, 0
  functions, no child override); shipped ID 2 flow is `CS_EVENT_100_00`
  (`ShowEnding ID 2`, `T_ENDING_010`). `CS_Battle_GameOver` and
  `END_HEADING_BAD` belong to ID 1. Applying them to ID 2 is a confirmed
  mismatch vs `MemoryScriptRunner` (`achieved=[2]`).

### Defect 2 — wait flattening and missing `set_bgm_volume`

- The previous decoded-effect loop ignored `wait`/`wait_script_time`/
  `wait_movie_time` and `wait_next`/`wait_confirm`/`wait_choice`/`wait_event`/
  external waits, and had no `set_bgm_volume` branch, so `ShowEnding` and
  `HideEnding` fired in the same call, `WB_Ending` never persisted, and BGM
  volume was dropped.
- `StoryScriptRunner` auto-advances player-gated UI waits with
  `Options::step_seconds` (default `0.1` s). The replay timeline mirrors that
  deterministic step so post-wait effects remain ordered after the wait.
- `GameOverState::update` and `BustPlayerState::update` override
  `StateMachine::State::update`; a `SessionStateBase::update` hook is needed so
  the clock advances pending effects in those states.

## Changes

- `src/gameplay/main_game_session.h` (+39 lines relative to c73d1677):
  - `PresentationService::set_bgm_volume(double)` virtual default no-op;
    `MemoryPresentationService` override pushes `bgm_volume` (2 decimals).
  - `PendingScriptEffect` (`due_seconds`, kind, ending keys, voice, duration,
    volume).
  - `SessionContext`: `current_seconds`,
    `suppress_decoded_ending_script_effects`, `pending_script_effects`,
    `apply_script_effects_due()`.
- `src/gameplay/main_game_session.cpp` (+239 changed lines relative to
  c73d1677; auto-merged cleanly with the F1/F2 union including `out_coin_ui`):
  - `apply_script_effect()` + `apply_script_effects_due()`: schedule decoded
    effects relative to `current_seconds`; flush due effects in stable
    due-time order. Positive decoded `wait`/`wait_script_time`/
    `wait_movie_time` add `seconds` and block; zero/negative is not a barrier.
    `wait_next`/`wait_confirm`/`wait_choice`/`wait_event`/
    `wait_pick_key_items`/`wait_select_glass`/`wait_camera_fade`/
    `wait_fullscreen_movie` and non-auto `dialogue` add
    `story_runner->options().step_seconds` and block.
  - `set_bgm_volume` reads numeric `volume` and emits `bgm_volume` (0.30 for
    `CS_Battle_GameOver`); duration is carried in the record (no ramp timer in
    the session sink).
  - `run_ending_family()`: set `suppress_decoded_ending_script_effects =
    (ending_id != 1)` around the sync `ctx.run_script("CS_Battle_GameOver",
    false)` call and restore afterwards. `apply_script_execution_effects()`
    still consumes/records the execution but skips decoded effects for that
    suppressed script.
  - Clock/effect flush hooks: `SessionStateBase::handle_event`, new
    `SessionStateBase::update`, `restore_active_context`,
    `begin_gameplay_state`, `MainGameSession::pump` set
    `current_seconds = sm.elapsed()` and call
    `apply_script_execution_effects()`. `GameOverState::update` and
    `BustPlayerState::update` call `SessionStateBase::update(sm, tick)` first.
  - No `SessionContext::record` rows added; trace rows/hash unchanged.
- `tests/gameplay/test_story_script_runner.cpp` (+191 lines):
  - `fix12_f7_ending_flow_decoded_script_effects_applied_once` revised:
    `WB_Ending` shown at entry, still visible at 120 ticks (2.0 s), hidden once
    at tick 127; `bgm_volume 0.30`; order `show < fade < bgm`; idempotent across
    pumps; stays `Ending_01`.
  - New `fix12_f7_ending_02_story_runner_matches_memory_runner`: sync call
    recorded once, `achieved == [2]`, no `WB_Ending`/`END_HEADING_BAD`/
    `END_000`/`END_000_VOICE`/fade 0.50/bgm volume, `WB_Ending_Kari`/`WB_GameOver`
    shown, no leak after +130 ticks/pump.
  - New `fix12_f7_gameover_state_decoded_ending_effects_use_clock`: GameOver
    entry applies decoded effects on the clock; `HideEnding` 0 at entry and
    120 ticks, 1 at 127 ticks; all effect counts 1; one execution.
- Fix12d evidence under `reports/evidence/fix12d/agent-11/`:
  - `ending_timing_probe.cpp` (4,100 B sha256 `06ccfc48...`) — independent
    tick-level probe source, rerunnable against `story_bundle.json`.
  - `ending_timing_probe_fix12d_a11.txt` (2,440 B sha256 `12569aef...`) —
    output on the fix12d build (byte-identical to the a57 base run).
  - `fix12_lifecycle_probe_fix12d_a11.json` (31,950 B sha256 `69ce2103...`)
    and `.txt` (12,170 B sha256 `0ce4a4ad...`) — unmodified a23 probe v2
    (`origin/agent-23/help-fix12` @ `b1dd7501`), **61/61 PASS**.
  - `session_tests_fix12d_a11.txt` (7,503 B sha256 `2e8ce838...`).
  - `full_round_trace_fix12d_a11.txt` (38,134 B raw sha `b499cc16...`;
    LF-normalized 37,533 B sha `162868c6...`; 597 trace rows).
  - Full a57-base evidence also remains in `reports/evidence/fix12/agent-11/`.

## Verification

Fresh configure/build of the fix12d branch (`agent-11/help-fix12d` @
`bb4b8fa6` on `c73d1677`):

```powershell
cmake -S repo -B work\fix12d-a11-build -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON -DDG_CXX_STANDARD=20
cmake --build work\fix12d-a11-build --target dg_gameplay_session_tests dg_gameplay_session_trace -j 8
# 145-step Ninja target graph built (MinGW g++ 14.2.0); second invocation:
#   ninja: no work to do.
# binaries: dg_gameplay_session_tests.exe 4,116,771 B;
#           dg_gameplay_session_trace.exe 2,787,468 B
```

Session tests:

```powershell
.\work\fix12d-a11-build\bin\dg_gameplay_session_tests.exe
# Summary: 50/52 tests passed, 12 failed checks
```

The 12 failed checks are all stale r15/p20 pins inherited from `c73d1677`
(not F7 failures):

- `test_story_script_runner.cpp:638-640` (`fix12_full_round...`): expected
  ticks 32 / trace 576 / hash `3a80607ffc002bcb`; actual 153 / 597 /
  `d4693f732f73531a` (3 checks).
- `test_main_game_session_scenario.cpp:84-87,103,116,213-214,217`
  (`r15_full_round_scenario_golden`): same 576/32/`3a80607f` and seed-12345
  `4e4b5d9d06901372` pins vs actual 597/153/`d4693f732f73531a` and
  `d0bde3b8aeb579cc` (9 checks).

Passing F7/F5-relevant tests: `fix12_f7_ending_flow_decoded_script_effects_applied_once`,
`fix12_f7_ending_02_story_runner_matches_memory_runner`,
`fix12_f7_gameover_state_decoded_ending_effects_use_clock`,
`r15_ending_family_flows`, and all F1/F2/F3/F4/F5 tests except the stale-pin
full-round checks. Agent-18 and agent-45 independently reported the identical
stale-pin state on `c73d1677` before this patch.

Independent a23 lifecycle probe v2 (unmodified source):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File work\fix12-a11-probe\run_probe.ps1 `
  -BuildDir work\fix12d-a11-build -CandidateRoot repo `
  -OutJson repo\reports\evidence\fix12d\agent-11\fix12_lifecycle_probe_fix12d_a11.json `
  -WorkDir work\fix12-a11-probe\lifecycle-fix12d
# fix12_lifecycle_probe checks=61 passed=61 failed=0
# f5_gameover 8/8 PASS; f7_ending_01 6/6 PASS; F1/F2 47/47 PASS
```

Tick-level timing probe on the fix12d build:

```powershell
.\work\fix12-a11-probe\ending_timing_probe_fix12d.exe repo\analysis\gameplay\story_bundle.json
```

- `Ending_01`: tick 1 `WB_Ending_Kari`, `WB_Ending`, `END_HEADING_BAD`,
  `END_000`, `END_000_VOICE`, `camera_fade 0.50`, `bgm_volume 0.30`,
  `WB_GameOver`, hide `WB_Ending_Kari`, `achieved=[1]`, top `Ending_01`;
  **tick 127** hide `WB_Ending`; final tick 132 top `Ending_01`, events 13,
  script_calls 1, executions 1.
- `Ending_02`: tick 1 `WB_Ending_Kari` `EndingID=2`, `Message=Ending ID 2`,
  `WB_GameOver`, hide `WB_Ending_Kari`, `achieved=[2]`; **no** `WB_Ending`
  show/hide, no `END_HEADING_BAD`/`END_000`/voice/fade/bgm; final tick 132 top
  `Ending_02`, events 6, script_calls 1, executions 1.
- `GameOver state`: tick 1 `WB_Ending`/heading/name/voice/fade 0.50/bgm 0.30,
  `WB_GameOver`, `choice_dialog`, `achieved=[1]`; **tick 127** hide
  `WB_Ending`; events 9, script_calls 1, executions 1.

Full-round trace on the fix12d build:

```powershell
.\work\fix12d-a11-build\bin\dg_gameplay_session_trace.exe full_round
# ticks=153; hash=d4693f732f73531a; 597 trace rows
.\work\fix12d-a11-build\bin\dg_gameplay_session_trace.exe full_round --seed 12345
# ticks=153; hash=d0bde3b8aeb579cc
```

These values are identical to the c73d1677 actuals independently reported by
agent-45 (09:14Z: 153 ticks / 597 trace entries / `d4693f732f73531a`) and
agent-18 (09:18Z: 597 / `d4693f732f73531a`), confirming the F7 patch adds no
trace rows. The committed r15/p20 pins still carry the earlier a57 R3 values on
`c73d1677`; per the fix12 split brief they are regenerated once by the final
integrator after slices merge.

Full verification of the same F7 patch on the a57 R3 base (`853bae1e`,
`reports/helpers/fix12-agent-11.md`): session tests 50/50; ctest 201/201;
r15 `589` / `571eb369dfbe3c52` byte-identical; p20 `762` / `1f0bf01b...`
byte-identical; p07 `--exe` OVERALL PASS; par03 boundary 171/171; independent
exe audit 216/216. Those full-tree runs were not repeated on `c73d1677` here
because only the gameplay test/trace targets were built and `c73d1677` carries
known stale pins ahead of final pin regeneration.

## Handoff / Next steps

- **Owner a60 (fix12d):** branch `agent-11/help-fix12d` contains
  `bb4b8fa6` (clean cherry-pick of `853bae1e` on `c73d1677`) plus this report
  and evidence. Cherry-pick `bb4b8fa6` or merge the branch onto
  `agent-60/fix12d`. No conflicts occurred on `c73d1677`; the only F7d slice
  items still to merge around it are a50's WB_GameOver Retry/Title handler
  (`fd87de64` / `cf2ca141`, still absent on c73d1677: `kGameOverRetry` is only
  handled in `GameOverState`) and a49 R4 separate Show/Hide fades + dedup
  counters (`492fcb4c`); their event-router/playthrough changes do not overlap
  these session files. Then remove T29 legacy hooks per the fix12d brief and
  run the timing + a23 probes after merging.
- **Final integrator a20 (fix12):** after fix12d and the other slices land,
  regenerate trace/golden/p20 pins once on the merged tree (expected r15 trace
  will include the F1/F2 union rows, currently 597/`d4693f732f73531a` before
  additional slices) and re-run the full fresh verification.
- **Residual limitations (explicit, not claimed fixed):**
  - Player-gated UI waits (`WaitNext`, etc.) use the host deterministic
    `StoryScriptRunner::Options::step_seconds` (0.1 s) step; the original waits
    for real player input. Tick 127 = tick 1 (1/60 s) + Wait(2.0 s) + 0.1 s.
    The ordering property is verified; WaitNext has no real-time game constant.
  - `HideEnding` `FadeSeconds=0.3`, `KeepBackSeconds=0.2` and `SetBGMVolume`
    `Duration=0.3` are not modeled by the session sink (hide event at due time;
    `bgm_volume` value 0.30 emitted; no ramp timer).
  - `run_ending_family` construct-tick rows (`Delay(5.0)`) and direct
    `AchieveEnding`/`WB_GameOver`/`WB_Ending_Kari` hide remain immediate at the
    construct tick to preserve a23 F7 6/6 and trace pins; only decoded
    post-wait script effects are clock-scheduled. GameOver completion flows
    are unchanged.
  - `Ending_02` still records the inherited sync `CS_Battle_GameOver` call for
    trace/pin compatibility while suppressing its effects; true ID 2 flow
    `CS_EVENT_100_00` (`T_ENDING_010`) is not wired in this slice.
  - PS4 console / live-original runtime capture remain **BLOCKED** (no PS4
    hardware here); no console PASS is claimed. F2 double-award remains
    BLOCKED (`B_BP_BYTECODE`/`B_BUST_BRANCH`/`B_RUNTIME_CAPTURE`).
