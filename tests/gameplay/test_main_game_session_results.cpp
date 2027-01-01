// r15 variant states, bust routing, game-over, ending and pause tests.
#include <cstddef>
#include <limits>
#include <memory>
#include <optional>
#include <string>
#include <utility>
#include <vector>

#include "gameplay/bar_rules.h"
#include "gameplay/main_game_session.h"
#include "gameplay_test_runner.h"
#include "session_test_helpers.h"
#include "test_harness.h"

namespace bar = dg::gameplay::bar;
namespace scoring = dg::gameplay::scoring;
using namespace dg::gameplay::session;
using namespace dg::test::session_helpers;

namespace {

SessionDependencies deck_deps() {
    return SessionDependencies{};
}

MemoryScriptRunner::Call last_script_call(const MemoryScriptRunner& runner) {
    if (runner.calls().empty()) {
        return {};
    }
    return runner.calls().back();
}

int trace_index(const SessionContext& ctx, std::string_view action,
                std::string_view state = {}, std::string_view detail_sub = {}) {
    for (std::size_t i = 0; i < ctx.trace.size(); ++i) {
        const SessionTraceEntry& entry = ctx.trace[i];
        if (entry.action != action) {
            continue;
        }
        if (!state.empty() && entry.state != state) {
            continue;
        }
        if (!detail_sub.empty() &&
            entry.detail.find(detail_sub) == std::string::npos) {
            continue;
        }
        return static_cast<int>(i);
    }
    return -1;
}

}  // namespace

DG_TEST(r15_reduce_alcohol_primary_and_secondary_flow) {
    {
        Rig rig;
        rig.ctx().current_turn = 2;
        rig.enter(StateIndex::ReduceAlcohol);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK_EQ(ctx.current_turn, 2);
        DG_CHECK(trace_has(ctx, "skip_secondary_flow", "ReduceAlcohol",
                           "bIsFinished1stCheer=false"));
        DG_CHECK(!trace_has(ctx, "add_current_turn", "ReduceAlcohol"));
        DG_CHECK(!trace_has(ctx, "send_event", "ReduceAlcohol", "CoolOff.Finish"));
        DG_CHECK(trace_has(ctx, "transition", "ReduceAlcohol",
                           "to=PlayDrinkToBoard T15"));
        DG_CHECK(trace_has(ctx, "enter", "PlayDrinkToBoard"));
    }
    {
        Rig rig;
        rig.ctx().current_turn = 2;
        rig.ctx().b_is_finished_1st_cheer = true;
        rig.enter(StateIndex::ReduceAlcohol);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK_EQ(ctx.current_turn, 3);
        DG_CHECK(trace_has(ctx, "add_current_turn", "ReduceAlcohol",
                           "bIsFinished1stCheer=true current_turn=3"));
        DG_CHECK(trace_has(ctx, "send_event", "ReduceAlcohol", "CoolOff.Finish"));
        DG_CHECK(trace_has(ctx, "transition", "ReduceAlcohol",
                           "to=PlayDrinkToBoard T15"));
        DG_CHECK(!trace_has(ctx, "skip_secondary_flow", "ReduceAlcohol"));
    }
}

DG_TEST(r15_custom_deck_and_first_cheers) {
    {
        SessionDependencies deps = deck_deps();
        Rig rig(std::move(deps));
        rig.enter(StateIndex::CustomDeck);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("1stCheers"));
        DG_CHECK(ctx.active_state == StateIndex::FirstCheers);
        DG_CHECK(ctx.current_phase == GamePhase::MainGameFirstRound);
        DG_CHECK_EQ(ctx.reroll_cost, 10);
        DG_CHECK_EQ(ctx.board_glass_count, 3);
        DG_CHECK_EQ(ctx.board_glasses.size(), static_cast<std::size_t>(3));
        DG_CHECK(trace_has(ctx, "enter", "CustomDeck"));
        DG_CHECK(trace_has(ctx, "variable", "CustomDeck", "RerollCost=10"));
        DG_CHECK(trace_has(ctx, "setup_drink_deck", "CustomDeck",
                           "ok=true pattern="));
        DG_CHECK(trace_has(ctx, "setup_drink_deck", "CustomDeck", "glasses=3"));
        DG_CHECK(trace_has(ctx, "transition", "CustomDeck",
                           "to=1stCheers T16"));
        DG_CHECK(trace_has(ctx, "enter", "1stCheers"));
        DG_CHECK(trace_has(ctx, "shuffle_drink_deck", "1stCheers", "ShuffleDrinkDeck"));
        DG_CHECK(trace_has(ctx, "add_glass_to_board", "1stCheers", "AddGlassToBoard"));
        DG_CHECK(trace_has(ctx, "sequence", "1stCheers", "WB_PlayerAnimation"));
        DG_CHECK(trace_has(ctx, "watch_input", "1stCheers", "CurrentIndex=-1"));
        DG_CHECK_EQ(ctx.first_cheers_index, -1);
        DG_CHECK(rig.presentation->has("sequence", "WB_PlayerAnimation"));
    }
    {
        // Reroll is handled on CustomDeck itself (RerollCost=10). Because the
        // machine replaces CustomDeck with 1stCheers in the same tick, drive the
        // raw state handler to exercise its own reroll branch.
        SessionDependencies deps = deck_deps();
        Rig rig(std::move(deps));
        auto custom = make_state(StateIndex::CustomDeck, rig.ctx_ptr());
        custom->on_enter(rig.machine);
        DG_CHECK_EQ(rig.ctx().reroll_cost, 10);
        rig.ctx().progress->add_coin(9);
        dg::core::Event reroll;
        reroll.type = session_events::kReroll;
        DG_CHECK(custom->handle_event(rig.machine, reroll) ==
                 dg::core::EventResult::Consumed);
        DG_CHECK_EQ(rig.progress->coin(), 9);
        DG_CHECK_EQ(rig.ctx().reroll_count, 0);
        DG_CHECK_EQ(rig.ctx().last_coin_delta, 0);
        DG_CHECK(trace_has(rig.ctx(), "reroll_rejected", "CustomDeck", "cost=10 coin=9"));

        rig.ctx().progress->add_coin(16); // 9 + 16 = 25
        DG_CHECK(custom->handle_event(rig.machine, reroll) ==
                 dg::core::EventResult::Consumed);
        DG_CHECK_EQ(rig.progress->coin(), 15);
        DG_CHECK_EQ(rig.ctx().reroll_count, 1);
        DG_CHECK_EQ(rig.ctx().last_coin_delta, -10);
        DG_CHECK(trace_has(rig.ctx(), "reroll", "CustomDeck",
                           "cost=10 coin=25->15 count=1"));
        DG_CHECK(rig.presentation->has("coin_display", "old=25 new=15"));
    }
    {
        // 1stCheers glass pick with payload.
        SessionDependencies deps = deck_deps();
        Rig rig(std::move(deps));
        rig.enter(StateIndex::CustomDeck);
        rig.push_payload(session_events::kGlassSelected, GlassSelection{2, 30});
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("SelectGlassBartender"));
        DG_CHECK_EQ(ctx.first_cheers_index, 2);
        DG_CHECK(ctx.b_is_finished_1st_cheer);
        DG_CHECK(trace_has(ctx, "select_glass", "1stCheers",
                           "slot=2 CurrentIndex=2 bIsFinished1stCheer=true"));
        DG_CHECK(trace_has(ctx, "transition", "1stCheers",
                           "to=SelectGlassBartender T17"));
        DG_CHECK(trace_has(ctx, "enter", "SelectGlassBartender"));
    }
    {
        // Confirm default pick {0, 10}.
        SessionDependencies deps = deck_deps();
        Rig rig(std::move(deps));
        rig.enter(StateIndex::CustomDeck);
        rig.push(session_events::kConfirm);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("SelectGlassBartender"));
        DG_CHECK_EQ(ctx.first_cheers_index, 0);
        DG_CHECK(ctx.b_is_finished_1st_cheer);
        DG_CHECK(trace_has(ctx, "select_glass", "1stCheers",
                           "slot=0 CurrentIndex=0 bIsFinished1stCheer=true"));
        DG_CHECK(trace_has(ctx, "transition", "1stCheers",
                           "to=SelectGlassBartender T17"));
    }
    {
        // U01 resolved: default hooks build a 3-glass board using Alcohol >= 4.
        Rig rig;
        rig.enter(StateIndex::CustomDeck);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("1stCheers"));
        DG_CHECK_EQ(ctx.board_glass_count, 3);
        DG_CHECK(ctx.board_glasses.size() == 3u);
        for (const bar::BuiltGlass& glass : ctx.board_glasses) {
            const bar::DrinkDef* drink =
                ctx.rules_catalog().find_drink(glass.final_drink_id);
            DG_CHECK(drink != nullptr);
            if (drink != nullptr) {
                DG_CHECK(glass.strength == bar::drink_strength(drink->alcohol));
            }
        }
        DG_CHECK(trace_has(ctx, "setup_drink_deck", "CustomDeck", "ok=true"));
    }
}

DG_TEST(r15_coin_flip_branches) {
    {
        Rig rig;
        rig.enter(StateIndex::CoinFlip);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("SelectGlassPlayer"));
        DG_CHECK(ctx.active_state == StateIndex::SelectGlassPlayer);
        DG_CHECK(trace_has(ctx, "enter", "CoinFlip"));
        DG_CHECK(trace_has(ctx, "tag", "CoinFlip", "Bacchus.MainGame.State.CoinFlip"));
        DG_CHECK(trace_has(ctx, "coin_flip", "CoinFlip", "Start CoinFlip"));
        DG_CHECK(trace_has(ctx, "send_event", "CoinFlip", "CoinFlip.Finish"));
        DG_CHECK(trace_has(ctx, "transition", "CoinFlip",
                           "to=SelectGlassPlayer T18"));
        DG_CHECK(!has_transition(ctx, "T19"));
        DG_CHECK(trace_has(ctx, "enter", "SelectGlassPlayer"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_CoinFlip"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_CoinFlipResult"));
        DG_CHECK(rig.presentation->has("sequence", "Start CoinFlip"));
    }
    {
        Rig rig;
        rig.ctx().coin_flip_rand_result = 3;
        rig.enter(StateIndex::CoinFlip);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("SelectGlassBartender"));
        DG_CHECK(ctx.active_state == StateIndex::SelectGlassBartender);
        DG_CHECK(trace_has(ctx, "coin_flip_result", "CoinFlip", "RandResult=3"));
        DG_CHECK(trace_has(ctx, "transition", "CoinFlip",
                           "to=SelectGlassBartender T19 RandResult<4 -> SelectGlassBartender_C"));
        DG_CHECK(!has_transition(ctx, "T18"));
        DG_CHECK(trace_has(ctx, "enter", "SelectGlassBartender"));
    }
    {
        // FixResult.Front forces 6 -> RandResult>=4 -> SelectGlassPlayer (T18).
        Rig rig;
        rig.ctx().coin_flip_rand_result = 1;
        rig.ctx().coin_flip_fix_result_front = true;
        rig.enter(StateIndex::CoinFlip);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("SelectGlassPlayer"));
        DG_CHECK(trace_has(ctx, "coin_flip_result", "CoinFlip", "RandResult=6"));
        DG_CHECK(trace_has(ctx, "transition", "CoinFlip",
                           "to=SelectGlassPlayer T18 RandResult>=4 -> SelectGlassPlayer_C"));
        DG_CHECK(!has_transition(ctx, "T19"));
    }
}

DG_TEST(r15_cheer_bust_routing_player) {
    Rig rig;
    rig.ctx().player_intoxication = 8;
    rig.ctx().fam_intoxication = 0;
    rig.ctx().player_drink_id = 40;
    rig.ctx().fam_drink_id = 10;
    // Host-deterministic WB_CoinFlipResult.IsFront=true (T25); RNG-driven
    // paths are covered by fix12_bust_player_rng_coin_flip tests.
    rig.ctx().bust_coin_flip_fix_result = true;
    rig.ctx().bust_coin_flip_result = true;
    rig.enter(StateIndex::Cheer);

    const SessionContext& ctx = rig.ctx();
    DG_CHECK_EQ(top_name(rig), std::string("ChoiseSkillItem"));
    DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
    DG_CHECK(ctx.active_state == StateIndex::ChoiseSkillItem);
    DG_CHECK(ctx.last_player_busted);
    DG_CHECK(!ctx.last_fam_busted);
    DG_CHECK_EQ(ctx.last_bust_outcome, std::string("BustPlayer"));
    DG_CHECK_EQ(ctx.last_bust_transition, std::string("T25"));
    DG_CHECK(!ctx.cheer_safe);
    DG_CHECK_EQ(ctx.cheer_count, 1);
    DG_CHECK_EQ(ctx.player_intoxication, 17);
    DG_CHECK_EQ(ctx.fam_intoxication, 1);

    DG_CHECK(trace_has(ctx, "drink", "Cheer",
                       "actor=Player drink=40 delta=9 outcome=Busted intoxication=17/14"));
    // p87: SessionContext default fam_alcohol_max is the recovered L1R1
    // GetCurrentFamAlcoholMax value (6), not the clean-room 14.
    DG_CHECK(trace_has(ctx, "drink", "Cheer",
                       "actor=Fam drink=10 delta=1 outcome=Safe intoxication=1/6"));
    DG_CHECK(trace_has(ctx, "busted_select", "Cheer",
                       "isBustedPlayer=true isBustedBartender=false"));
    DG_CHECK(trace_has(ctx, "transition", "Cheer",
                       "to=BustPlayer T20 (K2Node_Select Busted)"));
    DG_CHECK(!trace_has(ctx, "cheer_safe", "Cheer"));
    DG_CHECK(trace_has(ctx, "enter", "BustPlayer"));
    DG_CHECK(trace_has(ctx, "achievement_stat", "BustPlayer", "FAM_LOSE"));
    DG_CHECK(!trace_has(ctx, "script", "BustPlayer", "CS_EVENT_020_00 async"));
    // fix12 F4: CS_Battle_Lose receives CBS_ScriptArgs Ints{RemainLife: GetLP()}.
    DG_CHECK(trace_has(ctx, "script", "BustPlayer", "CS_Battle_Lose async RemainLife=3"));
    DG_CHECK(trace_has(ctx, "script_completed", "BustPlayer", "CS_Battle_Lose"));
    DG_CHECK(trace_has(ctx, "lp_check", "BustPlayer",
                       "GetLP=3 EqualEqual_IntInt(0)=false"));
    DG_CHECK(trace_has(ctx, "coin_flip_ui", "BustPlayer",
                       "WB_CoinFlip -> OnPressed_Event -> WB_CoinFlipResult IsFront=true source=fixed"));
    DG_CHECK(trace_has(ctx, "wait_delay", "BustPlayer", "WaitDelay=2.000000 IsFront=true"));
    DG_CHECK(trace_has(ctx, "bust_coin_flip_result", "BustPlayer", "CoinFlipResult=true"));
    DG_CHECK(rig.presentation->has("show_widget", "WB_CoinFlip"));
    DG_CHECK(rig.presentation->has("hide_widget", "WB_CoinFlip"));
    DG_CHECK(rig.presentation->has("show_widget", "WB_CoinFlipResult"));
    DG_CHECK(trace_has(ctx, "shuffle", "BustPlayer", "Shuffle(false)@3965"));
    DG_CHECK(trace_has(ctx, "restart_glasses", "BustPlayer", "RestartGlassLoop@2504"));
    DG_CHECK(trace_has(ctx, "send_event", "BustPlayer", "Turn.End"));
    DG_CHECK(trace_has(ctx, "transition", "BustPlayer",
                       "to=ChoiseSkillItem T25 ChoiseSkillItem_C@3070 after Turn.End"));
    DG_CHECK(trace_has(ctx, "enter", "ChoiseSkillItem"));
    DG_CHECK(!rig.scripts->has_call("CS_EVENT_020_00"));
    DG_CHECK(rig.scripts->has_call("CS_Battle_Lose"));
    DG_CHECK(rig.presentation->has("show_widget", "WB_MainGame_SelectSkillItem"));
}

DG_TEST(r15_cheer_bust_routing_bartender_and_both) {
    {
        SessionDependencies deps;
        deps.scoring_hooks.victory_coin_reward =
            [](const scoring::VictoryCoinInput&) -> std::optional<int> { return 100; };
        Rig rig(std::move(deps));
        rig.progress->set_coin(5);
        rig.ctx().player_intoxication = 0;
        rig.ctx().fam_intoxication = 8;
        rig.ctx().player_drink_id = 10;
        rig.ctx().fam_drink_id = 40;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("ChoiseSkillItem"));
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
        DG_CHECK(!ctx.last_player_busted);
        DG_CHECK(ctx.last_fam_busted);
        DG_CHECK_EQ(ctx.last_bust_outcome, std::string("BustBartender"));
        DG_CHECK_EQ(ctx.last_bust_transition, std::string("T26"));
        DG_CHECK_EQ(ctx.player_intoxication, 1);
        DG_CHECK_EQ(ctx.fam_intoxication, 17);
        DG_CHECK(trace_has(ctx, "drink", "Cheer",
                           "actor=Player drink=10 delta=1 outcome=Safe intoxication=1/14"));
        // p87: default fam_alcohol_max = recovered L1R1 FamAlcoholMax (6).
        DG_CHECK(trace_has(ctx, "drink", "Cheer",
                           "actor=Fam drink=40 delta=9 outcome=Busted intoxication=17/6"));
        DG_CHECK(trace_has(ctx, "transition", "Cheer",
                           "to=BustBartender T21 (K2Node_Select Busted)"));
        DG_CHECK(trace_has(ctx, "enter", "BustBartender"));
        DG_CHECK(trace_has(ctx, "achievement_stat", "BustBartender", "FAM_WIN"));
        // fix12 F2 (polarity fixed from original exe 0x144e0d530): fresh
        // save bFamWon=0 -> MarkFamWon @4349 sets it and returns TRUE, so
        // SwitchValue @4546 selects the single async CS_EVENT_010_00.
        // Default bIsRecoverCoinFlip=false -> Bust @6168; WB_CoinFlip_C @4963
        // is only on the bIsRecoverCoinFlip=true Start CoinFlip @6153 path.
        DG_CHECK(trace_has(ctx, "script", "BustBartender", "CS_EVENT_010_00 async"));
        DG_CHECK(!trace_has(ctx, "script", "BustBartender", "CS_Battle_Win"));
        DG_CHECK(rig.scripts->has_call("CS_EVENT_010_00"));
        DG_CHECK(!rig.scripts->has_call("CS_Battle_Win"));
        DG_CHECK(trace_has(ctx, "script_select", "BustBartender",
                           "MarkFamWon=true -> CS_EVENT_010_00 (SwitchValue @4546)"));
        DG_CHECK(!trace_has(ctx, "coin_flip_ui", "BustBartender"));
        DG_CHECK(!rig.presentation->has("show_widget", "WB_CoinFlip"));
        DG_CHECK(trace_has(ctx, "script_command", "BustBartender", "ShowOverkillBonus"));
        DG_CHECK(trace_has(ctx, "script_command", "BustBartender",
                           "AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin"));
        DG_CHECK(trace_has(ctx, "victory_coin", "BustBartender",
                           "base=100 coins=100 resolved=true"));
        DG_CHECK(trace_has(ctx, "add_coin", "BustBartender",
                           "amount=100 coin=5->105"));
        DG_CHECK(trace_has(ctx, "script_command", "BustBartender", "HideCoinUI"));
        DG_CHECK(trace_has(ctx, "script_command", "BustBartender", "HideOverkillBonus"));
        DG_CHECK(trace_has(ctx, "script_command", "BustBartender", "ShowLevelUp"));
        DG_CHECK(trace_has(ctx, "script_command", "BustBartender", "StartSearchMode win=true"));
        DG_CHECK(trace_has(ctx, "search_mode_start", "BustBartender",
                           "SearchModeService::start(true, false) <- CS_EVENT_010_00 StartSearchMode"));
        DG_CHECK_EQ(rig.search_mode->calls().size(), static_cast<std::size_t>(1));
        if (!rig.search_mode->calls().empty()) {
            DG_CHECK(rig.search_mode->calls().front().arg_a);
            DG_CHECK(!rig.search_mode->calls().front().arg_b);
        }
        DG_CHECK(rig.presentation->has("show_widget", "WB_OverkillBonus"));
        // BP_ChobiCommand_HideCoinUI_C: WB_MainGame.OutCoinUI() widget
        // function, not hiding the WB_MainGame widget itself.
        DG_CHECK(rig.presentation->has("widget_function", "WB_MainGame.OutCoinUI"));
        DG_CHECK(!rig.presentation->has("hide_widget", "WB_MainGame"));
        DG_CHECK(rig.presentation->has("hide_widget", "WB_OverkillBonus"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_LevelUpOk"));
        DG_CHECK(trace_has(ctx, "mark_fam_won", "BustBartender", "MarkFamWon=true fam_won=true"));
        DG_CHECK(trace_has(ctx, "wait_delay", "BustBartender",
                           "Delay=3.000000 SkipOffset=1367"));
        DG_CHECK(trace_has(ctx, "coin_ui", "BustBartender",
                           "WB_MainGame Out Coin UI -> OnPressedAccept"));
        DG_CHECK(trace_has(ctx, "send_event", "BustBartender", "Turn.End"));
        DG_CHECK(trace_has(ctx, "transition", "BustBartender",
                           "to=ChoiseSkillItem T26"));
        DG_CHECK(!has_transition(ctx, "T20"));
        DG_CHECK(!has_transition(ctx, "T22"));
        DG_CHECK(rig.progress->coin() == 105);
        DG_CHECK(rig.progress->fam_won());
        DG_CHECK_EQ(ctx.last_coin_delta, 100);
        DG_CHECK(rig.presentation->has("coin_display", "old=5 new=105"));
        // TimelineFloat(CurveFloat_WinItemDrop) @3758 lives in the Start
        // Select Reward Item @7302 subgraph (never called internally), not in
        // the AddCoin/MarkFamWon result path, so AddCoin must not play it.
        DG_CHECK(!rig.presentation->has("sequence", "CurveFloat_WinItemDrop"));
        DG_CHECK_EQ(trace_count(ctx, "victory_coin", "BustBartender"), 1);
        DG_CHECK_EQ(trace_count(ctx, "add_coin", "BustBartender"), 1);
        DG_CHECK_EQ(rig.scripts->calls().size(), static_cast<std::size_t>(3));
        const MemoryScriptRunner::Call last = last_script_call(*rig.scripts);
        DG_CHECK_EQ(last.script, std::string("CS_EVENT_010_00"));
        DG_CHECK(last.async);
        // Trace ordering witnesses for the recovered lifecycle.
        const int mark_idx = trace_index(ctx, "mark_fam_won", "BustBartender");
        const int script_idx = trace_index(ctx, "script", "BustBartender", "CS_EVENT_010_00 async");
        const int cmd_idx = trace_index(ctx, "script_command", "BustBartender",
                                        "AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin");
        const int completed_idx = trace_index(ctx, "script_completed", "BustBartender", "CS_EVENT_010_00");
        const int coin_idx = trace_index(ctx, "victory_coin", "BustBartender");
        const int add_idx = trace_index(ctx, "add_coin", "BustBartender");
        const int delay_idx = trace_index(ctx, "wait_delay", "BustBartender", "Delay=3.000000");
        const int turn_end_idx = trace_index(ctx, "send_event", "BustBartender", "Turn.End");
        const int transition_idx = trace_index(ctx, "transition", "BustBartender", "to=ChoiseSkillItem T26");
        DG_CHECK(mark_idx >= 0 && mark_idx < script_idx);
        // Decoded script commands execute inside CS_EVENT_010_00 before
        // OnCompleted (script_completed); the PopCoin continuation follows.
        DG_CHECK(script_idx < cmd_idx && cmd_idx < coin_idx && coin_idx < add_idx);
        DG_CHECK(add_idx < completed_idx && completed_idx < delay_idx);
        DG_CHECK(delay_idx < turn_end_idx && turn_end_idx < transition_idx);
    }
    {
        Rig rig;
        rig.ctx().player_intoxication = 8;
        rig.ctx().fam_intoxication = 8;
        rig.ctx().player_drink_id = 40;
        rig.ctx().fam_drink_id = 40;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
        DG_CHECK(ctx.active_state == StateIndex::PlayDrinkToBoard);
        DG_CHECK(ctx.last_player_busted);
        DG_CHECK(ctx.last_fam_busted);
        DG_CHECK_EQ(ctx.last_bust_outcome, std::string("BustBoth"));
        DG_CHECK(ctx.last_bust_transition.empty());
        DG_CHECK(!ctx.menu_blocked);
        DG_CHECK_EQ(ctx.player_intoxication, 17);
        DG_CHECK_EQ(ctx.fam_intoxication, 17);
        DG_CHECK(trace_has(ctx, "busted_select", "Cheer",
                           "isBustedPlayer=true isBustedBartender=true"));
        DG_CHECK(trace_has(ctx, "transition", "Cheer",
                           "to=BustBoth T22 (K2Node_Select Busted)"));
        DG_CHECK(trace_has(ctx, "enter", "BustBoth"));
        DG_CHECK(trace_has(ctx, "script", "BustBoth", "CS_Battle_Draw async"));
        DG_CHECK(trace_has(ctx, "script_command", "BustBoth",
                           "AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin"));
        DG_CHECK(trace_has(ctx, "victory_coin", "BustBoth"));
        DG_CHECK(trace_has(ctx, "add_coin", "BustBoth"));
        DG_CHECK(trace_has(ctx, "script_command", "BustBoth", "HideCoinUI"));
        DG_CHECK(trace_has(ctx, "script_command", "BustBoth", "RestartMainGame"));
        // BP_ChobiCommand_HideCoinUI_C: WB_MainGame.OutCoinUI() widget
        // function, not hiding the WB_MainGame widget itself.
        DG_CHECK(rig.presentation->has("widget_function", "WB_MainGame.OutCoinUI"));
        DG_CHECK(!rig.presentation->has("hide_widget", "WB_MainGame"));
        DG_CHECK(!rig.presentation->has("show_widget", "WB_Ending_Kari"));
        DG_CHECK(trace_has(ctx, "restart_main_game", "BustBoth",
                           "RestartMainGame 0x144df5ed0"));
        DG_CHECK(trace_has(ctx, "start_game_phase", "BustBoth", "StartGamePhase 0x144df8240"));
        DG_CHECK(trace_has(ctx, "transition", "BustBoth",
                           "to=Start T27 CS_Battle_Draw -> RestartMainGame -> StartGamePhase -> GA_MainGameState_Start"));
        DG_CHECK(trace_has(ctx, "enter", "Start"));
        DG_CHECK(trace_has(ctx, "transition", "Start", "to=PlayDrinkToBoard T01"));
        DG_CHECK(!has_transition(ctx, "T20"));
        DG_CHECK(!has_transition(ctx, "T21"));
        DG_CHECK(rig.scripts->has_call("CS_Battle_Draw"));
        DG_CHECK(!rig.scripts->has_call("CS_Battle_GameOver"));
        const int draw_script = trace_index(ctx, "script", "BustBoth", "CS_Battle_Draw async");
        const int draw_cmd = trace_index(ctx, "script_command", "BustBoth",
                                         "AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin");
        const int draw_restart = trace_index(ctx, "restart_main_game", "BustBoth");
        const int draw_start = trace_index(ctx, "start_game_phase", "BustBoth");
        const int draw_completed = trace_index(ctx, "script_completed", "BustBoth", "CS_Battle_Draw");
        const int draw_transition = trace_index(ctx, "transition", "BustBoth", "to=Start T27");
        // Decoded CS_Battle_Draw commands execute inside the script before
        // OnCompleted (script_completed); T27 transition follows completion.
        DG_CHECK(draw_script >= 0 && draw_script < draw_cmd && draw_cmd < draw_restart);
        DG_CHECK(draw_restart < draw_start && draw_start < draw_completed);
        DG_CHECK(draw_completed < draw_transition);
        // T27 restarts the main game into Start -> PlayDrinkToBoard.
        rig.step(3);
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK_EQ(rig.ctx().cheer_count, 1);
    }
}

DG_TEST(r15_bust_player_decision_branches) {
    {
        // LP exhausted -> T23 -> GameOver chain (CS_EVENT_020_00 only).
        Rig rig;
        rig.progress->set_lp(0);
        rig.enter(StateIndex::BustPlayer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("GameOver"));
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
        DG_CHECK(ctx.active_state == StateIndex::GameOver);
        DG_CHECK_EQ(ctx.last_bust_transition, std::string("T23"));
        DG_CHECK(trace_has(ctx, "achievement_stat", "BustPlayer", "FAM_LOSE"));
        DG_CHECK(trace_has(ctx, "lp_check", "BustPlayer",
                           "GetLP=0 EqualEqual_IntInt(0)=true"));
        DG_CHECK(trace_has(ctx, "transition", "BustPlayer",
                           "to=GameOver T23 CS_EVENT_020_00 -> GameOver_C@100"));
        DG_CHECK(trace_has(ctx, "enter", "GameOver"));
        DG_CHECK(trace_has(ctx, "growth_transition", "GameOver"));
        DG_CHECK(rig.scripts->has_call("CS_EVENT_020_00"));
        DG_CHECK(!rig.scripts->has_call("CS_Battle_Lose"));
        DG_CHECK(rig.scripts->has_call("CS_Battle_GameOver"));
    }
    {
        // LP remaining + CoinFlipResult true -> Shuffle(false) -> T25 -> ChoiseSkillItem.
        Rig rig;
        rig.progress->set_lp(2);
        rig.ctx().bust_coin_flip_fix_result = true;
        rig.ctx().bust_coin_flip_result = true;
        rig.enter(StateIndex::BustPlayer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("ChoiseSkillItem"));
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(ctx.last_bust_transition, std::string("T25"));
        DG_CHECK(trace_has(ctx, "lp_check", "BustPlayer",
                           "GetLP=2 EqualEqual_IntInt(0)=false"));
        DG_CHECK(trace_has(ctx, "script", "BustPlayer",
                           "CS_Battle_Lose async RemainLife=2"));
        DG_CHECK(trace_has(ctx, "wait_delay", "BustPlayer",
                           "WaitDelay=2.000000 IsFront=true"));
        DG_CHECK(trace_has(ctx, "bust_coin_flip_result", "BustPlayer",
                           "CoinFlipResult=true"));
        DG_CHECK(trace_has(ctx, "shuffle", "BustPlayer", "Shuffle(false)@3965"));
        DG_CHECK(trace_has(ctx, "send_event", "BustPlayer", "Turn.End"));
        DG_CHECK(trace_has(ctx, "transition", "BustPlayer",
                           "to=ChoiseSkillItem T25 ChoiseSkillItem_C@3070 after Turn.End"));
        DG_CHECK(!has_transition(ctx, "T23"));
        DG_CHECK(!has_transition(ctx, "T24"));
        DG_CHECK(rig.scripts->has_call("CS_Battle_Lose"));
        DG_CHECK(!rig.scripts->has_call("CS_EVENT_020_00"));
        DG_CHECK_EQ(last_script_call(*rig.scripts).args.ints.count("RemainLife"), static_cast<std::size_t>(1));
        if (last_script_call(*rig.scripts).args.ints.count("RemainLife") != 0) {
            DG_CHECK_EQ(last_script_call(*rig.scripts).args.ints.at("RemainLife"), 2);
        }
    }
    {
        // LP remaining + CoinFlipResult false -> T24 Start(false,false) -> pop.
        Rig rig;
        rig.enter(StateIndex::PlayDrinkToBoard);
        rig.progress->set_lp(1);
        rig.ctx().bust_coin_flip_fix_result = true;
        rig.ctx().bust_coin_flip_result = false;
        rig.enter(StateIndex::BustPlayer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(ctx.last_bust_transition, std::string("T24"));
        DG_CHECK(trace_has(ctx, "script", "BustPlayer",
                           "CS_Battle_Lose async RemainLife=1"));
        DG_CHECK(trace_has(ctx, "bust_coin_flip_result", "BustPlayer",
                           "CoinFlipResult=false"));
        DG_CHECK(trace_has(ctx, "transition", "BustPlayer",
                           "to=SearchMode T24 (subsystem sub-loop)"));
        DG_CHECK(trace_has(ctx, "search_mode_start", "BustPlayer",
                           "SearchModeService::start(false, false)@3867"));
        DG_CHECK(trace_has(ctx, "end_ability", "BustPlayer", "K[78] K2_EndAbility"));
        DG_CHECK(!has_transition(ctx, "T23"));
        DG_CHECK(!has_transition(ctx, "T25"));
        DG_CHECK_EQ(rig.search_mode->calls().size(), static_cast<std::size_t>(1));
        if (!rig.search_mode->calls().empty()) {
            DG_CHECK(!rig.search_mode->calls()[0].arg_a);
            DG_CHECK(!rig.search_mode->calls()[0].arg_b);
        }
    }
    {
        // LP==0 takes precedence over the CoinFlipResult branch -> T23 GameOver.
        Rig rig;
        rig.ctx().bust_coin_flip_result = false;
        rig.progress->set_lp(0);
        rig.enter(StateIndex::BustPlayer);
        DG_CHECK_EQ(top_name(rig), std::string("GameOver"));
        DG_CHECK_EQ(rig.ctx().last_bust_transition, std::string("T23"));
        DG_CHECK(rig.search_mode->calls().empty());
    }
}

DG_TEST(r15_game_over_growth_and_navigation) {
    {
        // Growth, choice dialog, save on enter.
        Rig rig;
        rig.progress->set_run_alcohol_consumed(10);
        rig.progress->set_total_xp_and_level(0, 1);
        rig.enter(StateIndex::GameOver);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("GameOver"));
        DG_CHECK(ctx.active_state == StateIndex::GameOver);
        DG_CHECK(ctx.current_phase == GamePhase::GameOver);
        DG_CHECK_EQ(ctx.last_xp_granted, 10);
        DG_CHECK_EQ(rig.progress->total_xp(), 10);
        DG_CHECK_EQ(rig.progress->player_level(),
                    scoring::player_level_for_total_xp(scoring::Difficulty::Normal, 10));
        DG_CHECK_EQ(rig.progress->save_count(), 1);
        DG_CHECK(trace_has(ctx, "enter", "GameOver"));
        DG_CHECK(trace_has(ctx, "script", "GameOver", "CS_Battle_GameOver async"));
        DG_CHECK(trace_has(ctx, "growth_transition", "GameOver",
                           "xp_granted=10 total_xp=0->10 level=1->1 ticks=11 "
                           "finished=true"));
        DG_CHECK(trace_has(ctx, "add_battle_xp", "GameOver", "xp=10 total_xp=10"));
        DG_CHECK(trace_has(ctx, "choice_dialog", "GameOver",
                           "left=SYS_05BTN_END_000 right=SYS_05BTN_TTL_000 "
                           "use_money=false retry_text_resolved=true"));
        DG_CHECK(trace_has(ctx, "growth_layout", "GameOver",
                           "retry_map=/Game/Bacchus/Maps/Sandbox/MainGame/LV_Sandbox_MainGame "
                           "title_map=/Game/Bacchus/Maps/Boot.Boot "
                           "title_option=From=Menu? fade_out_delay=0.600000"));
        DG_CHECK(trace_has(ctx, "async_save_data", "GameOver",
                           "K[32] AsyncSaveData"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_GameOver"));
        DG_CHECK(rig.presentation->has(
            "choice_dialog",
            "left=SYS_05BTN_END_000 right=SYS_05BTN_TTL_000 use_money=false "
            "retry_text_resolved=true"));
    }
    {
        // Retry (G10): fade, reset, save, start-new-game flag, navigation, clear.
        Rig rig;
        rig.progress->set_lp(1);
        rig.progress->set_run_alcohol_consumed(4);
        rig.enter(StateIndex::GameOver);
        DG_CHECK_EQ(rig.progress->save_count(), 1);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(0));
        DG_CHECK(ctx.level_exited);
        DG_CHECK(rig.progress->b_start_new_game());
        DG_CHECK_EQ(rig.progress->get_lp(), 3);
        DG_CHECK_EQ(rig.progress->get_run_alcohol_consumed(), 0);
        DG_CHECK_EQ(rig.progress->reset_count(), 1);
        DG_CHECK_EQ(rig.progress->save_count(), 2);
        DG_CHECK(trace_has(ctx, "gameover_retry", "GameOver",
                           "On Retry WB_Choise right button fade_out_delay=0.600000"));
        DG_CHECK(trace_has(ctx, "reset_progress_for_new_game", "GameOver",
                           "K[40] @1252 lp=3"));
        DG_CHECK(trace_has(ctx, "async_save_data", "GameOver",
                           "K[42] @1324 AsyncSaveData"));
        DG_CHECK(trace_has(ctx, "set_b_start_new_game", "GameOver",
                           "value=true K[44]-K[45] Not_PreBool(bChallengeChoiceOnly)"));
        DG_CHECK(trace_has(ctx, "transition", "GameOver",
                           "to=LV_Sandbox_MainGame G10 options=From=NewGame?"));
        DG_CHECK_EQ(rig.navigation->requests().size(), static_cast<std::size_t>(1));
        if (!rig.navigation->requests().empty()) {
            const MemoryMapNavigationService::Request& req =
                rig.navigation->requests()[0];
            DG_CHECK_EQ(req.map_path,
                        std::string("/Game/Bacchus/Maps/Sandbox/MainGame/"
                                    "LV_Sandbox_MainGame"));
            DG_CHECK(req.absolute);
            DG_CHECK_EQ(req.options, std::string("From=NewGame?"));
        }
        DG_CHECK(rig.presentation->has("camera_fade", "0.60"));
    }
    {
        // F6/agent-22: default GetRetryOpenLevelOptions policy wired through
        // the GameOver retry handler (G10): subsystem +0x1b7 continue byte
        // forwards "From=Continue?" to OpenLevelBySoftObjectPtr.
        Rig rig;
        rig.ctx().retry_continue_flag_1b7 = true;
        rig.enter(StateIndex::GameOver);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(0));
        DG_CHECK(rig.progress->b_start_new_game());
        DG_CHECK(trace_has(ctx, "transition", "GameOver",
                           "to=LV_Sandbox_MainGame G10 options=From=Continue?"));
        DG_CHECK_EQ(rig.navigation->requests().size(), static_cast<std::size_t>(1));
        if (!rig.navigation->requests().empty()) {
            DG_CHECK_EQ(rig.navigation->requests()[0].options,
                        std::string("From=Continue?"));
        }
    }
    {
        // F6/agent-22: subsystem +0x1b5 block byte alone -> empty options.
        Rig rig;
        rig.ctx().retry_block_flag_1b5 = true;
        rig.enter(StateIndex::GameOver);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(0));
        DG_CHECK(rig.progress->b_start_new_game());
        DG_CHECK(trace_has(ctx, "transition", "GameOver",
                           "to=LV_Sandbox_MainGame G10 options=<empty>"));
        DG_CHECK_EQ(rig.navigation->requests().size(), static_cast<std::size_t>(1));
        if (!rig.navigation->requests().empty()) {
            DG_CHECK(rig.navigation->requests()[0].options.empty());
        }
    }
    {
        // Challenge mode retry clears bStartNewGame and forwards policy options.
        SessionDependencies deps;
        deps.policies.retry_open_level_options = [](const SessionContext&) {
            return std::string("From=NewGame?");
        };
        Rig rig(std::move(deps));
        rig.ctx().challenge_choice_only = true;
        rig.enter(StateIndex::GameOver);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(0));
        DG_CHECK(!rig.progress->b_start_new_game());
        DG_CHECK(trace_has(ctx, "set_b_start_new_game", "GameOver",
                           "value=false K[44]-K[45] Not_PreBool(bChallengeChoiceOnly)"));
        DG_CHECK(trace_has(ctx, "transition", "GameOver",
                           "to=LV_Sandbox_MainGame G10 options=From=NewGame?"));
        DG_CHECK_EQ(rig.navigation->requests().size(), static_cast<std::size_t>(1));
        if (!rig.navigation->requests().empty()) {
            DG_CHECK_EQ(rig.navigation->requests()[0].options,
                        std::string("From=NewGame?"));
        }
    }
    {
        // Title (G11): fade, navigation to Boot with From=Menu?, clear, no reset/save.
        Rig rig;
        rig.progress->set_lp(1);
        rig.enter(StateIndex::GameOver);
        DG_CHECK_EQ(rig.progress->save_count(), 1);
        rig.push(session_events::kGameOverTitle);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(0));
        DG_CHECK(ctx.level_exited);
        DG_CHECK_EQ(rig.progress->reset_count(), 0);
        DG_CHECK_EQ(rig.progress->save_count(), 1);
        DG_CHECK_EQ(rig.progress->get_lp(), 1);
        DG_CHECK(!rig.progress->b_start_new_game());
        DG_CHECK(trace_has(ctx, "gameover_title", "GameOver",
                           "On Title WB_Choise left button fade_out_delay=0.600000"));
        DG_CHECK(trace_has(ctx, "transition", "GameOver",
                           "to=Boot G11 options=From=Menu?"));
        DG_CHECK(!trace_has(ctx, "gameover_retry", "GameOver"));
        DG_CHECK_EQ(rig.navigation->requests().size(), static_cast<std::size_t>(1));
        if (!rig.navigation->requests().empty()) {
            const MemoryMapNavigationService::Request& req =
                rig.navigation->requests()[0];
            DG_CHECK_EQ(req.map_path, std::string("/Game/Bacchus/Maps/Boot.Boot"));
            DG_CHECK(req.absolute);
            DG_CHECK_EQ(req.options, std::string("From=Menu?"));
        }
        DG_CHECK(rig.presentation->has("camera_fade", "0.60"));
    }
    {
        // Retry text override policy key flows into the choice dialog.
        SessionDependencies deps;
        deps.policies.retry_text_override_key = [](const SessionContext&) {
            return std::string("SYS_05BTN_END_020");
        };
        Rig rig(std::move(deps));
        rig.enter(StateIndex::GameOver);
        DG_CHECK(trace_has(rig.ctx(), "choice_dialog", "GameOver",
                           "right=SYS_05BTN_END_020 use_money=false "
                           "retry_text_resolved=true"));
    }
    {
        // Custom dialog resolution hook marks retry_text_resolved=true.
        SessionDependencies deps;
        deps.policies.retry_text_override_key = [](const SessionContext&) {
            return std::string("SYS_05BTN_END_020");
        };
        deps.scoring_hooks.resolve_retry_text =
            [](std::string_view override_key, std::string_view fallback) {
                (void)fallback;
                return override_key;
            };
        Rig rig(std::move(deps));
        rig.enter(StateIndex::GameOver);
        DG_CHECK(trace_has(rig.ctx(), "choice_dialog", "GameOver",
                           "right=SYS_05BTN_END_020 use_money=false "
                           "retry_text_resolved=true"));
    }
    {
        // p07 U16: hide byte (+0x340) clears the retry label even when an
        // override key is configured.
        SessionDependencies deps;
        deps.policies.retry_text_override_key = [](const SessionContext&) {
            return std::string("SYS_05BTN_END_020");
        };
        deps.policies.retry_text_hidden = [](const SessionContext&) { return true; };
        Rig rig(std::move(deps));
        rig.enter(StateIndex::GameOver);
        DG_CHECK(trace_has(rig.ctx(), "choice_dialog", "GameOver",
                           "left=SYS_05BTN_END_000 right= use_money=false "
                           "retry_text_resolved=true"));
        DG_CHECK(rig.presentation->has(
            "choice_dialog",
            "left=SYS_05BTN_END_000 right= use_money=false "
            "retry_text_resolved=true"));
    }
}

DG_TEST(r15_progress_add_battle_xp_recovered_semantics) {
    // Original BCS_PlayerProgressSubsystem::AddBattleXP 0x144e05570
    // (docs/gameplay/scoring_recovered.md H3; vectors H3_U03_001..028).
    // The host ProgressService mirror must apply the same state transitions.
    {
        // Early-out amount<=0: RunAlcoholConsumed is still zeroed; the stored
        // level is kept (native never recomputes or lowers it on early-out).
        ProgressSnapshot snap;
        snap.total_xp = 10;
        snap.player_level = 5;
        snap.lp = 2;
        snap.max_lp = 3;
        snap.run_alcohol_consumed = 8;
        MemoryProgressService progress(snap);
        DG_CHECK_EQ(progress.add_battle_xp(0), 10);
        DG_CHECK_EQ(progress.total_xp(), 10);
        DG_CHECK_EQ(progress.player_level(), 5);
        DG_CHECK_EQ(progress.get_lp(), 2);
        DG_CHECK_EQ(progress.max_lp(), 3);
        DG_CHECK_EQ(progress.get_run_alcohol_consumed(), 0);
        DG_CHECK(!progress.last_battle_xp().leveled_up);
        DG_CHECK(!progress.last_battle_xp().has_effective_xp);
    }
    {
        // Negative amount clamps to 0: XP is never subtracted, level never lowered.
        ProgressSnapshot snap;
        snap.total_xp = 30;
        snap.player_level = 2;
        snap.lp = 0;
        snap.max_lp = 0;
        snap.run_alcohol_consumed = 5;
        MemoryProgressService progress(snap);
        DG_CHECK_EQ(progress.add_battle_xp(-50), 30);
        DG_CHECK_EQ(progress.total_xp(), 30);
        DG_CHECK_EQ(progress.player_level(), 2);
        DG_CHECK_EQ(progress.get_run_alcohol_consumed(), 0);
        DG_CHECK(!progress.last_battle_xp().leveled_up);
    }
    {
        // Positive amount below the level threshold: XP added, no level-up,
        // LP/MaxLP untouched.
        ProgressSnapshot snap;
        snap.total_xp = 0;
        snap.player_level = 1;
        snap.lp = 0;
        snap.max_lp = 0;
        snap.run_alcohol_consumed = 3;
        MemoryProgressService progress(snap);
        DG_CHECK_EQ(progress.add_battle_xp(29), 29);
        DG_CHECK_EQ(progress.player_level(), 1);
        DG_CHECK_EQ(progress.get_lp(), 0);
        DG_CHECK_EQ(progress.max_lp(), 0);
        DG_CHECK_EQ(progress.get_run_alcohol_consumed(), 0);
        DG_CHECK(!progress.last_battle_xp().leveled_up);
        DG_CHECK(progress.last_battle_xp().has_effective_xp);
        DG_CHECK_EQ(progress.last_battle_xp().effective_xp, 29);
    }
    {
        // Normal 30 XP -> level 2: ApplyLevelRow(row 2) sets MaxLP/current LP
        // from the recovered LP column (row 2 LP=0) and returns the changed
        // params (AlcoholMax 15->16, HandLimit 2->3).
        ProgressSnapshot snap;
        snap.total_xp = 0;
        snap.player_level = 1;
        snap.lp = 0;
        snap.max_lp = 0;
        MemoryProgressService progress(snap);
        DG_CHECK_EQ(progress.add_battle_xp(30), 30);
        DG_CHECK_EQ(progress.player_level(), 2);
        DG_CHECK_EQ(progress.get_lp(), 0);
        DG_CHECK_EQ(progress.max_lp(), 0);
        DG_CHECK(progress.last_battle_xp().leveled_up);
        DG_CHECK_EQ(progress.last_battle_xp().effective_xp, 30);
        const auto& params = progress.last_battle_xp().level_up_params;
        DG_CHECK(params.is_array());
        DG_CHECK_EQ(params.as_array().size(), static_cast<std::size_t>(2));
        if (params.is_array() && params.as_array().size() == 2) {
            const auto& first = params.as_array()[0];
            const auto& second = params.as_array()[1];
            DG_CHECK(first.find("field") != nullptr);
            DG_CHECK(second.find("field") != nullptr);
            if (first.find("field") != nullptr && second.find("field") != nullptr) {
                DG_CHECK_EQ(first.find("field")->as_string(), std::string("AlcoholMax"));
                DG_CHECK_EQ(second.find("field")->as_string(), std::string("HandLimit"));
            }
            int old_v = 0;
            int new_v = 0;
            DG_CHECK(first.find("old_value") != nullptr &&
                     first.find("old_value")->as_int(old_v));
            DG_CHECK(first.find("new_value") != nullptr &&
                     first.find("new_value")->as_int(new_v));
            DG_CHECK_EQ(old_v, 15);
            DG_CHECK_EQ(new_v, 16);
        }
    }
    {
        // Level 2 -> 3 (total 62 + 1): row 3 LP=1 raises MaxLP 0->1 and the
        // LP carry adds the MaxLP gain: new_lp = min(1, 0 + 1) = 1.
        ProgressSnapshot snap;
        snap.total_xp = 62;
        snap.player_level = 2;
        snap.lp = 0;
        snap.max_lp = 0;
        MemoryProgressService progress(snap);
        DG_CHECK_EQ(progress.add_battle_xp(1), 63);
        DG_CHECK_EQ(progress.player_level(), 3);
        DG_CHECK_EQ(progress.max_lp(), 1);
        DG_CHECK_EQ(progress.get_lp(), 1);
        DG_CHECK(progress.last_battle_xp().leveled_up);
    }
    {
        // LP carry caps at the new MaxLP and only adds the MaxLP gain:
        // old lp=2, old MaxLP=2 -> row 3 MaxLP=1, gain 0 -> min(1, 2+0)=1.
        ProgressSnapshot snap;
        snap.total_xp = 62;
        snap.player_level = 2;
        snap.lp = 2;
        snap.max_lp = 2;
        MemoryProgressService progress(snap);
        DG_CHECK_EQ(progress.add_battle_xp(1), 63);
        DG_CHECK_EQ(progress.player_level(), 3);
        DG_CHECK_EQ(progress.max_lp(), 1);
        DG_CHECK_EQ(progress.get_lp(), 1);
    }
    {
        // Multi-level jump in one call: 0 + 100 -> level 4; ApplyLevelRow runs
        // once for the final row (row 4 LP=1 -> MaxLP 0->1, lp=1).
        ProgressSnapshot snap;
        snap.total_xp = 0;
        snap.player_level = 1;
        snap.lp = 0;
        snap.max_lp = 0;
        MemoryProgressService progress(snap);
        DG_CHECK_EQ(progress.add_battle_xp(100), 100);
        DG_CHECK_EQ(progress.player_level(), 4);
        DG_CHECK_EQ(progress.max_lp(), 1);
        DG_CHECK_EQ(progress.get_lp(), 1);
    }
    {
        // Stored level above the XP-derived level: native only raises the
        // level (new_level > old_level), so a positive grant mapping below
        // the stored level must not downgrade it nor apply a lower row.
        ProgressSnapshot snap;
        snap.total_xp = 0;
        snap.player_level = 5;
        snap.lp = 1;
        snap.max_lp = 1;  // row 5 LP=1, consistent with level 5
        MemoryProgressService progress(snap);
        DG_CHECK_EQ(progress.add_battle_xp(5), 5);
        DG_CHECK_EQ(progress.player_level(), 5);
        DG_CHECK_EQ(progress.get_lp(), 1);
        DG_CHECK_EQ(progress.max_lp(), 1);
        DG_CHECK(!progress.last_battle_xp().leveled_up);
    }
    {
        // INT_MAX clamp, same numbers as recovered vector H3_U03_024: stored
        // level 1, total 2147483640 + 100 -> total saturates to 2147483647,
        // effective XP 2147483647 -> level 20 (row 20 LP=3 -> MaxLP 3, LP 3).
        ProgressSnapshot snap;
        snap.total_xp = std::numeric_limits<int>::max() - 7;
        snap.player_level = 1;
        snap.lp = 0;
        snap.max_lp = 0;
        snap.run_alcohol_consumed = 2;
        MemoryProgressService progress(snap);
        DG_CHECK_EQ(progress.add_battle_xp(100), std::numeric_limits<int>::max());
        DG_CHECK_EQ(progress.total_xp(), std::numeric_limits<int>::max());
        DG_CHECK_EQ(progress.player_level(), 20);
        DG_CHECK_EQ(progress.max_lp(), 3);
        DG_CHECK_EQ(progress.get_lp(), 3);
        DG_CHECK_EQ(progress.get_run_alcohol_consumed(), 0);
        DG_CHECK(progress.last_battle_xp().leveled_up);
    }
    {
        // Hard difficulty uses the XPToThisLevelHard column (row 2 = 33):
        // stored level 1 at total 30 (+2 -> 32) stays level 1; +1 -> level 2.
        ProgressSnapshot snap;
        snap.total_xp = 30;
        snap.player_level = 1;
        snap.difficulty = scoring::Difficulty::Hard;
        snap.lp = 0;
        snap.max_lp = 0;
        MemoryProgressService progress(snap);
        DG_CHECK_EQ(progress.add_battle_xp(2), 32);
        DG_CHECK_EQ(progress.player_level(), 1);
        DG_CHECK_EQ(progress.add_battle_xp(1), 33);
        DG_CHECK_EQ(progress.player_level(), 2);
        DG_CHECK_EQ(progress.get_lp(), 0);
    }
    {
        // F6/agent-22: ProgressSnapshot carries the current game level
        // (default 1 = first level, no final-level force).
        ProgressSnapshot snap;
        DG_CHECK_EQ(snap.current_game_level, 1);
        MemoryProgressService progress(snap);
        DG_CHECK_EQ(progress.current_game_level(), 1);
        progress.set_current_game_level(3);
        DG_CHECK_EQ(progress.current_game_level(), 3);
    }
    {
        // H6 final-level Hard force (GetDifficulty 0x144e0aad0): on Normal,
        // game level 4 keeps the Normal threshold (row 2 = 30) so 30+2 -> 32
        // levels up to 2; on game level 5 (== Rule GameLevelCount 5) the
        // effective difficulty is Hard (row 2 = 33) so 32 stays level 1 and
        // 33 levels up.  No difficulty byte change is needed.
        ProgressSnapshot snap;
        snap.total_xp = 30;
        snap.player_level = 1;
        snap.lp = 0;
        snap.max_lp = 0;
        snap.difficulty = scoring::Difficulty::Normal;
        snap.current_game_level = 4;
        MemoryProgressService progress(snap);
        DG_CHECK_EQ(progress.add_battle_xp(2), 32);
        DG_CHECK_EQ(progress.player_level(), 2);
        DG_CHECK(progress.last_battle_xp().leveled_up);

        ProgressSnapshot final_snap;
        final_snap.total_xp = 30;
        final_snap.player_level = 1;
        final_snap.lp = 0;
        final_snap.max_lp = 0;
        final_snap.difficulty = scoring::Difficulty::Normal;
        final_snap.current_game_level = 5;
        MemoryProgressService final_progress(final_snap);
        DG_CHECK_EQ(final_progress.add_battle_xp(2), 32);
        DG_CHECK_EQ(final_progress.player_level(), 1);
        DG_CHECK(!final_progress.last_battle_xp().leveled_up);
        DG_CHECK_EQ(final_progress.add_battle_xp(1), 33);
        DG_CHECK_EQ(final_progress.player_level(), 2);
        DG_CHECK(final_progress.last_battle_xp().leveled_up);
        DG_CHECK_EQ(final_progress.current_game_level(), 5);
    }
    {
        // Negative stored total must stay negative (no lower clamp on raw
        // total_xp; effective XP clamps at 0 for the level lookup). Vector
        // H3_U03_025: total -5 + 3 -> total -2, effective 0, level unchanged.
        ProgressSnapshot snap;
        snap.total_xp = -5;
        snap.player_level = 1;
        snap.lp = 0;
        snap.max_lp = 0;
        MemoryProgressService progress(snap);
        DG_CHECK_EQ(progress.add_battle_xp(3), -2);
        DG_CHECK_EQ(progress.total_xp(), -2);
        DG_CHECK_EQ(progress.player_level(), 1);
        DG_CHECK(progress.last_battle_xp().has_effective_xp);
        DG_CHECK_EQ(progress.last_battle_xp().effective_xp, 0);
        DG_CHECK(!progress.last_battle_xp().leveled_up);
    }
    {
        // reset_progress_for_new_game / start_new_game_with_difficulty restore
        // current LP and MaxLP to the initial LP (host mirror of the reset
        // helper; native ResetProgressForNewGame is audited separately).
        ProgressSnapshot snap;
        snap.initial_lp = 2;
        snap.lp = 1;
        snap.max_lp = 3;
        MemoryProgressService progress(snap);
        progress.reset_progress_for_new_game();
        DG_CHECK_EQ(progress.get_lp(), 2);
        DG_CHECK_EQ(progress.max_lp(), 2);
        progress.set_max_lp(3);
        progress.start_new_game_with_difficulty(scoring::Difficulty::Hard);
        DG_CHECK_EQ(progress.get_lp(), 2);
        DG_CHECK_EQ(progress.max_lp(), 2);
        DG_CHECK(progress.difficulty() == scoring::Difficulty::Hard);
    }
    {
        // GameOver end-to-end: WB_GameOver calls AddBattleXP(GetRunAlcoholConsumed()).
        // run_alcohol=30 at total 0 -> level 2, total 30, run alcohol zeroed.
        Rig rig;
        rig.progress->set_run_alcohol_consumed(30);
        rig.progress->set_total_xp_and_level(0, 1);
        rig.progress->set_lp(0);
        rig.progress->set_max_lp(0);
        rig.enter(StateIndex::GameOver);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(rig.progress->get_run_alcohol_consumed(), 0);
        DG_CHECK_EQ(rig.progress->total_xp(), 30);
        DG_CHECK_EQ(rig.progress->player_level(), 2);
        DG_CHECK_EQ(rig.progress->get_lp(), 0);
        DG_CHECK_EQ(rig.progress->max_lp(), 0);
        DG_CHECK(trace_has(ctx, "add_battle_xp", "GameOver",
                           "xp=30 total_xp=30 level=2"));
    }
    {
        // GameOver end-to-end level-up to 3 with LP carry (total 62, level 2,
        // +1 run alcohol -> row 3 LP=1 -> MaxLP 1, LP 1).
        Rig rig;
        rig.progress->set_run_alcohol_consumed(1);
        rig.progress->set_total_xp_and_level(62, 2);
        rig.progress->set_lp(0);
        rig.progress->set_max_lp(0);
        rig.enter(StateIndex::GameOver);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(rig.progress->get_run_alcohol_consumed(), 0);
        DG_CHECK_EQ(rig.progress->total_xp(), 63);
        DG_CHECK_EQ(rig.progress->player_level(), 3);
        DG_CHECK_EQ(rig.progress->max_lp(), 1);
        DG_CHECK_EQ(rig.progress->get_lp(), 1);
        DG_CHECK(trace_has(ctx, "add_battle_xp", "GameOver",
                           "xp=1 total_xp=63 level=3"));
    }
}

DG_TEST(r15_ending_family_flows) {
    {
        Rig rig;
        rig.session.enter_ending(rig.machine, 1);
        DG_CHECK(trace_has(rig.ctx(), "ending_trigger", "Ending",
                           "ending_id=1 -> Ending_01 T29 blocked_reclassified"));
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("GameOver"));
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
        DG_CHECK(ctx.active_state == StateIndex::GameOver);
        DG_CHECK_EQ(ctx.last_ending_id, 1);
        DG_CHECK_EQ(ctx.ending_message, std::string("Ending ID 1"));
        DG_CHECK_EQ(rig.progress->achieved_endings().size(), static_cast<std::size_t>(1));
        if (!rig.progress->achieved_endings().empty()) {
            DG_CHECK_EQ(rig.progress->achieved_endings()[0], 1);
        }
        DG_CHECK(trace_has(ctx, "enter", "Ending_01"));
        DG_CHECK(trace_has(ctx, "ending_message", "Ending_01", "Ending ID 1"));
        DG_CHECK(trace_has(ctx, "ending_presentation", "Ending_01",
                           "ending_id=1 growth_screen=false growth_left_only=false "
                           "growth_retry_key= command_none=true"));
        DG_CHECK(trace_has(ctx, "script", "Ending_01", "CS_Battle_GameOver sync"));
        DG_CHECK(trace_has(ctx, "delay", "Ending_01",
                           "WB_Ending_Kari Delay before AchieveEnding"));
        DG_CHECK(trace_has(ctx, "achieve_ending", "Ending_01", "ending_id=1"));
        DG_CHECK(trace_has(ctx, "transition", "Ending_01",
                           "to=GameOver T28 WB_Ending_Kari To GameOver"));
        DG_CHECK(trace_has(ctx, "enter", "GameOver"));
        DG_CHECK(trace_has(ctx, "growth_transition", "GameOver"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_Ending_Kari"));
        DG_CHECK(rig.presentation->has("set_text",
                                       "WB_Ending_Kari.Message=Ending ID 1"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_GameOver"));
    }
    {
        Rig rig;
        rig.session.enter_ending(rig.machine, 2);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("GameOver"));
        DG_CHECK_EQ(ctx.last_ending_id, 2);
        DG_CHECK_EQ(ctx.ending_message, std::string("Ending ID 2"));
        DG_CHECK_EQ(rig.progress->achieved_endings().size(), static_cast<std::size_t>(1));
        if (!rig.progress->achieved_endings().empty()) {
            DG_CHECK_EQ(rig.progress->achieved_endings()[0], 2);
        }
        DG_CHECK(trace_has(ctx, "ending_presentation", "Ending_02",
                           "ending_id=2 growth_screen=true growth_left_only=false "
                           "growth_retry_key=SYS_05BTN_END_020 command_none=false"));
        DG_CHECK(trace_has(ctx, "transition", "Ending_02",
                           "to=GameOver T28 hypothesized inherited ending "
                           "family behavior (Q2)"));
        DG_CHECK(rig.presentation->has("set_text",
                                       "WB_Ending_Kari.Message=Ending ID 2"));
    }
    {
        // Unknown ending id -> Ending template, no successor (terminal).
        Rig rig;
        rig.session.enter_ending(rig.machine, 99);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("Ending"));
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
        DG_CHECK(ctx.active_state == StateIndex::Ending);
        DG_CHECK_EQ(ctx.last_ending_id, -1);
        DG_CHECK(ctx.ending_message.empty());
        DG_CHECK(rig.progress->achieved_endings().empty());
        DG_CHECK(trace_has(ctx, "ending_trigger", "Ending",
                           "ending_id=99 -> Ending T29 blocked_reclassified"));
        DG_CHECK(trace_has(ctx, "enter", "Ending"));
        DG_CHECK(trace_has(ctx, "ending_template", "Ending",
                           "Ending ID=-1 GetDisplayText formats Name/ID; "
                           "no transition observed (Q2)"));
        DG_CHECK(!has_transition(ctx, "T28"));
        DG_CHECK(rig.scripts->calls().empty());
        rig.step(2);
        DG_CHECK_EQ(top_name(rig), std::string("Ending"));
    }
}

DG_TEST(r15_pause_menu_block_and_open) {
    {
        Rig rig;
        rig.session.install(rig.machine);
        rig.step();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        rig.push(session_events::kPause);
        rig.step();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK_EQ(rig.game_menu->open_count(), 1);
        DG_CHECK(trace_has(rig.ctx(), "open_game_menu", "PlayDrinkToBoard", "game_menu"));

        rig.ctx().menu_blocked = true;
        rig.push(session_events::kPause);
        rig.step();
        DG_CHECK_EQ(rig.game_menu->open_count(), 1);
        DG_CHECK(trace_has(rig.ctx(), "menu_blocked", "PlayDrinkToBoard",
                           "bBlocksGameMenu=true pause_ignored"));
    }
    {
        // Cheer carries bBlocksGameMenu=true; a pause event delivered to the
        // raw state handler before its safe-pop is applied is ignored.
        Rig rig;
        auto cheer = make_state(StateIndex::Cheer, rig.ctx_ptr());
        rig.ctx().menu_blocked = true;
        dg::core::Event pause;
        pause.type = session_events::kPause;
        const dg::core::EventResult result = cheer->handle_event(rig.machine, pause);
        DG_CHECK(result == dg::core::EventResult::Consumed);
        DG_CHECK(trace_has(rig.ctx(), "menu_blocked", "Cheer",
                           "bBlocksGameMenu=true pause_ignored"));
        DG_CHECK_EQ(rig.game_menu->open_count(), 0);

        rig.ctx().menu_blocked = false;
        const dg::core::EventResult open_result = cheer->handle_event(rig.machine, pause);
        DG_CHECK(open_result == dg::core::EventResult::Consumed);
        DG_CHECK(trace_has(rig.ctx(), "open_game_menu", "Cheer", "game_menu"));
        DG_CHECK_EQ(rig.game_menu->open_count(), 1);
    }
    {
        // Entering Cheer through the machine records menu_block and sets the flag;
        // the safe Cheer pops back to the caller and restores its menu policy.
        Rig rig;
        rig.session.install(rig.machine);
        rig.step();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        rig.session.enter_state(rig.machine, StateIndex::Cheer);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
        DG_CHECK(ctx.active_state == StateIndex::PlayDrinkToBoard);
        DG_CHECK(trace_has(ctx, "enter", "Cheer"));
        DG_CHECK(trace_has(ctx, "menu_block", "Cheer", "bBlocksGameMenu=true"));
        DG_CHECK(!ctx.menu_blocked);
    }
}

DG_TEST(p86_recovered_victory_coin_default_in_session) {
    // No ScoringHooks override: Cheer computes the recovered g02/p07 overkill
    // and battle alcohol score from real drink state, and BustBartender uses
    // the recovered p07 U08 CalcVictoryCoinReward default through
    // scoring::evaluate_victory_coin_reward.
    {
        // P03-C wired path: rule 1 (MultiplyCostCoin x2) + Miser soul (x2).
        // Post-drink Fam 118/6 => excess 112 >= margin 10, player 2/14 =>
        // alcohol score 120; base = 2*120 + 5*112 = 800; x2 x2 -> 3200.
        Rig rig;
        rig.progress->set_coin(5);
        rig.ctx().active_fam_rule_id = 1;
        rig.ctx().has_miser_soul = true;
        rig.ctx().player_intoxication = 0;
        rig.ctx().player_alcohol_max = 14;
        rig.ctx().fam_intoxication = 100;
        rig.ctx().fam_alcohol_max = 6;
        rig.ctx().player_drink_id = 10;
        rig.ctx().fam_drink_id = 40;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("ChoiseSkillItem"));
        DG_CHECK_EQ(ctx.overkill_excess, 112);
        DG_CHECK_EQ(ctx.battle_alcohol_score, 120);
        DG_CHECK(trace_has(ctx, "overkill", "Cheer",
                           "excess=112 margin=10 overkill=true alcohol_score=120"));
        DG_CHECK(trace_has(ctx, "victory_coin", "BustBartender",
                           "base=800 coins=3200 resolved=true"));
        DG_CHECK(trace_has(ctx, "add_coin", "BustBartender",
                           "amount=3200 coin=5->3205"));
        DG_CHECK_EQ(rig.progress->coin(), 3205);
        DG_CHECK_EQ(ctx.last_coin_delta, 3200);
        DG_CHECK(ctx.last_fam_busted);
    }
    {
        // Fam bust with overflow 5 below the margin 10: overkill=false and
        // overkill_excess=0; alcohol score 12 => base = 2*12 = 24; no rule/miser.
        Rig rig;
        rig.progress->set_coin(0);
        rig.ctx().active_fam_rule_id = 0;
        rig.ctx().has_miser_soul = false;
        rig.ctx().player_intoxication = 0;
        rig.ctx().player_alcohol_max = 14;
        rig.ctx().fam_intoxication = 10;
        rig.ctx().fam_alcohol_max = 6;
        rig.ctx().player_drink_id = 10;
        rig.ctx().fam_drink_id = 10;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("ChoiseSkillItem"));
        DG_CHECK_EQ(ctx.overkill_excess, 0);
        DG_CHECK_EQ(ctx.battle_alcohol_score, 12);
        DG_CHECK(trace_has(ctx, "overkill", "Cheer",
                           "fam=11/6 excess=5 margin=10 overkill=false alcohol_score=12"));
        DG_CHECK(trace_has(ctx, "victory_coin", "BustBartender",
                           "base=24 coins=24 resolved=true"));
        DG_CHECK(trace_has(ctx, "add_coin", "BustBartender",
                           "amount=24 coin=0->24"));
        DG_CHECK_EQ(rig.progress->coin(), 24);
        DG_CHECK_EQ(ctx.last_coin_delta, 24);
        DG_CHECK(ctx.last_fam_busted);
    }
}

DG_TEST(fix12_cheer_overkill_wiring_states_hooks_and_observer) {
    // Safe round: overkill is evaluated every Cheer even when nobody busts.
    {
        Rig rig;
        rig.ctx().active_fam_rule_id = 0;
        rig.ctx().player_intoxication = 0;
        rig.ctx().player_alcohol_max = 14;
        rig.ctx().fam_intoxication = 0;
        rig.ctx().fam_alcohol_max = 6;
        rig.ctx().player_drink_id = 10;
        rig.ctx().fam_drink_id = 10;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(rig.machine.depth(), std::size_t(0)); // pop (no overlay below in this rig)
        DG_CHECK(trace_has(ctx, "cheer_safe", "Cheer", "Busted=None"));
        DG_CHECK_EQ(ctx.overkill_excess, 0);
        DG_CHECK_EQ(ctx.battle_alcohol_score, 2);
        DG_CHECK(trace_has(ctx, "overkill", "Cheer",
                           "player=1/14 fam=1/6 excess=0 margin=10 overkill=false "
                           "alcohol_score=2"));
        DG_CHECK(!trace_has(ctx, "victory_coin", "BustBartender"));
    }
    // ScoringHooks.overkill_predicate overrides the recovered predicate: false
    // suppresses the overkill bonus even with real excess 112, true accepts a
    // below-margin excess 5 for ctx.overkill_excess (the coin calculator then
    // still applies its own recovered margin check).
    {
        SessionDependencies deps;
        deps.scoring_hooks.overkill_predicate = [](int, int, bool) { return false; };
        Rig rig(std::move(deps));
        rig.ctx().active_fam_rule_id = 0;
        rig.ctx().has_miser_soul = false;
        rig.ctx().player_intoxication = 0;
        rig.ctx().player_alcohol_max = 14;
        rig.ctx().fam_intoxication = 100;
        rig.ctx().fam_alcohol_max = 6;
        rig.ctx().player_drink_id = 10;
        rig.ctx().fam_drink_id = 40;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        // Rule 0: player drink 10 -> 1/14, fam drink 40 -> 109/6, excess 103.
        DG_CHECK_EQ(ctx.overkill_excess, 0);
        DG_CHECK_EQ(ctx.battle_alcohol_score, 110);
        DG_CHECK(trace_has(ctx, "overkill", "Cheer",
                           "player=1/14 fam=109/6 excess=103 margin=10 overkill=false "
                           "alcohol_score=110"));
        DG_CHECK(trace_has(ctx, "victory_coin", "BustBartender",
                           "base=220 coins=220 resolved=true"));
        DG_CHECK_EQ(rig.progress->coin(), 220);
    }
    {
        SessionDependencies deps;
        deps.scoring_hooks.overkill_predicate = [](int, int, bool) { return true; };
        Rig rig(std::move(deps));
        rig.ctx().active_fam_rule_id = 0;
        rig.ctx().has_miser_soul = false;
        rig.ctx().player_intoxication = 0;
        rig.ctx().player_alcohol_max = 14;
        rig.ctx().fam_intoxication = 10;
        rig.ctx().fam_alcohol_max = 6;
        rig.ctx().player_drink_id = 10;
        rig.ctx().fam_drink_id = 10;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(ctx.overkill_excess, 5);
        DG_CHECK(trace_has(ctx, "overkill", "Cheer",
                           "fam=11/6 excess=5 margin=10 overkill=true alcohol_score=12"));
        // excess 5 < recovered margin 10: CalcVictoryCoinReward adds no bonus.
        DG_CHECK(trace_has(ctx, "victory_coin", "BustBartender",
                           "base=24 coins=24 resolved=true"));
    }
    // Observer sees the post-drink state after the trace record is emitted.
    {
        int calls = 0;
        int seen_overkill_excess = -1;
        int seen_alcohol_score = -1;
        bool record_present = false;
        SessionDependencies deps;
        deps.policies.on_overkill_evaluated =
            [&](const SessionContext& ctx) {
                ++calls;
                seen_overkill_excess = ctx.overkill_excess;
                seen_alcohol_score = ctx.battle_alcohol_score;
                record_present = trace_has(ctx, "overkill", "Cheer", "overkill=");
            };
        Rig rig(std::move(deps));
        rig.ctx().active_fam_rule_id = 1;
        rig.ctx().has_miser_soul = false;
        rig.ctx().player_intoxication = 0;
        rig.ctx().player_alcohol_max = 14;
        rig.ctx().fam_intoxication = 100;
        rig.ctx().fam_alcohol_max = 6;
        rig.ctx().player_drink_id = 10;
        rig.ctx().fam_drink_id = 40;
        rig.enter(StateIndex::Cheer);
        DG_CHECK_EQ(calls, 1);
        DG_CHECK_EQ(seen_overkill_excess, 112);
        DG_CHECK_EQ(seen_alcohol_score, 120);
        DG_CHECK(record_present);
    }
}

DG_TEST(fix12_bust_both_draw_coin_flow_deferred) {
    // fix12 F1 (agent-25): original GA_MainGameState_BustBoth K2_ActivateAbility
    // @604 -> @127 RunScriptAsync(CS_Battle_Draw); the decoded CS_Battle_Draw
    // commands (AddCoinBattleWin @26 -> HideCoinUI @30 -> RestartMainGame @45)
    // execute inside the async script before OnCompleted (see a46 finding C);
    // the memory runner defers the whole script body until pump so nothing may
    // happen at entry.
    {
        Rig rig({}, false);  // deferred MemoryScriptRunner: async waits for pump
        rig.progress->set_coin(5);
        rig.ctx().active_fam_rule_id = 1;  // MultiplyCostCoin x2
        rig.ctx().has_miser_soul = false;
        rig.ctx().battle_alcohol_score = 120;
        rig.ctx().overkill_excess = 112;
        rig.enter(StateIndex::BustBoth);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(rig.scripts->calls().size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(rig.scripts->calls().front().script, std::string("CS_Battle_Draw"));
        DG_CHECK(rig.scripts->calls().front().async);
        DG_CHECK_EQ(rig.scripts->pending_count(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(top_name(rig), std::string("BustBoth"));
        DG_CHECK_EQ(rig.progress->coin(), 5);
        DG_CHECK(!trace_has(ctx, "restart_main_game"));
        DG_CHECK(!trace_has(ctx, "start_game_phase", "BustBoth"));
        DG_CHECK(!trace_has(ctx, "victory_coin", "BustBoth"));
        DG_CHECK(!trace_has(ctx, "add_coin", "BustBoth"));
        DG_CHECK(!rig.presentation->has("widget_function", "WB_MainGame.OutCoinUI"));
        DG_CHECK(!rig.presentation->has("hide_widget", "WB_MainGame"));
        DG_CHECK(!rig.presentation->has("show_widget", "WB_Ending_Kari"));
        DG_CHECK(ctx.last_bust_transition.empty());

        // The decoded script body executes in order before script_completed:
        // PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin(reward)
        // -> HideCoinUI -> RestartMainGame -> script_completed -> Start.
        rig.session.pump(rig.machine);
        rig.step();
        const SessionContext& done = rig.ctx();
        DG_CHECK_EQ(rig.progress->coin(), 1605);
        DG_CHECK_EQ(done.last_coin_delta, 1600);
        DG_CHECK(trace_has(done, "script_completed", "BustBoth", "CS_Battle_Draw"));
        DG_CHECK(trace_has(done, "script_command", "BustBoth",
                           "AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin"));
        DG_CHECK(trace_has(done, "victory_coin", "BustBoth",
                           "base=800 coins=1600 resolved=true unresolved="));
        DG_CHECK(trace_has(done, "add_coin", "BustBoth",
                           "amount=1600 coin=5->1605"));
        DG_CHECK(trace_has(done, "script_command", "BustBoth", "HideCoinUI"));
        DG_CHECK(trace_has(done, "script_command", "BustBoth", "RestartMainGame"));
        // BP_ChobiCommand_HideCoinUI_C: WB_MainGame.OutCoinUI() widget
        // function, not hiding the WB_MainGame widget itself.
        DG_CHECK(rig.presentation->has("widget_function", "WB_MainGame.OutCoinUI"));
        DG_CHECK(!rig.presentation->has("hide_widget", "WB_MainGame"));
        DG_CHECK(rig.presentation->has("coin_display", "old=5 new=1605"));
        // CurveFloat_WinItemDrop @3758 belongs to the Start Select Reward Item
        // @7302 subgraph, not CS_Battle_Draw/AddCoinBattleWin.
        DG_CHECK(!rig.presentation->has("sequence", "CurveFloat_WinItemDrop"));
        DG_CHECK(trace_has(done, "restart_main_game", "BustBoth",
                           "RestartMainGame 0x144df5ed0"));
        DG_CHECK(trace_has(done, "start_game_phase", "BustBoth",
                           "StartGamePhase 0x144df8240"));
        DG_CHECK(trace_has(done, "transition", "BustBoth",
                           "to=Start T27 CS_Battle_Draw -> RestartMainGame -> StartGamePhase -> GA_MainGameState_Start"));
        DG_CHECK(done.board_glasses.empty());
        DG_CHECK_EQ(done.board_glass_count, 0);
        DG_CHECK_EQ(done.player_glass_slot, -1);
        DG_CHECK_EQ(done.fam_glass_slot, -1);
        DG_CHECK_EQ(done.both_glass_slot, -1);
        DG_CHECK(!done.fam_glass_selected);
        DG_CHECK(done.start_game_phase_finished_opening);
        DG_CHECK_EQ(trace_count(done, "victory_coin", "BustBoth"), 1);
        DG_CHECK_EQ(trace_count(done, "add_coin", "BustBoth"), 1);
        const int script_idx = trace_index(done, "script", "BustBoth", "CS_Battle_Draw async");
        const int cmd_idx = trace_index(done, "script_command", "BustBoth",
                                        "AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin");
        const int restart_idx = trace_index(done, "restart_main_game", "BustBoth");
        const int start_idx = trace_index(done, "start_game_phase", "BustBoth");
        const int completed_idx =
            trace_index(done, "script_completed", "BustBoth", "CS_Battle_Draw");
        const int trans_idx = trace_index(done, "transition", "BustBoth", "to=Start T27");
        DG_CHECK(script_idx >= 0 && script_idx < cmd_idx && cmd_idx < restart_idx);
        DG_CHECK(restart_idx < start_idx);
        DG_CHECK(start_idx < completed_idx);
        DG_CHECK(completed_idx < trans_idx);
        rig.step(2);
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
    }
    {
        // OnAborted drives the same continuation (original BustBoth OnAborted
        // @532 -> K2_EndAbility @10); an aborted script cannot strand the turn.
        Rig rig({}, false);
        rig.ctx().player_intoxication = 8;
        rig.ctx().fam_intoxication = 8;
        rig.ctx().player_drink_id = 40;
        rig.ctx().fam_drink_id = 40;
        rig.enter(StateIndex::Cheer);
        DG_CHECK_EQ(top_name(rig), std::string("BustBoth"));
        DG_CHECK_EQ(rig.ctx().last_bust_outcome, std::string("BustBoth"));
        DG_CHECK(trace_has(rig.ctx(), "script", "BustBoth", "CS_Battle_Draw async"));
        DG_CHECK(rig.scripts->has_pending());
        DG_CHECK(rig.scripts->has_call("CS_Battle_Draw"));
        rig.scripts->abort_pending();
        rig.step(3);
        const SessionContext& done = rig.ctx();
        DG_CHECK(trace_has(done, "script_command", "BustBoth", "RestartMainGame"));
        DG_CHECK(trace_has(done, "transition", "Start", "to=PlayDrinkToBoard T01"));
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
    }
    // Decoded script flow used by the session (never host guesses).
    const scoring::BattleCoinFlowPlan draw =
        scoring::plan_battle_coin_flow("CS_Battle_Draw");
    DG_CHECK(draw.known_script);
    DG_CHECK(draw.runs_add_coin_battle_win);
    DG_CHECK(draw.runs_hide_coin_ui);
    DG_CHECK(draw.runs_restart_main_game);
    DG_CHECK(!draw.runs_show_overkill_bonus);
    DG_CHECK(!draw.runs_show_level_up);
    DG_CHECK(!draw.runs_start_search_mode);
}

DG_TEST(fix12_bustbartender_result_lifecycle_and_script_choice) {
    // fix12 F2 (agent-25): original GA_MainGameState_BustBartender
    // K2_ActivateAbility @6117 gate -> Bust @6909 -> MarkFamWon @4349 ->
    // SwitchValue @4546 runs exactly ONE script (fam_won=true ->
    // CS_EVENT_010_00, false -> CS_Battle_Win, async) -> WB_CoinFlip @4963 ->
    // decoded commands -> Delay(3.0) @1687 -> Out Coin UI @1485 ->
    // OnPressedAccept @1521 -> Turn.End @875 -> ChoiseSkillItem (T26).
    {
        Rig rig({}, false);
        rig.progress->set_coin(5);
        rig.ctx().active_fam_rule_id = 1;
        rig.ctx().has_miser_soul = false;
        rig.ctx().battle_alcohol_score = 120;
        rig.ctx().overkill_excess = 112;
        rig.enter(StateIndex::BustBartender);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(rig.scripts->calls().size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(rig.scripts->calls().front().script, std::string("CS_EVENT_010_00"));
        DG_CHECK(rig.scripts->calls().front().async);
        DG_CHECK(!rig.scripts->has_call("CS_Battle_Win"));
        DG_CHECK(rig.scripts->pending_count() == 1);
        DG_CHECK(rig.progress->fam_won());
        DG_CHECK_EQ(rig.progress->coin(), 5);
        DG_CHECK_EQ(top_name(rig), std::string("BustBartender"));
        DG_CHECK_EQ(ctx.last_bust_transition, std::string(""));
        DG_CHECK(trace_has(ctx, "mark_fam_won", "BustBartender", "MarkFamWon=true fam_won=true"));
        DG_CHECK(trace_has(ctx, "script_select", "BustBartender",
                           "MarkFamWon=true -> CS_EVENT_010_00 (SwitchValue @4546)"));
        // Default bIsRecoverCoinFlip=false: @6117 JumpIfNot -> Bust @6168;
        // the WB_CoinFlip_C @4963 / Start CoinFlip @6153 path is NOT taken.
        DG_CHECK(!trace_has(ctx, "coin_flip_ui", "BustBartender"));
        DG_CHECK(!rig.presentation->has("show_widget", "WB_CoinFlip"));
        DG_CHECK(!rig.presentation->has("show_widget", "WB_CoinFlipResult"));
        DG_CHECK(!trace_has(ctx, "victory_coin", "BustBartender"));
        DG_CHECK(!trace_has(ctx, "add_coin", "BustBartender"));
        DG_CHECK(!trace_has(ctx, "transition", "BustBartender"));
        DG_CHECK(!rig.presentation->has("widget_function", "WB_MainGame.OutCoinUI"));
        DG_CHECK(!rig.presentation->has("hide_widget", "WB_MainGame"));

        // Completion runs the decoded CS_EVENT_010_00 commands, the coin-UI
        // continuation, Turn.End broadcast and T26 exactly once.
        rig.session.pump(rig.machine);
        rig.step(2);
        const SessionContext& done = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("ChoiseSkillItem"));
        DG_CHECK_EQ(done.last_bust_transition, std::string("T26"));
        DG_CHECK_EQ(done.last_coin_delta, 1600);
        DG_CHECK_EQ(rig.progress->coin(), 1605);
        DG_CHECK_EQ(trace_count(done, "victory_coin", "BustBartender"), 1);
        DG_CHECK_EQ(trace_count(done, "add_coin", "BustBartender"), 1);
        DG_CHECK(trace_has(done, "victory_coin", "BustBartender",
                           "base=800 coins=1600 resolved=true"));
        DG_CHECK(trace_has(done, "add_coin", "BustBartender",
                           "amount=1600 coin=5->1605"));
        DG_CHECK(trace_has(done, "script_command", "BustBartender", "ShowOverkillBonus"));
        DG_CHECK(trace_has(done, "script_command", "BustBartender",
                           "AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin"));
        DG_CHECK(trace_has(done, "script_command", "BustBartender", "HideCoinUI"));
        DG_CHECK(trace_has(done, "script_command", "BustBartender", "HideOverkillBonus"));
        DG_CHECK(trace_has(done, "script_command", "BustBartender", "ShowLevelUp"));
        DG_CHECK(trace_has(done, "script_command", "BustBartender", "StartSearchMode win=true"));
        DG_CHECK(trace_has(done, "search_mode_start", "BustBartender",
                           "SearchModeService::start(true, false) <- CS_EVENT_010_00 StartSearchMode"));
        DG_CHECK_EQ(rig.search_mode->calls().size(), static_cast<std::size_t>(1));
        if (!rig.search_mode->calls().empty()) {
            DG_CHECK(rig.search_mode->calls().front().arg_a);
            DG_CHECK(!rig.search_mode->calls().front().arg_b);
        }
        DG_CHECK(rig.presentation->has("show_widget", "WB_OverkillBonus"));
        // BP_ChobiCommand_HideCoinUI_C: WB_MainGame.OutCoinUI() widget
        // function, not hiding the WB_MainGame widget itself.
        DG_CHECK(rig.presentation->has("widget_function", "WB_MainGame.OutCoinUI"));
        DG_CHECK(!rig.presentation->has("hide_widget", "WB_MainGame"));
        DG_CHECK(rig.presentation->has("hide_widget", "WB_OverkillBonus"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_LevelUpOk"));
        DG_CHECK(rig.presentation->has("coin_display", "old=5 new=1605"));
        DG_CHECK(!rig.presentation->has("sequence", "CurveFloat_WinItemDrop"));
        DG_CHECK(trace_has(done, "wait_delay", "BustBartender",
                           "Delay=3.000000 SkipOffset=1367"));
        DG_CHECK(trace_has(done, "coin_ui", "BustBartender",
                           "WB_MainGame Out Coin UI -> OnPressedAccept"));
        DG_CHECK(trace_has(done, "send_event", "BustBartender", "Turn.End"));
        DG_CHECK(trace_has(done, "transition", "BustBartender",
                           "to=ChoiseSkillItem T26"));
        const int mark_idx = trace_index(done, "mark_fam_won", "BustBartender");
        const int script_idx =
            trace_index(done, "script", "BustBartender", "CS_EVENT_010_00 async");
        const int cmd_idx = trace_index(done, "script_command", "BustBartender",
                                        "AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin");
        const int completed_idx =
            trace_index(done, "script_completed", "BustBartender", "CS_EVENT_010_00");
        const int coin_idx = trace_index(done, "victory_coin", "BustBartender");
        const int add_idx = trace_index(done, "add_coin", "BustBartender");
        const int delay_idx =
            trace_index(done, "wait_delay", "BustBartender", "Delay=3.000000");
        const int turn_end_idx = trace_index(done, "send_event", "BustBartender", "Turn.End");
        const int transition_idx =
            trace_index(done, "transition", "BustBartender", "to=ChoiseSkillItem T26");
        DG_CHECK(mark_idx >= 0 && mark_idx < script_idx);
        // Decoded script commands execute inside CS_EVENT_010_00 before
        // OnCompleted (script_completed); the PopCoin continuation follows.
        DG_CHECK(script_idx < cmd_idx && cmd_idx < coin_idx && coin_idx < add_idx);
        DG_CHECK(add_idx < completed_idx && completed_idx < delay_idx);
        DG_CHECK(delay_idx < turn_end_idx && turn_end_idx < transition_idx);
        DG_CHECK_EQ(rig.scripts->calls().size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(rig.scripts->completed().size(), static_cast<std::size_t>(1));
        DG_CHECK(!rig.scripts->has_pending());
    }
    {
        // fam_won already true at entry (repeat win): original MarkFamWon
        // returns FALSE (bFamWon +0x1b8 already set), so SwitchValue selects
        // CS_Battle_Win only; its decoded commands and a single reward apply.
        SessionDependencies deps;
        deps.scoring_hooks.victory_coin_reward =
            [](const scoring::VictoryCoinInput&) -> std::optional<int> { return 100; };
        Rig rig(std::move(deps), false);
        rig.progress->set_coin(5);
        DG_CHECK(rig.progress->mark_fam_won());
        rig.enter(StateIndex::BustBartender);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(rig.scripts->calls().size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(rig.scripts->calls().front().script, std::string("CS_Battle_Win"));
        DG_CHECK(rig.scripts->calls().front().async);
        DG_CHECK(!rig.scripts->has_call("CS_EVENT_010_00"));
        DG_CHECK(trace_has(ctx, "script_select", "BustBartender",
                           "MarkFamWon=false -> CS_Battle_Win (SwitchValue @4546)"));
        DG_CHECK_EQ(rig.progress->coin(), 5);
        DG_CHECK(trace_has(ctx, "mark_fam_won", "BustBartender",
                           "MarkFamWon=false fam_won=true"));
        rig.session.pump(rig.machine);
        rig.step(2);
        const SessionContext& done = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("ChoiseSkillItem"));
        DG_CHECK_EQ(rig.progress->coin(), 105);
        DG_CHECK_EQ(trace_count(done, "add_coin", "BustBartender"), 1);
        DG_CHECK(trace_has(done, "victory_coin", "BustBartender",
                           "base=100 coins=100 resolved=true"));
        DG_CHECK(trace_has(done, "script_command", "BustBartender", "HideCoinUI"));
        DG_CHECK(trace_has(done, "script_command", "BustBartender", "StartSearchMode win=true"));
        DG_CHECK(trace_has(done, "transition", "BustBartender",
                           "to=ChoiseSkillItem T26"));
        DG_CHECK(!rig.presentation->has("show_widget", "WB_CoinFlip"));
        // BP_ChobiCommand_HideCoinUI_C: WB_MainGame.OutCoinUI() widget
        // function, not hiding the WB_MainGame widget itself.
        DG_CHECK(rig.presentation->has("widget_function", "WB_MainGame.OutCoinUI"));
        DG_CHECK(!rig.presentation->has("hide_widget", "WB_MainGame"));
    }
    {
        // bIsRecoverCoinFlip=true + CoinFlip Result true: K2_ActivateAbility
        // @6117 falls through to Start CoinFlip @6153 -> WB_CoinFlip_C @4963
        // -> OnPressed_Event @7170 -> Result @7282 RandomBool @6919 (fixed
        // true) -> WB_CoinFlipResult @6959 -> WaitDelay(2.0) @7100 resume@15
        // -> Shuffle(false) @95 -> Restart loop -> Turn.End @875 ->
        // ChoiseSkillItem_C @1088. No MarkFamWon, no result script, no coin.
        Rig rig({}, false);
        rig.progress->set_coin(5);
        rig.ctx().b_is_recover_coin_flip = true;
        rig.ctx().recover_coin_flip_fix_result = true;
        rig.ctx().recover_coin_flip_result = true;
        rig.ctx().overkill_excess = 112;
        rig.enter(StateIndex::BustBartender);
        const SessionContext& done = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("ChoiseSkillItem"));
        DG_CHECK_EQ(done.last_bust_transition, std::string("T26"));
        DG_CHECK(rig.scripts->calls().empty());
        DG_CHECK(!rig.progress->fam_won());
        DG_CHECK_EQ(rig.progress->coin(), 5);
        DG_CHECK(trace_has(done, "coin_flip_ui", "BustBartender",
                           "Start CoinFlip @6153 -> WB_CoinFlip Create @4963 -> "
                           "AddToViewport(0) @5035"));
        DG_CHECK(trace_has(done, "coin_flip_result", "BustBartender",
                           "CoinFlipResult=true source=fixed"));
        DG_CHECK(trace_has(done, "wait_delay", "BustBartender",
                           "WaitDelay=2.000000 IsFront=true"));
        DG_CHECK(trace_has(done, "shuffle", "BustBartender", "Shuffle(false)@95"));
        DG_CHECK(trace_has(done, "restart_glasses", "BustBartender",
                           "RestartGlassLoop@150"));
        DG_CHECK(!trace_has(done, "mark_fam_won", "BustBartender"));
        DG_CHECK(!trace_has(done, "script_select", "BustBartender"));
        DG_CHECK(!trace_has(done, "victory_coin", "BustBartender"));
        DG_CHECK(!trace_has(done, "add_coin", "BustBartender"));
        DG_CHECK(trace_has(done, "send_event", "BustBartender", "Turn.End"));
        DG_CHECK(trace_has(done, "transition", "BustBartender",
                           "to=ChoiseSkillItem T26"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_CoinFlip"));
        DG_CHECK(rig.presentation->has("hide_widget", "WB_CoinFlip"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_CoinFlipResult"));
        DG_CHECK(!rig.presentation->has("show_widget", "WB_OverkillBonus"));
        DG_CHECK(!rig.presentation->has("widget_function", "WB_MainGame.OutCoinUI"));
        DG_CHECK(!rig.presentation->has("hide_widget", "WB_MainGame"));
    }
    {
        // bIsRecoverCoinFlip=true + CoinFlip Result false: OnPressed_Event
        // result false -> @830 localcall Bust (same path as default):
        // MarkFamWon @4349 returns TRUE on the fresh save -> CS_EVENT_010_00
        // -> decoded commands -> T26.
        Rig rig({}, false);
        rig.progress->set_coin(5);
        rig.ctx().active_fam_rule_id = 1;  // MultiplyCostCoin x2
        rig.ctx().has_miser_soul = false;
        rig.ctx().battle_alcohol_score = 120;
        rig.ctx().overkill_excess = 112;
        rig.ctx().b_is_recover_coin_flip = true;
        rig.ctx().recover_coin_flip_fix_result = true;
        rig.ctx().recover_coin_flip_result = false;
        rig.enter(StateIndex::BustBartender);
        DG_CHECK_EQ(top_name(rig), std::string("BustBartender"));
        DG_CHECK(trace_has(rig.ctx(), "coin_flip_result", "BustBartender",
                           "CoinFlipResult=false source=fixed"));
        DG_CHECK(trace_has(rig.ctx(), "wait_delay", "BustBartender",
                           "WaitDelay=2.000000 IsFront=false"));
        DG_CHECK_EQ(rig.scripts->calls().size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(rig.scripts->calls().front().script, std::string("CS_EVENT_010_00"));
        rig.session.pump(rig.machine);
        rig.step(2);
        const SessionContext& done = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("ChoiseSkillItem"));
        DG_CHECK_EQ(rig.progress->coin(), 1605);
        DG_CHECK(trace_has(done, "mark_fam_won", "BustBartender",
                           "MarkFamWon=true fam_won=true"));
        const int coin_ui_idx = trace_index(done, "coin_flip_ui", "BustBartender");
        const int mark_idx = trace_index(done, "mark_fam_won", "BustBartender");
        DG_CHECK(coin_ui_idx >= 0 && coin_ui_idx < mark_idx);
        DG_CHECK(trace_has(done, "transition", "BustBartender",
                           "to=ChoiseSkillItem T26"));
    }
    {
        // Default RNG draw when the host does not fix the recover result:
        // deterministic SplitMix64 draw from ctx.rng, recorded in
        // ctx.recover_coin_flip_result (same host RNG idiom as BustPlayer).
        Rig rig({}, false);
        rig.ctx().b_is_recover_coin_flip = true;
        rig.enter(StateIndex::BustBartender);
        const SessionContext& done = rig.ctx();
        const bool observed = done.recover_coin_flip_result;
        DG_CHECK(trace_has(done, "coin_flip_result", "BustBartender",
                           std::string("CoinFlipResult=") +
                               (observed ? "true" : "false") + " source=rng"));
        if (observed) {
            DG_CHECK_EQ(top_name(rig), std::string("ChoiseSkillItem"));
            DG_CHECK(rig.scripts->calls().empty());
        } else {
            DG_CHECK_EQ(top_name(rig), std::string("BustBartender"));
            DG_CHECK_EQ(rig.scripts->calls().size(), static_cast<std::size_t>(1));
            rig.session.pump(rig.machine);
            rig.step(2);
            DG_CHECK_EQ(top_name(rig), std::string("ChoiseSkillItem"));
        }
    }
    {
        // OnAborted shares the same continuation: aborting the deferred
        // CS_EVENT_010_00 still runs the decoded commands and reaches T26;
        // overkill_excess==0 skips ShowOverkillBonus (decoded FamOverkill If).
        Rig rig({}, false);
        rig.progress->set_coin(5);
        rig.ctx().overkill_excess = 0;
        rig.enter(StateIndex::BustBartender);
        DG_CHECK(rig.scripts->has_pending());
        rig.scripts->abort_pending();
        rig.step(2);
        const SessionContext& done = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("ChoiseSkillItem"));
        DG_CHECK_EQ(rig.progress->coin(), 5);
        DG_CHECK_EQ(trace_count(done, "victory_coin", "BustBartender"), 1);
        DG_CHECK(!trace_has(done, "script_command", "BustBartender", "ShowOverkillBonus"));
        DG_CHECK(trace_has(done, "script_command", "BustBartender", "HideOverkillBonus"));
        DG_CHECK(!rig.presentation->has("show_widget", "WB_OverkillBonus"));
        DG_CHECK(rig.presentation->has("hide_widget", "WB_OverkillBonus"));
        DG_CHECK(trace_has(done, "transition", "BustBartender",
                           "to=ChoiseSkillItem T26"));
        DG_CHECK_EQ(rig.scripts->aborted().size(), static_cast<std::size_t>(1));
        DG_CHECK(rig.scripts->completed().empty());
    }
}

DG_TEST(fix12_run_script_body_before_completed_and_abort_skips_body) {
    // fix12 helper agent-34 / a46 finding (C): the original executes the
    // decoded result-script commands inside the script (RunScriptAsync)
    // before OnCompleted. SessionContext::run_script therefore invokes the
    // optional on_executed body before recording script_completed and before
    // the on_complete continuation; the abort path skips the body.
    {
        Rig rig({}, false);  // deferred MemoryScriptRunner
        SessionContext& ctx = rig.ctx();
        std::vector<std::string> order;
        ctx.run_script(
            "CS_Unit_Body", true,
            [&order, &ctx]() {
                order.push_back("completed_cb");
                DG_CHECK(trace_has(ctx, "script_completed", "MapEntry", "CS_Unit_Body"));
            },
            ScriptRunArgs{},
            [&order]() { order.push_back("aborted_cb"); },
            [&order, &ctx]() {
                order.push_back("body");
                ctx.record_active("script_command", ctx.current_tick, "BodyCommand");
            });
        DG_CHECK(order.empty());
        DG_CHECK(rig.scripts->has_pending());
        DG_CHECK(trace_has(ctx, "script", "MapEntry", "CS_Unit_Body async"));
        DG_CHECK(!trace_has(ctx, "script_command", "MapEntry", "BodyCommand"));
        DG_CHECK(!trace_has(ctx, "script_completed", "MapEntry", "CS_Unit_Body"));
        rig.scripts->pump();
        DG_CHECK_EQ(order.size(), static_cast<std::size_t>(2));
        DG_CHECK_EQ(order[0], std::string("body"));
        DG_CHECK_EQ(order[1], std::string("completed_cb"));
        const int script_idx =
            trace_index(ctx, "script", "MapEntry", "CS_Unit_Body async");
        const int cmd_idx =
            trace_index(ctx, "script_command", "MapEntry", "BodyCommand");
        const int completed_idx =
            trace_index(ctx, "script_completed", "MapEntry", "CS_Unit_Body");
        DG_CHECK(script_idx >= 0 && script_idx < cmd_idx && cmd_idx < completed_idx);
        DG_CHECK_EQ(ctx.last_script_completed, std::string("CS_Unit_Body"));
        DG_CHECK_EQ(rig.scripts->completed().size(), static_cast<std::size_t>(1));
        DG_CHECK(rig.scripts->aborted().empty());
    }
    {
        Rig rig({}, false);
        SessionContext& ctx = rig.ctx();
        std::vector<std::string> order;
        ctx.run_script(
            "CS_Unit_Abort", true,
            [&order]() { order.push_back("completed_cb"); },
            ScriptRunArgs{},
            [&order, &ctx]() {
                order.push_back("aborted_cb");
                DG_CHECK(trace_has(ctx, "script_aborted", "MapEntry", "CS_Unit_Abort"));
            },
            [&order]() { order.push_back("body"); });
        DG_CHECK(rig.scripts->has_pending());
        rig.scripts->abort_pending();
        DG_CHECK_EQ(order.size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(order[0], std::string("aborted_cb"));
        DG_CHECK(trace_has(ctx, "script_aborted", "MapEntry", "CS_Unit_Abort"));
        DG_CHECK(!trace_has(ctx, "script_completed", "MapEntry", "CS_Unit_Abort"));
        DG_CHECK(!trace_has(ctx, "script_command", "MapEntry", "BodyCommand"));
        DG_CHECK(rig.scripts->completed().empty());
        DG_CHECK_EQ(rig.scripts->aborted().size(), static_cast<std::size_t>(1));
    }
}
