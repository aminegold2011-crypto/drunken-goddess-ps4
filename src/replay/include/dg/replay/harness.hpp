// End-to-end placeholder replay demo harness (r07).
//
// Drives the d08 placeholder Boot -> Title -> Gameplay (+ Pause overlay)
// sequence from a deterministic d07 scripted input timeline: variable frame
// real_dt values are mapped to fixed steps, including a recorded pause/resume
// span, keyboard + gamepad raw input, action-set switching and analog sticks.
#pragma once

#include <cstdint>
#include <string>

#include "dg/replay/replay_types.hpp"

namespace dg::replay {

ReplayHeader make_demo_header();

struct DemoRecordResult {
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

struct DemoReplayResult {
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

// Records the built-in placeholder demo timeline through RecordSession.
// If scenario_override is non-empty it replaces the header scenario before
// recording (so the recorded trace binds to it).
DemoRecordResult record_placeholder_demo(const std::string& scenario_override = std::string());

// Loads a replay in the demo domain (placeholder Boot initial state) and runs
// it through ReplayPlayer, comparing the replayed trace hash with the header.
DemoReplayResult replay_placeholder_demo(const ReplayData& data);

} // namespace dg::replay
