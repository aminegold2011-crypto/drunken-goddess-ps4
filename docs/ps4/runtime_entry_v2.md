# PS4 Runtime Entry v2 — real recovered flow, wiring, and telemetry

Task: `p91` (wave-5 real port, split from `p28`). This document describes the
v2 entry contract that replaces the s12 `RuntimeFacade` service shell and
black-frame loop with the recovered real game flow driven by `RuntimeEngine`.

## Scope and source of truth

- The original Windows shipping runtime (`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`)
  and cooked data are the behavioral source of truth; recovered modules live in
  `src/bootslice`, `src/ui`, `src/event_runtime`, `src/gameplay`, `src/runtime`,
  `src/persistence`, `src/input`, `src/assets` and `src/core`.
- `src/ps4_app/runtime_engine.{h,cpp}` composes those modules into the
  canonical nine-state flow used by the PS4 entry point.
- `src/ps4_app/ps4_entry.cpp` is the PS4/OpenOrbis process entry: it wires the
  real `RuntimeEngine`, `AppTelemetry`, the renderer overlay sink and the
  platform lifecycle hooks into the recovered flow. It does not render a
  synthetic black frame or run a placeholder service loop.
- `src/ps4_app/runtime_state_telemetry.{h,cpp}` is the host-testable STATE
  observer bound to the engine; it emits real telemetry records for every
  state transition.

## Entry flow (nine canonical states)

The entry flow covers, in order:

`boot` (Boot) → `title` (Title) → `menu` (Menu) → `bar` (Bar) → `search`
(Search) → `result` (Result) → `pause` (Pause) → `settings` (Settings) →
`save_load` (SaveLoad)

| State | Recovered driver |
|---|---|
| `boot` | `dg::bootslice::run_boot_slice` (converted boot config, title-event scripts, logo video metadata, localization) |
| `title` | `BootFlow` to title + UI flow mount (`title_default` scenario) |
| `menu` | new-game profile setup + `difficulty_select` UI scenario |
| `bar` | `MainGameSession` full-round gameplay scenario (32 ticks, 15 visited states, trace golden size 559 / hash `18ab32864d7c9869`) |
| `search` | `SearchRuntime` + `SearchMode` UI scenario |
| `result` | search resolution (`win`/loss outcome) and result UI |
| `pause` | pause/game-menu scenario with real UI flow bindings |
| `settings` | settings UI scenario |
| `save_load` (SaveLoad) | `PersistenceService` DGRS profile/game save + load round-trip |

`RuntimeEngine::initialize()` mounts the converted asset registry, persistence
service (`save_root` or platform default), real font atlas over the recovered
layout set, UI `WidgetCatalog` + `UiFlowRuntime` over the committed extracted
layouts and `analysis/ui/runtime/p18_flow_bindings.json`, EventScript
`ScriptVm`/`RuntimeAdapter` + story bundle, `SearchRuntime`, audio cue manifest,
video manifest and `InputManager`.

On PS4 the engine is configured fail-closed:

- `asset_root = /app0/assets`
- `repo_root = /app0` (converted UI/font/story data staged under `/app0`)
- `allow_missing_assets = false`: missing converted bundles fail
  `initialize()` with an explicit error instead of silently entering a
  placeholder shell.

`RuntimeEngine::start()` runs the real boot slice from `boot` to `title`;
each frame `RuntimeEngine::tick(dt)` advances UI animation/timers, input,
video presentation, audio cues and the gameplay scenario, then invokes the
overlay callback so the current recovered screen is presented through the real
renderer path (GNM/D04 render sink; the host tests use `SoftwareQuadSink`).

## Removed shell and fallback behavior

The previous s12 service shell (state machine only, timer-driven synthetic
frames, black-frame loop without recovered content) is removed from the v2
entry path:

- No placeholder blocks, synthetic frame timing, stub decode hooks or 5x7
  fallback glyphs are used to fake a running game.
- When converted dgpack textures or font atlas pages are absent,
  `RuntimeEngine::renderOverlay()` returns an explicit failure and issues zero
  draws; it never paints a black or synthetic frame.
- With `allow_missing_assets = false` (PS4 packaged mode), initialization
  fails fast on missing bundles, missing font atlas, missing UI catalog/bindings
  or missing texture index.
- Recovery/hook tokens such as `--console-commands-check`, `--simulate-fatal`,
  memory measurement (`measure_file_bytes` and the 300-frame memory snapshot)
  and the p29 `device_markers.{h,cpp}` contract are preserved in the entry
  point.

## Telemetry

`RuntimeEngine` exposes `attachTelemetry(dg::core::Telemetry*)`; the PS4 entry
binds `AppTelemetry::telemetry()` before initialization and calls
`finishStateTelemetry()`/`shutdown()` before terminating. `RuntimeStateTelemetry`
emits one structured line per transition:

```
STATE seq=<n> name=<state> prev=<prev> trigger=<token> detail=<token|->
      frame=<n> elapsed_ms=<m> dwell_ms=<m> visits=<v> coverage=<c>/9
STATE_SUMMARY transitions=<n> coverage=<c>/9 missing=<a,b|none>
      current=<state> elapsed_ms=<m> visits=<state:n,...|none>
```

Records go through `dg::core::Telemetry::log(Info, "telemetry", ...)`, are
written to the configured telemetry log file by `AppTelemetry`, and are echoed
to the stderr/Klog sink. Exactly one `STATE_SUMMARY` is emitted at finish.

## Build and test commands

Host verification (Windows MSVC / Ninja or Linux clang):

```powershell
cmake -S repo -B build -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build --target dg_ps4_entry_flow_tests dg_ps4_runtime_engine_tests dg_ps4_runtime_real_flow_tests
build\bin\dg_ps4_entry_flow_tests.exe telemetry.log
ctest --test-dir build --output-on-failure
```

- `tests/ps4_app/test_runtime_engine.cpp` covers `RuntimeEngine` modules and
  all nine states.
- `tests/ps4_app/test_runtime_real_flow.cpp` covers the recovered full-round
  gameplay trace golden.
- `tests/ps4_app/test_ps4_entry_flow.cpp` mirrors the entry wiring
  (`AppTelemetry` + `RuntimeEngine` + overlay callback + tick) and asserts the
  STATE sequence, 9/9 coverage, single `STATE_SUMMARY`, real recovered module
  execution, explicit overlay failure without bundles, and fail-closed
  initialization.

Entry/telemetry audits:

```powershell
python tools/ps4/p91/verify_p91_entry.py wiring --repo-root repo
python tools/ps4/p91/verify_p91_entry.py telemetry --log telemetry.log
python tools/ps4/p28/agent16/entry_audit.py source --repo-root repo
```

PS4 target build (OpenOrbis toolchain, GNM renderer ON):

```bash
PS4_RENDER_PS4_GNM=ON bash scripts/ps4/ci/build-ps4-runtime.sh
```

The PS4 runtime build must be configured with GNM enabled
(`DG_RENDER_PS4_GNM=ON`, OpenGNM shader compilation through glslang and the
GNM presenter/overlay path) so the real-flow symbols (`BootFlow`,
`MainGameSession`, `UiFlowRuntime`, `EventRuntime`, `SearchRuntime`) and GNM
imports survive into the shipped ELF. Host clang syntax check for the entry:

```bash
clang++ -fsyntax-only -std=c++20 -Wall -Wextra -Wpedantic \
  -DDG_TARGET_PS4=1 -DDG_PS4_GNM=1 -Isrc ... src/ps4_app/ps4_entry.cpp
```

## Packaging/staging requirements

Because `RuntimeEngine` reads converted runtime data relative to `repo_root`,
the PS4 package must stage, in addition to `/app0/assets` and `/app0/movies`:

- `/app0/analysis/fonts/font_atlas_manifest.json` and `/app0/analysis/fonts/atlas/*`
- `/app0/data/ui/font_manifest.json`
- `/app0/data/ui/...` extracted layouts/widget assets and
  `/app0/data/config/boot_config.json`
- `/app0/analysis/ui/runtime/p18_flow_bindings.json` and
  `/app0/analysis/ui/runtime/ui_texture_index.json`
- `/app0/analysis/gameplay/story_bundle.json`
- `/app0/analysis/runtime/audio_cue_manifest.json` (and video manifest assets)

Staging these converted files is a p92 packaging task; without them the
fail-closed PS4 entry reports an explicit initialization error rather than
running a fake black-frame shell.

## Verification status and hardware-pending items

- Host: `RuntimeEngine` and real-flow host tests built and passed on the
  merged p91 candidate; telemetry grammar verified by
  `verify_p91_entry.py telemetry` (9 STATE records, 9/9 coverage, one summary).
- PS4 cross-build/ELF: linking of the real-flow modules and GNM symbols into
  the final ELF is verified on CI builds; see the p91/p92 reports for exact
  hashes and symbol-group output.
- PS4 hardware: on-console execution of the packaged build (GNM overlay
  presentation through `sceGnm*`, real video/audio output, controller input
  and save persistence under `/app0`/user partitions) is **pending/unverified**
  — no PS4 hardware run is claimed by this document. Remaining hardware
  verification items are tracked in `docs/ps4/device_run_checklist.md` and the
  p92 device report.
- The GNM CI scripts (GNM-on runtime build + `gnm_prepare.sh`) from the p28
  branch must be present in the final integrated tree; on branches that still
  carry the older p95 `build-ps4-runtime.sh` with `-DDG_RENDER_PS4_GNM=OFF`,
  the PS4 ELF will not contain the GNM path and must not be used for device
  sign-off.
