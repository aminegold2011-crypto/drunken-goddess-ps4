#include "core/placeholder_states.h"

#include "core/event.h"

namespace dg::core::placeholder {

namespace {

constexpr double kTimeEpsilon = 1e-9;

bool handle_global_events(StateMachine& sm, const Event& event) {
    if (event.type == event_type::kAppQuit) {
        sm.request_clear();
        sm.request_quit();
        return true;
    }
    return false;
}

class BootState final : public State {
public:
    explicit BootState(std::shared_ptr<PlaceholderContext> ctx) : ctx_(std::move(ctx)) {}

    std::string_view name() const override { return kBootStateName; }

    void on_enter(StateMachine& sm) override { ctx_->record("enter", name(), sm.tick_index()); }
    void on_exit(StateMachine& sm) override { ctx_->record("exit", name(), sm.tick_index()); }
    void on_pause(StateMachine& sm) override { ctx_->record("pause", name(), sm.tick_index()); }
    void on_resume(StateMachine& sm) override { ctx_->record("resume", name(), sm.tick_index()); }

    EventResult handle_event(StateMachine& sm, const Event& event) override {
        if (handle_global_events(sm, event)) {
            return EventResult::Consumed;
        }
        return EventResult::PassThrough;
    }

    void update(StateMachine& sm, const TickContext& tick) override {
        elapsed_ += tick.dt;
        if (elapsed_ + kTimeEpsilon >= ctx_->config.boot_duration_seconds) {
            sm.request_replace(make_title_state(ctx_));
        }
    }

private:
    std::shared_ptr<PlaceholderContext> ctx_;
    double elapsed_ = 0.0;
};

class TitleState final : public State {
public:
    explicit TitleState(std::shared_ptr<PlaceholderContext> ctx) : ctx_(std::move(ctx)) {}

    std::string_view name() const override { return kTitleStateName; }

    void on_enter(StateMachine& sm) override { ctx_->record("enter", name(), sm.tick_index()); }
    void on_exit(StateMachine& sm) override { ctx_->record("exit", name(), sm.tick_index()); }
    void on_pause(StateMachine& sm) override { ctx_->record("pause", name(), sm.tick_index()); }
    void on_resume(StateMachine& sm) override { ctx_->record("resume", name(), sm.tick_index()); }

    EventResult handle_event(StateMachine& sm, const Event& event) override {
        if (handle_global_events(sm, event)) {
            return EventResult::Consumed;
        }
        switch (event.type) {
        case event_type::kMenuConfirm:
            sm.request_replace(make_gameplay_state(ctx_));
            return EventResult::Consumed;
        case event_type::kMenuCancel: // cancel on the title placeholder quits
            sm.request_clear();
            sm.request_quit();
            return EventResult::Consumed;
        default:
            return EventResult::PassThrough;
        }
    }

private:
    std::shared_ptr<PlaceholderContext> ctx_;
};

class GameplayState final : public State {
public:
    explicit GameplayState(std::shared_ptr<PlaceholderContext> ctx) : ctx_(std::move(ctx)) {}

    std::string_view name() const override { return kGameplayStateName; }

    void on_enter(StateMachine& sm) override { ctx_->record("enter", name(), sm.tick_index()); }
    void on_exit(StateMachine& sm) override { ctx_->record("exit", name(), sm.tick_index()); }
    void on_pause(StateMachine& sm) override { ctx_->record("pause", name(), sm.tick_index()); }
    void on_resume(StateMachine& sm) override { ctx_->record("resume", name(), sm.tick_index()); }

    EventResult handle_event(StateMachine& sm, const Event& event) override {
        if (handle_global_events(sm, event)) {
            return EventResult::Consumed;
        }
        switch (event.type) {
        case event_type::kMenuPause:
            sm.request_push(make_pause_state(ctx_));
            return EventResult::Consumed;
        case event_type::kMenuCancel:
            // Title was replaced (not paused) when entering Gameplay, so return
            // to Title with replace; push/pop is reserved for overlay states.
            sm.request_replace(make_title_state(ctx_));
            return EventResult::Consumed;
        default:
            return EventResult::PassThrough;
        }
    }

    void update(StateMachine& sm, const TickContext& tick) override {
        (void)sm;
        (void)tick;
        ctx_->gameplay_ticks += 1;
        ctx_->placeholder_score += ctx_->config.score_per_tick;
    }

private:
    std::shared_ptr<PlaceholderContext> ctx_;
};

class PauseState final : public State {
public:
    explicit PauseState(std::shared_ptr<PlaceholderContext> ctx) : ctx_(std::move(ctx)) {}

    std::string_view name() const override { return kPauseStateName; }

    void on_enter(StateMachine& sm) override { ctx_->record("enter", name(), sm.tick_index()); }
    void on_exit(StateMachine& sm) override { ctx_->record("exit", name(), sm.tick_index()); }
    void on_pause(StateMachine& sm) override { ctx_->record("pause", name(), sm.tick_index()); }
    void on_resume(StateMachine& sm) override { ctx_->record("resume", name(), sm.tick_index()); }

    EventResult handle_event(StateMachine& sm, const Event& event) override {
        if (handle_global_events(sm, event)) {
            return EventResult::Consumed;
        }
        switch (event.type) {
        case event_type::kMenuConfirm:
        case event_type::kMenuCancel:
        case event_type::kMenuPause:
            sm.request_pop(); // resume Gameplay underneath
            return EventResult::Consumed;
        default:
            return EventResult::PassThrough;
        }
    }

private:
    std::shared_ptr<PlaceholderContext> ctx_;
};

} // namespace

std::unique_ptr<State> make_boot_state(std::shared_ptr<PlaceholderContext> ctx) {
    return std::make_unique<BootState>(std::move(ctx));
}

std::unique_ptr<State> make_title_state(std::shared_ptr<PlaceholderContext> ctx) {
    return std::make_unique<TitleState>(std::move(ctx));
}

std::unique_ptr<State> make_gameplay_state(std::shared_ptr<PlaceholderContext> ctx) {
    return std::make_unique<GameplayState>(std::move(ctx));
}

std::unique_ptr<State> make_pause_state(std::shared_ptr<PlaceholderContext> ctx) {
    return std::make_unique<PauseState>(std::move(ctx));
}

void install_placeholder_boot(StateMachine& machine, std::shared_ptr<PlaceholderContext> ctx) {
    machine.request_push(make_boot_state(std::move(ctx)));
}

} // namespace dg::core::placeholder
