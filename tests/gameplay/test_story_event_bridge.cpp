// fix12 R2-3: decoded EventScript event bridge tests.
//
// StoryScriptRunner executes the decoded EventScripts from
// analysis/gameplay/story_bundle.json and records the emitted OutputEvents on
// every ScriptExecution. route_script_events() replays those recorded events
// through EventRouter so the concrete services bound by
// bind_runtime_services() (RuntimeDialogueService, RuntimeAudioService,
// RuntimePresentationService, RuntimeGameplayService, RuntimeSaveService)
// apply them to the shared RuntimeState.
#include <algorithm>
#include <cmath>
#include <cstddef>
#include <cstdio>
#include <memory>
#include <string>
#include <vector>

#include "dg/event_runtime/condition_providers.hpp"
#include "dg/event_runtime/event_router.hpp"
#include "dg/story/script.hpp"
#include "gameplay/main_game_session.h"
#include "gameplay/search_collection.h"
#include "gameplay/story_event_bridge.h"
#include "gameplay/story_script_runner.h"
#include "gameplay_test_runner.h"
#include "test_harness.h"

namespace er = dg::event_runtime;
namespace story = dg::story;
namespace gsearch = dg::gameplay::search;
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

bool contains(const std::vector<std::string>& values,
              const std::string& expected) {
    return std::find(values.begin(), values.end(), expected) != values.end();
}

bool contains_int(const std::vector<int>& values, int expected) {
    return std::find(values.begin(), values.end(), expected) != values.end();
}

}  // namespace

// CS_Battle_GameOver decoded command sequence (analysis/gameplay/
// event_scripts_decoded.json + BCS_ChobiCommand_*): AchieveEnding(1) ->
// ShowEnding(END_HEADING_BAD / END_000 / END_000_VOICE / T_ENDING_000,
// FadeSeconds=0.3) -> FadeIn(0.5) -> SetBGMVolume(Volume=0.3, Duration=0.3)
// -> Wait(2.0) -> WaitNext -> HideEnding(FadeSeconds=0.3,
// KeepBackSeconds=0.2). Every routed event must reach its real runtime
// service and update RuntimeState.
DG_TEST(fix12_bridge_routes_gameover_ending_events_to_runtime_state) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    StoryScriptRunner runner(library);
    runner.run_script("CS_Battle_GameOver", false, [] {});
    const ScriptExecution* execution = runner.last_execution("CS_Battle_GameOver");
    DG_CHECK(execution != nullptr);
    if (execution == nullptr) {
        return;
    }
    DG_CHECK(execution->finished);
    DG_CHECK(!execution->faulted);
    DG_CHECK_EQ(execution->events.size(), static_cast<std::size_t>(9));

    const gsearch::Catalog& catalog = gsearch::default_catalog();
    er::RuntimeState state = er::make_runtime_state(&catalog);
    er::EventRouter router;
    router.bind_runtime_services(state, &catalog);
    StoryEventRouteSummary summary = route_script_events(*execution, router);

    DG_CHECK_EQ(summary.executions, 1);
    DG_CHECK_EQ(summary.events_dispatched, 9);
    DG_CHECK_EQ(summary.lifecycle_events, 2);  // script_started/finished
    DG_CHECK_EQ(summary.control_events, 1);    // CBS_Command_Wait (kind wait)
    DG_CHECK_EQ(summary.typed_command_events, 6);
    DG_CHECK_EQ(summary.routed_events, 6);
    DG_CHECK_EQ(summary.unrouted_events, 0);
    DG_CHECK_EQ(summary.count_kind("achieve_ending"), 1);
    DG_CHECK_EQ(summary.count_kind("show_ending"), 1);
    DG_CHECK_EQ(summary.count_kind("hide_ending"), 1);
    DG_CHECK_EQ(summary.count_kind("fade_in"), 1);
    DG_CHECK_EQ(summary.count_kind("set_bgm_volume"), 1);
    DG_CHECK_EQ(summary.count_kind("wait_next"), 1);
    DG_CHECK_EQ(summary.count_kind("wait"), 1);

    // RuntimeSaveService: AchieveEnding(1).
    DG_CHECK(contains(state.profile.achieved_ending_ids, "1"));
    DG_CHECK(contains(state.profile.ending_ids_reached_this_run, "1"));
    DG_CHECK(contains_int(state.search.endings_achieved, 1));

    // RuntimePresentationService: ShowEnding -> FadeIn -> HideEnding.
    DG_CHECK_EQ(state.presentation.ending_shows, 1);
    DG_CHECK_EQ(state.presentation.ending_hides, 1);
    DG_CHECK(!state.presentation.ending_visible);
    DG_CHECK_EQ(state.presentation.ending_heading_key,
                std::string("END_HEADING_BAD"));
    DG_CHECK_EQ(state.presentation.ending_name_key, std::string("END_000"));
    DG_CHECK_EQ(state.presentation.ending_voice_key,
                std::string("END_000_VOICE"));
    DG_CHECK_EQ(state.presentation.ending_image_path,
                std::string("/Game/Bacchus/Art/UI/Ending/Thumbnail/"
                            "T_ENDING_000.T_ENDING_000"));
    // fix12 helper agent-49 round 4: ShowEnding FadeSeconds (0.3) stays in
    // ending_fade_seconds; HideEnding's decoded FadeSeconds (0.3) is stored
    // separately in ending_hide_fade_seconds and never overwrites the show fade.
    DG_CHECK_NEAR(state.presentation.ending_fade_seconds, 0.3, 1e-6);
    DG_CHECK_NEAR(state.presentation.ending_hide_fade_seconds, 0.3, 1e-6);
    DG_CHECK_NEAR(state.presentation.ending_keep_back_seconds, 0.2, 1e-6);
    DG_CHECK_EQ(state.presentation.fade_ins, 1);
    DG_CHECK(!state.presentation.faded_out);
    DG_CHECK_NEAR(state.presentation.last_fade_seconds, 0.5, 1e-6);

    // RuntimeAudioService: SetBGMVolume(Volume=0.3, Duration=0.3).
    DG_CHECK(state.audio.has_bgm_volume);
    DG_CHECK_NEAR(state.audio.bgm_volume, 0.3, 1e-6);
    DG_CHECK_EQ(state.audio.bgm_volume_sets, 1);
    DG_CHECK_EQ(state.audio.bgm_plays, 0);
    DG_CHECK_EQ(state.audio.se_plays, 0);

    // RuntimeDialogueService: WaitNext (no duration) is routed, not dropped.
    DG_CHECK_EQ(state.dialogue.wait_events, 1);
    DG_CHECK_EQ(state.dialogue.last_wait_kind, std::string("wait_next"));
    DG_CHECK_EQ(state.dialogue.dialogue_lines, 0);

    // Router stats reflect the same dispatch (no unrouted typed events).
    const er::RouterStats& stats = router.stats();
    DG_CHECK_EQ(stats.total_events, 9);
    DG_CHECK_EQ(stats.routed_events, 6);
    DG_CHECK_EQ(stats.unrouted_events, 0);
    DG_CHECK_EQ(stats.by_category.at("save"), 1);
    DG_CHECK_EQ(stats.by_category.at("ui"), 2);
    DG_CHECK_EQ(stats.by_category.at("fade"), 1);
    DG_CHECK_EQ(stats.by_category.at("audio"), 1);
    DG_CHECK_EQ(stats.by_category.at("wait"), 1);
    DG_CHECK(router.runtime_presentation() != nullptr);
    DG_CHECK_EQ(router.runtime_presentation()->count_kind("show_ending"), 1);
    DG_CHECK_EQ(router.runtime_presentation()->count_kind("hide_ending"), 1);
    DG_CHECK(router.runtime_audio() != nullptr);
    DG_CHECK_EQ(router.runtime_audio()->count_kind("set_bgm_volume"), 1);
    DG_CHECK(router.runtime_dialogue() != nullptr);
    DG_CHECK_EQ(router.runtime_dialogue()->count_kind("wait_next"), 1);
}

// CS_Battle_Lose (default RemainLife path through the runner) exercises
// gameplay/glass/audio/fade/dialogue/search routing into RuntimeState.
DG_TEST(fix12_bridge_routes_battle_lose_to_runtime_services) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    StoryScriptRunner runner(library);
    runner.run_script("CS_Battle_Lose", false, [] {});
    const ScriptExecution* execution = runner.last_execution("CS_Battle_Lose");
    DG_CHECK(execution != nullptr);
    if (execution == nullptr) {
        return;
    }
    DG_CHECK(execution->finished);
    DG_CHECK(!execution->faulted);

    const gsearch::Catalog& catalog = gsearch::default_catalog();
    er::RuntimeState state = er::make_runtime_state(&catalog);
    er::EventRouter router;
    er::RuntimeGameplayService& gameplay =
        router.bind_runtime_services(state, &catalog);
    const StoryEventRouteSummary summary =
        route_script_events(*execution, router);

    DG_CHECK_EQ(summary.executions, 1);
    DG_CHECK_EQ(summary.events_dispatched,
                static_cast<int>(execution->events.size()));
    DG_CHECK_EQ(summary.lifecycle_events, 2);
    DG_CHECK_EQ(summary.unrouted_events, 0);
    DG_CHECK_EQ(summary.routed_events, summary.typed_command_events);

    // Glass/gameplay/flow routed to RuntimeGameplayService.
    DG_CHECK(summary.count_kind("remove_all_glasses") >= 1);
    DG_CHECK_EQ(gameplay.count_kind("remove_all_glasses"), 1);
    DG_CHECK(summary.count_kind("set_drunk_effect_level") >= 1);
    DG_CHECK(summary.count_kind("start_search_mode") >= 1);
    DG_CHECK_EQ(gameplay.count_kind("start_search_mode"), 1);
    DG_CHECK(state.search.search_active);
    DG_CHECK(state.profile.search.in_progress);

    // Audio: PlaySE before the switch + SetBGMVolume(Volume=0.0).
    DG_CHECK(summary.count_kind("play_se") >= 1);
    DG_CHECK_EQ(state.audio.se_plays, summary.count_kind("play_se"));
    DG_CHECK_EQ(state.audio.last_se,
                std::string("/Game/Bacchus/Audio/SE/Blackout.Blackout"));
    DG_CHECK(summary.count_kind("set_bgm_volume") >= 1);
    DG_CHECK_EQ(state.audio.bgm_volume_sets,
                summary.count_kind("set_bgm_volume"));
    DG_CHECK(state.audio.has_bgm_volume);
    DG_CHECK_NEAR(state.audio.bgm_volume, 0.0, 1e-9);

    // Dialogue + fade presentation. The decoded BCS_ChobiCommand_Dialogue in
    // CS_Battle_Lose has an empty properties bag (no Text key), so the line is
    // counted while last_text_key legitimately stays empty.
    DG_CHECK(summary.count_kind("dialogue") >= 1);
    DG_CHECK_EQ(state.dialogue.dialogue_lines,
                summary.count_kind("dialogue"));
    DG_CHECK(state.dialogue.last_text_key.empty());
    DG_CHECK(summary.count_kind("fade_out") >= 1);
    DG_CHECK(state.presentation.faded_out);
    DG_CHECK_EQ(state.presentation.fade_outs, summary.count_kind("fade_out"));
}

// Full-round session scenario (same rand/market seed as the runtime engine
// launch_gameplay path) with all 57 executions routed through the bridge.
DG_TEST(fix12_bridge_routes_full_round_scenario_events) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    auto runner = std::make_shared<StoryScriptRunner>(library);
    const ScenarioResult round = run_full_round_scenario(20261229, runner);
    // a13 fix12 BustPlayer F3/F4: the recovered Start CoinFlip -> OnPressed ->
    // WaitDelay(2.0) chain advances the deterministic round from 32 to 153.
    DG_CHECK(round.ticks == 153ULL);
    DG_CHECK(!runner->executions().empty());

    int execution_events = 0;
    for (const ScriptExecution& execution : runner->executions()) {
        execution_events += static_cast<int>(execution.events.size());
    }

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
    DG_CHECK_EQ(summary.routed_events,
                static_cast<int>(router.stats().routed_events));
    std::printf(
        "full-round bridge: executions=%d events=%d routed=%d lifecycle=%d "
        "control=%d typed=%d unrouted=%d endings=%d ending_shows=%d "
        "ending_hides=%d bgm_plays=%d bgm_stops=%d se_plays=%d dialogue=%d "
        "wait=%d\n",
        summary.executions, summary.events_dispatched, summary.routed_events,
        summary.lifecycle_events, summary.control_events,
        summary.typed_command_events, summary.unrouted_events,
        summary.count_kind("achieve_ending"),
        summary.count_kind("show_ending"), summary.count_kind("hide_ending"),
        summary.count_kind("play_bgm"), summary.count_kind("stop_bgm"),
        summary.count_kind("play_se"), summary.count_category("dialogue"),
        summary.count_category("wait"));

    // Ending flow really ran through the full-round scenario (GameOver script).
    DG_CHECK(summary.count_kind("achieve_ending") >= 1);
    DG_CHECK(contains(state.profile.achieved_ending_ids, "1"));
    DG_CHECK(contains_int(state.search.endings_achieved, 1));
    DG_CHECK(summary.count_kind("show_ending") >= 1);
    DG_CHECK(summary.count_kind("hide_ending") >= 1);
    DG_CHECK_EQ(state.presentation.ending_shows,
                summary.count_kind("show_ending"));
    DG_CHECK_EQ(state.presentation.ending_hides,
                summary.count_kind("hide_ending"));

    // Audio/dialogue state mirrors the routed event counts.
    DG_CHECK(summary.count_kind("play_bgm") >= 1);
    DG_CHECK(summary.count_kind("stop_bgm") >= 1);
    DG_CHECK(summary.count_kind("play_se") >= 1);
    DG_CHECK_EQ(state.audio.bgm_plays, summary.count_kind("play_bgm"));
    DG_CHECK_EQ(state.audio.bgm_stops, summary.count_kind("stop_bgm"));
    DG_CHECK_EQ(state.audio.se_plays, summary.count_kind("play_se"));
    DG_CHECK(summary.count_kind("dialogue") >= 1);
    DG_CHECK_EQ(state.dialogue.dialogue_lines,
                summary.count_kind("dialogue"));
    DG_CHECK_EQ(state.dialogue.wait_events, summary.count_category("wait"));
}

// fix12 helper agent-49 (R2-3 residual from agent-20 review): the full-round
// decoded script flow achieves ending 1 exactly once (CS_Battle_GameOver), so
// the deduplicated RuntimeSaveService record counter equals 1. A repeated
// achieve_ending(1) event is still dispatched and counted as a raw event but
// adds no new save entry and does not increment new_endings_recorded().
DG_TEST(fix12_bridge_full_round_endings_recorded_is_deduplicated) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    auto runner = std::make_shared<StoryScriptRunner>(library);
    const ScenarioResult round = run_full_round_scenario(20261229, runner);
    // Tick-count / trace-hash pins belong to the full-round session tests; on
    // the fix12d base the recovered F3/F4 BustPlayer coin-flip chain makes the
    // scenario 153 ticks (was 32 on the earlier bf31797d base where r4 was
    // written). Keep this dedup test tick-agnostic.
    DG_CHECK(round.ticks > 0ULL);
    const gsearch::Catalog& catalog = gsearch::default_catalog();
    er::RuntimeState state = er::make_runtime_state(&catalog);
    er::EventRouter router;
    router.bind_runtime_services(state, &catalog);
    const StoryEventRouteSummary summary =
        route_script_events(runner->executions(), router);
    const er::RuntimeSaveService* save = router.runtime_save();
    DG_CHECK(save != nullptr);
    if (save == nullptr) {
        return;
    }
    DG_CHECK(summary.count_kind("achieve_ending") >= 1);
    DG_CHECK_EQ(save->count_kind("achieve_ending"),
                summary.count_kind("achieve_ending"));
    DG_CHECK_EQ(save->new_endings_recorded(), 1);
    DG_CHECK(contains(state.profile.achieved_ending_ids, "1"));
    const std::size_t achieved_before = state.profile.achieved_ending_ids.size();
    const std::size_t search_before = state.search.endings_achieved.size();

    story::OutputEvent duplicate;
    duplicate.kind = "achieve_ending";
    duplicate.payload.set("ending_id", 1);
    DG_CHECK(router.dispatch(duplicate) == er::RouteCategory::Save);
    DG_CHECK_EQ(save->count_kind("achieve_ending"),
                summary.count_kind("achieve_ending") + 1);
    DG_CHECK_EQ(save->new_endings_recorded(), 1);
    DG_CHECK_EQ(state.profile.achieved_ending_ids.size(), achieved_before);
    DG_CHECK_EQ(state.search.endings_achieved.size(), search_before);
}

// Decoded BCS_ChobiCommand_Dialogue payload carrying a string-table key and
// Auto flag (CS_Battle_Glass_Wait_Select).
DG_TEST(fix12_bridge_routes_dialogue_text_key_and_auto) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }
    StoryScriptRunner runner(library);
    runner.run_script("CS_Battle_Glass_Wait_Select", false, [] {});
    const ScriptExecution* execution =
        runner.last_execution("CS_Battle_Glass_Wait_Select");
    DG_CHECK(execution != nullptr);
    if (execution == nullptr) {
        return;
    }
    const gsearch::Catalog& catalog = gsearch::default_catalog();
    er::RuntimeState state = er::make_runtime_state(&catalog);
    er::EventRouter router;
    router.bind_runtime_services(state, &catalog);
    const StoryEventRouteSummary summary =
        route_script_events(*execution, router);
    DG_CHECK_EQ(summary.unrouted_events, 0);
    DG_CHECK_EQ(summary.count_kind("dialogue"), 1);
    DG_CHECK_EQ(state.dialogue.dialogue_lines, 1);
    DG_CHECK_EQ(state.dialogue.last_text_key,
                std::string("BATTLE_B-CHOICE_PHASE000_010"));
    DG_CHECK(state.dialogue.last_auto);
}

// fix12 P03-C (agent-5 B_BP_BYTECODE): the typed bp_* events emitted by
// ScriptVm::handle_bp_command must reach RuntimePresentationService through
// the decoded-EventScript bridge. This runs the real decoded scripts so the
// payload keys are produced by ScriptVm::emit_bp_event, not hand-written test
// JSON (which the event_router unit test covers).
DG_TEST(fix12_bridge_routes_bp_commands_to_presentation_state) {
    const auto library = bundle_library();
    DG_CHECK(library != nullptr);
    if (library == nullptr) {
        return;
    }

    // CS_EVENT_010_00: AddCoinBattleWin + 2 x HideCoinUI (default VM context:
    // no WB_MainGame_C widgets, reward 0).
    {
        StoryScriptRunner runner(library);
        runner.run_script("CS_EVENT_010_00", false, [] {});
        const ScriptExecution* execution =
            runner.last_execution("CS_EVENT_010_00");
        DG_CHECK(execution != nullptr);
        if (execution != nullptr) {
            DG_CHECK(execution->finished && !execution->faulted);
            const gsearch::Catalog& catalog = gsearch::default_catalog();
            er::RuntimeState state = er::make_runtime_state(&catalog);
            er::EventRouter router;
            router.bind_runtime_services(state, &catalog);
            const StoryEventRouteSummary summary =
                route_script_events(*execution, router);
            DG_CHECK_EQ(summary.unrouted_events, 0);
            DG_CHECK_EQ(summary.routed_events, summary.typed_command_events);

            const int add_coin_events =
                summary.count_kind("bp_addcoinbattlewin");
            const int hide_coin_events = summary.count_kind("bp_hidecoinui");
            DG_CHECK(add_coin_events >= 2);  // sync + latent resume
            DG_CHECK_EQ(hide_coin_events, 2);
            DG_CHECK_EQ(summary.count_kind("bp_showselectglassguide"), 0);
            DG_CHECK_EQ(summary.count_kind("bp_hideselectglassguide"), 0);

            // Default context: Array_Get(FoundWidgets,0) out of bounds -> Pop
            // Coin UI skipped; Delay(0.5) still scheduled and resumed once
            // per AddCoinBattleWin command (reward 0, AddCoin(0) invoked).
            DG_CHECK_EQ(state.presentation.coin_ui_pops, 0);
            DG_CHECK(!state.presentation.coin_ui_visible);
            DG_CHECK_EQ(state.presentation.coin_ui_out_skips, 2);
            DG_CHECK_EQ(state.presentation.coin_ui_outs, 0);
            DG_CHECK(!state.presentation.victory_coin_pending);
            DG_CHECK_NEAR(state.presentation.victory_coin_delay_seconds, 0.5,
                          1e-9);
            DG_CHECK_EQ(state.presentation.victory_coin_resumes,
                        add_coin_events / 2);
            DG_CHECK_EQ(state.presentation.victory_coin_reward_computes,
                        add_coin_events / 2);
            DG_CHECK_EQ(state.presentation.victory_coin_add_invocations,
                        add_coin_events / 2);
            DG_CHECK_EQ(state.presentation.last_victory_coin_reward,
                        static_cast<std::int64_t>(0));
            DG_CHECK_EQ(state.presentation.victory_coin_reward_total,
                        static_cast<std::int64_t>(0));
            DG_CHECK(router.runtime_presentation() != nullptr);
            DG_CHECK_EQ(router.runtime_presentation()
                            ->count_kind("bp_addcoinbattlewin"),
                        add_coin_events);
            DG_CHECK_EQ(router.runtime_presentation()->count_kind("bp_hidecoinui"),
                        hide_coin_events);
        }
    }

    // CS_EVENT_230_00: ShowSelectGlassGuide + HideSelectGlassGuide (default
    // VM context: no widgets -> both guarded paths skip StartIn/StartOut).
    {
        StoryScriptRunner runner(library);
        runner.run_script("CS_EVENT_230_00", false, [] {});
        const ScriptExecution* execution =
            runner.last_execution("CS_EVENT_230_00");
        DG_CHECK(execution != nullptr);
        if (execution != nullptr) {
            DG_CHECK(execution->finished && !execution->faulted);
            const gsearch::Catalog& catalog = gsearch::default_catalog();
            er::RuntimeState state = er::make_runtime_state(&catalog);
            er::EventRouter router;
            router.bind_runtime_services(state, &catalog);
            const StoryEventRouteSummary summary =
                route_script_events(*execution, router);
            DG_CHECK_EQ(summary.unrouted_events, 0);
            const int show_events =
                summary.count_kind("bp_showselectglassguide");
            const int hide_events =
                summary.count_kind("bp_hideselectglassguide");
            DG_CHECK(show_events >= 1);
            DG_CHECK(hide_events >= 1);
            DG_CHECK_EQ(state.presentation.select_glass_guide_shows, 0);
            DG_CHECK_EQ(state.presentation.select_glass_guide_hides, 0);
            DG_CHECK_EQ(state.presentation.select_glass_guide_skips,
                        show_events + hide_events);
            DG_CHECK(!state.presentation.select_glass_guide_visible);
        }
    }
}

int main() { return run_gameplay_test_suite("dg_story_event_bridge"); }
