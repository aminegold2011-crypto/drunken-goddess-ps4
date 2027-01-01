// Internal types shared by the r16 x05 data loader, catalog rebuilder and
// runtime adapter.  Not part of the public gameplay API.
#pragma once

#include <cstddef>
#include <string>
#include <utility>
#include <vector>

#include "gameplay/bar_runtime.h"

namespace dg::gameplay::bar_runtime::internal {

struct LocRef {
  std::string key;
  std::string table;
};

inline bool operator==(const LocRef& a, const LocRef& b) {
  return a.key == b.key && a.table == b.table;
}

struct WidgetRef {
  std::string asset;
  std::string cls;
  std::string name;
  int export_index = 0;
};

inline bool operator==(const WidgetRef& a, const WidgetRef& b) {
  return a.asset == b.asset && a.cls == b.cls && a.name == b.name &&
         a.export_index == b.export_index;
}

struct RawCharacter {
  std::string kind;
  std::string id;
  std::string asset;
  int alcohol_max = 0;
  bool has_level_up = false;
  int level_up_threshold = 0;
  int level_up_threshold_min = 0;
  int level_up_threshold_max = 0;
  std::vector<std::string> ability_sets;
  std::string input_config;
};

inline bool operator==(const RawCharacter& a, const RawCharacter& b) {
  return a.kind == b.kind && a.id == b.id && a.asset == b.asset &&
         a.alcohol_max == b.alcohol_max && a.has_level_up == b.has_level_up &&
         a.level_up_threshold == b.level_up_threshold &&
         a.level_up_threshold_min == b.level_up_threshold_min &&
         a.level_up_threshold_max == b.level_up_threshold_max &&
         a.ability_sets == b.ability_sets && a.input_config == b.input_config;
}

struct RawCharacterSetup {
  std::string asset;
  std::string class_name;
  std::string id;
  int export_index = 0;
  std::string status;
  int warning_count = 0;
  std::vector<std::string> warnings;
  bool properties_empty = false;
};

struct RawDrinkRecord {
  int alcohol = 0;
  int drink_id = 0;
  std::string asset;
  std::string id;
  LocRef name_text;
};

struct RawConfigTransform {
  bar::TransformSource source_type = bar::TransformSource::SpecificDrink;
  bar::AlcoholType source_alcohol_type = bar::AlcoholType::Unknown;
  std::string source_drink_asset;
  std::string target_drink_asset;
  int rate = 0;
  bool require_target_unlocked = false;
};

struct RawTransformRuleRecord {
  bar::TransformSource source_type = bar::TransformSource::SpecificDrink;
  int source_drink_id = 0;
  bar::AlcoholType source_alcohol_type = bar::AlcoholType::Unknown;
  int target_drink_id = 0;
  int rate = 0;
  bool require_target_unlocked = false;
  std::string source_asset;
  std::string target_asset;
  RawDrinkRecord source_record;
  RawDrinkRecord target_record;
};

struct RawBarSkillRef {
  std::string asset;
  std::string id;
  std::string variant;
  bool enabled = false;
  LocRef item_name;
  int skill_item_id = 0;
};

struct RawSoulRecord {
  std::string asset;
  std::string id;
  std::string soul_id;
  LocRef soul_name;
};

struct RawGameLevelRecord {
  std::string asset;
  std::string id;
  bool has_level_index = false;
  int level_index = 0;
  int order = 0;
};

struct RawHardModifiersResolved {
  struct Combo {
    int rule_id = 0;
    double multiplier = 1.0;
    std::string asset;
  };
  double fam_alcohol_max_multiplier = 1.0;
  std::vector<int> ignoring_rule_ids;
  std::vector<std::string> ignoring_assets;
  std::vector<Combo> combos;
};

struct RawBarRules {
  int initial_alcohol_max = 0;
  int max_search_available_count = 0;
  int search_available_count_denominator = 0;
  int self_destruct_use_count = 0;
  double constants_fam_multiplier = 1.0;
  RawHardModifiersResolved hard_modifiers;
  std::vector<RawDrinkRecord> initial_unlocked_drinks;
  RawBarSkillRef check_skill_item;
  RawBarSkillRef self_destruct_trick;
  std::vector<RawSoulRecord> escape_special_souls;
  std::string fam_animation_chooser_table;
  std::vector<RawGameLevelRecord> game_levels;
  std::string level_look_srs_outline_material;
  std::string nega_pulse_asset;
  std::string nega_pulse_id;
  std::string player_level_data_table;
  double trick_cancel_x = 0.0;
  double trick_cancel_y = 0.0;
  WidgetRef auto_save_toast_class;
  WidgetRef level_round_banner_class;
  WidgetRef trick_cancel_button_class;
  std::vector<RawTransformRuleRecord> transform_rules;
};

struct RawHardModifiersRefs {
  struct Combo {
    std::string skill_item;
    double multiplier = 1.0;
  };
  double fam_alcohol_max_multiplier = 1.0;
  std::vector<std::string> ignoring_assets;
  std::vector<Combo> combos;
};

struct RawConfig {
  std::vector<RawCharacterSetup> character_setup;
  std::vector<RawCharacter> characters;
  int initial_alcohol_max = 0;
  int max_search_available_count = 0;
  int search_available_count_denominator = 0;
  int self_destruct_use_count = 0;
  std::vector<std::string> initial_unlocked_drinks;
  std::vector<RawConfigTransform> transform_rules;
  std::vector<bar::DeckPatternDef> deck_patterns;
  RawHardModifiersRefs hard_modifiers;
  std::vector<std::string> fam_skill_item_data_assets;
  std::string check_skill_item;
  std::string self_destruct_trick;
  std::vector<std::string> escape_special_souls;
  std::string fam_animation_chooser_table;
  std::vector<std::string> game_level_datas;
  std::string level_look_srs_outline_material;
  std::string nega_pulse;
  std::string player_level_data_table;
  WidgetRef auto_save_toast_class;
  WidgetRef level_round_banner_class;
  WidgetRef trick_cancel_button_class;
  double trick_cancel_x = 0.0;
  double trick_cancel_y = 0.0;
};

struct RawDrink {
  int drink_id = 0;
  int alcohol = 0;
  int tp = 0;
  bool draw_only_by_transform = false;
  bool ignore_per_glass_alcohol_effects = false;
  bool is_special = false;
  bool alcohol_follows_bartender = false;
  std::vector<std::pair<int, int>> additional_skills;
  int additional_special_skill = 0;
  std::string name_key;
  std::string asset;
  std::string id;
  LocRef name_text;
};

struct RawDrinks {
  std::vector<RawDrink> drinks;
};

struct RawEffect {
  bar::EffectClass effect = bar::EffectClass::Unknown;
  std::string class_name;
};

struct RawRank {
  int rank = 0;
  std::string description_key;
  std::vector<RawEffect> effects;
};

struct RawSkillSubSkill {
  std::string skill_type;
  std::string key_type;
  bool force_move_to_select_glass = false;
  std::vector<RawRank> ranks;
};

struct RawSkillEntry {
  int skill_id = 0;
  std::string variant;
  bar::SkillKind kind = bar::SkillKind::Active;
  std::string asset;
  std::string id;
  bool is_special = false;
  bool enabled = true;
  int random_draw_rate = 0;
  bool has_hand_count_decay = false;
  double hand_count_decay = 0.0;
  bool has_required_alcohol = false;
  int required_alcohol = 0;
  std::vector<int> rank_required_alcohol;
  bar::RankAlcoholMode rank_mode = bar::RankAlcoholMode::Absolute;
  bool requires_unopened_glass = false;
  bool can_select = true;
  bool auto_remove = false;
  int auto_remove_remain_turn = 0;
  std::string name_key;
  std::vector<RawSkillSubSkill> skills;
};

struct RawSkillItems {
  std::vector<RawSkillEntry> items;
};

struct RawAbility {
  std::string class_name;
  bool is_native = false;
  bool has_magnitude = false;
  double magnitude = 0.0;
};

struct RawFamRule {
  int rule_id = 0;
  std::string asset;
  std::string id;
  bool enabled = true;
  bar::CutInCategory cut_in_category = bar::CutInCategory::None;
  int required_unlocked_special_drink_count = 0;
  bool has_required_fam_alcohol_percent = false;
  int required_fam_alcohol_percent = 0;
  std::vector<int> required_unlocked_drinks;
  std::string name_key;
  std::string description_key;
  std::vector<RawAbility> abilities;
};

struct RawFamRules {
  RawHardModifiersRefs hard_modifiers;
  std::vector<std::string> skill_order;
  std::vector<RawFamRule> skills;
};

struct RawDecks {
  std::vector<std::string> initial_unlocked_drinks;
  std::vector<bar::DeckPatternDef> patterns;
  std::vector<bar::DeckTemplateDef> templates;
};

struct RawScoring {
  std::vector<RawCharacter> characters;
  int initial_alcohol_max = 0;
  std::string player_level_data_table;
  std::string table_asset;
  std::vector<bar::LevelRowDef> level_table;
};

struct RawKeyItem {
  std::string key_item_id;
  std::string name_key;
  std::vector<int> unlock_drinks;
  int granted_on_fam_defeated_by_skill = 0;
  std::string asset;
  std::string id;
};

struct RawSearchMode {
  std::vector<RawKeyItem> key_items;
  int max_search_available_count = 0;
  int search_available_count_denominator = 0;
};

struct ParsedDatasets {
  RawBarRules bar_rules;
  RawConfig config;
  RawDrinks drinks;
  RawSkillItems skill_items;
  RawFamRules fam_rules;
  RawDecks decks;
  RawScoring scoring;
  RawSearchMode search_mode;
};

// Parses and validates each file's envelope/schema/counts/shape.  No
// cross-file checks and no g01 bridge happen here.
bool parse_all_datasets(const std::string& data_dir, ParsedDatasets& out, std::string* error);

// Cross-validates the parsed datasets, bridges g01-only fields from
// default_catalog() and constructs a complete BarDataBundle.
bool rebuild_bundle(const ParsedDatasets& parsed, BarDataBundle& bundle, std::string* error);

} // namespace dg::gameplay::bar_runtime::internal
