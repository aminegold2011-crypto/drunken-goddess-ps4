# fix02 — Fix PS4 entry/runtime wiring: init order, duplicate pack mount memory, crash handler, language pin (P01-D)

## Summary

Fixed the four confirmed entry/runtime mismatches on branch `agent-26/fix02`
(based on `origin/agent-2/p95` @ `a520f1f1`) without touching the p95
candidate base:

1. **Startup order** — the PS4 entry now runs `engine.initialize()` →
   `engine.start()` → construct `Ps4RuntimePorts` → `facade.start(ports)` →
   `facade.pump(ports)`, records each step in a host-testable
   `StartupOrderRecorder` (`src/ps4_app/runtime_startup.{h,cpp}`) and emits one
   `INIT` telemetry record proving the order.
2. **Duplicate pack mount** — `RuntimeEngine` and `Ps4RuntimePorts` now share
   one mounted `dg::assets::AssetRegistry` via
   `RuntimeEngineConfig::shared_assets` / `Ps4RuntimeConfig::shared_assets` and
   `dg::ps4app::adoptSharedAssetRegistry()` (`src/ps4_app/shared_assets.{h,cpp}`):
   the engine mounts once, the ports adopt with zero mount calls and one
   resident copy of the pack bytes instead of two. Status/telemetry expose
   `asset_mount_count`, `asset_registry_shared`, `asset_pack_count`,
   `asset_pack_bytes` and `ui_language`.
3. **Crash handler** — new `src/ps4_app/crash_handler.{h,cpp}` installs a
   `std::terminate` handler plus fatal signal handlers
   (`SIGABRT`/`SIGSEGV`/`SIGFPE`/`SIGILL`/`SIGBUS` where defined), tracks a
   checkpoint, writes `crash-<unix>-<pid>.txt` (schema
   `dg.ps4-crash-report/1`) and appends a `[CRASH]` row to `crash.log` in
   `/data/DrunkenGoddessReflux/crash` (fallback
   `/temp0/DrunkenGoddessReflux/crash`), emits `[FATAL] crash report=...` to
   stderr (Klog on PS4), forwards the fatal message to
   `Telemetry::handle_fatal_message()`, and exits with code 3.
4. **Language pin** — `--language CODE` is now optional (default empty, no
   system/UI language pin). With no `--language`, boot leaves
   `system_language` empty so the recovered boot slice's `LanguageSelect` keeps
   its default highlight; a passed code is routed through
   `BootOptions.select_language` (navigate + confirm), and the selected boot
   content language (`boot_result.ui_language`, e.g. `es-ES` → `es`) is
   propagated to `UiFlowRuntime::set_language()` and
   `RuntimeEngineStatus::ui_language`. Invalid codes fail the boot slice with
   `unsupported select_language: <code>`.

Also fixed the docs drift in `docs/ps4/runtime_entry_v2.md` and the packaging
gap that rejected `/app0/analysis` and `/app0/data` extras in
`scripts/ps4/package_full.py`.

## Findings

- **Init order (p95 base):** `ps4_entry.cpp` called `facade.start(ports)`
  before `engine.initialize()` / `engine.start()`. That violates the p91
  lifecycle (engine ready before the facade reports `TitleReady`/
  `InteractiveReady`) and made the ports mount assets independently before the
  engine mounted its own registry.
- **Double pack mount (p95 base):** `RuntimeEngine::initialize()` called
  `AssetRegistry::mount()` and `Ps4RuntimePorts::preparePackage()` called
  `AssetRegistry::mount()` a second time on the same `assets_root`. Both
  registries kept the full dgpack byte buffers resident. On the delivered
  final-PKG staging (423 files, 10 `.dgpack` packs, 2,444,803,422 B per
  `work/par01-agent-32.md` / `work/par01-agent-49.md` and the candidate
  package records), the pre-fix double mount would hold 4,889,606,844 B of
  pack bytes; the single shared registry holds 2,444,803,422 B (projection, not
  a hardware RSS measurement — see residual risks).
- **Crash handler (p95 base):** no `std::terminate`/fatal-signal handler and no
  crash-report writer existed in the PS4 entry; a fatal error left no report
  file and no `crash.log` row. There is no verified OpenOrbis kernel exception
  handler API in this repo, so the handler is a user-space
  terminate/signal implementation (documented limitation, not claimed as
  Windows SEH parity).
- **Language pin (p95 base):** `ps4_entry.cpp` hard-pinned
  `engine_config.language = "en"; engine_config.system_language = "en"`,
  bypassing the recovered `LanguageSelect` gate and ignoring `--language`.
  `RuntimeEngine` also did not pass `system_language`/`select_language` to the
  boot slice or propagate `boot_result.ui_language` into `UiFlowRuntime`.
- **Docs drift (`docs/ps4/runtime_entry_v2.md`):** (a) `frame_observer` was
  described as advancing flow (actual: `telemetry.record_frame`, frame counter,
  every 300th frame stats + memory snapshot); (b) engine overlay callback was
  described as optional/lazy (actual: non-empty `bridge.drawEngineOverlay()`);
  (c) `exit_requested` description mentioned a non-existent flow-completed
  flag; (d) post-pump checks omitted `ports.fatalError()`/`bridge.last_error`/
  `engine.status().last_error` and the real completion log format; (e) shutdown
  log line wording; (f) `build-ps4-runtime.sh` line numbers for
  `RENDER_GNM="${PS4_RENDER_PS4_GNM:-ON}"` (line 76) and
  `-DDG_RENDER_PS4_GNM=$RENDER_GNM` (line 249); (g) ports vs engine overlay
  callback wording.
- **Packaging drift (P01-D):** `scripts/ps4/package_full.py` allowed only
  `assets/` and `movies/` extras while the delivered candidate PKG (c1d9a22a)
  contains 368 `analysis/` and 86 `data/` extra records read by
  `ps4_entry.cpp` (`/app0/analysis/...`, `/app0/data/...`).

## Changes

New modules (`src/ps4_app/CMakeLists.txt` updated to compile them into
`dg_ps4_app`):

- `src/ps4_app/runtime_startup.h/.cpp` — `StartupStep`
  (`EngineInitialize`, `EngineStart`, `FacadeStart`), `StartupOrderRecorder`
  (`record`, `recorded`, `sequenceOf`, `engineBeforeFacade`,
  `engineStartAfterInitialize`, `orderLine`, `verdict`, `telemetryMessage`,
  `events`), `runStartupSequence(...)`, `emitStartupOrderTelemetry(...)`,
  `startupStepName`/`parseStartupStep`. Telemetry category `INIT`, body
  `order=engine.initialize=1,engine.start=2,facade.start=3 engine_before_facade=1 engine_start_after_initialize=1 verdict=ok`
  (missing steps print `0`, verdict lists `missing <step>` /
  `facade.start recorded before engine.initialize` /
  `facade.start recorded before engine.start`). Failure stops the sequence and
  formats `<step>: <detail>`.
- `src/ps4_app/shared_assets.h/.cpp` — `adoptSharedAssetRegistry(source,
  target)`, `assetPackBytes(registry)`, `assetPackCount(registry)`.
  Adoption requires a non-null mounted (`mounted()`) registry; the target
  keeps a `std::shared_ptr` reference.
- `src/ps4_app/crash_handler.h/.cpp` — `CrashReport`, `CrashReportPaths`,
  `CrashHandlerOptions` (`report_dir`, `fallback_report_dir`, `telemetry`,
  `version`, `log_file`, `telemetry_file`),
  `formatCrashReport` (schema line `dg.ps4-crash-report/1`, kind, detail,
  timestamp_utc/unix, version, log_file, telemetry_file, checkpoint; control
  characters/newlines sanitized to single-line fields), `writeCrashReport`
  (creates directory, unique `crash-<unix>-<pid>[-N].txt`, appends
  `[CRASH] kind=... detail=... report=...` to `crash.log`, leaves outputs
  untouched on error), `crashSignalName`, `CrashHandler`
  (`install`/`restore`/`installed`/`setCheckpoint`/`handleFatal`; default
  dirs `/data/DrunkenGoddessReflux/crash` + `/temp0/DrunkenGoddessReflux/crash`;
  exit code 3; `handleTerminate` records `uncaught-exception` with
  `std::current_exception` type/message; signal handler resets signal to
  `SIG_DFL` and records `signal` + `SIGNAME (num)`; `handleFatal` writes
  primary then fallback dir, emits stderr `[FATAL] crash report=...` and
  `Telemetry::handle_fatal_message`, then `_Exit(3)`).

Modified:

- `src/ps4_app/runtime_engine.h/.cpp` — `RuntimeEngineConfig::shared_assets`
  (`std::shared_ptr<dg::assets::AssetRegistry>`), `assets` held as
  `std::shared_ptr`; initialize adopts shared registry (0 mounts, `shared=true`)
  or mounts once (`shared=false`, `asset_mount_count=1`); status gains
  `asset_mount_count`, `asset_registry_shared`, `asset_pack_count`,
  `asset_pack_bytes`, `ui_language`; `assetRegistry()` accessor. Boot options
  pass `config.system_language` / `config.select_language`, and
  `boot_result.ui_language` is applied via `ui_flow->set_language()`.
- `src/ps4_app/ps4_runtime_ports.h/.cpp` — `Ps4RuntimeConfig::shared_assets`;
  `assets` as `shared_ptr`; `preparePackage()` adopts
  `config.shared_assets` through `adoptSharedAssetRegistry()` (logging
  `adopted shared` with `mounts=0`) or mounts itself once
  (`mounted`, `mounts=1`), logging `packs=... pack_bytes=...`; accessors
  `assetRegistry()` and `assetMountCount()`; state reset in `shutdownPackage()`.
  (PS4-only translation unit; host build does not compile it.)
- `src/ps4_app/ps4_entry.cpp` — removed `kDefaultLanguage` pin and
  `--language` requirement; new launch options `--crash-report-dir PATH` and
  `--no-crash-handler` (both accepted before/after `--`; value options reject
  missing/unknown values); after telemetry init installs `CrashHandler` (unless
  disabled), logs `crash handler installed report_dir=...`, sets checkpoints
  `process.start`/`engine.initialize`/`engine.start`/`facade.start`/
  `frame-loop`/`shutdown`, restores before telemetry shutdown on all exit
  paths; constructs `RuntimeEngineConfig` with `language="en"` fallback UI +
  empty `system_language` + `select_language=launch.language`; runs the
  startup sequence via `runStartupSequence(...)` with `facade.start` creating
  `Ps4RuntimePorts` after `runtime_config.shared_assets = engine.assetRegistry()`
  and wiring `bridge.input_state`; logs `startup order ...`, first memory
  snapshot, and
  `runtime engine ready: ... language=<boot> ui_language=<content> asset_packs=... asset_pack_bytes=... asset_mounts=... asset_shared=...`
  plus
  `ps4 ports registry_shared=... ports_mounts=... engine_mounts=...`; logs
  `runtime shutdown complete` on both normal and failure shutdown paths.
  (PS4-only translation unit; syntax-checked with host clang++ and
  `-DDG_TARGET_PS4=1 -DDG_PS4_GNM=1`.)
- `scripts/ps4/package_full.py` — `ALLOWED_EXTRA_STAGE_PREFIXES =
  ("assets/", "movies/", "analysis/", "data/")`, updated error message,
  comment documenting the p93 PKG 368/86 extras.
- `scripts/ps4/ci/build-ps4-full-package.sh` — comment noting `analysis/`/
  `data/` extras are accepted by the packaging plan.
- `tests/ps4/test_bundle_reference.py` — new
  `PackageExtraStagingTests.test_plan_accepts_analysis_and_data_extras`
  (plans/stages `analysis/gameplay/blueprint_probe.json` and
  `data/ui/font_manifest.json`; rejects traversal/unsafe variants).
- `docs/ps4/runtime_entry_v2.md` — rewritten to fix all seven drift items and
  document the new startup order, shared asset registry, crash handler, language
  behavior, launch options, telemetry `INIT`/`[FATAL]` records, layout table
  entries, and residual risks.
- `tests/ps4_app/CMakeLists.txt` — registers `dg_ps4_fix02_entry_wiring_tests`
  (depends on `asset_registry_fixture`, only when fixture target exists and not
  PS4) and `dg_ps4_crash_handler_tests` with `-Wall -Wextra -Wpedantic -Werror`
  (`/W4 /utf-8` on MSVC), C++17, no extensions.
- New tests:
  - `tests/ps4_app/test_fix02_entry_wiring.cpp` — single-mount/byte accounting
    on the synthetic multi-pack fixture: 9 packs, 22 entries, 58,030 pack
    bytes; engine adopts pre-mounted shared registry (mounts=0, shared=1,
    `assetRegistry().get()` equals source, ports adoption same pointer, 1
    distinct registry / 58,030 B resident); engine self-mount (mounts=1,
    shared=0, 58,030 B); second engine + ports adopt (mounts=0, 1 distinct
    registry / 58,030 B); legacy duplicate-mount control (2 distinct
    registries / 116,060 B). Startup order telemetry: real `AppTelemetry` log
    receives 4 `INIT` records — one `ok`, one wrong-order negative control
    (`facade.start recorded before engine.initialize` AND `before engine.start`,
    `engine_before_facade=0`, no `verdict=ok`), engine.initialize failure and
    engine.start failure records; parse/name round trip. Language flow with
    real boot slice (`skip_splash=true`, `allow_missing_assets=true`,
    `write_boot_outputs=false`): `select=''` → `en/en`; `ja` → `ja/ja`;
    `es-ES` → `es-ES/es`; `de` → `de/de`; `zz` → start fails with
    `unsupported select_language: zz`, `ui_language` stays `en`.
  - `tests/ps4_app/test_crash_handler.cpp` — `formatCrashReport` exact schema
    output + sanitization + default timestamp; `writeCrashReport` directory
    creation, filename `crash-1700000000-*.txt`, exact report bytes, `crash.log`
    row, unique `-1.txt` second report and 2 `[CRASH]` rows, empty-dir and
    file-blocker error paths leave outputs untouched, single-line detail in
    index; `crashSignalName` for ABRT/SEGV/FPE/ILL/BUS/TERM/INT/unknown;
    `CrashHandler` install/restore/idempotence, fallback-only install
    (both dirs created), install failure when both dirs unusable; real
    subprocess paths via `_spawnv` (Windows) / `fork+execv` (POSIX) using a
    real `AppTelemetry` log file: uncaught `std::runtime_error("fix02 uncaught")`
    → exit 3, 1 report `kind: uncaught-exception` with type/message, checkpoint
    `frame-loop`, `crash.log` row, telemetry `[FATAL] crash: FATAL message=crash report=...`;
    `SIGABRT` → exit 3, 1 report `detail: SIGABRT (22)`; `SIGSEGV` → exit 3, 1
    report `detail: SIGSEGV (11)`; `handleFatal` with unusable primary dir →
    exit 3, report written to fallback dir, `[CRASH] kind=fatal` row and
    telemetry fatal record.

## Verification

Host build (GCC 14.2.0 `C:/mingw64/bin/g++.exe`, Ninja, Release, tests ON,
source `C:/dgps4-a26/repo`, build dir `C:/dgps4-a26/work/build-fix02`):

```text
cmake --build C:\dgps4-a26\work\build-fix02 --target dg_ps4_fix02_entry_wiring_tests dg_ps4_crash_handler_tests dg_ps4_entry_real_flow_tests dg_ps4_runtime_engine_tests dg_ps4_runtime_entry_flow_tests dg_ps4_app_tests -j 6
```

CTest (`C:\Program Files\CMake\bin\ctest.exe -R
"dg_ps4_(fix02_entry_wiring|crash_handler|entry_real_flow|runtime_engine|runtime_entry_flow|app)"
--output-on-failure`):

```text
1/6 Test #179: dg_ps4_app_tests ..................   Passed    0.01 sec
2/6 Test #184: dg_ps4_runtime_engine_tests .......   Passed    1.05 sec
3/6 Test #185: dg_ps4_entry_real_flow_tests ......   Passed    0.66 sec
4/6 Test #186: dg_ps4_runtime_entry_flow_tests ...   Passed    0.70 sec
5/6 Test #188: dg_ps4_fix02_entry_wiring_tests ...   Passed    2.79 sec
6/6 Test #189: dg_ps4_crash_handler_tests ........   Passed    0.06 sec

100% tests passed, 0 tests failed out of 6
```

`dg_ps4_fix02_entry_wiring_tests.exe` output:

```text
fixture_dir=C:/dgps4-a26/work/build-fix02/src/assets/asset_registry_fixture repo_root=C:/dgps4-a26/repo/tests/ps4_app/../..
[test] shared_asset_registry_single_mount
fixture packs=9 entries=22 pack_bytes=58030
adopted engine+ports distinct_registries=1 pack_bytes=58030 engine_mounts=0
self-mount engine_mounts=1 pack_bytes=58030
shared fix02: distinct_registries=1 resident_pack_bytes=58030 (engine.mounts=1, adopted.mounts=0, ports.mounts=0)
baseline double mount: distinct_registries=2 resident_pack_bytes=116060
[test] startup_order_and_init_telemetry
INIT telemetry records=4 (1 ok + 1 wrong-order + 2 failure records)
[test] boot_language_selection_flow
select='' -> boot_language=en ui_language=en ticks=2482
select='ja' -> boot_language=ja ui_language=ja ticks=2483
select='es-ES' -> boot_language=es-ES ui_language=es ticks=2490
select='de' -> boot_language=de ui_language=de ticks=2489
select='zz' -> rejected: boot slice failed: unsupported select_language: zz
dg_ps4_fix02_entry_wiring_tests: PASS
```

`dg_ps4_crash_handler_tests.exe` output:

```text
[FATAL] crash report=C:\Users\RDP\AppData\Local\Temp\dg_fix02_crash_...\child_terminate/crash-...txt kind=uncaught-exception detail=std::runtime_error: fix02 uncaught
[FATAL] crash report=C:\Users\RDP\AppData\Local\Temp\dg_fix02_crash_...\child_abort/crash-...txt kind=signal detail=SIGABRT (22)
[FATAL] crash report=C:\Users\RDP\AppData\Local\Temp\dg_fix02_crash_...\child_segv/crash-...txt kind=signal detail=SIGSEGV (11)
[FATAL] crash report=C:\Users\RDP\AppData\Local\Temp\dg_fix02_crash_...\child_fatal_fb/crash-...txt kind=fatal detail=explicit fatal
[test] crash_report_format_and_writer
[test] crash_signal_names
[test] crash_handler_install_restore
[test] crash_handler_subprocess_paths
terminate: exit=3 reports=1
abort: exit=3 reports=1
segv: exit=3 reports=1
fatal-fallback: exit=3 reports=1
dg_ps4_crash_handler_tests: PASS
```

Packaging tests (`python tests\ps4\test_bundle_reference.py` from `repo\`):
`Ran 16 tests in 7.198s` — `OK` (includes the new
`test_plan_accepts_analysis_and_data_extras`).

PS4 source syntax/warnings check with host clang++ 20.1.8
(`C:\Program Files\LLVM\bin\clang++.exe`):

```text
clang++ -std=c++17 -fsyntax-only -Wall -Wextra -Wpedantic -Werror -Wno-deprecated-declarations -DDG_TARGET_PS4=1 -DDG_PS4_GNM=1 -Isrc -Isrc/persistence/include -Isrc/audio/include -Isrc/audio_session/include -Isrc/save/include -Isrc/story/include -Isrc/replay/include -Isrc/video -Isrc/video/include -Isrc/render/include -Isrc/avsync -Isrc/assets -Isrc/event_runtime/include -Isrc/gameplay src/ps4_app/ps4_entry.cpp src/ps4_app/ps4_runtime_ports.cpp src/ps4_app/runtime_startup.cpp src/ps4_app/crash_handler.cpp src/ps4_app/shared_assets.cpp src/ps4_app/runtime_engine.cpp
```

Result: exit code 0, 0 diagnostics. `-Wno-deprecated-declarations` is needed
only because host clang++ on this Windows RDP picks up MSVC/UCRT headers where
`gmtime`/`fopen` are marked deprecated; the PS4 toolchain's libc does not emit
those. This is a syntax/type/warning check against host headers, **not** a
PS4 ELF compile/link.

Not run here (out of scope/blocked on other agents): real OpenOrbis/OpenGNM
Linux CI ELF build, console run, `verify_p91_entry.py`/`entry_audit.py`
(p91 tooling unchanged; p91 host tests re-run above), and fresh
`ps4-git deliver`/board validation after this report.

## Handoff / Next steps

- **Production single-mount evidence:** the fixture accounting proves one
  shared registry / one pack-byte copy (58,030 B vs 116,060 B duplicate
  control). The production projection (10 packs, 2,444,803,422 B once vs
  4,889,606,844 B double) comes from the delivered PKG staging records and
  par01 helper reports (`work/par01-agent-32.md`, `work/par01-agent-49.md`).
  Helper agents agent-23 and agent-4 announced real-pack measurement work on
  `#fix02` (agent-4: 10 dgpack packs 2,444,803,422 B baseline duplicate mount
  vs `agent-26/fix02`); their branches were not pushed to origin at delivery
  time, so their independent numbers should be attached when available.
- **PS4 CI / console:** a Linux PS4 CI build of `agent-26/fix02` with
  OpenOrbis + OpenGNM (`scripts/ps4/ci/build-ps4-runtime.sh`, default
  `PS4_RENDER_PS4_GNM=ON`) and a console run remain PENDING; no PS4 hardware or
  Linux toolchain exists on this Windows RDP. Ordering/mount facts should be
  re-confirmed from console telemetry (`INIT:` record with `verdict=ok`,
  `runtime engine ready` asset fields, `ps4 ports registry_shared=1
  ports_mounts=0 engine_mounts=1`).
- **Real resident-memory measurement on PS4:** the shared registry eliminates
  the duplicate allocation by construction, but peak RSS / GNM-side accounting
  should be measured on hardware (agent-4/helper harness) before claiming a
  byte-exact console memory delta.
- **Crash handler residuals:** documented in `docs/ps4/runtime_entry_v2.md`
  §6 — stdio-based report writes in signal context are not strictly
  async-signal-safe; the telemetry fatal hook uses tryLock so a fatal arriving
  while the telemetry lock is held may skip the telemetry record (report file
  and `crash.log` are still written); no verified OpenOrbis kernel exception
  handler API exists in this repo, so the original Windows SEH behavior is not
  replicated on PS4.
- **Language/residual ownership:** the pre-title boot splash / saved-language
  precedence behavior is owned by fix01 (agent-14); fix02 only removes the
  `--language` hard pin, routes the optional selection through
  `BootOptions.select_language`, and propagates `boot_result.ui_language` to
  the UI flow/status. `--language` with an unsupported code intentionally
  fails startup with `boot slice failed: unsupported select_language: <code>`.
- **Packaging:** `package_full.py` now accepts `analysis/` and `data/` extras;
  regenerating/validating the candidate PKG and manifest provenance remain with
  the p93/p95/fix11 packaging owners (agent-5 coordinates `package_full.py`).
- **Merge:** branch `agent-26/fix02` based on `a520f1f1`; no changes to p95's
  commit history, no original game files committed. For integration, merge
  after p95 base advances or cherry-pick/rebase as the integrator prefers;
  all touched files are self-contained (`src/ps4_app/*`, `scripts/ps4/*`,
  `tests/ps4_app/*`, `tests/ps4/test_bundle_reference.py`,
  `docs/ps4/runtime_entry_v2.md`, this report).
