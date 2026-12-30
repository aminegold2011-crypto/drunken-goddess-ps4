// p91 host entry-flow contract test (helper agent-1).
//
// Mirrors the wiring ps4_entry.cpp performs on PS4: bind AppTelemetry to the
// real RuntimeEngine, start the recovered boot flow (Boot -> Title), drive the
// canonical real-flow transitions with per-frame engine tick + overlay
// callback and assert the STATE / STATE_SUMMARY telemetry written through the
// real dg::core::Telemetry log file:
//
//   Boot -> Title -> Menu -> Bar -> Search -> Result -> Pause -> Settings ->
//   SaveLoad
//
// Also verifies:
//   * the recovered modules behind each transition actually ran (boot slice,
//     UI flow over extracted layouts, story ScriptVm, MainGameSession full
//     round, SearchRuntime, DGRS persistence save/load, assets/audio/video/
//     input readiness);
//   * renderOverlay() reports an explicit error and draws nothing when the
//     converted dgpack/font bundles are absent (no synthetic fallback);
//   * initialize() fails closed when allow_missing_assets=false and the asset
//     root has no bundles (PS4 packaged mode, no silent service shell);
//   * finishStateTelemetry()/shutdown() emit exactly one STATE_SUMMARY and
//     are idempotent.
//
// Host-only: no PS4 SDK headers are included. Optional argv[1] copies the
// captured telemetry log to that path (for verify_p91_entry.py telemetry).
#include "ps4_app/runtime_engine.h"

#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <memory>
#include <sstream>
#include <string>
#include <system_error>
#include <utility>
#include <vector>

#include "core/app_telemetry.h"
#include "core/log.h"
#include "core/telemetry.h"
#include "ui/software_quad_sink.h"

#ifndef DG_PS4_ENTRY_FLOW_REPO_ROOT
#define DG_PS4_ENTRY_FLOW_REPO_ROOT "."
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
    if (a_ != e_) {                                                    \
      reportFailure(__FILE__, __LINE__, #actual " == " #expected);     \
      std::printf("  actual:   [%s]\n  expected: [%s]\n", a_.c_str(),  \
                  e_.c_str());                                         \
    }                                                                  \
  } while (false)

class TempDir {
 public:
  explicit TempDir(const std::string& tag) {
    const auto stamp =
        std::chrono::steady_clock::now().time_since_epoch().count();
    path_ = std::filesystem::temp_directory_path() /
            ("dg_p91_entry_flow_" + tag + "_" + std::to_string(stamp));
    std::error_code ec;
    std::filesystem::create_directories(path_, ec);
  }
  ~TempDir() {
    std::error_code ec;
    std::filesystem::remove_all(path_, ec);
  }
  std::string file(const std::string& name) const {
    return (path_ / name).generic_string();
  }

 private:
  std::filesystem::path path_;
};

bool file_exists(const std::string& path) {
  std::error_code ec;
  return std::filesystem::is_regular_file(std::filesystem::path(path), ec);
}

std::string read_text_file(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    return {};
  }
  std::ostringstream buffer;
  buffer << in.rdbuf();
  return buffer.str();
}

bool has_note_prefix(const std::vector<std::string>& notes,
                     const std::string& prefix) {
  for (const std::string& note : notes) {
    if (note.rfind(prefix, 0) == 0) {
      return true;
    }
  }
  return false;
}

struct TelemetryRecord {
  std::string raw;
};

std::vector<TelemetryRecord> extract_lines_containing(const std::string& text,
                                                      const std::string& needle) {
  std::vector<TelemetryRecord> out;
  std::size_t start = 0;
  while (start < text.size()) {
    std::size_t end = text.find('\n', start);
    if (end == std::string::npos) {
      end = text.size();
    }
    std::string line = text.substr(start, end - start);
    if (!line.empty() && line.back() == '\r') {
      line.pop_back();
    }
    if (line.find(needle) != std::string::npos) {
      out.push_back({line});
    }
    if (end == text.size()) {
      break;
    }
    start = end + 1;
  }
  return out;
}

}  // namespace

int main(int argc, char** argv) {
  std::printf("[test] ps4_entry_real_flow_contract\n");

  const std::filesystem::path repo_root = DG_PS4_ENTRY_FLOW_REPO_ROOT;
  const TempDir tmp("p91");
  const std::string save_root = tmp.file("save_root");
  const std::string missing_assets = tmp.file("missing_assets");
  const std::string telemetry_path = tmp.file("telemetry.log");

  // ---- AppTelemetry: the same hook ps4_entry.cpp installs ----------------
  auto logger = std::make_shared<dg::core::Logger>(dg::core::LogLevel::Info);
  dg::core::AppTelemetry telemetry;
  dg::core::AppTelemetryOptions telemetry_options;
  telemetry_options.enabled = true;
  telemetry_options.log_file_path = telemetry_path;
  telemetry_options.echo_to_stderr = false;
  std::string error;
  CHECK(telemetry.initialize(telemetry_options, logger, &error));
  CHECK(telemetry.enabled());
  CHECK(telemetry.log_file_open());
  dg::core::set_default_logger(logger);

  std::string log_text;
  {
    // ---- RuntimeEngine wiring (PS4 entry config shape) -------------------
    RuntimeEngineConfig config;
    config.repo_root = repo_root.generic_string();
    config.save_root = save_root;
    // Deliberately empty bundle root: the source checkout carries no
    // converted dgpack/font pages, so the engine must record explicit
    // diagnostics and renderOverlay() must fail instead of drawing a
    // black frame or synthetic fallback.
    config.asset_root = missing_assets;
    config.language = "en";
    config.system_language = "en";
    config.viewport_width = 1920;
    config.viewport_height = 1080;
    config.skip_splash = true;
    config.write_boot_outputs = false;
    config.allow_missing_assets = true;

    std::uint64_t overlay_ticks = 0;
    RuntimeFlowState last_overlay_state = RuntimeFlowState::None;
    double overlay_seconds = 0.0;
    config.overlay_callback = [&overlay_ticks, &last_overlay_state,
                               &overlay_seconds](
                                  double delta_seconds,
                                  RuntimeFlowState state) {
      ++overlay_ticks;
      overlay_seconds += delta_seconds;
      last_overlay_state = state;
    };

    RuntimeEngine engine(std::move(config));
    CHECK(!engine.initialized());
    CHECK(!engine.running());
    // ps4_entry.cpp binds AppTelemetry's Telemetry instance to the engine.
    engine.attachTelemetry(telemetry.telemetry());

    error.clear();
    CHECK(engine.initialize(&error));
    if (!engine.initialized()) {
      std::printf("initialize error: %s\n", error.c_str());
      return 1;
    }

    const RuntimeEngineStatus& booted_status = engine.status();
    CHECK(booted_status.initialized);
    CHECK(!booted_status.boot_slice_ok);  // start() runs the boot slice
    CHECK(booted_status.ui_loaded);
    CHECK_EQ(booted_status.ui_screen_count, std::size_t(18));
    CHECK_EQ(booted_status.ui_scenario_count, std::size_t(28));
    CHECK_EQ(booted_status.ui_rule_count, std::size_t(72));
    CHECK(booted_status.story_loaded);
    CHECK(booted_status.persistence_ready);
    CHECK(booted_status.audio_manifest_loaded);
    CHECK_EQ(booted_status.audio_cue_count, std::size_t(100));
    CHECK(booted_status.video_manifest_loaded);
    CHECK_EQ(booted_status.video_movie_count, std::size_t(85));
    CHECK(booted_status.input_ready);
    CHECK(!booted_status.overlay_real_assets);
    CHECK(has_note_prefix(booted_status.notes, "assets:"));
    CHECK(has_note_prefix(booted_status.notes, "textures:"));

    // start(): real BootFlow Boot -> Title.
    error.clear();
    CHECK(engine.start(&error));
    if (!engine.running()) {
      std::printf("start error: %s\n", error.c_str());
      return 1;
    }
    CHECK(engine.currentState() == RuntimeFlowState::Title);
    CHECK(engine.status().boot_slice_ok);
    if (!engine.status().boot_slice_ok) {
      std::printf("boot_error: [%s] boot_phase: [%s]\n",
                  engine.status().boot_error.c_str(),
                  engine.status().boot_phase.c_str());
    }
    CHECK_STR(engine.status().boot_phase, std::string("title"));
    CHECK(engine.status().boot_reached_title);
    CHECK(engine.status().boot_ticks > 0);

    auto tick_frame = [&engine](RuntimeFlowState expected) {
      const bool ok = engine.tick(1.0 / 60.0);
      CHECK(ok);
      CHECK(engine.currentState() == expected);
    };
    tick_frame(RuntimeFlowState::Title);
    CHECK_EQ(overlay_ticks, std::uint64_t(1));
    CHECK(last_overlay_state == RuntimeFlowState::Title);
    CHECK_EQ(engine.status().frames, std::uint64_t(1));

    // Real transitions through the recovered modules, one frame each.
    error.clear();
    CHECK(engine.beginNewGame(&error));
    tick_frame(RuntimeFlowState::Menu);

    CHECK(engine.launchGameplay(&error));
    tick_frame(RuntimeFlowState::Bar);

    CHECK(engine.openSearch(&error));
    tick_frame(RuntimeFlowState::Search);

    CHECK(engine.completeSearch(true, &error));
    tick_frame(RuntimeFlowState::Result);

    CHECK(engine.pauseGame(&error));
    tick_frame(RuntimeFlowState::Pause);

    CHECK(engine.openSettings(&error));
    tick_frame(RuntimeFlowState::Settings);

    CHECK(engine.openSaveLoad(&error));
    tick_frame(RuntimeFlowState::SaveLoad);

    if (!error.empty()) {
      std::printf("flow transition error: %s\n", error.c_str());
    }
    CHECK_EQ(overlay_ticks, std::uint64_t(8));
    CHECK(last_overlay_state == RuntimeFlowState::SaveLoad);
    CHECK_EQ(engine.status().frames, std::uint64_t(8));

    // Recovered subsystems behind the transitions really ran.
    const RuntimeEngineStatus& status = engine.status();
    CHECK(status.gameplay_round_ran);
    CHECK_EQ(status.gameplay_round_ticks, std::uint64_t(32));
    CHECK_EQ(status.gameplay_visited_states, std::size_t(15));
    CHECK_EQ(status.gameplay_trace_hash.size(), std::size_t(16));
    CHECK(status.search_started);
    CHECK(status.search_last_result == "win" ||
          status.search_last_result == "Win");
    CHECK(status.search_events > 0);
    CHECK(status.persistence_saves >= 2);
    CHECK(status.persistence_loads >= 1);
    CHECK(status.has_game_save);
    CHECK(file_exists(status.save_root + "/save/profile.sav"));

    // Exactly nine canonical states, in order, with 9/9 coverage.
    const auto& state_telemetry = engine.stateTelemetry();
    CHECK_EQ(state_telemetry.transitions(), std::uint64_t(9));
    CHECK_EQ(state_telemetry.coverage(), std::uint64_t(9));
    CHECK_STR(state_telemetry.missingStates(), std::string("none"));
    CHECK(state_telemetry.current() == RuntimeFlowState::SaveLoad);
    CHECK(state_telemetry.fullFlowCovered());
    CHECK(!state_telemetry.finished());

    // Recovered EventScript executes through ScriptVm/RuntimeAdapter.
    error.clear();
    CHECK(engine.runStoryScript(
        "/Game/Bacchus/EventScript/Battle/CS_Battle_Glass_Selected", &error));
    CHECK_EQ(engine.status().story_scripts_run, std::uint64_t(1));
    CHECK(engine.status().story_last_error.empty());

    // Without converted font/dgpack bundles renderOverlay() must fail with an
    // explicit error and issue zero draws (no silent fallback rendering).
    dg::ui::SoftwareQuadSink sink(1920, 1080);
    error.clear();
    const bool rendered = engine.renderOverlay(sink, &error);
    CHECK(!rendered);
    CHECK(error.find("overlay render unavailable") != std::string::npos);
    CHECK_EQ(sink.draw_calls(), std::uint64_t(0));
    CHECK_EQ(engine.status().overlay_rendered_frames, std::uint64_t(0));

    // finishStateTelemetry()/shutdown() emit exactly one STATE_SUMMARY and
    // are safe to call twice.
    engine.finishStateTelemetry();
    CHECK(engine.stateTelemetry().finished());
    engine.finishStateTelemetry();
    CHECK(engine.stateTelemetry().finished());
    const std::string summary = engine.stateTelemetry().summaryLine();
    CHECK(summary.rfind(
              "STATE_SUMMARY transitions=9 coverage=9/9 missing=none "
              "current=save_load",
              0) == 0);
    CHECK_EQ(engine.stateTelemetry().events().size(), std::size_t(9));

    engine.shutdown();
    CHECK(!engine.initialized());
    CHECK(!engine.running());
    CHECK(engine.status().shutdown);
    engine.shutdown();
    CHECK(!engine.tick(1.0 / 60.0));
    error.clear();
    CHECK(!engine.start(&error));
  }

  // ---- Fail-closed initialize (packaged PS4 mode) ------------------------
  {
    RuntimeEngineConfig strict;
    strict.repo_root = repo_root.generic_string();
    strict.save_root = tmp.file("strict_save_root");
    strict.asset_root = missing_assets;
    strict.allow_missing_assets = false;
    RuntimeEngine strict_engine(std::move(strict));
    std::string strict_error;
    const bool ok = strict_engine.initialize(&strict_error);
    CHECK(!ok);
    CHECK(!strict_engine.initialized());
    CHECK(strict_error.find("asset registry mount failed") !=
          std::string::npos);
  }

  dg::core::set_default_logger(nullptr);
  telemetry.flush();
  telemetry.shutdown();

  // ---- Telemetry log contract (as verify_p91_entry.py parses it) ---------
  log_text = read_text_file(telemetry_path);
  CHECK(!log_text.empty());
  std::vector<TelemetryRecord> state_records =
      extract_lines_containing(log_text, "STATE seq=");
  std::vector<TelemetryRecord> summary_records =
      extract_lines_containing(log_text, "STATE_SUMMARY transitions=");
  std::vector<TelemetryRecord> all_state_marker =
      extract_lines_containing(log_text, " STATE ");
  CHECK_EQ(all_state_marker.size(), state_records.size());
  CHECK_EQ(state_records.size(), std::size_t(9));
  CHECK_EQ(summary_records.size(), std::size_t(1));

  const char* expected_names[] = {"boot",     "title",   "menu",
                                  "bar",      "search",  "result",
                                  "pause",    "settings", "save_load"};
  const char* required_fields[] = {"seq=", "name=", "prev=", "trigger=",
                                   "detail=", "frame=", "elapsed_ms=",
                                   "dwell_ms=", "visits=", "coverage="};
  for (std::size_t i = 0; i < state_records.size() && i < 9; ++i) {
    const std::string& line = state_records[i].raw;
    CHECK(line.find("STATE seq=" + std::to_string(i + 1) + " name=" +
                    expected_names[i]) != std::string::npos);
    CHECK(line.find("coverage=" + std::to_string(i + 1) + "/9") !=
          std::string::npos);
    CHECK(line.find("visits=1") != std::string::npos);
    for (const char* field : required_fields) {
      if (line.find(field) == std::string::npos) {
        reportFailure(__FILE__, __LINE__, field);
      }
    }
  }
  if (summary_records.size() == 1) {
    const std::string& line = summary_records[0].raw;
    CHECK(line.find("transitions=9") != std::string::npos);
    CHECK(line.find("coverage=9/9") != std::string::npos);
    CHECK(line.find("missing=none") != std::string::npos);
    CHECK(line.find("current=save_load") != std::string::npos);
  }

  if (argc > 1 && argv[1] != nullptr && argv[1][0] != '\0') {
    std::ofstream out(argv[1], std::ios::binary | std::ios::trunc);
    out.write(log_text.data(), static_cast<std::streamsize>(log_text.size()));
    out.close();
    if (!out) {
      reportFailure(__FILE__, __LINE__, "copy telemetry log");
    } else {
      std::printf("[entry-flow] telemetry log: %s (%zu bytes)\n", argv[1],
                  log_text.size());
    }
  }

  if (g_failures == 0) {
    std::printf(
        "[entry-flow] PASS states=9/9 order="
        "boot>title>menu>bar>search>result>pause>settings>save_load "
        "state_records=%zu summary_records=%zu\n",
        state_records.size(), summary_records.size());
    return 0;
  }
  std::printf("dg_ps4_entry_flow_tests: %d failure(s)\n", g_failures);
  return 1;
}
