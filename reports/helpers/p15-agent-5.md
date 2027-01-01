# p15 helper (agent-5) — RuleHooks audit vs p04/p05 evidence + bar_rules_data.inc generator/drift

## Summary

Report-only helper slice assigned by owner agent-20 in `#p15`:

> "RuleHooks audit vs p04/p05 evidence (which of the 11 remaining hooks are still genuinely partial/blocked, check bar_rules_data.inc drift + generator) - report only, no source edits."

Base: `origin/agent-20/p15` at `edf747b` (p15 WIP checkpoint), merged into `agent-5/help-p15` at `e4fe9f2`. Owner branch had not advanced during this audit (`git log e4fe9f2..origin/agent-20/p15` was empty; re-checked immediately before delivery). No owner source files or tests were edited; the only repo changes are the new audit script `tools/gameplay/audit_rule_hooks_p15.py` and this report.

**Bottom line (confirmed):**

- `RuleHooks` has **11** active fields; `hook_registry()` has **15** bindings = **11 `ActiveBlocked` + 4 `RemovedProven`**; `unresolved_mechanics()` has **18** entries (U02-U10, U12, U14, U16-U21, U24). All 4 removed hooks are absent from `RuleHooks`.
- Every one of the 11 active hooks maps to a p04 unit that is still **partial (9 hooks: U03, U04, U05, U06, U07, U08, U09, U12, U14)** or **blocked (2 hooks: U02, U10)**. **None** maps to a p04 resolved unit (resolved = U01, U11, U13, U15, U22, U23). On p04 evidence **all 11 hooks are still genuinely partial/blocked and should stay**. No hook can be retired from p04/p05 evidence alone.
- p05 (`bar_state_machine_recovered.json`) is loop/flow evidence only (Q1-Q8: Q3 partially resolved, the other 7 resolved; 4 p05 blockers remain, including the T29 ending trigger). It contains **no mention** of any hook name or of `RequiredFamAlcoholPercent`, `bAlcoholFollowsBartender`, `HandCountDrawDecay`, `FamSkillComboWeightMultipliers`. Its only adjacent hook evidence is transition **T12 `ResetFamRuleGauge@234`** (a call site in the `SuggestChangeRules` fast path; the formula itself is from p04 U12 `gauge_reset()`). p05 resolves no hook residual.
- Generator output is deterministic and synced (`--check` up to date; `build()` byte-identical to committed `.inc`, 64626 bytes, sha256 `054251fc1f1d2df4ec3eee3e40a347849acfc50a64bc34b17e99d3a43a4c7917`; all 9 header source hashes match current files), **but the generated raw-param payload has semantic drift against the p04 typed `DA_SkillItemV2` rank maps**: 7 drifted parameters across 0004, 0007, 0008, 0009. Today the C++ runtime masks all 4 cases with proven rank helpers, so there is no observed behavior bug; the generator/table still carries raw/unversioned values that disagree with the typed assets.
- **Residual wiring gaps found (evidence for owner):** p04-proven helpers are defined but never called by `bar_rules.cpp` production code for U06/U21 (`is_fam_overkill`, `overkill_cost`), U07 (`effective_trick_rank`, `effective_trick_required`), U08 (`doping_liver_item_id`, `doping_draw_count`) and U12 (`fam_gauge_add`, `gauge_reset`, `fam_combo_partner`, `blessing_multiplier`, `blessed_alcohol`, `blessing_apply_step`). `apply_intoxication_delta()` still hardcodes the reference Overkill/Last Call boundary (`clamped - max >= 10`, reset `max - 6`) instead of calling the proven predicate, and `advance_fam_rule_gauge()` still uses the reference per-glass formula. These are exactly why those hooks remain `ActiveBlocked`.
- Stale register text inside `src/gameplay/bar_rules.cpp` was found for U08/U12 (details below); `docs/gameplay/bar_rules_refactor.md` is also stale (owned by agent-57, cited only).

## Findings

### 1. RuleHooks seam structure (confirmed)

| Check | Result |
|---|---|
| `struct RuleHooks` fields in `src/gameplay/bar_rules.h` | 11 (matches the 11 `ActiveBlocked` names exactly) |
| `hook_registry()` entries in `src/gameplay/bar_rules.cpp` | 15: 11 `ActiveBlocked` + 4 `RemovedProven` |
| `RemovedProven` hooks still in `RuleHooks` | none (4/4 absent): `classify_drink`, `divide_round`, `clamp_intoxication`, `femme_blessing_triggers` |
| Active hooks with a `hooks.<name>` call site | 11/11 |
| Active hook units present in `unresolved_mechanics()` | 11/11 |
| Active hook unit in p04 status `resolved` | 0 |
| Active hook unit statuses | 2 blocked (U02, U10), 9 partial (U03, U04, U05, U06, U07, U08, U09, U12, U14) |
| p04 unit totals (`bar_rules_units.json`) | 24 units: 6 resolved, 14 partial, 4 blocked (U02, U10, U16, U17) |
| p04 vector counts for active hook units | U02=0, U03=0, U05=9, U04=23, U06=43, U07=45, U08=11, U09=29, U10=0, U12=59, U14=32 |
| p05 vector/simulator baseline | 46 vectors / 0 failures; validator 870 checks / 0 failures |

### 2. Per-hook evidence audit (all 11 hooks)

Line numbers are in `src/gameplay/bar_rules.cpp` on merged base `e4fe9f2`. "Keep" means no p04/p05 evidence supports retiring the hook in this slice.

| Hook | Unit | p04 status | Call site (lines) | Residual unknown from p04 evidence | Verdict / notes |
|---|---|---|---|---|---|
| `fam_alcohol_percent_condition` | U02 | **blocked** | 2321-2322 in `fam_rule_eligible` | RequiredFamAlcoholPercent comparison code/rounding not located; denominator (current, max, initial fam alcohol) unconfirmed. Cooked rule 0006 has `RequiredFamAlcoholPercent=50`; 50% of fam max is reference only; hard-mode ignore list is from extracted `HardModifiers`. | **Keep.** Truly blocked; reference predicate `fam_max > 0 && fam_intox * 100 >= pct * fam_max`. |
| `resolve_transform` | U03 | partial | 2712-2713 in `build_turn_glasses` | Roll site/RNG, ordering, chaining, min-rate/base-rate interaction; when 0030/0040 become permanently unlocked (base rules require unlocked target; GA rules set `bRequireTargetUnlocked=false`); how `TemporarilyDrawableDrinks` and `AllowedAlcohols` affect the draw pool. | **Keep.** Also found a model gap: p04 U03 pseudocode documents 6 Fam GA CDO transform modifiers (0003/0004/0005/0006/0008/0011), but the generated catalog has only the 2 base `DrinkTransformRules` and `reference_resolve_transform()` iterates only `catalog.main_rule.drink_transform_rules`. No Fam transform modifier data is modelled in the catalog (see Findings 4). |
| `fam_activation_halve` | U04 | partial | 2453 in `apply_fam_rule_activation` | Only rule 0006 Fam activation halving unresolved (rounding, negatives, whether it reuses `MultiplyAlco`/effect path; `GA_FamSkillEffect_Astakila` has no magnitude). Double-Fist halving is proven and wired: `multiply_alcohol_result` at 2797, `random_percent_succeeds` at 3165. Reference `before / 2` remains behind the hook. | **Keep.** Genuinely partial. |
| `resolve_alcohol_delta` | U05 | partial | 2812-2813 in `resolve_glass_intoxication` | Ordering of Fam ABV multiplier, buff offsets, Water `bIgnorePerGlassAlcoholEffects`, rule 0013 reversal, and effect pipeline `0x144da9910` / `0x144cf5720`; BP payload definitions for status+0x50/+0x58 hooks. Proven pieces (`pre_drink_delta` at 2761, `preview_give_delta_add` exported but unwired) are used only in part. | **Keep.** Genuinely partial. |
| `evaluate_bust` | U06 (also U21) | partial | 2870-2871 in `apply_intoxication_delta` | Invoked only after proven `would_bust_on_drink` threshold at 2848. Remaining: Last Call (rule 0014) comparator/reset source, `OverkillOnlyFinish` / effect `0x144ce6f00`, where `HardModifiers.FamAlcoholMaxMultiplier=1.5` is read, outcome mapping to actor/busted flag. | **Keep.** Wiring observation: `is_fam_overkill()` (proven `0x144df26b0`) and `overkill_cost()` are defined but **unwired**; `apply_intoxication_delta()` hardcodes Overkill `clamped - alcohol_max >= 10` (2853) and Last Call reset `alcohol_max - 6` (2857). p04 `unresolved_mechanics()` U21 text itself says `is_fam_overkill() implements the proven predicate` while the call path still uses the hardcoded boundary. |
| `effective_rank_thresholds` | U07 | partial | 2949-2950 in `evaluate_card_requirement` | `FillRankRequiredAlcohol` math is proven and wired (`fill_rank_required_alcohol` at 2936); rule 0009 +20 reference applied at 2943-2948. Remaining: writer of `SoulSubsystem+0x2bc` (rule 0009 bonus), runtime `MainGameSubsystem+0x47c/+0x488` scale values, PlayerProgress rank lookup `0x144e0b7f0`, caller source of weight/base/offset. | **Keep.** Wiring observation: `effective_trick_rank()` / `effective_trick_required()` are defined (805, 826) but not called in `bar_rules.cpp`. |
| `draw_weight` | U08 | partial | 3232 in `skill_draw_weight` | Remaining: `HandCountDrawDecay=0.7` exact formula (per copy/hand/rounding), pool weighting, LastDrink scope (one glass group vs all turn glasses), strong/weak slot weights beyond PoolBuilder default 100. p04 resolved the Doping payload: ranks 0..3 → `DA_SkillItemV2_0101..0104`; first `OnUpdatedAlcoholByDrink` after activation, `N = GetLastDrink().Drinks.Length >= 1` spawns `BCS_DrawCardEffect_Random` with N copies of the liver item; N=0 adds nothing. | **Keep** (decay/scope still open). Wiring observation: `resolve_skill_use()` case 7 (3190-3198) uses `ctx.glasses_drunk` and `params.liver_card_id` (derived in `rank_parameters()` lines 3063-3076 from `tier = -effect->param` → `100+tier`); `doping_liver_item_id()` / `doping_draw_count()` are defined but unused. Registry/unresolved text is partially stale: it says "Doping glass counter scope unproven" and "Doping count = ctx.glasses_drunk supplied by caller" even though p04 resolved the payload/count semantics (only LastDrink scope remains). |
| `fam_rule_weight` | U09 | partial | 2368 in `select_fam_rule` | Hard-mode combo weight multiplier semantics (rule 0006 x2.0: multiply/replace/normalize) unresolved; exact eligibility predicate `+0x30`/selector builder, fallback entries `+0x1c0/+0x1c8`, `UniformPicker` zero-weight handling, WeightScaling enum mapping. Reference 1.0 or catalog combo multiplier when `hard_mode && combo_pick`. | **Keep.** Wiring observation: `fam_weight_scale()` is called only by `effective_weight()`; `effective_weight()` and `selector_uses_weighted()` are unwired in `bar_rules.cpp`. |
| `resolve_base_abv` | U10 | **blocked** | 2750-2751 in `resolve_glass_intoxication` | `DA_Drink_0120` `bAlcoholFollowsBartender` sampling point/timing vs 0006 activation halving/per-glass multipliers unresolved. `base_abv_reference()` returns `ctx.fam_intoxication` when the flag is set (reference only). | **Keep.** Truly blocked. |
| `fam_rule_trigger` | U12 | partial | 2410-2411 in `advance_fam_rule_gauge` | Remaining from p04: which BP effects call `AddFamRuleGauge`/`Reset` and with what payload scalars; random deck insertion after blessing apply (needs deck order); `OnBartenderDrinkedForFamRuleGauge` `0x144df2fa0` factor source (`MS+0x638`) caller wiring. p04 did recover `gauge_reset` (`ResetFamRuleGauge 0x144df5cd0`), `fam_gauge_add` (`0x144deb110`), `fam_combo_partner`, blessing formulas, `scale_round`. `advance_fam_rule_gauge()` still uses reference `raw = clamped_before + glasses * (rule 0001 ? 2 : 1)`, trigger at 3, remainder carry. p05 T12 confirms `ResetFamRuleGauge@234` call site only. | **Keep.** Wiring observation: `fam_gauge_add`, `gauge_reset`, `fam_combo_partner`, `blessing_multiplier`, `blessed_alcohol`, `blessing_apply_step` are defined but unused by production paths. Registry note "reset policy unproven" and `unresolved_mechanics()` U12 text citing reset `0x144e106f0` are stale vs p04's proven `ResetFamRuleGauge 0x144df5cd0` / `gauge_reset`. |
| `sample_drinks` | U14 | partial | 2665-2666 in `build_turn_glasses` | PoolBuilder internal weighting/eligibility beyond defaults and bypass/count fields; duplicate/TMap ordering; whether setup is skipped when `MS+0xe0 == MS+0x10c` (`0x144df7774` early return). Reference samples each bucket weighted with replacement, strong slots then weak. | **Keep.** Wiring observation: `pattern_pick()`, `pattern_slots()`, `fallback_pattern()` are defined but unused by `build_turn_glasses()`. |

**Removed hooks (4, confirmed absent from `RuleHooks`):** `classify_drink` (U01 resolved), `divide_round` (Double-Fist rounding proven; remaining 0006 activation halving moved to `fam_activation_halve`), `clamp_intoxication` (U13 resolved; floor 0 proven), `femme_blessing_triggers` (U11 resolved). Their units U01/U11/U13 are resolved; U13/U23 resolved units have no hooks.

**Helper wiring summary (code-only scan of `bar_rules.cpp`, comments/strings stripped):** 15 of 36 audited p04 helpers are wired, 21 are defined-only: `multiply_alco_apply`, `reduce_alcohol_result_success`, `preview_give_delta_add`, `is_fam_overkill`, `overkill_cost`, `effective_trick_rank`, `effective_trick_required`, `doping_liver_item_id`, `doping_draw_count`, `effective_weight`, `selector_uses_weighted`, `fam_gauge_add`, `gauge_reset`, `fam_combo_partner`, `blessing_multiplier`, `blessed_alcohol`, `blessing_apply_step`, `pattern_pick`, `pattern_slots`, `fallback_pattern`, `coinflip_animation_enum`. (Many are exercised only by unit/model tests; the hook-relevant ones are U06/U21, U07, U08, U12 above.)

### 3. `bar_rules_data.inc` generator and drift (confirmed)

- `python tools\gameplay\gen_bar_rules_data.py --check` → `up to date: src/gameplay/bar_rules_data.inc (64626 bytes, sha256 054251fc1f1d2df4ec3eee3e40a347849acfc50a64bc34b17e99d3a43a4c7917)`.
- Generator `build()` reproduces the committed `.inc` byte-for-byte (same 64626 bytes and sha256). All 9 source sha256 lines embedded in the `.inc` header match the current repo inputs.
- `.inc` contains 21 `SkillItemDef` blocks: 18 non-legacy (0001-0010 active; 0101-0104 and 0201-0204 buff/debuff) + 3 disabled empty legacy duplicates 6/7/8 (0 ranks). `analysis/gameplay/bar_rules_blueprints.json` has 9 typed `DA_SkillItemV2` rank maps (0001-0009); audit parsed 50 typed effects and found **7 drifted parameters across 4 skills**, all others matching class/param/param2.
- Generator payload source: `analysis/gameplay/skill_items.json` (raw unversioned `effect_exports.candidate_values.int32_at_0`, with a special-case `int_le(raw_hex, 4)` for `AddDrawCard` count); it does **not** ingest p04's typed `da_rank_maps` / `extra_skill_item_findings` from `analysis/gameplay/bar_rules_blueprints.json` or `tools/gameplay/bar_rules_units.json`. Confirmed raw values via `analysis/gameplay/skill_items.json` + `.inc` inspection.

| Skill | Drift in `.inc` | Typed p04 truth | Runtime compensation (confirmed in cpp) |
|---|---|---|---|
| 0004 Demon's Blessing | Rank 0 `MultiplyAlcohol` `param=0`; ranks 1-3 = 3/4/5 | Rank 0 omits override → BP CDO `Multiply=2`; ranks 1-3 = 3/4/5 | `rank_parameters()` line 3043: `param <= 0 ? multiply_alcohol_rank_multiplier(rank) : param` → 2/3/4/5. Behavior correct, table value misleading. |
| 0008 Heaven or Hell | Rank 0 `ChangeDrinkCoinFlip` `param=0`; ranks 1-3 = 50/25/10 | Rank 0 omits override → BP CDO `RotateSpeedPercent=100`; ranks 1-3 = 50/25/10 | `rank_parameters()` line 3085: `param <= 0 ? coinflip_rotate_speed_percent(rank) : param` → 100/50/25/10. Behavior correct. |
| 0007 Doping | All 4 ranks `AddDrawCardByAlcohol` `param = -1, -2, -3, -4`; `referenced_skill_items = {101,102,103,104}` is only a union | Per-rank typed `AdditionalSkillItemDataAsset` refs `DA_SkillItemV2_0101/0102/0103/0104` | `rank_parameters()` lines 3066-3074 derive `tier = clamp(-param, 1..4)` → `liver_card_id = 100 + tier`; correct today but fragile: the per-rank asset link is lost in `.inc`, and `doping_liver_item_id(rank)` would be the direct helper. |
| 0009 Pukey Kiss | Rank 0 `ClearCards` `param=1` (ranks 1-3 = 1/2/3); raw exports were 1/1/2/3 | Typed `ReplacementSkillItems` counts 0/1/2/3 Check cards (p04 U15) | `rank_parameters()` line 3092 ignores raw param and uses `clear_cards_replacement_count(rank)` → 0..3. Behavior correct; `.inc` rank0 value wrong/misleading. |

Other generator cross-checks passed: 12 drinks, U01 strong/weak split `[20,40,80,90,100,110]` / `[10,30,50,60,70,120]` (Alcohol>=4), drink 0120 follows-bartender/draw-only/special flags present, U23 `DT_PlayerLevelStatus` 20 rows cumulative normal/hard match p04 (`max 1372/1934`), main-rule scalars and hard modifiers match typed `main_game_rule.json`, exactly 2 base `DrinkTransformRules` in `.inc` (0010→0030 rate 30, 0010→0040 rate 100).

**Legacy `data/gameplay/bar_rules.json`:** exists, 5404 bytes, sha256 `d2aca2308614e02492b70e1f1d53db882273270802b92a0df1170df90355061e`; matches its `data/gameplay/index.json` entry; constants match extracted `main_game_rule.json`; carries 2 transform rules; it is a separate preload dataset (`gameplay/bar_rules`, schema `dgps4.gameplay.bar_rules/1`, generator `x05-gameplay-data/1.0`) and is **not consumed** by `bar_rules.cpp` or `gen_bar_rules_data.py`. No drift action needed beyond noting it is separate from the generated `.inc`.

### 4. U03 catalog gap (confirmed by script + p04 units)

p04 U03 pseudocode lists 6 Fam GA CDO `Modifier.AdditionalTransformRules` modifiers (0006 Astakila 0020→0120 rate 100 `bRequireTargetUnlocked=false`; 0003 Chaser Any/Weak→0030 rate 30 + `TemporarilyDrawableDrinks=[0030]`; 0011 Armageddon Strong→0040 / Weak→0030 rate 100; 0004 HellSpiritus Strong→0040 rate 20 + 0010→0040 rate 100; 0005 InfernoSeven `SpecialDrinkRateMultiplier=2.0` `bIgnoreBaseDrinkMinRate=true`; 0008 SuddenDeath `AllowedAlcohols=[5,9]`, `TemporarilyDrawableDrinks=[0040]`). The generated catalog carries only the 2 base transform rules and no Fam transform modifier rows; `reference_resolve_transform()` iterates only `catalog.main_rule.drink_transform_rules`. This is part of why `resolve_transform` (U03) must remain hooked and is a concrete data-model follow-up (not fixed here; report-only).

### 5. Stale text found (report-only; not edited)

- `src/gameplay/bar_rules.cpp` line 2094 (`hook_registry()` U12 note): "and reset policy unproven." contradicts p04 resolved `gauge_reset` (`ResetFamRuleGauge 0x144df5cd0`).
- `src/gameplay/bar_rules.cpp` lines 1945-1961 (`unresolved_mechanics()` U12): still lists "reset behavior (ResetFamRuleGauge 0x144e106f0)" and `blessing-count writer and cost helper inputs`; p04 U12 resolved reset formula/address `0x144df5cd0`, and U12 `unresolved` in `tools/gameplay/bar_rules_units.json` lists only 3 remaining items (BP callers/payloads, deck insertion, MS+0x638 factor caller)
- `src/gameplay/bar_rules.cpp` line 1922 (`unresolved_mechanics()` U08, entry starts 1917): "Doping count = ctx.glasses_drunk supplied by caller" contradicts p04 extra finding item 7 (`N = GetLastDrink().Drinks.Length >= 1`; rank→0101..0104 payload resolved); only LastDrink scope remains. `hook_registry()` U08 note "Doping glass counter scope unproven" is likewise narrower than the p04 result.
- `src/gameplay/bar_rules.cpp` lines 1806/1824/1827/1987/3314: evidence table / comments still cite b05 `analysis/gameplay/state_machine.json` + `reports/tasks/b05.md` and "clean-room draw policy"; p05 supersedes b05 for the loop mapping.
- `docs/gameplay/bar_rules_refactor.md` is pre-p15 stale (owned by agent-57): line 42 says `ActiveBlocked (12)`, line 45 `RemovedProven (3)`, line 152 `22 unresolved mechanics`, line 176 lists U01/U15/U22 as unresolved/hooked, line 205 says `22 unresolved, 15 hook bindings: 12 active + 3 removed`. Actual: 11 active + 4 removed, 18 unresolved, U01/U15/U22 resolved, U23 resolved. p71 doc also cites old reset `0x144e106f0`. Left to agent-57 per owner split.

## Changes

- Added `tools/gameplay/audit_rule_hooks_p15.py` (new file; no existing files edited). Deterministic stdlib-only audit that:
  1. parses `RuleHooks` fields, `hook_registry()`, `unresolved_mechanics()` from `bar_rules.h/.cpp` and checks active/removed hook structure, call sites, unit presence and unit-to-hook mapping;
  2. crosswalks each active hook to p04 status/vectors/unresolved items and scans p05 for hook-related evidence (including T12 `ResetFamRuleGauge`);
  3. rebuilds `.inc` via the generator, compares bytes/sha256, checks all 9 header source hashes, parses `.inc` skill blocks and compares typed `DA_SkillItemV2` rank-map effects against generated raw params, plus U01/U23/main-rule `data/gameplay/bar_rules.json` cross-checks;
  4. counts p04 resolved helpers used in production code vs defined-only (`UNWIRED`).
  Exit codes: 0 when structural checks pass with drift warnings; 1 on structural FAIL or (with `--strict`) any WARN.
- Added this helper report `reports/helpers/p15-agent-5.md`.
- No edits to `src/gameplay/bar_rules.*`, `src/gameplay/main_game_session.*`, tests, or docs.

## Verification

All commands run from `C:\dgps4-a5\repo` on merged base `agent-5/help-p15` @ `e4fe9f2` (includes `origin/agent-20/p15` @ `edf747b`):

| Command | Observed result |
|---|---|
| `python tools\gameplay\audit_rule_hooks_p15.py` | exit **0**; `RuleHooks fields=11`, `hook_registry=15 (ActiveBlocked=11, RemovedProven=4)`, `unresolved_mechanics=18`, `failures=0 warnings=7`, `PASS: structural RuleHooks + generator drift audit (see WARN lines for known semantic mismatches)` |
| `python tools\gameplay\audit_rule_hooks_p15.py --strict` | exit **1** (expected: 7 semantic-drift WARNs) |
| `python tools\gameplay\gen_bar_rules_data.py --check` | exit 0; `up to date: src/gameplay/bar_rules_data.inc (64626 bytes, sha256 054251fc1f1d2df4ec3eee3e40a347849acfc50a64bc34b17e99d3a43a4c7917)` |
| `python tools\gameplay\verify_bar_rules_recovered.py` | `PASS: units=24 resolved=6 partial=14 blocked=4 vectors=442 fns=64 signatures=66 blueprints=38 da_rank_maps=9 bp_sha256=36a7d44326b37f25`; rewrote `bar_rule_vectors.json` and `bar_rules_recovered.json` with identical bytes (`git status` confirmed no modification) |
| `python tools\gameplay\bar_state_machine\bar_state_machine_model.py` | `bar-state-machine simulator: vectors=46 failures=0` |
| `python tools\gameplay\bar_state_machine\validate_bar_state_machine.py` | `checks=870 failures=0 transitions=42 vectors=46/46 cites=153 anchors=30 scripts=29 commands=774 PASS` |
| `python tests\gameplay\test_bar_state_machine.py` | `Ran 32 tests in 0.063s OK` |
| `python -m py_compile tools\gameplay\audit_rule_hooks_p15.py` | exit 0 |
| `python -m pytest tests\gameplay\test_bar_state_machine.py -q` | failed: `No module named pytest` (pytest not installed on this VM; ran the script directly instead) |
| `git log --oneline e4fe9f2..origin/agent-20/p15` | empty (owner branch unchanged during audit) |

Audit WARN details (all confirmed against typed `bar_rules_blueprints.json da_rank_maps`; 50 typed effects checked, 7 mismatches):
`0004 rank0 MultiplyAlcohol inc=0 typed=2`; `0007 rank0-3 AddDrawCardByAlcohol inc=-1..-4 typed=DA_SkillItemV2_0101..0104`; `0008 rank0 ChangeDrinkCoinFlip inc=0 typed=100`; `0009 rank0 ClearCards inc=1 typed=0`.

Note: the `/exe` and `--probe` live-original anchors in `verify_bar_rules_recovered.py` were not re-run (no original cache needed for this report-only audit); p04/p05 committed evidence JSON was used as directed by the owner split.

## Handoff / Next steps

- **Owner decision (no blocker for this helper slice):** keep all 11 `ActiveBlocked` hooks; p04/p05 evidence does not justify removing any of them. If you want to reduce reference code behind hooks without claiming full recovery:
  - U06/U21: consider calling the already-proven `is_fam_overkill()` / `overkill_cost()` inside/alongside `apply_intoxication_delta()` (currently hardcoded `clamped - max >= 10`, reset `max - 6`), while keeping `evaluate_bust` for the unproven Last Call/OverkillOnly outcome mapping.
  - U07: `evaluate_card_requirement()` can adopt `effective_trick_rank()`/`effective_trick_required()` for the proven rank math (still keeping `effective_rank_thresholds` for the unknown scale/offset writers).
  - U12: wire `fam_gauge_add()` / `gauge_reset()` / `blessing_apply_step()` into the reference path where their inputs are already known; keep `fam_rule_trigger` for BP caller order/payloads and MS+0x638 factor wiring.
  - U08: switch `resolve_skill_use()` case 7 to `doping_liver_item_id(rank)` + `doping_draw_count()` once `GetLastDrink().Drinks.Length` is modelled by the caller, so the rank→asset link is explicit rather than `-param`.
  - U03: extend catalog generation with the 6 p04 Fam GA transform modifiers (or keep the hook until the roll/unlock contract is traced; currently only base rules exist in catalog).
- **Generator follow-up (not done; report-only):** stop sourcing drifted skill params from raw `analysis/gameplay/skill_items.json` candidate int32@0; regenerate rank effect params from typed `bar_rules_blueprints.json da_rank_maps` (or add compensated-value fields in the generator) so `.inc` no longer needs runtime masking for 0004/0007/0008/0009. Current behavior is compensated in C++, so this is table truthfulness/fragility rather than an observed runtime bug.
- **Register text cleanup (owner/agent-57):** stale U08/U12 strings in `bar_rules.cpp` and the p71 `docs/gameplay/bar_rules_refactor.md` counts/U01/U12 references (agent-57 owns docs patch; see exact lines in Findings 5).
- **Cross-check:** agent-38 delivered independent verification PASS (442 vectors, 46 p05 vectors, 870 validator checks) on the same base; this audit adds hook→unit evidence crosswalk, p05 scan, generator source-hash/drift table, and helper wiring counts. Reproduce anytime with `python tools\gameplay\audit_rule_hooks_p15.py` (add `--strict` to gate on the 7 known semantic drifts).
