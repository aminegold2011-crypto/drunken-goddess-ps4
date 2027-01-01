// fix12 helper agent-41: independent probe for the decoded Ending_02 script
// CS_EVENT_100_00 (Wait 1.5 + 1.5 + 0.3, 4 dialogues, nested CS_Comic_Exit
// dialogue + Wait 1.35, AchieveEnding(2), ShowEnding(END_010), FadeIn 0.5,
// SetBGMVolume 0.3, Wait 2.0, WaitNext, HideEnding) on the state-machine clock.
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

double payload_number(const dg::story::OutputEvent& event, const char* key,
                      double fallback) {
    const dg::story::Json* value = event.payload.find(key);
    return value != nullptr && value->is_number() ? value->as_double() : fallback;
}

}  // namespace

int main(int argc, char** argv) {
    if (argc < 2) {
        std::fprintf(stderr, "usage: event100_probe <story_bundle.json>\n");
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
    auto runner = std::make_shared<StoryScriptRunner>(library);
    auto progress = std::make_shared<MemoryProgressService>();
    auto presentation = std::make_shared<MemoryPresentationService>();
    dg::core::StateMachine machine;
    SessionDependencies deps;
    deps.scripts = runner;
    deps.progress = progress;
    deps.presentation = presentation;
    MainGameSession session(deps);

    session.enter_state(machine, StateIndex::Ending_02);
    machine.step(1.0 / 60.0);

    // Tick 2: run the decoded Ending_02 script through the session context.
    session.context()->run_script("CS_EVENT_100_00", false);
    const ScriptExecution* execution = runner->last_execution("CS_EVENT_100_00");
    std::printf("=== CS_EVENT_100_00 execution ===\n");
    if (execution != nullptr) {
        std::printf("finished=%d faulted=%d steps=%d timer_steps=%d advances=%d events=%zu\n",
                    execution->finished ? 1 : 0, execution->faulted ? 1 : 0,
                    execution->steps, execution->timer_steps, execution->advances,
                    execution->events.size());
        for (std::size_t i = 0; i < execution->events.size(); ++i) {
            const dg::story::OutputEvent& ev = execution->events[i];
            std::printf("  ev[%02zu] kind=%s", i, ev.kind.c_str());
            if (ev.kind == "wait" || ev.kind == "wait_script_time" ||
                ev.kind == "wait_movie_time") {
                std::printf(" seconds=%.6f", payload_number(ev, "seconds", -1.0));
            } else if (ev.kind == "dialogue") {
                const dg::story::Json* auto_flag = ev.payload.find("auto");
                std::printf(" auto=%d",
                            auto_flag != nullptr && auto_flag->is_bool() &&
                                    auto_flag->as_bool()
                                ? 1
                                : 0);
            } else if (ev.kind == "fade_in" || ev.kind == "fade_out") {
                std::printf(" duration=%.6f",
                            payload_number(ev, "duration", -1.0));
            } else if (ev.kind == "set_bgm_volume") {
                const dg::story::Json* volume = ev.payload.find("volume");
                std::printf(" has_volume=%d volume=%.6f duration=%.6f",
                            volume != nullptr && volume->is_number() ? 1 : 0,
                            volume != nullptr && volume->is_number()
                                ? volume->as_double()
                                : -1.0,
                            payload_number(ev, "duration", -1.0));
            } else if (ev.kind == "achieve_ending") {
                std::printf(" ending_id=%.0f",
                            payload_number(ev, "ending_id", -1.0));
            }
            std::printf("\n");
        }
    } else {
        std::printf("no execution recorded\n");
    }

    std::size_t printed_events = 0;
    std::printf("=== tick timeline (tick 2 = script start) ===\n");
    for (int tick = 2; tick <= 500; ++tick) {
        if (tick > 2) {
            machine.step(1.0 / 60.0);
        }
        const auto& events = presentation->events();
        for (std::size_t i = printed_events; i < events.size(); ++i) {
            std::printf("  tick=%d presentation %s | %s\n", tick,
                        events[i].kind.c_str(), events[i].detail.c_str());
        }
        printed_events = events.size();
    }
    std::printf("final achieved=[");
    bool first = true;
    for (int id : progress->achieved_endings()) {
        std::printf("%s%d", first ? "" : ",", id);
        first = false;
    }
    std::printf("] top=%s\n", std::string(machine.top_name()).c_str());
    return 0;
}
