# G12 — Progression mechanics fidelity (agent-8)

Status: **implementation + static verification COMPLETE on Windows RDP (agent-8)**.
`xcrun swiftc -parse`, simulator build and simulator/device E2E are **PENDING MAC** (no Xcode / `xcrun` /
simulator on this Windows host — see "PENDING MAC verification").

Scope: original cross-match / meta progression mechanics — difficulty effects, alcohol-band BGM thresholds,
challenge gating / rules, level & chapter progression, reward / deck / card unlock tables, Fam growth /
evolution / tricks / souls accumulation and caps — audited against the original C++ (`reference/reflux-player`)
and the shipped JSON data, with an additive Swift module (`Sources/Progression.swift`) and minimal hooks in
`Sources/Flow.swift` and `Sources/MatchUI.swift`.

Boundaries honoured: no edits to `task*.txt`, `fuction.txt`, `overall.txt`, `set-progress.sh`, queue or other
agents' files; accepted U17 single-match rule math untouched (`Rules.swift` challenge/level/soul math was
already present and audited MATCH, not rewritten); G01/G02/G03/G04/G05/G06/G07 integration goes through the
documented APIs/hooks listed at the end. No GitHub repo, remote, upload or secret was created/touched.

---

## 1. What G12 changed (short version)

Before G12 the title/difficulty screens were stand-ins that ignored persistent progress:

| Surface | Before | After |
|---|---|---|
| `WB_DifficultySelect` stats | hardcoded level 1 / "10" / fixed hand limit | `progressionDifficultyPreview(dgProgress.totalXP, Sel)` → `LevelAt(TotalXP, D)` + `UDGProgress::Stat` columns (`AlcoholMax`, `LP`, `TrickCount`, `HandLimit`) + gauge (`progressionGauge`) |
| Difficulty initial selection / focus | fixed card | `Sel = progress.difficulty`, focus `Card_Hard`/`Card_Normal` per `UDGDifficulty::FirstFocus` |
| Gauge `HelpButton` | inert | opens `WB_TutorialDialog` with `Help/HELP_060_TITLE` + `HELP_060_TEXT`, SE `OpenInfoPanel` |
| Title `Button_Challenge` / `ChallengeNewBadge` | always hidden / inert | shown per `bChallengeUnlocked` / `bChallengeUnlocked && !bChallengeSeen`; handler marks seen + saves + hides badge; no run under way → start challenge, else `WB_ChoiseSimple` ("Continue Round N" / "New Game" with `SYS_05BTN_TTL_081` confirm) |
| Title `Button_NewGame` with a save | went straight to difficulty | confirms `UI/SYS_05BTN_TTL_080` first (`UDGTitle::Ready`) |
| `UDGUI::bChallenge` | not modelled | `StageVC.challengeRun`; cleared by `Button_Continue` and by `UDGUI::NewGame`; set by `Button_Challenge`/challenge dialog; selects `LoadRun(true)` / `NewChallenge()` in `startMatch` |
| `AchieveEnding(1)` on game over | inline bits only | `progressionAchieveEnding(1)` (bits, `Progress.Endings`, challenge unlock for N ≥ 10, `Sync`, save) |
| `DG_SCREEN=challenge` | absent | mirrors original `DGScreen=Challenge` → `NewChallenge()` |

`Sources/Progression.swift` is new and additive (142 lines); all existing flows/UI templates are preserved.

---

## 2. Subsystem evidence / status matrix

Status legend: **FAITHFUL** = audited equal to original and implemented; **FAITHFUL (existing)** = verified equal,
not changed by G12; **SIMPLIFIED** = behaviour present with a disclosed stand-in/visual omission;
**DEVIATION** = known difference from original (out of G12 scope, disclosed).

| # | Subsystem | Original evidence (C++) | Current Swift | Status | Notes / gaps |
|---|---|---|---|---|---|
| 1 | Difficulty screen: selection, stats, gauge, help, focus, back | `DGMenus.cpp:458-477` (`Ready`, `Choose`, `OnBack`, `FirstFocus`); `DGUI.cpp:451` `Stat`, `DGUI.cpp:452-453` `XPFor`/`LevelAt` | `Flow.swift:490-564`; `Progression.swift:29-64,140-141` | **FAITHFUL** | Was WRONG (hardcoded L1/"10"/hand limit); now data-driven. `Sel = progress.difficulty`, `L = LevelAt(TotalXP, Sel)`, gauge `Init(TotalXP, L, Sel)`, stats `AlcoholMax/LP/TrickCount/HandLimit` at row `L`, card check visibility `HitTestInvisible`(3)/`Hidden`(2), `HelpButton` → tutorial, `NoButton` → SE `CancelSelected` + title, `YesButton` → SE `DoorBell` + `NewGame(D)` + start. Dialog dim is a plain dim view; `WB_TutorialDialog` fade in/out (`.2 s`, `UDGTutorial::Tick1`) is omitted (SIMPLIFIED visual, disclosed). |
| 2 | Gauge math (`UDGGauge::Init`) | `DGMenus.cpp:428-434`; `DGUI.cpp:450-453` | `Progression.swift:27-37`; existing growth copy `MatchUI.swift:2192-2211` | **FAITHFUL** | `Mx = MAX_PLEVEL` (20 rows in `DT_PlayerLevelStatus.json`), `N = min(max(L,1), Mx-1)`, `Base = XPFor(N,Diff)`, `Next = XPFor(N+1,Diff)-Base`, `Have = clamp(XP-Base, 0, Next)`, percent `Next ? Have/Next : 1`. `MatchUI.udgGaugeInit` computes the identical formula (could call `progressionGauge` later; left untouched to keep the accepted loop unchanged). |
| 3 | `UDGProgress::MaxLevel/Stat/XPFor/LevelAt` tables | `DGUI.cpp:449-453`; `DT_PlayerLevelStatus.json` (rows 1..20, columns `XPToThisLevel`, `XPToThisLevelHard`, `AlcoholMax`, `TrickCount`, `HandLimit`, `LP`, `SoulCapacity`, `SoulVariety`) | `Rules.swift:199-205`; `Rules.swift:469-482` (`xp_for`, `level_at`); `GameData.swift:253` | **FAITHFUL (existing)** | All six used columns equal JSON (script audit §4 below). `SoulCapacity` / `SoulVariety` are unused in the original C++ as well (`rg` finds no use outside data parsing) — no rule invented. |
| 4 | Title: challenge button, badge, lock state | `DGMenus.cpp:144-177` (`Ready` 151-153, `Button_Challenge` 160-177), `191-193` (`FirstFocus`, `Tick1`) | `Flow.swift:404-486` (418-422, 467-477); `Progression.swift:68-114` | **FAITHFUL** (one disclosed DEVIATION, one SIMPLIFIED) | `Button_Challenge` hidden until `challengeUnlocked`; badge `HitTestInvisible` until first press; press → `challengeSeen = true`, `progress_save()`, hide badge; `Wins = ChallengeWins()` (`-1` when no `RunChallenge` snapshot → start challenge directly; else dialog). DEVIATION (pre-existing, not changed): original `UDGTitle::FirstFocus` (`DGMenus.cpp:189`) focuses `Button_NewGame` without a save, while `Flow.swift:448-450` keeps focus on `Button_Exit`; released-edition hidden buttons (`Overlay_Issue`, `Box_StreamGuide`, `Button_DeleteSaveGame`) remain title stand-in toasts (out of scope). SIMPLIFIED: `ChoiceDialogDim` is set when the dialog opens/closes (`tree.show("ChoiceDialogDim", true, 3)`) instead of per-frame `Asking.IsValid() && IsInViewport()` in `Tick1`; `WB_ChoiseSimple` opened as `WBTreeView(screen:)` without the 120 ms open delay. |
| 5 | Title `Button_NewGame` overwrite confirm | `DGMenus.cpp:158` (`HasSave()` → `Confirm(UI, SYS_05BTN_TTL_080)`), `UDGConfirm` `206-211` | `Flow.swift:452-461, 604-621` | **FAITHFUL** | Confirm uses `WB_Setting_Confirm` (`MessageText`, `YesButton`, `NoButton`), SE `Opendialog`; covers the title with an overlay view. FadeIn animation omitted (SIMPLIFIED visual). |
| 6 | `Button_Continue` / `bChallenge=false` / `Play(false)` | `DGMenus.cpp:159`; `DGUI.cpp:290-295`; `DGUI.cpp:490-496` | `Flow.swift:462-464, 568-583` | **FAITHFUL (existing flow, hook added)** | Clears `challengeRun`, `StopBGM(3)`, SE `me001`, `load_run(false)` with `native_new_game(dgProgress.difficulty)` fallback, then `startMatch(tutorial:false)`. Door-opening cutscene remains the disclosed native resume stand-in. |
| 7 | Challenge dialog (`WB_ChoiseSimple`) | `DGMenus.cpp:165-176` | `Flow.swift:643-682`; `Progression.swift:88-106` | **FAITHFUL** | Row 0 = `"{SYS_05BTN_TTL_010} {format(SYS_05BTN_TURN_010, Wins+1)}"`, row 1 = `SYS_05BTN_TTL_000`; dynamic `WB_ChoiseSimpleButton` rows in `ChoicePanel`, slot padding 8 top/bottom, `NavButton` sounds `ClickButton_Important`/`FocusButton`, focus row 0. Row 0 closes dialog + SE `DoorBell` + challenge run; row 1 closes dialog + confirm `SYS_05BTN_TTL_081`, Yes → `runChallenge = nil` + `progress_save()` + challenge run. `RunChallenge.Reset()` is a nil on the snapshot (`progressionResetChallengeRun`). |
| 8 | `UDGUI::Play(bChallenge)` / `NewChallenge` / `LoadRun(true)` | `DGUI.cpp:290-295`; `DGMatch.cpp:562` (`LoadRun`), `564` (`ChallengeWins`), `577` (`NewChallenge`) | `Progression.swift:82-86, 110-114`; `Flow.swift:588-601`; `Rules.swift:583-590, 614-628`; `Flow.swift:1601-1610` | **FAITHFUL** | `continueChallenge(reset:)`: `challengeRun = true`, optional reset, `StopBGM(3)` + SE `me001`, `progressionPlayChallenge(load: load_run(true), newChallenge: native_new_challenge)`. `startMatch` uses `load_run(true)` / `native_new_challenge()` when `challengeRun`, else `load_run(false)` / `native_new_game(difficultyChosen)`. Snapshot is the Swift `GameState` JSON (`dgProgress.runChallenge`) instead of raw `game_t` bytes (existing G06 design, disclosed). |
| 9 | `DG_SCREEN=challenge` debug entry | `DGUI.cpp:159-164` (`DGScreen=Challenge` → `D->NewChallenge()`) | `Flow.swift:198-204` | **FAITHFUL (debug)** | Sets `challengeRun = true` and starts the challenge match; pairs with existing `DG_*` seeds. |
| 10 | `AchieveEnding(N)` | `DGScript.cpp:769` | `Progression.swift:118-129`; `MatchUI.swift:2129-2131` | **PARTIAL** (API + ending 1 wired) | `progressionAchieveEnding(n)`: bits in `G.endings`/`G.endings_run`, `Progress.Endings.AddUnique`, `N >= 10` unlock, `sync_progress()`, `progress_save()`. Wired at the game-over branch (`AchieveEnding(1)`). No script op runtime in Swift yet — G04 calls the API for `CS_EVENT_010..` endings 10/11 (unlocks challenge). Ending scenes themselves are the existing native stand-in. |
| 11 | `AdvanceChallengeRounds(Count)` | `DGScript.cpp:777`; `DGRules.cpp:72-79` | `Progression.swift:131-135`; `Rules.swift:230-240` | **PARTIAL** (API only) | `progressionAdvanceChallengeRounds(n)` → `challenge_skip(n)` + `sync_progress()`. No script runtime caller yet (G04 hook); `Rules.challenge_skip` math was already FAITHFUL (costs 400/800, `wins + 1 + n <= 99`, resets `ch_round`/`ch_l4`). |
| 12 | Challenge rules / rounds / skips / reroll | `DGRules.cpp:55-79` (`fam_max_base`, `fam_table_level`, `final_win_next`, `skip_cost`, `challenge_can_skip`, `challenge_skip`), `258-266` (`game_new_challenge`), `292+` (`round_start`), `409-425` (`reroll_cost`), `853-880` (`level_can_advance/advance/won`) | `Rules.swift:208-240, 461-466, 683-717, 819-823, 1404-1432` | **FAITHFUL (existing, unchanged)** | Audited MATCH: `fam_max` + `ch_max` table, `fam_table_level` (1 / 2 / 3 by round ≤ 26 / ≤ 53, `ch_l4` override → 4), `final_win_next` 99 wins, challenge starts at level 5 / 300 coins / hard difficulty (`game_new(1)`), `level_can_advance` default branch `wins >= 99`. No rule math edited by G12. |
| 13 | BGM alcohol bands + search BGM | `DGMatch.cpp:65` (`MusicLevelNo`), `67-72` (`SearchMusic`), `74-81` (`Music`); `DA_GameLevel_01..05.json` `BattleBGMByAlcohol`, `SearchBGM` | `MatchUI.swift:410-439`; `GameData.swift:88-89, 331-350` | **FAITHFUL (existing, audited)** | `matchMusicLevelNo` = `challenge ? clamp(ch_l4 ? 4 : fam_table_level(), 1, 5) : level`; bands take the last `MinAlcohol <= highMusic` (`highMusic = max` ever reached); search BGM = level `SearchBGM` on win, `bgm160` on loss. Data table bands verified (L1: 0/7/14, etc.). No G12 edit needed. |
| 14 | Level / chapter progression (`level_can_advance/advance/won`) | `DGRules.cpp:853-880` | `Rules.swift:1404-1432`; `MatchUI.swift:454, 474-480` | **FAITHFUL (existing)** | L1 needs silver key, L2 gold key, L3 `level_approved` (script `ApproveLevelAdvance`, G04), L4 `wins >= 3`, challenge `wins >= 99`; `level_advance` resets wins/round and strips silver/gold at L3; `level_won` updates wins/round/fragment unlock. Match head advances before a round when `G.level < 4 && level_can_advance()` (mirrors `DGMatch.cpp:124`). Script `ApproveLevelAdvance` dispatch is still G04's hook (`level_approved`). |
| 15 | Reward / coin / deck / card unlock tables | `DGRules.cpp:115-140` (`apply_xp`, `xp_to_next`, `xp_span`), `244-256` (`game_new`, initial unlocked drinks), `333-361` (drink unlock transform), `396-404` (`setup_deck` / `deal_bottles`), `409-425` (`reroll_cost`), `742-750` (unlocked cards / special drinks), `DS_*` tables; `DA_GameLevel_0N.FamSkillItems`, `DA_MainGameRule` (`HardModifiers`, `DrinkDeckPatterns`), `DA_DeckTemplate00..03.json` | `Rules.swift:199-291` (tables), `293-330` (XP), `447-466` (`game_new`, `game_new_challenge`), `800-823` (deck/reroll), `958-...` (`victory_coins`), `1218+` (souls) | **FAITHFUL (existing, audited)** | `lv_xp`/`lv_xp_hard` XP curves, `fam_max` per-round alcohol caps, `reroll_base` 10/20/30/40/50, `fsk` skill-item weights/costs per level, `fc2..fc4` combos and `combo_pct`, `setup_deck` patterns 1S2W 45 / 2S1W 45 / 0S3W 5 / 3S0W 5, hard modifiers (`FamSkillsIgnoringFamAlcoholCondition` Astaquila, `FamSkillComboWeightMultipliers` ×2, `FamAlcoholMaxMultiplier` 1.5) all match JSON / original. `DA_DeckTemplate00..03.json` are legacy data not used by the original either (`setup_deck` uses `DrinkDeckPatterns`). `InitialUnlockedDrinks` (Hellmouth, Hellquila) and Astaquila unlock via fragment/goddess key match (`Rules.swift:144-150`, `game_new`, `level_won`). |
| 16 | Fam growth / game-over / retry (`Growth`, `WB_GameOver`, `WB_LevelUpOk`) | `DGMatch.cpp:506-528`; `150` (lives ≤ 0 → `CS_EVENT_020_00` → `CS_Battle_GameOver` → `Growth("",false,true)` → Title); `124` | `MatchUI.swift:2079-2186` (`matchEnd`), `2224-2500` (`growth`, `growthAfterXp`, `growthOkPressed`, `growthFinishOver`) | **FAITHFUL (existing) with disclosed gaps** | Growth skipped when `!bOver && run_xp <= 0` (matches 508); gauge `Init(X0, L0, diff)`; `apply_xp` before stats; `bOver` → `WB_Choise` with retry/new game; result 1 → `NewChallenge()` (challenge) or `NewGame(difficulty)` → Title (528). Gaps: `bOnly = bCut && G.challenge && Retry.IsEmpty()` hides `VerticalBox_67` (`DGMatch.cpp:508`) — not replicated; `RetryFrom*` (`DGScript.cpp:770-771`) / `SnapBattle`/`SnapSearch`/`SnapPrev` restores have no Swift caller (Search scene stand-in, G02/G03). Disclosed. |
| 17 | Souls data + accumulation | `DGRules.cpp:761-800` (`soul_available`), `829-851` (`soul_acquire`, `if G.soul_n[s] < 255`), `~1083+` `souls[]`; 54 `DA_Soul_*.json` | `Rules.swift:1218-1320` (`soul_ids`, rows, `soul_available`), `1379-1402` (`soul_acquire`); `Rules.swift:550-562` (`sync_progress` copies `soul_n` → `Progress.Souls`); `MatchUI.swift:808` | **FAITHFUL (existing, audited)** | All 54 JSON files match the Swift rows 1:1 (IDs, order == `soul_ids`, name/speech/accept/text/cost, 0 mismatches after Roman-numeral normalization); count cap 255 per soul (`DGRules.cpp:838` ↔ `Rules.swift:1386`); key souls are cost-free and do not spend a search; special/common gating incl. challenge branch (`soul_available`: challenge skips cost/spot but that is owned by accepted U17 rules; not modified). No separate `SoulCapacity`/`SoulVariety` cap exists in original C++ or Swift. |
| 18 | Tips / memos / paintings memo list | `DGMatch.cpp:545` (`sync_progress` adds `SYS_MEMO_%03d` for `I < 16`); `DGScript.cpp:834` (`MarkTipAcquired`, PaintingMemo → `SYS_DIALOGUE_FEMMEART_xx`); `DGMenus.cpp:643-649`; `DA_Tips.json` | `Rules.swift:566-571` (`sync_progress`), `GameData`/tips list (G06 screens) | **PARTIAL** | `sync_progress` is FAITHFUL to `DGMatch.cpp:545` (16 keys `SYS_MEMO_000..150`). `DA_Tips.json` contains 17 entries: 14 `MemoXXX` (`000,010,020,030,040,050,060,070,080,090,100,110,120,140`) + 3 `PaintingMemo01..03` (`SYS_DIALOGUE_FEMMEART_01..03`); keys `SYS_MEMO_130` and `SYS_MEMO_150` have no `DA_Tips.json` entry (same in original — original generates them from `G.memos` bits too). `MarkTipAcquired` dispatch, PaintingMemo list rule, and the memo viewer are G04/G06 work; not duplicated here. |
| 19 | Key items | `DA_KeyItem_*.json` (6 files); `DGRules.cpp:877`, `864-869`; `DGScript.cpp:995` | `Rules.swift:26, 144-150` (`K_SILVER/K_GOLD/K_FRAGMENT`, `D.ASTAQUILA`), `1417-1426` (`level_advance`/`level_won`) | **FAITHFUL (existing, audited)** | 6 key-item assets; progression effects (L1→L2 silver, L2→L3 gold, L3 win returns keys, fragment unlock Astaquila, keys_ever) match original. |
| 20 | Endings table (0..10) | `AchieveEnding` `DGScript.cpp:769`; scripts `AchieveEnding 1, 2, 10, 11`; `Sync` copies endings 0..10 into `Progress.Endings` | `Rules.swift:563-565`; `Progression.swift:120-129` | **PARTIAL** | Endings 0..10 bits + `Progress.Endings` exist and are faithful; script-driven ending scenes are G04/G05 stand-ins. Ending IDs ≥ 10 unlock the challenge via `progressionAchieveEnding` (documented hook). |

Legend note: "PARTIAL" rows are features whose data/rules exist and whose API/hook is added, but whose runtime
trigger belongs to another unit's accepted scope (script runtime G04, endings G05, persistence/meta screens G06).
No rule is invented for those.

---

## 3. Files changed

| File | Lines | Change |
|---|---|---|
| `Sources/Progression.swift` | 1-141 (new) | Additive G12 module: `ProgressionGaugeModel` + `progressionGauge` (29-37); `ProgressionDifficultyPreview` + `progressionDifficultyPreview` (41-61); `progressionDifficultyFocusCard` (64); `progressionChallengeUnlocked` (68), `progressionChallengeSeen` (70), `progressionMarkChallengeSeen` (73-76), `progressionChallengeBadgeVisible` (79), `progressionChallengeWins` (82-86), `progressionChallengeContinueLabel` (90-94), `progressionChallengeNewGameLabel` (97), `progressionChallengeOverwriteMessage` (100), `progressionResetChallengeRun` (103-106), `progressionPlayChallenge` (110-114), `progressionAchieveEnding` (120-129), `progressionAdvanceChallengeRounds` (132-135), `progressionDifficultyHelpTitle/Body` (140-141). |
| `Sources/Flow.swift` | 138 | `StageVC.challengeRun = false` (`UDGUI::bChallenge`). |
| `Sources/Flow.swift` | 198-204 | `DG_SCREEN=challenge` debug case → `challengeRun = true`, start challenge run. |
| `Sources/Flow.swift` | 416-422 | Title: challenge button/badge/dim visibility from progress. |
| `Sources/Flow.swift` | 451-477 | Title: `Button_NewGame` save confirm (`SYS_05BTN_TTL_080`); `Button_Continue` → `continueRun`; `Button_Challenge` handler (mark seen, hide badge, start or choice dialog). |
| `Sources/Flow.swift` | 490-564 | Difficulty screen rewritten data-driven (preview stats, gauge, checks, focus, HelpButton tutorial, `YesButton` clears `challengeRun` + `NewGame`). `DG_DEBUG` frame logging block preserved (536-545). |
| `Sources/Flow.swift` | 566-583 | `continueRun()` (`bChallenge=false`, `load_run(false)` fallback `NewGame(progress.difficulty)`); clarified comments. |
| `Sources/Flow.swift` | 585-601 | New `continueChallenge(reset:)` using `progressionResetChallengeRun` / `progressionPlayChallenge` / `load_run(true)` / `native_new_challenge`. |
| `Sources/Flow.swift` | 603-621 | New `confirmDialog(message:onAnswer:)` (`WB_Setting_Confirm`, SE `Opendialog`). |
| `Sources/Flow.swift` | 623-638 | New `showTutorialDialog(title:body:)` (`WB_TutorialDialog`, SE `OpenInfoPanel`, `OkButton` closes). |
| `Sources/Flow.swift` | 640-682 | New `showChallengeChoice(wins:on:)` (`WB_ChoiseSimple` + two dynamic `WB_ChoiseSimpleButton` rows, sounds, focus, confirm `SYS_05BTN_TTL_081`). |
| `Sources/Flow.swift` | 1601-1610 | `startMatch`: `if challengeRun { load_run(true) else native_new_challenge() } else { load_run(false) else native_new_game(difficultyChosen) }`. |
| `Sources/MatchUI.swift` | 2129-2131 | Game-over ending-1 inline bit update replaced with `progressionAchieveEnding(1)` + `save_run()` (`AchieveEnding(1)`, `DGScript.cpp:769`). |
| `G12_PROGRESSION_MECHANICS.md` | this file | Report. |

Untouched (verified): `Rules.swift`, `GameData.swift`, `AudioEngine.swift`, `WBView.swift`, `SettingsUI.swift`,
all `Resources/` / `Resources/wb/` data, original C++ reference. No `task*.txt` / `fuction.txt` / `overall.txt` /
`set-progress.sh` exists in or was written from this workspace copy.

---

## 4. Data audits (original JSON vs Swift)

Scripts/results were run from `%TEMP%\opencode\` (`g12_audit.py`, `g12_souls.py`, `g12_data1.py`,
`g12_scripts.py`), reading `C:\agent-kit\Resources` and `reference\reflux-player\...`.

| Check | Result |
|---|---|
| `DT_PlayerLevelStatus.json` columns `XPToThisLevel`, `XPToThisLevelHard`, `AlcoholMax`, `TrickCount`, `HandLimit`, `LP` vs `Rules.swift:200-205` | **MATCH** for all 20 rows / 6 columns. `SoulCapacity`, `SoulVariety` present in JSON, unused by original C++ and Swift. |
| `DA_GameLevel_01..05.json`: `FamSkillItems` weight/scaling/cost vs `fs1..fs5`; `FamAlcoholMax` per round vs `fam_max`; `Rounds` = 3; `AdvanceCondition` keys; `BattleBGMByAlcohol`; `SearchBGM`; `RerollCostBaseOverride` = 0 | **MATCH** (fs1-fs5, fam_max, reroll_base, bands). Level 1 advance requires Silver Key, round caps 6/12/18, BGM `bgm020-1` (0), `bgm020-2` (7), `bgm020-4` (14). |
| `DA_MainGameRule.json`: `DrinkDeckPatterns` (1S2W/45, 2S1W/45, 0S3W/5, 3S0W/5), `InitialAlcoholMax` 14, `InitialUnlockedDrinks` Hellmouth/Hellquila, `HardModifiers` (Astaquila ignores alcohol condition, ×2 combo weight, `FamAlcoholMaxMultiplier` 1.5), `EscapeSpecialSouls` | **MATCH** with `Rules.swift` / `GameData.swift` / `setup_deck`. |
| `DA_DeckTemplate00..03.json` | Present in data (3+3 / 4+2 / 5+1 / 6 strong+weak) but not referenced by original `setup_deck` (`DGRules.cpp:396` hardcodes `DrinkDeckPatterns`); Swift matches the original. |
| `DA_Soul_*.json` (54) vs `Rules.swift:1218+` rows | **MATCH**: 54/54 file mapping, order == `soul_ids`, `0` mismatches of name / speech / accept / text / cost fields. |
| `DA_Tips.json` | 17 entries (14 `MemoXXX` + 3 `PaintingMemo01..03`); `sync_progress` generates 16 `SYS_MEMO_%03d` keys exactly as `DGMatch.cpp:545`. |
| `Help.json` | `HELP_060_TITLE` = "LEVEL" and `HELP_060_TEXT` present (used by difficulty HelpButton). |
| `UI.json` labels | `SYS_05BTN_TTL_080` (new-game overwrite), `SYS_05BTN_TTL_081` (challenge overwrite), `SYS_05BTN_TTL_010`, `SYS_05BTN_TTL_000`, `SYS_05BTN_TURN_010`, `SYS_05BTN_MNU_030` verified present. |
| `Scripts.json` progression commands | `AchieveEnding` values 1, 2, 10, 11; `AdvanceChallengeRounds` 5 / 10; `RetryFrom*`; `ShowGrowthScreen*`; `ApproveLevelAdvance`; `KeyItem*` — counts recorded in `g12_scripts.out`. |
| `DA_KeyItem_*.json` | 6 files (`GoddessFragment`, `Gold`, `Silver`, + 3 others); IDs/effects match `Rules.swift` constants. |

---

## 5. Static checks (Windows RDP, actual output)

No Swift compiler is available on this host; the checks below are static only.

1. **Balance + duplicate-symbol check** — `python -X utf8 %TEMP%\opencode\g12_check.py`
   (`g12_check_final.out`):
   - `BALANCED Sources/Progression.swift lines 141`; **`ALL BALANCED`** for all `Sources/*.swift`.
   - Cross-file top-level duplicate names: only the six pre-existing shader names (`FrameU`, `LightU`,
     `ObjectU`, `PostU`, `VIn`, `VOut` in `BarShaders.swift`/`SearchShaders.swift`). No G12 symbol occurs in
     more than one file or twice in a file; 361 top-level declarations scanned; every `progression*` symbol
     appears exactly once in `Progression.swift`.
2. **Data audit re-run** — `python -X utf8 %TEMP%\opencode\g12_audit.py`: all level columns `MATCH=True`,
   `fs1..fs5 MATCH=True`, deck/main-rule/tips/key-item sections complete (see §4).
3. **Souls audit re-run** — `python -X utf8 %TEMP%\opencode\g12_souls.py`: `mismatches of
   name/speech/accept/text/cost: 0` (54 souls).
4. **Manual re-read of edited regions** — `Sources/Flow.swift` 120-260, 404-693, 1598-1693 and
   `Sources/MatchUI.swift` 2079-2215, 2224-2510 checked after the final edit (`ic.visOverride = visible ? 3 : 2`
   per `HitTestInvisible`/`Hidden`); API signatures used (`WBTreeView.setText/setProp/find/button(named:)/button(in:named:)/show/focus/onClick/relayout`,
   `WBNodeView.addDynamicChild`, `soundClick/soundFocus`, `WBStore.component/screen`, `TextDB.shared.text/format`,
   `uiT`, `WBNode.slot`) verified against `WBView.swift`, `WB.swift`, `Localization.swift`.
5. **Untouched-files check** — `Get-ChildItem` mtime scan: only `Sources/Flow.swift`,
   `Sources/MatchUI.swift`, new `Sources/Progression.swift`, and this report differ from the snapshot time;
   no task/progress files present or written.

**PENDING MAC (not run here):** `xcrun swiftc -parse Sources/*.swift`, `sh build.sh simulator` compile,
simulator run. Known risky spots for the Mac compile: Swift type inference on `tree.find`/`setText` closures in
`Flow.swift:490-564, 605-682` (uses only signatures already exercised elsewhere in the file), and
`Progression.swift:83-85` `try? JSONDecoder().decode(GameState.self, from: d)`. A clean `swiftc -parse` must be
recorded on the Mac host before acceptance.

---

## 6. PENDING MAC verification (test cases)

All cases below are **PENDING MAC** (simulator/device); none were run on Windows. `DG_*` env vars are the
existing deterministic hooks (`DG_DEBUG`, `DG_FAST`, `DG_OK`, `DG_XP`, `DG_LEVEL`, `DG_WINS`, `DG_COINS`,
`DG_LIVES`, `DG_RUN_XP`, `DG_SCREEN`).

### Difficulty screen (`Button_NewGame` with no save → `WB_DifficultySelect`)
- D1: Fresh progress (XP 0): `Card_Normal` selected/focused, `Text_CurrentLevel` 1, `Text_MaxLevel` 20,
  `Text_AlcoholMax` 15, `Text_LP` 0, `Text_InitialHandCount` 0, `Text_HandLimit` 2, gauge `0 / 30` (Next = 30, 0%).
- D2: `DG_XP=100` (or progress with xp 100): Normal `LevelAt(100,0)` = 4 (30+33+37 = 100), stats row 4 = alc 18,
  trick 0, hand 3, LP 1; gauge `Have = 0`, `Next = 41`.
- D3: Click `Card_Hard`: check image on Hard only, focus moves to `Card_Hard`; `LevelAt(100,1)` = 3
  (hard cumulative 33 / 71 / 115 → `XPFor(4,1) = 115 > 100`), row 3 stats: `Text_AlcoholMax` 17, `Text_LP` 1,
  `Text_InitialHandCount` 0, `Text_HandLimit` 3; gauge `Text_CurrentXP` 29, `Text_NextXP` 44
  (percent 29/44). Click `Card_Normal`: back to Normal values (level 4, alc 18, LP 1, hand 0/3, gauge 0/41).
- D4: `DG_XP` at each threshold (e.g. 0, 29, 30, 62, 99, 100): level & gauge `Have/Next` and percent match
  `XPFor`/`LevelAt` (`DG_DEBUG` log shows frames; visual check of `Text_CurrentXP/Text_NextXP/Text_CurrentLevel/Text_MaxLevel`
  and progress-bar fill).
- D5: Click gauge `HelpButton`: `WB_TutorialDialog` opens with title "LEVEL" and `HELP_060_TEXT`, SE
  `OpenInfoPanel`; `OkButton` closes it; focus on OkButton. (Fade animation intentionally absent — note visually.)
- D6: `NoButton` → SE `CancelSelected`, back to title; `YesButton` → SE `DoorBell`, starts Normal/Hard run per
  selection (`DG_DEBUG`/`DG_LOG` shows `NewGame diff=N`), `challengeRun` false (normal run).
- D7: Existing growth gauge (`WB_GameOver`) shows the same formula for `(xp, p_level, difficulty)`.

### BGM alcohol bands + challenge band
- B1: Levels 1–5 normal match at `DG_COINS`/alcohol: raise a combatant's alcohol across each
  `BattleBGMByAlcohol.MinAlcohol` threshold (L1 0/7/14; verify all five `DA_GameLevel_0N.json`) → BGM switches
  to `bgm020-1` / `bgm020-2` / `bgm020-4` style cues (level-specific), never regressing when alcohol drops
  (`HighMusic` monotonic); `SearchMusic` after a win plays level `SearchBGM`, after loss `bgm160`.
- B2: Challenge rounds 1–26 use level 1 bands, 27–53 level 2, 54+ level 3; `ch_l4` round uses level 4 bands
  (logs `Match: BGM` / `MusicOf`), clamp 1..5.

### Challenge unlock / title / dialog
- C1: Fresh save: `Button_Challenge` hidden, `ChallengeNewBadge` hidden. Set progress `challengeUnlocked = true`
  (or call `progressionAchieveEnding(10)` through a debug/script path): `Button_Challenge` visible and badge
  visible (`HitTestInvisible`); restart app → persisted.
- C2: Press `Button_Challenge` with no `runChallenge`: SE `ClickButton_Important`, badge hides immediately and
  stays hidden after restart (`challengeSeen` saved, `progress_save`), starts a challenge match (`DG_LOG`
  challenge state: level 5, coins 300, `challenge=true`, hard difficulty, progress `level_at(totalXP, 1)`).
- C3: Finish ≥ 1 challenge round, return to title (`onExitToTitle`/save), press `Button_Challenge`:
  `WB_ChoiseSimple` dialog opens with row 0 `"Continue Round <wins+1>"` (format `SYS_05BTN_TTL_010` +
  `SYS_05BTN_TURN_010`) and row 1 `"New Game"`; focus row 0; SE on focus `FocusButton`, on click
  `ClickButton_Important`; title dim visible while open.
- C4: Row 0: dialog closes, SE `DoorBell`, challenge resumes at the saved challenge round (`loaded` path,
  wins preserved).
- C5: Row 1: dialog closes, `WB_Setting_Confirm` with `SYS_05BTN_TTL_081`; `NoButton` returns without changes;
  `YesButton` resets `runChallenge` (snapshot nil) and starts a fresh challenge (Round 1, 0 wins, 300 coins,
  level 5).
- C6: Title `Button_NewGame` with an existing save → `SYS_05BTN_TTL_080` confirm; `No` stays on title, `Yes` →
  difficulty screen; without save → difficulty directly.
- C7: Title `Button_Continue`: normal run loads with `challenge=false` even if `challengeRun` was set earlier;
  challenge run under way is untouched in `RunChallenge`.
- C8: `DG_SCREEN=challenge`: boots straight into a fresh challenge run (level 5, 300 coins, 99-round target),
  `challengeSeen` saved.
- C9: Challenge rules: `challenge_skip(5)` costs 400 coins (requires coins ≥ 400 and `wins + 1 + 5 <= 99`,
  i.e. wins ≤ 93); `challenge_skip(10)` costs 800 coins and requires `wins + 1 + 10 <= 99` (wins ≤ 88); at 89
  wins a 10-skip is rejected, at 94 wins a 5-skip is rejected; round counter `level_wins + 1`, `ch_round = 0`,
  `ch_l4 = false` after skip; rejected skips change nothing. Reroll cost in challenge after round 10 = 60 ×
  rerolls (× `cu_mult`). (Hooks via script runtime pending G04; can be driven through unit/debug calls.)
- C10: 99th win → `final_win_next()`/`level_can_advance()` true → challenge complete path.
- C11: Game over with ending 1: `progressionAchieveEnding(1)` adds ending 1, `save_run()`; `DG_LOG` shows
  `Match: game over ending=1`; after growth, challenge → `native_new_challenge()`, normal → `native_new_game(difficulty)`.
- C12: Ending 10 (`progressionAchieveEnding(10)` via hook) sets `challengeUnlocked` and persists; ending 11 same.

### Growth / XP / souls / progression
- G1: Normal and Hard runs: `apply_xp` levels up per `DT_PlayerLevelStatus` columns; growth gauge and
  `WB_GameOver_StatusUp` rows refill (level cap 20); `run_xp <= 0` non-over growth skipped.
- G2: Growth `bOver=false` → `WB_LevelUpOk`; Over → `WB_Choise`, result 1 → new run + title, result 2 (retry)
  → existing retry paths unchanged.
- G3: Souls: acquiring a special soul (Golden/Silver) costs no search and does not decrement searches; common
  soul count cap 255; `sync_progress` copies counts into `dgProgress.souls`.
- G4: Tips: collecting memos 0..15 adds `SYS_MEMO_000..150` keys to `dgProgress.tips` once each.

---

## 7. Unknowns, disclosures and out-of-scope items

- **Windows host:** no `xcrun simctl`/Xcode; every runtime check in §6 is PENDING MAC. Static checks (§5) are
  real and passed; no test output is fabricated.
- **Title stand-ins not changed (DEVIATION, pre-existing):** `Button_Issue`, `Button_StreamGuide`,
  `Button_DeleteSaveGame` remain toasts (original `Ready` hides them; release edition hides them too); title
  initial focus without a save stays on `Button_Exit` vs original `Button_NewGame`; title BGM/cutscene line
  playback remains the existing native stand-in. Out of G12 scope (no behaviour change requested there).
- **Animation simplifications:** `UDGConfirm`/`UDGTutorial` `FadeIn` and `UDGTutorial` opacity fade (`.2 s`)
  are not animated; `WB_ChoiseSimple` has no 120 ms open delay; `ChoiceDialogDim` is toggled on open/close
  instead of `Tick1` viewport polling.
- **Challenge choice dialog layout:** driven via `WBTreeView(screen:)` + `addDynamicChild(node)` on
  `ChoicePanel` with `WB_ChoiseSimpleButton` component; on-device visual padding/scroll verification pending Mac.
- **Endings:** only ending 1 is wired to a real branch (game-over). Endings 0, 2, 10, 11 rely on the script
  runtime (G04) / ending scenes (G05) calling `progressionAchieveEnding(n)`. Until then `challengeUnlocked`
  can only be turned on through the API/debug/progress data; no fake ending trigger was invented.
- **`AdvanceChallengeRounds`** (`DGScript.cpp:777`): Swift script runtime has no dispatch for it yet; the API
  `progressionAdvanceChallengeRounds(n)` and accepted `Rules.challenge_skip` exist. `RetryFrom*`,
  `ShowGrowthScreenLeftOnly`, `ApproveLevelAdvance`, `MarkTipAcquired` script ops and the Search scene
  stand-in remain with G02/G03/G04. `bOnly`/`VerticalBox_67` and snapshot restores (`SnapBattle`/`SnapSearch`/
  `SnapPrev`) are not replicated.
- **Persistence format:** `Run`/`RunChallenge` are `GameState` JSON blobs inside `DGProgressData` (existing
  design), not raw `game_t` bytes; `RunChallenge.Reset()` = `runChallenge = nil` and `TTA` semantics of
  `TArray::Reset` (empty) match. Backward compatibility with pre-`fam_won` saves (`DGMatch.cpp:562`) is not
  applicable to the JSON format.
- **`GameData`/`Rules` unused JSON columns:** `SoulCapacity`, `SoulVariety`, `DA_DeckTemplate00..03.json` are
  unused by the original too; no rule was invented for them. **UNKNOWN/PENDING EVIDENCE:** none of the G12
  mechanics required a number not present in original C++/JSON.
- **Memos/Tips:** `DA_Tips.json` lists 14 `MemoXXX` + 3 `PaintingMemoXX` while `sync_progress` generates 16
  `SYS_MEMO_%03d` keys (`000..150`); `SYS_MEMO_130`/`150` have no `DA_Tips.json` sheet entry in the shipped data
  (original behaves identically). Memo viewer and PaintingMemo list rule are G06/G04.
- **Reward/Rules ownership:** accepted U17 rule math (`Rules.swift`) was not modified; `audio`/BGM selection
  is G01-facing but the audit found `MatchUI.swift:410-439` already faithful, so no duplicate audio code was
  added.

---

## 8. Hooks for other units

- **G04 (script runtime):** call `progressionAdvanceChallengeRounds(count)` for `AdvanceChallengeRounds` and
  `progressionAchieveEnding(id)` for every `AchieveEnding` op (IDs 1, 2, 10, 11 in `Scripts.json`). Set
  `G.level_approved = true` for `ApproveLevelAdvance` (existing field). `MarkTipAcquired` handling remains
  original-faithful in `DGScript.cpp:834` (G04/G06).
- **G05 (endings):** ending scenes 10/11 call `progressionAchieveEnding(10/11)` → `dgProgress.challengeUnlocked = true`
  + save; title `showTitle()` reads it next time.
- **G06 (save/meta screens):** persistent fields `DGProgressData.challengeUnlocked`, `challengeSeen`,
  `runChallenge`, `endings`, `tips`, `totalXP`; `progress_save()`/`sync_progress()`/`save_run()`/`load_run(_:)`;
  `native_new_game(_:)`, `native_new_challenge()`; `Rules.swift:550-628`. Title/difficulty screens consume
  only these APIs.
- **G01 (audio):** BGM band logic stays in `MatchUI.swift:410-439`; title/difficulty use `playBGM("bgm010")`,
  SE `Opendialog`, `CancelSelected`, `DoorBell`, `OpenInfoPanel`, `ClickButton_Important`, `FocusButton`,
  `me001` — all via `AudioEngine.shared`.
- **G07 (match/asset residue):** G12 did not touch match rule logic or `rule_change()==false` paths; only the
  ending-1 state call (`MatchUI.swift:2130`) replaced inline bit writes with the same bits plus `Progress.Endings`.

---

## 9. Scope boundary confirmation

- G12 only; no task/queue/progress files edited, no `set-progress.sh` calls, no task4 counting, no assignment of
  units to other agents.
- No network, GitHub, upload, downloads, or secrets.
- Report path: `C:\agent-kit\G12_PROGRESSION_MECHANICS.md`.
