// Session, stool, Fam-talk and bar flow tests for g03.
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

DG_TEST(session_continue_lose_and_win) {
    const Catalog& catalog = default_catalog();
    RuleHooks hooks;
    SearchState state = make_initial_state(catalog);
    ContinueSearchResult cont = continue_search(catalog, state, hooks);
    DG_CHECK(!cont.resumed);
    DG_CHECK(cont.start_main_game);
    DG_CHECK(!state.search_active);
    DG_CHECK_EQ(count_event(cont.events, EventType::StartMainGameRequested), 1);
    DG_CHECK(events_have_known_rules(cont.events));

    state = active_state(catalog);
    state.fam_in_room = true;
    suspend_search(state);
    DG_CHECK(state.suspended_search);
    DG_CHECK(!state.search_active);
    cont = continue_search(catalog, state, hooks);
    DG_CHECK(cont.resumed);
    DG_CHECK(!cont.start_main_game);
    DG_CHECK(state.search_active);
    DG_CHECK(!state.suspended_search);
    DG_CHECK(state.search_resumed);
    const SearchEvent* resumed = first_event(cont.events, EventType::SearchModeResumed);
    DG_CHECK(resumed != nullptr);
    if (resumed != nullptr) {
        DG_CHECK_EQ(resumed->a, 1);
    }
    DG_CHECK(events_have_known_rules(cont.events));

    // The hook can force "start main game" even while suspended.
    state.suspended_search = true;
    state.search_active = false;
    bool hook_reference = false;
    hooks.can_resume_search = [&hook_reference](const SearchState&, bool reference) {
        hook_reference = reference;
        return false;
    };
    cont = continue_search(catalog, state, hooks);
    DG_CHECK(hook_reference);
    DG_CHECK(!cont.resumed);
    DG_CHECK(cont.start_main_game);
    DG_CHECK(!state.search_active);
    DG_CHECK(!state.suspended_search);
    DG_CHECK(!state.search_resumed);
    hooks.can_resume_search = nullptr;

    // Fresh start from lose runs the full puke/lighting sequence.
    SearchState fresh = make_initial_state(catalog);
    StartSearchOutcome lose = start_search_from_lose(catalog, fresh);
    DG_CHECK(lose.ok);
    DG_CHECK(lose.result == SearchResult::Lose);
    DG_CHECK(!lose.resumed);
    DG_CHECK(lose.light_swap);
    DG_CHECK(lose.puke_sequence);
    DG_CHECK(lose.level_up_banner);
    DG_CHECK(lose.fade_in);
    DG_CHECK(lose.fog_lose);
    DG_CHECK(fresh.search_active);
    DG_CHECK(fresh.lose_search);
    DG_CHECK(!fresh.is_won);
    DG_CHECK(fresh.last_result == SearchResult::Lose);
    DG_CHECK_EQ(count_event(lose.events, EventType::SearchModeStarted), 1);
    DG_CHECK(events_have_known_rules(lose.events));
    const SearchEvent* lose_event = first_event(lose.events, EventType::SearchModeStarted);
    if (lose_event != nullptr) {
        DG_CHECK_EQ(lose_event->a, static_cast<int>(SearchResult::Lose));
        DG_CHECK_EQ(lose_event->b, 0);
        DG_CHECK_EQ(lose_event->c, 3);  // bit0 light swap, bit1 fog lose
    }

    // Resumed lose start keeps fog but skips swap/puke/level-up/fade.
    fresh.search_resumed = true;
    lose = start_search_from_lose(catalog, fresh);
    DG_CHECK(lose.ok);
    DG_CHECK(lose.resumed);
    DG_CHECK(!lose.light_swap);
    DG_CHECK(!lose.puke_sequence);
    DG_CHECK(!lose.level_up_banner);
    DG_CHECK(!lose.fade_in);
    DG_CHECK(lose.fog_lose);
    lose_event = first_event(lose.events, EventType::SearchModeStarted);
    DG_CHECK(lose_event != nullptr);
    if (lose_event != nullptr) {
        DG_CHECK_EQ(lose_event->b, 1);
        DG_CHECK_EQ(lose_event->c, 2);
    }

    StartSearchOutcome win = start_search_from_win(catalog, fresh);
    DG_CHECK(win.ok);
    DG_CHECK(win.result == SearchResult::Win);
    DG_CHECK(win.resumed);
    DG_CHECK(fresh.search_active);
    DG_CHECK(!fresh.lose_search);
    DG_CHECK(fresh.is_won);
    DG_CHECK(fresh.last_result == SearchResult::Win);
    DG_CHECK_EQ(count_event(win.events, EventType::SearchModeStarted), 1);
    DG_CHECK(events_have_known_rules(win.events));
}

DG_TEST(stool_branch_order_and_missing_asset) {
    const Catalog& catalog = default_catalog();

    SearchState state = active_state(catalog);
    state.fam_in_room = true;
    StoolOutcome out = resolve_stool_flow(catalog, state);
    DG_CHECK(out.branch == StoolBranch::FamInRoomBlocked);
    DG_CHECK(out.fam_room_blocked);
    DG_CHECK(out.blocking_message == UiMessage::FamRoomStoolBlocked);
    DG_CHECK(out.event_script.empty());
    DG_CHECK(out.script_ref == ScriptRef::Unknown);
    DG_CHECK(!out.missing_asset);
    DG_CHECK_EQ(count_event(out.events, EventType::StoolBranchChosen), 1);
    const SearchEvent* msg = first_event(out.events, EventType::UiMessageShown);
    DG_CHECK(msg != nullptr);
    if (msg != nullptr) {
        DG_CHECK_EQ(msg->a, static_cast<int>(UiMessage::FamRoomStoolBlocked));
    }
    DG_CHECK(events_have_known_rules(out.events));

    // Default branch: normal Fam talk, event_script stays empty per header.
    state = active_state(catalog);
    out = resolve_stool_flow(catalog, state);
    DG_CHECK(out.branch == StoolBranch::FamTalkNormal);
    DG_CHECK(out.event_script.empty());
    DG_CHECK(out.script_ref == ScriptRef::CS_Search_FamTalk_Normal);
    DG_CHECK(!out.missing_asset);
    DG_CHECK(!out.fam_room_blocked);
    DG_CHECK(out.blocking_message == UiMessage::None);
    DG_CHECK_EQ(count_event(out.events, EventType::StoolBranchChosen), 1);
    DG_CHECK_EQ(count_event(out.events, EventType::EventScriptTriggered), 1);
    DG_CHECK(events_have_known_rules(out.events));

    // DemoBuild() is a constant false in the shipped exe, so the historical
    // Event060DemoGoldMissing branch is unreachable even when demo_build is set:
    // gold+silver at level 1 falls through to the silver-L1 event.
    state = active_state(catalog);
    state.demo_build = true;
    state.game_level = 1;
    state.owned_key_items = {"KEY_GOLD", "KEY_SILVER"};
    out = resolve_stool_flow(catalog, state);
    DG_CHECK(out.branch == StoolBranch::Event040SilverLevel1);
    DG_CHECK(!out.missing_asset);
    DG_CHECK_EQ(out.event_script, "CS_EVENT_040_00");
    DG_CHECK(out.script_ref == ScriptRef::CS_EVENT_040_00);
    DG_CHECK_EQ(count_event(out.events, EventType::EventScriptMissing), 0);
    DG_CHECK_EQ(count_event(out.events, EventType::EventScriptTriggered), 1);

    // DemoBuild + gold only at level 1 is also normal fam talk (dead branch).
    state.owned_key_items = {"KEY_GOLD"};
    out = resolve_stool_flow(catalog, state);
    DG_CHECK(out.branch == StoolBranch::FamTalkNormal);
    DG_CHECK(!out.missing_asset);
    DG_CHECK(out.event_script.empty());
    DG_CHECK_EQ(count_event(out.events, EventType::EventScriptMissing), 0);

    // Demo build without gold falls through to silver-L1.
    state.owned_key_items = {"KEY_SILVER"};
    out = resolve_stool_flow(catalog, state);
    DG_CHECK(out.branch == StoolBranch::Event040SilverLevel1);
    DG_CHECK(!out.missing_asset);
    DG_CHECK_EQ(out.event_script, "CS_EVENT_040_00");
    DG_CHECK(out.script_ref == ScriptRef::CS_EVENT_040_00);
    DG_CHECK_EQ(count_event(out.events, EventType::EventScriptTriggered), 1);

    // Gold at level 2 (gold alone at level 1 does not trigger branch 3).
    state = active_state(catalog);
    state.game_level = 1;
    state.owned_key_items = {"KEY_GOLD"};
    out = resolve_stool_flow(catalog, state);
    DG_CHECK(out.branch == StoolBranch::FamTalkNormal);
    state.game_level = 2;
    out = resolve_stool_flow(catalog, state);
    DG_CHECK(out.branch == StoolBranch::Event070GoldLevel2);
    DG_CHECK_EQ(out.event_script, "CS_EVENT_070_00");
    DG_CHECK(out.script_ref == ScriptRef::CS_EVENT_070_00);

    // Level 3 requires both keys.
    state = active_state(catalog);
    state.game_level = 3;
    state.owned_key_items = {"KEY_SILVER"};
    DG_CHECK(resolve_stool_flow(catalog, state).branch == StoolBranch::FamTalkNormal);
    state.owned_key_items.push_back("KEY_GOLD");
    out = resolve_stool_flow(catalog, state);
    DG_CHECK(out.branch == StoolBranch::Event120Level3BothKeys);
    DG_CHECK_EQ(out.event_script, "CS_EVENT_120_00");
    DG_CHECK(out.script_ref == ScriptRef::CS_EVENT_120_00);
    DG_CHECK(events_have_known_rules(out.events));

    DG_CHECK_EQ(std::string_view(stool_branch_name(StoolBranch::FamInRoomBlocked)),
                "FamInRoomBlocked");
    DG_CHECK_EQ(std::string_view(stool_branch_name(StoolBranch::Event120Level3BothKeys)),
                "Event120Level3BothKeys");
}

DG_TEST(fam_talk_bgm_and_choices) {
    SearchState state = make_initial_state(default_catalog());

    DG_CHECK_EQ(select_fam_talk_bgm(state), "bgm150_2");
    state.challenge_bgm_level = 4;
    DG_CHECK_EQ(select_fam_talk_bgm(state), "bgm180");
    state.challenge_bgm_level = 3;
    DG_CHECK_EQ(select_fam_talk_bgm(state), "bgm150_2");
    state.challenge_bgm_level = 2;
    DG_CHECK_EQ(select_fam_talk_bgm(state), "bgm150_2");
    state.challenge_bgm_level = 0;
    state.game_level = 4;
    DG_CHECK_EQ(select_fam_talk_bgm(state), "bgm180");
    state.game_level = 1;
    DG_CHECK_EQ(select_fam_talk_bgm(state), "bgm150_2");
    state.game_level = 4;
    state.challenge_mode = true;
    // ChallengeMode is checked before GameLevel == 4 in the switch order.
    DG_CHECK_EQ(select_fam_talk_bgm(state), "bgm120");
    state.game_level = 1;
    state.challenge_bgm_level = 5;
    DG_CHECK_EQ(select_fam_talk_bgm(state), "bgm120");
    state.challenge_bgm_level = 0;
    DG_CHECK_EQ(select_fam_talk_bgm(state), "bgm120");
    state.challenge_mode = false;
    DG_CHECK_EQ(select_fam_talk_bgm(state), "bgm150_2");

    // Normal mode, drink unused: 3 choices with help on One Drink.
    state = make_initial_state(default_catalog());
    std::vector<FamTalkChoiceOption> options = build_fam_talk_choices(state);
    DG_CHECK_EQ(options.size(), static_cast<std::size_t>(3));
    DG_CHECK(options[0].choice == FamTalkChoice::ChallengeFemme);
    DG_CHECK_EQ(options[0].label_token, "@text:DA_LocalizeTextData_UI:SYS_05BTN_CHO_000");
    DG_CHECK(!options[0].has_help);
    DG_CHECK(options[1].choice == FamTalkChoice::ContinueExploring);
    DG_CHECK_EQ(options[1].label_token, "@text:DA_LocalizeTextData_UI:SYS_05BTN_CHO_010");
    DG_CHECK(options[2].choice == FamTalkChoice::OneDrinkOneChat);
    DG_CHECK_EQ(options[2].label_token, "@text:DA_LocalizeTextData_UI:SYS_05BTN_CHO_020");
    DG_CHECK(options[2].has_help);
    DG_CHECK_EQ(options[2].help_kind, "EBCS_HelpKind::BarDrink");

    state.bar_drink_used = true;
    options = build_fam_talk_choices(state);
    DG_CHECK_EQ(options.size(), static_cast<std::size_t>(2));
    DG_CHECK(find_option(options, FamTalkChoice::OneDrinkOneChat) == nullptr);

    // Challenge mode, no advance flags.
    state = make_initial_state(default_catalog());
    state.challenge_mode = true;
    state.challenge_bgm_level = 4;
    options = build_fam_talk_choices(state);
    DG_CHECK_EQ(options.size(), static_cast<std::size_t>(4));
    DG_CHECK(options[0].choice == FamTalkChoice::ChallengeNextRound);
    DG_CHECK_EQ(options[0].label_token,
                "@text:DA_LocalizeTextData_UI:SYS_DIALOGUE_99inHELL_CHOICE01");
    DG_CHECK(options[1].choice == FamTalkChoice::ContinueExploring);
    DG_CHECK(options[2].choice == FamTalkChoice::OneDrinkOneChat);
    DG_CHECK(options[3].choice == FamTalkChoice::ChangeMood);
    DG_CHECK_EQ(options[3].label_token, "@text:DA_LocalizeTextData_UI:SYS_05BTN_CHO_99");

    state.challenge_can_advance5 = true;
    options = build_fam_talk_choices(state);
    DG_CHECK_EQ(options.size(), static_cast<std::size_t>(5));
    DG_CHECK(options[1].choice == FamTalkChoice::ChallengeAdvance5);
    DG_CHECK_EQ(options[1].label_token,
                "@text:DA_LocalizeTextData_UI:SYS_DIALOGUE_99inHELL_CHOICE02");
    DG_CHECK(options[2].choice == FamTalkChoice::ContinueExploring);
    DG_CHECK(options[3].choice == FamTalkChoice::OneDrinkOneChat);
    DG_CHECK(options[4].choice == FamTalkChoice::ChangeMood);

    state.challenge_can_advance5 = false;
    state.challenge_can_advance10 = true;
    options = build_fam_talk_choices(state);
    DG_CHECK_EQ(options.size(), static_cast<std::size_t>(5));
    DG_CHECK(options[0].choice == FamTalkChoice::ChallengeNextRound);
    DG_CHECK(options[1].choice == FamTalkChoice::ChallengeAdvance10);
    DG_CHECK_EQ(options[1].label_token,
                "@text:DA_LocalizeTextData_UI:SYS_DIALOGUE_99inHELL_CHOICE03");
    DG_CHECK(options[2].choice == FamTalkChoice::ContinueExploring);
    DG_CHECK(options[3].choice == FamTalkChoice::OneDrinkOneChat);
    DG_CHECK(options[4].choice == FamTalkChoice::ChangeMood);

    state.challenge_can_advance5 = true;
    state.challenge_can_advance10 = true;
    state.bar_drink_used = true;
    options = build_fam_talk_choices(state);
    DG_CHECK_EQ(options.size(), static_cast<std::size_t>(5));
    const std::vector<FamTalkChoice> choices = option_choices(options);
    const std::vector<FamTalkChoice> expected = {
        FamTalkChoice::ChallengeNextRound, FamTalkChoice::ChallengeAdvance5,
        FamTalkChoice::ChallengeAdvance10, FamTalkChoice::ContinueExploring,
        FamTalkChoice::ChangeMood};
    DG_CHECK(choices == expected);
    for (const auto& option : options) {
        DG_CHECK(!option.has_help);
        DG_CHECK(option.help_kind.empty());
    }

    DG_CHECK_EQ(std::string_view(fam_talk_choice_name(FamTalkChoice::ChallengeFemme)),
                "ChallengeFemme");
    DG_CHECK_EQ(std::string_view(fam_talk_choice_name(FamTalkChoice::ChangeMood)), "ChangeMood");
    DG_CHECK_EQ(std::string_view(flow_action_name(FlowAction::AdvanceRounds)), "AdvanceRounds");
}

DG_TEST(fam_talk_choice_execution_and_hooks) {
    const Catalog& catalog = default_catalog();
    RuleHooks hooks;

    // Normal Challenge Femme -> StartMainGame.
    SearchState state = active_state(catalog);
    FamTalkChoiceResult choice = execute_fam_talk_choice(catalog, state,
                                                         FamTalkChoice::ChallengeFemme, hooks);
    DG_CHECK(choice.ok);
    DG_CHECK(choice.action == FlowAction::StartMainGame);
    DG_CHECK_EQ(choice.rounds_advanced, 0);
    DG_CHECK_EQ(choice.coins_spent, 0);
    DG_CHECK(!state.search_active);
    DG_CHECK_EQ(count_event(choice.events, EventType::FamTalkChoiceMade), 1);
    DG_CHECK_EQ(count_event(choice.events, EventType::StartMainGameRequested), 1);
    DG_CHECK(events_have_known_rules(choice.events));

    choice = execute_fam_talk_choice(catalog, state, FamTalkChoice::None, hooks);
    DG_CHECK(!choice.ok);
    DG_CHECK(!choice.error.empty());
    DG_CHECK(choice.events.empty());

    // Normal mode rejects challenge-only choices; challenge mode rejects Femme.
    state = active_state(catalog);
    choice = execute_fam_talk_choice(catalog, state, FamTalkChoice::ChangeMood, hooks);
    DG_CHECK(!choice.ok);
    state.challenge_mode = true;
    choice = execute_fam_talk_choice(catalog, state, FamTalkChoice::ChallengeFemme, hooks);
    DG_CHECK(!choice.ok);
    choice = execute_fam_talk_choice(catalog, state, FamTalkChoice::ChallengeAdvance5, hooks);
    DG_CHECK(!choice.ok);
    DG_CHECK(state.search_active);

    // Next round calls the advance policy hook with rounds_requested == 0.
    state = active_state(catalog);
    state.challenge_mode = true;
    state.coins = 500;
    int seen_request = -1;
    ChallengeAdvancePolicy seen_reference;
    hooks.challenge_advance = [&seen_request, &seen_reference](const SearchState&,
                                                               int rounds_requested,
                                                               const ChallengeAdvancePolicy& ref) {
        seen_request = rounds_requested;
        seen_reference = ref;
        return ChallengeAdvancePolicy{3, 120};
    };
    choice = execute_fam_talk_choice(catalog, state, FamTalkChoice::ChallengeNextRound, hooks);
    DG_CHECK(choice.ok);
    DG_CHECK(choice.action == FlowAction::StartMainGame);
    DG_CHECK_EQ(seen_request, 0);
    DG_CHECK_EQ(seen_reference.rounds, 0);
    DG_CHECK_EQ(seen_reference.coin_cost, 0);
    DG_CHECK_EQ(choice.coins_spent, 120);
    DG_CHECK_EQ(choice.rounds_advanced, 3);
    DG_CHECK_EQ(state.coins, 380);
    DG_CHECK_EQ(state.challenge_rounds_advanced, 3);
    DG_CHECK(!state.search_active);
    DG_CHECK_EQ(count_event(choice.events, EventType::CoinSpent), 1);
    DG_CHECK_EQ(count_event(choice.events, EventType::ChallengeRoundsAdvanced), 1);
    DG_CHECK_EQ(count_event(choice.events, EventType::StartMainGameRequested), 1);
    DG_CHECK(events_have_known_rules(choice.events));
    hooks.challenge_advance = nullptr;

    // Advance 5 reference policy: 5 rounds for 400 coins at the final level
    // (AdvanceChallengeRounds 0x144e13590 gates require level == max_level).
    state = active_state(catalog);
    state.challenge_mode = true;
    state.challenge_can_advance5 = true;
    state.game_level = 5;
    state.level_win_count = 0;
    state.coins = 400;
    choice = execute_fam_talk_choice(catalog, state, FamTalkChoice::ChallengeAdvance5, hooks);
    DG_CHECK(choice.ok);
    DG_CHECK(choice.action == FlowAction::AdvanceRounds);
    DG_CHECK_EQ(choice.coins_spent, 400);
    DG_CHECK_EQ(choice.rounds_advanced, 5);
    DG_CHECK_EQ(state.coins, 0);
    DG_CHECK_EQ(state.level_win_count, 5);
    DG_CHECK_EQ(state.challenge_rounds_advanced, 5);
    DG_CHECK(!state.search_active);
    const SearchEvent* spent = first_event(choice.events, EventType::CoinSpent);
    DG_CHECK(spent != nullptr);
    if (spent != nullptr) {
        DG_CHECK_EQ(spent->a, 400);
        DG_CHECK_EQ(spent->b, 0);
    }
    const SearchEvent* advanced = first_event(choice.events, EventType::ChallengeRoundsAdvanced);
    DG_CHECK(advanced != nullptr);
    if (advanced != nullptr) {
        DG_CHECK_EQ(advanced->a, 5);
        DG_CHECK_EQ(advanced->b, 5);
        DG_CHECK_EQ(advanced->c, 400);
    }
    DG_CHECK(events_have_known_rules(choice.events));

    // Insufficient coins rejects before mutating state or emitting events.
    state = active_state(catalog);
    state.challenge_mode = true;
    state.challenge_can_advance5 = true;
    state.coins = 399;
    choice = execute_fam_talk_choice(catalog, state, FamTalkChoice::ChallengeAdvance5, hooks);
    DG_CHECK(!choice.ok);
    DG_CHECK(choice.action == FlowAction::AdvanceRounds);
    DG_CHECK(choice.error.find("insufficient coins") != std::string::npos);
    DG_CHECK(choice.events.empty());
    DG_CHECK_EQ(state.coins, 399);
    DG_CHECK_EQ(state.challenge_rounds_advanced, 0);
    DG_CHECK(state.search_active);

    // Inline native gates reject outside the final level with no mutation and
    // expose the failed gate reason.
    state = active_state(catalog);
    state.challenge_mode = true;
    state.challenge_can_advance5 = true;
    state.game_level = 4;
    state.coins = 400;
    choice = execute_fam_talk_choice(catalog, state, FamTalkChoice::ChallengeAdvance5, hooks);
    DG_CHECK(!choice.ok);
    DG_CHECK(choice.action == FlowAction::AdvanceRounds);
    DG_CHECK(choice.error.find("not_max_level") != std::string::npos);
    DG_CHECK(choice.events.empty());
    DG_CHECK_EQ(state.coins, 400);
    DG_CHECK_EQ(state.level_win_count, 0);
    DG_CHECK_EQ(state.challenge_rounds_advanced, 0);
    DG_CHECK(state.search_active);

    // Win-count gate: (win+1)+N <= required_wins (99).
    state = active_state(catalog);
    state.challenge_mode = true;
    state.challenge_can_advance5 = true;
    state.game_level = 5;
    state.level_win_count = 95;
    state.coins = 400;
    choice = execute_fam_talk_choice(catalog, state, FamTalkChoice::ChallengeAdvance5, hooks);
    DG_CHECK(!choice.ok);
    DG_CHECK(choice.error.find("exceeds_required_wins") != std::string::npos);
    DG_CHECK_EQ(state.coins, 400);
    DG_CHECK_EQ(state.level_win_count, 95);
    DG_CHECK(state.search_active);

    // Advance 10 reference policy and hook override.
    state = active_state(catalog);
    state.challenge_mode = true;
    state.challenge_can_advance10 = true;
    state.game_level = 5;
    state.level_win_count = 0;
    state.coins = 800;
    choice = execute_fam_talk_choice(catalog, state, FamTalkChoice::ChallengeAdvance10, hooks);
    DG_CHECK(choice.ok);
    DG_CHECK_EQ(choice.coins_spent, 800);
    DG_CHECK_EQ(choice.rounds_advanced, 10);
    DG_CHECK_EQ(state.coins, 0);
    DG_CHECK_EQ(state.level_win_count, 10);
    DG_CHECK_EQ(state.challenge_rounds_advanced, 10);

    state = active_state(catalog);
    state.challenge_mode = true;
    state.challenge_can_advance10 = true;
    state.coins = 60;
    seen_request = -1;
    hooks.challenge_advance = [&seen_request](const SearchState&, int rounds_requested,
                                              const ChallengeAdvancePolicy& ref) {
        seen_request = rounds_requested;
        DG_CHECK_EQ(ref.rounds, 10);
        DG_CHECK_EQ(ref.coin_cost, 800);
        return ChallengeAdvancePolicy{2, 50};
    };
    choice = execute_fam_talk_choice(catalog, state, FamTalkChoice::ChallengeAdvance10, hooks);
    DG_CHECK_EQ(seen_request, 10);
    DG_CHECK(choice.ok);
    DG_CHECK_EQ(choice.coins_spent, 50);
    DG_CHECK_EQ(choice.rounds_advanced, 2);
    DG_CHECK_EQ(state.coins, 10);
    DG_CHECK_EQ(state.challenge_rounds_advanced, 2);
    hooks.challenge_advance = nullptr;

    // Continue Exploring leaves search active; no state change.
    state = active_state(catalog);
    state.challenge_mode = true;
    choice = execute_fam_talk_choice(catalog, state, FamTalkChoice::ContinueExploring, hooks);
    DG_CHECK(choice.ok);
    DG_CHECK(choice.action == FlowAction::ContinueExploring);
    DG_CHECK(state.search_active);
    DG_CHECK_EQ(choice.events.size(), static_cast<std::size_t>(1));
    DG_CHECK(choice.events[0].type == EventType::FamTalkChoiceMade);

    // One Drink, One Chat runs the bar drink flow once.
    state = active_state(catalog);
    choice = execute_fam_talk_choice(catalog, state, FamTalkChoice::OneDrinkOneChat, hooks);
    DG_CHECK(choice.ok);
    DG_CHECK(choice.action == FlowAction::RunBarDrink);
    DG_CHECK(state.bar_drink_used);
    DG_CHECK_EQ(state.bar_drink_count, 1);
    DG_CHECK_EQ(count_event(choice.events, EventType::BarDrinkConsumed), 1);
    DG_CHECK_EQ(count_event(choice.events, EventType::BarTalkCaseSelected), 1);
    DG_CHECK(events_have_known_rules(choice.events));
    choice = execute_fam_talk_choice(catalog, state, FamTalkChoice::OneDrinkOneChat, hooks);
    DG_CHECK(!choice.ok);
    DG_CHECK_EQ(state.bar_drink_count, 1);

    // Change the Mood only opens the prompt action (level applied separately).
    state = active_state(catalog);
    state.challenge_mode = true;
    state.challenge_bgm_level = 4;
    choice = execute_fam_talk_choice(catalog, state, FamTalkChoice::ChangeMood, hooks);
    DG_CHECK(choice.ok);
    DG_CHECK(choice.action == FlowAction::ChangeMoodPrompt);
    DG_CHECK_EQ(choice.events.size(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(state.challenge_bgm_level, 4);

    // apply_challenge_mood writes only ChallengeBGMLevel (1..5).
    DG_CHECK(!apply_challenge_mood(catalog, state, 0));
    DG_CHECK(!apply_challenge_mood(catalog, state, 6));
    DG_CHECK_EQ(state.challenge_bgm_level, 4);
    for (int level = 1; level <= 5; ++level) {
        DG_CHECK(apply_challenge_mood(catalog, state, level));
        DG_CHECK_EQ(state.challenge_bgm_level, level);
        DG_CHECK(state.challenge_mode);
    }
    state.challenge_mode = false;
    DG_CHECK(apply_challenge_mood(catalog, state, 2));
    DG_CHECK(!state.challenge_mode);
}

DG_TEST(bar_talk_cases_and_drink) {
    const Catalog& catalog = default_catalog();
    const BarTalkCase& empty = bar_talk_case_info(0);
    DG_CHECK_EQ(empty.case_index, 0);
    DG_CHECK_EQ(empty.line_count, 0);
    DG_CHECK_EQ(bar_talk_case_info(13).case_index, 0);
    DG_CHECK_EQ(bar_talk_case_info(-1).case_index, 0);

    const int expected_lines[13] = {0, 26, 24, 54, 52, 38, 30, 28, 28, 26, 26, 24, 0};
    for (int i = 1; i <= 12; ++i) {
        const BarTalkCase& info = bar_talk_case_info(i);
        DG_CHECK_EQ(info.case_index, i);
        DG_CHECK_EQ(info.line_count, expected_lines[i]);
        DG_CHECK(!info.condition_summary.empty());
        if (i == 12) {
            DG_CHECK(info.dialogue_prefix.empty());
        } else {
            DG_CHECK(!info.dialogue_prefix.empty());
        }
    }
    DG_CHECK(bar_talk_case_info(1).requires_lust_tip);
    DG_CHECK(!bar_talk_case_info(2).requires_lust_tip);
    DG_CHECK(bar_talk_case_info(10).requires_lust_tip);
    DG_CHECK_EQ(bar_talk_case_info(1).dialogue_prefix, "BAR_TALK_PHASE030");
    DG_CHECK_EQ(bar_talk_case_info(6).dialogue_prefix, "BAR_TALK_PHASE020");
    DG_CHECK_EQ(bar_talk_case_info(4).dialogue_prefix, "BAR_TALK_PHASE000");
    DG_CHECK_EQ(bar_talk_case_info(5).dialogue_prefix, "BAR_TALK_PHASE010");

    SearchState state = make_initial_state(catalog);
    DG_CHECK_EQ(select_bar_talk_case(catalog, state), 4);
    state.game_level = 2;
    DG_CHECK_EQ(select_bar_talk_case(catalog, state), 5);

    // Level 3 matrix: Memo010 x EverAcquired(KEY_SILVER).
    state.game_level = 3;
    DG_CHECK_EQ(select_bar_talk_case(catalog, state), 9);
    state.acquired_tips.push_back("Memo010");
    DG_CHECK_EQ(select_bar_talk_case(catalog, state), 8);
    state.ever_acquired_key_items.push_back("KEY_SILVER");
    DG_CHECK_EQ(select_bar_talk_case(catalog, state), 6);
    DG_CHECK(!state.owns_key_item("KEY_SILVER"));
    state.acquired_tips.clear();
    DG_CHECK_EQ(select_bar_talk_case(catalog, state), 7);

    state.game_level = 4;
    DG_CHECK_EQ(select_bar_talk_case(catalog, state), 11);
    state.acquired_tips.push_back("LustSoul");
    DG_CHECK_EQ(select_bar_talk_case(catalog, state), 10);
    state.game_level = 5;
    DG_CHECK_EQ(select_bar_talk_case(catalog, state), 12);
    state.game_level = 99;
    DG_CHECK_EQ(select_bar_talk_case(catalog, state), 12);

    state = make_initial_state(catalog);
    state.challenge_mode = true;
    state.fam_table_level = 3;
    DG_CHECK_EQ(select_bar_talk_case(catalog, state), 3);
    state.fam_table_level = 4;
    DG_CHECK_EQ(select_bar_talk_case(catalog, state), 2);
    state.acquired_tips.push_back("LustSoul");
    DG_CHECK_EQ(select_bar_talk_case(catalog, state), 1);

    // Bar drink updates state, emits trace events, and preserves the recovered
    // literal glass label "1" (sole Base FText source_string, U16).
    state = make_initial_state(catalog);
    BarDrinkResult drink = perform_bar_drink(catalog, state);
    DG_CHECK_EQ(drink.glass_drink_id, 10);
    DG_CHECK(!drink.already_used_before);
    DG_CHECK_EQ(drink.bar_drink_count, 1);
    DG_CHECK_EQ(drink.glass_label, "1");
    DG_CHECK(state.bar_drink_used);
    DG_CHECK_EQ(state.bar_drink_count, 1);
    const SearchEvent* consumed = first_event(drink.events, EventType::BarDrinkConsumed);
    DG_CHECK(consumed != nullptr);
    if (consumed != nullptr) {
        DG_CHECK_EQ(consumed->a, 10);
        DG_CHECK_EQ(consumed->b, 0);
        DG_CHECK_EQ(consumed->c, 1);
    }
    const SearchEvent* talk = first_event(drink.events, EventType::BarTalkCaseSelected);
    DG_CHECK(talk != nullptr);
    if (talk != nullptr) {
        DG_CHECK_EQ(talk->a, 4);
        DG_CHECK_EQ(talk->b, 52);
        DG_CHECK_EQ(talk->c, 0);
    }
    DG_CHECK(events_have_known_rules(drink.events));

    drink = perform_bar_drink(catalog, state);
    DG_CHECK(drink.already_used_before);
    DG_CHECK_EQ(drink.bar_drink_count, 2);
    DG_CHECK_EQ(state.bar_drink_count, 2);
    consumed = first_event(drink.events, EventType::BarDrinkConsumed);
    DG_CHECK(consumed != nullptr);
    if (consumed != nullptr) {
        DG_CHECK_EQ(consumed->b, 1);
        DG_CHECK_EQ(consumed->c, 2);
    }
}

DG_TEST(bar_drink_voice_cases) {
    SearchState state = make_initial_state(default_catalog());
    BarDrinkVoiceInfo info = bar_drink_voice_info(state);
    DG_CHECK_EQ(info.cheers_case, 3);
    DG_CHECK_EQ(info.drink_voice_case, 3);
    DG_CHECK_NEAR(info.drink_log_delay_seconds, 1.98, 1e-9);
    DG_CHECK_EQ(info.cheers_keys.size(), static_cast<std::size_t>(3));
    DG_CHECK_EQ(info.drink_keys.size(), static_cast<std::size_t>(2));
    DG_CHECK_EQ(info.cheers_keys[0],
                "@text:DA_LocalizeTextData_Battle:BATTLE_CHEERS_PHASE000_000");
    DG_CHECK_EQ(info.cheers_keys[2],
                "@text:DA_LocalizeTextData_Battle:BATTLE_CHEERS_PHASE000_020");
    DG_CHECK_EQ(info.drink_keys[0],
                "@text:DA_LocalizeTextData_Battle:BATTLE_D-HIGH_PHASE000_020");
    DG_CHECK_EQ(info.drink_keys[1],
                "@text:DA_LocalizeTextData_Battle:BATTLE_D-HIGH_PHASE000_030");

    // Normal level 4: voice case 2, high clips, 3.18 s log delay.
    state.game_level = 4;
    info = bar_drink_voice_info(state);
    DG_CHECK_EQ(info.cheers_case, 2);
    DG_CHECK_EQ(info.drink_voice_case, 2);
    DG_CHECK_NEAR(info.drink_log_delay_seconds, 3.18, 1e-9);
    DG_CHECK_EQ(info.cheers_keys.size(), static_cast<std::size_t>(2));
    DG_CHECK_EQ(info.cheers_keys[0],
                "@text:DA_LocalizeTextData_Battle:BATTLE_CHEERS_PHASE040_040");
    DG_CHECK_EQ(info.cheers_keys[1],
                "@text:DA_LocalizeTextData_Battle:BATTLE_CHEERS_PHASE040_050");
    DG_CHECK_EQ(info.drink_keys[0],
                "@text:DA_LocalizeTextData_Battle:BATTLE_D-HIGH_PHASE040_020");
    DG_CHECK_EQ(info.drink_keys[1],
                "@text:DA_LocalizeTextData_Battle:BATTLE_D-HIGH_PHASE040_030");

    // Challenge mode with FamTableLevel >= 4: voice case 1, 1.98 s delay.
    state = make_initial_state(default_catalog());
    state.challenge_mode = true;
    state.game_level = 4;  // challenge suppresses the normal-level-4 delay branch
    state.fam_table_level = 4;
    info = bar_drink_voice_info(state);
    DG_CHECK_EQ(info.cheers_case, 1);
    DG_CHECK_EQ(info.drink_voice_case, 1);
    DG_CHECK_NEAR(info.drink_log_delay_seconds, 1.98, 1e-9);
    DG_CHECK_EQ(info.cheers_keys[0],
                "@text:DA_LocalizeTextData_Battle:BATTLE_CHEERS_PHASE040_040");
    DG_CHECK_EQ(info.drink_keys[0],
                "@text:DA_LocalizeTextData_Battle:BATTLE_D-HIGH_PHASE040_020");
    state.fam_table_level = 3;
    info = bar_drink_voice_info(state);
    DG_CHECK_EQ(info.cheers_case, 3);
    DG_CHECK_EQ(info.drink_voice_case, 3);
    DG_CHECK_NEAR(info.drink_log_delay_seconds, 1.98, 1e-9);
    DG_CHECK_EQ(info.cheers_keys.size(), static_cast<std::size_t>(3));
}
