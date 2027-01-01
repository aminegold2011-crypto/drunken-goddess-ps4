// Drunken Goddess Reflux PS4 port - recovered native search rule predicates
// (task p16, helper agent-23). See search_native_rules.h for evidence.
#include "gameplay/search_native_rules.h"

#include <algorithm>
#include <utility>

namespace dg::gameplay::search_rules {

namespace {

bool contains_key(const std::vector<std::string_view>& keys, std::string_view key) {
  return std::find(keys.begin(), keys.end(), key) != keys.end();
}

int acquired_count_from(
    const std::vector<std::pair<std::string_view, int>>& acquired_counts,
    std::string_view soul_id) {
  for (const auto& entry : acquired_counts) {
    if (entry.first == soul_id) return entry.second;
  }
  return 0;
}

}  // namespace

// ---------------------------------------------------------------------------
// U11
// ---------------------------------------------------------------------------

bool native_soul_endures_recall(const search::SearchState& state) {
  // 0x144d92950 builds FName "KEY_GODDESS_FRAGMENT" (0x147939960) and calls
  // HasKeyItem 0x144e2e7e0 on the current key list (+0xc8/+0xd0).
  return state.owns_key_item("KEY_GODDESS_FRAGMENT");
}

bool native_soul_endures_recall(const std::vector<std::string_view>& current_keys) {
  return contains_key(current_keys, "KEY_GODDESS_FRAGMENT");
}

bool native_has_escape_special_soul(
    const std::vector<NativeEscapeSoulEntry>& entries,
    const search::SearchState& state) {
  for (const auto& entry : entries) {
    if (!entry.class_ok) continue;
    if (entry.field_34 == 0) continue;
    if (entry.soul_ids.empty()) continue;
    bool all_acquired = true;
    for (const auto soul_id : entry.soul_ids) {
      // IsSoulAcquired 0x144e2ea20: acquired count map > 0 (missing == 0).
      if (state.acquired_soul_count(soul_id) <= 0) {
        all_acquired = false;
        break;
      }
    }
    if (all_acquired) return true;
  }
  return false;
}

bool native_has_escape_special_soul(
    const std::vector<NativeEscapeSoulEntry>& entries,
    const std::vector<std::pair<std::string_view, int>>& acquired_counts) {
  for (const auto& entry : entries) {
    if (!entry.class_ok) continue;
    if (entry.field_34 == 0) continue;
    if (entry.soul_ids.empty()) continue;
    bool all_acquired = true;
    for (const auto soul_id : entry.soul_ids) {
      // Oracle model: int(acquired.get(i, 0)) >= 1.
      if (acquired_count_from(acquired_counts, soul_id) < 1) {
        all_acquired = false;
        break;
      }
    }
    if (all_acquired) return true;
  }
  return false;
}

// ---------------------------------------------------------------------------
// U12 / U18
// ---------------------------------------------------------------------------

NativeBpRewardInteractionOutcome native_bp_reward_interaction(
    int effect_count, int active_effect_count, bool spend_search_cost,
    bool delegate_fired) {
  NativeBpRewardInteractionOutcome out;
  // Oracle bp_reward_interaction: n == 0 returns the default outcome; n > 0
  // binds every effect regardless of validity/delegate state.
  if (effect_count == 0) return out;
  out.bound = effect_count;
  if (active_effect_count <= 0 || !delegate_fired) return out;
  out.cleanup = true;
  if (spend_search_cost) {
    out.granted_event = true;
    out.broadcast_acquired = true;
    out.can_interact = false;
    out.reduce_search_count = true;
  } else {
    out.rejected_broadcast = true;
    out.can_interact = true;
  }
  return out;
}

NativeRewardEffectDecision native_reward_effect_decision(
    int effect_count, bool spend_search_cost, bool all_ended) {
  NativeRewardEffectDecision out;
  // Oracle reward_effect_decision: int(effect_count) == 0 -> no bind/grant/
  // reject/pending/cleanup.
  if (effect_count == 0) return out;
  out.bound = effect_count;
  if (!all_ended) {
    out.pending = true;
    return out;
  }
  if (spend_search_cost) {
    out.granted = true;
    out.cleanup = true;
  } else {
    out.rejected = true;
  }
  return out;
}

std::string_view native_reward_slot(std::string_view effect_class, int slot) {
  struct SlotEntry {
    std::string_view effect_class;
    int slot;
    std::string_view address;
  };
  // U18 recovered native reward effect vtable slots (p06 oracle
  // NATIVE_REWARD_SLOTS, 10 mapped entries).
  static constexpr SlotEntry kSlots[] = {
      {"AcquireSoul", 84, "0x144dcd070"},
      {"AcquireSoul", 85, "0x144dcbe00"},
      {"AddCoin", 85, "0x144dcc790"},
      {"AddCoin", 87, "0x144d18f60"},
      {"EventScript", 85, "0x144dcc8b0"},
      {"InteractObjectReward", 112, "0x144dc8e60"},
      {"InteractObjectReward", 159, "0x144dc9e30"},
      {"Rabbit", 111, "0x144dcaf30"},
      {"Rabbit", 112, "0x144dcaf80"},
      {"Rabbit", 159, "0x144dcbab0"},
  };
  for (const auto& entry : kSlots) {
    if (entry.effect_class == effect_class && entry.slot == slot) {
      return entry.address;
    }
  }
  return "unmapped";
}

// ---------------------------------------------------------------------------
// U19
// ---------------------------------------------------------------------------

NativeFamDefeatNotifyOutcome native_notify_fam_defeated_by_skill_item(
    int skill_item_id, const std::vector<NativeFamDefeatKeyEntry>& entries,
    const std::function<bool(std::string_view)>& grant_key_item) {
  NativeFamDefeatNotifyOutcome out;
  // 0x144e2f190: item == null or dword[item+0x34] == 0 -> return false.
  if (skill_item_id == 0) return out;
  for (const auto& entry : entries) {
    if (entry.obj_null || !entry.soft_flag_80) continue;
    if (!entry.resolved_item_id.has_value()) continue;
    if (*entry.resolved_item_id == skill_item_id) {
      out.matched.push_back(entry.key);
    }
  }
  // Call GrantKeyItem for every match; OR-accumulate without short-circuit.
  for (const auto key : out.matched) {
    out.calls.push_back(key);
    if (grant_key_item && grant_key_item(key)) {
      out.result = true;
    }
  }
  return out;
}

bool native_grant_key_item(const search::Catalog& catalog,
                           search::SearchState& state,
                           std::string_view key_item_id) {
  // GrantKeyItem 0x144e2e240: challenge gate 0x144e0c540 true -> false.
  if (state.challenge_mode) return false;
  const search::KeyItemDef* item = catalog.find_key_item(key_item_id);
  if (item == nullptr) return false;
  // Dedupe-append returns true even for a duplicate (already current). The
  // ever list still gains the key if a legacy snapshot had it current only
  // (oracle grant_key_item lines 882-893: broadcast when not both before).
  if (state.owns_key_item(key_item_id)) {
    if (!state.ever_had_key_item(key_item_id)) {
      state.ever_acquired_key_items.push_back(key_item_id);
    }
    return true;
  }
  const search::KeyGrantResult grant =
      search::grant_key_item(catalog, state, key_item_id);
  return grant.granted || state.owns_key_item(key_item_id);
}

std::vector<NativeFamDefeatKeyEntry> native_fam_defeat_key_entries(
    const search::Catalog& catalog) {
  std::vector<NativeFamDefeatKeyEntry> entries;
  for (const auto& item : catalog.key_items) {
    if (item.grant_on_fam_defeated_by_skill == 0) continue;
    NativeFamDefeatKeyEntry entry;
    entry.key = item.key_item_id;
    entry.resolved_item_id = item.grant_on_fam_defeated_by_skill;
    entry.obj_null = false;
    entry.soft_flag_80 = true;
    entries.push_back(entry);
  }
  return entries;
}

NativeFamDefeatNotifyOutcome native_notify_fam_defeated_catalog(
    const search::Catalog& catalog, search::SearchState& state,
    int skill_item_id) {
  const auto entries = native_fam_defeat_key_entries(catalog);
  return native_notify_fam_defeated_by_skill_item(
      skill_item_id, entries,
      [&](std::string_view key) {
        return native_grant_key_item(catalog, state, key);
      });
}

}  // namespace dg::gameplay::search_rules
