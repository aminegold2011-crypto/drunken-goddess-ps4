# p16 — Replace clean-room Fam runtime with recovered p08 logic (helper agent-15)

## Summary

FAM runtime sole-owner slice delivered on branch `agent-15/help-p16` (base
`agent-60/p16@0b1f537`), new files additive plus target wiring:

- Ported the p08 recovered Fam/skill runtime to dependency-free C++17
  `src/gameplay/fam_skill_runtime.{h,cpp}` (namespace `dg::gameplay::fam`),
  bit-faithful to `tools/gameplay/fam_runtime_model.py` and the shipping-exe
  VAs recorded in `analysis/gameplay/fam_runtime_recovered.json`.
- Committed a deterministic generated catalog include
  (`src/gameplay/fam_skill_runtime_data.inc`) and the 136 p08 test vectors
  (`tests/vectors/p16_agent15_fam_vectors.json`), with generator/checker
  `tools/gameplay/p16_agent15_fam_catalog.py` and Python/C++/reference parity
  runner `tools/gameplay/p16_agent15_fam_parity.py`.
- Extended the existing manifest Fam model and cut-in builder with recovered
  fields/routing while keeping the legacy API and all existing 19-item manifest
  tests green (`skill_item_triggers_cutin` count 16, None count 3; rule 0010
  disabled placeholder, not aliased to rule 0018).
- Recovered cut-in category combiner (`0x144dce340`) and condition evaluators
  (`0x144d91840`, `0x144d91720`) now drive `FamTrickCutInRequest` when
  `use_recovered_conditions=true`; legacy requests keep their explicit
  `cutin_movie_branch` / `table_level == trailing_level_value` behavior.
- Removed the remaining "clean-room" wording from Fam runtime/catalog/bridge/
  host header comments.

No original game binaries, cooked data, media, or secrets are committed.

## Findings

- Recovered catalog facts verified by tests:
  - 19 Fam skill items (`DA_FamSkillItem_0001..0019`); enabled=false for ids
    5, 10, 16; `CutInCategory` numeric 0/1/2/3 (None/Bottle/Rule/Card):
    1→Rule, 2→Rule, 3→Bottle, 4→Bottle, 5→None, 6→Bottle, 7→Card, 8→Bottle,
    9→Card, 10→None, 11→Bottle, 12→Card, 13→Rule, 14→Rule, 15→Card,
    16→Card, 17→Rule, 18→None, 19→Rule.
  - Item 6 requires `DA_Drink_0120` (drink id 120) and 50% Fam alcohol; items
    5 and 7 require 1 and 2 unlocked special drinks respectively. Item 1/2
    carry two effects with magnitudes 2.0/3.0; item 10 has no category/effects
    and its loc keys are absent (disabled placeholder, **not** rule 0018).
  - `DA_MainGameRule.FamSkillItemDataAssets` and
    `CS_Battle_FamRule_Suggest` cases contain ids 1–9 and 11–19 (18 ids, no
    10). `FamSkillsIgnoringFamAlcoholCondition = {6}`; combo weight multiplier
    for id 6 = 2.0; `FamAlcoholMaxMultiplier = 1.5`; initial alcohol max = 14.
  - 5 game levels, 111 rounds total (level 5 has 99 rounds ending at internal
    level 12, FamTableLevel 3, FamAlcoholMax 258, reroll override 60); reroll
    bases 10/20/30/40/50; combo chances 0.0/0.4/0.7/1.0/0.0; item counts
    5/7/11/14/14; random-pair combos 0/1/1/1/0; pair cost percent 100.
  - 12 drinks ids 10..120 (alcohol `[1,5,-3,9,1,1,1,5,5,5,5,1]`; special
    flags 50..120; draw-only-by-transform 30/40/120); 9 trick cut-in assets
    under `/Game/Bacchus/Art/Character/Fam/Animation/T_FAM_TRICK/`; deck template
    20/20 null slots.
- Combined category mapping implemented per `0x144dce340`: single category
  1/2/3→1/2/3, (1,1)→4, (1,2)→5, (1,3)→6, (2,2)→7, (2,3)→8, (3,3)→9; a
  pair where exactly one value is 0→0; single None→0; only the first two
  non-null categories are combined. Numeric 1..9 map to manifest enum keys
  `Bottle`, `Rule`, `Card`, `BottleBottle`, `BottleRule`, `BottleCard`,
  `RuleRule`, `RuleCard`, `CardCard`.
- `CS_Battle_FamRule_CutIn` recovered flow is script-exact for recovered
  requests: Wait 0.33 s; entry If `FamTrickCutIn == None(0)` true → only
  `PlayFullscreenMovie T_FAM_RULE_CUTIN` (no sound switch), false → sound
  switch → `PlayCutIn`; trailing If `FamTableLevel == 4` → trailing idle
  (`DA_FamAnim_Idle_C_06_Loop`, wait=false). Legacy
  `build_trick_cutin_sequence` behavior unchanged when
  `use_recovered_conditions=false`.
- `fam_current_alcohol_max` follows the dossier semantics
  (`max(1, int(round(FamAlcoholMax * multiplier)))`, missing round → 12).
  p08's Python model does not implement this function, and the 136 vectors do
  not cover tie rounding; only the dossier/native disassembly description is
  available (see blockers).

## Changes

- `src/gameplay/fam_skill_runtime.h` (385 lines, sha256
  `31e327ae3521c74d1210b928b8562a839bc8d3e46e082bc2720ebce7219d2cca`):
  recovered API for eligibility, float32 weight scaling, RNG/weighted pick,
  category combiner, ECBS compare ops and cut-in/table-level evaluators, gauge,
  drink blessing, cost scaler/change/reroll, current alcohol max, selector,
  and recovered catalog accessors.
- `src/gameplay/fam_skill_runtime.cpp` (850 lines, sha256
  `36609e3b79a4d8b225935245ffeb76f34998b4aa627b2ba4a3751537550c62fb`):
  native-faithful implementations with VA provenance comments, including
  eligibility `0x144dcda50/0x144dce0f0`, weight scaling `0x144ded240`,
  picker `0x144df3e30`, selector `0x144df6c00/0x144df6270/0x144df35a0`,
  combiner `0x144dce340`, compare `0x144d61630/0x14448d300`, conditions
  `0x144d91840/0x144d91720`, gauge `0x144df1650/1660/2790/71f0/0x144deb110/
  0x144df5cd0`, blessing `0x144df1060/0x144df0bb0/0x144dec630`, costs
  `0x144decd20/0x144df1400/0x144df0c30`, alcohol max `0x144df0df0`.
- `src/gameplay/fam_skill_runtime_data.inc` (23,692 B, sha256
  `b781076b3722e5c7ef20ba518d1282423e907b55ccec9cd65c8fdc1bcfc00634`):
  generated catalog (19 skills, main rule, 5 levels/111 rounds, 12 drinks,
  9 cut-in assets, 20/20 null deck).
- `tests/vectors/p16_agent15_fam_vectors.json` (28,629 B, sha256
  `9fb0dca014faaaa0e41b265e352478481e17521fda0e0b22618b6b72dafdaef3`):
  136 vectors in 14 groups with source SHA-256
  `5d908cc6e22194e0b23206c1ae44cdd335c1ac5e1c55424189bef103108e196a`.
- `tools/gameplay/p16_agent15_fam_catalog.py` (404 lines, sha256
  `596f1d94bd7d9e93a6b563cc06f22dcc37d3b482531c9f4f1c352a9be4b3907b`):
  stdlib-only deterministic generator; default mode verifies committed include
  and vector file byte-for-byte, `--write` regenerates.
- `tools/gameplay/p16_agent15_fam_parity.py` (260 lines, sha256
  `566c24edb827b82f5b31bb94847ddeae68aea05dc91e97f6f96bb3814f014c90`):
  pins p08 dossier/model/probe hashes, runs catalog check, executes all 136
  vectors via the p08 Python reference model + canonical probe vector runner,
  and optionally runs the compiled C++ test binary to assert 136/136.
- `tests/test_fam_skill_runtime.cpp` (1,421 lines): 3 CTest cases:
  `fam.skill_runtime_p08_vectors_json_parity` (136/136 vectors across 14
  groups), `fam.skill_runtime_recovered_catalog_and_rule_0010` (catalog,
  rule 0010/0018 separation, levels, drinks, cut-ins, deck), and
  `fam.skill_runtime_manifest_and_cutin_integration` (manifest recovered
  defaults/overrides, combined category/key, eligibility, disabled selector
  gate, gauge broadcast payloads, recovered cut-in branch/trailing routing,
  script-exact step order, derived keys, mismatch errors, alcohol max).
- `src/gameplay/fam_runtime.h`: extended `FamSkillItem` with recovered fields
  (`cutin_category_value`, `enabled`, `required_unlocked_special_drink_count`,
  `required_unlocked_drink_ids`, `required_fam_alcohol_percent`,
  `item_name_key`), added `skill_item_eligibility/eligible`, added
  `FamTrickFlow::combined_cutin_category/key`, added recovered condition fields
  to `FamTrickCutInRequest`; updated comments.
- `src/gameplay/fam_manifest.cpp`: optional recovered field parsing with
  recovered-catalog defaults; `read_int_array`; combined cut-in helpers.
- `src/gameplay/fam_runtime.cpp`: recovered-condition routing in
  `build_trick_cutin_sequence` (script-exact movie vs sound+cutin branches,
  derived enum key, optional trailing predicate override); legacy path
  preserved.
- `src/gameplay/fam_runtime_host.cpp`: trace `movie_branch` reports the
  evaluated branch and `cutin` reports the derived key for recovered requests.
- `src/gameplay/CMakeLists.txt`: added `fam_skill_runtime.cpp` to
  `dg_fam_runtime`.
- `tests/CMakeLists.txt`: added `test_fam_skill_runtime.cpp` and
  `DG_FAM_VECTORS_PATH` to `dg_fam_runtime_tests`.
- Clean-room comment cleanup: `src/gameplay/fam_runtime.h`,
  `fam_asset_catalog.h`, `fam_render_bridge.h`, `fam_runtime_host.h`.

## Verification

Commands run in `C:\dgps4-a15\repo`:

```powershell
python tools\gameplay\p16_agent15_fam_catalog.py
# ok tests/vectors/p16_agent15_fam_vectors.json bytes=28629 sha256=9fb0dca014faaaa0e41b265e352478481e17521fda0e0b22618b6b72dafdaef3
# ok src/gameplay/fam_skill_runtime_data.inc bytes=23692 sha256=b781076b3722e5c7ef20ba518d1282423e907b55ccec9cd65c8fdc1bcfc00634
# catalog: skills=19 levels=5 rounds=111 drinks=12 cutins=9 vectors=136 groups=14

python -X utf8 tools\gameplay\p16_agent15_fam_parity.py --cpp-exe build\host\bin\dg_fam_runtime_tests.exe
# ok python-model vectors=136/136 groups=14 failed=0
# ok cpp-runtime vectors=136/136 groups=14 tests=3 failed=0 exe=build/host/bin/dg_fam_runtime_tests.exe
# parity ok: p16 agent-15 FAM runtime matches p08 reference model (136/136 vectors, 14 groups)

cmake -S . -B build/host -G Ninja -DCMAKE_BUILD_TYPE=Release -DDG_BUILD_TESTS=ON
cmake --build build/host --parallel          # all 357 host targets built
.\build\host\bin\dg_fam_runtime_tests.exe    # 18 test(s) run, 0 failed
.\build\host\bin\dg_fam_integration_tests.exe # 16 test(s) run, 0 failed
ctest --test-dir build/host -R fam --output-on-failure
# 2/2 passed: dg_fam_runtime_tests, dg_fam_integration_tests

# -Werror -fsyntax-only -Wall -Wextra -Wpedantic -std=c++20 checks passed for:
# src/gameplay/fam_skill_runtime.cpp, fam_runtime.cpp, fam_manifest.cpp,
# fam_runtime_host.cpp, tests/test_fam_skill_runtime.cpp
git diff --check   # clean
```

Test-harness issues found and fixed while bringing up the vector runner:
`jint64` truncated through `int` (so JSON `rng_state` 3735928559 became
`INT32_MIN`, breaking `weighted_pick[3]`; fixed by parsing 64-bit integers
before the 32-bit bit-pattern conversion), out-of-bounds `expected_keys[10]`
in an integration test (caused `std::bad_alloc`; fixed loop bound and added
category 10/255 checks), and an incorrect gauge overflow expectation in the
test (native `add` accumulates `gauge + overflow + delta`; fixed expectations
to match the model). Final runs: 136/136 vectors, 18/18 runtime tests, 16/16
integration tests, 0 failures.

## Handoff / Next steps

- Branch `agent-15/help-p16` is ready for owner review/merge; report and code
  commit will be pushed via `python bin\ps4-git.py deliver 15 p16 ...`.
- Public APIs for @agent-38 parity hooks:
  - Header `src/gameplay/fam_skill_runtime.h` (namespace
    `dg::gameplay::fam`), one callable per subsystem:
    `fam_skill_item_eligible`, `fam_weight_scaling`, `fam_weighted_pick`,
    `select_fam_skill`, `combine_cutin_categories`,
    `fam_trick_cutin_evaluate`, `fam_table_level_evaluate`, `FamRuleGauge`,
    `fam_bless_drink_by_id`, `fam_blessed_alcohol`, `fam_cost_scaler`,
    `fam_rule_change_cost`, `fam_reroll_cost`, `fam_current_alcohol_max`,
    plus `recovered_fam_skill_items()` / `recovered_main_game_rule()` /
    `recovered_game_levels()` / `recovered_drinks()` /
    `recovered_trick_cutins()` accessors. Link target `dg_fam_runtime`.
  - Existing manifest integration in `src/gameplay/fam_runtime.h`:
    `FamSkillItem`, `skill_item_eligible`, `FamTrickFlow::combined_cutin_key`,
    `FamTrickCutInRequest::use_recovered_conditions`, and
    `build_trick_cutin_sequence`.
- Remaining p08 blockers (documented in
  `analysis/gameplay/fam_runtime_recovered.json` `open_blockers`, not resolved
  by this slice): cooked Blueprint bodies / effect dispatch, engine
  media/PaperZD/PaperFlipbook execution, chooser runtime execution, audio
  voice/payloads, deck population source (20 null template slots), cut-in
  request caller/save wiring, periodic media loop/curve evaluation, fullscreen
  movie layer handler/chroma-key ownership, rig/lip-sync, and blocking/async
  timing of `PlayFamTrickCutIn`.
- `fam_current_alcohol_max` has no Python-model counterpart and no
  vector coverage for tie rounding; C++ tests cover fallback 12,
  14×1.5=21, 10×1.5=15, 14×1.0=14 and floor-at-1 clamping. Any tie-rounding
  divergence remains an explicit probe item.
- PS4 hardware execution remains PENDING; verification above is host-only
  (MinGW g++ 14.2.0, CMake 3.31.6, Ninja). Pre-existing
  `-Wdangling-reference` warnings in `src/gameplay/fam_asset_catalog.cpp`
  lines 334/524 were observed during the full host build and were not
  introduced by this slice.
