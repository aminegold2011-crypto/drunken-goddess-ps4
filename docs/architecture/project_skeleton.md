# Project skeleton (task d01)

Status: implemented and verified on the Windows host with MSVC 19.44, Clang
20.1.8 and MinGW GCC 14.2.0. PS4 bits are integration hooks only; they have
not been compiled against a real PS4 SDK yet.

This document describes the clean-room C++ runtime skeleton created under
`src/`, `tests/`, `cmake/` and `scripts/`. Everything here is written from
scratch for the fresh PS4 port; no iOS-port code or original game binaries are
involved.

## Layout

```text
CMakeLists.txt                  top-level project, options, warnings, CTest wiring
cmake/toolchains/ps4.cmake      preliminary OpenOrbis PS4 toolchain hook
scripts/build_host.ps1          Windows host configure/build/CTest wrapper (PS 5.1+)
scripts/build_host.sh           Linux/macOS host configure/build/CTest wrapper (bash)
src/CMakeLists.txt              dg_core static library + drunken_goddess executable
src/main.cpp                    CLI entry point (--version, --self-test, run)
src/core/version.{h,cpp}        version, platform/compiler/standard metadata
src/core/log.{h,cpp}            leveled logger, sinks, UTC formatting
src/core/cli.{h,cpp}            pure command-line parser and usage text
src/core/selftest.{h,cpp}       dependency-free checks behind --self-test
tests/CMakeLists.txt            dg_tests executable + per-case CTest entries
tests/test_framework.{h,cpp}    tiny header-only-style test registry/macros
tests/test_*.cpp                unit tests (version, log, cli, selftest)
docs/architecture/project_skeleton.md  this document
```

Generated build trees go under `build/` (ignored by git).

## Build

### Windows (MSVC, default Visual Studio generator)

```powershell
powershell -NoProfile -ExecutionPolicy Bypass -File scripts\build_host.ps1 -Clean
# or
pwsh -File scripts\build_host.ps1 -Config Release -CxxStandard 20
```

`build_host.ps1` parameters: `-Config` (Debug/Release/RelWithDebInfo/
MinSizeRel), `-CxxStandard` (17/20), `-BuildDir`, `-Generator`,
`-ToolchainFile`, `-WarningsAsErrors`, `-Clean`, `-NoTests`. The default build directory is
`build\host`; binaries land in `build\host\bin\<Config>\`.

Direct CMake equivalent:

```powershell
cmake -S . -B build\host -DDG_CXX_STANDARD=20 -DCMAKE_BUILD_TYPE=Release
cmake --build build\host --config Release --parallel
ctest --test-dir build\host -C Release --output-on-failure
```

### Linux / macOS (GCC or Clang)

```bash
./scripts/build_host.sh --clean
./scripts/build_host.sh --cxx-standard 17 --config Debug --generator Ninja
```

Direct CMake equivalent:

```bash
cmake -S . -B build/host -DDG_CXX_STANDARD=20 -DCMAKE_BUILD_TYPE=Release
cmake --build build/host --parallel
ctest --test-dir build/host --output-on-failure
```

### CMake options

| Option | Default | Meaning |
| --- | --- | --- |
| `DG_CXX_STANDARD` | `20` | `17` or `20`; any other value fails configure. |
| `DG_BUILD_TESTS` | `ON` (host), `OFF` (PS4) | Build `dg_tests` and register CTest cases. |
| `DG_WARNINGS_AS_ERRORS` | `OFF` | Adds `/WX` (MSVC) or `-Werror` (GCC/Clang). |
| `DG_TARGET_PS4` | auto | Set `ON` automatically when `CMAKE_SYSTEM_NAME` is `Orbis` or the toolchain sets it. |

Warning baseline: `/W4 /permissive- /utf-8 /Zc:__cplusplus` on MSVC/clang-cl
frontends; `-Wall -Wextra -Wpedantic` on GCC/Clang GNU frontends.

## Runtime executable

`drunken_goddess` (host build) is the core CLI entry point; its default run
drives the real recovered host runtime session (`dg::app::run_runtime_session`
from `src/runtime/`, shared with `dg_runtime`) instead of a content-free shell:

| Command | Behavior |
| --- | --- |
| `drunken_goddess --version` / `-V` | Prints `drunken_goddess <ver> (<platform>, <compiler> <ver>, c++<std>)` and exits 0. |
| `drunken_goddess --help` / `-h` | Prints usage and exits 0. |
| `drunken_goddess --self-test` | Runs built-in core self-checks, prints per-check `[PASS]`/`[FAIL]` and a `self-test passed|failed: n/m checks` summary; exit 0/1. |
| `drunken_goddess [opts] [--] [args...]` | Configures logging/telemetry, runs the recovered host runtime session (localization, BootFlow, input, audio cue runtime, software renderer, deterministic trace), logs `runtime session ticks=... final_state=...` and `startup complete`, exits 0 when the session succeeds. Positional args and everything after `--` are stored as passthrough args. |
| unknown option / bad value | Prints `error: ...` plus usage to stderr and exits 2. |

Logging options: `-v/--verbose` (debug), `-q/--quiet` (off),
`--log-level <level>` or `--log-level=<level>` (trace, debug, info, warn,
error, fatal, off, case-insensitive), `--log-file <path>` or
`--log-file=<path>` (append mode instead of stderr). Later level options win.

## Core library (`dg_core`, alias `dg::core`)

Headers live under `src/core/`; consumers link `dg_core` (or `dg::core`) and
include `"core/<header>.h"`.

- **version**: compile-time `version()` {0,1,0} fed from CMake project version,
  `parse_version`/`format_version`, `platform_name()` (`ps4`/`windows`/`linux`/
  `macos`/`unknown`), `compiler_name()`/`compiler_version()`,
  `cpp_standard_name()` and `build_summary()`.
- **log**: `Logger` with `LogLevel` filtering, thread-safe sink vector, sinks
  invoked outside the logger mutex, `make_stream_sink`/`make_stderr_sink`
  (per-stream mutex + flush), `format_timestamp_utc`/`format_log_record`
  (`YYYY-MM-DDTHH:MM:SSZ [LEVEL] category: message`), process-wide
  `default_logger()`/`set_default_logger()` and `log_trace`..`log_fatal`
  convenience functions. On Windows timestamps use `gmtime_s`; elsewhere
  `std::gmtime` guarded by a mutex.
- **cli**: `parse_cli(args)` is a pure function returning `CliOptions` +
  error text; no process exit or I/O. `usage_text(program_name)` is separate.
- **selftest**: `run_self_tests(reporter)` runs seven checks covering version
  parse/format, build summary, log level parsing, timestamp/record format,
  logger filtering, CLI parsing and usage text. Used by `--self-test`.

## Tests

`dg_tests` is a dependency-free test binary (no FetchContent/network).
`TEST_CASE("name")` registers cases; `CHECK`, `CHECK_EQ`, `CHECK_NE`,
`REQUIRE` record failures with file/line. Useful invocations:

```text
dg_tests                 # run all cases
dg_tests --list          # list registered case names
dg_tests --filter log.   # run cases whose name contains "log."
```

CTest registers one entry per unit case (13 cases), an aggregate
`dg_tests.all`, and five end-to-end executable checks (`executable.version`,
`executable.help`, `executable.self_test`, `executable.default_run`,
`executable.unknown_option`) for 19 tests total. An unknown filter exits 2 so
a typo in a CTest registration fails instead of silently passing.

## PS4 integration hooks

The host entry keeps the PS4 target hooks (the PS4 build replaces `src/main.cpp`
with `src/ps4_app/ps4_entry.cpp`) without claiming a working console build:

1. **Toolchain file** `cmake/toolchains/ps4.cmake`:
   - sets `CMAKE_SYSTEM_NAME=Orbis`, `CMAKE_SYSTEM_PROCESSOR=x86_64`,
     `DG_TARGET_PS4=ON`, `DG_BUILD_TESTS=OFF`;
   - locates `PS4_TOOLCHAIN` from `-DPS4_TOOLCHAIN=...` or
     `OO_PS4_TOOLCHAIN`, searches `bin/windows`, `bin/linux` or `bin/macos`
     for `clang`, `clang++`, `llvm-ar`, `ld.lld` (OpenOrbis layout);
   - sets the Clang target triple from `PS4_TARGET_TRIPLE` (default
     `x86_64-pc-freebsd12`, as used by public OpenOrbis samples);
   - exposes `PS4_EXTRA_CXX_FLAGS`, `PS4_LINKER_SCRIPT` and
     `PS4_EXTRA_LINK_LIBRARIES` cache variables;
   - fails fast with a clear `FATAL_ERROR` when no toolchain root is given.
   - Known limitation: sysroot/include paths and the exact link recipe
     (`link.x`, `SceModuleInfo`, SDK libs, FakeSelf/PKG packaging) are not
     wired yet. Tasks c01/c03 evaluate the real toolchain and c04 covers
     packaging; update this file/section once that evidence exists.
2. **CMake target hooks** in `src/CMakeLists.txt`: when `DG_TARGET_PS4` is on,
   `dg_core` and the executable receive `DG_TARGET_PS4=1`; optional
   `PS4_LINKER_SCRIPT` becomes `-Wl,-T,<file>` and
   `PS4_EXTRA_LINK_LIBRARIES` is appended to the link line. Host `install()`
   rules are skipped for PS4.
3. **Runtime hook** in `src/core/version.cpp`: `platform_name()` returns
   `"ps4"` when `DG_TARGET_PS4`, `__ORBIS__` or `__PS4__` is defined, so
   `--version`/logs identify the console build.
4. **Test posture**: host CTest is disabled by default for PS4; the plan is
   host tests for logic plus on-console smoke via c12 telemetry/c04 payload.

## Conventions for follow-up tasks (d02+)

- Put new subsystems under `src/<area>/` (for example `src/platform/`,
  `src/render/`, `src/assets/`), namespace `dg::<area>`, and add sources to
  `src/CMakeLists.txt` (or a new `add_subdirectory` wired from `src/`).
- Reuse `dg_core` for version/logging/CLI; link `dg_warnings` for new targets.
- Add host tests under `tests/` without external network dependencies. Either
  extend `dg_tests` (add the file and its CTest case names to
  `tests/CMakeLists.txt`) or create a separate test executable registered with
  `add_test`.
- Keep commits free of original game binaries, media, fonts, archives and
  iOS-port artifacts; derived small text manifests only.
