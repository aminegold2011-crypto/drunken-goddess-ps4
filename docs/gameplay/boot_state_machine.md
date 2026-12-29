# Boot and startup sequence state machine (g06)

Clean-room implementation of the startup sequence evidenced by task `b15`
(`docs/gameplay/boot_sequence.md` and `analysis/gameplay/boot_sequence.json` on branch
`agent-44/b15`), wired into the `d08` state machine (`dg::core::StateMachine`).

- Module: `src/gameplay/boot_sequence.h` / `src/gameplay/boot_sequence.cpp`
- Namespace: `dg::gameplay::boot`
- CMake target: `dg_boot_sequence` (alias `dg::gameplay::boot`), linking `dg_core_state`
- Tests: `tests/test_boot_sequence.cpp` -> `dg_boot_sequence_tests` (CTest name
  `dg_boot_sequence_tests`)

The module owns orchestration, gating, deterministic timing, save write ordering, error retry
semantics and a deterministic trace. It does **not** decode real UE5 assets, read real save files
or decode MP4 video: those are supplied through the `BootAssetSource`, `BootSaveStore` and
`BootMediaPlayer` adapters by `d03`, `d09` and `d11` (or the deterministic memory/synthetic
adapters used by host tests).

## State graph

```text
[install: deferred push]
        |
        v
  boot_checks --(splash enabled && not -NOSPLASH)--> splash --> loading
        |                                                      ^
        +------------------------------------------------------+
        |
        v
     loading --(should_play_boot_flow)--> boot_notice --> boot_logo --+
        |                                                             |
        +--(should_play_boot_flow == false)---------------------------+
        |                                                             |
        v                                                             |
  language_select <---(needs_language_select)-------------------------+
        |                                                             |
        +----------------------------> title <-------------------------+
        |
  (any failure in boot_checks / loading / boot_notice / boot_logo / language_select)
        v
      error --(confirm: retry)--> boot_checks
      error --(cancel)--> clear stack + request quit
```

`title` is terminal for this module unless r01 handles a title action; Exit clears the stack and
requests quit directly. `AppQuit` (`dg::core::event_type::kAppQuit`) clears the stack and requests
quit from any boot state.

## b15 evidence baseline

| Fact used by the module | b15 evidence | Confidence |
|---|---|---|
| First/title map is `/Game/Bacchus/Maps/Boot.Boot` | `DefaultEngine.ini:2` `GameDefaultMap`, `DefaultGame.ini:526` `TitleMap`, `Boot.umap` utoc `0x9b88c` | Confirmed |
| Main gameplay map is `/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame` | `DefaultGame.ini:527` `MainGameMap` | Confirmed |
| Boot map assets / widgets / title commands exist | `BP_GameMode_Boot` `0x8c00a`, `BP_PlayerController_Boot` `0x92124`, `WB_Boot` `0xa4cf4`, `WB_LanguageSelect` `0x8c199`, `WB_Title` `0x92be2`, `WB_Title_Logo` `0x8d5e8`, `WB_Setting` `0x8167b`, `CS_Title_NewGame` `0x910bd`, `CS_Title_Continue` `0xab53f`, `CS_Title_Settings` `0x82fa0`, `CS_Title_Exit` `0xa2721` | Confirmed names/offsets |
| Boot flow is gated by `HasPlayedBootFlow` / `ShouldPlayBootFlow` / `SkipBootFlow` and can be skipped | exe `0x784a058`, `0x784a480`, `0x7868fd0`; `bSkipped` `0x784af40`, `bWasInterrupted` `0x784ad08`, `IsSkipping` `0x784e438`, `InterruptInputAction` `0x784b138` | Confirmed names; exact branch logic hypothesis |
| Notice + logo widget fields | `TextBlock_Message` `0x784b1b0`, `WaitDelayOrInput` `0x784b450`, `SkipButton` `0x784b5c0`, `HoldTime` `0x784b5d0`, `FadeInEndTime` `0x784b5e0`, `MinInputTime` `0x784b5f0`, `TimeoutSeconds` `0x784ba18`, `BootNoticeAutoAdvance` UTF-16 `0x793cd58`, `LogoMediaPlayer` `0x784b688`, `LogoMovieJP/EN/SC` `0x784b620`/`0x784b630`/`0x784b678` | Confirmed names; values unresolved |
| Logo completion hooks | `BeginLogoMovie` `0x784abb8`, `GetLocalizedLogoMovie` `0x784ac48`, `HandleLogoMovieEndReached` `0x784ace8`, `OnLogoMovieFinished` `0x784b120` | Confirmed names |
| Localized logo assets | `T_PRERENDER_OP_EN.mp4`, `T_PRERENDER_OP_JP.mp4`, `T_PRERENDER_OP_SC.mp4` under `Content/Bacchus/Movie/Logo/`; textures `MP_Logo`, `MP_Logo_Video`, `BACCHUS_logo_*`, `AA_logo`, `ZenLogo_64`; text `SYS_STARTUP_000/010` | Confirmed assets; whether MP4 or texture widget is shown is unresolved (`b15` u3) |
| First-run language selection | `NeedsFirstLanguageSelect` `0x79290d0`, `ShowFirstLanguageSelectIfNeeded` `0x784ea08`, `HandleLanguageDecided` `0x784e3f0`, `SetLanguageByIndex` `0x7929a48`, `SaveCurrentLanguageIfNotSaved` `0x79298f8`, `DeleteSavedLanguage` `0x79289d0`, `GetDefaultCulture` `0x7928c28` | Confirmed names; exact policy hypothesis |
| 15 supported languages | `DefaultGame.ini:533-547`: `en, ja, zh-Hans, zh-Hant, ko, ru, fr, de, es-ES, es-419, it, pt-BR, pl, tr, th`; display keys `SYS_05BTN_LNG_000..140` | Confirmed list and key set; key-to-language alignment inferred |
| Save module / recovery expectation | `MySaveModule` (`DefaultEngine.ini:268`), `SaveGames/`, `%s.sav`, `BCS_SystemSaveGame`, `BCS_SaveGame`; b15 checklist item 7 requires corruption recovery | Confirmed names; slot/keys unresolved (`b15` u4) |
| Splash/startup movies | `FPlatformSplash::Show()` `0x75534b0`, `WindowsApplication.ShowSplash` UTF-16 `0x69e6df0`, `-NOSPLASH` `0x69e8698`; no project splash bitmap or `StartupMovies` override | Confirmed absence of project splash asset; visual behavior unresolved |
| Online policy | Steam AppID 4150720 (`DefaultEngine.ini:190-196`), EOS settings, ` -NoEOS` `0x7554ae0`; b15 says boot/title never require online services | Confirmed switch/settings; offline-first is clean-room policy |
| Engine launch order | `.rdata` label block `0x7552b00`..`0x75541d0`: `FPlatformSplash::Show()` -> Slate -> RHI -> `CreateMoviePlayer` -> fonts/pre-load screens -> `EarlyStartupMovie` -> mount paks -> `GEngine->Start()` -> `OnFEngineLoopInitComplete` | Confirmed log labels |
| Ordered clean-room checklist | b15 `docs/gameplay/boot_sequence.md` section 9 items 6, 8, 9, 10, 11, 12, 15, 16, 17 | Reference requirements |

## Transition table and b15 mapping

| From | Trigger / guard | Actions | To | b15 evidence / rationale | Confidence |
|---|---|---|---|---|---|
| (none) | `BootFlow::install(machine)` once | Deferred `request_push(boot_checks)`; `install()` is idempotent | `boot_checks` | b15 checklist item 8 (BootFlow state machine) and d08 deferred-install contract | Clean-room integration |
| `boot_checks` | `assets` or `save_store` missing | Set `MissingDependency` error | `error` | Defensive dependency check; `b15` lists required boot assets and system save | Inferred contract |
| `boot_checks` | `validate_boot_config` fails | Set `InvalidConfig` error before save/assets | `error` | b15 checklist item 2 (config manifest) and item 6 (boot assets) | Inferred contract |
| `boot_checks` | System save `Ok` | Import `has_played_boot_flow`, `has_saved_language`, `language_code`, `has_game_save` | stay | `HasPlayedBootFlow` `0x784a058`, `BCS_SystemSaveGame`, `SystemData`; b15 section 8 | Confirmed fields; shape inferred |
| `boot_checks` | System save `NotFound` | Use default data (no boot flow played, no language) | stay | b15 section 8 first-run row | Inference |
| `boot_checks` | System save `Corrupt` or `IoError` | Recover with default data, set `save_recovered=true`, trace recovery; later save overwrites | stay | b15 checklist item 7: corruption recovery | Inferred policy |
| `boot_checks` | Saved language not in the 15-language table | Normalize saved language to "not saved"; picker is shown | stay | `NeedsFirstLanguageSelect`, `DeleteSavedLanguage`; b15 section 4 | Inferred policy |
| `boot_checks` | No valid saved language | `needs_language_select=true`; highlight = system language if supported, else `default_language` (`en`), else index 0; compute localized logo variant | stay | `NeedsFirstLanguageSelect`, `GetDefaultCulture`, `GetCurrentLanguageIndex`; b15 section 4 | Policy inferred (u5) |
| `boot_checks` | Valid saved language exists | `needs_language_select=false`; active language from save; compute logo variant | stay | b15 section 8 later-runs row | Confirmed concept; policy inferred |
| `boot_checks` | `switches.replay_boot_flow \|\| !has_played_boot_flow` | `should_play_boot_flow=true` (else false) | stay | `HasPlayedBootFlow`/`ShouldPlayBootFlow`; b15 checklist items 8/15; replay switch from item 3 | Core gate confirmed; exact skip branch hypothesis |
| `boot_checks` | `offline == false` and `initialize_online` bound | Call adapter once; false is non-fatal (`online_available=false`) | stay | `-NoEOS` `0x7554ae0`, Steam/EOS config; b15 section 7 + checklist item 16 | Policy inferred; offline default is clean-room |
| `boot_checks` | `show_splash && !switches.skip_splash` | Route to splash | `splash` | `FPlatformSplash::Show()` `0x75534b0`, `WindowsApplication.ShowSplash`, `-NOSPLASH` `0x69e8698`; b15 checklist item 5 | Optional clean-room splash; behavior inferred |
| `boot_checks` | No splash | Route to loading | `loading` | No project splash asset; `Boot.umap` loading in b15 item 6 | Inferred |
| `splash` | Confirm/Cancel and `splash_skippable` | Trace skip, route to loading | `loading` | b15 checklist item 3/5 (`-NoSplash`/skip-splash) | Inferred clean-room splash |
| `splash` | Confirm/Cancel and not skippable | Increment `ignored_inputs`, trace ignored | stay | Defensive config behavior | Inferred |
| `splash` | Update: elapsed >= `splash_seconds` | Trace `splash_timeout`, route to loading | `loading` | Splash timing unresolved; synthetic clean-room duration | Synthetic |
| `loading` | Enter | Preflight every `required_assets` with `has_asset`; any missing -> `AssetMissing`; call `begin_load` on all; any false -> `AssetLoadFailed` | stay / `error` | b15 item 6 (`Boot.umap`, `BP_GameMode_Boot`, `BP_PlayerController_Boot`, `WB_Boot`, `WB_LanguageSelect`, `WB_Title`, `WB_Title_Logo`, `WB_Setting`, `CS_Title_*`) and item 7 (atomic/versioned, recover) | Asset IDs confirmed names; preflight semantics inferred |
| `loading` | Update: poll assets; all loaded AND elapsed >= `min_loading_seconds` | If `should_play_boot_flow` -> notice; else if `needs_language_select` -> language; else -> title | `boot_notice` / `language_select` / `title` | b15 section 8 + checklist items 9/10/15; map/asset load before boot flow in section 1 | Sequencing hypothesis grounded in b15 |
| `loading` | Update: elapsed >= `load_timeout_seconds` before all loaded | Set `AssetLoadTimeout` with loaded/total detail | `error` | No explicit original timeout string; defensive clean-room policy | Inferred |
| `boot_notice` | Enter | Trace notice text key/value (`notice_text` override or `notice_text_key`) and auto-advance flag | stay | `TextBlock_Message` `0x784b1b0`, `SYS_STARTUP_000/010`, `BootNoticeAutoAdvance` UTF-16 `0x793cd58` | Confirmed fields; text unresolved (u1) |
| `boot_notice` | Confirm/Cancel before `min_input_seconds` | Increment `ignored_inputs`, trace ignored | stay | `MinInputTime` `0x784b5f0`, `bSkipped` `0x784af40`, `WaitDelayOrInput` `0x784b450` | Timing gate inferred; value synthetic |
| `boot_notice` | Confirm/Cancel at/after `min_input_seconds` | Increment `notice_skips`, trace skip, enter logo | `boot_logo` | `SkipButton` `0x784b5c0`, `InterruptInputAction` `0x784b138`, `IsSkipping` `0x784e438`; b15 section 3 | Confirmed concept; exact gate value unresolved |
| `boot_notice` | Update: `notice_auto_advance` and elapsed >= `hold_seconds` | Trace hold_time advance, enter logo | `boot_logo` | `BootNoticeAutoAdvance`, `HoldTime` `0x784b5d0`, `FadeInEndTime` `0x784b5e0` | Confirmed fields; values unresolved (u3) |
| `boot_notice` | Update: `!notice_auto_advance` and elapsed >= `timeout_seconds` | Trace timeout advance, enter logo | `boot_logo` | `TimeoutSeconds` `0x784ba18`, `BootNoticeAutoAdvance` | Confirmed fields; semantics inferred |
| `boot_logo` | Enter | Select localized URI by active language, call `media->play(uri, fallback_duration)`; false -> `MediaPlaybackFailed` | stay / `error` | `BeginLogoMovie`, `GetLocalizedLogoMovie`, `LogoMovieJP/EN/SC`, `LogoMediaPlayer`, `T_PRERENDER_OP_{EN,JP,SC}.mp4` | URI abstraction confirmed assets; MP4 vs texture unresolved (u3) |
| `boot_logo` | Confirm/Cancel before `min_input_seconds` | Increment `ignored_inputs`, trace ignored | stay | `MinInputTime` `0x784b5f0`, `bSkipped` | Gate inferred |
| `boot_logo` | Confirm/Cancel at/after `min_input_seconds` | Increment `logo_skips`, trace skip, call `media->stop()`, complete flow | `language_select` / `title` | `bSkipped`, `bWasInterrupted`, `IsSkipping`, `HandleLogoMovieEndReached` | Confirmed names; behavior inferred |
| `boot_logo` | Update: media reports `Finished` | Trace `logo_finished`, complete flow | `language_select` / `title` | `OnLogoMovieFinished` `0x784b120`, `HandleLogoMovieEndReached` `0x784ace8` | Confirmed hooks; exact backend behavior unresolved (u7) |
| `boot_logo` | Update: media reports `Failed` or `Stopped` | Set `MediaPlaybackFailed` | `error` | Defensive handling for `LogoMediaPlayer`; b15 open question u7 | Inferred |
| `boot_logo` | Complete flow (finished or skipped) | Transactionally set `has_played_boot_flow=true`, save system data (failure -> `SaveWriteFailed`), then route language if `needs_language_select`, else title | `language_select` / `title` | `HasPlayedBootFlow`/`ShouldPlayBootFlow`; b15 section 8 save row and checklist items 11/15 | Write point inferred; save fields confirmed names |
| `language_select` | Navigate Up/Left or Down/Right | Move highlight -1/+1 wrapping across 15 languages; highlight only (active language unchanged) | stay | `WB_LanguageSelect` `0x8c199`, 15-language list `DefaultGame.ini:533-547`, `SetLanguageByIndex` `0x7929a48` | Navigation mapping inferred clean-room |
| `language_select` | Cancel | Increment `ignored_inputs`, trace ignored | stay | First language select is required; `b15` section 4 does not define cancel | Inferred |
| `language_select` | Confirm, `apply_language` returns false | Set `LanguageApplyFailed`; no save | `error` | `HandleLanguageDecided`, `SetLanguageByIndex`, `SaveCurrentLanguageIfNotSaved`; b15 section 4 | Inferred transactional policy |
| `language_select` | Confirm, save returns false | Set `SaveWriteFailed`; in-memory data unchanged | `error` | `SaveCurrentLanguageIfNotSaved` `0x79298f8`; b15 checklist item 11 | Inferred transactional policy |
| `language_select` | Confirm, apply + save succeed | Store `has_saved_language=true`, `language_code`; update active language and logo variant; clear `needs_language_select`; route title | `title` | `SaveCurrentLanguageIfNotSaved`, `GetLocalizedLogoMovie`; b15 checklist items 11/12 | Confirmed concepts; order inferred |
| `title` | Enter | Set `title_reached=true`, enable Continue iff `has_game_save`; reset selection to New Game if Continue disabled | stay | `WB_Title` `0x92be2`, `WB_Title_Logo` `0x8d5e8`, `CS_Title_*`; b15 section 5 | Menu composition inferred |
| `title` | Navigate Up/Down | Wrap through NewGame, Continue, Settings, Exit, skipping Continue when `!has_game_save` | stay | `CS_Title_NewGame/Continue/Settings/Exit`; b15 section 5 | Order and skip policy inferred |
| `title` | Cancel | Increment `ignored_inputs`, trace ignored | stay | No back action defined on title | Inferred |
| `title` | Confirm NewGame / Continue / Settings | Set `has_title_action=true`, `last_title_action`; invoke `callbacks.on_title_action(machine, action)`; r01 may defer push/replace/pop | stay (r01 controls) | b15 section 12/checklist item 12; `MainGameMap` `DefaultGame.ini:527`; Settings `WB_Setting` + `SettingMenuWidgetClass` `DefaultGame.ini:524` | Handoff contract clean-room; Continue-enabled inference flagged (b15 section 5 says unverified) |
| `title` | Confirm Exit | Trace `title_exit`, clear stack, request quit (no callback) | empty machine | `CS_Title_Exit` `0xa2721` | Clean-room handling; Exit asset confirmed |
| `error` | Enter | Publish `on_error(BootError)` callback and trace error detail | stay | b15 checklist item 7 (corruption recovery), error handling in brief | Clean-room contract |
| `error` | Confirm | Increment `error_retries`, clear error, retry from `boot_checks` | `boot_checks` | Retry policy from brief; `SaveGames/` recovery expectation in b15 item 7 | Inferred |
| `error` | Cancel | Trace `error_cancel`, clear stack, request quit | empty machine | Defensive policy | Inferred |
| any boot state | `kAppQuit` event | Trace quit, clear stack, request quit | empty machine | Core app lifecycle event `dg::core::event_type::kAppQuit` | Clean-room contract |

## Save, timing, and trace semantics

- **First-run condition**: `should_play_boot_flow = replay_boot_flow || !has_played_boot_flow`.
  `has_played_boot_flow` becomes true and is saved only after the logo finishes or is skipped. If the
  save fails the state machine enters `error` and does not route to title; retry re-runs checks.
- **Language condition**: `needs_language_select = !(has_saved_language && language supported)`.
  Confirming applies culture before saving; a rejected culture (`apply_language` false) or save
  failure leaves persisted state unchanged. Unsupported saved cultures are normalized to "not
  saved" so the picker reappears.
- **Corrupt/partial saves**: `Corrupt`/`IoError` load results recover clean default data, set
  `save_recovered=true`, and the next successful flow/language save overwrites the bad slot.
  `BootErrorCode::SaveReadFailed` exists in the enum for future strict policies but is not emitted
  by the default recovery path.
- **Timing model**: all durations are synthetic defaults in `BootTiming` (seconds):
  `splash_seconds=0.10`, `min_loading_seconds=0.05`, `load_timeout_seconds=10.0`,
  `fade_in_seconds=0.25`, `hold_seconds=0.75`, `min_input_seconds=0.50`, `timeout_seconds=5.0`,
  `logo_fallback_duration_seconds=1.5`. `validate_boot_config` enforces finite/non-negative values,
  `load_timeout >= min_loading`, `fade_in <= hold <= timeout`, and `min_input <= timeout`. These
  values are placeholder scheduling constants only; exact cooked values remain b15 open questions.
- **Trace**: every enter/exit/event/decision appends `{tick, sequence, action, state, detail}`.
  `BootFlow::format_trace` renders `<sequence>|<tick>|<action>|<state>[|<detail>]` lines joined by
  `\n`; `BootFlow::hash_trace` returns a 16-char lowercase FNV-1a 64-bit hex digest of that text.
  Traces are deterministic for a fixed config/options/adapter script and used by tests/CI.

## r01 integration

```cpp
dg::gameplay::boot::BootConfig config = dg::gameplay::boot::BootConfig::game_defaults();
dg::gameplay::boot::BootOptions options;
options.switches = dg::gameplay::boot::parse_boot_switches(argv);
options.system_language_code = platform_ui_language;

dg::gameplay::boot::BootDependencies deps;
deps.assets = asset_source;       // d03 adapter; defaults to MemoryBootAssetSource
deps.save_store = save_store;     // d09 adapter; defaults to MemoryBootSaveStore
deps.media = media_player;        // d11 adapter; defaults to SyntheticBootMediaPlayer
deps.callbacks.apply_language = [](std::string_view code) { return apply_culture(code); };
deps.callbacks.on_title_action = [](dg::core::StateMachine& sm, TitleAction action) {
    // NewGame/Continue: sm.request_replace(gameplay_state)
    // Settings: sm.request_push(settings_overlay)
};
deps.callbacks.on_error = [](const dg::boot::BootError& e) { show_boot_error(e); };

auto boot = std::make_shared<dg::gameplay::boot::BootFlow>(
    std::move(config), std::move(options), std::move(deps));
boot->install(machine);           // deferred push; idempotent
// Drive machine.step(dt) from GameLoop. Push kMenuConfirm/kMenuCancel/kAppQuit
// and navigate events 1100..1103 from input mapping.
```

- `BootContext` (reachable via `BootFlow::context()`) exposes the live phase, active language,
  selected language index, logo variant/URI, title selection/result, save counters, error and trace
  for UI/r01.
- Title New Game/Continue/Settings never mutate the state stack inside the boot module; r01 owns
  the callback and may call `machine.request_push/request_replace/request_pop`. Exit is handled
  internally as clear+quit. Settings overlays can be pushed and popped while `title` remains on the
  stack (covered by test `r01_handoff_can_push_settings_overlay_and_replace_gameplay`).
- `install_boot_flow(machine, ctx)` is the lower-level entry point when r01 constructs `BootContext`
  directly. `BootFlow` fills deterministic defaults for unbound adapters so headless host runs work
  out of the box.

## Assumptions and inferred behavior

Every item below is **not** proven by b15 bytes and is explicitly labeled inferred in code/tests:

1. **Language display key mapping** (`SYS_05BTN_LNG_000..140` assigned sequentially to the 15 listed
   cultures) — b15 confirms the 15 cultures and the 15-key set but not which key names each culture.
2. **Default/fallback language policy** — `en` fallback plus system-language seed for the first
   picker highlight; `GetDefaultCulture` behavior is unresolved (b15 u5). Unsupported saved cultures
   force the picker.
3. **Logo variant mapping** — `ja -> JP`, `zh-Hans`/`zh-Hant -> SC`, everything else `EN`; inferred
   from the three `LogoMovie*`/`T_PRERENDER_OP_*` variants and b15 checklist item 9.
4. **Logo media route** — module plays one logical MP4 URI (`Movie/Logo/T_PRERENDER_OP_*.mp4`)
   through `BootMediaPlayer`. Original may use `MP_Logo`/`MP_Logo_Video` textures or a different
   timing/path (b15 u3); adapter can map URI to either backend.
5. **Notice/logo timing** — all `BootTiming` defaults are synthetic; `BootNoticeAutoAdvance=true`
   default is inferred from the property name (`u3`).
6. **Notice text** — default key `SYS_STARTUP_000`; actual localized text is supplied by
   `BootOptions.notice_text` or r05 localization (`u1`). No invented disclaimer text is embedded.
7. **Boot map load/asset preflight** — logical asset identifiers mirror the 12 confirmed boot/title
   assets; preflight-before-load and timeout behavior are clean-room contracts.
8. **Splash** — disabled by default because no project splash asset/`StartupMovies` exists; optional
   clean-room splash supports `-NOSPLASH`/skip-splash and synthetic timeout.
9. **Save shape and recovery** — `BootSystemData` is a minimal projection of `BCS_SystemSaveGame`
   (`has_played_boot_flow`, language, game-save presence); real slot/filename/keys are unresolved
   (`u4`). Corrupt/IoError saves recover to defaults rather than blocking boot.
10. **Boot flow write point** — marking `HasPlayedBootFlow=true` after notice+logo completion was
    chosen; b15 does not expose the exact compiled write point. Saving language on picker confirm
    is transactional and happens before entering title.
11. **Online policy** — offline by default (`BootSwitches.offline=true`), `-NoEOS` maps to offline,
    and optional online init is non-fatal. Steam/EOS integration belongs to online/runtime tasks.
12. **Title menu** — order New Game, Continue, Settings, Exit and disabling Continue when no game
    save exist are inferred from `CS_Title_*` asset names; b15 explicitly marks Continue availability
    without a save as unverified. Cancel on title is ignored.
13. **Input mapping** — navigation events are `1100..1103` in the gameplay-reserved range
    (`core/event.h`), confirm/cancel/quit reuse `kMenuConfirm`/`kMenuCancel`/`kAppQuit`; mapping from
    specific D-pad/PS4 buttons is owned by input tasks (`d06/d07/r01`).
14. **Window title behavior** (`BacchusBootWindowTitle`/`LastWindowTitle`, b15 u6) is out of scope
    for this module; no window title is changed.
15. **Trace and hash** are clean-room diagnostics, not original behavior.

## Open questions carried from b15

- `u1`: exact localized notice/disclaimer wording (`SYS_STARTUP_000/010`, `DA_LocalizeTextData_*`).
- `u2`: compiled settings CDO defaults (out of scope for g06; owned by settings/title tasks).
- `u3`: whether logo uses MP4 or media-player texture widgets, exact timing constants and skip
  policy on later runs; current module supports either through `BootMediaPlayer`.
- `u4`: exact `MySaveModule`/`BCS_SystemSaveGame` slot filename and keys; `d09` owns the real store.
- `u5`: exact `GetDefaultCulture` behavior and whether later runs briefly replay the logo; current
  policy is straight to title when `has_played_boot_flow && has_saved_language`.
- `u6`: window title boot override/restore (`SYS_WINDOW_TITLE_010`) — UI/platform task.
- `u7`: Windows/PS4 media backend, codec and end-of-movie signaling; `d11` implements
  `BootMediaPlayer` and maps its `Finished`/`Failed` status into this state machine.
