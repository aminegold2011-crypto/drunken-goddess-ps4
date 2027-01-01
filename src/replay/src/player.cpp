#include "dg/replay/player.hpp"

#include <string>
#include <utility>
#include <vector>

namespace dg::replay {
namespace {

std::string action_summary(input::LogicalAction action, const input::ActionState& state) {
    return std::string(input::logical_action_name(action)) +
           (state.held ? ":held" : ":idle") +
           (state.just_pressed ? ":jp" : "") +
           (state.just_released ? ":jr" : "") +
           (state.repeated ? ":rep" : "") +
           " hf=" + std::to_string(state.held_frames);
}

} // namespace

ReplayPlayer::ReplayPlayer(const ReplayData& data, core::StateMachine& machine, InputBridge bridge)
    : data_(data),
      machine_(machine),
      previous_observer_(machine.observer()),
      trace_(data.header),
      loop_(machine, loop_config_from_header(data.header)),
      input_(data.header.input_config),
      bridge_(std::move(bridge)) {
    std::string validation;
    if (!validate_replay(data_, &validation)) {
        error_ = validation;
        return;
    }
    machine_.set_observer(&trace_);
}

ReplayPlayer::~ReplayPlayer() {
    if (machine_.observer() == &trace_) {
        machine_.set_observer(previous_observer_);
    }
}

bool ReplayPlayer::fail(const std::string& message) {
    if (error_.empty()) {
        error_ = message;
    }
    return false;
}

void ReplayPlayer::finalize_trace() {
    if (hash_finalized_) {
        return;
    }
    hash_ = trace_.finalize();
    hash_finalized_ = true;
    const std::string& expected = data_.header.expected_trace_hash;
    hash_matches_ = expected.empty() || expected == hash_;
}

bool ReplayPlayer::process_frame(const ReplayFrame& frame) {
    const std::uint64_t frame_index = next_frame_index_;
    trace_.begin_frame(frame_index, frame.timestamp_ns, frame.real_dt, frame.paused);

    std::vector<InputEvent> recorded_logical;
    for (const InputEvent& event : frame.events) {
        trace_.record_input_event(frame_index, event);
        switch (event.kind) {
        case InputEventKind::RawKeyboard:
            raw_state_.keyboard.bits = event.keyboard_bits;
            break;
        case InputEventKind::RawGamepad:
            raw_state_.gamepad = event.gamepad;
            break;
        case InputEventKind::ActionSet:
            input_.set_action_set(event.action_set);
            break;
        case InputEventKind::LogicalAction:
            recorded_logical.push_back(event);
            break;
        case InputEventKind::CoreEvent: {
            core::Event queued = event.core_event;
            queued.sequence = 0;
            machine_.events().push(queued);
            break;
        }
        }
    }

    input_.update(raw_state_);
    const input::FrameState& current = input_.state();

    // Re-derive the logical state from raw input and verify that the replay's
    // recorded d07 logical events match what the clean-room input layer yields.
    struct ExpectedChange {
        input::LogicalAction action;
        input::ActionState state;
    };
    std::vector<ExpectedChange> expected;
    for (input::LogicalAction action : input::kAllLogicalActions) {
        if (!action_state_equal(last_logical_state_.action(action), current.action(action))) {
            expected.push_back(ExpectedChange{action, current.action(action)});
        }
    }
    if (expected.size() != recorded_logical.size()) {
        return fail("frame " + std::to_string(frame_index) +
                    ": logical input mismatch: replay records " +
                    std::to_string(recorded_logical.size()) +
                    " logical event(s), derived state changed " +
                    std::to_string(expected.size()));
    }
    for (std::size_t i = 0; i < expected.size(); ++i) {
        const InputEvent& recorded = recorded_logical[i];
        if (recorded.logical_action != expected[i].action ||
            recorded.action_set != current.action_set ||
            !action_state_equal(recorded.action_state, expected[i].state)) {
            return fail("frame " + std::to_string(frame_index) + ": logical input mismatch at " +
                        std::to_string(i) + ": recorded " +
                        action_summary(recorded.logical_action, recorded.action_state) +
                        " set=" + input::action_set_name(recorded.action_set) +
                        ", derived " + action_summary(expected[i].action, expected[i].state) +
                        " set=" + input::action_set_name(current.action_set));
        }
    }

    for (const ExpectedChange& change : expected) {
        trace_.record_logical_state(frame_index, current, change.action);
    }
    last_logical_state_ = current;

    FrameOutcome outcome;
    if (!frame.paused) {
        if (bridge_) {
            bridge_(current, machine_);
        }
        const core::AdvanceResult advanced = loop_.advance(frame.real_dt);
        outcome.advanced = true;
        outcome.ticks_run = advanced.ticks_run;
        outcome.dropped_steps = advanced.dropped_steps;
        outcome.rendered = advanced.rendered;
        outcome.interpolation_alpha = advanced.interpolation_alpha;
        outcome.simulated_time = advanced.simulated_time;
    } else {
        outcome.advanced = false;
        outcome.interpolation_alpha = loop_.interpolation_alpha();
        outcome.simulated_time = loop_.stats().simulated_time;
    }
    outcome.tick_index = machine_.tick_index();
    outcome.stack = machine_.stack_names();
    trace_.end_frame(frame_index, outcome);
    ++next_frame_index_;
    return true;
}

bool ReplayPlayer::step_frame() {
    if (!error_.empty()) {
        return false;
    }
    if (runtime_paused_) {
        return true;
    }
    if (cursor_ >= data_.frames.size()) {
        return false;
    }
    if (!process_frame(data_.frames[cursor_])) {
        return false;
    }
    ++cursor_;
    if (cursor_ >= data_.frames.size()) {
        finalize_trace();
    }
    return true;
}

bool ReplayPlayer::play(std::size_t max_frames) {
    if (!error_.empty()) {
        return false;
    }
    std::size_t processed = 0;
    while (!runtime_paused_ && cursor_ < data_.frames.size()) {
        if (max_frames != 0 && processed >= max_frames) {
            break;
        }
        if (!step_frame()) {
            return false;
        }
        ++processed;
    }
    return error_.empty();
}

const std::string& ReplayPlayer::trace_hash() {
    finalize_trace();
    return hash_;
}

} // namespace dg::replay
