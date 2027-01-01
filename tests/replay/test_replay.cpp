// Host tests for the deterministic input replay + trace harness (r07).
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <limits>
#include <memory>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

#include "core/event.h"
#include "core/game_loop.h"
#include "core/state_machine.h"
#include "dg/replay/harness.hpp"
#include "dg/replay/player.hpp"
#include "dg/replay/recorder.hpp"
#include "dg/replay/replay.hpp"
#include "dg/replay/replay_codec.hpp"
#include "dg/replay/replay_types.hpp"
#include "gameplay/boot_sequence.h"
#include "dg/replay/sha256.hpp"
#include "dg/replay/trace.hpp"
#include "input/actions.hpp"
#include "input/input_manager.hpp"
#include "input/raw_input.hpp"

namespace {

using namespace dg;
using namespace dg::replay;

int g_checks = 0;
int g_failures = 0;

void report_failure(const char* file, int line, const std::string& what) {
    ++g_failures;
    std::fprintf(stderr, "FAIL %s:%d: %s\n", file, line, what.c_str());
}

#define CHECK(cond)                                                       \
    do {                                                                  \
        ++g_checks;                                                       \
        if (!(cond)) {                                                    \
            report_failure(__FILE__, __LINE__, #cond);                    \
        }                                                                 \
    } while (0)

#define CHECK_MSG(cond, msg)                                                       \
    do {                                                                           \
        ++g_checks;                                                                \
        if (!(cond)) {                                                             \
            report_failure(__FILE__, __LINE__,                                     \
                           std::string(#cond) + " | " + std::string(msg));         \
        }                                                                          \
    } while (0)

// ---------------------------------------------------------------------------
// Strict model equality helpers
// ---------------------------------------------------------------------------

bool float_bits_eq(float a, float b) { return float_bits(a) == float_bits(b); }

bool events_equal(const InputEvent& a, const InputEvent& b) {
    if (a.timestamp_ns != b.timestamp_ns || a.kind != b.kind) {
        return false;
    }
    switch (a.kind) {
    case InputEventKind::RawKeyboard:
        return a.keyboard_bits == b.keyboard_bits;
    case InputEventKind::RawGamepad:
        return a.gamepad.buttons == b.gamepad.buttons &&
               a.gamepad.connected == b.gamepad.connected &&
               float_bits_eq(a.gamepad.left_stick.x, b.gamepad.left_stick.x) &&
               float_bits_eq(a.gamepad.left_stick.y, b.gamepad.left_stick.y) &&
               float_bits_eq(a.gamepad.right_stick.x, b.gamepad.right_stick.x) &&
               float_bits_eq(a.gamepad.right_stick.y, b.gamepad.right_stick.y) &&
               float_bits_eq(a.gamepad.left_trigger, b.gamepad.left_trigger) &&
               float_bits_eq(a.gamepad.right_trigger, b.gamepad.right_trigger);
    case InputEventKind::ActionSet:
        return a.action_set == b.action_set;
    case InputEventKind::LogicalAction:
        return a.logical_action == b.logical_action && a.action_set == b.action_set &&
               a.action_state.held == b.action_state.held &&
               a.action_state.just_pressed == b.action_state.just_pressed &&
               a.action_state.just_released == b.action_state.just_released &&
               a.action_state.repeated == b.action_state.repeated &&
               a.action_state.held_frames == b.action_state.held_frames &&
               float_bits_eq(a.action_state.x, b.action_state.x) &&
               float_bits_eq(a.action_state.y, b.action_state.y) &&
               float_bits_eq(a.action_state.magnitude, b.action_state.magnitude);
    case InputEventKind::CoreEvent:
        if (a.core_event.type != b.core_event.type ||
            a.core_event.payload_size != b.core_event.payload_size) {
            return false;
        }
        return std::memcmp(a.core_event.payload.data(), b.core_event.payload.data(),
                           a.core_event.payload_size) == 0;
    }
    return false;
}

bool input_config_equal(const input::InputConfig& a, const input::InputConfig& b) {
    return float_bits_eq(a.stick_deadzone, b.stick_deadzone) &&
           float_bits_eq(a.stick_outer_deadzone, b.stick_outer_deadzone) &&
           float_bits_eq(a.stick_as_dpad_threshold, b.stick_as_dpad_threshold) &&
           float_bits_eq(a.trigger_deadzone, b.trigger_deadzone) &&
           a.repeat_delay_frames == b.repeat_delay_frames &&
           a.repeat_interval_frames == b.repeat_interval_frames;
}

bool replay_data_equal(const ReplayData& a, const ReplayData& b) {
    const ReplayHeader& ha = a.header;
    const ReplayHeader& hb = b.header;
    if (ha.scenario != hb.scenario ||
        double_bits(ha.fixed_dt) != double_bits(hb.fixed_dt) ||
        ha.max_fixed_steps_per_frame != hb.max_fixed_steps_per_frame ||
        double_bits(ha.max_frame_dt) != double_bits(hb.max_frame_dt) ||
        ha.stop_on_empty_stack != hb.stop_on_empty_stack ||
        !input_config_equal(ha.input_config, hb.input_config) ||
        ha.expected_trace_hash != hb.expected_trace_hash) {
        return false;
    }
    if (a.frames.size() != b.frames.size()) {
        return false;
    }
    for (std::size_t i = 0; i < a.frames.size(); ++i) {
        const ReplayFrame& fa = a.frames[i];
        const ReplayFrame& fb = b.frames[i];
        if (fa.timestamp_ns != fb.timestamp_ns ||
            double_bits(fa.real_dt) != double_bits(fb.real_dt) ||
            fa.paused != fb.paused || fa.events.size() != fb.events.size()) {
            return false;
        }
        for (std::size_t j = 0; j < fa.events.size(); ++j) {
            if (!events_equal(fa.events[j], fb.events[j])) {
                return false;
            }
        }
    }
    return true;
}

struct EventRef {
    std::size_t frame = 0;
    std::size_t event = 0;
};

bool find_event(const ReplayData& data, InputEventKind kind, std::size_t nth, EventRef& out) {
    std::size_t seen = 0;
    for (std::size_t i = 0; i < data.frames.size(); ++i) {
        const ReplayFrame& frame = data.frames[i];
        for (std::size_t j = 0; j < frame.events.size(); ++j) {
            if (frame.events[j].kind == kind) {
                if (seen == nth) {
                    out.frame = i;
                    out.event = j;
                    return true;
                }
                ++seen;
            }
        }
    }
    return false;
}

std::string field_number_replaced(std::string text, const std::string& key,
                                  const std::string& new_value) {
    const std::string needle = "\"" + key + "\":";
    const std::size_t pos = text.find(needle);
    if (pos == std::string::npos) {
        return text;
    }
    const std::size_t start = pos + needle.size();
    std::size_t end = start;
    while (end < text.size() && text[end] != ',' && text[end] != '}' && text[end] != ']') {
        ++end;
    }
    text.replace(start, end - start, new_value);
    return text;
}

std::string replace_first(std::string text, const std::string& from, const std::string& to) {
    const std::size_t pos = text.find(from);
    if (pos != std::string::npos) {
        text.replace(pos, from.size(), to);
    }
    return text;
}

void write_u32_le(std::vector<std::uint8_t>& bytes, std::size_t offset, std::uint32_t value) {
    for (int i = 0; i < 4; ++i) {
        bytes[offset + static_cast<std::size_t>(i)] =
            static_cast<std::uint8_t>((value >> (i * 8)) & 0xFFu);
    }
}

void write_u64_le(std::vector<std::uint8_t>& bytes, std::size_t offset, std::uint64_t value) {
    for (int i = 0; i < 8; ++i) {
        bytes[offset + static_cast<std::size_t>(i)] =
            static_cast<std::uint8_t>((value >> (i * 8)) & 0xFFu);
    }
}

// ---------------------------------------------------------------------------
// Test helpers: custom states / observer / counter
// ---------------------------------------------------------------------------

class NamedState final : public dg::core::State {
public:
    explicit NamedState(std::string name) : name_(std::move(name)) {}
    std::string_view name() const override { return name_; }
    dg::core::EventResult handle_event(dg::core::StateMachine&,
                                       const dg::core::Event& event) override {
        return event.type == 55 ? dg::core::EventResult::Consumed
                                : dg::core::EventResult::PassThrough;
    }
    void render(const dg::core::StateMachine&, dg::core::RenderContext&) const override {}

private:
    std::string name_;
};

struct ObservedTransition {
    dg::core::TransitionKind kind = dg::core::TransitionKind::Pop;
    std::string subject;
    std::string replaced;
    std::size_t before = 0;
    std::size_t after = 0;
    bool rejected = false;
};

class TestObserver final : public dg::core::StateObserver {
public:
    void on_transition(dg::core::StateMachine&, dg::core::TransitionKind kind,
                       const dg::core::State* subject, const dg::core::State* replaced,
                       std::size_t depth_before, std::size_t depth_after,
                       bool rejected) override {
        ObservedTransition t;
        t.kind = kind;
        t.subject = subject != nullptr ? std::string(subject->name()) : "-";
        t.replaced = replaced != nullptr ? std::string(replaced->name()) : "-";
        t.before = depth_before;
        t.after = depth_after;
        t.rejected = rejected;
        transitions.push_back(t);
    }
    void on_event(dg::core::StateMachine&, const dg::core::Event& event, bool consumed,
                  const dg::core::State* last_state) override {
        event_types.push_back(event.type);
        event_consumed.push_back(consumed);
        event_by.push_back(last_state != nullptr ? std::string(last_state->name()) : "-");
    }
    void on_render(dg::core::StateMachine&, const dg::core::State& state,
                   const dg::core::RenderContext&) override {
        renders.push_back(std::string(state.name()));
    }

    std::vector<ObservedTransition> transitions;
    std::vector<dg::core::EventType> event_types;
    std::vector<bool> event_consumed;
    std::vector<std::string> event_by;
    std::vector<std::string> renders;
};

class CounterState final : public dg::core::State {
public:
    explicit CounterState(int* updates) : updates_(updates) {}
    std::string_view name() const override { return "counter"; }
    void update(dg::core::StateMachine&, const dg::core::TickContext&) override {
        ++(*updates_);
    }
    void render(const dg::core::StateMachine&, dg::core::RenderContext&) const override {}

private:
    int* updates_;
};

// ---------------------------------------------------------------------------
// Tests
// ---------------------------------------------------------------------------

void test_sha256_vectors() {
    CHECK(sha256_hex("") ==
          "e3b0c44298fc1c149afbf4c8996fb92427ae41e4649b934ca495991b7852b855");
    CHECK(sha256_hex("abc") ==
          "ba7816bf8f01cfea414140de5dae2223b00361a396177a9cb410ff61f20015ad");
    CHECK(sha256_hex("abcdbcdecdefdefgefghfghighijhijkijkljklmklmnlmnomnopnopq") ==
          "248d6a61d20638b8e5c026930c3e6039a33ce45964ff2167f6ecedd419db06c1");
    Sha256 hasher;
    const std::string chunk(1000, 'a');
    for (int i = 0; i < 1000; ++i) {
        hasher.update(chunk);
    }
    CHECK(hasher.finish_hex() ==
          "cdc76e5c9914fb9281a1c7e284d73e67f1809a48a497200e046d39ccc7112cd0");
    // Incremental updates across block boundaries match one-shot hashing.
    Sha256 split;
    const std::string payload = "The quick brown fox jumps over the lazy dog.";
    split.update(payload.data(), 7);
    split.update(payload.data() + 7, payload.size() - 7);
    CHECK(split.finish_hex() == sha256_hex(payload));
}

void test_state_observer_callbacks() {
    using dg::core::EventResult;
    using dg::core::TransitionKind;
    dg::core::StateMachine machine;
    TestObserver observer;
    machine.set_observer(&observer);
    CHECK(machine.observer() == &observer);

    machine.request_push(std::make_unique<NamedState>("A"));
    CHECK(machine.apply_transitions() == 1);
    machine.request_push(std::make_unique<NamedState>("B"));
    CHECK(machine.apply_transitions() == 1);

    machine.events().push(55);
    CHECK(machine.dispatch_events(0) == 1);
    machine.events().push(56);
    CHECK(machine.dispatch_events(0) == 1);
    CHECK(observer.event_types.size() == 2);
    CHECK(observer.event_consumed.size() == 2);
    if (observer.event_consumed.size() == 2) {
        CHECK(observer.event_consumed[0] == true);
        CHECK(observer.event_consumed[1] == false);
        CHECK(observer.event_by[0] == "B");
        CHECK(observer.event_by[1] == "A");
    }

    CHECK(machine.render(0.5) == true);
    CHECK(observer.renders.size() == 2);
    if (observer.renders.size() == 2) {
        CHECK(observer.renders[0] == "A");
        CHECK(observer.renders[1] == "B");
    }

    machine.request_pop();
    CHECK(machine.apply_transitions() == 1);
    machine.request_replace(std::make_unique<NamedState>("C"));
    CHECK(machine.apply_transitions() == 1);
    machine.request_push(nullptr);
    CHECK(machine.apply_transitions() == 1);
    machine.request_pop();
    CHECK(machine.apply_transitions() == 1);
    machine.request_pop(); // rejected on empty stack
    CHECK(machine.apply_transitions() == 1);

    CHECK(observer.transitions.size() == 7);
    if (observer.transitions.size() == 7) {
        const ObservedTransition& push_a = observer.transitions[0];
        CHECK(push_a.kind == TransitionKind::Push && push_a.subject == "A" &&
              push_a.replaced == "-" && push_a.before == 0 && push_a.after == 1 &&
              !push_a.rejected);
        const ObservedTransition& push_b = observer.transitions[1];
        CHECK(push_b.kind == TransitionKind::Push && push_b.subject == "B" &&
              push_b.before == 1 && push_b.after == 2 && !push_b.rejected);
        const ObservedTransition& pop_b = observer.transitions[2];
        CHECK(pop_b.kind == TransitionKind::Pop && pop_b.subject == "B" &&
              pop_b.before == 2 && pop_b.after == 1 && !pop_b.rejected);
        const ObservedTransition& replace = observer.transitions[3];
        CHECK(replace.kind == TransitionKind::Replace && replace.subject == "C" &&
              replace.replaced == "A" && replace.before == 1 && replace.after == 1 &&
              !replace.rejected);
        const ObservedTransition& rejected_push = observer.transitions[4];
        CHECK(rejected_push.kind == TransitionKind::Push &&
              rejected_push.subject == "-" && rejected_push.rejected);
        const ObservedTransition& pop_c = observer.transitions[5];
        CHECK(pop_c.kind == TransitionKind::Pop && pop_c.subject == "C" &&
              pop_c.before == 1 && pop_c.after == 0 && !pop_c.rejected);
        const ObservedTransition& rejected_pop = observer.transitions[6];
        CHECK(rejected_pop.kind == TransitionKind::Pop &&
              rejected_pop.subject == "-" && rejected_pop.rejected);
    }

    // Clear emits one callback per popped state, top -> bottom.
    machine.request_push(std::make_unique<NamedState>("D"));
    CHECK(machine.apply_transitions() == 1);
    machine.request_push(std::make_unique<NamedState>("E"));
    CHECK(machine.apply_transitions() == 1);
    machine.render(1.0);
    CHECK(observer.renders.size() == 4);
    if (observer.renders.size() == 4) {
        CHECK(observer.renders[2] == "D");
        CHECK(observer.renders[3] == "E");
    }
    machine.request_clear();
    CHECK(machine.apply_transitions() == 1);
    CHECK(machine.empty());
    CHECK(observer.transitions.size() == 11);
    if (observer.transitions.size() == 11) {
        const ObservedTransition& push_d = observer.transitions[7];
        CHECK(push_d.kind == TransitionKind::Push && push_d.subject == "D" &&
              push_d.before == 0 && push_d.after == 1);
        const ObservedTransition& push_e = observer.transitions[8];
        CHECK(push_e.kind == TransitionKind::Push && push_e.subject == "E" &&
              push_e.before == 1 && push_e.after == 2);
        const ObservedTransition& clear_e = observer.transitions[9];
        CHECK(clear_e.kind == TransitionKind::Clear && clear_e.subject == "E" &&
              clear_e.before == 2 && clear_e.after == 1 && !clear_e.rejected);
        const ObservedTransition& clear_d = observer.transitions[10];
        CHECK(clear_d.kind == TransitionKind::Clear && clear_d.subject == "D" &&
              clear_d.before == 1 && clear_d.after == 0 && !clear_d.rejected);
    }
    machine.set_observer(nullptr);
    CHECK(machine.observer() == nullptr);
}

void test_boot_flow_record_and_replay() {
    BootFlowRecordResult rec = record_boot_flow_scenario();
    CHECK_MSG(rec.ok, rec.error);
    if (!rec.ok) {
        return;
    }
    CHECK(rec.frames == 132);
    CHECK(rec.data.frames.size() == 132);
    CHECK(rec.data.event_count() == 116);
    CHECK(rec.live_trace_hash.size() == 64);
    CHECK(rec.data.header.expected_trace_hash == rec.live_trace_hash);
    CHECK(rec.data.header.scenario == "boot_flow");
    CHECK(rec.quit_requested);
    CHECK(rec.stack_empty);
    CHECK(!rec.trace_text.empty());
    CHECK(rec.ticks == 695);
    CHECK(rec.events_dispatched == 21);
    CHECK(rec.transitions_applied == 8);
    CHECK(rec.renders == 125);

    const std::string& trace = rec.trace_text;
    auto has = [&trace](const std::string& needle) {
        return trace.find(needle) != std::string::npos;
    };
    CHECK(has("HDR trace=1 format=1 scenario=boot_flow"));
    CHECK(has("FB frame=0 "));
    CHECK(has("FE frame=131 "));
    CHECK(has("TXN frame=1 kind=Push subject=boot_checks replaced=- depth=0->1"));
    // fix01 / original p49+a34 fresh-launch order: language_select ->
    // boot_notice -> splash -> boot_logo -> title (all user-gated).
    CHECK(has("kind=Replace subject=loading replaced=boot_checks"));
    CHECK(has("kind=Replace subject=language_select replaced=loading"));
    CHECK(has("kind=Replace subject=boot_notice replaced=language_select"));
    CHECK(has("kind=Replace subject=splash replaced=boot_notice"));
    CHECK(has("kind=Replace subject=boot_logo replaced=splash"));
    CHECK(has("kind=Replace subject=title replaced=boot_logo"));
    CHECK(has("TXN frame=128 kind=Clear subject=title"));
    CHECK(has("state=language_select"));
    CHECK(has("state=boot_notice"));
    CHECK(has("state=splash"));
    CHECK(has("state=boot_logo"));
    CHECK(has("state=title"));
    CHECK(has("kind=action_set set=SearchControls"));
    CHECK(has("kind=action_set set=GameControls"));
    CHECK(has("action=MoveStick"));
    CHECK(has("action=CameraStick"));
    CHECK(has("kind=gamepad"));
    CHECK(has("kind=keyboard"));
    CHECK(has("kind=logical"));
    CHECK(has("paused=1"));
    CHECK(has("dropped=4"));
    CHECK(has("EVT frame=2 type=10 "));    // early Confirm in loading (pass-through)
    CHECK(has("EVT frame=16 type=10 "));   // language_select Confirm -> boot_notice
    CHECK(has("EVT frame=18 type=10 "));   // notice early Confirm ignored (<0.5 s)
    CHECK(has("EVT frame=65 type=10 "));   // notice Confirm after 6.0 s wait -> splash
    CHECK(has("EVT frame=67 type=10 "));   // splash early Confirm ignored (<4.0 s)
    CHECK(has("EVT frame=101 type=10 "));  // splash Confirm after lead-in -> boot_logo
    CHECK(has("EVT frame=103 type=10 "));  // logo early Confirm ignored (<0.5 s)
    CHECK(has("EVT frame=112 type=10 "));  // logo Confirm -> flow saved, title
    CHECK(has("END frames=132 "));

    BootFlowReplayResult rep = replay_boot_flow_scenario(rec.data);
    CHECK_MSG(rep.ok, rep.error);
    CHECK(rep.hash_matches);
    CHECK(rep.actual_trace_hash == rec.live_trace_hash);
    CHECK(rep.trace_text == rec.trace_text);
    CHECK(rep.frames == rec.frames);
    CHECK(rep.ticks == rec.ticks);
    CHECK(rep.events_dispatched == rec.events_dispatched);
    CHECK(rep.transitions_applied == rec.transitions_applied);
    CHECK(rep.renders == rec.renders);
    CHECK(rep.simulated_time == rec.simulated_time);
    CHECK(rep.quit_requested);
    CHECK(rep.stack_empty);

    // Re-recording the same timeline is bit-deterministic.
    BootFlowRecordResult rec2 = record_boot_flow_scenario();
    CHECK_MSG(rec2.ok, rec2.error);
    CHECK(rec2.live_trace_hash == rec.live_trace_hash);
    CHECK(replay_data_equal(rec2.data, rec.data));
    CHECK(rec2.trace_text == rec.trace_text);
}

void test_binary_codec_roundtrip() {
    BootFlowRecordResult rec = record_boot_flow_scenario();
    CHECK_MSG(rec.ok, rec.error);
    if (!rec.ok) {
        return;
    }
    std::string err;
    const std::vector<std::uint8_t> bytes = encode_replay_binary(rec.data, &err);
    CHECK_MSG(!bytes.empty(), err);
    CHECK(bytes.size() > 100);
    if (bytes.size() >= 4) {
        CHECK(std::memcmp(bytes.data(), "DGRP", 4) == 0);
    }
    ReplayLoadResult loaded = decode_replay_binary(bytes);
    CHECK_MSG(loaded.ok, loaded.error);
    if (loaded.ok) {
        CHECK(replay_data_equal(loaded.data, rec.data));
        std::string err2;
        const std::vector<std::uint8_t> bytes2 = encode_replay_binary(loaded.data, &err2);
        CHECK_MSG(!bytes2.empty(), err2);
        CHECK(bytes2 == bytes);
        BootFlowReplayResult rep = replay_boot_flow_scenario(loaded.data);
        CHECK_MSG(rep.ok, rep.error);
        CHECK(rep.actual_trace_hash == rec.live_trace_hash);
        CHECK(rep.trace_text == rec.trace_text);
    }
    // Model-level validation rejects invalid data before encoding.
    ReplayData invalid = rec.data;
    invalid.header.fixed_dt = 0.0;
    err.clear();
    CHECK(encode_replay_binary(invalid, &err).empty());
    CHECK(!err.empty());
    CHECK(detect_replay_format(bytes) == ReplayFormat::Binary);
}

void test_json_codec_roundtrip() {
    BootFlowRecordResult rec = record_boot_flow_scenario();
    CHECK_MSG(rec.ok, rec.error);
    if (!rec.ok) {
        return;
    }
    std::string err;
    const std::string json = encode_replay_json(rec.data, &err);
    CHECK_MSG(!json.empty(), err);
    CHECK(json.rfind("{\"format\":\"dg-replay\",\"version\":1,", 0) == 0);
    CHECK(json.find('\n') == std::string::npos);
    ReplayLoadResult loaded = decode_replay_json(json);
    CHECK_MSG(loaded.ok, loaded.error);
    if (loaded.ok) {
        CHECK(replay_data_equal(loaded.data, rec.data));
        std::string err2;
        const std::string json2 = encode_replay_json(loaded.data, &err2);
        CHECK_MSG(!json2.empty(), err2);
        CHECK(json2 == json);
        BootFlowReplayResult rep = replay_boot_flow_scenario(loaded.data);
        CHECK_MSG(rep.ok, rep.error);
        CHECK(rep.actual_trace_hash == rec.live_trace_hash);
        CHECK(rep.trace_text == rec.trace_text);
    }
    // Whitespace around and inside the document is accepted.
    ReplayLoadResult spaced = decode_replay_json(" \n\t" + json + "\r\n");
    CHECK_MSG(spaced.ok, spaced.error);
    if (spaced.ok) {
        CHECK(replay_data_equal(spaced.data, rec.data));
    }
    // Non-finite values cannot be represented as valid replay JSON.
    ReplayData invalid = rec.data;
    invalid.header.fixed_dt = std::numeric_limits<double>::quiet_NaN();
    err.clear();
    CHECK(encode_replay_json(invalid, &err).empty());
    CHECK(!err.empty());
}

void test_dt_mapping_ticks_pause_and_runtime_pause() {
    ReplayHeader header;
    header.scenario = "dt_map";
    header.fixed_dt = 1.0 / 60.0;
    header.max_fixed_steps_per_frame = 4;
    header.max_frame_dt = 0.1;
    header.stop_on_empty_stack = true;
    header.expected_trace_hash.clear();

    ReplayRecorder rec(header);
    std::uint64_t ts = 0;
    auto add_frame = [&](double dt, bool paused, std::uint64_t step_ns = 1000000u) {
        const std::uint64_t idx = rec.frame_count();
        CHECK(rec.begin_frame(ts, dt, paused));
        CHECK(rec.frame_count() == idx);
        CHECK(rec.end_frame());
        CHECK(rec.frame_count() == idx + 1);
        ts += step_ns;
    };
    add_frame(0.010, false); // 0 ticks (below one step)
    add_frame(0.010, false); // 1 tick
    add_frame(0.050, false); // 3 ticks
    add_frame(0.250, false); // clamped to 0.1 -> 4 ticks (cap), 2 dropped
    add_frame(0.200, true);  // recorded pause: no advance
    add_frame(0.002, false); // 0 ticks, rendered

    ReplayData data = rec.data();
    std::string validation;
    CHECK_MSG(validate_replay(data, &validation), validation);

    int updates = 0;
    {
        dg::core::StateMachine machine;
        machine.request_push(std::make_unique<CounterState>(&updates));
        ReplayPlayer player(data, machine);
        CHECK_MSG(player.ok(), player.error());
        player.pause();
        CHECK(player.paused());
        CHECK(player.step_frame()); // runtime pause consumes nothing
        CHECK(player.frame_index() == 0);
        CHECK(player.play()); // still runtime paused, no progress
        CHECK(player.frame_index() == 0);
        player.resume();
        CHECK(!player.paused());
        while (!player.at_end()) {
            CHECK(player.step_frame());
        }
        CHECK(player.at_end());
        const std::string& hash = player.trace_hash();
        CHECK(hash.size() == 64);
        CHECK(player.ok());
        CHECK(player.hash_matches()); // no expected hash recorded -> no mismatch
        CHECK(updates == 8);
        CHECK(machine.tick_index() == 8);
        CHECK(player.loop().stats().ticks == 8);
        CHECK(player.loop().stats().dropped_steps == 2);
        CHECK(player.loop().stats().frames == 5);
        CHECK(player.loop().stats().renders == 5);
        CHECK(!player.step_frame()); // at end, ok() still true
        CHECK(player.ok());

        const std::string& trace = player.trace().text();
        auto has = [&trace](const std::string& needle) {
            return trace.find(needle) != std::string::npos;
        };
        CHECK(has("FE frame=0 advanced=1 ticks=0 dropped=0 rendered=0"));
        CHECK(has("FE frame=1 advanced=1 ticks=1 dropped=0 rendered=1"));
        CHECK(has("FE frame=2 advanced=1 ticks=3 dropped=0 rendered=1"));
        CHECK(has("FE frame=3 advanced=1 ticks=4 dropped=2 rendered=1"));
        CHECK(has("FE frame=4 advanced=0 ticks=0 dropped=0 rendered=0"));
        CHECK(has("FE frame=5 advanced=1 ticks=0 dropped=0 rendered=1"));
        CHECK(has("END frames=6 ticks=8 events=0 transitions=1 state_renders=4"));

        // Stepping with runtime pause mid-play produces identical trace.
        int updates2 = 0;
        dg::core::StateMachine machine2;
        machine2.request_push(std::make_unique<CounterState>(&updates2));
        ReplayPlayer player2(data, machine2);
        CHECK(player2.play(2));
        CHECK(player2.frame_index() == 2);
        player2.pause();
        CHECK(player2.play());
        CHECK(player2.frame_index() == 2);
        player2.resume();
        CHECK(player2.play());
        CHECK(player2.at_end());
        CHECK(updates2 == 8);
        CHECK(player2.trace_hash() == hash);
        CHECK(player2.trace().text() == trace);
    }

    // Wrong expected hash: execution ok, hash_matches false.
    ReplayData wrong_hash = data;
    wrong_hash.header.expected_trace_hash = std::string(64, '0');
    CHECK(validate_replay(wrong_hash, &validation));
    int updates3 = 0;
    dg::core::StateMachine machine3;
    machine3.request_push(std::make_unique<CounterState>(&updates3));
    ReplayPlayer player3(wrong_hash, machine3);
    CHECK(player3.play());
    const std::string hash3 = player3.trace_hash();
    CHECK(hash3.size() == 64);
    CHECK(player3.ok());
    CHECK(!player3.hash_matches());
}

void test_low_level_recorder_rules() {
    ReplayHeader header;
    header.scenario = "low_level";
    ReplayRecorder rec(header);
    CHECK(rec.header().scenario == "low_level");
    CHECK(rec.set_scenario("abc_1.2:3/4"));
    CHECK(rec.header().scenario == "abc_1.2:3/4");
    CHECK(!rec.set_scenario("bad scenario"));
    CHECK(!rec.set_scenario(std::string(129, 'a')));
    CHECK(!rec.set_expected_trace_hash("XYZ"));
    CHECK(rec.set_expected_trace_hash(std::string(64, 'a')));
    CHECK(rec.set_expected_trace_hash(""));

    // Event/frame lifecycle errors.
    CHECK(!rec.add_event(InputEvent::make_keyboard(0, 0)));
    CHECK(!rec.end_frame());
    CHECK(!rec.begin_frame(0, -0.1));
    CHECK(!rec.begin_frame(0, std::numeric_limits<double>::quiet_NaN()));
    CHECK(!rec.in_frame());
    CHECK(!rec.last_error().empty());

    CHECK(rec.begin_frame(100, 0.016));
    CHECK(rec.in_frame());
    CHECK(!rec.begin_frame(200, 0.016)); // already in frame
    CHECK(!rec.add_event(InputEvent::make_keyboard(99, 1))); // precedes frame
    CHECK(rec.add_event(InputEvent::make_keyboard(100, 1)));
    CHECK(!rec.add_event(InputEvent::make_keyboard(99, 0))); // regresses
    CHECK(rec.add_event(InputEvent::make_action_set(101, input::ActionSetId::SearchControls)));
    core::Event core_event = core::Event::make(1234, std::uint32_t{0x11223344u});
    core_event.timestamp_ns = 103;
    CHECK(rec.add_event(InputEvent::make_core_event(102, core_event)));
    CHECK(rec.add_event(InputEvent::make_logical(104, input::LogicalAction::Confirm,
                                                 input::ActionSetId::SearchControls,
                                                 input::ActionState{true, true, false, false, 1,
                                                                    0.0f, 0.0f, 0.0f})));
    std::string err;
    CHECK(rec.encode_binary(&err).empty()); // frame still open
    CHECK(!err.empty());
    CHECK(rec.encode_json(&err).empty());
    CHECK(!rec.save_file("unused.dgrp", ReplayFormat::Binary, &err));
    CHECK(rec.end_frame());
    CHECK(rec.frame_count() == 1);

    // Non-decreasing timestamps and cross-frame event timestamp enforcement.
    CHECK(!rec.begin_frame(50, 0.016)); // frame timestamp regresses
    CHECK(rec.begin_frame(100, 0.016));
    CHECK(rec.frame_count() == 1);
    CHECK(!rec.add_event(InputEvent::make_keyboard(101, 2))); // < last event ts 104
    CHECK(rec.add_event(InputEvent::make_keyboard(104, 2)));
    CHECK(rec.end_frame());
    CHECK(rec.begin_frame(105, 0.016));
    CHECK(rec.frame_count() == 2);
    CHECK(rec.add_event(InputEvent::make_keyboard(105, 3)));
    CHECK(rec.end_frame());
    CHECK(rec.frame_count() == 3);

    const ReplayData data = rec.data();
    CHECK(data.frames.size() == 3);
    CHECK(data.frames[0].events.size() == 4);
    CHECK(data.frames[0].events[2].kind == InputEventKind::CoreEvent);
    CHECK(data.frames[0].events[2].core_event.type == 1234);
    CHECK(data.frames[0].events[2].core_event.payload_size == 4);
    if (data.frames[0].events[2].core_event.payload_size == 4) {
        CHECK(data.frames[0].events[2].core_event.payload[0] == 0x44);
        CHECK(data.frames[0].events[2].core_event.payload[3] == 0x11);
    }
    std::string validation;
    CHECK_MSG(validate_replay(data, &validation), validation);

    // Core event survives binary and JSON roundtrips.
    const std::vector<std::uint8_t> bytes = rec.encode_binary(&err);
    CHECK_MSG(!bytes.empty(), err);
    ReplayLoadResult loaded_bin = decode_replay_binary(bytes);
    CHECK_MSG(loaded_bin.ok, loaded_bin.error);
    if (loaded_bin.ok) {
        CHECK(replay_data_equal(loaded_bin.data, data));
    }
    const std::string json = rec.encode_json(&err);
    CHECK_MSG(!json.empty(), err);
    ReplayLoadResult loaded_json = decode_replay_json(json);
    CHECK_MSG(loaded_json.ok, loaded_json.error);
    if (loaded_json.ok) {
        CHECK(replay_data_equal(loaded_json.data, data));
    }

    // record_raw_input dedups unchanged snapshots; logical changes emit events.
    ReplayRecorder rec2(header);
    CHECK(rec2.begin_frame(1000, 0.016));
    input::RawInputFrame raw{};
    rec2.record_raw_input(raw, 1000); // zero -> zero: no events
    CHECK(rec2.data().frames.empty()); // committed only on end_frame
    input::RawInputFrame raw_key{};
    raw_key.keyboard.set(input::Key::A);
    rec2.record_raw_input(raw_key, 1001);
    rec2.record_raw_input(raw_key, 1002); // no change
    input::RawInputFrame raw_pad = raw_key;
    raw_pad.gamepad.connected = true;
    raw_pad.gamepad.left_stick = input::Stick{0.5f, -0.25f};
    raw_pad.gamepad.left_trigger = 0.25f;
    raw_pad.gamepad.right_trigger = 0.75f;
    rec2.record_raw_input(raw_pad, 1003);
    CHECK(rec2.end_frame());
    CHECK(rec2.frame_count() == 1);
    // Two raw events staged in pending frame were committed together.
    ReplayData raw_only = rec2.data();
    CHECK(raw_only.frames[0].events.size() == 2);
    if (raw_only.frames[0].events.size() == 2) {
        CHECK(raw_only.frames[0].events[0].kind == InputEventKind::RawKeyboard);
        CHECK(raw_only.frames[0].events[0].keyboard_bits == input::key_bit(input::Key::A));
        CHECK(raw_only.frames[0].events[1].kind == InputEventKind::RawGamepad);
        CHECK(raw_only.frames[0].events[1].gamepad.connected);
    }

    ReplayRecorder rec3(header);
    CHECK(rec3.begin_frame(0, 0.016));
    rec3.record_raw_input(input::RawInputFrame{}, 0); // emits nothing
    input::FrameState previous{};
    input::FrameState current{};
    const std::size_t confirm_idx = input::logical_action_index(input::LogicalAction::Confirm);
    current.actions[confirm_idx].held = true;
    current.actions[confirm_idx].just_pressed = true;
    current.actions[confirm_idx].held_frames = 1;
    const std::uint32_t mask = rec3.record_logical_changes(previous, current, 0);
    CHECK(mask == (std::uint32_t{1} << confirm_idx));
    CHECK(rec3.record_logical_changes(current, current, 0) == 0);
    CHECK(rec3.end_frame());
    CHECK(rec3.data().frames[0].events.size() == 1);
    if (!rec3.data().frames[0].events.empty()) {
        const InputEvent& ev = rec3.data().frames[0].events[0];
        CHECK(ev.kind == InputEventKind::LogicalAction);
        CHECK(ev.logical_action == input::LogicalAction::Confirm);
        CHECK(ev.action_state.held && ev.action_state.just_pressed);
        CHECK(ev.action_state.held_frames == 1);
    }
}

void test_malformed_inputs() {
    BootFlowRecordResult rec = record_boot_flow_scenario();
    CHECK_MSG(rec.ok, rec.error);
    if (!rec.ok) {
        return;
    }
    std::string err;
    const std::vector<std::uint8_t> valid_bin = encode_replay_binary(rec.data, &err);
    CHECK_MSG(!valid_bin.empty(), err);
    const std::size_t fixed_dt_off = 10 + rec.data.header.scenario.size();

    auto expect_bin_fail = [&](const std::vector<std::uint8_t>& bytes, const char* label) {
        ReplayLoadResult r = decode_replay_binary(bytes);
        CHECK_MSG(!r.ok, label);
        CHECK_MSG(!r.error.empty(), label);
    };

    expect_bin_fail({}, "empty binary");
    expect_bin_fail({0x44, 0x47, 0x52}, "short magic");
    {
        std::vector<std::uint8_t> bad = valid_bin;
        bad[0] = 'X';
        expect_bin_fail(bad, "bad magic");
    }
    {
        // Every proper prefix is truncated and must fail.
        const std::size_t cuts[] = {0, 1, 3, 4, 5, 7, 8, 9, 10, 20, 22,
                                    fixed_dt_off + 3, valid_bin.size() / 3,
                                    valid_bin.size() / 2, valid_bin.size() - 9,
                                    valid_bin.size() - 8, valid_bin.size() - 1};
        for (std::size_t cut : cuts) {
            if (cut < valid_bin.size()) {
                std::vector<std::uint8_t> prefix(valid_bin.begin(),
                                                 valid_bin.begin() +
                                                     static_cast<std::ptrdiff_t>(cut));
                expect_bin_fail(prefix, "truncated binary");
            }
        }
    }
    {
        std::vector<std::uint8_t> bad = valid_bin;
        bad.push_back(0);
        expect_bin_fail(bad, "trailing byte");
    }
    {
        std::vector<std::uint8_t> bad = valid_bin;
        bad[4] = 2; // version = 2
        expect_bin_fail(bad, "unsupported version");
    }
    {
        std::vector<std::uint8_t> bad = valid_bin;
        bad[6] = 1; // reserved != 0
        expect_bin_fail(bad, "reserved nonzero");
    }
    {
        std::vector<std::uint8_t> bad = valid_bin;
        write_u64_le(bad, fixed_dt_off,
                     double_bits(std::numeric_limits<double>::quiet_NaN()));
        expect_bin_fail(bad, "header fixed_dt NaN");
    }
    {
        std::vector<std::uint8_t> bad = valid_bin;
        write_u32_le(bad, fixed_dt_off + 8, 0); // max_fixed_steps_per_frame
        expect_bin_fail(bad, "header max fixed steps 0");
    }
    {
        std::vector<std::uint8_t> bad = valid_bin;
        bad.back() ^= 0xFFu; // corrupt end marker
        expect_bin_fail(bad, "corrupt end marker");
    }
    {
        std::vector<std::uint8_t> bad = valid_bin;
        bad[bad.size() - 9] ^= 0x01u; // flip a body byte -> CRC mismatch
        ReplayLoadResult r = decode_replay_binary(bad);
        CHECK(!r.ok);
        CHECK(r.error.find("CRC") != std::string::npos);
    }
    {
        // Valid empty replay (no frames, no expected hash) roundtrips.
        ReplayData empty;
        empty.header.scenario = "empty";
        const std::vector<std::uint8_t> bytes = encode_replay_binary(empty, &err);
        CHECK_MSG(!bytes.empty(), err);
        ReplayLoadResult r = decode_replay_binary(bytes);
        CHECK_MSG(r.ok, r.error);
        if (r.ok) {
            CHECK(r.data.frames.empty());
            CHECK(r.data.header.scenario == "empty");
            CHECK(r.data.header.expected_trace_hash.empty());
        }
    }

    // JSON syntax / strictness / semantics.
    ReplayData minimal;
    minimal.header.scenario = "x";
    const std::string minimal_json = encode_replay_json(minimal, &err);
    CHECK_MSG(!minimal_json.empty(), err);
    ReplayLoadResult min_loaded = decode_replay_json(minimal_json);
    CHECK_MSG(min_loaded.ok, min_loaded.error);
    const std::string marker = "\"frames\":[";
    const std::size_t marker_pos = minimal_json.find(marker);
    CHECK(marker_pos != std::string::npos);
    const std::string prefix = minimal_json.substr(0, marker_pos + marker.size());
    auto with_frames = [&prefix](const std::string& frames) {
        return prefix + frames + "]}";
    };
    const std::string valid_frame =
        "{\"t_ns\":0,\"real_dt\":0,\"paused\":false,\"events\":[]}";
    {
        ReplayLoadResult ok_empty = decode_replay_json(with_frames(""));
        CHECK_MSG(ok_empty.ok, ok_empty.error);
        ReplayLoadResult ok_one = decode_replay_json(with_frames(valid_frame));
        CHECK_MSG(ok_one.ok, ok_one.error);
    }

    auto expect_json_fail = [&](const std::string& text, const char* label) {
        ReplayLoadResult r = decode_replay_json(text);
        CHECK_MSG(!r.ok, label);
        CHECK_MSG(!r.error.empty(), label);
    };
    expect_json_fail("", "empty json");
    expect_json_fail("{", "unterminated object");
    expect_json_fail("[]", "root array");
    expect_json_fail("null", "root null");
    expect_json_fail(minimal_json + " x", "trailing data");
    expect_json_fail(minimal_json.substr(0, minimal_json.size() / 2), "truncated json");
    expect_json_fail(replace_first(minimal_json, "\"format\":\"dg-replay\"",
                                   "\"format\":\"dg-replay\",\"format\":\"dg-replay\""),
                     "duplicate root key");
    expect_json_fail(replace_first(minimal_json, "\"format\":\"dg-replay\"",
                                   "\"format\":\"dg-replay\",\"extra\":1"),
                     "unknown root key");
    expect_json_fail(replace_first(minimal_json, "\"format\":\"dg-replay\"",
                                   "\"format\":\"other\""),
                     "wrong format name");
    expect_json_fail(replace_first(minimal_json, "\"version\":1", "\"version\":2"),
                     "wrong json version");
    expect_json_fail(replace_first(minimal_json, "\"version\":1", "\"version\":01"),
                     "leading zero number");
    expect_json_fail(field_number_replaced(minimal_json, "fixed_dt", "-1"),
                     "negative fixed_dt");
    expect_json_fail(field_number_replaced(minimal_json, "fixed_dt", "0"),
                     "zero fixed_dt");
    expect_json_fail(field_number_replaced(minimal_json, "fixed_dt", "1e999"),
                     "infinite fixed_dt");
    expect_json_fail(field_number_replaced(minimal_json, "max_fixed_steps_per_frame", "0"),
                     "max fixed steps 0");
    expect_json_fail(field_number_replaced(minimal_json, "max_fixed_steps_per_frame", "-2"),
                     "negative max fixed steps");
    expect_json_fail(field_number_replaced(minimal_json, "max_frame_dt", "-0.5"),
                     "negative max_frame_dt");
    expect_json_fail(field_number_replaced(minimal_json, "stick_deadzone", "1.5"),
                     "deadzone above 1");
    expect_json_fail(field_number_replaced(minimal_json, "repeat_delay_frames", "1000001"),
                     "repeat delay too large");
    expect_json_fail(replace_first(minimal_json, "\"expected_trace_hash\":\"\"",
                                   "\"expected_trace_hash\":\"ABC\""),
                     "bad expected hash");

    // Frame/event semantic validation through strict JSON decode.
    expect_json_fail(with_frames("{\"t_ns\":0,\"real_dt\":-0.5,\"paused\":false,\"events\":[]}"),
                     "negative real_dt");
    expect_json_fail(with_frames("{\"t_ns\":0,\"real_dt\":0,\"paused\":false,\"events\":[]},"
                                 "{\"t_ns\":0,\"real_dt\":0,}"),
                     "trailing comma in frame");
    expect_json_fail(with_frames("{\"t_ns\":10,\"real_dt\":0,\"paused\":false,\"events\":[]},"
                                 "{\"t_ns\":5,\"real_dt\":0,\"paused\":false,\"events\":[]}"),
                     "frame timestamp regresses");
    expect_json_fail(with_frames("{\"t_ns\":0,\"real_dt\":0,\"paused\":false,\"events\":["
                                 "{\"t_ns\":5,\"kind\":\"keyboard\",\"bits\":0},"
                                 "{\"t_ns\":4,\"kind\":\"keyboard\",\"bits\":0}]}"),
                     "event timestamp regresses");
    expect_json_fail(with_frames("{\"t_ns\":10,\"real_dt\":0,\"paused\":false,\"events\":["
                                 "{\"t_ns\":9,\"kind\":\"keyboard\",\"bits\":0}]}"),
                     "event precedes frame");
    expect_json_fail(with_frames("{\"t_ns\":0,\"real_dt\":0,\"paused\":false,\"events\":["
                                 "{\"t_ns\":0,\"kind\":\"keyboard\",\"bits\":1099511627776}]}"),
                     "keyboard bit above key count");
    expect_json_fail(with_frames("{\"t_ns\":0,\"real_dt\":0,\"paused\":false,\"events\":["
                                 "{\"t_ns\":0,\"kind\":\"keyboard\",\"bits\":-1}]}"),
                     "negative keyboard bits");
    expect_json_fail(with_frames("{\"t_ns\":0,\"real_dt\":0,\"paused\":false,\"events\":["
                                 "{\"t_ns\":0,\"kind\":\"keyboard\"}]}"),
                     "missing keyboard bits key");
    expect_json_fail(with_frames("{\"t_ns\":0,\"real_dt\":0,\"paused\":false,\"events\":["
                                 "{\"t_ns\":0,\"kind\":\"keyboard\",\"bits\":0,\"extra\":1}]}"),
                     "unknown event key");
    expect_json_fail(with_frames("{\"t_ns\":0,\"real_dt\":0,\"paused\":false,\"events\":["
                                 "{\"t_ns\":0,\"kind\":\"mystery\"}]}"),
                     "unknown event kind");
    expect_json_fail(with_frames("{\"t_ns\":0,\"real_dt\":0,\"paused\":false,\"events\":["
                                 "{\"t_ns\":0,\"kind\":\"action_set\",\"set\":\"Bogus\"}]}"),
                     "bad action set name");
    expect_json_fail(with_frames("{\"t_ns\":0,\"real_dt\":0,\"paused\":false,\"events\":["
                                 "{\"t_ns\":0,\"kind\":\"gamepad\",\"buttons\":0,\"lx\":2.0,"
                                 "\"ly\":0,\"rx\":0,\"ry\":0,\"lt\":0,\"rt\":0,"
                                 "\"connected\":false}]}"),
                     "gamepad stick out of range");
    expect_json_fail(with_frames("{\"t_ns\":0,\"real_dt\":0,\"paused\":false,\"events\":["
                                 "{\"t_ns\":0,\"kind\":\"gamepad\",\"buttons\":0,\"lx\":0,"
                                 "\"ly\":0,\"rx\":0,\"ry\":0,\"lt\":0,\"rt\":0,"
                                 "\"connected\":1}]}"),
                     "gamepad connected wrong type");
    expect_json_fail(with_frames("{\"t_ns\":0,\"real_dt\":0,\"paused\":false,\"events\":["
                                 "{\"t_ns\":0,\"kind\":\"logical\",\"action\":\"Nope\","
                                 "\"set\":\"GameControls\",\"held\":false,\"just_pressed\":false,"
                                 "\"just_released\":false,\"repeated\":false,\"held_frames\":0,"
                                 "\"x\":0,\"y\":0,\"magnitude\":0}]}"),
                     "unknown logical action name");
    expect_json_fail(with_frames("{\"t_ns\":0,\"real_dt\":0,\"paused\":false,\"events\":["
                                 "{\"t_ns\":0,\"kind\":\"core_event\",\"type\":0,"
                                 "\"payload\":\"\"}]}"),
                     "core event type zero");
    expect_json_fail(with_frames("{\"t_ns\":0,\"real_dt\":0,\"paused\":false,\"events\":["
                                 "{\"t_ns\":0,\"kind\":\"core_event\",\"type\":10,"
                                 "\"payload\":\"abc\"}]}"),
                     "core event odd payload hex");
    expect_json_fail(with_frames("{,}"), "invalid frame object");

    // Direct model validation checks (used by encoders and player).
    auto expect_invalid_model = [&](const ReplayData& data, const char* label) {
        std::string e;
        const bool ok = validate_replay(data, &e);
        CHECK_MSG(!ok, label);
        CHECK_MSG(!e.empty(), label);
    };
    const ReplayData& base = rec.data;
    {
        ReplayData d = base;
        d.header.scenario = "bad scenario";
        expect_invalid_model(d, "scenario space");
    }
    {
        ReplayData d = base;
        d.header.scenario = std::string(129, 'a');
        expect_invalid_model(d, "scenario too long");
    }
    {
        ReplayData d = base;
        d.header.fixed_dt = std::numeric_limits<double>::quiet_NaN();
        expect_invalid_model(d, "fixed_dt NaN");
    }
    {
        ReplayData d = base;
        d.header.fixed_dt = 11.0;
        expect_invalid_model(d, "fixed_dt too large");
    }
    {
        ReplayData d = base;
        d.header.max_fixed_steps_per_frame = 1025;
        expect_invalid_model(d, "max steps too large");
    }
    {
        ReplayData d = base;
        d.header.max_frame_dt = std::numeric_limits<double>::infinity();
        expect_invalid_model(d, "max_frame_dt infinite");
    }
    {
        ReplayData d = base;
        d.header.max_frame_dt = 61.0;
        expect_invalid_model(d, "max_frame_dt too large");
    }
    {
        ReplayData d = base;
        d.header.input_config.stick_deadzone = std::numeric_limits<float>::quiet_NaN();
        expect_invalid_model(d, "stick_deadzone NaN");
    }
    {
        ReplayData d = base;
        d.header.input_config.trigger_deadzone = 1.01f;
        expect_invalid_model(d, "trigger_deadzone > 1");
    }
    {
        ReplayData d = base;
        d.header.input_config.repeat_interval_frames = 1000001;
        expect_invalid_model(d, "repeat interval too large");
    }
    {
        ReplayData d = base;
        d.header.expected_trace_hash = std::string(64, 'A');
        expect_invalid_model(d, "expected hash uppercase");
    }
    {
        ReplayData d = base;
        d.header.expected_trace_hash = std::string(63, 'a');
        expect_invalid_model(d, "expected hash too short");
    }
    {
        ReplayData d = base;
        d.frames[1].real_dt = std::numeric_limits<double>::quiet_NaN();
        expect_invalid_model(d, "frame real_dt NaN");
    }
    {
        ReplayData d = base;
        d.frames[1].real_dt = -0.0001;
        expect_invalid_model(d, "frame real_dt negative");
    }
    {
        ReplayData d = base;
        CHECK(d.frames.size() > 5);
        d.frames[5].timestamp_ns = d.frames[4].timestamp_ns - 1;
        expect_invalid_model(d, "frame timestamp regress");
    }
    {
        ReplayData d = base;
        d.frames[0].events.push_back(InputEvent::make_core_event(0, core::Event{}));
        expect_invalid_model(d, "core event type 0 in model");
    }
    {
        ReplayData d = base;
        InputEvent ce = InputEvent::make_core_event(
            0, core::Event::make(10, std::uint32_t{0}));
        ce.core_event.payload_size = 33;
        d.frames[0].events.push_back(ce);
        expect_invalid_model(d, "core event payload > 32");
    }
    {
        ReplayData d = base;
        ReplayFrame f;
        f.timestamp_ns = 0;
        f.events.push_back(InputEvent::make_keyboard(5, 0));
        f.events.push_back(InputEvent::make_keyboard(4, 0));
        d.frames.insert(d.frames.begin(), f);
        expect_invalid_model(d, "event timestamp regress in model");
    }
    {
        ReplayData d = base;
        EventRef ref;
        CHECK(find_event(d, InputEventKind::RawKeyboard, 0, ref));
        d.frames[ref.frame].events[ref.event].keyboard_bits |= (std::uint64_t{1} << 40);
        expect_invalid_model(d, "keyboard bits unknown in model");
    }
    {
        ReplayData d = base;
        EventRef ref;
        CHECK(find_event(d, InputEventKind::RawGamepad, 0, ref));
        d.frames[ref.frame].events[ref.event].gamepad.buttons |= (std::uint32_t{1} << 31);
        expect_invalid_model(d, "gamepad buttons unknown in model");
    }
    {
        ReplayData d = base;
        EventRef ref;
        CHECK(find_event(d, InputEventKind::RawGamepad, 0, ref));
        d.frames[ref.frame].events[ref.event].gamepad.left_stick.x =
            std::numeric_limits<float>::quiet_NaN();
        expect_invalid_model(d, "gamepad stick NaN in model");
    }
    {
        ReplayData d = base;
        EventRef ref;
        CHECK(find_event(d, InputEventKind::RawGamepad, 0, ref));
        d.frames[ref.frame].events[ref.event].gamepad.left_trigger = 1.5f;
        expect_invalid_model(d, "gamepad trigger out of range in model");
    }
    {
        ReplayData d = base;
        EventRef ref;
        CHECK(find_event(d, InputEventKind::ActionSet, 0, ref));
        d.frames[ref.frame].events[ref.event].action_set =
            static_cast<input::ActionSetId>(7);
        expect_invalid_model(d, "action set invalid in model");
    }
    {
        ReplayData d = base;
        EventRef ref;
        CHECK(find_event(d, InputEventKind::LogicalAction, 0, ref));
        d.frames[ref.frame].events[ref.event].logical_action =
            static_cast<input::LogicalAction>(99);
        expect_invalid_model(d, "logical action invalid in model");
    }
    {
        ReplayData d = base;
        EventRef ref;
        CHECK(find_event(d, InputEventKind::LogicalAction, 0, ref));
        d.frames[ref.frame].events[ref.event].action_state.magnitude = 3.0f;
        expect_invalid_model(d, "logical magnitude out of range in model");
    }
    {
        ReplayData d = base;
        EventRef ref;
        CHECK(find_event(d, InputEventKind::LogicalAction, 0, ref));
        d.frames[ref.frame].events[ref.event].action_state.held_frames = 1000000001u;
        expect_invalid_model(d, "logical held_frames out of range in model");
    }
    {
        ReplayData d = base;
        std::size_t frame_index = 0;
        for (std::size_t i = 0; i < d.frames.size(); ++i) {
            if (!d.frames[i].events.empty() && d.frames[i].timestamp_ns > 0) {
                frame_index = i;
                break;
            }
        }
        CHECK(!d.frames[frame_index].events.empty());
        d.frames[frame_index].events[0].timestamp_ns =
            d.frames[frame_index].timestamp_ns - 1;
        expect_invalid_model(d, "event precedes frame in model");
    }
    {
        ReplayData d = base;
        ReplayFrame f;
        f.timestamp_ns = 0;
        for (std::size_t i = 0; i < kMaxEventsPerFrame + 1; ++i) {
            f.events.push_back(InputEvent::make_keyboard(0, 0));
        }
        d.frames.insert(d.frames.begin(), f);
        expect_invalid_model(d, "too many events per frame");
    }
}

void test_changed_replay_detection() {
    BootFlowRecordResult rec = record_boot_flow_scenario();
    CHECK_MSG(rec.ok, rec.error);
    if (!rec.ok) {
        return;
    }
    const ReplayData& baseline = rec.data;

    // (a) Timestamp-only change on the last frame: execution succeeds with the
    // same behavior, but the trace hash changes and no longer matches.
    {
        ReplayData changed = baseline;
        ReplayFrame& last = changed.frames.back();
        last.timestamp_ns += 12345;
        for (InputEvent& ev : last.events) {
            ev.timestamp_ns += 12345;
        }
        std::string validation;
        CHECK_MSG(validate_replay(changed, &validation), validation);
        BootFlowReplayResult r = replay_boot_flow_scenario(changed);
        CHECK(!r.ok);
        CHECK(!r.hash_matches);
        CHECK(r.actual_trace_hash != rec.live_trace_hash);
        CHECK(r.actual_trace_hash.size() == 64);
        CHECK(r.error.find("hash mismatch") != std::string::npos);
        CHECK(r.ticks == rec.ticks);
        CHECK(r.frames == rec.frames);

        // Updating the expected hash accepts the intentional change as a new baseline.
        ReplayData rebased = changed;
        rebased.header.expected_trace_hash = r.actual_trace_hash;
        CHECK_MSG(validate_replay(rebased, &validation), validation);
        BootFlowReplayResult r2 = replay_boot_flow_scenario(rebased);
        CHECK_MSG(r2.ok, r2.error);
        CHECK(r2.hash_matches);
        CHECK(r2.actual_trace_hash == r.actual_trace_hash);
    }

    // (b) Unused key bit toggled in a raw keyboard snapshot: d07 logical state
    // is unchanged (execution still ok), but the trace records the raw change.
    {
        ReplayData changed = baseline;
        EventRef ref;
        CHECK(find_event(changed, InputEventKind::RawKeyboard, 0, ref));
        InputEvent& ev = changed.frames[ref.frame].events[ref.event];
        ev.keyboard_bits ^= input::key_bit(input::Key::Z);
        std::string validation;
        CHECK_MSG(validate_replay(changed, &validation), validation);
        BootFlowReplayResult r = replay_boot_flow_scenario(changed);
        CHECK(!r.ok);
        CHECK(!r.hash_matches);
        CHECK(r.actual_trace_hash != rec.live_trace_hash);
        CHECK(r.error.find("hash mismatch") != std::string::npos);
        CHECK(r.ticks == rec.ticks);
    }

    // (c) Tampered recorded logical event: replay must catch the divergence
    // between the recorded logical state and the state re-derived from raw input.
    {
        ReplayData changed = baseline;
        EventRef ref;
        CHECK(find_event(changed, InputEventKind::LogicalAction, 0, ref));
        InputEvent& ev = changed.frames[ref.frame].events[ref.event];
        ev.action_state.just_pressed = !ev.action_state.just_pressed;
        std::string validation;
        CHECK_MSG(validate_replay(changed, &validation), validation);
        BootFlowReplayResult r = replay_boot_flow_scenario(changed);
        CHECK(!r.ok);
        CHECK(r.error.find("logical input mismatch") != std::string::npos);
        CHECK(r.actual_trace_hash != rec.live_trace_hash);
        CHECK(!r.hash_matches);
        CHECK(r.frames < rec.frames); // stopped at the tampered frame
    }

    // (d) Timing change on a boot_logo frame: replay stays self-consistent but
    // produces a different tick count, state/event timeline and hash.
    {
        ReplayData changed = baseline;
        CHECK(changed.frames.size() > 28);
        changed.frames[28].real_dt = 0.060;
        std::string validation;
        CHECK_MSG(validate_replay(changed, &validation), validation);
        BootFlowReplayResult r = replay_boot_flow_scenario(changed);
        CHECK(!r.ok);
        CHECK(!r.hash_matches);
        CHECK(r.actual_trace_hash != rec.live_trace_hash);
        CHECK(r.error.find("hash mismatch") != std::string::npos);
        CHECK(r.ticks != rec.ticks);
    }

    // (e) JSON tamper that is still schema-valid: scenario rename changes the
    // header trace line and is caught by hash mismatch.
    {
        std::string err;
        const std::string json = encode_replay_json(baseline, &err);
        CHECK_MSG(!json.empty(), err);
        const std::string tampered =
            replace_first(json, "\"scenario\":\"boot_flow\"",
                          "\"scenario\":\"tampered_demo\"");
        CHECK(tampered != json);
        ReplayLoadResult loaded = decode_replay_json(tampered);
        CHECK_MSG(loaded.ok, loaded.error);
        if (loaded.ok) {
            BootFlowReplayResult r = replay_boot_flow_scenario(loaded.data);
            CHECK(!r.ok);
            CHECK(!r.hash_matches);
            CHECK(r.actual_trace_hash != rec.live_trace_hash);
            CHECK(r.error.find("hash mismatch") != std::string::npos);
        }
    }

    // (f) Direct player check: execution ok, hash_matches false, and the
    // reported trace hash is stable across repeated calls.
    {
        ReplayData changed = baseline;
        changed.frames[10].real_dt += 1.0e-6;
        std::string validation;
        CHECK_MSG(validate_replay(changed, &validation), validation);
        auto flow = std::make_unique<gameplay::boot::BootFlow>();
        core::StateMachine machine;
        flow->install(machine);
        ReplayPlayer player(changed, machine, boot_flow_input_bridge);
        CHECK(player.play());
        const std::string h1 = player.trace_hash();
        const std::string h2 = player.trace_hash();
        CHECK(h1 == h2);
        CHECK(player.ok());
        CHECK(!player.hash_matches());
        CHECK(h1 != rec.live_trace_hash);
    }
}

void test_file_helpers() {
    BootFlowRecordResult rec = record_boot_flow_scenario();
    CHECK_MSG(rec.ok, rec.error);
    if (!rec.ok) {
        return;
    }
    const std::string bin_path = "dg_replay_test_tmp.dgrp";
    const std::string json_path = "dg_replay_test_tmp.json";
    std::string err;
    CHECK(save_replay_file(rec.data, bin_path, ReplayFormat::Binary, &err));
    CHECK(save_replay_file(rec.data, json_path, ReplayFormat::Json, &err));
    {
        std::ifstream bin_in(bin_path, std::ios::binary);
        char magic[4] = {};
        CHECK(bin_in.read(magic, 4).good());
        CHECK(std::memcmp(magic, "DGRP", 4) == 0);
        std::ifstream json_in(json_path, std::ios::binary);
        char first = 0;
        CHECK(json_in.get(first).good());
        CHECK(first == '{');
    }
    ReplayLoadResult from_bin = load_replay_file(bin_path);
    CHECK_MSG(from_bin.ok, from_bin.error);
    if (from_bin.ok) {
        CHECK(replay_data_equal(from_bin.data, rec.data));
    }
    ReplayLoadResult from_json = load_replay_file(json_path);
    CHECK_MSG(from_json.ok, from_json.error);
    if (from_json.ok) {
        CHECK(replay_data_equal(from_json.data, rec.data));
    }
    std::remove(bin_path.c_str());
    std::remove(json_path.c_str());

    ReplayLoadResult missing = load_replay_file("dg_replay_missing_file_xyz.dgrp");
    CHECK(!missing.ok);
    CHECK(!missing.error.empty());

    // Saving invalid data or to an impossible path fails with an error.
    ReplayData invalid = rec.data;
    invalid.header.scenario = "bad scenario";
    err.clear();
    CHECK(!save_replay_file(invalid, "unused_path.dgrp", ReplayFormat::Binary, &err));
    CHECK(!err.empty());
    err.clear();
    CHECK(!save_replay_file(rec.data, "no_such_dir_xyz/out.dgrp", ReplayFormat::Binary, &err));
    CHECK(!err.empty());

    // Detection reports Json for non-magic data and Binary for DGRP.
    const std::string json = encode_replay_json(rec.data, &err);
    std::vector<std::uint8_t> json_bytes(json.begin(), json.end());
    CHECK(detect_replay_format(json_bytes) == ReplayFormat::Json);
    CHECK(detect_replay_format({'D', 'G', 'R', 'P', 0}) == ReplayFormat::Binary);
}

} // namespace

int main() {
    struct TestCase {
        const char* name;
        void (*fn)();
    };
    const TestCase tests[] = {
        {"sha256_vectors", test_sha256_vectors},
        {"state_observer_callbacks", test_state_observer_callbacks},
        {"boot_flow_record_and_replay", test_boot_flow_record_and_replay},
        {"binary_codec_roundtrip", test_binary_codec_roundtrip},
        {"json_codec_roundtrip", test_json_codec_roundtrip},
        {"dt_mapping_ticks_pause_and_runtime_pause",
         test_dt_mapping_ticks_pause_and_runtime_pause},
        {"low_level_recorder_rules", test_low_level_recorder_rules},
        {"malformed_inputs", test_malformed_inputs},
        {"changed_replay_detection", test_changed_replay_detection},
        {"file_helpers", test_file_helpers},
    };
    int failed_tests = 0;
    for (const TestCase& test : tests) {
        const int before_checks = g_checks;
        const int before_failures = g_failures;
        test.fn();
        const bool passed = g_failures == before_failures;
        if (!passed) {
            ++failed_tests;
        }
        std::printf("[%s] %s (%d checks)\n", passed ? "PASS" : "FAIL", test.name,
                    g_checks - before_checks);
    }
    std::printf("dg_replay_tests: %zu tests, %d checks, %d failures\n",
                sizeof(tests) / sizeof(tests[0]), g_checks, g_failures);
    return failed_tests == 0 && g_failures == 0 ? 0 : 1;
}
