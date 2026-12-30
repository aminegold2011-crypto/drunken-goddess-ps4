// Recovered Fam/skill runtime (task p08 recovery, p16 integration).
//
// Every function mirrors the native implementation recovered from
// PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe (VA noted per function) and the
// executable reference model tools/gameplay/fam_runtime_model.py: int32
// wrapping, float32 rounding, clamping and evaluation order are reproduced
// bit-for-bit.  The module is dependency-free C++17 so host tests and the PS4
// build share the same code.
//
// Evidence:
//   docs/gameplay/fam_runtime_recovered.md
//   analysis/gameplay/fam_runtime_recovered.json (schema
//     dgps4.fam-runtime-recovered.v1)
//   tools/gameplay/fam_runtime_model.py (reference model)
//   tools/gameplay/p16_agent15_fam_catalog.py (generates the committed runtime
//     catalog include and test vectors from the recovered dossier)
//
// Covered native functions:
//   eligibility       0x144dcda50 outer / 0x144dce0f0 inner
//   weight scaling    0x144ded240
//   weighted picker   0x144df3e30 (+ RNG step)
//   selector          0x144df6270 / combo 0x144df35a0 wrapper 0x144df6c00
//   category combiner 0x144dce340
//   compare ops       0x144d61630 (64-bit) / 0x14448d300 (32-bit)
//   cut-in conditions 0x144d91840 FamTrickCutIn / 0x144d91720 FamTableLevel
//   gauge             0x144df1650/1660/2790/71f0/0x144deb110/0x144df5cd0
//   blessing          0x144df1060/0x144df0bb0/0x144dec630
//   cost scaling      0x144decd20; change cost 0x144df1400; reroll 0x144df0c30
//   alcohol max       0x144df0df0
//
// Blocked Blueprint bodies and engine playback details are tracked in
// analysis/gameplay/fam_runtime_recovered.json "open_blockers" (they do not
// affect these native functions).
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <map>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

namespace dg::gameplay::fam {

inline constexpr int kFamRuleGaugeDefaultMax = 3;
inline constexpr int kFamBlessingCountCap = 16;
inline constexpr std::uint32_t kFamBlessingSkipFlags = 0x10200000u;
inline constexpr int kFamCostCap = 2147483647;  // native CostScaler clamp
inline constexpr int kFamAlcoholMaxFallback = 12;
inline constexpr int kFamSkillRule0010Id = 10;
inline constexpr int kFamSkillRule0018Id = 18;

// EBCS_FamTrickCategory numeric values used by ComputeCutInCategory
// (0x144dce340) and the cooked CutInCategory fields: None=0, Bottle=1,
// Rule=2, Card=3.  Combined values 4..9 match EBCS_FamTrickCutIn
// (BottleBottle=4 .. CardCard=9).
enum class FamTrickCategory : std::uint8_t {
  None = 0,
  Bottle = 1,
  Rule = 2,
  Card = 3,
};

const char* fam_trick_category_name(int category) noexcept;
int fam_cutin_category_from_string(std::string_view category) noexcept;
// Combined category 0..9 -> manifest FamTrickCutIn enum key ("Bottle",
// "BottleRule", ...).  Category 0 (None / no in-scene trick) returns "".
std::string fam_cutin_key_for_category(int category);

// ---------------------------------------------------------------------------
// Eligibility - 0x144dcda50 outer, 0x144dce0f0 inner
// ---------------------------------------------------------------------------
struct FamSkillEligibility {
  int required_unlocked_special_drink_count = 0;  // +0x138
  std::vector<int> required_unlocked_drink_ids;   // RequiredUnlockedDrinks (+0x140/+0x148)
  int required_fam_alcohol_percent = 0;           // +0x150
};

struct FamUnlockedDrink {
  int drink_id = 0;                      // DrinkID +0x34
  bool enabled = true;                   // bIsEnabled +0x30
  bool is_special = false;               // bIsSpecial +0x48
  bool draw_only_by_transform = false;   // bDrawOnlyByTransform +0x49
};

bool fam_skill_item_eligible_inner(
    const FamSkillEligibility& item,
    const std::vector<FamUnlockedDrink>& unlocked_drinks);

bool fam_skill_item_eligible(
    const FamSkillEligibility& item,
    const std::vector<FamUnlockedDrink>& unlocked_drinks,
    int fam_alcohol, int fam_alcohol_max,
    bool ignore_alcohol_condition = false);

// ---------------------------------------------------------------------------
// Weight scaling - 0x144ded240
// ---------------------------------------------------------------------------
float fam_weight_scaling(int mode, int fam_alcohol, int fam_alcohol_max);

// ---------------------------------------------------------------------------
// Weighted picker - 0x144df3e30
// ---------------------------------------------------------------------------
struct FamRngStep {
  std::int32_t state = 0;
  float unit = 0.0f;
};

// state' = int32(state * 0xbb38435 + 0x3619636b); unit = f32(((u >> 9) |
// 0x3f800000) as float - 1.0f).
FamRngStep fam_rng_state_next(std::int32_t state);

struct FamWeightedPickResult {
  bool found = false;
  std::size_t index = 0;
  std::int32_t rng_state = 0;
};

// raw_weights[i] is multiplied by difficulty_multipliers[i] (missing entries
// default to 1.0f).  If the scaled total is > 0 scaled weights are used,
// otherwise raw weights when their total is > 0.  With rng_state the selector
// RNG advances; otherwise rand15 (masked to 15 bits) is used.  Picks the first
// positive-weight entry whose cumulative weight >= roll.
FamWeightedPickResult fam_weighted_pick(
    const std::vector<float>& raw_weights,
    const std::vector<float>& difficulty_multipliers,
    std::optional<std::int32_t> rng_state,
    std::optional<int> rand15);

// ---------------------------------------------------------------------------
// Cut-in category combiner - 0x144dce340
// ---------------------------------------------------------------------------
int combine_cutin_categories(
    const std::vector<std::optional<int>>& categories);

// ---------------------------------------------------------------------------
// ECBS_CompareOp comparators - 0x144d61630 / 0x14448d300, conditions
// 0x144d91840 (FamTrickCutIn) / 0x144d91720 (FamTableLevel)
// ---------------------------------------------------------------------------
bool fam_compare_op(int op, std::int64_t lhs, std::int64_t rhs) noexcept;
bool fam_trick_cutin_evaluate(int computed_category, int op, int rhs) noexcept;
bool fam_table_level_evaluate(int table_level, int op, int rhs) noexcept;
// CS_Battle_FamRule_CutIn entry If: serialized default Op=Equal (0),
// Value=None (0), so Then (fullscreen_movie) runs iff category == 0.
const char* fam_cutin_script_branch(int computed_category) noexcept;

// ---------------------------------------------------------------------------
// Fam rule gauge - 0x144df1660 / 0x144df1650 / 0x144df2790 / 0x144df71f0 /
//                  0x144deb110 / 0x144df5cd0
// ---------------------------------------------------------------------------
struct FamGaugeBroadcast {
  int gauge = 0;
  int max = 0;
};

struct FamRuleGauge {
  int gauge = 0;      // +0x630
  int overflow = 0;   // +0x634
  int max_field = kFamRuleGaugeDefaultMax;  // ctx+0x1f8 (default 3)
  std::vector<FamGaugeBroadcast> broadcasts;

  int max_value() const noexcept;
  bool is_full() const noexcept;
  void set(int value);
  void add(int delta);
  void reset();
};

// ---------------------------------------------------------------------------
// Drink blessing - 0x144df1060 / 0x144df0bb0 / 0x144dec630
// ---------------------------------------------------------------------------
struct FamDrinkBlessingData {
  int drink_id = 0;
  int alcohol = 0;
  int applied_blessing_count = 0;
  std::uint32_t flags = 0;  // +0x0c; skip when & 0x10200000
  bool skip_applied = false;  // +0x2f0
  int owner_id = 7;           // +0x20 (owner check)
};

int fam_drink_blessing_count(const std::map<int, int>& counts, int drink_id);
int fam_blessed_alcohol(const std::map<int, int>& counts,
                        const FamDrinkBlessingData& drink);

struct FamBlessDrinkResult {
  int updated_drink_count = 0;
  int new_count = 0;
};

// Increments counts[drink_id] (cap 16) and doubles matching owned drinks that
// are not skipped, clamping each step to [-99, 99].
FamBlessDrinkResult fam_bless_drink_by_id(
    std::map<int, int>& counts, int drink_id,
    std::vector<FamDrinkBlessingData>& drinks, int owner_id = 7);

// ---------------------------------------------------------------------------
// Costs - 0x144decd20 / 0x144df1400 / 0x144df0c30
// ---------------------------------------------------------------------------
// 0x144decd20: native takes xmm0=double value, xmm1/xmm2=float32 b/c (the
// doubles are rounded to float32 first), invalid/non-finite/negative b or c
// fall back to 1.0, then floor((b*value)*c) clamped to [0, INT32_MAX].
int fam_cost_scaler(std::int64_t value, double multiplier_b,
                    double multiplier_c);

struct FamRuleChangeCostInput {
  bool has_combo_or_partner = false;
  int combo_cost_cached = -1;
  bool level_has_combos = false;
  int combo_cost_lookup = -1;
  int change_count = 0;
  int base_change_cost = 0;
  double price_scale = 1.0;
  double fam_rule_change_mult = 1.0;
};

int fam_rule_change_cost(const FamRuleChangeCostInput& input);

struct FamRerollCostInput {
  int base_cost = 0;
  int change_count = 0;
  int cache_epoch = 0;
  int current_epoch = 0;
  int cached_max = 0;
  int free_count = 0;
  double price_scale = 1.0;
  double reroll_mult = 1.0;
};

struct FamRerollCostResult {
  int cost = 0;
  int cached_epoch = 0;
  int cached_max = 0;
};

FamRerollCostResult fam_reroll_cost(const FamRerollCostInput& input);

// 0x144df0df0 GetCurrentFamAlcoholMax: missing round/subsystem -> 12.
// Otherwise: non-finite or negative difficulty_multiplier -> 1.0f; then
// cvtsd2si_rne((2.0 * (double)mult) * (double)int32_base - 0.5) >> 1
// (arithmetic shift), clamped to >= 1 and truncated to the low 32 bits
// (matches native for ties, non-integer products and int32 overflow).
int fam_current_alcohol_max(std::optional<int> round_fam_alcohol_max,
                            float difficulty_multiplier);

// ---------------------------------------------------------------------------
// Skill selector - 0x144df6270 impl / 0x144df35a0 combo / 0x144df6c00 wrapper
// ---------------------------------------------------------------------------
struct FamSelectorItem {
  int id = 0;
  bool enabled = true;             // bIsEnabled +0x30
  int cutin_category = 0;          // +0x154
  float weight = 0.0f;             // level item weight +0x28
  int weight_scaling = 0;          // +0x2c (mode byte)
  int change_cost = 100;
  int required_fam_alcohol_percent = 0;
  int required_unlocked_special_drink_count = 0;
  std::vector<int> required_unlocked_drink_ids;
};

struct FamSelectorCombo {
  bool b_random_pair = false;  // +0x00
  int item_index = -1;         // index into items; -1 = null
  int partner_index = -1;      // index into items; -1 = null
  float weight = 0.0f;         // +0x58
  int weight_scaling = 0;      // +0x5c (mode byte)
  int change_cost = -1;        // +0x60
};

struct FamSelectorDifficulty {
  std::vector<int> ignore_ids;  // FamSkillsIgnoringFamAlcoholCondition
  std::map<int, float> item_weight_mult;
  std::map<int, float> combo_weight_mult;
  double combo_chance = 0.0;  // level FamSkillComboBaseChance (+0x148)
};

struct FamSelectorParams {
  bool force_combo_attempt = false;
  int rand15_combo = 0;
  int rand15_single = 0;
};

struct FamSelectorResult {
  std::optional<int> item_id;
  std::optional<int> partner_id;
  bool is_combo = false;
  int combo_cost = -1;
};

// Pure-data port of the Python reference select_skill(): fixed 15-bit random
// inputs reproduce the native selector deterministically.  combo_chance is
// multiplied by clamp(fam_alcohol / fam_alcohol_max, 0, 1); explicit combos
// check both items enabled/eligible, partner != item, and skip partnerless
// combos in forced mode.  Random-pair combos draw two deterministic singles
// with rand15 = rand15_single + {0,1} and fail when both picks are identical.
FamSelectorResult select_fam_skill(
    const std::vector<FamSelectorItem>& items,
    const std::vector<FamSelectorCombo>& combos,
    const std::vector<FamUnlockedDrink>& unlocked_drinks,
    int fam_alcohol, int fam_alcohol_max,
    const FamSelectorDifficulty& diff,
    const FamSelectorParams& params);

// ---------------------------------------------------------------------------
// Recovered cooked-data catalog (data_evidence in the p08 dossier).
// Generated include: src/gameplay/fam_skill_runtime_data.inc.
// ---------------------------------------------------------------------------
struct RecoveredFamSkillEffect {
  std::string ability_class;
  bool has_magnitude = false;
  double magnitude = 0.0;
};

struct RecoveredFamSkillItem {
  int skill_item_id = 0;
  std::string name;
  bool enabled = true;  // bIsEnabled +0x30; false for 5, 10, 16
  int cutin_category = 0;  // numeric EBCS_FamTrickCategory (0 = None/null)
  std::string cutin_category_raw;  // "" when null
  int required_unlocked_special_drink_count = 0;
  std::vector<int> required_unlocked_drink_ids;
  int required_fam_alcohol_percent = 0;
  std::string item_name_key;
  std::vector<RecoveredFamSkillEffect> effects;
  bool in_main_game_rule_list = false;
  bool in_suggest_switch = false;
};

struct RecoveredFamComboWeightMultiplier {
  int skill_item_id = 0;
  float multiplier = 1.0f;
};

struct RecoveredMainGameRule {
  std::vector<int> fam_skill_item_ids;
  std::vector<int> ignore_alcohol_condition_ids;
  std::vector<RecoveredFamComboWeightMultiplier> combo_weight_multipliers;
  float fam_alcohol_max_multiplier = 1.0f;
  int initial_alcohol_max = 0;
};

struct RecoveredGameLevelRound {
  int internal_level = 0;
  int fam_table_level = 0;
  int fam_alcohol_max = 0;
  int reroll_cost_base_override = 0;
};

struct RecoveredGameLevel {
  std::string name;
  int level_index = 0;
  int reroll_cost_base = 0;
  double fam_skill_combo_base_chance = 0.0;
  std::vector<int> fam_skill_item_ids;
  int fam_skill_combos_count = 0;
  int random_pair_combos = 0;
  int random_fam_skill_pair_cost_percent = 100;
  std::vector<RecoveredGameLevelRound> rounds;
};

struct RecoveredDrink {
  std::string name;
  int drink_id = 0;
  int alcohol = 0;
  bool is_special = false;
  bool draw_only_by_transform = false;
};

struct RecoveredTrickCutinAsset {
  std::string key;    // EBCS_FamTrickCutIn::Bottle
  std::string asset;  // /Game/.../PF_FAM_TRICK_TYPE-BOTTLE
};

const std::vector<RecoveredFamSkillItem>& recovered_fam_skill_items();
const RecoveredFamSkillItem* find_recovered_fam_skill_item(int id);
bool recovered_fam_skill_enabled(int id);
bool recovered_fam_skill_in_main_rule(int id);
bool recovered_fam_skill_in_suggest_switch(int id);
std::vector<int> recovered_fam_suggest_switch_ids();

const RecoveredMainGameRule& recovered_main_game_rule();
const std::vector<RecoveredGameLevel>& recovered_game_levels();
const RecoveredGameLevel* find_recovered_game_level(int level_index);
const std::vector<RecoveredDrink>& recovered_drinks();
const RecoveredDrink* find_recovered_drink(int drink_id);
const std::vector<RecoveredTrickCutinAsset>& recovered_trick_cutins();
int recovered_fam_skill_deck_slots();
int recovered_fam_skill_deck_null_slots();

}  // namespace dg::gameplay::fam
