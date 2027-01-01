# Boot and startup sequence state machine (g06, updated by b18)

Clean-room implementation of the startup sequence evidenced by task `b15`
(`docs/gameplay/boot_sequence.md` and `analysis/gameplay/boot_sequence.json` on branch
`agent-44/b15`), wired into the `d08` state machine (`dg::core::StateMachine`), and updated with
the b18 resolution/narrowing of open questions `u1..u7` (`analysis/gameplay/boot_b18_evidence.json`
and the committed derived probe extract `analysis/gameplay/boot_b18_state_probe.json`).

- Module: `src/gameplay/boot_sequence.h` / `src/gameplay/boot_sequence.cpp`
- Namespace: `dg::gameplay::boot`
- CMake target: `dg_boot_sequence` (alias `dg::gameplay::boot`), linking `dg_core_state`
- Tests: `tests/test_boot_sequence.cpp` -> `dg_boot_sequence_tests` (CTest name
  `dg_boot_sequence_tests`); config/schema tests in `tests/assets/test_compile_config_data.py`
- Generated config: `data/config/boot_config.json` (schema
  `schemas/config/boot_config.schema.json`, compiled by `tools/assets/compile_config_data.py`)

The module owns orchestration, gating, deterministic timing, save write ordering, error retry
semantics and a deterministic trace. It does **not** decode real UE5 assets, read real save files
or decode MP4 video: those are supplied through the `BootAssetSource`, `BootSaveStore` and
`BootMediaPlayer` adapters by `d03`, `d09` and `d11` (or the deterministic memory/synthetic
adapters used by host tests).

## State graph (fix01: observed original order)

Fresh-launch order confirmed against the original p49/a34 captures and p02:
`boot_checks -> loading -> language_select -> boot_notice -> splash -> boot_logo -> title`.
`loading` and `boot_checks` are host preflight phases that draw no frame; the
first visible frame is Language Select. Splash was moved after Legal Notice and
before the localized logo movie (previously it was routed from `boot_checks`).

```text
[install: deferred push]
        |
        v
  boot_checks --(always; checks assets/save/config)--> loading
        |                                               |
        |  (missing asset / load timeout)               +--(needs_language_select)--> language_select
        |                                               |                                  |
        |                                               |  (confirm: apply+save)           |
        |                                               |                                  v
        |                                               +--(all loaded && elapsed >= min_loading_seconds)--> route_to_boot_stage
        v                                                                                                   |
      error --(confirm: retry)--> boot_checks                                                                 v
      error --(cancel)--> clear stack + request quit        route_to_boot_stage:
                                                              !should_play_boot_flow -> title
                                                              should_play_boot_flow  -> boot_notice
                                                                  --(Confirm/Cancel at/after min_input_seconds;
                                                                     never auto-advances when notice_auto_advance=false)-->
                                                              [splash when show_splash && !skip_splash]
                                                                  --(elapsed >= splash_lead_in + splash_seconds,
                                                                     or Confirm/Cancel at/after splash_lead_in)-->
                                                              boot_logo
                                                                  --(media Finished, or Confirm/Cancel at/after min_input_seconds;
                                                                     saves has_played_boot_flow)-->
                                                              title
```

`title` is terminal for this module unless r01 handles a title action; Exit clears the stack and
requests quit directly. `AppQuit` (`dg::core::event_type::kAppQuit`) clears the stack and requests
quit from any boot state.

## b15 evidence baseline (selected from b18)

| Fact used by the module | b15/b18 evidence | Confidence |
|---|---|---|
| First/title map is `/Game/Bacchus/Maps/Boot.Boot` | `DefaultEngine.ini:2` `GameDefaultMap`, `DefaultGame.ini:526` `TitleMap`, `Boot.umap` utoc `0x9b88c` | Confirmed |
| Main gameplay map is `/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame.LV_Sandbox_MainGame` | `DefaultGame.ini:527` `MainGameMap` | Confirmed |
| Boot map assets / widgets / title commands exist | `BP_GameMode_Boot` `0x8c00a`, `BP_PlayerController_Boot` `0x92124`, `WB_Boot` `0xa4cf4`, `WB_LanguageSelect` `0x8c199`, `WB_Title` `0x92be2`, `WB_Title_Logo` `0x8d5e8`, `WB_Setting` `0x8167b`, `CS_Title_NewGame` `0x910bd`, `CS_Title_Continue` `0xab53f`, `CS_Title_Settings` `0x82fa0`, `CS_Title_Exit` `0xa2721` | Confirmed names/offsets |
| Boot flow is gated by `HasPlayedBootFlow` / `ShouldPlayBootFlow` / `SkipBootFlow` and can be skipped | exe `0x784a058`, `0x784a480`, `0x7868fd0`; `bSkipped` `0x784af40`, `bWasInterrupted` `0x784ad08`, `IsSkipping` `0x784e438`, `InterruptInputAction` `0x784b138`; `BCS_BootFlowSubsystem` reflects zero own properties (b18) | Confirmed names; exact branch logic still hypothesis (u5) |
| Boot notice widget fields | `BCS_BootNoticeWidget` reflects `Start`, `SkipButton`, `HoldTime`, `FadeInEndTime`, `MinInputTime`, `LogoMovieJP/EN/SC`, `LogoMediaPlayer` (9 props, b18 state_probe); WB_Boot CDO serializes object refs only, no float timings | Confirmed fields; CDO float values unresolved (u2) |
| Boot notice heading/body keys | `WB_Boot` `TextBlock_Heading.Text` -> `DA_LocalizeTextData_UI` `SYS_ATTENTION_010` ("A Request from Hell's Bar"), `TextBlock_Body.Text` -> `SYS_ATTENTION_020` (alcohol/responsibility notice), each with 15 localized strings (b18) | Confirmed (u1) |
| Notice animation timeline | `WB_Boot` `Start_INST` (export 41): Attention + Fam `RenderOpacity` keys at ticks 0/30000/300000/330000 = 0.0/1.0/1.0/0.0 at `tick_resolution` 60000 ticks/s; Fam rotation 0/0/90 deg and scale 1/1/0; playback range 0..330001 exclusive; `display_rate` 20/1 (b18) | Confirmed animation metadata; BCS_BootNoticeWidget `HoldTime`/`FadeInEndTime`/`MinInputTime`/`TimeoutSeconds` CDO defaults unresolved (u2) |
| Boot media flow | `RequestStart` opens `T_FAM_STANDBY_A_TYPEC_07` on `FamMediaPlayer` (`MP_Boot_Fam`, `MI_Boot_Fam_ChromaKey`) and plays `Start_INST`; on finish closes Fam, runs `Play LogoMovie` -> `GetLocalizedLogoMovie` -> `OpenSourceLatent` localized `FileMediaSource` -> `SetVisibility(AA_logo, HitTestInvisible=3)` -> `BeginLogoMovie(MediaPlayer/MP_Logo)`; `AA_logo` is Collapsed and uses `MP_Logo_Video_Mat`; `OnLogoMovieFinished(bSkipped)` calls `OnFinishFadeOut` (b18 Kismet + WB_Boot.json) | Confirmed flow (u3) |
| Localized logo assets | `T_PRERENDER_OP_EN.mp4`, `T_PRERENDER_OP_JP.mp4`, `T_PRERENDER_OP_SC.mp4` under `Content/Bacchus/Movie/Logo/` (1920x1080 H.264 High@L4.2 24 fps, 973 frames, 40.541667 s, AAC-LC 48 kHz stereo, moov-before-mdat). `SYS_STARTUP_000/010` are unrelated System-table entries ("Pact sealed." / "Welcome to Hell.") (b18) | Confirmed containers; runtime decode not executed (u7) |
| Logo culture switch | `WB_Title_Logo.Update Image` switches with `KismetStringLibrary:NotEqual_StriStri` on exact case-insensitive `en` -> EN (index 0), `ja` -> JP (index 1), `zh-Hans` -> SC (index 2), default EN; `zh-Hant`/`zh`/`jp` are not aliases (b18) | Confirmed (u5) |
| First-run language selection | `NeedsFirstLanguageSelect` `0x79290d0`, `ShowFirstLanguageSelectIfNeeded` `0x784ea08`, `HandleLanguageDecided` `0x784e3f0`, `SetLanguageByIndex` `0x7929a48`, `SaveCurrentLanguageIfNotSaved` `0x79298f8`, `DeleteSavedLanguage` `0x79289d0`, `GetDefaultCulture` `0x7928c28` | Confirmed names; exact policy hypothesis (u5) |
| 15 supported languages | `DefaultGame.ini:533-547`: `en, ja, zh-Hans, zh-Hant, ko, ru, fr, de, es-ES, es-419, it, pt-BR, pl, tr, th`; display keys `SYS_05BTN_LNG_000..140` | Confirmed list and key set; key-to-language alignment inferred |
| Save module / recovery expectation | `MySaveModule` (`DefaultEngine.ini:268`), `SaveGames/` and `%s.sav` exe strings; `BCS_SystemSaveGame` reflects only `SaveDataVersion: IntProperty` and `CultureName: StrProperty` (b18 state_probe); `SystemData`/`LastWindowTitle`/`NoLanguageSelect` are candidate strings only | Confirmed class/props; system slot filename and native storage keys unresolved (u4) |
| Splash/startup movies | `FPlatformSplash::Show()` `0x75534b0`, `WindowsApplication.ShowSplash` UTF-16 `0x69e6df0`, `-NOSPLASH` `0x69e8698`; no project splash bitmap or `StartupMovies` override | Confirmed absence of project splash asset; visual behavior unresolved |
| Online policy | Steam AppID 4150720 (`DefaultEngine.ini:190-196`), EOS settings, ` -NoEOS` UTF-16 `0x7554ae0` (token at `0x7554ae2`); b15 says boot/title never require online services | Confirmed switch/settings; offline-first is clean-room policy |
| Window title strings | Shipping exe UTF-16: `LastWindowTitle` `0x7554a70`/`0x7939c68`, `BacchusBootWindowTitle` `0x7554af0`, `BacchusBoot` `0x7554b20`, `SYS_WINDOW_TITLE_010` `0x7939be0`, `SystemData` `0x7939c88`; `DA_LocalizeTextData_System` `SYS_WINDOW_TITLE_010` (en "Drunken Goddess Reflux", ja "PUKEY GODDESS SHOT TRICK"), `SYS_WINDOW_TITLE_020` also exists | Confirmed strings/offsets; override/restore logic unproven (u6) |
| Engine launch order | `.rdata` label block `0x7552b00`..`0x75541d0`: `FPlatformSplash::Show()` -> Slate -> RHI -> `CreateMoviePlayer` -> fonts/pre-load screens -> `EarlyStartupMovie` -> mount paks -> `GEngine->Start()` -> `OnFEngineLoopInitComplete` | Confirmed log labels |
| Ordered clean-room checklist | b15 `docs/gameplay/boot_sequence.md` section 9 items 6, 8, 9, 10, 11, 12, 15, 16, 17 | Reference requirements |

## Transition table and b15/b18 mapping

| From | Trigger / guard | Actions | To | Evidence / rationale | Confidence |
|---|---|---|---|---|---|
| (none) | `BootFlow::install(machine)` once | Deferred `request_push(boot_checks)`; `install()` is idempotent | `boot_checks` | b15 checklist item 8 (BootFlow state machine) and d08 deferred-install contract | Clean-room integration |
| `boot_checks` | `assets` or `save_store` missing | Set `MissingDependency` error | `error` | Defensive dependency check; `b15` lists required boot assets and system save | Inferred contract |
| `boot_checks` | `validate_boot_config` fails | Set `InvalidConfig` error before save/assets | `error` | b15 checklist item 2 (config manifest) and item 6 (boot assets); b18 adds notice table/heading/body keys | Inferred contract |
| `boot_checks` | System save `Ok` | Import `has_played_boot_flow`, `has_saved_language`, `language_code`, `has_game_save` | stay | `HasPlayedBootFlow`, `BCS_SystemSaveGame` (`SaveDataVersion`/`CultureName` only, u4), `SystemData`; b15 section 8 | Confirmed fields; shape inferred |
| `boot_checks` | System save `NotFound` | Use default data (no boot flow played, no language) | stay | b15 section 8 first-run row | Inference |
| `boot_checks` | System save `Corrupt` or `IoError` | Recover with default data, set `save_recovered=true`, trace recovery; later save overwrites | stay | b15 checklist item 7: corruption recovery | Inferred policy |
| `boot_checks` | Saved language not in the 15-language table | Normalize saved language to "not saved"; picker is shown | stay | `NeedsFirstLanguageSelect`, `DeleteSavedLanguage`; b15 section 4 | Inferred policy |
| `boot_checks` | No valid saved language | `needs_language_select=true`; highlight = system language if supported, else `default_language` (`en`), else index 0; compute localized logo variant via confirmed exact `en`/`ja`/`zh-Hans` switch | stay | `NeedsFirstLanguageSelect`, `GetDefaultCulture`, `GetCurrentLanguageIndex`; `WB_Title_Logo.Update Image` (u5) | Highlight policy inferred; logo switch confirmed |
| `boot_checks` | Valid saved language exists | `needs_language_select=false`; active language from save; compute logo variant via exact switch | stay | b15 section 8 later-runs row; `WB_Title_Logo.Update Image` (u5) | Confirmed logo switch; policy inferred |
| `boot_checks` | `switches.replay_boot_flow \|\| !has_played_boot_flow` | `should_play_boot_flow=true` (else false) | stay | `HasPlayedBootFlow`/`ShouldPlayBootFlow`; b15 checklist items 8/15; replay switch from item 3 | Core gate confirmed; exact skip branch hypothesis (u5) |
| `boot_checks` | `offline == false` and `initialize_online` bound | Call adapter once; false is non-fatal (`online_available=false`) | stay | `-NoEOS` `0x7554ae0`, Steam/EOS config; b15 section 7 + checklist item 16 | Policy inferred; offline default is clean-room |
| `boot_checks` | Always after checks/online init (fix01) | Record gate flags; route to loading | `loading` | p49/a34 fresh-launch order: Language Select is the first visible frame, splash comes after Legal Notice | Confirmed by p49/a34 capture |
| `splash` | Confirm/Cancel before `splash_lead_in_seconds` | Increment `ignored_inputs`, trace ignored | stay | Original dark lead-in is not skippable (p49/a34, fix01) | Observed capture timing |
| `splash` | Confirm/Cancel at/after `splash_lead_in_seconds` and `splash_skippable` | Trace skip, mark `splash_completed`, route to next boot stage | `boot_logo` / next stage | b15 checklist item 3/5 (`-NoSplash`/skip-splash) | Inferred skippable window |
| `splash` | Confirm/Cancel at/after lead-in and not skippable | Increment `ignored_inputs`, trace ignored | stay | Defensive config behavior | Inferred |
| `splash` | Update: elapsed >= `splash_lead_in_seconds + splash_seconds` | Trace `splash_timeout`, mark `splash_completed`, route to next boot stage | `boot_logo` / next stage | Dark lead-in + white Alliance Arts card duration bounded by p49/a34 captures (fix01) | Observed capture timing |
| `loading` | Enter | Preflight every `required_assets` with `has_asset`; any missing -> `AssetMissing`; call `begin_load` on all; any false -> `AssetLoadFailed` | stay / `error` | b15 item 6 (`Boot.umap`, `BP_GameMode_Boot`, `BP_PlayerController_Boot`, `WB_Boot`, `WB_LanguageSelect`, `WB_Title`, `WB_Title_Logo`, `WB_Setting`, `CS_Title_*`) and item 7 (atomic/versioned, recover) | Asset IDs confirmed names; preflight semantics inferred |
| `loading` | Update: poll assets; all loaded AND elapsed >= `min_loading_seconds` | If `needs_language_select` -> language_select; else `route_to_boot_stage` (`boot_notice` if `should_play_boot_flow`, else `title`) | `language_select` / `boot_notice` / `title` | p49/a34 fresh-launch order (Language Select before Legal Notice); b15 section 8 + checklist items 9/10/15 | Observed order |
| `loading` | Update: elapsed >= `load_timeout_seconds` before all loaded | Set `AssetLoadTimeout` with loaded/total detail | `error` | No explicit original timeout string; defensive clean-room policy | Inferred |
| `boot_notice` | Enter | Trace notice source (`table=DA_LocalizeTextData_UI heading=SYS_ATTENTION_010 body=SYS_ATTENTION_020` when no override) and auto-advance flag | stay | WB_Boot `TextBlock_Heading`/`TextBlock_Body` bindings (u1); `Start_INST` timeline (u2); `BootNoticeAutoAdvance` UTF-16 `0x793cd58` | Confirmed keys/timeline; override seam and auto-advance policy inferred |
| `boot_notice` | Confirm/Cancel before `min_input_seconds` | Increment `ignored_inputs`, trace ignored | stay | `MinInputTime` reflected on `BCS_BootNoticeWidget`; `bSkipped`, `WaitDelayOrInput`; `Start_INST` has no input gate metadata | Timing gate inferred; CDO value synthetic |
| `boot_notice` | Confirm/Cancel at/after `min_input_seconds` | Increment `notice_skips`, mark `notice_completed`, `route_to_boot_stage` (splash if enabled, else logo) | `splash` / `boot_logo` / next stage | `SkipButton` (`WB_Common_SkipButton_C`), `InterruptInputAction`, `IsSkipping`; p49/a34 ENTER dismissal at 43.2 s; b15 section 3 | Confirmed interaction |
| `boot_notice` | Update: `notice_auto_advance` and elapsed >= `hold_seconds` | Trace hold_time advance, mark `notice_completed`, `route_to_boot_stage` | next stage | `Start_INST` 0.5 s fade-in + 4.5 s hold + 0.5 s fade-out = 5.5 s animation (u2); opt-in only (default `false`) | Animation timeline confirmed; auto-advance disabled by default |
| `boot_notice` | Update: `!notice_auto_advance` | No timeout; wait indefinitely for user Confirm/Cancel | stay | Original Legal Notice waits for ENTER (p49/a34: shown 41.5 s, dismissed 43.2 s); fix01 removed the old forced timeout | Observed original behavior |
| `boot_logo` | Enter | Select localized URI/logo variant by confirmed switch, call `media->play(uri, fallback_duration)`; false -> `MediaPlaybackFailed` | stay / `error` | `RequestStart` Fam clip -> `Play LogoMovie` -> `GetLocalizedLogoMovie` -> `OpenSourceLatent` -> `BeginLogoMovie(MediaPlayer/MP_Logo)`; `AA_logo`/`MP_Logo_Video_Mat`; `T_PRERENDER_OP_*` MP4 (u3/u5/u7) | Confirmed media path; adapter mapping to PS4 decoder is clean-room |
| `boot_logo` | Confirm/Cancel before `min_input_seconds` | Increment `ignored_inputs`, trace ignored | stay | `MinInputTime` reflected; `bSkipped` | Gate inferred |
| `boot_logo` | Confirm/Cancel at/after `min_input_seconds` | Increment `logo_skips`, trace skip, call `media->stop()`, complete flow | `title` (or `language_select` only if a direct caller still needs it) | `bSkipped`, `bWasInterrupted`, `IsSkipping`, `HandleLogoMovieEndReached`; `OnLogoMovieFinished(bSkipped)` calls `OnFinishFadeOut` | Confirmed hooks; exact skip edge behavior inferred |
| `boot_logo` | Update: media reports `Finished` | Trace `logo_finished`, complete flow | `title` (or `language_select` only if a direct caller still needs it) | `OnLogoMovieFinished`, `OnFinishFadeOut`, `HandleLogoMovieEndReached` (u3) | Confirmed hooks; backend behavior unresolved (u7) |
| `boot_logo` | Update: media reports `Failed` or `Stopped` | Set `MediaPlaybackFailed` | `error` | Defensive handling for `LogoMediaPlayer`; b15 open question u7 | Inferred |
| `boot_logo` | Complete flow (finished or skipped) | Transactionally set `has_played_boot_flow=true`, save system data (failure -> `SaveWriteFailed`), mark `logo_completed`, then `route_to_boot_stage` -> title | `title` / next stage | `HasPlayedBootFlow`/`ShouldPlayBootFlow`; b15 section 8 save row and checklist items 11/15 | Write point inferred; save fields confirmed names |
| `language_select` | Navigate Up/Left or Down/Right | Move highlight -1/+1 wrapping across 15 languages; highlight only (active language unchanged) | stay | `WB_LanguageSelect` `0x8c199`, 15-language list `DefaultGame.ini:533-547`, `SetLanguageByIndex` `0x7929a48` | Navigation mapping inferred clean-room |
| `language_select` | Cancel | Increment `ignored_inputs`, trace ignored | stay | First language select is required; `b15` section 4 does not define cancel | Inferred |
| `language_select` | Confirm, `apply_language` returns false | Set `LanguageApplyFailed`; no save | `error` | `HandleLanguageDecided`, `SetLanguageByIndex`, `SaveCurrentLanguageIfNotSaved`; b15 section 4 | Inferred transactional policy |
| `language_select` | Confirm, save returns false | Set `SaveWriteFailed`; in-memory data unchanged | `error` | `SaveCurrentLanguageIfNotSaved` `0x79298f8`; b15 checklist item 11 | Inferred transactional policy |
| `language_select` | Confirm, apply + save succeed | Store `has_saved_language=true`, `language_code`; update active language and logo variant; clear `needs_language_select`; `route_to_boot_stage` (notice if should play boot flow, else title) | `boot_notice` / `title` | `SaveCurrentLanguageIfNotSaved`, `GetLocalizedLogoMovie`; p49/a34 order (Language Select -> Legal Notice); b15 checklist items 11/12 | Observed order |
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
  Fresh profiles resolve Language Select before the boot flow (p49/a34), so the flow order is
  language_select (if needed) -> boot_notice -> [splash] -> boot_logo -> title.
- **Language condition**: `needs_language_select = !(has_saved_language && language supported)`.
  Confirming applies culture before saving; a rejected culture (`apply_language` false) or save
  failure leaves persisted state unchanged. Unsupported saved cultures are normalized to "not
  saved" so the picker reappears. Confirming Language Select routes through `route_to_boot_stage`
  (Legal Notice next on a fresh profile, Title on a returned profile).
- **Logo variant**: `logo_variant_for_language` mirrors the confirmed `WB_Title_Logo.Update Image`
  switch: exact case-insensitive `ja` -> JP, `zh-Hans` -> SC, everything else (including `zh-Hant`,
  `zh`, `jp`) -> EN.
- **Corrupt/partial saves**: `Corrupt`/`IoError` load results recover clean default data, set
  `save_recovered=true`, and the next successful flow/language save overwrites the bad slot.
  `BootErrorCode::SaveReadFailed` exists in the enum for future strict policies but is not emitted
  by the default recovery path.
- **Timing model (fix01)**: `BootTiming` defaults (seconds):
  `fade_in_seconds=0.5`, `hold_seconds=4.5`, `min_input_seconds=0.5`,
  `splash_lead_in_seconds=4.0`, `splash_seconds=11.5`, `min_loading_seconds=0.05`,
  `timeout_seconds=5.5`, `load_timeout_seconds=10.0`,
  `logo_fallback_duration_seconds=40.541667`. Splash lead-in (dark) + white card
  (`splash_seconds`) are bounded by the original p49/a34 captures (dark band ~t=224,
  white card ~t=354 at 60 Hz); notice fade-in/hold follow the confirmed `WB_Boot Start_INST`
  timeline; the logo duration is confirmed from `T_PRERENDER_OP_*` (40.541667 s). Host
  values are still deterministic scheduler defaults because `BCS_BootNoticeWidget` /
  splash CDO float values are only partially confirmed (u2). `notice_auto_advance=false`
  by default, so `hold_seconds` only acts when a caller opts in; `timeout_seconds` is
  retained for validation/caller scripts, not a forced notice advance.
  `validate_boot_config` enforces finite/non-negative values, `load_timeout >= min_loading`,
  `fade_in <= hold <= timeout`, and `min_input <= timeout`.
- **Confirmed notice timeline evidence**: `BootNoticeTimelineEvidence` /
  `confirmed_notice_timeline` records the original `WB_Boot Start_INST` animation metadata
  (0.5 s fade-in, 4.5 s hold, 0.5 s fade-out; 5.5 s total; 60000 ticks/s; playback range
  0..330001 exclusive; 1.0 s `T_FAM_STANDBY_A_TYPEC_07` clip). `fade_in_seconds`/`hold_seconds`
  mirror this timeline; the notice stays on screen until the user confirms because the original
  Legal Notice waits for ENTER (p49/a34: shown 41.5 s, dismissed 43.2 s).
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

Every item below is **not** fully proven by original bytes and is explicitly labeled inferred in
code/tests:

1. **Language display key mapping** (`SYS_05BTN_LNG_000..140` assigned sequentially to the 15 listed
   cultures) - b15 confirms the 15 cultures and the 15-key set but not which key names each culture.
2. **Default/fallback language policy** - `en` fallback plus system-language seed for the first
   picker highlight; `GetDefaultCulture` behavior remains unresolved (b18 u5). Unsupported saved
   cultures force the picker.
3. **Logo variant mapping** - now confirmed by `WB_Title_Logo.Update Image` (b18 u5): case-insensitive
   exact `en` -> EN, `ja` -> JP, `zh-Hans` -> SC, default EN; `zh-Hant`/`zh`/`jp` are not aliases.
4. **Logo media route** - confirmed sequence (b18 u3): `FamMediaPlayer` plays
   `T_FAM_STANDBY_A_TYPEC_07` during `Start_INST`, then `Play LogoMovie` opens the localized
   `T_PRERENDER_OP_*` MP4 on `MP_Logo` (`AA_logo`/`MP_Logo_Video_Mat`). The host module still plays
   one logical MP4 URI per variant through `BootMediaPlayer`; adapter owns decoder/backend mapping.
5. **Notice/logo timing** - `logo_fallback_duration_seconds=40.541667` is confirmed from the MP4
   containers; `Start_INST` metadata (0.5 s/4.5 s/0.5 s, 5.5 s total) is recorded in
   `confirmed_notice_timeline` and mirrored by `fade_in_seconds`/`hold_seconds`; the splash
   lead-in/white card (`4.0 s` + `11.5 s`) are bounded by the original p49/a34 captures; other
   `BootTiming` defaults and `BCS_BootNoticeWidget` CDO float defaults
   (`HoldTime`/`FadeInEndTime`/`MinInputTime`/`TimeoutSeconds`) remain synthetic/unresolved
   (b18 u2). `notice_auto_advance=false` matches the observed original Legal Notice, which waits
   for ENTER (p49/a34).
6. **Notice text** - confirmed keys are `DA_LocalizeTextData_UI` `SYS_ATTENTION_010` (heading) and
   `SYS_ATTENTION_020` (body) with 15 localized strings (b18 u1); `SYS_STARTUP_000/010` are
   unrelated System-table entries. `BootOptions.notice_text` remains an optional UI/localization
   override seam; no override string is invented in code.
7. **Boot map load/asset preflight** - logical asset identifiers mirror the 12 confirmed boot/title
   assets; preflight-before-load and timeout behavior are clean-room contracts.
8. **Splash** - enabled by default (`show_splash=true`, fix01) and placed after Legal Notice and
   before the localized logo movie, matching p49/a34: dark lead-in (`splash_lead_in_seconds=4.0`,
   not skippable), then white Alliance Arts card (`splash_seconds=11.5`, skippable after lead-in);
   supports `-NOSPLASH`/skip-splash. The duration is bounded from captures, not decoded from a
   committed splash asset (`StartupMovies` has no override).
9. **Save shape and recovery** - `BootSystemData` is a minimal clean-room projection; the original
   `BCS_SystemSaveGame` class reflects only `SaveDataVersion` (IntProperty) and `CultureName`
   (StrProperty) (b18 u4). `HasPlayedBootFlow`/`language`/`NoLanguageSelect` storage keys and the
   `MySaveModule` system slot filename remain unverified. Corrupt/IoError saves recover to defaults
   rather than blocking boot.
10. **Boot flow write point** - marking `HasPlayedBootFlow=true` after notice+logo completion was
    chosen; b15/b18 do not expose the exact compiled write point. Saving language on picker confirm
    is transactional and happens before entering title.
11. **Online policy** - offline by default (`BootSwitches.offline=true`), `-NoEOS` maps to offline,
    and optional online init is non-fatal. Steam/EOS integration belongs to online/runtime tasks.
12. **Title menu** - order New Game, Continue, Settings, Exit and disabling Continue when no game
    save exist are inferred from `CS_Title_*` asset names; b15 explicitly marks Continue availability
    without a save as unverified. Cancel on title is ignored.
13. **Input mapping** - navigation events are `1100..1103` in the gameplay-reserved range
    (`core/event.h`), confirm/cancel/quit reuse `kMenuConfirm`/`kMenuCancel`/`kAppQuit`; mapping from
    specific D-pad/PS4 buttons is owned by input tasks (`d06/d07/r01`).
14. **Window title behavior** - strings/offsets (`LastWindowTitle`, `BacchusBootWindowTitle`,
    `BacchusBoot`, `SYS_WINDOW_TITLE_010`) are documented (b18 u6), but override/restore logic is
    unproven; this module does not change a window title, and PS4 reserves `lastWindowTitle` empty.
15. **Trace and hash** are clean-room diagnostics, not original behavior.

## Open questions resolved or narrowed (b18)

Evidence bundle: `analysis/gameplay/boot_b18_evidence.json`; committed probe extract:
`analysis/gameplay/boot_b18_state_probe.json`; generated mirror: `data/config/boot_config.json`
(section `question_resolution`). Status values follow the b18 report: `resolved` means the
original executable/assets answered the question directly; `narrowed` means some facts are now
confirmed but a specific runtime policy/default remains unproven.

| ID | Status | Confirmed finding | Remaining / hypothesis |
|---|---|---|---|
| `u1` | resolved | WB_Boot heading/body bind `DA_LocalizeTextData_UI` `SYS_ATTENTION_010` ("A Request from Hell's Bar") and `SYS_ATTENTION_020` (alcohol/responsibility notice), each 15 languages. `SYS_STARTUP_000/010` ("Pact sealed."/"Welcome to Hell.") are unrelated System-table entries. | Runtime font/line-wrap rendering belongs to UI layer. |
| `u2` | narrowed | `BCS_GameUserSettings` reflects 18 properties; `BCS_BootNoticeWidget` reflects 9 (`Start`, `SkipButton`, `HoldTime`, `FadeInEndTime`, `MinInputTime`, `LogoMovieJP/EN/SC`, `LogoMediaPlayer`); WB_Boot CDO has no float timings. `DefaultVolume=100` is the only compiled default value evidenced in config. WB_Boot `Start_INST` confirms 0.5 s fade-in, 4.5 s hold, 0.5 s fade-out (5.5 s total, 60000 ticks/s, playback 0..330001 exclusive) and Fam 0->0->90 deg rotation / 1->1->0 scale. | Exact cooked CDO defaults for `HoldTime`/`FadeInEndTime`/`MinInputTime`/`TimeoutSeconds` and `BCS_GameUserSettings` numeric/boolean values remain unresolved; host `BootTiming` keeps synthetic defaults for those slots. |
| `u3` | resolved | `RequestStart` opens `T_FAM_STANDBY_A_TYPEC_07` on `FamMediaPlayer` (`MP_Boot_Fam`/`MI_Boot_Fam_ChromaKey`) and plays `Start_INST`; on finish `Play LogoMovie` -> `GetLocalizedLogoMovie` -> `OpenSourceLatent` localized `FileMediaSource` -> `SetVisibility(AA_logo, HitTestInvisible=3)` -> `BeginLogoMovie(MediaPlayer/MP_Logo)`; `AA_logo` is Collapsed with `MP_Logo_Video_Mat`; `OnLogoMovieFinished(bSkipped)` calls `OnFinishFadeOut`. | No runtime frame capture; later-run skip edge cases remain part of `u5`. |
| `u4` | narrowed | `BCS_SystemSaveGame` reflects only `SaveDataVersion: IntProperty` and `CultureName: StrProperty`; `SystemData`/`LastWindowTitle`/`NoLanguageSelect` are candidate strings only; `HasPlayedBootFlow`/`ShouldPlayBootFlow`/`NeedsFirstLanguageSelect` are API/flag tokens; shipping exe exposes `SaveGames/` and `%s.sav`, no system slot filename observed. | Exact `MySaveModule` system slot filename and native storage keys remain unverified; DGRS `SystemSave` keeps clean-room `language`/`noLanguageSelect`/`bootFlowPlayed`/`lastWindowTitle`. |
| `u5` | narrowed | `WB_Title_Logo` binds `BCS_PlayerProgressSubsystem.OnCultureChanged` to `Update Image` and calls `Update Image(GetCurrentCulture())`; switch uses `NotEqual_StriStri` exact case-insensitive `en`->EN(0), `ja`->JP(1), `zh-Hans`->SC(2), default EN; `zh-Hant`/`zh`/`jp` are not aliases. `BCS_BootFlowSubsystem` reflects zero own properties. | Exact second-run branch behavior (whether notice/logo still flashes) and `GetDefaultCulture` policy for unsupported system languages remain unverified; clean-room keeps `has_played_boot_flow` skip plus `en` fallback. |
| `u6` | narrowed | Shipping exe UTF-16 offsets: `LastWindowTitle` `0x7554a70`/`0x7939c68`, `BacchusBootWindowTitle` `0x7554af0`, `BacchusBoot` `0x7554b20`, `-NoEOS` `0x7554ae0`, `SYS_WINDOW_TITLE_010` `0x7939be0`, `SystemData` `0x7939c88`. `DA_LocalizeTextData_System` `SYS_WINDOW_TITLE_010` is the window title (en "Drunken Goddess Reflux", ja "PUKEY GODDESS SHOT TRICK"); `SYS_WINDOW_TITLE_020` exists; audio cues reference `SYS_WINDOW_TITLE_0{10,20}`; no BCS class reflects `LastWindowTitle`. | Whether `BacchusBootWindowTitle`/`BacchusBoot` override/restore the title at boot is unproven; PS4 runtime does not mutate a window title and reserves `lastWindowTitle` empty. |
| `u7` | narrowed | Logo MP4s `T_PRERENDER_OP_EN/JP/SC`: 1920x1080 H.264 High@L4.2 24 fps, 973 frames, 40.541667 s, AAC-LC 48 kHz stereo, moov-before-mdat; sizes 83715183/83685215/53918832. `T_FAM_STANDBY_A_TYPEC_07`: 2560x1440 H.264 Main@L5.0 24 fps, 24 frames, 1.0 s, 445146 bytes, AAC-LC 48 kHz stereo. Logo companions carry `ElectraPlayer` strings (3 companions), plugin enabled, `LogElectraPlayer=warning`. `T_PRERENDER_TITLE` is an Event-category 3.766667 s clip referenced by `DA_ComicMovie_Title`/`WB_Title`, not a boot-logo asset. | No runtime decode performed; exact Windows playback class per movie and PS4 decoder backend unproven. PS4 plan keeps/remuxes 1080p H.264 High@L4.2 + AAC-LC faststart and downscales the 2560x1440 Fam clip to 1080p; `BootMediaPlayer` remains the seam. |

### Verification / reproduction

- Host state-machine tests assert the b18 values:
  `dg_boot_sequence_tests` (`tests/test_boot_sequence.cpp`) checks the exact logo variant switch,
  notice table/heading/body keys, `confirmed_notice_timeline`, and 40.541667 s fallback duration;
  `tests/assets/test_compile_config_data.py` checks the compiled boot config, schema validity,
  b18 evidence equality, and the regenerated save-schema v2 outputs.
- `python tools/assets/compile_config_data.py --check` verifies that committed `data/config/*.json`,
  `analysis/config/config_fragment.json` and `data/config/index.json` match compiler output bytes.
- Re-running `state_probe` against the original cache reproduces the mappings/Kismet facts in
  `analysis/gameplay/boot_b18_state_probe.json`; original binaries are never committed.
