#include <algorithm>
#include <map>
#include <set>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "gameplay/bar_runtime_parse_util.h"

namespace dg::gameplay::bar_runtime {

namespace bar = ::dg::gameplay::bar;
// `internal` is the nested namespace dg::gameplay::bar_runtime::internal
// declared by bar_runtime_internal.h / bar_runtime_parse_util.h; no namespace
// alias is needed here (and MSVC rejects an alias that shadows the namespace
// member of the same name with C2386).

namespace {

std::string basename_of(const std::string& path) {
  const std::size_t slash = path.find_last_of('/');
  return slash == std::string::npos ? path : path.substr(slash + 1);
}

bool fail(std::string* error, const std::string& message) {
  if (error != nullptr) {
    *error = message;
  }
  return false;
}

bool suffix_id(const std::string& asset, const std::string& what, int& out,
               std::string* error) {
  if (!internal::asset_suffix_id(asset, out)) {
    return fail(error, "cross-check: cannot parse id from " + what + " '" +
                           asset + "'");
  }
  return true;
}

const internal::RawSkillEntry* find_skill_variant(
    const std::vector<internal::RawSkillEntry>& items, int skill_id,
    const std::string& variant) {
  for (const internal::RawSkillEntry& item : items) {
    if (item.skill_id == skill_id && item.variant == variant) {
      return &item;
    }
  }
  return nullptr;
}

bool validate_bar_skill_ref(const internal::RawBarSkillRef& ref,
                            const std::string& context,
                            const std::vector<internal::RawSkillEntry>& items,
                            std::string* error) {
  if (ref.variant != "v2" && ref.variant != "legacy") {
    return fail(error, "cross-check: " + context +
                           " has invalid variant '" + ref.variant + "'");
  }
  const internal::RawSkillEntry* item =
      find_skill_variant(items, ref.skill_item_id, ref.variant);
  if (item == nullptr) {
    return fail(error, "cross-check: " + context +
                           " references unknown skill item " +
                           std::to_string(ref.skill_item_id) + " (" +
                           ref.variant + ")");
  }
  if (ref.asset != item->asset || ref.id != item->id ||
      ref.enabled != item->enabled ||
      ref.item_name.key != item->name_key) {
    return fail(error, "cross-check: " + context +
                           " does not match skill_items record for " +
                           std::to_string(ref.skill_item_id));
  }
  return true;
}

bool validate_drink_record(
    const internal::RawDrinkRecord& record, const std::string& context,
    const std::map<int, const internal::RawDrink*>& drinks_by_id,
    std::string* error) {
  auto it = drinks_by_id.find(record.drink_id);
  if (it == drinks_by_id.end()) {
    return fail(error, "cross-check: " + context + " references unknown drink " +
                           std::to_string(record.drink_id));
  }
  const internal::RawDrink& drink = *it->second;
  if (record.asset != drink.asset || record.id != drink.id ||
      record.drink_id != drink.drink_id ||
      record.alcohol != drink.alcohol ||
      !(record.name_text == drink.name_text)) {
    return fail(error, "cross-check: " + context +
                           " does not match drinks record for drink " +
                           std::to_string(record.drink_id));
  }
  return true;
}

} // namespace

namespace internal {

bool parse_all_datasets(const std::string& data_dir, ParsedDatasets& out,
                        std::string* error) {
  SourceDigests sources;
  if (!parse_bar_rules_file(data_dir, sources, out.bar_rules, error)) {
    return false;
  }
  if (!parse_config_file(data_dir, sources, out.config, error)) {
    return false;
  }
  if (!parse_drinks_file(data_dir, sources, out.drinks, error)) {
    return false;
  }
  if (!parse_decks_file(data_dir, sources, out.decks, error)) {
    return false;
  }
  if (!parse_skill_items_file(data_dir, sources, out.skill_items, error)) {
    return false;
  }
  if (!parse_fam_rules_file(data_dir, sources, out.fam_rules, error)) {
    return false;
  }
  if (!parse_scoring_file(data_dir, sources, out.scoring, error)) {
    return false;
  }
  if (!parse_search_mode_file(data_dir, sources, out.search_mode, error)) {
    return false;
  }
  return true;
}

bool rebuild_bundle(const ParsedDatasets& parsed, BarDataBundle& bundle,
                    std::string* error) {
  const RawBarRules& br = parsed.bar_rules;
  const RawConfig& cfg = parsed.config;
  const RawDrinks& drinks = parsed.drinks;
  const RawSkillItems& skills = parsed.skill_items;
  const RawFamRules& fam = parsed.fam_rules;
  const RawDecks& decks = parsed.decks;
  const RawScoring& scoring = parsed.scoring;
  const RawSearchMode& search = parsed.search_mode;

  // ---- constants shared by bar_rules, config, scoring and search_mode ----
  if (br.initial_alcohol_max != cfg.initial_alcohol_max ||
      br.initial_alcohol_max != scoring.initial_alcohol_max) {
    return fail(error,
                "cross-check: initialAlcoholMax differs between bar_rules(" +
                    std::to_string(br.initial_alcohol_max) + "), config(" +
                    std::to_string(cfg.initial_alcohol_max) + ") and scoring(" +
                    std::to_string(scoring.initial_alcohol_max) + ")");
  }
  if (br.max_search_available_count != cfg.max_search_available_count ||
      br.max_search_available_count != search.max_search_available_count) {
    return fail(error,
                "cross-check: maxSearchAvailableCount differs between "
                "bar_rules, config and search_mode");
  }
  if (br.search_available_count_denominator !=
          cfg.search_available_count_denominator ||
      br.search_available_count_denominator !=
          search.search_available_count_denominator) {
    return fail(error,
                "cross-check: searchAvailableCountDenominator differs between "
                "bar_rules, config and search_mode");
  }
  if (br.self_destruct_use_count != cfg.self_destruct_use_count) {
    return fail(error,
                "cross-check: selfDestructUseCount differs between bar_rules "
                "and config");
  }

  // ---- hard modifiers across bar_rules, config and fam_rules ----
  if (br.constants_fam_multiplier !=
          br.hard_modifiers.fam_alcohol_max_multiplier ||
      br.hard_modifiers.fam_alcohol_max_multiplier !=
          cfg.hard_modifiers.fam_alcohol_max_multiplier ||
      cfg.hard_modifiers.fam_alcohol_max_multiplier !=
          fam.hard_modifiers.fam_alcohol_max_multiplier) {
    return fail(error,
                "cross-check: famAlcoholMaxMultiplier differs between "
                "bar_rules constants, bar_rules hardModifiers, config and "
                "fam_rules");
  }
  if (br.hard_modifiers.combos.size() != cfg.hard_modifiers.combos.size() ||
      cfg.hard_modifiers.combos.size() != fam.hard_modifiers.combos.size()) {
    return fail(error,
                "cross-check: hardModifiers.famSkillComboWeightMultipliers "
                "count differs between bar_rules, config and fam_rules");
  }
  for (std::size_t i = 0; i < cfg.hard_modifiers.combos.size(); ++i) {
    const RawHardModifiersResolved::Combo& b = br.hard_modifiers.combos[i];
    const RawHardModifiersRefs::Combo& c = cfg.hard_modifiers.combos[i];
    const RawHardModifiersRefs::Combo& f = fam.hard_modifiers.combos[i];
    int cid = 0;
    int fid = 0;
    if (!suffix_id(c.skill_item, "config hardModifiers combo", cid, error) ||
        !suffix_id(f.skill_item, "fam_rules hardModifiers combo", fid, error)) {
      return false;
    }
    if (b.rule_id != cid || cid != fid || b.asset != c.skill_item ||
        c.skill_item != f.skill_item || b.multiplier != c.multiplier ||
        c.multiplier != f.multiplier) {
      return fail(error,
                  "cross-check: hardModifiers combo entry " +
                      std::to_string(i) +
                      " differs between bar_rules, config and fam_rules");
    }
  }
  if (br.hard_modifiers.ignoring_assets !=
          cfg.hard_modifiers.ignoring_assets ||
      cfg.hard_modifiers.ignoring_assets !=
          fam.hard_modifiers.ignoring_assets ||
      br.hard_modifiers.ignoring_rule_ids.size() !=
          cfg.hard_modifiers.ignoring_assets.size()) {
    return fail(error,
                "cross-check: hardModifiers.famSkillsIgnoringFamAlcoholCondition "
                "differs between bar_rules, config and fam_rules");
  }
  for (std::size_t i = 0; i < cfg.hard_modifiers.ignoring_assets.size(); ++i) {
    int id = 0;
    if (!suffix_id(cfg.hard_modifiers.ignoring_assets[i],
                   "ignoring fam skill", id, error)) {
      return false;
    }
    if (id != br.hard_modifiers.ignoring_rule_ids[i]) {
      return fail(error,
                  "cross-check: ignoring Fam skill id differs between "
                  "bar_rules and config/fam_rules");
    }
  }

  // ---- drinks map and referential checks ----
  std::map<int, const RawDrink*> drinks_by_id;
  for (const RawDrink& drink : drinks.drinks) {
    if (!drinks_by_id.emplace(drink.drink_id, &drink).second) {
      return fail(error, "cross-check: duplicate drinkId " +
                             std::to_string(drink.drink_id));
    }
  }
  for (const RawDrink& drink : drinks.drinks) {
    for (const auto& entry : drink.additional_skills) {
      if (find_skill_variant(skills.items, entry.first, "v2") == nullptr) {
        return fail(error,
                    "cross-check: drink " + std::to_string(drink.drink_id) +
                        " additionalSkills references unknown v2 skill " +
                        std::to_string(entry.first));
      }
    }
    if (drink.additional_special_skill != 0 &&
        find_skill_variant(skills.items, drink.additional_special_skill,
                           "v2") == nullptr) {
      return fail(error,
                  "cross-check: drink " + std::to_string(drink.drink_id) +
                      " additionalSpecialSkill references unknown v2 skill " +
                      std::to_string(drink.additional_special_skill));
    }
  }

  // ---- initial unlocked drinks ----
  std::vector<int> bar_initial_ids;
  for (const RawDrinkRecord& record : br.initial_unlocked_drinks) {
    if (!validate_drink_record(record, "bar_rules.initialUnlockedDrinks",
                               drinks_by_id, error)) {
      return false;
    }
    bar_initial_ids.push_back(record.drink_id);
  }
  std::sort(bar_initial_ids.begin(), bar_initial_ids.end());
  std::vector<int> config_initial_ids;
  for (const std::string& asset : cfg.initial_unlocked_drinks) {
    int id = 0;
    if (!suffix_id(asset, "config initialUnlockedDrinks", id, error)) {
      return false;
    }
    config_initial_ids.push_back(id);
  }
  std::sort(config_initial_ids.begin(), config_initial_ids.end());
  std::vector<int> deck_initial_ids;
  for (const std::string& asset : decks.initial_unlocked_drinks) {
    int id = 0;
    if (!suffix_id(asset, "decks initialUnlockedDrinks", id, error)) {
      return false;
    }
    deck_initial_ids.push_back(id);
  }
  std::sort(deck_initial_ids.begin(), deck_initial_ids.end());
  if (bar_initial_ids != config_initial_ids ||
      config_initial_ids != deck_initial_ids) {
    return fail(error,
                "cross-check: initialUnlockedDrinks differ between bar_rules, "
                "config and decks");
  }
  for (int id : bar_initial_ids) {
    if (drinks_by_id.find(id) == drinks_by_id.end()) {
      return fail(error,
                  "cross-check: initialUnlockedDrinks references unknown drink " +
                      std::to_string(id));
    }
  }

  // ---- transform rules ----
  if (br.transform_rules.size() != cfg.transform_rules.size()) {
    return fail(error,
                "cross-check: drink transform rule count differs between "
                "bar_rules and config");
  }
  for (std::size_t i = 0; i < br.transform_rules.size(); ++i) {
    const RawTransformRuleRecord& b = br.transform_rules[i];
    const RawConfigTransform& c = cfg.transform_rules[i];
    const std::string ctx = "transformRules[" + std::to_string(i) + "]";
    if (!validate_drink_record(b.source_record, ctx + ".sourceDrink",
                               drinks_by_id, error) ||
        !validate_drink_record(b.target_record, ctx + ".targetDrink",
                               drinks_by_id, error)) {
      return false;
    }
    int csrc = 0;
    int ctgt = 0;
    if (!suffix_id(c.source_drink_asset, "config " + ctx + ".sourceDrink",
                   csrc, error) ||
        !suffix_id(c.target_drink_asset, "config " + ctx + ".targetDrink",
                   ctgt, error)) {
      return false;
    }
    if (b.source_type != c.source_type ||
        b.source_alcohol_type != c.source_alcohol_type ||
        b.source_drink_id != csrc || b.target_drink_id != ctgt ||
        b.rate != c.rate ||
        b.require_target_unlocked != c.require_target_unlocked ||
        b.source_asset != c.source_drink_asset ||
        b.target_asset != c.target_drink_asset) {
      return fail(error, "cross-check: " + ctx +
                             " differs between bar_rules and config");
    }
  }

  // ---- deck patterns ----
  if (cfg.deck_patterns.size() != decks.patterns.size()) {
    return fail(error,
                "cross-check: deck pattern count differs between config and "
                "decks");
  }
  for (std::size_t i = 0; i < cfg.deck_patterns.size(); ++i) {
    const bar::DeckPatternDef& a = cfg.deck_patterns[i];
    const bar::DeckPatternDef& b = decks.patterns[i];
    if (a.strong_count != b.strong_count || a.weak_count != b.weak_count ||
        a.weight != b.weight) {
      return fail(error, "cross-check: drink deck pattern " +
                             std::to_string(i) +
                             " differs between config and decks");
    }
  }

  // ---- special items cross-file checks ----
  if (cfg.check_skill_item != br.check_skill_item.asset) {
    return fail(error,
                "cross-check: checkSkillItem differs between config and "
                "bar_rules specialItems");
  }
  if (cfg.self_destruct_trick != br.self_destruct_trick.asset) {
    return fail(error,
                "cross-check: selfDestructTrick differs between config and "
                "bar_rules specialItems");
  }
  if (!validate_bar_skill_ref(br.check_skill_item,
                              "bar_rules.specialItems.checkSkillItem",
                              skills.items, error) ||
      !validate_bar_skill_ref(br.self_destruct_trick,
                              "bar_rules.specialItems.selfDestructTrick",
                              skills.items, error)) {
    return false;
  }
  if (cfg.escape_special_souls.size() != br.escape_special_souls.size()) {
    return fail(error,
                "cross-check: escapeSpecialSouls count differs between "
                "bar_rules and config");
  }
  for (std::size_t i = 0; i < cfg.escape_special_souls.size(); ++i) {
    const RawSoulRecord& soul = br.escape_special_souls[i];
    if (soul.asset != cfg.escape_special_souls[i] ||
        soul.id != basename_of(soul.asset) || soul.soul_id.empty()) {
      return fail(error,
                  "cross-check: escapeSpecialSouls[" + std::to_string(i) +
                      "] differs between bar_rules and config");
    }
  }
  if (cfg.fam_animation_chooser_table != br.fam_animation_chooser_table) {
    return fail(error,
                "cross-check: famAnimationChooserTable differs between "
                "bar_rules and config");
  }
  if (cfg.game_level_datas.size() != br.game_levels.size()) {
    return fail(error,
                "cross-check: gameLevels count differs between bar_rules and "
                "config");
  }
  for (std::size_t i = 0; i < cfg.game_level_datas.size(); ++i) {
    const RawGameLevelRecord& level = br.game_levels[i];
    if (level.asset != cfg.game_level_datas[i] ||
        level.id != basename_of(level.asset)) {
      return fail(error, "cross-check: gameLevels[" + std::to_string(i) +
                             "] differs between bar_rules and config");
    }
  }
  if (cfg.level_look_srs_outline_material !=
          br.level_look_srs_outline_material ||
      cfg.nega_pulse != br.nega_pulse_asset ||
      br.nega_pulse_id != basename_of(br.nega_pulse_asset)) {
    return fail(error,
                "cross-check: outline material / negaPulse differs between "
                "bar_rules and config");
  }
  if (cfg.trick_cancel_x != br.trick_cancel_x ||
      cfg.trick_cancel_y != br.trick_cancel_y) {
    return fail(error,
                "cross-check: trickCancelButtonOffset differs between "
                "bar_rules and config");
  }
  if (!(cfg.auto_save_toast_class == br.auto_save_toast_class) ||
      !(cfg.level_round_banner_class == br.level_round_banner_class) ||
      !(cfg.trick_cancel_button_class == br.trick_cancel_button_class)) {
    return fail(error,
                "cross-check: specialItems.widgetClasses differ between "
                "bar_rules and config");
  }
  if (br.player_level_data_table != cfg.player_level_data_table ||
      br.player_level_data_table != scoring.player_level_data_table ||
      br.player_level_data_table != scoring.table_asset) {
    return fail(error,
                "cross-check: playerLevelDataTable differs between bar_rules, "
                "config and scoring");
  }

  // ---- Fam rules / hard modifier references ----
  std::map<int, const RawFamRule*> fam_by_id;
  std::set<std::string> fam_assets;
  for (const RawFamRule& rule : fam.skills) {
    if (!fam_by_id.emplace(rule.rule_id, &rule).second) {
      return fail(error, "cross-check: duplicate Fam rule id " +
                             std::to_string(rule.rule_id));
    }
    fam_assets.insert(rule.asset);
    for (int drink_id : rule.required_unlocked_drinks) {
      if (drinks_by_id.find(drink_id) == drinks_by_id.end()) {
        return fail(error,
                    "cross-check: Fam rule " + std::to_string(rule.rule_id) +
                        " requires unknown drink " +
                        std::to_string(drink_id));
      }
    }
  }
  for (const auto& combo : br.hard_modifiers.combos) {
    auto it = fam_by_id.find(combo.rule_id);
    if (it == fam_by_id.end() || it->second->asset != combo.asset) {
      return fail(error,
                  "cross-check: hardModifiers combo references unknown Fam "
                  "rule " + std::to_string(combo.rule_id));
    }
  }
  for (int id : br.hard_modifiers.ignoring_rule_ids) {
    if (fam_by_id.find(id) == fam_by_id.end()) {
      return fail(error,
                  "cross-check: hardModifiers ignoring list references unknown "
                  "Fam rule " + std::to_string(id));
    }
  }
  if (cfg.fam_skill_item_data_assets != fam.skill_order) {
    return fail(error,
                "cross-check: config famSkillItemDataAssets differs from "
                "fam_rules skillOrder");
  }
  for (const std::string& asset : fam.skill_order) {
    if (fam_assets.find(asset) == fam_assets.end()) {
      return fail(error,
                  "cross-check: fam_rules skillOrder references unknown Fam "
                  "rule asset '" + asset + "'");
    }
  }
  for (const std::string& asset : cfg.fam_skill_item_data_assets) {
    int id = 0;
    if (!suffix_id(asset, "famSkillItemDataAssets", id, error)) {
      return false;
    }
    if (fam_by_id.find(id) == fam_by_id.end()) {
      return fail(error,
                  "cross-check: famSkillItemDataAssets references unknown Fam "
                  "rule " + std::to_string(id));
    }
  }

  // ---- characters ----
  if (cfg.characters.size() != 2 || scoring.characters.size() != 2) {
    return fail(error,
                "cross-check: expected exactly two character records in config "
                "and scoring");
  }
  for (const char* kind : {"fam", "player"}) {
    const RawCharacter* a = nullptr;
    const RawCharacter* b = nullptr;
    for (const RawCharacter& c : cfg.characters) {
      if (c.kind == kind) a = &c;
    }
    for (const RawCharacter& c : scoring.characters) {
      if (c.kind == kind) b = &c;
    }
    if (a == nullptr || b == nullptr || !(*a == *b)) {
      return fail(error,
                  std::string("cross-check: character '") + kind +
                      "' differs between config and scoring");
    }
  }

  // ---- search mode key item references ----
  for (const RawKeyItem& key : search.key_items) {
    for (int drink_id : key.unlock_drinks) {
      if (drinks_by_id.find(drink_id) == drinks_by_id.end()) {
        return fail(error,
                    "cross-check: key item '" + key.key_item_id +
                        "' unlocks unknown drink " +
                        std::to_string(drink_id));
      }
    }
    if (key.granted_on_fam_defeated_by_skill != 0 &&
        find_skill_variant(skills.items,
                           key.granted_on_fam_defeated_by_skill,
                           "v2") == nullptr) {
      return fail(error,
                  "cross-check: key item '" + key.key_item_id +
                      "' grant skill references unknown v2 skill " +
                      std::to_string(key.granted_on_fam_defeated_by_skill));
    }
  }

  // ---- reconstruct RulesCatalog and bundle ----
  BarDataBundle next;
  bar::RulesCatalog catalog;
  const bar::RulesCatalog& defaults = bar::default_catalog();

  // Main rule (same canonicalization as tools/gameplay/gen_bar_rules_data.py).
  catalog.main_rule.initial_alcohol_max = cfg.initial_alcohol_max;
  for (const std::string& asset : cfg.initial_unlocked_drinks) {
    int id = 0;
    if (!suffix_id(asset, "config initialUnlockedDrinks", id, error)) {
      return false;
    }
    catalog.main_rule.initial_unlocked_drinks.push_back(id);
  }
  std::sort(catalog.main_rule.initial_unlocked_drinks.begin(),
            catalog.main_rule.initial_unlocked_drinks.end());
  for (const RawConfigTransform& tr : cfg.transform_rules) {
    bar::TransformRuleDef out;
    out.source_type = tr.source_type;
    int source_id = 0;
    int target_id = 0;
    if (!suffix_id(tr.source_drink_asset, "config transform source",
                   source_id, error) ||
        !suffix_id(tr.target_drink_asset, "config transform target",
                   target_id, error)) {
      return false;
    }
    out.source_drink_id = source_id;
    out.source_alcohol_type = tr.source_alcohol_type;
    out.target_drink_id = target_id;
    out.rate = tr.rate;
    out.require_target_unlocked = tr.require_target_unlocked;
    catalog.main_rule.drink_transform_rules.push_back(out);
  }
  catalog.main_rule.drink_deck_patterns = cfg.deck_patterns;
  for (const std::string& asset : cfg.hard_modifiers.ignoring_assets) {
    int id = 0;
    if (!suffix_id(asset, "config ignoring fam skill", id, error)) {
      return false;
    }
    catalog.main_rule.hard_modifiers
        .fam_skills_ignoring_fam_alcohol_condition.push_back(id);
  }
  std::sort(catalog.main_rule.hard_modifiers
                .fam_skills_ignoring_fam_alcohol_condition.begin(),
            catalog.main_rule.hard_modifiers
                .fam_skills_ignoring_fam_alcohol_condition.end());
  for (const RawHardModifiersRefs::Combo& combo :
       cfg.hard_modifiers.combos) {
    bar::FamComboWeightDef out;
    if (!suffix_id(combo.skill_item, "config combo skill", out.rule_id,
                   error)) {
      return false;
    }
    out.multiplier = combo.multiplier;
    catalog.main_rule.hard_modifiers.fam_skill_combo_weight_multipliers
        .push_back(out);
  }
  catalog.main_rule.hard_modifiers.fam_alcohol_max_multiplier =
      cfg.hard_modifiers.fam_alcohol_max_multiplier;
  for (const std::string& asset : cfg.fam_skill_item_data_assets) {
    int id = 0;
    if (!suffix_id(asset, "config famSkillItemDataAssets", id, error)) {
      return false;
    }
    catalog.main_rule.fam_rule_data_assets.push_back(id);
  }
  std::sort(catalog.main_rule.fam_rule_data_assets.begin(),
            catalog.main_rule.fam_rule_data_assets.end());
  if (!suffix_id(cfg.check_skill_item, "config checkSkillItem",
                 catalog.main_rule.check_skill_item, error) ||
      !suffix_id(cfg.self_destruct_trick, "config selfDestructTrick",
                 catalog.main_rule.self_destruct_trick, error)) {
    return false;
  }
  catalog.main_rule.self_destruct_use_count = cfg.self_destruct_use_count;
  catalog.main_rule.max_search_available_count =
      cfg.max_search_available_count;
  catalog.main_rule.search_available_count_denominator =
      cfg.search_available_count_denominator;

  // Drinks.
  for (const RawDrink& raw : drinks.drinks) {
    bar::DrinkDef out;
    out.drink_id = raw.drink_id;
    out.alcohol = raw.alcohol;
    out.tp = raw.tp;
    out.draw_only_by_transform = raw.draw_only_by_transform;
    out.ignore_per_glass_alcohol_effects =
        raw.ignore_per_glass_alcohol_effects;
    out.is_special = raw.is_special;
    out.alcohol_follows_bartender = raw.alcohol_follows_bartender;
    for (const auto& entry : raw.additional_skills) {
      bar::WeightedSkillDef ws;
      ws.skill_id = entry.first;
      ws.weight = entry.second;
      out.additional_skills.push_back(ws);
    }
    out.additional_special_skill = raw.additional_special_skill;
    out.name_key = next.intern(raw.name_key);
    catalog.drinks.push_back(std::move(out));
  }

  // Skill items: V2 items in x05 order, then legacy items in x05 order.
  for (int pass = 0; pass < 2; ++pass) {
    for (const RawSkillEntry& raw : skills.items) {
      const bool is_legacy = raw.variant == "legacy";
      if (is_legacy != (pass == 1)) {
        continue;
      }
      const bar::SkillItemDef* default_skill = nullptr;
      if (raw.variant == "legacy") {
        default_skill = defaults.find_legacy_skill(raw.skill_id);
      } else {
        const bar::SkillItemDef* candidate = defaults.find_skill(raw.skill_id);
        if (candidate != nullptr && candidate->kind == raw.kind) {
          default_skill = candidate;
        }
      }
      bar::SkillItemDef out;
      out.skill_id = raw.skill_id;
      out.kind = raw.kind;
      out.is_special = raw.is_special;
      out.enabled = raw.enabled;
      out.random_draw_rate = raw.random_draw_rate;
      out.has_hand_count_decay = raw.has_hand_count_decay;
      out.hand_count_decay = raw.hand_count_decay;
      out.has_required_alcohol = raw.has_required_alcohol;
      out.required_alcohol = raw.required_alcohol;
      out.rank_required_alcohol = raw.rank_required_alcohol;
      out.rank_mode = raw.rank_mode;
      out.requires_unopened_glass = raw.requires_unopened_glass;
      out.force_move_to_select_glass =
          raw.skills.front().force_move_to_select_glass;
      out.can_select = raw.can_select;
      out.auto_remove = raw.auto_remove;
      out.auto_remove_remain_turn = raw.auto_remove_remain_turn;
      out.name_key = next.intern(raw.name_key);
      if (default_skill != nullptr) {
        out.referenced_skill_items = default_skill->referenced_skill_items;
      }
      for (const RawRank& raw_rank : raw.skills.front().ranks) {
        bar::SkillRankDef rank;
        rank.rank = raw_rank.rank;
        rank.description_key = next.intern(raw_rank.description_key);
        for (std::size_t e = 0; e < raw_rank.effects.size(); ++e) {
          const RawEffect& raw_effect = raw_rank.effects[e];
          const bar::SkillEffectRef* bridged = nullptr;
          if (default_skill != nullptr) {
            for (const bar::SkillRankDef& def_rank : default_skill->ranks) {
              if (def_rank.rank == raw_rank.rank) {
                if (e < def_rank.effects.size()) {
                  const bar::SkillEffectRef& candidate = def_rank.effects[e];
                  if (candidate.effect == raw_effect.effect &&
                      candidate.class_name == raw_effect.class_name) {
                    bridged = &candidate;
                  }
                }
                break;
              }
            }
          }
          if (bridged == nullptr) {
            return fail(error,
                        "bridge: no g01 default_catalog scalar payload for "
                        "skill item " +
                            std::to_string(raw.skill_id) + " (" +
                            raw.variant + ") rank " +
                            std::to_string(raw_rank.rank) + " effect " +
                            std::to_string(e) + " class '" +
                            raw_effect.class_name +
                            "'; refusing to invent param/param2 values");
          }
          bar::SkillEffectRef effect;
          effect.effect = raw_effect.effect;
          effect.class_name = next.intern(raw_effect.class_name);
          effect.param = bridged->param;
          effect.param2 = bridged->param2;
          effect.has_param = bridged->has_param;
          rank.effects.push_back(effect);
        }
        out.ranks.push_back(std::move(rank));
      }
      catalog.skill_items.push_back(std::move(out));
    }
  }

  // Fam rules.
  for (const RawFamRule& raw : fam.skills) {
    bar::FamRuleDef out;
    out.rule_id = raw.rule_id;
    out.enabled = raw.enabled;
    out.cut_in_category = raw.cut_in_category;
    out.required_unlocked_special_drink_count =
        raw.required_unlocked_special_drink_count;
    out.has_required_fam_alcohol_percent =
        raw.has_required_fam_alcohol_percent;
    out.required_fam_alcohol_percent = raw.required_fam_alcohol_percent;
    out.required_unlocked_drinks = raw.required_unlocked_drinks;
    const bar::FamRuleDef* default_rule = defaults.find_fam_rule(raw.rule_id);
    out.localization_missing =
        default_rule != nullptr ? default_rule->localization_missing : false;
    out.name_key = next.intern(raw.name_key);
    out.description_key = next.intern(raw.description_key);
    for (const RawAbility& raw_ability : raw.abilities) {
      bar::FamAbilityRef ability;
      ability.class_name = next.intern(raw_ability.class_name);
      ability.is_native = raw_ability.is_native;
      ability.has_magnitude = raw_ability.has_magnitude;
      ability.magnitude = raw_ability.magnitude;
      out.abilities.push_back(ability);
    }
    catalog.fam_rules.push_back(std::move(out));
  }

  // Deck templates.
  for (const bar::DeckTemplateDef& raw : decks.templates) {
    bar::DeckTemplateDef out;
    out.template_index = raw.template_index;
    out.rate = raw.rate;
    out.strong_count = raw.strong_count;
    out.weak_count = raw.weak_count;
    catalog.deck_templates.push_back(out);
  }

  // Level table.
  catalog.level_table = scoring.level_table;

  // Key items.
  for (const RawKeyItem& raw : search.key_items) {
    bar::KeyItemDef out;
    out.key_item_id = next.intern(raw.key_item_id);
    out.name_key = next.intern(raw.name_key);
    out.unlock_drinks_on_first_grant = raw.unlock_drinks;
    out.granted_on_fam_defeated_by_skill =
        raw.granted_on_fam_defeated_by_skill;
    catalog.key_items.push_back(std::move(out));
  }

  next.catalog = std::move(catalog);
  for (const RawCharacter& raw : scoring.characters) {
    BarCharacterInfo info;
    info.kind = raw.kind;
    info.id = raw.id;
    info.asset = raw.asset;
    info.alcohol_max = raw.alcohol_max;
    info.has_level_up = raw.has_level_up;
    info.level_up_threshold = raw.level_up_threshold;
    info.level_up_threshold_min = raw.level_up_threshold_min;
    info.level_up_threshold_max = raw.level_up_threshold_max;
    info.ability_sets = raw.ability_sets;
    info.input_config = raw.input_config;
    next.characters.push_back(std::move(info));
  }

  bundle = std::move(next);
  return true;
}

} // namespace internal

bool load_bar_data(const std::string& data_dir, BarDataBundle& out,
                   std::string* error) {
  internal::ParsedDatasets parsed;
  std::string message;
  if (!internal::parse_all_datasets(data_dir, parsed, &message)) {
    if (error != nullptr) {
      *error = message;
    }
    return false;
  }
  BarDataBundle candidate;
  if (!internal::rebuild_bundle(parsed, candidate, &message)) {
    if (error != nullptr) {
      *error = message;
    }
    return false;
  }
  out = std::move(candidate);
  if (error != nullptr) {
    error->clear();
  }
  return true;
}

} // namespace dg::gameplay::bar_runtime
