// Drunken Goddess Reflux PS4 port - decoded EventScript event bridge (fix12
// R2-3).
#include "gameplay/story_event_bridge.h"

#include <utility>

namespace dg::gameplay::session {
namespace {

using dg::event_runtime::EventRouter;
using dg::event_runtime::RouterStats;

template <typename Map>
Map map_delta(const Map& after, const Map& before) {
    Map delta;
    for (const auto& entry : after) {
        const auto it = before.find(entry.first);
        const int old_value = it == before.end() ? 0 : it->second;
        if (entry.second != old_value) {
            delta.emplace(entry.first, entry.second - old_value);
        }
    }
    return delta;
}

StoryEventRouteSummary summarize_delta(const RouterStats& before,
                                       const RouterStats& after) {
    StoryEventRouteSummary summary;
    summary.events_dispatched = after.total_events - before.total_events;
    summary.lifecycle_events = after.lifecycle_events - before.lifecycle_events;
    summary.control_events = after.control_events - before.control_events;
    summary.typed_command_events =
        after.typed_command_events - before.typed_command_events;
    summary.generic_command_events =
        after.generic_command_events - before.generic_command_events;
    summary.unclassified_events =
        after.unclassified_events - before.unclassified_events;
    summary.routed_events = after.routed_events - before.routed_events;
    summary.unrouted_events = after.unrouted_events - before.unrouted_events;
    summary.event_kinds = map_delta(after.by_kind, before.by_kind);
    summary.by_category = map_delta(after.by_category, before.by_category);
    summary.unrouted_by_category =
        map_delta(after.unrouted_by_category, before.unrouted_by_category);
    summary.unhandled_kinds =
        map_delta(after.unhandled_kinds, before.unhandled_kinds);
    return summary;
}

}  // namespace

int StoryEventRouteSummary::count_kind(std::string_view kind) const {
    const auto it = event_kinds.find(std::string(kind));
    return it == event_kinds.end() ? 0 : it->second;
}

int StoryEventRouteSummary::count_category(std::string_view category) const {
    const auto it = by_category.find(std::string(category));
    return it == by_category.end() ? 0 : it->second;
}

StoryEventRouteSummary route_script_events(
    const ScriptExecution& execution, EventRouter& router) {
    const RouterStats before = router.stats();
    for (const dg::story::OutputEvent& event : execution.events) {
        router.dispatch(event);
    }
    StoryEventRouteSummary summary = summarize_delta(before, router.stats());
    summary.executions = 1;
    return summary;
}

StoryEventRouteSummary route_script_events(
    const std::vector<ScriptExecution>& executions, EventRouter& router) {
    const RouterStats before = router.stats();
    int executions_routed = 0;
    for (const ScriptExecution& execution : executions) {
        for (const dg::story::OutputEvent& event : execution.events) {
            router.dispatch(event);
        }
        ++executions_routed;
    }
    StoryEventRouteSummary summary = summarize_delta(before, router.stats());
    summary.executions = executions_routed;
    return summary;
}

}  // namespace dg::gameplay::session
