#include "dg/replay/trace.hpp"

#include <cstdio>
#include <string>

#include "dg/replay/sha256.hpp"

namespace dg::replay {
namespace {

std::string hex64(std::uint64_t value) {
    char buf[24];
    std::snprintf(buf, sizeof(buf), "%016llx", static_cast<unsigned long long>(value));
    return std::string(buf);
}

std::string hex32(std::uint32_t value) {
    char buf[16];
    std::snprintf(buf, sizeof(buf), "%08x", static_cast<unsigned int>(value));
    return std::string(buf);
}

std::string hex_double(double value) { return hex64(double_bits(value)); }
std::string hex_float(float value) { return hex32(float_bits(value)); }

std::string u64_text(std::uint64_t value) { return std::to_string(value); }

const char* transition_kind_name(core::TransitionKind kind) {
    switch (kind) {
    case core::TransitionKind::Push:
        return "Push";
    case core::TransitionKind::Pop:
        return "Pop";
    case core::TransitionKind::Replace:
        return "Replace";
    case core::TransitionKind::Clear:
        return "Clear";
    }
    return "Unknown";
}

std::string state_name_or_dash(const core::State* state) {
    if (state == nullptr) {
        return "-";
    }
    return std::string(state->name());
}

std::string joined_stack(const std::vector<std::string>& stack) {
    if (stack.empty()) {
        return "-";
    }
    std::string out;
    for (std::size_t i = 0; i < stack.size(); ++i) {
        if (i != 0) {
            out.push_back(',');
        }
        out += stack[i];
    }
    return out;
}

std::string action_flags(const input::ActionState& state) {
    return std::string("held=") + (state.held ? "1" : "0") +
           " jp=" + (state.just_pressed ? "1" : "0") +
           " jr=" + (state.just_released ? "1" : "0") +
           " rep=" + (state.repeated ? "1" : "0");
}

} // namespace

TraceRecorder::TraceRecorder() { reset(ReplayHeader{}); }

TraceRecorder::TraceRecorder(const ReplayHeader& header) { reset(header); }

void TraceRecorder::reset(const ReplayHeader& header) {
    text_.clear();
    hash_.clear();
    lines_ = 0;
    current_frame_ = 0;
    frames_ended_ = 0;
    ticks_total_ = 0;
    events_total_ = 0;
    transitions_total_ = 0;
    state_renders_total_ = 0;
    finalized_ = false;

    const input::InputConfig& cfg = header.input_config;
    std::string line = "HDR trace=1 format=1 scenario=" + header.scenario +
                       " fixed_dt=" + hex_double(header.fixed_dt) +
                       " max_steps=" + u64_text(header.max_fixed_steps_per_frame) +
                       " max_frame_dt=" + hex_double(header.max_frame_dt) +
                       " stop_on_empty=" + (header.stop_on_empty_stack ? "1" : "0") +
                       " dz=" + hex_float(cfg.stick_deadzone) + ":" +
                       hex_float(cfg.stick_outer_deadzone) + ":" +
                       hex_float(cfg.stick_as_dpad_threshold) + ":" +
                       hex_float(cfg.trigger_deadzone) +
                       " repeat=" + u64_text(cfg.repeat_delay_frames) + ":" +
                       u64_text(cfg.repeat_interval_frames);
    append_line(std::move(line));
}

void TraceRecorder::append_line(std::string line) {
    text_ += line;
    text_.push_back('\n');
    ++lines_;
}

void TraceRecorder::begin_frame(std::uint64_t frame_index, std::uint64_t timestamp_ns,
                                double real_dt, bool paused) {
    current_frame_ = frame_index;
    append_line("FB frame=" + u64_text(frame_index) + " t_ns=" + u64_text(timestamp_ns) +
                " real_dt=" + hex_double(real_dt) + " paused=" + (paused ? "1" : "0"));
}

void TraceRecorder::record_input_event(std::uint64_t frame_index, const InputEvent& event) {
    std::string line = "IN frame=" + u64_text(frame_index) + " t_ns=" +
                       u64_text(event.timestamp_ns) + " kind=" +
                       input_event_kind_name(event.kind);
    switch (event.kind) {
    case InputEventKind::RawKeyboard:
        line += " bits=" + hex64(event.keyboard_bits);
        break;
    case InputEventKind::RawGamepad:
        line += " buttons=" + hex32(event.gamepad.buttons) +
                " lx=" + hex_float(event.gamepad.left_stick.x) +
                " ly=" + hex_float(event.gamepad.left_stick.y) +
                " rx=" + hex_float(event.gamepad.right_stick.x) +
                " ry=" + hex_float(event.gamepad.right_stick.y) +
                " lt=" + hex_float(event.gamepad.left_trigger) +
                " rt=" + hex_float(event.gamepad.right_trigger) +
                " connected=" + (event.gamepad.connected ? "1" : "0");
        break;
    case InputEventKind::ActionSet:
        line += " set=" + std::string(input::action_set_name(event.action_set));
        break;
    case InputEventKind::LogicalAction:
        line += " action=" + std::string(input::logical_action_name(event.logical_action)) +
                " set=" + std::string(input::action_set_name(event.action_set)) + " " +
                action_flags(event.action_state) +
                " held_frames=" + u64_text(event.action_state.held_frames) +
                " x=" + hex_float(event.action_state.x) +
                " y=" + hex_float(event.action_state.y) +
                " mag=" + hex_float(event.action_state.magnitude);
        break;
    case InputEventKind::CoreEvent: {
        const std::string payload =
            event.core_event.payload_size == 0
                ? std::string("-")
                : to_hex_lower(event.core_event.payload.data(), event.core_event.payload_size);
        line += " type=" + u64_text(event.core_event.type) +
                " payload_size=" + u64_text(event.core_event.payload_size) +
                " payload=" + payload;
        break;
    }
    }
    append_line(std::move(line));
}

void TraceRecorder::record_logical_state(std::uint64_t frame_index,
                                         const input::FrameState& state,
                                         input::LogicalAction action) {
    const input::ActionState& action_state = state.action(action);
    append_line("LOG frame=" + u64_text(frame_index) + " set=" +
                std::string(input::action_set_name(state.action_set)) +
                " vdf_bits=" + hex32(state.vdf_action_bits) + " action=" +
                std::string(input::logical_action_name(action)) + " " + action_flags(action_state) +
                " held_frames=" + u64_text(action_state.held_frames) +
                " x=" + hex_float(action_state.x) + " y=" + hex_float(action_state.y) +
                " mag=" + hex_float(action_state.magnitude));
}

void TraceRecorder::end_frame(std::uint64_t frame_index, const FrameOutcome& outcome) {
    ++frames_ended_;
    ticks_total_ += outcome.ticks_run;
    append_line("FE frame=" + u64_text(frame_index) +
                " advanced=" + (outcome.advanced ? "1" : "0") +
                " ticks=" + u64_text(outcome.ticks_run) +
                " dropped=" + u64_text(outcome.dropped_steps) +
                " rendered=" + (outcome.rendered ? "1" : "0") +
                " alpha=" + hex_double(outcome.interpolation_alpha) +
                " sim=" + hex_double(outcome.simulated_time) +
                " tick=" + u64_text(outcome.tick_index) +
                " stack=" + joined_stack(outcome.stack));
}

std::string TraceRecorder::finalize() {
    if (finalized_) {
        return hash_;
    }
    append_line("END frames=" + u64_text(frames_ended_) + " ticks=" + u64_text(ticks_total_) +
                " events=" + u64_text(events_total_) +
                " transitions=" + u64_text(transitions_total_) +
                " state_renders=" + u64_text(state_renders_total_));
    hash_ = sha256_hex(text_);
    finalized_ = true;
    return hash_;
}

std::string TraceRecorder::hash() const {
    if (finalized_) {
        return hash_;
    }
    return sha256_hex(text_);
}

void TraceRecorder::on_transition(core::StateMachine& sm, core::TransitionKind kind,
                                  const core::State* subject, const core::State* replaced,
                                  std::size_t depth_before, std::size_t depth_after,
                                  bool rejected) {
    ++transitions_total_;
    append_line("TXN frame=" + u64_text(current_frame_) + " kind=" +
                transition_kind_name(kind) + " subject=" + state_name_or_dash(subject) +
                " replaced=" + state_name_or_dash(replaced) +
                " depth=" + u64_text(depth_before) + "->" + u64_text(depth_after) +
                " rejected=" + (rejected ? "1" : "0") +
                " stack=" + joined_stack(sm.stack_names()));
}

void TraceRecorder::on_event(core::StateMachine& sm, const core::Event& event, bool consumed,
                             const core::State* last_state) {
    (void)sm;
    ++events_total_;
    const std::string payload =
        event.payload_size == 0 ? std::string("-")
                                : to_hex_lower(event.payload.data(), event.payload_size);
    append_line("EVT frame=" + u64_text(current_frame_) +
                " type=" + u64_text(event.type) + " seq=" + u64_text(event.sequence) +
                " payload_size=" + u64_text(event.payload_size) + " payload=" + payload +
                " consumed=" + (consumed ? "1" : "0") +
                " by=" + state_name_or_dash(last_state));
}

void TraceRecorder::on_render(core::StateMachine& sm, const core::State& state,
                              const core::RenderContext& ctx) {
    (void)sm;
    ++state_renders_total_;
    append_line("RND frame=" + u64_text(current_frame_) + " state=" +
                std::string(state.name()) + " render_frame=" + u64_text(ctx.frame) +
                " tick=" + u64_text(ctx.tick) +
                " alpha=" + hex_double(ctx.interpolation_alpha) +
                " elapsed=" + hex_double(ctx.elapsed));
}

} // namespace dg::replay
