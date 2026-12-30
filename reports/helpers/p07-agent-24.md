# p07 helper — agent-24: live WARP runtime capture, Challenge Bonus panels, coin/XP timeline and GVAS save evidence

## Summary

This helper slice ran the original shipping Windows executable
(`PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`, sha256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, 151,393,064
bytes) under WARP D3D11 (`-windowed -ResX=960 -ResY=540 -d3d11
-AllowSoftwareRendering -nosplash`) on this RDP host and captured a full New Game
session: 133 screenshots (2026-12-30T07:35:51.286Z to 08:52:03.365Z), a
1,199-line interaction trace, and four GVAS save files written by the game. The
raw PNGs, raw `.sav` files and raw trace stay outside git under
`C:\dgps4-a24\work\p07rt`; only text/JSON evidence, a stdlib GVAS reader, a
deterministic validator, tests and this report are committed.

Live results that bear directly on p07:

* The Challenge Bonus panel was observed in five frames with three distinct
  hands. Every value matches the owner's H8/U09 formula (`CalcDrinkDeckBonus`
  `0x144decde0`): `[5,1,1]` Base 7 ×1.5 → `+10`; `[9,9,5]` Base 23 ×1.5 → `+34`;
  `[5,5,1]` Base 11 ×1.5 → `+16`. The fractional `.5` is truncated toward zero
  (round-half-up would show 11/35/17) and the CDO placeholder `+28` is never
  displayed.
* Coin HUD values grew 100 → 304 across the session. Two step changes match the
  preceding Challenge Bonus panel exactly (+10 at 100→110 and +16 at 228→244);
  three larger movements (+98, +20, +40) include panel values but cannot be
  decomposed from sparse screenshots.
* A LEVEL screen appeared after the battle: `LEVEL 1 /20`, bar animating from
  15/30 to 26/30, Max Intoxication 15, Starting Hand Size 0, Max Hand Size 2,
  Lives 0. The save written at that moment (`GameData_after_level.sav`) stores
  `TotalXP=26`, consistent with the Normal table's first boundary of 30 and with
  `level = 1`, progress `26/30`.
* **Two live values disagree with the owner's static CDO claims (U11):** a fresh
  New Game shows and saves **100** coins (owner CDO `InitialCoins +0xe0 = 300`)
  and **15** Max Intoxication (owner CDO `InitialAlcoholMax +0xf4 = 14`). This is
  reported as an observed discrepancy with both UI and saved-file evidence; the
  cause (which field/override is authoritative) needs a runtime watchpoint.
* None of the four GVAS saves contains a `Difficulty`, `PlayerLevel`, `LP`,
  `Level` or `RunAlcoholConsumed` property. Difficulty choice is visible only in
  the Difficulty UI; TotalXP is the only persisted level input observed.
* No final win/loss/rank result screen was reached in this session (the run
  ended in the hub/search state at Round 2), so `B_RUNTIME_CAPTURE` remains
  partially open: final-result UI, overkill, culture grouping ≥1000, and LP
  events were not exercised.

## Findings

### 1. Capture environment and artifact integrity

* Host `runnervm4wwbs`, Windows `Windows-2022Server-10.0.20348-SP0`, capture
  user `runneradmin`, session 2, screen 1024×768, game client 960×540.
* Driver: a local snapshot of the p02 interactive capture tool
  (`work\p07rt\p02\tools\rev\capture\dg_capture_interactive.py`) invoked with
  `env.json` argv (`--out ...\work\p07rt\out --exe <shipping exe> --args
  "-windowed -ResX=960 -ResY=540 -d3d11 -AllowSoftwareRendering -nosplash"
  --ctl ...\work\p07rt\ctl`), input via SendInput clicks.
* `trace.jsonl` (schema `dgps4.capture_trace/1`, 295,215 bytes, 1,199 lines,
  sha256 `e32c0036383fd2bbc36991edbfb2f9ae2780642b701ebe3dbe574e9ac18b9bb4`)
  lists 133 screenshot records. Each PNG on disk was re-hashed and matches its
  record's `png_sha256` and `png_bytes`. The only duplicate image pair is shot
  109 == shot 110 (`a7be97cfc0487d839023dcd41539f0b3bb45a11a669602305c49c92356d3bd4b`,
  225,810 bytes). All 133 shots are listed with timestamps, sizes and sha256 in
  `analysis/rev/p07_agent24_live_evidence.json` → `shot_index`.
* `evidence\challenge_bonus_live.png` (718,386 bytes, sha256
  `150c812f3d95e16c3636f7e7fdd7581b43de46fc79e6f161065f157723cf449f`) is
  byte-identical to live shot 031.
* Timestamps: screenshot `ts_utc` values are from `trace.jsonl`; click times are
  from `agent.log`. The two logs differ by ~6–20 ms for the same event, so click
  times and shot times are labelled separately throughout.
* 12 owner-cited executable VAs (`MakeSignedNumberText` `0x144e57270`,
  `CalcDrinkDeckBonus` `0x144decde0`, `CalcVictoryCoinReward` `0x144ded2b0`,
  `ApplyCoinGainedMultiplier` `0x144deb5f0`, `AddBattleXP` `0x144e05570`,
  `GetEffectiveTotalXP_impl` `0x144e07f00`, `CalcLevelForXP` `0x144e07fb0`,
  `GetCumulativeXPTable` `0x144e0a7b0`, `GetMaxPlayerLevel` `0x144e0b670`,
  `AddCoinHelper` `0x144e12820`, `MainGameRule_ctor` `0x144de7ff0`,
  `IsFamOverkill` `0x144df26b0`) were mapped in the shipping exe: image base
  `0x140000000`, all in `.text`; the first 24 bytes at each VA are recorded in
  `exe_anchors` and re-verified byte-for-byte by the validator when the exe is
  present.

### 2. New Game → Difficulty screen and the first save (U11 discrepancy)

* Shot 002 (trace 07:39:17.923Z, sha256 `c8bc4c17...`): title screen, `Ver.1.0.2`,
  `New Game` highlighted, `Continue` disabled (gray) — the run starts from a
  clean state with no pre-existing save. `GameData_0740.sav` is then created;
  the only `GameData*.sav` files on C: are the four captured here.
* Shot 003 (trace 07:40:11.019Z, agent.log 07:40:11.045Z, 418,115 bytes, sha256
  `9b4f8ecff61cb028b9a996bb9be209094e76ccbd7b93a8b9c34f3691942bc247`): Difficulty
  screen shows
  * coins **100**,
  * `LEVEL 1 /20` with bar `0 /30`,
  * stats `Max Intoxication 15`, `Lives (number of candles) 0`,
    `Starting Hand Size 0`, `Max Hand Size 2`,
  * `[Straight]` checked, `[Strong]` unchecked, buttons `Confirm` / `Back`.
* Confirm clicked at 07:40:11.368Z (input log, client 461,425). Shot 004 at
  07:40:16.418Z is the transition frame. `GameData_0740.sav` has
  `LastSavedTime` 2026-12-30T07:40:11.546Z, i.e. **0.178 s after the confirm
  click**, and contains:

  | property | value |
  |---|---|
  | SaveDataVersion | 19 |
  | UnlockedDrinkIDs | [10, 20] |
  | SeenSkillRanks | {1: 0, 2: 0, 3: 0} |
  | AlcoholMax | **15** |
  | Coins | **100** |

* Discrepancy vs owner's static CDO reading (owner report U11): owner states
  `InitialCoins +0xe0 = 300` and `InitialAlcoholMax +0xf4 = 14`. The live New
  Game shows and saves `Coins=100` and `AlcoholMax=15`, and the board meter caps
  read `YOU x/15` on every sampled board (shots 25, 32, 44, 61, 70, 71, 76, 84,
  94, 106) and on the LEVEL/pause screens. No claim is made here about which
  instruction or field the owner mis-read; the contradiction is real and needs
  a runtime watchpoint on the save write / `BCS_MainGameRule` fields during New
  Game.

### 3. Challenge Bonus live panels and formula check (H8/U09)

All five panels show the same layout: `Challenge Bonus` heading, `Base Score`
(integer), `Type Bonus` (`×1.5`), `House Special` (0 in all observed frames),
and a signed coin-bonus line rendered through `MakeSignedNumberText`
(`+10`, `+34`, `+16`).

| id | shot | trace ts_utc | hand | Base | Type | House | displayed | formula trunc(base×1.5) | round-half-up | coins in frame |
|---|---|---|---|---|---|---|---|---|---|---|
| P1 | 025 (View Status) | 07:49:10.109Z | [5, 1, 1] | 7 | ×1.5 | 0 | **+10** | 10 | 11 | 100 |
| P2 | 031 (hand view) | 07:51:00.642Z | [5, 1, 1] | 7 | ×1.5 | 0 | **+10** | 10 | 11 | not rendered (icon only) |
| P3 | 061 (TURN 4) | 08:11:39.235Z | [9, 9, 5] | 23 | ×1.5 | 0 | **+34** | 34 | 35 | 130 |
| P4 | 076 (new TURN 1) | 08:20:38.341Z | [5, 5, 1] | 11 | ×1.5 | 0 | **+16** | 16 | 17 | 228 |
| P5 | 084 (TURN 2) | 08:25:57.833Z | [5, 5, 1] | 11 | ×1.5 | 0 | **+16** | 16 | 17 | 264 |

* Max multiplicity is 2 in all five panels (`Type Bonus ×1.5`), so the observed
  data exercises only the `same == 2` branch of `CalcDrinkDeckBonus`; `same == 3`
  (×2) and House Special (×5) are not live-exercised here.
* Every displayed bonus equals `trunc_toward_zero((sum(hand) + 5 × specials) ×
  1.5)` with specials = 0 (matches owner H8/U09). The half fractions (10.5,
  34.5, 16.5) all display the truncated value, not round-half-up.
* The CDO placeholder `+28` is overwritten in every frame; `+28` never appears.
* Panel P1 also confirms the board meters: `THEM 0/6`, `YOU 0/15`, hand
  `5 1 1`; the board max meter caps (`6` for FEMME, `15` for YOU) are consistent
  across all sampled battle boards, matching `Max Intoxication 15`.

### 4. Coin timeline (H10/U14)

16 frames record a coin value; changes are non-decreasing and sum to +204.

| shot | trace ts_utc | coins | Δ to next | class |
|---|---|---|---|---|
| 003 | 07:40:11.019Z | 100 | 0 | zero |
| 025 | 07:49:10.109Z | 100 | +10 | matches panel P1/P2 (+10) |
| 032 | 07:53:34.922Z | 110 | +10 | consistent with Base 7 ×1.5 → +10 panels |
| 044 | 07:59:54.515Z | 120 | 0 | zero |
| 045 | 08:00:32.447Z | 120 | +10 | consistent with Base 7 ×1.5 → +10 panel |
| 061 | 08:11:39.235Z | 130 | +98 | unresolved decomposition |
| 075 | 08:19:55.173Z | 228 | 0 | zero |
| 076 | 08:20:38.341Z | 228 | +16 | matches panel P4 (+16) |
| 080 | 08:23:32.829Z | 244 | 0 | zero |
| 082 | 08:24:29.101Z | 244 | +20 | unresolved |
| 084 | 08:25:57.833Z | 264 | +40 | unresolved decomposition |
| 094 | 08:33:30.530Z | 304 | 0 | zero |
| 095 | 08:33:34.873Z | 304 | 0 | zero |
| 096 | 08:34:13.156Z | 304 | 0 | zero |
| 097 | 08:34:17.213Z | 304 | 0 | zero |
| 121 | 08:42:04.111Z | 304 | — | last frame (pause menu) |

* Matched steps: `100 → 110` (+10) between shots 025/031 and 032, and
  `228 → 244` (+16) between shot 076 and 080. The exact `AddCoinHelper`
  (`0x144e12820`) call timing was not instrumented, so these are value matches,
  not breakpoint traces.
* `+98` (130 → 228, between TURN 4 board and the post-round dialogue) includes
  the TURN 4 panel P3 value `+34`; `+40` (264 → 304, between the TURN 2 board and
  the defeat dialogue) includes panel P5 `+16`; `+20` (244 → 264, between the
  discard confirm at 08:25:15 and the TURN 2 board at 08:25:57) has no visible
  panel. These three deltas may include victory coin rewards
  (`CalcVictoryCoinReward` `0x144ded2b0`) or other awards, but that is an
  unverified hypothesis.
* Saved `Coins` values agree with the HUD: `100` in `GameData_0740.sav`, `304` in
  `GameData_after_level.sav` and `GameData_current.sav`; pause menu shot 121
  shows 304.

### 5. GVAS saves (four files, one shared header)

UE 5.8 tagged-property layout recovered empirically from these files: `GVAS` +
uint32 file version 3, a 1,716-byte engine/custom-version header (identical in
all four files, sha256
`d057fa717d33f47a...` — full value in the parsed JSON), then a
length-prefixed class `FString` followed by one zero byte, then the property
list (`FString name`, recursive type tree, `int32 size`, `uint8 flags`,
payload), terminated by `FString "None"` + `uint32 0`. `BoolProperty` payload
size is 0 and bit `0x10` in `flags` is the value; `DateTime` is .NET ticks
(100 ns since 0001-01-01 UTC). Details and strict bounds checks are in
`tools/rev/p07_agent24_gvas_inspect.py`. All four files parse to the final byte
with zero trailing bytes.

| file | bytes | sha256 | class | LastSavedTime (UTC) |
|---|---|---|---|---|
| GameData_0740.sav | 2,190 | `ad93e2e292b4d6a5c7aaa6b46e449e71ba916a12f038ce05eee19cd794d450a7` | `/Script/Bacchus.BCS_SaveGame` | 2026-12-30T07:40:11.546Z |
| GameData_after_level.sav | 2,467 | `d747a4af4967db7fe2af80f0482a42634cc8f9a28c08835c504f6458990ca658` | `/Script/Bacchus.BCS_SaveGame` | 2026-12-30T08:36:21.065Z |
| GameData_current.sav | 4,042 | `b2fee589a0e5b5e9a79fcb0ce44fda071a7da5a0f0ee0820a99b679c83b6314f` | `/Script/Bacchus.BCS_SaveGame` | 2026-12-30T08:38:36.186Z |
| SystemData_0738.sav | 1,866 | `7f28e2308ec9b68e2b4735bce0e1529629639698708b70d2e517e0a81c67bcb0` | `/Script/Bacchus.BCS_SystemSaveGame` | (none) |

Save-by-save fields (exact property order in `analysis/rev/p07_agent24_saves_parsed.json`):

* **GameData_0740.sav** — `SaveDataVersion 19`, `UnlockedDrinkIDs [10,20]`,
  `SeenSkillRanks {1:0,2:0,3:0}`, `AlcoholMax 15`, `Coins 100`,
  `LastSavedTime 07:40:11.546Z`. Written 0.178 s after Difficulty Confirm. No
  Difficulty, LP, hand-size or level fields.
* **GameData_after_level.sav** — adds `CurrentSkillItemIDs [2,1]`,
  `bHasSeenFamRuleSuggest true`, `bHasSeenFirstPlayHelp true`,
  `bHasWonAgainstFam true`, `TotalXP 26`; `Coins 304`, `AlcoholMax 15`,
  `SaveDataVersion 19`. Written between shot 106 (trace 08:36:20.742Z) and shot
  107 (trace 08:36:24.519Z, LEVEL screen with `Autosave Complete`). The input
  log shows a click at 08:36:21.098Z (480,430), 33 ms after `LastSavedTime`, so
  the trigger of this save is not established; it belongs to the end-of-battle /
  LEVEL-screen transition.
* **GameData_current.sav** — adds `ClearRoundIndex 1`, `LevelWinCount 1`,
  `EachRoundWinCounts {1:1}`, `bHasSeenLevelHelp true`, and a nested
  `SearchState` (`bInProgress true`, `PlayerAlcohol 6`,
  `RemainingSearchCount 2`, `MaxSearchCount 2`,
  `SoulAssignments` = PaintingLeft→SOULS_COMMON_DRUNKARD01,
  Gramophone→SOULS_UNIQUE_WRATH01, Armor→SOULS_UNIQUE_CHARITY01,
  `RabbitSpotName RabbitArmorStool`, `RabbitAssignments` = RabbitArmorStool→
  Memo000, RabbitFamRoomChair→Memo140, both `bFound false`). Same `Coins 304`,
  `TotalXP 26`, `AlcoholMax 15`, `SaveDataVersion 19`. Written 1.189 s after
  the LEVEL OK click (08:38:34.997Z, client 480,368) and 2.4 s before shot 111
  (hub with `Autosave Complete`).
* **SystemData_0738.sav** — `SaveDataVersion 1`, `CultureName "en"`, no
  timestamp property.
* Walk of every key in all four files confirms there is **no** `Difficulty`,
  `PlayerLevel`, `Level`, `LP`, or `RunAlcoholConsumed` property. Persisted
  progress observed is `TotalXP`, `ClearRoundIndex`, `LevelWinCount`,
  `EachRoundWinCounts`, skill items and flags.
* `SearchState.PlayerAlcohol = 6` matches the final battle board `YOU 6/15`
  (shot 094/106). The `EachRoundWinCounts {1:1}` key and `ClearRoundIndex = 1`
  are consistent with pause-menu shot 121 reading `Level 1 Round 2` (hypothesis:
  displayed round = ClearRoundIndex + 1; not proven).

### 6. LEVEL screen and XP alignment (H1/H2/H3)

* Shot 107 (trace 08:36:24.519Z, 220,966 bytes, sha256
  `2c9a9738c3292ea860fe037a4ae3e843c50c7856cdbe98c60bac3ddffed099fe`): LEVEL
  screen mid-animation — `LEVEL 1 /20`, bar reading **15/30** (teal fill
  expanding), `Max Intoxication 15`, `Starting Hand Size 00`, `Max Hand Size 02`,
  `Lives (number of candles) 00`, `Skip` button, `Autosave Complete` toast.
* Shot 108 (08:36:29.525Z): tutorial overlay `The "Intoxication" you build up
  from drinking is your experience! ... Your liver evolves!!!` with `OK`.
* Shots 109 (08:37:29.897Z) and 110 (08:37:32.291Z) are byte-identical: LEVEL
  `1 /20`, bar **26/30**, same stats, `OK` and `?` buttons.
* `GameData_after_level.sav` has `TotalXP = 26`. With the owner's Normal
  cumulative table `[0, 30, 63, 100, ...]`, 26 gives level 1 and progress 26/30,
  matching the UI; Hard's first boundary would be 33. The Level 1/20 title also
  confirms the 20-row level cap (`GetMaxPlayerLevel`) on the live UI.
* The 15/30 value at shot 107 is an animation intermediate; the pre-battle
  TotalXP is not directly observable in this capture, so **no per-battle XP
  increment is inferred here**. `TotalXP` stays 26 in `GameData_current.sav`.
* The first level-up screen was not captured (the bar at shot 107 is still
  filling).

### 7. Pause menu (shot 121)

Shot 121 (trace 08:42:04.111Z, 374,700 bytes, sha256
`2fa7e0b3955080fbb6ba286699189f35a92641393d8055fe033f1cb8c2cafbe7`): pause
`MENU`, coins **304**, header `Level 1 Round 2`, `LEVEL 1 /20`, bar `26/30`,
`Max Intoxication 15`, `Lives 0`, `Starting Hand Size 0`, `Max Hand Size 2`,
buttons `Drunken Deception`, `Settings`, `Title Screen`, `Quit Game`, `Back`.

### 8. What this capture does NOT settle

* **Final win/loss/rank result screen:** not reached. The session ended in the
  hub/search state after `GameData_current.sav`; no rank or result overlay was
  displayed. `B_RUNTIME_CAPTURE` therefore remains partially open.
* **Coin event decomposition:** `+98`, `+20`, `+40` are not broken down into
  Challenge Bonus vs `CalcVictoryCoinReward` vs other awards; no
  `AddCoinHelper` breakpoint was run.
* **Rule/overkill/bust branches:** no Overkill banner or bonus widget was
  observed; no Femme bust/overkill attempt was captured.
* **Number formatting ≥1000:** largest displayed signed bonus was `+34`; culture
  grouping in `MakeSignedNumberText` (`B_SIGNED_ASNUMBER`) is untested live.
* **Difficulty persistence:** `[Straight]` was selected and shown in UI, but no
  Difficulty property is serialized in any save (`B_DIFFICULTY_SAVE`); a Hard
  run was not performed to compare saves.
* **LP / Starting Hand / Max Hand / Lives storage:** displayed in UI
  (0 / 0 / 2 / 0) but no matching keys exist in the saves; LP events were not
  observed.
* **`RunAlcoholConsumed` (+0x258):** not serialized; runtime value not
  instrumented.
* **WB_Coin tick/PingPong:** only sparse frames, no per-frame coin count-up
  capture (`B_COIN_END_SEMANTIC`).

## Changes

Committed on `agent-24/help-p07` (helper-scoped files only):

* `tools/rev/p07_agent24_gvas_inspect.py` — stdlib UE 5.8 GVAS reader for
  Bacchus saves (strict bounds/type checks, DateTime ticks→UTC, CLI
  `--sav-dir DIR --out FILE --pretty` or `--sav FILE`).
* `tools/rev/p07_agent24_live_validate.py` — deterministic validator for the
  committed evidence plus optional local checks (`--exe`, `--sav-dir`,
  `--shots-dir`); default paths pick up the canonical exe/raw artifacts when
  present, otherwise those groups are skipped. `--json` emits the full check
  list.
* `analysis/rev/p07_agent24_saves_parsed.json` — parsed properties of the four
  live `.sav` files (no raw bytes).
* `analysis/rev/p07_agent24_live_evidence.json` — capture metadata, 133-shot
  index (timestamp, bytes, sha256), parsed save summaries and timeline links,
  Difficulty/Challenge Bonus/LEVEL/pause observations, challenge-bonus vectors,
  coin timeline with delta classes, live-vs-owner confirmations and
  discrepancies, 12 exe anchor records, open questions.
* `tests/rev/test_p07_agent24_live_evidence.py` — pytest suite: synthetic GVAS
  fixture round-trip and rejection tests, portable evidence validation,
  independent recomputation of bonus/coin/level invariants, report gate,
  optional full local verification when exe/raw artifacts are present.
* `reports/helpers/p07-agent-24.md` — this report.

No original game binaries, images, saves, or other raw game data are committed.
Raw artifacts (not in git) live at `C:\dgps4-a24\work\p07rt\out` (133 PNGs,
`trace.jsonl`, `agent.log`, `env.json`, `run_config.json`) and
`C:\dgps4-a24\work\p07rt\evidence` (four `.sav` files and
`challenge_bonus_live.png`).

## Verification

Commands run from `C:\dgps4-a24\repo` (Python 3.12.10):

1. Parse the raw saves into the committed JSON:

   ```
   python tools\rev\p07_agent24_gvas_inspect.py --sav-dir C:\dgps4-a24\work\p07rt\evidence --out analysis\rev\p07_agent24_saves_parsed.json --pretty
   ```

   Output: `analysis/rev/p07_agent24_saves_parsed.json`, 5,810 bytes; all four
   files parse with zero trailing bytes (checked by the reader's strict
   footer/trailing-byte assertions).

2. Deterministic validator with local exe and raw artifacts (default paths):

   ```
   python tools\rev\p07_agent24_live_validate.py
   ```

   Observed output:

   ```
   [anchors  ] 22/22 PASS
   [bonus    ] 72/72 PASS
   [coins    ] 54/54 PASS
   [level    ] 31/31 PASS
   [owner    ] 14/14 PASS
   [policy   ] 4/4 PASS
   [raw      ] 10/10 PASS
   [saves    ] 82/82 PASS
   [structure] 17/17 PASS
   [timeline ] 10/10 PASS
   OVERALL PASS (316 checks, 0 skipped)
   ```

   This includes: 12/12 exe anchors byte-verified at the cited VAs in the
   shipping exe; 133/133 raw PNG hashes/sizes and the raw trace/env/run_config
   hashes verified; raw `.sav` re-parsed and equal to the committed parsed JSON;
   `challenge_bonus_live.png` equal to shot 031.

3. Portable validator (no exe, no raw files — the mode a clean checkout uses):

   ```
   python tools\rev\p07_agent24_live_validate.py --no-exe --no-raw
   ```

   Observed result: `OVERALL PASS (291 checks, 3 skipped)`; the skips are the
   exe byte verification and the two raw-artifact groups.

4. Test suite:

   ```
   python -m pytest tests\rev\test_p07_agent24_live_evidence.py -q
   ```

   Observed result: `16 passed in 0.23s` (all 16 test functions pass, including
   the optional full local validation which ran here because the exe and raw
   artifacts are present; the synthetic-GVAS-positive, rejection, evidence
   invariants, report gate and local full-validation tests are all included).

5. Visual/manual verification of UI readings: key frames (002, 003, 025, 031,
   032, 044/045, 061, 070, 071, 076, 080, 082, 084, 085, 094–097, 106–111, 121)
   were viewed as 2× upscaled crops and transcribed into the evidence JSON. Note
   that the automated checks verify hashes, timestamps, internal arithmetic,
   and formula consistency; the pixel-to-text transcription itself is a manual
   reading recorded in the JSON, not an OCR result.

## Handoff / Next steps

For the owner (agent-25) to fold into `docs/gameplay/scoring_recovered.md` /
`analysis/gameplay/scoring_recovered.json` / `reports/tasks/p07.md`:

* **Confirm live:** H8/U09 formula and truncation (5 panels, 3 hands, +28 never
  shown); H2/H1 Normal boundary 30 with `TotalXP=26 → LEVEL 1/20, 26/30`;
  H10/U14 coin persistence (`Coins=304` saved and shown); U11 default mismatch
  needs correction in the doc: live New Game = **Coins 100, Max Intoxication
  15 / AlcoholMax 15**, not CDO 300 / 14. Either the doc's CDO attribution is
  wrong for the New Game path or a different writer overrides these fields;
  mark as an open discrepancy until a watchpoint resolves it.
* **Saves:** no `Difficulty`, `PlayerLevel`, `Level`, `LP`, or
  `RunAlcoholConsumed` keys are serialized; `TotalXP=26`, `Coins=304`,
  `AlcoholMax=15`, `ClearRoundIndex=1`, `LevelWinCount=1`,
  `EachRoundWinCounts={1:1}`, skill items `[2,1]`, and the `SearchState` block
  are the persisted state. The save layout/parser can be reused for any future
  save before/after evidence.
* **Still open / exact next probes:**
  * Reconcile CDO 300/14 vs live 100/15: set a hardware/software watchpoint or
    data breakpoint on the `BCS_MainGameRule` fields (`+0xe0`, `+0xf4`) and on
    the save writer during New Game; log who writes 100/15.
  * Decompose `+98`, `+20`, `+40`: break on `AddCoinHelper` `0x144e12820`,
    `CalcVictoryCoinReward` `0x144ded2b0` and `ApplyCoinGainedMultiplier`
    `0x144deb5f0` during a turn resolution, or add a per-frame capture of the
    coin HUD region.
  * Capture a final win/loss/rank result screen: play through the round till the
    result overlay (this session only reached the LEVEL screen and Round 2
    start) and repeat for the round-win branch; this remains the main gap in
    `B_RUNTIME_CAPTURE`.
  * Exercise `same == 3` / House Special / `|bonus| ≥ 1000` to close the
    remaining unexercised `CalcDrinkDeckBonus` and `MakeSignedNumberText` paths
    (`B_SIGNED_ASNUMBER`).
  * Attempt an Overkill (excess intoxication) and a Femme bust to capture the
    overkill/bust UI and verify `IsFamOverkill` `0x144df26b0` behavior live
    (`B_OVERKILL_RUNTIME`).
  * Run Hard difficulty for one battle and diff the saves to confirm whether
    difficulty is persisted anywhere (`B_DIFFICULTY_SAVE`), and capture any LP
    change to locate LP storage (`B_LP_START`).
  * Check `WB_Coin` count-up frames/tick behavior during a coin change to close
    `B_COIN_END_SEMANTIC`.

Reproduce the committed checks from a clean checkout:

```
python tools\rev\p07_agent24_live_validate.py --no-exe --no-raw
python -m pytest tests\rev\test_p07_agent24_live_evidence.py -q
```

With the shipping exe at the canonical cache path and raw capture artifacts at
`C:\dgps4-a24\work\p07rt`, run the validator without flags for the full
316-check pass.
