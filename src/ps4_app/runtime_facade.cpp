#include "ps4_app/runtime_facade.h"

#include <string>
#include <utility>

namespace dg::ps4app {
namespace {

std::string stage_error(const char* stage, const std::string& detail) {
  std::string message(stage);
  message += ": ";
  message += detail.empty() ? std::string("failed") : detail;
  return message;
}

}  // namespace

const char* runtimePhaseName(RuntimePhase phase) noexcept {
  switch (phase) {
    case RuntimePhase::Idle:
      return "idle";
    case RuntimePhase::Running:
      return "running";
    case RuntimePhase::Shutdown:
      return "shutdown";
  }
  return "unknown";
}

RuntimeFacade::~RuntimeFacade() = default;

void RuntimeFacade::setMilestoneSink(MilestoneSink sink) {
  milestone_sink_ = std::move(sink);
}

void RuntimeFacade::emit(dg::core::StartupMilestone milestone) {
  if (milestone_sink_) {
    milestone_sink_(milestone);
  }
}

bool RuntimeFacade::start(RuntimePorts& ports, std::string* error) {
  if (error != nullptr) {
    error->clear();
  }
  last_error_.clear();
  if (phase_ == RuntimePhase::Running) {
    last_error_ = "runtime is already running";
    if (error != nullptr) {
      *error = last_error_;
    }
    return false;
  }

  // A previous lifecycle must have torn down its attempted phases; calling
  // shutdown() here also makes start() safe after a caller abandoned a run.
  if (platform_attempted_ || package_attempted_ || title_attempted_) {
    shutdown(ports);
  }
  frames_run_ = 0;

  std::string detail;
  platform_attempted_ = true;
  if (!ports.initializePlatform(&detail)) {
    last_error_ = stage_error("platform", detail);
    if (error != nullptr) {
      *error = last_error_;
    }
    shutdown(ports);
    return false;
  }
  emit(dg::core::StartupMilestone::PlatformReady);

  package_attempted_ = true;
  detail.clear();
  if (!ports.preparePackage(&detail)) {
    last_error_ = stage_error("package", detail);
    if (error != nullptr) {
      *error = last_error_;
    }
    shutdown(ports);
    return false;
  }
  emit(dg::core::StartupMilestone::PackageReady);

  title_attempted_ = true;
  detail.clear();
  if (!ports.prepareTitle(&detail)) {
    last_error_ = stage_error("title", detail);
    if (error != nullptr) {
      *error = last_error_;
    }
    shutdown(ports);
    return false;
  }
  emit(dg::core::StartupMilestone::TitleReady);

  detail.clear();
  if (!ports.enterInteractive(&detail)) {
    last_error_ = stage_error("interactive", detail);
    if (error != nullptr) {
      *error = last_error_;
    }
    shutdown(ports);
    return false;
  }

  emit(dg::core::StartupMilestone::InteractiveReady);
  emit(dg::core::StartupMilestone::StartupComplete);
  phase_ = RuntimePhase::Running;
  return true;
}

std::uint64_t RuntimeFacade::pump(RuntimePorts& ports, std::uint64_t maxFrames) {
  if (phase_ != RuntimePhase::Running) {
    return 0;
  }
  std::uint64_t frames = 0;
  while ((maxFrames == 0 || frames < maxFrames) && !ports.exitRequested()) {
    const double deltaSeconds = ports.beginFrame();
    ports.stepFrame(deltaSeconds);
    ++frames;
    ++frames_run_;
  }
  return frames;
}

void RuntimeFacade::shutdown(RuntimePorts& ports) {
  if (title_attempted_) {
    ports.shutdownTitle();
    title_attempted_ = false;
  }
  if (package_attempted_) {
    ports.shutdownPackage();
    package_attempted_ = false;
  }
  if (platform_attempted_) {
    ports.shutdownPlatform();
    platform_attempted_ = false;
  }
  phase_ = RuntimePhase::Shutdown;
}

bool RuntimeFacade::run(RuntimeFacadeOptions options, RuntimePorts& ports,
                        std::string* error) {
  if (!start(ports, error)) {
    return false;
  }
  (void)pump(ports, options.maxFrames);
  shutdown(ports);
  return true;
}

}  // namespace dg::ps4app
