// Independent host integration test for the p28 real-flow RuntimeEngine
// (helper agent-17; src/ps4_app/runtime_engine.{h,cpp} landed by the p28 owner).
//
// Exercises the composed engine on host against the real recovered modules
// and cross-checks its observations against direct module invocations:
//   * boot     : engine boot status vs a direct dg::bootslice::run_boot_slice
//                with the same options (phase, ticks, language, logo uri);
//   * UI flow  : engine scenario/top-asset/stack-depth vs a direct
//                WidgetCatalog + UiFlowRuntime applying the same scenarios;
//   * gameplay : engine round hash/counts vs a direct
//                dg::gameplay::session::run_full_round_scenario();
//   * story    : real recovered EventScript run through ScriptVm/RuntimeAdapter
//                plus an explicit failure on an unknown script;
//   * persist  : on-disk DGRS profile saved under the resolved save root and
//                reloaded into a second engine instance;
//   * telemetry: all nine RuntimeFlowState states in canonical order, STATE
//                records written to a real dg::core::Telemetry log file and
//                summary once at shutdown (through both config.telemetry and
//                attachTelemetry);
//   * overlay  : per-tick callback seam plus explicit no-assets failure with
//                zero fallback draw calls on the software sink;
//   * config   : invalid repo root and allow_missing_assets=false fail fast;
//   * determinism: two independent scripted runs on separate save roots emit
//                byte-identical STATE/STATE_SUMMARY lines and round hashes.
//
// No PS4 SDK headers are included and no files are written into the repo.
#include "ps4_app/runtime_engine.h"

#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <string>
#include <system_error>
#include <utility>
#include <vector>

#include "bootslice/boot_slice.h"
#include "core/telemetry.h"
#include "dg/persistence/paths.hpp"
#include "gameplay/main_game_session.h"
#include "ui/flow/ui_flow_runtime.h"
#include "ui/runtime/ui_catalog.h"
#include "ui/software_quad_sink.h"

#ifndef DG_RUNTIME_ENGINE_HOST_REPO_ROOT
#define DG_RUNTIME_ENGINE_HOST_REPO_ROOT "."
#endif

namespace {

using dg::ps4app::RuntimeEngine;
using dg::ps4app::RuntimeEngineConfig;
using dg::ps4app::RuntimeEngineStatus;
using dg::ps4app::RuntimeFlowState;
using dg::ps4app::runtimeFlowStateName;

int g_failures = 0;
int g_checks = 0;

void reportFailure(const char* file, int line, const char* expression) {
  ++g_failures;
  std::printf("FAIL %s:%d: %s\n", file, line, expression);
}

#define CHECK(expr)                                    \
  do {                                                 \
    ++g_checks;                                        \
    if (!(expr)) {                                     \
      reportFailure(__FILE__, __LINE__, #expr);        \
    }                                                  \
  } while (false)

#define CHECK_EQ(actual, expected)                                     \
  do {                                                                 \
    ++g_checks;                                                        \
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
    ++g_checks;                                                        \
    const std::string a_ = (actual);                                   \
    const std::string e_ = (expected);                                 \
    if (a_ != e_) {                                                    \
      reportFailure(__FILE__, __LINE__, #actual " == " #expected);     \
      std::printf("  actual:   [%s]\n  expected: [%s]\n", a_.c_str(),  \
                  e_.c_str());                                         \
    }                                                                  \
  } while (false)

bool hasNoteWithPrefix(const RuntimeEngineStatus& status, const char* prefix) {
  for (const std::string& note : status.notes) {
    if (note.rfind(prefix, 0) == 0) {
      return true;
    }
  }
  return false;
}

std::string readFileBytes(const std::filesystem::path& path) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    return {};
  }
  return std::string((std::istreambuf_iterator<char>(in)),
                     std::istreambuf_iterator<char>());
}

bool hasDgrsMagic(const std::filesystem::path& path) {
  const std::string bytes = readFileBytes(path);
  return bytes.size() >= 4 && bytes[0] == 'D' && bytes[1] == 'G' &&
         bytes[2] == 'R' && bytes[3] == 'S';
}

std::size_t countOccurrences(const std::string& haystack,
                             const std::string& needle) {
  std::size_t count = 0;
  std::size_t pos = 0;
  while ((pos = haystack.find(needle, pos)) != std::string::npos) {
    ++count;
    pos += needle.size();
  }
  return count;
}

std::size_t countRingMessages(const std::vector<dg::core::TelemetryEntry>& ring,
                              const std::string& prefix) {
  std::size_t count = 0;
  for (const dg::core::TelemetryEntry& entry : ring) {
    if (entry.message.rfind(prefix, 0) == 0) {
      ++count;
    }
  }
  return count;
}

std::vector<std::string> ringMessagesWithPrefix(
    const std::vector<dg::core::TelemetryEntry>& ring,
    const std::string& prefix) {
  std::vector<std::string> out;
  for (const dg::core::TelemetryEntry& entry : ring) {
    if (entry.message.rfind(prefix, 0) == 0) {
      out.push_back(entry.message);
    }
  }
  return out;
}

const RuntimeFlowState kCanonicalStates[] = {
    RuntimeFlowState::Boot,   RuntimeFlowState::Title,
    RuntimeFlowState::Menu,   RuntimeFlowState::Bar,
    RuntimeFlowState::Search, RuntimeFlowState::Result,
    RuntimeFlowState::Pause,  RuntimeFlowState::Settings,
    RuntimeFlowState::SaveLoad,
};

const char* const kCanonicalTriggers[] = {
    "boot_flow",          "boot_title_reached", "title_new_game",
    "launch_gameplay",    "open_search",        "search_result_win",
    "pause_game",         "open_settings",      "open_save_load",
};

const char* const kScriptedScenarios[] = {
    "title_default", "difficulty_select", "bar_hud",   "search_mode",
    "drink_result",  "game_menu",         "settings_basic",
};

struct ScriptedOutcome {
  std::vector<std::string> event_lines;
  std::string summary_line;
  std::vector<std::string> overlay_states;
  std::vector<std::string> scenario_ids;
  std::vector<std::string> top_assets;
  std::vector<int> stack_depths;
  std::string trace_hash;
  std::string boot_phase;
  std::string boot_language;
  std::string boot_logo_uri;
  std::string save_root;
  std::string profile_path;
  int boot_ticks = 0;
  std::uint64_t frames = 0;
};

bool directUiScenarioSequence(const std::filesystem::path& repo_root,
                              std::string* error,
                              std::vector<std::string>* top_assets,
                              std::vector<int>* stack_depths) {
  dg::ui::WidgetCatalog catalog;
  if (!catalog.load_repo(repo_root.string(), error)) {
    return false;
  }
  dg::ui::flow::UiFlowRuntime flow;
  const std::string bindings =
      (repo_root / "analysis/ui/runtime/p18_flow_bindings.json").string();
  if (!flow.load_bindings_file(bindings, error)) {
    return false;
  }
  flow.set_catalog(&catalog);
  flow.set_language("en");
  flow.set_viewport(1280.0f, 720.0f);
  flow.set_scale_mode(dg::ui::ScaleMode::Fit);
  flow.arm_recovered_timers();
  if (flow.screen_ids().size() != 18 || flow.scenario_ids().size() != 28 ||
      flow.rule_count() != 72) {
    *error = "unexpected committed UI catalog counts";
    return false;
  }
  if (!flow.apply_scenario("boot", error)) {
    return false;
  }
  for (const char* scenario : kScriptedScenarios) {
    if (!flow.apply_scenario(scenario, error)) {
      return false;
    }
    const int top = flow.top_index();
    top_assets->push_back(top >= 0 ? flow.layer_asset(top) : std::string());
    stack_depths->push_back(flow.stack_size());
  }
  return true;
}

ScriptedOutcome runScripted(const std::filesystem::path& repo_root,
                            const std::filesystem::path& save_root,
                            const std::filesystem::path& telemetry_path,
                            bool attach_telemetry_after_init) {
  ScriptedOutcome outcome;
  std::error_code ec;
  std::filesystem::remove_all(save_root, ec);
  std::filesystem::create_directories(save_root, ec);
  CHECK(!ec);

  // Real dg_core telemetry writing to a temporary log file outside the repo.
  std::uint64_t telemetry_ns = 4'000'000'000ULL;
  dg::core::TelemetryConfig telemetry_config;
  telemetry_config.log_file_path = telemetry_path.string();
  telemetry_config.create_log_directory = true;
  telemetry_config.ring_capacity = 64;
  telemetry_config.clock.monotonic_nanos = [&telemetry_ns]() -> std::uint64_t {
    telemetry_ns += 1'000'000ULL;
    return telemetry_ns;
  };
  telemetry_config.clock.wall_time = []() {
    return std::chrono::system_clock::time_point(std::chrono::seconds(1790000000));
  };
  dg::core::Telemetry telemetry(telemetry_config);
  CHECK(telemetry.log_file_open());

  std::uint64_t fake_state_ns = 1'000'000'000ULL;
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
  config.telemetry = attach_telemetry_after_init ? nullptr : &telemetry;
  config.state_clock = [&fake_state_ns]() -> std::uint64_t {
    fake_state_ns += 1'000'000ULL;
    return fake_state_ns;
  };

  std::vector<std::string> overlay_states;
  double overlay_dt_sum = 0.0;
  config.overlay_callback = [&overlay_states, &overlay_dt_sum](
                                double delta_seconds,
                                RuntimeFlowState state) {
    overlay_dt_sum += delta_seconds;
    overlay_states.push_back(runtimeFlowStateName(state));
  };

  RuntimeEngine engine(config);
  CHECK(!engine.initialized());
  CHECK(!engine.running());
  CHECK(engine.currentState() == RuntimeFlowState::None);

  std::string error;
  CHECK(engine.initialize(&error));
  if (!engine.initialized()) {
    std::printf("initialize error: %s\n", error.c_str());
    return outcome;
  }
  if (attach_telemetry_after_init) {
    engine.attachTelemetry(&telemetry);
  }
  const RuntimeEngineStatus& st = engine.status();
  CHECK(engine.stateTelemetry().telemetry() == &telemetry);
  CHECK(st.initialized);
  CHECK(!st.shutdown);
  CHECK(!st.running);

  // Initialized subsystem contracts (real recovered modules, host bundles).
  CHECK(st.ui_loaded);
  CHECK_EQ(st.ui_screen_count, std::size_t(18));
  CHECK_EQ(st.ui_scenario_count, std::size_t(28));
  CHECK_EQ(st.ui_rule_count, std::size_t(72));
  CHECK_STR(st.ui_scenario, std::string("boot"));
  CHECK(st.story_loaded);
  CHECK_EQ(st.story_script_count, std::size_t(126));
  CHECK(st.persistence_ready);
  CHECK(st.persistence_disk);
  CHECK(!st.has_game_save);
  CHECK(st.audio_manifest_loaded);
  CHECK_EQ(st.audio_cue_count, std::size_t(100));
  CHECK(st.video_manifest_loaded);
  CHECK_EQ(st.video_movie_count, std::size_t(85));
  CHECK(st.input_ready);
  CHECK(st.font_atlas_loaded);
  CHECK(st.overlay_real_assets ==
        (st.font_atlas_loaded && st.texture_library_open));
  if (!st.overlay_real_assets) {
    CHECK(!st.texture_library_open);
    CHECK(!st.assets_mounted);
    CHECK(hasNoteWithPrefix(st, "assets:"));
    CHECK(hasNoteWithPrefix(st, "textures:"));
  }
  CHECK_EQ(st.frames, std::uint64_t(0));
  CHECK_EQ(st.overlay_callback_frames, std::uint64_t(0));
  outcome.save_root = st.save_root;
  CHECK(!outcome.save_root.empty());

  const dg::persistence::PersistencePaths layout =
      dg::persistence::persistence_paths_for_root(outcome.save_root);
  outcome.profile_path = layout.profile_path();
  CHECK(!std::filesystem::exists(outcome.profile_path));

  // tick()/transitions refuse to run before start().
  CHECK(!engine.tick(1.0 / 60.0));
  CHECK(!st.running);

  // ---- Boot -> Title (real BootFlow via boot slice) ----
  CHECK(engine.start(&error));
  if (!engine.running()) {
    std::printf("start error: %s\n", error.c_str());
    return outcome;
  }
  CHECK(st.running);
  CHECK(st.boot_slice_ok);
  CHECK(st.boot_reached_title);
  CHECK_STR(st.boot_phase, std::string("title"));
  CHECK(st.boot_ticks > 0);
  CHECK(!st.boot_language.empty());
  CHECK(engine.currentState() == RuntimeFlowState::Title);
  CHECK_STR(st.ui_scenario, std::string("title_default"));
  CHECK(st.ui_stack_depth >= 1);
  CHECK(!st.ui_top_asset.empty());
  outcome.boot_phase = st.boot_phase;
  outcome.boot_language = st.boot_language;
  outcome.boot_ticks = st.boot_ticks;
  outcome.boot_logo_uri = st.boot_logo_uri;

  auto snapshotUi = [&st, &outcome]() {
    outcome.scenario_ids.push_back(st.ui_scenario);
    outcome.top_assets.push_back(st.ui_top_asset);
    outcome.stack_depths.push_back(st.ui_stack_depth);
  };
  snapshotUi();

  const auto& stt = engine.stateTelemetry();
  CHECK_EQ(stt.events().size(), std::size_t(2));
  CHECK(stt.events()[0].state == RuntimeFlowState::Boot);
  CHECK(stt.events()[1].state == RuntimeFlowState::Title);
  CHECK_EQ(stt.transitions(), std::uint64_t(2));

  // ---- Per-frame tick: dt accumulation and overlay callback ----
  for (int i = 0; i < 5; ++i) {
    CHECK(engine.tick(1.0 / 60.0));
  }
  CHECK_EQ(st.frames, std::uint64_t(5));
  CHECK_EQ(st.overlay_callback_frames, std::uint64_t(5));
  CHECK(std::fabs(st.elapsed_seconds - 5.0 / 60.0) < 1e-9);
  CHECK(std::fabs(overlay_dt_sum - 5.0 / 60.0) < 1e-9);
  CHECK_EQ(overlay_states.size(), std::size_t(5));
  for (const std::string& state : overlay_states) {
    CHECK_STR(state, std::string("title"));
  }
  CHECK(engine.currentState() == RuntimeFlowState::Title);
  CHECK_EQ(stt.events().size(), std::size_t(2));

  // ---- Title -> Menu (New Game) and first on-disk DGRS profile ----
  CHECK(engine.beginNewGame(&error));
  if (!error.empty()) {
    std::printf("beginNewGame error: %s\n", error.c_str());
  }
  CHECK(engine.currentState() == RuntimeFlowState::Menu);
  CHECK_STR(st.ui_scenario, std::string("difficulty_select"));
  CHECK(st.persistence_saves >= 1);
  CHECK(st.has_game_save);
  CHECK(std::filesystem::exists(outcome.profile_path));
  CHECK(std::filesystem::file_size(outcome.profile_path, ec) > 0);
  CHECK(hasDgrsMagic(outcome.profile_path));
  snapshotUi();

  // ---- Menu -> Bar (recovered MainGameSession full-round scenario) ----
  CHECK(engine.launchGameplay(&error));
  CHECK(engine.currentState() == RuntimeFlowState::Bar);
  CHECK_STR(st.ui_scenario, std::string("bar_hud"));
  CHECK(st.gameplay_round_ran);
  CHECK_EQ(st.gameplay_round_ticks, std::uint64_t(32));
  CHECK_EQ(st.gameplay_visited_states, std::size_t(15));
  CHECK_EQ(st.gameplay_trace_hash.size(), std::size_t(16));
  outcome.trace_hash = st.gameplay_trace_hash;
  snapshotUi();

  // ---- Bar -> Search (recovered SearchRuntime start-from-win) ----
  CHECK(engine.openSearch(&error));
  CHECK(engine.currentState() == RuntimeFlowState::Search);
  CHECK_STR(st.ui_scenario, std::string("search_mode"));
  CHECK(st.search_started);
  CHECK(st.search_active);
  CHECK(st.search_events > 0);
  snapshotUi();

  // ---- Search -> Result (win) ----
  const std::uint64_t saves_before_result = st.persistence_saves;
  CHECK(engine.completeSearch(true, &error));
  CHECK(engine.currentState() == RuntimeFlowState::Result);
  CHECK_STR(st.ui_scenario, std::string("drink_result"));
  CHECK_STR(st.search_last_result, std::string("win"));
  // record_level_win keeps the search session active until it is suspended.
  CHECK(st.search_active);
  CHECK(st.has_game_save);
  CHECK(st.persistence_saves >= saves_before_result);
  snapshotUi();

  // ---- Result -> Pause -> Settings -> SaveLoad ----
  CHECK(engine.pauseGame(&error));
  CHECK(engine.currentState() == RuntimeFlowState::Pause);
  CHECK_STR(st.ui_scenario, std::string("game_menu"));
  snapshotUi();

  CHECK(engine.openSettings(&error));
  CHECK(engine.currentState() == RuntimeFlowState::Settings);
  CHECK_STR(st.ui_scenario, std::string("settings_basic"));
  snapshotUi();

  const std::uint64_t saves_before_roundtrip = st.persistence_saves;
  const std::uint64_t loads_before_roundtrip = st.persistence_loads;
  CHECK(engine.openSaveLoad(&error));
  if (!error.empty()) {
    std::printf("openSaveLoad error: %s\n", error.c_str());
  }
  CHECK(engine.currentState() == RuntimeFlowState::SaveLoad);
  CHECK(st.persistence_saves > saves_before_roundtrip);
  CHECK(st.persistence_loads > loads_before_roundtrip);
  CHECK(st.has_game_save);
  CHECK(std::filesystem::exists(outcome.profile_path));
  CHECK(hasDgrsMagic(outcome.profile_path));

  // ---- Recovered EventScript run + explicit unknown-script failure ----
  error.clear();
  CHECK(engine.runStoryScript(
      "/Game/Bacchus/EventScript/Battle/CS_Battle_Glass_Selected", &error));
  CHECK(error.empty());
  CHECK_EQ(st.story_scripts_run, std::uint64_t(1));
  CHECK_STR(st.story_last_script,
            std::string("/Game/Bacchus/EventScript/Battle/CS_Battle_Glass_Selected"));
  CHECK(st.story_last_error.empty());
  error.clear();
  CHECK(!engine.runStoryScript("/Game/Bacchus/EventScript/Does_Not_Exist", &error));
  CHECK(!error.empty());
  CHECK(!st.story_last_error.empty());
  CHECK_EQ(st.story_scripts_run, std::uint64_t(2));

  // ---- Real-asset overlay seam: explicit failure, zero fallback draws ----
  dg::ui::SoftwareQuadSink sink(1280, 720);
  error.clear();
  const bool overlay_ok = engine.renderOverlay(sink, &error);
  if (st.overlay_real_assets) {
    CHECK(overlay_ok);
    CHECK(sink.draw_calls() > 0);
  } else {
    CHECK(!overlay_ok);
    CHECK(error.find("overlay render unavailable") != std::string::npos);
    CHECK_EQ(sink.draw_calls(), std::uint64_t(0));
    CHECK_EQ(st.overlay_rendered_frames, std::uint64_t(0));
    CHECK_EQ(st.overlay_draw_calls, std::uint64_t(0));
  }

  // ---- Two more frames: overlay callback fires with the terminal state ----
  CHECK(engine.tick(1.0 / 60.0));
  CHECK(engine.tick(1.0 / 60.0));
  CHECK_EQ(st.frames, std::uint64_t(7));
  CHECK_EQ(st.overlay_callback_frames, std::uint64_t(7));
  CHECK_EQ(overlay_states.size(), std::size_t(7));
  CHECK_STR(overlay_states[0], std::string("title"));
  CHECK_STR(overlay_states[4], std::string("title"));
  CHECK_STR(overlay_states[5], std::string("save_load"));
  CHECK_STR(overlay_states[6], std::string("save_load"));
  CHECK(std::fabs(st.elapsed_seconds - 7.0 / 60.0) < 1e-9);
  outcome.frames = st.frames;

  // ---- Canonical nine-state telemetry contract ----
  CHECK_EQ(stt.events().size(), std::size_t(9));
  CHECK_EQ(stt.transitions(), std::uint64_t(9));
  CHECK_EQ(stt.coverage(), std::uint64_t(9));
  CHECK(stt.fullFlowCovered());
  CHECK_STR(stt.missingStates(), std::string("none"));
  CHECK(stt.current() == RuntimeFlowState::SaveLoad);
  CHECK(!stt.finished());
  if (stt.events().size() == 9) {
    for (std::size_t i = 0; i < 9; ++i) {
      const dg::ps4app::RuntimeStateEvent& event = stt.events()[i];
      CHECK(event.sequence == static_cast<std::uint64_t>(i + 1));
      CHECK(event.state == kCanonicalStates[i]);
      CHECK(event.previous == (i == 0 ? RuntimeFlowState::None
                                      : kCanonicalStates[i - 1]));
      CHECK_STR(event.trigger, std::string(kCanonicalTriggers[i]));
      CHECK_EQ(event.coverage, std::uint64_t(i + 1));
      CHECK_EQ(event.visits, std::uint64_t(1));
      CHECK_STR(std::string(runtimeFlowStateName(event.state)),
                std::string(runtimeFlowStateName(kCanonicalStates[i])));
      CHECK(event.line.rfind("STATE ", 0) == 0);
      outcome.event_lines.push_back(event.line);
    }
    // Ticks advanced the frame counter before the Menu transition; the
    // terminal SaveLoad transition happened on frame 5.
    CHECK_EQ(stt.events()[0].frame, std::uint64_t(0));
    CHECK_EQ(stt.events()[1].frame, std::uint64_t(0));
    CHECK_EQ(stt.events()[2].frame, std::uint64_t(5));
    CHECK_EQ(stt.events()[8].frame, std::uint64_t(5));
  }

  const std::vector<dg::core::TelemetryEntry> ring_before_shutdown =
      telemetry.ring_snapshot();
  CHECK_EQ(countRingMessages(ring_before_shutdown, "STATE "), std::size_t(9));
  CHECK_EQ(countRingMessages(ring_before_shutdown, "STATE_SUMMARY "),
           std::size_t(0));
  const std::vector<std::string> state_lines =
      ringMessagesWithPrefix(ring_before_shutdown, "STATE ");
  CHECK_EQ(state_lines.size(), outcome.event_lines.size());
  for (std::size_t i = 0; i < state_lines.size() && i < outcome.event_lines.size();
       ++i) {
    CHECK_STR(state_lines[i], outcome.event_lines[i]);
  }

  // ---- Shutdown: finish telemetry once, file flushed, teardown complete ----
  CHECK(!engine.enter(RuntimeFlowState::None, "invalid", "none"));
  CHECK(!engine.enter(RuntimeFlowState::Count, "invalid", "count"));

  engine.shutdown();
  CHECK(!engine.initialized());
  CHECK(!engine.running());
  CHECK(st.shutdown);
  CHECK(stt.finished());
  const std::string summary = stt.summaryLine();
  outcome.summary_line = summary;
  CHECK(summary.rfind("STATE_SUMMARY transitions=9 coverage=9/9 missing=none "
                      "current=save_load frame=7 ",
                      0) == 0);
  CHECK(summary.find("visits=boot:1,title:1,menu:1,bar:1,search:1,result:1,"
                     "pause:1,settings:1,save_load:1") != std::string::npos);

  const std::vector<dg::core::TelemetryEntry> ring_after_shutdown =
      telemetry.ring_snapshot();
  CHECK_EQ(countRingMessages(ring_after_shutdown, "STATE "), std::size_t(9));
  CHECK_EQ(countRingMessages(ring_after_shutdown, "STATE_SUMMARY "),
           std::size_t(1));
  const std::vector<std::string> summaries =
      ringMessagesWithPrefix(ring_after_shutdown, "STATE_SUMMARY ");
  CHECK_EQ(summaries.size(), std::size_t(1));
  if (!summaries.empty()) {
    CHECK_STR(summaries[0], summary);
  }
  CHECK_EQ(telemetry.total_records(), std::uint64_t(10));
  CHECK_EQ(telemetry.file_lines_written(), std::uint64_t(10));
  const std::string log_text = readFileBytes(telemetry_path);
  CHECK_EQ(countOccurrences(log_text, "telemetry: STATE "), std::size_t(9));
  CHECK_EQ(countOccurrences(log_text, "STATE_SUMMARY transitions=9 coverage=9/9"),
           std::size_t(1));
  CHECK(log_text.find("visits=boot:1,title:1,menu:1,bar:1,search:1,result:1,"
                      "pause:1,settings:1,save_load:1") != std::string::npos);

  // Idempotent teardown: no second summary, all entry points refuse.
  engine.shutdown();
  CHECK_EQ(telemetry.ring_snapshot().size(), std::size_t(10));
  CHECK_EQ(countRingMessages(telemetry.ring_snapshot(), "STATE_SUMMARY "),
           std::size_t(1));
  CHECK(!engine.tick(1.0 / 60.0));
  CHECK(!engine.start(&error));
  CHECK(!engine.beginNewGame(&error));
  CHECK(!engine.launchGameplay(&error));
  CHECK(!engine.openSaveLoad(&error));
  CHECK(!engine.renderOverlay(sink, &error));
  CHECK(!engine.runStoryScript(
      "/Game/Bacchus/EventScript/Battle/CS_Battle_Glass_Selected", &error));
  CHECK(stt.finished());

  return outcome;
}

void testConfigFailureModes(const std::filesystem::path& temp_root,
                            const std::filesystem::path& repo_root) {
  std::printf("[test] config_failure_modes\n");

  // An engine that was never initialized rejects every flow entry point.
  RuntimeEngineConfig uninit_config;
  uninit_config.repo_root = repo_root.string();
  uninit_config.save_root = (temp_root / "uninit_save").string();
  RuntimeEngine uninit(std::move(uninit_config));
  std::string error;
  CHECK(!uninit.initialized());
  CHECK(!uninit.running());
  CHECK(uninit.currentState() == RuntimeFlowState::None);
  CHECK(!uninit.start(&error));
  CHECK(error.find("not initialized") != std::string::npos);
  CHECK(!uninit.tick(1.0 / 60.0));
  error.clear();
  CHECK(!uninit.beginNewGame(&error));
  CHECK(error.find("not initialized") != std::string::npos);
  error.clear();
  CHECK(!uninit.launchGameplay(&error));
  error.clear();
  CHECK(!uninit.openSaveLoad(&error));
  error.clear();
  CHECK(!uninit.runFullFlow(&error));
  error.clear();
  dg::ui::SoftwareQuadSink sink(320, 180);
  CHECK(!uninit.renderOverlay(sink, &error));
  CHECK(error.find("not initialized") != std::string::npos);
  error.clear();
  CHECK(!uninit.runStoryScript("/Game/Bacchus/EventScript/Battle/CS_Battle_Glass_Selected",
                               &error));
  CHECK(error.find("story runtime is not loaded") != std::string::npos);
  CHECK(!uninit.enter(RuntimeFlowState::None, "invalid", "none"));
  CHECK(!uninit.enter(RuntimeFlowState::Count, "invalid", "count"));
  CHECK(uninit.stateTelemetry().events().empty());
  uninit.shutdown();

  // Missing repository datasets: allow_missing_assets does not hide a broken
  // UI flow load; initialize() fails with a clear diagnostic.
  const std::filesystem::path empty_repo = temp_root / "empty_repo";
  std::error_code ec;
  std::filesystem::create_directories(empty_repo, ec);
  CHECK(!ec);
  RuntimeEngineConfig empty_config;
  empty_config.repo_root = empty_repo.string();
  empty_config.save_root = (temp_root / "empty_repo_save").string();
  empty_config.allow_missing_assets = true;
  empty_config.enable_persistence = false;
  RuntimeEngine empty_engine(std::move(empty_config));
  error.clear();
  CHECK(!empty_engine.initialize(&error));
  CHECK(!empty_engine.initialized());
  CHECK(error.find("ui widget catalog load failed") != std::string::npos);
  CHECK(!empty_engine.status().initialized);

  // Packaged PS4 contract: allow_missing_assets=false fails fast when the
  // converted .dgpack bundle root is absent.
  RuntimeEngineConfig strict_config;
  strict_config.repo_root = repo_root.string();
  strict_config.save_root = (temp_root / "strict_save").string();
  strict_config.asset_root = (temp_root / "no_assets").string();
  strict_config.allow_missing_assets = false;
  RuntimeEngine strict_engine(std::move(strict_config));
  error.clear();
  CHECK(!strict_engine.initialize(&error));
  CHECK(!strict_engine.initialized());
  CHECK(error.find("asset registry mount failed") != std::string::npos);
}

void testDirectModuleCrossChecks(const std::filesystem::path& repo_root,
                                 const ScriptedOutcome& run) {
  std::printf("[test] direct_module_cross_checks\n");

  // Boot status must equal an independent boot-slice run with the same options.
  dg::bootslice::BootSliceOptions boot_options;
  boot_options.repo_root = repo_root.string();
  boot_options.output_dir = (repo_root / "boot_slice_output").string();
  boot_options.fresh = false;
  boot_options.write_outputs = false;
  boot_options.replay_boot_flow = false;
  boot_options.skip_splash = true;
  boot_options.use_persistence_save = false;
  boot_options.system_language = "en";
  boot_options.max_ticks = dg::bootslice::kBootSliceDefaultMaxTicks;
  const dg::bootslice::BootSliceResult direct_boot =
      dg::bootslice::run_boot_slice(boot_options);
  CHECK(direct_boot.ok);
  CHECK(direct_boot.reached_title);
  CHECK_STR(run.boot_phase, direct_boot.final_phase);
  CHECK_STR(run.boot_phase, std::string("title"));
  CHECK_EQ(run.boot_ticks, direct_boot.ticks);
  CHECK_STR(run.boot_language, direct_boot.active_language);
  CHECK_STR(run.boot_logo_uri, direct_boot.logo_uri);

  // UI status at every stage must equal a direct WidgetCatalog/UiFlowRuntime.
  std::string ui_error;
  std::vector<std::string> direct_top_assets;
  std::vector<int> direct_stack_depths;
  const bool direct_ui_ok = directUiScenarioSequence(
      repo_root, &ui_error, &direct_top_assets, &direct_stack_depths);
  if (!direct_ui_ok) {
    std::printf("direct UI flow error: %s\n", ui_error.c_str());
  }
  CHECK(direct_ui_ok);
  CHECK_EQ(run.scenario_ids.size(), std::size_t(7));
  CHECK_EQ(direct_top_assets.size(), run.top_assets.size());
  CHECK_EQ(direct_stack_depths.size(), run.stack_depths.size());
  for (std::size_t i = 0; i < run.scenario_ids.size() && i < 7; ++i) {
    CHECK_STR(run.scenario_ids[i], std::string(kScriptedScenarios[i]));
    if (i < direct_top_assets.size()) {
      CHECK_STR(run.top_assets[i], direct_top_assets[i]);
      CHECK(!run.top_assets[i].empty());
    }
    if (i < direct_stack_depths.size()) {
      CHECK_EQ(run.stack_depths[i], direct_stack_depths[i]);
      CHECK(run.stack_depths[i] >= 1);
    }
  }

  // Gameplay round hash/counts must equal a direct MainGameSession scenario.
  const dg::gameplay::session::ScenarioResult direct_round =
      dg::gameplay::session::run_full_round_scenario();
  CHECK_EQ(direct_round.ticks, std::uint64_t(32));
  // p95-base golden: the recovered p20 bar rules / p16 search+scoring+FAM
  // produce 559 trace entries (hash 18ab32864d7c9869), matching
  // tests/gameplay/test_main_game_session_scenario.cpp. The p28-era 547 count
  // predates those merges; RuntimeEngine itself composes the p95 module and
  // must report exactly this p95 result.
  CHECK_EQ(direct_round.trace.size(), std::size_t(559));
  CHECK_STR(direct_round.trace_hash, std::string("18ab32864d7c9869"));
  CHECK_EQ(direct_round.visited_states.size(), std::size_t(15));
  CHECK_STR(direct_round.trace_hash, run.trace_hash);
  CHECK_STR(direct_round.name, std::string("full_round"));
}

void testDiskReloadAndLoseBranch(const std::filesystem::path& repo_root,
                                 const std::filesystem::path& temp_root,
                                 const ScriptedOutcome& first_run) {
  std::printf("[test] disk_reload_and_lose_branch\n");

  // Second engine instance over the same save root restores the DGRS profile.
  std::uint64_t fake_state_ns = 1'000'000'000ULL;
  RuntimeEngineConfig reload_config;
  reload_config.repo_root = repo_root.string();
  reload_config.save_root = first_run.save_root;
  reload_config.language = "en";
  reload_config.system_language = "en";
  reload_config.skip_splash = true;
  reload_config.write_boot_outputs = false;
  reload_config.allow_missing_assets = true;
  reload_config.state_clock = [&fake_state_ns]() -> std::uint64_t {
    fake_state_ns += 1'000'000ULL;
    return fake_state_ns;
  };
  std::uint64_t reload_overlay_calls = 0;
  reload_config.overlay_callback = [&reload_overlay_calls](
                                       double, RuntimeFlowState) {
    ++reload_overlay_calls;
  };

  RuntimeEngine reload(reload_config);
  std::string error;
  CHECK(reload.initialize(&error));
  if (!reload.initialized()) {
    std::printf("reload initialize error: %s\n", error.c_str());
    return;
  }
  const RuntimeEngineStatus& rst = reload.status();
  CHECK(rst.has_game_save);
  CHECK(rst.persistence_ready);
  CHECK(rst.persistence_loads >= 1);
  CHECK_STR(rst.save_root, first_run.save_root);

  // Direct transition helper accepts canonical states and rejects sentinels.
  CHECK(reload.enter(RuntimeFlowState::Pause, "manual_pause", "direct"));
  CHECK(reload.currentState() == RuntimeFlowState::Pause);
  CHECK(!reload.enter(RuntimeFlowState::None, "invalid", "none"));
  CHECK(!reload.enter(RuntimeFlowState::Count, "invalid", "count"));

  CHECK(reload.start(&error));
  CHECK(rst.boot_slice_ok);
  CHECK(rst.boot_reached_title);
  CHECK_STR(rst.boot_phase, std::string("title"));
  CHECK_EQ(rst.boot_ticks, first_run.boot_ticks);
  CHECK(reload.currentState() == RuntimeFlowState::Title);

  CHECK(reload.runFullFlow(&error));
  if (!error.empty()) {
    std::printf("reload runFullFlow error: %s\n", error.c_str());
  }
  CHECK(rst.gameplay_round_ran);
  CHECK_EQ(rst.gameplay_round_ticks, std::uint64_t(32));
  CHECK_EQ(rst.gameplay_visited_states, std::size_t(15));
  CHECK_STR(rst.gameplay_trace_hash, first_run.trace_hash);
  CHECK_STR(rst.search_last_result, std::string("win"));
  CHECK(rst.has_game_save);
  CHECK(rst.persistence_saves >= 3);
  CHECK(reload.currentState() == RuntimeFlowState::SaveLoad);
  CHECK(reload.stateTelemetry().fullFlowCovered());
  CHECK(reload.tick(1.0 / 60.0));
  CHECK_EQ(reload_overlay_calls, std::uint64_t(1));
  reload.shutdown();
  CHECK(!reload.initialized());
  CHECK(rst.shutdown);

  // Lose branch through the recovered SearchRuntime plus the default overlay
  // callback installed when config.overlay_callback is empty.
  const std::filesystem::path lose_save = temp_root / "lose" / "save";
  std::error_code ec;
  std::filesystem::remove_all(lose_save, ec);
  std::filesystem::create_directories(lose_save, ec);
  CHECK(!ec);

  std::uint64_t lose_clock_ns = 2'000'000'000ULL;
  RuntimeEngineConfig lose_config;
  lose_config.repo_root = repo_root.string();
  lose_config.save_root = lose_save.string();
  lose_config.language = "en";
  lose_config.system_language = "en";
  lose_config.skip_splash = true;
  lose_config.write_boot_outputs = false;
  lose_config.allow_missing_assets = true;
  lose_config.state_clock = [&lose_clock_ns]() -> std::uint64_t {
    lose_clock_ns += 1'000'000ULL;
    return lose_clock_ns;
  };

  RuntimeEngine lose(std::move(lose_config));
  error.clear();
  CHECK(lose.initialize(&error));
  if (!lose.initialized()) {
    std::printf("lose initialize error: %s\n", error.c_str());
    return;
  }
  const RuntimeEngineStatus& lst = lose.status();
  CHECK(lose.start(&error));
  CHECK(lose.beginNewGame(&error));
  CHECK(lose.launchGameplay(&error));
  CHECK(lose.openSearch(&error));
  CHECK(lst.search_active);
  CHECK(lose.completeSearch(false, &error));
  if (!error.empty()) {
    std::printf("completeSearch(false) error: %s\n", error.c_str());
  }
  CHECK(lose.currentState() == RuntimeFlowState::Result);
  // The engine reports the lose result through search_result_name() ("Lose");
  // note the win branch stores lowercase "win" (reported to the owner).
  CHECK_STR(lst.search_last_result, std::string("Lose"));
  CHECK(!lst.search_active);
  CHECK_STR(lst.ui_scenario, std::string("drink_result"));
  CHECK(lst.has_game_save);
  CHECK_EQ(lose.stateTelemetry().coverage(), std::uint64_t(6));
  CHECK_EQ(lose.tick(1.0 / 30.0), true);
  CHECK_EQ(lst.frames, std::uint64_t(1));
  CHECK_EQ(lst.overlay_callback_frames, std::uint64_t(1));
  CHECK_EQ(lst.overlay_rendered_frames, std::uint64_t(0));
  CHECK_EQ(lst.overlay_draw_calls, std::uint64_t(0));
  dg::ui::SoftwareQuadSink sink(640, 360);
  error.clear();
  CHECK(!lose.renderOverlay(sink, &error));
  CHECK(error.find("overlay render unavailable") != std::string::npos);
  CHECK_EQ(sink.draw_calls(), std::uint64_t(0));
  lose.shutdown();
  CHECK(!lose.initialized());
  CHECK(lst.shutdown);
  CHECK(lose.stateTelemetry().finished());
}

}  // namespace

int main() {
  std::setvbuf(stdout, nullptr, _IONBF, 0);
  const std::filesystem::path repo_root = DG_RUNTIME_ENGINE_HOST_REPO_ROOT;
  const std::filesystem::path temp_root =
      std::filesystem::temp_directory_path() / "dg_p28_runtime_engine_host_a17";
  std::error_code ec;
  std::filesystem::remove_all(temp_root, ec);
  std::filesystem::create_directories(temp_root, ec);
  CHECK(!ec);

  testConfigFailureModes(temp_root, repo_root);

  std::printf("[test] scripted_run_a (config.telemetry)\n");
  const ScriptedOutcome run_a =
      runScripted(repo_root, temp_root / "run_a" / "save",
                  temp_root / "run_a" / "telemetry.log", false);
  std::printf("[test] scripted_run_b (attachTelemetry after initialize)\n");
  const ScriptedOutcome run_b =
      runScripted(repo_root, temp_root / "run_b" / "save",
                  temp_root / "run_b" / "telemetry.log", true);

  // Deterministic across independent runs, save roots and telemetry binding
  // paths: every STATE/STATE_SUMMARY line and every observed counter matches.
  std::printf("[test] determinism_across_runs\n");
  CHECK_EQ(run_a.event_lines.size(), std::size_t(9));
  CHECK_EQ(run_b.event_lines.size(), std::size_t(9));
  CHECK_EQ(run_a.event_lines.size(), run_b.event_lines.size());
  for (std::size_t i = 0;
       i < run_a.event_lines.size() && i < run_b.event_lines.size(); ++i) {
    CHECK_STR(run_a.event_lines[i], run_b.event_lines[i]);
  }
  CHECK_STR(run_a.summary_line, run_b.summary_line);
  CHECK_STR(run_a.trace_hash, run_b.trace_hash);
  CHECK_EQ(run_a.boot_ticks, run_b.boot_ticks);
  CHECK_STR(run_a.boot_phase, run_b.boot_phase);
  CHECK_STR(run_a.boot_language, run_b.boot_language);
  CHECK_STR(run_a.boot_logo_uri, run_b.boot_logo_uri);
  CHECK_EQ(run_a.frames, run_b.frames);
  CHECK_EQ(run_a.overlay_states.size(), run_b.overlay_states.size());
  for (std::size_t i = 0;
       i < run_a.overlay_states.size() && i < run_b.overlay_states.size(); ++i) {
    CHECK_STR(run_a.overlay_states[i], run_b.overlay_states[i]);
  }
  CHECK_EQ(run_a.scenario_ids.size(), run_b.scenario_ids.size());
  CHECK_EQ(run_a.top_assets.size(), run_b.top_assets.size());
  CHECK_EQ(run_a.stack_depths.size(), run_b.stack_depths.size());

  testDirectModuleCrossChecks(repo_root, run_a);
  testDiskReloadAndLoseBranch(repo_root, temp_root, run_a);

  std::filesystem::remove_all(temp_root, ec);

  if (g_failures == 0) {
    std::printf("dg_ps4_runtime_engine_host_tests: PASS (%d checks)\n", g_checks);
    return 0;
  }
  std::printf("dg_ps4_runtime_engine_host_tests: %d failure(s) in %d checks\n",
              g_failures, g_checks);
  return 1;
}
