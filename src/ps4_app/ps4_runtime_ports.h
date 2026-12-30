// Concrete PS4 runtime ports for the PS4 application entry point (s12/p28).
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
#include "render/ps4/ps4_video_presenter.h"

namespace dg::ps4app {

// Renderer backend preference for the PS4 ports.
// The shipping PS4 runtime requires the real GNM renderer
// (OpenGNM/OpenOrbis, DG_RENDER_PS4_GNM=ON -> DG_PS4_GNM):
//   Auto     - real PS4 GNM; fails clearly when the build was configured with
//              DG_RENDER_PS4_GNM=OFF (no Software/Null fallback).
//   Gnm      - same as Auto; fails clearly when GNM is not compiled in.
//   Software - rejected by prepareTitle(): no CPU rasterizer fallback.
//   Null     - rejected by prepareTitle(): headless command tracker is not a
//              renderer for the game.
enum class Ps4RendererPreference : std::uint8_t {
  Auto = 0,
  Gnm = 1,
  Software = 2,
  Null = 3,
};

struct Ps4RuntimeConfig {
  bool enable_persistence = true;
  bool enable_assets = true;
  bool enable_audio = true;
  bool enable_input = true;
  bool enable_video = true;
  // Renderer selection; Auto/Gnm require the real PS4 GNM backend. Software
  // and Null are rejected (kept only for source compatibility).
  Ps4RendererPreference renderer = Ps4RendererPreference::Auto;
  // Legacy s12 field retained for source compatibility; ignored because the
  // PS4 runtime never falls back to the Software or Null backends.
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
  // Empty resolves /data/DrunkenGoddessReflux/save on PS4.
  std::string save_root_override;
  // Optional exit query polled by exitRequested() after every frame. The
  // real-flow engine returns true when the game quit or failed so the
  // RuntimeFacade pump stops; a failed frame submit still requests exit
  // independently.
  std::function<bool()> exit_requested;
  // Optional overlay callback invoked inside every presented frame, after the
  // movie quad and between beginFrame/endFrame, with the active Renderer and
  // the presented-frame context (the p28 seam for the recovered UI/GNM 2D/3D
  // renderer). The unified Ps4VideoPresenter::present path owns frame
  // presentation (clear -> optional movie quad -> overlay -> endFrame) and the
  // GNM device owns the sole VideoOut handle.
  dg::render::ps4::Ps4VideoOverlayCallback overlay_callback;
  // Optional observer receiving the presented-frame context after frame
  // submission (before pacing). Useful for frame/telemetry capture.
  std::function<void(const dg::render::ps4::Ps4VideoPresentContext&)>
      present_observer;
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

  // True when the active renderer is the real PS4 GNM backend.
  bool gnmBackendActive() const noexcept;
  // True when the unified GNM video/overlay presenter owns frame presentation
  // (compiled with DG_RENDER_PS4_GNM=ON and the renderer initialized).
  bool usesPresenter() const noexcept;
  // First fatal runtime error observed after startup (e.g. frame submission
  // failure). Empty when none; once set, exitRequested() returns true so the
  // pump stops and the entry point can report a non-zero exit code.
  const std::string& fatalError() const noexcept;
  // Result of the most recent presented frame (true before the first frame or
  // when presentation succeeded). False after a frame/overlay failure.
  bool lastFrameOk() const noexcept;
  // Most recent frame/presentation error (empty when the last frame was ok).
  const std::string& lastError() const noexcept;

 private:
  struct Impl;
  std::unique_ptr<Impl> impl_;
};

}  // namespace dg::ps4app

#endif  // DG_TARGET_PS4
