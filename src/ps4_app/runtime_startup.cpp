#include "ps4_app/runtime_startup.h"

#include <utility>

#include "core/telemetry.h"

namespace dg::ps4app {

const char* startupStepName(StartupStep step) noexcept {
  switch (step) {
    case StartupStep::EngineInitialize:
      return "engine.initialize";
    case StartupStep::EngineStart:
      return "engine.start";
    case StartupStep::FacadeStart:
      return "facade.start";
    case StartupStep::Count:
      break;
  }
  return "unknown";
}

bool parseStartupStep(std::string_view name, StartupStep* out) noexcept {
  if (out == nullptr) {
    return false;
  }
  if (name == "engine.initialize") {
    *out = StartupStep::EngineInitialize;
    return true;
  }
  if (name == "engine.start") {
    *out = StartupStep::EngineStart;
    return true;
  }
  if (name == "facade.start") {
    *out = StartupStep::FacadeStart;
    return true;
  }
  return false;
}

void StartupOrderRecorder::record(StartupStep step) {
  StartupOrderEvent event;
  event.step = step;
  event.sequence = static_cast<std::uint32_t>(events_.size() + 1);
  events_.push_back(event);
}

void StartupOrderRecorder::clear() { events_.clear(); }

bool StartupOrderRecorder::recorded(StartupStep step) const noexcept {
  for (const StartupOrderEvent& event : events_) {
    if (event.step == step) {
      return true;
    }
  }
  return false;
}

std::uint32_t StartupOrderRecorder::sequenceOf(StartupStep step) const noexcept {
  for (const StartupOrderEvent& event : events_) {
    if (event.step == step) {
      return event.sequence;
    }
  }
  return 0;
}

bool StartupOrderRecorder::engineStartAfterInitialize() const noexcept {
  const std::uint32_t init = sequenceOf(StartupStep::EngineInitialize);
  const std::uint32_t start = sequenceOf(StartupStep::EngineStart);
  return init != 0 && start != 0 && init < start;
}

bool StartupOrderRecorder::engineBeforeFacade() const noexcept {
  const std::uint32_t init = sequenceOf(StartupStep::EngineInitialize);
  const std::uint32_t start = sequenceOf(StartupStep::EngineStart);
  const std::uint32_t facade = sequenceOf(StartupStep::FacadeStart);
  return init != 0 && start != 0 && facade != 0 && init < facade &&
         start < facade;
}

std::string StartupOrderRecorder::orderLine() const {
  std::string line;
  for (std::size_t i = 0; i < kStartupStepCount; ++i) {
    const StartupStep step = static_cast<StartupStep>(i);
    if (!line.empty()) {
      line += ",";
    }
    line += startupStepName(step);
    line += "=";
    line += std::to_string(sequenceOf(step));
  }
  return line;
}

std::string StartupOrderRecorder::verdict() const {
  std::string violations;
  auto add = [&violations](const std::string& text) {
    if (!violations.empty()) {
      violations += "; ";
    }
    violations += text;
  };
  const std::uint32_t init = sequenceOf(StartupStep::EngineInitialize);
  const std::uint32_t start = sequenceOf(StartupStep::EngineStart);
  const std::uint32_t facade = sequenceOf(StartupStep::FacadeStart);
  if (init == 0) {
    add("missing engine.initialize");
  }
  if (start == 0) {
    add("missing engine.start");
  }
  if (facade == 0) {
    add("missing facade.start");
  }
  if (init != 0 && start != 0 && start < init) {
    add("engine.start recorded before engine.initialize");
  }
  if (facade != 0 && init != 0 && facade < init) {
    add("facade.start recorded before engine.initialize");
  }
  if (facade != 0 && start != 0 && facade < start) {
    add("facade.start recorded before engine.start");
  }
  return violations.empty() ? std::string("ok") : violations;
}

std::string StartupOrderRecorder::telemetryMessage() const {
  std::string message = "order=" + orderLine();
  message += " engine_before_facade=";
  message += engineBeforeFacade() ? "1" : "0";
  message += " engine_start_after_initialize=";
  message += engineStartAfterInitialize() ? "1" : "0";
  message += " verdict=" + verdict();
  return message;
}

std::string emitStartupOrderTelemetry(const StartupOrderRecorder& recorder,
                                      dg::core::Telemetry* telemetry) {
  const std::string message = recorder.telemetryMessage();
  if (telemetry != nullptr) {
    telemetry->log(dg::core::LogLevel::Info, "INIT", message);
  }
  return message;
}

bool runStartupSequence(StartupOrderRecorder& recorder,
                        const std::function<bool(std::string*)>& initializeEngine,
                        const std::function<bool(std::string*)>& startEngine,
                        const std::function<bool(std::string*)>& startFacade,
                        dg::core::Telemetry* telemetry, std::string* error) {
  if (error != nullptr) {
    error->clear();
  }
  recorder.clear();

  auto fail_step = [&](StartupStep step, const std::string& detail) {
    // Emit the observed order before returning so a failed startup still
    // records which steps ran and why the sequence stopped.
    (void)emitStartupOrderTelemetry(recorder, telemetry);
    if (error != nullptr) {
      *error = std::string(startupStepName(step)) + ": " +
               (detail.empty() ? std::string("failed") : detail);
    }
    return false;
  };

  if (!initializeEngine) {
    return fail_step(StartupStep::EngineInitialize,
                     "engine initialize callback missing");
  }
  std::string detail;
  recorder.record(StartupStep::EngineInitialize);
  if (!initializeEngine(&detail)) {
    return fail_step(StartupStep::EngineInitialize, detail);
  }

  if (!startEngine) {
    return fail_step(StartupStep::EngineStart, "engine start callback missing");
  }
  detail.clear();
  recorder.record(StartupStep::EngineStart);
  if (!startEngine(&detail)) {
    return fail_step(StartupStep::EngineStart, detail);
  }

  if (!startFacade) {
    return fail_step(StartupStep::FacadeStart,
                     "facade start callback missing");
  }
  detail.clear();
  recorder.record(StartupStep::FacadeStart);
  if (!startFacade(&detail)) {
    return fail_step(StartupStep::FacadeStart, detail);
  }

  (void)emitStartupOrderTelemetry(recorder, telemetry);
  if (error != nullptr) {
    error->clear();
  }
  return true;
}

}  // namespace dg::ps4app
