// Shared helpers for the g03 search-mode and collection host tests.
#pragma once

#include <algorithm>
#include <cstddef>
#include <string_view>
#include <vector>

#include "gameplay/search_collection.h"

namespace dg::test::search_helpers {

using namespace dg::gameplay::search;

inline bool contains_text(const std::vector<std::string_view>& values, std::string_view needle) {
    return std::find(values.begin(), values.end(), needle) != values.end();
}

inline int count_event(const std::vector<SearchEvent>& events, EventType type) {
    int count = 0;
    for (const auto& event : events) {
        if (event.type == type) ++count;
    }
    return count;
}

inline const SearchEvent* first_event(const std::vector<SearchEvent>& events, EventType type) {
    for (const auto& event : events) {
        if (event.type == type) return &event;
    }
    return nullptr;
}

inline bool events_have_known_rules(const std::vector<SearchEvent>& events) {
    for (const auto& event : events) {
        if (event.type == EventType::Unknown) return false;
        const EvidenceRef* ref = find_evidence(event.rule_id);
        if (ref == nullptr) return false;
        if (event.confidence != ref->confidence) return false;
    }
    return true;
}

inline SearchState active_state(const Catalog& catalog, bool lose = false) {
    SearchState state = make_initial_state(catalog);
    state.search_active = true;
    state.last_result = lose ? SearchResult::Lose : SearchResult::Win;
    state.is_won = !lose;
    state.lose_search = lose;
    return state;
}

inline const FamTalkChoiceOption* find_option(const std::vector<FamTalkChoiceOption>& options,
                                             FamTalkChoice choice) {
    for (const auto& option : options) {
        if (option.choice == choice) return &option;
    }
    return nullptr;
}

inline std::vector<FamTalkChoice> option_choices(const std::vector<FamTalkChoiceOption>& options) {
    std::vector<FamTalkChoice> choices;
    for (const auto& option : options) choices.push_back(option.choice);
    return choices;
}

}  // namespace dg::test::search_helpers
