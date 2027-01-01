// p91 host test for the PS4 entry flow driver and real state telemetry.
//
// ps4_entry.cpp itself is PS4-only (DG_TARGET_PS4 + OpenOrbis/GNM). This host
// test exercises the same recovery sequence against the p28 RuntimeEngine:
// engine.start() reaches boot -> title, then each presented frame advances
// exactly one recovered transition (title -> menu -> bar -> search -> result ->
// pause -> settings -> save_load) via engine.tick() and the transition APIs,
// with the state observer bound to a real dg::core::AppTelemetry log file.
// It asserts all nine canonical RuntimeFlowState values are visited in order
// and that the telemetry log contains exactly 9 STATE records plus one
// STATE_SUMMARY with coverage=9/9 missing=none.
//
// No PS4 SDK headers are included; host converted .dgpack bundles are absent
// in the source checkout so the test mirrors the engine unit test's
// allow_missing_assets=true host setting. Optional argv[1] keeps the generated
// telemetry log at that path for evidence capture.
#include <chrono>
#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>
#include <system_error>

#include "core/app_telemetry.h"
#include "core/telemetry.h"
#include "ps4_app/runtime_engine.h"

#ifndef DG_PS4_ENTRY_TEST_REPO_ROOT
#define DG_PS4_ENTRY_TEST_REPO_ROOT "."
#endif

namespace {

int g_failures = 0;

void reportFailure(const char* file, int line, const char* expression) {
  ++g_failures;
  std::printf("FAIL %s:%d: %s\n", file, line, expression);
}

#define CHECK(expr)                                 \
  do {                                              \
    if (!(expr)) {                                  \
      reportFailure(__FILE__, __LINE__, #expr);     \
    }                                               \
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

std::string read_file(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  std::ostringstream buffer;
  buffer << in.rdbuf();
  return buffer.str();
}

int count_prefix(const std::string& text, const std::string& needle) {
  int count = 0;
  std::size_t pos = 0;
  while ((pos = text.find(needle, pos)) != std::string::npos) {
    ++count;
    pos += needle.size();
  }
  return count;
}

}  // namespace

int main(int argc, char** argv) {
  using dg::ps4app::RuntimeEngine;
  using dg::ps4app::RuntimeEngineConfig;
  using dg::ps4app::RuntimeFlowState;

  std::printf("[test] entry_real_flow_with_app_telemetry\n");
  std::string explicit_log_path;
  if (argc > 1 && argv[1] != nullptr && argv[1][0] != '\0') {
    explicit_log_path = argv[1];
  }

  const auto stamp =
      std::chrono::steady_clock::now().time_since_epoch().count();
  const std::filesystem::path tmp_root =
      std::filesystem::temp_directory_path() /
      ("dg_p91_entry_flow_" + std::to_string(stamp));
  std::error_code ec;
  std::filesystem::create_directories(tmp_root, ec);
  CHECK(!ec);
  const std::string save_root = (tmp_root / "save_root").generic_string();
  {
    std::error_code mk_ec;
    std::filesystem::create_directories(save_root, mk_ec);
    CHECK(!mk_ec);
  }
  const std::string telemetry_path =
      explicit_log_path.empty()
          ? (tmp_root / "entry_telemetry.log").generic_string()
          : explicit_log_path;

  dg::core::AppTelemetryOptions telemetry_options;
  telemetry_options.enabled = true;
  telemetry_options.log_file_path = telemetry_path;
  telemetry_options.echo_to_stderr = false;
  telemetry_options.echo_sink = nullptr;
  telemetry_options.install_fatal_handler = false;
  telemetry_options.attach_logger = false;
  dg::core::AppTelemetry telemetry;
  std::string error;
  CHECK(telemetry.initialize(telemetry_options, nullptr, &error));
  CHECK(telemetry.enabled());
  CHECK(telemetry.log_file_open());

  RuntimeEngineConfig config;
  config.repo_root = DG_PS4_ENTRY_TEST_REPO_ROOT;
  config.save_root = save_root;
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
  // Same explicit observer shape as the PS4 entry: the real UI is drawn by
  // the ports GNM overlay callback, so the engine's internal software overlay
  // stays inactive.
  config.overlay_callback = [](double, RuntimeFlowState) {};

  RuntimeEngine engine(std::move(config));
  engine.attachTelemetry(telemetry.telemetry());
  CHECK(engine.initialize(&error));
  if (!engine.initialized()) {
    std::printf("initialize error: %s\n", error.c_str());
    telemetry.shutdown();
    return 1;
  }
  CHECK(engine.start(&error));
  if (!engine.running()) {
    std::printf("start error: %s\n", error.c_str());
    telemetry.shutdown();
    return 1;
  }
  CHECK(engine.currentState() == RuntimeFlowState::Title);
  CHECK_STR(dg::ps4app::runtimeFlowStateName(engine.currentState()),
            std::string("title"));
  CHECK(engine.stateTelemetry().coverage() == 2);
  CHECK(engine.stateTelemetry().visited(RuntimeFlowState::Boot));
  CHECK(engine.stateTelemetry().visited(RuntimeFlowState::Title));

  // One presented frame per recovered screen: tick the engine, then advance
  // the flow after presentation. Frame 1 draws title then enters menu, ...,
  // frame 7 draws settings then enters save_load, frame 8 draws save_load and
  // completes the flow.
  for (int frame = 1; frame <= 8; ++frame) {
    CHECK(engine.tick(1.0 / 60.0));
    std::string step_error;
    bool step_ok = true;
    switch (frame) {
      case 1:
        step_ok = engine.beginNewGame(&step_error);
        break;
      case 2:
        step_ok = engine.launchGameplay(&step_error);
        break;
      case 3:
        step_ok = engine.openSearch(&step_error);
        break;
      case 4:
        step_ok = engine.completeSearch(true, &step_error);
        break;
      case 5:
        step_ok = engine.pauseGame(&step_error);
        break;
      case 6:
        step_ok = engine.openSettings(&step_error);
        break;
      case 7:
        step_ok = engine.openSaveLoad(&step_error);
        break;
      case 8:
        step_ok = engine.currentState() == RuntimeFlowState::SaveLoad;
        break;
      default:
        step_ok = false;
        break;
    }
    CHECK(step_ok);
    if (!step_ok) {
      std::printf("frame %d step failed: %s\n", frame, step_error.c_str());
      break;
    }
  }
  CHECK(engine.status().frames == 8);
  CHECK(engine.status().overlay_callback_frames == 8);
  CHECK(engine.currentState() == RuntimeFlowState::SaveLoad);
  CHECK(engine.stateTelemetry().fullFlowCovered());
  CHECK(engine.stateTelemetry().coverage() == 9);
  CHECK_STR(engine.stateTelemetry().missingStates(), std::string("none"));
  const RuntimeFlowState expected_states[] = {
      RuntimeFlowState::Boot,     RuntimeFlowState::Title,
      RuntimeFlowState::Menu,     RuntimeFlowState::Bar,
      RuntimeFlowState::Search,   RuntimeFlowState::Result,
      RuntimeFlowState::Pause,    RuntimeFlowState::Settings,
      RuntimeFlowState::SaveLoad,
  };
  for (const RuntimeFlowState state : expected_states) {
    CHECK(engine.stateTelemetry().visits(state) == 1);
  }

  engine.finishStateTelemetry();
  CHECK(engine.stateTelemetry().finished());
  const std::string summary_line = engine.stateTelemetry().summaryLine();
  CHECK(summary_line.rfind("STATE_SUMMARY transitions=9 coverage=9/9 "
                           "missing=none current=save_load frame=8 "
                           "elapsed_ms=",
                           0) == 0);
  CHECK(summary_line.size() >
        std::string("STATE_SUMMARY transitions=9 coverage=9/9 "
                    "missing=none current=save_load frame=8 elapsed_ms=")
            .size());
  const std::string expected_visits =
      " visits=boot:1,title:1,menu:1,bar:1,search:1,result:1,"
      "pause:1,settings:1,save_load:1";
  CHECK(summary_line.size() > expected_visits.size() &&
        summary_line.compare(summary_line.size() - expected_visits.size(),
                             expected_visits.size(), expected_visits) == 0);
  engine.shutdown();
  telemetry.flush();
  telemetry.shutdown();

  const std::string log_text = read_file(telemetry_path);
  CHECK(count_prefix(log_text, " telemetry: STATE ") == 9);
  CHECK(count_prefix(log_text, " telemetry: STATE_SUMMARY ") == 1);
  const char* ordered_names[] = {
      "name=boot ",   "name=title ",  "name=menu ",    "name=bar ",
      "name=search ", "name=result ", "name=pause ",   "name=settings ",
      "name=save_load ",
  };
  std::size_t cursor = 0;
  for (const char* needle : ordered_names) {
    const std::size_t pos = log_text.find(needle, cursor);
    CHECK(pos != std::string::npos);
    if (pos != std::string::npos) {
      cursor = pos + 1;
    }
  }
  CHECK(log_text.find("STATE_SUMMARY transitions=9 coverage=9/9 missing=none "
                      "current=save_load") != std::string::npos);

  if (explicit_log_path.empty()) {
    std::error_code rm_ec;
    std::filesystem::remove_all(tmp_root, rm_ec);
  }

  if (g_failures == 0) {
    std::printf("dg_ps4_entry_real_flow_tests: PASS log=%s\n",
                telemetry_path.c_str());
    return 0;
  }
  std::printf("dg_ps4_entry_real_flow_tests: %d failure(s)\n", g_failures);
  return 1;
}
