# p16 — agent-39 helper: BCS_GameLevelDataAsset draw mapping + EBCS_SearchModeInteractPointID -> spot_short

## Summary

Recovered the B02 cooked level-data mapping that the native
`DrawSearchAssignments` body (`0x144e2c080`) consumes from
`BCS_GameLevelDataAsset`, and the exact stripped-exe
`EBCS_SearchModeInteractPointID` enum (34 values, 0..33) joined to the cooked
map actor `spot_short` values. Delivered as an additive, dependency-free
C++17 slice usable by agent-2's `CatalogDrawContext::spot_by_enum` plus a
deterministic static exe probe and committed evidence JSON.

- Branch: `agent-39/help-p16`, rebased on owner head `ea594b1`
  (original base `e9bfca6`; resolved CMake context conflicts with agent-2's
  merged placement block by keeping both additive blocks).
- New files only plus additive CMake registration; no edits to
  `search_collection.*`, scoring files, agent-2's placement files, or other
  agents' reports.
- Confirmed evidence is static executable bytes + cooked repo exports; no live
  UE object was executed for this slice (see Limitations).

## Findings

### 1. BCS_GameLevelDataAsset draw fields and CDO defaults (confirmed)

Shipping exe `PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`:
size `151393064`, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`,
image base `0x140000000`.

CDO constructor `0x144de6870..0x144de6ab0` (size `0x240`, SHA-256
`656a7c44aa4f66874383a7be18c6f2937c863d18f9c7331d0f5ec60b4e18ddce`),
class name UTF-16 `BCS_GameLevelDataAsset` at `0x1479039b0`, vtable
`0x1479036f0` stored at `0x144de68c4` (`48 8d 05 25 ce b1 02 48 89 03`):

| Field | Offset | Default | Ctor anchor |
|---|---|---|---|
| LevelIndex | `+0x28` | `1` | `0x144de689d` `c7 43 28 01 00 00 00` |
| RerollCostBase | `+0x50` | `10` | `0x144de68a8` `c7 43 50 0a 00 00 00` |
| VictoryCoinMultiplier | `+0x54` | `2` | `0x144de68b6` `c7 43 54 02 00 00 00` |
| SoulDropCount | `+0x58` | `3` | `0x144de68bd` `c7 43 58 03 00 00 00` |
| UniqueSoulDrawRate | `+0x5c` | `80` | `0x144de693a` `c7 43 5c 50 00 00 00` |
| SoulSpotCandidates (TArray<uint8>) | `+0x60` ptr / `+0x68` count | `{8,7,3,9}` | see below |

`SoulSpotCandidates` default: `lea rsi,[rbx+0x60]` at `0x144de68a4`, immediate
`0x09030708` stored at `0x144de6a61` (`c7 44 24 60 08 07 03 09`) =
little-endian bytes `08 07 03 09`; count `mov edi,4` at `0x144de6a49`; count
store `mov [rsi+8],edi` at `0x144de6a77`; array storage helper
`0x14115d520` called at `0x144de6a7f`; 4-byte `memcpy` `0x1467d6535` called
at `0x144de6a8f`.

Reflection property descriptors in the table around
`0x1478efc48..0x1478effa8` independently confirm offsets via the qword
`0x00XX0001` header: LevelIndex `0x28` (`0x1478efc48` -> `0x1478efc78`),
Rounds `0x30`, ChallengeSkipOptions `0x40`, RerollCostBase `0x50`,
VictoryCoinMultiplier `0x54`, SoulDropCount `0x58`
(`0x1478efdf8` -> `0x1478efe28` = `0x00580001`), UniqueSoulDrawRate `0x5c`
(`0x1478efe50` -> `0x1478efe80` = `0x005c0001`), SoulSpotCandidates `0x60`
(`0x1478eff78` -> `0x1478effa8` = `0x00600001`).

`GetLevelData` `0x144e0aec0..0x144e0af7b` (187 bytes, SHA-256
`3231489b3237979f0d98a74e2f5f387bc7a57a21a79be8d7178f28e9ddbed384`):
`r8 = [rcx+0x2d0]` (progress), null -> failure; `eax = edx - 1` (1-based level
index), `< 0` or `>= [r8+0x120]` -> failure; `GameLevelDatas` pointer
`[r8+0x118]`, stride `0x28` (`lea rcx,[rax+rax*4]`, `lea rdi,[rax+rcx*8]`);
resolves the soft object ptr via `0x1414ae5b0`, validates class via
`0x144d0c0f0`; all failure paths return `nullptr` at `0x144e0af74`
(`33 c0 48 83 c4 28 c3`).

`DrawSearchAssignments` `0x144e2c080` reads:
call `GetLevelData` at `0x144e2c57b` (`e8 40 e9 fd ff` -> `0x144e0aec0`,
result in `r13`); candidate data ptr `[rax+0x60]` at `0x144e2c5a6`
(`48 8b 78 60`); candidate count `[rax+0x68]` at `0x144e2c5ad`
(`4c 63 78 68`); limit clamp against `[r13+0x58]` compare
`0x144e2c717` (`45 39 55 58`), `cmovl` `0x144e2c727`
(`45 0f 4c 55 58`); weight cap compare against `[r13+0x5c]` at
`0x144e2c74e` (`41 39 4d 5c`) and `cmovl` at `0x144e2c75b`
(`41 0f 4c 4d 5c`).

### 2. Cooked level assets omit all three draw fields (confirmed)

`analysis/gameplay/extracted/data/game_levels.json` (size `31339`, SHA-256
`d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705`) contains
5 assets `DA_GameLevel_01`..`DA_GameLevel_05`, all
`BCS_GameLevelDataAsset`. None serializes `SoulDropCount`,
`UniqueSoulDrawRate`, or `SoulSpotCandidates`, so every level inherits the
CDO defaults: `SoulDropCount=3`, `UniqueSoulDrawRate=80`,
`SoulSpotCandidates={8,7,3,9}`. `DA_GameLevel_01` also omits `LevelIndex` and
`RerollCostBase` (defaults 1 / 10); levels 2..5 serialize `LevelIndex` 2..5
and `RerollCostBase` 20/30/40/50.

### 3. EBCS_SearchModeInteractPointID exact table + map actor spot_short

Descriptor at `0x14874b418`: name C-string `0x1478d7d88` / UTF-16
`0x1478d7e38` = `EBCS_SearchModeInteractPointID`; array ptr at `+0x20`
(`0x14874b438`) = `0x1478d6e30`; count field at `+0x2c` (`0x14874b444`) =
`0x02000022` (low 16 bits `0x22` = 34); metadata dword `+0x28` = `0x45`,
`+0x30` = `4`; function ptr `+0x00` = `0x144cc25a0`; static getter
`0x144d05340` (`48 83 ec 28 80 f9 01 75 ...`); singleton getter
`0x144d10460`; singleton global `0x148afdaf0`. Array records are 16 bytes
`{char* name; int64 value}`: 34 records with exact values 0..33 and full names
`EBCS_SearchModeInteractPointID::<Name>` (the following 16-byte record begins
another table's `RequiredUnlockedSpecialDrinkCount` entry and is not part of
this enum).

Cooked `analysis/gameplay/search_mode.json` (size `1358834`, SHA-256
`c01d12ea01316188477fbea66c5810819da440b4541fcd19596ee76ff21af7a6`):
`interact_points` has 14 DA_InteractPoint assets; `maps.interact_object_map`
has 30 actors, 29 with an enum `spot_id` and matching `spot_short` equal to
the enum suffix. Mapping rules in
`dg::gameplay::search::p16_agent39`:

- 29 enum values map `spot_short` = exact cooked map actor `spot_short`
  (same as enum suffix). Includes all default candidates:
  `8 PaintingLeft`, `7 PaintingRight`, `3 Gramophone`, `9 Armor`; plus
  `12 ToiletMirror` and `6 WallMirror` (fixed-spot souls).
- 5 enum values have no placed map actor -> `spot_short = nullptr`:
  `0 None`, `1 BarEntrance`, `27 FamRoomDocuments`, `29 FamRoomMemo`,
  `33 ToiletPaintingDoorSide`. Never invented.
- 14 enum values have a cooked `DA_InteractPoint_*` package (reported in
  `interact_point_asset` / `has_interact_point_asset`): `2 BackRoomDoor`,
  `5 BookPile`, `13 Stool`, `14 DoorToToilet`, `15 DoorToBar`,
  `16 KeyItemSpot00` -> `KeySilver`, `17 KeyItemSpot01` -> `KeyGold`,
  `18 SpecialPoint00` -> `KeyGoddessFragment`, `19 ToiletPainting`,
  `26 FamRoomDoorInside`, `27 FamRoomDocuments`, `29 FamRoomMemo`,
  `31 BarPainting`, `32 FamRoomPainting`. Note `27`/`29` are asset-only
  spots: they remain `spot_short=nullptr` for map placement while their DA
  asset is reported separately.

The four default candidates (`8/7/3/9`) and `12/6` are map reward actors with
no dedicated DA_InteractPoint asset; `12 ToiletMirror` and `6 WallMirror` are
also the only cooked soul `FixedSpotCandidates` targets (Ice01-03 Lose ->
ToiletMirror; Gold01/Silver01 -> WallMirror).

## Changes

Base `ea594b1`; one commit plus this report (report included in the branch
via amend). All paths under `repo/`:

- `src/gameplay/p16_agent39_level_data.h` (5804 B, SHA-256
  `df8a4cda0b7e68ff2b909cf940ceb6d17c4953dbd119ad39df913a5a148c9544`) —
  dependency-free C++17 API in namespace
  `dg::gameplay::search::p16_agent39`:
  `interact_point_ids()`, `find_interact_point(uint8_t)`,
  `spot_short_for_interact_point(uint8_t)`,
  `interact_point_asset_for_interact_point(uint8_t)`,
  `default_soul_spot_candidates()`, `cooked_level_draw_data()`,
  `find_cooked_level_draw_data(int one_based_level_index)`, constants
  `kLevelIndexOffset=0x28`, `kSoulDropCountOffset=0x58`,
  `kUniqueSoulDrawRateOffset=0x5c`, `kSoulSpotCandidatesOffset=0x60`,
  `kSoulSpotCandidatesCountOffset=0x68`, `kDefaultSoulDropCount=3`,
  `kDefaultUniqueSoulDrawRate=80`, `kCookedGameLevelCount=5`.
- `src/gameplay/p16_agent39_level_data.cpp` (11389 B, SHA-256
  `fd56e4310e3a18925ca41a23ddf50650b1b6b8ba97902a78b55fa2a2edb1c4c8`) — full
  34-entry enum table, 29 actor `spot_short`s, 14 asset packages, CDO default
  bytes `{8,7,3,9}`, 5 cooked level rows (all draw fields omitted ->
  effective defaults), bounds mirroring GetLevelData 1..5 / nullptr otherwise.
- `tools/rev/p16_agent39_level_data_probe.py` (40678 B, SHA-256
  `e09d0fbb4906804d4af287f0be58a0c56de597cecee6eb3a4b63b820aeeef1d`) —
  stdlib-only static probe (PE32+ parser, no pip deps) verifying exe
  size/SHA, 122 byte/field/branch anchors, enum descriptor/array, CDO ctor,
  GetLevelData, draw reads, reflection offsets, cooked JSON hashes and
  counts; emits deterministic evidence JSON (`--check` reproduces).
- `analysis/gameplay/p16_agent39_level_data_evidence.json` (62097 B, SHA-256
  `b2c432d3399f854b95c4947f7ce49db787007ca82eee505eeeb80df9ed5f0077`) —
  committed evidence (`schema dgps4.p16.agent39_level_data_probe.v1`,
  122/122 checks, all_ok true).
- `tests/gameplay/p16_agent39_level_data_tests.cpp` (10307 B) + additive
  CMake: new `dg_search_p16_agent39` library target / alias
  `dg::gameplay::p16_agent39` (12 lines in `src/gameplay/CMakeLists.txt`),
  test executable `dg_p16_agent39_level_data_tests` and ctest
  `gameplay.p16_agent39_level_data_tests` (15 lines in
  `tests/gameplay/CMakeLists.txt`). Standalone `tests/gameplay` build
  supported.
- `tests/rev/test_p16_agent39_level_data_probe.py` (10567 B) — 8 stdlib
  unittest cases validating evidence schema/122 checks, exact 34-name enum
  table, 29/5 spot mapping, 14 assets, default candidates, 6 requested
  placement bytes, CDO/draw offsets, 5 cooked level omissions, and
  byte-for-byte probe `--check` reproducibility when the exe is present.

## Verification

Commands run from `C:\dgps4-a39\repo` (Python 3.12.10; MinGW g++ 14.2.0;
CMake/Ninja Release root build in `C:\dgps4-a39\build`):

- `python -X utf8 tools\rev\p16_agent39_level_data_probe.py`
  -> `p16 agent-39 probe: OK 122/122 checks; wrote ...evidence.json (62097 bytes, sha256=b2c432d3399f854b95c4947f7ce49db787007ca82eee505eeeb80df9ed5f0077)`
- `python -X utf8 tools\rev\p16_agent39_level_data_probe.py --check`
  -> `OK 122/122 checks; evidence matches ...`
- `python -X utf8 tests\rev\test_p16_agent39_level_data_probe.py`
  -> `Ran 8 tests in 0.167s` / `OK` (including exe reproducibility test)
- Root build on `ea594b1` + commit: `cmake --build C:\dgps4-a39\build` ->
  linked `libdg_search_p16_agent39.a` and
  `dg_p16_agent39_level_data_tests.exe`; `ctest --output-on-failure` ->
  `100% tests passed, 0 tests failed out of 157` (Total 23.46 sec), including
  agent-2 placement (6/6) and agent-37 session tests already merged.
- Targeted root: `ctest -R "gameplay.p16_agent39_level_data_tests"` ->
  `1/1 Passed`.
- Direct run `build\bin\dg_p16_agent39_level_data_tests.exe` ->
  `Summary: 8/8 tests passed, 0 failed checks`.
- Fresh standalone configure/build:
  `cmake -S tests/gameplay -B C:\Users\RDP\AppData\Local\Temp\opencode\p16_agent39_gameplay_build -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe`
  then `cmake --build <bd> --target dg_p16_agent39_level_data_tests`;
  run -> `Summary: 8/8 tests passed, 0 failed checks`.
- Negative control: C++ tests assert unknown bytes 34/35/127/255 return
  nullptr (no invented spots) and level indices 0/-1/-100/6/100/0x7fffffff
  return nullptr; enum table asserts exact 34 values/names and no-map-actor
  values `0,1,27,29,33` have nullptr `spot_short`.

## Handoff / Next steps

- For agent-2 / owner integration of `CatalogDrawContext::spot_by_enum`:
  include `gameplay/p16_agent39_level_data.h` (header SHA above); populate
  `for (const auto& info : dg::gameplay::search::p16_agent39::interact_point_ids()) if (info.spot_short != nullptr) ctx.spot_by_enum[static_cast<uint8_t>(info.value)] = info.spot_short;`
  giving 29 entries; bytes `8=PaintingLeft`, `7=PaintingRight`,
  `3=Gramophone`, `9=Armor`, `12=ToiletMirror`, `6=WallMirror` match
  agent-2's fixture table. Optionally use
  `find_cooked_level_draw_data(level)->soul_drop_count / unique_soul_draw_rate / soul_spot_candidates`
  to fill `CatalogDrawContext::level_data` (effective 3 / 80 / {8,7,3,9} for
  all 5 cooked levels). Do not map `0/1/27/29/33` to spots; for asset lookups
  use `interact_point_asset` / `has_interact_point_asset` (27/29 still have DA
  assets even though no map actor).
- `dg_search_p16_agent39` is additive and already built/registered; owner may
  merge `agent-39/help-p16` directly (one code commit + report commit).
- Optional follow-up (not done here to avoid owner files): add a short
  reference in `docs/gameplay/search_rules_recovered.md` / `search_runtime.md`
  pointing to the CDO anchors `0x144de6870`, `0x144e2c080` and this evidence
  JSON; no changes were made to `search_collection.*`, scoring catalog, or
  generated `.inc` files.
- Judge confidence: exe enum table, field offsets, CDO defaults, cooked
  omissions, and map actor spot_short are **confirmed static facts** (122
  independent checks, 8/8 C++ + 8/8 Python tests, full ctest 157/157).
  Limitation: no live UE runtime object was instantiated/emulated in this
  slice; effective defaults rely on standard UE CDO/archetype inheritance
  backed by the serialized-field omissions and the CDO ctor/draw reads.
