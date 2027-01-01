// p16 agent-12: isolated session adapter for the recovered Fam runtime.
#include "gameplay/p16_agent12_fam_session.h"

#include <cmath>
#include <limits>
#include <map>
#include <utility>

namespace dg::gameplay::session::p16_agent12 {

// Generated from analysis/gameplay/extracted/data/game_levels.json (cooked
// DA_GameLevel_01..05) with dossier defaults from fam_runtime_recovered.json.
// Regenerate with: python tools/gameplay/gen_p16_agent12_fam_levels.py --write
#include "gameplay/p16_agent12_fam_levels_data.inc"

const CookedFamLevel* find_cooked_fam_level(int level_index) {
  for (const CookedFamLevel& level : cooked_fam_levels()) {
    if (level.level_index == level_index) {
      return &level;
    }
  }
  return nullptr;
}

bool fam_hard_modifiers_active(int game_level_index, bool difficulty_hard) {
  if (difficulty_hard) {
    return true;
  }
  // 0x144e0ab30: serialized HardModifiers on the final game level
  // (levelIndex == GameLevelDatas count) or when +0x254==1.
  const int level_count = static_cast<int>(fam::recovered_game_levels().size());
  return level_count > 1 && game_level_index == level_count;
}

FamSessionDeck build_fam_session_deck(int game_level_index,
                                      bool hard_modifiers_active_in) {
  FamSessionDeck out;
  const CookedFamLevel* level = find_cooked_fam_level(game_level_index);
  if (level == nullptr) {
    return out;
  }
  out.level_found = true;
  out.level_index = level->level_index;
  out.combo_chance = level->fam_skill_combo_base_chance;
  out.random_pair_cost_percent = level->random_fam_skill_pair_cost_percent;
  out.difficulty.combo_chance = level->fam_skill_combo_base_chance;

  // Native level items are asset pointers (weight entries reference the data
  // asset), so duplicate ids would collapse in the selector; the cooked decks
  // have no duplicates. Keep the first index if a future deck repeats an id.
  std::map<int, int> index_by_id;
  out.items.reserve(level->items.size());
  for (const CookedFamLevelItem& cooked : level->items) {
    fam::FamSelectorItem item;
    item.id = cooked.item_id;
    item.weight = cooked.weight;
    item.weight_scaling = cooked.weight_scaling;
    item.change_cost = cooked.change_cost;
    const fam::RecoveredFamSkillItem* recovered =
        fam::find_recovered_fam_skill_item(cooked.item_id);
    if (recovered != nullptr) {
      item.enabled = recovered->enabled;
      item.cutin_category = recovered->cutin_category;
      item.required_fam_alcohol_percent = recovered->required_fam_alcohol_percent;
      item.required_unlocked_special_drink_count =
          recovered->required_unlocked_special_drink_count;
      item.required_unlocked_drink_ids = recovered->required_unlocked_drink_ids;
    } else {
      // Missing catalog asset: native soft-pointer resolution yields no
      // selectable item. Keep the slot/weight so combo indices stay aligned.
      item.enabled = false;
    }
    const int index = static_cast<int>(out.items.size());
    out.items.push_back(std::move(item));
    if (index_by_id.find(cooked.item_id) == index_by_id.end()) {
      index_by_id[cooked.item_id] = index;
    }
  }

  out.combos.reserve(level->combos.size());
  for (const CookedFamLevelCombo& cooked : level->combos) {
    fam::FamSelectorCombo combo;
    combo.b_random_pair = cooked.random_pair;
    combo.weight = cooked.weight;
    combo.weight_scaling = cooked.weight_scaling;
    combo.change_cost = cooked.change_cost;
    if (!cooked.random_pair) {
      if (cooked.item_id > 0) {
        const auto it = index_by_id.find(cooked.item_id);
        if (it != index_by_id.end()) {
          combo.item_index = it->second;
        }
      }
      if (cooked.partner_id > 0) {
        const auto it = index_by_id.find(cooked.partner_id);
        if (it != index_by_id.end()) {
          combo.partner_index = it->second;
        }
      }
    }
    out.combos.push_back(combo);
  }

  if (hard_modifiers_active_in) {
    const fam::RecoveredMainGameRule& rule = fam::recovered_main_game_rule();
    out.difficulty.ignore_ids = rule.ignore_alcohol_condition_ids;
    for (const auto& entry : rule.combo_weight_multipliers) {
      out.difficulty.combo_weight_mult[entry.skill_item_id] = entry.multiplier;
    }
    // RecoveredMainGameRule exposes no serialized FamSkillWeightMultipliers
    // entries; the shipped HardModifiers only serialize the two arrays above
    // and FamAlcoholMaxMultiplier, so item_weight_mult stays empty.
  }
  return out;
}

std::vector<fam::FamUnlockedDrink> build_fam_unlocked_drinks(
    const std::vector<int>& unlocked_drink_ids) {
  std::vector<fam::FamUnlockedDrink> out;
  out.reserve(unlocked_drink_ids.size());
  for (int drink_id : unlocked_drink_ids) {
    fam::FamUnlockedDrink drink;
    drink.drink_id = drink_id;
    drink.enabled = true;
    const fam::RecoveredDrink* recovered = fam::find_recovered_drink(drink_id);
    if (recovered != nullptr) {
      drink.is_special = recovered->is_special;
      drink.draw_only_by_transform = recovered->draw_only_by_transform;
    }
    out.push_back(drink);
  }
  return out;
}

FamSessionSelectionResult select_fam_session_skill(
    const FamSessionSelectionInput& input) {
  FamSessionSelectionResult out;
  out.level_index = input.game_level_index;
  const FamSessionDeck deck = build_fam_session_deck(
      input.game_level_index,
      fam_hard_modifiers_active(input.game_level_index, input.difficulty_hard));
  out.level_found = deck.level_found;
  if (!deck.level_found) {
    out.error = "no_level";
    return out;
  }
  const std::vector<fam::FamUnlockedDrink> unlocked =
      build_fam_unlocked_drinks(input.unlocked_drink_ids);
  fam::FamSelectorParams params;
  params.force_combo_attempt = input.force_combo_attempt;
  params.rand15_combo = input.rand15_combo;
  params.rand15_single = input.rand15_single;
  const fam::FamSelectorResult picked = fam::select_fam_skill(
      deck.items, deck.combos, unlocked, input.fam_intoxication,
      input.fam_alcohol_max, deck.difficulty, params);
  if (!picked.item_id.has_value() || *picked.item_id <= 0) {
    out.error = "no_eligible_rule";
    return out;
  }
  out.ok = true;
  out.rule_id = *picked.item_id;
  out.partner_id = picked.partner_id.value_or(0);
  out.is_combo = picked.is_combo;
  out.combo_cost = picked.combo_cost;
  return out;
}

FamSessionActivationResult apply_fam_session_rule_activation(
    int rule_id, int fam_intoxication_before,
    const std::function<int(int, int)>& divide_round) {
  FamSessionActivationResult out;
  out.rule_id = rule_id;
  out.fam_intoxication_before = fam_intoxication_before;
  out.fam_intoxication_after = fam_intoxication_before;
  const fam::RecoveredFamSkillItem* item =
      fam::find_recovered_fam_skill_item(rule_id);
  if (item == nullptr) {
    out.error = "unknown_rule";
    return out;
  }
  if (!item->enabled) {
    out.error = "disabled_rule";
    return out;
  }
  out.valid = true;
  // Rule 0006 ("Femme's intoxication is halved, and Astaquila ..."): the
  // activation-time halving is inherited from the original behavior model;
  // the GA_FamSkillEffect_Astakila_C Blueprint body is not decompiled (gap 1).
  if (rule_id == 6) {
    out.halved_fam_intoxication = true;
    out.fam_intoxication_after =
        divide_round ? divide_round(fam_intoxication_before, 2)
                     : fam_intoxication_before / 2;
  }
  return out;
}

int fam_session_rule_coin_multiplier(int rule_id) {
  const fam::RecoveredFamSkillItem* item =
      fam::find_recovered_fam_skill_item(rule_id);
  if (item == nullptr || !item->enabled) {
    return 1;
  }
  int multiplier = 1;
  for (const fam::RecoveredFamSkillEffect& effect : item->effects) {
    if (effect.ability_class != "BCS_FamSkillAbility_MultiplyCostCoin" ||
        !effect.has_magnitude || !std::isfinite(effect.magnitude)) {
      continue;
    }
    const long long rounded = std::llround(effect.magnitude);
    if (rounded > 0 && rounded <= std::numeric_limits<int>::max()) {
      multiplier = static_cast<int>(rounded);
    }
  }
  return multiplier;
}

}  // namespace dg::gameplay::session::p16_agent12
