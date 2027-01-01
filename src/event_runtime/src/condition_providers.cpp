// EventScript runtime condition providers (task r14, clean-room).
//
// Implements all 38 decoded BCS_ChobiCondition_* predicates on top of the
// completed g01/g02/g03/g04/r03/r28 modules and bridges them into the r02
// ScriptVm ConditionContext::evaluator hook. The VM applies the common
// bNegate flag after this evaluator returns; providers must never apply it.
#include "dg/event_runtime/condition_providers.hpp"

#include <algorithm>
#include <cctype>
#include <cstdint>
#include <string>
#include <string_view>
#include <utility>

#include "gameplay/data/loader.h"
#include "gameplay/data/model.h"
#include "gameplay/rules/rules.h"
#ifdef DG_EVENT_RUNTIME_HAVE_BAR_RULES
#include "gameplay/bar_rules.h"
#endif
#ifdef DG_EVENT_RUNTIME_HAVE_FAM_RUNTIME
#include "gameplay/fam_runtime.h"
#endif

namespace dg::event_runtime {
namespace {

enum class CompareOp {
  Equal,
  NotEqual,
  Less,
  LessOrEqual,
  Greater,
  GreaterOrEqual,
};

std::string_view after_colon(std::string_view value) {
  const std::size_t colon = value.rfind(':');
  if (colon == std::string_view::npos) {
    return value;
  }
  return value.substr(colon + 1);
}

std::string_view trim_view(std::string_view value) {
  std::size_t begin = 0;
  while (begin < value.size() &&
         std::isspace(static_cast<unsigned char>(value[begin])) != 0) {
    ++begin;
  }
  std::size_t end = value.size();
  while (end > begin &&
         std::isspace(static_cast<unsigned char>(value[end - 1])) != 0) {
    --end;
  }
  return value.substr(begin, end - begin);
}

std::string lowercase(std::string_view value) {
  std::string out;
  out.reserve(value.size());
  for (char c : value) {
    out.push_back(static_cast<char>(
        std::tolower(static_cast<unsigned char>(c))));
  }
  return out;
}

bool equals_ignore_case(std::string_view lhs, std::string_view rhs) {
  if (lhs.size() != rhs.size()) {
    return false;
  }
  for (std::size_t i = 0; i < lhs.size(); ++i) {
    if (std::tolower(static_cast<unsigned char>(lhs[i])) !=
        std::tolower(static_cast<unsigned char>(rhs[i]))) {
      return false;
    }
  }
  return true;
}

// Asset-path / enum / numeric identifier matching used by key item, tip and
// ending predicates.
//   "KEY_SILVER"           matches "KEY_SILVER", "DA_KeyItem_Silver",
//                          "/Game/.../DA_KeyItem_Silver.DA_KeyItem_Silver"
//   "Bottle"               matches "EBCS_FamTrickCutIn::Bottle"
//   "3"                    matches "3", "ENDING_03"
bool parse_int_token(std::string_view text, int64_t& value) {
  text = trim_view(text);
  if (text.empty()) {
    return false;
  }
  std::size_t index = 0;
  bool negative = false;
  if (text[0] == '-' || text[0] == '+') {
    negative = text[0] == '-';
    index = 1;
    if (index >= text.size()) {
      return false;
    }
  }
  int64_t result = 0;
  for (; index < text.size(); ++index) {
    const unsigned char c = static_cast<unsigned char>(text[index]);
    if (!std::isdigit(c)) {
      return false;
    }
    if (result > (INT64_MAX - 9) / 10) {
      return false;
    }
    result = result * 10 + static_cast<int64_t>(c - '0');
  }
  value = negative ? -result : result;
  return true;
}

bool trailing_digits(std::string_view text, int64_t& value) {
  std::size_t end = text.size();
  std::size_t begin = end;
  while (begin > 0 &&
         std::isdigit(static_cast<unsigned char>(text[begin - 1])) != 0) {
    --begin;
  }
  if (begin == end) {
    return false;
  }
  return parse_int_token(text.substr(begin, end - begin), value);
}

std::string asset_basename(std::string_view value) {
  const std::size_t slash = value.rfind('/');
  if (slash != std::string_view::npos) {
    value = value.substr(slash + 1);
  }
  const std::size_t dot = value.find('.');
  if (dot != std::string_view::npos) {
    value = value.substr(0, dot);
  }
  return std::string(value);
}

// Canonical alphanumeric token used only for key-item style identifiers so
// "KEY_SILVER" and "DA_KeyItem_Silver" collapse to "silver".
std::string canonical_key_token(std::string_view value) {
  const std::string lower = lowercase(after_colon(value));
  std::string alnum;
  alnum.reserve(lower.size());
  for (char c : lower) {
    const unsigned char u = static_cast<unsigned char>(c);
    if (std::isalnum(u) != 0) {
      alnum.push_back(static_cast<char>(u));
    }
  }
  const bool looks_key = alnum.rfind("keyitem", 0) == 0 ||
                         alnum.rfind("key", 0) == 0 ||
                         alnum.find("keyitem") != std::string::npos;
  if (!looks_key) {
    return alnum;
  }
  auto strip_prefix = [](std::string& text, std::string_view prefix) {
    if (text.size() > prefix.size() &&
        text.compare(0, prefix.size(), prefix) == 0) {
      text.erase(0, prefix.size());
      return true;
    }
    return false;
  };
  bool changed = true;
  while (changed) {
    changed = false;
    changed = strip_prefix(alnum, "da") || changed;
    changed = strip_prefix(alnum, "keyitem") || changed;
    changed = strip_prefix(alnum, "key") || changed;
  }
  return alnum;
}

const Json* property_of(const Json& properties, std::string_view key) {
  if (!properties.is_object()) {
    return nullptr;
  }
  return properties.find(key);
}

int64_t property_int(const Json& properties, std::string_view key,
                     int64_t fallback = 0) {
  const Json* value = property_of(properties, key);
  if (value == nullptr) {
    return fallback;
  }
  if (value->is_integer()) {
    return value->as_int();
  }
  if (value->is_real()) {
    return static_cast<int64_t>(value->as_double());
  }
  if (value->is_string()) {
    int64_t parsed = 0;
    if (parse_int_token(value->as_string(), parsed)) {
      return parsed;
    }
  }
  return fallback;
}

std::string property_string(const Json& properties, std::string_view key) {
  const Json* value = property_of(properties, key);
  if (value != nullptr && value->is_string()) {
    return value->as_string();
  }
  return std::string();
}

bool parse_compare_op(const Json* value, CompareOp& op) {
  if (value == nullptr || value->is_null()) {
    op = CompareOp::Equal;
    return true;
  }
  if (value->is_integer()) {
    switch (value->as_int()) {
      case 0: op = CompareOp::Equal; return true;
      case 1: op = CompareOp::NotEqual; return true;
      case 2: op = CompareOp::Less; return true;
      case 3: op = CompareOp::LessOrEqual; return true;
      case 4: op = CompareOp::Greater; return true;
      case 5: op = CompareOp::GreaterOrEqual; return true;
      default: return false;
    }
  }
  if (!value->is_string()) {
    return false;
  }
  const std::string_view name = after_colon(value->as_string());
  if (name == "Equal") {
    op = CompareOp::Equal;
  } else if (name == "NotEqual") {
    op = CompareOp::NotEqual;
  } else if (name == "Less") {
    op = CompareOp::Less;
  } else if (name == "LessOrEqual") {
    op = CompareOp::LessOrEqual;
  } else if (name == "Greater") {
    op = CompareOp::Greater;
  } else if (name == "GreaterOrEqual") {
    op = CompareOp::GreaterOrEqual;
  } else {
    return false;
  }
  return true;
}

bool compare_int(int64_t actual, CompareOp op, int64_t expected) {
  switch (op) {
    case CompareOp::Equal: return actual == expected;
    case CompareOp::NotEqual: return actual != expected;
    case CompareOp::Less: return actual < expected;
    case CompareOp::LessOrEqual: return actual <= expected;
    case CompareOp::Greater: return actual > expected;
    case CompareOp::GreaterOrEqual: return actual >= expected;
  }
  return false;
}

// Compares `actual` against the decoded Value property using the decoded Op
// property. Absent Op => Equal (0) and absent Value => 1: the original exe
// constructors of the Op/Value condition classes write byte[obj+0x38]=0 and
// dword[obj+0x3c]=1 (RemainLife 0x144d92740, GameLevel 0x144d91930,
// ChallengeBGMLevel 0x144d90a20, CurrentPhase 0x144d90c90, FamTableLevel
// 0x144d916e0; docs/gameplay/search_rules_recovered.md U17). A propertyless
// export therefore tests `actual == 1`, not `actual == 0`.
bool compare_property(const Json& properties, int64_t actual) {
  CompareOp op = CompareOp::Equal;
  if (!parse_compare_op(property_of(properties, "Op"), op)) {
    return false;
  }
  const int64_t expected = property_int(properties, "Value", 1);
  return compare_int(actual, op, expected);
}

bool list_contains_int(const std::vector<int>& values, int expected) {
  return std::find(values.begin(), values.end(), expected) != values.end();
}

}  // namespace

bool identifier_matches(std::string_view candidate, std::string_view expected) {
  candidate = trim_view(candidate);
  expected = trim_view(expected);
  if (candidate.empty() || expected.empty()) {
    return false;
  }
  if (candidate == expected) {
    return true;
  }
  const std::string_view candidate_enum = after_colon(candidate);
  const std::string_view expected_enum = after_colon(expected);
  if (candidate_enum == expected || candidate_enum == expected_enum) {
    return true;
  }
  if (expected_enum == candidate) {
    return true;
  }
  if (asset_basename(candidate) == asset_basename(expected)) {
    return true;
  }
  if (equals_ignore_case(candidate_enum, expected) ||
      equals_ignore_case(candidate_enum, expected_enum)) {
    return true;
  }
  if (equals_ignore_case(asset_basename(candidate), expected) ||
      equals_ignore_case(asset_basename(candidate),
                         asset_basename(expected))) {
    return true;
  }
  // Numeric identifiers (ending ids stored as "3", "ENDING_03", etc.).
  int64_t expected_number = 0;
  if (parse_int_token(expected, expected_number)) {
    int64_t candidate_number = 0;
    if (parse_int_token(candidate, candidate_number) &&
        candidate_number == expected_number) {
      return true;
    }
    if (trailing_digits(candidate, candidate_number) &&
        candidate_number == expected_number) {
      return true;
    }
  }
  int64_t candidate_number = 0;
  if (parse_int_token(candidate, candidate_number)) {
    int64_t expected_trailing = 0;
    if (trailing_digits(expected, expected_trailing) &&
        expected_trailing == candidate_number) {
      return true;
    }
  }
  // Key-item alias form ("KEY_SILVER" <-> "DA_KeyItem_Silver", including full
  // /Game/.../DA_KeyItem_Silver.DA_KeyItem_Silver object paths).
  const std::string candidate_key =
      canonical_key_token(asset_basename(candidate));
  const std::string expected_key = canonical_key_token(asset_basename(expected));
  if (!candidate_key.empty() && candidate_key == expected_key) {
    return true;
  }
  return false;
}

bool identifier_list_contains(const std::vector<std::string>& entries,
                              std::string_view expected) {
  for (const std::string& entry : entries) {
    if (identifier_matches(entry, expected)) {
      return true;
    }
  }
  return false;
}

bool identifier_view_list_contains(
    const std::vector<std::string_view>& entries, std::string_view expected) {
  for (std::string_view entry : entries) {
    if (identifier_matches(entry, expected)) {
      return true;
    }
  }
  return false;
}

bool ending_list_contains(const std::vector<std::string>& entries,
                          int ending_id) {
  const std::string token = std::to_string(ending_id);
  for (const std::string& entry : entries) {
    if (identifier_matches(entry, token)) {
      return true;
    }
  }
  return false;
}

RuntimeState make_runtime_state(const gameplay::search::Catalog* catalog) {
  RuntimeState state;
  if (catalog != nullptr) {
    state.search = gameplay::search::make_initial_state(*catalog);
  }
  return state;
}

void import_profile_save(RuntimeState& state, const save::ProfileSave& profile,
                         const save::ChallengeSave& challenge) {
  state.profile = profile;
  state.challenge = challenge;
  if (profile.game_level > 0) {
    state.search.game_level = profile.game_level;
  }
  state.search.level_win_count = profile.level_win_count;
  state.search.fam_in_room = profile.fam_in_room;
  state.search.bar_drink_used = profile.search.bar_drink_used;
  state.search.fam_room_morning_talk = profile.fam_room_morning_talk_pending;
  if (challenge.bgm_game_level > 0) {
    state.search.challenge_bgm_level = challenge.bgm_game_level;
  }
}

save::ProfileSave export_profile_save(const RuntimeState& state) {
  save::ProfileSave out = state.profile;
  out.game_level = state.search.game_level;
  out.level_win_count = state.search.level_win_count;
  out.fam_in_room = state.search.fam_in_room;
  out.search.bar_drink_used = state.search.bar_drink_used;
  out.fam_room_morning_talk_pending = state.search.fam_room_morning_talk;
  return out;
}

save::ChallengeSave export_challenge_save(const RuntimeState& state) {
  return state.challenge;
}

gameplay::search::SearchState export_search_state(const RuntimeState& state) {
  return state.search;
}

const gameplay::data::GameLevelData* find_runtime_level(
    const gameplay::data::GameplayBundle& bundle, int game_level) {
  for (const gameplay::data::GameLevelData& level : bundle.game_levels) {
    if (level.level_index.has_value() && *level.level_index == game_level) {
      return &level;
    }
  }
  // Decoded assets omit LevelIndex on DA_GameLevel_01; fall back to the
  // zero-padded basename suffix ("DA_GameLevel_01" .. "DA_GameLevel_05").
  const std::string padded = "_" +
                             std::string(game_level < 10 ? "0" : "") +
                             std::to_string(game_level);
  const std::string plain = "_" + std::to_string(game_level);
  for (const gameplay::data::GameLevelData& level : bundle.game_levels) {
    const std::string& name =
        level.asset_name.empty() ? level.asset : level.asset_name;
    if (name.size() >= padded.size() &&
        name.compare(name.size() - padded.size(), padded.size(), padded) == 0) {
      return &level;
    }
    if (game_level >= 10 && name.size() >= plain.size() &&
        name.compare(name.size() - plain.size(), plain.size(), plain) == 0) {
      return &level;
    }
  }
  return nullptr;
}

bool apply_level_win_rules(RuntimeState& state,
                           const gameplay::data::GameplayBundle& bundle,
                           bool script_approved) {
  const gameplay::data::GameLevelData* level =
      find_runtime_level(bundle, state.search.game_level);
  if (level == nullptr) {
    state.battle.key_items_return_on_win = false;
    state.battle.advance_condition_met_on_win = false;
    return false;
  }
  const std::vector<std::string> returned =
      gameplay::rules::level_win_returned_key_items(
          *level, state.search.level_win_count);
  state.battle.key_items_return_on_win = !returned.empty();

  gameplay::rules::AdvanceContext context;
  context.level_win_count = state.search.level_win_count;
  auto add_owned = [&](const std::string& identifier) {
    context.owned_key_item_assets.push_back(identifier);
    const gameplay::data::KeyItemData* item =
        bundle.find_key_item_by_id(identifier);
    if (item != nullptr) {
      if (!item->asset.empty()) {
        context.owned_key_item_assets.push_back(item->asset);
      }
      if (!item->asset_name.empty()) {
        context.owned_key_item_assets.push_back(item->asset_name);
      }
    }
  };
  for (const std::string& identifier : state.profile.owned_key_item_ids) {
    add_owned(identifier);
  }
  for (std::string_view identifier : state.search.owned_key_items) {
    add_owned(std::string(identifier));
  }
  bool approved = script_approved;
  for (int approved_level : state.search.script_approved_levels) {
    if (approved_level == state.search.game_level) {
      approved = true;
    }
  }
  context.script_approved = approved;
  const gameplay::rules::AdvanceCheck check =
      gameplay::rules::check_level_advance(*level, context);
  state.battle.advance_condition_met_on_win = check.can_advance();
  return true;
}

bool apply_fam_skill_cutin(RuntimeState& state,
                           const gameplay::data::GameplayBundle& bundle,
                           int fam_skill_id) {
  const gameplay::data::FamSkillData* skill =
      bundle.find_fam_skill_by_id(fam_skill_id);
  if (skill == nullptr) {
    state.battle.fam_trick_cut_in.clear();
    return false;
  }
  if (skill->has_cutin_category &&
      skill->cutin_category != gameplay::data::FamTrickCategory::Unset) {
    state.battle.fam_trick_cut_in =
        gameplay::data::fam_trick_category_name(skill->cutin_category);
  } else {
    state.battle.fam_trick_cut_in.clear();
  }
  return true;
}

bool apply_fam_skill_cutin(RuntimeState& state,
                           const gameplay::fam::FamManifest& manifest,
                           int fam_skill_id) {
#ifdef DG_EVENT_RUNTIME_HAVE_FAM_RUNTIME
  const gameplay::fam::FamSkillItem* item =
      manifest.trick.find_skill_item(fam_skill_id);
  if (item == nullptr) {
    state.battle.fam_trick_cut_in.clear();
    return false;
  }
  if (gameplay::fam::skill_item_triggers_cutin(*item)) {
    state.battle.fam_trick_cut_in = item->cutin_category;
  } else {
    state.battle.fam_trick_cut_in.clear();
  }
  return true;
#else
  (void)state;
  (void)manifest;
  (void)fam_skill_id;
  return false;
#endif
}

#ifdef DG_EVENT_RUNTIME_HAVE_BAR_RULES
bool apply_fam_skill_cutin(RuntimeState& state,
                           const gameplay::bar::RulesCatalog& catalog,
                           int fam_skill_id) {
  const gameplay::bar::FamRuleDef* rule = catalog.find_fam_rule(fam_skill_id);
  if (rule == nullptr) {
    state.battle.fam_trick_cut_in.clear();
    return false;
  }
  if (rule->cut_in_category != gameplay::bar::CutInCategory::None) {
    state.battle.fam_trick_cut_in =
        gameplay::bar::cut_in_category_name(rule->cut_in_category);
  } else {
    state.battle.fam_trick_cut_in.clear();
  }
  return true;
}

bool apply_fam_rule_alcohol_requirement(RuntimeState& state,
                                        const gameplay::bar::RulesCatalog& catalog,
                                        int fam_rule_id) {
  const gameplay::bar::FamRuleDef* rule = catalog.find_fam_rule(fam_rule_id);
  if (rule == nullptr || !rule->has_required_fam_alcohol_percent) {
    return false;
  }
  state.battle.fam_alcohol_percent_threshold =
      rule->required_fam_alcohol_percent;
  return true;
}
#endif

bool apply_fam_overkill(RuntimeState& state, int fam_intoxication,
                        int fam_alcohol_max,
                        const gameplay::scoring::ScoringHooks& hooks,
                        bool player_busted) {
  const gameplay::scoring::OverkillEvaluation evaluation =
      gameplay::scoring::evaluate_overkill(fam_intoxication, fam_alcohol_max,
                                           player_busted, hooks);
  state.battle.fam_overkill = evaluation.overkill;
  return evaluation.overkill;
}

void apply_fam_alcohol_percent(RuntimeState& state, int fam_intoxication,
                               int fam_alcohol_max, int required_percent) {
  int percent = 0;
  if (fam_alcohol_max > 0) {
    percent = (fam_intoxication * 100) / fam_alcohol_max;
  }
  state.battle.fam_alcohol_percent = percent;
  state.battle.fam_alcohol_percent_threshold = required_percent;
}

std::optional<bool> evaluate_runtime_condition(const RuntimeState& state,
                                               std::string_view class_name,
                                               const Json& properties) {
  constexpr std::string_view kPrefix = "BCS_ChobiCondition_";
  if (class_name.rfind(kPrefix, 0) != 0) {
    return std::nullopt;
  }
  const std::string_view name = class_name.substr(kPrefix.size());
  // The decoded scripts only ever use bNegate on these predicates; the VM
  // applies it after this raw result is returned.

  if (name == "AdvanceConditionMetOnWin") {
    return state.battle.advance_condition_met_on_win;
  }
  if (name == "AfterRetry") {
    return state.battle.after_retry;
  }
  if (name == "BarDrinkUsed") {
    return state.search.bar_drink_used || state.profile.search.bar_drink_used;
  }
  if (name == "CanResumeSearch") {
    // g03 U01 reference: suspended_search || search_active.
    return state.search.suspended_search || state.search.search_active;
  }
  if (name == "ChallengeBGMLevel") {
    int level = state.search.challenge_bgm_level;
    if (level <= 0) {
      level = state.challenge.bgm_game_level;
    }
    return compare_property(properties, level);
  }
  if (name == "ChallengeCanAdvance5") {
    return state.search.challenge_can_advance5;
  }
  if (name == "ChallengeCanAdvance10") {
    return state.search.challenge_can_advance10;
  }
  if (name == "ChallengeMode") {
    return state.search.challenge_mode;
  }
  if (name == "CurrentPhase") {
    return compare_property(properties, state.battle.current_phase);
  }
  if (name == "CurrentTurn") {
    return state.battle.current_turn;
  }
  if (name == "DemoBuild") {
    return state.search.demo_build;
  }
  if (name == "EndingAchieved") {
    const int ending_id = static_cast<int>(property_int(properties, "EndingID", 0));
    return ending_list_contains(state.profile.achieved_ending_ids, ending_id) ||
           list_contains_int(state.search.endings_achieved, ending_id);
  }
  if (name == "EndingReachedThisRun") {
    const int ending_id = static_cast<int>(property_int(properties, "EndingID", 0));
    return ending_list_contains(state.profile.ending_ids_reached_this_run,
                                ending_id);
  }
  if (name == "EverAcquiredKey") {
    const std::string key = property_string(properties, "KeyItemID");
    return identifier_list_contains(
               state.profile.ever_acquired_key_item_ids, key) ||
           identifier_view_list_contains(state.search.ever_acquired_key_items,
                                         key) ||
           identifier_view_list_contains(state.search.owned_key_items, key);
  }
  if (name == "FamAlcoholPercent") {
    if (property_of(properties, "Value") != nullptr) {
      return compare_property(properties, state.battle.fam_alcohol_percent);
    }
    return state.battle.fam_alcohol_percent >=
           state.battle.fam_alcohol_percent_threshold;
  }
  if (name == "FamDefeatSealedOnCheer") {
    return state.battle.fam_defeat_sealed_on_cheer;
  }
  if (name == "FamInRoom") {
    return state.search.fam_in_room || state.profile.fam_in_room;
  }
  if (name == "FamOverkill") {
    return state.battle.fam_overkill;
  }
  if (name == "FamRetreatOnWin") {
    return state.battle.fam_retreat_on_win;
  }
  if (name == "FamRoomMorningTalk") {
    return state.search.fam_room_morning_talk ||
           state.profile.fam_room_morning_talk_pending;
  }
  if (name == "FamTableLevel") {
    return compare_property(properties, state.search.fam_table_level);
  }
  if (name == "FamTrickCutIn") {
    const std::string expected = property_string(properties, "Value");
    const std::string_view actual =
        after_colon(state.battle.fam_trick_cut_in);
    const bool none_active = actual.empty() ||
                             equals_ignore_case(actual, "none") ||
                             equals_ignore_case(actual, "unset");
    if (expected.empty()) {
      // [hypothesis: serialized enum default] The entry predicate in
      // CS_Battle_FamRule_CutIn serializes no Value; b11/g04 leave the
      // branch polarity unasserted. Treating the omitted property as the
      // enum default (no single Bottle/Rule/Card cut-in active) routes the
      // single-trick categories through the CS_Battle_FamRule_CutIn switch
      // (per-category SE + PlayFamTrickCutIn flipbook) and the movie branch
      // to the None/default cut-in state. Needs native disassembly to pin.
      return none_active;
    }
    return !none_active && equals_ignore_case(actual, after_colon(expected));
  }
  if (name == "GameLevel") {
    return compare_property(properties, state.search.game_level);
  }
  if (name == "HasEscapeSpecialSoul") {
    return state.battle.has_escape_special_soul;
  }
  if (name == "HasKey") {
    const std::string key = property_string(properties, "KeyItemID");
    return identifier_list_contains(state.profile.owned_key_item_ids, key) ||
           identifier_view_list_contains(state.search.owned_key_items, key);
  }
  if (name == "KeyItemSpitOnWin") {
    return state.battle.key_item_spit_on_win;
  }
  if (name == "KeyItemsReturnOnWin") {
    return state.battle.key_items_return_on_win;
  }
  if (name == "LevelAdvanced") {
    return state.battle.level_advanced;
  }
  if (name == "LoseSearch") {
    return state.search.lose_search;
  }
  if (name == "OneNightEnding") {
    return state.profile.one_night_count >= state.one_night_ending_threshold;
  }
  if (name == "RabbitHasMemo") {
    return state.profile.has_acquired_rabbit_memo;
  }
  if (name == "RemainLife") {
    return compare_property(properties, state.search.remain_life);
  }
  if (name == "SearchResumed") {
    return state.search.search_resumed;
  }
  if (name == "SeenFirstPlayHelp") {
    return state.profile.has_seen_first_play_help;
  }
  if (name == "SoulEnduresRecall") {
    return state.battle.soul_endures_recall;
  }
  if (name == "TipAcquired") {
    const std::string tip_id = property_string(properties, "ID");
    return identifier_list_contains(state.profile.acquired_tip_ids, tip_id) ||
           identifier_view_list_contains(state.search.acquired_tips, tip_id);
  }
  if (name == "TrickOveruse") {
    return state.battle.trick_overuse;
  }
  if (name == "TripDeath") {
    return state.search.trip_death;
  }
  return std::nullopt;
}

std::optional<bool> RuntimeStateConditionProvider::evaluate(
    const ConditionQuery& query) const {
  if (state_ == nullptr) {
    return std::nullopt;
  }
  return evaluate_runtime_condition(*state_, query.class_name,
                                    query.properties);
}

std::optional<bool> MockConditionProvider::evaluate(
    const ConditionQuery& query) const {
  const std::string class_name(query.class_name);
  queries_.push_back(class_name);
  const auto it = answers_.find(class_name);
  if (it == answers_.end()) {
    return std::nullopt;
  }
  return it->second;
}

const std::vector<std::string>& runtime_condition_classes() {
  static const std::vector<std::string> kClasses = {
      "BCS_ChobiCondition_AdvanceConditionMetOnWin",
      "BCS_ChobiCondition_AfterRetry",
      "BCS_ChobiCondition_BarDrinkUsed",
      "BCS_ChobiCondition_CanResumeSearch",
      "BCS_ChobiCondition_ChallengeBGMLevel",
      "BCS_ChobiCondition_ChallengeCanAdvance10",
      "BCS_ChobiCondition_ChallengeCanAdvance5",
      "BCS_ChobiCondition_ChallengeMode",
      "BCS_ChobiCondition_CurrentPhase",
      "BCS_ChobiCondition_CurrentTurn",
      "BCS_ChobiCondition_DemoBuild",
      "BCS_ChobiCondition_EndingAchieved",
      "BCS_ChobiCondition_EndingReachedThisRun",
      "BCS_ChobiCondition_EverAcquiredKey",
      "BCS_ChobiCondition_FamAlcoholPercent",
      "BCS_ChobiCondition_FamDefeatSealedOnCheer",
      "BCS_ChobiCondition_FamInRoom",
      "BCS_ChobiCondition_FamOverkill",
      "BCS_ChobiCondition_FamRetreatOnWin",
      "BCS_ChobiCondition_FamRoomMorningTalk",
      "BCS_ChobiCondition_FamTableLevel",
      "BCS_ChobiCondition_FamTrickCutIn",
      "BCS_ChobiCondition_GameLevel",
      "BCS_ChobiCondition_HasEscapeSpecialSoul",
      "BCS_ChobiCondition_HasKey",
      "BCS_ChobiCondition_KeyItemSpitOnWin",
      "BCS_ChobiCondition_KeyItemsReturnOnWin",
      "BCS_ChobiCondition_LevelAdvanced",
      "BCS_ChobiCondition_LoseSearch",
      "BCS_ChobiCondition_OneNightEnding",
      "BCS_ChobiCondition_RabbitHasMemo",
      "BCS_ChobiCondition_RemainLife",
      "BCS_ChobiCondition_SearchResumed",
      "BCS_ChobiCondition_SeenFirstPlayHelp",
      "BCS_ChobiCondition_SoulEnduresRecall",
      "BCS_ChobiCondition_TipAcquired",
      "BCS_ChobiCondition_TrickOveruse",
      "BCS_ChobiCondition_TripDeath",
  };
  return kClasses;
}

void ConditionEvaluator::add_provider(
    std::shared_ptr<ConditionProvider> provider) {
  if (provider != nullptr) {
    providers_.push_back(std::move(provider));
  }
}

void ConditionEvaluator::set_state(RuntimeState& state) {
  add_provider(std::make_shared<RuntimeStateConditionProvider>(&state));
}

std::optional<bool> ConditionEvaluator::evaluate(std::string_view class_name,
                                                 const Json& properties) const {
  const ConditionQuery query{class_name, properties};
  for (const std::shared_ptr<ConditionProvider>& provider : providers_) {
    if (provider == nullptr) {
      continue;
    }
    const std::optional<bool> result = provider->evaluate(query);
    if (result.has_value()) {
      ++stats_.handled;
      ++stats_.handled_by_class[std::string(class_name)];
      return result;
    }
  }
  ++stats_.unhandled;
  return std::nullopt;
}

ConditionCallback ConditionEvaluator::callback() {
  return [this](const std::string& class_name,
                const Json& properties) -> std::optional<bool> {
    return evaluate(class_name, properties);
  };
}

}  // namespace dg::event_runtime
