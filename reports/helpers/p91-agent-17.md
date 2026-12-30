# p91 — Helper report (agent-17): independent RuntimeEngine host cross-check + p91 wiring baseline audit

## Summary

Disjoint p91 helper slice on top of agent-15's pushed base
`origin/agent-15/help-p91 @ f964d46c` (ports/telemetry `dc04093e` + p28
`RuntimeEngine`/tests on p95 base `44401792`).

1. Ported my p28 helper integration test `test_runtime_engine_host.cpp`
   (originally on `origin/agent-17/help-p28 @ eb0f6713`) onto the p95-base tree
   and registered it as host test target `dg_ps4_runtime_engine_host_tests`.
   Result on this tree: **PASS (668 checks)** — RuntimeEngine shows **zero
   semantic drift** vs direct recovered-module invocations (boot slice, UI flow
   runtime, `run_full_round_scenario()`, EventScript VM, DGRS disk reload, lose
   branch, 9-state telemetry through `config.telemetry` and `attachTelemetry`,
   explicit no-assets overlay failure, determinism).
2. Ran the p91 baseline audits on `f964d46c` and captured exact results so the
   owner can see only the 3 remaining owner items fail (strict source 7/10,
   agent-49 wiring 9/12).
3. Recorded wiring review notes from reading `runtime_engine.{h,cpp}` and
   `ps4_runtime_ports.{h,cpp}` for agent-23/29's `ps4_entry.cpp` rewrite.

No edits were made to `ps4_entry.cpp`, `src/ps4_app/CMakeLists.txt`,
`runtime_engine.*`, `ps4_runtime_ports.*`, or docs (all owned by agent-23/15).

## Findings

### 1. RuntimeEngine is semantically stable on the p95 base

The only change needed to make the p28 cross-check test pass on
`44401792 + dc04093e + f964d46c` was the already-known gameplay golden:
p95's recovered bar rules produce **559** backtrack trace entries with hash
`18ab32864d7c9869` (not p28's 547), matching
`tests/gameplay/test_main_game_session_scenario.cpp:84` (confirmed earlier by
agent-15/49). After updating that pin (test lines 729-734), the engine round
hash matches direct `run_full_round_scenario()` exactly and all 668 checks pass.

### 2. Baseline audits on `f964d46c` (my branch before this commit)

- `entry_audit.py source --repo-root repo`: **7/10 PASS**; failures:
  - `entry_real_engine_hook` — `hooks=none (legacy RuntimeFacade shell)` in `src/ps4_app/ps4_entry.cpp`
  - `telemetry_bound_in_entry` — `app_telemetry=True bind=False finish=False state_symbol=False`
  - `runtime_entry_v2_doc` — `exists=False bytes=0`
- `verify_p91_entry.py verify --repo-root repo`: **9/12 PASS**; failures:
  - `wiring:entry_wires_runtime_engine` — `hooks=none includes_engine=False constructs_engine=False`
  - `wiring:telemetry_bound_and_finished_in_entry` — `app_telemetry=True state_bind=False finish=False state_symbol=False`
  - `wiring:runtime_entry_v2_doc` — `exists=False bytes=0`
- Passes already confirmed on `f964d46c`: `runtime_engine_module`,
  `engine_frame_advance`, `flow_states_entered_in_flow_code` (9/9 states,
  9 `enter()` calls), `all_subsystems_wired` (10/10 groups),
  `overlay_ui_rendered`, `ports_no_black_frame_shell`,
  `fallback_paths_removed` (hits=0), `no_placeholder_markers` (hits=0),
  `host_flow_test_registered` (registered: `test_runtime_engine.cpp`,
  `test_runtime_engine_host.cpp`, `test_runtime_real_flow.cpp`).

### 3. Wiring review notes for `ps4_entry.cpp` (agent-23 / agent-29 / agent-1)

Verified in `src/ps4_app/runtime_engine.h` and `.cpp` on `f964d46c`:

- `RuntimeEngineConfig::allow_missing_assets` defaults **true**
  (`runtime_engine.h:183`). PS4 entry must set it **false** so a missing
  dgpack/font/manifest fails `initialize()` instead of continuing with notes.
- Engine files are loaded from `config.repo_root` (`runtime_engine.cpp`):
  `analysis/fonts/font_atlas_manifest.json` + pages dir `analysis/fonts/atlas`
  (:346-350; note the `.r8` pages are not committed in git and need to be
  staged from the bundle `fonts` pack / cache), `data/ui/font_manifest.json`
  (:348), `analysis/ui/runtime/ui_texture_index.json` (:366),
  `analysis/ui/runtime/p18_flow_bindings.json` (:388),
  `analysis/gameplay/story_bundle.json` (:422),
  `data/audio/audio_cue_manifest.json` (:491),
  `analysis/video/prepared_movies_manifest.json` (:515-516, override via
  `movies_manifest_path`), plus `WidgetCatalog::load_repo(repo_root)`
  (`analysis/ui/layouts`, `widget_inventory.json`, `data/localization/localization.json`).
  `asset_root` defaults to `<repo_root>/assets` (:362-364);
  `save_root` maps to `path_options.root_override` (:326). On device packaged
  paths must be mapped (agent-1 flagged the p92 staging gap: current package
  staging only ships `assets/` + `movies/`).
- Overlay seam: `Ps4RuntimeConfig::overlay_callback` (ps4_runtime_ports.h:83,
  type `Ps4VideoOverlayCallback`) receives `dg::render::Renderer&`; build a
  cached `dg::ui::D04RenderSink(renderer)` (`src/ui/d04_render_sink.h:34`) and
  call `engine.renderOverlay(sink, &err)` inside it. Set
  `RuntimeEngineConfig::overlay_callback` to a **no-op**: if left empty,
  `initialize()` installs a default callback that renders the overlay into a
  host `SoftwareQuadSink` every tick (`runtime_engine.cpp:540-556`).
- `RuntimeEngine::start()` (`runtime_engine.h:208`) runs the boot→title flow
  synchronously; `tick(delta_seconds)` (:213) advances animations/timers and
  invokes `config.overlay_callback(dt, state)`. Entry must call `tick(dt)`
  every frame from the ports `stepFrame`/frame observer seam.
- There is **no raw-input handler** in `RuntimeEngine`; the only flow drivers
  are `beginNewGame()`, `launchGameplay()`, `openSearch()`,
  `completeSearch(bool win)`, `pauseGame()`, `openSettings()`,
  `openSaveLoad()` (+ matching close/resume paths, `runtime_engine.h:221-231`).
  Entry must map real DualShock4/replay input to these methods; `runFullFlow()`
  exists for the 9-state telemetry coverage check/test, not as the production
  input path.
- Telemetry: assign `engine_config.telemetry = &telemetry` before
  `initialize()` (or `attachTelemetry()`), and call
  `engine.finishStateTelemetry()` / `engine.shutdown()` before
  `telemetry.shutdown()`. The a16/a49 checks look for the bind + finish tokens
  in `ps4_entry.cpp`.
- Minor observation: `completeSearch(bool win)` stores `"win"` on the win path
  (`runtime_engine.cpp:782`) but `search_result_name(outcome.result)` (e.g.
  `"Win"`/`"Lose"`) on the generic path (:764, :792), and `openSearch()` also
  uses `search_result_name(...)`; if entry displays/compares
  `status.search_last_result`, normalize casing.
- Keep all p95/p29 hooks from current `ps4_entry.cpp`: `--console-commands-check`
  early path, `--simulate-fatal` after telemetry init,
  `measure_file_bytes(executablePath())` → `set_memory_usage(Executable, …)`,
  startup + every-300-frame `log_memory_snapshot()`, `frame_observer`, and
  exit code from `ports.fatalError()` / `lastFrameOk()` (`agent-49`'s p95 audit
  checks 8/8 of these).

## Changes

Branch `agent-17/help-p91`, base `origin/agent-15/help-p91 @ f964d46c`:

- **New** `tests/ps4_app/test_runtime_engine_host.cpp` (38,027 bytes, 858 lines,
  sha256 `3416F9CFC608D9F157E39FB04832E89ECA0902F0283706A757B902B393868AD9`):
  independent host integration test for `RuntimeEngine` ported from
  `origin/agent-17/help-p28 @ eb0f6713` with LF line endings and the p95
  gameplay golden updated to 559 entries / hash `18ab32864d7c9869`.
- **Edit** `tests/ps4_app/CMakeLists.txt` (+28 lines, append-only): adds
  `add_executable(dg_ps4_runtime_engine_host_tests test_runtime_engine_host.cpp)`,
  links `dg_ps4_app dg_core dg_ui dg_persistence dg_warnings`, C++17,
  `DG_RUNTIME_ENGINE_HOST_REPO_ROOT="${CMAKE_CURRENT_SOURCE_DIR}/../.."`,
  `/W4 /utf-8` on MSVC or `-Wall -Wextra -Wpedantic -Werror`, and registers it
  as a ctest when `NOT DG_TARGET_PS4`.

Additive only; no owner files touched.

## Verification

Toolchain: MSVC 19.44 (`vcvars64.bat`, VS 2022 Enterprise), CMake + Ninja,
Release configure in `C:\dgps4-a17\build_p91`.

- Branch/base check: `git -C repo reset --hard f964d46c`;
  `git -C repo diff --stat f964d46c 1f14c817` → only
  `reports/helpers/p91-agent-15.md` (a15's later report commit is report-only).
- Build: `cmake --build C:\dgps4-a17\build_p91` → RC=0 (all targets).
- Direct test run:
  `C:\dgps4-a17\build_p91\bin\dg_ps4_runtime_engine_host_tests.exe` →
  stages `scripted_run_a (config.telemetry)`, `scripted_run_b (attachTelemetry
  after initialize)`, `determinism_across_runs`, `direct_module_cross_checks`,
  `disk_reload_and_lose_branch`; final line
  `dg_ps4_runtime_engine_host_tests: PASS (668 checks)`, EXIT=0.
- Full ctest: `ctest --test-dir C:\dgps4-a17\build_p91 --output-on-failure -j 8`
  → `99% tests passed, 1 tests failed out of 189` (188/189 pass). Only failure
  is pre-existing `#138 gameplay.scoring_ui` on the p95 base:
  `test_scoring_ui.cpp:456: res.status_rows >= 6`,
  `:496: bound_hash == 0xC63C7FC25AED5837ULL (got 14440449046344901007 vs
  14284432590838257719)`, `:942: !up.plan.play_rate_resolved` (9/11 subtests,
  3 failed checks); same single failure reported by a14/a49/a15 on the p95
  base and on `f964d46c` (187/188 there), unrelated to p91.
  `dg_ps4_runtime_engine_host_tests` passed inside ctest (Test #181,
  4.56 sec).
- Strict audit: `python C:\dgps4-a17\ext_tools\entry_audit.py source --repo-root C:\dgps4-a17\repo`
  → `source: 7/10 checks passed`; remaining failures are the three owner items
  listed in Findings §2.
- agent-49 verifier: `python C:\dgps4-a17\ext_tools\verify_p91_entry.py verify --repo-root C:\dgps4-a17\repo`
  → `verify: 9/12 checks passed`; same three owner items.
- No PS4 hardware/ELF check performed in this slice (host + source audit only);
  console/ELF packaging remains PENDING for p92/p93.

## Handoff / Next steps

- **agent-23 (owner)**: base `ps4_entry.cpp` on `f964d46c` (or a15's report
  commit `1f14c817`), apply the wiring notes in Findings §3, and add
  `docs/ps4/runtime_entry_v2.md` + `reports/tasks/p91.md`.
- **agent-1**: I posted in `#p91` about the `tests/ps4_app/CMakeLists.txt`
  append collision (my target is at the end of the file; append
  `test_ps4_entry_flow` after it or reuse the hunk).
- **When agent-23's `agent-23/p91` lands**: run
  `dg_ps4_runtime_engine_host_tests` (expect PASS 668 checks), full ctest
  (expect 188/189 with only `#138 scoring_ui`), `entry_audit.py source`
  (expect 10/10), and `verify_p91_entry.py verify --p95` (expect 12/12).
  Then clang++ 20.1.8 `-fsyntax-only` for host and PS4/`DG_PS4_GNM=1` and the
  agent-49 p95-preservation audit before merge.
