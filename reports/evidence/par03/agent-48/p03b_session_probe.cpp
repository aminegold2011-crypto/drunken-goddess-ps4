// par03 agent-48 (P03-B) host session probe.
//
// Built out-of-tree against the candidate pin (origin/agent-2/p95 @ 2c594d42)
// and linked with the candidate's libdg_gameplay_session.a. It drives the
// recovered MainGameSession / result states with the candidate's own test Rig
// (tests/gameplay/session_test_helpers.h) and prints raw port behaviour
// (trace rows, scripts, presentation events, navigation requests) so the
// report can compare port results against the original game evidence.
//
// This file is evidence tooling only; it does not modify candidate code.
#include <cstddef>
#include <iostream>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

#include "gameplay/main_game_session.h"
#include "session_test_helpers.h"

namespace session = dg::gameplay::session;
namespace scoring = dg::gameplay::scoring;
namespace events = dg::gameplay::session::session_events;
using session::MemoryProgressService;
using session::MemoryScriptRunner;
using session::StateIndex;
using namespace dg::test::session_helpers;

namespace {

std::string detail_join(const session::SessionTraceEntry& entry) {
    std::string out = std::to_string(entry.sequence) + "|" + std::to_string(entry.tick) + "|" +
                      entry.action + "|" + entry.state;
    if (!entry.detail.empty()) {
        out += "|" + entry.detail;
    }
    return out;
}

void print_trace(const session::SessionContext& ctx, const std::string& state_filter = {}) {
    int count = 0;
    for (const session::SessionTraceEntry& entry : ctx.trace) {
        if (!state_filter.empty() && entry.state != state_filter) {
            continue;
        }
        std::cout << "TRACE " << detail_join(entry) << "\n";
        ++count;
    }
    std::cout << "TRACE_COUNT state_filter=" << (state_filter.empty() ? "<all>" : state_filter)
              << " count=" << count << " total_trace=" << ctx.trace.size() << "\n";
}

void print_scripts(const session::SessionContext& ctx, const MemoryScriptRunner& scripts) {
    std::cout << "SCRIPTS count=" << scripts.calls().size() << "\n";
    for (std::size_t i = 0; i < scripts.calls().size(); ++i) {
        std::cout << "SCRIPT[" << i << "] id=" << scripts.calls()[i].script
                  << " async=" << (scripts.calls()[i].async ? "true" : "false") << "\n";
    }
    std::cout << "RUNNING_SCRIPTS " << ctx.running_scripts << "\n";
}

void print_presentation(const session::SessionContext& ctx) {
    if (!ctx.presentation) {
        std::cout << "PRESENTATION <none>\n";
        return;
    }
    const auto* memory = dynamic_cast<const session::MemoryPresentationService*>(ctx.presentation.get());
    if (memory == nullptr) {
        std::cout << "PRESENTATION <non-memory>\n";
        return;
    }
    std::cout << "PRESENTATION count=" << memory->events().size() << "\n";
    for (const auto& event : memory->events()) {
        std::cout << "PRESENT[" << event.kind << "] " << event.detail << "\n";
    }
}

void print_navigation(const session::SessionContext& ctx) {
    const auto* nav = dynamic_cast<const session::MemoryMapNavigationService*>(ctx.navigation.get());
    if (nav == nullptr) {
        std::cout << "NAVIGATION <non-memory>\n";
        return;
    }
    std::cout << "NAVIGATION count=" << nav->requests().size() << "\n";
    for (const auto& req : nav->requests()) {
        std::cout << "NAV map=" << req.map_path << " absolute=" << (req.absolute ? "true" : "false")
                  << " options=" << req.options << "\n";
    }
}

void print_search_mode(const session::SessionContext& ctx) {
    const auto* sm = dynamic_cast<const session::MemorySearchModeService*>(ctx.search_mode.get());
    if (sm == nullptr) {
        std::cout << "SEARCH_MODE <non-memory>\n";
        return;
    }
    std::cout << "SEARCH_MODE calls=" << sm->calls().size();
    for (const auto& call : sm->calls()) {
        std::cout << " (" << (call.arg_a ? "true" : "false") << "," << (call.arg_b ? "true" : "false")
                  << ")";
    }
    std::cout << "\n";
}

void scenario_transition_specs() {
    std::cout << "=== transition_specs ===\n";
    const auto& specs = session::transition_specs();
    std::cout << "SPEC_COUNT " << specs.size() << "\n";
    for (const session::TransitionSpec& spec : specs) {
        std::cout << "SPEC " << spec.id << "|" << spec.from << "|" << spec.to << "|"
                  << session::transition_confidence_name(spec.confidence) << "|"
                  << (spec.from_state < StateIndex::Count
                          ? session::state_id(spec.from_state)
                          : std::string("<count>"))
                  << "->"
                  << (spec.to_state < StateIndex::Count
                          ? session::state_id(spec.to_state)
                          : std::string("<count>"))
                  << "\n";
    }
}

void setup_scoring_context(session::SessionContext& ctx) {
    ctx.battle_alcohol_score = 20;
    ctx.overkill_excess = 12;
    ctx.active_fam_rule_id = 1;
    ctx.has_miser_soul = true;
}

void scenario_bust_bartender() {
    std::cout << "=== bust_bartender ===\n";
    Rig rig;
    rig.progress->set_coin(5);
    setup_scoring_context(rig.ctx());
    rig.ctx().player_intoxication = 0;
    rig.ctx().fam_intoxication = 8;
    rig.ctx().player_drink_id = 10;
    rig.ctx().fam_drink_id = 40;
    rig.enter(StateIndex::Cheer);
    const session::SessionContext& ctx = rig.ctx();
    std::cout << "top=" << top_name(rig) << " depth=" << rig.machine.depth()
              << " coin=" << rig.progress->coin() << " fam_won=" << (rig.progress->fam_won() ? "true" : "false")
              << " last_coin_delta=" << ctx.last_coin_delta
              << " last_bust_outcome=" << ctx.last_bust_outcome
              << " last_bust_transition=" << ctx.last_bust_transition << "\n";
    print_scripts(ctx, *rig.scripts);
    print_presentation(ctx);
    // Ordering indices inside the trace for the result phase.
    long idx_event = -1, idx_win_script = -1, idx_victory = -1, idx_add_coin = -1,
         idx_mark_fam = -1, idx_turn_end = -1, idx_enter_choice = -1;
    for (std::size_t i = 0; i < ctx.trace.size(); ++i) {
        const auto& e = ctx.trace[i];
        const long pos = static_cast<long>(i);
        if (e.state == "Cheer" && e.action == "transition" &&
            e.detail.find("BustBartender") != std::string::npos && idx_event < 0) {
            idx_event = pos;
        }
        if (e.state == "BustBartender" && e.action == "script" && e.detail.rfind("CS_EVENT_010_00", 0) == 0) {
            std::cout << "ORDER_INDEX CS_EVENT_010_00_script=" << pos << "\n";
        }
        if (e.state == "BustBartender" && e.action == "script" && e.detail.rfind("CS_Battle_Win", 0) == 0) {
            if (idx_win_script < 0) idx_win_script = pos;
        }
        if (e.state == "BustBartender" && e.action == "victory_coin" && idx_victory < 0) idx_victory = pos;
        if (e.state == "BustBartender" && e.action == "add_coin" && idx_add_coin < 0) idx_add_coin = pos;
        if (e.state == "BustBartender" && e.action == "mark_fam_won" && idx_mark_fam < 0) idx_mark_fam = pos;
        if (e.state == "BustBartender" && e.action == "send_event" && idx_turn_end < 0) idx_turn_end = pos;
        if (e.state == "BustBartender" && e.action == "transition" && idx_enter_choice < 0) idx_enter_choice = pos;
    }
    std::cout << "ORDER_INDEX transition_into=" << idx_event
              << " script_CS_Battle_Win=" << idx_win_script
              << " victory_coin=" << idx_victory
              << " add_coin=" << idx_add_coin
              << " mark_fam_won=" << idx_mark_fam
              << " turn_end=" << idx_turn_end
              << " transition_out=" << idx_enter_choice << "\n";
    print_trace(ctx, "BustBartender");
}

void scenario_bust_both() {
    std::cout << "=== bust_both ===\n";
    Rig rig;
    rig.progress->set_coin(5);
    setup_scoring_context(rig.ctx());
    rig.ctx().player_intoxication = 8;
    rig.ctx().fam_intoxication = 8;
    rig.ctx().player_drink_id = 40;
    rig.ctx().fam_drink_id = 40;
    rig.enter(StateIndex::Cheer);
    const session::SessionContext& ctx = rig.ctx();
    std::cout << "top=" << top_name(rig) << " depth=" << rig.machine.depth()
              << " coin=" << rig.progress->coin() << " fam_won=" << (rig.progress->fam_won() ? "true" : "false")
              << " last_coin_delta=" << ctx.last_coin_delta
              << " last_bust_outcome=" << ctx.last_bust_outcome
              << " last_bust_transition=" << ctx.last_bust_transition << "\n";
    print_scripts(ctx, *rig.scripts);
    print_presentation(ctx);
    int victory_rows = 0, add_coin_rows = 0, draw_script_rows = 0, hide_coin_rows = 0;
    for (const auto& e : ctx.trace) {
        if (e.state == "BustBoth" && e.action == "victory_coin") ++victory_rows;
        if (e.state == "BustBoth" && e.action == "add_coin") ++add_coin_rows;
        if (e.state == "BustBoth" && e.action == "script" &&
            e.detail.find("CS_Battle_Draw") != std::string::npos) {
            ++draw_script_rows;
        }
        if (e.detail.find("HideCoinUI") != std::string::npos) ++hide_coin_rows;
    }
    std::cout << "BUST_BOTH_COUNTS victory_coin=" << victory_rows << " add_coin=" << add_coin_rows
              << " draw_script=" << draw_script_rows << " hide_coin_ui=" << hide_coin_rows << "\n";
    print_trace(ctx, "BustBoth");
}

void scenario_bust_player_lp0() {
    std::cout << "=== bust_player_lp0 ===\n";
    Rig rig;
    rig.progress->set_lp(0);
    rig.enter(StateIndex::BustPlayer);
    const session::SessionContext& ctx = rig.ctx();
    std::cout << "top=" << top_name(rig) << " depth=" << rig.machine.depth()
              << " lp=" << rig.progress->get_lp()
              << " last_bust_transition=" << ctx.last_bust_transition << "\n";
    print_scripts(ctx, *rig.scripts);
    print_presentation(ctx);
    print_trace(ctx, "BustPlayer");
    print_trace(ctx, "GameOver");
}

void scenario_bust_player_lp2_flip_true() {
    std::cout << "=== bust_player_lp2_flip_true ===\n";
    Rig rig;
    rig.progress->set_lp(2);
    rig.enter(StateIndex::BustPlayer);
    const session::SessionContext& ctx = rig.ctx();
    std::cout << "top=" << top_name(rig) << " depth=" << rig.machine.depth()
              << " lp=" << rig.progress->get_lp()
              << " bust_coin_flip_result=" << (ctx.bust_coin_flip_result ? "true" : "false")
              << " last_bust_transition=" << ctx.last_bust_transition << "\n";
    print_scripts(ctx, *rig.scripts);
    print_presentation(ctx);
    print_trace(ctx, "BustPlayer");
}

void scenario_bust_player_lp1_flip_false() {
    std::cout << "=== bust_player_lp1_flip_false ===\n";
    Rig rig;
    rig.progress->set_lp(1);
    rig.ctx().bust_coin_flip_result = false;
    rig.enter(StateIndex::BustPlayer);
    const session::SessionContext& ctx = rig.ctx();
    std::cout << "top=" << top_name(rig) << " depth=" << rig.machine.depth()
              << " lp=" << rig.progress->get_lp()
              << " last_bust_transition=" << ctx.last_bust_transition << "\n";
    print_scripts(ctx, *rig.scripts);
    print_search_mode(ctx);
    print_presentation(ctx);
    print_trace(ctx, "BustPlayer");
}

void scenario_bust_player_lp1_flip_false_over_caller() {
    std::cout << "=== bust_player_lp1_flip_false_over_caller ===\n";
    Rig rig;
    rig.enter(StateIndex::PlayDrinkToBoard);
    rig.progress->set_lp(1);
    rig.ctx().bust_coin_flip_result = false;
    rig.enter(StateIndex::BustPlayer);
    const session::SessionContext& ctx = rig.ctx();
    std::cout << "top=" << top_name(rig) << " depth=" << rig.machine.depth()
              << " last_bust_transition=" << ctx.last_bust_transition << "\n";
    print_search_mode(ctx);
    print_trace(ctx, "BustPlayer");
}

void scenario_bust_player_lp0_deferred_scripts() {
    std::cout << "=== bust_player_lp0_deferred_scripts ===\n";
    Rig rig(session::SessionDependencies{}, false);
    rig.progress->set_lp(0);
    rig.enter(StateIndex::BustPlayer);
    const session::SessionContext& ctx = rig.ctx();
    std::cout << "after_enter top=" << top_name(rig) << " depth=" << rig.machine.depth()
              << " pending_scripts=" << rig.scripts->pending_count()
              << " last_bust_transition=" << ctx.last_bust_transition
              << " transition_seen=" << (has_transition(ctx, "T23") ? "true" : "false")
              << " script_completed_seen="
              << (trace_has(ctx, "script_completed", "BustPlayer", "CS_EVENT_020_00") ? "true" : "false")
              << "\n";
    print_trace(ctx, "BustPlayer");
    rig.session.pump(rig.machine);
    rig.step();
    std::cout << "after_pump top=" << top_name(rig) << " depth=" << rig.machine.depth()
              << " pending_scripts=" << rig.scripts->pending_count()
              << " script_completed_seen="
              << (trace_has(ctx, "script_completed", "BustPlayer", "CS_EVENT_020_00") ? "true" : "false")
              << "\n";
    print_trace(ctx, "BustPlayer");
}

void scenario_game_over_enter_retry() {
    std::cout << "=== game_over_enter_retry ===\n";
    Rig rig;
    rig.progress->set_lp(3);
    rig.progress->set_run_alcohol_consumed(12);
    rig.progress->set_total_xp_and_level(0, 1);
    rig.enter(StateIndex::GameOver);
    const session::SessionContext& ctx = rig.ctx();
    std::cout << "after_enter top=" << top_name(rig) << " depth=" << rig.machine.depth()
              << " xp=" << ctx.last_xp_granted << " total_xp=" << rig.progress->total_xp()
              << " level=" << rig.progress->player_level() << "\n";
    print_scripts(ctx, *rig.scripts);
    print_presentation(ctx);
    print_trace(ctx, "GameOver");
    rig.machine.events().push(events::kGameOverRetry);
    rig.step();
    std::cout << "after_retry top=" << top_name(rig) << " depth=" << rig.machine.depth()
              << " level_exited=" << (ctx.level_exited ? "true" : "false")
              << " lp=" << rig.progress->get_lp() << " coin=" << rig.progress->coin()
              << " start_new_game=" << (rig.progress->b_start_new_game() ? "true" : "false")
              << " reset_count=" << rig.progress->reset_count()
              << " save_count=" << rig.progress->save_count() << "\n";
    print_navigation(ctx);
    print_trace(ctx, "GameOver");
}

void scenario_game_over_enter_title() {
    std::cout << "=== game_over_enter_title ===\n";
    Rig rig;
    rig.progress->set_lp(3);
    rig.enter(StateIndex::GameOver);
    rig.machine.events().push(events::kGameOverTitle);
    rig.step();
    const session::SessionContext& ctx = rig.ctx();
    std::cout << "top=" << top_name(rig) << " depth=" << rig.machine.depth()
              << " level_exited=" << (ctx.level_exited ? "true" : "false") << "\n";
    print_navigation(ctx);
    print_trace(ctx, "GameOver");
}

void scenario_game_over_challenge_retry() {
    std::cout << "=== game_over_challenge_retry ===\n";
    Rig rig;
    rig.ctx().challenge_choice_only = true;
    rig.progress->set_lp(3);
    rig.enter(StateIndex::GameOver);
    rig.machine.events().push(events::kGameOverRetry);
    rig.step();
    const session::SessionContext& ctx = rig.ctx();
    std::cout << "top=" << top_name(rig) << " depth=" << rig.machine.depth()
              << " start_new_game=" << (rig.progress->b_start_new_game() ? "true" : "false") << "\n";
    print_navigation(ctx);
    print_trace(ctx, "GameOver");
}

void scenario_ending_enter_hook() {
    std::cout << "=== ending_enter_hook_1 ===\n";
    Rig rig;
    rig.session.enter_ending(rig.machine, 1);
    rig.step();
    const session::SessionContext& ctx = rig.ctx();
    std::cout << "top=" << top_name(rig) << " depth=" << rig.machine.depth()
              << " last_ending_id=" << ctx.last_ending_id << " achieved_endings=";
    for (int id : rig.progress->achieved_endings()) {
        std::cout << id << ",";
    }
    std::cout << "\n";
    print_scripts(ctx, *rig.scripts);
    print_presentation(ctx);
    print_trace(ctx, "Ending_01");
    print_trace(ctx, "GameOver");
}

}  // namespace

int main() {
    scenario_transition_specs();
    scenario_bust_bartender();
    scenario_bust_both();
    scenario_bust_player_lp0();
    scenario_bust_player_lp2_flip_true();
    scenario_bust_player_lp1_flip_false();
    scenario_bust_player_lp1_flip_false_over_caller();
    scenario_bust_player_lp0_deferred_scripts();
    scenario_game_over_enter_retry();
    scenario_game_over_enter_title();
    scenario_game_over_challenge_retry();
    scenario_ending_enter_hook();
    return 0;
}
