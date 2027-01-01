// fix12 helper agent-20: independent review regression tests for the R2-3
// decoded EventScript event bridge (agent-49) merged with F6 + OnAborted + W1
// (agent-22/33/51).
//
// Review finding (original-exe evidence):
//   * BCS_ChobiCommand_StartSearchMode wrapper 0x144d74b00 maps
//     cmd+0x98 Win -> arg1 and cmd+0x99 EventScene -> arg2; ctor 0x144d74ad0
//     defaults are Win=true, EventScene=false
//     (analysis/rev/p15_agent52_startsearchmode_q3.json).
//   * BCS_SearchModeSubsystem::Start 0x144e200f0 returns RejectedArg2 when
//     arg2 != 0 (after clearing [0x1f0] and recording arg1) before resolving
//     the subsystem and registering delegates
//     (src/gameplay/native_script_effects.cpp::start_search_mode).
//   * Decoded payloads: CS_EVENT_000_00 export 29 carries EventScene=true
//     (rejected), CS_EVENT_010_00 export 28 and CS_Battle_Win export 70 omit
//     both properties (Win=true, EventScene=false), CS_Battle_Lose export 24
//     carries Win=false (Start(false,false)).
// The pre-fix RuntimeGameplayService set search_active/profile.search.in_progress
// for every start_search_mode event, including the rejected EventScene=true
// one, and discarded Win. The tests below pin the corrected semantics and the
// merged full-round bridge counts (W1 adds +6 events / +5 routed events and
// executes 2x ShowOverkillBonus + 4x TiltBoard).
#include <cmath>
#include <cstddef>
#include <memory>
#include <string>
#include <vector>

#include "dg/event_runtime/condition_providers.hpp"
#include "dg/event_runtime/event_router.hpp"
#include "dg/story/script.hpp"
#include "dg/story/vm.hpp"
#include "gameplay/main_game_session.h"
#include "gameplay/native_script_effects.h"
#include "gameplay/search_collection.h"
#include "gameplay/story_event_bridge.h"
#include "gameplay/story_script_runner.h"
#include "gameplay_test_runner.h"
#include "test_harness.h"

namespace er = dg::event_runtime;
namespace story = dg::story;
namespace gsearch = dg::gameplay::search;
namespace script_effects = dg::gameplay::script_effects;
using dg::gameplay::session::ScenarioResult;
using dg::gameplay::session::ScriptExecution;
using dg::gameplay::session::StoryEventRouteSummary;
using dg::gameplay::session::StoryScriptRunner;
using dg::gameplay::session::route_script_events;
using dg::gameplay::session::run_full_round_scenario;

namespace {

std::shared_ptr<const story::ScriptLibrary> bundle_library() {
    static std::shared_ptr<const story::ScriptLibrary> library = [] {
        dg::save::Result<story::ScriptLibrary> loaded =
            story::ScriptLibrary::load_from_file(DG_STORY_BUNDLE_PATH);
        if (!loaded.ok()) {
            return std::shared_ptr<const story::ScriptLibrary>{};
        }
        return std::make_shared<const story::ScriptLibrary>(loaded.take());
    }();
    return library;
}

// A single decoded start_search_mode event wrapped as one ScriptExecution so
// it can be replayed through route_script_events() on a fresh RuntimeState.
struct StartSearchEvent {
    std::string script;
    int export_index = -1;
    ScriptExecution execution;
};

std::vector<StartSearchEvent> collect_start_search_events(
    const StoryScriptRunner& runner) {
    std::vector<StartSearchEvent> found;
    for (const ScriptExecution& execution : runner.executions()) {
        for (const story::OutputEvent& event : execution.events) {
            if (event.kind != "start_search_mode") {
                continue;
            }
            StartSearchEvent item;
            item.script = execution.script;
            item.export_index = event.export_index;
            item.execution.script = execution.script;
            item.execution.found = execution.found;
            item.execution.finished = execution.finished;
            item.execution.events.push_back(event);
            found.push_back(std::move(item));
        }
    }
    return found;
}

const StartSearchEvent* find_export(const std::vector<StartSearchEvent>& events,
                                    int export_index) {
    for (const StartSearchEvent& event : events) {
        if (event.export_index == export_index) {
            return &event;
        }
    }
    return nullptr;
}

bool payload_has_key(const story::Json& payload, std::string_view key) {
    return payload.is_object() && payload.find(key) != nullptr;
}

}  // namespace

// Real decoded CS_* StartSearchMode events vs the recovered Q8 native model.
// Each event is routed into its own fresh RuntimeState (so the [0x1f1]-
// equivalent search_active guard starts clear) and compared with
// NativeScriptEffects::start_search_mode(arg1=Win, arg2=EventScene).
DG_TEST(agent20_start_search_mode_events_match_native_model) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    auto runner = std::make_shared<StoryScriptRunner>(library);
    const ScenarioResult round = run_full_round_scenario(20261229, runner);
    // a13 fix12 BustPlayer F3/F4 async coin flip: 32 -> 153 ticks (WaitDelay
    // 2.0 s = 120 ticks at 60 Hz after the coin press).
    DG_CHECK_EQ(round.ticks, static_cast<std::uint64_t>(153));
    const std::vector<StartSearchEvent> events =
        collect_start_search_events(*runner);
    // Corrected F2 polarity (original MarkFamWon 0x144e0d530 returns TRUE on
    // the first win): the fresh-save full round runs CS_EVENT_000_00 exp 29,
    // CS_EVENT_010_00 exp 28 and CS_Battle_Lose exp 24; CS_Battle_Win is only
    // selected on a repeat win, so its default StartSearchMode exp 70 is taken
    // from a standalone decoded execution of the same script.
    DG_CHECK(events.size() >= 3);
    DG_CHECK(find_export(events, 70) == nullptr);
    const StartSearchEvent* event_scene =
        find_export(events, 29);  // CS_EVENT_000_00 EventScene=true
    const StartSearchEvent* event_010 =
        find_export(events, 28);  // CS_EVENT_010_00 defaults
    const StartSearchEvent* lose = find_export(events, 24);  // CS_Battle_Lose
    StoryScriptRunner win_standalone(library);
    win_standalone.run_script("CS_Battle_Win", false, {});
    const std::vector<StartSearchEvent> win_events =
        collect_start_search_events(win_standalone);
    const StartSearchEvent* win = find_export(win_events, 70);  // CS_Battle_Win
    DG_CHECK(event_scene != nullptr);
    DG_CHECK(event_010 != nullptr);
    DG_CHECK(win != nullptr);
    DG_CHECK(lose != nullptr);
    if (event_scene == nullptr || event_010 == nullptr || win == nullptr ||
        lose == nullptr) {
        return;
    }
    DG_CHECK_EQ(event_scene->script, std::string("CS_EVENT_000_00"));
    DG_CHECK_EQ(event_010->script, std::string("CS_EVENT_010_00"));
    DG_CHECK_EQ(win->script, std::string("CS_Battle_Win"));
    DG_CHECK_EQ(lose->script, std::string("CS_Battle_Lose"));

    const story::Json& payload_scene =
        event_scene->execution.events.at(0).payload;
    DG_CHECK(payload_has_key(payload_scene, "event_scene"));
    DG_CHECK(!payload_has_key(payload_scene, "win"));  // default Win=true
    const story::Json* scene_value = payload_scene.find("event_scene");
    DG_CHECK(scene_value != nullptr && scene_value->is_bool() &&
             scene_value->as_bool());

    const story::Json& payload_lose = lose->execution.events.at(0).payload;
    DG_CHECK(payload_has_key(payload_lose, "win"));
    DG_CHECK(!payload_has_key(payload_lose, "event_scene"));
    const story::Json* win_value = payload_lose.find("win");
    DG_CHECK(win_value != nullptr && win_value->is_bool() &&
             !win_value->as_bool());

    const story::Json& payload_010 = event_010->execution.events.at(0).payload;
    DG_CHECK(!payload_has_key(payload_010, "win"));
    DG_CHECK(!payload_has_key(payload_010, "event_scene"));

    const gsearch::Catalog& catalog = gsearch::default_catalog();

    // 1) CS_EVENT_000_00 export 29: EventScene=true -> arg2 guard rejects
    // before the subsystem is resolved; search mode must stay inactive.
    {
        er::RuntimeState state = er::make_runtime_state(&catalog);
        er::EventRouter router;
        router.bind_runtime_services(state, &catalog);
        const StoryEventRouteSummary summary =
            route_script_events(event_scene->execution, router);
        DG_CHECK_EQ(summary.count_kind("start_search_mode"), 1);
        DG_CHECK_EQ(summary.routed_events, 1);
        DG_CHECK_EQ(summary.unrouted_events, 0);
        DG_CHECK_EQ(state.search_command.start_requests, 1);
        DG_CHECK_EQ(state.search_command.started, 0);
        DG_CHECK_EQ(state.search_command.rejected_event_scene, 1);
        DG_CHECK_EQ(state.search_command.rejected_already_active, 0);
        DG_CHECK(state.search_command.last_win);  // default Win=true
        DG_CHECK(state.search_command.last_event_scene);
        DG_CHECK_EQ(state.search_command.last_outcome,
                    std::string("rejected_event_scene"));
        DG_CHECK(!state.search.search_active);
        DG_CHECK(!state.profile.search.in_progress);

        script_effects::NativeScriptEffects native;
        const script_effects::SearchModeStartOutcome outcome =
            native.start_search_mode(true, true);
        DG_CHECK(outcome ==
                 script_effects::SearchModeStartOutcome::RejectedArg2);
        DG_CHECK(!native.state().search_delegates_registered);
        DG_CHECK(!native.state().search_runtime_initialized);
        DG_CHECK(native.events().empty());
    }

    // 2) Defaults (Win=true, EventScene=false) accepted: Start(true,false).
    for (const StartSearchEvent* accepted_script : {event_010, win}) {
        er::RuntimeState state = er::make_runtime_state(&catalog);
        er::EventRouter router;
        router.bind_runtime_services(state, &catalog);
        const StoryEventRouteSummary summary =
            route_script_events(accepted_script->execution, router);
        DG_CHECK_EQ(summary.routed_events, 1);
        DG_CHECK_EQ(state.search_command.start_requests, 1);
        DG_CHECK_EQ(state.search_command.started, 1);
        DG_CHECK_EQ(state.search_command.rejected_event_scene, 0);
        DG_CHECK_EQ(state.search_command.rejected_already_active, 0);
        DG_CHECK(state.search_command.last_win);
        DG_CHECK(!state.search_command.last_event_scene);
        DG_CHECK_EQ(state.search_command.last_outcome,
                    std::string("started"));
        DG_CHECK(state.search.search_active);
        DG_CHECK(state.profile.search.in_progress);

        script_effects::NativeScriptEffects native;
        const script_effects::SearchModeStartOutcome outcome =
            native.start_search_mode(true, false);
        DG_CHECK(outcome == script_effects::SearchModeStartOutcome::Started);
        DG_CHECK(native.state().search_delegates_registered);
        DG_CHECK(native.state().search_runtime_initialized);
    }

    // 3) CS_Battle_Lose export 24 Win=false: Start(false,false) accepted and
    // the Win arg is retained (not discarded).
    {
        er::RuntimeState state = er::make_runtime_state(&catalog);
        er::EventRouter router;
        router.bind_runtime_services(state, &catalog);
        const StoryEventRouteSummary summary =
            route_script_events(lose->execution, router);
        DG_CHECK_EQ(summary.routed_events, 1);
        DG_CHECK_EQ(state.search_command.start_requests, 1);
        DG_CHECK_EQ(state.search_command.started, 1);
        DG_CHECK_EQ(state.search_command.rejected_event_scene, 0);
        DG_CHECK(!state.search_command.last_win);
        DG_CHECK(!state.search_command.last_event_scene);
        DG_CHECK_EQ(state.search_command.last_outcome,
                    std::string("started"));
        DG_CHECK(state.search.search_active);
        DG_CHECK(state.profile.search.in_progress);

        script_effects::NativeScriptEffects native;
        const script_effects::SearchModeStartOutcome outcome =
            native.start_search_mode(false, false);
        DG_CHECK(outcome == script_effects::SearchModeStartOutcome::Started);
        DG_CHECK(!native.state().search_arg1_last);
    }

    // 4) [0x1f1] entry guard: a second StartSearchMode while search_active is
    // true is RejectedAlreadyActive and leaves the state unchanged.
    {
        er::RuntimeState state = er::make_runtime_state(&catalog);
        er::EventRouter router;
        router.bind_runtime_services(state, &catalog);
        route_script_events(event_010->execution, router);
        DG_CHECK_EQ(state.search_command.started, 1);
        route_script_events(lose->execution, router);
        DG_CHECK_EQ(state.search_command.start_requests, 2);
        DG_CHECK_EQ(state.search_command.started, 1);
        DG_CHECK_EQ(state.search_command.rejected_already_active, 1);
        DG_CHECK_EQ(state.search_command.rejected_event_scene, 0);
        DG_CHECK(!state.search_command.last_win);
        DG_CHECK_EQ(state.search_command.last_outcome,
                    std::string("rejected_already_active"));
        DG_CHECK(state.search.search_active);
    }
}

// resume_search_mode keeps its independent runtime state update (not a
// StartSearchMode request, no [0x1f1] guard).
DG_TEST(agent20_resume_search_mode_is_not_a_start_request) {
    const gsearch::Catalog& catalog = gsearch::default_catalog();
    er::RuntimeState state = er::make_runtime_state(&catalog);
    state.search.search_active = true;
    state.search.suspended_search = true;
    er::EventRouter router;
    router.bind_runtime_services(state, &catalog);
    story::OutputEvent event;
    event.sequence = 1;
    event.kind = "resume_search_mode";
    event.payload.set("class_name", story::Json("BCS_ChobiCommand_ResumeSearchMode"));
    ScriptExecution execution;
    execution.script = "resume_search_mode_probe";
    execution.found = true;
    execution.finished = true;
    execution.events.push_back(event);
    route_script_events(execution, router);
    DG_CHECK_EQ(state.search_command.start_requests, 0);
    DG_CHECK_EQ(state.search_command.started, 0);
    DG_CHECK(!state.search.suspended_search);
    DG_CHECK(state.search.search_resumed);
    DG_CHECK(state.search.search_active);
    DG_CHECK(state.profile.search.in_progress);
}

// Full-round merged-tree integration (agent-22 F6 + agent-33 OnAborted +
// agent-51 W1 + agent-49 R2-3). Counts are asserted relationally so later
// script-wiring fixes (F1/F2/F5/F7/fix03) that legitimately change the trace /
// command / event totals do not need to edit this review test; the exact
// merged-tree snapshot at agent-20 delivery (pre-F2) was: trace 568 entries
// aa251774ca587d40, 57 executions, 1096 commands, 721 events / 369 routed /
// merged-tree snapshot observed at delivery was: trace 568 entries
// aa251774ca587d40 (a13 fix12 BustPlayer F3/F4 async coin flip moves this to
// 576 entries / 153 ticks / 59cf0e5d7ee1cf6e; a18 F5 GameOver moves it to
// 589 entries / 153 ticks / 571eb369dfbe3c52 on the old base; on c73d1677 the
// F1/F2 union gives 597 entries / 153 ticks / d4693f732f73531a, script totals
// unchanged; a46 finding C ordering -> f0f93c9e53e82cc6),
// 57 executions, 1096 commands, 721 events / 369 routed /
// 0 unrouted (W1 adds 2 ShowOverkillBonus + 4 TiltBoard over base a49's
// 715/364), 4 StartSearchMode -> 1 started (CS_EVENT_010_00), 1 EventScene
// rejection (CS_EVENT_000_00), 2 already-active rejections (CS_Battle_Win,
// CS_Battle_Lose).
// On the fix12 F1/F2 tree with corrected MarkFamWon polarity: BustBartender
// runs only CS_EVENT_010_00 (56 executions, 974 commands, trace 597 entries /
// 153 ticks / f0f93c9e53e82cc6 with a46 finding C ordering), whose W1 If_1
// adds ShowOverkillBonus (1) + TiltBoard (1);
// the full round has 3 StartSearchMode requests (CS_EVENT_000_00 rejected
// EventScene, CS_EVENT_010_00 accepted start, CS_Battle_Lose already-active
// rejection). The F2-aware assertions below pin those lower bounds.
DG_TEST(agent20_merged_full_round_bridge_integration) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    auto runner = std::make_shared<StoryScriptRunner>(library);
    const ScenarioResult round = run_full_round_scenario(20261229, runner);
    DG_CHECK_EQ(round.trace_hash.size(), static_cast<std::size_t>(16));
    DG_CHECK_EQ(round.ticks, static_cast<std::uint64_t>(153));
    DG_CHECK(!runner->executions().empty());
    int execution_events = 0;
    std::uint64_t commands = 0;
    for (const ScriptExecution& execution : runner->executions()) {
        execution_events += static_cast<int>(execution.events.size());
        commands += execution.executed_commands;
    }
    DG_CHECK(commands > 0);

    const gsearch::Catalog& catalog = gsearch::default_catalog();
    er::RuntimeState state = er::make_runtime_state(&catalog);
    er::EventRouter router;
    router.bind_runtime_services(state, &catalog);
    const StoryEventRouteSummary summary =
        route_script_events(runner->executions(), router);
    DG_CHECK_EQ(summary.executions,
                static_cast<int>(runner->executions().size()));
    DG_CHECK_EQ(summary.events_dispatched, execution_events);
    DG_CHECK(summary.events_dispatched > 0);
    DG_CHECK_EQ(summary.unrouted_events, 0);
    DG_CHECK_EQ(summary.routed_events, summary.typed_command_events);
    DG_CHECK_EQ(summary.routed_events + summary.lifecycle_events +
                    summary.control_events,
                summary.events_dispatched);

    // W1 overkill bridge proof: CS_EVENT_010_00 If_1 emits ShowOverkillBonus
    // (1) + TiltBoard (1) on the corrected F2 tree; CS_Battle_Win is not run
    // by the fresh-save full round and is covered standalone above.
    DG_CHECK(summary.count_kind("show_overkill_bonus") >= 1);
    DG_CHECK(summary.count_kind("tilt_board") >= 1);
    DG_CHECK(summary.count_kind("dialogue") >= 1);
    DG_CHECK(summary.count_kind("play_se") >= 1);
    DG_CHECK(summary.count_kind("play_bgm") >= 1);
    DG_CHECK(summary.count_kind("stop_bgm") >= 1);
    DG_CHECK(summary.count_kind("achieve_ending") >= 1);
    DG_CHECK(summary.count_kind("show_ending") >= 1);
    DG_CHECK(summary.count_kind("hide_ending") >= 1);

    // Save/presentation/audio/dialogue state mirrors the routed events, and
    // the GameOver ShowEnding -> HideEnding payload fields reached the state.
    DG_CHECK(!state.profile.achieved_ending_ids.empty());
    DG_CHECK(!state.search.endings_achieved.empty());
    DG_CHECK_EQ(state.presentation.ending_shows,
                summary.count_kind("show_ending"));
    DG_CHECK_EQ(state.presentation.ending_hides,
                summary.count_kind("hide_ending"));
    DG_CHECK(!state.presentation.ending_visible);
    DG_CHECK_EQ(state.presentation.ending_heading_key,
                std::string("END_HEADING_BAD"));
    DG_CHECK_EQ(state.presentation.ending_name_key, std::string("END_000"));
    DG_CHECK_EQ(state.presentation.ending_voice_key,
                std::string("END_000_VOICE"));
    DG_CHECK_NEAR(state.presentation.ending_fade_seconds, 0.3, 1e-6);
    DG_CHECK_NEAR(state.presentation.ending_keep_back_seconds, 0.2, 1e-6);
    DG_CHECK_EQ(state.audio.bgm_plays, summary.count_kind("play_bgm"));
    DG_CHECK_EQ(state.audio.bgm_stops, summary.count_kind("stop_bgm"));
    DG_CHECK_EQ(state.audio.se_plays, summary.count_kind("play_se"));
    DG_CHECK(state.audio.bgm_volume_sets >=
             summary.count_kind("set_bgm_volume"));
    DG_CHECK_EQ(state.dialogue.dialogue_lines,
                summary.count_kind("dialogue"));
    DG_CHECK_EQ(state.dialogue.wait_events, summary.count_category("wait"));

    // StartSearchMode guard accounting: every decoded request resolves to
    // exactly one outcome; the EventScene=true request is rejected before
    // activating search, the first default request activates it, and later
    // requests are rejected by the already-active guard.
    const int searches = summary.count_kind("start_search_mode");
    DG_CHECK(searches >= 3);
    DG_CHECK_EQ(state.search_command.start_requests, searches);
    DG_CHECK_EQ(state.search_command.started +
                    state.search_command.rejected_event_scene +
                    state.search_command.rejected_already_active,
                searches);
    DG_CHECK_EQ(state.search_command.started, 1);
    DG_CHECK_EQ(state.search_command.rejected_event_scene, 1);
    DG_CHECK(state.search_command.rejected_already_active >= 1);
    DG_CHECK(!state.search_command.last_win);
    DG_CHECK(!state.search_command.last_event_scene);
    DG_CHECK_EQ(state.search_command.last_outcome,
                std::string("rejected_already_active"));
    DG_CHECK(state.search.search_active);
    DG_CHECK(state.profile.search.in_progress);
}

int main() { return run_gameplay_test_suite("dg_fix12_agent20_r23_bridge"); }
