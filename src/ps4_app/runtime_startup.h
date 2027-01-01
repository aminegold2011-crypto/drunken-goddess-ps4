// PS4 entry startup order recorder + host-testable startup sequencer (fix02).
//
// The p95 candidate called RuntimeFacade::start() (which emits the
// StartupComplete milestone) before RuntimeEngine::initialize()/start(), so
// the startup telemetry claimed completion before the recovered engine had
// even mounted assets or run the boot slice. The corrected entry order is:
//
//   engine.initialize  (mount shared assets once, load recovered modules)
//   engine.start       (recovered boot slice -> Title)
//   facade.start       (platform -> package -> title -> interactive, emits
//                       PlatformReady/PackageReady/TitleReady/InteractiveReady/
//                       StartupComplete)
//   frame loop         (facade.pump)
//
// This module is portable (no PS4 headers): the PS4 entry uses the recorder
// and runStartupSequence() to enforce + emit the order as an INIT telemetry
// record, and host tests drive the same functions to assert the order and
// telemetry content.
#pragma once

#include <cstddef>
#include <cstdint>
#include <functional>
#include <string>
#include <string_view>
#include <vector>

namespace dg::core {
class Telemetry;
}

namespace dg::ps4app {

// Ordered startup steps. Enum values are stable for telemetry/test checks.
enum class StartupStep : std::uint8_t {
  EngineInitialize = 0,
  EngineStart,
  FacadeStart,
  Count,
};

constexpr std::size_t kStartupStepCount =
    static_cast<std::size_t>(StartupStep::Count);

// Canonical names: "engine.initialize", "engine.start", "facade.start".
const char* startupStepName(StartupStep step) noexcept;

// Returns true when `name` matches a canonical step name.
bool parseStartupStep(std::string_view name, StartupStep* out) noexcept;

struct StartupOrderEvent {
  StartupStep step = StartupStep::EngineInitialize;
  // 1-based global record position (sequence across all steps).
  std::uint32_t sequence = 0;
};

// Records startup steps in the order they actually ran.
class StartupOrderRecorder {
 public:
  void record(StartupStep step);
  void clear();

  const std::vector<StartupOrderEvent>& events() const noexcept {
    return events_;
  }
  bool empty() const noexcept { return events_.empty(); }
  bool recorded(StartupStep step) const noexcept;
  // Sequence position (1-based) of the first occurrence of `step`, or 0 when
  // the step was never recorded.
  std::uint32_t sequenceOf(StartupStep step) const noexcept;

  // True only when all three steps were recorded and both engine.initialize
  // and engine.start ran before facade.start.
  bool engineBeforeFacade() const noexcept;
  bool engineStartAfterInitialize() const noexcept;

  // "engine.initialize=1,engine.start=2,facade.start=3" (unrecorded steps are
  // "name=0").
  std::string orderLine() const;
  // "ok" or a semicolon-separated list of violations such as
  // "facade.start recorded before engine.initialize".
  std::string verdict() const;

  // Single-line telemetry record body:
  // "order=engine.initialize=1,engine.start=2,facade.start=3
  //  engine_before_facade=1 engine_start_after_initialize=1 verdict=ok"
  std::string telemetryMessage() const;

 private:
  std::vector<StartupOrderEvent> events_;
};

// Emits one telemetry record (LogLevel::Info, category "INIT") with the
// recorder's telemetryMessage() when telemetry is non-null. Returns the
// message whether or not a telemetry instance was supplied.
std::string emitStartupOrderTelemetry(const StartupOrderRecorder& recorder,
                                      dg::core::Telemetry* telemetry);

// Runs the required startup order and returns true only when every step
// succeeded. The recorder receives each step immediately before it runs, and
// an INIT telemetry record is emitted after the sequence finishes (success or
// failure) so the log always shows the observed order and verdict.
//
// The engine steps run before the facade; the caller constructs the PS4 ports
// inside startFacade (after engine.initialize exposed the shared asset
// registry) so preparePackage adopts the engine's registry without a second
// mount. On failure *error carries "<step>: <detail>".
bool runStartupSequence(StartupOrderRecorder& recorder,
                        const std::function<bool(std::string*)>& initializeEngine,
                        const std::function<bool(std::string*)>& startEngine,
                        const std::function<bool(std::string*)>& startFacade,
                        dg::core::Telemetry* telemetry, std::string* error);

}  // namespace dg::ps4app
