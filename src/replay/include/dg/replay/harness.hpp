// Deterministic replay scenario harness (r07).
//
// Drives the recovered g06 BootFlow state machine
// (boot_checks -> loading -> boot_notice -> boot_logo -> language_select ->
// title -> clear/quit) from a deterministic d07 scripted input timeline:
// variable frame real_dt values are mapped to fixed steps, including a
// recorded pause/resume span, keyboard + gamepad raw input, action-set
// switching and analog sticks.  Logical menu/navigation edges are bridged to
// boot events with the same mapping the runtime shell uses
// (src/runtime/runtime_app.cpp).
#pragma once

#include <cstdint>
#include <string>

#include "core/state_machine.h"
#include "dg/replay/replay_types.hpp"
#include "input/input_manager.hpp"

namespace dg::replay {

ReplayHeader make_boot_flow_header();

// Logical d07 -> BootFlow core event bridge matching the runtime shell:
// Confirm/Cancel -> menu events, Up/Down/Left/Right just-pressed or repeated ->
// boot navigation events 1100..1103, Menu -> kMenuPause.
void boot_flow_input_bridge(const input::FrameState& state,
                            core::StateMachine& machine);

struct BootFlowRecordResult {
    bool ok = false;
    std::string error;
    ReplayData data;
    std::string live_trace_hash;
    std::string trace_text;
    std::uint64_t frames = 0;
    std::uint64_t ticks = 0;
    std::uint64_t events_dispatched = 0;
    std::uint64_t transitions_applied = 0;
    std::uint64_t renders = 0;
    double simulated_time = 0.0;
    bool quit_requested = false;
    bool stack_empty = false;
};

struct BootFlowReplayResult {
    bool ok = false;
    std::string error;
    std::string actual_trace_hash;
    std::string expected_trace_hash;
    std::string trace_text;
    bool hash_matches = false;
    std::uint64_t frames = 0;
    std::uint64_t ticks = 0;
    std::uint64_t events_dispatched = 0;
    std::uint64_t transitions_applied = 0;
    std::uint64_t renders = 0;
    double simulated_time = 0.0;
    bool quit_requested = false;
    bool stack_empty = false;
};

// Records the built-in recovered BootFlow timeline through RecordSession.
// If scenario_override is non-empty it replaces the header scenario before
// recording (so the recorded trace binds to it).
BootFlowRecordResult record_boot_flow_scenario(
    const std::string& scenario_override = std::string());

// Loads a replay in the BootFlow domain (fresh recovered BootFlow installed)
// and runs it through ReplayPlayer, comparing the replayed trace hash with the
// header.
BootFlowReplayResult replay_boot_flow_scenario(const ReplayData& data);

} // namespace dg::replay
