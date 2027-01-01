# fix12 - F7 cross-review residuals: decoded ending-effect timeline + Ending_02 suppression (helper agent-11)

> Multi-round report: the content below is the earlier F7-residual helper round.
> **Round 4 (final-tree integration preview + independent verification on `agent-11/help-fix12`, 2027-01-01) is appended at the end of this file** — see "Round 4" sections and `reports/evidence/fix12/agent-11/preview-r4/`.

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

---

# fix12 helper agent-11 — Round 4: final-tree integration preview and independent verification

## Summary

Independent helper verification of owner a20's final tree `origin/agent-20/fix12`
@ `af2ddd78`, plus a reviewed integration preview on `agent-11/help-fix12`
(10 commits on top of `af2ddd78`, no changes on top of that base outside the
cherry-picked fixes). The preview integrates verified pending fixes for the
open defects reported by helpers against `af2ddd78`:

1. **IsFamOverkill player-busted `+0x120` gate** (a16 `1dda000e`): `evaluate_victory_coin_reward`
   and `evaluate_overkill` no longer hardcode `playerStatus.byte_0x120 = 0`;
   Live `player_busted`/`byte[+0x120]` is threaded from the session, so a busted
   player no longer gets FamOverkill bonus/victory-coin bonus (host
   `fix12a_agent16_is_fam_overkill_excludes_busted_player` passes; a16 audit
   40/40; independent original-exe probe 16/16).
2. **Retry `ResetProgressForNewGame 0x144e106f0` branch gating** (a49 `33532a05`
   source/tests/tool subset): the shared `handle_wb_gameover_navigation` retry
   handler now applies the recovered `RetrySaveState` transition first and only
   calls `MemoryProgressService::reset_progress_for_new_game()` on the
   `ClearedToNewGame` rebuild or the `Challenge` rebuild, and calls
   `mark_fam_won()` after the Challenge rebuild (`0x144e0ea8a` writes
   `save+0x1b8=1`). Early-return branches (`PendingToken1b0`, `ConsumedContinue`,
   `RestoredLastBattle`, Blocked) preserve baseline/fam_won. a49 exe audit
   72/72 PASS; new regression test `fix12_agent49_retry_branches_preserve_progress_baseline`
   passes; all pins/traces unchanged.
3. **`gameplay_endings_recorded` per-launch delta** (a27 `e38a2aaf`):
   `RuntimeEngineStatus.gameplay_endings_recorded` reports endings recorded by
   the current launch, not a lifetime counter; launch2/launch3 repro now 0/0
   (was 1/1), matching original `AchieveEnding 0x144e051a0` dedup.
4. **a28 abort audit accepts final 6-arg GameOver routing** (a33 `24645d0a` /
   `433895ca`): `fix12a_agent28_abort_callback_audit.py` now 45/45 (was 44/45
   on `af2ddd78` because the final tree routes GameOver with 6 args
   `on_failed=on_done`). This aligns the audit tool only; the runtime code was
   already correct on `af2ddd78` and this is not runtime evidence by itself.
5. **Int32 ending tokens + persist-failure truthfulness** (a14 `5c0b84ec`):
   `SearchRuntime` parses ending tokens as int32 (matching `AchievedEndingIDs`
   int32 array / `AchieveEnding`), and `RuntimeEngine` only reports
   `gameplay_progress_written_back=true` (and `persisted_*` fields) when
   `search_runtime->persist()` actually succeeded; a failed persist fails
   `launch_gameplay` truthfully. Tests added in
   `test_fix12_agent9_saved_progress_bridge.cpp`; a52 bridge audit 42/42.
6. **Pin-audit coverage** (a36): registered a9/a19 saved-progress bridge pin
   literals in `tools/parity/fix12_pin_consistency_audit.py` — **64 checked,
   0 stale/missing** (was 40 checked; 10 advisory legacy literals remain
   informational); 9 audit unit tests OK.
7. **Docs p20 counts** (a27/a13): `docs/parity_playthrough.md` now says
   `770` records = header + `768` body + summary and `event` 596 (was
   769/767/595). Confirmed against the regenerated trace.
8. **Story `compile_story.py --check` EOL fix** (a8 `4dbe1b6f`): the check
   retries schema hashing with LF->CRLF equivalence when the committed schema
   is CRLF, so `python tools/assets/compile_story.py --check` is rc 0
   (`126 scripts, bundle sha256 07185bc0...`) instead of rc 1 EOL mismatch;
   4 new unit tests OK.
9. **fix12b report correction** (a13 `2d999c83`, cherry-picked verbatim with
   author preserved): owner's merged `reports/tasks/fix12b.md` was the stale
   pre-correction version; the corrected report documents that
   `ShowGrowthScreen`/`ShowLevelUp` call `SetLevelUpOnly` (`0x144e65f50`) on a
   helper-resolved widget and `growth_is_level_up_only` must NOT be wired, notes
   the F5 static-list limitation, and records the duplicate-test removal.
10. **Repaired stale lifecycle probe** (a45 `98503b0c`, probe files only):
    the committed probe did not compile against the final headers
    (`initial_lp`, `enter_ending`, `RecordingPresentation`) and asserted the
    pre-a34 inverted result order. The repaired probe compiles via API shims
    and passes **61/61** on the preview tree (f5_gameover 8, f7_ending_01 6,
    f1_f7_bustboth_t27 11, f2_bustbartender_t26 18, fam_already_won 18).

## Changes

Commits added on `agent-11/help-fix12` on top of `af2ddd78`
(`git log --oneline af2ddd78..HEAD`):

- `27edef54` cherry-pick of a16 `1dda000e` — IsFamOverkill player-busted gate
  (`src/gameplay/scoring.cpp/.h`, `src/gameplay/main_game_session.cpp`,
  `src/event_runtime/*`, `src/scoring_ui/*`, `src/ps4_app/runtime_engine.cpp`,
  tests, a16 audit tool/evidence/report).
- `fdaeafa3` cherry-pick of a27 `e38a2aaf` — endings per-launch delta
  (`src/ps4_app/runtime_engine.cpp`, `tests/ps4_app/test_runtime_engine.cpp`).
- `0204d508` cherry-pick of a33 `24645d0a` — a28 audit 6-arg GameOver routing
  (`tools/gameplay/fix12a_agent28_abort_callback_audit.py`).
- `c9ed6d48` cherry-pick of a27 `c9ed6d48` — `docs/parity_playthrough.md`
  counts + `tools/gameplay/check_duplicate_dg_tests.py`.
- `35046824` cherry-pick of a14 `5c0b84ec` — int32 ending tokens + persist
  truthfulness (`src/gameplay/search_runtime.cpp`,
  `src/ps4_app/runtime_engine.cpp`, `tests/ps4_app/test_fix12_agent9_saved_progress_bridge.cpp`,
  `tools/parity/fix12a_agent52_polarity_bridge_audit.py`).
- `6f3b2ec0` — a8 `4dbe1b6f` story EOL fix files
  (`tools/assets/compile_story.py`, `tests/assets/test_compile_story_eol_check.py`,
  `docs/gameplay/story_bundle.md`).
- `e4bcff85` — a36 `tools/parity/fix12_pin_consistency_audit.py` bridge-pin
  registration (+30 lines; 40 -> 64 pins).
- `51dcd4cd` — a49 `33532a05` retry-branch source/test/tool subset
  (`src/gameplay/main_game_session.cpp/.h`, `src/gameplay/saved_progress_bridge.h`,
  `tests/gameplay/test_main_game_session_results.cpp`,
  `tools/parity/fix12_agent49_retry_branch_progress_audit.py`,
  `tools/parity/README.md`). a49's stale-base pin/trace/other-branch rewrites
  were deliberately excluded (verified pins unchanged).
- `0893042d` — a13 `2d999c83` corrected `reports/tasks/fix12b.md` (author
  preserved, verbatim cherry-pick of a13's own report update).
- `10258979` — a45 `98503b0c` repaired `tools/gameplay/fix12_lifecycle_probe/*`
  (probe files only).

Evidence added under `reports/evidence/fix12/agent-11/preview-r4/` (26 files,
including `verification_summary.json`, `ctest_preview_r4.txt`,
`pin_audit_preview_r4.txt`, probe/audit JSONs and the a11 original-exe probe
source `fix12a_agent11_original_exe_overkill_gate_probe.py`). Earlier-round
tracked evidence under `reports/evidence/fix12/agent-11/*` (from a3e4b39f) was
left untouched.

## Verification

Original shipping exe:
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 bytes, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, image base
`0x140000000`.

### Build and tests (preview tree)

- `cmake` Release MinGW build in `C:\dgps4-a11\work\build_a11`:
  `C:\ProgramData\chocolatey\bin\ninja.exe` -> rc 0, all targets linked.
- `ctest --output-on-failure -j 4` -> **205/205 passed** (24.48 s; log
  `preview-r4/ctest_preview_r4.txt`).
- `dg_gameplay_session_tests.exe` -> **71/71** including
  `fix12_agent49_retry_branches_preserve_progress_baseline` and
  `r15_trace_format_and_hash` (log `preview-r4/session_tests_preview_r4.txt`).
- `dg_ps4_runtime_engine_tests.exe` -> PASS; repro prints
  `second launch gameplay_endings_recorded=0` / `third launch ...=0` (was 1/1
  before a27 fix).
- `dg_scoring_tests.exe` 19/19 (includes `fix12a_agent16_is_fam_overkill_excludes_busted_player`),
  `dg_search_runtime_tests.exe` 13/13,
  `dg_fix12_agent9_saved_progress_bridge_tests.exe` all passed,
  `dg_event_runtime_tests.exe` 98 run / 0 failed,
  `dg_p16_agent47_scoring_facade_tests.exe` 8/8,
  `dg_playthrough_tests.exe` 2 run / 0 failed.
- `python -m unittest` targeted parity modules (pin audit, p20 a31/a9/trace/47/21,
  p16_agent38 parity+gates, a36 anchors) -> **165 tests OK (skipped=2)**;
  `tests.parity.test_fix12_pin_consistency_audit` -> 9 tests OK.
- `python tools/assets/compile_story.py --check` ->
  `[compile_story] check OK: 126 scripts, bundle sha256=07185bc0632f4bceee3849624b2385bfb8a5233f96ec7f51a8c7437f9c444e70`
  (was rc 1 with EOL mismatch);
  `python -m unittest tests.assets.test_compile_story_eol_check -v` -> 4 tests OK.
- `python tools/gameplay/check_duplicate_dg_tests.py` ->
  `files_scanned=143 total_tests=462 distinct_names=462 duplicates=0` / `RESULT PASS`.

### Pins and traces (unchanged vs `af2ddd78`)

- `python tools/parity/fix12_pin_consistency_audit.py --build-dir C:\dgps4-a11\work\build_a11`
  -> `verdict=PASS`, r15/p20 trace/p20 golden artifacts OK,
  `pins: 64 checked, 0 stale/missing` (10 advisory legacy literals).
- r15 full-round trace: `598` entries, `153` ticks, hash `84d8b725fc947348`
  (seed 12345 `e8295db5d337a882`).
- p20 full playthrough: `770` records / `768` body, `106,429` bytes, sha256
  `a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77`;
  2 independent `dg_playthrough.exe` runs byte-identical;
  `p20_trace_tool.py validate` PASS and `check-golden` PASS against
  `analysis/parity/p20_trace_golden.json` (2,624 B, sha256
  `7e396fa501613d6c7bd70723d2026c204c309f67a7c47ab559c87c05d5f3e107`).
- p20 reference flow (`p20_agent21_reference_flow/run_reference_flow.py --build-dir ...`):
  records=818, bytes=146463,
  sha256 `e11f4bbe267915424eb89d1c14a4680f7038263a9c75ea1d4ee381728bae0219`,
  runs=2 deterministic, 63 checks passed.
- `p20_agent47_scoring_flow_audit.py` -> 79/79 checks PASS, trace 770 records
  sha256 `a079ce1b...`.
- `p20_agent31_acceptance.py run --runs 2` (no golden, matching owner/a48 usage)
  -> PASS (`runs_completed`, `determinism`, `acceptance_all_runs` all true;
  sha256 `a079ce1b...` x2; cues event 596, save 8, ui 32, input 39, audio 13,
  video 2).
- `p20_agent9_host_integration_check.py` -> PASS checks=10 failed=[] skipped=['linkage'].
- `fix12_agent9_save_load_f2_f7_audit.py` -> 26/26 checks, errors=0.

### Original-exe and independent audits (all PASS on preview tree)

- a11 original-exe overkill gate probe (`preview-r4/fix12a_agent11_original_exe_overkill_gate_probe.py`)
  -> 16/16 checks PASS: `IsFamOverkill 0x144df26b0` tests
  `0x144df273c cmp byte ptr [rdx+0x120], 0` (bytes `80ba2001000000`), rejects
  busted player; bust path `0x144daa3a2 mov byte ptr [rsi+0x120], 1` inside
  `0x144da9b50`; `evaluate_victory_coin_reward 0x144ded2b0` calls
  `IsFamOverkill` at `0x144ded350` and skips overkill bonus to base-only at
  `0x144ded3a1`.
- `fix12a_agent16_overkill_busted_audit.py --exe <orig> --repo . --json` ->
  40 checks passed, 0 failed.
- `fix12_agent49_retry_branch_progress_audit.py --exe <orig> --repo-root .`
  -> 72/72 checks PASS (checks `ResetProgressForNewGame 0x144e106f0` early
  returns at `0x144e10773`/`0x144e1082f`/`0x144e10ca4` before rebuild
  `0x144e10ca9`, Challenge `0x144e0e970` writes `save+0x1b8=1` at `0x144e0ea8a`,
  source branch gating, trace order, header comments).
- `fix12a_agent28_abort_callback_audit.py` -> **45/45 checks passed** (was
  44/45 on `af2ddd78`; log `preview-r4/a28_abort_audit.txt`).
- `par03_boundary_audit.py` -> vectors=171 checks=178 boundary=171/171 pass,
  defect_probes_fixed=7/7 open=0, verdict `BOUNDARY_PASS`.
- `par03_independent_exe_audit.py` -> checks=216 passed=216 failed=0 verdict PASS.
- `p07_validate.py --exe <orig>` -> vectors 476/476, dossier 30/30,
  constants 111/111, exe fingerprints 88/88 + data_checks 14/14 -> **OVERALL PASS**.
- `fix12_condition_default_probe.py --exe <orig>` -> offline 11/11, exe 7/7 PASS.
- `fix12_script_command_spec.py --exe <orig>` -> 81 script checks, 7 exe checks PASS.
- `fix12_agent57_overkill_branch_audit.py` -> PASS (17 checks);
  `fix12_agent57_overkill_exe_audit.py --exe <orig>` -> PASS (8/8);
  `fix12_agent57_event_id_audit.py` -> PASS 7/7.
- `fix12a_agent56_restart_audit.py --exe <orig> --repo . --json` -> 26/26 passed.
- `fix12_agent53_f2_markfamwon_polarity_audit.py --exe <orig>` -> 36/36 checked PASS.
- `fix12a_agent52_polarity_bridge_audit.py` -> 42/42 checked PASS.
- `fix12d_agent49_ending_fade_dedup_exe.py --exe <orig>` -> 22/22 passed.
- `fix12_agent22_retry_open_level_options.py --exe <orig>` -> probe+disasm
  written; `fix12_agent6_retry_state_probe.py --exe <orig>` -> VERDICT PASS,
  bundle_commands_ok=true.
- `fix12_f5_evidence_audit.py` -> TOTAL 154/154 passed, 0 failed, VERDICT PASS.
- `fix12_lifecycle_probe` (a45 probe against preview build) -> **61/61 passed**
  across 5 scenarios (log `preview-r4/lifecycle_probe_a11.json`).

### Truthful residuals / caveats

- **PS4 console / live hardware: BLOCKED.** No PS4 hardware or live original
  runtime capture is available on this host; all PASS statements above are
  host-level verification. Console rows remain PENDING/BLOCKED.
- `reports/tasks/fix12.md` (owner a20's report, not edited by this helper)
  still has stale `ShowGrowthScreen`/`growth_is_level_up_only` wording around
  lines 94 and 209; the corrected technical facts live in a13's
  `reports/tasks/fix12b.md` (now included in this preview via `0893042d`).
  Owner should fix those two lines before final `done fix12`.
- The a28 audit fix (`0204d508`) aligns the audit tool with the already-correct
  final runtime routing; it is not runtime evidence by itself.
- a49's `33532a05` branch contained stale-base pin/trace rewrites and unrelated
  changes; only the source/test/tool fix was taken here, and pin/trace
  invariance was independently re-verified.
- The p16_agent38 corpus remains explicitly synthetic (as documented by a36);
  live original runtime capture for `B_RUNTIME_CAPTURE`/`B_RETRY_OPTION_BYTES`/
  `B_SHOW_GROWTH_LEFT` remains BLOCKED.

## Handoff / Next steps

- **Owner a20 / integrator:** on `agent-20/fix12` @ `af2ddd78`, cherry-pick the
  ten commits from `agent-11/help-fix12` in order (`27edef54`, `fdaeafa3`,
  `0204d508`, `c9ed6d48`, `35046824`, `6f3b2ec0`, `e4bcff85`, `51dcd4cd`,
  `0893042d`, `10258979`) or merge the branch. Rebuild Release, run
  `ctest` (expect 205/205), `tools/parity/fix12_pin_consistency_audit.py
  --build-dir <build>` (expect 64 checked, 0 stale; r15/p20 pins
  `84d8b725fc947348` and `a079ce1b...` unchanged), and
  `tools/gameplay/fix12a_agent28_abort_callback_audit.py` (expect 45/45).
- **Do not** merge a49's full branch wholesale (stale pin rewrites) or a36's
  full branch blindly (it carries p16 corpus changes already handled
  elsewhere); take only the commits listed above.
- **Owner report cleanup:** update `reports/tasks/fix12.md` L94/L209 to point
  to a13's corrected `fix12b.md` (do-not-wire `ShowGrowthScreen` /
  `growth_is_level_up_only`); helper did not edit the owner report.
- **Blocked items for the board:** PS4 hardware acceptance (0/12) and live
  original runtime capture remain BLOCKED; no console PASS is claimed. Final
  `done fix12` should be gated on the owner integrating these verified fixes
  and recording the console blocker truthfully.
- Evidence index: `reports/evidence/fix12/agent-11/preview-r4/verification_summary.json`
  (machine-readable check list + pin values); full logs alongside.
