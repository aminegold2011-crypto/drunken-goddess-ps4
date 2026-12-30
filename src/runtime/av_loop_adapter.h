// Isolated host main-loop hook for the r25 A/V runtime integration
// (adapter for r11's runtime application shell).
//
// r11's host loop should depend only on this header: construct an
// AvLoopAdapter (owning runtime from AvLoopAdapterConfig, or non-owning around
// an AvRuntime it already built), configure catalog/movie, render audio through
// audioRenderCallback/renderAudio, and call advanceFrame(deltaSeconds) exactly
// once per presented host frame.
//
// Loop contract
//  - One advanceFrame() call == one presentation tick:
//      1. Optional deterministic timer advance (deterministicTimer == true):
//         the adapter owns a ManualPlatformTimer and advances it by
//         frameDeltaSeconds so headless runs are fully offline/deterministic.
//         With deterministicTimer == false the caller is responsible for the
//         platform timer AvRuntime was configured with (null => System timer).
//      2. AvRuntime::tickFrame(): r09 master clock update -> r21 VideoService
//         update/frame upload -> end/stop clock pause -> optional d08 GameLoop
//         advance(presentationDeltaSeconds).
//  - Audio for the frame is rendered BEFORE advanceFrame() (offline tests use
//    renderAudio(); a real backend uses audioRenderCallback as its
//    AudioRenderCallback). Rendering after the tick simply takes effect on the
//    next tick; never call advanceFrame() from the audio callback.
//  - Simulation coupling is either:
//      * attached GameLoop (AvRuntimeConfig::gameLoop): AvLoopFrame carries
//        simTicksRun/simDroppedSteps/simRendered/interpolationAlpha; or
//      * caller-driven: leave gameLoop null and feed
//        AvLoopFrame::presentationDeltaSeconds (already clamped >= 0, baseline
//        reset on seek/preload/play) into the caller's own d08 loop.
//  - advanceFrame() returns a flat AvLoopFrame snapshot for telemetry, HUD,
//    state transitions (videoState/videoEnded/videoFramePresented) and texture
//    binding (videoTextureId; kInvalidTexture when an injected uploader is
//    used). Calling advanceFrame() while paused/Idle is safe: the clock does
//    not integrate, simulation does not advance, and a seek-pending frame may
//    still upload.
#pragma once

#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <string_view>

#include "runtime/av_runtime.h"

namespace dg::runtime {

// Flat per-frame result for the host loop (no extra module headers needed).
struct AvLoopFrame {
  uint64_t frame = 0;  // AvRuntime tick index (resets on reset()/preload)
  // --- Timeline / simulation ---
  bool clockRunning = false;        // master clock running during clock update
  bool clockRunningAfter = false;   // after end/stop auto-pause handling
  const char* clockMaster = "paused";
  double presentationSeconds = 0.0;
  double presentationDeltaSeconds = 0.0;  // >= 0, clamped; seek-rebaselined
  double audioSeconds = 0.0;
  double driftSeconds = 0.0;
  double effectiveRate = 0.0;
  bool audioStalled = false;
  bool underrun = false;
  // --- Video presentation ---
  bool videoActive = false;
  const char* videoState = "Idle";
  bool videoFramePresented = false;
  bool videoEnded = false;          // transition into Ended (or end reported)
  bool stoppedAfterFadeOut = false;
  double videoOpacity = 0.0;
  double videoPositionSeconds = 0.0;
  double videoDurationSeconds = 0.0;
  uint32_t videoFrameIndex = dg::video::VideoPlayer::kInvalidFrame;
  dg::render::TextureId videoTextureId = dg::render::kInvalidTexture;
  // --- Attached d08 GameLoop (hasGameLoop == false => caller-driven sim) ---
  bool hasGameLoop = false;
  uint32_t simTicksRun = 0;
  uint32_t simDroppedSteps = 0;
  bool simRendered = false;
  double interpolationAlpha = 1.0;
};

struct AvLoopAdapterConfig {
  AvRuntimeConfig runtime{};
  // true: adapter owns a ManualPlatformTimer(start=0) and advanceFrame(dt)
  // advances it before ticking (deterministic offline host loop).
  // false: AvRuntime uses config.runtime.timer or its SystemPlatformTimer.
  bool deterministicTimer = false;
};

class AvLoopAdapter {
 public:
  explicit AvLoopAdapter(AvLoopAdapterConfig config = {});
  // Non-owning adapter around a runtime whose timer the caller manages.
  explicit AvLoopAdapter(AvRuntime& runtime) noexcept;
  ~AvLoopAdapter();

  AvLoopAdapter(const AvLoopAdapter&) = delete;
  AvLoopAdapter& operator=(const AvLoopAdapter&) = delete;

  // --- Loop hook: exactly once per presented frame --------------------------
  AvLoopFrame advanceFrame(double frameDeltaSeconds = 0.0);

  // --- Transport / catalog passthroughs -------------------------------------
  bool loadManifest(const std::string& manifestPath,
                    ManifestValidationReport* report = nullptr,
                    std::string* error = nullptr);
  void setCatalog(MovieCatalog catalog);
  bool preloadMovie(std::string_view key,
                    const dg::video::PlaybackOptions& options,
                    std::string* error = nullptr);
  bool preloadMovie(std::string_view key, std::string* error = nullptr);
  bool play(double fadeInSeconds = -1.0);
  bool pause();
  bool stop();
  bool fadeOut(double seconds, bool stopAfter = true);
  bool seek(double seconds);
  void reset();
  bool setLooping(bool enabled);
  bool setLoopCount(int loopCount);
  bool setPlaybackRate(double rate);
  bool setAudioAvailable(bool available);
  bool audioAvailable() const noexcept { return runtime_->audioAvailable(); }

  // --- Audio pump / sink hooks ----------------------------------------------
  void renderAudio(float* interleavedStereo, size_t frames) noexcept;
  void onSamplesRendered(uint64_t frames) noexcept;
  void notifyUnderrun(uint64_t missingFrames = 0) noexcept;
  static void audioRenderCallback(void* user, float* interleavedStereo,
                                  size_t frames) noexcept;

  // --- Inspection -----------------------------------------------------------
  AvRuntime& runtime() noexcept { return *runtime_; }
  const AvRuntime& runtime() const noexcept { return *runtime_; }
  const AvLoopFrame& lastFrame() const noexcept { return lastFrame_; }
  uint64_t framesAdvanced() const noexcept { return framesAdvanced_; }
  bool ownsDeterministicTimer() const noexcept {
    return manualTimer_ != nullptr;
  }
  std::string makeReport() const;

 private:
  std::unique_ptr<dg::avsync::ManualPlatformTimer> manualTimer_;
  std::unique_ptr<AvRuntime> ownedRuntime_;
  AvRuntime* runtime_ = nullptr;
  AvLoopFrame lastFrame_{};
  uint64_t framesAdvanced_ = 0;
};

}  // namespace dg::runtime
