// fix12d helper agent-50: independent probe for F7 decoded ending timeline vs
// WB_GameOver On Retry / On Title navigation. After pressing Retry/Title in
// Ending_01/Ending_02/GameOver the state machine clears and the level is
// exited; a pending decoded HideEnding (Wait(2.0)+WaitNext, due ~2.1 s) must
// not fire later in the next run that reuses the same MainGameSession context.
#include <cstddef>
#include <cstdio>
#include <memory>
#include <string>

#include "dg/story/script.hpp"
#include "gameplay/main_game_session.h"
#include "gameplay/story_script_runner.h"

namespace story = dg::story;
using namespace dg::gameplay::session;

namespace {

void run_scenario(std::FILE* out, const char* name,
                  const std::shared_ptr<const story::ScriptLibrary>& library,
                  int ending_id, dg::core::EventType nav_event) {
    auto runner = std::make_shared<StoryScriptRunner>(library);
    auto progress = std::make_shared<MemoryProgressService>();
    auto presentation = std::make_shared<MemoryPresentationService>();
    auto navigation = std::make_shared<MemoryMapNavigationService>();
    dg::core::StateMachine machine;
    SessionDependencies deps;
    deps.scripts = runner;
    deps.progress = progress;
    deps.presentation = presentation;
    deps.navigation = navigation;
    MainGameSession session(deps);
    if (ending_id >= 0) {
        session.enter_ending(machine, ending_id);
    } else {
        session.enter_state(machine, StateIndex::GameOver);
    }
    std::fprintf(out, "=== %s ===\n", name);
    std::size_t printed = 0;
    for (int tick = 1; tick <= 2; ++tick) {
        machine.step(1.0 / 60.0);
        const auto& events = presentation->events();
        for (std::size_t i = printed; i < events.size(); ++i) {
            std::fprintf(out, "  tick=%d presentation %s | %s\n", tick,
                         events[i].kind.c_str(), events[i].detail.c_str());
        }
        printed = events.size();
    }
    const std::size_t before_nav = printed;
    (void)machine.events().push(nav_event);
    machine.step(1.0 / 60.0);
    std::fprintf(out, "  tick=3 after %s: depth=%zu level_exited=%d "
                     "navigation_requests=%zu reset_count=%d save_count=%d lp=%d "
                     "b_start_new_game=%d fam_won=%d\n",
                 nav_event == session_events::kGameOverRetry ? "Retry" : "Title",
                 machine.depth(), static_cast<int>(session.context()->level_exited),
                 navigation->requests().size(), progress->reset_count(),
                 progress->save_count(), progress->get_lp(),
                 static_cast<int>(progress->b_start_new_game()),
                 static_cast<int>(progress->fam_won()));
    // Next run reuses the same MainGameSession/SessionContext (the host
    // re-enters a gameplay state after the navigation request).
    session.enter_state(machine, StateIndex::Start);
    const std::size_t before_next = presentation->events().size();
    for (int tick = 4; tick <= 164; ++tick) {
        machine.step(1.0 / 60.0);
    }
    const auto& events = presentation->events();
    int stale_hide_wb_ending = 0;
    for (std::size_t i = before_nav; i < events.size(); ++i) {
        if (events[i].kind == "hide_widget" && events[i].detail == "WB_Ending") {
            ++stale_hide_wb_ending;
        }
    }
    std::fprintf(out, "  next run ticks 4..164: top=%s depth=%zu presentation_events_after_retry=%zu "
                     "hide_widget_WB_Ending_after_nav=%d (pre_next=%zu)\n",
                 std::string(machine.top_name()).c_str(), machine.depth(),
                 events.size() - before_nav, stale_hide_wb_ending, before_next);
    for (std::size_t i = before_nav; i < events.size(); ++i) {
        std::fprintf(out, "    after-nav presentation %s | %s\n",
                     events[i].kind.c_str(), events[i].detail.c_str());
    }
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 2) {
        std::fprintf(stderr, "usage: retry_stale_effect_probe <story_bundle.json>\n");
        return 2;
    }
    dg::save::Result<story::ScriptLibrary> loaded =
        story::ScriptLibrary::load_from_file(argv[1]);
    if (!loaded.ok()) {
        std::fprintf(stderr, "failed to load story bundle: %s\n",
                     loaded.error().message.c_str());
        return 1;
    }
    auto library = std::make_shared<const story::ScriptLibrary>(loaded.take());
    run_scenario(stdout, "Ending_01 Retry", library, 1, session_events::kGameOverRetry);
    run_scenario(stdout, "Ending_01 Title", library, 1, session_events::kGameOverTitle);
    run_scenario(stdout, "Ending_02 Retry", library, 2, session_events::kGameOverRetry);
    run_scenario(stdout, "GameOver Retry", library, -1, session_events::kGameOverRetry);
    run_scenario(stdout, "GameOver Title", library, -1, session_events::kGameOverTitle);
    return 0;
}
