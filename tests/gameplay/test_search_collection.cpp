// Host unit tests for the clean-room search-mode and collection module (g03).
//
// Expectations are grounded in docs/gameplay/search_mode.md (b10),
// analysis/gameplay/extracted/data/*.json (b02/e08) and the generated default
// catalog. Synthetic states exercise the RuleHooks boundaries for mechanics
// that remain unresolved (U01-U21).
#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "gameplay/search_collection.h"
#include "gameplay_test_runner.h"
#include "search_collection_test_helpers.h"
#include "test_harness.h"

using namespace dg::gameplay::search;
using namespace dg::test::search_helpers;

DG_TEST(catalog_defaults_and_lookups) {
    const Catalog& catalog = default_catalog();
    DG_CHECK_EQ(catalog.drinks.size(), static_cast<std::size_t>(12));
    DG_CHECK_EQ(catalog.levels.size(), static_cast<std::size_t>(5));
    DG_CHECK_EQ(catalog.interact_points.size(), static_cast<std::size_t>(14));
    DG_CHECK_EQ(catalog.spots.size(), static_cast<std::size_t>(29));
    DG_CHECK_EQ(catalog.key_items.size(), static_cast<std::size_t>(3));
    DG_CHECK_EQ(catalog.tips.size(), static_cast<std::size_t>(17));
    DG_CHECK_EQ(catalog.souls.size(), static_cast<std::size_t>(54));
    DG_CHECK_EQ(catalog.input_mappings.size(), static_cast<std::size_t>(15));
    DG_CHECK_EQ(catalog.search_event_scripts.size(), static_cast<std::size_t>(27));
    DG_CHECK_EQ(catalog.limitations.size(), static_cast<std::size_t>(8));
    DG_CHECK_EQ(catalog.approach_messages.size(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(catalog.approach_messages[0],
                "@text:DA_LocalizeTextData_UI:SYS_BAR_TOILET_DOOR");

    int common = 0;
    int special = 0;
    int unique = 0;
    int rabbits = 0;
    for (const auto& soul : catalog.souls) {
        if (soul.category == SoulCategory::Common) ++common;
        if (soul.category == SoulCategory::Special) ++special;
        if (soul.category == SoulCategory::Unique) ++unique;
    }
    for (const auto& spot : catalog.spots) {
        if (spot.is_rabbit) ++rabbits;
    }
    DG_CHECK_EQ(common, 11);
    DG_CHECK_EQ(special, 2);
    DG_CHECK_EQ(unique, 41);
    DG_CHECK_EQ(rabbits, 8);

    DG_CHECK_EQ(catalog.main.initial_alcohol_max, 14);
    DG_CHECK_EQ(catalog.main.initial_unlocked_drinks.size(), static_cast<std::size_t>(2));
    DG_CHECK_EQ(catalog.main.initial_unlocked_drinks[0], 10);
    DG_CHECK_EQ(catalog.main.initial_unlocked_drinks[1], 20);
    DG_CHECK_EQ(catalog.main.max_search_available_count, 4);
    DG_CHECK_EQ(catalog.main.search_available_count_denominator, 5);
    DG_CHECK_EQ(catalog.main.self_destruct_trick, 3);
    DG_CHECK_EQ(catalog.main.self_destruct_use_count, 3);
    DG_CHECK_EQ(catalog.main.check_skill_item, 1);

    DG_CHECK_NEAR(catalog.targeting.trace_radius, 5.0, 1e-9);
    DG_CHECK_NEAR(catalog.targeting.trace_length, 100.0, 1e-9);
    DG_CHECK_EQ(catalog.targeting.actor_class_filters.size(), static_cast<std::size_t>(2));
    DG_CHECK_EQ(catalog.targeting.task_order.size(), static_cast<std::size_t>(5));
    DG_CHECK_EQ(catalog.targeting.task_order[0], "TargetingSelectionTask_Trace");
    DG_CHECK_EQ(catalog.targeting.task_order[4], "TargetingFilterTask_SortByDistance");
    DG_CHECK_NEAR(catalog.player.max_walk_speed, 105.0, 1e-9);
    DG_CHECK_NEAR(catalog.player.camera_relative_z, 65.0, 1e-9);
    DG_CHECK(catalog.player.is_won_cdo);
    // U13 recovered Data_PlayerSearch floats.
    DG_CHECK(catalog.player.data_move_speed_known);
    DG_CHECK(catalog.player.data_camera_rotation_speed_rate_known);
    DG_CHECK_NEAR(catalog.player.move_speed, 280.0, 1e-9);
    DG_CHECK_NEAR(catalog.player.camera_rotation_speed_rate, 1.5, 1e-9);
    DG_CHECK_EQ(catalog.player.ui_class, "WB_SearchMode");
    DG_CHECK_EQ(catalog.player.data_asset, "Data_PlayerSearch");

    const GameLevelDef* level1 = catalog.find_level(1);
    DG_CHECK(level1 != nullptr);
    if (level1 != nullptr) {
        DG_CHECK_EQ(level1->asset_name, "DA_GameLevel_01");
        DG_CHECK_EQ(level1->search_bgm, "bgm070");
        DG_CHECK_EQ(level1->advance.required_key_items.size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(level1->advance.required_key_items[0], "KEY_SILVER");
    }
    DG_CHECK(catalog.find_level(5) != nullptr);
    DG_CHECK(catalog.find_level(6) == nullptr);
    DG_CHECK(catalog.find_level(5)->search_bgm == "bgm140");

    const DrinkDef* drink10 = catalog.find_drink(10);
    DG_CHECK(drink10 != nullptr);
    if (drink10 != nullptr) {
        DG_CHECK_EQ(drink10->alcohol, 1);
        DG_CHECK(!drink10->is_special);
    }
    const DrinkDef* drink120 = catalog.find_drink(120);
    DG_CHECK(drink120 != nullptr);
    if (drink120 != nullptr) {
        DG_CHECK_EQ(drink120->alcohol, 1);
        DG_CHECK(drink120->is_special);
    }
    DG_CHECK(catalog.find_drink(999) == nullptr);

    const InteractSpotDef* stool = catalog.find_spot("Stool");
    DG_CHECK(stool != nullptr);
    if (stool != nullptr) {
        DG_CHECK_EQ(stool->script, "CS_Serach_ConfirmFinishSearch");
        DG_CHECK_EQ(stool->action_text, "@text:DA_LocalizeTextData_UI:SYS_BAR_FEMME");
        DG_CHECK_EQ(stool->action_text_while_fam_in_room,
                   "@text:DA_LocalizeTextData_UI:SYS_BAR_NOFEMME");
    }
    DG_CHECK(catalog.find_spot("FamRoomMemo") == nullptr);
    const InteractPointDef* memo_point = catalog.find_interact_point("FamRoomMemo");
    DG_CHECK(memo_point != nullptr);
    if (memo_point != nullptr) {
        DG_CHECK(!memo_point->enabled);
        DG_CHECK_EQ(memo_point->script, "CS_Search_FamRoomMemo");
    }
    DG_CHECK(catalog.find_interact_point("EBCS_SearchModeInteractPointID::FamRoomMemo") ==
             memo_point);
    DG_CHECK(catalog.find_interact_point("NoSuchPoint") == nullptr);

    const KeyItemDef* silver = catalog.find_key_item("KEY_SILVER");
    DG_CHECK(silver != nullptr);
    if (silver != nullptr) {
        DG_CHECK_EQ(silver->display_spot, "KeyItemSpot00");
        DG_CHECK_EQ(silver->name_key, "SYS_00KEY_01_00");
        DG_CHECK(silver->has_icon);
        DG_CHECK_EQ(catalog.find_key_item_by_asset(silver->asset_name), silver);
    }
    const KeyItemDef* goddess = catalog.find_key_item("KEY_GODDESS_FRAGMENT");
    DG_CHECK(goddess != nullptr);
    if (goddess != nullptr) {
        DG_CHECK_EQ(goddess->display_spot, "SpecialPoint00");
        DG_CHECK_EQ(goddess->unlock_drinks_on_first_grant.size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(goddess->unlock_drinks_on_first_grant[0], 120);
        DG_CHECK_EQ(goddess->grant_on_fam_defeated_by_skill, 9);
        DG_CHECK(!goddess->has_icon);
    }
    DG_CHECK(catalog.find_key_item("KEY_UNKNOWN") == nullptr);
    DG_CHECK(catalog.find_key_item_by_asset("DA_KeyItem_Nope") == nullptr);

    const SoulDef* soul = catalog.find_soul("SOULS_UNIQUE_ICE01");
    DG_CHECK(soul != nullptr);
    if (soul != nullptr) {
        DG_CHECK_EQ(soul->appear_on, "Lose");
        DG_CHECK_EQ(soul->required_coin, 10);
        DG_CHECK(soul->guaranteed);
        DG_CHECK_EQ(soul->fixed_spots.size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(soul->fixed_spots[0], "ToiletMirror");
        DG_CHECK_EQ(catalog.find_soul_by_asset("DA_Soul_Unique_Ice01"), soul);
    }
    DG_CHECK(catalog.find_soul("SOULS_UNIQUE_NOPE") == nullptr);
    DG_CHECK(catalog.find_tip("PaintingMemo01") != nullptr);
    DG_CHECK(catalog.find_tip("PaintingMemo01")->text_key == "SYS_DIALOGUE_FEMMEART_01");
    DG_CHECK(catalog.find_tip("Nope") == nullptr);

    DG_CHECK_EQ(evidence_table().size(), static_cast<std::size_t>(33));
    for (std::size_t i = 0; i < evidence_table().size(); ++i) {
        const auto& evidence = evidence_table()[i];
        DG_CHECK(!evidence.rule_id.empty());
        DG_CHECK(!evidence.source.empty());
        DG_CHECK(!evidence.locator.empty());
        DG_CHECK(find_evidence(evidence.rule_id) != nullptr);
        for (std::size_t j = i + 1; j < evidence_table().size(); ++j) {
            DG_CHECK(evidence.rule_id != evidence_table()[j].rule_id);
        }
    }
    DG_CHECK(find_evidence("g03.missing") == nullptr);
}

DG_TEST(unresolved_mechanics_table) {
    // Reclassified: unresolved_mechanics() keeps only the 10 slots that still
    // carry an open residual blocker. The full 21-slot U01-U21 ledger lives in
    // resolved_mechanics(); "resolved" slots are absent from unresolved, while
    // "resolved_with_residual" slots remain in both (with the exact residual).
    const std::vector<std::string_view> expected_residual = {
        "U01", "U02", "U05", "U07", "U08", "U11", "U12", "U18", "U19", "U21"};
    const auto& unresolved = unresolved_mechanics();
    DG_CHECK_EQ(unresolved.size(), expected_residual.size());
    for (std::size_t i = 0; i < unresolved.size(); ++i) {
        const auto& item = unresolved[i];
        if (i < expected_residual.size()) DG_CHECK_EQ(item.id, expected_residual[i]);
        DG_CHECK(!item.title.empty());
        DG_CHECK(!item.unknown.empty());
        DG_CHECK(!item.handling.empty());
        DG_CHECK(!item.follow_up.empty());
        DG_CHECK(!item.rule_ids.empty());
        DG_CHECK(find_unresolved(item.id) == &item);
        for (const auto rule : item.rule_ids) {
            DG_CHECK(find_evidence(rule) != nullptr);
        }
        const ResolvedMechanic* resolved = find_resolved(item.id);
        DG_CHECK(resolved != nullptr);
        if (resolved != nullptr) {
            DG_CHECK_EQ(resolved->status, "resolved_with_residual");
            DG_CHECK_EQ(resolved->title, item.title);
            DG_CHECK(!resolved->evidence.empty());
            DG_CHECK(!resolved->residual.empty());
        }
    }
    DG_CHECK(find_unresolved("U00") == nullptr);
    DG_CHECK(find_unresolved("U22") == nullptr);
    DG_CHECK(find_unresolved("U10") == nullptr);  // resolved -> ledger only
    DG_CHECK(find_unresolved("U03") == nullptr);
    DG_CHECK(find_unresolved("U04") == nullptr);
    DG_CHECK(find_unresolved("U17") == nullptr);

    const auto& resolved = resolved_mechanics();
    DG_CHECK_EQ(resolved.size(), static_cast<std::size_t>(21));
    std::size_t fully_resolved = 0;
    std::size_t with_residual = 0;
    for (std::size_t i = 0; i < resolved.size(); ++i) {
        const auto& item = resolved[i];
        DG_CHECK_EQ(item.id, "U" + std::string(i + 1 < 10 ? "0" : "") + std::to_string(i + 1));
        DG_CHECK(!item.title.empty());
        DG_CHECK(!item.evidence.empty());
        DG_CHECK(!item.residual.empty());
        DG_CHECK(!item.rule_ids.empty());
        DG_CHECK(find_resolved(item.id) == &item);
        for (const auto rule : item.rule_ids) {
            DG_CHECK(find_evidence(rule) != nullptr);
        }
        if (item.status == "resolved") {
            ++fully_resolved;
            DG_CHECK(find_unresolved(item.id) == nullptr);
        } else {
            DG_CHECK_EQ(item.status, "resolved_with_residual");
            ++with_residual;
            DG_CHECK(find_unresolved(item.id) != nullptr);
        }
    }
    DG_CHECK_EQ(fully_resolved, static_cast<std::size_t>(11));
    DG_CHECK_EQ(with_residual, static_cast<std::size_t>(10));
    DG_CHECK(find_resolved("U00") == nullptr);
    DG_CHECK(find_resolved("U22") == nullptr);
    DG_CHECK(find_resolved("U10") != nullptr);
    DG_CHECK_EQ(find_resolved("U10")->title,
                "Challenge skip/advance rounds, coin costs, and gates");
    DG_CHECK_EQ(find_resolved("U10")->status, "resolved");
    DG_CHECK(find_resolved("U17") != nullptr);
    if (find_resolved("U17") != nullptr) {
        DG_CHECK(find_resolved("U17")->residual.find("C03") != std::string_view::npos);
    }
    DG_CHECK_EQ(std::string_view(confidence_name(Confidence::Confirmed)), "Confirmed");
    DG_CHECK_EQ(std::string_view(confidence_name(Confidence::Blocked)), "Blocked");
    DG_CHECK_EQ(std::string_view(soul_category_name(SoulCategory::Special)), "Special");
    DG_CHECK_EQ(std::string_view(interact_actor_class_name(InteractActorClass::Rabbit)), "Rabbit");
    DG_CHECK_EQ(std::string_view(search_result_name(SearchResult::Lose)), "Lose");
    DG_CHECK_EQ(std::string_view(event_type_name(EventType::Unknown)), "Unknown");
    DG_CHECK_EQ(std::string_view(event_type_name(EventType::StartMainGameRequested)),
                "StartMainGameRequested");
    DG_CHECK_EQ(std::string_view(event_type_name(EventType::LevelAdvanceBlocked)),
                "LevelAdvanceBlocked");
}

DG_TEST(initial_state_and_trace_helpers) {
    const Catalog& catalog = default_catalog();
    SearchState state = make_initial_state(catalog);
    DG_CHECK(!state.search_active);
    DG_CHECK(!state.suspended_search);
    DG_CHECK(!state.search_resumed);
    DG_CHECK(state.last_result == SearchResult::None);
    DG_CHECK(state.is_won);
    DG_CHECK(!state.lose_search);
    DG_CHECK(!state.trip_death);
    DG_CHECK(!state.demo_build);
    DG_CHECK(!state.challenge_mode);
    DG_CHECK_EQ(state.challenge_bgm_level, 1);
    DG_CHECK_EQ(state.game_level, 1);
    DG_CHECK_EQ(state.current_round_index, 0);
    DG_CHECK_EQ(state.fam_table_level, catalog.find_level(1)->rounds[0].fam_table_level);
    DG_CHECK_EQ(state.unlocked_drinks.size(), static_cast<std::size_t>(2));
    DG_CHECK(state.owns_drink(10));
    DG_CHECK(state.owns_drink(20));
    DG_CHECK(!state.owns_drink(50));
    DG_CHECK_EQ(state.coins, 0);
    DG_CHECK_EQ(state.remain_life, 0);

    state.acquired_tips.push_back("Memo000");
    state.owned_souls.push_back("SOULS_UNIQUE_ICE01");
    state.ever_acquired_souls.push_back("SOULS_UNIQUE_ICE02");
    state.owned_key_items.push_back("KEY_SILVER");
    state.ever_acquired_key_items.push_back("KEY_GOLD");
    state.endings_achieved.push_back(7);
    state.skill_ranks.emplace_back(4, 2);
    state.unlocked_drinks.push_back(50);
    DG_CHECK(state.has_tip("Memo000"));
    DG_CHECK(!state.has_tip("Memo010"));
    DG_CHECK(state.owns_soul("SOULS_UNIQUE_ICE01"));
    // ever_had_soul includes currently-owned souls (native count > 0).
    DG_CHECK(state.ever_had_soul("SOULS_UNIQUE_ICE01"));
    DG_CHECK(state.ever_had_soul("SOULS_UNIQUE_ICE02"));
    DG_CHECK(!state.ever_had_soul("SOULS_UNIQUE_NOPE"));
    DG_CHECK(state.owns_key_item("KEY_SILVER"));
    DG_CHECK(!state.owns_key_item("KEY_GOLD"));
    DG_CHECK(state.ever_had_key_item("KEY_GOLD"));
    DG_CHECK(state.has_ending(7));
    DG_CHECK(!state.has_ending(8));
    DG_CHECK_EQ(state.skill_rank(4), 2);
    DG_CHECK_EQ(state.skill_rank(99), 0);
    DG_CHECK_EQ(state.count_unlocked_special_drinks(catalog), 1);

    const SearchEvent event = make_event(EventType::SearchModeStarted, "g03.session.continue", 1, 2, 3);
    DG_CHECK(event.type == EventType::SearchModeStarted);
    DG_CHECK(event.confidence == Confidence::Confirmed);
    DG_CHECK_EQ(describe_event(event), "SearchModeStarted:g03.session.continue(1,2,3)");
    const SearchEvent unknown_rule = make_event(EventType::TargetAcquired, "custom.rule", 4, 5, 6,
                                                Confidence::Low);
    DG_CHECK(unknown_rule.confidence == Confidence::Low);
    const std::vector<SearchEvent> log = {event, unknown_rule};
    DG_CHECK_EQ(describe_events(log),
                "SearchModeStarted:g03.session.continue(1,2,3)\n"
                "TargetAcquired:custom.rule(4,5,6)");
    const std::uint64_t hash = hash_event_log(log);
    DG_CHECK(hash == hash_event_log(log));
    std::vector<SearchEvent> changed = log;
    changed[1].c = 7;
    DG_CHECK(hash != hash_event_log(changed));
    DG_CHECK(hash != hash_event_log({event}));
    DG_CHECK_EQ(hash_event_log({}), 14695981039346656037ull);

    DeterministicRng rng_a(12345);
    DeterministicRng rng_b(12345);
    DG_CHECK_EQ(rng_a.next_u64(), rng_b.next_u64());
    DG_CHECK_EQ(rng_a.uniform(0), 0u);
    for (int i = 0; i < 100; ++i) {
        DG_CHECK(rng_a.uniform(7) < 7u);
    }

    DG_CHECK_EQ(std::string(script_ref_name(ScriptRef::CS_EVENT_END07_01)), "CS_EVENT_END07_01");
    DG_CHECK(script_ref_from_name("CS_Serach_ConfirmFinishSearch") ==
             ScriptRef::CS_Serach_ConfirmFinishSearch);
    DG_CHECK(script_ref_from_name("CS_EVENT_120_00") == ScriptRef::CS_EVENT_120_00);
    DG_CHECK(script_ref_from_name("Nope") == ScriptRef::Unknown);
    DG_CHECK_EQ(std::string(script_ref_name(ScriptRef::Unknown)), "");
    DG_CHECK_EQ(std::string_view(ui_message_name(UiMessage::FamRoomStoolBlocked)),
                "FamRoomStoolBlocked");
    DG_CHECK_EQ(std::string(ui_message_token(UiMessage::ToiletDoorLocked)),
                "@text:DA_LocalizeTextData_UI:SYS_BAR_TOILET_DOOR");
    DG_CHECK_EQ(std::string(ui_message_token(UiMessage::RabbitMemoDiscovery)),
                "@text:DA_LocalizeTextData_UI:SYS_BAR_DISCOVERYUSAGI");
    DG_CHECK_EQ(std::string(ui_message_token(UiMessage::None)), "");
}

DG_TEST(controls_mapping_and_modifiers) {
    const Catalog& catalog = default_catalog();
    const InputMappingDef* w = nullptr;
    const InputMappingDef* s = nullptr;
    const InputMappingDef* a = nullptr;
    const InputMappingDef* d = nullptr;
    const InputMappingDef* stick_look = nullptr;
    for (const auto& mapping : catalog.input_mappings) {
        if (mapping.action == "IA_Move" && mapping.key == "W") w = &mapping;
        if (mapping.action == "IA_Move" && mapping.key == "S") s = &mapping;
        if (mapping.action == "IA_Move" && mapping.key == "A") a = &mapping;
        if (mapping.action == "IA_Move" && mapping.key == "D") d = &mapping;
        if (mapping.action == "IA_Look" && mapping.key == "Gamepad_Right2D") stick_look = &mapping;
    }
    DG_CHECK(w != nullptr && s != nullptr && a != nullptr && d != nullptr && stick_look != nullptr);
    if (w != nullptr && s != nullptr && a != nullptr && d != nullptr && stick_look != nullptr) {
        const Vec2 wv = apply_mapping_modifiers(*w, Vec2{1.0, 0.0});
        DG_CHECK_NEAR(wv.x, 0.0, 1e-9);
        DG_CHECK_NEAR(wv.y, 1.0, 1e-9);
        const Vec2 sv = apply_mapping_modifiers(*s, Vec2{1.0, 0.0});
        DG_CHECK_NEAR(sv.x, 0.0, 1e-9);
        DG_CHECK_NEAR(sv.y, -1.0, 1e-9);
        const Vec2 av = apply_mapping_modifiers(*a, Vec2{1.0, 0.0});
        DG_CHECK_NEAR(av.x, -1.0, 1e-9);
        DG_CHECK_NEAR(av.y, 0.0, 1e-9);
        const Vec2 dv = apply_mapping_modifiers(*d, Vec2{1.0, 0.0});
        DG_CHECK_NEAR(dv.x, 1.0, 1e-9);
        DG_CHECK_NEAR(dv.y, 0.0, 1e-9);
        // U07 real math: Negate_0 only flips Y (bX=false/bZ=false), DeadZone_1
        // is default Radial (0.2..1.0), LookSettings_1 is Gamepad with default
        // 1.0 sensitivity / no invert.
        const Vec2 lv = apply_mapping_modifiers(*stick_look, Vec2{0.25, -0.5});
        DG_CHECK_NEAR(lv.x, 0.20069661237720174, 1e-9);
        DG_CHECK_NEAR(lv.y, 0.4013932247544035, 1e-9);
    }

    InputSnapshot input;
    ControlContext context;
    ControlsFrame frame = evaluate_controls(catalog, input, context, false);
    DG_CHECK(!frame.controls_active);
    context.search_active = true;
    context.ui_modal_open = true;
    frame = evaluate_controls(catalog, input, context, false);
    DG_CHECK(!frame.controls_active);
    context.ui_modal_open = false;

    input.move_w = true;
    input.move_d = true;
    input.left_stick_x = 0.5;
    input.left_stick_y = -0.25;
    input.mouse_x = 3.0;
    input.mouse_y = -4.0;
    input.right_stick_x = 0.25;
    input.right_stick_y = 0.5;
    input.interact_e = true;
    frame = evaluate_controls(catalog, input, context, false);
    DG_CHECK(frame.controls_active);
    // Left stick (0.5,-0.25) through DeadZone_0 Radial 0.2..1.0 -> Scalar 1:
    // magnitude 0.559017, scale (0.559017-0.2)/0.8 = 0.4487712,
    // unit dir (0.8944272,-0.4472136) => (0.4013932,-0.2006966).
    // Right stick (0.25,0.5) -> Negate_0 Y-only -> (0.25,-0.5) -> Radial
    // => (0.2006966,-0.4013932) -> LookSettings default (1.0, no invert).
    DG_CHECK_NEAR(frame.move_x, 1.0 + 0.4013932247544035, 1e-9);
    DG_CHECK_NEAR(frame.move_y, 1.0 - 0.20069661237720174, 1e-9);
    DG_CHECK_NEAR(frame.look_x, 3.0 + 0.20069661237720174, 1e-9);
    DG_CHECK_NEAR(frame.look_y, -4.0 - 0.4013932247544035, 1e-9);
    DG_CHECK(frame.interact_held);
    DG_CHECK(frame.interact_pressed);

    frame = evaluate_controls(catalog, input, context, true);
    DG_CHECK(frame.interact_held);
    DG_CHECK(!frame.interact_pressed);

    InputSnapshot other;
    other.move_s = true;
    other.move_a = true;
    frame = evaluate_controls(catalog, other, context, false);
    DG_CHECK_NEAR(frame.move_x, -1.0, 1e-9);
    DG_CHECK_NEAR(frame.move_y, -1.0, 1e-9);
    DG_CHECK(!frame.interact_held);
    DG_CHECK(!frame.interact_pressed);

    other.interact_space = true;
    DG_CHECK(evaluate_controls(catalog, other, context, false).interact_held);
    other.interact_space = false;
    other.interact_enter = true;
    DG_CHECK(evaluate_controls(catalog, other, context, false).interact_held);
    other.interact_enter = false;
    other.interact_gamepad_south = true;
    DG_CHECK(evaluate_controls(catalog, other, context, false).interact_held);
}

DG_TEST(input_modifier_recovered_u07) {
    auto expect_value = [](const InputActionValue& value, double x, double y, double z,
                           std::uint8_t tag) {
        DG_CHECK_NEAR(value.x, x, 1e-9);
        DG_CHECK_NEAR(value.y, y, 1e-9);
        DG_CHECK_NEAR(value.z, z, 1e-9);
        DG_CHECK_EQ(static_cast<int>(value.tag), static_cast<int>(tag));
    };

    const Catalog& catalog = default_catalog();
    const InputMappingDef* w = nullptr;
    const InputMappingDef* s = nullptr;
    const InputMappingDef* left_stick = nullptr;
    const InputMappingDef* mouse_look = nullptr;
    const InputMappingDef* right_look = nullptr;
    for (const auto& mapping : catalog.input_mappings) {
        DG_CHECK_EQ(mapping.modifier_defs.size(), mapping.modifiers.size());
        if (mapping.action == "IA_Move" && mapping.key == "W") w = &mapping;
        if (mapping.action == "IA_Move" && mapping.key == "S") s = &mapping;
        if (mapping.action == "IA_Move" && mapping.key == "Gamepad_Left2D") left_stick = &mapping;
        if (mapping.action == "IA_Look" && mapping.key == "Mouse2D") mouse_look = &mapping;
        if (mapping.action == "IA_Look" && mapping.key == "Gamepad_Right2D") right_look = &mapping;
    }
    DG_CHECK(w != nullptr && s != nullptr && left_stick != nullptr &&
             mouse_look != nullptr && right_look != nullptr);
    if (w != nullptr && s != nullptr && left_stick != nullptr &&
        mouse_look != nullptr && right_look != nullptr) {
        DG_CHECK_EQ(static_cast<int>(w->modifier_defs[0].kind),
                    static_cast<int>(InputModifierKind::SwizzleAxis));
        DG_CHECK_EQ(static_cast<int>(w->modifier_defs[0].swizzle_order), 0);
        DG_CHECK_EQ(static_cast<int>(s->modifier_defs[0].kind),
                    static_cast<int>(InputModifierKind::SwizzleAxis));
        DG_CHECK_EQ(static_cast<int>(s->modifier_defs[1].kind),
                    static_cast<int>(InputModifierKind::Negate));
        DG_CHECK(s->modifier_defs[1].negate_x);
        DG_CHECK(s->modifier_defs[1].negate_y);
        DG_CHECK(s->modifier_defs[1].negate_z);
        DG_CHECK_EQ(static_cast<int>(left_stick->modifier_defs[0].kind),
                    static_cast<int>(InputModifierKind::DeadZone));
        DG_CHECK(left_stick->modifier_defs[0].dead_zone_lower == 0.2f);
        DG_CHECK(left_stick->modifier_defs[0].dead_zone_upper == 1.0f);
        DG_CHECK_EQ(static_cast<int>(left_stick->modifier_defs[0].dead_zone_type), 1);
        DG_CHECK_EQ(static_cast<int>(left_stick->modifier_defs[1].kind),
                    static_cast<int>(InputModifierKind::Scalar));
        DG_CHECK(left_stick->modifier_defs[1].scalar_x == 1.0);
        DG_CHECK(left_stick->modifier_defs[1].scalar_y == 1.0);
        DG_CHECK(left_stick->modifier_defs[1].scalar_z == 1.0);
        DG_CHECK_EQ(static_cast<int>(mouse_look->modifier_defs[0].kind),
                    static_cast<int>(InputModifierKind::LookSettings));
        DG_CHECK_EQ(static_cast<int>(mouse_look->modifier_defs[0].look_device), 0);
        DG_CHECK_EQ(static_cast<int>(right_look->modifier_defs[0].kind),
                    static_cast<int>(InputModifierKind::Negate));
        DG_CHECK(!right_look->modifier_defs[0].negate_x);
        DG_CHECK(right_look->modifier_defs[0].negate_y);
        DG_CHECK(!right_look->modifier_defs[0].negate_z);
        DG_CHECK_EQ(static_cast<int>(right_look->modifier_defs[1].kind),
                    static_cast<int>(InputModifierKind::DeadZone));
        DG_CHECK_EQ(static_cast<int>(right_look->modifier_defs[2].kind),
                    static_cast<int>(InputModifierKind::LookSettings));
        DG_CHECK_EQ(static_cast<int>(right_look->modifier_defs[2].look_device), 1);
    }

    // LookSettings defaults mirror BCS_GameUserSettings ctor 0x144d0e3f0:
    // indices 5/5 and invert false; the ctor does not populate the sensitivity
    // TArrays at +0xd8/+0xe8 and the base ctor leaves them empty, so the
    // 0x144db3e00 slot lookup falls back to 1.0f (0x146926338) for both
    // devices. Runtime population of those arrays was not recovered.
    LookSettingsState defaults;
    DG_CHECK(defaults.available);
    DG_CHECK(defaults.mouse_sensitivity_values.empty());
    DG_CHECK(defaults.gamepad_sensitivity_values.empty());
    DG_CHECK_EQ(defaults.mouse_sensitivity_index, 5);
    DG_CHECK_EQ(defaults.gamepad_sensitivity_index, 5);
    DG_CHECK(!defaults.mouse_invert);
    DG_CHECK(!defaults.gamepad_invert);
    DG_CHECK(look_sensitivity_value(defaults, false) == 1.0f);
    DG_CHECK(look_sensitivity_value(defaults, true) == 1.0f);
    // Clamping still happens before the missing-slot fallback.
    defaults.mouse_sensitivity_index = 0;
    DG_CHECK(look_sensitivity_value(defaults, false) == 1.0f);
    defaults.mouse_sensitivity_index = 11;
    DG_CHECK(look_sensitivity_value(defaults, true) == 1.0f);

    // Test-only configured fixture (NOT a recovered default table): 10 slots
    // 0.5..5.0 exercise the 0x144db78a0 index clamp [1,10] and the
    // 0x144db3e00 values[index-1] lookup. Default index 5 -> 2.5f.
    const std::vector<float> kTestSensitivity = {
        0.5f, 1.0f, 1.5f, 2.0f, 2.5f, 3.0f, 3.5f, 4.0f, 4.5f, 5.0f};
    LookSettingsState table;
    table.mouse_sensitivity_values = kTestSensitivity;
    table.gamepad_sensitivity_values = kTestSensitivity;
    DG_CHECK(look_sensitivity_value(table, false) == 2.5f);
    DG_CHECK(look_sensitivity_value(table, true) == 2.5f);
    table.mouse_sensitivity_index = 1;
    DG_CHECK(look_sensitivity_value(table, false) == 0.5f);
    table.mouse_sensitivity_index = 2;
    DG_CHECK(look_sensitivity_value(table, false) == 1.0f);
    table.mouse_sensitivity_index = 6;
    DG_CHECK(look_sensitivity_value(table, false) == 3.0f);
    table.mouse_sensitivity_index = 10;
    DG_CHECK(look_sensitivity_value(table, false) == 5.0f);
    table.mouse_sensitivity_index = 0;
    DG_CHECK(look_sensitivity_value(table, false) == 0.5f);
    table.mouse_sensitivity_index = -3;
    DG_CHECK(look_sensitivity_value(table, false) == 0.5f);
    table.mouse_sensitivity_index = 11;
    DG_CHECK(look_sensitivity_value(table, false) == 5.0f);
    table.gamepad_sensitivity_index = 1;
    DG_CHECK(look_sensitivity_value(table, true) == 0.5f);
    table.gamepad_sensitivity_index = 10;
    DG_CHECK(look_sensitivity_value(table, true) == 5.0f);

    // 0x144db3e00 returns 1.0f when the requested array slot is absent
    // (short/custom tables still clamp the index first).
    LookSettingsState lookup;
    lookup.mouse_sensitivity_values = {0.25f, 0.5f, 2.0f};
    lookup.gamepad_sensitivity_values = {0.75f};
    lookup.mouse_sensitivity_index = 0;
    DG_CHECK(look_sensitivity_value(lookup, false) == 0.25f);
    lookup.mouse_sensitivity_index = -3;
    DG_CHECK(look_sensitivity_value(lookup, false) == 0.25f);
    lookup.mouse_sensitivity_index = 3;
    DG_CHECK(look_sensitivity_value(lookup, false) == 2.0f);
    lookup.mouse_sensitivity_index = 4;
    DG_CHECK(look_sensitivity_value(lookup, false) == 1.0f);
    lookup.mouse_sensitivity_index = 11;
    DG_CHECK(look_sensitivity_value(lookup, false) == 1.0f);
    lookup.gamepad_sensitivity_index = 1;
    DG_CHECK(look_sensitivity_value(lookup, true) == 0.75f);
    lookup.gamepad_sensitivity_index = 2;
    DG_CHECK(look_sensitivity_value(lookup, true) == 1.0f);

    // DeadZone defaults: 0.2..1.0, Radial.
    InputModifierDef dz;
    InputModifierDef dz_axial;
    dz_axial.kind = InputModifierKind::DeadZone;
    dz_axial.dead_zone_type = 0;
    InputModifierDef dz_unscaled = dz;
    dz_unscaled.dead_zone_type = 2;
    InputModifierDef dz_passthrough = dz;
    dz_passthrough.dead_zone_type = 3;

    expect_value(apply_input_modifier(dz, InputActionValue{0.5, -0.25, 0.75, 0}), 0.5, -0.25, 0.75, 0);
    expect_value(apply_input_modifier(dz_axial, InputActionValue{0.5, -0.5, 0.0, 2}),
                 0.375, -0.375, 0.0, 3);
    expect_value(apply_input_modifier(dz_axial, InputActionValue{0.1, -0.2, 1.2, 3}),
                 0.0, 0.0, 1.0, 3);
    expect_value(apply_input_modifier(dz_axial, InputActionValue{0.6, -0.6, 0.2, 2}),
                 0.5000000596046448, -0.5000000596046448, 0.0, 3);
    // Radial: tag 3 (3D), tag 2 (2D), tag 1 (scalar X, Y/Z preserved).
    expect_value(apply_input_modifier(dz, InputActionValue{0.3, 0.4, 0.0, 3}),
                 0.22499999999999998, 0.30000000000000004, 0.0, 3);
    expect_value(apply_input_modifier(dz, InputActionValue{0.6, 0.8, 0.0, 3}),
                 0.6, 0.8, 0.0, 3);
    expect_value(apply_input_modifier(dz, InputActionValue{0.0, 0.0, 1.0, 3}),
                 0.0, 0.0, 1.0, 3);
    expect_value(apply_input_modifier(dz, InputActionValue{0.05, 0.05, 0.0, 3}),
                 0.0, 0.0, 0.0, 3);
    expect_value(apply_input_modifier(dz, InputActionValue{0.5, -0.25, 0.125, 2}),
                 0.4013932247544035, -0.20069661237720174, 0.0, 3);
    expect_value(apply_input_modifier(dz, InputActionValue{0.5, -0.7, 0.25, 1}),
                 0.375, -0.7, 0.25, 3);
    // UnscaledRadial: min(upper, len) after direction normalization.
    expect_value(apply_input_modifier(dz_unscaled, InputActionValue{0.3, 0.4, 0.0, 2}),
                 0.3, 0.4, 0.0, 3);
    expect_value(apply_input_modifier(dz_unscaled, InputActionValue{1.2, 1.6, 0.0, 2}),
                 0.6, 0.8, 0.0, 3);
    expect_value(apply_input_modifier(dz_unscaled, InputActionValue{0.5, -0.7, 0.25, 1}),
                 0.5, -0.7, 0.25, 3);
    expect_value(apply_input_modifier(dz_unscaled, InputActionValue{0.1, 0.2, 0.3, 1}),
                 0.0, 0.2, 0.3, 3);
    expect_value(apply_input_modifier(dz_passthrough, InputActionValue{0.5, 0.25, 0.125, 2}),
                 0.5, 0.25, 0.125, 3);

    // Negate: per-axis multiply, out.tag=3 always.
    InputModifierDef negate;
    negate.kind = InputModifierKind::Negate;
    InputModifierDef negate_y_only = negate;
    negate_y_only.negate_x = false;
    negate_y_only.negate_z = false;
    expect_value(apply_input_modifier(negate, InputActionValue{1.5, -2.25, 0.5, 2}),
                 -1.5, 2.25, -0.5, 3);
    expect_value(apply_input_modifier(negate_y_only, InputActionValue{0.25, 0.5, 0.125, 2}),
                 0.25, -0.5, 0.125, 3);
    expect_value(apply_input_modifier(negate, InputActionValue{1.0, 2.0, 3.0, 0}),
                 -1.0, -2.0, -3.0, 3);

    // Scalar: tag 0 copies unchanged; else double multiply.
    InputModifierDef scalar;
    scalar.kind = InputModifierKind::Scalar;
    scalar.scalar_x = 2.0;
    scalar.scalar_y = 0.5;
    scalar.scalar_z = -1.0;
    expect_value(apply_input_modifier(scalar, InputActionValue{1.0, -2.0, 3.0, 0}),
                 1.0, -2.0, 3.0, 0);
    expect_value(apply_input_modifier(scalar, InputActionValue{1.0, -2.0, 3.0, 2}),
                 2.0, -1.0, -3.0, 3);

    // SwizzleAxis: 5 orders + identity, tag masking, tag preserved.
    const double swizzle_x[6] = {2.0, 4.0, 1.0, 2.0, 4.0, 1.0};
    const double swizzle_y[6] = {1.0, 2.0, 4.0, 4.0, 1.0, 2.0};
    const double swizzle_z[6] = {4.0, 1.0, 2.0, 1.0, 2.0, 4.0};
    for (std::uint8_t order = 0; order < 6; ++order) {
        InputModifierDef swizzle;
        swizzle.kind = InputModifierKind::SwizzleAxis;
        swizzle.swizzle_order = order;
        expect_value(apply_input_modifier(swizzle, InputActionValue{1.0, 2.0, 4.0, 3}),
                     swizzle_x[order], swizzle_y[order], swizzle_z[order], 3);
    }
    {
        InputModifierDef swizzle;
        swizzle.kind = InputModifierKind::SwizzleAxis;
        swizzle.swizzle_order = 2;  // XZY
        expect_value(apply_input_modifier(swizzle, InputActionValue{1.0, 2.0, 4.0, 2}),
                     1.0, 4.0, 0.0, 2);
        swizzle.swizzle_order = 0;  // YXZ
        expect_value(apply_input_modifier(swizzle, InputActionValue{1.0, 2.0, 4.0, 2}),
                     2.0, 1.0, 0.0, 2);
        expect_value(apply_input_modifier(swizzle, InputActionValue{1.0, 2.0, 4.0, 1}),
                     2.0, 0.0, 0.0, 1);
        expect_value(apply_input_modifier(swizzle, InputActionValue{1.0, 2.0, 4.0, 0}),
                     2.0, 0.0, 0.0, 0);
    }

    // LookSettings: device selection, sensitivity/invert, tag masking, null.
    InputModifierDef look_mouse;
    look_mouse.kind = InputModifierKind::LookSettings;
    InputModifierDef look_gamepad = look_mouse;
    look_gamepad.look_device = 1;
    expect_value(apply_input_modifier(look_mouse, InputActionValue{0.25, 0.5, 0.125, 2}),
                 0.25, 0.5, 0.0, 2);
    expect_value(apply_input_modifier(look_mouse, InputActionValue{1.0, -2.0, 3.0, 1}),
                 1.0, 0.0, 0.0, 1);
    expect_value(apply_input_modifier(look_mouse, InputActionValue{1.0, -2.0, 3.0, 3}),
                 1.0, -2.0, 3.0, 3);
    expect_value(apply_input_modifier(look_mouse, InputActionValue{1.0, -2.0, 3.0, 0}),
                 1.0, 0.0, 0.0, 0);
    // Test-only configured fixture (NOT a recovered default table) exercising
    // selected index, sensitivity double scaling and invert sign on both
    // devices: slots {0.5, 1.0, ..., 5.0}; mouse index 10 -> 5.0 invert;
    // gamepad index 3 -> 1.5 no invert.
    LookSettingsState configured;
    configured.mouse_sensitivity_values = {0.5f, 1.0f, 1.5f, 2.0f, 2.5f,
                                           3.0f, 3.5f, 4.0f, 4.5f, 5.0f};
    configured.gamepad_sensitivity_values = configured.mouse_sensitivity_values;
    configured.mouse_sensitivity_index = 10;
    configured.gamepad_sensitivity_index = 3;
    configured.mouse_invert = true;
    configured.gamepad_invert = false;
    expect_value(apply_input_modifier(look_mouse, InputActionValue{2.0, -4.0, 6.0, 3}, configured),
                 10.0, 20.0, 6.0, 3);
    expect_value(apply_input_modifier(look_gamepad, InputActionValue{2.0, -4.0, 6.0, 3}, configured),
                 3.0, -6.0, 6.0, 3);
    expect_value(apply_input_modifier(look_gamepad, InputActionValue{2.0, -4.0, 6.0, 2}, configured),
                 3.0, -6.0, 0.0, 2);
    LookSettingsState unavailable = configured;
    unavailable.available = false;
    expect_value(apply_input_modifier(look_gamepad, InputActionValue{1.0, 2.0, 3.0, 2}, unavailable),
                 1.0, 2.0, 3.0, 2);

    // Modifier chain order matters; hand-built mappings fall back to CDO
    // defaults when modifier_defs is empty.
    InputMappingDef scalar_then_dz;
    InputMappingDef dz_then_scalar;
    {
        InputModifierDef scalar2;
        scalar2.kind = InputModifierKind::Scalar;
        scalar2.scalar_x = 2.0;
        scalar2.scalar_y = 2.0;
        scalar2.scalar_z = 2.0;
        scalar_then_dz.modifier_defs = {scalar2, dz};
        dz_then_scalar.modifier_defs = {dz, scalar2};
        const InputActionValue raw{0.25, 0.5, 0.0, 2};
        expect_value(apply_input_modifiers(scalar_then_dz, raw),
                     0.4472135954999579, 0.8944271909999159, 0.0, 3);
        expect_value(apply_input_modifiers(dz_then_scalar, raw),
                     0.4013932247544035, 0.802786449508807, 0.0, 3);
    }
    InputMappingDef fallback;
    fallback.modifiers = {"InputModifierSwizzleAxis", "InputModifierNegate"};
    expect_value(apply_input_modifiers(fallback, InputActionValue{1.0, 0.0, 0.0, 2}),
                 0.0, -1.0, 0.0, 3);
}

DG_TEST(targeting_filters_and_hooks) {
    const Catalog& catalog = default_catalog();
    RuleHooks hooks;
    std::vector<TargetCandidate> candidates = {
        TargetCandidate{"Stool", "BP_InteractObjectReward_C", 3.0, true, false, true, true},
        TargetCandidate{"RabbitBox", "BP_InteractObject_Rabbit_C", 1.0, true, false, true, true},
        TargetCandidate{"Gramophone", "OtherActor_C", 0.5, true, false, true, true},
        TargetCandidate{"Armor", "BP_InteractObjectReward_C", 0.1, false, false, true, true},
        TargetCandidate{"BookPile", "BP_InteractObjectReward_C", 0.2, true, false, true, false},
        TargetCandidate{"BackRoomDoor", "BP_InteractObjectReward_C", 2.0, true, false, true, true},
        TargetCandidate{"WallMirror", "BP_InteractObjectReward_C", 2.0, true, false, true, true},
        TargetCandidate{"DoorToBar", "BP_InteractObjectReward_C", 0.3, true, true, true, true},
        TargetCandidate{"KeyItemSpot00", "BP_InteractObjectReward_C", 0.4, true, false, false, true},
        TargetCandidate{"Stool", "BP_InteractObjectReward_C", 0.05, false, false, true, true},
    };
    TargetSelection selection = select_target(catalog, candidates, hooks);
    DG_CHECK(selection.found);
    DG_CHECK_EQ(selection.considered, static_cast<int>(candidates.size()));
    DG_CHECK_EQ(selection.spot, "RabbitBox");
    DG_CHECK_EQ(selection.candidate_index, 1);
    DG_CHECK_EQ(selection.filtered_out, 6);
    DG_CHECK_EQ(selection.filtered_spots.size(), static_cast<std::size_t>(4));
    DG_CHECK_EQ(selection.filtered_spots[0], "RabbitBox");
    DG_CHECK_EQ(selection.filtered_spots[1], "BackRoomDoor");
    DG_CHECK_EQ(selection.filtered_spots[2], "WallMirror");
    DG_CHECK_EQ(selection.filtered_spots[3], "Stool");

    // Front-only BookPile failed front_ok; a hook can promote it (distance 0.2 -> nearest).
    // The hook is consulted for every passing only_from_front spot (BookPile and BackRoomDoor).
    int hook_calls = 0;
    int bookpile_calls = 0;
    hooks.front_facing_ok = [&hook_calls, &bookpile_calls](const TargetCandidate& candidate,
                                                           const InteractSpotDef& spot,
                                                           bool reference) {
        ++hook_calls;
        if (candidate.spot != "BookPile") return reference;
        ++bookpile_calls;
        DG_CHECK_EQ(spot.spot_short, "BookPile");
        DG_CHECK(!reference);
        return true;
    };
    selection = select_target(catalog, candidates, hooks);
    DG_CHECK_EQ(hook_calls, 2);
    DG_CHECK_EQ(bookpile_calls, 1);
    DG_CHECK_EQ(selection.spot, "BookPile");
    DG_CHECK_EQ(selection.candidate_index, 4);
    DG_CHECK_EQ(selection.filtered_out, 5);
    DG_CHECK_EQ(selection.filtered_spots.size(), static_cast<std::size_t>(5));
    DG_CHECK_EQ(selection.filtered_spots[0], "BookPile");
    DG_CHECK_EQ(selection.filtered_spots[1], "RabbitBox");
    DG_CHECK_EQ(selection.filtered_spots[4], "Stool");

    // Hook denying a front_ok candidate filters it out; Stool is not front-only.
    hooks.front_facing_ok = [](const TargetCandidate&, const InteractSpotDef&, bool reference) {
        return !reference;
    };
    const std::vector<TargetCandidate> front = {
        TargetCandidate{"BookPile", "BP_InteractObjectReward_C", 1.0, true, false, true, true},
        TargetCandidate{"Stool", "BP_InteractObjectReward_C", 2.0, true, false, true, true},
    };
    selection = select_target(catalog, front, hooks);
    DG_CHECK_EQ(selection.spot, "Stool");
    DG_CHECK_EQ(selection.filtered_out, 1);

    selection = select_target(catalog, {}, hooks);
    DG_CHECK(!selection.found);
    DG_CHECK_EQ(selection.candidate_index, -1);
    DG_CHECK_EQ(selection.considered, 0);
    DG_CHECK(selection.filtered_spots.empty());
}

int main() {
    return run_gameplay_test_suite("dg_search_collection");
}
