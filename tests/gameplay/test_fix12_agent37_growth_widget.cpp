// fix12 helper agent-37: decoded growth-widget command wiring tests (P03-C).
//
// Original shipping executable evidence (PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe,
// sha256 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082):
//   * BCS_ChobiCommand_ShowGrowthScreen Execute 0x144d86f30 creates a fresh
//     WB_GameOver_C (CreateWidget 0x143dc77f0), sets IsLevelUpOnly (+0x328) = 0
//     via SetLevelUpOnly leaf 0x144e65f50 (call 0x144d870f7, edx=0), stores the decoded
//     RetryText key in the retry override slot (+0x330) via SetRetryText
//     0x144e65f60 (call 0x144d87106), hide byte (+0x340) = 0.
//   * BCS_ChobiCommand_ShowGrowthScreenLeftOnly shares the base Execute and
//     overrides the fresh-widget configuration virtual slot (+0x2e8 ->
//     0x144d872c0): IsLevelUpOnly = 0, empty override, hide byte +0x340 = 1.
//   * BCS_ChobiCommand_ShowLevelUp Execute 0x144d890b0 creates a fresh
//     WB_GameOver_C, sets IsLevelUpOnly = 1 (call 0x144d89294), leaves the
//     override empty and hide = 0, and binds OnGrowthFinished (0x144d89400)
//     which opens WB_LevelUpOk.
//   * ResolveRetryButtonText 0x144e65ec0 (only caller 0x144d27570): hidden
//     (+0x340) -> "", non-empty override (+0x330) -> override, else default.
//   * GA_MainGameState_GameOver creates its own fresh WB_GameOver_C with CDO
//     defaults, so command widgets never write ctx.growth_is_level_up_only and
//     never feed the GameOver state's choice dialog.
//
// Decoded scripts (analysis/gameplay/story_bundle.json):
//   * ShowGrowthScreen x8 (CS_EVENT_100_00, CS_EVENT_END02_00, END03_00,
//     END05_00, END06_00, END07_01, END08_00, END09_00), all RetryText key
//     SYS_05BTN_END_020.
//   * ShowGrowthScreenLeftOnly x2 (CS_EVENT_CHALLENGE_100_00, CS_EVENT_END10_00),
//     no decoded properties.
//   * ShowLevelUp x3 (CS_Battle_Win, CS_EVENT_010_00, CS_Search_StartFromLose),
//     no decoded properties.
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

#include "dg/event_runtime/condition_providers.hpp"
#include "dg/event_runtime/event_router.hpp"
#include "dg/story/script.hpp"
#include "dg/story/vm.hpp"
#include "gameplay/growth_widget_state.h"
#include "gameplay/main_game_session.h"
#include "gameplay/scoring.h"
#include "gameplay/search_collection.h"
#include "gameplay/story_event_bridge.h"
#include "gameplay/story_script_runner.h"
#include "gameplay_test_runner.h"
#include "session_test_helpers.h"
#include "test_harness.h"

namespace er = dg::event_runtime;
namespace story = dg::story;
namespace gsearch = dg::gameplay::search;
using dg::gameplay::GrowthWidgetCommand;
using dg::gameplay::GrowthWidgetState;
using dg::gameplay::session::MainGameSession;
using dg::gameplay::session::ScenarioResult;
using dg::gameplay::session::ScriptExecution;
using dg::gameplay::session::SessionContext;
using dg::gameplay::session::SessionDependencies;
using dg::gameplay::session::SessionPolicies;
using dg::gameplay::session::StateIndex;
using dg::gameplay::session::StoryEventRouteSummary;
using dg::gameplay::session::StoryScriptRunner;
using dg::gameplay::session::route_script_events;
using dg::gameplay::session::run_full_round_scenario;
using dg::test::session_helpers::MemoryPresentationService;
using dg::test::session_helpers::MemoryProgressService;
using dg::test::session_helpers::Rig;
using dg::test::session_helpers::trace_has;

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

story::OutputEvent growth_event(const char* kind) {
    story::OutputEvent event;
    event.kind = kind;
    story::Json payload = story::Json::object();
    payload.set("category", story::Json("ui"));
    event.payload = payload;
    return event;
}

story::OutputEvent growth_screen_event(const char* key, bool include_key,
                                       bool include_struct) {
    story::OutputEvent event = growth_event("show_growth_screen");
    event.command_class = "BCS_ChobiCommand_ShowGrowthScreen";
    if (include_struct) {
        story::Json text = story::Json::object();
        text.set("flags", story::Json(0));
        text.set("history_type", story::Json("StringTableEntry"));
        text.set("table_id", story::Json("DA_LocalizeTextData_UI"));
        text.set("key", story::Json(key));
        text.set("source_string", story::Json(""));
        text.set("localized_string", story::Json(""));
        event.payload.set("retry_text", std::move(text));
    }
    if (include_key) {
        event.payload.set("retry_text_key", story::Json(key));
    }
    return event;
}

const story::OutputEvent* find_event_kind(const ScriptExecution& execution,
                                          const std::string& kind,
                                          int export_index = -1) {
    for (const story::OutputEvent& event : execution.events) {
        if (event.kind == kind &&
            (export_index < 0 || event.export_index == export_index)) {
            return &event;
        }
    }
    return nullptr;
}

int count_event_kind(const ScriptExecution& execution, const char* kind) {
    int count = 0;
    for (const story::OutputEvent& event : execution.events) {
        if (event.kind == kind) {
            ++count;
        }
    }
    return count;
}

std::string payload_string_value(const story::Json& payload,
                                 std::string_view key) {
    if (!payload.is_object()) {
        return std::string();
    }
    const story::Json* value = payload.find(key);
    return value != nullptr && value->is_string() ? value->as_string()
                                                  : std::string();
}

bool payload_has_key(const story::Json& payload, std::string_view key) {
    return payload.is_object() && payload.find(key) != nullptr;
}

struct DecodedRun {
    std::shared_ptr<er::RuntimeState> state;
    StoryEventRouteSummary summary;
    // last_execution() returns a pointer into the runner's executions_ vector,
    // so the runner must outlive the returned DecodedRun (agent-13 fix:
    // previously the local runner was destroyed on return, leaving the
    // execution pointer dangling and making this test flaky).
    std::unique_ptr<StoryScriptRunner> runner;
    const ScriptExecution* execution = nullptr;
    bool ran = false;
};

// Runs one decoded script through StoryScriptRunner and routes its recorded
// OutputEvents through EventRouter into the bound runtime services.
DecodedRun run_decoded(const std::shared_ptr<const story::ScriptLibrary>& library,
                       const char* script) {
    DecodedRun run;
    const gsearch::Catalog& catalog = gsearch::default_catalog();
    run.state = std::make_shared<er::RuntimeState>(
        er::make_runtime_state(&catalog));
    StoryScriptRunner::Options options;
    options.condition_state = run.state;
    run.runner = std::make_unique<StoryScriptRunner>(library, options);
    run.runner->run_script(script, false, [] {});
    run.execution = run.runner->last_execution(script);
    er::EventRouter router;
    router.bind_runtime_services(*run.state, &catalog);
    if (run.execution != nullptr) {
        run.summary = route_script_events(*run.execution, router);
        run.ran = run.execution->found && run.execution->finished &&
                  !run.execution->faulted;
    }
    return run;
}

// Minimal MainGameSession rig backed by StoryScriptRunner so
// SessionContext::apply_script_execution_effects() consumes the real decoded
// event stream.
struct StoryRig {
    std::shared_ptr<StoryScriptRunner> runner;
    std::shared_ptr<MemoryProgressService> progress;
    std::shared_ptr<MemoryPresentationService> presentation;
    dg::core::StateMachine machine;
    MainGameSession session;

    explicit StoryRig(std::shared_ptr<StoryScriptRunner> script_runner,
                      SessionPolicies policies = {})
        : runner(std::move(script_runner)),
          progress(std::make_shared<MemoryProgressService>()),
          presentation(std::make_shared<MemoryPresentationService>()),
          machine(),
          session(make_deps(runner, progress, presentation,
                            std::move(policies))) {}

    static SessionDependencies make_deps(
        const std::shared_ptr<StoryScriptRunner>& script_runner,
        const std::shared_ptr<MemoryProgressService>& progress_service,
        const std::shared_ptr<MemoryPresentationService>& presentation_service,
        SessionPolicies policies) {
        SessionDependencies deps;
        deps.scripts = script_runner;
        deps.progress = progress_service;
        deps.presentation = presentation_service;
        deps.policies = std::move(policies);
        return deps;
    }

    SessionContext& ctx() { return *session.context(); }
    const SessionContext& ctx() const { return *session.context(); }
    void step(int count = 1) {
        for (int i = 0; i < count; ++i) {
            machine.step(1.0 / 60.0);
        }
    }
    void enter(StateIndex index) {
        session.enter_state(machine, index);
        step();
    }
    std::string top_name() const { return std::string(machine.top_name()); }
};

void check_growth_widget(const GrowthWidgetState& widget,
                         GrowthWidgetCommand expected_command,
                         bool expected_level_up_only,
                         const std::string& expected_override,
                         bool expected_hidden,
                         const std::string& expected_resolved,
                         const char* context) {
    if (widget.last_command != expected_command) {
        std::printf("FAIL %s: last_command=%s expected=%s\n", context,
                    dg::gameplay::growth_widget_command_name(widget.last_command),
                    dg::gameplay::growth_widget_command_name(expected_command));
    }
    DG_CHECK_EQ(static_cast<int>(widget.last_command),
                static_cast<int>(expected_command));
    DG_CHECK_EQ(std::string(widget.command_name),
                std::string(dg::gameplay::growth_widget_command_name(expected_command)));
    DG_CHECK_EQ(widget.is_level_up_only, expected_level_up_only);
    DG_CHECK_EQ(widget.retry_override_key, expected_override);
    DG_CHECK_EQ(widget.retry_hidden, expected_hidden);
    DG_CHECK_EQ(widget.resolve_retry_text_key(), expected_resolved);
    DG_CHECK(widget.valid);
}

const char* const kGrowthScreenScripts[] = {
    "CS_EVENT_100_00", "CS_EVENT_END02_00", "CS_EVENT_END03_00",
    "CS_EVENT_END05_00", "CS_EVENT_END06_00", "CS_EVENT_END07_01",
    "CS_EVENT_END08_00", "CS_EVENT_END09_00"};

const char* const kGrowthLeftOnlyScripts[] = {
    "CS_EVENT_CHALLENGE_100_00", "CS_EVENT_END10_00"};

const char* const kShowLevelUpScripts[] = {
    "CS_Battle_Win", "CS_EVENT_010_00", "CS_Search_StartFromLose"};

}  // namespace

// Direct EventRouter dispatch of the three growth commands: verifies the
// fresh-WB_GameOver_C semantics (no field is inherited from a previous
// command) and ResolveRetryButtonText 0x144e65ec0 precedence.
DG_TEST(fix12_a37_growth_widget_fresh_instance_semantics) {
    const gsearch::Catalog& catalog = gsearch::default_catalog();
    er::RuntimeState state = er::make_runtime_state(&catalog);
    er::EventRouter router;
    router.bind_runtime_services(state, &catalog);
    DG_CHECK(router.runtime_presentation() != nullptr);

    const GrowthWidgetState& widget = state.presentation.growth_widget;
    DG_CHECK(!widget.valid);
    DG_CHECK(widget.last_command == GrowthWidgetCommand::None);
    DG_CHECK_EQ(widget.total_commands(), 0);
    DG_CHECK_EQ(widget.resolve_retry_text_key(), std::string("SYS_05BTN_TTL_000"));

    // ShowGrowthScreen with decoded RetryText key + FText struct.
    DG_CHECK(router.dispatch(growth_screen_event("SYS_05BTN_END_020", true, true)) ==
             er::RouteCategory::Ui);
    check_growth_widget(widget, GrowthWidgetCommand::ShowGrowthScreen, false,
                        "SYS_05BTN_END_020", false, "SYS_05BTN_END_020",
                        "ShowGrowthScreen");
    DG_CHECK_EQ(widget.show_growth_screen_commands, 1);
    DG_CHECK_EQ(widget.show_growth_screen_left_only_commands, 0);
    DG_CHECK_EQ(widget.show_level_up_commands, 0);

    // ShowGrowthScreenLeftOnly: fresh widget, hide +0x340 = 1, empty override;
    // must NOT inherit the previous override.
    DG_CHECK(router.dispatch(growth_event("show_growth_screen_left_only")) ==
             er::RouteCategory::Ui);
    check_growth_widget(widget, GrowthWidgetCommand::ShowGrowthScreenLeftOnly,
                        false, "", true, "", "ShowGrowthScreenLeftOnly");
    DG_CHECK_EQ(widget.show_growth_screen_left_only_commands, 1);

    // ShowGrowthScreen with only the raw FText struct (no retry_text_key):
    // fallback extraction of FText.key; must clear hide +0x340.
    DG_CHECK(router.dispatch(growth_screen_event("SYS_05BTN_END_020", false, true)) ==
             er::RouteCategory::Ui);
    check_growth_widget(widget, GrowthWidgetCommand::ShowGrowthScreen, false,
                        "SYS_05BTN_END_020", false, "SYS_05BTN_END_020",
                        "ShowGrowthScreen struct fallback");
    DG_CHECK_EQ(widget.show_growth_screen_commands, 2);
    DG_CHECK_EQ(widget.total_commands(), 3);

    // ShowLevelUp: fresh widget, IsLevelUpOnly +0x328 = 1, override cleared,
    // hide cleared; resolver returns the default key.
    DG_CHECK(router.dispatch(growth_event("show_level_up")) ==
             er::RouteCategory::Ui);
    check_growth_widget(widget, GrowthWidgetCommand::ShowLevelUp, true, "",
                        false, "SYS_05BTN_TTL_000", "ShowLevelUp");
    DG_CHECK_EQ(widget.resolve_retry_text_key("CUSTOM_DEFAULT"),
                std::string("CUSTOM_DEFAULT"));
    DG_CHECK_EQ(widget.show_level_up_commands, 1);

    // ShowGrowthScreen after ShowLevelUp clears IsLevelUpOnly (fresh widget).
    DG_CHECK(router.dispatch(growth_screen_event("SYS_05BTN_END_020", true, true)) ==
             er::RouteCategory::Ui);
    check_growth_widget(widget, GrowthWidgetCommand::ShowGrowthScreen, false,
                        "SYS_05BTN_END_020", false, "SYS_05BTN_END_020",
                        "ShowGrowthScreen after ShowLevelUp");
    DG_CHECK_EQ(widget.show_growth_screen_commands, 3);

    // ShowLevelUp after ShowGrowthScreen clears the override.
    DG_CHECK(router.dispatch(growth_event("show_level_up")) ==
             er::RouteCategory::Ui);
    check_growth_widget(widget, GrowthWidgetCommand::ShowLevelUp, true, "",
                        false, "SYS_05BTN_TTL_000",
                        "ShowLevelUp after ShowGrowthScreen");
    DG_CHECK_EQ(widget.show_level_up_commands, 2);

    // ShowGrowthScreenLeftOnly after ShowLevelUp clears IsLevelUpOnly.
    DG_CHECK(router.dispatch(growth_event("show_growth_screen_left_only")) ==
             er::RouteCategory::Ui);
    check_growth_widget(widget, GrowthWidgetCommand::ShowGrowthScreenLeftOnly,
                        false, "", true, "",
                        "ShowGrowthScreenLeftOnly after ShowLevelUp");
    DG_CHECK_EQ(widget.show_growth_screen_left_only_commands, 2);
    DG_CHECK_EQ(widget.total_commands(), 7);

    const er::RuntimePresentationService* presentation =
        router.runtime_presentation();
    DG_CHECK(presentation != nullptr);
    if (presentation != nullptr) {
        DG_CHECK_EQ(presentation->count_kind("show_growth_screen"), 3);
        DG_CHECK_EQ(presentation->count_kind("show_growth_screen_left_only"), 2);
        DG_CHECK_EQ(presentation->count_kind("show_level_up"), 2);
    }
    DG_CHECK_EQ(router.stats().unrouted_events, 0);
    std::printf(
        "growth widget router matrix: show_growth_screen=%d left_only=%d "
        "show_level_up=%d last=%s is_level_up_only=%d override='%s' "
        "hidden=%d resolved='%s'\n",
        widget.show_growth_screen_commands,
        widget.show_growth_screen_left_only_commands,
        widget.show_level_up_commands, widget.command_name,
        widget.is_level_up_only ? 1 : 0, widget.retry_override_key.c_str(),
        widget.retry_hidden ? 1 : 0, widget.resolve_retry_text_key().c_str());
}

// ResolveRetryButtonText 0x144e65ec0 precedence: hide (+0x340) wins over any
// override; a non-empty override (+0x330) wins over the default.
DG_TEST(fix12_a37_resolve_retry_button_text_precedence) {
    GrowthWidgetState widget;
    DG_CHECK_EQ(widget.resolve_retry_text_key(), std::string("SYS_05BTN_TTL_000"));
    DG_CHECK_EQ(widget.resolve_retry_text_key("D"),
                std::string("D"));

    widget.apply_show_growth_screen("SYS_05BTN_END_020");
    DG_CHECK_EQ(widget.resolve_retry_text_key(), std::string("SYS_05BTN_END_020"));
    DG_CHECK_EQ(widget.resolve_retry_text_key("D"),
                std::string("SYS_05BTN_END_020"));

    widget.apply_show_growth_screen_left_only();
    DG_CHECK_EQ(widget.resolve_retry_text_key(), std::string(""));
    DG_CHECK_EQ(widget.resolve_retry_text_key("D"), std::string(""));

    widget.apply_show_level_up();
    DG_CHECK_EQ(widget.resolve_retry_text_key(), std::string("SYS_05BTN_TTL_000"));
    DG_CHECK_EQ(widget.resolve_retry_text_key("D"), std::string("D"));

    // Hidden dominates even when an override key is present (host-injected
    // state; native layout can hold both +0x330 and +0x340).
    widget.apply_show_growth_screen("SYS_05BTN_END_020");
    widget.retry_hidden = true;
    DG_CHECK_EQ(widget.retry_override_key, std::string("SYS_05BTN_END_020"));
    DG_CHECK_EQ(widget.resolve_retry_text_key(), std::string(""));

    // Cross-check all four (hidden x override) combinations against the
    // recovered p07 U16 resolver directly.
    for (int hidden = 0; hidden < 2; ++hidden) {
        for (int has_override = 0; has_override < 2; ++has_override) {
            const std::string override_key =
                has_override ? "SYS_05BTN_END_020" : "";
            const std::string expected = dg::gameplay::scoring::recovered::
                resolve_retry_button_text(
                    hidden != 0,
                    has_override ? &override_key : nullptr,
                    "SYS_05BTN_TTL_000");
            GrowthWidgetState row;
            row.retry_hidden = hidden != 0;
            row.retry_override_key = override_key;
            DG_CHECK_EQ(row.resolve_retry_text_key(), expected);
        }
    }

    // Matches the recovered build_choice_dialog default (right = default key).
    const dg::gameplay::scoring::ChoiceDialogModel choice =
        dg::gameplay::scoring::build_choice_dialog(
            dg::gameplay::scoring::default_catalog(), "", {}, false);
    DG_CHECK_EQ(choice.right_text_key,
                GrowthWidgetState{}.resolve_retry_text_key());
    DG_CHECK_EQ(std::string("SYS_05BTN_TTL_000"), choice.right_text_key);
    std::printf("retry resolver precedence: hidden>override>default verified\n");
}

// Decoded growth-widget scripts from analysis/gameplay/story_bundle.json:
// 8 ShowGrowthScreen (RetryText SYS_05BTN_END_020), 2 LeftOnly, 3 ShowLevelUp.
DG_TEST(fix12_a37_decoded_growth_scripts_apply_to_state_and_session) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    const gsearch::Catalog& catalog = gsearch::default_catalog();
    for (const char* script : kGrowthScreenScripts) {
        DecodedRun run = run_decoded(library, script);
        DG_CHECK(run.ran);
        if (!run.ran) {
            continue;
        }
        DG_CHECK_EQ(count_event_kind(*run.execution, "show_growth_screen"), 1);
        const story::OutputEvent* event =
            find_event_kind(*run.execution, "show_growth_screen");
        DG_CHECK(event != nullptr);
        if (event != nullptr) {
            DG_CHECK_EQ(event->command_class,
                        std::string("BCS_ChobiCommand_ShowGrowthScreen"));
            DG_CHECK_EQ(payload_string_value(event->payload, "category"),
                        std::string("ui"));
            DG_CHECK_EQ(payload_string_value(event->payload, "retry_text_key"),
                        std::string("SYS_05BTN_END_020"));
            DG_CHECK(payload_has_key(event->payload, "retry_text"));
        }
        DG_CHECK_EQ(run.summary.count_kind("show_growth_screen"), 1);
        check_growth_widget(run.state->presentation.growth_widget,
                            GrowthWidgetCommand::ShowGrowthScreen, false,
                            "SYS_05BTN_END_020", false, "SYS_05BTN_END_020",
                            script);
        // SessionContext consumer applies the same decoded execution.
        auto runner = std::make_shared<StoryScriptRunner>(library);
        StoryRig rig(runner);
        rig.ctx().run_script(script, false);
        check_growth_widget(rig.ctx().growth_widget,
                            GrowthWidgetCommand::ShowGrowthScreen, false,
                            "SYS_05BTN_END_020", false, "SYS_05BTN_END_020",
                            script);
        DG_CHECK(!rig.ctx().growth_is_level_up_only);
    }
    for (const char* script : kGrowthLeftOnlyScripts) {
        DecodedRun run = run_decoded(library, script);
        DG_CHECK(run.ran);
        if (!run.ran) {
            continue;
        }
        DG_CHECK_EQ(count_event_kind(*run.execution,
                                     "show_growth_screen_left_only"),
                    1);
        DG_CHECK_EQ(count_event_kind(*run.execution, "show_growth_screen"), 0);
        const story::OutputEvent* event =
            find_event_kind(*run.execution, "show_growth_screen_left_only");
        DG_CHECK(event != nullptr);
        if (event != nullptr) {
            DG_CHECK_EQ(event->command_class,
                        std::string("BCS_ChobiCommand_ShowGrowthScreenLeftOnly"));
            DG_CHECK_EQ(payload_string_value(event->payload, "category"),
                        std::string("ui"));
            DG_CHECK(!payload_has_key(event->payload, "retry_text_key"));
            DG_CHECK(!payload_has_key(event->payload, "retry_text"));
        }
        DG_CHECK_EQ(run.summary.count_kind("show_growth_screen_left_only"), 1);
        check_growth_widget(run.state->presentation.growth_widget,
                            GrowthWidgetCommand::ShowGrowthScreenLeftOnly, false,
                            "", true, "", script);
        auto runner = std::make_shared<StoryScriptRunner>(library);
        StoryRig rig(runner);
        rig.ctx().run_script(script, false);
        check_growth_widget(rig.ctx().growth_widget,
                            GrowthWidgetCommand::ShowGrowthScreenLeftOnly, false,
                            "", true, "", script);
        DG_CHECK(!rig.ctx().growth_is_level_up_only);
    }
    for (const char* script : kShowLevelUpScripts) {
        DecodedRun run = run_decoded(library, script);
        DG_CHECK(run.ran);
        if (!run.ran) {
            continue;
        }
        DG_CHECK_EQ(count_event_kind(*run.execution, "show_level_up"), 1);
        const story::OutputEvent* event =
            find_event_kind(*run.execution, "show_level_up");
        DG_CHECK(event != nullptr);
        if (event != nullptr) {
            DG_CHECK_EQ(event->command_class,
                        std::string("BCS_ChobiCommand_ShowLevelUp"));
            DG_CHECK_EQ(payload_string_value(event->payload, "category"),
                        std::string("ui"));
            DG_CHECK(!payload_has_key(event->payload, "retry_text_key"));
        }
        DG_CHECK_EQ(run.summary.count_kind("show_level_up"), 1);
        check_growth_widget(run.state->presentation.growth_widget,
                            GrowthWidgetCommand::ShowLevelUp, true, "", false,
                            "SYS_05BTN_TTL_000", script);
        auto runner = std::make_shared<StoryScriptRunner>(library);
        StoryRig rig(runner);
        rig.ctx().run_script(script, false);
        check_growth_widget(rig.ctx().growth_widget,
                            GrowthWidgetCommand::ShowLevelUp, true, "", false,
                            "SYS_05BTN_TTL_000", script);
        // The command widget's IsLevelUpOnly never writes the GameOver-state
        // flag (separate fresh WB_GameOver_C instance).
        DG_CHECK(!rig.ctx().growth_is_level_up_only);
    }
    // Transition across decoded scripts in one router: ShowGrowthScreen
    // (CS_EVENT_100_00) -> LeftOnly (CS_EVENT_END10_00) -> ShowLevelUp
    // (CS_SEARCH_StartFromLose) must not inherit any field.
    er::RuntimeState state = er::make_runtime_state(&catalog);
    er::EventRouter router;
    router.bind_runtime_services(state, &catalog);
    for (const char* script : {"CS_EVENT_100_00", "CS_EVENT_END10_00",
                               "CS_Search_StartFromLose"}) {
        StoryScriptRunner runner(library);
        runner.run_script(script, false, [] {});
        const ScriptExecution* exec = runner.last_execution(script);
        DG_CHECK(exec != nullptr);
        if (exec != nullptr) {
            (void)route_script_events(*exec, router);
        }
    }
    check_growth_widget(state.presentation.growth_widget,
                        GrowthWidgetCommand::ShowLevelUp, true, "", false,
                        "SYS_05BTN_TTL_000", "cross-script sequence");
    DG_CHECK_EQ(state.presentation.growth_widget.show_growth_screen_commands, 1);
    DG_CHECK_EQ(state.presentation.growth_widget.show_growth_screen_left_only_commands, 1);
    DG_CHECK_EQ(state.presentation.growth_widget.show_level_up_commands, 1);
    DG_CHECK_EQ(state.presentation.growth_widget.total_commands(), 3);
    std::printf(
        "decoded growth scripts: growth_screen=%zu left_only=%zu "
        "show_level_up=%zu all applied to RuntimeState + SessionContext\n",
        sizeof(kGrowthScreenScripts) / sizeof(kGrowthScreenScripts[0]),
        sizeof(kGrowthLeftOnlyScripts) / sizeof(kGrowthLeftOnlyScripts[0]),
        sizeof(kShowLevelUpScripts) / sizeof(kShowLevelUpScripts[0]));
}

// Full-round scenario: the StoryScriptRunner execution stream contains the
// decoded growth commands; routing them through EventRouter matches an
// independent fresh-widget walk and the SessionContext observer snapshot.
// Also proves the GameOver state keeps its own fresh WB_GameOver_C defaults.
DG_TEST(fix12_a37_full_round_growth_widget_and_gameover_isolation) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    auto runner = std::make_shared<StoryScriptRunner>(library);
    SessionPolicies policies;
    bool saw_gameover = false;
    GrowthWidgetState at_gameover;
    GrowthWidgetState last_seen;
    policies.on_state_entered = [&](SessionContext& ctx, StateIndex index) {
        last_seen = ctx.growth_widget;
        if (index == StateIndex::GameOver) {
            saw_gameover = true;
            at_gameover = ctx.growth_widget;
        }
    };
    const ScenarioResult round =
        run_full_round_scenario(20261229, runner, policies);
    DG_CHECK(round.ticks > 0);
    DG_CHECK(saw_gameover);
    DG_CHECK(!round.trace.empty());

    const gsearch::Catalog& catalog = gsearch::default_catalog();
    er::RuntimeState state = er::make_runtime_state(&catalog);
    er::EventRouter router;
    router.bind_runtime_services(state, &catalog);
    const StoryEventRouteSummary summary =
        route_script_events(runner->executions(), router);
    DG_CHECK_EQ(summary.unrouted_events, 0);

    const int growth_screens = summary.count_kind("show_growth_screen");
    const int left_only =
        summary.count_kind("show_growth_screen_left_only");
    const int show_level_ups = summary.count_kind("show_level_up");
    const GrowthWidgetState& routed = state.presentation.growth_widget;
    DG_CHECK_EQ(routed.show_growth_screen_commands, growth_screens);
    DG_CHECK_EQ(routed.show_growth_screen_left_only_commands, left_only);
    DG_CHECK_EQ(routed.show_level_up_commands, show_level_ups);
    DG_CHECK_EQ(routed.total_commands(),
                growth_screens + left_only + show_level_ups);

    // Independent walk over the recorded event order.
    GrowthWidgetState model;
    for (const ScriptExecution& execution : runner->executions()) {
        for (const story::OutputEvent& event : execution.events) {
            if (event.kind == "show_growth_screen") {
                std::string key =
                    payload_string_value(event.payload, "retry_text_key");
                std::printf("  growth event: script=%s export=%d kind=%s "
                            "retry_text_key='%s'\n",
                            execution.script.c_str(), event.export_index,
                            event.kind.c_str(), key.c_str());
                model.apply_show_growth_screen(key);
            } else if (event.kind == "show_growth_screen_left_only") {
                std::printf("  growth event: script=%s export=%d kind=%s\n",
                            execution.script.c_str(), event.export_index,
                            event.kind.c_str());
                model.apply_show_growth_screen_left_only();
            } else if (event.kind == "show_level_up") {
                std::printf("  growth event: script=%s export=%d kind=%s\n",
                            execution.script.c_str(), event.export_index,
                            event.kind.c_str());
                model.apply_show_level_up();
            }
        }
    }
    DG_CHECK_EQ(static_cast<int>(routed.last_command),
                static_cast<int>(model.last_command));
    DG_CHECK_EQ(std::string(routed.command_name), std::string(model.command_name));
    DG_CHECK_EQ(routed.is_level_up_only, model.is_level_up_only);
    DG_CHECK_EQ(routed.retry_override_key, model.retry_override_key);
    DG_CHECK_EQ(routed.retry_hidden, model.retry_hidden);
    DG_CHECK_EQ(routed.resolve_retry_text_key(), model.resolve_retry_text_key());
    DG_CHECK_EQ(routed.valid, model.valid);

    // SessionContext applied the same stream: at GameOver and at the final
    // state entry the growth widget matches the routed RuntimeState snapshot.
    DG_CHECK_EQ(static_cast<int>(at_gameover.last_command),
                static_cast<int>(routed.last_command));
    DG_CHECK_EQ(at_gameover.is_level_up_only, routed.is_level_up_only);
    DG_CHECK_EQ(at_gameover.retry_override_key, routed.retry_override_key);
    DG_CHECK_EQ(at_gameover.retry_hidden, routed.retry_hidden);
    DG_CHECK_EQ(static_cast<int>(last_seen.last_command),
                static_cast<int>(routed.last_command));
    DG_CHECK_EQ(last_seen.is_level_up_only, routed.is_level_up_only);
    DG_CHECK_EQ(last_seen.retry_override_key, routed.retry_override_key);
    DG_CHECK_EQ(last_seen.retry_hidden, routed.retry_hidden);

    // GameOver state isolation: after CS_EVENT_100_00 configured the command
    // widget with SYS_05BTN_END_020, entering GameOver with default policies
    // still builds its own fresh WB_GameOver_C choice dialog with the default
    // SYS_05BTN_TTL_000 key and false IsLevelUpOnly.
    {
        auto command_runner = std::make_shared<StoryScriptRunner>(library);
        StoryRig rig(command_runner);
        rig.ctx().run_script("CS_EVENT_100_00", false);
        check_growth_widget(rig.ctx().growth_widget,
                            GrowthWidgetCommand::ShowGrowthScreen, false,
                            "SYS_05BTN_END_020", false, "SYS_05BTN_END_020",
                            "CS_EVENT_100_00 before GameOver");
        DG_CHECK(!rig.ctx().growth_is_level_up_only);
        rig.progress->set_run_alcohol_consumed(10);
        rig.progress->set_total_xp_and_level(0, 1);
        rig.enter(StateIndex::GameOver);
        DG_CHECK_EQ(rig.top_name(), std::string("GameOver"));
        DG_CHECK(trace_has(rig.ctx(), "choice_dialog", "GameOver",
                           "left=SYS_05BTN_END_000 right=SYS_05BTN_TTL_000 "
                           "use_money=false retry_text_resolved=true"));
        DG_CHECK(!trace_has(rig.ctx(), "choice_dialog", "GameOver",
                            "right=SYS_05BTN_END_020"));
        DG_CHECK(!trace_has(rig.ctx(), "notify_growth_finished", "GameOver"));
        DG_CHECK(!rig.ctx().growth_is_level_up_only);
        // The command widget state is untouched by the GameOver state.
        check_growth_widget(rig.ctx().growth_widget,
                            GrowthWidgetCommand::ShowGrowthScreen, false,
                            "SYS_05BTN_END_020", false, "SYS_05BTN_END_020",
                            "command widget after GameOver");
    }
    // Same for ShowLevelUp: command widget IsLevelUpOnly=true must not flip
    // the GameOver state's choice/notify branch.
    {
        auto command_runner = std::make_shared<StoryScriptRunner>(library);
        StoryRig rig(command_runner);
        rig.ctx().run_script("CS_Battle_Win", false);
        check_growth_widget(rig.ctx().growth_widget,
                            GrowthWidgetCommand::ShowLevelUp, true, "", false,
                            "SYS_05BTN_TTL_000",
                            "CS_Battle_Win before GameOver");
        rig.progress->set_run_alcohol_consumed(10);
        rig.progress->set_total_xp_and_level(0, 1);
        rig.enter(StateIndex::GameOver);
        DG_CHECK_EQ(rig.top_name(), std::string("GameOver"));
        DG_CHECK(trace_has(rig.ctx(), "choice_dialog", "GameOver",
                           "right=SYS_05BTN_TTL_000"));
        DG_CHECK(!trace_has(rig.ctx(), "notify_growth_finished", "GameOver"));
        DG_CHECK(!rig.ctx().growth_is_level_up_only);
        check_growth_widget(rig.ctx().growth_widget,
                            GrowthWidgetCommand::ShowLevelUp, true, "", false,
                            "SYS_05BTN_TTL_000",
                            "command widget after GameOver (ShowLevelUp)");
    }
    // Host policy seam still drives the GameOver-state choice dialog
    // (regression check: default_session_policies hooks unchanged).
    {
        SessionDependencies deps;
        deps.policies.retry_text_override_key = [](const SessionContext&) {
            return std::string("SYS_05BTN_END_020");
        };
        Rig rig(std::move(deps));
        rig.progress->set_run_alcohol_consumed(10);
        rig.progress->set_total_xp_and_level(0, 1);
        rig.enter(StateIndex::GameOver);
        DG_CHECK(trace_has(rig.ctx(), "choice_dialog", "GameOver",
                           "right=SYS_05BTN_END_020 use_money=false "
                           "retry_text_resolved=true"));
        DG_CHECK(!rig.ctx().growth_widget.valid);
    }
    std::printf(
        "full-round growth widget: executions=%d growth_screen=%d "
        "left_only=%d show_level_up=%d -> last=%s is_level_up_only=%d "
        "override='%s' hidden=%d resolved='%s'\n",
        summary.executions, growth_screens, left_only, show_level_ups,
        routed.command_name, routed.is_level_up_only ? 1 : 0,
        routed.retry_override_key.c_str(), routed.retry_hidden ? 1 : 0,
        routed.resolve_retry_text_key().c_str());
}

int main() {
    return run_gameplay_test_suite("dg_fix12_agent37_growth_widget_tests");
}
