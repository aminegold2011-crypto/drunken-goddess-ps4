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
    DG_CHECK_EQ(first.trace.size(), static_cast<std::size_t>(581));
    DG_CHECK_EQ(second.trace.size(), static_cast<std::size_t>(581));
    DG_CHECK_EQ(first.ticks, 32ULL);
    DG_CHECK_EQ(second.ticks, 32ULL);
    // p95 merged golden (p20 recovered bar rules/state machine + p86 scoring
    // rebind + p87 level runtime): 560 entries, 32 ticks. p87 adds the
    // Start-state level_runtime line and uses the recovered L1R1
    // FamAlcoholMax=6 for Fam drink denominators (+1 trace entry vs the
    // 559-entry pre-p87 p20 golden f142f4eacaa64e57). fix12 integration on
    // owner agent-31/fix12 adds: P03-C overkill wiring (+6 Cheer overkill
    // rows; turn-4 Fam 118/6 excess 112 => victory_coin base=800 coins=1600
    // and add_coin amount=1600 coin=0->1600 from the recovered p07 U08
    // reward model), agent-16 F3/F4 BustPlayer CS_Battle_Lose RemainLife=1
    // line + WB_CoinFlip/WB_CoinFlipResult/WaitDelay rows (+2 BustPlayer
    // lines), and agent-49 R2-1/R2-2 + W1 decoded condition evaluation (1096
    // executed script commands after the overkill Cheer Then branches).
    // fix12 agent-18 F5 adds the recovered WB_GameOver lifecycle rows
    // (+13: WB_GameOver create, skip button, gauge init, Delay 0.2, 4 initial
    // old==new status rows, gauge update, skip enable, finish update, Delay
    // 0.4, choice UI). Merged golden: 581 entries, 32 ticks, hash
    // 090192b9b954a3d9 (agent-44 verified with F5 + score initial rows).
    DG_CHECK_EQ(first.trace_hash, std::string("090192b9b954a3d9"));
    DG_CHECK_EQ(second.trace_hash, first.trace_hash);
    DG_CHECK_EQ(first.trace_text, second.trace_text);
    DG_CHECK_EQ(first.visited_states, second.visited_states);
    DG_CHECK_EQ(first.visited_states, expected_visited_states());
    DG_CHECK_EQ(first.trace_hash, MainGameSession::hash_trace(first.trace));
    DG_CHECK_EQ(MainGameSession::format_trace(first.trace), first.trace_text);

    DG_CHECK(first.trace_text.rfind(
                 "1|1|map_enter|MapEntry|options=From=NewGame?", 0) == 0);
    const std::string last_line =
        "581|32|transition|GameOver|to=LV_Sandbox_MainGame G10 options=From=NewGame?";
    DG_CHECK(first.trace_text.size() > last_line.size());
    DG_CHECK(first.trace_text.compare(first.trace_text.size() - last_line.size(),
                                      last_line.size(), last_line) == 0);

    // Sequence numbers are contiguous and ticks are monotonic within 1..32.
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
    DG_CHECK_EQ(first.trace.back().tick, 32ULL);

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
    DG_CHECK(scenario_has(first, "overkill", "Cheer",
                          "player=2/14 fam=118/6 excess=112 margin=10 "
                          "overkill=true alcohol_score=120"));
    DG_CHECK(scenario_has(first, "victory_coin", "BustBartender",
                          "base=800 coins=1600 resolved=true unresolved="));
    DG_CHECK(scenario_has(first, "add_coin", "BustBartender",
                          "amount=1600 coin=0->1600"));
    DG_CHECK(scenario_has(first, "coin_flip_ui", "BustPlayer",
                          "WB_CoinFlip -> OnPressed_Event -> WB_CoinFlipResult "
                          "IsFront=true source=fixed"));
    DG_CHECK(scenario_has(first, "wait_delay", "BustPlayer",
                          "WaitDelay=2.000000 IsFront=true"));
    DG_CHECK(scenario_has(first, "transition", "BustBartender",
                          "to=ChoiseSkillItem T26"));
    DG_CHECK(scenario_has(first, "transition", "BustPlayer",
                          "to=ChoiseSkillItem T25 ChoiseSkillItem_C@3070 after Turn.End"));
    DG_CHECK(scenario_has(first, "transition", "BustPlayer",
                          "to=GameOver T23 CS_EVENT_020_00 -> GameOver_C@100"));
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
    DG_CHECK_EQ(other_seed.ticks, 32ULL);
    DG_CHECK_EQ(other_seed.trace.size(), static_cast<std::size_t>(581));
    // Integrated fix12 golden seed 12345 (pre-p87 p20 golden 9e84f08d4bc2958c;
    // refreshed after the p87 level_runtime/FamAlcoholMax merge, P03-C
    // overkill rows + turn-4 coin reward, agent-16 F3/F4 BustPlayer lines,
    // agent-49 condition evaluation and F5's +13 GameOver rows).
    DG_CHECK_EQ(other_seed.trace_hash, std::string("dcf65f02bf92e7c2"));
    DG_CHECK(other_seed.trace_hash != first.trace_hash);
    DG_CHECK(other_seed.trace_text != first.trace_text);
    const ScenarioResult other_seed_again = run_full_round_scenario(12345);
    DG_CHECK_EQ(other_seed_again.trace_hash, other_seed.trace_hash);
    DG_CHECK_EQ(other_seed_again.trace_text, other_seed.trace_text);
}

int main() { return run_gameplay_test_suite("dg_gameplay_session"); }
