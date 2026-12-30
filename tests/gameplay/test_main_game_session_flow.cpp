// r15 map-entry, turn-loop and state-transition flow tests.
#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "gameplay/bar_rules.h"
#include "gameplay/main_game_session.h"
#include "gameplay_test_runner.h"
#include "session_test_helpers.h"
#include "test_harness.h"

namespace bar = dg::gameplay::bar;
using namespace dg::gameplay::session;
using namespace dg::test::session_helpers;

namespace {

int first_trace_index(const SessionContext& ctx, std::string_view action,
                      std::string_view state_sub = {}, std::string_view detail_sub = {}) {
    for (std::size_t i = 0; i < ctx.trace.size(); ++i) {
        const SessionTraceEntry& entry = ctx.trace[i];
        if (entry.action != action) {
            continue;
        }
        if (!state_sub.empty() && entry.state.find(state_sub) == std::string::npos) {
            continue;
        }
        if (!detail_sub.empty() && entry.detail.find(detail_sub) == std::string::npos) {
            continue;
        }
        return static_cast<int>(i);
    }
    return -1;
}

bool script_call_async(const MemoryScriptRunner& runner, std::string_view script, bool& found) {
    found = false;
    for (const MemoryScriptRunner::Call& call : runner.calls()) {
        if (call.script == script) {
            found = true;
            return call.async;
        }
    }
    return false;
}

}  // namespace

DG_TEST(r15_map_entry_new_game_sync_and_trace) {
    Rig rig;
    rig.progress->set_b_start_new_game(true);
    rig.session.enter_from_map(rig.machine, "From=NewGame?");
    rig.step();

    const SessionContext& ctx = rig.ctx();
    DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
    DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
    DG_CHECK(ctx.map_active);
    DG_CHECK(ctx.map_entered);
    DG_CHECK_EQ(ctx.map_options, std::string("From=NewGame?"));
    DG_CHECK(ctx.entry_mode == MapEntryMode::NewGame);
    DG_CHECK(ctx.b_is_event_scene);
    DG_CHECK(ctx.start_game_phase_started);
    DG_CHECK(!ctx.awaiting_start_game_phase);
    DG_CHECK(!rig.progress->b_start_new_game());
    DG_CHECK_EQ(ctx.running_scripts, 0);
    DG_CHECK_EQ(ctx.round_index, 1);
    DG_CHECK(ctx.active_state == StateIndex::PlayDrinkToBoard);
    DG_CHECK(ctx.current_phase == GamePhase::MainGameTurn);
    DG_CHECK_EQ(ctx.current_tick, 1ULL);

    DG_CHECK(trace_has(ctx, "map_enter", "MapEntry", "options=From=NewGame?"));
    DG_CHECK(trace_has(ctx, "begin_play", "MapEntry", "StartCameraFade+WB_SharedDialogue"));
    DG_CHECK(trace_has(ctx, "from_option", "MapEntry", "From=NewGame branch=NewGame"));
    DG_CHECK(trace_has(ctx, "script", "MapEntry", "CS_EVENT_000_00 async"));
    DG_CHECK(trace_has(ctx, "script_completed", "MapEntry", "CS_EVENT_000_00"));
    DG_CHECK(trace_has(ctx, "clear_start_new_game", "MapEntry",
                       "OnCompleted CS_EVENT_000_00 bStartNewGame=false"));
    DG_CHECK(trace_has(ctx, "start_game_phase", "MapEntry",
                       "BCS_MainGameSubsystem::StartGamePhase 0x144dd6b90 -> OnStartGamePhase"));
    DG_CHECK(trace_has(ctx, "enter", "Start"));
    DG_CHECK(trace_has(ctx, "init", "Start", "round_index=1 max_alcohol=14 event_scene=true"));
    DG_CHECK(trace_has(ctx, "activate_effect", "Start", "GA_MainGame_UpdateDrunkEffect"));
    DG_CHECK(trace_has(ctx, "run_by_event", "Start", "bIsEventScene=true"));
    DG_CHECK(trace_has(ctx, "script", "Start", "CS_Battle_Start sync"));
    DG_CHECK(trace_has(ctx, "script_completed", "Start", "CS_Battle_Start"));
    DG_CHECK(trace_has(ctx, "transition", "Start", "to=PlayDrinkToBoard T01"));
    DG_CHECK(trace_has(ctx, "enter", "PlayDrinkToBoard"));
    DG_CHECK(trace_has(ctx, "variable", "PlayDrinkToBoard", "RerollCost=10"));
    DG_CHECK(trace_has(ctx, "script", "PlayDrinkToBoard", "CS_Battle_Bottle_Wait_Select sync"));
    DG_CHECK(trace_has(ctx, "wait", "PlayDrinkToBoard", "bottle_select"));

    const int map_enter = first_trace_index(ctx, "map_enter", "MapEntry");
    const int begin_play = first_trace_index(ctx, "begin_play", "MapEntry");
    const int from_option = first_trace_index(ctx, "from_option", "MapEntry");
    const int event_script = first_trace_index(ctx, "script", "MapEntry", "CS_EVENT_000_00");
    const int event_completed =
        first_trace_index(ctx, "script_completed", "MapEntry", "CS_EVENT_000_00");
    const int clear_start = first_trace_index(ctx, "clear_start_new_game", "MapEntry");
    const int start_phase = first_trace_index(ctx, "start_game_phase", "MapEntry");
    const int enter_start = first_trace_index(ctx, "enter", "Start");
    const int t01 = first_trace_index(ctx, "transition", "Start", "T01");
    const int enter_play = first_trace_index(ctx, "enter", "PlayDrinkToBoard");
    DG_CHECK(map_enter >= 0 && map_enter < begin_play);
    DG_CHECK(begin_play < from_option && from_option < event_script);
    DG_CHECK(event_script < event_completed && event_completed < clear_start);
    DG_CHECK(clear_start < start_phase && start_phase < enter_start);
    DG_CHECK(enter_start < t01 && t01 < enter_play);

    DG_CHECK_EQ(rig.scripts->calls().size(), static_cast<std::size_t>(3));
    if (rig.scripts->calls().size() == 3) {
        DG_CHECK_EQ(rig.scripts->calls()[0].script, std::string("CS_EVENT_000_00"));
        DG_CHECK(rig.scripts->calls()[0].async);
        DG_CHECK_EQ(rig.scripts->calls()[1].script, std::string("CS_Battle_Start"));
        DG_CHECK(!rig.scripts->calls()[1].async);
        DG_CHECK_EQ(rig.scripts->calls()[2].script,
                    std::string("CS_Battle_Bottle_Wait_Select"));
        DG_CHECK(!rig.scripts->calls()[2].async);
    }
    DG_CHECK_EQ(rig.presentation->events().size(), static_cast<std::size_t>(3));
    DG_CHECK(rig.presentation->has("camera_fade", "1.00"));
    DG_CHECK(rig.presentation->has("show_widget", "WB_SharedDialogue"));
    DG_CHECK(rig.presentation->has("show_widget", "WB_MainGame"));
}

DG_TEST(r15_map_entry_new_game_deferred_async) {
    Rig rig(SessionDependencies{}, false);
    rig.progress->set_b_start_new_game(true);
    rig.session.enter_from_map(rig.machine, "From=NewGame?");
    rig.step();

    DG_CHECK_EQ(top_name(rig), std::string("MapEntry"));
    DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
    DG_CHECK(rig.ctx().awaiting_start_game_phase);
    DG_CHECK(!rig.ctx().start_game_phase_started);
    DG_CHECK_EQ(rig.ctx().running_scripts, 1);
    DG_CHECK_EQ(rig.ctx().last_script, std::string("CS_EVENT_000_00"));
    DG_CHECK_EQ(rig.scripts->pending_count(), static_cast<std::size_t>(1));
    DG_CHECK(rig.progress->b_start_new_game());
    DG_CHECK(!has_transition(rig.ctx(), "T01"));
    DG_CHECK_EQ(trace_count(rig.ctx(), "start_game_phase"), 0);

    rig.session.pump(rig.machine);
    DG_CHECK(!rig.ctx().awaiting_start_game_phase);
    DG_CHECK(rig.ctx().start_game_phase_started);
    DG_CHECK_EQ(rig.ctx().running_scripts, 0);
    DG_CHECK_EQ(rig.ctx().last_script_completed, std::string("CS_EVENT_000_00"));
    DG_CHECK_EQ(rig.scripts->pending_count(), static_cast<std::size_t>(0));
    DG_CHECK(!rig.progress->b_start_new_game());
    DG_CHECK_EQ(rig.machine.pending_transition_count(), static_cast<std::size_t>(1));
    DG_CHECK(!has_transition(rig.ctx(), "T01"));
    DG_CHECK_EQ(trace_count(rig.ctx(), "clear_start_new_game"), 1);
    DG_CHECK_EQ(trace_count(rig.ctx(), "start_game_phase"), 1);
    DG_CHECK_EQ(top_name(rig), std::string("MapEntry"));

    rig.session.pump(rig.machine);
    DG_CHECK_EQ(rig.machine.pending_transition_count(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(trace_count(rig.ctx(), "clear_start_new_game"), 1);
    DG_CHECK_EQ(trace_count(rig.ctx(), "start_game_phase"), 1);
    DG_CHECK_EQ(top_name(rig), std::string("MapEntry"));

    rig.step();
    DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
    DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
    DG_CHECK(has_transition(rig.ctx(), "T01"));
    DG_CHECK_EQ(rig.ctx().round_index, 1);
    DG_CHECK_EQ(trace_count(rig.ctx(), "start_game_phase"), 1);
    DG_CHECK(trace_has(rig.ctx(), "script_completed", "Start", "CS_Battle_Start"));
}

DG_TEST(r15_map_entry_continue_and_direct_branches) {
    {
        Rig rig;
        rig.progress->set_b_start_new_game(true);
        rig.session.enter_from_map(rig.machine, "From=Continue?");
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK(ctx.entry_mode == MapEntryMode::Continue);
        DG_CHECK(!ctx.b_is_event_scene);
        DG_CHECK(rig.progress->b_start_new_game());
        DG_CHECK(rig.scripts->has_call("CS_Search_Continue"));
        DG_CHECK(!rig.scripts->has_call("CS_EVENT_000_00"));
        bool found = false;
        const bool async = script_call_async(*rig.scripts, "CS_Search_Continue", found);
        DG_CHECK(found);
        DG_CHECK(!async);
        DG_CHECK(trace_has(ctx, "script", "MapEntry", "CS_Search_Continue sync"));
        DG_CHECK(trace_has(ctx, "script_completed", "MapEntry", "CS_Search_Continue"));
        DG_CHECK_EQ(trace_count(ctx, "clear_start_new_game"), 0);
        DG_CHECK(trace_has(ctx, "init", "Start", "event_scene=false"));
        DG_CHECK(trace_has(ctx, "run", "Start", "bIsEventScene=false"));
        DG_CHECK(!trace_has(ctx, "run_by_event", "Start"));
        DG_CHECK(has_transition(ctx, "T01"));
        DG_CHECK_EQ(rig.scripts->calls().size(), static_cast<std::size_t>(3));
    }

    struct Case {
        const char* options;
        const char* expected_from_detail;
    };
    const Case cases[] = {
        {"", "From=<absent> branch=Direct/StartGamePhase"},
        {"From=Bogus?", "From=Bogus branch=Direct/StartGamePhase"},
        {"Other=1?", "From=<absent> branch=Direct/StartGamePhase"},
    };
    for (const Case& item : cases) {
        Rig rig;
        rig.progress->set_b_start_new_game(true);
        rig.session.enter_from_map(rig.machine, item.options);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK(ctx.entry_mode == MapEntryMode::Direct);
        DG_CHECK(!ctx.b_is_event_scene);
        DG_CHECK(!rig.scripts->has_call("CS_EVENT_000_00"));
        DG_CHECK(!rig.scripts->has_call("CS_Search_Continue"));
        DG_CHECK(trace_has(ctx, "direct_entry", "MapEntry",
                           "From absent/other -> StartGamePhase"));
        DG_CHECK(trace_has(ctx, "from_option", "MapEntry", item.expected_from_detail));
        DG_CHECK(trace_has(ctx, "init", "Start", "event_scene=false"));
        DG_CHECK(trace_has(ctx, "run", "Start", "bIsEventScene=false"));
        DG_CHECK(has_transition(ctx, "T01"));
        DG_CHECK_EQ(rig.scripts->calls().size(), static_cast<std::size_t>(2));
    }
}

DG_TEST(r15_install_and_enter_state_entrypoints) {
    {
        Rig rig;
        rig.session.install(rig.machine);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK(ctx.map_active);
        DG_CHECK(!ctx.map_entered);
        DG_CHECK(ctx.start_game_phase_started);
        DG_CHECK(!ctx.awaiting_start_game_phase);
        DG_CHECK(!trace_has(ctx, "map_enter"));
        DG_CHECK(!trace_has(ctx, "start_game_phase"));
        DG_CHECK(has_transition(ctx, "T01"));
        DG_CHECK_EQ(rig.scripts->calls().size(), static_cast<std::size_t>(2));
        DG_CHECK(rig.scripts->has_call("CS_Battle_Start"));
        DG_CHECK(rig.scripts->has_call("CS_Battle_Bottle_Wait_Select"));
    }
    {
        Rig rig;
        rig.session.enter_state(rig.machine, StateIndex::FirstCheers);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("1stCheers"));
        DG_CHECK(ctx.active_state == StateIndex::FirstCheers);
        DG_CHECK(ctx.current_phase == GamePhase::MainGameFirstRound);
        DG_CHECK(!ctx.map_entered);
        DG_CHECK(!trace_has(ctx, "map_enter"));
        DG_CHECK(trace_has(ctx, "enter", "1stCheers"));
        DG_CHECK(trace_has(ctx, "tag", "1stCheers", "Bacchus.MainGame.Camera.Mode.Near"));
        DG_CHECK(trace_has(ctx, "camera_mode", "1stCheers", "Near"));
        DG_CHECK_EQ(ctx.first_cheers_index, -1);
        DG_CHECK(rig.scripts->calls().empty());
    }
}

DG_TEST(r15_play_drink_to_board_cancel_reroll_accept) {
    Rig rig;
    rig.session.install(rig.machine);
    rig.step();
    DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));

    rig.push(session_events::kCancel);
    rig.step();
    DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
    DG_CHECK(trace_has(rig.ctx(), "action", "PlayDrinkToBoard", "Cancel"));
    DG_CHECK(trace_has(rig.ctx(), "script", "PlayDrinkToBoard",
                       "CS_Battle_Bottle_Cancel sync"));
    DG_CHECK_EQ(rig.progress->coin(), 0);

    rig.progress->set_coin(0);
    rig.push(session_events::kReroll);
    rig.step();
    DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
    DG_CHECK_EQ(rig.progress->coin(), 0);
    DG_CHECK_EQ(rig.ctx().reroll_count, 0);
    DG_CHECK_EQ(rig.ctx().last_coin_delta, 0);
    DG_CHECK(trace_has(rig.ctx(), "reroll_rejected", "PlayDrinkToBoard",
                       "cost=10 coin=0"));

    rig.progress->set_coin(25);
    rig.push(session_events::kReroll);
    rig.step();
    DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
    DG_CHECK_EQ(rig.progress->coin(), 15);
    DG_CHECK_EQ(rig.ctx().reroll_count, 1);
    DG_CHECK_EQ(rig.ctx().last_coin_delta, -10);
    DG_CHECK(trace_has(rig.ctx(), "reroll", "PlayDrinkToBoard",
                       "cost=10 coin=25->15 count=1"));
    DG_CHECK(rig.presentation->has("coin_display", "old=25 new=15"));

    rig.ctx().b_is_finished_1st_cheer = true;
    rig.push(session_events::kConfirm);
    rig.step();
    const SessionContext& ctx = rig.ctx();
    DG_CHECK_EQ(top_name(rig), std::string("SelectTrickCard"));
    DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
    DG_CHECK(ctx.active_state == StateIndex::SelectTrickCard);
    DG_CHECK_EQ(ctx.round_index, 1);
    DG_CHECK(trace_has(ctx, "action", "PlayDrinkToBoard", "Accept"));
    DG_CHECK(trace_has(ctx, "script", "PlayDrinkToBoard",
                       "CS_Battle_Bottle_Confirm sync"));
    DG_CHECK(trace_has(ctx, "transition", "PlayDrinkToBoard",
                       "to=ShuffleDrinksOnBoard T02 bIsFinished1stCheer=true"));
    DG_CHECK(trace_has(ctx, "enter", "ShuffleDrinksOnBoard"));
    DG_CHECK(trace_has(ctx, "send_event", "ShuffleDrinksOnBoard", "Shuffle.Start"));
    DG_CHECK(trace_has(ctx, "setup_drink_deck", "ShuffleDrinksOnBoard", "ok=true"));
    DG_CHECK(trace_has(ctx, "send_event", "ShuffleDrinksOnBoard", "Shuffle.End"));
    DG_CHECK(trace_has(ctx, "sequence", "ShuffleDrinksOnBoard", "LS_GlassShuffle"));
    DG_CHECK(rig.presentation->has("sequence", "LS_GlassShuffle"));
    DG_CHECK(ctx.board_glass_count > 0);
    DG_CHECK_EQ(ctx.board_glass_count, static_cast<int>(ctx.board_glasses.size()));
    DG_CHECK(trace_has(ctx, "activate_on_director", "ShuffleDrinksOnBoard",
                       "GA_MainGameState_SelectTrickCard_C"));
    DG_CHECK(trace_has(ctx, "transition", "ShuffleDrinksOnBoard",
                       "to=SelectTrickCard T03"));
    DG_CHECK(trace_has(ctx, "enter", "SelectTrickCard"));
    DG_CHECK(trace_has(ctx, "script", "SelectTrickCard",
                       "CS_Battle_Trick_Wait_Select sync"));
    DG_CHECK(trace_has(ctx, "wait", "SelectTrickCard", "trick_card_select"));
    DG_CHECK_EQ(ctx.fam_rule_gauge, 0);
}

DG_TEST(r15_trick_card_and_glass_selection) {
    {
        Rig rig;
        rig.enter(StateIndex::SelectTrickCard);
        DG_CHECK_EQ(top_name(rig), std::string("SelectTrickCard"));
        DG_CHECK(rig.scripts->has_call("CS_Battle_Trick_Wait_Select"));
        DG_CHECK(trace_has(rig.ctx(), "wait", "SelectTrickCard",
                           "SkillItem.Selected|Menu.Confirm"));

        rig.push_payload(session_events::kSkillItemSelected, 7);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("SelectGlassPlayer"));
        DG_CHECK(ctx.active_state == StateIndex::SelectGlassPlayer);
        DG_CHECK_EQ(ctx.selected_trick_skill_id, 7);
        DG_CHECK(trace_has(ctx, "select_trick_card", "SelectTrickCard", "skill=7"));
        DG_CHECK(trace_has(ctx, "script", "SelectTrickCard",
                           "CS_Battle_Trick_Select_End sync"));
        DG_CHECK(trace_has(ctx, "send_event", "SelectTrickCard", "Skill.Movie.End"));
        DG_CHECK(trace_has(ctx, "transition", "SelectTrickCard",
                           "to=SelectGlassPlayer T04"));
        DG_CHECK(trace_has(ctx, "enter", "SelectGlassPlayer"));
        DG_CHECK(trace_has(ctx, "tag", "SelectGlassPlayer",
                           "Bacchus.MainGame.State.PlayerSelectGlass"));
        DG_CHECK(trace_has(ctx, "tag", "SelectGlassPlayer",
                           "Bacchus.MainGame.Camera.Mode.Near"));
        DG_CHECK(rig.presentation->has("camera_mode", "Near"));
        DG_CHECK(trace_has(ctx, "script", "SelectGlassPlayer",
                           "CS_Battle_Glass_Wait_Select sync"));
        DG_CHECK(trace_has(ctx, "activate_ability", "SelectGlassPlayer",
                           "GA_Fam_WaitPlayerAction"));
    }
    {
        Rig rig;
        rig.enter(StateIndex::SelectTrickCard);
        rig.push(session_events::kConfirm);
        rig.step();
        DG_CHECK_EQ(top_name(rig), std::string("SelectGlassPlayer"));
        DG_CHECK_EQ(rig.ctx().selected_trick_skill_id, 0);
        DG_CHECK(trace_has(rig.ctx(), "finish_trick_card", "SelectTrickCard",
                           "confirm_no_card"));
        DG_CHECK(trace_has(rig.ctx(), "send_event", "SelectTrickCard", "Skill.Movie.End"));
        DG_CHECK(trace_has(rig.ctx(), "transition", "SelectTrickCard", "T04"));
    }

    {
        Rig rig;
        rig.enter(StateIndex::SelectGlassPlayer);
        rig.push_payload(session_events::kGlassSelected, GlassSelection{2, 40});
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("SelectGlassBartender"));
        DG_CHECK_EQ(ctx.player_glass_slot, 2);
        DG_CHECK_EQ(ctx.player_drink_id, 40);
        DG_CHECK(!ctx.b_is_reverse_glass_select);
        DG_CHECK(!ctx.fam_glass_selected);
        DG_CHECK(trace_has(ctx, "glass_selected", "SelectGlassPlayer",
                           "slot=2 drink=40"));
        DG_CHECK(trace_has(ctx, "script", "SelectGlassPlayer",
                           "CS_Battle_Glass_Selected sync"));
        DG_CHECK(trace_has(ctx, "send_event", "SelectGlassPlayer",
                           "Glass.Selected slot=2 drink=40"));
        DG_CHECK(trace_has(ctx, "transition", "SelectGlassPlayer",
                           "to=SelectGlassBartender T05"));
        DG_CHECK(!has_transition(ctx, "T06"));
        DG_CHECK(trace_has(ctx, "enter", "SelectGlassBartender"));
        DG_CHECK(trace_has(ctx, "activate_ability", "SelectGlassBartender",
                           "GA_Fam_SelectGlass"));
        DG_CHECK(trace_has(ctx, "wait", "SelectGlassBartender", "Glass.Selected.Fam"));
    }
    {
        Rig rig;
        rig.enter(StateIndex::SelectGlassPlayer);
        rig.push(session_events::kGlassSelected);
        rig.step();
        DG_CHECK_EQ(top_name(rig), std::string("SelectGlassBartender"));
        DG_CHECK_EQ(rig.ctx().player_glass_slot, 0);
        DG_CHECK_EQ(rig.ctx().player_drink_id, 10);
        DG_CHECK(trace_has(rig.ctx(), "glass_selected", "SelectGlassPlayer",
                           "slot=0 drink=10"));
    }
    {
        Rig rig;
        rig.ctx().glass_twice_player_tag = true;
        rig.enter(StateIndex::SelectGlassPlayer);
        rig.push_payload(session_events::kGlassSelected, GlassSelection{1, 30});
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("SelectGlassPlayer"));
        DG_CHECK(ctx.active_state == StateIndex::SelectGlassPlayer);
        DG_CHECK(ctx.b_is_reverse_glass_select);
        DG_CHECK_EQ(ctx.player_glass_slot, 1);
        DG_CHECK_EQ(ctx.player_drink_id, 30);
        DG_CHECK(trace_has(ctx, "tag_check", "SelectGlassPlayer",
                           "HasGameplayTag(Twice.Player)@1753=true"));
        DG_CHECK(trace_has(ctx, "reactivate_self", "SelectGlassPlayer",
                           "GiveAbilityAndActivateOnceWithEventData(GA_MainGameState_SelectGlassPlayer_C, Level=1)"));
        DG_CHECK(trace_has(ctx, "transition", "SelectGlassPlayer",
                           "to=SelectGlassPlayer T06 Twice.Player@1753 Level=1"));
        DG_CHECK(!has_transition(ctx, "T05"));
    }
}

DG_TEST(r15_select_glass_bartender_branches) {
    {
        Rig rig;
        rig.enter(StateIndex::SelectGlassBartender);
        DG_CHECK(rig.ctx().fam_glass_slot == -1);
        rig.push_payload(session_events::kGlassSelectedFam, GlassSelection{2, 40});
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("SelectedGlassBoth"));
        DG_CHECK(ctx.active_state == StateIndex::SelectedGlassBoth);
        DG_CHECK_EQ(ctx.fam_glass_slot, 2);
        DG_CHECK_EQ(ctx.fam_drink_id, 40);
        DG_CHECK(ctx.fam_glass_selected);
        DG_CHECK_EQ(ctx.both_glass_slot, 2);
        DG_CHECK(ctx.cheer_launched);
        DG_CHECK(ctx.cheer_safe);
        DG_CHECK_EQ(ctx.cheer_count, 1);
        DG_CHECK(ctx.waiting_for_turn_end);
        DG_CHECK(trace_has(ctx, "glass_selected_fam", "SelectGlassBartender",
                           "slot=2 drink=40"));
        DG_CHECK(trace_has(ctx, "send_event", "SelectGlassBartender",
                           "Glass.Selected.Fam slot=2 drink=40"));
        DG_CHECK(trace_has(ctx, "transition", "SelectGlassBartender",
                           "to=SelectedGlassBoth T07 IsSelectedByPlayerAndBartender=true"));
        DG_CHECK(trace_has(ctx, "enter", "SelectedGlassBoth"));
        DG_CHECK(trace_has(ctx, "wait_delay", "SelectedGlassBoth", "0.2"));
        DG_CHECK(trace_has(ctx, "transition", "SelectedGlassBoth",
                           "to=Cheer T10 (GiveAbilityAndActivateOnceWithEventData)"));
        DG_CHECK(trace_has(ctx, "cheer_safe", "Cheer", "Busted=None"));
        DG_CHECK(rig.presentation->has("sequence", "GlassToCenter"));
    }
    {
        Rig rig;
        rig.ctx().glass_is_selected_by_player_and_bartender = false;
        rig.enter(StateIndex::SelectGlassBartender);
        rig.push(session_events::kGlassSelectedFam);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("SelectGlassPlayer"));
        DG_CHECK(ctx.active_state == StateIndex::SelectGlassPlayer);
        DG_CHECK_EQ(ctx.fam_glass_slot, 1);
        DG_CHECK_EQ(ctx.fam_drink_id, 10);
        DG_CHECK(ctx.fam_glass_selected);
        DG_CHECK_EQ(ctx.both_glass_slot, -1);
        DG_CHECK(trace_has(ctx, "glass_selected_fam", "SelectGlassBartender",
                           "slot=1 drink=10"));
        DG_CHECK(trace_has(ctx, "transition", "SelectGlassBartender",
                           "to=SelectGlassPlayer T08 switch@1722 SelectGlassPlayer_C K[53]"));
        DG_CHECK(!has_transition(ctx, "T07"));
        DG_CHECK(trace_has(ctx, "enter", "SelectGlassPlayer"));
    }
}

DG_TEST(r15_selected_glass_both_turn_end_and_cheer_pop) {
    {
        Rig rig;
        rig.ctx().current_fam_skill = 9;
        rig.ctx().draw_card_count = 2;
        rig.ctx().fam_rule_gauge = 3;
        rig.ctx().fam_rule_gauge_trigger_due = true;
        rig.ctx().forced_next_turn = true;
        rig.enter(StateIndex::SelectedGlassBoth);
        DG_CHECK_EQ(top_name(rig), std::string("SelectedGlassBoth"));
        DG_CHECK(rig.ctx().waiting_for_turn_end);
        DG_CHECK(rig.ctx().cheer_launched);
        DG_CHECK(rig.ctx().cheer_safe);
        DG_CHECK_EQ(rig.ctx().cheer_count, 1);
        DG_CHECK(!rig.ctx().menu_blocked);
        DG_CHECK(trace_has(rig.ctx(), "choreography", "SelectedGlassBoth",
                           "glass_to_center_timeline"));
        DG_CHECK(trace_has(rig.ctx(), "wait_delay", "SelectedGlassBoth", "0.2"));
        DG_CHECK(trace_has(rig.ctx(), "wait", "SelectedGlassBoth", "Turn.End"));
        DG_CHECK(rig.presentation->has("sequence", "GlassToCenter"));

        rig.push(session_events::kTurnEnd);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK(!ctx.waiting_for_turn_end);
        DG_CHECK(ctx.current_fam_skill > 0);
        DG_CHECK_EQ(ctx.active_fam_rule_id, ctx.current_fam_skill);
        DG_CHECK_EQ(ctx.fam_rule_gauge, 0);
        DG_CHECK(!ctx.fam_rule_gauge_trigger_due);
        DG_CHECK(!ctx.forced_next_turn);
        DG_CHECK(ctx.active_state == StateIndex::PlayDrinkToBoard);
        DG_CHECK(!ctx.menu_blocked);
        DG_CHECK(trace_has(ctx, "receive_event", "SelectedGlassBoth", "Turn.End"));
        DG_CHECK_EQ(trace_count(ctx, "receive_event", "SelectedGlassBoth", "Turn.End"), 1);
        DG_CHECK(trace_has(ctx, "send_event", "SelectedGlassBoth", "Turn.End"));
        DG_CHECK(trace_has(ctx, "transition", "SelectedGlassBoth",
                           "to=DrawCard T09"));
        DG_CHECK(trace_has(ctx, "enter", "DrawCard"));
        DG_CHECK(trace_has(ctx, "clear_current_fam_skill", "DrawCard", "was=9"));
        DG_CHECK(trace_has(ctx, "draw_card", "DrawCard",
                           "count=2 EnterDiscardMode=true"));
        DG_CHECK(trace_has(ctx, "transition", "DrawCard",
                           "to=SuggestChangeRules T11"));
        DG_CHECK(trace_has(ctx, "begin_suggest_glow", "SuggestChangeRules",
                           "BeginFamTrickSuggestGlow @5797"));
        DG_CHECK(trace_has(ctx, "select_random_fam_skill", "SuggestChangeRules",
                           "rule=" + std::to_string(ctx.active_fam_rule_id)));
        DG_CHECK(trace_has(ctx, "mark_fam_rule_suggest_seen", "SuggestChangeRules",
                           "@3093 MarkFamRuleSuggestSeen"));
        DG_CHECK(trace_has(ctx, "script", "SuggestChangeRules",
                           "CS_Battle_FamRule_Suggest sync"));
        DG_CHECK(trace_has(ctx, "play_sequence", "SuggestChangeRules",
                           "Fam_Suggest (PlayFamAnimaiton @2321)"));
        DG_CHECK(trace_has(ctx, "show_widget", "SuggestChangeRules",
                           "WB_MainGame_SuggestFamRule @5478"));
        DG_CHECK(trace_has(ctx, "show_widget", "SuggestChangeRules",
                           "ShowSuggestPartnerDialog(244.0) @5638"));
        DG_CHECK(trace_has(ctx, "show_widget", "SuggestChangeRules",
                           "WB_Choise @3954"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_MainGame_SuggestFamRule"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_Choise"));
        DG_CHECK(rig.presentation->has("sequence", "Fam_Suggest"));
        DG_CHECK(!rig.presentation->has("sequence", "Fam_Idle"));
        DG_CHECK(trace_has(ctx, "play_sequence", "SuggestChangeRules",
                           "Fam_Suggest.Yes (PlayFamAnimaiton @940)"));
        DG_CHECK(trace_has(ctx, "fam_rule_activated", "SuggestChangeRules",
                           "rule=" + std::to_string(ctx.active_fam_rule_id)));
        DG_CHECK(trace_has(ctx, "begin_suggest_glow", "SuggestChangeRules",
                           "PlayFamTrickActivateGlow @1328"));
        DG_CHECK(trace_has(ctx, "script", "SuggestChangeRules",
                           "CS_Battle_FamRule_CutIn async"));
        DG_CHECK(trace_has(ctx, "wait_delay", "SuggestChangeRules",
                           "0.9 (WaitDelay @477)"));
        DG_CHECK(trace_has(ctx, "reset_fam_rule_gauge", "SuggestChangeRules",
                           "K[9] @234 ResetFamRuleGauge"));
        DG_CHECK(trace_has(ctx, "add_current_turn", "SuggestChangeRules",
                           "current_turn=1 K[176] @4941 AddCurrentTurn(1)"));
        DG_CHECK(trace_has(ctx, "send_event", "SuggestChangeRules", "CoolOff.Finish"));
        DG_CHECK(trace_has(ctx, "end_suggest_glow", "SuggestChangeRules",
                           "EndFamTrickSuggestGlow @5201"));
        DG_CHECK(trace_has(ctx, "transition", "SuggestChangeRules",
                           "to=PlayDrinkToBoard T12"));
        DG_CHECK(!has_transition(ctx, "T13"));
    }
    {
        Rig rig;
        rig.enter(StateIndex::SelectedGlassBoth);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("SelectedGlassBoth"));
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
        DG_CHECK(ctx.active_state == StateIndex::SelectedGlassBoth);
        DG_CHECK(ctx.current_phase == GamePhase::MainGameTurn);
        DG_CHECK(!ctx.menu_blocked);
        DG_CHECK(ctx.cheer_launched);
        DG_CHECK(ctx.waiting_for_turn_end);
        DG_CHECK_EQ(ctx.cheer_count, 1);
        DG_CHECK(ctx.b_is_finished_1st_cheer);
        DG_CHECK(ctx.cheer_safe);
        DG_CHECK_EQ(ctx.last_bust_outcome, std::string("None"));
        DG_CHECK(!ctx.last_player_busted);
        DG_CHECK(!ctx.last_fam_busted);
        DG_CHECK(trace_has(ctx, "transition", "SelectedGlassBoth",
                           "to=Cheer T10 (GiveAbilityAndActivateOnceWithEventData)"));
        DG_CHECK(trace_has(ctx, "pause", "SelectedGlassBoth", "cheer_launched=true"));
        DG_CHECK(trace_has(ctx, "enter", "Cheer"));
        DG_CHECK(trace_has(ctx, "menu_block", "Cheer", "bBlocksGameMenu=true"));
        DG_CHECK(trace_has(ctx, "script", "Cheer", "CS_Battle_Cheers sync"));
        DG_CHECK(trace_has(ctx, "script", "Cheer", "CS_Battle_Judge_Start sync"));
        DG_CHECK(trace_has(ctx, "drink", "Cheer",
                           "actor=Player drink=10 delta=1 outcome=Safe intoxication=1/14"));
        DG_CHECK(trace_has(ctx, "drink", "Cheer",
                           "actor=Fam drink=10 delta=1 outcome=Safe intoxication=1/14"));
        DG_CHECK(trace_has(ctx, "fam_rule_gauge", "Cheer",
                           "progress=1 trigger_due=false forced_next_turn=false"));
        DG_CHECK(trace_has(ctx, "send_event", "Cheer", "Glass.ReturnToDeck"));
        DG_CHECK(trace_has(ctx, "send_event", "Cheer", "Drank"));
        DG_CHECK(trace_has(ctx, "variable", "Cheer", "bIsFinished1stCheer=true"));
        DG_CHECK(trace_has(ctx, "busted_select", "Cheer",
                           "isBustedPlayer=false isBustedBartender=false"));
        DG_CHECK(trace_has(ctx, "cheer_safe", "Cheer", "Busted=None"));
        DG_CHECK(trace_has(ctx, "resume", "SelectedGlassBoth",
                           "waiting_for_turn_end=true"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_MainGame_DrinkResult"));
    }
}

DG_TEST(r15_suggest_change_rules_paths) {
    {
        // T12 TRUE branch: IsFamRuleGaugeFull() (gauge >= max) enters the full
        // Fam rule suggestion / accept flow.
        Rig rig;
        rig.ctx().fam_rule_gauge = 3;
        rig.ctx().fam_rule_gauge_trigger_due = true;
        rig.ctx().forced_next_turn = true;
        rig.ctx().current_turn = 4;
        rig.ctx().fam_intoxication = 10;
        rig.enter(StateIndex::SuggestChangeRules);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        const int rule = ctx.active_fam_rule_id;
        DG_CHECK(rule > 0);
        DG_CHECK_EQ(ctx.current_fam_skill, rule);
        DG_CHECK_EQ(ctx.pending_next_fam_skill, 0);
        DG_CHECK_EQ(ctx.current_turn, 5);
        DG_CHECK_EQ(ctx.fam_rule_gauge, 0);
        DG_CHECK(!ctx.fam_rule_gauge_trigger_due);
        DG_CHECK(!ctx.forced_next_turn);
        const bar::FamActivationResult activation = bar::apply_fam_rule_activation(
            bar::default_catalog(), rule, 10, ctx.rule_hooks);
        DG_CHECK_EQ(ctx.fam_intoxication, activation.fam_intoxication_after);
        DG_CHECK(trace_has(ctx, "begin_suggest_glow", "SuggestChangeRules",
                           "BeginFamTrickSuggestGlow @5797"));
        DG_CHECK(trace_has(ctx, "select_random_fam_skill", "SuggestChangeRules",
                           "rule=" + std::to_string(rule)));
        DG_CHECK(trace_has(ctx, "mark_fam_rule_suggest_seen", "SuggestChangeRules",
                           "@3093 MarkFamRuleSuggestSeen"));
        DG_CHECK(trace_has(ctx, "play_sequence", "SuggestChangeRules",
                           "Fam_Suggest (PlayFamAnimaiton @2321)"));
        DG_CHECK(trace_has(ctx, "show_widget", "SuggestChangeRules",
                           "WB_MainGame_SuggestFamRule @5478"));
        DG_CHECK(trace_has(ctx, "show_widget", "SuggestChangeRules",
                           "ShowSuggestPartnerDialog(244.0) @5638"));
        DG_CHECK(trace_has(ctx, "show_widget", "SuggestChangeRules",
                           "WB_Choise @3954"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_MainGame_SuggestFamRule"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_Choise"));
        DG_CHECK(rig.presentation->has("sequence", "Fam_Suggest"));
        DG_CHECK(trace_has(ctx, "play_sequence", "SuggestChangeRules",
                           "Fam_Suggest.Yes (PlayFamAnimaiton @940)"));
        DG_CHECK(trace_has(ctx, "fam_rule_activated", "SuggestChangeRules",
                           "rule=" + std::to_string(rule) + " fam_intoxication=" +
                               std::to_string(ctx.fam_intoxication)));
        DG_CHECK(trace_has(ctx, "begin_suggest_glow", "SuggestChangeRules",
                           "PlayFamTrickActivateGlow @1328"));
        DG_CHECK(trace_has(ctx, "wait_delay", "SuggestChangeRules",
                           "0.9 (WaitDelay @477)"));
        DG_CHECK(trace_has(ctx, "reset_fam_rule_gauge", "SuggestChangeRules",
                           "K[9] @234 ResetFamRuleGauge"));
        DG_CHECK(trace_has(ctx, "add_current_turn", "SuggestChangeRules",
                           "current_turn=5 K[176] @4941 AddCurrentTurn(1)"));
        DG_CHECK(trace_has(ctx, "send_event", "SuggestChangeRules", "CoolOff.Finish"));
        DG_CHECK(trace_has(ctx, "end_suggest_glow", "SuggestChangeRules",
                           "EndFamTrickSuggestGlow @5201"));
        DG_CHECK(trace_has(ctx, "transition", "SuggestChangeRules",
                           "to=PlayDrinkToBoard T12"));
        DG_CHECK(!has_transition(ctx, "T13"));
        DG_CHECK(!rig.presentation->has("sequence", "Fam_Idle"));
        DG_CHECK(!trace_has(ctx, "fam_rule_rejected"));
        bool found_cutin = false;
        bool found_suggest = false;
        DG_CHECK(script_call_async(*rig.scripts, "CS_Battle_FamRule_CutIn", found_cutin));
        DG_CHECK(found_cutin);
        DG_CHECK(!script_call_async(*rig.scripts, "CS_Battle_FamRule_Suggest",
                                    found_suggest));
        DG_CHECK(found_suggest);
        DG_CHECK(rig.scripts->has_call("CS_Battle_Bottle_Wait_Select"));
    }
    {
        // T13 FALSE branch: gauge below max and ForceSuggest false -> Idle skip.
        Rig rig;
        rig.ctx().fam_rule_gauge = 1;
        rig.ctx().current_turn = 4;
        rig.ctx().fam_intoxication = 10;
        rig.enter(StateIndex::SuggestChangeRules);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK_EQ(ctx.active_fam_rule_id, 0);
        DG_CHECK_EQ(ctx.current_fam_skill, 0);
        DG_CHECK_EQ(ctx.pending_next_fam_skill, 0);
        DG_CHECK_EQ(ctx.fam_intoxication, 10);
        DG_CHECK_EQ(ctx.current_turn, 5);
        DG_CHECK_EQ(ctx.fam_rule_gauge, 1);
        DG_CHECK(trace_has(ctx, "play_sequence", "SuggestChangeRules",
                           "Fam_Idle (PlayFamAnimaiton @2641)"));
        DG_CHECK(rig.presentation->has("sequence", "Fam_Idle"));
        DG_CHECK(!rig.presentation->has("show_widget", "WB_MainGame_SuggestFamRule"));
        DG_CHECK(!rig.presentation->has("show_widget", "WB_Choise"));
        DG_CHECK(trace_has(ctx, "add_current_turn", "SuggestChangeRules",
                           "current_turn=5 K[176] @4941 AddCurrentTurn(1)"));
        DG_CHECK(trace_has(ctx, "send_event", "SuggestChangeRules", "CoolOff.Finish"));
        DG_CHECK(trace_has(ctx, "end_suggest_glow", "SuggestChangeRules",
                           "EndFamTrickSuggestGlow @5201"));
        DG_CHECK(trace_has(ctx, "transition", "SuggestChangeRules",
                           "to=PlayDrinkToBoard T13"));
        DG_CHECK(!has_transition(ctx, "T12"));
        DG_CHECK(!trace_has(ctx, "select_random_fam_skill"));
        DG_CHECK(!trace_has(ctx, "fam_rule_activated"));
        DG_CHECK(!trace_has(ctx, "reset_fam_rule_gauge"));
        DG_CHECK(!trace_has(ctx, "begin_suggest_glow"));
        DG_CHECK(!rig.scripts->has_call("CS_Battle_FamRule_CutIn"));
        DG_CHECK(!rig.scripts->has_call("CS_Battle_FamRule_Suggest"));
    }
    {
        // ForceSuggest alone forces T12 even with a non-full gauge and clears
        // the per-activation instance bool.
        Rig rig;
        rig.ctx().fam_rule_gauge = 1;
        rig.ctx().force_suggest = true;
        rig.ctx().current_turn = 0;
        rig.ctx().fam_intoxication = 10;
        rig.enter(StateIndex::SuggestChangeRules);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK(!ctx.force_suggest);
        const int rule = ctx.active_fam_rule_id;
        DG_CHECK(rule > 0);
        DG_CHECK_EQ(ctx.current_fam_skill, rule);
        DG_CHECK_EQ(ctx.pending_next_fam_skill, 0);
        DG_CHECK_EQ(ctx.current_turn, 1);
        DG_CHECK_EQ(ctx.fam_rule_gauge, 0);
        const bar::FamActivationResult activation = bar::apply_fam_rule_activation(
            bar::default_catalog(), rule, 10, ctx.rule_hooks);
        DG_CHECK_EQ(ctx.fam_intoxication, activation.fam_intoxication_after);
        DG_CHECK(trace_has(ctx, "select_random_fam_skill", "SuggestChangeRules",
                           "rule=" + std::to_string(rule)));
        DG_CHECK(trace_has(ctx, "fam_rule_activated", "SuggestChangeRules",
                           "rule=" + std::to_string(rule)));
        DG_CHECK(trace_has(ctx, "reset_fam_rule_gauge", "SuggestChangeRules",
                           "K[9] @234 ResetFamRuleGauge"));
        DG_CHECK(trace_has(ctx, "transition", "SuggestChangeRules",
                           "to=PlayDrinkToBoard T12"));
        DG_CHECK(rig.scripts->has_call("CS_Battle_FamRule_CutIn"));
        DG_CHECK(rig.scripts->has_call("CS_Battle_FamRule_Suggest"));
    }
}

DG_TEST(r15_draw_card_and_choice_skill_item) {
    {
        Rig rig;
        rig.ctx().current_fam_skill = 5;
        rig.ctx().pending_next_fam_skill = 6;
        rig.ctx().draw_card_count = 2;
        rig.enter(StateIndex::DrawCard);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK_EQ(ctx.current_fam_skill, 0);
        DG_CHECK_EQ(ctx.pending_next_fam_skill, 0);
        DG_CHECK(!ctx.menu_blocked);
        DG_CHECK(trace_has(ctx, "enter", "DrawCard"));
        DG_CHECK(trace_has(ctx, "menu_block", "DrawCard", "bBlocksGameMenu=true"));
        DG_CHECK(trace_has(ctx, "fam_skill_end", "DrawCard",
                           "bEndsFamSkillOnBegin=true"));
        DG_CHECK(trace_has(ctx, "clear_current_fam_skill", "DrawCard", "was=5"));
        DG_CHECK(trace_has(ctx, "draw_card", "DrawCard",
                           "count=2 EnterDiscardMode=true"));
        DG_CHECK(trace_has(ctx, "hide_hand_cards", "DrawCard", "K[142] HideHandCards"));
        DG_CHECK(trace_has(ctx, "transition", "DrawCard",
                           "to=SuggestChangeRules T11"));
        DG_CHECK(trace_has(ctx, "transition", "SuggestChangeRules",
                           "to=PlayDrinkToBoard T13"));
        DG_CHECK(rig.presentation->has("sequence", "Fam_Idle"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_MainGame_BeforeStart_V2"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_MainGame_DrawCard"));
        DG_CHECK(rig.presentation->has("draw_cards", "2"));
    }

    {
        Rig rig;
        rig.enter(StateIndex::ChoiseSkillItem);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("ChoiseSkillItem"));
        DG_CHECK_EQ(ctx.total_tp, 1);
        DG_CHECK(trace_has(ctx, "setup_skill_item_options", "ChoiseSkillItem",
                           "SelectSkillCard"));
        DG_CHECK(trace_has(ctx, "start_select_skill_item", "ChoiseSkillItem",
                           "TotalTP==0 -> SetTotalTP=1 Start"));
        DG_CHECK(trace_has(ctx, "wait", "ChoiseSkillItem",
                           "SkillItem.Hovered|SkillItem.Selected"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_MainGame_SelectSkillItem"));

        rig.push_payload(session_events::kSkillItemHovered, 4);
        rig.step();
        DG_CHECK_EQ(top_name(rig), std::string("ChoiseSkillItem"));
        DG_CHECK_EQ(rig.ctx().hovered_skill_item, 4);
        DG_CHECK(trace_has(rig.ctx(), "hover_skill_item", "ChoiseSkillItem", "skill=4"));

        rig.push_payload(session_events::kSkillItemSelected, 7);
        rig.step();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK_EQ(rig.ctx().selected_skill_item, 7);
        DG_CHECK(trace_has(rig.ctx(), "select_skill_item", "ChoiseSkillItem", "skill=7"));
        DG_CHECK(trace_has(rig.ctx(), "activate_skill", "ChoiseSkillItem",
                           "skill=7 ActiveSkills=true"));
        DG_CHECK(trace_has(rig.ctx(), "transition", "ChoiseSkillItem",
                           "to=SuggestChangeRules T14 K[124] loop_exit"));
        DG_CHECK(trace_has(rig.ctx(), "transition", "SuggestChangeRules", "T13"));
    }
    {
        Rig rig;
        rig.enter(StateIndex::ChoiseSkillItem);
        rig.push(session_events::kConfirm);
        rig.step();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK_EQ(rig.ctx().selected_skill_item, 0);
        DG_CHECK(trace_has(rig.ctx(), "break_skill_select", "ChoiseSkillItem",
                           "K[129] break_path"));
        DG_CHECK(trace_has(rig.ctx(), "transition", "ChoiseSkillItem",
                           "to=SuggestChangeRules T14 K[129] break_path"));
    }
    {
        Rig rig;
        rig.ctx().total_tp = 2;
        rig.enter(StateIndex::ChoiseSkillItem);
        DG_CHECK_EQ(top_name(rig), std::string("ChoiseSkillItem"));
        DG_CHECK_EQ(rig.ctx().total_tp, 2);
        DG_CHECK(!trace_has(rig.ctx(), "start_select_skill_item"));
    }
}
