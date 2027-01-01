# Settings and pause menu UI bindings (task r23)

Status: implemented by task `r23` (agent-13). This document specifies the
headless settings and pause menu controllers, the 15 player-facing settings,
their save/JSON fields, the localization and audio bindings, the isolated
screen definitions that a host (for example r13) can register, and the
PS4-specific policy.

## Module layout

| Path | Role |
| --- | --- |
| `src/settings_ui/include/dg/settings_ui/settings_options.hpp` | Option registry, typed values, language bridge, mixer mapping, PS4 policy metadata |
| `src/settings_ui/include/dg/settings_ui/settings_ui_screens.hpp` | Isolated `settings` / `pause_menu` screen definitions, registrar hook, node paths, fallback strings |
| `src/settings_ui/include/dg/settings_ui/settings_ui_controller.hpp` | Settings draft/confirm/apply controller over `dg_persistence`, `dg_audio`, `dg_loc_ui` |
| `src/settings_ui/include/dg/settings_ui/pause_menu_controller.hpp` | Pause screen controller with embedded settings hand-off and confirmation overlays |
| `tests/settings_ui/test_settings_ui.cpp` | 15 headless tests (`dg_settings_ui_tests`) |
| `docs/ui/settings_pause_ui.md` | This document |

`dg_settings_ui` links `dg_persistence`, `dg_audio`, `dg_loc_ui` and `dg_ui`.
Screen definitions are plain `dgps4.ui_screen/1` JSON generated in code and
kept out of any global registry so the host decides how to register them.

## Settings options (15)

All options are player-facing and editable on PS4. Numbers are clamped on
write; decimal steps round to 3 decimals, integer steps round to an integer.
Choice and Language steps wrap around.

| Key | C++ enum | `GameUserSettings` field | JSON key | Kind / range / step | Default | Tab |
| --- | --- | --- | --- | --- | --- | --- |
| `text_speed_type` | `TextSpeed` | `text_speed_type` | `textSpeedType` | Choice: `Slow`/`Normal`/`Fast`/`Maximum` | `Normal` | General |
| `look_sensitivity_mouse` | `LookSensitivityMouse` | `look_sensitivity_mouse` | `lookSensitivityMouse` | Decimal 0.1..5.0, step 0.1, 1 decimal | `1.0` | General |
| `look_sensitivity_gamepad` | `LookSensitivityGamepad` | `look_sensitivity_gamepad` | `lookSensitivityGamepad` | Decimal 0.1..5.0, step 0.1, 1 decimal | `1.0` | General |
| `invert_look_y_mouse` | `InvertLookYMouse` | `invert_look_y_mouse` | `bInvertLookYMouse` | Bool | `false` | General |
| `invert_look_y_gamepad` | `InvertLookYGamepad` | `invert_look_y_gamepad` | `bInvertLookYGamepad` | Bool | `false` | General |
| `special_screen_effect` | `SpecialScreenEffect` | `special_screen_effect` | `bSpecialScreenEffect` | Bool | `true` | General |
| `search_field_of_view` | `SearchFieldOfView` | `search_field_of_view` | `searchFieldOfView` | Decimal 60..120, step 5, 0 decimals | `90` | General |
| `search_move_speed_percent` | `SearchMoveSpeedPercent` | `search_move_speed_percent` | `searchMoveSpeedPercent` | Decimal 10..200, step 10, 0 decimals | `100` | General |
| `dialogue_text_speed_scale` | `DialogueTextSpeedScale` | `dialogue_text_speed_scale` | `dialogueTextSpeedScale` | Decimal 0.5..2.0, step 0.1, 1 decimal | `1.0` | General |
| `dialogue_ignore_user_text_speed` | `DialogueIgnoreUserTextSpeed` | `dialogue_ignore_user_text_speed` | `bDialogueIgnoreUserTextSpeed` | Bool | `false` | General |
| `volume_master` | `VolumeMaster` | `sound_volume_master` | `soundVolumeMaster` | Integer 0..100, step 5 | `100` | Sound |
| `volume_bgm` | `VolumeBgm` | `sound_volume_bgm` | `soundVolumeBGM` | Integer 0..100, step 5 | `100` | Sound |
| `volume_se` | `VolumeSe` | `sound_volume_se` | `soundVolumeSE` | Integer 0..100, step 5 | `100` | Sound |
| `volume_voice` | `VolumeVoice` | `sound_volume_voice` | `soundVolumeVoice` | Integer 0..100, step 5 | `100` | Sound |
| `language` | `Language` | `language` | `language` | Language (15 supported cultures) | `en` | Language |

Write validation rules (`write_setting`):

- Wrong value type, non-finite numbers, unknown choices, unsupported
  languages and non-PS4-editable options are rejected with an error and leave
  the `GameUserSettings` untouched.
- Text speed accepts case-insensitive semantic names and stores the canonical
  spelling (`Slow`, `Normal`, `Fast`, `Maximum`).
- Volumes round to the nearest integer percent and clamp to 0..100.
- Language accepts a UI id (`es`), save tag (`es-es`) or canonical culture
  (`es-ES`) and stores the canonical culture name.
- `reset_defaults()` restores only the 15 editable fields to schema defaults.

## Language bridge

The r22 localization runtime uses UI ids while persistence stores the r04/b08
canonical culture names (from `DefaultGame.ini`). The 15 supported pairs are:

`en`→`en`, `ja`→`ja`, `zh-Hans`→`zh-Hans`, `zh-Hant`→`zh-Hant`, `ko`→`ko`,
`ru`→`ru`, `fr`→`fr`, `de`→`de`, `es`→`es-ES`, `es-419`→`es-419`, `it`→`it`,
`pt-BR`→`pt-BR`, `pl`→`pl`, `tr`→`tr`, `th`→`th`.

`ui_language_options()` exposes each pair with its label key
(`SYS_05BTN_LNG.SYS_05BTN_LNG_0x0`) and fallback label. Language page buttons
use `SettingsRoot/MainContent/LanguagePage/LangButton_<safe>` where `-` in the
UI id becomes `_` (`zh-Hans` → `zh_Hans`), with label node `<button>/Label` and
action `language.select.<ui_id>`.

## Persistence integration and save fields

Settings live in `config/settings.sav` as a DGRS container (kind `settings`,
payload schema v2 JSON object) through r28 `PersistenceService`
(`load_settings()`, `update_settings()`, `set_language()`). Selected language
is also saved to `save/system.sav` (r28 `SystemSave.language`).

Round-trip flow in `SettingsUiController`:

1. `open()` loads the `settings` screen definition and calls
   `PersistenceService::load_settings()`.
2. Edits (`set_setting`, `step_setting`, `toggle_setting`, `set_language`,
   `reset_defaults`) mutate only the in-memory draft, validate/clamp via
   `settings_options`, update the screen and preview volumes on the mixer.
   `dirty()`, `dirty_setting_count()` and `dirty_setting_keys()` compare the 15
   editable fields of `draft()` against `committed()`.
3. `request_confirm()` opens the Apply settings overlay with default focus
   `NO` and traps focus between `YES` and `NO`. `cancel_confirm()` closes it
   and restores the previous focus.
4. `confirm_yes()`:
   - With no changes: closes the overlay with `ApplyOutcome::NoChanges`.
   - If language changed, pre-flights both stores and refuses blocked loads
     (`RefusedBlockedLoad`), then calls `PersistenceService::set_language()`
     which writes `save/system.sav` and mirrors the culture into
     `config/settings.sav`. A language write failure returns `LanguageFailed`.
   - Calls `PersistenceService::update_settings()` with
     `apply_editable_settings(desired, disk)` plus
     `sanitize_game_user_settings(disk)`, so only the 15 editable fields are
     copied onto the latest disk settings and reserved fields stay untouched.
     A write failure returns `SettingsWriteFailed` and keeps the overlay and
     draft open.
   - Reloads settings; on success switches `LocUiRuntime` to the target UI id
     (`select_language`), re-localizes the screen, re-applies committed
     volumes, focuses `ConfirmButton`, and returns `ApplyOutcome::Ok`.
5. `back()` cancels the confirmation overlay first; otherwise it discards the
   draft, restores committed volumes on the mixer and closes the screen.
   `close()` does the same without returning a value.

Editable fields saved: `textSpeedType`, `lookSensitivityMouse`,
`lookSensitivityGamepad`, `bInvertLookYMouse`, `bInvertLookYGamepad`,
`bSpecialScreenEffect`, `searchFieldOfView`, `searchMoveSpeedPercent`,
`dialogueTextSpeedScale`, `bDialogueIgnoreUserTextSpeed`, `soundVolumeMaster`,
`soundVolumeBGM`, `soundVolumeSE`, `soundVolumeVoice`, `language`.

Refusal modes (no writes, draft stays at loaded defaults, screen opens
read-only, `request_confirm()` returns false, `back()` closes):

| `LoadStatus` | Editable | Message intent |
| --- | --- | --- |
| `Loaded` / `RecoveredFromBackup` | yes | normal editing |
| `DefaultsFileMissing` | yes | defaults in memory; first confirm creates `config/settings.sav` |
| `DefaultsAfterCorruption` | no | saved file and backup corrupt; nothing written |
| `UnsupportedNewerVersion` | no | file written by a newer schema; nothing written |
| `IoFailure` | no | read/lock failure; nothing written |

A blocked store discovered during `confirm_yes()` (for example a newer
`save/system.sav` or a locked settings file) returns
`ApplyOutcome::RefusedBlockedLoad` with a message and leaves the overlay open.

## Audio mapping

`apply_volume_settings_to_mixer` maps `sound_volume_master` → `BusId::Master`,
`sound_volume_bgm` → `BusId::BGM`, `sound_volume_se` → `BusId::SFX`,
`sound_volume_voice` → `BusId::Voice`, with linear gain `percent / 100.0f`
(0..100 → 0.0..1.0). `BusId::UI` is intentionally left untouched.

## Screen definitions and hosting API

`screen_definitions()` returns two `ScreenDefinition{id, title_key, json}`
values in deterministic order:

| Id | Title key | Root node | Notes |
| --- | --- | --- | --- |
| `settings` | `SYS_05BTN_SET.SYS_05BTN_SET_000` | `SettingsRoot` | Three tabs (`GeneralPage`, `SoundPage`, `LanguagePage`), rows generated from the option registry, status text, Default/Confirm/Back buttons, `ConfirmOverlay` with YES/NO |
| `pause_menu` | `SYS_05BTN_MNU.SYS_05BTN_MNU_000` | `PauseRoot` | Title, status panel (level, max intoxication, lives, starting/max hand, souls), TrickList/Settings/Title/Quit/Back buttons, NEW badge state, `ConfirmOverlay` with OK/Cancel |

Host integration points (no global registration happens inside this module):

- `find_screen_definition(id)` / `screen_definition_json(id)` return one
  definition (`"settings"` / `"pause_menu"`).
- `register_screens(ScreenRegistrar, error)` forwards each definition to the
  host callback; it stops at the first callback failure and propagates its
  error text. An empty callback fails with an error.
- `load_screen_into(ScreenRuntime&, id, error)` loads one definition via
  `ScreenRuntime::load_synthetic()`.
- `localize_text(loc, key)` looks up through `LocUiRuntime` when loaded and
  falls back to the committed English `localization_fallback(key)` table, then
  the key itself.
- Node paths are exposed as constants in `settings_paths` and `pause_paths`
  (`settings_option_label_path/value_path/prev_path/next_path/toggle_path`,
  `settings_language_button_path`, `settings_page_path`).
- Screen actions: `tab.select.<general|sound|language>`,
  `setting.<key>.prev|next|toggle`, `language.select.<ui_id>`,
  `settings.defaults`, `settings.confirm`, `settings.back`,
  `settings.confirm_yes`, `settings.confirm_no`, and `pause.trick_list`,
  `pause.settings`, `pause.title`, `pause.quit`, `pause.back`,
  `pause.confirm_ok`, `pause.confirm_cancel`. Controllers pump them with
  `process_actions()` and also accept direct navigation helpers.

`PauseMenuController` focuses `TrickListButton` on `open()`. Return to Title
and Quit open the confirmation overlay with default focus Cancel (never OK);
confirming records `PauseAction::ReturnToTitle` / `QuitGame` and closes the
pause screen. Back records `PauseAction::Resume`. TrickList sets a pending host
request consumed with `take_trick_list_request()`; `take_action()` consumes
`PauseAction`.

Settings integration in the pause menu: bind a controller with
`set_settings_controller()`. The Settings button calls `open()` on the bound
controller (with a refusal message reported through its `open(&error)`), and
`settings_active()` becomes true. While active, pause input/actions are
ignored. Call `sync_embedded_settings()` once per frame: when the embedded
settings screen has closed it clears `settings_active()`, re-localizes the
pause menu (for example after a language change) and restores focus to
`SettingsButton`. Detaching the controller (`set_settings_controller(nullptr)`)
clears the active flag.

## PS4-specific policy

`ps4_settings_policy()` and `pc_only_setting_policies()` publish the platform
rules used by the controller:

- Only the 15 player-facing gameplay, audio and language options are displayed
  and editable. Display mode, resolution, graphics quality, frame rate, V-Sync
  and dynamic resolution are fixed by the PS4 system
  (`allow_display_settings_edit = false`).
- Keyboard presets, key mappings and key swaps are PC-only; PS4 play is
  controller-only (`allow_key_mapping_edit = false`).
- Reserved fields stored in `config/settings.sav` are preserved unchanged on
  save and on defaults reset (`preserve_reserved_fields_on_apply = true`):
  - `display_quality` (`qualityIndex`, `windowModeIndex`, `resolutionSizeX`,
    `resolutionSizeY`, `lastUserConfirmedResolutionSizeX`,
    `lastUserConfirmedResolutionSizeY`, `frameRateIndex`,
    `preferredFullscreenMode`, `frameRateLimit`, `bUseVSync`,
    `bUseDynamicResolution`, `borderlessRenderResolution`);
  - `keyboard_layout` (`moveKeyPreset`, `bMoveKeyPresetInitialized`,
    `autoSelectLayoutKeys`, `keyMappings`, `keySwaps`);
  - `engine_cache` (`lastCPUBenchmarkResult`, `lastGPUBenchmarkResult`,
    `audioQualityLevel`, `bBacchusDefaultsApplied`).
- Settings are written only through `PersistenceService::update_settings()`
  (which operates on the latest on-disk settings), with `sanitize` applied;
  language changes go through `PersistenceService::set_language()` so
  `save/system.sav` and `config/settings.sav` stay in sync.
- Blocked/corrupt/newer/unreadable settings or system files are never
  overwritten; the screen stays read-only and reports the refusal.
- Confirm is required before applying, the overlay defaults to `NO`, Back
  discards the draft and restores committed mixer volumes, and apply errors
  keep the draft and overlay open.

## Verification

```powershell
cmake -S . -B build/r23-host -G Ninja -DCMAKE_BUILD_TYPE=Release `
  -DCMAKE_CXX_COMPILER=g++ -DDG_BUILD_TESTS=ON
cmake --build build/r23-host --target dg_settings_ui_tests -j 8
ctest --test-dir build/r23-host -R settings_ui --output-on-failure
python tools/ci/host_test_inventory.py --build-dir build/r23-host --cxx-standard 20
```

`dg_settings_ui_tests` runs 15 headless tests covering the option registry and
schema partition, per-setting write→JSON→DGRS→load round trips, validation,
clamping and formatting, step/toggle/reset helpers, the language bridge with
`LocUiRuntime`, audio mapping and PS4 policy metadata, screen definition
registration and loading, controller edit/preview/back discard, confirm apply
with reserved-field preservation and disk reload, cancel/NoChanges/focus,
defaults reset, refusal modes, a controller→confirm→restart round trip for
every setting, the pause menu flow and embedded pause→settings→relocalize.
