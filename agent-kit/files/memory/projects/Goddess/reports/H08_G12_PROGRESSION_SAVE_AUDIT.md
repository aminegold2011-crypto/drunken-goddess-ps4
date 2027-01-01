# H08 — G12 progression: save persistence + mechanics audit after G06

- **Task:** H08 (overall-fidelity follow-up; **NOT** a G package, **NOT** in the v1.2 20-unit / F ledger, never counted in task4).
- **Owner:** agent-8 (G12 owner).
- **Base:** canonical `ccb606a` (G01–G14 merged except G03); workspace `Sources/` was refreshed to this base before the audit.
- **Editable scope:** `Sources/Rules.swift` (progression/save/load/restore functions only) and `Sources/Progression.swift`.
  Read-only (exact patch proposals only, not applied): `SaveSystem.swift`, `Flow.swift`, `MatchUI.swift`, `FrontEnd.swift`, `EventScene.swift`, G05/G06 UI files, `EndingScene.swift`, `TrickListUI.swift`, `TipsUI.swift`, `PlatformLifecycle.swift`.
- **Verification status:** source edit applied (1 line); static checks **PASS**; `xcrun swiftc -parse`, type-check, synthesized-`encode` compile confirmation, simulator and device E2E are **PENDING MAC** (Windows host has no Swift/Xcode/UIKit/simulator).

---

## 1. Editable-scope changes (applied)

### 1.1 Fixed defect: fresh-profile coins default was 100 instead of 0

- **File:line:** `Sources/Rules.swift:491` (`DGProgressData`)
- **Change:** `var coins = 100` -> `var coins = 0`
- **Why (evidence):**
  - Original `UDGProgress::Coins = 0` at `reference/reflux-player/Player/Source/DrunkenGoddess/DGUI.h:46`.
  - `DGProgressData` is the native stand-in for `UDGProgress` (`Rules.swift:484-486`); every missing-key fallback in `init(from:)` (`Rules.swift:511-528`) and the memberwise default used by `DGProgressData()` (`Rules.swift:505`) must equal the original UDGProgress default, otherwise a fresh profile (or an older/partial JSON without `coins`) displays 100 coins on the Difficulty screen (`UDGCoin::Ready` reads `Progress->Coins`, `DGMenus.cpp:435`; Swift `FrontEnd.swift:360-363` reads `dgProgress.coins`) even though `bStarted == false` and there is no save.
  - Gameplay new-game coins are unaffected: `game_new` sets `G.coins = 100` (`Rules.swift:451`; `DGRules.cpp:248`), and `native_new_game` uses `G.coins = max(100, max(was.coins, dgProgress.coins))` (`Rules.swift:635`; `DGMatch.cpp:574`).
- **Scope of fix:** this was the only mismatch among the 17 `DGProgressData` fields vs `UDGProgress` (`DGUI.h:42-60`). No other in-scope defect was found; `Sources/Progression.swift` is unchanged.

Resulting `DGProgressData` declaration (`Rules.swift:486-530`):

```swift
struct DGProgressData: Codable {
    var bStarted = false
    var difficulty = 0
    var level = 1
    var totalXP = 0
    var coins = 0          // H08 fix (was 100); DGUI.h:46 Coins = 0
    var gameLevel = 1
    var round = 1
    var challengeUnlocked = false
    var challengeSeen = false
    var seenRanks: [Int: Int] = [:]
    var firstHelp = false
    var tips: [String] = []
    var readTips: [String] = []
    var souls: [String] = []
    var endings: [Int] = []
    var run: Data? = nil
    var runChallenge: Data? = nil
    init() {}
    init(from decoder: Decoder) throws { ... }   // :509-529, no encode(to:)
}
```

---

## 2. Save persistence audit — `DGProgressData` (17/17 fields)

- **Storage:** `UserDefaults.standard` key `dg.progress.v12` (`Rules.swift:532`), JSON `Data`; native stand-in for the original `USaveGame` slot `"Progress"` (`DGUI.cpp:454-455`). Disclosed deviation: Swift stores JSON, original stores UE SaveGame binary.
- **Decode:** custom `init(from:)` (`Rules.swift:509-529`) uses `try c.decodeIfPresent(T.self, forKey: .field) ?? d.field` for every non-optional field (default from a fresh `DGProgressData()`), and plain `decodeIfPresent` for the two optional snapshot fields `run`/`runChallenge`.
  - Tolerant of **missing or JSON-null** keys (falls back to the default).
  - **Not** tolerant of wrong-typed values: a type mismatch or malformed JSON throws; `progress_load` (`Rules.swift:541`) uses `try?`, so the whole profile keeps defaults (`dgProgress` initialized at `Rules.swift:531`). No partial merge on a corrupt blob.
- **Encode symmetry:** there is no explicit `encode(to:)` and no explicit `CodingKeys` in `Rules.swift` (`h08_check.py` confirms). For a `Codable` struct with a custom `init(from:)`, the Swift compiler still synthesizes `CodingKeys` (all stored properties) and `encode(to:)` (all 17 stored properties; optionals via `encodeIfPresent`), so encode/decode key sets are symmetric. **Compile confirmation is PENDING MAC** (Windows has no `swiftc`).
- **Serialization:** every encoded value type is `Bool`, `Int`, `[Int: Int]`, `[String]`, `[Int]` or `Data?`; all are JSON-encodable. `seenRanks` is an `Int`-keyed dictionary: Foundation's JSON representation is an implementation detail, and decode is its symmetric inverse (runtime round-trip check in the Mac checklist).

### Field table (source of truth: `Rules.swift:486-530`; original: `DGUI.h:42-60`)

| # | Swift property (`Rules.swift`) | Type | Decoded with | Decode default (missing/null key) | Original `UDGProgress` (`DGUI.h`) | Encoded in synthesized `encode(to:)` | Notes |
|---|---|---|---|---|---|---|---|
| 1 | `bStarted` (`:487`) | `Bool` | `decodeIfPresent(Bool.self, .bStarted) ?? d.bStarted` (`:512`) | `false` | `bool bStarted = false` (`:42`) | Yes | `progress_has_save()` = this (`Rules.swift:555`; `DGUI.h:126 HasSave()`). Set `true` only by `save_run()` (`:604`), not by title-screen lifecycle save (`PlatformLifecycle.swift:233-239`). |
| 2 | `difficulty` (`:488`) | `Int` | `decodeIfPresent(Int.self, .difficulty) ?? d.difficulty` (`:513`) | `0` | `int32 Difficulty = 0` (`:43`) | Yes | Synced from `G.difficulty` (`:584`); copied to new game (`:632` sets via `game_new`). Difficulty preview `Sel` starts here (`FrontEnd.swift:1170`; `DGMenus.cpp:461`). |
| 3 | `level` (`:489`) | `Int` | `decodeIfPresent(Int.self, .level) ?? d.level` (`:514`) | `1` | `int32 Level = 1` (`:44`) | Yes | Synced from `G.p_level` (`:579`). |
| 4 | `totalXP` (`:490`) | `Int` | `decodeIfPresent(Int.self, .totalXP) ?? d.totalXP` (`:515`) | `0` | `int32 TotalXP = 0` (`:45`) | Yes | Synced from `G.xp` (`:580`); feeds difficulty preview/LevelAt and NewChallenge (`:654`) / NewGame (`:634`). |
| 5 | `coins` (`:491`) | `Int` | `decodeIfPresent(Int.self, .coins) ?? d.coins` (`:516`) | **`0` (fixed by H08; was `100`)** | `int32 Coins = 0` (`:46`) | Yes | Synced from `G.coins` (`:581`). Fresh `DifficultyController.ready` (`FrontEnd.swift:363`; `DGMenus.cpp:435`) shows 0. |
| 6 | `gameLevel` (`:492`) | `Int` | `decodeIfPresent(Int.self, .gameLevel) ?? d.gameLevel` (`:517`) | `1` | `int32 GameLevel = 1` (`:47`) | Yes | Synced from `G.level` (`:582`); HUD round/level label. |
| 7 | `round` (`:493`) | `Int` | `decodeIfPresent(Int.self, .round) ?? d.round` (`:518`) | `1` | `int32 Round = 1` (`:48`) | Yes | Synced from `G.round` (`:583`). |
| 8 | `challengeUnlocked` (`:494`) | `Bool` | `decodeIfPresent(Bool.self, .challengeUnlocked) ?? d.challengeUnlocked` (`:519`) | `false` | `bool bChallengeUnlocked = false` (`:49`) | Yes | Set `true` by `progressionAchieveEnding` for `n >= 10` (`Progression.swift:126`; `EventScene.swift:767`). Gates title `Button_Challenge` (`FrontEnd.swift:867`; `DGMenus.cpp:151`). |
| 9 | `challengeSeen` (`:495`) | `Bool` | `decodeIfPresent(Bool.self, .challengeSeen) ?? d.challengeSeen` (`:520`) | `false` | `bool bChallengeSeen = false` (`:50`) | Yes | Set `true` on challenge press (`FrontEnd.swift:869-871`; `Progression.swift:74-75`; `DGMenus.cpp:163`) and in `native_new_challenge` (`Rules.swift:661`). Controls `ChallengeNewBadge`. |
| 10 | `seenRanks` (`:496`) | `[Int: Int]` | `decodeIfPresent([Int: Int].self, .seenRanks) ?? d.seenRanks` (`:521`) | `[:]` | `TMap<int32,int32> SeenRanks` (`:51`) | Yes | Keys 1..10 = ranks looked at; key 100 = `KnownAll` count (`TrickListUI.swift:41-42,153-155`; `DGMenus.cpp:555,601`). `Int`-keyed dictionary round-trips through JSONEncoder/JSONDecoder (runtime confirmation PENDING MAC). |
| 11 | `firstHelp` (`:497`) | `Bool` | `decodeIfPresent(Bool.self, .firstHelp) ?? d.firstHelp` (`:522`) | `false` | `bool bFirstHelp = false` (`:53`) | Yes | Set `true` + saved before HELP_000 tutorial (`MatchUI.swift:1079-1088`; `DGMatch.cpp:215`). |
| 12 | `tips` (`:498`) | `[String]` | `decodeIfPresent([String].self, .tips) ?? d.tips` (`:523`) | `[]` | `TArray<FString> Tips` (`:54`) | Yes | Written by `sync_progress` memos (`Rules.swift:594-598`; `DGMatch.cpp:545`), `MarkTipAcquired` is a read-only gap in `EventScene.swift:856` (see §5.1), `FemmeTrick` gap in `MatchUI.swift:2851-2867` (see §5.2). Read by `TipAcquired` predicate (`ScriptRuntime.swift:484-492`; `DGScript.cpp:267`). |
| 13 | `readTips` (`:499`) | `[String]` | `decodeIfPresent([String].self, .readTips) ?? d.readTips` (`:524`) | `[]` | `TArray<FString> ReadTips` (`:55`) | Yes | Appended on note open (`TipsUI.swift:219-225`; `DGMenus.cpp:649`). Swift persists immediately; original adds in memory and persists on the next Save (harmless superset). |
| 14 | `souls` (`:500`) | `[String]` | `decodeIfPresent([String].self, .souls) ?? d.souls` (`:525`) | `[]` | `TArray<FString> Souls` (`:56`) | Yes | Rebuilt in `sync_progress` from `G.soul_n` using `soul_ids` (`Rules.swift:585-589`; `DGMatch.cpp:544`). |
| 15 | `endings` (`:501`) | `[Int]` | `decodeIfPresent([Int].self, .endings) ?? d.endings` (`:526`) | `[]` | `TArray<int32> Endings` (`:57`) | Yes | Appended by `progressionAchieveEnding` (`Progression.swift:125`; `DGScript.cpp:769`), `EventScene.swift:766`, and `sync_progress` bits 0..<11 (`Rules.swift:590-593`). OR'd back into `G.endings` on `load_run` (`:617`), `native_new_game` (`:646`), `native_new_challenge` (`:660`); gallery reads it (`EndingScene.swift:110,118`). |
| 16 | `run` (`:502`) | `Data?` | `decodeIfPresent(Data.self, .run)` (`:527`) | `nil` | `TArray<uint8> Run` (`:59`) | Yes (`encodeIfPresent`; omitted when nil) | JSON-encoded `GameState` snapshot of the running non-challenge game (native stand-in for raw `game_t` bytes). Written by `save_run` when `!G.challenge` (`:606`). Read by `load_run(false)` (`:614`), `native_new_game` `had` (`:631`), `progressionChallengeWins` only reads `runChallenge`. |
| 17 | `runChallenge` (`:503`) | `Data?` | `decodeIfPresent(Data.self, .runChallenge)` (`:528`) | `nil` | `TArray<uint8> RunChallenge` (`:60`) | Yes (`encodeIfPresent`; omitted when nil) | JSON-encoded `GameState` snapshot of the active challenge run. Written by `save_run` when `G.challenge` (`:606`); read by `load_run(true)` (`:614-615`), `progressionChallengeWins` (`Progression.swift:83-85`). Reset to `nil` on challenge "New Game" confirm (`Progression.swift:104`; `FrontEnd.swift:938-939`; `DGMenus.cpp:174`). |

Static check summary (`h08_check.py`): 17 stored properties == 17 `decodeIfPresent` assignments == 17 original `UDGProgress` fields, each `forKey` matches the property, each non-optional has `?? d.<same>`, optionals have no fallback, all default literals match the original defaults.

### Progress load/save/clear semantics (`Rules.swift:534-555`)

| Function | Behavior | Evidence |
|---|---|---|
| `progress_load()` `:534-542` | If env `DG_RESET_PROGRESS` set: `dgProgress = DGProgressData()` (reset defaults), remove `dg.progress.v12`, `EndingGalleryStore.clear()` (removes `dg.endings.viewed.v12`), return. Else decode key with `try?`; on success assign, on missing/corrupt blob keep defaults. | Called once from `Flow.swift:192` before `g06SaveSystemInstall()` (`:193`) and `PlatformLifecycle.noteProgressLoaded()` (`:194`). |
| `progress_save()` `:544-547` | If env `DG_NOPERSIST` set: return without writing. Else `try? JSONEncoder().encode(dgProgress)` -> set key. Encode failure would silently skip the save (not reachable with these types). | Mirrors original `UDGUI::Save()` guard (`DGUI.cpp:455`: `!Testing() && !bSafe`). |
| `progress_clear()` `:549-553` | Reset `dgProgress = DGProgressData()`, remove progress key, `EndingGalleryStore.clear()`. | Hard reset helper (no direct original equivalent needed; test/debug). |
| `progress_has_save()` `:555` | `dgProgress.bStarted` | Original `UDGUI::HasSave()` = `Progress && Progress->bStarted` (`DGUI.h:126`). |

---

## 3. `GameState` snapshot encode/decode path

### 3.1 Model

- `GameState` (`Rules.swift:101-175`) is `Codable` with compiler-synthesized `CodingKeys`/`encode`/`decode` (no custom methods). **105 stored properties**; static check parsed the original `game_t` (`DGRules.h:58-120`) as **105 fields** and verified a 1:1 name match (`where` -> `where_` is the only rename; `GlassT` 6 fields and `HCardT` 4 fields mirror `glass_t`/`hcard_t` via `Rules.swift:85-99`).
- Field types are only `Int`, `Bool`, `UInt32`, `[Int]`, `[GlassT]`, `[HCardT]` — all JSON-encodable/decodable and all non-optional, so synthesized decode requires **every key present** with the right type.

### 3.2 Functions

| Function | Lines | Behavior | Original |
|---|---|---|---|
| `snap_states()` | `557` | `try? JSONEncoder().encode(G)` -> `Data?` | `Snap` memcpy (`DGMatch.cpp:536`) |
| `sync_progress()` | `578-599` | Copies `level=G.p_level`, `totalXP=G.xp`, `coins=G.coins`, `gameLevel=G.level`, `round=G.round`, `difficulty=G.difficulty`; rebuilds `souls` from `G.soul_n`/`soul_ids`; `AddUnique` endings bits 0..<11; `AddUnique` memo tips `SYS_MEMO_%03d` for `G.memos` bits 0..<16. Does not touch `bStarted`/`challenge*`/`seenRanks`/`firstHelp`/`tips`/`readTips`/`run`/`runChallenge`. | `DGMatch.cpp:542-546` exact match |
| `save_run()` | `602-610` | `sync_progress()`; `bStarted = true`; `d = snap_states()`; `G.challenge ? runChallenge = d : run = d`; `progress_save()`; `g06NotifySaveRun()` (toast only while a BattleView owns the stage: `SaveSystem.swift:41-50`, set at `MatchUI.swift:258,514-515`). | `DGMatch.cpp:553` |
| `load_run(_ challenge:)` | `613-621` | Guard `d = challenge ? dgProgress.runChallenge : dgProgress.run` and `st = try? JSONDecoder().decode(GameState.self, from: d)`; else `return false` with `G` untouched. On success `G = st`; for each `e` in `dgProgress.endings`, `G.endings |= 1 << e`; clamp `doping_rank >= -1`; log; `return true`. | `DGMatch.cpp:562` (see deviation below) |
| `restore_state(_ data:)` | `560-574` | Decode `GameState`, else **return with `G` untouched**; then carry-over union: `xp=max`, `p_level=max`, `endings|=`, `endings_run|=`, `memos|=`, `tip_lust||=`, `tips|=`, `seen_opening||=`, `run_xp=0`, `hand_limit=hand_limit_calc()`. | `DGMatch.cpp:538-541` exact match for same-build snapshots |
| `native_new_game(_ D:)` | `629-648` | `had = dgProgress.run != nil || was.p_level > 0`; `game_new(D)`; if had: carry `xp=max(was.xp,dgProgress.totalXP)`, `coins=max(100,was.coins,dgProgress.coins)`, `endings/memos/tip_lust/tips/paintings/seen_opening` from `was`; `p_level=level_at(G.xp,D)`; `lives=level_lives()`; `hand_limit=hand_limit_calc()`; OR in `dgProgress.endings`; `save_run()`. | `DGMatch.cpp:571-576` |
| `native_new_challenge()` | `651-663` | `game_new_challenge()`; `xp=dgProgress.totalXP`; `p_level=level_at(xp,1)`; lives/hand limit; `seen_opening=true`; `tip_lust=was.tip_lust`; OR in `dgProgress.endings`; `challengeSeen=true`; `save_run()`. | `DGMatch.cpp:577` |
| `game_new(_:)` / `game_new_challenge()` | `447-458` / `461-465` | Initial state: `difficulty`, `level 1`, `round 1`, `coins 100`, `p_level 1`, lives/hand from tables, unlocked starters, `pukey_rank -1`, `round_cg 1`, `spot_soul -1`, `rabbit -2`, `limit_type -1`. Challenge: hard, `challenge=true`, `level 5`, `coins 300`, `ch_max_il 1`, `level_advanced=true`. | `DGRules.cpp:244-263` |

### 3.3 Behavior when a run snapshot fails to decode

- `load_run` returns `false`; **no partial state is applied** (`G` stays as it was — at title launch the default `GameState()` from `Rules.swift:177`). `progress_load` never eagerly decodes snapshots, so a corrupt snapshot never breaks loading the progress profile itself.
- Callers then fall back:
  - `FrontEnd.playTitleResult` challenge path: `if !load_run(true) { native_new_challenge() }` (`FrontEnd.swift:1119-1122`).
  - Continue path: `if !load_run(false) { native_new_game(dgProgress.difficulty) }` (`FrontEnd.swift:1140-1148`), then logs `g06LogResume` and classifies resume point (`g06ClassifyResumePoint`, `SaveSystem.swift:59-63`: `where==1` -> `.search`, `bStarted` -> `.match`, else `.none`).
  - `Flow.startMatch` (when not already `runPrepared`): `challengeRun ? (load_run(true) || native_new_challenge()) : (load_run(false) || native_new_game(difficultyChosen))` (`Flow.swift:1460-1467`).
  - Title Challenge press: corrupt `runChallenge` decodes to `wins = -1` (`FrontEnd.swift:873-880`; `progressionChallengeWins`, `Progression.swift:82-86`) -> treated as "no challenge under way": `bChallenge = true`, start challenge, `load_run(true)` fails -> `native_new_challenge()` overwrites the corrupt slot.
- **`save_run` encode-failure behavior (documented, not changed):** `snap_states()` returns `Data?`; `save_run` assigns `d` unconditionally to `run` or `runChallenge` (`Rules.swift:605-606`). If encoding ever failed, the active slot would become `nil` (wiping the previous snapshot), and the next `load_run` would return `false`. With the current `GameState` (only `Int/Bool/UInt32` and arrays of `Int`/Codable structs), `JSONEncoder().encode` cannot fail short of OOM, so this is unreachable in practice; no edit made (the original `Snap` memcpy also cannot fail).
- **Disclosed deviation vs original `LoadRun` (`DGMatch.cpp:562`):** the original accepts any blob `>= 64` bytes, memcpys `min(size, sizeof(game_t))` (so shorter older-version saves load as a prefix) and back-fills `fam_won` for saves from before 0.2.5. Swift JSON decoding requires all 105 keys: same-build snapshots round-trip, but a snapshot written by a future/older build with missing non-optional `GameState` keys would fail decode and fall back to a new game/challenge rather than partially loading. No migration code exists (not needed for a single canonical build, but a wave-4/future-version risk to keep in mind).

---

## 4. G12 mechanics preservation audit (after G05/G06/G11)

### 4.1 Mechanics matrix

| Area | Swift evidence | Original evidence | Verdict |
|---|---|---|---|
| Difficulty selection / preview | `FrontEnd.swift:1162-1188` (`openDifficulty`, `Sel = dgProgress.difficulty`), `DifficultyController` `:336-440` (`ready` `:358-368` shows `dgProgress.coins`; `choose` `:377-385`; `refreshGaugeAndStats` `:388-408` uses `level_at`/`xp_for` with `GameData.shared.levels` from `DT_PlayerLevelStatus.json` `GameData.swift:245-258`; `yesPressed` `:411-423` sets `difficultyChosen`, `runPrepared=false`, `native_new_game(d)`, then `startTitleGame(bNew:true,challenge:false)`; `noPressed` `:426-430`; `helpPressed` `:433-440`). Additive model helpers: `Progression.swift:29-37,54-64,146-147`. | `DGMenus.cpp:428-434` gauge; `:458-477` difficulty Ready/Choose/FirstFocus/Help; `:435` coin; `DGUI.cpp:490-496` NewGame. | Preserved; parity checked (G12 helper + FrontEnd duplication agree). |
| Alcohol / level bands & tables | `Rules.swift:199-205` (`MAX_PLEVEL=20`, `lv_xp`, `lv_xp_hard`, `lv_alc`, `lv_trick`, `lv_hand`, `lv_lp`); `Rules.swift:207-225` (`fam_max`, `reroll_base`, `ch_max`, `fam_max_base`, `fam_table_level`, `final_win_next`). | `DGRules.cpp:244-263`; `DT_PlayerLevelStatus.json`; `DA_GameLevel_0N`. | Preserved; `h08_check.py` verified **120/120** table cells (20 rows x 6 columns: `XPToThisLevel`, `XPToThisLevelHard`, `AlcoholMax`, `TrickCount`, `HandLimit`, `LP`) against `Resources/data/Game/Gameplay/MainGame/DT_PlayerLevelStatus.json`. |
| XP / level curves & growth | `xp_for`/`level_at` `Rules.swift:469-482`; `apply_xp` `:293-311` (xp sum, level scan against `lv_xp`/`lv_xp_hard`, lives delta clamp, `hand_limit_calc`); `xp_to_next` `:313+`; `progressionGauge` `Progression.swift:29-37`; growth applies XP then saves: `MatchUI.swift:2411-2413` (`apply_xp(); sync_progress(); save_run()`), `:2513-2514`; gauge HUD `MatchUI.swift:2329+`. | `DGRules.cpp:115-130`; `DGUI.cpp:450-453` XPFor/LevelAt; `DGMatch.cpp:516,524` (`apply_xp(); Sync(); U->Save();` twice); `DGMenus.cpp:428-434`; `DGScript.cpp:769`. | Preserved. |
| Coins / lives | `add_coins` clamp 0..999 `Rules.swift:281-285`; `gained`/`spent` `:287-288`; `victory_coins` `:995-1001`; `level_lives` `:716`; `apply_xp` lives adjust `:304-307`; growth `MatchUI.swift:2411-2413`; victory/draw coin grants `MatchUI.swift:2160-2165,2256-2268`. | `DGRules.cpp:105-112` add_coins/gained/spent; victory_coins; `DGMatch.cpp:516,524`; `DGMatch.cpp:574-575` NewGame. | Preserved. |
| Challenge unlock (ending >= 10) | `progressionAchieveEnding` `Progression.swift:120-129` (`n >= 10 && !challengeUnlocked` -> true; `sync_progress`; `progress_save`); `EventScene.swift:762-771` inline AchieveEnding also sets `dgProgress.endings`, `challengeUnlocked`, then `save_run()`; badge/title gate `FrontEnd.swift:867-872` (`challengeUnlocked`, `!challengeSeen`); `progressionChallengeBadgeVisible` `Progression.swift:79`. | `DGScript.cpp:769`; `DGMenus.cpp:151,163`; `Progression.swift` header cites these. | Preserved (duplicate logic in EventScene, see §5.3). |
| Challenge start / continue / new-game | Title press `FrontEnd.swift:866-883`; choice dialog `:885-915` (labels `SYS_05BTN_TTL_010 + " " + SYS_05BTN_TURN_010(wins+1)` and `SYS_05BTN_TTL_000`, `:896-897`); choice press `:928-949` (0: DoorBell + `bChallenge=true` + start; 1: confirm `SYS_05BTN_TTL_081` -> Yes clears `runChallenge` + save + `bChallenge=true` + start, No keeps run); start `:1049-1113`; result `:1116-1127` challenge path `load_run(true)`/`native_new_challenge()`, `difficultyChosen=1`, `startMatch(tutorial:false)` (no opening comic; `G.challenge` set in `game_new_challenge`). Helpers `Progression.swift:73-114` (`progressionChallengeWins/ContinueLabel/NewGameLabel/OverwriteMessage/ResetChallengeRun/PlayChallenge`). | `DGMenus.cpp:144-203` (`UDGTitle::Ready/StartGame/Button_Challenge`, choice lambda `:161-177`); `DGUI.cpp:290-295` (`Play`: `!bNew && !LoadRun(bChallenge)` -> `NewChallenge()` / `NewGame(Progress->Difficulty)`); `DGMatch.cpp:577`; `DGMatch.cpp:564` ChallengeWins. | Preserved; minor nuances noted in §4.2. |
| Rewards / growth | `MatchUI.swift:2138-2316` match end (coins `:2160-2161`, draw `:2266-2267`, `save_run()` at `:2298,2313` etc.); `growth` `:2361+` with `apply_xp` + `sync_progress` + `save_run` `:2411-2413,2513-2514`; `progressionAdvanceChallengeRounds` `Progression.swift:138-141` (`challenge_skip` + `sync_progress`); EventScene `:822-825` same + `ack`; `challenge_skip` `Rules.swift:234-241`; `challenge_can_skip` `:230-232`. | `DGMatch.cpp:506-537` Growth; `DGScript.cpp:777` AdvanceChallengeRounds; `DGRules.cpp` victory/gained/apply_xp. | Preserved. |
| Cross-match carry-over / restore | `restore_state` `Rules.swift:560-574`; `native_new_game` `:629-648`; `native_new_challenge` `:651-663`; `sync_progress` `:578-599`; `progress_load/save` `:534-547`. | `DGMatch.cpp:538-546, 571-577`; `DGUI.cpp:455, 490-496`. | Preserved for same-build snapshots; JSON snapshot prefix-compat deviation disclosed (§3.3). |
| Ending persistence + gallery | `progressionAchieveEnding` `Progression.swift:120-129`; `EndingDirector.achieveEnding` `EndingScene.swift:320-326`; `EventScene.swift:762-771`; fallback ending-1 guard `MatchUI.swift:2216-2217`; gallery store `EndingScene.swift:107-136` (`unlockedIDs` reads `dgProgress.endings`; `viewedKey = "dg.endings.viewed.v12"`; `viewedIDs` returns `[]` under `DG_RESET_PROGRESS`; `markViewed` skipped under `DG_NOPERSIST`/`DG_RESET_PROGRESS`, sorted unique persist); seen call site `EndingScene.swift:379`; `EndingGalleryStore.clear()` on reset/clear (`Rules.swift:538,552`). | `DGScript.cpp:769` AchieveEnding; G05 ending catalog (`EndingScene.swift:63-98`) 11 endings (IDs 1..11). | Preserved (gallery `viewed` key is a disclosed port addition alongside `dg.progress.v12`). |
| Other persistent fields: tricks/tips/help | `TrickListUI.swift:38-43` (`seenRanks[100] = g06KnownAll()` + `progress_save()` when not result screen), `:152-156` (`seenRanks[i] = best+1`, `seenRanks[100]`, `progress_save()`); `TipsUI.swift:213-229` (`readTips.append` + `progress_save()`); `MatchUI.swift:1077-1089` (`firstHelp=true` + `progress_save()` + HELP_000). | `DGMenus.cpp:553-572, 585-612, 632-653`; `DGMatch.cpp:215`. | Preserved (TipsUI saves immediately; original persists on next `Save`; harmless superset). |
| Lifecycle / suspend persistence | `SaveSystem.swift:70-84`: suspend hook (only while `g06RunInProgress`) calls `sync_progress()` + `progress_save()`, keeping the last SaveRun snapshot untouched; resume hook only logs. `PlatformLifecycle.swift:235-239`: `persistProgress()` guards `progressLoaded` and `StageVC.current != nil`, calls `progress_save()`, never `save_run()`, so a first-launch title screen does not flip `bStarted`. | Original has no app-suspend save; autosaves at `SaveRun` checkpoints (`DGMatch.cpp:553`). | Preserved/fidelity-safe; `progress_load` at `Flow.swift:192` precedes `g06SaveSystemInstall()` `:193` and `noteProgressLoaded()` `:194`. |

### 4.2 G11 (title/difficulty/challenge rewiring) observations — report only

- FrontEnd (`FrontEnd.swift:336-440, 847-949, 1115-1158`) **duplicates** progression reads/conditions inline instead of calling the `Progression.swift` helpers. Today every condition matches the original, but `progressionChallengeBadgeVisible/MarkChallengeSeen/ChallengeWins/ContinueLabel/ResetChallengeRun/PlayChallenge/DifficultyPreview` are used only by `Flow.swift:282` selftest, `MatchUI.swift:2216` (ending fallback uses `progressionAchieveEnding` indirectly via `EndingDirector`? No: `MatchUI.swift:2216` calls `progressionAchieveEnding(1)` directly), and `EndingDirector.achieveEnding` (`EndingScene.swift:323`). Risk: future edits to one copy can drift; not a defect now.
- `titleChallengePressed` (`FrontEnd.swift:868-872`) writes `challengeSeen = true` + `progress_save()` only when it was `false`; original (`DGMenus.cpp:163`) always sets + saves. Net data identical (already true and persisted).
- `challengeChoicePressed` option 1 on No (`FrontEnd.swift:942-947`) hides dim and focuses `Button_Challenge`; original closes the dialog at choice press (`DGMenus.cpp:172`) before opening the confirm, so No returns to the title. Swift's path matches that outcome (dim hidden, choice already removed at `:930`).
- `titleChallengePressed` (`FrontEnd.swift:873-880`) treats an undecodable `runChallenge` as `wins = -1`, i.e. starts a new challenge and overwrites the slot; consistent with `load_run` fallback (`§3.3`) but means a corrupt snapshot is discarded silently (log line only via later LoadRun/NewChallenge logs).

---

## 5. Read-only defects and exact patch proposals (NOT applied)

### 5.1 `Sources/EventScene.swift:855-857` — `MarkTipAcquired` is a no-op (concrete progress persistence gap)

- **Evidence:** `"MarkTipAcquired"` is listed in the acknowledged-only group at `EventScene.swift:856` (`ack(op); done(); return true` at `:857`).
- **Original:** `DGScript.cpp:834`:
  `if (C == TEXT("MarkTipAcquired")) { const FString T = O.S(0, TEXT("ID")); if (T == TEXT("LustSoul")) G.tip_lust = true; U->Progress->Tips.AddUnique(T); if (T.StartsWith(TEXT("PaintingMemo"))) U->Progress->Tips.AddUnique(TEXT("SYS_DIALOGUE_FEMMEART_") + T.Right(2)); SaveRun(); return true; }`
- **Impact in port:**
  - `dgProgress.tips` never receives script-acquired tips (`LustSoul`, `PaintingMemoNN`, `SYS_DIALOGUE_FEMMEART_NN`), so `TipAcquired` checks read false after relaunch (`ScriptRuntime.swift:484-492`; `DGScript.cpp:267`) and tips are not persisted.
  - `G.tip_lust` never becomes true from scripts, so LustSoul tip rules gated at `Rules.swift:1347` (`if o.tip != 0 && !G.tip_lust { return false }`) stay locked.
  - `SaveRun` is not called, so the tip is not snapshot-persisted either.
- **Proposed minimal patch** (replace the ack-only list member; add a dedicated case before the ack-only group):

```swift
        // ---- tips / paintings (DGScript.cpp:834; DGSearch.cpp:432-433) ----
        case "MarkTipAcquired":
            // DGScript.cpp:834: LustSoul -> G.tip_lust; Progress->Tips AddUnique(T)
            // (PaintingMemoNN also adds "SYS_DIALOGUE_FEMMEART_" + last 2 chars); SaveRun().
            let t = cmd.s(0, "ID")
            if t == "LustSoul" { G.tip_lust = true }
            if !dgProgress.tips.contains(t) { dgProgress.tips.append(t) }
            if t.hasPrefix("PaintingMemo") {
                let alias = "SYS_DIALOGUE_FEMMEART_" + String(t.suffix(2))
                if !dgProgress.tips.contains(alias) { dgProgress.tips.append(alias) }
            }
            save_run()
            done(); return true
```

and delete `"MarkTipAcquired", ` from line 856. (`save_run()` matches original `SaveRun()`: Sync + snapshot + Save; `dgProgress.tips` is not touched by `sync_progress`, so the appended strings are preserved; then the state snapshot captures `G.tip_lust`.)
- Note: `MarkPaintingSeen` and `RecordOneNight` (also ack-only at `EventScene.swift:856`) are originally `DGSearch.cpp:432-433` (search-script commands: `G.paintings |= ...; SaveRun()` / `++G.one_nights; G.morning_talk = true`). G03 (3D search) is not merged, and when search scripts are routed through `EventScene` these two are currently lost too; proposed patch for the same place:
  - `MarkPaintingSeen`: `let p = cmd.s(0, "ID"); G.paintings |= p.hasPrefix("Fam") ? 1 : p.hasPrefix("Toilet") ? 2 : 4; save_run(); done(); return true` (matches `DGSearch.cpp:432`, `SearchTypes.swift:266-267` documents the same bit meanings).
  - `RecordOneNight`: `G.one_nights += 1; G.morning_talk = true; done(); return true` (`DGSearch.cpp:433` has no SaveRun; next SaveRun persists).
  - `"CountUpFamAlcoholMax"` and `"Achievement"` are genuinely no-ops in the original (`DGMatchUI.h:103` HUD-only / `DGScript.cpp:854`), leaving them acked is correct.

### 5.2 `Sources/MatchUI.swift:2851-2867` — `famRuleStart` never records the `"FemmeTrick"` tip

- **Evidence:** `famRuleStart` sets `famFirstSuggestion = true` unconditionally (`MatchUI.swift:2855`) and never writes `dgProgress.tips`.
- **Original:** `DGMatch.cpp:488`: `static bool bSeen = false; const bool bFirst = !bSeen && !(U->Progress->Tips.Contains(TEXT("FemmeTrick"))); bSeen = true; U->Progress->Tips.AddUnique(TEXT("FemmeTrick"));`
- **Impact:** `dgProgress.tips` never contains `"FemmeTrick"` (so `TipAcquired("FemmeTrick")` stays false and the tip count/persistence misses it); `famFirstSuggestion` is true on the first suggestion of every new `BattleView` instead of once per process + never-seen-saved. Swift currently only uses `famFirstSuggestion` for logging (`MatchUI.swift:2879-2883`), so gameplay effect is limited to the tip record/predicate.
- **Proposed patch** (apply inside `famRuleStart` before `rule_suggest(true)` at line 2856; add a static/instance `famTrickSeen` flag):

```swift
final class BattleView: ... {   // existing class
    private static var famTrickSeen = false
    ...
    private func famRuleStart() {
        guard !cancelled, !famRuleOpen, let _ = hud else { return }
        phase = .famRule
        famRuleOpen = true
        // DGMatch.cpp:488: bFirst = !bSeen && !Progress->Tips.Contains("FemmeTrick"); bSeen = true; Tips.AddUnique("FemmeTrick")
        famFirstSuggestion = !Self.famTrickSeen && !dgProgress.tips.contains("FemmeTrick")
        Self.famTrickSeen = true
        if !dgProgress.tips.contains("FemmeTrick") {
            dgProgress.tips.append("FemmeTrick")
            progress_save()   // original relies on the next SaveRun; saving here keeps the tip safe if the run is killed
        }
        rule_suggest(true)
        ...
```

### 5.3 Minor robustness/duplication notes (read-only)

- `EventScene.swift:762-771` `AchieveEnding` duplicates `progressionAchieveEnding` without the `0..<31` shift guard (`Progression.swift:121`), so a malformed script `ID` outside `0..<31`/`0..<63` would trap on `1 << n` (`:764-765`). Script data uses IDs 0..10 (`EndingCatalog` `EndingScene.swift:63-98`), so no current defect; suggested patch: guard `if n >= 0 && n < 31 { G.endings |= 1 << n; G.endings_run |= 1 << n }` or delegate the G/progress updates to `progressionAchieveEnding(n)` and keep `save_run()`.
- `PlatformLifecycle.swift:232` comment still says `Rules.swift:517 progress_save` (now `Rules.swift:544`); comment-only stale reference.
- `Rules.swift` `save_run` optional-snapshot overwrite and `progress_save` `try?` silent skip documented in §2/§3.3; no change proposed (unreachable for current models, minimal-edit rule).

---

## 6. Static verification (Windows; no Swift toolchain)

Environment: Windows RDP, Python 3.12.10, pip `tree-sitter` 0.27.0 + `tree-sitter-swift` (installed earlier for G12), `rg` via PowerShell.

### 6.1 H08 persistence/consistency checker (new)

Command:
```
python C:\Users\RDP.runnervm4wwbs\AppData\Local\Temp\opencode\h08_check.py
```
Result: **RESULT: PASS**
- `DGProgressData stored properties: 17`; `decodeIfPresent lines: 17`; every property decoded once with matching key; non-optionals all fall back to the same-named fresh default; optionals `run`/`runChallenge` no fallback.
- `encode(to:) custom? NO -> synthesized encode expected (compile PENDING MAC)`; no explicit `CodingKeys`; all property types in `{Bool, Int, [Int: Int], [String], [Int], Data?}`.
- Original `UDGProgress` parsed from `DGUI.h:38-66`: **17 properties**; all 17 Swift defaults match (`coins` now `0` == `Coins = 0`).
- `GameState stored properties: 105` vs `game_t original fields: 105`: exact 1:1 name set with `where` <-> `where_`; all types in `{Int, Bool, UInt32, [Int], [GlassT], [HCardT]}`.
- Level table cells checked **120, mismatches 0**, max level 20 vs `Resources/data/Game/Gameplay/MainGame/DT_PlayerLevelStatus.json`.
- `tree-sitter parse: files=49 errors=0`.

### 6.2 Existing G12 checks

- `python C:\Users\RDP.runnervm4wwbs\AppData\Local\Temp\opencode\g12_ts_parse.py` (run after the H08 edit): `files with errors: 0` across all 49 `Sources/*.swift` (every file prints `OK`).
- Delimiter balance from `g12_check.py` section 1 (run after edit): `delimiter balance: files=49 unbalanced=0`. (Note: the older `g12_check.py` level-table section expects a `Rows` wrapper that the current JSON lacks and raises `TypeError`; `h08_check.py` performs the complete 120-cell check against the actual JSON shape and passes.)

### 6.3 Not run here (PENDING MAC)

- `xcrun swiftc -parse Sources/*.swift`, full type-check/build, and confirmation that `DGProgressData` compiles with compiler-synthesized `CodingKeys`/`encode(to:)` alongside the custom `init(from:)`.
- Runtime JSON round-trip of `DGProgressData` (incl. `[Int: Int]` and `Data?`), `GameState` snapshot encode/decode, simulator/device behavior.

---

## 7. Mac wave-4 persistence / E2E checklist (PENDING MAC)

| # | Scenario | Steps / expected logs & state |
|---|---|---|
| 1 | Compile gate | `xcrun swiftc -parse Sources/*.swift` clean; full build; verify no errors in `Rules.swift:486-530` (synthesized encode + custom decode). |
| 2 | Fresh profile defaults | Launch with `DG_RESET_PROGRESS=1` (clears `dg.progress.v12` + `dg.endings.viewed.v12`). Title Continue disabled (`progress_has_save()==false`); open New Game -> Difficulty: `WB_Coin` shows `0` (`dgProgress.coins == 0`, the H08 fix), gauge/stats preview Normal/Hard from LevelAt(0)=1 row. Start new game -> log `FE: NewGame diff=... level=1 p_level=1 lives=... coins=100`; inspect `dg.progress.v12` JSON: all 16 non-nil fields present (`bStarted=true`, `coins=100`, `difficulty`, `level=1`, `totalXP=0`, `gameLevel=1`, `round=1`, `challenge*`, `seenRanks={}`, `firstHelp=false`, arrays empty), `run` present, `runChallenge` absent/nil. |
| 3 | Save -> relaunch -> Continue at `.match` (`where=0`) | Play a round start (snapshot at `MatchUI.swift:493` / match head), advance/earn coins+XP in Growth (`apply_xp; sync_progress; save_run` `MatchUI.swift:2411-2413`), force-quit, relaunch without reset, press Continue. Expect logs `G06 LoadRun challenge=0 ...`, `G06 Resume continue: point=match where=0 ...`, `G06 SaveSummaryLine` matching saved `level/totalXP/coins/gameLevel/round/difficulty/souls/endings`; HUD/menu shows saved level/round/coins; match resumes from the saved round snapshot (not a new game). |
| 4 | Save -> relaunch -> Continue at `.search` stand-in (`where=1`) | Enter search stand-in (`G.where_=1`, `save_run()` at `MatchUI.swift:2313` and search setup `:2296-2313`), force-quit, relaunch, Continue. Expect `G06 LoadRun challenge=0 ... where=1`, `G06 Resume continue: point=search where=1 ...`, disclosure log `FE: Continue resume point .search (where=1) -> 3D search scene (G02/G03) is not wired into Flow; disclosed stand-in resumes the match ...` (`FrontEnd.swift:1152-1154`); verify stand-in resumes match at saved level/round with saved coins/XP intact (3D search itself pending G03). |
| 5 | Challenge unlock / start | Obtain `challengeUnlocked=true` (e.g. trigger `AchieveEnding` with ID >= 10 via event script/debug, or test state). Title shows `Button_Challenge` + `ChallengeNewBadge` (`challengeUnlocked && !challengeSeen`). Press Challenge: log/save `challengeSeen=true`, badge hidden, `dg.progress.v12` updated. With no `runChallenge` (`wins < 0`): logs `bChallenge=true`, `StartGame(false)`, `FE: Play(challenge) -> Match (level=5 round=1)`; `G.level=5`, hard tables, `coins=300`, `ch_l4`/f_phases per `game_new_challenge`; `runChallenge` snapshot written (`run` untouched); no opening comic. |
| 6 | Challenge continue | Win at least one challenge round (e.g. `level_wins>=1`, saved via Growth `save_run`), force-quit, relaunch, Title -> Challenge. Choice dialog labels: option 0 = `SYS_05BTN_TTL_010 + " " + SYS_05BTN_TURN_010(wins+1)` ("Continue Round N"), option 1 = `SYS_05BTN_TTL_000` ("New Game"). Option 0: DoorBell, `load_run(true)` succeeds, resumes saved challenge round/state. Option 1: confirm dialog `SYS_05BTN_TTL_081`; No keeps `runChallenge` and closes back to title; Yes clears `runChallenge`, saves, starts fresh challenge (level 5, coins 300, `level_wins=0`, `challengeSeen=true`). |
| 7 | Challenge new-game vs normal new game isolation | From a profile with an active challenge run, Title -> New Game -> confirm `SYS_05BTN_TTL_080` -> Difficulty -> Yes: `bChallenge=false`, new run slot written (`run`), `runChallenge` remains untouched in `dg.progress.v12`; `challengeUnlocked`/`challengeSeen`/`endings`/`tips`/`souls` retained; coins carried as `max(100, was.coins, dgProgress.coins)`; level from `LevelAt(totalXP, chosen difficulty)`. Returning to Title -> Challenge still offers Continue with the preserved challenge run. |
| 8 | Endings persistence + gallery | Trigger ending 1 via Game Over (`lives=0`, `MatchUI.swift:2186-2228`, script or fallback `progressionAchieveEnding(1)`), or debug `DG_EVENT`/`AchieveEnding` ending >= 10. Verify `dgProgress.endings` contains the ID, `challengeUnlocked=true` for ID >= 10, `save_run`/`progress_save` wrote `dg.progress.v12`, gallery `unlockedIDs()` includes it (`EndingScene.swift:110`). Open ending -> `markViewed` writes `dg.endings.viewed.v12` sorted unique (`:122-131`). Force-quit + relaunch: ending still unlocked/viewed; under `DG_NOPERSIST=1` no progress/gallery writes occur; under `DG_RESET_PROGRESS=1` both keys are removed and defaults return. |
| 9 | Other persistent fields | Open Trick List (`WB_TrickList`): `seenRanks[100]` saved and badge clears (`TrickListUI.swift:41-42`); open a card rank panel: `seenRanks[i]=best+1` + `seenRanks[100]` saved (`:153-155`). Open a Tip entry: `readTips` gains key and saves (`TipsUI.swift:220-225`); relaunch -> no NewBadge. First match help: `firstHelp=true` saved before `HELP_000` tutorial (`MatchUI.swift:1082-1084`); next match does not show it. |
| 10 | Decode tolerance & corruption behavior | Write partial JSON `{"bStarted":true,"level":4}` to `dg.progress.v12` -> relaunch: `level=4`, all other non-optionals take defaults (`coins=0`, `gameLevel=1`, `round=1`, `challenge* = false`, arrays empty, `run=nil`); Continue enabled (`bStarted`), `load_run(false)` false -> `native_new_game(dgProgress.difficulty)` fallback. Write wrong-typed JSON or garbage -> `progress_load` keeps defaults (no crash; Continue disabled). Corrupt/absent `run` with valid profile -> Continue falls back to `native_new_game`; corrupt `runChallenge` -> Challenge press treats as `wins=-1` and starts a new challenge (overwrites slot). |
| 11 | Suspend / resume mid-match | Background the app mid-match then foreground: suspend hook (`SaveSystem.swift:73-78`) logs `G06 SaveSystem: suspend kept last SaveRun snapshot ...` and only `sync_progress()` + `progress_save()`; relaunch -> Continue resumes from last `SaveRun` round-start snapshot (not current turn), progress fields persisted. |
| 12 | Optional read-only patch checks (if merged) | If §5.1 `MarkTipAcquired` patch lands: trigger a script with `MarkTipAcquired("LustSoul")` -> `G.tip_lust=true` + `tips` contains `"LustSoul"` + snapshot saved; `PaintingMemoXX` adds both `PaintingMemoXX` and `SYS_DIALOGUE_FEMMEART_XX`; relaunch -> `TipAcquired` reads true. If §5.2 lands: first FamRule suggestion records `"FemmeTrick"` in `dgProgress.tips` and only first-ever suggestion logs `first=true`. |

---

## 8. Disclosures / remaining gaps

- **Verification limits:** Windows host has no Swift compiler, Xcode, UIKit or simulator. All Swift compile/type-check/synthesized-encode and runtime/simulator/device checks above are **PENDING MAC**. Static checks cover source structure, decode/encode key symmetry expectations, default values, field counts and tables only.
- **Native stand-in:** `DGProgressData` persists a JSON profile under `dg.progress.v12` in UserDefaults (original: `USaveGame` slot); `Run`/`RunChallenge` hold JSON-encoded `GameState` snapshots (original: raw `game_t` TArray<uint8>). Consequences: no prefix-compat for older/future `game_t` layouts and no `fam_won` pre-0.2.5 fixup (`DGMatch.cpp:562`); an undecodable snapshot falls back to a new game/challenge instead of partial restore. Ending gallery "viewed" flags use an additional key `dg.endings.viewed.v12` (port addition beside the original unlocked list in `EndingProgress.endings`).
- **Concrete read-only gaps reported, not fixed:** `EventScene.swift:856` `MarkTipAcquired` (plus `MarkPaintingSeen`, `RecordOneNight` pending G03/search wiring) ack-only; `MatchUI.swift:2851-2867` `"FemmeTrick"` tip never recorded; `EventScene.swift:762-771` unguarded shift; stale comment at `PlatformLifecycle.swift:232`. Exact patches are in §5.
- **Files changed by H08:** `Sources/Rules.swift` (1 line, `:491`). Report created: `H08_G12_PROGRESSION_SAVE_AUDIT.md`. No task/progress files, `.agent/queue.json`, `.agent/current-task.json`, or read-only sources were modified.
