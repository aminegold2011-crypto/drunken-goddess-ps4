# par07 — Original-vs-port parity: save/load & progression persistence

## Summary

Owner: agent-34, branch `agent-34/par07` (base `origin/main` `eb38eb2d671d5b76367386ca4295f88bed61cb78`).
Pinned candidate: `origin/agent-2/p95` @ `2c594d427ecd8ce812937b0572227aa940326d69`
("p95 owner: refreshed final evidence bundle from candidate 4bf6eace ..."),
worktree `C:\dgps4-a34\work\cand-p95` (clean).
Candidate head later advanced to `a520f1f10b4615923f5560f90e2937974afea171`
(`p95 owner: reconcile release_signoff prerequisites/status to p93 final v2.1
delivery ...`); `git diff --stat 2c594d42..a520f1f1` touches only p93 release
metadata/reports/docs/scripts/ps4/tests/ps4/tools/ps4 (no `src/save`, `src/runtime`,
`src/ps4_app`, `src/playthrough`, `src/persistence`, `src/gameplay`,
`tests/*`, `analysis/gameplay`, `docs/gameplay`, `analysis/parity` or
`analysis/gameplay/extracted` changes), confirmed independently by owner and
helpers `par07-agent-37`/`par07-agent-44`. Build/run evidence below stays pinned
to `2c594d42` and is not stale for save/load/progression.
Original source of truth: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 B, sha256 `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`
(re-hashed by `tools/gameplay/p95_agent1_original_crossreview.py`).
The p95 report pins the canonical package
`c1d9a22a29b881b25b205877cc79ebd85a6ad1f528719abfc37963a8c5b5f755` (2,784,952,320 B),
embedded ELF `a1b86d9f...` (8,561,560 B), eboot `38ff5b9e...` (6,904,240 B);
no ELF/PKG is present in this worktree, so those artifacts were not inspected
directly and physical PS4 boot/save tests remain **console-PENDING (0/12 gates
in p95, P95 verdict BLOCKED)**.

Truthful row verdicts (pinned candidate `2c594d42`):

| Row | Verdict | One-line reason |
|---|---|---|
| P07-A Original save schema vs port | **MISMATCH** | Host BCS GVAS/INI codec matches the recovered original schema, but the actual PS4 target (`drunken_goddess`) uses the legacy clean-room DGRS `PersistenceService` schema (different fields/types/defaults/paths). |
| P07-B Round-trip & scenario tests | **MISMATCH** | Host BCS codec round-trips all 20 vectors/8 original captures byte-exactly and p20 line 732 reports `profile_equal=true`; PS4 target only round-trips legacy DGRS data with a different schema; original live round-trip scenario is not captured (BLOCKED). |
| P07-C p20 GameData.sav lines 724/728/732 | **MISMATCH** | Committed p20 trace/golden/docs are stale after merged p16 placement: fresh deterministic trace `47417b66...` (733 records, GameData 4623 B) vs golden `8b579471...` (732 records, GameData 5752 B); only `SearchState.SoulAssignments` differs (12 -> 3). Fix identified (regenerate trace/golden/docs/audit) but not applied on pinned candidate. |
| P07-D Corrupt/missing/legacy saves | **MISMATCH** | Host strict policy rejects GVAS FileVersion>3 that the original loader tolerates; original legacy `DrunkenGoddessReflux/*.sav` scan is not wired in C++ runtime; PS4 target quarantines/backs up/migrates DGRS+d09 data, not GVAS originals; some original post-corruption behaviors unprobed (BLOCKED). |
| P07-E Progression/unlock/economy | **MISMATCH** | Recovered tables/rule data match original (cross-review 14 PASS / 2 WARN / 0 FAIL; scoring 414/414; p87 4075 checks); 2 live wiring gaps: level advance/rule-change cost never called (`game_level_index` stays 1), `price_scale`/rule-only cost layer not wired or proven. |

Helper split: board auto-assigned helpers agent-24 (P07-A), agent-37 (P07-B),
agent-44 (P07-C); all three delivered reports on `agent-<N>/help-par07`
(`reports/helpers/par07-agent-24.md` 42,684 B @ `a1654f42`,
`par07-agent-37.md` 23,860 B @ `d489fd28`, `par07-agent-44.md` 24,382 B @
`e269c72e`) and board `helper-done`; owner covered P07-D/P07-E, independently
reproduced helper claims and folded their findings into P07-A/B/C. See
"Helper coverage" below.

## Findings

### P07-A — Original save schema vs port schema

**Original (recovered evidence).**
- Exe string scan on the verified shipping exe (`work\scan_orig_save_strings.py`,
  `work\scan_orig_ctx.py`, `work\scan_orig_wctx.py`): `BCS_SaveGame`,
  `BCS_SystemSaveGame`, `BCS_GameUserSettings` (UTF-16 x2 each), `BCS_SearchSaveState`,
  slot names `GameData`/`SystemData`, `%s.sav`, `LocalLow`, `AllianceArts`,
  `PUKEY_GODDESS_SHOT_TRICK`, `DrunkenGoddessReflux`.
- `docs/gameplay/save_format_recovered.md` (871 lines; analysis
  `analysis/gameplay/save_format_recovered.json`, 80,423 B, sha256
  `e17cac06410f27babd20c8908154e2696798253b3b486ebc12aea24ee37bd210`,
  validated by `tools/gameplay/validate_save_format.py`):
  - GVAS container: 1763 B default header, magic `GVAS`, `FileVersion 3`, UE4 522, UE5 1018,
    engine 5.8.4 CL 58902052, `CustomVersionFormat 3`, 83 custom versions, class
    `/Script/Bacchus.BCS_SaveGame` or `/Script/Bacchus.BCS_SystemSaveGame`, tagged
    properties, 4-byte trailer 0. Loader `0x142890130`, writer `0x14289ad60`,
    header `0x1428a2480`, `SaveGameToSlot` `0x1428b0590`, `LoadGameFromSlot` `0x1428905b0`.
  - `BCS_SaveGame` (slot `GameData`): **46 properties** (lines 429-476) incl.
    `SaveDataVersion`, `GameLevel`, `LevelWinCount`, `EachRoundWinCounts` Map<Int,Int>,
    `UnlockedDrinkIDs`/`CurrentSkillItemIDs`/`AchievedEndingIDs`/`EndingIDsReachedThisRun`
    Array<Int>, `SkillItemRanks`/`SeenSkillRanks` Map<Int,Int>, `AcquiredTipIDs`/`ReadTipIDs`/
    `SeenPaintingIDs`/`OwnedKeyItemIDs`/`EverAcquiredKeyItemIDs`/`PendingNextRoundSoulIDs`/
    `RecentAcquiredSoulIDs` Array<Name>, `AcquiredSoulCounts` Map<Name,Int>, `AlcoholMax`,
    `PersistentAlcoholMaxBonus`, `Coins`, `LP`, `InitialActiveTrickCount`,
    `PlayerLevel` default 1, `TotalXP`, `Difficulty` Enum<EBCS_Difficulty> default Normal,
    `RunAlcoholConsumed` Int, `LastSavedTime` Struct<DateTime> u64 ticks, `SearchState`.
  - `BCS_SearchSaveState` 12 fields (`bWin` default **true**, `PlayerAlcohol`/`FamAlcohol` Int);
    `BCS_SearchSavedSoulAssignment` 2 fields; `BCS_SearchSavedRabbitAssignment` 3 fields
    (`SpotName`, `MemoID`, `bFound`); `BCS_SystemSaveGame` 2 properties
    (`SaveDataVersion`, `CultureName` Str, FString may be UTF-16LE).
  - `BCS_GameUserSettings`: 18 GVAS properties; live Windows settings is
    `GameUserSettings.ini` (4 sections, CRLF, UTF-8 no BOM) with 16 observed BCS keys
    in order + 2 GVAS-only keys (`DialogueTextSpeedScale`, `bDialogueIgnoreUserTextSpeed`).
  - Paths: `%LOCALAPPDATA%/../LocalLow/AllianceArts/PUKEY_GODDESS_SHOT_TRICK/<slot>.sav`
    (builder `0x1461b1090` calling legacy scan `0x1461b1246`), INI at
    `%LOCALAPPDATA%/PUKEY_GODDESS_SHOT_TRICK/Saved/Config/Windows/GameUserSettings.ini`
    (dirs composed at runtime), legacy scan `0x1461b0cf0` of
    `.../LocalLow/AllianceArts/DrunkenGoddessReflux/*.sav`. PS4 root
    `/data/DrunkenGoddessReflux` is a **port policy, console-PENDING** (p12-open-8).
  - Open items p12-open-1..9: `ChallengeData` class unresolved (channel fields modeled
    in BCS_SaveGame class docs), `LastSavedTime` semantics, INI difficulty/float
    hypotheses, post-class byte/trailer semantics, live probes cited from p73 not re-run.
- Captures: 20 vectors + manifest, 32,193 B; 8 byte-identical to original-build
  captures (`bcs_savegame_default/map_int_int/map_name_int/scalars/search_state/
  soul_array`, `bcs_system_culture`, `bcs_system_default`); 11 pinned spec hashes;
  3 synthetic spec variants; 5 synthetic `.sav` + 4 `.ini` (doc lines 730-751).

**Port.**
- Recovered codec exists and matches on the host: `src/save/src/{gvas,bcs_save,
  bcs_settings_ini,bcs_paths}.cpp`, `src/save/include/dg/save/bcs_save.hpp`
  (365 lines typed models/serializers), used by host `dg_runtime_app`,
  `dg_playthrough` and tests. `docs/gameplay/save_format_host.md` documents the
  same schema and strict policy. Verified `validate_save_format.py` ->
  `OK ... 20 vectors checked (32193 bytes), pinned spec hashes 11/11 match`,
  `gen_save_vectors.py --check` -> `20 vectors + manifest.json checked, 0 failure(s),
  pinned spec hashes 11/11 match`, `build_save_format_analysis.py --check` -> `OK ...
  80423 bytes sha256 e17cac06...`.
- **PS4 target mismatch:** `src/CMakeLists.txt:28-33,41-52` builds `drunken_goddess`
  from `ps4_app/ps4_entry.cpp` + `dg_ps4_app`; `ps4_entry.cpp:443-476` constructs
  `dg::ps4app::RuntimeEngine`. `dg_ps4_app` does not link `dg_runtime_app`;
  `git grep` finds
  **zero** BCS/GVAS/`GameData.sav` references under `src/ps4_app`. `RuntimeEngine`
  (`runtime_engine.cpp:323-340,451-463,467-483,709-719,839-870`) persists through
  legacy r28 `dg::persistence::PersistenceService` DGRS stores (`dg_persistence`);
  the recovered BCS objects in `src/save` are unreferenced by any PS4-linked
  object, and `bcs_paths_for_ps4` has no production caller (helper
  `par07-agent-24` build-graph audit; confirmed by owner grep). The DGRS
  container is a 48-byte header (`DGRS` magic, envelope 1, JSON encoding 1,
  payload length, CRC-32, SHA-256[32]) + UTF-8 JSON; `dgrs.hpp` header states
  "DGRS is NOT compatible with any original UE save container",
  `gameplay.hpp:12-14`/`game_user_settings.hpp:8` state the payloads are NOT
  compatible with original saves/settings, and
  `docs/architecture/save_schema_evidence.md:11-18` calls envelope/types/defaults/layout
  clean-room choices.
- Legacy DGRS schema (`src/save/include/dg/save/gameplay.hpp`,
  `game_user_settings.hpp`) differs field-by-field from the original:
  - `ProfileSave` uses string ID vectors/maps (`std::vector<std::string>`,
    `std::map<std::string,int>`) instead of Array<Int>/Map<Int,Int>/Array<Name>;
    `last_saved_time` is a string vs DateTime u64; `run_alcohol_consumed` is double
    vs Int; `player_level` default 0 vs 1; `game_level` default 0 vs 1.
  - Missing in legacy `ProfileSave` (or moved): `Challenge*` fields
    (`ChallengeMaxStartedInternalLevel`/`ChallengeBattleRound`/
    `bChallengeBattleUsesLevel4`/`ChallengeBGMGameLevel` live in `ChallengeSave`),
    `AlcoholMax`, `PersistentAlcoholMaxBonus`, `LP`, `InitialActiveTrickCount`,
    `Difficulty` enum; legacy adds `game_level`, `level_win_count`,
    `skill_item_ranks`, `seen_skill_ranks`, `has_won_against_fam`,
    `bar_drink_bonus_pending`, `fam_room_morning_talk_pending`, `fam_in_room`.
  - `SearchState` legacy has 14-ish fields incl. `lock_drink` and
    `reset_glass_location`, uses double alcohol, `win=false` default (original CDO
    default true), and `RabbitAssignment` stores `face_down` while original is
    `bFound` (`BCS_SearchSavedRabbitAssignment`).
  - `SystemSave` legacy has `language`, `no_language_select`, `boot_flow_played`,
    `last_window_title` (hypothesized) instead of original `SaveDataVersion` +
    `CultureName`.
  - Legacy `GameUserSettings` has ~40 fields with guessed defaults/ranges
    (`look_sensitivity_mouse=1.0` double vs original Int 3; `search_field_of_view=90.0`
    vs Int 80; `bacchus_defaults_applied=false` vs true; `move_key_preset=0` vs
    Name "WASD"; `borderless_render_resolution="1920x1080"` vs IntPoint `(0,0)`;
    `dialogue_text_speed_scale` double; extra guessed engine/display fields), stored
    in DGRS `config/settings.sav`, not `GameUserSettings.ini`.
  - Paths: legacy DGRS writes `<root>/save/profile.sav`, `challenge.sav`,
    `system.sav`, `save/slots/slot_<n>.sav`, `config/settings.sav`; on PS4
    `platformDefaultSaveRoot("DrunkenGoddessReflux")` is `/data/DrunkenGoddessReflux/save`
    (`src/platform/paths_ps4.cpp:85-87`, `app_name="DrunkenGoddessReflux"`), so the
    default active files land under the **double-`save`** layout
    `/data/DrunkenGoddessReflux/save/save/{profile,challenge,system}.sav` and
    `/data/DrunkenGoddessReflux/save/save/slots/slot_<n>.sav` plus
    `/data/DrunkenGoddessReflux/save/config/{settings,achievements}.sav`
    (`src/persistence/src/paths.cpp:23-46`; verified by source read and helper
    `par07-agent-24` PS4-branch probe). The recovered BCS policy
    (`bcs_paths_for_ps4`, `kPs4BcsSaveRoot="/data/DrunkenGoddessReflux"`) instead
    uses `/data/DrunkenGoddessReflux/{GameData,SystemData,ChallengeData}.sav`
    + `/data/DrunkenGoddessReflux/GameUserSettings.ini` (console-PENDING).
- Host playthrough (`src/playthrough/playthrough.cpp`) is partial even on the BCS
  path: it writes/reloads `GameData.sav`, `SystemData.sav`, `GameUserSettings.ini`
  but **never `ChallengeData.sav`** (no `ChallengeData` reference in the file;
  p12-open-7 class unresolved); it hardcodes `game.difficulty = BcsDifficulty::Normal`
  (line 1080), rejects clean-room-only `lock_drink`/`reset_glass_location`
  (lines 1062-1067), and maps `bFound = !face_down` as an explicit hypothesis
  (line 1180). `dg_playthrough_core` is not linked by `dg_ps4_app`/`drunken_goddess`.
- Fixture provenance: `python tools\save\gen_bcs_fixtures.py --check` ->
  `14 fixtures (checked), 0 failure(s)` (11 `.sav` + 3 `.ini`; helper
  `par07-agent-24` reproduces the provenance: 8 `.sav` byte-identical to
  original-build captures, 3 synthetic `.sav`, 3 synthetic INI documents).
- Minor host path detail: C++ `valid_slot` (`bcs_paths.cpp:39-46`) rejects
  empty/`.`/`..`/`/`/`\`/`:`/NUL but not trailing dots/spaces, while Python
  `slot_path` rejects trailing `.`/space; doc claim of trailing rejection only
  holds for Python.

### P07-B — Round-trip and progression scenario tests

Host recovered BCS codec (candidate `2c594d42`):
- `python -m unittest tests.gameplay.test_bcs_save_codec` -> `Ran 73 tests in 0.105s OK`.
- `dg_save_bcs_tests.exe` (ctest #22 host, #23 ps4sim) -> `bcs_save tests: 693 checks,
  0 failures`; test groups include `gvas_header_and_fixture_roundtrip (70)`,
  `typed_default_savegame`, `typed_scalars_roundtrip`, `typed_search_state_struct`,
  `typed_soul_and_rabbit_arrays`, `typed_maps`, `typed_system_save`,
  `unknown_fields_preserved_and_reported (42)`, `version_and_envelope_refusals (64)`,
  `corrupt_and_typed_mismatch_errors (44)`, `game_user_settings_gvas`,
  `settings_ini_roundtrip_and_typed`, `enum_spellings`, `paths_host_ps4_and_overrides`.
- `dg_save_tests.exe` -> `Tests: 31, Checks: 1186, Failed tests: 0, Failed checks: 0`.
- Round-trip on real playthrough saves (fresh p20 run, host BCS):
  - `GameData.sav` save=load 4623 B sha256 `7d65aa3294a208b114342350c57565373368253fcd4cdf74525b248445e5d851`
  - `SystemData.sav` save=load 1869 B sha256 `d007c2b837d04c2766c3f941fe713940939fd2419b59345c7b4044ad15c05071`
  - `GameUserSettings.ini` save=load 464 B sha256 `e57b3c0a171a7eb0d530e9ef333ab75c9fa200094ec1001c7ca586db60088f83`
  - trace line 732: `profile_equal=true`, `settings_equal=true`, `system_equal=true`,
    `save_data_version=3`, `culture_name=en-US`, `game_level=1`, `player_level=1`,
    `coins=50`, `unlocked_drinks=2`, `acquired_souls=1`.
  - Two fresh runs deterministic: `ok=1 records=733 body_records=731 final_tick=2674
    final_screen=load sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`
    (trace 99,258 B); independent `Get-FileHash` on
    `work\par07_p20_run1\save_state\{GameData.sav,SystemData.sav,GameUserSettings.ini}`
    reproduces 4623/`7d65aa32...`, 1869/`d007c2b8...`, 464/`e57b3c0a...`; old run
    `work\par07_p20_oldrun\save_state\GameData.sav` is 5752/`7a3a1ba2...`.
- Original-vs-port default/order coverage: the 8 capture-identical vectors round-trip
  byte-exact through generic and typed codecs; the codec preserves schema property
  order, omits default scalars/empty containers, emits both fields for struct-array
  elements, keeps map insertion order and appends unknown properties verbatim
  (`p12_savegame_forward_props`, `bcs_savegame_unknown_field`).
- Independent helper `par07-agent-37` (`reports/helpers/par07-agent-37.md`,
  branch `agent-37/help-par07` @ `d489fd28`) built the pinned candidate and ran
  its own C++ driver linked against pinned `libdg_save.a` -> **51 checks, 0
  failures**:
  - Default fixture `bcs_savegame_default.sav` 1763 B (`f447f99c...`) loads with
    recovered defaults (`GameLevel=1`, `ChallengeMaxStartedInternalLevel=1`,
    `PlayerLevel=1`, `Difficulty=Normal`, `SearchState.win=true`,
    `bInProgress=false`, `LastSavedTime=0`, `SaveDataVersion=0`), zero wire
    properties, load->save byte-exact. Partial object emits fields in schema
    order with defaults omitted (`GameLevel,bHasSeenLevelHelp,Coins` -> 1893 B
    `4ef2ae38...`).
  - **All-46-field progression scenario** (every `BCS_SaveGame` property
    non-default, deliberately unsorted arrays/maps `{4,1,3,2}`, `{TipB,TipA}`,
    `{KEY_B,KEY_A}`, `{3:5,1:2,2:4}`, SearchState all 12 fields non-default,
    `bWin=false`, 2 soul + 2 rabbit assignments): saved 6347 B sha256
    `b7a5974406f71db2edb6a0f0769acae36d954aa6ab18260d6cdfdfffdcdc18e7`,
    wire list = all 46 schema properties in schema order, reload equals input,
    second save byte-identical, independent Python typed codec reports the same
    values and re-serializes byte-exact.
  - `bcs_savegame_unknown_field.sav` load->save byte-exact; after editing
    `Coins=77` wire order is `Coins,FutureFlag` (1843 B
    `acbde1a0...`), unknown property survives reload; Python round-trip exact.
  - SystemData `bcs_system_culture.sav` unchanged 1869 B `d007c2b8...`;
    edited `ja-JP` reloads equal (1869 B `2e6159ef...`). INI layout fixture
    1386 B parses, untouched apply byte-exact, 11 inherited `UGameUserSettings`
    keys reported as `unknown_keys`, fresh defaults emit exactly 16 observed
    keys 464 B `e57b3c0a...` (same as playthrough settings).
  - `bcs_savegame_file_version4.sav` refused by C++ `parse_gvas` with
    `UnsupportedVersion`; Python strict refuses, Python tolerant
    (`LoadPolicy(strict=False)`) accepts FileVersion=4 and re-serializes 1763 B;
    `bcs_savegame_future_data_version.sav` (SaveDataVersion=4) refused.
- **Host runtime progression gap (helper `par07-agent-37`):** `src/runtime/runtime_app.cpp`
  uses `BcsBootSaveStore` for `SystemData.sav` + `load_bcs_settings`/`save_bcs_settings`
  for the INI, but `src/runtime/bcs_runtime.cpp` `BcsBootSaveStore::load` only
  records `game_data_present_`/`challenge_data_present_` existence and `save()`
  writes only `SystemData.sav`; it never loads or saves the `BCS_SaveGame` profile.
  Only `dg_playthrough` writes/reads `GameData.sav` directly.
- Host p20 round-trip scope is partial: the save/load stage verifies GameData,
  SystemData and INI only; `ChallengeData.sav` is never written or reloaded (see
  P07-A), `Difficulty` is hardcoded Normal, `SystemData.CultureName` hardcoded
  `en-US`, `LastSavedTime=0` pinned for determinism, and only 8 non-default
  top-level `BCS_SaveGame` properties are written in this scenario (other
  recovered progression fields remain defaults; codec exercises all 46).
- **PS4 target round-trip is a different format:** `dg_persistence_tests.exe` ->
  `Summary: 25/25 tests passed` (DGRS typed round-trip/atomic backup, corrupt
  quarantine/backup recovery, newer schema preservation, slots, legacy d09 migration,
  boot flow). `dg_ps4_runtime_engine_tests.exe` -> `PASS` (real DGRS persistence
  save/load roundtrip over `RuntimeEngine`, `persistence_saves>=2`, `loads>=2`).
  Those tests prove internal consistency of the legacy stores, not parity with
  original `BCS_SaveGame`/`BCS_SystemSaveGame`/INI semantics.
- **BLOCKED:** no original UE runtime save/load scenario capture exists to compare
  live round-trip values/order beyond the committed capture vectors and exe
  disassembly; PS4 target cannot load an original `.sav` to test round-trip parity.

### P07-C — p20 GameData.sav / trace lines 724/728/732

On pinned candidate `2c594d42` the committed p20 golden is **stale**:
- `analysis/parity/p20_trace_golden.json`: `trace_sha256=8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`,
  `trace_bytes=99102`, `records=732`, `save_load` entries GameData 5752 B
  `7a3a1ba2acc03c40b250a6670efb455377340b18541ae2462eab9732247961e7`,
  SystemData 1869 B `d007c2b8...`, settings 464 B `e57b3c0a...`.
- `analysis/parity/p20_full_playthrough.trace.jsonl`: 732 lines; line 724 =
  `save GameData 7a3a... 5752 tick 2651`, line 725 = save SystemData, line 726 =
  save settings, line 727 = state load_profile tick 2670, line 728 = load GameData
  `7a3a...` 5752, line 729/730 = SystemData/settings, line 731 = `save_load_verified`
  event, line 732 = counters (`records=732`, `save_profile_bytes=5752`,
  `save_profile_sha256=7a3a...`). `docs/parity_playthrough.md` lines 166-269 also
  pin `8b579471...`/732/5752.
- Fresh `dg_playthrough.exe --repo-root C:\dgps4-a34\work\cand-p95 --out
  work\par07_p20_run1 --save-dir ... --trace ... --summary ...` (and run2) -> rc=0,
  `ok=1 records=733 body_records=731 final_tick=2674 final_screen=load
  sha256=47417b66...` (trace 99,258 B). Fresh trace lines shifted +1:
  724 state `save_profile` tick 2650; 725 save GameData `7d65aa32...` 4623 B tick 2651;
  726 SystemData `d007c2b8...` 1869 B; 727 settings `e57b3c0a...` 464 B;
  728 state `load_profile` tick 2670; 729/730/731 loads with identical hashes;
  732 `save_load_verified` (`profile_equal=true`, `settings_equal=true`,
  `system_equal=true`, `save_data_version=3`, `culture_name=en-US`, `game_level=1`,
  `player_level=1`, `coins=50`, `unlocked_drinks=2`, `acquired_souls=1`); 733 counters.
- Reproduced old p20 branch (`work\orig-p20` @ `origin/agent-44/p20` `48388701`)
  built and run -> `records=732 body_records=730 sha256=8b579471...` and
  `GameData.sav` 5752 B `7a3a1ba2...`; SystemData/settings hashes identical to fresh.
  The old run's bar-round note is `entries=559 ticks=32 fnv_hash=f142f4eacaa64e57`;
  the fresh run is `entries=560 ticks=32 fnv_hash=be9a6e1aeb039f74`, so an extra
  record was inserted early in the bar-round stage (committed old line 723 is the
  `save_profile` state; fresh line 724 is the same state shifted +1). Fresh trace
  line 140 is the new event `{"data":{"seq":10,"state":"Start"},"detail":
  "level=1 round=1 fam_alcohol_max=6 round_cost_base=10 hard=false","name":
  "level_runtime","tick":2571,"type":"event"}`; `level_runtime` does not occur in
  the old trace. Independent helper `reports/helpers/par06-agent-12.md`
  (`agent-12/help-par06` @ `e64b09ff`, fetched and read) reports the same event and
  r15 `entries 559 -> 560`; confirmed here by old/fresh summary counters
  (`records 732 -> 733`, `body_records 730 -> 731`) and trace line 140.
- Root cause of the GameData delta: candidate p95 merged recovered p16 native search
  placement (`src/gameplay/search_native_placement.{h,cpp}`, `build_soul_assignments`
  in `search_runtime.cpp` calling `place_catalog_souls`/`make_recovered_draw_context`;
  commits `7c03296a`, `cfd1a523`, merged via `ed674676`/`3230ea62`/`5cd12da0`).
  `docs/gameplay/search_runtime.md` §"Soul assignment placement" documents recovered
  default state = 3 drawn Unique assignments, WallMirror/ToiletMirror empty.
  Decoded old vs fresh GameData (`python work\diff_gamedata.py`): **7 diff lines,
  0 non-`SoulAssignments` lines** — `LEN SearchState.fields.SoulAssignments 12 -> 3`;
  old had WallMirror GOLD01/SILVER01, ToiletMirror ICE01..03, Gramophone Pride03,
  GramophoneBox Order01, PaintingRight Lust03, PaintingLeft Gluttony02, Armor Envy01,
  CounterShelf Greed04, FamWallet Envy03; fresh has PaintingRight
  `SOULS_UNIQUE_GREED01`, PaintingLeft `SOULS_UNIQUE_PRIDE01`, Armor
  `SOULS_UNIQUE_CHARITY01`. Every other field incl. `RabbitSpotName=RabbitBarTable`
  and `RabbitAssignments` is identical; the 1129-byte delta (5752 -> 4623) is
  entirely explained by `SoulAssignments` 12 -> 3. Both the line shift (+1 record)
  and the GameData bytes are stale in the committed golden/docs.
- Independent helper `par07-agent-44` (`reports/helpers/par07-agent-44.md`,
  branch `agent-44/help-par07` @ `e269c72e`) reproduced everything on
  `a520f1f1` (no p20/save/gameplay diff vs `2c594d42`) with `ctest` **198/198
  passed** (34.81 s): fresh runs deterministic 733 rec / 99,258 B / `47417b66...`
  (`p20_trace_tool.py determinism` PASS), old pre-merge commit
  `48388701` rebuilt -> 732 rec / 99,102 B / `8b579471...` + 5752 B `7a3a1ba2...`
  byte-identical to committed golden. **Byte-exact cross-swap proof** using
  `tools/gameplay/bcs_save_codec.py`: old GVAS with only
  `SearchState.SoulAssignments` replaced by the fresh 3-list serializes to 4623 B
  `7d65aa32...`; fresh GVAS with only the old 12-list serializes to 5752 B
  `7a3a1ba2...`. Old 12 entries came from the removed pre-p16 host-only builder
  (5 fixed specials + 7 shuffled plain spots); fresh 3 entries
  (`PaintingRight->SOULS_UNIQUE_GREED01`, `PaintingLeft->SOULS_UNIQUE_PRIDE01`,
  `Armor->SOULS_UNIQUE_CHARITY01`) are exactly `native_draw_search_assignments` /
  original `DrawSearchAssignments 0x144e2c080` default-state output with CDO
  `SoulDropCount=3`, `UniqueSoulDrawRate=80`, `SoulSpotCandidates={8,7,3,9}`
  (original-exe probes re-run on this RDP: `p16_agent28_search_provenance_probe.py
  --check` **81/81 checks, failed=0 rc0**; `p16_agent39_level_data_probe.py
  --check` **122/122 checks, all_ok rc0**). Other trace deltas: inserted
  `level_runtime` event at fresh line 140 (`level=1 round=1 fam_alcohol_max=6
  round_cost_base=10 hard=false`, tick 2571) shifts later lines +1; 6 `Fam` drink
  denominators `/14 -> /6` at ticks 2575, 2580, 2585, 2590, 2596, 2601 match
  cooked `DA_GameLevel_01` round-1 `FamAlcoholMax=6`, `GetRoundCostBase=10`
  (`analysis/gameplay/extracted/data/game_levels.json` sha256 `d832d43a...`,
  `p87_agent39_level_cost_native.json` 875 vectors / 0 mismatches); old `/14`
  was removed host hardcode. `analysis/parity/p20_trace_golden.json` proposed
  regeneration (2,595 B sha256 `75341afa11140aff0dffc0bc440c5b224604e93a5a7f62e469166dcc226d1574`,
  same as agent-12 P06-A) passes `check-golden`; committed golden fails rc=1 (6
  mismatches); `p20_agent47_scoring_flow_audit.py --trace <fresh>` FAIL 77/79
  (`session.entries 559 vs 560`, hash `9b591e95... vs be9a6e1aeb039f74`);
  `p20_agent35_acceptance_audit.py` hard checks 19/20 (only
  `deliverables.reference_trace_and_golden` fails, 8 gaps); `p20_agent9_host_integration_check.py`
  PASS 10/10. Stale pins to refresh: `analysis/parity/p20_full_playthrough.trace.jsonl`,
  `analysis/parity/p20_trace_golden.json`, `docs/parity_playthrough.md`,
  `analysis/parity/p20_agent21_reference_flow_evidence.json`,
  `tools/parity/p20_agent21_reference_flow/run_reference_flow.py`,
  `analysis/parity/p20_agent{31,35,47,9}_*.json`, `docs/ps4/P93_P95_BIG_TEAM_SPLIT.md`
  P93-11 and p93/p95 report pins, plus the hard-coded `'559-entry'` literal at
  `src/playthrough/playthrough.cpp:1449` reported by P06-B.
- Residual caveat flagged by helper `par07-agent-44` (pre-existing, not the delta
  cause): `SearchRuntime` generates assignments in its constructor and
  `SearchRuntime::start_search_from_lose()` only sets `state.last_result=Lose`
  without calling `regenerate_assignments()`, so saved assignments use the
  normal-pool draw (`param3=1`) rather than a fresh `ByLose` (`param3=0`) draw;
  needs r18/p16 owner review for strict original Lose-start sequencing.
- Original comparison: fresh default-like values (`GameLevel=1`,
  `ChallengeMaxStartedInternalLevel=1`, `PlayerLevel=1`) agree with the p73
  `probe33` original default capture evidence (`reports/tasks/p73.md:73`,
  `analysis/gameplay/save_format_recovered.json:2552`). The fresh 3-soul result is
  the recovered native `DrawSearchAssignments` body (`0x144e2c080`) mapped over
  cooked level defaults `3 / 80 / {8,7,3,9}` (`docs/gameplay/search_runtime.md`
  lines 24-72), replacing the legacy host shuffler; whether that placement equals
  a live original save payload is unproven (no original save bytes/live capture in
  the corpus). No original p20-equivalent trace/save goldens exist (p02/p49 are
  reference-only, `gate=false`, no save digests per `par06-agent-12` report), so
  original-vs-fresh trace parity is **BLOCKED**; the stale golden is a
  port-internal mismatch.
- Audit (`tools\qa\p20_agent35_acceptance_audit.py`):
  - fresh trace -> `verdict=FAIL`, only `[FAIL] deliverables.reference_trace_and_golden`
    (`reference_trace_sha=8b579471... trace_sha=47417b66... golden_sha=8b579471...`),
    all other checks PASS; gaps=8 incl. `save_format_p73_host_payload`.
  - committed trace -> FAIL `trace.save_load_digest_pairs` (`on_disk: False`,
    analysis/parity has no save_state files), passes reference golden; gap
    `save_format_not_recovered_gvas_ini` (stale vs p73 codec).
- `reports/helpers/p93-agent-47.md` @ `683910ea`, `work\p93-a47.md` only noted the
  stale golden vs fresh `3dc12fa8`/`47417b66`; `3dc12fa8` was **not** reproduced
  locally (two deterministic fresh runs give `47417b66...`); no fix was delivered.
- **Fix not applied on pinned candidate** (owner branch is report-only). Required
  fix scope: regenerate `analysis/parity/p20_full_playthrough.trace.jsonl`,
  `p20_trace_golden.json` (sha `47417b66...`, 99,258 B, 733 records, save_load arrays
  with 4623/`7d65aa32...`), `docs/parity_playthrough.md` pins, and any audit
  expectations; the acceptance audit must then pass on fresh candidate.

### P07-D — Corrupt, missing and legacy save behavior

Original loader (`docs/gameplay/save_format_recovered.md` §4 lines 361-411, loader
`0x142890130`; probes from p73/probe31; `reports/tasks/p12.md` lines 42-52,98-105,
127; `reports/tasks/p73.md` lines 79-88,217 — p73 itself flags the strict
`FileVersion != 3` refusal as an intentional port policy and notes coordinating a
`gvas.cpp` update with p12):
- Magic != `GVAS`/short -> rejects (`g_badmagic`); `FileVersion<3` (2) -> rejects
  (`d_ver2`, legacy branch at `0x1428902f1`); `FileVersion>3` (4) -> **tolerates**
  (`c_ver4`, no upper bound in loader); UE4 523 / UE5 1019 tolerated (lower not
  probed); `CustomVersionFormat!=3` -> loader passes low byte; wrong class ->
  rejects (`h_badclass`); truncated -> rejects (`j_truncated`); unknown properties
  ignored by game logic; `SaveDataVersion>3` not probed; legacy scan `0x1461b0cf0`
  scans `DrunkenGoddessReflux/*.sav` and migrates (path builder `0x1461b1090` calls
  it at `0x1461b1246`). Corrupt/missing fallback behavior after loader rejection was
  not captured live.

Port host BCS codec/runtime:
- Python `DEFAULT_POLICY` (strict): `FileVersion==3`, UE4>=522, UE5>=1018,
  `CustomVersionFormat==3`, `SaveDataVersion 0..3`. `ORIGINAL_TOLERANT_POLICY` exists
  only in Python (`strict=False`, no max FileVersion, no package floors).
- C++ `gvas.cpp:907-927` hardcodes `file_version != kGvasFileVersion` ->
  `UnsupportedVersion` and package floors; **no tolerant C++ API/policy** (`gvas.hpp`
  has no policy field). So the host C++ codec (and `BcsBootSaveStore`/host runtime)
  **rejects FileVersion 4 that the original tolerates**; Python strict does too,
  Python tolerant accepts (`bcs_savegame_file_version4.sav` -> strict
  `UNSUPPORTED_VERSION`, tolerant OK `file_version=4`; `p12_file_version2.sav` ->
  refused both).
- Python error checks run: `bcs_savegame_file_version4.sav` strict ERR
  `FileVersion 4 refused by strict policy (expected 3)` / tolerant OK; synthetic
  bad magic -> `INVALID_ENVELOPE: bad magic b'XXXX'`; truncated 100 B ->
  `PARSE_ERROR: custom version table truncated`; empty -> `INVALID_ENVELOPE: file
  shorter than 4-byte magic`; future `SaveDataVersion=4` -> generic parse OK,
  tolerant `load_typed` still `UNSUPPORTED_VERSION: SaveDataVersion 4 is newer
  than supported 3`.
- Host runtime behavior tests (`dg_runtime_app_tests.exe` -> `Summary: 26/26 tests
  passed, 0 failed checks`; log `work\par07_runtime_app_tests.log`):
  - `recovered_bcs_settings_missing_corrupt_and_paths`: missing INI -> recovered
    class defaults, **writes a clean INI immediately** (`settings_written=1`),
    next run loads it; corrupt INI -> defaults recovered
    (`settings_recovered=1 settings_written=1`), clean document rewritten, next run
    OK; minimal INI untouched. `loaded_bcs.cpp` unknown keys/comments preserved only
    when input parses.
  - `recovered_bcs_system_save_roundtrip_unknowns_newer_corrupt`: absent
    `SystemData.sav` -> `BootSaveStatus::NotFound`, defaults; valid v3 -> loaded;
    unknown properties preserved byte-wise across edit/save; newer
    `SaveDataVersion>3` -> `Corrupt`, `refuse_overwrite_newer=true`, file preserved
    untouched and save refused (`refusing to overwrite newer SystemData.sav`); corrupt
    garbage `"not a gvas file"` -> `Corrupt` (`InvalidEnvelope`), defaults, subsequent
    save overwrites with valid v3 (no `.corrupt`/`.bak`).
  - `runtime_save_refuses_newer_and_recovers_corrupt`: newer file in save root ->
    runtime surfaces refusal, `refused_newer=1`, `SaveWriteFailed`, file untouched,
    INI written; garbage `SystemData.sav` -> recovered defaults + valid v3 rewritten
    + INI written + reaches gameplay (`recovered_corrupt`, `system_version=3`).
- Host BCS runtime has **no legacy scan/migration**: `BcsPaths.legacy_save_root` is
  populated for Windows (`bcs_paths.cpp:82`) but `git grep legacy_save_root` shows
  only `bcs_paths.cpp` + `test_bcs_save.cpp` consumers; `legacy_save_candidates`
  exists only in Python `tools/gameplay/bcs_save_codec.py` (and tests). The
  original's `DrunkenGoddessReflux/*.sav` legacy migration is therefore absent from
  the C++ runtime and from the PS4 target.
- PS4 target (`drunken_goddess`) legacy `PersistenceService` behavior
  (`dg_persistence_tests.exe` 25/25, log `work\par07_persistence_tests.log`):
  - `service_corruption_quarantine_and_backup_recovery` (test lines 953-1023):
    corrupt primary + valid backup -> `RecoveredFromBackup`, rewrites primary,
    quarantines bad bytes to `.corrupt`; corrupt primary + corrupt backup ->
    `DefaultsAfterCorruption`, both quarantined (`primary.corrupt`, `.bak.corrupt`),
    primaries removed; `update_*` refuses to overwrite unrecoverable corrupt file;
    next update starts from defaults.
  - `service_newer_schema_is_preserved` (lines 1025-1104): newer `schemaVersion`
    -> `UnsupportedNewerVersion`, defaults returned, direct saves/update/language
    sync/boot state refuse (`UnsupportedVersion`), bytes untouched, no `.bak`/`.corrupt`.
  - `service_legacy_settings_migration_from_json` (lines 1452-1506) and
    `service_legacy_envelope_at_primary_settings_path` (lines 1629-1717): migrates
    legacy d09 FNV-envelope JSON (`settings.json` at legacy root/heuristic candidate,
    or legacy envelope at `config/settings.sav`) to DGRS schema v2, rotates raw
    legacy bytes to `.bak`, leaves source byte-identical. Legacy root on PS4 is
    `/data/drunken-goddess-reflux` (`persistence/paths.cpp:64-72`), active root
    `/data/DrunkenGoddessReflux/save`.
  - This is clean-room DGRS behavior, not original GVAS behavior: it never reads
    original `GameData.sav`/`SystemData.sav`/`GameUserSettings.ini`; original GVAS
    files on PS4 would be ignored (only legacy `settings.json`/slots JSON are
    migration inputs). Corrupt/quarantine/backup semantics are port-specific,
    unproven for the original. Note the PS4 path layout has the double-`save`
    layer: active root is `/data/DrunkenGoddessReflux/save`, so default stores
    land at `/data/DrunkenGoddessReflux/save/save/{profile,system,challenge}.sav`
    and `/data/DrunkenGoddessReflux/save/config/{settings,achievements}.sav`,
    whereas recovered BCS policy expects `/data/DrunkenGoddessReflux/GameData.sav`
    etc. (see P07-A).
- Summary of differences: (1) original tolerates FileVersion>3/no package floor,
  host C++ strict refuses; (2) original has legacy `DrunkenGoddessReflux/*.sav`
  scan, port C++/PS4 does not; (3) host BCS corrupt SystemData is overwritten
  without quarantine/backup while PS4 legacy target quarantines/recovers backups;
  (4) PS4 target format/layout wholly incompatible with original GVAS saves;
  (5) original post-corrupt/missing fallback and `SaveDataVersion>3` behavior
  unprobed (BLOCKED).

### P07-E — Progression, unlock and economy vs original

Data and recovered logic (verified directly against original exe/cooked exports on
pinned candidate `2c594d42`):
- `python tools\gameplay\p95_agent1_original_crossreview.py --root . --json-out
  C:\dgps4-a34\work\par07_crossreview.json` -> rc=0 (log `work\par07_crossreview.log`,
  json sha256 `11c9fa0bb127cf2094dc3addd384d83a4f161ad554bd4e655231318ec72c43ab`):
  `SUMMARY verdict=PASS pass=14 warn=2 fail=0 total=16`.
  - PASS `exe.identity` (size 151,393,064 sha256 `9c657b78...`), `exe.real_body_pins`
    (8/8), `exe.function_entry_bytes` (5/5 CalcVictoryCoinReward/AddCoin),
    `exe.cdo_default_reroll_base` (VA `0x144de68a8` bytes `c743500a000000`,
    dword 10).
  - PASS `cooked.fam_skills_vs_dossier`: 19 cooked assets, 19 dossier entries,
    0 issues; rule 1 multipliers `{2,2}` (MultiplyGlassAlcohol 2.0 /
    MultiplyCostCoin 2.0), rule 2 `{3,3}` (3.0/3.0).
  - PASS `cooked.main_game_rule_vs_dossier_runtime`: InitialAlcoholMax=14, hard
    1.5/0006/2.0, search 4/5, selfdestruct 3, unlocked=2; issues=0.
  - PASS `cooked.game_levels_vs_dossier_runtime`: levels=5 rounds=111 items=51
    combos=30; L1 serialized-absent defaults `rerollCostBase` -> dossier 10; issues=0.
  - PASS `data_repro.source_pins` (index `1163b513...`, census `bd61f6a7...`,
    stale-pin datasets=0), `data_repro.compile_semantics` (fresh compile rc=0,
    semantic diffs=0, pin-only diffs=0, missing=0), `data_repro.index_dataset_hashes`
    (0 mismatch), `code.no_synthetic_victory_coin_hook`,
    `code.session_recovered_wiring` (8/8 recovered call sites in
    `main_game_session.cpp`), `code.legacy_fam_divergent_functions_not_live`
    (live callers of divergent `fam_next_reroll_cost`/`fam_rule_change_cost` = none;
    30 a57 edge divergences legacy-API-only, `fam_cost_scaler` 0 mismatches),
    `code.session_defaults_match_cooked` (player_alcohol_max=14, fam_alcohol_max=6
    L1R1, game_level_index=1 defaults).
- Recovered scoring/level runtime tests: `dg_scoring_recovered_tests.exe` ->
  `scoring recovered conformance vectors: 414/414 matched (0 failed)`, overkill
  NaN/SSE `19/19 passed`; `dg_p87_agent43_level_state_tests.exe` -> `checks=4075
  failures=0`, 720 vectors / 11 groups. Full ctest 198/198 pass.
- Fresh p20 progression state (host BCS save line 732): `game_level=1`,
  `player_level=1`, `coins=50`, `unlocked_drinks=2`, `acquired_souls=1`
  (matches recovered initial unlocked=2 and rule values above).

**Concrete mismatches (2 cross-review WARNs + known edge gaps):**
1. `code.level_advance_and_rule_change_cost_wiring`: recovered p87/scoring
   level-advance and rule-change-cost APIs exist, but are **not called** by
   `main_game_session.cpp`/`src/ps4_app`/`src/playthrough`; `ctx.game_level_index`
   writes in session = 0 (stays 1). Consequences: levels 2-5 never reached (reroll
   base 20-50, Fam skill tables, Fam alcohol max 36-78, level-5 hard modifiers
   unreachable); rule change accept (T13) never charges `PayFamRuleChangeCost`;
   `search::check_level_advance` is wired only in the separate event_runtime
   condition provider (`src/gameplay/rules/rules.cpp:412`,
   `search_runtime.cpp:451,1178`, `p87_agent43_fam_level_state.cpp:498` have the
   APIs; `main_game_session.h:565` default 1). `main_game_session.cpp:1375` even
   comments that `PayFamRuleChangeCost`/gauge predicate is hypothesized.
2. `code.reroll_cost_rule_multiplier_layer`: `handle_reroll` stacks
   `fam_session_spend_cost(MultiplyCostCoin x2/x3)` **after** native `GetRerollCost`
   (which only sees difficulty `DrinkRerollCostMultiplier` + `ctx.price_scale`), and
   `SessionContext::price_scale` is never written from `active_fam_rule_id` (stays
   1.0f; declared `main_game_session.h:602`, copied at `main_game_session.cpp:787`,
   only p87 state has writer). Native writer of `priceScale(+0x39c)` is not proven;
   nonexistent scale composition differs by intermediate floor; other callers of
   `get_reroll_cost`/`get_fam_rule_change_cost` see unscaled costs.
3. p87 report explicit legacy API gap: `src/gameplay/fam_skill_runtime.cpp` differs
   from native on 30 a57 edge vectors (reroll int32 delta wrap 4, combo -1 fallback
   9, missing single-cost lookup 15, generic change-count int32 overflow 2);
   `--cpp-check` 802/832. Session uses conforming `p87_agent43` module, so this is
   a legacy API cleanup item, not live session path (per p87 report lines 101-114,
   210-216).
4. Save-layer progression fields on PS4 target are legacy DGRS (see P07-A): e.g.
   legacy `ProfileSave` default `player_level=0` vs original `PlayerLevel=1`, and
   missing `LP`/`AlcoholMax`/`PersistentAlcoholMaxBonus`/`Difficulty` fields; host BCS
   path writes correct values.

Fix-as-found board pointers (queue added by integrator 2027-01-01, `origin/main`
`b2ebf335`; checked with `fleet-board.py show` in this session):
- P07-A/P07-B PS4 save persistence format mismatch (DGRS vs original
  GVAS/INI on `drunken_goddess`): **no correctly-scoped fixNN exists yet**.
  Board `fix10` (claimed a30) title says "PS4 movie/audio codec parity: legacy
  DGRS vs host BCS mismatch (par07)" and its brief scopes it to original
  audio/movie cue payloads and `drunken_goddess` movie/audio decode, **not**
  save-file persistence; `fix06` (claimed a28) is the PS4 synthetic/memory
  gameplay path + 46 unresolved mechanics, which overlaps real BCS-on-PS4
  runtime wiring but is not a save-format fix. Owner flags this board scoping
  mismatch for the integrator and asks for a dedicated PS4 BCS save-persistence
  fix task (owner report + evidence ready on `agent-34/par07` @ `af585ca5`).
- P07-C stale p20 golden + original per-tick parity -> **fix08** (claimed a10)
  matches scope ("Fix p20 playthrough trace golden drift and original per-tick
  parity gap (P06-A)").
- P07-D tolerant loader / legacy scan / corrupt quarantine -> **no dedicated
  fixNN yet**; flagged for the integrator/next fix slot.
- P07-E level-advance/rule-change/price-scale wiring -> partially covered by
  **fix06** (unresolved mechanics) but needs a P07-E follow-up task.
All are **OPEN** at report time.

### Helper coverage

Board auto-assigned helpers after owner request: agent-24 (P07-A),
agent-37 (P07-B), agent-44 (P07-C). All three delivered reports on their own
`agent-<N>/help-par07` branches and recorded board `helper-done` (read/verified
by owner before `done`):

| Row | Helper | Branch/commit | Report | Verdict / key contribution |
|---|---|---|---|---|
| P07-A | agent-24 | `agent-24/help-par07` @ `a1654f42eaf417f009c38100d629aa081c8aad74` | `reports/helpers/par07-agent-24.md` (42,684 B) | Host BCS/GVAS/INI codec PASS-with-open-items (14/14 fixtures, 20 vectors, 4/4 ctest, 73 tests); PS4 target MISMATCH: DGRS JSON not BCS/GVAS/INI, double-`save` path `/data/DrunkenGoddessReflux/save/save/*`, BCS unreachable from `drunken_goddess`, playthrough omits `ChallengeData` + hardcodes `Difficulty=Normal`. Owner spot-checked `paths_ps4.cpp`/`persistence/src/paths.cpp`, `playthrough.cpp:1062-1180`, `gen_bcs_fixtures.py --check`, and folded all findings into P07-A/P07-B. |
| P07-B | agent-37 | `agent-37/help-par07` @ `d489fd28b1dd1511339ce5644b754ab7e49a60cd` | `reports/helpers/par07-agent-37.md` (23,860 B) | Host codec 51/51 checks incl. all-46-field progression scenario + deterministic playthrough PASS; flagged FileVersion-4 tolerance gap, stale committed p20 trace/GameData, `BcsBootSaveStore` never loads/saves `BCS_SaveGame` profile, playthrough only 8 non-default top-level fields; PS4 DGRS-vs-GVAS MISMATCH. Owner reproduced key hashes and folded findings into P07-A/P07-B. |
| P07-C | agent-44 | `agent-44/help-par07` @ `e269c72e1ab6deb6a0f50d9118d082b27bb8f9ca` | `reports/helpers/par07-agent-44.md` (24,382 B) | MISMATCH = stale artifacts, delta faithful: fresh 733 rec / 99,258 B / `47417b66...`, GameData 4623 B `7d65aa32...` vs old 5752 B `7a3a1ba2...` differs ONLY `SearchState.SoulAssignments` 12->3 = recovered native `DrawSearchAssignments`/CDO (probes 81/81 + 122/122); p87 `level_runtime` + FamAlcoholMax 14->6 per cooked `DA_GameLevel_01`; stale pins fail check-golden / agent47 77/79 / agent35 hard 19/20; proposed golden `75341afa`; ctest 198/198; original trace/save digest unavailable -> original runtime parity BLOCKED/ORIGINAL_PARITY_GAP. Owner re-ran probes and golden checks, cross-checked diff, folded findings + `start_search_from_lose` caveat into P07-C. |
| P07-D | owner | `agent-34/par07` | this report | Owner-covered: original loader tolerance vs host strict C++ (`FileVersion=4`), legacy scan absent in C++ runtime, PS4 legacy DGRS quarantine/migration vs original GVAS behavior. |
| P07-E | owner | `agent-34/par07` | this report | Owner-covered: original cross-review 14 PASS / 2 WARN / 0 FAIL on restored original exe; scoring 414/414; p87 4075 checks; concrete level-advance/rule-change/price-scale wiring gaps. |

Every row P07-A..E has a truthful PASS/BLOCKED/MISMATCH verdict above; helper
reports live on their own branches (not merged into `agent-34/par07`).

## Changes

- Added this parity report `reports/tasks/par07.md` only (no candidate code edits
  on `agent-34/par07`; no original binaries/media committed; no secrets). Second
  owner session (fresh RDP after provider free limit) re-linked the preserved
  `work\cand-p95` worktree, re-fetched `C:\dgps4-cache\original` via
  `python bin\ps4-fetch.py ensure`, re-ran the checks below and integrated the
  delivered helper reports (a24/a37/a44) into P07-A/P07-B/P07-C and Helper coverage.
- No fix was applied to the pinned candidate by this owner for the mismatches
  above; each row records the exact fix scope / blocker and fix-task pointer
  (fix08 matches P07-C; fix10/fix06 scope mismatch flagged for P07-A/P07-B;
  P07-D and PS4 save persistence need dedicated fixNN tasks).
- Evidence artifacts kept outside git in `C:\dgps4-a34\work\`: build/test logs
  (`build-cand-*.log`, `save-tests.log`, `par07_*.log`), p20 runs
  (`par07_p20_run1`, `par07_p20_run2`, `par07_p20_oldrun`), decoded GameData
  (`old_gamedata_decoded.json`, `fresh_gamedata_decoded.json`, `diff_gamedata.py`),
  cross-review JSON (`par07_crossreview.json`), audits (`par07_audit_fresh`,
  `par07_audit_committed`).

## Verification

All commands run from `C:\dgps4-a34\work\cand-p95` (pinned commit
`2c594d427ecd8ce812937b0572227aa940326d69`) unless noted. `rc` is the process exit code.

| Check | Command | Result |
|---|---|---|
| Candidate identity | `git -C work\cand-p95 rev-parse HEAD` | `2c594d427ecd8ce812937b0572227aa940326d69` |
| Host build | `cmake -S . -B build-cand -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON -DCMAKE_CXX_COMPILER=g++` + `cmake --build build-cand` | rc=0; log `work\build-cand-build.log` |
| Full ctest | `ctest --test-dir build-cand -j 4 --output-on-failure` | rc=0, **198/198 passed** in 28.75s (`work\build-cand-ctest.log`) |
| Save/persistence ctest | `ctest --test-dir build-cand -R "^dg_(save\|persistence\|runtime_app\|ps4_app\|playthrough\|p20)" --output-on-failure` | rc=0, 10/10 passed 15.80s (#20-23, 171, 179, 188, 196-198) |
| BCS C++ tests | `build-cand\bin\dg_save_bcs_tests.exe` | rc=0, 693 checks / 0 failures (16 groups); ps4sim build ctest #23 passed |
| Legacy save tests | `build-cand\bin\dg_save_tests.exe` | rc=0, 31 tests / 1186 checks / 0 failed |
| Host runtime tests | `build-cand\bin\dg_runtime_app_tests.exe` | rc=0, 26/26 passed |
| Legacy persistence tests | `build-cand\bin\dg_persistence_tests.exe` | rc=0, 25/25 passed |
| PS4 engine persistence | `build-cand\bin\dg_ps4_runtime_engine_tests.exe` | rc=0, `dg_ps4_runtime_engine_tests: PASS` |
| p20 edge flows | `build-cand\bin\dg_p20_edge_flows_tests.exe` | rc=0, 5 tests / 0 failed (incl. persisted level advance, boot replay determinism) |
| Playthrough tests | `build-cand\bin\dg_playthrough_tests.exe` | rc=0, 2 tests / 0 failed |
| Scoring recovered | `build-cand\bin\dg_scoring_recovered_tests.exe` | rc=0, 414/414 + 19/19 |
| p87 level state | `build-cand\bin\dg_p87_agent43_level_state_tests.exe` | rc=0, checks=4075 failures=0 |
| Python BCS vectors | `python tools\gameplay\validate_save_format.py` | rc=0, OK 20 vectors (32193 bytes), 11/11 pins, analysis sha256 `e17cac06...` |
| Python vector gen | `python tools\gameplay\gen_save_vectors.py --check` | rc=0, 20 vectors + manifest, 0 failures, 11/11 pins |
| Python analysis check | `python tools\gameplay\build_save_format_analysis.py --check` | rc=0, OK 80423 B sha256 `e17cac06...` |
| Python codec tests | `python -m unittest tests.gameplay.test_bcs_save_codec` | rc=0, Ran 73 tests OK (0.105s) |
| Original cross-review | `python tools\gameplay\p95_agent1_original_crossreview.py --root . --json-out C:\dgps4-a34\work\par07_crossreview.json` | rc=0, PASS pass=14 warn=2 fail=0 total=16; logs `work\par07_crossreview.log` |
| Fresh p20 run1/run2 | `build-cand\bin\dg_playthrough.exe --repo-root C:\dgps4-a34\work\cand-p95 --out work\par07_p20_run1 --save-dir ... --trace ... --summary ...` | rc=0 both, `sha256=47417b66...`, 733 records, 99,258 B |
| Old p20 branch run | built `work\orig-p20` @ `48388701`, same CLI -> `work\par07_p20_oldrun` | rc=0, `sha256=8b579471...`, 732 records; reproduces committed golden |
| p20 audit (fresh trace) | `python tools\qa\p20_agent35_acceptance_audit.py --repo-root C:\dgps4-a34\work\cand-p95 --trace work\par07_p20_run1\trace.jsonl --out work\par07_audit_fresh` | FAIL only `deliverables.reference_trace_and_golden` (stale golden) |
| p20 audit (committed trace) | same with committed trace | FAIL `trace.save_load_digest_pairs` (`on_disk: False`) + gap `save_format_not_recovered_gvas_ini` |
| GameData diff | `python -X utf8 work\diff_gamedata.py` | 7 diff lines, 0 non-SoulAssignments; LEN SoulAssignments 12 -> 3 |
| Corrupt/version probes | python `bcs_save_codec.py validate tests\gameplay\save_vectors\<vec>` + inline `parse_gvas`/`load_typed`/`IniDocument.parse` strict vs tolerant | log `work\par07_cli_probes.log`: CLI uses tolerant policy -> `bcs_savegame_file_version4.sav` rc=0 `file_version=4`; `bcs_savegame_unknown_field.sav` rc=0; `p12_file_version2.sav` rc=1 `UNSUPPORTED_VERSION: FileVersion 2 is older than the recovered v3 layout`; `bcs_savegame_future_data_version.sav` rc=1 `UNSUPPORTED_VERSION: BCS_SaveGame.SaveDataVersion 4 is newer than supported 3`; CLI on `.ini` tries GVAS -> rc=1 `INVALID_ENVELOPE: bad magic b'[Sca'` (not INI-aware); inline strict fv4 -> `FileVersion 4 refused by strict policy (expected 3)`, tolerant OK; bad magic `INVALID_ENVELOPE: bad magic b'XXXX'`; truncated 100 B `PARSE_ERROR: custom version table truncated`; empty `INVALID_ENVELOPE: file shorter than 4-byte magic`; `IniDocument.parse(p12_settings_malformed.ini)` -> `PARSE_ERROR: INI line 3: malformed line 'this line has no equals sign' (expected section, key=value, comment or blank)` |
| Artifact pins | p95 report values (not local artifact) | PKG `c1d9a22a...` 2,784,952,320 B; ELF `a1b86d9f...` 8,561,560 B; eboot `38ff5b9e...` 6,904,240 B; console-PENDING |
| Fixture check (re-run) | `python tools\save\gen_bcs_fixtures.py --check` | rc=0, 14 fixtures checked, 0 failure(s) (11 `.sav` + 3 `.ini`; fixture hashes listed, e.g. default `f447f99c...`, version4 `37655aea...`, system_culture `d007c2b8...`) |
| p16 original probes (re-run on restored original exe) | `python tools\rev\p16_agent28_search_provenance_probe.py --exe <orig> --check`; `python tools\rev\p16_agent39_level_data_probe.py --exe <orig> --repo-root . --check` | rc=0 `checks 81/81 passed; failed=0`; rc=0 `122/122 checks; evidence matches analysis\gameplay\p16_agent39_level_data_evidence.json` |
| p20 golden check (re-run) | `python tools\parity\p20_trace_tool.py check-golden --trace work\par07_p20_run1\trace.jsonl --golden analysis\parity\p20_trace_golden.json` | FAIL rc=1: trace sha `8b579471...` vs actual `47417b66...`; bytes 99102 vs 99258; records 732 vs 733; event 557 vs 558; save_load digest/size differ (stale golden confirmed) |
| p20 determinism (re-run) | `python tools\parity\p20_trace_tool.py determinism --trace run1 --trace run2` | PASS runs=2 identical=true sha256 `47417b66...` bytes=99258 records=733 |
| Independent hashes (re-run) | `Get-FileHash work\par07_p20_run1\save_state\*` + run2/oldrun traces | GameData 4623 `7d65aa32...`, SystemData 1869 `d007c2b8...`, settings 464 `e57b3c0a...`; run1=run2 trace `47417b66...`; oldrun trace `8b579471...` + GameData 5752 `7a3a1ba2...` |
| Host test binaries (re-run) | `build-cand\bin\{dg_save_bcs_tests,dg_save_tests,dg_runtime_app_tests,dg_persistence_tests,dg_ps4_runtime_engine_tests,dg_playthrough_tests}.exe` | 693 checks/0 fail; 31 tests/1186 checks/0 fail; 26/26; 25/25; `PASS`; 2/2 |
| Python BCS checks (re-run) | `gen_save_vectors.py --check`; `validate_save_format.py`; `build_save_format_analysis.py --check`; `unittest tests.gameplay.test_bcs_save_codec` | 20 vectors + manifest 0 failures 11/11 pins; OK 20 vectors 32193 B 11/11; OK 80423 B `e17cac06...`; Ran 73 tests OK |
| Helper a37 driver | `par07b_roundtrip.exe <pinned tree> <out>` (C++ linked against pinned `libdg_save.a`, on a37 RDP) | 51 checks, failures=0; all-46-field scenario 6347 B `b7a59744...`; default 1763 B `f447f99c...` |
| Helper a44 fresh/old runs | fresh `dg_playthrough` x2 on `a520f1f1`, old `48388701` run, cross-swap codec proof, `p20_trace_tool.py golden` proposal | fresh 733/99258/`47417b66...`; old 732/99102/`8b579471...`; cross-swap byte-exact; proposed golden 2595 B `75341afa...`; ctest 198/198 |
| Candidate head check | `git diff --stat 2c594d42..origin/agent-2/p95` (`a520f1f1`) | p93 release metadata/reports/docs/scripts/ps4/tests/ps4/tools/ps4 only; no save/runtime/playthrough/gameplay/parity changes |

## Handoff / Next steps

1. **PS4 persistence parity (P07-A/P07-B, blocker for release; needs a dedicated
   save-persistence fix task - fix10 a30 is scoped to movie/audio DGRS only,
   fix06 a28 is gameplay path/mechanics):** make the PS4
   target (`ps4_entry.cpp`/`RuntimeEngine`) use the recovered BCS GVAS/INI layer
   or implement BCS-compatible serializers in `dg_ps4_app`: slot files
   `GameData.sav`, `SystemData.sav`, `ChallengeData.sav` + `GameUserSettings.ini`
   at the agreed PS4 root, with original field names/types/defaults (`PlayerLevel=1`,
   `GameLevel=1`, Int ID arrays/maps, `Difficulty` enum, `LastSavedTime` DateTime,
   `SearchState` incl. `bWin=true` default and `bFound`, `BCS_SystemSaveGame`
   `SaveDataVersion`/`CultureName`). Keep legacy `PersistenceService` out of the
   PS4 save path or add an explicit migrator; re-run `dg_ps4_runtime_engine_tests`
   and new BCS-on-PS4 host simulation tests.
2. **Regenerate p20 golden (P07-C; fix08 a10):** rerun `dg_playthrough` on the fixed candidate,
   commit fresh trace (`47417b66...`, 99,258 B, 733 records) + save_load hashes
   (GameData 4623/`7d65aa32...`, SystemData 1869/`d007c2b8...`, settings 464/
   `e57b3c0a...`) into `analysis/parity/p20_trace_golden.json`, update
   `analysis/parity/p20_full_playthrough.trace.jsonl` and `docs/parity_playthrough.md`
   lines 166-269, refresh acceptance-audit expectations (including
   `save_load_digest_pairs` on-disk paths and `save_format_p73_host_payload` gap),
   then confirm audit PASS on fresh candidate.
3. **Tolerant loader + legacy scan (P07-D; needs fix task, none assigned yet):** add a tolerant C++ GVAS policy
   matching original `FileVersion >= 3`/no package floor (at least accept
   FileVersion>3 as v3 layout, reject <3, bad magic, truncated, wrong class), probe
   original corrupt/missing post-failure and `SaveDataVersion>3` behavior, and wire
   the original `DrunkenGoddessReflux/*.sav` legacy scan/migration into the runtime
   (currently only Python helper/`BcsPaths.legacy_save_root`). Decide/quarantine
   policy for host BCS corrupt SystemData (currently overwrites without backup;
   legacy service quarantines `.corrupt`/recovers `.bak`), and align trailing-dot/
   space slot validation between C++ and Python.
4. **Progression/economy wiring (P07-E; fix06 a28 partially + needs P07-E follow-up):** wire p87 `check_level_advance`/
   `pay_fam_rule_change_cost` (and level transitions) into
   `main_game_session.cpp`/`ps4_app`/`playthrough` so `game_level_index` can reach
   levels 2-5 and T13 charges rule-change cost; upreport native `priceScale(+0x39c)`
   writer and either populate `ctx.price_scale` from `active_fam_rule_id` or remove
   duplicate floor-changing multiplier stacking in `handle_reroll`; fix 30
   legacy `fam_skill_runtime.cpp` edge divergences when p16 API pins are refreshed.
5. **Hardware verification (all rows, BLOCKED on console):** with the fixed package
   on real PS4, test fresh boot, save/load round-trip, corrupt/missing/newer/legacy
   save handling and level-2..5 progression; capture save files and verify against
   original schema. Current p95 status remains 0/12 console gates, verdict BLOCKED.
