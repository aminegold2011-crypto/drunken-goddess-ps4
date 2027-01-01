#include "dg/replay/recorder.hpp"

#include <cmath>
#include <utility>

namespace dg::replay {
namespace {

bool valid_scenario_text(const std::string& scenario) {
    if (scenario.size() > kMaxScenarioLength) {
        return false;
    }
    for (char ch : scenario) {
        const unsigned char c = static_cast<unsigned char>(ch);
        const bool alnum = (c >= '0' && c <= '9') || (c >= 'A' && c <= 'Z') ||
                           (c >= 'a' && c <= 'z');
        const bool punct = c == '_' || c == '-' || c == '.' || c == ':' || c == '/';
        if (!alnum && !punct) {
            return false;
        }
    }
    return true;
}

bool valid_lower_hex64(const std::string& text) {
    if (text.size() != 64) {
        return false;
    }
    for (char ch : text) {
        if (!((ch >= '0' && ch <= '9') || (ch >= 'a' && ch <= 'f'))) {
            return false;
        }
    }
    return true;
}

} // namespace

core::LoopConfig loop_config_from_header(const ReplayHeader& header) {
    core::LoopConfig config;
    config.mode = core::StepMode::Fixed;
    config.fixed_dt = header.fixed_dt;
    config.max_fixed_steps_per_frame = header.max_fixed_steps_per_frame;
    config.max_frame_dt = header.max_frame_dt;
    config.stop_on_empty_stack = header.stop_on_empty_stack;
    return config;
}

void default_menu_bridge(const input::FrameState& state, core::StateMachine& machine) {
    for (input::LogicalAction action : input::kAllLogicalActions) {
        const input::ActionState& action_state = state.action(action);
        if (!action_state.just_pressed) {
            continue;
        }
        switch (action) {
        case input::LogicalAction::Confirm:
            machine.events().push(core::event_type::kMenuConfirm);
            break;
        case input::LogicalAction::Cancel:
            machine.events().push(core::event_type::kMenuCancel);
            break;
        case input::LogicalAction::Menu:
            machine.events().push(core::event_type::kMenuPause);
            break;
        default:
            break;
        }
    }
}

// ---------------------------------------------------------------------------
// ReplayRecorder
// ---------------------------------------------------------------------------

ReplayRecorder::ReplayRecorder(ReplayHeader header) : header_(std::move(header)) {
    data_.header = header_;
}

bool ReplayRecorder::set_scenario(const std::string& scenario) {
    if (in_frame_ || !data_.frames.empty()) {
        last_error_ = "replay: cannot change scenario after frames were recorded";
        return false;
    }
    if (!valid_scenario_text(scenario)) {
        last_error_ = "replay: invalid scenario text";
        return false;
    }
    header_.scenario = scenario;
    data_.header = header_;
    return true;
}

bool ReplayRecorder::set_expected_trace_hash(const std::string& hash) {
    if (in_frame_) {
        last_error_ = "replay: cannot change expected hash while a frame is open";
        return false;
    }
    if (!hash.empty() && !valid_lower_hex64(hash)) {
        last_error_ = "replay: expected_trace_hash must be 64 lowercase hex chars";
        return false;
    }
    header_.expected_trace_hash = hash;
    data_.header = header_;
    return true;
}

bool ReplayRecorder::begin_frame(std::uint64_t timestamp_ns, double real_dt, bool paused) {
    if (in_frame_) {
        last_error_ = "replay: begin_frame called while another frame is open";
        return false;
    }
    if (!std::isfinite(real_dt) || real_dt < 0.0 || real_dt > 3600.0) {
        last_error_ = "replay: real_dt must be finite and in [0, 3600]";
        return false;
    }
    if (!data_.frames.empty() && timestamp_ns < data_.frames.back().timestamp_ns) {
        last_error_ = "replay: frame timestamp regresses";
        return false;
    }
    if (data_.frames.size() >= kMaxFrames) {
        last_error_ = "replay: frame count exceeds limit";
        return false;
    }
    pending_frame_ = ReplayFrame{};
    pending_frame_.timestamp_ns = timestamp_ns;
    pending_frame_.real_dt = real_dt;
    pending_frame_.paused = paused;
    in_frame_ = true;
    last_error_.clear();
    return true;
}

bool ReplayRecorder::add_event(const InputEvent& event) {
    if (!in_frame_) {
        last_error_ = "replay: add_event called outside a frame";
        return false;
    }
    if (pending_frame_.events.size() >= kMaxEventsPerFrame) {
        last_error_ = "replay: event count exceeds limit";
        return false;
    }
    if (event.timestamp_ns < pending_frame_.timestamp_ns) {
        last_error_ = "replay: event timestamp precedes its frame";
        return false;
    }
    if (!pending_frame_.events.empty() &&
        event.timestamp_ns < pending_frame_.events.back().timestamp_ns) {
        last_error_ = "replay: event timestamp regresses";
        return false;
    }
    if (has_last_event_ && event.timestamp_ns < last_event_ts_) {
        last_error_ = "replay: event timestamp regresses across frames";
        return false;
    }
    pending_frame_.events.push_back(event);
    last_event_ts_ = event.timestamp_ns;
    has_last_event_ = true;
    return true;
}

bool ReplayRecorder::end_frame() {
    if (!in_frame_) {
        last_error_ = "replay: end_frame called without an open frame";
        return false;
    }
    if (!pending_frame_.events.empty() &&
        !data_.frames.empty() &&
        pending_frame_.events.front().timestamp_ns < data_.frames.back().timestamp_ns) {
        last_error_ = "replay: event timestamp precedes previous frame";
        return false;
    }
    data_.frames.push_back(std::move(pending_frame_));
    pending_frame_ = ReplayFrame{};
    in_frame_ = false;
    return true;
}

void ReplayRecorder::set_error(const std::string& message) { last_error_ = message; }

void ReplayRecorder::record_raw_input(const input::RawInputFrame& raw, std::uint64_t timestamp_ns) {
    if (!in_frame_) {
        set_error("replay: record_raw_input called outside a frame");
        return;
    }
    if (raw.keyboard.bits != last_raw_.keyboard.bits) {
        if (!add_event(InputEvent::make_keyboard(timestamp_ns, raw.keyboard.bits))) {
            return;
        }
    }
    if (!gamepad_equal(raw.gamepad, last_raw_.gamepad)) {
        if (!add_event(InputEvent::make_gamepad(timestamp_ns, raw.gamepad))) {
            return;
        }
    }
    last_raw_ = raw;
}

void ReplayRecorder::record_action_set(input::ActionSetId set, std::uint64_t timestamp_ns) {
    add_event(InputEvent::make_action_set(timestamp_ns, set));
}

std::uint32_t ReplayRecorder::record_logical_changes(const input::FrameState& previous,
                                                     const input::FrameState& current,
                                                     std::uint64_t timestamp_ns) {
    std::uint32_t changed_mask = 0;
    for (input::LogicalAction action : input::kAllLogicalActions) {
        const std::size_t index = input::logical_action_index(action);
        const input::ActionState& old_state = previous.action(action);
        const input::ActionState& new_state = current.action(action);
        if (!action_state_equal(old_state, new_state)) {
            const InputEvent event =
                InputEvent::make_logical(timestamp_ns, action, current.action_set, new_state);
            if (!add_event(event)) {
                return changed_mask;
            }
            changed_mask |= (std::uint32_t{1} << index);
        }
    }
    return changed_mask;
}

void ReplayRecorder::record_core_event(const core::Event& event, std::uint64_t timestamp_ns) {
    add_event(InputEvent::make_core_event(timestamp_ns, event));
}

std::vector<std::uint8_t> ReplayRecorder::encode_binary(std::string* error) const {
    if (in_frame_) {
        if (error != nullptr) *error = "replay: frame still open";
        return {};
    }
    ReplayData snapshot = data_;
    snapshot.header = header_;
    return dg::replay::encode_replay_binary(snapshot, error);
}

std::string ReplayRecorder::encode_json(std::string* error) const {
    if (in_frame_) {
        if (error != nullptr) *error = "replay: frame still open";
        return {};
    }
    ReplayData snapshot = data_;
    snapshot.header = header_;
    return dg::replay::encode_replay_json(snapshot, error);
}

bool ReplayRecorder::save_file(const std::string& path, ReplayFormat format,
                               std::string* error) const {
    if (in_frame_) {
        if (error != nullptr) *error = "replay: frame still open";
        return false;
    }
    ReplayData snapshot = data_;
    snapshot.header = header_;
    return save_replay_file(snapshot, path, format, error);
}

// ---------------------------------------------------------------------------
// RecordSession
// ---------------------------------------------------------------------------

RecordSession::RecordSession(ReplayHeader header, core::StateMachine& machine, InputBridge bridge)
    : machine_(machine),
      previous_observer_(machine.observer()),
      trace_(header),
      recorder_(header),
      loop_(machine, loop_config_from_header(header)),
      input_(header.input_config),
      bridge_(std::move(bridge)) {
    machine_.set_observer(&trace_);
}

RecordSession::~RecordSession() {
    if (machine_.observer() == &trace_) {
        machine_.set_observer(previous_observer_);
    }
}

void RecordSession::request_action_set(input::ActionSetId set) {
    has_pending_action_set_ = true;
    pending_action_set_ = set;
}

bool RecordSession::step(std::uint64_t timestamp_ns, double real_dt) {
    return step(timestamp_ns, real_dt, last_raw_);
}

bool RecordSession::step(std::uint64_t timestamp_ns, double real_dt,
                         const input::RawInputFrame& raw) {
    if (finished_) {
        error_ = "record session already finished";
        return false;
    }
    if (!recorder_.begin_frame(timestamp_ns, real_dt, paused_)) {
        error_ = recorder_.last_error();
        return false;
    }
    const std::uint64_t frame_index = next_frame_index_;
    trace_.begin_frame(frame_index, timestamp_ns, real_dt, paused_);

    if (has_pending_action_set_) {
        const InputEvent event = InputEvent::make_action_set(timestamp_ns, pending_action_set_);
        if (!recorder_.add_event(event)) {
            error_ = recorder_.last_error();
            return false;
        }
        trace_.record_input_event(frame_index, event);
        input_.set_action_set(pending_action_set_);
        has_pending_action_set_ = false;
    }

    if (raw.keyboard.bits != last_raw_.keyboard.bits) {
        const InputEvent event = InputEvent::make_keyboard(timestamp_ns, raw.keyboard.bits);
        if (!recorder_.add_event(event)) {
            error_ = recorder_.last_error();
            return false;
        }
        trace_.record_input_event(frame_index, event);
    }
    if (!gamepad_equal(raw.gamepad, last_raw_.gamepad)) {
        const InputEvent event = InputEvent::make_gamepad(timestamp_ns, raw.gamepad);
        if (!recorder_.add_event(event)) {
            error_ = recorder_.last_error();
            return false;
        }
        trace_.record_input_event(frame_index, event);
    }
    last_raw_ = raw;

    input_.update(raw);
    const input::FrameState& current = input_.state();
    std::uint32_t changed_mask = 0;
    for (input::LogicalAction action : input::kAllLogicalActions) {
        const std::size_t index = input::logical_action_index(action);
        if (!action_state_equal(last_logical_state_.action(action), current.action(action))) {
            const InputEvent event =
                InputEvent::make_logical(timestamp_ns, action, current.action_set,
                                         current.action(action));
            if (!recorder_.add_event(event)) {
                error_ = recorder_.last_error();
                return false;
            }
            trace_.record_input_event(frame_index, event);
            changed_mask |= (std::uint32_t{1} << index);
        }
    }
    for (input::LogicalAction action : input::kAllLogicalActions) {
        const std::size_t index = input::logical_action_index(action);
        if ((changed_mask & (std::uint32_t{1} << index)) != 0) {
            trace_.record_logical_state(frame_index, current, action);
        }
    }
    last_logical_state_ = current;

    FrameOutcome outcome;
    outcome.tick_index = machine_.tick_index();
    if (!paused_) {
        if (bridge_) {
            bridge_(current, machine_);
        }
        const core::AdvanceResult advanced = loop_.advance(real_dt);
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

    if (!recorder_.end_frame()) {
        error_ = recorder_.last_error();
        return false;
    }
    ++next_frame_index_;
    return true;
}

ReplayData RecordSession::finish() {
    if (finished_) {
        return recorder_.data();
    }
    const std::string hash = trace_.finalize();
    recorder_.set_expected_trace_hash(hash);
    finished_ = true;
    return recorder_.data();
}

} // namespace dg::replay
