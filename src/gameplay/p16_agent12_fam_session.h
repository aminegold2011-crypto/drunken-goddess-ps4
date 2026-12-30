// p16 agent-12: isolated session adapter for the recovered Fam runtime.
//
// Replaces the clean-room bar:: Fam selection / activation / coin-multiplier
// calls in main_game_session.cpp with the recovered runtime in
// gameplay/fam_skill_runtime.h (p08 native port 0x144df6270 etc.) plus the
// cooked per-level decks from DA_GameLevel_01..05.
//
// Evidence:
//   src/gameplay/fam_skill_runtime.h (public recovered API)
//   src/gameplay/p16_agent12_fam_levels_data.inc (generated cooked decks)
//   analysis/gameplay/fam_runtime_recovered.json
//   docs/gameplay/fam_runtime_recovered.md
//
// This header is dependency-free C++17 (std + fam_skill_runtime.h). The host
// session RNG is a deterministic SplitMix64 stream, not the native CRT rand();
// callers pass explicit 15-bit selector rolls in FamSessionSelectionInput so
// the bridge choice stays visible at the call site.
#pragma once

#include <functional>
#include <string>
#include <vector>

#include "gameplay/fam_skill_runtime.h"

namespace dg::gameplay::session::p16_agent12 {

// ---------------------------------------------------------------------------
// Cooked DA_GameLevel_01..05 deck values (p16_agent12_fam_levels_data.inc)
// ---------------------------------------------------------------------------
struct CookedFamLevelItem {
  int item_id = 0;
  float weight = 0.0f;
  int weight_scaling = 0;  // EBCS_FamSkillWeightScaling: None=0, FamAlcoholHalfDouble=2
  int change_cost = 0;
};

struct CookedFamLevelCombo {
  bool random_pair = false;
  int item_id = 0;
  int partner_id = 0;
  float weight = 0.0f;
  int weight_scaling = 0;
  int change_cost = -1;
};

struct CookedFamLevel {
  std::string name;
  int level_index = 0;
  double fam_skill_combo_base_chance = 0.0;
  int random_fam_skill_pair_cost_percent = 100;
  std::vector<CookedFamLevelItem> items;
  std::vector<CookedFamLevelCombo> combos;
};

const std::vector<CookedFamLevel>& cooked_fam_levels();
const CookedFamLevel* find_cooked_fam_level(int level_index);

// ---------------------------------------------------------------------------
// Difficulty modifiers - 0x144e0ab30 GetActiveDifficultyModifiers
// ---------------------------------------------------------------------------
// Native returns the serialized HardModifiers only on the final game level
// (levelIndex == GameLevelDatas count) or when state+0x254==1 (Hard
// difficulty selection; GetDifficulty 0x144e0aad0 also forces Hard on the
// final level). difficulty_hard mirrors progress->difficulty()==Hard.
bool fam_hard_modifiers_active(int game_level_index, bool difficulty_hard);

// ---------------------------------------------------------------------------
// Selector deck construction (cooked level + recovered item catalog)
// ---------------------------------------------------------------------------
struct FamSessionDeck {
  bool level_found = false;
  int level_index = 0;
  double combo_chance = 0.0;
  int random_pair_cost_percent = 100;
  std::vector<fam::FamSelectorItem> items;
  std::vector<fam::FamSelectorCombo> combos;
  fam::FamSelectorDifficulty difficulty;
};

// hard_modifiers_active is the effective flag (see
// fam_hard_modifiers_active); select_fam_session_skill computes it from
// difficulty_hard + game_level_index.
FamSessionDeck build_fam_session_deck(int game_level_index,
                                      bool hard_modifiers_active);

// Maps session unlock ids to the recovered drink flags. Known ids use
// recovered_drinks(); unknown ids are passed through as enabled non-special
// (required-drink presence can match; special-count cannot, matching absence
// of evidence for unknown assets).
std::vector<fam::FamUnlockedDrink> build_fam_unlocked_drinks(
    const std::vector<int>& unlocked_drink_ids);

// ---------------------------------------------------------------------------
// Selection - 0x144df6270 SelectRandomFamSkillItemImpl
// ---------------------------------------------------------------------------
struct FamSessionSelectionInput {
  int game_level_index = 1;
  // Session difficulty is Hard. The final game level (5 = level count) forces
  // hard modifiers even when false, per fam_hard_modifiers_active().
  bool difficulty_hard = false;
  int fam_intoxication = 0;
  int fam_alcohol_max = 14;
  std::vector<int> unlocked_drink_ids;
  int rand15_combo = 0;   // host bridge roll for combo chance (masked to 15 bits)
  int rand15_single = 0;  // host bridge roll for weighted picks (masked to 15 bits)
  bool force_combo_attempt = false;
};

struct FamSessionSelectionResult {
  bool ok = false;
  int rule_id = 0;
  int partner_id = 0;  // 0 = no partner
  bool is_combo = false;
  int combo_cost = -1;
  bool level_found = false;
  int level_index = 0;
  std::string error;  // "no_level" / "no_eligible_rule" / empty
};

FamSessionSelectionResult select_fam_session_skill(
    const FamSessionSelectionInput& input);

// ---------------------------------------------------------------------------
// Activation - 0x144deb9c0 ApplyFamSkill / 0x144deb9f0 ApplyFamSkillCombo
// ---------------------------------------------------------------------------
// Native dispatch calls per-item rank/Blueprint effects (GA_FamSkillEffect_*,
// blocked in gap 1). The recovered activation-time numeric effect available in
// shipped data is rule 0006 halving current Fam intoxication (localized
// SYS_01RUL_06_01 "Femme's intoxication is halved, and Astaquila ...").
// divide_round mirrors bar::RuleHooks::divide_round (U04); empty => /2.
struct FamSessionActivationResult {
  bool valid = false;
  int rule_id = 0;
  int fam_intoxication_before = 0;
  int fam_intoxication_after = 0;
  bool halved_fam_intoxication = false;
  std::string error;  // "unknown_rule" / "disabled_rule" / empty
};

FamSessionActivationResult apply_fam_session_rule_activation(
    int rule_id, int fam_intoxication_before,
    const std::function<int(int, int)>& divide_round = {});

// ---------------------------------------------------------------------------
// Coin multiplier - recovered MultiplyCostCoin item effect magnitude
// ---------------------------------------------------------------------------
// Returns the rounded positive magnitude of a recovered enabled item's
// BCS_FamSkillAbility_MultiplyCostCoin effect (item 1 => 2, item 2 => 3),
// otherwise 1. Used by the session's VictoryCoinInput instead of the
// clean-room bar::describe_fam_rule().
int fam_session_rule_coin_multiplier(int rule_id);

}  // namespace dg::gameplay::session::p16_agent12
