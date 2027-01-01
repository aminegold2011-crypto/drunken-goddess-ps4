# G01 — Audio fidelity (original BGM / SE / voice + Settings volumes)

- **Unit:** G01 (overall-fidelity package; **not** part of the v1.2 20-unit / F-series ledger, never counted in task4 X/20)
- **Agent:** Windows RDP coding agent (`C:\agent-kit`, no Xcode / `xcrun` / iOS simulator / device)
- **Status:** **IMPLEMENTED (all integration code in place) — PENDING ASSET for the real audio binaries — PENDING MAC for compile/build/simulator/device verification.**
- **No task-progress files touched** (`task*.txt`, `fuction.txt`, `overall.txt`, `set-progress.sh`), no other workspace modified, no secrets written.

## 1. What was done

Replaced the log-only audio placeholders with a real `AVAudioPlayer`-based audio engine and wired the original cue triggers at the existing logical sites:

1. **`Sources/AudioEngine.swift`** (new, 592 lines, AVFoundation/UIKit/QuartzCore, iOS 16, no third-party deps):
   - BGM: base BGM bands (`baseBGM`), event BGM (`eventBGM` / `scriptPlayBGM`), `BattleBGMByAlcohol` band selection support via caller, `SearchBGM`, title/BGM stop/crossfade (`stopBGM`, `eventBGMEnd`), `musicLevel`, `scriptEnds`, with 30 Hz fades and owner tracking (`DGUI.cpp` / `DGScript.cpp` / `DGMatch.cpp` semantics).
   - Pause/resume: `setGamePaused` freezes only BGM/voice (SE with `ui: true` keeps playing, matching `bIsUISound = true` in `DGScript.cpp:288`); app background/foreground (`onWillResignActive`/`onDidBecomeActive`) and `AVAudioSession` interruptions (`onInterruption`, `AVAudioSessionInterruptionTypeKey`) suspend and resume without losing fade positions.
   - SE: one-shot playback with fade-in, looping, named loops (`ExpGauge_Loop` under name `"Exp"`), UI SE, lookup order `SE_ → Voice_ → ME_ → BGM_` matching `DGScript.cpp:279-288`.
   - Voice: `playVoice`, `dialogueVoice(_:noVoice:)` (empty key or `noVoice` plays nothing), `stopVoice` (0.1 s fade), `isVoicePlaying`, natural replacement of the previous voice.
   - Live volumes: `reloadVolumes()` recomputes `Master × (BGM | SE | Voice)`; zero in any factor silences that category (`applyVolume`), clamped 0…1 (`Settings.clamp`).
   - Missing assets: never synthesizes tones/substitutes cues; logs `Audio: missing asset <cue>` once per canonical cue and stays silent.
   - Asset resolution: `DG_AUDIO_DIR` env override → `Bundle.main` `audio/` subdirectory → bundle root; extensions `.wav`, `.m4a`, `.caf`, `.aiff`, `.aif`, `.mp3`.
2. **`Sources/Flow.swift`**: voice dialogue wiring in `DialogueRunner` (per-line `voices: [[String]]`, `startVoice` → `dialogueVoice`, `stopVoice` on finish/cancel, manual `playVoice` for `EVE_000_020` in the walk opening) plus all title/event BGM and event SE triggers.
3. **`Sources/MatchUI.swift`** (74 call sites): match/search BGM bands, battle result levels, all match SEs, game-menu open/close/leave BGM pause/stop, growth `ExpGauge_Loop` named loop, ending button SEs.
4. **`Sources/MatchCards.swift`** (7), **`Sources/MatchFlowUI.swift`** (3), **`Sources/SettingsUI.swift`** (6 + button sound overrides), **`Sources/WBView.swift`** (2 + `soundClick`/`soundFocus` override fields).
5. **`scripts/extract_audio.py`** (new, 635 lines): derives the 839-cue manifest from shipped JSON + C++ literal cues, accepts `--source` / `--pak` / `--utoc --ucas`, decodes `.binka` (vgmstream-cli/bink2wav), unpacks `.pak` (repak), exports IoStore (retoc), converts to 16-bit PCM WAV. Never creates fake audio; without a source it prints **PENDING ASSET** and exits 2.
6. **`docs/AUDIO_ASSET_MANIFEST.md`** (new, 905 lines): complete list of all 839 cues with output file, original `/Game/Bacchus/Audio/...` path, kind, and evidence sources, plus extraction instructions.

### Game-over double volume call (found during this pass, fixed)
`MatchUI.swift` previously called `musicLevel(1, duration: 0.5)` and immediately `musicLevel(0.3, duration: 0.3)`; the second overwrote the first. The redundant `musicLevel(1, …)` line was removed, leaving `musicLevel(0.3, duration: 0.3)` after `scriptPlayBGM("bgm200", …)` (`MatchUI.swift:2030-2034`). See disclosure D3.

## 2. Cue inventory

Volume groups are the original `DGSet` categories: `Master × BGM`, `Master × SE` (SE, ME, and SE-routed cues), `Master × Voice`. All cues are one-shots unless marked loop. Bundle files are `Resources/audio/<id>.wav` (`.m4a/.caf/.aiff/.aif/.mp3` also accepted).

### 2.1 BGM cues

| Bundle cue id | Runtime trigger site (`file:line`) | Original script/data source | Mode / volume group |
|---|---|---|---|
| `BGM_bgm010` | `Flow.swift:374`; `Flow.swift:694` | `DGMenus.cpp:155` title `Ready -> U->BGM("bgm010")`; `Scripts.json` `CS_EVENT_000_00` cmds 3,7-13 `PlayBGM bgm010` (1/1) | loop; title base BGM (`playBGM`), event BGM (`scriptPlayBGM` fadeIn 1/fadeOut 1); BGM |
| `BGM_bgm070` | `Flow.swift:696`; `MatchUI.swift:372→375` | `CS_EVENT_000_00` `PlayBGM bgm070` (2/1); `DA_GameLevel_01` `SearchBGM`; `DGMatch.cpp:69/124` SearchMusic fallback | loop; event BGM (`scriptPlayBGM` 2/1) / base search BGM (`baseBGM` 1/1); BGM |
| `BGM_bgm150_2` | `Flow.swift:1271` (via `onLineShown` at 1270) | `CS_EVENT_000_01` cmds 68-69 `PlayBGM bgm150_2` fade 0/1 + `SetBGMVolume` 1.0/1.0 after `EVE_000_080` | loop; event BGM (`scriptPlayBGM` fadeIn 0/fadeOut 1) + `musicLevel(1, 1s)`; BGM |
| `BGM_bgm200` | `MatchUI.swift:2033` | `CS_EVENT_020_00` cmds 17-18 `PlayBGM bgm200` fade 1/1 | loop; event BGM (`scriptPlayBGM` keepAfterScript true, owner 0); BGM |
| `BGM_bgm020_1`, `BGM_bgm020_2`, `BGM_bgm020_4` | `MatchUI.swift:363` `matchMusic()` (called at 440, 907, 1900) | `DA_GameLevel_01.json` `BattleBGMByAlcohol` minAlcohol 0 / 7 / 14 | loop; base battle BGM (fade 2/2, kept while same album level); BGM |
| `BGM_bgm030_1`, `BGM_bgm030_2`, `BGM_bgm030_4` | same `MatchUI.swift:363` | `DA_GameLevel_02.json` minAlcohol 0 / 14 / 27 | same; BGM |
| `BGM_bgm040_1`, `BGM_bgm040_2`, `BGM_bgm040_4` | same `MatchUI.swift:363` | `DA_GameLevel_03.json` minAlcohol 0 / 21 / 41 | same; BGM |
| `BGM_bgm050_1`, `BGM_bgm050_2`, `BGM_bgm050_4` | same `MatchUI.swift:363` | `DA_GameLevel_04.json` minAlcohol 0 / 27 / 54 | same; BGM |
| `BGM_bgm060_1`, `BGM_bgm060_2`, `BGM_bgm060_4` | same `MatchUI.swift:363` | `DA_GameLevel_05.json` minAlcohol 0 / 28 / 55 | same; BGM |
| `BGM_bgm070`, `BGM_bgm080`, `BGM_bgm090`, `BGM_bgm100`, `BGM_bgm140` | `MatchUI.swift:375` `searchMusic(bWin:true)` (called at 2015) | `DA_GameLevel_01…05.json` `SearchBGM`; `DGMatch.cpp` SearchMusic | loop; base search BGM (fade 1/1); BGM |
| `BGM_bgm160` | `MatchUI.swift:375` `searchMusic(bWin:false)` (called at 2067) | `DGMatch.cpp` SearchMusic after a loss | loop; base search BGM (fade 1/1); BGM |

### 2.2 BGM control calls (not cue files)

| Call | Site (`file:line`) | Original evidence |
|---|---|---|
| `stopBGM(fade: 3)` then `playSE("me001")` | `Flow.swift:492-493` | `DGMenus.cpp:196` StartGame(false): `StopBGM(3)` → `Play("CS_Title_Continue")` |
| `stopBGM(fade: 1)` | `Flow.swift:693` | `CS_EVENT_000_00` cmds 3,7-13 `StopBGM(1)` |
| `musicLevel(0, duration: 2)` | `Flow.swift:1189` | `CS_EVENT_000_01` cmds 46,51 `SetBGMVolume 0.0 / 2.0` |
| `musicLevel(1, duration: 1)` | `Flow.swift:1272` | `CS_EVENT_000_01` cmd 69 `SetBGMVolume 1.0 / 1.0` |
| `eventBGMEnd(fadeOut: 1)` | `Flow.swift:1379` | `CS_EVENT_000_01` cmd 98 `StopBGM(1)` then `StartMainGame` |
| `setGamePaused(true)` / `setGamePaused(false)` | `MatchUI.swift:691` / `879` | `DGMenus.cpp:522` `SetGamePaused(true)` at game-menu ready; `536/542` false on close/leave (U14 menu functions themselves unchanged) |
| `stopBGM(fade: 1)` | `MatchUI.swift:858` | `DGMenus.cpp:535` `UDGGameMenu::Leave` `UI->StopBGM(1)` before `Exit` |
| `stopBGM(fade: 1)` (0.1 s delayed) | `MatchUI.swift:1867`, `1893` | `DGMatch.cpp:441`, `444` result `StopBGM(1)` when Fam / player reaches limit |
| `musicLevel(0, 0.3)` / `musicLevel(1, 0.3)` | `MatchUI.swift:2004`, `2013` | `CS_EVENT_010_00` cmds 3,10 / `CS_Battle_Win` cmds 24,43 `SetBGMVolume 0/.3` + `me002`; SearchSetup result ended restores level 1 |
| `musicLevel(0, 0.3)` / `musicLevel(0.3, 0.3)` | `MatchUI.swift:2030`, `2034` | `CS_EVENT_020_00` cmds 0,18 `SetBGMVolume 0/.3`, 1/.5; `CS_Battle_GameOver` cmd 3 `SetBGMVolume 0.3/.3` (collapsed, see D3) |
| `musicLevel(0, 0.3)` / `musicLevel(1, 0.3)` | `MatchUI.swift:2058`, `2065` | `CS_Battle_Lose` cmds 1-2 `SetBGMVolume 0/.3` + `me004`; SearchSetup restores level 1 |
| `musicLevel(0, 0.3)` / `musicLevel(1, 0.3)` | `MatchUI.swift:2084`, `2089` | `CS_Battle_Draw` cmds 1-2 `SetBGMVolume 0/.3` + `me004`; `ScriptEnds` restores level 1 |
| `reloadVolumes()` | `SettingsUI.swift:368` | `UDGUI::ApplySettings / ApplyVolumes` on Decide / Confirm Yes |
| `dialogueVoice` / `stopVoice` | `Flow.swift:107`, `113`, `123` | `DGScript.cpp:316-327` `VoiceStop(false)` then `Speak(Vo)` → `/Game/Bacchus/Audio/Voice/<key>` at `Vol(Voice)` |

### 2.3 SE cues

| Bundle cue id | Runtime trigger site (`file:line`) | Original source | Mode / volume group |
|---|---|---|---|
| `SE_ArtNext` | `Flow.swift:695, 728, 743, 1275, 1297, 1356` | `CS_EVENT_000_00` cmds 7-13, 24-25; `CS_EVENT_000_01` cmds 63, 74, 81 `PlaySE ArtNext` | one-shot; SE |
| `SE_BottleChange` | `MatchUI.swift:919, 1067` | `DGMatch.cpp:206` `BP_DrinkBoard` tray drop | one-shot; SE |
| `SE_CancelSelected` | `Flow.swift:483`; `MatchUI.swift:844, 1377, 3191`; `SettingsUI.swift:300, 383, 424` | `DGMenus.cpp:476` difficulty `OnBack`; `DGMenus.cpp:541` `UDGGameMenu::OnBack`; `DGMatch.cpp:286` card film broken; `DGMenus.cpp:354` `UDGOptionList::OnBack`; `DGMenus.cpp:316` `UDGSettingMenu::OnBack` (shut) | one-shot; SE |
| `SE_ChallengeBonus` | `MatchUI.swift:946` | `DGMatchUI.cpp:351` `Set(Same>=3)` | one-shot; SE ("p.maxsame >= 3") |
| `SE_CheersReaction` | `MatchUI.swift:1850` | `DGMatch.cpp:438` | one-shot; SE |
| `SE_ClickButton` | `WBView.swift:1430` default (`pc.soundClick ?? "ClickButton"`) | `DGScreen.cpp:62/324` `UDGButton` press default `ClickButton`; WB JSON `ClickedSlateSound`/`PressedSlateSound` values | one-shot; SE |
| `SE_ClickLeftHand2` | `MatchFlowUI.swift:135` | `DGMatchUI.cpp:245` `ClickLeftHand2` | one-shot; SE |
| `SE_ClickRightHand2` | `MatchCards.swift:134`; `MatchFlowUI.swift:127` | `DGMatchUI.cpp:241, 273` `ClickRightHand2` | one-shot; SE |
| `SE_CloseBarDoor` | `Flow.swift:721` | `CS_EVENT_000_00` cmd 19 `PlaySE CloseBarDoor` | one-shot; SE |
| `SE_Cointoss_Decided` | `MatchFlowUI.swift:342` | `DGMatch.cpp:307` coin stops | one-shot; SE |
| `SE_DoorBell` | `Flow.swift:475` | `DGMenus.cpp:196` StartGame(true) | one-shot; SE |
| `SE_Drinking` | `Flow.swift:1188`; `MatchUI.swift:1766` | `CS_EVENT_000_01` cmds 46, 51; `DGMatch.cpp:428` | one-shot; SE |
| `SE_Error` | `MatchUI.swift:1038, 2757` | `DGMatch.cpp:216` reroll refused; `DGMatch.cpp:495` | one-shot; SE |
| `SE_ExpGauge_Loop` | `MatchUI.swift:2204` (`loop: true, named: "Exp"`) | `DGMatch.cpp:519` `PlaySE(ExpGauge_Loop, 1, "Exp", true)` | loop (named `"Exp"`, stopped at `MatchUI.swift:2203`/`2275` via `stopNamed("Exp", fade: 0)`); SE |
| `SE_ExpGauge_Stop` | `MatchUI.swift:2276` | `DGMatch.cpp:522` `Lp->Stop(); U->SE(ExpGauge_Stop)` | one-shot; SE |
| `SE_FocusButton` | `WBView.swift:1293` default (`b.soundFocus ?? "FocusButton"`) | `DGScreen.cpp:46/62/324` hover/focus default; `WB_ChoiseSimpleButton.json` `HoveredSlateSound`/`NavigatedSlateSound` | one-shot; SE |
| `SE_Framein` | `MatchUI.swift:2451` | `DGMatch.cpp:457` hand opens in `DrawCards` | one-shot; SE |
| `SE_GainCoins` | `MatchUI.swift:1095, 2586` | `DGMatch.cpp:225`, `478` | one-shot; SE |
| `SE_JudgeBottleSlotin` | `MatchUI.swift:1863, 1877` | `DGMatch.cpp:440`, `443` | one-shot; SE |
| `SE_JustLocked` | `Flow.swift:729, 744` | `CS_EVENT_000_00` cmds 24-25 `PlaySE JustLocked` | one-shot; SE |
| `SE_LevelCountUp` | `MatchUI.swift:2233` | `DGMatch.cpp:517` `Up(): LevelUp then LevelCountUp` | one-shot; SE |
| `SE_LevelUp` | `MatchUI.swift:2232` | `DGMatch.cpp:517` | one-shot; SE |
| `SE_LightOn` | `Flow.swift:1034` | `CS_EVENT_000_01` cmds 8-15 `PlaySE LightOn` | one-shot; SE |
| `SE_LoseCoins` | `MatchUI.swift:1051, 1413, 2750` | `DGMatch.cpp:222`, `287`, `495` | one-shot; SE |
| `SE_MoveSlider` | `SettingsUI.swift:332`; button override `SettingsUI.swift:113` (arrows SoundClick) | `DGMenus.cpp:249, 267` volume slider; `DGMenus.cpp:259` arrows `SoundClick = MoveSlider`; `WB_Setting_VolumeRow.json` `ValueChangedSound` | one-shot; SE |
| `SE_OpenInfoPanel` | `MatchCards.swift:494`; `MatchUI.swift:945, 2685, 2831, 2851` | `DGMatchUI.cpp:313` card panel open, `DGMatchUI.cpp:345` `UDGBonus::Ready`, `DGMatchUI.cpp:388` `UDGHelpPage::Ready`, `DGMatch.cpp:492`, `DGMenus.cpp:214` `UDGTutorial::Ready` | one-shot; SE |
| `SE_OpenMenu` | `MatchUI.swift:678` | `DGMenus.cpp:505` `UDGGameMenu::Ready` | one-shot; SE |
| `SE_Opendialog` | `Flow.swift:437, 615`; `MatchUI.swift:827`; `SettingsUI.swift:412` | `DGMenus.cpp:460` difficulty ready; `DGMenus.cpp:208` `UDGConfirm::Ready`; `WB_Setting.json`/`WB_Credits.json` `OpenSound` | one-shot; SE |
| `SE_Playerlimit` | `MatchUI.swift:1887, 2032` | `DGMatch.cpp:443`; `CS_EVENT_020_00` cmd 2 `PlaySE Playerlimit` | one-shot; SE |
| `SE_PutGlass` | `Flow.swift:1217`; `MatchUI.swift:1111, 1156, 1157, 1158` | `CS_EVENT_000_01` cmd 56; `DGMatch.cpp:228`; `DGMatch.cpp:251` shuffle thresholds (Swift uses .7/.7625/.8667, see D9) | one-shot; SE |
| `SE_RackDown` | `MatchUI.swift:918, 1066` | `DGMatch.cpp:206` tray drop / reroll | one-shot; SE |
| `SE_RoundCountUp` | `MatchUI.swift:567` | `DGMatchUI.cpp:371` `UDGRound::Tick1` (`MainGame_Board_Count_Up` alias → `RoundCountUp`) | one-shot; SE |
| `SE_RoundStart` | `MatchUI.swift:547` | `DGMatchUI.cpp:368` `UDGRound::Slide(true)` | one-shot; SE |
| `SE_SelectGlass` | `Flow.swift:1117`; `MatchCards.swift:340`; `MatchUI.swift:1705, 3188` | `CS_EVENT_000_01` PickGlass cmd 28; `DGMatch.cpp:414`, `369` PickGlass result | one-shot; SE |
| `SE_SitDown` | `Flow.swift:1035` | `CS_EVENT_000_01` cmds 8-15 `PlaySE SitDown` | one-shot; SE |
| `SE_SpecialBottleApper` | `MatchUI.swift:920, 1068` (conditional `special`) | `DGMatch.cpp:206` | one-shot; SE |
| `SE_StatUp` | `MatchUI.swift:2223` | `DGMatch.cpp:514` | one-shot; SE |
| `SE_SwitchPhase` | `MatchUI.swift:435, 2014, 2066` | `DGMatch.cpp:125-127` match head; SearchSetup | one-shot; SE |
| `SE_SwitchTab` | `SettingsUI.swift:144` (`SectionButton.soundClick`) | `DGMenus.cpp:324` SwitchTab; `WB_Setting_TabButton.json` `PressedSlateSound` | one-shot; SE |
| `SE_TakeTrickCard` | `MatchUI.swift:2508` | `DGMatch.cpp:469` | one-shot; SE |
| `SE_TrickCardError` | `MatchCards.swift:326, 336, 507` | `DGMatchUI.cpp:316, 334` unlucky/locked card select | one-shot; SE |
| `SE_TrickCardServe` | `MatchUI.swift:2477` | `DGMatch.cpp:461` | one-shot; SE |
| `SE_TrickCard_Lost` | `MatchCards.swift:363` | `DGMatchUI.cpp:328` `TrickCard_Lost`; `WB_MainGame_BeforeStart_V2.json` `DiscardBurnSound` | one-shot; SE |
| `SE_Trick_Breakthrough_Shatter` | `MatchUI.swift:1461` | `DGMatch.cpp:298` (`Trick_Hammer` only a log marker) | one-shot; SE |
| `SE_Trick_Check_Ignite` | `MatchUI.swift:1390` via `openGlassFx` (calls 1427, 1434) | `DGMatch.cpp:292` | one-shot; SE |
| `SE_Trick_DemonBlessing_Effect` | `MatchUI.swift:1390` via `openGlassFx` (call 1449) | `DGMatch.cpp:296` | one-shot; SE |
| `SE_Trick_HeavenHell_Water`, `SE_Trick_HeavenHell_Spirytus` | `MatchUI.swift:1390` via `openGlassFx` (call 1482, conditional `front`) | `DGMatch.cpp:309` | one-shot; SE |
| `SE_Trick_MadnessBell_Fail` | `MatchUI.swift:1455` | `DGMatch.cpp:297` | one-shot; SE |

### 2.4 ME cues (jingles played through `PlaySE`)

| Bundle cue id | Runtime trigger site | Original source | Mode / volume group |
|---|---|---|---|
| `ME_me001` | `Flow.swift:493` | `CS_Title_Continue` / `DGMenus.cpp:196` StartGame(false) → `Play()`; `DGMatchSound` | one-shot; SE |
| `ME_me002` | `MatchUI.swift:2005` | `CS_EVENT_010_00` cmds 3,10 / `CS_Battle_Win` cmds 24,43 `PlaySE me002` | one-shot; SE |
| `ME_me004` | `MatchUI.swift:2031, 2059, 2085` | `CS_EVENT_020_00` cmd 2; `CS_Battle_Lose` cmd 2; `CS_Battle_Draw` cmd 2 | one-shot; SE |
| `ME_me008` | `MatchUI.swift:467` | `CS_Battle_Start` cmd 4 `PlaySE me008` (skipped on the Forced/debug-result path like the script) | one-shot; SE |

### 2.5 Voice cues

All voice keys come from `Resources/data/Scripts.json` (`CS_EVENT_000_00` / `CS_EVENT_000_01` `Dialogue` commands) and resolve to `/Game/Bacchus/Audio/Voice/<key>` at `Vol(Voice)` (`DGScript.cpp:318`). `DialogueNoVoice` clears the key and plays nothing; `DialogueRunner` receives one voice key per line and calls `dialogueVoice(key)` when the line appears (`Flow.swift:53, 97, 105-108`) and `stopVoice()` at `finish`/`cancel` (`Flow.swift:113, 123`).

| Bundle cue id | Trigger site (`file:line`) | Original source |
|---|---|---|
| `Voice_EVE_000_000`, `Voice_EVE_000_010` | `Flow.swift:700` (`DialogueRunner` voices) | `CS_EVENT_000_00` `Dialogue EVE_000_000`, `EVE_000_010` |
| `Voice_EVE_000_020` | `Flow.swift:871` (`playVoice`, walk opening) and `Flow.swift:920` (`DialogueRunner`) | `CS_EVENT_000_00` cmd 37 `Dialogue EVE_000_020` |
| `Voice_EVE_000_030`, `Voice_EVE_000_040` | `Flow.swift:1052` | `CS_EVENT_000_01` `Dialogue EVE_000_030`, `EVE_000_040` |
| `Voice_EVE_000_050` | `Flow.swift:1157` | `CS_EVENT_000_01` `Dialogue EVE_000_050` |
| `Voice_EVE_000_060`, `Voice_EVE_000_070`, `Voice_EVE_000_080`, `Voice_EVE_000_090`, `Voice_EVE_000_100` | `Flow.swift:1267` (`keys.map { [$0] }`) | `CS_EVENT_000_01` cmds 65-71 `Dialogue EVE_000_060…100` |
| `Voice_EVE_000_110` | `Flow.swift:1300` | `CS_EVENT_000_01` `Dialogue EVE_000_110` |
| `Voice_EVE_000_130`, `Voice_EVE_000_140`, `Voice_EVE_000_150` (refuse) / `Voice_EVE_000_120`, `Voice_EVE_000_140`, `Voice_EVE_000_150` (accept) | `Flow.swift:1370` | `CS_EVENT_000_01` cmds 85-90 `Dialogue EVE_000_120/130`, `EVE_000_140`, `EVE_000_150` |

## 3. Files changed

| File | Change | Lines |
|---|---|---|
| `Sources/AudioEngine.swift` | **New** audio engine (AVFoundation) | 1-592 (key APIs: `findAssetURL` 141, `logMissing` 157, `applyVolume` 194, `fadeTick` 232, `shouldPause` 286, `setGamePaused` 293, `onInterruption` 309, `updateSuspension` 326, `tune` 355, `playBGM` 397, `baseBGM` 406, `eventBGM` 415, `eventBGMEnd` 424, `stopBGM` 434, `musicLevel` 442, `scriptEnds` 453, `scriptPlayBGM` 460, `playSE` 488, `playVoice` 515, `dialogueVoice` 536, `stopVoice` 543, `stopNamed` 553) |
| `Sources/Flow.swift` | `DialogueRunner` voice support (`voices`, `startVoice`, `stopVoice`, calls in `next`/`jump`/`finish`/`cancel`) + voice arrays at call sites + BGM/SE wiring | 19-126 (voice runner); 374, 437, 475, 483, 492, 493, 615, 693-696, 700, 721, 728, 729, 743, 744, 871, 920, 1034, 1035, 1052, 1117, 1157, 1188, 1189, 1217, 1267, 1271, 1272, 1275, 1297, 1300, 1356, 1370, 1379 |
| `Sources/MatchUI.swift` | 74 `AudioEngine.shared.*` call sites incl. game-over fix | 363, 375, 435, 467, 547, 567, 678, 691, 827, 844, 858, 879, 918, 919, 920, 945, 946, 1038, 1051, 1066, 1067, 1068, 1095, 1111, 1156, 1157, 1158, 1377, 1390, 1413, 1455, 1461, 1705, 1766, 1850, 1863, 1867, 1877, 1887, 1893, 2004, 2005, 2013, 2014, 2030-2034, 2058, 2059, 2065, 2066, 2084, 2085, 2089, 2203, 2204, 2223, 2232, 2233, 2275, 2276, 2451, 2477, 2508, 2586, 2685, 2750, 2757, 2831, 2851, 3188, 3191 |
| `Sources/MatchCards.swift` | 7 SE calls | 134, 326, 336, 340, 363, 494, 507 |
| `Sources/MatchFlowUI.swift` | 3 SE calls | 127, 135, 342 |
| `Sources/SettingsUI.swift` | 6 SE/volume calls + button sound overrides | 107 (`FocusButton`), 113 (`MoveSlider`), 144 (`SwitchTab`), 300, 332, 368, 383, 412, 424 |
| `Sources/WBView.swift` | `soundClick` / `soundFocus` override fields + click/focus SE playback | 24-26, 1293, 1430 |
| `scripts/extract_audio.py` | **New** manifest generator + real-asset extraction pipeline | 1-635 (`collect_manifest` 203, `cue_table` 384, `lookup_source` 427, `decode_to_wav` 473, `unpack_pak` 502, `extract_iostore` 515, `print_list` 531, `main` 544) |
| `docs/AUDIO_ASSET_MANIFEST.md` | **New** full 839-cue asset manifest + extraction instructions | 1-905 |
| `G01_AUDIO_FIDELITY.md` | **New** this report | — |

Untouched: `Sources/BarView.swift`, `BarRenderer.swift`, `BarData.swift`, `Rules.swift`, `GameData.swift`, `Settings.swift`, `WB.swift`, `Walk.swift`, `MatchWorld.swift`, `MovieView.swift`, `Widgets.swift`, `Core.swift`, `DGControl.swift`, `main.swift`, `Resources/*`, and all debug-hook (`DG_*`) behavior code (58 distinct `DG_*` env keys still present in `Flow/MatchUI/MatchCards/MatchFlowUI`; only audio lines were added around them).

## 4. Evidence references

- Recovered UE C++ (shipped original): `reference/reflux-player/Player/Source/DrunkenGoddess/`
  - `DGScript.cpp:115` (voice create/fade-in `Vol(Voice)`), `275-343` (`Sound`, `PlaySE` lookup order and `bIsUISound = true`, `VoiceStop`, `Speak`, `Say`), `730-733` (`PlayBGM`/`StopBGM`/`SetBGMVolume` commands), `786/981` (`PutGlass` in dialogue/card scripts), `860-915` (`Dialogue`/`VoiceSyncDialogue` text key → voice, `DialogueNoVoice`, `PlayFamAnimNoVoice`).
  - `DGMatch.cpp:65-79` (`MusicLevelNo`/`SearchMusic`/`Music`), `125-127` (match head `SwitchPhase`), `200-206` (`Bottles`: `Music`, tray SEs), `216-228` (reroll/error/lose/gain/put glass), `251` (shuffle SE), `286-298` (card film cancel, lose coins, trick SEs), `307-309` (coin decided / HeavenHell), `369/414` (PickGlass), `428-478` (drinking, cheers, judge, draw cards), `492-522` (suggest/help, stat/level up, exp gauge loop/stop).
  - `DGMatchUI.cpp:241-388` (hand clicks, card panel/info, trick card errors, bonus/help page).
  - `DGMenus.cpp:155, 196, 208, 214, 249-267, 316-324, 354, 460, 476, 505-542` (title BGM, start/continue, confirm, tutorial, slider, settings shut/back/tab, difficulty, game menu).
  - `DGScreen.cpp:46, 62, 225, 324` (`UDGButton` click/focus default sounds).
  - `DGAssets.cpp:116-124` (Bink Audio decode/playback path).
- Shipped data: `Resources/data/Scripts.json` (`CS_EVENT_000_00`, `CS_EVENT_000_01`, `CS_EVENT_020_00`, `CS_Battle_Start/GameOver/Win/Lose/Draw`, `CS_EVENT_010_00`, `CS_Title_*`); `Resources/data/Game/Gameplay/MainGame/Level/DA_GameLevel_01..05.json` (`SearchBGM`, `BattleBGMByAlcohol`); other `Resources/data/**/*.json` sound/BGM/voice fields; `Resources/wb/*.json` (`*SlateSound`, `OpenSound`, `ReturnSound`, `DiscardBurnSound`, `ValueChangedSound`, `LockedSound`, `OpenEntrySound`).
- Port settings: `Sources/Settings.swift` (`DGSet`: `volMaster`, `volBGM`, `volSE`, `volVoice`, ranges/clamp); `Sources/AudioEngine.swift:180-205` live volume application.

## 5. Static checks (Windows, executed)

1. **Swift AST parse** (tree-sitter-swift via Python `tree-sitter` + `tree-sitter-swift`, walking every node for `ERROR`, `is_missing`, `has_error`):
   - Command: inline Python over `Sources/*.swift` (23 files).
   - Result: **23 files parsed, 0 ERROR nodes, 0 missing nodes, `has_error=False` for all** (includes `Flow.swift` 66,907 B, `MatchUI.swift` 148,751 B, `AudioEngine.swift` 22,395 B, `SettingsUI.swift` 28,485 B, `WBView.swift` 81,290 B).
   - Note: this is a syntax parse only, **not** a type-check/compile; `xcrun swiftc -parse Sources/*.swift` is PENDING MAC.
2. **JSON validation of manifest sources**: 365 `Resources/data/**/*.json` + `Resources/wb/*.json` files loaded successfully, **0 bad**.
3. **Manifest generation**: `python scripts/extract_audio.py --list --json` → 839 cues: **BGM 31, ME 6, SE 149, Voice 653**.
4. **Wired-cue presence check** (all literal `playSE`/`playBGM`/`scriptPlayBGM`/`baseBGM`/`playVoice` strings + dynamic openGlassFx SEs + DialogueRunner voice keys checked against manifest): **wired SE strings 50 (46 SE + 4 ME), wired BGM strings 4 (+ 20 dynamic band/search/loss BGM ids), voice keys 16; `MISSING: []`**. Defaults `SE_ClickButton`, `SE_FocusButton`, `SE_SwitchTab`, `SE_Trick_MadnessBell_Fail`, `SE_Trick_Breakthrough_Shatter`, `SE_RoundCountUp`, `ME_me008` all present in manifest.
5. **No-source behavior**: `python scripts/extract_audio.py` prints `The original game binaries are NOT in this workspace: PENDING ASSET (main must supply/extract).` and exits **2**.
6. **Extraction pipeline smoke test** (dummy silent WAVs in a temp directory, deleted afterwards; no workspace files created): `--source <tmp> --dry-run` and real extraction recognized 5 cues (`SE/ClickButton`, `BGM/bgm010`, `ME/me001`, `SE/Footstep/Footstep_Bar_L`, `Voice/EVE_000_000`), reported `Manifest cues: 839  found: 5  PENDING ASSET: 834`, exit 0, and wrote the 5 `Category_cue.wav` outputs; temp dir removed. This tests only the file pipeline, not real audio decoding (`.binka`/`.pak` paths remain unexercised without original binaries).
7. **Engine call audit**: 124 `AudioEngine.shared.*` sites outside the engine (`Flow` 32, `MatchUI` 74, `MatchCards` 7, `MatchFlowUI` 3, `SettingsUI` 6, `WBView` 2); no `AudioEngine.shared.*` call in `Bar*`, `Rules`, `GameData`, `Settings`, `WB`, `Walk`, `MatchWorld`, `MovieView`, `Widgets`, `Core`, `DGControl`, `main`. `dialogueVoice/playVoice/stopVoice` referenced only in `Flow.swift` + engine.
8. **Workspace integrity**: `Resources/` contains only `data`, `text`, `wb`; **no `Resources/audio/` directory exists** and no binary audio files were created or fabricated. Debug hooks untouched.
9. **Not run (impossible here)**: `xcrun swiftc -parse`, `sh build.sh`, simulator launch, device build, real playback.

## 6. PENDING ASSET

**Status: PENDING ASSET (main must supply/extract).** The original game audio binaries are not in this workspace.

- **Exact inputs needed (any one)**:
  - Exported original audio tree (from the shipped game/UE cook) containing `Audio/SE/**.binka` or `.wav` (footsteps under `SE/Footstep/`), `Audio/BGM/**.binka|.wav`, `Audio/ME/**.binka|.wav`, `Audio/Voice/**.binka|.wav`; or
  - original `.pak` (`--pak`) containing `/Game/Bacchus/Audio/...`; or
  - IoStore `.utoc` + `.ucas` pair (`--utoc ... --ucas ... --ue-version ...`).
- **External tools** (not bundled): `repak` (`.pak` unpack), `retoc` (IoStore → legacy files), `vgmstream-cli` or `bink2wav`/`bink2wav64` (`.binka` decode), optional `ffmpeg` (transcode to 16-bit PCM WAV). `extract_audio.py` requires Python 3.10+.
- **Exact outputs**: `Resources/audio/<Category>_<cue>.wav` (16-bit PCM WAV preferred) for all **839** manifest cues: 31 BGM, 6 ME, 149 SE, 653 Voice. Full per-cue mapping (output filename → `/Game/Bacchus/Audio/...` path → kind → evidence) is in `docs/AUDIO_ASSET_MANIFEST.md`.
- **Wired subset currently silent until supplied (93 cues)**:
  - BGM (24): `BGM_bgm010`, `BGM_bgm020_1`, `BGM_bgm020_2`, `BGM_bgm020_4`, `BGM_bgm030_1`, `BGM_bgm030_2`, `BGM_bgm030_4`, `BGM_bgm040_1`, `BGM_bgm040_2`, `BGM_bgm040_4`, `BGM_bgm050_1`, `BGM_bgm050_2`, `BGM_bgm050_4`, `BGM_bgm060_1`, `BGM_bgm060_2`, `BGM_bgm060_4`, `BGM_bgm070`, `BGM_bgm080`, `BGM_bgm090`, `BGM_bgm100`, `BGM_bgm140`, `BGM_bgm150_2`, `BGM_bgm160`, `BGM_bgm200`.
  - SE (49): `SE_ArtNext`, `SE_BottleChange`, `SE_CancelSelected`, `SE_ChallengeBonus`, `SE_CheersReaction`, `SE_ClickButton`, `SE_ClickLeftHand2`, `SE_ClickRightHand2`, `SE_CloseBarDoor`, `SE_Cointoss_Decided`, `SE_DoorBell`, `SE_Drinking`, `SE_Error`, `SE_ExpGauge_Loop`, `SE_ExpGauge_Stop`, `SE_FocusButton`, `SE_Framein`, `SE_GainCoins`, `SE_JudgeBottleSlotin`, `SE_JustLocked`, `SE_LevelCountUp`, `SE_LevelUp`, `SE_LightOn`, `SE_LoseCoins`, `SE_MoveSlider`, `SE_OpenInfoPanel`, `SE_OpenMenu`, `SE_Opendialog`, `SE_Playerlimit`, `SE_PutGlass`, `SE_RackDown`, `SE_RoundCountUp`, `SE_RoundStart`, `SE_SelectGlass`, `SE_SitDown`, `SE_SpecialBottleApper`, `SE_StatUp`, `SE_SwitchPhase`, `SE_SwitchTab`, `SE_TakeTrickCard`, `SE_TrickCardError`, `SE_TrickCardServe`, `SE_TrickCard_Lost`, `SE_Trick_Breakthrough_Shatter`, `SE_Trick_Check_Ignite`, `SE_Trick_DemonBlessing_Effect`, `SE_Trick_HeavenHell_Spirytus`, `SE_Trick_HeavenHell_Water`, `SE_Trick_MadnessBell_Fail`.
  - ME (4): `ME_me001`, `ME_me002`, `ME_me004`, `ME_me008`.
  - Voice (16): `Voice_EVE_000_000`, `Voice_EVE_000_010`, `Voice_EVE_000_020`, `Voice_EVE_000_030`, `Voice_EVE_000_040`, `Voice_EVE_000_050`, `Voice_EVE_000_060`, `Voice_EVE_000_070`, `Voice_EVE_000_080`, `Voice_EVE_000_090`, `Voice_EVE_000_100`, `Voice_EVE_000_110`, `Voice_EVE_000_120`, `Voice_EVE_000_130`, `Voice_EVE_000_140`, `Voice_EVE_000_150`.
- Without these files every wired cue stays silent and logs `Audio: missing asset <cue id>` once per cue (e.g. `Audio: missing asset BGM_bgm010`); no tones or substitute cues are ever synthesized.
- **Extraction commands** (once input is provided):
  ```sh
  python3 scripts/extract_audio.py --list
  python3 scripts/extract_audio.py --source /path/to/exported/Bacchus/Audio --out Resources/audio
  python3 scripts/extract_audio.py --pak /path/to/DrunkenGoddess.pak --out Resources/audio
  python3 scripts/extract_audio.py --utoc pakchunk0-Windows.utoc --ucas pakchunk0-Windows.ucas --ue-version UE5_3 --out Resources/audio
  ```

## 7. PENDING MAC verification checklist

- [ ] `cd <workspace> && xcrun swiftc -parse Sources/*.swift` — must be clean (all 23 files; Windows has no `xcrun`).
- [ ] `sh build.sh simulator` (compile-only or full) — verify `AVAudioSession`/`AVAudioPlayer`/`UIKit` symbols compile under iOS 16 target.
- [ ] With extracted assets: run simulator/device, confirm title `bgm010`, event comic BGM (`bgm010 → bgm070 → bgm150_2 → stop`), match battle band escalation and search BGM (`bgm070/080/090/100/140`, loss `bgm160`, game over `bgm200`).
- [ ] Confirm Settings Master/BGM/SE/Voice sliders change live playback (after Decide/Yes) and a zero factor silences its category only; persistence across relaunch.
- [ ] Confirm U14 game-menu pause freezes BGM/voice while UI SE keeps playing, and resume restores position (`MatchUI.swift:691/879`).
- [ ] Confirm app background/foreground and audio interruption pause/resume BGM/voice; fades continue from the shifted point.
- [ ] Confirm SE one-shots (`Opendialog`, `CancelSelected`, `SelectGlass`, `Drinking`, `ClickButton`, `FocusButton`, `MoveSlider`, `SwitchTab`, `ExpGauge_Loop/Stop`), and voice lines (`EVE_000_000…150`) play at expected volume groups.
- [ ] Confirm missing-asset behavior: remove one file from `Resources/audio`, see a single `Audio: missing asset <cue>` log line per cue, no sound.
- [ ] Confirm no `Resources/audio` fake/placeholder files exist; bundle contains only extracted original audio.
- [ ] Device build / IPA validation per port acceptance (not performed here).

## 8. Disclosures / known deviations

- **D1 (PENDING ASSET):** No original audio binaries are present; the engine is implemented and wired but all cues are currently silent until assets are extracted. Buffers were not validated against real game audio on this host.
- **D2 (PENDING MAC):** Only tree-sitter-swift AST parsing and static/script checks ran on Windows. No `xcrun swiftc -parse`, Xcode compile, simulator run, screenshot, or device build was performed or claimed.
- **D3 (game-over collapse):** In `MatchUI.swift:2030-2034` the game-over branch collapses `CS_EVENT_020_00` cmds 0-2/17-18 and `CS_Battle_GameOver` cmd 3 (`musicLevel(1, .5)` then `musicLevel(0.3, .3)`) into one sequence ending at `musicLevel(0.3, .3)` after `bgm200` starts; the `musicLevel(1, 0.5)` call was removed because it was immediately overwritten (same synchronous tick) and the ending card path is a native stand-in. `musicLevel` sets gain immediately; its `duration` parameter is stored but not animated (disclosed engine simplification vs `SetBGMVolume` fades).
- **D4 (result/ending stand-ins):** Full `CS_EVENT_020_00`/`CS_Battle_GameOver` ending card sequence (`ShowEnding T_ENDING_000` voice, ending-CG flow), `CS_Battle_Lose` mid-flow (`PlayBGM bgm150_2`, dialogue `EVE_021..023`, `Blackout`, `StartSearchMode`), `CS_Battle_Draw` full dialogue (`BATTLE_DRAW_*`), and `CS_Battle_Win` dialogue (`bgm130`) are collapsed or bypassed by the existing native end-of-match/Search stand-ins; only the result level changes + `me002/me004/me008/Playerlimit` SEs from those scripts are wired.
- **D5 (Search stand-in):** The Search 3D scene is a stand-in, so `SearchMusic` is called directly at `MatchUI.swift:2015/2067`; Search-scene SEs are not triggered.
- **D6 (voice timing):** `DialogueRunner` auto-advances from typing-completion timers (`cps`/`autoDelay`), not from voice-end (`DGScript.cpp:333` `Now >= VoiceEnd`); a voice line may be cut off when the text auto-advances (next voice replaces it). The manual walk-opening `playVoice("EVE_000_020")` at `Flow.swift:871` plays to natural end; stopping/skipping the text does not explicitly stop that voice (it is replaced by the next `playVoice`/`dialogueVoice`). `DialogueNoVoice`/NoVoice keys are represented by passing no voice key for a line; no `noVoice` flag is passed in port call sites.
- **D7 (missing-asset cue id):** For a missing generic `playSE("me00X")`, lookup logs the canonical first-choice name `SE_me00X` even though the asset would resolve as `ME_me00X`; `playVoice`/`playBGM` log `Voice_<key>`/`BGM_<name>`.
- **D8 (cut-in SEs):** `CS_Battle_FamRule_CutIn` FemmeTrick SEs are not wired (existing native cut-in flow has no audio hooks added in G01).
- **D9 (pre-existing shuffle threshold):** The Swift shuffle puts `PutGlass` at progress `0.7 / 0.7625 / 0.8667` (`MatchUI.swift:1156-1158`); original `DGMatch.cpp:251` uses `0.7 / 0.7625 / 1.1667`. This is a pre-existing accepted timing difference, not changed by G01.
- **D10 (Trick_Hammer / SE_Exit):** `Trick_Hammer` is only a log marker in the port (original `DGMatch.cpp:298` comment); no cue exists for it. `SE_Exit` does not exist in the original script/data: `UDGGameMenu::Leave` (`DGMenus.cpp:535`) calls `StopBGM(1)` then plays the `Exit` animation, so `MatchUI.swift:858` wires only `stopBGM(fade: 1)`.
- **D11 (WB slate sounds):** `WBView` plays `soundClick ?? ClickButton` on press and `soundFocus ?? FocusButton` on focus; `SettingsUI` wires explicit overrides (`FocusButton`, `MoveSlider`, `SwitchTab`). The manifest includes WB JSON `*SlateSound`/`OpenSound`/etc. values, but WBView does not generically parse per-component slate overrides from `Resources/wb/*.json`; defaults and the explicit SettingsUI overrides are wired.
- **D12 (engine surface not runtime-tested):** `AVAudioSession` category/active setup, interruption handling, `AVAudioPlayer` delegate completion for fade/stop, and per-cue file decoding have not been executed here; only syntax/static wiring and the Python manifest/extraction pipeline were exercised.
- **D13 (manifest breadth):** 839 cues are listed for completeness (all original data-derived SE/ME/BGM/Voice names); 93 are currently wired by the port, the rest are available to `AudioEngine` lookups if a future script path requests them, or remain unused until assets are supplied.
