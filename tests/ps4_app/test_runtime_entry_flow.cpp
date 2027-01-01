// Host tests for the p91/p92 PS4 runtime entry wiring:
//   * src/ps4_app/runtime_entry_flow.{h,cpp} - maps fresh DualShock 4 /
//     ReplayRuntimeInput logical action edges onto the RuntimeEngine
//     transition methods for all nine canonical flow states
//     (Boot -> Title -> Menu -> Bar -> Search -> Result -> Pause -> Settings
//     -> SaveLoad).
//   * the real RuntimeEngine + AppTelemetry + RuntimeStateTelemetry binding
//     used by ps4_entry.cpp, producing the on-disk telemetry log with nine
//     STATE records and one STATE_SUMMARY record (coverage=9/9).
//
// No PS4 SDK headers are included. The checkout has no converted .dgpack
// texture bundles, so allow_missing_assets=true records those diagnostics in
// RuntimeEngineStatus::notes; every state transition itself runs the real
// recovered modules (boot slice, WidgetCatalog/UiFlowRuntime, EventScript,
// MainGameSession round, SearchRuntime, PersistenceService, CueController,
// VideoService and InputManager).
#include "ps4_app/runtime_entry_flow.h"

#include <cstddef>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <initializer_list>
#include <sstream>
#include <string>
#include <system_error>
#include <utility>

#include "core/app_telemetry.h"
#include "core/log.h"
#include "input/input_manager.hpp"
#include "ps4_app/runtime_engine.h"
#include "ps4_app/runtime_state_telemetry.h"

#ifndef DG_RUNTIME_ENTRY_REPO_ROOT
#define DG_RUNTIME_ENTRY_REPO_ROOT "."
#endif

namespace {

using dg::input::FrameState;
using dg::input::LogicalAction;
using dg::ps4app::EntryFlowCommand;
using dg::ps4app::RuntimeEngine;
using dg::ps4app::RuntimeEngineConfig;
using dg::ps4app::RuntimeEngineStatus;
using dg::ps4app::RuntimeFlowState;
using dg::ps4app::RuntimeStateEvent;
using dg::ps4app::RuntimeStateTelemetry;
using dg::ps4app::dispatchEntryFlowInput;
using dg::ps4app::runtimeFlowStateName;
using dg::ps4app::selectEntryFlowCommand;

int g_failures = 0;

void reportFailure(const char* file, int line, const char* expression) {
  ++g_failures;
  std::printf("FAIL %s:%d: %s\n", file, line, expression);
}

#define CHECK(expr)                              \
  do {                                           \
    if (!(expr)) {                               \
      reportFailure(__FILE__, __LINE__, #expr);  \
    }                                            \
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

FrameState edge(std::initializer_list<LogicalAction> actions) {
  FrameState state;
  for (const LogicalAction action : actions) {
    state.actions[dg::input::logical_action_index(action)].just_pressed = true;
  }
  return state;
}

void checkMapping(RuntimeFlowState state, const FrameState& input,
                  EntryFlowCommand expected) {
  const EntryFlowCommand actual = selectEntryFlowCommand(state, input);
  if (actual != expected) {
    reportFailure(__FILE__, __LINE__, "selectEntryFlowCommand mapping");
    std::printf("  state: %s\n", runtimeFlowStateName(state));
  }
}

void testCommandMapping() {
  const FrameState idle;
  const FrameState confirm = edge({LogicalAction::Confirm});
  const FrameState cancel = edge({LogicalAction::Cancel});
  const FrameState menu = edge({LogicalAction::Menu});
  const FrameState tab_right = edge({LogicalAction::TabRight});
  const FrameState up = edge({LogicalAction::Up});

  checkMapping(RuntimeFlowState::Boot, confirm, EntryFlowCommand::None);
  checkMapping(RuntimeFlowState::None, confirm, EntryFlowCommand::None);
  checkMapping(RuntimeFlowState::Title, idle, EntryFlowCommand::None);
  checkMapping(RuntimeFlowState::Title, confirm, EntryFlowCommand::BeginNewGame);
  checkMapping(RuntimeFlowState::Title, cancel, EntryFlowCommand::Quit);
  checkMapping(RuntimeFlowState::Menu, confirm, EntryFlowCommand::LaunchGameplay);
  checkMapping(RuntimeFlowState::Menu, cancel, EntryFlowCommand::Quit);
  checkMapping(RuntimeFlowState::Bar, confirm, EntryFlowCommand::OpenSearch);
  checkMapping(RuntimeFlowState::Bar, menu, EntryFlowCommand::PauseGame);
  checkMapping(RuntimeFlowState::Bar, cancel, EntryFlowCommand::Quit);
  checkMapping(RuntimeFlowState::Search, confirm,
               EntryFlowCommand::CompleteSearchWin);
  checkMapping(RuntimeFlowState::Search, cancel, EntryFlowCommand::Quit);
  checkMapping(RuntimeFlowState::Result, confirm, EntryFlowCommand::PauseGame);
  checkMapping(RuntimeFlowState::Result, cancel, EntryFlowCommand::Quit);
  checkMapping(RuntimeFlowState::Pause, confirm, EntryFlowCommand::OpenSettings);
  checkMapping(RuntimeFlowState::Pause, menu, EntryFlowCommand::OpenSettings);
  checkMapping(RuntimeFlowState::Pause, cancel, EntryFlowCommand::Quit);
  checkMapping(RuntimeFlowState::Settings, confirm,
               EntryFlowCommand::OpenSaveLoad);
  checkMapping(RuntimeFlowState::Settings, tab_right,
               EntryFlowCommand::OpenSaveLoad);
  checkMapping(RuntimeFlowState::Settings, cancel, EntryFlowCommand::Quit);
  checkMapping(RuntimeFlowState::SaveLoad, confirm, EntryFlowCommand::Quit);
  checkMapping(RuntimeFlowState::SaveLoad, cancel, EntryFlowCommand::Quit);
  checkMapping(RuntimeFlowState::SaveLoad, menu, EntryFlowCommand::Quit);
  checkMapping(RuntimeFlowState::Title, up, EntryFlowCommand::None);
}

bool readLogFile(const std::filesystem::path& path, std::string* out) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    return false;
  }
  std::ostringstream buffer;
  buffer << in.rdbuf();
  *out = buffer.str();
  return true;
}

std::size_t countOccurrences(const std::string& text, const std::string& needle) {
  std::size_t count = 0;
  std::size_t pos = 0;
  while ((pos = text.find(needle, pos)) != std::string::npos) {
    ++count;
    pos += needle.size();
  }
  return count;
}

void testEngineFlow(const std::filesystem::path& telemetry_log) {
  const std::filesystem::path repo_root = DG_RUNTIME_ENTRY_REPO_ROOT;
  const std::filesystem::path save_root =
      std::filesystem::temp_directory_path() / "dg_p92_entry_flow_tests";
  std::error_code ec;
  std::filesystem::remove_all(save_root, ec);
  std::filesystem::create_directories(save_root, ec);
  CHECK(!ec);
  std::filesystem::remove(telemetry_log, ec);
  std::filesystem::create_directories(telemetry_log.parent_path(), ec);

  dg::core::AppTelemetry app_telemetry;
  dg::core::AppTelemetryOptions telemetry_options;
  telemetry_options.enabled = true;
  telemetry_options.log_file_path = telemetry_log.string();
  telemetry_options.echo_to_stderr = false;
  telemetry_options.install_fatal_handler = false;
  telemetry_options.attach_logger = false;
  std::string telemetry_error;
  CHECK(app_telemetry.initialize(telemetry_options, nullptr, &telemetry_error));
  CHECK(app_telemetry.enabled());
  CHECK(app_telemetry.log_file_open());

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
  config.telemetry = app_telemetry.telemetry();

  std::uint64_t overlay_frames = 0;
  config.overlay_callback = [&overlay_frames](double, RuntimeFlowState) {
    ++overlay_frames;
  };

  RuntimeEngine engine(std::move(config));
  engine.attachTelemetry(app_telemetry.telemetry());

  std::string error;
  CHECK(engine.initialize(&error));
  if (!engine.initialized()) {
    std::printf("initialize error: %s\n", error.c_str());
    app_telemetry.shutdown();
    return;
  }
  const RuntimeEngineStatus& initialized_status = engine.status();
  CHECK(initialized_status.ui_loaded);
  CHECK(initialized_status.story_loaded);
  CHECK(initialized_status.persistence_ready);
  CHECK(initialized_status.video_manifest_loaded);

  CHECK(engine.start(&error));
  if (!engine.running()) {
    std::printf("start error: %s\n", error.c_str());
    app_telemetry.shutdown();
    return;
  }
  CHECK(engine.status().boot_slice_ok);
  CHECK(engine.status().boot_reached_title);
  CHECK(engine.currentState() == RuntimeFlowState::Title);

  // One presented frame through the entry bridge equals: dispatch the polled
  // input state (the ports accessor) into the engine, then tick the engine
  // once, which invokes the engine overlay callback.
  bool exit_requested = false;
  std::uint64_t frames = 0;
  auto present = [&](const FrameState& input) {
    const bool ok =
        dispatchEntryFlowInput(engine, input, &exit_requested, &error);
    if (!ok) {
      reportFailure(__FILE__, __LINE__, "dispatchEntryFlowInput");
      std::printf("  error: %s\n", error.c_str());
    }
    CHECK(engine.tick(1.0 / 60.0));
    ++frames;
  };

  // Title frame with idle input stays on Title; the confirm edge starts a new
  // game (Title -> Menu).
  present(FrameState{});
  CHECK(engine.currentState() == RuntimeFlowState::Title);
  CHECK(!exit_requested);

  const FrameState confirm = edge({LogicalAction::Confirm});
  present(confirm);
  CHECK(engine.currentState() == RuntimeFlowState::Menu);
  present(confirm);
  CHECK(engine.currentState() == RuntimeFlowState::Bar);
  present(confirm);
  CHECK(engine.currentState() == RuntimeFlowState::Search);
  present(confirm);
  CHECK(engine.currentState() == RuntimeFlowState::Result);
  present(confirm);
  CHECK(engine.currentState() == RuntimeFlowState::Pause);
  present(confirm);
  CHECK(engine.currentState() == RuntimeFlowState::Settings);
  present(confirm);
  CHECK(engine.currentState() == RuntimeFlowState::SaveLoad);
  CHECK(!exit_requested);

  // Cancel on SaveLoad requests shutdown without leaving the recovered state.
  present(edge({LogicalAction::Cancel}));
  CHECK(exit_requested);
  CHECK(engine.currentState() == RuntimeFlowState::SaveLoad);

  const RuntimeEngineStatus& status = engine.status();
  CHECK(status.frames == frames);
  CHECK(status.overlay_callback_frames == frames);
  CHECK(overlay_frames == frames);
  CHECK(status.gameplay_round_ran);
  CHECK(status.search_started);
  CHECK(status.persistence_saves >= 2);
  CHECK(status.persistence_loads >= 1);

  const RuntimeStateTelemetry& state_telemetry = engine.stateTelemetry();
  const RuntimeFlowState expected_states[] = {
      RuntimeFlowState::Boot,     RuntimeFlowState::Title,
      RuntimeFlowState::Menu,     RuntimeFlowState::Bar,
      RuntimeFlowState::Search,   RuntimeFlowState::Result,
      RuntimeFlowState::Pause,    RuntimeFlowState::Settings,
      RuntimeFlowState::SaveLoad,
  };
  CHECK_EQ(state_telemetry.events().size(), std::size_t(9));
  for (std::size_t i = 0; i < 9 && i < state_telemetry.events().size(); ++i) {
    const RuntimeStateEvent& event = state_telemetry.events()[i];
    CHECK(event.state == expected_states[i]);
    CHECK_EQ(event.sequence, static_cast<std::uint64_t>(i + 1));
    CHECK_EQ(event.coverage, static_cast<std::uint64_t>(i + 1));
    CHECK_EQ(event.visits, std::uint64_t(1));
  }
  CHECK(state_telemetry.fullFlowCovered());
  CHECK_STR(state_telemetry.missingStates(), std::string("none"));
  CHECK(state_telemetry.current() == RuntimeFlowState::SaveLoad);

  engine.finishStateTelemetry();
  engine.shutdown();
  CHECK(state_telemetry.finished());
  CHECK(state_telemetry.summaryLine().rfind(
            "STATE_SUMMARY transitions=9 coverage=9/9 missing=none", 0) == 0);
  app_telemetry.flush();
  app_telemetry.shutdown();

  // The telemetry log written through AppTelemetry must contain the nine real
  // STATE records and exactly one STATE_SUMMARY record.
  std::string log_text;
  CHECK(readLogFile(telemetry_log, &log_text));
  CHECK_EQ(countOccurrences(log_text, "telemetry: STATE seq="), std::size_t(9));
  CHECK_EQ(countOccurrences(log_text, "STATE_SUMMARY transitions=9 coverage=9/9"),
           std::size_t(1));
  CHECK(log_text.find("name=boot ") != std::string::npos);
  CHECK(log_text.find("name=title ") != std::string::npos);
  CHECK(log_text.find("name=save_load ") != std::string::npos);
  CHECK(log_text.find("missing=none current=save_load") != std::string::npos);

  std::filesystem::remove_all(save_root, ec);
}

}  // namespace

int main(int argc, char** argv) {
  testCommandMapping();
  const std::filesystem::path telemetry_log =
      argc > 1 && argv[1] != nullptr && argv[1][0] != '\0'
          ? std::filesystem::path(argv[1])
          : std::filesystem::temp_directory_path() /
                "dg_p92_entry_flow_telemetry.log";
  testEngineFlow(telemetry_log);

  if (g_failures == 0) {
    std::printf("dg_ps4_runtime_entry_flow_tests: PASS (telemetry log: %s)\n",
                telemetry_log.string().c_str());
    return 0;
  }
  std::printf("dg_ps4_runtime_entry_flow_tests: %d failure(s)\n", g_failures);
  return 1;
}
