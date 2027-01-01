// r15 deterministic full-round scenario and trace golden tests.
#include <cstddef>
#include <cstdint>
#include <map>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/main_game_session.h"
#include "gameplay_test_runner.h"
#include "session_test_helpers.h"
#include "test_harness.h"

using namespace dg::gameplay::session;
using namespace dg::test::session_helpers;

namespace {

const std::vector<std::string>& expected_visited_states() {
    static const std::vector<std::string> states = {
        "MapEntry",
        "Start",
        "PlayDrinkToBoard",
        "ShuffleDrinksOnBoard",
        "SelectTrickCard",
        "SelectGlassPlayer",
        "SelectGlassBartender",
        "SelectedGlassBoth",
        "Cheer",
        "DrawCard",
        "SuggestChangeRules",
        "BustBartender",
        "ChoiseSkillItem",
        "BustPlayer",
        "GameOver",
    };
    return states;
}

const std::map<std::string, int>& expected_transition_counts() {
    static const std::map<std::string, int> counts = {
        {"T01", 1}, {"T02", 6}, {"T03", 6}, {"T04", 6}, {"T05", 6},
        {"T07", 6}, {"T09", 3}, {"T10", 6}, {"T11", 3}, {"T12", 4},
        {"T13", 1}, {"T14", 2}, {"T20", 2}, {"T21", 1}, {"T23", 1},
        {"T25", 1}, {"T26", 1}, {"G10", 1},
    };
    return counts;
}

int transition_occurrences(const ScenarioResult& result, std::string_view tid) {
    int count = 0;
    for (const SessionTraceEntry& entry : result.trace) {
        if (entry.action == "transition" && contains_token(entry.detail, tid)) {
            ++count;
        }
    }
    return count;
}

bool scenario_has(const ScenarioResult& result, std::string_view action,
                  std::string_view state = {}, std::string_view detail_sub = {}) {
    for (const SessionTraceEntry& entry : result.trace) {
        if (entry.action != action) {
            continue;
        }
        if (!state.empty() && entry.state != state) {
            continue;
        }
        if (!detail_sub.empty() && entry.detail.find(detail_sub) == std::string::npos) {
            continue;
        }
        return true;
    }
    return false;
}

}  // namespace

DG_TEST(r15_full_round_scenario_golden) {
    const ScenarioResult first = run_full_round_scenario();
    const ScenarioResult second = run_full_round_scenario();

    DG_CHECK_EQ(first.name, std::string("full_round"));
    DG_CHECK_EQ(first.trace.size(), static_cast<std::size_t>(598));
    DG_CHECK_EQ(second.trace.size(), static_cast<std::size_t>(598));
    DG_CHECK_EQ(first.ticks, 153ULL);
    DG_CHECK_EQ(second.ticks, 153ULL);
    // Merged fix12 golden (a50 F1/F2 + a13 F3/F4 + a18 F5 + a60 F7 on the
    // p95/p20/p86/p87 base): pre-fix12 trace was 568 entries / 32 ticks
    // (hash aa251774ca587d40). fix12 F1+F2 (agent-25, polarity corrected per
    // original MarkFamWon 0x144e0d530) rebuilds the T26/T27 result flow from
    // the original Kismet and decoded scripts (+9 rows: 577 / 32 ticks /
    // 52befc0c2a90a8c3). a13 F3/F4 splits the BustPlayer coin flip into the
    // recovered async Start CoinFlip -> press -> Result -> WaitDelay(2.0 s) ->
    // OnFinish chain (+121 ticks, +8 rows: end_ability@368/@3260/@290,
    // coin_flip_start/finish, restart_glasses + 3x restart_glass). a18 F5
    // adds the WB_GameOver lifecycle rows (wb_gameover_create, gauge_init,
    // delay, 4 status_up_item, add_battle_xp, gauge_update, finish_update,
    // choice_ui, growth_layout). a60 F7 applies the CS_Battle_GameOver ending
    // command effects once. Combined: 598 entries, 153 ticks, hash
    // 9d50ee33e2d3fa67. The T26 reward comes from the decoded AddCoinBattleWin
    // command: turn-4 Fam 118/6, excess 112, alcohol score 120, rule 1 x2 =>
    // base=800 coins=1600 (coin 0->1600), matching the recovered p07/p86 model.
    DG_CHECK_EQ(first.trace_hash, std::string("9d50ee33e2d3fa67"));
    DG_CHECK_EQ(second.trace_hash, first.trace_hash);
    DG_CHECK_EQ(first.trace_text, second.trace_text);
    DG_CHECK_EQ(first.visited_states, second.visited_states);
    DG_CHECK_EQ(first.visited_states, expected_visited_states());
    DG_CHECK_EQ(first.trace_hash, MainGameSession::hash_trace(first.trace));
    DG_CHECK_EQ(MainGameSession::format_trace(first.trace), first.trace_text);

    DG_CHECK(first.trace_text.rfind(
                 "1|1|map_enter|MapEntry|options=From=NewGame?", 0) == 0);
    const std::string last_line =
        "598|153|transition|GameOver|to=LV_Sandbox_MainGame G10 options=From=NewGame?";
    DG_CHECK(first.trace_text.size() > last_line.size());
    DG_CHECK(first.trace_text.compare(first.trace_text.size() - last_line.size(),
                                      last_line.size(), last_line) == 0);

    // Sequence numbers are contiguous and ticks are monotonic within 1..153.
    std::uint64_t previous_tick = 0;
    for (std::size_t i = 0; i < first.trace.size(); ++i) {
        const SessionTraceEntry& entry = first.trace[i];
        DG_CHECK_EQ(entry.sequence, static_cast<std::uint64_t>(i + 1));
        DG_CHECK(entry.tick >= previous_tick);
        DG_CHECK(entry.tick >= 1 && entry.tick <= first.ticks);
        DG_CHECK(!entry.action.empty());
        DG_CHECK(!entry.state.empty());
        previous_tick = entry.tick;
    }
    DG_CHECK_EQ(first.trace.back().tick, 153ULL);

    // Confirmed / hypothesized transition counts observed in the round.
    const auto& counts = expected_transition_counts();
    int total_transitions = 0;
    for (const auto& item : counts) {
        DG_CHECK_EQ(transition_occurrences(first, item.first), item.second);
        total_transitions += item.second;
    }
    DG_CHECK_EQ(total_transitions, 57);
    int actual_transition_entries = 0;
    for (const SessionTraceEntry& entry : first.trace) {
        if (entry.action == "transition") {
            ++actual_transition_entries;
        }
    }
    DG_CHECK_EQ(actual_transition_entries, 57);

    // Key scenario milestones.
    DG_CHECK(scenario_has(first, "from_option", "MapEntry",
                          "From=NewGame branch=NewGame"));
    DG_CHECK(scenario_has(first, "start_game_phase", "MapEntry",
                          "BCS_MainGameSubsystem::StartGamePhase 0x144dd6b90 -> OnStartGamePhase"));
    DG_CHECK(scenario_has(first, "transition", "Start", "to=PlayDrinkToBoard T01"));
    DG_CHECK(scenario_has(first, "transition", "SelectGlassBartender",
                          "to=SelectedGlassBoth T07 "
                          "IsSelectedByPlayerAndBartender=true"));
    DG_CHECK(scenario_has(first, "transition", "SelectedGlassBoth",
                          "to=Cheer T10 (GiveAbilityAndActivateOnceWithEventData)"));
    DG_CHECK(scenario_has(first, "cheer_safe", "Cheer", "Busted=None"));
    DG_CHECK(scenario_has(first, "transition", "SelectedGlassBoth",
                          "to=DrawCard T09"));
    DG_CHECK(scenario_has(first, "transition", "DrawCard",
                          "to=SuggestChangeRules T11"));
    DG_CHECK(scenario_has(first, "transition", "SuggestChangeRules",
                          "to=PlayDrinkToBoard T12"));
    DG_CHECK(scenario_has(first, "transition", "SuggestChangeRules",
                          "to=PlayDrinkToBoard T13"));
    // Recovered L1 deck (no unlocked drinks) selects rule 1 (MultiplyCostCoin
    // x2); the old clean-room selector produced rule 15 here.
    DG_CHECK(scenario_has(first, "fam_rule_activated", "SuggestChangeRules",
                          "rule=1 fam_intoxication=3"));
    DG_CHECK(scenario_has(first, "transition", "Cheer",
                          "to=BustBartender T21 (K2Node_Select Busted)"));
    DG_CHECK(scenario_has(first, "victory_coin", "BustBartender",
                          "base=800 coins=1600 resolved=true"));
    DG_CHECK(scenario_has(first, "add_coin", "BustBartender",
                          "amount=1600 coin=0->1600"));
    DG_CHECK(scenario_has(first, "transition", "BustBartender",
                          "to=ChoiseSkillItem T26"));
    // a13 F3/F4: async BustPlayer coin flip, explicit end-ability rows and
    // restart_glass loop on the true (IsFront=true) branch.
    DG_CHECK(scenario_has(first, "end_ability", "BustPlayer", "K2_EndAbility@368"));
    DG_CHECK(scenario_has(first, "coin_flip_start", "BustPlayer", "StartCoinFlip@3275"));
    DG_CHECK(scenario_has(first, "coin_flip_ui", "BustPlayer",
                          "OnPressed_Event -> WB_CoinFlipResult IsFront=true source=fixed"));
    DG_CHECK(scenario_has(first, "wait_delay", "BustPlayer", "WaitDelay=2.000000"));
    DG_CHECK(scenario_has(first, "coin_flip_finish", "BustPlayer",
                          "OnFinish_37D1@4114 RemoveFromParent(WB_CoinFlipResult)"));
    DG_CHECK(scenario_has(first, "shuffle", "BustPlayer", "GlassPlacementHandler.Shuffle(false)@3965"));
    DG_CHECK(scenario_has(first, "restart_glass", "BustPlayer", "index=0"));
    DG_CHECK(scenario_has(first, "restart_glass", "BustPlayer",
                          "index=2 slot=2 final_drink=10 Restart@2504"));
    DG_CHECK(scenario_has(first, "transition", "BustPlayer",
                          "to=ChoiseSkillItem T25 ChoiseSkillItem_C@3070 after Turn.End"));
    DG_CHECK(scenario_has(first, "end_ability", "BustPlayer", "K2_EndAbility@3260"));
    DG_CHECK(scenario_has(first, "transition", "BustPlayer",
                          "to=GameOver T23 CS_EVENT_020_00 -> GameOver_C@100"));
    DG_CHECK(scenario_has(first, "end_ability", "BustPlayer", "K2_EndAbility@290"));
    // a18 F5: WB_GameOver lifecycle rows before the retry/title choice.
    DG_CHECK(scenario_has(first, "wb_gameover_create", "GameOver", "K@508 Create WB_GameOver_C"));
    DG_CHECK(scenario_has(first, "gauge_init", "GameOver", "WB_GameOver_Gauge.Init"));
    DG_CHECK(scenario_has(first, "finish_update", "GameOver", "OnFinishUpdate @4367"));
    DG_CHECK(scenario_has(first, "choice_ui", "GameOver", "ShowChoiseUI @2771"));
    DG_CHECK(scenario_has(first, "choice_dialog", "GameOver", "right=SYS_05BTN_TTL_000"));
    DG_CHECK(scenario_has(first, "growth_transition", "GameOver",
                          "xp_granted=0 total_xp=0->0 level=1->1 ticks=1 "
                          "finished=true"));
    DG_CHECK(scenario_has(first, "gameover_retry", "GameOver",
                          "fade_out_delay=0.600000"));
    DG_CHECK(scenario_has(first, "reset_progress_for_new_game", "GameOver",
                          "K[40] @1252 lp=3"));
    DG_CHECK(scenario_has(first, "async_save_data", "GameOver",
                          "K[42] @1324 AsyncSaveData"));
    DG_CHECK(scenario_has(first, "set_b_start_new_game", "GameOver",
                          "value=true K[44]-K[45] Not_PreBool(bChallengeChoiceOnly)"));
    DG_CHECK(scenario_has(first, "transition", "GameOver",
                          "to=LV_Sandbox_MainGame G10 options=From=NewGame?"));

    // Seed sensitivity of the deterministic host RNG (deck draws / bucket masks).
    const ScenarioResult other_seed = run_full_round_scenario(12345);
    DG_CHECK_EQ(other_seed.ticks, 153ULL);
    DG_CHECK_EQ(other_seed.trace.size(), static_cast<std::size_t>(598));
    // Seed 12345 golden on the merged fix12 tree (F1/F2 + F3/F4 + F5 + F7):
    // 598 entries, 153 ticks, hash 0eda12d270a1dbc5.
    DG_CHECK_EQ(other_seed.trace_hash, std::string("0eda12d270a1dbc5"));
    DG_CHECK(other_seed.trace_hash != first.trace_hash);
    DG_CHECK(other_seed.trace_text != first.trace_text);
    const ScenarioResult other_seed_again = run_full_round_scenario(12345);
    DG_CHECK_EQ(other_seed_again.trace_hash, other_seed.trace_hash);
    DG_CHECK_EQ(other_seed_again.trace_text, other_seed.trace_text);
}

int main() { return run_gameplay_test_suite("dg_gameplay_session"); }
