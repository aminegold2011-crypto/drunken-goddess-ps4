#include <algorithm>
#include <cmath>
#include <cstddef>
#include <iomanip>
#include <memory>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "gameplay/bar_runtime.h"

namespace dg::gameplay::bar_runtime {

namespace bar = ::dg::gameplay::bar;

namespace {

struct Differ {
  std::vector<std::string>* out = nullptr;
  bool equal = true;

  void report(const std::string& path, const std::string& actual,
              const std::string& expected) {
    equal = false;
    if (out != nullptr) {
      out->push_back(path + ": actual " + actual + " expected " + expected);
    }
  }

  template <typename T>
  void field(const std::string& path, const T& actual, const T& expected) {
    if (actual == expected) {
      return;
    }
    std::ostringstream os;
    os << actual << " expected " << expected;
    std::ostringstream val;
    val << actual;
    std::ostringstream exp;
    exp << expected;
    report(path, val.str(), exp.str());
    (void)os;
  }

  void dbl(const std::string& path, double actual, double expected) {
    if (actual == expected) {
      return;
    }
    std::ostringstream a;
    std::ostringstream e;
    a << std::setprecision(17) << actual;
    e << std::setprecision(17) << expected;
    report(path, a.str(), e.str());
  }

  void sv(const std::string& path, std::string_view actual,
          std::string_view expected) {
    if (actual == expected) {
      return;
    }
    report(path, "\"" + std::string(actual) + "\"",
           "\"" + std::string(expected) + "\"");
  }

  void ints(const std::string& path, const std::vector<int>& actual,
            const std::vector<int>& expected) {
    if (actual == expected) {
      return;
    }
    auto render = [](const std::vector<int>& values) {
      std::ostringstream os;
      os << "[";
      for (std::size_t i = 0; i < values.size(); ++i) {
        if (i != 0) os << ",";
        os << values[i];
      }
      os << "]";
      return os.str();
    };
    report(path, render(actual), render(expected));
  }
};

bool compare_catalogs_impl(const bar::RulesCatalog& lhs,
                           const bar::RulesCatalog& rhs, Differ& d) {
  const bar::MainRuleDef& lm = lhs.main_rule;
  const bar::MainRuleDef& rm = rhs.main_rule;
  d.field("main_rule.initial_alcohol_max", lm.initial_alcohol_max,
          rm.initial_alcohol_max);
  d.ints("main_rule.initial_unlocked_drinks", lm.initial_unlocked_drinks,
         rm.initial_unlocked_drinks);
  d.field("main_rule.drink_transform_rules.size",
          lm.drink_transform_rules.size(), rm.drink_transform_rules.size());
  for (std::size_t i = 0;
       i < std::min(lm.drink_transform_rules.size(),
                    rm.drink_transform_rules.size());
       ++i) {
    const bar::TransformRuleDef& a = lm.drink_transform_rules[i];
    const bar::TransformRuleDef& b = rm.drink_transform_rules[i];
    const std::string p =
        "main_rule.drink_transform_rules[" + std::to_string(i) + "]";
    d.field(p + ".source_type", static_cast<int>(a.source_type),
            static_cast<int>(b.source_type));
    d.field(p + ".source_drink_id", a.source_drink_id, b.source_drink_id);
    d.field(p + ".source_alcohol_type",
            static_cast<int>(a.source_alcohol_type),
            static_cast<int>(b.source_alcohol_type));
    d.field(p + ".target_drink_id", a.target_drink_id, b.target_drink_id);
    d.field(p + ".rate", a.rate, b.rate);
    d.field(p + ".require_target_unlocked", a.require_target_unlocked,
            b.require_target_unlocked);
  }
  d.field("main_rule.drink_deck_patterns.size",
          lm.drink_deck_patterns.size(), rm.drink_deck_patterns.size());
  for (std::size_t i = 0;
       i < std::min(lm.drink_deck_patterns.size(),
                    rm.drink_deck_patterns.size());
       ++i) {
    const bar::DeckPatternDef& a = lm.drink_deck_patterns[i];
    const bar::DeckPatternDef& b = rm.drink_deck_patterns[i];
    const std::string p =
        "main_rule.drink_deck_patterns[" + std::to_string(i) + "]";
    d.field(p + ".strong_count", a.strong_count, b.strong_count);
    d.field(p + ".weak_count", a.weak_count, b.weak_count);
    d.field(p + ".weight", a.weight, b.weight);
  }
  d.ints("main_rule.hard_modifiers.fam_skills_ignoring_fam_alcohol_condition",
         lm.hard_modifiers.fam_skills_ignoring_fam_alcohol_condition,
         rm.hard_modifiers.fam_skills_ignoring_fam_alcohol_condition);
  d.field("main_rule.hard_modifiers.fam_skill_combo_weight_multipliers.size",
          lm.hard_modifiers.fam_skill_combo_weight_multipliers.size(),
          rm.hard_modifiers.fam_skill_combo_weight_multipliers.size());
  for (std::size_t i = 0;
       i < std::min(
               lm.hard_modifiers.fam_skill_combo_weight_multipliers.size(),
               rm.hard_modifiers.fam_skill_combo_weight_multipliers.size());
       ++i) {
    const bar::FamComboWeightDef& a =
        lm.hard_modifiers.fam_skill_combo_weight_multipliers[i];
    const bar::FamComboWeightDef& b =
        rm.hard_modifiers.fam_skill_combo_weight_multipliers[i];
    const std::string p = "main_rule.hard_modifiers."
                          "fam_skill_combo_weight_multipliers[" +
                          std::to_string(i) + "]";
    d.field(p + ".rule_id", a.rule_id, b.rule_id);
    d.dbl(p + ".multiplier", a.multiplier, b.multiplier);
  }
  d.dbl("main_rule.hard_modifiers.fam_alcohol_max_multiplier",
        lm.hard_modifiers.fam_alcohol_max_multiplier,
        rm.hard_modifiers.fam_alcohol_max_multiplier);
  d.ints("main_rule.fam_rule_data_assets", lm.fam_rule_data_assets,
         rm.fam_rule_data_assets);
  d.field("main_rule.check_skill_item", lm.check_skill_item,
          rm.check_skill_item);
  d.field("main_rule.self_destruct_trick", lm.self_destruct_trick,
          rm.self_destruct_trick);
  d.field("main_rule.self_destruct_use_count", lm.self_destruct_use_count,
          rm.self_destruct_use_count);
  d.field("main_rule.max_search_available_count",
          lm.max_search_available_count, rm.max_search_available_count);
  d.field("main_rule.search_available_count_denominator",
          lm.search_available_count_denominator,
          rm.search_available_count_denominator);

  d.field("drinks.size", lhs.drinks.size(), rhs.drinks.size());
  for (std::size_t i = 0; i < std::min(lhs.drinks.size(), rhs.drinks.size());
       ++i) {
    const bar::DrinkDef& a = lhs.drinks[i];
    const bar::DrinkDef& b = rhs.drinks[i];
    const std::string p = "drinks[" + std::to_string(i) + "]";
    d.field(p + ".drink_id", a.drink_id, b.drink_id);
    d.field(p + ".alcohol", a.alcohol, b.alcohol);
    d.field(p + ".tp", a.tp, b.tp);
    d.field(p + ".draw_only_by_transform", a.draw_only_by_transform,
            b.draw_only_by_transform);
    d.field(p + ".ignore_per_glass_alcohol_effects",
            a.ignore_per_glass_alcohol_effects,
            b.ignore_per_glass_alcohol_effects);
    d.field(p + ".is_special", a.is_special, b.is_special);
    d.field(p + ".alcohol_follows_bartender", a.alcohol_follows_bartender,
            b.alcohol_follows_bartender);
    d.field(p + ".additional_skills.size", a.additional_skills.size(),
            b.additional_skills.size());
    for (std::size_t s = 0;
         s < std::min(a.additional_skills.size(), b.additional_skills.size());
         ++s) {
      d.field(p + ".additional_skills[" + std::to_string(s) + "].skill_id",
              a.additional_skills[s].skill_id,
              b.additional_skills[s].skill_id);
      d.field(p + ".additional_skills[" + std::to_string(s) + "].weight",
              a.additional_skills[s].weight, b.additional_skills[s].weight);
    }
    d.field(p + ".additional_special_skill", a.additional_special_skill,
            b.additional_special_skill);
    d.sv(p + ".name_key", a.name_key, b.name_key);
  }

  d.field("skill_items.size", lhs.skill_items.size(), rhs.skill_items.size());
  for (std::size_t i = 0;
       i < std::min(lhs.skill_items.size(), rhs.skill_items.size()); ++i) {
    const bar::SkillItemDef& a = lhs.skill_items[i];
    const bar::SkillItemDef& b = rhs.skill_items[i];
    const std::string p = "skill_items[" + std::to_string(i) + "]";
    d.field(p + ".skill_id", a.skill_id, b.skill_id);
    d.field(p + ".kind", static_cast<int>(a.kind),
            static_cast<int>(b.kind));
    d.field(p + ".is_special", a.is_special, b.is_special);
    d.field(p + ".enabled", a.enabled, b.enabled);
    d.field(p + ".random_draw_rate", a.random_draw_rate, b.random_draw_rate);
    d.field(p + ".has_hand_count_decay", a.has_hand_count_decay,
            b.has_hand_count_decay);
    d.dbl(p + ".hand_count_decay", a.hand_count_decay, b.hand_count_decay);
    d.field(p + ".has_required_alcohol", a.has_required_alcohol,
            b.has_required_alcohol);
    d.field(p + ".required_alcohol", a.required_alcohol, b.required_alcohol);
    d.ints(p + ".rank_required_alcohol", a.rank_required_alcohol,
           b.rank_required_alcohol);
    d.field(p + ".rank_mode", static_cast<int>(a.rank_mode),
            static_cast<int>(b.rank_mode));
    d.field(p + ".requires_unopened_glass", a.requires_unopened_glass,
            b.requires_unopened_glass);
    d.field(p + ".force_move_to_select_glass",
            a.force_move_to_select_glass, b.force_move_to_select_glass);
    d.field(p + ".can_select", a.can_select, b.can_select);
    d.field(p + ".auto_remove", a.auto_remove, b.auto_remove);
    d.field(p + ".auto_remove_remain_turn", a.auto_remove_remain_turn,
            b.auto_remove_remain_turn);
    d.sv(p + ".name_key", a.name_key, b.name_key);
    d.ints(p + ".referenced_skill_items", a.referenced_skill_items,
           b.referenced_skill_items);
    d.field(p + ".ranks.size", a.ranks.size(), b.ranks.size());
    for (std::size_t r = 0; r < std::min(a.ranks.size(), b.ranks.size());
         ++r) {
      const bar::SkillRankDef& ar = a.ranks[r];
      const bar::SkillRankDef& br = b.ranks[r];
      const std::string rp = p + ".ranks[" + std::to_string(r) + "]";
      d.field(rp + ".rank", ar.rank, br.rank);
      d.sv(rp + ".description_key", ar.description_key,
           br.description_key);
      d.field(rp + ".effects.size", ar.effects.size(), br.effects.size());
      for (std::size_t e = 0;
           e < std::min(ar.effects.size(), br.effects.size()); ++e) {
        const bar::SkillEffectRef& ae = ar.effects[e];
        const bar::SkillEffectRef& be = br.effects[e];
        const std::string ep = rp + ".effects[" + std::to_string(e) + "]";
        d.field(ep + ".effect", static_cast<int>(ae.effect),
                static_cast<int>(be.effect));
        d.sv(ep + ".class_name", ae.class_name, be.class_name);
        d.field(ep + ".param", ae.param, be.param);
        d.field(ep + ".param2", ae.param2, be.param2);
        d.field(ep + ".has_param", ae.has_param, be.has_param);
      }
    }
  }

  d.field("fam_rules.size", lhs.fam_rules.size(), rhs.fam_rules.size());
  for (std::size_t i = 0;
       i < std::min(lhs.fam_rules.size(), rhs.fam_rules.size()); ++i) {
    const bar::FamRuleDef& a = lhs.fam_rules[i];
    const bar::FamRuleDef& b = rhs.fam_rules[i];
    const std::string p = "fam_rules[" + std::to_string(i) + "]";
    d.field(p + ".rule_id", a.rule_id, b.rule_id);
    d.field(p + ".enabled", a.enabled, b.enabled);
    d.field(p + ".cut_in_category", static_cast<int>(a.cut_in_category),
            static_cast<int>(b.cut_in_category));
    d.field(p + ".required_unlocked_special_drink_count",
            a.required_unlocked_special_drink_count,
            b.required_unlocked_special_drink_count);
    d.field(p + ".has_required_fam_alcohol_percent",
            a.has_required_fam_alcohol_percent,
            b.has_required_fam_alcohol_percent);
    d.field(p + ".required_fam_alcohol_percent",
            a.required_fam_alcohol_percent,
            b.required_fam_alcohol_percent);
    d.ints(p + ".required_unlocked_drinks", a.required_unlocked_drinks,
           b.required_unlocked_drinks);
    d.field(p + ".localization_missing", a.localization_missing,
            b.localization_missing);
    d.sv(p + ".name_key", a.name_key, b.name_key);
    d.sv(p + ".description_key", a.description_key, b.description_key);
    d.field(p + ".abilities.size", a.abilities.size(), b.abilities.size());
    for (std::size_t j = 0;
         j < std::min(a.abilities.size(), b.abilities.size()); ++j) {
      const bar::FamAbilityRef& aa = a.abilities[j];
      const bar::FamAbilityRef& ba = b.abilities[j];
      const std::string ap = p + ".abilities[" + std::to_string(j) + "]";
      d.sv(ap + ".class_name", aa.class_name, ba.class_name);
      d.field(ap + ".is_native", aa.is_native, ba.is_native);
      d.field(ap + ".has_magnitude", aa.has_magnitude, ba.has_magnitude);
      d.dbl(ap + ".magnitude", aa.magnitude, ba.magnitude);
    }
  }

  d.field("deck_templates.size", lhs.deck_templates.size(),
          rhs.deck_templates.size());
  for (std::size_t i = 0;
       i < std::min(lhs.deck_templates.size(), rhs.deck_templates.size());
       ++i) {
    const bar::DeckTemplateDef& a = lhs.deck_templates[i];
    const bar::DeckTemplateDef& b = rhs.deck_templates[i];
    const std::string p = "deck_templates[" + std::to_string(i) + "]";
    d.field(p + ".template_index", a.template_index, b.template_index);
    d.field(p + ".rate", a.rate, b.rate);
    d.field(p + ".strong_count", a.strong_count, b.strong_count);
    d.field(p + ".weak_count", a.weak_count, b.weak_count);
  }

  d.field("level_table.size", lhs.level_table.size(),
          rhs.level_table.size());
  for (std::size_t i = 0;
       i < std::min(lhs.level_table.size(), rhs.level_table.size()); ++i) {
    const bar::LevelRowDef& a = lhs.level_table[i];
    const bar::LevelRowDef& b = rhs.level_table[i];
    const std::string p = "level_table[" + std::to_string(i) + "]";
    d.field(p + ".level", a.level, b.level);
    d.field(p + ".xp_to_this_level", a.xp_to_this_level,
            b.xp_to_this_level);
    d.field(p + ".xp_to_this_level_hard", a.xp_to_this_level_hard,
            b.xp_to_this_level_hard);
    d.field(p + ".alcohol_max", a.alcohol_max, b.alcohol_max);
    d.field(p + ".trick_count", a.trick_count, b.trick_count);
    d.field(p + ".hand_limit", a.hand_limit, b.hand_limit);
    d.field(p + ".lp", a.lp, b.lp);
    d.field(p + ".soul_capacity", a.soul_capacity, b.soul_capacity);
    d.field(p + ".soul_variety", a.soul_variety, b.soul_variety);
  }

  d.field("key_items.size", lhs.key_items.size(), rhs.key_items.size());
  for (std::size_t i = 0;
       i < std::min(lhs.key_items.size(), rhs.key_items.size()); ++i) {
    const bar::KeyItemDef& a = lhs.key_items[i];
    const bar::KeyItemDef& b = rhs.key_items[i];
    const std::string p = "key_items[" + std::to_string(i) + "]";
    d.sv(p + ".key_item_id", a.key_item_id, b.key_item_id);
    d.sv(p + ".name_key", a.name_key, b.name_key);
    d.ints(p + ".unlock_drinks_on_first_grant",
           a.unlock_drinks_on_first_grant,
           b.unlock_drinks_on_first_grant);
    d.field(p + ".granted_on_fam_defeated_by_skill",
            a.granted_on_fam_defeated_by_skill,
            b.granted_on_fam_defeated_by_skill);
  }
  return d.equal;
}

} // namespace

std::string_view BarDataBundle::StringPool::intern(std::string value) {
  storage.push_back(std::move(value));
  return std::string_view(storage.back());
}

BarDataBundle::BarDataBundle() : pool_(std::make_unique<StringPool>()) {}
BarDataBundle::~BarDataBundle() = default;
BarDataBundle::BarDataBundle(BarDataBundle&&) noexcept = default;
BarDataBundle& BarDataBundle::operator=(BarDataBundle&&) noexcept = default;

std::string_view BarDataBundle::intern(std::string value) {
  return pool_->intern(std::move(value));
}

bool BarDataBundle::catalog_matches_default(
    std::vector<std::string>* differences) const {
  return catalogs_equal(catalog, bar::default_catalog(), differences);
}

bool catalogs_equal(const bar::RulesCatalog& lhs, const bar::RulesCatalog& rhs,
                    std::vector<std::string>* differences) {
  Differ differ;
  differ.out = differences;
  return compare_catalogs_impl(lhs, rhs, differ);
}

} // namespace dg::gameplay::bar_runtime
