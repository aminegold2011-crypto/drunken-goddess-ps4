# p91 — PS4 entry real-flow wiring & runtime_entry_v2.md (helper agent-6: fail-fast runtime ports)

## Summary

- Role: p91 HELPER agent-6. Owner agent-23 assigned this disjoint slice in `#p91`
  at 2026-12-30T16:29:19Z: *"YES please push helper commit for fail-fast cleanup
  in ps4_runtime_ports.cpp (P3/P4/P6/P8 + P5 GNM required/Auto no
  Software-Null fallback) on branch agent-6/help-p91, keep
  overlay_callback/frame_observer/stateTelemetry API intact; ping sha."*
- Helper branch: `agent-6/help-p91`, based on p28 WIP
  `origin/agent-13/p28` = `20ad5406c69a530dd7d48cb55086854796d623eb`
  (same base as owner `agent-23/p91`).
- Delivered fail-closed behavior in the concrete PS4 runtime ports: required
  persistence, assets, audio, input, video manifest and GNM rendering now fail
  with `log_error` + `*error` instead of warning and continuing; the renderer
  requires the real GNM backend (no Auto -> Software/Null fallback, explicit
  Software/Null rejected); a frame-submit failure is latched as a fatal runtime
  error, stops `exitRequested()` and is exposed through a new `fatalError()`
  accessor for the entry point to return a non-zero exit code.
- Untouched by this commit (owner a23's slice): `src/ps4_app/ps4_entry.cpp`,
  `runtime_engine.*`, `runtime_facade.*`, runtime state telemetry impl,
  `docs/ps4/runtime_entry_v2.md`, tests, and all API members
  `overlay_callback` / `present_observer` / `frame_observer` /
  `stateTelemetry()` / `attachTelemetry()` / `finishStateTelemetry()`.

## Findings

Audit of the p28 WIP `20ad5406` delivered to `#p91` (2026-12-30T16:28Z) and
reproduced with agent-16's strict audit tool
(`origin/agent-16/help-p28 @109ad320`, `tools/ps4/p28/agent16/entry_audit.py`):

- Strict `source` audit on `20ad5406`: **1/10 checks passed** (only
  `no_placeholder_markers` passed, hits=0). `ps4_entry.cpp` is still the s12
  `RuntimeFacade` service shell (no `RuntimeEngine` hook, 0/9
  `RuntimeFlowState` enters, `attachTelemetry`/`finishStateTelemetry` never
  called, `overlay_callback` never assigned, no engine tick, no
  `docs/ps4/runtime_entry_v2.md`, no real-flow test registered in
  `tests/ps4_app`).
- `ps4_runtime_ports.cpp` findings P3/P4/P5/P6/P8 (the slice owned here):
  - P3: `preparePackage` did `(void)error;`; persistence
    `ensure_directories()` and `bootstrap()` failures only logged warnings;
    asset mount failure logged `"continuing without mounted assets"` and
    returned `true`.
  - P4: audio `openWithMixer()` / `start()` failures logged `"continuing
    without audio"` and returned `true`; `make_ps4_runtime_input()` returning
    null logged `"continuing without input"` and returned `true`; missing
    movie manifest logged `"video service idle"` and returned `true`.
  - P5: renderer selection mapped `Auto` to `Software`/`Null` when
    `DG_PS4_GNM` was not compiled; explicit `Software`/`Null` preferences were
    accepted (Null is only a headless command tracker, not a renderer).
  - P6: frame submit/overlay failure logged one warning
    (`"frame submit failed (further errors suppressed)"`) and kept looping
    silently with no error propagation.
  - P8: live `Ps4RuntimeInput::start()` returning `false` only logged
    `"PS4 runtime input started; waiting for user/pad"` and continued.
- Owner-kept findings not changed here: E1–E5 (entry wiring, telemetry binding,
  overlay assignment, engine tick, replay error exit code), P1 (non-presenter
  `renderer.beginFrame(Color::black())` branch + optional overlay in
  `stepFrame`), P2 (`exitRequested()` only checks replay finished/error), P7
  (`enterInteractive()` only logs `has_game_save` and returns true).
- Further note: `initializePlatform()` also warned and continued when
  `ensureAppDirectories()` failed; made fail-fast for consistency with P3.

## Changes

Files changed (2 files, +131/-108):

- `src/ps4_app/ps4_runtime_ports.cpp`
  - `Impl`: replaced `bool render_error_logged` with `std::string fatal_error`
    (first fatal post-startup runtime error).
  - `initializePlatform()` (L129-143): `ensureAppDirectories()` failure now
    logs `log_error("platform", ...)`, sets `*error`, returns `false`.
  - `preparePackage()` (L144-207): removed `(void)error;`. Persistence
    `ensure_directories()` failure -> `"persistence ensure_directories failed: ..."`,
    `bootstrap()` failure -> `"persistence bootstrap failed: ..."`, asset mount
    failure -> `"asset manifest mount failed: ..."`; each logs `log_error`,
    sets `*error`, returns `false`.
  - `prepareTitle()` (L209-436):
    - P5: rejects `Ps4RendererPreference::Software`/`Null` with
      `"PS4 runtime requires the real GNM renderer; Software|Null backend is
      not allowed"`; when `!kGnmCompiledIn` (no `DG_PS4_GNM`) rejects Auto/Gnm
      with `"PS4 GNM renderer required but this build was configured with
      DG_RENDER_PS4_GNM=OFF (no Software/Null fallback)"`. Successful path is
      always `BackendKind::Ps4Gcm`; GNM init failure still returns `*error`
      from `renderer.initialize`.
    - P4 audio: `openWithMixer()` failure -> `log_error("audio", "PS4 audio
      runtime open failed: ...")`, `*error`, return `false`;
      `start()` failure -> close + reset + `log_error("audio", "PS4 audio
      runtime start failed")`, `*error`, return `false`.
    - P4/P8 input: `make_ps4_runtime_input()` null -> `*error="make_ps4_runtime_input
      returned null (input required)"`, return `false`; live `start()` false ->
      `*error="PS4 runtime input failed to start (user/pad not ready)"`, return
      `false`; success logs `"PS4 runtime input ready"`. Replay path failure
      behavior unchanged (already fail-fast).
    - P4 video: if `enable_video` and no candidate manifest loaded, logs
      `"movie manifest required but none loaded (video enabled); searched:
      <candidates>"`, sets `*error`, returns `false` (previously logged
      `"video service idle"` and returned true).
  - `stepFrame()` (L512-517): on `!frame_ok`, latches first
    `fatal_error = render_error.empty() ? "frame submit failed" : render_error`
    and logs `log_error("render", "frame submit failed: " + fatal_error)`; no
    longer suppresses and continues.
  - `exitRequested()` (L538-548): returns `true` immediately when
    `fatal_error` is non-empty (existing replay-finished/error checks kept).
  - Added `Ps4RuntimePorts::fatalError()` (L633-635) definition.
- `src/ps4_app/ps4_runtime_ports.h`
  - Updated `Ps4RendererPreference` and `Ps4RuntimeConfig::renderer` /
    `software_renderer` comments: GNM required, Software/Null rejected,
    `software_renderer` retained only for source compatibility and ignored.
  - Added `const std::string& fatalError() const noexcept;` accessor.
  - All existing config callbacks and telemetry methods kept source-compatible.

No changes to `ps4_entry.cpp`, telemetry, docs, tests, or `runtime_engine.*`.

## Verification

All commands run in `C:\dgps4-a6\repo` at helper branch HEAD unless noted.

1. **PS4 ports syntax/type check (host clang, PS4 target defines)** —
   `clang version 20.1.8` (`C:\Program Files\LLVM\bin\clang++.exe`), with
   include paths `-Isrc -Isrc/persistence/include -Isrc/audio/include
   -Isrc/audio_session/include -Isrc/save/include -Isrc/story/include
   -Isrc/replay/include -Isrc/video -Isrc/video/include -Isrc/render/include
   -Isrc/avsync -Isrc/assets/include`:
   - `-std=c++17 -fsyntax-only -Wall -Wextra -Wpedantic -Werror
     -DDG_TARGET_PS4=1 -DDG_PS4_GNM=1 src\ps4_app\ps4_runtime_ports.cpp`
     -> exit `0` (no warnings).
   - same without `-DDG_PS4_GNM=1` (`DG_RENDER_PS4_GNM=OFF` path) -> exit `0`.
   - `git diff --check` -> exit `0`.
   - Limit: this is a host syntax/type check of the PS4-only translation unit
     (it is excluded from host CMake builds by `DG_TARGET_PS4`); full
     OpenOrbis compile/link is p92's GNM-ON ELF build and was not observed here.
2. **Forbidden shell/fallback phrase scan** on
   `src/ps4_app/ps4_runtime_ports.{cpp,h}`:
   `continuing without` = 0, `waiting for user/pad` = 0,
   `further errors suppressed` = 0, `video service idle` = 0,
   `continuing` = 0, `suppressed` = 0, `placeholder` = 0.
   (`no Software/Null fallback` appears only in error text/comments.)
3. **Independent strict source audit** (agent-16 `entry_audit.py` from
   `origin/agent-16/help-p28 @109ad320`, 14/14 tool unit tests OK earlier)
   run against the edited tree (`source --repo-root .`):
   `[FAIL] source: 1/10 checks passed` — unchanged from the `20ad5406` baseline
   because `ps4_entry.cpp`, `runtime_entry_v2.md` and host flow tests are
   owner a23's remaining slice; `no_placeholder_markers` passed (hits=0).
   Evidence JSON kept at
   `C:\Users\RDP\AppData\Local\Temp\opencode\p91a6\source_after_ports.json`
   (untracked temp; baseline at `source_20ad5406.json`).
4. **Host ps4_app test targets** (MSVC/Ninja build dir configured at
   `C:\Users\RDP\AppData\Local\Temp\opencode\p91a6\build-host`, Release,
   `DG_BUILD_TESTS=ON`; VS 2022 Enterprise `vcvars64.bat`):
   `cmake --build <dir> --target dg_ps4_app_tests dg_replay_runtime_input_tests
   dg_ps4_paths_tests dg_ps4_window_fallback_tests dg_ps4_state_telemetry_tests`
   built 128/128 steps and linked all 5 executables, then `ctest -R`:
   **100% tests passed, 0 tests failed out of 5** (`dg_ps4_app_tests`,
   `dg_replay_runtime_input_tests`, `dg_ps4_paths_tests`,
   `dg_ps4_window_fallback_tests`, `dg_ps4_state_telemetry_tests`, each 0.01 s).
   Log: `C:\Users\RDP\AppData\Local\Temp\opencode\p91a6\host_ps4_app_tests.log`.
   Note: the host build does not compile `ps4_runtime_ports.cpp`
   (`DG_TARGET_PS4`-only); item 1 is the compile check for those edits.

## Handoff / Next steps

- **Owner a23** (branch `agent-23/p91`): cherry-pick/merge `agent-6/help-p91`
  (2 files: `ps4_runtime_ports.{cpp,h}`). After the pump returns in the wired
  entry, check `ports.fatalError()` and return non-zero when non-empty so P6
  frame errors surface as process failure; keep `enterInteractive` / engine
  wiring (P7), overlay + engine tick (P1/E3/E4), telemetry binding (E2), replay
  error exit code (E5) and `docs/ps4/runtime_entry_v2.md` on your slice.
- **Behavioral notes for integration**:
  - P8 makes live input `start()` false fatal at `prepareTitle`; this means a
    resolvable PS4 user + open pad is required before title start. If hot-plug
    tolerance is desired later, move readiness wait into the boot/title state
    rather than re-adding a warn-and-continue path.
  - Video is required when `enable_video=true` (default): the package must
    stage `/app0/movies/prepared_movies_manifest.json` (or the two probe
    fallbacks / explicit `movies_manifest_path`); diagnostic runs can set
    `enable_video=false`.
  - Software/Null renderer preferences are rejected; p92 must build with
    `DG_RENDER_PS4_GNM=ON` (`DG_PS4_GNM=1`) so `Auto`/`Gnm` resolves to
    `BackendKind::Ps4Gcm`.
- **p92 (a48/a54)**: compile/link `ps4_runtime_ports.cpp` in the GNM-ON ELF
  after p91 lands (host check only verified both `DG_PS4_GNM` paths here);
  coordinate the final ELF sha and strict `entry_audit.py` source/elf/state
  runs after a23 finishes `ps4_entry.cpp`.
