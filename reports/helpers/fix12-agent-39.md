# fix12 — helper agent-39: F7 decoded end-effect fidelity (timed script effects + SetBGMVolume + Ending_02 pin)

## Summary

Helper slice for board task `fix12` (owner agent-31), branch
`agent-39/help-fix12`, base `768861d9` (agent-57 R3: a13 r2 + a60 F7 + a18 F5 +
W1 + event-id collision fix; no new merges). Scope announced on `#fix12`:
**F7 decoded end-effect fidelity** from agent-35's cross-review of agent-60
(`1f013c9d`).

Before this slice, `SessionContext::apply_script_execution_effects()` applied
every decoded effect of a `ScriptExecution` synchronously when the execution
was consumed (right after `run_script`/on `pump()`), ignoring the script's
simulated timeline. In `CS_Battle_GameOver` the decoded `HideEnding` command
comes after `Wait(2.0)` + `WaitNext`; applying it immediately hid `WB_Ending` on
the same tick `ShowEnding` created it, so the ending overlay never stayed
visible for the decoded 2 s, and `SetBGMVolume(0.3, 0.3)` had no session
sink at all.

After this slice:

- `StoryScriptRunner` records a simulated timestamp for every emitted event
  (`ScriptExecution::event_times`), charging latent `Wait` /
  `SetBGMVolume(wait)` / `Fade(wait)` timers by the exact time consumed per VM
  step (`min(step_seconds, timer_remaining)`); host auto-advanced
  `WaitNext`/choices/external waits stay 0 s.
- `SessionContext` applies offset-0 effects at `run_script` time and queues
  later effects (`pending_script_effects`), releasing them on
  `advance_script_effects(dt)` called from the active state's `update` tick
  (base `SessionStateBase::update`, so terminal `Ending_*` states tick it).
  `CS_Battle_GameOver` now yields: `AchieveEnding(1)`, `ShowEnding` (`WB_Ending`,
  `END_HEADING_BAD`, `END_000`, `END_000_VOICE`), `FadeIn(0.5)` and
  `SetBGMVolume(0.3, 0.3)` at t=0; `HideEnding` at t=+2.0 s (tick 120 at 60 Hz).
- `PresentationService::set_bgm_volume(volume, duration)` added (non-pure
  default no-op for other host sinks); `MemoryPresentationService` records
  `set_bgm_volume` detail `"volume/duration"` (`0.30/0.30`).
- Agent-35 gap 1 pinned with a test and docs: the CDO-only dead `Ending_02`
  asset reuses `WB_Ending_Kari` -> `CS_Battle_GameOver`; under
  `StoryScriptRunner` it literally records endings `[1, 2]` and shows the
  `END_000`/`END_HEADING_BAD` overlay (the shipped ending-2 script
  `CS_EVENT_100_00` with `END_010`/`END_010_VOICE` is not invoked).

All host suites and pinned artifacts are unchanged: **ctest 201/201**,
`dg_gameplay_session_tests` **49/49** (was 48/48), r15 full-round trace
**589 / 571eb369dfbe3c52** (seed 12345 `0d71289b94f44938`), p20 playthrough
**762 records / 1f0bf01b...** byte-identical, p07 validate **OVERALL PASS**,
par03 boundary **171/171** (7 known fix03 defect probes open), par03
independent exe audit **216/216 PASS**, a23 probe **F7 6/6 / F5 8/8** (28/61
overall; remaining failures are F1/F2 work owned by other helpers).

Host/static evidence only. **Live-original runtime capture and PS4 console
verification remain BLOCKED/PENDING** on this RDP; no console PASS is claimed.

## Findings

1. **Decoded `CS_Battle_GameOver` timeline (original `story_bundle.json`,
   asset `CBS_EventScript_CS_Battle_GameOver`).** Execution order:
   `Comment` x5, `AchieveEnding(1)`, `ShowEnding(T_ENDING_000,
   END_HEADING_BAD, END_000_VOICE, END_000, FadeSeconds=0.3)`,
   `FadeIn(0.5)`, `SetBGMVolume(Volume=0.3, Duration=0.3)`, `Wait(2.0)`,
   `WaitNext`, `HideEnding(FadeSeconds=0.3, KeepBackSeconds=0.2)`. The VM emits
   9 events; with the new clock `achieve_ending`/`show_ending`/`fade_in`/
   `set_bgm_volume`/`wait` are at t=0 and `wait_next`/`hide_ending` at t=2.0.
   Original handler contract (`analysis/gameplay/eventscript_handler_contract.json`):
   `BCS_ChobiCommand_SetBGMVolume` `0x144d653e0` reads Volume `+0x98`,
   Duration `+0x9c`, Wait `+0xa0` (arms timer only when `Wait && Duration>0`).
2. **Timer-accounting bug found and avoided.** A naive implementation that
   credits `vm.timer_remaining()` on every `WaitingTimer` loop iteration
   double-counts: while the timer counts down at `step_seconds=0.1`, status
   remains `WaitingTimer`, so `Wait(2.0)` would be credited ~21 s. The final
   loop records `remaining_before` before `vm.step(step_seconds)` and credits
   `min(step_seconds, remaining_before)`; the test pins `hide_ending` at
   `2.0` s (tolerance `1e-6`) and the active-state release at tick 120.
3. **Timeline release semantics.** `SessionStateBase::update` now sets
   `current_tick`, calls `ctx_->advance_script_effects(tick.dt)` and then
   dispatches to `update_session(...)`; `BustPlayerState` and `GameOverState`
   were the only overrides and now implement `update_session`. `pump()` still
   only consumes new executions (no dt). Switching away from
   `StoryScriptRunner` or swapping the runner clears pending effects. Offset-0
   effects keep the old synchronous contract so existing tests/outputs
   (`tick 0` visibility before any pump) are unchanged.
4. **Agent-35 cross-review gap 1 (Ending_02) pinned, not papered over.**
   `Ending_02` is CDO-only (2 exports, no functions, Q2). `run_ending_family()`
   runs the shared `WB_Ending_Kari`/`CS_Battle_GameOver` path and then
   `AchieveEnding(2)`. Under the decoded runner the recorded endings are
   therefore `[1, 2]` (script id 1 + widget id 2) and the overlay shows
   `WB_Ending` with `END_HEADING_BAD`/`END_000`/`END_000_VOICE`; the true
   ending-2 script `CS_EVENT_100_00` (`T_ENDING_010`, `END_HEADING_BAD`,
   `END_010`, `END_010_VOICE`, ends with `RetryFromSearchOnRetry`,
   `ShowGrowthScreen(SYS_05BTN_END_020)`) is never invoked by
   `MainGameSession`. New test
   `fix12_f7_ending_02_runner_flow_matches_literal_wb_ending_kari_assets` pins
   this literal asset flow; `docs/gameplay/session_controller.md` section 3.4
   documents it.
5. **Agent-35 residual items explicitly NOT invented here.**
   `show_growth_screen` (`BCS_ChobiCommand_ShowGrowthScreen`, recovered
   semantics `ShowGrowthScreen_0x144d86f30` in
   `analysis/gameplay/scoring_recovered_data.inc`) and
   `retry_from_search_on_retry` are only present in `CS_EVENT_100_00`, which the
   CDO-only Ending_02 state does not run. There is no evidence-backed
   session/`PresentationService` sink for them on the current flow, so no
   mapping was added; they remain open follow-ups (see Handoff).
6. **Scope note on `fade_in`/`fade_out`.** The mapping to
   `PresentationService::start_camera_fade(duration)` is global across all
   decoded scripts (it predates this slice); it now also honors decoded wait
   timing. In the traced `full_round`/playthrough flows no output changes
   (hashes identical), so no pin/golden needed refreshing.
7. **Branch-level residual found while re-running par03 (not F7, pre-existing
   on `768861d9`).** `768861d9` does not contain fix03 (`0aafad13` is not an
   ancestor; `scoring_vectors.json` has 414 vectors, par03 boundary audit shows
   `defect_probes_fixed=0/7 open=7`, M1/M2/M3/M5/M6). The agent-43 direct
   C++-vs-exe conformance tool (`origin/agent-43/help-fix12` `1406a37c`, run on
   its fix03 tree with 476 vectors -> 193/193 MATCH) fails on this tree with
   `KeyError: 'cached_alcohol'` because the pre-fix03 harness output lacks the
   M3 field (see `a43_cpp_exe_differential_attempt_a39.txt`). F7 touches no
   scoring code; merging fix03/a43 remains an owner integration item.

## Changes

- `src/gameplay/story_script_runner.h`: added
  `ScriptExecution::event_times` (`std::vector<double>`, same size as
  `events`, simulated seconds offset per event).
- `src/gameplay/story_script_runner.cpp`: `execute()` now annotates each newly
  emitted event with the simulated clock; `consume_timer()` credits exactly
  `min(step_seconds, timer_remaining_before)` for `WaitingTimer` steps;
  auto-advanced `WaitNext`/`WaitChoice`/external resumes add 0 s.
- `src/gameplay/main_game_session.h`:
  - `PresentationService::set_bgm_volume(double volume, double duration)`
    (non-pure default no-op) + `MemoryPresentationService` override, documented
    with the recovered offsets (`0x144d653e0`, Volume `+0x98`, Duration
    `+0x9c`, Wait `+0xa0`).
  - `SessionContext::PendingScriptEffect`, `pending_script_effects`,
    `script_effect_clock`, `advance_script_effects(double dt_seconds)`.
- `src/gameplay/main_game_session.cpp`:
  - `MemoryPresentationService::set_bgm_volume`: records
    `("set_bgm_volume", "0.30/0.30")`.
  - `SessionContext::apply_script_execution_effects()` reworked: extracts
    mapped effect kinds (`achieve_ending`, `show_ending`, `hide_ending`,
    `fade_in`, `fade_out`, `set_bgm_volume`) into `PendingScriptEffect`; offset
    0 applies synchronously, later offsets queue at `script_effect_clock +
    sim_time` sorted by due time; reentrancy guard and nested-execution
    consumption preserved; pending cleared when the runner changes or is no
    longer a `StoryScriptRunner`.
  - `SessionContext::advance_script_effects(dt)`: advances
    `script_effect_clock` and runs `apply_script_execution_effects()` to
    release due effects in due-time order.
  - `SessionStateBase` (was empty) now implements `update()`:
    sets `current_tick`, calls `advance_script_effects(tick.dt)`, then
    `update_session(sm, tick)`; `BustPlayerState::update` and
    `GameOverState::update` renamed to `update_session` (same bodies).
- `tests/gameplay/test_story_script_runner.cpp`:
  - Updated `fix12_f7_ending_flow_decoded_script_effects_applied_once`:
    asserts `event_times` alignment and timeline (`show_ending` 0 s,
    `wait_next` 2.0 s, `hide_ending` 2.0 s); `set_bgm_volume 0.30/0.30`
    applied at entry while `hide_widget WB_Ending` count is 0; one pending
    effect at due_time 2.0; still 0 hides after 119 total ticks (1.9833 s);
    exactly one hide at tick 120 (2.0 s); event order show < fade < bgm < hide;
    no duplicate effects on later steps/pump; no `to=GameOver` transition.
  - Added `fix12_f7_ending_02_runner_flow_matches_literal_wb_ending_kari_assets`
    (Ending_02 under `StoryScriptRunner`: achieved `[1, 2]`, END_000 overlay,
    hide released after 120 total ticks, state stays `Ending_02`).
- `docs/gameplay/session_controller.md`: section 3.4 updated for
  `ScriptExecution::event_times`, timed queue/release, `set_bgm_volume`, the
  `CS_Battle_GameOver` timeline, and the literal Ending_02 `[1, 2]` behavior;
  line ~502 (T29 register) updated accordingly.
- Evidence committed under `reports/evidence/fix12/agent-39/`:
  `ctest_a39.txt`, `dg_gameplay_session_tests_a39.txt`,
  `dg_story_event_bridge_tests_a39.txt`,
  `dg_ps4_runtime_real_flow_tests_a39.txt`,
  `dg_ps4_runtime_engine_tests_a39.txt`,
  `gameplay_session_trace_full_round_a39.txt`,
  `gameplay_session_trace_seed12345_a39.txt`,
  `gameplay_session_trace_a39.json`, `playthrough_summary_a39.json`,
  `playthrough_info_a39.json`, `p20_trace_checks_a39.txt`,
  `fix12_lifecycle_probe_a39.json`,
  `fix12_condition_default_probe_a39.txt`,
  `fix12_script_command_spec_a39.txt`, `p07_validate_a39.txt`,
  `par03_boundary_audit_a39.json` + `.txt`,
  `par03_independent_exe_audit_a39.json` + `.txt`,
  `a43_cpp_exe_differential_attempt_a39.txt`.

No original game binaries/media were committed; no secrets; only branch
`agent-39/help-fix12` was updated.

## Verification

Build tree `C:\dgps4-a39\work\a39_fix12_build` (Release, Ninja, MinGW g++
14.2.0), `ninja -C work\a39_fix12_build` -> no work to do after final
comment-only header rebuild. Original exe sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, size
151,393,064, image_base `0x140000000`.

| Check | Before (`768861d9`, a57 R3 report) | After (this tree) |
|---|---|---|
| ctest | 201/201 passed | **201/201 passed** (`ctest_a39.txt`, 21.98 s) |
| `dg_gameplay_session_tests.exe` | 48/48 | **49/49, 0 failed** (F7 tests both `OK`) |
| `dg_ps4_runtime_real_flow_tests.exe` | 571eb369dfbe3c52 | **571eb369dfbe3c52**, score 30, telemetry 9/9 |
| `dg_ps4_runtime_engine_tests.exe` | PASS | **PASS** |
| `dg_story_event_bridge_tests.exe` | 4/4 | **4/4**, full-round bridge executions=57 events=721 routed=369 |
| r15 full_round trace | 589 entries / 571eb369dfbe3c52 | **589 / 571eb369dfbe3c52**, 36,773 B sha256 `3bc04f8a...` (byte-identical `analysis/gameplay/r15_full_round_trace.txt`) |
| r15 full_round seed 12345 | 589 / 0d71289b94f44938 | **589 / 0d71289b94f44938**, 36,773 B sha256 `57faddd0...` |
| p20 playthrough | 762 records / 1f0bf01b... | **762 records / 760 body, final_tick 2795, sha256 `1f0bf01b...`** byte-identical trace (105,076 B) |
| p20 trace/golden/unittest | PASS / 134 OK (2 skipped) | **PASS golden, VALID, 79/79 scoring, 134 OK (2 skipped)** |
| p07_validate --exe | OVERALL PASS | **OVERALL PASS** (data 5/5, vectors 414/414, dossier 30/30, constants 111/111, exe 88/88 + data 14/14) |
| par03 boundary audit | 171/171, defect 0/7 open | **171/171, defect 0/7 open** (same M1/M2/M3/M5/M6 pre-fix03 defects) |
| par03 independent exe audit | 216/216 PASS | **216/216 PASS** (all 8 groups, incl. rodata 31/31) |
| condition probe / script spec | CHECK PASS | **CHECK PASS** (offline 11/11, exe 7/7; spec 81 script + 7 exe checks) |
| a23 lifecycle probe (`b1dd7501`) | a57 copy 20/36; a60 F7 2/6 -> 6/6 | **28/61: F5 8/8, F7 6/6**, F1 4/11, F2 5/18 x2 |
| a43 direct C++-vs-exe | not run on 768861d9 | **blocked on branch**: `KeyError: 'cached_alcohol'` (fix03 not merged; see Finding 7) |

Commands run (from `C:\dgps4-a39` unless noted):

- `ninja -C work\a39_fix12_build`
- `ctest --test-dir work\a39_fix12_build -j 4 --output-on-failure` (rc 0)
- `work\a39_fix12_build\bin\dg_gameplay_session_tests.exe` -> `Summary: 49/49 tests passed, 0 failed checks` (rc 0)
- `work\a39_fix12_build\bin\dg_story_event_bridge_tests.exe` -> `Summary: 4/4 tests passed, 0 failed checks` (rc 0)
- `work\a39_fix12_build\bin\dg_ps4_runtime_real_flow_tests.exe` -> `dg_ps4_runtime_real_flow_tests: all checks passed` (`round_hash=571eb369dfbe3c52 search_result=2 telemetry_coverage=9/9`) (rc 0)
- `work\a39_fix12_build\bin\dg_ps4_runtime_engine_tests.exe` -> `dg_ps4_runtime_engine_tests: PASS` (rc 0)
- `work\a39_fix12_build\bin\dg_gameplay_session_trace.exe full_round` (and `--seed 12345`) captured raw LF bytes via Python subprocess: 36,773 B, hashes above; byte-equal to committed `analysis/gameplay/r15_full_round_trace.txt`
- `work\a39_fix12_build\bin\dg_playthrough.exe --repo-root C:\dgps4-a39\repo --out work\a39_play1_final --trace ...\trace.jsonl --summary ...\summary.json` -> `ok=1 records=762 body_records=760 final_tick=2795 final_screen=load sha256=1f0bf01b...`; counters `script_executions=57 script_dispatches=57 script_commands_executed=1096 script_faults=0 session_entries=589 session_ticks=153 session_states=15 script_ending_shows=1 script_ending_hides=1`
- `python -X utf8 tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl` -> PASS; `check-golden --golden analysis\parity\p20_trace_golden.json` -> PASS; `tools\parity\run_parity.py validate --trace ...` -> VALID; `tools\parity\p20_agent47_scoring_flow_audit.py --trace ...` -> 79/79 PASS; `python -X utf8 -m unittest discover -s tests\parity -p "test_p20*.py"` -> Ran 134 tests, OK (skipped=2)
- `python -X utf8 tools\gameplay\p07_validate.py --exe <original>` -> `OVERALL PASS` (rc 0)
- `python -X utf8 tools\parity\fix12_condition_default_probe.py --repo repo --exe <original> --quiet --check reports\evidence\fix12\agent-49\fix12_condition_default_probe.json` -> `CHECK PASS` (offline_checks=11/11 exe_checks=7/7)
- `python -X utf8 tools\parity\fix12_script_command_spec.py --repo repo --exe <original> --quiet --check reports\evidence\fix12\agent-49\fix12_script_command_spec.json` -> `CHECK PASS`; `PASS: 81 script checks, 7 exe checks`
- par03 audits extracted read-only from `origin/agent-60/par03` `d99f2317` to `work\a39_par03_tools\` (not committed; raw-byte extraction to avoid PowerShell UTF-8 mojibake that initially broke 4 rodata checks):
  - `python -X utf8 work\a39_par03_tools\par03_boundary_audit.py --harness work\a39_fix12_build\bin\dg_p16_agent5_scoring_conformance.exe --vectors work\a39_par03_tools\par03_boundary_vectors.json --out repo\reports\evidence\fix12\agent-39\par03_boundary_audit_a39.json` -> `vectors=171 checks=178 boundary=171/171 pass (0 fail) defect_probes_fixed=0/7 open=7 verdict=BOUNDARY_PASS_KNOWN_DEFECTS_OPEN` (rc 0)
  - `python -X utf8 work\a39_par03_tools\par03_independent_exe_audit.py --exe <original> --candidate-root C:\dgps4-a39\repo --data-dir C:\dgps4-a39\repo\analysis\gameplay\extracted\data --out repo\reports\evidence\fix12\agent-39\par03_independent_exe_audit_a39.json` -> `checks=216 passed=216 failed=0 verdict=PASS` (required `pip install capstone pefile`; rc 0)
  - agent-43 direct conformance: `python -X utf8 work\a39_par03_tools\fix12_agent43_cpp_exe_scoring_conformance.py --probe-results work\a39_par03_tools\cpp_probe43_results.json --harness work\a39_fix12_build\bin\dg_p16_agent5_scoring_conformance.exe --exe <original> --out work\a39_a43_conformance.json` -> rc 1, `KeyError: 'cached_alcohol'` (pre-fix03 harness; logged)
- a23 lifecycle probe from `origin/agent-23/help-fix12` `b1dd7501`:
  `powershell -NoProfile -ExecutionPolicy Bypass -File work\a39_probe_a23\tools\gameplay\fix12_lifecycle_probe\run_probe.ps1 -BuildDir C:\dgps4-a39\work\a39_fix12_build -CandidateRoot C:\dgps4-a39\repo -OutJson C:\dgps4-a39\work\a39_probe_result.json`
  -> `summary {'checks': 61, 'passed': 28, 'failed': 33}`; `f5_gameover 8/8`, `f7_ending_01 6/6` (script once, sync, widget shown, achieves id 1, WB_GameOver once, no GameOver state transition), `f1_f7_bustboth_t27 4/11`, `f2_bustbartender_t26 5/18`, `f2_bustbartender_t26_fam_already_won 5/18` (F1/F2 failures are other helpers' slices, unchanged by this work).

Environment/tooling notes: Python 3.12.10; installed `capstone 5.0.9` and
`pefile 2024.8.26` for the par03 independent exe audit; `git show` extraction
to files must be done as raw bytes (PowerShell pipeline re-encoded UTF-8 source
to mojibake and caused 4 false rodata audit failures before re-extraction).

## Handoff / Next steps

- Owner integration: merge/cherry-pick `agent-39/help-fix12` (six source/doc/
  test files + evidence + this report) onto the fix12 integration branch.
  No golden/pin refresh is required; all existing pins/traces/playthrough
  hashes are byte-identical.
- Open F7/agent-35 residual items to schedule separately (not implemented
  here, no evidence-backed sink yet): `show_growth_screen` ->
  recovered `ShowGrowthScreen_0x144d86f30` presentation, and
  `retry_from_search_on_retry` -> session retry from search; only exercised by
  `CS_EVENT_100_00` (ending 2), which is not invoked by the CDO-only
  `Ending_02` state. A real Ending_02 flow would need the original
  `GA_MainGameState_Ending_02`/`CS_EVENT_100_00` trigger evidence (Q2 remains
  CDO-only/dead on the shipped assets).
- fix03/par03 owner item: `768861d9` still lacks fix03 (`0aafad13`). After
  fix03 is merged, re-run the par03 boundary audit (expect 7/7 defect probes
  fixed) and the agent-43 direct C++-vs-exe tool (expect 193/193 MATCH with 5
  documented add_coin register residuals); those results are not claimed on
  this branch.
- Remaining a23 probe failures (F1 7 checks, F2 13+13 checks) belong to
  agent-23's F1/F2 lifecycle work, not F7; F5 8/8 and F7 6/6 already pass on
  this tree.
- Live-original runtime capture and PS4 console verification of the ending
  overlay timing/visuals remain BLOCKED on this RDP (no live original runtime
  or console attached); repeat the F7 test/playthrough checks on console when
  available.
