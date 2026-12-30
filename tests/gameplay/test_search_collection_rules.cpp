// Availability, soul collection, progression and completion tests for g03.
#include <cstddef>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "gameplay/search_collection.h"
#include "search_collection_test_helpers.h"
#include "test_harness.h"

using namespace dg::gameplay::search;
using namespace dg::test::search_helpers;

DG_TEST(interact_availability_rules) {
    const Catalog& catalog = default_catalog();

    InteractAvailability availability = evaluate_spot_availability(catalog, active_state(catalog), "Nope");
    DG_CHECK(!availability.available);
    DG_CHECK(availability.reason == InteractDenyReason::UnknownSpot);

    SearchState state = make_initial_state(catalog);
    availability = evaluate_spot_availability(catalog, state, "Stool");
    DG_CHECK(!availability.available);
    DG_CHECK(availability.reason == InteractDenyReason::SearchInactive);
    DG_CHECK_EQ(availability.script, "CS_Serach_ConfirmFinishSearch");
    DG_CHECK_EQ(availability.action_text, "@text:DA_LocalizeTextData_UI:SYS_BAR_FEMME");

    state = active_state(catalog);
    availability = evaluate_spot_availability(catalog, state, "Stool");
    DG_CHECK(availability.available);
    DG_CHECK(availability.reason == InteractDenyReason::None);
    DG_CHECK(availability.da_enabled);
    DG_CHECK(availability.appear_ok);
    DG_CHECK(availability.lose_ok);
    DG_CHECK(availability.room_ok);
    DG_CHECK(availability.key_ok);
    state.fam_in_room = true;
    availability = evaluate_spot_availability(catalog, state, "Stool");
    DG_CHECK(availability.available);
    DG_CHECK_EQ(availability.action_text, "@text:DA_LocalizeTextData_UI:SYS_BAR_NOFEMME");
    state = active_state(catalog, true);
    availability = evaluate_spot_availability(catalog, state, "Stool");
    DG_CHECK(!availability.available);
    DG_CHECK(availability.reason == InteractDenyReason::LoseNotAllowed);
    DG_CHECK(!availability.lose_ok);

    state = active_state(catalog, false);
    availability = evaluate_spot_availability(catalog, state, "BookPile");
    DG_CHECK(availability.available);
    DG_CHECK_EQ(availability.script, "CS_Search_Tips");
    state = active_state(catalog, true);
    availability = evaluate_spot_availability(catalog, state, "BookPile");
    DG_CHECK(!availability.available);
    DG_CHECK(availability.reason == InteractDenyReason::AppearOnMismatch);
    DG_CHECK(!availability.appear_ok);

    availability = evaluate_spot_availability(catalog, active_state(catalog, true), "DoorToBar");
    DG_CHECK(availability.available);
    availability = evaluate_spot_availability(catalog, active_state(catalog, true), "ToiletPainting");
    DG_CHECK(availability.available);
    availability = evaluate_spot_availability(catalog, active_state(catalog, true), "RabbitToilet");
    DG_CHECK(availability.available);
    availability = evaluate_spot_availability(catalog, active_state(catalog, false), "RabbitToilet");
    DG_CHECK(!availability.available);
    DG_CHECK(availability.reason == InteractDenyReason::AppearOnMismatch);

    state = active_state(catalog);
    availability = evaluate_spot_availability(catalog, state, "FamRoomPainting");
    DG_CHECK(!availability.available);
    DG_CHECK(availability.reason == InteractDenyReason::InsideFamRoomRequired);
    DG_CHECK(!availability.room_ok);
    state.player_in_fam_room = true;
    availability = evaluate_spot_availability(catalog, state, "FamRoomPainting");
    DG_CHECK(availability.available);

    state = active_state(catalog);
    state.player_in_fam_room = true;
    availability = evaluate_spot_availability(catalog, state, "RabbitFamRoomChair");
    DG_CHECK(!availability.available);
    DG_CHECK(availability.reason == InteractDenyReason::MissingRequiredKeyItem);
    DG_CHECK(!availability.key_ok);
    state.owned_key_items.push_back("KEY_GODDESS_FRAGMENT");
    availability = evaluate_spot_availability(catalog, state, "RabbitFamRoomChair");
    DG_CHECK(availability.available);

    state = active_state(catalog);
    availability = evaluate_spot_availability(catalog, state, "DoorToToilet");
    DG_CHECK(!availability.available);
    DG_CHECK(availability.reason == InteractDenyReason::DataAssetDisabled);
    DG_CHECK(!availability.da_enabled);
    DG_CHECK_EQ(availability.focusing_text, "@text:DA_LocalizeTextData_UI:SYS_BAR_TOILET_DOOR");
    state.enabled_spots_override.push_back("DoorToToilet");
    availability = evaluate_spot_availability(catalog, state, "DoorToToilet");
    DG_CHECK(availability.available);
    DG_CHECK_EQ(availability.script, "CS_Search_DoorToToilet");

    state = active_state(catalog);
    state.disabled_spots_override.push_back("Stool");
    availability = evaluate_spot_availability(catalog, state, "Stool");
    DG_CHECK(!availability.available);
    DG_CHECK(availability.reason == InteractDenyReason::DataAssetDisabled);

    // FamRoomMemo / FamRoomDocuments only exist as disabled DataAssets; the
    // interact-point fallback keeps them disabled until an override enables them.
    state = active_state(catalog);
    availability = evaluate_spot_availability(catalog, state, "FamRoomMemo");
    DG_CHECK(!availability.available);
    DG_CHECK(availability.reason == InteractDenyReason::DataAssetDisabled);
    DG_CHECK_EQ(availability.script, "CS_Search_FamRoomMemo");
    availability = evaluate_spot_availability(catalog, state, "FamRoomDocuments");
    DG_CHECK(!availability.available);
    DG_CHECK(availability.reason == InteractDenyReason::DataAssetDisabled);
    DG_CHECK_EQ(availability.script, "CS_Search_FamRoomDocuments");
    state.enabled_spots_override.push_back("FamRoomMemo");
    state.enabled_spots_override.push_back("FamRoomDocuments");
    DG_CHECK(evaluate_spot_availability(catalog, state, "FamRoomMemo").available);
    DG_CHECK(evaluate_spot_availability(catalog, state, "FamRoomDocuments").available);

    DG_CHECK_EQ(std::string_view(interact_deny_reason_name(InteractDenyReason::DataAssetDisabled)),
                "DataAssetDisabled");
    DG_CHECK_EQ(
        std::string_view(interact_deny_reason_name(InteractDenyReason::MissingRequiredKeyItem)),
        "MissingRequiredKeyItem");
}

DG_TEST(soul_availability_and_fixed_spots) {
    const Catalog& catalog = default_catalog();
    RuleHooks hooks;
    const SoulDef* ice1 = catalog.find_soul("SOULS_UNIQUE_ICE01");
    const SoulDef* ice2 = catalog.find_soul("SOULS_UNIQUE_ICE02");
    const SoulDef* lust5 = catalog.find_soul("SOULS_COMMON_LUST05");
    const SoulDef* charity = catalog.find_soul("SOULS_UNIQUE_CHARITY01");
    DG_CHECK(ice1 != nullptr && ice2 != nullptr && lust5 != nullptr && charity != nullptr);
    if (ice1 == nullptr || ice2 == nullptr || lust5 == nullptr || charity == nullptr) return;

    SearchState win = active_state(catalog, false);
    // Native eligibility does not read AppearOn; Win with 0 coins is eligible
    // but unaffordable (0 < 10 required).
    SoulAvailability av = evaluate_soul_availability(catalog, win, *ice1, hooks);
    DG_CHECK(av.eligible);
    DG_CHECK(!av.available);
    DG_CHECK(!av.affordable);
    DG_CHECK(!contains_text(av.reasons, "appear_on"));
    DG_CHECK(contains_text(av.reasons, "insufficient_coins"));
    win.coins = 10;
    av = evaluate_soul_availability(catalog, win, *ice1, hooks);
    DG_CHECK(av.eligible);
    DG_CHECK(av.affordable);
    DG_CHECK(av.available);

    SearchState lose = active_state(catalog, true);
    lose.coins = 5;
    av = evaluate_soul_availability(catalog, lose, *ice1, hooks);
    DG_CHECK(av.eligible);
    DG_CHECK(!av.affordable);
    DG_CHECK(!av.available);
    DG_CHECK(contains_text(av.reasons, "insufficient_coins"));
    lose.coins = 10;
    av = evaluate_soul_availability(catalog, lose, *ice1, hooks);
    DG_CHECK(av.available);
    DG_CHECK(av.reasons.empty());

    // Ice02 chains off owned Ice01; the hook can substitute ever-acquired.
    av = evaluate_soul_availability(catalog, lose, *ice2, hooks);
    DG_CHECK(!av.eligible);
    DG_CHECK(contains_text(av.reasons, "required_soul"));
    win.ever_acquired_souls.push_back("SOULS_UNIQUE_ICE01");
    win.coins = 10;
    av = evaluate_soul_availability(catalog, win, *ice2, hooks);
    // RequiredSoulIDs checks acquired count >= 1; an ever-only entry without
    // owned/count does not satisfy it, and eligibility is AppearOn-agnostic.
    DG_CHECK(!av.eligible);
    DG_CHECK(contains_text(av.reasons, "required_soul"));
    lose.ever_acquired_souls.push_back("SOULS_UNIQUE_ICE01");
    av = evaluate_soul_availability(catalog, lose, *ice2, hooks);
    DG_CHECK(!av.eligible);
    bool saw_owned = true;
    bool saw_ever = false;
    hooks.required_soul_satisfied = [&saw_owned, &saw_ever](std::string_view soul_id, bool owned,
                                                            bool ever, bool reference) {
        if (soul_id == "SOULS_UNIQUE_ICE01") {
            saw_owned = owned;
            saw_ever = ever;
        }
        return ever || reference;
    };
    av = evaluate_soul_availability(catalog, lose, *ice2, hooks);
    DG_CHECK(!saw_owned);
    DG_CHECK(saw_ever);
    DG_CHECK(av.eligible);
    DG_CHECK(av.available);
    hooks.required_soul_satisfied = nullptr;

    // Lust05 requires both a required soul and a tip.
    win = active_state(catalog, false);
    win.coins = 100;
    av = evaluate_soul_availability(catalog, win, *lust5, hooks);
    DG_CHECK(!av.eligible);
    DG_CHECK(contains_text(av.reasons, "required_soul"));
    DG_CHECK(contains_text(av.reasons, "required_tip_id"));
    DG_CHECK(!av.available);
    win.owned_souls.push_back("SOULS_UNIQUE_LUST04");
    win.acquired_tips.push_back("LustSoul");
    av = evaluate_soul_availability(catalog, win, *lust5, hooks);
    DG_CHECK(av.eligible);
    DG_CHECK(av.available);
    DG_CHECK(av.reasons.empty());
    win.coins = 49;
    av = evaluate_soul_availability(catalog, win, *lust5, hooks);
    DG_CHECK(!av.available);
    DG_CHECK(!av.affordable);

    // Custom eligibility hooks can grant or deny after the reference checks.
    win.coins = 100;
    win.owned_souls.clear();
    win.acquired_tips.clear();
    bool hook_reference = true;
    hooks.soul_eligible = [&hook_reference](const SoulDef& soul, const SearchState&,
                                            bool reference) {
        if (soul.soul_id == "SOULS_COMMON_LUST05") {
            hook_reference = reference;
            return true;
        }
        return reference;
    };
    av = evaluate_soul_availability(catalog, win, *lust5, hooks);
    DG_CHECK(!hook_reference);
    DG_CHECK(av.eligible);
    DG_CHECK(av.available);
    DG_CHECK(!av.reasons.empty());  // serialized conditions are still reported
    hooks.soul_eligible = [](const SoulDef&, const SearchState&, bool) { return false; };
    av = evaluate_soul_availability(catalog, win, *charity, hooks);
    DG_CHECK(!av.eligible);
    DG_CHECK(!av.available);
    DG_CHECK(contains_text(av.reasons, "custom"));
    hooks.soul_eligible = nullptr;

    // Fixed-spot offers: WallMirror key souls need level win counts and levels.
    win = active_state(catalog, false);
    win.coins = 100;
    win.level_win_count = 3;
    SoulSpotOffers offers = souls_available_at_spot(catalog, win, "WallMirror", hooks);
    DG_CHECK(offers.ok);
    DG_CHECK(contains_text(offers.soul_ids, "SOULS_SPECIAL_SILVER01"));
    DG_CHECK(!contains_text(offers.soul_ids, "SOULS_SPECIAL_GOLD01"));
    DG_CHECK(!offers.soul_ids.empty());
    DG_CHECK(events_have_known_rules(offers.events));
    DG_CHECK(first_event(offers.events, EventType::SoulPoolBuilt) != nullptr);
    win.game_level = 2;
    offers = souls_available_at_spot(catalog, win, "WallMirror", hooks);
    DG_CHECK(contains_text(offers.soul_ids, "SOULS_SPECIAL_GOLD01"));
    DG_CHECK(!contains_text(offers.soul_ids, "SOULS_SPECIAL_SILVER01"));

    // ToiletMirror only offers lose-state Ice souls, gated by coins/ownership.
    lose = active_state(catalog, true);
    lose.coins = 10;
    offers = souls_available_at_spot(catalog, lose, "ToiletMirror", hooks);
    DG_CHECK(offers.ok);
    DG_CHECK_EQ(offers.soul_ids.size(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(offers.soul_ids[0], "SOULS_UNIQUE_ICE01");
    lose.coins = 5;
    offers = souls_available_at_spot(catalog, lose, "ToiletMirror", hooks);
    DG_CHECK(offers.soul_ids.empty());
    lose.coins = 20;
    lose.owned_souls.push_back("SOULS_UNIQUE_ICE01");
    offers = souls_available_at_spot(catalog, lose, "ToiletMirror", hooks);
    // Unique souls may be re-acquired; owning ICE01 also unlocks ICE02's
    // RequiredSoulIDs check, so both fixed-spot souls are offered.
    DG_CHECK_EQ(offers.soul_ids.size(), static_cast<std::size_t>(2));
    DG_CHECK_EQ(offers.soul_ids[0], "SOULS_UNIQUE_ICE01");
    DG_CHECK_EQ(offers.soul_ids[1], "SOULS_UNIQUE_ICE02");

    offers = souls_available_at_spot(catalog, lose, "Nope", hooks);
    DG_CHECK(!offers.ok);
    DG_CHECK_EQ(offers.error, "unknown spot");
    offers = souls_available_at_spot(catalog, lose, "Stool", hooks);
    DG_CHECK(offers.ok);
    DG_CHECK(offers.soul_ids.empty());
}

DG_TEST(soul_draw_pool_and_rng_boundaries) {
    const Catalog& catalog = default_catalog();
    RuleHooks hooks;
    SearchState state = active_state(catalog, false);
    state.coins = 500;

    SoulPoolResult pool = build_soul_draw_pool(catalog, state, hooks);
    // Seven weight>0 souls satisfy their reference conditions in the initial Win state.
    DG_CHECK_EQ(pool.entries.size(), static_cast<std::size_t>(7));
    DG_CHECK(events_have_known_rules(pool.events));
    DG_CHECK(first_event(pool.events, EventType::SoulPoolBuilt) != nullptr);
    for (const auto& entry : pool.entries) {
        const SoulDef* soul = catalog.find_soul(entry.soul_id);
        DG_CHECK(soul != nullptr);
        if (soul != nullptr) {
            DG_CHECK(soul->draw_weight > 0);
            DG_CHECK(entry.weight == static_cast<double>(soul->draw_weight));
            const SoulAvailability av = evaluate_soul_availability(catalog, state, *soul, hooks);
            DG_CHECK(av.available);
            DG_CHECK(!contains_text(soul->fixed_spots, "ToiletMirror"));
        }
    }
    bool has_charity = false;
    for (const auto& entry : pool.entries) {
        if (entry.soul_id == "SOULS_UNIQUE_CHARITY01") has_charity = true;
    }
    DG_CHECK(has_charity);  // 50 coins covered by state.coins

    // Weight hook can rescale one entry and drop another.
    hooks.soul_draw_weight = [](const SoulDef& soul, const SearchState&, double reference) {
        if (soul.soul_id == "SOULS_UNIQUE_CHARITY01") return 1.5;
        if (soul.soul_id == "SOULS_UNIQUE_FAITH01") return 0.0;
        return reference;
    };
    SoulPoolResult adjusted = build_soul_draw_pool(catalog, state, hooks);
    bool saw_charity = false;
    for (const auto& entry : adjusted.entries) {
        DG_CHECK(entry.soul_id != "SOULS_UNIQUE_FAITH01");
        if (entry.soul_id == "SOULS_UNIQUE_CHARITY01") {
            saw_charity = true;
            DG_CHECK_NEAR(entry.weight, 1.5, 1e-9);
        }
    }
    DG_CHECK(saw_charity);
    hooks.soul_draw_weight = nullptr;

    DeterministicRng rng1(2026);
    DeterministicRng rng2(2026);
    SoulDrawResult draw = draw_souls(catalog, state, 3, rng1, hooks);
    SoulDrawResult draw_again = draw_souls(catalog, state, 3, rng2, hooks);
    DG_CHECK_EQ(draw.picked.size(), static_cast<std::size_t>(3));
    DG_CHECK(draw.picked == draw_again.picked);
    DG_CHECK_EQ(count_event(draw.events, EventType::SoulDrawn), 3);
    DG_CHECK(events_have_known_rules(draw.events));
    for (std::size_t i = 0; i < draw.picked.size(); ++i) {
        for (std::size_t j = i + 1; j < draw.picked.size(); ++j) {
            DG_CHECK(draw.picked[i] != draw.picked[j]);
        }
        const SoulDef* soul = catalog.find_soul(draw.picked[i]);
        DG_CHECK(soul != nullptr);
        if (soul != nullptr) {
            DG_CHECK(soul->draw_weight > 0);
        }
    }
    DeterministicRng huge_rng(7);
    SoulDrawResult all = draw_souls(catalog, state, 1000, huge_rng, hooks);
    DG_CHECK_EQ(all.picked.size(), pool.entries.size());

    // Sampling hook replaces the reference draws and controls emitted events.
    int hook_calls = 0;
    int hook_count = 0;
    std::size_t hook_pool_size = 0;
    std::vector<std::string_view> hook_reference;
    hooks.sample_souls = [&](const std::vector<SoulPoolEntry>& hooked_pool, int count,
                             RandomSource&, const std::vector<std::string_view>& reference) {
        ++hook_calls;
        hook_count = count;
        hook_pool_size = hooked_pool.size();
        hook_reference = reference;
        return std::vector<std::string_view>{"SOULS_UNIQUE_FAITH01", "SOULS_UNIQUE_HOPE01"};
    };
    DeterministicRng rng3(99);
    SoulDrawResult custom = draw_souls(catalog, state, 4, rng3, hooks);
    DG_CHECK_EQ(hook_calls, 1);
    DG_CHECK_EQ(hook_count, 4);
    DG_CHECK_EQ(hook_pool_size, pool.entries.size());
    DG_CHECK_EQ(hook_reference.size(), static_cast<std::size_t>(4));
    DG_CHECK_EQ(custom.picked.size(), static_cast<std::size_t>(2));
    DG_CHECK_EQ(custom.picked[0], "SOULS_UNIQUE_FAITH01");
    DG_CHECK_EQ(custom.picked[1], "SOULS_UNIQUE_HOPE01");
    DG_CHECK_EQ(count_event(custom.events, EventType::SoulDrawn), 2);
    DG_CHECK(events_have_known_rules(custom.events));
}

DG_TEST(soul_acquire_grants_effects_and_reject) {
    const Catalog& catalog = default_catalog();
    RuleHooks hooks;
    SearchState state = active_state(catalog, false);
    state.coins = 60;
    state.unlocked_drinks = {10, 20, 50, 60, 70, 80};
    DG_CHECK_EQ(state.count_unlocked_special_drinks(catalog), 4);

    AcquireSoulResult result = acquire_soul(catalog, state, "SOULS_UNIQUE_NOPE", hooks);
    DG_CHECK(!result.ok);
    DG_CHECK(result.error == AcquireError::UnknownSoul);
    DG_CHECK(events_have_known_rules(result.events));
    DG_CHECK(first_event(result.events, EventType::SoulAcquireDenied) != nullptr);

    // Envy01 needs 4 special drinks, costs 50, and unlocks special drink 100.
    result = acquire_soul(catalog, state, "SOULS_UNIQUE_ENVY01", hooks);
    DG_CHECK(result.ok);
    DG_CHECK(result.error == AcquireError::None);
    DG_CHECK_EQ(result.coin_spent, 50);
    DG_CHECK_EQ(state.coins, 10);
    DG_CHECK(state.owns_soul("SOULS_UNIQUE_ENVY01"));
    DG_CHECK(state.ever_had_soul("SOULS_UNIQUE_ENVY01"));
    DG_CHECK(state.owns_drink(100));
    DG_CHECK_EQ(count_event(result.events, EventType::SoulAcquired), 1);
    DG_CHECK_EQ(count_event(result.events, EventType::CoinSpent), 1);
    DG_CHECK_EQ(count_event(result.events, EventType::DrinkUnlocked), 1);
    DG_CHECK(events_have_known_rules(result.events));
    DG_CHECK_EQ(result.acquire_script, "");

    // Unique souls are re-acquirable: count increments and coins are charged.
    state.coins = 50;
    result = acquire_soul(catalog, state, "SOULS_UNIQUE_ENVY01", hooks);
    DG_CHECK(result.ok);
    DG_CHECK_EQ(result.coin_spent, 50);
    DG_CHECK_EQ(state.coins, 0);
    DG_CHECK_EQ(state.acquired_soul_count("SOULS_UNIQUE_ENVY01"), 2);
    DG_CHECK_EQ(count_event(result.events, EventType::SoulAcquired), 1);

    // Non-unique souls reject when already owned (acquired count > 0).
    state.coins = 100;
    result = acquire_soul(catalog, state, "SOULS_COMMON_MISER01", hooks);
    DG_CHECK(result.ok);
    DG_CHECK_EQ(state.coins, 50);
    result = acquire_soul(catalog, state, "SOULS_COMMON_MISER01", hooks);
    DG_CHECK(!result.ok);
    DG_CHECK(result.error == AcquireError::AlreadyOwned);
    DG_CHECK_EQ(count_event(result.events, EventType::SoulAcquireDenied), 1);

    state.coins = 10;
    result = acquire_soul(catalog, state, "SOULS_UNIQUE_CHARITY01", hooks);
    DG_CHECK(!result.ok);
    DG_CHECK(result.error == AcquireError::InsufficientCoins);
    DG_CHECK_EQ(state.coins, 10);
    DG_CHECK(!state.owns_soul("SOULS_UNIQUE_CHARITY01"));

    // Dareka01 raises skills 1,2,3 to rank 1.
    state.coins = 50;
    result = acquire_soul(catalog, state, "SOULS_UNIQUE_DAREKA01", hooks);
    DG_CHECK(result.ok);
    DG_CHECK_EQ(state.skill_rank(1), 1);
    DG_CHECK_EQ(state.skill_rank(2), 1);
    DG_CHECK_EQ(state.skill_rank(3), 1);
    DG_CHECK_EQ(count_event(result.events, EventType::SkillRanked), 3);
    DG_CHECK(events_have_known_rules(result.events));

    // Fixed-spot Silver key soul grants KEY_SILVER and reports the key flow.
    SearchState key_state = active_state(catalog, false);
    key_state.level_win_count = 3;
    key_state.game_level = 1;
    result = collect_soul_at_spot(catalog, key_state, "Stool", "SOULS_SPECIAL_SILVER01", hooks);
    DG_CHECK(!result.ok);
    DG_CHECK(result.error == AcquireError::SpotNotAllowed);
    result = collect_soul_at_spot(catalog, key_state, "WallMirror", "SOULS_SPECIAL_SILVER01", hooks);
    DG_CHECK(result.ok);
    DG_CHECK_EQ(result.coin_spent, 0);
    DG_CHECK(key_state.owns_key_item("KEY_SILVER"));
    DG_CHECK_EQ(result.key_items_granted.size(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(result.key_items_granted[0], "KEY_SILVER");
    DG_CHECK(result.first_key_grant);
    DG_CHECK_EQ(result.acquire_script, "CS_Search_GetKey_Silver");
    DG_CHECK(first_event(result.events, EventType::KeyItemGranted) != nullptr);
    DG_CHECK(events_have_known_rules(result.events));

    // Key grant unlock behavior and first-grant flag.
    SearchState grant_state = active_state(catalog);
    KeyGrantResult grant = grant_key_item(catalog, grant_state, "KEY_GODDESS_FRAGMENT");
    DG_CHECK(grant.granted);
    DG_CHECK(grant.first_grant);
    DG_CHECK_EQ(grant.key_items.size(), static_cast<std::size_t>(1));
    DG_CHECK(grant_state.owns_drink(120));
    DG_CHECK(grant_state.ever_had_key_item("KEY_GODDESS_FRAGMENT"));
    DG_CHECK_EQ(count_event(grant.events, EventType::DrinkUnlocked), 1);
    DG_CHECK(events_have_known_rules(grant.events));
    grant = grant_key_item(catalog, grant_state, "KEY_GODDESS_FRAGMENT");
    DG_CHECK(!grant.granted);
    DG_CHECK(!grant.first_grant);
    DG_CHECK(grant.events.empty());
    grant = grant_key_item(catalog, grant_state, "KEY_NOPE");
    DG_CHECK(!grant.granted);

    // Reject is a pure event projection; state is untouched.
    SearchState reject_state = active_state(catalog);
    reject_state.coins = 40;
    const auto rejected = reject_soul(catalog, reject_state, "SOULS_UNIQUE_FAITH01");
    DG_CHECK_EQ(rejected.size(), static_cast<std::size_t>(1));
    DG_CHECK(rejected[0].type == EventType::SoulRejected);
    DG_CHECK(events_have_known_rules(rejected));
    DG_CHECK_EQ(reject_state.coins, 40);
    DG_CHECK(reject_state.owned_souls.empty());

    // Passive totals: Ice01 + Ice02 + Ice03 = +25 alcohol max, +3 free changes.
    SearchState totals = make_initial_state(catalog);
    totals.owned_souls = {"SOULS_UNIQUE_ICE01", "SOULS_UNIQUE_ICE02", "SOULS_UNIQUE_ICE03",
                          "SOULS_SPECIAL_SILVER01"};
    PassiveTotals passive = sum_passive_bonuses(catalog, totals);
    DG_CHECK_EQ(passive.alcohol_max_bonus, 5 + 8 + 12);
    DG_CHECK_EQ(passive.free_change_count_bonus, 3);
    DG_CHECK_EQ(passive.hand_limit_bonus, 1);

    // Next-round totals: Miser01 doubles coins; Blessed01 offsets alcohol and draws 1 item.
    totals.owned_souls.push_back("SOULS_COMMON_MISER01");
    totals.owned_souls.push_back("SOULS_COMMON_BLESSED01");
    NextRoundTotals next = sum_next_round_effects(catalog, totals);
    DG_CHECK_NEAR(next.coin_gained_multiplier, 2.0, 1e-9);
    DG_CHECK_EQ(next.required_alcohol_offset, -3);
    DG_CHECK_EQ(next.draw_skill_item_count, 1);
    DG_CHECK_EQ(next.draw_skill_item_candidates.size(), static_cast<std::size_t>(3));
    DG_CHECK_EQ(next.draw_skill_item_candidates[0].skill_id, 1);
}

DG_TEST(key_acquire_flow_variants) {
    const Catalog& catalog = default_catalog();
    SearchState state = make_initial_state(catalog);
    KeyAcquireFlowResult flow = key_acquire_flow(catalog, state, "SOULS_UNIQUE_NOPE");
    DG_CHECK(!flow.valid);
    DG_CHECK(!flow.error.empty());
    flow = key_acquire_flow(catalog, state, "SOULS_UNIQUE_CHARITY01");
    DG_CHECK(!flow.valid);
    DG_CHECK_EQ(flow.error, "soul has no key acquisition script");

    flow = key_acquire_flow(catalog, state, "SOULS_SPECIAL_SILVER01");
    DG_CHECK(flow.valid);
    DG_CHECK(flow.script == ScriptRef::CS_Search_GetKey_Silver);
    DG_CHECK(!flow.demo_branch);
    DG_CHECK(!flow.used_demo_branch);
    DG_CHECK_EQ(flow.prerender, "T_PRERENDER_CRIME");
    DG_CHECK_EQ(flow.prerender_se, "CRIME");
    DG_CHECK_EQ(flow.key_texture, "T_KEY_I_00_SilverKey");
    DG_CHECK(flow.follow_event_script == ScriptRef::CS_EVENT_030_00);
    DG_CHECK_EQ(flow.key_item_id, "KEY_SILVER");
    DG_CHECK_NEAR(flow.image_x, 57.8, 1e-9);
    DG_CHECK_NEAR(flow.image_y, 44.4, 1e-9);
    DG_CHECK_NEAR(flow.image_height, 93.4, 1e-9);
    DG_CHECK_NEAR(flow.image_angle, 45.0, 1e-9);
    DG_CHECK_EQ(count_event(flow.events, EventType::KeyAcquireFlowSelected), 1);
    DG_CHECK(events_have_known_rules(flow.events));

    flow = key_acquire_flow(catalog, state, "SOULS_SPECIAL_GOLD01");
    DG_CHECK(flow.valid);
    DG_CHECK(flow.script == ScriptRef::CS_Search_GetKey_Gold);
    DG_CHECK(flow.demo_branch);
    DG_CHECK(!flow.used_demo_branch);
    DG_CHECK_EQ(flow.prerender, "T_PRERENDER_PUNISHMENT");
    DG_CHECK_EQ(flow.prerender_se, "T_PRERENDER_PUNISHMENT");
    DG_CHECK_EQ(flow.key_texture, "T_KEY_I_01_GoldKey");
    DG_CHECK(flow.follow_event_script == ScriptRef::CS_EVENT_050_00);
    DG_CHECK_EQ(flow.key_item_id, "KEY_GOLD");

    state.demo_build = true;
    flow = key_acquire_flow(catalog, state, "SOULS_SPECIAL_GOLD01");
    DG_CHECK(flow.valid);
    DG_CHECK(flow.demo_branch);
    // DemoBuild is constant false in the shipped exe; the live gold-key flow
    // always uses the punishment prerender.
    DG_CHECK(!flow.used_demo_branch);
    DG_CHECK_EQ(flow.prerender, "T_PRERENDER_PUNISHMENT");
    DG_CHECK_EQ(flow.prerender_se, "T_PRERENDER_PUNISHMENT");
    DG_CHECK_EQ(flow.key_item_id, "KEY_GOLD");
    DG_CHECK_EQ(count_event(flow.events, EventType::KeyAcquireFlowSelected), 1);
}

DG_TEST(level_progression_and_completion) {
    const Catalog& catalog = default_catalog();
    RuleHooks hooks;
    SearchState state = make_initial_state(catalog);

    // Round sync.
    const GameLevelDef* level1 = catalog.find_level(1);
    DG_CHECK(level1 != nullptr);
    if (level1 != nullptr && level1->rounds.size() > 1) {
        DG_CHECK(sync_round_from_level(catalog, state, 1));
        DG_CHECK_EQ(state.current_round_index, 1);
        DG_CHECK_EQ(state.fam_table_level, level1->rounds[1].fam_table_level);
        DG_CHECK(!sync_round_from_level(catalog, state, -1));
        DG_CHECK(!sync_round_from_level(catalog, state, 99999));
        DG_CHECK_EQ(state.current_round_index, 1);
    }

    // Unknown level and level 1 missing silver.
    state.game_level = 99;
    LevelAdvanceCheck check = check_level_advance(catalog, state, hooks);
    DG_CHECK(!check.can_advance);
    DG_CHECK(check.reason == LevelAdvanceDeny::UnknownLevel);
    LevelAdvanceResult adv = advance_level(catalog, state, hooks);
    DG_CHECK(!adv.ok);
    DG_CHECK(adv.deny == LevelAdvanceDeny::UnknownLevel);
    DG_CHECK_EQ(count_event(adv.events, EventType::LevelAdvanceBlocked), 1);
    DG_CHECK(events_have_known_rules(adv.events));

    state = make_initial_state(catalog);
    check = check_level_advance(catalog, state, hooks);
    DG_CHECK(!check.can_advance);
    DG_CHECK(check.reason == LevelAdvanceDeny::MissingKeyItem);
    DG_CHECK_EQ(check.missing_key_items.size(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(check.missing_key_items[0], "KEY_SILVER");
    adv = advance_level(catalog, state, hooks);
    DG_CHECK(!adv.ok);
    DG_CHECK_EQ(adv.from_level, 1);
    DG_CHECK_EQ(adv.to_level, 0);
    DG_CHECK_EQ(state.game_level, 1);
    const SearchEvent* blocked = first_event(adv.events, EventType::LevelAdvanceBlocked);
    DG_CHECK(blocked != nullptr);
    if (blocked != nullptr) {
        DG_CHECK_EQ(blocked->a, static_cast<int>(LevelAdvanceDeny::MissingKeyItem));
        DG_CHECK_EQ(blocked->b, 1);
        DG_CHECK_EQ(blocked->c, 1);
    }

    state.coins = 0;
    KeyGrantResult grant = grant_key_item(catalog, state, "KEY_SILVER");
    DG_CHECK(grant.granted);
    check = check_level_advance(catalog, state, hooks);
    DG_CHECK(check.can_advance);
    DG_CHECK(check.reason == LevelAdvanceDeny::None);
    DG_CHECK_EQ(check.next_level, 2);
    state.level_win_count = 7;
    adv = advance_level(catalog, state, hooks);
    DG_CHECK(adv.ok);
    DG_CHECK_EQ(adv.from_level, 1);
    DG_CHECK_EQ(adv.to_level, 2);
    DG_CHECK_EQ(state.game_level, 2);
    DG_CHECK_EQ(state.level_win_count, 0);
    DG_CHECK_EQ(state.current_round_index, 0);
    DG_CHECK_EQ(state.fam_table_level, catalog.find_level(2)->rounds[0].fam_table_level);
    DG_CHECK(state.owns_key_item("KEY_SILVER"));
    DG_CHECK_EQ(count_event(adv.events, EventType::LevelAdvanced), 1);
    DG_CHECK(events_have_known_rules(adv.events));

    // Level 2 requires gold; advancing to level 3 loses silver and gold on start.
    check = check_level_advance(catalog, state, hooks);
    DG_CHECK(check.reason == LevelAdvanceDeny::MissingKeyItem);
    grant = grant_key_item(catalog, state, "KEY_GOLD");
    DG_CHECK(grant.granted);
    adv = advance_level(catalog, state, hooks);
    DG_CHECK(adv.ok);
    DG_CHECK_EQ(adv.to_level, 3);
    DG_CHECK_EQ(state.game_level, 3);
    DG_CHECK_EQ(adv.lost_key_items.size(), static_cast<std::size_t>(2));
    DG_CHECK(contains_text(adv.lost_key_items, "KEY_SILVER"));
    DG_CHECK(contains_text(adv.lost_key_items, "KEY_GOLD"));
    DG_CHECK(!state.owns_key_item("KEY_SILVER"));
    DG_CHECK(!state.owns_key_item("KEY_GOLD"));
    DG_CHECK(state.ever_had_key_item("KEY_SILVER"));
    DG_CHECK(state.ever_had_key_item("KEY_GOLD"));
    DG_CHECK_EQ(count_event(adv.events, EventType::KeyItemLost), 2);
    DG_CHECK(events_have_known_rules(adv.events));

    // Level 3: fragment + 3 wins + script approval.
    check = check_level_advance(catalog, state, hooks);
    DG_CHECK(check.reason == LevelAdvanceDeny::MissingKeyItem);
    DG_CHECK_EQ(check.missing_key_items[0], "KEY_GODDESS_FRAGMENT");
    grant = grant_key_item(catalog, state, "KEY_GODDESS_FRAGMENT");
    DG_CHECK(grant.granted);
    DG_CHECK(state.owns_drink(120));
    // Level 3 has bRequireScriptApproval: the gate is checked before the win
    // threshold and approval skips that threshold entirely (even at 0 wins).
    check = check_level_advance(catalog, state, hooks);
    DG_CHECK(check.reason == LevelAdvanceDeny::ScriptApprovalRequired);
    state.script_approved_levels.push_back(3);
    check = check_level_advance(catalog, state, hooks);
    DG_CHECK(check.can_advance);
    DG_CHECK_EQ(check.next_level, 4);
    // Attempting advance while unapproved reports ScriptApprovalRequired and
    // clears any stale approval for the attempted level.
    state.script_approved_levels.clear();
    state.level_win_count = 3;
    check = check_level_advance(catalog, state, hooks);
    DG_CHECK(check.reason == LevelAdvanceDeny::ScriptApprovalRequired);
    adv = advance_level(catalog, state, hooks);
    DG_CHECK(!adv.ok);
    DG_CHECK(adv.deny == LevelAdvanceDeny::ScriptApprovalRequired);
    approve_level_advance(state, 3);
    DG_CHECK(state.script_approved_levels == std::vector<int>({3}));
    check = check_level_advance(catalog, state, hooks);
    DG_CHECK(check.can_advance);
    DG_CHECK_EQ(check.next_level, 4);

    // Hook can override the L3 approval gate.
    state.script_approved_levels.clear();
    bool approval_hook_called = false;
    int approval_level = 0;
    hooks.level_script_approved = [&approval_hook_called, &approval_level](
                                       const SearchState&, int level, bool reference) {
        approval_hook_called = true;
        approval_level = level;
        DG_CHECK(!reference);
        return true;
    };
    check = check_level_advance(catalog, state, hooks);
    DG_CHECK(approval_hook_called);
    DG_CHECK_EQ(approval_level, 3);
    DG_CHECK(check.can_advance);

    // The same hook also satisfies advance_level without a recorded script approval.
    adv = advance_level(catalog, state, hooks);
    hooks.level_script_approved = nullptr;
    DG_CHECK(adv.ok);
    DG_CHECK_EQ(state.game_level, 4);
    DG_CHECK(adv.lost_key_items.empty());
    DG_CHECK(state.owns_key_item("KEY_GODDESS_FRAGMENT"));

    // Level 4 requires 3 wins; level 5 is the data-defined 99-win cap.
    check = check_level_advance(catalog, state, hooks);
    DG_CHECK(check.reason == LevelAdvanceDeny::InsufficientLevelWins);
    state.level_win_count = 3;
    adv = advance_level(catalog, state, hooks);
    DG_CHECK(adv.ok);
    DG_CHECK_EQ(state.game_level, 5);
    check = check_level_advance(catalog, state, hooks);
    DG_CHECK(check.reason == LevelAdvanceDeny::InsufficientLevelWins);
    state.level_win_count = 99;
    check = check_level_advance(catalog, state, hooks);
    DG_CHECK(!check.can_advance);
    DG_CHECK(check.reason == LevelAdvanceDeny::MaxLevel);
    DG_CHECK_EQ(std::string_view(level_advance_deny_name(LevelAdvanceDeny::MaxLevel)), "MaxLevel");
    DG_CHECK_EQ(
        std::string_view(level_advance_deny_name(LevelAdvanceDeny::ScriptApprovalRequired)),
        "ScriptApprovalRequired");

    DG_CHECK(catalog.find_level(5) != nullptr);
    if (catalog.find_level(5) != nullptr) {
        DG_CHECK(catalog.find_level(5)->advance.enabled);
        DG_CHECK_EQ(catalog.find_level(5)->advance.required_level_win_count, 99);
    }

    // Level 3 win count 3 returns both keys; later wins do not duplicate them.
    SearchState win_state = make_initial_state(catalog);
    win_state.game_level = 3;
    LevelWinResult win = record_level_win(catalog, win_state);
    DG_CHECK_EQ(win.level, 3);
    DG_CHECK_EQ(win.level_win_count, 1);
    DG_CHECK(win.returned_key_items.empty());
    win = record_level_win(catalog, win_state);
    DG_CHECK_EQ(win.level_win_count, 2);
    DG_CHECK(win.returned_key_items.empty());
    win = record_level_win(catalog, win_state);
    DG_CHECK_EQ(win.level_win_count, 3);
    DG_CHECK_EQ(win.returned_key_items.size(), static_cast<std::size_t>(2));
    DG_CHECK(contains_text(win.returned_key_items, "KEY_SILVER"));
    DG_CHECK(contains_text(win.returned_key_items, "KEY_GOLD"));
    DG_CHECK(win_state.owns_key_item("KEY_SILVER"));
    DG_CHECK(win_state.owns_key_item("KEY_GOLD"));
    DG_CHECK_EQ(count_event(win.events, EventType::LevelWinRecorded), 1);
    DG_CHECK_EQ(count_event(win.events, EventType::KeyItemReturned), 2);
    DG_CHECK(events_have_known_rules(win.events));
    win = record_level_win(catalog, win_state);
    DG_CHECK_EQ(win.level_win_count, 4);
    DG_CHECK(win.returned_key_items.empty());
    DG_CHECK_EQ(count_event(win.events, EventType::KeyItemReturned), 0);

    // Completion counters.
    SearchState completion_state = make_initial_state(catalog);
    CompletionStatus status = compute_completion(catalog, completion_state);
    DG_CHECK_EQ(status.tips_total, 17);
    DG_CHECK_EQ(status.tips_acquired, 0);
    DG_CHECK_EQ(status.paintings_total, 3);
    DG_CHECK_EQ(status.paintings_seen, 0);
    DG_CHECK_EQ(status.souls_total, 54);
    DG_CHECK_EQ(status.souls_owned, 0);
    DG_CHECK_EQ(status.key_items_total, 3);
    DG_CHECK_EQ(status.key_items_owned, 0);
    DG_CHECK_EQ(status.key_items_ever, 0);
    DG_CHECK_EQ(status.drinks_unlocked, 2);
    DG_CHECK_EQ(status.special_drinks_unlocked, 0);
    DG_CHECK_EQ(status.rabbits_total, 8);
    DG_CHECK_EQ(status.rabbits_visited, 0);

    completion_state.acquired_tips = {"PaintingMemo01", "Memo000", "NotATip"};
    completion_state.seen_paintings = {"FamRoomPainting", "ToiletPainting", "BarPainting",
                                       "FamRoomPainting"};
    completion_state.owned_souls = {"SOULS_UNIQUE_ICE01", "SOULS_UNIQUE_ENVY01",
                                    "SOULS_COMMON_MISER01", "SOULS_SPECIAL_SILVER01"};
    completion_state.owned_key_items = {"KEY_SILVER"};
    completion_state.ever_acquired_key_items = {"KEY_SILVER", "KEY_GOLD"};
    completion_state.unlocked_drinks = {10, 20, 50, 60, 100};
    completion_state.visited_rabbits = {"RabbitBox", "RabbitToilet", "NotARabbit"};
    status = compute_completion(catalog, completion_state);
    DG_CHECK_EQ(status.tips_acquired, 2);
    DG_CHECK_EQ(status.paintings_seen, 3);
    DG_CHECK_EQ(status.souls_owned, 4);
    DG_CHECK_EQ(status.souls_total, 54);
    DG_CHECK_EQ(status.common_owned, 1);
    DG_CHECK_EQ(status.special_owned, 1);
    DG_CHECK_EQ(status.unique_owned, 2);
    DG_CHECK_EQ(status.key_items_owned, 1);
    DG_CHECK_EQ(status.key_items_ever, 2);
    DG_CHECK_EQ(status.drinks_unlocked, 5);
    DG_CHECK_EQ(status.special_drinks_unlocked, 3);
    DG_CHECK_EQ(status.rabbits_visited, 2);
    DG_CHECK_EQ(status.rabbits_total, 8);
}

DG_TEST(recovered_p08_native_counter_rules) {
    // OnUpdateAlcohol 0x144e20da0: value = clamp(trunc(alcohol/denom)+1, 1, rule.max)
    // written to both max (sm+0x74) and current (sm+0x78).
    NativeAlcoholRule rule;
    rule.alcohol_current = 12;
    rule.denominator = 5;
    rule.max_search_count = 4;
    int max_count = 4;
    int current_count = 4;
    NativeCounterOutcome out =
        native_on_update_alcohol(rule, max_count, current_count);
    DG_CHECK(!out.skipped);
    DG_CHECK(out.changed);
    DG_CHECK(out.max_changed);
    DG_CHECK(out.current_changed);
    DG_CHECK_EQ(out.old_max, 4);
    DG_CHECK_EQ(out.new_max, 3);
    DG_CHECK_EQ(out.old_current, 4);
    DG_CHECK_EQ(out.new_current, 3);
    DG_CHECK_EQ(max_count, 3);
    DG_CHECK_EQ(current_count, 3);

    // Negative dividend uses signed idiv truncation toward zero (-7/5 = -1 -> 0
    // -> clamped low to 1).
    rule.alcohol_current = -7;
    out = native_on_update_alcohol(rule, max_count, current_count);
    DG_CHECK_EQ(out.new_max, 1);
    DG_CHECK_EQ(out.new_current, 1);
    // High clamp against rule.max_search_count, not the previous max slot.
    rule.alcohol_current = 100;
    rule.max_search_count = 4;
    max_count = 2;
    current_count = 5;
    out = native_on_update_alcohol(rule, max_count, current_count);
    DG_CHECK_EQ(out.new_max, 4);
    DG_CHECK_EQ(out.new_current, 4);
    DG_CHECK_EQ(max_count, 4);
    DG_CHECK_EQ(current_count, 4);

    // Denominator 0, flag_1f2, flag_213 and !drinker_ready all skip untouched.
    rule.alcohol_current = 12;
    max_count = 2;
    current_count = 3;
    rule.denominator = 0;
    out = native_on_update_alcohol(rule, max_count, current_count);
    DG_CHECK(out.skipped);
    DG_CHECK(!out.changed);
    DG_CHECK_EQ(max_count, 2);
    DG_CHECK_EQ(current_count, 3);
    rule.denominator = 5;
    out = native_on_update_alcohol(rule, max_count, current_count, true, false, true);
    DG_CHECK(out.skipped);
    out = native_on_update_alcohol(rule, max_count, current_count, false, true, true);
    DG_CHECK(out.skipped);
    out = native_on_update_alcohol(rule, max_count, current_count, false, false, false);
    DG_CHECK(out.skipped);
    DG_CHECK_EQ(max_count, 2);
    DG_CHECK_EQ(current_count, 3);

    // ReduceSearchCount 0x144e1b8d0: skip flag consumed once; otherwise
    // decrements with no lower clamp.
    int reduce_count = 1;
    bool skip_next = false;
    out = native_reduce_search_count(reduce_count, skip_next);
    DG_CHECK(!out.skipped);
    DG_CHECK_EQ(reduce_count, 0);
    out = native_reduce_search_count(reduce_count, skip_next);
    DG_CHECK_EQ(reduce_count, -1);
    DG_CHECK(out.changed);
    skip_next = true;
    out = native_reduce_search_count(reduce_count, skip_next);
    DG_CHECK(out.skipped);
    DG_CHECK_EQ(reduce_count, -1);
    DG_CHECK(!skip_next);
    out = native_reduce_search_count(reduce_count, skip_next);
    DG_CHECK_EQ(reduce_count, -2);

    // ClearSearchCount 0x144e1a020: no-op when <= 0, else 0 + exhausted event.
    int clear_count = 0;
    out = native_clear_search_count(clear_count);
    DG_CHECK(out.skipped);
    clear_count = -2;
    out = native_clear_search_count(clear_count);
    DG_CHECK(out.skipped);
    DG_CHECK_EQ(clear_count, -2);
    clear_count = 3;
    out = native_clear_search_count(clear_count);
    DG_CHECK(!out.skipped);
    DG_CHECK(out.changed);
    DG_CHECK(out.current_changed);
    DG_CHECK(out.exhausted_changed);
    DG_CHECK_EQ(clear_count, 0);

    // CanResumeFromSave 0x144e181a0.
    DG_CHECK(native_can_resume_from_save(true, 7, true));
    DG_CHECK(native_can_resume_from_save(true, 8, true));
    DG_CHECK(!native_can_resume_from_save(false, 7, true));
    DG_CHECK(!native_can_resume_from_save(true, 6, true));
    DG_CHECK(!native_can_resume_from_save(true, 7, false));

    // ApproveLevelAdvance 0x144e29b80 sets the approval flag once.
    Catalog catalog = default_catalog();
    SearchState state = make_initial_state(catalog);
    approve_level_advance(state, 3);
    approve_level_advance(state, 3);
    DG_CHECK_EQ(state.script_approved_levels.size(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(state.script_approved_levels[0], 3);
}
