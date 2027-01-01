#include "gameplay/data/model.h"

#include <algorithm>
#include <utility>

namespace dg::gameplay::data {

const char* skill_type_name(SkillType type) {
    switch (type) {
    case SkillType::Unknown:
        return "Unknown";
    case SkillType::ActiveSkill:
        return "ActiveSkill";
    case SkillType::BuffDebuff:
        return "BuffDebuff";
    case SkillType::Immediately:
        return "Immediately";
    }
    return "Unknown";
}

const char* rank_required_mode_name(RankRequiredAlcoholMode mode) {
    switch (mode) {
    case RankRequiredAlcoholMode::Absolute:
        return "Absolute";
    case RankRequiredAlcoholMode::OffsetFromAlcoholMax:
        return "OffsetFromAlcoholMax";
    }
    return "Absolute";
}

const char* skill_kind_name(SkillKind kind) {
    switch (kind) {
    case SkillKind::Unknown:
        return "Unknown";
    case SkillKind::Active:
        return "Active";
    case SkillKind::BuffDebuff:
        return "BuffDebuff";
    case SkillKind::DisabledPlaceholder:
        return "DisabledPlaceholder";
    }
    return "Unknown";
}

const char* fam_trick_category_name(FamTrickCategory category) {
    switch (category) {
    case FamTrickCategory::Unset:
        return "Unset";
    case FamTrickCategory::Rule:
        return "Rule";
    case FamTrickCategory::Bottle:
        return "Bottle";
    case FamTrickCategory::Card:
        return "Card";
    }
    return "Unset";
}

const char* weight_scaling_name(WeightScaling scaling) {
    switch (scaling) {
    case WeightScaling::None:
        return "None";
    case WeightScaling::FamAlcoholRatio:
        return "FamAlcoholRatio";
    case WeightScaling::FamAlcoholHalfDouble:
        return "FamAlcoholHalfDouble";
    }
    return "None";
}

SkillKind SkillItemData::kind() const {
    if (!is_enabled()) {
        return SkillKind::DisabledPlaceholder;
    }
    bool has_active = false;
    bool has_buff = false;
    for (const SkillDataEntry& entry : skill_data) {
        if (entry.value_type == SkillType::BuffDebuff) {
            has_buff = true;
        }
        if (entry.value_type == SkillType::ActiveSkill) {
            has_active = true;
        }
    }
    if (has_buff) {
        return SkillKind::BuffDebuff;
    }
    if (has_active) {
        return SkillKind::Active;
    }
    return SkillKind::Unknown;
}

const SkillRankData* SkillItemData::find_rank(int rank) const {
    for (const SkillDataEntry& entry : skill_data) {
        for (const SkillRankData& candidate : entry.ranks) {
            if (candidate.rank == rank) {
                return &candidate;
            }
        }
    }
    return nullptr;
}

const SkillEffectObject* SkillItemData::find_object(int index) const {
    const auto it = objects.find(index);
    return it == objects.end() ? nullptr : &it->second;
}

const SkillDataEntry* FamSkillData::primary_skill_data() const {
    for (const SkillDataEntry& entry : skill_data) {
        if (entry.value_type == SkillType::ActiveSkill) {
            return &entry;
        }
    }
    return skill_data.empty() ? nullptr : &skill_data.front();
}

const SkillRankData* FamSkillData::primary_rank() const {
    const SkillDataEntry* entry = primary_skill_data();
    if (!entry || entry->ranks.empty()) {
        return nullptr;
    }
    return &entry->ranks.front();
}

const PlayerLevelRow* PlayerLevelTable::find_level(int level) const {
    for (const PlayerLevelRow& row : rows) {
        if (row.level == level) {
            return &row;
        }
    }
    return nullptr;
}

const std::string* LocalizationTable::find(std::string_view key,
                                           std::string_view language) const {
    const auto entry_it = entries.find(std::string(key));
    if (entry_it == entries.end()) {
        return nullptr;
    }
    const auto lang_it = entry_it->second.find(std::string(language));
    return lang_it == entry_it->second.end() ? nullptr : &lang_it->second;
}

std::string asset_basename(std::string_view asset) {
    std::size_t start = asset.rfind('/');
    start = (start == std::string_view::npos) ? 0 : start + 1;
    std::size_t end = asset.find('.', start);
    if (end == std::string_view::npos) {
        end = asset.size();
    }
    return std::string(asset.substr(start, end - start));
}

bool asset_ref_matches(std::string_view ref, std::string_view full_asset) {
    if (ref.empty() || full_asset.empty()) {
        return false;
    }
    if (ref == full_asset) {
        return true;
    }
    const std::string ref_base = asset_basename(ref);
    const std::string full_base = asset_basename(full_asset);
    return !ref_base.empty() && ref_base == full_base;
}

void GameplayBundle::rebuild_indexes() {
    drink_id_index_.clear();
    drink_asset_index_.clear();
    skill_asset_index_.clear();
    enabled_skill_id_index_.clear();
    fam_id_index_.clear();
    fam_asset_index_.clear();
    key_id_index_.clear();
    key_asset_index_.clear();
    deck_asset_index_.clear();
    level_asset_index_.clear();

    for (std::size_t i = 0; i < drinks.size(); ++i) {
        drink_id_index_[drinks[i].drink_id] = i;
        drink_asset_index_[drinks[i].asset] = i;
        drink_asset_index_[drinks[i].asset_name] = i;
    }
    for (std::size_t i = 0; i < skill_items.size(); ++i) {
        skill_asset_index_[skill_items[i].asset] = i;
        skill_asset_index_[skill_items[i].asset_name] = i;
        if (skill_items[i].is_enabled()) {
            enabled_skill_id_index_[skill_items[i].skill_item_id] = i;
        }
    }
    for (std::size_t i = 0; i < fam_skills.size(); ++i) {
        fam_id_index_[fam_skills[i].skill_item_id] = i;
        fam_asset_index_[fam_skills[i].asset] = i;
        fam_asset_index_[fam_skills[i].asset_name] = i;
    }
    for (std::size_t i = 0; i < key_items.size(); ++i) {
        key_id_index_[key_items[i].key_item_id] = i;
        key_asset_index_[key_items[i].asset] = i;
        key_asset_index_[key_items[i].asset_name] = i;
    }
    for (std::size_t i = 0; i < deck_templates.size(); ++i) {
        deck_asset_index_[deck_templates[i].asset] = i;
        deck_asset_index_[deck_templates[i].asset_name] = i;
    }
    for (std::size_t i = 0; i < game_levels.size(); ++i) {
        level_asset_index_[game_levels[i].asset] = i;
        level_asset_index_[game_levels[i].asset_name] = i;
    }
}

const DrinkData* GameplayBundle::find_drink_by_id(int id) const {
    const auto it = drink_id_index_.find(id);
    return it == drink_id_index_.end() ? nullptr : &drinks[it->second];
}

const DrinkData* GameplayBundle::find_drink_by_asset(std::string_view asset) const {
    auto it = drink_asset_index_.find(std::string(asset));
    if (it == drink_asset_index_.end()) {
        it = drink_asset_index_.find(asset_basename(asset));
    }
    return it == drink_asset_index_.end() ? nullptr : &drinks[it->second];
}

const SkillItemData* GameplayBundle::find_skill_by_asset(std::string_view asset) const {
    auto it = skill_asset_index_.find(std::string(asset));
    if (it == skill_asset_index_.end()) {
        it = skill_asset_index_.find(asset_basename(asset));
    }
    return it == skill_asset_index_.end() ? nullptr : &skill_items[it->second];
}

const SkillItemData* GameplayBundle::find_enabled_skill_by_id(int id) const {
    const auto it = enabled_skill_id_index_.find(id);
    return it == enabled_skill_id_index_.end() ? nullptr : &skill_items[it->second];
}

const FamSkillData* GameplayBundle::find_fam_skill_by_id(int id) const {
    const auto it = fam_id_index_.find(id);
    return it == fam_id_index_.end() ? nullptr : &fam_skills[it->second];
}

const FamSkillData* GameplayBundle::find_fam_skill_by_asset(std::string_view asset) const {
    auto it = fam_asset_index_.find(std::string(asset));
    if (it == fam_asset_index_.end()) {
        it = fam_asset_index_.find(asset_basename(asset));
    }
    return it == fam_asset_index_.end() ? nullptr : &fam_skills[it->second];
}

const KeyItemData* GameplayBundle::find_key_item_by_id(std::string_view key_item_id) const {
    const auto it = key_id_index_.find(std::string(key_item_id));
    return it == key_id_index_.end() ? nullptr : &key_items[it->second];
}

const KeyItemData* GameplayBundle::find_key_item_by_asset(std::string_view asset) const {
    auto it = key_asset_index_.find(std::string(asset));
    if (it == key_asset_index_.end()) {
        it = key_asset_index_.find(asset_basename(asset));
    }
    return it == key_asset_index_.end() ? nullptr : &key_items[it->second];
}

const DeckTemplateData* GameplayBundle::find_deck_template_by_asset(
    std::string_view asset) const {
    auto it = deck_asset_index_.find(std::string(asset));
    if (it == deck_asset_index_.end()) {
        it = deck_asset_index_.find(asset_basename(asset));
    }
    return it == deck_asset_index_.end() ? nullptr : &deck_templates[it->second];
}

const GameLevelData* GameplayBundle::find_game_level_by_asset(
    std::string_view asset) const {
    auto it = level_asset_index_.find(std::string(asset));
    if (it == level_asset_index_.end()) {
        it = level_asset_index_.find(asset_basename(asset));
    }
    return it == level_asset_index_.end() ? nullptr : &game_levels[it->second];
}

const LocalizationTable* GameplayBundle::find_text_table(
    std::string_view name_or_asset) const {
    const std::string name(name_or_asset);
    for (const LocalizationTable& table : text_tables) {
        if (table.name == name || table.asset == name ||
            asset_basename(table.asset) == name) {
            return &table;
        }
    }
    return nullptr;
}

const std::string* GameplayBundle::text(std::string_view table_or_asset,
                                        std::string_view key,
                                        std::string_view language) const {
    const LocalizationTable* table = find_text_table(table_or_asset);
    if (!table) {
        return nullptr;
    }
    return table->find(key, language);
}

} // namespace dg::gameplay::data
