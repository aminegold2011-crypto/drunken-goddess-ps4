# Host search / scoring / Fam refactor and vector harness (p72)

Task p72 recovers the resolved parts of the host search, scoring/result and Fam
cut-in modules from the original Windows UE 5.8 shipping build, replaces the
clean-room hooks/guesses for those items with exact native or data-backed
implementations, registers every resolved and still-open mechanic in a
machine-readable contract, and pins the behaviour with deterministic vectors.

Source of truth (never committed, never copied into the repo):

- `C:\dgps4-cache\original\PUKEY_GODDESS_SHOT_TRICK\Binaries\Win64\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe`
  — 151,393,064 bytes, SHA-256
  `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`, PE32+
  AMD64, image base `0x140000000`.
- Cooked/decoded extracts tracked in `analysis/gameplay/` and
  `analysis/audio/`.
- Original Windows build only; no iOS-port source, reports, assets or memory
  were used.

Probe tooling used on the host: Python 3.12.10, `capstone 5.0.7`,
`pefile 2024.8.26`, CMake 3.31.6, Ninja 1.13.2, MinGW g++ (C++17).

## 1. Module structure

All new rule code is dependency-free C++17 so host tests, PS4 builds and the
Fam runtime link the same copy:

| Target | Files | Links |
| --- | --- | --- |
| `dg_gameplay_contract` (`dg::gameplay::contract`) | `src/gameplay/fam_trick_rules.{h,cpp}`, `src/gameplay/rule_contract.{h,cpp}` | `dg_warnings` only |
| `dg_search_collection` | `src/gameplay/search_collection.cpp` | + `dg_gameplay_contract` |
| `dg_scoring` | `src/gameplay/scoring.cpp` | + `dg_gameplay_contract` |
| `dg_fam_runtime` | `src/gameplay/fam_manifest.cpp`, `fam_runtime.cpp` | + `dg_gameplay_contract` |
| `dg_gameplay_vectors` | `tests/gameplay/test_rule_vectors.cpp` | `dg_gameplay_contract`, `dg_scoring`, `dg_gameplay_data`, `dg_warnings` |

`dg_gameplay_vectors` is registered as ctest `gameplay.rule_vectors` and reads
`tests/fixtures/gameplay/p72_rule_vectors.json` via `DG_P72_VECTORS_PATH`.

## 2. Rule contract registry

`src/gameplay/rule_contract.h` defines `RuleContract{id, module, title, status,
native_va, implementation, evidence, remaining_unknown}` and
`rule_status_name`. `rule_contracts()` returns **49** entries with stable IDs;
`rule_contracts_json()` emits deterministic compact JSON with fixed key order
for hashing; `rule_contract_status_counts()` returns
`[native_resolved=5, data_resolved=2, partially_resolved=0, unresolved=42]`.

### Resolved entries (7)

| ID | Module | Status | Native VA | Implementation | Evidence |
| --- | --- | --- | --- | --- | --- |
| `fam.cutin.combiner` | fam | native_resolved | `0x144DCE340` | `combine_fam_trick_cutin_categories` | Direct disassembly: skips null item pointers, reads the first two non-null `CutInCategory` bytes at `item+0x154`; exactly two stored items with exactly one `None` (0) returns `None`; otherwise unsigned min/max maps to `None=0, Bottle=1, Rule=2, Card=3, BottleBottle=4, BottleRule=5, BottleCard=6, RuleRule=7, RuleCard=8, CardCard=9`. Missing second slot is 0, so a single Bottle/Rule/Card maps to 1/2/3. Corroborated by `tools/gameplay/fam_b17_probe.py`, `docs/gameplay/fam_runtime.md#22`. |
| `fam.cutin.entry_condition` | fam | native_resolved | `0x144D91840`; `0x144D61630` | `eval_fam_trick_cutin_condition` | Evaluator calls the combiner then compares against serialized `Value` (`+0x39`) with `Op` (`+0x38`) through the 64-bit comparator (`sete/setne/setl/setle/setg/setge` for ops 0..5; out-of-range returns false). Ctor `0x144D91800` defaults `Op=Equal`, `Value=None`; entry If serializes `{}`. |
| `fam.cutin.table_level_condition` | fam | native_resolved | `0x144D91720`; `0x14448D300` | `eval_fam_table_level_condition` | Signed 32-bit comparator over ops 0..5. Ctor `0x144D916e0` defaults `Op=Equal`; trailing root If serializes `Value=4` without `Op` → `table_level == 4`. Default switch case combo If serializes `Op=GreaterOrEqual`, `Value=4` → `table_level >= 4`. |
| `fam.cutin.sound_select` | fam | data_resolved | — | `select_fam_trick_cutin_sound`, `FamTrickFlow::select_sound` | `CS_Battle_FamRule_CutIn` exports 3-7, 14-17, 32: Bottle/Rule/Card → `FemmeTrick_Bottle/Rule/Card`; otherwise `table_level >= 4` → `FemmeTrick_Combo2` else `FemmeTrick_Combo1`. Unknown keys resolve to empty string. |
| `fam.cutin.sequence` | fam | data_resolved | — | `build_trick_cutin_sequence` | Script exports 36 (root order), 35 (`Wait 0.33 s`), 31 (entry If: Then `PlayFullscreenMovie`, Else switch + `PlayFamTrickCutIn`), 34/17 (switch), 33 (trailing If → `PlayFamAnim Idle_C_06_Loop` wait=false). |
| `scoring.U01` | scoring | native_resolved | `0x144D1EAC0`; `0x144E0A7B0` | `native_cumulative_xp_table`, `resolve_cumulative_xp_table` | See §3.2. |
| `scoring.U02` | scoring | native_resolved | `0x144D20150`; `0x144E0B670`; CDO `0x144D0F1C0` | `native_max_player_level`, `max_player_level`, `GrowthGauge` | See §3.2. |

### Unresolved entries (42)

| Module | IDs | Count | Current handling |
| --- | --- | --- | --- |
| fam | `fam.cutin.inputs`, `fam.deck.runtime_composition`, `fam.sequence.playback_semantics` | 3 | Caller inputs (`selected_categories`, `table_level`), empty deck template, Blueprint playback semantics remain untraced; runtime emits deterministic event sequences. |
| scoring | `scoring.U03` … `scoring.U20` | 18 | Still isolated behind `ScoringHooks` in `src/gameplay/scoring.cpp` and listed in `scoring::unresolved_mechanics()`; no guessed formula is marked resolved. |
| search | `search.U01` … `search.U21` | 21 | Still isolated behind `search::RuleHooks` in `src/gameplay/search_collection.cpp` and listed in `unresolved_mechanics()`. `search.U14` evidence now records the verified asset facts (see §4). |

Every unresolved entry carries a non-empty `remaining_unknown`; resolved entries
must keep it empty (enforced by `gameplay.rule_vectors`).

## 3. Implemented recovered rules

### 3.1 Fam trick cut-in (native + decoded script)

`FamTrickCutInRequest` now carries only:

- `selected_categories` — up to two skill items (each either a category byte or
  a null slot, matching the native combiner's pointer array),
- `table_level` — current `FamTableLevel`.

Removed from the request: `cutin_key`, `cutin_movie_branch`,
`trailing_level_predicate`. The runtime computes:

1. `computed = combine_fam_trick_cutin_categories(selected_categories)`.
2. Entry predicate `eval_fam_trick_cutin_condition(computed, default_condition)`
   with `{Equal, None}`; true selects the fullscreen movie branch
   `T_FAM_RULE_CUTIN` (chroma key, no wait), false selects the in-scene
   `DA_FamTrickCutIn` flipbook branch.
3. For the in-scene branch, sound =
   `select_fam_trick_cutin_sound(computed, table_level, ...)` using manifest
   cue names (`single_sounds`, `combo_then_sound`, `combo_else_sound`,
   `combo_threshold`).
4. Trailing predicate
   `eval_fam_table_level_condition(table_level, {Equal, 4})`; true starts
   `DA_FamAnim_Idle_C_06_Loop`.

Empty selection or `{None}` now computes `None` and is a valid request that
takes the movie branch. `fam_manifest.cpp` also validates the serialized
conditions against the rule module and `FamTrickFlow::select_sound` parses the
cut-in key instead of matching raw strings inside the flow branch.

### 3.2 Scoring U01/U02 (native `BCS_PlayerProgressSubsystem`)

**U01 — `GetCumulativeXPTable(Difficulty)` (`0x144E0A7B0`, thunk
`0x144D1EAC0`)**

- If subsystem `+0x2d8` (level data table) is null, return an empty vector.
- Loop `i = 1 .. GetMaxPlayerLevel()` (inclusive). Look up the row by decimal
  level string using helper `0x144E0B130`; a null row stops the loop.
- Column selection: Normal uses `row+0x8` (`XPToThisLevel`); Hard uses
  `row+0xc` (`XPToThisLevelHard`) when its int32 value is `>= 0`, otherwise
  falls back to `row+0x8`.
- Accumulate a running int32 prefix sum (**wrapping**, two's complement) and
  return the values. Normal max 1372, Hard max 1934 for the shipped 20-row
  table.
- Implemented as `native_cumulative_xp_table(catalog, difficulty, max_level)`
  (test/synthetic entry point) and
  `resolve_cumulative_xp_table(difficulty, max_level_override)` (subsystem-level
  default using the vendored scoring catalog). `cumulative_xp_is_hypothesis`,
  `cumulative_table_hypothesis`, `ScoringHooks::cumulative_xp_table` and the
  `cumulative_hypothesis_` member were removed.

**U02 — `GetMaxPlayerLevel()` (`0x144E0B670`, thunk `0x144D20150`)**

- `base = (subsystem+0x2d8 != null) ? level_table.row_count : 20`.
- Clamp `base = max(base, 1)`.
- Read `MaxPlayerLevelOverride` from `DA_MainGameRule` at `+0x180`; CDO
  `0x144D0F1C0` defaults it to 0. If override `>= 1`, return
  `min(base, override)`; otherwise return `base`. Values `0`, negative and
  values larger than `base` leave the table size unchanged.
- The difficulty/override `CanOverride` predicate `0x144480680` is
  `xor al, al; ret` (always false), so difficulty never changes this path.
- Implemented as `native_max_player_level(row_count, override)` and
  `max_player_level(catalog, difficulty, override)`; `player_level_for_total_xp`
  uses the same rule. `GrowthGauge` constructor and
  `set_xp_table_difficulty` accept `max_level_override` instead of a hook
  callback; `ScoringHooks::max_player_level` was removed.

## 4. Search findings and preserved boundaries

- Search `U01–U21` are owned by the search/asset tasks (`p06`/`p08`/`p41`–
  `p43`); their branches were not pushed at p72 delivery time, so no search
  formula was invented here. All 21 stay unresolved with their existing
  `RuleHooks`.
- `search.U14` was updated with verified facts, not silently resolved:
  - Native `DemoBuild` Evaluate `0x144d90f80` is a `jmp 0x144480680`
    (`xor al,al; ret`), so `DemoBuild()` is always false in the shipping
    build.
  - `T_SRS_G_NoGradient` is present in the extraction manifest as a shipped
    512×1 white `Texture2D` (`bundle[1371]`) bound to all 14 gradient slots of
    `MI_PP_SRSOutline_Search` and `MI_PP_SRSOutline`.
  - `CS_EVENT_060_00` is absent from the IoStore package catalogue; the real
    script is `CS_EVENT_060_01`; the dangling reference exists only in
    `CS_Serach_ConfirmFinishSearch` case0 gated by `DemoBuild + HasKey(KEY_GOLD)`.
  - `SearchState::demo_build` and `StoolBranch::Event060DemoGoldMissing` are
    still synthetic inputs in `search_collection` / `event_runtime` condition
    providers. The contract keeps `search.U14` unresolved with the explicit
    next step: replace them with the native constant-false predicate and drop
    the unreachable missing-script path in the search asset/branch refactor.

## 5. Deterministic vectors and fixture

Fixture: `tests/fixtures/gameplay/p72_rule_vectors.json`
(`schema: dgps4.gameplay-vectors.v1`, `fixture_id:
p72-fam-scoring-rule-contract`).

| Section | Vectors | Coverage |
| --- | ---: | --- |
| `fam_combiner` | 29 | single pairs, both orders, null slots, 3+ items, None interactions |
| `fam_compare` | 22 | int32/int64 signed comparisons ops 0..5, min/max values, invalid op 6/255 → false |
| `fam_cutin_condition` | 14 | all op/value combinations against computed trick enum |
| `fam_entry_default` | 10 | constructor default `{Equal, None}` for all 10 cut-in enum values |
| `fam_table_condition` | 11 | table level vs value for ops, negative/zero levels |
| `fam_table_default` | 7 | trailing default `{Equal, 4}` for levels 0..6 |
| `fam_sound` | 23 | singles, all 6 combo tricks at levels 0..6, None fallback |
| `scoring_xp` | 9 | shipped Normal/Hard prefix sums at max levels 0, -3, 1, 3, 5, 19, 20 |
| `scoring_override` | 7 | override 0/99/-3 full table, override 1/3/5 capped |
| `scoring_max_level` | 11 | row counts 0/1/5/20 × override 0/-3/1/3/5/20/99 |
| `scoring_xp_synthetic` | 10 | Hard negative fallback, Hard zero accepted, missing-level stop, max-level stop, int32 wrap `2147483647+2=-2147483647` |

Canonical result hashes (FNV-1a 64 over the fixed-order transcript / compact
contract JSON):

- `rule_contract.json_fnv1a64 = 0x9adbd2b8a4118031` (49 entries, 21,410 bytes)
- `transcript_fnv1a64 = 0x160b35698bc97a0a` (154 lines)
- `status_counts = [5, 2, 0, 42]`

The vector test verifies every expected value, the contract JSON schema/key
order, required resolved/unresolved statuses, non-empty evidence, non-empty
`remaining_unknown` for unresolved entries, empty `remaining_unknown` for
resolved entries, and both FNV hashes. Any drift in rules, contract text or
vector output fails ctest.

## 6. Tests and reproduction

Standalone gameplay build (dependency-free modules + vectors):

```powershell
cmake -S tests/gameplay -B build/p72-tests -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/p72-tests
ctest --test-dir build/p72-tests --output-on-failure
# 6/6 passed: gameplay.json, gameplay.loader, gameplay.rules,
# gameplay.search_collection, gameplay.scoring, gameplay.rule_vectors
```

Root host build (full runtime, Fam runtime, event runtime, scoring UI, etc.):

```powershell
cmake -S . -B build/p72-full -G Ninja -DCMAKE_BUILD_TYPE=Release
cmake --build build/p72-full
ctest --test-dir build/p72-full -R "^(dg_fam_runtime_tests|dg_fam_integration_tests|gameplay\.json|gameplay\.loader|gameplay\.rules|gameplay\.search_collection|gameplay\.search_runtime|gameplay\.scoring|gameplay\.rule_vectors|gameplay\.session_controller|gameplay\.scoring_ui|event_runtime\.conditions|event_runtime\.router|event_runtime\.vm|dg_event_runtime_tests\.all)$" --output-on-failure
# 15/15 passed
ctest --test-dir build/p72-full --output-on-failure
# 142/142 passed (full host build, 38.75 s)
```

Updated regression suites:

- `tests/gameplay/test_scoring.cpp`: 18 unresolved entries (U01/U02 removed),
  `U01`/`U02` evidence is `Confirmed` with native addresses, native
  table/level vectors including override cap (override 3 Normal `[0,30,63]`,
  override 1 `[0]`), GrowthGauge override test (`override=1`: finished update,
  no XP increment, XP 29 at level 1) and total-XP override expectations
  (`50→2`, `62→2`, `63→3`, `99999→3`).
- `tests/test_fam_sequence.cpp`: native cut-in requests (no branch/predicate
  hooks), sound matrix including `None`/unknown keys, trailing `==4` checks at
  levels 2/4/5, movie branch via `{FamTrickCategory::None}` / empty category
  list, invalid requests (missing cut-in entry/flipbook/trailing animation,
  movie request without `fullscreen_movie`, Bottle/None sound mismatches).
- `tests/test_fam_integration.cpp`: requests migrated; empty selection movie
  branch trace `cutin=None level=4 movie_branch=1 built=1 ok=1 steps=4 error=-`;
  movie-branch sound trace expects the combo path
  `cue=FemmeTrick_Combo2 resolved=1 duration_ms=1353` (from audio metadata
  1.3527083 s).

Fam manifest regeneration:

```powershell
python tools/gameplay/build_fam_runtime_manifest.py
python tools/gameplay/build_fam_runtime_manifest.py --check
# wrote analysis/gameplay/fam_runtime_manifest.json 159,957 bytes
# sha256=1e4317e8aba5b09a2948c5f8d318938cec53fc70e8b9879eb14d4fb388a19ace
# animations=72 media_sources=54 flipbooks=30 cutins=9 skill_items=19 gaps=20
```

The two cut-in runtime gap strings now state that the runtime computes the
trick and evaluates both predicates natively, and that only the untraced
caller inputs (`selected_categories`, `table_level`) remain open.

## 7. Remaining work and handoff

1. **Scoring U03–U20**: located native entry points reported by peers (not yet
   implemented here): `CalcLevelForXP 0x144E07FB0`, `GetLevelParams 0x144E0B060`,
   `GetLevelUpParamDiff 0x144E0B1C0`, `GetDifficultyPreview 0x144E0ABB0`,
   `AddBattleXP 0x144E05570`, `GetEffectiveTotalXP 0x144E0AD70`,
   `GetDifficulty 0x144E0AAD0`, `CalcDrinkDeckBonus 0x144DECDE0`,
   `CalcVictoryCoinReward 0x144DED2B0`, `IsFamOverkill 0x144DF26B0`,
   `MakeSignedNumberText 0x144E57270`. Peer CDO leads (HardModifiers seven
   floats 1.0, rule defaults `+0xe0=300, +0xe4=999, +0xe8=20, +0xec=10,
   +0xf0=5, +0xf4=10, +0xf8=99`) remain unverified locally and unresolved in
   the contract.
2. **Search U01–U21**: wait for/merge search owner branches and replace
   `RuleHooks` entries with native implementations; specifically remove the
   synthetic `demo_build` input and unreachable `CS_EVENT_060_00` branch
   (`search.U14`), and bind the shipped `T_SRS_G_NoGradient` texture on the
   rendering path.
3. **Fam inputs**: trace `PlayFamTrickCutIn` and save-data callers to supply
   `selected_categories` and `table_level` from recovered game state instead
   of test/host inputs; decode `DA_FamSkillItem_Deck` runtime composition.
4. **Blueprint playback**: decompile animation object Blueprints for
   interrupt/loop/replay priority (`fam.sequence.playback_semantics`).
5. **Runtime evidence**: execute the recovered rules inside the original
   build or a live capture to validate the contract vectors beyond static
   disassembly/script decode; PS4 console execution remains pending as for the
   rest of the host modules.
