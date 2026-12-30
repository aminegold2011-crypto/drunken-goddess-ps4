# p19 helper (agent-10) — timed UINav repeat through the PS4 runtime input path

## Summary

Owner `agent-12/p19` (`0c0719e`) wired the recovered `UINavPCComponent`
seconds-based repeat (0.5 s hold wait, 0.15 s chain) into `InputManager` and used
it in the host runtime, but the PS4 app path was still frame-counted:
`Ps4RuntimePorts::stepFrame(double deltaSeconds)` called
`RuntimeInput::poll()` -> `Ps4InputIntegration::poll()` ->
`Ps4InputSession::poll()` -> `InputManager::update(raw)` (legacy 12/4 frame
count) and ignored `deltaSeconds`. On PS4 target the recovered timing was never
reached.

This helper change adds a delta-aware `RuntimeInput::poll(double dt_seconds)`
overload through `Ps4InputIntegration`, `Ps4InputSession` and
`Ps4RuntimeInput`, feeds it from `ps4_runtime_ports.cpp::stepFrame`, and keeps
the no-argument `poll()` on the legacy path for existing callers. New host
tests drive the full `RuntimeInput -> Ps4RuntimeInput -> Ps4InputIntegration ->
Ps4InputSession -> InputManager` chain against all 7 p46 repeat fixtures.

## Changes

- `src/input/runtime_input.hpp`: added `virtual bool poll(double dt_seconds)`
  defaulting to `poll()` so existing frame-counted backends are unaffected;
  documented `poll()` as the legacy frame-counted path.
- `src/input/ps4_input_core.hpp/.cpp`: added `Ps4InputSession::poll(double)`
  calling `input_.update(raw, dt_seconds)`; `poll()` still calls
  `input_.update(raw)`.
- `src/input/ps4_input_integration.hpp/.cpp`: added `poll(double)` override and
  shared `poll_impl(timed, dt)`; `stop()` now feeds its deterministic release
  idle frame through the timed path with `dt=0` so a held action releases and
  clears recovered repeat state/timer.
- `src/input/ps4_runtime_input_sce.hpp/.cpp`: `Ps4RuntimeInput::poll(double)`
  forwards to the integration.
- `src/ps4_app/ps4_runtime_ports.cpp`: `stepFrame(deltaSeconds)` calls
  `impl_->input->poll(deltaSeconds)`.
- `tests/input/test_ps4_integration.cpp`: added
  `Ps4Integration.TimedPollMatchesRecoveredUinavFixtures` (D-pad Up held on DS4
  `0x10`; all 7 dt cases, 103 fires, exact fire tick + post-fire `timer_after`
  float32 bits, final timer bits, poll/fresh counters, stop clears state/timer)
  and `Ps4Integration.FramePollStaysLegacyWhileTimedPollUsesRecoveredChain`
  (legacy 12/4 fires `{12,16,20,24,28,32,36}`, then timed 60 Hz fires
  `{29,38,47,56,65,74,83,92,101,110,119}` / final `0x34400000`). Expected
  vectors were cross-checked programmatically against
  `analysis/rev/input_vectors.json`.
- `docs/input_runtime_hook.md`: documented `poll(dt_seconds)`, the legacy
  fallback, and the timed `stepFrame`/`stop` behavior.

No edits to `src/input/input_manager.*`, `uinav_repeat.*`, save/AV code,
`tests/p19`, `tools/p19`, or p46 dossier data.

## Verification

Environment: Windows, CMake 3.31.6, Ninja, MinGW-w64 g++ 14.2.0, Python 3.12.10.
Base: `0c0719e` on `agent-10/help-p19` (1 commit ahead of `origin/main`
`6ed57ab`).

- `cmake -S tests/input -B C:\dgps4-a10\build\input-tests -G Ninja -DCMAKE_BUILD_TYPE=Release`
  and `cmake --build ...`: built clean.
- `cmake -S . -B C:\dgps4-a10\build\p19 -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON`
  and `cmake --build ... -j`: all targets built clean (final incremental
  rebuild after doc/comment edits also clean).
- `C:\dgps4-a10\build\p19\bin\dg_input_tests.exe`:
  `tests=75 failed=0 checks=6352 assertion_failures=0`.
- `dg_input_tests.exe TimedPoll`:
  `Ps4Integration.TimedPollMatchesRecoveredUinavFixtures` OK;
  `tests=1 failed=0 checks=2247 assertion_failures=0`.
- `dg_input_tests.exe FramePoll`:
  `Ps4Integration.FramePollStaysLegacyWhileTimedPollUsesRecoveredChain` OK;
  `tests=1 failed=0 checks=175 assertion_failures=0`.
- `ctest --test-dir C:\dgps4-a10\build\p19 --output-on-failure -j 4`:
  `100% tests passed, 0 tests failed out of 143` (14.30 s).
- `dg_runtime_app_tests.exe`: `Summary: 24/24 tests passed, 0 failed checks`.
- `python tests\gameplay\test_input_replay_recovered.py --cli C:\dgps4-a10\build\p19\bin\dg_replay.exe`:
  `PASS: 359 checks (input mapping + recovered UINav evidence + DGRP v1 CLI)`.
- `git diff --check`: clean.

Failures / not run (pre-existing or environment limits, not regressions from
this diff):

- `python tools\rev\verify_input_dossier.py --cli ...\dg_replay.exe` reports
  `passed=1092 failed=6 skipped=1 total=1099`. The 6 failures are stale p46
  provenance for files p19 itself changed: `src/input/mappings.hpp`
  (expected 3694 B / `6a08247f...`, got 4396 B / `c8afbb41...`),
  `src/input/input_manager.hpp` (expected 2647 B / `4e492cfe...`, got 3756 B /
  `ba73d56c...`) and `src/input/input_manager.cpp` (expected 3348 B /
  `f4b7486f...`, got 5705 B / `cd4efd8e...`). None of this helper's changed
  files are listed in `REQUIRED_REPO_INPUTS`. Skip is missing
  `C:\dgps4-cache\original` on this VM. Owner should refresh the p46
  `analysis/rev/input_functions.json` `provenance.repo_inputs` hashes or note
  the intentional divergence.
- PS4 cross-compile/link (`tools/input/check_ps4_input_cross_compile.py`) was
  not run: no OpenOrbis v0.5.4 toolchain/sysroot is present on this VM
  (`C:\dgps4-cache` absent; `OO_PS4_TOOLCHAIN`/`OPENORBIS_ROOT` empty).
  `src/ps4_app/ps4_runtime_ports.cpp` is compiled only for `DG_TARGET_PS4`;
  its call resolves to `RuntimeInput::poll(double)` on
  `std::unique_ptr<dg::input::RuntimeInput>` (checked by inspection and host
  fake build of `ps4_runtime_input_sce.cpp`). PS4 console build/runtime is
  PENDING.

## Handoff / Next steps

- Integrator can merge `agent-10/help-p19` onto p19/main; it is additive on
  0c0719e and touches only the PS4 runtime input poll chain, its host tests and
  the input runtime hook doc.
- On the next PS4 cross-compile CI run, confirm `dg_ps4_app` builds with the
  `poll(deltaSeconds)` call and verify on-console D-pad repeat timing at 60 Hz
  (first repeat after ~0.5 s, then ~0.15 s) once hardware is available.
- Owner should refresh p46 provenance hashes for `mappings.hpp` and
  `input_manager.{hpp,cpp}` so `tools/rev/verify_input_dossier.py` passes on
  the integrated branch.
