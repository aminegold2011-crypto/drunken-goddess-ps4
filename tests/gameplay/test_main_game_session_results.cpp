// r15 variant states, bust routing, game-over, ending and pause tests.
#include <cstddef>
#include <limits>
#include <memory>
#include <optional>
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

// fix12a agent-6: collect every matching trace index (ordered) so repeated
// decoded commands (CS_EVENT_010_00 HideCoinUI x2) can be order-checked.
std::vector<int> trace_indices(const SessionContext& ctx, std::string_view action,
                               std::string_view state = {},
                               std::string_view detail_sub = {}) {
    std::vector<int> out;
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
        out.push_back(static_cast<int>(i));
    }
    return out;
}

std::vector<int> presentation_indices(const MemoryPresentationService& presentation,
                                      std::string_view kind, std::string_view detail) {
    std::vector<int> out;
    const auto& events = presentation.events();
    for (std::size_t i = 0; i < events.size(); ++i) {
        if (events[i].kind == kind && events[i].detail == detail) {
            out.push_back(static_cast<int>(i));
        }
    }
    return out;
}

int find_trace(const SessionContext& ctx, std::string_view action,
               std::string_view detail_sub = {}) {
    for (std::size_t i = 0; i < ctx.trace.size(); ++i) {
        if (ctx.trace[i].action != action) {
            continue;
        }
        if (!detail_sub.empty() &&
            ctx.trace[i].detail.find(detail_sub) == std::string::npos) {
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
    // Host setup: LP remaining for the coin-flip retry branch.  A fresh
    // recovered subsystem starts with LP=0 (ctor 0x144d11460 @0x144d11683).
    rig.progress->set_lp(3);
    rig.progress->set_max_lp(3);
    rig.ctx().player_intoxication = 8;
    rig.ctx().fam_intoxication = 0;
    rig.ctx().player_drink_id = 40;
    rig.ctx().fam_drink_id = 10;
    // Host-deterministic WB_CoinFlipResult.IsFront=true (T25); RNG-driven
    // paths are covered by fix12_bust_player_rng_coin_flip tests.
    rig.ctx().bust_coin_flip_fix_result = true;
    rig.ctx().bust_coin_flip_result = true;
    rig.enter(StateIndex::Cheer);

    // a54 handoff fix: Start CoinFlip shows WB_CoinFlip and waits for
    // OnPressed -> Result (RandomBool/WB_CoinFlipResult/WaitDelay 2.0).
    DG_CHECK_EQ(top_name(rig), std::string("BustPlayer"));
    DG_CHECK(trace_has(rig.ctx(), "coin_flip_start", "BustPlayer", "StartCoinFlip@3275"));
    DG_CHECK(trace_has(rig.ctx(), "end_ability", "BustPlayer", "K2_EndAbility@368"));
    DG_CHECK(rig.presentation->has("show_widget", "WB_CoinFlip"));
    DG_CHECK(!trace_has(rig.ctx(), "wait_delay", "BustPlayer"));
    DG_CHECK(!has_transition(rig.ctx(), "T25"));
    rig.push(session_events::kCoinFlipPressed);
    rig.step(); // OnPressed_Event -> Result
    DG_CHECK_EQ(top_name(rig), std::string("BustPlayer"));
    DG_CHECK(rig.presentation->has("hide_widget", "WB_CoinFlip"));
    DG_CHECK(rig.presentation->has("show_widget", "WB_CoinFlipResult"));
    // A second press is not delivered to OnPressed anymore (widget removed).
    rig.push(session_events::kCoinFlipPressed);
    rig.step();
    DG_CHECK_EQ(trace_count(rig.ctx(), "wait_delay", "BustPlayer"), 1);
    rig.step(118); // 1 + 118 = 119 ticks after the press: still < 2.0 s
    DG_CHECK_EQ(top_name(rig), std::string("BustPlayer"));
    DG_CHECK(!has_transition(rig.ctx(), "T25"));
    rig.step(); // tick 120 at/after 2.0 s -> OnFinish_37D1 -> T25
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
    DG_CHECK(rig.presentation->has("hide_widget", "WB_CoinFlipResult"));
    DG_CHECK(trace_has(ctx, "coin_flip_finish", "BustPlayer",
                       "OnFinish_37D1@4114 RemoveFromParent(WB_CoinFlipResult)"));
    DG_CHECK(trace_has(ctx, "shuffle", "BustPlayer", "Shuffle(false)@3965"));
    DG_CHECK(trace_has(ctx, "restart_glasses", "BustPlayer", "RestartGlassLoop@2504"));
    DG_CHECK(trace_has(ctx, "send_event", "BustPlayer", "Turn.End"));
    DG_CHECK(trace_has(ctx, "transition", "BustPlayer",
                       "to=ChoiseSkillItem T25 ChoiseSkillItem_C@3070 after Turn.End"));
    DG_CHECK(trace_has(ctx, "end_ability", "BustPlayer", "K2_EndAbility@3260"));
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
        DG_CHECK(rig.presentation->has("out_coin_ui", "WB_MainGame"));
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
        // fix12a helper agent-1: synchronously rig.enter(Cheer) runs Cheer T14
        // -> BustBoth T22 -> CS_Battle_Draw (RestartMainGame 0x144df5ed0) ->
        // T27 Start -> PlayDrinkToBoard. Native RestartMainGame resets both
        // actor statuses before StartGamePhase: status.byte[+0x120]=0
        // (0x144df5f36) and 0x144dab010(status,0,0) (0x144df5f49) sets
        // current alcohol +0x124 = 0, so the live mirrors are cleared here,
        // not left at the pre-restart bust values (17/17).
        DG_CHECK(!ctx.last_player_busted);
        DG_CHECK(!ctx.last_fam_busted);
        DG_CHECK_EQ(ctx.last_bust_outcome, std::string("BustBoth"));
        DG_CHECK(ctx.last_bust_transition.empty());
        DG_CHECK(!ctx.menu_blocked);
        DG_CHECK_EQ(ctx.player_intoxication, 0);
        DG_CHECK_EQ(ctx.fam_intoxication, 0);
        DG_CHECK_EQ(ctx.overkill_excess, 0);
        DG_CHECK_EQ(ctx.battle_alcohol_score, 0);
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
        DG_CHECK(rig.presentation->has("out_coin_ui", "WB_MainGame"));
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
        DG_CHECK_EQ(top_name(rig), std::string("BustPlayer"));
        DG_CHECK(trace_has(rig.ctx(), "script", "BustPlayer",
                           "CS_Battle_Lose async RemainLife=2"));
        DG_CHECK(trace_has(rig.ctx(), "end_ability", "BustPlayer", "K2_EndAbility@368"));
        DG_CHECK(trace_has(rig.ctx(), "coin_flip_start", "BustPlayer", "StartCoinFlip@3275"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_CoinFlip"));
        rig.push(session_events::kCoinFlipPressed);
        rig.step(); // OnPressed -> Result
        rig.step(120); // WaitDelay(2.0) -> OnFinish_37D1
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("ChoiseSkillItem"));
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(ctx.last_bust_transition, std::string("T25"));
        DG_CHECK(trace_has(ctx, "lp_check", "BustPlayer",
                           "GetLP=2 EqualEqual_IntInt(0)=false"));
        DG_CHECK(trace_has(ctx, "wait_delay", "BustPlayer",
                           "WaitDelay=2.000000 IsFront=true"));
        DG_CHECK(trace_has(ctx, "bust_coin_flip_result", "BustPlayer",
                           "CoinFlipResult=true"));
        DG_CHECK(trace_has(ctx, "coin_flip_finish", "BustPlayer",
                           "OnFinish_37D1@4114 RemoveFromParent(WB_CoinFlipResult)"));
        DG_CHECK(trace_has(ctx, "shuffle", "BustPlayer", "Shuffle(false)@3965"));
        DG_CHECK(trace_has(ctx, "send_event", "BustPlayer", "Turn.End"));
        DG_CHECK(trace_has(ctx, "transition", "BustPlayer",
                           "to=ChoiseSkillItem T25 ChoiseSkillItem_C@3070 after Turn.End"));
        DG_CHECK(trace_has(ctx, "end_ability", "BustPlayer", "K2_EndAbility@3260"));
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
        // LP remaining + CoinFlipResult false -> Bust() re-reads GetLP -> T24
        // SearchMode Start(false,false)@3867 + K2_EndAbility@1988 -> pop.
        Rig rig;
        rig.enter(StateIndex::PlayDrinkToBoard);
        rig.progress->set_lp(1);
        rig.ctx().bust_coin_flip_fix_result = true;
        rig.ctx().bust_coin_flip_result = false;
        rig.enter(StateIndex::BustPlayer);
        DG_CHECK_EQ(top_name(rig), std::string("BustPlayer"));
        rig.push(session_events::kCoinFlipPressed);
        rig.step(); // OnPressed -> Result (IsFront=false)
        rig.step(120); // WaitDelay(2.0) -> OnFinish -> Bust @3906
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(ctx.last_bust_transition, std::string("T24"));
        DG_CHECK(trace_has(ctx, "script", "BustPlayer",
                           "CS_Battle_Lose async RemainLife=1"));
        DG_CHECK(trace_has(ctx, "bust_coin_flip_result", "BustPlayer",
                           "CoinFlipResult=false"));
        DG_CHECK(trace_has(ctx, "coin_flip_finish", "BustPlayer",
                           "OnFinish_37D1@4114 RemoveFromParent(WB_CoinFlipResult)"));
        DG_CHECK(trace_has(ctx, "lp_check", "BustPlayer",
                           "Bust@3734 GetLP=1 EqualEqual_IntInt(0)=false"));
        DG_CHECK(trace_has(ctx, "transition", "BustPlayer",
                           "to=SearchMode T24 (subsystem sub-loop)"));
        DG_CHECK(trace_has(ctx, "search_mode_start", "BustPlayer",
                           "SearchModeService::start(false, false)@3867"));
        DG_CHECK(trace_has(ctx, "end_ability", "BustPlayer", "K2_EndAbility@1988"));
        DG_CHECK(!has_transition(ctx, "T23"));
        DG_CHECK(!has_transition(ctx, "T25"));
        DG_CHECK_EQ(rig.search_mode->calls().size(), static_cast<std::size_t>(1));
        if (!rig.search_mode->calls().empty()) {
            DG_CHECK(!rig.search_mode->calls()[0].arg_a);
            DG_CHECK(!rig.search_mode->calls()[0].arg_b);
        }
    }
    {
        // Bust() re-reads GetLP after the 2 s wait: if LP reaches 0 while the
        // coin flip is displayed, OnFinish(false) -> Bust -> DoOnce -> T23
        // GameOver@633 + K2_EndAbility@823 instead of T24.
        Rig rig;
        rig.enter(StateIndex::PlayDrinkToBoard);
        rig.progress->set_lp(1);
        rig.ctx().bust_coin_flip_fix_result = true;
        rig.ctx().bust_coin_flip_result = false;
        rig.enter(StateIndex::BustPlayer);
        DG_CHECK_EQ(top_name(rig), std::string("BustPlayer"));
        rig.push(session_events::kCoinFlipPressed);
        rig.step();
        rig.progress->set_lp(0); // LP changes during the 2.0 s WaitDelay
        rig.step(120);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("GameOver"));
        DG_CHECK_EQ(ctx.last_bust_transition, std::string("T23"));
        DG_CHECK(trace_has(ctx, "lp_check", "BustPlayer",
                           "Bust@3734 GetLP=0 EqualEqual_IntInt(0)=true"));
        DG_CHECK(trace_has(ctx, "transition", "BustPlayer",
                           "to=GameOver T23 Bust@3734 LP==0 -> GameOver_C@633 (DoOnce)"));
        DG_CHECK(trace_has(ctx, "end_ability", "BustPlayer", "K2_EndAbility@823"));
        DG_CHECK(!has_transition(ctx, "T24"));
        DG_CHECK(rig.search_mode->calls().empty());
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
        // fix12/par03 LP residual: ResetProgressForNewGame 0x144d273e0 ->
        // ResetOrTransitionCore 0x144e106f0 recomputes level 1 from XP<30 and
        // ApplyLevelRow 0x144e05e50 sets LP=MaxLP=DT row 1 LP=0 (was host 3).
        DG_CHECK_EQ(rig.progress->get_lp(), 0);
        DG_CHECK_EQ(rig.progress->max_lp(), 0);
        DG_CHECK_EQ(rig.progress->get_run_alcohol_consumed(), 0);
        DG_CHECK_EQ(rig.progress->reset_count(), 1);
        DG_CHECK_EQ(rig.progress->save_count(), 2);
        DG_CHECK(trace_has(ctx, "gameover_retry", "GameOver",
                           "On Retry WB_Choise right button fade_out_delay=0.600000"));
        DG_CHECK(trace_has(ctx, "reset_progress_for_new_game", "GameOver",
                           "K[40] @1252 lp=0"));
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

DG_TEST(fix12_f5_gameover_waits_for_script_completion) {
    // GA_MainGameState_GameOver K2_ActivateAbility @108 RunScriptAsync
    // (CS_Battle_GameOver): OnStarted @192/215 is a no-op; WB_GameOver_C is
    // created only from the shared completion block @508 reached by
    // OnCompleted @256/279, OnAborted @320/343 and OnFailed @384/407.
    {
        Rig rig(SessionDependencies{}, false); // deferred async completion
        rig.progress->set_lp(0);
        rig.progress->set_run_alcohol_consumed(10);
        rig.progress->set_total_xp_and_level(0, 1);
        rig.enter(StateIndex::GameOver);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("GameOver"));
        DG_CHECK(rig.scripts->has_call("CS_Battle_GameOver"));
        DG_CHECK(last_script_call(*rig.scripts).async);
        DG_CHECK_EQ(rig.scripts->pending_count(), static_cast<std::size_t>(1));
        // Before the callback: no WB_GameOver, no growth side effects.
        DG_CHECK_EQ(rig.presentation->count("show_widget"), 0);
        DG_CHECK(!rig.presentation->has("show_widget", "WB_GameOver"));
        DG_CHECK_EQ(rig.presentation->count("choice_dialog"), 0);
        DG_CHECK_EQ(rig.progress->save_count(), 0);
        DG_CHECK_EQ(rig.progress->total_xp(), 0);
        DG_CHECK_EQ(rig.progress->player_level(), 1);
        DG_CHECK_EQ(rig.progress->get_run_alcohol_consumed(), 10);
        DG_CHECK_EQ(find_trace(ctx, "wb_gameover_create", "K@508"), -1);
        DG_CHECK_EQ(find_trace(ctx, "growth_transition"), -1);
        DG_CHECK_EQ(find_trace(ctx, "choice_dialog"), -1);
        DG_CHECK_EQ(find_trace(ctx, "async_save_data"), -1);
        // Inputs aimed at widgets that do not exist yet pass through unhandled.
        rig.push(session_events::kGameOverRetry);
        rig.step();
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(rig.progress->reset_count(), 0);
        DG_CHECK_EQ(rig.progress->save_count(), 0);

        // OnCompleted -> @508 shared completion runs the lifecycle once.
        rig.session.pump(rig.machine);
        rig.step();
        DG_CHECK_EQ(rig.scripts->pending_count(), static_cast<std::size_t>(0));
        DG_CHECK(rig.presentation->has("show_widget", "WB_GameOver"));
        DG_CHECK_EQ(rig.presentation->count("show_widget"), 1);
        DG_CHECK_EQ(rig.presentation->count("choice_dialog"), 1);
        DG_CHECK_EQ(rig.progress->save_count(), 1);
        DG_CHECK_EQ(rig.progress->total_xp(), 10);
        DG_CHECK_EQ(rig.progress->player_level(), 1);
        DG_CHECK_EQ(rig.progress->get_run_alcohol_consumed(), 0);
        DG_CHECK(trace_has(ctx, "script_completed", "GameOver", "CS_Battle_GameOver"));
        DG_CHECK(trace_has(ctx, "wb_gameover_create", "GameOver",
                           "K@508 Create WB_GameOver_C SetupChallengeGameOver@561"));
        DG_CHECK(trace_has(ctx, "wb_gameover_create", "GameOver",
                           "bPlayFadeIn=false K@603 EX_False AddToPlayerScreen(0) @636"));
        DG_CHECK(trace_has(ctx, "add_battle_xp", "GameOver", "xp=10 total_xp=10 level=1"));
        DG_CHECK(trace_has(ctx, "choice_dialog", "GameOver", "left=SYS_05BTN_END_000"));
        DG_CHECK_EQ(trace_count(ctx, "wb_gameover_create", "GameOver"), 1);
        DG_CHECK_EQ(trace_count(ctx, "growth_transition", "GameOver"), 1);
        // A second pump cannot replay the completion block.
        rig.session.pump(rig.machine);
        DG_CHECK_EQ(trace_count(ctx, "wb_gameover_create", "GameOver"), 1);
        DG_CHECK_EQ(rig.presentation->count("show_widget"), 1);
        DG_CHECK_EQ(rig.progress->save_count(), 1);
    }
    {
        // OnAborted/OnFailed (@688/@489 -> @508) runs the same completion
        // block once, starting from the script_aborted trace.
        Rig rig(SessionDependencies{}, false);
        rig.progress->set_lp(0);
        rig.progress->set_run_alcohol_consumed(5);
        rig.enter(StateIndex::GameOver);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(rig.scripts->has_call("CS_Battle_GameOver"));
        DG_CHECK(!rig.presentation->has("show_widget", "WB_GameOver"));
        rig.scripts->abort_pending();
        rig.step();
        DG_CHECK(trace_has(ctx, "script_aborted", "GameOver", "CS_Battle_GameOver"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_GameOver"));
        DG_CHECK_EQ(rig.presentation->count("show_widget"), 1);
        DG_CHECK_EQ(rig.presentation->count("choice_dialog"), 1);
        DG_CHECK_EQ(rig.progress->save_count(), 1);
        DG_CHECK_EQ(rig.progress->total_xp(), 5);
        DG_CHECK_EQ(trace_count(ctx, "wb_gameover_create", "GameOver"), 1);
        DG_CHECK_EQ(trace_count(ctx, "choice_dialog", "GameOver"), 1);
    }
}

DG_TEST(fix12_f5_gameover_growth_lifecycle_order_and_level_up) {
    // WB_GameOver Construct/flow order from the shipping WB_GameOver uasset
    // lift: @2338 SkipButton.SetSkipAvailable(false) -> Init
    // Gauge.Init(GetTotalXP(), GetPlayerLevel()) L2466-2471 -> @2660 Delay 0.2
    // -> entry 85 loop @131 GetLevelParams/Add Status Up Item @611 ->
    // @760 AddBattleXP -> @846 Start Update -> bind OnFinishUpdate @882/905 +
    // OnLevelUp @946/969 -> @1040 AsyncSaveData -> @1082 ResetSkip ->
    // @1114 SetSkipAvailable(true) -> OnLevelUp @4455/L2101 diff rows ->
    // OnFinishUpdate @4367 SetSkipAvailable(false) -> @4400 Delay 0.2 ->
    // entry 1650 IsLevelUpOnly false -> @1695 ShowChoiseUI @2771.
    Rig rig;
    rig.progress->set_lp(0);
    rig.progress->set_max_lp(0);
    rig.progress->set_run_alcohol_consumed(30);
    rig.progress->set_total_xp_and_level(0, 1);
    rig.enter(StateIndex::GameOver);
    const SessionContext& ctx = rig.ctx();
    const scoring::ScoringCatalog& catalog = scoring::default_catalog();
    DG_CHECK_EQ(rig.progress->get_run_alcohol_consumed(), 0);
    DG_CHECK_EQ(rig.progress->total_xp(), 30);
    DG_CHECK_EQ(rig.progress->player_level(), 2);
    DG_CHECK_EQ(rig.progress->save_count(), 1);
    DG_CHECK_EQ(rig.presentation->count("choice_dialog"), 1);

    const int gauge_init = find_trace(ctx, "gauge_init", "GetTotalXP()=0, GetPlayerLevel()=1");
    const int first_init_row =
        find_trace(ctx, "status_up_item", "phase=GetLevelParams@131 AddStatusUpItem@611");
    const int add_xp = find_trace(ctx, "add_battle_xp", "xp=30 total_xp=30 level=2");
    const int gauge_update = find_trace(ctx, "gauge_update", "Start Update() @846");
    const int save = find_trace(ctx, "async_save_data", "K[32] AsyncSaveData");
    const int skip_enable =
        find_trace(ctx, "skip_button", "ResetSkip @1082 SetSkipAvailable(true) @1114");
    const int first_levelup_row =
        find_trace(ctx, "status_up_item", "phase=OnLevelUp@4455 GetLevelUpParamDiff@2101");
    const int finish = find_trace(ctx, "finish_update", "OnFinishUpdate @4367");
    const int delay = find_trace(ctx, "delay", "OnFinishUpdate Delay(self,0.2) @4400");
    const int choice_ui = find_trace(ctx, "choice_ui", "K@1695 ShowChoiseUI @2771 Create WB_Choise_C");
    const int choice = find_trace(ctx, "choice_dialog", "left=SYS_05BTN_END_000");

    DG_CHECK(gauge_init >= 0);
    DG_CHECK(first_init_row >= 0);
    DG_CHECK(add_xp >= 0);
    DG_CHECK(gauge_update >= 0);
    DG_CHECK(save >= 0);
    DG_CHECK(skip_enable >= 0);
    DG_CHECK(first_levelup_row >= 0);
    DG_CHECK(finish >= 0);
    DG_CHECK(delay >= 0);
    DG_CHECK(choice_ui >= 0);
    DG_CHECK(choice >= 0);
    DG_CHECK(gauge_init < first_init_row);
    DG_CHECK(first_init_row < add_xp);
    DG_CHECK(add_xp < gauge_update);
    DG_CHECK(gauge_update < save);
    DG_CHECK(save < skip_enable);
    DG_CHECK(skip_enable < first_levelup_row);
    DG_CHECK(first_levelup_row < finish);
    DG_CHECK(finish < delay);
    DG_CHECK(delay < choice_ui);
    DG_CHECK(choice_ui < choice);
    DG_CHECK(trace_has(ctx, "growth_transition", "GameOver",
                       "xp_granted=30 total_xp=0->30 level=1->2"));
    DG_CHECK(trace_has(ctx, "skip_button", "GameOver",
                       "SetSkipAvailable(false) K@2338 skip_available=false"));
    DG_CHECK(trace_has(ctx, "finish_update", "GameOver",
                       "SkipButton.SetSkipAvailable(false) @4367"));
    DG_CHECK(trace_has(ctx, "choice_ui", "GameOver", "UseMoney=false K@3095"));
    DG_CHECK(!trace_has(ctx, "notify_growth_finished", "GameOver"));
    DG_CHECK(!trace_has(ctx, "growth_skip", "GameOver"));

    // Initial GetLevelParams rows: one per recovered level descriptor, added
    // before AddBattleXP.
    const std::vector<scoring::LevelStatRow> init_rows =
        scoring::level_stat_rows(catalog, 1);
    DG_CHECK(!init_rows.empty());
    DG_CHECK_EQ(trace_count(ctx, "status_up_item", "GameOver", "phase=GetLevelParams@131"),
                static_cast<int>(init_rows.size()));
    // Recovered MakeLevelParamsFromRow (H4/U04) emits old==new for every
    // initial GetLevelParams row, so @611 creates rows without arrow/SE.
    for (const scoring::LevelStatRow& row : init_rows) {
        const std::string detail =
            "param=" + std::string(row.parameter_name) +
            " old=" + std::to_string(row.value) +
            " new=" + std::to_string(row.value) +
            " arrow=false new_visible=false";
        DG_CHECK(trace_has(ctx, "status_up_item", "GameOver", detail));
    }
    // OnLevelUp diff rows: one per changed field of GetLevelUpParamDiff(1,2).
    const std::vector<scoring::LevelParamDiff> diffs =
        scoring::level_up_param_diff(catalog, 1, 2);
    DG_CHECK(!diffs.empty());
    DG_CHECK_EQ(trace_count(ctx, "status_up_item", "GameOver", "phase=OnLevelUp@4455"),
                static_cast<int>(diffs.size()));
    for (const scoring::LevelParamDiff& diff : diffs) {
        const std::string detail =
            "old=" + std::to_string(diff.old_value) +
            " new=" + std::to_string(diff.new_value) + " arrow=true new_visible=true";
        DG_CHECK(trace_has(ctx, "status_up_item", "GameOver", detail));
    }

    // Layout record keeps the legacy prefix and carries both fade phases and
    // the @603 bPlayFadeIn=false evidence field.
    DG_CHECK(trace_has(ctx, "growth_layout", "GameOver",
                       "fade_out_delay=0.600000 fade_out_choice=0.500000"));
    DG_CHECK(trace_has(ctx, "growth_layout", "GameOver",
                       "b_play_fade_in=false bPlayFadeIn_source=K@603_EX_False"));
    DG_CHECK(trace_has(ctx, "growth_layout", "GameOver",
                       "growth_controls_hidden=false skip_button_available=true"));

    // Real service side effects: AddBattleXP applied once, save once.
    DG_CHECK_EQ(trace_count(ctx, "add_battle_xp", "GameOver"), 1);
    DG_CHECK_EQ(trace_count(ctx, "async_save_data", "GameOver"), 1);
}

DG_TEST(fix12_f5_gameover_level_up_only_notifies_without_choice) {
    // Entry 1650 IsLevelUpOnly (byte +0x328 low byte) true -> @1684
    // NotifyGrowthFinished; ShowChoiseUI @1695 is skipped (no WB_Choise / no
    // choice_dialog) even though the growth flow itself completed.
    {
        Rig rig;
        rig.ctx().growth_is_level_up_only = true;
        rig.progress->set_lp(0);
        rig.progress->set_run_alcohol_consumed(30);
        rig.progress->set_total_xp_and_level(0, 1);
        rig.enter(StateIndex::GameOver);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(rig.progress->total_xp(), 30);
        DG_CHECK_EQ(rig.progress->player_level(), 2);
        DG_CHECK_EQ(rig.progress->save_count(), 1);
        DG_CHECK(trace_has(ctx, "notify_growth_finished", "GameOver",
                           "K@1650 IsLevelUpOnly=true K@1684 NotifyGrowthFinished "
                           "notified=true no_WB_Choise no_choice_dialog"));
        DG_CHECK(trace_has(ctx, "finish_update", "GameOver", "OnFinishUpdate @4367"));
        DG_CHECK_EQ(trace_count(ctx, "choice_dialog", "GameOver"), 0);
        DG_CHECK_EQ(trace_count(ctx, "choice_ui", "GameOver"), 0);
        DG_CHECK_EQ(rig.presentation->count("choice_dialog"), 0);
        DG_CHECK(rig.presentation->has("show_widget", "WB_GameOver"));
        // No WB_Choise exists -> Retry/Title inputs are not consumed.
        rig.push(session_events::kGameOverRetry);
        rig.step();
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(rig.progress->reset_count(), 0);
        DG_CHECK_EQ(rig.progress->save_count(), 1);
    }
    {
        // Same branch through the deferred finish seam: NotifyGrowthFinished
        // fires from OnFinishUpdate on the next tick, never ShowChoiseUI.
        Rig rig;
        rig.ctx().growth_is_level_up_only = true;
        rig.ctx().growth_pause_after_start = true;
        rig.progress->set_lp(0);
        rig.progress->set_run_alcohol_consumed(30);
        rig.progress->set_total_xp_and_level(0, 1);
        rig.enter(StateIndex::GameOver);
        DG_CHECK(!trace_has(rig.ctx(), "notify_growth_finished", "GameOver"));
        DG_CHECK_EQ(trace_count(rig.ctx(), "choice_dialog", "GameOver"), 0);
        DG_CHECK_EQ(rig.presentation->count("choice_dialog"), 0);
        rig.step();
        DG_CHECK(trace_has(rig.ctx(), "notify_growth_finished", "GameOver",
                           "K@1650 IsLevelUpOnly=true"));
        DG_CHECK_EQ(trace_count(rig.ctx(), "choice_dialog", "GameOver"), 0);
        DG_CHECK_EQ(rig.presentation->count("choice_dialog"), 0);
    }
}

DG_TEST(fix12_f5_gameover_challenge_choice_only_lifecycle) {
    // Construct @2371 JumpIfNot bChallengeChoiceOnly: true collapses
    // VerticalBox_67 @2385 + SkipButton @2423 and goes L15 Delay(0.2) ->
    // L70 ShowChoiseUI, bypassing Gauge.Init/GetLevelParams/AddBattleXP/
    // AsyncSaveData/ResetSkip.
    SessionDependencies deps;
    deps.policies.retry_open_level_options = [](const SessionContext&) {
        return std::string("From=NewGame?");
    };
    Rig rig(std::move(deps));
    rig.ctx().challenge_choice_only = true;
    rig.progress->set_lp(0);
    rig.progress->set_run_alcohol_consumed(30);
    rig.progress->set_total_xp_and_level(0, 1);
    rig.enter(StateIndex::GameOver);
    const SessionContext& ctx = rig.ctx();
    DG_CHECK(rig.presentation->has("show_widget", "WB_GameOver"));
    DG_CHECK_EQ(rig.presentation->count("show_widget"), 1);
    DG_CHECK(trace_has(ctx, "wb_gameover_create", "GameOver",
                       "changed=true widget_byte_0x341=1"));
    DG_CHECK(trace_has(ctx, "skip_button", "GameOver",
                       "SetSkipAvailable(false) K@2338 skip_available=false"));
    DG_CHECK(trace_has(ctx, "growth_controls_hidden", "GameOver",
                       "K@2371 bChallengeChoiceOnly=true JumpIfNot fallthrough "
                       "VerticalBox_67.SetVisibility(Collapsed) @2385 "
                       "SkipButton.SetVisibility(Collapsed) @2423"));
    DG_CHECK(trace_has(ctx, "delay", "GameOver",
                       "challenge_choice_only bypasses Init/GetLevelParams/AddBattleXP/AsyncSaveData"));
    // Growth is fully bypassed.
    DG_CHECK(!trace_has(ctx, "gauge_init", "GameOver"));
    DG_CHECK(!trace_has(ctx, "gauge_update", "GameOver"));
    DG_CHECK(!trace_has(ctx, "growth_transition", "GameOver"));
    DG_CHECK_EQ(trace_count(ctx, "status_up_item", "GameOver"), 0);
    DG_CHECK_EQ(trace_count(ctx, "add_battle_xp", "GameOver"), 0);
    DG_CHECK_EQ(trace_count(ctx, "notify_growth_finished", "GameOver"), 0);
    DG_CHECK_EQ(rig.progress->get_run_alcohol_consumed(), 30);
    DG_CHECK_EQ(rig.progress->total_xp(), 0);
    DG_CHECK_EQ(rig.progress->player_level(), 1);
    DG_CHECK_EQ(rig.progress->save_count(), 0);
    DG_CHECK_EQ(trace_count(ctx, "async_save_data", "GameOver"), 0);
    // ShowChoiseUI directly after the 0.2 s delay.
    DG_CHECK(trace_has(ctx, "choice_ui", "GameOver", "Create WB_Choise_C"));
    DG_CHECK(trace_has(ctx, "choice_dialog", "GameOver",
                       "left=SYS_05BTN_END_000 right=SYS_05BTN_TTL_000 use_money=false "
                       "retry_text_resolved=true"));
    DG_CHECK_EQ(rig.presentation->count("choice_dialog"), 1);
    DG_CHECK(trace_has(ctx, "growth_layout", "GameOver",
                       "growth_controls_hidden=true skip_button_available=false "
                       "challenge_choice_only=true"));
    // Skip is unavailable while controls are collapsed.
    rig.push(session_events::kGameOverSkipGrowth);
    rig.step();
    DG_CHECK(trace_has(ctx, "growth_skip_ignored", "GameOver", "skip_available=false"));
    DG_CHECK_EQ(trace_count(ctx, "growth_skip", "GameOver"), 0);
    DG_CHECK_EQ(trace_count(ctx, "gauge_skip_to_end", "GameOver"), 0);
    // Retry still works: bStartNewGame = false and the only save is the retry
    // AsyncSaveData @1324.
    rig.push(session_events::kGameOverRetry);
    rig.step();
    DG_CHECK(!rig.progress->b_start_new_game());
    DG_CHECK(trace_has(ctx, "set_b_start_new_game", "GameOver", "value=false"));
    DG_CHECK_EQ(rig.progress->save_count(), 1);
    DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(0));
}

DG_TEST(fix12_f5_gameover_skip_growth_event) {
    // SkipButton OnSkipRequested @4460 -> SkipGrowth(): Gauge.SkipToEnd() +
    // SkipButton.SetSkipAvailable(false); growth then finishes through
    // OnFinishUpdate @4367 -> Delay 0.2 @4400 -> ShowChoiseUI @1695.
    {
        Rig rig;
        rig.ctx().growth_pause_after_start = true;
        rig.progress->set_lp(0);
        rig.progress->set_run_alcohol_consumed(30);
        rig.progress->set_total_xp_and_level(0, 1);
        rig.enter(StateIndex::GameOver);
        const SessionContext& ctx = rig.ctx();
        // Held after Start Update/bind/AsyncSaveData/skip enable: skip is
        // available, OnFinishUpdate/choice UI have not run.
        DG_CHECK_EQ(rig.progress->save_count(), 1);
        DG_CHECK_EQ(rig.progress->total_xp(), 30);
        DG_CHECK_EQ(rig.progress->player_level(), 2);
        DG_CHECK(trace_has(ctx, "skip_button", "GameOver",
                           "ResetSkip @1082 SetSkipAvailable(true) @1114 skip_available=true"));
        DG_CHECK(trace_has(ctx, "gauge_update", "GameOver", "Start Update() @846"));
        DG_CHECK(trace_has(ctx, "async_save_data", "GameOver", "K[32] AsyncSaveData"));
        DG_CHECK(!trace_has(ctx, "finish_update", "GameOver"));
        DG_CHECK_EQ(trace_count(ctx, "choice_dialog", "GameOver"), 0);
        DG_CHECK_EQ(rig.presentation->count("choice_dialog"), 0);
        const int gauge_update = find_trace(ctx, "gauge_update", "Start Update() @846");
        const int save = find_trace(ctx, "async_save_data", "K[32] AsyncSaveData");
        const int skip_enable =
            find_trace(ctx, "skip_button", "ResetSkip @1082 SetSkipAvailable(true) @1114");
        DG_CHECK(gauge_update >= 0 && save > gauge_update && skip_enable > save);

        rig.push(session_events::kGameOverSkipGrowth);
        rig.step();
        DG_CHECK(trace_has(ctx, "growth_skip", "GameOver",
                           "OnSkipRequested @4460 SkipGrowth -> "
                           "WB_GameOver_Gauge.SkipToEnd() + SkipButton.SetSkipAvailable(false)"));
        DG_CHECK(trace_has(ctx, "skip_button", "GameOver",
                           "SetSkipAvailable(false) SkipGrowth skip_available=false"));
        DG_CHECK(trace_has(ctx, "gauge_skip_to_end", "GameOver",
                           "WB_GameOver_Gauge.SkipToEnd @4088 snap total_xp=30 level=2 "
                           "leveled_up=true"));
        DG_CHECK(trace_has(ctx, "finish_update", "GameOver",
                           "OnFinishUpdate @4367 SkipButton.SetSkipAvailable(false) @4367"));
        DG_CHECK(trace_has(ctx, "delay", "GameOver",
                           "OnFinishUpdate Delay(self,0.2) @4400"));
        DG_CHECK(trace_count(ctx, "status_up_item", "GameOver", "phase=OnLevelUp@4455") > 0);
        DG_CHECK(trace_has(ctx, "choice_dialog", "GameOver", "left=SYS_05BTN_END_000"));
        DG_CHECK_EQ(rig.presentation->count("choice_dialog"), 1);
        DG_CHECK_EQ(rig.progress->save_count(), 1);
        DG_CHECK_EQ(trace_count(ctx, "finish_update", "GameOver"), 1);

        // Second SkipGrowth is ignored (SetSkipAvailable(false) already ran).
        rig.push(session_events::kGameOverSkipGrowth);
        rig.step();
        DG_CHECK(trace_has(ctx, "growth_skip_ignored", "GameOver", "growth_finished=true"));
        DG_CHECK_EQ(rig.presentation->count("choice_dialog"), 1);
        DG_CHECK_EQ(trace_count(ctx, "choice_dialog", "GameOver"), 1);
        DG_CHECK_EQ(trace_count(ctx, "finish_update", "GameOver"), 1);
    }
    {
        // Held growth without skip completes OnFinishUpdate on the next
        // update tick (no SkipToEnd).
        Rig rig;
        rig.ctx().growth_pause_after_start = true;
        rig.progress->set_lp(0);
        rig.progress->set_run_alcohol_consumed(10);
        rig.enter(StateIndex::GameOver);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(trace_count(ctx, "finish_update", "GameOver"), 0);
        DG_CHECK_EQ(rig.presentation->count("choice_dialog"), 0);
        rig.step();
        DG_CHECK_EQ(trace_count(ctx, "finish_update", "GameOver"), 1);
        DG_CHECK_EQ(rig.presentation->count("choice_dialog"), 1);
        DG_CHECK_EQ(trace_count(ctx, "gauge_skip_to_end", "GameOver"), 0);
        DG_CHECK_EQ(rig.progress->save_count(), 1);
    }
    {
        // SkipToEnd snaps CurrentLevel straight to the target; OnLevelUp gets
        // one GetLevelUpParamDiff(old_level, new_level) even when the jump
        // crosses several levels.
        Rig rig;
        rig.ctx().growth_pause_after_start = true;
        rig.progress->set_lp(0);
        rig.progress->set_run_alcohol_consumed(400);
        rig.progress->set_total_xp_and_level(0, 1);
        rig.enter(StateIndex::GameOver);
        const SessionContext& ctx = rig.ctx();
        const int level_after = rig.progress->player_level();
        DG_CHECK(level_after >= 3);
        rig.push(session_events::kGameOverSkipGrowth);
        rig.step();
        const scoring::ScoringCatalog& catalog = scoring::default_catalog();
        const std::vector<scoring::LevelParamDiff> diffs =
            scoring::level_up_param_diff(catalog, 1, level_after);
        DG_CHECK(!diffs.empty());
        DG_CHECK_EQ(trace_count(ctx, "status_up_item", "GameOver", "phase=OnLevelUp@4455"),
                    static_cast<int>(diffs.size()));
        for (const scoring::LevelParamDiff& diff : diffs) {
            const std::string detail =
                "param=" + std::string(diff.parameter_name) +
                " old=" + std::to_string(diff.old_value) +
                " new=" + std::to_string(diff.new_value) + " arrow=true new_visible=true";
            DG_CHECK(trace_has(ctx, "status_up_item", "GameOver", detail));
        }
        DG_CHECK(trace_has(ctx, "gauge_skip_to_end", "GameOver",
                           "level=" + std::to_string(level_after) + " leveled_up=true"));
        DG_CHECK_EQ(rig.presentation->count("choice_dialog"), 1);
    }
}

DG_TEST(fix12_f5_gameover_retry_title_use_both_fade_fields) {
    // On Retry @3956/@4116 0.5 s FadeOut -> WB_Choise.FadeOut @4276/@1710 ->
    // Delay(0.6) @4312/@1746: both layout fields are used.
    {
        Rig rig;
        rig.enter(StateIndex::GameOver);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(trace_has(ctx, "gameover_retry", "GameOver",
                           "On Retry WB_Choise right button fade_out_delay=0.600000 "
                           "fade_out_choice=0.500000"));
        DG_CHECK(trace_has(ctx, "gameover_retry", "GameOver",
                           "K@3956 FadeOut K@4276 WB_Choise.FadeOut K@4312 Delay"));
        DG_CHECK(rig.presentation->has("camera_fade", "0.60"));
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(0));
    }
    {
        Rig rig;
        rig.enter(StateIndex::GameOver);
        rig.push(session_events::kGameOverTitle);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(trace_has(ctx, "gameover_title", "GameOver",
                           "On Title WB_Choise left button fade_out_delay=0.600000 "
                           "fade_out_choice=0.500000"));
        DG_CHECK(trace_has(ctx, "gameover_title", "GameOver",
                           "K@4116 FadeOut K@1710 WB_Choise.FadeOut K@1746 Delay"));
        DG_CHECK(trace_has(ctx, "transition", "GameOver",
                           "to=Boot G11 options=From=Menu?"));
        DG_CHECK(rig.presentation->has("camera_fade", "0.60"));
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(0));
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
        // fix12/par03 LP residual: ResetProgressForNewGame 0x144d273e0 ->
        // ResetOrTransitionCore 0x144e106f0 reset path and
        // StartNewGameWithDifficulty 0x144e13350 recompute the level from saved
        // XP/difficulty (CalcLevelForXP 0x144e07fb0), then ApplyLevelRow
        // 0x144e05e50 sets MaxLP=LP=DT_PlayerLevelStatus row.LP raw
        // (row 1-2=0, 3-5=1, 6-9=2, 10-20=3; evidence
        // p16_agent10_lp_start_evidence.json).  No initial_lp constant.
        {
            // Fresh XP=0 -> level 1 -> row 1 LP=0.
            ProgressSnapshot snap;
            DG_CHECK_EQ(snap.lp, 0);
            DG_CHECK_EQ(snap.max_lp, 0);
            snap.lp = 2;
            snap.max_lp = 3;
            MemoryProgressService progress(snap);
            progress.reset_progress_for_new_game();
            DG_CHECK_EQ(progress.player_level(), 1);
            DG_CHECK_EQ(progress.get_lp(), 0);
            DG_CHECK_EQ(progress.max_lp(), 0);
        }
        {
            // Normal cumulative XP: [0,30,63,...]; XP=63 -> level 3 -> row 3
            // LP=1.  Reset clamps LP/MaxLP to the row (old lp=2/max_lp=3).
            ProgressSnapshot snap;
            snap.total_xp = 63;
            snap.player_level = 2;  // reset recomputes from XP even if stale
            snap.lp = 2;
            snap.max_lp = 3;
            snap.difficulty = scoring::Difficulty::Normal;
            MemoryProgressService progress(snap);
            progress.reset_progress_for_new_game();
            DG_CHECK_EQ(progress.total_xp(), 63);
            DG_CHECK_EQ(progress.player_level(), 3);
            DG_CHECK_EQ(progress.get_lp(), 1);
            DG_CHECK_EQ(progress.max_lp(), 1);

            // start_new_game_with_difficulty(Hard) uses the new difficulty
            // byte (+0x254 written before ResetOrTransitionCore): Hard
            // cumulative is [0,33,71,...]; XP=63 -> level 2 -> row 2 LP=0.
            progress.start_new_game_with_difficulty(scoring::Difficulty::Hard);
            DG_CHECK(progress.difficulty() == scoring::Difficulty::Hard);
            DG_CHECK_EQ(progress.total_xp(), 63);
            DG_CHECK_EQ(progress.player_level(), 2);
            DG_CHECK_EQ(progress.get_lp(), 0);
            DG_CHECK_EQ(progress.max_lp(), 0);
        }
        {
            // Hard cumulative: row 3 threshold 71 -> level 3 -> row LP=1;
            // Normal would give level 3 at XP=63 but Hard does not.
            ProgressSnapshot snap;
            snap.total_xp = 71;
            snap.player_level = 1;
            snap.lp = 3;
            snap.max_lp = 3;
            snap.difficulty = scoring::Difficulty::Hard;
            MemoryProgressService progress(snap);
            progress.reset_progress_for_new_game();
            DG_CHECK_EQ(progress.player_level(), 3);
            DG_CHECK_EQ(progress.get_lp(), 1);
            DG_CHECK_EQ(progress.max_lp(), 1);
        }
        {
            // Normal level 10 (cumulative 413) -> LP band 3; max level 20.
            ProgressSnapshot snap;
            snap.total_xp = 413;
            snap.player_level = 9;
            snap.lp = 0;
            snap.max_lp = 2;
            MemoryProgressService progress(snap);
            progress.reset_progress_for_new_game();
            DG_CHECK_EQ(progress.player_level(), 10);
            DG_CHECK_EQ(progress.get_lp(), 3);
            DG_CHECK_EQ(progress.max_lp(), 3);
            progress.start_new_game_with_difficulty(scoring::Difficulty::Normal);
            DG_CHECK_EQ(progress.player_level(), 10);
            DG_CHECK_EQ(progress.get_lp(), 3);
        }
        {
            // Negative stored XP clamps to 0 (ResetOrTransitionCore
            // +0x250 = max(0, saved.xp)) -> level 1, row 1 LP=0.
            ProgressSnapshot snap;
            snap.total_xp = -25;
            snap.player_level = 6;
            snap.lp = 2;
            snap.max_lp = 2;
            MemoryProgressService progress(snap);
            progress.reset_progress_for_new_game();
            DG_CHECK_EQ(progress.total_xp(), 0);
            DG_CHECK_EQ(progress.player_level(), 1);
            DG_CHECK_EQ(progress.get_lp(), 0);
            DG_CHECK_EQ(progress.max_lp(), 0);
        }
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
    const std::string ending1_message =
        "アハハハハ！　死は救い！　死は救い！\r\n"
        "まったくもって、死は救いだねえ！";
    const std::string ending1_trace_detail =
        "アハハハハ！　死は救い！　死は救い！\\r\\n"
        "まったくもって、死は救いだねえ！";
    auto presentation_count = [](const MemoryPresentationService& service,
                                 std::string_view kind,
                                 std::string_view detail) {
        int count = 0;
        for (const MemoryPresentationService::Event& event : service.events()) {
            if (event.kind == kind && event.detail == detail) {
                ++count;
            }
        }
        return count;
    };
    {
        // fix12 F7 (agent-60): Ending_01 -> WB_Ending_Kari runs
        // CS_Battle_GameOver synchronous exactly once, sets the localized
        // message (text key D7C4F3C04187C6B2839848BE2A35306E) and the
        // formatted 'Ending ID 1', Delay(5.0), AchieveEnding(1), creates/shows
        // WB_GameOver directly, then RemoveFromParent. There is no
        // GA_MainGameState_GameOver transition (no T28 "to=GameOver" row, no
        // GameOver enter/growth_transition, no second CS_Battle_GameOver).
        Rig rig;
        rig.session.enter_state(rig.machine, StateIndex::Ending_01);
        // fix12d requirement (4): the legacy T29 enter_ending hook is removed;
        // entering the ending state does not emit an ending_trigger/T29 row.
        DG_CHECK(!trace_has(rig.ctx(), "ending_trigger", "Ending",
                            "T29 blocked_reclassified"));
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("Ending_01"));
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
        DG_CHECK(ctx.active_state == StateIndex::Ending_01);
        DG_CHECK_EQ(ctx.last_ending_id, 1);
        DG_CHECK_EQ(ctx.ending_message, ending1_message);
        DG_CHECK_EQ(ctx.ending_message_key,
                    std::string("D7C4F3C04187C6B2839848BE2A35306E"));
        DG_CHECK_EQ(ctx.ending_id_text, std::string("Ending ID 1"));
        DG_CHECK_EQ(rig.progress->achieved_endings().size(), static_cast<std::size_t>(1));
        if (!rig.progress->achieved_endings().empty()) {
            DG_CHECK_EQ(rig.progress->achieved_endings()[0], 1);
        }
        DG_CHECK(trace_has(ctx, "enter", "Ending_01"));
        DG_CHECK(trace_has(ctx, "ending_message", "Ending_01", ending1_trace_detail));
        DG_CHECK(trace_has(ctx, "ending_presentation", "Ending_01",
                           "ending_id=1 growth_screen=false growth_left_only=false "
                           "growth_retry_key= command_none=true"));
        DG_CHECK_EQ(trace_count(ctx, "script", "Ending_01", "CS_Battle_GameOver sync"), 1);
        DG_CHECK_EQ(rig.scripts->calls().size(), static_cast<std::size_t>(1));
        const MemoryScriptRunner::Call call = last_script_call(*rig.scripts);
        DG_CHECK_EQ(call.script, std::string("CS_Battle_GameOver"));
        DG_CHECK(!call.async);
        DG_CHECK(trace_has(ctx, "ending_id_text", "Ending_01", "Ending ID 1"));
        DG_CHECK(trace_has(ctx, "delay", "Ending_01",
                           "WB_Ending_Kari Delay(5.0) before AchieveEnding"));
        DG_CHECK(trace_has(ctx, "achieve_ending", "Ending_01", "ending_id=1"));
        DG_CHECK(trace_has(ctx, "ending_gameover_widget", "Ending_01",
                           "WB_GameOver direct create (@45/@98; no GameOver state)"));
        DG_CHECK(trace_has(ctx, "ending_remove_from_parent", "Ending_01",
                           "WB_Ending_Kari RemoveFromParent @15"));
        DG_CHECK(!has_transition(ctx, "T28"));
        DG_CHECK(!trace_has(ctx, "transition", "Ending_01", "to=GameOver"));
        DG_CHECK(!trace_has(ctx, "enter", "GameOver"));
        DG_CHECK(!trace_has(ctx, "growth_transition", "GameOver"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_Ending_Kari"));
        DG_CHECK(rig.presentation->has("set_text", "WB_Ending_Kari.EndingID=1"));
        DG_CHECK(rig.presentation->has("set_text",
                                       "WB_Ending_Kari.Message=" + ending1_message));
        DG_CHECK(rig.presentation->has("set_text",
                                       "WB_Ending_Kari.TextBlock_EndingID=Ending ID 1"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_GameOver"));
        DG_CHECK(rig.presentation->has("hide_widget", "WB_Ending_Kari"));
        DG_CHECK_EQ(presentation_count(*rig.presentation, "show_widget", "WB_GameOver"), 1);
        DG_CHECK_EQ(presentation_count(*rig.presentation, "show_widget", "WB_Ending_Kari"), 1);
        DG_CHECK_EQ(presentation_count(*rig.presentation, "hide_widget", "WB_Ending_Kari"), 1);
        rig.step(2);
        DG_CHECK_EQ(top_name(rig), std::string("Ending_01"));
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(rig.scripts->calls().size(), static_cast<std::size_t>(1));
    }
    {
        // Ending_02 is CDO-only (Q2): same widget family, Ending ID 2,
        // message falls back to "Ending ID 2", no GameOver transition either.
        Rig rig;
        rig.session.enter_state(rig.machine, StateIndex::Ending_02);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("Ending_02"));
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
        DG_CHECK(ctx.active_state == StateIndex::Ending_02);
        DG_CHECK_EQ(ctx.last_ending_id, 2);
        DG_CHECK_EQ(ctx.ending_message, std::string("Ending ID 2"));
        DG_CHECK(ctx.ending_message_key.empty());
        DG_CHECK_EQ(ctx.ending_id_text, std::string("Ending ID 2"));
        DG_CHECK_EQ(rig.progress->achieved_endings().size(), static_cast<std::size_t>(1));
        if (!rig.progress->achieved_endings().empty()) {
            DG_CHECK_EQ(rig.progress->achieved_endings()[0], 2);
        }
        DG_CHECK(trace_has(ctx, "ending_presentation", "Ending_02",
                           "ending_id=2 growth_screen=true growth_left_only=false "
                           "growth_retry_key=SYS_05BTN_END_020 command_none=false"));
        DG_CHECK_EQ(trace_count(ctx, "script", "Ending_02", "CS_Battle_GameOver sync"), 1);
        DG_CHECK_EQ(rig.scripts->calls().size(), static_cast<std::size_t>(1));
        DG_CHECK(!has_transition(ctx, "T28"));
        DG_CHECK(!trace_has(ctx, "transition", "Ending_02", "to=GameOver"));
        DG_CHECK(!trace_has(ctx, "enter", "GameOver"));
        DG_CHECK(!trace_has(ctx, "growth_transition", "GameOver"));
        DG_CHECK(trace_has(ctx, "ending_gameover_widget", "Ending_02",
                           "WB_GameOver direct create"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_Ending_Kari"));
        DG_CHECK(rig.presentation->has("set_text",
                                       "WB_Ending_Kari.Message=Ending ID 2"));
        DG_CHECK(rig.presentation->has("set_text",
                                       "WB_Ending_Kari.TextBlock_EndingID=Ending ID 2"));
        DG_CHECK(rig.presentation->has("show_widget", "WB_GameOver"));
        DG_CHECK(rig.presentation->has("hide_widget", "WB_Ending_Kari"));
        DG_CHECK_EQ(presentation_count(*rig.presentation, "show_widget", "WB_GameOver"), 1);
        rig.step(2);
        DG_CHECK_EQ(top_name(rig), std::string("Ending_02"));
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
    }
    {
        // Unknown ending id -> Ending template, no successor (terminal).
        Rig rig;
        rig.session.enter_state(rig.machine, StateIndex::Ending);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("Ending"));
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
        DG_CHECK(ctx.active_state == StateIndex::Ending);
        DG_CHECK_EQ(ctx.last_ending_id, -1);
        DG_CHECK(ctx.ending_message.empty());
        DG_CHECK(rig.progress->achieved_endings().empty());
        DG_CHECK(!trace_has(ctx, "ending_trigger", "Ending"));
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

DG_TEST(fix12_p86_bustboth_player_busted_suppresses_overkill_coin_bonus) {
    // Original IsFamOverkill 0x144df26b0 returns false when the live player
    // DrinkerStatus byte[+0x120] is set (0x144df273c cmp byte ptr [rdx+0x120],0
    // -> dl=1 -> 0x144df2763 test dl,dl; jne false). In BustBoth/BustPlayer
    // the player is busted, so CalcVictoryCoinReward 0x144ded2b0 (call
    // IsFamOverkill @0x144ded350, GetExcessAlcohol @0x144ded367) does not add
    // Rule.OverkillCoinPerAlcohol(5) * excess.
    {
        // Both bust: player 8/14 + drink 40 -> 17/14; Fam 8/6 + drink 40 ->
        // 17/6 (excess 11 >= margin 10). The pre-fix port recorded
        // overkill=true excess=11 and paid 2*34 + 5*11 = 123 coins; the
        // original pays base 2*34 = 68.
        Rig rig;
        rig.progress->set_coin(5);
        rig.ctx().active_fam_rule_id = 0;
        rig.ctx().has_miser_soul = false;
        rig.ctx().player_intoxication = 8;
        rig.ctx().fam_intoxication = 8;
        rig.ctx().player_drink_id = 40;
        rig.ctx().fam_drink_id = 40;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(ctx.last_bust_outcome, std::string("BustBoth"));
        // fix12a helper agent-1: by the time rig.enter(Cheer) returns, the
        // BustBoth CS_Battle_Draw RestartMainGame 0x144df5ed0 already ran and
        // reset both actor statuses (status+0x120=0, alcohol 0), so the live
        // mirrors are cleared; the pre-restart 17/14 + 17/6 overkill input
        // remains observable in the traces below and in the 68-coin payout.
        DG_CHECK(!ctx.last_player_busted);
        DG_CHECK(!ctx.last_fam_busted);
        DG_CHECK_EQ(ctx.player_intoxication, 0);
        DG_CHECK_EQ(ctx.fam_intoxication, 0);
        DG_CHECK_EQ(ctx.battle_alcohol_score, 0);
        DG_CHECK_EQ(ctx.overkill_excess, 0);
        DG_CHECK(trace_has(ctx, "overkill", "Cheer",
                           "player=17/14 fam=17/6 excess=11 margin=10 "
                           "overkill=false alcohol_score=34"));
        DG_CHECK(trace_has(ctx, "victory_coin", "BustBoth",
                           "base=68 coins=68 resolved=true"));
        DG_CHECK(trace_has(ctx, "add_coin", "BustBoth",
                           "amount=68 coin=5->73"));
        DG_CHECK_EQ(rig.progress->coin(), 73);
        DG_CHECK_EQ(ctx.last_coin_delta, 68);
    }
    {
        // Control: Fam overflow 11 with a safe player (player 1/14, Fam 17/6
        // -> BustBartender). player_busted=false keeps overkill=true:
        // 2*(1+17) + 5*11 = 36 + 55 = 91 coins.
        Rig rig;
        rig.progress->set_coin(5);
        rig.ctx().active_fam_rule_id = 0;
        rig.ctx().has_miser_soul = false;
        rig.ctx().player_intoxication = 0;
        rig.ctx().player_alcohol_max = 14;
        rig.ctx().fam_intoxication = 8;
        rig.ctx().fam_alcohol_max = 6;
        rig.ctx().player_drink_id = 10;
        rig.ctx().fam_drink_id = 40;
        rig.enter(StateIndex::Cheer);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(ctx.last_bust_outcome, std::string("BustBartender"));
        DG_CHECK(!ctx.last_player_busted);
        DG_CHECK(ctx.last_fam_busted);
        DG_CHECK_EQ(ctx.overkill_excess, 11);
        DG_CHECK(trace_has(ctx, "overkill", "Cheer",
                           "player=1/14 fam=17/6 excess=11 margin=10 "
                           "overkill=true alcohol_score=18"));
        DG_CHECK(trace_has(ctx, "victory_coin", "BustBartender",
                           "base=91 coins=91 resolved=true"));
        DG_CHECK_EQ(ctx.last_coin_delta, 91);
        DG_CHECK_EQ(rig.progress->coin(), 96);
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
    // execute inside the async script before OnCompleted (see a46 finding C),
    // while original OnAborted @532 and OnFailed @508 only store Instance and
    // jump to K2_EndAbility @10, so abort/failure must not run the commands
    // (fix12a helper agent-28 re-probe, probe sha256 8754a7e9...); the memory
    // runner defers the whole script body until pump so nothing may happen at
    // entry.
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
        DG_CHECK(!rig.presentation->has("out_coin_ui", "WB_MainGame"));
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
        // CS_Battle_Draw executes HideCoinUI once (export 27 @exec index 30).
        DG_CHECK_EQ(trace_count(done, "script_command", "BustBoth", "HideCoinUI"), 1);
        DG_CHECK(trace_has(done, "script_command", "BustBoth", "RestartMainGame"));
        // BP_ChobiCommand_HideCoinUI_C: WB_MainGame.OutCoinUI() widget
        // function, not hiding the WB_MainGame widget itself.
        DG_CHECK(rig.presentation->has("out_coin_ui", "WB_MainGame"));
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
        DG_CHECK(script_idx >= 0);
        DG_CHECK(script_idx < cmd_idx);
        DG_CHECK(cmd_idx < restart_idx);
        // CS_Battle_Draw decoded top-level order (event_scripts_decoded.json):
        // AddCoinBattleWin @26 -> HideCoinUI @30 -> RestartMainGame @45, all
        // executed inside the script body before script_completed (a34).
        const int draw_add_cmd_idx =
            trace_index(done, "script_command", "BustBoth", "AddCoinBattleWin");
        const int draw_hide_coin_idx =
            trace_index(done, "script_command", "BustBoth", "HideCoinUI");
        const int draw_restart_cmd_idx =
            trace_index(done, "script_command", "BustBoth", "RestartMainGame");
        DG_CHECK(draw_add_cmd_idx >= 0);
        DG_CHECK(draw_hide_coin_idx >= 0);
        DG_CHECK(draw_restart_cmd_idx >= 0);
        DG_CHECK(script_idx < draw_add_cmd_idx);
        DG_CHECK(draw_add_cmd_idx < draw_hide_coin_idx);
        DG_CHECK(draw_hide_coin_idx < draw_restart_cmd_idx);
        DG_CHECK(draw_restart_cmd_idx < restart_idx);
        DG_CHECK(restart_idx < start_idx);
        DG_CHECK(start_idx < completed_idx);
        DG_CHECK(completed_idx < trans_idx);
        rig.step(2);
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
    }
    {
        // fix12a helper agent-28 (original GA_MainGameState_BustBoth Kismet):
        // OnAborted @532 -> @551 jump @10 / OnFailed @508 -> @527 jump @10
        // only store Instance and call K2_EndAbility @10. The decoded
        // CS_Battle_Draw commands belong to script execution, so an
        // aborted/faulted script never awards a coin, runs HideCoinUI or
        // RestartMainGame, and never transitions.
        Rig rig({}, false);
        rig.progress->set_coin(5);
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
        const int coin_before_abort = rig.progress->coin();
        const std::size_t trace_before_abort = rig.ctx().trace.size();
        const std::size_t completed_before_abort = rig.scripts->completed().size();
        rig.scripts->abort_pending();
        rig.step(3);
        const SessionContext& done = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("BustBoth"));
        DG_CHECK(done.active_state == StateIndex::BustBoth);
        DG_CHECK(trace_has(done, "script_aborted", "BustBoth", "CS_Battle_Draw"));
        DG_CHECK(trace_has(done, "script_abort_handler", "BustBoth", "K2_EndAbility @10"));
        DG_CHECK_EQ(trace_count(done, "script_completed", "BustBoth"), 0);
        DG_CHECK(!trace_has(done, "script_command", "BustBoth"));
        DG_CHECK(!trace_has(done, "victory_coin", "BustBoth"));
        DG_CHECK(!trace_has(done, "add_coin", "BustBoth"));
        DG_CHECK(!trace_has(done, "restart_main_game", "BustBoth"));
        DG_CHECK(!trace_has(done, "start_game_phase", "BustBoth"));
        DG_CHECK(!trace_has(done, "transition", "BustBoth"));
        DG_CHECK_EQ(rig.progress->coin(), coin_before_abort);
        DG_CHECK_EQ(rig.progress->coin(), 5);
        DG_CHECK_EQ(done.last_coin_delta, 0);
        DG_CHECK_EQ(done.running_scripts, 0);
        DG_CHECK(done.last_bust_transition.empty());
        DG_CHECK(!rig.presentation->has("out_coin_ui", "WB_MainGame"));
        DG_CHECK(!rig.presentation->has("hide_widget", "WB_MainGame"));
        DG_CHECK(!rig.presentation->has("coin_display", "old=5 new=1605"));
        DG_CHECK_EQ(rig.scripts->aborted().size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(rig.scripts->aborted().front(), std::string("CS_Battle_Draw"));
        DG_CHECK_EQ(rig.scripts->completed().size(), completed_before_abort);
        bool draw_completed = false;
        for (const std::string& script : rig.scripts->completed()) {
            if (script == "CS_Battle_Draw") {
                draw_completed = true;
            }
        }
        DG_CHECK(!draw_completed);
        DG_CHECK(!rig.scripts->has_pending());
        // Only the abort path rows may have been appended: no completion row.
        DG_CHECK(done.trace.size() >= trace_before_abort);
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

DG_TEST(fix12a_bust_both_restart_keeps_round_and_level_runtime) {
    // fix12a helper agent-56 (original exe evidence in
    // reports/evidence/fix12a/agent-56):
    //   RestartMainGame 0x144df5ed0 sets subsystem +0x459=1 at 0x144df5ef8
    //   before calling StartGamePhase override 0x144df8240 and clears it at
    //   0x144df5f88. StartGamePhase checks [rdi+0x459] at 0x144df831b /
    //   jne 0x144df8600 at 0x144df8322, skipping 0x144df8328..0x144df85dc:
    //   the round/level parameter block that reads progress+0x274 and adds 1
    //   (0x144df836c inc esi), caches +0x45a/+0x45c and calls
    //   TryAdvanceGameLevelOnRoundStart 0x144e35b20 (0x144df8428), plus the
    //   0x144e06a30/[0x644] reset (0x144df8608..0x144df8653). Progress
    //   +0x274 (CurrentLevelWinCount) itself is only advanced by the
    //   search-round clear path 0x144e05c10, not by RestartMainGame, so a
    //   BustBoth draw restarts the SAME round.
    // The old port StartState unconditionally did round_index += 1 and
    // refresh_recovered_level_state, so a real round-1 session that hit
    // BustBoth/T27 entered Start as round 2 (fam_alcohol_max 6 -> 12).
    {
        Rig rig;
        rig.enter(StateIndex::Start);
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK_EQ(ctx.round_index, 1);
        DG_CHECK_EQ(ctx.game_level_index, 1);
        DG_CHECK_EQ(ctx.fam_alcohol_max, 6);
        DG_CHECK_EQ(ctx.level_fam_alcohol_max, 6);
        DG_CHECK_EQ(ctx.level_round_count, 3);
        DG_CHECK(!trace_has(ctx, "start_game_phase_restart", "Start"));
        DG_CHECK(trace_has(ctx, "init", "Start",
                           "round_index=1 max_alcohol=14 event_scene=false"));
        DG_CHECK(trace_has(ctx, "level_runtime", "Start",
                           "level=1 round=1 fam_alcohol_max=6"));
        const int round1_reroll_cost = ctx.reroll_cost;

        // Organic both-bust: Cheer T22 -> BustBoth -> decoded CS_Battle_Draw
        // (AddCoinBattleWin -> HideCoinUI -> RestartMainGame) -> T27 Start.
        rig.ctx().player_intoxication = 8;
        rig.ctx().fam_intoxication = 8;
        rig.ctx().player_drink_id = 40;
        rig.ctx().fam_drink_id = 40;
        rig.enter(StateIndex::Cheer);
        const SessionContext& done = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK_EQ(done.last_bust_outcome, std::string("BustBoth"));
        DG_CHECK(trace_has(done, "busted_select", "Cheer",
                           "isBustedPlayer=true isBustedBartender=true"));
        DG_CHECK_EQ(done.round_index, 1);
        DG_CHECK_EQ(done.fam_alcohol_max, 6);
        DG_CHECK_EQ(done.level_fam_alcohol_max, 6);
        DG_CHECK_EQ(done.level_round_count, 3);
        DG_CHECK_EQ(done.reroll_cost, round1_reroll_cost);
        DG_CHECK(!done.start_game_phase_restart);
        DG_CHECK(trace_has(done, "restart_main_game", "BustBoth",
                           "RestartMainGame 0x144df5ed0"));
        DG_CHECK(trace_has(done, "start_game_phase", "BustBoth",
                           "StartGamePhase 0x144df8240"));
        DG_CHECK(trace_has(done, "transition", "BustBoth",
                           "to=Start T27"));
        DG_CHECK(trace_has(done, "start_game_phase_restart", "Start",
                           "RestartMainGame [0x459]=1 -> skip round_index advance/level refresh"));
        DG_CHECK(trace_has(done, "start_game_phase_restart", "Start",
                           "0x144df831b/0x144df8322 jne 0x144df8600"));
        DG_CHECK_EQ(trace_count(done, "start_game_phase_restart", "Start"), 1);
        DG_CHECK_EQ(trace_count(done, "init", "Start", "round_index=1"), 2);
        DG_CHECK(!trace_has(done, "init", "Start", "round_index=2"));
        DG_CHECK_EQ(trace_count(done, "level_runtime", "Start",
                                "fam_alcohol_max=6"),
                     2);
        DG_CHECK(!trace_has(done, "level_runtime", "Start",
                            "fam_alcohol_max=12"));
        const int restart_idx = trace_index(done, "restart_main_game", "BustBoth");
        const int t27_idx =
            trace_index(done, "transition", "BustBoth", "to=Start T27");
        const int skip_idx =
            trace_index(done, "start_game_phase_restart", "Start");
        int last_t01_idx = -1;
        for (std::size_t i = 0; i < done.trace.size(); ++i) {
            const SessionTraceEntry& entry = done.trace[i];
            if (entry.action == "transition" && entry.state == "Start" &&
                entry.detail.find("to=PlayDrinkToBoard T01") !=
                    std::string::npos) {
                last_t01_idx = static_cast<int>(i);
            }
        }
        DG_CHECK(restart_idx >= 0);
        DG_CHECK(restart_idx < t27_idx);
        DG_CHECK(t27_idx < skip_idx);
        DG_CHECK(skip_idx < last_t01_idx);
    }
    {
        // Deferred decoded runner: nothing changes while CS_Battle_Draw is
        // pending; the completion callback sets the restart flag before
        // requesting T27 and Start consumes it/witnesses the skipped block.
        Rig rig({}, false);
        rig.enter(StateIndex::Start);
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK_EQ(rig.ctx().round_index, 1);
        DG_CHECK_EQ(rig.ctx().fam_alcohol_max, 6);
        rig.enter(StateIndex::BustBoth);
        DG_CHECK_EQ(top_name(rig), std::string("BustBoth"));
        DG_CHECK_EQ(rig.scripts->pending_count(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(rig.ctx().round_index, 1);
        DG_CHECK_EQ(rig.ctx().fam_alcohol_max, 6);
        DG_CHECK(!rig.ctx().start_game_phase_restart);
        DG_CHECK(!trace_has(rig.ctx(), "start_game_phase_restart", "Start"));
        rig.session.pump(rig.machine);
        DG_CHECK(rig.ctx().start_game_phase_restart);
        DG_CHECK(trace_has(rig.ctx(), "script_completed", "BustBoth",
                           "CS_Battle_Draw"));
        DG_CHECK(trace_has(rig.ctx(), "restart_main_game", "BustBoth"));
        DG_CHECK(!trace_has(rig.ctx(), "start_game_phase_restart", "Start"));
        rig.step(2);
        const SessionContext& done = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK_EQ(done.round_index, 1);
        DG_CHECK_EQ(done.fam_alcohol_max, 6);
        DG_CHECK_EQ(done.level_fam_alcohol_max, 6);
        DG_CHECK(!done.start_game_phase_restart);
        DG_CHECK_EQ(trace_count(done, "start_game_phase_restart", "Start"), 1);
        DG_CHECK_EQ(trace_count(done, "init", "Start", "round_index=1"), 2);
        DG_CHECK(trace_has(done, "transition", "BustBoth", "to=Start T27"));
    }
    {
        // Hard difficulty round 1 FamAlcoholMax = 6*1.5 = 9 must also stay 9
        // across T27 (round 2 would be 12*1.5 = 18 if round_index advanced).
        Rig rig;
        rig.progress->start_new_game_with_difficulty(scoring::Difficulty::Hard);
        rig.enter(StateIndex::Start);
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK_EQ(rig.ctx().round_index, 1);
        DG_CHECK_EQ(rig.ctx().fam_alcohol_max, 9);
        DG_CHECK_EQ(rig.ctx().level_fam_alcohol_max, 6);
        rig.ctx().player_intoxication = 8;
        rig.ctx().fam_intoxication = 8;
        rig.ctx().player_drink_id = 40;
        rig.ctx().fam_drink_id = 40;
        rig.enter(StateIndex::Cheer);
        const SessionContext& done = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        DG_CHECK_EQ(done.round_index, 1);
        DG_CHECK_EQ(done.fam_alcohol_max, 9);
        DG_CHECK_EQ(done.level_fam_alcohol_max, 6);
        DG_CHECK_EQ(trace_count(done, "start_game_phase_restart", "Start"), 1);
    }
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
        DG_CHECK(!rig.presentation->has("out_coin_ui", "WB_MainGame"));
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
        // CS_EVENT_010_00 executes HideCoinUI twice on its linear path (export
        // 35 @20 + export 36 @41); the session must apply both occurrences.
        DG_CHECK_EQ(trace_count(done, "script_command", "BustBartender", "HideCoinUI"), 2);
        // Decoded CS_EVENT_010_00 top-level order (event_scripts_decoded.json):
        // ShowOverkillBonus (nested If_1 @7) -> AddCoinBattleWin @8 ->
        // HideCoinUI @20 -> HideOverkillBonus @21 -> HideCoinUI @41 ->
        // ShowLevelUp @44 -> StartSearchMode @46. The second HideCoinUI runs
        // AFTER HideOverkillBonus, not next to the first one.
        const int bb_show_over_idx =
            trace_index(done, "script_command", "BustBartender", "ShowOverkillBonus");
        const int bb_add_cmd_idx =
            trace_index(done, "script_command", "BustBartender", "AddCoinBattleWin");
        const int bb_hide_overkill_idx =
            trace_index(done, "script_command", "BustBartender", "HideOverkillBonus");
        const int bb_show_level_idx =
            trace_index(done, "script_command", "BustBartender", "ShowLevelUp");
        const int bb_start_search_idx =
            trace_index(done, "script_command", "BustBartender", "StartSearchMode win=true");
        const std::vector<int> bb_hide_coin =
            trace_indices(done, "script_command", "BustBartender", "HideCoinUI");
        DG_CHECK_EQ(bb_hide_coin.size(), static_cast<std::size_t>(2));
        if (bb_hide_coin.size() == 2) {
            DG_CHECK(bb_show_over_idx >= 0 && bb_show_over_idx < bb_add_cmd_idx);
            DG_CHECK(bb_add_cmd_idx < bb_hide_coin[0]);
            DG_CHECK(bb_hide_coin[0] < bb_hide_overkill_idx);
            DG_CHECK(bb_hide_overkill_idx < bb_hide_coin[1]);
            DG_CHECK(bb_hide_coin[1] < bb_show_level_idx);
            DG_CHECK(bb_show_level_idx < bb_start_search_idx);
        }
        // Same ordering must hold on the presentation sink (two OutCoinUI
        // calls around the WB_OverkillBonus hide, then WB_LevelUpOk show).
        const std::vector<int> bb_pres_coin =
            presentation_indices(*rig.presentation, "out_coin_ui", "WB_MainGame");
        const std::vector<int> bb_pres_overkill =
            presentation_indices(*rig.presentation, "hide_widget", "WB_OverkillBonus");
        const std::vector<int> bb_pres_level =
            presentation_indices(*rig.presentation, "show_widget", "WB_LevelUpOk");
        DG_CHECK_EQ(bb_pres_coin.size(), static_cast<std::size_t>(2));
        DG_CHECK_EQ(bb_pres_overkill.size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(bb_pres_level.size(), static_cast<std::size_t>(1));
        if (bb_pres_coin.size() == 2 && bb_pres_overkill.size() == 1 &&
            bb_pres_level.size() == 1) {
            DG_CHECK(bb_pres_coin[0] < bb_pres_overkill[0]);
            DG_CHECK(bb_pres_overkill[0] < bb_pres_coin[1]);
            DG_CHECK(bb_pres_coin[1] < bb_pres_level[0]);
        }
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
        DG_CHECK(rig.presentation->has("out_coin_ui", "WB_MainGame"));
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
        // CS_Battle_Win executes HideCoinUI once (export 126 @exec index 53).
        DG_CHECK_EQ(trace_count(done, "script_command", "BustBartender", "HideCoinUI"), 1);
        // Decoded CS_Battle_Win top-level order: ShowOverkillBonus (nested
        // If_9 @25) -> AddCoinBattleWin @26 -> HideCoinUI @53 ->
        // HideOverkillBonus @54 -> ShowLevelUp @60 -> StartSearchMode @66.
        const int win_add_cmd_idx =
            trace_index(done, "script_command", "BustBartender", "AddCoinBattleWin");
        const int win_hide_coin_idx =
            trace_index(done, "script_command", "BustBartender", "HideCoinUI");
        const int win_hide_overkill_idx =
            trace_index(done, "script_command", "BustBartender", "HideOverkillBonus");
        const int win_show_level_idx =
            trace_index(done, "script_command", "BustBartender", "ShowLevelUp");
        const int win_start_search_idx =
            trace_index(done, "script_command", "BustBartender", "StartSearchMode win=true");
        DG_CHECK(win_add_cmd_idx >= 0 && win_add_cmd_idx < win_hide_coin_idx);
        DG_CHECK(win_hide_coin_idx < win_hide_overkill_idx);
        DG_CHECK(win_hide_overkill_idx < win_show_level_idx);
        DG_CHECK(win_show_level_idx < win_start_search_idx);
        DG_CHECK(trace_has(done, "script_command", "BustBartender", "StartSearchMode win=true"));
        DG_CHECK(trace_has(done, "transition", "BustBartender",
                           "to=ChoiseSkillItem T26"));
        DG_CHECK(!rig.presentation->has("show_widget", "WB_CoinFlip"));
        // BP_ChobiCommand_HideCoinUI_C: WB_MainGame.OutCoinUI() widget
        // function, not hiding the WB_MainGame widget itself.
        DG_CHECK(rig.presentation->has("out_coin_ui", "WB_MainGame"));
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
        DG_CHECK(!rig.presentation->has("out_coin_ui", "WB_MainGame"));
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
        // fix12a helper agent-28 (original GA_MainGameState_BustBartender
        // Kismet probe): OnAborted @4259 -> @4278 / OnFailed @4239 -> @4258
        // only store Instance then EX_PopExecutionFlow, identical to
        // OnCompleted @4279 / OnStarted @4299. The decoded script commands
        // belong to the CBS_ScriptAsset, so an aborted/faulted result script
        // never awards a coin, hides UI, sends Turn.End or reaches T26.
        Rig rig({}, false);
        rig.progress->set_coin(5);
        rig.ctx().overkill_excess = 0;
        rig.enter(StateIndex::BustBartender);
        DG_CHECK(rig.scripts->has_pending());
        DG_CHECK_EQ(rig.scripts->calls().size(), static_cast<std::size_t>(1));
        const std::string aborted_script = rig.scripts->calls().front().script;
        DG_CHECK_EQ(aborted_script, std::string("CS_EVENT_010_00"));
        rig.scripts->abort_pending();
        rig.step(2);
        const SessionContext& done = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("BustBartender"));
        DG_CHECK(done.active_state == StateIndex::BustBartender);
        DG_CHECK(trace_has(done, "script_aborted", "BustBartender", aborted_script));
        DG_CHECK(trace_has(done, "script_abort_handler", "BustBartender",
                           "PopExecutionFlow"));
        DG_CHECK_EQ(trace_count(done, "script_completed", "BustBartender"), 0);
        DG_CHECK(!trace_has(done, "script_command", "BustBartender"));
        DG_CHECK_EQ(trace_count(done, "victory_coin", "BustBartender"), 0);
        DG_CHECK_EQ(trace_count(done, "add_coin", "BustBartender"), 0);
        DG_CHECK(!trace_has(done, "wait_delay", "BustBartender"));
        DG_CHECK(!trace_has(done, "coin_ui", "BustBartender"));
        DG_CHECK(!trace_has(done, "send_event", "BustBartender", "Turn.End"));
        DG_CHECK(!trace_has(done, "transition", "BustBartender"));
        DG_CHECK_EQ(rig.progress->coin(), 5);
        DG_CHECK_EQ(done.last_coin_delta, 0);
        DG_CHECK_EQ(done.running_scripts, 0);
        DG_CHECK(done.last_bust_transition.empty());
        DG_CHECK(!rig.presentation->has("out_coin_ui", "WB_MainGame"));
        DG_CHECK(!rig.presentation->has("hide_widget", "WB_MainGame"));
        DG_CHECK(!rig.presentation->has("show_widget", "WB_OverkillBonus"));
        DG_CHECK_EQ(rig.scripts->aborted().size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(rig.scripts->aborted().front(), aborted_script);
        DG_CHECK(rig.scripts->completed().empty());
        DG_CHECK(!rig.scripts->has_pending());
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
            {},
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
            {},
            [&order, &ctx]() {
                order.push_back("body");
                ctx.record_active("script_command", ctx.current_tick, "AbortBodyCommand");
            });
        DG_CHECK(rig.scripts->has_pending());
        rig.scripts->abort_pending();
        DG_CHECK_EQ(order.size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(order[0], std::string("aborted_cb"));
        DG_CHECK(trace_has(ctx, "script_aborted", "MapEntry", "CS_Unit_Abort"));
        DG_CHECK(!trace_has(ctx, "script_completed", "MapEntry", "CS_Unit_Abort"));
        DG_CHECK(!trace_has(ctx, "script_command", "MapEntry", "AbortBodyCommand"));
        DG_CHECK(rig.scripts->completed().empty());
        DG_CHECK_EQ(rig.scripts->aborted().size(), static_cast<std::size_t>(1));
    }
}

namespace {
// ScriptRunner double that reports a missing/faulted script through OnFailed.
// Original GA_MainGameState_GameOver routes OnCompleted @256/279, OnAborted
// @320/343 and OnFailed @384/407 to the shared @508 completion block
// (OnFailed_8AC13 @384 -> handler entry @489 -> fall-through @508).
// MemoryScriptRunner never fails, so this exercises a synchronous runner
// failure at GameOver entry via the distinct OnFailed continuation.
class FailingScriptRunner final : public ScriptRunner {
public:
    void run_script(std::string_view script_id, bool async, ScriptDone done) override {
        (void)script_id;
        (void)async;
        ++calls;
        if (done) {
            done();
        }
    }
    void run_script(const ScriptRequest& request, ScriptDone done,
                    ScriptDone on_aborted) override {
        (void)done;
        ++calls;
        last_script = request.script_id;
        last_async = request.async;
        if (on_aborted) {
            on_aborted();
        }
    }
    void run_script(const ScriptRequest& request, ScriptDone done,
                    ScriptDone on_aborted, ScriptDone on_failed) override {
        (void)done;
        ++calls;
        last_script = request.script_id;
        last_async = request.async;
        if (on_failed) {
            on_failed();
        } else if (on_aborted) {
            on_aborted();
        }
    }
    int calls = 0;
    std::string last_script;
    bool last_async = false;
};
}  // namespace

DG_TEST(fix12_f5_gameover_script_failure_runs_shared_completion_once) {
    // OnFailed @384 -> @489 -> @508: even a missing/faulted CS_Battle_GameOver
    // runs the WB_GameOver completion block exactly once through the distinct
    // OnFailed continuation (not OnCompleted/OnAborted).
    auto progress = std::make_shared<MemoryProgressService>();
    progress->set_lp(0);
    progress->set_run_alcohol_consumed(10);
    progress->set_total_xp_and_level(0, 1);
    auto presentation = std::make_shared<MemoryPresentationService>();
    auto runner = std::make_shared<FailingScriptRunner>();
    SessionDependencies deps;
    deps.scripts = runner;
    deps.progress = progress;
    deps.presentation = presentation;
    MainGameSession session(deps);
    dg::core::StateMachine machine;
    session.enter_state(machine, StateIndex::GameOver);
    machine.step(1.0 / 60.0);
    const SessionContext& ctx = *session.context();
    DG_CHECK_EQ(runner->calls, 1);
    DG_CHECK_EQ(runner->last_script, std::string("CS_Battle_GameOver"));
    DG_CHECK(runner->last_async);
    DG_CHECK(trace_has(ctx, "script_failed", "GameOver", "CS_Battle_GameOver"));
    DG_CHECK(!trace_has(ctx, "script_completed", "GameOver", "CS_Battle_GameOver"));
    DG_CHECK(!trace_has(ctx, "script_aborted", "GameOver", "CS_Battle_GameOver"));
    DG_CHECK(trace_has(ctx, "wb_gameover_create", "GameOver", "K@508 Create WB_GameOver_C"));
    DG_CHECK(trace_has(ctx, "growth_transition", "GameOver", "xp_granted=10"));
    DG_CHECK(trace_has(ctx, "add_battle_xp", "GameOver", "xp=10 total_xp=10 level=1"));
    DG_CHECK(trace_has(ctx, "choice_dialog", "GameOver", "left=SYS_05BTN_END_000"));
    DG_CHECK_EQ(presentation->count("show_widget"), 1);
    DG_CHECK_EQ(presentation->count("choice_dialog"), 1);
    DG_CHECK_EQ(progress->save_count(), 1);
    DG_CHECK_EQ(progress->total_xp(), 10);
    DG_CHECK_EQ(progress->get_run_alcohol_consumed(), 0);
    DG_CHECK_EQ(trace_count(ctx, "wb_gameover_create", "GameOver"), 1);
    DG_CHECK_EQ(trace_count(ctx, "async_save_data", "GameOver"), 1);
    // WB_Choise exists after the completion, so Retry is live.
    machine.events().push(session_events::kGameOverRetry);
    machine.step(1.0 / 60.0);
    DG_CHECK_EQ(machine.depth(), static_cast<std::size_t>(0));
    DG_CHECK(trace_has(ctx, "transition", "GameOver",
                       "to=LV_Sandbox_MainGame G10 options=From=NewGame?"));
    DG_CHECK_EQ(progress->save_count(), 2);
}

DG_TEST(fix12_f5_gameover_deferred_completion_pause_window) {
    auto trace_tick = [](const SessionContext& ctx,
                         std::string_view action) -> std::uint64_t {
        for (const SessionTraceEntry& entry : ctx.trace) {
            if (entry.action == action) {
                return entry.tick;
            }
        }
        return 0;
    };
    {
        // Script completes on a later tick; the pause seam opens at completion
        // (ResetSkip @1082/SetSkipAvailable(true) @1114) and the next event
        // phase can still consume SkipGrowth before OnFinishUpdate @4367.
        Rig rig(SessionDependencies{}, false);
        rig.ctx().growth_pause_after_start = true;
        rig.progress->set_lp(0);
        rig.progress->set_run_alcohol_consumed(30);
        rig.progress->set_total_xp_and_level(0, 1);
        rig.enter(StateIndex::GameOver);  // tick 1
        rig.step(2);                      // ticks 2,3: script still pending
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(rig.scripts->pending_count(), static_cast<std::size_t>(1));
        DG_CHECK(!trace_has(ctx, "wb_gameover_create", "GameOver"));
        DG_CHECK(!trace_has(ctx, "finish_update", "GameOver"));
        rig.session.pump(rig.machine);  // OnCompleted at tick 3
        DG_CHECK_EQ(rig.scripts->pending_count(), static_cast<std::size_t>(0));
        DG_CHECK(trace_has(ctx, "wb_gameover_create", "GameOver", "K@508"));
        DG_CHECK(trace_has(ctx, "skip_button", "GameOver",
                           "ResetSkip @1082 SetSkipAvailable(true) @1114 "
                           "skip_available=true"));
        DG_CHECK(trace_has(ctx, "async_save_data", "GameOver", "K[32] AsyncSaveData"));
        DG_CHECK(!trace_has(ctx, "finish_update", "GameOver"));
        DG_CHECK_EQ(trace_tick(ctx, "wb_gameover_create"), 3ULL);
        DG_CHECK_EQ(rig.presentation->count("choice_dialog"), 0);
        DG_CHECK_EQ(rig.progress->total_xp(), 30);
        DG_CHECK_EQ(rig.progress->player_level(), 2);
        // SkipGrowth in the tick-4 event phase wins over the paused finish.
        rig.push(session_events::kGameOverSkipGrowth);
        rig.step();  // tick 4
        DG_CHECK_EQ(trace_tick(ctx, "finish_update"), 4ULL);
        DG_CHECK(trace_has(ctx, "growth_skip", "GameOver", "OnSkipRequested @4460"));
        DG_CHECK(trace_has(ctx, "gauge_skip_to_end", "GameOver",
                           "level=2 leveled_up=true"));
        DG_CHECK(trace_has(ctx, "finish_update", "GameOver", "OnFinishUpdate @4367"));
        DG_CHECK_EQ(trace_count(ctx, "finish_update", "GameOver"), 1);
        DG_CHECK_EQ(rig.presentation->count("choice_dialog"), 1);
        DG_CHECK_EQ(rig.progress->save_count(), 1);
    }
    {
        // Same deferred completion without skip: OnFinishUpdate runs on the
        // first update tick after completion (the seam is not dropped because
        // the script completed several ticks after GameOver entry).
        Rig rig(SessionDependencies{}, false);
        rig.ctx().growth_pause_after_start = true;
        rig.progress->set_lp(0);
        rig.progress->set_run_alcohol_consumed(10);
        rig.enter(StateIndex::GameOver);
        rig.step(2);
        rig.session.pump(rig.machine);  // completion at tick 3
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(trace_tick(ctx, "wb_gameover_create"), 3ULL);
        DG_CHECK_EQ(trace_count(ctx, "finish_update", "GameOver"), 0);
        rig.step();  // tick 4
        DG_CHECK_EQ(trace_tick(ctx, "finish_update"), 4ULL);
        DG_CHECK_EQ(trace_count(ctx, "finish_update", "GameOver"), 1);
        DG_CHECK_EQ(trace_count(ctx, "choice_dialog", "GameOver"), 1);
        DG_CHECK_EQ(rig.progress->save_count(), 1);
    }
}

DG_TEST(fix12_f7_ending_wb_gameover_retry_title_navigation) {
    {
        // Ending_01 shows WB_GameOver directly without a GameOver state
        // transition (fix12 F7). The widget's On Retry/On Title handlers
        // (WB_GameOver UMG bytecode 3956/4116) must stay live: G10 fade ->
        // reset -> save -> bStartNewGame -> OpenLevel(LV_Sandbox_MainGame).
        Rig rig;
        rig.progress->set_lp(1);
        rig.progress->set_run_alcohol_consumed(4);
        DG_CHECK(rig.progress->mark_fam_won());
        rig.session.enter_state(rig.machine, StateIndex::Ending_01);
        rig.step();
        DG_CHECK_EQ(top_name(rig), std::string("Ending_01"));
        DG_CHECK_EQ(rig.progress->save_count(), 0);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(0));
        DG_CHECK(ctx.level_exited);
        DG_CHECK(rig.progress->b_start_new_game());
        // Recovered ResetProgressForNewGame rebuild (0x144e111c5..ff ->
        // ApplyLevelRow 0x144e05e50): XP=0 recomputes level 1, DT row 1 LP=0
        // (same as the GameOver Retry case in fix12/par03; the old host
        // initial_lp=3 value was the clean-room placeholder). fix12 helper a49
        // merge integration: f7 test carried the stale lp=3 expectation.
        DG_CHECK_EQ(rig.progress->get_lp(), 0);
        DG_CHECK_EQ(rig.progress->get_run_alcohol_consumed(), 0);
        DG_CHECK_EQ(rig.progress->reset_count(), 1);
        DG_CHECK_EQ(rig.progress->save_count(), 1);
        DG_CHECK(trace_has(ctx, "gameover_retry", "Ending_01",
                           "On Retry WB_Choise right button fade_out_delay=0.600000"));
        DG_CHECK(trace_has(ctx, "reset_progress_for_new_game", "Ending_01",
                           "K[40] @1252 lp=0"));
        DG_CHECK(trace_has(ctx, "async_save_data", "Ending_01",
                           "K[42] @1324 AsyncSaveData"));
        DG_CHECK(trace_has(ctx, "set_b_start_new_game", "Ending_01",
                           "value=true K[44]-K[45] Not_PreBool(bChallengeChoiceOnly)"));
        DG_CHECK(trace_has(ctx, "transition", "Ending_01",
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
        // F7 + F2 polarity interaction: Retry's ResetProgressForNewGame clears
        // bFamWon (+0x1b8, original 0x144e106f0), so the first win of the next
        // run selects CS_EVENT_010_00 again (MarkFamWon 0->1 returns true,
        // SwitchValue @4546), not CS_Battle_Win.
        DG_CHECK(!rig.progress->fam_won());
        {
            SessionDependencies next_deps;
            next_deps.progress = rig.progress;
            Rig next_rig(std::move(next_deps), false);
            next_rig.progress->set_coin(5);
            next_rig.ctx().active_fam_rule_id = 1;
            next_rig.ctx().has_miser_soul = false;
            next_rig.ctx().battle_alcohol_score = 120;
            next_rig.ctx().overkill_excess = 112;
            next_rig.enter(StateIndex::BustBartender);
            DG_CHECK_EQ(next_rig.scripts->calls().size(), static_cast<std::size_t>(1));
            if (!next_rig.scripts->calls().empty()) {
                DG_CHECK_EQ(next_rig.scripts->calls().front().script,
                            std::string("CS_EVENT_010_00"));
                DG_CHECK(next_rig.scripts->calls().front().async);
            }
            DG_CHECK(!next_rig.scripts->has_call("CS_Battle_Win"));
            DG_CHECK(next_rig.progress->fam_won());
            DG_CHECK(trace_has(next_rig.ctx(), "script_select", "BustBartender",
                               "MarkFamWon=true -> CS_EVENT_010_00 (SwitchValue @4546)"));
        }
    }
    {
        // Ending_01 On Title (G11): fade, navigation to Boot, clear, no reset/save.
        Rig rig;
        rig.progress->set_lp(1);
        DG_CHECK(rig.progress->mark_fam_won());
        rig.session.enter_state(rig.machine, StateIndex::Ending_01);
        rig.step();
        rig.push(session_events::kGameOverTitle);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(0));
        DG_CHECK(ctx.level_exited);
        DG_CHECK_EQ(rig.progress->reset_count(), 0);
        DG_CHECK_EQ(rig.progress->save_count(), 0);
        DG_CHECK_EQ(rig.progress->get_lp(), 1);
        DG_CHECK(!rig.progress->b_start_new_game());
        DG_CHECK(trace_has(ctx, "gameover_title", "Ending_01",
                           "On Title WB_Choise left button fade_out_delay=0.600000"));
        DG_CHECK(trace_has(ctx, "transition", "Ending_01",
                           "to=Boot G11 options=From=Menu?"));
        DG_CHECK(!trace_has(ctx, "gameover_retry", "Ending_01"));
        DG_CHECK_EQ(rig.navigation->requests().size(), static_cast<std::size_t>(1));
        if (!rig.navigation->requests().empty()) {
            const MemoryMapNavigationService::Request& req =
                rig.navigation->requests()[0];
            DG_CHECK_EQ(req.map_path, std::string("/Game/Bacchus/Maps/Boot.Boot"));
            DG_CHECK(req.absolute);
            DG_CHECK_EQ(req.options, std::string("From=Menu?"));
        }
        DG_CHECK(rig.presentation->has("camera_fade", "0.60"));
        // On Title (G11) opens Boot From=Menu? without ResetProgressForNewGame
        // (original @4116/@1710/@1593), so bFamWon stays true and a later win
        // keeps the repeat-win polarity (MarkFamWon false -> CS_Battle_Win).
        DG_CHECK(rig.progress->fam_won());
        {
            SessionDependencies next_deps;
            next_deps.progress = rig.progress;
            Rig next_rig(std::move(next_deps), false);
            next_rig.progress->set_coin(5);
            next_rig.ctx().active_fam_rule_id = 1;
            next_rig.ctx().has_miser_soul = false;
            next_rig.ctx().battle_alcohol_score = 120;
            next_rig.ctx().overkill_excess = 112;
            next_rig.enter(StateIndex::BustBartender);
            DG_CHECK_EQ(next_rig.scripts->calls().size(), static_cast<std::size_t>(1));
            if (!next_rig.scripts->calls().empty()) {
                DG_CHECK_EQ(next_rig.scripts->calls().front().script,
                            std::string("CS_Battle_Win"));
                DG_CHECK(next_rig.scripts->calls().front().async);
            }
            DG_CHECK(!next_rig.scripts->has_call("CS_EVENT_010_00"));
            DG_CHECK(next_rig.progress->fam_won());
            DG_CHECK(trace_has(next_rig.ctx(), "script_select", "BustBartender",
                               "MarkFamWon=false -> CS_Battle_Win (SwitchValue @4546)"));
        }
    }
    {
        // Ending_02 inherits the WB_GameOver widget flow (Q2 hypothesis) and
        // must route the same widget events.
        Rig rig;
        DG_CHECK(rig.progress->mark_fam_won());
        rig.session.enter_state(rig.machine, StateIndex::Ending_02);
        rig.step();
        DG_CHECK_EQ(top_name(rig), std::string("Ending_02"));
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(0));
        DG_CHECK(ctx.level_exited);
        DG_CHECK(!rig.progress->fam_won());
        DG_CHECK_EQ(rig.progress->reset_count(), 1);
        DG_CHECK(trace_has(ctx, "gameover_retry", "Ending_02",
                           "On Retry WB_Choise right button fade_out_delay=0.600000"));
        DG_CHECK(trace_has(ctx, "transition", "Ending_02",
                           "to=LV_Sandbox_MainGame G10 options=From=NewGame?"));
        DG_CHECK_EQ(rig.navigation->requests().size(), static_cast<std::size_t>(1));
    }
}

namespace {

std::vector<std::string> fix12a_script_commands(const SessionContext& ctx,
                                                std::string_view state) {
    std::vector<std::string> out;
    for (const SessionTraceEntry& entry : ctx.trace) {
        if (entry.action == "script_command" && entry.state == state) {
            out.push_back(entry.detail);
        }
    }
    return out;
}

// Result-script visible side effects in presentation order. WB_MainGame
// show/hide is excluded here because the state entry shows the HUD; the
// HideCoinUI decoding (out_coin_ui, never hide_widget WB_MainGame) is checked
// separately.
std::vector<std::string> fix12a_presentation_flow(const Rig& rig) {
    static const char* const kWidgets[] = {"WB_OverkillBonus", "WB_LevelUpOk",
                                           "WB_CoinFlip", "WB_CoinFlipResult",
                                           "WB_Ending_Kari"};
    std::vector<std::string> out;
    for (const MemoryPresentationService::Event& event :
         rig.presentation->events()) {
        if (event.kind == "out_coin_ui" || event.kind == "coin_display") {
            out.push_back(event.kind + ":" + event.detail);
            continue;
        }
        if (event.kind != "show_widget" && event.kind != "hide_widget") {
            continue;
        }
        for (const char* widget : kWidgets) {
            if (event.detail == widget) {
                out.push_back(event.kind + ":" + event.detail);
                break;
            }
        }
    }
    return out;
}

const std::string kFix12aAddCoinCommand =
    "AddCoinBattleWin PopCoinUI -> Delay(0.5) -> CalcVictoryCoinReward -> AddCoin";

}  // namespace

DG_TEST(fix12a_result_script_command_order_matches_decoded) {
    // fix12a helper agent-19: decoded event_scripts_decoded.json root Commands
    // (original shipping assets, read independently of
    // scoring::plan_battle_coin_flow) fix the result-command order:
    //   CS_EVENT_010_00: If(FamOverkill){ShowOverkillBonus} -> AddCoinBattleWin
    //                    -> HideCoinUI -> HideOverkillBonus -> HideCoinUI
    //                    -> ShowLevelUp -> StartSearchMode
    //   CS_Battle_Win:   If(FamOverkill){ShowOverkillBonus} -> AddCoinBattleWin
    //                    -> HideCoinUI -> HideOverkillBonus -> ShowLevelUp
    //                    -> StartSearchMode (Switch_8 selects one of three)
    //   CS_Battle_Draw:  AddCoinBattleWin -> HideCoinUI -> RestartMainGame
    // The pre-fix occurrence-count loop emitted both CS_EVENT_010_00
    // HideCoinUI rows before HideOverkillBonus (exec 41 before exec 21).
    {
        // Fresh save win: MarkFamWon=true -> CS_EVENT_010_00, overkill true.
        Rig rig({}, false);
        rig.progress->set_coin(5);
        rig.ctx().active_fam_rule_id = 1;
        rig.ctx().has_miser_soul = false;
        rig.ctx().battle_alcohol_score = 120;
        rig.ctx().overkill_excess = 112;
        rig.enter(StateIndex::BustBartender);
        rig.session.pump(rig.machine);
        rig.step(2);
        const SessionContext& done = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("ChoiseSkillItem"));
        const std::vector<std::string> commands =
            fix12a_script_commands(done, "BustBartender");
        const std::vector<std::string> expected_commands = {
            "ShowOverkillBonus",
            kFix12aAddCoinCommand,
            "HideCoinUI",
            "HideOverkillBonus",
            "HideCoinUI",
            "ShowLevelUp",
            "StartSearchMode win=true"};
        DG_CHECK(commands == expected_commands);
        const std::vector<std::string> flow = fix12a_presentation_flow(rig);
        const std::vector<std::string> expected_flow = {
            "show_widget:WB_OverkillBonus", "coin_display:old=5 new=1605",
            "out_coin_ui:WB_MainGame", "hide_widget:WB_OverkillBonus",
            "out_coin_ui:WB_MainGame", "show_widget:WB_LevelUpOk"};
        DG_CHECK(flow == expected_flow);
        DG_CHECK_EQ(done.trace.size() > 0, true);
        DG_CHECK(!rig.presentation->has("hide_widget", "WB_MainGame"));
        DG_CHECK(!rig.presentation->has("show_widget", "WB_CoinFlipResult"));
    }
    {
        // CS_EVENT_010_00 with FamOverkill false: ShowOverkillBonus skipped,
        // HideOverkillBonus still runs between the two HideCoinUI commands.
        SessionDependencies deps;
        deps.scoring_hooks.victory_coin_reward =
            [](const scoring::VictoryCoinInput&) -> std::optional<int> {
            return 100;
        };
        Rig rig(std::move(deps), false);
        rig.progress->set_coin(5);
        rig.ctx().overkill_excess = 0;
        rig.enter(StateIndex::BustBartender);
        rig.session.pump(rig.machine);
        rig.step(2);
        const SessionContext& done = rig.ctx();
        const std::vector<std::string> commands =
            fix12a_script_commands(done, "BustBartender");
        const std::vector<std::string> expected_commands = {
            kFix12aAddCoinCommand, "HideCoinUI", "HideOverkillBonus",
            "HideCoinUI", "ShowLevelUp", "StartSearchMode win=true"};
        DG_CHECK(commands == expected_commands);
        const std::vector<std::string> flow = fix12a_presentation_flow(rig);
        const std::vector<std::string> expected_flow = {
            "coin_display:old=5 new=105", "out_coin_ui:WB_MainGame",
            "hide_widget:WB_OverkillBonus", "out_coin_ui:WB_MainGame",
            "show_widget:WB_LevelUpOk"};
        DG_CHECK(flow == expected_flow);
        DG_CHECK(!rig.presentation->has("hide_widget", "WB_MainGame"));
    }
    {
        // Repeat win: MarkFamWon=false -> CS_Battle_Win, single HideCoinUI
        // before HideOverkillBonus.
        SessionDependencies deps;
        deps.scoring_hooks.victory_coin_reward =
            [](const scoring::VictoryCoinInput&) -> std::optional<int> {
            return 100;
        };
        Rig rig(std::move(deps), false);
        rig.progress->set_coin(5);
        DG_CHECK(rig.progress->mark_fam_won());
        rig.ctx().overkill_excess = 112;
        rig.enter(StateIndex::BustBartender);
        rig.session.pump(rig.machine);
        rig.step(2);
        const SessionContext& done = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("ChoiseSkillItem"));
        const std::vector<std::string> commands =
            fix12a_script_commands(done, "BustBartender");
        const std::vector<std::string> expected_commands = {
            "ShowOverkillBonus", kFix12aAddCoinCommand, "HideCoinUI",
            "HideOverkillBonus", "ShowLevelUp", "StartSearchMode win=true"};
        DG_CHECK(commands == expected_commands);
        const std::vector<std::string> flow = fix12a_presentation_flow(rig);
        const std::vector<std::string> expected_flow = {
            "show_widget:WB_OverkillBonus", "coin_display:old=5 new=105",
            "out_coin_ui:WB_MainGame", "hide_widget:WB_OverkillBonus",
            "show_widget:WB_LevelUpOk"};
        DG_CHECK(flow == expected_flow);
        DG_CHECK(!rig.presentation->has("hide_widget", "WB_MainGame"));
    }
    {
        // Double bust: BustBoth -> CS_Battle_Draw -> RestartMainGame -> Start.
        Rig rig({}, false);
        rig.progress->set_coin(5);
        rig.ctx().active_fam_rule_id = 1;
        rig.ctx().has_miser_soul = false;
        rig.ctx().battle_alcohol_score = 120;
        rig.ctx().overkill_excess = 112;
        rig.enter(StateIndex::BustBoth);
        rig.session.pump(rig.machine);
        rig.step(2);
        const SessionContext& done = rig.ctx();
        DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
        const std::vector<std::string> commands =
            fix12a_script_commands(done, "BustBoth");
        const std::vector<std::string> expected_commands = {
            kFix12aAddCoinCommand, "HideCoinUI", "RestartMainGame"};
        DG_CHECK(commands == expected_commands);
        const std::vector<std::string> flow = fix12a_presentation_flow(rig);
        const std::vector<std::string> expected_flow = {
            "coin_display:old=5 new=1605", "out_coin_ui:WB_MainGame"};
        DG_CHECK(flow == expected_flow);
        DG_CHECK(!rig.presentation->has("hide_widget", "WB_MainGame"));
        DG_CHECK(!rig.presentation->has("show_widget", "WB_CoinFlipResult"));
    }
}

DG_TEST(fix12_agent49_retry_branches_preserve_progress_baseline) {
    // fix12 helper a49: ResetProgressForNewGame 0x144e106f0 early-returns for
    // Blocked / PendingToken1b0 / ConsumedContinue / RestoredLastBattle
    // before the ClearedToNewGame rebuild at 0x144e10ca9. Those branches and
    // the rejected Challenge guard (+0x419 -> 0x144e0eb34 xor al,al; ret)
    // must leave the progress baseline, fam_won (save+0x1b8),
    // run_alcohol_consumed and reset_count untouched. Only ClearedToNewGame
    // and a successful Challenge tail (0x144e0ea8a save+0x1b8=1) rebuild.
    auto seed_progress = [](Rig& rig) {
        rig.progress->set_lp(5);
        rig.progress->set_total_xp_and_level(0, 1);
        rig.progress->set_run_alcohol_consumed(4);
        DG_CHECK(rig.progress->mark_fam_won());
    };
    {
        // RestoredLastBattle (RetryFromLastBattleOnRetry +0x1b4=1).
        Rig rig;
        seed_progress(rig);
        rig.ctx().retry_state->retry_from_last_battle_on_retry();
        rig.session.enter_state(rig.machine, StateIndex::Ending_01);
        rig.step();
        // Entering the state runs the GameOver growth (add_battle_xp
        // zeroes run_alcohol_consumed); re-seed it so the Retry branch
        // itself is what is under test.
        rig.progress->set_run_alcohol_consumed(4);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(rig.progress->fam_won());
        DG_CHECK_EQ(rig.progress->get_run_alcohol_consumed(), 4);
        DG_CHECK_EQ(rig.progress->reset_count(), 0);
        DG_CHECK_EQ(rig.progress->get_lp(), 5);
        DG_CHECK(trace_has(ctx, "reset_progress_for_new_game", "Ending_01",
                           "K[40] @1252 lp=5"));
        DG_CHECK(trace_has(ctx, "retry_reset_state", "Ending_01",
                           "branch=RestoredLastBattle returned=true"));
        DG_CHECK_EQ(rig.navigation->requests().size(), static_cast<std::size_t>(1));
    }
    {
        // ConsumedContinue (RetryFromSearchOnRetry +0x1b6=1).
        Rig rig;
        seed_progress(rig);
        rig.ctx().retry_state->retry_from_search_on_retry(true);
        rig.enter(StateIndex::GameOver);
        // Entering the state runs the GameOver growth (add_battle_xp
        // zeroes run_alcohol_consumed); re-seed it so the Retry branch
        // itself is what is under test.
        rig.progress->set_run_alcohol_consumed(4);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(rig.progress->fam_won());
        DG_CHECK_EQ(rig.progress->get_run_alcohol_consumed(), 4);
        DG_CHECK_EQ(rig.progress->reset_count(), 0);
        DG_CHECK_EQ(rig.progress->get_lp(), 5);
        DG_CHECK(trace_has(ctx, "retry_reset_state", "GameOver",
                           "branch=ConsumedContinue returned=true"));
        DG_CHECK_EQ(rig.navigation->requests().size(), static_cast<std::size_t>(1));
        if (!rig.navigation->requests().empty()) {
            DG_CHECK_EQ(rig.navigation->requests()[0].options,
                        std::string("From=Continue?"));
        }
    }
    {
        // PendingToken1b0 (dword[+0x1b0] != 0).
        Rig rig;
        seed_progress(rig);
        rig.ctx().retry_state->retry_from_last_battle_on_retry();
        rig.ctx().retry_state->dword_1b0 = 7;
        rig.enter(StateIndex::GameOver);
        // Entering the state runs the GameOver growth (add_battle_xp
        // zeroes run_alcohol_consumed); re-seed it so the Retry branch
        // itself is what is under test.
        rig.progress->set_run_alcohol_consumed(4);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(rig.progress->fam_won());
        DG_CHECK_EQ(rig.progress->get_run_alcohol_consumed(), 4);
        DG_CHECK_EQ(rig.progress->reset_count(), 0);
        DG_CHECK_EQ(rig.progress->get_lp(), 5);
        DG_CHECK(trace_has(ctx, "retry_reset_state", "GameOver",
                           "branch=PendingToken1b0 returned=true"));
    }
    {
        // Blocked (+0x418) -> returned=false; no progress change.
        Rig rig;
        seed_progress(rig);
        rig.ctx().retry_state->flag_418 = true;
        rig.ctx().retry_state->retry_from_last_battle_on_retry();
        rig.enter(StateIndex::GameOver);
        // Entering the state runs the GameOver growth (add_battle_xp
        // zeroes run_alcohol_consumed); re-seed it so the Retry branch
        // itself is what is under test.
        rig.progress->set_run_alcohol_consumed(4);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(rig.progress->fam_won());
        DG_CHECK_EQ(rig.progress->get_run_alcohol_consumed(), 4);
        DG_CHECK_EQ(rig.progress->reset_count(), 0);
        DG_CHECK_EQ(rig.progress->get_lp(), 5);
        DG_CHECK(trace_has(ctx, "retry_reset_state", "GameOver",
                           "branch=Blocked returned=false"));
    }
    {
        // Challenge + guard +0x419 -> 0x144e0eb34 returns false; no rebuild.
        Rig rig;
        seed_progress(rig);
        rig.ctx().retry_challenge_flag_3f0 = 1;
        rig.ctx().retry_state->flag_419 = true;
        rig.ctx().retry_state->retry_from_search_on_retry(true);
        rig.enter(StateIndex::GameOver);
        // Entering the state runs the GameOver growth (add_battle_xp
        // zeroes run_alcohol_consumed); re-seed it so the Retry branch
        // itself is what is under test.
        rig.progress->set_run_alcohol_consumed(4);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(rig.progress->fam_won());
        DG_CHECK_EQ(rig.progress->get_run_alcohol_consumed(), 4);
        DG_CHECK_EQ(rig.progress->reset_count(), 0);
        DG_CHECK_EQ(rig.progress->get_lp(), 5);
        DG_CHECK(trace_has(ctx, "retry_reset_state", "GameOver",
                           "branch=Challenge returned=false"));
    }
    {
        // Successful Challenge tail (0x144e0e970): rebuild + save+0x1b8=1
        // (0x144e0ea8a), so fam_won is true after the reset.
        Rig rig;
        seed_progress(rig);
        rig.progress->set_run_alcohol_consumed(4);
        rig.ctx().retry_challenge_flag_3f0 = 1;
        rig.ctx().retry_state->retry_from_search_on_retry(true);
        rig.enter(StateIndex::GameOver);
        // Entering the state runs the GameOver growth (add_battle_xp
        // zeroes run_alcohol_consumed); re-seed it so the Retry branch
        // itself is what is under test.
        rig.progress->set_run_alcohol_consumed(4);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(rig.progress->fam_won());
        DG_CHECK_EQ(rig.progress->get_run_alcohol_consumed(), 0);
        DG_CHECK_EQ(rig.progress->reset_count(), 1);
        DG_CHECK_EQ(rig.progress->get_lp(), 0);
        DG_CHECK(trace_has(ctx, "retry_reset_state", "GameOver",
                           "branch=Challenge returned=true"));
    }
    {
        // ClearedToNewGame (engaged, +0x1b4==0, +0x1b6==0, no token):
        // new-game rebuild runs and clears fam_won (fresh save default).
        Rig rig;
        seed_progress(rig);
        rig.ctx().retry_state->retry_from_search_on_retry(false);
        rig.enter(StateIndex::GameOver);
        // Entering the state runs the GameOver growth (add_battle_xp
        // zeroes run_alcohol_consumed); re-seed it so the Retry branch
        // itself is what is under test.
        rig.progress->set_run_alcohol_consumed(4);
        rig.push(session_events::kGameOverRetry);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(!rig.progress->fam_won());
        DG_CHECK_EQ(rig.progress->get_run_alcohol_consumed(), 0);
        DG_CHECK_EQ(rig.progress->reset_count(), 1);
        DG_CHECK_EQ(rig.progress->get_lp(), 0);
        DG_CHECK(trace_has(ctx, "retry_reset_state", "GameOver",
                           "branch=ClearedToNewGame returned=true"));
    }
}

DG_TEST(fix12a_agent1_bust_both_restart_resets_actor_alcohol_and_bust_flags) {
    // fix12a helper agent-1: original RestartMainGame 0x144df5ed0 resets both
    // actor status objects before StartGamePhase (0x144df5ef0..0x144df5f5a):
    //   mov byte ptr [rax+0x120], 0       ; 0x144df5f36 clears the bust flag
    //   call 0x144dab010(status, 0, 0)    ; 0x144df5f49 clears alcohol
    // 0x144dab016..0x144dab03b stores prev(+0x128)=old and current(+0x124)=
    // max(edx=0,0)=0, then recomputes pct(+0x130) and state(+0x1a0).
    // CS_Battle_Draw @45 -> RestartMainGame -> T27 Start must therefore clear
    // the live Player/Fam alcohol and IsFamOverkill(+0x120) mirrors instead of
    // carrying the bust values into the restarted round.
    Rig rig({}, false);  // deferred CS_Battle_Draw so the reset point is observable
    rig.progress->set_coin(0);
    rig.ctx().active_fam_rule_id = 0;
    rig.ctx().has_miser_soul = false;
    // Rule 0 drink 10 adds +1 to both actors (see a16 test above):
    // Player 14/14 +1 = 15/14 bust; Fam 15/6 +1 = 16/6 overflow 10.
    rig.ctx().player_intoxication = 14;
    rig.ctx().player_alcohol_max = 14;
    rig.ctx().fam_intoxication = 15;
    rig.ctx().fam_alcohol_max = 6;
    rig.ctx().player_drink_id = 10;
    rig.ctx().fam_drink_id = 10;
    rig.enter(StateIndex::Cheer);
    DG_CHECK_EQ(top_name(rig), std::string("BustBoth"));
    DG_CHECK(rig.ctx().last_player_busted);
    DG_CHECK(rig.ctx().last_fam_busted);
    DG_CHECK_EQ(rig.ctx().player_intoxication, 15);
    DG_CHECK_EQ(rig.ctx().fam_intoxication, 16);
    DG_CHECK_EQ(rig.ctx().battle_alcohol_score, 31);
    // Deferred CS_Battle_Draw pending: no restart reset and no coin yet.
    DG_CHECK_EQ(rig.progress->coin(), 0);
    // Complete CS_Battle_Draw: AddCoinBattleWin -> HideCoinUI ->
    // RestartMainGame resets both actor status mirrors (coin already awarded
    // from the pre-restart overkill/alcohol inputs: 2*31 = 62, no overkill).
    rig.session.pump(rig.machine);
    DG_CHECK(trace_has(rig.ctx(), "restart_main_game", "BustBoth"));
    DG_CHECK_EQ(rig.progress->coin(), 62);
    DG_CHECK_EQ(rig.ctx().player_intoxication, 0);
    DG_CHECK_EQ(rig.ctx().fam_intoxication, 0);
    DG_CHECK(!rig.ctx().last_player_busted);
    DG_CHECK(!rig.ctx().last_fam_busted);
    DG_CHECK_EQ(rig.ctx().overkill_excess, 0);
    DG_CHECK_EQ(rig.ctx().battle_alcohol_score, 0);
    // T27 Start consumes [0x459] and does not advance round_index (0 here:
    // this rig entered Cheer directly without a prior Start); lands on
    // PlayDrinkToBoard.
    rig.step(2);
    DG_CHECK_EQ(top_name(rig), std::string("PlayDrinkToBoard"));
    DG_CHECK_EQ(rig.ctx().round_index, 0);
    // Next Cheer starts from 0/14 and 0/6: drink 10 yields 1/14 + 1/6, no
    // bust and no overkill. Pre-fix (carryover 15/14, 16/6) this Cheer would
    // bust both again (16/14, 17/6) with IsFamOverkill suppressed by +0x120=1.
    rig.ctx().player_drink_id = 10;
    rig.ctx().fam_drink_id = 10;
    rig.enter(StateIndex::Cheer);
    const SessionContext& next = rig.ctx();
    DG_CHECK(trace_has(next, "cheer_safe", "Cheer"));
    DG_CHECK(!next.last_player_busted);
    DG_CHECK(!next.last_fam_busted);
    DG_CHECK_EQ(next.last_bust_outcome, std::string("None"));
    DG_CHECK_EQ(next.player_intoxication, 1);
    DG_CHECK_EQ(next.fam_intoxication, 1);
    DG_CHECK_EQ(next.overkill_excess, 0);
    DG_CHECK_EQ(next.battle_alcohol_score, 2);
    // Only the first (busted) Cheer produced isBustedPlayer=true.
    DG_CHECK_EQ(trace_count(next, "busted_select", "Cheer",
                            "isBustedPlayer=true"),
                1);
    DG_CHECK_EQ(trace_count(next, "restart_main_game", "BustBoth"), 1);
}
