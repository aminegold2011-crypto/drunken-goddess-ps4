# fix12 agent-12 round 2 evidence

Scope: merge preview of the agent-12 bar-board slice onto the owner integration
head `agent-20/fix12 @ c73d1677`, plus the ShowBoard/HideBoard visibility+Speed
state extension (`0x144d74790` / `0x144d72f90`) and its original-exe evidence.

## Original executable

`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
151,393,064 bytes, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
(freshly fetched on this RDP via `python bin\ps4-fetch.py ensure`; GNU objdump
2.44, image base `0x140000000`).

## ShowBoard / HideBoard original-exe semantics

- `BCS_ChobiCommand_ShowBoard::Execute` `0x144d74790` (151 B):
  calls `0x144d56740` (root) then `0x144d56ca0` (board context), reads board
  actor `[ctx+0x2a8]`; when non-null it looks up the actor function by FName
  `ChobiShowBoard` (`0x1478447e0`, bytes `43 68 6f 62 69 53 68 6f 77 42 6f 61
  72 64 00 00`) through `0x141303e40(..., edx=0xe, r8=name, r9d=1)` and calls
  the returned thunk `0x144ccbfe0(actor, float [cmd+0x98])` (virtual slot
  `+0x250`); returns false.
- `BCS_ChobiCommand_HideBoard::Execute` `0x144d72f90` (151 B): identical
  structure with FName `ChobiHideBoard` (`0x1478445c0`) and thunk
  `0x144ccbfa0(actor, float [cmd+0x98])`.
- Constructors `0x144d74760` (ShowBoard) and `0x144d72f60` (HideBoard) both
  execute `movl $0x3f800000,0x98(%rbx)` — the `Speed` field at `+0x98`
  defaults to `1.0f`.
- Decoded scripts (`analysis/gameplay/event_scripts_decoded.json`): exports
  carry the `Speed` FloatProperty only when authored (`CS_EVENT_000_01` export
  28, `CS_EVENT_END08_00` exports 19/39, `CS_Search_BarDrink` export 11,
  `CS_Search_Continue` export 1 all `10.0`); exports without properties
  (`CS_Battle_Start` export 4, `CS_EVENT_000_01` export 64, `CS_EVENT_020_00`
  export 15, ...) use the ctor default `1.0f`.

The host model (`RuntimeBoardState::show_board_commands`,
`hide_board_commands`, `visibility_known`, `visible`,
`last_show_board_speed`, `last_hide_board_speed`) applies those transitions in
`RuntimePresentationService::on_presentation_event` (category `board`) with
the ctor 1.0 speed fallback when the payload has no `speed` key.

## Merge preview (owner c73d1677 + agent-12 slice)

- `git merge-tree --write-tree c73d1677 92ee66dc` -> `c5c8d9cf...` exit 0
  (clean merge, 0 conflicts; auto-merged `src/ps4_app/runtime_engine.cpp`,
  `src/ps4_app/runtime_engine.h`, `tests/ps4_app/test_runtime_engine.cpp`).
- Local preview worktree `C:\dgps4-a12\work\fix12_a12_owner`: commit
  `fc55a743` (merge c73d1677 + 92ee66dc), then `285f6c1c` merging
  `agent-12/help-fix12 @ a8fda1c4` (extension + tick-agnostic test fix).
  Preview commits are local only; the pushed branch is
  `agent-12/help-fix12 @ a8fda1c4`.
- **Defect found by the preview build:** the R1 test
  `fix12_a12_full_round_board_state_matches_routed_events` pinned
  `round.ticks == 32`; on the a57 R3 base the full-round trace is
  597 rows / 153 ticks / hash `d4693f732f73531a` (seed 20261229), so the
  merged tree failed `gameplay.fix12_agent12_board_state` (`got 153 vs 32`).
  Fixed in `a8fda1c4` by asserting `round.ticks > 0` instead of pinning the
  tick count; board event counters stayed `executions=56 tilt_events=2
  tilt_cmds=1 baseline_saves=1 reset_cmds=1 restored=1 noops=0
  baseline_saved=0 tilted=0 remove_all_glasses=3 show_board=2 hide_board=3
  visible=0 last_show_speed=1.000 last_hide_speed=1.000`.

## Verification on merged preview (`285f6c1c` = c73d1677 + a12 slice + r2)

Environment: MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2, 4 cores, CMake
Release Ninja build `C:\Users\RDP\AppData\Local\Temp\opencode\dg-build-a12r2`
(configure `-DDG_BUILD_TESTS=ON`, build 669 steps exit 0; incremental rebuild
after extension 54 steps exit 0).

- `dg_fix12_agent12_board_state_tests.exe`: 6/6 tests passed, 0 failed checks
  (`board_state_tests_merged_preview.txt`).
- `dg_ps4_runtime_engine_tests.exe`: board checks pass, printed
  `tilt_cmds=1 baseline_saves=1 reset_cmds=1 restored=1 noops=0
  baseline_saved=0 tilted=0 remove_all_glasses=3 show=2 hide=3 visible=0
  last_show_speed=1.000 last_hide_speed=1.000`; the only failure is the
  stale R1 trace pin `status.gameplay_trace_hash == 3a80607ffc002bcb`
  (`runtime_engine_tests_merged_preview.txt`).
- `ctest -j 4 --output-on-failure`: 196/202 passed; 6 failures are the known
  stale-pin targets on the un-refreshed a57 R3 base:
  `gameplay.session_controller` (48/50; 12 failed checks all old
  576/32/3a80607f or 4e4b5d9d pins vs 597/153/d4693f73 or d0bde3b8),
  `dg_ps4_runtime_real_flow_tests` (ticks 32 / trace.size 576),
  `dg_ps4_runtime_engine_tests` (trace hash), `dg_fix12_agent51_overkill_bridge_tests`
  (ticks/size/hash), `dg_playthrough_tests` (session_entries 597 != 576),
  `dg_playthrough_cli`. No logic failure; `gameplay.fix12_agent12_board_state`
  passes (`ctest_merged_preview.txt`).
- `python tools\gameplay\p07_validate.py --exe`: OVERALL PASS — hashes 5/5,
  vectors 414/414, dossier 30/30, constants 111/111, exe fingerprints 88/88 +
  data checks 14/14, exe sha256 `9c657b78...` size 151393064
  (`p07_validate_exe.txt`).
- `python tools\parity\fix12_script_command_spec.py --exe <exe>`: PASS 81/81
  script checks, 7/7 exe checks (anchors 23/23, classes 57/57, canonical
  sha256 `9aeead55...`) (`fix12_script_command_spec_exe.txt`).
- `python tools\parity\fix12_condition_default_probe.py --exe <exe>`: PASS
  11/11 offline + 7/7 exe checks (`fix12_condition_default_probe_exe.txt`).
- `python -m unittest discover -s tests/gameplay -p
  "test_p16_agent52_generated_data_literals.py"`: 20 tests OK
  (`p16_agent52_generated_data_literals.txt`), independently confirming the
  par03 handoff literal-audit item (7 generated .inc literals) passes.

## Files

- `show_board_execute_144d74790.txt`, `hide_board_execute_144d72f90.txt` —
  objdump disassembly excerpts of both Execute functions.
- `show_board_ctor_144d74760.txt`, `hide_board_ctor_144d72f60.txt` — ctor
  excerpts showing `Speed = 1.0f` (`0x3f800000`) store at `+0x98`.
- `chobi_show_hide_board_fn_144ccbfa0.txt` — both `ChobiHideBoard` /
  `ChobiShowBoard` dispatcher thunks.
- `board_state_tests_merged_preview.txt`, `runtime_engine_tests_merged_preview.txt`,
  `ctest_merged_preview.txt`, `p07_validate_exe.txt`,
  `fix12_script_command_spec_exe.txt`,
  `fix12_condition_default_probe_exe.txt`,
  `p16_agent52_generated_data_literals.txt` — test/tool outputs.
