#include "core/headless_host.h"

#include <algorithm>
#include <memory>
#include <utility>

namespace dg::core {

std::vector<ScriptedEvent> default_placeholder_script() {
    return {
        ScriptedEvent::at(30, event_type::kMenuConfirm),
        ScriptedEvent::at(60, event_type::kMenuPause),
        ScriptedEvent::at(70, event_type::kMenuConfirm),
        ScriptedEvent::at(90, event_type::kMenuCancel),
        ScriptedEvent::at(120, event_type::kAppQuit),
    };
}

HeadlessHost::HeadlessHost(HeadlessOptions options) : options_(std::move(options)) {}

HeadlessResult HeadlessHost::run() {
    HeadlessOptions options = options_;
    if (!(options.fixed_dt > 0.0)) {
        options.fixed_dt = 1.0 / 60.0;
    }

    auto ctx = std::make_shared<placeholder::PlaceholderContext>();
    ctx->config = options.placeholder;

    StateMachineConfig machine_config;
    StateMachine machine(machine_config);

    LoopConfig loop_config;
    loop_config.mode = options.mode;
    loop_config.fixed_dt = options.fixed_dt;
    loop_config.max_fixed_steps_per_frame = 8;
    loop_config.max_frame_dt = 0.25;
    loop_config.stop_on_empty_stack = true;
    GameLoop loop(machine, loop_config);

    std::vector<ScriptedEvent> script;
    if (options.use_default_script) {
        script = default_placeholder_script();
    }
    script.insert(script.end(), options.scripted_events.begin(), options.scripted_events.end());
    std::stable_sort(script.begin(), script.end(),
                     [](const ScriptedEvent& a, const ScriptedEvent& b) {
                         return a.tick < b.tick;
                     });

    placeholder::install_placeholder_boot(machine, ctx);

    std::size_t next_event = 0;
    for (std::uint64_t i = 0; i < options.ticks; ++i) {
        if (loop.should_stop()) {
            break;
        }
        const std::uint64_t upcoming_tick = machine.tick_index() + 1;
        while (next_event < script.size() && script[next_event].tick <= upcoming_tick) {
            machine.events().push(script[next_event].event);
            ++next_event;
        }

        std::uint64_t ran = 0;
        if (options.mode == StepMode::Variable) {
            ran = loop.run_variable_ticks(1, options.fixed_dt);
        } else {
            ran = loop.run_fixed_ticks(1);
        }
        if (ran == 0) {
            break;
        }
    }

    HeadlessResult result;
    result.ticks_run = machine.tick_index();
    result.tick_budget = options.ticks;
    result.simulated_time = machine.elapsed();
    result.quit_requested = machine.quit_requested();
    result.stack_empty = machine.empty();
    result.stopped_early =
        result.ticks_run < options.ticks && (result.quit_requested || result.stack_empty);
    result.events_dispatched = machine.stats().events_dispatched;
    result.final_stack = machine.stack_names();
    result.trace = ctx->trace;
    result.placeholder_config = ctx->config;
    result.placeholder_score = ctx->placeholder_score;
    result.gameplay_ticks = ctx->gameplay_ticks;
    result.loop_stats = loop.stats();
    result.machine_stats = machine.stats();
    return result;
}

} // namespace dg::core
