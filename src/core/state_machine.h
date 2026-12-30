// Drunken Goddess Reflux PS4 port - deterministic game state stack.
//
// StateMachine owns a stack of States (bottom -> top). All stack mutations are
// deferred requests applied at well-defined transition points, so states can
// safely request push/pop/replace/clear from any callback (on_enter, on_exit,
// handle_event, update) without invalidating the machine mid-callback.
//
// See docs/architecture/core_loop.md for the full tick contract and diagram.
#pragma once

#include <cstddef>
#include <cstdint>
#include <deque>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

#include "core/event_queue.h"

namespace dg::core {

class StateMachine;

// Timing information handed to State::update().
struct TickContext {
    std::uint64_t tick = 0; // 1-based tick index being simulated
    double dt = 0.0;        // simulated seconds for this tick (fixed_dt in fixed mode)
    double elapsed = 0.0;   // accumulated simulated seconds including this tick
};

// Information handed to State::render(). Render must be side-effect free with
// respect to the state stack; transition requests made during render are
// deferred to the next tick's transition point.
struct RenderContext {
    std::uint64_t frame = 0;          // 1-based render counter (non-empty renders only)
    std::uint64_t tick = 0;           // most recent simulated tick index
    double elapsed = 0.0;             // simulated seconds at last tick
    double interpolation_alpha = 1.0; // [0,1] render interpolation factor
    void* backend = nullptr;          // optional host renderer backend (d04 hook)
};

enum class EventResult : std::uint8_t {
    PassThrough = 0, // let the state below handle the event
    Consumed = 1,    // stop bubbling
};

// Base class for all game states. Only the top state receives update();
// every state on the stack is rendered bottom -> top (overlays draw last).
class State {
public:
    virtual ~State() = default;

    virtual std::string_view name() const = 0;

    // Called when the state is pushed/replaced in (stack top == this state).
    virtual void on_enter(StateMachine& sm) { (void)sm; }
    // Called before the state is removed from the stack (stack top == this state).
    virtual void on_exit(StateMachine& sm) { (void)sm; }
    // Called when another state is pushed on top of this state.
    virtual void on_pause(StateMachine& sm) { (void)sm; }
    // Called when the state above this one is popped and this becomes top again.
    virtual void on_resume(StateMachine& sm) { (void)sm; }

    // Events are delivered top -> bottom until one state returns Consumed.
    virtual EventResult handle_event(StateMachine& sm, const Event& event) {
        (void)sm;
        (void)event;
        return EventResult::PassThrough;
    }

    // Called once per tick for the top state only.
    virtual void update(StateMachine& sm, const TickContext& ctx) {
        (void)sm;
        (void)ctx;
    }

    // Called for every state on the stack, bottom -> top, once per render.
    virtual void render(const StateMachine& sm, RenderContext& ctx) const {
        (void)sm;
        (void)ctx;
    }
};

struct StateMachineConfig {
    // Maximum number of states allowed on the stack; pushes beyond it are
    // rejected (and counted in StateMachineStats::rejected_transitions).
    std::size_t max_depth = 64;
    // Safety valve: at most this many queued transitions are applied per
    // transition point; leftovers stay queued for the next point.
    std::size_t max_transitions_per_pass = 256;
    // Maximum events dispatched per tick; 0 means unlimited. Unprocessed
    // events stay queued for the next tick.
    std::uint32_t max_events_per_tick = 256;
    // Optional opaque renderer backend pointer exposed via RenderContext.
    void* render_backend = nullptr;
};

struct StateMachineStats {
    std::uint64_t ticks = 0;             // ticks started (== tick_index)
    std::uint64_t updates = 0;           // top-state update() calls
    std::uint64_t renders = 0;           // non-empty render() passes
    std::uint64_t events_dispatched = 0; // events popped and delivered
    std::uint64_t transitions_requested = 0;
    std::uint64_t transitions_applied = 0;
    std::uint64_t rejected_transitions = 0; // pop on empty, push at max_depth, null state
    std::uint64_t event_budget_exhausted_ticks = 0;
};

struct TickReport {
    std::uint64_t tick = 0;               // 1-based tick index that ran
    std::size_t transitions_applied = 0;  // transition requests applied during this tick
    std::size_t events_dispatched = 0;    // events delivered during this tick
    bool updated = false;                 // top-state update() ran
    bool rendered = false;                // only set by run_tick()
};

enum class TransitionKind : std::uint8_t { Push, Pop, Replace, Clear };

// Optional non-owning observer for deterministic trace/regression tools (r07).
// Callbacks run synchronously on the state-machine thread after the observed
// operation; pointers are valid only for the duration of the callback.
class StateObserver {
public:
    virtual ~StateObserver() = default;
    // Called after an applied transition (Clear reports one callback per popped
    // state, top -> bottom) and for rejected requests (rejected == true).
    virtual void on_transition(StateMachine& sm, TransitionKind kind, const State* subject,
                               const State* replaced, std::size_t depth_before,
                               std::size_t depth_after, bool rejected) {
        (void)sm;
        (void)kind;
        (void)subject;
        (void)replaced;
        (void)depth_before;
        (void)depth_after;
        (void)rejected;
    }
    // Called after an event has bubbled through the stack, before transitions
    // requested by the handlers are applied. last_state is nullptr if empty.
    virtual void on_event(StateMachine& sm, const Event& event, bool consumed,
                          const State* last_state) {
        (void)sm;
        (void)event;
        (void)consumed;
        (void)last_state;
    }
    // Called after each state's render() call, bottom -> top.
    virtual void on_render(StateMachine& sm, const State& state, const RenderContext& ctx) {
        (void)sm;
        (void)state;
        (void)ctx;
    }
};

// Deterministic state stack + event dispatch core.
// Not thread-safe; drive it from one thread (the host loop).
class StateMachine {
public:
    explicit StateMachine(StateMachineConfig config = {});
    ~StateMachine();

    StateMachine(const StateMachine&) = delete;
    StateMachine& operator=(const StateMachine&) = delete;
    StateMachine(StateMachine&&) = delete;
    StateMachine& operator=(StateMachine&&) = delete;

    EventQueue& events() { return events_; }
    const EventQueue& events() const { return events_; }

    // --- Deferred transition requests (applied at the next transition point) ---
    void request_push(std::unique_ptr<State> state);
    void request_pop();
    void request_replace(std::unique_ptr<State> state);
    void request_clear();
    void request_quit(bool quit = true);
    bool quit_requested() const { return quit_requested_; }

    std::size_t pending_transition_count() const { return pending_.size(); }
    bool has_pending_transitions() const { return !pending_.empty(); }

    // --- Stack inspection (0-based index, bottom == 0) ---
    bool empty() const { return stack_.empty(); }
    std::size_t depth() const { return stack_.size(); }
    State* top() { return stack_.empty() ? nullptr : stack_.back().get(); }
    const State* top() const { return stack_.empty() ? nullptr : stack_.back().get(); }
    const State* state_at(std::size_t index) const;
    std::string_view top_name() const;
    std::vector<std::string> stack_names() const;
    // Append the stack names joined by ',' ("-" when empty) without allocating
    // a temporary vector; used on the per-tick runtime trace path (p34).
    void append_stack_names(std::string& out) const;

    // --- Tick phases (driven by GameLoop; public for direct control/tests) ---
    // Applies queued transitions FIFO, up to config().max_transitions_per_pass.
    std::size_t apply_transitions();
    // Dispatches queued events oldest-first (max_events == 0 => unlimited),
    // applying pending transitions after each event. Returns events dispatched.
    std::size_t dispatch_events(std::uint32_t max_events);
    // One simulation tick: apply pending transitions -> dispatch events ->
    // update top state -> apply transitions requested during update.
    TickReport step(double dt);
    // Renders every state bottom -> top. Returns false if the stack is empty.
    bool render(double interpolation_alpha = 1.0);
    // Convenience: step(dt) followed by render(interpolation_alpha).
    TickReport run_tick(double dt, double interpolation_alpha = 1.0);

    // --- Diagnostics ---
    std::uint64_t tick_index() const { return tick_index_; }
    std::uint64_t render_frame() const { return render_frame_; }
    double elapsed() const { return elapsed_; }
    void set_render_backend(void* backend) { render_backend_ = backend; }
    void* render_backend() const { return render_backend_; }
    // Optional observer (not owned, nullptr to disable). Used by the r07
    // replay/trace harness; does not affect state machine behavior.
    void set_observer(StateObserver* observer) { observer_ = observer; }
    StateObserver* observer() const { return observer_; }
    const StateMachineConfig& config() const { return config_; }
    const StateMachineStats& stats() const { return stats_; }

private:
    struct Transition {
        TransitionKind kind = TransitionKind::Pop;
        std::unique_ptr<State> state;
    };

    void apply_one(Transition&& transition);
    std::size_t dispatch_events_impl(std::uint32_t max_events, std::size_t& transitions_applied);

    StateMachineConfig config_;
    EventQueue events_;
    std::deque<std::unique_ptr<State>> stack_;
    std::deque<Transition> pending_;

    std::uint64_t tick_index_ = 0;
    std::uint64_t render_frame_ = 0;
    double elapsed_ = 0.0;
    bool quit_requested_ = false;
    void* render_backend_ = nullptr;
    StateObserver* observer_ = nullptr;
    StateMachineStats stats_;
};

} // namespace dg::core
