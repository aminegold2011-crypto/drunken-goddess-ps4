# Host runtime application shell (task r11)

Status: implemented and host-tested. Owner task: `r11` (agent-51).

The unified host executable is `dg_runtime` (`src/runtime/app_main.cpp`), built
from the static library `dg_runtime_app` (alias `dg::app`) in
`src/runtime/CMakeLists.txt`. It is host-only: it is configured when the full
root module set is available and skipped on `DG_TARGET_PS4` builds. The r21/r25
runtime video/A/V library formerly named `dg_runtime` is now
`dg_video_runtime` (alias `dg::runtime`), still tested standalone by
`tests/runtime` (`dg_runtime_tests`).

The shell is deterministic and headless by default: fixed timestep, fixed-size
software or null renderer, scripted input, offline audio mix, trace and golden
manifests. A native window is available only through `--windowed`.

## 1. Targets and source map

| Target / file | Responsibility |
| --- | --- |
| `dg_runtime_app` (`src/runtime/*.cpp` except `app_main.cpp`) | Host app static library: CLI parsing, input script DSL, AssetRegistry mount/boot adapter, offline audio, app scene/state cards, optional window, session driver, self-tests. |
| `dg_runtime` (`src/runtime/app_main.cpp`) | Host executable (`run_runtime_app(argc, argv, std::cout, std::cerr)`). |
| `dg_runtime_app_tests` (`tests/runtime_app/test_runtime_app.cpp`) | 17 `DG_TEST` unit/integration tests + 6 CTest entries (one test binary + 5 CLI actions). |
| `src/runtime/app_options.{h,cpp}` | `AppOptions`, `AppAction`, `AppBackend`, `parse_app_options`, `app_usage_text`. |
| `src/runtime/input_script.{h,cpp}` | Deterministic input script parser (`idle`/`keys`/`hold`/`press`). |
| `src/runtime/app_assets.{h,cpp}` | AssetRegistry mount + probe + `RegistryBootAssetSource`. |
| `src/runtime/app_audio.{h,cpp}` | `AppAudio` deterministic offline mixer wrapper + synthetic UI tones. |
| `src/runtime/app_scene.{h,cpp}` | `AppScene` D04 render sink + TrueType text renderer (build-time synthetic fixture face, else host system Latin face; no bitmap fallback), state cards, and clean-room gameplay/pause/settings overlay states. |
| `src/runtime/app_window.{h,cpp}` | Optional `dg::platform::Window` wrapper for `--windowed`. |
| `src/runtime/runtime_app.{h,cpp}` | `run_runtime_session()`, golden compare, `run_runtime_app_self_tests()`, process entry dispatch. |
| `src/runtime/app_selftest.cpp` | App smoke checks printed by `--self-test` (added to core self-tests). |

`src/runtime` is added to the root build after gameplay, UI, loc_ui,
persistence and settings_ui. `src/runtime/CMakeLists.txt` checks for every
required dependency target and skips `dg_runtime_app`/`dg_runtime` with a status
message when built standalone (for example `tests/runtime`).

## 2. Integrated modules

| Module / target | How r11 uses it |
| --- | --- |
| `dg_core` / `dg_core_state` | `AppTelemetry`, `Logger`/log levels, `SelfTest`, `StateMachine` + `State`, version banner. |
| `dg_platform` | Default path resolution, native window creation/polling for `--windowed`. |
| `dg_input` | `ScriptedInputBackend` + `InputManager` mapping raw keys to logical `Confirm`/`Cancel`/navigation/menu actions. |
| `dg_render` | `Renderer` software/null backends, window resize, `captureFrame`, screenshot save (`.ppm`/`.png`). |
| `dg_ui` / `dg_text` | `D04RenderSink` quads, `TextRenderer` with a real TrueType `FontStack` (synthetic build-time fixture face on host, else host system font; empty stack draws no glyphs), scene cards. |
| `dg_audio` | `Mixer` rendered offline at 48 kHz; deterministic synthetic confirm/cancel one-shot clips. |
| `dg_boot_sequence` | Canonical g06 `BootFlow` installed into the state machine; `BootConfig::game_defaults()`, `BootOptions`, `BootCallbacks`, `BootDependencies`, `MemoryBootSaveStore`, canonical phase/error/trace names. |
| `dg_loc_ui` / `dg_loc_ui_boot` | `LocUiRuntime::load_repo(data_root)` when data is present; `configure_boot_runtime()` and `make_boot_callbacks()` feed the boot language and localized strings. Absent data falls back to in-memory bindings. |
| `dg_persistence` | `resolve_persistence_paths()`, `PersistenceService::bootstrap()` (first-launch `config/settings.sav` + legacy migration), `PersistenceBootSaveStore` for `system.sav`. |
| `dg_assets` | `AssetRegistry::load()` mount from `--assets`, raw/stream entry loading, `CacheStats`, manifest summary. |
| `dg_video_runtime` (r21/r25) | `VideoService::loadManifest()` validates `--video-manifest` (and optional `--video-root`) via the r21 manifest report; `AvRuntime`/`AvLoopAdapter` are linked and available as the r25 loop seam. |
| `dg_replay` | `ShellReplayAdapter::verifyGolden()` for `--verify-replay-golden[=ENTRY]`. |
| `dg_story`, `dg_event_runtime`, `dg_bar_runtime`, `dg_search_runtime` | Linked into the unified app dependency closure so wave-3 runtime modules are available to the shell and stay part of the host build; their own module tests exercise them. |
| `dg_ui` r13 `ScreenManager` | Present in the root module set; r11's app states use `StateMachine` directly. See extension points. |

## 3. Command-line contract

Exit codes: `0` ok, `1` runtime error, `2` usage error, `3` golden mismatch,
`4` replay golden verification failed, `5` self-test failed.

Actions (mutually exclusive):
- `--help`, `-h` — print usage, exit 0.
- `--version`, `-V` — print `build_summary()` (version, platform, compiler, C++
  standard), exit 0.
- `--self-test` — run core self-tests plus r11 app checks (`--self-test` prints
  `[PASS]` lines and `self-test: passed=N failed=M`; exit 5 on failure).
- `--verify-replay-golden[=<entry>]` — verify `tests/replay/golden/manifest.json`
  (or `--replay-golden-manifest <file>`), entry filter optional; exit 4 on
  failure.

Simulation / artifacts:
- `--ticks <n>` (alias `--frames <n>`) — fixed ticks to run, default 120,
  range `1..100000000`.
- `--fixed-dt <seconds>` — finite, in `(0, 1]`, default `1/60`.
- `--script <file>` — input script, see §4.
- `--trace <file>` — write `dg_runtime_trace_v1` text.
- `--golden <file>` — write `dg_runtime_golden_v1` manifest.
- `--verify-golden <file>` — compare this run's golden manifest against a
  previously emitted file; mismatch returns exit 3 with a one-line diff summary.
- `--framebuffer <file>` — save final framebuffer (requires
  `--backend software`; `.ppm`/`.png`).

Data / modules:
- `--data-root <dir>` — localization/font/replay data root (autodetected from
  CWD or compiled repo root when omitted).
- `--assets <dir>`, `--manifest <name>` (default `manifest.json`) — mount an
  AssetRegistry root.
- `--strict-assets` — require boot asset ids to exist in the registry; non-strict
  uses `RegistryBootAssetSource` synthetic fallback and counts it in the trace.
- `--asset-probe <id>` — load one registry entry, report raw size/SHA-256 in the
  trace (`requires --assets`).
- `--save-dir <dir>`, `--cache-dir <dir>` — disk persistence root and optional
  cache override. Runs `PersistenceService::bootstrap()` before BootFlow. Cannot
  be combined with `--skip-boot-flow`.
- `--video-manifest <file>`, `--video-root <dir>` — validate an r21 prepared
  movies manifest; failure is runtime error exit 1.
- `--skip-boot-flow` — seed the in-memory boot save as already booted with a
  saved language, so BootFlow takes the skip path.
- `--skip-splash`, `--replay-boot-flow`, `--system-language <code>` — BootFlow
  switches/seed.

Presenter / core:
- `--backend <software|null>` (default `software`), `--width <w>`
  `--height <h>` (default 320x180, max 16384), `--windowed`,
  `--window-title <title>`.
- `--log-level <trace|debug|info|warn|error|fatal|off>`, `--log-file <file>`,
  `--no-telemetry`, `--telemetry-file <file>`, `-v/--verbose`, `-q/--quiet`.

Option parsing accepts `--flag=value` for value flags, rejects values on boolean
flags, rejects unknown flags, bare `--`, unexpected positional arguments, and
invalid combinations (e.g. `--cache-dir` without `--save-dir`, `--asset-probe`
without `--assets`, `--skip-boot-flow` with `--save-dir`, conflicting actions).

## 4. Deterministic session model

`run_runtime_session(options)` performs, in order:

1. Resolve data root; load `LocUiRuntime` if present.
2. Build `BootConfig`/`BootOptions`; when localization loaded, apply
   `configure_boot_runtime()` + `make_boot_callbacks()`.
3. Mount `--assets` if given and create the `RegistryBootAssetSource`; run
   optional `--asset-probe`.
4. Validate `--video-manifest` through `VideoService::loadManifest()`.
5. Set up persistence: disk `PersistenceService::bootstrap()` +
   `PersistenceBootSaveStore` for `--save-dir`, otherwise
   `MemoryBootSaveStore` (seeded as skipped when `--skip-boot-flow`).
6. Parse `--script` into raw frames and construct `ScriptedInputBackend`.
7. Initialise `Renderer` (software/null) + `AppScene` + `AppAudio` + optional
   `AppWindow` (`--windowed`).
8. Install `BootFlow` into a `StateMachine` with the title-action callback that
   replaces the stack with the gameplay state, pushes the settings overlay, or
   requests quit. App states: `gameplay`, `pause`, `settings` (small
   clean-room states in `app_scene.cpp`).
9. For each tick: poll window (if active; close requests quit, resize resizes
   the scene), consume one script frame, map input to boot events / `kConfirm`
   / `kCancel` / navigation / menu, trigger synthetic audio one-shots on
   Confirm/Cancel, step the state machine (`fixed_dt`), render one offline audio
   tick, render the frame (state card for boot/open states, app state renders
   itself), and append one `tick=` trace line. Stop early on quit.
10. Capture framebuffer SHA-256 and optional screenshot while the renderer is
    alive; collect module counters; emit boot trace entries, final asset line,
    summary lines, trace SHA-256, and golden manifest.

Input script DSL (`input_script.cpp`): `#` comments and blank lines ignored;
`idle [count]`; `keys <key> [<key>...]` (`none` = empty); `hold <key> [count]`;
`press <key>` = one held frame + one idle frame. Keys are case-insensitive:
`A..Z`, `Up`, `Down`, `Left`, `Right`, `Enter`, `Space`, `Escape`, `Backspace`,
`Tab`, `PageUp`, `PageDown`; aliases `confirm=Enter`, `cancel=Backspace`,
`menu=Escape`, `esc=Escape`, `return=Enter`. Script frame `i` is consumed by tick
`i+1`; after the script ends frames are empty.

## 5. Trace and golden formats

`dg_runtime_trace_v1` is LF-terminated UTF-8 text with no absolute paths,
timestamps or host-specific data:

- Header: literal `dg_runtime_trace_v1`, then a `config ...` key=value line
  (`ticks`, `dt`, `backend`, `width`, `height`, `windowed`, `script_frames`,
  `data=localization|memory`, `assets=mounted|none`, `save=disk|memory`,
  `boot_flow=1`, `skip_boot_flow`, `system_language`, `strict_assets`,
  `video_manifest=none|ok|failed`, `framebuffer=off|requested`).
- One `tick=NNNNNN state=... stack=... phase=... input=... pushes=... events=...
  transitions=... score=... action=... audio_frames=... audio_nz=...
  audio_blocks=... draws=... tris=... rects=... textq=...` line per tick.
- One `boot <n>|<state>|<event>|<phase>|<detail>` line per g06 BootFlow trace
  entry, using canonical `BootFlow::format_trace()` output.
- One `assets status=... entries=... packs=... loose=... manifest_version=...
  game=... build=... strict=... registry_loads=... fallback_loads=...
  missing=... [probe_id=... probe_size=... probe_sha256=...]` line after boot
  loads complete (`status=none` when no registry is mounted).
- Summary lines: `summary ...` (simulation/boot), `summary_audio ...`,
  `summary_render ...`, `summary_save ...`, `summary_video ...`.

`dg_runtime_golden_v1` is a canonical `key=value` manifest suitable for
`--verify-golden`: `trace_sha256`, `ticks_run`, `final_state`, `final_stack`,
`quit`, `boot_trace_hash` (16-char FNV-1a hex from `BootFlow::trace_hash()`),
`boot_error`, `boot_title_reached`, `boot_flow_persisted`, `boot_save_writes`,
`boot_active_language`, `score`, `confirms`, `cancels`, `pause_opens`,
`settings_opens`, `title_actions`, `entered_gameplay`, `opened_pause`,
`opened_settings`, `audio_blocks`, `audio_nonzero_blocks`, `audio_frames`,
`audio_one_shots`, `audio_peak`, `render_frames`, `render_draw_calls`,
`render_triangles`, `framebuffer_sha256`. Comparison LF-normalizes both files
and reports missing/extra keys and the first mismatches.

Verified reference headless run (GCC 14.2.0 MinGW, C++17, Release):
`--no-telemetry --data-root . --skip-boot-flow --skip-splash --ticks 24
--width 160 --height 90` produces `final_state=title`, `boot_error=None`,
`boot_trace_hash=cd83aba9915eee77`, `trace_sha256=bee2ceb3422c12d4cf7fa3d71d2711f8c48c0071963cb38bb368c0c877da65e2`,
`framebuffer_sha256=c283366bf10994cd9e38be4f4f3365b920933c5dc31a9243192060aa27a5d7b3`;
two consecutive runs produce byte-identical traces and golden files.

## 6. Extension points for later runtime tasks

- **New app states / screens (r13 `ScreenManager`, gameplay UI).** Add state
  factories next to `make_gameplay_state` / `make_pause_state` /
  `make_settings_overlay_state` in `app_scene.{h,cpp}` and share counters via
  `AppSharedState`; route title actions through `callbacks.on_title_action` in
  `runtime_app.cpp`. `AppScene` already exposes `beginFrame`/`endFrame`,
  `drawRect`, `drawText`, `drawStateCard`, `resize`, and frame stats.
- **Event runtime (r14) and bar/search features (r16/r18).** The libraries are
  already linked into `dg_runtime_app`; attach them inside the gameplay state
  (or a new controller state) using `AppSharedState` for counters and the
  persistence `PersistenceService` paths resolved in step 5. Keep the trace
  schema additive (`key=value`) so existing golden files stay comparable.
- **Audio/video playback loop (r25 `AvLoopAdapter`).** Replace or wrap the
  manual fixed-step loop block with an `AvLoopAdapter` instance configured with
  the software/null renderer and `AppAudio::mixer()`; the adapter owns
  deterministic `ManualPlatformTimer` scheduling when requested. Per-tick trace
  fields can be fed from `AvLoopFrame`.
- **Asset sources.** Implement `dg::gameplay::boot::BootAssetSource` (see
  `RegistryBootAssetSource` for an example) and swap `deps.assets` in
  `runtime_app.cpp`; stream entries are loaded through
  `AssetRegistry::stream_chunk_count()`/`stream_chunk()`.
- **Save stores.** Pass any `BootSaveStore` implementation into
  `BootDependencies::save_store`; disk persistence already uses
  `PersistenceBootSaveStore` with r28 `PersistenceService::bootstrap()`.
- **CLI additions.** Add fields in `AppOptions`, parsing/validation in
  `app_options.cpp`, usage text, and tests in `tests/runtime_app`. Keep exit
  codes stable.
- **Renderers / presenters.** `AppOptions::backend` selects `BackendKind` in
  `runtime_app.cpp`; new host backends can be added there without touching app
  states since they draw through `dg::render::Renderer`. `--windowed` uses
  `AppWindow` over `dg::platform::Window`; other presenters implement the same
  poll/resize/close contract.
- **Trace/golden consumers.** `RuntimeRunResult` exposes all counters and
  artifact text for tests or future tools; `compare_golden_manifests()` is
  reusable for golden CI checks.

## 7. Build and test

Root build (root CMakeLists adds `tests/runtime_app` under `DG_BUILD_TESTS`):

```sh
cmake -S . -B build/host -DDG_CXX_STANDARD=17 -DDG_BUILD_TESTS=ON
cmake --build build/host --parallel
python tools/ci/host_test_inventory.py --build-dir build/host --cxx-standard 17
ctest --test-dir build/host --output-on-failure
```

Inventory group `runtime_app` requires `dg_runtime_app_tests`,
`dg_runtime_cli_help`, `dg_runtime_cli_version`, `dg_runtime_cli_self_test`,
`dg_runtime_cli_replay_golden`, and `dg_runtime_cli_bad_flag`. Windows MSVC
uses the same commands with `-G "Visual Studio 17 2022" -A x64` and
`--config Release` (`ctest -C Release`). Both GCC and MSVC are verified at
`DG_CXX_STANDARD=17` and `20`.

Note: `src/gameplay/bar_runtime_loader.cpp` no longer declares a namespace alias
named `internal`; MSVC rejects it with C2386 because the enclosing namespace
already has a nested namespace `internal` (GCC accepted it). This one-line
compatibility fix is required for the host matrix.

## 8. Known limits

- The default loop is the r11 manual fixed-step loop; it does not yet play
  videos or use `AvLoopAdapter` (optional `--video-manifest` validation only).
- Audio in headless runs is synthetic (sine one-shots triggered by input); no
  game audio assets are loaded or committed.
- `--windowed` relies on the platform window backend being present on the host;
  headless CI runs use the default no-window path.
- PS4 builds compile the underlying modules and `dg_video_runtime`; the app
  shell executable is host-only and skipped when `DG_TARGET_PS4` is set.
