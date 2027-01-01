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

    // Fresh-profile boot flow in the observed original order (fix01 / par01
    // P01-E): boot_checks -> loading -> language_select (Confirm after grid
    // navigation; Cancel ignored) -> boot_notice (early Confirm ignored; never
    // auto-advances, waits > the 5.5 s notice timeline and only Confirm after
    // the 0.5 s min-input gate dismisses it) -> splash (early Confirm ignored
    // during the 4.0 s dark lead-in; Confirm after the lead-in skips the white
    // Alliance Arts card) -> localized logo movie (early Confirm ignored;
    // action-set/gamepad/max_fixed_steps coverage; Confirm after 0.5 s skips
    // and persists has_played_boot_flow) -> title (Cancel ignored; NewGame ->
    // Settings -> Exit -> Settings -> Exit; paused span; Confirm on Exit quits).
    // Most frames advance exactly one 1/60 s tick; 0.200 s frames exercise the
    // 8-step cap with dropped steps.
    const double kTick = 1.0 / 60.0;

    // Phase 1: boot_checks (t1) -> loading (t2-t3) -> language_select (t4).
    if (!step(0.012)) return result; // f0: boot_checks queued (0 ticks)
    set_key(input::Key::W, true);
    if (!step(0.016)) return result; // f1: t1 boot_checks; W/Up pass-through
    set_key(input::Key::Enter, true);
    if (!step(0.025)) return result; // f2: t2-t3 loading; early Confirm pass-through
    set_key(input::Key::W, false);
    set_key(input::Key::Enter, false);
    if (!step(0.033)) return result; // f3: t4-t5 -> language_select active at t5

    // Phase 2: language_select (active from t4, current tick t5). Right x2 /
    // Down / Up / Left wraps to ja; Cancel is ignored; Confirm saves the
    // language and routes to boot_notice.
    set_key(input::Key::Right, true);
    if (!step(kTick)) return result; // t6: navigate right -> ja
    set_key(input::Key::Right, false);
    if (!step(kTick)) return result; // t7
    set_key(input::Key::Right, true);
    if (!step(kTick)) return result; // t8: navigate right -> zh-Hans
    set_key(input::Key::Right, false);
    if (!step(kTick)) return result; // t9
    set_key(input::Key::S, true);
    if (!step(kTick)) return result; // t10: navigate down -> zh-Hant
    set_key(input::Key::S, false);
    if (!step(kTick)) return result; // t11
    set_key(input::Key::W, true);
    if (!step(kTick)) return result; // t12: navigate up -> zh-Hans
    set_key(input::Key::W, false);
    if (!step(kTick)) return result; // t13
    set_key(input::Key::Left, true);
    if (!step(kTick)) return result; // t14: navigate left -> ja
    set_key(input::Key::Left, false);
    if (!step(kTick)) return result; // t15
    set_key(input::Key::Backspace, true);
    if (!step(kTick)) return result; // t16: Cancel ignored in language_select
    set_key(input::Key::Backspace, false);
    if (!step(kTick)) return result; // t17
    set_key(input::Key::Enter, true);
    if (!step(kTick)) return result; // t18: Confirm -> language saved, boot_notice entered
    set_key(input::Key::Enter, false);
    if (!step(kTick)) return result; // t19: Confirm released in boot_notice

    // Phase 3: boot_notice (entered t18). Early Confirm at t20 is ignored by
    // the 0.5 s min-input gate. Then wait 45 x 0.200 s frames (360 ticks =
    // 6.0 s > the 5.5 s hold/timeout timeline): auto-advance is off, so the
    // notice must still be active until Confirm at t382.
    set_key(input::Key::Enter, true);
    if (!step(kTick)) return result; // t20: early Confirm (ignored: before_min_input)
    set_key(input::Key::Enter, false);
    if (!step(kTick)) return result; // t21
    for (int i = 0; i < 45; ++i) {
        if (!step(0.200)) return result; // 8 ticks + 4 dropped steps each
    }
    // 45 x 8 = 360 ticks -> next tick index is 382.
    set_key(input::Key::Enter, true);
    if (!step(kTick)) return result; // t382: Confirm after min_input -> splash entered
    set_key(input::Key::Enter, false);
    if (!step(kTick)) return result; // t383: released in splash (dark lead-in)

    // Phase 4: splash (entered t382). Early Confirm at t384 is ignored during
    // the 4.0 s (240 tick) dark lead-in. Then 32 x 0.200 s frames = 256 ticks
    // (lead-in passed, white Alliance Arts card visible); Confirm at t642
    // skips the splash and enters boot_logo.
    set_key(input::Key::Enter, true);
    if (!step(kTick)) return result; // t384: early Confirm (ignored: before_lead_in)
    set_key(input::Key::Enter, false);
    if (!step(kTick)) return result; // t385
    for (int i = 0; i < 32; ++i) {
        if (!step(0.200)) return result; // 8 ticks + 4 dropped steps each
    }
    // 32 x 8 = 256 ticks -> next tick index is 642.
    set_key(input::Key::Enter, true);
    if (!step(kTick)) return result; // t642: Confirm after lead-in -> skip splash, boot_logo entered
    set_key(input::Key::Enter, false);
    if (!step(kTick)) return result; // t643: released in boot_logo

    // Phase 5: boot_logo (entered t642). Early Confirm is ignored; exercise
    // action-set switch, gamepad analog sticks/triggers and max_fixed_steps
    // frames before the skip input.
    set_key(input::Key::Enter, true);
    if (!step(kTick)) return result; // t644: early Confirm (ignored: before_min_input)
    set_key(input::Key::Enter, false);
    if (!step(kTick)) return result; // t645

    session.request_action_set(input::ActionSetId::SearchControls);
    raw.gamepad = input::GamepadState{};
    raw.gamepad.connected = true;
    raw.gamepad.left_stick = input::Stick{0.90f, 0.20f};
    raw.gamepad.right_stick = input::Stick{0.75f, -0.25f};
    raw.gamepad.left_trigger = 0.3f;
    raw.gamepad.right_trigger = 0.7f;
    if (!step(kTick)) return result; // t646: SearchControls + sticks active
    raw.gamepad.left_stick = input::Stick{-0.40f, 0.85f};
    raw.gamepad.right_stick = input::Stick{0.0f, 0.0f};
    raw.gamepad.left_trigger = 0.0f;
    raw.gamepad.right_trigger = 0.5f;
    if (!step(kTick)) return result; // t647: MoveStick changed, CameraStick released
    session.request_action_set(input::ActionSetId::GameControls);
    raw.gamepad = input::GamepadState{};
    if (!step(kTick)) return result; // t648: GameControls + gamepad disconnected
    for (int i = 0; i < 4; ++i) {
        if (!step(0.200)) return result; // t649..t680: 8 ticks + 4 dropped each
    }
    set_key(input::Key::Enter, true);
    if (!step(kTick)) return result; // t681: Confirm -> skip logo, flow saved, title entered
    set_key(input::Key::Enter, false);
    if (!step(kTick)) return result; // t682: Confirm released in title

    // Phase 6: title (entered t681). Cancel ignored; navigate NewGame ->
    // Settings -> Exit -> Settings -> Exit (Continue skipped: no game save),
    // with a recorded pause span.
    set_key(input::Key::Backspace, true);
    if (!step(kTick)) return result; // t683: Cancel ignored in title
    set_key(input::Key::Backspace, false);
    if (!step(kTick)) return result; // t684
    set_key(input::Key::S, true);
    if (!step(kTick)) return result; // t685: title selection -> Settings
    set_key(input::Key::S, false);
    if (!step(kTick)) return result; // t686
    set_key(input::Key::S, true);
    if (!step(kTick)) return result; // t687: title selection -> Exit
    set_key(input::Key::S, false);
    if (!step(kTick)) return result; // t688
    set_key(input::Key::W, true);
    if (!step(kTick)) return result; // t689: title selection -> Settings
    set_key(input::Key::W, false);
    if (!step(kTick)) return result; // t690
    set_key(input::Key::S, true);
    if (!step(kTick)) return result; // t691: title selection -> Exit
    set_key(input::Key::S, false);
    if (!step(kTick)) return result; // t692

    session.pause();
    set_key(input::Key::Left, true);
    if (!step(0.020)) return result; // paused frame: Left just_pressed recorded
    set_key(input::Key::Left, false);
    if (!step(0.015)) return result; // paused frame: Left just_released recorded
    session.resume();
    if (!step(kTick)) return result; // resumed title
    if (!step(0.021)) return result;

    set_key(input::Key::Enter, true);
    if (!step(0.016)) return result; // Confirm on title Exit -> clear + quit
    set_key(input::Key::Enter, false);
    if (!step(0.018)) return result; // Confirm released (loop stopped)
    if (!step(0.016)) return result; // idle after quit
    if (!step(0.016)) return result; // idle after quit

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
