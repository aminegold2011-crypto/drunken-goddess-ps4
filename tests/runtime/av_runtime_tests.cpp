// r25 runtime A/V scheduler integration tests: deterministic offline tests
// over the done r09 avsync, r21 VideoService, d04 renderer uploader, d06 mixer,
// d08 fixed-step GameLoop and the isolated r11 AvLoopAdapter hook.
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <iomanip>
#include <iostream>
#include <limits>
#include <memory>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

#include "runtime/av_loop_adapter.h"
#include "runtime/av_runtime.h"

#include "avsync/runtime_integration.h"
#include "core/game_loop.h"
#include "core/state_machine.h"
#include "dg/audio/audio_clip.hpp"
#include "dg/audio/mixer.hpp"
#include "render/renderer.h"
#include "test_harness.h"

namespace dg::runtime::test {

std::string g_av_runtime_session_hash;

namespace {

constexpr double kDt = 1.0 / 60.0;
constexpr uint64_t kFramesPerTick = 800;  // 800 / 48000 = 1/60 s

struct AvFixture {
  TempDir dir;
  VideoPathConfig paths;
  MovieCatalog catalog;
  dg::avsync::ManualPlatformTimer timer{0.0};
  MemoryFrameUploader mem;

  explicit AvFixture(const std::string& tag) : dir("avrt_" + tag) {
    paths.app0Root = (dir.path() / "app0").string();
    paths.app0Mount = "/app0";
  }

  // movie_00 = 10 frames @10fps (1.0 s), audio track
  // movie_01 = 8 frames @10fps (0.8 s), no audio track
  // movie_02 = 6 frames @10fps (0.6 s), audio track
  // movie_03 = 20 frames @10fps (2.0 s), audio track
  bool buildCatalog() {
    CompactMovieSpec audio;
    audio.filename = "T_EVENT_AUDIO.mp4";
    audio.category = "Event";
    audio.action = "copy";
    audio.hasAudio = true;
    audio.nbFrames = 10;

    CompactMovieSpec silent;
    silent.filename = "T_FAM_SILENT.mp4";
    silent.category = "Fam";
    silent.action = "copy";
    silent.hasAudio = false;
    silent.nbFrames = 8;
    silent.outputHasCtts = false;

    CompactMovieSpec shortAudio;
    shortAudio.filename = "T_PLAYER_SHORT.mp4";
    shortAudio.category = "Player";
    shortAudio.action = "transcode";
    shortAudio.hasAudio = true;
    shortAudio.nbFrames = 6;

    CompactMovieSpec longAudio;
    longAudio.filename = "T_EVENT_LONG.mp4";
    longAudio.category = "Event";
    longAudio.action = "copy";
    longAudio.hasAudio = true;
    longAudio.nbFrames = 20;

    return buildCompactCatalog({audio, silent, shortAudio, longAudio},
                               &catalog, nullptr);
  }

  std::string payloadPath(int index) const {
    return (dir.path() / "app0" / "movies" /
            ("movie_0" + std::to_string(index) + ".mp4"))
        .string();
  }

  bool writeClips() const {
    return writeSyntheticDgfv(payloadPath(0), 8, 8, 10, 1, 10) &&
           writeSyntheticDgfv(payloadPath(1), 8, 8, 10, 1, 8) &&
           writeSyntheticDgfv(payloadPath(2), 8, 8, 10, 1, 6) &&
           writeSyntheticDgfv(payloadPath(3), 8, 8, 10, 1, 20);
  }

  bool setup() { return buildCatalog() && writeClips(); }

  AvRuntimeConfig runtimeConfig() {
    AvRuntimeConfig cfg;
    cfg.video.paths = paths;
    cfg.video.backend = VideoBackendKind::HostDgfv;
    cfg.video.uploader = &mem;
    // Deliberately non-External: AvRuntime must force External + its adapter.
    cfg.video.audioSync = AudioSyncMode::AudioMaster;
    cfg.video.advanceAudioMasterInUpdate = true;
    cfg.timer = &timer;
    return cfg;
  }
};

dg::core::LoopConfig fixedLoopConfig() {
  dg::core::LoopConfig cfg;
  cfg.mode = dg::core::StepMode::Fixed;
  cfg.fixed_dt = kDt;
  cfg.max_fixed_steps_per_frame = 8;
  cfg.max_frame_dt = 0.25;
  cfg.stop_on_empty_stack = true;
  return cfg;
}

struct SimProbe {
  uint64_t updates = 0;
  uint64_t renders = 0;
  double lastDt = 0.0;
  double lastAlpha = -1.0;
  double simulatedTime = 0.0;
  const AvRuntime* runtime = nullptr;
  uint32_t lastUpdateVideoFrame = dg::video::VideoPlayer::kInvalidFrame;
  uint32_t lastRenderVideoFrame = dg::video::VideoPlayer::kInvalidFrame;
  dg::render::TextureId lastRenderTexture = dg::render::kInvalidTexture;
  bool lastUpdateSawActive = false;
};

class ProbeState final : public dg::core::State {
 public:
  explicit ProbeState(SimProbe* probe) : probe_(probe) {}

  std::string_view name() const override { return "r25-probe"; }

  void update(dg::core::StateMachine&,
              const dg::core::TickContext& ctx) override {
    ++probe_->updates;
    probe_->lastDt = ctx.dt;
    probe_->simulatedTime = ctx.elapsed;
    if (probe_->runtime != nullptr) {
      probe_->lastUpdateSawActive = probe_->runtime->video().isActive();
      probe_->lastUpdateVideoFrame =
          probe_->runtime->video().currentFrameIndex();
    }
  }

  void render(const dg::core::StateMachine&,
              dg::core::RenderContext& ctx) const override {
    ++probe_->renders;
    probe_->lastAlpha = ctx.interpolation_alpha;
    if (probe_->runtime != nullptr) {
      probe_->lastRenderVideoFrame =
          probe_->runtime->video().currentFrameIndex();
      probe_->lastRenderTexture = probe_->runtime->video().textureId();
    }
  }

 private:
  SimProbe* probe_ = nullptr;
};

struct SimRig {
  SimProbe probe;
  dg::core::StateMachine machine;
  dg::core::GameLoop loop;

  explicit SimRig(const dg::core::LoopConfig& config = fixedLoopConfig())
      : loop(machine, config) {}

  bool init(const AvRuntime* runtime = nullptr) {
    probe.runtime = runtime;
    machine.request_push(std::make_unique<ProbeState>(&probe));
    return machine.apply_transitions() == 1;
  }
};

AvFrameReport stepAudio(AvRuntime& runtime, dg::avsync::ManualPlatformTimer& timer,
                        uint64_t frames = kFramesPerTick, double dt = kDt) {
  timer.advance(dt);
  if (frames > 0) {
    runtime.onSamplesRendered(frames);
  }
  return runtime.tickFrame();
}

AvFrameReport stepPaused(AvRuntime& runtime,
                         dg::avsync::ManualPlatformTimer& timer,
                         double dt = kDt) {
  timer.advance(dt);
  return runtime.tickFrame();
}

bool nearColor(const dg::render::Color& actual,
               const dg::render::Color& expected, int tolerance = 1) {
  const auto close = [tolerance](uint8_t a, uint8_t b) {
    const int diff = static_cast<int>(a) - static_cast<int>(b);
    return diff >= -tolerance && diff <= tolerance;
  };
  return close(actual.r, expected.r) && close(actual.g, expected.g) &&
         close(actual.b, expected.b) && close(actual.a, expected.a);
}

std::shared_ptr<const dg::audio::AudioClip> makeLoopClip() {
  std::vector<float> samples(48 * 2);
  for (size_t i = 0; i < 48; ++i) {
    samples[i * 2 + 0] = 0.25f;
    samples[i * 2 + 1] = -0.125f;
  }
  return std::make_shared<const dg::audio::AudioClip>(
      samples, 48000, dg::audio::kMixChannels);
}

uint64_t fnv1aUpdate(uint64_t hash, const std::string& text) {
  for (const char c : text) {
    hash ^= static_cast<uint64_t>(static_cast<unsigned char>(c));
    hash *= 1099511628211ULL;
  }
  return hash;
}

// ---------------------------------------------------------------------------
// 1. Clock ownership and config forcing
// ---------------------------------------------------------------------------
void testOwnershipAndAdapterWiring() {
  AvFixture fx("own");
  CHECK(fx.setup());

  AvRuntimeConfig cfg = fx.runtimeConfig();
  AvRuntime runtime(cfg);
  CHECK(runtime.video().config().audioSync == AudioSyncMode::External);
  CHECK(runtime.video().config().externalAudioClock ==
        &runtime.externalAudioClock());
  CHECK(!runtime.video().config().advanceAudioMasterInUpdate);
  CHECK(runtime.externalAudioClock().clock() == &runtime.masterClock());
  CHECK(&runtime.masterClock() == &runtime.scheduler().clock());
  CHECK(runtime.video().activeAudioClock() == nullptr);  // no movie loaded
  CHECK(!runtime.scheduler().hasVideo());
  CHECK(runtime.scheduler().gameLoop() == nullptr);
  CHECK(!runtime.isRunning());
  CHECK(!runtime.isPlayingMovie());
  CHECK(runtime.masterClock().audioAvailable());
  CHECK(runtime.externalAudioClock().available());
  CHECK(!runtime.externalAudioClock().isPlaying());
  CHECK(runtime.audioPump().mixer() == nullptr);
  CHECK(runtime.audioPump().clock() == &runtime.masterClock());

  // Idle tick: clock paused, video inactive, no simulation, zero delta.
  const AvFrameReport idle = runtime.tickFrame();
  CHECK(idle.frame == 1);
  CHECK(!idle.clockRunning);
  CHECK(!idle.clockRunningAfter);
  CHECK(idle.master == dg::avsync::ClockMaster::Paused);
  CHECK(idle.presentationDeltaSeconds == 0.0);
  CHECK(!idle.videoActive);
  CHECK(idle.videoState == VideoServiceState::Idle);
  CHECK(!idle.hasGameLoop);
  CHECK(runtime.stats().frames == 1);
  CHECK(runtime.stats().pausedFrames == 1);
  CHECK(runtime.stats().playingFrames == 0);
  CHECK(runtime.masterClock().stats().updates == 1);
  CHECK(runtime.masterClock().stats().pausedUpdates == 1);

  // Silent movie forces the platform timeline even though runtime audio is
  // available; audio movie restores master-clock availability.
  runtime.setCatalog(fx.catalog);
  CHECK(runtime.preloadMovie("1"));  // no audio track
  CHECK(runtime.video().state() == VideoServiceState::Ready);
  CHECK(!runtime.video().hasAudioTrack());
  CHECK(runtime.video().activeAudioClock() == nullptr);
  CHECK(!runtime.masterClock().audioAvailable());
  CHECK(!runtime.externalAudioClock().available());
  CHECK(!runtime.masterClock().audioAvailable());
  CHECK(runtime.preloadMovie("0"));
  CHECK(runtime.video().hasAudioTrack());
  CHECK(runtime.video().activeAudioClock() ==
        &runtime.externalAudioClock());
  CHECK(runtime.masterClock().audioAvailable());
  CHECK(runtime.externalAudioClock().available());
  CHECK(runtime.externalAudioClock().mediaTimeSeconds() == 0.0);

  // Runtime audio-output toggle propagates to the single master clock.
  CHECK(runtime.setAudioAvailable(false));
  CHECK(!runtime.audioAvailable());
  CHECK(!runtime.masterClock().audioAvailable());
  CHECK(!runtime.externalAudioClock().available());
  CHECK(runtime.setAudioAvailable(true));
  CHECK(runtime.audioAvailable());
  CHECK(runtime.masterClock().audioAvailable());
  CHECK(runtime.externalAudioClock().available());
  CHECK(runtime.video().stats().audioMasterUpdates == 0);

  // useAudioMaster = false pins the clock to the platform timeline.
  fx.timer.reset(0.0);
  fx.mem.reset();
  AvRuntimeConfig noMasterCfg = fx.runtimeConfig();
  noMasterCfg.useAudioMaster = false;
  AvRuntime runtimeNoMaster(noMasterCfg);
  runtimeNoMaster.setCatalog(fx.catalog);
  CHECK(!runtimeNoMaster.masterClock().audioAvailable());
  CHECK(!runtimeNoMaster.externalAudioClock().available());
  CHECK(runtimeNoMaster.preloadMovie("0"));
  CHECK(runtimeNoMaster.play(0.0));
  CHECK(runtimeNoMaster.isRunning());
  fx.timer.advance(kDt);
  runtimeNoMaster.onSamplesRendered(kFramesPerTick);
  const AvFrameReport r = runtimeNoMaster.tickFrame();
  CHECK(r.clockRunning);
  CHECK(r.master == dg::avsync::ClockMaster::PlatformTimer);
  CHECK_NEAR(r.presentationDeltaSeconds, kDt, 1e-6);
  CHECK_NEAR(r.presentationSeconds, kDt, 1e-6);
  CHECK_NEAR(r.audioSeconds, 0.0, 1e-9);  // samples ignored: audio unavailable
  CHECK(runtimeNoMaster.masterClock().stats().audioDrivenUpdates == 0);
  CHECK(runtimeNoMaster.video().stats().wallDrivenUpdates == 1);
  CHECK(runtimeNoMaster.video().stats().audioDrivenUpdates == 0);
  CHECK(runtimeNoMaster.setAudioAvailable(true));  // still pinned
  CHECK(!runtimeNoMaster.masterClock().audioAvailable());

  // Manifest shortcut passthrough (metadata only; payloads are not needed).
  AvRuntime runtimeManifest(fx.runtimeConfig());
  ManifestValidationReport manifestReport;
  std::string manifestError;
  CHECK_MSG(runtimeManifest.loadManifest(DG_PREPARED_MANIFEST_PATH,
                                         &manifestReport, &manifestError),
            manifestError);
  CHECK(manifestReport.ok);
  CHECK(runtimeManifest.video().catalog().size() == 85);
}

// ---------------------------------------------------------------------------
// 2. Drift slew, forward/backward hard resync, stall fallback
// ---------------------------------------------------------------------------
void testDriftSlewAndForwardResync() {
  AvFixture fx("drift");
  CHECK(fx.setup());

  SimRig rig;
  CHECK(rig.init());

  AvRuntimeConfig cfg = fx.runtimeConfig();
  cfg.gameLoop = &rig.loop;
  cfg.clock.stallTimeoutSeconds = 0.5;
  cfg.clock.maxSlewRate = 0.05;
  cfg.clock.hardResyncThresholdSeconds = 0.25;
  AvRuntime runtime(cfg);
  rig.probe.runtime = &runtime;
  runtime.setCatalog(fx.catalog);
  CHECK(runtime.preloadMovie("0"));
  CHECK(runtime.play(0.0));

  // Tick 1: first sample locks presentation to the audio timeline.
  AvFrameReport r = stepAudio(runtime, fx.timer, 800);
  CHECK(r.frame == 1);
  CHECK(r.clockRunning);
  CHECK(r.masterDuringTick == dg::avsync::ClockMaster::AudioSamples);
  CHECK(r.master == dg::avsync::ClockMaster::AudioSamples);
  CHECK_NEAR(r.presentationSeconds, 800.0 / 48000.0, 1e-9);
  CHECK_NEAR(r.presentationDeltaSeconds, kDt, 1e-6);
  CHECK_NEAR(r.effectiveRate, 1.0, 1e-6);
  CHECK(r.simTicksRun == 1);
  CHECK(r.simDroppedSteps == 0);
  CHECK(r.simRendered);
  CHECK(r.hasGameLoop);
  CHECK(r.interpolationAlpha >= 0.0 && r.interpolationAlpha <= 1.0);
  CHECK(runtime.masterClock().stats().hardResyncs == 0);
  CHECK_NEAR(runtime.masterClock().snapshot().residualSeconds, 0.0, 1e-9);
  CHECK_NEAR(runtime.masterClock().snapshot().slewRate, 0.0, 1e-12);
  CHECK(r.videoState == VideoServiceState::Playing);
  CHECK(r.frameIndex == 0);
  CHECK(rig.probe.updates == 1);
  CHECK(rig.probe.renders == 1);

  // Tick 2: matching audio rate keeps zero residual/drift.
  r = stepAudio(runtime, fx.timer, 800);
  CHECK_NEAR(r.presentationSeconds, 1600.0 / 48000.0, 1e-9);
  CHECK_NEAR(r.presentationDeltaSeconds, kDt, 1e-6);
  CHECK_NEAR(r.effectiveRate, 1.0, 1e-6);
  CHECK_NEAR(r.driftSeconds, 0.0, 1e-6);
  CHECK(runtime.masterClock().stats().hardResyncs == 0);
  CHECK(r.simTicksRun == 1);

  // Tick 3: 1600 frames rendered (double rate) creates a small positive
  // residual that is corrected by bounded slew (+5%), not a hard resync.
  r = stepAudio(runtime, fx.timer, 1600);
  const double expectedAudio = 3200.0 / 48000.0;
  CHECK(r.master == dg::avsync::ClockMaster::AudioSamples);
  CHECK_NEAR(r.audioSeconds, expectedAudio, 1e-9);
  // Residual = audioSeconds - (previous presentation + realDt) = 1/60 s;
  // drift = audioSeconds - platformExpected (3/60 s) = 1/60 s.
  CHECK_NEAR(runtime.masterClock().snapshot().residualSeconds, kDt, 1e-6);
  CHECK_NEAR(runtime.masterClock().snapshot().slewRate, 0.05, 1e-6);
  CHECK_NEAR(r.driftSeconds, kDt, 1e-6);
  CHECK_NEAR(r.presentationSeconds, 3.0 * kDt + 0.05 * kDt, 1e-6);
  CHECK_NEAR(r.presentationDeltaSeconds, kDt * 1.05, 1e-6);
  CHECK_NEAR(r.effectiveRate, 1.05, 1e-6);
  CHECK(runtime.masterClock().stats().hardResyncs == 0);
  CHECK(runtime.masterClock().stats().maxAbsSlewRate <= 0.05 + 1e-9);
  CHECK_NEAR(runtime.masterClock().stats().maxAbsSlewRate, 0.05, 1e-6);
  CHECK(r.simTicksRun == 1);
  CHECK(r.simDroppedSteps == 0);

  // Tick 4: a large positive residual (> 0.25 s) hard-resyncs presentation to
  // the audio timeline; the resulting large sim delta is clamped/dropped by
  // the d08 GameLoop (max_frame_dt 0.25, max 8 fixed steps).
  const double beforeJumpPresentation = r.presentationSeconds;
  const uint64_t beforeSimTicks = rig.loop.stats().ticks;
  r = stepAudio(runtime, fx.timer, 800 + 24000);
  CHECK(r.master == dg::avsync::ClockMaster::AudioSamples);
  CHECK(runtime.masterClock().stats().hardResyncs == 1);
  const double jumpAudio = expectedAudio + (24800.0 / 48000.0);
  CHECK_NEAR(r.audioSeconds, jumpAudio, 1e-9);
  CHECK_NEAR(r.presentationSeconds, jumpAudio, 1e-9);
  CHECK(r.presentationDeltaSeconds > 0.5);
  CHECK_NEAR(r.presentationDeltaSeconds,
             jumpAudio - beforeJumpPresentation, 1e-6);
  CHECK(r.effectiveRate > 1.0);
  CHECK(r.simTicksRun == 8);
  CHECK(r.simDroppedSteps == 7);
  CHECK(r.simRendered);
  CHECK(rig.loop.stats().dropped_steps == 7);
  CHECK(rig.loop.stats().ticks == beforeSimTicks + 8);
  // clamped_time records the excess removed above max_frame_dt (0.25 s).
  CHECK_NEAR(rig.loop.stats().clamped_time,
             r.presentationDeltaSeconds - 0.25, 1e-6);
  CHECK_NEAR(rig.probe.simulatedTime, 11.0 / 60.0, 1e-6);
  // Forward resync moved the video to the matching frame; the same tick's
  // simulation render observed that newly uploaded frame.
  CHECK(r.frameIndex == 5);
  CHECK(r.videoFramePresented);
  CHECK(rig.probe.lastRenderVideoFrame == 5);
  CHECK(rig.probe.lastUpdateVideoFrame == 5);
  CHECK(fx.mem.lastFrameIndex == 5);
  CHECK(runtime.stats().videoFramesDropped >= 1);
  CHECK(runtime.masterClock().stats().seeks == 0);
  CHECK(runtime.stats().videoUploadFailures == 0);
}

void testStallFallbackAndBackwardResync() {
  AvFixture fx("back");
  CHECK(fx.setup());

  SimRig rig;
  CHECK(rig.init());

  AvRuntimeConfig cfg = fx.runtimeConfig();
  cfg.gameLoop = &rig.loop;
  AvRuntime runtime(cfg);
  rig.probe.runtime = &runtime;
  runtime.setCatalog(fx.catalog);
  CHECK(runtime.preloadMovie("0"));
  CHECK(runtime.play(0.0));

  // Tick 1: audio lock at 1/60 s.
  AvFrameReport r = stepAudio(runtime, fx.timer, 800);
  CHECK_NEAR(r.presentationSeconds, kDt, 1e-9);
  CHECK(r.master == dg::avsync::ClockMaster::AudioSamples);
  CHECK(r.simTicksRun == 1);
  CHECK(rig.probe.renders == 1);

  // 31 ticks with no audio samples: extrapolates for 0.5 s then falls back to
  // the platform timeline without losing monotonicity.
  int stalledTicks = 0;
  double prevPresentation = r.presentationSeconds;
  for (int i = 0; i < 31; ++i) {
    r = stepAudio(runtime, fx.timer, 0);
    CHECK(r.clockRunning);
    CHECK(r.presentationDeltaSeconds > 0.0);
    CHECK(r.presentationSeconds > prevPresentation);
    prevPresentation = r.presentationSeconds;
    CHECK(r.simTicksRun == 1);
    CHECK(r.simDroppedSteps == 0);
    if (r.audioStalled) {
      ++stalledTicks;
      CHECK(r.master == dg::avsync::ClockMaster::PlatformTimer);
    }
  }
  CHECK(stalledTicks == 2);
  CHECK(runtime.masterClock().stats().stallFallbacks == 1);
  CHECK_NEAR(r.presentationSeconds, 32.0 * kDt, 1e-6);
  CHECK_NEAR(r.audioSeconds, 800.0 / 48000.0, 1e-9);
  CHECK(runtime.stats().stalledFrames == 2);
  CHECK(runtime.stats().underrunFrames == 0);
  // Video remains on the master clock (single fallback inside r09).
  CHECK(runtime.video().stats().audioFallbackUpdates == 0);
  CHECK(runtime.video().stats().audioDrivenUpdates == 32);
  const uint64_t rendersBeforeBack = rig.probe.renders;
  const uint64_t simTicksBeforeBack = runtime.stats().simTicksRun;
  const uint64_t simRendersBeforeBack = runtime.stats().simFramesRendered;
  const double simTimeBeforeBack = rig.loop.stats().simulated_time;

  // Tick 34: audio resumes only 0.0333 s of media time while presentation was
  // at 0.5333 s => negative residual > hardResyncThreshold => backward snap.
  // The negative presentation delta is clamped to 0: simulation never rewinds.
  r = stepAudio(runtime, fx.timer, 800);
  CHECK(r.clockRunning);
  CHECK(r.clockRunningAfter);
  CHECK(r.masterDuringTick == dg::avsync::ClockMaster::AudioSamples);
  CHECK(r.master == dg::avsync::ClockMaster::AudioSamples);
  CHECK(!r.audioStalled);
  CHECK(runtime.masterClock().stats().hardResyncs == 1);
  CHECK_NEAR(r.audioSeconds, 1600.0 / 48000.0, 1e-9);
  CHECK_NEAR(r.presentationSeconds, 1600.0 / 48000.0, 1e-9);
  CHECK(runtime.masterClock().snapshot().presentationDeltaSeconds < 0.0);
  CHECK(r.presentationDeltaSeconds == 0.0);
  CHECK(r.simTicksRun == 0);
  CHECK(r.simDroppedSteps == 0);
  CHECK(!r.simRendered);
  CHECK(r.hasGameLoop);
  CHECK(rig.probe.renders == rendersBeforeBack);
  CHECK(runtime.stats().simTicksRun == simTicksBeforeBack);
  CHECK(runtime.stats().simFramesRendered == simRendersBeforeBack);
  CHECK_NEAR(rig.loop.stats().simulated_time, simTimeBeforeBack, 1e-9);
  // Video follows the snapped clock back to frame 0; no stale frame.
  CHECK(r.frameIndex == 0);
  CHECK(r.videoFramePresented);
  CHECK(rig.probe.lastRenderVideoFrame ==
        5);  // last render happened before the snap tick

  // Tick 35: audio timeline continues from the snapped position; sim resumes.
  r = stepAudio(runtime, fx.timer, 800);
  CHECK(r.master == dg::avsync::ClockMaster::AudioSamples);
  CHECK_NEAR(r.presentationSeconds, 2400.0 / 48000.0, 1e-9);
  CHECK_NEAR(r.presentationDeltaSeconds, kDt, 1e-6);
  CHECK(r.simTicksRun == 1);
  CHECK(runtime.masterClock().stats().hardResyncs == 1);
  CHECK(rig.probe.renders == rendersBeforeBack + 1);
  CHECK_NEAR(rig.loop.stats().simulated_time, simTimeBeforeBack + kDt, 1e-6);
  CHECK(rig.probe.lastRenderVideoFrame == 0);
}

// ---------------------------------------------------------------------------
// 3. Audio master with real d06 Mixer pump, underrun fallback/recovery
// ---------------------------------------------------------------------------
void testMixerPumpUnderrunAndAudioToggle() {
  AvFixture fx("mix");
  CHECK(fx.setup());

  dg::audio::Mixer mixer(48000);
  const auto clip = makeLoopClip();
  CHECK(clip->frameCount() == 48);
  dg::audio::VoiceParams voiceParams;
  voiceParams.bus = dg::audio::BusId::BGM;
  voiceParams.loop = true;
  const dg::audio::VoiceHandle voice = mixer.addOneShot(clip, voiceParams);
  CHECK(voice != dg::audio::kInvalidVoiceHandle);

  AvRuntimeConfig cfg = fx.runtimeConfig();
  cfg.mixer = &mixer;
  AvRuntime runtime(cfg);
  CHECK(runtime.audioPump().mixer() == &mixer);
  runtime.setCatalog(fx.catalog);
  CHECK(runtime.preloadMovie("0"));
  CHECK(runtime.play(0.0));

  std::vector<float> buffer(static_cast<size_t>(kFramesPerTick) * 2, 0.0f);
  for (int tick = 1; tick <= 10; ++tick) {
    fx.timer.advance(kDt);
    runtime.renderAudio(buffer.data(), kFramesPerTick);
    const AvFrameReport r = runtime.tickFrame();
    CHECK(r.clockRunning);
    CHECK(r.master == dg::avsync::ClockMaster::AudioSamples);
    CHECK(r.masterDuringTick == dg::avsync::ClockMaster::AudioSamples);
    CHECK_NEAR(r.audioSeconds, tick * kDt, 1e-6);
    CHECK_NEAR(r.presentationSeconds, tick * kDt, 1e-6);
    CHECK_NEAR(r.driftSeconds, 0.0, 1e-6);
    CHECK_NEAR(r.presentationDeltaSeconds, kDt, 1e-6);
    CHECK(!r.audioStalled);
    CHECK(!r.underrun);
    CHECK(r.simTicksRun == 0);  // no game loop attached
    CHECK(r.interpolationAlpha == 1.0);
    CHECK(std::isfinite(buffer[0]));
    CHECK_NEAR(r.videoPositionSeconds, tick * kDt, 1e-6);
    if (tick == 6) {
      CHECK(r.frameIndex == 1);
      CHECK(r.videoFramePresented);
    }
  }
  CHECK(runtime.audioPump().callbacks() == 10);
  CHECK(runtime.audioPump().framesRendered() == 10 * kFramesPerTick);
  CHECK(runtime.audioPump().underrunReports() == 0);
  CHECK(runtime.masterClock().snapshot().renderedFrames ==
        10 * kFramesPerTick);
  CHECK(runtime.masterClock().stats().audioDrivenUpdates == 10);
  CHECK(runtime.video().stats().audioDrivenUpdates == 10);
  CHECK(runtime.video().stats().wallDrivenUpdates == 0);
  CHECK(runtime.video().stats().audioFallbackUpdates == 0);
  CHECK(runtime.video().stats().audioMasterUpdates == 0);
  CHECK(runtime.video().stats().framesPresented == 2);  // preload 0 + frame 1

  // Static AudioRenderCallback trampoline follows the same pump path.
  std::fill(buffer.begin(), buffer.end(), 0.0f);
  AvRuntime::audioRenderCallback(&runtime, buffer.data(), kFramesPerTick);
  CHECK(runtime.audioPump().callbacks() == 11);
  CHECK(runtime.audioPump().framesRendered() == 11 * kFramesPerTick);

  // Tick 11 consumes the callback's block; audio still drives the clock.
  fx.timer.advance(kDt);
  AvFrameReport r = runtime.tickFrame();
  CHECK(r.clockRunning);
  CHECK(r.master == dg::avsync::ClockMaster::AudioSamples);
  CHECK_NEAR(r.presentationSeconds, 11.0 * kDt, 1e-6);
  CHECK_NEAR(r.audioSeconds, 11.0 * kDt, 1e-6);

  // Sink starvation with no new samples on the next update:
  // notifyUnderrun(120) falls back to the platform timeline while still
  // running and counts the underrun once.
  runtime.notifyUnderrun(120);
  fx.timer.advance(kDt);
  r = runtime.tickFrame();
  CHECK(r.clockRunning);
  CHECK(r.master == dg::avsync::ClockMaster::PlatformTimer);
  CHECK(r.audioStalled);
  CHECK(r.underrun);
  CHECK(r.underrun == runtime.masterClock().snapshot().underrunActive);
  CHECK_NEAR(r.presentationDeltaSeconds, kDt, 1e-6);
  CHECK_NEAR(r.presentationSeconds, 12.0 * kDt, 1e-6);
  CHECK_NEAR(r.audioSeconds, 11.0 * kDt, 1e-9);
  CHECK(runtime.masterClock().stats().underruns == 1);
  CHECK(runtime.masterClock().stats().underrunFrames == 120);
  CHECK(runtime.masterClock().stats().hardResyncs == 0);
  CHECK(runtime.stats().underrunFrames == 1);
  CHECK(runtime.stats().stalledFrames == 1);
  // Still driven by the master clock (which is monotonic on fallback), so the
  // d11 player does not apply a second fallback.
  CHECK(runtime.video().stats().audioFallbackUpdates == 0);
  CHECK(runtime.video().stats().audioDrivenUpdates == 12);
  const uint64_t audioDrivenBefore = runtime.video().stats().audioDrivenUpdates;
  (void)audioDrivenBefore;

  // Underrun recovery: next rendered block advances samples; underrun clears
  // and the clock re-locks with bounded negative slew (audio is 1/60 behind
  // the platform prediction).
  fx.timer.advance(kDt);
  runtime.renderAudio(buffer.data(), kFramesPerTick);
  r = runtime.tickFrame();
  CHECK(r.clockRunning);
  CHECK(r.master == dg::avsync::ClockMaster::AudioSamples);
  CHECK(!r.audioStalled);
  CHECK(!r.underrun);
  CHECK(!runtime.masterClock().underrunActive());
  CHECK(runtime.masterClock().stats().underruns == 1);
  CHECK(runtime.masterClock().stats().hardResyncs == 0);
  CHECK_NEAR(r.audioSeconds, 12.0 * kDt, 1e-6);
  CHECK_NEAR(runtime.masterClock().snapshot().residualSeconds, -kDt, 1e-6);
  CHECK_NEAR(runtime.masterClock().snapshot().slewRate, -0.05, 1e-6);
  CHECK_NEAR(r.effectiveRate, 0.95, 1e-6);
  CHECK(r.presentationDeltaSeconds > 0.0 &&
        r.presentationDeltaSeconds < kDt);

  // Continued rendering drains the residual at the bounded slew rate
  // (effectiveRate 0.95) and then returns to effectiveRate 1.0 without any
  // hard resync.
  bool sawSteadyRate = false;
  for (int tick = 0; tick < 25; ++tick) {
    fx.timer.advance(kDt);
    runtime.renderAudio(buffer.data(), kFramesPerTick);
    r = runtime.tickFrame();
    CHECK(r.master == dg::avsync::ClockMaster::AudioSamples);
    CHECK(!r.underrun);
    CHECK(r.presentationDeltaSeconds > 0.0);
    CHECK(r.presentationDeltaSeconds <= kDt + 1e-6);
    CHECK(r.effectiveRate <= 1.0 + 1e-6);
    CHECK(r.effectiveRate >= 0.95 - 1e-6);
    if (std::fabs(r.effectiveRate - 1.0) < 1e-6) {
      sawSteadyRate = true;
    }
  }
  CHECK(sawSteadyRate);
  CHECK(runtime.masterClock().stats().hardResyncs == 0);
  CHECK(runtime.masterClock().stats().underruns == 1);
  CHECK(runtime.audioPump().callbacks() == 37);  // 10 + 1 trampoline + 26
  CHECK(runtime.video().stats().audioFallbackUpdates == 0);

  // Runtime audio-unavailable toggle while playing:
  const size_t tickIndex = 20;  // 0.3333 s position
  const double positionBefore = runtime.video().positionSeconds();
  CHECK(runtime.setAudioAvailable(false));
  CHECK(!runtime.masterClock().audioAvailable());
  CHECK(!runtime.externalAudioClock().available());
  fx.timer.advance(kDt);
  runtime.renderAudio(buffer.data(), kFramesPerTick);  // ignored by clock
  r = runtime.tickFrame();
  CHECK(r.clockRunning);
  CHECK(r.master == dg::avsync::ClockMaster::PlatformTimer);
  CHECK_NEAR(r.presentationDeltaSeconds, kDt, 1e-6);
  // d11 falls back to its own wall timeline, which gained one tick relative
  // to the audio timeline during the underrun/slew recovery above; it advances
  // monotonically without hard resync or a stalled frame.
  CHECK(r.videoPositionSeconds > positionBefore);
  CHECK(r.videoPositionSeconds <= positionBefore + 2.0 * kDt + 1e-5);
  CHECK(runtime.video().stats().wallDrivenUpdates >= 1);
  const uint64_t wallUpdates = runtime.video().stats().wallDrivenUpdates;
  (void)tickIndex;

  // Re-enabling audio restores master-clock driving; samples advance and the
  // player returns to the audio clock source.
  CHECK(runtime.setAudioAvailable(true));
  CHECK(runtime.masterClock().audioAvailable());
  fx.timer.advance(kDt);
  runtime.renderAudio(buffer.data(), kFramesPerTick);
  r = runtime.tickFrame();
  CHECK(r.clockRunning);
  CHECK(r.master == dg::avsync::ClockMaster::AudioSamples);
  CHECK_NEAR(r.audioSeconds, 38.0 * kDt, 1e-6);
  CHECK(runtime.video().stats().wallDrivenUpdates == wallUpdates);
  CHECK(runtime.masterClock().stats().platformFallbackUpdates >= 2);
  CHECK(runtime.makeReport().find("AvRuntime report") != std::string::npos);
  CHECK(runtime.makeReport().find("audio_available=true") !=
        std::string::npos);
}

// ---------------------------------------------------------------------------
// 4. Transport: preload/play fade-in/pause/resume, seek single clock epoch
// ---------------------------------------------------------------------------
void testPreloadFadeInPauseResume() {
  AvFixture fx("trans");
  CHECK(fx.setup());

  SimRig rig;
  CHECK(rig.init());

  AvRuntimeConfig cfg = fx.runtimeConfig();
  cfg.gameLoop = &rig.loop;
  cfg.video.defaultFadeInSeconds = 0.0;
  AvRuntime runtime(cfg);
  rig.probe.runtime = &runtime;
  runtime.setCatalog(fx.catalog);

  dg::video::PlaybackOptions options;
  options.autoplay = true;   // must be ignored by AvRuntime::preloadMovie
  options.loopCount = 0;
  options.playbackRate = 1.0;
  CHECK(runtime.preloadMovie("0", options));
  CHECK(runtime.video().state() == VideoServiceState::Ready);
  CHECK(!runtime.isRunning());
  CHECK(!runtime.isPlayingMovie());
  CHECK(fx.mem.uploadCount == 1);
  CHECK(fx.mem.lastFrameIndex == 0);
  CHECK(fx.mem.closedCount == 0);
  CHECK(runtime.stats().preloads == 1);
  CHECK(runtime.stats().preloadFailures == 0);
  CHECK(runtime.video().stats().preloads == 1);
  CHECK(runtime.scheduler().stats().ticks == 0);
  CHECK(runtime.masterClock().stats().updates == 0);
  CHECK(runtime.masterClock().stats().seeks == 0);
  CHECK(runtime.externalAudioClock().seekRequests() == 1);
  CHECK(runtime.externalAudioClock().forwardedSeeks() == 0);
  CHECK(runtime.video().positionSeconds() == 0.0);
  CHECK(runtime.video().durationSeconds() == 1.0);
  CHECK(runtime.video().opacity() == 0.0);

  // play() with invalid fade seconds fails without starting the clock.
  CHECK(!runtime.play(std::numeric_limits<double>::quiet_NaN()));
  CHECK(!runtime.isRunning());
  CHECK(runtime.video().state() == VideoServiceState::Ready);
  CHECK(!runtime.play(-2.0));
  CHECK(!runtime.isRunning());
  CHECK(runtime.stats().plays == 0);

  // Fade-in over 0.4 s = 24 ticks at 10 fps movie / 60 Hz loop.
  CHECK(runtime.play(0.4));
  CHECK(runtime.video().state() == VideoServiceState::FadingIn);
  CHECK(runtime.isRunning());
  CHECK(runtime.isPlayingMovie());
  CHECK(runtime.stats().plays == 1);
  CHECK(runtime.video().opacity() == 0.0);

  AvFrameReport r = stepAudio(runtime, fx.timer, kFramesPerTick);
  CHECK(r.clockRunning);
  CHECK(r.master == dg::avsync::ClockMaster::AudioSamples);
  CHECK(r.videoState == VideoServiceState::FadingIn);
  CHECK(r.previousVideoState == VideoServiceState::FadingIn);
  CHECK(!r.fadeInCompleted);
  CHECK_NEAR(r.videoOpacity, 1.0 / 24.0, 1e-6);
  CHECK(!r.videoFramePresented);  // frame 0 already uploaded at preload
  CHECK(r.frameIndex == 0);
  CHECK(r.simTicksRun == 1);
  CHECK(r.simRendered);
  CHECK(r.interpolationAlpha >= 0.0 && r.interpolationAlpha <= 1.0);
  CHECK(fx.mem.uploadCount == 1);
  CHECK(rig.probe.updates == 1);
  CHECK(rig.probe.renders == 1);
  CHECK(rig.probe.lastRenderVideoFrame == 0);
  CHECK(rig.probe.lastRenderTexture == dg::render::kInvalidTexture);

  bool sawFrame1 = false;
  for (int tick = 2; tick <= 24; ++tick) {
    r = stepAudio(runtime, fx.timer, kFramesPerTick);
    CHECK(r.clockRunning);
    CHECK_NEAR(r.presentationSeconds, tick * kDt, 1e-6);
    CHECK_NEAR(r.presentationDeltaSeconds, kDt, 1e-6);
    CHECK(r.simTicksRun == 1);
    CHECK(r.simDroppedSteps == 0);
    if (tick == 6) {
      CHECK(r.videoFramePresented);
      CHECK(r.frameIndex == 1);
      CHECK(fx.mem.lastFrameIndex == 1);
      CHECK(rig.probe.lastUpdateVideoFrame == 1);
      CHECK(rig.probe.lastRenderVideoFrame == 1);
      sawFrame1 = true;
    }
    if (tick < 24) {
      CHECK(r.videoState == VideoServiceState::FadingIn);
      CHECK(!r.fadeInCompleted);
      CHECK_NEAR(r.videoOpacity,
                 static_cast<double>(tick) / 24.0, 1e-6);
    } else {
      CHECK(r.fadeInCompleted);
      CHECK(r.videoState == VideoServiceState::Playing);
      CHECK(r.previousVideoState == VideoServiceState::FadingIn);
      CHECK_NEAR(r.videoOpacity, 1.0, 1e-9);
      CHECK(r.frameIndex == 4);
    }
    CHECK(rig.probe.renders == static_cast<uint64_t>(tick));
  }
  CHECK(sawFrame1);
  CHECK(runtime.stats().simTicksRun == 24);
  CHECK(runtime.stats().simFramesRendered == 24);
  CHECK(runtime.stats().videoLoops == 0);
  CHECK(runtime.video().stats().fadeInCompletes == 1);
  CHECK(fx.mem.uploadCount == 5);  // preload frame 0 + frames 1..4
  CHECK_NEAR(runtime.video().positionSeconds(), 0.4, 1e-6);

  // Pause: both video and master clock pause; paused wall span is excluded.
  const double pausedPosition = runtime.video().positionSeconds();
  const double pausedPresentation =
      runtime.masterClock().presentationTimeSeconds();
  CHECK(runtime.pause());
  CHECK(runtime.video().state() == VideoServiceState::Paused);
  CHECK(!runtime.isRunning());
  CHECK(!runtime.isPlayingMovie());
  CHECK(runtime.stats().pauses == 1);
  CHECK_NEAR(runtime.video().opacity(), 1.0, 1e-9);

  fx.timer.advance(0.5);  // paused wall-clock span
  r = runtime.tickFrame();
  CHECK(r.frame == 25);
  CHECK(!r.clockRunning);
  CHECK(!r.clockRunningAfter);
  CHECK(r.master == dg::avsync::ClockMaster::Paused);
  CHECK(r.presentationDeltaSeconds == 0.0);
  CHECK_NEAR(r.presentationSeconds, pausedPresentation, 1e-9);
  CHECK(r.videoState == VideoServiceState::Paused);
  CHECK(r.stoppedAfterFadeOut == false);
  CHECK(r.simTicksRun == 0);
  CHECK(!r.simRendered);
  CHECK_NEAR(r.videoPositionSeconds, pausedPosition, 1e-9);
  CHECK_NEAR(runtime.masterClock().snapshot().realDeltaSeconds, 0.0, 1e-9);
  CHECK(runtime.stats().pausedFrames == 1);
  CHECK(rig.probe.renders == 24);

  // Samples submitted while paused are ignored; clock stays fixed.
  runtime.onSamplesRendered(kFramesPerTick);
  r = stepPaused(runtime, fx.timer);
  CHECK(!r.clockRunning);
  CHECK_NEAR(r.presentationSeconds, pausedPresentation, 1e-9);
  CHECK_NEAR(runtime.masterClock().snapshot().renderedFrames, 24 * 800.0, 1e-6);
  CHECK(runtime.stats().pausedFrames == 2);

  // Resume: paused span (0.5 s + 2 ticks) is excluded; next tick advances by
  // exactly one frame delta and the simulation does not jump.
  CHECK(runtime.play(0.0));
  CHECK(runtime.video().state() == VideoServiceState::Playing);
  CHECK(runtime.isRunning());
  CHECK(runtime.stats().plays == 2);
  CHECK(runtime.video().stats().playCalls == 2);
  r = stepAudio(runtime, fx.timer, kFramesPerTick);
  CHECK(r.clockRunning);
  CHECK(r.master == dg::avsync::ClockMaster::AudioSamples);
  CHECK_NEAR(r.presentationSeconds, pausedPresentation + kDt, 1e-6);
  CHECK_NEAR(r.presentationDeltaSeconds, kDt, 1e-6);
  CHECK(r.simTicksRun == 1);
  CHECK(r.simDroppedSteps == 0);
  CHECK(rig.probe.renders == 25);
  CHECK(r.frameIndex == 4);
  CHECK_NEAR(r.videoPositionSeconds, 0.4 + kDt, 1e-6);
  CHECK(runtime.stats().simTicksRun == 25);

  // Second pause() while already paused keeps clock paused and does not
  // double-count explicit pauses.
  CHECK(runtime.pause());
  CHECK(runtime.stats().pauses == 2);
  CHECK(!runtime.isRunning());
  CHECK(runtime.pause());  // VideoService: already Paused -> true (no-op)
  CHECK(runtime.stats().pauses == 2);
}

void testSeekSingleClockEpochAndClamping() {
  AvFixture fx("seek");
  CHECK(fx.setup());

  SimRig rig;
  CHECK(rig.init());

  AvRuntimeConfig cfg = fx.runtimeConfig();
  cfg.gameLoop = &rig.loop;
  AvRuntime runtime(cfg);
  rig.probe.runtime = &runtime;
  runtime.setCatalog(fx.catalog);
  CHECK(runtime.preloadMovie("0"));
  CHECK(runtime.play(0.0));

  for (int i = 1; i <= 6; ++i) {
    (void)stepAudio(runtime, fx.timer, kFramesPerTick);
  }
  CHECK_NEAR(runtime.video().positionSeconds(), 0.1, 1e-6);
  CHECK(runtime.video().currentFrameIndex() == 1);
  CHECK(runtime.stats().simTicksRun == 6);
  CHECK(runtime.stats().seeks == 0);

  // Seek while playing to 0.5 s: the d11 player notifies onSeek(0.5) but the
  // adapter suppresses forwarding; AvRuntime moves the master clock once.
  const uint64_t requestsBefore = runtime.externalAudioClock().seekRequests();
  const uint64_t forwardedBefore =
      runtime.externalAudioClock().forwardedSeeks();
  const uint64_t clockSeeksBefore = runtime.masterClock().stats().seeks;
  const uint64_t schedSeeksBefore = runtime.scheduler().stats().seeks;
  CHECK(runtime.seek(0.5));
  CHECK(runtime.isRunning());
  CHECK(runtime.video().state() == VideoServiceState::Playing);
  CHECK(runtime.externalAudioClock().seekRequests() == requestsBefore + 1);
  CHECK(runtime.externalAudioClock().forwardedSeeks() == forwardedBefore);
  CHECK(runtime.masterClock().stats().seeks == clockSeeksBefore + 1);
  CHECK(runtime.scheduler().stats().seeks == schedSeeksBefore + 1);
  CHECK_NEAR(runtime.externalAudioClock().lastSeekSeconds(), 0.5, 1e-9);
  CHECK_NEAR(runtime.masterClock().presentationTimeSeconds(), 0.5, 1e-9);
  CHECK_NEAR(runtime.video().positionSeconds(), 0.5, 1e-9);
  CHECK(runtime.stats().seeks == 1);

  // Next tick uploads the target frame and yields a normal 1/60 sim delta (no
  // jump from the previous 0.1 s simulation baseline).
  AvFrameReport r = stepAudio(runtime, fx.timer, kFramesPerTick);
  CHECK(r.clockRunning);
  CHECK(r.master == dg::avsync::ClockMaster::AudioSamples);
  CHECK_NEAR(r.presentationSeconds, 0.5 + kDt, 1e-6);
  CHECK_NEAR(r.presentationDeltaSeconds, kDt, 1e-6);
  CHECK(r.simTicksRun == 1);
  CHECK(r.simDroppedSteps == 0);
  CHECK(r.videoFramePresented);
  CHECK(r.frameIndex == 5);
  CHECK(fx.mem.lastFrameIndex == 5);
  CHECK(rig.probe.lastRenderVideoFrame == 5);
  CHECK(rig.probe.lastUpdateVideoFrame == 5);
  CHECK_NEAR(r.videoPositionSeconds, 0.5 + kDt, 1e-6);
  CHECK(runtime.stats().simTicksRun == 7);

  // Invalid seek targets are rejected without changing state.
  CHECK(!runtime.seek(std::numeric_limits<double>::quiet_NaN()));
  CHECK(!runtime.seek(std::numeric_limits<double>::infinity()));
  CHECK(runtime.stats().seeks == 1);
  CHECK_NEAR(runtime.video().positionSeconds(), 0.5 + kDt, 1e-6);

  // Seek clamping: negative -> 0, beyond duration -> duration; seek moves the
  // clock epoch exactly once each time.
  CHECK(runtime.seek(-10.0));
  CHECK_NEAR(runtime.video().positionSeconds(), 0.0, 1e-9);
  CHECK_NEAR(runtime.masterClock().presentationTimeSeconds(), 0.0, 1e-9);
  CHECK(runtime.masterClock().stats().seeks == clockSeeksBefore + 2);
  CHECK(runtime.externalAudioClock().forwardedSeeks() == forwardedBefore);

  CHECK(runtime.seek(99.0));
  CHECK_NEAR(runtime.video().positionSeconds(), 1.0, 1e-9);
  CHECK_NEAR(runtime.masterClock().presentationTimeSeconds(), 1.0, 1e-9);
  CHECK(runtime.isRunning());
  CHECK(runtime.masterClock().stats().seeks == clockSeeksBefore + 3);

  // Paused seek: target frame uploads on the next paused tick while clock,
  // presentation and simulation stay frozen.
  CHECK(runtime.seek(0.2));
  CHECK(runtime.pause());
  CHECK(!runtime.isRunning());
  const double pausedPresentation = runtime.masterClock().presentationTimeSeconds();
  const uint64_t simBeforePausedSeek = runtime.stats().simTicksRun;
  const uint64_t rendersBeforePausedSeek = rig.probe.renders;
  CHECK(runtime.seek(0.6));
  CHECK(runtime.video().state() == VideoServiceState::Paused);
  CHECK(!runtime.isRunning());
  CHECK_NEAR(runtime.video().positionSeconds(), 0.6, 1e-9);
  CHECK_NEAR(runtime.masterClock().presentationTimeSeconds(), 0.6, 1e-9);
  CHECK(runtime.masterClock().stats().seeks == clockSeeksBefore + 5);
  CHECK(runtime.externalAudioClock().forwardedSeeks() == forwardedBefore);
  (void)pausedPresentation;

  r = stepPaused(runtime, fx.timer);
  CHECK(!r.clockRunning);
  CHECK(r.presentationDeltaSeconds == 0.0);
  CHECK_NEAR(r.presentationSeconds, 0.6, 1e-9);
  CHECK(r.videoState == VideoServiceState::Paused);
  CHECK(r.videoFramePresented);
  CHECK(r.frameIndex == 6);
  CHECK(fx.mem.lastFrameIndex == 6);
  CHECK(r.simTicksRun == 0);
  CHECK(runtime.stats().simTicksRun == simBeforePausedSeek);
  CHECK(rig.probe.renders == rendersBeforePausedSeek);
}

// ---------------------------------------------------------------------------
// 5. End auto-pause, frozen clock, replay from Ended, looping
// ---------------------------------------------------------------------------
void testEndReplayAndLoop() {
  AvFixture fx("end");
  CHECK(fx.setup());

  SimRig rig;
  CHECK(rig.init());

  AvRuntimeConfig cfg = fx.runtimeConfig();
  cfg.gameLoop = &rig.loop;
  AvRuntime runtime(cfg);
  rig.probe.runtime = &runtime;
  runtime.setCatalog(fx.catalog);
  CHECK(runtime.preloadMovie("0"));
  CHECK(runtime.play(0.0));

  // 65 ticks of audio time = 1.0833 s on a 1.0 s movie with loopCount 0.
  bool sawEnd = false;
  AvFrameReport endReport;
  for (int tick = 1; tick <= 65; ++tick) {
    const AvFrameReport r = stepAudio(runtime, fx.timer, kFramesPerTick);
    if (r.videoEnded) {
      CHECK(!sawEnd);
      sawEnd = true;
      endReport = r;
      // The tick that crosses the end still reports the running clock for its
      // clock update and advances simulation once with the pre-pause delta,
      // then pauses the clock after the video update.
      CHECK(r.clockRunning);
      CHECK(!r.clockRunningAfter);
      CHECK(r.pausedClockForVideoEnd);
      CHECK(r.videoState == VideoServiceState::Ended);
      CHECK(r.master == dg::avsync::ClockMaster::Paused);
      CHECK(r.frameIndex == 9);  // frame 9 was uploaded at t=0.9 s (tick 54)
      CHECK(r.simTicksRun == 1);
      CHECK_NEAR(r.presentationDeltaSeconds, kDt, 1e-6);
    } else if (!sawEnd) {
      CHECK(r.clockRunning);
      CHECK(r.clockRunningAfter);
      CHECK(r.videoState == VideoServiceState::Playing);
      CHECK(r.simTicksRun == 1);
    }
  }
  CHECK(sawEnd);
  CHECK(!runtime.isRunning());
  CHECK(!runtime.isPlayingMovie());
  CHECK(runtime.video().state() == VideoServiceState::Ended);
  CHECK(runtime.stats().videoEnds == 1);
  CHECK(runtime.stats().pausedClockOnVideoEnd == 1);
  CHECK(runtime.masterClock().stats().pauses == 1);
  CHECK(endReport.clockRunningAfter == false);
  const double endPresentation = runtime.masterClock().presentationTimeSeconds();
  CHECK_NEAR(endPresentation, 1.0, 1e-6);  // end detected at t == duration
  const uint64_t simAfterEnd = runtime.stats().simTicksRun;
  const uint64_t rendersAfterEnd = rig.probe.renders;

  // Ticks while Ended are fully frozen: no clock, video position, sim or
  // render activity and zero simulation delta.
  for (int i = 0; i < 5; ++i) {
    const AvFrameReport r = stepPaused(runtime, fx.timer);
    CHECK(!r.clockRunning);
    CHECK(!r.clockRunningAfter);
    CHECK(r.master == dg::avsync::ClockMaster::Paused);
    CHECK(r.presentationDeltaSeconds == 0.0);
    CHECK_NEAR(r.presentationSeconds, endPresentation, 1e-9);
    CHECK(r.videoState == VideoServiceState::Ended);
    CHECK(r.simTicksRun == 0);
    CHECK(!r.simRendered);
    CHECK(r.videoFramePresented == false);
    CHECK(r.frameIndex == 9);
  }
  CHECK(runtime.stats().videoEnds == 1);
  CHECK(runtime.stats().pausedClockOnVideoEnd == 1);
  CHECK(runtime.stats().simTicksRun == simAfterEnd);
  CHECK(rig.probe.renders == rendersAfterEnd);

  // Replay from Ended: d11 restarts at 0 (onSeek(0) forwarded while paused),
  // scheduler play re-baselines simulation to the new clock epoch (0) so the
  // next tick yields one normal 1/60 delta without a jump or drop.
  const uint64_t requestsBefore = runtime.externalAudioClock().seekRequests();
  const uint64_t forwardedBefore =
      runtime.externalAudioClock().forwardedSeeks();
  const uint64_t clockSeeksBefore = runtime.masterClock().stats().seeks;
  CHECK(runtime.play(0.0));
  CHECK(runtime.video().state() == VideoServiceState::Playing);
  CHECK(runtime.isRunning());
  CHECK(runtime.stats().plays == 2);
  CHECK(runtime.externalAudioClock().seekRequests() == requestsBefore + 1);
  CHECK(runtime.externalAudioClock().forwardedSeeks() == forwardedBefore + 1);
  CHECK(runtime.masterClock().stats().seeks == clockSeeksBefore + 1);
  CHECK_NEAR(runtime.masterClock().presentationTimeSeconds(), 0.0, 1e-9);
  CHECK_NEAR(runtime.video().positionSeconds(), 0.0, 1e-9);
  CHECK(runtime.video().opacity() == 1.0);

  AvFrameReport r = stepAudio(runtime, fx.timer, kFramesPerTick);
  CHECK(r.clockRunning);
  CHECK(r.master == dg::avsync::ClockMaster::AudioSamples);
  CHECK_NEAR(r.presentationSeconds, kDt, 1e-6);
  CHECK_NEAR(r.presentationDeltaSeconds, kDt, 1e-6);
  CHECK(r.simTicksRun == 1);
  CHECK(r.simDroppedSteps == 0);
  CHECK(r.videoFramePresented);  // frame 0 re-uploaded after epoch reset
  CHECK(r.frameIndex == 0);
  CHECK(runtime.stats().simTicksRun == simAfterEnd + 1);
  CHECK(rig.probe.renders == rendersAfterEnd + 1);
  CHECK_NEAR(runtime.video().positionSeconds(), kDt, 1e-6);
  CHECK(runtime.stats().videoEnds == 1);

  // Looping: 65 ticks cross the 1.0 s boundary once and never end.
  CHECK(runtime.stop());
  CHECK(runtime.video().state() == VideoServiceState::Idle);
  CHECK(!runtime.isRunning());
  fx.timer.reset(0.0);
  fx.mem.reset();
  CHECK(runtime.preloadMovie("0"));
  CHECK(runtime.setLooping(true));
  CHECK(runtime.video().playbackOptions().loopCount == -1);
  CHECK(runtime.play(0.0));
  bool sawLoop = false;
  for (int tick = 1; tick <= 65; ++tick) {
    const AvFrameReport lr = stepAudio(runtime, fx.timer, kFramesPerTick);
    CHECK(lr.clockRunning);
    CHECK(lr.clockRunningAfter);
    CHECK(!lr.videoEnded);
    CHECK(lr.videoState == VideoServiceState::Playing);
    CHECK(lr.simTicksRun == 1);
    if (tick == 60) {
      CHECK(runtime.stats().videoLoops == 1);
      CHECK(lr.frameIndex == 0);
      CHECK(lr.videoFramePresented);
      sawLoop = true;
    }
    if (tick == 65) {
      CHECK(lr.frameIndex == 0);
      CHECK_NEAR(lr.videoPositionSeconds, 5.0 * kDt, 1e-6);
    }
  }
  CHECK(sawLoop);
  CHECK(runtime.stats().videoLoops == 1);
  CHECK(runtime.video().stats().loops == 1);
  CHECK(runtime.stats().videoEnds == 1);  // unchanged from first playthrough
  CHECK(runtime.isRunning());
  CHECK(runtime.video().state() == VideoServiceState::Playing);

  // Turn looping off: playback ends on a later crossing and auto-pauses.
  CHECK(runtime.setLooping(false));
  bool endedAgain = false;
  for (int tick = 0; tick < 70 && !endedAgain; ++tick) {
    const AvFrameReport lr = stepAudio(runtime, fx.timer, kFramesPerTick);
    if (lr.videoEnded) {
      endedAgain = true;
      CHECK(!lr.clockRunningAfter);
      CHECK(lr.pausedClockForVideoEnd);
    }
  }
  CHECK(endedAgain);
  CHECK(runtime.stats().videoEnds == 2);
  CHECK(!runtime.isRunning());
  CHECK(runtime.video().state() == VideoServiceState::Ended);
}

// ---------------------------------------------------------------------------
// 6. Software renderer texture upload/release through VideoService
// ---------------------------------------------------------------------------
void testRendererUploaderIntegration() {
  AvFixture fx("render");
  CHECK(fx.setup());

  dg::render::Renderer renderer;
  dg::render::RendererConfig renderConfig;
  renderConfig.backend = dg::render::BackendKind::Software;
  renderConfig.width = 8;
  renderConfig.height = 8;
  std::string error;
  CHECK_MSG(renderer.initialize(renderConfig, &error), error);
  CHECK(error.empty());

  dg::render::PipelineDesc pipelineDesc;
  pipelineDesc.blend = dg::render::BlendMode::None;
  pipelineDesc.filter = dg::render::FilterMode::Nearest;
  pipelineDesc.wrap = dg::render::WrapMode::Clamp;
  const dg::render::PipelineId pipeline =
      renderer.createPipeline(pipelineDesc, &error);
  CHECK(pipeline != dg::render::kInvalidPipeline);

  AvRuntimeConfig cfg = fx.runtimeConfig();
  cfg.video.uploader = nullptr;  // service owns RendererVideoUploader
  cfg.video.renderer = &renderer;
  cfg.mixer = nullptr;
  AvRuntime runtime(cfg);
  runtime.setCatalog(fx.catalog);
  CHECK(runtime.preloadMovie("0"));
  CHECK(runtime.video().rendererUploader() != nullptr);
  const dg::render::TextureId texture = runtime.video().textureId();
  CHECK(texture != dg::render::kInvalidTexture);
  CHECK(runtime.video().rendererUploader()->uploads() == 1);
  CHECK(runtime.video().rendererUploader()->textureCreates() == 1);
  CHECK(runtime.video().rendererUploader()->textureReleases() == 0);

  dg::render::Color sampled{};
  error.clear();
  CHECK_MSG(captureTextureSample(renderer, pipeline, texture, 8, 8, &sampled,
                                 &error), error);
  CHECK(nearColor(sampled, frameColor(0)));

  CHECK(runtime.play(0.0));
  bool sawFrameUpdate = false;
  for (int tick = 1; tick <= 16; ++tick) {
    const double wallDt = kDt;
    fx.timer.advance(wallDt);
    runtime.onSamplesRendered(kFramesPerTick);
    const AvFrameReport r = runtime.tickFrame();
    CHECK(r.clockRunning);
    CHECK(r.textureId == texture);
    CHECK(runtime.video().textureId() == texture);
    if (tick == 6) {
      CHECK(r.frameIndex == 1);
      CHECK(r.videoFramePresented);
      // preload upload (frame 0) + frame 1 upload
      CHECK(runtime.video().rendererUploader()->textureUpdates() == 2);
      sawFrameUpdate = true;
      error.clear();
      CHECK_MSG(captureTextureSample(renderer, pipeline, texture, 8, 8,
                                     &sampled, &error), error);
      CHECK(nearColor(sampled, frameColor(1)));
    }
  }
  CHECK(sawFrameUpdate);
  CHECK(runtime.video().textureId() == texture);
  CHECK(runtime.video().rendererUploader()->textureUpdates() >= 2);
  CHECK(runtime.video().rendererUploader()->textureReleases() == 0);

  // Stop closes the player and releases the renderer texture.
  const uint64_t releasesBefore =
      runtime.video().rendererUploader()->textureReleases();
  CHECK(runtime.stop());
  CHECK(runtime.video().state() == VideoServiceState::Idle);
  CHECK(runtime.video().textureId() == dg::render::kInvalidTexture);
  CHECK(runtime.video().rendererUploader()->textureReleases() ==
        releasesBefore + 1);
  const AvFrameReport idle = runtime.tickFrame();
  CHECK(idle.textureId == dg::render::kInvalidTexture);
  CHECK(!idle.videoActive);
}

// ---------------------------------------------------------------------------
// 7. Fade-out / stop semantics
// ---------------------------------------------------------------------------
void testFadeOutAndStop() {
  AvFixture fx("fade");
  CHECK(fx.setup());

  SimRig rig;
  CHECK(rig.init());

  AvRuntimeConfig cfg = fx.runtimeConfig();
  cfg.gameLoop = &rig.loop;
  AvRuntime runtime(cfg);
  rig.probe.runtime = &runtime;
  runtime.setCatalog(fx.catalog);
  CHECK(runtime.preloadMovie("0"));
  CHECK(runtime.play(0.0));
  for (int i = 0; i < 3; ++i) {
    (void)stepAudio(runtime, fx.timer, kFramesPerTick);
  }
  CHECK(runtime.stats().simTicksRun == 3);
  CHECK(runtime.video().opacity() == 1.0);

  // Fade out 0.2 s (= 12 ticks at 1/60) with stopAfter=true: playback and
  // clock keep running during the fade, then the video stops and the clock
  // pauses on the completion tick.
  CHECK(!runtime.fadeOut(std::numeric_limits<double>::quiet_NaN(), true));
  CHECK(!runtime.fadeOut(-0.1, true));
  CHECK(runtime.fadeOut(0.2, true));
  CHECK(runtime.video().state() == VideoServiceState::FadingOut);
  CHECK(runtime.isRunning());
  bool stopped = false;
  AvFrameReport r;
  for (int tick = 1; tick <= 12; ++tick) {
    r = stepAudio(runtime, fx.timer, kFramesPerTick);
    CHECK(r.clockRunning);
    CHECK(r.simTicksRun == 1);
    if (tick < 12) {
      CHECK(r.videoState == VideoServiceState::FadingOut);
      CHECK(!r.fadeOutCompleted);
      CHECK(!r.stoppedAfterFadeOut);
      CHECK(r.clockRunningAfter);
      CHECK(r.videoOpacity > 0.0 && r.videoOpacity < 1.0);
      CHECK_NEAR(r.videoOpacity, 1.0 - static_cast<double>(tick) / 12.0,
                 1e-6);
    } else {
      // The completion tick updated the clock and advanced simulation once,
      // then stopped the video and paused the clock after the video update.
      CHECK(r.fadeOutCompleted);
      CHECK(r.stoppedAfterFadeOut);
      CHECK(r.videoActive);
      CHECK(r.videoState == VideoServiceState::Idle);
      CHECK(!r.clockRunningAfter);
      CHECK(r.pausedClockForStop);
      CHECK_NEAR(r.videoOpacity, 0.0, 1e-9);
      stopped = true;
    }
  }
  CHECK(stopped);
  CHECK(runtime.video().state() == VideoServiceState::Idle);
  CHECK(!runtime.isRunning());
  CHECK(!runtime.isPlayingMovie());
  CHECK(runtime.stats().pausedClockOnStop == 1);
  CHECK(runtime.stats().videoEnds == 0);
  // 3 ticks before the fade + 12 fade ticks = 15/60 s.
  CHECK_NEAR(r.videoPositionSeconds, 15.0 * kDt, 1e-6);
  CHECK(fx.mem.closedCount == 1);

  const double frozenPresentation =
      runtime.masterClock().presentationTimeSeconds();
  const uint64_t simTicksAfterStop = runtime.stats().simTicksRun;
  const uint64_t rendersAfterStop = rig.probe.renders;
  r = stepPaused(runtime, fx.timer);
  CHECK(!r.clockRunning);
  CHECK(r.presentationDeltaSeconds == 0.0);
  CHECK_NEAR(r.presentationSeconds, frozenPresentation, 1e-9);
  CHECK(!r.videoActive || r.videoState == VideoServiceState::Idle);
  CHECK(r.videoState == VideoServiceState::Idle);
  CHECK(r.simTicksRun == 0);
  CHECK(runtime.stats().simTicksRun == simTicksAfterStop);
  CHECK(rig.probe.renders == rendersAfterStop);

  // fadeOut(seconds, stopAfter=false): video stays active at opacity 0 after
  // the fade completes and keeps playing/driving the clock until a later end
  // or explicit stop.
  fx.timer.reset(0.0);
  fx.mem.reset();
  CHECK(runtime.preloadMovie("0"));
  CHECK(runtime.play(0.0));
  (void)stepAudio(runtime, fx.timer, kFramesPerTick);
  CHECK(runtime.fadeOut(0.1, false));
  bool fadeCompleted = false;
  for (int tick = 0; tick < 12; ++tick) {
    r = stepAudio(runtime, fx.timer, kFramesPerTick);
    if (r.fadeOutCompleted) {
      fadeCompleted = true;
      CHECK(!r.stoppedAfterFadeOut);
      CHECK(r.videoState == VideoServiceState::Playing);
      CHECK_NEAR(r.videoOpacity, 0.0, 1e-9);
      CHECK(r.clockRunningAfter);
      CHECK(r.simTicksRun == 1);
      break;
    }
  }
  CHECK(fadeCompleted);
  CHECK(runtime.video().state() == VideoServiceState::Playing);
  CHECK(runtime.isRunning());
  r = stepAudio(runtime, fx.timer, kFramesPerTick);
  CHECK(r.clockRunning);
  CHECK(r.simTicksRun == 1);
  CHECK_NEAR(r.videoOpacity, 0.0, 1e-9);
  CHECK(r.videoFramePresented || r.frameIndex >= 1);
  CHECK(fx.mem.closedCount == 0);

  // Explicit stop pauses the clock and releases the player.
  const uint64_t stopCountBefore = runtime.stats().stops;
  CHECK(runtime.stop());
  CHECK(runtime.stats().stops == stopCountBefore + 1);
  CHECK(runtime.stats().pausedClockOnStop == 2);
  CHECK(!runtime.isRunning());
  CHECK(runtime.video().state() == VideoServiceState::Idle);
  CHECK(fx.mem.closedCount == 1);
  CHECK(!runtime.stop());  // already Idle
  CHECK(runtime.stats().stops == stopCountBefore + 1);
  CHECK(runtime.stats().pausedClockOnStop == 2);
  CHECK(!runtime.video().fadeOut(0.1));  // false from Idle
  CHECK(!runtime.fadeOut(0.1, true));

  // fadeOut(0, stopAfter=true) stops synchronously from the transport call.
  fx.timer.reset(0.0);
  fx.mem.reset();
  CHECK(runtime.preloadMovie("0"));
  CHECK(runtime.play(0.0));
  const uint64_t pausedStopBefore = runtime.stats().pausedClockOnStop;
  CHECK(runtime.fadeOut(0.0, true));
  CHECK(runtime.video().state() == VideoServiceState::Idle);
  CHECK(!runtime.isRunning());
  CHECK(runtime.stats().pausedClockOnStop == pausedStopBefore + 1);
  CHECK(fx.mem.closedCount == 1);
  r = stepPaused(runtime, fx.timer);
  CHECK(!r.clockRunning);
  CHECK(r.videoState == VideoServiceState::Idle);
  CHECK(r.presentationDeltaSeconds == 0.0);

  // fadeOut(0, stopAfter=false) keeps playing at opacity 0.
  fx.timer.reset(0.0);
  fx.mem.reset();
  CHECK(runtime.preloadMovie("0"));
  CHECK(runtime.play(0.0));
  CHECK(runtime.fadeOut(0.0, false));
  CHECK(runtime.video().state() == VideoServiceState::Playing);
  CHECK(runtime.video().opacity() == 0.0);
  CHECK(runtime.isRunning());
  r = stepAudio(runtime, fx.timer, kFramesPerTick);
  CHECK(r.clockRunning);
  CHECK(r.simTicksRun == 1);
  CHECK(r.videoState == VideoServiceState::Playing);
  CHECK_NEAR(r.videoOpacity, 0.0, 1e-9);
}

// ---------------------------------------------------------------------------
// 8. Isolated r11 loop adapter + deterministic timer
// ---------------------------------------------------------------------------
void testLoopAdapter() {
  AvFixture fx("adapter");
  CHECK(fx.setup());

  // Owned runtime + owned deterministic ManualPlatformTimer.
  SimRig rig;
  AvLoopAdapterConfig adapterCfg;
  adapterCfg.deterministicTimer = true;
  adapterCfg.runtime = fx.runtimeConfig();
  adapterCfg.runtime.gameLoop = &rig.loop;
  AvLoopAdapter adapter(std::move(adapterCfg));
  CHECK(rig.init(&adapter.runtime()));
  CHECK(adapter.ownsDeterministicTimer());
  CHECK(adapter.framesAdvanced() == 0);
  CHECK(adapter.lastFrame().frame == 0);
  CHECK(std::string(adapter.lastFrame().clockMaster) == "paused");
  CHECK(std::string(adapter.lastFrame().videoState) == "Idle");

  adapter.setCatalog(fx.catalog);
  CHECK(adapter.preloadMovie("0"));
  CHECK(adapter.play(0.0));
  CHECK(adapter.runtime().isRunning());

  AvLoopFrame frame;
  bool sawFrame1 = false;
  double previousPosition = 0.0;
  for (int tick = 1; tick <= 12; ++tick) {
    adapter.onSamplesRendered(kFramesPerTick);
    frame = adapter.advanceFrame(kDt);
    CHECK(frame.frame == static_cast<uint64_t>(tick));
    CHECK(adapter.framesAdvanced() == static_cast<uint64_t>(tick));
    CHECK(frame.clockRunning);
    CHECK(frame.clockRunningAfter);
    CHECK(std::string(frame.clockMaster) == "audio-samples");
    CHECK(std::string(frame.videoState) == "Playing");
    CHECK_NEAR(frame.presentationSeconds, tick * kDt, 1e-6);
    CHECK_NEAR(frame.presentationDeltaSeconds, kDt, 1e-6);
    CHECK(frame.videoActive);
    CHECK(frame.hasGameLoop);
    CHECK(frame.simTicksRun == 1);
    CHECK(frame.simDroppedSteps == 0);
    CHECK(frame.simRendered);
    CHECK(frame.interpolationAlpha >= 0.0 && frame.interpolationAlpha <= 1.0);
    CHECK(frame.videoTextureId == dg::render::kInvalidTexture);
    CHECK(frame.videoPositionSeconds > previousPosition);
    previousPosition = frame.videoPositionSeconds;
    if (tick == 5) {
      CHECK(!frame.videoFramePresented);
      CHECK(frame.videoFrameIndex == 0);
    }
    if (tick == 6) {
      CHECK(frame.videoFramePresented);
      CHECK(frame.videoFrameIndex == 1);
      CHECK(frame.videoFrameIndex == dg::video::VideoPlayer::kInvalidFrame ||
            frame.videoFrameIndex == 1);
      sawFrame1 = true;
    }
  }
  CHECK(sawFrame1);
  CHECK(adapter.lastFrame().frame == 12);
  CHECK(adapter.lastFrame().videoFrameIndex == 2);  // t=0.2 s -> frame 2
  CHECK(adapter.runtime().stats().frames == 12);
  CHECK(rig.loop.stats().ticks == 12);
  CHECK(fx.mem.lastFrameIndex == 2);
  CHECK(adapter.makeReport().find("AvLoopAdapter report") !=
        std::string::npos);
  CHECK(adapter.makeReport().find("frames_advanced=12") != std::string::npos);
  CHECK(adapter.makeReport().find("deterministic_timer=true") !=
        std::string::npos);
  CHECK(adapter.makeReport().find("AvRuntime report") != std::string::npos);
  CHECK(adapter.makeReport().find("PresentationScheduler report") !=
        std::string::npos);

  // Paused advanceFrame: delta passed to the timer still advances wall time,
  // but the paused master clock ignores it and the simulation stays frozen.
  CHECK(adapter.pause());
  const double pausedPresentation = adapter.lastFrame().presentationSeconds;
  frame = adapter.advanceFrame(0.5);
  CHECK(!frame.clockRunning);
  CHECK(!frame.clockRunningAfter);
  CHECK(std::string(frame.clockMaster) == "paused");
  CHECK(std::string(frame.videoState) == "Paused");
  CHECK(frame.presentationDeltaSeconds == 0.0);
  CHECK_NEAR(frame.presentationSeconds, pausedPresentation, 1e-9);
  CHECK(frame.simTicksRun == 0);
  CHECK(!frame.simRendered);
  CHECK(rig.probe.renders == 12);
  CHECK(adapter.framesAdvanced() == 13);

  // Stop returns to Idle; invalid/negative deltas do not advance the timer.
  CHECK(adapter.stop());
  frame = adapter.advanceFrame(-1.0);
  CHECK(frame.frame == 14);
  CHECK(!frame.clockRunning);
  CHECK(!frame.videoActive);
  CHECK(std::string(frame.videoState) == "Idle");
  CHECK(frame.presentationDeltaSeconds == 0.0);
  CHECK(frame.simTicksRun == 0);
  frame = adapter.advanceFrame(std::numeric_limits<double>::quiet_NaN());
  CHECK(frame.frame == 15);
  CHECK(!frame.clockRunning);
  CHECK(adapter.runtime().stats().pausedFrames == 3);

  // Manifest passthrough through the adapter.
  ManifestValidationReport manifestReport;
  std::string manifestError;
  CHECK_MSG(adapter.loadManifest(DG_PREPARED_MANIFEST_PATH, &manifestReport,
                                 &manifestError),
            manifestError);
  CHECK(manifestReport.ok);
  CHECK(adapter.runtime().video().catalog().size() == 85);

  // Deterministic timer adapter with a real d06 Mixer via the static callback.
  {
    AvFixture fxMix("adapter_mix");
    CHECK(fxMix.setup());
    dg::audio::Mixer mixer(48000);
    const auto clip = makeLoopClip();
    dg::audio::VoiceParams voiceParams;
    voiceParams.bus = dg::audio::BusId::BGM;
    voiceParams.loop = true;
    CHECK(mixer.addOneShot(clip, voiceParams) !=
          dg::audio::kInvalidVoiceHandle);

    AvLoopAdapterConfig mixCfg;
    mixCfg.deterministicTimer = true;
    mixCfg.runtime = fxMix.runtimeConfig();
    mixCfg.runtime.mixer = &mixer;
    AvLoopAdapter mixAdapter(std::move(mixCfg));
    CHECK(mixAdapter.runtime().audioPump().mixer() == &mixer);
    mixAdapter.setCatalog(fxMix.catalog);
    CHECK(mixAdapter.preloadMovie("0"));
    CHECK(mixAdapter.play(0.0));
    std::vector<float> buffer(static_cast<size_t>(kFramesPerTick) * 2, 0.0f);
    for (int tick = 1; tick <= 6; ++tick) {
      AvLoopAdapter::audioRenderCallback(&mixAdapter, buffer.data(),
                                         kFramesPerTick);
      frame = mixAdapter.advanceFrame(kDt);
      CHECK(std::string(frame.clockMaster) == "audio-samples");
      CHECK_NEAR(frame.audioSeconds, tick * kDt, 1e-6);
      CHECK_NEAR(frame.presentationSeconds, tick * kDt, 1e-6);
      CHECK(frame.simTicksRun == 0);  // no GameLoop attached
      CHECK(frame.interpolationAlpha == 1.0);
      CHECK(!frame.hasGameLoop);
    }
    CHECK(mixAdapter.runtime().audioPump().callbacks() == 6);
    CHECK(mixAdapter.runtime().audioPump().framesRendered() ==
          6 * kFramesPerTick);
    CHECK(mixAdapter.runtime().masterClock().snapshot().renderedFrames ==
          6 * kFramesPerTick);
    CHECK(mixAdapter.ownsDeterministicTimer());
  }

  // Non-owning adapter: caller manages the runtime's ManualPlatformTimer and
  // calls advanceFrame() with no delta (arguments are ignored without an owned
  // deterministic timer).
  {
    AvFixture fxExt("adapter_ext");
    CHECK(fxExt.setup());
    SimRig extRig;
    CHECK(extRig.init());
    AvRuntimeConfig extCfg = fxExt.runtimeConfig();
    extCfg.gameLoop = &extRig.loop;
    AvRuntime extRuntime(extCfg);
    extRig.probe.runtime = &extRuntime;
    AvLoopAdapter extAdapter(extRuntime);
    CHECK(!extAdapter.ownsDeterministicTimer());
    CHECK(&extAdapter.runtime() == &extRuntime);
    extAdapter.setCatalog(fxExt.catalog);
    CHECK(extAdapter.preloadMovie("0"));
    CHECK(extAdapter.play(0.0));
    extRuntime.onSamplesRendered(kFramesPerTick);
    fxExt.timer.advance(kDt);
    frame = extAdapter.advanceFrame(99.0);  // delta ignored, timer already moved
    CHECK(frame.frame == 1);
    CHECK(frame.clockRunning);
    CHECK_NEAR(frame.presentationSeconds, kDt, 1e-6);
    CHECK_NEAR(frame.presentationDeltaSeconds, kDt, 1e-6);
    CHECK(frame.simTicksRun == 1);
    CHECK(extAdapter.framesAdvanced() == 1);
    CHECK(extRig.probe.renders == 1);
    CHECK(extAdapter.stop());
    frame = extAdapter.advanceFrame(1.0);
    CHECK(frame.frame == 2);
    CHECK(!frame.clockRunning);
    CHECK(!frame.videoActive);
    CHECK(std::string(frame.videoState) == "Idle");
    CHECK(frame.presentationDeltaSeconds == 0.0);
    CHECK(frame.simTicksRun == 0);
  }
}

// ---------------------------------------------------------------------------
// 9. Error handling, playback rate, audio-only seek, reset, reports
// ---------------------------------------------------------------------------
void testErrorsConfigAndReset() {
  AvFixture fx("err");
  CHECK(fx.setup());

  AvRuntime runtime(fx.runtimeConfig());
  std::string error;
  CHECK(!runtime.preloadMovie("0", &error));  // no catalog yet
  CHECK(!error.empty());
  CHECK(error.find("catalog") != std::string::npos);
  CHECK(runtime.video().state() == VideoServiceState::Error);
  CHECK(runtime.stats().preloadFailures == 1);
  CHECK(!runtime.isRunning());
  CHECK(runtime.masterClock().presentationTimeSeconds() == 0.0);
  AvFrameReport r = runtime.tickFrame();
  CHECK(!r.clockRunning);
  CHECK(!r.videoActive);
  CHECK(r.videoState == VideoServiceState::Error);
  CHECK(runtime.stats().preloadFailures == 1);

  runtime.setCatalog(fx.catalog);
  dg::video::PlaybackOptions badOptions;
  badOptions.playbackRate = 0.0;
  error.clear();
  CHECK(!runtime.preloadMovie("0", badOptions, &error));
  CHECK(error.find("playbackRate") != std::string::npos);
  CHECK(runtime.stats().preloadFailures == 2);
  CHECK(!runtime.play());
  CHECK(!runtime.isRunning());
  CHECK(runtime.video().state() == VideoServiceState::Error);

  error.clear();
  dg::video::PlaybackOptions options;
  options.autoplay = true;
  CHECK_MSG(runtime.preloadMovie("0", options, &error), error);
  CHECK(error.empty());
  CHECK(runtime.stats().preloads == 3);
  CHECK(runtime.video().state() == VideoServiceState::Ready);
  CHECK(!runtime.isRunning());
  CHECK(runtime.scheduler().stats().ticks == 0);
  CHECK(runtime.masterClock().stats().updates == 0);
  CHECK(runtime.externalAudioClock().forwardedSeeks() == 0);

  // Invalid transport calls leave state/clock unchanged.
  CHECK(!runtime.play(std::numeric_limits<double>::quiet_NaN()));
  CHECK(!runtime.play(-2.0));
  CHECK(!runtime.isRunning());
  CHECK(runtime.video().state() == VideoServiceState::Ready);
  CHECK(!runtime.pause());  // Ready cannot pause; clock already paused
  CHECK(runtime.stats().pauses == 0);
  CHECK(!runtime.seek(std::numeric_limits<double>::quiet_NaN()));
  CHECK(!runtime.setPlaybackRate(0.0));
  CHECK(!runtime.setPlaybackRate(std::numeric_limits<double>::quiet_NaN()));
  CHECK(!runtime.setPlaybackRate(-1.0));
  CHECK_NEAR(runtime.masterClock().config().playbackRate, 1.0, 1e-12);

  CHECK(runtime.play(0.0));
  CHECK(runtime.isRunning());
  CHECK(!runtime.play(std::numeric_limits<double>::quiet_NaN()));
  CHECK(runtime.isRunning());
  CHECK(runtime.stats().plays == 1);
  CHECK(runtime.setPlaybackRate(2.0));
  CHECK_NEAR(runtime.video().playbackOptions().playbackRate, 2.0, 1e-12);
  CHECK_NEAR(runtime.masterClock().config().playbackRate, 2.0, 1e-12);
  CHECK(!runtime.setPlaybackRate(0.0));
  CHECK_NEAR(runtime.video().playbackOptions().playbackRate, 2.0, 1e-12);
  CHECK(runtime.setLoopCount(2));
  CHECK(runtime.video().playbackOptions().loopCount == 2);
  CHECK(runtime.setLooping(false));
  CHECK(runtime.video().playbackOptions().loopCount == 0);

  // At 2x with audio unavailable the platform clock advances at 2x.
  CHECK(runtime.setAudioAvailable(false));
  fx.timer.advance(kDt);
  r = runtime.tickFrame();
  CHECK(r.master == dg::avsync::ClockMaster::PlatformTimer);
  CHECK_NEAR(r.presentationDeltaSeconds, 2.0 * kDt, 1e-6);
  CHECK_NEAR(r.effectiveRate, 2.0, 1e-6);
  CHECK(runtime.setAudioAvailable(true));
  CHECK(runtime.setPlaybackRate(1.0));

  // setPlaybackRate requires an active movie.
  CHECK(runtime.stop());
  CHECK(!runtime.setPlaybackRate(2.0));
  CHECK(!runtime.setLooping(true));
  CHECK(!runtime.setLoopCount(1));
  CHECK(runtime.setAudioAvailable(false));
  CHECK(!runtime.audioAvailable());
  CHECK(runtime.setAudioAvailable(true));

  // Audio-only seeks (no movie open) clamp >= 0 and move the master clock.
  CHECK(runtime.video().state() == VideoServiceState::Idle);
  const uint64_t seeksBefore = runtime.stats().seeks;
  CHECK(runtime.seek(1.25));
  CHECK(runtime.stats().seeks == seeksBefore + 1);
  CHECK_NEAR(runtime.masterClock().presentationTimeSeconds(), 1.25, 1e-9);
  CHECK(runtime.seek(-4.0));
  CHECK_NEAR(runtime.masterClock().presentationTimeSeconds(), 0.0, 1e-9);
  CHECK(runtime.stats().seeks == seeksBefore + 2);

  // Reset returns to Idle paused at 0, clears stats/frame, keeps audio flag.
  CHECK(runtime.seek(0.75));
  fx.timer.reset(0.0);
  fx.mem.reset();
  CHECK(runtime.preloadMovie("0"));
  CHECK(runtime.play(0.0));
  (void)stepAudio(runtime, fx.timer, kFramesPerTick);
  CHECK(runtime.stats().frames > 0);
  CHECK(runtime.masterClock().stats().updates > 0);
  const bool audioFlag = runtime.audioAvailable();
  runtime.reset();
  CHECK(runtime.video().state() == VideoServiceState::Idle);
  CHECK(!runtime.isRunning());
  CHECK(runtime.stats().frames == 0);
  CHECK(runtime.stats().plays == 0);
  CHECK(runtime.stats().preloads == 0);
  CHECK(runtime.stats().seeks == 0);
  CHECK(runtime.lastFrame().frame == 0);
  CHECK(!runtime.lastFrame().clockRunning);
  CHECK(runtime.lastFrame().videoState == VideoServiceState::Idle);
  CHECK(runtime.masterClock().presentationTimeSeconds() == 0.0);
  CHECK(runtime.masterClock().stats().updates == 0);
  CHECK(runtime.masterClock().stats().seeks == 0);
  CHECK(runtime.scheduler().stats().ticks == 0);
  CHECK(runtime.audioAvailable() == audioFlag);
  CHECK(runtime.audioAvailable());
  CHECK(runtime.masterClock().audioAvailable());
  CHECK(fx.mem.closedCount == 1);
  CHECK(runtime.stats().preloads == 0);

  // Still usable after reset.
  CHECK(runtime.preloadMovie("0"));
  CHECK(runtime.play(0.0));
  r = stepAudio(runtime, fx.timer, kFramesPerTick);
  CHECK(r.frame == 1);
  CHECK(r.clockRunning);
  CHECK_NEAR(r.presentationDeltaSeconds, kDt, 1e-6);

  // Report text includes runtime, scheduler and video sections.
  const std::string report = runtime.makeReport();
  CHECK(report.find("AvRuntime report") != std::string::npos);
  CHECK(report.find("frames=1") != std::string::npos);
  CHECK(report.find("playing_frames=1") != std::string::npos);
  CHECK(report.find("sim_ticks_run=0") != std::string::npos);
  CHECK(report.find("external_clock_available=true") != std::string::npos);
  CHECK(report.find("external_clock_playing=true") != std::string::npos);
  CHECK(report.find("video_state=Playing") != std::string::npos);
  CHECK(report.find("---- scheduler ----") != std::string::npos);
  CHECK(report.find("PresentationScheduler report") != std::string::npos);
  CHECK(report.find("---- video ----") != std::string::npos);
  CHECK(report.find("audio_sync=External") != std::string::npos);
  CHECK(report.find("stats.audio_master_updates=0") != std::string::npos);
  CHECK(report.find("clock.hard_resyncs=") != std::string::npos);
}

// ---------------------------------------------------------------------------
// 10. Deterministic scripted session hash (identical across two runs)
// ---------------------------------------------------------------------------
struct SessionOutcome {
  uint64_t hash = 0;
  uint64_t frames = 0;
  uint64_t plays = 0;
  uint64_t pauses = 0;
  uint64_t seeks = 0;
  uint64_t underruns = 0;
  uint64_t simTicks = 0;
  uint64_t videoEnds = 0;
  uint64_t framesAtEnd = 0;
  int seekFrameIndex = -1;
  int underrunMaster = -1;
  int endMaster = -1;
  std::string finalReport;
};

SessionOutcome runScriptedSession(const AvFixture& fx) {
  SessionOutcome out;
  AvFixture& mutableFx = const_cast<AvFixture&>(fx);
  mutableFx.timer.reset(0.0);
  mutableFx.mem.reset();

  SimRig rig;
  CHECK(rig.init());

  dg::audio::Mixer mixer(48000);
  const auto clip = makeLoopClip();
  dg::audio::VoiceParams voiceParams;
  voiceParams.bus = dg::audio::BusId::BGM;
  voiceParams.loop = true;
  CHECK(mixer.addOneShot(clip, voiceParams) !=
        dg::audio::kInvalidVoiceHandle);

  AvRuntimeConfig cfg = mutableFx.runtimeConfig();
  cfg.mixer = &mixer;
  cfg.gameLoop = &rig.loop;
  AvRuntime runtime(cfg);
  rig.probe.runtime = &runtime;
  runtime.setCatalog(mutableFx.catalog);

  dg::video::PlaybackOptions options;
  options.loopCount = 1;  // one extra repetition then end
  options.playbackRate = 1.0;
  CHECK(runtime.preloadMovie("0", options));
  CHECK(runtime.play(0.2));

  std::vector<float> buffer(static_cast<size_t>(kFramesPerTick) * 2, 0.0f);
  uint64_t hash = 1469598103934665603ULL;
  const auto hashFrame = [&hash](const AvFrameReport& r) {
    hash = fnv1aUpdate(hash, fixed6(r.presentationSeconds));
    hash = fnv1aUpdate(hash, fixed6(r.presentationDeltaSeconds));
    hash = fnv1aUpdate(hash, fixed6(r.videoOpacity));
    hash = fnv1aUpdate(hash, fixed6(r.videoPositionSeconds));
    hash = fnv1aUpdate(hash, std::to_string(r.frameIndex));
    hash = fnv1aUpdate(hash, std::to_string(r.simTicksRun));
    hash = fnv1aUpdate(hash, std::to_string(r.simDroppedSteps));
    hash = fnv1aUpdate(hash, videoServiceStateName(r.videoState));
    hash = fnv1aUpdate(hash, r.clockRunning ? "1" : "0");
    hash = fnv1aUpdate(hash, r.videoFramePresented ? "1" : "0");
    hash = fnv1aUpdate(hash, r.videoEnded ? "1" : "0");
    hash = fnv1aUpdate(hash, r.audioStalled ? "1" : "0");
    hash = fnv1aUpdate(hash, r.underrun ? "1" : "0");
  };

  for (int tick = 1; tick <= 100; ++tick) {
    mutableFx.timer.advance(kDt);
    if (tick == 12) {
      CHECK(runtime.seek(0.5));
    }
    if (tick == 30) {
      CHECK(runtime.pause());
    }
    if (tick == 32) {
      CHECK(runtime.play(0.0));
    }
    if (tick == 40) {
      CHECK(runtime.setAudioAvailable(false));
    }
    if (tick == 48) {
      CHECK(runtime.setAudioAvailable(true));
    }
    if (tick == 62) {
      runtime.notifyUnderrun(64);
    } else if (tick == 70) {
      CHECK(runtime.fadeOut(0.15, true));
    } else if (runtime.isRunning() || runtime.video().isActive()) {
      // Render audio while the timeline can consume it (paused ticks ignore
      // it; underrun tick 62 deliberately renders nothing).
      if (!(tick == 30 || tick == 31)) {
        runtime.renderAudio(buffer.data(), kFramesPerTick);
      }
    }
    const AvFrameReport r = runtime.tickFrame();
    hashFrame(r);
    if (tick == 13) {
      out.seekFrameIndex = static_cast<int>(r.frameIndex);
      hash = fnv1aUpdate(hash, std::to_string(r.frameIndex));
    }
    if (tick == 62) {
      out.underrunMaster =
          r.master == dg::avsync::ClockMaster::PlatformTimer ? 1 : 0;
      out.underruns = runtime.stats().underrunFrames;
    }
    if (r.videoEnded) {
      out.videoEnds = runtime.stats().videoEnds;
    }
  }
  out.hash = hash;
  out.frames = runtime.stats().frames;
  out.plays = runtime.stats().plays;
  out.pauses = runtime.stats().pauses;
  out.seeks = runtime.stats().seeks;
  out.simTicks = runtime.stats().simTicksRun;
  out.videoEnds = runtime.stats().videoEnds;
  out.framesAtEnd = runtime.stats().frames;
  out.finalReport = runtime.makeReport();
  hash = fnv1aUpdate(hash, out.finalReport);
  out.hash = hash;
  CHECK(rig.probe.renders > 0);
  return out;
}

void testDeterministicScriptedSession() {
  AvFixture fx("script");
  CHECK(fx.setup());

  const SessionOutcome a = runScriptedSession(fx);
  const SessionOutcome b = runScriptedSession(fx);
  CHECK(a.hash != 0);
  CHECK(a.hash == b.hash);
  CHECK(a.frames == 100);
  CHECK(b.frames == 100);
  CHECK(a.simTicks == b.simTicks);
  CHECK(a.simTicks > 0);
  // The fade-out completes and stops the movie (~1.6 s) before the 2.0 s
  // looped end; end auto-pause/replay is covered by testEndReplayAndLoop().
  CHECK(a.videoEnds == 0);
  CHECK(a.underruns == 1);
  CHECK(a.underrunMaster == 1);
  CHECK(a.seekFrameIndex == 5);
  CHECK(a.finalReport == b.finalReport);
  CHECK(a.finalReport.find("underrun_frames=1") != std::string::npos);
  CHECK(a.finalReport.find("paused_clock_on_stop=1") != std::string::npos);
  CHECK(a.finalReport.find("video_state=Idle") != std::string::npos);
  CHECK(a.finalReport.find("clock_running=false") != std::string::npos);

  std::ostringstream hex;
  hex << std::hex << std::setw(16) << std::setfill('0') << a.hash;
  g_av_runtime_session_hash = hex.str();
}

}  // namespace

void runAvRuntimeTests() {
  testOwnershipAndAdapterWiring();
  testDriftSlewAndForwardResync();
  testStallFallbackAndBackwardResync();
  testMixerPumpUnderrunAndAudioToggle();
  testPreloadFadeInPauseResume();
  testSeekSingleClockEpochAndClamping();
  testEndReplayAndLoop();
  testRendererUploaderIntegration();
  testFadeOutAndStop();
  testLoopAdapter();
  testErrorsConfigAndReset();
  testDeterministicScriptedSession();
}

}  // namespace dg::runtime::test
