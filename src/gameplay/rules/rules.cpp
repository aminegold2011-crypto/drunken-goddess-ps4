#include "gameplay/rules/rules.h"

#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdint>

namespace dg::gameplay::rules {

namespace {

bool matches_asset(const std::string& ref, const std::string& asset,
                   const std::string& asset_name) {
    return data::asset_ref_matches(ref, asset) ||
           (!asset_name.empty() && data::asset_ref_matches(ref, asset_name));
}

bool same_asset(const std::string& lhs, const std::string& rhs) {
    return data::asset_ref_matches(lhs, rhs) ||
           data::asset_ref_matches(rhs, lhs);
}

} // namespace

// ---------------------------------------------------------------------------
// Drinks
// ---------------------------------------------------------------------------

bool drink_is_deck_eligible(const DrinkData& drink) {
    return !drink.draw_only_by_transform;
}

std::optional<int> drink_tp(const DrinkData& drink) {
    return drink.tp;
}

int drink_alcohol_static(const DrinkData& drink) {
    return drink.alcohol;
}

bool key_item_unlocks_drink(const data::KeyItemData& key_item,
                            const DrinkData& drink) {
    for (const std::string& ref : key_item.unlock_drinks_on_first_grant) {
        if (matches_asset(ref, drink.asset, drink.asset_name)) {
            return true;
        }
    }
    return false;
}

// ---------------------------------------------------------------------------
// Drink transforms
// ---------------------------------------------------------------------------

bool drink_transform_source_matches(const data::DrinkTransformRule& rule,
                                    const DrinkData& source) {
    if (rule.source_type !=
        "EBCS_DrinkTransformSourceType::SpecificDrink") {
        return false;
    }
    if (rule.source_alcohol_type != "EBCS_DrinkAlcoholType::Weak") {
        return false;
    }
    if (!rule.source_drink) {
        return false;
    }
    return matches_asset(*rule.source_drink, source.asset, source.asset_name);
}

bool drink_transform_target_allowed(const data::DrinkTransformRule& rule,
                                    bool target_unlocked) {
    return !rule.require_target_unlocked || target_unlocked;
}

bool drink_transform_triggered(const data::DrinkTransformRule& rule,
                               int roll_0_to_99) {
    if (roll_0_to_99 < 0 || roll_0_to_99 >= kDrinkTransformRateScale) {
        return false;
    }
    return roll_0_to_99 < rule.rate;
}

std::optional<std::string> resolve_drink_transform_target(
    const MainGameRuleData& rule, const DrinkData& source,
    bool target_unlocked, int roll_0_to_99) {
    for (const data::DrinkTransformRule& transform :
         rule.drink_transform_rules) {
        if (!drink_transform_source_matches(transform, source)) {
            continue;
        }
        if (!drink_transform_target_allowed(transform, target_unlocked)) {
            continue;
        }
        if (!drink_transform_triggered(transform, roll_0_to_99)) {
            continue;
        }
        return transform.target_drink;
    }
    return std::nullopt;
}

// ---------------------------------------------------------------------------
// Deck templates / patterns
// ---------------------------------------------------------------------------

int deck_template_card_count(const data::DeckTemplateData& deck) {
    return deck.strong_drink_count.value_or(0) +
           deck.weak_drink_count.value_or(0);
}

int deck_pattern_total_weight(const MainGameRuleData& rule) {
    int total = 0;
    for (const data::DrinkDeckPattern& pattern : rule.drink_deck_patterns) {
        total += pattern.weight;
    }
    return total;
}

int deck_pattern_weight_for_counts(const MainGameRuleData& rule,
                                   int strong_drink_count,
                                   int weak_drink_count) {
    int total = 0;
    for (const data::DrinkDeckPattern& pattern : rule.drink_deck_patterns) {
        if (pattern.strong_drink_count == strong_drink_count &&
            pattern.weak_drink_count == weak_drink_count) {
            total += pattern.weight;
        }
    }
    return total;
}

std::optional<std::pair<int, int>> choose_deck_pattern(
    const MainGameRuleData& rule, double roll_0_to_total) {
    const int total = deck_pattern_total_weight(rule);
    if (total <= 0 || !(roll_0_to_total >= 0.0) ||
        !(roll_0_to_total < static_cast<double>(total))) {
        return std::nullopt;
    }
    double cumulative = 0.0;
    for (const data::DrinkDeckPattern& pattern : rule.drink_deck_patterns) {
        cumulative += static_cast<double>(pattern.weight);
        if (roll_0_to_total < cumulative) {
            return std::make_pair(pattern.strong_drink_count,
                                  pattern.weak_drink_count);
        }
    }
    return std::nullopt;
}

// ---------------------------------------------------------------------------
// Skill items
// ---------------------------------------------------------------------------

bool skill_card_is_selectable(const SkillItemData& skill) {
    return skill.is_enabled() && skill.can_select_card();
}

std::optional<int> skill_rank_required_alcohol(const SkillItemData& skill,
                                               int rank_index,
                                               int player_alcohol_max) {
    if (rank_index < 0 ||
        static_cast<std::size_t>(rank_index) >=
            skill.rank_required_alcohol.size()) {
        return std::nullopt;
    }
    const int stored = skill.rank_required_alcohol[static_cast<std::size_t>(
        rank_index)];
    if (skill.rank_required_alcohol_mode ==
        data::RankRequiredAlcoholMode::OffsetFromAlcoholMax) {
        return player_alcohol_max + stored;
    }
    return stored;
}

bool skill_rank_unlocked_by_alcohol(const SkillItemData& skill,
                                    int rank_index, int current_alcohol,
                                    int player_alcohol_max) {
    const std::optional<int> required =
        skill_rank_required_alcohol(skill, rank_index, player_alcohol_max);
    return required && current_alcohol >= *required;
}

double drink_additional_skill_weight_total(const DrinkData& drink) {
    double total = 0.0;
    for (const data::WeightedSkillRef& entry : drink.additional_skills) {
        total += entry.weight;
    }
    return total;
}

std::optional<std::string> choose_drink_additional_skill(
    const DrinkData& drink, double roll_0_to_total) {
    const double total = drink_additional_skill_weight_total(drink);
    if (!(total > 0.0) || !(roll_0_to_total >= 0.0) ||
        !(roll_0_to_total < total)) {
        return std::nullopt;
    }
    double cumulative = 0.0;
    for (const data::WeightedSkillRef& entry : drink.additional_skills) {
        if (!(entry.weight > 0.0)) {
            continue;
        }
        cumulative += entry.weight;
        if (roll_0_to_total < cumulative) {
            return entry.skill_asset;
        }
    }
    return std::nullopt;
}

std::optional<double> skill_draw_weight_hypothesis(const SkillItemData& skill,
                                                   int hand_count) {
    if (!skill.random_draw_rate || hand_count < 0) {
        return std::nullopt;
    }
    const double base = static_cast<double>(*skill.random_draw_rate);
    const double decay = skill.hand_count_draw_decay.value_or(1.0);
    return base * std::pow(decay, static_cast<double>(hand_count));
}

// ---------------------------------------------------------------------------
// Fam skills
// ---------------------------------------------------------------------------

bool fam_skill_ignores_alcohol_condition(const MainGameRuleData& rule,
                                         const FamSkillData& fam,
                                         bool hard_mode) {
    if (!hard_mode) {
        return false;
    }
    for (const std::string& ref :
         rule.hard_modifiers.fam_skills_ignoring_fam_alcohol_condition) {
        if (matches_asset(ref, fam.asset, fam.asset_name)) {
            return true;
        }
    }
    return false;
}

bool fam_skill_requirements_met(const GameplayBundle& bundle,
                                const FamSkillData& fam,
                                const FamAvailabilityContext& context,
                                const MainGameRuleData* main_rule) {
    (void)bundle;
    if (fam.required_unlocked_special_drink_count &&
        context.unlocked_special_drink_count <
            *fam.required_unlocked_special_drink_count) {
        return false;
    }
    for (const std::string& required : fam.required_unlocked_drinks) {
        bool unlocked = false;
        for (const std::string& owned : context.unlocked_drink_assets) {
            if (same_asset(required, owned)) {
                unlocked = true;
                break;
            }
        }
        if (!unlocked) {
            return false;
        }
    }
    if (fam.required_fam_alcohol_percent) {
        const bool ignore = main_rule &&
                            fam_skill_ignores_alcohol_condition(
                                *main_rule, fam, context.hard_mode);
        if (!ignore && context.fam_alcohol_percent <
                           *fam.required_fam_alcohol_percent) {
            return false;
        }
    }
    return true;
}

bool fam_skill_enabled_flag(const FamSkillData& fam) {
    return fam.is_enabled();
}

bool fam_skill_in_level_pool(const GameLevelData& level,
                             const FamSkillData& fam) {
    for (const data::FamSkillEntry& entry : level.fam_skill_items) {
        if (matches_asset(entry.skill_item, fam.asset, fam.asset_name)) {
            return true;
        }
    }
    return false;
}

bool fam_skill_in_main_rule_list(const MainGameRuleData& rule,
                                 const FamSkillData& fam) {
    for (const std::string& ref : rule.fam_skill_item_assets) {
        if (matches_asset(ref, fam.asset, fam.asset_name)) {
            return true;
        }
    }
    return false;
}

std::vector<std::string> fam_skill_effect_ability_names(
    const FamSkillData& fam) {
    std::vector<std::string> names;
    names.reserve(fam.effects.size());
    for (const data::FamSkillEffect& effect : fam.effects) {
        if (!effect.ability_name.empty()) {
            names.push_back(effect.ability_name);
        }
    }
    return names;
}

double fam_combo_weight_multiplier(const MainGameRuleData& rule,
                                   const FamSkillCombo& combo,
                                   bool hard_mode) {
    if (!hard_mode) {
        return 1.0;
    }
    double multiplier = 1.0;
    for (const data::ComboWeightMultiplier& entry :
         rule.hard_modifiers.fam_skill_combo_weight_multipliers) {
        const bool first_matches =
            combo.skill_item &&
            data::asset_ref_matches(*combo.skill_item, entry.skill_item);
        const bool partner_matches =
            combo.partner_skill_item &&
            data::asset_ref_matches(*combo.partner_skill_item,
                                    entry.skill_item);
        if (first_matches || partner_matches) {
            multiplier *= entry.multiplier;
        }
    }
    return multiplier;
}

// Recovered from native WeightScaling 0x144ded240 (p08). The mode byte is the
// EBCS_FamSkillWeightScaling value decoded from the original executable UEnum
// table (VA 0x1478ea2c8): None=0, FamAlcoholRatio=1, FamAlcoholHalfDouble=2.
// The mode byte is masked with 0xFF and the intermediate ratio is computed in
// float32.
double fam_weight_scaling_multiplier(data::WeightScaling scaling,
                                     int fam_alcohol, int fam_alcohol_max) {
    const int mode = static_cast<int>(
        static_cast<std::uint8_t>(static_cast<unsigned int>(scaling)));
    if (mode == 0) {  // WeightScaling::None
        return 1.0;
    }
    if (mode == 1) {  // WeightScaling::FamAlcoholRatio
        if (fam_alcohol_max <= 0) {
            return 0.0;
        }
        const float ratio =
            static_cast<float>(fam_alcohol) / static_cast<float>(fam_alcohol_max);
        return static_cast<double>(std::min(std::max(ratio, 0.0f), 1.0f));
    }
    if (mode == 2) {  // WeightScaling::FamAlcoholHalfDouble
        if (fam_alcohol_max <= 0) {
            return 1.0;
        }
        return static_cast<std::int64_t>(fam_alcohol) * 2 >= fam_alcohol_max
                   ? 2.0
                   : 1.0;
    }
    return 1.0;
}

double fam_combo_effective_weight(const MainGameRuleData& rule,
                                  const FamSkillCombo& combo, bool hard_mode,
                                  int fam_alcohol, int fam_alcohol_max) {
    return combo.weight *
           fam_weight_scaling_multiplier(combo.weight_scaling, fam_alcohol,
                                         fam_alcohol_max) *
           fam_combo_weight_multiplier(rule, combo, hard_mode);
}

double fam_skill_entry_effective_weight(const data::FamSkillEntry& entry,
                                        int fam_alcohol, int fam_alcohol_max) {
    return entry.weight *
           fam_weight_scaling_multiplier(entry.weight_scaling, fam_alcohol,
                                         fam_alcohol_max);
}

// ---------------------------------------------------------------------------
// Game levels
// ---------------------------------------------------------------------------

std::optional<int> level_round_reroll_cost(const GameLevelData& level,
                                           const RoundData& round) {
    if (round.reroll_cost_base_override > 0) {
        return round.reroll_cost_base_override;
    }
    if (level.reroll_cost_base) {
        return *level.reroll_cost_base;
    }
    return std::nullopt;
}

double level_round_fam_alcohol_max(const MainGameRuleData& rule,
                                   const RoundData& round, bool hard_mode) {
    const double multiplier =
        hard_mode ? rule.hard_modifiers.fam_alcohol_max_multiplier : 1.0;
    return static_cast<double>(round.fam_alcohol_max) * multiplier;
}

const data::BattleBgmEntry* select_battle_bgm(const GameLevelData& level,
                                              int alcohol) {
    const data::BattleBgmEntry* selected = nullptr;
    for (const data::BattleBgmEntry& entry : level.battle_bgm_by_alcohol) {
        if (entry.min_alcohol <= alcohol &&
            (selected == nullptr ||
             entry.min_alcohol >= selected->min_alcohol)) {
            selected = &entry;
        }
    }
    return selected;
}

AdvanceCheck check_level_advance(const GameLevelData& level,
                                 const AdvanceContext& context) {
    AdvanceCheck result;
    const data::AdvanceCondition& condition = level.advance_condition;
    result.enabled = condition.enabled;

    for (const std::string& required : condition.required_key_items) {
        bool owned = false;
        for (const std::string& candidate : context.owned_key_item_assets) {
            if (same_asset(required, candidate)) {
                owned = true;
                break;
            }
        }
        if (!owned) {
            result.key_items_met = false;
            result.missing_key_items = true;
            break;
        }
    }
    if (condition.required_level_win_count &&
        context.level_win_count < *condition.required_level_win_count) {
        result.win_count_met = false;
        result.missing_wins = true;
    }
    if (condition.require_script_approval && !context.script_approved) {
        result.script_approval_met = false;
        result.missing_script_approval = true;
    }
    return result;
}

std::vector<std::string> level_start_lost_key_items(
    const GameLevelData& level, const std::vector<std::string>& owned) {
    std::vector<std::string> lost;
    for (const std::string& lost_ref :
         level.key_items_lost_on_level_start) {
        for (const std::string& candidate : owned) {
            if (same_asset(lost_ref, candidate)) {
                lost.push_back(lost_ref);
                break;
            }
        }
    }
    return lost;
}

std::vector<std::string> level_win_returned_key_items(
    const GameLevelData& level, int level_win_count) {
    std::vector<std::string> returned;
    if (level_win_count < 0) {
        return returned;
    }
    for (const data::KeyItemsReturnedOnWin& entry :
         level.key_items_returned_on_win) {
        if (entry.level_win_count > level_win_count) {
            continue;
        }
        for (const std::string& ref : entry.key_items) {
            bool duplicate = false;
            for (const std::string& existing : returned) {
                if (same_asset(existing, ref)) {
                    duplicate = true;
                    break;
                }
            }
            if (!duplicate) {
                returned.push_back(ref);
            }
        }
    }
    return returned;
}

// ---------------------------------------------------------------------------
// Player progression
// ---------------------------------------------------------------------------

const PlayerLevelRow* player_level_for_xp(const PlayerLevelTable& table, int xp,
                                          bool hard_mode) {
    const PlayerLevelRow* selected = nullptr;
    for (const PlayerLevelRow& row : table.rows) {
        const int threshold =
            hard_mode ? row.xp_to_this_level_hard : row.xp_to_this_level;
        if (threshold <= xp) {
            selected = &row;
        }
    }
    return selected;
}

std::optional<int> player_alcohol_max_for_level(const PlayerLevelTable& table,
                                                int level) {
    const PlayerLevelRow* row = table.find_level(level);
    if (!row) {
        return std::nullopt;
    }
    return row->alcohol_max;
}

// ---------------------------------------------------------------------------
// Localization
// ---------------------------------------------------------------------------

TextLookup lookup_localized_text(const GameplayBundle& bundle,
                                 const data::TextRef& ref,
                                 std::string_view language) {
    TextLookup result;
    if (ref.literal) {
        if (!ref.literal_text.empty()) {
            result.text = &ref.literal_text;
        }
        return result;
    }
    return lookup_localized_text(bundle, ref.table, ref.key, language);
}

TextLookup lookup_localized_text(const GameplayBundle& bundle,
                                 std::string_view table_or_asset,
                                 std::string_view key,
                                 std::string_view language) {
    TextLookup result;
    const data::LocalizationTable* table =
        bundle.find_text_table(table_or_asset);
    if (!table) {
        result.missing_table = true;
        return result;
    }
    if (key.empty()) {
        result.missing_key = true;
        return result;
    }
    result.text = table->find(key, language);
    if (result.text) {
        return result;
    }
    const bool has_entry =
        table->entries.find(std::string(key)) != table->entries.end();
    if (!has_entry) {
        result.missing_key = true;
    } else {
        result.missing_language = true;
    }
    return result;
}

} // namespace dg::gameplay::rules
