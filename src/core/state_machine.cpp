#include "core/state_machine.h"

#include <algorithm>
#include <cmath>

namespace dg::core {

namespace {
double clamp_alpha(double alpha) {
    if (!(alpha >= 0.0)) { // also catches NaN
        return 0.0;
    }
    if (alpha > 1.0) {
        return 1.0;
    }
    return alpha;
}
} // namespace

StateMachine::StateMachine(StateMachineConfig config)
    : config_(config),
      events_(),
      render_backend_(config.render_backend) {
    if (config_.max_depth < 1) {
        config_.max_depth = 1;
    }
    if (config_.max_transitions_per_pass < 1) {
        config_.max_transitions_per_pass = 1;
    }
}

StateMachine::~StateMachine() = default;

void StateMachine::request_push(std::unique_ptr<State> state) {
    ++stats_.transitions_requested;
    Transition t;
    t.kind = TransitionKind::Push;
    t.state = std::move(state);
    pending_.push_back(std::move(t));
}

void StateMachine::request_pop() {
    ++stats_.transitions_requested;
    Transition t;
    t.kind = TransitionKind::Pop;
    pending_.push_back(std::move(t));
}

void StateMachine::request_replace(std::unique_ptr<State> state) {
    ++stats_.transitions_requested;
    Transition t;
    t.kind = TransitionKind::Replace;
    t.state = std::move(state);
    pending_.push_back(std::move(t));
}

void StateMachine::request_clear() {
    ++stats_.transitions_requested;
    Transition t;
    t.kind = TransitionKind::Clear;
    pending_.push_back(std::move(t));
}

void StateMachine::request_quit(bool quit) { quit_requested_ = quit; }

const State* StateMachine::state_at(std::size_t index) const {
    if (index >= stack_.size()) {
        return nullptr;
    }
    return stack_[index].get();
}

std::string_view StateMachine::top_name() const {
    if (stack_.empty()) {
        return {};
    }
    return stack_.back()->name();
}

std::vector<std::string> StateMachine::stack_names() const {
    std::vector<std::string> names;
    names.reserve(stack_.size());
    for (const auto& state : stack_) {
        names.emplace_back(state->name());
    }
    return names;
}

void StateMachine::apply_one(Transition&& transition) {
    switch (transition.kind) {
    case TransitionKind::Push: {
        if (!transition.state || stack_.size() >= config_.max_depth) {
            ++stats_.rejected_transitions;
            return;
        }
        if (!stack_.empty()) {
            stack_.back()->on_pause(*this);
        }
        stack_.push_back(std::move(transition.state));
        stack_.back()->on_enter(*this);
        return;
    }
    case TransitionKind::Pop: {
        if (stack_.empty()) {
            ++stats_.rejected_transitions;
            return;
        }
        stack_.back()->on_exit(*this);
        stack_.pop_back();
        if (!stack_.empty()) {
            stack_.back()->on_resume(*this);
        }
        return;
    }
    case TransitionKind::Replace: {
        if (!transition.state) {
            ++stats_.rejected_transitions;
            return;
        }
        if (stack_.empty()) {
            // Replace on an empty stack behaves like Push.
            stack_.push_back(std::move(transition.state));
            stack_.back()->on_enter(*this);
            return;
        }
        // Underlying states stay paused: no on_pause/on_resume across a replace.
        stack_.back()->on_exit(*this);
        stack_.back() = std::move(transition.state);
        stack_.back()->on_enter(*this);
        return;
    }
    case TransitionKind::Clear: {
        // Exit top -> bottom with no resume callbacks.
        while (!stack_.empty()) {
            stack_.back()->on_exit(*this);
            stack_.pop_back();
        }
        return;
    }
    }
}

std::size_t StateMachine::apply_transitions() {
    std::size_t applied = 0;
    while (!pending_.empty() && applied < config_.max_transitions_per_pass) {
        Transition transition = std::move(pending_.front());
        pending_.pop_front();
        apply_one(std::move(transition));
        ++applied;
        ++stats_.transitions_applied;
    }
    return applied;
}

std::size_t StateMachine::dispatch_events_impl(std::uint32_t max_events,
                                               std::size_t& transitions_applied) {
    std::size_t dispatched = 0;
    const bool limited = max_events != 0;
    while (!events_.empty() && (!limited || dispatched < max_events)) {
        if (quit_requested_) {
            break;
        }
        Event event;
        events_.pop(event);
        ++dispatched;
        ++stats_.events_dispatched;

        // Deliver top -> bottom until consumed. The stack cannot change while
        // the event bubbles because all mutation requests are deferred.
        for (std::size_t i = stack_.size(); i-- > 0;) {
            State* state = stack_[i].get();
            if (state->handle_event(*this, event) == EventResult::Consumed) {
                break;
            }
        }

        // Apply transitions requested by the handler before the next event.
        transitions_applied += apply_transitions();
        if (quit_requested_) {
            break;
        }
    }
    if (limited && !events_.empty() && dispatched >= max_events) {
        ++stats_.event_budget_exhausted_ticks;
    }
    return dispatched;
}

std::size_t StateMachine::dispatch_events(std::uint32_t max_events) {
    std::size_t transitions_applied = 0;
    return dispatch_events_impl(max_events, transitions_applied);
}

TickReport StateMachine::step(double dt) {
    TickReport report;
    if (!(dt > 0.0)) { // also catches NaN
        dt = 0.0;
    }
    ++tick_index_;
    elapsed_ += dt;
    ++stats_.ticks;
    report.tick = tick_index_;

    // Phase 1: transitions queued before this tick (e.g. initial push).
    report.transitions_applied += apply_transitions();

    // Phase 2: queued events, oldest first. Transitions requested by handlers
    // are applied between events (inside dispatch_events_impl).
    report.events_dispatched =
        dispatch_events_impl(config_.max_events_per_tick, report.transitions_applied);

    // Phase 3: update the top state only.
    if (!stack_.empty() && !quit_requested_) {
        TickContext ctx;
        ctx.tick = tick_index_;
        ctx.dt = dt;
        ctx.elapsed = elapsed_;
        stack_.back()->update(*this, ctx);
        ++stats_.updates;
        report.updated = true;
    }

    // Phase 4: transitions requested during update take effect before render.
    report.transitions_applied += apply_transitions();

    return report;
}

bool StateMachine::render(double interpolation_alpha) {
    if (stack_.empty()) {
        return false;
    }
    ++render_frame_;
    RenderContext ctx;
    ctx.frame = render_frame_;
    ctx.tick = tick_index_;
    ctx.elapsed = elapsed_;
    ctx.interpolation_alpha = clamp_alpha(interpolation_alpha);
    ctx.backend = render_backend_;
    // Bottom -> top so overlays draw on top of paused states.
    for (const auto& state : stack_) {
        state->render(*this, ctx);
    }
    ++stats_.renders;
    return true;
}

TickReport StateMachine::run_tick(double dt, double interpolation_alpha) {
    TickReport report = step(dt);
    report.rendered = render(interpolation_alpha);
    return report;
}

} // namespace dg::core
