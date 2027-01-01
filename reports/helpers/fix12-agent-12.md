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
