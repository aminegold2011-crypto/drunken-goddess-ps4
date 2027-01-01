// Replay recorder + high-level RecordSession (r07).
//
// ReplayRecorder is a low-level timeline builder (frames, timestamped events,
// raw/logical diff helpers, JSON/binary save). RecordSession drives a live
// d08 StateMachine/GameLoop + d07 InputManager + TraceRecorder: it records the
// same raw/logical input and frame deltas that ReplayPlayer later replays, and
// emits the expected trace hash into the saved replay header.
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <string>
#include <vector>

#include "core/game_loop.h"
#include "core/state_machine.h"
#include "dg/replay/replay_codec.hpp"
#include "dg/replay/replay_types.hpp"
#include "dg/replay/trace.hpp"
#include "input/input_manager.hpp"

namespace dg::replay {

// Builds a LoopConfig (mode = Fixed) from replay header config fields.
core::LoopConfig loop_config_from_header(const ReplayHeader& header);

// Input bridge: translates d07 logical frame state into d08 core events.
// Default bridges Confirm/Cancel/Menu just_pressed edges to
// kMenuConfirm/kMenuCancel/kMenuPause (placeholder menu contract).
using InputBridge = std::function<void(const input::FrameState&, core::StateMachine&)>;
void default_menu_bridge(const input::FrameState& state, core::StateMachine& machine);

class ReplayRecorder {
public:
    explicit ReplayRecorder(ReplayHeader header = {});

    const ReplayHeader& header() const { return header_; }
    // scenario may be updated until the first frame is recorded;
    // expected_trace_hash may be updated whenever no frame is open.
    bool set_scenario(const std::string& scenario);
    bool set_expected_trace_hash(const std::string& hash);

    // Frame lifecycle. begin_frame validates timestamp/real_dt and starts a
    // new frame (returns false and sets last_error() on failure); add_event
    // appends a timestamped event (timestamps must be >= frame timestamp and
    // non-decreasing); end_frame commits it. The new frame index is the
    // frame_count() value before end_frame().
    bool begin_frame(std::uint64_t timestamp_ns, double real_dt, bool paused = false);
    bool add_event(const InputEvent& event);
    bool end_frame();
    bool in_frame() const { return in_frame_; }
    std::uint64_t frame_count() const { return data_.frames.size(); }

    // Convenience helpers (require an open frame):
    void record_raw_input(const input::RawInputFrame& raw, std::uint64_t timestamp_ns);
    void record_action_set(input::ActionSetId set, std::uint64_t timestamp_ns);
    // Emits LogicalAction events for every action whose ActionState changed
    // between `previous` and `current`; returns a bitmask of changed actions.
    // Pass a zeroed FrameState as `previous` on the first frame.
    std::uint32_t record_logical_changes(const input::FrameState& previous,
                                         const input::FrameState& current,
                                         std::uint64_t timestamp_ns);
    void record_core_event(const core::Event& event, std::uint64_t timestamp_ns);

    const ReplayData& data() const { return data_; }
    const std::string& last_error() const { return last_error_; }

    std::vector<std::uint8_t> encode_binary(std::string* error = nullptr) const;
    std::string encode_json(std::string* error = nullptr) const;
    bool save_file(const std::string& path, ReplayFormat format,
                   std::string* error = nullptr) const;

private:
    void set_error(const std::string& message);

    ReplayHeader header_;
    ReplayData data_;
    ReplayFrame pending_frame_;
    bool in_frame_ = false;
    bool has_last_event_ = false;
    std::uint64_t last_event_ts_ = 0;
    input::RawInputFrame last_raw_{};
    std::string last_error_;
};

// High-level deterministic recording session. The caller prepares `machine`
// (e.g. queues the initial state with request_push) before the first step().
// The session constructs a fixed-step GameLoop from the header, owns an
// InputManager configured from header.input_config and attaches a TraceRecorder
// as the machine observer (restoring any previous observer on destruction).
class RecordSession {
public:
    RecordSession(ReplayHeader header, core::StateMachine& machine,
                  InputBridge bridge = default_menu_bridge);
    ~RecordSession();

    RecordSession(const RecordSession&) = delete;
    RecordSession& operator=(const RecordSession&) = delete;

    // Pause/resume simulation. Frames recorded while paused still sample raw
    // input and logical state, but skip input bridging and GameLoop::advance().
    void pause() { paused_ = true; }
    void resume() { paused_ = false; }
    void set_paused(bool paused) { paused_ = paused; }
    bool paused() const { return paused_; }

    // Queue an InputManager action-set switch for the next step() call.
    void request_action_set(input::ActionSetId set);

    // Record one frame from `raw` (or the last raw state when omitted). The
    // timestamp/real_dt must be monotonic/non-negative.
    bool step(std::uint64_t timestamp_ns, double real_dt, const input::RawInputFrame& raw);
    bool step(std::uint64_t timestamp_ns, double real_dt);

    // Finalize the trace, store its hash in the replay header and return the
    // recorded ReplayData. Valid until the session is destroyed.
    ReplayData finish();

    core::StateMachine& machine() { return machine_; }
    core::GameLoop& loop() { return loop_; }
    input::InputManager& input() { return input_; }
    const input::FrameState& last_frame_state() const { return last_logical_state_; }
    const TraceRecorder& trace() const { return trace_; }
    const ReplayRecorder& recorder() const { return recorder_; }
    const std::string& last_error() const { return error_; }

private:
    core::StateMachine& machine_;
    core::StateObserver* previous_observer_ = nullptr;
    TraceRecorder trace_;
    ReplayRecorder recorder_;
    core::GameLoop loop_;
    input::InputManager input_;
    InputBridge bridge_;
    bool paused_ = false;
    bool finished_ = false;
    bool has_pending_action_set_ = false;
    input::ActionSetId pending_action_set_ = input::ActionSetId::GameControls;
    input::RawInputFrame last_raw_{};
    input::FrameState last_logical_state_{};
    std::uint64_t next_frame_index_ = 0;
    std::string error_;
};

} // namespace dg::replay
