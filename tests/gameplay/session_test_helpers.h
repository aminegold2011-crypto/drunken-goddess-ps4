// Shared helpers for the r15 main-game session controller host tests.
#pragma once

#include <cctype>
#include <cstdint>
#include <memory>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "core/state_machine.h"
#include "gameplay/main_game_session.h"

namespace dg::test::session_helpers {

using namespace dg::gameplay::session;

inline bool is_word_char(char ch) {
    const unsigned char c = static_cast<unsigned char>(ch);
    return std::isalnum(c) != 0 || ch == '_';
}

inline bool contains_token(std::string_view text, std::string_view token) {
    if (token.empty()) {
        return false;
    }
    std::size_t pos = 0;
    while ((pos = text.find(token, pos)) != std::string_view::npos) {
        const bool left_ok = pos == 0 || !is_word_char(text[pos - 1]);
        const std::size_t end = pos + token.size();
        const bool right_ok = end == text.size() || !is_word_char(text[end]);
        if (left_ok && right_ok) {
            return true;
        }
        pos += token.size();
    }
    return false;
}

inline bool trace_has(const SessionContext& ctx, std::string_view action,
                      std::string_view state = {}, std::string_view detail_sub = {}) {
    for (const SessionTraceEntry& entry : ctx.trace) {
        if (entry.action != action) {
            continue;
        }
        if (!state.empty() && entry.state != state) {
            continue;
        }
        if (!detail_sub.empty() && entry.detail.find(detail_sub) == std::string::npos) {
            continue;
        }
        return true;
    }
    return false;
}

inline int trace_count(const SessionContext& ctx, std::string_view action,
                       std::string_view state = {}, std::string_view detail_sub = {}) {
    int count = 0;
    for (const SessionTraceEntry& entry : ctx.trace) {
        if (entry.action != action) {
            continue;
        }
        if (!state.empty() && entry.state != state) {
            continue;
        }
        if (!detail_sub.empty() && entry.detail.find(detail_sub) == std::string::npos) {
            continue;
        }
        ++count;
    }
    return count;
}

inline bool has_transition(const SessionContext& ctx, std::string_view tid) {
    for (const SessionTraceEntry& entry : ctx.trace) {
        if (entry.action == "transition" && contains_token(entry.detail, tid)) {
            return true;
        }
    }
    return false;
}

inline int transition_count(const SessionContext& ctx, std::string_view tid) {
    int count = 0;
    for (const SessionTraceEntry& entry : ctx.trace) {
        if (entry.action == "transition" && contains_token(entry.detail, tid)) {
            ++count;
        }
    }
    return count;
}

// Test rig: owns memory services plus a d08 machine and an r15 session.
class Rig {
public:
    std::shared_ptr<MemoryScriptRunner> scripts;
    std::shared_ptr<MemoryProgressService> progress;
    std::shared_ptr<MemoryPresentationService> presentation;
    std::shared_ptr<MemorySearchModeService> search_mode;
    std::shared_ptr<MemoryMapNavigationService> navigation;
    std::shared_ptr<MemoryGameMenuService> game_menu;

    dg::core::StateMachine machine;
    MainGameSession session;
    std::uint64_t ticks = 0;

    explicit Rig(SessionDependencies deps = {}, bool complete_async = true)
        : scripts(std::static_pointer_cast<MemoryScriptRunner>(
              deps.scripts ? deps.scripts
                           : std::make_shared<MemoryScriptRunner>(complete_async))),
          progress(std::static_pointer_cast<MemoryProgressService>(
              deps.progress ? deps.progress : std::make_shared<MemoryProgressService>())),
          presentation(std::static_pointer_cast<MemoryPresentationService>(
              deps.presentation ? deps.presentation
                                : std::make_shared<MemoryPresentationService>())),
          search_mode(std::static_pointer_cast<MemorySearchModeService>(
              deps.search_mode ? deps.search_mode
                               : std::make_shared<MemorySearchModeService>())),
          navigation(std::static_pointer_cast<MemoryMapNavigationService>(
              deps.navigation ? deps.navigation
                              : std::make_shared<MemoryMapNavigationService>())),
          game_menu(std::static_pointer_cast<MemoryGameMenuService>(
              deps.game_menu ? deps.game_menu : std::make_shared<MemoryGameMenuService>())),
          machine(),
          session(adopt(std::move(deps), scripts, progress, presentation, search_mode,
                        navigation, game_menu)) {}

    SessionContext& ctx() { return *session.context(); }
    const SessionContext& ctx() const { return *session.context(); }
    std::shared_ptr<SessionContext> ctx_ptr() const { return session.context(); }

    void step(int count = 1) {
        for (int i = 0; i < count; ++i) {
            machine.step(1.0 / 60.0);
            ++ticks;
        }
    }

    void push(dg::core::EventType type) { (void)machine.events().push(type); }

    template <typename T>
    void push_payload(dg::core::EventType type, const T& payload) {
        (void)machine.events().push(dg::core::Event::make(type, payload));
    }

    void enter(StateIndex index) {
        session.enter_state(machine, index);
        step();
    }

private:
    static SessionDependencies adopt(SessionDependencies deps,
                                     const std::shared_ptr<MemoryScriptRunner>& s,
                                     const std::shared_ptr<MemoryProgressService>& p,
                                     const std::shared_ptr<MemoryPresentationService>& pr,
                                     const std::shared_ptr<MemorySearchModeService>& sm,
                                     const std::shared_ptr<MemoryMapNavigationService>& nav,
                                     const std::shared_ptr<MemoryGameMenuService>& gm) {
        deps.scripts = s;
        deps.progress = p;
        deps.presentation = pr;
        deps.search_mode = sm;
        deps.navigation = nav;
        deps.game_menu = gm;
        return deps;
    }
};

inline std::string top_name(const Rig& rig) {
    return std::string(rig.machine.top_name());
}

}  // namespace dg::test::session_helpers
