// Typed in-memory tables for the extracted Drunken Goddess gameplay data.
//
// Schema v1 mirrors the e08 GameplayExtractor JSON records (asset wrappers
// with canonicalized tagged properties) bundled under one versioned document.
// Optional fields stay std::optional so an omitted cooked property is never
// silently confused with an explicit zero/false value.
#pragma once

#include <cstddef>
#include <cstdint>
#include <map>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace dg::gameplay::data {

struct TextRef {
    std::string table; // e.g. "DA_LocalizeTextData_Drink"
    std::string key;   // e.g. "SYS_02BOT_10_00"
    bool literal = false;
    std::string literal_text;

    bool is_literal() const { return literal; }
    bool empty() const {
        return literal ? literal_text.empty() : (table.empty() || key.empty());
    }
};

struct AssetRef {
    std::string asset;
    std::string class_name;
    std::string export_name;

    bool empty() const { return asset.empty(); }
};

enum class SkillType : std::uint8_t {
    Unknown = 0,
    ActiveSkill,
    BuffDebuff,
    Immediately,
};

const char* skill_type_name(SkillType type);

enum class RankRequiredAlcoholMode : std::uint8_t {
    Absolute = 0,
    OffsetFromAlcoholMax,
};

const char* rank_required_mode_name(RankRequiredAlcoholMode mode);

enum class SkillKind : std::uint8_t {
    Unknown = 0,
    Active,
    BuffDebuff,
    DisabledPlaceholder,
};

const char* skill_kind_name(SkillKind kind);

enum class FamTrickCategory : std::uint8_t {
    Unset = 0,
    Rule,
    Bottle,
    Card,
};

const char* fam_trick_category_name(FamTrickCategory category);

// EBCS_FamSkillWeightScaling, decoded from the original shipping executable's
// UEnum entry table at VA 0x1478ea2c8 (3 records, evidence in
// analysis/parity/fix07_weight_scaling_enum.json):
//   None=0, FamAlcoholRatio=1, FamAlcoholHalfDouble=2.
// Native weight scaling 0x144ded240 consumes the enum value as its mode byte:
//   0 (None)                -> 1.0f
//   1 (FamAlcoholRatio)     -> clamp(f32(fam_alcohol)/f32(fam_alcohol_max),
//                              0, 1); 0.0f when fam_alcohol_max <= 0
//   2 (FamAlcoholHalfDouble)-> 2.0f when int64(fam_alcohol)*2 >=
//                              fam_alcohol_max and fam_alcohol_max > 0,
//                              else 1.0f
//   other                   -> 1.0f
// The shipped game_levels 03-05 assets serialize only None and
// FamAlcoholHalfDouble (9 entries: DA_FamSkillItem_0014 item and three combos
// in levels 03/04, plus the item in level 05); FamAlcoholRatio is defined by
// the original enum and handled by the loader/rules consumer.
enum class WeightScaling : std::uint8_t {
    None = 0,
    FamAlcoholRatio = 1,
    FamAlcoholHalfDouble = 2,
};

static_assert(static_cast<std::uint8_t>(WeightScaling::None) == 0,
              "EBCS_FamSkillWeightScaling::None must be 0");
static_assert(static_cast<std::uint8_t>(WeightScaling::FamAlcoholRatio) == 1,
              "EBCS_FamSkillWeightScaling::FamAlcoholRatio must be 1");
static_assert(
    static_cast<std::uint8_t>(WeightScaling::FamAlcoholHalfDouble) == 2,
    "EBCS_FamSkillWeightScaling::FamAlcoholHalfDouble must be 2");

const char* weight_scaling_name(WeightScaling scaling);

// ---------------------------------------------------------------------------
// Drinks (BCS_DrinkDataAsset, 12 records)
// ---------------------------------------------------------------------------

struct WeightedSkillRef {
    std::string skill_asset;
    double weight = 0.0;
};

struct DrinkData {
    std::string asset;
    std::string asset_name;
    int drink_id = 0;
    TextRef name;
    int alcohol = 0; // ABV / intoxication delta, may be negative (Water -3)
    std::optional<int> tp; // omitted on DA_Drink_0080
    bool draw_only_by_transform = false;
    bool ignore_per_glass_alcohol_effects = false;
    bool is_special = false;
    bool alcohol_follows_bartender = false;
    std::string icon_asset;
    std::vector<WeightedSkillRef> additional_skills;
    std::optional<std::string> additional_special_skill;
};

// ---------------------------------------------------------------------------
// Skill items (BCS_SkillItemDataAsset, 21 records: 10 active, 8 buff/debuff,
// 3 disabled legacy placeholders)
// ---------------------------------------------------------------------------

struct SkillEffectObject {
    int index = 0;
    std::string key;
    std::string name;
    std::string class_name;
    std::optional<double> event_magnitude;
    // Populated for BCS_SkillEffect_ActivateDirectorAbility_Fam objects only.
    std::string ability_name;
    std::string ability_class_kind;
    std::string ability_native_module;
    std::string ability_asset;
};

struct SkillRankData {
    int rank = 0;
    std::vector<int> effect_refs; // object indices in SkillItemData::objects
    TextRef description;
};

struct SkillDataEntry {
    SkillType key_type = SkillType::Unknown;
    std::vector<std::string> icon_assets;
    TextRef skill_name;
    SkillType value_type = SkillType::Unknown;
    bool force_move_to_select_glass = false;
    std::vector<SkillRankData> ranks;
    std::optional<AssetRef> skill_video;
    std::optional<AssetRef> skill_script;
    std::optional<AssetRef> reaction_script;
    std::optional<AssetRef> after_cheer_script;
};

struct SkillItemData {
    std::string asset;
    std::string asset_name;
    int skill_item_id = 0;
    TextRef item_name;
    std::string icon_asset;
    std::string description_image_asset;
    std::optional<double> description_image_scale;
    std::optional<bool> enabled; // omitted => true for V2; false on legacy assets
    std::optional<bool> special; // bIsSpecial (omitted on buff/debuff cards)
    std::optional<bool> can_select;
    bool auto_remove = false;
    std::optional<int> auto_remove_remain_turn;
    std::optional<int> random_draw_rate;
    std::optional<double> hand_count_draw_decay;
    std::optional<int> required_alcohol;
    std::vector<int> rank_required_alcohol;
    RankRequiredAlcoholMode rank_required_alcohol_mode =
        RankRequiredAlcoholMode::Absolute;
    bool requires_unopened_glass = false;
    bool no_fade_on_movie_finish = false;
    std::vector<SkillDataEntry> skill_data;
    std::map<int, SkillEffectObject> objects;

    bool is_enabled() const { return enabled.value_or(true); }
    bool is_special() const { return special.value_or(false); }
    bool can_select_card() const { return can_select.value_or(true); }
    SkillKind kind() const;
    const SkillRankData* find_rank(int rank) const;
    const SkillEffectObject* find_object(int index) const;
};

// ---------------------------------------------------------------------------
// Fam skill items / rules (BCS_FamSkillItemDataAsset, 19 records)
// ---------------------------------------------------------------------------

struct FamSkillEffect {
    int object_index = 0;
    std::string effect_class;
    std::string ability_class_kind;
    std::string ability_name;
    std::string ability_native_module;
    std::string ability_asset;
    std::optional<double> event_magnitude;
};

struct FamSkillData {
    std::string asset;
    std::string asset_name;
    int skill_item_id = 0;
    TextRef item_name;
    std::string icon_asset;
    bool has_cutin_category = false;
    FamTrickCategory cutin_category = FamTrickCategory::Unset;
    std::optional<bool> enabled; // omitted => true; false on 0005/0010/0016
    std::optional<int> required_unlocked_special_drink_count;
    std::vector<std::string> required_unlocked_drinks;
    std::optional<int> required_fam_alcohol_percent;
    std::vector<SkillDataEntry> skill_data;
    std::vector<FamSkillEffect> effects;

    bool is_enabled() const { return enabled.value_or(true); }
    const SkillDataEntry* primary_skill_data() const;
    const SkillRankData* primary_rank() const;
};

// ---------------------------------------------------------------------------
// Key items, deck templates, game levels, main rule, player levels, text
// ---------------------------------------------------------------------------

struct KeyItemData {
    std::string asset;
    std::string asset_name;
    std::string key_item_id;
    TextRef name;
    TextRef description;
    std::string display_spot_id;
    std::string icon_asset;
    std::vector<std::string> unlock_drinks_on_first_grant;
    std::optional<std::string> grant_on_fam_defeated_by;
};

struct DeckTemplateData {
    std::string asset;
    std::string asset_name;
    std::optional<int> rate;
    std::optional<int> strong_drink_count;
    std::optional<int> weak_drink_count;
};

struct RoundData {
    int internal_level = 0;
    int fam_table_level = 0;
    int fam_alcohol_max = 0;
    int reroll_cost_base_override = 0;
};

struct AdvanceCondition {
    bool enabled = false;
    bool require_script_approval = false;
    std::vector<std::string> required_key_items;
    std::optional<int> required_level_win_count;
};

struct BattleBgmEntry {
    int min_alcohol = 0;
    std::string sound_asset;
};

struct FamSkillEntry {
    std::string skill_item;
    double weight = 0.0;
    WeightScaling weight_scaling = WeightScaling::None;
    int change_cost = 0;
};

struct FamSkillCombo {
    bool random_pair = false;
    std::optional<std::string> skill_item;
    std::optional<std::string> partner_skill_item;
    double weight = 0.0;
    WeightScaling weight_scaling = WeightScaling::None;
    int change_cost = 0;
};

struct KeyItemsReturnedOnWin {
    int level_win_count = 0;
    std::vector<std::string> key_items;
};

struct GameLevelData {
    std::string asset;
    std::string asset_name;
    std::optional<int> level_index;
    std::optional<int> reroll_cost_base;
    std::vector<RoundData> rounds;
    AdvanceCondition advance_condition;
    std::vector<BattleBgmEntry> battle_bgm_by_alcohol;
    std::string search_bgm_asset;
    std::vector<FamSkillEntry> fam_skill_items;
    std::optional<double> fam_skill_combo_base_chance;
    std::vector<FamSkillCombo> fam_skill_combos;
    std::vector<std::string> key_items_lost_on_level_start;
    std::vector<KeyItemsReturnedOnWin> key_items_returned_on_win;
};

struct ComboWeightMultiplier {
    std::string skill_item;
    double multiplier = 1.0;
};

struct HardModifiers {
    std::vector<std::string> fam_skills_ignoring_fam_alcohol_condition;
    std::vector<ComboWeightMultiplier> fam_skill_combo_weight_multipliers;
    double fam_alcohol_max_multiplier = 1.0;
};

struct DrinkTransformRule {
    std::string source_type; // enum-shaped string, e.g. ...::SpecificDrink
    std::optional<std::string> source_drink;
    std::string source_alcohol_type; // e.g. ...::Weak
    std::string target_drink;
    int rate = 0;
    bool require_target_unlocked = false;
};

struct DrinkDeckPattern {
    int strong_drink_count = 0;
    int weak_drink_count = 0;
    int weight = 0;
};

struct MainGameRuleData {
    std::string asset;
    std::string asset_name;
    int initial_alcohol_max = 0;
    std::vector<std::string> initial_unlocked_drinks;
    std::vector<std::string> game_level_assets;
    std::string player_level_data_table;
    std::vector<DrinkDeckPattern> drink_deck_patterns;
    std::vector<DrinkTransformRule> drink_transform_rules;
    std::vector<std::string> fam_skill_item_assets;
    std::string check_skill_item;
    int max_search_available_count = 0;
    int search_available_count_denominator = 0;
    std::vector<std::string> escape_special_souls;
    std::string self_destruct_trick;
    int self_destruct_use_count = 0;
    HardModifiers hard_modifiers;
};

struct PlayerLevelRow {
    int level = 0;
    int xp_to_this_level = 0;
    int xp_to_this_level_hard = 0;
    int alcohol_max = 0;
    int trick_count = 0;
    int hand_limit = 0;
    int lp = 0;
    int soul_capacity = 0;
    int soul_variety = 0;
};

struct PlayerLevelTable {
    std::string asset;
    std::string name;
    std::string row_struct;
    int declared_row_count = 0;
    std::vector<PlayerLevelRow> rows; // sorted ascending by level

    const PlayerLevelRow* find_level(int level) const;
};

struct LocalizationTable {
    std::string asset;
    std::string name;
    std::vector<std::string> languages;
    // entry key -> language -> text; lookup never invents a fallback language.
    std::map<std::string, std::map<std::string, std::string>> entries;

    const std::string* find(std::string_view key, std::string_view language) const;
};

struct GameplayBundle {
    int schema_version = 0;
    std::vector<DrinkData> drinks;
    std::vector<SkillItemData> skill_items;
    std::vector<FamSkillData> fam_skills;
    std::vector<KeyItemData> key_items;
    std::vector<DeckTemplateData> deck_templates;
    std::vector<GameLevelData> game_levels;
    bool has_main_game_rule = false;
    MainGameRuleData main_game_rule;
    bool has_player_levels = false;
    PlayerLevelTable player_levels;
    std::vector<LocalizationTable> text_tables;

    void rebuild_indexes();

    const DrinkData* find_drink_by_id(int id) const;
    const DrinkData* find_drink_by_asset(std::string_view asset) const;
    const SkillItemData* find_skill_by_asset(std::string_view asset) const;
    // Returns only enabled (V2) skills; disabled legacy placeholders 0006-0008
    // reuse IDs 6-8 and must never shadow DA_SkillItemV2_0006..0008.
    const SkillItemData* find_enabled_skill_by_id(int id) const;
    const FamSkillData* find_fam_skill_by_id(int id) const;
    const FamSkillData* find_fam_skill_by_asset(std::string_view asset) const;
    const KeyItemData* find_key_item_by_id(std::string_view key_item_id) const;
    const KeyItemData* find_key_item_by_asset(std::string_view asset) const;
    const DeckTemplateData* find_deck_template_by_asset(std::string_view asset) const;
    const GameLevelData* find_game_level_by_asset(std::string_view asset) const;
    const LocalizationTable* find_text_table(std::string_view name_or_asset) const;
    const std::string* text(std::string_view table_or_asset,
                             std::string_view key,
                             std::string_view language) const;

private:
    std::map<int, std::size_t> drink_id_index_;
    std::map<std::string, std::size_t> drink_asset_index_;
    std::map<std::string, std::size_t> skill_asset_index_;
    std::map<int, std::size_t> enabled_skill_id_index_;
    std::map<int, std::size_t> fam_id_index_;
    std::map<std::string, std::size_t> fam_asset_index_;
    std::map<std::string, std::size_t> key_id_index_;
    std::map<std::string, std::size_t> key_asset_index_;
    std::map<std::string, std::size_t> deck_asset_index_;
    std::map<std::string, std::size_t> level_asset_index_;
};

// Full asset path `/Game/.../DA_X` or `/Game/.../DA_X.DA_X` -> `DA_X`.
std::string asset_basename(std::string_view asset);

// True when reference matches full asset path/name or its basename.
bool asset_ref_matches(std::string_view ref, std::string_view full_asset);

} // namespace dg::gameplay::data
