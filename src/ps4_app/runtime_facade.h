// PS4 runtime entry facade (task s12).
//
// Host-testable startup/teardown state machine shared with the PS4 entry
// point. The facade owns no SDK/PS4 headers and is built on every target; the
// concrete PS4 wiring lives in ps4_runtime_ports.cpp (compiled only when
// DG_TARGET_PS4 is set) and ps4_entry.cpp (the PS4 `drunken_goddess` main()).
//
// Lifecycle (each phase is rolled back in reverse order on failure):
//   initializePlatform -> PlatformReady
//   preparePackage     -> PackageReady   (asset registry, persistence)
//   prepareTitle       -> TitleReady     (renderer, audio, input, video)
//   enterInteractive   -> InteractiveReady -> StartupComplete
//   frame loop: beginFrame() -> stepFrame(dt) until exitRequested()/maxFrames
//   shutdownTitle -> shutdownPackage -> shutdownPlatform
//
// A phase shutdown hook is called whenever the matching initialize/prepare/
// enter method was attempted, including a failed attempt, so partially
// initialized resources can be released. Hooks must be idempotent.
#pragma once

#include <cstdint>
#include <functional>
#include <string>

#include "core/telemetry.h"

namespace dg::ps4app {

enum class RuntimePhase : std::uint8_t {
  Idle = 0,    // not started yet (or never started)
  Running,     // startup complete, frame loop may pump
  Shutdown,    // teardown ran at least once
};

// "idle", "running" or "shutdown".
const char* runtimePhaseName(RuntimePhase phase) noexcept;

struct RuntimeFacadeOptions {
  // 0 runs until RuntimePorts::exitRequested() becomes true. On PS4 the
  // runtime shell normally runs until the system terminates the process.
  std::uint64_t maxFrames = 0;
};

// Narrow port contract implemented by the PS4 runtime ports (and by host test
// doubles). All methods are called on the entry thread.
class RuntimePorts {
 public:
  virtual ~RuntimePorts() = default;

  // Startup phases in order. Returning false aborts startup and sets *error
  // (optional) with the phase-specific detail.
  virtual bool initializePlatform(std::string* error) = 0;
  virtual bool preparePackage(std::string* error) = 0;
  virtual bool prepareTitle(std::string* error) = 0;
  virtual bool enterInteractive(std::string* error) = 0;

  // Frame loop hooks. beginFrame() is called once per iteration before
  // stepFrame() and returns the delta seconds for that frame (PS4 ports pace
  // to 60 Hz here).
  virtual double beginFrame() { return 1.0 / 60.0; }
  virtual void stepFrame(double deltaSeconds) = 0;
  virtual bool exitRequested() const = 0;

  // Reverse-order teardown. Called only for attempted phases; must tolerate
  // partially initialized state and be idempotent.
  virtual void shutdownTitle() {}
  virtual void shutdownPackage() {}
  virtual void shutdownPlatform() {}
};

class RuntimeFacade {
 public:
  // Receives PlatformReady, PackageReady, TitleReady, InteractiveReady and
  // StartupComplete in order when startup succeeds. ProcessStart is emitted by
  // the entry point before telemetry begins (it belongs to AppTelemetry).
  using MilestoneSink = std::function<void(dg::core::StartupMilestone)>;

  RuntimeFacade() = default;
  ~RuntimeFacade();

  RuntimeFacade(const RuntimeFacade&) = delete;
  RuntimeFacade& operator=(const RuntimeFacade&) = delete;

  void setMilestoneSink(MilestoneSink sink);

  // Runs startup phases; on failure tears down every attempted phase and
  // returns false with *error = "<phase>: <detail>". Calling start() again
  // after a completed shutdown begins a fresh lifecycle.
  bool start(RuntimePorts& ports, std::string* error = nullptr);

  // Runs up to maxFrames iterations (0 = until ports.exitRequested()). Returns
  // the number of frame steps executed. No-op unless phase() == Running.
  std::uint64_t pump(RuntimePorts& ports, std::uint64_t maxFrames = 0);

  // Tears down attempted phases in reverse order. Idempotent.
  void shutdown(RuntimePorts& ports);

  // start() + pump(options.maxFrames) + shutdown(). Shutdown always runs when
  // start() completed or partially completed. Returns true only when startup
  // succeeded.
  bool run(RuntimeFacadeOptions options, RuntimePorts& ports,
           std::string* error = nullptr);

  RuntimePhase phase() const noexcept { return phase_; }
  bool running() const noexcept { return phase_ == RuntimePhase::Running; }
  std::uint64_t framesRun() const noexcept { return frames_run_; }
  const std::string& lastError() const noexcept { return last_error_; }

 private:
  void emit(dg::core::StartupMilestone milestone);

  MilestoneSink milestone_sink_;
  RuntimePhase phase_ = RuntimePhase::Idle;
  bool platform_attempted_ = false;
  bool package_attempted_ = false;
  bool title_attempted_ = false;
  std::uint64_t frames_run_ = 0;
  std::string last_error_;
};

}  // namespace dg::ps4app
