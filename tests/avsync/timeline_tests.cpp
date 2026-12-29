// Scheduler transport, reset, fixed-step game loop and stall/resync tests.
#include "test_harness.h"

#include <limits>
#include <memory>
#include <string>
#include <string_view>
#include <vector>

#include "avsync/presentation_scheduler.h"
#include "core/game_loop.h"
#include "core/state_machine.h"
#include "host_sources.h"

namespace dg::avsync::test {
namespace {

SchedulerConfig wallConfig() {
  SchedulerConfig cfg;
  cfg.useAudioMaster = false;
  cfg.clock.playbackRate = 1.0;
  cfg.video.loopCount = 0;
  cfg.video.playbackRate = 1.0;
  cfg.video.autoplay = false;
  return cfg;
}

SchedulerConfig audioConfig() {
  SchedulerConfig cfg;
  cfg.useAudioMaster = true;
  cfg.clock.sampleRate = 48000;
  cfg.clock.audioAvailable = true;
  cfg.clock.playbackRate = 1.0;
  cfg.clock.stallTimeoutSeconds = 0.5;
  cfg.clock.maxSlewRate = 0.05;
  cfg.clock.hardResyncThresholdSeconds = 0.25;
  cfg.video.loopCount = 0;
  cfg.video.playbackRate = 1.0;
  cfg.video.autoplay = false;
  return cfg;
}

dg::video::PlaybackOptions defaultOptions() {
  dg::video::PlaybackOptions options;
  options.loopCount = 0;
  options.playbackRate = 1.0;
  options.autoplay = false;
  return options;
}

void testTransportSeekPauseReset() {
  TempDir temp("transport");
  const std::string clip = temp.file("transport.dgfv");
  CHECK(writeSyntheticDgfv(clip, 8, 8, 10, 1, 10));  // 1.0 s at 10 fps

  ManualPlatformTimer timer(0.0);
  PresentationScheduler scheduler(wallConfig(), &timer);
  RecordingUploader sink;
  std::vector<uint64_t> serials;
  scheduler.setStageCallback([&](const StagedFrame& frame, std::string*) {
    serials.push_back(frame.presentationSerial);
    return true;
  });
  const dg::video::PlaybackOptions options = defaultOptions();
  std::unique_ptr<dg::video::VideoSource> source =
      dg::video::openHostSource(clip, {}, nullptr);
  std::string error;
  CHECK(scheduler.openVideo(std::move(source), clip, options, &sink, &error));
  CHECK(scheduler.state() == SchedulerState::Paused);

  // Initial paused tick uploads frame 0.
  SchedulerTickReport report = scheduler.tick();
  CHECK(report.tick == 1);
  CHECK(!report.running);
  CHECK(report.master == ClockMaster::Paused);
  CHECK(report.video.framePresented);
  CHECK(report.video.frameIndex == 0);
  CHECK(report.video.clockSource == dg::video::ClockSource::None);
  CHECK(sink.uploadCount == 1);
  CHECK(serials.size() == 1 && serials.back() == 1);

  // Play on the wall timeline (bridge disabled by useAudioMaster=false).
  scheduler.play();
  CHECK(scheduler.state() == SchedulerState::Playing);
  CHECK(scheduler.isRunning());
  CHECK(scheduler.stats().plays == 1);
  for (int i = 1; i <= 8; ++i) {
    timer.advance(0.05);
    report = scheduler.tick();
    CHECK(report.running);
    CHECK(report.master == ClockMaster::PlatformTimer);
    CHECK_NEAR(report.presentationSeconds, 0.05 * i, 1e-9);
    CHECK_NEAR(report.presentationDeltaSeconds, 0.05, 1e-9);
    CHECK(report.videoOpen);
    CHECK(report.video.clockSource == dg::video::ClockSource::Wall);
    CHECK(!report.videoEnded);
    CHECK(scheduler.state() == SchedulerState::Playing);
  }
  CHECK(sink.uploadCount == 5);
  const std::vector<uint32_t> expectedFirst = {0, 1, 2, 3, 4};
  CHECK(sink.frameIndices == expectedFirst);
  CHECK_NEAR(scheduler.player().positionSeconds(), 0.4, 1e-9);

  // Pause freezes presentation, video and simulation even while the platform
  // timer advances.
  scheduler.pause();
  CHECK(scheduler.state() == SchedulerState::Paused);
  CHECK(!scheduler.isRunning());
  CHECK(scheduler.stats().pauses == 1);
  timer.advance(0.5);
  for (int i = 0; i < 3; ++i) {
    report = scheduler.tick();
    CHECK(!report.running);
    CHECK(report.master == ClockMaster::Paused);
    CHECK_NEAR(report.presentationSeconds, 0.4, 1e-9);
    CHECK_NEAR(report.presentationDeltaSeconds, 0.0, 0.0);
    CHECK(report.videoOpen);
    CHECK(!report.video.framePresented);
    CHECK(report.video.frameIndex == 4);
  }
  CHECK(sink.uploadCount == 5);
  CHECK(scheduler.stats().pausedTicks == 4);

  // Paused seeks: negative clamps to 0, uploads happen on the next paused tick.
  CHECK(scheduler.seek(-1.0));
  CHECK(scheduler.state() == SchedulerState::Paused);
  CHECK_NEAR(scheduler.clock().presentationTimeSeconds(), 0.0, 0.0);
  CHECK_NEAR(scheduler.player().positionSeconds(), 0.0, 0.0);
  CHECK(scheduler.stats().seeks == 1);
  report = scheduler.tick();
  CHECK(report.video.framePresented);
  CHECK(report.video.frameIndex == 0);
  CHECK_NEAR(report.presentationSeconds, 0.0, 0.0);
  CHECK(sink.uploadCount == 6);
  CHECK(sink.frameIndices.back() == 0);

  CHECK(scheduler.seek(0.25));
  CHECK(scheduler.stats().seeks == 2);
  CHECK_NEAR(scheduler.clock().presentationTimeSeconds(), 0.25, 1e-9);
  report = scheduler.tick();
  CHECK(report.video.framePresented);
  CHECK(report.video.frameIndex == 2);
  CHECK_NEAR(report.video.mediaTimeSeconds, 0.25, 1e-9);
  CHECK(sink.uploadCount == 7);
  CHECK(sink.frameIndices.back() == 2);

  // Non-finite seek is rejected without changing state or counters.
  CHECK(!scheduler.seek(std::numeric_limits<double>::quiet_NaN()));
  CHECK(!scheduler.seek(std::numeric_limits<double>::infinity()));
  CHECK(scheduler.stats().seeks == 2);
  CHECK_NEAR(scheduler.clock().presentationTimeSeconds(), 0.25, 1e-9);

  // Resume from 0.25: next tick advances to 0.30 (frame 3).
  scheduler.play();
  CHECK(scheduler.state() == SchedulerState::Playing);
  CHECK(scheduler.stats().plays == 2);
  timer.advance(0.05);
  report = scheduler.tick();
  CHECK(report.running);
  CHECK_NEAR(report.presentationSeconds, 0.30, 1e-9);
  CHECK_NEAR(report.presentationDeltaSeconds, 0.05, 1e-9);
  CHECK(report.video.clockSource == dg::video::ClockSource::Wall);
  CHECK(report.video.frameIndex == 3);
  CHECK(sink.uploadCount == 8);
  CHECK(sink.frameIndices.back() == 3);

  // Running seek re-baselines simulation (no jump on the following tick) and
  // preserves playing state; next frame selected from the new position.
  CHECK(scheduler.seek(0.5));
  CHECK(scheduler.state() == SchedulerState::Playing);
  CHECK(scheduler.isRunning());
  CHECK(scheduler.stats().seeks == 3);
  CHECK(scheduler.player().state() == dg::video::PlaybackState::Playing);
  CHECK_NEAR(scheduler.clock().presentationTimeSeconds(), 0.5, 1e-9);
  timer.advance(0.05);
  report = scheduler.tick();
  CHECK(report.running);
  CHECK_NEAR(report.presentationSeconds, 0.55, 1e-9);
  CHECK_NEAR(report.presentationDeltaSeconds, 0.05, 1e-9);
  CHECK(report.video.clockSource == dg::video::ClockSource::Wall);
  CHECK(report.video.frameIndex == 5);
  CHECK(sink.uploadCount == 9);
  CHECK(sink.frameIndices.back() == 5);

  // Playback rate validation and application to both clock and player.
  CHECK(!scheduler.setPlaybackRate(0.0));
  CHECK(!scheduler.setPlaybackRate(-2.0));
  CHECK(!scheduler.setPlaybackRate(std::numeric_limits<double>::quiet_NaN()));
  CHECK_NEAR(scheduler.clock().config().playbackRate, 1.0, 0.0);
  CHECK_NEAR(scheduler.player().options().playbackRate, 1.0, 0.0);
  CHECK(scheduler.setPlaybackRate(2.0));
  CHECK_NEAR(scheduler.clock().config().playbackRate, 2.0, 0.0);
  CHECK_NEAR(scheduler.player().options().playbackRate, 2.0, 0.0);
  timer.advance(0.05);
  report = scheduler.tick();
  CHECK_NEAR(report.presentationSeconds, 0.65, 1e-9);
  CHECK_NEAR(report.presentationDeltaSeconds, 0.10, 1e-9);
  CHECK_NEAR(report.effectiveRate, 2.0, 1e-12);
  CHECK(report.video.clockSource == dg::video::ClockSource::Wall);
  CHECK(report.video.frameIndex == 6);
  CHECK_NEAR(report.video.mediaTimeSeconds, 0.65, 1e-9);
  CHECK(sink.uploadCount == 10);
  CHECK(sink.frameIndices.back() == 6);

  // reset(): full scheduler/clock reset at 0.3 s, paused; player stats and
  // sink attachment survive, serial and tick counters restart.
  const uint64_t playerPresentedBeforeReset =
      scheduler.player().stats().framesPresented;
  CHECK(playerPresentedBeforeReset > 0);
  scheduler.reset(0.3);
  CHECK(scheduler.state() == SchedulerState::Paused);
  CHECK(!scheduler.isRunning());
  CHECK_NEAR(scheduler.clock().presentationTimeSeconds(), 0.3, 1e-9);
  CHECK(scheduler.clock().snapshot().master == ClockMaster::Paused);
  CHECK(scheduler.player().state() == dg::video::PlaybackState::Paused);
  CHECK_NEAR(scheduler.player().positionSeconds(), 0.3, 1e-9);
  CHECK(scheduler.stats().ticks == 0);
  CHECK(scheduler.stats().runningTicks == 0);
  CHECK(scheduler.stats().pausedTicks == 0);
  CHECK(scheduler.stats().seeks == 0);
  CHECK(scheduler.stats().plays == 0);
  CHECK(scheduler.stats().pauses == 0);
  CHECK(scheduler.stats().framesStaged == 0);
  CHECK(scheduler.stats().framesUploaded == 0);
  CHECK(scheduler.lastTick().tick == 0);
  CHECK(scheduler.clock().stats().updates == 0);
  CHECK(scheduler.clock().stats().seeks == 0);
  CHECK(scheduler.clock().stats().resumes == 0);
  CHECK(scheduler.player().stats().framesPresented == playerPresentedBeforeReset);
  CHECK(scheduler.hasVideo());

  report = scheduler.tick();
  CHECK(report.tick == 1);
  CHECK(!report.running);
  CHECK(report.master == ClockMaster::Paused);
  CHECK_NEAR(report.presentationSeconds, 0.3, 1e-9);
  CHECK(report.video.framePresented);
  CHECK(report.video.frameIndex == 3);
  CHECK(scheduler.stats().framesStaged == 1);
  CHECK(scheduler.stats().framesUploaded == 1);
  CHECK(sink.uploadCount == 11);
  CHECK(sink.frameIndices.back() == 3);
  CHECK(serials.back() == 1);  // presentationSerial restarted

  // reset() with a negative target clamps to 0.
  scheduler.reset(-2.0);
  CHECK_NEAR(scheduler.clock().presentationTimeSeconds(), 0.0, 0.0);
  CHECK_NEAR(scheduler.player().positionSeconds(), 0.0, 0.0);
  CHECK(scheduler.stats().ticks == 0);
  report = scheduler.tick();
  CHECK(report.tick == 1);
  CHECK(report.video.framePresented);
  CHECK(report.video.frameIndex == 0);
  CHECK(serials.back() == 1);
  CHECK(scheduler.stats().framesStaged == 1);

  // Closed-video transport: seek/reset operate on the master clock directly.
  scheduler.closeVideo();
  CHECK(!scheduler.hasVideo());
  CHECK(sink.closedCount == 1);
  CHECK(scheduler.state() == SchedulerState::Paused);
  CHECK(scheduler.seek(2.0));
  CHECK_NEAR(scheduler.clock().presentationTimeSeconds(), 2.0, 1e-9);
  CHECK(scheduler.stats().seeks == 1);
  scheduler.reset(1.5);
  CHECK_NEAR(scheduler.clock().presentationTimeSeconds(), 1.5, 1e-9);
  CHECK(scheduler.stats().ticks == 0);
  CHECK(scheduler.stats().seeks == 0);
  CHECK(scheduler.clock().stats().updates == 0);
  scheduler.reset(std::numeric_limits<double>::quiet_NaN());
  CHECK_NEAR(scheduler.clock().presentationTimeSeconds(), 0.0, 0.0);

  // Closing a video while playing keeps the master clock (audio-only) alive.
  std::unique_ptr<dg::video::VideoSource> source2 =
      dg::video::openHostSource(clip, {}, nullptr);
  CHECK(scheduler.openVideo(std::move(source2), clip, options, &sink, &error));
  scheduler.play();
  timer.advance(0.05);
  report = scheduler.tick();
  CHECK(report.running);
  CHECK(report.videoOpen);
  scheduler.closeVideo();
  CHECK(sink.closedCount == 2);
  CHECK(!scheduler.hasVideo());
  CHECK(scheduler.state() == SchedulerState::Playing);
  CHECK(scheduler.isRunning());
  timer.advance(0.05);
  const double beforeCloseTick = report.presentationSeconds;
  report = scheduler.tick();
  CHECK(report.running);
  CHECK(!report.videoOpen);
  CHECK_NEAR(report.presentationSeconds, beforeCloseTick + 0.05, 1e-9);
  CHECK_NEAR(report.presentationDeltaSeconds, 0.05, 1e-9);
  CHECK(report.master == ClockMaster::PlatformTimer);
  scheduler.pause();
  CHECK(scheduler.state() == SchedulerState::Paused);
  CHECK(!scheduler.isRunning());
}

void testConfigOverloadAutoplayAndLoopSetters() {
  TempDir temp("overload");
  const std::string clip = temp.file("autoplay.dgfv");
  CHECK(writeSyntheticDgfv(clip, 8, 8, 10, 1, 4));  // 0.4 s at 10 fps

  SchedulerConfig cfg = wallConfig();
  cfg.video.loopCount = -1;
  cfg.video.playbackRate = 2.0;
  cfg.video.autoplay = true;
  ManualPlatformTimer timer(0.0);
  PresentationScheduler scheduler(cfg, &timer);
  RecordingUploader sink;
  std::unique_ptr<dg::video::VideoSource> source =
      dg::video::openHostSource(clip, {}, nullptr);
  std::string error;
  CHECK(scheduler.openVideo(std::move(source), clip, &sink, &error));
  CHECK(scheduler.state() == SchedulerState::Playing);
  CHECK(scheduler.isRunning());
  CHECK(scheduler.stats().plays == 1);
  CHECK_NEAR(scheduler.clock().config().playbackRate, 2.0, 0.0);
  CHECK_NEAR(scheduler.player().options().playbackRate, 2.0, 0.0);
  CHECK(scheduler.player().options().loopCount == -1);
  CHECK(scheduler.player().isPlaying());

  timer.advance(0.05);
  SchedulerTickReport report = scheduler.tick();
  CHECK(report.running);
  CHECK(report.master == ClockMaster::PlatformTimer);
  CHECK_NEAR(report.presentationSeconds, 0.1, 1e-9);
  CHECK_NEAR(report.presentationDeltaSeconds, 0.1, 1e-9);
  CHECK(report.videoOpen);
  CHECK(report.video.clockSource == dg::video::ClockSource::Wall);
  CHECK(report.video.frameIndex == 1);
  CHECK(sink.uploadCount == 1);
  CHECK(sink.lastFrameIndex == 1);
  CHECK_NEAR(report.video.mediaTimeSeconds, 0.1, 1e-9);
  CHECK(scheduler.state() == SchedulerState::Playing);

  scheduler.setLoopCount(0);
  CHECK(scheduler.player().options().loopCount == 0);
  scheduler.setLooping(true);
  CHECK(scheduler.player().options().loopCount == -1);
  scheduler.setLooping(false);
  CHECK(scheduler.player().options().loopCount == 0);
  CHECK(scheduler.state() == SchedulerState::Playing);
}

struct LoopProbe {
  uint64_t updates = 0;
  uint64_t renders = 0;
  double lastDt = 0.0;
  double lastAlpha = -1.0;
  uint64_t renderSawUploads = 0;
};

class ProbeState final : public dg::core::State {
 public:
  ProbeState(LoopProbe* probe, const RecordingUploader* sink)
      : probe_(probe), sink_(sink) {}

  std::string_view name() const override { return "probe"; }

  void update(dg::core::StateMachine&, const dg::core::TickContext& ctx) override {
    ++probe_->updates;
    probe_->lastDt = ctx.dt;
  }

  void render(const dg::core::StateMachine&,
              dg::core::RenderContext& ctx) const override {
    ++probe_->renders;
    probe_->lastAlpha = ctx.interpolation_alpha;
    probe_->renderSawUploads = sink_ != nullptr ? sink_->uploadCount : 0;
  }

 private:
  LoopProbe* probe_ = nullptr;
  const RecordingUploader* sink_ = nullptr;
};

void testGameLoopFixedStepsAndPause() {
  TempDir temp("gameloop");
  const std::string clip = temp.file("loop60.dgfv");
  CHECK(writeSyntheticDgfv(clip, 8, 8, 60, 1, 60));  // 1.0 s at 60 fps

  ManualPlatformTimer timer(0.0);
  PresentationScheduler scheduler(wallConfig(), &timer);
  RecordingUploader sink;
  std::unique_ptr<dg::video::VideoSource> source =
      dg::video::openHostSource(clip, {}, nullptr);
  std::string error;
  CHECK(scheduler.openVideo(std::move(source), clip, defaultOptions(), &sink,
                            &error));

  LoopProbe probe;
  dg::core::StateMachine machine;
  machine.request_push(std::make_unique<ProbeState>(&probe, &sink));
  CHECK(machine.apply_transitions() == 1);
  dg::core::LoopConfig loopConfig;
  loopConfig.mode = dg::core::StepMode::Fixed;
  loopConfig.fixed_dt = 1.0 / 60.0;
  loopConfig.max_fixed_steps_per_frame = 8;
  loopConfig.max_frame_dt = 0.25;
  loopConfig.stop_on_empty_stack = true;
  dg::core::GameLoop loop(machine, loopConfig);
  scheduler.attachGameLoop(&loop);
  CHECK(scheduler.gameLoop() == &loop);

  // Paused tick: no GameLoop::advance, no simulation tick, no render.
  timer.advance(1.0 / 60.0);
  SchedulerTickReport report = scheduler.tick();
  CHECK(report.hasGameLoop);
  CHECK(!report.simRendered);
  CHECK(report.simTicksRun == 0);
  CHECK(report.simDroppedSteps == 0);
  CHECK_NEAR(report.interpolationAlpha, 0.0, 1e-12);
  CHECK(report.video.framePresented);
  CHECK(probe.updates == 0);
  CHECK(probe.renders == 0);
  CHECK(loop.stats().frames == 0);
  CHECK(loop.stats().renders == 0);

  scheduler.play();
  const double dt = 1.0 / 60.0;
  uint64_t sumTicks = 0;
  uint64_t sumDropped = 0;
  for (int i = 0; i < 30; ++i) {
    timer.advance(dt);
    report = scheduler.tick();
    CHECK(report.hasGameLoop);
    CHECK(report.running);
    CHECK(report.videoOpen);
    CHECK(report.simRendered);  // fixed loop renders once per advance
    CHECK(report.simTicksRun <= 2);
    CHECK(report.simDroppedSteps == 0);
    CHECK(report.interpolationAlpha >= 0.0);
    CHECK(report.interpolationAlpha <= 1.0);
    sumTicks += report.simTicksRun;
    sumDropped += report.simDroppedSteps;
  }
  CHECK(sumDropped == 0);
  CHECK(sumTicks == probe.updates);
  CHECK(probe.updates == loop.machine().tick_index());
  CHECK(probe.updates >= 29 && probe.updates <= 31);
  CHECK(probe.renders == 30);
  CHECK(loop.stats().frames == 30);
  CHECK(loop.stats().renders == 30);
  CHECK(loop.stats().ticks == probe.updates);
  CHECK(loop.stats().dropped_steps == 0);
  CHECK(scheduler.stats().simTicksRun == probe.updates);
  CHECK(scheduler.stats().simTicksDropped == 0);
  CHECK_NEAR(probe.lastDt, dt, 1e-12);
  CHECK_NEAR(probe.lastAlpha, report.interpolationAlpha, 1e-12);
  CHECK(probe.renderSawUploads >= 1);
  CHECK_NEAR(scheduler.player().positionSeconds(), 0.5, 1e-9);
  CHECK(scheduler.state() == SchedulerState::Playing);

  // Pause: GameLoop is not advanced or rendered on paused presentation ticks.
  scheduler.pause();
  timer.advance(0.5);
  const uint64_t updatesBefore = probe.updates;
  const uint64_t rendersBefore = probe.renders;
  const uint64_t loopFramesBefore = loop.stats().frames;
  for (int i = 0; i < 2; ++i) {
    report = scheduler.tick();
    CHECK(report.hasGameLoop);
    CHECK(!report.running);
    CHECK(!report.simRendered);
    CHECK(report.simTicksRun == 0);
    CHECK_NEAR(report.presentationDeltaSeconds, 0.0, 0.0);
  }
  CHECK(probe.updates == updatesBefore);
  CHECK(probe.renders == rendersBefore);
  CHECK(loop.stats().frames == loopFramesBefore);
  CHECK(loop.stats().renders == rendersBefore);

  scheduler.attachGameLoop(nullptr);
  CHECK(scheduler.gameLoop() == nullptr);
  report = scheduler.tick();
  CHECK(!report.hasGameLoop);
  CHECK(!report.simRendered);
}

void testDropClampOnLargePresentationJump() {
  ManualPlatformTimer timer(0.0);
  PresentationScheduler scheduler(wallConfig(), &timer);
  LoopProbe probe;
  dg::core::StateMachine machine;
  machine.request_push(std::make_unique<ProbeState>(&probe, nullptr));
  CHECK(machine.apply_transitions() == 1);
  dg::core::LoopConfig loopConfig;
  loopConfig.mode = dg::core::StepMode::Fixed;
  loopConfig.fixed_dt = 1.0 / 60.0;
  loopConfig.max_fixed_steps_per_frame = 8;
  loopConfig.max_frame_dt = 0.25;
  dg::core::GameLoop loop(machine, loopConfig);
  scheduler.attachGameLoop(&loop);
  scheduler.play();

  timer.advance(0.016);
  SchedulerTickReport report = scheduler.tick();
  CHECK(report.simRendered);
  CHECK(report.simTicksRun == 0);
  CHECK(report.simDroppedSteps == 0);
  CHECK_NEAR(report.interpolationAlpha, 0.016 / (1.0 / 60.0), 1e-9);
  CHECK(probe.renders == 1);
  CHECK(probe.updates == 0);
  CHECK(loop.stats().frames == 1);

  // 1.0 s presentation jump: d08 clamps to max_frame_dt 0.25 s, runs the
  // 8-step cap, and drops the 7 unserved whole fixed steps.
  timer.advance(1.0);
  report = scheduler.tick();
  CHECK(report.hasGameLoop);
  CHECK(report.running);
  CHECK_NEAR(report.presentationDeltaSeconds, 1.0, 1e-9);
  CHECK(report.simTicksRun == 8);
  CHECK(report.simDroppedSteps == 7);
  CHECK(report.simRendered);
  CHECK(report.interpolationAlpha >= 0.0 && report.interpolationAlpha <= 1.0);
  CHECK(probe.updates == 8);
  CHECK(probe.renders == 2);
  CHECK(loop.stats().frames == 2);
  CHECK(loop.stats().ticks == 8);
  CHECK(loop.stats().dropped_steps == 7);
  CHECK(scheduler.stats().simTicksRun == 8);
  CHECK(scheduler.stats().simTicksDropped == 7);
  CHECK_NEAR(loop.stats().clamped_time, 0.75, 1e-9);
  CHECK_NEAR(probe.lastDt, 1.0 / 60.0, 1e-12);
}

void testAudioUnderrunStallAndBackwardResync() {
  ManualPlatformTimer timer(0.0);
  PresentationScheduler scheduler(audioConfig(), &timer);
  LoopProbe probe;
  dg::core::StateMachine machine;
  machine.request_push(std::make_unique<ProbeState>(&probe, nullptr));
  CHECK(machine.apply_transitions() == 1);
  dg::core::LoopConfig loopConfig;
  loopConfig.mode = dg::core::StepMode::Fixed;
  loopConfig.fixed_dt = 1.0 / 60.0;
  loopConfig.max_fixed_steps_per_frame = 8;
  loopConfig.max_frame_dt = 0.25;
  dg::core::GameLoop loop(machine, loopConfig);
  scheduler.attachGameLoop(&loop);
  scheduler.play();

  const double dt = 1.0 / 60.0;
  for (int i = 1; i <= 6; ++i) {
    timer.advance(dt);
    scheduler.onSamplesRendered(800);
    const SchedulerTickReport report = scheduler.tick();
    CHECK(report.running);
    CHECK(report.master == ClockMaster::AudioSamples);
    CHECK(!report.audioStalled);
    CHECK(!report.underrun);
    CHECK_NEAR(report.presentationSeconds, i * dt, 1e-9);
    CHECK_NEAR(report.presentationDeltaSeconds, dt, 1e-9);
    CHECK(report.simRendered);
  }
  CHECK(loop.stats().frames == 6);
  CHECK(probe.renders == 6);
  CHECK(probe.updates >= 5 && probe.updates <= 7);
  CHECK(probe.updates == loop.machine().tick_index());
  const uint64_t ticksAfterStart = scheduler.stats().simTicksRun;
  CHECK(ticksAfterStart == probe.updates);

  // Underrun report: next tick uses PlatformTimer fallback, still advances
  // presentation (and the game loop) by real dt.
  scheduler.notifyUnderrun(960);
  timer.advance(dt);
  SchedulerTickReport report = scheduler.tick();
  CHECK(report.running);
  CHECK(report.master == ClockMaster::PlatformTimer);
  CHECK(report.audioStalled);
  CHECK(report.underrun);
  CHECK_NEAR(report.presentationSeconds, 7.0 * dt, 1e-9);
  CHECK_NEAR(report.presentationDeltaSeconds, dt, 1e-9);
  CHECK(report.simRendered);
  CHECK(loop.stats().frames == 7);
  CHECK(scheduler.stats().underrunTicks == 1);
  CHECK(scheduler.stats().stalledTicks == 1);
  CHECK(scheduler.clock().stats().underruns == 1);
  CHECK(scheduler.clock().stats().underrunFrames == 960);

  // Samples resume: underrun clears, residual (-10 ms) is slewed at 0.05.
  timer.advance(dt);
  scheduler.onSamplesRendered(800);
  report = scheduler.tick();
  CHECK(report.running);
  CHECK(report.master == ClockMaster::AudioSamples);
  CHECK(!report.audioStalled);
  CHECK(!report.underrun);
  CHECK_NEAR(report.audioSeconds, 5600.0 / 48000.0, 1e-9);
  CHECK_NEAR(report.presentationDeltaSeconds, dt - 0.05 * dt, 1e-9);
  CHECK_NEAR(scheduler.clock().snapshot().residualSeconds, -dt, 1e-9);
  CHECK(report.presentationSeconds > report.audioSeconds);
  CHECK(report.presentationSeconds < 8.0 * dt - 1e-12);
  CHECK(report.simRendered);
  CHECK(loop.stats().frames == 8);
  const double presentationBeforeStall = report.presentationSeconds;
  const uint64_t ticksBeforeStall = scheduler.stats().simTicksRun;

  // Stop pumping: audio stays master for 0.5 s then switches to PlatformTimer.
  uint64_t stalledReports = 0;
  for (int i = 0; i < 40; ++i) {
    timer.advance(dt);
    report = scheduler.tick();
    CHECK(report.running);
    CHECK_NEAR(report.presentationDeltaSeconds, dt, 1e-9);
    CHECK(report.simRendered);
    if (report.audioStalled) {
      ++stalledReports;
      CHECK(report.master == ClockMaster::PlatformTimer);
    } else {
      CHECK(report.master == ClockMaster::AudioSamples);
    }
  }
  CHECK(stalledReports >= 5);
  CHECK(stalledReports <= 12);
  CHECK(scheduler.clock().stats().stallFallbacks == 1);
  CHECK(scheduler.stats().stalledTicks == 1 + stalledReports);
  CHECK(loop.stats().frames == 8 + 40);
  CHECK(probe.renders == 8 + 40);
  CHECK_NEAR(report.presentationSeconds, presentationBeforeStall + 40.0 * dt,
             1e-9);
  CHECK(scheduler.stats().simTicksRun >= ticksBeforeStall + 39);
  const uint64_t ticksBeforeResume = scheduler.stats().simTicksRun;
  const uint64_t loopFramesBeforeResume = loop.stats().frames;
  const uint64_t rendersBeforeResume = probe.renders;
  const double presentationBeforeResume = report.presentationSeconds;

  // First sample after the stall is far behind the extrapolated clock: the
  // clock hard-resyncs backwards. The scheduler clamps simulation delta to 0
  // and does NOT advance the game loop backwards or by a negative step.
  timer.advance(dt);
  scheduler.onSamplesRendered(800);
  report = scheduler.tick();
  CHECK(report.running);
  CHECK(report.master == ClockMaster::AudioSamples);
  CHECK(!report.audioStalled);
  CHECK_NEAR(report.audioSeconds, 6400.0 / 48000.0, 1e-9);
  CHECK_NEAR(report.presentationSeconds, 6400.0 / 48000.0, 1e-9);
  CHECK(report.presentationSeconds < presentationBeforeResume);
  CHECK_NEAR(report.presentationDeltaSeconds, 0.0, 0.0);
  CHECK(!report.simRendered);
  CHECK(report.simTicksRun == 0);
  CHECK(report.simDroppedSteps == 0);
  CHECK(loop.stats().frames == loopFramesBeforeResume);
  CHECK(probe.renders == rendersBeforeResume);
  CHECK(scheduler.stats().simTicksRun == ticksBeforeResume);
  CHECK(scheduler.clock().stats().hardResyncs == 1);

  // Next sample advances normally from the re-locked audio timeline.
  timer.advance(dt);
  scheduler.onSamplesRendered(800);
  report = scheduler.tick();
  CHECK(report.running);
  CHECK(report.master == ClockMaster::AudioSamples);
  CHECK_NEAR(report.audioSeconds, 7200.0 / 48000.0, 1e-9);
  CHECK_NEAR(report.presentationSeconds, 7200.0 / 48000.0, 1e-9);
  CHECK_NEAR(report.presentationDeltaSeconds, dt, 1e-9);
  CHECK(report.simRendered);
  CHECK(report.simTicksRun == 1);
  CHECK(loop.stats().frames == loopFramesBeforeResume + 1);
  CHECK(probe.renders == rendersBeforeResume + 1);
  CHECK(scheduler.stats().simTicksRun == ticksBeforeResume + 1);

  // Pause during audio playback: samples ignored, no GameLoop::advance.
  scheduler.pause();
  CHECK(scheduler.state() == SchedulerState::Paused);
  const double pausedPresentation = scheduler.clock().presentationTimeSeconds();
  const uint64_t loopFramesPaused = loop.stats().frames;
  const uint64_t loopRendersPaused = probe.renders;
  timer.advance(0.5);
  scheduler.onSamplesRendered(1600);
  report = scheduler.tick();
  CHECK(!report.running);
  CHECK(report.master == ClockMaster::Paused);
  CHECK_NEAR(report.presentationSeconds, pausedPresentation, 1e-9);
  CHECK_NEAR(report.presentationDeltaSeconds, 0.0, 0.0);
  CHECK(!report.simRendered);
  CHECK(report.simTicksRun == 0);
  CHECK(loop.stats().frames == loopFramesPaused);
  CHECK(probe.renders == loopRendersPaused);
  CHECK(scheduler.clock().snapshot().renderedFrames == 7200);

  // Resume excludes the paused 0.5 s wall span.
  scheduler.play();
  timer.advance(dt);
  scheduler.onSamplesRendered(800);
  report = scheduler.tick();
  CHECK(report.running);
  CHECK(report.master == ClockMaster::AudioSamples);
  CHECK_NEAR(report.audioSeconds, 8000.0 / 48000.0, 1e-9);
  CHECK_NEAR(report.presentationSeconds, 8000.0 / 48000.0, 1e-9);
  CHECK_NEAR(report.presentationDeltaSeconds, dt, 1e-9);
  CHECK(loop.stats().frames == loopFramesPaused + 1);
  CHECK(scheduler.state() == SchedulerState::Playing);
}

}  // namespace

void runTimelineTests() {
  testTransportSeekPauseReset();
  testConfigOverloadAutoplayAndLoopSetters();
  testGameLoopFixedStepsAndPause();
  testDropClampOnLargePresentationJump();
  testAudioUnderrunStallAndBackwardResync();
}

}  // namespace dg::avsync::test
