# p16 — Recovered Fam session adapter (agent-12 helper slice)

## Summary

Helper slice for board task `p16` (owner agent-60), base `4b939a5` on branch
`agent-12/help-p16`. Per the owner's decision (a), the recovered Fam path is now
the **default** at the three claimed `main_game_session.cpp` call sites, and the
minimal affected session tests/goldens were refreshed:

- `bar::select_fam_rule` (was L1242) -> `p16_agent12::select_fam_session_skill`
  over the recovered selector (`0x144df6270` via `dg::gameplay::fam` public API)
  and the cooked `DA_GameLevel_01..05` decks.
- `bar::apply_fam_rule_activation` (was L1266) ->
  `p16_agent12::apply_fam_session_rule_activation` (rule 0006 halving; other
  activation effect bodies remain gap 1).
- `bar::describe_fam_rule(...).coin_multiplier` (was L1704) ->
  `p16_agent12::fam_session_rule_coin_multiplier` from recovered
  `MultiplyCostCoin` item-effect magnitudes.

The adapter is isolated in new `p16_agent12_*` files. Peer-owned
`fam_skill_runtime.*`, `fam_skill_runtime_data.inc`, `bar_rules.*`,
`scoring.*` and `search_*` were not modified. Legacy `bar::*` FAM functions are
left in place for other call sites (see Handoff).

All host verification passes: new adapter/session test 12/12, session tests
28/28, recovered FAM executable-vector conformance 867/867, and full `ctest`
150/150 (owner head had 149 tests; this slice adds one test target/registration).

## Findings

### Recovered data and adapter construction

- Deck source: committed `analysis/gameplay/extracted/data/game_levels.json`
  (SHA-256 `d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705`)
  and dossier `analysis/gameplay/fam_runtime_recovered.json` (SHA-256
  `eeeb9a50d289a86eb28467c1acb44d281eb4408c0d12c4510178395845afe8da`).
  No original game files exist at `C:\dgps4-cache\original` on a12, so this
  slice used only the committed cooked exports.
- `tools/gameplay/gen_p16_agent12_fam_levels.py` validates both source hashes
  and cross-checks every level's item ids/count, combo count and random-pair
  count against the dossier. It emits 5 levels, 51 item entries, 30 combo
  entries and 3 random-pair combos. Nine fields absent from the raw asset
  serialization take the p08 dossier value (`DA_GameLevel_01.LevelIndex`,
  `RerollCostBase`, `FamSkillComboBaseChance`, `RandomFamSkillPairCostPercent`;
  levels 02-04 `RandomFamSkillPairCostPercent`; level 05
  `FamSkillComboBaseChance`, `RandomFamSkillPairCostPercent`); all differ only
  where the cooked asset omits the field.
- The adapter joins each cooked deck entry with `find_recovered_fam_skill_item`
  (enabled flag, cutin category, drink/special requirements, alcohol percent)
  and maps combo asset ids to deck indices; random-pair entries stay
  marker-only. Missing catalog ids stay in place disabled so combo indices do
  not shift.
- `build_fam_unlocked_drinks` maps session unlock ids to recovered drink flags
  (`is_special`, `draw_only_by_transform`) from `recovered_drinks()`. Drink 120
  is special + draw-only; drinks 50/60/70/80/90/100/110 are special. Unknown ids
  are passed through enabled/non-special.

### Hard modifiers (`0x144e0aad0` GetDifficulty, `0x144e0ab30`)

- Evidence in `analysis/gameplay/scoring_recovered.json`: `GetDifficulty` forces
  Hard when `GameLevelDatas.count > 1` and game level == count (the final level,
  5); `GetActiveDifficultyModifiers` returns the serialized HardModifiers only
  on the final level or when `state+0x254 == 1`.
- Adapter helper `fam_hard_modifiers_active(level, difficulty_hard)` returns
  true for Hard difficulty or `level == recovered_game_levels().size()` (5).
  `select_fam_session_skill` computes it internally from
  `FamSessionSelectionInput::difficulty_hard` + level index.
- Serialized hard modifiers: `FamSkillsIgnoringFamAlcoholCondition = [6]`,
  `FamSkillComboWeightMultipliers = [{SkillItem 6, 2.0}]`,
  `FamAlcoholMaxMultiplier = 1.5`. When active the adapter sets
  `ignore_ids = [6]` and `combo_weight_mult = {6: 2.0}`. No serialized
  `FamSkillWeightMultipliers` entries exist, so `item_weight_mult` is empty.
  `combo_chance` always comes from the level `FamSkillComboBaseChance`.
- Caveat (not applied in this slice): the hard-mode `FamAlcoholMaxMultiplier`
  1.5 affects `GetCurrentFamAlcoholMax` (`0x144df0df0`, exposed as
  `fam::fam_current_alcohol_max`), but the session still carries base
  `fam_alcohol_max = 14` through its legacy drink path. Selection uses
  `ctx.fam_alcohol_max` as-is; applying the effective max belongs to the
  follow-up FAM/session migration.

### Selector semantics, divergences and RNG bridge

- `select_fam_session_skill` calls `fam::select_fam_skill` (public runtime port
  of `0x144df6270` / `0x144df35a0`). With no unlocked drinks the L1 deck
  (`{1:2.0, 3:0.5, 4:2.0, 5(disabled), 7(req 2 special)}`) has eligible singles
  1, 3, 4; rule 15 is not in the recovered L1 deck and can no longer be selected
  there. Errors: `"no_level"` and `"no_eligible_rule"`.
- Known divergences of the public recovered selector versus full native combo
  logic (documented from the p08 dossier): no 32-attempt random-pair loop, no
  compatibility predicate (`0x144ded3f0`), and random-pair `combo_cost` is `-1`
  instead of native
  `floor((cost(item)+cost(partner))*RandomFamSkillPairCostPercent(+0x14c)/100)`
  (the adapter still carries `random_fam_skill_pair_cost_percent` in its deck).
  `GetComboWeightMultiplier` is modeled against the partner id; in shipped decks
  rule 6 only appears as a partner in L3/L4 combos, so the hard `{6: 2.0}`
  multiplier applies.
- RNG bridge: session `ctx.rng` is `bar::DeterministicRng` (SplitMix64), not
  native seedless CRT `rand()`. `make_fam_selection_input` draws two values via
  `ctx.rng.next_u64() & 0x7FFF` as `rand15_combo` (combo gate and combo pick)
  and `rand15_single` (single/random-pair picks). This is a documented host
  bridge/policy, not a claim of native RNG parity; it consumes two RNG states
  per suggestion.

### Activation (rule 0006) and coin multiplier

- Recovered rule 6 evidence: localized `SYS_01RUL_06_00` = "Astaquila" and
  `SYS_01RUL_06_01` en = "Femme's intoxication is halved, and \"Astaquila\" will
  be added to the bottle options. Its default ABV equals Femme's (now halved)
  intoxication." (file SHA-256
  `3cd3d8ee8277aa3c5345e6c9894bbe69482ce3a0b45ecd159925064be6ef686d`). Legacy
  behavior also halved rule 6 via `hooks.divide_round(before, 2)` else `/2`, and
  added bottle 120. Confidence: halving is supported by the localized rule text
  + legacy behavior, but the `GA_FamSkillEffect_Astakila_C` Blueprint body is
  **not decompiled** (dossier `open_blockers` `blueprint_bodies`, gaps 1/8), so
  this is not disassembly-proven. Bottle-120 addition still comes from the
  remaining legacy `bar::build_bottle_options` path using
  `active_fam_rule_id`.
- Adapter activation validates the id against recovered catalog enabled items
  (`unknown_rule` / `disabled_rule` for 5, 10, 16). Only rule 6 changes
  `fam_intoxication`; other rules return unchanged. All other Blueprint
  activation effect bodies remain gap 1.
- Coin multiplier: recovered item 1 effects are `MultiplyGlassAlcohol 2.0` and
  `MultiplyCostCoin 2.0`; item 2 has both at `3.0`; no other enabled item has
  `MultiplyCostCoin` (5/10/16 disabled; `MultiplyGlassAlcohol` is not coin).
  Adapter rounds positive magnitudes with `llround` -> rule 1 = 2, rule 2 = 3,
  everything else/unknown/disabled = 1. Values match the old
  `describe_fam_rule` coin multipliers; only the source of truth moved to the
  recovered catalog.

## Changes

New files:

| File | Bytes / lines | SHA-256 | Purpose |
|---|---|---|---|
| `src/gameplay/p16_agent12_fam_session.h` | 6532 / 154 | `85288194120dbbe9582d31e29f1d5c00c454f8bb3675412bf345d79d47ae534d` | isolated adapter API/data structs |
| `src/gameplay/p16_agent12_fam_session.cpp` | 8150 / 218 | `a4262d6eac5f417f2431c2ee8b9b60fb26c0d3af15b22f8c0baa87ba0b80fb92` | deck join, selector/catalog bridge, activation, coin multiplier |
| `src/gameplay/p16_agent12_fam_levels_data.inc` | 6981 / 144 | `212139ac433780def9302e0d1af679520a976bdfbadb710439ae64f2177cee0a` | generated cooked L1-L5 deck data |
| `tests/gameplay/p16_agent12_fam_session_test.cpp` | 26961 / 659 | `8c67850fa0b49cad2d561d0fb161d80ddbb336377e6097f144270e278b6e52d0` | 12 new adapter + session-path tests |
| `tools/gameplay/gen_p16_agent12_fam_levels.py` | 12926 / 316 | `db6bfb1329e7dd4804fa10bec395f6d41e663416a05750701922a1e6515ab0fd` | deterministic generator/default check (`--write` regenerates) |
| `reports/helpers/p16-agent-12.md` | this report | — | helper report |

Modified files:

- `src/gameplay/main_game_session.cpp`: added adapter include/alias,
  `make_fam_selection_input` (difficulty + two RNG 15-bit draws), replaced the
  three legacy FAM call sites with adapter calls (lines ~744, 1264, 1290, 1730).
- `src/gameplay/CMakeLists.txt`: `dg_gameplay_session` requires
  `TARGET dg_fam_runtime`, compiles `p16_agent12_fam_session.cpp`, links
  `dg_fam_runtime` PUBLIC.
- `tests/gameplay/CMakeLists.txt`: new `dg_p16_agent12_fam_session_test` target
  (guarded on session + fam runtime) and `gameplay.p16_agent12_fam_session`
  ctest under `NOT DG_TARGET_PS4`.
- `tests/gameplay/test_main_game_session_flow.cpp`: block 2 activation
  expectation now calls the adapter instead of
  `bar::apply_fam_rule_activation`.
- `tests/gameplay/test_main_game_session_scenario.cpp`: minimal golden refresh.

Golden old -> new (full-round scenario, trace size 547 and ticks 32 unchanged):

| Item | Old (clean-room) | New (recovered default) |
|---|---|---|
| seed 20261229 trace hash | `5e94c23f6c5e4bbf` | `5ec7854c0be48da2` |
| seed 12345 trace hash | `23d5f1879e5234cd` | `7d6438dfb5e33dd7` |
| `fam_rule_activated` detail | `rule=15 fam_intoxication=3` | `rule=1 fam_intoxication=3` |
| `victory_coin` detail | `base=100 coins=100 resolved=true` | `base=100 coins=200 resolved=true` |
| `add_coin` detail | `amount=100 coin=0->100` | `amount=200 coin=0->200` |

Both seeds select rule 1 from the recovered L1 deck; rule 1's recovered
`MultiplyCostCoin 2.0` doubles the hooked 100-coin base. `select_random_fam_skill`
detail is `rule=1` at trace line `261|16|select_random_fam_skill|SuggestChangeRules|rule=1`.

## Verification

Commands run (Windows host, MinGW g++ 14.2.0, CMake 3.31.6, Ninja 1.13.2,
Python 3.12.10):

```powershell
python tools\gameplay\gen_p16_agent12_fam_levels.py
# ok src/gameplay/p16_agent12_fam_levels_data.inc bytes=6981 sha256=212139ac433780def9302e0d1af679520a976bdfbadb710439ae64f2177cee0a
# levels=5 items=51 combos=30 random_pair_combos=3 dossier_defaults=9:...

cmake -S . -B C:\Users\RDP\AppData\Local\Temp\opencode\build_p16_a12 -G Ninja -DCMAKE_BUILD_TYPE=Release -DCMAKE_C_COMPILER=gcc -DCMAKE_CXX_COMPILER=g++
cmake --build C:\Users\RDP\AppData\Local\Temp\opencode\build_p16_a12 -j 8
ctest --test-dir C:\Users\RDP\AppData\Local\Temp\opencode\build_p16_a12 --output-on-failure -j 4
# 100% tests passed, 0 tests failed out of 150 (15.28 sec)
```

Targeted test results:

- `bin\dg_p16_agent12_fam_session_test.exe`: `Summary: 12/12 tests passed,
  0 failed checks` (levels/deck integrity, catalog join, unlocked drinks bridge,
  L1 deterministic singles, combo gate/forced combos/random pair, hard
  modifiers + rule 6 ignore list + combo multiplier + final-level forced hard,
  rule 6 activation with/without `divide_round`, coin multipliers, session
  SuggestChangeRules accept/reject/no-level via recovered path, session victory
  coin x2/x3/x1, full-round scenario activation belongs to L1 recovered deck).
- `bin\dg_gameplay_session_tests.exe`: `Summary: 28/28 tests passed, 0 failed
  checks` (all 28 include refreshed scenario golden and flow activation check).
- `bin\dg_p16_agent32_fam_conformance.exe`: `total=867 passed=867 failed=0
  groups=6` (also built as part of the full 150-test ctest run).
- During golden refresh before updating expectations, the scenario test failed
  exactly 4 checks (first hash, old rule-15 line, old coins=100 line, seed-12345
  hash); a probe binary printed the exact new trace lines quoted above. After
  updating goldens, 28/28 passed. An earlier adapter test iteration failed the
  random-pair expectation (2 checks) because the expected single-pick weights
  wrongly included ineligible card 7; corrected test input `rand15_single =
  5461` (roll picks item 1 then item 3) and all 12 pass.

Not verified / limitations: no PS4 hardware or Orbis build was run here (host
tests only, PS4 `PENDING`); no original shipping exe was available on a12 to
re-run Unicorn/disassembly; native RNG sequence equivalence is not claimed.

## Handoff / Next steps

- Owner merge: branch `agent-12/help-p16` based on `4b939a5`; files above are
  self-contained (new adapter/generator/include/test + minimal session test
  edits). `dg_gameplay_session` now links `dg_fam_runtime`, so any build using
  the session target must also have the FAM runtime target (root build already
  does).
- Remaining legacy FAM dependencies in `main_game_session.cpp` outside this
  claimed slice (follow-up tasks, not silently changed):
  - `bar::build_turn_glasses` (`setup_drink_deck`, line ~760) / bottle options
  - `bar::adjust_coin_amount` for reroll cost (line ~787, `describe_fam_rule`)
  - `bar::resolve_glass_intoxication` (lines ~1549/1551)
  - `bar::evaluate_femme_blessing` (line ~1553)
  - `bar::apply_intoxication_delta` (lines ~1567/1569)
  - `bar::advance_fam_rule_gauge` (line ~1590)
  These still read `ctx.rules_catalog()`/`active_fam_rule_id`; migrate them to
  the recovered gauge/blessing/alcohol public APIs (`fam_skill_runtime.h`) in a
  follow-up slice.
- Selector simplification: if exact native random-pair behavior matters, extend
  `fam_skill_runtime.cpp` (peer-owned, not edited here) with 32-attempt loop,
  compatibility predicate `0x144ded3f0`, and random-pair cost from
  `RandomFamSkillPairCostPercent` (deck field already carried by the adapter).
- Rule 6/other activation effects: Blueprint bodies (`GA_FamSkillEffect_*`) are
  gap 1; dump IoStore bytecode or trace native execution to confirm rule 6
  halving rounding and Astaquila bottle addition beyond legacy parity. Hard-mode
  `FamAlcoholMaxMultiplier` 1.5 should be applied through
  `fam::fam_current_alcohol_max` when the session owns the round max.
- Native RNG bridge: replace `make_fam_selection_input`'s two SplitMix64 draws
  once a seed/replay policy for native `rand() & 0x7fff` is defined; adapter
  already accepts explicit `rand15_combo`/`rand15_single` for deterministic
  vectors.
