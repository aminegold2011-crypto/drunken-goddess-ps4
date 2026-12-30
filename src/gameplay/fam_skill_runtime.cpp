// Recovered Fam/skill runtime implementation (task p08 recovery, p16 port).
//
// Reference model: tools/gameplay/fam_runtime_model.py (executable, bit-exact).
// Native evidence: analysis/gameplay/fam_runtime_recovered.json.
//
// Integer widths, float32 rounding, clamping and branch ordering below are
// kept identical to the reference model so the 136 committed p08 vectors
// match bit-for-bit.
#include "gameplay/fam_skill_runtime.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstring>
#include <limits>
#include <utility>

namespace dg::gameplay::fam {
namespace {

std::int32_t i32_from_bits(std::uint32_t bits) {
  std::int32_t out = 0;
  std::memcpy(&out, &bits, sizeof(out));
  return out;
}

float f32_from_bits(std::uint32_t bits) {
  float out = 0.0f;
  std::memcpy(&out, &bits, sizeof(out));
  return out;
}

std::int32_t wrap_i32(std::int64_t value) {
  return i32_from_bits(static_cast<std::uint32_t>(
      static_cast<std::uint64_t>(value) & 0xFFFFFFFFu));
}

// x86-64 `cvtsd2si r64, xmm` with the default round-to-nearest-even MXCSR
// mode: NaN or any value outside [-2^63, 2^63) produces the integer
// indefinite value 0x8000000000000000 (INT64_MIN).  Used by
// GetCurrentFamAlcoholMax (0x144df0ea1).
std::int64_t cvtsd2si_rne_i64(double value) noexcept {
  constexpr double kTwoPow63 = 9223372036854775808.0;
  if (!(value >= -kTwoPow63 && value < kTwoPow63)) {
    return std::numeric_limits<std::int64_t>::min();
  }
  return static_cast<std::int64_t>(std::llrint(value));
}

const std::map<int, int>::const_iterator find_count(
    const std::map<int, int>& counts, int drink_id) {
  return counts.find(drink_id);
}

}  // namespace

const char* fam_trick_category_name(int category) noexcept {
  switch (category) {
    case 0:
      return "None";
    case 1:
      return "Bottle";
    case 2:
      return "Rule";
    case 3:
      return "Card";
    default:
      return "Unknown";
  }
}

int fam_cutin_category_from_string(std::string_view category) noexcept {
  const std::size_t pos = category.rfind("::");
  if (pos != std::string_view::npos) {
    category = category.substr(pos + 2);
  }
  if (category == "Bottle") {
    return 1;
  }
  if (category == "Rule") {
    return 2;
  }
  if (category == "Card") {
    return 3;
  }
  return 0;
}

std::string fam_cutin_key_for_category(int category) {
  switch (category) {
    case 1:
      return "Bottle";
    case 2:
      return "Rule";
    case 3:
      return "Card";
    case 4:
      return "BottleBottle";
    case 5:
      return "BottleRule";
    case 6:
      return "BottleCard";
    case 7:
      return "RuleRule";
    case 8:
      return "RuleCard";
    case 9:
      return "CardCard";
    default:
      return {};
  }
}

// ---------------------------------------------------------------------------
// Eligibility - 0x144dcda50 outer, 0x144dce0f0 inner
// ---------------------------------------------------------------------------

bool fam_skill_item_eligible_inner(
    const FamSkillEligibility& item,
    const std::vector<FamUnlockedDrink>& unlocked_drinks) {
  const int req_special = item.required_unlocked_special_drink_count;
  if (req_special <= 0 && item.required_unlocked_drink_ids.empty()) {
    return true;
  }
  if (req_special > 0) {
    // Distinct DrinkID of enabled, special, non-draw-only-by-transform drinks.
    std::vector<int> seen;
    for (const FamUnlockedDrink& drink : unlocked_drinks) {
      if (!drink.enabled || !drink.is_special ||
          drink.draw_only_by_transform) {
        continue;
      }
      if (std::find(seen.begin(), seen.end(), drink.drink_id) == seen.end()) {
        seen.push_back(drink.drink_id);
      }
    }
    if (static_cast<int>(seen.size()) < req_special) {
      return false;
    }
  }
  if (!item.required_unlocked_drink_ids.empty()) {
    for (int required_id : item.required_unlocked_drink_ids) {
      bool present = false;
      for (const FamUnlockedDrink& drink : unlocked_drinks) {
        if (drink.drink_id == required_id) {
          present = true;
          break;
        }
      }
      if (!present) {
        return false;
      }
    }
  }
  return true;
}

bool fam_skill_item_eligible(
    const FamSkillEligibility& item,
    const std::vector<FamUnlockedDrink>& unlocked_drinks,
    int fam_alcohol, int fam_alcohol_max,
    bool ignore_alcohol_condition) {
  if (!fam_skill_item_eligible_inner(item, unlocked_drinks)) {
    return false;
  }
  const int req_pct = item.required_fam_alcohol_percent;
  if (ignore_alcohol_condition || req_pct <= 0) {
    return true;
  }
  if (fam_alcohol_max <= 0) {
    return false;
  }
  return static_cast<std::int64_t>(fam_alcohol) * 100 >=
         static_cast<std::int64_t>(req_pct) * fam_alcohol_max;
}

// ---------------------------------------------------------------------------
// Weight scaling - 0x144ded240
// ---------------------------------------------------------------------------

float fam_weight_scaling(int mode, int fam_alcohol, int fam_alcohol_max) {
  const int masked = mode & 0xFF;
  if (masked == 0) {
    return 1.0f;
  }
  if (masked == 1) {
    if (fam_alcohol_max <= 0) {
      return 0.0f;
    }
    const float num = static_cast<float>(fam_alcohol);
    const float den = static_cast<float>(fam_alcohol_max);
    float ratio = num / den;
    ratio = std::min(std::max(ratio, 0.0f), 1.0f);
    return ratio;
  }
  if (masked == 2) {
    if (fam_alcohol_max <= 0) {
      return 1.0f;
    }
    if (static_cast<std::int64_t>(fam_alcohol) * 2 >= fam_alcohol_max) {
      return 2.0f;
    }
    return 1.0f;
  }
  return 1.0f;
}

// ---------------------------------------------------------------------------
// Weighted picker - 0x144df3e30
// ---------------------------------------------------------------------------

FamRngStep fam_rng_state_next(std::int32_t state) {
  const std::uint32_t u = static_cast<std::uint32_t>(state);
  const std::uint32_t s = u * 0x0BB38435u + 0x3619636Bu;
  const std::uint32_t bits = (s >> 9) | 0x3F800000u;
  const float unit = f32_from_bits(bits) - 1.0f;
  return FamRngStep{i32_from_bits(s), unit};
}

FamWeightedPickResult fam_weighted_pick(
    const std::vector<float>& raw_weights,
    const std::vector<float>& difficulty_multipliers,
    std::optional<std::int32_t> rng_state,
    std::optional<int> rand15) {
  const std::size_t count = raw_weights.size();
  std::vector<float> scaled(count, 0.0f);
  float sum_raw = 0.0f;
  float sum_scaled = 0.0f;
  for (std::size_t i = 0; i < count; ++i) {
    const float wf = raw_weights[i];
    sum_raw = sum_raw + wf;
    const float mult =
        i < difficulty_multipliers.size() ? difficulty_multipliers[i] : 1.0f;
    const float eff = wf * mult;
    scaled[i] = eff;
    sum_scaled = sum_scaled + eff;
  }
  std::vector<float> weights;
  float total = 0.0f;
  if (sum_scaled > 0.0f) {
    weights = scaled;
    total = sum_scaled;
  } else if (sum_raw > 0.0f) {
    weights = raw_weights;
    total = sum_raw;
  } else {
    return FamWeightedPickResult{false, 0, rng_state.value_or(0)};
  }

  std::int32_t new_state = rng_state.value_or(0);
  float roll = 0.0f;
  if (rng_state.has_value()) {
    const FamRngStep step = fam_rng_state_next(*rng_state);
    new_state = step.state;
    roll = step.unit * total;
  } else {
    const int r15 = rand15.value_or(0);
    const float unit =
        static_cast<float>(r15 & 0x7FFF) * (1.0f / 32768.0f);
    roll = unit * total;
  }
  float cumulative = 0.0f;
  for (std::size_t i = 0; i < count; ++i) {
    if (weights[i] > 0.0f) {
      cumulative = cumulative + weights[i];
      if (roll <= cumulative) {
        return FamWeightedPickResult{true, i, new_state};
      }
    }
  }
  return FamWeightedPickResult{false, 0, new_state};
}

// ---------------------------------------------------------------------------
// Cut-in category combiner - 0x144dce340
// ---------------------------------------------------------------------------

int combine_cutin_categories(
    const std::vector<std::optional<int>>& categories) {
  int cats[2] = {0, 0};
  int cat_count = 0;
  int non_null = 0;
  for (const std::optional<int>& category : categories) {
    if (!category.has_value()) {
      continue;
    }
    ++non_null;
    if (cat_count < 2) {
      cats[cat_count++] = static_cast<int>(
          static_cast<std::uint8_t>(static_cast<unsigned int>(*category)));
    }
  }
  const int a = cats[0];
  const int b = cat_count > 1 ? cats[1] : 0;
  if (non_null >= 2 && ((a == 0) != (b == 0))) {
    return 0;
  }
  const int lo = a <= b ? a : b;
  const int hi = a <= b ? b : a;
  if (lo == 0) {
    if (hi == 1) {
      return 1;
    }
    if (hi == 2) {
      return 2;
    }
    if (hi == 3) {
      return 3;
    }
    return 0;
  }
  if (lo == 1) {
    if (hi == 1) {
      return 4;
    }
    if (hi == 2) {
      return 5;
    }
    return 6;
  }
  if (lo == 2) {
    return hi == 2 ? 7 : 8;
  }
  return 9;
}

// ---------------------------------------------------------------------------
// Comparators and cut-in conditions - 0x144d61630 / 0x14448d300 /
// 0x144d91840 / 0x144d91720
// ---------------------------------------------------------------------------

bool fam_compare_op(int op, std::int64_t lhs, std::int64_t rhs) noexcept {
  switch (op & 0xFF) {
    case 0:
      return lhs == rhs;
    case 1:
      return lhs != rhs;
    case 2:
      return lhs < rhs;
    case 3:
      return lhs <= rhs;
    case 4:
      return lhs > rhs;
    case 5:
      return lhs >= rhs;
    default:
      return false;
  }
}

bool fam_trick_cutin_evaluate(int computed_category, int op,
                              int rhs) noexcept {
  return fam_compare_op(op, computed_category, rhs);
}

bool fam_table_level_evaluate(int table_level, int op, int rhs) noexcept {
  return fam_compare_op(op, table_level, rhs);
}

const char* fam_cutin_script_branch(int computed_category) noexcept {
  return fam_compare_op(0, computed_category, 0) ? "fullscreen_movie"
                                                : "in_scene_cutin";
}

// ---------------------------------------------------------------------------
// Fam rule gauge - 0x144df1660 / 0x144df1650 / 0x144df2790 / 0x144df71f0 /
//                  0x144deb110 / 0x144df5cd0
// ---------------------------------------------------------------------------

int FamRuleGauge::max_value() const noexcept {
  return max_field > 1 ? max_field : 1;
}

bool FamRuleGauge::is_full() const noexcept {
  return gauge >= max_value();
}

void FamRuleGauge::set(int value) {
  const int m = max_value();
  const int clamped = std::max(0, std::min(value, m));
  if (clamped != gauge) {
    gauge = clamped;
    broadcasts.push_back(FamGaugeBroadcast{gauge, m});
  }
}

void FamRuleGauge::add(int delta) {
  if (delta <= 0) {
    return;
  }
  const int m = max_value();
  const std::int64_t total =
      static_cast<std::int64_t>(gauge) + overflow + delta;
  const std::int64_t diff = total - m;
  if (diff < 0) {
    overflow = 0;
  } else if (diff > std::numeric_limits<std::int32_t>::max()) {
    overflow = std::numeric_limits<std::int32_t>::max();
  } else {
    overflow = static_cast<int>(diff);
  }
  set(total < m ? static_cast<int>(total) : m);
}

void FamRuleGauge::reset() {
  const int m = max_value();
  if (gauge >= m && overflow > 0) {
    const int carry = std::min(m, overflow);
    overflow -= carry;
    set(carry);
  } else {
    overflow = 0;
    set(0);
  }
}

// ---------------------------------------------------------------------------
// Blessing - 0x144df1060 / 0x144df0bb0 / 0x144dec630
// ---------------------------------------------------------------------------

int fam_drink_blessing_count(const std::map<int, int>& counts,
                             int drink_id) {
  const auto it = find_count(counts, drink_id);
  return it == counts.end() ? 0 : it->second;
}

int fam_blessed_alcohol(const std::map<int, int>& counts,
                        const FamDrinkBlessingData& drink) {
  const int count = fam_drink_blessing_count(counts, drink.drink_id);
  const int applied = drink.applied_blessing_count;
  const int capped = std::min(count, kFamBlessingCountCap);
  int shift = capped - applied;
  if (shift < 0) {
    shift = 0;
  }
  if (shift > kFamBlessingCountCap) {
    shift = kFamBlessingCountCap;
  }
  std::int32_t value = wrap_i32(drink.alcohol);
  for (int i = 0; i < shift; ++i) {
    value = wrap_i32(static_cast<std::int64_t>(value) +
                     static_cast<std::int64_t>(value));
  }
  return value;
}

FamBlessDrinkResult fam_bless_drink_by_id(
    std::map<int, int>& counts, int drink_id,
    std::vector<FamDrinkBlessingData>& drinks, int owner_id) {
  const auto it = counts.find(drink_id);
  const int old_count = it == counts.end() ? 0 : it->second;
  if (old_count >= kFamBlessingCountCap) {
    return FamBlessDrinkResult{0, old_count};
  }
  const int new_count = old_count + 1;
  counts[drink_id] = new_count;
  int updated = 0;
  for (FamDrinkBlessingData& drink : drinks) {
    if (drink.drink_id != drink_id || drink.owner_id != owner_id) {
      continue;
    }
    if ((drink.flags & kFamBlessingSkipFlags) != 0) {
      continue;
    }
    if (drink.skip_applied) {
      continue;
    }
    const int cap = std::min(new_count, kFamBlessingCountCap);
    const int old_applied = drink.applied_blessing_count;
    if (old_applied >= cap) {
      continue;
    }
    std::int32_t value = wrap_i32(drink.alcohol);
    for (int i = 0; i < cap - old_applied; ++i) {
      value = wrap_i32(static_cast<std::int64_t>(value) +
                       static_cast<std::int64_t>(value));
      value = std::max(-99, std::min(99, value));
    }
    drink.alcohol = value;
    drink.applied_blessing_count = cap;
    ++updated;
  }
  return FamBlessDrinkResult{updated, new_count};
}

// ---------------------------------------------------------------------------
// Costs - 0x144decd20 / 0x144df1400 / 0x144df0c30
// ---------------------------------------------------------------------------

int fam_cost_scaler(std::int64_t value, double multiplier_b,
                    double multiplier_c) {
  // Native 0x144decd20 ABI: xmm0 = double value, xmm1 = float b
  // (priceScale), xmm2 = float c (multiplier).  The public C++ API widens
  // the two float parameters to double, so round them back to float32
  // exactly as the native prologue's `cvtss2sd` sees them.
  const float b_f = static_cast<float>(multiplier_b);
  const float c_f = static_cast<float>(multiplier_c);
  double b = static_cast<double>(b_f);
  double c = static_cast<double>(c_f);
  // Both invalid inputs fall back to the constant at 0x146926338 = 1.0f
  // (`! _finite((double)x) || x < 0.0f`), not 0.9 for c.
  if (!std::isfinite(b) || b < 0.0) {
    b = 1.0;
  }
  if (!std::isfinite(c) || c < 0.0) {
    c = 1.0;
  }
  // mulsd xmm2, xmm10 (double(b) * double(value)); mulsd xmm2, xmm0 (c)
  const double product = (b * static_cast<double>(value)) * c;
  // roundpd floor -> minsd(result, 0x14695a190 = 2147483647.0) ->
  // maxsd(result, 0.0) -> cvttsd2si eax.  SSE MIN/MAX return the second
  // operand when either input is NaN, hence the negated comparisons.
  double result = std::floor(product);
  if (!(result < 2147483647.0)) {
    result = 2147483647.0;
  }
  if (!(result > 0.0)) {
    result = 0.0;
  }
  return static_cast<int>(result);
}

int fam_rule_change_cost(const FamRuleChangeCostInput& input) {
  if (input.has_combo_or_partner && input.level_has_combos) {
    const std::int64_t cost =
        input.combo_cost_cached == -1 ? input.combo_cost_lookup
                                      : input.combo_cost_cached;
    return fam_cost_scaler(std::max<std::int64_t>(cost, 0),
                           input.price_scale, input.fam_rule_change_mult);
  }
  const std::int64_t base =
      std::max<std::int64_t>(input.base_change_cost, 0);
  std::int64_t count = static_cast<std::int64_t>(input.change_count) + 1;
  if (count < 0) {
    count = 0;
  }
  return fam_cost_scaler(count * base, input.price_scale,
                         input.fam_rule_change_mult);
}

FamRerollCostResult fam_reroll_cost(const FamRerollCostInput& input) {
  const std::int64_t base = std::max(input.base_cost, 0);
  const std::int64_t count = std::max(input.change_count, 0);
  std::int64_t delta = 0;
  int new_max = 0;
  if (input.cache_epoch == input.current_epoch && count >= input.cached_max) {
    // Native 0x144df0c67..0x144df0c87 jge path skips both cache stores; the
    // +0x670 cached max stays at cached_max (erratum D1, p87 agent-11).
    delta = count - input.cached_max;
    new_max = input.cached_max;
  } else {
    delta = 0;
    new_max = static_cast<int>(count);
  }
  const int free_count = std::max(input.free_count, 0);
  const std::int64_t effective = std::max<std::int64_t>(delta - free_count, 0);
  const int cost = fam_cost_scaler(effective * base, input.price_scale,
                                   input.reroll_mult);
  return FamRerollCostResult{cost, input.current_epoch, new_max};
}

int fam_current_alcohol_max(std::optional<int> round_fam_alcohol_max,
                            float difficulty_multiplier) {
  if (!round_fam_alcohol_max.has_value()) {
    return kFamAlcoholMaxFallback;
  }
  // Native 0x144df0df0 arithmetic tail (0x144df0e5c..0x144df0eaf):
  //   mult = difficulty->[+0x48] (float)
  //   if (!_finite((double)mult) || mult < 0.0f) mult = 1.0f;
  //   base = (int)round->[+0x8]                (int32, NOT via float32)
  //   xmm1 = ((double)mult + (double)mult) * (double)base;  // cvtdq2pd
  //   xmm1 -= 0.5;
  //   rax = cvtsd2si(xmm1);  // int64 round-to-nearest-even
  //   rax >>= 1;             // sar rax,1 (arithmetic)
  //   if (rax < 1) return 1; // cmp rax,rbp(1); cmovl eax,ebp
  //   return low32(rax);
  float mult = difficulty_multiplier;
  if (!std::isfinite(static_cast<double>(mult)) || mult < 0.0f) {
    mult = 1.0f;
  }
  const double doubled_mult =
      static_cast<double>(mult) + static_cast<double>(mult);
  const double base = static_cast<double>(*round_fam_alcohol_max);
  // Keep mulsd and subsd as two separate double roundings (no FMA).
  volatile double product = doubled_mult * base;
  const double shifted = product - 0.5;
  std::int64_t rounded = cvtsd2si_rne_i64(shifted);
  rounded >>= 1;
  if (rounded < 1) {
    return 1;
  }
  return i32_from_bits(
      static_cast<std::uint32_t>(static_cast<std::uint64_t>(rounded)));
}

// ---------------------------------------------------------------------------
// Skill selector - 0x144df6270 / 0x144df35a0
// ---------------------------------------------------------------------------

FamSelectorResult select_fam_skill(
    const std::vector<FamSelectorItem>& items,
    const std::vector<FamSelectorCombo>& combos,
    const std::vector<FamUnlockedDrink>& unlocked_drinks,
    int fam_alcohol, int fam_alcohol_max,
    const FamSelectorDifficulty& diff,
    const FamSelectorParams& params) {
  const auto eligible_for = [&](const FamSelectorItem& item) {
    const FamSkillEligibility elig{
        item.required_unlocked_special_drink_count,
        item.required_unlocked_drink_ids,
        item.required_fam_alcohol_percent,
    };
    const bool ignore =
        std::find(diff.ignore_ids.begin(), diff.ignore_ids.end(), item.id) !=
        diff.ignore_ids.end();
    return fam_skill_item_eligible(elig, unlocked_drinks, fam_alcohol,
                                   fam_alcohol_max, ignore);
  };
  const auto item_weight_multiplier = [&](int item_id) -> float {
    const auto it = diff.item_weight_mult.find(item_id);
    return it == diff.item_weight_mult.end() ? 1.0f : it->second;
  };
  const auto combo_weight_multiplier = [&](int item_id) -> float {
    const auto it = diff.combo_weight_mult.find(item_id);
    return it == diff.combo_weight_mult.end() ? 1.0f : it->second;
  };

  struct SingleEntry {
    std::size_t item_index = 0;
    float weight = 0.0f;
  };
  std::vector<SingleEntry> singles;
  for (std::size_t i = 0; i < items.size(); ++i) {
    const FamSelectorItem& item = items[i];
    const float w = item.weight;
    if (!std::isfinite(w) || w <= 0.0f) {
      continue;
    }
    if (!item.enabled) {
      continue;
    }
    if (!eligible_for(item)) {
      continue;
    }
    float scaled =
        fam_weight_scaling(item.weight_scaling, fam_alcohol, fam_alcohol_max) *
        w;
    if (!std::isfinite(scaled) || scaled < 0.0f) {
      scaled = 0.0f;
    }
    singles.push_back(SingleEntry{i, scaled});
  }

  const auto weighted_pick_index = [](const std::vector<float>& weights,
                                      int rand15) -> int {
    std::vector<float> ones(weights.size(), 1.0f);
    const FamWeightedPickResult pick =
        fam_weighted_pick(weights, ones, std::nullopt, rand15);
    return pick.found ? static_cast<int>(pick.index) : -1;
  };

  const auto try_combo = [&]() -> std::optional<FamSelectorResult> {
    struct ComboEntry {
      bool random_pair = false;
      std::size_t item_index = 0;
      std::size_t partner_index = 0;
      bool has_partner = false;
      float weight = 0.0f;
      int change_cost = -1;
    };
    std::vector<ComboEntry> entries;
    for (const FamSelectorCombo& combo : combos) {
      const float combo_w = combo.weight;
      const float scale = fam_weight_scaling(combo.weight_scaling, fam_alcohol,
                                             fam_alcohol_max);
      const float w = combo_w * scale;
      if (!std::isfinite(w) || w <= 0.0f) {
        continue;
      }
      if (combo.b_random_pair) {
        if (singles.size() < 2) {
          continue;
        }
        ComboEntry entry;
        entry.random_pair = true;
        entry.weight = w;
        entries.push_back(entry);
        continue;
      }
      if (combo.item_index < 0 ||
          static_cast<std::size_t>(combo.item_index) >= items.size()) {
        continue;
      }
      const std::size_t item_index = static_cast<std::size_t>(combo.item_index);
      const FamSelectorItem& item = items[item_index];
      if (!item.enabled || !eligible_for(item)) {
        continue;
      }
      bool has_partner = combo.partner_index >= 0;
      std::size_t partner_index = 0;
      const FamSelectorItem* partner = nullptr;
      if (has_partner) {
        if (static_cast<std::size_t>(combo.partner_index) >= items.size()) {
          continue;
        }
        partner_index = static_cast<std::size_t>(combo.partner_index);
        partner = &items[partner_index];
        if (!partner->enabled || partner == &item ||
            !eligible_for(*partner)) {
          continue;
        }
      }
      // Native combo eligibility takes item+partner pointers from the level
      // list; forced re-roll mode only considers combos with a partner.
      if (params.force_combo_attempt && !has_partner) {
        continue;
      }
      const float item_m = item_weight_multiplier(item.id);
      float inner = item_m;
      if (has_partner) {
        inner = item_m * combo_weight_multiplier(partner->id);
      }
      ComboEntry entry;
      entry.random_pair = false;
      entry.item_index = item_index;
      entry.partner_index = partner_index;
      entry.has_partner = has_partner;
      entry.weight = w * inner;
      entry.change_cost = combo.change_cost;
      entries.push_back(entry);
    }
    if (entries.empty()) {
      return std::nullopt;
    }
    std::vector<float> weights;
    weights.reserve(entries.size());
    for (const ComboEntry& entry : entries) {
      weights.push_back(entry.weight);
    }
    const int chosen = weighted_pick_index(weights, params.rand15_combo);
    if (chosen < 0) {
      return std::nullopt;
    }
    const ComboEntry& entry = entries[static_cast<std::size_t>(chosen)];
    if (!entry.random_pair) {
      FamSelectorResult result;
      result.item_id = items[entry.item_index].id;
      if (entry.has_partner) {
        result.partner_id = items[entry.partner_index].id;
      }
      result.is_combo = true;
      result.combo_cost = entry.change_cost;
      return result;
    }
    if (singles.size() < 2) {
      return std::nullopt;
    }
    std::size_t picked_items[2] = {0, 0};
    for (int pick_index = 0; pick_index < 2; ++pick_index) {
      std::vector<float> single_weights;
      single_weights.reserve(singles.size());
      for (const SingleEntry& single : singles) {
        single_weights.push_back(single.weight);
      }
      const int picked = weighted_pick_index(
          single_weights, params.rand15_single + pick_index);
      if (picked < 0) {
        return std::nullopt;
      }
      picked_items[pick_index] =
          singles[static_cast<std::size_t>(picked)].item_index;
    }
    if (picked_items[0] == picked_items[1]) {
      return std::nullopt;
    }
    FamSelectorResult result;
    result.item_id = items[picked_items[0]].id;
    result.partner_id = items[picked_items[1]].id;
    result.is_combo = true;
    result.combo_cost = -1;
    return result;
  };

  const auto single_pick = [&]() -> std::optional<int> {
    if (singles.empty()) {
      return std::nullopt;
    }
    std::vector<float> weights;
    weights.reserve(singles.size());
    for (const SingleEntry& single : singles) {
      weights.push_back(single.weight);
    }
    const int picked = weighted_pick_index(weights, params.rand15_single);
    if (picked < 0) {
      return std::nullopt;
    }
    return items[singles[static_cast<std::size_t>(picked)].item_index].id;
  };

  bool try_combo_now = params.force_combo_attempt;
  if (!try_combo_now && !singles.empty() && !combos.empty() &&
      diff.combo_chance > 0.0) {
    float chance = static_cast<float>(diff.combo_chance);
    chance = std::min(std::max(chance, 0.0f), 1.0f);
    float ratio = 0.0f;
    if (fam_alcohol_max > 0) {
      ratio = static_cast<float>(fam_alcohol) /
              static_cast<float>(fam_alcohol_max);
      ratio = std::min(std::max(ratio, 0.0f), 1.0f);
    }
    chance = chance * ratio;
    if (chance > 0.0f) {
      const float roll =
          static_cast<float>(params.rand15_combo & 0x7FFF) *
          (1.0f / 32768.0f);
      if (chance > roll) {
        try_combo_now = true;
      }
    }
  }
  if (try_combo_now) {
    const std::optional<FamSelectorResult> picked = try_combo();
    if (picked.has_value()) {
      return *picked;
    }
  }
  FamSelectorResult result;
  result.item_id = single_pick();
  result.partner_id = std::nullopt;
  result.is_combo = false;
  result.combo_cost = -1;
  return result;
}

// ---------------------------------------------------------------------------
// Generated cooked-data catalog + lookup helpers
// ---------------------------------------------------------------------------
#include "fam_skill_runtime_data.inc"

const RecoveredFamSkillItem* find_recovered_fam_skill_item(int id) {
  for (const RecoveredFamSkillItem& item : recovered_fam_skill_items()) {
    if (item.skill_item_id == id) {
      return &item;
    }
  }
  return nullptr;
}

bool recovered_fam_skill_enabled(int id) {
  const RecoveredFamSkillItem* item = find_recovered_fam_skill_item(id);
  return item != nullptr && item->enabled;
}

bool recovered_fam_skill_in_main_rule(int id) {
  const RecoveredFamSkillItem* item = find_recovered_fam_skill_item(id);
  return item != nullptr && item->in_main_game_rule_list;
}

bool recovered_fam_skill_in_suggest_switch(int id) {
  const RecoveredFamSkillItem* item = find_recovered_fam_skill_item(id);
  return item != nullptr && item->in_suggest_switch;
}

std::vector<int> recovered_fam_suggest_switch_ids() {
  std::vector<int> ids;
  for (const RecoveredFamSkillItem& item : recovered_fam_skill_items()) {
    if (item.in_suggest_switch) {
      ids.push_back(item.skill_item_id);
    }
  }
  return ids;
}

const RecoveredGameLevel* find_recovered_game_level(int level_index) {
  for (const RecoveredGameLevel& level : recovered_game_levels()) {
    if (level.level_index == level_index) {
      return &level;
    }
  }
  return nullptr;
}

const RecoveredDrink* find_recovered_drink(int drink_id) {
  for (const RecoveredDrink& drink : recovered_drinks()) {
    if (drink.drink_id == drink_id) {
      return &drink;
    }
  }
  return nullptr;
}

}  // namespace dg::gameplay::fam
