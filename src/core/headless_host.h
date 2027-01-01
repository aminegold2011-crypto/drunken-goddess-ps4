// Drunken Goddess Reflux PS4 port - deterministic headless host loop.
//
// Builds the placeholder Boot -> Title -> Gameplay (+ Pause overlay) sequence,
// feeds a scripted event timeline, and runs a fixed number of ticks without
// wall-clock dependencies. Used by unit tests, CI and `dg_headless_loop`.
#pragma once

#include <cstdint>
#include <functional>
#include <string>
#include <vector>

#include "core/event.h"
#include "core/game_loop.h"
#include "core/placeholder_states.h"

namespace dg::core {

struct ScriptedEvent {
    std::uint64_t tick = 1; // 1-based tick whose event phase receives this event
    Event event;

    static ScriptedEvent at(std::uint64_t tick_index, EventType type) {
        ScriptedEvent scripted;
        scripted.tick = tick_index;
        scripted.event.type = type;
        return scripted;
    }
};

// First-time placeholder lifecycle transitions reported to HeadlessObserver.
// BootEntered maps to package_ready, TitleEntered to title_ready and
// GameplayEntered to interactive_ready in the host app's telemetry hook.
enum class HeadlessLifecycleEvent : std::uint8_t {
    BootEntered = 0,
    TitleEntered,
    GameplayEntered,
};

// Optional host-side instrumentation callbacks (task s13 telemetry). Invoked
// synchronously inside HeadlessHost::run(); each lifecycle event fires once.
struct HeadlessObserver {
    std::function<void(HeadlessLifecycleEvent)> on_lifecycle;
    std::function<void(double tick_dt_seconds)> on_frame; // one call per tick run
};

struct HeadlessOptions {
    std::uint64_t ticks = 120;         // tick budget (stops earlier on quit/empty stack)
    double fixed_dt = 1.0 / 60.0;      // tick dt (fixed-step size or variable dt)
    StepMode mode = StepMode::Fixed;
    bool use_default_script = true;    // include default_placeholder_script()
    std::vector<ScriptedEvent> scripted_events; // appended, stable-sorted by tick
    placeholder::PlaceholderConfig placeholder;
    HeadlessObserver observer;
};

struct HeadlessResult {
    std::uint64_t ticks_run = 0;
    std::uint64_t tick_budget = 0;
    double simulated_time = 0.0;
    bool quit_requested = false;
    bool stack_empty = false;
    bool stopped_early = false; // quit or empty stack before the tick budget
    std::uint64_t events_dispatched = 0;
    std::vector<std::string> final_stack;
    std::vector<placeholder::StateTraceEntry> trace;
    placeholder::PlaceholderConfig placeholder_config;
    double placeholder_score = 0.0;
    std::uint64_t gameplay_ticks = 0;
    LoopStats loop_stats;
    StateMachineStats machine_stats;
};

// Default scripted input timeline (assumes 60 Hz fixed_dt and 0.25 s boot):
//   tick  30: confirm  -> Title replaced by Gameplay
//   tick  60: pause    -> Pause pushed over Gameplay
//   tick  70: confirm  -> Pause popped, Gameplay resumed
//   tick  90: cancel   -> Gameplay popped, Title resumed
//   tick 120: app quit -> stack cleared, loop stops
std::vector<ScriptedEvent> default_placeholder_script();

class HeadlessHost {
public:
    explicit HeadlessHost(HeadlessOptions options = {});
    HeadlessResult run();
    const HeadlessOptions& options() const { return options_; }

private:
    HeadlessOptions options_;
};

} // namespace dg::core
