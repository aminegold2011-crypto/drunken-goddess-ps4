// Concrete PS4 runtime ports for the s12 application entry point.
//
// Compiled only for PS4 targets (DG_TARGET_PS4=1); host builds never include
// the OpenOrbis-backed services below. The host-testable lifecycle logic lives
// in ps4_app/runtime_facade.h.
#pragma once

#if defined(DG_TARGET_PS4) && DG_TARGET_PS4

#include <cstdint>
#include <functional>
#include <memory>
#include <string>

#include "ps4_app/runtime_facade.h"

namespace dg::ps4app {

struct Ps4RuntimeConfig {
  bool enable_persistence = true;
  bool enable_assets = true;
  bool enable_audio = true;
  bool enable_input = true;
  bool enable_video = true;
  // Software backend on PS4 when DG_RENDER_PS4_GNM=OFF; false selects Null.
  bool software_renderer = true;
  std::uint32_t render_width = 1280;
  std::uint32_t render_height = 720;
  bool pace_frames = true;
  // Empty uses the platform default (/app0/assets, manifest.json).
  std::string asset_root;
  // Empty probes /app0/movies/prepared_movies_manifest.json,
  // /app0/assets/prepared_movies_manifest.json and
  // /app0/prepared_movies_manifest.json.
  std::string movies_manifest_path;
  // Empty resolves /data/DrunkenGoddessReflux on PS4 (the DGRS persistence
  // layout appends save/... and config/... beneath it).
  std::string save_root_override;
  // When non-empty, input is replayed from this .dgrp/JSON replay file through
  // dg::ps4app::ReplayRuntimeInput instead of opening a physical DualShock 4
  // (console replay / deterministic bring-up, --replay PATH).  Invalid replay
  // files fail prepareTitle(); reaching the end of the replay requests exit.
  std::string replay_path;
  // Called after every stepped frame (frame index, observed frame duration).
  std::function<void(std::uint64_t, std::uint64_t)> frame_observer;
};

class Ps4RuntimePorts final : public RuntimePorts {
 public:
  explicit Ps4RuntimePorts(Ps4RuntimeConfig config = {});
  ~Ps4RuntimePorts() override;

  Ps4RuntimePorts(const Ps4RuntimePorts&) = delete;
  Ps4RuntimePorts& operator=(const Ps4RuntimePorts&) = delete;

  // RuntimePorts.
  bool initializePlatform(std::string* error) override;
  bool preparePackage(std::string* error) override;
  bool prepareTitle(std::string* error) override;
  bool enterInteractive(std::string* error) override;
  double beginFrame() override;
  void stepFrame(double deltaSeconds) override;
  bool exitRequested() const override;
  void shutdownTitle() override;
  void shutdownPackage() override;
  void shutdownPlatform() override;

  const Ps4RuntimeConfig& config() const noexcept;
  std::uint64_t framesStepped() const noexcept;

 private:
  struct Impl;
  std::unique_ptr<Impl> impl_;
};

}  // namespace dg::ps4app

#endif  // DG_TARGET_PS4
