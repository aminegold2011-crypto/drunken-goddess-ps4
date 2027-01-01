// Host tests for the p28 real-flow RuntimeEngine
// (src/ps4_app/runtime_engine.{h,cpp}).
//
// Drives the composed recovered runtime modules (BootFlow/boot slice,
// WidgetCatalog + UiFlowRuntime over extracted layouts/p18 bindings,
// EventScript ScriptVm/RuntimeAdapter, MainGameSession full-round scenario,
// SearchRuntime, PersistenceService, AssetRegistry, CueController, VideoService
// and InputManager) through all nine canonical RuntimeFlowState states and
// checks the RuntimeEngineStatus / RuntimeStateTelemetry observations.
//
// No PS4 SDK headers are included; missing converted .dgpack/font bundles on
// a source checkout are recorded in status().notes and renderOverlay() must
// fail explicitly rather than draw fallback graphics.
#include "ps4_app/runtime_engine.h"

#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <string>
#include <system_error>
#include <vector>

#include "ui/software_quad_sink.h"

#ifndef DG_RUNTIME_ENGINE_REPO_ROOT
#define DG_RUNTIME_ENGINE_REPO_ROOT "."
#endif

namespace {

using dg::ps4app::RuntimeEngine;
using dg::ps4app::RuntimeEngineConfig;
using dg::ps4app::RuntimeEngineStatus;
using dg::ps4app::RuntimeFlowState;

int g_failures = 0;

void reportFailure(const char* file, int line, const char* expression) {
  ++g_failures;
  std::printf("FAIL %s:%d: %s\n", file, line, expression);
}

#define CHECK(expr)                                    \
  do {                                                 \
    if (!(expr)) {                                     \
      reportFailure(__FILE__, __LINE__, #expr);        \
    }                                                  \
  } while (false)

#define CHECK_EQ(actual, expected)                                     \
  do {                                                                 \
    const auto& a_ = (actual);                                         \
    const auto& e_ = (expected);                                       \
    if (!(a_ == e_)) {                                                 \
      reportFailure(__FILE__, __LINE__, #actual " == " #expected);     \
      std::printf("  actual:   %s\n  expected: %s\n",                  \
                  std::to_string(a_).c_str(), std::to_string(e_).c_str()); \
    }                                                                  \
  } while (false)

#define CHECK_STR(actual, expected)                                    \
  do {                                                                 \
    const std::string a_ = (actual);                                   \
    const std::string e_ = (expected);                                 \
    if (!(a_ == e_)) {                                                 \
      reportFailure(__FILE__, __LINE__, #actual " == " #expected);     \
      std::printf("  actual:   %s\n  expected: %s\n", a_.c_str(),      \
                  e_.c_str());                                         \
    }                                                                  \
  } while (false)

bool contains(const std::vector<std::string>& values, const std::string& needle) {
  for (const std::string& value : values) {
    if (value.find(needle) != std::string::npos) {
      return true;
    }
  }
  return false;
}

}  // namespace

int main() {
  const std::filesystem::path repo_root = DG_RUNTIME_ENGINE_REPO_ROOT;
  const std::filesystem::path save_root =
      std::filesystem::temp_directory_path() / "dg_p28_runtime_engine_tests";
  std::error_code ec;
  std::filesystem::remove_all(save_root, ec);
  std::filesystem::create_directories(save_root, ec);
  CHECK(!ec);

  RuntimeEngineConfig config;
  config.repo_root = repo_root.string();
  config.save_root = save_root.string();
  config.language = "en";
  config.system_language = "en";
  config.skip_splash = true;
  config.write_boot_outputs = false;
  config.allow_missing_assets = true;
  config.viewport_width = 1280;
  config.viewport_height = 720;

  std::uint64_t fake_clock = 1'000'000'000ULL;
  config.state_clock = [&fake_clock]() -> std::uint64_t {
    fake_clock += 1'000'000ULL;
    return fake_clock;
  };
  std::uint64_t overlay_ticks = 0;
  RuntimeFlowState last_overlay_state = RuntimeFlowState::None;

  RuntimeEngine engine(config);
  CHECK(!engine.initialized());
  CHECK(!engine.running());
  CHECK(engine.currentState() == RuntimeFlowState::None);

  std::string error;
  CHECK(engine.initialize(&error));
  if (!engine.initialized()) {
    std::printf("initialize error: %s\n", error.c_str());
    return 1;
  }
  const RuntimeEngineStatus& initialized_status = engine.status();
  CHECK(initialized_status.initialized);
  CHECK(!initialized_status.shutdown);
  CHECK(initialized_status.ui_loaded);
  CHECK_EQ(initialized_status.ui_screen_count, std::size_t(18));
  CHECK_EQ(initialized_status.ui_scenario_count, std::size_t(28));
  CHECK_EQ(initialized_status.ui_rule_count, std::size_t(72));
  CHECK(initialized_status.story_loaded);
  CHECK_EQ(initialized_status.story_script_count, std::size_t(126));
  CHECK(initialized_status.persistence_ready);
  CHECK(initialized_status.audio_manifest_loaded);
  CHECK_EQ(initialized_status.audio_cue_count, std::size_t(100));
  CHECK(initialized_status.video_manifest_loaded);
  CHECK_EQ(initialized_status.video_movie_count, std::size_t(85));
  CHECK(initialized_status.input_ready);
  CHECK_EQ(initialized_status.frames, std::uint64_t(0));
  // The source checkout carries the committed font atlas manifest/stacks but
  // no converted .dgpack texture bundles or font page payloads: the font atlas
  // opens lazily, the texture library open fails, and every attempted real
  // open is recorded as a diagnostic note, never silent.
  CHECK(initialized_status.font_atlas_loaded);
  CHECK(!initialized_status.texture_library_open);
  CHECK(!initialized_status.overlay_real_assets);
  CHECK(contains(initialized_status.notes, "assets:"));
  CHECK(contains(initialized_status.notes, "textures:"));

  engine.config().overlay_callback =
      [&overlay_ticks, &last_overlay_state](double delta_seconds,
                                            RuntimeFlowState state) {
        if (delta_seconds >= 0.0) {
          ++overlay_ticks;
        }
        last_overlay_state = state;
      };

  CHECK(engine.start(&error));
  if (!engine.running()) {
    std::printf("start error: %s\n", error.c_str());
    return 1;
  }
  CHECK(engine.status().boot_slice_ok);
  CHECK(engine.status().boot_reached_title);
  CHECK_STR(engine.status().boot_phase, std::string("title"));
  CHECK(engine.status().boot_ticks > 0);
  CHECK(engine.status().boot_logo_uri.empty() ||
        engine.status().boot_logo_uri.find("Logo") != std::string::npos);
  CHECK(engine.currentState() == RuntimeFlowState::Title);
  CHECK_EQ(engine.status().ui_stack_depth, 1);

  CHECK(engine.tick(1.0 / 60.0));
  CHECK(engine.tick(1.0 / 60.0));
  CHECK_EQ(engine.status().frames, std::uint64_t(2));
  CHECK_EQ(overlay_ticks, std::uint64_t(2));
  CHECK(last_overlay_state == RuntimeFlowState::Title);
  CHECK_EQ(engine.status().overlay_callback_frames, std::uint64_t(2));

  // The full recovered flow visits every canonical state in order:
  // Boot -> Title -> Menu -> Bar -> Search -> Result -> Pause -> Settings ->
  // SaveLoad.
  CHECK(engine.runFullFlow(&error));
  if (!error.empty()) {
    std::printf("runFullFlow error: %s\n", error.c_str());
  }
  const RuntimeEngineStatus& status = engine.status();
  CHECK(status.boot_slice_ok);
  CHECK(status.boot_reached_title);
  CHECK_STR(status.boot_phase, std::string("title"));
  CHECK(status.gameplay_round_ran);
  // a13 fix12 BustPlayer F3/F4: the recovered Start CoinFlip -> press ->
  // WB_CoinFlipResult -> WaitDelay(2.0 s) chain makes the round take 153
  // ticks (was 32) and adds 8 trace rows (was 568 / aa251774ca587d40).
  CHECK_EQ(status.gameplay_round_ticks, std::uint64_t(153));
  CHECK_EQ(status.gameplay_visited_states, std::size_t(15));
  CHECK_EQ(status.gameplay_trace_hash.size(), std::size_t(16));
  // fix12 F8 + F2 (polarity corrected per original MarkFamWon 0x144e0d530):
  // launch_gameplay ran the 56 session scripts through StoryScriptRunner over
  // the loaded decoded story bundle (126 scripts). T26 runs a single async
  // CS_EVENT_010_00 (first win -> MarkFamWon TRUE) instead of the old
  // CS_EVENT_010_00 + CS_Battle_Win pair (57 -> 56), and the F1/F2 result flow
  // with default bIsRecoverCoinFlip=false produces the 597-entry trace; the
  // fix12c par03 LP residual (fresh-subsystem reset row lp=0) refreshes it to
  // a6ce4727d645f155.
  CHECK_STR(status.gameplay_trace_hash, std::string("84d8b725fc947348"));
  CHECK_EQ(status.gameplay_script_executions, 56);
  // fix12 helper agent-49 round 2: the default StoryScriptRunner condition
  // evaluator reads a dg::event_runtime RuntimeState (game_level=1,
  // current_phase=0, ...) with the exe-backed omitted-Value default 1. The
  // pre-F2 round ran both result scripts (57 + 117) over 915 commands of the
  // other scripts = 1089. Corrected F2 runs only CS_EVENT_010_00 at T26, and
  // the W1 FamOverkill If_1 bridge adds +2 commands (57 -> 59):
  // 915 + 59 = 974.
  CHECK_EQ(status.gameplay_script_commands, 974LL);
  CHECK_EQ(status.gameplay_script_faults, 0);
  // fix12 R2-3: every decoded OutputEvent recorded by the 56 StoryScriptRunner
  // executions is dispatched through the EventRouter into the bound runtime
  // services. Lifecycle/control-flow events are dispatched but not counted as
  // routed, and no typed event is left unrouted because the dialogue/wait,
  // audio, presentation, gameplay and save services are all bound.
  CHECK(status.gameplay_script_events > 0);
  CHECK(status.gameplay_script_events_routed > 0);
  CHECK(status.gameplay_script_events > status.gameplay_script_events_routed);
  CHECK_EQ(status.gameplay_script_events_unrouted, 0LL);
  CHECK(status.gameplay_endings_recorded >= 1);
  CHECK(status.gameplay_ending_shows >= 1);
  CHECK(status.gameplay_ending_hides >= 1);
  CHECK(status.gameplay_bgm_plays >= 1);
  CHECK(status.gameplay_bgm_stops >= 1);
  CHECK(status.gameplay_se_plays >= 1);
  CHECK(status.gameplay_dialogue_events >= 1);
  CHECK(status.gameplay_wait_events >= 1);
  // P03-C: each Cheer forwarded its recovered overkill evaluation into the
  // event-runtime RuntimeState via RuntimeGameplayService::apply_battle_overkill.
  // The full-round scenario turns 1-3/5-6 are not overkill; turn 4 (Fam 118/6,
  // excess 112 >= margin 10) is the single overkill round. The final Cheer
  // (turn 6) leaves Fam 2/6, so the live state ends false.
  CHECK_EQ(status.gameplay_overkill_evaluations, std::uint64_t(6));
  CHECK_EQ(status.gameplay_overkill_true_count, std::uint64_t(1));
  CHECK(!status.gameplay_fam_overkill);
  // fix12 helper agent-12: decoded result-script bar-board state applied from
  // routed tilt_board (TiltBoard 0x144d74c60 -> 0x144e428b0/0x144e42f40) and
  // remove_all_glasses (0x144d6d3d0) events. Full-round invariants of the
  // original state machine: Reset=true with no saved baseline is a no-op,
  // Reset=false saves the baseline once then tilts, Reset=true restores and
  // clears both flags, so baseline_saved == tilted and each saved baseline is
  // either still active or restored by a Reset=true.
  CHECK(status.gameplay_board_tilt_reset_commands >= 1);
  CHECK_EQ(status.gameplay_board_tilt_resets_applied +
               status.gameplay_board_tilt_reset_noops,
           status.gameplay_board_tilt_reset_commands);
  CHECK_EQ(status.gameplay_board_baseline_saved,
           status.gameplay_board_tilted);
  CHECK_EQ(status.gameplay_board_tilt_baseline_saves,
           status.gameplay_board_tilt_resets_applied +
               (status.gameplay_board_baseline_saved ? 1 : 0));
  CHECK(status.gameplay_board_tilt_baseline_saves <=
        status.gameplay_board_tilt_commands);
  CHECK(status.gameplay_remove_all_glasses_commands >= 1);
  // ShowBoard 0x144d74790 / HideBoard 0x144d72f90 state: both commands occur
  // in the decoded full-round scripts (CS_Battle_Start ShowBoard_0 default
  // Speed 1.0f; CS_EVENT_000_01 HideBoard_0 Speed 10.0; CS_EVENT_END08
  // ShowBoard_0/HideBoard_0 Speed 10.0; CS_EVENT_020_00 HideBoard_0 default).
  CHECK(status.gameplay_board_show_commands >= 1);
  CHECK(status.gameplay_board_hide_commands >= 1);
  CHECK(status.gameplay_board_visibility_known);
  CHECK(status.gameplay_board_last_show_speed > 0.0);
  CHECK(status.gameplay_board_last_hide_speed > 0.0);
  // fix12 helper agent-37: routed decoded growth-widget command state
  // (ShowGrowthScreen 0x144d86f30 / ShowGrowthScreenLeftOnly 0x144d872c0 /
  // ShowLevelUp 0x144d890b0). The full round executes CS_EVENT_010_00 which
  // carries ShowLevelUp, so the fresh widget reports IsLevelUpOnly=true with
  // no retry override/hide and resolves the default retry key.
  CHECK(status.gameplay_show_level_up_commands >= 1);
  CHECK_EQ(status.gameplay_growth_widget_commands,
           status.gameplay_growth_screen_commands +
               status.gameplay_growth_screen_left_only_commands +
               status.gameplay_show_level_up_commands);
  CHECK_STR(status.gameplay_growth_widget_command,
            std::string("ShowLevelUp"));
  CHECK(status.gameplay_growth_widget_is_level_up_only);
  CHECK_STR(status.gameplay_growth_widget_retry_override_key, std::string(""));
  CHECK(!status.gameplay_growth_widget_retry_hidden);
  CHECK_STR(status.gameplay_growth_widget_retry_text_key,
            std::string("SYS_05BTN_TTL_000"));
  std::printf(
      "runtime engine growth widget: commands=%d growth_screen=%d "
      "left_only=%d show_level_up=%d last=%s level_up_only=%d "
      "override='%s' hidden=%d resolved='%s'\n",
      status.gameplay_growth_widget_commands,
      status.gameplay_growth_screen_commands,
      status.gameplay_growth_screen_left_only_commands,
      status.gameplay_show_level_up_commands,
      status.gameplay_growth_widget_command.c_str(),
      status.gameplay_growth_widget_is_level_up_only ? 1 : 0,
      status.gameplay_growth_widget_retry_override_key.c_str(),
      status.gameplay_growth_widget_retry_hidden ? 1 : 0,
      status.gameplay_growth_widget_retry_text_key.c_str());
  std::printf(
      "runtime engine board state: tilt_cmds=%d baseline_saves=%d "
      "reset_cmds=%d restored=%d noops=%d baseline_saved=%d tilted=%d "
      "remove_all_glasses=%d show=%d hide=%d visible=%d last_show_speed=%.3f "
      "last_hide_speed=%.3f\n",
      status.gameplay_board_tilt_commands,
      status.gameplay_board_tilt_baseline_saves,
      status.gameplay_board_tilt_reset_commands,
      status.gameplay_board_tilt_resets_applied,
      status.gameplay_board_tilt_reset_noops,
      status.gameplay_board_baseline_saved ? 1 : 0,
      status.gameplay_board_tilted ? 1 : 0,
      status.gameplay_remove_all_glasses_commands,
      status.gameplay_board_show_commands,
      status.gameplay_board_hide_commands,
      status.gameplay_board_visible ? 1 : 0,
      status.gameplay_board_last_show_speed,
      status.gameplay_board_last_hide_speed);
  CHECK(status.search_started);
  CHECK_STR(status.search_last_result, std::string("win"));
  CHECK(status.search_events > 0);
  CHECK(status.persistence_saves >= 2);
  CHECK(status.persistence_loads >= 1);
  CHECK(status.has_game_save);

  const dg::ps4app::RuntimeStateTelemetry& telemetry = engine.stateTelemetry();
  const RuntimeFlowState expected_states[] = {
      RuntimeFlowState::Boot,     RuntimeFlowState::Title,
      RuntimeFlowState::Menu,     RuntimeFlowState::Bar,
      RuntimeFlowState::Search,   RuntimeFlowState::Result,
      RuntimeFlowState::Pause,    RuntimeFlowState::Settings,
      RuntimeFlowState::SaveLoad,
  };
  for (const RuntimeFlowState state : expected_states) {
    CHECK(telemetry.visited(state));
    CHECK(telemetry.visits(state) >= 1);
  }
  CHECK(telemetry.fullFlowCovered());
  CHECK_EQ(telemetry.coverage(), std::uint64_t(9));
  CHECK_STR(telemetry.missingStates(), std::string("none"));
  CHECK(telemetry.current() == RuntimeFlowState::SaveLoad);
  CHECK(!telemetry.finished());
  CHECK(!engine.enter(RuntimeFlowState::None, "invalid", "none"));
  CHECK(!engine.enter(RuntimeFlowState::Count, "invalid", "count"));

  // Recovered EventScript run through ScriptVm/RuntimeAdapter.
  CHECK(engine.runStoryScript(
      "/Game/Bacchus/EventScript/Battle/CS_Battle_Glass_Selected", &error));
  if (!error.empty()) {
    std::printf("runStoryScript error: %s\n", error.c_str());
  }
  CHECK_EQ(engine.status().story_scripts_run, std::uint64_t(1));
  CHECK_STR(engine.status().story_last_script,
            std::string("/Game/Bacchus/EventScript/Battle/CS_Battle_Glass_Selected"));
  CHECK(engine.status().story_last_error.empty());
  CHECK(!engine.runStoryScript("/Game/Bacchus/EventScript/Does_Not_Exist", &error));
  CHECK(!error.empty());

  // Explicit save/load roundtrip over the real DGRS persistence service.
  CHECK(engine.openSaveLoad(&error));
  CHECK(engine.status().persistence_loads >= 2);

  // Real-asset overlay render path: explicit failure without converted
  // font/texture bundles (no synthetic fallback drawing), success once the
  // bundles exist.
  dg::ui::SoftwareQuadSink sink(1280, 720);
  error.clear();
  const bool overlay_ok = engine.renderOverlay(sink, &error);
  if (engine.status().overlay_real_assets) {
    CHECK(overlay_ok);
    CHECK(engine.status().overlay_rendered_frames >= 1);
  } else {
    CHECK(!overlay_ok);
    CHECK(!error.empty());
    CHECK(error.find("overlay render unavailable") != std::string::npos);
  }

  // fix12 helper agent-2 r4: gameplay_endings_recorded must be a per-launch
  // count, not the lifetime counter of the EventRouter-owned RuntimeSaveService
  // that lives for the whole engine session. Every launchGameplay in the same
  // engine re-dispatches CS_Battle_GameOver's achieve_ending(1); the original
  // AchieveEnding impl 0x144e051a0 deduplicates ids already present in the
  // save. Launch 2 may legitimately record 0 (ending 1 persisted in the loaded
  // profile, e.g. with the fix12a a17 write-back) or 1 (profile roundtrip
  // dropped it), so it must stay in [0, 1]; the old lifetime read reported the
  // cumulative 1/2. Launch 3 runs immediately after launch 2 with no profile
  // reload in between, so ending 1 is guaranteed present in story_state's
  // profile and the only correct per-launch delta is 0 (lifetime read: 1/2).
  error.clear();
  CHECK(engine.launchGameplay(&error));
  const int second_launch_endings = engine.status().gameplay_endings_recorded;
  std::printf("second launch gameplay_endings_recorded=%d\n",
              second_launch_endings);
  CHECK(second_launch_endings >= 0);
  CHECK(second_launch_endings <= 1);
  error.clear();
  CHECK(engine.launchGameplay(&error));
  std::printf("third launch gameplay_endings_recorded=%d\n",
              engine.status().gameplay_endings_recorded);
  CHECK_EQ(engine.status().gameplay_endings_recorded, 0);

  // Shutdown finishes state telemetry once and is idempotent.
  engine.shutdown();
  CHECK(!engine.initialized());
  CHECK(!engine.running());
  CHECK(engine.status().shutdown);
  CHECK(telemetry.finished());
  CHECK(engine.stateTelemetry().finished());
  CHECK(engine.stateTelemetry().summaryLine().find("STATE_SUMMARY") == 0);
  engine.shutdown();
  CHECK(engine.stateTelemetry().finished());
  CHECK(!engine.tick(1.0 / 60.0));
  CHECK(!engine.start(&error));

  std::filesystem::remove_all(save_root, ec);

  if (g_failures == 0) {
    std::printf("dg_ps4_runtime_engine_tests: PASS\n");
    return 0;
  }
  std::printf("dg_ps4_runtime_engine_tests: %d failure(s)\n", g_failures);
  return 1;
}
