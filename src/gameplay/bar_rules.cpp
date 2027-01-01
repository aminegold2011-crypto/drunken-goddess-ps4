// Drunken Goddess Reflux PS4 port - clean-room bar, drink and skill-item rules (task g01).
//
// Implementation notes:
//   * Data tables are generated from the extracted JSON evidence by
//     tools/gameplay/gen_bar_rules_data.py (see bar_rules_data.inc header for
//     per-source SHA-256 hashes).
//   * Proven formulas (shipping-exe disassembly / Kismet bytecode) are free
//     functions with evidence_table() keys; their former hooks are recorded
//     as removed in hook_registry(). Every remaining ambiguous/untraced formula
//     is isolated behind RuleHooks and listed in unresolved_mechanics().
//     Reference behaviour is always documented next to the code.
//   * BarEvent::rule_id values are all keys in evidence_table(); unit tests
//     enforce that invariant on every trace produced by the rules.

#include "gameplay/bar_rules.h"

#include <algorithm>
#include <array>
#include <cmath>
#include <cstddef>
#include <cstdint>
#include <cstring>
#include <limits>
#include <stdexcept>
#include <string>
#include <utility>

namespace dg::gameplay::bar {
namespace {

#include "bar_rules_data.inc"

// ---------------------------------------------------------------------------
// Small internal helpers
// ---------------------------------------------------------------------------

bool contains_id(const std::vector<int>& values, int needle) {
  return std::find(values.begin(), values.end(), needle) != values.end();
}

std::vector<int> unique_sorted_ids(const std::vector<int>& values) {
  std::vector<int> out = values;
  std::sort(out.begin(), out.end());
  out.erase(std::unique(out.begin(), out.end()), out.end());
  return out;
}

// Reference weighted pick over positive weights. The roll is a uniform integer
// in [0, 1,000,000) scaled by the total weight; this is a host-side policy, not
// a claim about the original game's RNG (see RNG-POLICY in evidence_table()).
std::size_t weighted_pick(const std::vector<double>& weights, RandomSource& rng) {
  double total = 0.0;
  for (double w : weights) {
    if (w > 0.0) {
      total += w;
    }
  }
  if (!(total > 0.0)) {
    return weights.size();
  }
  constexpr std::uint32_t kScale = 1000000u;
  const double roll =
      static_cast<double>(rng.uniform(kScale)) / static_cast<double>(kScale) * total;
  double acc = 0.0;
  std::size_t last_positive = weights.size();
  for (std::size_t i = 0; i < weights.size(); ++i) {
    if (!(weights[i] > 0.0)) {
      continue;
    }
    last_positive = i;
    acc += weights[i];
    if (roll < acc) {
      return i;
    }
  }
  return last_positive;
}

std::size_t weighted_pick_options(const std::vector<BottleOption>& options, RandomSource& rng) {
  std::vector<double> weights;
  weights.reserve(options.size());
  for (const BottleOption& option : options) {
    weights.push_back(static_cast<double>(option.weight > 0 ? option.weight : 0));
  }
  return weighted_pick(weights, rng);
}

// Event helper taking the confidence from the evidence table so emitted traces
// stay consistent with the documented evidence.
BarEvent event_for(EventType type, std::string_view rule_id, int a = 0, int b = 0, int c = 0) {
  Confidence confidence = Confidence::Medium;
  if (const EvidenceRef* ref = find_evidence(rule_id); ref != nullptr) {
    confidence = ref->confidence;
  }
  return make_event(type, rule_id, a, b, c, confidence);
}

const SkillEffectRef* find_effect(const SkillRankDef& rank, EffectClass effect) {
  for (const SkillEffectRef& ref : rank.effects) {
    if (ref.effect == effect) {
      return &ref;
    }
  }
  return nullptr;
}

bool has_effect(const SkillRankDef& rank, EffectClass effect) {
  return find_effect(rank, effect) != nullptr;
}

int base_abv_reference(const DrinkDef& drink, const RuleContext& ctx) {
  if (!drink.alcohol_follows_bartender) {
    return drink.alcohol;
  }
  // U10 recovered consumer 0x144deb320: base = valid ability snapshot (written
  // at Halve activation 0x144dd2790 post-halve) else live Fam current;
  // alcohol = clamp[-99,99]((1 << clamp(applied_blessing_count,0,16)) * base).
  const int base = ctx.bartender_ability_snapshot.value_or(ctx.fam_intoxication);
  return follows_bartender_alcohol(base, ctx.drink_applied_blessing_count);
}

// Reference sampling policy (U14): weighted pick with replacement over the
// candidate pool, `count` draws in order.
std::vector<int> reference_sample(const std::vector<BottleOption>& candidates, int count,
                                  RandomSource& rng) {
  std::vector<int> picks;
  if (count <= 0 || candidates.empty()) {
    return picks;
  }
  picks.reserve(static_cast<std::size_t>(count));
  for (int i = 0; i < count; ++i) {
    const std::size_t index = weighted_pick_options(candidates, rng);
    if (index >= candidates.size()) {
      break;
    }
    picks.push_back(candidates[index].drink_id);
  }
  return picks;
}

std::uint64_t fnv1a_feed(std::uint64_t hash, std::uint8_t byte) {
  hash ^= static_cast<std::uint64_t>(byte);
  hash *= 1099511628211ULL;
  return hash;
}

void fnv1a_feed_u32(std::uint64_t& hash, std::uint32_t value) {
  for (int i = 0; i < 4; ++i) {
    hash = fnv1a_feed(hash, static_cast<std::uint8_t>((value >> (i * 8)) & 0xffu));
  }
}

}  // namespace

// ---------------------------------------------------------------------------
// Enum names
// ---------------------------------------------------------------------------

const char* confidence_name(Confidence value) {
  switch (value) {
    case Confidence::Confirmed:
      return "Confirmed";
    case Confidence::High:
      return "High";
    case Confidence::Medium:
      return "Medium";
    case Confidence::Low:
      return "Low";
    case Confidence::Blocked:
      return "Blocked";
  }
  return "Unknown";
}

const char* drink_strength_name(DrinkStrength value) {
  switch (value) {
    case DrinkStrength::Unknown:
      return "Unknown";
    case DrinkStrength::Weak:
      return "Weak";
    case DrinkStrength::Strong:
      return "Strong";
  }
  return "Unknown";
}

const char* skill_kind_name(SkillKind value) {
  switch (value) {
    case SkillKind::Active:
      return "Active";
    case SkillKind::BuffDebuff:
      return "BuffDebuff";
    case SkillKind::Legacy:
      return "Legacy";
  }
  return "Unknown";
}

const char* cut_in_category_name(CutInCategory value) {
  switch (value) {
    case CutInCategory::None:
      return "None";
    case CutInCategory::Rule:
      return "Rule";
    case CutInCategory::Bottle:
      return "Bottle";
    case CutInCategory::Card:
      return "Card";
  }
  return "Unknown";
}

const char* effect_class_name(EffectClass value) {
  switch (value) {
    case EffectClass::Unknown:
      return "Unknown";
    case EffectClass::CheckGlassAlcohol:
      return "CheckGlassAlcohol";
    case EffectClass::SelectGlassTwice:
      return "SelectGlassTwice";
    case EffectClass::ReduceAlcoholResultRandom:
      return "ReduceAlcoholResultRandom";
    case EffectClass::AddAlcoholToPlayer:
      return "AddAlcoholToPlayer";
    case EffectClass::AddAlcoholMax:
      return "AddAlcoholMax";
    case EffectClass::MultiplyAlcohol:
      return "MultiplyAlcohol";
    case EffectClass::SelectGlassTwiceFam:
      return "SelectGlassTwiceFam";
    case EffectClass::RemoveGlass:
      return "RemoveGlass";
    case EffectClass::AddDrawCard:
      return "AddDrawCard";
    case EffectClass::AddDrawCardByAlcohol:
      return "AddDrawCardByAlcohol";
    case EffectClass::ChangeDrinkCoinFlip:
      return "ChangeDrinkCoinFlip";
    case EffectClass::GiveDeltaAlcohol:
      return "GiveDeltaAlcohol";
    case EffectClass::ClearCards:
      return "ClearCards";
    case EffectClass::ChangeOtherCardRandom:
      return "ChangeOtherCardRandom";
    case EffectClass::OffsetAlcoholResult:
      return "OffsetAlcoholResult";
  }
  return "Unknown";
}

const char* actor_name(Actor value) {
  switch (value) {
    case Actor::Player:
      return "Player";
    case Actor::Fam:
      return "Fam";
  }
  return "Unknown";
}

const char* bust_outcome_name(BustOutcome value) {
  switch (value) {
    case BustOutcome::Safe:
      return "Safe";
    case BustOutcome::Busted:
      return "Busted";
    case BustOutcome::LastCallReset:
      return "LastCallReset";
    case BustOutcome::OverkillBusted:
      return "OverkillBusted";
  }
  return "Unknown";
}

const char* card_block_reason_name(CardBlockReason value) {
  switch (value) {
    case CardBlockReason::None:
      return "None";
    case CardBlockReason::UnknownSkill:
      return "UnknownSkill";
    case CardBlockReason::NotSelectable:
      return "NotSelectable";
    case CardBlockReason::IntoxicationTooLow:
      return "IntoxicationTooLow";
    case CardBlockReason::SealedByProhibition:
      return "SealedByProhibition";
    case CardBlockReason::LockedByLimitRule:
      return "LockedByLimitRule";
    case CardBlockReason::NeedsCoinsTrickTax:
      return "NeedsCoinsTrickTax";
  }
  return "Unknown";
}

const char* skill_use_error_name(SkillUseError value) {
  switch (value) {
    case SkillUseError::None:
      return "None";
    case SkillUseError::UnknownSkill:
      return "UnknownSkill";
    case SkillUseError::UnsupportedSkillKind:
      return "UnsupportedSkillKind";
    case SkillUseError::InvalidRank:
      return "InvalidRank";
    case SkillUseError::TargetMustBeUnopenedGlass:
      return "TargetMustBeUnopenedGlass";
  }
  return "Unknown";
}

const char* event_type_name(EventType value) {
  switch (value) {
    case EventType::Unknown:
      return "Unknown";
    case EventType::BottleOptionsBuilt:
      return "BottleOptionsBuilt";
    case EventType::BottleAddedByRule:
      return "BottleAddedByRule";
    case EventType::BottleExcludedByRule:
      return "BottleExcludedByRule";
    case EventType::BottleWeightModified:
      return "BottleWeightModified";
    case EventType::DeckPatternSelected:
      return "DeckPatternSelected";
    case EventType::GlassDraw:
      return "GlassDraw";
    case EventType::DrinkTransformed:
      return "DrinkTransformed";
    case EventType::FamRuleSelected:
      return "FamRuleSelected";
    case EventType::FamRuleActivated:
      return "FamRuleActivated";
    case EventType::FamIntoxicationHalved:
      return "FamIntoxicationHalved";
    case EventType::FamGaugeProgressed:
      return "FamGaugeProgressed";
    case EventType::FamRuleTriggered:
      return "FamRuleTriggered";
    case EventType::GlassAbvComputed:
      return "GlassAbvComputed";
    case EventType::BuffsIgnored:
      return "BuffsIgnored";
    case EventType::FamDecreeReversed:
      return "FamDecreeReversed";
    case EventType::IntoxicationDeltaComputed:
      return "IntoxicationDeltaComputed";
    case EventType::IntoxicationChanged:
      return "IntoxicationChanged";
    case EventType::BustEvaluated:
      return "BustEvaluated";
    case EventType::FemmeBlessingApplied:
      return "FemmeBlessingApplied";
    case EventType::CardUsed:
      return "CardUsed";
    case EventType::SkillEffectRolled:
      return "SkillEffectRolled";
    case EventType::BuffCardAdded:
      return "BuffCardAdded";
    case EventType::BuffCardTicked:
      return "BuffCardTicked";
    case EventType::BuffCardExpired:
      return "BuffCardExpired";
    case EventType::KeyItemGranted:
      return "KeyItemGranted";
    case EventType::DrinkUnlocked:
      return "DrinkUnlocked";
  }
  return "Unknown";
}

// ---------------------------------------------------------------------------
// Catalog lookups
// ---------------------------------------------------------------------------

const DrinkDef* RulesCatalog::find_drink(int drink_id) const {
  for (const DrinkDef& drink : drinks) {
    if (drink.drink_id == drink_id) {
      return &drink;
    }
  }
  return nullptr;
}

const SkillItemDef* RulesCatalog::find_skill(int skill_id) const {
  // Non-legacy first: legacy DA_SkillItem_0006..0008 share ids 6..8.
  for (const SkillItemDef& skill : skill_items) {
    if (skill.skill_id == skill_id && skill.kind != SkillKind::Legacy) {
      return &skill;
    }
  }
  return nullptr;
}

const SkillItemDef* RulesCatalog::find_legacy_skill(int legacy_id) const {
  for (const SkillItemDef& skill : skill_items) {
    if (skill.skill_id == legacy_id && skill.kind == SkillKind::Legacy) {
      return &skill;
    }
  }
  return nullptr;
}

const FamRuleDef* RulesCatalog::find_fam_rule(int rule_id) const {
  for (const FamRuleDef& rule : fam_rules) {
    if (rule.rule_id == rule_id) {
      return &rule;
    }
  }
  return nullptr;
}

const DeckTemplateDef* RulesCatalog::find_deck_template(int template_index) const {
  for (const DeckTemplateDef& deck : deck_templates) {
    if (deck.template_index == template_index) {
      return &deck;
    }
  }
  return nullptr;
}

const LevelRowDef* RulesCatalog::find_level(int level) const {
  for (const LevelRowDef& row : level_table) {
    if (row.level == level) {
      return &row;
    }
  }
  return nullptr;
}

const LevelRowDef* RulesCatalog::find_level_for_xp(int total_xp, bool hard_mode) const {
  // U23: CalcLevelForXP 0x144e07fb0 accumulates per-level thresholds; row
  // XPToThisLevel(Hard) values are per-level deltas (cumulative 0,30,63,...).
  if (level_table.empty()) {
    return nullptr;
  }
  std::vector<int> normal_xp;
  std::vector<int> hard_xp;
  normal_xp.reserve(level_table.size());
  hard_xp.reserve(level_table.size());
  for (const LevelRowDef& row : level_table) {
    normal_xp.push_back(row.xp_to_this_level);
    hard_xp.push_back(row.xp_to_this_level_hard);
  }
  const int cap = max_player_level(static_cast<int>(level_table.size()), true,
                                   main_rule.max_player_level);
  const int level = calc_level_for_xp(total_xp, normal_xp, hard_xp, hard_mode, cap);
  return find_level(level);
}

const KeyItemDef* RulesCatalog::find_key_item(std::string_view key_item_id) const {
  for (const KeyItemDef& item : key_items) {
    if (item.key_item_id == key_item_id) {
      return &item;
    }
  }
  return nullptr;
}

const RulesCatalog& default_catalog() {
  static const RulesCatalog catalog = [] {
    RulesCatalog c;
    populate_generated_catalog(c);
    return c;
  }();
  return catalog;
}

// ---------------------------------------------------------------------------
// Deterministic host RNG (SplitMix64; host policy only, see RNG-POLICY)
// ---------------------------------------------------------------------------

DeterministicRng::DeterministicRng(std::uint64_t seed) : state_(seed) {}

std::uint64_t DeterministicRng::next_u64() {
  state_ += 0x9e3779b97f4a7c15ULL;
  std::uint64_t z = state_;
  z = (z ^ (z >> 30)) * 0xbf58476d1ce4e5b9ULL;
  z = (z ^ (z >> 27)) * 0x94d049bb133111ebULL;
  return z ^ (z >> 31);
}

std::uint32_t DeterministicRng::uniform(std::uint32_t bound) {
  if (bound == 0) {
    return 0;
  }
  return static_cast<std::uint32_t>(next_u64() % static_cast<std::uint64_t>(bound));
}

// ---------------------------------------------------------------------------
// Proven original formulas (shipping exe / Kismet bytecode evidence)
// ---------------------------------------------------------------------------

bool can_drink(int current_alcohol, int alcohol_max) {
  // 0x144cf6d30 BCS_DrinkerStatusComponent::CanDrink:
  //   mov eax,[rcx+0x12c]; cmp [rcx+0x124],eax; setl al
  return current_alcohol < alcohol_max;
}

bool would_bust_on_drink(int current_alcohol, int delta, int alcohol_max) {
  // 0x144cfb360 WouldBustOnDrink -> 0x144dab4b0:
  //   call 0x144daa870 (preview delta); edx=current+delta; cmovs edx,0;
  //   cmp edx,max; setge al.
  const std::int64_t sum = static_cast<std::int64_t>(current_alcohol) + delta;
  const int clamped = sum < 0 ? 0 : static_cast<int>(sum);
  return clamped >= alcohol_max;
}

bool is_bustable(int current_alcohol, int alcohol_max) {
  // 0x144cf8d00 IsBustable: mov eax,[rcx+0x12c]; cmp [rcx+0x124],eax; setg al
  return current_alcohol > alcohol_max;
}

int alcohol_overflow(int current_alcohol, int alcohol_max) {
  // 0x144cf7770 GetAlcoholOverflow -> 0x144daa4d0:
  //   edx=current-max; test edx,edx; cmovg eax(0),edx
  const int diff = current_alcohol - alcohol_max;
  return diff > 0 ? diff : 0;
}

float alcohol_percent(int current_alcohol, int alcohol_max) {
  // 0x144cf77a0 GetAlcoholPercent -> 0x144daa4f0:
  //   if max <= 0 return 0.0f; xmm0 = (float)current / (float)max;
  //   minss xmm0, [0x146926338] (1.0f).
  if (alcohol_max <= 0) {
    return 0.0f;
  }
  const float ratio = static_cast<float>(current_alcohol) /
                      static_cast<float>(alcohol_max);
  constexpr float kOne = 1.0f; // .rdata float at 0x146926338
  return ratio < kOne ? ratio : kOne;
}

int clamp_intoxication(int value) {
  // 0x144dab010 SetCurrentAlcohol tail: edx = raw value; result = edx > 0 ? edx : 0.
  return value < 0 ? 0 : value;
}

int multiply_alcohol_result(int alcohol, double multiplier) {
  // BP_DrinkResultEffect_MultiplyAlco::GetApplyResultToAlcohol:
  //   if (Alcohol > 0) return (int)FTrunc((double)Alcohol * Multiplier);
  //   return Alcohol;
  if (alcohol <= 0) {
    return alcohol;
  }
  return static_cast<int>(std::trunc(static_cast<double>(alcohol) * multiplier));
}

bool random_percent_succeeds(int percent, RandomSource& rng, int* roll_out) {
  // BP_SkillEffect_ReduceAlcoholResultRandom::ExecuteUbergraph:
  //   RandomIntegerInRange(1, 100); GreaterEqual_IntInt(RandomPercent, roll).
  const int roll = 1 + static_cast<int>(rng.uniform(100));
  if (roll_out != nullptr) {
    *roll_out = roll;
  }
  return reduce_alcohol_result_success(percent, roll);
}

namespace {

// x86 `sar reg, 1` (arithmetic shift right) without relying on the
// implementation-defined shift of negative signed values.
int arithmetic_shift_right_1(int value) {
  if (value >= 0) {
    return value / 2;
  }
  return -(((-value) + 1) / 2);
}

// cvtss2si with the default MXCSR round-to-nearest-even: std::nearbyintf uses
// the current rounding mode (FE_TONEAREST by default).
int cvtss2si_rne(float value) {
  return static_cast<int>(std::nearbyintf(value));
}

// Recurring exe rounding idiom: -((cvtss2si(-0.5f - x) >> 1)).
int scale_bias_half(float x) {
  const float biased = -0.5f - x;
  return -arithmetic_shift_right_1(cvtss2si_rne(biased));
}

int sat_add_i32(int lhs, int rhs) {
  const std::int64_t sum = static_cast<std::int64_t>(lhs) + static_cast<std::int64_t>(rhs);
  if (sum > std::numeric_limits<int>::max()) {
    return std::numeric_limits<int>::max();
  }
  if (sum < std::numeric_limits<int>::min()) {
    return std::numeric_limits<int>::min();
  }
  return static_cast<int>(sum);
}

float f32(double value) { return static_cast<float>(value); }

float f32_from_bits(std::uint32_t bits) {
  float out = 0.0f;
  std::memcpy(&out, &bits, sizeof(out));
  return out;
}

float f32_mul(float lhs, float rhs) { return lhs * rhs; }

// cvtss2si/cvtpd2si round-to-nearest-even; std::nearbyint uses FE_TONEAREST.
double rne_double(double value) { return std::nearbyint(value); }

int wrap_s32(std::int64_t value) {
  const std::uint32_t bits = static_cast<std::uint32_t>(static_cast<std::uint64_t>(value));
  if (bits < 0x80000000u) {
    return static_cast<int>(bits);
  }
  return static_cast<int>(static_cast<std::int64_t>(bits) - 0x100000000LL);
}

const std::uint32_t kBiasFractionBits = 0x38000100u;     // [0x146952cb4]
const std::uint32_t kTwoBiasFractionBits = 0x38800100u;  // [0x146952cb8]

} // namespace

// ---- U05/U06/U13: Drink core / preview / bust outcome ----

int pre_drink_delta(int alcohol, std::optional<float> multiplier) {
  // 0x144da9b50 / 0x144daa870: cvtdq2ps(int[drink+0x4c]); mulss (mult_i or
  // 1.0f at 0x146926338); cvttss2si (truncate toward zero); clamp [-99, 99].
  const float mult = multiplier.value_or(1.0f);
  const float scaled = static_cast<float>(alcohol) * mult;
  const double truncated = std::trunc(static_cast<double>(scaled));
  if (truncated > 99.0) {
    return 99;
  }
  if (truncated < -99.0) {
    return -99;
  }
  return static_cast<int>(truncated);
}

bool is_busted(int busted_flag) {
  // 0x144cf8d30 IsBusted: movzx eax, byte[rcx+0x120]; returned as bool.
  return busted_flag != 0;
}

int hydrate_current(int current_alcohol, int delta) {
  // 0x144dab010 / AddCurrentAlcohol 0x144da9700 / SetCurrentAlcohol
  // 0x144cfa750: new current = max(0, current + delta), no upper clamp.
  return clamp_intoxication(current_alcohol + delta);
}

int preview_give_delta_add(int base_total, const std::vector<int>& bonus_values) {
  // 0x144daa870 tail: for BCS_DrinkResultEffect_GiveDeltaAlcohol (class
  // getter 0x144ce4a30) effects, outInt += *(int*)(effect+0x70) (32-bit add).
  std::uint32_t total = static_cast<std::uint32_t>(base_total);
  for (int bonus : bonus_values) {
    total += static_cast<std::uint32_t>(bonus);
  }
  return static_cast<int>(total);
}

DrinkApplyResult drink_apply(int current_alcohol, int alcohol_max, int delta, bool bust_skip) {
  // 0x144da9b50 core:
  //   if !IsGodModeAlcohol: cur = max(0, cur + delta); recompute percent/state
  //   (state byte +0x1a0: >0.6f -> 2, >0.2f -> 1, else 0).
  //   if bustSkip || cur < max: return true.
  //   else byte[+0x120] = 1; return false.
  DrinkApplyResult out;
  out.new_current = hydrate_current(current_alcohol, delta);
  out.percent = alcohol_percent(out.new_current, alcohol_max);
  if (out.percent > 0.6f) {
    out.state = 2;
  } else if (out.percent > 0.2f) {
    out.state = 1;
  } else {
    out.state = 0;
  }
  out.busted = !(bust_skip || out.new_current < alcohol_max);
  out.ok = !out.busted;
  return out;
}

// ---- U12: drink blessing, Fam gauge, combo partner, cost rounding ----

int blessing_multiplier(int applied_blessing_count) {
  // 0x144cf78f0 GetBlessingMultiplier: 1 << clamp(drink[+0xac], 0, 16).
  const int shift = std::max(0, std::min(applied_blessing_count, 16));
  return 1 << shift;
}

int follows_bartender_alcohol(int base, int applied_blessing_count) {
  // 0x144deb320: shift = clamp(int32[drink+0xac], 0, 16);
  // alcohol = clamp_i64((int64)(1 << shift) * (int64)base, -99, 99).
  const std::int64_t scaled =
      static_cast<std::int64_t>(blessing_multiplier(applied_blessing_count)) *
      static_cast<std::int64_t>(base);
  if (scaled < -99) {
    return -99;
  }
  if (scaled > 99) {
    return 99;
  }
  return static_cast<int>(scaled);
}

int blessed_alcohol(int alcohol, int blessing_count, int applied_blessing_count) {
  // 0x144df0bb0 GetBlessedAlcohol:
  //   shift = clamp(min(count, 16) - applied[+0xac], 0, 16);
  //   loop shift times add eax,eax (32-bit) => base[+0x4c] << shift.
  const int shift = std::max(0, std::min(std::min(blessing_count, 16) - applied_blessing_count, 16));
  return static_cast<int>(static_cast<std::uint32_t>(alcohol) << shift);
}

int round_scaled_cost(double value, std::optional<double> factor_a,
                      std::optional<double> factor_b) {
  // 0x144decd20; shared implementation with the p04 model scale_round().
  return scale_round(value, factor_a, factor_b);
}

int fam_gauge_max(bool rule_item_present, int rule_item_gauge_max) {
  // 0x144deb110 / 0x144df1660: [subsys+0x2d0] ? max(item[+0x1f8], 1) : 3.
  return rule_item_present ? std::max(rule_item_gauge_max, 1) : 3;
}

FamGaugeAddResult fam_gauge_add(int gauge, int overflow, int delta, int max_gauge) {
  // 0x144deb110 AddFamRuleGauge:
  //   delta <= 0 -> unchanged;
  //   total = gauge[+0x630] + overflow[+0x634] + delta;
  //   overflow' = clamp(total - max, 0, 0x7fffffff);
  //   gauge' = clamp(min(total, max), 0, max) (SetFamRuleGaugeClamped 0x144df71f0).
  if (delta <= 0) {
    return FamGaugeAddResult{gauge, overflow};
  }
  const std::int64_t total =
      static_cast<std::int64_t>(gauge) + static_cast<std::int64_t>(overflow) + delta;
  std::int64_t new_overflow = total - static_cast<std::int64_t>(max_gauge);
  if (new_overflow < 0) {
    new_overflow = 0;
  }
  if (new_overflow > std::numeric_limits<int>::max()) {
    new_overflow = std::numeric_limits<int>::max();
  }
  const int min_total_max = static_cast<int>(
      std::min<std::int64_t>(total, static_cast<std::int64_t>(max_gauge)));
  const int new_gauge = std::max(0, std::min(min_total_max, max_gauge));
  return FamGaugeAddResult{new_gauge, static_cast<int>(new_overflow)};
}

int fam_combo_partner(int item_a, int item_b) {
  // 0x144deb9f0 ApplyFamSkillCombo: itemA null -> no partner; else
  // partner = (itemB != 0 && itemB != itemA) ? itemB : 0.
  if (item_a == 0) {
    return 0;
  }
  return (item_b != 0 && item_b != item_a) ? item_b : 0;
}

// ---- U21: IsFamOverkill ----

bool is_fam_overkill(int fam_overflow, bool fam_status_present, bool target_actor_present,
                     bool target_status_present, bool target_busted, bool rule_item_present,
                     int rule_overkill_threshold) {
  // 0x144df26b0 IsFamOverkill (wrapper 0x144d23970):
  //   overflow = GetAlcoholOverflow(famStatus);
  //   threshold = [subsys+0x2d0] ? max(item[+0xec], 1) : 10;
  //   true iff famStatus && target && target.status && overflow >= threshold &&
  //            !target.status.busted(+0x120).
  const int threshold =
      rule_item_present ? std::max(rule_overkill_threshold, 1) : 10;
  return fam_status_present && target_actor_present && target_status_present &&
         fam_overflow >= threshold && !target_busted;
}

// ---- U07: Skill rank requirement math ----

std::array<int, 4> fill_rank_required_alcohol(const std::vector<int>& rank_required_alcohol,
                                              RankAlcoholMode mode,
                                              std::optional<int> required_alcohol,
                                              bool required_is_percentage, int alcohol_max) {
  // 0x144dcfc10 FillRankRequiredAlcohol.
  std::array<int, 4> out{};
  const int count = static_cast<int>(rank_required_alcohol.size());
  if (count == 0) {
    int value = required_alcohol.value_or(0);
    if (required_is_percentage) {
      if (alcohol_max <= 0) {
        value = 0;
      } else {
        // 0x146a81350 holds 0.02f: float32(max) * 0.02f * float32(value),
        // then -((cvtss2si(-0.5f - x) >> 1)).
        const float x = (static_cast<float>(alcohol_max) * 0.02f) * static_cast<float>(value);
        value = scale_bias_half(x);
      }
    }
    out = {value, value, value, value};
    return out;
  }
  int previous = 0;
  for (int i = 0; i < 4; ++i) {
    const int index = std::min(count - 1, i);
    int value = rank_required_alcohol[static_cast<std::size_t>(index)];
    if (mode == RankAlcoholMode::OffsetFromAlcoholMax) {
      value = alcohol_max > 0 ? value + alcohol_max : 0;
    }
    if (value < 0) {
      value = 0;
    }
    if (i > 0 && value < previous) {
      value = previous;
    }
    out[static_cast<std::size_t>(i)] = value;
    previous = value;
  }
  return out;
}

int rank_requirement_need(int rank_base, float rank_scale, int rank_required_value,
                          int requirement_offset) {
  // x = float32(req) * float32(w + w);
  // need = base - (cvtss2si_rne(-0.5f - x) >> 1);
  // if offset != 0: need = max(0, need + offset).
  const float x = static_cast<float>(rank_required_value) * (rank_scale + rank_scale);
  int need = rank_base + scale_bias_half(x);
  if (requirement_offset != 0) {
    need += requirement_offset;
    if (need < 0) {
      need = 0;
    }
  }
  return need;
}

int effective_trick_rank(int base_rank, int current_alcohol, const std::array<int, 4>& required,
                         float rank_scale, int rank_base, int requirement_offset) {
  // 0x144dce5f0 GetEffectiveTrickRank loop:
  // edx = clamp(baseRank,0,3); k = edx..1: if cur >= need(k) return k; return 0.
  int k = std::min(base_rank, 3);
  if (k < 0) {
    k = 0;
  }
  while (k > 0) {
    const int index = std::max(0, std::min(k, 3));
    const int need = rank_requirement_need(rank_base, rank_scale,
                                           required[static_cast<std::size_t>(index)],
                                           requirement_offset);
    if (current_alcohol >= need) {
      return k;
    }
    --k;
  }
  return 0;
}

int effective_trick_required(int effective_rank, const std::array<int, 4>& required,
                             float rank_scale, int rank_base, int requirement_offset) {
  // 0x144dce860 GetEffectiveTrickRequiredAlcohol: idx = clamp(eff,0,3) -> need.
  const int index = std::max(0, std::min(effective_rank, 3));
  return rank_requirement_need(rank_base, rank_scale, required[static_cast<std::size_t>(index)],
                               requirement_offset);
}

// ---- U11/U20: Femme's Blessing native ability ----

bool femme_trigger(int player_accumulated, int fam_accumulated) {
  // 0x144dd55f0: cmp playerAcc[+0x500], famAcc[+0x504]; jg skip -> trigger iff
  // playerAcc <= famAcc (tie inclusive; zero-zero triggers).
  return player_accumulated <= fam_accumulated;
}

bool femme_bust(int mode, bool triggered, bool outer_status_present, bool already_busted,
                int outer_current, int outer_max) {
  // 0x144dd57b4..: mode 0 (OnFamAlcoholUpdatedByDrink), outer status present,
  // byte[outer+0x120]==0 and current >= max -> call Bust 0x144da9860.
  return mode == 0 && triggered && outer_status_present && !already_busted &&
         outer_current >= outer_max;
}

int femme_max_down(int base_max, int cumulative_max_down, int amount) {
  // 0x144deb260 AddMaxDownAndSetPlayerMax / SetPlayerMaxToLevelBaseMinusDown:
  //   amount <= 0 -> return (base unchanged);
  //   cumulative[+0x644] = min(INT32_MAX, cumulative + amount);
  //   SetAlcoholMax(status, max(0, base - cumulative)).
  if (amount <= 0) {
    return base_max;
  }
  const std::int64_t sum =
      static_cast<std::int64_t>(cumulative_max_down) + static_cast<std::int64_t>(amount);
  const std::int64_t cumulative =
      std::min<std::int64_t>(sum, std::numeric_limits<int>::max());
  const std::int64_t new_max = static_cast<std::int64_t>(base_max) - cumulative;
  if (new_max <= 0) {
    return 0;
  }
  if (new_max > std::numeric_limits<int>::max()) {
    return std::numeric_limits<int>::max();
  }
  return static_cast<int>(new_max);
}

FemmeBlessingUpdate femme_blessing_record_update(FemmeBlessingState& state, int epoch, int mode,
                                                 int amount) {
  // 0x144dd55f0 mode handler:
  //   if cachedEpoch[+0x4fc] != epoch: reset accumulators/flags/latch;
  //   if fired[+0x50a]: return;
  //   mode 1 (player) -> playerAcc = sat_add32(playerAcc, amount), hasPlayer=1;
  //   mode 0 (fam)    -> famAcc    = sat_add32(famAcc, amount),    hasFam=1;
  //   if !hasPlayer || !hasFam: return;
  //   fired = 1; trigger iff playerAcc <= famAcc.
  FemmeBlessingUpdate out;
  if (!state.has_epoch || state.cached_epoch != epoch) {
    state.cached_epoch = epoch;
    state.has_epoch = true;
    state.player_accumulated = 0;
    state.fam_accumulated = 0;
    state.has_player_update = false;
    state.has_fam_update = false;
    state.fired = false;
  }
  if (state.fired) {
    out.player_accumulated = state.player_accumulated;
    out.fam_accumulated = state.fam_accumulated;
    return out;
  }
  if (mode == 1) {
    state.player_accumulated = sat_add_i32(state.player_accumulated, amount);
    state.has_player_update = true;
  } else {
    state.fam_accumulated = sat_add_i32(state.fam_accumulated, amount);
    state.has_fam_update = true;
  }
  out.player_accumulated = state.player_accumulated;
  out.fam_accumulated = state.fam_accumulated;
  if (!state.has_player_update || !state.has_fam_update) {
    return out;
  }
  state.fired = true;
  out.consumed = true;
  out.triggered = femme_trigger(state.player_accumulated, state.fam_accumulated);
  return out;
}

// ---------------------------------------------------------------------------
// p04 recovered reference-model functions (tools/gameplay/bar_rule_model.py)
// ---------------------------------------------------------------------------

DrinkStrength drink_strength(int alcohol) {
  // 0x144df2217: cmp dword [drink+0x4c], 4; setge.
  return alcohol >= 4 ? DrinkStrength::Strong : DrinkStrength::Weak;
}

int state_from_percent(float percent) {
  // 0x144dab010 / 0x144daafa0: >0.6f -> 2, >0.2f -> 1, else 0.
  if (percent > 0.6f) {
    return 2;
  }
  if (percent > 0.2f) {
    return 1;
  }
  return 0;
}

int max_floor_clamp(int /*current_alcohol*/, int new_max) {
  // 0x144daafa0: SetAlcoholMax floor at 0.
  return new_max < 0 ? 0 : new_max;
}

int sdiv2(float x) {
  // -((cvtss2si(f32(-0.5 - x))) >> 1); Python computes -0.5-x in double.
  const float biased = f32(-0.5 - static_cast<double>(x));
  return -arithmetic_shift_right_1(cvtss2si_rne(biased));
}

int percent_value(int alcohol_max, int value) {
  // 0x144dcfc10 count==0 percentage branch.
  if (alcohol_max <= 0) {
    return 0;
  }
  const float x = f32_mul(f32_mul(static_cast<float>(alcohol_max), 0.02f),
                          static_cast<float>(value));
  return sdiv2(x);
}

bool percent_roll_success(int random_percent, int rng_roll) {
  // Cooked BP_SkillEffect_* protocol: RandomPercent >= RandomIntegerInRange(1,100).
  return random_percent >= rng_roll;
}

bool reduce_alcohol_result_success(int random_percent, int rng_roll) {
  return percent_roll_success(random_percent, rng_roll);
}

int multiply_alco_apply(int alcohol, double multiplier) {
  return multiply_alcohol_result(alcohol, multiplier);
}

BlessingApplyStep blessing_apply_step(int alcohol, int applied, int count) {
  // 0x144deae90: for each missing blessing up to min(count,16), double and
  // clamp the running value to [-99,99]; applied is raised to target.
  const int target = std::min(count, 16);
  int value = wrap_s32(alcohol);
  int a = applied;
  while (a < target) {
    const int doubled = value * 2;
    value = std::max(-99, std::min(99, doubled));
    ++a;
  }
  return BlessingApplyStep{a, value};
}

int scale_round(double value, std::optional<double> factor_a,
                std::optional<double> factor_b) {
  // 0x144decd20: validate a,b (finite && >=0 else 1.0) as binary32;
  // round-to-nearest-even of double(a)*value*double(b); clamp [0, 2147483647].
  const auto valid = [](std::optional<double> factor) -> float {
    if (!factor.has_value()) {
      return 1.0f;
    }
    const double v = *factor;
    if (!std::isfinite(v) || v < 0.0) {
      return 1.0f;
    }
    return f32(v);
  };
  const float a = valid(factor_a);
  const float b = valid(factor_b);
  const double rounded = rne_double((static_cast<double>(a) * value) * static_cast<double>(b));
  if (!(rounded > 0.0)) {
    return 0;
  }
  if (rounded >= 2147483647.0) {
    return std::numeric_limits<int>::max();
  }
  return static_cast<int>(rounded);
}

FamGaugeAddResult gauge_reset(int gauge, int overflow, int max_gauge_raw) {
  // 0x144df5cd0 ResetFamRuleGauge.
  const int maximum = std::max(max_gauge_raw, 1);
  if (gauge >= maximum && overflow > 0) {
    const int take = std::min(maximum, overflow);
    return FamGaugeAddResult{take, overflow - take};
  }
  return FamGaugeAddResult{0, 0};
}

float fam_weight_scale(int mode, int fam_cur, int fam_max) {
  // 0x144ded240.
  if (mode == 1) {
    if (fam_max <= 0) {
      return 0.0f;
    }
    const float ratio =
        f32(static_cast<double>(static_cast<float>(fam_cur)) /
            static_cast<double>(static_cast<float>(fam_max)));
    return std::max(0.0f, std::min(ratio, 1.0f));
  }
  if (mode == 2) {
    if (fam_max > 0 && static_cast<std::int64_t>(2) * fam_cur >= fam_max) {
      return 2.0f;
    }
    return 1.0f;
  }
  return 1.0f;
}

float effective_weight(int mode, int fam_cur, int fam_max, double weight) {
  // 0x144df64c3..0x144df64f0: w = scale * weight; finite && >=0 ? w : 0.
  const float w = f32_mul(fam_weight_scale(mode, fam_cur, fam_max), f32(weight));
  if (!std::isfinite(w) || w < 0.0f) {
    return 0.0f;
  }
  return w == 0.0f ? 0.0f : w;
}

float selector_chance(bool gate, double chance_raw, int fam_cur, int fam_max) {
  // 0x144df6558..0x144df65c6.
  if (!gate) {
    return 0.0f;
  }
  float c = f32(chance_raw);
  if (!std::isfinite(c)) {
    c = 0.0f;
  } else {
    c = std::max(0.0f, std::min(c, 1.0f));
  }
  if (fam_max > 0) {
    float ratio = f32(static_cast<double>(static_cast<float>(fam_cur)) /
                       static_cast<double>(static_cast<float>(fam_max)));
    ratio = std::max(0.0f, std::min(ratio, 1.0f));
    return f32_mul(c, ratio);
  }
  return f32_mul(c, 0.0f);
}

bool selector_uses_weighted(bool gate, double chance_raw, int fam_cur, int fam_max,
                            int rand15) {
  // 0x144df65cb..0x144df65f6: weighted iff gate && chance>0 && rng<chance.
  if (!gate) {
    return false;
  }
  const float chance = selector_chance(gate, chance_raw, fam_cur, fam_max);
  if (chance <= 0.0f) {
    return false;
  }
  const float rng =
      f32_mul(static_cast<float>(rand15 & 0x7fff), f32_from_bits(kBiasFractionBits));
  return chance > rng;
}

int rand_range_inclusive(int min_value, int max_value, int rand15) {
  // 0x141ea8830.
  const std::int64_t count = static_cast<std::int64_t>(max_value) - min_value + 1;
  if (count <= 0) {
    return min_value;
  }
  const float t = f32_mul(f32_mul(static_cast<float>(rand15 & 0x7fff),
                                 static_cast<float>(count)),
                          f32_from_bits(kBiasFractionBits));
  int delta = static_cast<int>(std::trunc(t));
  if (delta > count - 1) {
    delta = static_cast<int>(count - 1);
  }
  return min_value + delta;
}

std::optional<std::array<int, 3>> pattern_pick(const std::vector<std::array<int, 3>>& patterns,
                                               int rand15) {
  // SetupDrinkDeck weighted pattern choice 0x144df77d0..0x144df78e3.
  std::vector<std::array<int, 3>> valid;
  for (const auto& p : patterns) {
    if (p[0] + p[1] > 0 && p[2] > 0) {
      valid.push_back(p);
    }
  }
  if (valid.empty()) {
    return std::nullopt;
  }
  std::int64_t total = 0;
  for (const auto& p : valid) {
    total += p[2];
  }
  const int roll = rand_range_inclusive(1, static_cast<int>(total), rand15);
  std::int64_t cum = 0;
  std::array<int, 3> chosen = valid.back();
  for (const auto& p : valid) {
    cum += p[2];
    if (roll <= cum) {
      chosen = p;
      break;
    }
  }
  return std::array<int, 3>{chosen[0], chosen[1], roll};
}

std::vector<DrinkStrength> pattern_slots(int strong_count, int weak_count) {
  std::vector<DrinkStrength> slots;
  for (int i = 0; i < strong_count; ++i) {
    slots.push_back(DrinkStrength::Strong);
  }
  for (int i = 0; i < weak_count; ++i) {
    slots.push_back(DrinkStrength::Weak);
  }
  return slots;
}

bool fallback_slot_strong(int rand15) {
  // 0x144df7a44 fallback slot: strong iff truncated bucket == 0.
  const float x = f32_mul(static_cast<float>(rand15 & 0x7fff),
                          f32_from_bits(kTwoBiasFractionBits));
  const int bucket = static_cast<int>(std::trunc(x));
  const int capped = bucket < 1 ? bucket : 1;
  return capped == 0;
}

std::vector<DrinkStrength> fallback_pattern(const std::vector<int>& rand15_values) {
  if (rand15_values.size() != 4) {
    throw std::invalid_argument("fallback_pattern requires exactly four rand15 values");
  }
  std::vector<DrinkStrength> out;
  out.reserve(4);
  for (int r : rand15_values) {
    out.push_back(fallback_slot_strong(r) ? DrinkStrength::Strong : DrinkStrength::Weak);
  }
  return out;
}

int overkill_cost(int fam_cur, int player_cur, int row_value, bool row_present,
                  bool is_overkill, int fam_overflow, bool item_present,
                  int coin_per_alcohol) {
  // 0x144ded2b0 cost helper.
  const int lv = row_present ? std::max(row_value, 0) : 2;
  const int pair = wrap_s32(static_cast<std::int64_t>(fam_cur) + player_cur);
  std::int64_t base = static_cast<std::int64_t>(lv) * pair;
  if (is_overkill) {
    const int rate = item_present ? std::max(coin_per_alcohol, 0) : 5;
    base += static_cast<std::int64_t>(rate) * fam_overflow;
  }
  const double rounded = rne_double(static_cast<double>(base));
  if (!(rounded > 0.0)) {
    return 0;
  }
  if (rounded >= 2147483647.0) {
    return std::numeric_limits<int>::max();
  }
  return static_cast<int>(rounded);
}

int coin_cost(int count, std::optional<double> multiplier,
              std::optional<double> row_float) {
  if (count <= 0) {
    return 0;
  }
  return scale_round(static_cast<double>(count), multiplier, row_float);
}

TrickGateResult trick_gate_reason(const TrickGateInput& c) {
  // CanUseTrick 0x144ded680 branch order.
  if (!c.skill_present) {
    return TrickGateResult{false, 1};
  }
  if (!c.a1_enabled) {
    return TrickGateResult{false, 2};
  }
  if (c.sealed) {
    return TrickGateResult{false, 7};
  }
  if (c.other_blocked) {
    return TrickGateResult{false, 8};
  }
  if (c.has_player_status) {
    if (c.player_current < c.rank_required) {
      return TrickGateResult{false, 3};
    }
  }
  if (c.fam_restriction) {
    if (c.has_player_status && c.has_fam_status && c.player_current < c.fam_current) {
      return TrickGateResult{false, 4};
    }
  }
  if (c.single_restriction) {
    const int rid = c.restricted_id;
    if (rid != -1 && c.skill_id != rid) {
      return TrickGateResult{false, 5};
    }
  }
  if (c.coin_lock_count > 0 && c.has_progress) {
    const std::int64_t balance =
        static_cast<std::int64_t>(c.coin_balance) - c.coins_spent;
    if (balance < c.coin_cost) {
      return TrickGateResult{false, 6};
    }
  }
  return TrickGateResult{true, 0};
}

int base_alcohol_max(int a240, int a23c, int prog_2b0, int prog_248, int cap) {
  // 0x144e07e80 BaseAlcoholMax.
  const std::int64_t total = static_cast<std::int64_t>(a240) + a23c + prog_2b0 + prog_248;
  const std::int64_t cap_eff = cap < 0 ? 0 : static_cast<std::int64_t>(cap);
  const std::int64_t clamped = std::max<std::int64_t>(0, std::min(total, cap_eff));
  return static_cast<int>(clamped);
}

std::vector<int> cumulative_xp_table(const std::vector<int>& normal_xp,
                                     const std::vector<int>& hard_xp, bool use_hard) {
  // 0x144e0a7b0 GetCumulativeXPTable; zip-truncates to shorter array.
  std::vector<int> out;
  const std::size_t n = std::min(normal_xp.size(), hard_xp.size());
  out.reserve(n);
  std::int64_t cumulative = 0;
  for (std::size_t i = 0; i < n; ++i) {
    const int h = hard_xp[i];
    const int v = (use_hard && h >= 0) ? h : normal_xp[i];
    cumulative += v;
    out.push_back(static_cast<int>(cumulative));
  }
  return out;
}

int max_player_level(int row_count, bool has_table, int rule_cap) {
  // 0x144e0b670.
  int n = has_table ? row_count : 20;
  n = std::max(n, 1);
  if (rule_cap >= 1) {
    n = std::min(n, rule_cap);
  }
  return n;
}

int calc_level_for_xp(int xp, const std::vector<int>& normal_xp,
                      const std::vector<int>& hard_xp, bool use_hard, int max_level) {
  // 0x144e07fb0 CalcLevelForXP.
  if (normal_xp.empty() || hard_xp.empty()) {
    return 1;
  }
  const int limit = std::max(1, max_level);
  if (limit > static_cast<int>(normal_xp.size()) ||
      limit > static_cast<int>(hard_xp.size())) {
    throw std::invalid_argument("max_level exceeds level row arrays");
  }
  std::int64_t cumulative = 0;
  for (int level = 1; level <= limit; ++level) {
    const int h = hard_xp[static_cast<std::size_t>(level - 1)];
    const int n = normal_xp[static_cast<std::size_t>(level - 1)];
    const int threshold = (use_hard && h >= 0) ? h : n;
    cumulative += threshold;
    if (xp < cumulative) {
      return std::max(level - 1, 1);
    }
  }
  return limit;
}

LockRandomTrickFilterResult lock_random_trick_filter(
    const std::vector<RandomTrickFilterEntry>& entries, int locked_id,
    bool gate_enabled) {
  // 0x144dd2a20 LockRandomTrickType filter.
  LockRandomTrickFilterResult out;
  if (!gate_enabled || locked_id == -1) {
    return out;
  }
  for (std::size_t i = 0; i < entries.size(); ++i) {
    const RandomTrickFilterEntry& e = entries[i];
    if (!e.present) {
      continue;
    }
    if (e.sealed) {
      continue;
    }
    if (!e.valid) {
      continue;
    }
    if (e.skill_id == locked_id) {
      out.match_indices.push_back(static_cast<int>(i));
    } else {
      out.seal_indices.push_back(static_cast<int>(i));
    }
  }
  return out;
}

namespace {

int rank4(int rank, const int (&table)[4]) {
  return table[std::max(0, std::min(rank, 3))];
}

} // namespace

int clear_cards_replacement_count(int rank) {
  return std::max(0, std::min(rank, 3));
}

int doping_liver_item_id(int rank) {
  return 101 + std::max(0, std::min(rank, 3));
}

int doping_draw_count(int last_drink_glasses) {
  return last_drink_glasses >= 1 ? last_drink_glasses : 0;
}

int multiply_alcohol_rank_multiplier(int rank) {
  static const int kTable[4] = {2, 3, 4, 5};
  return rank4(rank, kTable);
}

int coinflip_rotate_speed_percent(int rank) {
  static const int kTable[4] = {100, 50, 25, 10};
  return rank4(rank, kTable);
}

int coinflip_animation_enum(int rotate_speed_percent) {
  if (rotate_speed_percent == 100) {
    return 1;
  }
  if (rotate_speed_percent == 50) {
    return 2;
  }
  if (rotate_speed_percent == 25) {
    return 3;
  }
  return 4;
}

int confusion_success_percent(int rank) {
  static const int kTable[4] = {50, 70, 90, 100};
  return rank4(rank, kTable);
}

int breakthrough_check_count(int rank) {
  static const int kTable[4] = {0, 1, 1, 2};
  return rank4(rank, kTable);
}

int breakthrough_chance_percent(int rank) {
  static const int kTable[4] = {0, 50, 100, 100};
  return rank4(rank, kTable);
}

int cool_off_player_delta(int rank) {
  static const int kTable[4] = {-8, -8, -8, -10};
  return rank4(rank, kTable);
}

int cool_off_max_delta(int rank) {
  static const int kTable[4] = {-3, -2, -1, -1};
  return rank4(rank, kTable);
}

int check_bonus_chance_percent(int rank) {
  static const int kTable[4] = {0, 30, 60, 90};
  return rank4(rank, kTable);
}

// ---------------------------------------------------------------------------
// Evidence table and unresolved mechanics
// ---------------------------------------------------------------------------

const std::vector<EvidenceRef>& evidence_table() {
  static const std::vector<EvidenceRef> table = {
      {"DATA-DRINKS",
       "analysis/gameplay/extracted/data/drinks.json (e08; sha256 78c42ba460970092...)",
       "assets[12]: DA_Drink_0010..0120 properties",
       Confidence::Confirmed,
       "Typed fields only: DrinkID, Alcohol, TP (absent on 0080 -> 0), bDrawOnlyByTransform, "
       "bIgnorePerGlassAlcoholEffects, bIsSpecial, bAlcoholFollowsBartender, AdditionalSkills, "
       "AdditionalSpecialSkill, DrinkName key."},
      {"DATA-SKILLS",
       "analysis/gameplay/extracted/data/skill_items.json (e08; sha256 c5107e1aa0ab4209...)",
       "assets[21]: active 0001-0010, buff/debuff 0101-0204, legacy DA_SkillItem_0006..0008",
       Confidence::Confirmed,
       "Typed fields: SkillItemID, SkillDataMap rank keys/effects/descriptions, RandomDrawRate, "
       "HandCountDrawDecay (0.7 on 0002/0003), RequiredAlcohol, RankRequiredAlcohol(+Mode), "
       "bRequiresUnopenedGlass, bForceMoveToSelectGlass, bCanSelect, bAutoRemove, "
       "AutoRemoveRemainTurn=2, bIsEnabled=false on legacy 0006..0008."},
      {"DATA-FAM",
       "analysis/gameplay/extracted/data/fam_skills.json (e08; sha256 7d750338bc6abc16...)",
       "assets[19]: DA_FamSkillItem_0001..0019",
       Confidence::Confirmed,
       "Typed fields: SkillItemID, bIsEnabled (0005/0010/0016 false), CutInCategory (absent on "
       "0005/0010/0018), RequiredUnlockedSpecialDrinkCount, RequiredFamAlcoholPercent (0006=50), "
       "RequiredUnlockedDrinks (0006={0120}), ability class names and EventMagnitude 2.0/3.0 "
       "on 0001/0002. 0010 has no abilities."},
      {"DATA-MAIN",
       "analysis/gameplay/extracted/data/main_game_rule.json (e08; sha256 caa7ec3e0222765e...)",
       "DA_MainGameRule properties",
       Confidence::Confirmed,
       "InitialAlcoholMax 14; InitialUnlockedDrinks {0010,0020}; DrinkTransformRules 0010->0030 "
       "rate 30 and 0010->0040 rate 100 both bRequireTargetUnlocked; DrinkDeckPatterns 4 entries "
       "(1S/2W w45, 2S/1W w45, 0S/3W w5, 3S/0W w5); HardModifiers {0006 ignores alcohol "
       "condition, 0006 combo weight x2.0, FamAlcoholMaxMultiplier 1.5}; FamSkillItemDataAssets "
       "18 ids excluding 0010; CheckSkillItem 0001; SelfDestructTrick 0003 x3; "
       "MaxSearchAvailableCount 4; SearchAvailableCountDenominator 5."},
      {"DATA-KEYS",
       "analysis/gameplay/extracted/data/key_items.json (e08; sha256 21b4458288c3a0c1...)",
       "assets[3]: KEY_GODDESS_FRAGMENT, KEY_GOLD, KEY_SILVER",
       Confidence::Confirmed,
       "KEY_GODDESS_FRAGMENT unlocks DA_Drink_0120 on first grant and has "
       "GrantOnFamDefeatedBy=DA_SkillItemV2_0009; KEY_GOLD/KEY_SILVER have neither field."},
      {"DATA-DECKS",
       "analysis/gameplay/extracted/data/deck_templates.json (e08; sha256 7d34d7c095f54eed...)",
       "assets[4]: DA_DeckTemplate00..03",
       Confidence::Confirmed,
       "00 Rate 60 3S/3W; 01 Rate 40 4S/2W; 02 no Rate 5S/1W; 03 no Rate 6S/0W."},
      {"DATA-LEVELS",
       "analysis/gameplay/extracted/data/tables/DT_PlayerLevelStatus.json (e08; sha256 "
       "f8f6cfe566181998...)",
       "rows 1..20",
       Confidence::Confirmed,
       "20 rows: XPToThisLevel, XPToThisLevelHard, AlcoholMax 15..34, TrickCount, HandLimit, "
       "LP, SoulCapacity, SoulVariety. Row 1 AlcoholMax 15 differs from InitialAlcoholMax 14."},
      {"LOC-DRINKS",
       "analysis/gameplay/extracted/text/DA_LocalizeTextData_Drink.json",
       "SYS_02BOT_* entries",
       Confidence::Confirmed,
       "Localized drink names/descriptions only; numeric ABV comes from DATA-DRINKS."},
      {"LOC-TRICK",
       "analysis/gameplay/extracted/text/DA_LocalizeTextData_Trick.json",
       "SYS_00TRK_00_01..04 (Lv labels), SYS_00TRK_01..10 rank texts",
       Confidence::Confirmed,
       "Localized rank effect semantics for skill 0001..0010; used to cross-check b09 scalar "
       "decodes (Check 30/60/90, Double-Fist 10/25/50, Cool Off -8/-3..-10/-1, Demon's Blessing "
       "x2..x5, Bell 50/70/90/100, Breakthrough RemoveGlass + Check, Doping liver cards, Heaven "
       "or Hell coin speed, Pukey Kiss shift/forced checks, Resetting Shot reroll + Check)."},
      {"LOC-BUFF",
       "analysis/gameplay/extracted/text/DA_LocalizeTextData_Trick.json",
       "SYS_00TRK_101_* (Demon's Liver Lv.1..MAX) and SYS_00TRK_201_* (Bad Buzz Lv.1..MAX)",
       Confidence::Confirmed,
       "Localized buff text: each Demon's Liver reduces intoxication gain by 1..4, Bad Buzz "
       "increases it by 1..4, both disappear after two turns."},
      {"LOC-FAMRULE",
       "analysis/gameplay/extracted/text/DA_LocalizeTextData_FamRule.json",
       "SYS_01RUL_01_00..19_01 (38 entries; 0010 keys SYS_01RUL_10_00/01 absent)",
       Confidence::Confirmed,
       "Localized rule names/effects used for Fam rule behaviour flags, including 0001 x2 "
       "coins/ABV/gauge, 0002 x3/next turn, 0003 Water, 0004 Hellspirytus, 0005 special x2 "
       "(disabled), 0006 halve Femme + Astaquila, 0007 chaos trick, 0008 ABV>=5, 0009 +20 "
       "requirement, 0011 Water/Hellspirytus only, 0012 limit, 0013 Demon's Decree, 0014 Last "
       "Call (Overkill exceeding Max by +10, else reset to Max-6), 0015 hangover, 0016 blind "
       "shuffle (disabled), 0017 Femme's Blessing (max -10 unless player drink stronger), 0018 "
       "Prohibition, 0019 Trick Tax."},
      {"LOC-HELP",
       "analysis/gameplay/extracted/text/DA_LocalizeTextData_Help.json",
       "HELP_000..060 (14 entries)",
       Confidence::Confirmed,
       "HELP_000 3 glasses per turn; HELP_010 liquor combination/coins; HELP_020 required "
       "intoxication for cards; HELP_040 Femme changes rules every 3 glasses she drinks; "
       "HELP_050 One Drink One Chat gives both +1 starting intoxication next showdown; "
       "HELP_060 intoxication is XP and raises LEVEL."},
      {"PARAM-B09",
       "analysis/gameplay/skill_items.json (b09 raw extract; sha256 3310defb806711a4...)",
       "skill_items_v2[].effect_exports[] candidate_values.int32_at_0 + raw_hex int32@4",
       Confidence::Medium,
       "Rank effect scalar payloads are unversioned-save candidate decodes, cross-checked "
       "against LOC-TRICK rank texts. param=int32@0; param2=int32@4 is consumed only for "
       "BP_SkillEffect_AddDrawCard_C (Check count) and 0010 bonus check count (1)."},
      {"RNG-POLICY",
       "clean-room host implementation (src/gameplay/bar_rules.cpp DeterministicRng)",
       "SplitMix64 + modulo uniform + 1e-6 weighted roll",
       Confidence::Low,
       "Deterministic host policy for tests/replays; NOT claimed to match the original game's "
       "random number generator, its seed, or roll ordering. Double-Fist's roll domain/compare "
       "(1..100, RandomPercent >= roll) is separately proven in MULTIPLY-ALCO-EFFECT."},
      {"DRINKER-CANDRINK",
       "shipping exe BCS_DrinkerStatusComponent::CanDrink thunk 0x144cf6d30",
       "mov eax,[rcx+0x12c]; cmp [rcx+0x124],eax; setl al",
       Confidence::Confirmed,
       "Exact formula: current_alcohol(+0x124) < alcohol_max(+0x12c). Implemented as "
       "can_drink(); no hook."},
      {"DRINKER-WOULD-BUST",
       "shipping exe BCS_DrinkerStatusComponent::WouldBustOnDrink thunk 0x144cfb360 -> impl "
       "0x144dab4b0",
       "call 0x144daa870; edx=current(+0x124)+delta; cmovs edx,0; cmp edx,max(+0x12c); setge al",
       Confidence::Confirmed,
       "Preview delta from 0x144daa870; negative sum clamped to 0 (cmovs with esi=0); returns "
       "clamped_sum >= alcohol_max. Implemented as would_bust_on_drink()."},
      {"DRINKER-IS-BUSTABLE",
       "shipping exe BCS_DrinkerStatusComponent::IsBustable thunk 0x144cf8d00",
       "mov eax,[rcx+0x12c]; cmp [rcx+0x124],eax; setg al",
       Confidence::Confirmed,
       "Exact getter: current > max (strict). Distinct from WouldBustOnDrink and the Drink() "
       "bust flag, which use >=. Implemented as is_bustable()."},
      {"DRINKER-OVERFLOW",
       "shipping exe BCS_DrinkerStatusComponent::GetAlcoholOverflow thunk 0x144cf7770 -> impl "
       "0x144daa4d0",
       "edx=current(+0x124)-max(+0x12c); test edx,edx; cmovg eax(0),edx",
       Confidence::Confirmed,
       "Exact formula: max(0, current - max). Implemented as alcohol_overflow()."},
      {"DRINKER-PERCENT",
       "shipping exe BCS_DrinkerStatusComponent::GetAlcoholPercent thunk 0x144cf77a0 -> impl "
       "0x144daa4f0",
       "max<=0 -> xorps xmm0,xmm0; else cvtdq2ps, divss, minss xmm0,[0x146926338]=1.0f",
       Confidence::Confirmed,
       "Exact formula: max <= 0 ? 0.0f : min(float(current)/float(max), 1.0f). Negative "
       "current is not clamped below. Implemented as alcohol_percent()."},
      {"DRINKER-SET-CURRENT",
       "shipping exe BCS_DrinkerStatusComponent::SetCurrentAlcohol thunk 0x144cfa750 -> tail "
       "0x144dab010; AddCurrentAlcohol 0x144cf6960 -> 0x144da9700; effect apply 0x144da9910",
       "0x144dab010: old current saved +0x128; eax = edx>0 ? edx : 0 (cmovg); store +0x124; "
       "if r8b==0 store +0x128; ratio +0x130 = alcohol_percent; state byte +0x1a0 from float "
       "thresholds [0x146a129cc,0x1469698a0]; delegate +0x1c8 / +0xd0. 0x144da9910: negative "
       "accumulated result floored to 0 (cmovs) and clamped [-99,99].",
       Confidence::Confirmed,
       "U13 floor clamp resolved: new current = max(0, raw). RuleHooks::clamp_intoxication "
       "removed; clamp_intoxication() implements the proven floor. AddCurrentAlcohol adds "
       "delta, updates stats/listeners only when delta>0, then tail-jumps SetCurrentAlcohol's "
       "0x144dab010 with flag r8b=1."},
      {"DRINKER-BUST-FLAG",
       "shipping exe BCS_DrinkerStatusComponent::Bust thunk 0x144cf6d10 -> 0x144da9860; "
       "Drink 0x144da9b50 tail 0x144daa37f..0x144daa4ac; IsBusted thunk 0x144cf8d30",
       "Bust: byte [rcx+0x120]=1, multicast +0x1c8, event +0xc0. IsBusted: movzx eax,[rcx+0x120]. "
       "Drink: if [rbp+0x7f]==0 and current(+0x124) >= max(+0x12c) (jl skips) set +0x120=1, "
       "same delegate/event, return al=0; else al=1. GA_MainGameState_Cheer sets "
       "IsBustedPlayer/IsBustedBartender = !DrinkReturnValue.",
       Confidence::Confirmed,
       "Proven: the drink bust threshold is current >= max (not >). Implemented as "
       "is_busted(), drink_apply() (U06). Remaining U06/U21: where Last Call reset (max-6) and "
       "Overkill (>= max+10) are applied and how that maps to the bBusted flag/Drink return."},
      {"DRINKER-DRINK-CORE",
       "shipping exe BCS_DrinkerStatusComponent::Drink 0x144da9b50 (wrapper 0x144cf70e0, via "
       "0x144da9a40), PreviewAlcoholDelta 0x144daa870 (wrapper 0x144cf9bc0, via 0x144daa850), "
       "GiveDeltaAlcohol getter 0x144ce4a30, SetCurrentAlcohol tail 0x144dab010",
       "per-drink: cvtdq2ps(int[drink+0x4c]) * mulss(mult_i or 1.0f@0x146926338); cvttss2si "
       "trunc; clamp [-99,99]. Preview: for GiveDeltaAlcohol effects total += [effect+0x70]. "
       "Drink: cur = max(0, cur + total); percent/state byte (+0x1a0: >0.6f->2, >0.2f->1, "
       "else 0); bustSkip==0 && cur >= max sets +0x120 and returns false.",
       Confidence::Confirmed,
       "U05/U06/U13 native core implemented as pre_drink_delta(), hydrate_current(), "
       "preview_give_delta_add(), drink_apply(), is_busted(). Remaining U05: 0x144da9910 "
       "per-drink effect adjustment and 0x144cf5720 non-AddAlcohol total transform (BP effects "
       "such as buffs/Fam rule multipliers/reversal/halving) remain isolated via "
       "RuleHooks::resolve_alcohol_delta. GodMode helpers 0x144d9c800/0x144d9c820 are documented "
       "but not modeled (host has no GodMode flag)."},
      {"MULTIPLY-ALCO-EFFECT",
       "cooked BP_DrinkResultEffect_MultiplyAlco + BP_SkillEffect_ReduceAlcoholResultRandom "
       "Kismet; CDO AlcoholMultiplier=0.5; skill_items.json DA_SkillItemV2_0002 effect_exports "
       "int32_at_0 = 10/25/50; exe 0x144da9910/0x144cf5720 effect apply",
       "MultiplyAlco::GetApplyResultToAlcohol: if Alcohol > 0 -> FTrunc(double(Alcohol) * "
       "Multiplier) else Alcohol unchanged. ReduceAlcoholResultRandom::ExecuteUbergraph: "
       "RandomIntegerInRange(1,100); GreaterEqual_IntInt(RandomPercent, roll); if true spawn "
       "MultiplyAlco, SetDoublePropertyByName(Multiplier=AlcoholMultiplier 0.5), set "
       "OwnerSkillItem, append to Player DrinkerStatus DrinkResultEffects.",
       Confidence::Confirmed,
       "U04 Double-Fist resolved: roll 1..100 inclusive, success when RandomPercent >= roll; "
       "effect result = trunc(alcohol*0.5) for alcohol>0, unchanged for alcohol<=0. Rank 0 has "
       "only SelectGlassTwice (no roll); ranks 1..3 payloads 10/25/50. RuleHooks::divide_round "
       "removed from this path. Full multi-effect ordering on 0x144da9910 (drink byte +0x54 "
       "branch, [-99,99] clamp) remains U05."},
      {"FAM-BEHAVIOR",
       "LOC-FAMRULE + DATA-FAM",
       "describe_fam_rule() id->flag table",
       Confidence::High,
       "Rule 0005/0010/0016 are typed disabled; 0010 is additionally marked blocked (disabled, "
       "missing localization keys, no ability). Other flags derive from localized rule text and "
       "typed ability names/magnitudes."},
      {"FAM-PERCENT",
       "0x144dcda50 Fam-skill gate + 0x144d91310 FamAlcoholPercent condition + 0x144d61630 "
       "CompareOp",
       "fam_skill_percent_condition(): RequiredFamAlcoholPercent predicate (U02 resolved)",
       Confidence::Confirmed,
       "Native gate 0x144dcda50: pct(+0x150) <= 0 passes; max <= 0 fails; else signed 64-bit "
       "cross-multiply cur*100 >= pct*max with cur=[Fam+0x124], max=[Fam+0x12c]. EventScript "
       "condition 0x144d91310 uses trunc(cur*100/max) against CompareOp 0..5; cooked rule 0006 "
       "has pct=50 and RequiredUnlockedDrinks=[DA_Drink_0120]. Hook removed from RuleHooks (p15)."},
      {"FAM-ELIGIBILITY",
       "DATA-FAM + DATA-MAIN + LOC-FAMRULE + FAM-PERCENT",
       "fam_rule_eligible(): enabled, special-drink count, required drink unlocks, alcohol percent",
       Confidence::High,
       "Typed preconditions; RequiredFamAlcoholPercent uses recovered fam_skill_percent_condition() "
       "(U02 resolved, FAM-PERCENT); hard mode ignores the alcohol condition for 0006 per "
       "DATA-MAIN HardModifiers."},
      {"FAM-SELECT",
       "DATA-MAIN HardModifiers + LOC-FAMRULE",
       "select_fam_rule(): weighted pick among eligible rules in catalog order",
       Confidence::High,
       "Reference weight 1.0; hard mode combo pick uses FamSkillComboWeightMultipliers (0006 "
       "x2.0) when ctx.combo_pick; U09 hook can override."},
      {"FAM-ACTIVATE",
       "LOC-FAMRULE SYS_01RUL_06_01 + DATA-FAM 0006",
       "apply_fam_rule_activation(): 0006 halves current Fam intoxication",
       Confidence::Medium,
       "Activation emits FamRuleActivated with coin/ABV multipliers from typed "
       "EventMagnitude. Double-Fist MultiplyAlco rounding is proven (MULTIPLY-ALCO-EFFECT) but "
       "the 0006 Fam-intoxication halving implementation/rounding is not traced; isolated in "
       "U04 via RuleHooks::fam_activation_halve (default before/2)."},
      {"FAM-GAUGE",
       "DATA-FAM MultiplyGlassAlcohol + 0x144dd4630/0x144df7260/0x144df2fa0 + LOC-HELP HELP_040",
       "advance_fam_rule_gauge(): threshold 3 glasses, gauge step scaled by MultiplyGlassAlcohol magnitude (0001 x2, 0002 x3), 0002 next turn",
       Confidence::High,
       "Native handler 0x144dd4630 installs +0x638 = round(2*mag+0.5)>>1 (min 1) and weak ptr +0x63c; "
       "0x144df2fa0 multiplies non-null drinks by +0x638. Threshold 3 is GetFamRuleGaugeMax fallback."},
      {"FAM-GAUGE-NATIVE",
       "shipping exe BCS_MainGameSubsystem::AddFamRuleGauge 0x144deb110 (wrapper 0x144d1b7f0), "
       "SetFamRuleGaugeClamped 0x144df71f0, GetFamRuleGaugeMax 0x144df1660 (wrapper "
       "0x144d1f7a0), ApplyFamSkillCombo 0x144deb9f0 (wrapper 0x144d1bfe0)",
       "gauge max = [subsys+0x2d0] ? max(item[+0x1f8],1) : 3; AddFamRuleGauge: delta<=0 no-op; "
       "total = [subsys+0x630] + [subsys+0x634] + delta; overflow' = min(max(total-max,0), "
       "0x7fffffff); gauge' = clamp(min(total,max),0,max)(0x144df71f0). Combo: itemA null -> 0; "
       "partner = itemB if itemB != 0 && itemB != itemA else 0.",
       Confidence::Confirmed,
       "Implemented as fam_gauge_max(), fam_gauge_add(), fam_combo_partner(); p87 resolves the "
       "rule 0001/0002 gauge multiplier (0x144dd4630). Remaining U12: per-glass call cadence, "
       "ResetFamRuleGauge 0x144df5cd0, effect activation 0x144dcefc0 and cost helper lookups."},
      {"BLESSING-FORMULA",
       "shipping exe BCS_MainGameSubsystem::GetBlessedAlcohol 0x144df0bb0 (wrapper 0x144d1e5a0), "
       "GetDrinkBlessingCount 0x144df1060 (wrapper 0x144d1f240), BCS_DrinkDataAsset::"
       "GetBlessingMultiplier 0x144cf78f0",
       "GetBlessingMultiplier: 1 << clamp(drink[+0xac],0,16). GetBlessedAlcohol: count = "
       "TMap(+0x178)[drink+0x34]; shift = clamp(min(count,16) - drink[+0xac],0,16); 32-bit "
       "add eax,eax loop => base[+0x4c] << shift.",
       Confidence::Confirmed,
       "Implemented as blessing_multiplier() and blessed_alcohol(). Blessing count writer/epoch "
       "scope and rule 0006 SetFamDrinkBlessing 0x144df71b0 callers remain outside bar_rules "
       "(U12)."},
      {"COST-ROUND",
       "shipping exe RoundScaledCost helper 0x144decd20 used by GetCoinChangeFamRuleCost "
       "0x144df0c30 and GetFamRuleChangeCost 0x144df1400",
       "validate a,b: non-finite or <0 -> 1.0 (0x146926338); double a*value*b; roundpd "
       "nearest-even; min 2147483647.0 (0x41dfffffffc00000); max 0; cvttsd2si.",
       Confidence::Confirmed,
       "Implemented as round_scaled_cost(). The cost helper inputs (round data 0x144df17e0, "
       "discount 0x144e2da80, subsystem scalars +0x39c/+0x17e0) remain U12."},
      {"SKILL-RANK-MATH",
       "shipping exe BCS_SkillDataFunctionLibrary: FillRankRequiredAlcohol helper 0x144dcfc10, "
       "GetEffectiveTrickRank 0x144dce5f0 (wrapper 0x144d1f580), "
       "GetEffectiveTrickRequiredAlcohol 0x144dce860 (wrapper 0x144d1f650), "
       "GetRankRequirementOffset 0x144dce9d0, IsOffsetOrPercentMode 0x144dd0190",
       "count==0 -> RequiredAlcohol(+0x84), percentage: max>0 ? -((cvtss2si(-0.5f - "
       "(float32(max)*0.02f)*float32(v))>>1)) : 0. count>0 -> arr[min(count-1,i)] (+max when "
       "OffsetFromAlcoholMax, or 0 when max<=0), clamp >=0, prefix max. need = base - "
       "(cvtss2si_rne(-0.5f - float32(req)*float32(w+w))>>1); +offset (clamped >=0) when "
       "offset!=0. eff rank: k=clamp(baseRank,0,3)..1 first cur>=need(k) else 0.",
       Confidence::Confirmed,
       "Implemented as fill_rank_required_alcohol(), rank_requirement_need(), "
       "effective_trick_rank(), effective_trick_required(); evaluate_card_requirement() now "
       "fills thresholds through fill_rank_required_alcohol. Remaining U07: writer of "
       "SoulSubsystem+0x2bc (rule 0009 +20 is a hypothesis), [subsys+0x47c]/[0x488] values, "
       "PlayerProgress rank lookup 0x144e0b7f0; isolated via RuleHooks::effective_rank_thresholds."},
      {"FAM-OVERKILL",
       "shipping exe BCS_MainGameSubsystem::IsFamOverkill 0x144df26b0 (wrapper 0x144d23970)",
       "famStatus = [subsys+0xb8] ? [subsys+0xb8]->[0x340] : null; other = [subsys+0xb0] ? "
       "[subsys+0xb0]->[0x340] : null; overflow = famStatus ? max(0, fam.cur-fam.max) : 0; "
       "threshold = [subsys+0x2d0] ? max(item[+0xec],1) : 10; true iff famStatus && other && "
       "overflow >= threshold && other.byte[+0x120]==0.",
       Confidence::Confirmed,
       "Implemented as is_fam_overkill(). OverkillOnly BP effect (class getter 0x144ce6f00), "
       "Last Call comparator and FamAlcoholMaxMultiplier application remain U21."},      {"FAM-COINS",
       "LOC-FAMRULE SYS_01RUL_01_00/02_00 + DATA-FAM magnitudes",
       "adjust_coin_amount(): 0001 x2, 0002 x3, others x1",
       Confidence::High,
       "Applies to earned and spent amounts (localized 'Coins earned and spent are doubled/"
       "tripled'); multiplier read from typed MultiplyCostCoin EventMagnitude."},
      {"BOTTLE-OPTIONS",
       "DATA-DRINKS + DATA-MAIN + LOC-FAMRULE + LOC-DRINKS",
       "build_bottle_options(): unlocked non-draw-only bottles plus active rule additions/filters",
       Confidence::High,
       "Base pool = ctx.unlocked_drinks excluding bDrawOnlyByTransform drinks (0030/0040/0120); "
       "active rule adds 0030/0040/0120 (0003/0004/0006), restricts to {0030,0040} (0011), "
       "filters ABV>=5 (0008) or doubles special weights (0005, disabled)."},
      {"DRINK-CLASSIFY",
       "p04 U01: InitDrinkDeckOption 0x144df1ff0 / 0x144df2217 (cmp dword [drink+0x4c],4; "
       "setge) + bar_rule_vectors U01",
       "drink_strength(): Strong iff BCS_DrinkDataAsset::Alcohol >= 4, else Weak",
       Confidence::Confirmed,
       "Deck split at MS+0xd8 uses this predicate; 12 cooked drinks match (strong 20/40/80/90/"
       "100/110, weak 10/30/50/60/70/120)."},
      {"DECK-PATTERN",
       "DATA-MAIN DrinkDeckPatterns + LOC-HELP HELP_000",
       "build_turn_glasses(): weighted pattern pick, 3 glasses",
       Confidence::High,
       "Patterns and weights are typed data; strong/weak split uses proven drink_strength()."},
      {"DECK-DRAW",
       "DATA-MAIN + clean-room sampling policy",
       "build_turn_glasses(): GlassDraw slots",
       Confidence::Medium,
       "Reference policy: weighted picks with replacement, strong glasses in leading slots then "
       "weak; slot order and replacement behaviour isolated in U14."},
      {"DECK-TEMPLATE",
       "DATA-DECKS + DATA-MAIN DrinkDeckPatterns",
       "DA_DeckTemplate00..03 lookup vs main-rule patterns",
       Confidence::Medium,
       "Typed deck templates are exposed via catalog.deck_templates; their runtime link to "
       "DrinkDeckPatterns is unobserved (U18)."},
      {"TRANSFORM",
       "DATA-MAIN DrinkTransformRules + DATA-DRINKS bDrawOnlyByTransform",
       "reference_resolve_transform(): catalog order, roll<Rate, first win, no chaining",
       Confidence::Medium,
       "Typed rules: 0010->0030 rate 30, 0010->0040 rate 100, both require target unlocked. "
       "Unlocked-target source and roll order isolated in U03."},
      {"BARTENDER-ABV",
       "0x144deb320 bAlcoholFollowsBartender consumer + 0x144dd2790 Halve activate + "
       "0x144df6d40/0x144dedad0 snapshot set/clear",
       "base_abv_reference(): blessing-shifted bartender ABV with Halve snapshot (U10 resolved)",
       Confidence::Confirmed,
       "Consumer 0x144deb320 recomputes runtime copy Alcohol(+0x4c) when bAlcoholFollowsBartender"
       "(+0x60): base = valid ability snapshot ctx[+0x3e8/+0x3f0] (written post-halve by Halve "
       "activate 0x144dd2790, cleared by deactivate 0x144dd2910) else live Fam current; "
       "alcohol = clamp[-99,99]((1 << clamp(AppliedBlessingCount(+0xac),0,16)) * base). "
       "Cooked drink 0120 has bAlcoholFollowsBartender=true, Alcohol=1. Hook removed (p15)."},
      {"GLASS-ABV",
       "DATA-DRINKS + DATA-FAM + LOC-TRICK + LOC-FAMRULE + LOC-BUFF + DRINKER-DRINK-CORE + "
       "BARTENDER-ABV",
       "resolve_glass_intoxication(): pre_drink_delta(base, glass_multiplier) * Fam ABV "
       "multiplier + buff offset",
       Confidence::Medium,
       "Base ABV * glass multiplier uses the proven pre_drink_delta() native step (trunc, "
       "[-99,99]); Fam ABV multiplier/buffs remain reference ordering (U05). Astaquila 0120 "
       "base ABV uses recovered base_abv_reference() (U10 resolved, BARTENDER-ABV: Halve "
       "snapshot while valid else live Fam current, blessing shift, [-99,99] clamp); Demon's "
       "Blessing x2..x5; Fam 0001 x2 / 0002 x3; buffs +/-1..4 held by player; Water 0030 "
       "ignores per-glass alcohol effects (buffs ignored); 0013 Demon's Decree reverses Fam "
       "glass ABV."},
      {"GLASS-DELTA",
       "LOC-TRICK 0002 + LOC-BUFF + MULTIPLY-ALCO-EFFECT + DRINKER-DRINK-CORE + clean-room "
       "pipeline policy",
       "resolve_glass_intoxication(): multiply_alcohol_result(final_abv, 0.5) when "
       "halve_result; remaining order/effect pipeline exposed to U05 hook",
       Confidence::Medium,
       "Double-Fist halving uses the proven MultiplyAlco formula (positive final ABV -> "
       "trunc(abv*0.5); non-positive unchanged); divide_round hook removed from this path. "
       "pre_drink_delta() implements the proven per-drink base*float-multiplier step; "
       "ordering of Fam rule multipliers, buffs, Water ignore flag, 0013 reversal and multiple "
       "effect objects (0x144da9910 / 0x144cf5720) remains U05."},
      {"BUFF-CARDS",
       "DATA-SKILLS 0101-0204 + LOC-BUFF",
       "buff_alcohol_offset(), make_buff_card(), tick_buff_cards()",
       Confidence::High,
       "Offset from typed OffsetAlcoholResult param (-1..-4 Demon's Liver, +1..+4 Bad Buzz); "
       "AutoRemoveRemainTurn=2; tick timing relative to turns isolated in U17."},
      {"BUST",
       "LOC-FAMRULE 0014 + LOC-HELP + DRINKER-SET-CURRENT + DRINKER-BUST-FLAG + FAM-OVERKILL",
       "apply_intoxication_delta(): clamp_intoxication, bust when new >= max, Last Call "
       "reset/Overkill; is_fam_overkill() proven helper",
       Confidence::High,
       "Proven: floor clamp at 0 (DRINKER-SET-CURRENT), bust threshold new >= max "
       "(DRINKER-BUST-FLAG / DRINKER-WOULD-BUST), and IsFamOverkill threshold/comparator "
       "(FAM-OVERKILL). Remaining reference policy: Fam under 0014 resets to max-6 on "
       "non-Overkill and Overkill at new-max >= 10, isolated in U06/U21 via "
       "RuleHooks::evaluate_bust (invoked only when the proven bust threshold fires)."},
      {"FEMME-BLESSING",
       "LOC-FAMRULE SYS_01RUL_17_01 + DATA-FAM 0017 + FEMME-TRIGGER",
       "evaluate_femme_blessing(): femme_trigger(player_abv, fam_abv) + "
       "femme_max_down(max, 0, 10)",
       Confidence::High,
       "Trigger comparator/latch/bust path proven in FEMME-TRIGGER and now used directly; "
       "RuleHooks::femme_blessing_triggers removed (U11 resolved). Rule 0017 amount 10 comes "
       "from localized text (ability +0x4e8 value not yet read from BP defaults) and the base "
       "max source 0x144e0a180/cumulative +0x644 wiring/restore remains U20."},
      {"FEMME-TRIGGER",
       "shipping exe BCS_FamSkillAbility_PlayerMaxDownUnlessStronger 0x144dd55f0 (wrappers "
       "0x144cf92b0 / 0x144cf96d0 -> 0x144dd5090 / 0x144dd50a0) and AddMaxDownAndSetPlayerMax "
       "0x144deb260 (SetPlayerMaxToLevelBaseMinusDown 0x144e0a180/0x144daafa0)",
       "epoch [subsys+0x37c]; mode 1 (player) accumulates sat_add32 at +0x500, mode 0 (fam) at "
       "+0x504; flags +0x508/+0x509; once both seen latch +0x50a=1; cmp [0x500],[0x504] -> "
       "trigger iff playerAcc <= famAcc. Max-down: amount<=0 no-op; [subsys+0x644]=min(INT_MAX, "
       "+amount); new max = max(0, base-[0x644]). Mode 0 + outer status !busted(+0x120) && "
       "current>=max -> Bust 0x144da9860.",
       Confidence::Confirmed,
       "Implemented as femme_trigger(), femme_bust(), femme_max_down(), "
       "femme_blessing_record_update(). Tie and zero-zero trigger; latch is consumed even when "
       "playerAcc > famAcc. U11 resolved; RuleHooks::femme_blessing_triggers removed. Remaining "
       "U20: base max 0x144e0a180, rule 0017 amount +0x4e8 value, max restore."},
      {"SKILL-REQUIREMENT",
       "DATA-SKILLS + LOC-HELP HELP_020 + LOC-FAMRULE 0009 + SKILL-RANK-MATH",
       "evaluate_card_requirement(): fill_rank_required_alcohol() + Brain Fog +20 + hook",
       Confidence::High,
       "Thresholds filled through the proven FillRankRequiredAlcohol table semantics "
       "(Fixed/OffsetFromAlcoholMax/percentage/prefix max; SKILL-RANK-MATH). 0009 offset mode "
       "maps to alcohol_max + {-4,-3,-2,-1} with clamp >=0; active Fam rule 0009 adds +20 to "
       "active skills (writer of SoulSubsystem+0x2bc still U07 hypothesis in hook override)."},
      {"SKILL-BLOCKERS",
       "LOC-FAMRULE 0012/0018/0019 + clean-room HandBlockState",
       "apply_hand_blockers(): prohibition, limit, trick tax",
       Confidence::Medium,
       "Which cards are sealed/limited and coin amount for Trick Tax are tracked by the caller "
       "and isolated in U19."},
      {"SKILL-RANK-PARAM",
       "LOC-TRICK SYS_00TRK_01..10 + PARAM-B09",
       "rank_parameters(): per-skill rank scalar mapping",
       Confidence::Medium,
       "Scalar params are b09 candidate decodes validated against localized rank text; zero "
       "payload defaults for 0004 Lv.1 (x2) and 0008 Lv.1 (100%) isolated in U22; 0009 raw "
       "ClearCards mismatch in U15."},
      {"SKILL-USE",
       "DATA-SKILLS + LOC-TRICK + LOC-BUFF + PARAM-B09 + MULTIPLY-ALCO-EFFECT",
       "resolve_skill_use(): validation, CardUsed, SkillEffectRolled chance rolls",
       Confidence::Medium,
       "Reference use resolution for active skills 0001..0010. Proven for 0002 Double-Fist: "
       "roll RandomIntegerInRange(1,100), success when RandomPercent >= roll, only when the "
       "ReduceAlcoholResultRandom effect exists (rank 0 has none). Other skills' roll protocol "
       "remains reference percent uniform [0,100) from RNG-POLICY; Doping count uses "
       "ctx.glasses_drunk (U08); state changes beyond the outcome are caller-applied."},
      {"SKILL-DRAW",
       "DATA-SKILLS RandomDrawRate/HandCountDrawDecay + clean-room draw policy",
       "skill_draw_weight(), draw_random_skill()",
       Confidence::High,
       "Reference weight = RandomDrawRate * 0.7^copies_in_hand for 0002/0003; draw pool = "
       "enabled selectable active skills with positive weight; U08 hook overrides."},
      {"KEY-ITEM",
       "DATA-KEYS + LOC-HELP",
       "key_item_for_fam_defeat_skill(), grant_key_item()",
       Confidence::High,
       "GoddessFragment is granted when Fam is defeated by skill 0009 and unlocks 0120 on "
       "first grant; Gold/Silver have no typed unlock or defeat skill."},
      {"LEVEL",
       "DATA-LEVELS + LOC-HELP HELP_060",
       "level_for_xp(): highest row whose XPToThisLevel(Hard) <= total_xp",
       Confidence::High,
       "Assumes XPToThisLevel columns are cumulative total XP; exact XP sources and hard-mode "
       "column selection isolated in U23."},
      {"LOOP-TRANSITIONS",
       "analysis/gameplay/state_machine.json (b05) + reports/tasks/b05.md",
       "T01..T27 main_game transitions annotated with g01 rule entry points",
       Confidence::Medium,
       "State names/triggers copied verbatim from b05; mapping to rules is this task's "
       "annotation. Mixed confirmed/hypothesized transitions are Confidence::Medium, purely "
       "hypothesized ones Confidence::Low."},
  };
  return table;
}

const EvidenceRef* find_evidence(std::string_view rule_id) {
  for (const EvidenceRef& ref : evidence_table()) {
    if (ref.rule_id == rule_id) {
      return &ref;
    }
  }
  return nullptr;
}

const std::vector<UnresolvedMechanic>& unresolved_mechanics() {
  static const std::vector<UnresolvedMechanic> table = {
      {"U03", "Drink transform decision, order and unlocked-target semantics",
       "TransformRuleDef is typed (0010->0030 rate30, 0010->0040 rate100, both "
       "bRequireTargetUnlocked) but the RNG roll protocol, whether transforms can chain, and "
       "how target drinks 0030/0040 become 'unlocked' (initial unlocked set is only {0010,0020} "
       "and key items only unlock 0120) are not traced.",
       "Reference resolver rolls uniform(100) per matching rule in catalog order, triggers on "
       "roll < rate, first triggered rule wins, no chaining, requires target in "
       "unlocked_drinks; RuleHooks::resolve_transform replaces the whole resolver.",
       "Trace the native/Blueprint glass draw transform step (search GA_MainGameState_* / "
       "BCS_MainGameSubsystem for DrinkTransformRules/bRequireTargetUnlocked) and where "
       "UnlockedDrinks is mutated for 0030/0040.",
       {"TRANSFORM", "BOTTLE-OPTIONS"}},
      {"U04", "Fam 0006 activation halving (Double-Fist halving resolved)",
       "Double-Fist is proven (MULTIPLY-ALCO-EFFECT): roll 1..100, success when RandomPercent "
       ">= roll, positive alcohol -> trunc(alcohol*0.5), non-positive unchanged. Remaining "
       "unknown: how activating Fam rule 0006 halves current Fam intoxication (rounding, "
       "negatives, whether it uses MultiplyAlco/SetCurrentAlcohol).",
       "Double-Fist hook removed (multiply_alcohol_result + random_percent_succeeds). For 0006 "
       "activation, apply_fam_rule_activation uses before/2 as reference and isolates it in "
       "RuleHooks::fam_activation_halve.",
       "Disassemble the 0006 ability implementation (GA_FamSkillEffect_Astakila / native Fam "
       "skill ability) to find the halving call and whether it duplicates MultiplyAlco.",
       {"GLASS-DELTA", "FAM-ACTIVATE", "SKILL-USE"}},
      {"U05", "Per-glass intoxication delta pipeline order",
       "Proven: per-drink base delta = trunc(float32(alcohol) * multiplier) clamped [-99,99] "
       "(Drink core 0x144da9b50 / Preview 0x144daa870), plus GiveDeltaAlcohol effect +0x70 and "
       "MultiplyAlco 0.5 for Double-Fist. Remaining: ordering of the Fam rule ABV multiplier, "
       "buff offsets, Water bIgnorePerGlassAlcoholEffects, 0013 sign reversal, and the effect "
       "pipeline 0x144da9910 / 0x144cf5720 per-drink classification.",
       "resolve_glass_intoxication() computes pre_drink_delta(base, glass_multiplier) * "
       "fam_multiplier, adds player buff offsets (unless ignored), applies 0013 reversal, emits "
       "breakdown, then halves; full GlassDeltaInput passed to RuleHooks::resolve_alcohol_delta.",
       "Transcribe 0x144da9910 and 0x144cf5720 effect dispatch and compare intermediate order "
       "with resolve_glass_intoxication(), especially bIgnorePerGlassAlcoholEffects and rule "
       "0001/0002 ABV multipliers.",
       {"GLASS-ABV", "GLASS-DELTA", "BUFF-CARDS"}},
      {"U06", "Last Call / Overkill policy and outcome mapping (bust threshold resolved)",
       "Proven: Drink() sets bBusted(+0x120) and returns false when current >= max "
       "(DRINKER-BUST-FLAG); WouldBustOnDrink uses clamped(current+delta) >= max "
       "(DRINKER-WOULD-BUST); source is clamped at 0 (DRINKER-SET-CURRENT). Remaining: where "
       "Last Call resets to max-6, the Overkill threshold, interaction with 0017 max reduction, "
       "and how the reset maps back to the bBusted flag/Drink return and actor outcome.",
       "Threshold new >= max is fixed in apply_intoxication_delta. RuleHooks::evaluate_bust is "
       "invoked only when that threshold fires and can override the reference Last Call / "
       "Overkill outcome.",
       "Trace GA_MainGameState_Cheer / BustPlayer / BustBartender and the native 0014 "
       "OverkillOnlyFinish check, including where max-6 reset writes current intoxication.",
       {"BUST"}},
      {"U07", "Effective per-rank alcohol thresholds (rank math resolved)",
       "Proven: FillRankRequiredAlcohol 0x144dcfc10 (Fixed/OffsetFromAlcoholMax/percentage, "
       "clamp>=0, prefix max), GetEffectiveTrickRank 0x144dce5f0, "
       "GetEffectiveTrickRequiredAlcohol 0x144dce860, GetRankRequirementOffset 0x144dce9d0. "
       "Remaining: who writes SoulSubsystem+0x2bc (rule 0009 +20 hypothesis), runtime values "
       "of MainGameSubsystem+0x47c/+0x488, and PlayerProgress rank lookup 0x144e0b7f0.",
       "evaluate_card_requirement() fills thresholds via fill_rank_required_alcohol() with "
       "bRequiredAlcoholIsPercentage absent=false from the extracted data; +20 still applied "
       "to Active skills when rule 0009 is active, then RuleHooks::effective_rank_thresholds "
       "may replace. Exported effective_trick_rank()/effective_trick_required() implement the "
       "proven scaling loop for callers.",
       "Trace writers of SoulSubsystem+0x2bc / MainGameSubsystem+0x47c/+0x488 and disassemble "
       "PlayerProgress rank lookup 0x144e0b7f0; locate the rule 0009 / Brain Fog effect "
       "activation 0x144dcefc0 path and confirm whether the +20 applies to non-active cards.",
       {"SKILL-REQUIREMENT", "SKILL-RANK-MATH"}},
      {"U08", "Random card draw weight decay and Doping count scope",
       "HandCountDrawDecay=0.7 on 0002/0003 is typed, but the exact formula (per copy, per hand "
       "size, rounding), pool weighting, and Doping's 'for each glass you have drunk' scope "
       "(total turn glasses vs round glasses) are not traced.",
       "Reference weight = RandomDrawRate * 0.7^copies_in_hand (hand_size passed but unused); "
       "Doping count = ctx.glasses_drunk supplied by caller; both replaceable via "
       "RuleHooks::draw_weight and caller context.",
       "Disassemble the draw-phase card weight function and BP_SkillEffect_AddDrawCardByAlcoh_C "
       "to confirm exponent/base and which glass counter Doping reads.",
       {"SKILL-DRAW", "SKILL-USE"}},
      {"U09", "Fam rule selection weight (hard-mode combo multiplier)",
       "HardModifiers.FamSkillComboWeightMultipliers gives 0006 x2.0 when a combo pick happens, "
       "but it is unknown whether this multiplies, replaces, or is normalized only in combo "
       "offers, and whether weights are uniform per rule otherwise.",
       "Reference weight = 1.0, or 2.0 for 0006 when ctx.hard_mode && ctx.combo_pick; "
       "RuleHooks::fam_rule_weight receives that reference and returns the final weight.",
       "Trace the Fam rule suggestion/pick code (SuggestChangeRules / FamSkill selection) for "
       "FamSkillComboWeightMultipliers usage.",
       {"FAM-SELECT"}},
      {"U12", "Fam rule gauge policy",
       "Proven: AddFamRuleGauge 0x144deb110 (delta<=0 no-op; total=gauge+overflow+delta; "
       "overflow'=clamp(total-max,0,INT_MAX); gauge'=clamp(min(total,max),0,max)), "
       "GetFamRuleGaugeMax 0x144df1660 (rule item ? max(item+0x1f8,1) : 3), combo partner "
       "0x144deb9f0, blessing formulas 0x144df0bb0/0x144cf78f0 and RoundScaledCost 0x144decd20. "
       "Remaining: per-glass gauge step call cadence/turn boundary, reset behavior "
       "(ResetFamRuleGauge 0x144df5cd0), blessing-count writer and cost helper inputs.",
       "p87 resolved the gauge multiplier from native 0x144dd4630 MultiplyGlassAlcohol: "
       "gauge_multiplier = round(2*mag+0.5)>>1 (0001 -> 2, 0002 -> 3), scaled into the "
       "non-null Fam drink count by 0x144df2fa0. advance_fam_rule_gauge() applies the proven "
       "fam_gauge_add() clamp/overflow math with step = gauge_multiplier * glasses and "
       "threshold 3, then passes the reference result to RuleHooks::fam_rule_trigger. "
       "blessing_multiplier() is used by the U10 bartender base consumer; fam_combo_partner(), "
       "blessed_alcohol(), blessing_apply_step(), gauge_reset(), fam_gauge_max() and "
       "round_scaled_cost() remain exported helpers for their callers.",
       "Trace GA_MainGameState_* gauge updates (FamGauge / FemmeRuleCount), per-glass vs "
       "per-turn cadence and callers of AddFamRuleGauge 0x144deb110 / ApplyFamSkillCombo "
       "0x144deb9f0 / SetFamDrinkBlessing 0x144df71b0. Provisional p08 chat leads to verify: "
       "OnBartenderDrinkedForBlessing 0x144df2f20, IsFamRuleGaugeFull 0x144df2790.",
       {"FAM-GAUGE", "FAM-GAUGE-NATIVE", "BLESSING-FORMULA", "COST-ROUND"}},
      {"U13", "Intoxication floor clamp",
       "Whether intoxication is clamped at 0 immediately after each delta (Water -3, Cool Off "
       "-8, Demon's Decree) or only after bust checks is not traced.",
       "Reference clamps new intoxication to >= 0 before bust evaluation; replaceable via "
       "RuleHooks::clamp_intoxication.",
       "Disassemble the intoxication add function in BCS_MainGameSubsystem for Clamp/Min calls.",
       {"BUST", "GLASS-DELTA"}},
      {"U14", "Glass sampling from the filtered option pool",
       "The pattern counts (StrongDrinkCount/WeakDrinkCount) are typed, but sampling with vs "
       "without replacement, weighting by BottleOption weight, and slot ordering in the "
       "3-glass deck are unverified.",
       "Reference samples each strength bucket with replacement using option weights, strong "
       "slots first then weak; RuleHooks::sample_drinks receives the reference picks and "
       "returns replacements.",
       "Trace the glass draw/board shuffle code (GA_MainGameState_PlayDrinkToBoard / "
       "ShuffleDrinksOnBoard) to observe selection order and replacement.",
       {"DECK-DRAW", "TRANSFORM"}},
      {"U16", "Unused main-rule features: Search mode 4/5, SelfDestruct trick 3 x3, 0005/0016",
       "MaxSearchAvailableCount=4 / SearchAvailableCountDenominator=5 and SelfDestructTrick=0003 "
       "with SelfDestructUseCount=3 are typed in main_game_rule.json, but their runtime "
       "semantics (search sub-loop, card effects of 0003) are outside the modeled bar/drink/"
       "card rules. Fam rules 0005 (Inferno Seven) and 0016 (Blind Shuffle) are typed disabled.",
       "Exposed as typed MainRuleDef scalars and catalog entries; no invented runtime is "
       "implemented. Disabled rules are rejected by fam_rule_eligible.",
       "Trace BCS_SearchModeSubsystem and GA_MainGameState_SearchMode; confirm 0005/0016 "
       "enablement in a later patch/asset.",
       {"DATA-MAIN", "FAM-ELIGIBILITY"}},
      {"U17", "Buff card tick timing",
       "Buff/debuff cards are typed bAutoRemove=true, AutoRemoveRemainTurn=2, localized 'disappears "
       "after two turns', but whether the tick happens at turn end before/after the next draw "
       "or when the Fam rule changes is not traced.",
       "tick_buff_cards decrements remaining_turns by 1 and expires cards reaching 0; caller "
       "chooses which loop boundary invokes it (b05 T11 annotation).",
       "Trace the hand cleanup at State.DrawCard/SelectedGlassBoth Turn.End in "
       "GA_MainGameState_* and compare AutoRemoveRemainTurn handling.",
       {"BUFF-CARDS", "LOOP-TRANSITIONS"}},
      {"U18", "Deck templates vs drink deck patterns",
       "deck_templates.json has 4 templates (00 Rate60 3S/3W, 01 Rate40 4S/2W, 02 5S/1W, 03 "
       "6S/0W) while main_game_rule.json DrinkDeckPatterns has 4 different patterns (weights "
       "45/45/5/5 summing to 100). Their runtime link is not present in the typed data.",
       "Both tables are exposed in catalog; build_turn_glasses uses DrinkDeckPatterns (main "
       "rule). Deck templates are lookup-only for now.",
       "Find references to DA_DeckTemplate00..03 in Blueprint/native code (CustomDeck state) to "
       "confirm when templates are selected instead of the weighted patterns.",
       {"DECK-TEMPLATE", "DECK-PATTERN"}},
      {"U19", "Hand blocker card targeting (0012 Limit, 0018 Prohibition, 0019 Trick Tax)",
       "Localized text says random cards are unusable (0018), one random trick type is usable "
       "(0012), and cards require coins (0019), but which card ids/types are picked, the coin "
       "cost, and whether buff cards count are not in typed data.",
       "apply_hand_blockers() consumes caller-supplied HandBlockState flags and applies "
       "SealedByProhibition > LockedByLimitRule > NeedsCoinsTrickTax precedence.",
       "Trace the card lock flags in the hand widget/player state (SealRandomTricks/"
       "LockRandomTrickType/TrickTax) and Trick Tax coin cost.",
       {"SKILL-BLOCKERS"}},
      {"U20", "Femme's Blessing base max, rule 0017 amount and restore",
       "Proven: 0x144dd55f0 fires once per epoch when both callbacks are seen and playerAcc <= "
       "famAcc; AddMaxDownAndSetPlayerMax 0x144deb260 adds amount to cumulative +0x644 (sat32) "
       "and sets max = max(0, base - cumulative); mode 0 bust path (outer status not busted and "
       "current >= max -> Bust 0x144da9860) is proven. Remaining: base max function 0x144e0a180 "
       "semantics, the rule 0017 ability +0x4e8 amount default (10 taken from localization), "
       "and max restore/reset callers.",
       "evaluate_femme_blessing() uses femme_trigger() and femme_max_down(max, 0, 10) per call; "
       "stateful caller can use femme_blessing_record_update() with epoch/latch and pass the "
       "accumulated max-down into femme_max_down(); RuleHooks::femme_blessing_triggers removed.",
       "Decode 0x144e0a180 (base max) and 0x144e0a880/0x144e0ab30; read rule 0017 ability CDO "
       "+0x4e8 via cooked asset tooling; locate writers/restore of Subsystem+0x644.",
       {"FEMME-BLESSING", "FEMME-TRIGGER"}},
      {"U21", "Hard-mode FamAlcoholMaxMultiplier and Last Call Overkill boundary (IsFamOverkill resolved)",
       "Proven: IsFamOverkill 0x144df26b0 uses threshold = rule item ? max(item[+0xec],1) : 10 "
       "against fam overflow = max(0, cur-max), requiring fam/target status present and target "
       "not busted. Remaining: where HardModifiers.FamAlcoholMaxMultiplier=1.5 is applied "
       "(fam max start of round, display, rounding), Last Call text 'exceeding Max Intoxication "
       "by +10' boundary (>= max+10 vs > max+10) and the max-6 reset source.",
       "is_fam_overkill() implements the proven predicate. apply_intoxication_delta() still "
       "uses reference Last Call Overkill at new - max >= 10 and reset = max - 6 (clamped >=0), "
       "isolated through RuleHooks::evaluate_bust; FamAlcoholMaxMultiplier is exposed in "
       "catalog.main_rule.hard_modifiers for the battle setup caller.",
       "Trace where BCS_MainGameRuleDataAsset HardModifiers.FamAlcoholMaxMultiplier is read "
       "(round init), callers of IsFamOverkill 0x144df26b0 / OverkillOnly effect 0x144ce6f00, "
       "and inspect BCS_FamSkillAbility_OverkillOnlyFinish comparison/reset.",
       {"BUST", "DATA-MAIN", "FAM-OVERKILL"}},
      {"U24", "Fam rule hand-rewrite effects not modeled beyond flags",
       "Rules 0007 Chaos Trick (replaces all hand tricks randomly), 0015 Hangover (one card -> "
       "Bad Buzz), 0016 Blind Shuffle (disabled, face-down shuffle) depend on card-pool "
       "contents/hand manipulation not covered by the typed per-card data; 0007 excludes Demon's "
       "Liver and Bad Buzz per localization.",
       "describe_fam_rule exposes chaos_trick/hangover/blind_shuffle flags and a caller can "
       "implement hand rewrites using draw_random_skill; no invented random hand rewrite is "
       "performed by this module.",
       "Trace GA_FamSkillEffect_Hangover_C and BCS_FamSkillAbility_ChangeAllTricksRandom/Card "
       "pool code to confirm selection weights and exclusions.",
       {"FAM-BEHAVIOR", "SKILL-DRAW"}},
  };
  return table;
}

const UnresolvedMechanic* find_unresolved(std::string_view id) {
  for (const UnresolvedMechanic& item : unresolved_mechanics()) {
    if (item.id == id) {
      return &item;
    }
  }
  return nullptr;
}

const char* hook_status_name(HookStatus value) {
  switch (value) {
    case HookStatus::RemovedProven:
      return "RemovedProven";
    case HookStatus::ActiveBlocked:
      return "ActiveBlocked";
  }
  return "Unknown";
}

const std::vector<HookBinding>& hook_registry() {
  static const std::vector<HookBinding> table = {
      {"resolve_transform", "TRANSFORM", "U03", HookStatus::ActiveBlocked,
       "Typed transform rules exist; RNG protocol/chaining/unlock source unproven."},
      {"fam_activation_halve", "FAM-ACTIVATE", "U04", HookStatus::ActiveBlocked,
       "Only the 0006 Fam activation halving remains; Double-Fist halving is proven and "
       "unhooked."},
      {"resolve_alcohol_delta", "GLASS-DELTA", "U05", HookStatus::ActiveBlocked,
       "Per-glass ordering/multiple effect pipeline on 0x144da9910/0x144daa870 unproven."},
      {"evaluate_bust", "BUST", "U06", HookStatus::ActiveBlocked,
       "Invoked only after proven new >= max bust threshold; Last Call/Overkill policy U06/U21."},
      {"effective_rank_thresholds", "SKILL-REQUIREMENT", "U07", HookStatus::ActiveBlocked,
       "FillRankRequiredAlcohol math proven; SoulSubsystem+0x2bc rule 0009 +20 writer and "
       "MainGameSubsystem+0x47c/+0x488 scaling values unproven."},
      {"draw_weight", "SKILL-DRAW", "U08", HookStatus::ActiveBlocked,
       "Draw decay formula and Doping glass counter scope unproven."},
      {"fam_rule_weight", "FAM-SELECT", "U09", HookStatus::ActiveBlocked,
       "Hard-mode combo weight semantics unproven."},
      {"fam_rule_trigger", "FAM-GAUGE", "U12", HookStatus::ActiveBlocked,
       "Gauge max/carry/combo formulas proven; per-glass step call sites, rule 0001 x2 caller "
       "and reset policy unproven."},
      {"sample_drinks", "DECK-DRAW", "U14", HookStatus::ActiveBlocked,
       "Glass sampling replacement/order/weights unproven."},
      {"classify_drink", "DRINK-CLASSIFY", "", HookStatus::RemovedProven,
       "Removed: strong/weak split proven at InitDrinkDeckOption 0x144df1ff0/0x144df2217 "
       "(cmp [drink+0x4c],4; setge). Free function drink_strength() and "
       "build_turn_glasses()/reference_resolve_transform() use it directly."},
      {"divide_round", "MULTIPLY-ALCO-EFFECT", "", HookStatus::RemovedProven,
       "Removed: Double-Fist rounding proven at BP_DrinkResultEffect_MultiplyAlco "
       "(trunc(alcohol*multiplier) for alcohol>0, unchanged otherwise). The unproven 0006 Fam "
       "activation part moved to fam_activation_halve (U04)."},
      {"clamp_intoxication", "DRINKER-SET-CURRENT", "", HookStatus::RemovedProven,
       "Removed: floor 0 proven at 0x144dab010 (cmovg) and 0x144da9910 (cmovs); free function "
       "clamp_intoxication() implements it."},
      {"femme_blessing_triggers", "FEMME-TRIGGER", "", HookStatus::RemovedProven,
       "Removed: comparator/epoch/latch/bust/max-down proven at 0x144dd55f0 and 0x144deb260 "
       "(playerAcc <= famAcc triggers; tie/zero inclusive; once per epoch). Free functions "
       "femme_trigger(), femme_blessing_record_update(), femme_bust() and femme_max_down() "
       "implement them; base max/amount/restore remain U20."},
      {"fam_alcohol_percent_condition", "FAM-PERCENT", "", HookStatus::RemovedProven,
       "Removed: U02 recovered at native Fam-skill gate 0x144dcda50 (pct<=0 passes, max<=0 "
       "fails, else signed 64-bit cur*100 >= pct*max) and EventScript condition 0x144d91310. "
       "Free function fam_skill_percent_condition() is called directly by fam_rule_eligible()."},
      {"resolve_base_abv", "BARTENDER-ABV", "", HookStatus::RemovedProven,
       "Removed: U10 recovered at consumer 0x144deb320 and Halve activate 0x144dd2790: base = "
       "valid ability snapshot else live Fam current; alcohol = clamp[-99,99]((1 << "
       "clamp(AppliedBlessingCount,0,16)) * base). Free function base_abv_reference() is "
       "called directly by resolve_glass_intoxication() and glass options."},
  };
  return table;
}

const HookBinding* find_hook_binding(std::string_view hook) {
  for (const HookBinding& binding : hook_registry()) {
    if (binding.hook == hook) {
      return &binding;
    }
  }
  return nullptr;
}

// ---------------------------------------------------------------------------
// Events
// ---------------------------------------------------------------------------

BarEvent make_event(EventType type, std::string_view rule_id, int a, int b, int c,
                    Confidence confidence) {
  BarEvent event;
  event.type = type;
  event.rule_id = rule_id;
  event.confidence = confidence;
  event.a = a;
  event.b = b;
  event.c = c;
  return event;
}

std::string describe_event(const BarEvent& event) {
  std::string out = event_type_name(event.type);
  out += " rule=";
  out.append(event.rule_id.data(), event.rule_id.size());
  out += " conf=";
  out += confidence_name(event.confidence);
  out += " a=";
  out += std::to_string(event.a);
  out += " b=";
  out += std::to_string(event.b);
  out += " c=";
  out += std::to_string(event.c);
  return out;
}

std::string describe_events(const std::vector<BarEvent>& events) {
  std::string out;
  for (std::size_t i = 0; i < events.size(); ++i) {
    if (i != 0) {
      out += '\n';
    }
    out += describe_event(events[i]);
  }
  return out;
}

std::uint64_t hash_event_log(const std::vector<BarEvent>& events) {
  std::uint64_t hash = 14695981039346656037ULL;
  for (const BarEvent& event : events) {
    const std::uint16_t type = static_cast<std::uint16_t>(event.type);
    hash = fnv1a_feed(hash, static_cast<std::uint8_t>(type & 0xffu));
    hash = fnv1a_feed(hash, static_cast<std::uint8_t>((type >> 8) & 0xffu));
    for (char ch : event.rule_id) {
      hash = fnv1a_feed(hash, static_cast<std::uint8_t>(ch));
    }
    hash = fnv1a_feed(hash, 0);
    fnv1a_feed_u32(hash, static_cast<std::uint32_t>(event.a));
    fnv1a_feed_u32(hash, static_cast<std::uint32_t>(event.b));
    fnv1a_feed_u32(hash, static_cast<std::uint32_t>(event.c));
  }
  return hash;
}

// ---------------------------------------------------------------------------
// Fam rules
// ---------------------------------------------------------------------------

FamRuleBehavior describe_fam_rule(const RulesCatalog& catalog, int rule_id) {
  FamRuleBehavior out;
  const FamRuleDef* def = catalog.find_fam_rule(rule_id);
  if (def == nullptr) {
    return out;
  }
  out.valid = true;
  out.rule_id = rule_id;

  for (const FamAbilityRef& ability : def->abilities) {
    if (!ability.has_magnitude) {
      continue;
    }
    const int magnitude = static_cast<int>(std::llround(ability.magnitude));
    if (ability.class_name == "BCS_FamSkillAbility_MultiplyGlassAlcohol" && magnitude > 0) {
      out.abv_multiplier = magnitude;
    } else if (ability.class_name == "BCS_FamSkillAbility_MultiplyCostCoin" && magnitude > 0) {
      out.coin_multiplier = magnitude;
    }
  }

  // Rule 0010 is typed disabled, has no abilities, and its localization keys
  // SYS_01RUL_10_00/01 are absent from DA_LocalizeTextData_FamRule.
  if (!def->enabled && def->localization_missing && def->abilities.empty()) {
    out.blocked = true;
  }

  switch (rule_id) {
    case 1:
      out.doubles_gauge_progress = true;
      break;
    case 2:
      out.triggers_next_turn = true;
      break;
    case 3:
      out.add_bottle_drinks = {30};
      break;
    case 4:
      out.add_bottle_drinks = {40};
      break;
    case 5:
      out.special_weight_doubled = true;
      break;
    case 6:
      out.add_bottle_drinks = {120};
      out.halve_fam_intoxication = true;
      break;
    case 7:
      out.chaos_trick = true;
      break;
    case 8:
      out.bottle_abv_min_5 = true;
      break;
    case 9:
      out.card_requirement_bonus = 20;
      break;
    case 11:
      out.restrict_bottles_to = {30, 40};
      break;
    case 12:
      out.limit_trick_type = true;
      break;
    case 13:
      out.fam_drink_reduces_alcohol = true;
      break;
    case 14:
      out.last_call = true;
      break;
    case 15:
      out.hangover = true;
      break;
    case 16:
      out.blind_shuffle = true;
      break;
    case 17:
      out.femme_blessing = true;
      break;
    case 18:
      out.prohibition = true;
      break;
    case 19:
      out.trick_tax = true;
      break;
    default:
      break;
  }
  return out;
}

bool fam_skill_percent_condition(int current, int maximum, int required_percent) {
  // 0x144dcda50: pct <= 0 -> true; max <= 0 -> false; else signed 64-bit
  // cross-multiply (int64)cur * 100 >= (int64)pct * (int64)max.
  if (required_percent <= 0) {
    return true;
  }
  if (maximum <= 0) {
    return false;
  }
  return static_cast<std::int64_t>(current) * 100 >=
         static_cast<std::int64_t>(required_percent) * static_cast<std::int64_t>(maximum);
}

bool fam_rule_eligible(const RulesCatalog& catalog, const FamRuleDef& rule,
                       const RuleContext& ctx, const RuleHooks& hooks, std::string* reason) {
  (void)hooks;  // U02 recovered: fam_skill_percent_condition() is used directly.
  auto fail = [&](const std::string& why) {
    if (reason != nullptr) {
      *reason = why;
    }
    return false;
  };
  if (catalog.find_fam_rule(rule.rule_id) == nullptr) {
    return fail("rule not in catalog");
  }
  if (!rule.enabled) {
    return fail("disabled");
  }
  if (rule.required_unlocked_special_drink_count > 0) {
    int special_count = 0;
    for (int drink_id : unique_sorted_ids(ctx.unlocked_drinks)) {
      const DrinkDef* drink = catalog.find_drink(drink_id);
      if (drink != nullptr && drink->is_special) {
        ++special_count;
      }
    }
    if (special_count < rule.required_unlocked_special_drink_count) {
      return fail("requires " + std::to_string(rule.required_unlocked_special_drink_count) +
                  " unlocked special drink(s), have " + std::to_string(special_count));
    }
  }
  for (int drink_id : rule.required_unlocked_drinks) {
    if (!contains_id(ctx.unlocked_drinks, drink_id)) {
      return fail("requires unlocked drink " + std::to_string(drink_id));
    }
  }
  if (rule.has_required_fam_alcohol_percent) {
    bool ignored_by_hard_mode = false;
    if (ctx.hard_mode) {
      ignored_by_hard_mode = contains_id(
          catalog.main_rule.hard_modifiers.fam_skills_ignoring_fam_alcohol_condition,
          rule.rule_id);
    }
    if (!ignored_by_hard_mode) {
      const bool satisfied = fam_skill_percent_condition(
          ctx.fam_intoxication, ctx.fam_alcohol_max, rule.required_fam_alcohol_percent);
      if (!satisfied) {
        return fail("fam alcohol percent condition not met");
      }
    }
  }
  if (reason != nullptr) {
    *reason = "eligible";
  }
  return true;
}

std::vector<int> eligible_fam_rules(const RulesCatalog& catalog, const RuleContext& ctx,
                                    const RuleHooks& hooks) {
  std::vector<int> out;
  for (const FamRuleDef& rule : catalog.fam_rules) {
    if (fam_rule_eligible(catalog, rule, ctx, hooks, nullptr)) {
      out.push_back(rule.rule_id);
    }
  }
  return out;
}

FamRuleSelection select_fam_rule(const RulesCatalog& catalog, const RuleContext& ctx,
                                 RandomSource& rng, const RuleHooks& hooks) {
  FamRuleSelection result;
  std::vector<int> ids;
  std::vector<double> weights;

  for (const FamRuleDef& rule : catalog.fam_rules) {
    if (!fam_rule_eligible(catalog, rule, ctx, hooks, nullptr)) {
      continue;
    }
    double reference = 1.0;
    if (ctx.hard_mode && ctx.combo_pick) {
      for (const FamComboWeightDef& combo :
           catalog.main_rule.hard_modifiers.fam_skill_combo_weight_multipliers) {
        if (combo.rule_id == rule.rule_id) {
          reference = combo.multiplier;
          break;
        }
      }
    }
    const double weight =
        hooks.fam_rule_weight ? hooks.fam_rule_weight(rule, ctx, reference) : reference;
    result.weights.emplace_back(rule.rule_id, weight);
    ids.push_back(rule.rule_id);
    weights.push_back(weight);
  }

  if (ids.empty()) {
    result.error = "no eligible Fam rules";
    return result;
  }
  const std::size_t index = weighted_pick(weights, rng);
  if (index >= ids.size()) {
    result.error = "no eligible Fam rule with positive weight";
    return result;
  }
  result.ok = true;
  result.rule_id = ids[index];
  result.events.push_back(event_for(EventType::FamRuleSelected, "FAM-SELECT", result.rule_id));
  return result;
}

FamGaugeResult advance_fam_rule_gauge(const RulesCatalog& catalog, int progress_before,
                                      int glasses_drunk_by_fam, int active_fam_rule_id,
                                      const RuleHooks& hooks) {
  // Proven default gauge max when no Fam rule item override is present
  // (GetFamRuleGaugeMax 0x144df1660 -> 3). Per-glass cadence and turn-level
  // remainder carry remain caller policy (U12), isolated by
  // RuleHooks::fam_rule_trigger; the native clamped gauge/carry math is the
  // recovered AddFamRuleGauge 0x144deb110 via fam_gauge_add().
  const int kFamGaugeThreshold = fam_gauge_max(false, 0);
  FamGaugeResult result;
  const int clamped_before = std::max(0, progress_before);
  const int glasses = std::max(0, glasses_drunk_by_fam);
  const FamRuleBehavior behavior = describe_fam_rule(catalog, active_fam_rule_id);
  // 0x144dd4630 MultiplyGlassAlcohol handler installs the gauge multiplier
  // (+0x638) from the shipped EventMagnitude (0001 -> 2, 0002 -> 3); the
  // drink-gauge handler 0x144df2fa0 scales the non-null drinks count by it.
  const int step_multiplier =
      behavior.valid && behavior.abv_multiplier > 0 ? behavior.abv_multiplier : 1;
  const FamGaugeAddResult added =
      fam_gauge_add(clamped_before, 0, glasses * step_multiplier, kFamGaugeThreshold);
  FamGaugeOutput reference;
  reference.trigger_due =
      added.gauge >= kFamGaugeThreshold || added.overflow > 0;
  reference.progress_after = reference.trigger_due ? added.overflow : added.gauge;

  FamGaugeOutput applied = reference;
  if (hooks.fam_rule_trigger) {
    applied = hooks.fam_rule_trigger(clamped_before, glasses, active_fam_rule_id, reference);
  }
  result.progress_after = applied.progress_after;
  result.trigger_due = applied.trigger_due;
  result.forced_next_turn = behavior.valid && behavior.triggers_next_turn;

  if (glasses > 0 || applied.trigger_due) {
    result.events.push_back(event_for(EventType::FamGaugeProgressed, "FAM-GAUGE",
                                      applied.progress_after, glasses,
                                      applied.trigger_due ? 1 : 0));
    if (applied.trigger_due) {
      result.events.push_back(event_for(EventType::FamRuleTriggered, "FAM-GAUGE",
                                        applied.progress_after, kFamGaugeThreshold, 0));
    }
  }
  return result;
}

int adjust_coin_amount(const RulesCatalog& catalog, int base_amount, int active_fam_rule_id) {
  const FamRuleBehavior behavior = describe_fam_rule(catalog, active_fam_rule_id);
  if (!behavior.valid || behavior.blocked) {
    return base_amount;
  }
  return base_amount * behavior.coin_multiplier;
}

FamActivationResult apply_fam_rule_activation(const RulesCatalog& catalog, int rule_id,
                                              int fam_intoxication, const RuleHooks& hooks) {
  FamActivationResult result;
  result.fam_intoxication_after = fam_intoxication;
  const FamRuleBehavior behavior = describe_fam_rule(catalog, rule_id);
  if (!behavior.valid || behavior.blocked) {
    return result;
  }
  result.events.push_back(event_for(EventType::FamRuleActivated, "FAM-ACTIVATE", rule_id,
                                    behavior.coin_multiplier, behavior.abv_multiplier));
  if (behavior.halve_fam_intoxication) {
    const int before = fam_intoxication;
    // U04: Halve activate 0x144dd2790 computes trunc_i32(fam[+0x124] / 2)
    // (cdq/sub/sar, toward zero) -> C++ signed / 2 matches; caller/order
    // interaction remains isolated by RuleHooks::fam_activation_halve.
    const int after =
        hooks.fam_activation_halve ? hooks.fam_activation_halve(before) : before / 2;
    result.fam_intoxication_after = after;
    result.events.push_back(
        event_for(EventType::FamIntoxicationHalved, "FAM-ACTIVATE", rule_id, before, after));
  }
  return result;
}

// ---------------------------------------------------------------------------
// Bottle options, deck building and drink transforms
// ---------------------------------------------------------------------------

BottleOptionsResult build_bottle_options(const RulesCatalog& catalog, const RuleContext& ctx,
                                         int active_fam_rule_id) {
  BottleOptionsResult result;
  std::vector<BottleOption> options;
  std::vector<BarEvent> changes;

  auto has_option = [](const std::vector<BottleOption>& list, int drink_id) {
    for (const BottleOption& option : list) {
      if (option.drink_id == drink_id) {
        return true;
      }
    }
    return false;
  };

  for (int drink_id : unique_sorted_ids(ctx.unlocked_drinks)) {
    const DrinkDef* drink = catalog.find_drink(drink_id);
    if (drink == nullptr || drink->draw_only_by_transform) {
      continue;
    }
    options.push_back(BottleOption{drink_id, 1});
  }

  const FamRuleBehavior behavior = describe_fam_rule(catalog, active_fam_rule_id);
  if (behavior.valid && !behavior.blocked) {
    if (!behavior.restrict_bottles_to.empty()) {
      std::vector<BottleOption> kept;
      for (const BottleOption& option : options) {
        if (contains_id(behavior.restrict_bottles_to, option.drink_id)) {
          kept.push_back(option);
        } else {
          changes.push_back(event_for(EventType::BottleExcludedByRule, "BOTTLE-OPTIONS",
                                      option.drink_id, active_fam_rule_id));
        }
      }
      for (int drink_id : behavior.restrict_bottles_to) {
        if (catalog.find_drink(drink_id) == nullptr) {
          continue;
        }
        if (!has_option(kept, drink_id)) {
          kept.push_back(BottleOption{drink_id, 1});
          changes.push_back(event_for(EventType::BottleAddedByRule, "BOTTLE-OPTIONS", drink_id,
                                      active_fam_rule_id));
        }
      }
      options = kept;
    } else {
      for (int drink_id : behavior.add_bottle_drinks) {
        if (catalog.find_drink(drink_id) == nullptr || has_option(options, drink_id)) {
          continue;
        }
        options.push_back(BottleOption{drink_id, 1});
        changes.push_back(event_for(EventType::BottleAddedByRule, "BOTTLE-OPTIONS", drink_id,
                                    active_fam_rule_id));
      }
      if (behavior.special_weight_doubled) {
        for (BottleOption& option : options) {
          const DrinkDef* drink = catalog.find_drink(option.drink_id);
          if (drink != nullptr && drink->is_special) {
            option.weight *= 2;
            changes.push_back(event_for(EventType::BottleWeightModified, "BOTTLE-OPTIONS",
                                        option.drink_id, option.weight));
          }
        }
      }
      if (behavior.bottle_abv_min_5) {
        std::vector<BottleOption> kept;
        for (const BottleOption& option : options) {
          const DrinkDef* drink = catalog.find_drink(option.drink_id);
          const int abv = drink != nullptr ? base_abv_reference(*drink, ctx) : 0;
          if (drink != nullptr && abv >= 5) {
            kept.push_back(option);
          } else {
            changes.push_back(event_for(EventType::BottleExcludedByRule, "BOTTLE-OPTIONS",
                                        option.drink_id, active_fam_rule_id));
          }
        }
        options = kept;
      }
    }
  }

  std::sort(options.begin(), options.end(), [](const BottleOption& lhs, const BottleOption& rhs) {
    return lhs.drink_id < rhs.drink_id;
  });
  result.options = options;
  result.events.push_back(
      event_for(EventType::BottleOptionsBuilt, "BOTTLE-OPTIONS",
                static_cast<int>(options.size()), active_fam_rule_id, 0));
  result.events.insert(result.events.end(), changes.begin(), changes.end());
  return result;
}

int reference_resolve_transform(const RulesCatalog& catalog, int drink_id,
                                const std::vector<int>& unlocked_drinks,
                                const RuleHooks& hooks, RandomSource& rng) {
  (void)hooks;  // U01 classification recovered; signature kept for U03 hook API.
  if (catalog.find_drink(drink_id) == nullptr) {
    return drink_id;
  }
  for (const TransformRuleDef& rule : catalog.main_rule.drink_transform_rules) {
    bool matches = false;
    if (rule.source_type == TransformSource::SpecificDrink) {
      matches = rule.source_drink_id == drink_id;
    } else if (rule.source_alcohol_type != AlcoholType::Unknown) {
      // U01 resolved: strong iff BCS_DrinkDataAsset::Alcohol >= 4 (0x144df2217).
      const DrinkDef* source = catalog.find_drink(drink_id);
      if (source != nullptr) {
        const DrinkStrength strength = drink_strength(source->alcohol);
        matches = (strength == DrinkStrength::Weak &&
                   rule.source_alcohol_type == AlcoholType::Weak) ||
                  (strength == DrinkStrength::Strong &&
                   rule.source_alcohol_type == AlcoholType::Strong);
      }
    }
    if (!matches) {
      continue;
    }
    if (rule.require_target_unlocked && !contains_id(unlocked_drinks, rule.target_drink_id)) {
      continue;
    }
    if (rule.rate <= 0 || catalog.find_drink(rule.target_drink_id) == nullptr) {
      continue;
    }
    const int roll = static_cast<int>(rng.uniform(100));
    if (roll < rule.rate) {
      return rule.target_drink_id;
    }
  }
  return drink_id;
}

DeckBuildResult build_turn_glasses(const RulesCatalog& catalog, const RuleContext& ctx,
                                   int active_fam_rule_id, RandomSource& rng,
                                   const RuleHooks& hooks) {
  DeckBuildResult result;
  const BottleOptionsResult bottles = build_bottle_options(catalog, ctx, active_fam_rule_id);
  result.events = bottles.events;
  if (bottles.options.empty()) {
    result.error = "no bottle options available";
    return result;
  }

  const std::vector<DeckPatternDef>& patterns = catalog.main_rule.drink_deck_patterns;
  if (patterns.empty()) {
    result.error = "no drink deck patterns in catalog";
    return result;
  }
  std::vector<double> pattern_weights;
  double total_weight = 0.0;
  for (const DeckPatternDef& pattern : patterns) {
    const double weight = pattern.weight > 0 ? static_cast<double>(pattern.weight) : 0.0;
    pattern_weights.push_back(weight);
    total_weight += weight;
  }
  const std::size_t pattern_index = weighted_pick(pattern_weights, rng);
  if (pattern_index >= patterns.size()) {
    result.error = "no drink deck pattern with positive weight";
    return result;
  }
  const DeckPatternDef& pattern = patterns[pattern_index];
  result.pattern_index = static_cast<int>(pattern_index);
  result.events.push_back(event_for(EventType::DeckPatternSelected, "DECK-PATTERN",
                                    static_cast<int>(pattern_index), pattern.weight,
                                    static_cast<int>(total_weight)));

  std::vector<BottleOption> strong_pool;
  std::vector<BottleOption> weak_pool;
  for (const BottleOption& option : bottles.options) {
    const DrinkDef* drink = catalog.find_drink(option.drink_id);
    if (drink == nullptr) {
      result.error = "drink " + std::to_string(option.drink_id) + " missing from catalog";
      return result;
    }
    // U01 resolved: InitDrinkDeckOption splits on Alcohol >= 4 (0x144df2217).
    const DrinkStrength strength = drink_strength(drink->alcohol);
    if (strength == DrinkStrength::Strong) {
      strong_pool.push_back(option);
    } else {
      weak_pool.push_back(option);
    }
  }
  if (pattern.strong_count > 0 && strong_pool.empty()) {
    result.error = "deck pattern requires strong drinks but the option pool has none";
    return result;
  }
  if (pattern.weak_count > 0 && weak_pool.empty()) {
    result.error = "deck pattern requires weak drinks but the option pool has none";
    return result;
  }

  auto append_samples = [&](const std::vector<BottleOption>& pool, int count, DrinkStrength strength,
                            bool& ok) -> bool {
    ok = true;
    if (count <= 0) {
      return true;
    }
    const int strength_code = static_cast<int>(strength);
    std::vector<int> reference = reference_sample(pool, count, rng);
    std::vector<int> picks = reference;
    if (hooks.sample_drinks) {
      picks = hooks.sample_drinks(pool, count, strength_code, rng, reference);
    }
    if (static_cast<int>(picks.size()) != count) {
      result.error = "RuleHooks::sample_drinks returned wrong count (U14)";
      ok = false;
      return false;
    }
    for (int drink_id : picks) {
      bool in_pool = false;
      for (const BottleOption& option : pool) {
        if (option.drink_id == drink_id) {
          in_pool = true;
          break;
        }
      }
      if (!in_pool || catalog.find_drink(drink_id) == nullptr) {
        result.error = "RuleHooks::sample_drinks returned drink outside the filtered pool (U14)";
        ok = false;
        return false;
      }
      BuiltGlass glass;
      glass.slot = static_cast<int>(result.glasses.size());
      glass.base_drink_id = drink_id;
      glass.final_drink_id = drink_id;
      glass.transformed = false;
      glass.strength = strength;
      result.glasses.push_back(glass);
    }
    return true;
  };

  bool ok = true;
  if (!append_samples(strong_pool, pattern.strong_count, DrinkStrength::Strong, ok) || !ok) {
    return result;
  }
  if (!append_samples(weak_pool, pattern.weak_count, DrinkStrength::Weak, ok) || !ok) {
    return result;
  }

  for (const BuiltGlass& glass : result.glasses) {
    result.events.push_back(event_for(EventType::GlassDraw, "DECK-DRAW", glass.slot,
                                      glass.base_drink_id, static_cast<int>(glass.strength)));
  }

  for (BuiltGlass& glass : result.glasses) {
    const int final_drink =
        hooks.resolve_transform
            ? hooks.resolve_transform(glass.base_drink_id, ctx.unlocked_drinks, catalog, hooks, rng)
            : reference_resolve_transform(catalog, glass.base_drink_id, ctx.unlocked_drinks, hooks,
                                          rng);
    if (final_drink == glass.base_drink_id) {
      continue;
    }
    if (final_drink <= 0 || catalog.find_drink(final_drink) == nullptr) {
      result.ok = false;
      result.error = "transform resolver returned unknown drink id " +
                     std::to_string(final_drink) + " (U03)";
      return result;
    }
    glass.final_drink_id = final_drink;
    glass.transformed = true;
    result.events.push_back(event_for(EventType::DrinkTransformed, "TRANSFORM", glass.slot,
                                      glass.base_drink_id, final_drink));
  }
  result.ok = true;
  return result;
}

// ---------------------------------------------------------------------------
// Glass intake / intoxication / bust evaluation
// ---------------------------------------------------------------------------

GlassResolution resolve_glass_intoxication(const RulesCatalog& catalog,
                                           const GlassResolutionInput& input,
                                           const RuleContext& ctx, const RuleHooks& hooks) {
  GlassResolution out;
  const DrinkDef* drink = catalog.find_drink(input.drink_id);
  if (drink == nullptr) {
    return out;
  }
  const FamRuleBehavior behavior = describe_fam_rule(catalog, input.active_fam_rule_id);
  const bool behavior_active = behavior.valid && !behavior.blocked;

  const int base = base_abv_reference(*drink, ctx);
  out.base_abv = base;

  const int glass_multiplier = std::max(1, input.glass_multiplier);
  const int fam_multiplier = behavior_active ? behavior.abv_multiplier : 1;
  // Proven per-drink step (DRINKER-DRINK-CORE / pre_drink_delta at 0x144da9b50 /
  // 0x144daa870): trunc(float32(alcohol) * float(multiplier)), clamped [-99,99].
  // Applying the Fam ABV multiplier afterwards is reference ordering (U05).
  const int scaled_by_glass =
      pre_drink_delta(base, std::optional<float>(static_cast<float>(glass_multiplier)));
  const int multiplied = scaled_by_glass * fam_multiplier;
  out.abv_after_multipliers = multiplied;

  int signed_abv = multiplied;
  if (input.actor == Actor::Fam && behavior_active && behavior.fam_drink_reduces_alcohol) {
    signed_abv = -signed_abv;
    out.fam_decree_reversed = true;
  }

  int buff_offset = 0;
  if (drink->ignore_per_glass_alcohol_effects) {
    out.buffs_ignored = true;
  } else if (input.actor == Actor::Player) {
    for (int buff_card_id : input.buff_card_ids) {
      buff_offset += buff_alcohol_offset(catalog, buff_card_id);
    }
  }
  out.buff_offset = buff_offset;

  const int final_abv = signed_abv + buff_offset;
  out.events.push_back(event_for(EventType::GlassAbvComputed, "GLASS-ABV", input.drink_id,
                                 final_abv, base));
  if (out.buffs_ignored) {
    out.events.push_back(event_for(EventType::BuffsIgnored, "GLASS-ABV", input.drink_id));
  }
  if (out.fam_decree_reversed) {
    out.events.push_back(
        event_for(EventType::FamDecreeReversed, "GLASS-ABV", input.drink_id, signed_abv));
  }

  int reference_delta = final_abv;
  if (input.halve_result) {
    // Proven Double-Fist effect (MULTIPLY-ALCO-EFFECT): MultiplyAlco with
    // Multiplier=0.5 truncates positive alcohol and leaves <= 0 unchanged.
    // Pipeline position/ordering against other effect objects remains U05.
    reference_delta = multiply_alco_apply(reference_delta, 0.5);
  }

  GlassDeltaInput delta_input;
  delta_input.drink = drink;
  delta_input.actor = input.actor;
  delta_input.base_abv = base;
  delta_input.abv_after_multipliers = out.abv_after_multipliers;
  delta_input.glass_multiplier = glass_multiplier;
  delta_input.active_fam_rule_id = input.active_fam_rule_id;
  delta_input.fam_intoxication = ctx.fam_intoxication;
  delta_input.buff_card_ids = input.buff_card_ids;
  delta_input.halve_result = input.halve_result;

  int delta = reference_delta;
  if (hooks.resolve_alcohol_delta) {
    delta = hooks.resolve_alcohol_delta(delta_input, reference_delta);
    out.delta_overridden = delta != reference_delta;
  }
  out.delta = delta;
  out.events.push_back(event_for(EventType::IntoxicationDeltaComputed, "GLASS-DELTA",
                                 static_cast<int>(input.actor), delta, final_abv));
  return out;
}

DrinkApplication apply_intoxication_delta(const RulesCatalog& catalog,
                                          const IntoxicationState& state, Actor actor, int delta,
                                          int active_fam_rule_id, const RuleHooks& hooks) {
  DrinkApplication app;
  app.state = state;
  const int current =
      actor == Actor::Player ? state.player_intoxication : state.fam_intoxication;
  const int alcohol_max =
      actor == Actor::Player ? state.player_alcohol_max : state.fam_alcohol_max;
  const int raw_new = current + delta;
  // Proven floor clamp (DRINKER-SET-CURRENT: 0x144dab010 and 0x144da9910): max(0, raw).
  const int clamped = clamp_intoxication(raw_new);
  app.new_intoxication = clamped;
  app.events.push_back(event_for(EventType::IntoxicationChanged, "BUST",
                                 static_cast<int>(actor), delta, clamped));

  const bool is_fam = actor == Actor::Fam;
  const FamRuleBehavior behavior = describe_fam_rule(catalog, active_fam_rule_id);
  const bool last_call = behavior.valid && !behavior.blocked && behavior.last_call && is_fam;

  BustPolicyResult reference;
  reference.outcome = BustOutcome::Safe;
  reference.adjusted_intoxication = clamped;
  // Proven bust threshold (DRINKER-BUST-FLAG / DRINKER-WOULD-BUST):
  // clamped(current + delta) >= alcohol_max. The Last Call reset and Overkill
  // boundary below are reference policy isolated in U06/U21.
  const bool bust_threshold = would_bust_on_drink(current, delta, alcohol_max);
  if (bust_threshold) {
    if (last_call) {
      // Last Call: only an Overkill finishes Fam (IsFamOverkill 0x144df26b0:
      // overflow >= 10 with no rule-item override), otherwise reset to Max - 6
      // (clamped at 0). Boundary policy U06/U21.
      if (is_fam_overkill(clamped - alcohol_max, true, true, true, false, false, 0)) {
        reference.outcome = BustOutcome::OverkillBusted;
        reference.adjusted_intoxication = clamped;
      } else {
        const int reset = alcohol_max - 6;
        reference.outcome = BustOutcome::LastCallReset;
        reference.adjusted_intoxication = reset < 0 ? 0 : reset;
      }
    } else {
      reference.outcome = BustOutcome::Busted;
      reference.adjusted_intoxication = clamped;
    }
  }

  BustPolicyResult applied = reference;
  // U06/U21 hook only covers the unproven Last Call / Overkill policy; it is
  // never consulted for the proven Safe (below-threshold) outcome.
  if (bust_threshold && hooks.evaluate_bust) {
    applied = hooks.evaluate_bust(clamped, alcohol_max, is_fam, active_fam_rule_id, reference);
  }
  app.outcome = applied.outcome;
  app.adjusted_intoxication = applied.adjusted_intoxication;
  if (actor == Actor::Player) {
    app.state.player_intoxication = applied.adjusted_intoxication;
  } else {
    app.state.fam_intoxication = applied.adjusted_intoxication;
  }
  app.events.push_back(event_for(EventType::BustEvaluated, "BUST", static_cast<int>(actor),
                                 static_cast<int>(applied.outcome),
                                 applied.adjusted_intoxication));
  return app;
}

FemmeBlessingResult evaluate_femme_blessing(const RulesCatalog& catalog, int active_fam_rule_id,
                                            int player_glass_abv, int fam_glass_abv,
                                            int player_alcohol_max, const RuleHooks& hooks) {
  FemmeBlessingResult result;
  result.player_alcohol_max_after = player_alcohol_max;
  const FamRuleBehavior behavior = describe_fam_rule(catalog, active_fam_rule_id);
  if (!behavior.valid || behavior.blocked || !behavior.femme_blessing) {
    return result;
  }
  (void)hooks;
  // "Unless you drink alcohol stronger than Femme's, your Max Intoxication
  // decreases by 10": proven comparator 0x144dd55f0 (playerAcc <= famAcc,
  // tie/zero inclusive) and max-down 0x144deb260 (amount 10 from rule text;
  // base-max source and restore remain U20).
  const bool triggered = femme_trigger(player_glass_abv, fam_glass_abv);
  result.triggered = triggered;
  if (!triggered) {
    return result;
  }
  const int new_max = femme_max_down(player_alcohol_max, 0, 10);
  result.player_alcohol_max_after = new_max;
  result.events.push_back(event_for(EventType::FemmeBlessingApplied, "FEMME-BLESSING", 1,
                                    new_max, player_alcohol_max));
  return result;
}

// ---------------------------------------------------------------------------
// Skill items: rank/requirement, rank parameters, use resolution, buffs, draw
// ---------------------------------------------------------------------------

CardRequirement evaluate_card_requirement(const RulesCatalog& catalog, int skill_id,
                                          int intoxication, int alcohol_max,
                                          int active_fam_rule_id, const RuleHooks& hooks) {
  CardRequirement req;
  req.skill_id = skill_id;
  const SkillItemDef* skill = catalog.find_skill(skill_id);
  if (skill == nullptr) {
    req.valid = false;
    req.block_reason = CardBlockReason::UnknownSkill;
    return req;
  }
  req.valid = true;

  std::vector<int> thresholds;
  const int rank_count = static_cast<int>(skill->ranks.size());
  // Proven FillRankRequiredAlcohol semantics (0x144dcfc10; SKILL-RANK-MATH).
  // bRequiredAlcoholIsPercentage is absent in the extracted skill assets
  // (p39 U07 data facts), so its default false is used here.
  const std::optional<int> required_alcohol =
      skill->has_required_alcohol ? std::optional<int>(skill->required_alcohol) : std::nullopt;
  const std::array<int, 4> filled = fill_rank_required_alcohol(
      skill->rank_required_alcohol, skill->rank_mode, required_alcohol,
      /*required_is_percentage=*/false, alcohol_max);
  const int threshold_count = std::max(0, std::min(rank_count, 4));
  thresholds.assign(filled.begin(), filled.begin() + threshold_count);

  const FamRuleBehavior behavior = describe_fam_rule(catalog, active_fam_rule_id);
  if (behavior.valid && !behavior.blocked && behavior.card_requirement_bonus != 0 &&
      skill->kind == SkillKind::Active) {
    for (int& threshold : thresholds) {
      threshold += behavior.card_requirement_bonus;
    }
  }
  if (hooks.effective_rank_thresholds) {
    thresholds = hooks.effective_rank_thresholds(*skill, alcohol_max, active_fam_rule_id,
                                                 thresholds);
  }

  req.thresholds = thresholds;
  req.required_alcohol = thresholds.empty() ? 0 : thresholds.front();
  int active_rank = -1;
  for (int rank = 0; rank < rank_count && rank < static_cast<int>(thresholds.size()); ++rank) {
    if (thresholds[static_cast<std::size_t>(rank)] <= intoxication) {
      active_rank = rank;
    }
  }
  req.active_rank = active_rank;

  if (!skill->enabled || !skill->can_select) {
    req.can_use = false;
    req.block_reason = CardBlockReason::NotSelectable;
  } else if (active_rank < 0) {
    req.can_use = false;
    req.block_reason = CardBlockReason::IntoxicationTooLow;
  } else {
    req.can_use = true;
    req.block_reason = CardBlockReason::None;
  }
  return req;
}

void apply_hand_blockers(CardRequirement& requirement, const HandBlockState& blockers) {
  if (!requirement.valid || !requirement.can_use) {
    return;
  }
  if (blockers.sealed_by_prohibition) {
    requirement.can_use = false;
    requirement.block_reason = CardBlockReason::SealedByProhibition;
    return;
  }
  if (blockers.excluded_by_limit_rule) {
    requirement.can_use = false;
    requirement.block_reason = CardBlockReason::LockedByLimitRule;
    return;
  }
  if (blockers.trick_tax_requires_coin && !blockers.has_enough_coins) {
    requirement.can_use = false;
    requirement.block_reason = CardBlockReason::NeedsCoinsTrickTax;
  }
}

SkillRankParameters rank_parameters(const RulesCatalog& catalog, int skill_id, int rank) {
  SkillRankParameters params;
  params.skill_id = skill_id;
  params.rank = rank;
  const SkillItemDef* skill = catalog.find_skill(skill_id);
  if (skill == nullptr || rank < 0 || rank >= static_cast<int>(skill->ranks.size())) {
    return params;
  }
  const SkillRankDef& rank_def = skill->ranks[static_cast<std::size_t>(rank)];
  params.effects = rank_def.effects;

  switch (skill_id) {
    case 1: {
      if (const SkillEffectRef* effect = find_effect(rank_def, EffectClass::CheckGlassAlcohol)) {
        params.extra_check_chance = effect->param;
      }
      break;
    }
    case 2: {
      if (const SkillEffectRef* effect =
              find_effect(rank_def, EffectClass::ReduceAlcoholResultRandom)) {
        params.halve_gain_chance = effect->param;
      }
      break;
    }
    case 3: {
      if (const SkillEffectRef* effect = find_effect(rank_def, EffectClass::AddAlcoholToPlayer)) {
        params.intoxication_delta = effect->param;
      }
      if (const SkillEffectRef* effect = find_effect(rank_def, EffectClass::AddAlcoholMax)) {
        params.alcohol_max_delta = effect->param;
      }
      break;
    }
    case 4: {
      int param = 0;
      if (const SkillEffectRef* effect = find_effect(rank_def, EffectClass::MultiplyAlcohol)) {
        param = effect->param;
      }
      // U22 resolved: rank0 omits the override and inherits BP CDO Multiply=2;
      // ranks 1..3 carry explicit 3/4/5.
      params.glass_abv_multiplier =
          param <= 0 ? multiply_alcohol_rank_multiplier(rank) : param;
      break;
    }
    case 5: {
      params.fam_drinks_glasses = 2;
      if (const SkillEffectRef* effect =
              find_effect(rank_def, EffectClass::SelectGlassTwiceFam)) {
        params.success_chance = effect->param;
      }
      params.fail_chance = 100 - params.success_chance;
      break;
    }
    case 6: {
      params.smashes_glass = has_effect(rank_def, EffectClass::RemoveGlass);
      if (const SkillEffectRef* effect = find_effect(rank_def, EffectClass::AddDrawCard)) {
        params.draw_check_chance = effect->param;
        params.draw_check_count = effect->param2;
      }
      break;
    }
    case 7: {
      if (find_effect(rank_def, EffectClass::AddDrawCardByAlcohol) != nullptr) {
        // U08 recovered payload: rank r draws DA_SkillItemV2_0101+r.
        params.liver_card_id = doping_liver_item_id(rank);
        params.liver_tier = params.liver_card_id - 100;
      }
      break;
    }
    case 8: {
      int param = 0;
      if (const SkillEffectRef* effect = find_effect(rank_def, EffectClass::ChangeDrinkCoinFlip)) {
        param = effect->param;
      }
      // U22 resolved: rank0 omits the override and inherits CDO RotateSpeedPercent=100.
      params.coin_spin_speed_percent =
          param <= 0 ? coinflip_rotate_speed_percent(rank) : param;
      params.coin_spin_animation_enum =
          coinflip_animation_enum(params.coin_spin_speed_percent);
      break;
    }
    case 9: {
      params.shifts_gain_to_fam = has_effect(rank_def, EffectClass::GiveDeltaAlcohol);
      // U15 resolved: rank 0..3 queues 0/1/2/3 Check (DA_SkillItemV2_0001)
      // replacements on the next draw via QueueReplaceHandOnNextDraw.
      params.forced_check_cards = clear_cards_replacement_count(rank);
      break;
    }
    case 10: {
      params.rerolls_hand_cards = has_effect(rank_def, EffectClass::ChangeOtherCardRandom);
      if (const SkillEffectRef* effect = find_effect(rank_def, EffectClass::AddDrawCard)) {
        params.bonus_check_chance = effect->param;
      }
      break;
    }
    default:
      break;
  }
  return params;
}

SkillUseOutcome resolve_skill_use(const RulesCatalog& catalog, int skill_id,
                                  const SkillUseContext& ctx, RandomSource& rng,
                                  const RuleHooks& hooks) {
  (void)hooks; // reserved for future hookable per-skill use policies
  SkillUseOutcome out;
  out.skill_id = skill_id;
  out.rank = ctx.rank;
  const SkillItemDef* skill = catalog.find_skill(skill_id);
  if (skill == nullptr) {
    out.error = SkillUseError::UnknownSkill;
    return out;
  }
  if (skill->kind != SkillKind::Active) {
    out.error = SkillUseError::UnsupportedSkillKind;
    return out;
  }
  if (ctx.rank < 0 || ctx.rank >= static_cast<int>(skill->ranks.size())) {
    out.error = SkillUseError::InvalidRank;
    return out;
  }
  if (skill->requires_unopened_glass && !ctx.glass_is_unopened) {
    out.error = SkillUseError::TargetMustBeUnopenedGlass;
    return out;
  }

  const SkillRankParameters params = rank_parameters(catalog, skill_id, ctx.rank);
  out.ok = true;
  out.error = SkillUseError::None;
  out.proceeds_to_glass_selection = skill->force_move_to_select_glass;
  out.events.push_back(event_for(EventType::CardUsed, "SKILL-USE", skill_id, ctx.rank, 0));

  auto roll_percent = [&](int chance, bool always_roll) -> bool {
    if (!always_roll && chance <= 0) {
      return false;
    }
    const int roll = static_cast<int>(rng.uniform(100));
    const bool success = roll < chance;
    out.events.push_back(event_for(EventType::SkillEffectRolled, "SKILL-USE", skill_id, roll,
                                   success ? 1 : 0));
    return success;
  };

  switch (skill_id) {
    case 1:
      out.checks_selected_glass = true;
      out.extra_glass_check_chance = params.extra_check_chance;
      out.extra_glass_check_proc = roll_percent(params.extra_check_chance, false);
      break;
    case 2:
      out.glasses_to_drink = 2;
      out.halve_gain_chance = params.halve_gain_chance;
      // Proven Double-Fist protocol (MULTIPLY-ALCO-EFFECT): effect is absent at
      // rank 0 (no roll); otherwise roll = RandomIntegerInRange(1,100) and the
      // MultiplyAlco effect activates when RandomPercent >= roll.
      if (params.halve_gain_chance > 0) {
        int roll = 0;
        out.halve_gain_proc =
            random_percent_succeeds(params.halve_gain_chance, rng, &roll);
        out.events.push_back(event_for(EventType::SkillEffectRolled, "SKILL-USE",
                                       skill_id, roll, out.halve_gain_proc ? 1 : 0));
      } else {
        out.halve_gain_proc = false;
      }
      break;
    case 3:
      out.intoxication_delta = params.intoxication_delta;
      out.alcohol_max_delta = params.alcohol_max_delta;
      break;
    case 4:
      out.glass_abv_multiplier = params.glass_abv_multiplier;
      break;
    case 5:
      out.fam_glasses_to_drink = params.fam_drinks_glasses;
      out.fam_confusion_success_chance = params.success_chance;
      out.fam_confusion_proc = roll_percent(params.success_chance, true);
      break;
    case 6:
      out.smashes_glass = params.smashes_glass;
      out.draw_check_chance = params.draw_check_chance;
      out.draw_check_count = params.draw_check_count;
      out.draw_check_proc = roll_percent(params.draw_check_chance, false);
      break;
    case 7: {
      const int draw_count = doping_draw_count(ctx.glasses_drunk);
      if (draw_count > 0 && params.liver_card_id != 0) {
        const BuffCardState state = make_buff_card(catalog, params.liver_card_id);
        for (int i = 0; i < draw_count; ++i) {
          out.buff_cards_to_add.push_back(params.liver_card_id);
          out.events.push_back(event_for(EventType::BuffCardAdded, "BUFF-CARDS",
                                         params.liver_card_id, state.remaining_turns, 0));
        }
      }
      break;
    }
    case 8:
      out.coin_flip_transform = true;
      out.coin_spin_speed_percent = params.coin_spin_speed_percent;
      out.coin_spin_animation_enum = params.coin_spin_animation_enum;
      break;
    case 9:
      out.shifts_gain_to_fam = params.shifts_gain_to_fam;
      out.forced_check_cards_after_next_draw = params.forced_check_cards;
      break;
    case 10:
      out.rerolls_hand_cards = params.rerolls_hand_cards;
      out.bonus_check_chance = params.bonus_check_chance;
      out.bonus_check_proc = roll_percent(params.bonus_check_chance, false);
      break;
    default:
      break;
  }
  return out;
}

double skill_draw_weight(const RulesCatalog& catalog, int skill_id, int copies_in_hand,
                         int hand_size, const RuleHooks& hooks) {
  const SkillItemDef* skill = catalog.find_skill(skill_id);
  if (skill == nullptr || skill->kind != SkillKind::Active || !skill->enabled ||
      !skill->can_select) {
    return 0.0;
  }
  const int copies = std::max(0, copies_in_hand);
  double reference = static_cast<double>(skill->random_draw_rate);
  if (skill->has_hand_count_decay && skill->hand_count_decay > 0.0) {
    reference *= std::pow(skill->hand_count_decay, static_cast<double>(copies));
  }
  double weight =
      hooks.draw_weight ? hooks.draw_weight(*skill, copies, hand_size, reference) : reference;
  if (!(weight > 0.0)) {
    return 0.0;
  }
  return weight;
}

std::optional<int> draw_random_skill(const RulesCatalog& catalog, const std::vector<int>& hand,
                                     RandomSource& rng, const RuleHooks& hooks) {
  std::vector<int> ids;
  std::vector<double> weights;
  for (const SkillItemDef& skill : catalog.skill_items) {
    if (skill.kind != SkillKind::Active) {
      continue;
    }
    const int copies =
        static_cast<int>(std::count(hand.begin(), hand.end(), skill.skill_id));
    const double weight = skill_draw_weight(catalog, skill.skill_id, copies,
                                            static_cast<int>(hand.size()), hooks);
    if (weight > 0.0) {
      ids.push_back(skill.skill_id);
      weights.push_back(weight);
    }
  }
  if (ids.empty()) {
    return std::nullopt;
  }
  const std::size_t index = weighted_pick(weights, rng);
  if (index >= ids.size()) {
    return std::nullopt;
  }
  return ids[index];
}

int buff_alcohol_offset(const RulesCatalog& catalog, int skill_id) {
  const SkillItemDef* skill = catalog.find_skill(skill_id);
  if (skill == nullptr || skill->kind != SkillKind::BuffDebuff || skill->ranks.empty()) {
    return 0;
  }
  if (const SkillEffectRef* effect =
          find_effect(skill->ranks.front(), EffectClass::OffsetAlcoholResult)) {
    return effect->param;
  }
  return 0;
}

bool is_buff_card(const RulesCatalog& catalog, int skill_id) {
  const SkillItemDef* skill = catalog.find_skill(skill_id);
  return skill != nullptr && skill->kind == SkillKind::BuffDebuff;
}

BuffCardState make_buff_card(const RulesCatalog& catalog, int skill_id) {
  BuffCardState state;
  state.skill_id = skill_id;
  state.remaining_turns = 0;
  const SkillItemDef* skill = catalog.find_skill(skill_id);
  if (skill != nullptr && skill->kind == SkillKind::BuffDebuff &&
      skill->auto_remove_remain_turn > 0) {
    state.remaining_turns = skill->auto_remove_remain_turn;
  }
  return state;
}

BuffTickResult tick_buff_cards(const RulesCatalog& catalog,
                               const std::vector<BuffCardState>& cards) {
  (void)catalog;
  BuffTickResult result;
  for (const BuffCardState& card : cards) {
    const int next = card.remaining_turns > 0 ? card.remaining_turns - 1 : 0;
    result.events.push_back(
        event_for(EventType::BuffCardTicked, "BUFF-CARDS", card.skill_id, next, 0));
    if (next <= 0) {
      result.events.push_back(
          event_for(EventType::BuffCardExpired, "BUFF-CARDS", card.skill_id, 0, 0));
    } else {
      result.cards.push_back(BuffCardState{card.skill_id, next});
    }
  }
  return result;
}

// ---------------------------------------------------------------------------
// Progression, key items and b05 main-game loop mapping
// ---------------------------------------------------------------------------

const LevelRowDef* level_for_xp(const RulesCatalog& catalog, int total_xp, bool hard_mode) {
  return catalog.find_level_for_xp(total_xp, hard_mode);
}

const KeyItemDef* key_item_for_fam_defeat_skill(const RulesCatalog& catalog,
                                                int defeating_skill_id) {
  if (defeating_skill_id == 0) {
    return nullptr;
  }
  for (const KeyItemDef& item : catalog.key_items) {
    if (item.granted_on_fam_defeated_by_skill == defeating_skill_id) {
      return &item;
    }
  }
  return nullptr;
}

KeyGrantResult grant_key_item(const RulesCatalog& catalog, std::string_view key_item_id,
                              bool first_grant, std::vector<int> unlocked_drinks) {
  KeyGrantResult result;
  result.unlocked_drinks = std::move(unlocked_drinks);
  int index = -1;
  const KeyItemDef* item = nullptr;
  for (std::size_t i = 0; i < catalog.key_items.size(); ++i) {
    if (catalog.key_items[i].key_item_id == key_item_id) {
      index = static_cast<int>(i);
      item = &catalog.key_items[i];
      break;
    }
  }
  if (item == nullptr) {
    return result;
  }
  result.granted = true;
  result.events.push_back(
      event_for(EventType::KeyItemGranted, "KEY-ITEM", index, first_grant ? 1 : 0, 0));
  if (first_grant) {
    for (int drink_id : item->unlock_drinks_on_first_grant) {
      if (contains_id(result.unlocked_drinks, drink_id)) {
        continue;
      }
      result.unlocked_drinks.push_back(drink_id);
      result.events.push_back(
          event_for(EventType::DrinkUnlocked, "KEY-ITEM", drink_id, index, 0));
    }
  }
  return result;
}

const std::vector<LoopTransitionRef>& bar_loop_transitions() {
  static const std::vector<LoopTransitionRef> table = {
      {"T01", "Start", "PlayDrinkToBoard", Confidence::Confirmed, "confirmed",
       "Start ability init/run completes (CS_Battle_Start run)",
       "initial state: DATA-MAIN InitialAlcoholMax/InitialUnlockedDrinks; build_turn_glasses()"},
      {"T02", "PlayDrinkToBoard", "ShuffleDrinksOnBoard", Confidence::Confirmed, "confirmed",
       "Drink placement/selection accepted",
       "build_bottle_options() (BOTTLE-OPTIONS); DECK-PATTERN (U01/U14)"},
      {"T03", "ShuffleDrinksOnBoard", "SelectTrickCard", Confidence::Confirmed, "confirmed",
       "Board shuffle animation/events finish",
       "build_turn_glasses() GlassDraw events (DECK-DRAW); U01 classification, U14 sampling"},
      {"T04", "SelectTrickCard", "SelectGlassPlayer", Confidence::Confirmed, "confirmed",
       "Trick card selection phase ends",
       "skill_draw_weight() / draw_random_skill() (SKILL-DRAW); U08"},
      {"T05", "SelectGlassPlayer", "SelectGlassBartender", Confidence::Confirmed, "confirmed",
       "Player glass selection resolved",
       "evaluate_card_requirement() (SKILL-REQUIREMENT) + resolve_skill_use() (SKILL-USE); U07"},
      {"T06", "SelectGlassPlayer", "SelectGlassPlayer", Confidence::Low, "hypothesized",
       "Repeated/alternate player glass selection",
       "resolve_skill_use() 0001 Check / 0002 Double-Fist extra selection (SKILL-USE)"},
      {"T07", "SelectGlassBartender", "SelectedGlassBoth", Confidence::Confirmed, "confirmed",
       "Both player and bartender have selected",
       "resolve_skill_use() 0005 Bell of Confusion / 0001 Check outcomes (SKILL-USE)"},
      {"T08", "SelectGlassBartender", "SelectGlassPlayer", Confidence::Low, "hypothesized",
       "Only one side selected / re-open player selection",
       "resolve_skill_use() forced glass selection (SKILL-USE); U12/U14"},
      {"T09", "SelectedGlassBoth", "DrawCard", Confidence::Confirmed, "confirmed",
       "Bacchus.Event.Turn.End handled after post-selection choreography",
       "resolve_glass_intoxication() + apply_intoxication_delta() (GLASS-ABV, GLASS-DELTA, BUST)"},
      {"T10", "SelectedGlassBoth", "Cheer", Confidence::Medium,
       "confirmed (call) / hypothesized (condition)",
       "Glass return/cheer choreography point (After Cheer / Start Return Glass to Center / "
       "timeline callbacks)",
       "apply_intoxication_delta() BustEvaluated (BUST); evaluate_femme_blessing() "
       "(FEMME-TRIGGER); U06/U20"},
      {"T11", "DrawCard", "SuggestChangeRules", Confidence::Confirmed, "confirmed",
       "Card draw/discard finished and skill-item loop drained",
       "advance_fam_rule_gauge() (FAM-GAUGE); tick_buff_cards() (BUFF-CARDS); U12/U17"},
      {"T12", "SuggestChangeRules", "PlayDrinkToBoard", Confidence::Confirmed, "confirmed",
       "Fast path: no rule suggestion needed / gauge reset path",
       "gauge not due -> skip select_fam_rule() (FAM-GAUGE)"},
      {"T13", "SuggestChangeRules", "PlayDrinkToBoard", Confidence::Confirmed, "confirmed",
       "Fam rule proposal flow completes (cut-in / suggest / idle animation)",
       "select_fam_rule() + apply_fam_rule_activation() (FAM-SELECT, FAM-ACTIVATE); U09"},
      {"T14", "ChoiseSkillItem", "SuggestChangeRules", Confidence::Confirmed, "confirmed",
       "Reward/skill item selection finished (or wait-delay/loop exit)",
       "key_item_for_fam_defeat_skill() / grant_key_item() (KEY-ITEM); U16 rewards"},
      {"T15", "ReduceAlcohol", "PlayDrinkToBoard", Confidence::Confirmed, "confirmed",
       "State entry",
       "apply_intoxication_delta() floor clamp (BUST); DRINKER-SET-CURRENT resolved"},
      {"T16", "CustomDeck", "1stCheers", Confidence::Confirmed, "confirmed",
       "State entry / deck setup",
       "build_turn_glasses() / catalog.deck_templates lookup (DECK-TEMPLATE, DECK-PATTERN); U18"},
      {"T17", "1stCheers", "SelectGlassBartender", Confidence::Confirmed, "confirmed",
       "First-cheers glass selection made",
       "resolve_glass_intoxication() first-cheers drink (GLASS-ABV, GLASS-DELTA, BARTENDER-ABV); U05"},
      {"T18", "CoinFlip", "SelectGlassPlayer", Confidence::Confirmed, "confirmed",
       "Coin flip finished (Bacchus.Event.CoinFlip.Finish sent)",
       "resolve_skill_use() 0008 coin_flip_transform (SKILL-USE); resolve_glass_intoxication()"},
      {"T19", "CoinFlip", "SelectGlassBartender", Confidence::Low, "hypothesized",
       "Dynamic coin-result branch at state start / result",
       "0008 Heaven or Hell Water/Hellspirytus outcome + reference_resolve_transform() (TRANSFORM); "
       "U03"},
      {"T20", "Cheer", "BustPlayer", Confidence::Confirmed, "confirmed",
       "Judge result: only player busted (IsBustedPlayer true, IsBustedBartender false)",
       "apply_intoxication_delta() BustOutcome::Busted for Player (BUST); U06"},
      {"T21", "Cheer", "BustBartender", Confidence::Confirmed, "confirmed",
       "Judge result: only bartender busted (IsBustedBartender true, IsBustedPlayer false)",
       "apply_intoxication_delta() BustOutcome::Busted/OverkillBusted for Fam (BUST); U21 Last Call"},
      {"T22", "Cheer", "BustBoth", Confidence::Confirmed, "confirmed",
       "Judge result: both player and bartender busted",
       "apply_intoxication_delta() on both actors (BUST)"},
      {"T23", "BustPlayer", "GameOver", Confidence::Medium,
       "confirmed (activation) / hypothesized (LP==0 predicate)",
       "Player has no remaining LP on bust",
       "BustOutcome + caller LP predicate (BUST); U06"},
      {"T24", "BustPlayer", "SearchMode (subsystem sub-loop)", Confidence::Medium,
       "confirmed (call) / hypothesized (condition)", "Player bust with LP remaining / search-mode branch",
       "search mode 4/5 / SelfDestruct 3x3 are typed but not modeled (U16)"},
      {"T25", "BustPlayer", "ChoiseSkillItem", Confidence::Medium,
       "confirmed (activation) / hypothesized (entry condition and ordering)",
       "Player bust result flow reaches reward selection (after Turn.End)",
       "key_item_for_fam_defeat_skill() / grant_key_item() (KEY-ITEM); U16 rewards"},
      {"T26", "BustBartender", "ChoiseSkillItem", Confidence::Confirmed, "confirmed",
       "Bartender-bust (win) result flow",
       "OverkillBusted / LastCallReset (BUST); key_item_for_fam_defeat_skill(9) -> "
       "KEY_GODDESS_FRAGMENT (KEY-ITEM)"},
      {"T27", "BustBoth", "Terminal (CS_Battle_Draw)", Confidence::Medium,
       "confirmed (observed terminal behavior) / hypothesized (resume mechanism after draw)",
       "Double bust result",
       "BustOutcome for both actors; draw terminal handling outside g01 (BUST); U06"},
  };
  return table;
}

}  // namespace dg::gameplay::bar

