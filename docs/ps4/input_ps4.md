# PS4 DualShock 4 mapping and input implementation plan (task c07)

This document derives the **direct** DualShock 4 (DS4) input mapping for the clean-room PS4
port from the original Windows release's shipped Steam Input VDFs, defines the host-testable
input-processing policy that aligns with the merged `d07` input library, and lays out the
PS4 adapter plan against the pinned OpenOrbis `v0.5.4` pad API. The companion machine-readable
artifact is `analysis/input/ps4_mapping.json`, generated and validated by
`tools/input/ps4_mapping.py` (which reuses the deterministic VDF parser from
`tools/input/extract_steaminput_manifest.py`).

Target: clean-room PS4 port of **Drunken Goddess Reflux** (original Windows UE 5.5.x build,
`PUKEY_GODDESS_SHOT_TRICK`). Nothing here is derived from the iOS port; everything is either
read from the original PC release in the local cache, read from public OpenOrbis `v0.5.4`
sources, or labelled as a clean-room design default.

## Evidence labels

| Label | Meaning |
|---|---|
| `[VDF]` | Read directly from the shipped original Steam Input VDFs in `Config/SteamInput/` (hashes in section 2). These are the authoritative source for the PS4 mapping. |
| `[OPENORBIS]` | Read directly from public OpenOrbis `v0.5.4` tag sources (`b458dfd9...`, cross-checked at master `0a1aaf9d...`); line numbers and SHA-256 hashes are recorded in the JSON. |
| `[CONTAINER]` | Raw byte/name-table scan of the original `.exe`/`.utoc`/`.ucas`/`.pak` (corroborating evidence only; not a cooked-asset decode). |
| `[REPO]` | Read directly from the merged clean-room repository sources (`src/input/*`, `docs/*`, `data/input/steaminput_manifest.json`). |
| `[CLEAN-ROOM]` | Design/policy default chosen for this port and aligned with `d07`; **not** extracted from the original game. |
| `[HARDWARE]` | Confirmed only on a real PS4 console; none of the PS4 runtime items below were executed on hardware in this task. |

`[VERIFIED-LOCAL]` claims in section 2 are VDF/container facts; `[VERIFIED-PUBLIC]` claims are
OpenOrbis facts. Anything marked `[CLEAN-ROOM]` or `[HARDWARE]` must not be presented as
original-game data.

## 1. Deliverables and status

| Artifact | Purpose |
|---|---|
| `analysis/input/ps4_mapping.json` | Complete machine-readable mapping: sources + hashes, both action sets, all 21 actions, all 25 canonical bindings, 11 mapped physical controls, 9 unbound controls + 1 unavailable system button, processing/deadzone/repeat policy, action-set switching, keyboard/mouse menu translation, container evidence, OpenOrbis API plan and verification checklist. |
| `tools/input/ps4_mapping.py` | Deterministic stdlib-only generator/validator. Supports `--check` (byte-exact committed JSON verification), `--summary`, `--cache`, `--steaminput-dir`, `--out`. Fails loudly if any shipped VDF no longer matches expectations. |
| `tools/input/test_ps4_mapping.py` | 18 Python unit tests: committed-JSON self-validation and policy checks without the cache, plus real-cache build/equivalence/cross-check against `d07` and negative tests (missing action, wrong activator, stale `--check`). |
| `docs/ps4/input_ps4.md` | This document. |

Status: mapping, generated JSON, validator and tests are complete and verified on this Windows
host. Task p27 has since wired and compiled the real OpenOrbis `scePad` adapter
(`src/input/ps4_input.cpp`, `ps4_runtime_input_sce.cpp`) into the PS4 cross-build
(`drunken_goddess` ELF imports `scePadInit/Open/Read/ReadState/GetControllerInformation/Close`),
added the console `--replay` path (`ReplayRuntimeInput`, `src/ps4_app/replay_runtime_input.*`) and
the `Window` VideoOut/UserService backend; see
[`p27_input_save_persistence.md`](p27_input_save_persistence.md). Physical DS4
mapping/deadzone/replay behavior on PS4 hardware is still console-PENDING (`P27-CON-01`/`02`),
and the mapping remains derived from the shipped Steam Input VDFs until native-exe recovery
(p11/p46) lands.

## 2. Authoritative sources `[VDF]`

All ten files live in the original cache under
`PUKEY_GODDESS_SHOT_TRICK/Config/SteamInput/` (never committed):

| File | Bytes | SHA-256 |
|---|---:|---|
| `game_actions_4150720.vdf` (manifest) | 2961 | `008b6a2eb3fdcb00e7524b8034a604c5dd355b1ea40fbb19983433328a1e55b4` |
| `ps4_controller.vdf` (canonical DS4) | 7989 | `5cf4468388333de4d2f38412456e804faac6e7d9b9a11ccc03b4cfaf6cf7af17` |
| `xbox_controller.vdf` | 7979 | `300d3e2375c5bf2a514ce8e205debabe51ea940f0087ed919ea5442089c8e903` |
| `ps5_controller.vdf` | 7985 | `e69dda08803e511d490b07d57373fd92d2f36caa6da8e171e86cb987446f6711` |
| `ps5_edge_controller.vdf` | 8000 | `6575f7d33cb984a7e5fefa5afe090685220b4621380f7e31dbc9d4e163e6355b` |
| `switch_pro_controller.vdf` | 8012 | `829adce8dd4bd35f84afc307d970c2cea9521a92fe580f7d334d66f1db8c3e81` |
| `switch2_pro_controller.vdf` | 8017 | `a1e926d1ff6a9a1b1c1058895ea72c3d2f5000291bfb3b2b79ebec36a47713e3` |
| `switch_joycon_pair_controller.vdf` | 8006 | `e698341749b116d2ab0421590963506229e014f12e49e3d557e4ef0be060217d` |
| `steam_controller_2026.vdf` | 8580 | `4cae2d80b8d6f1aff0ab6f452eccdefae2b3fb53094e4b6f208495b39eeb1202` |
| `steam_deck_controller.vdf` | 8555 | `0dac56d379e543b2d9acd1bd781d0f9c8d0abbbef01b2ba68f7ef65fc3140055` |

Manifest facts `[VDF]`:

- Two action sets: `GameControls` (title key `#Set_Game`, English "Game") with **10** actions,
  and `SearchControls` (title key `#Set_Search`, English "Exploration") with **11** actions.
- **21 actions total**: 18 `Button` + 3 `StickPadGyro` (`Camera`, `Search_Camera`, `Move`, all
  mode `joystick_move`). Localization languages: English, Japanese.
- The manifest maps `controller_ps4` (slot 0) to `ps4_controller.vdf`. It also maps the other
  eight controllers. No other action set (no `MenuControls`) exists in the shipped manifest.

Controller VDF equivalence `[VDF]`: all **9** controller VDFs contain the same **25** canonical
game-action bindings (`logical_match_to_ps4: true` for each), the same two presets, and
version/revision `3`/`3`. Only `steam_controller_2026.vdf` and `steam_deck_controller.vdf` add a
non-game binding, in both presets: `right_trackpad` / `click` -> `mouse_button LEFT`. This is
corroborating evidence that the 25 canonical bindings are the intended cross-controller action
set, not a DS4-only quirk.

`ps4_controller.vdf` shape `[VDF]`:

- 10 groups total, split across 2 presets; group modes used: `four_buttons`, `dpad`,
  `joystick_move`, `switches` only.
- All **22** digital bindings use activator `Full_Press` only. The remaining 3 canonical
  bindings are the analog `joystick_move` links (`right_joystick -> Camera`, `joystick -> Move`,
  `right_joystick -> Search_Camera`). `22 + 3 = 25`. There are no `Hold`, `Chord`, `Toggle` or
  `Double_Press` activators, and no touchpad, gyro, accelerometer or trigger groups.
- Group map (each group is referenced by exactly one preset):

| Preset | Group | VDF source | Mode | Inputs / game actions | Settings |
|---|---:|---|---|---|---|
| `GameControls` (preset 0) | 0 | `button_diamond` | `four_buttons` | `button_a -> Interact`, `button_b -> Back` | — |
| | 1 | `joystick` | `dpad` | `dpad_north -> Up`, `dpad_south -> Down`, `dpad_east -> Right`, `dpad_west -> Left` | `requires_click=0` |
| | 2 | `right_joystick` | `joystick_move` | `gameactions GameControls -> Camera` | — |
| | 3 | `dpad` | `dpad` | `dpad_north -> Up`, `dpad_south -> Down`, `dpad_east -> Right`, `dpad_west -> Left` | `requires_click=0` |
| | 4 | `switch` | `switches` | `button_escape -> Menu`, `left_bumper -> TabLeft`, `right_bumper -> TabRight` | — |
| `SearchControls` (preset 1) | 5 | `button_diamond` | `four_buttons` | `button_a -> Search_Interact`, `button_b -> Search_Back` | — |
| | 6 | `joystick` | `joystick_move` | `gameactions SearchControls -> Move` | — |
| | 7 | `right_joystick` | `joystick_move` | `gameactions SearchControls -> Search_Camera` | — |
| | 8 | `dpad` | `dpad` | `dpad_north -> Search_Up`, `dpad_south -> Search_Down`, `dpad_east -> Search_Right`, `dpad_west -> Search_Left` | `requires_click=0` |
| | 9 | `switch` | `switches` | `button_escape -> Search_Menu`, `left_bumper -> Search_TabLeft`, `right_bumper -> Search_TabRight` | — |

Note: `requires_click=0` on the left-stick D-pad group (group 1) and the D-pad group (3/8)
means no stick click (L3) is required.

## 3. DualShock 4 physical mapping and OpenOrbis bitmasks

### 3.1 Mapped controls (11 VDF sources)

VDF source names are `[VDF]`. Button bitmasks, enum names and field reads are `[OPENORBIS]`
(`include/orbis/Pad.h`, `include/orbis/_types/pad.h` at tag `v0.5.4`, commit
`b458dfd9d2f5c40aa249b127c9b9b4488afdc686`). The `d07` hook `Ps4PadLayout` / `Ps4PadSample`
mapping matches these headers exactly `[REPO]` (`src/input/ps4_pad_hook.hpp/.cpp`,
`tests/input/test_ps4_hook.cpp`).

| VDF source | DS4 physical control | OpenOrbis read | Mask / bit | `d07` neutral mapping | Used by |
|---|---|---|---|---|---|
| `button_a` | Cross (south/bottom face) | `state.buttons & ORBIS_PAD_BUTTON_CROSS` | `0x00004000` bit 14 | `Ps4PadLayout::cross -> PadButton::ButtonA` | Interact, Search_Interact |
| `button_b` | Circle (east/right face) | `state.buttons & ORBIS_PAD_BUTTON_CIRCLE` | `0x00002000` bit 13 | `Ps4PadLayout::circle -> PadButton::ButtonB` | Back, Search_Back |
| `dpad_north` | D-pad Up | `state.buttons & ORBIS_PAD_BUTTON_UP` | `0x00000010` bit 4 | `dpad_up -> DpadNorth` | Up, Search_Up |
| `dpad_south` | D-pad Down | `state.buttons & ORBIS_PAD_BUTTON_DOWN` | `0x00000040` bit 6 | `dpad_down -> DpadSouth` | Down, Search_Down |
| `dpad_east` | D-pad Right | `state.buttons & ORBIS_PAD_BUTTON_RIGHT` | `0x00000020` bit 5 | `dpad_right -> DpadEast` | Right, Search_Right |
| `dpad_west` | D-pad Left | `state.buttons & ORBIS_PAD_BUTTON_LEFT` | `0x00000080` bit 7 | `dpad_left -> DpadWest` | Left, Search_Left |
| `left_bumper` | L1 | `state.buttons & ORBIS_PAD_BUTTON_L1` | `0x00000400` bit 10 | `l1 -> LeftBumper` | TabLeft, Search_TabLeft |
| `right_bumper` | R1 | `state.buttons & ORBIS_PAD_BUTTON_R1` | `0x00000800` bit 11 | `r1 -> RightBumper` | TabRight, Search_TabRight |
| `button_escape` | OPTIONS (Start/Menu) | `state.buttons & ORBIS_PAD_BUTTON_OPTIONS` | `0x00000008` bit 3 | `options -> ButtonEscape` | Menu, Search_Menu |
| `left_stick` | Left stick (analog; L3 click separate) | `state.leftStick.x`, `state.leftStick.y` (uint8 0..255) | — | `Ps4PadSample.left_x/left_y -> GamepadState.left_stick` | Up/Down/Left/Right (digital D-pad in GameControls), Move (analog in SearchControls) |
| `right_stick` | Right stick (analog; R3 click separate) | `state.rightStick.x`, `state.rightStick.y` (uint8 0..255) | — | `Ps4PadSample.right_x/right_y -> GamepadState.right_stick` | Camera, Search_Camera |

Header citations `[OPENORBIS]`: enum lines `include/orbis/_types/pad.h:17-35`; stick struct
`:56-60`; `OrbisPadData.buttons` `:84`; `leftStick`/`rightStick` `:85-86`;
`analogButtons` `:87`; `OrbisPadData` `:83-98`. `button_escape -> OPTIONS` and `button_a/b`
as Cross/Circle follow the Steam Input DS4 convention and the native `Gamepad_FaceButton_Bottom`
/ `Gamepad_Special_Right` raw names `[CONTAINER]`, and match `d07`'s hook. Every one of these
physical correspondences still needs an on-hardware press test (`[HARDWARE]`).

### 3.2 Unbound DS4 controls (9) and unavailable system buttons (1)

These are **not** referenced by any shipped VDF; the port must not invent bindings for them
`[VDF]`. Where `d07` already converts them to neutral buttons, the value is preserved but
consumed by no action `[REPO]`.

| Control | OpenOrbis read | Mask / bit | `[REPO]` state | Port policy |
|---|---|---|---|---|
| Square (west face) | `state.buttons & ORBIS_PAD_BUTTON_SQUARE` | `0x00008000` bit 15 | `Ps4PadLayout::square -> PadButton::ButtonX` | converted; no action |
| Triangle (north face) | `state.buttons & ORBIS_PAD_BUTTON_TRIANGLE` | `0x00001000` bit 12 | `triangle -> ButtonY` | converted; no action |
| L3 (left stick click) | `state.buttons & ORBIS_PAD_BUTTON_L3` | `0x00000002` bit 1 | `l3 -> LeftStickClick` | converted; no action |
| R3 (right stick click) | `state.buttons & ORBIS_PAD_BUTTON_R3` | `0x00000004` bit 2 | `r3 -> RightStickClick` | converted; no action |
| L2 (analog + digital bit) | `state.analogButtons.l2` (uint8) / `state.buttons & ORBIS_PAD_BUTTON_L2` | `0x00000100` bit 8 (digital) | `l2` byte -> `left_trigger` (raw/255); digital bit present in `Ps4PadLayout::l2` | preserved for future consumers; trigger deadzone 0.10 only if a future consumer asks; no action |
| R2 (analog + digital bit) | `state.analogButtons.r2` (uint8) / `state.buttons & ORBIS_PAD_BUTTON_R2` | `0x00000200` bit 9 (digital) | `r2` byte -> `right_trigger`; digital bit in `Ps4PadLayout::r2` | same as L2 |
| Touchpad click | `state.buttons & ORBIS_PAD_BUTTON_TOUCH_PAD` | `0x00100000` bit 20 | `Ps4PadLayout::touchpad` exists; `ps4_pad_sample_to_gamepad` intentionally **drops** it (asserted by `tests/input/test_ps4_hook.cpp`) | not mapped; optional future menu pointer behind a flag, off by default |
| Touchpad surface | `state.touch.fingers` (0..2), `state.touch.touch[0..1].x/.y/.finger` | — | not sampled | not polled; optional future menu-only pointer using touch resolution from `scePadGetControllerInformation`; never required for parity |
| Gyro / accelerometer | `state.orientation`, `state.acceleration`, `state.angularVelocity` | — | not sampled | ignored; no motion enable/calibration calls; the 3 `StickPadGyro` actions are satisfied by sticks only |
| SHARE / PS | not exposed by the public pad state (`Pad.md:29`; system-owned) | — | unavailable | not mapped; PS is reserved by the system UI |

Citations: masks `include/orbis/_types/pad.h:17-35`; analog triggers `:62-66`; touch
`:38-39, :68-79, :92`; motion `:41-54, :89-91`; info/touch resolution `:121-132`; vibration
fields `:108-111`; `Pad.md:29`.

## 4. Complete coverage of all 21 VDF actions

Every VDF action is covered by at least one DS4 source; every one of the 25 canonical bindings
is mapped to a physical DS4 control. `logical_action` is the neutral `d07` action from
`src/input/actions.hpp` `[REPO]`. Signal is `analog` for the three `StickPadGyro` actions and
`digital` for the 18 `Button` actions.

### 4.1 `GameControls` (10 actions)

| Action | Kind | Logical action | Signal | VDF source(s) | DS4 control(s) |
|---|---|---|---|---|---|
| `Camera` (`#Action_Camera`) | StickPadGyro | `CameraStick` | analog | `right_stick` (`joystick_move`) | Right stick |
| `Up` (`#Action_Up`) | Button | `Up` | digital | `dpad_north`; `joystick`/`dpad` `dpad_north` | D-pad Up; left stick up (threshold) |
| `Down` (`#Action_Down`) | Button | `Down` | digital | `dpad_south`; `joystick`/`dpad` `dpad_south` | D-pad Down; left stick down |
| `Left` (`#Action_Left`) | Button | `Left` | digital | `dpad_west`; `joystick`/`dpad` `dpad_west` | D-pad Left; left stick left |
| `Right` (`#Action_Right`) | Button | `Right` | digital | `dpad_east`; `joystick`/`dpad` `dpad_east` | D-pad Right; left stick right |
| `Interact` (`#Action_Interact`) | Button | `Confirm` | digital | `button_a` | Cross |
| `Back` (`#Action_Back`) | Button | `Cancel` | digital | `button_b` | Circle |
| `Menu` (`#Action_Menu`) | Button | `Menu` | digital | `button_escape` | OPTIONS |
| `TabLeft` (`#Action_TabLeft`) | Button | `TabLeft` | digital | `left_bumper` | L1 |
| `TabRight` (`#Action_TabRight`) | Button | `TabRight` | digital | `right_bumper` | R1 |

### 4.2 `SearchControls` (11 actions)

| Action | Kind | Logical action | Signal | VDF source(s) | DS4 control(s) |
|---|---|---|---|---|---|
| `Move` (`#Action_Move`) | StickPadGyro | `MoveStick` | analog | `joystick` (`joystick_move`) | Left stick |
| `Search_Camera` (`#Action_Camera`) | StickPadGyro | `CameraStick` | analog | `right_joystick` (`joystick_move`) | Right stick |
| `Search_Up` (`#Action_Up`) | Button | `Up` | digital | `dpad_north` | D-pad Up |
| `Search_Down` (`#Action_Down`) | Button | `Down` | digital | `dpad_south` | D-pad Down |
| `Search_Left` (`#Action_Left`) | Button | `Left` | digital | `dpad_west` | D-pad Left |
| `Search_Right` (`#Action_Right`) | Button | `Right` | digital | `dpad_east` | D-pad Right |
| `Search_Interact` (`#Action_Interact`) | Button | `Confirm` | digital | `button_a` | Cross |
| `Search_Back` (`#Action_Back`) | Button | `Cancel` | digital | `button_b` | Circle |
| `Search_Menu` (`#Action_Menu`) | Button | `Menu` | digital | `button_escape` | OPTIONS |
| `Search_TabLeft` (`#Action_TabLeft`) | Button | `TabLeft` | digital | `left_bumper` | L1 |
| `Search_TabRight` (`#Action_TabRight`) | Button | `TabRight` | digital | `right_bumper` | R1 |

Counting: 10 + 11 = **21** actions; 3 analog + 18 digital; **25** canonical bindings =
**22** `Full_Press` digital bindings (per set: D-pad 4 + Cross + Circle + OPTIONS + L1 + R1
= 9, ×2 sets = 18, plus 4 left-stick D-pad directions in `GameControls` = 22) + **3** analog
stick links (`Camera`, `Move`, `Search_Camera`). The JSON `coverage.checklist` contains one
`[x]` line per action plus the summary line, and `validate_mapping()` rejects any uncovered
action, unknown logical action, non-`Full_Press` activator, or non-DS4 source.

## 5. Input processing and deadzones `[CLEAN-ROOM]`

These are clean-room policy defaults aligned with `d07` (`InputConfig` in
`src/input/mappings.hpp`, `src/input/deadzone.cpp`, `src/input/ps4_pad_hook.cpp`); they are
**not** extracted from the original game. `d07`'s `Ps4PadSample -> GamepadState` conversion
already implements the normalization; the PS4 adapter must not re-apply deadzones.

### 5.1 Raw sample fields and normalization

- The PS4 adapter fills `dg::input::Ps4PadSample` from `OrbisPadData` `[OPENORBIS]`:
  `buttons` (`state.buttons`), `left_x/left_y` (`state.leftStick.x/.y`), `right_x/right_y`
  (`state.rightStick.x/.y`), `l2/r2` (`state.analogButtons.l2/.r2`), and
  `connected = state.connected != 0` (`src/input/ps4_pad_hook.hpp`).
- Sticks (`[OPENORBIS]` byte fields `_types/pad.h:56-60, :85-86`; `[REPO]`
  `ps4_pad_hook.cpp`): `x = clamp((raw_x - 128) / 127, -1, 1)`,
  `y = clamp((128 - raw_y) / 127, -1, 1)`. Convention: +x right, +y up; raw 0 = left/up,
  128 = center, 255 = right/down.
- L2/R2 `[REPO]`: `raw / 255.0 -> [0, 1]`. The converter does **not** apply
  `InputConfig::trigger_deadzone`; `apply_trigger_deadzone(v)` (`v <= 0.10 -> 0`, else
  `(v - 0.10) / 0.90`, `mappings.hpp:21-23`, `deadzone.cpp`) is available for a future
  consumer. No VDF action uses triggers.
- `connected == false` returns a default (all-zero, disconnected) `GamepadState`; the mapper
  treats it as idle and it contributes nothing to merged input.

### 5.2 Sticks and radial deadzone

- **Radial (Euclidean) deadzone** on the full 2D stick vector: inner **0.20**, outer **0.95**
  (`InputConfig` defaults, `mappings.hpp:13-26`, `deadzone.cpp`).
- Rule: if raw magnitude `<= 0.20` -> `(0, 0)`; if `0.20 < |raw| < 0.95` -> direction scaled
  by `(|raw| - 0.20) / (0.95 - 0.20)`; if `|raw| >= 0.95` -> unit direction vector.
  Degenerate config (`outer <= inner`) falls back to a unit direction.
- Sanity check: the public OpenOrbis `ootk` sample uses a default `stickDeadzone = 0.2f`
  (`samples/_common/ootk/ootk_InputManager.hpp:44`), though that sample is a simple radial
  cutoff without the angle-preserving linear rescale `[OPENORBIS]`.
- Left stick meaning depends on the active action set `[VDF]`:
  - `GameControls`: digital D-pad source (group 1, mode `dpad`, `requires_click=0`). After
    the radial deadzone/rescale, the post-deadzone axes drive `stick_digital`; no analog Move
    is exposed in this set.
  - `SearchControls`: analog **Move** (`MoveStick`, group 6, `joystick_move`) — continuous
    post-deadzone x/y and magnitude each frame, no repeat.
- Right stick is analog **Camera** (`CameraStick`) in both sets (groups 2 and 7).

### 5.3 Left stick as D-pad (GameControls)

- Threshold **0.50**, applied to the **post-deadzone** x/y **per axis** (`mappings.hpp:18-20`,
  `mappings.cpp:235-258`): Up `y >= +0.50`, Down `y <= -0.50`, Left `x <= -0.50`,
  Right `x >= +0.50`.
- Directions are independent, so a diagonal stick position can assert two directions on the
  same frame (e.g. Up + Right); `InputManager` does not quantize to 8-way.
- D-pad buttons (`dpad_*` VDF inputs) and left-stick directions feed the same logical
  actions (`Up`, `Down`, `Left`, `Right`), OR-combined per action in `GamepadMapper`.

### 5.4 Digital buttons

- Every PS4 button/stick_digital binding is `Full_Press` `[VDF]`. The adapter samples the
  level once per simulation frame; `InputManager` computes `held`, `just_pressed`,
  `just_released` and repeat. No timer debounce is applied; edge logic and release-based
  re-arm prevent duplicate confirmation.
- Each logical digital action's `held` is the OR of its source conditions. For example
  `Up` in `GameControls` = `(state.buttons & 0x00000010) != 0 || post_deadzone_left_y >= 0.50`.

## 6. Hold/repeat rules `[CLEAN-ROOM]`

Aligned with `InputManager` `[REPO]` (`src/input/input_manager.cpp:46-47, :80-93`;
`src/input/mappings.hpp:24-26`; `tests/input/test_gamepad.cpp`, `test_scripted.cpp`):

- Clock is fixed simulation frames (`frame_index_` / `held_frames`), frame-counted for
  deterministic tests/replays. At the 60 Hz target:
  - `repeat_delay_frames = 12` (200 ms),
  - `repeat_interval_frames = 4` (66.667 ms),
  - disabled when `repeat_delay_frames == 0` or `repeat_interval_frames == 0`.
  - For another fixed rate: `frames = max(1, round(seconds * fixed_hz))`.
- Exact algorithm: on the first held frame `held_frames = 1` and `just_pressed = true`;
  afterwards `held_frames = prev + 1`. A digital action sets `repeated = true` only when
  `held && !just_pressed && repeat_enabled && held_frames > delay &&
  ((held_frames - delay - 1) % interval == 0)`. `just_pressed` never also sets `repeated`.
  Analog actions never set `repeated`.
- On the action-set switch frame (after at least one update), `set_action_set()` suppresses
  `just_pressed`, `just_released` and `repeated`; held state carries and `held_frames`
  restarts at 1 if held, 0 otherwise (`input_manager.cpp:65-77`).

Consumer matrix (the state always carries `repeated`; consumers choose whether to honor it):

| Actions | Sets | Consumer rule |
|---|---|---|
| `Up`, `Down`, `Left`, `Right` | both | Menu/list navigation: move focus once on `just_pressed`, then once per `repeated` (hold-to-repeat). Never treat `held` alone as a new move each frame. |
| `Interact` / `Search_Interact` (Confirm) | both | Edge only: `just_pressed`. Ignore `repeated`; holding Cross/Enter must not auto-confirm. |
| `Back` / `Search_Back` (Cancel) | both | Edge only: `just_pressed`. One screen open/close consumes exactly one edge. |
| `Menu` / `Search_Menu` | both | Edge only: `just_pressed` toggles pause/menu; route OPTIONS/Escape to one handler per screen so it cannot both cancel and toggle. |
| `TabLeft`, `TabRight` / `Search_Tab*` | both | Edge only: `just_pressed`; holding L1/R1 must not spin tabs unless a future UI opts in. |
| `Move`, `Camera` / `Search_Camera` | both (Move: SearchControls only) | Analog: read post-deadzone x/y and magnitude every frame; never use `repeated`. |

## 7. Action-set switching and disconnects `[CLEAN-ROOM]`

- Two sets only: default `GameControls`; call `InputManager::set_action_set(ActionSetId::
  SearchControls)` when entering the exploration/search mode (VDF English title
  "Exploration" for `#Set_Search`) and back to `GameControls` on exit.
- Menus have **no** third VDF set: they reuse `GameControls` actions (as in the shipped
  manifest). Do not invent `MenuControls` actions not in the VDF.
- Switch suppression: if at least one update has run, `set_action_set()` suppresses
  `just_pressed`/`just_released`/`repeated` on the next update (`input_manager.cpp:23-31,
  :65-77`). Switching before the first update does not suppress first-frame edges.
- Hotplug/disconnect: on read error or `state.connected == 0`, build an idle sample
  (`connected = false`) and still call `InputManager::update()` every frame so held buttons
  release and `just_released` edges fire. Close the stale handle and retry `scePadOpen` with
  backoff (e.g. every 60 frames / ~1 s at 60 FPS); log once per state transition.
- Only pad slot 0 (first standard DualShock 4) is modeled. Multiple controllers would
  require extending `RawInputFrame`/`InputManager`, not the `Ps4PadSample` contract.

## 8. Keyboard/mouse menu translation `[CLEAN-ROOM]`

The original native keyboard/mouse binding table was **not** decoded in this task
(section 9). The following are clean-room host/UI defaults that extend `d07`'s
`default_keyboard_config()`. They must not be presented as extracted original bindings until
`DefaultInput.ini` and the `IMC_*` assets are decoded.

### 8.1 Host keyboard defaults (37 keys, 23 bindings, 14 unmapped)

| Keys | Virtual pad | Menu result | Gamepad equivalent |
|---|---|---|---|
| Arrow Up/Down/Left/Right | `DpadNorth/South/West/East` | navigate focus Up/Down/Left/Right | D-pad |
| W/S/A/D | `LeftStickUp/Down/Left/Right` | navigate focus (same as arrows via left-stick D-pad mode) | Left stick in GameControls; analog MoveStick in SearchControls |
| I/K/J/L | `RightStickUp/Down/Left/Right` | not used for menu focus; camera in gameplay | Right stick CameraStick |
| Enter, Space, E | `ButtonA` | Confirm / activate focused item | Cross (`0x00004000`) |
| Backspace, X | `ButtonB` | Cancel / back | Circle (`0x00002000`) |
| Escape, M | `ButtonEscape` | Toggle menu / pause | OPTIONS (`0x00000008`) |
| Q, Page Up | `LeftBumper` | Previous tab | L1 (`0x00000400`) |
| R, Page Down | `RightBumper` | Next tab | R1 (`0x00000800`) |
| Tab, B, C, F, G, H, N, O, P, T, U, V, Y, Z | unmapped | none | none |

### 8.2 Mouse (host UI extension; not in `d07` `RawInputFrame`)

`d07` `RawInputFrame` carries only `KeyboardState` + `GamepadState`; mouse fields belong to a
host frontend extension.

| Input | Menu result | Repeat rule |
|---|---|---|
| Left click | Confirm: hover/click hit-test gives focus if needed, then emits one synthetic `ButtonA`/Confirm edge | edge only; ignore `repeated` |
| Right click | Cancel/back: one synthetic `ButtonB`/Cancel edge | edge only |
| Wheel up/down | Move focus previous/next item: one synthetic `DpadNorth`/`DpadSouth` edge per notch | none per notch; host accumulates OS wheel |
| Pointer motion | Menu cursor/hover only; never `CameraStick` while a menu is open | continuous hover |
| Middle click | unmapped | — |

Menu semantics: navigation honors `just_pressed` + `repeated` (one focus move per event);
Confirm, Cancel, Menu, Tabs are `just_pressed` only; reset focus/cooldowns when a screen
opens/closes or the action set switches; while a modal menu is open, gameplay `Move`/`Camera`
stay in the state but must not drive the paused game world. PS4 has no mouse: controller or
optional touchpad pointer only; touchpad is unbound and off by default.

### 8.3 Native raw clues `[CONTAINER]` (corroboration only)

Raw string batches in the original container suggest the native Enhanced Input fallback uses
`Enter` + `Gamepad_FaceButton_Bottom` for confirm (`IMC_Main`, `IMC_Search`, `IMC_Common`),
`Enter`/`Escape`/`Gamepad_Special_Right` for `IMC_SettingMenu`, and `Enter`/`Escape`/D-pad/
Shoulder/`Q`/`S`/`Tab`/`W` fragments around `IMC_Menu`. These are name-table fragments, not a
decoded binding graph (section 9).

## 9. Native Enhanced Input / Steam Input bridge evidence `[CONTAINER]`

Raw byte/name-table scan only — **not** a cooked-asset property decode. This corroborates the
Steam Input bridge and a native Enhanced Input fallback; the VDFs remain the authoritative
PS4 mapping source.

Observed original file hashes:

| File | Bytes | SHA-256 |
|---|---:|---|
| `Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` | 151,393,064 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |
| `Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc` | 849,459 | `6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0` |
| `Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas` | 390,163,568 | `03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b` |
| `Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak` | 592,471,391 | `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb` |
| `Content/Paks/global.ucas` | 3,485,872 | `40c9c3bb050cf4eaf2c863e80603dae1b67347465b276fccf5de6bcacef17412` |

Executable strings (ASCII unless noted; UTF-16LE where marked):

| Offset | String |
|---:|---|
| 125916672 | `SIB_SteamDigitalMapping` |
| 125917144 | `SIB_SteamAnalogMapping` |
| 125918528 | `bEnableSteamInput` |
| 125918568 | `ActionManifestRelativePath` |
| 125920888 | `GameControls` (UTF-16LE) |
| 125920920 | `SearchControls` (UTF-16LE) |
| 125922552 | `/Script/SteamInputBridge` |
| 125922752 | `Steam DLLs are not loaded. Falling back to standard Enhanced Input.` (UTF-16LE) |
| 125923312 | `Steam Input rejected Action Manifest: %s. Initialization will be retried.` (UTF-16LE) |
| 125923600 | `ActionSet:%s` (UTF-16LE) |

`.utoc` name-table entries: **21** `IA_*` actions (`IA_Common_Next`, `IA_Interact`, `IA_Look`,
`IA_LookGamepad`, `IA_MenuDown`, `IA_MenuLeft`, `IA_MenuNext`, `IA_MenuPrevious`,
`IA_MenuReturn`, `IA_MenuRight`, `IA_MenuSelect`, `IA_MenuUp`, `IA_MouseMove`, `IA_Move`,
`IA_OpenSettingMenu`, `IA_Select_Down`, `IA_Select_Left`, `IA_Select_Right`, `IA_Select_Up`,
`IA_ToggleDebugMenu_Hold`, `IA_ToggleDebugMenu_Trigger`), **6** `IMC_*` contexts
(`IMC_Common`, `IMC_Debug`, `IMC_MainGame`, `IMC_Menu`, `IMC_Search`, `IMC_SettingMenu`), and
related assets `DA_SteamInputMappings_Player`, `Data_InputConfig_Player`,
`UINavEnhancedInputActions`, `IC_UINav`.

`.ucas` raw printable runs (leading FName length byte omitted; exact offsets and excerpts are
in the JSON `engine_fallback_evidence.ucas_name_batch_observations`):

- `38042013` — batch ending in `DA_SteamInputMappings_Player`, fragments `Back`, `Camera`,
  `GameControlspad`, `DPad_*`, `FaceButton_Bottom`, `Special`, `Interact`, `Menu`, `Move`, `Tab`.
- `38553776` — exact path `IA_Interact/Game/Bacchus/Gameplay/Input/IA_Interact`;
  `38554162` — batch next to `IMC_Main` with `Enter`, `Gamepad_FaceButton_Bottom`, `Right2D`,
  `Mouse2D`.
- `38708448` — exact path `IA_Move/Game/Bacchus/Gameplay/Input/IA_Move`; `38709510` —
  batch next to `IMC_Search` with `Enter`, `E`, `Gamepad_FaceButton_Bottom`, `Left2D`,
  `Mouse2D`, `LookSettings`.
- `92088918` — batch next to `IMC_Common` with `Enter`, `Gamepad_DPad_*`, `FaceButton_Bottom`,
  `Stick`, `Mouse2D`.
- `109812926` — batch next to `IMC_Menu` with `Enter`, `Escape`, `Gamepad_DPad_*`,
  `FaceButton_Bottom`, `Shoulder`, `Q`, `S`, `Tab`, `W`.
- `135035006` — batch next to `IMC_Debug` with `Enter`, `LeftShift`, `ChordAction`, `Hold`,
  `Pressed`; `139695166` — `Escape`, `Gamepad_Special_Right`, `IMC_SettingMenu`;
  `139695457` — `//Game/Bacchus/Gameplay/Input/IA_OpenSettingMenu`.

`DefaultInput.ini` exists in the legacy pak (`PUKEY_GODDESS_SHOT_TRICK/Config/DefaultInput.ini`
at pak offset 45008896, data offset 45008969, 966 bytes compressed / 8954 bytes uncompressed,
Oodle, pak-index SHA-1 `7d6df5e77885092008ae78459cee768be04564d3`) but it is **not decoded**
here; exact per-IMC property bindings and modifiers likewise remain undecoded. Oodle
decompression/cooked-asset parsing is a separate asset-pipeline task. Do not present the
host keyboard/mouse defaults in section 8 as extracted original bindings.

## 10. OpenOrbis pad API implementation plan `[OPENORBIS]`

Pin: `OpenOrbis/OpenOrbis-PS4-Toolchain` tag **`v0.5.4`**, commit
`b458dfd9d2f5c40aa249b127c9b9b4488afdc686` (master cross-check
`0a1aaf9dd4a92695538bdeb09fb056d06dd11725`; `Pad.h`/`pad.h` hashes are identical between the
two). Task `c05` cited master for the same API; this task pins the CI tag and records both.

Cited files and SHA-256:

| File | SHA-256 |
|---|---|
| `include/orbis/Pad.h` | `aba1a03c45155d6a4a926ee78f3cc8261a270e4254b6d0e4ba81b552e9448c0c` |
| `include/orbis/_types/pad.h` | `4b71d30c7f070bd8574c0b9b5d00a876fa7767501aa033fbb67402fa871151fc` |
| `docs/MD/PS4 Libraries/Pad.md` | `e1ece4b53955e23a6d8a82c513b8678413c6bd98582e7f16cc5fecc60f9ddaa7` |
| `samples/input/input/controller.cpp` | `c91c83928d47d04996099d9c34a1eba1f0e37664f303ed556df7be916f5784ca` |
| `samples/_common/ootk/ootk_InputManager.cpp` | `062f32e53eb17f7c4c62e96db4bed39033e084749216c3b8dbf8af2b98e10b2f` |
| `samples/_common/ootk/ootk_InputManager.hpp` | `5241cba1ddfa4d74c2050b3c332a7c4725436a96eedbd88344f70f333f88b8bb` |

Boundary `[REPO]`: a PS4-only translation unit (e.g. `src/platform/ps4/ps4_input_backend.cpp`,
outside the host test build) includes `<orbis/Pad.h>` and calls the `scePad*` API; shared
`src/input/` never includes PS4 headers (c05 platform isolation rule). The exact OpenOrbis
link library/archive name is **not** verified here: the repo's
`scripts/ps4/ci/install-openorbis-ci.sh` only references `lib/libkernel.so` and
`lib/libSceVideoOut.so`; confirm the pad link input in the pinned CI sysroot.

### 10.1 API calls

| Function | Prototype | Header / docs / samples | Use and notes |
|---|---|---|---|
| `scePadInit` | `int32_t scePadInit(void);` | `Pad.h:22`; `Pad.md:70-76`; `controller.cpp:15`; `ootk_InputManager.cpp:6-10` | Call once at startup **after** the Pad system module is loaded (c05). Treat any non-zero return as failure (docs say 0 = success, non-zero = error; samples inconsistently test `!= 0` vs `< 0`); log the code, keep feeding idle frames, retry/disable. |
| `scePadOpen` | `int32_t scePadOpen(int32_t userID, int32_t type, int32_t index, void *param);` | `Pad.h:23`; `Pad.md:78-84`; `controller.cpp:22-41`; `ootk_InputManager.cpp:27-43` | `handle = scePadOpen(userId, ORBIS_PAD_PORT_TYPE_STANDARD, 0, nullptr)`. `ORBIS_PAD_PORT_TYPE_STANDARD == 0` (`_types/pad.h:5`); sample passes literal `0`. Resolve `userId` via `sceUserServiceGetInitialUser` (`controller.cpp:27`; ootk `:31`) or the foreground user when c03/c09 user-service flow exists. Negative return = failure; retry with backoff. `scePadGetHandle` also exists (`Pad.h:32`, `Pad.md:126-132`) but `Pad.md` says it is "not clear when this is invoked"; use `scePadOpen` for a deterministic lifecycle. |
| `scePadReadState` | `int32_t scePadReadState(int32_t handle, OrbisPadData *data);` | `Pad.h:27`; `Pad.md:102-108`; `controller.cpp:54`; `ootk_InputManager.cpp:46-55, :77-116` | `OrbisPadData state{}; if (scePadReadState(handle, &state) == 0) { copy fields } else { disconnected }`. Zero state before each call (ootk uses `std::memset` at `:50`). **Doc drift:** `Pad.md:108` says it "only reads the button state, not any of the analogue data", yet the ootk sample reads sticks and `analogButtons.l2/r2` from the struct filled by `scePadReadState` (`:51` then `:83-110`). Verify on hardware; if analog stays zero, switch to `scePadRead(handle, &state, 1)` without changing the pipeline. |
| `scePadRead` | `int32_t scePadRead(int32_t handle, OrbisPadData *data, int32_t count);` | `Pad.h:26`; `Pad.md:94-100` | Documented fallback for analog state: `OrbisPadData state{}; scePadRead(handle, &state, 1);`. `ORBIS_PAD_MAX_DATA_NUM == 0x40` (`_types/pad.h:39`). |
| `scePadClose` | `int32_t scePadClose(int32_t handle);` | `Pad.h:25`; `Pad.md:86-92`; `ootk_InputManager.cpp:14` | `if (handle >= 0) { scePadClose(handle); handle = -1; }` on shutdown and before reopening after a disconnect. |
| `scePadGetControllerInformation` | `int32_t scePadGetControllerInformation(int32_t handle, OrbisPadInformation *info);` | `Pad.h:30`; `_types/pad.h:121-132` | Optional startup diagnostic: log `stickDeadzoneL/R`, `connectionType`, `deviceClass`, `touchpadDensity`, `touchResolutionX/Y`. Do not replace `InputConfig` deadzones with these values without hardware evidence. |
| `scePadSetVibration` | `int32_t scePadSetVibration(int32_t handle, const OrbisPadVibeParam *param);` | `Pad.h:34`; `Pad.md:142-148`; fields `_types/pad.h:108-111` | Optional only; no VDF action triggers rumble. Header fields are `lgMotor`/`smMotor` (`uint8`; `Pad.md:64-68` calls them `largeMotor`/`smallMotor` — trust the header). Stop with `{0, 0}` on disconnect/shutdown; value range is undocumented, treat as unverified. |
| `scePadSetLightBar` | `int32_t scePadSetLightBar(int32_t handle, OrbisPadColor *inputColor);` | `Pad.h:29`; `Pad.md:118-124`; fields `_types/pad.h:100-106` | Optional cosmetic/player color; `OrbisPadColor {r, g, b, a}`. Reset with `scePadResetLightBar(handle)` (`Pad.h:28`) on shutdown. No VDF binding. |

`OrbisPadData` shape (`_types/pad.h:83-98`): `buttons` (uint32), `leftStick`/`rightStick`
(`OrbisPadAnalogStick` x/y uint8, `:56-66`), `analogButtons` (`l2`/`r2` uint8),
`orientation` (vec_float4), `acceleration`/`angularVelocity` (vec_float3), `touch`
(`OrbisPadTouchData`, up to 2 fingers), `connected`, `timestamp`. There is **no**
`state.l2`/`state.r2` field. Motion setters at `Pad.h:39-108` are mostly unreversed `void`
declarations and are not used (no VDF gyro binding).

### 10.2 Frame flow

1. Startup: load/ensure the Pad module; `scePadInit()`; get `userId`; `scePadOpen(userId,
   ORBIS_PAD_PORT_TYPE_STANDARD, 0, nullptr)`; on failure log and retry with backoff while
   still feeding idle frames.
2. Each simulation frame on the main thread: `OrbisPadData state{}; scePadReadState(handle,
   &state)`. If return `!= 0` or `state.connected == 0`, set `sample.connected = false`,
   schedule close/reopen after threshold, and still call `InputManager::update()` with an
   idle frame.
3. If read is OK, copy `state.buttons`, `state.leftStick.x/.y`, `state.rightStick.x/.y`,
   `state.analogButtons.l2/.r2` (not `state.l2/.r2`), `state.connected` into
   `dg::input::Ps4PadSample`.
4. Call `dg::input::ps4_pad_sample_to_gamepad(sample)` -> `RawInputFrame.gamepad` ->
   `InputManager::update(raw)`. Do not apply deadzone/threshold again in platform code.
5. Switch action set only at gameplay/search mode boundaries via
   `InputManager::set_action_set()`.
6. Shutdown: optional vibration `{0,0}` / lightbar reset, then `scePadClose(handle)`.

## 11. Corrections and clarifications to existing repository docs

1. **`docs/ps4/runtime_constraints.md` (c05) section 7, left stick row.** The table says
   `Left stick (joystick_move)` is "(not bound in GameControls)". That statement is
   **incorrect** `[VDF]`: in `ps4_controller.vdf`, `GameControls` group 1 maps the `joystick`
   source in `dpad` mode (`requires_click=0`; the VDF input names are `dpad_north/south/east/
   west`, not `joystick_move`) to `Up`/`Down`/`Right`/`Left` — the left stick is a digital
   D-pad source in `GameControls`. Only in `SearchControls` (group 6, `joystick_move`) is it
   analog `Move`. The c05 row should read: GameControls = digital D-pad (`Up`/`Down`/`Left`/
   `Right`), SearchControls = analog `Move` (`MoveStick`). The right-stick row ("Camera /
   Search_Camera") and the c05 API paragraph are correct.
2. **`docs/input_ps4_hookup.md` (d07) adapter sketch and raw sample comments.**
   - The sketch uses `ScePadData`, `SCE_PAD_PORT_TYPE_STANDARD`, `data.l2`/`data.r2`, and
     `#include <pad.h>`. Public OpenOrbis `v0.5.4` uses `OrbisPadData`,
     `ORBIS_PAD_PORT_TYPE_STANDARD` (`0`), `state.analogButtons.l2`/`.r2`, and
     `#include <orbis/Pad.h>` (see `ootk_InputManager.hpp:3`). Fix the sketch before compiling
     it in CI. (Do not change the host-tested `Ps4PadSample` field names `l2`/`r2`; only the
     SDK struct/member names in the platform copy code are wrong.)
   - The sketch's `scePadReadState` note should also mention the `Pad.md:108` contradiction
     and the `scePadRead(handle, &state, 1)` fallback.
   - The d07 doc says the default masks "were not checked against the CI-pinned SDK header".
     This task checked them against `v0.5.4`: `Ps4PadLayout` masks and `Ps4PadSample`
     conversion match the header exactly (`_types/pad.h:17-35`), so no mask override is needed
     for `v0.5.4`.
   - The d07 doc's table lists `L2`/`R2` as "analog via `l2` only"; the header also has
     digital `ORBIS_PAD_BUTTON_L2`/`R2` bits (`0x100`/`0x200`) and `Ps4PadLayout` carries them.
     Neither the bits nor the analog fields are bound to any VDF action.
3. **c05 API paragraph:** c05 cites OpenOrbis master while CI pins `v0.5.4`. The cited
   `Pad.h`/`pad.h` hashes are identical at both; this document pins `v0.5.4` and keeps the
   master cross-check commit for traceability. c05's statement that Share/PS are not in the
   normal state mask matches `Pad.md:29`.

These corrections are recorded in the JSON (`openorbis_implementation.
corrections_to_existing_d07_docs`, `source.vdf_equivalence`) for the next doc-maintenance pass;
this task did not rewrite d07's or c05's documents.

## 12. Verification performed, and what remains unverified

### 12.1 Verified in this task

- `python -X utf8 tools/input/ps4_mapping.py --summary`: 2 action sets, 10 + 11 actions,
  21/21 actions covered (analog 3, digital 18), 25/25 bindings mapped, 9 controller VDFs
  compared (all equal), 11 mapped DS4 controls, 9 unbound controls + 1 unavailable system
  button, repeat 12/4 frames, deadzones 0.20/0.95/0.50.
- `python -X utf8 tools/input/ps4_mapping.py --check`: committed JSON byte-identical to a
  fresh rebuild from the cache.
- `python -X utf8 -m unittest discover -s tools/input -p "test_*.py"`: 27 tests pass
  (9 existing `extract_steaminput_manifest` tests + 18 new `test_ps4_mapping` tests),
  including:
  - committed-JSON self-validation and policy checks without the cache (masks, checklist,
    no invented unbound bindings, deadzone/repeat values, citations on every binding, cross-
    check against `data/input/steaminput_manifest.json` and the 9 VDF list);
  - real-cache build/validate, byte-exact committed JSON match, `--check` CLI pass;
  - negative tests: renaming a manifest action fails (`VdfError`/`MappingError`), replacing
    `Full_Press` with `Soft_Press` fails (`MappingError`), `--check` on a stale file returns 1.
- OpenOrbis `v0.5.4` cited files were fetched into a session temp directory and their SHA-256
  and line numbers checked against the JSON citations (`Pad.h`, `_types/pad.h`, `Pad.md`,
  `controller.cpp`, `ootk_InputManager.cpp/.hpp`).
- `d07` behaviour was read from source: `ps4_pad_hook.hpp/.cpp`, `deadzone.cpp`,
  `mappings.hpp/.cpp`, `input_manager.cpp`, `actions.hpp`, tests under `tests/input/`.
- Original VDF hashes and container hashes/offsets were recomputed on this host.

### 12.2 Not verified (blockers / next steps)

| Item | Why unverified | How to close |
|---|---|---|
| OpenOrbis compile/link of the PS4 adapter | Closed by p27: `src/input/ps4_input.cpp` + `ps4_runtime_input_sce.cpp` compile and link with the pinned OpenOrbis `v0.5.4` toolchain into `drunken_goddess` (ELF SHA-256 `03831625...`, `libScePad.so` + `libSceUserService.so` DT_NEEDED, all `scePad*` imports present); no console run yet | Run the p65/p27 PS4 smoke on hardware and verify the live pad probe (`P27-CON-01`). |
| Physical button correspondence | No PS4 hardware here; Cross/Circle/OPTIONS/D-pad/L1/R1 follow Steam Input DS4 conventions, OpenOrbis masks and d07 hook | On hardware, press each mapped button and log `state.buttons` + resulting logical action; confirm `button_escape -> OPTIONS` (`0x00000008`). |
| `scePadReadState` analog data | `Pad.md:108` contradicts OpenOrbis samples (`ootk_InputManager.cpp:83-110`) | On hardware, poll sticks/triggers; if zero, switch to `scePadRead(handle, &state, 1)` (same fields) and re-test. |
| Raw stick/trigger byte ranges and feel | `InputConfig` deadzone 0.20/0.95, stick-D-pad 0.50, trigger 0.10 are clean-room defaults aligned with d07, not original values | Measure stick min/center/max and drift per pad, tune `InputConfig`; confirm diagonal stick-D-pad behaviour is acceptable in menus and gameplay. |
| Repeat timing feel | 12/4 frames at 60 Hz (200/66.667 ms) is the d07 default | Tune at 60 Hz on hardware if menus feel slow/fast; keep frame-counted semantics. |
| Native keyboard/mouse bindings | `DefaultInput.ini` (Oodle-compressed in pak) and `IMC_*` assets were only scanned as raw bytes/names | Decode `DefaultInput.ini` (Oodle) and the `IMC_*`/`DA_SteamInputMappings_Player` cooked assets in the asset pipeline; compare with the clean-room host defaults in section 8. |
| Repeat/edge behavior at action-set switch | Verified in d07 host tests, not on PS4 | Hardware integration test: hold a direction, switch GameControls <-> SearchControls, confirm no duplicate `just_pressed` on the switch frame and correct release edges. |

## 13. Regenerating and checking

From the `repo` root (stdlib-only Python 3.10+; original cache at
`C:\dgps4-cache\original` or `DG_ORIGINAL_CACHE`):

```powershell
python -X utf8 tools\input\ps4_mapping.py --summary
python -X utf8 tools\input\ps4_mapping.py --check
python -X utf8 -m unittest discover -s tools/input -p "test_*.py" -v
```

To regenerate after an intentional change (then commit both files):

```powershell
python -X utf8 tools\input\ps4_mapping.py
python -X utf8 tools\input\ps4_mapping.py --check
```

The generator fails loudly if: the PS4 controller VDF is missing/changed; any VDF controller
does not have the same 25 canonical bindings; `ps4_controller.vdf` contains a non-`Full_Press`
activator or non-game-action binding; an action lacks a DS4 source; a VDF logical action is
not one of the 11 `d07` actions; expected counts (2 sets, 21 actions, 25 bindings, 22
`Full_Press` + 3 analog) differ; or any committed JSON policy check fails.

## 14. References

- Original shipped Steam Input files (local cache, not committed):
  `PUKEY_GODDESS_SHOT_TRICK/Config/SteamInput/game_actions_4150720.vdf`,
  `ps4_controller.vdf` and the 8 comparison controller VDFs.
- `d07` deliverables in this repo: `data/input/steaminput_manifest.json`,
  `tools/input/extract_steaminput_manifest.py`, `src/input/ps4_pad_hook.hpp/.cpp`,
  `src/input/mappings.hpp/.cpp`, `src/input/deadzone.cpp`, `src/input/input_manager.cpp`,
  `src/input/actions.hpp`, `docs/input_architecture.md`, `docs/input_ps4_hookup.md`.
- `c05`: `docs/ps4/runtime_constraints.md` section 7 (DS4 mapping summary, with the left-stick
  correction above).
- OpenOrbis `v0.5.4` (`b458dfd9d2f5c40aa249b127c9b9b4488afdc686`):
  `include/orbis/Pad.h`, `include/orbis/_types/pad.h`, `docs/MD/PS4 Libraries/Pad.md`,
  `samples/input/input/controller.cpp`, `samples/_common/ootk/ootk_InputManager.cpp/.hpp`.
- `analysis/pak/pak_entries.tsv` / `analysis/pak/pak_manifest.json` for the undecoded
  `DefaultInput.ini` pak entry.
- Generated artifact: `analysis/input/ps4_mapping.json` (114,364 bytes, SHA-256
  `bf5fc7b252fc914a1cce62bce5fac2ffcfcf64a63afa1af1ce7ba3e0f7a2bd75`), produced by
  `tools/input/ps4_mapping.py` (SHA-256
  `01762b2b32581edf913355223ffdbb4ceabe5901c495303f2062f8cd08d977f2`).
