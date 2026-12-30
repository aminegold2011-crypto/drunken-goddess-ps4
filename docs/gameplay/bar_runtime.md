# Bar runtime adapter and session hook contract (legacy r15/r16 labels)

`dg::gameplay::bar_runtime` (`src/gameplay/bar_runtime.h`, static library
`dg_bar_runtime`, alias `dg::gameplay::bar_runtime`) is the integration layer
between the x05 gameplay JSON datasets in `data/gameplay/` and the bar_rules
module in `src/gameplay/bar_rules.h` (g01 is the legacy task alias). It contains
no game formulas: every rule decision is delegated to bar_rules and every
returned event is forwarded unchanged.

## Data loading and validation

`load_bar_data(data_dir, bundle, &error)` reads exactly eight datasets:
`bar_rules.json`, `config.json`, `drinks.json`, `skill_items.json`,
`fam_rules.json`, `decks.json`, `scoring.json`, `search_mode.json`.

It validates envelope (`generator`, `schema`, `schemaVersion`, matching source
digests across all eight files), exact key sets, field types, canonical
ordering, declared counts against recomputed payload counts, cross-file
equality rules, referential integrity (drink/skill/Fam/key ids) and the g01
bridge. On failure it returns `false` with a `file: path: detail` message and
leaves the output bundle untouched. `BarDataBundle` owns a stable string pool so
all `std::string_view` fields in its `RulesCatalog` survive moves.

Three bar_rules fields are absent from x05 (they originate in b09/e08 extracts)
and are bridged from bar_rules `default_catalog()` by stable key, failing closed
if a reference has no default entry:

1. `SkillEffectRef::param / param2 / has_param` (matched by skill id + kind +
   rank + effect index + effect class).
2. `SkillItemDef::referenced_skill_items` (matched by skill id + kind).
3. `FamRuleDef::localization_missing` (matched by Fam rule id).

`catalog_matches_default(&diffs)` / `catalogs_equal(lhs, rhs, &diffs)` report a
full field-by-field comparison; the canonical datasets match g01's
`default_catalog()` with zero differences.

`BarDataBundle::characters` exposes the two validated character records from
`scoring.characters` (Fam and Player max alcohol, level-up fields, ability set
and input config), cross-checked against `config.characters`.

## Runtime adapter

`BarRuntime(bundle, hooks)` owns `BarRuntimeState`:

- `ctx` (`bar::RuleContext`): hard mode, player/Fam intoxication and maximums,
  unlocked drinks, combo flag. r15 writes session values before calls and reads
  updated values after calls.
- `active_fam_rule_id`, `fam_gauge_progress`.
- `buff_cards` (`std::vector<bar::BuffCardState>`).
- `obtained_key_items` (ids whose first grant was applied).
- `event_log` (canonical trace of all g01 events emitted through the adapter).

Every method delegates to g01, appends `result.events` to `state().event_log`
exactly once, and returns the unchanged g01 result (including `.events`).
`event_hash()` hashes `event_log` with g01's FNV-1a helper; an empty log is
`14695981039346656037`. `apply_glass(input)` composes `resolve_glass` and
`apply_intoxication` and logs resolution events before application events.
`resolve_glass` always uses the state's active rule and buff cards, ignoring
stale values the caller may have placed in `GlassResolutionInput`.

Methods that mutate owned state: `activate_fam_rule` (sets active rule and
halves `ctx.fam_intoxication` when rule 0006 applies), `advance_fam_rule_gauge`,
`apply_intoxication`, `apply_glass`, `evaluate_femme_blessing` (writes
`ctx.player_alcohol_max`), `add_buff_card`, `tick_buff_cards`,
`grant_key_item`. `select_fam_rule`, `build_turn_glasses`, `resolve_skill_use`
and `draw_random_skill` consume the caller's `bar::RandomSource`; the adapter
never owns or seeds an RNG.

## Session hook contract (v1) (legacy r15 wording; authoritative comment in `src/gameplay/bar_runtime.h`)

The authoritative contract lives above `BarRuntimeState` in
`src/gameplay/bar_runtime.h`; summary:

1. Load data once; false from `load_bar_data` is a fatal data error.
2. No hook is needed for strong/weak classification: U01 is resolved
   (`Alcohol >= 4` at `0x144df2217`), `RuleHooks` has no `classify_drink`, and
   `build_turn_glasses()` uses `drink_strength()` directly. Optional
   pass-through hooks are the 11 `ActiveBlocked` bindings:
   `fam_alcohol_percent_condition` (U02), `resolve_transform` (U03),
   `fam_activation_halve` (U04), `resolve_alcohol_delta` (U05),
   `evaluate_bust` (U06/U21), `effective_rank_thresholds` (U07), `draw_weight`
   (U08), `fam_rule_weight` (U09), `resolve_base_abv` (U10),
   `fam_rule_trigger` (U12), `sample_drinks` (U14).
3. r15 owns scene flow, input, save/load and progression; `BarRuntime` owns bar
   rule state. Copy session values into `state().ctx` before calls and read back
   ctx/state after calls.
4. r15 passes its RNG to the random methods; no RNG lives in the adapter.
5. `select_fam_rule()` is a pure query (logs events, does not change active
   rule/ctx). Call `activate_fam_rule(selection.rule_id)` to accept it.
6. Do not append returned `result.events` to `event_log` a second time; use
   `event_hash()` for replay assertions.
7. `grant_key_item()` derives `first_grant` from `obtained_key_items`; restore
   that list on load so previously granted items do not re-unlock drinks.
8. For each `resolve_skill_use(...).buff_cards_to_add` entry call
   `add_buff_card(skill_id)`; call `tick_buff_cards()` at the turn boundary
   chosen by r15.
9. No unresolved mechanic is guessed: `unresolved_id` values are limited to the
   18 unresolved ids (`U02`, `U03`, `U04`, `U05`, `U06`, `U07`, `U08`, `U09`,
   `U10`, `U12`, `U14`, `U16`, `U17`, `U18`, `U19`, `U20`, `U21`, `U24`);
   resolved ids (`U01`, `U11`, `U13`, `U15`, `U22`, `U23`) are not returned as
   `unresolved_id`. Bar-rules hook-dependent reference values are returned
   verbatim.

## Dataset fingerprints

| Dataset | SHA-256 |
| --- | --- |
| `data/gameplay/bar_rules.json` | `d2aca2308614e02492b70e1f1d53db882273270802b92a0df1170df90355061e` |
| `data/gameplay/config.json` | `6e3e8cdd3e1d62ce2f79d9c229f50eaa1f0985d52f7968623a808b4eac521019` |
| `data/gameplay/drinks.json` | `597694c3f56fd0c8ee02516890844204175fb85cfc4a7db3614a7f7418baf821` |
| `data/gameplay/skill_items.json` | `d50503484e060094f6188b1bed39f99c510de87b328f9321218a6af2e42d78b2` |
| `data/gameplay/fam_rules.json` | `8f66b12ccbd21f9230068e0db96036a62b0cdab409545e7088b668d44911e8a9` |
| `data/gameplay/decks.json` | `606a3be3e3055ca57e69fb6a9e1d865fdae2fd7d5d8bcba1ee66a96af439e30b` |
| `data/gameplay/scoring.json` | `5a9e1baaf6411134c04f265ea8d65d65920c10f5c03cc9c9211d5ab4ec9340ea` |
| `data/gameplay/search_mode.json` | `ead5c46df23b6f9ff9e9a4ef10887ec0450b598f65bf117b93b20f608e7449bd` |

## Tests

`tests/test_bar_runtime.cpp` (host target `dg_bar_runtime_tests`, CTest entry
`dg_bar_runtime_tests`, 7 tests) covers dataset loading and bridge fields,
malformed/mutated dataset rejection with strong exception guarantee, catalog
comparison, hooks/RNG/event-log discipline, bar flow (bottles, Fam selection and
activation, gauge, glass resolution, bust/Last Call, Femme's Blessing), skills,
buff cards, draw, levels and key items. Tests use only a temporary copy of the
eight JSON files for mutation cases; no game binaries are required.
`RuleHooks::classify_drink` was removed (it is not part of the 11 pass-through
hooks); hook tests instead exercise the remaining `fam_activation_halve` (U04).

Related rule/parity checks:

- `dg_bar_rules_tests` (`tests/test_bar_rules.cpp` 18 `DG_TEST` +
  `tests/test_bar_rule_vectors.cpp` 1 `DG_TEST`, 19 test cases): 159 p39
  vectors + 442 p04 vectors across 64 functions, blocker register and
  removed-hook assertions.
- p14 parity corpus (agent-26 helper branch `agent-26/help-p15`, merge
  pending): `python tools\gameplay\p15_bar_parity.py check` pins 442
  bar-rule + 46 state-machine vectors under `tools/parity/goldens/p15/`.
