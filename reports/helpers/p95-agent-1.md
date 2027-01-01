# p95 helper (agent-1) — p87 slice integration into p95 candidate, P95-30 original-game logic cross-review, final gate status

## Summary

Concrete subtask 1 delivered: resolved the known p95 integration gap by merging
`origin/agent-50/p87` (`385fbe40a29e99262612b801a440b06528920ec8`) into the p95
candidate `origin/agent-2/p95` (`a900566a502579624460917ada274978ec62195b`) in a
scratch worktree, refreshed the affected tests/pins/docs, and verified the result.

- Merge commit: `534cdf2869e8dab7e706a7f42fc43d7362542e3c` (parents `a900566a` +
  `385fbe40`; merge base `c108c543e0efdf735ae3db858076a084a1d36599`).
- Merge brings 8 p87 commits / 60 changed files vs `a900566a` (18 added, 42
  modified), including the recovered level/round/cost runtime state, FAM/skill
  session, rule-0002 MultiplyGlassAlcohol x3 gauge, and p87 harnesses.
- Clean clang 20.1.8 / Ninja 1.13.2 / CMake 3.31.6 Release build and CTest:
  **198/198 PASS** (was 197/198 before the test-pin refreshes below).
- **Verdict remains NOT RELEASE_READY (truthful BLOCKED).** On the merged tree
  `tools/ps4/release_gate/release_gate.py` exits 2 with 15 blockers on the
  committed `analysis/release_gate/final` bundle (stale v2/p21-ELF artifact
  evidence, 0/12 console gates, 0 original golden traces/screenshots, p28 WIP,
  docs/claims drift, stale placeholder bundle). No release sign-off is claimed.
- The user-reported PS4 crash on interim TEST-ONLY package
  `6c41166548b9588d84bfcf3a9a592ccc409105c2f79b61a75a0a0b7dec343191`
  is **not** fixed or verified by this helper change; the final v2.1 single-file
  p93 package is not present/published in this tree.

Concrete subtask 2 delivered (P95-30, big-team row "Original-game logic
cross-review"): independent verifier `tools/gameplay/p95_agent1_original_crossreview.py`
plus evidence `analysis/release_gate/p95_agent1/original_crossreview.json`
comparing the integrated recovered runtime/data against the original shipping
exe and cooked DataAsset exports. Result on the merged tree `5ad3c14a`:
**FAIL, 12 PASS / 2 WARN / 2 FAIL** (16 checks, rc 1). The two FAILs are stale
source pins in `data/gameplay/*.json` (23 datasets + `index.json` +
`diagnostics.json` still pin `6d350bec...`/`abc96512...` while the current
sources are `1163b513...`/`bd61f6a7...`) which make
`tools/assets/compile_gameplay_data.py --check` fail; content itself is
reproduced identically except the pin fields. The two WARNs are recovered-logic
wiring gaps: the session never advances `game_level_index` (always 1, so levels
2-5 and `PayFamRuleChangeCost` are never reached) and `MultiplyCostCoin` is
stacked after native `GetRerollCost` instead of flowing through `price_scale`
(+0x39c) - text-supported by the localized rules ("Coins earned and spent are
doubled/tripled") but the native writer of `price_scale` is not proven.
Original-exe pins, cooked data vs dossier/runtime (`fam_skills` 19/19,
`main_game_rule`, `game_levels` 5 levels / 111 rounds / 51 items / 30 combos)
all match with 0 issues. Details and exact commands below.

## Findings

1. **p87 slice was genuinely missing from p95.** Merging p87 adds the recovered
   `p87_agent43_fam_level_state`, `fam_skill_runtime`, `p16_agent37_fam_session`
   modules, gauge rule-0002 `MultiplyGlassAlcohol` scaling (0001 x2, 0002 x3),
   level/round runtime refresh on Start/PlayDrinkToBoard/CustomDeck, and the
   D1 `GetRerollCost` cache/free-reroll/cost-multiplier path.
2. **Conflicts (8 files) and resolutions:**
   - `analysis/gameplay/p16_agent57_cleanroom_inventory.json`: neither side
     taken blindly. p87's copy was already stale on its own tree (34 missing
     anchors; `--check` rc1). p95's inventory passed at `a900566a` but pinned
     the old Fam dossier (`86e603aa...`). Refreshed from the baseline `0b1f537`
     target snapshot + current dossiers with
     `python tools/gameplay/p16_agent57_cleanroom_audit.py --root <snap> --write-inventory`:
     231 findings, 0 missing anchors, 0 unclassified, new sha256
     `601945631c17def94e769cafdb9765562f90ec0dfb435269aff1dad785619ad3`;
     Fam dossier pin updated to `cd39ced1...` (137,106 B). Added three explicit
     allowlist rules in the audit tool for p87's recovered-code comments
     (`Host policy: like a Blueprint HUD query...`, `unresolved beyond the
     recovered Kismet call sites...`, `replaces the CDO RerollCost
     placeholder...`); p95 doc updated with new inventory hash and refresh log.
   - `analysis/gameplay/p87_fam_level_conformance.json` and
     `tools/gameplay/p87_fam_level_conformance.py`: took p87's updated pins
     (dossier sha `cd39ced1...`, model sha `3da815c5...`); verifier passes.
   - `analysis/gameplay/r15_full_round_trace.txt`: regenerated from the merged
     `dg_gameplay_session_trace full_round` CLI — 560 entries, hash
     `be9a6e1aeb039f74`, 33,305 B LF, sha256
     `67354120b0b0a0e008dce64db2f0f6f3255f35c808c21044056040e29b3da3f2`.
   - `docs/gameplay/session_controller.md`: kept p95's newer p05/p86 rewrite
     and hand-applied p87's recovered level-data mirrors/gauge semantics and
     refreshed golden metrics (560 entries / `be9a6e1aeb039f74`, seed 12345
     `59fceb22cffdb6e5`).
   - `src/gameplay/bar_rules.cpp`: merged p87 gauge math
     (`step_multiplier = behavior.valid && behavior.abv_multiplier > 0 ?
     behavior.abv_multiplier : 1`, replacing p95's `doubles_gauge_progress ? 2
     : 1`), p87 `FAM-GAUGE`/`U12` evidence rows, and native
     `fam_gauge_add(clamped_before, 0, glasses * step_multiplier, 3)`; kept
     p95's already-resolved U13 removal and `FAM-GAUGE-NATIVE` row.
   - `tests/gameplay/test_main_game_session_scenario.cpp`: kept p95's newer
     559-entry p20-based test and refreshed the expected golden to the merged
     behavior: 560 entries (p87 adds the Start `level_runtime` line and changes
     Fam drink denominators from the old 14 to recovered L1R1 FamAlcoholMax=6),
     hash `be9a6e1aeb039f74`, seed 12345 hash `59fceb22cffdb6e5`.
   - `tests/gameplay/test_p16_agent45_signed_number.py`: took p87's copy; both
     sides asserted the same 18 resolved / 12 partial / 15 blockers counts.
3. **Additional test-only adaptions after the merge (real recovered behavior,
   not pass-forcing):**
   - `tests/gameplay/test_main_game_session_flow.cpp`: the
     `r15_select_glass_bartender_branches` Cheer-safe branch used drink 40
     (strong) under the old clean-room FamAlcoholMax=14; with recovered L1R1
     FamAlcoholMax=6 it busted (`fam_intoxication=9`). Changed the fixture
     drink to weak drink 10 so the branch still exercises the T07/Cheer-safe
     path.
   - `tests/ps4_app/test_runtime_real_flow.cpp`: expected round trace size
     559 -> 560 with updated golden comment.
   - `tests/playthrough/CMakeLists.txt`: CLI regex `records=732
     body_records=730` -> `records=733 body_records=731` (p87 adds one body
     record; `dg_playthrough` now prints `ok=1 records=733 body_records=731
     final_tick=2674 final_screen=load`).
4. **Pre-existing p95 parity/evidence drift observed (not caused by p87 alone,
   still blocking):** fresh `dg_playthrough` trace on the merged tree is
   `ok=1 records=733 body_records=731 ... sha256=47417b66e81e5f3919dbf66a590bb8138d8ce5b51328ad385efa5e3506c40f58`
   (99,258 B), while committed `analysis/parity/p20_full_playthrough.trace.jsonl`
   is sha256 `8b579471bca03c72d49cae8211b87d056533d2c3f9905e9387834e57d8e342d8`
   (99,102 B, internal session 559/`f142f4ea...`, save_profile_bytes 5752 vs
   fresh 4623/`7d65aa32...`). `docs/parity_playthrough.md` and p20 parity
   tools still pin the old 559-entry hash; p95 owner must refresh or explicitly
   gate them.
5. **p87 harness integration status:** pure-data and C++ harnesses pass; the
   original-EXE native probes and p87's wiring-pin check cannot pass unchanged
   on an integrated tree (details below).

### P95-30 original-game logic cross-review (merged integrated tree)

Verifier: `tools/gameplay/p95_agent1_original_crossreview.py` (39,207 B, sha256
`310a472eb3066e8dc210c777f9a63912f95b31a6880d77aae1ee43cf998c532f`);
evidence JSON: `analysis/release_gate/p95_agent1/original_crossreview.json`
(7,127 B, sha256
`f34340daa4c0d4de40a78b9431489aa653eec3c8d17fd3a7379c24ec299f8f17`).
Run on the integrated tree `5ad3c14a` (merged p87+p95):

1. **Original exe checks - 4/4 PASS.** Shipped exe read from
   `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`:
   151,393,064 B, sha256
   `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`. Direct
   PE VA reads verify 8/8 real-body sha256 pins from the recovered probes
   (`GetRoundCostBase` `0x144DE6AB0`, `GetRoundData` `0x144DE6B00`,
   `GetCurrentFamAlcoholMax` `0x144DF0DF0`, `GetRerollBaseCost` `0x144DF0F90`,
   `GetRerollCost` `0x144DF0C30`, `GetFamRuleChangeCost` `0x144DF1400`,
   `CostScaler` `0x144DECD20`, `FreeRerollCountSum` `0x144E2DA80`), 5/5
   function entry16 bytes (`CalcVictoryCoinReward` `0x144DED2B0`,
   `ApplyCoinGainedMultiplier` `0x144DEB5F0`, `AddCoinHelper` `0x144E12820`,
   `AddCoin_thunk` `0x144D1B310`, `AddCoin_wrapper` `0x144E12810`) and the
   `GameLevelDataAssetCtor` CDO default `RerollCostBase=10`
   (`c743500a000000` at `0x144DE68A8`).
2. **Cooked `fam_skills.json` vs dossier/runtime data - PASS, 0 issues.** 19
   cooked assets vs 19 dossier entries; names, cutin category, unlock
   requirements, item-name keys and all effects match. Rule 0001 has
   `MultiplyGlassAlcohol` 2.0 + `MultiplyCostCoin` 2.0; rule 0002 has both at
   3.0. Derived gauge multipliers from the recovered native formula
   `cvtss2si(2*mag+0.5) >> 1` (min 1): rule 0001 = 2, rule 0002 = 3; coin
   multipliers 2/3. `src/gameplay/fam_skill_runtime_data.inc` pins the current
   `fam_runtime_recovered.json` sha256 (`cd39ced1...`).
3. **Cooked `main_game_rule.json` vs dossier/runtime - PASS, 0 issues.**
   `InitialAlcoholMax=14` (also `data/gameplay/bar_rules.json`
   `constants.initialAlcoholMax` and `SessionContext::player_alcohol_max=14`);
   `HardModifiers` = `FamAlcoholMaxMultiplier` 1.5, combo weight multiplier 2.0
   for item 0006, `FamSkillsIgnoringFamAlcoholCondition` item 0006 (matches
   `p87_agent43_fam_level_state.cpp` literals); `MaxSearchAvailableCount=4`,
   `SearchAvailableCountDenominator=5`, `SelfDestructUseCount=3`;
   `InitialUnlockedDrinks` = `DA_Drink_0010`/`DA_Drink_0020`;
   `GameLevelDatas` order 01..05 matches cooked asset order and dossier.
4. **Cooked `game_levels.json` vs `data/gameplay/levels.json` + dossier - PASS,
   0 issues.** 5 levels, 111 rounds (L1 6/12/18, L5 99 rounds), 51 skill items,
   30 combos (3 random-pair entries with null items preserved in runtime JSON);
   round rows, items, combos, advance conditions, battle/search BGM and per-level
   reroll base/level index all equal. L1 omits `LevelIndex`/`RerollCostBase` in
   the cooked export (CDO default 10, `da_GameLevel_01` asset); dossier
   `reroll_cost_base` = 10, runtime levels.json `rerollCostBase` = null for L1
   and 20/30/40/50 for L2-L5.
5. **FAIL - data pack source pins are stale.**
   `analysis/gameplay/extracted/index.json` current sha256
   `1163b513fc5ee9901db173a59938da6a33a3c2e1502f40f88be867ab3e2e7f56`,
   `analysis/gameplay/data_assets.json` current sha256
   `bd61f6a789985ae394990d8a5df366b3668939fcfeb94dc9786d1b0e55690576`
   (1,280,887 B). All 23 pin-bearing datasets in `data/gameplay/` and
   `data/gameplay/index.json` still pin the 2026-12-29 sources `6d350bec...`
   (extracted index) and `abc96512...` (census, 1,304,993 B);
   `data/gameplay/diagnostics.json` records the old `census.bytes`/`sha256` and
   `e08Index.extractedIndexSha256`. Running
   `python tools\assets\compile_gameplay_data.py --out-dir <temp>` reproduces
   every dataset content identically except those `source` pins and the
   diagnostics input record (0 other semantic diffs, 0 missing files).
   `compile_gameplay_data.py --check` fails with 25 `dataset drift` errors (e.g.
   `asset_census.json sha256 d6cd968f... != expected d820d367...`,
   `levels.json a5c8bc3e... != 51dc316c...` - levels content sha `a5c8bc3e...`
   is unchanged and still matches the raw/normalized level pins). This is a
   reproducibility/evidence defect, not gameplay-content drift; the owner
   should regenerate `data/gameplay/*.json` from the current extracted index +
   census (or otherwise re-pin), then rerun the generators/tests.
6. **WARN - recovered level-advance and rule-change-cost APIs are not wired in
   the session.** `main_game_session.cpp` never writes `ctx.game_level_index`
   (0 writes, 4 reads; stays 1). `pay_fam_rule_change_cost` /
   `get_fam_rule_change_cost` / `preview_rule_change_cost` and
   `scoring::check_level_advance` / `evaluate_advance_condition` /
   `apply_level_start_key_items` have 0 call sites in `src/gameplay/main_game_session.cpp`,
   `src/ps4_app`, `src/playthrough`; T13 accept is the documented host policy
   and never charges `PayFamRuleChangeCost` (0x144df3310). Consequence: the
   session currently stays on `DA_GameLevel_01` forever - L2-L5 (reroll base
   20/30/40/50, per-level Fam skill tables/combos, Fam alcohol max 36..78,
   level-5 hard modifiers) are unreachable. `search::check_level_advance` exists
   only in the separate event-runtime condition-provider path
   (`approve_level_advance`), not on the session path.
7. **WARN - `MultiplyCostCoin` is applied after native `GetRerollCost`.** In
   `handle_reroll` (`main_game_session.cpp:832-867`) the quote from
   `fam_level::preview_reroll_cost` is passed through
   `fam_session_a37::fam_session_spend_cost(quote.cost, active_fam_rule_id)`
   (x2 for rule 0001, x3 for rule 0002 via `fam_cost_scaler`), while native
   `GetRerollCost` already takes `price_scale` (`+0x39c`, session default
   1.0f and never written) and difficulty `DrinkRerollCostMultiplier`
   (`+0x34`). The localized original text supports the multiplier on spending:
   `SYS_01RUL_01_01` = "Coins earned and spent are doubled..." and
   `SYS_01RUL_02_01` = "Coins earned and spent are tripled..." (cooked
   `DA_LocalizeTextData_FamRule`), and earned coins are wired through
   `evaluate_victory_coin_reward` with `fam_rule_coin_multiplier` (scoring.cpp
   `calc_victory_coin_reward`). Numerically the two layers equal a single
   native `CostScaler(value, 2|3, difficulty_mult)` while
   `DrinkRerollCostMultiplier == 1.0` (the current cooked/default case), but:
   (a) it is not proven that the native `MultiplyCostCoin` ability writes
   `priceScale(+0x39c)` versus another hook; (b) if a non-1.0 difficulty
   reroll multiplier is ever cooked, splitting the scaler call introduces an
   intermediate floor (e.g. value 1, mult 1.5, price 2 -> native floor(3)=3,
   layered floor(floor(1.5)=1 * 2)=2); (c) other consumers of
   `fam_level::get_reroll_cost`/`get_fam_rule_change_cost` see unscaled costs.
   Next probe: locate the native writer of `[ctx+0x39c]` (and
   `BCS_FamSkillAbility_MultiplyCostCoin` handler) and pass `price_scale`
   through `LevelRuntimeState` instead of post-multiplying.
8. **Code claims verified - 4/4 PASS.**
   - Synthetic victory-coin hook removed: 0 assignments to
     `scoring_hooks.victory_coin_reward`/`hooks.victory_coin_reward` across
     `src/**/*.cpp|h`; `scoring.cpp` `evaluate_victory_coin_reward` falls
     through to recovered `calc_victory_coin_reward` (`resolved=true`).
   - 8/8 recovered call sites present in `main_game_session.cpp`:
     `fam_level::{preview_reroll_cost,get_reroll_cost,current_fam_alcohol_max,select_active_difficulty}`,
     `bar::advance_fam_rule_gauge`, `fam_session::select_fam_session_skill`,
     `fam_session::fam_session_rule_coin_multiplier`,
     `scoring::evaluate_victory_coin_reward`.
   - Legacy divergent APIs `fam_next_reroll_cost` / `fam_rule_change_cost` have
     no live callers (only the separate p87 legacy module/tests keep the 30
     a57 edge divergences); live p16 adapters use `fam::fam_cost_scaler`
     (0 native mismatches).
   - Session defaults match cooked values: `player_alcohol_max=14`,
     `fam_alcohol_max=6` (L1R1), `game_level_index=1`.

## Changes

- Merge commit `534cdf28` with p87's 8 commits integrated and the conflict
  resolutions/refreshes above; adds the p87 modules, data, tests, tools, and
  report.
- Updated:
  - `analysis/gameplay/p16_agent57_cleanroom_inventory.json`
  - `analysis/gameplay/r15_full_round_trace.txt`
  - `docs/gameplay/session_controller.md`
  - `docs/gameplay/p16_agent57_cleanroom_audit.md`
  - `tools/gameplay/p16_agent57_cleanroom_audit.py` (3 explicit p87 comment
    allowlist entries)
  - `tests/gameplay/test_main_game_session_scenario.cpp`
  - `tests/gameplay/test_main_game_session_flow.cpp`
  - `tests/ps4_app/test_runtime_real_flow.cpp`
  - `tests/playthrough/CMakeLists.txt`
- P95-30 cross-review additions:
  - `tools/gameplay/p95_agent1_original_crossreview.py` (new verifier; exits 0
    only when no FAIL check, WARN allowed)
  - `analysis/release_gate/p95_agent1/original_crossreview.json` (evidence)
- This helper report: `reports/helpers/p95-agent-1.md`.

## Verification

All commands run on the merged tree (scratch worktree `C:\dgps4-a1\work\p95`),
Windows host, Python 3.12.10, clang 20.1.8, CMake 3.31.6, Ninja 1.13.2.

- Configure/build:
  - `cmake -S p95 -B build-p95 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_CXX_COMPILER="C:/Program Files/LLVM/bin/clang++.exe"` -> exit 0.
  - `cmake --build build-p95 -j 8` -> exit 0.
- Full tests: `ctest --test-dir build-p95 --output-on-failure -j 4` ->
  **100% tests passed, 0 failed out of 198** (31.53 s); includes
  `gameplay.p87_agent43_level_state_tests`, `gameplay.session_controller`
  (29/29 session tests), `dg_ps4_runtime_real_flow_tests`,
  `dg_playthrough_cli`, `dg_playthrough_tests`.
- p87 pure-data / host harnesses:
  - `python tools\gameplay\p87_fam_level_conformance.py` -> PASS,
    levels=5 rounds=111 override_rows=89 round_vectors=111 reroll_vectors=132
    change_vectors=84, sha256 `4d01544b3b344dba6afa5c5bdedab033d0ee849d20c29ab99f730aca5f449414`, rc 0.
  - `python tools\gameplay\p87_agent43_level_state_vectors.py` -> up to date,
    720 vector entries, sha256 `f4df8be335288e84bc726984b0c5540f745ef0c662b39cbc055e73846470e39a`, rc 0.
  - `python tools\gameplay\p87_agent41_verify.py --no-native` -> PASS
    check_calls=7 equal_assertions=118 failed_checks=0, rc 0.
  - `python tools\gameplay\p16_agent59_fam_data_audit.py` -> checks=22
    failures=0, rc 0.
  - `python tools\gameplay\p87_agent1_state_contract_verify.py` -> all vector
    groups 0 mismatches (state_rows=5192, gauge_sequences=376,
    reroll_sequences=152, rule_change_cost=2048, selector_contract=884,
    wiring_checks=14 with 0 logic failures), but `wiring_ok=false` / rc 1 due
    to 5 expected file-hash pin mismatches on integrated files
    (`CMakeLists.txt`, `src/gameplay/CMakeLists.txt`,
    `src/gameplay/main_game_session.cpp`, `src/gameplay/main_game_session.h`,
    `tests/gameplay/CMakeLists.txt`); `--check` rc 1 for the same reason
    ("evidence JSON differs from fresh verification run"). These pins are
    p87-branch-specific and need a p95-integrated refresh, not a code fix.
  - Original cache was then populated with `python bin\ps4-fetch.py ensure`
    (107 files extracted to
    `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK`, 1,195,412,703 B zip sha
    verified), and the native p87 probes passed on the merged tree:
    `python tools\rev\p87_agent11_level_cost_probe.py --check` rc 0 (16 checks,
    sha `f3ef6b23...`); `python tools\rev\p87_agent57_level_cost_native.py
    --check` rc 0; `python tools\rev\p87_agent39_level_cost_native.py` rc 0
    (875 vectors, 0 mismatches, sha `8a362f74...`).
- Python unit tests:
  - `python -m unittest tests.gameplay.test_p16_agent57_cleanroom_audit` ->
    17 tests OK (1 skipped: target files differ from baseline `0b1f537` by design).
  - `python -m unittest tests.gameplay.test_p16_agent45_signed_number` -> 8
    tests OK (1 skipped).
  - `python tools\gameplay\p16_agent57_cleanroom_audit.py --root <baseline
    snapshot> --check` -> OK, 231 findings, unclassified=0.
- Release gates on merged tree:
  - `python tools\ci\check_wave5_no_placeholders.py --strict` -> PASS,
    blockers=0 warnings=0 findings=0 files_scanned=292, rc 0.
  - `python tools\ci\release_truth_gate.py` -> PENDING, exit 3; 12/12 console
    gates PENDING, 0 verified PASS.
  - `python tools\ps4\release_gate\verify_p30_release.py --reference-dir
    analysis\bundle_v2` -> PASS mode=reference checks=37/37 failed=0, rc 0.
  - `python tools\ps4\release_gate\release_gate.py --evidence-dir
    analysis\release_gate\final --json-out <temp>` -> **BLOCKED, rc 2,
    release_ready=false, 15 blockers** on the committed stale bundle:
    published PKG v2 embeds p21 ELF `796913c1...` (not final p29/p28/v2.1),
    0/12 console gates PASS, 0 original golden traces / 0 real screenshot
    pairs, p14 parity tool absent, placeholder evidence 85 findings (stale
    bundle; strict live scan is PASS), p28 runtime WIP/absent, p30 branch
    unmerged, docs_claims/register drift.
- `dg_playthrough` fresh trace: `ok=1 records=733 body_records=731
  final_tick=2674 final_screen=load sha256=47417b66...` (see drift finding
  above; committed p20 golden `8b579471...` not refreshed).

### P95-30 cross-review verification (this RDP, merged tree `5ad3c14a`)

- `python tools\gameplay\p95_agent1_original_crossreview.py --root . --json-out analysis\release_gate\p95_agent1\original_crossreview.json`
  -> exit 1; `SUMMARY verdict=FAIL pass=12 warn=2 fail=2 total=16`; wrote
  `analysis\release_gate\p95_agent1\original_crossreview.json` (7,127 B, sha256
  `f34340daa4c0d4de40a78b9431489aa653eec3c8d17fd3a7379c24ec299f8f17`).
  Tool sha256 `310a472eb3066e8dc210c777f9a63912f95b31a6880d77aae1ee43cf998c532f`.
  - PASS: `exe.identity`, `exe.real_body_pins` (8/8),
    `exe.function_entry_bytes` (5/5), `exe.cdo_default_reroll_base`,
    `cooked.fam_skills_vs_dossier` (19/19, 0 issues),
    `cooked.main_game_rule_vs_dossier_runtime`,
    `cooked.game_levels_vs_dossier_runtime` (5 levels, 111 rounds, 51 items,
    30 combos), `data_repro.index_dataset_hashes` (0 mismatches),
    `code.no_synthetic_victory_coin_hook`,
    `code.session_recovered_wiring` (8/8),
    `code.legacy_fam_divergent_functions_not_live`,
    `code.session_defaults_match_cooked`.
  - WARN: `code.level_advance_and_rule_change_cost_wiring` (0
    `ctx.game_level_index` writes / 0 `pay_fam_rule_change_cost` or
    `check_level_advance` calls in session/app/playthrough),
    `code.reroll_cost_rule_multiplier_layer`.
  - FAIL: `data_repro.source_pins` (23 stale-pin datasets, index stale) and
    `data_repro.compile_semantics` (fresh compile rc 0, 1 semantic diff =
    `diagnostics.json` input pins, 23 pin-only diffs, 0 missing).
- `python tools\assets\compile_gameplay_data.py --check` -> non-zero with
  `error: dataset drift:` lines for all 25 compiled datasets (first lines:
  `asset_census.json sha256 d6cd968f... != expected d820d367...`,
  `audio_metadata.json c2f3c9e6... != 3a7a1f46...`,
  `bar_rules.json d2aca230... != 6aff4d19...`, ...,
  `levels.json a5c8bc3e... != 51dc316c...`).
- Source hashes recorded at verification time:
  `analysis/gameplay/extracted/index.json` =
  `1163b513fc5ee9901db173a59938da6a33a3c2e1502f40f88be867ab3e2e7f56`;
  `analysis/gameplay/data_assets.json` =
  `bd61f6a789985ae394990d8a5df366b3668939fcfeb94dc9786d1b0e55690576`
  (1,280,887 B); `analysis/gameplay/fam_runtime_recovered.json` =
  `cd39ced1...` (137,106 B); `data/gameplay/levels.json` = `a5c8bc3e...`.
- Earlier merged-tree verification (above) remains valid: clang 20.1.8 /
  Ninja 1.13.2 / CMake 3.31.6 Release build clean, CTest 198/198,
  `dg_gameplay_session_tests` 29/29, `dg_ps4_runtime_real_flow_tests` pass,
  cleanroom audit 17 OK, signed-number tests 8 OK, p87 data harnesses pass,
  native p87 probes generate 1,208 vectors (a57) / 875 (a39) / 16 checks (a11)
  with 0 mismatches, all 6 data generators `--check` rc 0, strict placeholder
  scan PASS 0/292, truth gate PENDING 12/12, `verify_p30_release` reference
  37/37 PASS, `release_gate.py` BLOCKED rc 2 / 15 blockers.

## Handoff / Next steps

1. **Agent-2 (p95 owner):** adopt this branch `agent-1/help-p95` (contains
   merge `534cdf28`, this report, and P95-30 tool/evidence; only
   tools/reports/evidence differ from `5ad3c14a` - no C++/CMake/data changes)
   into `agent-2/p95`, e.g. merge/fast-forward after fetching
   `agent-1/help-p95`. Then fix the P95-30 stale data pins: regenerate
   `data/gameplay/*.json` with `tools/assets/compile_gameplay_data.py` from the
   current `analysis/gameplay/extracted/index.json` (`1163b513...`) and
   `analysis/gameplay/data_assets.json` (`bd61f6a7...`), confirm
   `compile_gameplay_data.py --check` rc 0, and rerun generators/tests. Re-run
   the full gate after refreshing evidence; do not sign RELEASE_READY on the
   committed bundle.
2. **Refresh parity/evidence before final gate:** update
   `analysis/parity/p20_full_playthrough.trace.jsonl`, `docs/parity_playthrough.md`,
   and the p20 evidence/pins to the merged 560-entry session hash
   `be9a6e1aeb039f74` / 733-record playthrough (or rerun
   `p95_refresh_final_evidence_agent4.py` / `p95_final_gate_rerun_agent4.py`
   after deciding the canonical save-profile baseline), then rerun
   `release_gate.py` until exit 0. Keep stale-bundle claims explicit until then.
3. **p93 final v2.1 / crash fix:** the final single-file v2.1 PKG (321 extras
   including 3 pinned boot files, clean shader default, uniform720 bundle) is
   not published in this tree; interim `6c411665...` crash must be verified
   fixed on console before release. As of 00:26Z, agents 29/44/46 independently
   rebuilt the merged `5ad3c14a` tree ELF as
   `a1b86d9f9535428e85a8eb0a7fd7a9049558e1f8f3ee342b67a33d3babf549b7`
   (8,561,560 B, 0 host tokens, 1 NUL-wrapped `/app0/assets/shaders`, staged on
   a30 at `work\p93\fixed_elf_p95p87\drunken_goddess.elf`) and agent-44 started
   the canonical single-file build; the older `f5f288ed`/`ef7b95f4` fixed ELF
   predates p86/p20/p87 and is not the canonical source. No PS4 console
   hardware evidence exists here (0/12).
4. **Recovered logic follow-ups (p95/p87):** wire `game_level_index` advance
   (`scoring::check_level_advance`/`apply_level_start_key_items`) and rule-change
   payment (`pay_fam_rule_change_cost` with selection cache) into the session;
   probe the native writer of `priceScale(+0x39c)` / `MultiplyCostCoin` handler
   and feed the multiplier through `LevelRuntimeState.price_scale` rather than
   post-multiplying `GetRerollCost` output.
5. **Native p87 probes:** the original cache is now populated on this RDP and
   `p87_agent11_level_cost_probe.py --check`, `p87_agent57_level_cost_native.py
   --check`, and `p87_agent39_level_cost_native.py` all pass rc 0 (see
   Verification); consider refreshing p87 agent-1 wiring pins to the integrated
   p95 files after owner merge.
6. No unchecked checklist items were left in this report; all results above
   were observed on this fresh RDP (`C:\dgps4-a1`), not copied from another
   host.
