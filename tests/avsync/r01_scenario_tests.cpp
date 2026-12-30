// Full r01-style host scenario: d04 renderer texture upload + d06 mixer/WAV
// audio pump + d08 fixed-step game loop + d11 video player on one master clock.
#include "test_harness.h"

#include <cmath>
#include <cstdint>
#include <iomanip>
#include <memory>
#include <sstream>
#include <string>
#include <string_view>
#include <vector>

#include "avsync/presentation_scheduler.h"
#include "avsync/renderer_video_uploader.h"
#include "avsync/runtime_integration.h"
#include "core/game_loop.h"
#include "core/state_machine.h"
#include "dg/audio/audio_clip.hpp"
#include "dg/audio/mixer.hpp"
#include "dg/audio/wav_backend.hpp"
#include "dg/audio/wav_io.hpp"
#include "host_sources.h"
#include "render/renderer.h"

namespace dg::avsync::test {
namespace {

constexpr uint32_t kFbSize = 16;

struct SceneProbe {
  uint64_t updates = 0;
  uint64_t renders = 0;
  uint64_t renderSawTexture = 0;
  double lastDt = 0.0;
  double lastAlpha = -1.0;
  double simulatedTime = 0.0;
};

class SceneState final : public dg::core::State {
 public:
  SceneState(SceneProbe* probe, const RendererVideoUploader* uploader)
      : probe_(probe), uploader_(uploader) {}

  std::string_view name() const override { return "r01-scene"; }

  void update(dg::core::StateMachine&,
              const dg::core::TickContext& ctx) override {
    ++probe_->updates;
    probe_->lastDt = ctx.dt;
    probe_->simulatedTime = ctx.elapsed;
  }

  void render(const dg::core::StateMachine&,
              dg::core::RenderContext& ctx) const override {
    ++probe_->renders;
    probe_->lastAlpha = ctx.interpolation_alpha;
    if (uploader_ != nullptr && uploader_->hasTexture()) {
      ++probe_->renderSawTexture;
    }
  }

 private:
  SceneProbe* probe_ = nullptr;
  const RendererVideoUploader* uploader_ = nullptr;
};

bool drawAndCaptureVideo(dg::render::Renderer& renderer,
                         dg::render::PipelineId pipeline,
                         dg::render::TextureId texture,
                         uint32_t width, uint32_t height,
                         std::vector<uint8_t>& fb) {
  std::string error;
  if (!renderer.beginFrame(dg::render::Color::black(), &error)) {
    return false;
  }
  dg::render::Rect dst;
  dst.x = 0.0f;
  dst.y = 0.0f;
  dst.width = static_cast<float>(width);
  dst.height = static_cast<float>(height);
  if (!renderer.drawRect(pipeline, texture, dst, dg::render::Color::white(),
                         dg::render::UvRect::full(), &error)) {
    return false;
  }
  if (!renderer.endFrame(&error)) {
    return false;
  }
  if (!renderer.captureFrame(fb, &error)) {
    return false;
  }
  return fb.size() == static_cast<size_t>(kFbSize) * kFbSize * 4;
}

bool pixelNear(const std::vector<uint8_t>& fb, uint32_t x, uint32_t y,
               const dg::render::Color& c) {
  const size_t i = (static_cast<size_t>(y) * kFbSize + x) * 4;
  if (i + 3 >= fb.size()) {
    return false;
  }
  auto nearByte = [](uint8_t a, uint8_t b) {
    const int d = static_cast<int>(a) - static_cast<int>(b);
    return d >= -1 && d <= 1;
  };
  return nearByte(fb[i + 0], c.r) && nearByte(fb[i + 1], c.g) &&
         nearByte(fb[i + 2], c.b) && nearByte(fb[i + 3], c.a);
}

void testR01Scenario() {
  TempDir temp("r01_scene");
  const std::filesystem::path videoDir = temp.path() / "video";
  const uint32_t frameWidth = 8;
  const uint32_t frameHeight = 8;
  const double fps = 20.0;
  const uint32_t frameCount = 4;
  CHECK(writeSyntheticDirectory(videoDir, frameWidth, frameHeight, fps,
                                frameCount));

  // --- d04 software renderer + video texture uploader -----------------------
  dg::render::Renderer renderer;
  dg::render::RendererConfig renderConfig;
  renderConfig.backend = dg::render::BackendKind::Software;
  renderConfig.width = kFbSize;
  renderConfig.height = kFbSize;
  std::string error;
  CHECK(renderer.initialize(renderConfig, &error));
  CHECK_MSG(error.empty(), error);
  dg::render::PipelineDesc pipelineDesc;
  pipelineDesc.blend = dg::render::BlendMode::None;
  pipelineDesc.filter = dg::render::FilterMode::Nearest;
  pipelineDesc.wrap = dg::render::WrapMode::Clamp;
  const dg::render::PipelineId pipeline =
      renderer.createPipeline(pipelineDesc, &error);
  CHECK(pipeline != dg::render::kInvalidPipeline);

  const std::string wavPath = temp.file("scene_mix.wav");
  const double dt = 1.0 / 60.0;
  const uint32_t framesPerTick = 800;  // 800 / 48000 = 1/60 s

  uint64_t scenarioTicks = 0;
  uint64_t scenarioSimTicks = 0;
  uint64_t wavFrames = 0;
  std::vector<uint32_t> stagedSequence;
  std::vector<double> stagedPresentation;
  int iter = 0;

  {
    RendererVideoUploader uploader(&renderer);
    SceneProbe probe;
    dg::core::StateMachine machine;
    machine.request_push(std::make_unique<SceneState>(&probe, &uploader));
    CHECK(machine.apply_transitions() == 1);
    CHECK(machine.depth() == 1);

    dg::core::LoopConfig loopConfig;
    loopConfig.mode = dg::core::StepMode::Fixed;
    loopConfig.fixed_dt = 1.0 / 60.0;
    loopConfig.max_fixed_steps_per_frame = 8;
    loopConfig.max_frame_dt = 0.25;
    loopConfig.stop_on_empty_stack = true;
    dg::core::GameLoop loop(machine, loopConfig);

    // --- d06 Mixer + looping synthetic clip --------------------------------
    dg::audio::Mixer mixer(48000);
    std::vector<float> clipSamples(48 * 2);
    for (size_t i = 0; i < 48; ++i) {
      clipSamples[i * 2 + 0] = 0.25f;
      clipSamples[i * 2 + 1] = -0.125f;
    }
    auto clip = std::make_shared<const dg::audio::AudioClip>(
        clipSamples, 48000, dg::audio::kMixChannels);
    dg::audio::VoiceParams voiceParams;
    voiceParams.bus = dg::audio::BusId::BGM;
    voiceParams.loop = true;
    const dg::audio::VoiceHandle voice = mixer.addOneShot(clip, voiceParams);
    CHECK(voice != dg::audio::kInvalidVoiceHandle);

    // --- Scheduler + timer + game loop + audio pump ------------------------
    ManualPlatformTimer timer(0.0);
    SchedulerConfig schedulerConfig;
    schedulerConfig.useAudioMaster = true;
    schedulerConfig.clock.sampleRate = 48000;
    schedulerConfig.clock.audioAvailable = true;
    schedulerConfig.clock.playbackRate = 1.0;
    schedulerConfig.clock.stallTimeoutSeconds = 0.5;
    schedulerConfig.clock.maxSlewRate = 0.05;
    schedulerConfig.clock.hardResyncThresholdSeconds = 0.25;
    PresentationScheduler scheduler(schedulerConfig, &timer);
    scheduler.attachGameLoop(&loop);
    scheduler.setStageCallback([&](const StagedFrame& frame, std::string*) {
      stagedSequence.push_back(frame.frameIndex);
      stagedPresentation.push_back(frame.presentationSeconds);
      return true;
    });

    MixerClockPump pump(&mixer, &scheduler);
    CHECK(pump.clock() == &scheduler.clock());
    dg::audio::WavFileBackendConfig wavConfig;
    wavConfig.path = wavPath;
    wavConfig.format = dg::audio::SampleFormat::Float32;
    wavConfig.spec = {48000, 2};
    wavConfig.blockFrames = 256;
    dg::audio::WavFileBackend backend(wavConfig);
    CHECK(backend.open({48000, 2}, &MixerClockPump::renderCallback, &pump,
                       &error));
    CHECK_MSG(error.empty(), error);
    CHECK(backend.start());

    // --- Host video open through the r01 helper ----------------------------
    dg::video::DirectoryFrameHints hints;
    hints.width = frameWidth;
    hints.height = frameHeight;
    hints.fps = fps;
    hints.frameCount = frameCount;
    dg::video::PlaybackOptions videoOptions;
    videoOptions.loopCount = 0;
    videoOptions.playbackRate = 1.0;
    videoOptions.autoplay = false;
    videoOptions.audioStallTimeoutSeconds = 0.5;

    // Error path first: missing host path fails cleanly.
    std::string openError;
    CHECK(!openHostVideoOnScheduler(scheduler, temp.file("missing_video"),
                                    hints, videoOptions, &uploader,
                                    &openError));
    CHECK(!openError.empty());
    CHECK(!scheduler.hasVideo());
    CHECK(scheduler.state() == SchedulerState::Paused);
    CHECK(!uploader.hasTexture());

    openError.clear();
    CHECK(openHostVideoOnScheduler(scheduler, videoDir.string(), hints,
                                   videoOptions, &uploader, &openError));
    CHECK_MSG(openError.empty(), openError);
    CHECK(scheduler.hasVideo());
    CHECK(scheduler.state() == SchedulerState::Paused);
    CHECK(scheduler.player().backendName() != std::string("none"));
    CHECK(!uploader.hasTexture());

    scheduler.play();
    CHECK(scheduler.state() == SchedulerState::Playing);
    CHECK(scheduler.stats().plays == 1);

    std::vector<uint8_t> fb;
    uint64_t pixelVerifiedDraws = 0;
    bool ended = false;
    SchedulerTickReport report;
    for (int step = 0; step < 40 && !ended; ++step) {
      timer.advance(dt);
      CHECK(backend.renderOffline(framesPerTick, &error));
      CHECK_MSG(error.empty(), error);
      report = scheduler.tick();
      ++scenarioTicks;
      scenarioSimTicks += report.simTicksRun;
      if (report.pausedByVideoEnd) {
        // Final tick: the clock was paused at the video end boundary.
        CHECK(!report.running);
        CHECK(report.master == ClockMaster::Paused);
        CHECK(report.videoEnded);
      } else {
        CHECK(report.running);
        CHECK(report.master == ClockMaster::AudioSamples);
        CHECK(!report.videoEnded);
      }
      CHECK(!report.audioStalled);
      CHECK(!report.underrun);
      CHECK(report.videoOpen);
      CHECK(report.video.clockSource == dg::video::ClockSource::Audio);
      CHECK(report.hasGameLoop);
      CHECK(report.simRendered);
      CHECK(report.interpolationAlpha >= 0.0 &&
            report.interpolationAlpha <= 1.0);
      CHECK_NEAR(report.presentationSeconds, (step + 1) * dt, 1e-9);
      CHECK_NEAR(report.presentationDeltaSeconds, dt, 1e-9);

      if (uploader.hasTexture()) {
        CHECK(drawAndCaptureVideo(renderer, pipeline, uploader.textureId(),
                                  frameWidth, frameHeight, fb));
        const dg::render::Color expected = frameColor(report.video.frameIndex);
        const bool ok00 = pixelNear(fb, 0, 0, expected);
        const bool ok77 = pixelNear(fb, frameWidth - 1, frameHeight - 1,
                                    expected);
        CHECK_MSG(ok00 && ok77,
                  "tick " << scenarioTicks << " frame "
                          << report.video.frameIndex << " pixel mismatch");
        if (ok00 && ok77) {
          ++pixelVerifiedDraws;
        }
      }
      if (report.video.looped) {
        CHECK(false);  // loopCount=0 clip must not loop
      }
      if (report.pausedByVideoEnd) {
        ended = true;
      }
      ++iter;
    }
    CHECK(ended);
    CHECK_MSG(iter == 12, "expected 12 ticks for 0.2 s at 60 Hz, got " << iter);
    CHECK(scenarioTicks == 12);
    CHECK(report.videoEnded);
    CHECK(report.pausedByVideoEnd);
    CHECK(!report.running);
    CHECK(report.master == ClockMaster::Paused);
    CHECK(report.video.ended);
    CHECK(report.video.frameIndex == frameCount - 1);
    CHECK(scheduler.state() == SchedulerState::Ended);
    CHECK(!scheduler.isRunning());
    CHECK(!scheduler.player().isPlaying());
    CHECK(scheduler.player().state() == dg::video::PlaybackState::Ended);
    CHECK(scheduler.stats().videoEnds == 1);
    CHECK(scheduler.stats().videoLoops == 0);
    CHECK(scheduler.stats().framesStaged == 4);
    CHECK(scheduler.stats().framesUploaded == 4);
    CHECK(scheduler.stats().uploadFailures == 0);
    CHECK(scheduler.stats().seeks == 0);
    CHECK(scheduler.stats().runningTicks == 12);
    CHECK(scheduler.stats().pausedTicks == 0);
    CHECK(scheduler.stats().stalledTicks == 0);
    CHECK(scheduler.stats().underrunTicks == 0);
    CHECK(scheduler.clock().stats().audioDrivenUpdates == 12);
    CHECK(scheduler.clock().stats().platformFallbackUpdates == 0);
    CHECK(scheduler.clock().stats().hardResyncs == 0);
    CHECK(scheduler.clock().stats().stallFallbacks == 0);
    CHECK(scheduler.clock().stats().maxAbsSlewRate <= 0.05 + 1e-12);
    CHECK(scheduler.clock().snapshot().renderedFrames == 12 * framesPerTick);
    CHECK(scheduler.player().stats().updates == 12);
    CHECK(scheduler.player().stats().framesPresented == 4);
    CHECK(scheduler.player().stats().uploadFailures == 0);
    CHECK(scheduler.player().stats().audioDrivenUpdates == 12);
    CHECK(scheduler.player().stats().wallDrivenUpdates == 0);
    CHECK(scheduler.player().stats().audioFallbackUpdates == 0);
    CHECK(scheduler.player().stats().audioStallFallbacks == 0);
    CHECK(scheduler.player().stats().maxAudioDriftSeconds < 5e-4);
    CHECK(stagedSequence.size() == 4);
    CHECK(stagedSequence == std::vector<uint32_t>({0, 1, 2, 3}));
    CHECK(stagedPresentation.size() == 4);
    if (stagedPresentation.size() == 4) {
      // 20 fps frames change at 0, 0.05, 0.10 and 0.15 s; the 60 Hz playback
      // ticks that first stage them land at 1/60, 3/60, 6/60 and 9/60 s.
      CHECK_NEAR(stagedPresentation[0], 1.0 * dt, 1e-9);
      CHECK_NEAR(stagedPresentation[1], 3.0 * dt, 1e-9);
      CHECK_NEAR(stagedPresentation[2], 6.0 * dt, 1e-9);
      CHECK_NEAR(stagedPresentation[3], 9.0 * dt, 1e-9);
    }
    CHECK(pixelVerifiedDraws == 12);
    CHECK(probe.renders == 12);
    CHECK(probe.renderSawTexture == 12);
    CHECK(probe.updates >= 11 && probe.updates <= 13);
    CHECK(probe.updates == scheduler.stats().simTicksRun);
    CHECK(probe.updates == loop.machine().tick_index());
    CHECK(scenarioSimTicks == probe.updates);
    CHECK(loop.stats().frames == 12);
    CHECK(loop.stats().renders == 12);
    CHECK(loop.stats().dropped_steps == 0);
    CHECK_NEAR(probe.lastDt, 1.0 / 60.0, 1e-12);
    CHECK_NEAR(probe.lastAlpha, report.interpolationAlpha, 1e-12);

    CHECK(pump.callbacks() == 12 * 4);  // 800 frames / 256-frame blocks
    CHECK(pump.framesRendered() == 12 * framesPerTick);
    CHECK(mixer.stats().framesRendered == 12 * framesPerTick);
    CHECK(uploader.hasTexture());
    CHECK(uploader.uploads() == 4);
    CHECK(uploader.textureCreates() == 1);  // all frames 8x8
    CHECK(uploader.textureUpdates() == 4);
    CHECK(uploader.textureReleases() == 0);
    CHECK(renderer.stats().live_textures == 1);

    // Stop and inspect the rendered WAV (synthetic PCM through the real d06
    // mixer backend driven by the same clock that paced video/simulation).
    backend.stop();
    backend.close();
    CHECK(backend.status().callbacks == 12 * 4);
    CHECK(backend.status().framesRendered == 12 * framesPerTick);

    dg::audio::WavData wav;
    CHECK(dg::audio::readWavFile(wavPath, wav, &error));
    CHECK_MSG(error.empty(), error);
    wavFrames = wav.frameCount;
    CHECK(wav.sampleRate == 48000);
    CHECK(wav.channels == 2);
    CHECK(wav.sourceFormat == dg::audio::SampleFormat::Float32);
    CHECK(wav.frameCount == 12 * framesPerTick);
    CHECK(wav.samples.size() == static_cast<size_t>(wav.frameCount) * 2);
    if (wav.samples.size() >= 2) {
      CHECK_NEAR(wav.samples[0], 0.25, 1e-5);
      CHECK_NEAR(wav.samples[1], -0.125, 1e-5);
      CHECK_NEAR(wav.samples[wav.samples.size() - 2], 0.25, 1e-5);
      CHECK_NEAR(wav.samples[wav.samples.size() - 1], -0.125, 1e-5);
    }

    // Deterministic text report (written by --timing-report, never committed).
    std::ostringstream reportOut;
    reportOut << std::fixed << std::setprecision(6);
    reportOut << "A/V sync deterministic host timing report (r09)\n";
    reportOut << "scenario=software-renderer+mixer-wav+fixed-game-loop+"
                 "directory-video\n";
    reportOut << "scenario.video_frames=" << frameCount << "\n";
    reportOut << "scenario.video_fps=" << fps << "\n";
    reportOut << "scenario.ticks=" << scenarioTicks << "\n";
    reportOut << "scenario.frames_per_tick=" << framesPerTick << "\n";
    reportOut << "scenario.wav_frames=" << wavFrames << "\n";
    reportOut << "scenario.sim_ticks=" << probe.updates << "\n";
    reportOut << "scenario.sim_renders=" << probe.renders << "\n";
    reportOut << "scenario.pixel_verified_draws=" << pixelVerifiedDraws
              << "\n";
    reportOut << "scenario.uploader.texture_creates="
              << uploader.textureCreates() << "\n";
    reportOut << "scenario.uploader.texture_updates="
              << uploader.textureUpdates() << "\n";
    reportOut << "scenario.uploader.texture_releases="
              << uploader.textureReleases() << "\n";
    reportOut << "scenario.mixer_frames=" << mixer.stats().framesRendered
              << "\n";
    reportOut << "\n[" << "PresentationScheduler::makeReport]\n";
    reportOut << scheduler.makeReport();
    reportOut << "\n[" << "VideoPlayer::makeTimingReport]\n";
    reportOut << scheduler.player().makeTimingReport();
    g_timingReport = reportOut.str();
    CHECK(g_timingReport.find("scenario.ticks=12") != std::string::npos);
    CHECK(g_timingReport.find("scheduler.frames_uploaded=4") !=
          std::string::npos);
    CHECK(g_timingReport.find("clock.audio_driven_updates=12") !=
          std::string::npos);
  }

  // Scheduler destructor closed the player -> uploader released its texture
  // while the renderer is still alive.
  CHECK(renderer.stats().live_textures == 0);
  CHECK(renderer.stats().texture_creates == 1);
  CHECK(renderer.stats().texture_destroys == 1);
  CHECK(renderer.destroyPipeline(pipeline));
}

}  // namespace

void runR01ScenarioTests() { testR01Scenario(); }

}  // namespace dg::avsync::test
