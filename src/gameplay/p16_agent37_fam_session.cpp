// p16 agent-37: recovered Fam follow-up adapter for the main-game session.
#include "gameplay/p16_agent37_fam_session.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <limits>

#include "gameplay/fam_skill_runtime.h"
#include "gameplay/p16_agent12_fam_session.h"

namespace dg::gameplay::session::p16_agent37 {

namespace {

bool recovered_rule_enabled(int rule_id) {
  const fam::RecoveredFamSkillItem* item =
      fam::find_recovered_fam_skill_item(rule_id);
  return item != nullptr && item->enabled;
}

}  // namespace

bool fam_session_rule_enabled(int rule_id) {
  return recovered_rule_enabled(rule_id);
}

bool fam_session_rule_doubles_gauge_progress(int rule_id) {
  return rule_id == 1 && recovered_rule_enabled(rule_id);
}

int fam_session_rule_gauge_multiplier(int rule_id) {
  const fam::RecoveredFamSkillItem* item =
      fam::find_recovered_fam_skill_item(rule_id);
  if (item == nullptr || !item->enabled) {
    return 1;
  }
  int multiplier = 1;
  for (const fam::RecoveredFamSkillEffect& effect : item->effects) {
    if (effect.ability_class !=
            "BCS_FamSkillAbility_MultiplyGlassAlcohol" ||
        !effect.has_magnitude || !std::isfinite(effect.magnitude) ||
        effect.magnitude <= 0.0) {
      continue;
    }
    // 0x144dd4630: r8d = cvtss2si(2 * float(magnitude) + 0.5f) >> 1, min 1.
    const float scaled =
        (2.0f * static_cast<float>(effect.magnitude)) + 0.5f;
    int rounded = static_cast<int>(std::nearbyint(scaled)) >> 1;
    if (rounded < 1) {
      rounded = 1;
    }
    multiplier = rounded;
  }
  return multiplier;
}

bool fam_session_rule_forces_next_turn(int rule_id) {
  return rule_id == 2 && recovered_rule_enabled(rule_id);
}

bool fam_session_rule_is_femme_blessing(int rule_id) {
  return rule_id == 17 && recovered_rule_enabled(rule_id);
}

FamGaugeStepResult advance_fam_session_gauge(
    int progress_before, int glasses_drunk_by_fam, int active_fam_rule_id,
    const FamGaugeHook& hook) {
  FamGaugeStepResult out;
  const int clamped_before = std::max(0, progress_before);
  const int glasses = std::max(0, glasses_drunk_by_fam);
  out.step_multiplier =
      fam_session_rule_gauge_multiplier(active_fam_rule_id);

  fam::FamRuleGauge gauge;
  gauge.max_field = fam::kFamRuleGaugeDefaultMax;
  // Seed the recovered gauge/overflow pair with the persisted progress value.
  // Valid persisted progress is [0, max-1]; values >= max are split into the
  // clamped gauge plus overflow so the add arithmetic matches the legacy carry
  // formula for every non-negative input.
  const int max_gauge = gauge.max_value();
  gauge.gauge = std::min(clamped_before, max_gauge);
  gauge.overflow = clamped_before - gauge.gauge;
  gauge.add(glasses * out.step_multiplier);

  FamGaugeReference reference;
  reference.trigger_due = gauge.is_full();
  reference.progress_after =
      reference.trigger_due ? gauge.overflow : gauge.gauge;
  out.gauge_field_after = gauge.gauge;
  out.overflow_after = gauge.overflow;

  FamGaugeReference applied = reference;
  if (hook) {
    applied = hook(clamped_before, glasses, active_fam_rule_id, reference);
  }
  out.progress_after = applied.progress_after;
  out.trigger_due = applied.trigger_due;
  out.forced_next_turn =
      fam_session_rule_forces_next_turn(active_fam_rule_id);
  return out;
}

int fam_session_rule_coin_multiplier(int rule_id) {
  return p16_agent12::fam_session_rule_coin_multiplier(rule_id);
}

int fam_session_spend_cost(int base_cost, int active_fam_rule_id) {
  const int multiplier =
      fam_session_rule_coin_multiplier(active_fam_rule_id);
  return fam::fam_cost_scaler(std::max(base_cost, 0), 1.0,
                              static_cast<double>(multiplier));
}

int fam_femme_max_down(int base_max, int cumulative_max_down, int amount) {
  if (amount <= 0) {
    return base_max;
  }
  const std::int64_t sum =
      static_cast<std::int64_t>(cumulative_max_down) +
      static_cast<std::int64_t>(amount);
  const std::int64_t cumulative =
      std::min<std::int64_t>(sum, std::numeric_limits<int>::max());
  const std::int64_t new_max =
      static_cast<std::int64_t>(base_max) - cumulative;
  if (new_max <= 0) {
    return 0;
  }
  if (new_max > std::numeric_limits<int>::max()) {
    return std::numeric_limits<int>::max();
  }
  return static_cast<int>(new_max);
}

FemmeBlessingOutcome evaluate_fam_session_femme_blessing(
    int active_fam_rule_id, int player_glass_abv, int fam_glass_abv,
    int player_alcohol_max,
    const std::function<bool(int, int, bool)>& trigger_override) {
  FemmeBlessingOutcome out;
  out.player_alcohol_max_after = player_alcohol_max;
  if (!fam_session_rule_is_femme_blessing(active_fam_rule_id)) {
    return out;
  }
  // 0x144dd5791..0x144dd57a4: trigger iff playerAcc <= famAcc.
  const bool reference = player_glass_abv <= fam_glass_abv;
  const bool triggered =
      trigger_override ? trigger_override(player_glass_abv, fam_glass_abv,
                                          reference)
                       : reference;
  out.triggered = triggered;
  if (!triggered) {
    return out;
  }
  // SYS_01RUL_17_01: Max Intoxication decreases by 10; native ability passes
  // the rule amount to AddMaxDownAndSetPlayerMax 0x144deb260.
  out.player_alcohol_max_after =
      fam_femme_max_down(player_alcohol_max, 0, 10);
  return out;
}

}  // namespace dg::gameplay::session::p16_agent37
