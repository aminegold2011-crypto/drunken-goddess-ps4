#include "dg/replay/harness.hpp"

#include <cmath>
#include <memory>
#include <string>

#include "dg/replay/player.hpp"
#include "dg/replay/recorder.hpp"
#include "gameplay/boot_sequence.h"
#include "input/raw_input.hpp"

namespace dg::replay {
namespace {

std::unique_ptr<gameplay::boot::BootFlow> install_recovered_boot_flow(
    core::StateMachine& machine) {
    auto flow = std::make_unique<gameplay::boot::BootFlow>();
    flow->install(machine);
    return flow;
}

bool pressed_or_repeated(const input::FrameState& state, input::LogicalAction action) {
    const input::ActionState& action_state = state.action(action);
    return action_state.just_pressed || action_state.repeated;
}

} // namespace

ReplayHeader make_boot_flow_header() {
    ReplayHeader header;
    header.scenario = "boot_flow";
    header.fixed_dt = 1.0 / 60.0;
    header.max_fixed_steps_per_frame = 8;
    header.max_frame_dt = 0.25;
    header.stop_on_empty_stack = true;
    header.input_config = input::InputConfig{};
    return header;
}

void boot_flow_input_bridge(const input::FrameState& state,
                            core::StateMachine& machine) {
    using namespace dg::gameplay::boot;
    if (state.action(input::LogicalAction::Confirm).just_pressed) {
        machine.events().push(boot_events::kConfirm);
    }
    if (state.action(input::LogicalAction::Cancel).just_pressed) {
        machine.events().push(boot_events::kCancel);
    }
    if (pressed_or_repeated(state, input::LogicalAction::Up)) {
        machine.events().push(boot_events::kNavigateUp);
    }
    if (pressed_or_repeated(state, input::LogicalAction::Down)) {
        machine.events().push(boot_events::kNavigateDown);
    }
    if (pressed_or_repeated(state, input::LogicalAction::Left)) {
        machine.events().push(boot_events::kNavigateLeft);
    }
    if (pressed_or_repeated(state, input::LogicalAction::Right)) {
        machine.events().push(boot_events::kNavigateRight);
    }
    if (state.action(input::LogicalAction::Menu).just_pressed) {
        machine.events().push(core::event_type::kMenuPause);
    }
}

BootFlowRecordResult record_boot_flow_scenario(const std::string& scenario_override) {
    BootFlowRecordResult result;
    ReplayHeader header = make_boot_flow_header();
    if (!scenario_override.empty()) {
        header.scenario = scenario_override;
    }
    core::StateMachine machine;
    std::unique_ptr<gameplay::boot::BootFlow> flow = install_recovered_boot_flow(machine);
    RecordSession session(header, machine, boot_flow_input_bridge);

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
            result.error = "boot flow frame " + std::to_string(session.recorder().frame_count()) +
                           " (t=" + std::to_string(time_ns) + " dt=" + std::to_string(dt) +
                           ") failed: " + session.last_error();
            return false;
        }
        time_ns += static_cast<std::uint64_t>(std::llround(dt * 1.0e9));
        return true;
    };

    // boot_checks -> loading -> boot_notice over variable real_dt frames.
    // Early navigation/confirm input is ignored by checks/loading and by the
    // notice min-input gate, exercising BootFlow's ignored-input paths.
    if (!step(0.012)) return result; // 0: idle (boot_checks queued)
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
    if (!step(0.030)) return result; // 9: idle (notice active)
    if (!step(0.017)) return result; // 10: idle
    set_key(input::Key::Enter, true);
    if (!step(0.020)) return result; // 11: early Confirm (ignored: before_min_input)
    set_key(input::Key::Enter, false);
    if (!step(0.017)) return result; // 12: Confirm released
    if (!step(0.033)) return result; // 13
    if (!step(0.016)) return result; // 14
    if (!step(0.033)) return result; // 15
    if (!step(0.018)) return result; // 16
    if (!step(0.041)) return result; // 17
    if (!step(0.016)) return result; // 18
    if (!step(0.020)) return result; // 19
    if (!step(0.017)) return result; // 20
    if (!step(0.033)) return result; // 21
    if (!step(0.012)) return result; // 22
    if (!step(0.020)) return result; // 23
    if (!step(0.017)) return result; // 24
    set_key(input::Key::Enter, true);
    if (!step(0.020)) return result; // 25: Confirm after min_input -> skip notice
    set_key(input::Key::Enter, false);
    if (!step(0.020)) return result; // 26: Confirm released (boot_logo active)

    // boot_logo: early Confirm is ignored; exercise action-set switch, gamepad
    // analog sticks/triggers and a max_fixed_steps frame before the skip input.
    set_key(input::Key::Enter, true);
    if (!step(0.008)) return result; // 27: early Confirm (ignored: before_min_input)
    set_key(input::Key::Enter, false);
    if (!step(0.041)) return result; // 28: Confirm released

    session.request_action_set(input::ActionSetId::SearchControls);
    raw.gamepad = input::GamepadState{};
    raw.gamepad.connected = true;
    raw.gamepad.left_stick = input::Stick{0.90f, 0.20f};
    raw.gamepad.right_stick = input::Stick{0.75f, -0.25f};
    raw.gamepad.left_trigger = 0.3f;
    raw.gamepad.right_trigger = 0.7f;
    if (!step(0.016)) return result; // 29: SearchControls + sticks active
    raw.gamepad.left_stick = input::Stick{-0.40f, 0.85f};
    raw.gamepad.right_stick = input::Stick{0.0f, 0.0f};
    raw.gamepad.left_trigger = 0.0f;
    raw.gamepad.right_trigger = 0.5f;
    if (!step(0.033)) return result; // 30: MoveStick changed, CameraStick released
    session.request_action_set(input::ActionSetId::GameControls);
    raw.gamepad = input::GamepadState{};
    if (!step(0.018)) return result; // 31: GameControls + gamepad disconnected
    if (!step(0.200)) return result; // 32: 8 ticks + 4 dropped steps
    if (!step(0.120)) return result; // 33: 7 ticks
    if (!step(0.050)) return result; // 34: 3 ticks (logo min input elapsed)
    if (!step(0.033)) return result; // 35: idle
    set_key(input::Key::Enter, true);
    if (!step(0.020)) return result; // 36: Confirm -> skip logo, language_select
    set_key(input::Key::Enter, false);
    if (!step(0.017)) return result; // 37: Confirm released (language_select active)

    // language_select: Right x2 / Down / Up / Left -> lands on ja; Cancel is
    // ignored; Confirm persists language and replaces with title.
    set_key(input::Key::Right, true);
    if (!step(0.017)) return result; // 38: navigate right
    set_key(input::Key::Right, false);
    if (!step(0.016)) return result; // 39
    set_key(input::Key::Right, true);
    if (!step(0.017)) return result; // 40: navigate right
    set_key(input::Key::Right, false);
    if (!step(0.016)) return result; // 41
    set_key(input::Key::S, true);
    if (!step(0.017)) return result; // 42: navigate down
    set_key(input::Key::S, false);
    if (!step(0.016)) return result; // 43
    set_key(input::Key::W, true);
    if (!step(0.017)) return result; // 44: navigate up
    set_key(input::Key::W, false);
    if (!step(0.016)) return result; // 45
    set_key(input::Key::Left, true);
    if (!step(0.017)) return result; // 46: navigate left
    set_key(input::Key::Left, false);
    if (!step(0.016)) return result; // 47
    set_key(input::Key::Backspace, true);
    if (!step(0.020)) return result; // 48: Cancel ignored in language_select
    set_key(input::Key::Backspace, false);
    if (!step(0.016)) return result; // 49: Cancel released
    set_key(input::Key::Enter, true);
    if (!step(0.020)) return result; // 50: Confirm -> language saved, title active
    set_key(input::Key::Enter, false);
    if (!step(0.017)) return result; // 51: Confirm released in title

    // title: Cancel ignored; navigate NewGame -> Settings -> Exit -> Settings ->
    // Exit (Continue skipped because no game save), with a recorded pause span.
    set_key(input::Key::Backspace, true);
    if (!step(0.020)) return result; // 52: Cancel ignored in title
    set_key(input::Key::Backspace, false);
    if (!step(0.016)) return result; // 53
    set_key(input::Key::S, true);
    if (!step(0.020)) return result; // 54: title selection -> Settings
    set_key(input::Key::S, false);
    if (!step(0.017)) return result; // 55
    set_key(input::Key::S, true);
    if (!step(0.020)) return result; // 56: title selection -> Exit
    set_key(input::Key::S, false);
    if (!step(0.017)) return result; // 57
    set_key(input::Key::W, true);
    if (!step(0.020)) return result; // 58: title selection -> Settings
    set_key(input::Key::W, false);
    if (!step(0.017)) return result; // 59
    set_key(input::Key::S, true);
    if (!step(0.020)) return result; // 60: title selection -> Exit
    set_key(input::Key::S, false);
    if (!step(0.017)) return result; // 61

    session.pause();
    set_key(input::Key::Left, true);
    if (!step(0.020)) return result; // 62: paused, Left just_pressed recorded
    set_key(input::Key::Left, false);
    if (!step(0.015)) return result; // 63: paused, Left just_released recorded
    session.resume();
    if (!step(0.021)) return result; // 64: resumed title

    set_key(input::Key::Enter, true);
    if (!step(0.016)) return result; // 65: Confirm on title Exit -> clear + quit
    set_key(input::Key::Enter, false);
    if (!step(0.018)) return result; // 66: Confirm released (loop stopped)
    if (!step(0.016)) return result; // 67: idle after quit
    if (!step(0.016)) return result; // 68: idle after quit

    if (flow == nullptr || !flow->installed() || !machine.quit_requested() ||
        !machine.empty()) {
        result.error = "boot flow scenario did not terminate cleanly (quit=" +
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

BootFlowReplayResult replay_boot_flow_scenario(const ReplayData& data) {
    BootFlowReplayResult result;
    core::StateMachine machine;
    std::unique_ptr<gameplay::boot::BootFlow> flow = install_recovered_boot_flow(machine);
    ReplayPlayer player(data, machine, boot_flow_input_bridge);
    if (!player.ok()) {
        result.error = player.error();
        return result;
    }

    const bool played = player.play();
    (void)flow;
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
