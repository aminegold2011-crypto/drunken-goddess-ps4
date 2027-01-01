# G04 - Event-script runtime (`DGScript` port + data-driven event scenes)

Status: **SOURCE IMPLEMENTATION COMPLETE ON WINDOWS RDP; MAC VERIFICATION PENDING MAC**
(`xcrun swiftc -parse`, simulator build/run and on-device/simulator screenshots have not been run here:
this host has no Xcode/Swift toolchain. Python/static checks passed - see "Static checks".)

## 1. Scope and evidence base

- Task: `tasks/G04_event_script_runtime.md` (overall-fidelity package, not an F-series unit).
- Reference runtime/interpreter:
  - `reference/reflux-player/Player/Source/DrunkenGoddess/DGScript.cpp`
    (`FDGCmd` accessors 50-67; `Run` 174-191; `Cond` 196-230; `Value` 234-272; `TextArg` 316-325;
    `PlaySE`/`PlayBGM`/`SetBGMVolume` 729-734; `AchieveEnding`/`RetryFrom*` 769-770; `ShowLevelUp` 943;
    `PlayStaffRoll` 964; `DoNow` 726-858; `Do` 861-1000) and `DGDirector.h`.
  - `reference/reflux-player/Player/Source/DrunkenGoddess/DGMatch.cpp` 122-154 (match end routing:
    win 142-147, game over / lose 148-152, draw 153).
  - `reference/reflux-player/Player/Source/DrunkenGoddess/DGSearch.cpp`
    (`SearchSetup` 164-204, `SearchValue` 395-406, `SearchDo`/`SearchCo` 416-504).
  - `reference/reflux-player/Player/Source/DrunkenGoddess/DGUI.cpp`
    (`EventBGM`, `EventBGMEnd`, `StopBGM`, `MusicLevel`, `ScriptEnds`, `ApplyVolumes`).
  - `DGLua.cpp` finding (unchanged): it is the debug/test-console Lua VM, not the event-script engine.
- Script data: `Resources/data/Scripts.json` / `native/Resources/data/Scripts.json` (identical):
  **126 scripts, 4531 instructions total, 3468 `do` instructions, 165 distinct `do` opcodes** plus the
  control forms `goto`, `unless`, `pick`. (The task text mentions "127 `CS_*` scripts"; the shipped
  snapshot contains 126 keys - every key present in the JSON is covered below.)
- Native baseline: `Sources/` was rebased onto `native/Sources/*.swift` (phone snapshot
  2026-12-25T01:13Z) before re-applying G04, so the deliverable stays compatible with the current
  phone sources (G14 `PlatformLifecycle`/`dgDeferred`, `challenge` debug screen, native `MatchUI`,
  phone `Localization.swift` `TextDB`). The pre-rebase workspace `Sources/` is backed up under
  `.g04_work/old_sources/` (plus `.g04_work/old_Flow.swift`, `old_MatchUI.swift`); the duplicate
  `TextDB` definition was resolved by keeping only `Localization.swift:11`.

## 2. Implementation summary

### 2.1 New G04 files

- `Sources/ScriptParser.swift` (195 lines)
  - `ScriptPickArm`, `ScriptCmd` (`raw`/`has`/`f`/`i`/`b`/`s`/`v`/`v2`/`r`/`t`/`texts`/`strings`/`items`)
    mirror `FDGCmd`: named fields win over positional arguments; `s()` extracts `{"asset": "..."}`
    or a plain string; `textArg` resolves `{"st": ["<table>", "<key>"]}` through
    `TextDB.shared.text(table:key:)` and returns `(text, key)` for voice lookup.
  - `ScriptLib` loads `Resources/data/Scripts.json` (`data/Scripts.json` or `Scripts.json`) into
    `[String: [ScriptCmd]]` with a lock-protected cache, `script(_:)`, `has(_:)`, `names()`, `reload()`.
    Unparseable entries are skipped; `goto`/`unless`/`pick` and `["do", op, pos, named]` are decoded.
- `Sources/ScriptRuntime.swift` (552 lines)
  - `ScriptVal` (`FVal`: number/string truthiness), `ScriptArgs` (`FDGArgs`: values, `start`, shared
    root `run` id, `inner` flag), `ScriptFrame` (name, cmds, args, pc, inner), `ScriptHost` protocol
    (`rtLog`, `rtPerform`, `rtFinished`).
  - `ScriptCondParser` (66-194) implements the `DGScript.cpp:196-230` condition grammar:
    `Or := And ("||" And)*`, `And := Cmp ("&&" Cmp)*`, `Cmp := Not (op Not)?`,
    `Not := "!" Not | Atom`, `Atom := "(" Or ")" | number | Identifier ("(" args ")")?`.
  - `ScriptRuntime` (197-552): step-driven `pump()` (285-383) executes `goto`, `unless`, weighted
    `pick` (using `frand()`), `RunScript` (nested frame sharing the root args/run id; missing child
    logs and continues), and `Wait`/`WaitScriptTime` (`WaitScriptTime` relative to `args.start`,
    `DG_INSTANT` capped to 0.05 s). Every other `do` opcode is dispatched to
    `host.rtPerform(...)`; a `false` return is **never silently skipped** - it logs
    `DGRuntime: unsupported opcode <op> at <script>#<pc>` and continues.
  - `Value(_:_:_:)` (414-526) implements `ArgInt`/`ArgBool`, `ResultIndex`, `ChallengeMode`,
    `DemoBuild`, `GameLevel`, `FamTableLevel`, `CurrentPhase`, `CurrentTurn`, `bOverkill`/`bSealed`/
    `SearchResumed`/`RabbitHasMemo` (host flags), `FamOverkill`, `FamDefeatSealedOnCheer`,
    `AdvanceConditionMetOnWin`, `FamRetreatOnWin`, `KeyItemSpitOnWin`, `KeyItemsReturnOnWin`,
    `OneNightEnding`, `BarDrinkUsed`, `ChallengeCanAdvance5/10`, `ChallengeBGMLevel`, `TipAcquired`,
    `EndingAchieved`, `FamTrickCutIn` (CutIn mapping), `HasEscapeSpecialSoul`, `SoulEnduresRecall`,
    `CanResumeSearch`, `LoseSearch`, `TripDeath`, key/soul bit queries, and `SearchValue` keys
    (`SearchResumed`, `RabbitHasMemo`, etc.).
- `Sources/EventScene.swift` (967 lines)
  - `final class EventScene: UIView, ScriptHost, DGRemoteTouchable`: black stage with layers
    (comic image, glow/overlay hosts, noise, screen dark, comic blackout, movie holder, white-out,
    fade layer), `StoryText` dialogue (240,800,1440,200), full-screen `TouchCatcher`, and
    `WBTreeView`-backed choice/confirm/ending/panel/staff overlays using existing `WBStore` screens.
  - `run(script:eventId:args:flags:)` (135-148) resets presentation/state, sets host flags
    (`bOverkill`/`bSealed`/`SearchResumed`/`RabbitHasMemo` overridden by caller `flags`), and starts
    the root script. `cancel()` (151-159) stops timers/runtime, ends owned audio/voice, removes view.
  - `scriptDone` (203-212) guards one completion, logs `EventScene: finished <script> event=<id>`,
    calls `AudioEngine.shared.scriptEnds(owner)` (`DGScript.cpp:179` `FEnd` semantics), resets
    presentation and invokes `onEventFinished?(eventId)`.
  - `rtPerform` (582-907) handles the 161 opcodes listed in section 4: audio (`PlayBGM`/`StopBGM`/
    `SetBGMVolume`/`PlaySE`/`StopSE`, with the scene `owner` passed for `ScriptEnds`), dialogue and
    voice (`Dialogue`, `VoiceSyncDialogue`, `DialogueNoVoice`, `AcceptDialogue`, `ChoiceDialogue`),
    `WaitNext`/`WaitChoice`/`WaitConfirm`, fades/white-out/dark/noise, comic start/end/image/move/
    overlay/chroma/blackout/flipbook, movies/fullscreen movies/`WaitMovieTime`/`WaitFullscreenMovie`/
    `HideFullscreenMovie`, `PlayStaffRoll`, ending card (`ShowEnding`/`HideEnding`),
    `AchieveEnding` (sets `G.endings`/`G.endings_run`/`dgProgress.endings`, unlocks challenge for
    ID >= 10, records `endingAchieved`, `save_run()`), retry flags, `ShowGrowthScreen*` (optional
    `onShowGrowth` hook, otherwise non-blocking), `ShowLevelUp`, `ShowBlackBelt` panel,
    `ShowTutorial`/`ShowItemGet` panels, `AdvanceChallengeRounds` (`challenge_skip` + `sync_progress`),
    `Log`, player-control hooks, and acknowledged stage/HUD/Fam/board/camera/glasses ops.
  - Clean hooks for G05/G06: `onEventFinished`, `endingAchieved`, `retryFrom`, `onShowGrowth`,
    `onPlayerControl`; `EventScene` remains usable standalone via `presentEvent` or directly.
- `Sources/AudioEngine.swift` (594 lines; G04 one-line behavior fix)
  - `scriptPlayBGM` (460-468) now passes `owner: keepAfterScript ? 0 : owner` to `eventBGM`,
    matching `DGScript.cpp:731`: `PlayBGM` without `bKeepAfterScriptEnd` is owned by the current run
    (so `ScriptEnds` stops it), while `bKeepAfterScriptEnd` uses owner 0 (kept after script end).
    Native callers still pass the default `owner: 0`, so their existing behavior is unchanged.

### 2.2 Flow/Match integration edits

- `Sources/Flow.swift` (1775 lines; native 1693 + G04 82 lines)
  - `eventScene: EventScene?` retained on `StageVC` (151-152); `clearStage()` clears its callback,
    cancels and releases it (306-308).
  - Debug `DG_SCREEN` cases (200-204): `event` runs `DG_EVENT` (default `CS_EVENT_010_00`) with
    eventId `debug:<name>`, `ending` runs `CS_Battle_GameOver` with eventId `debug:ending`.
    Existing `DG_SCREEN` cases, `DG_RESULT`, `DG_LEVEL`, `DG_DIFFICULTY`, `DG_STEP`, `DG_INSTANT`,
    `DG_EVENT_AUTO`, `DG_EVENT_TRACE`, `DG_AUTO` hooks are preserved.
  - `startMatch` installs `bv.postMatchEvent` (1634-1639) so post-match scripts run via
    `presentEvents(..., preserveStage: true)` over the battle stage and return to `MatchUI` for
    Growth/SearchSetup.
  - `presentEvent` (1650-1683): one root script through `EventScene`; with `preserveStage: true`
    the battle view stays underneath and `current` is restored after cancel; completion calls
    `dgEventFinished(id)` then optional `onFinish` or `afterEventScript` (debug runs return to title).
  - `presentEvents` (1686-1696): sequential root scripts with the same flags; `then` runs after the
    last script.
  - `dgEventFinished` (1700-1702): central log/hook with `endingAchieved`/`retryFrom` for G05/G06.
- `Sources/MatchUI.swift` (3371 lines; native 3315 + G04 56 lines)
  - `BattleView.postMatchEvent: ((_ scripts: [String], _ flags: [String: Double], _ then: @escaping () -> Void) -> Void)?`
    (72-74).
  - `matchEnd` (2082-2205) routes:
    - Win: coins/`add_coins`, `fam_won`/`search_win` before scripts (same as `DGMatch.cpp:144`);
      first win `!G.challenge && G.level == 1 && !G.fam_won` -> `CS_EVENT_010_00`, else
      `CS_Battle_Win`; flags `["bOverkill": w.overkill ? 1 : 0, "bSealed": 0]`. After scripts
      `setupAfterWin()` then `growth(bOver: false)` then `onNextLevel` (next match).
    - Lose (`G.lives > 0`): `CS_Battle_Lose`; after scripts `setupAfterLose()` then `growth(bOver: false)`
      then `onNextLevel`.
    - Game over (`G.lives <= 0`): `["CS_EVENT_020_00", "CS_Battle_GameOver"]` in order; flags
      `0/0`. After scripts: ensure ending 1 only if scripts did not record it
      (`progressionAchieveEnding(1)` fallback), `save_run()`, `growth(bOver: true)`, result 1 title /
      result 2 rematch.
    - Draw: coins/`add_coins`, `CS_Battle_Draw`, then `onRematch` (RestartMainGame stand-in).
    - If `postMatchEvent == nil`, the previous native collapsed-audio path remains as a fallback
      (new lines 2116-2122, 2152-2160, 2176-2181, 2194-2203), so contexts that don't install the gate keep the old
      stand-in behavior.
  - `setupAfterWin()` (2209-2220) / `setupAfterLose()` (2224-2235) contain the former inline
    `SearchSetup` logic (`level_won`/`search_begin`, `lives -= 1`, `musicLevel(1)`, `SwitchPhase`,
    `searchMusic(bWin:)`, `where_ = 1`, `in_room = false`, `save_run()`, trace logs).
  - `postMatchThen` (2239-2241) calls the installed gate or `then` directly.

### 2.3 Post-match routing and duplicate-avoidance

- Scripts are now the source of post-match dialogue, event audio, ending cards, and `AchieveEnding`
  state. In the gated path native `matchEnd` no longer plays the duplicated `me002`/`me004`/
  `Playerlimit`/`bgm200`/`bgm150_2` or calls `progressionAchieveEnding(1)` unconditionally; those
  remain only in the no-gate fallback.
- `victory_coins`/`add_coins` and `fam_won`/`search_win` still run before the scripts, matching
  `DGMatch.cpp:144,153`. `level_won`/`search_begin`/`save_run` (win) and `lives--`/`search_begin`/
  `save_run` (lose) run **after** the scripts, also matching `DGMatch.cpp:146,151` and preserving
  `KeyItemsReturnOnWin`/`AdvanceConditionMetOnWin`/`RemainLife` pre-transition reads.
- `bOverkill` is forwarded from `victory_coins().overkill` so `FamOverkill` branches in
  `CS_EVENT_010_00`/`CS_Battle_Win` take the same paths. `bSealed` is not computed by `MatchUI`
  today (always 0); it is only used by `CS_Battle_Cheers`, which is not a post-match route here.
- `CS_EVENT_020_00`'s `PlayBGM bgm200 {"bKeepAfterScriptEnd": true}` now gets owner 0, so the tune
  survives the scene's `ScriptEnds` into `Growth`, matching `DGUI`/`DGScript.cpp:731`.
- `ShowEnding`/`HideEnding` and `PlayStaffRoll` are rendered by `EventScene`; the ending scripts'
  `PlayStaffRoll`/`RetryFrom*`/`ShowGrowthScreen*` hooks are exposed to G05 via `EventScene`.

### 2.4 Opening flow (preserved)

The native phone `Flow` opening sequence is **not rewritten** for G04: title -> new/continue ->
`showComicOpen`/`showComicKeys`/corridor/walk/bar/glass/comic080/laugh/tempt/fullCG -> match remains
the verified hand-built path, with its existing comments referencing `CS_EVENT_000_00`,
`CS_EVENT_000_01`, `CS_Comic_*`, `CS_Title_*`. Reason: the opening drives 3D walk/bar actors, camera,
movies and HUD layers (`SpawnActor`, `WarpPlayer`, `SetPlayerLocation`, `PlayMovie`, camera/board
opcodes) that `EventScene` only acknowledges because those 3D stages are outside `EventScene`'s
2D/UI host. Data-driven execution of the same opening/event scripts is available for verification
through `DG_SCREEN=event DG_EVENT=CS_EVENT_000_00` (and `CS_EVENT_000_01`), and `CS_EVENT_000_00`'s
confirm/dialogue/comic/audio/fade parts run in `EventScene`, but switching the live opening to
`EventScene` would lose the verified 3D opening presentation. This is an intentional,
evidence-backed difference to disclose until G08/G02 stage integration replaces those ack-only ops.

## 3. Opcode coverage

Summary from `python g04_check.py` (see section 6):
- 126 scripts, 3468 `do` instructions, 165 distinct `do` opcodes.
- Runtime core (3): `RunScript`, `Wait`, `WaitScriptTime`.
- `EventScene` handled (161 opcodes, 2873 instructions): 0 duplicate case labels and 0 case labels
  missing from `Scripts.json`.
- Unsupported and logged (1 opcode, 1 instruction):
  `PlaySequence` at `CS_Search_StartFromLose#9` (`LS_PukePlayer`). `EventScene` returns `false`;
  `ScriptRuntime` logs `DGRuntime: unsupported opcode PlaySequence at CS_Search_StartFromLose#9`
  and continues with the remaining commands (never silently skipped).
- Acknowledged-only opcodes (3D stage/board/Fam/player/camera/glasses/misc ops, plus
  `ShowLevelUp`, `StartSearchMode`, `ResumeSearchMode`, `StartMainGame`, `EndMainGame`,
  `RestartMainGame`, `ShowDeathCall`/`HideDeathCall`, `ShowSoulResult`/`ShowRabbitMemo`/`ShowTipsList`,
  `ApproveLevelAdvance`, `ApplyBattleStartBonus`, `ShowLevelRoundBanner`, `CallFunction`,
  `ShowInputGuide`/`HideInputGuide`/`UseBarDrink`, `SetVoiceEffect`/`ClearVoiceEffect`, `WaitEvent`)
  are logged with `DG_EVENT_TRACE`; they complete the script step without rendering the 3D/Fam
  visual. `ShowGrowthScreen*` invokes `onShowGrowth` when installed and otherwise logs and continues
  without blocking. `EnablePlayerControl`/`DisablePlayerControl`/`LockInput` forward
  `onPlayerControl` (`Flow` does not install it in post-match yet).

Full per-opcode table (165 opcodes, alphabetical by use count; `Main location` is the
`Scripts.json` first occurrence for the unsupported row and the `EventScene.swift` / `ScriptRuntime.swift`
case line otherwise; "ack only" = acknowledged-only set described above):

| Opcode | Uses | Handler | Main location |
|---|---:|---|---|
| `Dialogue` | 978 | EventScene (visual/UI/audio/state) | `EventScene.swift:616` |
| `Wait` | 429 | Runtime core | `ScriptRuntime.swift:338` |
| `PlaySearchFamAnim` | 309 | EventScene (ack only) | `EventScene.swift:886` |
| `FadeIn` | 247 | EventScene (visual/UI/audio/state) | `EventScene.swift:636` |
| `RunScript` | 153 | Runtime core | `ScriptRuntime.swift:323` |
| `PlaySE` | 116 | EventScene (visual/UI/audio/state) | `EventScene.swift:601` |
| `PlayFamAnim` | 95 | EventScene (ack only) | `EventScene.swift:886` |
| `FadeOut` | 74 | EventScene (visual/UI/audio/state) | `EventScene.swift:643` |
| `SetCameraOffset` | 65 | EventScene (ack only) | `EventScene.swift:886` |
| `SetBGMVolume` | 59 | EventScene (visual/UI/audio/state) | `EventScene.swift:595` |
| `ChangeComicImage` | 58 | EventScene (visual/UI/audio/state) | `EventScene.swift:679` |
| `DialogueNoVoice` | 42 | EventScene (visual/UI/audio/state) | `EventScene.swift:618` |
| `PlayBGM` | 38 | EventScene (visual/UI/audio/state) | `EventScene.swift:586` |
| `ResetDepthOfField` | 34 | EventScene (ack only) | `EventScene.swift:886` |
| `WaitNext` | 34 | EventScene (visual/UI/audio/state) | `EventScene.swift:620` |
| `ComicBlackOut` | 31 | EventScene (visual/UI/audio/state) | `EventScene.swift:703` |
| `SetComicDialoguePosition` | 24 | EventScene (visual/UI/audio/state) | `EventScene.swift:710` |
| `StopBGM` | 24 | EventScene (visual/UI/audio/state) | `EventScene.swift:592` |
| `WaitChoice` | 22 | EventScene (visual/UI/audio/state) | `EventScene.swift:624` |
| `StartMainGame` | 18 | EventScene (ack only) | `EventScene.swift:865` |
| `HideSearchFam` | 17 | EventScene (ack only) | `EventScene.swift:886` |
| `StartComic` | 16 | EventScene (visual/UI/audio/state) | `EventScene.swift:668` |
| `CallFunction` | 13 | EventScene (ack only) | `EventScene.swift:876` |
| `PlayMovie` | 13 | EventScene (visual/UI/audio/state) | `EventScene.swift:756` |
| `HideSubLevel` | 12 | EventScene (ack only) | `EventScene.swift:886` |
| `VoiceSyncDialogue` | 12 | EventScene (visual/UI/audio/state) | `EventScene.swift:616` |
| `WaitScriptTime` | 12 | Runtime core | `ScriptRuntime.swift:338` |
| `AchieveEnding` | 11 | EventScene (visual/UI/audio/state) | `EventScene.swift:807` |
| `HideComicBlackOut` | 11 | EventScene (visual/UI/audio/state) | `EventScene.swift:707` |
| `HideEnding` | 11 | EventScene (visual/UI/audio/state) | `EventScene.swift:820` |
| `PlayPlayerAnim` | 11 | EventScene (ack only) | `EventScene.swift:886` |
| `ShowEnding` | 11 | EventScene (visual/UI/audio/state) | `EventScene.swift:817` |
| `WaitChoiceWithHelp` | 11 | EventScene (visual/UI/audio/state) | `EventScene.swift:624` |
| `HideFrame` | 10 | EventScene (ack only) | `EventScene.swift:886` |
| `ResetVignette` | 10 | EventScene (ack only) | `EventScene.swift:886` |
| `SetPlayerLocation` | 10 | EventScene (ack only) | `EventScene.swift:886` |
| `SetPlayerRotation` | 10 | EventScene (ack only) | `EventScene.swift:886` |
| `ShowSubLevel` | 10 | EventScene (ack only) | `EventScene.swift:886` |
| `EnableDrunkEffect` | 9 | EventScene (ack only) | `EventScene.swift:886` |
| `PlayFullscreenMovie` | 9 | EventScene (visual/UI/audio/state) | `EventScene.swift:769` |
| `SetDrunkEffectLevel` | 9 | EventScene (ack only) | `EventScene.swift:886` |
| `SetKeyItemDisplayHidden` | 9 | EventScene (ack only) | `EventScene.swift:886` |
| `SetVignette` | 9 | EventScene (ack only) | `EventScene.swift:886` |
| `CameraShake` | 8 | EventScene (ack only) | `EventScene.swift:886` |
| `HideWhiteOut` | 8 | EventScene (visual/UI/audio/state) | `EventScene.swift:653` |
| `RemoveAllGlasses` | 8 | EventScene (ack only) | `EventScene.swift:886` |
| `SetDepthOfField` | 8 | EventScene (ack only) | `EventScene.swift:886` |
| `ShowBlackBelt` | 8 | EventScene (visual/UI/audio/state) | `EventScene.swift:844` |
| `ShowGrowthScreen` | 8 | EventScene (hook/ack) | `EventScene.swift:833` |
| `SpawnEffect` | 8 | EventScene (ack only) | `EventScene.swift:886` |
| `WhiteOut` | 8 | EventScene (visual/UI/audio/state) | `EventScene.swift:649` |
| `HideBoard` | 7 | EventScene (ack only) | `EventScene.swift:886` |
| `HideCoin` | 6 | EventScene (ack only) | `EventScene.swift:886` |
| `MoveComicImage` | 6 | EventScene (visual/UI/audio/state) | `EventScene.swift:691` |
| `PlayFamAnimNoVoice` | 6 | EventScene (ack only) | `EventScene.swift:886` |
| `ReleaseWinCamera` | 6 | EventScene (ack only) | `EventScene.swift:886` |
| `RetryFromSearchOnRetry` | 6 | EventScene (visual/UI/audio/state) | `EventScene.swift:827` |
| `SetCameraFOV` | 6 | EventScene (ack only) | `EventScene.swift:886` |
| `ShowItemGet` | 6 | EventScene (visual/UI/audio/state) | `EventScene.swift:854` |
| `ShowSearchFam` | 6 | EventScene (ack only) | `EventScene.swift:886` |
| `ShowTutorial` | 6 | EventScene (visual/UI/audio/state) | `EventScene.swift:850` |
| `StartSearchMode` | 6 | EventScene (ack only) | `EventScene.swift:862` |
| `EnablePlayerControl` | 5 | EventScene (hook/ack) | `EventScene.swift:878` |
| `SetChallengeBGMLevel` | 5 | EventScene (visual/UI/audio/state) | `EventScene.swift:598` |
| `SetFamInRoom` | 5 | EventScene (ack only) | `EventScene.swift:886` |
| `ShowBoard` | 5 | EventScene (ack only) | `EventScene.swift:886` |
| `SpawnActor` | 5 | EventScene (ack only) | `EventScene.swift:886` |
| `StopEffect` | 5 | EventScene (ack only) | `EventScene.swift:886` |
| `TiltBoard` | 5 | EventScene (ack only) | `EventScene.swift:886` |
| `WarpPlayer` | 5 | EventScene (ack only) | `EventScene.swift:886` |
| `AddCoinBattleWin` | 4 | EventScene (ack only) | `EventScene.swift:886` |
| `AddGlass` | 4 | EventScene (ack only) | `EventScene.swift:886` |
| `AdvanceChallengeRounds` | 4 | EventScene (visual/UI/audio/state) | `EventScene.swift:867` |
| `ClearVoiceEffect` | 4 | EventScene (ack only) | `EventScene.swift:612` |
| `EndComic` | 4 | EventScene (visual/UI/audio/state) | `EventScene.swift:671` |
| `HideSelectGlassGuide` | 4 | EventScene (ack only) | `EventScene.swift:886` |
| `MarkTipAcquired` | 4 | EventScene (ack only) | `EventScene.swift:886` |
| `ResetCameraOffset` | 4 | EventScene (ack only) | `EventScene.swift:886` |
| `SetVoiceEffect` | 4 | EventScene (ack only) | `EventScene.swift:612` |
| `StopEffectImmediate` | 4 | EventScene (ack only) | `EventScene.swift:886` |
| `StopSE` | 4 | EventScene (visual/UI/audio/state) | `EventScene.swift:608` |
| `WaitFullscreenMovie` | 4 | EventScene (visual/UI/audio/state) | `EventScene.swift:782` |
| `WaitSelectGlass` | 4 | EventScene (ack only) | `EventScene.swift:886` |
| `AcceptDialogue` | 3 | EventScene (visual/UI/audio/state) | `EventScene.swift:618` |
| `CountUpFamAlcoholMax` | 3 | EventScene (ack only) | `EventScene.swift:886` |
| `DestroyActor` | 3 | EventScene (ack only) | `EventScene.swift:886` |
| `HideFullscreenMovie` | 3 | EventScene (visual/UI/audio/state) | `EventScene.swift:789` |
| `MarkPaintingSeen` | 3 | EventScene (ack only) | `EventScene.swift:886` |
| `SetGlassLabel` | 3 | EventScene (ack only) | `EventScene.swift:886` |
| `SetPlayerInFamRoom` | 3 | EventScene (ack only) | `EventScene.swift:886` |
| `ShowComicChromaKey` | 3 | EventScene (visual/UI/audio/state) | `EventScene.swift:724` |
| `ShowComicFlipbook` | 3 | EventScene (visual/UI/audio/state) | `EventScene.swift:794` |
| `ShowGlowImage` | 3 | EventScene (visual/UI/audio/state) | `EventScene.swift:734` |
| `ShowLevelUp` | 3 | EventScene (ack only) | `EventScene.swift:842` |
| `ShowOverkillBonus` | 3 | EventScene (ack only) | `EventScene.swift:886` |
| `ShowSelectGlassGuide` | 3 | EventScene (ack only) | `EventScene.swift:886` |
| `WaitCameraFade` | 3 | EventScene (ack only) | `EventScene.swift:886` |
| `Achievement` | 2 | EventScene (ack only) | `EventScene.swift:886` |
| `BoardEndFaceToCamera` | 2 | EventScene (ack only) | `EventScene.swift:886` |
| `BoardFaceToCamera` | 2 | EventScene (ack only) | `EventScene.swift:886` |
| `EndBoardDrinkPreview` | 2 | EventScene (ack only) | `EventScene.swift:886` |
| `HideNoise` | 2 | EventScene (visual/UI/audio/state) | `EventScene.swift:664` |
| `HideOverkillBonus` | 2 | EventScene (ack only) | `EventScene.swift:886` |
| `HidePlayerAnim` | 2 | EventScene (ack only) | `EventScene.swift:886` |
| `HideScreenImage` | 2 | EventScene (visual/UI/audio/state) | `EventScene.swift:730` |
| `LockInput` | 2 | EventScene (hook/ack) | `EventScene.swift:880` |
| `Log` | 2 | EventScene (visual/UI/audio/state) | `EventScene.swift:873` |
| `PlayFamAnimKeepCamera` | 2 | EventScene (ack only) | `EventScene.swift:886` |
| `PlaySkillMovie` | 2 | EventScene (visual/UI/audio/state) | `EventScene.swift:756` |
| `PlayStaffRoll` | 2 | EventScene (visual/UI/audio/state) | `EventScene.swift:802` |
| `PreloadClass` | 2 | EventScene (ack only) | `EventScene.swift:886` |
| `PreloadFamAnim` | 2 | EventScene (ack only) | `EventScene.swift:886` |
| `PreloadMovie` | 2 | EventScene (ack only) | `EventScene.swift:886` |
| `PrepareBoardDrinkPreview` | 2 | EventScene (ack only) | `EventScene.swift:886` |
| `RecordOneNight` | 2 | EventScene (ack only) | `EventScene.swift:886` |
| `RetryFromPreviousSearchOnRetry` | 2 | EventScene (visual/UI/audio/state) | `EventScene.swift:829` |
| `SetPresentationLevel` | 2 | EventScene (ack only) | `EventScene.swift:886` |
| `SetScreenDark` | 2 | EventScene (visual/UI/audio/state) | `EventScene.swift:656` |
| `ShowComicImageOverlay` | 2 | EventScene (visual/UI/audio/state) | `EventScene.swift:721` |
| `ShowGrowthScreenLeftOnly` | 2 | EventScene (hook/ack) | `EventScene.swift:833` |
| `ShowMainGameHud` | 2 | EventScene (ack only) | `EventScene.swift:886` |
| `ShowNoise` | 2 | EventScene (visual/UI/audio/state) | `EventScene.swift:662` |
| `ShowScreenImage` | 2 | EventScene (visual/UI/audio/state) | `EventScene.swift:727` |
| `StartComicNoSkip` | 2 | EventScene (visual/UI/audio/state) | `EventScene.swift:668` |
| `WaitMovieTime` | 2 | EventScene (visual/UI/audio/state) | `EventScene.swift:774` |
| `WaitPickKeyItems` | 2 | EventScene (ack only) | `EventScene.swift:886` |
| `AddCoin` | 1 | EventScene (ack only) | `EventScene.swift:886` |
| `ApplyBattleStartBonus` | 1 | EventScene (ack only) | `EventScene.swift:871` |
| `ApproveLevelAdvance` | 1 | EventScene (ack only) | `EventScene.swift:871` |
| `ArrangeGlassesSymmetric` | 1 | EventScene (ack only) | `EventScene.swift:886` |
| `BreakAllGlasses` | 1 | EventScene (ack only) | `EventScene.swift:886` |
| `ChoiceDialogue` | 1 | EventScene (visual/UI/audio/state) | `EventScene.swift:618` |
| `ClearFamRoomMorningTalk` | 1 | EventScene (ack only) | `EventScene.swift:886` |
| `DisablePlayerControl` | 1 | EventScene (hook/ack) | `EventScene.swift:880` |
| `EndMainGame` | 1 | EventScene (ack only) | `EventScene.swift:865` |
| `HideDeathCall` | 1 | EventScene (ack only) | `EventScene.swift:823` |
| `HideGlowImages` | 1 | EventScene (visual/UI/audio/state) | `EventScene.swift:750` |
| `HideInputGuide` | 1 | EventScene (ack only) | `EventScene.swift:882` |
| `PauseMovie` | 1 | EventScene (visual/UI/audio/state) | `EventScene.swift:766` |
| `PlayFamTrickCutIn` | 1 | EventScene (ack only) | `EventScene.swift:886` |
| `PlayFullscreenFlipbook` | 1 | EventScene (visual/UI/audio/state) | `EventScene.swift:794` |
| `PlaySequence` | 1 | **Unsupported (logged)** | `EventScene.swift:904` / `ScriptRuntime.swift:369-372` |
| `PreloadFamTrickCutIn` | 1 | EventScene (ack only) | `EventScene.swift:886` |
| `RadialBlur` | 1 | EventScene (ack only) | `EventScene.swift:886` |
| `ResetScreenDark` | 1 | EventScene (visual/UI/audio/state) | `EventScene.swift:659` |
| `RestartMainGame` | 1 | EventScene (ack only) | `EventScene.swift:865` |
| `ResumeSearchMode` | 1 | EventScene (ack only) | `EventScene.swift:862` |
| `RetryFromLastBattleOnRetry` | 1 | EventScene (visual/UI/audio/state) | `EventScene.swift:825` |
| `SetActorTexture` | 1 | EventScene (ack only) | `EventScene.swift:886` |
| `SetFamRoomDocumentsRead` | 1 | EventScene (ack only) | `EventScene.swift:886` |
| `SetGoddessFragmentDisplayHidden` | 1 | EventScene (ack only) | `EventScene.swift:886` |
| `ShowBoardDrinkPreview` | 1 | EventScene (ack only) | `EventScene.swift:886` |
| `ShowBoardPlayerAlcoholMaxPreview` | 1 | EventScene (ack only) | `EventScene.swift:886` |
| `ShowDeathCall` | 1 | EventScene (ack only) | `EventScene.swift:823` |
| `ShowInputGuide` | 1 | EventScene (ack only) | `EventScene.swift:882` |
| `ShowLevelRoundBanner` | 1 | EventScene (ack only) | `EventScene.swift:871` |
| `ShowRabbitMemo` | 1 | EventScene (ack only) | `EventScene.swift:858` |
| `ShowSoulResult` | 1 | EventScene (ack only) | `EventScene.swift:858` |
| `ShowTipsList` | 1 | EventScene (ack only) | `EventScene.swift:858` |
| `StopFullscreenFlipbook` | 1 | EventScene (visual/UI/audio/state) | `EventScene.swift:797` |
| `StopMovie` | 1 | EventScene (visual/UI/audio/state) | `EventScene.swift:761` |
| `UseBarDrink` | 1 | EventScene (ack only) | `EventScene.swift:882` |
| `VanishActor` | 1 | EventScene (ack only) | `EventScene.swift:886` |
| `WaitConfirm` | 1 | EventScene (visual/UI/audio/state) | `EventScene.swift:629` |
| `WaitEvent` | 1 | EventScene (ack only) | `EventScene.swift:632` |

## 4. Scripts covered / runnable

All 126 scripts in `Scripts.json` are loadable by `ScriptLib` and runnable through
`Flow.presentEvent` / `EventScene.run` (or the debug routes `DG_SCREEN=event DG_EVENT=<name>`).
The only script that logs an unsupported opcode during execution is `CS_Search_StartFromLose`
(`PlaySequence` at `#9`); every other `do` opcode in every script is either runtime-core or has an
`EventScene` case (visual/state, hook, or acknowledged-only). Scripts routed by post-match code:
`CS_EVENT_010_00`, `CS_Battle_Win` (nested `RunScript`: `CS_EVENT_GoddessFragment_00`,
`CS_EVENT_CHALLENGE_100_00`, `CS_EVENT_230_00`, `CS_EVENT_110_00`, `CS_EVENT_110_01`,
`CS_EVENT_080_00`, and through `CS_EVENT_CHALLENGE_100_00` ending/credits scripts),
`CS_Battle_Lose`, `CS_Battle_Draw`, `CS_EVENT_020_00` (nested `CS_EVENT_020_Vomit`,
`CS_Comic_*`), `CS_Battle_GameOver`. Challenge/tutorial route available via `DG_SCREEN=challenge`
and `CS_EVENT_CHALLENGE_000_00`. Opening/legacy hand-built paths reference `CS_EVENT_000_00`,
`CS_EVENT_000_01`, `CS_Comic_*`, `CS_Title_*`.

| Group | Scripts | Names |
|---|---:|---|
| Group | Scripts | Names |
|---|---|---|
| `CS_Battle_*` / Battle | 20 | `CS_Battle_Bottle_Cancel`, `CS_Battle_Bottle_Confirm`, `CS_Battle_Bottle_Wait_Select`, `CS_Battle_Cheers`, `CS_Battle_Draw`, `CS_Battle_Drink_High`, `CS_Battle_Drink_Low`, `CS_Battle_FamRule_CutIn`, `CS_Battle_FamRule_Suggest`, `CS_Battle_GameOver`, `CS_Battle_Glass_Selected`, `CS_Battle_Glass_Wait_Select`, `CS_Battle_Judge_Start`, `CS_Battle_Lose`, `CS_Battle_Pose`, `CS_Battle_Start`, `CS_Battle_Trick_PukeyKiss_AfterCheer`, `CS_Battle_Trick_Select_End`, `CS_Battle_Trick_Wait_Select`, `CS_Battle_Win` |
| `CS_Comic_*` / Comic | 9 | `CS_Comic_Enter`, `CS_Comic_EnterToMovie`, `CS_Comic_Exit`, `CS_Comic_ExitToSetup`, `CS_Comic_ImageIn`, `CS_Comic_ImageOut`, `CS_Comic_ImageOutToMovie`, `CS_Comic_MovieOut`, `CS_Comic_MovieToMovie` |
| `CS_EVENT_*` / EVENT | 37 | `CS_EVENT_000_00`, `CS_EVENT_000_01`, `CS_EVENT_010_00`, `CS_EVENT_010_01`, `CS_EVENT_020_00`, `CS_EVENT_020_Vomit`, `CS_EVENT_030_00`, `CS_EVENT_040_00`, `CS_EVENT_040_01`, `CS_EVENT_050_00`, `CS_EVENT_060_01`, `CS_EVENT_070_00`, `CS_EVENT_070_01`, `CS_EVENT_080_00`, `CS_EVENT_090_00`, `CS_EVENT_090_01`, `CS_EVENT_100_00`, `CS_EVENT_110_00`, `CS_EVENT_110_01`, `CS_EVENT_110_03`, `CS_EVENT_120_00`, `CS_EVENT_200_00`, `CS_EVENT_220_00`, `CS_EVENT_220_01`, `CS_EVENT_230_00`, `CS_EVENT_CHALLENGE_000_00`, `CS_EVENT_CHALLENGE_100_00`, `CS_EVENT_END02_00`, `CS_EVENT_END03_00`, `CS_EVENT_END05_00`, `CS_EVENT_END06_00`, `CS_EVENT_END07_00`, `CS_EVENT_END07_01`, `CS_EVENT_END08_00`, `CS_EVENT_END09_00`, `CS_EVENT_END10_00`, `CS_EVENT_GoddessFragment_00` |
| `CS_FamAnim_*` / FamAnim | 8 | `CS_FamAnim_Drink_Final_C_00`, `CS_FamAnim_Drink_Strong_A_00`, `CS_FamAnim_Drink_Strong_B_00`, `CS_FamAnim_Drink_Strong_C_00`, `CS_FamAnim_Drink_Weak_A_00`, `CS_FamAnim_Drink_Weak_B_00`, `CS_FamAnim_Drink_Weak_C_00`, `CS_FamAnim_Win_00` |
| `CS_Menu_*` / Menu | 1 | `CS_Menu_Exit` |
| `CS_Search_*` / Search | 26 | `CS_Search_AcquireSoul`, `CS_Search_BarDrink`, `CS_Search_BarDrinkTalk`, `CS_Search_BarDrink_CheersVoice`, `CS_Search_BarDrink_DrinkVoice`, `CS_Search_Continue`, `CS_Search_DoorToBar`, `CS_Search_DoorToToilet`, `CS_Search_FamRoomDocuments`, `CS_Search_FamRoomDoor`, `CS_Search_FamRoomExit`, `CS_Search_FamRoomMemo`, `CS_Search_FamTalk_Normal`, `CS_Search_GetKey_Gold`, `CS_Search_GetKey_Silver`, `CS_Search_InteractSoul`, `CS_Search_KeyItem_GoddessFragment`, `CS_Search_KeyItem_Gold`, `CS_Search_KeyItem_Silver`, `CS_Search_Painting_Bar`, `CS_Search_Painting_FamRoom`, `CS_Search_Painting_Toilet`, `CS_Search_Rabbit`, `CS_Search_StartFromLose`, `CS_Search_StartFromWin`, `CS_Search_Tips` |
| `CS_Serach_*` / Serach | 1 | `CS_Serach_ConfirmFinishSearch` |
| `CS_Title_*` / Title | 4 | `CS_Title_Continue`, `CS_Title_Exit`, `CS_Title_NewGame`, `CS_Title_Settings` |
| `CS_Trick_*` / Trick | 20 | `CS_Trick_Breakthrough`, `CS_Trick_Breakthrough_Reaction`, `CS_Trick_Check`, `CS_Trick_Check_Reaction`, `CS_Trick_CoolDown`, `CS_Trick_CoolDown_Reaction`, `CS_Trick_DemonBlessing`, `CS_Trick_DemonBlessing_Reaction`, `CS_Trick_Doping`, `CS_Trick_Doping_Reaction`, `CS_Trick_HeavenHell`, `CS_Trick_HeavenHell_Reaction`, `CS_Trick_MadnessBell`, `CS_Trick_MadnessBell_Reaction`, `CS_Trick_PukeyKiss`, `CS_Trick_PukeyKiss_Reaction`, `CS_Trick_ResetShot`, `CS_Trick_ResetShot_Reaction`, `CS_Trick_TwoHand`, `CS_Trick_TwoHand_Reaction` |

## 5. Files changed (`file:line`)

Baseline comparison (`native/Sources` phone snapshot vs `Sources`, via `tmp_diffmap.py`/`difflib`)
found only the hunks below in existing files, plus the new G04 files:

| File | Lines | Change |
|---|---:|---|
| `Sources/ScriptParser.swift` | 1-195 | New: `ScriptCmd` model/accessors (`6-131`), `ScriptLib` cache loader (`136-195`); `textArg` uses phone `TextDB` (`98-108`). |
| `Sources/ScriptRuntime.swift` | 1-552 | New: values/args/frame/host (`7-58`), condition parser (`66-194`), `ScriptRuntime` start/stop/pump (`197-403`), conditions/`Value` (`407-552`). |
| `Sources/EventScene.swift` | 1-967 | New: event host class (`15`), lifecycle/run/cancel (`79-159`), `scriptDone` hook (`203-212`), dialogue/choice/panel/ending/staff/confirm (`262-578`, `930-967`), `rtPerform` dispatch (`582-907`), image helpers (`909-929`). |
| `Sources/AudioEngine.swift` | 459-468 | `scriptPlayBGM` owner semantics fixed to `keepAfterScript ? 0 : owner` (`467`). |
| `Sources/Flow.swift` | 151-152 | New `eventScene: EventScene?` field. |
| | 200-204 | `DG_SCREEN=event`/`ending` debug cases. |
| | 306-308 | `clearStage` cancels/clears `eventScene`. |
| | 1634-1639 | `startMatch` installs `bv.postMatchEvent` gate. |
| | 1645-1709 | New `presentEvent` (`1650-1683`), `presentEvents` (`1686-1696`), `dgEventFinished` (`1700-1702`), `afterEventScript` (`1704-1709`). |
| `Sources/MatchUI.swift` | 72-74 | New `postMatchEvent` property. |
| | 2082-2205 | `matchEnd` routes win/lose/game-over/draw through `postMatchEvent` with fallback; duplicate native post-match audio/ending bypassed when gate installed. |
| | 2207-2241 | New `setupAfterWin` (`2209-2220`), `setupAfterLose` (`2224-2235`), `postMatchThen` (`2239-2241`). |
| `G04_EVENT_SCRIPT_RUNTIME.md` | this file | Report. |

No phone task-progress files (`task*.txt`, `fuction.txt`, `overall.txt`, `set-progress.sh`,
queue/current-task files) were touched; no other agents' workspaces were modified.

## 6. Static checks (Windows only)

Commands run from `C:\agent-kit`:

1. `python g04_check.py > g04_check_new.txt` -> exit 0:
   ```
   scripts=126 do_instructions=3468 distinct_opcodes=165
   runtime_core=3 ['RunScript', 'Wait', 'WaitScriptTime']
   eventscene_handled=161 (2873 instructions)
   unsupported_logged=1 (1 instructions)
   duplicate_case_labels=[]
   case_labels_not_in_Scripts_json_or_core=[]
   ```
   and `UNSUPPORTED: 1 PlaySequence CS_Search_StartFromLose#9`.
2. `python parse_swift.py` (tree-sitter-swift grammar over all `Sources/*.swift`) ->
   `parsed 35 files; files with errors: 0`.
3. `python static_swift_check.py` (strips comments/strings, checks `{}`/`()`/`[]` balance and
   duplicate top-level nominal declarations) -> `checked 35 files`,
   `duplicate top-level nominal declarations: 0`, no `BALANCE` lines.
4. `python tmp_diffmap.py` (`difflib` against `native/Sources`) -> only the Flow/MatchUI/AudioEngine
   hunks listed in section 5; `ScriptParser.swift` (195), `ScriptRuntime.swift` (552) and
   `EventScene.swift` (967) are the new G04 files.
5. `python gen_report_tables.py` re-derives section 3/4 tables from `Resources/data/Scripts.json`
   and `Sources/EventScene.swift` (165 opcodes / 126 scripts).

Tools installed for checking: Python packages `tree-sitter` and `tree-sitter-swift`
(`python -m pip install tree-sitter tree-sitter-swift`); Python 3.12.10 was already present.
No Swift compiler exists on this Windows host (`Get-Command swift,swiftc` returned nothing).

## 7. PENDING MAC verification (not run here)

| # | Check | How | Expected / acceptance |
|---|---|---|---|
| 1 | Parse/typecheck | `xcrun swiftc -parse Sources/*.swift` (Mac workspace) | Clean, no errors. If `-parse` alone misses typechecking, `sh build.sh simulator` compiles all Sources with `-parse-as-library`. |
| 2 | Baseline opening unchanged | Simulator normal launch; title -> New Game -> comic -> door -> corridor -> walk -> bar -> glass -> comic080 -> laugh -> tempt -> fullCG -> match | Same verified screenshots/flow as before G04 (no regression from added fields/debug cases). |
| 3 | Direct event script (`CS_EVENT_010_00`) | Launch with `DG_SCREEN=event DG_EVENT=CS_EVENT_010_00 DG_EVENT_TRACE=1 DG_INSTANT=1` (env prefix via existing Mac harness / `SIMCTL_CHILD_` for simctl) | `EVE_010_000/010/020` dialogues with taps, `me002`/`bgm130`/fade audio and visuals, no `unsupported opcode` in log, `EventScene: finished CS_EVENT_010_00 event=debug:CS_EVENT_010_00`, returns to title. Repeat with `DG_EVENT=CS_Battle_Win`, `CS_Battle_Lose`, `CS_Battle_Draw`, `CS_EVENT_020_00`, `CS_Battle_GameOver` (also `DG_SCREEN=ending`). |
| 4 | Interactive input | `DG_SCREEN=event DG_EVENT=CS_EVENT_000_00` (`WaitConfirm`), `DG_EVENT=CS_EVENT_030_00` (`WaitChoice`), `DG_EVENT=CS_EVENT_CHALLENGE_000_00` (`ShowTutorial`, `Dialogue`) | Tap advances/finishes typing, choice buttons call `done` with `ResultIndex`, confirm buttons work, panels/skip behave; with `DG_EVENT_AUTO=1` all auto-run to finish. |
| 5 | First-win post-match | Fresh progress: `DG_SCREEN=match DG_RESULT=1 DG_INSTANT=1 DG_EVENT_AUTO=1 DG_EVENT_TRACE=1` | Log shows `DGRuntime: script CS_EVENT_010_00` -> `EventScene: finished CS_EVENT_010_00` -> `SearchSetup(true)` (level_won / search_begin / save_run) -> Growth -> next match. No duplicate `me002`/BGM or double `level_won`. |
| 6 | Later win + overkill | Existing save / second win with `DG_RESULT=1`, then `DG_RESULT=4` | `CS_Battle_Win` runs; `FamOverkill` appears only for `DG_RESULT=4`; overkill dialogue paths do not crash; Growth/next match follows. |
| 7 | Lose | Match with `lives > 1`, `DG_RESULT=2 DG_INSTANT=1 DG_EVENT_AUTO=1` | `CS_Battle_Lose` dialogue/audio (`me004`, `bgm150_2`) plays, then `SearchSetup(false)` decrements lives once and saves; Growth then next match. |
| 8 | Game over | Match at 1 life with `DG_RESULT=2` (or existing near-zero-life save) | `CS_EVENT_020_00` (comic/dialogue/`bgm200` kept) -> `CS_Battle_GameOver` (`T_ENDING_000` card, `AchieveEnding 1`, hide ending, end fade) -> Growth over -> title (choice 1) / rematch (choice 2). `dgProgress.endings` contains 1 and `G.endings` bit 1 set once. |
| 9 | Draw | `DG_RESULT=3 DG_INSTANT=1 DG_EVENT_AUTO=1` | `CS_Battle_Draw` dialogue/audio then rematch via `onRematch`; `add_coins` applied once. |
| 10 | Challenge | `DG_SCREEN=challenge DG_RESULT=4` (final/advance conditions) and `DG_SCREEN=event DG_EVENT=CS_EVENT_CHALLENGE_000_00` | Challenge match/ending routes through `CS_Battle_Win` -> nested `CS_EVENT_CHALLENGE_100_00` (and ending scripts) without crash; tutorial/ending views render or log as disclosed. |
| 11 | Unsupported opcode logging | `DG_SCREEN=event DG_EVENT=CS_Search_StartFromLose DG_EVENT_TRACE=1` | Log contains `DGRuntime: unsupported opcode PlaySequence at CS_Search_StartFromLose#9`, script still completes; no silent skip. |
| 12 | Audio owner semantics | Listen on first win (`CS_EVENT_010_00`): `PlayBGM bgm130`, `StopBGM`/`SetBGMVolume` owner reset; game over: `bgm200` persists onto Growth (`bKeepAfterScriptEnd`, owner 0) until next music | No stuck/missing BGM after script end; `ScriptEnds` stops non-keep event BGM and restores level 1. |
| 13 | Existing debug hooks | `DG_SCREEN=match`, `tutorial`, `challenge`, `bar`, `settings`, `DG_RESET_PROGRESS`, `DG_NOPERSIST`, `DG_HOLD_*`, `DG_DBG_RESULT` | Behavior unchanged except post-match now driven by scripts. |

Screenshots/logs from these runs must be captured on the Mac/simulator host; none are claimed here.

## 8. Disclosures, deviations and remaining gaps

1. **Mac compilation/runtime unverified**: there is no Swift compiler, Xcode or simulator on this
   Windows host. Only Python structural checks and tree-sitter parsing were run; `xcrun swiftc -parse`
   / `build.sh simulator` / simulator runs remain **PENDING MAC**.
2. **Growth/Search ordering inside post-match scripts**: original `CS_EVENT_010_00`/`CS_Battle_Win`
   call `ShowLevelUp` (blocks on `Growth`) and `StartSearchMode` (`SearchSetup` then the Search
   scene) mid-script. In the port, `ShowLevelUp` and `StartSearchMode` are acknowledged-only in
   `EventScene`; `MatchUI` runs the whole post-match script first, then `setupAfterWin/Lose()` and
   `growth()`. Conditions are evaluated on the same pre-transition state (`level_won`, `lives--`,
   `save_run` still happen after the script), but tail instructions after `StartSearchMode` /
   `ShowLevelUp` execute before the Growth UI/SearchSetup, and the Search 3D scene remains the
   disclosed stand-in (no `CS_Search_StartFromWin` scene run). `ShowGrowthScreen*` in nested
   scripts (e.g. `CS_EVENT_CHALLENGE_100_00`) is non-blocking and does not open a second Growth UI
   when `Flow` has not installed `onShowGrowth`.
3. **Acknowledged-only 3D/HUD/Fam/board/player/camera/glasses opcodes**: 96 of the 161 handled
   opcodes are ack-only and 5 more are hook/ack (`ShowGrowthScreen*`, `EnablePlayerControl`,
   `DisablePlayerControl`, `LockInput`), i.e. 101 opcodes execute without full visual representation (logged when `DG_EVENT_TRACE` is set) rather than visually reproduced
   (e.g. `PlayFamAnim`, `PlaySearchFamAnim`, `SpawnActor`, `WarpPlayer`, `PlayPlayerAnim`,
   `TiltBoard`, `ShowOverkillBonus`, `AddCoinBattleWin`, `ShowMainGameHud`, `CameraShake`,
   `EnableDrunkEffect`, `PlayFamTrickCutIn` is mapped in `Value` but the cut-in animation itself is
   ack-only). `EventScene` renders the 2D/UI/audio/state subset listed in section 2.1.
4. **`PlaySequence` unsupported**: only at `CS_Search_StartFromLose#9` (`LS_PukePlayer`); logged
   with script id and pc and skipped, never silent.
5. **Opening remains hand-built**: see section 2.4; the live opening is not yet driven by
   `CS_EVENT_000_00`/`CS_EVENT_000_01` because its 3D stage ops are ack-only in `EventScene` and the
   native hand-built opening is the verified sequence. Data scripts can be run via debug events.
6. **RetryFrom flags recorded, not routed**: `RetryFromLastBattleOnRetry` /
   `RetryFromSearchOnRetry` / `RetryFromPreviousSearchOnRetry` set `EventScene.retryFrom` and are
   logged in `dgEventFinished`, but `MatchUI`'s Growth over result currently uses only the native
   1/2 choice (`onExitToTitle`/`onRematch`) and does not consume `retryFrom` (ending scripts such as
   `CS_EVENT_END*` that set it are not yet launched from match flow; G05 can wire it through the
   hook). Similarly `ShowGrowthScreen` in ending scripts needs G05 to supply `onShowGrowth`.
7. **`bSealed` not supplied by MatchUI**: always 0 from `matchEnd`; only used by `CS_Battle_Cheers`,
   which is not routed as a post-match script.
8. **Challenge/ending nested scripts**: `CS_Battle_Win` can `RunScript` `CS_EVENT_CHALLENGE_100_00`
   when `GameLevel == 5 && AdvanceConditionMetOnWin` (and through it ending scripts such as
   `CS_EVENT_END09_00`/`CS_EVENT_END10_00`). Those execute inline via `ScriptRuntime` and
   `EventScene`; `PlayStaffRoll` has a flipbook/staff overlay path, but the full ending/credits
   fidelity and `ShowGrowthScreenLeftOnly` blocking are G05 scope and only partially wired here.
9. **JSON count**: 126 scripts in the shipped `Scripts.json` (task text says 127); every key in the
   shipped file is classified by `g04_check.py`.
10. **Audio native fallback**: when `postMatchEvent == nil` the old collapsed native audio/ending
    path is kept; `Flow.startMatch` always installs the gate, so the fallback only affects other
    callers/unit contexts.
11. **`MatchUI` game-over fallback check**: `finishGameOver` only calls `progressionAchieveEnding(1)`
    if both `G.endings` bit 1 is unset or `dgProgress.endings` lacks 1, avoiding a duplicate
    progression entry when `CS_Battle_GameOver`'s `AchieveEnding(1)` already ran.
