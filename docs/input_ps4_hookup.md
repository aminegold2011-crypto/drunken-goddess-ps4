# PS4 DualShock 4 hookup for `src/input/`

Status: boundary + conversion code **implemented and host-tested** (`src/input/ps4_pad_hook.*`,
`tests/input/test_ps4_hook.cpp`). The PS4-side sampler that calls `scePad*` is a
**documented adapter sketch only** — it has not been compiled against a PS4 toolchain in
this task. Toolchain/API verification belongs to `c01`/`c03`/`c07`.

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
  std::uint32_t buttons = 0;   // ScePadData.buttons bitmask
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

Defaults follow the public OpenOrbis `pad.h` `ScePadButtonDataOffset` values. **These
constants were not checked against the CI-pinned SDK header in this task**; the layout is
a single overrideable struct (`ps4_default_layout()` / custom `Ps4PadLayout`) so a
mismatch from `c01`/`c03`/`c07` is a one-line fix.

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

## 3. Adapter sketch (to compile once the PS4 toolchain is pinned)

```cpp
// platform/ps4/ps4_input_backend.cpp — PS4-only translation unit.
// NOT compiled in the host build; API names/signatures below must be checked
// against the OpenOrbis / ps4-kit headers pinned by the PS4 toolchain tasks.
#include <pad.h>                 // OpenOrbis / ps4-kit (c03/c07)
#include "input/input.hpp"

class Ps4InputBackend final : public dg::input::InputBackend {
 public:
  bool init() {
    if (scePadInit() != 0) return false;
    handle_ = scePadOpen(0 /* userId */, SCE_PAD_PORT_TYPE_STANDARD, 0, nullptr);
    return handle_ >= 0;
  }

  bool poll(dg::input::RawInputFrame& out) override {
    out = dg::input::RawInputFrame{};
    if (handle_ < 0) return false;
    ScePadData data{};
    if (scePadReadState(handle_, &data) != 0) return false;

    dg::input::Ps4PadSample sample;
    sample.buttons   = data.buttons;
    sample.left_x    = data.leftStick.x;
    sample.left_y    = data.leftStick.y;
    sample.right_x   = data.rightStick.x;
    sample.right_y   = data.rightStick.y;
    sample.l2        = data.l2;
    sample.r2        = data.r2;
    sample.connected = data.connected != 0;
    out.gamepad = dg::input::ps4_pad_sample_to_gamepad(sample);
    return true;
  }

  void shutdown() {
    if (handle_ >= 0) {
      scePadClose(handle_);
      handle_ = -1;
    }
  }

 private:
  int handle_ = -1;  // ScePadHandle in the real SDK; type to be confirmed with c03/c07
};
```

Frame loop usage (engine side):

```cpp
Ps4InputBackend pad_backend;
pad_backend.init();

dg::input::InputManager input;              // default GameControls set
dg::input::RawInputFrame raw;
while (frame_loop_running()) {
  raw = dg::input::RawInputFrame{};         // keyboard filled by host layer if any
  if (pad_backend.poll(raw)) {
    input.update(raw);                      // deterministic per-frame state
  } else {
    input.update(dg::input::RawInputFrame{}); // disconnected/exhausted → idle frame
  }

  if (input.action_just_pressed(dg::input::LogicalAction::Confirm)) { /* accept */ }
  if (input.action_held(dg::input::LogicalAction::CameraStick)) {
    const auto& cam = input.state().action(dg::input::LogicalAction::CameraStick);
    // cam.x, cam.y already deadzoned and rescaled; apply camera sensitivity/DT here
  }
}
pad_backend.shutdown();
```

Sketch caveats to verify on real PS4 toolchain/CI (`c01`/`c03`/`c07`):

- `scePadInit`, `scePadOpen`, `scePadReadState`, `scePadClose` signatures, the port-type
  enum name, `ScePadData` member names/types and `ScePadHandle` type. If only
  `scePadRead` (batched) is available in the pinned revision, read one record and copy the
  same fields.
- `data.connected` may be a flag/bitfield rather than a bool; the copy `!= 0` handles both.
- OpenOrbis `ScePadData.buttons` is a 32-bit field; confirm width.
- If `scePadInit()` returns a non-zero error code or `scePadOpen` fails, keep polling idle
  frames rather than skipping `InputManager::update()`, so releases/edge detection stay
  correct.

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
- Keep `platform/ps4/` translation units out of the host test build (they need SDK
  headers); the host build compiles only `src/input/*.cpp`, which has no SDK dependency.

## 5. Verification status

| Item | Status | Evidence |
| --- | --- | --- |
| `Ps4PadSample` → `GamepadState` conversion | Confirmed by host tests | `tests/input/test_ps4_hook.cpp` (5 tests) run in `out/input-tests` |
| Default button masks | Public OpenOrbis layout, **not** checked against CI SDK header | isolated in `Ps4PadLayout` for `c01`/`c03`/`c07` to confirm or override |
| `scePad*` adapter sketch | Uncompiled | needs PS4 toolchain + sysroot |
| VDF preset bindings for DualShock 4 | Confirmed from original `ps4_controller.vdf` | `data/input/steaminput_manifest.json`, 25 canonical bindings |
| Stick/trigger semantics | Confirmed host behaviour + chosen conventions | `docs/input_architecture.md`, `test_gamepad.cpp`, `test_ps4_hook.cpp` |
