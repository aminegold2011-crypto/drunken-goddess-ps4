// p87 agent-43: recovered Fam/level runtime state implementation.
// See p87_agent43_fam_level_state.h for native addresses and D1-D4 notes.
#include "gameplay/p87_agent43_fam_level_state.h"

#include <algorithm>
#include <cstdint>
#include <cstring>
#include <limits>

namespace dg::gameplay::fam::p87_agent43 {
namespace {

// 32-bit two's-complement wrap helpers (native eax/ebx arithmetic).
std::int32_t wrap_add_i32(std::int32_t a, std::int32_t b) {
  const std::uint32_t u = static_cast<std::uint32_t>(a) +
                          static_cast<std::uint32_t>(b);
  std::int32_t out = 0;
  std::memcpy(&out, &u, sizeof(out));
  return out;
}

std::int32_t wrap_sub_i32(std::int32_t a, std::int32_t b) {
  const std::uint32_t u = static_cast<std::uint32_t>(a) -
                          static_cast<std::uint32_t>(b);
  std::int32_t out = 0;
  std::memcpy(&out, &u, sizeof(out));
  return out;
}

// Native round-slot clamp from 0x144de6ab0 / 0x144de6b00:
//   ecx = count - 1; eax = requested - 1;
//   if (eax < ecx) r8 = requested; else r8 = count;
//   slot = max(r8 - 1, 0)
int native_round_slot(int count, int requested) {
  if (count <= 0) {
    return -1;
  }
  std::int32_t r8 = count;
  const std::int32_t ecx = wrap_sub_i32(count, 1);
  const std::int32_t eax = wrap_sub_i32(requested, 1);
  if (eax < ecx) {
    r8 = requested;
  }
  const std::int32_t slot_candidate = wrap_sub_i32(r8, 1);
  return slot_candidate > 0 ? slot_candidate : 0;
}

const RecoveredGameLevelRound& default_round() {
  // Static default returned by GetRoundData 0x144de6b00 when the level has no
  // rounds: at 0x14793b880 the fields are {InternalLevel=0, FamTableLevel=0,
  // FamAlcoholMax=10, RerollCostBaseOverride=0} (dwords [0,0,0xa,0]).
  static const RecoveredGameLevelRound kDefault = [] {
    RecoveredGameLevelRound round;
    round.fam_alcohol_max = 10;
    return round;
  }();
  return kDefault;
}

}  // namespace

const DifficultyModifiers& default_difficulty_modifiers() {
  static const DifficultyModifiers kDefault{};
  return kDefault;
}

const DifficultyModifiers& hard_difficulty_modifiers() {
  // DA_MainGameRule HardModifiers from analysis/gameplay/fam_runtime_recovered.json
  // data_evidence.main_game_rule.hard_modifiers (serialized fields only).
  static const DifficultyModifiers kHard = [] {
    DifficultyModifiers m;
    m.ignore_alcohol_condition_ids = {6};
    m.combo_weight_multipliers[6] = 2.0f;
    m.fam_alcohol_max_multiplier = 1.5f;
    return m;
  }();
  return kHard;
}

ActiveDifficulty select_active_difficulty(const LevelRuntimeState& state) {
  const bool hard =
      state.manager_present &&
      ((state.manager_level_count > 1 &&
        state.game_level_index == state.manager_level_count) ||
       state.hard_flag);
  ActiveDifficulty out;
  out.hard = hard;
  out.modifiers = hard ? &hard_difficulty_modifiers()
                       : &default_difficulty_modifiers();
  return out;
}

const RecoveredGameLevel* get_level_data(const LevelRuntimeState& state,
                                         int one_based_level_index) {
  if (!state.manager_present) {
    return nullptr;
  }
  if (one_based_level_index < 1 ||
      one_based_level_index > state.manager_level_count) {
    return nullptr;
  }
  return find_recovered_game_level(one_based_level_index);
}

const RecoveredGameLevel* get_current_game_level(
    const LevelRuntimeState& state) {
  return get_level_data(state, state.game_level_index);
}

const RecoveredGameLevelRound& get_round_data(
    const RecoveredGameLevel& level, int one_based_round_index) {
  const int count = static_cast<int>(level.rounds.size());
  const int slot = native_round_slot(count, one_based_round_index);
  if (slot < 0) {
    return default_round();
  }
  return level.rounds[static_cast<std::size_t>(slot)];
}

int get_round_cost_base(const RecoveredGameLevel& level,
                        int one_based_round_index) {
  const RecoveredGameLevelRound& round =
      get_round_data(level, one_based_round_index);
  if (round.reroll_cost_base_override > 0) {
    return round.reroll_cost_base_override;
  }
  return level.reroll_cost_base;
}

int get_fam_table_level(const LevelRuntimeState& state) {
  const int level_index = state.game_level_index;
  if (!state.manager_present || state.manager_level_count <= 1 ||
      level_index != state.manager_level_count) {
    return level_index;
  }
  const std::int32_t round_number = wrap_add_i32(state.round_index, 1);
  if (round_number == state.end_round_one_based && state.end_round_flag) {
    return kFinalFamTableLevel;
  }
  const RecoveredGameLevel* level = get_level_data(state, level_index);
  if (level != nullptr) {
    const RecoveredGameLevelRound& round =
        get_round_data(*level, round_number);
    if (round.fam_table_level > 0) {
      return round.fam_table_level;
    }
  }
  return level_index;
}

int resolve_current_fam_table_level(const LevelRuntimeState& state) {
  if (state.manager_present && state.manager_level_count > 1 &&
      state.game_level_index == state.manager_level_count) {
    const std::int32_t round_number = wrap_add_i32(state.round_index, 1);
    if (round_number != state.end_round_one_based) {
      const RecoveredGameLevel* level =
          get_level_data(state, state.game_level_index);
      if (level != nullptr) {
        const RecoveredGameLevelRound& round =
            get_round_data(*level, round_number);
        // D2: native 0x144e0b96f reads dword ptr [rax] = InternalLevel(+0).
        if (round.internal_level >= 2 &&
            round.internal_level > state.table_level_threshold) {
          return kFinalFamTableLevel;
        }
      }
    }
  }
  return get_fam_table_level(state);
}

int free_reroll_count(const LevelRuntimeState& state) {
  // 0x144e2da80: eax = [obj+0x2b4] + [obj+0x24c]; 0x144df0cca clamps <0.
  const std::int32_t sum =
      wrap_add_i32(state.free_reroll_base, state.free_reroll_bonus);
  return sum < 0 ? 0 : sum;
}

int current_fam_alcohol_max(const LevelRuntimeState& state) {
  const RecoveredGameLevel* level = get_current_game_level(state);
  if (level == nullptr) {
    return kAlcoholMaxFallback;
  }
  const RecoveredGameLevelRound& round =
      get_round_data(*level, wrap_add_i32(state.round_index, 1));
  const float mult =
      select_active_difficulty(state).modifiers->fam_alcohol_max_multiplier;
  return fam::fam_current_alcohol_max(round.fam_alcohol_max, mult);
}

const std::vector<CookedLevelCosts>& cooked_level_costs() {
  // Transcribed from analysis/gameplay/extracted/data/game_levels.json
  // (SHA-256 d832d43a...); verified entry-by-entry by the p87_agent43 vectors
  // test against the raw-derived vectors and fam::recovered_game_levels().
  static const std::vector<CookedLevelCosts> kLevels = {
      CookedLevelCosts{
          /*level_index=*/1,
          /*name=*/"DA_GameLevel_01",
          /*items=*/{{1, 100}, {3, 50}, {4, 100}, {5, 50}, {7, 100}},
          /*combos=*/{},
      },
      CookedLevelCosts{
          /*level_index=*/2,
          /*name=*/"DA_GameLevel_02",
          /*items=*/{{1, 100},
                     {3, 50},
                     {8, 100},
                     {19, 200},
                     {9, 200},
                     {5, 50},
                     {7, 100}},
          /*combos=*/{{false, 8, 9, 210},
                      {false, 1, 19, 210},
                      {false, 8, 7, 210},
                      {false, 8, 1, 140},
                      {false, 3, 19, 175},
                      {true, 0, 0, 0}},
      },
      CookedLevelCosts{
          /*level_index=*/3,
          /*name=*/"DA_GameLevel_03",
          /*items=*/{{2, 100},
                     {8, 100},
                     {9, 200},
                     {11, 200},
                     {12, 200},
                     {19, 200},
                     {13, 200},
                     {6, 200},
                     {14, 300},
                     {5, 50},
                     {7, 100}},
          /*combos=*/{{false, 2, 12, 210},
                      {false, 19, 11, 280},
                      {false, 14, 19, 350},
                      {false, 14, 12, 350},
                      {false, 14, 9, 350},
                      {false, 13, 11, 280},
                      {false, 13, 6, 280},
                      {false, 13, 2, 210},
                      {true, 0, 0, 0}},
      },
      CookedLevelCosts{
          /*level_index=*/4,
          /*name=*/"DA_GameLevel_04",
          /*items=*/{{2, 100},
                     {8, 100},
                     {9, 200},
                     {11, 200},
                     {12, 200},
                     {19, 200},
                     {13, 200},
                     {14, 300},
                     {15, 200},
                     {16, 200},
                     {6, 200},
                     {17, 300},
                     {5, 50},
                     {7, 100}},
          /*combos=*/{{false, 17, 11, 350},
                      {false, 17, 6, 350},
                      {false, 17, 2, 280},
                      {false, 15, 19, 280},
                      {false, 15, 9, 280},
                      {false, 15, 2, 210},
                      {false, 2, 12, 210},
                      {false, 19, 11, 280},
                      {false, 14, 19, 350},
                      {false, 14, 12, 350},
                      {false, 14, 9, 350},
                      {false, 13, 11, 280},
                      {false, 13, 6, 280},
                      {false, 13, 2, 210},
                      {true, 0, 0, 0}},
      },
      CookedLevelCosts{
          /*level_index=*/5,
          /*name=*/"DA_GameLevel_05",
          /*items=*/{{2, 100},
                     {8, 100},
                     {9, 200},
                     {11, 200},
                     {12, 200},
                     {19, 200},
                     {13, 200},
                     {14, 300},
                     {15, 200},
                     {16, 200},
                     {6, 200},
                     {17, 300},
                     {5, 50},
                     {7, 100}},
          /*combos=*/{},
      },
  };
  return kLevels;
}

const CookedLevelCosts* find_cooked_level_costs(int one_based_level_index) {
  for (const CookedLevelCosts& level : cooked_level_costs()) {
    if (level.level_index == one_based_level_index) {
      return &level;
    }
  }
  return nullptr;
}

int get_single_change_cost(const CookedLevelCosts* level, int item_id) {
  if (level == nullptr || item_id == 0) {
    return -1;
  }
  for (const CookedItemCost& item : level->items) {
    if (item.item_id == item_id) {
      return item.change_cost;
    }
  }
  return -1;
}

int get_combo_change_cost(const CookedLevelCosts* level, int item_id,
                          int partner_id) {
  if (level == nullptr || item_id == 0) {
    return -1;
  }
  for (const CookedComboCost& combo : level->combos) {
    if (combo.random_pair) {
      continue;
    }
    if (combo.item_id == item_id && combo.partner_id == partner_id) {
      return combo.change_cost;
    }
  }
  return -1;
}

RerollCostResult get_reroll_cost(LevelRuntimeState& state, int reroll_count) {
  RerollCostResult out;

  // 0x144df0f90: base cost, fallback 10 when current game level is null.
  const RecoveredGameLevel* level = get_current_game_level(state);
  int base = kLevelRerollFallback;
  if (level != nullptr) {
    base = get_round_cost_base(*level, wrap_add_i32(state.round_index, 1));
  }
  if (base < 0) {
    base = 0;
  }
  out.base_cost = base;

  // 0x144df0c60: count = max(argument, 0).
  const int count = reroll_count < 0 ? 0 : reroll_count;
  out.count = count;

  // D1: native cache write-back at 0x144df0c67..0x144df0c8a.
  std::int32_t delta = 0;
  if (state.reroll_epoch_cache == state.epoch &&
      count >= state.reroll_cached_max) {
    delta = wrap_sub_i32(count, state.reroll_cached_max);
    // Native does NOT write +0x670 on this path.
  } else {
    state.reroll_epoch_cache = state.epoch;
    state.reroll_cached_max = count;
    delta = 0;
  }
  if (delta < 0) {
    delta = 0;
  }
  out.delta = delta;

  const int free = free_reroll_count(state);
  out.free_count = free;
  std::int32_t effective = wrap_sub_i32(delta, free);
  if (effective < 0) {
    effective = 0;
  }
  out.effective_count = effective;

  // 0x144df0c99: difficulty DrinkRerollCostMultiplier (+0x34).
  const float mult =
      select_active_difficulty(state).modifiers->drink_reroll_cost_multiplier;
  out.reroll_multiplier = mult;

  out.cost = fam::fam_cost_scaler(
      static_cast<std::int64_t>(effective) * static_cast<std::int64_t>(base),
      static_cast<double>(state.price_scale), static_cast<double>(mult));
  out.epoch_cache_after = state.reroll_epoch_cache;
  out.cached_max_after = state.reroll_cached_max;
  return out;
}

RerollCostResult preview_reroll_cost(const LevelRuntimeState& state,
                                     int reroll_count) {
  LevelRuntimeState copy = state;
  return get_reroll_cost(copy, reroll_count);
}

RuleChangeCostResult get_fam_rule_change_cost(LevelRuntimeState& state) {
  RuleChangeCostResult out;
  out.price_scale = state.price_scale;

  // 0x144df1414..0x144df145d: epoch mismatch zeroes changeCount (+0x678),
  // +0x698/+0x6a0, byte +0x6b0, byte +0x6a8, -1 in +0x6ac and +0x6b4, and
  // stores the new epoch in +0x674. Native does NOT reset +0x694
  // (selected_combo_cost) on this path. Only changeCount changes the numeric
  // result computed below; the selector-cache fields are not read here.
  if (state.change_epoch_cache != state.epoch) {
    state.change_count = 0;
    state.change_epoch_cache = state.epoch;
  }
  out.change_count_after = state.change_count;
  out.change_epoch_after = state.change_epoch_cache;

  const float change_mult =
      select_active_difficulty(state).modifiers
          ->fam_rule_change_cost_multiplier;
  out.change_multiplier = change_mult;

  // 0x144df147a..0x144df1484: selection level = ResolveGameLevelByIndex(
  // GetCurrentFamTableLevel(Ctx)).
  const int table_level = get_fam_table_level(state);
  const RecoveredGameLevel* selection_level =
      get_level_data(state, table_level);
  const CookedLevelCosts* cost_table =
      selection_level != nullptr
          ? find_cooked_level_costs(selection_level->level_index)
          : nullptr;
  out.level_index_used =
      selection_level != nullptr ? selection_level->level_index : 0;

  const bool combo_or_partner =
      state.selected_is_combo || state.selected_partner_id != 0;
  const bool level_has_combos =
      selection_level != nullptr && selection_level->fam_skill_combos_count != 0;

  if (combo_or_partner && selection_level != nullptr && level_has_combos) {
    // 0x144df14a0..0x144df14d7: cached +0x694 != -1 else 0x144df0940.
    out.used_combo_branch = true;
    int candidate = state.selected_combo_cost;
    if (candidate == -1) {
      candidate = get_combo_change_cost(cost_table, state.selected_item_id,
                                        state.selected_partner_id);
      if (candidate != -1) {
        out.used_combo_lookup = true;
      }
    }
    out.lookup_cost = candidate;
    if (candidate != -1) {
      const std::int64_t clamped = candidate < 0 ? 0 : candidate;
      out.cost = fam::fam_cost_scaler(clamped,
                                      static_cast<double>(state.price_scale),
                                      static_cast<double>(change_mult));
      return out;
    }
  } else {
    // 0x144df14cc..0x144df14d2: GetSingleChangeCost(level, currentItem).
    const int candidate =
        get_single_change_cost(cost_table, state.selected_item_id);
    out.lookup_cost = candidate;
    if (candidate != -1) {
      out.used_single_lookup = true;
      const std::int64_t clamped = candidate < 0 ? 0 : candidate;
      out.cost = fam::fam_cost_scaler(clamped,
                                      static_cast<double>(state.price_scale),
                                      static_cast<double>(change_mult));
      return out;
    }
  }

  // 0x144df153c..0x144df1623: base escalation. Uses GetCurrentGameLevel
  // (Ctx+0x19c), not the table-level selection asset.
  out.used_base_escalation = true;
  const RecoveredGameLevel* game_level = get_current_game_level(state);
  int base = kLevelRerollFallback;
  if (game_level != nullptr) {
    base = get_round_cost_base(*game_level, wrap_add_i32(state.round_index, 1));
  }
  if (base < 0) {
    base = 0;
  }
  out.base_cost = base;

  int escalation = wrap_add_i32(state.change_count, 1);
  if (escalation < 0) {
    escalation = 0;
  }
  out.escalation_count = escalation;
  out.cost = fam::fam_cost_scaler(
      static_cast<std::int64_t>(escalation) * static_cast<std::int64_t>(base),
      static_cast<double>(state.price_scale), static_cast<double>(change_mult));
  return out;
}

RuleChangeCostResult preview_rule_change_cost(const LevelRuntimeState& state) {
  LevelRuntimeState copy = state;
  return get_fam_rule_change_cost(copy);
}

RuleChangePayment pay_fam_rule_change_cost(LevelRuntimeState& state,
                                           int coin_before) {
  const RuleChangeCostResult quote = get_fam_rule_change_cost(state);
  RuleChangePayment out;
  out.cost = quote.cost;
  out.coin_before = coin_before;
  out.coin_after = coin_before;
  if (quote.cost > 0) {
    const std::int64_t combined = static_cast<std::int64_t>(coin_before) -
                                  static_cast<std::int64_t>(quote.cost);
    const std::int64_t lo = std::numeric_limits<std::int32_t>::min();
    const std::int64_t hi = std::numeric_limits<std::int32_t>::max();
    const std::int64_t clamped =
        combined < lo ? lo : (combined > hi ? hi : combined);
    out.coin_after = static_cast<int>(clamped);
  }
  // 0x144df3365 increments changeCount unconditionally.
  state.change_count = wrap_add_i32(state.change_count, 1);
  out.change_count_after = state.change_count;
  out.change_epoch_after = state.change_epoch_cache;
  return out;
}

LevelHudSnapshot make_hud_snapshot(const LevelRuntimeState& state,
                                   int reroll_count) {
  LevelHudSnapshot out;
  out.game_level_index = state.game_level_index;
  out.round_index = state.round_index;
  out.round_number = wrap_add_i32(state.round_index, 1);
  const RecoveredGameLevel* level = get_current_game_level(state);
  const RecoveredGameLevelRound& round =
      level != nullptr ? get_round_data(*level, out.round_number)
                       : default_round();
  out.level_round_count =
      level != nullptr ? static_cast<int>(level->rounds.size()) : 0;
  out.level_name = level != nullptr ? level->name : std::string();
  out.internal_level = round.internal_level;
  out.fam_table_level = get_fam_table_level(state);
  out.resolved_fam_table_level = resolve_current_fam_table_level(state);
  out.fam_alcohol_max = current_fam_alcohol_max(state);
  out.hard_modifiers_active = select_active_difficulty(state).hard;
  out.reroll_cost_base =
      level != nullptr ? get_round_cost_base(*level, out.round_number)
                       : kLevelRerollFallback;
  out.reroll_count = reroll_count;
  out.reroll_cost_preview = preview_reroll_cost(state, reroll_count).cost;
  out.change_count = state.change_count;
  out.rule_change_cost_preview = preview_rule_change_cost(state).cost;
  out.free_reroll_count = free_reroll_count(state);
  return out;
}

}  // namespace dg::gameplay::fam::p87_agent43
