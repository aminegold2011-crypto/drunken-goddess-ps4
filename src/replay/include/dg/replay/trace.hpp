// Deterministic regression trace recorder and SHA-256 trace hash (r07).
//
// TraceRecorder attaches to a d08 StateMachine as a non-owning StateObserver
// and records state-stack transitions, dispatched events, per-state render
// outputs, replay frame/input records and derived d07 logical action changes
// as canonical ASCII text. The trace hash is sha256(text()).
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <vector>

#include "core/state_machine.h"
#include "dg/replay/replay_types.hpp"

namespace dg::replay {

struct FrameOutcome {
    bool advanced = false;      // false for recorded paused frames
    std::uint32_t ticks_run = 0;
    std::uint32_t dropped_steps = 0;
    bool rendered = false;
    double interpolation_alpha = 1.0;
    double simulated_time = 0.0;
    std::uint64_t tick_index = 0;
    std::vector<std::string> stack;
};

class TraceRecorder final : public core::StateObserver {
public:
    TraceRecorder();
    explicit TraceRecorder(const ReplayHeader& header);

    void reset(const ReplayHeader& header);

    // --- driver hooks (called by RecordSession / ReplayPlayer) --------------
    void begin_frame(std::uint64_t frame_index, std::uint64_t timestamp_ns, double real_dt,
                     bool paused);
    void record_input_event(std::uint64_t frame_index, const InputEvent& event);
    void record_logical_state(std::uint64_t frame_index, const input::FrameState& state,
                              input::LogicalAction action);
    void end_frame(std::uint64_t frame_index, const FrameOutcome& outcome);
    // Appends the END summary line once and returns the trace hash. Calling
    // finalize() again is a no-op.
    std::string finalize();
    bool finalized() const { return finalized_; }

    // Canonical text; finalized traces end with an END line.
    const std::string& text() const { return text_; }
    std::string hash() const;
    std::size_t line_count() const { return lines_; }

    // --- core::StateObserver -------------------------------------------------
    void on_transition(core::StateMachine& sm, core::TransitionKind kind, const core::State* subject,
                       const core::State* replaced, std::size_t depth_before,
                       std::size_t depth_after, bool rejected) override;
    void on_event(core::StateMachine& sm, const core::Event& event, bool consumed,
                  const core::State* last_state) override;
    void on_render(core::StateMachine& sm, const core::State& state,
                   const core::RenderContext& ctx) override;

private:
    void append_line(std::string line);

    std::string text_;
    std::string hash_;
    std::size_t lines_ = 0;
    std::uint64_t current_frame_ = 0;
    std::uint64_t frames_ended_ = 0;
    std::uint64_t ticks_total_ = 0;
    std::uint64_t events_total_ = 0;
    std::uint64_t transitions_total_ = 0;
    std::uint64_t state_renders_total_ = 0;
    bool finalized_ = false;
};

} // namespace dg::replay
