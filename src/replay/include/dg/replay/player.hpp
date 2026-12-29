// Deterministic replay player (r07).
//
// ReplayPlayer loads a validated ReplayData and steps it frame by frame
// through a caller-prepared d08 StateMachine (fixed-step GameLoop built from
// the replay header), a d07 InputManager and a TraceRecorder. Variable frame
// real_dt values are mapped to fixed steps by GameLoop::advance(); paused
// frames freeze simulation while still sampling input. Playback supports
// runtime pause/resume and verifies recorded logical input against the logical
// state re-derived by d07, then compares the replayed trace hash with the
// header's expected hash.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>

#include "core/game_loop.h"
#include "core/state_machine.h"
#include "dg/replay/recorder.hpp"
#include "dg/replay/replay_types.hpp"
#include "dg/replay/trace.hpp"
#include "input/input_manager.hpp"

namespace dg::replay {

class ReplayPlayer {
public:
    // `machine` must be prepared identically to the recording (same queued
    // initial state). `data` must already pass validate_replay(); constructor
    // re-validates defensively and stores error() on failure.
    ReplayPlayer(const ReplayData& data, core::StateMachine& machine,
                 InputBridge bridge = default_menu_bridge);
    ~ReplayPlayer();

    ReplayPlayer(const ReplayPlayer&) = delete;
    ReplayPlayer& operator=(const ReplayPlayer&) = delete;

    // Runtime playback pause/resume (independent of recorded frame.paused
    // flags). While paused, step_frame()/play() consume no frames.
    void pause() { runtime_paused_ = true; }
    void resume() { runtime_paused_ = false; }
    void set_paused(bool paused) { runtime_paused_ = paused; }
    bool paused() const { return runtime_paused_; }

    bool at_end() const { return cursor_ >= data_.frames.size(); }
    std::size_t frame_index() const { return cursor_; }
    std::size_t frame_count() const { return data_.frames.size(); }
    bool ok() const { return error_.empty(); }
    const std::string& error() const { return error_; }

    // Process the next frame. Returns false on a validation/consistency error
    // (error() explains why). While runtime-paused this returns true without
    // consuming a frame. At end of replay returns false with ok() == true.
    bool step_frame();
    // Runs until end, error, or runtime pause. Returns ok().
    bool play(std::size_t max_frames = 0);

    // Finalizes the trace (idempotent), computes its SHA-256 and compares it
    // against data.header.expected_trace_hash when that field is non-empty.
    const std::string& trace_hash();
    bool hash_matches() const { return hash_matches_; }
    const std::string& expected_trace_hash() const { return data_.header.expected_trace_hash; }

    const ReplayData& data() const { return data_; }
    const TraceRecorder& trace() const { return trace_; }
    core::StateMachine& machine() { return machine_; }
    core::GameLoop& loop() { return loop_; }
    input::InputManager& input() { return input_; }
    const input::FrameState& last_frame_state() const { return last_logical_state_; }
    const input::RawInputFrame& last_raw_state() const { return raw_state_; }

private:
    bool fail(const std::string& message);
    bool process_frame(const ReplayFrame& frame);
    void finalize_trace();

    ReplayData data_;
    core::StateMachine& machine_;
    core::StateObserver* previous_observer_ = nullptr;
    TraceRecorder trace_;
    core::GameLoop loop_;
    input::InputManager input_;
    InputBridge bridge_;
    std::size_t cursor_ = 0;
    bool runtime_paused_ = false;
    bool hash_finalized_ = false;
    bool hash_matches_ = false;
    input::RawInputFrame raw_state_{};
    input::FrameState last_logical_state_{};
    std::uint64_t next_frame_index_ = 0;
    std::string error_;
    std::string hash_;
};

} // namespace dg::replay
