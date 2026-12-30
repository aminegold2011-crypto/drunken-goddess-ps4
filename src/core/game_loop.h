// Drunken Goddess Reflux PS4 port - fixed/variable step host loop and
// deterministic headless tick driver.
#pragma once

#include <cstdint>

#include "core/state_machine.h"

namespace dg::core {

enum class StepMode : std::uint8_t {
    Variable = 0, // one tick per advance(), dt = clamp(real_dt, 0, max_frame_dt)
    Fixed = 1,    // fixed_dt accumulator; 0..max_fixed_steps_per_frame ticks per advance()
};

struct LoopConfig {
    StepMode mode = StepMode::Fixed;
    double fixed_dt = 1.0 / 60.0;            // simulation step (seconds), must be > 0
    std::uint32_t max_fixed_steps_per_frame = 8; // spiral-of-death guard
    double max_frame_dt = 0.25;              // real dt clamp (seconds); 0 disables ticks
    bool stop_on_empty_stack = true;         // stop ticking when the state stack empties
};

struct AdvanceResult {
    std::uint32_t ticks_run = 0;         // simulation ticks executed this advance()
    std::uint32_t dropped_steps = 0;     // whole fixed steps discarded by the max-steps clamp
    bool rendered = false;               // machine.render() drew a non-empty stack
    double interpolation_alpha = 1.0;    // [0,1] alpha passed to render()
    double simulated_time = 0.0;         // total simulated seconds after this advance()
};

struct LoopStats {
    std::uint64_t frames = 0;         // advance() calls (or headless tick calls)
    std::uint64_t ticks = 0;          // simulation ticks executed
    std::uint64_t renders = 0;        // render() calls issued by the loop
    std::uint64_t dropped_steps = 0;  // cumulative whole fixed steps discarded
    double real_time = 0.0;           // total unclamped real dt fed to advance()
    double simulated_time = 0.0;      // total simulated dt ticked
    double clamped_time = 0.0;        // real time discarded by max_frame_dt
};

// Drives a StateMachine. In Fixed mode, advance(real_dt) accumulates time and
// runs 0..N fixed ticks per frame, then renders once with interpolation alpha.
// Headless helpers (run_fixed_ticks / run_variable_ticks) run exactly N ticks
// with no wall-clock dependency for deterministic tests and offline tools.
class GameLoop {
public:
    explicit GameLoop(StateMachine& machine, LoopConfig config = {});

    AdvanceResult advance(double real_dt);

    // Runs up to `count` ticks of config().fixed_dt, stopping early when
    // should_stop() becomes true. Renders each tick with alpha = 1.0.
    // Returns the number of ticks actually run.
    std::uint64_t run_fixed_ticks(std::uint64_t count);

    // Runs up to `count` ticks with dt = clamp(dt, 0, max_frame_dt), stopping
    // early when should_stop() becomes true. Renders each tick with alpha = 1.0.
    std::uint64_t run_variable_ticks(std::uint64_t count, double dt);

    bool should_stop() const;
    double interpolation_alpha() const;

    StateMachine& machine() { return machine_; }
    const StateMachine& machine() const { return machine_; }
    const LoopConfig& config() const { return config_; }
    const LoopStats& stats() const { return stats_; }
    double accumulator() const { return accumulator_; }

private:
    StateMachine& machine_;
    LoopConfig config_;
    LoopStats stats_;
    double accumulator_ = 0.0;
};

} // namespace dg::core
