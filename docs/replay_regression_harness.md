# Replay/regression harness and deterministic golden corpus (r24)

## Scope

This document describes the r24 integration layer built on top of the done r07
deterministic replay/trace library (`src/replay/`, see
[`docs/replay_format.md`](replay_format.md)) and the done r09 A/V presentation
scheduler (`src/avsync/`). It adds:

* a committed golden-corpus contract (`dg-replay-golden`, version 1) with
  canonical JSON serialization, strict validation and rebaseline support;
* `dg_regression_runner`, a standalone host CLI to list, verify, run and
  update the corpus;
* a committed deterministic corpus under `tests/replay/golden/`
  (`manifest.json` + `boot_flow.replay.json`);
* host unit/CLI tests registered in the root build and host CI inventory;
* `ShellReplayAdapter`, a thin adapter exposing the replay/regression hooks the
  r11 runtime shell needs.

It does **not** implement the r11 runtime shell, platform initialization,
windowing, renderer/audio/video backends, state-machine construction or input
mapping. The adapter is only a link-time bridge for the future shell.

## Components

| Path | Purpose |
| --- | --- |
| `src/replay/include/dg/replay/regression.hpp` | Manifest/entry/metric types, parser/serializer, verify/update API, avsync scenario API |
| `src/replay/src/regression.cpp` | Golden contract implementation, replay/avsync scenario execution, corpus verify/update |
| `src/replay/include/dg/replay/shell_adapter.hpp` | `ShellReplayAdapter` r11 integration hooks |
| `src/replay/src/shell_adapter.cpp` | Adapter implementation over r07 `ReplayPlayer` / `record_boot_flow_scenario` |
| `src/replay/src/regression_main.cpp` | `dg_regression_runner` CLI |
| `tests/replay/test_regression.cpp` | Host tests for corpus contract, tamper detection, rebaseline, adapter and avsync scenario |
| `tests/replay/regression_cli_test.cmake` | End-to-end CLI contract test |
| `tests/replay/golden/manifest.json` | Committed golden corpus manifest (canonical bytes) |
| `tests/replay/golden/boot_flow.replay.json` | Committed r07 canonical JSON replay input |
| `docs/replay_regression_harness.md` | This document |

`dg_replay` links `dg_text` (for the strict JSON manifest reader) and, when
the target exists (root build and the standalone `tests/replay` project),
`dg_avsync` with `DG_REPLAY_HAVE_AVSYNC=1`. If a build has no `dg_avsync`,
replay entries still verify and `run_avsync_scenario()` returns an explanatory
error; `avsync_scenarios_available()` reports which mode was compiled in.

## Golden corpus contract

`tests/replay/golden/manifest.json` is a UTF-8 JSON object:

```json
{
  "contract": "dg-replay-golden",
  "version": 1,
  "entries": [ ... ]
}
```

Validation is strict: unknown/missing keys, duplicate ids, invalid id
characters (`[A-Za-z0-9_.-]`, 1..128 chars), bad hashes (must be 64 lowercase
hex), wrong metric key sets, non-integer/negative metrics, invalid relative
paths and replay-only fields on avsync entries are all rejected with
deterministic error strings. Replay `input` paths are relative POSIX-style
`.json` paths without `..` or `:` segments; the manifest directory is the base
directory.

Entry kinds:

* `replay`: requires `input`, optional `regenerate`, and the replay metric keys
  `frames`, `events`, `ticks`, `events_dispatched`, `transitions`, `renders`,
  `quit`, `stack_empty`.
  * `regenerate` is either absent/empty (static committed replay file) or
    `"boot_flow"`. For `boot_flow`, the committed JSON must be byte-identical
    to `record_boot_flow_scenario(scenario)` output, the live recording hash
    must match `expected_hash`, and `update` re-emits it.
  * Verification also proves the replay header scenario/expected hash match
    the manifest, the trace text SHA-256 matches the computed hash, metrics
    match, and an encode-binary -> decode-binary -> re-encode cycle is
    byte-stable and replays to the same trace hash/metrics.
* `avsync`: no `input`/`regenerate`; metric keys `ticks`, `running_ticks`,
  `paused_ticks`, `stalled_ticks`, `underrun_ticks`, `clock_updates`,
  `audio_driven_updates`, `platform_fallback_updates`, `stall_fallbacks`,
  `hard_resyncs`, `rendered_frames`, `sim_ticks_run`, `sim_ticks_dropped`.
  Verification hashes the canonical scheduler `makeReport()` text and checks
  metrics.

`serialize_golden_manifest()` produces canonical 2-space-indented JSON with LF
line endings and a trailing newline. A parse -> serialize round-trip is
byte-identical for the committed manifest; updating an unmodified corpus is a
byte-stable no-op.

### Committed entries

* `boot_flow` (replay, regenerate `boot_flow`): the recovered
  `dg::gameplay::boot::BootFlow` fresh-profile scenario in the observed
  user-gated order (boot_checks -> loading -> language_select -> boot_notice ->
  splash -> logo -> title -> quit; 132 variable-dt frames, 116 events, 695
  ticks, 21 dispatched events, 8 transitions, 125 renders, quit + empty stack).
  Expected trace hash
  `c98739e891b8a8738a7ab12618994b55dc4751f6d2c97bcf9c4e6e7f14c12d07`
  (SHA-256 of the canonical trace text; also stored in the replay header).
* `avsync_manual_scheduler` (avsync): deterministic 90-tick r09
  `PresentationScheduler` scenario using `ManualPlatformTimer` and a fixed-step
  `core::GameLoop` probe state (no files/devices/window): audio-locked ticks,
  under-rendered drift/slew ticks, a seek, paused ticks, underrun fallback,
  a >0.5 s stall fallback and re-lock. Expected report hash
  `92342fcab34cb0dbc93b6eea80a9d8bb4da5eade302a736066dbd454fe8180b4`.

The committed hashes are bit-exact across compilers/tools (verified with GCC
14.2, Clang 20.1.8 and host CTest; CI covers Linux GCC and Windows MSVC in
C++17 and C++20). The trace/report text formats use canonical decimal/hex IEEE
bit patterns and contain no timestamps, locale-dependent formatting, pointer
values or process-dependent ordering.

## Standalone runner CLI

```text
dg_regression_runner verify --manifest FILE [--only ID] [--kind replay|avsync] [--json] [--verbose]
dg_regression_runner list   --manifest FILE [--kind replay|avsync] [--json]
dg_regression_runner run    --manifest FILE --only ID [--json] [--verbose] [--trace-out FILE] [--report-out FILE]
dg_regression_runner update --manifest FILE [--only ID] [--kind replay|avsync]
dg_regression_runner emit-replay --out FILE [--scenario NAME]
dg_regression_runner --help
```

Exit codes: `0` success, `1` verification/IO failure, `2` usage error.

Examples (from the repository root; binary is under
`build/<dir>/bin/dg_regression_runner` in the root build and
`build/<dir>/dg_replay_build/dg_regression_runner` in the standalone
`tests/replay` build):

```powershell
dg_regression_runner verify --manifest tests/replay/golden/manifest.json
dg_regression_runner verify --manifest tests/replay/golden/manifest.json --only boot_flow --verbose --json
dg_regression_runner run --manifest tests/replay/golden/manifest.json --only boot_flow --trace-out demo.trace
dg_regression_runner run --manifest tests/replay/golden/manifest.json --only avsync_manual_scheduler --report-out avsync.report
```

`verify` prints one `PASS`/`FAIL` line per selected entry plus a summary line
with `entries=`, `checked=`, `passed=`, `failed=`, `ok=`. `--verbose` includes
captured trace/report text (and `--json` embeds it). `run` writes the selected
entry's trace or report to `--trace-out`/`--report-out`; those options are
rejected for the opposite kind with exit code 2.

### Rebaselining

When a deliberate scenario or code change changes the expected output, update
the corpus and commit both files:

```powershell
dg_regression_runner emit-replay --out tests/replay/golden/boot_flow.replay.json
dg_regression_runner update --manifest tests/replay/golden/manifest.json
dg_regression_runner verify --manifest tests/replay/golden/manifest.json
```

`update` recomputes hashes/metrics for selected entries, rewrites regenerate
replay inputs (and replay headers with stale expected hashes) canonically, and
writes the manifest deterministically. It does not accept `--json`/`--verbose`
or output flags. Filtered updates (`--only`/`--kind`) touch only selected
entries. On any error it stops and reports the entry context; it never reports
success with partial results.

## r11 runtime shell adapter

`dg::replay::ShellReplayAdapter` (`include/dg/replay/shell_adapter.hpp`) is
the only integration hook for the r11 host runtime shell. The shell remains
responsible for platform init, windowing, renderer/audio/video backends,
constructing and priming the `core::StateMachine` stack, input mapping and
frame pacing. The adapter provides:

```cpp
#include "dg/replay/shell_adapter.hpp"

dg::replay::ShellReplayAdapter adapter("tests/replay/golden/manifest.json");

// Headless/scripted self-test: no window or platform/audio/video service.
dg::replay::GoldenVerifySummary summary = adapter.verifyGolden();          // all entries
// or adapter.verifyGolden("boot_flow");

// Record the built-in recovered BootFlow scenario; optional scenario override.
dg::replay::BootFlowRecordResult demo = dg::replay::ShellReplayAdapter::recordBootFlowScenario();

// Replay on a shell-prepared machine (same queued initial stack, same bridge):
auto outcome = dg::replay::ShellReplayAdapter::replayOnMachine(data, machine);
if (!outcome.ok) { /* outcome.error, expected_hash, actual_hash, trace_text, metrics */ }

// Same SHA-256 canonical hashing used for corpus hashes.
std::string hash = dg::replay::ShellReplayAdapter::hashOutput(text);
```

Behavior and constraints:

* Links only against `dg_replay` (and its existing dependencies); the
  standalone runner CLI is not required by the shell.
* `verifyGolden()` creates no window/backend and works from a headless
  self-test or shell CLI mode. An empty manifest path returns a clear error.
* `recordBootFlowScenario()` calls `record_boot_flow_scenario()`; it drives
  the recovered `dg::gameplay::boot::BootFlow` state machine with the scripted
  d07 timeline and `boot_flow_input_bridge` (confirm/cancel/navigation edges
  matching the runtime shell). Shell-specific scenes can be recorded through
  r07 `RecordSession` with the shell's own `InputBridge`.
* `replayOnMachine()` validates `data`, attaches a `TraceRecorder` via
  `ReplayPlayer`, restores any previous `StateObserver`, and returns the trace
  hash/metrics/outcome. The caller must queue the identical initial state stack
  and pass the same bridge used for recording. Replay failure (logical input
  mismatch, bad data, hash mismatch) sets `ok=false` with a diagnostic; the
  adapter never mutates shell state beyond replaying the supplied frames.
* `hashOutput()` is the lowercase SHA-256 of the exact canonical text; it
  matches the corpus hash function. `dg_replay_tests`/`dg_regression_tests`
  check known SHA-256 vectors and trace/report equality.

## Host CI and tests

Root `CMakeLists.txt` registers `dg_regression_runner` (host only) and
`dg_regression_tests`; `tests/replay/CMakeLists.txt` adds:

* `dg_regression_tests` (unit/contract/tamper/rebaseline/adapter/avsync tests)
* `dg_regression_runner_verify` (verifies the committed corpus)
* `dg_regression_cli_e2e` (CLI contract, including update/tamper round-trip)

`tools/ci/host_test_inventory.py` lists all three required tests under the
`replay` module, so the Linux GCC and Windows MSVC C++17/C++20 host CI jobs
(`.github/workflows/build-host.yml`) fail if they disappear. `tests/replay`
also remains a standalone CMake project that assembles the needed
platform/audio/video/render/avsync stack and runs all five replay/regression
tests without the root project.

## Limitations and non-goals

* The committed replay corpus contains the built-in recovered `boot_flow`
  BootFlow scenario; game-specific scripted camera/gameplay replays require
  shell r11 or later scene producers to record and add entries (contract is
  generic for static `input` entries once recorded).
* The built-in avsync scenario is a synthetic, file/device-free scheduler
  exercise; it does not decode video or open audio hardware.
* `dg_regression_runner` and corpus verification perform file I/O and are
  host tools; the PS4 cross-compile matrix covers `dg_replay` (and its CLI),
  not the standalone regression runner.
* The manifest metric parser uses the strict JSON reader whose numbers are
  doubles; metric values must be integers at most 2^53.
* `update` writes in place with no backup; run it intentionally, inspect the
  diff, and commit both the manifest and replay JSON. It is not a substitute
  for reviewing behavior changes.
* Golden hashes lock deterministic behavior of the host runtime modules, not
  original-game visual/audio parity and not PS4 device execution.
* The r11 shell hook is covered by host tests with the recovered BootFlow
  machine; end-to-end shell integration is validated when r11 lands and links
  `dg_replay`.
