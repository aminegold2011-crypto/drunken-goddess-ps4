// Pure, dependency-free Fam trick cut-in rules recovered from the shipping exe.
//
// Evidence (original exe
// PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, SHA-256
// 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082):
//
//   * 0x144DCE340 pair combiner: iterates an array of item pointers, skips
//     null items and keeps the first two non-null CutInCategory bytes at
//     item+0x154 (c0, c1). If exactly two items were stored and exactly one
//     of them is 0 (None), returns 0 (None). Otherwise lo=min(c0,c1),
//     hi=max(c0,c1) (unsigned bytes) and:
//       lo == 0 : hi 1->1, 2->2, 3->3, else 0
//       lo == 1 : hi 1->4, 2->5, else 6
//       lo == 2 : hi 2->7, else 8
//       else    : 9
//     Missing second slot is 0, so a single Bottle/Rule/Card maps to 1/2/3.
//   * 0x144D91840 BCS_ChobiCondition_FamTrickCutIn::Evaluate: computes the
//     combiner value and compares it against serialized Value (+0x39) using
//     Op (+0x38) through comparator 0x144D61630 (signed 64-bit op dispatch:
//     0 Equal, 1 NotEqual, 2 Less, 3 LessOrEqual, 4 Greater, 5
//     GreaterOrEqual; out-of-range ops return false). Constructor 0x144D91800
//     defaults Op=Equal(0), Value=None(0); the cooked entry If serializes no
//     properties, so its predicate is computed == None.
//   * 0x144D91720 BCS_ChobiCondition_FamTableLevel::Evaluate: compares the
//     current table level (32-bit signed) against Value (+0x3c) using the
//     same Op enum through comparator 0x14448D300. The trailing root If
//     serializes Value=4 without Op, so its predicate is table_level == 4;
//     the default switch case combo If serializes Op=GreaterOrEqual,
//     Value=4 (table_level >= 4).
#pragma once

#include <cstdint>
#include <initializer_list>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace dg::gameplay::fam {

// EBCS_FamTrickCategory stored in skill item byte +0x154.
enum class FamTrickCategory : std::uint8_t {
  None = 0,
  Bottle = 1,
  Rule = 2,
  Card = 3,
};

// EBCS_FamTrickCutIn (manifest trick.cutins enum_key).
enum class FamTrickCutIn : std::uint8_t {
  None = 0,
  Bottle = 1,
  Rule = 2,
  Card = 3,
  BottleBottle = 4,
  BottleRule = 5,
  BottleCard = 6,
  RuleRule = 7,
  RuleCard = 8,
  CardCard = 9,
};

// ECBS_CompareOp values 0..5.
enum class CompareOp : std::uint8_t {
  Equal = 0,
  NotEqual = 1,
  Less = 2,
  LessOrEqual = 3,
  Greater = 4,
  GreaterOrEqual = 5,
};

const char* fam_trick_category_name(FamTrickCategory category);
std::optional<FamTrickCategory> parse_fam_trick_category(std::string_view name);
const char* fam_trick_cutin_name(FamTrickCutIn cutin);
std::optional<FamTrickCutIn> parse_fam_trick_cutin(std::string_view name);
const char* compare_op_name(CompareOp op);
std::optional<CompareOp> parse_compare_op(std::string_view name);

// Exact native pair combiner 0x144DCE340. std::nullopt represents a null item
// pointer slot (skipped); an engaged value is the item's cut-in category byte.
FamTrickCutIn combine_fam_trick_cutin_categories(
    const std::vector<std::optional<FamTrickCategory>>& items);

// Convenience overload for callers that only have present categories.
FamTrickCutIn combine_fam_trick_cutin_categories(
    std::initializer_list<FamTrickCategory> items);
FamTrickCutIn combine_fam_trick_cutin_categories(
    const std::vector<FamTrickCategory>& items);

// ECBS_CompareOp dispatch used by the two native comparators.
bool fam_compare_int64(std::int64_t lhs, CompareOp op, std::int64_t rhs);
bool fam_compare_int32(std::int32_t lhs, CompareOp op, std::int32_t rhs);

bool eval_fam_trick_cutin_condition(FamTrickCutIn computed, CompareOp op,
                                    FamTrickCutIn value);
bool eval_fam_table_level_condition(int table_level, CompareOp op, int value);

// Serialized/default condition records for the cooked CS_Battle_FamRule_CutIn
// flow. Kept explicit so callers do not re-invent the defaults.
struct FamTrickCutInCondition {
  CompareOp op = CompareOp::Equal;            // ctor +0x38 default 0
  FamTrickCutIn value = FamTrickCutIn::None;  // ctor +0x39 default 0
};
bool eval_fam_trick_cutin_condition(FamTrickCutIn computed,
                                    const FamTrickCutInCondition& condition);

struct FamTableLevelCondition {
  CompareOp op = CompareOp::Equal;  // ctor +0x38 default 0
  int value = 4;                   // trailing If serializes Value=4
  bool value_serialized = true;
};
bool eval_fam_table_level_condition(int table_level,
                                    const FamTableLevelCondition& condition);

// Native CS_Battle_FamRule_CutIn switch + default-case combo If:
//   computed Bottle/Rule/Card -> matching single sound;
//   otherwise table_level >= combo_threshold ? combo2_sound : combo1_sound.
std::string_view select_fam_trick_cutin_sound(
    FamTrickCutIn computed, int table_level, std::string_view bottle_sound,
    std::string_view rule_sound, std::string_view card_sound,
    std::string_view combo2_sound, std::string_view combo1_sound,
    int combo_threshold = 4);

}  // namespace dg::gameplay::fam
