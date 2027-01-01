// Drunken Goddess Reflux PS4 port - decoded EventScript event bridge (fix12
// R2-3).
//
// StoryScriptRunner executes each recovered decoded script in a fresh
// ScriptVm and keeps the emitted OutputEvent stream on every ScriptExecution
// (StoryScriptRunner::executions()). Without a bridge those recorded events
// only exist as data: no runtime service consumes them. This helper replays
// the recorded events through the EventRouter so the concrete services bound
// by EventRouter::bind_runtime_services (RuntimeDialogueService,
// RuntimeAudioService, RuntimePresentationService, RuntimeGameplayService,
// RuntimeSaveService) apply the decoded commands to the shared RuntimeState.
//
// Event routing is evidence-backed by the decoded story bundle payloads (see
// analysis/gameplay/story_bundle.json and the EventRouter classification
// table): dialogue/wait_next/... -> RuntimeDialogueService, achieve_ending ->
// RuntimeSaveService, show_ending/hide_ending/fade_in/fade_out and the typed
// bp_addcoinbattlewin/bp_hidecoinui/bp_showselectglassguide/
// bp_hideselectglassguide events -> RuntimePresentationService, play_bgm/
// stop_bgm/play_se/set_bgm_volume -> RuntimeAudioService,
// start_search_mode/start_main_game/end_main_game/apply_battle_start_bonus/...
// -> RuntimeGameplayService.
#pragma once

#include <map>
#include <string>
#include <string_view>
#include <vector>

#include "dg/event_runtime/event_router.hpp"
#include "gameplay/story_script_runner.h"

namespace dg::gameplay::session {

// Delta of EventRouter stats produced by route_script_events(). Lifecycle and
// control-flow events are counted in events_dispatched/lifecycle_events/
// control_events but are not routed (matching EventRouter::dispatch).
struct StoryEventRouteSummary {
    int executions = 0;
    int events_dispatched = 0;
    int lifecycle_events = 0;
    int control_events = 0;
    int typed_command_events = 0;
    int generic_command_events = 0;
    int unclassified_events = 0;
    int routed_events = 0;
    int unrouted_events = 0;
    std::map<std::string, int> event_kinds;
    std::map<std::string, int> by_category;
    std::map<std::string, int> unrouted_by_category;
    std::map<std::string, int> unhandled_kinds;

    int count_kind(std::string_view kind) const;
    int count_category(std::string_view category) const;
};

// Replays every recorded OutputEvent of one ScriptExecution through `router`.
StoryEventRouteSummary route_script_events(
    const ScriptExecution& execution,
    dg::event_runtime::EventRouter& router);

// Replays every recorded OutputEvent of all executions, in execution order.
StoryEventRouteSummary route_script_events(
    const std::vector<ScriptExecution>& executions,
    dg::event_runtime::EventRouter& router);

}  // namespace dg::gameplay::session
