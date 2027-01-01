# Runtime telemetry, startup milestones and crash-safe logging (s07)

This document describes the host-testable runtime telemetry module added by
task **s07** and how it lines up with the c12 device tooling
([`docs/ps4/device_testing.md`](../ps4/device_testing.md) and
`scripts/ps4/device/ps4_log_capture.py`).

Source layout:

| Path | Purpose |
| --- | --- |
| `src/core/telemetry.h`, `src/core/telemetry.cpp` | Telemetry service in `dg_core`: ring buffer, startup milestones, frame timing stats, memory counters, crash-safe append-only log file, `dg_core::Logger` hook, fatal-handler bridge |
| `src/core/app_telemetry.h`, `src/core/app_telemetry.cpp` | `AppTelemetry` narrow app-init hook (s13): owns the `Telemetry` instance, lifetime-safe logger sink, stderr echo, fatal-handler ownership, milestone/frame/memory forwarders and idempotent shutdown |
| `src/host/telemetry_demo_main.cpp` | `dg_telemetry_demo` deterministic host demo/report CLI |
| `src/core/headless_host.h`, `src/core/headless_host.cpp` | Placeholder Boot -> Title -> Gameplay run plus `HeadlessObserver` lifecycle/frame callbacks used for milestone emission (s13) |
| `src/host/headless_main.cpp` | `dg_headless_loop` CLI wired through `AppTelemetry`: emits all six startup milestones, FRAME_STATS and supports `--telemetry-file`, `--no-telemetry`, `--simulate-fatal` |
| `src/main.cpp` | Host core CLI entry wiring through `AppTelemetry` and running the recovered host runtime session (`dg::app::run_runtime_session`) for the default run: default-on telemetry attached to the app logger, startup milestones (3 built-ins: `process_start`, `platform_ready`, `startup_complete`), fatal hook, `--telemetry-file` / `--no-telemetry`, plus device-harness flags `--console-commands-check` / `--simulate-fatal` (offline verification only); host CTests only, not the PS4 ELF |
| `src/ps4_app/ps4_entry.cpp`, `src/ps4_app/runtime_facade.{h,cpp}`, `src/ps4_app/ps4_runtime_ports.{h,cpp}` | PS4 ELF entry (`drunken_goddess` on `DG_TARGET_PS4`): `AppTelemetry` init, all six built-in milestones via the `RuntimeFacade` milestone sink, `FRAME_STATS` + `MEMORY_TOTAL`/`MEMORY` snapshots every 300 frames and after startup, measured executable size category, `--simulate-fatal` (dedicated telemetry file) and `--console-commands-check` harness paths, fatal handler, runtime device markers; host-testable facade |
| `src/ps4_app/device_markers.{h,cpp}`, `tests/ps4_app/test_device_markers.cpp` | Canonical device marker formatters/predicates (`audio:`, `pad:`, `video:`, `saves:`, `console_commands:`, `cleanup:`), reason sanitizer, console-command checks (real `parse_cli`/`run_self_tests`/`AppTelemetry`/`Logger` probes), real `PersistenceService` scratch save round-trip + corrupt-primary backup recovery self-check, executable file-size measurement; host test `dg_device_markers_tests` |
| `tests/test_telemetry.cpp`, `tests/test_app_telemetry.cpp` | Deterministic unit tests (fake clock, rollover, exact line format, file recovery, logger hook, thread safety, fatal handler, AppTelemetry hook) |
| `tests/verify_telemetry.cmake`, `tests/verify_headless_telemetry.cmake` | End-to-end CTest checks of `dg_telemetry_demo`, `drunken_goddess` flags, headless full-startup milestones and the platform fatal subprocess |

All OS-specific calls go through `dg_platform` (d02): `resolveAppPaths`,
`pathJoin`, `normalizePath`, `pathDirname`, `fileExists`, `createDirectories`,
`monotonicNanos`, `Mutex` / `LockGuard`, `setFatalHandler` /
`clearFatalHandler`. The module compiles for the host and for the compile-only
PS4 stub (`-DDG_PLATFORM_TARGET=ps4`).

## 1. Output format

Every telemetry record is formatted with `dg_core`'s `format_log_record()`, so
it uses the same syntax as the rest of the application log:

```text
<YYYY-MM-DDTHH:MM:SSZ> [<LEVEL>] <category>: <message>
```

* Timestamp: UTC, second resolution (`format_timestamp_utc()`).
* Level: 5-character padded token, e.g. `[INFO ]`, `[WARN ]`, `[ERROR]`,
  `[FATAL]`, `[DEBUG]`, `[TRACE]`.
* Category: `telemetry` for telemetry-generated records, `crash` for fatal
  marks; records ingested from `dg_core::Logger` keep their original category.
* One record is one plain-text line terminated by a single `\n` byte. No CR,
  no blank lines and no embedded newlines: `\n`, `\r`, `\t` and other control
  bytes in categories, messages and fatal text are escaped as `\n`, `\r`,
  `\t` or `\xNN` (`escape_telemetry_field()`).
* Structured payloads are space-separated `key=value` fields (values contain
  no spaces). Fixed-decimal milliseconds use 3 decimals (`16.667`), FPS uses 2
  (`59.96`), and all integer fields are locale-independent decimal.
* `t_ms` / `delta_ms` / `msec` fields are derived from a monotonic clock
  relative to `Telemetry` construction; the timestamp comes from the wall
  clock (UTC) so lines can be correlated with c12 capture times.

### 1.1 Record types

Startup milestone (INFO, or WARN + `over_budget=1` when a hard cap is
exceeded):

```text
2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=platform_ready seq=2 t_ms=42 delta_ms=42 frames=0 mem_total_bytes=56623104 over_budget=0
```

| Field | Meaning |
| --- | --- |
| `name` | Built-in stage name or sanitized custom token (`[A-Za-z0-9_.:-]`, other characters become `_`) |
| `seq` | 1-based milestone sequence number |
| `t_ms` | Elapsed milliseconds since `Telemetry` construction |
| `delta_ms` | Milliseconds since the previous milestone |
| `frames` | Frames recorded so far via `record_frame()` |
| `mem_total_bytes` | Sum of current bytes across all memory categories |
| `over_budget` | `1` if the stage's hard cap was exceeded (line level becomes WARN), else `0` |

Frame timing summary (INFO, or WARN when `over_budget > 0`):

```text
2026-12-29T12:00:00Z [WARN ] telemetry: FRAME_STATS frames=120 window=120 mean_ms=16.678 min_ms=16.000 p50_ms=16.667 p95_ms=16.667 p99_ms=16.667 max_ms=22.000 fps=59.96 over_budget=1 budget_ms=16.667
```

`frames`, `min_ms`, `max_ms`, `mean_ms` and `fps` cover all frames since
construction/`reset_frame_stats()`; `p50_ms`, `p95_ms`, `p99_ms` and `window`
are nearest-rank percentiles over the most recent `frame_window_samples`
samples (default 240). `over_budget` counts all frames whose duration is
strictly greater than `budget_ms` (default 16.667 ms = 60 FPS target from
`docs/ps4/runtime_constraints.md` section 5.1). With a window size of 0 no
samples are retained and percentiles are `0.000`.

Memory counters:

```text
2026-12-29T12:00:00Z [INFO ] telemetry: MEMORY_TOTAL current_bytes=176160768 peak_bytes=192937984
2026-12-29T12:00:00Z [INFO ] telemetry: MEMORY category=textures current_bytes=50331648 peak_bytes=67108864
```

`log_memory_snapshot()` emits `MEMORY_TOTAL` followed by one `MEMORY` line per
non-zero category in enum order. Categories mirror section 3 of
`runtime_constraints.md`: `executable`, `runtime`, `gpu_driver`,
`render_targets`, `textures`, `geometry`, `audio`, `video`, `gameplay`,
`streaming`, `file_cache`. `set_memory_usage()` sets a category's current
value; `add_memory_usage()` applies a signed delta clamped at zero. Peaks track
the highest observed current value per category. `MEMORY_TOTAL peak_bytes` is
the sum of per-category peaks (an upper bound on usage, not a simultaneous
peak).

Fatal mark (emitted by `Telemetry::handle_fatal_message` and the installed
platform fatal handler):

```text
2026-12-29T12:00:00Z [FATAL] crash: FATAL message=simulated fatal: demo crash path
```

The platform fatal handler then mirrors `[FATAL] <message>` to stderr and
returns; `dg::platform::fatalError` aborts the process as before. A
`LogLevel::Fatal` record observed through the logger hook is captured verbatim
with its original category/message and flushes the log file, but does not
abort the process.

Other `dg_core::Logger` records captured by the hook keep their normal
`<timestamp> [LEVEL] <category>: <message>` form (with embedded control bytes
escaped), for example:

```text
2026-12-29T10:58:22Z [INFO ] app: startup complete
```

## 2. Startup milestones and budgets

The built-in stages (`StartupMilestone`) map to the app-side startup phases in
`docs/ps4/runtime_constraints.md` section 6.4. The numeric targets/hard caps
below are the `[ASSUMED]` planning budgets from that section; they are checked
by `over_budget` and can be updated when hardware runs validate them.

| Enum | `name` | Target ms | Hard cap ms | Checked against |
| --- | --- | ---: | ---: | --- |
| `ProcessStart` | `process_start` | 0 | 0 | never over budget |
| `PlatformReady` | `platform_ready` | 150 | 400 | `delta_ms` since previous milestone |
| `PackageReady` | `package_ready` | 100 | 250 | `delta_ms` |
| `TitleReady` | `title_ready` | 800 | 1500 | `delta_ms` |
| `InteractiveReady` | `interactive_ready` | 300 | 700 | `delta_ms` |
| `StartupComplete` | `startup_complete` | 1500 | 3000 | total `t_ms` since `Telemetry` construction |

The **host core CLI binary** (`src/main.cpp`, host builds only) emits
`process_start`, `platform_ready` (after `dg::platform::initialize`) and
`startup_complete` around its default run of the real recovered host runtime
session (`dg::app::run_runtime_session`, which drives localization, BootFlow,
input, the audio cue runtime and the software renderer). The **PS4 ELF**
(`src/ps4_app/ps4_entry.cpp` + `RuntimeFacade`/`Ps4RuntimePorts`) emits all
six built-in milestones on a normal startup: `process_start`, `platform_ready`
after `initializePlatform`, `package_ready` after `preparePackage`,
`title_ready` after `prepareTitle`, then `interactive_ready` and
`startup_complete` after `enterInteractive`. It also sets the `executable`
memory category from the measured `/app0/eboot.bin` size (other categories stay
zero until subsystems report real allocations) and logs `MEMORY_TOTAL` +
`MEMORY` snapshots right after startup completes and every 300 frames via
`log_memory_snapshot()` (alongside `FRAME_STATS`). `--simulate-fatal` flushes
`ProcessStart`/startup telemetry and invokes `dg::platform::fatalError` so the
installed handler writes the `[FATAL] crash: FATAL message=...` record; always
point it at a dedicated `--telemetry-file` so normal session logs stay
FATAL-free. `dg_headless_loop` (s13) emits
the full six-stage sequence during its placeholder run, and `dg_telemetry_demo`
emits all six deterministically. `delta_ms` is the difference of the
whole-millisecond `t_ms` values (`t_ms - previous t_ms`), so `delta_ms` always
stays consistent with the integer fields checked by `telemetry_check.py`.
`milestone("custom_name")` records a sanitized custom mark that is never
budget-checked. Every milestone flushes the on-disk log immediately. The
`skeleton` profile (3 milestones) is bring-up only for this host binary;
release sign-off uses `--full-startup` (all six built-ins).

## 3. Crash-safe file and lifecycle

* **Default path**: `default_telemetry_log_path()` returns
  `<paths.logDir>/telemetry.log`, where `paths` comes from d02
  `resolveAppPaths()`. On Windows this is under the user's local cache unless
  `DG_CACHE_DIR` overrides the cache root; the PS4 stub resolves its cache root
  under `/temp0/...` (see d02's provisional PS4 path notes). The parent
  directory is created on open when `create_log_directory` is true (default).
* **Open mode**: binary append (`fopen(path, "ab")`), so `\n` bytes are
  identical on Windows and Linux.
* **Per-record write**: each record is formatted completely, then written with
  a single `fwrite()` of the line plus `\n`, followed by `fflush()`. A short
  write closes the file, records `last_file_error()` and leaves the in-memory
  ring/counters intact.
* **Truncated-line recovery**: on open, if the existing file is non-empty and
  its last byte is not `\n` (a prior run crashed mid-line), one `\n` is written
  before the first new record so subsequent records start on a fresh line. A
  newline-terminated file is appended to without a blank line.
* **Explicit flushes**: every record is already flushed; `flush()` is provided
  for callers to force `fflush()` explicitly, and milestones, fatal records
  and `LogLevel::Fatal` hook records also flush.
* **Thread safety**: all telemetry state and file writes are serialized by a
  `dg::platform::Mutex`; the ring buffer and counters are safe to use from the
  worker threads allowed by the runtime threading model. Multiple *processes*
  appending to the same file are not locked (one log writer per process is
  assumed).
* **Durability limit (honest)**: `fflush()` pushes stdio buffers to the OS; it
  is not an `fsync`/`FlushFileBuffers` power-loss barrier. A platform sync
  hook for true power-loss durability is future work (the current d02
  `dg_platform` surface exposes no sync call).

### 3.1 Ring buffer

`TelemetryRingBuffer` (and `Telemetry`'s embedded `ring`) keeps a
fixed-capacity FIFO of `TelemetryEntry` values (`sequence`, `elapsed_nanos`,
`time`, `level`, `category`, `message`, formatted `line`). Once full, the
oldest entry is overwritten; `total_pushed()` counts all pushes and
`overwritten()` counts evictions. Capacity 0 retains nothing and counts every
push as overwritten. `ring_snapshot()` returns the retained entries oldest
first with strictly increasing sequence numbers. The default capacity is 256.

### 3.2 `dg_core::Logger` hook and echo sink

`Telemetry::attach_to_logger(logger)` adds a sink (`on_log_record`) to a
`Logger`. Records that pass the logger's minimum level are formatted, stored
in the ring/file and counted; embedded newlines are escaped. Because `Logger`
filters before calling sinks, records below the logger's minimum level are not
recorded. Ingested logger records are never echoed back to the echo sink.

`Telemetry::set_echo_sink(sink)` registers an optional direct sink for
telemetry-generated records (milestones, frame stats, memory snapshots and
`log()`), invoked after the record is stored. The app wires this to stderr
(the Klog-visible stream) so milestones appear both in the on-disk
`telemetry.log` and in serial/Klog captures. Do not route the echo sink back
into a `Logger` that forwards to the same `Telemetry` instance (it would
duplicate records). The raw `Telemetry::attach_to_logger` / `log_sink()` hook
holds a raw `this`, so direct users must call `Logger::clear_sinks()` before
destroying a `Telemetry` instance. Applications should use `AppTelemetry`
(section 5.1) instead: its logger sink shares a weak, mutex-guarded state that
`AppTelemetry::shutdown()` neutralizes, so the logger may safely outlive the
hook without `clear_sinks()`.

## 4. Fatal handler

`Telemetry::install_fatal_handler()` registers a process-wide
`dg::platform::setFatalHandler` callback (only one telemetry instance may own
it at a time; `fatal_handler_installed()` reports ownership). When the
platform fatal path fires:

1. The callback calls `handle_fatal_message(message)`, which uses
   `Mutex::tryLock()` so it never deadlocks if another thread holds the
   telemetry lock; when the lock is unavailable it returns `false` and skips
   the file write.
2. It formats and appends the `[FATAL] crash: FATAL message=...` record and
   flushes the log file.
3. It writes `[FATAL] <message>` to stderr and flushes stderr, then returns so
   `dg::platform::fatalError` aborts as usual.

Uninstall with `uninstall_fatal_handler()`; the `Telemetry` destructor also
uninstalls it if still owned. `AppTelemetry::initialize()` installs the handler
(and refuses to start telemetry, returning `false`, when another instance
already owns it); `AppTelemetry::shutdown()` uninstalls it before releasing the
instance and is also called by the destructor. On the host,
`dg_headless_loop --simulate-fatal` exercises the installed platform handler
after a normal run and is verified by `executable.headless_telemetry_verify`.

## 5. CLI and demo

`drunken_goddess` enables telemetry by default (the host `src/main.cpp` binary
emits the three host-path milestones around the recovered runtime session; the
PS4 ELF `ps4_entry.cpp` emits all six built-ins via `RuntimeFacade`):

* default: append to `<logDir>/telemetry.log`, attach to the app logger, echo
  generated telemetry records to stderr, install the fatal handler, and emit
  `process_start`, `platform_ready` (if platform init succeeds) and
  `startup_complete` (host CLI path; PS4 ELF adds `package_ready`,
  `title_ready`, `interactive_ready` on normal startup).
* `--telemetry-file PATH` / `--telemetry-file=PATH`: use PATH instead of the
  default path.
* `--no-telemetry`: disable telemetry file/hooks; conflicts with
  `--telemetry-file`.
* `--log-file PATH` still routes application logs to PATH; telemetry echo
  stays on stderr so Klog capture keeps seeing milestones.
* `--console-commands-check` (p29, PS4 ELF + host): runs the six console-command
  checks before logger/telemetry init, prints and (with `--log-file PATH`)
  appends the canonical `console_commands: RESULT PASS ...` / `RESULT FAIL
  reason=...` line, and exits 0/1.
* `--simulate-fatal` (p29, PS4 ELF + host): flushes telemetry after
  `process_start` and calls `dg::platform::fatalError("simulated fatal:
  --simulate-fatal")`; the installed handler writes `<UTC> [FATAL] crash: FATAL
  message=simulated fatal: --simulate-fatal`, mirrors `[FATAL] ...` to
  stderr/Klog, then aborts. Use a dedicated `--telemetry-file` for this run so
  the FATAL record never enters the normal session log (conflicts with
  `--console-commands-check`).
* `--max-frames N` (p29, PS4 ELF): stop the frame loop after N frames (0/unset
  = run until system termination); host tests use
  `RuntimeFacadeOptions::maxFrames` directly.

Device marker/telemetry wiring in `src/ps4_app/device_markers.{h,cpp}` +
`ps4_entry.cpp` + `ps4_runtime_ports.cpp` covers the runtime `audio:`, `pad:`,
`video:`, `saves:` and `cleanup:` markers, measured executable `MEMORY`
snapshots after startup and every 300 frames, the `console_commands:` check and
the fatal-injection path. Host offline verification lives in
`tests/ps4_app/test_device_markers.cpp` (`dg_device_markers_tests`); on-console
execution remains **PENDING** (`docs/ps4/device_testing.md`).

`dg_telemetry_demo` emits a deterministic sample report (fixed wall clock
`2026-12-29T12:00:00Z`, scripted monotonic offsets) to stdout and summary lines
to stderr. Options: `--out PATH` appends the same records to PATH;
`--fatal` calls `dg::platform::fatalError("simulated fatal: demo crash path")`
after the session to exercise the fatal handler and flush.

```powershell
build\s07\bin\dg_telemetry_demo.exe --out build\s07\demo.log
```

The 15-line sample output. The canonical `--out` file is 1922 bytes with 15
`\n` bytes and 0 CR bytes (SHA-256
`0e6246bc1ed87d46701014242670ce445f7c64e362abcd39dea81aa5de81671e`):

```text
2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=process_start seq=1 t_ms=0 delta_ms=0 frames=0 mem_total_bytes=0 over_budget=0
2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=platform_ready seq=2 t_ms=42 delta_ms=42 frames=0 mem_total_bytes=56623104 over_budget=0
2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=package_ready seq=3 t_ms=103 delta_ms=61 frames=0 mem_total_bytes=58720256 over_budget=0
2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=title_ready seq=4 t_ms=615 delta_ms=512 frames=0 mem_total_bytes=192937984 over_budget=0
2026-12-29T12:00:00Z [WARN ] telemetry: FRAME_STATS frames=120 window=120 mean_ms=16.678 min_ms=16.000 p50_ms=16.667 p95_ms=16.667 p99_ms=16.667 max_ms=22.000 fps=59.96 over_budget=1 budget_ms=16.667
2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=interactive_ready seq=5 t_ms=895 delta_ms=280 frames=120 mem_total_bytes=176160768 over_budget=0
2026-12-29T12:00:00Z [INFO ] telemetry: MILESTONE name=startup_complete seq=6 t_ms=955 delta_ms=60 frames=120 mem_total_bytes=176160768 over_budget=0
2026-12-29T12:00:00Z [INFO ] telemetry: MEMORY_TOTAL current_bytes=176160768 peak_bytes=192937984
2026-12-29T12:00:00Z [INFO ] telemetry: MEMORY category=executable current_bytes=50331648 peak_bytes=50331648
2026-12-29T12:00:00Z [INFO ] telemetry: MEMORY category=runtime current_bytes=6291456 peak_bytes=6291456
2026-12-29T12:00:00Z [INFO ] telemetry: MEMORY category=render_targets current_bytes=25165824 peak_bytes=25165824
2026-12-29T12:00:00Z [INFO ] telemetry: MEMORY category=textures current_bytes=50331648 peak_bytes=67108864
2026-12-29T12:00:00Z [INFO ] telemetry: MEMORY category=audio current_bytes=8388608 peak_bytes=8388608
2026-12-29T12:00:00Z [INFO ] telemetry: MEMORY category=gameplay current_bytes=33554432 peak_bytes=33554432
2026-12-29T12:00:00Z [INFO ] telemetry: MEMORY category=file_cache current_bytes=2097152 peak_bytes=2097152
```

The demo uses a ring capacity of 8 so its stderr summary shows rollover
(`ring_overwritten=7`). The memory values are scripted demo inputs, not a real
allocator/GPU measurement; runtime integration should feed real counters into
`set_memory_usage`/`add_memory_usage`.

### 5.1 App telemetry hook and headless milestones (s13)

`src/core/app_telemetry.h` is the narrow entry-point hook shared by the host
`drunken_goddess` CLI (`src/main.cpp`), the PS4 ELF entry
(`src/ps4_app/ps4_entry.cpp`) and `dg_headless_loop`. Initialize it as early as
possible, before platform initialization, and shut it down last:

```cpp
#include "core/app_telemetry.h"

auto logger = std::make_shared<dg::core::Logger>(dg::core::LogLevel::Info);
const dg::core::LogSink stderr_sink = dg::core::make_stderr_sink();
logger->add_sink(stderr_sink);  // normal app logs -> stderr / Klog

dg::core::AppTelemetry telemetry;
dg::core::AppTelemetryOptions options;
options.enabled = cli_options.telemetry_enabled;    // --no-telemetry => false
options.log_file_path = cli_options.telemetry_file; // empty => <logDir>/telemetry.log
options.echo_sink = stderr_sink;                    // share one stderr mutex/sink
std::string error;
if (!telemetry.initialize(options, logger, &error)) {
  // e.g. another Telemetry already owns the fatal handler; continue disabled
}
dg::core::set_default_logger(logger);
telemetry.milestone(dg::core::StartupMilestone::ProcessStart);
// ... dg::platform::initialize() ...
telemetry.milestone(dg::core::StartupMilestone::PlatformReady);
// ... package / title / gameplay setup ...
telemetry.record_frame(frame_nanos);   // once per rendered frame
telemetry.milestone(dg::core::StartupMilestone::StartupComplete);
telemetry.log_frame_stats();
telemetry.flush();
telemetry.shutdown();  // also uninstalls fatal handler; destructor repeats safely
```

`AppTelemetryOptions` fields: `enabled` (default true), `log_file_path`
(empty = default), `echo_to_stderr` (default true), `echo_sink` (optional
explicit sink, overrides stderr echo), `install_fatal_handler` (default true)
and `attach_logger` (default true). Forwarders mirror the s07 API:
`milestone(StartupMilestone | name)`, `log(level, category, message)`,
`record_frame(nanos)`, `log_frame_stats()`, `set_memory_usage()`,
`add_memory_usage()`, `log_memory_snapshot()`, `flush()`; all are no-ops when
disabled or after `shutdown()`. If the log file cannot be opened,
`initialize()` still returns true and the app should log
`telemetry.last_file_error()`.

`dg_headless_loop` adds `--telemetry-file PATH` / `--telemetry-file=PATH`,
`--no-telemetry` (conflicts with `--telemetry-file`, exit 2) and
`--simulate-fatal` (test hook that calls `dg::platform::fatalError` after the
run). `HeadlessOptions::observer` supplies `on_lifecycle` (first entry into
Boot/Title/Gameplay) and `on_frame(tick_dt_seconds)`; the headless CLI maps
them to `package_ready`, `title_ready`, `interactive_ready` +
`startup_complete` and feeds simulated tick durations into frame stats. The
same observer is available to r11 for real state transitions.

## 6. How c12 device log capture consumes it

`docs/ps4/device_testing.md` section 5 defines the c12 telemetry channel as a
raw TCP plain-text stream (GoldHEN Klog, default port 3232) captured with
`scripts/ps4/device/ps4_log_capture.py`, which writes the raw bytes to a file
and reports `bytes`, `newline_count`, `sha256`, duration and stop reason.
c12 does not mandate a specific line grammar, so s07's contract is:

1. Telemetry output is plain ASCII/UTF-8 text, exactly one `\n`-terminated
   line per record. `newline_count` in the capture summary therefore equals
   the number of complete telemetry records (plus any non-telemetry kernel
   lines in the same Klog stream), and a mid-line crash cannot corrupt the
   framing of earlier records.
2. On device, telemetry echo goes to stderr (visible in Klog) and telemetry
   also appends to `<logDir>/telemetry.log` (default `<cacheDir>/logs/telemetry.log`,
   pulled or inspected through the c12 FTP helper as needed). Telemetry lines
   are self-identifying by `telemetry:` (generated records) and `crash: FATAL`
   (fatal marks), with UTC `YYYY-MM-DDTHH:MM:SSZ` timestamps at line start.
3. Start `ps4_log_capture.py` before launching the payload (c12 Phase 3), then
   correlate capture start/stop UTC timestamps with telemetry timestamps.

Example capture and filtering (same workflow as c12):

```powershell
python scripts\ps4\device\ps4_log_capture.py $PS4 --port 3232 `
  --out logs\ps4\klog.txt --seconds 120 --json
Select-String -Path logs\ps4\klog.txt -Pattern "telemetry:|crash: FATAL"
```

To capture the telemetry file itself over FTP (when FTP is enabled and the
path is confirmed), use `ps4_ftp.py get` with the resolved `<logDir>` path;
otherwise the Klog capture above already contains every echoed record. Raw
capture files are evidence kept outside git (see c12 rules); committed reports
should include only counts, hashes and short excerpts.

## 7. Known limits / next steps

* Frame stage times, draw calls, texture binds, streaming bytes/hitches and
  open handles listed in `runtime_constraints.md` rule 16 are not separate
  counters yet; the frame stats, memory categories and structured `log()` API
  are the base for adding them as those subsystems land.
* Startup phase values in section 2 are the `[ASSUMED]` budgets; hardware runs
  should validate and update them together with `runtime_constraints.md`. The
  PS4 ELF emits all six built-in milestones, so a console `--full-startup` run
  can exercise these caps once the real runtime flow (p28) and device markers
  (p29) are wired; console timing remains PENDING.
* No `fsync`/platform file-sync barrier and no cross-process file lock yet.
  These require a small d02 platform addition or a posix `fsync`/Win32
  `FlushFileBuffers` hook before claiming power-loss durability.
* Real memory/GPU accounting hooks (allocator wrapper, renderer resource
  tracking) still need to feed the counters.
* `LogLevel::Fatal` records ingested via the logger hook flush the file, but
  they do not abort the process; only `handle_fatal_message` / platform fatal
  paths write the `crash: FATAL message=...` marker.
