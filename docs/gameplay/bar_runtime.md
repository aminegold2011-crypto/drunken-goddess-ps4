# Bar runtime adapter and r15 hook contract (r16)

`dg::gameplay::bar_runtime` (`src/gameplay/bar_runtime.h`, static library
`dg_bar_runtime`, alias `dg::gameplay::bar_runtime`) is the integration layer
between the x05 gameplay JSON datasets in `data/gameplay/` and the g01 rule
module in `src/gameplay/bar_rules.h`. It contains no game formulas: every rule
decision is delegated to g01 and every returned event is forwarded unchanged.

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

Three g01 fields are absent from x05 (they originate in b09/e08 extracts) and
are bridged from g01 `default_catalog()` by stable key, failing closed if a
reference has no default entry:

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

## r15 contract (v1)

The authoritative contract lives above `BarRuntimeState` in
`src/gameplay/bar_runtime.h`; summary:

1. Load data once; false from `load_bar_data` is a fatal data error.
2. Provide `hooks.classify_drink` before `build_turn_glasses()`. Without it g01
   returns `ok=false, unresolved_id="U01"` unchanged. Hooks U02..U14 are
   optional pass-throughs.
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
9. No unresolved mechanic is guessed: `unresolved_id` values (U01..U24) and
   g01 hook-dependent reference values are returned verbatim.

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
