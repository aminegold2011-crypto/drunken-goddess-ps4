// fix12 F8: decoded EventScript runner tests (CS_Battle_Lose args/switch,
// CS_EVENT_020_00, CS_Battle_GameOver) and MainGameSession integration.
#include <cstddef>
#include <cstdint>
#include <memory>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "dg/story/script.hpp"
#include "gameplay/main_game_session.h"
#include "gameplay/story_script_runner.h"
#include "gameplay_test_runner.h"
#include "session_test_helpers.h"
#include "test_harness.h"

namespace story = dg::story;
using namespace dg::gameplay::session;
using namespace dg::test::session_helpers;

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

int64_t payload_int(const story::OutputEvent& event, std::string_view key,
                    int64_t fallback = -999) {
    const story::Json* value = event.payload.find(key);
    return value != nullptr && value->is_number() ? value->as_int() : fallback;
}

bool has_dialogue_key(const ScriptExecution& exec, std::string_view key) {
    for (const story::OutputEvent& event : exec.events) {
        if (event.kind != "dialogue") {
            continue;
        }
        const story::Json* text_key = event.payload.find("text_key");
        if (text_key != nullptr && text_key->is_string() &&
            text_key->as_string() == key) {
            return true;
        }
    }
    return false;
}

bool has_dialogue_prefix(const ScriptExecution& exec, std::string_view prefix) {
    for (const story::OutputEvent& event : exec.events) {
        if (event.kind != "dialogue") {
            continue;
        }
        const story::Json* text_key = event.payload.find("text_key");
        if (text_key != nullptr && text_key->is_string() &&
            text_key->as_string().rfind(prefix, 0) == 0) {
            return true;
        }
    }
    return false;
}

const story::OutputEvent* find_switch(const ScriptExecution& exec) {
    for (const story::OutputEvent& event : exec.events) {
        if (event.kind == "switch") {
            return &event;
        }
    }
    return nullptr;
}

struct SessionRig {
    std::shared_ptr<MemoryProgressService> progress;
    std::shared_ptr<MemoryPresentationService> presentation;
    dg::core::StateMachine machine;
    MainGameSession session;

    explicit SessionRig(std::shared_ptr<StoryScriptRunner> runner)
        : progress(std::make_shared<MemoryProgressService>()),
          presentation(std::make_shared<MemoryPresentationService>()),
          machine(),
          session(make_deps(runner, progress, presentation)) {}

    static SessionDependencies make_deps(
        const std::shared_ptr<StoryScriptRunner>& runner,
        const std::shared_ptr<MemoryProgressService>& progress,
        const std::shared_ptr<MemoryPresentationService>& presentation) {
        SessionDependencies deps;
        deps.scripts = runner;
        deps.progress = progress;
        deps.presentation = presentation;
        return deps;
    }

    SessionContext& ctx() { return *session.context(); }
    void step(int count = 1) {
        for (int i = 0; i < count; ++i) {
            machine.step(1.0 / 60.0);
        }
    }
    void push(dg::core::EventType type) { (void)machine.events().push(type); }
    // fix12d: the legacy T29 enter_ending hook was removed; ending-state tests
    // push the concrete ending state through the generic enter_state hook.
    void enter_ending_state(int id) {
        const StateIndex index = id == 1 ? StateIndex::Ending_01
                               : id == 2 ? StateIndex::Ending_02
                                         : StateIndex::Ending;
        session.enter_state(machine, index);
    }
};

}  // namespace

DG_TEST(fix12_story_runner_executes_battle_lose_with_remain_life_args) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }

    StoryScriptRunner runner(library);
    int completed = 0;
    int aborted = 0;

    ScriptRequest request;
    request.script_id = "CS_Battle_Lose";
    request.async = true;
    request.args.ints.emplace("RemainLife", 2);
    runner.run_script(request, [&completed] { ++completed; },
                      [&aborted] { ++aborted; });

    DG_CHECK_EQ(completed, 1);
    DG_CHECK_EQ(aborted, 0);
    DG_CHECK_EQ(runner.completed().size(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(runner.calls().size(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(runner.calls()[0].args.ints.at("RemainLife"), 2);

    const ScriptExecution* lp2 = runner.last_execution("CS_Battle_Lose");
    DG_CHECK(lp2 != nullptr);
    if (lp2 == nullptr) {
        return;
    }
    DG_CHECK(lp2->found);
    DG_CHECK(lp2->finished);
    DG_CHECK(!lp2->faulted);
    DG_CHECK(lp2->final_status == story::VmStatus::Finished);
    DG_CHECK_EQ(lp2->unknown_commands, 0ULL);
    DG_CHECK(lp2->executed_commands >= 19ULL);
    DG_CHECK(lp2->timer_steps >= 1ULL);
    // Decoded CS_Battle_Lose command sequence executed for real.
    DG_CHECK_EQ(lp2->class_count("BCS_ChobiCommand_RemoveAllGlasses"), 1);
    DG_CHECK_EQ(lp2->class_count("BCS_ChobiCommand_EnableDrunkEffect"), 1);
    DG_CHECK_EQ(lp2->class_count("BCS_ChobiCommand_PlayFamAnim"), 1);
    DG_CHECK_EQ(lp2->class_count("BCS_ChobiCommand_FadeOut"), 1);
    DG_CHECK(lp2->class_count("BCS_ChobiCommand_Dialogue") >= 2);
    DG_CHECK_EQ(lp2->class_count("BCS_ChobiCommand_StartSearchMode"), 1);
    DG_CHECK(lp2->event_count("play_se") >= 2);
    DG_CHECK(lp2->event_count("set_bgm_volume") >= 2);
    DG_CHECK_EQ(lp2->event_count("play_fam_anim"), 1);
    DG_CHECK_EQ(lp2->event_count("fade_out"), 1);
    DG_CHECK_EQ(lp2->event_count("start_search_mode"), 1);

    // RemainLife=2 selects Case_1 (Value=2) -> dialogue EVE_022_000.
    const story::OutputEvent* sw2 = find_switch(*lp2);
    DG_CHECK(sw2 != nullptr);
    if (sw2 != nullptr) {
        DG_CHECK_EQ(payload_int(*sw2, "selected_case_index"), 1);
        DG_CHECK_EQ(payload_int(*sw2, "selected_export_index"), 29);
        DG_CHECK_EQ(payload_int(*sw2, "case_count"), 3);
    }
    DG_CHECK(has_dialogue_key(*lp2, "EVE_022_000"));
    DG_CHECK(!has_dialogue_key(*lp2, "EVE_023_000"));
    const story::OutputEvent* search = lp2->find_event("start_search_mode");
    DG_CHECK(search != nullptr);
    if (search != nullptr) {
        const story::Json* win = search->payload.find("win");
        DG_CHECK(win != nullptr && win->is_bool() && !win->as_bool());
    }

    // RemainLife=3 selects Case_2 (Value=3) -> dialogue EVE_023_000.
    request.args.ints["RemainLife"] = 3;
    runner.run_script(request, [&completed] { ++completed; },
                      [&aborted] { ++aborted; });
    const ScriptExecution* lp3 = runner.last_execution("CS_Battle_Lose");
    DG_CHECK(lp3 != nullptr && lp3->finished && !lp3->faulted);
    if (lp3 != nullptr) {
        const story::OutputEvent* sw3 = find_switch(*lp3);
        DG_CHECK(sw3 != nullptr);
        if (sw3 != nullptr) {
            DG_CHECK_EQ(payload_int(*sw3, "selected_case_index"), 2);
            DG_CHECK_EQ(payload_int(*sw3, "selected_export_index"), 30);
        }
        DG_CHECK(has_dialogue_key(*lp3, "EVE_023_000"));
        DG_CHECK(!has_dialogue_key(*lp3, "EVE_022_000"));
    }

    // RemainLife=1 selects Case_0. CS_Battle_Lose export 25 serializes no
    // Value property; original ctor BCS_ChobiCondition_RemainLife 0x144d92740
    // writes Op=0 (Equal) and Value=1 (c7 43 3c 01 00 00 00), so the omitted
    // Value defaults to 1 (docs/gameplay/search_rules_recovered.md U17).
    request.args.ints["RemainLife"] = 1;
    runner.run_script(request, [&completed] { ++completed; },
                      [&aborted] { ++aborted; });
    const ScriptExecution* lp1 = runner.last_execution("CS_Battle_Lose");
    DG_CHECK(lp1 != nullptr && lp1->finished && !lp1->faulted);
    if (lp1 != nullptr) {
        const story::OutputEvent* sw1 = find_switch(*lp1);
        DG_CHECK(sw1 != nullptr);
        if (sw1 != nullptr) {
            DG_CHECK_EQ(payload_int(*sw1, "selected_case_index"), 0);
            DG_CHECK_EQ(payload_int(*sw1, "selected_export_index"), 28);
        }
        DG_CHECK(has_dialogue_key(*lp1, "EVE_021_000"));
        DG_CHECK(has_dialogue_key(*lp1, "EVE_021_010"));
        DG_CHECK(!has_dialogue_prefix(*lp1, "EVE_022_"));
        DG_CHECK(!has_dialogue_prefix(*lp1, "EVE_023_"));
        DG_CHECK(lp1->class_count("BCS_ChobiCommand_StartSearchMode") == 1);
    }

    // RemainLife=0 matches no serialized Value (1/2/3) under Equal.
    request.args.ints["RemainLife"] = 0;
    runner.run_script(request, [&completed] { ++completed; },
                      [&aborted] { ++aborted; });
    const ScriptExecution* lp0 = runner.last_execution("CS_Battle_Lose");
    DG_CHECK(lp0 != nullptr && lp0->finished && !lp0->faulted);
    if (lp0 != nullptr) {
        const story::OutputEvent* sw0 = find_switch(*lp0);
        DG_CHECK(sw0 != nullptr);
        if (sw0 != nullptr) {
            DG_CHECK_EQ(payload_int(*sw0, "selected_case_index"), -1);
            DG_CHECK_EQ(payload_int(*sw0, "selected_export_index"), -1);
        }
        DG_CHECK(!has_dialogue_prefix(*lp0, "EVE_021_0"));
        DG_CHECK(!has_dialogue_prefix(*lp0, "EVE_022_"));
        DG_CHECK(!has_dialogue_prefix(*lp0, "EVE_023_"));
        DG_CHECK(lp0->class_count("BCS_ChobiCommand_StartSearchMode") == 1);
    }
    DG_CHECK_EQ(completed, 4);
    DG_CHECK_EQ(aborted, 0);
}

DG_TEST(fix12_story_runner_executes_event_020_and_game_over) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    StoryScriptRunner runner(library);

    // CS_EVENT_020_00: opening/ending comic event script with nested
    // RunScript calls, timers, BGM/SE, camera shake and WaitNext.
    int done_flag = 0;
    runner.run_script("CS_EVENT_020_00", true, [&done_flag] { ++done_flag; });
    DG_CHECK_EQ(done_flag, 1);
    const ScriptExecution* ev = runner.last_execution("CS_EVENT_020_00");
    DG_CHECK(ev != nullptr);
    if (ev != nullptr) {
        DG_CHECK(ev->found);
        DG_CHECK(ev->finished);
        DG_CHECK(!ev->faulted);
        DG_CHECK_EQ(ev->unknown_commands, 0ULL);
        DG_CHECK(ev->executed_commands > 60ULL);
        DG_CHECK(ev->timer_steps >= 6ULL);
        DG_CHECK(ev->advances >= 1);
        DG_CHECK_EQ(ev->class_count("BCS_ChobiCommand_StartComic"), 1);
        DG_CHECK_EQ(ev->class_count("BCS_ChobiCommand_WaitNext"), 1);
        DG_CHECK(ev->class_count("BCS_ChobiCommand_CameraShake") >= 2);
        DG_CHECK(ev->class_count("BCS_ChobiCommand_ChangeComicImage") >= 2);
        DG_CHECK(ev->event_count("play_bgm") >= 1);
        DG_CHECK(ev->event_count("play_se") >= 1);
        DG_CHECK(ev->event_count("wait_next") == 1);
        DG_CHECK(ev->event_count("start_comic") == 1);
        // Nested CBS_Command_RunScript sub-scripts resolved and executed.
        int resolved_run_scripts = 0;
        int script_started = 0;
        for (const story::OutputEvent& event : ev->events) {
            if (event.kind == "script_started") {
                ++script_started;
            }
            if (event.kind == "run_script") {
                const story::Json* resolved = event.payload.find("resolved");
                if (resolved != nullptr && resolved->is_bool() &&
                    resolved->as_bool()) {
                    ++resolved_run_scripts;
                }
            }
        }
        DG_CHECK(resolved_run_scripts >= 1);
        DG_CHECK(script_started >= 2);
    }

    // CS_Battle_GameOver: AchieveEnding(1) -> ShowEnding -> FadeIn(0.5) ->
    // SetBGMVolume(0.3) -> Wait(2.0) -> WaitNext -> HideEnding.
    runner.run_script("CS_Battle_GameOver", true, [] {});
    const ScriptExecution* go = runner.last_execution("CS_Battle_GameOver");
    DG_CHECK(go != nullptr);
    if (go != nullptr) {
        DG_CHECK(go->found);
        DG_CHECK(go->finished);
        DG_CHECK(!go->faulted);
        DG_CHECK_EQ(go->unknown_commands, 0ULL);
        DG_CHECK(go->timer_steps >= 1ULL);
        DG_CHECK(go->advances >= 1);
        const story::OutputEvent* achieve = nullptr;
        for (const story::OutputEvent& event : go->events) {
            if (event.command_class == "BCS_ChobiCommand_AchieveEnding") {
                achieve = &event;
                break;
            }
        }
        DG_CHECK(achieve != nullptr);
        if (achieve != nullptr) {
            DG_CHECK_EQ(achieve->kind, std::string("achieve_ending"));
            DG_CHECK_EQ(payload_int(*achieve, "ending_id"), 1);
        }
        DG_CHECK_EQ(go->class_count("BCS_ChobiCommand_ShowEnding"), 1);
        DG_CHECK_EQ(go->class_count("BCS_ChobiCommand_FadeIn"), 1);
        DG_CHECK_EQ(go->class_count("BCS_ChobiCommand_HideEnding"), 1);
        DG_CHECK_EQ(go->event_count("show_ending"), 1);
        DG_CHECK_EQ(go->event_count("fade_in"), 1);
        DG_CHECK_EQ(go->event_count("wait_next"), 1);
        DG_CHECK_EQ(go->event_count("hide_ending"), 1);
    }

    // Missing script faults instead of silently recording a no-op.
    runner.run_script("CS_Does_Not_Exist", true, [] {});
    const ScriptExecution* missing = runner.last_execution("CS_Does_Not_Exist");
    DG_CHECK(missing != nullptr);
    if (missing != nullptr) {
        DG_CHECK(!missing->found);
        DG_CHECK(missing->faulted);
        DG_CHECK(missing->final_status == story::VmStatus::Fault);
        DG_CHECK(missing->last_error.find("script not found") != std::string::npos);
    }
}

DG_TEST(fix12_bust_player_story_runner_args_and_t25) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    auto runner = std::make_shared<StoryScriptRunner>(library);
    SessionRig rig(runner);
    rig.progress->set_lp(3);
    rig.ctx().bust_coin_flip_fix_result = true;
    rig.ctx().bust_coin_flip_result = true;
    rig.session.enter_state(rig.machine, StateIndex::BustPlayer);
    rig.step();

    // Start CoinFlip shows WB_CoinFlip and waits for OnPressed (the asset has
    // no local caller of Start CoinFlip @3275).
    DG_CHECK_EQ(std::string(rig.machine.top_name()), std::string("BustPlayer"));
    DG_CHECK(trace_has(rig.ctx(), "coin_flip_start", "BustPlayer", "StartCoinFlip@3275"));
    DG_CHECK(trace_has(rig.ctx(), "end_ability", "BustPlayer", "K2_EndAbility@368"));
    DG_CHECK(rig.presentation->has("show_widget", "WB_CoinFlip"));
    rig.machine.events().push(session_events::kCoinFlipPressed);
    rig.step(); // OnPressed_Event -> Result (RandomBool -> IsFront + WaitDelay 2.0)
    rig.step(120); // WaitDelay(2.0) @3466 -> OnFinish_37D1 -> T25

    const SessionContext& ctx = rig.ctx();
    DG_CHECK_EQ(std::string(rig.machine.top_name()), std::string("ChoiseSkillItem"));
    DG_CHECK_EQ(ctx.last_bust_transition, std::string("T25"));
    DG_CHECK(trace_has(ctx, "script", "BustPlayer",
                       "CS_Battle_Lose async RemainLife=3"));
    DG_CHECK(trace_has(ctx, "script_completed", "BustPlayer", "CS_Battle_Lose"));
    DG_CHECK(trace_has(ctx, "coin_flip_ui", "BustPlayer",
                       "WB_CoinFlip -> OnPressed_Event -> WB_CoinFlipResult IsFront=true source=fixed"));
    DG_CHECK(trace_has(ctx, "wait_delay", "BustPlayer", "WaitDelay=2.000000 IsFront=true"));
    DG_CHECK(trace_has(ctx, "coin_flip_finish", "BustPlayer",
                       "OnFinish_37D1@4114 RemoveFromParent(WB_CoinFlipResult)"));
    DG_CHECK(trace_has(ctx, "end_ability", "BustPlayer", "K2_EndAbility@3260"));
    DG_CHECK(rig.presentation->has("show_widget", "WB_CoinFlip"));
    DG_CHECK(rig.presentation->has("hide_widget", "WB_CoinFlip"));
    DG_CHECK(rig.presentation->has("show_widget", "WB_CoinFlipResult"));
    DG_CHECK(rig.presentation->has("hide_widget", "WB_CoinFlipResult"));

    DG_CHECK(runner->has_call("CS_Battle_Lose"));
    DG_CHECK_EQ(runner->calls().size(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(runner->calls()[0].args.ints.at("RemainLife"), 3);
    const ScriptExecution* lose = runner->last_execution("CS_Battle_Lose");
    DG_CHECK(lose != nullptr);
    if (lose != nullptr) {
        DG_CHECK(lose->finished);
        DG_CHECK(!lose->faulted);
        const story::OutputEvent* sw = find_switch(*lose);
        DG_CHECK(sw != nullptr);
        if (sw != nullptr) {
            // GetLP()=3 -> Case_2 (Value=3).
            DG_CHECK_EQ(payload_int(*sw, "selected_case_index"), 2);
        }
        DG_CHECK(has_dialogue_key(*lose, "EVE_023_000"));
    }
}

DG_TEST(fix12_bust_player_t23_waits_for_on_completed_and_on_aborted) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    {
        // Deferred async completion: BustPlayer must stay active until the
        // CS_EVENT_020_00 OnCompleted callback fires (pump), then T23.
        StoryScriptRunner::Options options;
        options.defer_async_callbacks = true;
        auto runner = std::make_shared<StoryScriptRunner>(library, options);
        SessionRig rig(runner);
        rig.progress->set_lp(0);
        rig.session.enter_state(rig.machine, StateIndex::BustPlayer);
        rig.step();

        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(std::string(rig.machine.top_name()), std::string("BustPlayer"));
        DG_CHECK(ctx.active_state == StateIndex::BustPlayer);
        DG_CHECK(trace_has(ctx, "script", "BustPlayer", "CS_EVENT_020_00 async"));
        DG_CHECK(!trace_has(ctx, "script_completed", "BustPlayer", "CS_EVENT_020_00"));
        DG_CHECK(!has_transition(ctx, "T23"));
        DG_CHECK(ctx.last_bust_transition.empty());
        DG_CHECK_EQ(ctx.running_scripts, 1);
        DG_CHECK_EQ(ctx.last_script, std::string("CS_EVENT_020_00"));
        DG_CHECK_EQ(runner->pending_count(), static_cast<std::size_t>(1));
        DG_CHECK(runner->has_call("CS_EVENT_020_00"));
        const ScriptExecution* ev = runner->last_execution("CS_EVENT_020_00");
        DG_CHECK(ev != nullptr && ev->finished && !ev->faulted);

        rig.session.pump(rig.machine);
        DG_CHECK(trace_has(ctx, "script_completed", "BustPlayer", "CS_EVENT_020_00"));
        DG_CHECK(has_transition(ctx, "T23"));
        DG_CHECK_EQ(ctx.last_bust_transition, std::string("T23"));
        DG_CHECK_EQ(ctx.running_scripts, 0);
        DG_CHECK_EQ(runner->pending_count(), static_cast<std::size_t>(0));
        // Transition is queued by the script callback, applied on the tick.
        DG_CHECK_EQ(rig.machine.pending_transition_count(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(std::string(rig.machine.top_name()), std::string("BustPlayer"));

        rig.step();
        DG_CHECK_EQ(std::string(rig.machine.top_name()), std::string("GameOver"));
        DG_CHECK(rig.ctx().active_state == StateIndex::GameOver);
        DG_CHECK_EQ(transition_count(rig.ctx(), "T23"), 1);
    }
    {
        // OnAborted_8DE shares the GiveAbilityAndActivateOnce target: an
        // aborted CS_EVENT_020_00 still transitions to GameOver (T23).
        StoryScriptRunner::Options options;
        options.defer_async_callbacks = true;
        auto runner = std::make_shared<StoryScriptRunner>(library, options);
        SessionRig rig(runner);
        rig.progress->set_lp(0);
        rig.session.enter_state(rig.machine, StateIndex::BustPlayer);
        rig.step();

        DG_CHECK_EQ(std::string(rig.machine.top_name()), std::string("BustPlayer"));
        DG_CHECK(!has_transition(rig.ctx(), "T23"));
        runner->abort_pending();
        DG_CHECK_EQ(runner->aborted().size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(runner->aborted()[0], std::string("CS_EVENT_020_00"));
        DG_CHECK(trace_has(rig.ctx(), "script_aborted", "BustPlayer", "CS_EVENT_020_00"));
        DG_CHECK(has_transition(rig.ctx(), "T23"));
        DG_CHECK_EQ(rig.ctx().running_scripts, 0);

        rig.step();
        DG_CHECK_EQ(std::string(rig.machine.top_name()), std::string("GameOver"));
        DG_CHECK_EQ(transition_count(rig.ctx(), "T23"), 1);
    }
}

DG_TEST(fix12_result_scripts_missing_fault_routes_to_abort_without_commands) {
    // fix12a helper agent-28: a missing/faulted result script is routed by
    // StoryScriptRunner to OnAborted (the 5-argument SessionContext::run_script
    // call supplies no distinct OnFailed, matching the original Kismet
    // callbacks), never OnCompleted. Original Kismet (shipping uasset probe
    // sha256 8754a7e9012fe6b40cf592df92e971afd7b9c71e38cdd2e40416954d4e58935c):
    // GA_MainGameState_BustBoth OnFailed @508 -> @527 jump @10 K2_EndAbility
    // and GA_MainGameState_BustBartender OnFailed @4239 -> @4258 store
    // Instance + EX_PopExecutionFlow never execute the decoded script
    // commands, award a coin, run HideCoinUI, restart or transition.
    std::shared_ptr<const story::ScriptLibrary> missing_library;
    {
        auto runner = std::make_shared<StoryScriptRunner>(missing_library);
        SessionRig rig(runner);
        rig.progress->set_coin(5);
        rig.session.enter_state(rig.machine, StateIndex::BustBoth);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(std::string(rig.machine.top_name()), std::string("BustBoth"));
        DG_CHECK(ctx.active_state == StateIndex::BustBoth);
        DG_CHECK_EQ(runner->aborted().size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(runner->aborted()[0], std::string("CS_Battle_Draw"));
        DG_CHECK(runner->completed().empty());
        const ScriptExecution* exec = runner->last_execution("CS_Battle_Draw");
        DG_CHECK(exec != nullptr && !exec->found);
        DG_CHECK(exec != nullptr && exec->faulted);
        DG_CHECK(exec != nullptr && exec->final_status == story::VmStatus::Fault);
        DG_CHECK(trace_has(ctx, "script_aborted", "BustBoth", "CS_Battle_Draw"));
        DG_CHECK(trace_has(ctx, "script_abort_handler", "BustBoth", "K2_EndAbility @10"));
        DG_CHECK_EQ(trace_count(ctx, "script_completed", "BustBoth"), 0);
        DG_CHECK(!trace_has(ctx, "script_command", "BustBoth"));
        DG_CHECK(!trace_has(ctx, "victory_coin", "BustBoth"));
        DG_CHECK(!trace_has(ctx, "add_coin", "BustBoth"));
        DG_CHECK(!trace_has(ctx, "restart_main_game", "BustBoth"));
        DG_CHECK(!has_transition(ctx, "T27"));
        DG_CHECK_EQ(ctx.running_scripts, 0);
        DG_CHECK(ctx.last_bust_transition.empty());
        DG_CHECK_EQ(rig.progress->coin(), 5);
        DG_CHECK(!rig.presentation->has("out_coin_ui", "WB_MainGame"));
        DG_CHECK(!rig.presentation->has("hide_widget", "WB_MainGame"));
    }
    {
        auto runner = std::make_shared<StoryScriptRunner>(missing_library);
        SessionRig rig(runner);
        rig.progress->set_coin(5);
        rig.session.enter_state(rig.machine, StateIndex::BustBartender);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK_EQ(std::string(rig.machine.top_name()),
                    std::string("BustBartender"));
        DG_CHECK(ctx.active_state == StateIndex::BustBartender);
        DG_CHECK_EQ(runner->aborted().size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(runner->aborted()[0], std::string("CS_EVENT_010_00"));
        DG_CHECK(runner->completed().empty());
        const ScriptExecution* exec = runner->last_execution("CS_EVENT_010_00");
        DG_CHECK(exec != nullptr && !exec->found);
        DG_CHECK(exec != nullptr && exec->faulted);
        DG_CHECK(exec != nullptr && exec->final_status == story::VmStatus::Fault);
        DG_CHECK(trace_has(ctx, "script_aborted", "BustBartender", "CS_EVENT_010_00"));
        DG_CHECK(trace_has(ctx, "script_abort_handler", "BustBartender",
                           "PopExecutionFlow"));
        DG_CHECK_EQ(trace_count(ctx, "script_completed", "BustBartender"), 0);
        DG_CHECK(!trace_has(ctx, "script_command", "BustBartender"));
        DG_CHECK_EQ(trace_count(ctx, "victory_coin", "BustBartender"), 0);
        DG_CHECK_EQ(trace_count(ctx, "add_coin", "BustBartender"), 0);
        DG_CHECK(!trace_has(ctx, "wait_delay", "BustBartender"));
        DG_CHECK(!trace_has(ctx, "coin_ui", "BustBartender"));
        DG_CHECK(!has_transition(ctx, "T26"));
        DG_CHECK_EQ(ctx.running_scripts, 0);
        DG_CHECK(ctx.last_bust_transition.empty());
        DG_CHECK_EQ(rig.progress->coin(), 5);
        DG_CHECK(!rig.presentation->has("out_coin_ui", "WB_MainGame"));
        DG_CHECK(!rig.presentation->has("hide_widget", "WB_MainGame"));
    }
}

DG_TEST(fix12_bust_player_on_failed_distinct_from_on_aborted_and_on_completed) {
    // a54 callback table for GA_MainGameState_BustPlayer:
    //   8DE (LP==0, CS_EVENT_020_00): OnCompleted@305 / OnAborted@61 ->
    //       GameOver@100 + K2_EndAbility@290; OnFailed@41 is a NO-OP.
    //   6F6C (LP!=0, CS_Battle_Lose): OnCompleted@403 / OnFailed@349 ->
    //       K2_EndAbility@368; OnAborted@383 is a NO-OP.
    // A runner-reported failure (missing, faulted or unfinished script) must
    // reach OnFailed only, never OnCompleted or OnAborted.
    auto empty_library = std::make_shared<const story::ScriptLibrary>();
    {
        // 8DE OnFailed_8DE @41 no-op: a failed CS_EVENT_020_00 must NOT
        // transition to GameOver (T23) or emit K2_EndAbility@290.
        auto runner = std::make_shared<StoryScriptRunner>(empty_library);
        SessionRig rig(runner);
        rig.progress->set_lp(0);
        rig.session.enter_state(rig.machine, StateIndex::BustPlayer);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(trace_has(ctx, "script", "BustPlayer", "CS_EVENT_020_00 async"));
        DG_CHECK(trace_has(ctx, "script_failed", "BustPlayer", "CS_EVENT_020_00"));
        DG_CHECK(!trace_has(ctx, "script_completed", "BustPlayer", "CS_EVENT_020_00"));
        DG_CHECK(!trace_has(ctx, "script_aborted", "BustPlayer", "CS_EVENT_020_00"));
        DG_CHECK(!has_transition(ctx, "T23"));
        DG_CHECK(!trace_has(ctx, "end_ability", "BustPlayer", "K2_EndAbility@290"));
        DG_CHECK_EQ(std::string(rig.machine.top_name()), std::string("BustPlayer"));
        DG_CHECK(ctx.active_state == StateIndex::BustPlayer);
        DG_CHECK_EQ(ctx.running_scripts, 0);
        DG_CHECK_EQ(runner->aborted().size(), static_cast<std::size_t>(1));
        DG_CHECK(runner->has_call("CS_EVENT_020_00"));
    }
    {
        // 6F6C OnFailed_6F6C @349 -> K2_EndAbility @368: a failed
        // CS_Battle_Lose must still emit the end-ability row that the old
        // on_aborted=no-op routing silently dropped.
        auto runner = std::make_shared<StoryScriptRunner>(empty_library);
        SessionRig rig(runner);
        rig.progress->set_lp(2);
        rig.session.enter_state(rig.machine, StateIndex::BustPlayer);
        rig.step();
        const SessionContext& ctx = rig.ctx();
        DG_CHECK(trace_has(ctx, "script", "BustPlayer",
                           "CS_Battle_Lose async RemainLife=2"));
        DG_CHECK(trace_has(ctx, "script_failed", "BustPlayer", "CS_Battle_Lose"));
        DG_CHECK(trace_has(ctx, "end_ability", "BustPlayer", "K2_EndAbility@368"));
        DG_CHECK(!trace_has(ctx, "script_aborted", "BustPlayer", "CS_Battle_Lose"));
        DG_CHECK(!trace_has(ctx, "end_ability", "BustPlayer", "K2_EndAbility@290"));
        DG_CHECK_EQ(ctx.running_scripts, 0);
        DG_CHECK_EQ(runner->aborted().size(), static_cast<std::size_t>(1));
    }
    {
        // 6F6C OnAborted_6F6C @383 is a no-op: aborting a pending
        // CS_Battle_Lose must not emit K2_EndAbility@368 / script_failed,
        // while OnCompleted (pump) does emit it.
        const auto library = bundle_library();
        DG_CHECK(library != nullptr);
        if (library == nullptr) {
            return;
        }
        StoryScriptRunner::Options options;
        options.defer_async_callbacks = true;
        {
            auto runner = std::make_shared<StoryScriptRunner>(library, options);
            SessionRig rig(runner);
            rig.progress->set_lp(2);
            rig.session.enter_state(rig.machine, StateIndex::BustPlayer);
            rig.step();
            const SessionContext& ctx = rig.ctx();
            DG_CHECK_EQ(runner->pending_count(), static_cast<std::size_t>(1));
            DG_CHECK(!trace_has(ctx, "end_ability", "BustPlayer", "K2_EndAbility@368"));
            runner->abort_pending();
            DG_CHECK(trace_has(ctx, "script_aborted", "BustPlayer", "CS_Battle_Lose"));
            DG_CHECK(!trace_has(ctx, "script_failed", "BustPlayer", "CS_Battle_Lose"));
            DG_CHECK(!trace_has(ctx, "end_ability", "BustPlayer", "K2_EndAbility@368"));
            DG_CHECK_EQ(ctx.running_scripts, 0);
        }
        {
            auto runner = std::make_shared<StoryScriptRunner>(library, options);
            SessionRig rig(runner);
            rig.progress->set_lp(2);
            rig.session.enter_state(rig.machine, StateIndex::BustPlayer);
            rig.step();
            const SessionContext& ctx = rig.ctx();
            DG_CHECK(!trace_has(ctx, "end_ability", "BustPlayer", "K2_EndAbility@368"));
            rig.session.pump(rig.machine);
            DG_CHECK(trace_has(ctx, "script_completed", "BustPlayer", "CS_Battle_Lose"));
            DG_CHECK(trace_has(ctx, "end_ability", "BustPlayer", "K2_EndAbility@368"));
            DG_CHECK(!trace_has(ctx, "script_failed", "BustPlayer", "CS_Battle_Lose"));
            DG_CHECK_EQ(ctx.running_scripts, 0);
        }
    }
}

DG_TEST(fix12_f5_gameover_missing_script_runs_on_failed_shared_completion) {
    // Original GA_MainGameState_GameOver K2_ActivateAbility @108
    // RunScriptAsync(CS_Battle_GameOver): OnCompleted @256/279, OnAborted
    // @320/343 and OnFailed @384/407 all enter the shared completion block
    // @508 (Create WB_GameOver_C -> @561 SetupChallengeGameOver -> @603
    // bPlayFadeIn=false -> @636 AddToPlayerScreen(0)). OnFailed_8AC13 @384
    // starts handler entry @489 and falls through to @508. A missing/faulted
    // script must route to the distinct OnFailed continuation (script_failed)
    // and still run the shared completion block exactly once.
    auto empty_library = std::make_shared<const story::ScriptLibrary>();
    auto runner = std::make_shared<StoryScriptRunner>(empty_library);
    SessionRig rig(runner);
    rig.progress->set_lp(0);
    rig.progress->set_run_alcohol_consumed(10);
    rig.progress->set_total_xp_and_level(0, 1);
    rig.session.enter_state(rig.machine, StateIndex::GameOver);
    rig.step();
    const SessionContext& ctx = rig.ctx();
    DG_CHECK(trace_has(ctx, "script", "GameOver", "CS_Battle_GameOver async"));
    DG_CHECK(trace_has(ctx, "script_failed", "GameOver", "CS_Battle_GameOver"));
    DG_CHECK(!trace_has(ctx, "script_completed", "GameOver", "CS_Battle_GameOver"));
    DG_CHECK(!trace_has(ctx, "script_aborted", "GameOver", "CS_Battle_GameOver"));
    DG_CHECK_EQ(ctx.running_scripts, 0);
    DG_CHECK(trace_has(ctx, "wb_gameover_create", "GameOver",
                       "K@508 Create WB_GameOver_C SetupChallengeGameOver@561 "
                       "changed=false"));
    DG_CHECK(trace_has(ctx, "wb_gameover_create", "GameOver",
                       "bPlayFadeIn=false K@603 EX_False AddToPlayerScreen(0) @636"));
    DG_CHECK_EQ(trace_count(ctx, "wb_gameover_create", "GameOver"), 1);
    DG_CHECK(rig.presentation->has("show_widget", "WB_GameOver"));
    DG_CHECK_EQ(rig.presentation->count("show_widget"), 1);
    DG_CHECK_EQ(rig.presentation->count("choice_dialog"), 1);
    DG_CHECK_EQ(rig.progress->save_count(), 1);
    DG_CHECK_EQ(rig.progress->total_xp(), 10);
    DG_CHECK_EQ(rig.progress->get_run_alcohol_consumed(), 0);
    DG_CHECK(trace_has(ctx, "add_battle_xp", "GameOver", "xp=10 total_xp=10 level=1"));
    DG_CHECK(trace_has(ctx, "choice_dialog", "GameOver", "left=SYS_05BTN_END_000"));
    // One-shot shared completion: pumping again cannot replay @508.
    rig.session.pump(rig.machine);
    rig.step();
    DG_CHECK_EQ(trace_count(ctx, "wb_gameover_create", "GameOver"), 1);
    DG_CHECK_EQ(rig.presentation->count("show_widget"), 1);
    DG_CHECK_EQ(rig.progress->save_count(), 1);
}

DG_TEST(fix12_bust_player_rng_coin_flip_deterministic_and_overridable) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    // Without a fix flag the outcome is drawn from ctx.rng (RandomBool) and
    // stored back into ctx.bust_coin_flip_result; same seed -> same outcome.
    auto run_once = [&library](std::uint64_t seed, bool& t24, bool& t25) {
        auto runner = std::make_shared<StoryScriptRunner>(library);
        SessionDependencies deps;
        deps.scripts = runner;
        deps.rng_seed = seed;
        auto progress = std::make_shared<MemoryProgressService>();
        deps.progress = progress;
        progress->set_lp(2);
        dg::core::StateMachine machine;
        MainGameSession session(std::move(deps));
        session.enter_state(machine, StateIndex::BustPlayer);
        machine.step(1.0 / 60.0);
        machine.events().push(session_events::kCoinFlipPressed);
        machine.step(1.0 / 60.0); // OnPressed -> Result draws RandomBool @3285
        for (int i = 0; i < 120; ++i) {
            machine.step(1.0 / 60.0); // WaitDelay(2.0) -> OnFinish_37D1
        }
        const SessionContext& ctx = *session.context();
        t24 = has_transition(ctx, "T24");
        t25 = has_transition(ctx, "T25");
        DG_CHECK(!ctx.bust_coin_flip_fix_result);
        DG_CHECK(ctx.bust_coin_flip_result == t25);
        DG_CHECK(trace_has(ctx, "wait_delay", "BustPlayer", "WaitDelay=2.000000"));
        DG_CHECK(trace_has(ctx, "coin_flip_finish", "BustPlayer", "OnFinish_37D1@4114"));
    };
    bool t24a = false, t25a = false, t24b = false, t25b = false;
    run_once(7, t24a, t25a);
    run_once(7, t24b, t25b);
    DG_CHECK(t24a == t24b);
    DG_CHECK(t25a == t25b);
    DG_CHECK(t24a != t25a);

    // Fix flag overrides the RNG draw (host deterministic input).
    StoryScriptRunner::Options options;
    auto runner = std::make_shared<StoryScriptRunner>(library, options);
    SessionRig rig(runner);
    rig.progress->set_lp(2);
    rig.ctx().bust_coin_flip_fix_result = true;
    rig.ctx().bust_coin_flip_result = false;
    // T24 pops BustPlayer back to its parent state (PlayDrinkToBoard).
    rig.session.enter_state(rig.machine, StateIndex::PlayDrinkToBoard);
    rig.step();
    rig.session.enter_state(rig.machine, StateIndex::BustPlayer);
    rig.step();
    DG_CHECK_EQ(std::string(rig.machine.top_name()), std::string("BustPlayer"));
    rig.machine.events().push(session_events::kCoinFlipPressed);
    rig.step(); // OnPressed -> Result IsFront=false
    rig.step(120); // WaitDelay(2.0) -> OnFinish -> Bust @3906 -> T24
    const SessionContext& ctx = rig.ctx();
    DG_CHECK_EQ(std::string(rig.machine.top_name()), std::string("PlayDrinkToBoard"));
    DG_CHECK(has_transition(ctx, "T24"));
    DG_CHECK(trace_has(ctx, "bust_coin_flip_result", "BustPlayer",
                       "CoinFlipResult=false"));
    DG_CHECK(trace_has(ctx, "coin_flip_ui", "BustPlayer", "source=fixed"));
    DG_CHECK(trace_has(ctx, "lp_check", "BustPlayer",
                       "Bust@3734 GetLP=2 EqualEqual_IntInt(0)=false"));
    DG_CHECK(rig.presentation->has("show_widget", "WB_CoinFlip"));
    DG_CHECK(rig.presentation->has("hide_widget", "WB_CoinFlip"));
    DG_CHECK(rig.presentation->has("show_widget", "WB_CoinFlipResult"));
    DG_CHECK(rig.presentation->has("hide_widget", "WB_CoinFlipResult"));
}

DG_TEST(fix12_full_round_scenario_executes_decoded_scripts_via_story_runner) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    auto runner = std::make_shared<StoryScriptRunner>(library);
    const ScenarioResult with_runner = run_full_round_scenario(20261229, runner);
    const ScenarioResult memory_runner = run_full_round_scenario(20261229);
    DG_CHECK_EQ(with_runner.ticks, 153ULL);
    DG_CHECK_EQ(with_runner.trace.size(), static_cast<std::size_t>(598));
    // 598 entries after the a57/a60/a18 union + fix12c LP residual
    // (fresh-subsystem GameOver reset row lp=0; ctor 0x144d11460 LP=MaxLP=0)
    // + the a19 postfix CS_EVENT_010_00 command ordering row (fix12a final,
    // 91579662: r15 598 / 84d8b725fc947348; fix12 helper a49 merge preview).
    DG_CHECK_EQ(with_runner.trace_hash, std::string("84d8b725fc947348"));
    DG_CHECK(with_runner.trace_text == memory_runner.trace_text);
    // The decoded runner does not alter the observed session trace, while the
    // 56 dispatched session scripts really execute through ScriptVm. fix12 F2
    // with corrected MarkFamWon polarity (0x144e0d530 returns TRUE on the first
    // win): T26 runs a single async CS_EVENT_010_00 instead of the old
    // CS_EVENT_010_00 + CS_Battle_Win pair (57 -> 56 dispatches).
    int script_rows = 0;
    for (const SessionTraceEntry& entry : with_runner.trace) {
        if (entry.action == "script") {
            ++script_rows;
        }
    }
    DG_CHECK_EQ(script_rows, 56);
    DG_CHECK_EQ(runner->calls().size(), static_cast<std::size_t>(56));
    DG_CHECK_EQ(runner->executions().size(), static_cast<std::size_t>(56));
    DG_CHECK_EQ(runner->completed().size(), static_cast<std::size_t>(56));
    int win_calls = 0;
    int event_010_calls = 0;
    for (const StoryScriptRunner::Call& call : runner->calls()) {
        if (call.script == "CS_Battle_Win") {
            ++win_calls;
        } else if (call.script == "CS_EVENT_010_00") {
            ++event_010_calls;
        }
    }
    DG_CHECK_EQ(win_calls, 0);
    DG_CHECK_EQ(event_010_calls, 1);
    DG_CHECK_EQ(runner->aborted().size(), static_cast<std::size_t>(0));
    DG_CHECK(!runner->has_pending());
    long long executed_commands = 0;
    int unknown_commands = 0;
    for (const ScriptExecution& exec : runner->executions()) {
        DG_CHECK(exec.found);
        DG_CHECK(exec.finished);
        DG_CHECK(!exec.faulted);
        DG_CHECK(exec.last_error.empty());
        executed_commands += static_cast<long long>(exec.executed_commands);
        unknown_commands += static_cast<int>(exec.unknown_commands);
    }
    DG_CHECK_EQ(unknown_commands, 0);
    // T26's CS_EVENT_010_00 executes its 59 decoded commands (including the
    // W1 FamOverkill If_1 Then branch) instead of CS_Battle_Win's 122.
    DG_CHECK_EQ(executed_commands, 974LL);

    // CS_Battle_Lose in the scenario receives RemainLife=GetLP() (LP=1 ->
    // Case_0 export 28 because the omitted Value defaults to 1 per original
    // ctor 0x144d92740; EVE_021_000/EVE_021_010 play, StartSearchMode still
    // runs with Win=false).
    bool lose_arg_found = false;
    for (const StoryScriptRunner::Call& call : runner->calls()) {
        if (call.script == "CS_Battle_Lose" && call.args.ints.count("RemainLife") != 0 &&
            call.args.ints.at("RemainLife") == 1) {
            lose_arg_found = true;
        }
    }
    DG_CHECK(lose_arg_found);
    const ScriptExecution* lose = runner->last_execution("CS_Battle_Lose");
    DG_CHECK(lose != nullptr);
    if (lose != nullptr) {
        const story::OutputEvent* sw = find_switch(*lose);
        DG_CHECK(sw != nullptr);
        if (sw != nullptr) {
            DG_CHECK_EQ(payload_int(*sw, "selected_case_index"), 0);
            DG_CHECK_EQ(payload_int(*sw, "selected_export_index"), 28);
        }
        DG_CHECK(has_dialogue_key(*lose, "EVE_021_000"));
        DG_CHECK(has_dialogue_key(*lose, "EVE_021_010"));
        DG_CHECK(!has_dialogue_prefix(*lose, "EVE_022_"));
        DG_CHECK(!has_dialogue_prefix(*lose, "EVE_023_"));
        DG_CHECK_EQ(lose->class_count("BCS_ChobiCommand_StartSearchMode"), 1);
    }

    // CS_Battle_GameOver executes AchieveEnding(1) / ShowEnding / WaitNext /
    // HideEnding; CS_EVENT_010_00 executes its decoded result commands.
    const ScriptExecution* game_over = runner->last_execution("CS_Battle_GameOver");
    DG_CHECK(game_over != nullptr);
    if (game_over != nullptr) {
        DG_CHECK(game_over->finished && !game_over->faulted);
        DG_CHECK_EQ(game_over->class_count("BCS_ChobiCommand_AchieveEnding"), 1);
        DG_CHECK_EQ(game_over->class_count("BCS_ChobiCommand_ShowEnding"), 1);
        DG_CHECK_EQ(game_over->class_count("BCS_ChobiCommand_HideEnding"), 1);
        DG_CHECK(game_over->timer_steps >= 1ULL);
        const story::OutputEvent* achieve = nullptr;
        for (const story::OutputEvent& event : game_over->events) {
            if (event.command_class == "BCS_ChobiCommand_AchieveEnding") {
                achieve = &event;
                break;
            }
        }
        DG_CHECK(achieve != nullptr);
        if (achieve != nullptr) {
            DG_CHECK_EQ(payload_int(*achieve, "ending_id"), 1);
        }
    }
    const ScriptExecution* event_010 =
        runner->last_execution("CS_EVENT_010_00");
    DG_CHECK(event_010 != nullptr);
    if (event_010 != nullptr) {
        DG_CHECK(event_010->finished && !event_010->faulted);
        DG_CHECK_EQ(event_010->executed_commands, 59);
        // AddCoinBattleWin emits its command event plus the latent Delay(0.5s)
        // resume event (pc 26); CS_EVENT_010_00 has two HideCoinUI commands.
        DG_CHECK(event_010->class_count("BP_ChobiCommand_AddCoinBattleWin_C") >= 1);
        DG_CHECK(event_010->event_count("bp_addcoinbattlewin") >= 1);
        DG_CHECK_EQ(event_010->class_count("BP_ChobiCommand_HideCoinUI_C"), 2);
        DG_CHECK_EQ(event_010->class_count("BCS_ChobiCommand_HideOverkillBonus"), 1);
        DG_CHECK_EQ(event_010->class_count("BCS_ChobiCommand_ShowLevelUp"), 1);
        DG_CHECK(event_010->class_count("BCS_ChobiCommand_StartSearchMode") >= 1);
    }
    DG_CHECK(runner->last_execution("CS_Battle_Win") == nullptr);
}

// fix12 helper agent-49 round 2: the decoded BCS_ChobiCondition_* predicates
// evaluate against the RuntimeState snapshot (all 38 providers) instead of
// falling through to always-false, and ScriptRunArgs.Ints overlay the state.
DG_TEST(fix12_story_runner_evaluates_conditions_from_runtime_state) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }

    // 1) CS_Battle_Lose Case_0 (export 25, Value omitted => 1): seeding
    //    RuntimeState.search.remain_life=1 selects Case_0 without an arg.
    {
        StoryScriptRunner runner(library);
        runner.condition_state().search.remain_life = 1;
        runner.run_script("CS_Battle_Lose", false, [] {});
        const ScriptExecution* lose = runner.last_execution("CS_Battle_Lose");
        DG_CHECK(lose != nullptr && lose->finished && !lose->faulted);
        if (lose != nullptr) {
            const story::OutputEvent* sw = find_switch(*lose);
            DG_CHECK(sw != nullptr);
            if (sw != nullptr) {
                DG_CHECK_EQ(payload_int(*sw, "selected_case_index"), 0);
                DG_CHECK_EQ(payload_int(*sw, "selected_export_index"), 28);
            }
            DG_CHECK(has_dialogue_key(*lose, "EVE_021_000"));
        }
    }

    // 2) Explicit ScriptRunArgs.RemainLife overlays the seeded state:
    //    state remain_life=1, args RemainLife=3 -> Case_2 (export 30).
    {
        StoryScriptRunner runner(library);
        runner.condition_state().search.remain_life = 1;
        ScriptRequest request;
        request.script_id = "CS_Battle_Lose";
        request.args.ints["RemainLife"] = 3;
        runner.run_script(request, [] {}, [] {});
        const ScriptExecution* lose = runner.last_execution("CS_Battle_Lose");
        DG_CHECK(lose != nullptr && lose->finished && !lose->faulted);
        if (lose != nullptr) {
            const story::OutputEvent* sw = find_switch(*lose);
            DG_CHECK(sw != nullptr);
            if (sw != nullptr) {
                DG_CHECK_EQ(payload_int(*sw, "selected_case_index"), 2);
                DG_CHECK_EQ(payload_int(*sw, "selected_export_index"), 30);
            }
            DG_CHECK(has_dialogue_key(*lose, "EVE_023_000"));
        }
    }

    // 3) CS_Battle_Draw exec[24] Switch_1: FamTableLevel>=2 selects Case_0
    //    (export 28); default table level 0 selects unconditional Case_1.
    {
        StoryScriptRunner runner(library);
        runner.run_script("CS_Battle_Draw", false, [] {});
        const ScriptExecution* draw0 = runner.last_execution("CS_Battle_Draw");
        DG_CHECK(draw0 != nullptr && draw0->finished && !draw0->faulted);
        if (draw0 != nullptr) {
            const story::OutputEvent* sw = find_switch(*draw0);
            DG_CHECK(sw != nullptr);
            if (sw != nullptr) {
                DG_CHECK_EQ(payload_int(*sw, "selected_case_index"), 1);
                DG_CHECK_EQ(payload_int(*sw, "selected_export_index"), 29);
            }
        }
        runner.condition_state().search.fam_table_level = 2;
        runner.run_script("CS_Battle_Draw", false, [] {});
        const ScriptExecution* draw2 = runner.last_execution("CS_Battle_Draw");
        DG_CHECK(draw2 != nullptr && draw2->finished && !draw2->faulted);
        if (draw2 != nullptr) {
            const story::OutputEvent* sw = find_switch(*draw2);
            DG_CHECK(sw != nullptr);
            if (sw != nullptr) {
                DG_CHECK_EQ(payload_int(*sw, "selected_case_index"), 0);
                DG_CHECK_EQ(payload_int(*sw, "selected_export_index"), 28);
            }
        }
    }

    // 4) CS_EVENT_010_00 exec[7] If_1 (export 55) on FamOverkill: default
    //    false skips TiltBoard/ShowOverkillBonus; seeding battle.fam_overkill
    //    runs both; an explicit host evaluator overrides the state.
    {
        StoryScriptRunner runner(library);
        runner.run_script("CS_EVENT_010_00", false, [] {});
        const ScriptExecution* ev0 = runner.last_execution("CS_EVENT_010_00");
        DG_CHECK(ev0 != nullptr && ev0->finished && !ev0->faulted);
        if (ev0 != nullptr) {
            // Unconditional top-level TiltBoard_1 (export 31, Reset=true) runs;
            // the conditional TiltBoard_0 (export 32) + ShowOverkillBonus_0
            // (export 27) from If_1 ThenCommands do not.
            DG_CHECK_EQ(ev0->class_count("BCS_ChobiCommand_TiltBoard"), 1);
            DG_CHECK_EQ(ev0->command_count("BCS_ChobiCommand_TiltBoard_1"), 1);
            DG_CHECK_EQ(ev0->command_count("BCS_ChobiCommand_TiltBoard_0"), 0);
            DG_CHECK_EQ(ev0->class_count("BCS_ChobiCommand_ShowOverkillBonus"), 0);
        }
        runner.condition_state().battle.fam_overkill = true;
        runner.run_script("CS_EVENT_010_00", false, [] {});
        const ScriptExecution* ev1 = runner.last_execution("CS_EVENT_010_00");
        DG_CHECK(ev1 != nullptr && ev1->finished && !ev1->faulted);
        if (ev1 != nullptr) {
            DG_CHECK_EQ(ev1->class_count("BCS_ChobiCommand_TiltBoard"), 2);
            DG_CHECK_EQ(ev1->command_count("BCS_ChobiCommand_TiltBoard_1"), 1);
            DG_CHECK_EQ(ev1->command_count("BCS_ChobiCommand_TiltBoard_0"), 1);
            DG_CHECK_EQ(ev1->class_count("BCS_ChobiCommand_ShowOverkillBonus"), 1);
        }
        runner.set_host_evaluator([](const std::string& class_name,
                                     const story::Json&)
                                      -> std::optional<bool> {
            if (class_name == "BCS_ChobiCondition_FamOverkill") {
                return false;
            }
            return std::nullopt;
        });
        runner.run_script("CS_EVENT_010_00", false, [] {});
        const ScriptExecution* ev2 = runner.last_execution("CS_EVENT_010_00");
        DG_CHECK(ev2 != nullptr && ev2->finished && !ev2->faulted);
        if (ev2 != nullptr) {
            DG_CHECK_EQ(ev2->class_count("BCS_ChobiCommand_TiltBoard"), 1);
            DG_CHECK_EQ(ev2->command_count("BCS_ChobiCommand_TiltBoard_0"), 0);
            DG_CHECK_EQ(ev2->class_count("BCS_ChobiCommand_ShowOverkillBonus"), 0);
        }
    }

    // 5) evaluate_runtime_conditions=false restores the always-false fallback.
    {
        StoryScriptRunner::Options options;
        options.evaluate_runtime_conditions = false;
        StoryScriptRunner runner(library, options);
        runner.condition_state().battle.fam_overkill = true;
        runner.run_script("CS_EVENT_010_00", false, [] {});
        const ScriptExecution* ev = runner.last_execution("CS_EVENT_010_00");
        DG_CHECK(ev != nullptr && ev->finished && !ev->faulted);
        if (ev != nullptr) {
            DG_CHECK_EQ(ev->class_count("BCS_ChobiCommand_TiltBoard"), 1);
            DG_CHECK_EQ(ev->command_count("BCS_ChobiCommand_TiltBoard_0"), 0);
            DG_CHECK_EQ(ev->class_count("BCS_ChobiCommand_ShowOverkillBonus"), 0);
        }
    }
}

// fix12 helper agent-33: a missing, faulted or unfinished script must fire
// OnAborted (never OnCompleted) and must not be recorded as completed, so the
// BustPlayer T23 RunScriptAsync(CS_EVENT_020_00) OnCompleted/OnAborted gate
// does not advance GameOver on a failed script.
DG_TEST(fix12_story_runner_faulted_script_uses_on_aborted) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    {
        StoryScriptRunner runner(library);
        int completed = 0;
        int aborted = 0;
        ScriptRequest missing;
        missing.script_id = "CS_Does_Not_Exist";
        missing.async = true;
        runner.run_script(missing, [&completed] { ++completed; },
                          [&aborted] { ++aborted; });
        DG_CHECK_EQ(completed, 0);
        DG_CHECK_EQ(aborted, 1);
        DG_CHECK_EQ(runner.completed().size(), static_cast<std::size_t>(0));
        DG_CHECK_EQ(runner.aborted().size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(runner.aborted()[0], std::string("CS_Does_Not_Exist"));
        const ScriptExecution* exec = runner.last_execution("CS_Does_Not_Exist");
        DG_CHECK(exec != nullptr && !exec->found && exec->faulted);

        // A synchronous fault follows the same OnAborted path.
        missing.async = false;
        runner.run_script(missing, [&completed] { ++completed; },
                          [&aborted] { ++aborted; });
        DG_CHECK_EQ(completed, 0);
        DG_CHECK_EQ(aborted, 2);
        DG_CHECK_EQ(runner.completed().size(), static_cast<std::size_t>(0));
        DG_CHECK_EQ(runner.aborted().size(), static_cast<std::size_t>(2));

        // Without a separate abort handler the completion callback still runs
        // (the caller's only signal that the run terminated), but the script
        // is still classified aborted, never completed.
        missing.async = true;
        int fallback = 0;
        runner.run_script(missing, [&fallback] { ++fallback; }, {});
        DG_CHECK_EQ(fallback, 1);
        DG_CHECK_EQ(completed, 0);
        DG_CHECK_EQ(aborted, 2);
        DG_CHECK_EQ(runner.completed().size(), static_cast<std::size_t>(0));
        DG_CHECK_EQ(runner.aborted().size(), static_cast<std::size_t>(3));
    }
    {
        // Deferred mode keeps a successfully executed script pending until
        // pump(); a missing script goes straight to OnAborted.
        StoryScriptRunner::Options options;
        options.defer_async_callbacks = true;
        StoryScriptRunner runner(library, options);
        int completed = 0;
        int aborted = 0;
        ScriptRequest ok;
        ok.script_id = "CS_Battle_GameOver";
        ok.async = true;
        runner.run_script(ok, [&completed] { ++completed; },
                          [&aborted] { ++aborted; });
        DG_CHECK_EQ(completed, 0);
        DG_CHECK_EQ(aborted, 0);
        DG_CHECK(runner.has_pending());
        DG_CHECK_EQ(runner.pending_count(), static_cast<std::size_t>(1));

        ScriptRequest missing;
        missing.script_id = "CS_Missing_Deferred";
        missing.async = true;
        runner.run_script(missing, [&completed] { ++completed; },
                          [&aborted] { ++aborted; });
        DG_CHECK_EQ(completed, 0);
        DG_CHECK_EQ(aborted, 1);
        DG_CHECK_EQ(runner.aborted().size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(runner.pending_count(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(runner.completed().size(), static_cast<std::size_t>(0));

        runner.pump();
        DG_CHECK_EQ(completed, 1);
        DG_CHECK_EQ(aborted, 1);
        DG_CHECK(!runner.has_pending());
        DG_CHECK_EQ(runner.completed().size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(runner.aborted().size(), static_cast<std::size_t>(1));
    }
    {
        // abort_pending() reports the still-pending script through OnAborted
        // (fallback to done when no abort callback was supplied).
        StoryScriptRunner::Options options;
        options.defer_async_callbacks = true;
        StoryScriptRunner runner(library, options);
        int completed = 0;
        int aborted = 0;
        ScriptRequest ok;
        ok.script_id = "CS_Battle_GameOver";
        ok.async = true;
        runner.run_script(ok, [&completed] { ++completed; },
                          [&aborted] { ++aborted; });
        runner.abort_pending();
        DG_CHECK_EQ(completed, 0);
        DG_CHECK_EQ(aborted, 1);
        DG_CHECK(!runner.has_pending());
        DG_CHECK_EQ(runner.aborted().size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(runner.completed().size(), static_cast<std::size_t>(0));
    }
}

DG_TEST(fix12_story_runner_unfinished_script_aborts_t23) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    // A script whose step budget is exhausted never reaches VmStatus::Finished:
    // it must take the OnAborted continuation (never OnCompleted), and the
    // BustPlayer T23 RunScriptAsync(CS_EVENT_020_00) gate must still advance
    // to GameOver through the original OnAborted_8DE path.
    StoryScriptRunner::Options options;
    options.max_steps = 1;
    auto runner = std::make_shared<StoryScriptRunner>(library, options);
    SessionRig rig(runner);
    rig.progress->set_lp(0);
    rig.session.enter_state(rig.machine, StateIndex::BustPlayer);
    rig.step();

    const ScriptExecution* ev = runner->last_execution("CS_EVENT_020_00");
    DG_CHECK(ev != nullptr);
    if (ev != nullptr) {
        DG_CHECK(ev->found);
        DG_CHECK(!ev->finished);
    }
    DG_CHECK(trace_has(rig.ctx(), "script", "BustPlayer", "CS_EVENT_020_00 async"));
    DG_CHECK(trace_has(rig.ctx(), "script_aborted", "BustPlayer", "CS_EVENT_020_00"));
    DG_CHECK(!trace_has(rig.ctx(), "script_completed", "BustPlayer", "CS_EVENT_020_00"));
    DG_CHECK_EQ(runner->completed().size(), static_cast<std::size_t>(0));
    // CS_EVENT_020_00 is aborted first; entering GameOver in the same tick
    // may also abort CS_Battle_GameOver under the 1-step test budget.
    DG_CHECK(runner->aborted().size() >= static_cast<std::size_t>(1));
    if (!runner->aborted().empty()) {
        DG_CHECK_EQ(runner->aborted()[0], std::string("CS_EVENT_020_00"));
    }
    DG_CHECK(has_transition(rig.ctx(), "T23"));
    DG_CHECK_EQ(rig.ctx().running_scripts, 0);

    if (std::string(rig.machine.top_name()) != "GameOver") {
        rig.step();
    }
    DG_CHECK_EQ(std::string(rig.machine.top_name()), std::string("GameOver"));
    DG_CHECK_EQ(transition_count(rig.ctx(), "T23"), 1);
}

DG_TEST(fix12_f7_ending_flow_decoded_script_effects_applied_once) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    auto runner = std::make_shared<StoryScriptRunner>(library);
    SessionRig rig(runner);
    rig.enter_ending_state(1);
    rig.step();
    const SessionContext& ctx = rig.ctx();

    // Ending_01 stays the active state; CS_Battle_GameOver runs sync once.
    DG_CHECK_EQ(std::string(rig.machine.top_name()), std::string("Ending_01"));
    DG_CHECK_EQ(runner->calls().size(), static_cast<std::size_t>(1));
    if (!runner->calls().empty()) {
        DG_CHECK_EQ(runner->calls().back().script, std::string("CS_Battle_GameOver"));
        DG_CHECK(!runner->calls().back().async);
    }
    const ScriptExecution* execution = runner->last_execution("CS_Battle_GameOver");
    DG_CHECK(execution != nullptr);
    if (execution != nullptr) {
        DG_CHECK(execution->finished);
        DG_CHECK(!execution->faulted);
        DG_CHECK_EQ(execution->event_count("achieve_ending"), 1);
        DG_CHECK_EQ(execution->event_count("show_ending"), 1);
        DG_CHECK_EQ(execution->event_count("hide_ending"), 1);
        DG_CHECK_EQ(execution->event_count("fade_in"), 1);
    }

    // Decoded execution effects reached the session services end-to-end:
    // AchieveEnding(1) (deduped with the explicit WB_Ending_Kari call),
    // ShowEnding (WB_Ending + Heading/Name text keys + Voice key audio),
    // FadeIn(0.5), SetBGMVolume(0.3), then after Wait(2.0) + WaitNext
    // HideEnding (WB_Ending) on the state-machine clock, plus the direct
    // WB_GameOver widget.
    DG_CHECK_EQ(rig.progress->achieved_endings().size(), static_cast<std::size_t>(1));
    if (!rig.progress->achieved_endings().empty()) {
        DG_CHECK_EQ(rig.progress->achieved_endings()[0], 1);
    }
    auto presentation_count = [](const MemoryPresentationService& service,
                                 std::string_view kind,
                                 std::string_view detail) {
        int count = 0;
        for (const MemoryPresentationService::Event& event : service.events()) {
            if (event.kind == kind && event.detail == detail) {
                ++count;
            }
        }
        return count;
    };
    auto presentation_index = [](const MemoryPresentationService& service,
                                 std::string_view kind,
                                 std::string_view detail) -> int {
        const auto& events = service.events();
        for (std::size_t i = 0; i < events.size(); ++i) {
            if (events[i].kind == kind && events[i].detail == detail) {
                return static_cast<int>(i);
            }
        }
        return -1;
    };
    DG_CHECK(rig.presentation->has("show_widget", "WB_Ending_Kari"));
    DG_CHECK(rig.presentation->has("show_widget", "WB_Ending"));
    DG_CHECK(rig.presentation->has("set_text", "WB_Ending.Heading=END_HEADING_BAD"));
    DG_CHECK(rig.presentation->has("set_text", "WB_Ending.Name=END_000"));
    DG_CHECK(rig.presentation->has("audio", "END_000_VOICE"));
    DG_CHECK(rig.presentation->has("bgm_volume", "0.30"));
    DG_CHECK(rig.presentation->has("camera_fade", "0.50"));
    DG_CHECK(rig.presentation->has("show_widget", "WB_GameOver"));
    DG_CHECK(rig.presentation->has("hide_widget", "WB_Ending_Kari"));
    DG_CHECK_EQ(presentation_count(*rig.presentation, "show_widget", "WB_Ending"), 1);
    // HideEnding is behind Wait(2.0) + WaitNext: not fired on the entry tick.
    DG_CHECK_EQ(presentation_count(*rig.presentation, "hide_widget", "WB_Ending"), 0);
    DG_CHECK_EQ(presentation_count(*rig.presentation, "audio", "END_000_VOICE"), 1);
    DG_CHECK_EQ(presentation_count(*rig.presentation, "camera_fade", "0.50"), 1);
    DG_CHECK_EQ(presentation_count(*rig.presentation, "bgm_volume", "0.30"), 1);
    DG_CHECK_EQ(presentation_count(*rig.presentation, "show_widget", "WB_GameOver"), 1);
    const int show_ending_index =
        presentation_index(*rig.presentation, "show_widget", "WB_Ending");
    const int fade_index =
        presentation_index(*rig.presentation, "camera_fade", "0.50");
    const int bgm_index =
        presentation_index(*rig.presentation, "bgm_volume", "0.30");
    DG_CHECK(show_ending_index >= 0);
    DG_CHECK(show_ending_index < fade_index);
    DG_CHECK(fade_index < bgm_index);

    // No GameOver state transition / second execution on later ticks or pump:
    // the execution replay cursor must not re-apply immediate effects.
    DG_CHECK(!has_transition(ctx, "T28"));
    DG_CHECK(!trace_has(ctx, "transition", "Ending_01", "to=GameOver"));
    rig.step(119); // 120 ticks total = 2.00 s: Wait(2.0) done, WaitNext pending.
    DG_CHECK_EQ(presentation_count(*rig.presentation, "hide_widget", "WB_Ending"), 0);
    DG_CHECK_EQ(runner->calls().size(), static_cast<std::size_t>(1));
    rig.step(7); // 127 ticks total = 2.1167 s: Wait(2.0) + WaitNext step 0.1 s.
    DG_CHECK_EQ(presentation_count(*rig.presentation, "hide_widget", "WB_Ending"), 1);
    const int hide_ending_index =
        presentation_index(*rig.presentation, "hide_widget", "WB_Ending");
    DG_CHECK(show_ending_index < hide_ending_index);
    DG_CHECK_EQ(std::string(rig.machine.top_name()), std::string("Ending_01"));
    DG_CHECK_EQ(runner->executions().size(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(rig.progress->achieved_endings().size(), static_cast<std::size_t>(1));
    rig.session.pump(rig.machine);
    rig.step(5);
    DG_CHECK_EQ(presentation_count(*rig.presentation, "show_widget", "WB_Ending"), 1);
    DG_CHECK_EQ(presentation_count(*rig.presentation, "hide_widget", "WB_Ending"), 1);
    DG_CHECK_EQ(presentation_count(*rig.presentation, "audio", "END_000_VOICE"), 1);
    DG_CHECK_EQ(presentation_count(*rig.presentation, "camera_fade", "0.50"), 1);
    DG_CHECK_EQ(presentation_count(*rig.presentation, "bgm_volume", "0.30"), 1);
    DG_CHECK_EQ(presentation_count(*rig.presentation, "show_widget", "WB_GameOver"), 1);
}

DG_TEST(fix12_f7_ending_02_story_runner_matches_memory_runner) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    auto runner = std::make_shared<StoryScriptRunner>(library);
    SessionRig rig(runner);
    rig.enter_ending_state(2);
    rig.step();
    const SessionContext& ctx = rig.ctx();

    DG_CHECK_EQ(std::string(rig.machine.top_name()), std::string("Ending_02"));
    DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
    // The inherited-family sync CS_Battle_GameOver call is recorded once...
    DG_CHECK_EQ(runner->calls().size(), static_cast<std::size_t>(1));
    if (!runner->calls().empty()) {
        DG_CHECK_EQ(runner->calls().back().script, std::string("CS_Battle_GameOver"));
        DG_CHECK(!runner->calls().back().async);
    }
    const ScriptExecution* execution = runner->last_execution("CS_Battle_GameOver");
    DG_CHECK(execution != nullptr);
    if (execution != nullptr) {
        DG_CHECK(execution->finished);
        DG_CHECK(!execution->faulted);
        DG_CHECK_EQ(execution->event_count("achieve_ending"), 1);
        DG_CHECK_EQ(execution->event_count("show_ending"), 1);
        DG_CHECK_EQ(execution->event_count("hide_ending"), 1);
        DG_CHECK_EQ(execution->event_count("set_bgm_volume"), 1);
    }

    // ... but its decoded Ending_01 effects (achieve_ending(1), END_HEADING_BAD
    // WB_Ending overlay/voice, FadeIn(0.5), SetBGMVolume(0.3), HideEnding) are
    // not applied to Ending_02 (CDO-only, Q2). StoryScriptRunner matches
    // MemoryScriptRunner: achieved=[2], no defeat-ending overlay/voice.
    DG_CHECK_EQ(rig.progress->achieved_endings().size(), static_cast<std::size_t>(1));
    if (!rig.progress->achieved_endings().empty()) {
        DG_CHECK_EQ(rig.progress->achieved_endings()[0], 2);
    }
    DG_CHECK(trace_has(ctx, "achieve_ending", "Ending_02", "ending_id=2"));
    auto presentation_count = [](const MemoryPresentationService& service,
                                 std::string_view kind,
                                 std::string_view detail) {
        int count = 0;
        for (const MemoryPresentationService::Event& event : service.events()) {
            if (event.kind == kind && event.detail == detail) {
                ++count;
            }
        }
        return count;
    };
    DG_CHECK(rig.presentation->has("show_widget", "WB_Ending_Kari"));
    DG_CHECK(rig.presentation->has("set_text", "WB_Ending_Kari.EndingID=2"));
    DG_CHECK(rig.presentation->has("set_text", "WB_Ending_Kari.Message=Ending ID 2"));
    DG_CHECK(rig.presentation->has("set_text",
                                   "WB_Ending_Kari.TextBlock_EndingID=Ending ID 2"));
    DG_CHECK(rig.presentation->has("show_widget", "WB_GameOver"));
    DG_CHECK(rig.presentation->has("hide_widget", "WB_Ending_Kari"));
    // Exact matches: has() is substring-based and "WB_Ending" also matches
    // "WB_Ending_Kari", so count the full detail strings instead.
    DG_CHECK_EQ(presentation_count(*rig.presentation, "show_widget", "WB_Ending"), 0);
    DG_CHECK_EQ(presentation_count(*rig.presentation, "hide_widget", "WB_Ending"), 0);
    DG_CHECK(!rig.presentation->has("set_text", "WB_Ending.Heading=END_HEADING_BAD"));
    DG_CHECK(!rig.presentation->has("set_text", "WB_Ending.Name=END_000"));
    DG_CHECK(!rig.presentation->has("audio", "END_000_VOICE"));
    DG_CHECK(!rig.presentation->has("camera_fade", "0.50"));
    DG_CHECK(!rig.presentation->has("bgm_volume", "0.30"));

    // No deferred Ending_01 effect leaks in on later ticks or pump.
    rig.step(130);
    rig.session.pump(rig.machine);
    DG_CHECK_EQ(std::string(rig.machine.top_name()), std::string("Ending_02"));
    DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(runner->executions().size(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(rig.progress->achieved_endings().size(), static_cast<std::size_t>(1));
    if (!rig.progress->achieved_endings().empty()) {
        DG_CHECK_EQ(rig.progress->achieved_endings()[0], 2);
    }
    DG_CHECK_EQ(presentation_count(*rig.presentation, "show_widget", "WB_Ending"), 0);
    DG_CHECK_EQ(presentation_count(*rig.presentation, "hide_widget", "WB_Ending"), 0);
    DG_CHECK(!rig.presentation->has("audio", "END_000_VOICE"));
    DG_CHECK(!rig.presentation->has("camera_fade", "0.50"));
    DG_CHECK(!rig.presentation->has("bgm_volume", "0.30"));
}

DG_TEST(fix12_f7_gameover_state_decoded_ending_effects_use_clock) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    auto runner = std::make_shared<StoryScriptRunner>(library);
    SessionRig rig(runner);
    rig.session.enter_state(rig.machine, StateIndex::GameOver);
    rig.step();

    DG_CHECK_EQ(std::string(rig.machine.top_name()), std::string("GameOver"));
    DG_CHECK_EQ(runner->calls().size(), static_cast<std::size_t>(1));
    if (!runner->calls().empty()) {
        DG_CHECK_EQ(runner->calls().back().script, std::string("CS_Battle_GameOver"));
        DG_CHECK(runner->calls().back().async);
    }
    DG_CHECK_EQ(rig.progress->achieved_endings().size(), static_cast<std::size_t>(1));
    if (!rig.progress->achieved_endings().empty()) {
        DG_CHECK_EQ(rig.progress->achieved_endings()[0], 1);
    }
    auto presentation_count = [](const MemoryPresentationService& service,
                                 std::string_view kind,
                                 std::string_view detail) {
        int count = 0;
        for (const MemoryPresentationService::Event& event : service.events()) {
            if (event.kind == kind && event.detail == detail) {
                ++count;
            }
        }
        return count;
    };
    // Immediate decoded effects at GameOver entry: ShowEnding + FadeIn(0.5) +
    // SetBGMVolume(0.3) + WB_GameOver completion block. HideEnding is behind
    // Wait(2.0) + WaitNext and must not fire on the same tick.
    DG_CHECK(rig.presentation->has("show_widget", "WB_Ending"));
    DG_CHECK(rig.presentation->has("set_text", "WB_Ending.Heading=END_HEADING_BAD"));
    DG_CHECK(rig.presentation->has("set_text", "WB_Ending.Name=END_000"));
    DG_CHECK(rig.presentation->has("audio", "END_000_VOICE"));
    DG_CHECK(rig.presentation->has("camera_fade", "0.50"));
    DG_CHECK(rig.presentation->has("bgm_volume", "0.30"));
    DG_CHECK(rig.presentation->has("show_widget", "WB_GameOver"));
    DG_CHECK_EQ(presentation_count(*rig.presentation, "show_widget", "WB_Ending"), 1);
    DG_CHECK_EQ(presentation_count(*rig.presentation, "hide_widget", "WB_Ending"), 0);
    DG_CHECK_EQ(presentation_count(*rig.presentation, "camera_fade", "0.50"), 1);
    DG_CHECK_EQ(presentation_count(*rig.presentation, "bgm_volume", "0.30"), 1);

    rig.step(119); // 120 ticks total = 2.0 s: Wait(2.0) done, WaitNext pending.
    DG_CHECK_EQ(std::string(rig.machine.top_name()), std::string("GameOver"));
    DG_CHECK_EQ(presentation_count(*rig.presentation, "hide_widget", "WB_Ending"), 0);
    rig.step(7); // 127 ticks total = 2.1167 s.
    DG_CHECK_EQ(presentation_count(*rig.presentation, "hide_widget", "WB_Ending"), 1);
    DG_CHECK_EQ(presentation_count(*rig.presentation, "show_widget", "WB_Ending"), 1);
    DG_CHECK_EQ(presentation_count(*rig.presentation, "audio", "END_000_VOICE"), 1);
    DG_CHECK_EQ(presentation_count(*rig.presentation, "camera_fade", "0.50"), 1);
    DG_CHECK_EQ(presentation_count(*rig.presentation, "bgm_volume", "0.30"), 1);
    DG_CHECK_EQ(runner->executions().size(), static_cast<std::size_t>(1));
    DG_CHECK_EQ(rig.progress->achieved_endings().size(), static_cast<std::size_t>(1));
}

// fix12d helper agent-50: WB_GameOver On Retry/On Title navigation unloads the
// ending level (OpenLevelBySoftObjectPtr LV_Sandbox_MainGame / Boot) and
// destroys WB_Ending/WB_GameOver. The decoded CS_Battle_GameOver HideEnding is
// queued behind Wait(2.0)+WaitNext (~2.1167 s on the state-machine clock); it
// must be dropped by the navigation instead of firing later in the next run
// that reuses the same MainGameSession/SessionContext.
DG_TEST(fix12d_f7_retry_title_clears_pending_ending_effects) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    auto presentation_count = [](const MemoryPresentationService& service,
                                 std::string_view kind,
                                 std::string_view detail) {
        int count = 0;
        for (const MemoryPresentationService::Event& event : service.events()) {
            if (event.kind == kind && event.detail == detail) {
                ++count;
            }
        }
        return count;
    };
    struct Case {
        const char* name;
        int ending_id;
        dg::core::EventType nav;
        bool retry;
    };
    const Case cases[] = {
        {"Ending_01 Retry", 1, session_events::kGameOverRetry, true},
        {"Ending_01 Title", 1, session_events::kGameOverTitle, false},
        {"Ending_02 Retry", 2, session_events::kGameOverRetry, true},
        {"GameOver Retry", -1, session_events::kGameOverRetry, true},
        {"GameOver Title", -1, session_events::kGameOverTitle, false},
    };
    for (const Case& c : cases) {
        auto runner = std::make_shared<StoryScriptRunner>(library);
        SessionRig rig(runner);
        rig.progress->set_lp(1);
        if (c.ending_id >= 0) {
            rig.enter_ending_state(c.ending_id);
        } else {
            rig.session.enter_state(rig.machine, StateIndex::GameOver);
        }
        rig.step();
        // Showing WB_Ending + the pending decoded HideEnding exist only for
        // Ending_01 and GameOverState (Ending_02 suppresses Ending_01's
        // decoded commands; see fix12_f7_ending_02_story_runner_matches_memory_runner).
        const int shown_ending =
            presentation_count(*rig.presentation, "show_widget", "WB_Ending");
        DG_CHECK_EQ(shown_ending, c.ending_id == 2 ? 0 : 1);
        DG_CHECK_EQ(presentation_count(*rig.presentation, "hide_widget", "WB_Ending"), 0);
        rig.push(c.nav);
        rig.step();
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(0));
        DG_CHECK(rig.ctx().level_exited);
        DG_CHECK_EQ(rig.progress->reset_count(), c.retry ? 1 : 0);
        // Retry's recovered ResetProgressForNewGame rebuild applies DT row 1
        // LP=0 (ApplyLevelRow 0x144e05e50; fix12/par03); 3 was the old host
        // initial_lp placeholder.  Helper a49 merge-preview fix.
        DG_CHECK_EQ(rig.progress->get_lp(), c.retry ? 0 : 1);
        // Next run reuses the same MainGameSession/SessionContext after the
        // navigation request; no stale HideEnding may fire in the new run.
        rig.session.enter_state(rig.machine, StateIndex::Start);
        rig.step(140);
        DG_CHECK_EQ(presentation_count(*rig.presentation, "hide_widget", "WB_Ending"), 0);
        DG_CHECK_EQ(presentation_count(*rig.presentation, "show_widget", "WB_Ending"),
                    shown_ending);
        DG_CHECK(rig.machine.depth() >= static_cast<std::size_t>(1));
    }
    {
        // After Retry clears the old timeline, a later ending still schedules
        // and executes its own HideEnding on the state-machine clock.
        auto runner = std::make_shared<StoryScriptRunner>(library);
        SessionRig rig(runner);
        rig.progress->set_lp(1);
        rig.enter_ending_state(1);
        rig.step();
        rig.push(session_events::kGameOverRetry);
        rig.step();
        DG_CHECK_EQ(rig.machine.depth(), static_cast<std::size_t>(0));
        rig.session.enter_state(rig.machine, StateIndex::Start);
        rig.step(140);
        DG_CHECK_EQ(presentation_count(*rig.presentation, "hide_widget", "WB_Ending"), 0);
        rig.enter_ending_state(1);
        rig.step();
        DG_CHECK_EQ(presentation_count(*rig.presentation, "show_widget", "WB_Ending"), 2);
        DG_CHECK_EQ(presentation_count(*rig.presentation, "hide_widget", "WB_Ending"), 0);
        rig.step(130);
        DG_CHECK_EQ(presentation_count(*rig.presentation, "hide_widget", "WB_Ending"), 1);
    }
}

DG_TEST(fix12_run_script_body_hook_failure_and_bundle_success) {
    // fix12 helper agent-34: on_executed (decoded result-script commands)
    // executes inside the script before script_completed on success, and is
    // never invoked for a missing/faulted script routed to OnFailed.
    auto trace_pos = [](const SessionContext& ctx, std::string_view action,
                        std::string_view detail) {
        for (std::size_t i = 0; i < ctx.trace.size(); ++i) {
            if (ctx.trace[i].action == action && ctx.trace[i].detail == detail) {
                return static_cast<int>(i);
            }
        }
        return -1;
    };
    {
        auto runner = std::make_shared<StoryScriptRunner>(
            std::make_shared<const story::ScriptLibrary>());
        SessionRig rig(runner);
        SessionContext& ctx = rig.ctx();
        std::vector<std::string> order;
        ctx.run_script(
            "CS_Missing_Script", true,
            [&order]() { order.push_back("completed_cb"); },
            ScriptRunArgs{},
            [&order]() { order.push_back("aborted_cb"); },
            [&order]() { order.push_back("failed_cb"); },
            [&order, &ctx]() {
                order.push_back("body");
                ctx.record_active("script_command", ctx.current_tick,
                                  "BodyShouldNotRun");
            });
        DG_CHECK_EQ(order.size(), static_cast<std::size_t>(1));
        DG_CHECK_EQ(order[0], std::string("failed_cb"));
        DG_CHECK(trace_has(ctx, "script_failed", "MapEntry", "CS_Missing_Script"));
        DG_CHECK(!trace_has(ctx, "script_completed", "MapEntry", "CS_Missing_Script"));
        DG_CHECK(!trace_has(ctx, "script_aborted", "MapEntry", "CS_Missing_Script"));
        DG_CHECK(!trace_has(ctx, "script_command", "MapEntry", "BodyShouldNotRun"));
        DG_CHECK_EQ(ctx.running_scripts, 0);
    }
    {
        const auto library = bundle_library();
        DG_CHECK(library != nullptr);
        if (library == nullptr) {
            return;
        }
        auto runner = std::make_shared<StoryScriptRunner>(library);
        SessionRig rig(runner);
        SessionContext& ctx = rig.ctx();
        std::vector<std::string> order;
        ctx.run_script(
            "CS_Battle_Draw", true,
            [&order, &ctx]() {
                order.push_back("completed_cb");
                DG_CHECK(trace_has(ctx, "script_completed", "MapEntry", "CS_Battle_Draw"));
            },
            ScriptRunArgs{},
            [&order]() { order.push_back("aborted_cb"); },
            {},
            [&order, &ctx]() {
                order.push_back("body");
                ctx.record_active("script_command", ctx.current_tick,
                                  "BundleBodyCommand");
            });
        DG_CHECK_EQ(order.size(), static_cast<std::size_t>(2));
        if (order.size() == static_cast<std::size_t>(2)) {
            DG_CHECK_EQ(order[0], std::string("body"));
            DG_CHECK_EQ(order[1], std::string("completed_cb"));
        }
        const int script_pos =
            trace_pos(ctx, "script", "CS_Battle_Draw async");
        const int cmd_pos =
            trace_pos(ctx, "script_command", "BundleBodyCommand");
        const int completed_pos =
            trace_pos(ctx, "script_completed", "CS_Battle_Draw");
        DG_CHECK(script_pos >= 0 && script_pos < cmd_pos);
        DG_CHECK(cmd_pos >= 0 && cmd_pos < completed_pos);
        DG_CHECK_EQ(runner->executions().size(), static_cast<std::size_t>(1));
    }
}
