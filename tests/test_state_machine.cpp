// Unit tests for the d08 state stack, event queue, fixed-step loop and
// placeholder boot -> title -> gameplay sequence.
#include <cstdint>
#include <cstdio>
#include <functional>
#include <memory>
#include <string>
#include <utility>
#include <vector>

#include "core/event.h"
#include "core/event_queue.h"
#include "core/game_loop.h"
#include "core/headless_host.h"
#include "core/placeholder_states.h"
#include "core/state_machine.h"
#include "test_harness.h"

using namespace dg::core;

namespace {

struct Log {
    std::vector<std::string> entries;
    void clear() { entries.clear(); }
};

std::string joined(const std::vector<std::string>& entries) {
    std::string out;
    for (const auto& entry : entries) {
        if (!out.empty()) {
            out += ", ";
        }
        out += entry;
    }
    return out;
}

#define CHECK_LOG(log, expected) DG_CHECK_EQ(joined((log).entries), std::string(expected))

// Test double recording lifecycle calls and delegating to optional hooks.
class TestState final : public State {
public:
    TestState(std::string state_name, Log* log) : name_(std::move(state_name)), log_(log) {}

    std::string_view name() const override { return name_; }

    std::function<void(StateMachine&)> on_enter_hook;
    std::function<void(StateMachine&)> on_exit_hook;
    std::function<void(StateMachine&)> on_pause_hook;
    std::function<void(StateMachine&)> on_resume_hook;
    std::function<EventResult(StateMachine&, const Event&)> event_hook;
    std::function<void(StateMachine&, const TickContext&)> update_hook;
    std::function<void(const StateMachine&, RenderContext&)> render_hook;

    void on_enter(StateMachine& sm) override {
        record("enter");
        if (on_enter_hook) {
            on_enter_hook(sm);
        }
    }
    void on_exit(StateMachine& sm) override {
        record("exit");
        if (on_exit_hook) {
            on_exit_hook(sm);
        }
    }
    void on_pause(StateMachine& sm) override {
        record("pause");
        if (on_pause_hook) {
            on_pause_hook(sm);
        }
    }
    void on_resume(StateMachine& sm) override {
        record("resume");
        if (on_resume_hook) {
            on_resume_hook(sm);
        }
    }
    EventResult handle_event(StateMachine& sm, const Event& event) override {
        log_->entries.push_back("event:" + std::to_string(event.type) + ":" + name_);
        if (event_hook) {
            return event_hook(sm, event);
        }
        return EventResult::PassThrough;
    }
    void update(StateMachine& sm, const TickContext& ctx) override {
        record("update");
        if (update_hook) {
            update_hook(sm, ctx);
        }
    }
    void render(const StateMachine& sm, RenderContext& ctx) const override {
        record("render");
        if (render_hook) {
            render_hook(sm, ctx);
        }
    }

private:
    void record(const std::string& what) const { log_->entries.push_back(what + ":" + name_); }

    std::string name_;
    Log* log_;
};

std::string trace_string(const std::vector<placeholder::StateTraceEntry>& trace) {
    std::string out;
    for (const auto& entry : trace) {
        if (!out.empty()) {
            out += "; ";
        }
        out += std::to_string(entry.tick) + ":" + entry.action + ":" + entry.state;
    }
    return out;
}

} // namespace

// ---------------------------------------------------------------------------
// EventQueue
// ---------------------------------------------------------------------------

DG_TEST(event_queue_fifo_sequence_and_payload) {
    struct Payload {
        int x;
        int y;
    };
    EventQueue queue;
    DG_CHECK(queue.empty());
    DG_CHECK_EQ(queue.size(), std::size_t{0});
    DG_CHECK(queue.peek() == nullptr);

    DG_CHECK(queue.push(Event::make(42, Payload{7, -3})));
    DG_CHECK(queue.push(43));
    DG_CHECK(queue.push(44));
    DG_CHECK_EQ(queue.size(), std::size_t{3});
    DG_CHECK_EQ(queue.pushed_count(), std::uint64_t{3});
    DG_CHECK(queue.peek() != nullptr);
    DG_CHECK_EQ(queue.peek()->type, EventType{42});
    DG_CHECK_EQ(queue.peek()->sequence, std::uint64_t{1});

    Event out;
    DG_CHECK(queue.pop(out));
    DG_CHECK_EQ(out.type, EventType{42});
    DG_CHECK_EQ(out.sequence, std::uint64_t{1});
    DG_CHECK(out.holds<Payload>());
    const Payload payload = out.as<Payload>();
    DG_CHECK_EQ(payload.x, 7);
    DG_CHECK_EQ(payload.y, -3);
    DG_CHECK_EQ(queue.pop(out), true);
    DG_CHECK_EQ(out.type, EventType{43});
    DG_CHECK_EQ(out.sequence, std::uint64_t{2});
    DG_CHECK_EQ(queue.pop(out), true);
    DG_CHECK_EQ(out.type, EventType{44});
    DG_CHECK_EQ(out.sequence, std::uint64_t{3});
    DG_CHECK(!queue.pop(out));
    DG_CHECK(queue.empty());
    DG_CHECK_EQ(queue.popped_count(), std::uint64_t{3});

    // clear() discards events but keeps sequence numbers monotonic.
    DG_CHECK(queue.push(45));
    queue.clear();
    DG_CHECK(queue.empty());
    DG_CHECK_EQ(queue.popped_count(), std::uint64_t{3});
    DG_CHECK(queue.push(46));
    DG_CHECK(queue.pop(out));
    DG_CHECK_EQ(out.sequence, std::uint64_t{5});
}

DG_TEST(event_queue_capacity_and_drops) {
    EventQueue queue(2);
    DG_CHECK(queue.push(1));
    DG_CHECK(queue.push(2));
    DG_CHECK(!queue.push(3)); // full: dropped, sequence not consumed
    DG_CHECK_EQ(queue.size(), std::size_t{2});
    DG_CHECK_EQ(queue.dropped_count(), std::uint64_t{1});
    DG_CHECK_EQ(queue.pushed_count(), std::uint64_t{2});
    DG_CHECK_EQ(queue.next_sequence(), std::uint64_t{3});

    Event out;
    DG_CHECK(queue.pop(out));
    DG_CHECK_EQ(out.sequence, std::uint64_t{1});
    DG_CHECK(queue.push(4));
    DG_CHECK(queue.pop(out));
    DG_CHECK_EQ(out.type, EventType{2});
    DG_CHECK_EQ(out.sequence, std::uint64_t{2});
    DG_CHECK(queue.pop(out));
    DG_CHECK_EQ(out.type, EventType{4});
    DG_CHECK_EQ(out.sequence, std::uint64_t{3});
    DG_CHECK(queue.empty());
}

DG_TEST(event_payload_delivered_to_state_handler) {
    struct ScoreEvent {
        int delta;
        int combo;
    };
    StateMachine sm;
    Log log;
    int got_delta = 0;
    int got_combo = 0;
    auto state = std::make_unique<TestState>("A", &log);
    state->event_hook = [&](StateMachine&, const Event& event) {
        if (event.type == 500) {
            const ScoreEvent payload = event.as<ScoreEvent>();
            got_delta = payload.delta;
            got_combo = payload.combo;
            return EventResult::Consumed;
        }
        return EventResult::PassThrough;
    };
    sm.request_push(std::move(state));
    sm.apply_transitions();
    sm.events().push(Event::make(500, ScoreEvent{42, 3}));
    const TickReport report = sm.step(0.0);
    DG_CHECK_EQ(report.events_dispatched, std::size_t{1});
    DG_CHECK_EQ(got_delta, 42);
    DG_CHECK_EQ(got_combo, 3);
}

// ---------------------------------------------------------------------------
// State stack transitions
// ---------------------------------------------------------------------------

DG_TEST(state_machine_empty_stack_behavior) {
    StateMachine sm;
    DG_CHECK(sm.empty());
    DG_CHECK(sm.top() == nullptr);
    DG_CHECK_EQ(sm.depth(), std::size_t{0});
    DG_CHECK(sm.top_name().empty());
    DG_CHECK_EQ(sm.apply_transitions(), std::size_t{0});

    const TickReport report = sm.step(1.0 / 60.0);
    DG_CHECK_EQ(report.tick, std::uint64_t{1});
    DG_CHECK(!report.updated);
    DG_CHECK_EQ(report.events_dispatched, std::size_t{0});
    DG_CHECK(!sm.render(0.5)); // empty stack render is a no-op
    DG_CHECK_EQ(sm.stats().renders, std::uint64_t{0});
    DG_CHECK_EQ(sm.stats().updates, std::uint64_t{0});

    // pop on empty and null push are rejected at apply time.
    sm.request_pop();
    sm.request_push(nullptr);
    DG_CHECK_EQ(sm.apply_transitions(), std::size_t{2});
    DG_CHECK_EQ(sm.stats().rejected_transitions, std::uint64_t{2});
    DG_CHECK_EQ(sm.depth(), std::size_t{0});
}

DG_TEST(push_pause_replace_pop_resume_clear_order) {
    StateMachine sm;
    Log log;

    sm.request_push(std::make_unique<TestState>("A", &log));
    DG_CHECK_EQ(sm.apply_transitions(), std::size_t{1});
    DG_CHECK_EQ(sm.depth(), std::size_t{1});
    DG_CHECK(sm.top_name() == std::string_view("A"));

    sm.request_push(std::make_unique<TestState>("B", &log));
    DG_CHECK_EQ(sm.apply_transitions(), std::size_t{1});
    DG_CHECK_EQ(sm.depth(), std::size_t{2});
    DG_CHECK_EQ(sm.state_at(0)->name(), std::string_view("A"));
    DG_CHECK_EQ(sm.state_at(1)->name(), std::string_view("B"));
    DG_CHECK(sm.state_at(2) == nullptr);

    sm.request_pop();
    DG_CHECK_EQ(sm.apply_transitions(), std::size_t{1});
    DG_CHECK_EQ(sm.depth(), std::size_t{1});
    DG_CHECK(sm.top_name() == std::string_view("A"));

    sm.request_push(std::make_unique<TestState>("B", &log));
    sm.apply_transitions();
    sm.request_replace(std::make_unique<TestState>("C", &log));
    DG_CHECK_EQ(sm.apply_transitions(), std::size_t{1});
    DG_CHECK_EQ(sm.depth(), std::size_t{2});
    DG_CHECK(sm.top_name() == std::string_view("C"));

    sm.request_pop();
    sm.apply_transitions();
    DG_CHECK(sm.top_name() == std::string_view("A"));

    sm.request_clear();
    DG_CHECK_EQ(sm.apply_transitions(), std::size_t{1});
    DG_CHECK(sm.empty());
    DG_CHECK(sm.stack_names().empty());

    CHECK_LOG(log,
              "enter:A, pause:A, enter:B, exit:B, resume:A, pause:A, enter:B, "
              "exit:B, enter:C, exit:C, resume:A, exit:A");
    DG_CHECK_EQ(sm.stats().transitions_applied, std::uint64_t{7});
}

DG_TEST(replace_on_empty_behaves_like_push_and_clear_exits_top_down) {
    StateMachine sm;
    Log log;
    sm.request_replace(std::make_unique<TestState>("A", &log));
    sm.apply_transitions();
    DG_CHECK(sm.top_name() == std::string_view("A"));

    sm.request_push(std::make_unique<TestState>("B", &log));
    sm.apply_transitions();
    sm.request_clear();
    DG_CHECK_EQ(sm.apply_transitions(), std::size_t{1});
    DG_CHECK(sm.empty());

    // Clear exits top -> bottom with no resume callbacks in between.
    CHECK_LOG(log, "enter:A, pause:A, enter:B, exit:B, exit:A");
}

DG_TEST(push_rejected_at_max_depth_and_null_replace) {
    StateMachineConfig config;
    config.max_depth = 2;
    StateMachine sm(config);
    Log log;

    sm.request_push(std::make_unique<TestState>("A", &log));
    sm.request_push(std::make_unique<TestState>("B", &log));
    sm.request_push(std::make_unique<TestState>("C", &log));
    DG_CHECK_EQ(sm.apply_transitions(), std::size_t{3});
    DG_CHECK_EQ(sm.depth(), std::size_t{2});
    DG_CHECK_EQ(sm.stats().rejected_transitions, std::uint64_t{1});
    // Rejected push never pauses the current top or enters the rejected state.
    CHECK_LOG(log, "enter:A, pause:A, enter:B");

    sm.request_replace(nullptr);
    sm.apply_transitions();
    DG_CHECK_EQ(sm.stats().rejected_transitions, std::uint64_t{2});
    DG_CHECK(sm.top_name() == std::string_view("B"));
}

DG_TEST(transition_cap_per_pass_leaves_remainder_pending) {
    StateMachineConfig config;
    config.max_transitions_per_pass = 2;
    StateMachine sm(config);
    Log log;

    sm.request_push(std::make_unique<TestState>("A", &log));
    sm.request_push(std::make_unique<TestState>("B", &log));
    sm.request_push(std::make_unique<TestState>("C", &log));
    DG_CHECK_EQ(sm.pending_transition_count(), std::size_t{3});
    DG_CHECK_EQ(sm.apply_transitions(), std::size_t{2}); // A pushed, B pushed; C still queued
    DG_CHECK_EQ(sm.depth(), std::size_t{2});
    DG_CHECK_EQ(sm.pending_transition_count(), std::size_t{1});
    CHECK_LOG(log, "enter:A, pause:A, enter:B");
    DG_CHECK_EQ(sm.apply_transitions(), std::size_t{1}); // C pushed on next pass
    DG_CHECK_EQ(sm.depth(), std::size_t{3});
    DG_CHECK_EQ(sm.pending_transition_count(), std::size_t{0});
    DG_CHECK(sm.stack_names() == (std::vector<std::string>{"A", "B", "C"}));
    CHECK_LOG(log, "enter:A, pause:A, enter:B, pause:B, enter:C");
}

DG_TEST(append_stack_names_matches_stack_names_and_empty_dash) {
    StateMachine sm;
    std::string out = "prefix:";
    sm.append_stack_names(out);
    DG_CHECK_EQ(out, std::string("prefix:-"));

    Log log;
    sm.request_push(std::make_unique<TestState>("A", &log));
    sm.request_push(std::make_unique<TestState>("B", &log));
    sm.apply_transitions();

    std::string joined;
    sm.append_stack_names(joined);
    DG_CHECK_EQ(joined, std::string("A,B"));
    std::string expected;
    const std::vector<std::string> names = sm.stack_names();
    for (std::size_t i = 0; i < names.size(); ++i) {
        if (i != 0) {
            expected.push_back(',');
        }
        expected += names[i];
    }
    DG_CHECK_EQ(joined, expected);

    // Reusing a cleared buffer must append exactly the current stack names.
    std::string reused = "stale";
    reused.clear();
    sm.append_stack_names(reused);
    DG_CHECK_EQ(reused, expected);
}

DG_TEST(chained_transition_requested_from_on_exit_runs_fifo) {
    StateMachine sm;
    Log log;
    auto b = std::make_unique<TestState>("B", &log);
    b->on_exit_hook = [](StateMachine& m) { m.request_pop(); };
    sm.request_push(std::make_unique<TestState>("A", &log));
    sm.request_push(std::move(b));
    sm.apply_transitions();
    log.clear();

    sm.request_pop();
    DG_CHECK_EQ(sm.apply_transitions(), std::size_t{2});
    DG_CHECK(sm.empty());
    // pop B: exit B, resume A; queued pop A applies next: exit A.
    CHECK_LOG(log, "exit:B, resume:A, exit:A");
}

DG_TEST(deferred_replace_from_update_applies_before_render) {
    StateMachine sm;
    Log log;
    auto b = std::make_unique<TestState>("B", &log);
    b->update_hook = [&](StateMachine& m, const TickContext&) {
        m.request_replace(std::make_unique<TestState>("C", &log));
        // Still top while inside update: requests are deferred.
        DG_CHECK(m.top_name() == std::string_view("B"));
    };
    sm.request_push(std::make_unique<TestState>("A", &log));
    sm.request_push(std::move(b));
    sm.apply_transitions();
    log.clear();

    const TickReport report = sm.run_tick(0.5, 0.25);
    DG_CHECK_EQ(report.tick, std::uint64_t{1});
    DG_CHECK(report.updated);
    DG_CHECK(report.rendered);
    DG_CHECK_EQ(report.transitions_applied, std::size_t{1});
    DG_CHECK(sm.top_name() == std::string_view("C"));
    CHECK_LOG(log, "update:B, exit:B, enter:C, render:A, render:C");
}

DG_TEST(update_top_only_render_bottom_to_top_with_contexts) {
    StateMachine sm;
    Log log;
    std::vector<TickContext> updates;
    std::vector<RenderContext> renders;

    auto a = std::make_unique<TestState>("A", &log);
    a->update_hook = [&](StateMachine&, const TickContext& ctx) { updates.push_back(ctx); };
    a->render_hook = [&](const StateMachine&, RenderContext& ctx) { renders.push_back(ctx); };
    auto b = std::make_unique<TestState>("B", &log);
    b->update_hook = [&](StateMachine&, const TickContext& ctx) { updates.push_back(ctx); };
    b->render_hook = [&](const StateMachine&, RenderContext& ctx) { renders.push_back(ctx); };
    sm.request_push(std::move(a));
    sm.request_push(std::move(b));
    sm.apply_transitions();
    log.clear();

    sm.run_tick(0.25, 0.5);
    sm.run_tick(0.5, 1.5); // alpha > 1 is clamped to 1
    CHECK_LOG(log, "update:B, render:A, render:B, update:B, render:A, render:B");

    DG_CHECK_EQ(updates.size(), std::size_t{2}); // only top state B updates
    DG_CHECK_EQ(updates[0].tick, std::uint64_t{1});
    DG_CHECK_NEAR(updates[0].dt, 0.25, 1e-12);
    DG_CHECK_NEAR(updates[0].elapsed, 0.25, 1e-12);
    DG_CHECK_EQ(updates[1].tick, std::uint64_t{2});
    DG_CHECK_NEAR(updates[1].dt, 0.5, 1e-12);
    DG_CHECK_NEAR(updates[1].elapsed, 0.75, 1e-12);

    DG_CHECK_EQ(renders.size(), std::size_t{4});
    DG_CHECK_EQ(renders[0].frame, std::uint64_t{1}); // A, tick 1
    DG_CHECK_EQ(renders[0].tick, std::uint64_t{1});
    DG_CHECK_NEAR(renders[0].elapsed, 0.25, 1e-12);
    DG_CHECK_NEAR(renders[0].interpolation_alpha, 0.5, 1e-12);
    DG_CHECK_EQ(renders[1].frame, std::uint64_t{1}); // B, tick 1
    DG_CHECK_EQ(renders[1].tick, std::uint64_t{1});
    DG_CHECK_EQ(renders[2].frame, std::uint64_t{2}); // A, tick 2
    DG_CHECK_EQ(renders[2].tick, std::uint64_t{2});
    DG_CHECK_NEAR(renders[2].interpolation_alpha, 1.0, 1e-12);
    DG_CHECK_EQ(renders[3].frame, std::uint64_t{2}); // B, tick 2

    DG_CHECK_NEAR(sm.elapsed(), 0.75, 1e-12);
    DG_CHECK_EQ(sm.tick_index(), std::uint64_t{2});
    DG_CHECK_EQ(sm.render_frame(), std::uint64_t{2});
    DG_CHECK_EQ(sm.stats().ticks, std::uint64_t{2});
    DG_CHECK_EQ(sm.stats().updates, std::uint64_t{2});
    DG_CHECK_EQ(sm.stats().renders, std::uint64_t{2});

    // Negative alpha clamps to 0.
    DG_CHECK(sm.render(-2.0));
    DG_CHECK_EQ(renders.back().frame, std::uint64_t{3});
    DG_CHECK_NEAR(renders.back().interpolation_alpha, 0.0, 1e-12);
}

DG_TEST(render_backend_pointer_forwarded) {
    int dummy_backend = 0;
    StateMachine sm;
    Log log;
    bool seen = false;
    RenderContext captured;
    auto a = std::make_unique<TestState>("A", &log);
    a->render_hook = [&](const StateMachine&, RenderContext& ctx) {
        captured = ctx;
        seen = true;
    };
    sm.set_render_backend(&dummy_backend);
    sm.request_push(std::move(a));
    sm.apply_transitions();
    sm.run_tick(0.5, 0.3);
    DG_CHECK(seen);
    DG_CHECK(captured.backend == &dummy_backend);
    DG_CHECK_EQ(captured.frame, std::uint64_t{1});
    DG_CHECK_EQ(captured.tick, std::uint64_t{1});
    DG_CHECK_NEAR(captured.interpolation_alpha, 0.3, 1e-12);

    StateMachineConfig config;
    config.render_backend = &dummy_backend;
    StateMachine from_config(config);
    DG_CHECK(from_config.render_backend() == &dummy_backend);
}

// ---------------------------------------------------------------------------
// Event dispatch through the state stack
// ---------------------------------------------------------------------------

DG_TEST(events_bubble_top_down_until_consumed) {
    StateMachine sm;
    Log log;
    auto a = std::make_unique<TestState>("A", &log);
    a->event_hook = [](StateMachine&, const Event& event) {
        return event.type == 7 ? EventResult::Consumed : EventResult::PassThrough;
    };
    auto b = std::make_unique<TestState>("B", &log);
    b->event_hook = [](StateMachine&, const Event& event) {
        return event.type == 5 ? EventResult::Consumed : EventResult::PassThrough;
    };
    sm.request_push(std::move(a));
    sm.request_push(std::move(b));
    sm.apply_transitions();
    log.clear();

    sm.events().push(5);
    sm.events().push(6);
    sm.events().push(7);
    const TickReport report = sm.step(0.0);
    DG_CHECK_EQ(report.events_dispatched, std::size_t{3});
    DG_CHECK_EQ(sm.stats().events_dispatched, std::uint64_t{3});
    CHECK_LOG(log,
              "event:5:B, event:6:B, event:6:A, event:7:B, event:7:A, update:B");
}

DG_TEST(event_budget_defers_remaining_events_to_next_tick) {
    StateMachineConfig config;
    config.max_events_per_tick = 2;
    StateMachine sm(config);
    Log log;
    sm.request_push(std::make_unique<TestState>("A", &log));
    sm.apply_transitions();
    log.clear();
    for (int i = 0; i < 5; ++i) {
        sm.events().push(static_cast<EventType>(100 + i));
    }

    const TickReport r1 = sm.step(0.0);
    DG_CHECK_EQ(r1.events_dispatched, std::size_t{2});
    DG_CHECK_EQ(sm.events().size(), std::size_t{3});
    const TickReport r2 = sm.step(0.0);
    DG_CHECK_EQ(r2.events_dispatched, std::size_t{2});
    DG_CHECK_EQ(sm.events().size(), std::size_t{1});
    const TickReport r3 = sm.step(0.0);
    DG_CHECK_EQ(r3.events_dispatched, std::size_t{1});
    DG_CHECK(sm.events().empty());

    DG_CHECK_EQ(sm.stats().event_budget_exhausted_ticks, std::uint64_t{2});
    CHECK_LOG(log,
              "event:100:A, event:101:A, update:A, event:102:A, event:103:A, update:A, "
              "event:104:A, update:A");
}

DG_TEST(events_pushed_by_handler_run_same_tick_after_transition) {
    StateMachine sm;
    Log log;
    auto a = std::make_unique<TestState>("A", &log);
    a->event_hook = [&](StateMachine& m, const Event& event) {
        if (event.type == 1) {
            m.events().push(2); // enqueued during dispatch
            m.request_replace(std::make_unique<TestState>("B", &log));
            return EventResult::Consumed;
        }
        return EventResult::PassThrough;
    };
    sm.request_push(std::move(a));
    sm.apply_transitions();
    log.clear();

    sm.events().push(1);
    const TickReport report = sm.step(0.0);
    DG_CHECK_EQ(report.events_dispatched, std::size_t{2});
    DG_CHECK_EQ(report.transitions_applied, std::size_t{1});
    // Event 2 sees B because A's replace is applied between events.
    CHECK_LOG(log, "event:1:A, exit:A, enter:B, event:2:B, update:B");
}

DG_TEST(event_pushed_during_update_is_dispatched_next_tick) {
    StateMachine sm;
    Log log;
    auto a = std::make_unique<TestState>("A", &log);
    a->update_hook = [](StateMachine& m, const TickContext& ctx) {
        if (ctx.tick == 1) {
            m.events().push(77);
        }
    };
    sm.request_push(std::move(a));
    sm.apply_transitions();
    log.clear();

    const TickReport r1 = sm.step(0.0);
    DG_CHECK_EQ(r1.events_dispatched, std::size_t{0});
    CHECK_LOG(log, "update:A");
    log.clear();

    const TickReport r2 = sm.step(0.0);
    DG_CHECK_EQ(r2.events_dispatched, std::size_t{1});
    CHECK_LOG(log, "event:77:A, update:A");
}

DG_TEST(quit_event_clears_stack_and_stops_dispatch) {
    StateMachine sm;
    Log log;
    auto a = std::make_unique<TestState>("A", &log);
    a->event_hook = [](StateMachine& m, const Event& event) {
        if (event.type == event_type::kAppQuit) {
            m.request_clear();
            m.request_quit();
            return EventResult::Consumed;
        }
        return EventResult::PassThrough;
    };
    sm.request_push(std::move(a));
    sm.apply_transitions();
    log.clear();

    sm.events().push(event_type::kAppQuit);
    sm.events().push(10); // must stay queued once quit is requested
    const TickReport report = sm.step(0.0);
    DG_CHECK(sm.quit_requested());
    DG_CHECK(sm.empty());
    DG_CHECK(!report.updated);
    DG_CHECK_EQ(report.events_dispatched, std::size_t{1});
    DG_CHECK_EQ(sm.events().size(), std::size_t{1});
    CHECK_LOG(log, "event:1:A, exit:A");
}

// ---------------------------------------------------------------------------
// GameLoop fixed/variable timing
// ---------------------------------------------------------------------------

DG_TEST(game_loop_fixed_60hz_runs_one_tick_per_frame) {
    StateMachine sm;
    Log log;
    sm.request_push(std::make_unique<TestState>("A", &log));
    sm.apply_transitions();
    log.clear();

    LoopConfig config;
    config.mode = StepMode::Fixed;
    config.fixed_dt = 1.0 / 60.0;
    config.max_fixed_steps_per_frame = 8;
    GameLoop loop(sm, config);

    std::uint64_t total_ticks = 0;
    for (int i = 0; i < 60; ++i) {
        const AdvanceResult result = loop.advance(1.0 / 60.0);
        DG_CHECK_EQ(result.ticks_run, std::uint32_t{1});
        DG_CHECK_EQ(result.dropped_steps, std::uint32_t{0});
        DG_CHECK_NEAR(result.interpolation_alpha, 0.0, 1e-6);
        DG_CHECK(result.rendered);
        total_ticks += result.ticks_run;
    }
    DG_CHECK_EQ(total_ticks, std::uint64_t{60});
    DG_CHECK_EQ(sm.tick_index(), std::uint64_t{60});
    DG_CHECK_NEAR(sm.elapsed(), 1.0, 1e-9);
    DG_CHECK_NEAR(loop.accumulator(), 0.0, 1e-9);
    DG_CHECK_EQ(sm.stats().updates, std::uint64_t{60});
    DG_CHECK_EQ(sm.stats().renders, std::uint64_t{60}); // one render per frame
    DG_CHECK_EQ(loop.stats().frames, std::uint64_t{60});
    DG_CHECK_EQ(loop.stats().ticks, std::uint64_t{60});
    DG_CHECK_EQ(loop.stats().dropped_steps, std::uint64_t{0});
    DG_CHECK_NEAR(loop.stats().simulated_time, 1.0, 1e-9);
}

DG_TEST(game_loop_fixed_30fps_frames_run_two_steps_each) {
    StateMachine sm;
    Log log;
    sm.request_push(std::make_unique<TestState>("A", &log));
    sm.apply_transitions();
    log.clear();

    LoopConfig config;
    config.mode = StepMode::Fixed;
    config.fixed_dt = 1.0 / 60.0;
    config.max_fixed_steps_per_frame = 8;
    GameLoop loop(sm, config);

    std::uint64_t total_ticks = 0;
    for (int i = 0; i < 60; ++i) {
        const AdvanceResult result = loop.advance(1.0 / 30.0);
        DG_CHECK_EQ(result.ticks_run, std::uint32_t{2});
        total_ticks += result.ticks_run;
    }
    DG_CHECK_EQ(total_ticks, std::uint64_t{120});
    DG_CHECK_EQ(sm.tick_index(), std::uint64_t{120});
    DG_CHECK_EQ(sm.stats().updates, std::uint64_t{120});
    DG_CHECK_EQ(sm.stats().renders, std::uint64_t{60}); // still one render per frame
    DG_CHECK_NEAR(sm.elapsed(), 2.0, 1e-9);
    DG_CHECK_NEAR(loop.accumulator(), 0.0, 1e-9);
}

DG_TEST(game_loop_fixed_120hz_frames_alternate_zero_and_one_tick) {
    StateMachine sm;
    Log log;
    sm.request_push(std::make_unique<TestState>("A", &log));
    sm.apply_transitions();
    log.clear();

    LoopConfig config;
    config.mode = StepMode::Fixed;
    config.fixed_dt = 1.0 / 60.0;
    config.max_fixed_steps_per_frame = 8;
    GameLoop loop(sm, config);

    int frames_zero = 0;
    int frames_one = 0;
    std::uint64_t total_ticks = 0;
    for (int i = 0; i < 120; ++i) {
        const AdvanceResult result = loop.advance(1.0 / 120.0);
        if (result.ticks_run == 0) {
            ++frames_zero;
            DG_CHECK_NEAR(result.interpolation_alpha, 0.5, 1e-6);
        } else {
            DG_CHECK_EQ(result.ticks_run, std::uint32_t{1});
            ++frames_one;
            DG_CHECK_NEAR(result.interpolation_alpha, 0.0, 1e-6);
        }
        total_ticks += result.ticks_run;
    }
    DG_CHECK_EQ(total_ticks, std::uint64_t{60});
    DG_CHECK_EQ(frames_zero, 60);
    DG_CHECK_EQ(frames_one, 60);
    DG_CHECK_EQ(sm.stats().renders, std::uint64_t{120}); // renders even on 0-tick frames
    DG_CHECK_NEAR(sm.elapsed(), 1.0, 1e-9);
}

DG_TEST(game_loop_fixed_step_clamp_drops_excess_steps) {
    StateMachine sm;
    Log log;
    sm.request_push(std::make_unique<TestState>("A", &log));
    sm.apply_transitions();
    log.clear();

    LoopConfig config;
    config.mode = StepMode::Fixed;
    config.fixed_dt = 1.0 / 60.0;
    config.max_fixed_steps_per_frame = 8;
    config.max_frame_dt = 1.0;
    GameLoop loop(sm, config);

    const AdvanceResult result = loop.advance(0.5); // 30 potential steps, capped at 8
    DG_CHECK_EQ(result.ticks_run, std::uint32_t{8});
    DG_CHECK_EQ(result.dropped_steps, std::uint32_t{22});
    DG_CHECK_EQ(loop.stats().dropped_steps, std::uint64_t{22});
    DG_CHECK_NEAR(loop.accumulator(), 0.0, 1e-9);
    DG_CHECK_NEAR(result.interpolation_alpha, 0.0, 1e-9);
    DG_CHECK_NEAR(sm.elapsed(), 8.0 / 60.0, 1e-9);
    DG_CHECK_NEAR(result.simulated_time, 8.0 / 60.0, 1e-9);
    DG_CHECK_EQ(sm.tick_index(), std::uint64_t{8});
    DG_CHECK_EQ(sm.stats().renders, std::uint64_t{1});
}

DG_TEST(game_loop_interpolation_alpha_accumulator_fraction) {
    StateMachine sm;
    Log log;
    std::vector<double> render_alphas;
    auto a = std::make_unique<TestState>("A", &log);
    a->render_hook = [&](const StateMachine&, RenderContext& ctx) {
        render_alphas.push_back(ctx.interpolation_alpha);
    };
    sm.request_push(std::move(a));
    sm.apply_transitions();
    log.clear();

    LoopConfig config;
    config.mode = StepMode::Fixed;
    config.fixed_dt = 1.0 / 60.0;
    config.max_fixed_steps_per_frame = 8;
    config.max_frame_dt = 1.0;
    GameLoop loop(sm, config);

    const AdvanceResult first = loop.advance(0.008); // below fixed_dt: no tick
    DG_CHECK_EQ(first.ticks_run, std::uint32_t{0});
    DG_CHECK(first.rendered);
    DG_CHECK_NEAR(first.interpolation_alpha, 0.008 * 60.0, 1e-6);
    DG_CHECK_NEAR(loop.accumulator(), 0.008, 1e-12);

    const AdvanceResult second = loop.advance(0.009); // 0.017 >= 1/60: one tick
    DG_CHECK_EQ(second.ticks_run, std::uint32_t{1});
    DG_CHECK_NEAR(second.interpolation_alpha, (0.017 - 1.0 / 60.0) * 60.0, 1e-6);
    DG_CHECK_EQ(sm.tick_index(), std::uint64_t{1});
    DG_CHECK_EQ(sm.stats().renders, std::uint64_t{2});
    DG_CHECK_EQ(render_alphas.size(), std::size_t{2});
    DG_CHECK_NEAR(render_alphas[0], first.interpolation_alpha, 1e-12);
    DG_CHECK_NEAR(render_alphas[1], second.interpolation_alpha, 1e-12);
    CHECK_LOG(log, "render:A, update:A, render:A");
}

DG_TEST(game_loop_clamps_large_frame_dt) {
    StateMachine sm;
    Log log;
    sm.request_push(std::make_unique<TestState>("A", &log));
    sm.apply_transitions();
    log.clear();

    LoopConfig config;
    config.mode = StepMode::Fixed;
    config.fixed_dt = 1.0 / 60.0;
    config.max_fixed_steps_per_frame = 32;
    config.max_frame_dt = 0.25;
    GameLoop loop(sm, config);

    const AdvanceResult result = loop.advance(10.0); // clamped to 0.25 s = 15 steps
    DG_CHECK_EQ(result.ticks_run, std::uint32_t{15});
    DG_CHECK_EQ(result.dropped_steps, std::uint32_t{0});
    DG_CHECK_NEAR(sm.elapsed(), 0.25, 1e-9);
    DG_CHECK_NEAR(loop.stats().clamped_time, 9.75, 1e-9);
    DG_CHECK_NEAR(loop.stats().real_time, 10.0, 1e-9);
}

DG_TEST(game_loop_variable_mode_clamps_and_forwards_dt) {
    StateMachine sm;
    Log log;
    std::vector<double> update_dts;
    auto a = std::make_unique<TestState>("A", &log);
    a->update_hook = [&](StateMachine&, const TickContext& ctx) {
        update_dts.push_back(ctx.dt);
    };
    sm.request_push(std::move(a));
    sm.apply_transitions();
    log.clear();

    LoopConfig config;
    config.mode = StepMode::Variable;
    config.max_frame_dt = 0.1;
    GameLoop loop(sm, config);

    const AdvanceResult r1 = loop.advance(0.016);
    DG_CHECK_EQ(r1.ticks_run, std::uint32_t{1});
    DG_CHECK_NEAR(r1.interpolation_alpha, 1.0, 1e-12);
    DG_CHECK_NEAR(r1.simulated_time, 0.016, 1e-12);

    const AdvanceResult r2 = loop.advance(0.5); // clamped to 0.1
    DG_CHECK_EQ(r2.ticks_run, std::uint32_t{1});
    DG_CHECK_NEAR(r2.simulated_time, 0.116, 1e-12);
    DG_CHECK_NEAR(loop.stats().clamped_time, 0.4, 1e-12);

    const AdvanceResult r3 = loop.advance(-1.0); // negative treated as 0
    DG_CHECK_EQ(r3.ticks_run, std::uint32_t{1});
    DG_CHECK_NEAR(r3.simulated_time, 0.116, 1e-12);

    DG_CHECK_EQ(update_dts.size(), std::size_t{3});
    DG_CHECK_NEAR(update_dts[0], 0.016, 1e-12);
    DG_CHECK_NEAR(update_dts[1], 0.1, 1e-12);
    DG_CHECK_NEAR(update_dts[2], 0.0, 1e-12);
    DG_CHECK_EQ(sm.tick_index(), std::uint64_t{3});
}

DG_TEST(game_loop_stops_on_empty_stack_and_quit) {
    StateMachine sm;
    LoopConfig config;
    config.mode = StepMode::Fixed;
    config.fixed_dt = 1.0 / 60.0;
    config.stop_on_empty_stack = true;
    GameLoop loop(sm, config);

    DG_CHECK(loop.should_stop());
    DG_CHECK_EQ(loop.run_fixed_ticks(5), std::uint64_t{0});
    DG_CHECK_EQ(loop.advance(1.0 / 60.0).ticks_run, std::uint32_t{0});

    // State pops itself on tick 3 -> loop stops after tick 3.
    Log log;
    auto a = std::make_unique<TestState>("A", &log);
    a->update_hook = [](StateMachine& m, const TickContext& ctx) {
        if (ctx.tick == 3) {
            m.request_pop();
        }
    };
    sm.request_push(std::move(a));
    sm.apply_transitions();
    DG_CHECK(!loop.should_stop());
    DG_CHECK_EQ(loop.run_fixed_ticks(10), std::uint64_t{3});
    DG_CHECK(sm.empty());
    DG_CHECK_EQ(sm.tick_index(), std::uint64_t{3});

    // State requests quit on tick 5 -> loop stops after tick 5.
    auto b = std::make_unique<TestState>("B", &log);
    b->update_hook = [](StateMachine& m, const TickContext& ctx) {
        if (ctx.tick == 5) {
            m.request_quit();
        }
    };
    sm.request_push(std::move(b));
    sm.apply_transitions();
    DG_CHECK(!loop.should_stop());
    DG_CHECK_EQ(loop.run_fixed_ticks(10), std::uint64_t{2}); // ticks 4 and 5
    DG_CHECK(sm.quit_requested());
    DG_CHECK(loop.should_stop());
    DG_CHECK_EQ(loop.run_fixed_ticks(10), std::uint64_t{0});
    DG_CHECK_EQ(sm.tick_index(), std::uint64_t{5});
}

DG_TEST(game_loop_allows_empty_stack_when_configured) {
    StateMachine sm;
    LoopConfig config;
    config.mode = StepMode::Fixed;
    config.fixed_dt = 1.0 / 60.0;
    config.stop_on_empty_stack = false;
    GameLoop loop(sm, config);

    DG_CHECK(!loop.should_stop());
    const AdvanceResult result = loop.advance(1.0 / 60.0);
    DG_CHECK_EQ(result.ticks_run, std::uint32_t{1});
    DG_CHECK(!result.rendered); // nothing on stack to draw
    DG_CHECK_EQ(sm.tick_index(), std::uint64_t{1});
    DG_CHECK_EQ(sm.stats().updates, std::uint64_t{0});
    DG_CHECK_EQ(sm.stats().renders, std::uint64_t{0});
    DG_CHECK_EQ(loop.stats().renders, std::uint64_t{1});
}

DG_TEST(game_loop_run_fixed_ticks_exact_count) {
    StateMachine sm;
    Log log;
    sm.request_push(std::make_unique<TestState>("A", &log));
    sm.apply_transitions();
    log.clear();

    LoopConfig config;
    config.fixed_dt = 1.0 / 120.0;
    GameLoop loop(sm, config);
    DG_CHECK_EQ(loop.run_fixed_ticks(100), std::uint64_t{100});
    DG_CHECK_EQ(sm.tick_index(), std::uint64_t{100});
    DG_CHECK_NEAR(sm.elapsed(), 100.0 / 120.0, 1e-9);
    DG_CHECK_EQ(sm.stats().updates, std::uint64_t{100});
    DG_CHECK_EQ(sm.stats().renders, std::uint64_t{100});
    DG_CHECK_EQ(loop.stats().ticks, std::uint64_t{100});
    DG_CHECK_EQ(loop.stats().frames, std::uint64_t{100});
}

// ---------------------------------------------------------------------------
// Placeholder boot -> title -> gameplay sequence
// ---------------------------------------------------------------------------

DG_TEST(placeholder_sequence_full_default_script) {
    HeadlessOptions options;
    HeadlessHost host(options);
    const HeadlessResult result = host.run();

    DG_CHECK_EQ(result.ticks_run, std::uint64_t{120});
    DG_CHECK_EQ(result.tick_budget, std::uint64_t{120});
    DG_CHECK(result.quit_requested);
    DG_CHECK(result.stack_empty);
    DG_CHECK(!result.stopped_early); // quit happened on the last budgeted tick (120 of 120)
    DG_CHECK_EQ(result.events_dispatched, std::uint64_t{5});
    DG_CHECK_EQ(result.gameplay_ticks, std::uint64_t{50});
    DG_CHECK_NEAR(result.placeholder_score, 50.0, 1e-9);
    DG_CHECK_NEAR(result.simulated_time, 2.0, 1e-9);
    DG_CHECK(result.final_stack.empty());

    const std::string expected_trace =
        "1:enter:boot; 15:exit:boot; 15:enter:title; 30:exit:title; 30:enter:gameplay; "
        "60:pause:gameplay; 60:enter:pause; 70:exit:pause; 70:resume:gameplay; "
        "90:exit:gameplay; 90:enter:title; 120:exit:title";
    DG_CHECK_EQ(trace_string(result.trace), expected_trace);
}

DG_TEST(placeholder_sequence_deterministic_repeat) {
    const HeadlessResult first = HeadlessHost().run();
    const HeadlessResult second = HeadlessHost().run();
    DG_CHECK_EQ(trace_string(first.trace), trace_string(second.trace));
    DG_CHECK_EQ(first.ticks_run, second.ticks_run);
    DG_CHECK_EQ(first.simulated_time, second.simulated_time);
    DG_CHECK_EQ(first.placeholder_score, second.placeholder_score);
    DG_CHECK_EQ(first.gameplay_ticks, second.gameplay_ticks);
    DG_CHECK_EQ(first.events_dispatched, second.events_dispatched);
    DG_CHECK_EQ(first.machine_stats.transitions_applied,
                second.machine_stats.transitions_applied);
    DG_CHECK_EQ(first.machine_stats.updates, second.machine_stats.updates);
    DG_CHECK_EQ(first.machine_stats.renders, second.machine_stats.renders);
}

DG_TEST(placeholder_no_script_idles_on_title) {
    HeadlessOptions options;
    options.ticks = 60;
    options.use_default_script = false;
    const HeadlessResult result = HeadlessHost(options).run();

    DG_CHECK_EQ(result.ticks_run, std::uint64_t{60});
    DG_CHECK(!result.quit_requested);
    DG_CHECK(!result.stack_empty);
    DG_CHECK(!result.stopped_early);
    DG_CHECK_EQ(result.events_dispatched, std::uint64_t{0});
    DG_CHECK_EQ(result.gameplay_ticks, std::uint64_t{0});
    DG_CHECK(result.final_stack == (std::vector<std::string>{"title"}));
    DG_CHECK_EQ(trace_string(result.trace), "1:enter:boot; 15:exit:boot; 15:enter:title");
}

DG_TEST(placeholder_custom_script_timing) {
    HeadlessOptions options;
    options.ticks = 60;
    options.use_default_script = false;
    options.scripted_events = {
        ScriptedEvent::at(20, event_type::kMenuConfirm),
        ScriptedEvent::at(35, event_type::kMenuCancel),
        ScriptedEvent::at(50, event_type::kMenuCancel),
    };
    const HeadlessResult result = HeadlessHost(options).run();

    DG_CHECK_EQ(result.ticks_run, std::uint64_t{50}); // quit at tick 50 stops early
    DG_CHECK(result.quit_requested);
    DG_CHECK(result.stack_empty);
    DG_CHECK(result.stopped_early);
    DG_CHECK_EQ(result.events_dispatched, std::uint64_t{3});
    DG_CHECK_EQ(result.gameplay_ticks, std::uint64_t{15}); // ticks 20..34
    DG_CHECK_NEAR(result.placeholder_score, 15.0, 1e-9);

    const std::string expected_trace =
        "1:enter:boot; 15:exit:boot; 15:enter:title; 20:exit:title; 20:enter:gameplay; "
        "35:exit:gameplay; 35:enter:title; 50:exit:title";
    DG_CHECK_EQ(trace_string(result.trace), expected_trace);
}

DG_TEST(placeholder_variable_mode_matches_fixed_for_same_dt) {
    HeadlessOptions fixed_options;
    HeadlessOptions variable_options;
    variable_options.mode = StepMode::Variable;
    const HeadlessResult fixed_result = HeadlessHost(fixed_options).run();
    const HeadlessResult variable_result = HeadlessHost(variable_options).run();

    DG_CHECK_EQ(variable_result.ticks_run, fixed_result.ticks_run);
    DG_CHECK_EQ(variable_result.events_dispatched, fixed_result.events_dispatched);
    DG_CHECK_EQ(variable_result.gameplay_ticks, fixed_result.gameplay_ticks);
    DG_CHECK_EQ(variable_result.placeholder_score, fixed_result.placeholder_score);
    DG_CHECK_EQ(trace_string(variable_result.trace), trace_string(fixed_result.trace));
    DG_CHECK_NEAR(variable_result.simulated_time, fixed_result.simulated_time, 1e-9);
}

DG_TEST(placeholder_custom_boot_duration_shifts_title_entry) {
    HeadlessOptions options;
    options.ticks = 40;
    options.use_default_script = false;
    options.placeholder.boot_duration_seconds = 0.5; // 30 ticks at 60 Hz
    const HeadlessResult result = HeadlessHost(options).run();

    DG_CHECK_EQ(result.ticks_run, std::uint64_t{40});
    DG_CHECK(result.final_stack == (std::vector<std::string>{"title"}));
    DG_CHECK_EQ(trace_string(result.trace), "1:enter:boot; 30:exit:boot; 30:enter:title");
}

DG_TEST(placeholder_lifecycle_observer_events) {
    HeadlessOptions options;
    options.ticks = 40;
    options.use_default_script = false;
    options.placeholder.boot_duration_seconds = 0.1; // 6 ticks at 60 Hz
    options.scripted_events = {
        ScriptedEvent::at(20, event_type::kMenuConfirm),
        ScriptedEvent::at(25, event_type::kMenuCancel),
        ScriptedEvent::at(30, event_type::kMenuConfirm),
    };
    std::vector<std::string> events;
    int frames = 0;
    double last_dt = 0.0;
    options.observer.on_lifecycle = [&events](HeadlessLifecycleEvent event) {
        switch (event) {
        case HeadlessLifecycleEvent::BootEntered:
            events.push_back("boot");
            break;
        case HeadlessLifecycleEvent::TitleEntered:
            events.push_back("title");
            break;
        case HeadlessLifecycleEvent::GameplayEntered:
            events.push_back("gameplay");
            break;
        }
    };
    options.observer.on_frame = [&frames, &last_dt](double dt) {
        ++frames;
        last_dt = dt;
    };
    const HeadlessResult result = HeadlessHost(options).run();

    DG_CHECK_EQ(result.ticks_run, std::uint64_t{40});
    DG_CHECK_EQ(events.size(), std::size_t{3});
    DG_CHECK_EQ(events[0], std::string("boot"));
    DG_CHECK_EQ(events[1], std::string("title"));
    DG_CHECK_EQ(events[2], std::string("gameplay")); // re-entering gameplay is not re-reported
    DG_CHECK_EQ(frames, 40);
    DG_CHECK_NEAR(last_dt, 1.0 / 60.0, 1e-9);
}

// ---------------------------------------------------------------------------
// Runner
// ---------------------------------------------------------------------------

int main() {
    const auto& tests = dg::test::registry();
    int failed_tests = 0;
    std::printf("Running %llu dg_core_state tests\n",
                static_cast<unsigned long long>(tests.size()));
    for (const auto& test : tests) {
        const int before = dg::test::failure_count();
        std::printf("[ RUN  ] %s\n", test.name.c_str());
        test.fn();
        const int after = dg::test::failure_count();
        if (after == before) {
            std::printf("[  OK  ] %s\n", test.name.c_str());
        } else {
            std::printf("[ FAIL ] %s (%d failed checks)\n", test.name.c_str(), after - before);
            ++failed_tests;
        }
    }
    const int total = static_cast<int>(tests.size());
    std::printf("Summary: %d/%d tests passed, %d failed checks\n", total - failed_tests, total,
                dg::test::failure_count());
    return failed_tests == 0 ? 0 : 1;
}
