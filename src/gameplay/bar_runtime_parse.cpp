#include "gameplay/bar_runtime_parse_util.h"

#include <algorithm>
#include <cstdint>
#include <set>
#include <sstream>
#include <utility>

namespace dg::gameplay::bar_runtime::internal {

namespace {

using data::JsonValue;

JsonValue num(int value) { return JsonValue::make_number(static_cast<double>(value)); }

JsonValue counts_obj(JsonValue::Object fields) {
  return JsonValue::make_object(std::move(fields));
}

std::string basename_of(const std::string& path) {
  const std::size_t slash = path.find_last_of('/');
  return slash == std::string::npos ? path : path.substr(slash + 1);
}

bool parse_drink_record(const Reader& r, const JsonValue& v, const std::string& path,
                        RawDrinkRecord& out) {
  if (!r.expect_keys(v, path, {"alcohol", "asset", "drinkId", "id", "nameText"})) {
    return false;
  }
  if (!r.get_int(v, "alcohol", path, out.alcohol) ||
      !r.get_int(v, "drinkId", path, out.drink_id) ||
      !r.get_string(v, "asset", path, out.asset) ||
      !r.get_string(v, "id", path, out.id)) {
    return false;
  }
  const JsonValue* name_text = nullptr;
  if (!r.field_obj(v, "nameText", path, name_text) ||
      !r.loc_ref(*name_text, path + ".nameText", out.name_text)) {
    return false;
  }
  if (out.asset.empty() || out.id.empty()) {
    return r.fail(path, "drink asset/id must be non-empty");
  }
  int suffix = 0;
  if (!asset_suffix_id(out.asset, suffix) || suffix != out.drink_id) {
    return r.fail(path + ".asset", "asset suffix does not match drinkId");
  }
  if (out.id != basename_of(out.asset)) {
    return r.fail(path + ".id", "id does not match asset basename");
  }
  return true;
}

bool parse_bar_skill_ref(const Reader& r, const JsonValue& v, const std::string& path,
                         bool with_variant, RawBarSkillRef& out) {
  if (with_variant) {
    if (!r.expect_keys(v, path, {"asset", "enabled", "id", "itemName",
                                 "skillItemId", "variant"})) {
      return false;
    }
    if (!r.get_string(v, "variant", path, out.variant)) {
      return false;
    }
    if (out.variant != "v2" && out.variant != "legacy") {
      return r.fail(path + ".variant", "expected 'v2' or 'legacy'");
    }
  } else {
    if (!r.expect_keys(v, path, {"asset", "enabled", "id", "itemName",
                                 "skillItemId"})) {
      return false;
    }
  }
  if (!r.get_string(v, "asset", path, out.asset) ||
      !r.get_bool(v, "enabled", path, out.enabled) ||
      !r.get_string(v, "id", path, out.id) ||
      !r.get_int(v, "skillItemId", path, out.skill_item_id)) {
    return false;
  }
  const JsonValue* name = nullptr;
  if (!r.field_obj(v, "itemName", path, name) ||
      !r.loc_ref(*name, path + ".itemName", out.item_name)) {
    return false;
  }
  int suffix = 0;
  if (!asset_suffix_id(out.asset, suffix) || suffix != out.skill_item_id) {
    return r.fail(path + ".asset", "asset suffix does not match skillItemId");
  }
  if (out.id != basename_of(out.asset)) {
    return r.fail(path + ".id", "id does not match asset basename");
  }
  return true;
}

bool parse_bar_rules_data(const Reader& r, const JsonValue& root,
                          const JsonValue& data, RawBarRules& out) {
  if (!r.expect_keys(data, "data",
                     {"constants", "hardModifiers", "initialUnlockedDrinks",
                      "specialItems", "transformRules"})) {
    return false;
  }
  const JsonValue* constants = nullptr;
  if (!r.field_obj(data, "constants", "data", constants) ||
      !r.expect_keys(*constants, "data.constants",
                     {"famAlcoholMaxMultiplier", "initialAlcoholMax",
                      "maxSearchAvailableCount", "searchAvailableCountDenominator",
                      "selfDestructUseCount"})) {
    return false;
  }
  if (!r.get_number(*constants, "famAlcoholMaxMultiplier", "data.constants",
                    out.constants_fam_multiplier) ||
      !r.get_int(*constants, "initialAlcoholMax", "data.constants",
                 out.initial_alcohol_max) ||
      !r.get_int(*constants, "maxSearchAvailableCount", "data.constants",
                 out.max_search_available_count) ||
      !r.get_int(*constants, "searchAvailableCountDenominator", "data.constants",
                 out.search_available_count_denominator) ||
      !r.get_int(*constants, "selfDestructUseCount", "data.constants",
                 out.self_destruct_use_count)) {
    return false;
  }

  const JsonValue* hard = nullptr;
  if (!r.field_obj(data, "hardModifiers", "data", hard) ||
      !r.expect_keys(*hard, "data.hardModifiers",
                     {"famAlcoholMaxMultiplier",
                      "famSkillComboWeightMultipliers",
                      "famSkillsIgnoringFamAlcoholCondition"})) {
    return false;
  }
  if (!r.get_number(*hard, "famAlcoholMaxMultiplier", "data.hardModifiers",
                    out.hard_modifiers.fam_alcohol_max_multiplier)) {
    return false;
  }
  const JsonValue::Array* combos = nullptr;
  if (!r.field_arr(*hard, "famSkillComboWeightMultipliers", "data.hardModifiers",
                   combos)) {
    return false;
  }
  for (std::size_t i = 0; i < combos->size(); ++i) {
    const std::string path = "data.hardModifiers.famSkillComboWeightMultipliers[" +
                             std::to_string(i) + "]";
    const JsonValue& item = (*combos)[i];
    if (!r.expect_keys(item, path, {"multiplier", "skillItem"})) {
      return false;
    }
    RawHardModifiersResolved::Combo combo;
    if (!r.get_number(item, "multiplier", path, combo.multiplier)) {
      return false;
    }
    const JsonValue* ref = nullptr;
    RawBarSkillRef parsed;
    if (!r.field_obj(item, "skillItem", path, ref) ||
        !parse_bar_skill_ref(r, *ref, path + ".skillItem", false, parsed)) {
      return false;
    }
    combo.rule_id = parsed.skill_item_id;
    combo.asset = parsed.asset;
    out.hard_modifiers.combos.push_back(combo);
  }
  const JsonValue::Array* ignoring = nullptr;
  if (!r.field_arr(*hard, "famSkillsIgnoringFamAlcoholCondition",
                   "data.hardModifiers", ignoring)) {
    return false;
  }
  for (std::size_t i = 0; i < ignoring->size(); ++i) {
    const std::string path =
        "data.hardModifiers.famSkillsIgnoringFamAlcoholCondition[" +
        std::to_string(i) + "]";
    RawBarSkillRef parsed;
    if (!parse_bar_skill_ref(r, (*ignoring)[i], path, false, parsed)) {
      return false;
    }
    out.hard_modifiers.ignoring_rule_ids.push_back(parsed.skill_item_id);
    out.hard_modifiers.ignoring_assets.push_back(parsed.asset);
  }

  const JsonValue::Array* initial = nullptr;
  if (!r.field_arr(data, "initialUnlockedDrinks", "data", initial)) {
    return false;
  }
  for (std::size_t i = 0; i < initial->size(); ++i) {
    RawDrinkRecord record;
    if (!parse_drink_record(r, (*initial)[i],
                            "data.initialUnlockedDrinks[" + std::to_string(i) + "]",
                            record)) {
      return false;
    }
    out.initial_unlocked_drinks.push_back(record);
  }

  const JsonValue* special = nullptr;
  if (!r.field_obj(data, "specialItems", "data", special) ||
      !r.expect_keys(*special, "data.specialItems",
                     {"checkSkillItem", "escapeSpecialSouls",
                      "famAnimationChooserTable", "gameLevels",
                      "levelLookSrsOutlineMaterial", "negaPulse",
                      "playerLevelDataTable", "selfDestructTrick",
                      "trickCancelButtonOffset", "widgetClasses"})) {
    return false;
  }
  const JsonValue* check_item = nullptr;
  if (!r.field_obj(*special, "checkSkillItem", "data.specialItems", check_item) ||
      !parse_bar_skill_ref(r, *check_item, "data.specialItems.checkSkillItem", true,
                           out.check_skill_item)) {
    return false;
  }
  const JsonValue* self_destruct = nullptr;
  if (!r.field_obj(*special, "selfDestructTrick", "data.specialItems", self_destruct) ||
      !parse_bar_skill_ref(r, *self_destruct, "data.specialItems.selfDestructTrick",
                           true, out.self_destruct_trick)) {
    return false;
  }
  const JsonValue::Array* souls = nullptr;
  if (!r.field_arr(*special, "escapeSpecialSouls", "data.specialItems", souls)) {
    return false;
  }
  for (std::size_t i = 0; i < souls->size(); ++i) {
    const std::string path =
        "data.specialItems.escapeSpecialSouls[" + std::to_string(i) + "]";
    const JsonValue& item = (*souls)[i];
    if (!r.expect_keys(item, path, {"asset", "id", "soulId", "soulName"})) {
      return false;
    }
    RawSoulRecord soul;
    if (!r.get_string(item, "asset", path, soul.asset) ||
        !r.get_string(item, "id", path, soul.id) ||
        !r.get_string(item, "soulId", path, soul.soul_id)) {
      return false;
    }
    const JsonValue* soul_name = nullptr;
    if (!r.field_obj(item, "soulName", path, soul_name) ||
        !r.loc_ref(*soul_name, path + ".soulName", soul.soul_name)) {
      return false;
    }
    out.escape_special_souls.push_back(soul);
  }
  if (!r.get_string(*special, "famAnimationChooserTable", "data.specialItems",
                    out.fam_animation_chooser_table) ||
      !r.get_string(*special, "levelLookSrsOutlineMaterial", "data.specialItems",
                    out.level_look_srs_outline_material) ||
      !r.get_string(*special, "playerLevelDataTable", "data.specialItems",
                    out.player_level_data_table)) {
    return false;
  }
  const JsonValue::Array* levels = nullptr;
  if (!r.field_arr(*special, "gameLevels", "data.specialItems", levels)) {
    return false;
  }
  for (std::size_t i = 0; i < levels->size(); ++i) {
    const std::string path = "data.specialItems.gameLevels[" + std::to_string(i) + "]";
    const JsonValue& item = (*levels)[i];
    if (!r.expect_keys(item, path, {"asset", "id", "levelIndex", "order"})) {
      return false;
    }
    RawGameLevelRecord level;
    if (!r.get_string(item, "asset", path, level.asset) ||
        !r.get_string(item, "id", path, level.id) ||
        !r.get_nullable_int(item, "levelIndex", path, level.has_level_index,
                            level.level_index) ||
        !r.get_int(item, "order", path, level.order)) {
      return false;
    }
    out.game_levels.push_back(level);
  }
  const JsonValue* nega = nullptr;
  if (!r.field_obj(*special, "negaPulse", "data.specialItems", nega) ||
      !r.expect_keys(*nega, "data.specialItems.negaPulse", {"asset", "id"})) {
    return false;
  }
  if (!r.get_string(*nega, "asset", "data.specialItems.negaPulse",
                    out.nega_pulse_asset) ||
      !r.get_string(*nega, "id", "data.specialItems.negaPulse", out.nega_pulse_id)) {
    return false;
  }
  const JsonValue* offset = nullptr;
  if (!r.field_obj(*special, "trickCancelButtonOffset", "data.specialItems", offset) ||
      !r.expect_keys(*offset, "data.specialItems.trickCancelButtonOffset", {"x", "y"})) {
    return false;
  }
  if (!r.get_number(*offset, "x", "data.specialItems.trickCancelButtonOffset",
                    out.trick_cancel_x) ||
      !r.get_number(*offset, "y", "data.specialItems.trickCancelButtonOffset",
                    out.trick_cancel_y)) {
    return false;
  }
  const JsonValue* widgets = nullptr;
  if (!r.field_obj(*special, "widgetClasses", "data.specialItems", widgets) ||
      !r.expect_keys(*widgets, "data.specialItems.widgetClasses",
                     {"autoSaveToastClass", "levelRoundBannerClass",
                      "trickCancelButtonClass"})) {
    return false;
  }
  const JsonValue* w = nullptr;
  if (!r.field_obj(*widgets, "autoSaveToastClass", "data.specialItems.widgetClasses",
                   w) ||
      !r.widget_ref(*w, "data.specialItems.widgetClasses.autoSaveToastClass",
                    out.auto_save_toast_class)) {
    return false;
  }
  if (!r.field_obj(*widgets, "levelRoundBannerClass",
                   "data.specialItems.widgetClasses", w) ||
      !r.widget_ref(*w, "data.specialItems.widgetClasses.levelRoundBannerClass",
                    out.level_round_banner_class)) {
    return false;
  }
  if (!r.field_obj(*widgets, "trickCancelButtonClass",
                   "data.specialItems.widgetClasses", w) ||
      !r.widget_ref(*w, "data.specialItems.widgetClasses.trickCancelButtonClass",
                    out.trick_cancel_button_class)) {
    return false;
  }

  const JsonValue::Array* transforms = nullptr;
  if (!r.field_arr(data, "transformRules", "data", transforms)) {
    return false;
  }
  for (std::size_t i = 0; i < transforms->size(); ++i) {
    const std::string path = "data.transformRules[" + std::to_string(i) + "]";
    const JsonValue& item = (*transforms)[i];
    if (!r.expect_keys(item, path,
                       {"rate", "requireTargetUnlocked", "sourceAlcoholType",
                        "sourceDrink", "sourceType", "targetDrink"})) {
      return false;
    }
    RawTransformRuleRecord rule;
    std::string source_type;
    std::string alcohol_type;
    if (!r.get_int(item, "rate", path, rule.rate) ||
        !r.get_bool(item, "requireTargetUnlocked", path,
                    rule.require_target_unlocked) ||
        !r.get_string(item, "sourceType", path, source_type) ||
        !r.get_string(item, "sourceAlcoholType", path, alcohol_type)) {
      return false;
    }
    if (!parse_transform_source(source_type, rule.source_type)) {
      return r.fail(path + ".sourceType", "unknown transform source type '" +
                                               source_type + "'");
    }
    if (!parse_alcohol_type(alcohol_type, rule.source_alcohol_type)) {
      return r.fail(path + ".sourceAlcoholType", "unknown alcohol type '" +
                                                      alcohol_type + "'");
    }
    const JsonValue* source_drink = nullptr;
    const JsonValue* target_drink = nullptr;
    if (!r.field_obj(item, "sourceDrink", path, source_drink) ||
        !parse_drink_record(r, *source_drink, path + ".sourceDrink",
                            rule.source_record) ||
        !r.field_obj(item, "targetDrink", path, target_drink) ||
        !parse_drink_record(r, *target_drink, path + ".targetDrink",
                            rule.target_record)) {
      return false;
    }
    rule.source_drink_id = rule.source_record.drink_id;
    rule.source_asset = rule.source_record.asset;
    rule.target_drink_id = rule.target_record.drink_id;
    rule.target_asset = rule.target_record.asset;
    out.transform_rules.push_back(rule);
  }

  JsonValue::Object counts;
  counts["constants"] = num(5);
  counts["escapeSpecialSouls"] = num(static_cast<int>(out.escape_special_souls.size()));
  counts["gameLevels"] = num(static_cast<int>(out.game_levels.size()));
  counts["hardModifierComboMultipliers"] =
      num(static_cast<int>(out.hard_modifiers.combos.size()));
  counts["hardModifierFamSkills"] =
      num(static_cast<int>(out.hard_modifiers.ignoring_rule_ids.size()));
  counts["initialUnlockedDrinks"] =
      num(static_cast<int>(out.initial_unlocked_drinks.size()));
  counts["transformRules"] = num(static_cast<int>(out.transform_rules.size()));
  counts["widgetClasses"] = num(3);
  return verify_counts(r, root, counts_obj(std::move(counts)));
}

bool parse_config_data(const Reader& r, const JsonValue& root, const JsonValue& data,
                       RawConfig& out) {
  if (!r.expect_keys(data, "data", {"characterSetup", "characters", "mainGameRule"})) {
    return false;
  }
  const JsonValue::Array* setup = nullptr;
  if (!r.field_arr(data, "characterSetup", "data", setup)) {
    return false;
  }
  for (std::size_t i = 0; i < setup->size(); ++i) {
    const std::string path = "data.characterSetup[" + std::to_string(i) + "]";
    const JsonValue& item = (*setup)[i];
    if (!r.expect_keys(item, path,
                       {"asset", "className", "exportIndex", "id", "properties",
                        "status", "warningCount", "warnings"})) {
      return false;
    }
    RawCharacterSetup record;
    if (!r.get_string(item, "asset", path, record.asset) ||
        !r.get_string(item, "className", path, record.class_name) ||
        !r.get_int(item, "exportIndex", path, record.export_index) ||
        !r.get_string(item, "id", path, record.id) ||
        !r.get_string(item, "status", path, record.status) ||
        !r.get_int(item, "warningCount", path, record.warning_count)) {
      return false;
    }
    const JsonValue* properties = nullptr;
    if (!r.field_obj(item, "properties", path, properties)) {
      return false;
    }
    record.properties_empty = properties->as_object().empty();
    const JsonValue::Array* warnings = nullptr;
    if (!r.field_arr(item, "warnings", path, warnings)) {
      return false;
    }
    for (std::size_t w = 0; w < warnings->size(); ++w) {
      const JsonValue& warning = (*warnings)[w];
      if (!warning.is_string()) {
        return r.fail(path + ".warnings[" + std::to_string(w) + "]", "expected string");
      }
      record.warnings.push_back(warning.as_string());
    }
    if (static_cast<int>(record.warnings.size()) != record.warning_count) {
      return r.fail(path + ".warningCount", "does not match warnings length");
    }
    out.character_setup.push_back(record);
  }

  const JsonValue::Array* characters = nullptr;
  if (!r.field_arr(data, "characters", "data", characters)) {
    return false;
  }
  std::set<std::string> kinds;
  for (std::size_t i = 0; i < characters->size(); ++i) {
    const std::string path = "data.characters[" + std::to_string(i) + "]";
    const JsonValue& item = (*characters)[i];
    std::string kind;
    if (!item.is_object()) {
      return r.fail(path, "expected object");
    }
    if (!r.get_string(item, "kind", path, kind)) {
      return false;
    }
    RawCharacter ch;
    ch.kind = kind;
    if (kind == "fam") {
      if (!r.expect_keys(item, path,
                         {"alcoholMax", "asset", "id", "kind",
                          "levelUpThreshold", "levelUpThresholdOffset"})) {
        return false;
      }
      ch.has_level_up = true;
      if (!r.get_string(item, "asset", path, ch.asset) ||
          !r.get_string(item, "id", path, ch.id) ||
          !r.get_int(item, "alcoholMax", path, ch.alcohol_max) ||
          !r.get_int(item, "levelUpThreshold", path, ch.level_up_threshold)) {
        return false;
      }
      const JsonValue* offset = nullptr;
      if (!r.field_obj(item, "levelUpThresholdOffset", path, offset) ||
          !r.expect_keys(*offset, path + ".levelUpThresholdOffset", {"min", "max"}) ||
          !r.get_int(*offset, "min", path + ".levelUpThresholdOffset",
                     ch.level_up_threshold_min) ||
          !r.get_int(*offset, "max", path + ".levelUpThresholdOffset",
                     ch.level_up_threshold_max)) {
        return false;
      }
    } else if (kind == "player") {
      if (!r.expect_keys(item, path,
                         {"abilitySets", "alcoholMax", "asset", "id", "kind",
                          "inputConfig"})) {
        return false;
      }
      if (!r.get_string(item, "asset", path, ch.asset) ||
          !r.get_string(item, "id", path, ch.id) ||
          !r.get_int(item, "alcoholMax", path, ch.alcohol_max) ||
          !r.get_string(item, "inputConfig", path, ch.input_config)) {
        return false;
      }
      const JsonValue::Array* ability_sets = nullptr;
      if (!r.field_arr(item, "abilitySets", path, ability_sets)) {
        return false;
      }
      for (std::size_t a = 0; a < ability_sets->size(); ++a) {
        if (!(*ability_sets)[a].is_string()) {
          return r.fail(path + ".abilitySets[" + std::to_string(a) + "]",
                        "expected string");
        }
        ch.ability_sets.push_back((*ability_sets)[a].as_string());
      }
    } else {
      return r.fail(path + ".kind", "expected 'fam' or 'player'");
    }
    if (!kinds.insert(kind).second) {
      return r.fail(path + ".kind", "duplicate character kind");
    }
    out.characters.push_back(ch);
  }

  const JsonValue* main = nullptr;
  if (!r.field_obj(data, "mainGameRule", "data", main) ||
      !r.expect_keys(*main, "data.mainGameRule",
                     {"autoSaveToastClass", "checkSkillItem", "drinkDeckPatterns",
                      "drinkTransformRules", "escapeSpecialSouls",
                      "famAnimationChooserTable", "famSkillItemDataAssets",
                      "gameLevelDatas", "hardModifiers", "initialAlcoholMax",
                      "initialUnlockedDrinks", "levelLookSrsOutlineMaterial",
                      "levelRoundBannerClass", "maxSearchAvailableCount", "negaPulse",
                      "playerLevelDataTable", "searchAvailableCountDenominator",
                      "selfDestructTrick", "selfDestructUseCount",
                      "trickCancelButtonClass", "trickCancelButtonOffset"})) {
    return false;
  }
  const std::string mp = "data.mainGameRule";
  if (!r.get_string(*main, "checkSkillItem", mp, out.check_skill_item) ||
      !r.get_string(*main, "selfDestructTrick", mp, out.self_destruct_trick) ||
      !r.get_string(*main, "famAnimationChooserTable", mp,
                    out.fam_animation_chooser_table) ||
      !r.get_string(*main, "levelLookSrsOutlineMaterial", mp,
                    out.level_look_srs_outline_material) ||
      !r.get_string(*main, "negaPulse", mp, out.nega_pulse) ||
      !r.get_string(*main, "playerLevelDataTable", mp,
                    out.player_level_data_table) ||
      !r.get_int(*main, "initialAlcoholMax", mp, out.initial_alcohol_max) ||
      !r.get_int(*main, "maxSearchAvailableCount", mp,
                 out.max_search_available_count) ||
      !r.get_int(*main, "searchAvailableCountDenominator", mp,
                 out.search_available_count_denominator) ||
      !r.get_int(*main, "selfDestructUseCount", mp, out.self_destruct_use_count)) {
    return false;
  }
  const JsonValue* widget = nullptr;
  if (!r.field_obj(*main, "autoSaveToastClass", mp, widget) ||
      !r.widget_ref(*widget, mp + ".autoSaveToastClass",
                    out.auto_save_toast_class)) {
    return false;
  }
  if (!r.field_obj(*main, "levelRoundBannerClass", mp, widget) ||
      !r.widget_ref(*widget, mp + ".levelRoundBannerClass",
                    out.level_round_banner_class)) {
    return false;
  }
  if (!r.field_obj(*main, "trickCancelButtonClass", mp, widget) ||
      !r.widget_ref(*widget, mp + ".trickCancelButtonClass",
                    out.trick_cancel_button_class)) {
    return false;
  }
  const JsonValue* offset = nullptr;
  if (!r.field_obj(*main, "trickCancelButtonOffset", mp, offset) ||
      !r.expect_keys(*offset, mp + ".trickCancelButtonOffset", {"x", "y"}) ||
      !r.get_number(*offset, "x", mp + ".trickCancelButtonOffset",
                    out.trick_cancel_x) ||
      !r.get_number(*offset, "y", mp + ".trickCancelButtonOffset",
                    out.trick_cancel_y)) {
    return false;
  }
  const JsonValue::Array* arr = nullptr;
  if (!r.field_arr(*main, "initialUnlockedDrinks", mp, arr) ||
      !r.string_array(*arr, mp + ".initialUnlockedDrinks",
                      out.initial_unlocked_drinks) ||
      !r.field_arr(*main, "escapeSpecialSouls", mp, arr) ||
      !r.string_array(*arr, mp + ".escapeSpecialSouls",
                      out.escape_special_souls) ||
      !r.field_arr(*main, "famSkillItemDataAssets", mp, arr) ||
      !r.string_array(*arr, mp + ".famSkillItemDataAssets",
                      out.fam_skill_item_data_assets) ||
      !r.field_arr(*main, "gameLevelDatas", mp, arr) ||
      !r.string_array(*arr, mp + ".gameLevelDatas", out.game_level_datas)) {
    return false;
  }

  const JsonValue::Array* patterns = nullptr;
  if (!r.field_arr(*main, "drinkDeckPatterns", mp, patterns)) {
    return false;
  }
  for (std::size_t i = 0; i < patterns->size(); ++i) {
    const std::string path = mp + ".drinkDeckPatterns[" + std::to_string(i) + "]";
    const JsonValue& item = (*patterns)[i];
    if (!r.expect_keys(item, path, {"strongDrinkCount", "weakDrinkCount", "weight"})) {
      return false;
    }
    bar::DeckPatternDef pattern;
    if (!r.get_int(item, "strongDrinkCount", path, pattern.strong_count) ||
        !r.get_int(item, "weakDrinkCount", path, pattern.weak_count) ||
        !r.get_int(item, "weight", path, pattern.weight)) {
      return false;
    }
    out.deck_patterns.push_back(pattern);
  }

  const JsonValue::Array* transforms = nullptr;
  if (!r.field_arr(*main, "drinkTransformRules", mp, transforms)) {
    return false;
  }
  for (std::size_t i = 0; i < transforms->size(); ++i) {
    const std::string path = mp + ".drinkTransformRules[" + std::to_string(i) + "]";
    const JsonValue& item = (*transforms)[i];
    if (!r.expect_keys(item, path,
                       {"rate", "requireTargetUnlocked", "sourceAlcoholType",
                        "sourceDrink", "sourceType", "targetDrink"})) {
      return false;
    }
    RawConfigTransform tr;
    std::string source_type;
    std::string alcohol_type;
    if (!r.get_string(item, "sourceDrink", path, tr.source_drink_asset) ||
        !r.get_string(item, "targetDrink", path, tr.target_drink_asset) ||
        !r.get_int(item, "rate", path, tr.rate) ||
        !r.get_bool(item, "requireTargetUnlocked", path,
                    tr.require_target_unlocked) ||
        !r.get_string(item, "sourceType", path, source_type) ||
        !r.get_string(item, "sourceAlcoholType", path, alcohol_type)) {
      return false;
    }
    if (!parse_transform_source(source_type, tr.source_type)) {
      return r.fail(path + ".sourceType", "unknown transform source type");
    }
    if (!parse_alcohol_type(alcohol_type, tr.source_alcohol_type)) {
      return r.fail(path + ".sourceAlcoholType", "unknown alcohol type");
    }
    out.transform_rules.push_back(tr);
  }

  const JsonValue* hard = nullptr;
  if (!r.field_obj(*main, "hardModifiers", mp, hard) ||
      !r.expect_keys(*hard, mp + ".hardModifiers",
                     {"famAlcoholMaxMultiplier",
                      "famSkillComboWeightMultipliers",
                      "famSkillsIgnoringFamAlcoholCondition"})) {
    return false;
  }
  if (!r.get_number(*hard, "famAlcoholMaxMultiplier", mp + ".hardModifiers",
                    out.hard_modifiers.fam_alcohol_max_multiplier)) {
    return false;
  }
  const JsonValue::Array* combos = nullptr;
  if (!r.field_arr(*hard, "famSkillComboWeightMultipliers", mp + ".hardModifiers",
                   combos)) {
    return false;
  }
  for (std::size_t i = 0; i < combos->size(); ++i) {
    const std::string path =
        mp + ".hardModifiers.famSkillComboWeightMultipliers[" +
        std::to_string(i) + "]";
    const JsonValue& item = (*combos)[i];
    if (!r.expect_keys(item, path, {"multiplier", "skillItem"})) {
      return false;
    }
    RawHardModifiersRefs::Combo combo;
    if (!r.get_number(item, "multiplier", path, combo.multiplier) ||
        !r.get_string(item, "skillItem", path, combo.skill_item)) {
      return false;
    }
    out.hard_modifiers.combos.push_back(combo);
  }
  if (!r.field_arr(*hard, "famSkillsIgnoringFamAlcoholCondition",
                   mp + ".hardModifiers", arr) ||
      !r.string_array(*arr, mp + ".hardModifiers.famSkillsIgnoringFamAlcoholCondition",
                      out.hard_modifiers.ignoring_assets)) {
    return false;
  }

  int decoded = 0;
  int failed = 0;
  int empty_props = 0;
  for (const RawCharacterSetup& rec : out.character_setup) {
    if (rec.status == "ok") {
      ++decoded;
    } else if (rec.status == "root_decode_failed") {
      ++failed;
    }
    if (rec.properties_empty) {
      ++empty_props;
    }
  }
  JsonValue::Object computed;
  computed["characterSetup"] = num(static_cast<int>(out.character_setup.size()));
  computed["characterSetupDecoded"] = num(decoded);
  computed["characterSetupEmptyProperties"] = num(empty_props);
  computed["characterSetupFailed"] = num(failed);
  computed["characters"] = num(static_cast<int>(out.characters.size()));
  computed["drinkDeckPatterns"] = num(static_cast<int>(out.deck_patterns.size()));
  computed["drinkTransformRules"] = num(static_cast<int>(out.transform_rules.size()));
  computed["escapeSpecialSouls"] = num(static_cast<int>(out.escape_special_souls.size()));
  computed["famSkillOrder"] = num(static_cast<int>(out.fam_skill_item_data_assets.size()));
  computed["gameLevels"] = num(static_cast<int>(out.game_level_datas.size()));
  computed["initialUnlockedDrinks"] = num(static_cast<int>(out.initial_unlocked_drinks.size()));
  computed["mainGameRules"] = num(1);
  return verify_counts(r, root, counts_obj(std::move(computed)));
}

bool parse_drinks_data(const Reader& r, const JsonValue& root, const JsonValue& data,
                       RawDrinks& out) {
  if (!r.expect_keys(data, "data", {"drinks"})) {
    return false;
  }
  const JsonValue::Array* drinks = nullptr;
  if (!r.field_arr(data, "drinks", "data", drinks)) {
    return false;
  }
  int prev_id = 0;
  int additional_entries = 0;
  int special_count = 0;
  int special_links = 0;
  int transform_only = 0;
  for (std::size_t i = 0; i < drinks->size(); ++i) {
    const std::string path = "data.drinks[" + std::to_string(i) + "]";
    const JsonValue& item = (*drinks)[i];
    if (!r.expect_keys(item, path,
                       {"additionalSkills", "additionalSpecialSkill", "alcohol",
                        "alcoholFollowsBartender", "asset", "className",
                        "drawOnlyByTransform", "drinkId", "icon", "id",
                        "ignorePerGlassAlcoholEffects", "nameText", "special",
                        "tp"})) {
      return false;
    }
    RawDrink drink;
    std::string class_name;
    std::string icon;
    if (!r.get_string(item, "asset", path, drink.asset) ||
        !r.get_string(item, "id", path, drink.id) ||
        !r.get_string(item, "className", path, class_name) ||
        !r.get_string(item, "icon", path, icon) ||
        !r.get_int(item, "drinkId", path, drink.drink_id) ||
        !r.get_int(item, "alcohol", path, drink.alcohol) ||
        !r.get_bool(item, "drawOnlyByTransform", path, drink.draw_only_by_transform) ||
        !r.get_bool(item, "ignorePerGlassAlcoholEffects", path,
                    drink.ignore_per_glass_alcohol_effects) ||
        !r.get_bool(item, "special", path, drink.is_special) ||
        !r.get_bool(item, "alcoholFollowsBartender", path,
                    drink.alcohol_follows_bartender)) {
      return false;
    }
    bool has_tp = false;
    if (!r.get_nullable_int(item, "tp", path, has_tp, drink.tp)) {
      return false;
    }
    if (!has_tp) {
      drink.tp = 0;
    }
    const JsonValue* name_text = nullptr;
    if (!r.field_obj(item, "nameText", path, name_text) ||
        !r.loc_ref(*name_text, path + ".nameText", drink.name_text)) {
      return false;
    }
    if (class_name != "BCS_DrinkDataAsset") {
      return r.fail(path + ".className", "expected BCS_DrinkDataAsset");
    }
    int suffix = 0;
    if (!asset_suffix_id(drink.asset, suffix) || suffix != drink.drink_id) {
      return r.fail(path + ".asset", "asset suffix does not match drinkId");
    }
    if (drink.id != basename_of(drink.asset)) {
      return r.fail(path + ".id", "id does not match asset basename");
    }
    if (i > 0 && drink.drink_id <= prev_id) {
      return r.fail(path + ".drinkId", "drinkId must be strictly ascending");
    }
    prev_id = drink.drink_id;
    drink.name_key = drink.name_text.key;

    const JsonValue::Array* skills = nullptr;
    if (!r.field_arr(item, "additionalSkills", path, skills)) {
      return false;
    }
    for (std::size_t s = 0; s < skills->size(); ++s) {
      const std::string spath = path + ".additionalSkills[" + std::to_string(s) + "]";
      const JsonValue& sentry = (*skills)[s];
      if (!r.expect_keys(sentry, spath, {"skill", "weight"})) {
        return false;
      }
      std::string skill_ref;
      int weight = 0;
      if (!r.get_string(sentry, "skill", spath, skill_ref) ||
          !r.get_int(sentry, "weight", spath, weight)) {
        return false;
      }
      int skill_id = 0;
      if (!asset_suffix_id(skill_ref, skill_id)) {
        return r.fail(spath + ".skill", "cannot parse skill item id");
      }
      drink.additional_skills.emplace_back(skill_id, weight);
      ++additional_entries;
    }
    bool has_special_skill = false;
    std::string special_skill;
    if (!r.get_nullable_string(item, "additionalSpecialSkill", path,
                               has_special_skill, special_skill)) {
      return false;
    }
    if (has_special_skill) {
      int skill_id = 0;
      if (!asset_suffix_id(special_skill, skill_id)) {
        return r.fail(path + ".additionalSpecialSkill", "cannot parse skill item id");
      }
      drink.additional_special_skill = skill_id;
      ++special_links;
    }
    if (drink.is_special) ++special_count;
    if (drink.draw_only_by_transform) ++transform_only;
    out.drinks.push_back(drink);
  }
  JsonValue::Object computed;
  computed["additionalSkillEntries"] = num(additional_entries);
  computed["drinks"] = num(static_cast<int>(out.drinks.size()));
  computed["specialDrinks"] = num(special_count);
  computed["specialSkillLinks"] = num(special_links);
  computed["transformOnlyDrinks"] = num(transform_only);
  return verify_counts(r, root, counts_obj(std::move(computed)));
}

bool parse_template_index(const std::string& asset, int& out) {
  const std::string name = basename_of(asset);
  const std::size_t pos = name.find("Template");
  if (pos == std::string::npos || pos + 8 >= name.size()) {
    return false;
  }
  const std::string digits = name.substr(pos + 8);
  if (digits.empty()) {
    return false;
  }
  int value = 0;
  for (char ch : digits) {
    if (ch < '0' || ch > '9') {
      return false;
    }
    value = value * 10 + (ch - '0');
    if (value > 10000) {
      return false;
    }
  }
  out = value;
  return true;
}

bool parse_decks_data(const Reader& r, const JsonValue& root, const JsonValue& data,
                      RawDecks& out) {
  if (!r.expect_keys(data, "data",
                     {"initialUnlockedDrinks", "patterns", "templates"})) {
    return false;
  }
  const JsonValue::Array* arr = nullptr;
  if (!r.field_arr(data, "initialUnlockedDrinks", "data", arr) ||
      !r.string_array(*arr, "data.initialUnlockedDrinks",
                      out.initial_unlocked_drinks)) {
    return false;
  }
  const JsonValue::Array* patterns = nullptr;
  if (!r.field_arr(data, "patterns", "data", patterns)) {
    return false;
  }
  for (std::size_t i = 0; i < patterns->size(); ++i) {
    const std::string path = "data.patterns[" + std::to_string(i) + "]";
    const JsonValue& item = (*patterns)[i];
    if (!r.expect_keys(item, path, {"strongDrinkCount", "weakDrinkCount", "weight"})) {
      return false;
    }
    bar::DeckPatternDef pattern;
    if (!r.get_int(item, "strongDrinkCount", path, pattern.strong_count) ||
        !r.get_int(item, "weakDrinkCount", path, pattern.weak_count) ||
        !r.get_int(item, "weight", path, pattern.weight)) {
      return false;
    }
    out.patterns.push_back(pattern);
  }
  const JsonValue::Array* templates = nullptr;
  if (!r.field_arr(data, "templates", "data", templates)) {
    return false;
  }
  int omitted_templates = 0;
  int prev_index = -1;
  for (std::size_t i = 0; i < templates->size(); ++i) {
    const std::string path = "data.templates[" + std::to_string(i) + "]";
    const JsonValue& item = (*templates)[i];
    if (!r.expect_keys(item, path,
                       {"asset", "className", "id", "omittedFields", "rate",
                        "strongDrinkCount", "weakDrinkCount"})) {
      return false;
    }
    std::string asset;
    std::string class_name;
    std::string id;
    std::vector<std::string> omitted;
    if (!r.get_string(item, "asset", path, asset) ||
        !r.get_string(item, "className", path, class_name) ||
        !r.get_string(item, "id", path, id)) {
      return false;
    }
    const JsonValue::Array* omitted_value = nullptr;
    if (!r.field_arr(item, "omittedFields", path, omitted_value) ||
        !r.string_array(*omitted_value, path + ".omittedFields", omitted)) {
      return false;
    }
    bool has_rate = false;
    int rate = 0;
    if (!r.get_nullable_int(item, "rate", path, has_rate, rate)) {
      return false;
    }
    int strong = 0;
    bool has_weak = false;
    int weak = 0;
    if (!r.get_int(item, "strongDrinkCount", path, strong) ||
        !r.get_nullable_int(item, "weakDrinkCount", path, has_weak, weak)) {
      return false;
    }
    if (class_name != "BCS_DrinkDeckTemplateDataAsset") {
      return r.fail(path + ".className", "expected BCS_DrinkDeckTemplateDataAsset");
    }
    if (id != basename_of(asset)) {
      return r.fail(path + ".id", "id does not match asset basename");
    }
    int index = 0;
    if (!parse_template_index(asset, index)) {
      return r.fail(path + ".asset", "cannot parse DA_DeckTemplateNN index");
    }
    if (index <= prev_index) {
      return r.fail(path, "deck template index must be strictly ascending");
    }
    prev_index = index;
    bool omit_rate = false;
    bool omit_weak = false;
    int last_order = -1;
    for (const std::string& field : omitted) {
      int order = -1;
      if (field == "Rate") {
        if (omit_rate) return r.fail(path + ".omittedFields", "duplicate Rate");
        omit_rate = true;
        order = 0;
      } else if (field == "WeakDrinkCount") {
        if (omit_weak) {
          return r.fail(path + ".omittedFields", "duplicate WeakDrinkCount");
        }
        omit_weak = true;
        order = 1;
      } else {
        return r.fail(path + ".omittedFields", "unsupported omitted field '" +
                                                    field + "'");
      }
      if (order <= last_order) {
        return r.fail(path + ".omittedFields", "omittedFields must be canonical order");
      }
      last_order = order;
    }
    if (omit_rate != !has_rate) {
      return r.fail(path + ".rate", "rate nullability does not match omittedFields");
    }
    if (omit_weak != !has_weak) {
      return r.fail(path + ".weakDrinkCount",
                    "weakDrinkCount nullability does not match omittedFields");
    }
    bar::DeckTemplateDef tpl;
    tpl.template_index = index;
    tpl.rate = has_rate ? rate : 0;
    tpl.strong_count = strong;
    tpl.weak_count = has_weak ? weak : 0;
    out.templates.push_back(tpl);
    if (!omitted.empty()) ++omitted_templates;
  }
  JsonValue::Object computed;
  computed["deckPatterns"] = num(static_cast<int>(out.patterns.size()));
  computed["deckTemplates"] = num(static_cast<int>(out.templates.size()));
  computed["deckTemplatesWithOmittedFields"] = num(omitted_templates);
  computed["initialUnlockedDrinks"] = num(static_cast<int>(out.initial_unlocked_drinks.size()));
  return verify_counts(r, root, counts_obj(std::move(computed)));
}

} // namespace

bool parse_bar_rules_file(const std::string& data_dir, SourceDigests& sources,
                          RawBarRules& out, std::string* error) {
  JsonValue root;
  const JsonValue* data_ptr = nullptr;
  if (!open_dataset(data_dir, "bar_rules", "dgps4.gameplay.bar_rules/1", sources,
                    root, data_ptr, error)) {
    return false;
  }
  Reader r{"bar_rules.json", error};
  return parse_bar_rules_data(r, root, *data_ptr, out);
}

bool parse_config_file(const std::string& data_dir, SourceDigests& sources,
                       RawConfig& out, std::string* error) {
  JsonValue root;
  const JsonValue* data_ptr = nullptr;
  if (!open_dataset(data_dir, "config", "dgps4.gameplay.config/1", sources, root,
                    data_ptr, error)) {
    return false;
  }
  Reader r{"config.json", error};
  return parse_config_data(r, root, *data_ptr, out);
}

bool parse_drinks_file(const std::string& data_dir, SourceDigests& sources,
                       RawDrinks& out, std::string* error) {
  JsonValue root;
  const JsonValue* data_ptr = nullptr;
  if (!open_dataset(data_dir, "drinks", "dgps4.gameplay.drinks/1", sources, root,
                    data_ptr, error)) {
    return false;
  }
  Reader r{"drinks.json", error};
  return parse_drinks_data(r, root, *data_ptr, out);
}

bool parse_decks_file(const std::string& data_dir, SourceDigests& sources,
                      RawDecks& out, std::string* error) {
  JsonValue root;
  const JsonValue* data_ptr = nullptr;
  if (!open_dataset(data_dir, "decks", "dgps4.gameplay.decks/1", sources, root,
                    data_ptr, error)) {
    return false;
  }
  Reader r{"decks.json", error};
  return parse_decks_data(r, root, *data_ptr, out);
}

} // namespace dg::gameplay::bar_runtime::internal
