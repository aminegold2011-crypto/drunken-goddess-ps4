#include "core/game_loop.h"

#include <algorithm>
#include <cmath>

namespace dg::core {

namespace {
// Tolerance so that exact-boundary frame deltas (e.g. 60 frames of 1/60 s)
// never lose or gain a tick to binary floating-point rounding.
constexpr double kAccumulatorEpsilon = 1e-9;

double clamp_frame_dt(double real_dt, double max_frame_dt, double& clamped_time) {
    if (!(real_dt > 0.0)) {
        return 0.0;
    }
    if (real_dt > max_frame_dt) {
        clamped_time += real_dt - max_frame_dt;
        return max_frame_dt;
    }
    return real_dt;
}
} // namespace

GameLoop::GameLoop(StateMachine& machine, LoopConfig config)
    : machine_(machine), config_(config) {
    if (!(config_.fixed_dt > 0.0)) {
        config_.fixed_dt = 1.0 / 60.0;
    }
    if (config_.max_fixed_steps_per_frame < 1) {
        config_.max_fixed_steps_per_frame = 1;
    }
    if (!(config_.max_frame_dt >= 0.0)) {
        config_.max_frame_dt = 0.25;
    }
}

bool GameLoop::should_stop() const {
    // A pending push counts as non-empty so an initial deferred push still
    // gets to enter the stack on the first tick.
    const bool empty_and_settled = machine_.empty() && !machine_.has_pending_transitions();
    return machine_.quit_requested() || (config_.stop_on_empty_stack && empty_and_settled);
}

double GameLoop::interpolation_alpha() const {
    if (config_.mode == StepMode::Variable) {
        return 1.0;
    }
    return std::clamp(accumulator_ / config_.fixed_dt, 0.0, 1.0);
}

AdvanceResult GameLoop::advance(double real_dt) {
    AdvanceResult result;
    ++stats_.frames;
    if (!(real_dt > 0.0)) {
        real_dt = 0.0;
    }
    stats_.real_time += real_dt;

    if (should_stop()) {
        result.interpolation_alpha = interpolation_alpha();
        result.simulated_time = stats_.simulated_time;
        return result;
    }

    if (config_.mode == StepMode::Variable) {
        const double dt = clamp_frame_dt(real_dt, config_.max_frame_dt, stats_.clamped_time);
        machine_.step(dt);
        ++stats_.ticks;
        stats_.simulated_time += dt;
        result.ticks_run = 1;
        result.interpolation_alpha = 1.0;
        result.rendered = machine_.render(1.0);
        ++stats_.renders;
        result.simulated_time = stats_.simulated_time;
        return result;
    }

    // Fixed-step accumulator.
    accumulator_ += clamp_frame_dt(real_dt, config_.max_frame_dt, stats_.clamped_time);

    std::uint32_t steps = 0;
    while (accumulator_ + kAccumulatorEpsilon >= config_.fixed_dt &&
           steps < config_.max_fixed_steps_per_frame) {
        if (should_stop()) {
            break;
        }
        accumulator_ -= config_.fixed_dt;
        if (accumulator_ < 0.0) {
            accumulator_ = 0.0;
        }
        machine_.step(config_.fixed_dt);
        ++steps;
        ++stats_.ticks;
        stats_.simulated_time += config_.fixed_dt;
        if (should_stop()) {
            break;
        }
    }

    std::uint32_t dropped = 0;
    if (should_stop()) {
        accumulator_ = 0.0; // stopping: discard backlog
    } else if (accumulator_ + kAccumulatorEpsilon >= config_.fixed_dt) {
        // Per-frame step cap reached: drop whole unserved steps to keep latency
        // bounded instead of building an ever-growing spiral-of-death backlog.
        const double whole = std::floor((accumulator_ + kAccumulatorEpsilon) / config_.fixed_dt);
        if (whole >= 1.0) {
            dropped = static_cast<std::uint32_t>(whole);
            accumulator_ -= static_cast<double>(dropped) * config_.fixed_dt;
            if (accumulator_ < 0.0) {
                accumulator_ = 0.0;
            }
            stats_.dropped_steps += dropped;
        }
    }

    result.ticks_run = steps;
    result.dropped_steps = dropped;
    result.interpolation_alpha = interpolation_alpha();
    result.rendered = machine_.render(result.interpolation_alpha);
    ++stats_.renders;
    result.simulated_time = stats_.simulated_time;
    return result;
}

std::uint64_t GameLoop::run_fixed_ticks(std::uint64_t count) {
    std::uint64_t ran = 0;
    for (; ran < count; ++ran) {
        if (should_stop()) {
            break;
        }
        machine_.step(config_.fixed_dt);
        ++stats_.frames;
        ++stats_.ticks;
        stats_.real_time += config_.fixed_dt;
        stats_.simulated_time += config_.fixed_dt;
        machine_.render(1.0);
        ++stats_.renders;
    }
    return ran;
}

std::uint64_t GameLoop::run_variable_ticks(std::uint64_t count, double dt) {
    std::uint64_t ran = 0;
    const double clamped = clamp_frame_dt(dt, config_.max_frame_dt, stats_.clamped_time);
    for (; ran < count; ++ran) {
        if (should_stop()) {
            break;
        }
        machine_.step(clamped);
        ++stats_.frames;
        ++stats_.ticks;
        stats_.real_time += clamped;
        stats_.simulated_time += clamped;
        machine_.render(1.0);
        ++stats_.renders;
    }
    return ran;
}

} // namespace dg::core
