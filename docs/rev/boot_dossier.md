# Boot, title and startup sequence dossier (task p48)

Reverse-engineered from the original Windows UE 5.8 shipping build
`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` (151,393,064 bytes, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`), its
cooked Blueprint bytecode and the p02 live Windows runtime capture.

- Machine-readable evidence: [`analysis/rev/boot_functions.json`](../../analysis/rev/boot_functions.json)
  (`schema: dgps4.boot_functions/1`, 43 native function records, 18 string
  checks, 16 WB_Title handler records, 100 assertions — 0 failed, 5 open
  questions).
- Reproducible probe: [`tools/rev/p48_boot_probe.py`](../../tools/rev/p48_boot_probe.py).
- Confidence labels used throughout:
  - **confirmed** — read directly from the shipping executable or from the
    CUE4Parse-derived UFunction bytecode dump of the cooked packages;
  - **p02_observed** — observed in the live p02 Windows capture (WARP, times
    relative to process launch);
  - **inferred** — follows from confirmed code/data but the exact runtime
    branch was not captured;
  - **open** — not resolved by this probe (listed in §9).

The probe is deterministic: `--check` regenerates the whole document from the
exe plus the committed JSON's embedded kismet section and verifies byte
equality.

## 1. Startup flow (top to bottom)

```
process start
  └─ engine boot: FPlatformSplash::Show() 0x75534b0  (separate Windows platform
     splash; suppressed by -nosplash; not the in-game notice)
  └─ Boot map (/Game/Bacchus/Maps/Boot.umap) loads
       ReceiveBeginPlay -> ExecuteUbergraph_Boot(1229)
       └─ BCS_BootFlowSubsystem::ShouldPlayBootFlow(self)
            ├─ false -> ExecuteUbergraph_Boot @1269 -> Show Title
            └─ true  -> ShowFirstLanguageSelectIfNeeded(self, WB_LanguageSelect_C, 10000) @575
                         ├─ NeedsFirstLanguageSelect() == false -> immediate finish
                         └─ otherwise show WB_LanguageSelect for up to 10 s
                         └─ OnFinished -> ExecuteUbergraph_Boot(560) -> Start Boot Flow @1355
                              ├─ SetActorTickEnabled(false)
                              ├─ GetPlayerController(0)->bShowMouseCursor = true
                              ├─ Create WB_Boot_C, bind OnFinishFadeOut -> "Show Title",
                              │  AddToPlayerScreen(10000)
                              └─ WB_Boot.RequestStart @787
                                   ├─ FamMediaPlayer: NewPlayAnimationProxyObject(Start)
                                   │  or OpenSource(T_FAM_STANDBY_A_TYPEC_07)
                                   ├─ @73 FamMediaPlayer.Close()
                                   ├─ Play LogoMovie -> OpenSourceLatent(GetLocalizedLogoMovie() …)
                                   ├─ PreConstruct @15: AA_logo visibility Collapsed(3);
                                   │  BeginLogoMovie(MediaPlayer)
                                   ├─ BCS_BootNoticeWidget: notice + localized logo movie,
                                   │  wait HoldTime/FadeInEndTime/MinInputTime, skip button
                                   └─ OnLogoMovieFinished (natural end or skip)
                                        -> ExecuteUbergraph_WB_Boot(904) -> @607 OnFinishFadeOut
  └─ Boot ExecuteUbergraph @1729 "Show Title"
       ├─ Delay(0.2 s)
       ├─ RemoveFromParent(WB_Boot); Create(WB_Title_C); AddToPlayerScreen(0)
       ├─ @193 bind title events; @216 LoadAsset(LV_Sandbox_MainGame)
       ├─ @1114 OnLoaded -> PrintString("Loaded MainGame Level")
       └─ same offset-sorted ubergraph also contains @379
          OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, "") and
          DevelopmentBuild @1285 r.SetRes 1920x1080f. These are NOT
          unconditional ShowTitle actions: p02 observed the Title menu still
          displayed at +240.6 s, so the exact latent/DevelopmentBuild block
          chaining is open (p48_o3).
```

Facts behind each step:

- `ShouldPlayBootFlow` (thunk `0x144cd22d0` -> impl `0x144e481b0` -> tail
  gate `0x144e47d70`): the impl resolves `GEngine` (`0x1489a1348`),
  `GetWorldFromContextObject` (`0x14304a500`) and the
  `UBCS_BootFlowSubsystem` class (`0x144cc4200`), looks the subsystem up on
  `[world+0x100]` via `0x142f072e0`, and tail-jumps to the gate; any null
  lookup returns false.
- The gate reads the world option string `[[ctx+0x1a8]+0x2a8]` (length at
  `+0x2b0`), extracts the query-style `From` value with `0x142892fb0`
  (splits on `?`, `=` via `0x141167500`, key compare `0x1411a8eb0`), and
  compares it with `L"Menu"` (`0x14793dac8`) case-insensitively. `From=Menu`
  returns **false**. Otherwise it compares the saved token FString
  (`[subsys+0x38]`/`[+0x40]`) with the FName
  `[[UBCS_DeveloperSettings_UserSettings+0x118]+0x270]` converted via
  `0x1413126a0`. It returns true and sets `[subsys+0x48] = 1` when
  `[+0x48] == 0` or the token matches; otherwise it returns false. No
  save-file I/O occurs in this path.
- `HasPlayedBootFlow` (thunk `0x144ccf540`, 9 instructions) simply returns
  byte `[this+0x48]` into `[r8]`.
- `NeedsFirstLanguageSelect` (thunk `0x144d35a80` -> impl `0x144dc0750`):
  reads the `NoLanguageSelect` setting (`0x14793abc0`, config helpers
  `0x1412842c0`/`0x1412d38c0`); if true returns false, else returns
  `[this+0x70] <= 1`.
- `ShowFirstLanguageSelectIfNeeded` (thunk `0x144cd2360` -> impl
  `0x144e47c60`): spawns `UBCS_AsyncAction_FirstLanguageSelect` (class
  accessor `0x144cc65a0`, class size `0x70`), stores widget/world context at
  `+0x40`, the widget class/argument at `+0x58`, timeout `10000` at `+0x68`,
  calls the activate virtual `[+0x2b0]`, and returns the async action.
  `HandleLanguageDecided` (thunk `0x144ccf200` -> impl `0x144e47a70`) guards
  `+0x6c`, unbinds `HandleLanguageDecided` (`0x14793dab0`) via helper
  `0x144e47b50`, clears the timer at `+0x30` (`0x144c98020`), sets
  `+0x6c = 1`, and tail-calls `[+0x2b8]`.
- `BCS_UserSettingsSubsystem` helpers (all four thunks resolve through the
  same native function table `0x5495801552`):
  - `GetDefaultCulture` thunk `0x144d34b40` -> impl `0x144dbddb0` (422
    instructions): reads the `epiclocale=` value, maps `Hant` to `zh-Hant`
    and the `es-419` aliases.
  - `GetCurrentLanguageIndex` thunk `0x144d34990` -> impl `0x144dbdcd0`.
  - `SetLanguageByIndex` thunk `0x144d36bc0` -> impl `0x144dc1ef0`
    (developer settings `0x144cec630`, culture mapping, apply-culture
    `0x14297b170`, in-memory update `0x144dc1920`).
  - `SaveCurrentLanguageIfNotSaved` thunk `0x144d36600` -> impl
    `0x144dc19c0`: returns immediately when `[this+0x70] > 1`; otherwise
    resolves the saved culture candidate (`0x144dbf460`) and persists the
    entry via `0x144dc1920` when the index is valid.
  - `DeleteSavedLanguage` thunk `0x144d347f0` -> impl `0x144dbd7d0`: builds
    keys including `SystemData` and calls save-map removal helpers
    `0x14287c260` / `0x14287b720`.
- `WB_Title_Logo` `Update Image` compares the current culture string:
  `en` -> index 0, `ja` -> 1, `zh-Hans` -> 2, any other -> 0.
- **ShowTitle caveat** — `Boot.umap`'s 127-opcode `ExecuteUbergraph_Boot` is
  printed in bytecode-offset order. `@1729 Delay(0.2 s)` -> `@15` removes
  `WB_Boot`, creates `WB_Title_C` and calls `AddToPlayerScreen(0)`; `@193`
  binds `OnLoaded`, `@216` calls `LoadAsset(LV_Sandbox_MainGame)`, and `@1114`
  prints `"Loaded MainGame Level"`. `@379`
  `OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, "")` and `@1285`
  `ExecuteConsoleCommand("r.SetRes 1920x1080f")` lie in blocks that are only
  reachable through `DevelopmentBuild` checks / latent continuations
  (`@1319`/`@1659`/`@1694`/`@1724`/`@1222`). Because p02 shows the title menu
  still displayed at `+240.6 s`, `@379` must not be treated as normal
  ShowTitle behavior; which debug/latent path reaches it is **open**
  (`p48_o3`). **Confirmed bytecode offsets; runtime branch unresolved.**

## 2. BCS_BootNoticeWidget and timers

Class `/Script/Bacchus.BCS_BootNoticeWidget`: `StaticClass` `0x144cc4710`
(reports class size `0x380`, class constructor `0x144cc9220` and function
registration callback `0x144ccd0b0`).

- **CDO constructor** `0x144cc9220` writes:
  | property | offset | value | immediate | instruction VA |
  |---|---|---|---|---|
  | `HoldTime` | `+0x338` | `5.0f` | `0x40a00000` | `0x144cc9244` |
  | `FadeInEndTime` | `+0x33c` | `0.5f` | `0x3f000000` | `0x144cc92b1` |
  | `MinInputTime` | `+0x340` | `0.5f` | `0x3f000000` | `0x144cc92bb` |
  It zeroes `+0x348..+0x370` (logo movie / media player references),
  `+0x378` dword, `+0x37c` word (guards).
- **BeginLogoMovie** thunk `0x144ccd5a0` -> impl `0x144e48530` (225 insns):
  guards entry latch `[+0x37c]` (already 1 -> return) and sets it to 1;
  stores the media-player argument at `+0x360`; reads
  `BootNoticeAutoAdvance` (`0x14793db58`) into `+0x379` earlier in init;
  binds `HandleLogoMovieEndReached` (`0x14793dad8`) on player `+0x30` via
  `0x144c97f10`; calls this virtual `+0x2c8` and the returned object's
  virtual `+0xd40`; calls `BCS_SkipButton::SetSkipAvailable(true)`
  (`0x144e5bca0`). If `BootNoticeAutoAdvance` is true and `+0x37d == 0`, it
  unbinds the delegate, closes the player (`0x143c25730`), disables skip and
  dispatches the finish event `0x144ccc4c0(this, 1)`. A null player
  dispatches `0x144ccc4c0(this, 0)` once (`+0x37d`).
- **HandleLogoMovieEndReached** thunk `0x144ccf220` -> impl `0x144e48af0`
  (3 insns): `lea r8, [rip+0x1b8d409]` points to UTF-16 `"End"`
  (`0x1469d5f00`), `xor edx, edx` sets `dl=0`, and `jmp 0x144e48770`
  tail-calls the common finish. `r8` is not read by `0x144e48770`.
- **SkipButton handler** `0x144e48b80` (6 insns): `cmp byte [rcx+0x37c], 0;
  je ret`; `lea r8, [rip+0x1b1a0d0]` points to UTF-16 `"Skip"`
  (`0x146962c60`), `mov dl, 1`, `jmp 0x144e48770`. (An earlier annotation
  claimed this handler's `r8` pointed at `"Middle Mouse Button"` at
  `0x1469d5c60`; that is wrong/unrelated — the handler references `"Skip"` and
  `r8` is never read by `0x144e48770`.)
- **Common finish** `0x144e48770` (85 insns): if `+0x37d == 0`, mark
  `+0x37d = 1`; if the media player at `+0x360` is non-null, remove the
  `HandleLogoMovieEndReached` delegate from player `+0x30` (helpers
  `0x141304350`/`0x141504cc0`/`0x141486b20`); if `dl != 0`, close the player
  (`0x143c25730`); if `SkipButton` at `+0x330` is non-null, call
  `SetSkipAvailable(false)` (`0x144e5bca0`); finally dispatch
  `0x144ccc4c0(this, dl)` (UFUNCTION dispatch by dynamic FName lookup
  `0x1414ca620` and vtable `+0x250`). `dl` is the skipped flag: natural end
  calls with `dl=0`, SkipButton with `dl=1`.
- **GetLocalizedLogoMovie** thunk `0x144cce4a0` -> impl `0x144e488c0`:
  copies current culture (`0x1411fe200` -> `0x1411c7b60`); if
  `StartsWith("ja", ignore case)` -> `+0x348` (JP); else if
  `StartsWith("zh-Hans")` or `Stricmp == "zh-CN"` or `== "zh-SG"` ->
  `+0x358` (SC); else `+0x350` (EN). Null result falls back to `+0x350`.
- **Init** `0x144e48c80`: sets `+0x37a = 0` and `+0x360 = 0`; reads
  `BootNoticeAutoAdvance` into `+0x379`; if `SkipButton` (`[+0x330]`) exists
  it binds its delegate to the skip handler `0x144e48b80` via `0x144b38a20`,
  calls `SetSkipAvailable(false)` and `0x144e5baf0`; when `+0x379 == 0` it
  wires the embedded auto-advance wait delegate at `+0x328`/`+0x368`.
- **SkipButton::SetSkipAvailable** thunk `0x144d29950` -> impl `0x144e5bca0`
  (173 insns), called with true when the logo movie starts and false when
  the notice/logo phase finishes.
- **Boot timeline**: the b18 `Start_INST` opacity keys are at ticks
  `0 / 30000 / 300000 / 330000` at `60000` ticks/s = `0 / 0.5 / 5.0 / 5.5` s
  (`0.5 s` fade-in, `4.5 s` hold, `0.5 s` fade-out, `5.5 s` total). The CDO
  `FadeInEndTime` (`0.5`) and `MinInputTime` (`0.5`) agree with the `0.5 s`
  fade-in, but `HoldTime` (`5.0`) is `0.5 s` longer than the `4.5 s` animation
  hold. The relation is not fully resolved (`p48_o2`): the widget may hold
  for `HoldTime` from fade-in end (or has an extra 0.5 s before/after the
  animation), while the visible animation itself is 5.5 s. Either way the
  clean-room `hold_seconds` values (`0.75` in `boot_config.json` and the
  host's synthetic `4.5`) are not the recovered CDO default `5.0`.

## 3. WB_Boot and the in-game splash / notice

From `tools/rev/ui_kismet_dump` output on
`/Game/Bacchus/Art/UI/Boot/WB_Boot.uasset` (`WB_Boot_C`, 7 functions,
`ExecuteUbergraph_WB_Boot` 46 bytecode ops):

- `RequestStart` -> `@787`; `Play LogoMovie` -> `@602`;
  `PreConstruct` -> `@601`; `OnLogoMovieFinished` -> `@904`; the animation
  proxy `Finished_32035D8A4CCF0D7170D3F6848960AEA3` -> `@73`.
- `@15`: `AA_logo` visibility = Collapsed(3); `@53` `BeginLogoMovie(MediaPlayer)`.
- `@787`: if `FamMediaPlayer.IsPlaying()` is false, `OpenSource(Object<T_FAM_STANDBY_A_TYPEC_07>)`;
  then `@627` `NewPlayAnimationProxyObject(Result, self, Start, 0, 1, 0, 1)`
  with its `Finished` delegate bound to `@73`.
- `@73`: `FamMediaPlayer.Close()`; `Play LogoMovie` -> `@120`+ opens the
  localized logo clip on `MediaPlayer` via `OpenSourceLatent(self, …,
  GetLocalizedLogoMovie(), MediaPlayerOptions{Tracks={0,-1,-1,-1,-1,-1,0},
  TracksByLanguage={"","","",""}, TrackSelection=1, SeekTimeType=1,
  PlayOnOpen=0, Loop=0})` (`@477`) and calls `BeginLogoMovie`.
- `@607`: on `OnLogoMovieFinished` (both natural end and skip), broadcasts
  `OnFinishFadeOut`, which Boot.umap binds to `Show Title`.

So the visible "splash" and notice during boot are produced entirely by
`WB_Boot`: the Fam standby clip `T_FAM_STANDBY_A_TYPEC_07` followed by the
localized `T_PRERENDER_OP_*` logo movie (`GetLocalizedLogoMovie`) with the
notice/skip overlay from `BCS_BootNoticeWidget`. This is separate from the
engine Windows splash (`FPlatformSplash::Show`, `0x75534b0`), which the p02
capture suppressed with `-nosplash`.

## 4. Boot.umap Blueprint graph (kismet-derived)

`/Game/Bacchus/Maps/Boot.umap` (`11` functions, 84 functions across the 5
packages with bytecode):

| node | evidence | transition |
|---|---|---|
| `Boot.BeginPlay` | `ReceiveBeginPlay` -> `ExecuteUbergraph_Boot(1229)`; `ShouldPlayBootFlow` call `@1229` | `true` -> Language Select; `false` -> `Show Title` |
| `FirstLanguageSelectIfNeeded` | `@575` `ShowFirstLanguageSelectIfNeeded(self, WB_LanguageSelect_C, 10000)`; bind `OnFinished` -> `@560`; `@713` `Activate()` | `OnFinished` -> `Start Boot Flow` (`ExecuteUbergraph_Boot(560)` -> `@939`) |
| `StartBootFlow` | `@1355`: `SetActorTickEnabled(false)`; `GetPlayerController(0)->bShowMouseCursor = true`; `Create(WB_Boot_C)`; bind `WB_Boot.OnFinishFadeOut` -> `Show Title`; `AddToPlayerScreen(10000)`; `@484` `IsValid(WB_Boot)` -> `@523` `RequestStart()` | `WB_Boot.OnFinishFadeOut` -> `Show Title` |
| `WB_Boot` notice/logo | `@787` `RequestStart` -> `@73` / `@477` `OpenSourceLatent` -> `BeginLogoMovie`; natural end `HandleLogoMovieEndReached` -> `0x144e48af0` -> `0x144e48770(skipped=0)`; skip `0x144e48b80` -> `0x144e48770(skipped=1)`; `OnLogoMovieFinished` -> `@904` -> `@607 OnFinishFadeOut` | `OnFinishFadeOut` -> `Show Title` |
| `ShowTitle` | `@1729` `Delay(0.2 s)` -> `@15`: `RemoveFromParent(WB_Boot)`; `Create(WB_Title_C)`; `AddToPlayerScreen(0)`; `@193` bind; `@216` `LoadAsset(LV_Sandbox_MainGame)` -> `@1114 OnLoaded` `PrintString("Loaded MainGame Level")`. The same offset-sorted ubergraph also holds `@379` `OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, "")` and `DevelopmentBuild @1285` `r.SetRes 1920x1080f`, but p02 shows the Title screen still displayed at `+240.6 s`; `@379` is not unconditional ShowTitle behavior (latent/DevelopmentBuild block chaining open, `p48_o3`) | Title menu choices below |

Development-only inputs in `Boot.umap`: `InpActEvt_AnyKey` (`@1784`),
`InpActEvt_One` (`@1789`), `InpActEvt_F` (`@1794`), `InpActEvt_Two` (`@1799`
— the `DevelopmentBuild` gated debug keys).

## 5. WB_Title handler table (kismet-derived)

`/Game/Bacchus/Art/UI/Title/WB_Title.uasset` (`WB_Title_C`, 49 functions, 16
handler records incl. `Construct` and `PreConstruct`).
`OnRootWidgetAdded` / `OnRootWidgetRemoved` in `BP_PlayerController_Boot`
(`@306` / `@420`) switch the input mode (`bShowMouseCursor=true`,
`SetIgnoreLookInput(true)`, `SetIgnoreMoveInput(true)`,
`SetInputMode_GameAndUIEx(self, ActiveWidget, 1, true, false)` when a root
widget is added; cursor false + ignores false + `SetInputMode_GameOnly(self,
false)` when removed).

| widget / event | ubergraph offset | direct actions |
|---|---|---|
| `Button_NewGame` | 6681 | goto `@2342`: `DoesSaveDataExist?`; true -> `@2428 OpenConfirmDialog(WB_Setting_Confirm_C, NewGameConfirmMessage, "NewGame", 120)`; false -> `@2475 OpenDifficultySelect(WB_DifficultySelect_C, 120)` |
| `Button_NewGame_1` | 6912 | `OpenConfirmDialog(WB_Setting_Confirm_C, DeleteSaveConfirmMessage, "DeleteSaveData", 120)` |
| `Button_Continue` | 6686 | goto `@3938`: `PrepareNormalContinueFromTitle()`; false -> return; true -> `@4020 SetMenuInputLocked(true)`; `@4031 FadeInV2 1.5 s` (Finished_D779 -> `@6680`); `@4224 bStartNewGame=false`; `@4257 Play Movie OpenDoor`; goto `@727`: `StopAllBGM(3f)`, `WB_Common_Frame.Play FadeOut`, `@928 RunScriptAsync(CS_Title_Continue)`; OnCompleted_83CD (`@2101`) -> `@2120 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, "From=Continue?")` |
| `Button_Challenge` | 8271 | goto `@4918`: `MarkChallengeSeen`; `ChallengeNewBadge.SetVisibility(1)`; goto `@4810`: `DoesChallengeSaveExist?`; false -> `@4901 SetMenuInputLocked(true)`; goto `@3611 bStartNewGame=false`; goto `@3345 StartChallengeFromTitle` (false -> `@3599 SetMenuInputLocked(false)`); true -> `@3431 FadeInV2 1.5 s` (Finished_01AD -> `@2684`), `@2685 AsyncSaveData`, `@2757 Play Movie OpenDoor`, `@2972 RunScriptAsync(CS_Title_Continue)`, OnCompleted_640F (`@3719`) -> `@3768 GetChallengeStartMapOptions` -> `@3818 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, options)`. `@4810` true -> `@4542 GetChallengeContinueLabel` + `SYS_05BTN_TTL_000` -> `@4695 OpenChoiceDialog(WB_ChoiseSimple_C, [label, SYS_05BTN_TTL_000], "ChallengeChoice", 120)` |
| `Button_Setting` | 6691 | goto `@5970`: `@6024 OpenSettingMenu(GetOwningPlayer(), false)`; `@6106 RunSettingMenuScript(self, CS_Title_Settings)` |
| `Button_Exit` | 6696 | `OpenConfirmDialog(WB_Setting_Confirm_C, ExitConfirmMessage, "Exit", 120)`; OnConfirmDialogResult (`bConfirmed && RequestId=="Exit"`) -> `@8144 Start Quit` -> `@8179` goto `@7747`: `SetMenuInputLocked(true)`, `FadeInV2 1.5 s` (Finished_2173 -> `@1301`), `@1302 StopAllBGM(3f)`, `WB_Common_Frame.Play FadeOut`, `@1503 RunScriptAsync(CS_Title_Exit)`; OnCompleted_3252 (`@2287`) -> `@2306 QuitGame(self, NoObject, 0, false)` |
| `Button_Credits` | 8276 | `OpenCreditsDialog(WB_Credits_C, 120)` |
| `Button_QQ` | 6809 | `LaunchURL("https://x.com/pukeygoddess")` |
| `Button_Discord` | 6743 | `LaunchURL("https://alliance-arts.co.jp/redirect/whoyou_discord/ ")` (trailing space present in bytecode) |
| `Button_X` | 6848 | `LaunchURL("https://steamcommunity.com/app/4150720/discussions/")` |
| `Button_StreamGuide` | 8716 | `LaunchURL("https://alliance-arts.co.jp/news-detail/2793/")` |
| `OnDifficultySelected` | 8185 | `@8185 BCS_PlayerProgressSubsystem::StartNewGameWithDifficulty(Difficulty)`; goto `@8164 Start New Game`; goto `@7731 SetMenuInputLocked(true)`; goto `@5033`: `PlayManagedSE(DoorBell)`, `@5180 AsyncSaveData`, `@5252 bStartNewGame=true`, `@5286 FadeInV2 1.5 s`, `@5449 Play Movie OpenDoor`, `@5463 WB_Common_Frame.Play FadeOut`, `@5597 RunScriptAsync(CS_Title_NewGame)`; OnCompleted_FCE6 (`@1916`) -> `@1935 OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, "From=NewGame?")` |
| `OnConfirmDialogResult` | 7926 | `bConfirmed == false` -> return; `ChallengeNewGame` -> `@7992 StartChallengeNewGame` -> `@8301` goto `@4901`; `NewGame` -> `@8063 OpenDifficultySelect(WB_DifficultySelect_C, 120)`; `Exit` -> `@8144 Start Quit`; any other (`DeleteSaveData`) -> `@2501 GetGameInstanceSubsystem(BCS_UserSettingsSubsystem).DeleteSavedLanguage()` `@2531`; `@2563 Clear SaveData()` (`DeleteSaveData`, re-read `DoesSaveDataExist` -> `Button_Continue.SetIsEnabled`, `RefreshChallengeButton`); `@2607 PlayManagedSE(ClickButton_Important, "None")` |
| `OnChoiceDialogResult` | 8429 | `RequestId == "ChallengeChoice"` else return; ChoiceIndex==1 -> `@8529 StartChallengeContinue` -> `@8306 PlayManagedSE(DoorBell)`, `@8412 SetMenuInputLocked(true)`, goto `@4742 bStartNewGame=false`, goto `@4276 PrepareChallengeContinueFromTitle` (false -> `@4530 SetMenuInputLocked(false)`; true -> `@4362 FadeInV2 1.5 s` (Finished_21F4 -> `@4917`), goto `@2757` OpenDoor / `@2972` CS_Title_Continue -> `GetChallengeStartMapOptions` -> OpenLevel options); ChoiceIndex==2 -> `@8588 MakeLiteralText(SYS_05BTN_TTL_081)` -> `@8669 OpenConfirmDialog(WB_Setting_Confirm_C, text, "ChallengeNewGame", 120)` |
| `Construct` | 7348 | `@7348 FadeInV2 1.0 s` (bind Finished_3392 -> `@8184`); `@7541 DoesSaveDataExist` -> `@7583 Button_Continue.SetIsEnabled`; `@7628 GetGameInstanceSubsystem(BCS_AudioSubsystem)`; `@7658 SetBGM(0, bgm010)`; `@7711 RefreshChallengeButton()` |
| `PreConstruct` | 7726 | goto `@6959`: `@7149 Version.SetText(IsDemoBuild() ? SYS_VERSION_DEMO_000 : SYS_VERSION_000)`; `@7238 BranchByGameEdition`: edition 0 -> `@337`, edition 1 -> `@175` (`Overlay_Issue` + `Box_StreamGuide` `SetVisibility(1)`; `Button_Discord`/`Button_Credits` explicit navigation), other -> pop-flow; `@337`/`@175` -> `@628 OpenSourceLatent(MediaPlayer, T_PRERENDER_TITLE, MediaPlayerOptions{Tracks={0,-1,-1,-1,-1,-1,0}, TrackSelection=1, SeekTimeType=1, PlayOnOpen=1, Loop=1})` |

Other WB_Title facts:

- Background video: `OpenSourceLatent(self,
  MediaPlayerOptions{Tracks={0,-1,-1,-1,-1,-1,0}, TrackSelection=1,
  SeekTimeType=1, PlayOnOpen=1, Loop=1}, Object<T_PRERENDER_TITLE>)` `@628`
  (reached from `PreConstruct` via `@6959`/`@7238`).
- Door-open video: `T_PRERENDER_DOOR_OPEN` `@6526` (New Game / Continue
  path); `Play Movie OpenDoor` wrapper calls `ExecuteUbergraph_WB_Title(6159)`.
- Scripts: `CS_Title_NewGame` `@5597`, `CS_Title_Continue` `@928`/`@2972`,
  `CS_Title_Exit` `@1503`, `CS_Title_Settings` `@6106`.
- Helper functions called from the graph: `Clear SaveData` (`DeleteSaveData`,
  re-read `DoesSaveDataExist`, `Button_Continue.SetIsEnabled`,
  `RefreshChallengeButton`) and `RefreshChallengeButton`
  (`IsChallengeUnlocked` -> `Button_Challenge.SetVisibility(4/1)`;
  `IsChallengeNew` -> `ChallengeNewBadge.SetVisibility(3/1)`).
- `NewGame` and `Continue` open `LV_Sandbox_MainGame` with option strings
  `"From=NewGame?"` (`@1935`) and `"From=Continue?"` (`@2120`),
  respectively. The `From` option is the same key read by
  `ShouldPlayBootFlow`, so returning to the title/menu with
  `From=Menu` suppresses the boot flow on the next map load.
- Handler action lists above are extracted from the CUE4Parse kismet
  pseudo-lines; exact CFG block ordering between latent continuations and
  `DevelopmentBuild` branches remains open (`p48_o3`).

## 6. Corrections to b15 / b18 (citations)

The earlier b15/b18 reports and `docs/gameplay/boot_sequence.md` /
`docs/gameplay/boot_state_machine.md` were produced before the boot
functions were decompiled. Recovered facts correct them as follows:

1. **Order of first-run language selection vs. notice/logo** —
   `boot_sequence.md` §1 item 5 and §8, and `boot_state_machine.md` state
   `loading -> boot_notice -> boot_logo -> language_select`. Recovered:
   `Boot.umap` calls `ShowFirstLanguageSelectIfNeeded` **first**, and only on
   its `OnFinished` starts `WB_Boot` (notice/splash + logo). p02 confirms the
   same order: Language Select (~96.8 s) -> confirm -> Alliance Arts splash
   (~143.0 s) -> "A Request from Hell's Bar" notice (~183.7 s) -> Reflux logo
   (~190.4 s) -> Title (~240.6 s). **Confirmed (static bytecode) +
   p02_observed.**
2. **Boot-flow gate logic** — b15/b18 listed `ShouldPlayBootFlow` /
   `HasPlayedBootFlow` as names with hypothesis `u5` and assumed a persisted
   flag. Recovered: `HasPlayedBootFlow` only returns byte `[+0x48]`;
   `ShouldPlayBootFlow` reads the `From` query option, returns false for
   `From=Menu`, otherwise compares the saved token FString (`[+0x38]`) with
   the developer-settings token FName (`+0x118 -> +0x270`) and sets
   `[+0x48]=1` when `[+0x48]==0` or tokens match. No save-file read occurs in
   this path. **Confirmed code; persistence of `+0x38` open (p48_o1).**
3. **BootNotice timers** — b18 u2 left `HoldTime`/`FadeInEndTime`/
   `MinInputTime` CDO values unresolved and the host used synthetic timings.
   Recovered: CDO ctor `0x144cc9220` writes `5.0f` / `0.5f` / `0.5f` at
   `+0x338` / `+0x33c` / `+0x340`. The b18 `Start_INST` timeline is
   `0.5 s` fade-in + `4.5 s` hold + `0.5 s` fade-out = `5.5 s`, so
   `FadeInEndTime`/`MinInputTime` match the 0.5 s phases while `HoldTime=5.0`
   is 0.5 s longer than the 4.5 s animation hold; how the two compose is open
   (`p48_o2`). **Confirmed values and metadata names; offset pairing high
   confidence; HoldTime/timeline relation open.**
4. **Localized logo selection** — b15 checklist item 9 said "SC for
   zh-Hans/zh-Hant"; b18 u7 was unsure of the media path. Recovered:
   `GetLocalizedLogoMovie` selects JP (`+0x348`) for `ja*`, SC (`+0x358`)
   for `zh-Hans*` or exact `zh-CN`/`zh-SG`, and EN (`+0x350`) for everything
   else — **including `zh-Hant`**, which therefore falls back to English,
   not SC. `WB_Boot` opens the selected clip with `OpenSourceLatent` and
   plays `T_FAM_STANDBY_A_TYPEC_07` first on `FamMediaPlayer`. **Confirmed
   code + kismet.**
5. **Title menu actions** — b15 listed only New Game / Continue / Settings /
   Exit and left Continue availability unverified. Recovered: 16 handler
   records in §5 (11 button handlers, `OnDifficultySelected`,
   `OnConfirmDialogResult`, `OnChoiceDialogResult`, `Construct`,
   `PreConstruct`); `Button_Continue` is enabled iff
   `BCS_PlayerProgressSubsystem::DoesSaveDataExist`, Challenge / Credits / QQ /
   Discord / X / StreamGuide exist, `Challenge`/`Confirm` paths call
   `DoesChallengeSaveExist`/`GetChallengeContinueLabel`/`StartChallengeFromTitle`
   or `PrepareChallengeContinueFromTitle` and open options from
   `GetChallengeStartMapOptions`, and NewGame/Continue open
   `LV_Sandbox_MainGame` with `From=NewGame?` / `From=Continue?`.
   `OnConfirmDialogResult` `DeleteSaveData` calls `DeleteSavedLanguage` then
   `Clear SaveData` (`DeleteSaveData` + refresh Continue/Challenge) and plays
   `ClickButton_Important`. **Confirmed kismet handlers; exact CFG block
   chaining for latent/DevelopmentBuild continuations open (`p48_o3`).**
6. **Splash** — b15 treated the host splash as optional/synthetic (0.10 s)
   and unlinked from `Boot.umap`. Recovered: the visible boot splash/branding
   is `WB_Boot`'s Fam standby clip plus localized `T_PRERENDER_OP_*` logo
   movie with the `BCS_BootNoticeWidget` overlay; the engine Windows splash
   is separate (`FPlatformSplash::Show` `0x75534b0`). **Confirmed kismet +
   p02_observed screenshots.**

## 7. Live p02 runtime trace

Source: `analysis/rev/captures/trace.jsonl` (1,292 records, 304,001 bytes,
SHA-256 `333aebf114ed5ff6937a0fc7e95e598d34265b972babd18de754ff2e91965620`,
session UTC `2026-12-30T01:03:13.853Z..2026-12-30T02:07:37.705Z`,
launch args `-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering
-nosplash`). The capture was a first run with no system save.

| observed event | p02 trace (seq, t_ms, UTC) | screenshot (bytes, SHA-256) |
|---|---|---|
| window title `PUKEY GODDESS SHOT TRICK  ` | ~+1.4 s | — |
| first drawn frame `probe_01` (pure black, WARP startup) | `seq 8`, `32399 ms`, `01:03:45.771Z` | `001_probe_01.png` (1,586 B) = `3a693f9f9c1c0e9b7f64c92339813a291b629eddc90b3a2293e5b480cb90b66d` |
| Language Select (`probe_02`, 15 language buttons + Confirm) | `seq 16`, `96823 ms`, `01:04:50.193Z` | `002_probe_02.png` (58,166 B) = `23833fcbd8a16056945f14e179a9b50eca13966b1aac9d2d3ad98c76935ece95` |
| ENTER x2 (`seq 20` +136,524 ms / `seq 24` +138,695 ms) -> Alliance Arts splash | `seq 28`, `143010 ms`, `01:05:36.382Z` | `003_after_lang_confirm.png` (69,415 B) = `ea52462c0a40bc2035f54f824504d711d10b2537f4c2a5f77721c06b518a6829` |
| liver artwork notice "A Request from Hell's Bar" | `seq 35`, `183758 ms`, `01:06:17.129Z` | `004_after_splash_wait.png` (700,732 B) = `79906079505a024c32189c213ee229bca459fce858b838139b405f9df9863e4f` |
| Reflux logo | `seq 42`, `190364 ms`, `01:06:23.736Z` | `005_after_splash_wait2.png` (478,457 B) = `805c463e7cdf22873c97f212be98fcc24fcc82dacb1ee589e986525158a8a0b6` |
| Title menu (`006_video_05`) | `seq 49`, `240554 ms`, `01:07:13.926Z` | `006_video_05.png` (543,313 B) = `7ceabb62d2ee56e62214db62eff50d7515ddabbdb45e85004c5c4d9d63f53dd3` |

The slow +32 s first frame is the WARP software-renderer startup, not a game
timer. The observed sequence matches the static graph in §1; the Title menu is
still displayed at `+240.6 s`, which is why the `@379` main-game `OpenLevel`
block in `Boot.umap` is treated as latent/DevelopmentBuild-only (`p48_o3`).
The curated screenshot manifest (`work/p02_golden_manifest.json`) contains
these six events with the exact `trace_seq`/`t_ms`/bytes/hash values; its
`trace` field quotes a stale CRLF working-tree length/hash (`305,293 B`,
`7f344ddb...`), while the committed trace blob is `304,001 B` with SHA-256
`333aebf114ed5ff6937a0fc7e95e598d34265b972babd18de754ff2e91965620`.

## 8. Helper functions checked

| VA | role |
|---|---|
| `0x1411a8eb0` | Case-insensitive NUL-terminated UTF-16 compare (`stricmp`); folds ASCII letters through table `0x14693a280`, returns 0 when equal. Used for `"Menu"`, `"zh-CN"`, `"zh-SG"` and the saved-token comparison. |
| `0x14117b870` | `StartsWith(FString this, TCHAR* prefix, int count, int mode)`; mode 1 uses case-insensitive compare `0x1411a9210`, else case-sensitive `[0x1468f2d98]`. Used for `"ja"` (2) and `"zh-Hans"` (7). |
| `0x142892fb0` | Query-style option extractor: splits on `?` (`0x1428861e0`), finds `=` (`0x141167500`), compares keys via `0x1411a8eb0`; returns the value for `"From"` or empty. |
| `0x1413126a0` | `FName::ToString` using global name pool `0x14884db00` (index low 32 bits, number high 32 bits). |
| `0x14115ec10` | FString copy from a NUL-terminated TCHAR*. |
| `0x144cec630` | `GetDefault<UBCS_DeveloperSettings_UserSettings>` CDO accessor (class size `0x340`). |
| `0x144cc4200` | `StaticClass` for `UBCS_BootFlowSubsystem`. |
| `0x144cc65a0` | `StaticClass` for `UBCS_AsyncAction_FirstLanguageSelect`. |

## 9. Open questions / next probes

1. **p48_o1** — Source/persistence of `BCS_BootFlowSubsystem` `[+0x38]`
   saved token, and what `[[UBCS_DeveloperSettings_UserSettings+0x118]+0x270]`
   names (candidate string `SkipBootFlow` at `0x147869dd0`, semantics
   unresolved). Next probe: find writes to `[+0x38]`/`[+0x40]`, inspect the
   CDO initializer of `BCS_DeveloperSettings_UserSettings` (`0x144db1f30` /
   `0x144cec630` layout), xrefs to `0x147869dd0`.
2. **p48_o2** — Exact semantics of `BCS_BootNoticeWidget` flags
   `+0x379/+0x37a/+0x37b/+0x37c/+0x37d`, the input gate `0x144e48290`, and
   how `HoldTime=5.0 s` composes with the `Start_INST` 4.5 s animation hold.
   Next probe: decompile `0x144e48290` / `0x144e48c80` and its wait/timeline
   consumers, and map `BCS_WaitDelayOrInputDelegate` flags.
3. **p48_o3** — Exact `WB_Title`/`Boot` ubergraph block chaining for
   `CS_Title_NewGame`/`Continue`/`Exit`, the `DeleteSaveData` ->
   `DeleteSavedLanguage` -> `AsyncSaveData` sequence, and the `Boot.umap`
   `ShowTitle` latent/DevelopmentBuild blocks `@379
   OpenLevelBySoftObjectPtr(LV_Sandbox_MainGame, true, "")` / `@1285
   r.SetRes 1920x1080f` (p02 shows Title remains displayed at `+240.6 s`, so
   `@379` is not unconditional `ShowTitle` behavior). Next probe: lift the
   `Boot`/`WB_Title` CFG with jump targets (the `push`/`pop-flow` continuation
   stack) or run a live title capture through the p02 / `ueintrospect`
   harness.
4. **p48_o4** — The 10 s timeout in `ShowFirstLanguageSelectIfNeeded`: which
   language is auto-selected when no input arrives. Next probe: decompile the
   async action virtuals `+0x2b0`/`+0x2b8` and the timer set at `+0x30` in
   `0x144e47c60` / `0x144e47a70`.
5. **p48_o5** — `WB_LanguageSelect` internal widget flow is not covered by the
   hash-pinned kismet dump: it scanned 4,201 packages, matched 7, and has
   functions for 5 packages (`Boot`, `WB_Boot`, `WB_Title`, `WB_Title_Logo`,
   `BP_PlayerController_Boot`); no `WB_LanguageSelect` package is present.
   Only p02 screenshot 002 (15 language buttons + Confirm) and the native
   UserSettings/Culture helpers are confirmed. Next probe: dump
   `/Game/Bacchus/.../WB_LanguageSelect` bytecode with `tools/rev/ui_kismet_dump`
   (extend the package filter) and lift its `Construct`/handlers and
   `OnFinished` dispatch.

## 10. Reproducing

Requirements: Python 3.10+, `pefile` (tested `2024.8.26`), `capstone`
(tested `5.0.7`), and the original shipping exe in `C:\dgps4-cache\original`
(restored by `python bin\ps4-fetch.py ensure`).

```powershell
# Quick verification from repo root (exe required; kismet section reused from committed JSON):
python tools\rev\p48_boot_probe.py --check --out analysis\rev\boot_functions.json

# Full regeneration (requires kismet_boot.json from tools/rev/ui_kismet_dump, CUE4Parse 1.2.2.202612,
# sha256 1b03f2a40ce2b8c03b14b2c73862e9426803aa16b79aa611635afdaec3b82785; raw dump not committed):
python tools\rev\p48_boot_probe.py --exe "C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe" --kismet path\to\kismet_boot.json --out analysis\rev\boot_functions.json
```

Observed output of the last regeneration:

```
exe sha256=9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082 bytes=151393064
functions=43 strings=18 assertions=100 failed=0
CDO defaults: HoldTime=5.0, FadeInEndTime=0.5, MinInputTime=0.5
wrote analysis\rev\boot_functions.json (168669 bytes, sha256=a1b90aabd2827f5b4e2537a976d15fa184ad392c06180945d312815d8232a642)
```

`--check` then prints
`PASS --check: analysis\rev\boot_functions.json is byte-identical to regenerated probe output`.
Both `--check` (embedded kismet) and `--kismet ..\work\kismet_boot.json --check`
were run and passed after the final regeneration.
The raw kismet dump is a derived extract of cooked `.uasset` bytecode and is
intentionally not committed; only the compact per-package summary, filtered
pseudo-lines, function call lists and entry offsets are embedded in
`boot_functions.json` alongside its input SHA-256.
