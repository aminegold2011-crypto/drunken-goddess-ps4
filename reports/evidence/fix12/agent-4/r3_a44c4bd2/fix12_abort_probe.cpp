// fix12 helper agent-4: independent abort/failed routing probe.
// Original Kismet (agent-28 StateProbe, reports/evidence/fix12/agent-28/):
//   GA_MainGameState_BustBoth   OnAborted @532 -> @551 -> K2_EndAbility @10,
//                               OnFailed  @508 -> @527 -> K2_EndAbility @10
//   GA_MainGameState_BustBartender OnAborted @4259 / OnFailed @4239 are
//                               store+PopExecutionFlow stubs.
// Neither runs decoded script commands, awards coins, hides UI or transitions.
// This probe observes the candidate's actual behavior when the pending async
// result script is aborted.
#include <cstdint>
#include <iostream>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

#include "core/state_machine.h"
#include "gameplay/bar_rules.h"
#include "gameplay/main_game_session.h"

using namespace dg::gameplay::session;

namespace {

ProgressSnapshot make_snapshot() {
    ProgressSnapshot snap;
    snap.coin = 5;
    snap.lp = 3;
    snap.initial_lp = 3;
    snap.total_xp = 0;
    snap.player_level = 1;
    snap.run_alcohol_consumed = 0;
    snap.fam_won = false;
    return snap;
}

void dump_trace(const SessionContext& ctx) {
    for (const SessionTraceEntry& e : ctx.trace) {
        if (e.action == "script" || e.action == "script_aborted" ||
            e.action == "script_abort_handler" || e.action == "script_completed" ||
            e.action == "script_command" || e.action == "victory_coin" ||
            e.action == "add_coin" || e.action == "restart_main_game" ||
            e.action == "start_game_phase" || e.action == "transition" ||
            e.action == "wait_delay" || e.action == "coin_ui" ||
            e.action == "send_event" || e.action == "enter") {
            std::cout << "    trace " << e.action << " | state=" << e.state
                      << " | tick=" << e.tick << " | " << e.detail << "\n";
        }
    }
}

struct Rig {
    std::shared_ptr<MemoryScriptRunner> scripts;
    std::shared_ptr<MemoryProgressService> progress;
    std::shared_ptr<MemoryPresentationService> presentation;
    std::shared_ptr<MemorySearchModeService> search_mode;
    std::shared_ptr<MemoryMapNavigationService> navigation;
    std::shared_ptr<MemoryGameMenuService> game_menu;
    dg::core::StateMachine machine;
    MainGameSession session;

    Rig()
        : scripts(std::make_shared<MemoryScriptRunner>(false)),
          progress(std::make_shared<MemoryProgressService>(make_snapshot())),
          presentation(std::make_shared<MemoryPresentationService>()),
          search_mode(std::make_shared<MemorySearchModeService>()),
          navigation(std::make_shared<MemoryMapNavigationService>()),
          game_menu(std::make_shared<MemoryGameMenuService>()),
          machine(),
          session(make_deps()) {}

    SessionDependencies make_deps() {
        SessionDependencies deps;
        deps.scripts = scripts;
        deps.progress = progress;
        deps.presentation = presentation;
        deps.search_mode = search_mode;
        deps.navigation = navigation;
        deps.game_menu = game_menu;
        return deps;
    }

    SessionContext& ctx() { return *session.context(); }

    void step(int n = 1) {
        for (int i = 0; i < n; ++i) machine.step(1.0 / 60.0);
    }
};

void run_bustboth_abort() {
    Rig rig;
    rig.ctx().player_intoxication = 8;
    rig.ctx().fam_intoxication = 8;
    rig.ctx().player_drink_id = 40;
    rig.ctx().fam_drink_id = 40;
    rig.session.enter_state(rig.machine, StateIndex::BustBoth);
    rig.step();
    std::cout << "CASE BustBoth: state_after_enter="
              << std::string(rig.machine.top_name())
              << " pending=" << (rig.scripts->has_pending() ? 1 : 0)
              << " coin_before_abort=" << rig.progress->coin() << "\n";
    rig.scripts->abort_pending();
    rig.step(3);
    std::cout << "  after abort: state=" << std::string(rig.machine.top_name())
              << " coin=" << rig.progress->coin()
              << " last_bust_transition=" << rig.ctx().last_bust_transition << "\n";
    dump_trace(rig.ctx());
}

void run_bustbartender_abort() {
    Rig rig;
    rig.ctx().overkill_excess = 0;
    rig.session.enter_state(rig.machine, StateIndex::BustBartender);
    rig.step();
    std::cout << "CASE BustBartender: state_after_enter="
              << std::string(rig.machine.top_name())
              << " pending=" << (rig.scripts->has_pending() ? 1 : 0)
              << " coin_before_abort=" << rig.progress->coin() << "\n";
    rig.scripts->abort_pending();
    rig.step(2);
    std::cout << "  after abort: state=" << std::string(rig.machine.top_name())
              << " coin=" << rig.progress->coin()
              << " last_bust_transition=" << rig.ctx().last_bust_transition << "\n";
    dump_trace(rig.ctx());
}

}  // namespace

int main() {
    run_bustboth_abort();
    run_bustbartender_abort();
    return 0;
}
