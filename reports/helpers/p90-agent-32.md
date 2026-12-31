# p90-agent-32 — wave-5 no-placeholder helper slice (window / replay / gameplay hooks)

## Summary

Helper work for `p90` on branch `agent-32/help-p90`, based on `origin/agent-44/p20`
at `486a7c44314e754d20c3406ea93e0ad42ccf90a0`. Replaced the three assigned
placeholder categories with real recovered behavior and real tests:

* `W5-PLATFORM-WINDOW-STUB` — PS4 window backend implemented as a real
  state machine (host compile-check fallback plus OpenOrbis path), with a host
  test target.
* `W5-REPLAY-PLACEHOLDER-DEMO` — removed the `core::placeholder` demo scenario
  and replaced it with the recovered `dg::gameplay::boot::BootFlow` scenario
  driven by the runtime shell's input mapping; regenerated the golden corpus
  as `boot_flow` (69 frames / 109 events).
* `W5-GAMEPLAY-UNRESOLVED-HOOKS` — removed the dead `unresolved_id` out-param
  hook from `rank_parameters()` and updated callers/tests.

Strict checker result for the three assigned rules: **0 findings each**. Full
strict checker still reports `FAIL` because of other squads' unassigned rules
(45 blockers / 7 rules triggered), which is expected for a split helper slice.

## Findings

* `W5-PLATFORM-WINDOW-STUB`: the old `src/platform/window_ps4.cpp` was a
  boundary stub that deferred VideoOut/UserService behavior and carried the
  forbidden TODO markers. The new backend models `Windowed` and
  `BorderlessFullscreen` creation/open failures, title/size/close/resize
  semantics, queued events, `pollEvents()` draining UserService login/logout,
  and exposes `Ps4WindowNativeHandle` (`video_out_handle`, user/bus ids,
  `flip_queue`, `active_user_id`, `sdk_backed`) via `nativeHandle()`. The
  host compile-check build (`DG_PLATFORM_PS4=1`, `DG_PLATFORM_PS4_SDK=0`)
  returns `nullptr` from `nativeHandle()`.
* `W5-REPLAY-PLACEHOLDER-DEMO`: the old harness recorded a synthetic
  `placeholder_demo` using `core/placeholder_states.*` (33 frames, 54 events,
  hash `9effc228...`). The new harness installs the recovered BootFlow and
  records `boot_checks -> loading -> boot_notice -> boot_logo ->
  language_select -> title -> Clear/quit` (69 frames, 109 events, 94 ticks,
  19 dispatched events, 7 transitions, 62 renders, hash
  `daa948415a89410a5d9a5ca1af13f590fa7d80f85fa2da6bb19cd73e772fac6a`).
  `boot_flow_input_bridge` mirrors `src/runtime/runtime_app.cpp`
  (Confirm/Cancel, Up/Down/Left/Right navigation events 1100..1103,
  Menu -> `kMenuPause`). The old placeholder source is no longer compiled into
  the standalone `dg_core_state` replay target; a standalone `dg_boot_sequence`
  target compiles `src/gameplay/boot_sequence.cpp` for the standalone project.
* `W5-GAMEPLAY-UNRESOLVED-HOOKS`: `rank_parameters()` in
  `src/gameplay/bar_rules.cpp` previously took `std::string_view*
  unresolved_id` and always cleared it after skills U15/U22 were recovered and
  all 10 skills were resolved. The parameter and all call-site plumbing were
  deleted; remaining `unresolved_id` fields in `scoring.*`, reward/use results
  and session logging are unrelated gameplay data fields, not the removed
  rank-hook pattern.

## Changes

* Window: `src/platform/window.h`, `src/platform/window_ps4.cpp`,
  new `src/platform/window_ps4.h`, new
  `tests/ps4_app/test_ps4_window_fallback.cpp`, `tests/ps4_app/CMakeLists.txt`,
  root `CMakeLists.txt` registration.
* Replay: `src/replay/CMakeLists.txt`, `src/replay/include/dg/replay/harness.hpp`,
  `recorder.hpp`, `regression.hpp`, `shell_adapter.hpp`, `src/replay/src/harness.cpp`,
  `regression.cpp`, `cli_main.cpp`, `regression_main.cpp`, `shell_adapter.cpp`;
  tests/CMake `tests/replay/test_replay.cpp`, `test_regression.cpp`,
  `cli_test.cmake`, `regression_cli_test.cmake`,
  `tests/replay/golden/manifest.json`, new `tests/replay/golden/boot_flow.replay.json`
  (old `placeholder_demo.replay.json` deleted),
  `tests/gameplay/test_input_replay_recovered.py`.
* Gameplay hooks: `src/gameplay/bar_rules.h/.cpp`,
  `src/gameplay/bar_runtime.h/.cpp`, `tests/test_bar_rules.cpp`,
  `tests/test_bar_runtime.cpp`.
* Documentation/data: `docs/replay_format.md`,
  `docs/replay_regression_harness.md`, `docs/gameplay/input_recovered.md`,
  `analysis/gameplay/input_recovered.json` (golden scenario/counts/hash and
  verification record updated to the regenerated `boot_flow` golden).

## Verification

All commands run from `C:\dgps4-a32\repo` on Windows with MinGW g++ 14.2 and
Python 3.12.10.

Strict wave-5 checker (not modified; `--strict --json-out`):

```powershell
python C:\Users\RDP\AppData\Local\Temp\opencode\check_wave5_no_placeholders.py --root . --strict --json-out C:\Users\RDP\AppData\Local\Temp\opencode\p90_after_final.json
```

Observed:
* Before snapshot: `status=FAIL blockers=45 warnings=32 findings=77 rules_triggered=9/10 files_scanned=271`;
  assigned raw counts `W5-REPLAY-PLACEHOLDER-DEMO=21`, `W5-GAMEPLAY-UNRESOLVED-HOOKS=1`
  (window WIP already applied at snapshot time, 0).
* Final snapshot: `status=FAIL blockers=45 warnings=10 findings=55 rules_triggered=7/10 files_scanned=271 strict=True`;
  `W5-PLATFORM-WINDOW-STUB: 0 findings`, `W5-REPLAY-PLACEHOLDER-DEMO: 0 findings`,
  `W5-GAMEPLAY-UNRESOLVED-HOOKS: 0 findings`.

Build and tests:

```powershell
cmake -S tests/replay -B C:\Users\RDP\AppData\Local\Temp\opencode\b_replay2 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++
cmake --build C:\Users\RDP\AppData\Local\Temp\opencode\b_replay2
ctest --test-dir C:\Users\RDP\AppData\Local\Temp\opencode\b_replay2 --output-on-failure
cmake -S . -B C:\Users\RDP\AppData\Local\Temp\opencode\b_root32 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DDG_BUILD_TESTS=ON
cmake --build C:\Users\RDP\AppData\Local\Temp\opencode\b_root32 --target dg_bar_rules_tests dg_bar_runtime_tests dg_ps4_window_fallback_tests dg_ps4_app_tests dg_replay_tests dg_replay_cli dg_regression_tests dg_regression_runner
ctest --test-dir C:\Users\RDP\AppData\Local\Temp\opencode\b_root32 -R "^(dg_bar_rules_tests|dg_bar_runtime_tests|dg_ps4_window_fallback_tests|dg_ps4_app_tests|dg_replay_tests|dg_replay_cli_e2e|dg_regression_tests|dg_regression_runner_verify|dg_regression_cli_e2e)$" --output-on-failure
```

Observed: standalone replay ctest 5/5 passed; root selected ctest 9/9 passed
(`dg_bar_rules_tests`, `dg_bar_runtime_tests`, `dg_replay_tests`,
`dg_replay_cli_e2e`, `dg_regression_tests`, `dg_regression_runner_verify`,
`dg_regression_cli_e2e`, `dg_ps4_app_tests`, `dg_ps4_window_fallback_tests`),
total 0.79 s.

Golden regeneration/verification:

```powershell
C:\Users\RDP\AppData\Local\Temp\opencode\b_replay2\dg_replay_build\dg_regression_runner.exe emit-replay --out C:\Users\RDP\AppData\Local\Temp\opencode\boot_flow.replay.json
C:\Users\RDP\AppData\Local\Temp\opencode\b_root32\bin\dg_regression_runner.exe verify --manifest tests\replay\golden\manifest.json
C:\Users\RDP\AppData\Local\Temp\opencode\b_replay2\dg_replay_build\dg_replay.exe ...
```

Observed `emit-replay`: `recorded scenario=boot_flow frames=69 events=109
trace_hash=daa948415a89410a5d9a5ca1af13f590fa7d80f85fa2da6bb19cd73e772fac6a`.
Manifest verify:
`PASS boot_flow kind=replay scenario=boot_flow hash_ok=yes metrics_ok=yes
codec_ok=yes live_record_ok=yes binary_bytes=4067 json_bytes=19977
expected=daa948415a89410a5d9a5ca1af13f590fa7d80f85fa2da6bb19cd73e772fac6a
actual=daa948415a89410a5d9a5ca1af13f590fa7d80f85fa2da6bb19cd73e772fac6a`,
`PASS avsync_manual_scheduler ...`, `entries=2 checked=2 passed=2 failed=0 ok=yes`.
Event-kind counts in the new golden: keyboard 40, gamepad 3, action_set 2,
logical 64, core_event 0 (109 total). `test_input_replay_recovered.py --cli
...\dg_replay.exe` prints `PASS: 359 checks (input mapping + recovered UINav
evidence + DGRP v1 CLI)` and exits 0.

Legacy p77 placeholder gate (pre-existing baseline mismatch, not claimed as
pass): `python tools\qa\placeholder_scan.py --gate --baseline
analysis\placeholder_scan.json` exits 1: baseline 716 findings, current 694
findings across 612 files, new 91, stale 113, config matched. 0 of the 91 NEW
findings are in files touched by this slice; 12 STALE entries are old
`placeholder_demo`/`placeholder_states` identifiers removed from replay files.

`git diff --check` reports no whitespace errors (only Git LF/CRLF conversion
warnings for pre-existing working-copy files).

## Handoff / Next steps

* Integrate `agent-32/help-p90` into the p20 owner branch. The golden corpus
  rename is intentional: `tests/replay/golden/placeholder_demo.replay.json`
  is deleted and `tests/replay/golden/boot_flow.replay.json` is added.
* Remaining strict-checker failures are other squads' unassigned rules
  (`W5-UI-PLACEHOLDER-BLOCKS`, `W5-UI-5X7-FALLBACK`, video/PS4/render rules);
  this slice does not touch `src/ui/**`, `src/video/**`, or `src/render/ps4/**`.
* The PS4 SDK-backed VideoOut/UserService branch in `window_ps4.cpp` compiles
  under its OpenOrbis guards but was only host-compile-checked with
  `DG_PLATFORM_PS4_SDK=0`; PS4 cross-build/console validation remains
  console-PENDING and is not claimed here.
* Refresh the legacy p77 baseline separately if the team wants a green
  `placeholder_scan.py --gate`; its 91 new findings predate this slice and are
  outside p90 agent-32 scope.
