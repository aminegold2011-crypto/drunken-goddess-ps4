# Host bar rules refactor (p71; p04-integrated status)

Host-side bar/drink/skill rules for the wave-5 faithful port, covering
`src/gameplay/bar_rules.{h,cpp}` and its runtime adapters. Status at `edf747b`
(p04 integrated): **18 unresolved mechanics** (U02, U03, U04, U05, U06, U07,
U08, U09, U10, U12, U14, U16, U17, U18, U19, U20, U21, U24) and **6 resolved**
(U01, U11, U13, U15, U22, U23). `RuleHooks` retains 11 `ActiveBlocked`
bindings; 4 historical hooks were removed as `RemovedProven`. Every proven
formula is a free function with a shipping-exe/Blueprint citation, a named
evidence key, and vector tests; every remaining unknown is listed in
`unresolved_mechanics()` + `hook_registry()`.

## Sources and verification chain

- Original shipping executable disassembly published by p39 (agent-9),
  branch `agent-9/p39` commit `f58d43e` (`f58d43e4339d9383c0199fa5023622de81e09c36`):
  - `analysis/rev/bar_rules_functions.json` (U01-U24 functions, offsets,
    pseudocode, unresolved items, next probes)
  - `analysis/rev/bar_rules_vectors.json` (schema
    `dgps4.rev.bar_rules_vectors/1`, 159 cases, `exe_sha256`
    `9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082`)
  - `tools/rev/check_bar_rules_vectors.py` (159/159 vectors PASS)
  - `docs/rev/bar_rules_dossier.md`
- Typed extracted asset data under `analysis/gameplay/extracted/data/`
  (`drinks.json`, `skill_items.json`, `fam_skills.json`,
  `main_game_rule.json`, `key_items.json`, `deck_templates.json`,
  `tables/DT_PlayerLevelStatus.json`) and localized text under
  `analysis/gameplay/extracted/text/`.
- p04 recovered rules and vectors (agent-3, branch `agent-3/p04`):
  `analysis/gameplay/bar_rules_recovered.json` (112,216 B, sha256
  `8019f1124a2e1c5cb1165f2bad913bdc174a11a91af0f3a8c08d647e3b1beb39`;
  24 units = 6 resolved, 14 partial, 4 blocked) and
  `analysis/gameplay/bar_rule_vectors.json` (119,659 B, sha256
  `35c0c9b18b29d355dc94f8d65fa897aa6f91c22598fd3a09b342ade4995673f8`;
  442 vectors = 159 p39 base + 283 p04 extension), 64 model functions,
  66 exe signatures, 38 Blueprints, 9 `DA_SkillItemV2` rank maps.
  Checked by `python tools\gameplay\verify_bar_rules_recovered.py --check`.
- p05 recovered loop state machine (agent-16, task p05):
  `analysis/gameplay/bar_state_machine_recovered.json` (328,429 B, sha256
  `1608043810dbb0e3f57109af3b8605732d6ca0bdf855444eea49287619e34649`;
  22 states, 42 transitions, Q1-Q8, 46 trace vectors, 870 validator checks).
  Dossier: [`docs/gameplay/bar_state_machine_recovered.md`](bar_state_machine_recovered.md).
- Delivered evidence integrated at `edf747b`: p39 (native base) and p04
  (`bar_rules_recovered.json`, 442 vectors) drive this module; p05
  (`bar_state_machine_recovered.json`) supersedes the legacy b05/b16 loop
  labels in `session_controller.md` / `state_machine.md`. The p14 parity
  corpus (agent-26 helper branch `agent-26/help-p15`:
  `tools/gameplay/p15_bar_parity.py` + `tools/parity/goldens/p15/`, merge
  pending) pins the p04/p05 vectors. Chat-only address notes remain
  non-authoritative.

The C++ test `bar_rules_p39_vectors_v001_v159` in `tests/test_bar_rules.cpp`
hardcodes all 159 published input/output expectations (no runtime dependency on
the p39 branch), and the implementation in `bar_rules.cpp` was cross-checked
line-by-line against the p39 reference checker. `bar_rules_p04_vector_parity`
in `tests/test_bar_rule_vectors.cpp` executes the 442 committed p04 vectors
against the C++ model functions.

## Hook model

`RuleHooks` (in `src/gameplay/bar_rules.h`) is the narrow seam that remains for
unproven behavior. `hook_registry()` classifies every member:

- `ActiveBlocked` (11): still consulted at runtime because the full original
  behavior is not decoded. The binding names the owning `U` id and an evidence
  key that must be in that mechanic's `rule_ids`.
- `RemovedProven` (4): historical clean-room hooks removed from `RuleHooks`;
  the binding records the confirmed evidence key and the free function(s) that
  replaced them.

`unresolved_mechanics()` holds the blocker register: 18 entries (U02-U10, U12,
U14, U16-U21, U24). U01, U11, U13, U15, U22 and U23 are resolved and removed
from the register.

### Removed hooks (4)

| Removed hook | Evidence key | Replaced by | Native evidence |
|---|---|---|---|
| `classify_drink` | `DRINK-CLASSIFY` | `drink_strength()`, `build_turn_glasses()`, `reference_resolve_transform()` | `InitDrinkDeckOption 0x144df1ff0`, predicate `0x144df2217` (`cmp dword [drink+0x4c],4; setge`); 12 drinks split 6 strong / 6 weak (p04 U01, 14 vectors) |
| `divide_round` | `MULTIPLY-ALCO-EFFECT` | `multiply_alcohol_result()`, `random_percent_succeeds()` | `BP_DrinkResultEffect_MultiplyAlco` (`FTrunc(alcohol*0.5)` for `alcohol>0`, unchanged otherwise); `BP_SkillEffect_ReduceAlcoholResultRandom` roll 1..100, `RandomPercent >= roll` |
| `clamp_intoxication` | `DRINKER-SET-CURRENT` | `clamp_intoxication()` | `SetCurrentAlcohol` tail `0x144dab010` (`edx>0 ? edx : 0`, `cmovg`); effect apply `0x144da9910` (`cmovs`) |
| `femme_blessing_triggers` | `FEMME-TRIGGER` | `femme_trigger()`, `femme_blessing_record_update()`, `femme_bust()`, `femme_max_down()` | `BCS_FamSkillAbility_PlayerMaxDownUnlessStronger` `0x144dd55f0` (wrappers `0x144dd5090` / `0x144dd50a0`); `AddMaxDownAndSetPlayerMax` `0x144deb260` |

`femme_blessing_triggers` was the U11 hook. The proven comparator is
`playerAcc <= famAcc` (tie and zero-zero inclusive), accumulated per epoch
(`MainGameSubsystem+0x37c`) with latency flags and a once-per-epoch latch
(`+0x50a`). `evaluate_femme_blessing()` now calls `femme_trigger()` and
`femme_max_down(max, 0, 10)` directly; the stateful epoch/latch path is
available through `femme_blessing_record_update()`.

## Proven functions and rule -> evidence map

All formulas below are transcribed from shipping-exe/Blueprint evidence in
p39 (`bar_rules_functions.json`, 159 base vectors V001-V159) and p04
(`bar_rules_recovered.json`, 442 vectors total across 64 functions), unless
noted; p04 vectors W001-W283 extend the base set.

### Drinker core (U05/U06/U13)

| Function | Evidence key | Native VA | Proven behavior | Vectors |
|---|---|---|---|---|
| `can_drink(cur, max)` | `DRINKER-CANDRINK` | `0x144cf6d30` | `cur < max` | V001-V004 |
| `would_bust_on_drink(cur, delta, max)` | `DRINKER-WOULD-BUST` | `0x144cfb360 -> 0x144dab4b0` | `max(0, cur+delta) >= max` | V023-V028 |
| `is_bustable(cur, max)` | `DRINKER-IS-BUSTABLE` | `0x144cf8d00` | `cur > max` (strict) | V005-V008 |
| `is_busted(flag)` | `DRINKER-BUST-FLAG` | `0x144cf8d30` | `byte[+0x120] != 0` | V009-V010 |
| `alcohol_overflow(cur, max)` | `DRINKER-OVERFLOW` | `0x144cf7770 -> 0x144daa4d0` | `max(0, cur-max)` | V011-V015 |
| `alcohol_percent(cur, max)` | `DRINKER-PERCENT` | `0x144cf77a0 -> 0x144daa4f0` | `max<=0 ? 0 : min(float(cur)/float(max), 1.0f)` | V016-V022 |
| `pre_drink_delta(alcohol, mult)` | `DRINKER-DRINK-CORE` | `0x144da9b50`, `0x144daa870` | `trunc(float32(alcohol)*float32(mult or 1.0f))` clamped `[-99, 99]` | V029-V037 |
| `hydrate_current(cur, delta)` | `DRINKER-DRINK-CORE` / `DRINKER-SET-CURRENT` | `0x144dab010`, `0x144da9700`, `0x144cfa750` | `max(0, cur+delta)` (no upper clamp) | V045-V048 |
| `preview_give_delta_add(base, bonuses)` | `DRINKER-DRINK-CORE` | `0x144daa870` | 32-bit add of `GiveDeltaAlcohol` effect `+0x70` values | V049-V052 |
| `drink_apply(cur, max, delta, bust_skip)` | `DRINKER-DRINK-CORE` / `DRINKER-BUST-FLAG` | `0x144da9b50` | hydrate; percent; state `>0.6f->2`, `>0.2f->1`, else `0`; `busted = !(bust_skip \|\| new < max)`; `ok = !busted` | V038-V044 |
| `clamp_intoxication(value)` | `DRINKER-SET-CURRENT` | `0x144dab010`, `0x144da9910` | `max(0, value)` | (in `apply_intoxication_delta`) |
| `multiply_alcohol_result(alcohol, mult)` | `MULTIPLY-ALCO-EFFECT` | `BP_DrinkResultEffect_MultiplyAlco` | `alcohol>0 ? trunc(alcohol*mult) : alcohol` | unit tests in `bar_rules_proven_drinker_vectors` |
| `random_percent_succeeds(percent, rng)` | `MULTIPLY-ALCO-EFFECT` | `BP_SkillEffect_ReduceAlcoholResultRandom` | roll in 1..100, `percent >= roll` | unit tests in `bar_rules_proven_drinker_vectors` |

Wiring: `apply_intoxication_delta()` already used the proven floor clamp and
bust threshold (`new >= max`, equivalent to `would_bust_on_drink`).
`resolve_glass_intoxication()` now computes its entry delta with
`pre_drink_delta(base, glass_multiplier)` before the Fam ABV multiplier. The
ordering of the Fam multiplier, buff offsets, Water
`bIgnorePerGlassAlcoholEffects`, rule 0013 reversal and halving remains a
reference pipeline isolated by `RuleHooks::resolve_alcohol_delta` (U05).

### Skill rank math (U07)

| Function | Evidence key | Native VA | Proven behavior | Vectors |
|---|---|---|---|---|
| `fill_rank_required_alcohol(list, mode, required, is_pct, max)` | `SKILL-RANK-MATH` | `0x144dcfc10` | 4-entry out array. Empty list: constant `RequiredAlcohol` (percentage: `max>0 ? ceil-like scale_bias_half(float(max)*0.02f*float(v)) : 0`). Non-empty: `arr[min(n-1,i)]`, `+max` for `OffsetFromAlcoholMax` (or 0 if `max<=0`), clamp `>=0`, prefix max. | V068-V082 |
| `rank_requirement_need(base, w, req, offset)` | `SKILL-RANK-MATH` | `0x144dce5f0` / `0x144dce860` / `0x144dce9d0` | `base - (cvtss2si_rne(-0.5f - float32(req)*float32(w+w)) >> 1)`; if `offset!=0`, add and clamp `>=0` | V083-V098 (indirect) |
| `effective_trick_rank(baseRank, cur, req, w, base, offset)` | `SKILL-RANK-MATH` | `0x144dce5f0` | `k = clamp(baseRank,0,3)..1`, first `cur >= need(k)` else 0 | V083-V090 |
| `effective_trick_required(eff, req, w, base, offset)` | `SKILL-RANK-MATH` | `0x144dce860` | `need(clamp(eff,0,3))` | V091-V098 |

Wiring: `evaluate_card_requirement()` now fills the threshold vector with
`fill_rank_required_alcohol(..., is_percentage=false, alcohol_max)` and takes
`min(ranks.size(), 4)` entries. All 21 typed skills have 1-4 ranks (buff/debuff
cards have 1 rank and no alcohol fields; legacy 0006-0008 have 0 ranks).
`bRequiredAlcoholIsPercentage` is absent from every typed skill asset, so the
native default `false` is used (p39 U07 data fact). The rule 0009 "+20 to
Active skills" step remains reference policy (writer of `SoulSubsystem+0x2bc`
is unproven); `RuleHooks::effective_rank_thresholds` still receives the four
filled values for replacement.

### Fam gauge, blessing, combo and cost (U12)

| Function | Evidence key | Native VA | Proven behavior | Vectors |
|---|---|---|---|---|
| `fam_gauge_max(present, item_max)` | `FAM-GAUGE-NATIVE` | `0x144df1660`, `0x144deb110` | `present ? max(item_max, 1) : 3` | V111-V115 |
| `fam_gauge_add(gauge, overflow, delta, max)` | `FAM-GAUGE-NATIVE` | `0x144deb110` | `delta<=0` no-op; `total = gauge+overflow+delta`; `overflow'=clamp(total-max, 0, INT_MAX)`; `gauge'=clamp(min(total,max), 0, max)` | V116-V124 |
| `fam_combo_partner(a, b)` | `FAM-GAUGE-NATIVE` | `0x144deb9f0` | `a==0 ? 0 : (b!=0 && b!=a ? b : 0)` | V136-V139 |
| `blessing_multiplier(applied)` | `BLESSING-FORMULA` | `0x144cf78f0` | `1 << clamp(applied, 0, 16)` | V053-V058 |
| `blessed_alcohol(alcohol, count, applied)` | `BLESSING-FORMULA` | `0x144df0bb0` | `shift=clamp(min(count,16)-applied, 0, 16)`; 32-bit `alcohol << shift` | V059-V067 |
| `round_scaled_cost(value, a, b)` | `COST-ROUND` | `0x144decd20` | invalid/null/negative factors -> 1.0; round-to-nearest-even `(a*value)*b`; clamp `[0, INT32_MAX]` | V099-V110 |

Wiring: `advance_fam_rule_gauge()` uses `fam_gauge_max(false, 0)` for the
default threshold 3. The per-glass step, rule 0001 doubling call site,
turn-level remainder carry and reset remain reference policy isolated by
`RuleHooks::fam_rule_trigger` (U12). The proven helpers are exported and
tested; full call-site wiring waits on U12 (`AddFamRuleGauge` callers,
`ResetFamRuleGauge`, blessing-count writer, cost helper inputs).

### Fam Overkill (U21) and Femme's Blessing (U11/U20)

| Function | Evidence key | Native VA | Proven behavior | Vectors/tests |
|---|---|---|---|---|
| `is_fam_overkill(overflow, famStatus, target, targetStatus, targetBusted, itemPresent, itemThreshold)` | `FAM-OVERKILL` | `0x144df26b0` | `threshold = itemPresent ? max(itemThreshold,1) : 10`; true iff statuses present, `overflow >= threshold`, target not busted | V125-V135 |
| `femme_trigger(playerAcc, famAcc)` | `FEMME-TRIGGER` | `0x144dd55f0` | `playerAcc <= famAcc` (tie/zero inclusive) | V140-V145 |
| `femme_bust(mode, triggered, statusPresent, alreadyBusted, cur, max)` | `FEMME-TRIGGER` | `0x144dd55f0` | `mode==0 && triggered && statusPresent && !alreadyBusted && cur>=max` | V146-V152 |
| `femme_max_down(baseMax, cumulative, amount)` | `FEMME-TRIGGER` | `0x144deb260` | `amount<=0` unchanged; `cum'=min(INT_MAX, cum+amount)`; `max(0, baseMax-cum')` | V153-V159 |
| `femme_blessing_record_update(state, epoch, mode, amount)` | `FEMME-TRIGGER` | `0x144dd55f0` | epoch reset; once-per-epoch latch; mode 1 player acc `+0x500`, mode 0 fam acc `+0x504`, saturating int32; both flags then latch and compare | `bar_rules_femme_state_machine` |

`evaluate_femme_blessing()` now uses the proven comparator and max-down
formula; it no longer consults any hook. U11 is resolved and removed from the
register. U20 remains for the unproven pieces: base max function
`0x144e0a180`, the rule 0017 ability `+0x4e8` amount value (10 currently taken
from localization) and max restore/reset callers.

### Resolved drink classification, rank payloads and levels (U01/U15/U22/U23)

| Unit | Proven behavior | Evidence | Vectors |
|---|---|---|---:|
| U01 | strong iff `Alcohol >= 4`; `drink_strength()` | `InitDrinkDeckOption 0x144df1ff0`, predicate `0x144df2217` | 14 |
| U15 | ClearCards rank 0..3 = 0/1/2/3 Check (`DA_SkillItemV2_0001`) copies | `BP_SkillEffect_ClearCards_C` Kismet + localization | 6 |
| U22 | 0004 ranks 0..3 = 2/3/4/5 (rank0 CDO 2); 0008 = 100/50/25/10 (rank0 CDO 100) | typed rank maps + Kismet | 18 |
| U23 | `CalcLevelForXP 0x144e07fb0`, cumulative thresholds from 20-row `DT_PlayerLevelStatus` | native + typed table | 26 |

`classify_drink` no longer exists in `RuleHooks` and `build_turn_glasses()`
uses the recovered `drink_strength()` directly (U01). U15/U22 typed rank
defaults are emitted by `tools/gameplay/gen_bar_rules_data.py` and checked by
the typed-data test `tests/gameplay/test_bar_rules_data_typed.py` (agent-21
helper branch `agent-21/help-p15`) and the generated include drift check
(`python tools\gameplay\gen_bar_rules_data.py --check`).

## Remaining blocker register (18 unresolved mechanics)

Every entry below is present in `unresolved_mechanics()` with evidence links;
the `p04 status` column reflects `analysis/gameplay/bar_rules_recovered.json`
(4 blocked, 14 partial). The next probe is recorded there and summarized here.

| U | p04 status | Blocker | Active hook(s) | Reference policy still in code | Next probe |
|---|---|---|---|---|---|
| U02 | blocked | `RequiredFamAlcoholPercent=50` predicate | `fam_alcohol_percent_condition` | `fam_intox * 100 >= pct * fam_max` | Comparison/rounding code not located; find the `RequiredFamAlcoholPercent` consumer (Fam selection/activation, e.g. `SelectRandomFamSkillItem 0x144df6270` / `ApplyFamSkill` chain) and confirm which alcohol value is compared |
| U03 | partial | Transform RNG protocol, chaining, target unlock source | `resolve_transform` | catalog order, roll<rate, first wins, no chaining, target unlocked | Roll site/RNG/order and min-rate/base-rate interaction; disassemble the consumer of `DrinkTransformRules`/`Modifier` and the unlock-drink writer |
| U04 | partial | Fam 0006 activation halving (Double-Fist roll/multiply is proven: `ReduceAlcoholResultRandom`, `BP_DrinkResultEffect_MultiplyAlco`) | `fam_activation_halve` | `before / 2` | Disassemble 0006 ability / find callers of `GetApplyResultToAlcohol`; confirm whether `GA_FamSkillEffect_Astakila` applies `MultiplyAlco` during Fam drinks |
| U05 | partial | Per-glass effect pipeline order (`0x144da9910` / `0x144cf5720`); `delta = clamp(trunc(f32(alcohol)*f32(mult)), -99, 99)` proven at `0x144daa870`/`0x144da9b50`, effect hook payload semantics open | `resolve_alcohol_delta` | `pre_drink_delta*Fam multiplier + buffs`, 0013, halving | Enumerate cooked `BCS_DrinkResultEffect` subclasses, match `status+0x50/+0x58` payloads to the dispatch at `0x144cf5720`, verify with CDO dumps |
| U06 | partial | CanDrink/IsBustable/IsBusted/overflow/percent/WouldBust/state thresholds proven (`0x144cf6d30`, `0x144cf8d00`, `0x144cf8d30`, `0x144cf7770`, `0x144cf77a0`); Last Call reset/Overkill outcome mapping and effect hooks/TP mapping open | `evaluate_bust` (only at proven `new>=max`) | 0014 reset `max-6`, Overkill at `new-max>=10` | Decode `BCS_DrinkResultEffect` hook dispatch (+0x50/+0x58/transform 0x144cf5720), trace `GA_MainGameState_Cheer`/`BustPlayer`/`BustBartender` and `OverkillOnlyFinish` |
| U07 | partial | `FillRankRequiredAlcohol 0x144dcfc10`, `GetEffectiveTrickRank 0x144dce5f0`, `GetEffectiveRequiredAlcohol 0x144dce860` proven; caller weights/base/offset and rule 0009 writer open | `effective_rank_thresholds` | +20 to Active skills when 0009 active | Trace callers of `0x144dcfc10` (`0x144ded680`, skill getters) and the `SoulSubsystem+0x2bc`/`MainGameSubsystem+0x47c/+0x488` writers |
| U08 | partial | Doping 0007 first-update unbind + `BCS_DrawCardEffect_Random` resolved; draw-decay formula (`HandCountDrawDecay`/`RandomDrawRate`) and Doping glass counter/LastDrink reset scope open | `draw_weight` | `RandomDrawRate * 0.7^copies`; caller supplies `glasses_drunk` | Disassemble `DrinkerStatusComponent::GetLastDrink`/`Drink` and the draw-weight consumer of pool builder `0x144dee180` |
| U09 | partial | Hard-mode Fam combo weight semantics; `FamWeightScale 0x144ded240` modes 0/1/2, chance gate `0x144df6558`, weighted picker `0x144df35a0` proven; selector construction/fallback open | `fam_rule_weight` | 1.0, or 2.0 for 0006 in hard combo pick | Disassemble selector construction (progress +0x138), `0x144df35a0`/`0x144df3e30`, enumerate `EBCS_FamSkillWeightScaling` and add chance-edge vectors |
| U10 | blocked | Astaquila (`0120`) `bAlcoholFollowsBartender` sampling point | `resolve_base_abv` | `base = fam_intoxication` before multipliers | Find the native consumer of `bAlcoholFollowsBartender` and `RequiredFamAlcoholPercent`; verify whether the Fam snapshot occurs before/after halving |
| U12 | partial | Per-glass gauge steps/rule 0001 x2 caller, reset, blessing writer, cost inputs; `fam_gauge_max/add`, blessing, `round_scaled_cost` formulas proven | `fam_rule_trigger` | `(0001 ? 2 : 1) * glasses`, threshold 3, remainder carry | Decode cooked BP effects referencing `FamRuleGauge` and the bartender-drink callbacks (`OnBartenderDrinkedForFamRuleGauge 0x144df2fa0`); add vectors against live deck ordering |
| U14 | partial | Glass sampling replacement/order/weights; pattern filter/`RandRange 0x141ea8830`/strong-then-weak/cumulative pick/fallback proven; pool internals open | `sample_drinks` | per-bucket weighted with replacement, strong slots first | Disassemble `0x144dee180`, determine TMap bucket ordering and decode `0x144dea9a0` options-key builder |
| U16 | blocked | Unused main-rule features (search mode 4/5, self-destruct, disabled 0005/0016) | none | typed exposure only | Search cooked assets/FNames for `SearchMode`/`SelfDestruct`/`TrickCancel`; inspect rule 0003 effect objects |
| U17 | blocked | Buff card tick timing and expiry semantics | none | `tick_buff_cards()` decrements by 1, caller chooses boundary | Tail-resolve AddBuff/AddActive/Reset wrappers, disassemble impls, inspect callers of `ResetCurrentTurn 0x144d27360`/`End 0x144d1da30` |
| U18 | partial | Deck templates vs main-rule deck patterns; `InitDrinkDeckTemplates 0x144df22f0` copies templates to MS+0x1c8; selection/sampling reader open | none | build uses `DrinkDeckPatterns`; templates lookup-only | Find readers of MS+0x1c8 and disassemble the template picker; compare with rule+0x1a8 pattern selection |
| U19 | partial | Hand blocker targeting/cost (0012/0018/0019); `CanUseTrick 0x144ded680` reason ordering, `GetTrickUseCoinCost 0x144df1b70`, `SetTrickUseRestriction 0x144df76a0` proven; helper `0x144deed80` open | none | caller-supplied `HandBlockState` flags; precedence implemented | Disassemble `0x144deed80` and `0x144dce9d0`; map restriction fields (`bRequirePlayerAlcoholAtLeastBartender`, `bLockToFirstUsedSkillItemID`, `RequiredAlcoholAddition`, `TrickUseCoinCost`) into MS+0x478 |
| U20 | partial | Femme base max `0x144e0a180`/`0x144e07e80` sum/cap, `femme_max_down 0x144deb260`, `FindPlayerProgress 0x144df17e0` proven; rule 0017 `+0x4e8` amount/writers open | none | `evaluate_femme_blessing()` applies `femme_max_down(max, 0, 10)` per call | Find xrefs writing player status +0x23c/+0x240 and progress +0x2b0/+0x248; read rule 0017 ability CDO; locate `Subsystem+0x644` writers |
| U21 | partial | Hard-mode `FamAlcoholMaxMultiplier` application; `IsFamOverkill 0x144df26b0` conditions/threshold item `+0xec`, cost `0x144ded2b0` proven; Last Call boundary/reset source open | `evaluate_bust` | `new-max >= 10` Overkill, reset `max-6`; multiplier exposed to battle setup | Disassemble `0x144deb5f0`, find callers of `0x144ded2b0`, scan xrefs for `OverkillAlcoholMargin`/`OverkillCoinPerAlcohol`, decode rule 0014 / `OverkillOnlyFinish` cooked effects |
| U24 | partial | Hand-rewrite effects 0007/0015/0016; `LockRandomTrickType 0x144dd2a20` gate `0x1448810c0`, lock id MS+0x528, seal `0x144df74b0`, Dedup MS+0x518 proven; helper internals open | none | flags only; no invented hand rewrite | Disassemble `0x144dd00d0` and `0x1448810c0`; xref wrapper `0x144cf83a0` and MS+0x528 writers; confirm `BCS_FamSkillAbility_LockRandomTrickType` ordering |

### Active hooks (11)

`fam_alcohol_percent_condition` (U02, `FAM-ELIGIBILITY`),
`resolve_transform` (U03, `TRANSFORM`), `fam_activation_halve` (U04,
`FAM-ACTIVATE`), `resolve_alcohol_delta` (U05, `GLASS-DELTA`),
`evaluate_bust` (U06/U21, `BUST`), `effective_rank_thresholds` (U07,
`SKILL-REQUIREMENT`), `draw_weight` (U08, `SKILL-DRAW`), `fam_rule_weight`
(U09, `FAM-SELECT`), `resolve_base_abv` (U10, `GLASS-ABV`), `fam_rule_trigger`
(U12, `FAM-GAUGE`), `sample_drinks` (U14, `DECK-DRAW`).

Hook tests in `bar_rules_evidence_and_transitions` enforce that each
`ActiveBlocked` binding names an existing unresolved id and that its evidence
key is listed in that unresolved entry's `rule_ids`; each `RemovedProven`
binding must point to a `Confirmed` evidence entry.

## Test coverage

- `tests/test_bar_rules.cpp`: 18 `DG_TEST` functions at `edf747b`, plus
  `tests/test_bar_rule_vectors.cpp` (1 `DG_TEST`), built together as
  `dg_bar_rules_tests` (19 test cases; agent-38 independently observed 19/19
  test cases PASS in helper report `reports/helpers/p15-agent-38.md` on branch
  `agent-38/help-p15`). Covers 159 p39
  vectors, p04 442 vectors across 64 functions, Femme state machine, blocker
  register (18 unresolved / 15 hook bindings = 11 active + 4 removed),
  removed-hook assertions (including `classify_drink`), U01 `Alcohol >= 4`
  classification, U15 ClearCards payloads, U22 defaults, U23 XP thresholds.
- `tests/test_bar_runtime.cpp`: 7 `DG_TEST` functions (`dg_bar_runtime_tests`,
  7/7 per agent-38); hook pass-through uses remaining `fam_activation_halve`
  (U04); U08/U10/Femme runtime tests.
- p14 parity corpus (agent-26 helper branch `agent-26/help-p15`, merge
  pending): `tools/parity/goldens/p15/` and `tools/gameplay/p15_bar_parity.py`
  pin 442 bar-rule + 46 state-machine vectors; run
  `python tools\gameplay\p15_bar_parity.py check` when merged.
- Python recovered-model checks: `python tools\gameplay\verify_bar_rules_recovered.py --check`
  (PASS: units=24 resolved=6 partial=14 blocked=4 vectors=442 fns=64
  signatures=66 blueprints=38 da_rank_maps=9) and
  `python tools\gameplay\bar_state_machine\validate_bar_state_machine.py`
  (checks=870 failures=0 transitions=42 vectors=46/46 cites=153 anchors=30
  scripts=29 commands=774).

## Handoff / next steps

1. Remaining bar blockers are tracked in `analysis/gameplay/bar_rules_recovered.json`:
   4 blocked (U02, U10, U16, U17) and 14 partial. Highest-leverage remaining
   items: U12 call-site wiring (decode `AddFamRuleGauge`/`OnBartenderDrinkedForFamRuleGauge`
   callers, wire `fam_gauge_add()`/`fam_gauge_max()`, remove `fam_rule_trigger`),
   U05 effect dispatch ordering, and U06/U21 Last Call/Overkill callers.
2. p04/p05 are delivered and p04 is integrated at `edf747b`; do not ask them
   to publish. Track p05 blockers `B-Q3-EXTERNAL-CALLERS`,
   `B-T29-BLUEPRINT-ENDING-TRIGGER`, `B-UFS-STARTSEARCHMODE-COMMAND` and
   `B-HELPER-SYMBOLS` in `analysis/gameplay/bar_state_machine_recovered.json`.
   p14 parity and agent-15/38 reports are separate evidence, not chat-only
   leads.
3. U20 needs the rule 0017 ability CDO `+0x4e8` value and base max
   `0x144e0a180`; then `evaluate_femme_blessing()` should use the cumulative
   `+0x644` state via `femme_blessing_record_update()` and
   `femme_max_down(base, cumulative, amount)` instead of per-call cumulative 0.
4. Do not treat chat-only addresses as confirmed evidence; every change to a
   proven formula updates the p04/p05 vector files through the committed
   generators (`tools/gameplay/gen_bar_rules_*.py`).
5. Re-run the host test and drift checks after any change:

   ```powershell
   cmake --build <build-dir> --target dg_bar_rules_tests dg_bar_runtime_tests dg_gameplay_session_tests
   .\<build-dir>\bin\dg_bar_rules_tests.exe
   .\<build-dir>\bin\dg_bar_runtime_tests.exe
   python tools\gameplay\verify_bar_rules_recovered.py --check
   python tools\gameplay\gen_bar_rules_data.py --check
   python tools\gameplay\bar_state_machine\validate_bar_state_machine.py
   python tests\gameplay\test_bar_state_machine.py
   ```
