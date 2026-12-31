# Deterministic input replay and regression trace (r07)

## Scope

This document specifies the replay data model, the binary (`.dgrp`) and JSON
encodings, the canonical regression trace and trace hash, the validation and
replay semantics, and the C++/CLI API delivered by `src/replay/`.

The replay harness is host-testable, deterministic and OS/compiler
independent: floating point values are compared and hashed by their exact
IEEE-754 bit patterns, so a trace hash recorded on one compiler matches a
trace produced by another compiler for the same scenario and input timeline.

## Components

| Path | Purpose |
| --- | --- |
| `src/replay/include/dg/replay/replay_types.hpp` | `ReplayHeader`, `ReplayFrame`, `InputEvent`, `ReplayData`, bit helpers, `validate_replay` |
| `src/replay/include/dg/replay/replay_codec.hpp` | Binary/JSON encode/decode and file load/save |
| `src/replay/include/dg/replay/trace.hpp` | `TraceRecorder` (d08 `StateObserver`), canonical trace text and SHA-256 hash |
| `src/replay/include/dg/replay/recorder.hpp` | `ReplayRecorder` (low-level timeline builder), `RecordSession`, `InputBridge` |
| `src/replay/include/dg/replay/player.hpp` | `ReplayPlayer` (deterministic frame-by-frame replay) |
| `src/replay/include/dg/replay/harness.hpp` | Built-in recovered BootFlow scenario (`record_boot_flow_scenario` / `replay_boot_flow_scenario`, `boot_flow_input_bridge`) |
| `src/replay/include/dg/replay/sha256.hpp` | Self-contained SHA-256 implementation |
| `src/replay/include/dg/replay/replay.hpp` | Umbrella header |
| `src/replay/CMakeLists.txt` | `dg_replay` library and `dg_replay` CLI target |
| `tests/replay/` | Standalone CMake project with unit tests and CLI end-to-end test |

`src/replay/CMakeLists.txt` links against `dg_core_state` and `dg_input` when
those targets already exist (root build) and otherwise defines/creates them
from `src/core/` and `src/input/` sources, so `tests/replay/` can be
configured and built standalone without root `CMakeLists.txt` changes.

The only change outside `src/replay/` and `tests/replay/` is the additive,
non-owning `core::StateObserver` hook in `src/core/state_machine.h/.cpp`:

- `StateObserver::on_transition(sm, kind, subject, replaced, depth_before, depth_after, rejected)`
- `StateObserver::on_event(sm, event, consumed, last_state)`
- `StateObserver::on_render(sm, state, render_context)`
- `StateMachine::set_observer(StateObserver*)` / `observer()`

Callbacks fire after the corresponding operation completes. `Clear` emits one
transition callback per popped state, top to bottom. Rejected transition
requests are reported with `rejected = true`. Existing behavior and return
counts are unchanged (the pre-existing d08 test suite passes unmodified).

## Data model

```cpp
struct ReplayHeader {
    std::string scenario;                    // 0..128 chars [A-Za-z0-9_.:/-]
    double fixed_dt;                         // (0, 10], default 1/60
    std::uint32_t max_fixed_steps_per_frame; // [1, 1024], default 8
    double max_frame_dt;                     // [0, 60], default 0.25
    bool stop_on_empty_stack;                // default true
    input::InputConfig input_config;         // d07 deadzones/repeat timing
    std::string expected_trace_hash;         // empty or 64 lowercase hex chars
};

struct ReplayFrame {
    std::uint64_t timestamp_ns;  // non-decreasing across frames
    double real_dt;              // finite, [0, 3600]
    bool paused;                 // recorded pause: sample input, freeze simulation
    std::vector<InputEvent> events;
};

struct InputEvent {
    std::uint64_t timestamp_ns;  // >= frame timestamp, non-decreasing across frames
    InputEventKind kind;         // RawKeyboard=1 .. CoreEvent=5
    // kind-specific payload fields (only the relevant fields are encoded/traced)
};
```

Event kinds and payloads:

| Kind | Value | Payload | Meaning |
| --- | --- | --- | --- |
| `RawKeyboard` | 1 | `keyboard_bits` (u64) | Full raw keyboard bit snapshot after the event |
| `RawGamepad` | 2 | `gamepad` state | Full raw gamepad snapshot (buttons, 4 stick axes, 2 triggers, connected) |
| `ActionSet` | 3 | `action_set` (u8) | `InputManager::set_action_set()` call |
| `LogicalAction` | 4 | `logical_action`, `action_set`, `action_state` | Logical state change derived by d07 |
| `CoreEvent` | 5 | `core::Event` type + up to 32 payload bytes | Event pushed into `StateMachine::events()` |

`ReplayData` is `{ ReplayHeader header; std::vector<ReplayFrame> frames; }`.
Limits: at most `kMaxFrames = 1000000` frames and
`kMaxEventsPerFrame = 4096` events per frame.

## Validation rules

`validate_replay(data, &error)` is shared by the encoders, both decoders and
`ReplayPlayer`. It rejects:

- `scenario` longer than 128 bytes or containing characters outside
  `[A-Za-z0-9_.:/-]`.
- Non-finite or out-of-range `fixed_dt` (must be in `(0, 10]`) or
  `max_frame_dt` (must be in `[0, 60]`).
- `max_fixed_steps_per_frame` outside `[1, 1024]`.
- Any `input_config` deadzone/threshold outside `[0, 1]`, or repeat
  delay/interval above `1000000`.
- Non-empty `expected_trace_hash` that is not exactly 64 lowercase hex
  characters.
- More than `kMaxFrames` frames or `kMaxEventsPerFrame` events in a frame.
- A frame timestamp lower than the previous frame timestamp (equal timestamps
  are allowed).
- Non-finite or negative `real_dt` (or above 3600 s).
- An event timestamp lower than its frame timestamp or lower than the previous
  event's timestamp.
- `RawKeyboard` bits outside `input::kKeyCount`; `RawGamepad` undefined button
  bits, non-finite/out-of-range axes (`[-1,1]`, small float tolerance) or
  triggers (`[0,1]`); `ActionSet`/`LogicalAction` ids or action sets outside
  their enums; non-finite/out-of-range logical analog values (`x,y` in
  `[-1.001,1.001]`, `magnitude` in `[0,2]`) or `held_frames > 1000000000`.
- `CoreEvent` type `0` or payload larger than 32 bytes.

Validation errors are deterministic strings including frame/event indices.

## Binary format (`DGRP`, version 1)

All multi-byte fields are little-endian. `f32`/`f64` store the raw IEEE-754
bit pattern (`double_bits` / `float_bits`). `str` is `u16` byte length
followed by that many bytes (no NUL terminator).

### Header

| Offset | Type | Field |
| --- | --- | --- |
| 0 | bytes[4] | Magic `DGRP` (`44 47 52 50`) |
| 4 | u16 | Format version = 1 |
| 6 | u16 | Reserved = 0 (must be 0) |
| 8 | str | `scenario` |
| - | f64 | `fixed_dt` |
| - | u32 | `max_fixed_steps_per_frame` |
| - | f64 | `max_frame_dt` |
| - | u8 | `stop_on_empty_stack` (0/1) |
| - | f32 x4 | `stick_deadzone`, `stick_outer_deadzone`, `stick_as_dpad_threshold`, `trigger_deadzone` |
| - | u32 x2 | `repeat_delay_frames`, `repeat_interval_frames` |
| - | str | `expected_trace_hash` |
| - | u32 | `frame_count` |
| - | u32 | `body_size` (bytes) |
| - | u32 | `body_crc32` (standard CRC-32, polynomial `0xEDB88320`, over body bytes only) |
| - | bytes | Body (`body_size` bytes) |
| - | bytes[8] | End marker `DGRPEND\0` (`44 47 52 50 45 4E 44 00`) |

### Body

Repeated `frame_count` times:

| Type | Field |
| --- | --- |
| u64 | `timestamp_ns` |
| f64 | `real_dt` |
| u8 | frame flags (bit 0 = `paused`; bits 1..7 must be 0) |
| u16 | `event_count` (<= 4096) |
| event... | `event_count` encoded events |

Each event:

| Type | Field |
| --- | --- |
| u64 | `timestamp_ns` |
| u8 | `kind` (1..5) |
| payload | Kind-specific (see below) |

Event payloads:

- `RawKeyboard` (1): `u64 keyboard_bits`.
- `RawGamepad` (2): `u32 buttons`, `f32 lx`, `f32 ly`, `f32 rx`, `f32 ry`,
  `f32 lt`, `f32 rt`, `u8 connected` (0 or 1).
- `ActionSet` (3): `u8 action_set`.
- `LogicalAction` (4): `u8 logical_action`, `u8 action_set`, `u8 flags`
  (bit 0 `held`, bit 1 `just_pressed`, bit 2 `just_released`, bit 3
  `repeated`; bits 4..7 must be 0), `u32 held_frames`, `f32 x`, `f32 y`,
  `f32 magnitude`.
- `CoreEvent` (5): `u32 type`, `u8 payload_size` (0..32), `payload_size` raw
  payload bytes. `sequence` is not stored; it is zeroed on load.

### Binary decoder checks

The decoder fails with a descriptive error on: bad magic, unsupported version,
non-zero reserved field, truncated header/body/event, `stop_on_empty_stack`
above 1, missing/corrupt end marker, trailing or short bytes relative to
`body_size`, body CRC-32 mismatch, unknown frame flag bits, unknown event
kind/flags, frame/event count over limits, leftover bytes inside the body
after decoding `frame_count` frames, or any `validate_replay` violation.

## JSON format

`encode_replay_json` emits a single-line, canonical, ASCII document with a
fixed key order. `decode_replay_json` accepts optional JSON whitespace between
tokens and rejects trailing data, duplicate keys, unknown or missing keys
(exact key set per object), invalid escapes/literals/numbers, and anything
that fails `validate_replay`.

Root schema:

```json
{
  "format": "dg-replay",
  "version": 1,
  "scenario": "boot_flow",
  "config": {
    "fixed_dt": 0.016666666666666666,
    "max_fixed_steps_per_frame": 8,
    "max_frame_dt": 0.25,
    "stop_on_empty_stack": true,
    "input": {
      "stick_deadzone": 0.200000003,
      "stick_outer_deadzone": 0.949999988,
      "stick_as_dpad_threshold": 0.5,
      "trigger_deadzone": 0.100000001,
      "repeat_delay_frames": 12,
      "repeat_interval_frames": 4
    }
  },
  "expected_trace_hash": "<64 lowercase hex or empty>",
  "frames": [
    {
      "t_ns": 0,
      "real_dt": 0.012,
      "paused": false,
      "events": [
        { "t_ns": 0, "kind": "keyboard", "bits": 1 },
        { "t_ns": 0, "kind": "gamepad", "buttons": 0,
          "lx": 0, "ly": 0, "rx": 0, "ry": 0, "lt": 0, "rt": 0,
          "connected": false },
        { "t_ns": 0, "kind": "action_set", "set": "SearchControls" },
        { "t_ns": 0, "kind": "logical", "action": "MoveStick",
          "set": "SearchControls", "held": true, "just_pressed": true,
          "just_released": false, "repeated": false, "held_frames": 1,
          "x": 0.9, "y": 0.2, "magnitude": 0.921954453 },
        { "t_ns": 0, "kind": "core_event", "type": 10, "payload": "0102" }
      ]
    }
  ]
}
```

Notes:

- Doubles are printed with `%.17g`, floats with `%.9g`, which round-trip the
  exact IEEE-754 values. Integer fields are unsigned decimal; non-integer
  tokens, negatives, and overflow are rejected for integer fields.
- Action set and logical action names are the d07 `action_set_name()` /
  `logical_action_name()` strings; action set names are `GameControls` and
  `SearchControls` (see `src/input/actions.hpp`).
- `core_event.payload` is lowercase hex, even length, at most 64 hex chars.
- `load_replay_file` sniffs the first 4 bytes: `DGRP` means binary, anything
  else is parsed as JSON.

## Canonical regression trace

`TraceRecorder` produces newline-terminated ASCII lines. All floats/doubles
are written as exact big-endian-style lowercase hex of their IEEE-754 bits
(16 hex digits for `double`, 8 for `float`); integers are decimal.

| Line | Fields |
| --- | --- |
| `HDR` | `trace=1 format=1 scenario=<name> fixed_dt=<hex64> max_steps=<n> max_frame_dt=<hex64> stop_on_empty=<0/1> dz=<f32>:<f32>:<f32>:<f32> repeat=<delay>:<interval>` |
| `FB` | Frame begin: `frame=<i> t_ns=<ns> real_dt=<hex64> paused=<0/1>` |
| `IN` | Input event replay: `frame=<i> t_ns=<ns> kind=<name> ...` (same payload fields as the event; float bits as hex, core payload as hex or `-`) |
| `LOG` | Derived logical state for changed actions: `frame=<i> set=<name> vdf_bits=<hex32> action=<name> held= jp= jr= rep= held_frames= x=<hex32> y=<hex32> mag=<hex32>` |
| `EVT` | Dispatched core event (observer): `frame=<i> type=<n> seq=<n> payload_size=<n> payload=<hex/-> consumed=<0/1> by=<state or ->` |
| `TXN` | State transition (observer): `frame=<i> kind=<Push/Pop/Replace/Clear> subject=<state or -> replaced=<state or -> depth=<a>-><b> rejected=<0/1> stack=<comma names or ->` |
| `RND` | Per-state render output (observer, bottom to top): `frame=<i> state=<name> render_frame=<n> tick=<n> alpha=<hex64> elapsed=<hex64>` |
| `FE` | Frame end: `frame=<i> advanced=<0/1> ticks=<n> dropped=<n> rendered=<0/1> alpha=<hex64> sim=<hex64> tick=<n> stack=<comma names or ->` |
| `END` | Summary: `frames=<n> ticks=<n> events=<n> transitions=<n> state_renders=<n>` |

The trace hash is the lowercase SHA-256 of the complete final trace text
(including the trailing newline after `END`). The same hash computed while
recording is stored in `header.expected_trace_hash` by
`RecordSession::finish()`. Anything that changes the trace text changes the
hash, including frame timestamps, `real_dt`, paused flags, raw input
snapshots (even keys not mapped to actions), logical action states, state
stack transitions, dispatched events and render outputs.

## Recording and replay semantics

`RecordSession(header, machine, bridge)`:

1. Builds a fixed-step `core::GameLoop` from the header
   (`fixed_dt`, `max_fixed_steps_per_frame`, `max_frame_dt`,
   `stop_on_empty_stack`) and a d07 `InputManager` from `header.input_config`.
2. Installs its `TraceRecorder` as the machine's `StateObserver`, restoring
   any previous observer on destruction. The caller must prepare the machine
   identically to playback (for the built-in scenario, create a
   `dg::gameplay::boot::BootFlow` and call `install(machine)` before
   constructing the session; keep the flow alive while it runs).
3. `step(timestamp_ns, real_dt, raw)` performs one recorded frame:
   - starts a replay frame (`timestamp_ns`, `real_dt`, recorded `paused` flag);
   - emits `ActionSet` if `request_action_set()` was called, then
     `RawKeyboard` / `RawGamepad` events when the raw snapshot changed;
   - runs `InputManager::update(raw)` and emits a `LogicalAction` event for
     every action whose `ActionState` changed from the previous frame;
   - if not paused: calls the `InputBridge` and `GameLoop::advance(real_dt)`;
     if paused: records/traces input only, no bridge, no advance, no ticks;
   - ends the frame and commits it.
4. `finish()` appends the trace `END` line, computes the hash, writes it into
   the replay header and returns `ReplayData`.

`ReplayPlayer(data, machine, bridge)`:

1. Defensively validates `data`, builds the same fixed-step `GameLoop` and
   `InputManager` and attaches a fresh `TraceRecorder`.
2. For each frame, processes recorded events in order: applies keyboard/gamepad
   snapshots, queues `ActionSet` switches, pushes `CoreEvent`s into the
   machine queue; then calls `InputManager::update(raw)` and re-derives the
   logical state. The number, order, action, action set and exact `ActionState`
   of the derived changes must match the recorded `LogicalAction` events,
   otherwise replay fails with `logical input mismatch` (catches tampered
   logical events before they can drive the simulation).
3. If the frame is not paused, calls the bridge and `GameLoop::advance(real_dt)`;
   pauses if the frame is paused. Variable real `real_dt` values are mapped to
   fixed steps by `GameLoop` (clamped to `max_frame_dt`, capped at
   `max_fixed_steps_per_frame`, excess whole steps counted as `dropped_steps`).
4. Runtime `pause()` / `resume()` on the player is independent of recorded
   frame pause flags: while paused, `step_frame()` returns true without
   consuming a frame and `play()` stops immediately.
5. `trace_hash()` finalizes the trace and compares it with
   `data.header.expected_trace_hash` when that field is non-empty
   (`hash_matches()`). Execution of all frames with a mismatching hash still
   leaves `ok() == true`; `hash_matches()` is false. Malformed data or logical
   mismatch sets `ok() == false` and stops.

Default input bridge (`default_menu_bridge`): maps `just_pressed` edges of
logical `Confirm` to `core::event_type::kMenuConfirm`, `Cancel` to
`kMenuCancel`, and `Menu` to `kMenuPause` (the legacy menu contract used by
`src/core/placeholder_states.cpp`). The built-in recovered BootFlow scenario
uses `boot_flow_input_bridge`, which mirrors the runtime shell mapping
(`src/runtime/runtime_app.cpp`): Confirm/Cancel -> `kMenuConfirm`/`kMenuCancel`,
Up/Down/Left/Right just-pressed or repeated -> BootFlow navigation events
1100..1103, Menu -> `kMenuPause`. Callers can pass a custom `InputBridge`
lambda to either `RecordSession` or `ReplayPlayer`; both must use the same
bridge for hashes to match. `ShellReplayAdapter::replayOnMachine` defaults to
`boot_flow_input_bridge`.

## CLI (`dg_replay`)

```
dg_replay record --out FILE [--format binary|json] [--scenario NAME] [--trace-out FILE]
dg_replay replay --in FILE [--expect-hash HEX64] [--verbose] [--trace-out FILE]
dg_replay inspect --in FILE
```

- `record` runs the built-in `boot_flow` scenario (69 variable-dt frames /
  109 events covering the recovered BootFlow boot_checks -> loading ->
  boot_notice -> boot_logo -> language_select -> title -> quit sequence,
  action-set switching, analog sticks, ignored early/skip/cancel inputs, a
  dropped-steps frame, a recorded pause span and title-menu Cancel quit),
  writes the replay and prints frame/event/tick counters plus `trace_hash`.
- `replay` loads binary or JSON, replays all frames through a fresh recovered
  BootFlow machine and prints `actual_trace_hash`, `expected_trace_hash`,
  counters and `replay ok hash_match=yes|no`. With `--expect-hash`, the supplied
  hash must match the replayed trace hash (independent of the embedded header
  hash). A mismatch or malformed file prints an error to stderr and exits 1.
- `inspect` prints the header fields, frame/event counts and expected hash.
- Exit codes: `0` success, `1` malformed file / replay error / hash mismatch,
  `2` CLI usage errors.

## Using the API from r01 integration

```cpp
#include "dg/replay/replay.hpp"
#include "gameplay/boot_sequence.h"

// Recording (once per frame, after collecting raw d07 input):
dg::replay::ReplayHeader header;
header.scenario = "boot_to_gameplay";
header.fixed_dt = 1.0 / 60.0;
header.max_fixed_steps_per_frame = 8;
header.max_frame_dt = 0.25;
header.stop_on_empty_stack = true;
header.input_config = dg::input::InputConfig{};

dg::core::StateMachine machine;
dg::gameplay::boot::BootFlow flow;
flow.install(machine);                                  // same initial state
dg::replay::RecordSession session(header, machine);     // or custom bridge
// each host frame:
if (!session.step(timestamp_ns, real_dt, raw_input)) { /* handle error */ }
// at end:
dg::replay::ReplayData replay = session.finish();
dg::replay::save_replay_file(replay, "run.dgrp", dg::replay::ReplayFormat::Binary);

// Playback / CI regression:
auto loaded = dg::replay::load_replay_file("run.dgrp");
if (!loaded.ok) { /* malformed */ }
dg::core::StateMachine replay_machine;
dg::gameplay::boot::BootFlow replay_flow;
replay_flow.install(replay_machine);
dg::replay::ReplayPlayer player(loaded.data, replay_machine);
if (!player.play() || !player.ok() || !player.hash_matches()) { /* regression */ }
```

For a scenario other than the recovered BootFlow, prepare the same initial
state stack and queue contents in both the recording and replaying machines,
and keep the `InputBridge` and `InputConfig` identical.

## Golden regression corpus and r11 shell adapter (r24)

The committed golden corpus (`tests/replay/golden/manifest.json`), standalone
`dg_regression_runner` CLI, verify/update contract and `ShellReplayAdapter`
r11 hook are specified in
[`docs/replay_regression_harness.md`](replay_regression_harness.md).

## Verification

See `reports/tasks/r07.md` for exact build/test commands and counts. The
standalone test project builds with MinGW g++ 14.2 and Clang on Windows:

```powershell
cmake -S tests/replay -B build/replay-mingw -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe
cmake --build build/replay-mingw
ctest --test-dir build/replay-mingw --output-on-failure
```
