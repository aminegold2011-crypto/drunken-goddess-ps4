// Deterministic host tests for the s12 PS4 runtime entry facade
// (src/ps4_app/runtime_facade.h): startup phase ordering, telemetry milestone
// emission, reverse-order rollback on phase failure, frame loop termination,
// idempotent shutdown and lifecycle restart. No PS4 SDK headers are included;
// RuntimePorts is implemented by a recording test double.
#include <cstdint>
#include <cstdio>
#include <string>
#include <utility>
#include <vector>

#include "ps4_app/runtime_facade.h"

namespace {

using dg::core::StartupMilestone;
using dg::ps4app::RuntimeFacade;
using dg::ps4app::RuntimeFacadeOptions;
using dg::ps4app::RuntimePhase;
using dg::ps4app::RuntimePorts;

int g_failures = 0;

#define CHECK(condition)                                                     \
  do {                                                                       \
    if (!(condition)) {                                                      \
      ++g_failures;                                                          \
      std::printf("FAIL %s:%d: %s\n", __FILE__, __LINE__, #condition);       \
    }                                                                        \
  } while (false)

#define CHECK_EQ(actual, expected)                                           \
  do {                                                                       \
    const auto& actual_value = (actual);                                     \
    const auto& expected_value = (expected);                                 \
    if (!(actual_value == expected_value)) {                                 \
      ++g_failures;                                                          \
      std::printf("FAIL %s:%d: %s != %s\n", __FILE__, __LINE__, #actual,     \
                  #expected);                                                \
    }                                                                        \
  } while (false)

const char* milestone_name(StartupMilestone milestone) {
  switch (milestone) {
    case StartupMilestone::ProcessStart:
      return "process_start";
    case StartupMilestone::PlatformReady:
      return "platform_ready";
    case StartupMilestone::PackageReady:
      return "package_ready";
    case StartupMilestone::TitleReady:
      return "title_ready";
    case StartupMilestone::InteractiveReady:
      return "interactive_ready";
    case StartupMilestone::StartupComplete:
      return "startup_complete";
    case StartupMilestone::Count:
      return "count";
  }
  return "unknown";
}

struct FakePorts : RuntimePorts {
  std::vector<std::string> calls;
  std::vector<StartupMilestone> milestones;
  std::vector<double> step_deltas;

  // Per-phase failure injection: when non-empty the phase fails with this
  // detail after recording the call.
  std::string fail_platform;
  std::string fail_package;
  std::string fail_title;
  std::string fail_interactive;

  // Frame loop controls.
  double frame_delta = 1.0 / 60.0;
  std::uint64_t exit_after_steps = 0;  // 0 = never request exit

  std::uint64_t platform_calls = 0;
  std::uint64_t package_calls = 0;
  std::uint64_t title_calls = 0;
  std::uint64_t interactive_calls = 0;
  std::uint64_t begin_frame_calls = 0;
  std::uint64_t step_calls = 0;
  std::uint64_t shutdown_title_calls = 0;
  std::uint64_t shutdown_package_calls = 0;
  std::uint64_t shutdown_platform_calls = 0;

  bool initializePlatform(std::string* error) override {
    ++platform_calls;
    calls.push_back("initializePlatform");
    if (!fail_platform.empty()) {
      if (error != nullptr) *error = fail_platform;
      return false;
    }
    return true;
  }

  bool preparePackage(std::string* error) override {
    ++package_calls;
    calls.push_back("preparePackage");
    if (!fail_package.empty()) {
      if (error != nullptr) *error = fail_package;
      return false;
    }
    return true;
  }

  bool prepareTitle(std::string* error) override {
    ++title_calls;
    calls.push_back("prepareTitle");
    if (!fail_title.empty()) {
      if (error != nullptr) *error = fail_title;
      return false;
    }
    return true;
  }

  bool enterInteractive(std::string* error) override {
    ++interactive_calls;
    calls.push_back("enterInteractive");
    if (!fail_interactive.empty()) {
      if (error != nullptr) *error = fail_interactive;
      return false;
    }
    return true;
  }

  double beginFrame() override {
    ++begin_frame_calls;
    calls.push_back("beginFrame");
    return frame_delta;
  }

  void stepFrame(double deltaSeconds) override {
    ++step_calls;
    calls.push_back("stepFrame");
    step_deltas.push_back(deltaSeconds);
  }

  bool exitRequested() const override {
    return exit_after_steps != 0 && step_calls >= exit_after_steps;
  }

  void shutdownTitle() override {
    ++shutdown_title_calls;
    calls.push_back("shutdownTitle");
  }

  void shutdownPackage() override {
    ++shutdown_package_calls;
    calls.push_back("shutdownPackage");
  }

  void shutdownPlatform() override {
    ++shutdown_platform_calls;
    calls.push_back("shutdownPlatform");
  }
};

std::vector<std::string> milestones_as_strings(
    const std::vector<StartupMilestone>& milestones) {
  std::vector<std::string> out;
  out.reserve(milestones.size());
  for (const StartupMilestone milestone : milestones) {
    out.push_back(milestone_name(milestone));
  }
  return out;
}

void test_phase_names() {
  CHECK_EQ(std::string(dg::ps4app::runtimePhaseName(RuntimePhase::Idle)),
           std::string("idle"));
  CHECK_EQ(std::string(dg::ps4app::runtimePhaseName(RuntimePhase::Running)),
           std::string("running"));
  CHECK_EQ(std::string(dg::ps4app::runtimePhaseName(RuntimePhase::Shutdown)),
           std::string("shutdown"));
}

void test_successful_lifecycle() {
  FakePorts ports;
  RuntimeFacade facade;
  std::vector<StartupMilestone> milestones;
  facade.setMilestoneSink([&milestones](StartupMilestone milestone) {
    milestones.push_back(milestone);
  });

  CHECK_EQ(facade.phase(), RuntimePhase::Idle);
  CHECK(!facade.running());

  std::string error = "stale";
  CHECK(facade.start(ports, &error));
  CHECK(error.empty());
  CHECK_EQ(facade.phase(), RuntimePhase::Running);
  CHECK(facade.running());
  CHECK(facade.lastError().empty());

  const std::vector<std::string> startup_calls = {
      "initializePlatform", "preparePackage", "prepareTitle",
      "enterInteractive"};
  CHECK(ports.calls == startup_calls);

  const std::vector<std::string> expected_milestones = {
      "platform_ready", "package_ready",          "title_ready",
      "interactive_ready", "startup_complete"};
  CHECK(milestones_as_strings(milestones) == expected_milestones);

  // pump() runs beginFrame/stepFrame pairs and reports the executed count.
  ports.frame_delta = 0.25;
  const std::uint64_t pumped = facade.pump(ports, 3);
  CHECK_EQ(pumped, 3u);
  CHECK_EQ(facade.framesRun(), 3u);
  CHECK_EQ(ports.begin_frame_calls, 3u);
  CHECK_EQ(ports.step_calls, 3u);
  CHECK_EQ(ports.step_deltas.size(), 3u);
  for (double delta : ports.step_deltas) {
    CHECK_EQ(delta, 0.25);
  }
  CHECK_EQ(ports.calls.size(), startup_calls.size() + 6u);

  facade.shutdown(ports);
  CHECK_EQ(facade.phase(), RuntimePhase::Shutdown);
  CHECK(!facade.running());
  CHECK_EQ(ports.shutdown_title_calls, 1u);
  CHECK_EQ(ports.shutdown_package_calls, 1u);
  CHECK_EQ(ports.shutdown_platform_calls, 1u);
  // Reverse-order teardown.
  const std::size_t n = ports.calls.size();
  CHECK(n >= 3u);
  CHECK_EQ(ports.calls[n - 3], std::string("shutdownTitle"));
  CHECK_EQ(ports.calls[n - 2], std::string("shutdownPackage"));
  CHECK_EQ(ports.calls[n - 1], std::string("shutdownPlatform"));
  // Milestones were not emitted again during shutdown.
  CHECK_EQ(milestones.size(), expected_milestones.size());

  // Shutdown is idempotent and pump is a no-op outside Running.
  facade.shutdown(ports);
  CHECK_EQ(ports.shutdown_title_calls, 1u);
  CHECK_EQ(ports.shutdown_package_calls, 1u);
  CHECK_EQ(ports.shutdown_platform_calls, 1u);
  const std::uint64_t calls_before = ports.calls.size();
  CHECK_EQ(facade.pump(ports, 5), 0u);
  CHECK_EQ(ports.calls.size(), calls_before);
}

void test_platform_failure_rollback() {
  FakePorts ports;
  ports.fail_platform = "kernel init failed";
  RuntimeFacade facade;
  std::vector<StartupMilestone> milestones;
  facade.setMilestoneSink([&milestones](StartupMilestone milestone) {
    milestones.push_back(milestone);
  });

  std::string error;
  CHECK(!facade.start(ports, &error));
  CHECK_EQ(error, std::string("platform: kernel init failed"));
  CHECK_EQ(facade.lastError(), error);
  CHECK_EQ(facade.phase(), RuntimePhase::Shutdown);
  CHECK(!facade.running());
  CHECK(milestones.empty());
  CHECK_EQ(ports.package_calls, 0u);
  CHECK_EQ(ports.title_calls, 0u);
  CHECK_EQ(ports.interactive_calls, 0u);
  CHECK_EQ(ports.shutdown_title_calls, 0u);
  CHECK_EQ(ports.shutdown_package_calls, 0u);
  CHECK_EQ(ports.shutdown_platform_calls, 1u);
  const std::vector<std::string> expected = {"initializePlatform",
                                             "shutdownPlatform"};
  CHECK(ports.calls == expected);
}

void test_package_failure_rollback() {
  FakePorts ports;
  ports.fail_package = "manifest missing";
  RuntimeFacade facade;
  std::vector<StartupMilestone> milestones;
  facade.setMilestoneSink([&milestones](StartupMilestone milestone) {
    milestones.push_back(milestone);
  });

  std::string error;
  CHECK(!facade.start(ports, &error));
  CHECK_EQ(error, std::string("package: manifest missing"));
  CHECK_EQ(facade.phase(), RuntimePhase::Shutdown);
  const std::vector<std::string> expected_milestones = {"platform_ready"};
  CHECK(milestones_as_strings(milestones) == expected_milestones);
  CHECK_EQ(ports.title_calls, 0u);
  CHECK_EQ(ports.shutdown_title_calls, 0u);
  CHECK_EQ(ports.shutdown_package_calls, 1u);
  CHECK_EQ(ports.shutdown_platform_calls, 1u);
  const std::vector<std::string> expected_calls = {
      "initializePlatform", "preparePackage", "shutdownPackage",
      "shutdownPlatform"};
  CHECK(ports.calls == expected_calls);
}

void test_title_failure_rollback() {
  FakePorts ports;
  ports.fail_title = "renderer init failed";
  RuntimeFacade facade;
  std::vector<StartupMilestone> milestones;
  facade.setMilestoneSink([&milestones](StartupMilestone milestone) {
    milestones.push_back(milestone);
  });

  std::string error;
  CHECK(!facade.start(ports, &error));
  CHECK_EQ(error, std::string("title: renderer init failed"));
  const std::vector<std::string> expected_milestones = {"platform_ready",
                                                        "package_ready"};
  CHECK(milestones_as_strings(milestones) == expected_milestones);
  CHECK_EQ(ports.interactive_calls, 0u);
  CHECK_EQ(ports.shutdown_title_calls, 1u);
  CHECK_EQ(ports.shutdown_package_calls, 1u);
  CHECK_EQ(ports.shutdown_platform_calls, 1u);
  const std::vector<std::string> expected_calls = {
      "initializePlatform", "preparePackage", "prepareTitle", "shutdownTitle",
      "shutdownPackage",    "shutdownPlatform"};
  CHECK(ports.calls == expected_calls);
}

void test_interactive_failure_rollback() {
  FakePorts ports;
  ports.fail_interactive = "boot flow refused";
  RuntimeFacade facade;
  std::vector<StartupMilestone> milestones;
  facade.setMilestoneSink([&milestones](StartupMilestone milestone) {
    milestones.push_back(milestone);
  });

  std::string error;
  CHECK(!facade.start(ports, &error));
  CHECK_EQ(error, std::string("interactive: boot flow refused"));
  // InteractiveReady and StartupComplete must not be emitted on failure.
  const std::vector<std::string> expected_milestones = {
      "platform_ready", "package_ready", "title_ready"};
  CHECK(milestones_as_strings(milestones) == expected_milestones);
  CHECK_EQ(ports.shutdown_title_calls, 1u);
  CHECK_EQ(ports.shutdown_package_calls, 1u);
  CHECK_EQ(ports.shutdown_platform_calls, 1u);
  CHECK_EQ(facade.framesRun(), 0u);
}

void test_empty_failure_detail() {
  // Failing phase with an empty detail still reports the phase name.
  struct EmptyDetailPorts : FakePorts {
    bool preparePackage(std::string* error) override {
      ++package_calls;
      calls.push_back("preparePackage");
      if (error != nullptr) error->clear();
      return false;
    }
  } empty_ports;
  RuntimeFacade facade;
  std::string error = "stale";
  CHECK(!facade.start(empty_ports, &error));
  CHECK_EQ(error, std::string("package: failed"));
}

void test_pump_exit_requested_and_max_frames() {
  FakePorts ports;
  ports.exit_after_steps = 4;
  RuntimeFacade facade;
  std::string error;
  CHECK(facade.start(ports, &error));
  // maxFrames == 0 runs until exitRequested() becomes true (after 4 steps).
  CHECK_EQ(facade.pump(ports, 0), 4u);
  CHECK_EQ(facade.framesRun(), 4u);
  CHECK_EQ(ports.step_calls, 4u);
  facade.shutdown(ports);

  // maxFrames caps the loop even without exitRequested().
  FakePorts capped;
  RuntimeFacade capped_facade;
  CHECK(capped_facade.start(capped, &error));
  CHECK_EQ(capped_facade.pump(capped, 7), 7u);
  CHECK_EQ(capped_facade.framesRun(), 7u);
  CHECK_EQ(capped.step_calls, 7u);
  capped_facade.shutdown(capped);
}

void test_run_success_and_failure() {
  {
    FakePorts ports;
    ports.exit_after_steps = 5;
    RuntimeFacade facade;
    RuntimeFacadeOptions options;
    options.maxFrames = 0;
    std::string error;
    CHECK(facade.run(options, ports, &error));
    CHECK(error.empty());
    CHECK_EQ(ports.step_calls, 5u);
    CHECK_EQ(facade.framesRun(), 5u);
    CHECK_EQ(facade.phase(), RuntimePhase::Shutdown);
    CHECK_EQ(ports.shutdown_title_calls, 1u);
    CHECK_EQ(ports.shutdown_package_calls, 1u);
    CHECK_EQ(ports.shutdown_platform_calls, 1u);
  }
  {
    FakePorts ports;
    RuntimeFacade facade;
    RuntimeFacadeOptions options;
    options.maxFrames = 2;
    std::string error;
    CHECK(facade.run(options, ports, &error));
    CHECK_EQ(ports.step_calls, 2u);
    CHECK_EQ(facade.framesRun(), 2u);
    CHECK_EQ(facade.phase(), RuntimePhase::Shutdown);
  }
  {
    FakePorts ports;
    ports.fail_title = "no renderer";
    RuntimeFacade facade;
    RuntimeFacadeOptions options;
    options.maxFrames = 5;
    std::string error;
    CHECK(!facade.run(options, ports, &error));
    CHECK_EQ(error, std::string("title: no renderer"));
    CHECK_EQ(ports.step_calls, 0u);
    CHECK_EQ(facade.framesRun(), 0u);
    CHECK_EQ(ports.shutdown_title_calls, 1u);
    CHECK_EQ(ports.shutdown_package_calls, 1u);
    CHECK_EQ(ports.shutdown_platform_calls, 1u);
  }
}

void test_double_start_and_restart() {
  FakePorts ports;
  RuntimeFacade facade;
  std::string error;
  CHECK(facade.start(ports, &error));
  CHECK_EQ(ports.platform_calls, 1u);
  // Starting an already-running facade fails without touching the ports.
  CHECK(!facade.start(ports, &error));
  CHECK_EQ(error, std::string("runtime is already running"));
  CHECK_EQ(facade.lastError(), error);
  CHECK_EQ(ports.platform_calls, 1u);
  CHECK_EQ(ports.shutdown_platform_calls, 0u);
  CHECK_EQ(facade.phase(), RuntimePhase::Running);
  CHECK_EQ(facade.pump(ports, 2), 2u);

  facade.shutdown(ports);
  CHECK_EQ(facade.framesRun(), 2u);

  // A fresh start() after shutdown tears down and restarts the lifecycle.
  error = "stale";
  CHECK(facade.start(ports, &error));
  CHECK(error.empty());
  CHECK_EQ(facade.framesRun(), 0u);
  CHECK_EQ(ports.platform_calls, 2u);
  CHECK_EQ(ports.package_calls, 2u);
  CHECK_EQ(ports.title_calls, 2u);
  CHECK_EQ(ports.interactive_calls, 2u);
  CHECK_EQ(facade.phase(), RuntimePhase::Running);

  // Calling start() again while still running an abandoned lifecycle first
  // rolls the previous attempt back (shutdown hooks) then starts fresh.
  facade.shutdown(ports);
  CHECK_EQ(ports.shutdown_title_calls, 2u);
  CHECK_EQ(ports.shutdown_package_calls, 2u);
  CHECK_EQ(ports.shutdown_platform_calls, 2u);
}

void test_restart_after_abandoned_run() {
  FakePorts ports;
  RuntimeFacade facade;
  std::string error;
  CHECK(facade.start(ports, &error));
  CHECK_EQ(facade.pump(ports, 3), 3u);
  // Calling start() again while the previous lifecycle is still running is
  // rejected without tearing it down.
  CHECK(!facade.start(ports, &error));
  CHECK_EQ(error, std::string("runtime is already running"));
  CHECK_EQ(ports.shutdown_title_calls, 0u);
  CHECK_EQ(facade.framesRun(), 3u);
  facade.shutdown(ports);
  CHECK_EQ(ports.shutdown_title_calls, 1u);
  CHECK_EQ(ports.shutdown_package_calls, 1u);
  CHECK_EQ(ports.shutdown_platform_calls, 1u);
  // After shutdown, start() begins a fresh lifecycle from frame 0.
  error.clear();
  CHECK(facade.start(ports, &error));
  CHECK(error.empty());
  CHECK_EQ(facade.framesRun(), 0u);
  CHECK_EQ(ports.platform_calls, 2u);
  CHECK_EQ(ports.title_calls, 2u);
  facade.shutdown(ports);
  CHECK_EQ(ports.shutdown_title_calls, 2u);
  CHECK_EQ(ports.shutdown_package_calls, 2u);
  CHECK_EQ(ports.shutdown_platform_calls, 2u);
}

void test_milestone_sink_optional() {
  FakePorts ports;
  RuntimeFacade facade;
  // Without a sink, start/pump/shutdown still works (PS4 entry always sets
  // one, but the facade must not require it).
  std::string error;
  CHECK(facade.start(ports, &error));
  CHECK_EQ(facade.pump(ports, 1), 1u);
  facade.shutdown(ports);
  CHECK_EQ(facade.phase(), RuntimePhase::Shutdown);
  // The sink is captured when set and stays valid across restarts.
  std::vector<StartupMilestone> milestones;
  facade.setMilestoneSink([&milestones](StartupMilestone milestone) {
    milestones.push_back(milestone);
  });
  CHECK(facade.start(ports, &error));
  facade.shutdown(ports);
  CHECK_EQ(milestones.size(), 5u);
}

}  // namespace

int main() {
  test_phase_names();
  test_successful_lifecycle();
  test_platform_failure_rollback();
  test_package_failure_rollback();
  test_title_failure_rollback();
  test_interactive_failure_rollback();
  test_empty_failure_detail();
  test_pump_exit_requested_and_max_frames();
  test_run_success_and_failure();
  test_double_start_and_restart();
  test_restart_after_abandoned_run();
  test_milestone_sink_optional();

  if (g_failures != 0) {
    std::printf("dg_ps4_app_tests: %d failure(s)\n", g_failures);
    return 1;
  }
  std::printf("dg_ps4_app_tests: all checks passed\n");
  return 0;
}
