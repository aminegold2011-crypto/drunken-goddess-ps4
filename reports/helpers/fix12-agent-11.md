# fix12 — F7 cross-review residuals: decoded ending-effect timeline + Ending_02 suppression (helper agent-11)

## Summary

Helper slice on top of `origin/agent-57/help-fix12` @ `768861d9` (R3: a60 F7 +
a13 r2 + a18 F5 + event-ID 1023 fix). This closes the two F7 residuals raised
by agent-35's review of the a60/a57 F7 addon probe:

1. **Ending_02 no longer receives Ending_01's decoded ending effects.** Under
   `StoryScriptRunner`, `Ending_02` used to apply `CS_Battle_GameOver`'s decoded
   commands (`AchieveEnding(1)`, `ShowEnding(END_HEADING_BAD / END_000 /
   END_000_VOICE)`, `FadeIn(0.5)`, `SetBGMVolume(0.3)`, `HideEnding`), giving
   `achieved=[1,2]` plus a defeat `WB_Ending` overlay while `MemoryScriptRunner`
   yielded `[2]`. The inherited-family sync `CS_Battle_GameOver` call is still
   recorded once (sync call count/trace unchanged), but its decoded effects are
   suppressed for `ending_id != 1`.
2. **Decoded wait boundaries are now on the state-machine clock.** All decoded
   effects used to be applied synchronously in one loop, so `CS_Battle_GameOver`
   fired `ShowEnding` and `HideEnding` (and GameOver completion) in the same
   tick and `WB_Ending` never persisted; `set_bgm_volume` was also dropped.
   `Wait`/`WaitScriptTime`/`WaitMovieTime` (positive seconds) and player-gated
   wait barriers (`WaitNext`, `WaitConfirm`, `WaitChoice`, `WaitEvent`, external
   waits, non-auto dialogue) now accumulate a deterministic delay and queue
   later effects until due; `SetBGMVolume` emits `bgm_volume`.

Result on this tree: `Ending_01` shows `WB_Ending` at tick 1, emits
`bgm_volume 0.30`, keeps `WB_Ending` visible through the 2.0 s wait, and hides
it once at tick 127; `Ending_02` achieves `[2]` with no defeat overlay;
`GameOverState` follows the same clock. Session tests **50/50**, `ctest`
**201/201**, a23 lifecycle probe v2 **F7 6/6 + F5 8/8**, r15 full-round
`589` entries / hash `571eb369dfbe3c52` and p20 playthrough `762` records /
sha256 `1f0bf01b...` are byte-identical to the committed pins; p07
(`OVERALL PASS`) and par03 audits (boundary `171/171`, independent exe
`216/216`) pass on the original shipping exe.

Board note: `main` split `fix12` into slices `fix12a`-`fix12e` + final
integration `fix12` while this slice was in progress. This F7 residual work
maps to **`fix12d` (owner agent-60)** and final integration (owner agent-20).

## Findings

### Defect 1 — Ending_02 ran Ending_01's decoded ending script effects

- `run_ending_family()` invokes `ctx.run_script("CS_Battle_GameOver", false)`
  for both `Ending_01` and `Ending_02`. With `StoryScriptRunner`,
  `SessionContext::apply_script_execution_effects()` replayed every decoded
  output event of that script regardless of the ending id.
- `analysis/gameplay/story_bundle.json` (`cs_battle_gameover`, sha256
  `07185bc0...`) decodes the ordered command stream: export 0 `AchieveEnding`
  (`EndingID=1`), export 4 `ShowEnding` (`T_ENDING_000`, `END_HEADING_BAD`,
  `END_000`, `END_000_VOICE`), export 1 `FadeIn(0.5)`, export 3
  `SetBGMVolume(0.3, Duration 0.3)`, export 18 `CBS_Command_Wait(2.0)`,
  export 5 `WaitNext`, export 2 `HideEnding(0.3, 0.2)` (see
  `reports/evidence/fix12/agent-11/cs_battle_gameover_decoded_a11.txt`).
- `analysis/gameplay/bar_state_machine_recovered.json` (sha256 `16080438...`)
  records `Ending_02` as CDO-only (`Ending ID=2`, `通常勝利`, 2 exports, 0
  functions, no child override) and notes shipped ID 2 is script-driven by
  `CS_EVENT_100_00` (`ShowEnding ID 2`, `T_ENDING_010`); `CS_Battle_GameOver`
  belongs to ID 1 (`END_HEADING_BAD`). Applying its effects to ID 2 is wrong.

### Defect 2 — wait flattening and missing `set_bgm_volume`

- The previous effect loop ignored `wait`/`wait_script_time`/`wait_movie_time`
  and `wait_next`/`wait_confirm`/`wait_choice`/`wait_event`/... events, and
  had no branch for `set_bgm_volume`. For `CS_Battle_GameOver` this collapsed
  `ShowEnding` -> `FadeIn` -> `SetBGMVolume` -> `Wait(2.0)` -> `WaitNext` ->
  `HideEnding` into the same call, so `WB_Ending` was shown and hidden on the
  same tick, and the BGM volume command was silently dropped.
- `StoryScriptRunner` executes the decoded script synchronously and
  auto-advances UI waits using `Options::step_seconds` (default `0.1` s). The
  session replay needs to mirror that deterministic step so post-wait effects
  stay ordered after the wait instead of collapsing on one tick.
- `GameOverState::update` and `BustPlayerState::update` override
  `StateMachine::State::update`; a base `SessionStateBase::update` hook is
  required for the state-machine clock to advance pending effects in those
  states.

## Changes

- `src/gameplay/main_game_session.h` (+39 lines):
  - `PresentationService::set_bgm_volume(double)` virtual default no-op;
    `MemoryPresentationService` override pushes `bgm_volume` with 2-decimal
    formatting.
  - `PendingScriptEffect` record (`due_seconds`, kind, ending keys, voice,
    duration, volume).
  - `SessionContext`: `current_seconds`, `suppress_decoded_ending_script_effects`,
    `pending_script_effects`, `apply_script_effects_due()`.
- `src/gameplay/main_game_session.cpp`:
  - `apply_script_effect()` + `apply_script_effects_due()`: schedule decoded
    effects relative to `current_seconds`; replay due effects in stable due-time
    order. Effective delay for decoded `Wait` with positive seconds adds
    `seconds` and blocks immediate replay; zero/negative is not a barrier.
    `wait_next`/`wait_confirm`/`wait_choice`/`wait_event`/`wait_pick_key_items`/
    `wait_select_glass`/`wait_camera_fade`/`wait_fullscreen_movie` and non-auto
    `dialogue` add `story_runner->options().step_seconds` and block.
  - `set_bgm_volume` decoded event reads numeric `volume`; the presentation sink
    emits `bgm_volume` (e.g. `0.30`). `duration` is carried in the record but
    the session sink has no ramp implementation (see residuals).
  - `run_ending_family()`: set `suppress_decoded_ending_script_effects =
    (ending_id != 1)` around the sync `ctx.run_script("CS_Battle_GameOver",
    false)` call and restore afterwards. `apply_script_execution_effects()`
    consumes/records the execution but skips queuing/applying its decoded
    events when the flag is set and the script is `CS_Battle_GameOver`.
  - Clock/effect flush hooks: `SessionStateBase::handle_event`, new
    `SessionStateBase::update`, `restore_active_context`,
    `begin_gameplay_state`, `MainGameSession::pump` set
    `current_seconds = sm.elapsed()` and call
    `apply_script_execution_effects()` (which flushes due effects).
    `GameOverState::update` and `BustPlayerState::update` call
    `SessionStateBase::update(sm, tick)` first.
  - No `SessionContext::record` rows were added; r15 trace rows/hash and p20
    trace are unchanged.
- `tests/gameplay/test_story_script_runner.cpp` (+191 lines):
  - Revised `fix12_f7_ending_flow_decoded_script_effects_applied_once`:
    `WB_Ending` shown at entry tick and still not hidden at 120 ticks (2.0 s),
    hidden exactly once at tick 127 after `Wait(2.0)` + `WaitNext` step;
    `bgm_volume 0.30` present; order `show < fade < bgm`; stays in
    `Ending_01`; extra pumps/steps are idempotent (counts stay 1).
  - New `fix12_f7_ending_02_story_runner_matches_memory_runner`: sync
    `CS_Battle_GameOver` execution recorded once; `achieved == [2]`; no
    `WB_Ending` show/hide, no `END_HEADING_BAD`/`END_000`/`END_000_VOICE`/
    `camera_fade 0.50`/`bgm_volume`; `WB_Ending_Kari`/`WB_GameOver` shown and
    `WB_Ending_Kari` hidden once; no leak after +130 ticks/pump.
  - New `fix12_f7_gameover_state_decoded_ending_effects_use_clock`: GameOver
    entry runs async `CS_Battle_GameOver` and applies its decoded effects on
    the state-machine clock (`WB_Ending` shown, `HideEnding` 0 at entry and at
    120 ticks, 1 at 127 ticks; all effect counts 1; one execution).
- Evidence under `reports/evidence/fix12/agent-11/`:
  - `ending_timing_probe_a11.txt` (independent tick-by-tick probe; 2,440 B,
    sha256 `12569aef646b40e6252ce03145a10793b0febe51f7cd72db8e42871aba7ddce0`)
  - `fix12_lifecycle_probe_a11.{json,txt}` (unmodified a23 probe v2 from
    `origin/agent-23/help-fix12` @ `b1dd7501`; JSON 30,126 B sha256
    `5b484ed7aaf70daf9db280356efae1ce4d9259db81faa88f0a663b4d73ee76bb`)
  - `cs_battle_gameover_decoded_a11.txt` (4,875 B, sha256
    `5c67a479326f0cfadc97a918f959a411b0172f1559e351eb95e6c4653fc0e24e`)
  - `session_tests_a11.txt`, `ctest_a11.txt`, `full_round_trace_a11.txt`,
    `playthrough_trace_a11.jsonl`, `playthrough_summary_a11.json`,
    `playthrough_run_a11.txt`, `p20_*.txt`, `event_id_audit_a11.txt`,
    `p07_validate_a11.txt`, `par03_boundary_audit_a11.{json,txt}`,
    `par03_independent_exe_audit_a11.{json,txt}`.

## Verification

Build (fresh Release Ninja tree `work/fix12-a11-build`, MinGW g++ 14.2.0,
`CMAKE_BUILD_TYPE=Release`, `DG_BUILD_TESTS=ON`, `DG_CXX_STANDARD=20`):

```powershell
cmake --build work\fix12-a11-build -j 8
# 525/525 objects/links completed; second invocation: "ninja: no work to do."
```

Session tests and full ctest:

```powershell
.\work\fix12-a11-build\bin\dg_gameplay_session_tests.exe
# Summary: 50/50 tests passed, 0 failed checks
# includes fix12_f7_ending_flow_decoded_script_effects_applied_once,
# fix12_f7_ending_02_story_runner_matches_memory_runner,
# fix12_f7_gameover_state_decoded_ending_effects_use_clock,
# fix12_full_round_scenario_executes_decoded_scripts_via_story_runner,
# r15_ending_family_flows
ctest --test-dir work\fix12-a11-build --output-on-failure -j 8
# 100% tests passed, 0 tests failed out of 201 (26.43 s)
```

Independent tick-by-tick probe (`work/fix12-a11-probe/ending_timing_probe.cpp`,
compiled against the build libs):

```powershell
.\work\fix12-a11-probe\ending_timing_probe.exe repo\analysis\gameplay\story_bundle.json
```

- `Ending_01 (StoryScriptRunner)`: tick 1 = `show_widget WB_Ending_Kari`,
  `EndingID=1`, message text, `show_widget WB_Ending`, `Heading=END_HEADING_BAD`,
  `Name=END_000`, `audio END_000_VOICE`, `camera_fade 0.50`,
  `bgm_volume 0.30`, `WB_GameOver`, `hide_widget WB_Ending_Kari`,
  `achieved=[1]`, `top=Ending_01 depth=1`; **tick 127** = `hide_widget WB_Ending`;
  final tick 132 top `Ending_01`, presentation events 13, script_calls 1,
  executions 1.
- `Ending_02 (StoryScriptRunner)`: tick 1 = `show_widget WB_Ending_Kari`,
  `EndingID=2`, `Message=Ending ID 2`, `TextBlock_EndingID=Ending ID 2`,
  `show_widget WB_GameOver`, `hide_widget WB_Ending_Kari`, `achieved=[2]`;
  zero `WB_Ending`/`END_HEADING_BAD`/`END_000`/voice/fade/bgm events; final
  tick 132 top `Ending_02`, presentation events 6, script_calls 1,
  executions 1.
- `GameOver state (StoryScriptRunner)`: tick 1 = `WB_Ending` show/heading/name/
  voice/fade 0.50/bgm 0.30, `WB_GameOver`, `choice_dialog`, `achieved=[1]`;
  **tick 127** = `hide_widget WB_Ending`; presentation events 9, script_calls 1,
  executions 1.

Independent a23 lifecycle probe v2 (source extracted unmodified from
`origin/agent-23/help-fix12` @ `b1dd7501`):

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File work\fix12-a11-probe\run_probe.ps1 `
  -BuildDir work\fix12-a11-build -CandidateRoot repo `
  -OutJson repo\reports\evidence\fix12\agent-11\fix12_lifecycle_probe_a11.json `
  -WorkDir work\fix12-a11-probe\lifecycle
# checks=61 passed=28 failed=33
# f7_ending_01 6/6 PASS (ending_script_once, ending_script_sync,
#   ending_widget_shown, ending_achieves_id_1, ending_wb_gameover_shown_once,
#   ending_no_gameover_state_transition)
# f5_gameover 8/8 PASS
```

All 33 failures are in the out-of-slice F1/F2 scenarios
(`f1_f7_bustboth_t27` 7, `f2_bustbartender_t26` 13,
`f2_bustbartender_t26_fam_already_won` 13: BustBoth coin/restart ordering,
T26 MarkFamWon polarity / WB_CoinFlip gate / WinItemDrop / HideCoinUI sink /
order); this branch does not change F1/F2 logic and is based on a57 R3 before
the F1/F2 union (fix12a / c73d1677). F7/F5 checks are 14/14 PASS.

r15 trace and p20 playthrough pins (unchanged from `768861d9`):

```powershell
.\work\fix12-a11-build\bin\dg_gameplay_session_trace.exe full_round
# ticks=153 hash=571eb369dfbe3c52; 589 trace entries
# LF-normalized sha256=3bc04f8a811676f9653ed9a57244f4aee46f5ec88af384b786862986a5e5818e
# byte-identical to analysis/gameplay/r15_full_round_trace.txt (36,773 B)
# (evidence copy captured via Tee-Object is CRLF 37,366 B raw sha
#  3053ed4e...; LF-normalized equality verified)
.\work\fix12-a11-build\bin\dg_gameplay_session_trace.exe full_round --seed 12345
# ticks=153 hash=0d71289b94f44938
.\work\fix12-a11-build\bin\dg_playthrough.exe --repo-root C:\dgps4-a11\repo `
  --out work\fix12-a11-play --save-dir work\fix12-a11-play\save `
  --trace work\fix12-a11-play\trace.jsonl --summary work\fix12-a11-play\summary.json
# ok=1 records=762 body_records=760 final_tick=2795 final_screen=load
# sha256=1f0bf01b7fbc39bfd44ece7d404c380e2380e86ae2c3cc48d3d27862476c3db6 (105,076 B)
python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
# PASS ... records=762 ... sha256=1f0bf01b...
python tools\parity\p20_trace_tool.py check-golden --trace analysis\parity\p20_full_playthrough.trace.jsonl --golden analysis\parity\p20_trace_golden.json
# PASS golden=p20.full_playthrough ...
python tools\parity\run_parity.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
# VALID ... records=762
python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl
# checks passed: 79/79; RESULT: PASS
python tools\parity\fix12_agent57_event_id_audit.py
# checks=7 passed=7 failed=0 verdict=PASS
```

Original-exe audits (original shipping exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
151,393,064 B; this RDP had no `C:\dgps4-cache\original`, so the exe was copied
uncommitted from agent-31 over Tailscale SSH to `work/originals/...` after
verifying size and sha256; `capstone` 5.0.7 was installed for the independent
audit):

```powershell
cd repo
python tools\gameplay\p07_validate.py --exe C:\dgps4-a11\work\originals\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe
# [data] hashes 5/5 PASS; [vectors] 414/414 PASS units=30;
# [dossier] items 30/30 resolved=18 partial=12 blocked=0 PASS;
# [constants] 111/111 PASS; [exe] 88/88 + data_checks 14/14 PASS; OVERALL PASS
```

par03 tools/vector file taken from `origin/agent-60/par03` @ `d99f2317`
(`work/fix12-a11-probe/`, not committed), run against the local build:

```powershell
python work\fix12-a11-probe\par03_boundary_audit.py `
  --harness C:\dgps4-a11\work\fix12-a11-build\bin\dg_p16_agent5_scoring_conformance.exe `
  --vectors C:\dgps4-a11\work\fix12-a11-probe\par03_boundary_vectors.json `
  --out repo\reports\evidence\fix12\agent-11\par03_boundary_audit_a11.json
# vectors=171 checks=178 boundary=171/171 pass (0 fail)
# defect_probes_fixed=0/7 open=7 verdict=BOUNDARY_PASS_KNOWN_DEFECTS_OPEN
# (known fix03 defects open on this slice: M1 1, M2 1, M3 1, M5 3, M6 1)
python work\fix12-a11-probe\par03_independent_exe_audit.py `
  --exe C:\dgps4-a11\work\originals\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe `
  --candidate-root C:\dgps4-a11\repo --data-dir C:\dgps4-a11\repo\analysis\gameplay\extracted\data `
  --out repo\reports\evidence\fix12\agent-11\par03_independent_exe_audit_a11.json
# checks=216 passed=216 failed=0 verdict=PASS (all groups pass)
```

## Handoff / Next steps

- **Integration:** push this commit on `agent-11/help-fix12` (parent
  `768861d9`). Board split `fix12` into `fix12a`-`fix12e`; this F7 residual
  slice belongs to **`fix12d` owner agent-60** and final integration owner
  **agent-20**. Cherry-pick/merge this commit onto the fix12d/final tree
  alongside a50's WB_GameOver Retry/Title handler (`cf2ca141`), a49 R4 separate
  Show/Hide fades + dedup endings counters (`492fcb4c`), and the F1/F2 union;
  then regenerate r15/p20 pins once on the final tree and re-run the timing
  probe, a23 probe, session tests, ctest, p07 and par03 audits.
- **Residual limitations (explicit, not claimed fixed):**
  - Player-gated UI waits (`WaitNext`, etc.) are a host deterministic
    approximation using `StoryScriptRunner::Options::step_seconds` (0.1 s);
    real original waits for actual player input. On the replay clock starting
    at tick 1 (1/60 s), `Wait(2.0)` (2.0 s) + one 0.1 s step becomes due at
    tick 127. The ordering property (ShowEnding persists across Wait and
    WaitNext, then hides once) is verified; the real-time duration of WaitNext
    is not a game constant.
  - `HideEnding` payload `FadeSeconds=0.3`, `KeepBackSeconds=0.2` and
    `SetBGMVolume` `Duration=0.3` are not modeled by the session presentation
    sink in this slice: widget hide is emitted at the decoded due time and
    `bgm_volume` emits the value `0.30`; no ramp timer is implemented.
  - `run_ending_family` construct-tick trace rows (`Delay(5.0)`), direct
    `AchieveEnding`/`WB_GameOver`/`WB_Ending_Kari` hide remain immediate at the
    construct tick to preserve a23 F7 6/6 and the r15/p20 pins; only decoded
    script post-wait effects are clock-scheduled. GameOver completion flows are
    unchanged.
  - `Ending_02` still records the inherited-family sync `CS_Battle_GameOver`
    call (trace/pin compatibility) while suppressing its decoded effects; the
    true ID 2 script path `CS_EVENT_100_00` (`ShowEnding T_ENDING_010`) is not
    wired in this helper slice.
  - T29 legacy duplicate hooks, WB_GameOver Retry/Title navigation,
    separate Show/Hide fades/dedup counters and F1/F2 fixes are outside this
    slice (fix12a/fix12d/final integration).
  - PS4 console hardware / live-original runtime capture remain **BLOCKED**
    (no PS4 hardware on this host); this report does not claim console PASS.
    F2 double-award remains BLOCKED (`B_BP_BYTECODE`/`B_BUST_BRANCH`/
    `B_RUNTIME_CAPTURE`).
