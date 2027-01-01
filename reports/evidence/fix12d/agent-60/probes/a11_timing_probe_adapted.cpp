// fix12 helper agent-11: independent timeline probe for decoded
// CS_Battle_GameOver effects on the state-machine clock (F7 cross-review
// residuals: WB_Ending persistence across Wait(2.0)+WaitNext, SetBGMVolume(0.3)
// capture, Ending_02 suppression, GameOver-state reuse).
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

void print_ending_ids(const MemoryProgressService& progress, const char* label,
                      std::FILE* out) {
    std::fprintf(out, "%s achieved=[", label);
    bool first = true;
    for (int id : progress.achieved_endings()) {
        if (!first) {
            std::fprintf(out, ",");
        }
        first = false;
        std::fprintf(out, "%d", id);
    }
    std::fprintf(out, "]\n");
}

void run_scenario(std::FILE* out, const char* name,
                  const std::shared_ptr<const story::ScriptLibrary>& library,
                  int ending_id) {
    auto runner = std::make_shared<StoryScriptRunner>(library);
    auto progress = std::make_shared<MemoryProgressService>();
    auto presentation = std::make_shared<MemoryPresentationService>();
    dg::core::StateMachine machine;
    SessionDependencies deps;
    deps.scripts = runner;
    deps.progress = progress;
    deps.presentation = presentation;
    MainGameSession session(deps);

    if (ending_id >= 0) {
        // fix12d: legacy enter_ending hook removed; push the matching state.
        const StateIndex index = ending_id == 1 ? StateIndex::Ending_01
                               : ending_id == 2 ? StateIndex::Ending_02
                                                : StateIndex::Ending;
        session.enter_state(machine, index);
    } else {
        session.enter_state(machine, StateIndex::GameOver);
    }

    std::size_t printed_events = 0;
    std::size_t printed_achieved = 0;
    bool printed_state = false;
    std::fprintf(out, "=== %s ===\n", name);
    for (int tick = 1; tick <= 132; ++tick) {
        machine.step(1.0 / 60.0);
        const auto& events = presentation->events();
        for (std::size_t i = printed_events; i < events.size(); ++i) {
            std::fprintf(out, "  tick=%d presentation %s | %s\n", tick,
                         events[i].kind.c_str(), events[i].detail.c_str());
        }
        if (events.size() != printed_events) {
            printed_events = events.size();
        }
        const auto& achieved = progress->achieved_endings();
        if (achieved.size() != printed_achieved) {
            std::string label = "  tick=" + std::to_string(tick);
            print_ending_ids(*progress, label.c_str(), out);
            printed_achieved = achieved.size();
        }
        if (!printed_state) {
            const std::string top_name(machine.top_name());
            std::fprintf(out, "  tick=%d top=%s depth=%zu active=%s\n", tick,
                         top_name.c_str(), machine.depth(),
                         state_id(session.context()->active_state));
            printed_state = true;
        }
    }
    const std::string final_top(machine.top_name());
    std::fprintf(out, "  final tick=132 top=%s depth=%zu\n", final_top.c_str(),
                 machine.depth());
    std::fprintf(out, "  final presentation events=%zu script_calls=%zu "
                     "executions=%zu\n",
                 presentation->events().size(), runner->calls().size(),
                 runner->executions().size());
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 2) {
        std::fprintf(stderr, "usage: ending_timing_probe <story_bundle.json>\n");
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
    run_scenario(stdout, "Ending_01 (StoryScriptRunner)", library, 1);
    run_scenario(stdout, "Ending_02 (StoryScriptRunner)", library, 2);
    run_scenario(stdout, "GameOver state (StoryScriptRunner)", library, -1);
    return 0;
}
