# fix12 — agent-20 helper: R2-3 bridge integration, independent cross-review and StartSearchMode fix

## Summary

HELPER slice on board task `fix12`, branch `agent-20/help-fix12`: integrate and
independently cross-review agent-49's R2-3 decoded EventScript event bridge
(`1758eedc`) on top of the already-merged helper baseline (owner `e2019bb3` +
agent-22 `bfffe9f8` F6/current_game_level + agent-33 `30310232` OnAborted +
agent-51 `62699dbe` W1 FamOverkill bridge), audit it against the original
shipping exe and decoded scripts, fix any real mismatch, and independently
re-run the fix12 verification matrix.

- Integration merge `accfae15` merges `1758eedc` (a49 R2-3) into `3583d83a`
  (my baseline = `e2019bb3` + a22 + a33 + a51). The merge was clean with no
  conflicts (merge-base `e2019bb3`; a49's commit is the only incoming change).
- **Review defect found and fixed:** `RuntimeGameplayService` set
  `state.search.search_active = true` / `profile.search.in_progress = true`
  for every `start_search_mode` event and discarded the decoded `Win` /
  `EventScene` arguments and the recovered `[0x1f1]` entry guard. The original
  `SearchMode::Start 0x144e200f0` rejects `EventScene=true` (`RejectedArg2`)
  before resolving the subsystem, so `CS_EVENT_000_00` export 29 (EventScene=true)
  was fabricating active search state. Fixed in
  `src/event_runtime/src/event_router.cpp` with a new transient
  `RuntimeSearchCommandState` (`RuntimeState::search_command`) and covered by
  three new tests in `tests/gameplay/test_fix12_agent20_r23_bridge.cpp`
  (ctest `gameplay.fix12_agent20_r23_bridge`, #139).
- **Verification on the merged+fixed tree:** Release build clean; ctest
  **201/201**; `dg_fix12_agent20_r23_bridge_tests` 3/3;
  `dg_story_event_bridge_tests` 4/4; W1 overkill bridge tests PASS; runtime
  engine tests PASS; `full_round` trace unchanged (568 entries, ticks=32, hash
  `aa251774ca587d40`, byte-identical to pre-fix); playthrough `ok=1 records=741
  body_records=739 final_tick=2674 final_screen=load` sha256
  `c3cb6e6180cdb8f03bbc902079ac2948b25ffbf18fe802c9a425116a1df9984a`;
  `p07_validate.py --exe` OVERALL PASS (414/414 vectors, 111/111 constants,
  88/88 fingerprints, 14/14 data checks); par03 boundary audit 171/171
  boundary pass (7 fix03 defect probes still open, out of scope);
  par03 independent exe audit **216/216 PASS**; agent52 generated-literal
  unittest 20 tests OK.
- Console / PS4 hardware execution and live-original capture remain **BLOCKED**
  (host/static evidence only).

## Findings

### 1. Merge composition (verified with `git log` / `git diff`)

`accfae15` parents: `3583d83a` (baseline) and `1758eedc` (a49 R2-3, parent
`e2019bb3`). Incoming a49 changes (16 files):

- `condition_providers.hpp`: transient `RuntimeDialogueState` /
  `RuntimeAudioState` / `RuntimePresentationState` inside `RuntimeState`
  (not part of the r28 save import/export).
- `event_router.hpp/.cpp`: `RuntimeDialogueService`, extended
  `RuntimeAudioService`, new `RuntimePresentationService`, `bind_runtime_services`
  adopting all five runtime services (preserving caller-installed
  dialogue/audio/presentation services and recreating owned ones on rebind),
  `runtime_dialogue()/runtime_audio()/runtime_presentation()` accessors.
- `story_event_bridge.{h,cpp}`: `route_script_events()` replays recorded
  `ScriptExecution.events` through `EventRouter::dispatch()` and returns
  routed/unrouted/kind/category deltas.
- `runtime_engine.{h,cpp}`: `launch_gameplay` routes the 57 session script
  executions through the bridge into the engine's shared `story_state` and
  publishes 11 `gameplay_*` status counters.
- `playthrough.cpp`: routes the scenario executions through a fresh
  `RuntimeState`/`EventRouter` and exports 13 `script_*` summary counters
  (trace body unchanged).
- `trace_harness.cpp`: uses the concrete `RuntimeDialogue/Presentation`
  services instead of recording mocks.
- Tests: `tests/event_runtime/test_event_router.cpp` (+229),
  `tests/gameplay/test_story_event_bridge.cpp` (new, 4 tests),
  `tests/gameplay/CMakeLists.txt`, `tests/ps4_app/test_runtime_engine.cpp`.

### 2. Defect fixed — StartSearchMode ignored original Win/EventScene/[0x1f1] semantics

Original-exe evidence:

- `analysis/rev/p15_agent52_startsearchmode_q3.json` and
  `src/gameplay/native_script_effects.h`: wrapper
  `BCS_ChobiCommand_StartSearchMode 0x144d74b00` reads `cmd+0x98 Win -> arg1`
  and `cmd+0x99 EventScene -> arg2`; ctor `0x144d74ad0` defaults are
  `Win=true, EventScene=false`.
- `src/gameplay/native_script_effects.cpp::start_search_mode` models
  `BCS_SearchModeSubsystem::Start 0x144e200f0`: if `[0x1f1] != 0` return
  `RejectedAlreadyActive`; clear `[0x1f0]`; record `arg1`; if `arg2 != 0`
  return `RejectedArg2` **before** resolving the subsystem; otherwise register
  delegates / initialize runtime (`Started`).
- Decoded payloads (`story_bundle.json`, dumped with the probe described below):
  `CS_EVENT_000_00` exp 29 carries `EventScene=true` (Win omitted -> default
  true; rejected); `CS_EVENT_010_00` exp 28 omits both (Win=true,
  EventScene=false; accepted); `CS_Battle_Win` exp 70 omits both (defaults);
  `CS_Battle_Lose` exp 24 carries `Win=false` (`Start(false,false)`).

Pre-fix behavior in `event_router.cpp`: both `start_search_mode` and
`resume_search_mode` unconditionally did
`state_.search.search_active = true; state_.profile.search.in_progress = true;`.
Consequences: the rejected `CS_EVENT_000_00` export 29 (event-scene transition)
set search active / in-progress; decoded `Win` was discarded; repeated
StartSearchMode requests were never guarded. In the full round the final
`search_active` flag happened to be true anyway because `CS_EVENT_010_00`
started search, so existing tests did not catch it — the state mutation on the
event-scene path and the lost `Win`/guard accounting were wrong.

Fix (`src/event_runtime/include/dg/event_runtime/condition_providers.hpp`,
`src/event_runtime/src/event_router.cpp`):

- New transient `RuntimeSearchCommandState` (`start_requests`, `started`,
  `rejected_already_active`, `rejected_event_scene`, `last_win`,
  `last_event_scene`, `last_outcome`) stored as `RuntimeState::search_command`
  (not in the r28 save mapping).
- `start_search_mode` branch reads `win` (default true) and `event_scene`
  (default false) from the payload, resolves exactly one outcome in original
  order (`search_active` -> `rejected_already_active`; else `event_scene` ->
  `rejected_event_scene`; else set `search_active` / `profile.search.in_progress`
  -> `started`), and keeps `resume_search_mode` as its own independent branch.
- On the full round the four StartSearchMode events now resolve as
  1 started (`CS_EVENT_010_00`), 1 event-scene rejection (`CS_EVENT_000_00`),
  2 already-active rejections (`CS_Battle_Win`, `CS_Battle_Lose`);
  final `search_active`/`profile.search.in_progress` stay true because the
  first accepted Start(false,false) activates search.

### 3. a49 R2-3 cross-review — verified correct (no further defects)

- Payload mapping in `RuntimeDialogue/Audio/Presentation/Save` services
  matches the decoded VM handlers (`src/story/src/vm.cpp`): `show_ending`
  heading_key/name_key/voice_key/image/fade_seconds; `hide_ending`
  fade_seconds/keep_back_seconds; `fade_in`/`fade_out` duration;
  `play_bgm`/`stop_bgm`/`play_se` sound_path; `set_bgm_volume` volume (omitted
  volume does not fabricate a value); `dialogue` text_key/auto; wait_*
  seconds/duration; `achieve_ending` recorded in profile/search state.
- `bind_runtime_services()` service adoption/rebind logic and accessor
  nulling were read and exercised by a49's tests plus the full ctest run.
- Blueprint two-stage events are intentional, not duplicate VM execution:
  `emit_bp_event()` emits the synchronous Execute stage (`latent_resume_ran=false`,
  `add_coin_invoked=false`) and, after the recovered `Delay(0.5)` linkage, the
  completion stage (`latent_resume_ran=true`, `add_coin_invoked=true`)
  (`src/story/src/vm.cpp` lines 1354/1361). `bp_addcoinbattlewin` appears 2x
  per command occurrence: `CS_EVENT_010_00` exp 34 and `CS_Battle_Win` exp 125
  give the 4 `bp_addcoinbattlewin` events in the full round. R2-3 routes them
  as `ui` presentation events only; they do not mutate coin balances, so F1
  coin-flow wiring remains with the F1 owner.
- Minor non-blocking observations for owner (no code change made):
  - `RuntimePresentationService` overwrites `presentation.ending_fade_seconds`
    with `HideEnding.FadeSeconds`; in `CS_Battle_GameOver` both ShowEnding and
    HideEnding carry 0.3 so the observed value is right, but a future script
    with different show/hide fades would lose the ShowEnding fade. A separate
    `ending_hide_fade_seconds` field would be safer if that matters.
  - `RuntimeEngineStatus::gameplay_endings_recorded` counts `achieve_ending`
    events dispatched, not deduplicated new save entries; the save state itself
    dedupes (`profile.achieved_ending_ids`, `search.endings_achieved`).
  - a49's playthrough routing uses a fresh `play_state` not shared with the
    scenario runner's condition state; this is counters-only and keeps the
    trace body unchanged by design.

### 4. Observed merged-tree snapshot and pending pin changes

- `dg_gameplay_session_trace full_round`: 572 stdout lines (568 trace entries),
  34,635 B, ticks=32, hash `aa251774ca587d40` — identical before/after my fix,
  and unchanged by R2-3 (R2-3 is read-only over recorded events).
- Playthrough on merged tree: `ok=1 records=741 body_records=739
  final_tick=2674 final_screen=load`, trace sha256
  `c3cb6e6180cdb8f03bbc902079ac2948b25ffbf18fe802c9a425116a1df9984a`
  (100,998 B summary 2,716 B). Counters: `script_executions=57`,
  `script_commands_executed=1096`, `script_faults=0`,
  `script_events_dispatched=721`, `script_events_routed=369`,
  `script_events_unrouted=0`, `script_events_lifecycle=169`,
  `script_events_control=183`, `script_endings_recorded=1`,
  `script_ending_shows=1`, `script_ending_hides=1`, `script_bgm_plays=7`,
  `script_bgm_stops=3`, `script_se_plays=19`, `script_dialogue_events=85`,
  `script_wait_events=13`.
- W1 on top of a49: 721 events / 369 routed vs a49-alone 715 / 364 (+6 events /
  +5 routed: 2 `show_overkill_bonus`, 4 `tilt_board`); lifecycle 169,
  control 183, typed 369.
- `test_runtime_engine.cpp` still carries a51's pins (hash
  `aa251774ca587d40`, commands 1096) and a49's relational bridge-counter
  asserts; it passes on this merged tree.
- a25 has announced F1+F2 on top of `e2019bb3` with new pins (r15 577 entries /
  `9f4a407c8322093e`, p20 748 records / `96f5f5e8...`), and a15 is integrating
  fix03 (`0aafad13`); final golden/pin refresh by a32/a52 must be done after
  those plus F5 (a21) and F7 (a60) land. My new tests are relational except for
  the four decoded StartSearchMode events' export indexes (29, 28, 70, 24).

## Changes

On `agent-20/help-fix12` (on top of merge `accfae15`):

- `src/event_runtime/include/dg/event_runtime/condition_providers.hpp` —
  add transient `RuntimeSearchCommandState` + `RuntimeState::search_command`
  with original-exe/decoded-script documentation.
- `src/event_runtime/src/event_router.cpp` — implement StartSearchMode
  `win`/`event_scene`/already-active guard outcomes; split `resume_search_mode`
  into its own branch; record `RuntimeSearchCommandState`.
- `tests/gameplay/test_fix12_agent20_r23_bridge.cpp` (new) —
  3 tests: (1) `agent20_start_search_mode_events_match_native_model` collects
  the real decoded StartSearchMode events from the full round, checks raw
  payload properties and compares each routed outcome/state against
  `NativeScriptEffects::start_search_mode(arg1, arg2)` (EventScene rejection,
  defaults accepted, Win=false accepted with arg1 retained, second start
  rejected already-active); (2)
  `agent20_resume_search_mode_is_not_a_start_request`; (3)
  `agent20_merged_full_round_bridge_integration` relational full-round bridge
  invariants (events/routed/typed/lifecycle/control consistency, unrouted=0,
  W1 overkill proof events, ending/audio/dialogue state mirroring, StartSearchMode
  accounting 1 started + 1 event-scene + >=2 already-active).
- `tests/gameplay/CMakeLists.txt` — register target
  `dg_fix12_agent20_r23_bridge_tests` (links `dg_gameplay_session`,
  `dg_event_runtime`, `dg_native_script_effects`) and ctest
  `gameplay.fix12_agent20_r23_bridge`.
- `reports/evidence/fix12/agent20/par03_boundary_audit.json` (sha256
  `cc1f570eb6749bdcaeb077212715257f327948d494d9980a231e5778514c3797`) and
  `par03_independent_exe_audit.json` (sha256
  `4ae9a453e6cf4c0055a9e375b050adf800497723cd346fb8237844e10d06899e`) —
  derived audit outputs from the commands below.
- `reports/helpers/fix12-agent-20.md` — this report.

No original game files, secrets, or iOS artifacts were read or committed. No
changes to `main`, other agents' branches, or ending classes
(`run_ending_family` / `Ending01State` / `Ending02State`) were made (a60 owns F7).

## Verification

All commands run from `C:\dgps4-a20` on Windows with the original exe at
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`).

- Build (`Release` Ninja, ctest enabled, `work\build-fix12-a20`, g++ 14.2):
  `cmake --build work\build-fix12-a20 -j 8` — clean, no warnings in the new
  test after removing unused helpers.
- `ctest --test-dir work\build-fix12-a20 -j 8 --output-on-failure` —
  `100% tests passed, 0 tests failed out of 201` (includes
  `gameplay.fix12_agent20_r23_bridge` #139 PASS and
  `gameplay.story_event_bridge` #138 PASS; also
  `gameplay.fix12_agent51_overkill_bridge` and runtime engine/playthrough
  suites PASS).
- `work\build-fix12-a20\bin\dg_fix12_agent20_r23_bridge_tests.exe` —
  `Summary: 3/3 tests passed, 0 failed checks` (failed checks 0).
- `work\build-fix12-a20\bin\dg_story_event_bridge_tests.exe` —
  `Summary: 4/4 tests passed, 0 failed checks`; printed
  `full-round bridge: executions=57 events=721 routed=369 lifecycle=169 control=183 typed=369 unrouted=0 endings=1 ending_shows=1 ending_hides=1 bgm_plays=7 bgm_stops=3 se_plays=19 dialogue=85 wait=13`.
- `work\build-fix12-a20\bin\dg_fix12_agent51_overkill_bridge_tests.exe` —
  `dg_fix12_agent51_overkill_bridge_tests: PASS`.
- `work\build-fix12-a20\bin\dg_ps4_runtime_engine_tests.exe` —
  `dg_ps4_runtime_engine_tests: PASS`.
- `work\build-fix12-a20\bin\dg_gameplay_session_trace.exe full_round >
  work\trace_merged_a20_after_fix.txt` — 572 lines, 34,635 B, `ticks=32`,
  `hash=aa251774ca587d40`; `Compare-Object` against the pre-fix capture
  (`work\trace_merged_a20.txt`) reports IDENTICAL.
- `work\build-fix12-a20\bin\dg_playthrough.exe --repo-root C:/dgps4-a20/repo
  --out work\a20_play_merged2 --trace work\a20_play_merged2\trace.jsonl
  --summary work\a20_play_merged2\summary.json` —
  `ok=1 records=741 body_records=739 final_tick=2674 final_screen=load
  sha256=c3cb6e6180cdb8f03bbc902079ac2948b25ffbf18fe802c9a425116a1df9984a`;
  summary counters listed in Findings §4.
- `python repo\tools\gameplay\p07_validate.py --exe "<original exe>"` —
  `[data] hashes 5/5 PASS`, `[vectors] 414/414 PASS units=30`,
  `[dossier] items 30/30 ... PASS`, `[constants] 111/111 PASS`,
  `[exe] sha256/size + image_base + fingerprints 88/88 + data_checks 14/14 PASS`,
  `OVERALL PASS` (exit 0).
- `python work\par03_agent60\par03_boundary_audit.py --harness
  work\build-fix12-a20\bin\dg_p16_agent5_scoring_conformance.exe --vectors
  work\par03_agent60\par03_boundary_vectors.json --out
  work\par03_a20_boundary.json` — `vectors=171 checks=178 boundary=171/171 pass
  (0 fail) defect_probes_fixed=0/7 open=7
  verdict=BOUNDARY_PASS_KNOWN_DEFECTS_OPEN` (exit 0). Open probes: M1 (1),
  M2 (1), M3 (1), M5 (3), M6 (1) — these are the known fix03 defects being
  integrated by agent-15 from agent-37's `0aafad13`, not a regression here.
- `python -m pip install capstone` (5.0.7; Python 3.12.10 env lacked the
  module) then `python work\par03_agent60\par03_independent_exe_audit.py --exe
  "<original exe>" --candidate-root C:/dgps4-a20/repo --data-dir
  C:/dgps4-a20/repo/analysis/gameplay/extracted/data --out
  work\par03_a20_independent.json` — `checks=216 passed=216 failed=0
  verdict=PASS` (groups: candidate_metadata 17/17, cooked_data 93/93,
  defect_anchor 4/4, exe_identity 5/5, fresh_data_hash 24/24,
  instruction_anchor 32/32, rodata 31/31, source_of_truth 10/10; exit 0).
- `python -m unittest tests.gameplay.test_p16_agent52_generated_data_literals`
  (cwd `repo`) — `Ran 20 tests ... OK` (exit 0).
- Probe: `work\probe_events.cpp` compiled against the `work\build-fix12-a20`
  libraries (`work\probe_events_full.txt`) enumerated the 57 executions,
  1096 commands, decoded payloads and category/class counts used for the
  review above.
- Console/PS4 hardware run and live-original runtime capture: **BLOCKED**
  (no PS4 console or live game process used; all evidence is host/static).

## Handoff / Next steps

- Owner `agent-31` / integrator: merge or cherry-pick `agent-20/help-fix12`
  (merge `accfae15` + the fix/report commit). My only code touch shared with
  other pending work is `condition_providers.hpp` / `event_router.cpp`
  (additive to a49; no expected conflict with F1/F2/F5/F7/fix03). I did not
  touch `main_game_session.*`, so a60's F7 `SessionContext::run_script`
  `dynamic_cast<StoryScriptRunner*>` hook remains conflict-free.
- Keep a49's R2-3 bridge and my StartSearchMode guard when resolving merges;
  do not revert `RuntimeSearchCommandState` to the unconditional
  `search_active = true` write.
- Pin refresh (a32/a52) after F1/F2 (a25; a4 has also announced F1 — owner
  should coordinate to avoid duplicate F1 work), F5 (a21 unless a18), F7 (a60)
  and fix03 (a15) are merged: recompute r15 trace/golden, p20 records/body
  sha/golden, `test_runtime_engine.cpp` (currently 1096/`aa251774ca587d40`),
  `test_fix12_agent51_overkill_bridge.cpp` and playthrough CLI golden tests.
  Observed snapshot on this branch: r15 568 entries / `aa251774ca587d40`;
  p20 741/739 / `c3cb6e61...`; expected to move again once F2/F5/F7/fix03 land.
- If later script work changes the four StartSearchMode exports used by
  `agent20_start_search_mode_events_match_native_model`
  (`CS_EVENT_000_00` exp 29, `CS_EVENT_010_00` exp 28, `CS_Battle_Win` exp 70,
  `CS_Battle_Lose` exp 24), update that lookup accordingly; the full-round
  integration test itself is relational and needs no count edits.
- Remaining par03 defect probes M1/M2/M3/M5/M6 belong to fix03 (`agent-37`
  `0aafad13`, being integrated by agent-15); after that merge re-run
  `par03_boundary_audit.py` and confirm `defect_probes_fixed=7/7`.
- Console/PS4 verification and live-original capture remain **BLOCKED** in
  this host-only slice; do not claim hardware PASS.
