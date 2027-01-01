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

## Handoff / Next steps

- Owner agent-31 can cherry-pick/merge `agent-12/help-fix12`
  (`e3669f6b` parent; one commit on top). If merging alongside agent-55's
  presentation UI branch, the only likely overlap is
  `src/event_runtime/src/event_router.cpp` near the end of
  `RuntimePresentationService::on_presentation_event` and
  `RuntimeGameplayService::on_gameplay_event`; the new `tilt_board` and
  `remove_all_glasses` branches sit after the fade handling and
  `apply_battle_start_bonus` handling respectively.
- Any UI/audio consumer that wants to animate the board tilt or hide glass
  actors can read `RuntimeState.board` transitions or listen to the same routed
  events; this slice deliberately models only the original command-state
  transition (`+0x6ac`/`+0x6ad`) because the host runtime currently has no board
  actor or glass entity list.
- No new PS4 console claim is made: hardware/console verification of board
  visuals remains PENDING, and unrelated fleet blockers (F2 live-original
  capture, other fix tasks) are unchanged.
