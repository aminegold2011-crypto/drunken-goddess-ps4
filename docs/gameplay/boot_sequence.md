# Boot and startup sequence (original UE5 Windows Shipping build)

> **Original-build research (wave 1-4, retained as evidence).** Recommendations
> below describe the earlier clean-room design; wave-5 recovered boot/title flow
> is on branches `p03`/`p48`, host integration on `p18`, and PS4 entry wiring
> `p28` is claimed/unmerged. Current status:
> [project_status.md](../project_status.md); wave-5 plan:
> [real_port_plan.md](../ps4/real_port_plan.md).

Task: `b15` (agent-44). Companion structured evidence: `analysis/gameplay/boot_sequence.json`.
This document traces the startup/boot behaviour observable in the original Drunken Goddess Reflux
(`PUKEY GODDESS SHOT TRICK`) Windows Shipping build and lists what a clean-room PS4 runtime must
replicate for an equivalent first-run experience. Only original UE5 files were analysed; no iOS-port
material or artifacts were used.

## Evidence conventions

- **exe offsets** are raw byte/file offsets in `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (what
  `strings -t x` or a hex dump shows). In `.rdata` (raw `0x68f0200`, RVA `0x68f1000`) add `0xE00`
  to a file offset to get the RVA. `.text` raw `0x600` maps to RVA `0x1000`.
- **config line numbers** are 1-based lines in the Oodle-decompressed UTF-8 ini files.
- **pak entry offsets** are indices into the 16-byte encoded directory-entry table; the table starts
  at file offset `0x234b7808` (primary index `0x234b779a` + 110). Config `data_offset` values point at
  the entry header inside the pak.
- Confidence is marked **confirmed** (observed in bytes/config), **hypothesis** (inferred from class,
  property and asset names) or **unresolved** (not derivable from this evidence).

### Source artifacts

| Artifact | Bytes | SHA-256 |
|---|---:|---|
| `Binaries/Win64/PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` | 151,393,064 | `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082` |
| `Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.pak` | 592,471,391 | `5ce71aed856d5d417ae661e52989a24842a5222c9a825f3c8b416287e12664bb` |
| `Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.utoc` | 849,459 | `6a4290fe24af158daa1630ae76bb4a34b855ae01df088b4e911c7aec40ba89e0` |
| `Content/Paks/PUKEY_GODDESS_SHOT_TRICK-Windows.ucas` | 390,163,568 | `03a5b87ed0fb7629b01eb1ec83505112cb2949485d56c89b75fd157a1b198d4b` |
| `Content/Paks/global.utoc` | 842 | `df13f8e852adcf1deefc024e1507c7e576e9f81c246750a4428d9696ff2d6ada` |
| `Content/Paks/global.ucas` | 3,485,872 | `40c9c3bb050cf4eaf2c863e80603dae1b67347465b276fccf5de6bcacef17412` |

Executable PE facts: PE32+ x86-64, imagebase `0x140000000`, entry RVA `0x67cb628`, 8 sections,
subsystem 2 (Windows GUI), version `1.0.2.3104` / product `1.0.2`, company `Alliance Arts Inc.`,
project title `PUKEY GODDESS SHOT TRICK`. Statically linked Oodle `OodleLZ_Decompress` is at RVA
`0x61cbda0` (string `oo2::OodleLZ_Decompress` at exe offset `0x7e50308`). Resources contain icon,
version and manifest data only; there is **no bitmap splash resource**.

### Extracting the bundled configs

The project ini files are inside the main pak compressed with Oodle (`compressionMethod=1`). They were
decompressed by mapping the exe at its preferred imagebase, resolving its 963 imports and calling its
internal `OodleLZ_Decompress` with a 14-argument prototype (`arg13 = 3`). The working helper is
`tools/extract_pak_oodle.py`; the evidence offsets are re-checked by `tools/verify_boot_evidence.py`.

| Config | Extracted bytes | SHA-256 | Encoded entry offset | Pak data offset |
|---|---:|---|---|---|
| `DefaultEngine.ini` | 31,594 | `ac22925a...c98f8` | `0x106a4` | `0x2ae8800` (Oodle, 4523 -> 31594) |
| `DefaultGame.ini` | 52,843 | `186f5735...d1881` | `0x106b4` | `0x2aea000` (Oodle, 7061 -> 52843) |
| `DefaultGameplayTags.ini` | 8,199 | `bea22fc4...39d3` | `0x106c4` | `0x2aec000` (Oodle, 1539 -> 8199) |
| `DefaultInput.ini` | 8,954 | `846ec092...b1cb` | `0x106d4` | `0x2aec800` (Oodle, 966 -> 8954) |
| `DefaultScalability.ini` | 1,556 | `1dec35ea...9bd` | `0x106e4` | `0x2aecc0f` (Oodle, 573 -> 1556) |
| `DefaultUINavSettings.ini` | 194 | `caaceb01...817` | `0x106f4` | `0x2aece95` (stored; payload at `0x2aececa`, UTF-8 BOM) |

Full hashes and per-line evidence are in `analysis/gameplay/boot_sequence.json`. Raw extracted ini files
are original game data and are not committed. The pak footer at `592,471,187` (`0x23506493`) is magic
`0x5a6f12e1`, version 12, index offset `0x234b779a`, index size 76,402, unencrypted. The full directory
index at `0x234eb247` (size 111,163) parsed as 364 directories and 4,633 files, matching the primary
index `numEntries = 4633`.

## 1. High-level boot order

Confirmed hooks and data give this order:

1. **Engine pre-init** (`FEngineLoop::PreInitPreStartupScreen`, exe `0x7552b00`): project path,
   command line, configs, cvar/scalability init, platform init, IoDispatcher, physics, then
   `FPlatformSplash::Show()` (`0x75534b0`).
2. **Platform/engine services**: Slate app creation (`0x75534c8`), `RHIInit` (`0x7553608`), shader
   types/global shader map (`0x7553778`/`0x75537c8`), `CreateMoviePlayer` (`0x75537e0`),
   pre-load screen manager, `PostInitRHI`, font services, `PostSplashScreen` modules,
   `PlayFirstPreLoadScreen` (`0x75538c0`).
3. **Post-startup and engine init** (`FEngineLoop::PreInitPostStartupScreen` `0x75539b0`,
   `FEngineLoop::Init` `0x7553fe8`): `EarlyStartupMovie` (`0x7553aa0`),
   `MountPaksAfterEarlyStartupScreen` (`0x7553ab8`), IoStore/shader library/asset registry startup,
   `GEngine->Init`, `GEngine->Start()` (`0x7554178`), wait for loading screen/movie, then
   `OnFEngineLoopInitComplete`.
4. **First map**: `/Game/Bacchus/Maps/Boot.Boot` (`DefaultEngine.ini:2`) via `Boot.umap`
   (main utoc offset `0x9b88c`), overriding engine default `OpenWorld` (`BaseEngine.ini:12`).
5. **Boot flow and title UI in Boot.umap**: `BP_GameMode_Boot`, `BP_PlayerController_Boot`,
   `WB_Boot`, then `BCS_BootFlowSubsystem` -> `BCS_BootNoticeWidget` notice + localized logo sequence
   -> first-run `WB_LanguageSelect` -> `WB_Title` menu.

### Engine launch log-label sequence (confirmed `.rdata` strings)

The contiguous string block in `.rdata` records the exact log stages of UE5's PreInit/Init in order:

| Exe offset | Label |
|---|---|
| `0x7552b00` | `FEngineLoop::PreInitPreStartupScreen` |
| `0x7552b70` | `LaunchSetGameName` |
| `0x7552be8` | `Fix up the relative project path` |
| `0x7552c98` | `IFileManager::Get().ProcessCommandLineOptions` |
| `0x7552cc8` | `InitializeNewAsyncIO` |
| `0x7552ef0` | `IProjectManager::Get().LoadProjectFile` |
| `0x7552f30` | `FTaskGraphInterface::Startup` |
| `0x7552fa0` / `0x7553048` | `LoadCoreModules` / `LoadPreInitModules` |
| `0x7553140` | `AppInit` |
| `0x7553198` | `System settings and cvar init` |
| `0x7553210` | `InitScalabilitySystem` |
| `0x7553268` | `LoadConsoleVariablesFromINI` |
| `0x7553288` | `Platform Initialization` |
| `0x75532c0` | `InitIoDispatcher` |
| `0x7553430` | `IPlatformFeaturesModule::Get()` |
| `0x75534b0` | `FPlatformSplash::Show()` |
| `0x75534c8` | `FSlateApplication::Create()` |
| `0x7553608` | `RHIInit` |
| `0x7553778` / `0x75537c8` | `InitializeShaderTypes` / `CompileGlobalShaderMap` |
| `0x75537e0` | `CreateMoviePlayer` |
| `0x75537f8` | `FPreLoadScreenManager::Create` |
| `0x7553818` | `PostInitRHI` |
| `0x7553868` | `FEngineFontServices::Create` |
| `0x7553888` | `LoadModulesForProject(ELoadingPhase::PostSplashScreen)` |
| `0x75538c0` | `PlayFirstPreLoadScreen` |
| `0x75539b0` | `FEngineLoop::PreInitPostStartupScreen` |
| `0x7553a70` | `GetMoviePlayer()->SetupLoadingScreenFromIni` |
| `0x7553aa0` | `EarlyStartupMovie` |
| `0x7553ab8` | `MountPaksAfterEarlyStartupScreen` |
| `0x7553b08` | `ReapplyCVarsFromIniAfterEarlyStartupScreen` |
| `0x7553b38` | `FShaderCodeLibrary::OpenLibrary` |
| `0x7553b58` | `LoadAssetRegistryModule` |
| `0x7553be0` | `FPackageLocalizationManager::Get().PerformLazyInitialization()` |
| `0x7553c60` | `LoadStartupCoreModules` |
| `0x7553c80` | `LoadModulesForProject(ELoadingPhase::PreLoadingScreen)` |
| `0x7553d48` / `0x7553d68` | `PlatformHandleSplashScreen etc` / `LoadStartupModules` |
| `0x7553fe8` | `FEngineLoop::Init` |
| `0x7554000` | `Create GEngine` |
| `0x7554038` | `GEngine->ParseCommandline()` |
| `0x7554068` / `0x7554078` | `GEngine->Init` / `FCoreDelegates::OnPostEngineInit` |
| `0x75540d0` | `LoadModulesForProject(ELoadingPhase::PostEngineInit)` |
| `0x7554178` | `GEngine->Start()` |
| `0x7554190` / `0x75541b8` | `WaitForEngineLoadingScreenToFinish` / `WaitForMovieToFinish` |
| `0x75541d0` | `FCoreDelegates::OnFEngineLoopInitComplete` |

### Splash and startup movies

- **Platform splash hook exists** (`FPlatformSplash::Show()`, exe `0x75534b0`). The Windows CVar
  `WindowsApplication.ShowSplash` (UTF-16 `0x69e6df0`) has help text `Whether to show the splash screen
  on Windows (default = true).` (`0x69e6d70`); `-NOSPLASH` is at `0x69e8698`; `SplashScreenClass` at
  `0x69e8650`.
- **No project-authored splash bitmap found**: PE `.rsrc` has no type-2 bitmap resource, the pak
  directory index has no `Splash.bmp`/`EdSplash.bmp`, and `BaseGame.ini:232` only stages a
  `Content/Splash` directory. Engine Slate branding (`Engine/Content/Slate/Starship/Common/UELogo.png`
  and `.svg`) exists in the pak. **Unresolved:** whether the Windows build visibly shows an engine
  default splash or nothing; static files cannot confirm the pixels/duration.
- **No project `StartupMovies` override**: `DefaultEngine.ini` has no
  `[/Script/MoviePlayer.MoviePlayerSettings]` section and no `StartupMovies` entry. Engine strings
  still include `MoviePlayerSettings`, `bWaitForMoviesToComplete`, `bMoviesAreSkippable`,
  `StartupMovies`, `Default_Startup` (`0x716c6a0`, `0x716c6c0`, `0x716c6d8`, UTF-16 `0x716d258`,
  `0x716d2e0`, `0x716d308`, `0x716d328`) and the engine hook `EarlyStartupMovie`. No file named
  `Default_Startup` or engine startup movie was found in the pak. Game-authored logo/opening movies
  are instead handled in the Boot map by `BCS_BootNoticeWidget` (see next sections).
- Command-line/CVar strings observed: `-NoEOS` (UTF-16 `0x7554ae0`, with leading space), `-NOSPLASH`
  (`0x69e8698`), `-nullrhi` (`0x6965bf2`), `-SkipStartupPaksWildCard=` (`0x69dfb48`),
  `EarlyStartup=` (`0x6c87960`).

## 2. First map and boot state

| Piece | Evidence | Role |
|---|---|---|
| `GameDefaultMap = /Game/Bacchus/Maps/Boot.Boot` | `DefaultEngine.ini:2` | First map to load; overrides `BaseEngine.ini:12` `OpenWorld`. |
| `TitleMap = /Game/Bacchus/Maps/Boot.Boot` | `DefaultGame.ini:526` | Title screen uses the same Boot map. |
| `MainGameMap = .../LV_Sandbox_MainGame` | `DefaultGame.ini:527` | Gameplay map for New Game/Continue. |
| `Boot.umap` | main utoc `0x9b88c` | Cooked map package. |
| `BP_GameMode_Boot.uasset` | main utoc `0x8c00a` | Boot map game mode. |
| `BP_PlayerController_Boot.uasset` | main utoc `0x92124` | Boot map player controller. |
| `WB_Boot.uasset` | main utoc `0xa4cf4` | Boot widget. |
| `BCS_BootFlowSubsystem` | UTF-16 `0x784a6f8` (`UBCS_...`), `0x785bdd0`; global.ucas `0x8ac72` | Drives one-time boot flow. |
| `BCS_BootNoticeWidget` | UTF-16 `0x784b7d8`, `0x785c368`; global.ucas `0x8acaa` | Notice + localized logo widget. |

`TitleMap` being the same map as `GameDefaultMap` strongly suggests Boot.umap hosts both the boot
notice/logo phase and the title menu (hypothesis). `BP_GameMode_Boot`/`BP_PlayerController_Boot`/
`WB_Boot` are present as dedicated boot assets (confirmed names).

**Window title cluster (hypothesis):** near `/Script/Bacchus.BCS_UserSettingsSubsystem` and
`/Script/EngineSettings.GeneralProjectSettings` the exe stores `LastWindowTitle` (`0x7554a70`),
` -NoEOS` (`0x7554ae0`), `BacchusBootWindowTitle` (`0x7554af0`) and `BacchusBoot` (`0x7554b20`).
A second cluster at `0x7939ba8-0x7939c88` has localization table `DA_LocalizeTextData_System`,
key `SYS_WINDOW_TITLE_010`, `/Script/Bacchus.BCS_UserSettingsSubsystem`, `LastWindowTitle` and
`SystemData`. This indicates the title is localized (`SYS_WINDOW_TITLE_010`), a boot-specific title is
set while the boot flow runs, and the previous title is restored/stored; exact formatting and whether
`-NoEOS` changes it are unresolved.

## 3. Boot notice and localized logo

Class/property/method evidence (all exe file offsets; ASCII unless marked UTF-16):

- `HasPlayedBootFlow` `0x784a058`, `ShouldPlayBootFlow` `0x784a480`, `SkipBootFlow` `0x7868fd0`
  (also global.ucas `0x8ac87`/`0x8ac98`).
- `InMediaPlayer` `0x784aba8`, `BeginLogoMovie` `0x784abb8`, `GetLocalizedLogoMovie` `0x784ac48`,
  `HandleLogoMovieEndReached` `0x784ace8`, `OnLogoMovieFinished` `0x784b120`.
- `bWasInterrupted` `0x784ad08`, `bSkipped` `0x784af40`, `IsSkipping` `0x784e438`,
  `InterruptInputAction` `0x784b138`, `InterruptTriggerEvent` `0x784b150`.
- `TextBlock_Message` `0x784b1b0`, `WaitDelayOrInput` `0x784b450`, `SkipButton` `0x784b5c0`,
  `HoldTime` `0x784b5d0`, `FadeInEndTime` `0x784b5e0`, `MinInputTime` `0x784b5f0`,
  `TimeoutSeconds` `0x784ba18`, `WaitNegaPulse` `0x784ba88`.
- `LogoMovieJP` `0x784b620`, `LogoMovieEN` `0x784b630`, `LogoMovieSC` `0x784b678`,
  `LogoMediaPlayer` `0x784b688`; `BootNoticeAutoAdvance` UTF-16 `0x793cd58`.
- `BCS_WaitDelayOrInputDelegate__DelegateSignature` `0x784ad60`.

Cooked assets (main utoc offsets):

- Logos: `AA_logo.uasset` `0x9d30a`, `ZenLogo_64.uasset` `0xa8091`,
  `BACCHUS_logo_mihon_JP_fix.uasset` `0x8ecbd`, `BACCHUS_logo_mihon_EN.uasset` `0xaab84`,
  `BACCHUS_logo_A_RGB_SC_20260416.uasset` `0x8f6e3`.
- Media: `MP_Logo.uasset` `0x85eb8`, `MP_Logo_Video.uasset` `0x9e4c9`, `MP_Boot_Fam.uasset`,
  `MT_Boot_Fam.uasset`, `MI_Boot_Fam_ChromaKey.uasset`; opening prerenders in the pak under
  `PUKEY_GODDESS_SHOT_TRICK/Content/Bacchus/Movie/Logo/`: `T_PRERENDER_OP_EN.mp4` (83,715,183 bytes,
  data `0x11743000`), `T_PRERENDER_OP_JP.mp4` (83,685,215 bytes, data `0x16719800`),
  `T_PRERENDER_OP_SC.mp4` (53,918,832 bytes, data `0x1b6e8800`).
- Startup text assets: `SYS_STARTUP_000.uasset` `0xa4c1d` (+ `.ubulk` `0x908e6`),
  `SYS_STARTUP_010.uasset` `0xa7756` (+ `.ubulk` `0xa9352`).

**Interpretation.** `BCS_BootNoticeWidget` displays a notice text (`TextBlock_Message`) and a
localized logo sequence selected by `GetLocalizedLogoMovie` among JP/EN/SC variants
(`LogoMovieJP/EN/SC`, `LogoMediaPlayer`). It can advance automatically (`BootNoticeAutoAdvance`,
`HoldTime`, `FadeInEndTime`, `TimeoutSeconds`), be skipped with input after `MinInputTime`
(`SkipButton`, `bSkipped`, `InterruptInputAction`), and reports completion via
`HandleLogoMovieEndReached`/`OnLogoMovieFinished`. `BCS_BootFlowSubsystem` decides whether this flow
plays using `HasPlayedBootFlow`/`ShouldPlayBootFlow`/`SkipBootFlow`.

**Unresolved.** Exact localized notice/disclaimer wording and whether a separate health/epilepsy
notice exists (text lives in cooked `SYS_STARTUP_*`/loc assets, not in plain strings); exact timing
values; whether the notice plays an MP4 (`T_PRERENDER_OP_*`) or uses `MP_Logo`/texture logo widgets.
No `Movie/Logo` file or `WB_Boot` asset should be treated as a placeholder: both paths exist and must
be resolved by asset inspection or runtime capture before final UI implementation.

## 4. First-run language selection

Evidence:

- Classes: `UBCS_AsyncAction_FirstLanguageSelect` UTF-16 `0x784f340`, `BCS_AsyncAction_FirstLanguageSelect`
  `0x78582e0`; `BCS_LanguageSelectWidget` `0x7912300`; widget asset `WB_LanguageSelect.uasset`
  main utoc `0x8c199`.
- Methods/events: `ShowFirstLanguageSelectIfNeeded` `0x784ea08`, `HandleLanguageDecided` `0x784e3f0`,
  `BCS_FirstLanguageSelectFinished__DelegateSignature` `0x784e3a8`, `NeedsFirstLanguageSelect`
  `0x79290d0` (global.ucas `0x8a78f`, `0x8a7b2`, `0x8a7c7`, `0x92c72`).
- Subsystem (`BCS_UserSettingsSubsystem`): `GetDefaultCulture` `0x7928c28`, `GetCurrentLanguageIndex`
  `0x7928b50`, `SetLanguageByIndex` `0x7929a48`, `SaveCurrentLanguageIfNotSaved` `0x79298f8`,
  `DeleteSavedLanguage` `0x79289d0`, `GetSavedSoundVolumes` `0x7928dc8`, `ApplySavedSoundVolumes`
  `0x7928608`, `ApplySoundVolumes` `0x7928760`, `OnApplySettings` `0x7929378`,
  `ResetTabToDefaults` `0x7929c70`.
- `DefaultGame.ini:533-547` lists 15 supported languages with LOCTABLE display names
  `SYS_05BTN_LNG_000`..`140` and Steam language codes: `en`, `ja`, `zh-Hans`, `zh-Hant`, `ko`, `ru`,
  `fr`, `de`, `es-ES`, `es-419`, `it`, `pt-BR`, `pl`, `tr`, `th`. Staged cultures (`DefaultGame.ini:273-288`)
  match the same 15.

**Expected flow (hypothesis from confirmed names):** after the boot notice/logo, the async action calls
`ShowFirstLanguageSelectIfNeeded`; if `NeedsFirstLanguageSelect` is true (no saved language in system
data), `WB_LanguageSelect` shows the 15-language list. Confirming calls `HandleLanguageDecided` ->
`SetLanguageByIndex` and `SaveCurrentLanguageIfNotSaved`, then the async action completes and the
title menu appears. Later runs reuse the saved language (`NeedsFirstLanguageSelect = false`).
`GetDefaultCulture` likely chooses the initial highlight/default language; exact policy when the PS4
system language is unsupported is unresolved.

## 5. Title screen and settings

- Title widgets: `WB_Title.uasset` utoc `0x92be2`, `WB_Title_Logo.uasset` `0x8d5e8`;
  command widgets `CS_Title_NewGame.uasset` `0x910bd`, `CS_Title_Continue.uasset` `0xab53f`,
  `CS_Title_Settings.uasset` `0x82fa0`, `CS_Title_Exit.uasset` `0xa2721`.
- Title media: `MP_Logo.uasset` `0x85eb8`, `BP_TitleMediaSound.uasset` `0x85c6f`,
  `DA_ComicMovie_Title.uasset` `0x92d87`, `Movie/Event/T_PRERENDER_TITLE.mp4` (pak loc `0x1249c`).
  Whether the title screen plays this MP4 as a background loop is unresolved.
- Settings: `SettingMenuWidgetClass=/Game/Bacchus/Art/UI/Setting/WB_Setting.WB_Setting_C`
  (`DefaultGame.ini:524`, utoc `WB_Setting.uasset` `0x8167b`), plus `WB_Setting_Confirm`,
  `WB_Setting_OptionList`, `WB_Setting_ChoiceButtonLang` and `SMix_UserSettings.uasset` `0x8edbf`.
- `EBCS_SettingItem` enum names (exe `0x7927428`-`0x79276b8`): Quality, WindowMode, Resolution,
  FrameRate, TextSpeed, VolumeMaster, VolumeBGM, VolumeSE, VolumeVoice, Language, LookSensitivity,
  LookInvert, KeyboardLayout, SpecialScreenEffect, SearchFieldOfView, SearchMoveSpeed. Tabs observed
  in strings: Basic, Sound, Language.
- Settings methods (exe): `GetScreenResolutionOptions` `0x79289e8`, `GetWindowModeOptions`
  `0x7928fe8`, `GetCurrentScreenResolution` `0x7928268`, `GetCurrentWindowMode` `0x7928468`,
  `OnChangedScreenResolution` `0x7929598`, `OnChangedWindowMode` `0x79298e0`, `CanOpenGameMenu`
  `0x7928940`, `IsGameMenuOpen` `0x7928f08`, `GameMenuScript` `0x7929ff8`.
- `TitleMap` and `MainGameMap` config lines 526-527; game menu widget `WB_GameMenu` (`DefaultGame.ini:525`).
  `Continue` availability without a save is not verified.

## 6. Default settings (confirmed vs unresolved)

Confirmed from `DefaultEngine.ini`, `DefaultGame.ini`, `DefaultInput.ini`, `DefaultUINavSettings.ini`:

- **Maps:** Boot is default and title map; MainGameMap is `LV_Sandbox_MainGame`.
- **Renderer:** DX11 SM5 only; Nanite off, Lumen GI/reflections off, VirtualShadowMaps off, motion
  blur off, anti-aliasing method 1, Substrate on, CustomDepth 3, static lighting/distance fields off.
- **UI:** Custom DPI scaling rule `BCS_DPICustomScalingRule`, `FontDPIPreset=Standard`, `FontDPI=72`,
  distance-field font rasterization on, SDF font atlas 2048, `RenderFocusRule=Never`,
  `bAllowHighDPIInGameMode=True`; CommonUI always shows cursor (`CommonUI.AlwaysShowCursor=1`),
  `CommonInput.EnableGamepadPlatformCursor=1`; three hardware cursor textures in `Content/Slate/Cursors`.
- **Audio:** 48,000 Hz, 1024-frame callback buffer, 1 buffer enqueued, 4 source workers, default sound
  class `SC_SE`, `DefaultVolume=100`, user sound mix `SMix_UserSettings` over Master/BGM/SE/Voice.
- **Input:** EnhancedInput `EnhancedPlayerInput`/`EnhancedInputComponent`; mouse smoothing on, mouse
  captured on launch; UI input context `IMC_Menu.IMC_Menu`; mouse moved to button center with zero
  offset; Steam Input bridge action sets GameControls (in-game/menu) and SearchControls.
- **Online:** default platform service Steam, `bEnabled=true`, `SteamDevAppId=4150720`,
  `SteamAppId=4150720`; EOSSDK ProductName `PUKEY GODDESS SHOT TRICK`; `BCS_DeveloperSettings_EOS`
  exists with credentials (values deliberately not copied).
- **Build/project:** version 1.0.2 (FileVersion 1.0.2.3104), `Alliance Arts Inc.`, copyright
  `cAlliance Arts Inc.`, Demo section `DemoLabel=DEMO Ver.1.0.2`, `DemoSteamAppId=5253020` (present
  although active AppID is 4150720). `bSkipMovies=False`; Bink defaults `MP_Bink_PreloadAll` /
  `MP_Bink_Sound_None` are set although media files are MP4.

**Unresolved compiled defaults.** The settings class has `DefaultResolution` (`0x78a4248`),
`DefaultWindowModeIndex` (`0x78a4290`), `DefaultFrameRateIndex` (`0x78a42e8`), `DefaultQualityIndex`
(`0x78a3a08`), `DefaultTextSpeedIndex` (`0x78a43b8`), `TextSpeeds` (`0x78a4320`),
`DefaultLookSensitivityStep` (`0x78a4490`), `LookSensitivityScalesMouse`/`Gamepad`
(`0x78a43d0`/`0x78a43f0`), `bDefaultSpecialScreenEffect` (`0x78a4568`), `DefaultSearchFieldOfView`
(`0x78a48d0`), `DefaultSearchMoveSpeedPercent` (`0x78a4d20`), `bUseSteamDeckFirstRunDefaults`
(`0x78a4158`), `SteamDeckQualityIndex`/`SteamDeckFrameRateIndex`/`SteamDeckMaxRenderResolution`
(`0x78a4180`/`0x78a41e0`/`0x78a4210`) and `bAutoQualityByBenchmark` (`0x78a3a70`). These names are
confirmed, but their numeric/boolean values are not in the shipped ini files and cannot be read from
Shipping reflection data. They must be extracted from cooked CDOs or runtime capture; do not invent
them.

## 7. Online services and save system

- Steam is the configured online platform (`DefaultEngine.ini:190-196`) with AppID 4150720; EOS
  settings exist (`DefaultEngine.ini:198-199`, `DefaultGame.ini:654-662`) and an
  `AchievementPending_EOS.sav` filename is present (UTF-16 `0x793a530`). The exe contains a ` -NoEOS`
  switch (`0x7554ae0`), so offline/no-EOS startup is an intended path.
- `PlatformFeatures.SaveGameSystemModule=MySaveModule` (`DefaultEngine.ini:268`; string also at
  UTF-16 `0x7e4c468`). Save paths: `SaveGames/` (UTF-16 `0x705ecb8`) and `%s.sav` (UTF-16
  `0x705ecf8`). Classes: `UBCS_SystemSaveGame`/`BCS_SystemSaveGame` (`0x7926918`/`0x7930f40`),
  `UBCS_SaveGame`/`BCS_SaveGame` (`0x78e4220`/`0x79196e8`). `SystemData` appears beside the
  BCS_UserSettingsSubsystem window/settings string cluster. Exact system slot filename and keys are
  unresolved.
- The original cache also contains Windows Steamworks wrapper metadata under
  `Engine/Binaries/ThirdParty/Steamworks/Steamv164/Win64/steam_settings/` (`steam_appid.txt` = 4150720,
  `configs.user.ini` language=english, unlock_all=0, achievements/stats JSON). These are wrapper
  artifacts, not clean-room runtime inputs.

## 8. First-run vs subsequent-run behaviour

| Phase | First run (hypothesis from confirmed strings) | Later runs (hypothesis) |
|---|---|---|
| Platform/engine startup | Same | Same |
| Boot map | Load `Boot.Boot` | Load `Boot.Boot` |
| `BCS_BootFlowSubsystem` | `HasPlayedBootFlow=false` -> `ShouldPlayBootFlow=true` -> notice + logo | `HasPlayedBootFlow=true` -> boot notice/logo skipped or shortened |
| Language | `NeedsFirstLanguageSelect=true` -> `WB_LanguageSelect` (15 langs) -> save culture | `NeedsFirstLanguageSelect=false` -> saved culture reused |
| Title | `WB_Title` after flow | `WB_Title` directly with saved settings applied |
| Save | Writes system data incl. language and boot-flow flag | Reads system data and applies volumes/language/display settings |

Exact branch conditions, save key names and whether a brief logo still plays on later runs remain
unresolved (compiled logic). `SkipBootFlow`/`bSkipped`/`bWasInterrupted` handle user skip of the boot
flow; `DeleteSavedLanguage` can force language selection again.

## 9. Ordered PS4 clean-room implementation checklist

1. **Platform bootstrap** - initialize PS4 process, filesystem/data container, clock, logging and
   crash handler; mount read-only packaged data. (Mirrors PE entry -> engine pre-init.)
2. **Config manifest** - load default/title/main map names, 15-language table, UI/audio/input values,
   offline online-service policy from committed clean-room config data.
3. **Debug switches** - support `-NoSplash`/skip-splash, replay-boot-flow and `-NoOnline` equivalents;
   ignore Windows-only RHI/pak flags (`-nullrhi`, `-SkipStartupPaksWildCard=`, `EarlyStartup=`).
4. **AV/UI bootstrap** - 1080p output (or platform mode), custom UI scaling reference, SDF font atlas
   2048, cursor assets, 48 kHz stereo audio; ensure first frame readiness before Boot state.
5. **Optional clean-room splash** - short black/branding frame only if desired; never block on a
   Windows/Unreal startup movie (no project StartupMovies/splash asset found).
6. **Boot data load** - load Boot scene/state and boot assets (`BP_GameMode_Boot`,
   `BP_PlayerController_Boot`, `WB_Boot` equivalents); implement/stub MP4 media playback
   (H.264/AAC) and image/UMG logo rendering.
7. **Save service** - system slot (language, boot-flow flag, volumes/settings, display prefs) and game
   slots with atomic versioned writes, corruption recovery and PS4 save-directory mapping instead of
   `SaveGames/%s.sav`.
8. **BootFlow state machine** - implement `HasPlayedBootFlow`/`ShouldPlayBootFlow`/`SkipBootFlow`
   and first-run detection from system save.
9. **First-run boot notice** - render extracted notice text (not placeholder), localized logo
   sequence (JP for ja, SC for zh-Hans/zh-Hant, EN otherwise), HoldTime/FadeInEndTime/MinInputTime
   gates, Skip input after minimum time, auto-advance timeout; exact text/constants to be filled from
   asset extraction.
10. **First language select** - when `NeedsFirstLanguageSelect`, show `WB_LanguageSelect`-equivalent
    with all 15 languages and localized display names; default highlight from PS4 system language or
    default rule; confirm/cancel input handling.
11. **Apply & persist language** - apply culture to UI/fonts/logo variant, save via
    `SaveCurrentLanguageIfNotSaved` equivalent, complete boot flow, mark `HasPlayedBootFlow=true`.
12. **Title menu** - render `WB_Title`/`WB_Title_Logo` with New Game, Continue (conditionally
    enabled), Settings and Exit; controller-first focus navigation (`IMC_Menu`-equivalent) and title
    media/audio; New Game/Continue transitions to MainGameMap placeholder or gameplay scene.
13. **Settings menu** - implement Basic/Sound/Language tabs and all 16 `EBCS_SettingItem` entries;
    adapt PC-only WindowMode/Resolution/FrameRate entries to PS4 output mode; implement
    `ResetTabToDefaults`, `OnApplySettings`, persistent selection edits.
14. **Audio mix** - apply SMix_UserSettings volumes over SC_Master/BGM/SE/Voice with DefaultVolume=100
    baseline and saved sound volumes at startup.
15. **Second-run path** - load system save; skip boot notice/logo and language select when completed;
    apply saved language, volumes and settings; go straight to title. Keep a debug switch to replay
    boot flow.
16. **Online stubs** - boot offline by default; no Steam/EOS dependency or credentials; optional
    PSN trophies adapter later; never block title on network.
17. **Tests** - automated host/PS4 tests for first-run sequence (boot notice -> language -> title),
    second-run shortcut, all 15 language choices (logo variant mapping), skip input timing, settings
    persistence/reset, corrupted/partial save recovery.

## 10. Verification and open items

- `python tools/verify_boot_evidence.py` checks all recorded source artifact sizes/SHA-256, exe/utoc/
  global.ucas string offsets, pak footer/index header fields, pak entry flags/offsets/sizes and
  structural checklist invariants. Latest run: **366 checks passed, 0 failed**.
- `python tools/extract_pak_oodle.py --out <temp>` reproduced all six config extractions with the
  recorded byte counts and SHA-256 hashes (Oodle function RVA `0x61cbda0`, 14-argument ctypes call).
- **Open blockers for exact parity:** localized boot notice/disclaimer text; compiled numeric
  settings defaults; whether logo phase uses MP4 or media-player texture widgets and when opening
  MP4s play; system save slot filename/keys; exact later-run boot-flow skip behaviour; purpose of
  `BacchusBootWindowTitle`/`-NoEOS` branch; MP4 backend/codecs on Windows. Each has a concrete next
  step in `analysis/gameplay/boot_sequence.json` (`open_questions`).
