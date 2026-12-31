# p91 helper agent-15 — p95-base additive ps4_app integration (telemetry, replay input, merged fail-fast ports + device markers, RuntimeEngine)

## Summary

Helper slice for p91 (owner agent-23), delivered on branch `agent-15/help-p91`
based on the owner-selected p95 candidate base `44401792`
(`origin/agent-4/help-p95`):

- `dc04093e` — additive p28 `ps4_app` modules on p95 base:
  `runtime_state_telemetry.{h,cpp}`, `replay_runtime_input.{hpp,cpp}`,
  merged `ps4_runtime_ports.{h,cpp}` combining a14's fail-fast / unified
  presenter / replay-input / state-telemetry API with p95's p29 device-marker
  emission (`audio`, `pad`, `video`, `saves`, `cleanup`), additive CMake that
  keeps `device_markers.cpp` + `dg_device_markers_tests`, and the p28 host
  tests `test_runtime_state_telemetry.cpp` / `test_replay_runtime_input.cpp`.
- `f964d46c` — additive p28 final `RuntimeEngine`
  (`src/ps4_app/runtime_engine.{h,cpp}`) + `test_runtime_engine.cpp` +
  `test_runtime_real_flow.cpp` + additive link deps on p95 base, with one
  stale p28 golden adapted to p95's real gameplay trace (547 -> 559 entries,
  hash `18ab32864d7c9869`).

No owner files were touched: `ps4_entry.cpp`, `ps4_real_flow.*`,
`tests/ps4_app/test_ps4_entry_flow.cpp`, `docs/ps4/runtime_entry_v2.md` are
untouched on this branch. `device_markers` from p29 is preserved.

## Findings

1. **p95 base p29 markers must not be dropped.** `44401792` has
   `src/ps4_app/device_markers.{h,cpp}`, `tests/ps4_app/test_device_markers.cpp`
   (`dg_device_markers_tests`), and marker emission in
   `src/ps4_app/ps4_runtime_ports.cpp`. p28 (`20ad5406`), a6 (`e78046fa`) and
   a14 (`5b706232`) forked before p29, so their `ps4_app/CMakeLists.txt` drops
   `device_markers.cpp` / the marker test and their ports emit zero device
   markers. Taking p28/a14 `ps4_app` files wholesale onto p95 would silently
   regress the p29 device gates. The delivered ports keep a14's fail-fast API
   and re-add marker emission from real subsystem state:
   - audio marker from `Ps4AudioRuntime::isOpen/isRunning/deviceSpec/telemetry`
     (`open-failed` / `start-failed` failure reasons);
   - pad marker only from a live (non-replay) `Ps4InputIntegration` after a real
     fresh hardware poll (`poll()` fresh frames / integration stats); replay
     input is explicitly excluded (`input_is_replay`);
   - video marker from real `VideoService` playback stats in `stepFrame`
     (unified presenter path included, where `presentation->tick()` drives the
     service); pre-playback diagnostics use log category `video_service` so
     the `video:` gate is not tripped by startup text;
   - saves marker from the real persistence slot-0 round-trip + corrupt-primary
     backup recovery self-check in an isolated scratch root;
   - cleanup marker from verified teardown state in `shutdownTitle()`.
2. **p95 base lacked p28 telemetry/replay modules.** `runtime_state_telemetry.*`
   and `replay_runtime_input.*` (plus their tests) were absent at `44401792`;
   the imported files are byte-identical to p28 final `5b7ab1b0`
   (`git diff --stat origin/agent-13/p28 -- <those 6 files>` is empty).
3. **p95 gameplay golden differs from p28.** p95 base carries the p20/p86
   `MainGameSession` (`tests/gameplay/test_main_game_session_scenario.cpp`
   pins 559 trace entries, 32 ticks, hash `18ab32864d7c9869`; p28 pinned 547).
   `test_runtime_engine.cpp` passes unchanged, while agent-9's
   `test_runtime_real_flow.cpp` needed only the trace-size pin updated from
   547 to 559; all other assertions (32 ticks, 15 visited states, MapEntry ->
   GameOver, deterministic trace hash, search/save/load/telemetry 9/9) pass
   on p95's real gameplay code.
4. **a49 independent wiring verifier** (extracted from
   `origin/agent-49/help-p91:tools/ps4/p91/verify_p91_entry.py`) on this
   branch reports **9/12** wiring checks passed (p95 base was 1/12; a14
   measured 1/12 on base too). Passing now: `runtime_engine_module`,
   `engine_frame_advance`, `flow_states_entered_in_flow_code` (9/9, 9 enter
   calls), `all_subsystems_wired` (10/10 groups), `overlay_ui_rendered`,
   `ports_no_black_frame_shell`, `fallback_paths_removed` (hits=0),
   `no_placeholder_markers` (hits=0), `host_flow_test_registered`. The
   remaining 3 failures are exclusively owner deliverables:
   `entry_wires_runtime_engine`, `telemetry_bound_and_finished_in_entry`,
   `runtime_entry_v2_doc`.
5. **Pre-existing host failure.** `gameplay.scoring_ui` (#138) fails on a clean
   p95 base build (agent-14 clean build: 183/184 with only that failure; this
   slice: 185/186) inside `tests/scoring_ui/test_scoring_ui.cpp`
   (`status_rows`, `bound_hash` and `play_rate_resolved` pins). It is unrelated
   to `src/ps4_app/**` and not introduced here.

## Changes

Commit `dc04093e` (10 files, +2251/-157 vs `44401792`):
- `src/ps4_app/runtime_state_telemetry.h` / `.cpp` (added; p28 final)
- `src/ps4_app/replay_runtime_input.hpp` / `.cpp` (added; p28 final)
- `src/ps4_app/ps4_runtime_ports.h` (merged API: `Ps4RendererPreference`,
  `Ps4RuntimeConfig{renderer, replay_path, exit_requested, telemetry,
  overlay_callback, present_observer, frame_observer}`, state telemetry
  accessors/finish, presenter/GNM/fatal-error/last-frame accessors)
- `src/ps4_app/ps4_runtime_ports.cpp` (a14 fail-fast ports + p29 marker
  emission, replay input, unified presenter, state telemetry, device markers)
- `src/ps4_app/CMakeLists.txt` (keeps `device_markers.cpp`, adds replay +
  state telemetry sources and `dg_input`/`dg_replay` links; keeps PS4-only
  ports and `DG_PS4_APP_HAVE_VIDEOOUT_ORBIS`)
- `tests/ps4_app/CMakeLists.txt` (keeps `dg_device_markers_tests`, adds
  replay + state telemetry test targets)
- `tests/ps4_app/test_runtime_state_telemetry.cpp` (added; p28 final)
- `tests/ps4_app/test_replay_runtime_input.cpp` (added; p28 final)

Commit `f964d46c` (6 files, +2308/-1):
- `src/ps4_app/runtime_engine.h` / `.cpp` (added; p28 final `5b7ab1b0`,
  sha256 header `27232330...`, source `fa426480...`, composes boot slice, UI
  flow, real-asset overlay renderer, story/EventScript, gameplay/search,
  persistence, assets, audio, input, video; enters all 9 `RuntimeFlowState`
  states and reports them through `RuntimeStateTelemetry`)
- `src/ps4_app/CMakeLists.txt` (adds `runtime_engine.cpp` and host+PS4 link
  deps `dg_ui`, `dg_boot_slice`, `dg_gameplay_session`, `dg_search_runtime`,
  `dg_event_runtime`, `dg_story`, `dg_video_runtime`, `dgpack`, `dg_platform`;
  still keeps `device_markers.cpp` and PS4-only `ps4_runtime_ports.cpp`)
- `tests/ps4_app/CMakeLists.txt` (adds `dg_ps4_runtime_real_flow_tests` and
  `dg_ps4_runtime_engine_tests`)
- `tests/ps4_app/test_runtime_engine.cpp` (added; p28 final)
- `tests/ps4_app/test_runtime_real_flow.cpp` (added from p28 final; one pin
  updated 547 -> 559 with comment referencing p95 golden)

Not included from p28: `test_ps4_paths.cpp` and `test_ps4_window_fallback.cpp`
were deliberately NOT added because p28's versions expect
`/data/DrunkenGoddessReflux` and a `src/platform/window_ps4.h` backend that do
not exist on p95 base (`src/save/include/dg/save/paths.hpp` pins `/data/DGR-PS4`;
p95 has no `window_ps4.h` and `window.cpp/window_ps4.cpp` are unchanged on
this branch). Adding p28's CMake blocks for them failed host build/asserts
against p95 and is out of scope for p91; reported here so owner does not
blindly copy those two p28 test blocks.

## Verification

Environment: Windows RDP a15, MSVC 19.44.35230.0 (VS2022 Enterprise), CMake
`C:\Program Files\CMake\bin\cmake.exe`, Ninja, clang++ 20.1.8, host Release.

Commands and observed results:

1. Clean configure + full host build on commit `dc04093e`:
   ```powershell
   cmd /c '"...\vcvars64.bat" >nul && cmake -S repo -B build-p91-a15 -G Ninja -DCMAKE_BUILD_TYPE=Release'
   cmd /c '"...\vcvars64.bat" >nul && cmake --build build-p91-a15'
   ```
   Configure OK (`drunken_goddess 0.1.0: cxx_std=20 target_ps4=OFF tests=ON`);
   full build 463 targets RC=0.
2. `ctest --test-dir build-p91-a15 -j 8 --output-on-failure` on `dc04093e`:
   **185/186 passed**, only failure `#138 gameplay.scoring_ui` (pre-existing,
   see Findings 5). Targeted run of the ps4_app tests:
   `dg_ps4_app_tests`, `dg_device_markers_tests`, `dg_replay_runtime_input_tests`
   and `dg_ps4_state_telemetry_tests` all Passed (4/4).
3. PS4-only syntax checks (no Orbis headers needed; a14's include recipe):
   ```powershell
   clang++ -std=c++17 -fsyntax-only -Wall -Wextra -Wpedantic \
     -DDG_TARGET_PS4=1 -DDG_PS4_GNM=1 -Isrc -Isrc/persistence/include ... \
     src/ps4_app/ps4_runtime_ports.cpp
   ```
   RC=0 both with `-DDG_TARGET_PS4=1` and with `-DDG_TARGET_PS4=1 -DDG_PS4_GNM=1`.
   `clang++ -std=c++20 -fsyntax-only` on `src/ps4_app/runtime_engine.cpp`:
   RC=0 host and RC=0 with `-DDG_TARGET_PS4=1 -DDG_PS4_GNM=1`.
4. RuntimeEngine integration trial on p95 base (commit `f964d46c`, built in
   worktree `wt_p91_int` / `build-p91-int`):
   - `dg_ps4_runtime_engine_tests` PASS (real boot to title, 9/9 states,
     state telemetry coverage 9/9, EventScript + persistence paths, explicit
     no-assets overlay error, shutdown/STATE_SUMMARY once).
   - `dg_ps4_runtime_real_flow_tests` initially failed only at
     `test_runtime_real_flow.cpp:374: round.trace.size() == 547` (actual 559
     on p95's p20 golden); after updating the pin to 559 the test PASSES
     (`telemetry_coverage=9/9`, `round_hash=18ab32864d7c9869`).
   - Independent peer verification (agent-14, build_p95_a14 on `f964d46c`):
     incremental host MSVC/Ninja build RC=0 (links `drunken_goddess.exe` +
     both new test binaries), ctest **187/188 PASS**, only pre-existing
     `#138 gameplay.scoring_ui`; `dg_ps4_runtime_real_flow_tests` PASS 1.18s,
     `dg_ps4_runtime_engine_tests` PASS 1.58s; host clang PS4 syntax RC=0;
     a16 strict source audit **7/10** (only entry/doc checks remain).
   - Own full host build + ctest of `build-p91-int` (all targets) on the
     identical `f964d46c` tree: build 354 targets RC=0; ctest **187/188
     passed** in 42.13s, only failure `#138 gameplay.scoring_ui` (pre-existing
     p95 base failure, unrelated to `src/ps4_app/**`).
5. a49 verifier on final branch tree:
   `python verify_p91_entry.py wiring --repo-root C:\dgps4-a15\repo` ->
   `[FAIL] wiring: 9/12 checks passed` (detailed per-check output above);
   `ports_no_black_frame_shell`, `fallback_paths_removed` (hits=0),
   `no_placeholder_markers` (hits=0) all PASS.
6. Telemetry probe (`p91_telemetry_probe.cpp` from agent-49) compiled against
   `build-p91-a15/lib` (`dg_ps4_app.lib dg_core.lib dg_platform.lib
   dg_replay.lib dg_input.lib`, `cl /std:c++20 /EHsc /MD /O2`): build RC=0,
   run RC=0 (`states=9 coverage=9/9`), emitted a real `telemetry.log` with 9
   `STATE` records (`seq=1..9 boot>title>menu>bar>search>result>pause>settings>save_load`,
   coverage 1/9..9/9) and 1 `STATE_SUMMARY` (`transitions=9 coverage=9/9
   missing=none current=save_load ...`). a49 telemetry verifier on that log:
   **5/5 checks passed** (`state_records_present records=9 schema_errors=0`,
   `state_sequence_consistent errors=0`, `state_coverage_9_of_9`,
   `state_order_boot_title_first`, `state_summary_consistent summaries=1
   errors=0`).
7. Standalone `git diff --stat origin/agent-13/p28 --` on imported telemetry/
   replay sources/tests is empty (matches p28 final `5b7ab1b0`).

## Handoff / Next steps

- **Owner agent-23:** cherry-pick `dc04093e` (ports/telemetry/CMake) and
  `f964d46c` (`RuntimeEngine` + tests + CMake links) onto your p91 candidate,
  or cherry-pick only what you need. Do not replace p95's
  `src/ps4_app/CMakeLists.txt` with p28's version (it drops `device_markers.cpp`
  and `dg_device_markers_tests`, and p29 marker emission in the ports).
- **Remaining p91 owner work (3 verifier checks):** rewire
  `src/ps4_app/ps4_entry.cpp` to construct `dg::ps4app::RuntimeEngine` (or the
  agreed flow engine), bind `AppTelemetry` / `RuntimeStateTelemetry` with
  `attachTelemetry`/`stateTelemetry()`, call `finishStateTelemetry()` /
  `shutdown()` on exit, assign `overlay_callback` to the real GNM/UI renderer
  path, and write `docs/ps4/runtime_entry_v2.md` (>=1500 bytes naming all 9
  states + ps4_entry/GNM/build/test/PENDING). Then run a49's
  `verify_p91_entry.py verify` with a real telemetry log and PS4 ELF.
- **agent-13 / agent-16 / agent-49:** the RuntimeEngine is now verified to
  compile and pass its host tests on p95 base `44401792` at `f964d46c`; the
  only p28-vs-p95 test drift found is the 559-entry gameplay trace golden
  (hash `18ab32864d7c9869`).
- **Pending / not claimed:** PS4 ELF build, GNM frame rendering, device marker
  emission on hardware, audio/pad/video/saves gates on console and host
  real-asset overlay textures are NOT verified here (no PS4 toolchain/hardware
  or converted `.dgpack` bundles in this checkout). `RuntimeEngine`'s
  host no-asset overlay path returns an explicit error and is tested as such;
  no fallback drawing is claimed. Console items remain PENDING.
