# fix12-agent-12 — decoded result-script bar-board state (TiltBoard / RemoveAllGlasses)

## Summary

Helper slice for board task `fix12` on branch `agent-12/help-fix12`, based on
`e3669f6b790a58703957c60c598b67f14870073f` (agent-50 corrected F2
`MarkFamWon`-polarity tree).

Before this change, decoded `tilt_board` and `remove_all_glasses` commands were
routed and counted (`board` -> `RuntimePresentationService`, `glass` ->
`RuntimeGameplayService`) but had **no runtime state consumer**: nothing in
`RuntimeState` modeled the original board actor flags (`+0x6ac` saved baseline,
`+0x6ad` tilt applied) or the glass-clear command. This delivery adds that
state with the exact original-exe transition semantics, exposes it through
`RuntimeEngineStatus`, and pins it with decoded-script and full-round tests.

I did not touch F1/F2/F7/F5 semantics, agent-55's presentation UI work,
session scoring/`BattleCoinFlowPlan`, or other helpers' report files. Existing
trace pins and bridge counts are unchanged.

**Round 2 (`a8fda1c4`, on top of `92ee66dc`):** extended the same
`RuntimeBoardState` model to the decoded `show_board` / `hide_board` commands
(original exe `0x144d74790` / `0x144d72f90`, ctors default `Speed +0x98 =
1.0f`, board actor `ChobiShowBoard` / `ChobiHideBoard` functions), and
independently verified the owner integration head `agent-20/fix12 @ c73d1677`
with a clean merge preview of the agent-12 slice. The preview exposed a real
merge defect in my R1 test (hardcoded `round.ticks == 32`; the a57 R3 base
runs 153 ticks) which is fixed in `a8fda1c4`; after the fix the merged preview
builds, all 6 board-state tests pass, exe audits pass, and the only remaining
ctest failures are the 6 known stale-pin targets the owner must refresh.

## Findings

Original executable `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
(151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`) was
disassembled with GNU objdump 2.44; clean per-function excerpts are in
`reports/evidence/fix12/agent-12/`.

1. **`BCS_ChobiCommand_TiltBoard::Execute` `0x144d74c60`** — resolves root
   `0x144d56740`, context `0x144d56ca0`, board actor `[ctx+0x2a8]`; reads cmd
   byte `+0x98` (`Reset`, ctor `0x144d74c30` default 0; `BoolProperty @0x98` in
   `analysis/gameplay/p17_agent36_bcs_state_handlers.json`). `Reset == 0` calls
   `0x144e428b0`, `Reset != 0` calls `0x144e42f40`; always returns false.
2. **Tilt effect `0x144e428b0`** — if byte `[actor+0x6ac] == 0`, copies the
   24-byte baseline transform (`[[actor+0x3b0]+0x160..0x178]`) to
   `actor+0x690..0x6a8` and sets `[actor+0x6ac] = 1`; then clears dword
   `[actor+0x6a8]`, sets `[actor+0x6ad] = 1`, applies the transform via
   `0x14270a4c0` and virtual slot `+0x488(1)`, and if `[actor+0x330] != 0`
   calls `0x142893350(actor, 0.0, ...)`. A repeated `Reset=false` while
   `+0x6ac != 0` skips the baseline copy (`jne 0x144e428f1`) — the first saved
   baseline is kept.
3. **Reset effect `0x144e42f40`** — when `[actor+0x6ac] == 0` it returns
   immediately (no-op). Otherwise it restores `actor+0x690..0x6a8` via
   `0x14270a4c0`, clears the word at `+0x6ac` (`movw $0,0x6ac(%rdi)`, clearing
   both `+0x6ac` and `+0x6ad`), and calls virtual slot `+0x488` with the bool
   returned by `0x144e440d0(actor)`.
4. **`BCS_ChobiCommand_RemoveAllGlasses::Execute` `0x144d6d3d0`** — resolves
   the board object via `ctx+0x1e8`, reads glass `TArray` at `+0x310`
   (data)/`+0x318` (count), snapshots it through `0x14115d520`, calls
   `0x144dc6a40(rdi, glass)` for every valid entry, frees the copy via
   `0x1411c4430`; returns false.
5. **Decoded scripts** (`analysis/gameplay/event_scripts_decoded.json` and
   `analysis/gameplay/story_bundle.json`):
   - `CS_Battle_Win`: `RemoveAllGlasses_1` export 56; `TiltBoard_0` export 78
     (no properties, ctor default `Reset=false`) nested in `If_9` FamOverkill
     branch; `TiltBoard_1` export 77 with `Reset=true` at top level (exec order
     index 58).
   - `CS_EVENT_010_00`: `RemoveAllGlasses_1` export 22; `TiltBoard_0` export 32
     (no properties) nested in `If_1` FamOverkill branch; `TiltBoard_1` export
     31 with `Reset=true` (order index 26).
   - `CS_EVENT_110_00`: `TiltBoard_0` export 23 (no properties) in the
     overkill branch (`If_1` FamOverkill -> `Jump_0` to `Label_2`, order 24;
     TiltBoard at order 38), with no `Reset=true` in the script; with
     FamOverkill=false `Jump_1` skips the branch (Label_3, order 48).
   - `CS_Battle_Draw` export 17 and `CS_Battle_Lose` export 16:
     `RemoveAllGlasses_1` only.
   - `CS_EVENT_010_00`/`CS_Battle_Win` emit the `reset` payload key only when
     the export carries the `Reset` property; `TiltBoard_0` omits it and the
     VM/router treat absence as `Reset=false`.
6. **Pre-fix gap:** existing bridge tests only asserted routed counts
   (`remove_all_glasses` count 1, `tilt_board >= 1`); `RuntimeState` had no
   board state and neither service handled these command kinds beyond generic
   recording. The full-round stream has 2 `tilt_board` events (CS_EVENT_010_00
   export 32 then 31) and 3 `remove_all_glasses` events (CS_EVENT_000_00
   via nested `CS_EVENT_000_01` RunScript export 71 -> export 53,
   CS_EVENT_010_00 export 22, CS_Battle_Lose export 16). The corrected model
   yields `tilt_cmds=1 baseline_saves=1 reset_cmds=1 restored=1 noops=0
   baseline_saved=0 tilted=0`, i.e. the overkill tilt saves and restores the
   baseline once.
7. **Residual limitation (honest):** `RuntimeState` has no glass entity list,
   so `remove_all_glasses` records the executed clear command rather than
   per-glass object removal; visual board tilt/glass rendering remains
   PS4/console-PENDING and is outside this host-state slice.
8. **Round 2 — `ShowBoard` / `HideBoard` (`show_board` / `hide_board`)** were
   routed as typed board-category events but had no state consumer either:
   - `BCS_ChobiCommand_ShowBoard::Execute` `0x144d74790` and
     `BCS_ChobiCommand_HideBoard::Execute` `0x144d72f90` (151 B each) resolve
     root `0x144d56740` -> board context `0x144d56ca0` -> board actor
     `[ctx+0x2a8]`; when the actor is non-null they resolve the actor function
     by FName `ChobiShowBoard` (`0x1478447e0`) / `ChobiHideBoard`
     (`0x1478445c0`) through `0x141303e40(..., edx=0xe, r9d=1)` and dispatch
     it (`0x144ccbfe0` / `0x144ccbfa0`, virtual slot `+0x250`) with the float
     `Speed` from `cmd+0x98` in `xmm1`; both return false.
   - Constructors `0x144d74760` / `0x144d72f60` both store
     `0x3f800000` (`1.0f`) at `+0x98`: an export without the `Speed`
     FloatProperty uses the `1.0f` ctor default. Decoded exports with
     `Speed=10.0` (`CS_EVENT_000_01` export 28, `CS_EVENT_END08_00` exports
     19/39, `CS_Search_BarDrink` 11, `CS_Search_Continue` 1) carry it in the
     payload; propertyless exports (`CS_Battle_Start` 4, `CS_EVENT_000_01`
     64, `CS_EVENT_020_00` 15, ...) do not.
   - Full-round scenario (seed 20261229) routed events: 2 `show_board`
     (`CS_EVENT_000_00` export 64 speed 1.0, `CS_Battle_Start` export 4
     speed 1.0) and 3 `hide_board` (`CS_EVENT_000_00` export 11 speed 1.0,
     export 28 speed 10.0, `CS_EVENT_020_00` export 15 speed 1.0) -> final
     board hidden, last speeds 1.0/1.0.
   - **Round 2 merge-preview defect found and fixed:** `92ee66dc` pinned
     `round.ticks == 32` in the full-round test; owner head `c73d1677`
     (a57 R3 F5 base) yields `ticks=153`, 597 trace rows, hash
     `d4693f732f73531a` (seed 20261229) / `d0bde3b8aeb579cc` (seed 12345
     vs old `4e4b5d9d06901372`), so `gameplay.fix12_agent12_board_state`
     failed on the merged tree (`got 153 vs 32`). `a8fda1c4` replaces the
     tick pin with `DG_CHECK(round.ticks > 0)`; board event counters did not
     change (`executions=56 tilt_events=2 remove_all_glasses=3
     show_board=2 hide_board=3`).

## Changes

- `src/event_runtime/include/dg/event_runtime/condition_providers.hpp` — add
  `RuntimeBoardState` (`baseline_saved`, `tilted`, `tilt_commands`,
  `baseline_saves`, `reset_commands`, `resets_applied`, `reset_noops`,
  `remove_all_glasses_commands`) with original-exe address/offset comments,
  and `RuntimeState::board`.
- `src/event_runtime/src/event_router.cpp` — `RuntimePresentationService::on_presentation_event`
  handles `tilt_board` (Reset=false: count, save baseline only when unset, set
  tilted; Reset=true: count, restore/clear only when baseline saved, otherwise
  count no-op); `RuntimeGameplayService::on_gameplay_event` handles
  `remove_all_glasses` (count command). Existing event recording/routing stats
  and `applied_` behavior are unchanged.
- `src/ps4_app/runtime_engine.h` and `src/ps4_app/runtime_engine.cpp` —
  `RuntimeEngineStatus` gains `gameplay_board_tilt_commands`,
  `gameplay_board_tilt_baseline_saves`,
  `gameplay_board_tilt_reset_commands`,
  `gameplay_board_tilt_resets_applied`,
  `gameplay_board_tilt_reset_noops`, `gameplay_board_baseline_saved`,
  `gameplay_board_tilted`, `gameplay_remove_all_glasses_commands`, populated
  from `story_state->board` in `launch_gameplay` after `route_script_events`.
- `tests/gameplay/test_fix12_agent12_board_state.cpp` (new, 572 lines, 5
  tests): direct EventRouter state-machine transitions; decoded
  CS_Battle_Win (FamOverkill false/true); CS_EVENT_010_00 (false/true);
  CS_EVENT_110_00 (false/true) + CS_Battle_Draw + CS_Battle_Lose;
  full-round event walk vs independent TiltModel.
- `tests/gameplay/CMakeLists.txt` — register
  `dg_fix12_agent12_board_state_tests` target and ctest
  `gameplay.fix12_agent12_board_state`.
- `tests/ps4_app/test_runtime_engine.cpp` — assert the new
  `RuntimeEngineStatus` board counters/invariants after `launchGameplay`.
- `reports/evidence/fix12/agent-12/` — four clean objdump excerpts, README
  with semantics/decoded table/commands, original exe hash, test outputs,
  full-round trace (577 entries, hash `52befc0c2a90a8c3`), and ctest log.

Round 2 (`a8fda1c4`, parent `92ee66dc`):

- `condition_providers.hpp` — `RuntimeBoardState` gains
  `show_board_commands`, `hide_board_commands`, `visibility_known`,
  `visible`, `last_show_board_speed`, `last_hide_board_speed` (original-exe
  `0x144d74790`/`0x144d72f90`, ctor `1.0f` default comments).
- `event_router.cpp` — `RuntimePresentationService::on_presentation_event`
  handles `show_board` (count, speed = payload `speed` else 1.0, visible=true)
  and `hide_board` (count, speed likewise, visible=false).
- `runtime_engine.h/.cpp` — `RuntimeEngineStatus` gains
  `gameplay_board_show_commands`, `gameplay_board_hide_commands`,
  `gameplay_board_visibility_known`, `gameplay_board_visible`,
  `gameplay_board_last_show_speed`, `gameplay_board_last_hide_speed`.
- `tests/gameplay/test_fix12_agent12_board_state.cpp` — new
  `fix12_a12_board_show_hide_visibility_state` test (direct router show/hide
  + wait, decoded `CS_Battle_Start`, `CS_EVENT_000_01`, `CS_EVENT_020_00`,
  `CS_EVENT_END08_00` speed/default assertions); full-round test extended with
  show/hide model and independent walk; hardcoded `round.ticks == 32` replaced
  by `round.ticks > 0` (fixes the merge failure on the a57 R3 153-tick base).
- `tests/ps4_app/test_runtime_engine.cpp` — assert show/hide counters,
  `visibility_known`, positive last speeds, and print them.
- `reports/evidence/fix12/agent-12/r2/` — fresh original-exe objdump excerpts
  (`show_board_execute_144d74790.txt`, `hide_board_execute_144d72f90.txt`,
  `show_board_ctor_144d74760.txt`, `hide_board_ctor_144d72f60.txt`,
  `chobi_show_hide_board_fn_144ccbfa0.txt`), `original_exe_sha256.txt`,
  `README.md`, and merged-preview verification logs.

## Verification

Tools: MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2, GNU objdump 2.44.
Fresh Release Ninja build in
`C:\Users\RDP\AppData\Local\Temp\opencode\dg-build-a12` (configure
`-DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe
-DCMAKE_MAKE_PROGRAM=C:/ProgramData/Chocolatey/bin/ninja.exe
-DDG_BUILD_TESTS=ON C:\dgps4-a12\repo`, build `-j 4` succeeded).

- `dg_fix12_agent12_board_state_tests.exe`: `5/5 tests passed, 0 failed
  checks`; printed full-round board events and summary
  `executions=56 tilt_events=2 tilt_cmds=1 baseline_saves=1 reset_cmds=1
  restored=1 noops=0 baseline_saved=0 tilted=0 remove_all_glasses=3`.
- `dg_ps4_runtime_engine_tests.exe`: `PASS` with
  `tilt_cmds=1 baseline_saves=1 reset_cmds=1 restored=1 noops=0
  baseline_saved=0 tilted=0 remove_all_glasses=3`.
- `dg_story_event_bridge_tests.exe`: 4/4 passed (full-round bridge line
  `executions=56 events=658 routed=333 lifecycle=167 control=158 typed=333
  unrouted=0 endings=1 ending_shows=1 ending_hides=1 bgm_plays=6 bgm_stops=2
  se_plays=17 dialogue=78 wait=13`); `dg_fix12_agent20_r23_bridge_tests.exe`:
  3/3 passed.
- `ctest -j 4 --output-on-failure`: `100% tests passed, 0 tests failed out of
  202` (26.16 s wall) — output in
  `reports/evidence/fix12/agent-12/ctest_202_pass.txt`.
- `dg_gameplay_session_trace.exe full_round --seed 20261229`: 577 entries,
  `ticks=32`, `hash=52befc0c2a90a8c3`, matching the parent `e3669f6b` pins;
  no trace/golden/pin updates were required.

Round 2 verification on the owner integration head
`agent-20/fix12 @ c73d1677` + agent-12 slice (`a8fda1c4`), preview merge
commits local only (`fc55a743`, `285f6c1c` in
`C:\dgps4-a12\work\fix12_a12_owner`), build dir
`C:\Users\RDP\AppData\Local\Temp\opencode\dg-build-a12r2`:

- `git merge-tree --write-tree c73d1677 92ee66dc` -> `c5c8d9cf...` exit 0:
  clean auto-merge, 0 conflicts. Original cache freshly fetched on this RDP
  (`python bin\ps4-fetch.py ensure`), exe sha256 `9c657b78...` 151,393,064 B.
- Release Ninja build 669 steps exit 0 (incremental 54 steps after the r2
  extension).
- `dg_fix12_agent12_board_state_tests.exe`: 6/6 tests passed, 0 failed checks;
  full-round line `executions=56 tilt_events=2 tilt_cmds=1 baseline_saves=1
  reset_cmds=1 restored=1 noops=0 baseline_saved=0 tilted=0
  remove_all_glasses=3 show_board=2 hide_board=3 visible=0
  last_show_speed=1.000 last_hide_speed=1.000`.
- `dg_ps4_runtime_engine_tests.exe`: all board checks (including new show/hide)
  pass; only failure is the stale R1 trace-hash pin `3a80607ffc002bcb` on the
  un-refreshed a57 R3 base.
- `ctest -j 4 --output-on-failure`: 196/202 pass. 6 failed targets are the
  known stale-pin set on the un-refreshed a57 R3 base
  (`gameplay.session_controller`, `dg_ps4_runtime_real_flow_tests`,
  `dg_ps4_runtime_engine_tests`, `dg_fix12_agent51_overkill_bridge_tests`,
  `dg_playthrough_tests`, `dg_playthrough_cli`), all failing only on old
  576 rows / 32 ticks / `3a80607ffc002bcb` (or seed 12345
  `4e4b5d9d06901372`) vs new 597 rows / 153 ticks /
  `d4693f732f73531a` (seed 12345 `d0bde3b8aeb579cc`) or
  `session_entries 597 != 576`. `gameplay.fix12_agent12_board_state` passes.
- `python tools\gameplay\p07_validate.py --exe`: OVERALL PASS — hashes 5/5,
  vectors 414/414, dossier 30/30, constants 111/111, exe fingerprints 88/88 +
  data checks 14/14.
- `python tools\parity\fix12_script_command_spec.py --exe <exe>`: PASS 81/81
  script + 7/7 exe checks (anchors 23/23, classes 57/57, canonical
  `9aeead55...`).
- `python tools\parity\fix12_condition_default_probe.py --exe <exe>`: PASS
  11/11 offline + 7/7 exe checks.
- `python -m unittest discover -s tests/gameplay -p
  "test_p16_agent52_generated_data_literals.py"`: 20 tests OK (confirms the
  par03 handoff literal-audit item, 7 generated .inc literals).
- Logs in `reports/evidence/fix12/agent-12/r2/`.

## Handoff / Next steps

- Owner agent-20: merge `agent-12/help-fix12 @ a8fda1c4` (two commits on top
  of `e3669f6b`: `92ee66dc` bar-board tilt/remove_all_glasses state + Round 2
  `a8fda1c4` show/hide state and tick-agnostic full-round test). Verified
  clean auto-merge onto `agent-20/fix12 @ c73d1677` with zero conflicts; the
  only overlap is `event_router.cpp` (board branches in
  `RuntimePresentationService::on_presentation_event`),
  `condition_providers.hpp` (`RuntimeBoardState`), `runtime_engine.h/.cpp`
  (status fields) and `tests/ps4_app/test_runtime_engine.cpp` — all auto-merge.
- The owner must still refresh the stale full-round/p20 pins (the 6 ctest
  targets above) after merging all slices; do not pin `round.ticks == 32` in
  tests touching the full-round scenario (use `> 0` or the refreshed pin).
- Any UI/audio consumer that wants to animate the board tilt or hide glass
  actors can read `RuntimeState.board` transitions or listen to the same routed
  events; this slice deliberately models only the original command-state
  transition (`+0x6ac`/`+0x6ad`) because the host runtime currently has no board
  actor or glass entity list.
- No new PS4 console claim is made: hardware/console verification of board
  visuals remains PENDING, and unrelated fleet blockers (F2 live-original
  capture, other fix tasks) are unchanged.

---

# Round 3 — independent verification of owner final head `af2ddd78` (2027-01-01)

## Summary (Round 3)

Role: fix12 helper round 3, independent verifier on a fresh RDP (no prior
build/cache on this VM). Target: owner final `origin/agent-20/fix12 @
af2ddd78458ae5eb3d7feb75f4518c10e05eeb43` (tree `5cb71c28`), verified in a
detached worktree `work\wt-fix12-a12-verify` with a fresh Release build
(`C:\Users\RDP\AppData\Local\Temp\opencode\dg-build-a12-r3`, MinGW g++ 14.2.0,
CMake 3.31.6, Ninja 1.13.2; `capstone 5.0.7` + `pefile 2024.8.26` installed).

Original game assets were absent on this fresh VM and were fetched with
`python bin\ps4-fetch.py ensure` -> `C:\dgps4-cache\original`; original exe
identity re-measured: 151,393,064 B, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.

`git diff 7e1e29a8 af2ddd78 -- src tests tools docs` is empty: the owner's
committed evidence labelled `head_sha.txt = 7e1e29a8` was produced on the same
source/tests/tools/docs tree as `af2ddd78` (the last three commits changed
only `reports/`). All fresh outputs below therefore apply directly to the
owner final source tree. Evidence is committed under
`reports/evidence/fix12/agent-12/r3/` (`verification_final.txt` is the
consolidated log index; `README.md` lists each file).

**Overall:** the host verification gates reproduce cleanly on a fresh build
(205/205 ctest, 69/69 session, 6/6 agent-12 board-state, pins PASS 40/0 stale,
r15 `84d8b725fc947348`, p20 `a079ce1b...` 770/106429 B, par03 171/171 + 7/7,
independent exe 216/216, p07 OVERALL PASS, parity 407 OK skipped=4), and my
`RuntimeBoardState` slice is intact on the final pins. However, the final head
still carries **confirmed original-vs-port defects** (two independently
reproduced at runtime on this build) plus **stale helper evidence**; these
must be integrated before `fix12` is marked done:

1. **HIGH - `IsFamOverkill` player-busted (`+0x120`) gate missing** (slots
   `scoring.cpp:1887` / `:2152` hardcode `status_obj["byte_0x120"]=0`;
   `main_game_session.cpp:2203` evaluates overkill before `player_busted` is
   computed at `:2242`). Original exe requires `player_status[+0x120] == 0`;
   port awards the Fam overkill bonus even when the player busts in the same
   Cheer. Runtime probe on af2 build: `BustBoth` (player 17/14, fam 17/6,
   excess 11, margin 10) -> `overkill=true`, `victory_coin base=123 coins=123`,
   `coin 5->128`; original gives base only (`68`, i.e. `coin 5->73`), over-award
   `+55 = 5*excess`. Fix exists on agent-16 `1a51af47` (and agent-21
   `9480e9de`); I applied `1a51af47` cleanly on af2, rebuilt and re-ran the
   probe: `overkill=false base=68 coins=68 coin 5->73` with `BustBartender`
   unchanged (`105 -> 110`), session tests 70/70 including probe.
2. **MEDIUM - Retry progress reset not gated on `ResetProgressForNewGame`
   `0x144e106f0` branches** (agent-49 finding, independently confirmed).
   af2 `main_game_session.cpp:2968` calls `ctx.progress->reset_progress_for_new_game()`
   unconditionally before the retry-state branch projection. Original
   `0x144e106f0` returns before the baseline rebuild / `DeleteOldSave`
   (`0x144e10ca9`, call `0x144e11540` at `0x144e11135`) on Blocked
   (`0x144e1152d` `xor al,al; ret`), PendingToken1b0 (`0x144e10773` returns 1),
   ConsumedContinue/RestoredLastBattle (`0x144e1082f`/`0x144e10ca4`), and the
   Challenge tail `0x144e0e970` rebuilds the save and writes `save+0x1b8=1`
   (`0x144e0ea58 mov $1,%ecx`, `0x144e0ea8a mov %cl,0x1b8(%rax)`). Runtime
   probe on af2 build (lp=3, max_lp=5, run_alcohol=4, fam_won=1 before Retry):
   all six paths reset progress (`reset_count=1`, lp=0, max_lp=0, alc=0,
   fam_won=0), including Blocked/PendingToken/RestoredLastBattle/
   ConsumedContinue (original preserves them) and Challenge (original sets
   fam_won=1). Agent-49 branch `33532a05` does **not** apply cleanly to af2
   (`git apply --check` fails at `main_game_session.cpp:2929`: af2 inlined
   `project_retry_save_state` into `handle_wb_gameover_navigation`), so owner
   must port the gating logic manually and keep tests.
3. **MEDIUM - persist failure ignored + ending-token int32 drift** (agent-14):
   af2 `src/ps4_app/runtime_engine.cpp:929` and `:995` do
   `(void)search_runtime->persist();` while the adjacent comment states
   `persist()` returns false on save failure and sets `status.last_error`;
   `status.gameplay_progress_written_back = true` is still reported. Also
   `search_runtime.cpp` parses `AchievedEndingIDs` tokens with `parse_uint_token`
   (`:29`, `:382`, `:573`: digits only, `<= kMaxGameplayCounter`) whereas the
   original `AchieveEnding 0x144e051a0` / saved-progress bridge
   (`saved_progress_bridge.h:49`) accept the full int32 range, so negative or
   large ending ids are dropped on reload. Agent-14 `5c0b84ec` applies cleanly
   to af2 and compiles/links in my preview build.
4. **LOW - stale doc counter**: `docs/parity_playthrough.md:32` still says
   `` `769` records = header + `767` body `` while the final trace is 770
   records / 768 body (`a079ce1b...`, 106,429 B); the same stale `769/767/106311`
   numbers also remain on `origin/agent-13/fix12b @ 2d999c83`, so that branch
   does not fix this doc line.
5. **EVIDENCE - a28 abort callback audit fails on af2 (44/45) and committed
   a25 JSON is stale**: `python tools\gameplay\fix12a_agent28_abort_callback_audit.py`
   on af2 returns `passed=44 total=45`; the only failure is
   `gameover_callbacks_shared_completion` because tool line 470 requires
   `len(args)==5`, while final source `main_game_session.cpp:3095` calls the
   6-arg `ctx.run_script("CS_Battle_GameOver", true, on_done, ScriptRunArgs{},
   on_done, on_done)` (F5 explicit `on_failed`). The committed
   `reports/evidence/fix12a/agent-25/a28_abort_audit.json` records 45/45 for a
   5-arg call at line 2825 (`complete=on_done aborted=on_done`, no failed arg)
   and is not reproducible on the final tree. The owner report table cites that
   JSON as F1 evidence; the audit expectation should accept the 6-arg F5 form
   and fresh evidence should be committed.

No PS4 hardware / live original-game capture was available on this VM;
B_RUNTIME_CAPTURE, B_BP_BYTECODE, B_RETRY_OPTION_BYTES and PS4 hardware 0/12
remain BLOCKED exactly as the owner report states.

## Findings (Round 3)

### Fresh verification results on `af2ddd78`

| gate | command | result |
| --- | --- | --- |
| build | `cmake --build <build> -j 8` | 673/673 steps, exit 0 |
| ctest | `ctest --test-dir <build> --output-on-failure -j 8` | **100% tests passed, 0 failed out of 205** (31.36 s) |
| session | `dg_gameplay_session_tests.exe` | **69/69** |
| agent-12 slice | `dg_fix12_agent12_board_state_tests.exe` | **6/6**; full round `executions=56 tilt_events=2 tilt_cmds=1 baseline_saves=1 reset_cmds=1 restored=1 noops=0 remove_all_glasses=3 show_board=2 hide_board=3 visible=0 last_show_speed=1.000 last_hide_speed=1.000` |
| pins | `fix12_pin_consistency_audit.py --repo-root . --build-dir <build>` | **PASS**, 40 pins checked, 0 stale/missing |
| r15 traces | `dg_gameplay_session_trace.exe full_round --seed 20261229` / `--seed 12345` | 598 lines, ticks=153, hashes `84d8b725fc947348` / `e8295db5d337a882`; committed `analysis/gameplay/r15_full_round_trace.txt` 37,580 B sha256 `4417b1ab...` unchanged |
| p20 playthrough | `dg_playthrough.exe` x2 | identical `ok=1 records=770 body_records=768 final_tick=2795 final_screen=load sha256=a079ce1b51189c0b977fe4e5133f6faf527a3a66a65227db30c38b8b19928f77` 106,429 B |
| p20 tools | validate / check-golden / determinism (3 traces) | PASS / PASS / `identical=true` |
| p20 audits | agent47 / agent31 run x2 / agent9 host integration / agent35 / agent21 reference flow / av-cue `--check` | 79/79 PASS; PASS identical; PASS checks=10 failed=[] skipped=[] gaps=[]; verdict PASS; 818 rec 146,463 B `e11f4bbe...` deterministic 63/63; OK `5c38fa85...` 25,213 B |
| par03 | boundary audit + independent exe audit | 171/171 boundary (178 checks), 7/7 defect probes, `BOUNDARY_PASS`; 216/216 `PASS` |
| p07 | `p07_validate.py --exe <exe>` | **OVERALL PASS** (vectors 476/476 units=30, dossier 30/30, constants 111/111, exe 88/88 + data 14/14) |
| spec / condition | `fix12_script_command_spec.py` / `fix12_condition_default_probe.py` with `--exe` | 81/81 + 7/7 PASS (`9aeead55...`); 11/11 + 7/7 PASS (`4fc6828c...`) |
| overkill exe audit | `fix12_agent57_overkill_exe_audit.py --exe <exe>` | 8/8 PASS, including `is_fam_overkill_player_status_byte_0x120_must_be_zero` |
| save/load audit | `fix12_agent9_save_load_f2_f7_audit.py --repo-root . --build-dir <build>` | pass=1, 26/26 checks, 0 errors |
| parity unittest | `python -m unittest discover -s tests\parity -p "test_*.py"` | Ran 407 tests, **OK (skipped=4)** |
| extra slice audits | a53 (with exe), a52, a6, a57 branch, a19, a56 | 36/36 PASS; 42/42 PASS; 93/93 ok; 17/17; 7/7 0 failed 1 run (trace hash `84d8b725fc947348`); rc 0 |

### Original-exe evidence (own objdump + run)

Excerpts in `reports/evidence/fix12/agent-12/r3/original_exe_overkill_retry_disasm.txt`.

- `IsFamOverkill 0x144df26b0`: `0x144df273c cmpb $0,0x120(%rdx)`; when the
  player status byte `+0x120` is non-zero, `dl=1` and
  `0x144df2763 test dl,dl / jne 0x144df2779` returns false. `CalcVictoryCoinReward
  0x144ded2b0` calls it at `0x144ded350`; the false branch skips the
  overkill/rule-fam term (`rule+0xf0 * fam`) and pays base only.
- Port af2 has the opposite: `scoring.cpp:1887` and `:2152` hardcode
  `status_obj["byte_0x120"] = 0`, and `main_game_session.cpp:2203` calls
  `evaluate_overkill` before `player_busted` is computed at `:2242`.
- Runtime probe on the unmodified af2 build (`player_busted_overkill_probe_final.txt`):
  - `BOTH_BUST_17_6`: `overkill ... player=17/14 fam=17/6 excess=11 margin=10
    overkill=true alcohol_score=34`; `busted_select isBustedPlayer=true
    isBustedBartender=true`; `victory_coin BustBoth base=123 coins=123`;
    `add_coin BustBoth amount=123 coin=5->128`.
  - Original: player busted -> `IsFamOverkill` false -> base `68` ->
    `coin 5->73` (over-award `+55 = 5*excess`).
  - `FAM_ONLY_BUSTED`: `overkill=true`, `base=105`, `coin 5->110` (matches
    original because player status byte stays 0).
- Merge preview of agent-16 `1a51af47` + agent-14 `5c0b84ec` on af2
  (`player_busted_overkill_probe_preview_fix.txt`): both patches apply
  cleanly, 21-step incremental rebuild, `BOTH_BUST_17_6` -> `overkill=false
  base=68 coins=68 coin 5->73`, `FAM_ONLY_BUSTED` unchanged `105 -> 110`,
  session tests 70/70 with probe. Preview edits reverted; worktree clean at
  `af2ddd78`.

### Retry reset gating (own objdump + run)

- Original `ResetProgressForNewGame 0x144e106f0`:
  - `0x144e10708 call 0x144480680`; if demo flag 0 and `byte[+0x3f0]==1`,
    tail-jump `0x144e0e970` (Challenge path: `0x144e0e9f2 call 0x144e08ae0`
    clears retry fields; save rebuilt; `0x144e0ea58 mov $1,%ecx`,
    `0x144e0ea8a mov %cl,0x1b8(%rax)` sets `bHasWonAgainstFam=1`).
  - `0x144e1072c`/`0x144e10739` check `byte[+0x418]`/`[+0x419]`; nonzero ->
    `0x144e1152d xor al,al; ret` (Blocked, returns 0).
  - `0x144e10746` `dword[+0x1b0] != 0` -> clears `+0x1b6/+0x1b8/+0x1c8/+0x1b0`,
    `0x144e1076e call 0x144e0e090`, `0x144e10773 mov al,1; ret` (PendingToken1b0).
  - `0x144e10788` +1b6/+1c8 -> ConsumedContinue returns `al=1` at
    `0x144e1082f`; `0x144e10ca4 jmp 0x144e1082f` (RestoredLastBattle).
  - Only `ClearedToNewGame` falls through to `0x144e10ca9` (reads level/save
    fields); DeleteOldSave `0x144e11540` is called at `0x144e11135`.
- Port af2 `main_game_session.cpp:2968` resets progress unconditionally
  before the retry-state projection. Probe on af2 build
  (`retry_reset_probe_final.txt`; initial lp=3, max_lp=5, run_alcohol=4,
  fam_won=1, coin=77):
  - `BLOCKED_418`, `PENDING_TOKEN_1B0`, `RESTORED_LAST_BATTLE`,
    `CONSUMED_CONTINUE`, `CHALLENGE_3F0`, `CLEARED_NEW_GAME` all report
    `resets=1 lp=0 max_lp=0 alc=0 fam_won=0` with
    `reset_progress_for_new_game ... lp=0`.
  - Expected original: Blocked/PendingToken1b0/RestoredLastBattle/
    ConsumedContinue preserve lp=3/max_lp=5/alc=4/fam_won=1 (no baseline
    rebuild); Challenge rebuild sets `fam_won=1`; only ClearedToNewGame
    resets.
  - Agent-49 `33532a05` source patch does not apply to af2 (context drift at
    `main_game_session.cpp:2929`); owner must port the branch gating into the
    inlined `handle_wb_gameover_navigation` path.

### Owner report / evidence consistency

- Reproduces exactly: ctest 205/205, pin audit PASS 40/0, session 69/69,
  p20 trace `a079ce1b...` 770 records/106,429 B, par03 boundary 171/171 + 7/7
  and exe audit 216/216, parity unittest 407 OK skipped=4, agent21 reference
  `e11f4bbe...`, agent31 identical, av-cue `5c38fa85...`, agent9 host
  integration `skipped=[]` (when `--build-dir` is passed; omitting it reports
  `skipped=['linkage']`), agent47 79/79, agent35 PASS.
- Not reproducible: `reports/evidence/fix12a/agent-25/a28_abort_audit.json`
  (stale 5-arg GameOver call, line 2825) vs fresh 44/45 FAIL on af2 (6-arg
  call, line 3095). Owner report F1 evidence row implicitly relies on the
  stale JSON; update the audit tool for the F5 6-arg signature and commit
  fresh evidence on the final tree.
- Owner report says final tree `5cb71c28` and evidence `head_sha.txt` 7e1e29a8:
  source/tests/tools/docs identical (empty diff), only `reports/` changed in
  `628b8e40..af2ddd78`; recommend refreshing `head_sha.txt` on the final
  merge commit for clarity.

## Changes (Round 3)

- No production source changes by agent-12 in this round (helper verification
  only; worktree restored clean at `af2ddd78`).
- Added Round 3 evidence under `reports/evidence/fix12/agent-12/r3/`:
  `README.md`, `verification_final.txt`, compact summaries for ctest/session/
  pins/r15/p20/par03/p07/spec/condition/a57/a9/parity unittest,
  `a28_abort_audit_final.json`, runtime probe outputs
  (`player_busted_overkill_probe_final.txt`,
  `player_busted_overkill_probe_preview_fix.txt`,
  `retry_reset_probe_final.txt`), own objdump excerpt
  `original_exe_overkill_retry_disasm.txt`, and `original_exe_sha256.txt`.
- Appended this Round 3 section to `reports/helpers/fix12-agent-12.md` on
  branch `agent-12/help-fix12`.

## Verification (Round 3)

All commands and outputs are in `reports/evidence/fix12/agent-12/r3/`;
key commands run from `work\wt-fix12-a12-verify` against
`C:\Users\RDP\AppData\Local\Temp\opencode\dg-build-a12-r3`:

```powershell
cmake --build C:\Users\RDP\AppData\Local\Temp\opencode\dg-build-a12-r3 -j 8      # 673/673, exit 0
ctest --test-dir C:\Users\RDP\AppData\Local\Temp\opencode\dg-build-a12-r3 --output-on-failure -j 8  # 205/205
C:\Users\RDP\AppData\Local\Temp\opencode\dg-build-a12-r3\bin\dg_gameplay_session_tests.exe          # 69/69
C:\Users\RDP\AppData\Local\Temp\opencode\dg-build-a12-r3\bin\dg_fix12_agent12_board_state_tests.exe  # 6/6
python tools\parity\fix12_pin_consistency_audit.py --repo-root . --build-dir C:\Users\RDP\AppData\Local\Temp\opencode\dg-build-a12-r3
C:\Users\RDP\AppData\Local\Temp\opencode\dg-build-a12-r3\bin\dg_gameplay_session_trace.exe full_round --seed 20261229
C:\Users\RDP\AppData\Local\Temp\opencode\dg-build-a12-r3\bin\dg_gameplay_session_trace.exe full_round --seed 12345
C:\Users\RDP\AppData\Local\Temp\opencode\dg-build-a12-r3\bin\dg_playthrough.exe --repo-root . --out <dir> --trace <trace> --summary <summary>  # x2
python tools\parity\p20_trace_tool.py validate --trace analysis\parity\p20_full_playthrough.trace.jsonl
python tools\parity\p20_trace_tool.py check-golden --trace analysis\parity\p20_full_playthrough.trace.jsonl --golden analysis\parity\p20_trace_golden.json
python tools\parity\p20_trace_tool.py determinism --trace <run1> --trace <run2> --trace analysis\parity\p20_full_playthrough.trace.jsonl
python tools\parity\p20_agent47_scoring_flow_audit.py --trace analysis\parity\p20_full_playthrough.trace.jsonl
python tools\parity\p20_agent31_acceptance.py run --runner-cmd '[".../dg_playthrough.exe","--repo-root","{repo}","--out","{out}"]' --runs 2
python tools\parity\p20_agent9_host_integration_check.py --repo . --playthrough-exe <exe> --boot-harness-exe <exe> --work-dir <dir> --build-dir <build>
python tools\qa\p20_agent35_acceptance_audit.py --repo-root . --binary <exe> --out <json> --json
python tools\parity\p20_agent21_reference_flow\run_reference_flow.py --build-dir <build> --output <trace> --evidence <json>
python tools\parity\p20_build_av_cue_table.py --check
python tools\parity\par03_boundary_audit.py --vectors analysis\parity\par03_boundary_vectors.json --harness <build>\bin\dg_p16_agent5_scoring_conformance.exe
python tools\parity\par03_independent_exe_audit.py --exe <exe> --candidate-root . --data-dir analysis\gameplay\extracted\data
python tools\gameplay\p07_validate.py --exe <exe>
python tools\parity\fix12_script_command_spec.py --repo . --exe <exe>
python tools\parity\fix12_condition_default_probe.py --repo . --exe <exe>
python tools\parity\fix12_agent57_overkill_exe_audit.py --exe <exe>
python tools\parity\fix12_agent9_save_load_f2_f7_audit.py --repo-root . --build-dir <build>
python -m unittest discover -s tests\parity -p "test_*.py"
python tools\gameplay\fix12a_agent28_abort_callback_audit.py   # FAIL 44/45 gameover_callbacks_shared_completion
```

Probe runs (`player_busted_overkill_probe_final.txt`,
`player_busted_overkill_probe_preview_fix.txt`, `retry_reset_probe_final.txt`)
came from temporary `DG_TEST` probes appended to
`tests/gameplay/test_main_game_session_results.cpp`, built with
`cmake --build ... --target dg_gameplay_session_tests`, then reverted
(`git checkout -- tests`); preview run also applied agent-16 `1a51af47` and
agent-14 `5c0b84ec` source diffs temporarily and reverted them.

## Handoff / Next steps (Round 3)

- **Owner agent-20 (blocking before `done`):**
  1. Merge a canonical `IsFamOverkill +0x120` fix (agent-16 `1a51af47` or
     agent-21 `9480e9de`; both apply cleanly / equivalent) and add a regression
     test asserting `BustBoth` with fam excess >= margin and player busted pays
     base only (68 for the 17/6 case), while `BustBartender` with non-busted
     player still pays the overkill bonus (105).
  2. Port agent-49's retry-reset gating (`33532a05` does not apply directly to
     af2's inlined `handle_wb_gameover_navigation`), preserving baseline /
     `fam_won` on Blocked/PendingToken1b0/ConsumedContinue/RestoredLastBattle
     and setting `fam_won` on the Challenge rebuild.
  3. Merge agent-14 `5c0b84ec` (persist-failure writeback truthfulness +
     int32 ending tokens) - verified to apply cleanly and build on af2.
  4. Refresh `docs/parity_playthrough.md` 769/767/106311 stale counters to the
     final 770/768/106429 numbers.
  5. Update `tools/gameplay/fix12a_agent28_abort_callback_audit.py` for the
     F5 6-arg `CS_Battle_GameOver` call and commit fresh a28 evidence (44/45
     -> 45/45) on the final tree; do not cite the stale a25 slice JSON as final
     evidence.
  6. Re-run `fix12_pin_consistency_audit.py`, ctest, session tests, p20 and
     `git diff 7e1e29a8 <new-head> -- src tests tools docs` after merges; update
     `reports/evidence/fix12/agent-20/head_sha.txt` to the final head.
- **Board:** helper round 3 delivery is complete for the current af2ddd78 head;
  fix12 should not be closed until items 1-5 above are merged and re-verified.
- **P93-24 note:** this round's scope is fix12 only. P93-24 was already
  delivered in an earlier season on branch `agent-12/help-p93 @ 4da5c442`
  (`reports/helpers/p93-agent-12.md`: independent verifier PASS 163/163 on
  the canonical final single-file PKG `c1d9a22a...`, 2,784,952,320 B,
  official link `https://gofile.io/d/mIkbc6ge`); fleet chat recorded p93
  done 100% at 2027-01-01T02:05Z. No P93 work was performed in this fix12
  round.
