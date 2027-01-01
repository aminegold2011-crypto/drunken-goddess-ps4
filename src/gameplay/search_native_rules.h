// Drunken Goddess Reflux PS4 port - recovered native search rule predicates
// (task p16, helper agent-23).
//
// Exposes the p06-recovered predicate bodies for U11 (SoulEnduresRecall /
// HasEscapeSpecialSoul), U12/U18 (BP reward interaction flow, native reward
// effect decision and vtable slot map) and U19 (NotifyFamDefeatedBySkillItem
// TSet scan + GrantKeyItem return semantics) as dependency-free host/PS4
// C++17 code. The search runtime therefore no longer has to leave these
// recovered rules unexposed or model them with guessed formulas.
//
// Every function is a 1:1 port of the recovered rule body recorded in
// docs/gameplay/search_rules_recovered.md (U11/U12/U18/U19) and
// analysis/gameplay/search_rules_recovered.json, and is checked against the
// matching p06 oracle vectors in
// analysis/gameplay/p06_search_rules_vectors.json by
// tests/gameplay/test_p16_agent23_search_native_rules.cpp.
//
// Evidence addresses (shipping exe, image base 0x140000000):
//   U11  SoulEnduresRecall      0x144d92950 -> HasKeyItem 0x144e2e7e0
//        HasEscapeSpecialSoul   0x144d91a70 (list +0x238/+0x240 stride 0x28,
//                                class 0x144d063e0, IsSoulAcquired 0x144e2ea20)
//        FName KEY_GODDESS_FRAGMENT 0x147939960
//   U12  BP_InteractObjectReward ExecuteUbergraph / On Confierm Reward /
//        OnEndedDelegate_Event (K2 extraction agent-2)
//   U18  native reward effect vtable slots (10 mapped entries below)
//   U19  NotifyFamDefeatedBySkillItem 0x144d24ba0 -> 0x144e2f190
//        GrantKeyItem 0x144e2e240 (challenge gate 0x144e0c540)
//
// Explicitly NOT covered here (documented blockers, no invented logic):
//   - C05 battle/drink effect combination and consumption math for
//     SelfDestructTrick(3 uses) / EscapeSpecialSouls(Ice01..03) /
//     CheckSkillItem(DA_SkillItemV2_0001);
//   - C06 native reward effect bodies beyond the recovered 10-slot map;
//   - C08 connecting NotifyFamDefeatedBySkillItem to the battle reward
//     handler for DA_SkillItemV2_0009 (reflection-name binding +0x34/+0x2c is
//     a high-confidence inference from the cooked chain);
//   - special-key notification helpers (0x14130a6e0 / 0x144dd9de0) and key
//     item definition callbacks (def+0x68 stride 0x28) are not modelled in
//     KeyItemDef, so the catalog adapter below only performs the recovered
//     key-item bookkeeping through search::grant_key_item().
#pragma once

#include <cstdint>
#include <functional>
#include <optional>
#include <string_view>
#include <utility>
#include <vector>

#include "gameplay/search_collection.h"

namespace dg::gameplay::search_rules {

// ---------------------------------------------------------------------------
// U11 - SelfDestructTrick / EscapeSpecialSouls / recall predicates
// ---------------------------------------------------------------------------

// SoulEnduresRecall 0x144d92950: HasKeyItem(KEY_GODDESS_FRAGMENT) on the
// current key list (soul+0xc8 / +0xd0). The ever-acquired variant is
// HasEverAcquiredKeyItem 0x144e2e7a0 (+0xd8 / +0xe0) and is not this predicate.
bool native_soul_endures_recall(const search::SearchState& state);
bool native_soul_endures_recall(const std::vector<std::string_view>& current_keys);

// One entry of the HasEscapeSpecialSoul subsystem list (+0x238/+0x240,
// stride 0x28, class descriptor 0x144d063e0).
struct NativeEscapeSoulEntry {
  int field_34 = 0;      // entry+0x34 must be nonzero
  bool class_ok = true;  // class descriptor matched 0x144d063e0
  std::vector<std::string_view> soul_ids;
};

// HasEscapeSpecialSoul 0x144d91a70: first entry with nonzero +0x34, matching
// class, non-empty soul_ids where every id satisfies IsSoulAcquired
// 0x144e2ea20 (acquired count > 0) returns true; otherwise false.
bool native_has_escape_special_soul(
    const std::vector<NativeEscapeSoulEntry>& entries,
    const search::SearchState& state);
bool native_has_escape_special_soul(
    const std::vector<NativeEscapeSoulEntry>& entries,
    const std::vector<std::pair<std::string_view, int>>& acquired_counts);

// NOTE (C05 blocker): the predicate body (+0x238/+0x240 entries, +0x34 gate,
// soul_ids list) is recovered and callers pass the subsystem entries directly,
// but how the runtime splits DA_MainGameRule.EscapeSpecialSouls
// (SOULS_UNIQUE_ICE01..03 in search_collection_data.inc) into those entries
// was not separately traced. No adapter is provided for that grouping.

// ---------------------------------------------------------------------------
// U12 / U18 - reward interaction flow, effect decision and vtable slots
// ---------------------------------------------------------------------------

// BP_InteractObjectReward (U12), recovered from the agent-2 K2 extraction:
//   Interacted -> On Confierm Reward binds/activates every valid effect;
//   OnEndedDelegate_Event grants only when bIsSpendSearchCost is true.
// `effect_count` is RewardEffects.Num(); `active_effect_count` counts entries
// whose effect is valid (the oracle's {"valid": true/false} filter).
struct NativeBpRewardInteractionOutcome {
  int bound = 0;
  bool granted_event = false;
  bool rejected_broadcast = false;
  bool broadcast_acquired = false;
  bool can_interact = true;
  bool reduce_search_count = false;
  bool cleanup = false;
};
NativeBpRewardInteractionOutcome native_bp_reward_interaction(
    int effect_count, int active_effect_count, bool spend_search_cost,
    bool delegate_fired);

// Native reward effect flow (U18):
//   0 effects           -> bound 0, no grant/reject/pending/cleanup;
//   >=1 effects, !ended -> bound n, pending;
//   all ended && spend  -> bound n, granted + cleanup;
//   all ended && !spend -> bound n, rejected, CanInteract stays true.
struct NativeRewardEffectDecision {
  int bound = 0;
  bool granted = false;
  bool rejected = false;
  bool cleanup = false;
  bool pending = false;
};
NativeRewardEffectDecision native_reward_effect_decision(
    int effect_count, bool spend_search_cost, bool all_ended);

// Recovered native reward effect vtable slot -> shipping-exe address
// (U18 table, 10 mapped entries). `effect_class` is the native effect class
// name ("AcquireSoul", "AddCoin", "EventScript", "InteractObjectReward",
// "Rabbit"). Unmapped pairs return "unmapped" (never a guessed address).
std::string_view native_reward_slot(std::string_view effect_class, int slot);

// ---------------------------------------------------------------------------
// U19 - GrantOnFamDefeatedBy key-item hook
// ---------------------------------------------------------------------------

// One entry of the TSet at this+0x370 scanned by NotifyFamDefeatedBySkillItem
// 0x144e2f190. `resolved_item_id` is the dword at +0x34 of the soft-pointer
// target resolved by 0x144df29e0 (std::nullopt when resolution failed).
struct NativeFamDefeatKeyEntry {
  std::string_view key;
  std::optional<int> resolved_item_id;
  bool obj_null = false;       // obj == null -> skipped
  bool soft_flag_80 = true;    // qword[obj+0x80] == 0 -> skipped
};

struct NativeFamDefeatNotifyOutcome {
  bool result = false;
  std::vector<std::string_view> matched;  // keys collected from the TSet
  std::vector<std::string_view> calls;    // GrantKeyItem calls, in order
};

// NotifyFamDefeatedBySkillItem 0x144e2f190:
//   item null or dword[item+0x34] == 0 -> false, no GrantKeyItem call;
//   collects every matching key, then calls GrantKeyItem for each key in
//   collection order and OR-accumulates the results without short-circuit.
NativeFamDefeatNotifyOutcome native_notify_fam_defeated_by_skill_item(
    int skill_item_id, const std::vector<NativeFamDefeatKeyEntry>& entries,
    const std::function<bool(std::string_view)>& grant_key_item);

// GrantKeyItem 0x144e2e240 native return value over the current search
// bookkeeping: challenge gate 0x144e0c540 -> false; unknown key -> false;
// duplicate key (already current) -> true, appending to the ever list only if
// a legacy snapshot lacked it; otherwise the current/ever lists are updated
// through search::grant_key_item() (first grant unlocks drinks) and the call
// returns true.
bool native_grant_key_item(const search::Catalog& catalog,
                           search::SearchState& state,
                           std::string_view key_item_id);

// Build the TSet scan input from the cooked key-item catalog: every key item
// whose GrantOnFamDefeatedBy resolved to a nonzero SkillItemID (only
// KEY_GODDESS_FRAGMENT -> 9 in the shipped assets).
std::vector<NativeFamDefeatKeyEntry> native_fam_defeat_key_entries(
    const search::Catalog& catalog);

// Catalog/SearchState adapter: scans the cooked key-item entries with
// native_notify_fam_defeated_by_skill_item and grants through
// native_grant_key_item. Battle caller wiring remains an explicit blocker C08.
NativeFamDefeatNotifyOutcome native_notify_fam_defeated_catalog(
    const search::Catalog& catalog, search::SearchState& state,
    int skill_item_id);

}  // namespace dg::gameplay::search_rules
