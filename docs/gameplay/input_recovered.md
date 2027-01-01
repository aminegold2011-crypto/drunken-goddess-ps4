# Recovered input mapping, navigation/repeat rules, pause/hotkeys, and replay semantics (p11)

Status: wave-5 recovery from the original shipping build and cooked data, plus the
project-defined host replay format used for deterministic host tests.

- **Original executable:** `PUKEY_GODDESS_SHOT_TRICK/Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  - 151,393,064 bytes, SHA-256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
  - Addresses below are virtual addresses (VA) with `ImageBase = 0x140000000`; RVA = VA - `0x140000000`.
- **Machine-readable evidence:** `analysis/gameplay/input_recovered.json` (schema `dgps4.input_recovered.v1`).
- **Existing input/replay artifacts cross-checked:** `analysis/input/input_map.json`, `analysis/input/ps4_mapping.json`,
  `analysis/input/cooked_input_assets.json`, `data/config/input_map.json`, `data/config/replay_version.json`,
  `docs/ps4/input_ps4.md`, `docs/replay_format.md`, `docs/gameplay/session_controller.md`.
- **Deterministic test:** `tests/gameplay/test_input_replay_recovered.py` (stdlib only; 368 checks pass).

Confidence labels used in this document and in the JSON:

| Label | Meaning |
|---|---|
| **confirmed_exe** | Instruction bytes / descriptors / strings read directly from the shipping executable. |
| **confirmed_config** | Entry parsed from the shipped `Config/*.ini` (staged by the earlier committed generators). |
| **confirmed_cooked_asset** | Decoded from cooked Enhanced Input / Steam Input VDF assets recorded in `analysis/input/*.json`. |
| **project_defined** | Host-port policy or format chosen by this project; **not** an original game value. |
| **hypothesis** | Plausible runtime behavior awaiting a runtime/decompilation probe. |
| **blocker** | Not yet proven; exact next probe is listed. |

No clean-room timing or placeholder asset is presented as recovered original
behavior. Where the host differs from the original (repeat timing, replay format),
it is explicitly marked **project_defined** with the original values alongside.

---

## 1. Input action map (original assets + config)

### 1.1 Steam Input action sets (gameplay controls)

Source: `Config/SteamInput/game_actions_4150720.vdf` (2,961 B, SHA-256
`008b6a2eb3fdcb00e7524b8034a604c5dd355b1ea40fbb19983433328a1e55b4`) and
`Config/SteamInput/ps4_controller.vdf` (7,989 B, SHA-256
`5cf4468388333de4d2f38412456e804faac6e7d9b9a11ccc03b4cfaf6cf7af17`).
`DefaultGame.ini` lines 440-443 (`/Script/SteamInputBridge.SIB_SteamInputSettings`) bind:

| Key | Value |
|---|---|
| `DefaultActionMappings` | `/Game/Bacchus/Gameplay/Input/DA_SteamInputMappings_Player.DA_SteamInputMappings_Player` |
| `InGameActionSetName` | `GameControls` |
| `MenuActionSetName` | `GameControls` |
| `SearchActionSetName` | `SearchControls` |

Both action sets total **21 actions / 25 bindings per controller** (`confirmed_cooked_asset`):

| Action set | Action | Kind | Logical (VDF) | Controller sources |
|---|---|---|---|---|
| GameControls | `Camera` | StickPadGyro | `CameraStick` | `right_stick` |
| GameControls | `Up` | Button | `Up` | `dpad_north`, `left_stick` |
| GameControls | `Down` | Button | `Down` | `dpad_south`, `left_stick` |
| GameControls | `Left` | Button | `Left` | `dpad_west`, `left_stick` |
| GameControls | `Right` | Button | `Right` | `dpad_east`, `left_stick` |
| GameControls | `Interact` | Button | `Confirm` | `button_a` |
| GameControls | `Back` | Button | `Cancel` | `button_b` |
| GameControls | `Menu` | Button | `Menu` | `button_escape` |
| GameControls | `TabLeft` | Button | `TabLeft` | `left_bumper` |
| GameControls | `TabRight` | Button | `TabRight` | `right_bumper` |
| SearchControls | `Move` | StickPadGyro | `MoveStick` | `left_stick` |
| SearchControls | `Search_Camera` | StickPadGyro | `CameraStick` | `right_stick` |
| SearchControls | `Search_Up` | Button | `Up` | `dpad_north` |
| SearchControls | `Search_Down` | Button | `Down` | `dpad_south` |
| SearchControls | `Search_Left` | Button | `Left` | `dpad_west` |
| SearchControls | `Search_Right` | Button | `Right` | `dpad_east` |
| SearchControls | `Search_Interact` | Button | `Confirm` | `button_a` |
| SearchControls | `Search_Back` | Button | `Cancel` | `button_b` |
| SearchControls | `Search_Menu` | Button | `Menu` | `button_escape` |
| SearchControls | `Search_TabLeft` | Button | `TabLeft` | `left_bumper` |
| SearchControls | `Search_TabRight` | Button | `TabRight` | `right_bumper` |

**Action-set switching:** default is `GameControls`. `SearchControls` is entered in
Search mode; `BP_Player_Search SetUpCommon` adds `IMC_Search` (priority 1,
`bIgnoreAllPressedKeysUntilRelease=true`) and `EndSearch` removes it. `Menu` and
`Search_Menu` both map to `IMC_Menu`/`IMC_Search` native contexts; the menu
widget's logical `Menu` comes from `IA_OpenSettingMenu` (see section 3).

### 1.2 Concrete DS4 mapping (preserves every original VDF action)

The VDF logical controller `controller_ps4` is complete for all 21 actions /25
bindings (source: `analysis/input/ps4_mapping.json`, `data/config/input_map.json`).
PS4 bindings use OpenOrbis `ScePadData.buttons` masks:

| VDF source | DS4 control | OpenOrbis constant | Mask | Logical action(s) | Game action(s) |
|---|---|---|---|---|---|
| `button_a` | Cross | `ORBIS_PAD_BUTTON_CROSS` | `0x00004000` | Confirm | `GameControls.Interact`, `SearchControls.Search_Interact` |
| `button_b` | Circle | `ORBIS_PAD_BUTTON_CIRCLE` | `0x00002000` | Cancel | `GameControls.Back`, `SearchControls.Search_Back` |
| `dpad_north` | D-pad Up | `ORBIS_PAD_BUTTON_UP` | `0x00000010` | Up | `GameControls.Up`, `SearchControls.Search_Up` |
| `dpad_south` | D-pad Down | `ORBIS_PAD_BUTTON_DOWN` | `0x00000040` | Down | `GameControls.Down`, `SearchControls.Search_Down` |
| `dpad_east` | D-pad Right | `ORBIS_PAD_BUTTON_RIGHT` | `0x00000020` | Right | `GameControls.Right`, `SearchControls.Search_Right` |
| `dpad_west` | D-pad Left | `ORBIS_PAD_BUTTON_LEFT` | `0x00000080` | Left | `GameControls.Left`, `SearchControls.Search_Left` |
| `left_bumper` | L1 | `ORBIS_PAD_BUTTON_L1` | `0x00000400` | TabLeft | `GameControls.TabLeft`, `SearchControls.Search_TabLeft` |
| `right_bumper` | R1 | `ORBIS_PAD_BUTTON_R1` | `0x00000800` | TabRight | `GameControls.TabRight`, `SearchControls.Search_TabRight` |
| `button_escape` | Options | `ORBIS_PAD_BUTTON_OPTIONS` | `0x00000008` | Menu | `GameControls.Menu`, `SearchControls.Search_Menu` |
| `left_stick` | Left stick | analog (`leftStick.x/y`, uint8 0..255) | n/a | Up/Down/Left/Right or MoveStick | `GameControls.Up/Down/Left/Right` (digital at 0.5 threshold), `SearchControls.Move` (analog) |
| `right_stick` | Right stick | analog (`rightStick.x/y`, uint8 0..255) | n/a | CameraStick | `GameControls.Camera`, `SearchControls.Search_Camera` |

- **Accepted but unbound (9):** `square`, `triangle`, `l3`, `r3`, `l2`, `r2`,
  `touchpad_click`, `touchpad_surface`, `motion_gyro_accel`. They remain in raw
  input state; no shipped VDF action references them, so no binding is invented.
- **Unavailable on PS4 (1):** `share_ps` (no OpenOrbis button mask; Share is
  reserved by the system).
- Host DS4 read code passes `state.buttons & mask` for the nine buttons and
  normalizes the two analog sticks. Physical console verification is still
  pending hardware (see blockers).

### 1.3 Native Enhanced Input (keyboard/mouse/gamepad UI + gameplay)

Source: cooked `InputAction`/`InputMappingContext` assets in
`analysis/input/input_map.json` (`confirmed_cooked_asset`) and `DefaultInput.ini`
(`confirmed_config`). Total **21 native actions** (13 gameplay + 8 UINavigation)
and **7 mapping contexts / 83 mappings**:

| Mapping context | Mappings | Key bindings (confirmed) |
|---|---|---|
| `IMC_Common` | 20 | LeftMouseButton/Enter/SpaceBar/Gamepad_FaceButton_Bottom → `IA_Common_Next`; W/S/A/D + arrows + D-pad + left stick → `IA_Select_Up/Down/Left/Right`; Mouse2D → `IA_MouseMove` |
| `IMC_MainGame` | 6 | Mouse2D / Gamepad_Right2D → `IA_Look`; FaceButton_Bottom / SpaceBar / Enter → `IA_Interact` |
| `IMC_Search` | 15 | WASD/arrows/Left2D → `IA_Move` (swizzle/negate/deadzone/scalar modifiers); Mouse2D/Right2D → `IA_Look` (deadzone/curve/scalar, `BCS_LookSettings`); FaceButton_Bottom/SpaceBar/Enter/E → `IA_Interact` |
| `IMC_Menu` | 18 | W/S/A/D + D-pad → `IA_MenuUp/Down/Left/Right`; Enter/SpaceBar/FaceButton_Bottom → `IA_MenuSelect`; Escape/Tab/FaceButton_Right → `IA_MenuReturn`; E/RightShoulder → `IA_MenuNext`; Q/LeftShoulder → `IA_MenuPrevious` |
| `IC_UINav` | 18 | Plugin default context (`/UINavigation/Input/IC_UINav`), same 18 menu mappings; game overrides `UINavSettings.EnhancedInputContext` to `IMC_Menu` via `DefaultUINavSettings.ini` |
| `IMC_SettingMenu` | 3 | Escape, O, Gamepad_Special_Right → `IA_OpenSettingMenu` |
| `IMC_Debug` | 3 | Enter (`InputTriggerChordAction` on `IA_ToggleDebugMenu_Hold`) → `IA_ToggleDebugMenu_Trigger`; LeftShift/RightShift (`InputTriggerHold`, threshold 0) → `IA_ToggleDebugMenu_Hold` |

`DefaultInput.ini` (8,954 B, SHA-256
`846ec0925e84ef78b0e1390b87b846c2efa2fd1401c3e84da4890765b107b1cb`) confirms
`DefaultPlayerInputClass=/Script/EnhancedInput.EnhancedPlayerInput` (line 79),
`DefaultInputComponentClass=/Script/EnhancedInput.EnhancedInputComponent` (line 80),
`DefaultViewportMouseCaptureMode=CapturePermanently_IncludingInitialMouseDown`
(line 75), `bShouldFlushPressedKeysOnViewportFocusLost=True` (line 70), and
AxisConfig deadzones of 0.25 for `Gamepad_LeftX/LeftY/RightX/RightY` (lines 9-15).
`DefaultInput.ini` line 2 (`/Script/CommonUI.CommonUISettings`) sets
`CommonButtonAcceptKeyHandling=TriggerClick`.

The 11 VDF logical actions (`Up, Down, Left, Right, Confirm, Cancel, Menu,
TabLeft, TabRight, CameraStick, MoveStick`) are consistent across both action
sets; the 4 native-only logical actions are `ui_common_next`, `ui_menu_select`,
`ui_mouse_move`, `debug_toggle_menu` (15 logical actions in total in
`data/config/input_map.json`). Cross-reference checks in that file all pass
(25 source VDF bindings, 11 DS4 mapped controls, 9 unbound, 1 unavailable).

---

## 2. UI focus/navigation/repeat/timers recovered from the exe

Module: `/Script/UINavigation` (`Plugin: UINavigation`). Two different classes were
recovered and must not be conflated.

### 2.1 `UINavSettings` (global settings/CDO with config overrides)

`confirmed_exe` anchors:

- Z_Construct: `0x144c84f50`; wide name `UINavSettings` at `0x14783a7c0`; class
  storage `0x148af9340`; CDO size `0x118` (280 B); CDO constructor `0x144c88940`.
- 28-entry property link array at `0x147829ec0` (24 declared properties plus 4
  nested helper descriptors for enum/struct fields). Getter `0x144c95ac0`
  (18 direct callers).
- Setters (all `mov byte ptr [rcx+off], 1; ret`; verified instruction bytes):
  `0x14447a470` +0x28, `0x14447a480` +0x29, `0x144b11e80` +0x2a,
  `0x144c842d0` +0x2b, `0x144b80960` +0x2c, `0x144c842e0` +0x34,
  `0x144c842f0` +0x35, `0x144c84300` +0x36, `0x144c84310` +0x37,
  `0x144479170` +0x38, `0x144c84320` +0x39, `0x144c84330` +0x3a.

CDO defaults written by the constructor (`confirmed_exe`):

| Offset | Property | Default | Evidence (constructor bytes) |
|---|---|---|---|
| `0x28` | `bForceNavigation` | `true` | dword `0x1000101` at +0x28 → bytes 01 01 00 01; explicit `mov byte [rdi+0x28],1` |
| `0x29` | `bUseFocusSystemNavigationInputs` | `true` | same dword |
| `0x2a` | `bAllowNavigationWhilePressing` | `false` | same dword |
| `0x2b` | `bSetFocusOnRelease` | `true` | same dword |
| `0x2c` | `bPlayOnNavigatedSoundOnFirstUINavComponent` | `false` | `mov byte [rdi+0x2c],0` |
| `0x30` | `WidgetTransitionInputCooldown` | `0.2` s (`0x3e4ccccd`) | `mov dword [rdi+0x30],0x3e4ccccd` |
| `0x34` | `bStopNextPreviousNavigation` | `true` | dword `0x1000101` at +0x34 |
| `0x35` | `bIgnoreDisabledButton` | `true` | same dword |
| `0x36` | `bReturnOnPress` | `false` | same dword |
| `0x37` | `bRemoveWidgetOnReturn` | `true` | same dword; explicit `mov byte [rdi+0x37],1` |
| `0x38` | `bRemoveActiveWidgetsOnEndPlay` | `true` | `mov word [rdi+0x38],1` |
| `0x39` | `bAllowFocusOnViewportInGameAndUI` | `false` | same word +0x39 = 0 |
| `0x3a` | `bLoadInputIconsAsync` | `false` | `mov byte [rdi+0x3a],0` |
| `0x3c` | `MouseMoveRebindThreshold` | `2.0` (`0x40000000`) | dword |
| `0x40` | `HoldRebindThreshold` | `0.5` (`0x3f000000`) | dword |
| `0x44` | `MouseInputChangeThreshold` | `0.5` (`0x3f000000`) | dword |
| `0x48` | `AnalogInputChangeThreshold` | `0.1` (`0x3dcccccd`) | dword |
| `0x4c` | `MoveMouseToButtonPosition` | raw byte `0` in CDO | `mov byte [rdi+0x4c],0`; overridden by ini to `Position_Center` |
| `0x50`/`0x58` | `MoveMouseToButtonOffset` (two doubles) | `(-1.0, 1.0)` | `0xbff0000000000000` / `0x3ff0000000000000`; overridden by ini to `(X=0,Y=0)` |
| `0x60` | `AllowedWidgetTypesToFocus` | 6-entry array | allocated/copied in constructor |
| `0x70` | `CurrentInputVersion` | `0` | `mov byte [rdi+0x70],0` |
| `0x78` (size `0x50`) | `PlatformConfigData` | empty map-like container | zeroed by constructor; descriptor stride to next property `0xc8` |
| `0xc8` (size `0x28`) | `EnhancedInputContext` | `/UINavigation/Input/IC_UINav.IC_UINav` | FSoftObjectPath built at `0x144c88ae0` |
| `0xf0` (size `0x28`) | `EnhancedInputActions` | `/UINavigation/Input/UINavEnhancedInputActions.UINavEnhancedInputActions` | FSoftObjectPath built at `0x144c88bd4` |

**Config override (`confirmed_config`):** `Config/DefaultUINavSettings.ini`
(194 B, SHA-256 `caaceb01e1b06acef0345d18dd6a331e73b48da835a472bf17ea1627a9a6a817`),
section `[/Script/UINavigation.UINavSettings]`:

- `EnhancedInputContext=/Game/Bacchus/Gameplay/Input/IMC_Menu.IMC_Menu`
  (replaces the plugin default `IC_UINav` at runtime),
- `MoveMouseToButtonPosition=Position_Center`,
- `MoveMouseToButtonOffset=(X=0,Y=0)`.

**Confirmed CDO consumers (`confirmed_exe`):**

| Setting | Consumer evidence |
|---|---|
| `WidgetTransitionInputCooldown` (+0x30, 0.2 s) | `0x144cb10e4`: compares against `[r9+0x30]`; if `> 0` sets `[r13+0xe3]=1` and caches `0.2f` at `[r13+0x128]` (may call `0x144cb2020`) |
| `AnalogInputChangeThreshold` (+0x48, 0.1) | `0x144cadfc0`: loads prior threshold at `0x144cae07c`, compares at `0x144cae0ab` (`comiss [rax+0x48]`, `rax` = CDO from `0x144c95ac0`), calls `0x144cb09f0` with `dl=3` on change |
| `bIgnoreDisabledButton` (+0x35) | read at `0x144c986c3` (`0x144c98690+0x33`) |
| `bUseFocusSystemNavigationInputs` (+0x29) | read at `0x144c9c44f` (`0x144c9c390+0xbf`) and `0x144cb116a` after CDO getter in the cooldown consumer |
| `bLoadInputIconsAsync` (+0x3a) | checked in functions around `0x144ca1320` and `0x144ca42ab`; `0x144ca42ab` also compares `[rax+0x378]` with 3 |
| `CurrentInputVersion` (+0x70) | read at `0x144ca5149` |

### 2.2 `UINavPCComponent` (per-player input component and repeat timers)

`confirmed_exe` anchors:

- Z_Construct `0x144c84a90`–`0x144c84b71`; wide name `UINavPCComponent` at
  `0x147839e00`; module `/Script/UINavigation` at `0x147825b68`; CDO size `0x430`
  (1,072 B); 33-entry property link array at `0x147830ec0`; CDO constructor
  `0x144ca7090`–`0x144ca8bcb`; chain-repeat tick block `0x144cb37a9`–`0x144cb3993`.
- Setters: `0x144c86b30` (+0x379), `0x144c86b40` (+0x37a), `0x144c84b80` (+0x384),
  `0x144c86b50` (+0x398), `0x144c82600` (+0x3a0).

CDO defaults (`confirmed_exe`):

| Offset | Property | Default | Constructor bytes |
|---|---|---|---|
| `0x378` | `CurrentInputType` | `2` | `mov word [rbx+0x378],0x102` → +0x378=2, +0x379=1 |
| `0x379` | `bUseAnalogDirectionalInput` | `true` | same word |
| `0x37a` | `bChainNavigation` | `true` | `mov byte [rbx+0x37a],1` |
| `0x37c` | `InputHeldWaitTime` | `0.5` s (`0x3f000000`) | `mov dword [rbx+0x37c],0x3f000000` |
| `0x380` | `NavigationChainFrequency` | `0.15` s (`0x3e19999a`) | `mov dword [rbx+0x380],0x3e19999a` |
| `0x384` | `UseThumbstickAsMouse` | `false` | `mov byte [rbx+0x384],0` |
| `0x388` | `ThumbstickCursorSensitivity` | `10.0` (`0x41200000`) | dword |
| `0x38c` | `ThumbstickCursorDeadzone` | `0.1` (`0x3dcccccd`) | dword |
| `0x390` | `ThumbstickCursorCurve` | curve object initialized later | `mov [rbx+0x390],rax` at `0x144ca8b32` |
| `0x398` | `bScrollWithRightThumbstick` | `true` | `mov byte [rbx+0x398],1` |
| `0x39c` | `RightThumbstickScrollDeadzone` | `0.1` (`0x3dcccccd`) | dword |
| `0x3a0` | `AutoHideMouse` | `false` | `mov byte [rbx+0x3a0],0` |
| `0x3a4` | `RightThumbstickScrollSensitivity` | `20.0` (`0x41a00000`) | dword |
| `0x3a8` | `RebindThreshold` | `0.5` (`0x3f000000`) | dword |

**Chain repeat algorithm (`confirmed_exe`, tick `0x144cb37a9`–`0x144cb3993`)**

- Gate: `cmp byte ptr [r14+0x37a], r15b; je exit` — if `bChainNavigation` is 0,
  no chain repeat.
- State byte at `[r14+0x110]`; timer `float` at `[r14+0x124]`; direction byte at
  `[r14+0x120]`; per-frame delta in `xmm7` (xmm1 on entry).
- **State 1 (waiting for initial hold):** branch at `0x144cb3831` adds `dt` to
  `[r14+0x124]`, compares with `InputHeldWaitTime` (`[r14+0x37c]`, 0.5 s). Once
  `timer >= 0.5`, calls `0x144cb06f0(rcx=r14, edx=direction, r8d=0)`, subtracts
  `[r14+0x37c]` from the timer (`0x144cb386c`), and sets state `2` at
  `0x144cb3875`. Loop back to state 1 is not explicit inside this block.
- **State 2 (repeating):** branch at `0x144cb37eb` adds `dt` to `[r14+0x124]`,
  compares with `NavigationChainFrequency` (`[r14+0x380]`, 0.15 s). Once
  `timer >= 0.15`, calls `0x144cb06f0(r14, direction, 0)`, subtracts
  `[r14+0x380]` from the timer (`0x144cb3826`). It stays in state 2.
- **First repeat delay = 0.5 s, subsequent repeats = every 0.15 s** (per chain),
  provided `bChainNavigation=true`. States other than 1 or 2 exit the repeat block.
- The same tick after `0x144cb3886` processes thumbstick-as-mouse cursor:
  reads double 2D vector at `[r14+0x100]`, computes length with sqrt (`0x144cb3963`),
  clamps, compares against `ThumbstickCursorDeadzone` at `[r14+0x38c]`, and uses
  `ThumbstickCursorCurve` pointer `[r14+0x390]`; it also compares raw cursor
  against constant zero and updates cursor state.

### 2.3 Host navigation/repeat policy (project_defined)

`src/input` / `data/config/input_map.json` implement the earlier host policy:
`repeat_delay_frames=12`, `repeat_interval_frames=4` at 60 Hz (= 0.2 s / 0.0667 s),
disabled when either value is 0, with an edge-triggered `just_pressed`/`just_released`
byte. This is **project_defined host policy**, not original UINavigation timing.
The original timing recovered above is **0.5 s initial wait and 0.15 s repeat
frequency**; migrating host menu/navigation consumers to those values (or exposing
them as seconds-based configuration) is a follow-up outside p11's read-only input
scope. Both sets are kept in `analysis/gameplay/input_recovered.json` so no clean-room
number is mistaken for a recovered one.

---

## 3. Pause, game menu, and hotkeys

### 3.1 Confirmed config/cooked evidence

`Config/DefaultGame.ini` section `/Script/Bacchus.BCS_DeveloperSettings_UserSettings`:

| Line | Key | Value |
|---|---|---|
| 524 | `SettingMenuWidgetClass` | `/Game/Bacchus/Art/UI/Setting/WB_Setting.WB_Setting_C` |
| 525 | `GameMenuWidgetClass` | `/Game/Bacchus/Art/UI/GameMenu/WB_GameMenu.WB_GameMenu_C` |
| 528 | `OpenSettingMenuAction` | `/Game/Bacchus/Gameplay/Input/IA_OpenSettingMenu.IA_OpenSettingMenu` |
| 529 | `OpenSettingMenuMappingContext` | `/Game/Bacchus/Gameplay/Input/IMC_SettingMenu.IMC_SettingMenu` |
| 530 | `OpenSettingMenuMappingPriority` | `-10` |
| 531 | `DebugMappingContext` | `/Game/Bacchus/Gameplay/Input/IMC_Debug.IMC_Debug` |
| 532 | `DebugMappingPriority` | `100` |

- **Open/pause menu hotkey:** `IA_OpenSettingMenu` in `IMC_SettingMenu`:
  keyboard `Escape` and `O`, gamepad `Gamepad_Special_Right` (3 mappings,
  `confirmed_cooked_asset`). On DS4, `Menu`/`Search_Menu` is `button_escape` →
  **Options** (`ORBIS_PAD_BUTTON_OPTIONS = 0x00000008`).
- **Debug hotkey:** `IMC_Debug` (priority 100) at `IMC_Debug` context:
  `IA_ToggleDebugMenu_Trigger` is `Enter` with `InputTriggerChordAction` on
  `IA_ToggleDebugMenu_Hold`; hold keys are `LeftShift` / `RightShift` with
  `InputTriggerHold` threshold 0.
- **Menus/UI widgets:** `WB_GameMenu` (native parent class `BCS_GameMenuWidget`),
  `WB_Setting`; boot config also names `BCS_GameMenuOpenButton` and
  `BCS_GameMenuSoulButton` (`analysis/gameplay/classes.json`). The menu widget
  runs `CS_Battle_Pose`; the game menu is opened/closed via
  `BCS_ChobiCommand_EnableGameMenu` / `DisableGameMenu`.
- **State gating:** `bBlocksGameMenu=true` on `DrawCard` and `Cheer` states only
  (`analysis/gameplay/state_machine.json`); `BCS_UserSettingsSubsystem` exposes
  `OpenSettingMenu` / `RunSettingMenuScript`.
- **Focus loss:** `Config/DefaultEngine.ini` line 81 sets
  `bPauseOnLossOfFocus=False`; `DefaultInput.ini` line 70 flushes pressed keys on
  viewport focus loss.

### 3.2 Hypothesis

- `IA_OpenSettingMenu` is the pause/menu open action and its handler routes to
  the game/setting menu widgets; `OpenSettingMenuMappingPriority=-10` lets the
  setting-menu context be overridden by higher-priority contexts (e.g. debug at
  100), and the menu blocks gameplay entry in `DrawCard`/`Cheer`.
- Opening the menu pauses gameplay (menu widgets + `CS_Battle_Pose` suggest a
  paused phase) but this is **not** proven by a located `SetGamePaused` call.
- Host `docs/gameplay/session_controller.md` treats `kPause` (Escape/Options) as
  a pause edge and records `menu_blocked` when `bBlocksGameMenu` is active; this
  is the host implementation policy pending the native handler.

### 3.3 Blocker: native pause handler location

Exact native function/subsystem that consumes `IA_OpenSettingMenu` and calls
`SetGamePaused`/opens `WB_GameMenu` has **not been located** in the stripped exe.
Address strings and the config/asset binding above are confirmed, but no
`SetGamePaused` xref or `BCS_UserSettingsSubsystem::OpenSettingMenu` body has
been matched to this action yet. Next probe: xref the
`BCS_DeveloperSettings_UserSettings` CDO field offsets for
`OpenSettingMenuAction`/`OpenSettingMenuMappingContext`, find the
`IA_OpenSettingMenu` asset reference in the cooked script objects, decompile the
EnhancedInput binding callback, or runtime-probe OnStartGamePhase/OpenSettingMenu
with a debugger breakpoint on `UReplaySubsystem`-independent pause APIs. This
blocker is labelled as such in `analysis/gameplay/input_recovered.json` and in
the task report; it is not hidden.

---

## 4. Replay format and version semantics

Two distinct things must not be conflated:

### 4.1 Original UE 5.8 replay engine (present in exe, game use unproven)

The shipping executable contains generic Unreal Engine network-replay/streaming
classes and config strings (`confirmed_exe_strings`):

| Symbol | Anchors (ASCII/UTF-16 string file offsets recorded as VAs in JSON) |
|---|---|
| `UReplaySubsystem` | UTF-16LE `0x14708dcb2`, `0x1470a41a0` |
| `NetworkReplayStreaming` | ASCII `0x146c95239`, `0x1470860f0`, `0x14752d461`, `0x14752e64c` |
| `LocalFileNetworkReplayStreaming` | ASCII `0x146c95230`, `0x14752d458` |
| `NullNetworkReplayStreaming` | UTF-16LE `0x14752c478` |
| `DemoNetDriver` | ASCII `0x1469640d8`, `0x146eb9179` |
| `ReplayStreamerOverride=` | `0x147086588` |
| `ReplayStreamerDemoPath=` | `0x1470865b8` |
| `DemoFriendlyName=` | `0x1470865e8` |
| `Demos/` | `0x14752c9b8` |
| `NetworkVersion` / `DemoFileLastOffset` | `0x14752c6e0` / `0x14752c700` |

**Game-use search result:** no game-specific replay asset, replay config section,
replay menu action, or replay package reference was found in the shipped
`Config/*.ini`, the 21 VDF/21 native input actions, `analysis/gameplay/boot_sequence.json`
(0 `Replay` mentions), or save/settings schemas. These are engine/plugin classes
shipped with UE 5.8; the original game is **not observed** to expose a replay
feature. Do not claim a recovered original replay feature from these strings.
Confidence: confirmed_exe_strings / no_evidence_of_game_use.

### 4.2 Host deterministic replay format `DGRP v1` (project_defined)

Because the host needs deterministic replay for tests, this project defines its
own format, documented in `docs/replay_format.md` and specified in
`data/config/replay_version.json` (schema `dg.config.replay_version/1`,
generated by `tools/assets/compile_config_data.py`). It is **not** an original
game format.

- **Format version:** `format_version=1`; binary magic `DGRP` (4 bytes) + version
  `u16` = 1 + reserved `u16` must be 0.
- **Header (18 fields, little-endian):** `magic, format_version, reserved, scenario
  (u16 length + ASCII), fixed_dt (f64), max_fixed_steps_per_frame (u32), max_frame_dt
  (f64), stop_on_empty_stack (u8), input (4×f32 deadzones/threshold + u32
  repeat_delay_frames + u32 repeat_interval_frames), expected_trace_hash (u16 length
  + ASCII), frame_count (u32), body_size (u32), body_crc32 (u32)`.
- **Frame record:** `t_ns (u64), real_dt (f64), flags (u8; paused bit), event_count
  (u16)`, then `event_count` events.
- **Event kinds (dense ids 1..5):**

| id | Enum | JSON kind | Binary payload |
|---|---|---|---|
| 1 | `RawKeyboard` | `keyboard` | `u64 bits` |
| 2 | `RawGamepad` | `gamepad` | `u32 buttons`, `f32 lx,ly,rx,ry,lt,rt`, `u8 connected` |
| 3 | `ActionSet` | `action_set` | `u8 action_set` (0=GameControls, 1=SearchControls) |
| 4 | `LogicalAction` | `logical` | `u8 logical_action, u8 action_set, u8 flags (held=1, just_pressed=2, just_released=4, repeated=8), u32 held_frames, f32 x, f32 y, f32 magnitude` |
| 5 | `CoreEvent` | `core_event` | `u32 type (>=1), u8 payload_size (0..32), payload bytes` |

- **Body CRC-32:** standard CRC-32 (polynomial `0xEDB88320`) over body bytes only.
- **End marker:** 8 bytes `DGRPEND\0` (`44475250454e4400`). Any trailing bytes
  after the end marker are rejected.
- **JSON encoding:** root `{format:"dg-replay", version:1, scenario, config,
  expected_trace_hash, frames}` (6 keys; duplicate/extra/missing keys rejected).
  Event fields as in `data/config/replay_version.json`.
- **Trace / hash:** canonical ASCII trace lines `HDR`, `FB`, `IN`, `LOG`, `EVT`,
  `TXN`, `RND`, `FE`, `END`; `expected_trace_hash` is empty (accept any) or 64
  lowercase hex chars (SHA-256 over canonical trace text including the final
  newline). A tampered scenario with a non-empty hash fails with exit 1 and
  `hash_match=no`, even though the run still executes.
- **Version semantics:** any format/version other than 1 is rejected by the codec
  (`unsupported version`), the reserved header field must be 0, and CLI usage
  errors exit 2 while malformed/hash-mismatched replays exit 1.
- **Limits:** 1,000,000 frames; 4,096 events per frame; scenario length <= 128;
  core-event payload <= 32 bytes.
- **Host defaults in header:** `repeat_delay_frames=12`,
  `repeat_interval_frames=4`, `stick_deadzone=0.2`, `stick_outer_deadzone=0.95`,
  `stick_as_dpad_threshold=0.5`, `trigger_deadzone=0.1` (same project-defined host
  values as `src/input/mappings.hpp`).
- **Golden replay:** `tests/replay/golden/boot_flow.replay.json` — 132
  frames, 116 events (logical 68, keyboard 43, gamepad 3, action_set 2, core_event
  0), expected trace hash
  `c98739e891b8a8738a7ab12618994b55dc4751f6d2c97bcf9c4e6e7f14c12d07` (regenerated
  by fix01 for the user-gated fresh-profile boot flow; replaced the former
  `placeholder_demo` scenario in p90).

The original engine's replay infrastructure has no observed game binding; the
DGRP v1 format is the only replay format consumed by host code/tests. Neither is
misrepresented as the other.

---

## 5. Deterministic verification

Commands executed on this Windows host (Python 3.13, MinGW GNU 14.2.0, Ninja):

```powershell
# standalone replay CLI + tests (no root build needed)
cmake -S tests/replay -B build/replay-p11 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/c++.exe
cmake --build build/replay-p11 --parallel 8
ctest --test-dir build/replay-p11 --output-on-failure
python tests/gameplay/test_input_replay_recovered.py --cli build/replay-p11/dg_replay_build/dg_replay.exe
```

Observed results:

- `ctest`: **5/5 passed** in 0.48 s (`dg_replay_tests`, `dg_replay_cli_e2e`,
  `dg_regression_tests`, `dg_regression_runner_verify`, `dg_regression_cli_e2e`).
- `test_input_replay_recovered.py`: **PASS: 368 checks** covering:
  - provenance hashes (shipping exe size/SHA-256, four staged configs, Steam VDF
    hashes, committed analysis artifacts, `data/config/replay_version.json`);
  - full action-set/DS4 table equality (2 sets, 21 actions, 25 bindings, 11 DS4
    mapped controls with OpenOrbis constants/masks, 9 unbound, 1 unavailable);
  - native Enhanced Input counts (21 actions / 13 gameplay + 8 UINavigation, 7
    contexts / 83 mappings), `IMC_SettingMenu` and `IMC_Debug` specifics,
    `DefaultUINavSettings.ini` overrides, `DefaultGame.ini` lines 440-443 and
    524-532;
  - recovered `UINavSettings` 0x118 size / 28 descriptors / defaults 0x28..0x70 /
    config overrides / plugin soft paths, `UINavPCComponent` 0x430 size / 33
    descriptors / defaults 0x378..0x3a8 / chain repeat offsets and timers;
  - CDO consumer anchors and host-policy separation;
  - pause/hotkeys config lines, DS4 Options mapping, debug chord, `WB_GameMenu`
    blocked states, blocker label;
  - UE replay engine class/string anchors and no-game-use status;
  - DGRP v1 spec (5 event kinds, 18 header fields, 6 JSON root keys, limits,
    golden counts/hash, input defaults);
  - real CLI run: record binary + JSON, recorded JSON equals golden, independent
    binary parser verification (version/reserved/header/132 frames/116 events by
    kind/CRC-32/end marker), replay both encodings, replayed trace byte-equal to
    recorded trace, `inspect`, custom scenario, synthetic all-5-event-kind JSON
    with core_event trace line;
  - negatives: binary version=2, body CRC flip, end-marker flip, reserved != 0,
    JSON version=2, unknown/extra/missing root key, missing event kind, core_event
    type 0, tampered scenario hash mismatch, wrong `--expect-hash`, unknown CLI
    command (exit 2) — all expected exit codes and diagnostics observed.

---

## 6. Open blockers / follow-ups

| Id | Status | Detail | Next probe |
|---|---|---|---|
| `native_pause_handler` | **blocker** | Config (`BCS_DeveloperSettings_UserSettings` lines 528-532), `IMC_SettingMenu`, and `WB_GameMenu`/`BCS_GameMenuWidget` are confirmed; the exact native handler that consumes `IA_OpenSettingMenu` and pauses/sets game menu is not yet located. | Xref `BCS_DeveloperSettings_UserSettings.OpenSettingMenuAction` field and the `IA_OpenSettingMenu` asset reference; decompile the EnhancedInput binding callback; runtime-probe menu open. |
| `original_repeat_timing_in_host_consumers` | follow-up | Host `InputManager` uses 12/4 frames (0.2/0.0667 s); original `UINavPCComponent` uses 0.5 s then 0.15 s. | Migrate host menu/navigation consumers to recovered timings or make them configurable (UI/navigation task). |
| `ps4_hardware_pad_verification` | **blocker** (hardware) | DS4 map compiles against OpenOrbis masks and passes host tests, but no PS4 hardware/SDK run was performed in p11. | Build/run pad sampler in PS4 CI/hardware and confirm OpenOrbis masks/buttons. |
| `move_mouse_enum_0_name` | minor open | `MoveMouseToButtonPosition` raw CDO byte 0; ini overrides to `Position_Center`, so enum value 0 name is inferred, not proven. | Dump enum values from usmap/runtime. |

No unchecked checklist items; all work above is complete or listed as an explicit
blocker/follow-up.
