// Drunken Goddess Reflux PS4 port - minimal placeholder state sequence
// boot -> title -> gameplay (+ pause overlay).
//
// These states exist so the d08 loop can be exercised end-to-end before the
// reconstructed real states (b05/b15) exist. Replace the factories below with
// real state implementations; the StateMachine/GameLoop contract is unchanged.
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

#include "core/state_machine.h"

namespace dg::core::placeholder {

inline constexpr std::string_view kBootStateName = "boot";
inline constexpr std::string_view kTitleStateName = "title";
inline constexpr std::string_view kGameplayStateName = "gameplay";
inline constexpr std::string_view kPauseStateName = "pause";

struct PlaceholderConfig {
    // Boot automatically replaces itself with Title once this much simulated
    // time has elapsed.
    double boot_duration_seconds = 0.25;
    // Placeholder Gameplay score gained per update tick (proves fixed-step timing).
    double score_per_tick = 1.0;
};

// Lifecycle trace entry recorded by placeholder states (deterministic; tests
// and the headless CLI use it to verify transition ordering).
struct StateTraceEntry {
    std::uint64_t tick = 0;
    std::string action; // "enter", "exit", "pause", "resume"
    std::string state;
};

struct PlaceholderContext {
    PlaceholderConfig config;
    std::vector<StateTraceEntry> trace;
    std::uint64_t gameplay_ticks = 0;
    double placeholder_score = 0.0;

    void record(std::string_view action, std::string_view state, std::uint64_t tick) {
        trace.push_back(StateTraceEntry{tick, std::string(action), std::string(state)});
    }
};

// Factories: each returns a fresh state bound to the shared placeholder context.
std::unique_ptr<State> make_boot_state(std::shared_ptr<PlaceholderContext> ctx);
std::unique_ptr<State> make_title_state(std::shared_ptr<PlaceholderContext> ctx);
std::unique_ptr<State> make_gameplay_state(std::shared_ptr<PlaceholderContext> ctx);
std::unique_ptr<State> make_pause_state(std::shared_ptr<PlaceholderContext> ctx);

// Queues the initial Boot state on the machine (deferred; enters on the next
// transition point, i.e. tick 1 Phase 1).
void install_placeholder_boot(StateMachine& machine, std::shared_ptr<PlaceholderContext> ctx);

} // namespace dg::core::placeholder
