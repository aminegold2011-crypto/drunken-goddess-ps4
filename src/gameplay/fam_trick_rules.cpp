#include "gameplay/fam_trick_rules.h"

#include <algorithm>
#include <array>

namespace dg::gameplay::fam {
namespace {

constexpr std::array<const char*, 4> kCategoryNames = {"None", "Bottle", "Rule",
                                                        "Card"};
constexpr std::array<const char*, 10> kCutInNames = {
    "None",   "Bottle",       "Rule",       "Card",       "BottleBottle",
    "BottleRule", "BottleCard", "RuleRule", "RuleCard",   "CardCard"};
constexpr std::array<const char*, 6> kOpNames = {
    "Equal", "NotEqual", "Less", "LessOrEqual", "Greater", "GreaterOrEqual"};

}  // namespace

const char* fam_trick_category_name(FamTrickCategory category) {
  const auto index = static_cast<std::size_t>(category);
  return index < kCategoryNames.size() ? kCategoryNames[index] : "Unknown";
}

std::optional<FamTrickCategory> parse_fam_trick_category(std::string_view name) {
  for (std::size_t i = 0; i < kCategoryNames.size(); ++i) {
    if (name == kCategoryNames[i]) {
      return static_cast<FamTrickCategory>(i);
    }
  }
  return std::nullopt;
}

const char* fam_trick_cutin_name(FamTrickCutIn cutin) {
  const auto index = static_cast<std::size_t>(cutin);
  return index < kCutInNames.size() ? kCutInNames[index] : "Unknown";
}

std::optional<FamTrickCutIn> parse_fam_trick_cutin(std::string_view name) {
  for (std::size_t i = 0; i < kCutInNames.size(); ++i) {
    if (name == kCutInNames[i]) {
      return static_cast<FamTrickCutIn>(i);
    }
  }
  return std::nullopt;
}

const char* compare_op_name(CompareOp op) {
  const auto index = static_cast<std::size_t>(op);
  return index < kOpNames.size() ? kOpNames[index] : "Unknown";
}

std::optional<CompareOp> parse_compare_op(std::string_view name) {
  for (std::size_t i = 0; i < kOpNames.size(); ++i) {
    if (name == kOpNames[i]) {
      return static_cast<CompareOp>(i);
    }
  }
  return std::nullopt;
}

FamTrickCutIn combine_fam_trick_cutin_categories(
    const std::vector<std::optional<FamTrickCategory>>& items) {
  std::uint8_t c0 = 0;
  std::uint8_t c1 = 0;
  int stored = 0;
  for (const auto& item : items) {
    if (!item.has_value()) {
      continue;  // null item pointer skipped by 0x144DCE340
    }
    if (stored >= 2) {
      continue;  // only the first two non-null items are stored
    }
    const auto category = static_cast<std::uint8_t>(*item);
    if (stored == 0) {
      c0 = category;
    } else {
      c1 = category;
    }
    ++stored;
  }

  // Exact special case at 0x144DCE3A4..0x144DCE3BA: two stored items with
  // exactly one None collapse to None before the generic pairing table.
  if (stored == 2 && ((c0 == 0) != (c1 == 0))) {
    return FamTrickCutIn::None;
  }

  const std::uint8_t lo = std::min(c0, c1);
  const std::uint8_t hi = std::max(c0, c1);
  if (lo == 0) {
    if (hi == 1) return FamTrickCutIn::Bottle;
    if (hi == 2) return FamTrickCutIn::Rule;
    if (hi == 3) return FamTrickCutIn::Card;
    return FamTrickCutIn::None;
  }
  if (lo == 1) {
    if (hi == 1) return FamTrickCutIn::BottleBottle;
    if (hi == 2) return FamTrickCutIn::BottleRule;
    return FamTrickCutIn::BottleCard;
  }
  if (lo == 2) {
    return hi == 2 ? FamTrickCutIn::RuleRule : FamTrickCutIn::RuleCard;
  }
  return FamTrickCutIn::CardCard;
}

FamTrickCutIn combine_fam_trick_cutin_categories(
    std::initializer_list<FamTrickCategory> items) {
  std::vector<std::optional<FamTrickCategory>> slots;
  slots.reserve(items.size());
  for (FamTrickCategory category : items) {
    slots.emplace_back(category);
  }
  return combine_fam_trick_cutin_categories(slots);
}

FamTrickCutIn combine_fam_trick_cutin_categories(
    const std::vector<FamTrickCategory>& items) {
  std::vector<std::optional<FamTrickCategory>> slots;
  slots.reserve(items.size());
  for (FamTrickCategory category : items) {
    slots.emplace_back(category);
  }
  return combine_fam_trick_cutin_categories(slots);
}

bool fam_compare_int64(std::int64_t lhs, CompareOp op, std::int64_t rhs) {
  switch (static_cast<std::uint8_t>(op)) {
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

bool fam_compare_int32(std::int32_t lhs, CompareOp op, std::int32_t rhs) {
  switch (static_cast<std::uint8_t>(op)) {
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

bool eval_fam_trick_cutin_condition(FamTrickCutIn computed, CompareOp op,
                                    FamTrickCutIn value) {
  return fam_compare_int64(static_cast<std::uint8_t>(computed), op,
                           static_cast<std::uint8_t>(value));
}

bool eval_fam_table_level_condition(int table_level, CompareOp op, int value) {
  return fam_compare_int32(static_cast<std::int32_t>(table_level), op,
                           static_cast<std::int32_t>(value));
}

bool eval_fam_trick_cutin_condition(FamTrickCutIn computed,
                                    const FamTrickCutInCondition& condition) {
  return eval_fam_trick_cutin_condition(computed, condition.op,
                                        condition.value);
}

bool eval_fam_table_level_condition(int table_level,
                                    const FamTableLevelCondition& condition) {
  return eval_fam_table_level_condition(table_level, condition.op,
                                        condition.value);
}

std::string_view select_fam_trick_cutin_sound(
    FamTrickCutIn computed, int table_level, std::string_view bottle_sound,
    std::string_view rule_sound, std::string_view card_sound,
    std::string_view combo2_sound, std::string_view combo1_sound,
    int combo_threshold) {
  switch (computed) {
    case FamTrickCutIn::Bottle:
      return bottle_sound;
    case FamTrickCutIn::Rule:
      return rule_sound;
    case FamTrickCutIn::Card:
      return card_sound;
    default:
      break;
  }
  return eval_fam_table_level_condition(table_level, CompareOp::GreaterOrEqual,
                                        combo_threshold)
             ? combo2_sound
             : combo1_sound;
}

}  // namespace dg::gameplay::fam
