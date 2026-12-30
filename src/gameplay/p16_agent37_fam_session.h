// p16 agent-37: recovered Fam follow-up adapter for the main-game session.
//
// Replaces the remaining clean-room bar:: Fam helpers in main_game_session.cpp
// that have complete recovered evidence:
//   * gauge advancement      -> fam::FamRuleGauge (AddFamRuleGauge 0x144deb110,
//                               SetFamRuleGaugeClamped 0x144df71f0, default max
//                               GetFamRuleGaugeMax 0x144df1660 = 3) and the
//                               recovered MultiplyGlassAlcohol gauge multiplier
//                               (handler 0x144dd4630 -> SetGaugeMultiplier
//                               0x144df7260 [+0x638]/[+0x63c] ->
//                               OnBartenderDrinkedForFamRuleGauge 0x144df2fa0)
//   * reroll spend multiplier -> recovered BCS_FamSkillAbility_MultiplyCostCoin
//                               item magnitude (rule 0001 = 2, rule 0002 = 3)
//                               through fam::fam_cost_scaler (CostScaler
//                               0x144decd20)
//   * Femme's Blessing        -> 0x144dd55f0 comparator and 0x144deb260 max
//                               down, rule 0017 text amount 10
//
// Rule 0001 and rule 0002 both ship a BCS_FamSkillAbility_MultiplyGlassAlcohol
// effect (EventMagnitude 2.0 / 3.0). The native handler installs
// max(round_half_even(2 * magnitude + 0.5) >> 1, 1) as the subsystem gauge
// multiplier (+0x638) and gates it on the weak item pointer (+0x63c); the
// drink-gauge handler multiplies the non-null Fam drinks count by that
// multiplier. Rule 0002's localized text (SYS_01RUL_02_01) only mentions the
// next-turn trigger, but the shipped effect magnitude still triples the gauge
// gain. The rule 0002 next-turn trigger remains caller policy.
//
// Independent exe check for this slice:
//   PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe 0x144dd5791..0x144dd57a4
//     mov eax, [rbx+0x504]        ; famAcc
//     mov byte [rbx+0x50a], 1     ; latch fired
//     cmp [rbx+0x500], eax        ; playerAcc vs famAcc
//     jg  skip                    ; skip iff playerAcc > famAcc
//   => trigger iff playerAcc <= famAcc (tie and zero/zero inclusive).
//   0x144dd57a6..0x144dd57af passes [rbx+0x4e8] (amount) to 0x144deb260.
// The earlier p08 fam_runtime_recovered.json runtime_model.femme summary and
// 0x144dd55f0 semantics inverted this as "only apply when playerAcc>famAcc";
// p16 agent-21 corrected both (dossier sha256 86e603aa...6760d70, 136,997 B;
// p87 D1/D2 errata updated it to cd39ced1...4f34e8, 137,106 B)
// to match the disassembly and SYS_01RUL_17_01 ("Unless you drink alcohol
// stronger than Femme's ..."), which agree on <=.
#pragma once

#include <functional>

namespace dg::gameplay::session::p16_agent37 {

// ---------------------------------------------------------------------------
// Recovered Fam rule identity / caller policy predicates
// ---------------------------------------------------------------------------
// True iff the cooked recovered catalog has the rule item and it is enabled
// (rules 5, 10 and 16 are disabled in the shipped data).
bool fam_session_rule_enabled(int rule_id);

// Rule 0001 ("Double"): SYS_01RUL_01_01 doubles gauge progress.
bool fam_session_rule_doubles_gauge_progress(int rule_id);

// Recovered MultiplyGlassAlcohol gauge multiplier: enabled item effect
// magnitude -> max(round_half_even(2 * magnitude + 0.5) >> 1, 1)
// (rule 0001 => 2, rule 0002 => 3, all other rules => 1).
int fam_session_rule_gauge_multiplier(int rule_id);

// Rule 0002 ("Triple"): SYS_01RUL_02_01 triggers Femme's Deception next turn.
bool fam_session_rule_forces_next_turn(int rule_id);

// Rule 0017 ("Femme's Blessing").
bool fam_session_rule_is_femme_blessing(int rule_id);

// ---------------------------------------------------------------------------
// Gauge - 0x144deb110 AddFamRuleGauge / 0x144df71f0 clamp / 0x144df1660 max
// ---------------------------------------------------------------------------
struct FamGaugeReference {
  int progress_after = 0;
  bool trigger_due = false;
};

// Mirrors bar::RuleHooks::fam_rule_trigger so the session can forward any
// existing policy hook without this adapter depending on bar_rules.h.
using FamGaugeHook = std::function<FamGaugeReference(
    int progress_before, int glasses_drunk_by_fam, int active_fam_rule_id,
    const FamGaugeReference& reference)>;

struct FamGaugeStepResult {
  int progress_after = 0;
  bool trigger_due = false;
  bool forced_next_turn = false;
  int step_multiplier = 1;
  // Raw recovered gauge fields after the add (gauge clamps to max_field=3,
  // overflow carries the excess; progress_after is overflow once full).
  int gauge_field_after = 0;
  int overflow_after = 0;
};

// Adds glasses_drunk_by_fam * fam_session_rule_gauge_multiplier(rule) to the
// gauge using the recovered FamRuleGauge clamp/overflow arithmetic (rule 0001
// x2, rule 0002 x3). The resulting progress_after/trigger_due are passed
// through hook when present.
FamGaugeStepResult advance_fam_session_gauge(
    int progress_before, int glasses_drunk_by_fam, int active_fam_rule_id,
    const FamGaugeHook& hook = {});

// ---------------------------------------------------------------------------
// Cost - recovered MultiplyCostCoin magnitude through CostScaler 0x144decd20
// ---------------------------------------------------------------------------
// Recovered enabled item effect magnitude (delegates to p16_agent12's
// recovered-catalog lookup): rule 0001 => 2, rule 0002 => 3, else 1.
int fam_session_rule_coin_multiplier(int rule_id);

// Applies the recovered coin multiplier to a non-negative base spend through
// fam::fam_cost_scaler (floor((1.0 * max(base,0)) * multiplier), clamped to
// [0, INT32_MAX]). Session rerolls pass the CDO base cost 10; the native
// GetRerollCost epoch/cache/free-reroll path is not wired (see report).
int fam_session_spend_cost(int base_cost, int active_fam_rule_id);

// ---------------------------------------------------------------------------
// Femme's Blessing - 0x144dd55f0 comparator / 0x144deb260 max down
// ---------------------------------------------------------------------------
struct FemmeBlessingOutcome {
  bool triggered = false;
  int player_alcohol_max_after = 0;
};

// Native 0x144deb260 AddMaxDownAndSetPlayerMax arithmetic: amount <= 0 is a
// no-op; cumulative = min(INT32_MAX, cumulative + amount); result =
// clamp(base_max - cumulative, 0, INT32_MAX).
int fam_femme_max_down(int base_max, int cumulative_max_down, int amount);

// Active rule must be rule 0017. Reference predicate is player_glass_abv <=
// fam_glass_abv; when triggered the max decreases by 10 through
// fam_femme_max_down(player_alcohol_max, 0, 10). Optional trigger_override
// mirrors bar::RuleHooks::femme_blessing_triggers (receives the reference).
FemmeBlessingOutcome evaluate_fam_session_femme_blessing(
    int active_fam_rule_id, int player_glass_abv, int fam_glass_abv,
    int player_alcohol_max,
    const std::function<bool(int player_glass_abv, int fam_glass_abv,
                             bool reference)>& trigger_override = {});

}  // namespace dg::gameplay::session::p16_agent37
