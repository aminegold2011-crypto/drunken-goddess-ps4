#include "gameplay/bar_runtime_parse_util.h"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <set>
#include <utility>

namespace dg::gameplay::bar_runtime::internal {

namespace {

using data::JsonValue;

JsonValue num(int value) {
  return JsonValue::make_number(static_cast<double>(value));
}
JsonValue counts_obj(JsonValue::Object fields) {
  return JsonValue::make_object(std::move(fields));
}
std::string basename_of(const std::string& path) {
  const std::size_t slash = path.find_last_of('/');
  return slash == std::string::npos ? path : path.substr(slash + 1);
}

bool parse_hard_modifier_refs(const Reader& r, const JsonValue& hard,
                              const std::string& path,
                              RawHardModifiersRefs& out) {
  if (!r.expect_keys(hard, path,
                     {"famAlcoholMaxMultiplier",
                      "famSkillComboWeightMultipliers",
                      "famSkillsIgnoringFamAlcoholCondition"})) {
    return false;
  }
  if (!r.get_number(hard, "famAlcoholMaxMultiplier", path,
                    out.fam_alcohol_max_multiplier)) {
    return false;
  }
  const JsonValue::Array* combos = nullptr;
  if (!r.field_arr(hard, "famSkillComboWeightMultipliers", path, combos)) {
    return false;
  }
  for (std::size_t i = 0; i < combos->size(); ++i) {
    const std::string cpath =
        path + ".famSkillComboWeightMultipliers[" + std::to_string(i) + "]";
    const JsonValue& item = (*combos)[i];
    if (!r.expect_keys(item, cpath, {"multiplier", "skillItem"})) {
      return false;
    }
    RawHardModifiersRefs::Combo combo;
    if (!r.get_number(item, "multiplier", cpath, combo.multiplier) ||
        !r.get_string(item, "skillItem", cpath, combo.skill_item)) {
      return false;
    }
    if (combo.skill_item.empty()) {
      return r.fail(cpath + ".skillItem", "empty skill item reference");
    }
    out.combos.push_back(combo);
  }
  const JsonValue::Array* ignoring = nullptr;
  if (!r.field_arr(hard, "famSkillsIgnoringFamAlcoholCondition", path,
                   ignoring) ||
      !r.string_array(*ignoring, path + ".famSkillsIgnoringFamAlcoholCondition",
                      out.ignoring_assets)) {
    return false;
  }
  for (const std::string& asset : out.ignoring_assets) {
    if (asset.empty()) {
      return r.fail(path + ".famSkillsIgnoringFamAlcoholCondition",
                    "empty skill item reference");
    }
  }
  return true;
}

bool parse_fam_rules_data(const Reader& r, const JsonValue& root,
                          const JsonValue& data, RawFamRules& out) {
  if (!r.expect_keys(data, "data",
                     {"hardModifiers", "skillDeck", "skillOrder", "skills",
                      "trickCutIn"})) {
    return false;
  }
  const JsonValue* hard = nullptr;
  if (!r.field_obj(data, "hardModifiers", "data", hard) ||
      !parse_hard_modifier_refs(r, *hard, "data.hardModifiers",
                                out.hard_modifiers)) {
    return false;
  }
  const JsonValue::Array* order = nullptr;
  if (!r.field_arr(data, "skillOrder", "data", order) ||
      !r.string_array(*order, "data.skillOrder", out.skill_order)) {
    return false;
  }
  if (out.skill_order.empty()) {
    return r.fail("data.skillOrder", "skillOrder must be non-empty");
  }
  std::set<std::string> order_seen;
  for (const std::string& asset : out.skill_order) {
    if (asset.empty() || !order_seen.insert(asset).second) {
      return r.fail("data.skillOrder", "duplicate or empty skill order asset");
    }
  }

  const JsonValue::Array* skills = nullptr;
  if (!r.field_arr(data, "skills", "data", skills)) {
    return false;
  }
  int disabled = 0;
  int enabled = 0;
  int prev_id = -1;
  for (std::size_t i = 0; i < skills->size(); ++i) {
    const std::string path = "data.skills[" + std::to_string(i) + "]";
    const JsonValue& item = (*skills)[i];
    if (!r.expect_keys(item, path,
                       {"asset", "className", "cutInCategory", "enabled",
                        "icon", "id", "itemName", "requiredFamAlcoholPercent",
                        "requiredUnlockedDrinks",
                        "requiredUnlockedSpecialDrinkCount", "skillItemId",
                        "skills"})) {
      return false;
    }
    RawFamRule rule;
    std::string class_name;
    std::string id;
    std::string icon;
    bool has_cat = false;
    std::string cut_in;
    const JsonValue* item_name = nullptr;
    bool has_pct = false;
    int pct = 0;
    bool has_unlocked = false;
    std::vector<std::string> unlocked_assets;
    bool has_special_count = false;
    int special_count = 0;
    if (!r.get_string(item, "asset", path, rule.asset) ||
        !r.get_string(item, "className", path, class_name) ||
        !r.get_string(item, "id", path, rule.id) ||
        !r.get_string(item, "icon", path, icon) ||
        !r.get_bool(item, "enabled", path, rule.enabled) ||
        !r.get_int(item, "skillItemId", path, rule.rule_id) ||
        !r.get_nullable_string(item, "cutInCategory", path, has_cat,
                               cut_in) ||
        !r.field_obj(item, "itemName", path, item_name)) {
      return false;
    }
    LocRef item_name_ref;
    if (!r.loc_ref(*item_name, path + ".itemName", item_name_ref)) {
      return false;
    }
    rule.name_key = item_name_ref.key;
    if (has_cat) {
      if (!parse_cut_in_category(cut_in, rule.cut_in_category)) {
        return r.fail(path + ".cutInCategory",
                      "unknown cut-in category '" + cut_in + "'");
      }
    } else {
      rule.cut_in_category = bar::CutInCategory::None;
    }
    if (!r.get_nullable_int(item, "requiredFamAlcoholPercent", path, has_pct,
                            pct) ||
        !r.get_nullable_string_array(item, "requiredUnlockedDrinks", path,
                                     has_unlocked, unlocked_assets) ||
        !r.get_nullable_int(item, "requiredUnlockedSpecialDrinkCount", path,
                            has_special_count, special_count)) {
      return false;
    }
    rule.has_required_fam_alcohol_percent = has_pct;
    rule.required_fam_alcohol_percent = has_pct ? pct : 0;
    rule.required_unlocked_special_drink_count =
        has_special_count ? special_count : 0;
    if (has_unlocked) {
      for (const std::string& asset : unlocked_assets) {
        int drink_id = 0;
        if (!asset_suffix_id(asset, drink_id)) {
          return r.fail(path + ".requiredUnlockedDrinks",
                        "cannot parse drink id from '" + asset + "'");
        }
        rule.required_unlocked_drinks.push_back(drink_id);
      }
      std::sort(rule.required_unlocked_drinks.begin(),
                rule.required_unlocked_drinks.end());
    }
    if (class_name != "BCS_FamSkillItemDataAsset") {
      return r.fail(path + ".className", "expected BCS_FamSkillItemDataAsset");
    }
    if (rule.id != basename_of(rule.asset)) {
      return r.fail(path + ".id", "id does not match asset basename");
    }
    int suffix = 0;
    if (!asset_suffix_id(rule.asset, suffix) || suffix != rule.rule_id) {
      return r.fail(path + ".asset", "asset suffix does not match skillItemId");
    }
    char expected_id[64];
    std::snprintf(expected_id, sizeof(expected_id), "DA_FamSkillItem_%04d",
                  rule.rule_id);
    if (rule.id != expected_id) {
      return r.fail(path + ".id", "unexpected Fam rule asset id naming");
    }
    if (rule.rule_id <= prev_id) {
      return r.fail(path + ".skillItemId",
                    "Fam rule ids must be strictly ascending");
    }
    prev_id = rule.rule_id;

    const JsonValue::Array* subskills = nullptr;
    if (!r.field_arr(item, "skills", path, subskills)) {
      return false;
    }
    if (subskills->size() != 1) {
      return r.fail(path + ".skills",
                    "Fam rule must have exactly one skill entry");
    }
    RawSkillSubSkill sub;
    if (!parse_skill_subskill(r, (*subskills)[0], path + ".skills[0]", true,
                              sub, &rule.abilities)) {
      return false;
    }
    if (sub.ranks.size() != 1) {
      return r.fail(path + ".skills[0].ranks",
                    "Fam rule skill must have exactly one rank");
    }
    rule.description_key = sub.ranks[0].description_key;
    if (rule.description_key.empty()) {
      return r.fail(path + ".skills[0].ranks[0].description",
                    "empty Fam rule description key");
    }
    if (rule.enabled) {
      ++enabled;
    } else {
      ++disabled;
    }
    out.skills.push_back(std::move(rule));
  }

  const JsonValue* cutin = nullptr;
  if (!r.field_obj(data, "trickCutIn", "data", cutin) ||
      !r.expect_keys(*cutin, "data.trickCutIn",
                     {"asset", "className", "flipbooks", "id"})) {
    return false;
  }
  std::string cutin_asset;
  std::string cutin_class;
  std::string cutin_id;
  if (!r.get_string(*cutin, "asset", "data.trickCutIn", cutin_asset) ||
      !r.get_string(*cutin, "className", "data.trickCutIn", cutin_class) ||
      !r.get_string(*cutin, "id", "data.trickCutIn", cutin_id)) {
    return false;
  }
  if (cutin_class != "BCS_FamTrickCutInDataAsset") {
    return r.fail("data.trickCutIn.className",
                  "expected BCS_FamTrickCutInDataAsset");
  }
  if (cutin_id != basename_of(cutin_asset)) {
    return r.fail("data.trickCutIn.id", "id does not match asset basename");
  }
  const JsonValue::Array* flipbooks = nullptr;
  if (!r.field_arr(*cutin, "flipbooks", "data.trickCutIn", flipbooks)) {
    return false;
  }
  const std::set<std::string> kCutInKeys = {
      "EBCS_FamTrickCutIn::Bottle",     "EBCS_FamTrickCutIn::BottleBottle",
      "EBCS_FamTrickCutIn::BottleCard", "EBCS_FamTrickCutIn::BottleRule",
      "EBCS_FamTrickCutIn::Card",       "EBCS_FamTrickCutIn::CardCard",
      "EBCS_FamTrickCutIn::Rule",       "EBCS_FamTrickCutIn::RuleCard",
      "EBCS_FamTrickCutIn::RuleRule"};
  std::set<std::string> seen_keys;
  for (std::size_t i = 0; i < flipbooks->size(); ++i) {
    const std::string path =
        "data.trickCutIn.flipbooks[" + std::to_string(i) + "]";
    const JsonValue& item = (*flipbooks)[i];
    if (!r.expect_keys(item, path, {"asset", "key"})) {
      return false;
    }
    std::string asset;
    std::string key;
    if (!r.get_string(item, "asset", path, asset) ||
        !r.get_string(item, "key", path, key)) {
      return false;
    }
    if (asset.empty() || kCutInKeys.find(key) == kCutInKeys.end()) {
      return r.fail(path, "invalid flipbook asset/key");
    }
    if (!seen_keys.insert(key).second) {
      return r.fail(path + ".key", "duplicate flipbook key");
    }
  }

  const JsonValue* deck = nullptr;
  if (!r.field_obj(data, "skillDeck", "data", deck) ||
      !r.expect_keys(*deck, "data.skillDeck",
                     {"asset", "className", "id", "items"})) {
    return false;
  }
  std::string deck_asset;
  std::string deck_class;
  std::string deck_id;
  if (!r.get_string(*deck, "asset", "data.skillDeck", deck_asset) ||
      !r.get_string(*deck, "className", "data.skillDeck", deck_class) ||
      !r.get_string(*deck, "id", "data.skillDeck", deck_id)) {
    return false;
  }
  if (deck_class != "BCS_SkillItemDeckDataAsset") {
    return r.fail("data.skillDeck.className",
                  "expected BCS_SkillItemDeckDataAsset");
  }
  if (deck_id != basename_of(deck_asset)) {
    return r.fail("data.skillDeck.id", "id does not match asset basename");
  }
  const JsonValue::Array* deck_items = nullptr;
  if (!r.field_arr(*deck, "items", "data.skillDeck", deck_items)) {
    return false;
  }
  int filled = 0;
  for (std::size_t i = 0; i < deck_items->size(); ++i) {
    const std::string path =
        "data.skillDeck.items[" + std::to_string(i) + "]";
    const JsonValue& item = (*deck_items)[i];
    if (!r.expect_keys(item, path, {"needRoundCount", "skillItem"})) {
      return false;
    }
    int need_rounds = 0;
    bool has_skill = false;
    std::string skill;
    if (!r.get_int(item, "needRoundCount", path, need_rounds) ||
        !r.get_nullable_string(item, "skillItem", path, has_skill, skill)) {
      return false;
    }
    if (has_skill) {
      int skill_id = 0;
      if (skill.empty() || !asset_suffix_id(skill, skill_id)) {
        return r.fail(path + ".skillItem", "cannot parse skill item id");
      }
      ++filled;
    }
  }

  JsonValue::Object computed;
  computed["disabledFamSkills"] = num(disabled);
  computed["enabledFamSkills"] = num(enabled);
  computed["famSkillOrderEntries"] = num(static_cast<int>(out.skill_order.size()));
  computed["famSkills"] = num(static_cast<int>(out.skills.size()));
  computed["skillDeckFilledItems"] = num(filled);
  computed["skillDeckItems"] = num(static_cast<int>(deck_items->size()));
  computed["trickCutInFlipbooks"] = num(static_cast<int>(flipbooks->size()));
  return verify_counts(r, root, counts_obj(std::move(computed)));
}

bool parse_character_record(const Reader& r, const JsonValue& item,
                            const std::string& path, const std::string& expected_kind,
                            RawCharacter& out) {
  out = RawCharacter{};
  std::string kind;
  if (!r.get_string(item, "kind", path, kind)) {
    return false;
  }
  if (kind != expected_kind) {
    return r.fail(path + ".kind",
                  "expected character kind '" + expected_kind + "'");
  }
  out.kind = kind;
  if (kind == "fam") {
    if (!r.expect_keys(item, path,
                       {"alcoholMax", "asset", "id", "kind",
                        "levelUpThreshold", "levelUpThresholdOffset"})) {
      return false;
    }
    out.has_level_up = true;
    if (!r.get_string(item, "asset", path, out.asset) ||
        !r.get_string(item, "id", path, out.id) ||
        !r.get_int(item, "alcoholMax", path, out.alcohol_max) ||
        !r.get_int(item, "levelUpThreshold", path, out.level_up_threshold)) {
      return false;
    }
    const JsonValue* offset = nullptr;
    if (!r.field_obj(item, "levelUpThresholdOffset", path, offset) ||
        !r.expect_keys(*offset, path + ".levelUpThresholdOffset",
                       {"min", "max"}) ||
        !r.get_int(*offset, "min", path + ".levelUpThresholdOffset",
                   out.level_up_threshold_min) ||
        !r.get_int(*offset, "max", path + ".levelUpThresholdOffset",
                   out.level_up_threshold_max)) {
      return false;
    }
  } else if (kind == "player") {
    if (!r.expect_keys(item, path,
                       {"abilitySets", "alcoholMax", "asset", "id", "kind",
                        "inputConfig"})) {
      return false;
    }
    if (!r.get_string(item, "asset", path, out.asset) ||
        !r.get_string(item, "id", path, out.id) ||
        !r.get_int(item, "alcoholMax", path, out.alcohol_max) ||
        !r.get_string(item, "inputConfig", path, out.input_config)) {
      return false;
    }
    const JsonValue::Array* ability_sets = nullptr;
    if (!r.field_arr(item, "abilitySets", path, ability_sets) ||
        !r.string_array(*ability_sets, path + ".abilitySets",
                        out.ability_sets)) {
      return false;
    }
  } else {
    return r.fail(path + ".kind", "unknown character kind");
  }
  if (out.id.empty() || out.asset.empty() ||
      out.id != basename_of(out.asset)) {
    return r.fail(path, "character id must match asset basename");
  }
  return true;
}

bool parse_scoring_data(const Reader& r, const JsonValue& root,
                        const JsonValue& data, RawScoring& out) {
  if (!r.expect_keys(data, "data",
                     {"characters", "difficulty", "playerLevelTable",
                      "ruleBindings"})) {
    return false;
  }
  const JsonValue* characters = nullptr;
  if (!r.field_obj(data, "characters", "data", characters) ||
      !r.expect_keys(*characters, "data.characters", {"fam", "player"})) {
    return false;
  }
  RawCharacter fam;
  RawCharacter player;
  const JsonValue* fam_value = nullptr;
  const JsonValue* player_value = nullptr;
  if (!r.field_obj(*characters, "fam", "data.characters", fam_value) ||
      !parse_character_record(r, *fam_value, "data.characters.fam", "fam",
                              fam) ||
      !r.field_obj(*characters, "player", "data.characters", player_value) ||
      !parse_character_record(r, *player_value, "data.characters.player",
                              "player", player)) {
    return false;
  }
  out.characters.push_back(std::move(fam));
  out.characters.push_back(std::move(player));

  const JsonValue* difficulty = nullptr;
  if (!r.field_obj(data, "difficulty", "data", difficulty) ||
      !r.expect_keys(*difficulty, "data.difficulty",
                     {"levelCount", "maxLevel", "maxXpToLevelHard",
                      "maxXpToLevelNormal", "minLevel", "totalXpToLevelHard",
                      "totalXpToLevelNormal"})) {
    return false;
  }
  int level_count = 0;
  int max_level = 0;
  int max_xp_hard = 0;
  int max_xp_normal = 0;
  int min_level = 0;
  int total_xp_hard = 0;
  int total_xp_normal = 0;
  if (!r.get_int(*difficulty, "levelCount", "data.difficulty", level_count) ||
      !r.get_int(*difficulty, "maxLevel", "data.difficulty", max_level) ||
      !r.get_int(*difficulty, "maxXpToLevelHard", "data.difficulty",
                 max_xp_hard) ||
      !r.get_int(*difficulty, "maxXpToLevelNormal", "data.difficulty",
                 max_xp_normal) ||
      !r.get_int(*difficulty, "minLevel", "data.difficulty", min_level) ||
      !r.get_int(*difficulty, "totalXpToLevelHard", "data.difficulty",
                 total_xp_hard) ||
      !r.get_int(*difficulty, "totalXpToLevelNormal", "data.difficulty",
                 total_xp_normal)) {
    return false;
  }

  const JsonValue* table = nullptr;
  if (!r.field_obj(data, "playerLevelTable", "data", table) ||
      !r.expect_keys(*table, "data.playerLevelTable",
                     {"asset", "className", "exportIndex", "id", "rowCount",
                      "rowStruct", "rows"})) {
    return false;
  }
  std::string table_asset;
  std::string table_class;
  std::string table_id;
  std::string row_struct;
  int export_index = 0;
  int row_count = 0;
  if (!r.get_string(*table, "asset", "data.playerLevelTable", table_asset) ||
      !r.get_string(*table, "className", "data.playerLevelTable",
                    table_class) ||
      !r.get_string(*table, "id", "data.playerLevelTable", table_id) ||
      !r.get_string(*table, "rowStruct", "data.playerLevelTable",
                    row_struct) ||
      !r.get_int(*table, "exportIndex", "data.playerLevelTable",
                 export_index) ||
      !r.get_int(*table, "rowCount", "data.playerLevelTable", row_count)) {
    return false;
  }
  if (table_class != "DataTable" ||
      row_struct != "BCS_PlayerLevelTableRow") {
    return r.fail("data.playerLevelTable",
                  "expected DataTable with rowStruct BCS_PlayerLevelTableRow");
  }
  if (table_asset.empty() || table_id != basename_of(table_asset)) {
    return r.fail("data.playerLevelTable.id",
                  "id does not match asset basename");
  }
  (void)export_index;
  const JsonValue::Array* rows = nullptr;
  if (!r.field_arr(*table, "rows", "data.playerLevelTable", rows)) {
    return false;
  }
  if (row_count != static_cast<int>(rows->size())) {
    return r.fail("data.playerLevelTable.rowCount",
                  "rowCount does not match rows length");
  }
  int computed_max_normal = 0;
  int computed_max_hard = 0;
  int computed_total_normal = 0;
  int computed_total_hard = 0;
  for (std::size_t i = 0; i < rows->size(); ++i) {
    const std::string path =
        "data.playerLevelTable.rows[" + std::to_string(i) + "]";
    const JsonValue& item = (*rows)[i];
    if (!r.expect_keys(item, path,
                       {"alcoholMax", "handLimit", "level", "lp",
                        "soulCapacity", "soulVariety", "trickCount",
                        "xpToThisLevel", "xpToThisLevelHard"})) {
      return false;
    }
    bar::LevelRowDef row;
    if (!r.get_int(item, "level", path, row.level) ||
        !r.get_int(item, "xpToThisLevel", path, row.xp_to_this_level) ||
        !r.get_int(item, "xpToThisLevelHard", path,
                   row.xp_to_this_level_hard) ||
        !r.get_int(item, "alcoholMax", path, row.alcohol_max) ||
        !r.get_int(item, "trickCount", path, row.trick_count) ||
        !r.get_int(item, "handLimit", path, row.hand_limit) ||
        !r.get_int(item, "lp", path, row.lp) ||
        !r.get_int(item, "soulCapacity", path, row.soul_capacity) ||
        !r.get_int(item, "soulVariety", path, row.soul_variety)) {
      return false;
    }
    if (row.level != static_cast<int>(i) + 1) {
      return r.fail(path + ".level",
                    "level rows must be sequential starting at 1");
    }
    computed_max_normal = std::max(computed_max_normal, row.xp_to_this_level);
    computed_max_hard =
        std::max(computed_max_hard, row.xp_to_this_level_hard);
    computed_total_normal += row.xp_to_this_level;
    computed_total_hard += row.xp_to_this_level_hard;
    out.level_table.push_back(row);
  }
  if (out.level_table.empty()) {
    return r.fail("data.playerLevelTable.rows", "level table must be non-empty");
  }
  const int computed_min = out.level_table.front().level;
  const int computed_max = out.level_table.back().level;
  if (level_count != static_cast<int>(out.level_table.size()) ||
      min_level != computed_min || max_level != computed_max ||
      max_xp_normal != computed_max_normal ||
      max_xp_hard != computed_max_hard ||
      total_xp_normal != computed_total_normal ||
      total_xp_hard != computed_total_hard) {
    return r.fail("data.difficulty",
                  "difficulty summary does not match playerLevelTable rows");
  }
  out.table_asset = table_asset;

  const JsonValue* bindings = nullptr;
  if (!r.field_obj(data, "ruleBindings", "data", bindings) ||
      !r.expect_keys(*bindings, "data.ruleBindings",
                     {"initialAlcoholMax", "playerLevelDataTable"})) {
    return false;
  }
  if (!r.get_int(*bindings, "initialAlcoholMax", "data.ruleBindings",
                 out.initial_alcohol_max) ||
      !r.get_string(*bindings, "playerLevelDataTable", "data.ruleBindings",
                    out.player_level_data_table)) {
    return false;
  }
  if (out.player_level_data_table != table_asset) {
    return r.fail("data.ruleBindings.playerLevelDataTable",
                  "binding does not match playerLevelTable asset");
  }

  JsonValue::Object computed;
  computed["characters"] = num(static_cast<int>(out.characters.size()));
  computed["maxLevel"] = num(computed_max);
  computed["minLevel"] = num(computed_min);
  computed["playerLevelRows"] = num(static_cast<int>(out.level_table.size()));
  computed["totalXpToLevelHard"] = num(computed_total_hard);
  computed["totalXpToLevelNormal"] = num(computed_total_normal);
  return verify_counts(r, root, counts_obj(std::move(computed)));
}

bool parse_search_mode_data(const Reader& r, const JsonValue& root,
                            const JsonValue& data, RawSearchMode& out) {
  if (!r.expect_keys(data, "data",
                     {"interactPoints", "keyItems", "searchParams",
                      "searchScripts"})) {
    return false;
  }

  const JsonValue::Array* scripts = nullptr;
  if (!r.field_arr(data, "searchScripts", "data", scripts)) {
    return false;
  }
  std::set<std::string> script_assets;
  std::string prev_script;
  int total_commands = 0;
  int total_objects = 0;
  int total_warnings = 0;
  for (std::size_t i = 0; i < scripts->size(); ++i) {
    const std::string path =
        "data.searchScripts[" + std::to_string(i) + "]";
    const JsonValue& item = (*scripts)[i];
    if (!r.expect_keys(item, path,
                       {"asset", "assetRefCount", "className", "commandCount",
                        "name", "objectCount", "textRefCount",
                        "warningCount"})) {
      return false;
    }
    std::string asset;
    std::string class_name;
    std::string name;
    int asset_refs = 0;
    int commands = 0;
    int objects = 0;
    int text_refs = 0;
    int warnings = 0;
    if (!r.get_string(item, "asset", path, asset) ||
        !r.get_string(item, "className", path, class_name) ||
        !r.get_string(item, "name", path, name) ||
        !r.get_int(item, "assetRefCount", path, asset_refs) ||
        !r.get_int(item, "commandCount", path, commands) ||
        !r.get_int(item, "objectCount", path, objects) ||
        !r.get_int(item, "textRefCount", path, text_refs) ||
        !r.get_int(item, "warningCount", path, warnings)) {
      return false;
    }
    if (class_name != "CBS_ScriptAsset") {
      return r.fail(path + ".className", "expected CBS_ScriptAsset");
    }
    if (asset.empty() || name != basename_of(asset)) {
      return r.fail(path + ".name", "name does not match asset basename");
    }
    if (asset <= prev_script || !script_assets.insert(asset).second) {
      return r.fail(path + ".asset",
                    "searchScripts must be sorted by unique asset path");
    }
    prev_script = asset;
    if (asset_refs < 0 || commands < 0 || objects < 0 || text_refs < 0 ||
        warnings < 0) {
      return r.fail(path, "script counters must be non-negative");
    }
    total_commands += commands;
    total_objects += objects;
    total_warnings += warnings;
  }

  const JsonValue::Array* points = nullptr;
  if (!r.field_arr(data, "interactPoints", "data", points)) {
    return false;
  }
  int enabled_points = 0;
  int disabled_points = 0;
  std::set<std::string> spot_ids;
  for (std::size_t i = 0; i < points->size(); ++i) {
    const std::string path =
        "data.interactPoints[" + std::to_string(i) + "]";
    const JsonValue& item = (*points)[i];
    if (!r.expect_keys(item, path,
                       {"appearOn", "asset", "className", "enabled",
                        "hiddenPaintingMaterial",
                        "hiddenPaintingSourceMaterials", "id", "script",
                        "spotId"})) {
      return false;
    }
    std::string asset;
    std::string class_name;
    std::string id;
    std::string script;
    std::string spot_id;
    bool enabled = false;
    bool has_appear = false;
    std::string appear_on;
    bool has_material = false;
    std::string material;
    bool has_materials = false;
    std::vector<std::string> materials;
    if (!r.get_string(item, "asset", path, asset) ||
        !r.get_string(item, "className", path, class_name) ||
        !r.get_string(item, "id", path, id) ||
        !r.get_string(item, "script", path, script) ||
        !r.get_string(item, "spotId", path, spot_id) ||
        !r.get_bool(item, "enabled", path, enabled) ||
        !r.get_nullable_string(item, "appearOn", path, has_appear,
                               appear_on) ||
        !r.get_nullable_string(item, "hiddenPaintingMaterial", path,
                               has_material, material) ||
        !r.get_nullable_string_array(item, "hiddenPaintingSourceMaterials",
                                     path, has_materials, materials)) {
      return false;
    }
    if (class_name != "BCS_InteractPointDataAsset") {
      return r.fail(path + ".className",
                    "expected BCS_InteractPointDataAsset");
    }
    if (asset.empty() || id != basename_of(asset)) {
      return r.fail(path + ".id", "id does not match asset basename");
    }
    if (spot_id.rfind("EBCS_SearchModeInteractPointID::", 0) != 0 ||
        !spot_ids.insert(spot_id).second) {
      return r.fail(path + ".spotId", "invalid or duplicate spotId");
    }
    if (script_assets.find(script) == script_assets.end()) {
      return r.fail(path + ".script",
                    "script asset is not present in searchScripts");
    }
    if (enabled) {
      ++enabled_points;
    } else {
      ++disabled_points;
    }
  }

  const JsonValue::Array* key_items = nullptr;
  if (!r.field_arr(data, "keyItems", "data", key_items)) {
    return false;
  }
  std::string prev_key_item;
  for (std::size_t i = 0; i < key_items->size(); ++i) {
    const std::string path = "data.keyItems[" + std::to_string(i) + "]";
    const JsonValue& item = (*key_items)[i];
    if (!r.expect_keys(item, path,
                       {"asset", "className", "descriptionText",
                        "displaySpotId", "grantOnFamDefeatedBy", "icon", "id",
                        "keyItemId", "nameText",
                        "unlockDrinksOnFirstGrant"})) {
      return false;
    }
    RawKeyItem key;
    std::string class_name;
    std::string id;
    std::string display_spot;
    bool has_grant = false;
    std::string grant;
    bool has_icon = false;
    std::string icon;
    const JsonValue* name_text = nullptr;
    const JsonValue* desc_text = nullptr;
    std::vector<std::string> unlock_assets;
    if (!r.get_string(item, "asset", path, key.asset) ||
        !r.get_string(item, "className", path, class_name) ||
        !r.get_string(item, "id", path, key.id) ||
        !r.get_string(item, "keyItemId", path, key.key_item_id) ||
        !r.get_string(item, "displaySpotId", path, display_spot) ||
        !r.get_nullable_string(item, "grantOnFamDefeatedBy", path, has_grant,
                               grant) ||
        !r.get_nullable_string(item, "icon", path, has_icon, icon) ||
        !r.field_obj(item, "nameText", path, name_text) ||
        !r.field_obj(item, "descriptionText", path, desc_text)) {
      return false;
    }
    LocRef name_ref;
    LocRef desc_ref;
    if (!r.loc_ref(*name_text, path + ".nameText", name_ref) ||
        !r.loc_ref(*desc_text, path + ".descriptionText", desc_ref)) {
      return false;
    }
    key.name_key = name_ref.key;
    const JsonValue* unlock_value = item.find("unlockDrinksOnFirstGrant");
    if (unlock_value == nullptr ||
        !r.string_array(*unlock_value, path + ".unlockDrinksOnFirstGrant",
                        unlock_assets)) {
      return false;
    }
    for (const std::string& asset : unlock_assets) {
      int drink_id = 0;
      if (!asset_suffix_id(asset, drink_id)) {
        return r.fail(path + ".unlockDrinksOnFirstGrant",
                      "cannot parse drink id from '" + asset + "'");
      }
      key.unlock_drinks.push_back(drink_id);
    }
    std::sort(key.unlock_drinks.begin(), key.unlock_drinks.end());
    if (has_grant) {
      int skill_id = 0;
      if (!asset_suffix_id(grant, skill_id)) {
        return r.fail(path + ".grantOnFamDefeatedBy",
                      "cannot parse skill item id from '" + grant + "'");
      }
      key.granted_on_fam_defeated_by_skill = skill_id;
    }
    if (class_name != "BCS_KeyItemDataAsset") {
      return r.fail(path + ".className", "expected BCS_KeyItemDataAsset");
    }
    if (key.asset.empty() || key.id != basename_of(key.asset)) {
      return r.fail(path + ".id", "id does not match asset basename");
    }
    if (key.key_item_id.empty()) {
      return r.fail(path + ".keyItemId", "keyItemId must be non-empty");
    }
    if (key.key_item_id <= prev_key_item) {
      return r.fail(path + ".keyItemId",
                    "keyItems must be strictly sorted by keyItemId");
    }
    prev_key_item = key.key_item_id;
    if (spot_ids.find(display_spot) == spot_ids.end()) {
      return r.fail(path + ".displaySpotId",
                    "displaySpotId is not a known interact point");
    }
    out.key_items.push_back(std::move(key));
  }

  const JsonValue* params = nullptr;
  if (!r.field_obj(data, "searchParams", "data", params) ||
      !r.expect_keys(*params, "data.searchParams",
                     {"maxSearchAvailableCount",
                      "searchAvailableCountDenominator"}) ||
      !r.get_int(*params, "maxSearchAvailableCount", "data.searchParams",
                 out.max_search_available_count) ||
      !r.get_int(*params, "searchAvailableCountDenominator",
                 "data.searchParams",
                 out.search_available_count_denominator)) {
    return false;
  }

  JsonValue::Object computed;
  computed["disabledInteractPoints"] = num(disabled_points);
  computed["enabledInteractPoints"] = num(enabled_points);
  computed["interactPoints"] = num(static_cast<int>(points->size()));
  computed["keyItems"] = num(static_cast<int>(out.key_items.size()));
  computed["searchScriptCommands"] = num(total_commands);
  computed["searchScriptObjects"] = num(total_objects);
  computed["searchScriptWarnings"] = num(total_warnings);
  computed["searchScripts"] = num(static_cast<int>(scripts->size()));
  return verify_counts(r, root, counts_obj(std::move(computed)));
}

} // namespace

bool parse_fam_rules_file(const std::string& data_dir, SourceDigests& sources,
                          RawFamRules& out, std::string* error) {
  JsonValue root;
  const JsonValue* data_ptr = nullptr;
  if (!open_dataset(data_dir, "fam_rules", "dgps4.gameplay.fam_rules/1",
                    sources, root, data_ptr, error)) {
    return false;
  }
  Reader r{"fam_rules.json", error};
  return parse_fam_rules_data(r, root, *data_ptr, out);
}

bool parse_scoring_file(const std::string& data_dir, SourceDigests& sources,
                        RawScoring& out, std::string* error) {
  JsonValue root;
  const JsonValue* data_ptr = nullptr;
  if (!open_dataset(data_dir, "scoring", "dgps4.gameplay.scoring/1", sources,
                    root, data_ptr, error)) {
    return false;
  }
  Reader r{"scoring.json", error};
  return parse_scoring_data(r, root, *data_ptr, out);
}

bool parse_search_mode_file(const std::string& data_dir,
                            SourceDigests& sources, RawSearchMode& out,
                            std::string* error) {
  JsonValue root;
  const JsonValue* data_ptr = nullptr;
  if (!open_dataset(data_dir, "search_mode", "dgps4.gameplay.search_mode/1",
                    sources, root, data_ptr, error)) {
    return false;
  }
  Reader r{"search_mode.json", error};
  return parse_search_mode_data(r, root, *data_ptr, out);
}

} // namespace dg::gameplay::bar_runtime::internal
