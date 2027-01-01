# p16 — Recovered native search draw placement bridge (helper agent-2, B02 slice)

## Summary

Added a new, additive host/PS4-safe bridge
(`src/gameplay/search_native_placement.{h,cpp}`, CMake target
`dg_search_native_placement`) that maps the cooked search catalog and the
recovered `BCS_GameLevelDataAsset` draw fields onto the recovered native
`DrawSearchAssignments` body (`0x144e2c080`) already implemented in
`search_collection.cpp`. It runs pass 1 (explicit `AppearOn = Lose` Ice01–03),
pass 2 (forward Fisher-Yates over the level `SoulSpotCandidates` bytes, limit
`SoulDropCount`, weight cap `UniqueSoulDrawRate`, weighted pool B), applies the
recovered eligibility predicate `0x144e2f600` to both the weighted pool and the
guaranteed fixed-spot souls (Gold01/Silver01), and resolves output records back
to catalog `spot_short`/`soul_id` strings.

New test executable `dg_search_p16_agent2_placement_tests`
(`tests/gameplay/test_p16_agent2_native_placement.cpp`, 6 tests) verifies the
catalog→`NativeDrawSpot` mapping, Win pass-2 draw, Lose pass-1 draw,
"guaranteed when available" level/win-count/owned gating, eligibility filtering
(prerequisite, MinGameLevel, disabled), limit/cap clamps, and unmapped-record
reporting. No existing source, test, or report file was edited; only additive
CMake entries were added. Full ctest passes 153/153 on the working tree based on
owner head `8204932`.

## Findings

### Confirmed (from committed evidence and exe probes recorded on the task)

- `BCS_GameLevelDataAsset` draw fields (`0x144de6870` CDO constructor, agent-39
  B02 probe posted on `#p16` 13:01Z): `+0x58 SoulDropCount` default `3`,
  `+0x5c UniqueSoulDrawRate` default `80`, `+0x60/+0x68 SoulSpotCandidates`
  `TArray<uint8>` default `[8, 7, 3, 9]`. Cooked `DA_GameLevel_01..05` serialize
  none of them, so every shipped level inherits the CDO defaults.
- `0x144e2c080 DrawSearchAssignments` (p06 U02, already ported in
  `search_collection.cpp` and cross-verified by agent-50/46 vector suites and
  agent-29 strict exe conformance):
  - pass 1 runs for any `param3`; accepts `mode in {1,2}` when `param3 == 0`
    and `mode in {0,2}` when `param3 != 0`; distinct nonzero appear-on bytes;
    single byte costs no LCG step; returns immediately when `param3 == 0`;
  - pass 2 filters zero/already-assigned/duplicate level bytes, runs forward
    Fisher-Yates over them (consuming LCG steps even when `limit == 0`),
    `limit = max(0, min(level+0x58, n))`, `cap = clamp(level+0x5c, 0, 100)`;
  - per slot `rng(100) < cap` selects pool A (category 0, grouped by
    `group_key` at `+0xf8`, max member weight, two LCG steps) else pool B
    (category 1, linear weighted walk); `BuildSearchAssignments` at
    `0x144e2a3f0` uses `rand()` once to seed both seed-pair dwords.
- Eligibility `0x144e2f600` (p06 U04, agent-46 C02): only exact category byte
  `1` (Unique) bypasses the owned-count gate; disabled, min level, allowed
  stages, RequiredLevelWinCount (`+0x120`), required unique special drink
  count (`+0x124`), RequiredTipID (`+0x138`), and GrantKeyItems.Num()
  (`+0x198`) predicates are mapped from `SoulConditionDef` /
  `SoulAcquireEffectDef`.
- Cooked catalog (`src/gameplay/search_collection_data.inc`, generated from
  `analysis/gameplay/extracted/data/souls.json`): 54 souls — 41 Unique, 2
  Special, 11 implicit Common; 38 carry `DrawWeight` and all 38 are Unique;
  9 distinct `DrawSeriesID` groups; 3 souls have `AppearOn = Lose`
  (Ice01–03, fixed `ToiletMirror`); Gold01/Silver01 have empty `AppearOn`,
  `bGuaranteedWhenAvailable`, fixed `WallMirror`; 5 guaranteed total. No
  cooked soul asset sets `AppearOn = Win` (only the `BookPile` interact point
  does).

### Field mapping implemented (catalog soul → `NativeDrawSpot`)

| Native field | Source |
| --- | --- |
| `id` | `1 + catalog index` (`native_soul_id`; inverse `catalog_soul_id`) |
| `weight` | `SoulDef::draw_weight` (`DrawWeight`, obj `+0xf4`) |
| `category` | `1` iff `SoulCategory::Unique` (obj `+0x3c`), else `0` |
| `group_key` | nonzero FNV-1a 64 surrogate of `DrawSeriesID` (equality only; `0` if empty) |
| `mode` / `appear_on` / `appearon_flag` | empty `AppearOn`: mode 0, flag 0; `AppearOn = Lose`: mode 1, flag 1, appear_on bytes from `FixedSpotCandidates` via caller enum table |
| `enabled` | `SoulDef::enabled` |
| `min_level` / `stage_list` / `min_phase` | `min_game_level` / `allowed_game_levels` / `required_level_win_count` (max with native `min_phase` alias) |
| `required_soul_ids` | `AppearCondition.required_soul_ids` resolved to native soul ids |
| `required_unlocked_special_drink_count` | `AppearCondition.required_unlocked_special_drink_count` |
| `required_tip_id` / `required_flag` | nonzero marker + bool alias iff `required_tip_id` is non-empty |
| `grant_key_items_num` / `final_gate` | `AcquireEffect.grant_key_items.size()` (+ final-level alias) |
| `acquired_count` | caller `acquired_soul_counts[soul_id]` (absent = 0) |

### Unproven / explicitly documented caveats

- `group_key` is an equality-preserving FNV-1a surrogate, not a recovered
  original `DrawSeriesID` numeric value. It is unobservable in shipped data:
  all 38 weighted souls are Unique (pool B) and pool B ignores `group_key`.
- `NativeDrawSpot::id` is a synthetic stable host id (`1 + catalog index`);
  original soul object pointers are not available on host.
- Guaranteed fixed-spot placement (Gold01/Silver01) uses the recovered
  `0x144e2f600` availability predicate ("guaranteed when available") and then
  places the soul at its `FixedSpotCandidates` spot; the final native
  `BuildSearchAssignments` state finalizer (`0x144e30f80`) and exactly where
  `ActivateInteractPoints` (`0x144e15480`) injects guaranteed rewards into the
  save were not traced end-to-end in this slice.
- `AppearOn = Win` is absent from all cooked soul assets; only the omitted
  (mode 0) and `Lose` (mode 1) cases are mapped. Explicit Win souls would
  currently fall into the mode-0 pass-2 path.

### Remaining blocker

- The `EBCS_SearchModeInteractPointID` numeric enum values live in the stripped
  shipping executable; the committed repo only contains the enum names
  (`analysis/gameplay/extracted/data/interact_points.json`,
  `data_assets.json`). Agent-39 claimed the byte→spot mapping and a
  `p16_agent39_*` level-data helper on `#p16` at 13:01Z, but no
  `agent-39/help-p16` branch was pushed by the time of this delivery. The
  bridge therefore takes `CatalogDrawContext::spot_by_enum`
  (`byte -> catalog spot_short`) from the caller and reports records with
  unmapped bytes in `unmapped_records`; it never invents spot names. Bytes
  `[8,7,3,9]` and `ToiletMirror=1`, `WallMirror=2` in the test file are
  explicitly labelled test fixtures, not claims about the shipped enum.

## Changes

All files are new except two additive CMake-only edits:

- `src/gameplay/search_native_placement.h` (new, 129 lines, sha256
  `3b9f07e69c7f4711d10513d7cea62ba2f36fff373a08755b2a40e4f804415f96`):
  `LevelDrawData` (CDO defaults 3 / 80 / {8,7,3,9}), `CatalogDrawContext`,
  `native_soul_id` / `catalog_soul_id`, `build_native_spots`,
  `build_native_draw_input`, `place_catalog_souls`, `PlacementResult`
  (`draw`, `native_spots`, `assignments`, `unmapped_records`).
- `src/gameplay/search_native_placement.cpp` (new, 221 lines, sha256
  `805b993755c625da3d8bfe32a469f9ceb3407fa557756cf49adf6f5120cbafc6`):
  catalog→native mapping, eligibility-gated guaranteed fixed-spot placement,
  call to `search::native_draw_search_assignments`, record resolution.
- `src/gameplay/CMakeLists.txt`: +9 lines defining
  `dg_search_native_placement` (links `dg_search_collection` + `dg_warnings`,
  dependency-free host/PS4).
- `tests/gameplay/test_p16_agent2_native_placement.cpp` (new, 468 lines,
  sha256 `9d3eb68e0ee51d6505b0217d3a363febcdace34be8d615978336d71b4d7a6f04`):
  6 tests covering mapping, Win draw (pinned seed `0x12345678`, level 2 phase 3:
  bytes `3,9,8` → Greed01, Wrath02, Wrath03; final LCG state `3786476363`;
  Gold01 fixed at WallMirror), Lose draw (Ice01–03 byte `1` at ToiletMirror,
  state unchanged), guaranteed availability (level 1 → Silver01; level 2 phase
  3 → Gold01; phase 2 → none; owned Gold → none), eligibility filtering
  (Envy02 prerequisite, MinGameLevel, disabled), limit/cap clamps, unmapped
  records.
- `tests/gameplay/CMakeLists.txt`: +8 lines defining
  `dg_search_p16_agent2_placement_tests` and ctest
  `gameplay.search_p16_agent2_placement`.
- `reports/helpers/p16-agent-2.md` (this report).

No existing `draw_souls`, `build_soul_assignments`, `search_runtime.{h,cpp}`,
`search_collection.{h,cpp}`, or legacy tests were modified, so all previously
pinned host-policy expectations remain untouched and green. The legacy host
placement functions are still available for callers that have not yet supplied
runtime-level draw context.

## Verification

Toolchain: CMake 3.31.6, Ninja, MinGW g++ 14.2.0 (`C:/mingw64/bin/g++.exe`),
Python 3.12.10/3.14.11 used by ctest drivers, Windows host.

Commands and observed outputs:

- `cmake -S repo -B build-a2 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=C:/mingw64/bin/g++.exe` → configure OK.
- `cmake --build build-a2 -j 8` → all targets built/linked, no errors.
- `.\build-a2\bin\dg_search_p16_agent2_placement_tests.exe` →
  `Summary: 6/6 tests passed, 0 failed checks`.
- `ctest --test-dir build-a2 -R "p16_agent2" --output-on-failure` →
  `2/2` passed (`gameplay.search_p16_agent2_placement`,
  `gameplay.p16_agent29_search_exe_conformance`).
- `ctest --test-dir build-a2 --output-on-failure` →
  `100% tests passed, 0 tests failed out of 153` (24.42 s).
- Targeted search conformance re-run:
  - `python tools/gameplay/p16_agent51_search_conformance.py --harness C:/dgps4-a2/build-a2/bin/dg_p16_agent51_search_conformance.exe --extra-vectors analysis/gameplay/p16_agent51_extra_vectors.json`
    → `passed: 200, total: 200` (`draw: 37/37`, `build: 10/10`), `RESULT: PASS`.
  - `python tools/gameplay/p16_agent29_search_conformance.py --harness C:/dgps4-a2/build-a2/bin/dg_p16_agent29_search_exe_conformance.exe`
    → `vectors=88 passed=88 anchors=40/40`, `[result] PASS (STRICT)`.
  - `ctest --test-dir build-a2 -R "gameplay.search_(p06_vectors|p16_agent46_vectors|p16_agent2_placement)|p16_agent(51|29)" -V`
    → p06 5/5, agent-46 `Summary: 8/8 tests passed`, agent-2
    `Summary: 6/6 tests passed`, agent-51 passed, agent-29 passed; 5/5 tests.
- Earlier baseline on untouched `8204932`: `ctest` 152/152 before adding the new
  test (153rd test is `gameplay.search_p16_agent2_placement`).
- Standalone `tests/gameplay` project configure/build (MinGW Ninja, temp build
  dir): configured OK, built `dg_search_native_placement` +
  `dg_search_p16_agent2_placement_tests` +
  `dg_search_p06_vectors_tests` + `dg_search_p16_agent46_vectors_tests`, and the
  standalone agent-2 executable printed `Summary: 6/6 tests passed, 0 failed checks`.

## Handoff / Next steps

- When agent-39 (or the owner) pushes the `EBCS_SearchModeInteractPointID`
  byte→`spot_short` table and the cooked level→draw-data lookup, build a
  `CatalogDrawContext::spot_by_enum` from that table and replace the fixture
  table in `tests/gameplay/test_p16_agent2_native_placement.cpp` with the real
  mapping (expected candidates `[8,7,3,9]` plus `WallMirror` and
  `ToiletMirror`); add a real-data test proving the default candidate bytes
  resolve to distinct catalog reward spots without `unmapped_records`.
- To finish the B02 runtime rebind, the integrator can call
  `place_catalog_souls(catalog, ctx)` from `SearchRuntime`/`build_soul_assignments`
  by filling `ctx` from runtime state: `level` = game level, `phase` =
  `CurrentLevelWinCount`, `acquired_soul_counts` = save/soul acquired counts,
  `unlocked_drinks` = unlocked drinks, `flag_satisfied` = HasTipOrMemo result,
  `param3_byte` = Win/Lose result byte, `seed_state` = `seed_pair[1]` LCG state,
  `level_data` = cooked/level draw data, `spot_by_enum` = exe enum table.
  Convert `PlacementResult::assignments` (`spot_short`, `soul_id`) to
  `dg::save::SoulAssignment`; keep the legacy host path only behind an explicit
  option until the owner updates the pinned host-policy expectations in
  `tests/gameplay/test_search_runtime.cpp`, `test_search_collection_rules.cpp`,
  and the p06 host probe/sampler.
- Remaining unverified items: end-to-end trace of guaranteed Gold/Silver
  injection through `ActivateInteractPoints` (`0x144e15480`) /
  `BuildSearchAssignments` finalize (`0x144e30f80`), and whether any runtime
  path sets `AppearOn = Win` on souls (none in cooked data).
