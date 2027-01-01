#include "dg/replay/replay_types.hpp"

#include <cmath>
#include <cstdio>

namespace dg::replay {
namespace {

constexpr std::uint64_t kValidKeyboardMask =
    input::kKeyCount >= 64 ? ~std::uint64_t{0} : ((std::uint64_t{1} << input::kKeyCount) - 1u);
// Defined PadButton bits: ButtonA (1<<0) .. Guide (1<<14) => 15 bits.
constexpr std::uint32_t kValidPadButtonMask = (std::uint32_t{1} << 15) - 1u;

bool is_lower_hex(const std::string& text) {
    for (char ch : text) {
        if (!((ch >= '0' && ch <= '9') || (ch >= 'a' && ch <= 'f'))) {
            return false;
        }
    }
    return true;
}

bool valid_scenario(const std::string& scenario) {
    if (scenario.size() > kMaxScenarioLength) {
        return false;
    }
    for (char ch : scenario) {
        const unsigned char c = static_cast<unsigned char>(ch);
        const bool alnum = (c >= '0' && c <= '9') || (c >= 'A' && c <= 'Z') || (c >= 'a' && c <= 'z');
        const bool punct = c == '_' || c == '-' || c == '.' || c == ':' || c == '/';
        if (!alnum && !punct) {
            return false;
        }
    }
    return true;
}

bool fail(std::string* error, const std::string& message) {
    if (error != nullptr) {
        *error = message;
    }
    return false;
}

bool finite_in_range(float value, float lo, float hi) {
    return std::isfinite(value) && value >= lo && value <= hi;
}

bool finite_in_range(double value, double lo, double hi) {
    return std::isfinite(value) && value >= lo && value <= hi;
}

bool validate_event(const InputEvent& event, std::size_t frame_index, std::size_t event_index,
                    std::string* error) {
    auto where = [&](const char* what) {
        return "frame " + std::to_string(frame_index) + " event " +
               std::to_string(event_index) + ": " + what;
    };
    switch (event.kind) {
    case InputEventKind::RawKeyboard:
        if ((event.keyboard_bits & ~kValidKeyboardMask) != 0) {
            return fail(error, where("keyboard bits contain unknown key bits"));
        }
        return true;
    case InputEventKind::RawGamepad: {
        const input::GamepadState& pad = event.gamepad;
        if ((pad.buttons & ~kValidPadButtonMask) != 0) {
            return fail(error, where("gamepad buttons contain unknown bits"));
        }
        if (!finite_in_range(pad.left_stick.x, -1.0f - 1e-6f, 1.0f + 1e-6f) ||
            !finite_in_range(pad.left_stick.y, -1.0f - 1e-6f, 1.0f + 1e-6f) ||
            !finite_in_range(pad.right_stick.x, -1.0f - 1e-6f, 1.0f + 1e-6f) ||
            !finite_in_range(pad.right_stick.y, -1.0f - 1e-6f, 1.0f + 1e-6f)) {
            return fail(error, where("gamepad stick axis is non-finite or outside [-1, 1]"));
        }
        if (!finite_in_range(pad.left_trigger, 0.0f, 1.0f) ||
            !finite_in_range(pad.right_trigger, 0.0f, 1.0f)) {
            return fail(error, where("gamepad trigger is non-finite or outside [0, 1]"));
        }
        return true;
    }
    case InputEventKind::ActionSet:
        if (static_cast<std::size_t>(event.action_set) >= input::kActionSetCount) {
            return fail(error, where("invalid action set"));
        }
        return true;
    case InputEventKind::LogicalAction: {
        if (static_cast<std::size_t>(event.logical_action) >= input::kLogicalActionCount) {
            return fail(error, where("invalid logical action"));
        }
        if (static_cast<std::size_t>(event.action_set) >= input::kActionSetCount) {
            return fail(error, where("invalid action set for logical action"));
        }
        const input::ActionState& state = event.action_state;
        if (!finite_in_range(state.x, -1.001f, 1.001f) ||
            !finite_in_range(state.y, -1.001f, 1.001f) ||
            !finite_in_range(state.magnitude, 0.0f, 2.0f)) {
            return fail(error, where("logical action analog values are non-finite or out of range"));
        }
        if (state.held_frames > 1000000000u) {
            return fail(error, where("logical action held_frames out of range"));
        }
        return true;
    }
    case InputEventKind::CoreEvent:
        if (event.core_event.type == core::event_type::kNone) {
            return fail(error, where("core event type 0 is invalid"));
        }
        if (event.core_event.payload_size > core::kMaxEventPayloadBytes) {
            return fail(error, where("core event payload exceeds 32 bytes"));
        }
        return true;
    }
    return fail(error, where("unknown input event kind"));
}

} // namespace

const char* input_event_kind_name(InputEventKind kind) {
    switch (kind) {
    case InputEventKind::RawKeyboard:
        return "keyboard";
    case InputEventKind::RawGamepad:
        return "gamepad";
    case InputEventKind::ActionSet:
        return "action_set";
    case InputEventKind::LogicalAction:
        return "logical";
    case InputEventKind::CoreEvent:
        return "core_event";
    }
    return "unknown";
}

const char* replay_format_name(ReplayFormat format) {
    return format == ReplayFormat::Binary ? "binary" : "json";
}

InputEvent InputEvent::make_keyboard(std::uint64_t ts, std::uint64_t bits) {
    InputEvent event;
    event.timestamp_ns = ts;
    event.kind = InputEventKind::RawKeyboard;
    event.keyboard_bits = bits;
    return event;
}

InputEvent InputEvent::make_gamepad(std::uint64_t ts, const input::GamepadState& state) {
    InputEvent event;
    event.timestamp_ns = ts;
    event.kind = InputEventKind::RawGamepad;
    event.gamepad = state;
    return event;
}

InputEvent InputEvent::make_action_set(std::uint64_t ts, input::ActionSetId set) {
    InputEvent event;
    event.timestamp_ns = ts;
    event.kind = InputEventKind::ActionSet;
    event.action_set = set;
    return event;
}

InputEvent InputEvent::make_logical(std::uint64_t ts, input::LogicalAction action,
                                    input::ActionSetId set, const input::ActionState& state) {
    InputEvent event;
    event.timestamp_ns = ts;
    event.kind = InputEventKind::LogicalAction;
    event.logical_action = action;
    event.action_set = set;
    event.action_state = state;
    return event;
}

InputEvent InputEvent::make_core_event(std::uint64_t ts, const core::Event& source) {
    InputEvent event;
    event.timestamp_ns = ts;
    event.kind = InputEventKind::CoreEvent;
    event.core_event = source;
    event.core_event.sequence = 0;
    return event;
}

bool gamepad_equal(const input::GamepadState& a, const input::GamepadState& b) {
    return a.buttons == b.buttons && a.connected == b.connected &&
           a.left_stick.x == b.left_stick.x && a.left_stick.y == b.left_stick.y &&
           a.right_stick.x == b.right_stick.x && a.right_stick.y == b.right_stick.y &&
           a.left_trigger == b.left_trigger && a.right_trigger == b.right_trigger;
}

bool action_state_equal(const input::ActionState& a, const input::ActionState& b) {
    return a.held == b.held && a.just_pressed == b.just_pressed &&
           a.just_released == b.just_released && a.repeated == b.repeated &&
           a.held_frames == b.held_frames && a.x == b.x && a.y == b.y &&
           a.magnitude == b.magnitude;
}

bool validate_replay(const ReplayData& data, std::string* error) {
    const ReplayHeader& header = data.header;
    if (!valid_scenario(header.scenario)) {
        return fail(error, "header: scenario must be 0..128 chars of [A-Za-z0-9_.:/-]");
    }
    if (!finite_in_range(header.fixed_dt, 1e-9, 10.0)) {
        return fail(error, "header: fixed_dt must be finite and in (0, 10]");
    }
    if (header.max_fixed_steps_per_frame < 1 || header.max_fixed_steps_per_frame > 1024) {
        return fail(error, "header: max_fixed_steps_per_frame must be in [1, 1024]");
    }
    if (!finite_in_range(header.max_frame_dt, 0.0, 60.0)) {
        return fail(error, "header: max_frame_dt must be finite and in [0, 60]");
    }
    const input::InputConfig& cfg = header.input_config;
    if (!finite_in_range(cfg.stick_deadzone, 0.0f, 1.0f) ||
        !finite_in_range(cfg.stick_outer_deadzone, 0.0f, 1.0f) ||
        !finite_in_range(cfg.stick_as_dpad_threshold, 0.0f, 1.0f) ||
        !finite_in_range(cfg.trigger_deadzone, 0.0f, 1.0f)) {
        return fail(error, "header: input deadzone/threshold must be finite and in [0, 1]");
    }
    if (cfg.repeat_delay_frames > 1000000u || cfg.repeat_interval_frames > 1000000u) {
        return fail(error, "header: input repeat timing out of range");
    }
    if (!header.expected_trace_hash.empty()) {
        if (header.expected_trace_hash.size() != 64 ||
            !is_lower_hex(header.expected_trace_hash)) {
            return fail(error, "header: expected_trace_hash must be 64 lowercase hex chars");
        }
    }
    if (data.frames.size() > kMaxFrames) {
        return fail(error, "replay: frame count exceeds limit");
    }

    std::uint64_t prev_frame_ts = 0;
    std::uint64_t prev_event_ts = 0;
    bool has_event = false;
    for (std::size_t i = 0; i < data.frames.size(); ++i) {
        const ReplayFrame& frame = data.frames[i];
        const std::string prefix = "frame " + std::to_string(i) + ": ";
        if (i > 0 && frame.timestamp_ns < prev_frame_ts) {
            return fail(error, prefix + "timestamp regresses");
        }
        if (!finite_in_range(frame.real_dt, 0.0, 3600.0)) {
            return fail(error, prefix + "real_dt must be finite and in [0, 3600]");
        }
        if (frame.events.size() > kMaxEventsPerFrame) {
            return fail(error, prefix + "event count exceeds limit");
        }
        for (std::size_t j = 0; j < frame.events.size(); ++j) {
            const InputEvent& event = frame.events[j];
            if (event.timestamp_ns < frame.timestamp_ns) {
                return fail(error,
                            prefix + "event " + std::to_string(j) +
                                " timestamp precedes its frame");
            }
            if (has_event && event.timestamp_ns < prev_event_ts) {
                return fail(error,
                            prefix + "event " + std::to_string(j) + " timestamp regresses");
            }
            if (!validate_event(event, i, j, error)) {
                return false;
            }
            prev_event_ts = event.timestamp_ns;
            has_event = true;
        }
        prev_frame_ts = frame.timestamp_ns;
    }
    return true;
}

} // namespace dg::replay
