// p87 agent-43: recovered Fam/level runtime state for the main-game session.
//
// The session controller (main_game_session.cpp) currently keeps only fixed
// placeholders for the level/round/cost state that the native
// BCS_PlayerProgressSubsystem + BCS_GameLevelDataAsset expose:
//   * game_level_index never advances past 1 and round data is unused,
//   * fam_alcohol_max is hard-coded to 14 instead of GetCurrentFamAlcoholMax,
//   * reroll cost uses the CDO 10 * coin multiplier instead of GetRerollCost.
// This module is the additive, dependency-free (std + fam_skill_runtime.h)
// C++17 state adapter for those recovered native functions. It does not edit
// the existing session adapters; main_game_session can wire to it directly.
//
// Native evidence (shipping Win64 exe SHA-256
// 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082):
//   ResolveGameLevelByIndex     0x144e0aec0  (1-based index -> asset or null)
//   GetCurrentGameLevel         0x144e0a880  (level by Ctx+0x19c)
//   GetRoundData                0x144de6b00  (clamp(edx,1,count)-1; empty ->
//                                             static default round)
//   GetRoundCostBase            0x144de6ab0  (round override > 0 ? override :
//                                             level.RerollCostBase +0x50)
//   GetCurrentFamTableLevel     0x144e0add0  (special end-game branch -> 4,
//                                             else round.FamTableLevel(+4) > 0,
//                                             else Ctx+0x19c)
//   ResolveCurrentFamTableLevel 0x144e0b900  (final-level non-end round with
//                                             round.InternalLevel(+0) >= 2 and
//                                             > Ctx+0x1d8 -> 4, else 0x144e0add0)
//   GetActiveDifficultyModifiers 0x144e0ab30 (manager+0x40 HardModifiers when
//                                             manager && ((level_count > 1 &&
//                                             level_index == level_count) ||
//                                             byte[Ctx+0x254] == 1), else static
//                                             default 0x14874f600)
//   GetCurrentFamAlcoholMax     0x144df0df0  (level null -> 12; else
//                                             fam_current_alcohol_max(round
//                                             FamAlcoholMax, difficulty +0x48))
//   GetRerollCost               0x144df0c30  (base 0x144df0f90, epoch cache
//                                             +0x66c/+0x670, free count
//                                             obj[+0x2b4]+obj[+0x24c],
//                                             difficulty +0x34, priceScale)
//   GetFamRuleChangeCost        0x144df1400  (epoch reset +0x674/+0x678,
//                                             combo/partner lookup 0x144df0940,
//                                             single item lookup 0x144df0840,
//                                             fallback base escalation,
//                                             difficulty +0x38)
//   PayFamRuleChangeCost        0x144df3310  (pay >0 via coin +0x238 clamped,
//                                             always inc changeCount +0x678)
//
// The shipping probe function 0x144480680 is `xor al,al; ret` (constant false),
// so the branches guarded by it follow the false path in this build.
//
// Key native details not covered by fam_skill_runtime.cpp (kept intact here):
//   D1  GetRerollCost writes +0x670 = count only when the epoch mismatches or
//       count < cachedMax; when epoch matches and count >= cachedMax it leaves
//       +0x670 unchanged and returns cost for (count - cachedMax). The owner
//       fam::fam_reroll_cost helper and dossier were corrected to match this
//       native behavior on p87 owner head 4f5336d (errata D1/D2); this module
//       keeps its own stateful cache because those fields live on
//       LevelRuntimeState, and the test parity-checks it against the helper.
//   D2  0x144e0b900 tests round.InternalLevel(+0), not FamTableLevel(+4); the
//       dossier/helper were corrected on p87 owner head 4f5336d.
//   D3  GetFamRuleChangeCost 0x144df1400 takes the combo branch when
//       (isCombo || partner != null) && selection level has combos; it uses
//       cached +0x694 or GetComboChangeCost 0x144df0940, and if that misses it
//       goes straight to the escalating base (it does NOT try the single
//       lookup). Only when the combo branch is not taken does it call
//       GetSingleChangeCost 0x144df0840 over FamSkillItems (entry +0x30
//       ChangeCost), falling back to base when that returns -1. Lookup hits
//       are fixed scaled costs; only the base fallback escalates. The p08
//       fam_rule_change_cost helper models combo lookup or base only.
//   D4  The selection lookup level is resolved by GetCurrentFamTableLevel
//       (0x144e0add0; for DA_GameLevel_05 rounds with FamTableLevel 1/2/3 that
//       is level 1/2/3), while the base escalation and GetRerollCost use
//       GetCurrentGameLevel (Ctx+0x19c, i.e. level 5).
//
// Cooked cost data: the public fam::RecoveredGameLevel only carries item ids
// and combo counts, so this module embeds the per-level ChangeCost entries
// from analysis/gameplay/extracted/data/game_levels.json (SHA-256
// d832d43a6ab688ceb538ecfe373c031c0de91a09dcf0be8ca9e6f120937bb705). The
// vector tool and test cross-check every embedded value against that source.
#pragma once

#include <cstdint>
#include <map>
#include <string>
#include <vector>

#include "gameplay/fam_skill_runtime.h"

namespace dg::gameplay::fam::p87_agent43 {

constexpr int kCookedGameLevelCount = 5;
constexpr int kLevelRerollFallback = 10;   // 0x144df0f90 / 0x144df1400
constexpr int kAlcoholMaxFallback = 12;    // 0x144df0df0
constexpr int kFinalFamTableLevel = 4;     // 0x144e0add0 / 0x144e0b900

// Shipping probe 0x144480680 disassembles to `xor al,al; ret` (always false).
constexpr bool kShippingProbeAlwaysFalse = true;

// BCS_DifficultyModifiers (GameManager+0x40 HardModifiers, default 0x14874f600).
struct DifficultyModifiers {
  std::map<int, float> item_weight_multipliers;       // +0x00 stride 0x30
  std::vector<int> ignore_alcohol_condition_ids;      // +0x10/+0x18
  std::map<int, float> combo_weight_multipliers;      // +0x20
  float drink_reroll_cost_multiplier = 1.0f;          // +0x34
  float fam_rule_change_cost_multiplier = 1.0f;       // +0x38
  float trick_use_coin_cost_multiplier = 1.0f;        // +0x3c
  float fam_alcohol_max_multiplier = 1.0f;            // +0x48
};

// Static default at 0x14874f600: all multipliers 1.0f, no list entries.
const DifficultyModifiers& default_difficulty_modifiers();
// Serialized HardModifiers (DA_MainGameRule): ignore 6, combo[6]=2.0f,
// FamAlcoholMaxMultiplier=1.5f; non-serialized multipliers stay 1.0f.
const DifficultyModifiers& hard_difficulty_modifiers();

// Recovered PlayerProgressSubsystem + GameManager fields read by the module.
// Field offsets documented on each member are native layout offsets. Values in
// this struct are supplied by the session from its own state; the defaults
// below are an explicit "fresh session" configuration, not a claim about
// UObject zero-initialized memory. The Ctx pointer itself is assumed present
// (the fallbacks for a missing Ctx are still modelled through
// manager_present == false where the native code can observe it).
struct LevelRuntimeState {
  int game_level_index = 1;         // Ctx+0x19c (1-based)
  int round_index = 0;              // Ctx+0x274 (0-based)
  int end_round_one_based = 1;      // Ctx+0x1dc compared with round_index+1
  bool end_round_flag = false;      // byte Ctx+0x1e0
  int table_level_threshold = 0;    // Ctx+0x1d8
  bool hard_flag = false;           // byte Ctx+0x254 == 1
  int epoch = 0;                    // Ctx+0x37c
  float price_scale = 1.0f;         // Ctx+0x39c

  int selected_item_id = 0;         // Ctx+0x680 (0 = null pointer)
  int selected_partner_id = 0;      // Ctx+0x688 (0 = null pointer)
  bool selected_is_combo = false;   // byte Ctx+0x690
  int selected_combo_cost = -1;     // Ctx+0x694 (-1 = not cached)

  int change_epoch_cache = -1;      // Ctx+0x674
  int change_count = 0;             // Ctx+0x678

  int reroll_epoch_cache = -1;      // Ctx+0x66c
  int reroll_cached_max = 0;        // Ctx+0x670

  int free_reroll_base = 0;         // free-count object +0x2b4
  int free_reroll_bonus = 0;        // free-count object +0x24c

  bool manager_present = true;      // [Ctx+0x2d0] != null
  int manager_level_count = kCookedGameLevelCount;  // manager+0x120
};

struct ActiveDifficulty {
  bool hard = false;
  const DifficultyModifiers* modifiers = nullptr;
};

// 0x144e0ab30 with the shipping probe constant false.
ActiveDifficulty select_active_difficulty(const LevelRuntimeState& state);

// 0x144e0aec0 (1-based level index; manager + count bounds + cooked lookup).
const RecoveredGameLevel* get_level_data(const LevelRuntimeState& state,
                                         int one_based_level_index);
// 0x144e0a880 (level resolved from Ctx+0x19c).
const RecoveredGameLevel* get_current_game_level(const LevelRuntimeState& state);
// 0x144de6b00: returns the static default round at 0x14793b880
// {InternalLevel=0, FamTableLevel=0, FamAlcoholMax=10, Override=0} when level
// has no rounds; otherwise clamps one_based_round_index into [1, count].
const RecoveredGameLevelRound& get_round_data(
    const RecoveredGameLevel& level, int one_based_round_index);
// 0x144de6ab0: round override > 0 ? override : level.reroll_cost_base.
int get_round_cost_base(const RecoveredGameLevel& level,
                        int one_based_round_index);
// 0x144e0add0.
int get_fam_table_level(const LevelRuntimeState& state);
// 0x144e0b900 (D2: reads round.InternalLevel(+0)).
int resolve_current_fam_table_level(const LevelRuntimeState& state);
// 0x144df0df0: null Ctx or null current level -> 12 (0x144df0eb1 mov eax,0xc);
// otherwise fam_current_alcohol_max(GetRoundData(level, round+1).
// FamAlcoholMax, difficulty.FamAlcoholMaxMultiplier).
int current_fam_alcohol_max(const LevelRuntimeState& state);

// obj[+0x2b4] + obj[+0x24c] with int32 wrapping, negative -> 0.
int free_reroll_count(const LevelRuntimeState& state);

// Per-level cooked ChangeCost entries needed by 0x144df0840/0x144df0940.
struct CookedItemCost {
  int item_id = 0;
  int change_cost = 0;
};

struct CookedComboCost {
  bool random_pair = false;
  int item_id = 0;
  int partner_id = 0;
  int change_cost = 0;
};

struct CookedLevelCosts {
  int level_index = 0;
  std::string name;
  std::vector<CookedItemCost> items;
  std::vector<CookedComboCost> combos;
};

const std::vector<CookedLevelCosts>& cooked_level_costs();
const CookedLevelCosts* find_cooked_level_costs(int one_based_level_index);

// 0x144df0840: first FamSkillItems entry matching item_id -> ChangeCost;
// -1 for null level/item or no match.
int get_single_change_cost(const CookedLevelCosts* level, int item_id);
// 0x144df0940: first non-random combo matching item and partner -> ChangeCost;
// -1 for null level/item or no match (partner_id 0 requires a partnerless
// combo entry, matching native's null-partner compare).
int get_combo_change_cost(const CookedLevelCosts* level, int item_id,
                          int partner_id);

struct RerollCostResult {
  int cost = 0;
  int base_cost = 0;          // clamped base returned by 0x144df0f90
  int count = 0;              // max(argument, 0)
  int delta = 0;              // count - cached baseline (0 on cache reset)
  int free_count = 0;         // max(0, free_reroll_base + free_reroll_bonus)
  int effective_count = 0;    // max(delta - free_count, 0)
  int epoch_cache_after = 0;  // Ctx+0x66c after call
  int cached_max_after = 0;   // Ctx+0x670 after call (unchanged on jge path)
  float reroll_multiplier = 1.0f;  // difficulty +0x34
};

// 0x144df0c30, mutating Ctx+0x66c/+0x670 with native write-back semantics (D1).
RerollCostResult get_reroll_cost(LevelRuntimeState& state, int reroll_count);
// Same calculation on a copy (HUD preview; does not mutate state).
RerollCostResult preview_reroll_cost(const LevelRuntimeState& state,
                                     int reroll_count);

struct RuleChangeCostResult {
  int cost = 0;
  bool used_combo_branch = false;    // combo/partner && selection level has combos
  bool used_combo_lookup = false;    // 0x144df0940 provided the cost
  bool used_single_lookup = false;   // 0x144df0840 provided the cost
  bool used_base_escalation = false; // fallback (changeCount+1)*round cost base
  int lookup_cost = -1;              // raw lookup/cached candidate, -1 if none
  int base_cost = 0;                 // clamped round cost base (base fallback)
  int escalation_count = 0;          // clamped changeCount+1 (base fallback)
  int change_count_after = 0;        // Ctx+0x678 after epoch reset (no inc)
  int change_epoch_after = 0;        // Ctx+0x674 after epoch reset
  int level_index_used = 0;          // resolved selection table level (or 0)
  float price_scale = 1.0f;
  float change_multiplier = 1.0f;    // difficulty +0x38
};

// 0x144df1400. Resets changeCount/caches on epoch mismatch (Ctx+0x674).
RuleChangeCostResult get_fam_rule_change_cost(LevelRuntimeState& state);
RuleChangeCostResult preview_rule_change_cost(const LevelRuntimeState& state);

struct RuleChangePayment {
  int cost = 0;
  int coin_before = 0;
  int coin_after = 0;
  int change_count_after = 0;
  int change_epoch_after = 0;
};

// 0x144df3310 payment side effects: cost=GetFamRuleChangeCost; if cost>0
// coin = clamp32(coin - cost) (native setter 0x144e12810); then always
// increment changeCount (+0x678, int32 wrap). Selection reroll follows in the
// native caller and remains the session selector's responsibility.
RuleChangePayment pay_fam_rule_change_cost(LevelRuntimeState& state,
                                           int coin_before);

struct LevelHudSnapshot {
  int game_level_index = 1;
  int round_index = 0;
  int round_number = 1;             // round_index + 1 (int32 wrap)
  int level_round_count = 0;
  std::string level_name;
  int internal_level = 0;
  int fam_table_level = 0;          // 0x144e0add0
  int resolved_fam_table_level = 0; // 0x144e0b900
  int fam_alcohol_max = 0;          // 0x144df0df0
  bool hard_modifiers_active = false;
  int reroll_cost_base = 10;        // 0x144de6ab0 fallback 10
  int reroll_count = 0;
  int reroll_cost_preview = 0;      // preview_reroll_cost(state, reroll_count)
  int change_count = 0;
  int rule_change_cost_preview = 0; // preview_rule_change_cost(state)
  int free_reroll_count = 0;
};

LevelHudSnapshot make_hud_snapshot(const LevelRuntimeState& state,
                                   int reroll_count);

}  // namespace dg::gameplay::fam::p87_agent43
