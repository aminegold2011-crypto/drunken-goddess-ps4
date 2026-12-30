// p28 helper (agent-55): independent RuntimeEngine acceptance trace test.
//
// Drives the public dg::ps4app::RuntimeEngine API exactly as the PS4 entry
// (p91) is expected to: a real dg::core::Telemetry observer bound through
// RuntimeEngineConfig::telemetry with a real telemetry log file, deterministic
// state clock, one overlay callback per tick, the full nine-state flow and
// shutdown. It then reads the real telemetry log file back from disk and
// asserts the STATE / STATE_SUMMARY contract that
// tools/ps4/p28/agent55/verify_runtime_engine.py state-audit validates.
//
// Set DG_P28_AGENT55_TRACE_LOG to keep the real telemetry log at that path
// (used to capture reports/evidence/p28-agent55/runtime_engine_state.log);
// otherwise the log is written to a temporary directory and removed.
//
// No PS4 SDK headers are included and no files are written into the repo.
#include "ps4_app/runtime_engine.h"

#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>
#include <system_error>
#include <vector>

#include "core/telemetry.h"

#ifndef DG_P28_TRACE_REPO_ROOT
#define DG_P28_TRACE_REPO_ROOT "."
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

#define CHECK(expr)                             \
  do {                                          \
    if (!(expr)) {                              \
      reportFailure(__FILE__, __LINE__, #expr); \
    }                                           \
  } while (false)

#define CHECK_EQ(actual, expected)                                 \
  do {                                                             \
    const auto& a_ = (actual);                                     \
    const auto& e_ = (expected);                                   \
    if (!(a_ == e_)) {                                             \
      reportFailure(__FILE__, __LINE__, #actual " == " #expected); \
    }                                                              \
  } while (false)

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

std::string readFile(const std::filesystem::path& path) {
  std::ifstream stream(path, std::ios::binary);
  if (!stream) {
    return {};
  }
  return std::string((std::istreambuf_iterator<char>(stream)),
                     std::istreambuf_iterator<char>());
}

std::string readEnv(const char* name) {
#if defined(_MSC_VER)
  char* value = nullptr;
  std::size_t length = 0;
  if (_dupenv_s(&value, &length, name) != 0 || value == nullptr) {
    return {};
  }
  std::string result(value);
  std::free(value);
  return result;
#else
  const char* value = std::getenv(name);
  return value == nullptr ? std::string() : std::string(value);
#endif
}

}  // namespace

int main() {
  const std::filesystem::path repo_root = DG_P28_TRACE_REPO_ROOT;
  const std::filesystem::path temp_root =
      std::filesystem::temp_directory_path() / "dg_p28_agent55_engine_trace";
  std::error_code ec;
  std::filesystem::remove_all(temp_root, ec);
  std::filesystem::create_directories(temp_root, ec);
  CHECK(!ec);

  const std::string keep_log = readEnv("DG_P28_AGENT55_TRACE_LOG");
  const bool persist_log = !keep_log.empty();
  const std::filesystem::path trace_log_path =
      persist_log ? std::filesystem::path(keep_log)
                  : temp_root / "telemetry.log";
  if (persist_log) {
    std::filesystem::create_directories(trace_log_path.parent_path(), ec);
    ec.clear();
    std::filesystem::remove(trace_log_path, ec);
    ec.clear();
  }

  std::uint64_t telemetry_ns = 5'000'000'000ULL;
  dg::core::TelemetryConfig telemetry_config;
  telemetry_config.log_file_path = trace_log_path.string();
  telemetry_config.create_log_directory = true;
  telemetry_config.ring_capacity = 64;
  telemetry_config.clock.monotonic_nanos = [&telemetry_ns]() -> std::uint64_t {
    telemetry_ns += 1'000'000ULL;
    return telemetry_ns;
  };
  telemetry_config.clock.wall_time = []() {
    return std::chrono::system_clock::time_point(
        std::chrono::seconds(1700000000));
  };
  dg::core::Telemetry telemetry(telemetry_config);
  CHECK(telemetry.log_file_open());

  std::uint64_t state_ns = 1'000'000'000ULL;
  std::uint64_t overlay_frames = 0;
  std::vector<RuntimeFlowState> overlay_states;

  RuntimeEngineConfig config;
  config.repo_root = repo_root.string();
  config.save_root = (temp_root / "save").string();
  config.language = "en";
  config.system_language = "en";
  config.telemetry = &telemetry;
  config.state_clock = [&state_ns]() -> std::uint64_t {
    state_ns += 16'000'000ULL;
    return state_ns;
  };
  config.overlay_callback = [&overlay_frames, &overlay_states](
                                 double delta_seconds, RuntimeFlowState state) {
    (void)delta_seconds;
    ++overlay_frames;
    overlay_states.push_back(state);
  };

  RuntimeEngine engine(config);
  std::string error;
  CHECK(engine.initialize(&error));
  CHECK(engine.initialized());
  CHECK(!engine.running());
  if (!engine.initialized()) {
    std::printf("initialize error: %s\n", error.c_str());
    return 1;
  }

  CHECK(engine.start(&error));
  CHECK(engine.running());
  CHECK(engine.currentState() == RuntimeFlowState::Title);
  CHECK(engine.tick(1.0 / 60.0));
  CHECK(engine.tick(1.0 / 60.0));

  CHECK(engine.beginNewGame(&error));
  CHECK(engine.launchGameplay(&error));
  CHECK(engine.openSearch(&error));
  CHECK(engine.completeSearch(true, &error));
  CHECK(engine.pauseGame(&error));
  CHECK(engine.openSettings(&error));
  CHECK(engine.openSaveLoad(&error));
  CHECK(engine.tick(1.0 / 60.0));
  CHECK(engine.tick(1.0 / 60.0));

  const RuntimeEngineStatus& status = engine.status();
  CHECK_EQ(status.ui_screen_count, std::size_t(18));
  CHECK_EQ(status.ui_scenario_count, std::size_t(28));
  CHECK_EQ(status.ui_rule_count, std::size_t(72));
  CHECK_EQ(status.story_script_count, std::size_t(126));
  CHECK_EQ(status.audio_cue_count, std::size_t(100));
  CHECK_EQ(status.video_movie_count, std::size_t(85));
  CHECK(status.boot_slice_ok);
  CHECK(status.boot_reached_title);
  CHECK(status.gameplay_round_ran);
  CHECK_EQ(status.gameplay_round_ticks, std::uint64_t(32));
  CHECK_EQ(status.gameplay_visited_states, std::size_t(15));
  CHECK_EQ(status.gameplay_trace_hash.size(), std::size_t(16));
  CHECK(status.search_started);
  CHECK(status.persistence_ready);
  CHECK(status.persistence_saves >= 2);
  CHECK(status.persistence_loads >= 2);
  CHECK_EQ(status.overlay_callback_frames, overlay_frames);
  CHECK_EQ(overlay_frames, std::uint64_t(4));
  CHECK_EQ(overlay_states.size(), std::size_t(4));
  if (overlay_states.size() == 4) {
    CHECK(overlay_states[0] == RuntimeFlowState::Title);
    CHECK(overlay_states[1] == RuntimeFlowState::Title);
    CHECK(overlay_states[2] == RuntimeFlowState::SaveLoad);
    CHECK(overlay_states[3] == RuntimeFlowState::SaveLoad);
  }

  const auto& state_telemetry = engine.stateTelemetry();
  CHECK_EQ(state_telemetry.events().size(), std::size_t(9));
  CHECK_EQ(state_telemetry.transitions(), std::uint64_t(9));
  CHECK_EQ(state_telemetry.coverage(), std::uint64_t(9));
  CHECK(state_telemetry.fullFlowCovered());
  CHECK(state_telemetry.current() == RuntimeFlowState::SaveLoad);
  CHECK(!state_telemetry.finished());

  engine.shutdown();
  CHECK(!engine.initialized());
  CHECK(!engine.running());
  CHECK(state_telemetry.finished());
  CHECK_EQ(state_telemetry.events().size(), std::size_t(9));

  // Read the real telemetry log file written by dg::core::Telemetry.
  const std::string log_text = readFile(trace_log_path);
  CHECK(!log_text.empty());
  CHECK_EQ(countOccurrences(log_text, "telemetry: STATE "), std::size_t(9));
  CHECK_EQ(countOccurrences(log_text, "STATE_SUMMARY transitions=9 coverage=9/9"),
           std::size_t(1));
  CHECK(log_text.find("STATE_SUMMARY transitions=9 coverage=9/9 missing=none "
                      "current=save_load") != std::string::npos);
  CHECK(log_text.find("visits=boot:1,title:1,menu:1,bar:1,search:1,result:1,"
                      "pause:1,settings:1,save_load:1") != std::string::npos);
  const char* state_names[] = {"boot", "title", "menu", "bar",
                               "search", "result", "pause", "settings",
                               "save_load"};
  for (int index = 0; index < 9; ++index) {
    const std::string expected =
        "STATE seq=" + std::to_string(index + 1) + " name=" + state_names[index];
    CHECK(log_text.find(expected) != std::string::npos);
  }

  if (!persist_log) {
    std::filesystem::remove_all(temp_root, ec);
  }

  if (g_failures == 0) {
    std::printf("dg_ps4_runtime_engine_trace_tests: PASS trace=%s\n",
                trace_log_path.string().c_str());
    return 0;
  }
  std::printf("dg_ps4_runtime_engine_trace_tests: %d failure(s)\n", g_failures);
  return 1;
}
