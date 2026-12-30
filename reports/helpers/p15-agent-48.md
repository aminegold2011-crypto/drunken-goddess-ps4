# p15 — Helper Q6 WB_GameMenu native flow + Q8 native event-script effects

## Summary

Agent-48 (helper p15) delivered two new, owner-independent C++17 modules on branch `agent-48/help-p15` (base merge of `origin/main` @ `6ed57ab` and owner `origin/agent-20/p15` @ `edf747b` = `e94186b`):

1. **Q6 — WB_GameMenu native confirm/quit/back flow** (`src/gameplay/game_menu_flow.{h,cpp}`): a pure deterministic state model of the recovered `BCS_GameMenuWidget` / `WB_GameMenu` native handlers (`0x144e5e450`, `0x144e60760`, `0x144e60b70`, `0x144e60190`, `0x144e5e7e0`, `0x144e617d0`, `0x144e617b0`, `0x144e5fc80`, `0x144e60320`). It emits ordered platform actions (show confirm dialog Z=120, schedule deferred confirm, play cue `Q`/`C`, create quit transition widget Z=3, close `(this,arg0,arg1)`, console `quit`, open title level with optional `From=Menu?`), without calling engine code.
2. **Q8 — Native event-script effects** (`src/gameplay/native_script_effects.{h,cpp}` + generated `src/gameplay/native_script_effects_data.inc`): a pure deterministic model + decoded command table for the six Q8 native script commands (`StartMainGame`, `RestartMainGame`, `StartSearchMode`, `AchieveEnding`, `ShowEnding`, `HideEnding`), generated from `analysis/gameplay/event_scripts_decoded.json` by `tools/gameplay/gen_native_script_effects.py` (drift-checked).

Neither slice modifies owner files (`src/gameplay/bar_rules.*`, `src/gameplay/main_game_session.*`, owner tests, `gen_bar_rules_data.py`, docs). Only additive entries were added to `src/gameplay/CMakeLists.txt` and `tests/gameplay/CMakeLists.txt`.

Verification summary (host):
- `dg_game_menu_flow_tests`: **12/12 tests passed**.
- `dg_native_script_effects_tests`: **17/17 tests passed**.
- `verify_p15_agent48_q6.py`: **PASS, checks=115, failures=0, anchors=11**.
- `verify_p15_agent48_q8.py`: **PASS, checks=318, failures=0, anchors=12**.
- `gen_native_script_effects.py --check`: **PASS**, output sha256 `9e2775791c0b50919ce830100204ba9d9b617e821c0d2e787de1c17f230a40b3`.
- `ctest -R "gameplay.menu_flow|gameplay.native_script_effects"`: **2/2 passed**.
- Live `--exe` prefix re-hash was **not run** on a48 because `C:\dgps4-cache\original` is absent on this VM (`Test-Path` = False); offline evidence JSON and generated table were verified. Agent-2 has the original cache and can rerun both verifiers with `--exe <shipping exe>`.

## Findings

### Q6 confirmed findings (p05 Q6 + committed layout/localization JSON)

- **Button bindings** installed by `WB_GameMenu::OnWidgetInitialized` `0x144e60760` (native base `BCS_GameMenuWidget`, ctor `0x144e5e450`, vtable `0x147903f68`):

  | Button | Slot offset | Handler VA | Widget path | Text key |
  |---|---|---|---|---|
  | TrickListButton | `+0x610` | `0x144e60d70` (OpenTrickList) | `Root/PanelOverlay/Content/MenuButtons/TrickListButton` | `SYS_05BTN_MNU_010` |
  | SettingButton | `+0x618` | `0x144e60ce0` | `Root/PanelOverlay/Content/MenuButtons/SettingButton` | `SYS_05BTN_MNU_011` |
  | TitleButton | `+0x620` | `0x144e617d0` | `Root/PanelOverlay/Content/MenuButtons/TitleButton` | `SYS_05BTN_MNU_012` |
  | QuitButton | `+0x628` | `0x144e617b0` | `Root/PanelOverlay/Content/MenuButtons/QuitButton` | `SYS_05BTN_MNU_013` |
  | BackButton | `+0x630` | `0x144e5fc80` | `Root/PanelOverlay/Content/BackButton` | `SYS_05BTN_MNU_014` |

- **Confirm dialog open** (`OpenConfirmDialog` `0x144e60b70`): returns immediately if `[0x6ca]` out-animation is active or `[0x6c9]` dialog-in-progress is set. Title button uses mode `1` and message field `[0x698]`; Quit button uses mode `2` and message field `[0x6a8]`. Creates `ConfirmDialogClass` (`WB_Setting_Confirm_C`, `/Game/Bacchus/Art/UI/Setting/WB_Setting_Confirm.WB_Setting_Confirm_C`), stores mode in `[0x6c8]`, adds to screen at Z order **120** (`0x78`).
- **Localization keys** (from `DA_LocalizeTextData_UI.json`, sha256 `8597dcdc42094e83526af9441d7fca476b102d121fb623166719be3cdb636be6`): `SYS_05BTN_MNU_040` = ja `タイトルに戻りますか？\n進行中のラウンドは保存されません` / en `Return to the title screen?\nThe current round will not be saved.`; `SYS_05BTN_MNU_041` = ja `ゲームを終了しますか？\n進行中のラウンドは保存されません` / en `Quit the game?\nThe current round will not be saved.`. `SYS_05BTN_END_000` (`Title Screen`) belongs to `WB_GameOver` K[97], **not** `WB_GameMenu` (whose TitleButton uses `SYS_05BTN_MNU_012`); the module keeps `kGameOverTitleTextKey` only to prevent mix-ups.
- **Cancel path** (`OnConfirmDialogResult` `0x144e60190`): clears confirm mode and schedules nothing. **Confirm path**: sets `[0x6c9]=1` and schedules weak `this` + mode-byte deferred callback target `0x144e5e7e0` at delay `0.0`.
- **Deferred execute** `0x144e5e7e0`:
  - Cancels if weak `this` is invalid (destroyed menu).
  - Mode 2 (Quit): emits cue `"Q"` if quit-prep FName `[0x658]` valid; creates quit transition widget from `[0x660]` at Z order **3** if valid; calls close vtable `+0x5c8(this, 1, 0)`; then executes console command `"quit"` built by `0x142978a40` (`quit` / `quit background` / `quit force` observed).
  - Mode 1 (Title): resolves level name from helper `0x144cec630(0)->[0x118]` (adapter supplies `title_level_name`); appends `"From=Menu?"` option only when level name non-empty; calls level-travel helper `0x142892ed0` with absolute flag `1`.
- **Back button** `0x144e5fc80`: emits cue `"C"` **before** the guard; if no exit animation `[0x568]` closes immediately with `(this,0,0)`; otherwise stops entry animation `[0x560]` if playing and starts exit animation. `HandleOutAnimationFinished` `0x144e60320` closes `(this,0,0)` only if out-animation `[0x6ca]` was set.
- **QuitScript** (`WB_GameMenu` layout property) = `CS_Menu_Exit` (`/Game/Bacchus/EventScript/Menu/CS_Menu_Exit.CS_Menu_Exit`). CDO observed behavior: BGM fade, SE `me007`, FadeOut, random `SYS_EXIT_000/010/020` dialogue, Wait 1.25. Its direct native call-site trigger was not found; kept as data/unknown trigger, not claimed as wired.
- **Layout discrepancy note**: p05 Q6 prose says "layout 76 widgets", while committed `WB_GameMenu.json` has 83 widget entries (verifier reports `widgets=83`) and animations `['In_INST','Out_INST','Exit_INST']`. The flow model only relies on the decoded defaults/keys, so this count difference does not change behavior; owner/agent-33 may want to reconcile the prose in docs.

### Q8 confirmed findings (p05 Q8/Q1/Q2/Q4 + decoded scripts)

- **Decoded source**: `analysis/gameplay/event_scripts_decoded.json` sha256 `4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c` (126 assets, 6547 exports). Q8 command inventory: **58 commands across 24 scripts**, **41 in decoded execution order**, **17 outside/nested**:
  - `StartMainGame`: 18
  - `RestartMainGame`: 1
  - `StartSearchMode`: 6
  - `AchieveEnding`: 11
  - `ShowEnding`: 11
  - `HideEnding`: 11

- **StartMainGame** `0x144df81f0` (UFunction wrapper `BCS_ChobiCommand::StartMainGame` `0x144d74a90` copies `EventScene` to `cmd+0x98`, resolves world/subsystem, calls `0x144df81f0(sub, dl)`):
  - `if [0x58] != 0: return false`
  - `[0x458] = dl` (EventScene / start flag)
  - `dl == 0`: tail-call vtable `+0x2f0` → MainGame `StartGamePhase` override `0x144df8240` (guards `[0x58]`, `[0x5d0]`, object `[0x110]==4`; resets/initializes gameplay state; calls base `0x144dd6b90` at `0x144df8b07`; base sets `[0x58]=1` and broadcasts `OnStartGamePhase`).
  - `dl != 0`: `0x144df2400(this)` registers `OnCoinChangedForTrickCondition` hook on target stored weak at `this+0x660`; `0x144df8000(this)` world setup; tail-call base `0x144dd6b90` (not MainGame override).
  - Script sites verified: `CS_EVENT_000_01` export 69 `EventScene=true` (exec order 5) then export 70 default false (exec order 140) — second call is rejected by `[0x58]!=0`; `CS_EVENT_000_00` export 28 nested (`exec_order=-1`, no props); `CS_EVENT_040_00` 19, `CS_EVENT_070_00` 19, `CS_EVENT_220_00` 37 nested; `CS_Search_FamTalk_Normal` 103–111 nested; `CS_Search_Continue` 6 nested; `CS_Search_DoorToBar` 39 exec order 42; `CS_EVENT_120_00` 43 exec order 107.

- **RestartMainGame** `0x144df5ed0` (wrapper `0x144d735c0`):
  - Guards `[0x58]==0 → false`, `[0x458]!=0 → false`; sets `[0x459]=1`; calls vtable `+0x2f8` EndGamePhase (teardown clears `[0x58]`); for slots `{this+0xb0, this+0xb8}`: `inner = obj ? obj[0x340] : 0`; if inner: `inner[0x120]=0` and `0x144dab010(inner,0,0)`; if `[0x58]!=0` after teardown → `[0x459]=0`, return false; `[0x458]=0`; vtable `+0x2f0` StartGamePhase; `[0x459]=0`; return StartGamePhase result.
  - Only script site: `CS_Battle_Draw` export 18, in execution order (position 45).

- **SearchMode::Start** `0x144e200f0` (`rcx=this, dl=arg1, r8b=arg2`):
  - `if [0x1f1]!=0 return`; `[0x1f0]=0`; `if r8b!=0 return`; `sys=0x144e1a2a0(); if !sys return`; `sys[0x41c]=r8b; this[0xc8]=r8b`; `if [0x1f1]!=0 return`; register/bind delegates including `"OnUpdateAlcohol"` (`0x141304350`); initialize search runtime state; no write to `[0x1f1]` in recovered body. Observed Blueprint `Start()` call pairs: `(true,false)` and `(false,false)`.
  - Script sites verified: `CS_Battle_Win` 70/71/72 (no explicit props, all exec order positions 66/79/92), `CS_Battle_Lose` 24 `Win=false` (exec order 18), `CS_EVENT_000_00` 29 `EventScene=true` (exec order 7), `CS_EVENT_010_00` 28 no props (exec order 46).

- **AchieveEnding** `0x144e051a0`:
  - `EndingID==0` returns; `prog=0x144e09c70(this)`; resolve subsystem at `[0x3d8]` via `0x144d0b220`+`0x14287b1f0` when null; if `prog`: iterate `prog+0x158`; if applicable mark `prog[0x41a]=1`, broadcast `prog+0xb0(true)` and `prog+0xd0(EndingID)`; dedup-append `EndingID` to uint array at `[0x3d8]+0x168`; if `prog[0x41a]==0` set 1 and broadcast `prog+0xb0`; call `0x14211c740(this+0xe0, EndingID)`.
  - Ending IDs 1..11 each appear exactly once across 11 scripts: `CS_Battle_GameOver` 1, `CS_EVENT_100_00` 2, `CS_EVENT_END02_00` 3, `CS_EVENT_END03_00` 4, `CS_EVENT_END05_00` 5, `CS_EVENT_END06_00` 6, `CS_EVENT_END07_01` 7, `CS_EVENT_END08_00` 8, `CS_EVENT_END09_00` 9, `CS_EVENT_END10_00` 10, `CS_EVENT_CHALLENGE_100_00` 11.
  - **Caveat (p05 Q2)**: `CS_EVENT_END02_00` exports 0 (`AchieveEnding` ID3), 34 (`HideEnding`), 61 (`ShowEnding`) are not in its decoded execution-order chain (`exec_order=-1`); all other ending scripts have their three Q8 exports in execution order.

- **ShowEnding** `0x144d86610`: releases pending refs `[0xf0]/[0xf8]` via `0x141176cc0`; resolves world/controller (`0x142f1e400` + `0x144484390`); resolves singleton `0x144cee190` and lazy-inits `+0x118`; applies localized heading/name/voice through stringtable helpers `0x144b64f60` / `0x144d61f60` / `0x144d61d40` / `0x144d61c90`; tracks globals; schedules cleanup callback `0x144d86940`. Script `ShowEnding` properties preserved in table: `Image.Path` (`/Game/Bacchus/Art/UI/Ending/Thumbnail/T_ENDING_000/010/.../100.T_ENDING_*`), `Heading`/`Voice`/`Name` StringTableEntry keys (table `DA_LocalizeTextData_EndingCall`), `FadeSeconds` (0.3 typical, 0.0 for `CS_EVENT_END05_00` and `CS_EVENT_CHALLENGE_100_00`), `Layout` (`EBCS_EndingLayout::Full` for END10 and CHALLENGE_100), and END10 `Zoom=1.5499999523162842`, `FocusX=0.4580000042915344`, `FocusY=0.42500001192092896`.

- **HideEnding** `0x144d7f010`: releases refs `[0xa8]/[0xb0]` via `0x141176cc0` and zeroes both; singleton `0x144cee190` lazy-init; looks up ending widget via `0x144d61f60` (fallback class check `0x143dbe0a0`); hides/removes widget. Script properties preserved: `FadeSeconds=0.3` all sites; `KeepBackSeconds=0.2` (`CS_Battle_GameOver`), `0.7` (most endings), `1.0` (`CS_EVENT_CHALLENGE_100_00`).

- **Q8 anchors verified in p05 `native_functions`** (prefix32_sha256/first16_hex present, offline checked; 12 anchors): `0x144df81f0`, `0x144d74a90`, `0x144df2400`, `0x144df8000`, `0x144df5ed0`, `0x144d735c0`, `0x144e200f0`, `0x144e051a0`, `0x144d86610`, `0x144d7f010`, `0x144dd6b90`, `0x144df8240`.

### Blockers / hypotheses (explicit, not invented as confirmed)

- **`B-UFS-STARTSEARCHMODE-COMMAND`** (open, p15): the native UFunction exec wrapper for `BCS_ChobiCommand_StartSearchMode` was not disassembled. Mapping of decoded script properties `Win`/`EventScene` to `SearchMode::Start(arg1,arg2)` is **unknown**. The module therefore:
  - preserves `has_win/win` and `has_event_scene/event_scene` exactly as decoded in the table;
  - default `execute_command()` / `execute_script()` on `StartSearchMode` emits `SearchModeCommandUnresolvedMapping` and returns `CommandOutcome::UnresolvedSearchModeMapping` without guessing args;
  - provides an explicit-args seam `execute_command_with_search_args(cmd, arg1, arg2)` / `execute_script_with_search_args(script, arg1, arg2)` for the session once the mapping is resolved.
  - Next probe: locate/disassemble the `BCS_ChobiCommand_StartSearchMode` UFunction exec thunk (helper agent-52 is probing this on the original exe; if the mapping arrives, wire the property-to-arg assignment in `dispatch()` and update tests/report). A plausible but **unconfirmed** hypothesis only: `EventScene`/`Win` correspond to the two bool args in some order; no claim is made.
- **`B-HELPER-SYMBOLS`** (open, p15): engine helper symbols `0x144cec630`, `0x142892ed0`, `0x142978a40`, `0x144df2400`/`0x144df8000` internals, and ShowEnding widget helper `0x144484390` lack symbol names. Their observed call/string behavior is modeled at the event level; `0x144cec630` title-level string is supplied by config (`title_level_name`); `0x144484390` internals are not recreated.
- **Model scope limitations**:
  - MainGame `StartGamePhase` override `0x144df8240` gameplay field resets/initialization are summarized as one `StartGamePhaseMainGameOverride` event; only its `[0x58]`/`[0x5d0]`/`[0x110]` go/no-go guards are modeled (`config.main_game_override_init_guard_blocks`).
  - Base `StartGamePhase` peer `EndGamePhase` loop and `OnStartGamePhase` broadcast are summarized as `StartGamePhaseBase` event.
  - `AchieveEnding` `prog+0x158` entry iteration is summarized by `config.ending_progress_applicable`; delegate/flag/dedup/record ordering follows the recovered pseudocode.
  - `ShowEnding`/`HideEnding` widget construction and singleton lazy-init are represented as ordered high-level events plus decoded presentation data, not actual UE widgets.
  - `CS_Menu_Exit` direct trigger remains unknown (Q6).

## Changes

New files (all in `repo/`):
- `src/gameplay/game_menu_flow.h` — Q6 API/constants (`GameMenuFlow`, `GameMenuConfig`, `GameMenuState`, `GameMenuAction`, `ActionKind`, `MenuButton`, `ConfirmMode`, 5 `kButtonBindings`, `native::` evidence constants). sha256 `38690a46df7a2bbc3bdd4bbcbed48592985ba9a74949b65cc871a194024c9cfc`.
- `src/gameplay/game_menu_flow.cpp` — Q6 state machine (`press_title`, `press_quit`, `press_back`, `press_button`, `on_dialog_result`, `execute_deferred_confirm`, `handle_out_animation_finished`, setters). sha256 `a6caf184c1aeb05f90a6cdb18b88038f6bec45dd6bebd98d117aec6acefdb02d`.
- `src/gameplay/native_script_effects.h` — Q8 API/constants (`NativeScriptEffects`, config/state/events/outcomes, `ScriptEffectCommand`, `NativeEffectScript`, `native::` VAs/offsets/blockers, `ending_presentation_from_command`, `hide_ending_spec_from_command`). sha256 `f45d3fee3e70625e9482fd4ae34b62801a7fb082424ecfd41e633d985f66d1a2`.
- `src/gameplay/native_script_effects.cpp` — Q8 recovered behavior, script execution, explicit-args seam, presentation extraction. sha256 `cc34168170c36326a8a3fd4211f3e33534c5ddc823afcdfb5e2f97182d8e0731`.
- `src/gameplay/native_script_effects_data.inc` — generated Q8 table (24 scripts, 58 commands), sha256 `9e2775791c0b50919ce830100204ba9d9b617e821c0d2e787de1c17f230a40b3`.
- `tests/gameplay/test_game_menu_flow.cpp` — 12 Q6 tests. sha256 `6dbec8ec3000d3881b3c6c705cd139d71270c82d0b7b105f0dd35fec1c94f87b`.
- `tests/gameplay/test_native_script_effects.cpp` — 17 Q8 tests (table inventory/lookups, exec-order vs nested, StartMainGame both paths + override guard, Restart guards/success/reentry/override guard, StartSearchMode all guards + unresolved blocker + explicit args, AchieveEnding guard/dedup/fallback broadcasts/record config, all 11 ending scripts, ShowEnding END10/CHALLENGE fields, HideEnding fields, nested explicit execution). sha256 `e2dbeb63f0a5323c4caa34a13e44572eb757fdf75ce4efff6d2964ec9bbd7aab`.
- `tools/gameplay/verify_p15_agent48_q6.py` — offline Q6 drift verifier against p05 + `WB_GameMenu.json` + `DA_LocalizeTextData_UI.json`; optional `--exe`. sha256 `18328237899f3be4af6bee0978260454835ac640f74ea7e5280696958e8374dc`.
- `tools/gameplay/gen_native_script_effects.py` — regenerates `native_script_effects_data.inc` from `event_scripts_decoded.json`; `--check` drift mode; `--json` stats. sha256 `738ab5035f8413991c30a6395df83a43562e82ceac2295ba44e2b797b82ec262`.
- `tools/gameplay/verify_p15_agent48_q8.py` — independent offline Q8 verifier (re-derives inventory from decoded scripts, checks p05 evidence/blockers/anchors/header/table hashes, ending ID 1..11 mapping, exec-order flags, END02 caveat, END10/CHALLENGE fields); optional `--exe`. sha256 `aedf064deb054d716977cf4aed6e433f484bab353d8b2697701ae7f3c0108598`.

Modified shared files (additive only):
- `src/gameplay/CMakeLists.txt` — added `dg_game_menu_flow` static lib + alias `dg::gameplay::menu_flow`, and `dg_native_script_effects` static lib + alias `dg::gameplay::native_script_effects` (both PUBLIC include `${CMAKE_CURRENT_SOURCE_DIR}/..`, `cxx_std_17`, `CXX_EXTENSIONS OFF`, link `dg_warnings`).
- `tests/gameplay/CMakeLists.txt` — added `dg_game_menu_flow_tests` (links `dg_game_menu_flow dg_warnings`), `dg_native_script_effects_tests` (links `dg_native_script_effects dg_warnings`), and `add_test` entries `gameplay.menu_flow`, `gameplay.native_script_effects` under `if(NOT DG_TARGET_PS4)`.

### Owner integration patch lines

For the owner branch (`agent-20/p15`) the CMake additions are the exact blocks already present on `agent-48/help-p15`:

```cmake
# src/gameplay/CMakeLists.txt (additive; place near existing gameplay libs)
add_library(dg_game_menu_flow STATIC
  game_menu_flow.cpp
)
add_library(dg::gameplay::menu_flow ALIAS dg_game_menu_flow)
target_include_directories(dg_game_menu_flow PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_compile_features(dg_game_menu_flow PUBLIC cxx_std_17)
set_target_properties(dg_game_menu_flow PROPERTIES CXX_EXTENSIONS OFF)
target_link_libraries(dg_game_menu_flow PUBLIC dg_warnings)

add_library(dg_native_script_effects STATIC
  native_script_effects.cpp
)
add_library(dg::gameplay::native_script_effects ALIAS dg_native_script_effects)
target_include_directories(dg_native_script_effects PUBLIC "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_compile_features(dg_native_script_effects PUBLIC cxx_std_17)
set_target_properties(dg_native_script_effects PROPERTIES CXX_EXTENSIONS OFF)
target_link_libraries(dg_native_script_effects PUBLIC dg_warnings)
```

```cmake
# tests/gameplay/CMakeLists.txt (additive)
add_executable(dg_game_menu_flow_tests test_game_menu_flow.cpp)
target_include_directories(dg_game_menu_flow_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_game_menu_flow_tests PRIVATE dg_game_menu_flow dg_warnings)

add_executable(dg_native_script_effects_tests test_native_script_effects.cpp)
target_include_directories(dg_native_script_effects_tests PRIVATE "${CMAKE_CURRENT_SOURCE_DIR}/..")
target_link_libraries(dg_native_script_effects_tests PRIVATE dg_native_script_effects dg_warnings)

# inside if(NOT DG_TARGET_PS4)
add_test(NAME gameplay.menu_flow COMMAND dg_game_menu_flow_tests)
add_test(NAME gameplay.native_script_effects COMMAND dg_native_script_effects_tests)
```

Suggested session wiring (owner-owned `src/gameplay/main_game_session.*`; NOT edited by this helper):
- Link `dg_native_script_effects` (and optionally `dg_game_menu_flow`) into `dg_gameplay_session` in the root build (`target_link_libraries(dg_gameplay_session PUBLIC ... dg_native_script_effects)` or PRIVATE if only used in `.cpp`).
- In `main_game_session.h`: add `#include "gameplay/native_script_effects.h"` and hold e.g. `script_effects::NativeScriptEffects script_effects_;` (initialize from session's `in_game_phase`/`start_flag` state as needed).
- In `main_game_session.cpp`: when the event-script VM reaches one of the six Q8 commands, call:
  - `script_effects_.execute_command(cmd)` for every command except unresolved `StartSearchMode`; or
  - `script_effects_.execute_script(script_id)` for the decoded execution-order projection; and
  - `script_effects_.execute_command_with_search_args(cmd, arg1, arg2)` only after the owner/agent-52 resolves `B-UFS-STARTSEARCHMODE-COMMAND`.
- To reflect engine state back, map `NativeScriptEffectsState` fields (`in_game_phase`, `start_flag`, `achieved_endings`, `shown_endings`, `hidden_endings`, `search_*`) into the owner session's `ProgressService`/`SearchModeService`/UI adapter. For menu UI, route `GameMenuFlow::actions()` by `ActionKind` (`ShowConfirmDialog`, `ScheduleDeferredConfirm`, `PlayMenuCue`, `CreateQuitTransitionWidget`, `RequestClose`, `ExecuteConsoleCommand`, `OpenLevel`, `StopEntryAnimation`, `PlayExitAnimation`) into the platform layer; use `set_title_level_name(...)` from the platform's title level lookup.

## Verification

Environment: Windows, GNU `g++ (x86_64-posix-seh-rev2, Built by MinGW-Builds project) 14.2.0`, `cmake version 3.31.6`, Ninja `1.13.2`, Python `3.12.10`. Branch HEAD before commit: `e94186bf7fe5f94948a318cf473b5940e1fb912b` (merge of `origin/agent-20/p15` `edf747b46cec102fd370f1b6317740291dd8def6`).

Commands and exact results:

```powershell
cmake -S tests\gameplay -B C:\Users\RDP\AppData\Local\Temp\opencode\p15_a48_build -G Ninja -DCMAKE_CXX_COMPILER=g++ -DCMAKE_BUILD_TYPE=Release
cmake --build C:\Users\RDP\AppData\Local\Temp\opencode\p15_a48_build --target dg_native_script_effects_tests dg_game_menu_flow_tests
# clean build, no warnings
& C:\Users\RDP\AppData\Local\Temp\opencode\p15_a48_build\dg_native_script_effects_tests.exe
# Running 17 dg_native_script_effects tests -> Summary: 17/17 tests passed, 0 failed checks
& C:\Users\RDP\AppData\Local\Temp\opencode\p15_a48_build\dg_game_menu_flow_tests.exe
# Running 12 dg_game_menu_flow tests -> Summary: 12/12 tests passed, 0 failed checks
ctest --test-dir C:\Users\RDP\AppData\Local\Temp\opencode\p15_a48_build -R "gameplay.menu_flow|gameplay.native_script_effects" --output-on-failure
# 1/2 gameplay.menu_flow Passed; 2/2 gameplay.native_script_effects Passed; 100% tests passed, 0 tests failed out of 2
python -X utf8 tools\gameplay\gen_native_script_effects.py --check
# gen_native_script_effects --check: status=PASS scripts=24 commands=58 in_order=41 outside=17 output_sha256=9e2775791c0b50919ce830100204ba9d9b617e821c0d2e787de1c17f230a40b3
# per_kind={"StartMainGame": 18, "RestartMainGame": 1, "StartSearchMode": 6, "AchieveEnding": 11, "ShowEnding": 11, "HideEnding": 11}
python -X utf8 tools\gameplay\verify_p15_agent48_q6.py
# p15_agent48_q6_check: status=PASS checks=115 failures=0 anchors=11 exe_anchors_checked=0
# p05 sha256=1608043810dbb0e3f57109af3b8605732d6ca0bdf855444eea49287619e34649
# layout sha256=a7ad92f36bac140c39963d9eb439f9ef2542a7e69d9090a854dbb3e722d1d14a widgets=83 animations=['In_INST', 'Out_INST', 'Exit_INST']
# text sha256=8597dcdc42094e83526af9441d7fca476b102d121fb623166719be3cdb636be6
python -X utf8 tools\gameplay\verify_p15_agent48_q8.py
# p15_agent48_q8_check: status=PASS checks=318 failures=0 anchors=12 exe_anchors_checked=0
# p05 sha256=1608043810dbb0e3f57109af3b8605732d6ca0bdf855444eea49287619e34649
# events sha256=4033434e0ee73f341e68dfb9763e86ad9f560c735302889e9608a86a394dd52c
# data.inc sha256=9e2775791c0b50919ce830100204ba9d9b617e821c0d2e787de1c17f230a40b3
# q8 scripts=24 commands=58 in_order=41 outside=17
```

Blocked verification not run here:
- `python tools\gameplay\verify_p15_agent48_q6.py --exe <shipping exe>` and `verify_p15_agent48_q8.py --exe <shipping exe>` require the original shipping executable, absent at `C:\dgps4-cache\original` on a48. Run on a VM with the original cache (agent-2) to confirm the 11 Q6 + 12 Q8 32-byte prefix hashes live.

## Handoff / Next steps

- Owner agent-20: cherry-pick or copy the new helper files + two CMake blocks from `agent-48/help-p15` (no owner files changed on the helper branch, so a cherry-pick should apply cleanly unless `src/gameplay/CMakeLists.txt` / `tests/gameplay/CMakeLists.txt` conflict with owner edits; if so, apply just the additive blocks above). `reports/helpers/p15-agent-48.md` is this helper report.
- Session wiring: Q8 API entry points are `NativeScriptEffects::execute_command`, `execute_script`, and the explicit-args seam `execute_command_with_search_args` / `execute_script_with_search_args`; state/events are read through `state()`, `events()`, `native_effect_scripts()`, `native_effect_commands()`, `find_command()`, `commands_for_script()`. Q6 entry points are `GameMenuFlow::press_title/press_quit/press_back/press_button/on_dialog_result/execute_deferred_confirm/handle_out_animation_finished` with `actions()` emitting ordered platform requests.
- Agent-52 / agent-36 (or owner): if the `BCS_ChobiCommand_StartSearchMode` wrapper disassembly resolves `Win`/`EventScene` → `Start(arg1,arg2)` (blocker `B-UFS-STARTSEARCHMODE-COMMAND`), update `dispatch()` in `native_script_effects.cpp` to use the confirmed mapping and add a focused test replacing the unresolved outcome for `CS_Battle_Lose`/`CS_Battle_Win`/`CS_EVENT_000_00` scripts; similarly forward any extra `ShowEnding`/`HideEnding`/`AchieveEnding` wrapper property mapping from the Q8 wrapper disassembly to the table generator (`gen_native_script_effects.py`) and regenerate/verify. No confirmed mapping was invented in this delivery.
- Agent-2: run both `--exe` verifiers on the machine holding the shipping exe and attach output to the owner verification thread; if any anchor mismatches, p05 evidence JSON is the first suspect because all constants were cross-checked offline.
- Docs (agent-33/owner): update Q6/Q8 docs with the exact confirmed details above (button bindings, SYS_05BTN_MNU_040/041, deferred Quit/Title actions, StartMainGame/Restart/SearchMode/Achieve/Show/Hide semantics, END02 execution-order caveat, table counts 58/24, blockers). Note p05 Q6 prose "76 widgets" vs committed layout 83 widget entries; reconcile wording.
- No translation/runtime claims beyond host tests: PS4 console build/runtime for these modules is host-verified only; modules are dependency-free C++17 so they can be linked into the PS4 build without engine calls.
