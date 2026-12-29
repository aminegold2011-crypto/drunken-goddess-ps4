# PS4 DualShock 4 hookup for `src/input/`

Status: **implemented and host-tested** (s04, building on d07/c07; extended by r26 with
`sceUserService` user-id wiring, `Ps4InputIntegration` and the isolated `RuntimeInput`
hook for r11 — see `docs/input_runtime_hook.md`). The conversion boundary
(`src/input/ps4_pad_hook.*`, `tests/input/test_ps4_hook.cpp`), host-testable backend core
(`src/input/ps4_input_core.*`), and PS4-only OpenOrbis source (`src/input/ps4_input.cpp`)
are committed. `ps4_input.cpp` is selected by `src/input/CMakeLists.txt` only for PS4
targets (`DG_TARGET_PS4`, `CMAKE_SYSTEM_NAME` `Orbis`/`PS4`, `DG_PLATFORM_TARGET=ps4`, or
explicit `-DDG_INPUT_BUILD_PS4_SCE_PAD=ON`) and links `-lScePad`. Host tests compile the
same translation unit against `tests/input/fake_orbis/orbis/Pad.h` +
`tests/input/fake_sce_pad.cpp`. PS4-target compilation of all `src/input/*.cpp` against the
OpenOrbis v0.5.4 sysroot, an Orbis CMake probe (`ps4_input.cpp` selected, `-DDG_INPUT_PS4_SCE_PAD=1`,
`ScePad` linked) and a link-only ELF smoke test were verified on this host with clang/LLD
20.1.8 (details in `reports/tasks/s04.md`). Root CMake integration (`i01`) and the PS4
runtime entry (`s12`, `Ps4RuntimePorts`) now compile and link the input library into the PS4
ELF; on-console hardware checks remain pending (no console attached).

## 1. Design boundary

The shared input library never includes PS4 SDK headers. A PS4 backend does only two
things:

1. Calls the OpenOrbis/ps4-kit pad API (`scePad*`) once per frame and copies the raw
   fields into `dg::input::Ps4PadSample`.
2. Calls `dg::input::ps4_pad_sample_to_gamepad(sample)` to obtain a neutral
   `GamepadState`, places it in a `RawInputFrame`, and passes it to `InputManager`.

```text
scePadReadState / scePadRead  ──►  Ps4PadSample (raw bytes + ScePad button bitmask)
                                        │  ps4_pad_sample_to_gamepad()   [host-tested]
                                        ▼
                                  GamepadState (neutral, +y up, [-1,1] sticks)
                                        │  RawInputFrame { .gamepad = ... }
                                        ▼
                                  GamepadMapper (VDF bindings + deadzone)
                                        ▼
                                  InputManager → FrameState (logical actions)
```

Everything from `Ps4PadSample` onward (button translation, VDF binding table, deadzone,
edges, auto-repeat, action sets) is host-testable and covered by unit tests. The only
PS4-specific pieces are the SDK calls and the field copy.

## 2. Raw PS4 sample contract

```cpp
struct Ps4PadSample {
  std::uint32_t buttons = 0;   // OrbisPadData.buttons bitmask
  std::uint8_t left_x  = 128;  // sticks: 0..255 (0 = left/up, 128 = centre, 255 = right/down)
  std::uint8_t left_y  = 128;
  std::uint8_t right_x = 128;
  std::uint8_t right_y = 128;
  std::uint8_t l2 = 0;         // analog triggers: 0..255
  std::uint8_t r2 = 0;
  bool connected = false;      // false → converter returns an idle, disconnected pad
};
```

Conversion performed by `ps4_pad_sample_to_gamepad()`:

- Sticks: `x = clamp((raw − 128) / 127, −1, 1)`, `y = clamp((128 − raw) / 127, −1, 1)`
  (raw Y grows downward, neutral `Stick` +y is up). 128 → 0; 0 → −1 / +1 (up); 255 → +1 /
  −1 (down).
- Triggers: `raw / 255.0f` → [0, 1]. Triggers are not bound by the shipped VDFs; they are
  carried in `GamepadState` for future gameplay consumers.
- `connected = false` returns a default `GamepadState` (all zeros, `connected == false`),
  which `GamepadMapper` treats as idle.

### Button bitmask (`Ps4PadLayout`)

Defaults follow OpenOrbis v0.5.4 (`b458dfd9d2f5c40aa249b127c9b9b4488afdc686`)
`include/orbis/_types/pad.h:17-35` (git-tag header SHA-256
`4b71d30c7f070bd8574c0b9b5d00a876fa7767501aa033fbb67402fa871151fc`; release-tarball sysroot
header SHA-256 `4e48eeba93631f57bc44e77632915b3c03016df2d19e5355fe693ca995be7839`, same mask
values), as verified by c07.
`tests/input/test_ps4_input.cpp` asserts every `Ps4PadLayout` mask against the
`ORBIS_PAD_BUTTON_*` constants. The layout remains overrideable through
`Ps4BackendConfig::layout` / `Ps4InputBackend::set_layout()`.

| PS4 button (public OpenOrbis name) | Default mask | Neutral `PadButton` | VDF source | Logical action (both sets) |
| --- | --- | --- | --- | --- |
| CROSS | `0x00004000` | `ButtonA` | `button_a` | `Confirm` (Interact / Search_Interact) |
| CIRCLE | `0x00002000` | `ButtonB` | `button_b` | `Cancel` (Back / Search_Back) |
| SQUARE | `0x00008000` | `ButtonX` | — (unbound) | — |
| TRIANGLE | `0x00001000` | `ButtonY` | — (unbound) | — |
| UP | `0x00000010` | `DpadNorth` | `dpad_north` | `Up` |
| RIGHT | `0x00000020` | `DpadEast` | `dpad_east` | `Right` |
| DOWN | `0x00000040` | `DpadSouth` | `dpad_south` | `Down` |
| LEFT | `0x00000080` | `DpadWest` | `dpad_west` | `Left` |
| L1 | `0x00000400` | `LeftBumper` | `left_bumper` | `TabLeft` |
| R1 | `0x00000800` | `RightBumper` | `right_bumper` | `TabRight` |
| OPTIONS | `0x00000008` | `ButtonEscape` | `button_escape` | `Menu` |
| L3 | `0x00000002` | `LeftStickClick` | — (unbound) | — |
| R3 | `0x00000004` | `RightStickClick` | — (unbound) | — |
| L2 (digital bit) | `0x00000100` | — (analog via `l2` only) | — (unbound) | — |
| R2 (digital bit) | `0x00000200` | — (analog via `r2` only) | — (unbound) | — |
| TOUCH_PAD | `0x00100000` | — (not represented) | — (unbound) | — |

Notes:

- Physical mapping (`CROSS → button_a`, `CIRCLE → button_b`, `OPTIONS → button_escape`,
  D-pad, L1/R1 to bumpers) follows the shipped `ps4_controller.vdf` preset, which binds
  `button_a` to Interact/Confirm, `button_b` to Back/Cancel, `dpad_*` to directions,
  `left_bumper`/`right_bumper` to tabs, `button_escape` to Menu, and both sticks.
- In `GameControls`, the left stick is a **digital D-pad source** (VDF stick-in-dpad
  mode): after deadzone rescaling, any axis ≥ 0.5 triggers the matching direction. In
  `SearchControls`, the left stick is analog **Move** (`MoveStick`) and the right stick is
  **Camera** (`CameraStick`). The same stick therefore changes meaning with
  `InputManager::set_action_set()`.
- `l2`/`r2` raw bytes are copied to `GamepadState::left_trigger/right_trigger`; the
  converter does not apply `InputConfig::trigger_deadzone` (it is a helper for consumers
  that read triggers). `GamepadMapper` does not bind triggers because the shipped VDFs
  leave them unbound.

## 3. Implemented backend (`s04`)

| File | Role |
| --- | --- |
| `src/input/ps4_input_core.hpp/.cpp` | Host-testable `Ps4PadSource` interface, `Ps4BackendConfig`/`Ps4BackendStats`, `Ps4InputBackend` (open/read/close, failure backoff, reconnect, idle frames), and `Ps4InputSession` (backend + d07 `InputManager` + SearchControls switch helpers). Includes no SDK header. |
| `src/input/ps4_input_sce.hpp` | Declares `make_sce_pad_source()` (PS4 OpenOrbis implementation). |
| `src/input/ps4_input.cpp` | PS4-only `ScePadSource` using `<orbis/Pad.h>`; selected only for PS4 targets by `src/input/CMakeLists.txt` (links `-lScePad`, defines `DG_INPUT_PS4_SCE_PAD=1`). |
| `tests/input/fake_orbis/orbis/Pad.h` | Host stub mirroring OpenOrbis v0.5.4 declarations/structs used by `ps4_input.cpp`. |
| `tests/input/fake_sce_pad.hpp/.cpp` | Host fake of the six `scePad*` C entry points with call recording and scriptable return codes/pad state. |
| `tests/input/test_ps4_input.cpp` | 17 host tests covering constants, field copy, lifecycle/retry/reconnect, every mapped button in both action sets, unbound controls, sticks/deadzones, action-set switching and disconnect release. |

`ps4_input.cpp` field copy (exact OpenOrbis v0.5.4 names):

```cpp
#include <orbis/Pad.h>

OrbisPadData state{};
const std::int32_t rc = (api == Ps4PadReadApi::Read)
    ? scePadRead(handle, &state, 1)        // documented fallback, count = 1
    : scePadReadState(handle, &state);     // default
if (rc != 0) return rc;
out.buttons   = state.buttons;             // uint32_t
out.left_x    = state.leftStick.x;         // stick { uint8_t x, y; }
out.left_y    = state.leftStick.y;
out.right_x   = state.rightStick.x;
out.right_y   = state.rightStick.y;
out.l2        = state.analogButtons.l2;    // NOT state.l2
out.r2        = state.analogButtons.r2;    // NOT state.r2
out.connected = state.connected != 0;
```

Intentionally not sampled: `state.orientation`, `acceleration`,
`angularVelocity`, `touch`, `timestamp` — c07 confirmed no shipped VDF binds motion or
touch; the three `StickPadGyro` actions are driven by sticks only. Vibration and light-bar
calls are not used (never enabled; no VDF binding). Only one standard DualShock 4
(`controller_ps4`, title `DUALSHOCK 4`, `ORBIS_PAD_PORT_TYPE_STANDARD == 0`, index 0) is
opened; the caller supplies `user_id` (from `sceUserServiceGetInitialUser` or the
foreground-user flow when c03/c09 provides it).

Lifecycle (`Ps4InputBackend`):

- `start()` calls `source.init()` once, then `open(user_id, port_type, index)` and
  optionally `get_controller_info()` (diagnostic only; never overrides `InputConfig`
  deadzones). `start()` while started is a no-op returning whether a handle is open.
- `poll()` always clears `out` to an idle `RawInputFrame` first and returns `true` only on
  a fresh connected sample converted through `ps4_pad_sample_to_gamepad(sample, layout)`.
- `read()` error or `connected == 0`: close the handle, schedule a retry after
  `retry_interval_frames` polled frames (default 60 ≈ 1 s at 60 FPS), return `false` with
  an idle frame. Retry reuses the successful `scePadInit` and calls `scePadOpen` again.
- `init`/`open` failure: stay started, feed idle frames, retry after the same backoff.
- `stop()` closes an open handle (counting close failures) and stops polling; idempotent.
- `set_read_api(Ps4PadReadApi::Read)` switches from `scePadReadState` to
  `scePadRead(handle, &state, 1)` at runtime if hardware shows `ReadState` not filling
  analog fields (see the Pad.md drift below).

Frame loop usage (`Ps4InputSession`):

```cpp
#include "input/ps4_input_sce.hpp"

auto source = dg::input::make_sce_pad_source();   // keep alive; owned by caller
dg::input::Ps4BackendConfig backend_config;
backend_config.user_id = userId;                  // resolved by caller (c03/c09)
dg::input::Ps4InputSession input(*source, backend_config);  // default GameControls
input.start();
while (frame_loop_running()) {
  input.poll();                                   // always updates InputManager;
                                                  // idle frame on disconnect/failure
  if (input.action_just_pressed(dg::input::LogicalAction::Confirm)) { /* accept */ }
  if (input.action_held(dg::input::LogicalAction::CameraStick)) {
    const auto& cam = input.state().action(dg::input::LogicalAction::CameraStick);
    // cam.x, cam.y already deadzoned and rescaled
  }
  input.set_search_controls(in_search_mode);      // GameControls <-> SearchControls;
                                                  // switch frame suppresses edges
}
input.stop();                                      // calls scePadClose
```

Host test loop uses the same code path with `fake_sce_pad.cpp` satisfying the C symbols;
nothing in `ps4_input_core.*` depends on the SDK.

### OpenOrbis v0.5.4 API evidence

OpenOrbis tag `v0.5.4`, commit `b458dfd9d2f5c40aa249b127c9b9b4488afdc686`:

| Symbol | Prototype / field | Citation |
| --- | --- | --- |
| `scePadInit` | `int32_t scePadInit(void);` | `include/orbis/Pad.h:22` |
| `scePadOpen` | `int32_t scePadOpen(int32_t userID, int32_t type, int32_t index, void *param);` | `Pad.h:23`; `ORBIS_PAD_PORT_TYPE_STANDARD == 0` in `_types/pad.h:5` |
| `scePadClose` | `int32_t scePadClose(int32_t handle);` | `Pad.h:25` |
| `scePadRead` | `int32_t scePadRead(int32_t handle, OrbisPadData *data, int32_t count);` | `Pad.h:26` |
| `scePadReadState` | `int32_t scePadReadState(int32_t handle, OrbisPadData *data);` | `Pad.h:27` |
| `scePadGetControllerInformation` | `int32_t scePadGetControllerInformation(int32_t handle, OrbisPadInformation *info);` | `Pad.h:30`; `_types/pad.h:121-132` |
| `OrbisPadData` | `buttons`, `leftStick`, `rightStick`, `analogButtons{l2,r2}`, `orientation` (tarball: `quat`), `acceleration` (tarball: `acell`), `angularVelocity` (tarball: `vel`), `touch`, `connected` | `_types/pad.h:83-98` |
| Link library | `LIBS := ... -lScePad ...` | `samples/input/Makefile:8` |

File hashes verified for this task (git-tag headers vs release-tarball sysroot headers):

- `include/orbis/Pad.h` — 3,920 bytes, git-tag SHA-256
  `aba1a03c45155d6a4a926ee78f3cc8261a270e4254b6d0e4ba81b552e9448c0c`; tarball sysroot
  SHA-256 `b2964a4f42d25fbf77a44ab13a1bb30410847f8491354ce25809d412576f6400`.
- `include/orbis/_types/pad.h` — 2,891 bytes, git-tag SHA-256
  `4b71d30c7f070bd8574c0b9b5d00a876fa7767501aa033fbb67402fa871151fc`; tarball sysroot
  SHA-256 `4e48eeba93631f57bc44e77632915b3c03016df2d19e5355fe693ca995be7839`.
- `lib/libScePad.so` — 22,000 bytes, SHA-256
  `7c486a20c8213011eea734173d94c71d3119047fad5e68c2144df3ae8fdd479e`.
- The only header drift between git tag and tarball is the three motion field names
  (none are sampled; `ps4_input.cpp` compiled cleanly against both header sets).

NIDs (`tools/input/verify_ps4_pad_nids.py`, unit-tested by
`tools/input/test_ps4_pad_nids.py`) computed with the standard PS4 SHA-1/salted-base64
algorithm and cross-checked against shadPS4 commit
`303e15884a4b01fe61f31b4b56898383d97267ca`
(`src/core/libraries/pad/pad.cpp`, 29,442 bytes, SHA-256
`2d7ca49f2f13a98db8613f21a6aa51e5286708d142845245bba4853f3c112e2a`; 89/89 `scePad*`
`RegisterLib` exports matched) and fpPS4 commit
`accf9ec255e6d102aef5c1a9cf04a8059cb769b9`
(`src/ps4_libscepad.pas`, 11,082 bytes, SHA-256
`f65b210b4a9f4a6a6279af10e4c27647f10050576f96bbf4bc5705e5ebd775e6`; 11/11
required+optional u64 NIDs matched):

| Function | NID | u64 (little-endian) | Used |
| --- | --- | --- | --- |
| `scePadInit` | `hv1luiJrqQM` | `0x86fd65ba226ba903` | yes |
| `scePadOpen` | `xk0AcarP3V4` | `0xc64d0071aacfdd5e` | yes |
| `scePadReadState` | `YndgXqQVV7c` | `0x6277605ea41557b7` | yes (default) |
| `scePadRead` | `q1cHNfGycLI` | `0xab570735f1b270b2` | yes (fallback) |
| `scePadClose` | `6ncge5+l5Qs` | `0xea77207b9fa5e50b` | yes |
| `scePadGetControllerInformation` | `gjP9-KQzoUk` | `0x8233fdfca433a149` | yes (optional diagnostic) |
| `scePadOpenExt` | `WFIiSfXGUq8` | `0x58522249f5c652af` | no (verified optional) |
| `scePadGetHandle` | `u1GRHp+oWoY` | `0xbb51911e9fa85a86` | no (verified optional) |
| `scePadSetVibration` | `yFVnOdGxvZY` | `0xc8556739d1b1bd96` | no (verified optional) |
| `scePadSetLightBar` | `RR4novUEENY` | `0x451e27a2f50410d6` | no (verified optional) |
| `scePadResetLightBar` | `DscD1i9HX1w` | `0x0ec703d62f475f5c` | no (verified optional) |

Doc drift note (c07): `Pad.md:108` claims `scePadReadState` "only reads the button state,
not any of the analogue data", while OpenOrbis' `ootk_InputManager.cpp` sample reads sticks
and `analogButtons` from the struct filled by `scePadReadState`. The backend therefore
defaults to `scePadReadState` with a one-call/field runtime switch to
`scePadRead(handle, &state, 1)`; which one is required on hardware is still unverified.

Verified PS4-target build checks (host cross-compile, see `reports/tasks/s04.md`):

- All 9 `src/input/*.cpp` (including `ps4_input.cpp` with the real OpenOrbis v0.5.4 sysroot
  headers) compiled with clang 20.1.8 for `x86_64-pc-freebsd12-elf`, `-std=c++17
  -D_GNU_SOURCE -fPIC -funwind-tables -Wall -Wextra -Wpedantic -Werror`, rc=0.
- Orbis CMake probe produced `libdg_input.a` with `ps4_input.cpp` selected,
  `DG_INPUT_PS4_SCE_PAD=1`, and `ScePad` linked.
- Link-only ELF smoke test (outside repo) linked against `libScePad.so` with the six
  `scePad*` `R_X86_64_JUMP_SLOT` imports present; it was not executed on a PS4.
- `-D_GNU_SOURCE` is required with the v0.5.4 libc++ headers under strict `-std=c++17`;
  root toolchain/build wiring must provide it (see `reports/tasks/s04.md` issue 1).

PS4 integration status and pending hardware checks:

- Root CMake integration (`i01`) and the `s12` PS4 runtime entry (`Ps4RuntimePorts`)
  now compile and link `src/input` into `drunken_goddess.elf`. On-console execution
  and the PS4 CI workflow run remain pending.
- Confirm `OrbisPadData` ABI/layout and `state.connected` semantics on firmware.
- Verify whether `scePadReadState` fills analog sticks/triggers; if not, set
  `Ps4BackendConfig::read_api = Ps4PadReadApi::Read` (or `set_read_api`).
- Verify physical mapping with a DS4 on console (`Cross`→Confirm, `Circle`→Cancel,
  D-pad, L1/R1 tabs, OPTIONS→Menu, left stick D-pad in `GameControls` / `Move` in
  `SearchControls`, right stick `Camera` in both) and measure raw drift/range for tuning
  `InputConfig` deadzones (0.20/0.95), stick-as-D-pad threshold (0.50) and repeat frames
  (12/4).
- Verify on console the r26 user-id flow (`Ps4UserResolver` -> `scePadOpen`), Pad system
  module load before `scePadInit`, and the `sceUserService` double-init case with the
  AudioOut backend (see `docs/input_runtime_hook.md`).

## 4. Integration checklist

- Initialize `InputManager` once with `InputConfig` (deadzone/threshold/repeat) and, if
  needed, a `KeyboardConfig`. The active action set defaults to `GameControls`; call
  `set_action_set(ActionSetId::SearchControls)` when entering exploration/search mode and
  switch back on leaving it. Edges are suppressed on the switch frame by design.
- Poll once per simulation frame with a fixed timestep. The library is frame-counted, not
  time-based, so input playback is deterministic for tests/replays (see
  `ScriptedInputBackend`).
- Deadzone and stick-as-D-pad threshold live in `GamepadMapper`; do **not** re-apply them
  to the raw PS4 sample. `Ps4PadSample` holds raw bytes; the conversion only normalizes.
- Multiple pads, rumble, light bar, touchpad gestures, gyro and the PS button are outside
  `GamepadState` today. Only the first standard pad (slot 0) is modeled; adding more
  requires extending `RawInputFrame`/`InputManager`, not the PS4 adapter contract.
- `ps4_input.cpp` (which includes `<orbis/Pad.h>`) is compiled on host tests only against
  `tests/input/fake_orbis/orbis/Pad.h` + `tests/input/fake_sce_pad.cpp`; it is excluded
  from `dg_input` on host builds and selected only on PS4 targets.

## 5. Verification status

| Item | Status | Evidence |
| --- | --- | --- |
| `Ps4PadSample` → `GamepadState` conversion | Confirmed by host tests | `tests/input/test_ps4_hook.cpp` (5 tests) |
| Default button masks | Confirmed vs OpenOrbis v0.5.4 header | `_types/pad.h:17-35` hash above; asserted in `tests/input/test_ps4_input.cpp` |
| `scePad*` source (`ps4_input.cpp`) | Implemented; host-tested against fake `<orbis/Pad.h>` + fake `libScePad`; **PS4-target compile against OpenOrbis v0.5.4 sysroot confirmed**; on-console run pending | `tests/input/test_ps4_input.cpp` (`Ps4Backend.*`, 10 tests), `src/input/CMakeLists.txt` guard, Orbis probe + ELF smoke (`reports/tasks/s04.md`) |
| `Ps4InputBackend` lifecycle/retry/reconnect | Confirmed by host tests | `Ps4Backend.*` tests with scripted fake return codes |
| DS4 → VDF/logical mapping in both action sets | Confirmed by host tests vs c07 map (hash `bf5fc7b2…`) | `Ps4Mapping.*` tests (9 buttons × 2 sets, unbound set, sticks, deadzones) |
| Action-set switching / disconnect release | Confirmed by host tests | `Ps4Session.*` tests |
| NIDs for `libScePad` | Confirmed vs shadPS4 (89/89) + fpPS4 (11/11) | `tools/input/verify_ps4_pad_nids.py`, `test_ps4_pad_nids.py` |
| VDF preset bindings for DualShock 4 | Confirmed from original `ps4_controller.vdf` | `data/input/steaminput_manifest.json`, c07 JSON, 25 canonical bindings |
| Full PS4 runtime link + on-console hardware behavior | **Partly confirmed / hardware PENDING** | compile, Orbis CMake probe and link-only ELF smoke done with host clang/LLD 20.1.8; `i01` root wiring + `s12` PS4 entry link the input backend into `drunken_goddess.elf`; no console attached (physical mapping/deadzone checks PENDING) |
