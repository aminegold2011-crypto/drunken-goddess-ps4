# Input architecture (`src/input/`)

Status: implemented for task **d07** (owner agent-14), extended by **s04** (owner agent-7)
with the PS4 OpenOrbis `scePad` backend (`src/input/ps4_input*`, see
`docs/input_ps4_hookup.md`), extended by **r26** (agent-14) with `sceUserService` wiring,
`Ps4InputIntegration` and the isolated `RuntimeInput` hook for r11
(`docs/input_runtime_hook.md`), and evidence-reviewed by **b07** (agent-39) / **b19**
(agent-55).
Clean-room C++17 library, no external dependencies, no PS4 SDK headers in the shared code.
The normative machine-readable original-input map is `analysis/input/input_map.json`.

## 1. Evidence source

All action names, action-set names, localisation labels and controller bindings come
from the original Windows release cache in
`C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Config\SteamInput\`:

| File | Bytes | SHA-256 |
| --- | ---: | --- |
| `game_actions_4150720.vdf` (manifest) | 2961 | `008b6a2eb3fdcb00e7524b8034a604c5dd355b1ea40fbb19983433328a1e55b4` |
| `ps4_controller.vdf` | 7989 | `5cf4468388333de4d2f38412456e804faac6e7d9b9a11ccc03b4cfaf6cf7af17` |
| `xbox_controller.vdf` | 7979 | `300d3e2375c5bf2a514ce8e205debabe51ea940f0087ed919ea5442089c8e903` |
| `ps5_controller.vdf` | 7985 | `e69dda08803e511d490b07d57373fd92d2f36caa6da8e171e86cb987446f6711` |
| `ps5_edge_controller.vdf` | 8000 | `6575f7d33cb984a7e5fefa5afe090685220b4621380f7e31dbc9d4e163e6355b` |
| `switch_pro_controller.vdf` | 8012 | `829adce8dd4bd35f84afc307d970c2cea9521a92fe580f7d334d66f1db8c3e81` |
| `switch2_pro_controller.vdf` | 8017 | `a1e926d1ff6a9a1b1c1058895ea72c3d2f5000291bfb3b2b79ebec36a47713e3` |
| `switch_joycon_pair_controller.vdf` | 8006 | `e698341749b116d2ab0421590963506229e014f12e49e3d557e4ef0be060217d` |
| `steam_controller_2026.vdf` | 8580 | `4cae2d80b8d6f1aff0ab6f452eccdefae2b3fb53094e4b6f208495b39eeb1202` |
| `steam_deck_controller.vdf` | 8555 | `0dac56d379e543b2d9acd1bd781d0f9c8d0abbbef01b2ba68f7ef65fc3140055` |

`docs/PROJECT_CONTEXT.md` says "10 files" for `Config/SteamInput/*.vdf`; the cache contains
exactly those 10 (1 manifest + 9 controller mappings). Other original input configuration
and assets live outside that directory and are mapped in `analysis/input/input_map.json`
(b07, refined by b19):

- Extracted UE5 loose-pak configs under `PUKEY_GODDESS_SHOT_TRICK/Config/`:
  `DefaultInput.ini` (8,954 B, sets `DefaultPlayerInputClass=/Script/EnhancedInput.EnhancedPlayerInput`,
  `DefaultInputClass=/Script/EnhancedInput.EnhancedInputComponent` and legacy `AxisConfig`),
  `DefaultUINavSettings.ini` (194 B, sets `UINavSettings.EnhancedInputContext` to
  `/Game/Bacchus/Gameplay/Input/IMC_Menu.IMC_Menu`), `DefaultGame.ini` (52,843 B) and
  `DefaultEngine.ini` (31,594 B).
- 31 cooked native Enhanced Input assets: 21 `InputAction`s, 7 `InputMappingContext`s
  (83 mappings), `DA_SteamInputMappings_Player`, `Data_InputConfig_Player` and
  `UINavEnhancedInputActions`.

The extractor `tools/input/extract_steaminput_manifest.py` parses these Valve KeyValues
files deterministically and writes:

- `data/input/steaminput_manifest.json` — derived manifest (19,354 bytes) with source
  hashes, action sets, localisation (13 keys for `english` and `japanese`), configuration
  slot table, controller file metadata, per-controller mappings and canonical bindings.
- `src/input/steaminput_manifest_generated.hpp` — generated C++ constexpr tables consumed
  by the library. Do not hand-edit; rerun the extractor (`--check` verifies freshness).

Confirmed facts from the files:

- 2 action sets: `GameControls` (title key `#Set_Game`, English "Game", 10 actions) and
  `SearchControls` (title key `#Set_Search`, English "Exploration", 11 actions).
- 21 VDF actions total (18 `Button` entries + 3 `StickPadGyro` entries: `Camera`, `Move`,
  `Search_Camera`).
- 25 canonical bindings shared by all 9 controller VDFs. `button_x`, `button_y`,
  `button_back`, L3/R3 clicks and triggers are **not bound** in any shipped VDF.
- Steam Deck and Steam Controller (2026) additionally bind `right_trackpad click ->
  mouse_button LEFT` in both presets; this is not a game action and is recorded as
  `extra_bindings` only.

## 2. Logical actions

Neutral engine-facing actions (`LogicalAction`, 11) map to the VDF actions per set via
`logical_action_for()` / `vdf_action_for()`; the mapping is bijective per set.

| Logical action | GameControls VDF action | SearchControls VDF action | Kind | English label (VDF localisation) |
| --- | --- | --- | --- | --- |
| `Up` | `Up` | `Search_Up` | digital | Up |
| `Down` | `Down` | `Search_Down` | digital | Down |
| `Left` | `Left` | `Search_Left` | digital | Left |
| `Right` | `Right` | `Search_Right` | digital | Right |
| `Confirm` | `Interact` | `Search_Interact` | digital | Interact / Confirm (`#Action_Interact`) |
| `Cancel` | `Back` | `Search_Back` | digital | Back (`#Action_Back`) |
| `Menu` | `Menu` | `Search_Menu` | digital | Menu |
| `TabLeft` | `TabLeft` | `Search_TabLeft` | digital | Previous Tab |
| `TabRight` | `TabRight` | `Search_TabRight` | digital | Next Tab |
| `CameraStick` | `Camera` | `Search_Camera` | analog (stick) | Camera |
| `MoveStick` | — (not in set) | `Move` | analog (stick) | Move |

`VdfAction` enumerates all 21 actions in manifest order and `FrameState::vdf_action_bits`
carries the raw VDF-level bitmask for that frame so consumers can also branch on exact
VDF identifiers.

The shipped controller presets assign the same physical controls in both sets
(25 canonical bindings):

| Physical input (VDF source) | `GameControls` action | `SearchControls` action | Resolved logical action |
| --- | --- | --- | --- |
| `button_a` | `Interact` | `Search_Interact` | `Confirm` |
| `button_b` | `Back` | `Search_Back` | `Cancel` |
| `button_escape` | `Menu` | `Search_Menu` | `Menu` |
| `left_bumper` | `TabLeft` | `Search_TabLeft` | `TabLeft` |
| `right_bumper` | `TabRight` | `Search_TabRight` | `TabRight` |
| `dpad_north` / `dpad_south` / `dpad_west` / `dpad_east` | `Up` / `Down` / `Left` / `Right` | `Search_Up` / `Search_Down` / `Search_Left` / `Search_Right` | `Up` / `Down` / `Left` / `Right` |
| `left_stick` up/down/left/right (dpad mode) | `Up` / `Down` / `Left` / `Right` (digital) | — | `Up` / `Down` / `Left` / `Right` |
| `left_stick` analog (joystick move) | — | `Move` | `MoveStick` |
| `right_stick` analog | `Camera` | `Search_Camera` | `CameraStick` |

The preset group for `GameControls` puts the left stick in a D-pad-style group
(`stick_digital`, gated by `stick_as_dpad_threshold`), while `SearchControls` uses it as an
analog `joystick_move` → `Move`; the right stick is analog `Camera` in both sets.

## 3. Keyboard mapping (host testing)

**These host defaults are not the original game's keyboard layout.** The original
keyboard/gamepad bindings live in the native Enhanced Input assets (for example
`IMC_MainGame`, `IMC_Search`, `IMC_Menu`, `IMC_Common`) and the legacy axis settings in
`DefaultInput.ini`, mapped in `analysis/input/input_map.json`. The host layout below
remains a clean, documented test layout wired through the same virtual-gamepad →
VDF-binding path as real gamepads, so any hardware binding change also applies to
keyboard input.

| Keys | Virtual pad control | GameControls result | SearchControls result |
| --- | --- | --- | --- |
| Arrow Up / Down / Left / Right | D-pad north / south / west / east | `Up` / `Down` / `Left` / `Right` | `Up` / `Down` / `Left` / `Right` |
| `W` `/` `S` `/` `A` `/` `D` | Left stick up / down / left / right (full deflection) | `Up` / `Down` / `Left` / `Right` (stick-as-dpad, threshold 0.5 after deadzone rescale) | `MoveStick` analog axis (+1/−1 per key; opposite keys cancel) |
| `I` `/` `K` `/` `J` `/` `L` | Right stick up / down / left / right | `CameraStick` | `CameraStick` |
| `Enter`, `Space`, `E` | `button_a` | `Confirm` | `Confirm` |
| `Backspace`, `X` | `button_b` | `Cancel` | `Cancel` |
| `Escape`, `M` | `button_escape` | `Menu` | `Menu` |
| `Q`, `PageUp` | `left_bumper` | `TabLeft` | `TabLeft` |
| `R`, `PageDown` | `right_bumper` | `TabRight` | `TabRight` |
| `Tab`, `B C F G H N O P T U V Y Z` | unmapped | — | — |

Total: 37 neutral keys, 23 default bindings, 14 unmapped keys. Custom layouts use
`KeyboardConfig` / `KeyboardBinding{Key, PadControl}`. Host key codes are translated by
`key_from_windows_vk()` (Windows `VK_*`) and `key_from_linux_evdev()` (`KEY_*` codes)
without including platform headers.

## 4. Components and data flow

```text
host / PS4 / scripted backend        RawInputFrame { KeyboardState, GamepadState }
            │  InputBackend::poll()
            ▼
      KeyboardMapper ──► virtual GamepadState ──┐
                                                ├─► merge_gamepad_inputs()
      hardware GamepadState ────────────────────┘   (buttons OR; non-zero hardware
                                                      stick wins per side)
            ▼
      GamepadMapper (radial deadzone + rescale, VDF binding table, dpad threshold)
            ▼
      MappedInput { vdf_action_bits, camera_stick, move_stick }
            ▼
      InputManager (per-frame edges, held_frames, auto-repeat, action-set switch)
            ▼
      FrameState { action_set, frame_index, vdf_action_bits, actions[11] }
```

| File | Role |
| --- | --- |
| `src/input/raw_input.hpp/.cpp` | `Key`, `KeyboardState`, `PadButton`, `Stick`, `GamepadState`, `RawInputFrame`, VK/evdev helpers. `PadButton` bit names match VDF input names (`button_a`, `dpad_north`, …). Stick convention: +x right, +y up, each in [−1, 1]. |
| `src/input/deadzone.hpp/.cpp` | `clamp_stick`, `apply_radial_deadzone`, `apply_trigger_deadzone`. Non-finite values are sanitised to 0. |
| `src/input/actions.hpp/.cpp` | `ActionSetId`, `VdfAction`, `LogicalAction`, metadata lookup and per-set mapping functions. |
| `src/input/mappings.hpp/.cpp` | `InputConfig`, `KeyboardMapper`, `GamepadMapper`, `merge_gamepad_inputs`, `process_stick`. |
| `src/input/input_manager.hpp/.cpp` | `ActionState`, `FrameState`, `InputManager`; `update(raw)` / `update_from(backend)`. |
| `src/input/backend.hpp` | `InputBackend` polling interface. |
| `src/input/scripted_backend.hpp/.cpp` | `ScriptedInputBackend` deterministic frame script (keys, buttons, sticks, idle, loop, reset). |
| `src/input/ps4_pad_hook.hpp/.cpp` | `Ps4PadSample` → `GamepadState` conversion and the isolated `Ps4PadLayout` button mask table (see `docs/input_ps4_hookup.md`). |
| `src/input/ps4_input_core.hpp/.cpp` | Host-testable PS4 backend core: `Ps4PadSource` interface, `Ps4InputBackend` (open/read/close, backoff, reconnect, idle frames), `Ps4InputSession` (backend + `InputManager`, SearchControls switch). No SDK header. |
| `src/input/ps4_input_sce.hpp`, `src/input/ps4_input.cpp` | PS4-only OpenOrbis `<orbis/Pad.h>` source (`scePadInit/Open/ReadState/Read/Close/GetControllerInformation`); selected by `src/input/CMakeLists.txt` only on PS4 targets (`-lScePad`). Host tests compile it against `tests/input/fake_orbis/orbis/Pad.h` + `fake_sce_pad.cpp`. |
| `src/input/ps4_user_service.hpp/.cpp`, `ps4_user_service_sce.hpp/.cpp` | Portable `Ps4UserServiceSource`/`Ps4UserResolver` (initial-user then foreground-user lookup, sentinel rejection, init/terminate ownership) and PS4-only OpenOrbis `<orbis/UserService.h>` source (`-lSceUserService`; host fake in `fake_orbis/orbis/UserService.h` + `fake_sce_user_service.cpp`). |
| `src/input/ps4_input_integration.hpp/.cpp` | `Ps4InputIntegration`: resolves the user id into `Ps4InputBackend::set_user_id()` before pad open, composes `Ps4InputSession`, retries after backoff and feeds idle frames. |
| `src/input/runtime_input.hpp`, `src/input/ps4_runtime_input_sce.hpp/.cpp` | SDK-free `RuntimeInput` hook interface for r11 + PS4-owned `Ps4RuntimeInput`/`make_ps4_runtime_input()` factory (see `docs/input_runtime_hook.md`). |
| `src/input/steaminput_manifest_generated.hpp` | Generated VDF tables (checked by `--check` and unit tests). |
| `src/input/CMakeLists.txt` | Static library target `dg_input` (C++17); `DG_INPUT_BUILD_PS4_SCE_PAD` selects `ps4_input.cpp`, `ps4_user_service_sce.cpp`, `ps4_runtime_input_sce.cpp` on PS4 targets and links `ScePad` + `SceUserService`. |

### Semantics

- **Stick deadzone** (defaults: inner 0.20, outer 0.95): radial. `|raw| <= inner` → 0;
  `inner < |raw| < outer` → direction preserved, magnitude rescaled to
  `(|raw| − inner) / (outer − inner)`; `|raw| >= outer` → unit vector. Raw input is first
  clamped to [−1, 1] per axis. If `outer <= inner`, any magnitude above `inner` becomes a
  unit vector.
- **Stick-as-D-pad threshold** (default 0.50): applied to the **post-deadzone** stick
  axes for `stick_digital` bindings (left stick in `GameControls`). Each axis is tested
  independently, so a diagonal can hold two directions.
- **Trigger deadzone** (default 0.10): `apply_trigger_deadzone` rescales [threshold, 1]
  to [0, 1]. Triggers are not bound in the shipped VDFs; the helper and
  `InputConfig::trigger_deadzone` exist for consumers reading triggers directly.
- **Merging**: keyboard produces a virtual pad only when a bound key is down (so an idle
  keyboard never overrides hardware sticks). Hardware buttons and keyboard buttons are
  OR-ed; a non-zero hardware stick wins over the keyboard stick on that side while the
  hardware pad is connected. Disconnected hardware contributes nothing.
- **Edges**: `ActionState` exposes `held`, `just_pressed`, `just_released`, `repeated`,
  `held_frames` (1-based consecutive held frames; 0 when up), and `x`, `y`, `magnitude`
  for analog stick actions. An analog action is `held` when post-deadzone magnitude > 0.
  `vdf_action_bits` sets analog action bits when the processed stick is non-zero.
- **Auto-repeat** (digital actions only; default delay 12, interval 4): first repeat when
  `held_frames > delay` and `(held_frames − delay − 1) % interval == 0`. Setting either
  `repeat_delay_frames` or `repeat_interval_frames` to 0 disables repeats. The
  `just_pressed` frame never also reports `repeated`.
- **Action-set switching**: `set_action_set()` clears nothing but sets a one-frame
  suppressor if at least one update has occurred. On the next `update()`, results are
  computed for the new set with `just_pressed`/`just_released`/`repeated` forced false and
  `held_frames` restarted at 1 (or 0) from the new held state; subsequent frames compare
  against that new history. Calling `set_action_set()` with the current set is a no-op;
  switching before the first update does not suppress the first frame's edges.
- **`reset()`** clears frame index (back to 0), state and edge history while preserving
  the active action set and configuration.

## 5. Scripted backend

`ScriptedInputBackend` implements `InputBackend` over a queue of `RawInputFrame`s:

- `push_frame`, `push_idle(n)`, `push_keys({...})`, `push_key`, `push_gamepad`,
  `push_button(button, left_stick, right_stick)`, `push_buttons(mask, …)`.
- `poll()` returns frames in order; once exhausted it writes an idle `RawInputFrame` and
  returns `false`. `set_loop(true)` wraps to frame 0 instead. `reset()` rewinds.
- `InputManager::update_from(backend)` returns the `poll()` result while still advancing
  the manager with the returned (possibly idle) frame, so scripts drive the exact same
  edge/repeat logic as hardware.

## 6. Build, test and regeneration

```powershell
# Run Python extractor tests + manifest --check (if cache present) + C++ tests
python tools\input\run_tests.py

# CMake/CTest build (Ninja or any generator)
cmake -S tests/input -B out/cmake-build -G Ninja
cmake --build out/cmake-build
ctest --test-dir out/cmake-build --output-on-failure

# Regenerate derived manifest/header from the original cache
python tools\input\extract_steaminput_manifest.py --check
```

The CMake test project builds `src/input/CMakeLists.txt` as target `dg_input`, links the
`dg_input_tests` executable and registers a CTest entry `dg_input_tests`. The Python
runner uses strict flags (`-std=c++17 -Wall -Wextra -Wpedantic -Werror`) and writes
binaries under `out/` (git-ignored).

## 7. Confirmed vs. assumption / open items

- **Confirmed from original files**: the 2 action sets, 21 action names/kinds, 13×2
  localisation entries, 9 controller files, 25 canonical bindings, trackpad extras, and
  that `button_x/y/back/L3/R3/triggers` are unbound.
- **Host policy, not extracted**: the default keyboard layout, deadzone values, dpad
  threshold, auto-repeat timing, and the `just_pressed`/`repeated` semantics. All are
  configurable via `InputConfig` / `KeyboardConfig`.
- **Assumption**: mapping VDF `button_a` → south/CROSS (`Interact/Confirm`) and
  `button_b` → east/CIRCLE (`Back/Cancel`) follows Steam Input's `controller_ps4` preset
  labels; `ps4_pad_hook.cpp` applies that with the public OpenOrbis bit layout.
- **Confirmed native input evidence (b07, refined by b19)**: the original UE5 build has
  its own Enhanced Input layer outside Steam Input. 31 cooked native assets (21
  `InputAction`s, 7 `InputMappingContext`s with 83 mappings, `DA_SteamInputMappings_Player`,
  `Data_InputConfig_Player`, `UINavEnhancedInputActions`) and the extracted
  `DefaultInput.ini` / `DefaultUINavSettings.ini` / `DefaultGame.ini` / `DefaultEngine.ini`
  are mapped in `analysis/input/input_map.json`. `BP_Player_Search` adds `IMC_Search`
  (priority 1, ignore-held-on-push) and removes it on search exit; `BP_Drinker_Player`
  adds `IMC_MainGame` (priority 0) on game start. `DefaultUINavSettings.ini` sets
  `EnhancedInputContext` to `IMC_Menu`; `IC_UINav` is an unreferenced plugin fallback
  duplicate. `IA_LookGamepad` has no consumer in cooked assets; native
  `InputModifierSmooth` has zero reflected properties (no tunable parameters).
- **Narrowed / remaining native unknowns**: the main-game camera consumer for the
  dual `IMC_MainGame` look mappings is native/engine code not recoverable from cooked
  Blueprints (no PS4 mapping change: right-stick camera is already mapped). Omitted
  modifier/action defaults remain public-UE assumptions; shipping-exe usmap reflection
  confirmed property schemas/enums but not CDO values.
- **Glyphs (b19)**: `DefaultGame.ini` sets `GlyphFont=promptfont_Font` and
  `InputGuideWidgetClass=WB_InteractInputButton`; the PromptFont payload
  (`promptfont.ufont`, 255,836 B, SIL OFL 1.1, 1,339 mapped codepoints) parses as
  TrueType/OpenType, and 13 cooked UI widgets reference `BCS_ButtonGuide*`
  (`BCS_ButtonGuideGlyph.Action` `Menu=0..Back=5`, `DesignPreviewFamily`
  `Keyboard=0, Xbox=1, PlayStation=2, Switch=3`). The default glyph string map and
  selection logic are native/CDO data absent from cooked packages. PS4 keeps its own
  text/SVG prompt labels; never commit original fonts or media.
- **Other unknowns**: rumble, touchpad gestures and gyro (the VDF lists analog actions
  under the `StickPadGyro` action kind, but the shipped bindings only bind sticks to
  them).
- **PS4 toolchain**: the default `Ps4PadLayout` constants match OpenOrbis v0.5.4
  `include/orbis/_types/pad.h:17-35` (c07, asserted in `tests/input/test_ps4_input.cpp`).
  The backend source `src/input/ps4_input.cpp` is host-tested against a fake `<orbis/Pad.h>`
  and compiled/link-smoked for `x86_64-pc-freebsd12-elf` against the OpenOrbis v0.5.4
  sysroot with host clang/LLD; r26 adds `sceUserService` user-id resolution + the
  `RuntimeInput` hook (`docs/input_runtime_hook.md`, `tools/input/check_ps4_input_cross_compile.py`);
  full runtime link and on-console hardware checks remain pending - see
  `docs/input_ps4_hookup.md` and `docs/input_runtime_hook.md`.

## 8. b19 open-question resolution summary

Every item from `analysis/input/input_map.json` → `open_questions_blockers`
(total 11: 5 resolved, 3 narrowed, 1 blocker, 1 Windows-Steam-only blocker, 1 accepted
limitation; 0 open questions). Evidence details and confidence labels are in that JSON.

| id | status | outcome |
| --- | --- | --- |
| `bcs_looksettings_mouse_device_assumption` | resolved | Shipping-exe usmap: `BCS_InputModifier_LookSettings` has one property `Device : EBCS_LookInputDevice` (`Mouse=0`, `Gamepad=1`). `Mouse2D` omits `Device` (delta serialization) → `Mouse`; sibling `Gamepad_Right2D` serializes `Gamepad`. Effective value recorded as `inferred_default`. |
| `ic_uinav_vs_imc_menu_runtime` | resolved | `DefaultUINavSettings.ini` sets `EnhancedInputContext=IMC_Menu`; `UINavSettings` has one context property. `IC_UINav` is a mapping-identical plugin default with 0 references in 3,672 cooked game packages. Runtime UI context is `IMC_Menu`. |
| `menu_action_set_and_layer_semantics` | resolved | `DefaultGame.ini` sets `InGameActionSetName=MenuActionSetName=GameControls`, `SearchActionSetName=SearchControls`; `DA_SteamInputMappings_Player` lists both sets and all 21 actions; 0 `layers` blocks in the manifest and 9 controller VDFs. Native `PushMenuLayer`/`PopMenuLayer` exist but are unused by shipped data. |
| `input_config_ability_tag_binding` | resolved | `Data_InputConfig_Player` serializes only `AbilityInputActions {Bacchus: None}`; `Data_AbilitySet_Player` grants nothing; 0 cooked calls to `FindAbilityInputActionForTag`/`FindNativeInputActionForTag`. Ability-tag input routing is effectively empty/unused in the original build. |
| `docs_stale_input_architecture` | resolved | Sections 1, 3 and 7 updated (configs exist, analog action names corrected, host layout clarified, native evidence recorded) and this section added. |
| `ue_engine_default_modifier_values` | narrowed | Usmap confirms modifier/action property names, types and enums (`EInputAxisSwizzle`, `EDeadZoneType`, `EInputActionValueType`, …). Omitted CDO values remain `engine_default` assumptions because no local UE build/CDO dump exists. Serialized values (`ResponseCurveExponential(2,2,2)`, `Scalar(90,70,1)`) confirmed. |
| `camera_consumer_dual_mappings` | narrowed | 3,672-package cooked JSON scan + 11-asset camera/player Kismet probe: `IA_LookGamepad` has 0 consumers; `InputModifierSmooth` is native with 0 reflected properties/no serialized parameters. `IA_Look` is used by `BP_Player_Search` (`Axis2D` → `AddControllerYawInput`/`AddControllerPitchInput` scaled by `CameraRotationSpeedRate`). `BP_Drinker_Player` adds `IMC_MainGame` at priority 0. Main-game camera consumer is native/engine code outside cooked Blueprints. |
| `glyph_assets_and_selection` | narrowed | `GlyphFont=promptfont_Font`; payload `promptfont.ufont` (255,836 B, sha256 `c406acfe19d2a4f3cf802b3df1dadf12cf581274b6cd4cc5707e8cfe5bfe7117`) parses as PromptFont 1.0 (SIL OFL 1.1, 1,339 mapped codepoints). `BCS_ButtonGuide*` reflection schema and 13 cooked UI widget references located; default glyph strings and selection algorithm are native/CDO data absent from cooked packages. |
| `ps4_sdk_toolchain_hardware_absent` | blocker | No PS4 SDK/toolchain or console hardware in this workspace; PS4 mapping unchanged, host tests only. |
| `steamworks_runtime_not_tested` | blocker (Windows Steam path only) | No Steam runtime execution performed; static config/asset/exe evidence only; does not block PS4. |
| `substring_reference_scan_limitations` | limitation | Raw substring scans corroborated by typed cooked JSON, Kismet exports and usmap reflection for key absences; native function bodies/CDO defaults remain out of scope. |

No PS4 control mapping changed: `analysis/input/ps4_mapping.json` and
`docs/input_ps4_hookup.md` remain authoritative for DualShock 4 bindings and the right-stick
camera policy.
