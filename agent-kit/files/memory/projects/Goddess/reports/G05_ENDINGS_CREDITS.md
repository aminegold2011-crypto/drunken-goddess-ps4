# G05 — Endings, credits, staff roll + unlock persistence

- **Unit:** G05 (overall-fidelity package)
- **Host:** Windows RDP (`C:\agent-kit`), no Xcode / `xcrun` / iOS simulator.
- **Status:** implementation + data/C++ audit complete; **static checks pass**; **`xcrun swiftc -parse`, simulator build, screenshots and device build are PENDING MAC** (checklist in §8). No task-progress files were touched.
- **New source files:** `Sources/EndingScene.swift` (464 lines), `Sources/CreditsScene.swift` (510 lines).
- **Modified sources:** `Sources/Flow.swift`, `Sources/MatchUI.swift`, `Sources/WBView.swift`, `Sources/Progression.swift`, `Sources/Rules.swift` (exact hunks in §3).
- **Helper checks:** `_g05_verify2.py` (catalog vs. `Scripts.json` + `EndingCall.json`, existing) and `_g05_static_check.py` (new static scanner/JSON/data checker).

---

## 1. What was built

| Deliverable | Implementation |
|---|---|
| Ending catalog + trigger matrix | `EndingCatalog.all` — 11 `EndingSpec` entries (`Sources/EndingScene.swift:22-98`), every `AchieveEnding`/`ShowEnding` row extracted from `Resources/data/Scripts.json` and verified verbatim against it (`_g05_verify2.py`: `catalog matches Scripts.json + EndingCall.json: True`, `ShowEnding commands outside catalog: []`). |
| Real ending scene | `EndingOverlay` + `EndingDirector` (`Sources/EndingScene.swift:145-464`): real `WB_Ending.json` tree (`RootCanvas`, `BK`, `PictureSizeBox`/`PictureImage`, full-layout branch, voice/name bands, `WB_Common_Frame` heading), ShowEnding layout/zoom/text/fade/Next rules, voice-key SE call + `stopVoice()`, HideEnding fade/keep-back with the exact C++ node list. |
| Game-over wiring (ending 1) | `Sources/MatchUI.swift:2120-2158`: on lives ≤ 0, `EndingDirector.shared.achieveEnding(1)` → `presentGameOverEnding(onDone: showGrowth)` (ShowEnding → Next → 2.5 s hold → WaitNext → HideEnding .3/.2 → Growth("", false, true)). Falls back to `showGrowth()` if the overlay cannot be shown. |
| G04 hooks | `EndingDirector.shared.achieveEnding(_:)`, `showEnding(spec:/id:/imageAsset:)`, `hideEnding(fadeSeconds:keepBackSeconds:completion:)`, `playStaffRoll(asset:fadeSeconds:wait:autoMode:completion:)`, `cancelCurrent()`, `reset()` (`Sources/EndingScene.swift:314-464`). `EndingCatalog.spec(id:)` / `EndingCatalog.spec(imageAsset:)` resolve by ID or `ShowEnding` `Image` asset. |
| Real credits scene + staff roll | `StaffRollData` + `StaffRollClipView` + `CreditsController` (`Sources/CreditsScene.swift:31-510`) on the real `WB_Credits.json` tree, driven by the real `DA_StaffRoll*.json` / `DT_StaffRoll*.json` records: `UDGCredits` title credits (Wait 1.5 s → 60 px/s, Up/Down ±200 + Wait 2, slider `Pos=(1-V)*M`, Back) and `UDGStaffRoll` (age lerp `H → H·0.5−C+40` over `Dur−Hold`, done at `Age > Dur`, auto 6 s, SkipButton/Back silent once done, SoftHide fade + Wait). |
| Credits entry | `Sources/Flow.swift:483-489`: Title `Button_Credits` opens `CreditsController.shared.presentCredits(on: self.stage)` (WB_Credits, default `RollData = /Game/Bacchus/EventScript/StaffRoll/DA_StaffRoll` from the WB defaults); `SYS_05BTN_TTL_061` toast only when the data/layout is missing. `clearStage()` resets both directors (`Sources/Flow.swift:288-291`). |
| Vertical slider widget support | `Sources/WBView.swift:829-857` (draw) and `:1430-1433` (`sliderFraction`): `Orientation == 1` slider for WB_Credits `ScrollBar` (value 1 at top, `V = 1 − Pos/M`). |
| Unlock + viewed persistence | Unlocks use the existing shipped-semantics `progressionAchieveEnding` (`dg.progress.v12`, `G.endings`, `G.endings_run`, challenge unlock for ID ≥ 10) — see §6. Viewed flags: port-side `dg.endings.viewed.v12` via `EndingGalleryStore` (`Sources/EndingScene.swift:107-136`), cleared by `progress_load` reset / `progress_clear` (`Sources/Rules.swift:512`, `:526`). |

`WB_Ending_Kari.json` exists in resources but has **no reference in the C++ code, `Scripts.json`, or any other shipped data** (see §10); it is unused and deliberately not wired.

---

## 2. Trigger matrix (from `Resources/data/Scripts.json`, C++ reference in `reference/reflux-player/`)

### 2.1 Script semantics used below

- `["unless", cond, target]`: **if `cond` is true → continue to the next row; if `cond` is false → jump to `target`** (`DGScript.cpp:184`: `I = Cond(...) ? I + 1 : target`).
- `ResultIndex` in `WaitChoice*` is 1-based (e.g. `CS_EVENT_120_00:46-48` choice 1 = `CONTINUE` → `goto 157` → `StartMainGame`).
- Condition definitions (`DGScript.cpp`, `DGSearch.cpp`, `DGRules.cpp`):
  - `EndingAchieved(N)` = `G.endings >> N & 1` (`DGScript.cpp:247`); `EndingReachedThisRun(N)` = `G.endings_run >> N & 1` (`:248`).
  - `OneNightEnding` = `G.one_nights + 1 >= 3` (`DGScript.cpp:262`, checked before `RecordOneNight`).
  - `TrickOveruse` = `G.cooloff_uses >= 3` (`DGScript.cpp:256`).
  - `AdvanceConditionMetOnWin` = `final_win_next()` (`DGScript.cpp:259`; `DGRules.cpp:67-71`: challenge → `G.level_wins + 1 >= 99`; normal → `G.level == 4 && G.level_wins + 1 >= 3`).
  - `GameLevel` = `G.level` (`DGScript.cpp:241`); `ChallengeMode` = `G.challenge` (`:239`); `DemoBuild` = 0 (`:240`); `HasKey` (`:249`).
  - `HasEscapeSpecialSoul` = at least 3 owned `UNIQUE_ICE` special souls (`DGSearch.cpp:398`); `SoulEnduresRecall` = has `KEY_GODDESS_FRAGMENT` (`DGSearch.cpp:399`).
  - `TripDeath` = `!bAuto && !G.search_win && G.last_p_alc - G.p_max >= 10 && frand() < (G.endings >> 5 & 1 ? .05f : .5f)` (`DGSearch.cpp:404`).
- `AchieveEnding(N)` (`DGScript.cpp:769`): `G.endings |= 1<<N`, `G.endings_run |= 1<<N`, `dgProgress.endings.AddUnique(N)`, `if (N >= 10) challengeUnlocked = true`, Sync, Save.
- Every ending script (except 1) sequences: `AchieveEnding` → `ShowEnding` → `FadeIn [0.5]` (waited) → `SetBGMVolume [0.3,0.3]` (absent for 3 and 10) → `Wait [2.0]` → `WaitNext []` → `HideEnding` → `RetryFrom*` → `ShowGrowthScreen*`.
- Ending 2/3/4/5/6/7/8 use `HideEnding {FadeSeconds: 0.3, KeepBackSeconds: 0.7}` + `RetryFromSearchOnRetry` + `ShowGrowthScreen`; ending 10 adds a `FadeOut [0.3]` before `HideEnding` and ends with `ShowGrowthScreenLeftOnly`; ending 11 has `HideEnding {0.3, 1.0}`, an epilogue comic (`StartComicNoSkip`, `EPILOGUE_010_000/010`), then `ShowGrowthScreenLeftOnly`; ending 1 uses `{0.3, 0.2}` and `Growth("", false, true)` (`DGMatch.cpp:150`).

### 2.2 Matrix

All `Text` columns (`Heading`/`Name`/`Voice`) come from `Resources/text/EndingCall.json` (table `DA_LocalizeTextData_EndingCall`); English values shown are the `en` column read by `_g05_verify2.py`.

| ID | Image / `ShowEnding` args (`Scripts.json` row) | Heading · Name · Voice line (EN) | Continuation after `ShowEnding` | Staff roll | Trigger path (evidence) | Port status |
|---|---|---|---|---|---|---|
| **1** | `T_ENDING_000` — `CS_Battle_GameOver:1`, `FadeSeconds 0.3`, layout normal | `END_HEADING_BAD` **BAD END** · `END_000` **PERDITION** · `END_000_VOICE`: “Now we're together forever, aren't we?” | `:2` FadeIn .5, `:3` SetBGMVolume .3/.3, `:4` Wait 2.0, `:5` WaitNext, `:6` HideEnding .3/.2 → `Growth("", false, true)` (`DGMatch.cpp:150`) | — | Battle loss with `G.lives <= 0` (`DGMatch.cpp:150`, after `CS_EVENT_020_00`) → `CS_Battle_GameOver:0` AchieveEnding(1), `:1` ShowEnding | **LIVE wired** (`MatchUI.swift:2120-2158`). `CS_EVENT_020_00`'s comic/dialogue prelude is collapsed to its audio cues in the port (`MatchUI.swift:2121-2127`; belongs to G04). |
| **2** | `T_ENDING_010` — `CS_EVENT_100_00:16`, `FadeSeconds 0.3`, normal | `END_HEADING_BAD` **BAD END** · `END_010` **LUSSURIA** · `END_010_VOICE`: “You got a little too drunk on me, didn't you?” | `:17-23`: FadeIn .5, BGM .3/.3, Wait 2, WaitNext, HideEnding .3/.7, RetryFromSearchOnRetry, ShowGrowthScreen | — | `CS_Search_FamRoomDoor:5` WaitChoice (3 options); `:20` `unless ResultIndex == 3, 23` → `:22` RunScript `CS_EVENT_090_00` only when option 3 selected. `CS_EVENT_090_00:26` `unless OneNightEnding && !EndingReachedThisRun(2), 32` → rows 27–31 (`RecordOneNight` → `CS_EVENT_100_00`) run only when `G.one_nights + 1 >= 3` and ending 2 not yet reached this run; `CS_EVENT_100_00:15/16` AchieveEnding(2)/ShowEnding | — | **G04 hook only** (`achieveEnding(2)` + `showEnding(id: 2)`) |
| **3** | `T_ENDING_020` — `CS_EVENT_END02_00:99`, `FadeSeconds 0.3`, normal | `END_HEADING_TRUE_Q` **TRUE END?** · `END_020` **RIVEDER LE STELLE** · `END_020_VOICE`: “Hell is waiting for you.” | `:84` PlayStaffRoll `DA_StaffRoll_END020 {FadeSeconds: 1.0}`; `:100-105` FadeIn .5, Wait 2, WaitNext, HideEnding .3/.7, RetryFromSearchOnRetry, ShowGrowthScreen | `DA_StaffRoll_END020` (before AchieveEnding) | `CS_Serach_ConfirmFinishSearch:21` `unless GameLevel == 3 && HasKey(KEY_SILVER) && HasKey(KEY_GOLD), 24` → `:22` RunScript `CS_EVENT_120_00`. In `CS_EVENT_120_00` the door choice (`EVE_120_CHOICE_DOOR`, result 2) at rows 49-50 / 69-70 jumps to `:131-134` → `CS_EVENT_END02_00`. Inside `CS_EVENT_END02_00:22` `unless HasEscapeSpecialSoul, 25` → rows 25-97 comic, `:84` staff roll, `:98/99` AchieveEnding(3)/ShowEnding (only when `!HasEscapeSpecialSoul`) | `CS_EVENT_END02_00:84` | **G04 hook only** |
| **4** | `T_ENDING_030` — `CS_EVENT_END03_00:42`, `FadeSeconds 0.3`, normal | `END_HEADING_BAD` **BAD END** · `END_030` **COCYTUS** · `END_030_VOICE`: “Don't worry. I'll overwrite it with my love.” | `:43-49`: FadeIn .5, BGM .3/.3, Wait 2, WaitNext, HideEnding .3/.7, RetryFromSearchOnRetry, ShowGrowthScreen | — | Same level-3 silver+gold → `CS_EVENT_120_00` → door choice → `CS_EVENT_END02_00`; `CS_EVENT_END02_00:22-24`: when `HasEscapeSpecialSoul` (≥3 `UNIQUE_ICE` souls) → RunScript `CS_EVENT_END03_00` → `:41/42` | — | **G04 hook only** |
| **5** | `T_ENDING_040` — `CS_EVENT_END05_00:15`, `FadeSeconds 0.0`, normal | `END_HEADING_BAD` **BAD END** · `END_040` **DARLING DIED** · `END_040_VOICE`: “Sorry. I'll give the floor a good cleaning.” | `:16-22`: FadeIn .5, BGM .3/.3, Wait 2, WaitNext, HideEnding .3/.7, RetryFromSearchOnRetry, ShowGrowthScreen | — | `CS_Search_DoorToBar` (bar-side door point, `DGSearch.cpp:129`, active when `!G.in_room`): `:3` `unless !DemoBuild && TripDeath, 5` → `:4` RunScript `CS_EVENT_END05_00` when `TripDeath` (`DGSearch.cpp:404`: failed search, `last_p_alc − p_max ≥ 10`, 50 % roll, 5 % once ending 5 already achieved) | — | **G04 hook only** |
| **6** | `T_ENDING_050` — `CS_EVENT_END06_00:29`, `FadeSeconds 0.3`, normal | `END_HEADING_BAD` **BAD END** · `END_050` **SELF-POLLUTION** · `END_050_VOICE`: “No finishing all by yourself!” | `:30-36`: FadeIn .5, BGM .3/.3, Wait 2, WaitNext, HideEnding .3/.7, `RetryFromLastBattleOnRetry`, ShowGrowthScreen | — | `DGMatch.cpp:400` spawns `CS_Battle_Glass_Wait_Select` when the player picks a glass while `G.cooloff_uses >= 3`, and waits for the script. `CS_Battle_Glass_Wait_Select:0` `unless !DemoBuild && TrickOveruse, 2` → `:1` RunScript `CS_EVENT_END06_00` when `TrickOveruse` (`cooloff_uses >= 3`) → `:28/29` | — | **G04 hook only** |
| **7** | `T_ENDING_060` — `CS_EVENT_END07_01:49`, `FadeSeconds 0.3`, normal | `END_HEADING_BAD` **BAD END** · `END_060` **PANDORA'S BOX** · `END_060_VOICE`: “Just die and forget all about it.” | `:50-56`: FadeIn .5, BGM .3/.3, Wait 2, WaitNext, HideEnding .3/.7, RetryFromSearchOnRetry, ShowGrowthScreen | — | `CS_Search_Painting_Bar` (bar painting point, active when `!G.in_room && PaintingShown(2)`, `DGSearch.cpp:134`, `:119`): `:25` `unless !ChallengeMode && !EndingAchieved(7), 28` → `:26` tutorial + `:27` RunScript `CS_EVENT_END07_01` (`:48/49`). `CS_EVENT_END07_00` (documents read, `CS_Search_FamRoomDocuments:2`) contains no ending command — it sets `SetFamRoomDocumentsRead(true)` at `:20` and is the setup part of this ending path | — | **G04 hook only** |
| **8** | `T_ENDING_070` — `CS_EVENT_END08_00:47`, `FadeSeconds 0.3`, normal | `END_HEADING_BAD` **BAD END** · `END_070` **BEHOLD, HELL IS WITHIN YOU** · `END_070_VOICE`: “What you need is Hell.” | `:48-54`: FadeIn .5, BGM .3/.3, Wait 2, WaitNext, HideEnding .3/.7, RetryFromSearchOnRetry, ShowGrowthScreen | — | Level-3 silver+gold → `CS_EVENT_120_00` → rows 136-142 RunScript `CS_EVENT_200_00` (`:44` `unless SoulEnduresRecall, 47`): with `KEY_GODDESS_FRAGMENT` → `:45` `CS_EVENT_220_00`, `:11` WaitChoice [CONTINUE, END08], `:12` `unless ResultIndex == 2, 17` → `:14-15` `CS_EVENT_END08_00` on choice 2 (**END08**); without the fragment → `:47-50` `CS_Comic_ExitToSetup` + `CS_EVENT_END08_00` directly | — | **G04 hook only** |
| **9** | `T_ENDING_080` — `CS_EVENT_END09_00:51`, `FadeSeconds 0.3`, normal | `END_HEADING_TRUE` **TRUE END** · `END_080` **GODDESS REGAINED** · `END_080_VOICE`: “Bye-bye.” | `:52-58`: FadeIn .5, BGM .3/.3, Wait 2, WaitNext, HideEnding .3/.7, `RetryFromPreviousSearchOnRetry`, ShowGrowthScreen | — | `CS_Battle_Win:14` `unless GameLevel == 4 && AdvanceConditionMetOnWin, 16` → `:15` RunScript `CS_EVENT_230_00` (normal mode, level 4, 3rd win: `final_win_next()`, `DGRules.cpp:67-71`). `CS_EVENT_230_00:39-46` adds glass 30 (label `EVE_240_CHOICE_CLOSE`, `:42`) and glass 40 (label `EVE_240_CHOICE_CONTINUE`, `:43`), `:46` WaitSelectGlass. `:51` `unless ResultIndex == 30, 65` → glass 30 chosen → `:53` WaitChoice [YES, NO]; `:54` `unless ResultIndex == 2, 56` → **NO** → `:56-63` bgm160, BreakAllGlasses, shatter, shake, wait 1.2 → `CS_EVENT_END09_00` (`:50/51`); **YES** → `:55` `goto 35` (pick again) | — | **G04 hook only** |
| **10** | `T_ENDING_090` — `CS_EVENT_END10_00:61`, `FadeSeconds 0.3`, **`Layout="Full"`, `Zoom 1.55`, `FocusX 0.458`, `FocusY 0.425`** | `END_HEADING_HAPPY` **HAPPY END** · `END_090` **PARADISE LOST** · `END_090_VOICE`: “Let's stay together forever and ever.” | `:42` PlayStaffRoll `DA_StaffRoll_Ending {}` (defaults: FadeSeconds .5, Wait true); `:60` AchieveEnding(10); `:62-66` FadeIn .5, Wait 2, WaitNext, FadeOut .3, HideEnding .3/.7; `:67` PlayBGM bgm210 (keep, 1/1), `:68` SetBGMVolume 1/1; `:69` `RetryFromPreviousSearchOnRetry`; `:70` `ShowGrowthScreenLeftOnly` | `DA_StaffRoll_Ending` (before the ending) | Same `CS_Battle_Win:15` → `CS_EVENT_230_00`: `:51` `unless ResultIndex == 30, 65` → glass 40 chosen (or any non-30) → `:65-68` WaitChoice [YES, NO], `:67` `unless ResultIndex == 2, 69`: **YES** (1) → `:69-71` dialogue, wait .8 → `CS_EVENT_END10_00` (`:60/61`); **NO** → `:68` `goto 35` (pick again) | `CS_EVENT_END10_00:42` | **G04 hook only** |
| **11** | `T_ENDING_100` — `CS_EVENT_CHALLENGE_100_00:27`, `FadeSeconds 0.0`, **`Layout="Full"`, `Zoom 1`**, focus (.5,.5) | `END_HEADING_HAPPY` **HAPPY END** · `END_100` **A TOAST TO HELL** · `END_100_VOICE`: “Did you savor every bit of Hell?” | `:28-33` FadeIn .5, Wait 2, WaitNext, FadeOut .3, HideEnding .3/**1.0**, SetBGMVolume 0/.3; `:34-42` StartComicNoSkip, black comic, wait 1, dialogues `EPILOGUE_010_000` / `EPILOGUE_010_010`, CS_Comic_Exit; `:43` SetBGMVolume 1/1; `:44` `ShowGrowthScreenLeftOnly` | — | `CS_Battle_Win:12` `unless !DemoBuild && GameLevel == 5 && AdvanceConditionMetOnWin, 14` → `:13` RunScript `CS_EVENT_CHALLENGE_100_00` (challenge mode, `G.level == 5`, `G.level_wins + 1 >= 99`) → `:26/27` (AchieveEnding(11) also sets `challengeUnlocked` in `progressionAchieveEnding`) | — | **G04 hook only** |

No `CS_StaffRoll*` scripts exist in `Scripts.json` (126 scripts total); the only `PlayStaffRoll` commands are `CS_EVENT_END02_00:84` and `CS_EVENT_END10_00:42`. `EVE_END01_*` are text keys inside `CS_EVENT_020_00` (not scripts).

### 2.3 Clear-state / game-over wiring status (honest)

- **Game over:** live. `MatchUI.swift:2120-2158` runs the `CS_Battle_GameOver` sequence for ending 1 via `EndingDirector.presentGameOverEnding`; the `CS_EVENT_020_00` prelude remains collapsed to its audio cues (`:2121-2127`) because its comic/dialogue belongs to G04.
- **Clear state (`CS_Battle_Win`):** the port has no event-script runtime yet (no `Scripts.json` consumer in `Sources/` other than the G05 catalog comments), so `CS_Battle_Win:12-15`, `CS_EVENT_230_00` and `CS_EVENT_CHALLENGE_100_00` are not executed. Endings 9/10/11 cannot be forced directly on match win without skipping the original dialogue, glass-choice and comic flow. The wiring point is exposed as `EndingDirector.shared.achieveEnding(n)` / `showEnding(id:)` / `playStaffRoll(asset:)`; `EndingSpec.triggerScript` / `achieveIndex` / `showIndex` give G04 the exact script row for every ending. G04 should call the same methods where it executes those rows.
- Same for endings 2–8: the search/bar/event scripts that lead to them are G04's; `EndingDirector` is the complete hook surface (`showEnding` with optional `onNext`, `holdNext`, `onTapAfterNext`, `autoMode`).

---

## 3. Files changed (exact hunks vs `native/Sources/*`)

| File | Change | Lines |
|---|---|---|
| `Sources/EndingScene.swift` | **New.** `EndingSpec` (22-58), `EndingCatalog` (63-98), `EndingGalleryStore` (107-136), `EndingHoldNext` (145-150), `EndingOverlay` (152-310), `EndingDirector` (314-464). | 464 lines total |
| `Sources/CreditsScene.swift` | **New.** `StaffRollCenterOverride` (31-38), `StaffRollData.load` (40-91), `RollRow` (93-104), `StaffRollClipView` (108-250), `CreditsController` (254-510). | 510 lines total |
| `Sources/Flow.swift` | `clearStage()` resets ending/credits stage overlays before clearing the rest of the stage. | `:289-291` |
| `Sources/Flow.swift` | `Button_Credits` now opens the real WB_Credits/Top credits scene (`CreditsController.shared.presentCredits(on: self.stage)`); toast only on failure. | `:483-489` |
| `Sources/MatchUI.swift` | Game-over (`r == 2 && G.lives <= 0`, after the `CS_EVENT_020_00` audio cues): `EndingDirector.shared.achieveEnding(1)`, log, and `presentGameOverEnding(onDone: showGrowth)` with fallback; Growth moved into `showGrowth` closure. | `:2121-2122`, `:2127-2135`, `:2139`, `:2141-2153`, `:2155-2157` |
| `Sources/WBView.swift` | Vertical slider branch in `drawSlider` (`Orientation == 1`, thumb at `(1 − val)` from bottom). | `:829-857` |
| `Sources/WBView.swift` | Vertical branch in `sliderFraction` (`1 − (y − minY)/height`). | `:1430-1433` |
| `Sources/Progression.swift` | Read-side helpers `progressionHasEnding(_:)`, `progressionUnlockedEndings()`. | `:131-136` |
| `Sources/Rules.swift` | `EndingGalleryStore.clear()` in `progress_load()`'s `DG_RESET_PROGRESS` reset branch. | `:512` |
| `Sources/Rules.swift` | `EndingGalleryStore.clear()` in `progress_clear()`. | `:526` |
| `_g05_static_check.py` | **New.** Static delimiter scanner + JSON/WB/StaffRoll checks (helper, not app source). | — |

Unchanged but relied on: `Sources/Progression.swift:120-129` `progressionAchieveEnding(_:)` (shipped unlock semantics), `Sources/Rules.swift:505-527` (`dg.progress.v12`, `DG_NOPERSIST`, `DG_RESET_PROGRESS`), `Sources/WBView.swift:1298-1319` (`setProp`, `setOpacity`), `Sources/WBView.swift:145-160` (`applyVisual`, pivot/scale), `Sources/WBView.swift:1085` (`tickHandlers`), `Sources/WBView.swift:1544-1547` (`addComponent`), `Sources/Flow.swift:12` (`dgFast` = `DG_INSTANT`), `Sources/Core.swift:101-119` (`Res.assetName`, `Res.image`), `Sources/Core.swift:154` (`Res.dataJSON`), `Sources/Localization.swift` (`TextDB.shared.text(table:key:)`), `Sources/AudioEngine.swift:442,488,543` (`musicLevel`, `playSE`, `stopVoice`).

---

## 4. Ending scene fidelity (`Sources/EndingScene.swift` vs `DGScript.cpp:916-933`, `:769`)

| Original (`DGScript.cpp`) | Port | Evidence |
|---|---|---|
| `AchieveEnding N` (769) | `EndingDirector.achieveEnding(_:)` → `progressionAchieveEnding(id)` (bits, `dgProgress.endings`, `challengeUnlocked` for ≥ 10, `sync_progress`, `progress_save`) | `EndingScene.swift:320-326`; `Progression.swift:120-129` |
| `Overlay("WB_Ending", 58)` (919) | `WBTreeView(screen: WBStore.shared.screen("WB_Ending"))` added on `StageVC.current.stage`; missing layout → `nil` | `EndingScene.swift:334-339` |
| Layout `Full`: show `FullPictureScaleBox`, `FullVoiceBand`, `FullVoiceText`, `FullNameBand`, hide `PictureSizeBox`; else reverse (920) | `tree.show("PictureSizeBox", !full)` + four `tree.show(..., full)`; `NameText` never toggled (matches C++ which only sets its text) | `EndingScene.swift:343-351` |
| Image on `PictureImage` / `FullPictureImage`, `ResourceObject = T`, `ImageSize = texture size`, `DrawAs = Image`; only if texture exists (921) | `applyEndingImage` loads `Res.shared.image(asset:)` → sets brush `ResourceObject`, `ImageSize`, `DrawAs = 3`; leaves authored brush untouched when the texture is absent (same as C++ `if (T)`) | `EndingScene.swift:353-355`, `:452-463` |
| Full layout: `SetRenderScale(Zoom)` + `SetRenderTransformPivot(FocusX, FocusY)` (921) | `setProp("FullPictureImage","RenderTransformPivot",[fx,fy])` then `"RenderTransform" : ["Scale":[zoom,zoom]]`; `RenderTransformState` reads `Scale` via `vec2`, `applyVisual` pivots around `RenderTransformPivot` | `EndingScene.swift:356-360`; `Anim.swift:3-16`; `WBView.swift:145-160`, `:1301` |
| `FullVoiceText` ← Voice, `NameText` ← Name; `CommonFrame.HeadingRoot` show; `HeadingTextBlock` ← Heading; `HeadingSerifTextBlock` ← Voice and shown only when `!bF` (922) | `TextDB.shared.text(table: "EndingCall", key:)` for heading/voice/name → `setText("FullVoiceText", voice)`, `setText("NameText", name)`, `show("HeadingRoot", true)`, `setText("HeadingTextBlock", heading)`, `setText("HeadingSerifTextBlock", voice)`, `show("HeadingSerifTextBlock", !full)` | `EndingScene.swift:362-371` |
| Root opacity 0 → 1 over `max(.01, FadeSeconds)` (923) | `EndingOverlay` `.fadeIn`: `RootCanvas` opacity `elapsed/fadeD`; `fadeD = max(0.01, spec.fadeSeconds)` | `EndingScene.swift:185-187`, `:258-269` |
| `PlaySE(VK)` after fade (924) | `AudioEngine.shared.playSE(spec.voiceKey)`; no shipped audio cue exists for `END_*_VOICE`, so `playSE` logs missing and returns (parity; `AudioEngine` audio binaries are not in the manifest) | `EndingScene.swift:264-266`; §10 |
| Wait: `(bNext && Now > T1+1) || (bAuto && Now > T1+1) || Now > T1+600` (925); `Hush()` on exit | `.waiting`: `(nextRequested && elapsed > 1) || (autoMode && elapsed > 1) || elapsed > 600`; `fireNext()` calls `AudioEngine.shared.stopVoice()`; taps during fade ignored (`bNext` only set while `bWantNext`) | `EndingScene.swift:190-195`, `:222-238`, `:270-275` |
| `HideEnding`: fade `PictureSizeBox`, `FullPictureScaleBox`, `FullVoiceBand`, `FullVoiceText`, `FullNameBand`, `NameText` + `CommonFrame.HeadingRoot` over `max(.01, FadeSeconds)`; black/frame stay; wait `KeepBackSeconds`; drop overlay (927-933) | `beginHide` `.hiding` fades exactly `hideNodes` + `HeadingRoot`, blocks background taps, `.keeping` waits `KeepBackSeconds`, then `tree.removeFromSuperview()` + completion | `EndingScene.swift:176-177`, `:205-220`, `:246-254`, `:290-308` |
| `CS_Battle_GameOver:2-6`: FadeIn .5 (waited = .5 s), SetBGMVolume .3/.3, Wait 2.0, WaitNext (tap or `bAuto` > .3 s; no 600 s timeout), HideEnding .3/.2 → Growth("", false, true) | `presentGameOverEnding(onDone:)`: `EndingHoldNext(duration: 2.5, autoDelay: 0.3, onHoldStart: musicLevel(0.3, 0.3), onDone: hideEnding(0.3, 0.2, completion: onDone))`; taps ignored during hold, accepted in `.holdTap`; after first Next in non-hold overlays `handleBackgroundTap()` forwards later taps to `onTapAfterNext` for a G04 `WaitNext` | `EndingScene.swift:200-203`, `:227-234`, `:240-244`, `:276-289`, `:411-429`; `MatchUI.swift:2135`, `:2156-2158` |

Ending hold note: `dgFast` (`DG_INSTANT`) is passed as `autoMode` for the game-over overlay so ShowEnding/WaitNext auto-advance like C++ `bAuto`; in the original `bAuto` does not shorten the `FadeIn`/`Wait` hold (only `bSkip` does), and the port likewise keeps the 2.5 s hold in `.holding` — disclosed.

---

## 5. Credits and staff roll fidelity (`Sources/CreditsScene.swift` vs `DGMenus.cpp:356-425`, `DGMenus.h:58-69`)

### 5.1 Original behavior

- Screen registration: `UDGScreen::Register("DG_StaffRoll", UDGStaffRoll)` and `Register("WB_Credits", UDGCredits)` (`DGMenus.cpp:31-32`). `DG_StaffRoll.json` is **not** in the exported resources (manifest has only `WB_Credits.json`); the C++ `UDGStaffRoll` reuses `UDGCredits::Ready()` on its own tree (`DGMenus.cpp:414`).
- Title entry: `Button_Credits` → `U->Open("WB_Credits", 120)` (`DGMenus.cpp:179`). Default data: `Data()` returns `"DA_StaffRoll"` (`DGMenus.h:65`); `WB_Credits.json` defaults carry `RollData: "/Game/Bacchus/EventScript/StaffRoll/DA_StaffRoll"` (read by `CreditsController.defaultRollData()`).
- `UDGCredits::Ready` (`DGMenus.cpp:357-400`): builds a clipped `Area` inside `RollArea` + auto-size `Roll` vertical box; loads `Game/EventScript/StaffRoll/<Data>.json` and `RowsTable` (default `DT_StaffRoll`); builds rows (`:372-395`):
  - center non-empty: override `bUseImage` → `AA_logo` image with `DesiredSizeOverride = ImageSize`; other override → centered `Style.FontSize` with `Style.Color` (RGB, alpha 1); otherwise centered 44 pt `HeadC (1,.85,.6)`;
  - left/right non-empty: two Fill columns, role 26 pt `RoleC (.8,.75,.7)` right-aligned padding right 30, name 32 pt white left-aligned padding left 30, vertical center;
  - blank row: Spacer 1×32; every row `VerticalBoxSlot` padding top/bottom 5; images centered, others fill.
  - `BackButton` → `OnBack`; `ScrollUpButton` → `Pos -= 200; Wait = 2`; `ScrollDownButton` → `Pos += 200; Wait = 2`; `ScrollBar` slider → `Slid(V)`.
- `UDGCredits::Slid` (`:401`): `Pos = (1 - V) * M`, `Wait = 2`, `M = max(0, Roll.H − Area.H)`.
- `UDGCredits::Tick1` (`:402-409`): `Wait > 0 ? Wait -= dt : Pos += dt * 60`; `Pos = clamp(Pos, 0, M)`; `Roll.Pos = (0, -Pos)`; slider `V = 1 - Pos/M` (updated when `|Δ| > .0005`).
- `UDGCredits::OnBack` (`:410`): `PlaySE("CancelSelected")`, close. Initial `Pos = 0`, `Wait = 1.5` (`DGMenus.h:66`).
- `UDGStaffRoll` (`DGMenus.h:69`, `DGMenus.cpp:412-425`): `Dur = 120`, `Hold1 = 3`, `Age = 0`, `bDone = false`; `Ready`: read `TargetDurationSeconds`, `EndHoldSeconds` from data; `OnClick("SkipButton", OnBack)`, relabel `SkipButton/LabelText` with `UI/SYS_05BTN_EVT_000`; `Tick1`: requires `H >= 1 && C >= 1`, `Age += dt`, `A = clamp(Age / max(1, Dur - Hold1), 0, 1)`, `Roll.Y = lerp(H, H*0.5 - C + 40, A)`, `Age > Dur → bDone`; `OnBack`: `if (!bDone) PlaySE("CancelSelected"); bDone = true`.
- `PlayStaffRoll` (`DGScript.cpp:964-967`): `Open("DG_StaffRoll", 70)`; wait until screen gone or `bDone` or `(bAuto && t > 6 s)`; if still in viewport `Unstack`; `SoftHide(X, FadeSeconds ?? .5)`; if `Fs > 0 && Wait ?? true` wait `Fs`. `SoftHide` fades `RenderOpacity` from current to 0 over `Fs` and drops (`DGScript.cpp:376-388`).

### 5.2 Data records (verified JSON)

| Data | RowsTable | Rows | Non-empty rows | TargetDurationSeconds | EndHoldSeconds | SkipButtonClass | CenterOverrides |
|---|---|---|---|---|---|---|---|
| `DA_StaffRoll.json` | `DT_StaffRoll` | 1181 (`R0001..R1181`) | 1126 | absent → default 120 | absent → default 3 | absent | 5; image override `AA_logo` @ 543.33×160 (`bUseImage: true`) |
| `DA_StaffRoll_END020.json` | `DT_StaffRoll_Ending` | 183 (`R0001..R0183`) | 85 | 115.900002 | 3.0 | `WB_Common_SkipButton_C` | 5; image override `AA_logo` @ 543.33×160 |
| `DA_StaffRoll_Ending.json` | `DT_StaffRoll_Ending` | 183 (`R0001..R0183`) | 85 | 135.740005 | 3.0 | `WB_Common_SkipButton_C` | 5; image override `AA_logo` @ 543.33×160 |

All 5 `CenterOverrides` texts of each asset exist in the matching `Center` column (`_g05_static_check.py`: `CenterOverrides not found in rows: []`). `DA_StaffRoll` rows include the count `RowsTable = DT_StaffRoll` default path.

### 5.3 Port implementation mapping

| Original | Port | Evidence |
|---|---|---|
| `UDGCredits::Ready` row layout | `StaffRollData.load(asset:)` parses `<asset>.json` + `<RowsTable>.json` from `data/Game/EventScript/StaffRoll/`; `keys` = all table keys except `type`/`rows`/`RowsTable`, lexicographically sorted (same as C++ `Keys.Sort()`); overrides by `Text`; defaults `RowsTable = DT_StaffRoll`, `targetDuration = 120`, `endHold = 3`; colors `RoleC/.8,.75,.7`, `HeadC 1,.85,.6`, `NameC` white; fonts via `FontBook.shared.font(path: "Font_Main", size:)` × 4/3 (Slate pt → px, as WBView does) | `CreditsScene.swift:49-90`, `:118-121`, `:139-142`, `:160-202` |
| `AA_logo` image row, desired size, centered | `Res.shared.image(asset: "AA_logo")`, size = override `ImageSize` (fallback 543.33×160), centered in row | `CreditsScene.swift:168-173`, `:241-245` |
| Scroll canvas inside `RollArea` | `StaffRollClipView` clipped (`clipsToBounds`, `ctx.clip(to: bounds)`), drawn into real `WB_Credits` `RollArea` (`WBNodeView`) as subview; rest of WB_Credits tree (InputBlocker, Blur, Content, buttons, ScrollBar, Footer/BackButton, frame) is the real widget tree | `CreditsScene.swift:108-250`, `:316-329` |
| `ScrollUp/DownButton` ±200 + `Wait = 2` | `tree.onClick("ScrollUpButton")` / `"ScrollDownButton"` → `scroll(by: ±200)` → `pos += delta; wait = 2` (clamped in credits mode; staff-roll tick ignores `pos`, as C++ tick does) | `CreditsScene.swift:332-334`, `:415-423` |
| Slider `Slid`: `Pos=(1−V)M; Wait=2` | `tree.onSliderChange` → `sliderChanged(v)`; `ScrollBar.Value` driven by `setProp`; WBView vertical slider draw/hit-test added | `CreditsScene.swift:335-336`, `:425-432`; `WBView.swift:829-857`, `:1430-1433` |
| `Tick1` credits | `.waiting 1.5 s → pos += dt*60`, clamped `[0, M]`, `clip.offsetY = -pos`, slider `V = 1 − pos/M` with `.0005` dead-band | `CreditsScene.swift:498-508` |
| `BackButton` → `OnBack`: SE `CancelSelected`, close | `onClick("BackButton")` → `onBack()` | `CreditsScene.swift:331`, `:434-444` |
| `UDGStaffRoll::Tick1` | `age += dt`; guard `H >= 1 && C >= 1`; `A = clamp(age / max(1, dur − hold), 0, 1)`; `offsetY = H + ((H*0.5 − C + 40) − H) * A`; `age > dur || (autoMode && age > 6)` → finish | `CreditsScene.swift:481-496` |
| `UDGStaffRoll::OnBack` | `guard !done`; `playSE("CancelSelected", ui: true)`; `finishStaffRoll()`; silent after done | `CreditsScene.swift:434-440` |
| `PlayStaffRoll` SoftHide(Fs, Wait) + done wait | `finishStaffRoll()`: fade `tree.alpha` from 1 to 0 over `fadeSeconds`; if `wait == false` completion fires immediately, teardown after fade; if `fadeSeconds <= 0` teardown + completion now; `age > dur` also triggers finish | `CreditsScene.swift:293-299`, `:448-479` |
| `SkipButton` binding/relabel | See deviation §11: `WB_Common_SkipButton` attached bottom-right, `LabelText` ← `UI/SYS_05BTN_EVT_000`, `SkipButton` → `onBack()` | `CreditsScene.swift:337-355` |

---

## 6. Persistence and unlock/gallery behavior

| What | Storage | Semantics | Evidence |
|---|---|---|---|
| Ending unlocked | `UserDefaults` key `dg.progress.v12` (JSON `DGProgressData`), `dgProgress.endings` ([Int]) + `G.endings` / `G.endings_run` bitmasks in the run state | `progressionAchieveEnding(n)`: sets both bits for `0 ≤ n < 31`, appends `n` once to `dgProgress.endings`, sets `challengeUnlocked` for `n >= 10`, `sync_progress()`, `progress_save()` (skipped under `DG_NOPERSIST`). Same as `DGScript.cpp:769` | `Progression.swift:120-129` (pre-existing), `Rules.swift:505-527`; used by `EndingDirector.achieveEnding` (`EndingScene.swift:320-326`) |
| Ending reached this run | `G.endings_run` bits | Set together with `G.endings` in `progressionAchieveEnding`; consumed by script `EndingReachedThisRun(N)` (e.g. ending 2/3/4/8 conditions) | `Progression.swift:122-123`; `DGScript.cpp:248` |
| Challenge unlock from ending ≥ 10 | `dgProgress.challengeUnlocked` (`dg.progress.v12`) | Set by `progressionAchieveEnding(10)` / `(11)`; Title uses it for `Button_Challenge` / `ChallengeNewBadge` (`Flow.swift:421-424`) | `Progression.swift:126`, `DGScript.cpp:769` |
| Viewed ending (port-side gallery flag) | `UserDefaults` key `dg.endings.viewed.v12` ([Int], sorted unique) | `EndingGalleryStore.markViewed(id)` when a `ShowEnding` overlay is created; `viewedIDs()`, `isViewed(_:)`, `isUnlocked(_:)`, `unlockedIDs()`; `DG_NOPERSIST` / `DG_RESET_PROGRESS` honoured; `clear()` removes the key | `EndingScene.swift:104-136`, `:379` |
| Reset hooks | `progress_load()` with `DG_RESET_PROGRESS`, `progress_clear()` | Both clear `dgProgress`/`dg.progress.v12` and now also `EndingGalleryStore.clear()` | `Rules.swift:508-527` |
| Read-side helpers | — | `progressionHasEnding(_:)`, `progressionUnlockedEndings()` | `Progression.swift:131-136` |
| Settings keys | untouched | G05 adds only `dg.endings.viewed.v12`; all existing settings keys unchanged | — |

**Gallery finding:** no ending-gallery screen or viewed-ending flag exists in the C++/WB/data shipped here. The only ending-related UI is `WB_Ending` (the ending card itself) and `WB_Ending_Kari`. `UDGProgress::Endings` / `G.endings` are used by debug/mod (all endings) and script conditions (`EndingAchieved`, `EndingReachedThisRun`, `PaintingShown`, `TripDeath`). `dg.endings.viewed.v12` is therefore a port-only supplemental store with no original gallery entry to wire; **no gallery menu entry was invented**.

---

## 7. Static checks run on Windows (results)

All commands were run in `C:\agent-kit` with Python 3 (`python -X utf8`).

1. **`python _g05_verify2.py`** — catalog vs. `Scripts.json` + `EndingCall.json`:
   - `catalog entries: 11`
   - `catalog matches Scripts.json + EndingCall.json: True`
   - `ShowEnding commands outside catalog: []`
   - full list of `AchieveEnding` / `ShowEnding` / `HideEnding` / `PlayStaffRoll` commands matches the matrix in §2.
2. **`python _g05_static_check.py`** → `RESULT: ALL CHECKS PASSED`:
   - **Swift lexical delimiter scan** (comments, strings, multiline strings, interpolations aware — not a type checker): `EndingScene.swift` 464 lines OK; `CreditsScene.swift` 510 lines OK; `Flow.swift` 1702 OK; `MatchUI.swift` 3326 OK; `WBView.swift` 1887 OK; `Progression.swift` 147 OK; `Rules.swift` 1524 OK.
   - **JSON validation**: `WB_Ending.json`, `WB_Ending_Kari.json`, `WB_Credits.json`, `WB_Common_SkipButton.json`, `WB_Common_Frame.json`, `EndingCall.json`, `Scripts.json`, `DA_StaffRoll.json`, `DA_StaffRoll_END020.json`, `DA_StaffRoll_Ending.json`, `DT_StaffRoll.json`, `DT_StaffRoll_Ending.json` — all valid JSON.
   - **WB node names used by G05** (21 checks, all `OK`): WB_Ending `RootCanvas`, `BK`, `PictureSizeBox`, `PictureImage`, `FullPictureScaleBox`, `FullPictureImage`, `FullVoiceBand`, `FullVoiceText`, `FullNameBand`, `NameText`, `CommonFrame`; WB_Common_Frame `HeadingRoot`, `HeadingTextBlock`, `HeadingSerifTextBlock`; WB_Credits `RollArea`, `ScrollUpButton`, `ScrollDownButton`, `ScrollBar`, `BackButton`; WB_Common_SkipButton `SkipButton`, `LabelText`. `WB_Credits ScrollBar Orientation: 1 Value: 1.0`.
   - **StaffRoll data**: row counts/timing/overrides as in §5.2; `CenterOverrides not found in rows: []` for all three `DA_*`.
   - **Manifest presence (full host)**: 21/21 expected resources present in `reference/resources-manifest.txt` (11 ending images, `aa_logo.png`, 2 ending WB + WB_Credits + SkipButton, EndingCall, 5 StaffRoll data files); minimal Windows workspace contains 9/21 (only `Resources/data`, `Resources/text`, `Resources/wb` are copied here — `Resources/img` and `Resources/fonts` are absent).
3. **Manual API cross-check (grep)** of every external symbol called by the two new files against its declaration: `Res.assetName` `Core.swift:101`, `Res.image` `:109`, `Res.dataJSON` `:154`, `vec2`/`num`/`intv`/`boolv`/`strv`/`arrv`/`asDict` `Core.swift:26-41`, `DGColor.ui` `Core.swift:53`, `FontBook.font` `Core.swift:196`, `TextDB.text` `Localization.swift`, `WBStore.raw/screen/component` `WB.swift:42,162,189`, `WBNode.props/slot` `WB.swift:6-7`, `WBTreeView.tickHandlers` `WBView.swift:1085`, `find` `:1231`, `onClick` `:1265`, `setText` `:1269`, `setLoc` `:1275`, `show` `:1286`, `setProp` `:1298`, `setOpacity` `:1315`, `addComponent` `:1544`, `setLoc(scope,…)` `:1586`, `onSliderChange` `:1080`, `RenderTransformState` `Anim.swift:3`, `AudioEngine.musicLevel/playSE/stopVoice` `AudioEngine.swift:442,488,543`, `dgFast` `Flow.swift:12`, `StageVC.current/.stage` `Flow.swift:131-132`, `dgLog` `BarRenderer.swift:8`, `dgProgress`/`progressionAchieveEnding` `Progression.swift:120`, `progressionChallengeUnlocked` `Flow.swift:421`.

**Not verified here (PENDING MAC):** actual Swift compilation/type-checking (`xcrun swiftc -parse Sources/*.swift`), linking, runtime layout/screenshots. The delimiter scan only catches unbalanced delimiters/strings.

---

## 8. PENDING MAC — verification checklist and screenshots

Build / compile:
- [ ] `xcrun swiftc -parse Sources/*.swift` → clean (all sources, including the 2 new + 5 modified files).
- [ ] Full simulator build (`sh build.sh simulator` or the host build script), install in simulator.
- [ ] Confirm `Resources/img/t_ending_*.png`, `Resources/img/aa_logo.png`, `Resources/fonts/*` are bundled (missing in this minimal workspace).

Screenshots / recordings to capture:
- [ ] **Ending 1 (live game over):** lose a battle with `lives == 1` → `lives` reaches 0 → `T_ENDING_000` art + `BAD END` / `PERDITION` / `END_000_VOICE` text fade in (0.3 s), tap after 1 s → hold 2.5 s (BGM 0.3) → tap → fade out (0.3 s) / keep back (0.2 s) → Growth screen (retry text `SYS_05BTN_END_020`), result 1 → title / result 2 → rematch.
- [ ] Ending 1 during fade-in / hold: taps ignored; auto mode with `DG_INSTANT` if test hook kept.
- [ ] **Endings 2–11 via G04 hook/test harness** (e.g. temporary call `EndingDirector.shared.achieveEnding(id); EndingDirector.shared.showEnding(id: id) { ... }` on the full host, not committed): each image, heading (BAD END / TRUE END? / TRUE END / HAPPY END), name, voice line; ending 10 full layout with zoom 1.55 & pivot (0.458, 0.425); ending 11 full layout; heading serif hidden in Full layout.
- [ ] **Title → Credits** (`Button_Credits`): WB_Credits screen with blur/frame, `DA_StaffRoll` (1181 rows) auto-scrolls after 1.5 s at 60 px/s; `ScrollUpButton`/`ScrollDownButton` step ±200 px and pause 2 s; `ScrollBar` thumb position tracks `1 − Pos/M` and dragging scrolls; `BackButton` plays `CancelSelected` and returns to Title; no toast.
- [ ] **Staff roll (PlayStaffRoll)** for `DA_StaffRoll_END020` (115.9 s, 183 rows) and `DA_StaffRoll_Ending` (135.74 s, 183 rows) via hook/harness: starts below screen, reaches `H*0.5 − C + 40` by `Dur − Hold`, stays until `Age > Dur`, then fades 1.0 s / 0.5 s (Wait) and completion fires; `AA_logo` row renders at 543×160 centered.
- [ ] **SkipButton** in staff-roll mode: visible bottom-right (220×60 at −190,−170 from bottom-right), label `UI/SYS_05BTN_EVT_000`; tap plays `CancelSelected`, fades out over `FadeSeconds`; tap after done does nothing.
- [ ] **Persistence across relaunch:** ending 1 unlock survives app restart (`dg.progress.v12`), `progressionUnlockedEndings()` contains 1; IDs 10/11 set `challengeUnlocked` and Title shows Challenge entry/badge; `dg.endings.viewed.v12` contains shown IDs; `DG_NOPERSIST=1` leaves storage untouched; `DG_RESET_PROGRESS=1` clears both keys; Settings values untouched.
- [ ] `Flow.clearStage()` while an ending/credits overlay is open removes it (no dangling overlay/callback) — reachable via stage transitions/tests.
- [ ] Voice: confirm `END_*_VOICE` produces a logged missing-SE (no crash) and `stopVoice()` hushes dialogue voice when advancing.

---

## 9. PENDING ASSET list

| Asset | Expected location / source | Status |
|---|---|---|
| Ending voice cues `END_000_VOICE`, `END_010_VOICE`, `END_020_VOICE`, `END_030_VOICE`, `END_040_VOICE`, `END_050_VOICE`, `END_060_VOICE`, `END_070_VOICE`, `END_080_VOICE`, `END_090_VOICE`, `END_100_VOICE` | Audio SE/voice named by `ShowEnding` `Voice` key → `PlaySE(VK)` (`DGScript.cpp:924`); `reference/resources-manifest.txt` contains **no audio binaries at all** (`audio`/`.wav`/`.ogg`/`.mp3`/`bgm`/`se/` entries = 0). | **PENDING ASSET (main must supply)**: original voice/SE binaries for these 11 keys (mapped by `AudioEngine.playSE(_:)` / SE name table). Port currently calls `playSE(key)`, which logs a missing SE (no placeholder audio). |
| Ending images `Resources/img/t_ending_000.png`, `010`, `020`, `030`, `040`, `050`, `060`, `070`, `080`, `090`, `100.png` | Full host `Resources/img/` (present in manifest, 11/11; sizes 0.35–3.2 MB). | **PENDING MAC/workspace copy** — absent from this minimal Windows workspace (`Resources/img` not present); code loads via `Res.shared.image(asset:)` from the bundle, so no placeholder is used. If the bundle lacks them the authored brush is left untouched (C++ `if (T)` parity). |
| `Resources/img/aa_logo.png` (staff roll logo row) | Full host `Resources/img/aa_logo.png` (manifest, 42 KB). | **PENDING MAC/workspace copy** — absent from minimal workspace; code attempts `Res.shared.image(asset: "AA_logo")` and skips drawing the image if the bundle lacks it. |
| `Resources/fonts/` (7 fonts: `Amarante-Regular.ttf`, `MiSans-Demibold.ttf`, `NotoSerif-Black.ttf`, `NotoSerifJP-Black.ttf`, `Oswald-Medium.ttf`, `ShipporiAntiqueB1-Regular.ttf`, `promptfont.ttf`) | Full host `Resources/fonts/` (manifest). | **PENDING MAC/workspace copy** — absent from minimal workspace; credits/staff roll and ending text need `Font_Main` (`FontBook.shared.font(path: "Font_Main", …)`) resolved from the host bundle. |
| `DG_StaffRoll.json` WB layout (original staff-roll tree with `SkipButton` child) | Registered in C++ (`DGMenus.cpp:31`, class `UDGStaffRoll`) but **not in the resources manifest / `Resources/wb/`**. | **PENDING ASSET (optional, main must supply if it exists in the shipping pak)**: exact `WB_StaffRoll`/`DG_StaffRoll` layout. Until then the port uses exported `WB_Credits.json` + exported `WB_Common_SkipButton` (disclosed §10). |
| Original credits/staff-roll music (`SC_bgm010_Once`, `SC_bgm210_Once`, `bgm160`/`bgm170`/`bgm180`/`bgm190`/`bgm200`/`bgm210`) | Played by the scripts around the ending/staff roll; audio binaries absent from manifest. | **PENDING ASSET** at engine level (out of G05 scope; audio keys are invoked by script code / G04; `AudioEngine` logs missing cues). |
| Ending-4/7 prerender movies (`T_PRERENDER_PUKEY_CORRIDO.mp4`, `DA_ComicMovie_SpecialArt030`, etc.) | Manifest `Resources/bar/movies/Event/…` on full host; belong to the ending scripts' pre-ShowEnding comics/movies (G04/G08). | Present on full host per manifest, absent from minimal workspace; not played by G05's ending card itself. |

---

## 10. `WB_Ending_Kari` finding

- `Resources/wb/WB_Ending_Kari.json` is a valid WB screen (CanvasPanel root `CanvasPanel_0` with a 50 % black `Image_14`, a centered VerticalBox with `TextBlock_EndingID` default `"Ending ID 00"`, `TextBlock_EndingMessage` default Japanese placeholder text `"アハハハハ！　死は救い！…"`, etc.); it is a debug/Kari (temporary) ending-preview layout.
- Searches across `reference/reflux-player/Player/Source/DrunkenGoddess/*` (`WB_Ending_Kari`, `Ending_Kari`, `Kari`), `Resources/data/Scripts.json`, all `Resources/wb/*.json` and `Resources/data/**` found **no reference** to `WB_Ending_Kari` or `Ending_Kari`; manifest `kari` hits are unrelated item icons (`gui_item_key_*_kari.png`, `skillcard_*_kari.png`).
- Conclusion: unused/cut/debug-only in the shipped scripts; **not triggered** by any ending and intentionally not wired by G05. No placeholder text from it is shown.

---

## 11. Disclosures and deviations

1. **Staff-roll layout (`DG_StaffRoll`) not exported.** `UDGStaffRoll` registers `DG_StaffRoll` (`DGMenus.cpp:31`) and binds `OnClick("SkipButton")` (`:416`), but the shipped `Resources/wb` contains only `WB_Credits.json` (no SkipButton node: verified 17 nodes, `SkipButton present: False`). G05 therefore runs the staff roll on the real `WB_Credits` tree and attaches the exported `WB_Common_SkipButton` component at the bottom-right corner with `AtCorner(1,1)` offsets (−190, −170) used by other overlays (`DGMatch.cpp:332,346`), relabelling `LabelText` with `UI/SYS_05BTN_EVT_000` exactly as `DGMenus.cpp:416`. Visual placement of the skip button may differ from the unexported original layout.
2. **Roll drawing in a clipped UIView.** `WBNodeView` has no clipping + auto-size vertical-box combination, so the roll rows are drawn by `StaffRollClipView` inside the real `WB_Credits` `RollArea`; the rest of the screen (InputBlocker, `PanelOverlay`/`Blur`/`Content`, `ScrollColumn` buttons, `ScrollBar`, `FooterOverlay`/`BackButton`, `WB_Common_Frame`) is the genuine WB widget tree. Font metrics use `Font_Main` (fallback if bundle font missing) and hard-coded 32 px blank row / 5 px vertical padding matching `DGMenus.cpp:365-395`; multi-line row heights are measured with UIKit, so pixel-exact row wrapping can differ slightly from Slate.
3. **Vertical slider support added to `WBView`.** The shared widget renderer previously only handled horizontal sliders; G05 adds an `Orientation == 1` draw path and hit-testing (`WBView.swift:829-857`, `:1430-1433`) so `WB_Credits` `ScrollBar` is functional.
4. **Endings 2–11 are hook-only.** The live game only triggers ending 1 (game over). Endings 2–11 require the G04 event-script runtime (`CS_Battle_Win`, `CS_EVENT_230_00`, `CS_EVENT_CHALLENGE_100_00`, `CS_EVENT_120_00`/`END02`/`END03`, `CS_EVENT_200_00`/`220_00`, `CS_Battle_Glass_Wait_Select`, `CS_Search_*`). `EndingDirector` + `EndingCatalog` provide the exact hooks; match-win/search flows were not altered to force endings early (doing so would skip the original dialogue/choice/comic before `ShowEnding`).
5. **`CS_EVENT_020_00` prelude on game over** is still collapsed to its audio cues in `MatchUI.swift:2121-2127` (the comic/dialogue is G04/G08 work); the ending 1 card and its full hold/hide/growth sequence are real.
6. **Voice line audio.** `ShowEnding`'s `PlaySE(VK)` is called with keys like `END_000_VOICE`, but these are not shipped SE cues in the available resources (no audio files in the manifest); `AudioEngine.playSE` logs a missing SE and returns. The voice *text* is shown (`FullVoiceText`, `HeadingSerifTextBlock` in normal layout, `EndingCall` table). Listed as PENDING ASSET.
7. **`dgFast` auto mode.** `presentGameOverEnding` passes `autoMode: dgFast` (`DG_INSTANT`) to the overlay so ShowEnding and WaitNext auto-advance; the 2.5 s `FadeIn`/`Wait` hold is still honoured in auto mode (matching C++ where `bAuto` does not shorten `FadeIn`/`Wait`, only `bSkip` does).
8. **Viewed-ending store is port-only.** `dg.endings.viewed.v12` has no C++ counterpart; no gallery screen exists in the shipped C++/WB/data, so no gallery menu entry was invented. Unlock storage (`dg.progress.v12`, `G.endings`, `challengeUnlocked`) follows the original `AchieveEnding` semantics.
9. **`WA_Ending` art in minimal workspace.** No ending images (`t_ending_*.png`) or `aa_logo.png` exist in this minimal kit's `Resources/`; they are present on the full host per `reference/resources-manifest.txt`. The code never substitutes placeholder art; it uses the authored WB brush fallback when a texture is absent (same as `DGScript.cpp:921`).
10. **No `WB_Ending_Kari` wiring** — no reference in C++/data (see §10).
11. **Verification boundary.** Only Python static checks + manifest/JSON/data cross-checks were possible on Windows; Swift parsing/type-checking, simulator screenshots and device run are PENDING MAC (§8). No fabricated test output.
12. **Untouched:** `task*.txt`, `fuction.txt`, `overall.txt`, `set-progress.sh`, queue files, U14 game-menu functions, Settings keys. `_g05_*` exploration files in the workspace root were left in place (helper scripts/data dumps, not app source).
