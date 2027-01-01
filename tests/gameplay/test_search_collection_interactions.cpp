// Paintings, rabbits, room interactions, DoorToBar and interaction dispatch tests for g03.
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

namespace {

int spot_index_of(const Catalog& catalog, std::string_view spot) {
    for (std::size_t i = 0; i < catalog.spots.size(); ++i) {
        if (catalog.spots[i].spot_short == spot) return static_cast<int>(i);
    }
    return -1;
}

}  // namespace

DG_TEST(paintings_tips_tutorials_and_end07) {
    const Catalog& catalog = default_catalog();

    SearchState state = active_state(catalog);
    PaintingResult result = resolve_painting(catalog, state, "Stool");
    DG_CHECK(!result.ok);
    DG_CHECK_EQ(result.error, "unknown painting spot");

    // FamRoomPainting (code 1): 9 lines, tip 01, tutorial 01, post BGM bgm110.
    result = resolve_painting(catalog, state, "FamRoomPainting");
    DG_CHECK(result.ok);
    DG_CHECK_EQ(result.spot, "FamRoomPainting");
    DG_CHECK_EQ(result.comic_movie, "DA_ComicMovie_SpecialArt000");
    DG_CHECK_EQ(result.movie, "T_SPECIALART_000");
    DG_CHECK_EQ(result.line_count, 9);
    DG_CHECK_EQ(result.tip_id, "PaintingMemo01");
    DG_CHECK(result.tip_added);
    DG_CHECK(result.newly_seen);
    DG_CHECK_EQ(result.tutorial_key, "FEMMEART_01");
    DG_CHECK(result.tutorial_shown);
    DG_CHECK(!result.event_end07);
    DG_CHECK(result.end07_script.empty());
    DG_CHECK_EQ(result.bgm, "bgm160");
    DG_CHECK(result.bgm_started);
    DG_CHECK(!result.bgm_stopped);
    DG_CHECK_EQ(result.post_bgm, "bgm110");
    DG_CHECK(state.has_tip("PaintingMemo01"));
    DG_CHECK(contains_text(state.seen_paintings, "FamRoomPainting"));
    DG_CHECK_EQ(count_event(result.events, EventType::TipAcquired), 1);
    DG_CHECK_EQ(count_event(result.events, EventType::PaintingSeen), 1);
    DG_CHECK_EQ(count_event(result.events, EventType::TutorialShown), 1);
    DG_CHECK_EQ(count_event(result.events, EventType::EventScriptTriggered), 0);
    DG_CHECK_EQ(count_event(result.events, EventType::PaintingFlowResolved), 1);
    DG_CHECK(events_have_known_rules(result.events));

    // Repeat: tip/seen flags are false but the script still shows the tutorial.
    result = resolve_painting(catalog, state, "FamRoomPainting");
    DG_CHECK(result.ok);
    DG_CHECK(!result.tip_added);
    DG_CHECK(!result.newly_seen);
    DG_CHECK(result.tutorial_shown);
    DG_CHECK_EQ(count_event(result.events, EventType::TipAcquired), 0);
    DG_CHECK_EQ(count_event(result.events, EventType::PaintingSeen), 0);
    DG_CHECK_EQ(count_event(result.events, EventType::TutorialShown), 1);
    DG_CHECK_EQ(count_event(result.events, EventType::PaintingFlowResolved), 1);
    DG_CHECK(state.acquired_tips.size() == 1);
    DG_CHECK(state.seen_paintings.size() == 1);

    // ToiletPainting (code 2): 10 lines; BGM only when not in Lose state.
    state = active_state(catalog, false);
    result = resolve_painting(catalog, state, "ToiletPainting");
    DG_CHECK(result.ok);
    DG_CHECK_EQ(result.comic_movie, "DA_ComicMovie_SpecialArt010");
    DG_CHECK_EQ(result.movie, "T_SPECIALART_010");
    DG_CHECK_EQ(result.line_count, 10);
    DG_CHECK_EQ(result.tip_id, "PaintingMemo02");
    DG_CHECK_EQ(result.tutorial_key, "FEMMEART_02");
    DG_CHECK_EQ(result.post_bgm, "");
    DG_CHECK(result.tip_added);
    DG_CHECK(result.bgm_started);
    DG_CHECK(result.bgm_stopped);
    DG_CHECK(!result.event_end07);
    DG_CHECK(state.has_tip("PaintingMemo02"));

    state = active_state(catalog, true);
    result = resolve_painting(catalog, state, "ToiletPainting");
    DG_CHECK(result.ok);
    DG_CHECK(!result.bgm_started);
    DG_CHECK(!result.bgm_stopped);
    DG_CHECK(result.tip_added);  // tip/seen marks are outside the !LoseSearch guard
    DG_CHECK(result.newly_seen);
    DG_CHECK(state.has_tip("PaintingMemo02"));

    // BarPainting (code 3): 7 lines, stops BGM, tutorial + END07 when allowed.
    state = active_state(catalog, false);
    result = resolve_painting(catalog, state, "BarPainting");
    DG_CHECK(result.ok);
    DG_CHECK_EQ(result.comic_movie, "DA_ComicMovie_SpecialArt020");
    DG_CHECK_EQ(result.movie, "T_SPECIALART_020");
    DG_CHECK_EQ(result.line_count, 7);
    DG_CHECK_EQ(result.tip_id, "PaintingMemo03");
    DG_CHECK_EQ(result.tutorial_key, "FEMMEART_03");
    DG_CHECK_EQ(result.post_bgm, "");
    DG_CHECK(result.bgm_started);
    DG_CHECK(result.bgm_stopped);
    DG_CHECK(result.tutorial_shown);
    DG_CHECK(result.event_end07);
    DG_CHECK_EQ(result.end07_script, "CS_EVENT_END07_01");
    DG_CHECK_EQ(count_event(result.events, EventType::EventScriptTriggered), 1);
    const SearchEvent* end07 = first_event(result.events, EventType::EventScriptTriggered);
    DG_CHECK(end07 != nullptr);
    if (end07 != nullptr) {
        DG_CHECK_EQ(end07->a, static_cast<int>(ScriptRef::CS_EVENT_END07_01));
    }
    DG_CHECK(state.has_tip("PaintingMemo03"));

    // Ending 7 suppresses tutorial and END07 but still marks the tip and scene.
    state = active_state(catalog, false);
    state.endings_achieved.push_back(7);
    result = resolve_painting(catalog, state, "BarPainting");
    DG_CHECK(result.ok);
    DG_CHECK(result.tip_added);
    DG_CHECK(!result.tutorial_shown);
    DG_CHECK(!result.event_end07);
    DG_CHECK(result.end07_script.empty());
    DG_CHECK_EQ(count_event(result.events, EventType::TutorialShown), 0);
    DG_CHECK_EQ(count_event(result.events, EventType::EventScriptTriggered), 0);
    DG_CHECK(contains_text(state.seen_paintings, "BarPainting"));

    // Challenge mode: no tip, no tutorial, no END07; seen mark still happens.
    state = active_state(catalog, false);
    state.challenge_mode = true;
    result = resolve_painting(catalog, state, "BarPainting");
    DG_CHECK(result.ok);
    DG_CHECK(!result.tip_added);
    DG_CHECK(result.newly_seen);
    DG_CHECK(!result.tutorial_shown);
    DG_CHECK(!result.event_end07);
    DG_CHECK(result.end07_script.empty());
    DG_CHECK(result.bgm_stopped);
    DG_CHECK(state.acquired_tips.empty());
    DG_CHECK(contains_text(state.seen_paintings, "BarPainting"));
    DG_CHECK_EQ(count_event(result.events, EventType::TipAcquired), 0);
    DG_CHECK_EQ(count_event(result.events, EventType::EventScriptTriggered), 0);
    DG_CHECK_EQ(count_event(result.events, EventType::PaintingFlowResolved), 1);
    DG_CHECK(events_have_known_rules(result.events));
}

DG_TEST(rabbit_rewards_memos_and_hooks) {
    const Catalog& catalog = default_catalog();
    RuleHooks hooks;
    const int box_index = spot_index_of(catalog, "RabbitBox");
    const int toilet_index = spot_index_of(catalog, "RabbitToilet");
    DG_CHECK(box_index >= 0);
    DG_CHECK(toilet_index >= 0);

    SearchState state = active_state(catalog);
    RabbitResult result = resolve_rabbit(catalog, state, "Nope", hooks);
    DG_CHECK(!result.ok);
    DG_CHECK_EQ(result.error, "unknown rabbit spot");
    result = resolve_rabbit(catalog, state, "Stool", hooks);
    DG_CHECK(!result.ok);
    DG_CHECK_EQ(result.error, "spot is not a rabbit");

    // Default reference: literal +50, no memo, TROPHY_32 always emitted.
    state = active_state(catalog);
    state.coins = 5;
    result = resolve_rabbit(catalog, state, "RabbitBox", hooks);
    DG_CHECK(result.ok);
    DG_CHECK_EQ(result.rabbit_spot_index, box_index);
    DG_CHECK_EQ(result.coin_awarded, 50);
    DG_CHECK_EQ(result.coins_after, 55);
    DG_CHECK(!result.reward_skipped);
    DG_CHECK(!result.memo_shown);
    DG_CHECK_EQ(state.coins, 55);
    DG_CHECK_EQ(state.total_rabbit_coins, 50);
    DG_CHECK(contains_text(state.visited_rabbits, "RabbitBox"));
    DG_CHECK_EQ(result.events.size(), static_cast<std::size_t>(3));
    DG_CHECK(result.events[0].type == EventType::RabbitFound);
    DG_CHECK(result.events[1].type == EventType::AchievementUnlocked);
    DG_CHECK(result.events[2].type == EventType::CoinAdded);
    DG_CHECK_EQ(result.events[1].a, 32);
    DG_CHECK_EQ(result.events[1].b, box_index);
    DG_CHECK_EQ(result.events[2].a, 50);
    DG_CHECK_EQ(result.events[2].b, 55);
    DG_CHECK_EQ(result.events[2].c, box_index);
    DG_CHECK(events_have_known_rules(result.events));

    // Script has no consumed flag (U05): a second execution pays again.
    result = resolve_rabbit(catalog, state, "RabbitBox", hooks);
    DG_CHECK(result.ok);
    DG_CHECK_EQ(state.coins, 105);
    DG_CHECK_EQ(state.total_rabbit_coins, 100);
    DG_CHECK_EQ(state.visited_rabbits.size(), static_cast<std::size_t>(1));

    // Reward hook can skip the coin grant while achievement/visit still happen.
    state = active_state(catalog);
    state.coins = 5;
    bool reward_reference = false;
    hooks.rabbit_reward_allowed = [&reward_reference](const InteractSpotDef& spot,
                                                      const SearchState&, bool reference) {
        reward_reference = reference;
        DG_CHECK_EQ(spot.spot_short, "RabbitBox");
        return false;
    };
    result = resolve_rabbit(catalog, state, "RabbitBox", hooks);
    DG_CHECK(reward_reference);
    DG_CHECK(result.ok);
    DG_CHECK(result.reward_skipped);
    DG_CHECK_EQ(result.coin_awarded, 0);
    DG_CHECK_EQ(result.coins_after, 5);
    DG_CHECK_EQ(state.coins, 5);
    DG_CHECK_EQ(state.total_rabbit_coins, 0);
    DG_CHECK(contains_text(state.visited_rabbits, "RabbitBox"));
    DG_CHECK_EQ(count_event(result.events, EventType::AchievementUnlocked), 1);
    DG_CHECK_EQ(count_event(result.events, EventType::RabbitRewardSkipped), 1);
    DG_CHECK_EQ(count_event(result.events, EventType::CoinAdded), 0);
    DG_CHECK(events_have_known_rules(result.events));
    hooks.rabbit_reward_allowed = nullptr;

    // Memo hook: only in non-challenge mode, emitted after the coin grant.
    state = active_state(catalog);
    state.coins = 0;
    bool memo_reference = true;
    hooks.rabbit_has_memo = [&memo_reference](const InteractSpotDef& spot, const SearchState&,
                                              bool reference) {
        memo_reference = reference;
        DG_CHECK_EQ(spot.spot_short, "RabbitBox");
        return true;
    };
    result = resolve_rabbit(catalog, state, "RabbitBox", hooks);
    DG_CHECK(!memo_reference);
    DG_CHECK(result.memo_shown);
    DG_CHECK_EQ(state.coins, 50);
    DG_CHECK_EQ(count_event(result.events, EventType::CoinAdded), 1);
    DG_CHECK_EQ(count_event(result.events, EventType::UiMessageShown), 1);
    DG_CHECK_EQ(count_event(result.events, EventType::RabbitMemoShown), 1);
    const SearchEvent* ui = first_event(result.events, EventType::UiMessageShown);
    DG_CHECK(ui != nullptr);
    if (ui != nullptr) {
        DG_CHECK_EQ(ui->a, static_cast<int>(UiMessage::RabbitMemoDiscovery));
        DG_CHECK_EQ(ui->b, box_index);
    }
    std::size_t coin_pos = result.events.size();
    std::size_t memo_pos = result.events.size();
    for (std::size_t i = 0; i < result.events.size(); ++i) {
        if (result.events[i].type == EventType::CoinAdded) coin_pos = i;
        if (result.events[i].type == EventType::RabbitMemoShown) memo_pos = i;
    }
    DG_CHECK(coin_pos < memo_pos);
    DG_CHECK(events_have_known_rules(result.events));

    state.challenge_mode = true;
    result = resolve_rabbit(catalog, state, "RabbitBox", hooks);
    DG_CHECK(!result.memo_shown);
    DG_CHECK_EQ(state.coins, 100);
    DG_CHECK_EQ(count_event(result.events, EventType::RabbitMemoShown), 0);
    DG_CHECK_EQ(count_event(result.events, EventType::UiMessageShown), 0);
    hooks.rabbit_has_memo = nullptr;

    // RabbitToilet is a rabbit spot too; direct resolution uses canonical data.
    state = active_state(catalog, true);
    result = resolve_rabbit(catalog, state, "RabbitToilet", hooks);
    DG_CHECK(result.ok);
    DG_CHECK_EQ(result.rabbit_spot_index, toilet_index);
    DG_CHECK_EQ(state.coins, 50);
}

DG_TEST(fam_room_doors_memo_documents_and_misc) {
    const Catalog& catalog = default_catalog();

    SearchState state = active_state(catalog);
    FamRoomDoorResult door = interact_back_room_door(catalog, state);
    DG_CHECK(door.ok);
    DG_CHECK(door.locked);
    DG_CHECK(!door.prompted);
    DG_CHECK_EQ(count_event(door.events, EventType::FamRoomDoorLocked), 1);
    DG_CHECK_EQ(count_event(door.events, EventType::UiMessageShown), 1);
    DG_CHECK(events_have_known_rules(door.events));

    // Choosing a door option while the door is gated returns the locked outcome.
    door = choose_fam_room_door(catalog, state, 1);
    DG_CHECK(door.locked);
    DG_CHECK(!door.entered_room);

    state.fam_in_room = true;
    door = interact_back_room_door(catalog, state);
    DG_CHECK(door.ok);
    DG_CHECK(!door.locked);
    DG_CHECK(door.prompted);
    DG_CHECK_EQ(door.events.size(), static_cast<std::size_t>(1));
    DG_CHECK(door.events[0].type == EventType::FamRoomDoorPrompted);

    door = choose_fam_room_door(catalog, state, 0);
    DG_CHECK(!door.ok);
    DG_CHECK(!door.error.empty());
    DG_CHECK(door.events.empty());

    door = choose_fam_room_door(catalog, state, 1);
    DG_CHECK(door.ok);
    DG_CHECK(door.entered_room);
    DG_CHECK(!door.ran_event);
    DG_CHECK(state.player_in_fam_room);
    // U06: case 1 calls propertyless SetFamInRoom -> false (clears fam_in_room).
    DG_CHECK(!state.fam_in_room);
    DG_CHECK_EQ(count_event(door.events, EventType::FamRoomDoorChoice), 1);
    const SearchEvent* choice = first_event(door.events, EventType::FamRoomDoorChoice);
    if (choice != nullptr) {
        DG_CHECK_EQ(choice->a, 1);
        DG_CHECK_EQ(choice->b, 1);
    }

    // Subsequent choice cases belong to the same prompt; restore the gate flag
    // that case 1 consumed (SetFamInRoom false) to exercise cases 2 and 3.
    state.fam_in_room = true;
    state.player_in_fam_room = false;
    door = choose_fam_room_door(catalog, state, 2);
    DG_CHECK(door.ok);
    DG_CHECK(!door.entered_room);
    DG_CHECK(!state.player_in_fam_room);
    DG_CHECK(door.events.size() == 1 && door.events[0].type == EventType::FamRoomDoorChoice);

    door = choose_fam_room_door(catalog, state, 3);
    DG_CHECK(door.ok);
    DG_CHECK(door.ran_event);
    DG_CHECK_EQ(door.event_script, "CS_EVENT_090_00");
    // CS_EVENT_090_00 explicitly calls SetPlayerInFamRoom(bInRoom=True).
    DG_CHECK(state.player_in_fam_room);
    DG_CHECK_EQ(count_event(door.events, EventType::EventScriptTriggered), 1);
    DG_CHECK(events_have_known_rules(door.events));

    // Exit choices.
    state = active_state(catalog);
    state.player_in_fam_room = true;
    state.fam_in_room = true;
    FamRoomExitResult exit = choose_fam_room_exit(catalog, state, 0);
    DG_CHECK(!exit.ok);
    DG_CHECK(!exit.error.empty());
    DG_CHECK(exit.events.empty());
    exit = choose_fam_room_exit(catalog, state, 1);
    DG_CHECK(exit.ok);
    DG_CHECK(exit.exited);
    DG_CHECK(!exit.ran_morning_event);
    DG_CHECK(exit.event_script.empty());
    DG_CHECK(!state.player_in_fam_room);
    DG_CHECK_EQ(count_event(exit.events, EventType::FamRoomExitResolved), 1);
    const SearchEvent* exit_event = first_event(exit.events, EventType::FamRoomExitResolved);
    if (exit_event != nullptr) {
        DG_CHECK_EQ(exit_event->a, 1);
        DG_CHECK_EQ(exit_event->b, 1);
        DG_CHECK_EQ(exit_event->c, 0);
    }

    state.player_in_fam_room = true;
    state.fam_room_morning_talk = true;
    DG_CHECK(state.fam_in_room);
    exit = choose_fam_room_exit(catalog, state, 1);
    DG_CHECK(exit.ok);
    DG_CHECK(exit.ran_morning_event);
    DG_CHECK_EQ(exit.event_script, "CS_EVENT_090_01");
    // CS_EVENT_090_01 calls propertyless SetFamInRoom -> false (U06).
    DG_CHECK(!state.fam_in_room);
    DG_CHECK_EQ(count_event(exit.events, EventType::EventScriptTriggered), 1);
    DG_CHECK(events_have_known_rules(exit.events));

    state.player_in_fam_room = true;
    exit = choose_fam_room_exit(catalog, state, 2);
    DG_CHECK(exit.ok);
    DG_CHECK(!exit.exited);
    DG_CHECK(state.player_in_fam_room);
    DG_CHECK_EQ(count_event(exit.events, EventType::FamRoomExitIgnored), 1);
    DG_CHECK(events_have_known_rules(exit.events));

    // Memo tutorial.
    state = active_state(catalog);
    TutorialResult memo = resolve_fam_room_memo(catalog, state);
    DG_CHECK(memo.ok);
    DG_CHECK_EQ(memo.title_key, "@text:DA_LocalizeTextData_Item:SYS_MEMO_130_TITLE");
    DG_CHECK_EQ(memo.text_key, "@text:DA_LocalizeTextData_Item:SYS_MEMO_130_TEXT");
    DG_CHECK_EQ(count_event(memo.events, EventType::TutorialShown), 1);
    DG_CHECK_EQ(memo.events[0].a, 130);
    DG_CHECK(events_have_known_rules(memo.events));

    // Documents: choice 1 reads and runs END07_00; choice 2 cancels.
    std::vector<SearchEvent> doc_events = resolve_fam_room_documents(catalog, state, 1);
    DG_CHECK_EQ(doc_events.size(), static_cast<std::size_t>(2));
    DG_CHECK(doc_events[0].type == EventType::FamRoomDocumentsChoice);
    DG_CHECK_EQ(doc_events[0].a, 1);
    DG_CHECK_EQ(doc_events[0].b, 1);
    DG_CHECK(doc_events[1].type == EventType::EventScriptTriggered);
    DG_CHECK_EQ(doc_events[1].a, static_cast<int>(ScriptRef::CS_EVENT_END07_00));
    DG_CHECK(events_have_known_rules(doc_events));
    doc_events = resolve_fam_room_documents(catalog, state, 2);
    DG_CHECK_EQ(doc_events.size(), static_cast<std::size_t>(1));
    DG_CHECK(doc_events[0].type == EventType::FamRoomDocumentsChoice);
    DG_CHECK_EQ(doc_events[0].a, 2);
    DG_CHECK_EQ(doc_events[0].b, 0);
    DG_CHECK(events_have_known_rules(doc_events));

    const std::vector<SearchEvent> toilet_events = resolve_door_to_toilet(catalog, state);
    DG_CHECK_EQ(toilet_events.size(), static_cast<std::size_t>(1));
    DG_CHECK(toilet_events[0].type == EventType::UiMessageShown);
    DG_CHECK_EQ(toilet_events[0].a, static_cast<int>(UiMessage::ToiletDoorLocked));
    DG_CHECK(events_have_known_rules(toilet_events));

    std::vector<SearchEvent> tips = resolve_tips_spot(catalog, state);
    DG_CHECK_EQ(tips.size(), static_cast<std::size_t>(1));
    DG_CHECK(tips[0].type == EventType::TipsListShown);
    DG_CHECK_EQ(tips[0].a, 17);
    DG_CHECK_EQ(tips[0].b, 0);
    state.acquired_tips = {"Memo000", "Memo090"};
    tips = resolve_tips_spot(catalog, state);
    DG_CHECK_EQ(tips[0].b, 2);
    DG_CHECK(events_have_known_rules(tips));

    // Key item spot display (re-view is independent of ownership).
    state = active_state(catalog);
    state.owned_key_items.push_back("KEY_SILVER");
    state.ever_acquired_key_items = {"KEY_SILVER", "KEY_GOLD"};
    ItemGetResult item = resolve_key_spot(catalog, state, "KEY_SILVER");
    DG_CHECK(item.ok);
    DG_CHECK_EQ(item.key_item_id, "KEY_SILVER");
    DG_CHECK_EQ(item.image_texture, "T_KEY_I_00_SilverKey");
    DG_CHECK_EQ(item.title_key, "@text:DA_LocalizeTextData_Item:SYS_00KEY_01_00");
    DG_CHECK_EQ(item.description_key, "@text:DA_LocalizeTextData_Item:SYS_00KEY_01_01");
    const SearchEvent* get = first_event(item.events, EventType::ItemGetShown);
    DG_CHECK(get != nullptr);
    if (get != nullptr) {
        DG_CHECK_EQ(get->b, 1);
        DG_CHECK_EQ(get->c, 1);
    }
    DG_CHECK(events_have_known_rules(item.events));

    item = resolve_key_spot(catalog, state, "KEY_GOLD");
    DG_CHECK(item.ok);
    DG_CHECK_EQ(item.image_texture, "T_KEY_I_01_GoldKey");
    DG_CHECK_EQ(item.title_key, "@text:DA_LocalizeTextData_Item:SYS_00KEY_02_00");
    DG_CHECK_EQ(item.description_key, "@text:DA_LocalizeTextData_Item:SYS_00KEY_02_01");
    get = first_event(item.events, EventType::ItemGetShown);
    if (get != nullptr) {
        DG_CHECK_EQ(get->b, 0);
        DG_CHECK_EQ(get->c, 1);
    }

    item = resolve_key_spot(catalog, state, "KEY_GODDESS_FRAGMENT");
    DG_CHECK(item.ok);
    DG_CHECK_EQ(item.image_texture, "T_KEY_I_02_GoddessKey");
    DG_CHECK_EQ(item.title_key, "@text:DA_LocalizeTextData_Item:SYS_00KEY_03_00");
    DG_CHECK_EQ(item.description_key, "@text:DA_LocalizeTextData_Item:SYS_00KEY_03_01");
    get = first_event(item.events, EventType::ItemGetShown);
    if (get != nullptr) {
        DG_CHECK_EQ(get->b, 0);
        DG_CHECK_EQ(get->c, 0);
    }

    item = resolve_key_spot(catalog, state, "KEY_NOPE");
    DG_CHECK(!item.ok);
    DG_CHECK_EQ(item.error, "unknown key item");
}

DG_TEST(door_to_bar_cases_and_end05) {
    const Catalog& catalog = default_catalog();

    SearchState state = active_state(catalog, false);
    DoorToBarResult result = resolve_door_to_bar(catalog, state);
    DG_CHECK(result.ok);
    DG_CHECK_EQ(result.remain_life_case, 0);
    DG_CHECK(!result.end05_script);
    DG_CHECK(result.end05_script_name.empty());
    DG_CHECK_NEAR(result.camera_offset_x, 90.0, 1e-9);
    DG_CHECK_NEAR(result.camera_offset_y, -60.0, 1e-9);
    DG_CHECK_NEAR(result.camera_offset_z, 10.0, 1e-9);
    DG_CHECK_EQ(result.prerender, "T_PRERENDER_TOILET_STAIRS");
    DG_CHECK_EQ(result.bgm, "bgm070");
    DG_CHECK(result.start_main_game);
    DG_CHECK_EQ(result.fam_anim_tags.size(), static_cast<std::size_t>(3));
    DG_CHECK_EQ(result.fam_anim_tags[0], "DA_FamAnim_STANDBY_A_TYPEA_05");
    DG_CHECK_EQ(result.fam_anim_tags[1], "DA_FamAnim_STANDBY_A_TYPEA_02");
    DG_CHECK_EQ(result.fam_anim_tags[2], "DA_FamAnim_STANDBY_A_TYPEA_03");
    DG_CHECK_EQ(result.dialogue_keys.size(), static_cast<std::size_t>(3));
    DG_CHECK_EQ(result.dialogue_keys[0], "@text:DA_LocalizeTextData_Event:EVE_021_020");
    DG_CHECK_EQ(result.dialogue_keys[1], "@text:DA_LocalizeTextData_Event:EVE_021_030");
    DG_CHECK_EQ(result.dialogue_keys[2], "@text:DA_LocalizeTextData_Event:EVE_021_040");
    DG_CHECK(!state.search_active);
    DG_CHECK(!state.suspended_search);
    DG_CHECK(!state.search_resumed);
    DG_CHECK_EQ(result.events.size(), static_cast<std::size_t>(2));
    DG_CHECK(result.events[0].type == EventType::DoorToBarResolved);
    DG_CHECK_EQ(result.events[0].a, 0);
    DG_CHECK_EQ(result.events[0].b, 0);
    DG_CHECK_EQ(result.events[0].c, 3);
    DG_CHECK(result.events[1].type == EventType::StartMainGameRequested);
    DG_CHECK(events_have_known_rules(result.events));

    // RemainLife == 1 (inferred middle case): 2 anims and EVE_022 keys.
    state = active_state(catalog, false);
    state.remain_life = 1;
    result = resolve_door_to_bar(catalog, state);
    DG_CHECK_EQ(result.remain_life_case, 1);
    DG_CHECK_EQ(result.fam_anim_tags.size(), static_cast<std::size_t>(2));
    DG_CHECK_EQ(result.fam_anim_tags[0], "DA_FamAnim_STANDBY_A_TYPEA_02");
    DG_CHECK_EQ(result.fam_anim_tags[1], "DA_FamAnim_STANDBY_A_TYPEA_03");
    DG_CHECK_EQ(result.dialogue_keys.size(), static_cast<std::size_t>(2));
    DG_CHECK_EQ(result.dialogue_keys[0], "@text:DA_LocalizeTextData_Event:EVE_022_020");
    DG_CHECK_EQ(result.dialogue_keys[1], "@text:DA_LocalizeTextData_Event:EVE_022_030");

    // RemainLife >= 2: 3 anims, EVE_023 keys, lose camera offset z=50.
    state = active_state(catalog, true);
    state.remain_life = 2;
    result = resolve_door_to_bar(catalog, state);
    DG_CHECK_EQ(result.remain_life_case, 2);
    DG_CHECK_NEAR(result.camera_offset_z, 50.0, 1e-9);
    DG_CHECK_EQ(result.fam_anim_tags.size(), static_cast<std::size_t>(3));
    DG_CHECK_EQ(result.dialogue_keys.size(), static_cast<std::size_t>(3));
    DG_CHECK_EQ(result.dialogue_keys[0], "@text:DA_LocalizeTextData_Event:EVE_023_030");
    DG_CHECK_EQ(result.dialogue_keys[1], "@text:DA_LocalizeTextData_Event:EVE_023_040");
    DG_CHECK_EQ(result.dialogue_keys[2], "@text:DA_LocalizeTextData_Event:EVE_023_050");
    DG_CHECK_EQ(result.events[0].b, 1);
    DG_CHECK(events_have_known_rules(result.events));

    state.remain_life = 5;
    result = resolve_door_to_bar(catalog, state);
    DG_CHECK_EQ(result.remain_life_case, 2);

    // END05 only for !DemoBuild && TripDeath, and is emitted before resolved.
    state = active_state(catalog, false);
    state.trip_death = true;
    state.demo_build = false;
    result = resolve_door_to_bar(catalog, state);
    DG_CHECK(result.end05_script);
    DG_CHECK_EQ(result.end05_script_name, "CS_EVENT_END05_00");
    DG_CHECK_EQ(result.events.size(), static_cast<std::size_t>(3));
    DG_CHECK(result.events[0].type == EventType::EventScriptTriggered);
    DG_CHECK_EQ(result.events[0].a, static_cast<int>(ScriptRef::CS_EVENT_END05_00));
    DG_CHECK(result.events[1].type == EventType::DoorToBarResolved);
    DG_CHECK(result.events[2].type == EventType::StartMainGameRequested);
    DG_CHECK(events_have_known_rules(result.events));

    // DemoBuild no longer gates END05: the recovered flow emits END05 whenever
    // trip_death is set (only non-trip_death suppresses it).
    state.demo_build = true;
    result = resolve_door_to_bar(catalog, state);
    DG_CHECK(result.end05_script);
    DG_CHECK_EQ(result.end05_script_name, "CS_EVENT_END05_00");
    DG_CHECK_EQ(result.events.size(), static_cast<std::size_t>(3));
    DG_CHECK(result.events[0].type == EventType::EventScriptTriggered);
    DG_CHECK_EQ(count_event(result.events, EventType::EventScriptTriggered), 1);

    state.demo_build = false;
    state.trip_death = false;
    result = resolve_door_to_bar(catalog, state);
    DG_CHECK(!result.end05_script);
    DG_CHECK_EQ(count_event(result.events, EventType::EventScriptTriggered), 0);
}

DG_TEST(generic_interaction_dispatch) {
    const Catalog& catalog = default_catalog();
    RuleHooks hooks;

    SearchState inactive_state = make_initial_state(catalog);
    InteractionOutcome out = execute_interaction(catalog, inactive_state, "Stool", hooks);
    DG_CHECK(!out.ok);
    DG_CHECK(out.deny == InteractDenyReason::SearchInactive);
    DG_CHECK(out.flow == InteractionFlow::None);
    DG_CHECK_EQ(out.error, "SearchInactive");
    DG_CHECK_EQ(count_event(out.events, EventType::InteractDenied), 1);
    DG_CHECK(events_have_known_rules(out.events));

    SearchState state = active_state(catalog);
    out = execute_interaction(catalog, state, "Stool", hooks);
    DG_CHECK(out.ok);
    DG_CHECK(out.deny == InteractDenyReason::None);
    DG_CHECK(out.flow == InteractionFlow::Stool);
    DG_CHECK_EQ(out.spot, "Stool");
    DG_CHECK_EQ(out.script, "CS_Serach_ConfirmFinishSearch");
    DG_CHECK_EQ(count_event(out.events, EventType::StoolBranchChosen), 1);
    DG_CHECK_EQ(count_event(out.events, EventType::InteractResolved), 1);
    DG_CHECK(out.events.back().type == EventType::InteractResolved);
    DG_CHECK_EQ(out.events.back().a, static_cast<int>(InteractionFlow::Stool));
    DG_CHECK_EQ(out.events.back().b, spot_index_of(catalog, "Stool"));
    DG_CHECK_EQ(out.events.back().c, 1);
    DG_CHECK(events_have_known_rules(out.events));

    state = active_state(catalog, true);
    out = execute_interaction(catalog, state, "BookPile", hooks);
    DG_CHECK(!out.ok);
    DG_CHECK(out.deny == InteractDenyReason::AppearOnMismatch);
    DG_CHECK_EQ(out.error, "AppearOnMismatch");
    DG_CHECK_EQ(count_event(out.events, EventType::InteractDenied), 1);
    DG_CHECK_EQ(count_event(out.events, EventType::InteractResolved), 0);

    out = execute_interaction(catalog, state, "ToiletPainting", hooks);
    DG_CHECK(out.ok);
    DG_CHECK(out.flow == InteractionFlow::Painting);
    DG_CHECK_EQ(count_event(out.events, EventType::PaintingFlowResolved), 1);
    DG_CHECK(events_have_known_rules(out.events));
    DG_CHECK(contains_text(state.seen_paintings, "ToiletPainting"));

    state = active_state(catalog);
    out = execute_interaction(catalog, state, "RabbitBox", hooks);
    DG_CHECK(out.ok);
    DG_CHECK(out.flow == InteractionFlow::Rabbit);
    DG_CHECK_EQ(state.coins, 50);
    DG_CHECK_EQ(count_event(out.events, EventType::RabbitFound), 1);
    DG_CHECK_EQ(count_event(out.events, EventType::InteractResolved), 1);
    DG_CHECK(events_have_known_rules(out.events));

    out = execute_interaction(catalog, state, "BackRoomDoor", hooks);
    DG_CHECK(out.ok);
    DG_CHECK(out.flow == InteractionFlow::FamRoomDoor);
    DG_CHECK_EQ(count_event(out.events, EventType::FamRoomDoorLocked), 1);
    DG_CHECK_EQ(count_event(out.events, EventType::InteractResolved), 1);
    DG_CHECK(events_have_known_rules(out.events));

    state = active_state(catalog);
    state.fam_in_room = true;
    state.player_in_fam_room = true;
    state.fam_room_morning_talk = true;
    out = execute_interaction(catalog, state, "FamRoomDoorInside", hooks);
    DG_CHECK(out.ok);
    DG_CHECK(out.flow == InteractionFlow::FamRoomExit);
    DG_CHECK(!state.player_in_fam_room);
    DG_CHECK(!state.fam_in_room); // morning EVENT_090_01 SetFamInRoom(false)
    DG_CHECK_EQ(count_event(out.events, EventType::FamRoomExitResolved), 1);
    DG_CHECK_EQ(count_event(out.events, EventType::EventScriptTriggered), 1);
    DG_CHECK(events_have_known_rules(out.events));

    // Disabled DataAssets (and actor-less Memo/Documents) require an override.
    state = active_state(catalog);
    out = execute_interaction(catalog, state, "DoorToToilet", hooks);
    DG_CHECK(!out.ok);
    DG_CHECK(out.deny == InteractDenyReason::DataAssetDisabled);
    DG_CHECK_EQ(count_event(out.events, EventType::InteractDenied), 1);
    out = execute_interaction(catalog, state, "FamRoomMemo", hooks);
    DG_CHECK(!out.ok);
    DG_CHECK(out.deny == InteractDenyReason::DataAssetDisabled);
    out = execute_interaction(catalog, state, "FamRoomDocuments", hooks);
    DG_CHECK(!out.ok);
    DG_CHECK(out.deny == InteractDenyReason::DataAssetDisabled);

    state.enabled_spots_override = {"DoorToToilet", "FamRoomMemo", "FamRoomDocuments"};
    out = execute_interaction(catalog, state, "DoorToToilet", hooks);
    DG_CHECK(out.ok);
    DG_CHECK(out.flow == InteractionFlow::DoorToToilet);
    DG_CHECK_EQ(out.script, "CS_Search_DoorToToilet");
    DG_CHECK_EQ(count_event(out.events, EventType::UiMessageShown), 1);
    DG_CHECK(events_have_known_rules(out.events));

    out = execute_interaction(catalog, state, "FamRoomMemo", hooks);
    DG_CHECK(out.ok);
    DG_CHECK(out.flow == InteractionFlow::FamRoomMemo);
    DG_CHECK_EQ(out.script, "CS_Search_FamRoomMemo");
    DG_CHECK_EQ(count_event(out.events, EventType::TutorialShown), 1);
    DG_CHECK_EQ(count_event(out.events, EventType::InteractResolved), 1);
    DG_CHECK(events_have_known_rules(out.events));

    out = execute_interaction(catalog, state, "FamRoomDocuments", hooks);
    DG_CHECK(out.ok);
    DG_CHECK(out.flow == InteractionFlow::FamRoomDocuments);
    DG_CHECK_EQ(out.script, "CS_Search_FamRoomDocuments");
    DG_CHECK_EQ(count_event(out.events, EventType::FamRoomDocumentsChoice), 1);
    DG_CHECK_EQ(count_event(out.events, EventType::EventScriptTriggered), 1);
    DG_CHECK(events_have_known_rules(out.events));

    state = active_state(catalog);
    out = execute_interaction(catalog, state, "KeyItemSpot00", hooks);
    DG_CHECK(out.ok);
    DG_CHECK(out.flow == InteractionFlow::KeySpot);
    DG_CHECK_EQ(count_event(out.events, EventType::ItemGetShown), 1);
    DG_CHECK(events_have_known_rules(out.events));

    out = execute_interaction(catalog, state, "SpecialPoint00", hooks);
    DG_CHECK(out.ok);
    DG_CHECK(out.flow == InteractionFlow::KeySpot);
    DG_CHECK_EQ(count_event(out.events, EventType::ItemGetShown), 1);

    out = execute_interaction(catalog, state, "DoorToBar", hooks);
    DG_CHECK(out.ok);
    DG_CHECK(out.flow == InteractionFlow::DoorToBar);
    DG_CHECK_EQ(count_event(out.events, EventType::DoorToBarResolved), 1);
    DG_CHECK(!state.search_active);
    DG_CHECK(events_have_known_rules(out.events));

    // Reward actors without a DataAsset script fall through to Blueprint-only.
    state = active_state(catalog);
    out = execute_interaction(catalog, state, "Gramophone", hooks);
    DG_CHECK(out.ok);
    DG_CHECK(out.flow == InteractionFlow::BlueprintOnly);
    DG_CHECK(out.script.empty());
    DG_CHECK_EQ(count_event(out.events, EventType::InteractBlueprintUnhandled), 1);
    DG_CHECK_EQ(count_event(out.events, EventType::InteractResolved), 1);
    DG_CHECK(events_have_known_rules(out.events));

    out = execute_interaction(catalog, state, "Nope", hooks);
    DG_CHECK(!out.ok);
    DG_CHECK(out.deny == InteractDenyReason::UnknownSpot);
    DG_CHECK_EQ(out.error, "UnknownSpot");
    DG_CHECK(out.flow == InteractionFlow::None);
    DG_CHECK(events_have_known_rules(out.events));

    // Unknown non-empty scripts are rejected with a diagnostic, never guessed.
    Catalog modified = default_catalog();
    for (auto& spot : modified.spots) {
        if (spot.spot_short == "Stool") spot.script = "CS_Custom_Script";
    }
    state = active_state(modified);
    out = execute_interaction(modified, state, "Stool", hooks);
    DG_CHECK(!out.ok);
    DG_CHECK(out.flow == InteractionFlow::None);
    DG_CHECK_EQ(out.script, "CS_Custom_Script");
    DG_CHECK_EQ(out.error, "unsupported interact script: CS_Custom_Script");
    DG_CHECK_EQ(count_event(out.events, EventType::InteractResolved), 1);
    DG_CHECK_EQ(out.events.back().c, 0);
    DG_CHECK(events_have_known_rules(out.events));

    DG_CHECK_EQ(std::string_view(interaction_flow_name(InteractionFlow::FamRoomMemo)),
                "FamRoomMemo");
    DG_CHECK_EQ(std::string_view(interaction_flow_name(InteractionFlow::BlueprintOnly)),
                "BlueprintOnly");
}
