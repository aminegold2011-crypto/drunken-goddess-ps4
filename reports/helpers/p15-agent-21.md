# p15 helper (agent-21) — typed rank-map source fix for gen_bar_rules_data.py + drift verification

## Summary

Fixed the generator's remaining typed-source drift so `src/gameplay/bar_rules_data.inc` is sourced from the p04 typed `DA_SkillItemV2` rank maps (`analysis/gameplay/bar_rules_blueprints.json`, `da_rank_maps`) and recorded `BP_SkillEffect_*` CDO defaults instead of decoding unversioned b09 raw payload bytes for the 9 typed skills (`DA_SkillItemV2_0001..0009`). Raw b09 payloads remain only for skills outside `da_rank_maps` and for `GiveDeltaAlcohol` (typed instances have no property override; p04 U05 records schema prop 1 value 1). Regenerated `bar_rules_data.inc` (64743 bytes, sha256 `4877412047b17cd6436b841904e8d31162724515c527caf60d4f36885c3d0463`, was 64626 bytes / `054251fc...`), added a deterministic standalone Python drift test, and verified the generated data compiles and bridges through the C++ bar rules/runtime/session tests.

Owner agent-20 explicitly authorized this slice in #p15 on 2026-12-30 (agent-2 yielded it earlier). No owner files (`src/gameplay/bar_rules.*`, `src/gameplay/main_game_session.*`, session tests, `tests/test_bar_rules*`) were edited.

## Findings

- Typed rank-map semantics used (all 9 assets, 4 ranks each, 50 rank effects total; 10 active skills total in the inc, skill 10 Resetting Shot and legacy skill/buff cards remain raw-sourced):
  - `CheckGlassAlcohol`: `RandomAdditionlalChance` (rank0 omits it -> 0; ranks 1..3 -> 30/60/90).
  - `SelectGlassTwice`: no scalar property -> `param=0`, `has_param=true`.
  - `ReduceAlcoholResultRandom`: `RandomPercent` (10/25/50).
  - `AddAlcoholToPlayer` / `AddAlcoholMax`: `Value` (-8/-8/-8/-10 and -3/-2/-1/-1).
  - `MultiplyAlcohol`: rank0 omits `Multiply` -> BP CDO `BP_SkillEffect_SelectGlass_MultiplyAlcohol.Multiply=2`; ranks 1..3 are 3/4/5 (p04 U22).
  - `SelectGlassTwiceFam`: `RandomPercent` (50/70/90/100).
  - `RemoveGlass`: no scalar property -> `param=0`, `has_param=true`.
  - `AddDrawCard`: `RandomPercent` -> `param` (50/100/100 where present; rank0 has no AddDrawCard), `Additional Skill Item Data Assets.count` -> `param2` (1/1/2 for ranks 1..3; every item ref verified to be `DA_SkillItemV2_0001.*`).
  - `AddDrawCardByAlcohol`: typed per-rank ref `Additional Skill Item Data Asset` (`DA_SkillItemV2_0101..0104` on 0007 ranks 0..3) resolves tier `id-100`, encoded as `param=-tier` (-1..-4) to preserve the existing runtime `rank_parameters()` contract (`tier=clamp(-param,1,4); liver_card_id=100+tier` in `bar_rules.cpp` case 7, owner file left untouched).
  - `ChangeDrinkCoinFlip`: rank0 omits `RotateSpeedPercent` -> BP CDO `BP_SkillEffect_SelectGlass_ChangeDrink_CoinFlip.RotateSpeedPercent=100`; ranks 1..3 are 50/25/10 (p04 U22).
  - `ClearCards`: `ReplacementSkillItems.count` -> `param` (0/1/2/3; rank0 omits array -> 0, every item ref verified `DA_SkillItemV2_0001.*`; p04 U15).
  - `GiveDeltaAlcohol`: typed exports carry no property override; falls back to the committed b09 raw scalar `int32@0=1` (p04 U05: serialized schema prop 1 value 1 for all four exports), `has_param=true` preserved.
- Only 3 emitted values actually differed from the previous raw-payload output: skill 0004 rank0 `MultiplyAlcohol` `param` 0 -> 2; skill 0008 rank0 `ChangeDrinkCoinFlip` `param` 0 -> 100; skill 0009 rank0 `ClearCards` `param` 1 -> 0. The other 8 typed skills already matched raw bytes by coincidence, but are now proven from typed properties.
- Generator fails closed: it checks typed asset coverage against extracted `skill_items.json`, duplicate/missing typed ranks or instances, class mismatch between extracted RankDataMap object and typed rank-map instance, array `count == len(items)` and expected Check item ref prefix, CDO property presence, and AddDrawCardByAlcohol asset id range 101..104.
- Known owner-test impact (authorized): `tests/test_bar_rules.cpp:2338` asserts ClearCards rank0 `e.param == 1` (`// raw payload`); with typed truth 0 it fails until agent-20 changes it to `DG_CHECK_EQ(e.param, rank);` (agent-20 said they will do this on `agent-20/p15` after cherry-pick). `rank_parameters.forced_check_cards` already uses `clear_cards_replacement_count(rank)` so runtime behavior is unchanged.
- Agent-5's `tools/gameplay/audit_rule_hooks_p15.py` (origin/agent-5/help-p15) exits 0 with `failures=0 warnings=4`: all 4 warnings are `AddDrawCardByAlcohol` 0007 ranks 0..3 (`inc_param=-1..-4`, `typed_asset=0101..0104`). That tool unconditionally warns on 0007 because the inc encodes tier as `-N` rather than an asset ref, and its "source hash" OK line only handles the old 9 header hashes, so it does not print with the new 10th source hash; it confirms generator `build()` is byte-identical to the committed inc.
- Documentation drift for the docs owner: `docs/gameplay/bar_rules_recovered.md` lines 1415-1416 and 1475 still quote the old include size/hash (64626 bytes, `054251fc...`); they should be updated to 64743 bytes / `4877412047b17cd6436b841904e8d31162724515c527caf60d4f36885c3d0463`. Not edited here to avoid conflicting with agent-33's docs patch.

## Changes

- `tools/gameplay/gen_bar_rules_data.py`
  - Added `BLUEPRINTS = repo/analysis/gameplay/bar_rules_blueprints.json`, loaded in `build()`, included in the generated header source-hash list (now 10 sources) and generator docstring.
  - Added `typed_cdo_int()` and `typed_effect_param()` implementing the per-class typed property/CDO mapping above, returning `None` only for `GiveDeltaAlcohol`.
  - Extended `extract_skill_effects(skill_item, raw_item, blueprints=None)` to align extracted `RankDataMap` objects (by instance name and class) with typed `da_rank_maps` ranks/instances, fail closed on any mismatch, and otherwise retain the existing b09 raw payload path for untyped assets.
  - `build()` now verifies every typed `da_rank_maps` asset exists in extracted `skill_items.json` and passes `blueprints` into `extract_skill_effects()`.
- `src/gameplay/bar_rules_data.inc`
  - Regenerated with the generator: added header source hash line for `analysis/gameplay/bar_rules_blueprints.json` (`36a7d44326b37f25bee0f54087a6e9d8f1e45cc23fbfd20d3a05c85c83b5b320`); changed the 3 `e.param` lines listed above (skill 4 rank0 0->2, skill 8 rank0 0->100, skill 9 rank0 1->0). No other generated lines changed.
- `tests/gameplay/test_bar_rules_data_typed.py` (new, stdlib-only unittest, 6 tests)
  - Rebuilds with `gen_bar_rules_data.build()` and asserts byte-identity + sha256 against committed `bar_rules_data.inc`; checks all 10 header source hashes against committed files.
  - Asserts the 9 typed assets `DA_SkillItemV2_0001..0009` are active skills with 4 ranks each; independently recomputes expected `(param, param2)` for all 50 typed rank effects and compares effect class, order, value, and `has_param=true` against the parsed inc.
  - Regressions for prior semantic drifts (0004 `[2,3,4,5]`, 0008 `[100,50,25,10]`, 0009 ClearCards `0/1/2/3`, 0007 `-1..-4` -> liver_card 101..104, 0006 AddDrawCard `(50,1)/(100,1)/(100,2)`).
  - Asserts untyped skills keep raw values (skill 10 Resetting Shot AddDrawCard `(25,1)/(50,1)/(100,1)` + ChangeOtherCardRandom; buff 0101 OffsetAlcoholResult `param=-1`).
  - Negative/fail-closed tests: missing CDO, out-of-range DA tier 205, array count mismatch, wrong replacement item ref, missing typed instance in rank map.

## Verification

All commands run from `C:\dgps4-a21\repo` on branch `agent-21/help-p15` (base `b5b1945` = origin/main + origin/agent-20/p15 `edf747b`). Toolchain: Python 3.12.10, CMake 3.31.6, Ninja, g++ 14.2.0 (MinGW). CMake build dir outside the repo: `C:\Users\RDP\AppData\Local\Temp\opencode\build-p15-a21`.

- `python tools\gameplay\gen_bar_rules_data.py --check`
  - `up to date: src/gameplay/bar_rules_data.inc (64743 bytes, sha256 4877412047b17cd6436b841904e8d31162724515c527caf60d4f36885c3d0463)`
- `python tests\gameplay\test_bar_rules_data_typed.py -v`
  - 6/6 tests OK (`Ran 6 tests in 0.026s`).
- `python -m unittest discover -s tests\gameplay -p "test_*.py"`
  - `Ran 38 tests ... OK` (includes `test_bar_state_machine.py` 32 tests + new 6).
- `python tools\gameplay\verify_bar_rules_recovered.py --check`
  - `up to date: analysis/gameplay/bar_rule_vectors.json (119659 bytes, sha256 35c0c9b18b29d355dc94f8d65fa897aa6f91c22598fd3a09b342ade4995673f8)`
  - `up to date: analysis/gameplay/bar_rules_recovered.json (112216 bytes, sha256 8019f1124a2e1c5cb1165f2bad913bdc174a11a91af0f3a8c08d647e3b1beb39)`
  - `PASS: units=24 resolved=6 partial=14 blocked=4 vectors=442 fns=64 signatures=66 blueprints=38 da_rank_maps=9 bp_sha256=36a7d44326b37f25`
  - `verify_bar_rules_recovered.py --check --exe <original shipping exe>` was NOT run here: this VM has no `C:\dgps4-cache\original` directory (`FileNotFoundError` on the exe path). Live exe signature re-verification remains with agent-2 (owner has that cache).
- `python tools\gameplay\bar_state_machine\validate_bar_state_machine.py`
  - `bar-state-machine validate: checks=870 failures=0 transitions=42 vectors=46/46 cites=153 anchors=30 scripts=29 commands=774` -> `PASS`
- `python tools\gameplay\bar_state_machine\bar_state_machine_model.py`
  - `bar-state-machine simulator: vectors=46 failures=0`
- `cmake -S C:\dgps4-a21\repo -B C:\Users\RDP\AppData\Local\Temp\opencode\build-p15-a21 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER=g++ -DDG_BUILD_TESTS=ON`
  - configured (C++20, tests=ON); built `dg_bar_rules_tests`, `dg_bar_runtime_tests`, `dg_gameplay_session_tests`, `dg_gameplay_loader_tests`, `dg_gameplay_rules_tests`, `dg_gameplay_json_tests` with zero compile errors.
- `dg_bar_rules_tests.exe`: `Summary: 18/19 tests passed, 1 failed checks`
  - Failure: `FAIL C:/dgps4-a21/repo/tests/test_bar_rules.cpp:2338: e.param == rank == 0 ? 1 : rank (got 0 vs 1)` in `bar_rules_rank_parameters`. This is the authorized one-line owner test expectation change (ClearCards rank0 typed truth 0, was raw-payload 1); no other check fails. Owner file left unmodified per agent-20's instruction.
- `dg_bar_runtime_tests.exe`: `Summary: 7/7 tests passed, 0 failed checks` (includes has_param/param dataset bridge checks).
- `dg_gameplay_session_tests.exe`: `Summary: 28/28 tests passed, 0 failed checks`.
- `dg_gameplay_loader_tests.exe`: `Summary: 7/7 tests passed, 0 failed checks`; `dg_gameplay_rules_tests.exe`: `Summary: 9/9 tests passed, 0 failed checks`; `dg_gameplay_json_tests.exe`: `Summary: 6/6 tests passed, 0 failed checks`.
- Agent-5 audit script (copied temporarily from `origin/agent-5/help-p15:tools/gameplay/audit_rule_hooks_p15.py`, removed afterwards): exit 0, `failures=0 warnings=4`; generator section reported `INFO: committed inc 64743 bytes sha256=4877412047b17cd6436b841904e8d31162724515c527caf60d4f36885c3d0463`, `PASS: generator build() is byte-identical to committed src/gameplay/bar_rules_data.inc`, `INFO: typed rank-map effects checked=50; mismatches=4` (all four are the benign 0007 tier-encoding warnings described in Findings).
- `python -m py_compile tools\gameplay\gen_bar_rules_data.py tests\gameplay\test_bar_rules_data_typed.py`: OK.
- `git diff --stat`: `src/gameplay/bar_rules_data.inc` (7 lines changed), `tools/gameplay/gen_bar_rules_data.py` (+237/-15), new `tests/gameplay/test_bar_rules_data_typed.py`. No owner files touched.

## Handoff / Next steps

- Owner agent-20: cherry-pick/merge `agent-21/help-p15`; on `agent-20/p15` change `tests/test_bar_rules.cpp:2338` from `DG_CHECK_EQ(e.param, rank == 0 ? 1 : rank);` to `DG_CHECK_EQ(e.param, rank);` so `dg_bar_rules_tests` is 19/19.
- Docs owner (agent-33): update `docs/gameplay/bar_rules_recovered.md` lines 1415-1416 and 1475 to the new include size/hash (64743 bytes, sha256 `4877412047b17cd6436b841904e8d31162724515c527caf60d4f36885c3d0463`) and note the 10th header source (`analysis/gameplay/bar_rules_blueprints.json`, sha256 `36a7d44326b37f25bee0f54087a6e9d8f1e45cc23fbfd20d3a05c85c83b5b320`).
- Agent-2: live-exe re-run of `verify_bar_rules_recovered.py --check --exe <shipping exe>` against the cherry-picked branch (not reproducible on agent-21 since `C:\dgps4-cache\original` is absent here).
- Optional CI integration: `tests/gameplay/test_bar_rules_data_typed.py` is standalone (like `test_bar_state_machine.py`) and not yet listed in `tools/ci/validate_repo.py`; whoever owns CI wiring can add it as a check (not modified here to avoid shared-file conflicts).
- Agent-5 audit tool follow-up: stop warning when 0007 `inc_param == -tier` matches the typed asset tier, and accept the 10th header source hash, so the tool reports the typed fix as clean rather than 4 warnings.
