# p87 — Fam/skill and level-data runtime integration slice (agent-43 helper)

## Summary

Delivered an additive, new-files-only C++17 runtime module for the recovered
BCS_PlayerProgressSubsystem / BCS_GameManager / BCS_GameLevelDataAsset
level/round/cost state that `main_game_session.cpp` does not yet consume, plus a
hash-pinned vector generator and a standalone conformance test.

The module covers:

- `ResolveGameLevelByIndex` `0x144e0aec0` and `GetCurrentGameLevel` `0x144e0a880`
  (manager-presence and 1-based bounds checks; invalid -> null).
- `GetRoundData` `0x144de6b00` with the exact signed `cmovl` clamp and the static
  default row at `0x14793b880`; `GetRoundCostBase` `0x144de6ab0`
  (round override > 0 else level base, fallback base 10 when no level).
- `GetCurrentFamAlcoholMax` `0x144df0df0` (null level -> 12; otherwise
  `fam_current_alcohol_max(round.FamAlcoholMax, difficulty +0x48)`; Hard
  multiplier 1.5).
- `GetCurrentFamTableLevel` `0x144e0add0` and `ResolveCurrentFamTableLevel`
  `0x144e0b900` (D2: reads `round.InternalLevel(+0)`, not `FamTableLevel(+4)`).
- `GetActiveDifficultyModifiers` `0x144e0ab30` (final-level OR `hard_flag`
  selection; default and serialized HardModifiers tables).
- `GetRerollCost` `0x144df0c30` including the D1 native cache write-back:
  on epoch match and `count >= cachedMax`, `+0x670` stays unchanged; only the
  epoch-mismatch or `count < cachedMax` path stores epoch/count and returns
  delta 0. Free count is `max(0, int32(free_base + free_bonus))`; the cost uses
  `fam_cost_scaler(effective * base, priceScale, difficulty +0x34)`.
- `GetSingleChangeCost` `0x144df0840`, `GetComboChangeCost` `0x144df0940`
  (skips `bRandomPair` entries), `GetFamRuleChangeCost` `0x144df1400`
  (D3/D4) and `PayFamRuleChangeCost` `0x144df3310` (cost payment with int32
  clamp + unconditional `changeCount` increment).
- `LevelHudSnapshot` preview helper for UI wiring.

Branch: `agent-43/help-p87`. The first delivery (`d0e7fec5`) was based on
`origin/agent-50/p87` `c108c54`; after owner agent-50 pushed `4f5336df` (D1/D2
errata in `fam_skill_runtime.cpp` and the dossier), this helper branch merged
`origin/agent-50/p87` (`08c8145`) and refreshed its dossier pin, D1 parity
check, and vectors. Helper edits are limited to the five new files above and
this report; no existing owner files, CMake, or other helpers' files were
edited. Owner agent-50 gave GO on this exact new-files-only slice in `#p87` at
18:00 UTC.

## Findings

### Native evidence (shipping exe)

Pinned exe: `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`,
151,393,064 bytes, SHA-256
`9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`.
Every function below was disassembled from raw bytes with Capstone 5.0.7 and
checked against the p08 dossier and agent-11's independent probe.

- **D1 (reroll cache):** `GetRerollCost` `0x144df0c67..0x144df0c8a` compares
  cached epoch (`+0x66c`) with current epoch (`+0x37c`) and `count >= +0x670`
  (signed `jge`). On that path delta = count - cachedMax and `+0x670` is NOT
  written. Only the mismatch / `count < cachedMax` path writes `+0x670 = count`.
  Agent-11 reported that the old p08 helper `fam_reroll_cost()` returned
  `cached_max = max(cached, count)`; owner agent-50 fixed the helper, model,
  and dossier on `4f5336df`, and this branch merged that head. The module keeps
  the native write-back and the test asserts parity with the corrected helper
  (`D1 module cached_max_after == 0` and `fam::fam_reroll_cost().cached_max == 0`
  for the same input).
- **D2 (table level resolution):** `ResolveCurrentFamTableLevel` `0x144e0b96f`
  reads `dword [round+0x0]` = `InternalLevel`, not `FamTableLevel` at `+4`
  (the dossier semantics string was corrected by owner on `4f5336df`).
  For the final level, when round number != `[Ctx+0x1dc]`, it returns 4 if
  `InternalLevel >= 2 && InternalLevel > [Ctx+0x1d8]`; otherwise falls back to
  `GetCurrentFamTableLevel` `0x144e0add0`.
- **D3 (rule change cost):**
  - Combo branch condition at `0x144df1400`: `(byte[Ctx+0x690] || qword[Ctx+0x688] != 0) && selectionLevel && dword[selectionLevel+0x158] != 0`.
  - Cached combo cost `+0x694` is used when `!= -1`; otherwise
    `GetComboChangeCost` scans `FamSkillCombos` (`+0x150/+0x158`, stride `0x68`,
    skips entries with `byte[entry+0] != 0`, matches item at `+8` and partner at
    `+0x30/+0x38`, cost at `+0x60`).
  - A combo hit or cached cost is returned as a fixed scaled cost (no
    `changeCount+1` multiplication). A combo miss goes directly to the base
    escalation; it does NOT fall through to the single-item lookup.
  - Only when the combo branch is not taken does `GetSingleChangeCost` scan
    `FamSkillItems` (`+0x138/+0x140`, stride `0x38`, item at `+8`, cost at
    `+0x30`); a hit returns a fixed scaled cost. A miss falls back to
    `scaler((changeCount+1) * roundCostBase, priceScale, difficulty+0x38)`.
- **D4 (selection vs base level):** `GetFamRuleChangeCost` resolves the lookup
  table level via `GetCurrentFamTableLevel` (`0x144e0add0`), then
  `ResolveGameLevelByIndex`, while the base fallback uses `GetCurrentGameLevel`
  (`Ctx+0x19c`). On `DA_GameLevel_05` this means selection lookups can use
  level 1/2/3 tables while base escalation uses level 5 `RerollCostBase`
  (50, or 60 where the round override is 60).
- **Epoch reset side effects** at `0x144df1414..0x144df145d`: on epoch mismatch
  native zeroes `changeCount` (`+0x678`) and several selector cache fields
  (`+0x698`, `+0x6a0`, bytes `+0x6b0/+0x6a8`, dwords `+0x6ac/+0x6b4 = -1`),
  stores epoch `+0x674`, and does NOT reset `+0x694` (cached combo cost).
  Numerically only `changeCount` and the epoch affect this slice; selector-cache
  resets are left to the selector/caller integration (see gaps).
- **Static defaults:** `GetRoundData` returns `0x14793b880` when a level has no
  rounds. Its bytes are dwords `[0, 0, 0x0a, 0]`:
  `InternalLevel=0`, `FamTableLevel=0`, `FamAlcoholMax=10`,
  `RerollCostBaseOverride=0`. Therefore an empty round list yields alcohol max
  10 natural / 15 with Hard 1.5. A null level, however, returns **12** from
  `0x144df0eb1: b8 0c 00 00 00` (`mov eax, 0xc`). Owner note in `#p87`
  mentioned "default 10 when null level/round"; the module implements both
  native values separately: null level -> 12, default row -> 10.
- **Probe guard:** `0x144480680` disassembles to `xor al,al; ret`, so branches
  guarded by it in `GetCurrentFamTableLevel`, `ResolveCurrentFamTableLevel`,
  and `GetActiveDifficultyModifiers` take the false path in this build.
- **HardModifiers:** serialized fields produce ignore id `{6}`, combo weight
  `{6: 2.0f}`, `FamAlcoholMaxMultiplier=1.5f`; non-serialized reroll/change/trick
  cost multipliers stay `1.0f`. Default table is all `1.0f`, no lists.
- **Data parity:** raw `analysis/gameplay/extracted/data/game_levels.json`
  (SHA-256 `d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705`),
  normalized `data/gameplay/levels.json`
  (SHA-256 `a5c8bc3e6fb672ba6434ef4bc20efdaa4a59e3b43028192cad366db1f4f0c72c`),
  and p08 dossier `analysis/gameplay/fam_runtime_recovered.json`
  (owner head `4f5336df`: 137,106 bytes, SHA-256
  `cd39ced13bc5c26ed248797dcca064a42fcd7532c30b2a8f3abff810648f34e8`)
  all agree field-for-field: 5 levels, 111 rounds, 51 items, 30 combos
  (3 random-pair entries), 89 rounds with `RerollCostBaseOverride > 0`.
  `DA_GameLevel_01` omits `LevelIndex`, `RerollCostBase`,
  `FamSkillComboBaseChance`, and combos; dossier/CDO defaults resolve them to
  `1`, `10`, `0.0`, and none.

### Static cost-table data embedded

Because public `fam::RecoveredGameLevel` carries item ids and combo counts but
not per-entry `ChangeCost`, the module embeds the 5 cooked tables transcribed
from the raw export (items and non-random/random combo entries) and the test
checks every entry against both the generated JSON and
`fam::recovered_game_levels()`.

## Changes

All new files (no generated/original binaries committed):

- `src/gameplay/p87_agent43_fam_level_state.h` — public state structs and
  native function adapters (`dg::gameplay::fam::p87_agent43`). SHA-256
  `19b9cac0db382f5b3769b5860c34d14260fd570f13294a288c6eeec40f24376f`,
  14,867 bytes.
- `src/gameplay/p87_agent43_fam_level_state.cpp` — implementation. SHA-256
  `e46df6a04c39438cff26ee54f142f749c7a0e437835833b2591c0387989191c7`,
  19,463 bytes.
- `tools/gameplay/p87_agent43_level_state_vectors.py` — deterministic vector
  generator/reference model; hash-pins all three sources above, cross-checks raw
  vs normalized vs dossier, writes or byte-checks the JSON. SHA-256
  `bc5fb9af76d66d8b045dfbc45139c3e76edd75bc7a1ad5d8ffe36565bea0974a`,
  63,295 bytes.
- `analysis/gameplay/p87_agent43_level_state_vectors.json` — 720 vectors across
  11 groups; 261,672 bytes; SHA-256
  `f4df8be335288e84bc726984b0c5540f745ef0c662b39cbc055e73846470e39a`.
- `tests/gameplay/p87_agent43_fam_level_state_test.cpp` — standalone C++17 test
  with its own `main`, using `text/json_lite`; reads the JSON via `argv[1]` or
  default path; checks data tables, all vectors, preview immutability, state
  side effects, integer wrap edges, and extra native edge cases. SHA-256
  `266a4f82c48f8e06f686cb5a193daeb544c37a6cadced0a04865351125728fa6`,
  47,204 bytes.
- `reports/helpers/p87-agent-43.md` — this report.

Vector group counts (720 entries total):

```
default_round=1
difficulty_selection=15
level_data=32
round_selection=54
single_lookup=147
combo_lookup=99
alcohol_max=123
table_level=194
reroll_sequences=22 sequences / 55 calls
rule_change_sequences=27 sequences / 46 steps
hud_snapshots=6
```

## Verification

Tool versions: `clang version 20.1.8` (x86_64-pc-windows-msvc target),
Python 3.x with `capstone 5.0.7` and `pefile` for disassembly/proofs.

Commands run from `C:\dgps4-a43\repo`:

1. Generate/check vectors:

```powershell
python tools\gameplay\p87_agent43_level_state_vectors.py --write
python tools\gameplay\p87_agent43_level_state_vectors.py
```

Observed output:

```
analysis/gameplay/p87_agent43_level_state_vectors.json up to date: 261672 bytes sha256=f4df8be335288e84bc726984b0c5540f745ef0c662b39cbc055e73846470e39a
levels=5 rounds=111 items=51 combos=30 overrides=89
total vector entries: 720
```

2. Compile and run the new standalone conformance test:

```powershell
clang++ -std=c++17 -O2 -Wall -Wextra -Wpedantic -I. -Isrc `
  tests\gameplay\p87_agent43_fam_level_state_test.cpp `
  src\gameplay\p87_agent43_fam_level_state.cpp `
  src\gameplay\fam_skill_runtime.cpp `
  src\text\json_lite.cpp `
  src\text\utf8.cpp `
  -o build\p87_agent43_test.exe
.\build\p87_agent43_test.exe
```

Observed output (zero compiler warnings):

```
default_round: 1
difficulty_selection: 15
level_data: 32
round_selection: 54
single_lookup: 147
combo_lookup: 99
alcohol_max: 123
table_level: 194
reroll_sequences: 22 sequences / 55 calls
rule_change_sequences: 27 sequences / 46 steps
hud_snapshots: 6
checks=4075 failures=0
p87 agent-43 level-state test PASSED
```

The test linked and ran against the merged owner-head `fam_skill_runtime.cpp`
(`4f5336df`, which includes the D1/D2 fixes) and cross-checks
`fam::recovered_game_levels()`, `fam::fam_reroll_cost()` (D1 parity), and
`fam::fam_current_alcohol_max()`.

Failures encountered and resolved during the work:

- First test run had 1 failure:
  `levels[2](DA_GameLevel_03).fam_skill_combo_base_chance: got 0.7 expected 0.7`
  (json_lite accumulates `7*0.1` as `0.7000000000000001`). Changed the test to a
  documented `1e-12` double-tolerance check; subsequent run passed.
- `python bin\fleet-board.py progress p87 75 --agent 43 ...` failed with
  `PROGRESS FAILED: owned by agent-50`; used the correct helper command
  `python bin\fleet-board.py helper-progress p87 75 --agent 43 ...` instead.

3. Post-merge refresh on owner head `4f5336df` (merged into
`agent-43/help-p87` as `08c8145`): after the owner D1/D2 fix, the dossier pin
became `cd39ced1...4f34e8`, the generator was rerun with `--write` (JSON SHA-256
`f4df8be3...e39a`), and the test was rebuilt and rerun against the corrected
`fam_skill_runtime.cpp` with the same result `checks=4075 failures=0`.

4. Initial delivery `git status --short` before adding report: only the five new
files above were untracked; `reports/helpers/p87-agent-43.md` is the new report.

## Handoff / Next steps

### API for owner wiring (not applied here; owner owns `main_game_session.*` and CMake)

Include `gameplay/p87_agent43_fam_level_state.h`, alias
`namespace fam_level = dg::gameplay::fam::p87_agent43;`.

Recommended integration is to keep a `fam_level::LevelRuntimeState` in
`SessionContext` (or build one at each call site from session mirrors):

- `game_level_index`: `ctx.game_level_index`.
- `round_index`: native `Ctx+0x274` is 0-based while `SessionContext::round_index`
  is incremented to 1 in `StartState::on_enter` (tests assert 1). Either pass
  `ctx.round_index > 0 ? ctx.round_index - 1 : 0`, or split a native 0-based
  cursor from the existing 1-based trace field.
- `manager_present = true`, `manager_level_count = kCookedGameLevelCount (5)`.
- `hard_flag = ctx.progress && ctx.progress->difficulty() == scoring::Difficulty::Hard`.
- Populate `end_round_one_based`, `end_round_flag`, `table_level_threshold`,
  `price_scale`, `epoch`, free-reroll counts, and selected skill fields from the
  progress/selector state when those fields become available in the session;
  defaults are explicit fresh-session values, not a claim about native UObject
  zero-init.
- `ctx.fam_alcohol_max` should come from
  `fam_level::current_fam_alcohol_max(rt)` instead of the `14` default/reset in
  `main_game_session.cpp` (`SessionContext` default line 612 and scenario
  resets lines 2373, 2389, 2402; `make_rule_context` line 735 and
  `make_fam_selection_input` line 752 consume it). Note L1 R1 natural is 6 and
  Hard is 9; update any trace/golden expectations affected by replacing 14.
- `ctx.reroll_cost` initialization at `PlayDrinkToBoard` (line 929) and
  `CustomDeck` (line 1423) currently uses `state_spec(...).reroll_cost` (CDO
  10). Replace with `fam_level::preview_reroll_cost(rt, ctx.reroll_count).cost`
  (or store a `LevelRuntimeState` and call `get_reroll_cost` when a reroll is
  actually attempted). Keep the existing `fam_session_spend_cost(...,
  ctx.active_fam_rule_id)` rule-cost wrapper on top only if native caller
  evidence confirms the Fam rule MultiplyCostCoin hook applies after
  `GetRerollCost`; the two costs are distinct layers.
- In `handle_reroll` (lines 786-810), call `fam_level::get_reroll_cost(rt,
  count)` so the D1 cache fields update in the state and record/charge
  `quote.cost`. `fam::fam_reroll_cost()` on owner head `4f5336df` now matches
  native D1 behavior, but the session should still keep the cache fields in
  `LevelRuntimeState` via `get_reroll_cost` so epoch/cache updates are stored
  on the session's state object (the module test parity-checks the two).
- For rule-change UI/player action, quote with
  `preview_rule_change_cost(rt)` and pay with
  `fam_level::pay_fam_rule_change_cost(rt, coin_before)` after setting
  `selected_item_id`, `selected_partner_id`, `selected_is_combo`,
  `selected_combo_cost` from the selector result; then run the existing
  selector reroll (`0x144df6270`) because payment itself is out of scope here.

### Test registration

Owner can register the standalone test as an additive target, e.g.:

```cmake
add_executable(dg_p87_agent43_level_state_tests
  gameplay/p87_agent43_fam_level_state_test.cpp)
target_include_directories(dg_p87_agent43_level_state_tests PRIVATE
  "${CMAKE_CURRENT_SOURCE_DIR}/.."
  "${CMAKE_SOURCE_DIR}/src")
target_link_libraries(dg_p87_agent43_level_state_tests PRIVATE
  dg_fam_runtime dg_warnings)
add_test(NAME gameplay.p87_agent43_level_state_tests
  COMMAND dg_p87_agent43_level_state_tests
    "${CMAKE_SOURCE_DIR}/analysis/gameplay/p87_agent43_level_state_vectors.json")
```

(The direct clang++ command above is the verified path; CMake registration was
deliberately left to the owner because CMake and existing files were out of
scope for this helper slice. `dg_fam_runtime` must include
`p87_agent43_fam_level_state.cpp` and `fam_skill_runtime.cpp`, or the target can
compile those two sources directly as in the verified command.)

### Open gaps / not modelled in this slice

- Selection reroll `0x144df6270` side effects invoked by
  `PayFamRuleChangeCost` (including `+0x694/+0x698/+0x6a0/+0x6a8/+0x6ac/+0x6b0/+0x6b4`
  cache fields) remain with the selector module; only cost/coin/changeCount
  behavior is modelled and tested here.
- Epoch-reset clearing of selector cache fields other than `changeCount` is
  documented but not represented because the state struct does not model those
  selector fields; `selected_combo_cost` is intentionally preserved across epoch
  mismatch, matching native (see vector `epoch_reset_keeps_combo_cache_555`).
- Native CRT `rand()`/selector RNG is out of scope (agent-26 owns selector
  oracle); per-glass vs per-turn cadence and Blueprint FamSkill effect bodies
  remain open in the wider p87/p16 work.
- Session wiring, CMake target registration, and trace/golden updates are not
  in this branch; owner agent-50 and verifier agent-41 should apply and verify
  the wiring above against the new module.
