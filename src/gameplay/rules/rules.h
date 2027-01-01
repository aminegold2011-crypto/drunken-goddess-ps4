// Pure deterministic gameplay rules derived from the extracted data (r03).
//
// Every rule here is a pure function over the typed tables in
// gameplay/data/model.h.  No engine state, clocks, RNG state or file I/O is
// touched: callers supply explicit contexts and 0..99 style rolls, which makes
// the behavior reproducible on host and PS4 and unit-testable.
//
// Evidence confidence labels used in comments:
//   [confirmed]  field names/values and the mapping to the rule are directly
//                observed in analysis/gameplay/extracted JSON.
//   [hypothesis] behavior is inferred from field naming/structure; the native
//                consumer code was not observed. Flagged so it can be replaced
//                once native semantics are recovered.
//   [unresolved] the extracted data lacks the value/formula. Functions return
//                std::nullopt / empty instead of inventing a default.
#pragma once

#include <optional>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "gameplay/data/model.h"

namespace dg::gameplay::rules {

using data::DrinkData;
using data::FamSkillCombo;
using data::FamSkillData;
using data::GameLevelData;
using data::GameplayBundle;
using data::MainGameRuleData;
using data::PlayerLevelRow;
using data::PlayerLevelTable;
using data::RoundData;
using data::SkillItemData;

// ---------------------------------------------------------------------------
// Drinks
// ---------------------------------------------------------------------------

// [confirmed] DA_Drink_* records carry `bDrawOnlyByTransform: true` on
// DA_Drink_0030, 0040 and 0120 (transform targets / Astaquila). Those drinks
// are excluded from the normal drink deck and only enter play through
// transforms or key-item unlocks.
bool drink_is_deck_eligible(const DrinkData& drink);

// [confirmed] `TP` is omitted on DA_Drink_0080, so it is returned as optional
// rather than defaulted. Callers decide how a missing TP is treated (the
// native default was not recovered).
std::optional<int> drink_tp(const DrinkData& drink);

// [unresolved] `bAlcoholFollowsBartender` is true only on DA_Drink_0120
// (Astaquila). The dynamic alcohol formula that follows the bartender is not
// present in the extracted data; this returns the stored `Alcohol` value and
// callers must not treat it as final for that drink without resolving the
// native behavior.
int drink_alcohol_static(const DrinkData& drink);

// [confirmed] KeyItem.UnlockDrinksOnFirstGrant lists drinks (GoddessFragment ->
// DA_Drink_0120). Matching accepts full asset paths or basenames.
bool key_item_unlocks_drink(const data::KeyItemData& key_item,
                            const DrinkData& drink);

// ---------------------------------------------------------------------------
// Drink transform rules (MainGameRule.DrinkTransformRules)
// ---------------------------------------------------------------------------

// [confirmed] The extracted data contains exactly two transform rules:
//   SourceType=SpecificDrink, SourceDrink=DA_Drink_0010,
//   SourceAlcoholType=Weak, bRequireTargetUnlocked=true:
//     TargetDrink=DA_Drink_0030 Rate=30
//     TargetDrink=DA_Drink_0040 Rate=100
// [hypothesis] A rule fires for a matching source drink when the target
// unlock gate is open and a uniform 0..99 roll is strictly below `Rate`
// (Rate is a percentage chance out of 100; 100 always fires, 0 never fires).
// Rules are tried in declared order and the first triggered target wins.
// Native evaluation order is not observed; callers wanting pure matching can
// use the individual helpers below.
inline constexpr int kDrinkTransformRateScale = 100;

bool drink_transform_source_matches(const data::DrinkTransformRule& rule,
                                    const DrinkData& source);

bool drink_transform_target_allowed(const data::DrinkTransformRule& rule,
                                    bool target_unlocked);

// roll_0_to_99 must be in [0, 99]; values outside return false.
bool drink_transform_triggered(const data::DrinkTransformRule& rule,
                               int roll_0_to_99);

// Returns the target drink asset path of the first rule in declared order that
// matches `source`, passes the target-unlock gate and triggers for the roll.
// Returns nullopt when no rule applies. Matching ignores rules whose
// SourceType/SourceAlcoholType are not the observed SpecificDrink/Weak pair
// because those enum variants are not present in the schema v1 data.
std::optional<std::string> resolve_drink_transform_target(
    const MainGameRuleData& rule, const DrinkData& source,
    bool target_unlocked, int roll_0_to_99);

// ---------------------------------------------------------------------------
// Deck templates and deck patterns
// ---------------------------------------------------------------------------

// [confirmed] DeckTemplate fields: Rate (omitted on 02/03),
// StrongDrinkCount, WeakDrinkCount (omitted on 03). All four templates sum to
// 6 cards (3+3, 4+2, 5+1, 6+0).
int deck_template_card_count(const data::DeckTemplateData& deck);

// [confirmed] MainGameRule.DrinkDeckPatterns entries carry
// StrongDrinkCount/WeakDrinkCount/Weight; observed weights 45,45,5,5 (total
// 100). [hypothesis] Weight behaves as a relative draw weight for choosing a
// deck composition, so a pair's pattern weight is the sum of weights of
// matching entries (0 when not offered).
int deck_pattern_total_weight(const MainGameRuleData& rule);
int deck_pattern_weight_for_counts(const MainGameRuleData& rule,
                                   int strong_drink_count,
                                   int weak_drink_count);

// Deterministic weighted choice: roll_0_to_total in [0, total_weight).
// Returns nullopt for an empty/zero-weight table or out-of-range roll.
std::optional<std::pair<int, int>> choose_deck_pattern(
    const MainGameRuleData& rule, double roll_0_to_total);

// ---------------------------------------------------------------------------
// Skill items: selectability, alcohol requirements, draw weights
// ---------------------------------------------------------------------------

// [confirmed] Buff/debuff skills 0101..0104 and 0201..0204 carry
// `bCanSelect: false` and `bAutoRemove: true`; legacy DA_SkillItem_0006..0008
// carry `bIsEnabled: false`. An omitted `bCanSelect` is treated as selectable
// and an omitted `bIsEnabled` as enabled (the V2 assets omit it).
bool skill_card_is_selectable(const SkillItemData& skill);

// [confirmed] RankRequiredAlcohol holds one threshold per rank:
//   V2_0001 [1,13,25,37], V2_0002/0003/0006/0008/0010 [2,14,26,38],
//   V2_0004/0005 [10,22,34,46], V2_0009 [-4,-3,-2,-1].
// On V2_0009 `RequiredAlcohol` is absent and RankRequiredAlcoholMode is
// `EBCS_RankRequiredAlcoholMode::OffsetFromAlcoholMax`, so each rank threshold
// is `player_alcohol_max + RankRequiredAlcohol[rank_index]` (e.g. initial
// player AlcoholMax 14 -> thresholds 10,11,12,13; level 20 AlcoholMax 34 ->
// 30,31,32,33). Other skills omit RankRequiredAlcoholMode and use absolute
// thresholds. Returns nullopt when the skill has no threshold table or the
// rank index is out of range (no clamping is invented).
std::optional<int> skill_rank_required_alcohol(const SkillItemData& skill,
                                               int rank_index,
                                               int player_alcohol_max);

// True when the skill has a rank threshold and current_alcohol >= it.
bool skill_rank_unlocked_by_alcohol(const SkillItemData& skill,
                                    int rank_index, int current_alcohol,
                                    int player_alcohol_max);

// [confirmed] AdditionalSkills entries on every drink use weights 70/20/10
// for V2_0001/0002/0003 (sum 100). Deterministic selection: roll in
// [0, total_weight); zero-weight entries are skipped.
double drink_additional_skill_weight_total(const DrinkData& drink);

std::optional<std::string> choose_drink_additional_skill(
    const DrinkData& drink, double roll_0_to_total);

// [confirmed] RandomDrawRate is present only on V2_0001 (70), V2_0002 (20),
// V2_0003 (10); HandCountDrawDecay = 0.7 is present only on V2_0002/0003.
// [hypothesis] draw weight for a hand of `hand_count` cards already drawn is
// `RandomDrawRate * HandCountDrawDecay^hand_count` (decay factor 1.0 when the
// field is absent). The native DrawCard consumer formula was not observed;
// this function is explicitly named as a hypothesis.
std::optional<double> skill_draw_weight_hypothesis(const SkillItemData& skill,
                                                   int hand_count);

// ---------------------------------------------------------------------------
// Fam skills
// ---------------------------------------------------------------------------

struct FamAvailabilityContext {
    int unlocked_special_drink_count = 0;
    std::vector<std::string> unlocked_drink_assets;
    int fam_alcohol_percent = 0;
    bool hard_mode = false;
};

// [confirmed] FamSkill requirement properties observed:
//   RequiredUnlockedSpecialDrinkCount: 0005=1, 0007=2
//   RequiredUnlockedDrinks: 0006=[DA_Drink_0120]
//   RequiredFamAlcoholPercent: 0006=50
// [confirmed] MainGameRule.HardModifiers.FamSkillsIgnoringFamAlcoholCondition
// contains [DA_FamSkillItem_0006].
// [hypothesis] In hard mode, a Fam skill listed in that HardModifiers array
// ignores its RequiredFamAlcoholPercent check (the field lives under
// HardModifiers; the native consumer boolean was not observed). All other
// explicit requirements remain enforced.
bool fam_skill_ignores_alcohol_condition(const MainGameRuleData& rule,
                                         const FamSkillData& fam,
                                         bool hard_mode);

bool fam_skill_requirements_met(const GameplayBundle& bundle,
                                const FamSkillData& fam,
                                const FamAvailabilityContext& context,
                                const MainGameRuleData* main_rule = nullptr);

// [confirmed] `bIsEnabled: false` appears on fam skills 0005, 0010 and 0016,
// yet 0005 and 0016 are listed in GameLevel FamSkillItems (0005 in levels
// 01-04, 0016 in levels 04-05) and 0005 is listed in the main rule's
// FamSkillItemDataAssets (which excludes only 0010). Therefore `bIsEnabled` is
// NOT used to filter level fam pools; its actual meaning is unresolved.
bool fam_skill_enabled_flag(const FamSkillData& fam);

// [unresolved] bIsEnabled semantics: returns the raw flag for inspection
// without excluding pool entries.
bool fam_skill_in_level_pool(const GameLevelData& level,
                             const FamSkillData& fam);

// [confirmed] MainGameRule.FamSkillItemDataAssets has 18 entries (all fam
// skills except DA_FamSkillItem_0010). Matching uses asset/normalized basename.
bool fam_skill_in_main_rule_list(const MainGameRuleData& rule,
                                 const FamSkillData& fam);

// [confirmed] Each BCS_SkillEffect_ActivateDirectorAbility_Fam object exposes
// `properties.FamAbilityClass.name` and optional `EventMagnitude` (2.0 on
// 0001, 3.0 on 0002). Returns effects in object export index order.
std::vector<std::string> fam_skill_effect_ability_names(const FamSkillData& fam);

// [hypothesis] HardModifiers.FamSkillComboWeightMultipliers contains
// {DA_FamSkillItem_0006, 2.0}. In hard mode a combo whose SkillItem or
// PartnerSkillItem matches an entry has its weight multiplied by that entry's
// multiplier (product if several entries match; only one exists in the
// extracted data). In normal mode the multiplier is 1.0.
double fam_combo_weight_multiplier(const MainGameRuleData& rule,
                                   const FamSkillCombo& combo,
                                   bool hard_mode);

// [confirmed] Fam skill WeightScaling, recovered from native 0x144ded240
// (p08 analysis/gameplay/fam_runtime_recovered.json) with the enum values from
// the original shipping executable's UEnum table (VA 0x1478ea2c8):
//   None=0                -> 1.0f
//   FamAlcoholRatio=1     -> clamp(f32(fam_alcohol) / f32(fam_alcohol_max),
//                                 0, 1); 0.0f when fam_alcohol_max <= 0
//   FamAlcoholHalfDouble=2-> 2.0f when int64(fam_alcohol) * 2 >=
//                            fam_alcohol_max and fam_alcohol_max > 0,
//                            else 1.0f
//   any other mode value  -> 1.0f
// The returned value is the native float32 scale widened to double.
double fam_weight_scaling_multiplier(data::WeightScaling scaling,
                                     int fam_alcohol, int fam_alcohol_max);

// [confirmed] Effective combo weight = Weight * WeightScaling(0x144ded240) *
// fam_combo_weight_multiplier (hard-mode FamSkillComboWeightMultipliers).
// WeightScaling::FamAlcoholHalfDouble (=2) appears on combo entries in levels
// 03-04 and on single skill 0014 in levels 03-05; callers supply the live Fam
// alcohol/max context. FamAlcoholRatio (=1) is supported by the enum/native
// function but not serialized by the shipped level assets.
double fam_combo_effective_weight(const MainGameRuleData& rule,
                                  const FamSkillCombo& combo, bool hard_mode,
                                  int fam_alcohol, int fam_alcohol_max);

// [confirmed] Effective single Fam skill entry weight =
// Weight * WeightScaling(0x144ded240).
double fam_skill_entry_effective_weight(const data::FamSkillEntry& entry,
                                        int fam_alcohol, int fam_alcohol_max);

// ---------------------------------------------------------------------------
// Game levels: rounds, reroll cost, BGM, advance condition, key items
// ---------------------------------------------------------------------------

// [confirmed] Round fields: InternalLevel, FamTableLevel, FamAlcoholMax,
// RerollCostBaseOverride (0 on all rounds except DA_GameLevel_05 last round
// = 60). Level RerollCostBase: 02=20, 03=30, 04=40, 05=50, 01 absent.
// [hypothesis] A non-zero override replaces the level base. When both are
// absent (DA_GameLevel_01) the reroll cost is [unresolved] -> nullopt.
// b05 notes PlayDrinkToBoard/CustomDeck CDO `RerollCost=10` as a candidate
// default, but that link is not confirmed.
std::optional<int> level_round_reroll_cost(const GameLevelData& level,
                                           const RoundData& round);

// [hypothesis] HardModifiers.FamAlcoholMaxMultiplier = 1.5 scales a round's
// FamAlcoholMax in hard mode. Returned as double so a potential odd base does
// not force an invented integer rounding rule.
double level_round_fam_alcohol_max(const MainGameRuleData& rule,
                                   const RoundData& round, bool hard_mode);

// [confirmed] BattleBGMByAlcohol thresholds are strictly ascending and start
// at 0 (e.g. level 01: 0/7/14 -> bgm020-1/2/4). Returns the entry with the
// greatest MinAlcohol <= alcohol, or nullptr when alcohol is below the first
// threshold / the table is empty.
const data::BattleBgmEntry* select_battle_bgm(const GameLevelData& level,
                                              int alcohol);

struct AdvanceContext {
    std::vector<std::string> owned_key_item_assets;
    int level_win_count = 0;
    bool script_approved = false;
};

struct AdvanceCheck {
    bool enabled = false;
    bool key_items_met = true;
    bool win_count_met = true;
    bool script_approval_met = true;
    bool missing_key_items = false;
    bool missing_wins = false;
    bool missing_script_approval = false;

    bool can_advance() const {
        return enabled && key_items_met && win_count_met &&
               script_approval_met;
    }
};

// [confirmed] AdvanceCondition fields observed:
//   01: bEnabled=true, RequiredKeyItems=[Silver]
//   02: bEnabled=true, RequiredKeyItems=[Gold]
//   03: bEnabled=true, bRequireScriptApproval=true,
//       RequiredKeyItems=[GoddessFragment], RequiredLevelWinCount=3
//   04: bEnabled=true, RequiredLevelWinCount=3
//   05: bEnabled=true, RequiredLevelWinCount=99
// Matching of owned key items accepts full paths or basenames.
AdvanceCheck check_level_advance(const GameLevelData& level,
                                 const AdvanceContext& context);

// [confirmed] DA_GameLevel_03 lists KeyItemsLostOnLevelStart=[Silver,Gold]
// and KeyItemsReturnedOnWin=[{LevelWinCount:3, KeyItems:[Silver,Gold]}].
// level_start_lost_key_items returns the subset of `owned` removed at level
// start (preserving the level's declared order).
std::vector<std::string> level_start_lost_key_items(
    const GameLevelData& level, const std::vector<std::string>& owned);

// [hypothesis] On a level win with `level_win_count` wins, all entries with
// LevelWinCount <= level_win_count return their listed key items (threshold
// semantics; exact equality vs threshold was not observed). Entries with
// LevelWinCount 3 return [Silver, Gold] at win counts 3+.
std::vector<std::string> level_win_returned_key_items(
    const GameLevelData& level, int level_win_count);

// ---------------------------------------------------------------------------
// Player progression (DT_PlayerLevelStatus)
// ---------------------------------------------------------------------------

// [confirmed] 20 rows, thresholds strictly ascending:
//   XPToThisLevel     row1=0 ... row20=125
//   XPToThisLevelHard row1=0 ... row20=191
// [hypothesis] A player at `xp` is the highest row whose threshold for the
// chosen difficulty is <= xp, capped at the last row. Returns nullptr when xp
// is below the first row's threshold or the table is empty.
const PlayerLevelRow* player_level_for_xp(const PlayerLevelTable& table, int xp,
                                          bool hard_mode);

std::optional<int> player_alcohol_max_for_level(const PlayerLevelTable& table,
                                                int level);

// ---------------------------------------------------------------------------
// Localization
// ---------------------------------------------------------------------------

struct TextLookup {
    const std::string* text = nullptr;
    bool missing_table = false;
    bool missing_key = false;
    bool missing_language = false;

    bool ok() const { return text != nullptr; }
};

// Resolves an FText reference in the loaded tables without inventing a
// fallback language. Literal FText returns the inline string and never hits a
// table. Missing pieces are reported through the flags (e.g. the original data
// lacks FamRule keys SYS_01RUL_10_00/_01 referenced by DA_FamSkillItem_0010).
TextLookup lookup_localized_text(const GameplayBundle& bundle,
                                 const data::TextRef& ref,
                                 std::string_view language);

// Convenience overload for raw (table, key, language) tuples, e.g. checking a
// known gap. Literal lookup is not applicable here.
TextLookup lookup_localized_text(const GameplayBundle& bundle,
                                 std::string_view table_or_asset,
                                 std::string_view key,
                                 std::string_view language);

} // namespace dg::gameplay::rules
