# p15 helper report — U01–U24 status vs RuleHooks / evidence_table audit (agent-47)

## Summary

Read-only helper slice assigned by owner agent-20 in `#p15`: independently verify
the p04 `U01`–`U24` statuses against `RuleHooks`, `hook_registry()`,
`unresolved_mechanics()`, `evidence_table()` and the production call sites in
`src/gameplay/bar_rules.cpp`, and list any resolved unit still behind a hook.

Audited base: `origin/agent-20/p15` at
`edf747b46cec102fd370f1b6317740291dd8def6` ("p15 WIP checkpoint: recovered bar
rules model functions + tests"), unchanged on origin during the audit.

**Bottom line — structural PASS: no p04-resolved unit is behind an active hook.**

- `tools/gameplay/bar_rules_units.json`: 24 units = 6 resolved
  (`U01,U11,U13,U15,U22,U23`), 14 partial (`U03,U04,U05,U06,U07,U08,U09,U12,
  U14,U18,U19,U20,U21,U24`), 4 blocked (`U02,U10,U16,U17`).
- `RuleHooks` has **11** members; `hook_registry()` has **15** entries = **11
  ActiveBlocked + 4 RemovedProven**. The 11 ActiveBlocked names match the 11
  struct members one-to-one; none of the 4 removed hooks remains in the struct.
- All 11 ActiveBlocked hooks resolve to non-resolved units
  (`U02,U03,U04,U05,U06,U07,U08,U09,U10,U12,U14`). The 4 RemovedProven hooks
  cover the resolved mechanics `U01` (`classify_drink`), `U04` Double-Fist
  (`divide_round`), `U13` (`clamp_intoxication`) and `U11`
  (`femme_blessing_triggers`), and production code calls the proven free
  functions directly.
- `unresolved_mechanics()` has **18** entries = exactly the 14 partial + 4
  blocked units; no resolved unit appears there. All unresolved `rule_ids` and
  all 14 emitted event `rule_id` literals exist in `evidence_table()` (54 unique
  keys).
- However, several **resolved sub-mechanics are exported but unwired**
  (`U14`, `U09`, `U12`, `U21`, `U22`, `U08`, `U07`, `U20`), and
  `evidence_table()` / `unresolved_mechanics()` still contain stale or
  contradictory text for resolved units (`U15`, `U22`, `U23`) and for `U12`
  (wrong address `0x144e106f0` instead of recovered `0x144df5cd0`, plus a claim
  that gauge reset is unresolved). Details below; no source files were edited.

## Findings

### 1. Resolved units and their hook status (confirmed)

| Unit | Status | Evidence key | Hook state | Production wiring observed |
|---|---|---|---|---|
| U01 | resolved | `DRINK-CLASSIFY` (cpp:1685-1691) | `classify_drink` RemovedProven (cpp:2097-2100); absent from `RuleHooks` | `drink_strength()` def cpp:918-921; called cpp:2573, cpp:2640 |
| U11 | resolved | `FEMME-TRIGGER` (cpp:1761-1774), `FEMME-BLESSING` (1752-1760) | `femme_blessing_triggers` RemovedProven (cpp:2108-2112); absent from struct | `femme_trigger()` def cpp:836, used cpp:2900; `femme_max_down()` def 850, used 2905; `evaluate_femme_blessing()` 2886-2910 ignores hooks |
| U13 | resolved | `DRINKER-SET-CURRENT` (cpp:1528-1539) | `clamp_intoxication` RemovedProven (cpp:2105-2107) | `clamp_intoxication()` def cpp:526, used cpp:636, cpp:2833 |
| U15 | resolved | `SKILL-RANK-PARAM` stale text (see §2) | none | `clear_cards_replacement_count()` def cpp:1322-1324, used cpp:3092 (`rank_parameters` case 9), outcome cpp:3204-3207 |
| U22 | resolved | `SKILL-RANK-PARAM` stale text (see §2) | none | `multiply_alcohol_rank_multiplier()` def 1334-1337 used 3042-3043; `coinflip_rotate_speed_percent()` def 1339-1342 used 3084-3085; `coinflip_animation_enum()` def 1344-1355 exported only |
| U23 | resolved | `LEVEL` stale text (see §2) | none | `cumulative_xp_table()` 1236, `max_player_level()` 1252, `calc_level_for_xp()` 1262, all used by `find_level_for_xp()` cpp:423-441; wrapper `level_for_xp()` 3317-3319 used by `bar_runtime.cpp:179-180` |

Structural static audit (inline Python over cpp/h): `RuleHooks members=11`,
`registry=15 active=11 removed=4`, `active missing from struct=[]`,
`struct missing from registry=[]`, `removed still in struct=[]`,
`unresolved entries=18`, `active hook unresolved ids not in unresolved table=[]`.
`tests/test_bar_rules.cpp:412-502` enforces the same counts (18 unresolved,
15 hook bindings, 11+4) and the removed-hook assertions.

### 2. Stale/incorrect register or evidence text for resolved mechanics (actionable)

1. **U23 `LEVEL` evidence is stale and contradicts the implementation.**
   cpp:1817-1822 still describes `level_for_xp()` as "highest row whose
   XPToThisLevel(Hard) <= total_xp", says it "Assumes XPToThisLevel columns are
   cumulative total XP", and claims "hard-mode column selection isolated in
   U23". U23 is resolved and `find_level_for_xp()` (cpp:423-441) now treats the
   columns as per-level deltas, accumulates via `cumulative_xp_table()` /
   `calc_level_for_xp()`, falls back to normal when `hard_xp < 0`, and applies
   `max_player_level()`. Update the evidence note to the resolved formula.
   Separately, the units-JSON U23 formula includes `hardOn = hardFlag &&
   !0x144480680()`; the C++ API has no global-check input. Cross-agent p41 chat
   reports the shipping-exe bytes at `0x144480680` are `33 C0 C3` (stub returning
   false), so this is likely behaviorally moot in this build, but it should be
   stated in the evidence/comment (cross-agent claim, not re-verified here — no
   original exe cache on this VM).

2. **U15 / U22 evidence still calls resolved mechanics unresolved.**
   `SKILL-RANK-PARAM` (cpp:1789-1795) says "zero payload defaults for 0004 Lv.1
   (x2) and 0008 Lv.1 (100%) isolated in U22; 0009 raw ClearCards mismatch in
   U15". Both U15 and U22 are resolved and implemented (`clear_cards_replacement_count`,
   `multiply_alcohol_rank_multiplier`, `coinflip_rotate_speed_percent`,
   `coinflip_animation_enum`), and neither is in `unresolved_mechanics()` or
   behind a hook. Update the note to say resolved/wired.

3. **U12 register cites the wrong `ResetFamRuleGauge` address and says reset is unresolved.**
   - cpp:1951 (`unresolved_mechanics` U12) and cpp:1626 (`FAM-GAUGE-NATIVE`
     evidence) cite `ResetFamRuleGauge 0x144e106f0` as remaining. The recovered
     address is `0x144df5cd0` (`analysis/gameplay/bar_rules_recovered.json:204`,
     cpp:1009, `bar_rules.h:646`, vector notes `0x144df5cd0`); `0x144e106f0`
     appears only in stale prose/docs.
   - units JSON U12 marks "All helper formulas above including gauge reset
     semantics and per-step clamping" **resolved**, with unresolved =
     Blueprint call sites/payload scalars, random deck insertion after blessing,
     OnBartenderDrinkedForFamRuleGauge factor wiring. cpp:1945-1961 and
     `hook_registry()` U12 (cpp:2092-2094, "reset policy unproven") contradict
     that.
   - `advance_fam_rule_gauge()` (cpp:2389-2426) still uses reference policy
     `raw = clamped_before + glasses*step; trigger = raw >= 3; progress =
     raw - 3` and does **not** call the proven `fam_gauge_add()`
     (cpp:697-718), `fam_gauge_max()` (692-695) or `gauge_reset()`
     (1008-1016), even though its own comment at 2392-2396 says the native
     clamp+overflow math is exported as `fam_gauge_add()`. The hook
     `fam_rule_trigger` wraps the whole reference result. (Consistent with
     agent-5's parallel audit.)

4. **U14 resolved pattern/fallback formulas are bypassed by `build_turn_glasses()`.**
   units JSON U14 resolves pattern filter, weighted roll, cumulative selection,
   RNG constants `0x38000100`/`0x38800100`, slot order and 4-slot fallback.
   `rand_range_inclusive()`, `pattern_pick()`, `pattern_slots()`,
   `fallback_slot_strong()`, `fallback_pattern()` exist (cpp:1082-1157) and are
   vector-tested (32 U14 vectors), but `build_turn_glasses()` (cpp:2597-2731)
   still chooses the pattern with the clean-room `weighted_pick(pattern_weights,
   rng)` (cpp:2613-2624), has no invalid-pattern filter / 4-slot fallback path,
   and uses explicit strong/weak loops. The `sample_drinks` hook (cpp:2663-2667)
   only covers pool sampling. `DECK-PATTERN` (cpp:1692-1696) and `DECK-DRAW`
   (cpp:1697-1702) still describe production as reference/clean-room and say
   slot ordering is isolated in U14 even though it is resolved. These resolved
   formulas are not behind a hook — they are unwired; production still uses the
   legacy float RNG path, so the resolved U14 RNG constants cannot affect it.

5. **U09 hook/register identity conflicts with p04 U09.**
   units JSON U09 is "Fam skill item selection: weight scaling, chance gate,
   weighted vs uniform pick" (model `fam_weight_scale`, `effective_weight`,
   `selector_chance`, `selector_uses_weighted`; helpers cpp:1018-1080; 29
   vectors). `unresolved_mechanics()` U09 (cpp:1927-1935), `hook_registry()` U09
   (cpp:2088-2089, evidence `FAM-SELECT`) and `RuleHooks` docs (h:787-790)
   instead describe "Fam rule selection weight (hard-mode combo multiplier)" /
   `select_fam_rule()`. `select_fam_rule()` (cpp:2347-2387) uses reference
   weight `1.0` or hard combo x2.0 and the hook, and never calls the resolved U09
   selector helpers (they are exported/vector-tested only). Either the combo
   weight is a separate unresolved mechanism that needs its own id/evidence, or
   the U09 register text is mis-bound; units JSON does not list combo-weight
   semantics in U09 unresolved (it lists selector eligibility `+0x30`, fallback
   `+0x1c0/+0x1c8`, `WeightScaling` enum). Reconcile before changing the hook.

6. **U05 / U06 / U07 / U08 / U20 register text differs from units JSON, and hooks wrap proven parts.**
   - **U05**: cpp:1877-1889 lists ordering of Fam ABV multiplier, buffs, Water
     `bIgnorePerGlassAlcoholEffects`, 0013 reversal and effect pipeline as
     remaining; units JSON unresolved only lists "BluePrint payload definitions
     for status+0x50/+0x58 hooks (which effect classes mutate delta)". Evidence
     `GLASS-ABV`/`GLASS-DELTA` still say the ordering is reference/U05. The
     `resolve_alcohol_delta` hook (cpp:2811-2815) replaces the entire reference
     delta including the resolved `pre_drink_delta` step (2757-2762) and the
     proven Double-Fist `multiply_alcohol_result` result (2793-2798).
   - **U06/U21**: cpp:1890-1901 centers U06 on Last Call/Overkill, while units
     JSON puts Last Call under U21 and lists U06 unresolved as status
     effect hooks `+0x50/+0x58` and TP-state clamp mapping. `evaluate_bust` is
     invoked for **every** bust above the proven `new >= max` threshold
     (cpp:2848-2872), including plain non-Last-Call `Busted` (2861-2864), while
     the comment at 2868-2869 says it "only covers the unproven Last Call /
     Overkill policy"; `hook_registry()` binds it only to `"U06"` though the
     note says `U06/U21` (cpp:2081-2082). U21's resolved `is_fam_overkill()`
     (cpp:732) is exported but unused; `apply_intoxication_delta()` hardcodes
     `clamped - alcohol_max >= 10` (cpp:2853) and reset `max-6` (2857-2859)
     (this is acknowledged in cpp:2028-2031 and evidence `BUST` 1742-1751).
   - **U07**: cpp:1902-1916 speaks of `SoulSubsystem+0x2bc`, `+0x47c/+0x488`
     and `0x144e0b7f0`; units JSON unresolved is caller source of weight w /
     base / offset for `0x144deed80` / `0x144dce9d0` effective-rank paths.
     `evaluate_card_requirement()` computes proven `fill_rank_required_alcohol`
     (cpp:2936-2940) then calls `effective_rank_thresholds` unconditionally for
     every skill/card (cpp:2949-2952), even when rule 0009 is inactive, so the
     resolved thresholds are replaceable for all cards if a hook is installed.
     The hook is a valid override seam, but it is broader than the unresolved
     effective-rank inputs.
   - **U08**: cpp:1917-1926 says Doping's glass-counter scope is unresolved and
     "Doping count = ctx.glasses_drunk supplied by caller"; units JSON resolves
     Doping's `GetLastDrink().Drinks.Length` counter, rank 0..3 -> `0101..0104`,
     and zero-drink skip, leaving decay formula / counter accumulation scope /
     slot composition unresolved. `doping_liver_item_id()` and
     `doping_draw_count()` (cpp:1326-1332) are exported but unused in
     production: `rank_parameters()` case 7 (3063-3077) derives the liver id
     from the effect param (`100 + clamp(-param,1,4)`) and `resolve_skill_use()`
     case 7 (3190-3199) uses `ctx.glasses_drunk` directly. The `draw_weight`
     hook (3231-3232) wraps every active skill weight, including non-decay
     cards.
   - **U20**: cpp:2009-2021 unresolved = base max `0x144e0a180`, rule 0017
     `+0x4e8` amount, restore callers; units JSON unresolved = buff/progress
     field sources `+0x240/+0x23c/+0x2b0/+0x248`, `FamAlcoholMaxMultiplier=1.5`
     application/rounding, `0x144df17e0` progress edge cases. Resolved
     `base_alcohol_max()` (cpp:1228-1234) is exported but unused;
     `evaluate_femme_blessing()` (cpp:2886-2910) applies stateless
     `femme_max_down(max, 0, 10)` and ignores hooks (U11 removed).

7. **Resolved helper exported but not mapped into production outcome — U22.**
   `coinflip_animation_enum()` (cpp:1344-1355) implements the resolved
   100/50/25/10 -> 1/2/3/4 map (units JSON U22 resolved bullet says downstream
   usage confirmed), but `SkillUseOutcome` has only `coin_spin_speed_percent`
   (`bar_rules.h:1094-1095`) and `resolve_skill_use()` case 8 (cpp:3200-3203)
   never computes/stores the animation enum. The helper is available for a
   caller, but the resolved downstream mapping is not wired into the outcome.

8. **Other stale resolved-unit references (minor).**
   - `DeckBuildResult::unresolved_id` comment (`bar_rules.h:913`) still says
     `"U01" when strong/weak classification is missing`; U01 is resolved and
     cpp never sets that field (only `rank_parameters` clears its
     `unresolved_id` out-param, cpp:2998-3001).
   - `docs/gameplay/bar_rules_refactor.md` still describes the p71 state (12
     active / 3 removed / 22 unresolved, U01/U15/U22/U23 listed as unresolved,
     `classify_drink` active, `ResetFamRuleGauge 0x144e106f0`). This is docs
     text; agent-57 owns the docs audit, so listing it here only for
     cross-reference.

### 3. Hook gating observations (partial units only; no resolved unit blocked)

- **U04**: resolved Double-Fist is outside the hook — `random_percent_succeeds()`
  (cpp:3162-3168) and `multiply_alcohol_result()` (cpp:2793-2798) are called
  directly; `fam_activation_halve` is only consulted when
  `behavior.halve_fam_intoxication` (rule 0006) is true (cpp:2447-2456). Good.
  Note the U05 `resolve_alcohol_delta` hook still sees/overrides the final delta
  after Double-Fist.
- **U02**: `fam_alcohol_percent_condition` only consulted for rules with
  `has_required_fam_alcohol_percent` not ignored by hard mode (cpp:2310-2328).
  Good.
- **U03**: `resolve_transform` replaces the whole transform resolver for every
  glass (cpp:2710-2725), even when the catalog has no matching rules. Acceptable
  override contract; no resolved U01 behavior is hidden inside (fallback uses
  `drink_strength` cpp:2573).
- **U10**: `resolve_base_abv` is called for **every** drink (cpp:2749-2753),
  not only `bAlcoholFollowsBartender` drinks (0120). `base_abv_reference()`
  (cpp:111) for all other drinks is typed/proven, yet is replaceable whenever
  the U10 hook is installed. Blocked unit, so keeping the hook is fine; narrow
  invocation to Astaquila if the contract is meant to cover only the unknown
  sampling point.

## Changes

- Added only `reports/helpers/p15-agent-47.md` on branch
  `agent-47/help-p15` (based on `origin/agent-20/p15` at `edf747b`).
- No edits to `src/gameplay/bar_rules.*`, `src/gameplay/main_game_session.*`,
  tests, tools, other agents' reports, or board files. Read-only audit.

## Verification

Commands run from `C:\dgps4-a47\repo` unless noted; all observed outputs below.

| Command | Observed result |
|---|---|
| `git -C repo log --oneline -1` | `edf747b p15 WIP checkpoint: recovered bar rules model functions + tests (checkpoint restore)` |
| `git -C repo ls-remote origin refs/heads/agent-20/p15` | `edf747b46cec102fd370f1b6317740291dd8def6` |
| `python tools\gameplay\verify_bar_rules_recovered.py --check` | `up to date` for vectors/recovered JSON; `PASS: units=24 resolved=6 partial=14 blocked=4 vectors=442 fns=64 signatures=66 blueprints=38 da_rank_maps=9 bp_sha256=36a7d44326b37f25`; unit counts `SKILL=32 U01=14 U04=23 U05=9 U06=43 U07=45 U08=11 U09=29 U11=13 U12=59 U13=12 U14=32 U15=6 U18=4 U19=26 U20=15 U21=19 U22=18 U23=26 U24=6` (U02/U03/U10/U16/U17 have 0 vectors) |
| `python tools\gameplay\gen_bar_rules_data.py --check` | `up to date: src/gameplay/bar_rules_data.inc (64626 bytes, sha256 054251fc1f1d2df4ec3eee3e40a347849acfc50a64bc34b17e99d3a43a4c7917)` |
| `python tools\gameplay\bar_state_machine\validate_bar_state_machine.py` | `checks=870 failures=0 transitions=42 vectors=46/46 cites=153 anchors=30 scripts=29 commands=774` then `PASS` |
| `cmake --build C:\dgps4-a47\build\host --target dg_bar_rules_tests dg_bar_runtime_tests` | built and linked both targets (out-of-repo build dir; no repo artifacts) |
| `C:\dgps4-a47\build\host\bin\dg_bar_rules_tests.exe` | `Running 19 dg_bar_rules tests` ... `Summary: 19/19 tests passed, 0 failed checks` (includes `bar_rules_p04_vector_parity` and `bar_rules_evidence_and_transitions`) |
| `C:\dgps4-a47\build\host\bin\dg_bar_runtime_tests.exe` | `Running 7 dg_bar_runtime tests` ... `Summary: 7/7 tests passed, 0 failed checks` |
| `python tools\gameplay\verify_bar_rules_recovered.py --check --exe C:\dgps4-cache\original\...\PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe` | `FileNotFoundError` — `C:\dgps4-cache\original` does not exist on this VM; signature reverify with `--exe` is PENDING on a machine holding the original exe |
| Inline static audit (Python regex over `bar_rules.cpp`/`.h`) | `evidence keys 54 54`; event rule_id literals 14, missing from evidence `[]`; `RuleHooks members 11`; `registry 15 active 11 removed 4`; active missing from struct `[]`; struct missing from registry `[]`; removed still in struct `[]`; `unresolved entries 18`; active hook unresolved ids not in unresolved table `[]`; unresolved rule_id literals not in evidence `[]` |

## Handoff / Next steps

1. Owner agent-20: update the stale cpp register/evidence text before delivery —
   U12 address `0x144df5cd0` and resolved gauge-reset wording (cpp:1951, 1626,
   2092-2094), `SKILL-RANK-PARAM` U15/U22 status (cpp:1789-1795), `LEVEL` U23
   resolved formula (cpp:1817-1822), and `DeckBuildResult::unresolved_id`
   comment (`bar_rules.h:913`). If `bar_rules_units.json` is stale instead for
   U05/U06/U07/U08/U20, reconcile both directions rather than editing only one.
2. Wire resolved helpers or document why they stay exported-only:
   `advance_fam_rule_gauge()` -> `fam_gauge_add()`/`gauge_reset()` (U12);
   `build_turn_glasses()` -> `pattern_pick()`/`fallback_pattern()` via a 15-bit
   RNG accessor (U14); `select_fam_rule()`/U09 selector helpers and the
   combo-weight identity; `apply_intoxication_delta()` -> `is_fam_overkill()`
   (U21); `resolve_skill_use()` -> `coinflip_animation_enum()` (U22);
   Doping helpers (U08); `effective_trick_rank()/effective_trick_required()`
   (U07); `base_alcohol_max()` (U20). (Agent-5's independent audit lists the
   same wiring gaps; this audit adds the resolved-status/evidence angle.)
3. Narrow or document hook scope: invoke `evaluate_bust` only for Last
   Call/Overkill if plain bust is proven, or update the comment to state it
   overrides all bust outcomes; gate `effective_rank_thresholds` to unresolved
   effective-rank/rule-0009 paths; invoke `resolve_base_abv` only for
   `bAlcoholFollowsBartender` drinks if intended; account for `evaluate_bust`
   covering both U06 and U21 (single-id `HookBinding` limitation).
4. Re-run `verify_bar_rules_recovered.py --check --exe <original.exe>` on a VM
   with `C:\dgps4-cache\original` to re-confirm signature anchors (not possible
   here). Keep `gen_bar_rules_data.py --check` and
   `validate_bar_state_machine.py` in the p15 gate (both PASS today).
5. Optional drift guard: add a check/test that cross-references
   `hook_registry()`/`unresolved_mechanics()` ids against
   `tools/gameplay/bar_rules_units.json` statuses (agent-5's parallel p15
   audit covers register counts; a status cross-check would catch future
   resolved-vs-hook drift automatically).
