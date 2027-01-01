// Concrete PS4 runtime ports for the PS4 application entry point (s12/p28).
//
// Compiled only for PS4 targets (DG_TARGET_PS4=1); host builds never include
// the OpenOrbis-backed services below. The host-testable lifecycle logic lives
// in ps4_app/runtime_facade.h and the real-flow state telemetry observer lives
// in ps4_app/runtime_state_telemetry.h.
#pragma once

#if defined(DG_TARGET_PS4) && DG_TARGET_PS4

#include <cstdint>
#include <functional>
#include <memory>
#include <string>
#include <string_view>

#include "core/telemetry.h"
#include "ps4_app/runtime_facade.h"
#include "ps4_app/runtime_state_telemetry.h"
#include "render/ps4/ps4_video_presenter.h"

namespace dg::input {
struct FrameState;
}

namespace dg::runtime {
class VideoService;
}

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
  // When non-empty, input is replayed from this .dgrp/JSON replay file through
  // dg::ps4app::ReplayRuntimeInput instead of opening a physical DualShock 4
  // (console replay / deterministic bring-up, --replay PATH). Invalid replay
  // files fail prepareTitle(); reaching the end of the replay requests exit.
  std::string replay_path;
  // Optional engine/entry exit query polled by exitRequested() after every
  // frame. The real-flow engine returns true when the game quit or failed so
  // the RuntimeFacade pump stops; a fatal frame error or finished/errored
  // replay still requests exit independently.
  std::function<bool()> exit_requested;
  // Optional dg_core Telemetry binding for the real-flow state observer
  // (STATE / STATE_SUMMARY records). May be bound later with attachTelemetry();
  // the caller must keep the Telemetry alive while bound, or detach first.
  dg::core::Telemetry* telemetry = nullptr;
  // Optional overlay callback invoked inside every presented frame, after the
  // movie quad and between beginFrame/endFrame, with the active Renderer and
  // the presented-frame context. On GNM builds this runs inside the unified
  // Ps4VideoPresenter::present path (the GNM device owns the single VideoOut
  // handle); on GNM-OFF builds it runs between the ports' own
  // beginFrame/endFrame calls. This is the p28 seam for the recovered
  // UI/GNM 2D/3D renderer.
  dg::render::ps4::Ps4VideoOverlayCallback overlay_callback;
  // Optional observer receiving the presented-frame context after frame
  // submission (before pacing). Useful for frame/telemetry capture.
  std::function<void(const dg::render::ps4::Ps4VideoPresentContext&)>
      present_observer;
  // Called after every stepped frame (frame index, observed frame duration).
  std::function<void(std::uint64_t, std::uint64_t)> frame_observer;
  // Called at the start of stepFrame() with the running frame index (1-based)
  // and delta seconds, before input polling and frame presentation. The PS4
  // entry advances RuntimeEngine::tick() here so per-frame recovered module
  // updates happen before the frame's overlay_callback draws the active UI
  // state through the real renderer; post-present flow transitions are driven
  // from frame_observer.
  std::function<void(std::uint64_t, double)> frame_step;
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
  // Latest mapped logical-action state from the active RuntimeInput (physical
  // DualShock 4 or ReplayRuntimeInput). Returns an idle frame state when input
  // is disabled. Polled once per presented frame by the entry point to route
  // the input-driven flow transitions.
  const dg::input::FrameState& inputState() const noexcept;
  // Non-empty when replay input detected a recorded-input consistency error.
  const std::string& inputError() const noexcept;

  // Real-flow state telemetry observer (boot -> title -> menu -> bar ->
  // search -> result -> pause/settings -> save_load). The entry point / real
  // runtime engine calls stateTelemetry().enter(state, trigger, detail, frame)
  // at each real state transition and finish() before AppTelemetry::shutdown().
  RuntimeStateTelemetry& stateTelemetry() noexcept;
  const RuntimeStateTelemetry& stateTelemetry() const noexcept;
  // Emits the STATE_SUMMARY record once with the final frame index. Call
  // before AppTelemetry::shutdown(); also invoked by ~Ps4RuntimePorts() when
  // still unfinished (the caller must keep any bound Telemetry alive until the
  // ports are destroyed or detach it with attachTelemetry(nullptr)).
  bool finishStateTelemetry(std::uint64_t frame);
  // Binds/unbinds dg_core Telemetry for STATE/STATE_SUMMARY emission.
  void attachTelemetry(dg::core::Telemetry* telemetry) noexcept;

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

  // ---- Shared movie playback path (fix05) --------------------------------
  // The single VideoService owned by the ports (PS4 decode backend + unified
  // presenter uploader + Ps4AudioOutClock). ps4_entry hands this same
  // instance to RuntimeEngineConfig::shared_video_service so only one
  // service exists (P01-D); null when enable_video=false or before
  // prepareTitle().
  dg::runtime::VideoService* videoService() noexcept;
  // Preloads a catalog movie (index/filename/logical id) through the unified
  // PS4 presenter without starting playback; configures the presenter for the
  // movie's decoded dimensions. Returns false + *error on failure.
  bool preloadMovie(std::string_view movie_key, std::string* error = nullptr);
  // Real movie playback: preloadMovie() then VideoService::play(); every
  // presentation tick decodes/uploads the active frame through the presenter.
  bool playMovie(std::string_view movie_key, std::string* error = nullptr);
  // One presentation tick outside the pumped frame loop (fix05 boot logo):
  // advances the shared VideoService, uploads the decoded frame through the
  // unified presenter and presents it with a boot-safe overlay. The engine's
  // ports overlay_callback is intentionally not invoked because this runs
  // inside RuntimeEngine::start()'s synchronous boot slice (re-entering
  // engine.tick()/input flow there is invalid). Returns false + *error when
  // presentation fails.
  bool tickBootVideo(double deltaSeconds, std::string* error = nullptr);
  // Live boot OP skip probe (fix05), wired to
  // RuntimeEngineConfig::boot_logo_skip_requested. Polls the live DualShock 4
  // input once (the boot slice's single shared service already presents one
  // frame per tick, so this is the matching input sample) and returns true
  // when the mapped frame has a fresh Confirm/Cancel edge
  // (bootLogoSkipRequested). Replay input (--replay) is never consumed here so
  // recorded runs keep their original frame alignment; input-disabled runs
  // return false without polling.
  bool pollBootSkipRequest();
  // Plays the localized boot logo via the shared service: variant "EN", "JP"
  // or "SC" maps to the catalog movie T_PRERENDER_OP_<VARIANT>.mp4.
  bool playBootLogo(std::string_view variant, std::string* error = nullptr);
  // Stops the current movie (closes the decoder and releases the presenter
  // frame). False when no video service exists or it is already idle.
  bool stopMovie();
  // True while the shared service is actively playing a movie.
  bool moviePlaying() const noexcept;

 private:
  struct Impl;
  std::unique_ptr<Impl> impl_;
};

}  // namespace dg::ps4app

#endif  // DG_TARGET_PS4
