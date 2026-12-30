# p46 — Input, navigation, pause/hotkey and replay dossier

Independent native reverse-engineering dossier for task **p46** (agent-47),
cross-checked with peer task **p11** (agent-45). Machine-readable evidence is in
`analysis/rev/input_functions.json` (28 function entries, 132497 bytes) and
`analysis/rev/input_vectors.json` (fixtures plus DGRP v1 vectors, 26099 bytes).

- Original exe: `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, 151,393,064 bytes,
  sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
  ImageBase `0x140000000`. Never committed.
- Tooling: Ghidra 12.2 PUBLIC 20261016 headless `-noanalysis` (p01
  `DecompileTargets.java`), Temurin JDK 25.0.5.1+2, Python 3.12.10; host replay
  built with CMake 3.31.6/Ninja and MinGW-w64 g++ 14.2.0.
- Confidence labels used throughout: `confirmed_exe`,
  `confirmed_config_and_cooked`, `confirmed_exe_and_config`, `project_defined`,
  `blocker`.

## Native input action map

Source of truth: cooked Enhanced Input assets / config summarized in
`analysis/input/input_map.json` (701169 B, sha256
`26189d1c3826cfc3be2b68d73a665d7c35c1a612a118febadc18308883485add`).

- 31 cooked input assets: 21 `InputAction`, 7 `InputMappingContext`,
  1 `BCS_InputConfig`, 1 `SIB_SteamInputActionMappings`,
  1 `UINavEnhancedInputActions`.
- 21 native actions: 13 gameplay (`IA_Common_Next`, `IA_Interact`, `IA_Look`,
  `IA_LookGamepad`, `IA_MouseMove`, `IA_Move`, `IA_OpenSettingMenu`,
  `IA_Select_Up/Down/Left/Right`, `IA_ToggleDebugMenu_Hold/Trigger`) and
  8 UINav (`IA_MenuUp/Down/Left/Right`, `IA_MenuSelect`, `IA_MenuReturn`,
  `IA_MenuNext`, `IA_MenuPrevious`).
- 7 contexts and 83 mappings: `IMC_Common` 20, `IMC_MainGame` 6, `IMC_Search`
  15, `IMC_Menu` 18, `IC_UINav` 18, `IMC_SettingMenu` 3, `IMC_Debug` 3.
- `IC_UINav` (2089 B, sha256
  `c142f5238b1a832cbe7610d821bdcf51d6dd1ef66eb9903cd8c815252c453056`) and
  `IMC_Menu` (2107 B, sha256
  `31120ab251adcf7f52355f7147c36a43db7cf02966082050954d1deb619d839f`) have
  identical mappings: W/S/A/D, Enter/SpaceBar, Escape/Tab, E, Q, D-pad,
  FaceButton_Bottom/Right, Right/LeftShoulder.
- `IMC_SettingMenu` (949 B, sha256
  `b031ca56602b706b9383f5e3cc9d382120e4aebd07eb1fcb6d7462a44cf08456`) maps
  Escape, `Gamepad_Special_Right` and O to `IA_OpenSettingMenu` (716 B, sha256
  `63b246d8495966a3535c97eeb6d1ac8cc465de7a7ed7c7ed5bcf236dea114dee`), which
  serializes `bTriggerWhenPaused=true`, `bConsumeInput=false`, Boolean value.
- All 8 UINav actions serialize `bTriggerWhenPaused=true`, `bConsumeInput=false`
  and an `InputTriggerDown`; `IA_ToggleDebugMenu_Hold/Trigger` also serialize
  `bTriggerWhenPaused=true`. Other gameplay actions leave the properties
  unserialized (`None` = engine default).
- `IMC_Debug`: Enter -> `IA_ToggleDebugMenu_Trigger` with
  `InputTriggerChordAction(ChordAction=IA_ToggleDebugMenu_Hold)` +
  `InputTriggerPressed`; LeftShift/RightShift -> `IA_ToggleDebugMenu_Hold` with
  `InputTriggerHold(HoldTimeThreshold=0.0)`.
- `IMC_Common` maps LMB/Enter/SpaceBar/FaceButton_Bottom to `IA_Common_Next`
  (`InputTriggerDown`), WASD/arrows/left stick directions to `IA_Select_*`, and
  `Mouse2D` to `IA_MouseMove`.

Config evidence (`Config/DefaultGame.ini`, 52843 B, sha256
`186f5735ab6892844c82bda744f793a1d50d4d580d67b4abb608069d704d1881`), section
`/Script/Bacchus.BCS_DeveloperSettings_UserSettings`:

- line 528 `OpenSettingMenuAction=/Game/Bacchus/Gameplay/Input/IA_OpenSettingMenu.IA_OpenSettingMenu`
- line 529 `OpenSettingMenuMappingContext=/Game/Bacchus/Gameplay/Input/IMC_SettingMenu.IMC_SettingMenu`
- line 530 `OpenSettingMenuMappingPriority=-10`
- line 531 `DebugMappingContext=/Game/Bacchus/Gameplay/Input/IMC_Debug.IMC_Debug`
- line 532 `DebugMappingPriority=100`

`Config/DefaultInput.ini` (8954 B, sha256
`846ec0925e84ef78b0e1390b87b846c2efa2fd1401c3e84da4890765b107b1cb`) sets
`DefaultPlayerInputClass=/Script/EnhancedInput.EnhancedPlayerInput`,
`DefaultInputComponentClass=/Script/EnhancedInput.EnhancedInputComponent`,
`bUseMouseForTouch=false`, `DefaultTouchInterface=None`.
`Config/DefaultUINavSettings.ini` (194 B, sha256
`caaceb01e1b06acef0345d18dd6a331e73b48da835a472bf17ea1627a9a6a817`) sets
`EnhancedInputContext=/Game/Bacchus/Gameplay/Input/IMC_Menu.IMC_Menu`,
`MoveMouseToButtonPosition=Position_Center`, `MoveMouseToButtonOffset=(X=0,Y=0)`.

## UINav navigation and repeat semantics

Native defaults come from the CDO constructors, not from assumptions:

- `UINavSettings` ctor `0x144c88940` (class size `0x118`, 28 property
  descriptors `0x147829ec0`; CDO getter `0x144c95ac0` returns
  `FUN_144c84f50(0)+0x118`): `+0x28` u32 `0x01000101` -> bForceNavigation=true,
  bUseFocusSystemNavigationInputs=true, bAllowNavigationWhilePressing=false,
  bSetFocusOnRelease=true; `+0x2c=0`; `+0x30=0x3e4ccccd` (0.2 s
  WidgetTransitionInputCooldown); `+0x34` u32 `0x01000101` ->
  bStopNextPreviousNavigation=true, bIgnoreDisabledButton=true,
  bReturnOnPress=false, bRemoveWidgetOnReturn=true; `+0x38` u16 1; `+0x3a`
  bLoadInputIconsAsync=false; `+0x3c=0x40000000` (2.0);
  `+0x40=0x3f000000` (0.5); `+0x44=0x3f000000` (0.5);
  `+0x48=0x3dcccccd` (0.1 AnalogInputChangeThreshold); `+0x4c=0` enum;
  `+0x50` f64 -1.0, `+0x58` f64 1.0; `+0x60` TArray of 6 FNames; `+0x70=0`.
- `UINavPCComponent` ctor `0x144ca7090` (class size `0x430`, 33 descriptors
  `0x147830ec0`): `+0x378` word `0x0102` (CurrentInputType=2,
  bUseAnalogDirectionalInput=true); `+0x37a=1` bChainNavigation;
  `+0x37c=0x3f000000` InputHeldWaitTime = 0.5 s; `+0x380=0x3e19999a`
  NavigationChainFrequency = 0.15000000596046448 s; `+0x384=0`;
  `+0x388=0x41200000` (10.0); `+0x38c=0x3dcccccd` (0.1); `+0x398=1`
  bScrollWithRightThumbstick; `+0x39c=0x3dcccccd` (0.1);
  `+0x3a0=0`; `+0x3a4=0x41a00000` (20.0); `+0x3a8=0x3f000000` (0.5).

`UINavPCComponent::Tick` (`0x144cb3780`) chain-navigation block (gated by
`*(u8*)(this+0x37a)`), exact semantics:

- State at `+0x110`: 0 idle, 1 initial hold wait, 2 chain repeat; direction/action
  byte at `+0x120`; float32 timer at `+0x124`; cooldown timer at `+0x128`.
- State 1: `timer = f32(timer + dt)`; when `timer >= 0.5f`: fire
  `FUN_144cb06f0(this, byte@0x120, 0)`, `timer = f32(timer - 0.5f)`, state=2.
- State 2: `timer = f32(timer + dt)`; when `timer >= 0.15f`: fire
  `FUN_144cb06f0(this, byte@0x120, 0)`, `timer = f32(timer - 0.15f)`, stay 2.
- Remainder subtraction, comparisons and arithmetic are IEEE-754 float32.
- `FUN_144cb0b00` reads `UINavSettings+0x30` (0.2 cooldown); if >0 it sets
  `this+0xe3=1` and caches `0.2f` at `+0x128`. `FUN_144cadff0` reads
  `UINavSettings+0x48` (0.1 analog threshold) and calls
  `FUN_144cb09f0(this,3,1)` when changed; it also consumes `+0x398`, `+0x39c`
  and `+0x3a4` (20.0 scroll sensitivity).

Float32 fixtures (all recomputed independently with Python `struct` in the
verifier) use dt = 1/60 (`0x3c888889`), 0.02, 0.01, 1/30, 0.05, 0.5 and 0.15:

| dt (f32 hex) | ticks | fires | final state | final timer | fires sha256 |
|---|---:|---:|---:|---|---|
| 1/60 (`0x3c888889`) | 120 | 11 | 2 | `0x34400000` | `694fcc3f9345993dc5aa2c2b8d5f7aa8ecaf11e15da14da5b71b2182fd9cf610` |
| 0.02 (`0x3ca3d70a`) | 120 | 13 | 2 | `0x3dccccb0` | `7327bf2fe4ab590a0c134049bf65dcbc3b4716ce1de24d5d69cfb74a8db3cf40` |
| 0.01 (`0x3c23d70a`) | 120 | 5 | 2 | `0x3dccccb2` | `94c3e45ee06b9056c08dc2a80c51518e1003f7a00a8d0114b889b047a10ac9a8` |
| 1/30 (`0x3d088889`) | 120 | 24 | 2 | `0x3d4ccccd` | `14c5aba5966bc8914375295e28a51abee75b02501e33e5175ec84d42fabc6e6c` |
| 0.05 (`0x3d4ccccd`) | 40 | 11 | 2 | `0x33800000` | `54ab4ad60e856831e66c862e194f00090cab27c2222613e5526c7a62e237fe3c` |
| 0.5 (`0x3f000000`) | 12 | 12 | 2 | `0x40766664` | `b65f698560ddb578de6274d96b09dbd6d1180f38b18f18c647a5e9797bc793e0` |
| 0.15 (`0x3e19999a`) | 30 | 27 | 2 | `0x3dccccd0` | `96ec19b953d9e0b2bbe220371d97a1dd4120a3a9f7e78909c479cd3f902771f3` |

**Host mismatch (confirmed):** the existing host `InputManager` repeats after
`repeat_delay_frames=12` / `repeat_interval_frames=4` (0.2 s / 0.0667 s at
60 Hz), faster than the native 0.5 s / 0.15 s. Host defaults in
`data/config/input_map.json` (`input_config_defaults`: stick_deadzone 0.2,
stick_outer_deadzone 0.95, stick_as_dpad_threshold 0.5, trigger_deadzone 0.1)
agree with typical thumbstick thresholds but the repeat constants need a
seconds-based migration (follow-up, outside p46's artifacts).

## Pause and menu hotkey chain

Native chain (all `confirmed_exe` unless noted):

- **OpenSettingMenu exec thunk** `0x144d36040` (getter `0x144d2e9e0`, metadata
  `0x14874e338`, name `0x14792a1d8`, table `0x1479346d0`) unmarshals the
  subsystem object + two params and tail-calls body `0x144dc0e80`.
- **OpenSettingMenu body `0x144dc0e80`**: gates `FUN_144de52f0()` and
  `FUN_144de5330(self)`; returns existing `softptr(self+0x78)` if valid; checks
  reopen cooldown at `+0xa0` against QPC scale; requires a local player
  controller whose vtable `+0x7c8` succeeds; builds the setting widget from
  class `FUN_144db6930()+0x218` (`FUN_143dc77f0`); stores widget at `+0x78`,
  clears `+0x90`; if `param_3 != 0 && FUN_14288de20(pc)==0` sets `+0xa8 =
  FUN_14289b5d0(pc,1)`; checks whether widget class equals `FUN_144c83940(0)`;
  captures `nav_obj = FUN_144d61b70(pc)` and old focus from `+200`/`+0xc0`,
  clearing it through `FUN_144cb2700` if `FUN_144dbfb50` fails; sets `+0xa9`
  when no prior focus; non-UINav widgets fall back to `FUN_143dc5110(widget,100)`;
  otherwise focuses via `FUN_144cad970(nav_obj, uinav_widget, 0, 0, 100)`
  (priority 100), rolls back widget/pause on failure, optionally
  `FUN_144cb2c00(nav_obj, uinav_widget)` when `param_3 && !softptr(+0xac)`;
  stores old focus `+0x88` and pc `+0x98`.
- **Callers:** `0x144e60ce0` calls `FUN_144dc0e80(subsystem, self->vtable[+0x2c8](self), 0)`
  (open without pausing) when `*(u8*)(self+0x6ca)==0` and subsystem exists;
  `0x144db9e90` handles already-open menu contexts: if `+0xac` or `+0x78` is
  valid it adds the UINavSettings EnhancedInputActions contexts to
  `UINavPCComponent` (`FUN_142f8f7e0(uinav_pc+0x84, context)`), otherwise it
  either calls `OpenGameMenu` body or `OpenSettingMenu` with `param_3=1` based
  on world/menu count and `FUN_144e48ba0(pc)==0`.
- **OpenGameMenu body `0x144dc0aa0`** (exec `0x144d35ef0`, getter `0x144d2e860`,
  metadata `0x14874e308`, name `0x1478f5560`) requires `+0xac` and `+0x78`
  invalid; rejects net mode > 1 (`*(int*)(obj+0xb0) > 1`) and
  `FUN_144dbe630(self,pc)`; creates game-menu widget (`FUN_144d0a580(0)` class)
  at `+0xac`; if not already paused sets `+0xe0 = FUN_14289b5d0(pc,1)`; focuses
  via `FUN_144cad970(nav_obj, widget, 0, 0, 90)` (priority 90), storing old focus
  `+0xc0` and pc `+0xd0`. Direct E8 callers include `0x144d35f68`,
  `0x144dba087`, `0x144e52999`, `0x144e531ce`, `0x144e5dd01`, `0x144e6eea9`,
  `0x144e7275e`. `CanOpenGameMenu` exec is `0x144d34560`.
- **CloseGameMenu `0x144dc0790`** (caller `0x144e6073e`): only acts when
  `softptr(self+0xac)==closing_widget`; calls `FUN_144dbc940`, restores focus
  through `FUN_144d61b70`/`func_0x144caacd0`, clears `+0xac`, writes reopen
  timestamp `+0xd8` from QPC, calls `FUN_144dc1b20`, clears `+0xd0/+0xc0/+0xc8`;
  if `+0xe0` was set it clears it, resolves the world via
  `FUN_142f057b0(self)` -> `func_0x1428861c0` and unpauses with
  `FUN_14289b5d0(world,0)`; if `+0xe1` was set it clears it and dispatches a
  UI event through global `plRam_148946490` vtable `+0x160`.
- **CloseSettingMenu `0x144dc08f0`** (caller `0x144e78b40`): only acts when
  `softptr(self+0x78)==closing_widget`; reads pc `+0x98`, prefers rebinding
  UINav to an open game-menu widget (`softptr(self+0xac)` class
  `FUN_144c83940(0)`), else clears focus; clears `+0x78`; writes reopen
  timestamp `+0xa0`; calls `FUN_144dbca00` + `FUN_144dc1b20`; clears
  `+0x98/+0x88/+0x90`; if `+0xa8` was set, unpauses via the same
  `FUN_142f057b0` -> `func_0x1428861c0` -> `FUN_14289b5d0(world,0)` chain; if
  `+0xa9` was set calls `FUN_14179a6c0(plRam_148946490, 2)`.
- **SetGamePaused exec `0x1428b1370`** (getter `0x142862be0`, metadata
  `0x14869f9f8`, name `0x146ef12b0`, table `0x146f100b0`) resolves the world
  via `FUN_14304a500(uRam_1489a1348, world, 1)`, then walks the viewport client
  list at `*(world+0x228)` (`data=*(list+0x38)`, `count=*(int*)(list+0x40)`,
  element client at `element+0x30`) and invokes
  `client->vtable[+0xbb0](client, bool, &out)`, writing the result.
- **Native implementation `0x14289b5d0` (`FUN_14289b5d0`)** performs the same viewport-client
  walk and returns the boolean result; direct E8 callers include `0x144d72cc5`,
  `0x144d73a17`, `0x144dc08b6`, `0x144dc0a64`, `0x144dc0d80`, `0x144dc0dd1`,
  `0x144dc1099`, `0x144dc116c`, `0x144e5e852`.
- **Already-paused helper `FUN_14288de20`** resolves the world, then returns 1
  for: `FUN_142fb1980(world,0,0)` object with `+0x4a8` set and time comparison
  not indicating a special state; `(world+0x18c & 0x10)` with
  `FUN_142fb51f0(world)==3`; `func_0x143059d10(global, world)!=0`; or
  `func_0x142fb5be0(world)!=0 && (world+0x18d & 0x20)`. Direct E8 callers:
  `0x144d72cb7`, `0x144d73a09`, `0x144dc0d72`, `0x144dc108b`.
- `IsGamePaused` exec `0x1428ac750` calls `FUN_1429fca30(world)`.
- Gate helpers: `FUN_144de52f0` reads `piRam_148b00d10` or calls
  `plRam_148b00d08->vtable[+200]`; `FUN_144de5330(self)` resolves the world or
  checks self class `FUN_142863990(0)`, looks up class
  `FUN_144d08b40(0)` in container `+0x100` via `FUN_142f072e0` and requires
  count `>=1`.

**Linkage status (blocker narrowed, not eliminated):** config/cooked assets
confirm `IA_OpenSettingMenu` in `IMC_SettingMenu` (Escape, OPTIONS
`Gamepad_Special_Right`, O) with `bTriggerWhenPaused=true` and
`bConsumeInput=false`, and the native handlers/close/unpause chain above are
confirmed in the exe. No direct native xref from the cooked asset binding to
`OpenSettingMenu` body `0x144dc0e80` was found (cooked references are data, not
code pointers). Next probe: runtime breakpoint on `0x144dc0e80` while
`IMC_SettingMenu` is active, or an asset-reference xref to
`BCS_DeveloperSettings_UserSettings.OpenSettingMenuAction`.

Escape FName initializer is `0x140fa8a70` (string `0x1469d37a4`);
`Gamepad_Special_Right` is `0x140fa9770` (string `0x1469d3c70`).

## Replay semantics: UE presence vs host DGRP v1

**UE engine replay machinery is present but not shown to be used by the game**
(`confirmed_exe` presence; no game-use evidence):

- `ReplaySubsystem` class registered by `0x142d64f50` (`FUN_142d64f50`, size `0x40`, align 8,
  class text `0x1470a4140`), reflected methods: `GetActiveReplayName` exec
  `0x142d9a200`, `GetReplayCurrentTime` `0x142d9a350`, `GetReplayTotalTime`
  `0x142d9a3e0`, `IsPlaying` `0x142d9a470`, `IsRecording` `0x142d9a4c0`,
  `RequestCheckpoint` `0x142d9a530`. Registration E8 callers: `0x1428697df`,
  `0x142869806`, `0x142d97626`, `0x14301a5bf`, `0x14301a5e6`. No direct
  callers were found for the reflected method execs.
- `DemoNetDriver` registered by `FUN_1427c1780` (size `0x1618`, align 16,
  vtable `0x1427f1b50`, ctor `0x1427c6e40`, class text `0x146963200`); no
  gameplay caller/config/cooked evidence ties it to the game.
- `LocalFileNetworkReplayStreaming` init `FUN_142374210` (ASCII string at
  `0x146c95230`) has zero direct callers in the scan.
- Checked input/config/cooked assets contain no replay action; no replay
  evidence appears in game flow scans.

**Host replay is project-defined, not original game replay.** DGRP v1 is
specified in `docs/replay_format.md` (19193 B, sha256
`32476d499848705015b530cf3dfc82a342a9b1765c2190d1918331daa043108f`),
`data/config/replay_version.json` (13496 B, sha256
`68c9660a3aa3d7363501da804d0f2fc787583a5f4fc07c2731d889ad22fcc358`) and
`src/replay/**`. The verifier contains an independent encoder/decoder that
reproduces:

- golden `tests/replay/golden/placeholder_demo.replay.json` (10403 B, sha256
  `b593f2fb79657a225bcc97bdaa403087f1f88730645ed54bfd4e946d64c75870`) ->
  2114-byte binary sha256
  `c91fa4070610b75b6edc635a732c5094eb8c00f1de1ba9d8e05b9da0f49d11ad`,
  33 frames, 54 events (keyboard 16, gamepad 3, action_set 2, logical 33,
  core_event 0), 2 paused frames, trace hash
  `9effc228382729f0a78446cf5cb8a55446559b3adfad7df335afb91e5db4dc93`;
- new p46 pause vector `analysis/rev/vectors/p46_pause_frames.replay.json`
  (706 B, sha256
  `8ef02f3f991be8a3856038070e3babca42275cbd2002e234e32683a23a34b7f6`) ->
  233-byte binary sha256
  `8db53bfb48c89055d7dbf41eeca61691ca56fd85045cdde8932468af048869d1`,
  4 frames with paused pattern `[true,false,true,false]` at t = 0, 16 ms,
  32 ms, 65 ms, expected trace hash
  `a3479e9f770d3dbfe8415c8a538deafe85261a139446f0bfc256e7db85dad54c`
  (the host simulation skips ticks on paused frames; this vector locks that
  behavior for the host runtime, not for the UE pause state).

Negative codec mutations (14 cases in `input_vectors.json`) cover unsupported
version, reserved field, bad CRC, bad/truncated end marker, trailing bytes, bad
magic, unknown frame flag, invalid JSON root keys, core_event type 0 and
expected-hash format. The strict decoder/validator and the host CLI reject them
with the documented diagnostics.

## DS4 mapping proposal

Status: proposal complete from shipped VDF + OpenOrbis v0.5.4 headers; physical
PS4 hardware/SDK run **pending** (`blocker`). Counts match
`data/config/input_map.json` cross-references (2 VDF action sets
`GameControls`/`SearchControls`, 21 actions, 25 canonical bindings; 11 mapped
DS4 controls, 9 unbound, 1 unavailable system control; 15 logical actions,
4 native-only; 11 VDF logical actions).

- **Mapped (11):** cross, circle, D-pad up/down/right/left, L1, R1, OPTIONS
  (`Gamepad_Special_Right` -> `IA_OpenSettingMenu`), left stick, right stick.
  Mask/constant pairs follow OpenOrbis `pad.h`: Cross `0x00004000`, Circle
  `0x00002000`, Up `0x00000010`, Down `0x00000040`, Right `0x00000020`, Left
  `0x00000080`, L1 `0x00000400`, R1 `0x00000800`, OPTIONS `0x00000008`.
- **Unbound (9):** square, triangle, L3, R3, L2, R2, touchpad click, touchpad
  surface, motion (gyro/accel) — kept unmapped because shipped VDFs bind them
  to no action.
- **Unavailable (1):** SHARE/PS system buttons (system-owned, not in public
  `OrbisPadData` state).
- Policy: preserve all 21 VDF actions; do not invent a third `MenuControls`
  action set (menus reuse `GameControls`; `IC_UINav`/`IMC_Menu` exist in
  Enhanced Input); keep OPTIONS mapped to the pause/setting menu; deadzones
  0.2/0.95/0.5/0.1; hardware masks/ranges still require PS4 verification.
  `MoveMouseToButtonPosition` enum raw value 0 is overridden to
  `Position_Center` in config, so the enum name for 0 remains a minor open
  detail.

Raw data sources: `data/config/input_map.json` (255568 B, sha256
`7325183073d51c4aff0d45801d813f870d674fa25d15689745eb897036f18f3b`),
`analysis/input/ps4_mapping.json` (114364 B, sha256
`bf5fc7b252fc914a1cce62bce5fac2ffcfcf64a63afa1af1ce7ba3e0f7a2bd75`),
VDF `game_actions_4150720.vdf` (2961 B, sha256
`008b6a2eb3fdcb00e7524b8034a604c5dd355b1ea40fbb19983433328a1e55b4`) and
`ps4_controller.vdf` (7989 B, sha256
`5cf4468388333de4d2f38412456e804faac6e7d9b9a11ccc03b4cfaf6cf7af17`).

## Verification

Commands (from `repo/`):

```powershell
python -X utf8 tools\rev\verify_input_dossier.py
python -X utf8 tools\rev\verify_input_dossier.py --cli C:\dgps4-cache\p46-work\replay-build\dg_replay_build\dg_replay.exe
cmake --build C:\dgps4-cache\p46-work\replay-build
ctest --test-dir C:\dgps4-cache\p46-work\replay-build --output-on-failure
```

- Verifier without CLI: no failures; live-CLI section is explicitly `SKIP`, and
  original config/VDF hashes are `SKIP` where the local cache does not contain
  those files.
- Verifier with host CLI: all checks pass, including golden/pause JSON and
  binary replay stdout, 14 negative CLI diagnostics, and trace hash mismatch
  (`replay failed hash_match=no`, rc 1) for the tampered scenario.
- Host CLI golden stdout: `scenario=placeholder_demo frames=33 ticks=45
  events=5 transitions=7 renders=27 quit=1 stack_empty=1`; pause stdout:
  `scenario=p46_pause_frames frames=4 ticks=2 events=0 transitions=1 renders=1
  quit=0 stack_empty=0`; both `replay ok hash_match=yes` rc 0.
- `ctest` host replay suite: 5/5 tests passed (reported by p46 run; see task
  report for exact output).

## Blockers and next steps

- `config_to_native_handler_direct_xref` (blocker narrowed): native handler
  chain confirmed; direct asset->handler xref absent. Probe with debugger
  breakpoint on `0x144dc0e80` while pressing Escape/OPTIONS/O, or inspect cooked
  references to `BCS_DeveloperSettings_UserSettings.OpenSettingMenuAction`.
- `ps4_hardware_pad_verification` (blocker): compile/run DS4 sampler on PS4 CI
  or hardware and verify masks/analog ranges; no hardware PASS claimed here.
- `host_repeat_timing_migration` (follow-up): replace host 12/4 frame repeat
  with native 0.5 s / 0.15 s float32 semantics (owner outside p46; p11 aware).
- Minor: `MoveMouseToButtonPosition` raw enum 0 name unresolved (config
  override to `Position_Center` mitigates).

## p11 cross-check

Compared against p11's `docs/gameplay/input_recovered.md` and
`analysis/gameplay/input_recovered.json` (read from the peer branch temp copy;
p11's files are not in this repo at p46's base commit and p46 did not edit
them). Agreement: 2 VDF sets / 21 actions / 25 bindings; 21 native actions /
7 contexts / 83 mappings; UINav 0.5 s / 0.15 s and host 12/4 mismatch; UE replay
presence without game use; DGRP v1 project-defined; DS4 11/9/1 counts. p46
contribution: decompiled `OpenSettingMenu`/`OpenGameMenu`/`SetGamePaused`/close
handlers and callers, supplying the native handler chain that substantially
resolves p11's `native_pause_handler` blocker while keeping the narrower
asset->handler xref blocker open; added independent vectors, verifier and DS4
proposal. Remaining p11 mismatch: p11 still describes the native pause handler
as unresolved as of its report; p46's evidence should be incorporated in the
next p11 integration pass. p65 was also notified for input/UI integration.
