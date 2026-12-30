# Host bar rules refactor (p71)

Host-side bar/drink/skill rules for the wave-5 faithful port, covering
`src/gameplay/bar_rules.{h,cpp}` and its runtime adapters. Clean-room
`RuleHooks` are kept only where the original behavior is still unproven; every
proven formula is a free function with a shipping-exe citation, a named
evidence key, and vector tests. Every remaining hook and unknown is listed in
the explicit blocker register (`unresolved_mechanics()` + `hook_registry()`).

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
- Live fleet cross-check: p04/p05/p15/p39/p40 threads and DMs. At delivery
  time only p39 had pushed a task branch (`agent-9/p39`). p07/p08 shared
  provisional address notes in chat (player progression, Fam gauge/blessing
  callbacks, drink asset offsets); these are **not** treated as delivered
  evidence and do not change code or confidence.

The C++ test `bar_rules_p39_vectors_v001_v159` in `tests/test_bar_rules.cpp`
hardcodes all 159 published input/output expectations (no runtime dependency on
the p39 branch), and the implementation in `bar_rules.cpp` was cross-checked
line-by-line against the p39 reference checker.

## Hook model

`RuleHooks` (in `src/gameplay/bar_rules.h`) is the narrow seam that remains for
unproven behavior. `hook_registry()` classifies every member:

- `ActiveBlocked` (12): still consulted at runtime because the full original
  behavior is not decoded. The binding names the owning `U` id and an evidence
  key that must be in that mechanic's `rule_ids`.
- `RemovedProven` (3): historical clean-room hooks removed from `RuleHooks`;
  the binding records the confirmed evidence key and the free function(s) that
  replaced them.

`unresolved_mechanics()` holds the blocker register: 22 entries (U01-U10,
U12, U14-U24). U11 and U13 were removed after their behavior was proven.

### Removed hooks (3)

| Removed hook | Evidence key | Replaced by | Native evidence |
|---|---|---|---|
| `divide_round` | `MULTIPLY-ALCO-EFFECT` | `multiply_alcohol_result()`, `random_percent_succeeds()` | `BP_DrinkResultEffect_MultiplyAlco` (`FTrunc(alcohol*0.5)` for `alcohol>0`, unchanged otherwise); `BP_SkillEffect_ReduceAlcoholResultRandom` roll 1..100, `RandomPercent >= roll` |
| `clamp_intoxication` | `DRINKER-SET-CURRENT` | `clamp_intoxication()` | `SetCurrentAlcohol` tail `0x144dab010` (`edx>0 ? edx : 0`, `cmovg`); effect apply `0x144da9910` (`cmovs`) |
| `femme_blessing_triggers` | `FEMME-TRIGGER` | `femme_trigger()`, `femme_blessing_record_update()`, `femme_bust()`, `femme_max_down()` | `BCS_FamSkillAbility_PlayerMaxDownUnlessStronger` `0x144dd55f0` (wrappers `0x144cf92b0` / `0x144cf96d0`); `AddMaxDownAndSetPlayerMax` `0x144deb260` |

`femme_blessing_triggers` was the U11 hook. The proven comparator is
`playerAcc <= famAcc` (tie and zero-zero inclusive), accumulated per epoch
(`MainGameSubsystem+0x37c`) with latency flags and a once-per-epoch latch
(`+0x50a`). `evaluate_femme_blessing()` now calls `femme_trigger()` and
`femme_max_down(max, 0, 10)` directly; the stateful epoch/latch path is
available through `femme_blessing_record_update()`.

## Proven functions and rule -> evidence map

All formulas below are transcribed from shipping-exe disassembly in p39's
`bar_rules_functions.json` and covered by the 159 p39 vectors (V001-V159)
unless noted.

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

## Remaining blocker register (22 unresolved mechanics)

Every entry below is present in `unresolved_mechanics()` with evidence links;
the next probe is recorded there and summarized here.

| U | Blocker | Active hook(s) | Reference policy still in code | Next probe |
|---|---|---|---|---|
| U01 | Strong/weak drink classification absent from typed data | `classify_drink` | deck build fails with `unresolved_id="U01"` when no hook | locate native/BP strong-weak determination; p08 chat notes dispute p39's `+0x48` interpretation (`bIsSpecial` vs strong bool), verify CDO/class defaults |
| U02 | `RequiredFamAlcoholPercent=50` predicate | `fam_alcohol_percent_condition` | `fam_intox * 100 >= pct * fam_max` | disassemble `GA_FamSkillEffect_Astakila_C` / native Fam gate |
| U03 | Transform RNG protocol, chaining, target unlock source | `resolve_transform` | catalog order, roll<rate, first wins, no chaining, target unlocked | trace draw transform step + writers of 0030/0040 unlock state |
| U04 | Fam 0006 activation halving (Double-Fist halving is proven) | `fam_activation_halve` | `before / 2` | disassemble 0006 ability / check `MultiplyAlco` use |
| U05 | Per-glass effect pipeline order (`0x144da9910` / `0x144cf5720`) | `resolve_alcohol_delta` | `pre_drink_delta*Fam multiplier + buffs`, 0013, halving | transcribe effect dispatch and compare ordering, esp. Water ignore flag and 0001/0002 |
| U06 | Last Call reset/Overkill outcome mapping | `evaluate_bust` (only at proven `new>=max`) | 0014 reset `max-6`, Overkill at `new-max>=10` | trace `GA_MainGameState_Cheer`/`BustPlayer`/`BustBartender` and OverkillOnlyFinish |
| U07 | Writers of `SoulSubsystem+0x2bc`, `MainGameSubsystem+0x47c/+0x488`; rule 0009 +20 hypothesis; PlayerProgress rank lookup | `effective_rank_thresholds` | +20 to Active skills when 0009 active | trace writers, disassemble `0x144e0b7f0` and `0x144dcefc0` |
| U08 | Draw weight decay formula and Doping glass counter scope | `draw_weight` | `RandomDrawRate * 0.7^copies`; caller supplies `glasses_drunk` | disassemble draw weight function and `BP_SkillEffect_AddDrawCardByAlcoh_C` |
| U09 | Hard-mode Fam combo weight semantics | `fam_rule_weight` | 1.0, or 2.0 for 0006 in hard combo pick | trace `SuggestChangeRules` / Fam selection |
| U10 | Astaquila (`0120`) `bAlcoholFollowsBartender` sampling point | `resolve_base_abv` | `base = fam_intoxication` before multipliers | inspect `GA_FamSkillEffect_Astakila_C` and glass path |
| U12 | Per-glass gauge steps/rule 0001 x2 caller, reset, blessing writer, cost inputs | `fam_rule_trigger` | `(0001 ? 2 : 1) * glasses`, threshold 3, remainder carry | decode `AddFamRuleGauge` callers, `ResetFamRuleGauge 0x144e106f0`, `SetFamDrinkBlessing 0x144df71b0`, cost helpers; provisional p08 chat leads: `OnBartenderDrinkedForFamRuleGauge 0x144df2fa0`, `OnBartenderDrinkedForBlessing 0x144df2f20` |
| U14 | Glass sampling replacement/order/weights | `sample_drinks` | per-bucket weighted with replacement, strong slots first | trace `PlayDrinkToBoard` / shuffle |
| U15 | Pukey Kiss 0009 ClearCards payload mismatch (raw 1/1/2/3 vs text 0/1/2/3) | none | `forced_check_cards` from localized text; `unresolved_id="U15"` | inspect `BP_SkillEffect_ClearCards_C` |
| U16 | Unused main-rule features (search mode 4/5, self-destruct, disabled 0005/0016) | none | typed exposure only | trace `BCS_SearchModeSubsystem`, `GA_MainGameState_SearchMode`, asset enablement |
| U17 | Buff card tick timing | none | `tick_buff_cards()` decrements by 1, caller chooses boundary | trace hand cleanup at turn boundaries |
| U18 | Deck templates vs main-rule deck patterns | none | build uses `DrinkDeckPatterns`; templates lookup-only | find `DA_DeckTemplate00..03` references in `CustomDeck` |
| U19 | Hand blocker targeting/cost (0012/0018/0019) | none | caller-supplied `HandBlockState` flags; precedence implemented | trace lock flags and Trick Tax cost |
| U20 | Femme base max `0x144e0a180`, rule 0017 `+0x4e8` amount, max restore | none | `evaluate_femme_blessing()` applies `femme_max_down(max, 0, 10)` per call | decode `0x144e0a180`, read rule 0017 ability CDO, locate `Subsystem+0x644` writers |
| U21 | Hard-mode `FamAlcoholMaxMultiplier` application; Last Call boundary/reset source | `evaluate_bust` | `new-max >= 10` Overkill, reset `max-6`; multiplier exposed to battle setup | trace `HardModifiers` reads, `IsFamOverkill` callers, `OverkillOnlyFinish` |
| U22 | Zero-valued payload defaults for 0004 Lv.1 and 0008 Lv.1 | none | 0004 mult 2, 0008 speed 100%; `unresolved_id="U22"` | compare cooked effect subobject exports with blueprint CDO |
| U23 | Level XP threshold accumulation and hard-mode column selection | none | `find_level_for_xp` assumes cumulative thresholds | trace `BCS_PlayerProgressSubsystem` level-up and hard column; p07 chat reports `CalcLevelForXP 0x144e07fb0` etc. (provisional) |
| U24 | Hand-rewrite effects 0007/0015/0016 | none | flags only; no invented hand rewrite | trace `GA_FamSkillEffect_Hangover_C` / `ChangeAllTricksRandom` |

### Active hooks (12)

`classify_drink` (U01, `DECK-DRAW`), `fam_alcohol_percent_condition` (U02,
`FAM-ELIGIBILITY`), `resolve_transform` (U03, `TRANSFORM`),
`fam_activation_halve` (U04, `FAM-ACTIVATE`), `resolve_alcohol_delta` (U05,
`GLASS-DELTA`), `evaluate_bust` (U06, `BUST`), `effective_rank_thresholds`
(U07, `SKILL-REQUIREMENT`), `draw_weight` (U08, `SKILL-DRAW`),
`fam_rule_weight` (U09, `FAM-SELECT`), `resolve_base_abv` (U10,
`GLASS-ABV`), `fam_rule_trigger` (U12, `FAM-GAUGE`), `sample_drinks` (U14,
`DECK-DRAW`).

Hook tests in `bar_rules_evidence_and_transitions` enforce that each
`ActiveBlocked` binding names an existing unresolved id and that its evidence
key is listed in that unresolved entry's `rule_ids`; each `RemovedProven`
binding must point to a `Confirmed` evidence entry.

## Test coverage

- `tests/test_bar_rules.cpp`: 18 test functions. New/expanded:
  - `bar_rules_p39_vectors_v001_v159`: all 159 p39 vectors across 23 functions
  - `bar_rules_femme_state_machine`: epoch reset, per-epoch latch (consumed
    even when `playerAcc > famAcc`), saturating int32 accumulation, zero/tie
    triggers, negative accumulation, cumulative max-down wiring
  - updated blocker register counts (22 unresolved, 15 hook bindings: 12
    active + 3 removed), removed-hook assertions
  - expanded glass halving/buff/Water cases
- `tests/test_bar_runtime.cpp`: hook pass-through updated from removed
  `divide_round` to the remaining `fam_activation_halve` (rule 0006) hook;
  U08/U10 and Femme runtime tests unchanged and passing.

## Handoff / next steps

1. U12 is the highest-leverage remaining bar mechanic: decode callers of
   `AddFamRuleGauge 0x144deb110` (including the rule 0001 x2 multiplier and
   turn boundary) and `OnBartenderDrinkedForFamRuleGauge 0x144df2fa0`, then
   replace the `advance_fam_rule_gauge()` reference remainder policy with
   `fam_gauge_add()`/`fam_gauge_max()` and remove `fam_rule_trigger`.
2. U05 ordering on `0x144da9910`/`0x144cf5720` is next for
   `resolve_glass_intoxication()`; once the effect dispatch order is decoded,
   remove `resolve_alcohol_delta`.
3. U06/U21: callers of `IsFamOverkill 0x144df26b0`, `OverkillOnlyFinish`, and
   `HardModifiers.FamAlcoholMaxMultiplier` will resolve Last Call reset and
   enable `evaluate_bust` removal.
4. U20 needs the rule 0017 ability CDO `+0x4e8` value and base max
   `0x144e0a180`; then `evaluate_femme_blessing()` should use the cumulative
   `+0x644` state via `femme_blessing_record_update()` and
   `femme_max_down(base, cumulative, amount)` instead of per-call cumulative 0.
5. p04/p05/p07/p08/p15/p40 should publish branches; re-check their delivered
   JSON/dossiers and update U01/U02/U03/U08/U09/U10/U14/U23 and U12 leads when
   evidence lands. Do not treat chat-only addresses as confirmed evidence.
6. Re-run `ninja -C C:\dgps4-a19\build\r21-full dg_bar_rules_tests
   dg_bar_runtime_tests` and both test executables after any change.
