// Drunken Goddess Reflux PS4 port - deterministic replay data model (r07).
//
// A replay is a versioned, canonical timeline of variable-dt frames carrying
// timestamped d07 raw/logical input events (and optional core events). See
// docs/replay_format.md for the on-disk binary/JSON format and validation rules.
#pragma once

#include <cstddef>
#include <cstdint>
#include <cstring>
#include <string>
#include <vector>

#include "core/event.h"
#include "input/actions.hpp"
#include "input/input_manager.hpp"
#include "input/raw_input.hpp"

namespace dg::replay {

inline constexpr std::uint16_t kReplayFormatVersion = 1;
inline constexpr std::size_t kMaxScenarioLength = 128;
inline constexpr std::size_t kMaxFrames = 1000000;
inline constexpr std::size_t kMaxEventsPerFrame = 4096;

struct ReplayHeader {
    std::string scenario = "default";
    double fixed_dt = 1.0 / 60.0;
    std::uint32_t max_fixed_steps_per_frame = 8;
    double max_frame_dt = 0.25;
    bool stop_on_empty_stack = true;
    input::InputConfig input_config{};
    // SHA-256 of the canonical trace produced while recording (empty if the
    // replay was produced by a tool without trace support; validated as 64
    // lowercase hex characters when non-empty).
    std::string expected_trace_hash;
};

enum class InputEventKind : std::uint8_t {
    RawKeyboard = 1,
    RawGamepad = 2,
    ActionSet = 3,
    LogicalAction = 4,
    CoreEvent = 5,
};

const char* input_event_kind_name(InputEventKind kind);

// One timestamped input event. Only the fields relevant to `kind` are encoded
// in files and included in traces:
//   RawKeyboard  : keyboard_bits (full state after the event)
//   RawGamepad   : gamepad     (full state after the event)
//   ActionSet    : action_set  (InputManager::set_action_set call)
//   LogicalAction: logical_action, action_set, action_state (derived by d07)
//   CoreEvent    : core_event type + payload (pushed into StateMachine::events())
struct InputEvent {
    std::uint64_t timestamp_ns = 0;
    InputEventKind kind = InputEventKind::RawKeyboard;

    std::uint64_t keyboard_bits = 0;
    input::GamepadState gamepad{};
    input::ActionSetId action_set = input::ActionSetId::GameControls;
    input::LogicalAction logical_action = input::LogicalAction::Up;
    input::ActionState action_state{};
    core::Event core_event{};

    static InputEvent make_keyboard(std::uint64_t ts, std::uint64_t bits);
    static InputEvent make_gamepad(std::uint64_t ts, const input::GamepadState& state);
    static InputEvent make_action_set(std::uint64_t ts, input::ActionSetId set);
    static InputEvent make_logical(std::uint64_t ts, input::LogicalAction action,
                                   input::ActionSetId set,
                                   const input::ActionState& state);
    static InputEvent make_core_event(std::uint64_t ts, const core::Event& event);
};

struct ReplayFrame {
    std::uint64_t timestamp_ns = 0;
    double real_dt = 0.0; // variable frame delta fed to GameLoop::advance()
    bool paused = false;  // true: simulation frozen for this frame (input still sampled)
    std::vector<InputEvent> events;
};

struct ReplayData {
    ReplayHeader header;
    std::vector<ReplayFrame> frames;

    std::size_t event_count() const {
        std::size_t total = 0;
        for (const ReplayFrame& frame : frames) {
            total += frame.events.size();
        }
        return total;
    }
};

enum class ReplayFormat { Binary, Json };

const char* replay_format_name(ReplayFormat format);

// --- deterministic bit helpers shared by codec/trace -----------------------
inline std::uint64_t double_bits(double value) {
    std::uint64_t bits = 0;
    static_assert(sizeof(bits) == sizeof(value), "IEEE-754 double expected");
    std::memcpy(&bits, &value, sizeof(bits));
    return bits;
}

inline double double_from_bits(std::uint64_t bits) {
    double value = 0.0;
    std::memcpy(&value, &bits, sizeof(value));
    return value;
}

inline std::uint32_t float_bits(float value) {
    std::uint32_t bits = 0;
    static_assert(sizeof(bits) == sizeof(value), "IEEE-754 float expected");
    std::memcpy(&bits, &value, sizeof(bits));
    return bits;
}

inline float float_from_bits(std::uint32_t bits) {
    float value = 0.0f;
    std::memcpy(&value, &bits, sizeof(value));
    return value;
}

bool gamepad_equal(const input::GamepadState& a, const input::GamepadState& b);
bool action_state_equal(const input::ActionState& a, const input::ActionState& b);

// Strict validation shared by codec load and explicit callers. Returns false
// and fills *error (if non-null) with a deterministic message on failure.
bool validate_replay(const ReplayData& data, std::string* error = nullptr);

} // namespace dg::replay
