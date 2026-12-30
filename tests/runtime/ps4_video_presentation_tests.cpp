// Host tests for the runtime bridge between VideoService and the unified PS4
// video presenter (task s10).
//
// These tests use the deterministic host software renderer, a synthetic DGFV
// catalog and the r21 fake PS4 decode hook. They exercise:
//   * makePs4VideoServiceConfig (Ps4Decode backend, presenter uploader,
//     Ps4AudioOutClock sync, copied clock/playback options);
//   * preload/syncVideo and auto-sync when VideoService::preload is called
//     directly;
//   * inactive ticks returning clean defaults without touching the renderer
//     outside a normal frame;
//   * audio-driven ticks (Ps4AudioOutClock grains), explicit-media-time
//     fallback for a no-audio movie, seek observation, end-of-stream hold and
//     play-from-Ended timeline reset;
//   * fade opacity, overlay callback invocation/rejection accounting and the
//     makeReport() text.
//
// The real PS4 GNM device / VideoOut path is validated in PS4 CI by
// dg_ps4_video_smoke; neither VideoService nor this bridge opens VideoOut.
#include "test_harness.h"

#include <memory>
#include <string>
#include <vector>

#include "render/ps4/ps4_video_presenter.h"
#include "runtime/ps4_video_presentation.h"
#include "video/ps4_decode_hook.h"

#define CHECK_EQ(actual, expected) CHECK((actual) == (expected))

namespace dg::runtime::test {
namespace {

using dg::render::BackendKind;
using dg::render::Color;
using dg::render::PipelineDesc;
using dg::render::PipelineId;
using dg::render::Renderer;
using dg::render::RendererConfig;
using dg::render::UvRect;
using dg::render::kInvalidPipeline;
using dg::render::ps4::Ps4VideoPresentContext;
using dg::render::ps4::Ps4VideoPresenter;
using dg::render::ps4::Ps4VideoPresenterRequest;
using dg::render::ps4::Ps4VideoOverlayCallback;
using dg::render::ps4::kNoVideoFrame;
using dg::video::ClockSource;
using dg::video::PlaybackOptions;
using dg::video::PlaybackState;
using dg::video::PixelFormat;
using dg::video::Ps4DecodeCapabilities;
using dg::video::Ps4DecoderConfig;
using dg::video::Ps4VideoDecodeHook;
using dg::video::VideoInfo;

bool initSoftware(Renderer& renderer, uint32_t width = 64,
                  uint32_t height = 36) {
  RendererConfig config;
  config.backend = BackendKind::Software;
  config.width = width;
  config.height = height;
  std::string error;
  const bool ok = renderer.initialize(config, &error);
  if (!ok) {
    std::cerr << "software renderer init failed: " << error << "\n";
  }
  return ok;
}

struct FakePs4State {
  std::string lastStreamUri;
  uint32_t lastReadFrame = 0;
  int openCalls = 0;
  int closeCalls = 0;
  int readCalls = 0;
  uint32_t frameCount = 10;
};

class FakePs4DecodeHook final : public Ps4VideoDecodeHook {
 public:
  explicit FakePs4DecodeHook(std::shared_ptr<FakePs4State> state)
      : state_(std::move(state)) {}

  Ps4DecodeCapabilities queryCapabilities() const override {
    Ps4DecodeCapabilities caps;
    caps.softwareDecodeAvailable = true;
    caps.supportsSeek = true;
    caps.outputsRgba8 = true;
    caps.detail = "fake s10 host decode hook";
    return caps;
  }

  bool open(const Ps4DecoderConfig& config, VideoInfo* outInfo,
            std::string* error) override {
    ++state_->openCalls;
    state_->lastStreamUri = config.streamUri;
    if (config.streamUri.empty()) {
      if (error != nullptr) {
        *error = "fake ps4 hook: empty stream uri";
      }
      return false;
    }
    info_.width = 8;
    info_.height = 8;
    info_.fps = 10.0;
    info_.frameCount = state_->frameCount;
    info_.format = PixelFormat::Rgba8;
    open_ = true;
    if (outInfo != nullptr) {
      *outInfo = info_;
    }
    return true;
  }

  bool readFrame(uint32_t frameIndex, std::vector<uint8_t>& outRgba,
                 std::string* error) override {
    ++state_->readCalls;
    if (!open_ || frameIndex >= info_.frameCount) {
      if (error != nullptr) {
        *error = "fake ps4 hook: frame out of range";
      }
      return false;
    }
    state_->lastReadFrame = frameIndex;
    outRgba = makeUniformFrame(info_.width, info_.height, frameIndex);
    return true;
  }

  void close() override {
    if (open_) {
      ++state_->closeCalls;
    }
    open_ = false;
  }

  bool isOpen() const override { return open_; }
  const VideoInfo& info() const override { return info_; }
  const char* backendName() const noexcept override { return "fake-ps4-hook"; }

 private:
  std::shared_ptr<FakePs4State> state_;
  bool open_ = false;
  VideoInfo info_;
};

struct Ps4PresentationFixture {
  TempDir dir;
  VideoPathConfig paths;
  MovieCatalog catalog;
  std::shared_ptr<FakePs4State> hookState = std::make_shared<FakePs4State>();

  Ps4PresentationFixture() : dir("s10_present") {
    paths.app0Root = (dir.path() / "app0").string();
    paths.app0Mount = "/app0";
  }

  std::string payloadPath(int index) const {
    return (dir.path() / "app0" / "movies" /
            ("movie_0" + std::to_string(index) + ".mp4"))
        .string();
  }

  bool build() {
    CompactMovieSpec withAudio;
    withAudio.filename = "T_EVENT_TEST_A.mp4";
    withAudio.category = "Event";
    withAudio.action = "copy";
    withAudio.hasAudio = true;

    CompactMovieSpec noAudio;
    noAudio.filename = "T_FAM_NO_AUDIO.mp4";
    noAudio.category = "Fam";
    noAudio.action = "copy";
    noAudio.hasAudio = false;

    if (!buildCompactCatalog({withAudio, noAudio}, &catalog, nullptr)) {
      return false;
    }
    return writeSyntheticDgfv(payloadPath(0), 8, 8, 10, 1, 10) &&
           writeSyntheticDgfv(payloadPath(1), 8, 8, 10, 1, 10);
  }

  std::function<std::unique_ptr<Ps4VideoDecodeHook>()> hookFactory() const {
    return [state = hookState]() {
      return std::make_unique<FakePs4DecodeHook>(state);
    };
  }
};

VideoServiceConfig makeServiceConfig(
    Ps4PresentationFixture& fx, Ps4VideoPresenter& presenter,
    const Ps4VideoPresentationConfig& pc = {}) {
  VideoServiceConfig cfg = makePs4VideoServiceConfig(presenter, pc);
  cfg.paths = fx.paths;
  cfg.ps4HookFactory = fx.hookFactory();
  return cfg;
}

void feedAudioGrains(VideoService& service, int grains) {
  for (int i = 0; i < grains; ++i) {
    CHECK_EQ(service.ps4AudioClock().submitGrain(256, 256), 0);
  }
}

// ---------------------------------------------------------------------------
// makePs4VideoServiceConfig
// ---------------------------------------------------------------------------
void test_make_service_config() {
  std::cout << "[test] makePs4VideoServiceConfig\n";

  Renderer renderer;
  CHECK(initSoftware(renderer));
  Ps4VideoPresenter presenter(renderer);

  Ps4VideoPresentationConfig pc;
  pc.ps4AudioConfig.nominalGrainFrames = 512;
  pc.ps4AudioConfig.maxDebtFrames = 12000;
  pc.defaultPlayback.loopCount = 2;
  pc.defaultPlayback.playbackRate = 1.5;

  VideoServiceConfig cfg = makePs4VideoServiceConfig(presenter, pc);
  CHECK(cfg.backend == VideoBackendKind::Ps4Decode);
  CHECK(cfg.uploader == &presenter);
  CHECK(cfg.audioSync == AudioSyncMode::Ps4AudioOutClock);
  CHECK_EQ(cfg.ps4AudioConfig.sampleRate, 48000);
  CHECK_EQ(cfg.ps4AudioConfig.nominalGrainFrames, 512);
  CHECK_EQ(cfg.ps4AudioConfig.maxDebtFrames, 12000);
  CHECK_EQ(cfg.defaultPlayback.loopCount, 2);
  CHECK_NEAR(cfg.defaultPlayback.playbackRate, 1.5, 1e-12);
  CHECK(cfg.renderer == nullptr);
  CHECK(cfg.ps4HookFactory == nullptr);

  // Default config keeps the standard s05 clock and playback defaults.
  VideoServiceConfig defaults = makePs4VideoServiceConfig(presenter);
  CHECK(defaults.backend == VideoBackendKind::Ps4Decode);
  CHECK(defaults.uploader == &presenter);
  CHECK(defaults.audioSync == AudioSyncMode::Ps4AudioOutClock);
  CHECK_EQ(defaults.ps4AudioConfig.nominalGrainFrames, 256);
  CHECK_EQ(defaults.ps4AudioConfig.maxDebtFrames, 24000);
  CHECK_EQ(defaults.defaultPlayback.loopCount, 0);
  CHECK_NEAR(defaults.defaultPlayback.playbackRate, 1.0, 1e-12);

  // The returned config drives a real VideoService whose ps4AudioClock adopts
  // the copied options and whose preload applies defaultPlayback.
  Ps4PresentationFixture fx;
  CHECK(fx.build());
  cfg.paths = fx.paths;
  cfg.ps4HookFactory = fx.hookFactory();
  VideoService service(cfg);
  service.setCatalog(fx.catalog);
  CHECK(service.config().uploader == &presenter);
  CHECK(service.config().audioSync == AudioSyncMode::Ps4AudioOutClock);
  CHECK_EQ(service.ps4AudioClock().config().nominalGrainFrames, 512);
  CHECK_EQ(service.ps4AudioClock().config().maxDebtFrames, 12000);

  std::string error;
  CHECK_MSG(service.preload("0", &error), error);
  CHECK(service.state() == VideoServiceState::Ready);
  CHECK_EQ(service.playbackOptions().loopCount, 2);
  CHECK_NEAR(service.playbackOptions().playbackRate, 1.5, 1e-12);
  CHECK(service.ps4AudioClock().available());
  CHECK(service.ps4AudioClock().isAnchored());
  CHECK(!service.ps4AudioClock().isPlaying());
  CHECK_EQ(presenter.stats().uploads, 1);
  CHECK(presenter.hasFrame());
  CHECK(service.stop());
  CHECK_EQ(fx.hookState->openCalls, 1);
  renderer.shutdown();
}

// ---------------------------------------------------------------------------
// Inactive tick: no active movie returns clean default request/context
// ---------------------------------------------------------------------------
void test_inactive_tick_defaults() {
  std::cout << "[test] Ps4VideoPresentation inactive tick defaults\n";

  Renderer renderer;
  CHECK(initSoftware(renderer));
  Ps4VideoPresenter presenter(renderer);
  Ps4PresentationFixture fx;
  CHECK(fx.build());

  VideoService service(makeServiceConfig(fx, presenter));
  service.setCatalog(fx.catalog);
  Ps4VideoPresentation bridge(service, presenter);

  std::string error;
  CHECK(bridge.syncVideo(&error));  // inactive: no-op success
  CHECK(error.empty());
  CHECK(!bridge.configuredForService());

  Ps4VideoPresentationTick t = bridge.tick(0.016);
  CHECK(!t.active);
  CHECK(t.ok);
  CHECK(t.error.empty());
  CHECK(!t.service.active);
  CHECK(!t.request.hasMediaTime);
  CHECK(!t.request.seekRequested);
  CHECK(!t.request.resetTimeline);
  CHECK(!t.request.ended);
  CHECK(!t.request.playing);
  CHECK(t.request.audioClock == nullptr);
  CHECK(t.request.opacity == 0.0);
  CHECK_NEAR(t.request.deltaSeconds, 0.016, 1e-12);
  CHECK_NEAR(t.request.playbackRate, 1.0, 1e-12);
  CHECK(!t.context.configured);
  CHECK(!t.context.hasVideo);
  CHECK(t.context.frameIndex == kNoVideoFrame);
  CHECK(t.context.pacerFrameIndex == kNoVideoFrame);
  CHECK(!t.context.movieVisible);
  CHECK(!t.context.newFrame);
  CHECK(!t.context.repeated);
  CHECK(!t.context.ended);
  CHECK_EQ(bridge.ticks(), 1);
  CHECK_EQ(bridge.presentedTicks(), 1);
  CHECK_EQ(bridge.overlayTicks(), 0);
  CHECK_EQ(presenter.stats().presents, 1);
  CHECK_EQ(presenter.stats().movieSkips, 1);
  CHECK_EQ(presenter.stats().movieDraws, 0);
  CHECK_EQ(renderer.stats().draw_calls, 0);
  CHECK(!bridge.configuredForService());

  const std::string report = bridge.makeReport();
  CHECK(containsText(report, "ps4_video_presentation\n"));
  CHECK(containsText(report,
                     "ticks=1 presented_ticks=1 overlay_ticks=0 "
                     "configured_for_service=0 observed_seeks=0\n"));
  CHECK(containsText(report, "service_state=Idle "));
  CHECK(containsText(report, "service_stats{"));
  CHECK(containsText(report, "ps4_video_presenter\n"));
  CHECK(containsText(report, "videoout_owner=gnm_device "));
  renderer.shutdown();
}

// ---------------------------------------------------------------------------
// Preload / tick / audio grains / seek / ended / replay / stop
// ---------------------------------------------------------------------------
void test_audio_driven_lifecycle() {
  std::cout << "[test] Ps4VideoPresentation audio-driven lifecycle\n";

  Renderer renderer;
  CHECK(initSoftware(renderer));
  Ps4VideoPresenter presenter(renderer);
  Ps4PresentationFixture fx;
  CHECK(fx.build());

  VideoService service(makeServiceConfig(fx, presenter));
  service.setCatalog(fx.catalog);
  Ps4VideoPresentation bridge(service, presenter);

  std::string error;
  // Unknown key fails cleanly and leaves the bridge unconfigured.
  CHECK(!bridge.preload("missing-movie", &error));
  CHECK(!error.empty());
  CHECK(service.state() == VideoServiceState::Error);
  CHECK(!bridge.configuredForService());
  CHECK(!presenter.isConfigured());

  error.clear();
  CHECK_MSG(bridge.preload("0", &error), error);
  CHECK(error.empty());
  CHECK(service.state() == VideoServiceState::Ready);
  CHECK(bridge.configuredForService());
  CHECK(presenter.isConfigured());
  CHECK(presenter.hasFrame());
  CHECK_EQ(presenter.lastUploadedFrameIndex(), 0);
  CHECK_EQ(presenter.videoInfo().width, 8);
  CHECK_EQ(presenter.videoInfo().height, 8);
  CHECK_EQ(presenter.videoInfo().frameCount, 10);
  CHECK(presenter.videoInfo().fps == 10.0);
  CHECK(presenter.videoInfo().format == PixelFormat::Rgba8);
  CHECK_EQ(presenter.stats().uploads, 1);
  CHECK_EQ(presenter.stats().textureCreates, 1);
  CHECK_EQ(presenter.stats().configureCalls, 1);
  CHECK_EQ(fx.hookState->openCalls, 1);

  // --- Tick 1: Ready, opacity 0, paused at t=0. ---------------------------
  Ps4VideoPresentationTick t = bridge.tick(0.0);
  CHECK(t.active);
  CHECK(t.ok);
  CHECK(t.error.empty());
  CHECK(t.service.active);
  CHECK(t.service.state == VideoServiceState::Ready);
  CHECK(t.request.hasMediaTime);
  CHECK_NEAR(t.request.mediaTimeSeconds, 0.0, 1e-12);
  CHECK(!t.request.playing);
  CHECK(!t.request.ended);
  CHECK(t.request.opacity == 0.0);
  CHECK(t.request.audioClock == nullptr);
  CHECK(!t.request.resetTimeline);
  CHECK(t.context.configured);
  CHECK(t.context.hasVideo);
  CHECK(t.context.frameIndex == 0);
  CHECK(t.context.pacerFrameIndex == 0);
  CHECK(t.context.newFrame);
  CHECK(!t.context.repeated);
  CHECK(!t.context.ended);
  CHECK(t.context.paused);
  CHECK(!t.context.movieVisible);
  CHECK_NEAR(t.context.mediaTimeSeconds, 0.0, 1e-12);
  CHECK_NEAR(t.context.masterTimeSeconds, 0.0, 1e-12);
  CHECK_NEAR(t.context.durationSeconds, 1.0, 1e-12);
  CHECK_EQ(presenter.stats().presents, 1);
  CHECK_EQ(presenter.stats().movieSkips, 1);
  CHECK_EQ(presenter.stats().movieDraws, 0);
  CHECK_EQ(presenter.stats().explicitTimeTicks, 1);
  CHECK_EQ(presenter.stats().audioClockTicks, 0);
  CHECK_EQ(presenter.stats().wallTimeTicks, 0);
  CHECK_EQ(presenter.stats().newFrameTicks, 1);
  CHECK_EQ(presenter.stats().pacingMismatches, 0);

  // --- Tick 2: play(); the PS4 audio clock drives the tick at t=0. ---------
  CHECK(service.play(0.0));
  CHECK(service.state() == VideoServiceState::Playing);
  t = bridge.tick(1.0 / 60.0);
  CHECK(t.active);
  CHECK(t.ok);
  CHECK(t.service.player.clockSource == ClockSource::Audio);
  CHECK(t.request.audioClock == &service.ps4AudioClock());
  CHECK(t.request.playing);
  CHECK(t.request.opacity == 1.0);
  CHECK(t.context.playing);
  CHECK(!t.context.paused);
  CHECK(!t.context.newFrame);
  CHECK(t.context.repeated);
  CHECK(t.context.movieVisible);
  CHECK(t.context.frameIndex == 0);
  CHECK(t.context.pacerFrameIndex == 0);
  CHECK_NEAR(t.context.mediaTimeSeconds, 0.0, 1e-12);
  CHECK_NEAR(t.context.masterTimeSeconds, 0.0, 1e-12);
  CHECK_EQ(presenter.stats().audioClockTicks, 1);
  CHECK_EQ(presenter.stats().repeatedTicks, 1);
  CHECK_EQ(presenter.stats().movieDraws, 1);
  CHECK_EQ(service.stats().audioDrivenUpdates, 1);

  // --- Tick 3: 19 grains of 256 frames @ 48 kHz -> 0.101333 s -> frame 1. -
  feedAudioGrains(service, 19);
  const double audioTime1 = 19.0 * 256.0 / 48000.0;
  CHECK_NEAR(service.ps4AudioClock().mediaTimeSeconds(), audioTime1, 1e-9);
  t = bridge.tick(1.0 / 60.0);
  CHECK(t.active);
  CHECK(t.ok);
  CHECK(t.service.framePresented);
  CHECK(t.service.frameIndex == 1);
  CHECK(t.service.player.clockSource == ClockSource::Audio);
  CHECK(t.request.audioClock == &service.ps4AudioClock());
  CHECK(t.context.frameIndex == 1);
  CHECK(t.context.pacerFrameIndex == 1);
  CHECK(t.context.newFrame);
  CHECK(!t.context.repeated);
  CHECK(t.context.movieVisible);
  CHECK_NEAR(t.context.mediaTimeSeconds, audioTime1, 1e-6);
  CHECK_NEAR(t.context.masterTimeSeconds, audioTime1, 1e-6);
  CHECK_EQ(t.context.lap, 0);
  CHECK_EQ(t.context.droppedFrames, 0);
  CHECK_EQ(presenter.stats().uploads, 2);
  CHECK_EQ(presenter.stats().textureUpdates, 1);
  CHECK_EQ(presenter.stats().audioClockTicks, 2);
  CHECK_EQ(presenter.stats().newFrameTicks, 2);
  CHECK_EQ(presenter.stats().pacingMismatches, 0);
  CHECK_EQ(service.stats().framesPresented, 2);

  // --- Tick 4: seek to 0.5 s -> bridge flags seekRequested, pacer re-seeks. -
  CHECK(service.seek(0.5));
  CHECK_EQ(service.stats().seeks, 1);
  t = bridge.tick(0.0);
  CHECK(t.active);
  CHECK(t.ok);
  CHECK(t.request.seekRequested);
  CHECK_NEAR(t.request.seekSeconds, 0.5, 1e-9);
  CHECK(t.request.hasMediaTime);
  CHECK(!t.request.ended);
  CHECK(t.service.framePresented);
  CHECK(t.service.frameIndex == 5);
  CHECK(t.request.audioClock == &service.ps4AudioClock());
  CHECK(t.context.frameIndex == 5);
  CHECK(t.context.pacerFrameIndex == 5);
  CHECK(t.context.newFrame);
  CHECK(!t.context.repeated);
  CHECK_EQ(t.context.droppedFrames, 0);
  CHECK_NEAR(t.context.mediaTimeSeconds, 0.5, 1e-9);
  CHECK_NEAR(t.context.masterTimeSeconds, 0.5, 1e-9);
  CHECK_EQ(t.context.lap, 0);
  CHECK_EQ(bridge.observedSeeks(), 1);
  CHECK_EQ(presenter.stats().seekResets, 1);
  CHECK_EQ(presenter.stats().audioClockTicks, 2);  // seek bypassed the clock
  CHECK_EQ(presenter.stats().newFrameTicks, 3);
  CHECK_EQ(presenter.stats().pacingMismatches, 0);
  CHECK_EQ(presenter.pacer().stats().seeks, 1);

  // --- Tick 5: 94 more grains -> 0.5 + 0.501333 = 1.001333 s -> Ended. ----
  feedAudioGrains(service, 94);
  CHECK_NEAR(service.ps4AudioClock().mediaTimeSeconds(),
             0.5 + 94.0 * 256.0 / 48000.0, 1e-9);
  t = bridge.tick(1.0 / 60.0);
  CHECK(t.active);
  CHECK(t.ok);
  CHECK(t.service.ended);
  CHECK(t.service.state == VideoServiceState::Ended);
  CHECK(t.service.active);
  CHECK(t.service.player.clockSource == ClockSource::Audio);
  CHECK(t.service.framePresented);
  CHECK(t.service.frameIndex == 9);
  CHECK(t.request.ended);
  CHECK(!t.request.playing);
  CHECK(t.request.opacity == 1.0);
  CHECK(t.request.audioClock != nullptr);
  CHECK(!t.request.resetTimeline);
  CHECK(t.context.ended);
  CHECK(t.context.newFrame);
  CHECK(!t.context.repeated);
  CHECK(!t.context.paused);
  CHECK(t.context.frameIndex == 9);
  CHECK(t.context.pacerFrameIndex == 9);
  CHECK(t.context.movieVisible);
  CHECK_EQ(t.context.lap, 0);
  CHECK_EQ(t.context.droppedFrames, 3);
  CHECK_NEAR(t.context.mediaTimeSeconds, 1.0, 1e-9);
  CHECK_NEAR(t.context.masterTimeSeconds, 1.0, 1e-9);
  CHECK_EQ(presenter.stats().audioClockTicks, 2);  // ended bypasses the clock
  CHECK_EQ(presenter.stats().explicitTimeTicks, 2);
  CHECK_EQ(presenter.stats().endedTicks, 1);
  CHECK_EQ(presenter.stats().newFrameTicks, 4);
  CHECK_EQ(presenter.stats().droppedFrames, 3);
  CHECK_EQ(presenter.stats().pacingMismatches, 0);
  CHECK_EQ(service.stats().ends, 1);
  // preload frame 0 + seek frame 5 + ended frame 9 = 4 presented frames.
  CHECK_EQ(service.stats().framesPresented, 4);
  CHECK(service.ps4AudioClock().available());
  CHECK(!service.ps4AudioClock().isPlaying());

  // --- Tick 6: Ended hold repeats the final frame. -------------------------
  t = bridge.tick(1.0 / 60.0);
  CHECK(t.active);
  CHECK(t.ok);
  CHECK(t.error.empty());
  CHECK(!t.service.ended);  // end reported once
  CHECK(t.request.ended);
  CHECK(t.request.audioClock == nullptr);
  CHECK(t.context.ended);
  CHECK(t.context.repeated);
  CHECK(!t.context.newFrame);
  CHECK(!t.context.paused);
  CHECK(t.context.frameIndex == 9);
  CHECK(t.context.pacerFrameIndex == 9);
  CHECK_NEAR(t.context.mediaTimeSeconds, 1.0, 1e-9);
  CHECK_NEAR(t.context.masterTimeSeconds, 1.0, 1e-9);
  CHECK_EQ(presenter.stats().endedTicks, 2);
  CHECK_EQ(presenter.stats().repeatedTicks, 2);
  CHECK_EQ(presenter.stats().explicitTimeTicks, 3);
  CHECK_EQ(service.stats().ends, 1);

  // --- Tick 7: play from Ended restarts at t=0 -> resetTimeline. -----------
  CHECK(service.play(0.0));
  CHECK(service.state() == VideoServiceState::Playing);
  CHECK_EQ(service.stats().playCalls, 2);
  t = bridge.tick(1.0 / 60.0);
  CHECK(t.active);
  CHECK(t.ok);
  CHECK(t.request.resetTimeline);
  CHECK(!t.request.ended);
  CHECK(t.request.playing);
  CHECK(t.request.audioClock == &service.ps4AudioClock());
  CHECK(t.service.player.clockSource == ClockSource::Audio);
  CHECK(t.service.framePresented);
  CHECK(t.service.frameIndex == 0);
  CHECK(t.context.configured);
  CHECK(t.context.hasVideo);
  CHECK(!t.context.ended);
  CHECK(t.context.newFrame);
  CHECK(!t.context.repeated);
  CHECK(t.context.frameIndex == 0);
  CHECK(t.context.pacerFrameIndex == 0);
  CHECK_NEAR(t.context.mediaTimeSeconds, 0.0, 1e-9);
  CHECK_NEAR(t.context.masterTimeSeconds, 0.0, 1e-9);
  CHECK_EQ(t.context.lap, 0);
  CHECK_EQ(presenter.stats().timelineResets, 1);
  CHECK_EQ(presenter.pacer().stats().seeks, 2);
  CHECK_EQ(presenter.stats().newFrameTicks, 5);
  CHECK_EQ(presenter.stats().pacingMismatches, 0);
  // Replaying from Ended presents frame 0 again: 4 earlier + 1 = 5.
  CHECK_EQ(service.stats().framesPresented, 5);

  // --- Tick 8: stop -> inactive tick resets configuredForService. ----------
  CHECK(service.stop());
  CHECK(service.state() == VideoServiceState::Idle);
  CHECK(!presenter.hasFrame());
  CHECK(!presenter.isConfigured());
  CHECK_EQ(presenter.stats().closedCalls, 1);
  CHECK_EQ(presenter.stats().textureDestroys, 1);
  t = bridge.tick(1.0 / 60.0);
  CHECK(!t.active);
  CHECK(t.ok);
  CHECK(!t.service.active);
  CHECK(!t.request.hasMediaTime);
  CHECK(!t.request.resetTimeline);
  CHECK(t.request.audioClock == nullptr);
  CHECK(!t.context.configured);
  CHECK(!t.context.hasVideo);
  CHECK(t.context.frameIndex == kNoVideoFrame);
  CHECK(t.context.pacerFrameIndex == kNoVideoFrame);
  CHECK(!t.context.movieVisible);
  CHECK(!bridge.configuredForService());
  CHECK_EQ(presenter.stats().presents, 8);
  CHECK_EQ(presenter.stats().movieDraws, 6);
  CHECK_EQ(presenter.stats().movieSkips, 2);
  CHECK_EQ(presenter.stats().presentFailures, 0);

  // Report: deterministic bridge + service + presenter counters.
  CHECK_EQ(bridge.ticks(), 8);
  CHECK_EQ(bridge.presentedTicks(), 8);
  CHECK_EQ(bridge.overlayTicks(), 0);
  CHECK_EQ(bridge.observedSeeks(), 1);
  const std::string report = bridge.makeReport();
  CHECK(containsText(report, "ps4_video_presentation\n"));
  CHECK(containsText(report,
                     "ticks=8 presented_ticks=8 overlay_ticks=0 "
                     "configured_for_service=0 observed_seeks=1\n"));
  CHECK(containsText(report,
                     "service_state=Idle "
                     "service_stats{preloads=2 play_calls=2 pause_calls=0 "
                     "stop_calls=1 updates=8 frames_presented=5 "
                     "frames_dropped=3 loops=0 ends=1 seeks=1 "
                     "upload_failures=0}\n"));
  CHECK(containsText(report, "ps4_video_presenter\n"));
  CHECK(containsText(report, "configured=0\n"));
  CHECK(containsText(report, "uploads=5 rgba=5 yuv=0 upload_failures=0\n"));
  CHECK(containsText(report,
                     "texture_creates=1 texture_updates=4 texture_destroys=1\n"));
  CHECK(containsText(report,
                     "presents=8 present_failures=0 movie_draws=6 movie_skips=2 "
                     "movie_draw_failures=0\n"));
  CHECK(containsText(report,
                     "overlay_calls=0 overlay_draw_calls=0 overlay_rejects=0 "
                     "begin_failures=0 end_failures=0\n"));
  CHECK(containsText(report, "configure_calls=1 closed_calls=1\n"));
  CHECK(containsText(report,
                     "ticks audio=2 explicit=3 wall=0 seeks=1 loop_resets=0 "
                     "timeline_resets=1\n"));
  CHECK(containsText(report,
                     "step_summary new=5 repeated=2 ended=2 dropped=3 "
                     "pacing_mismatches=0\n"));
  CHECK(containsText(report,
                     "videoout_owner=gnm_device videoout_opens_by_presenter=0 "
                     "flip_queue=gnm_device_async_triple_buffer\n"));
  CHECK(!containsText(report, "last_error="));
  renderer.shutdown();
}

// ---------------------------------------------------------------------------
// Auto-sync on direct service preload, fade opacity, overlay callback paths
// ---------------------------------------------------------------------------
void test_autosync_fade_overlay_and_report() {
  std::cout << "[test] Ps4VideoPresentation auto-sync/fade/overlay\n";

  Renderer renderer;
  CHECK(initSoftware(renderer));
  Ps4VideoPresenter presenter(renderer);
  Ps4PresentationFixture fx;
  CHECK(fx.build());

  VideoService service(makeServiceConfig(fx, presenter));
  service.setCatalog(fx.catalog);
  Ps4VideoPresentation bridge(service, presenter);

  // Direct service preload bypasses the bridge: presenter not configured yet.
  std::string error;
  CHECK_MSG(service.preload("0", &error), error);
  CHECK(service.state() == VideoServiceState::Ready);
  CHECK(presenter.hasFrame());
  CHECK(!presenter.isConfigured());
  CHECK(!bridge.configuredForService());
  CHECK_EQ(presenter.stats().uploads, 1);

  // 0.5 s fade-in.
  CHECK(service.play(0.5));
  CHECK(service.state() == VideoServiceState::FadingIn);

  PipelineDesc desc;
  desc.blend = dg::render::BlendMode::None;
  desc.filter = dg::render::FilterMode::Nearest;
  desc.wrap = dg::render::WrapMode::Clamp;
  const PipelineId overlayPipeline = renderer.createPipeline(desc, &error);
  CHECK(overlayPipeline != kInvalidPipeline);

  Ps4VideoPresentContext seen;
  int overlayCalls = 0;
  const Ps4VideoOverlayCallback overlay =
      [&](Renderer& r, const Ps4VideoPresentContext& context,
          std::string* err) -> bool {
    ++overlayCalls;
    seen = context;
    dg::render::Rect rect;
    rect.x = 0.0f;
    rect.y = 0.0f;
    rect.width = 8.0f;
    rect.height = 8.0f;
    return r.drawRect(overlayPipeline, dg::render::kInvalidTexture, rect,
                      Color::white(), UvRect::full(), err);
  };

  // --- Tick 1: auto-sync configures the presenter; opacity 0.5. -----------
  Ps4VideoPresentationTick t = bridge.tick(0.25, overlay);
  CHECK(t.active);
  CHECK(t.ok);
  CHECK(t.service.state == VideoServiceState::FadingIn);
  CHECK(!t.service.fadeInCompleted);
  CHECK(bridge.configuredForService());
  CHECK_EQ(presenter.stats().configureCalls, 1);
  CHECK(t.service.player.clockSource == ClockSource::Audio);
  CHECK(t.request.audioClock == &service.ps4AudioClock());
  CHECK(t.request.playing);
  CHECK(t.request.opacity == 0.5);
  CHECK(!t.request.ended);
  CHECK(!t.request.resetTimeline);
  CHECK(t.context.configured);
  CHECK(t.context.hasVideo);
  CHECK(t.context.pacerConfigured);
  CHECK(t.context.playing);
  CHECK(!t.context.paused);
  CHECK(!t.context.ended);
  CHECK(t.context.newFrame);
  CHECK(!t.context.repeated);
  CHECK(t.context.movieVisible);
  CHECK_EQ(t.context.frameIndex, 0);
  CHECK_EQ(t.context.pacerFrameIndex, 0);
  CHECK_NEAR(t.context.mediaTimeSeconds, 0.0, 1e-12);
  CHECK_NEAR(t.context.masterTimeSeconds, 0.0, 1e-12);
  CHECK_NEAR(t.context.durationSeconds, 1.0, 1e-12);
  CHECK_EQ(t.context.lap, 0);
  CHECK_EQ(t.context.droppedFrames, 0);
  CHECK_EQ(t.context.frameIndex, t.context.pacerFrameIndex);
  CHECK_NEAR(t.context.opacity, 0.5, 1e-9);
  // Overlay callback saw the same context and drew on top of the movie.
  CHECK_EQ(overlayCalls, 1);
  CHECK(seen.configured);
  CHECK(seen.movieVisible);
  CHECK(seen.frameIndex == 0);
  CHECK(seen.pacerFrameIndex == 0);
  CHECK_NEAR(seen.opacity, 0.5, 1e-9);
  CHECK_NEAR(seen.mediaTimeSeconds, 0.0, 1e-12);
  CHECK(seen.newFrame);
  CHECK_EQ(seen.surfaceWidth, 64);
  CHECK_EQ(seen.surfaceHeight, 36);
  CHECK_NEAR(seen.movieRect.x, 14.0, 1e-4);
  CHECK_NEAR(seen.movieRect.y, 0.0, 1e-4);
  CHECK_NEAR(seen.movieRect.width, 36.0, 1e-4);
  CHECK_NEAR(seen.movieRect.height, 36.0, 1e-4);
  CHECK_EQ(presenter.stats().overlayCalls, 1);
  CHECK_EQ(presenter.stats().overlayDrawCalls, 1);
  CHECK_EQ(presenter.stats().overlayRejects, 0);
  CHECK_EQ(presenter.stats().movieDraws, 1);
  CHECK_EQ(renderer.stats().draw_calls, 2);
  CHECK_EQ(presenter.stats().audioClockTicks, 1);
  CHECK_EQ(presenter.stats().explicitTimeTicks, 0);
  CHECK_EQ(presenter.stats().wallTimeTicks, 0);
  CHECK_EQ(presenter.stats().newFrameTicks, 1);
  CHECK_EQ(presenter.stats().pacingMismatches, 0);
  CHECK_EQ(bridge.ticks(), 1);
  CHECK_EQ(bridge.presentedTicks(), 1);
  CHECK_EQ(bridge.overlayTicks(), 1);
  CHECK_EQ(presenter.stats().overlayCalls, 1);

  // --- Tick 2: fade completes -> Playing opacity 1, frame repeated. -------
  t = bridge.tick(0.25);
  CHECK(t.active);
  CHECK(t.ok);
  CHECK(t.service.fadeInCompleted);
  CHECK(t.service.state == VideoServiceState::Playing);
  CHECK(t.service.player.clockSource == ClockSource::Audio);
  CHECK(t.request.playing);
  CHECK(t.request.opacity == 1.0);
  CHECK(t.request.audioClock == &service.ps4AudioClock());
  CHECK(t.context.opacity == 1.0);
  CHECK(t.context.playing);
  CHECK(!t.context.paused);
  CHECK(t.context.repeated);
  CHECK(!t.context.newFrame);
  CHECK(t.context.frameIndex == 0);
  CHECK(t.context.pacerFrameIndex == 0);
  CHECK(t.context.movieVisible);
  CHECK_EQ(t.context.droppedFrames, 0);
  CHECK_EQ(presenter.stats().movieDraws, 2);
  CHECK_EQ(presenter.stats().audioClockTicks, 2);
  CHECK_EQ(presenter.stats().repeatedTicks, 1);
  CHECK_EQ(presenter.stats().overlayCalls, 1);
  CHECK_EQ(bridge.overlayTicks(), 1);
  CHECK_EQ(bridge.presentedTicks(), 2);

  // --- Tick 3: audio reaches frame 1; failing overlay rejects the frame. ---
  feedAudioGrains(service, 19);
  const double audioTime1 = 19.0 * 256.0 / 48000.0;
  const Ps4VideoOverlayCallback failingOverlay =
      [](Renderer&, const Ps4VideoPresentContext&, std::string* err) -> bool {
    if (err != nullptr) {
      *err = "ui failure";
    }
    return false;
  };
  t = bridge.tick(1.0 / 60.0, failingOverlay);
  CHECK(t.active);
  CHECK(!t.ok);
  CHECK(containsText(t.error, "overlay rejected"));
  CHECK(containsText(t.error, "ui failure"));
  CHECK(t.service.framePresented);
  CHECK(t.service.frameIndex == 1);
  CHECK(t.service.player.clockSource == ClockSource::Audio);
  CHECK(t.request.audioClock == &service.ps4AudioClock());
  CHECK(t.context.frameIndex == 1);
  CHECK(t.context.pacerFrameIndex == 1);
  CHECK(t.context.newFrame);
  CHECK(!t.context.repeated);
  CHECK(t.context.movieVisible);
  CHECK_NEAR(t.context.mediaTimeSeconds, audioTime1, 1e-6);
  CHECK_NEAR(t.context.masterTimeSeconds, audioTime1, 1e-6);
  CHECK_EQ(t.context.lap, 0);
  CHECK_EQ(t.context.droppedFrames, 0);
  CHECK_EQ(presenter.stats().uploads, 2);
  CHECK_EQ(presenter.stats().textureUpdates, 1);
  CHECK_EQ(presenter.stats().audioClockTicks, 3);
  CHECK_EQ(presenter.stats().newFrameTicks, 2);
  CHECK_EQ(presenter.stats().movieDraws, 3);
  CHECK_EQ(presenter.stats().overlayCalls, 2);
  CHECK_EQ(presenter.stats().overlayDrawCalls, 1);
  CHECK_EQ(presenter.stats().overlayRejects, 1);
  CHECK_EQ(presenter.stats().presents, 3);
  CHECK_EQ(presenter.stats().presentFailures, 1);
  CHECK_EQ(presenter.stats().pacingMismatches, 0);
  CHECK_EQ(service.stats().framesPresented, 2);
  CHECK_EQ(bridge.ticks(), 3);
  CHECK_EQ(bridge.presentedTicks(), 2);  // failed tick not counted
  CHECK_EQ(bridge.overlayTicks(), 2);

  // --- Tick 4: same audio time, frame 1 repeated, overlay succeeds. --------
  int countCalls = 0;
  const Ps4VideoOverlayCallback countingOverlay =
      [&](Renderer&, const Ps4VideoPresentContext&, std::string*) -> bool {
    ++countCalls;
    return true;
  };
  t = bridge.tick(1.0 / 60.0, countingOverlay);
  CHECK(t.active);
  CHECK(t.ok);
  CHECK(t.service.player.clockSource == ClockSource::Audio);
  CHECK(!t.service.framePresented);
  CHECK(t.request.audioClock == &service.ps4AudioClock());
  CHECK(t.context.frameIndex == 1);
  CHECK(t.context.pacerFrameIndex == 1);
  CHECK(t.context.repeated);
  CHECK(!t.context.newFrame);
  CHECK(t.context.movieVisible);
  CHECK_NEAR(t.context.mediaTimeSeconds, audioTime1, 1e-6);
  CHECK_EQ(countCalls, 1);
  CHECK_EQ(presenter.stats().audioClockTicks, 4);
  CHECK_EQ(presenter.stats().repeatedTicks, 2);
  CHECK_EQ(presenter.stats().overlayCalls, 3);
  CHECK_EQ(presenter.stats().overlayDrawCalls, 1);
  CHECK_EQ(presenter.stats().overlayRejects, 1);
  CHECK_EQ(presenter.stats().presents, 4);
  CHECK_EQ(presenter.stats().presentFailures, 1);
  CHECK_EQ(presenter.stats().pacingMismatches, 0);
  CHECK_EQ(bridge.ticks(), 4);
  CHECK_EQ(bridge.presentedTicks(), 3);
  CHECK_EQ(bridge.overlayTicks(), 3);

  // Report: bridge + service + presenter state.
  const std::string report = bridge.makeReport();
  CHECK(containsText(report, "ps4_video_presentation\n"));
  CHECK(containsText(report,
                     "ticks=4 presented_ticks=3 overlay_ticks=3 "
                     "configured_for_service=1 observed_seeks=0\n"));
  CHECK(containsText(report,
                     "service_state=Playing "
                     "service_stats{preloads=1 play_calls=1 pause_calls=0 "
                     "stop_calls=0 updates=4 frames_presented=2 "
                     "frames_dropped=0 loops=0 ends=0 seeks=0 "
                     "upload_failures=0}\n"));
  CHECK(containsText(report, "ps4_video_presenter\n"));
  CHECK(containsText(report, "configured=1\n"));
  CHECK(containsText(report, "video_format=rgba8 width=8 height=8 fps=10.000 "
                             "frames=10 duration=1.000000\n"));
  CHECK(containsText(report, "uploads=2 rgba=2 yuv=0 upload_failures=0\n"));
  CHECK(containsText(report,
                     "texture_creates=1 texture_updates=1 texture_destroys=0\n"));
  CHECK(containsText(report,
                     "presents=4 present_failures=1 movie_draws=4 movie_skips=0 "
                     "movie_draw_failures=0\n"));
  CHECK(containsText(report,
                     "overlay_calls=3 overlay_draw_calls=1 overlay_rejects=1 "
                     "begin_failures=0 end_failures=0\n"));
  CHECK(containsText(report, "configure_calls=1 closed_calls=0\n"));
  CHECK(containsText(report,
                     "ticks audio=4 explicit=0 wall=0 seeks=0 loop_resets=0 "
                     "timeline_resets=0\n"));
  CHECK(containsText(report,
                     "step_summary new=2 repeated=2 ended=0 dropped=0 "
                     "pacing_mismatches=0\n"));
  CHECK(containsText(report,
                     "videoout_owner=gnm_device videoout_opens_by_presenter=0 "
                     "flip_queue=gnm_device_async_triple_buffer\n"));
  // The successful tick 4 clears lastError_ before presenting its frame.
  CHECK(!containsText(report, "last_error="));
  CHECK(containsText(report, "overlay_ticks=3"));
  renderer.shutdown();
}

// ---------------------------------------------------------------------------
// No-audio movie: service falls back to wall clock; bridge hands the pacer the
// explicit clip-local position (never the wall delta fallback) and no audio
// clock.
// ---------------------------------------------------------------------------
void test_no_audio_movie_explicit_time() {
  std::cout << "[test] Ps4VideoPresentation no-audio movie explicit time\n";

  Renderer renderer;
  CHECK(initSoftware(renderer));
  Ps4VideoPresenter presenter(renderer);
  Ps4PresentationFixture fx;
  CHECK(fx.build());

  VideoService service(makeServiceConfig(fx, presenter));
  service.setCatalog(fx.catalog);
  Ps4VideoPresentation bridge(service, presenter);

  PlaybackOptions options;
  options.loopCount = 0;
  options.playbackRate = 1.0;
  std::string error;
  CHECK_MSG(bridge.preload("1", options, &error), error);
  CHECK(service.state() == VideoServiceState::Ready);
  CHECK(!service.hasAudioTrack());
  CHECK(!service.ps4AudioClock().available());
  CHECK(service.activeAudioClock() == &service.ps4AudioClock());
  CHECK(bridge.configuredForService());
  CHECK(presenter.isConfigured());
  CHECK(presenter.hasFrame());

  CHECK(service.play(0.0));
  CHECK(service.state() == VideoServiceState::Playing);

  // Tick 1: wall clock 1/60 -> frame 0; request carries no audio clock.
  Ps4VideoPresentationTick t = bridge.tick(1.0 / 60.0);
  const double wallTime1 = 1.0 / 60.0;
  CHECK(t.active);
  CHECK(t.ok);
  CHECK(t.service.player.clockSource == ClockSource::Wall);
  CHECK(t.request.audioClock == nullptr);
  CHECK(t.request.hasMediaTime);
  CHECK_NEAR(t.request.mediaTimeSeconds, wallTime1, 1e-9);
  CHECK(t.request.playing);
  CHECK(t.request.opacity == 1.0);
  CHECK(!t.request.ended);
  CHECK(t.context.frameIndex == 0);
  CHECK(t.context.pacerFrameIndex == 0);
  CHECK(t.context.newFrame);
  CHECK(t.context.movieVisible);
  CHECK_NEAR(t.context.mediaTimeSeconds, wallTime1, 1e-9);
  CHECK_NEAR(t.context.masterTimeSeconds, wallTime1, 1e-9);
  CHECK_EQ(t.context.lap, 0);
  CHECK_EQ(presenter.stats().audioClockTicks, 0);
  CHECK_EQ(presenter.stats().explicitTimeTicks, 1);
  CHECK_EQ(presenter.stats().wallTimeTicks, 0);
  CHECK_EQ(presenter.stats().newFrameTicks, 1);
  CHECK_EQ(presenter.stats().pacingMismatches, 0);
  CHECK_EQ(service.stats().audioDrivenUpdates, 0);
  CHECK_EQ(service.stats().wallDrivenUpdates, 1);
  CHECK_EQ(service.stats().framesPresented, 1);  // preload frame 0

  // Tick 2: 0.1 s later -> wall 0.116667 s -> frame 1 uploaded and paced.
  t = bridge.tick(0.1);
  const double wallTime2 = wallTime1 + 0.1;
  CHECK(t.active);
  CHECK(t.ok);
  CHECK(t.service.framePresented);
  CHECK(t.service.frameIndex == 1);
  CHECK(t.service.player.clockSource == ClockSource::Wall);
  CHECK(t.request.audioClock == nullptr);
  CHECK(t.request.hasMediaTime);
  CHECK_NEAR(t.request.mediaTimeSeconds, wallTime2, 1e-9);
  CHECK(t.context.frameIndex == 1);
  CHECK(t.context.pacerFrameIndex == 1);
  CHECK(t.context.newFrame);
  CHECK(!t.context.repeated);
  CHECK(t.context.movieVisible);
  CHECK_NEAR(t.context.mediaTimeSeconds, wallTime2, 1e-9);
  CHECK_NEAR(t.context.masterTimeSeconds, wallTime2, 1e-9);
  CHECK_EQ(t.context.droppedFrames, 0);
  CHECK_EQ(presenter.stats().uploads, 2);
  CHECK_EQ(presenter.stats().audioClockTicks, 0);
  CHECK_EQ(presenter.stats().explicitTimeTicks, 2);
  CHECK_EQ(presenter.stats().wallTimeTicks, 0);
  CHECK_EQ(presenter.stats().newFrameTicks, 2);
  CHECK_EQ(presenter.stats().pacingMismatches, 0);
  CHECK_EQ(service.stats().audioDrivenUpdates, 0);
  CHECK_EQ(service.stats().wallDrivenUpdates, 2);
  CHECK_EQ(service.stats().framesPresented, 2);
  CHECK_EQ(bridge.ticks(), 2);
  CHECK_EQ(bridge.presentedTicks(), 2);
  CHECK_EQ(bridge.overlayTicks(), 0);

  const std::string report = bridge.makeReport();
  CHECK(containsText(report, "ps4_video_presentation\n"));
  CHECK(containsText(report,
                     "ticks=2 presented_ticks=2 overlay_ticks=0 "
                     "configured_for_service=1 observed_seeks=0\n"));
  CHECK(containsText(report, "service_state=Playing "));
  CHECK(containsText(report, "ticks audio=0 explicit=2 wall=0 "));
  CHECK(containsText(report,
                     "step_summary new=2 repeated=0 ended=0 dropped=0 "
                     "pacing_mismatches=0\n"));
  CHECK(!containsText(report, "last_error="));

  CHECK(service.stop());
  renderer.shutdown();
}

}  // namespace
}  // namespace dg::runtime::test

int main() {
  using namespace dg::runtime::test;
  test_make_service_config();
  test_inactive_tick_defaults();
  test_audio_driven_lifecycle();
  test_autosync_fade_overlay_and_report();
  test_no_audio_movie_explicit_time();

  std::cout << "\nSummary: " << g_checks << " checks, " << g_failures
            << " failures\n";
  if (g_failures == 0) {
    std::cout << "[PASS] dg_ps4_video_presentation_tests\n";
  } else {
    std::cout << "[FAIL] dg_ps4_video_presentation_tests\n";
  }
  return g_failures == 0 ? 0 : 1;
}
