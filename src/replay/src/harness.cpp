#include "dg/replay/harness.hpp"

#include <cmath>
#include <memory>
#include <string>

#include "core/placeholder_states.h"
#include "dg/replay/input_bridge.hpp"
#include "dg/replay/player.hpp"
#include "dg/replay/recorder.hpp"
#include "input/raw_input.hpp"

namespace dg::replay {

ReplayHeader make_demo_header() {
    ReplayHeader header;
    header.scenario = "placeholder_demo";
    header.fixed_dt = 1.0 / 60.0;
    header.max_fixed_steps_per_frame = 8;
    header.max_frame_dt = 0.25;
    header.stop_on_empty_stack = true;
    header.input_config = input::InputConfig{};
    return header;
}

DemoRecordResult record_placeholder_demo(const std::string& scenario_override) {
    DemoRecordResult result;
    ReplayHeader header = make_demo_header();
    if (!scenario_override.empty()) {
        header.scenario = scenario_override;
    }
    auto ctx = std::make_shared<core::placeholder::PlaceholderContext>();
    core::StateMachine machine;
    core::placeholder::install_placeholder_boot(machine, ctx);
    RecordSession session(header, machine);

    std::uint64_t time_ns = 0;
    input::RawInputFrame raw{};
    auto set_key = [&raw](input::Key key, bool down) {
        if (down) {
            raw.keyboard.set(key);
        } else {
            raw.keyboard.clear(key);
        }
    };
    auto step = [&](double dt) -> bool {
        if (!session.step(time_ns, dt, raw)) {
            result.error = "demo frame " + std::to_string(session.recorder().frame_count()) +
                           " (t=" + std::to_string(time_ns) + " dt=" + std::to_string(dt) +
                           ") failed: " + session.last_error();
            return false;
        }
        time_ns += static_cast<std::uint64_t>(std::llround(dt * 1.0e9));
        return true;
    };

    // Boot -> Title over 15 fixed ticks from variable real_dt frames
    // (0.012+0.016+0.025+0.033+0.008+0.041+0.020+0.018+0.050+0.030 = 0.253 s).
    if (!step(0.012)) return result; // 0: idle
    set_key(input::Key::W, true);
    if (!step(0.016)) return result; // 1: W held (Up)
    if (!step(0.025)) return result; // 2: W held
    set_key(input::Key::W, false);
    if (!step(0.033)) return result; // 3: W released
    set_key(input::Key::Right, true);
    if (!step(0.008)) return result; // 4: Right held
    set_key(input::Key::Right, false);
    if (!step(0.041)) return result; // 5: Right released
    if (!step(0.020)) return result; // 6: idle
    if (!step(0.018)) return result; // 7: idle
    if (!step(0.050)) return result; // 8: idle
    if (!step(0.030)) return result; // 9: title is active at end of this frame

    // Title -> Gameplay via keyboard Confirm (Enter -> button_a -> Interact).
    if (!step(0.017)) return result; // 10: title idle
    set_key(input::Key::Enter, true);
    if (!step(0.020)) return result; // 11: Confirm just_pressed -> kMenuConfirm
    set_key(input::Key::Enter, false);
    if (!step(0.017)) return result; // 12: Confirm released

    // Action set switch to SearchControls: left stick -> MoveStick analog,
    // right stick -> CameraStick analog. Raw gamepad includes triggers too.
    session.request_action_set(input::ActionSetId::SearchControls);
    if (!step(0.025)) return result; // 13: action_set=SearchControls
    raw.gamepad = input::GamepadState{};
    raw.gamepad.connected = true;
    raw.gamepad.left_stick = input::Stick{0.90f, 0.20f};
    raw.gamepad.right_stick = input::Stick{0.75f, -0.25f};
    raw.gamepad.left_trigger = 0.3f;
    raw.gamepad.right_trigger = 0.7f;
    if (!step(0.016)) return result; // 14: gamepad connected, sticks active
    raw.gamepad.left_stick = input::Stick{-0.40f, 0.85f};
    raw.gamepad.right_stick = input::Stick{0.0f, 0.0f};
    raw.gamepad.left_trigger = 0.0f;
    raw.gamepad.right_trigger = 0.5f;
    if (!step(0.033)) return result; // 15: MoveStick changed, CameraStick released

    // Switch back to GameControls with held stick (first update suppresses edges).
    session.request_action_set(input::ActionSetId::GameControls);
    if (!step(0.018)) return result; // 16: action_set=GameControls
    raw.gamepad = input::GamepadState{};
    if (!step(0.041)) return result; // 17: gamepad disconnected
    if (!step(0.016)) return result; // 18: idle gameplay

    // Gameplay -> Pause overlay -> Gameplay via keyboard Menu (Escape) and
    // Confirm (Enter).
    set_key(input::Key::Escape, true);
    if (!step(0.020)) return result; // 19: Menu just_pressed -> kMenuPause (push pause)
    set_key(input::Key::Escape, false);
    if (!step(0.017)) return result; // 20: Menu released (Pause overlay active)
    set_key(input::Key::Enter, true);
    if (!step(0.033)) return result; // 21: Confirm -> pop pause, resume gameplay
    set_key(input::Key::Enter, false);
    if (!step(0.012)) return result; // 22: Confirm released

    // Large frame dt: capped at max_fixed_steps_per_frame (drops whole steps).
    if (!step(0.200)) return result; // 23: 8 ticks + dropped steps
    if (!step(0.013)) return result; // 24

    // Recorded pause span: input is still sampled and traced, simulation is
    // frozen (no ticks, no bridging).
    session.pause();
    set_key(input::Key::Left, true);
    if (!step(0.020)) return result; // 25: paused, Left just_pressed
    set_key(input::Key::Left, false);
    if (!step(0.015)) return result; // 26: paused, Left just_released
    session.resume();
    if (!step(0.021)) return result; // 27: resumed gameplay

    // Gameplay -> Title via Cancel (Backspace -> button_b -> Back).
    set_key(input::Key::Backspace, true);
    if (!step(0.016)) return result; // 28: Cancel -> replace title
    set_key(input::Key::Backspace, false);
    if (!step(0.018)) return result; // 29: Cancel released (title active)
    set_key(input::Key::Backspace, true);
    if (!step(0.020)) return result; // 30: Cancel on title -> clear + quit
    set_key(input::Key::Backspace, false);
    if (!step(0.016)) return result; // 31: after quit, loop stopped
    if (!step(0.016)) return result; // 32: idle after quit

    if (!machine.quit_requested() || !machine.empty()) {
        result.error = "placeholder demo did not terminate cleanly (quit=" +
                       std::string(machine.quit_requested() ? "1" : "0") +
                       ", depth=" + std::to_string(machine.depth()) + ")";
        return result;
    }

    ReplayData data = session.finish();
    std::string validation;
    if (!validate_replay(data, &validation)) {
        result.error = "recorded replay failed validation: " + validation;
        return result;
    }

    result.ok = true;
    result.data = std::move(data);
    result.live_trace_hash = result.data.header.expected_trace_hash;
    result.trace_text = session.trace().text();
    result.frames = result.data.frames.size();
    result.ticks = machine.stats().ticks;
    result.events_dispatched = machine.stats().events_dispatched;
    result.transitions_applied = machine.stats().transitions_applied;
    result.renders = machine.stats().renders;
    result.simulated_time = session.loop().stats().simulated_time;
    result.quit_requested = machine.quit_requested();
    result.stack_empty = machine.empty();
    return result;
}

DemoReplayResult replay_placeholder_demo(const ReplayData& data) {
    DemoReplayResult result;
    auto ctx = std::make_shared<core::placeholder::PlaceholderContext>();
    core::StateMachine machine;
    core::placeholder::install_placeholder_boot(machine, ctx);
    ReplayPlayer player(data, machine);
    if (!player.ok()) {
        result.error = player.error();
        return result;
    }

    const bool played = player.play();
    const std::string& actual = player.trace_hash();
    result.actual_trace_hash = actual;
    result.expected_trace_hash = data.header.expected_trace_hash;
    result.trace_text = player.trace().text();
    result.hash_matches = player.hash_matches();
    result.frames = player.frame_index();
    result.ticks = machine.stats().ticks;
    result.events_dispatched = machine.stats().events_dispatched;
    result.transitions_applied = machine.stats().transitions_applied;
    result.renders = machine.stats().renders;
    result.simulated_time = player.loop().stats().simulated_time;
    result.quit_requested = machine.quit_requested();
    result.stack_empty = machine.empty();

    if (!player.ok()) {
        result.error = player.error();
    } else if (!played || player.frame_index() != data.frames.size()) {
        result.error = "replay did not consume all frames";
    } else if (!result.hash_matches) {
        result.error = "trace hash mismatch: expected " + result.expected_trace_hash +
                       ", got " + result.actual_trace_hash;
    } else {
        result.ok = true;
    }
    return result;
}

} // namespace dg::replay
