// PresentationScheduler lifecycle, callback staging and looping tests (r09).
#include "test_harness.h"

#include <cmath>
#include <memory>
#include <string>
#include <vector>

#include "avsync/frame_stage.h"
#include "avsync/presentation_scheduler.h"
#include "host_sources.h"
#include "video_source.h"

namespace dg::avsync::test {
namespace {

// Minimal VideoSource whose open() always fails, used to exercise the
// scheduler's player-open failure path.
class FailingSource final : public dg::video::VideoSource {
 public:
  bool open(const std::string&, std::string* error) override {
    if (error != nullptr) {
      *error = "synthetic source open failure";
    }
    return false;
  }
  void close() override {}
  bool isOpen() const override { return false; }
  const dg::video::VideoInfo& info() const override { return info_; }
  bool readFrame(uint32_t, std::vector<uint8_t>&, std::string*) override {
    return false;
  }
  const char* backendName() const noexcept override { return "failing-test"; }

 private:
  dg::video::VideoInfo info_{};
};

struct StageRecord {
  uint32_t frameIndex = 0;
  double presentationSeconds = -1.0;
  double mediaTimeSeconds = -1.0;
  uint64_t serial = 0;
  bool dataNonnull = false;
  uint32_t width = 0;
  uint32_t height = 0;
};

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

SchedulerConfig wallConfig() {
  SchedulerConfig cfg;
  cfg.useAudioMaster = false;
  cfg.clock.playbackRate = 1.0;
  cfg.video.loopCount = 0;
  cfg.video.playbackRate = 1.0;
  cfg.video.autoplay = false;
  return cfg;
}

void testLifecycleWithAudioPumpAndCallbacks() {
  TempDir temp("lifecycle");
  const uint32_t width = 16;
  const uint32_t height = 16;
  const uint32_t frameCount = 6;
  const std::string clip = temp.file("clip.dgfv");
  CHECK(writeSyntheticDgfv(clip, width, height, 30, 1, frameCount));

  ManualPlatformTimer timer(0.0);
  PresentationScheduler scheduler(audioConfig(), &timer);
  RecordingUploader sink;
  std::vector<StageRecord> stages;
  std::vector<FrameUploadResult> uploads;
  scheduler.setStageCallback([&](const StagedFrame& frame, std::string* error) {
    StageRecord rec;
    rec.frameIndex = frame.frameIndex;
    rec.presentationSeconds = frame.presentationSeconds;
    rec.mediaTimeSeconds = frame.mediaTimeSeconds;
    rec.serial = frame.presentationSerial;
    rec.dataNonnull = frame.data != nullptr;
    rec.width = frame.width;
    rec.height = frame.height;
    stages.push_back(rec);
    (void)error;
    return true;
  });
  scheduler.setUploadCallback([&](const FrameUploadResult& result) {
    uploads.push_back(result);
  });

  CHECK(scheduler.state() == SchedulerState::Paused);
  CHECK(!scheduler.hasVideo());
  CHECK(!scheduler.isRunning());
  CHECK(scheduler.stats().ticks == 0);
  CHECK(scheduler.lastTick().tick == 0);
  CHECK(scheduler.gameLoop() == nullptr);

  // Null source is rejected without side effects.
  dg::video::PlaybackOptions options;
  options.playbackRate = 1.0;
  options.loopCount = 0;
  options.autoplay = false;
  std::string error;
  CHECK(!scheduler.openVideo(nullptr, "null", options, &sink, &error));
  CHECK(!error.empty());
  CHECK(!scheduler.hasVideo());
  CHECK(sink.closedCount == 0);
  CHECK(scheduler.state() == SchedulerState::Paused);

  // Source open failure leaves the scheduler closed and paused.
  error.clear();
  {
    std::unique_ptr<dg::video::VideoSource> badSource =
        std::make_unique<FailingSource>();
    CHECK(badSource != nullptr);
    CHECK(!scheduler.openVideo(std::move(badSource), "failing", options, &sink,
                               &error));
    CHECK_MSG(error.find("video open failed") != std::string::npos, error);
    CHECK_MSG(error.find("synthetic source open failure") != std::string::npos,
              error);
    CHECK(!scheduler.hasVideo());
    CHECK(scheduler.state() == SchedulerState::Paused);
    CHECK(sink.closedCount == 0);
    CHECK(scheduler.stats().framesStaged == 0);
  }

  // Successful open: paused at t=0, bridge onSeek(0) resets clock epoch.
  error.clear();
  std::unique_ptr<dg::video::VideoSource> source =
      dg::video::openHostSource(clip, {}, nullptr);
  CHECK(source != nullptr);
  CHECK(scheduler.openVideo(std::move(source), clip, options, &sink, &error));
  CHECK_MSG(error.empty(), error);
  CHECK(scheduler.hasVideo());
  CHECK(scheduler.state() == SchedulerState::Paused);
  CHECK(!scheduler.isRunning());
  CHECK(scheduler.player().state() == dg::video::PlaybackState::Paused);
  CHECK(scheduler.clock().master() == ClockMaster::Paused);
  CHECK_NEAR(scheduler.clock().presentationTimeSeconds(), 0.0, 0.0);
  CHECK(scheduler.clock().stats().seeks == 1);
  CHECK(scheduler.player().stats().updates == 0);

  // Paused tick uploads the initial frame at presentation time 0 without
  // advancing either clock or player, and runs both callbacks.
  SchedulerTickReport report = scheduler.tick();
  CHECK(report.tick == 1);
  CHECK(!report.running);
  CHECK(report.master == ClockMaster::Paused);
  CHECK_NEAR(report.presentationSeconds, 0.0, 0.0);
  CHECK_NEAR(report.presentationDeltaSeconds, 0.0, 0.0);
  CHECK(report.videoOpen);
  CHECK(report.video.framePresented);
  CHECK(report.video.frameIndex == 0);
  CHECK(report.video.uploadFailed == false);
  CHECK(!report.videoEnded);
  CHECK(!report.pausedByVideoEnd);
  CHECK(!report.hasGameLoop);
  CHECK(report.simTicksRun == 0);
  CHECK(report.simRendered == false);
  CHECK(report.video.clockSource == dg::video::ClockSource::None);
  CHECK(scheduler.stats().ticks == 1);
  CHECK(scheduler.stats().pausedTicks == 1);
  CHECK(scheduler.stats().runningTicks == 0);
  CHECK(scheduler.stats().framesStaged == 1);
  CHECK(scheduler.stats().framesUploaded == 1);
  CHECK(scheduler.stats().uploadFailures == 0);
  CHECK(stages.size() == 1);
  CHECK(uploads.size() == 1);
  CHECK(stages[0].dataNonnull);
  CHECK(stages[0].serial == 1);
  CHECK(stages[0].frameIndex == 0);
  CHECK(stages[0].width == width && stages[0].height == height);
  CHECK_NEAR(stages[0].mediaTimeSeconds, 0.0, 0.0);
  CHECK_NEAR(stages[0].presentationSeconds, 0.0, 0.0);
  CHECK(uploads[0].ok);
  CHECK(!uploads[0].stagingRejected);
  CHECK(uploads[0].error.empty());
  CHECK(uploads[0].frame.data == nullptr);
  CHECK(uploads[0].frame.presentationSerial == 1);
  CHECK(uploads[0].frame.frameIndex == 0);
  CHECK(!uploads[0].audioLocked);
  CHECK(sink.uploadCount == 1);
  CHECK(sink.lastFrameIndex == 0);
  CHECK(sink.pixels.size() == static_cast<size_t>(width) * height * 4);
  if (sink.pixels.size() >= 4) {
    const dg::render::Color c = frameColor(0);
    CHECK(sink.pixels[0] == c.r && sink.pixels[1] == c.g &&
          sink.pixels[2] == c.b && sink.pixels[3] == c.a);
  }

  // A second paused tick has no pending frame -> no upload callback.
  report = scheduler.tick();
  CHECK(report.tick == 2);
  CHECK(!report.video.framePresented);
  CHECK(report.video.frameIndex == 0);
  CHECK(scheduler.stats().framesStaged == 1);
  CHECK(scheduler.stats().pausedTicks == 2);
  CHECK(stages.size() == 1);
  CHECK(uploads.size() == 1);

  scheduler.play();
  CHECK(scheduler.state() == SchedulerState::Playing);
  CHECK(scheduler.isRunning());
  CHECK(scheduler.stats().plays == 1);
  CHECK(scheduler.player().isPlaying());

  const double dt = 1.0 / 60.0;
  bool sawEnd = false;
  for (int i = 1; i <= 12; ++i) {
    timer.advance(dt);
    scheduler.onSamplesRendered(800);  // 800 / 48000 = 1/60 s
    report = scheduler.tick();
    CHECK(report.tick == static_cast<uint64_t>(2 + i));
    CHECK(report.videoOpen);
    CHECK_NEAR(report.presentationSeconds, i * dt, 1e-9);
    CHECK_NEAR(report.presentationDeltaSeconds, dt, 1e-9);
    CHECK_NEAR(report.audioSeconds, i * dt, 1e-9);
    CHECK(report.video.clockSource == dg::video::ClockSource::Audio);
    if (i < 12) {
      CHECK(report.running);
      CHECK(report.master == ClockMaster::AudioSamples);
      CHECK(!report.audioStalled);
      CHECK(!report.underrun);
      CHECK(!report.videoEnded);
      CHECK(!report.pausedByVideoEnd);
      CHECK(scheduler.state() == SchedulerState::Playing);
    } else {
      sawEnd = true;
      CHECK(report.video.ended);
      CHECK(report.videoEnded);
      CHECK(report.pausedByVideoEnd);
      CHECK(!report.running);
      CHECK(report.master == ClockMaster::Paused);
      CHECK(scheduler.state() == SchedulerState::Ended);
      CHECK(!scheduler.isRunning());
      CHECK(!scheduler.player().isPlaying());
      CHECK(scheduler.player().state() == dg::video::PlaybackState::Ended);
    }
  }
  CHECK(sawEnd);
  CHECK(scheduler.stats().runningTicks == 12);
  CHECK(scheduler.stats().videoEnds == 1);
  CHECK(scheduler.stats().videoLoops == 0);
  CHECK(scheduler.stats().seeks == 0);
  CHECK(scheduler.stats().framesStaged == 6);
  CHECK(scheduler.stats().framesUploaded == 6);
  CHECK(scheduler.stats().uploadFailures == 0);
  CHECK(scheduler.player().stats().framesPresented == 6);
  CHECK(scheduler.player().stats().uploadFailures == 0);
  CHECK(scheduler.player().stats().audioDrivenUpdates == 12);
  CHECK(scheduler.player().stats().wallDrivenUpdates == 0);
  CHECK(scheduler.player().stats().audioFallbackUpdates == 0);
  CHECK(scheduler.player().stats().audioStallFallbacks == 0);
  CHECK(scheduler.player().stats().maxAudioDriftSeconds < 5e-4);
  CHECK(sink.uploadCount == 6);
  CHECK(stages.size() == 6);
  CHECK(uploads.size() == 6);
  for (uint32_t i = 0; i < 6; ++i) {
    CHECK(stages[i].frameIndex == i);
    CHECK(stages[i].serial == i + 1);
    CHECK(stages[i].dataNonnull);
    CHECK(uploads[i].ok);
    CHECK(!uploads[i].stagingRejected);
    CHECK(uploads[i].frame.data == nullptr);
    CHECK(uploads[i].frame.frameIndex == i);
    CHECK(uploads[i].frame.presentationSerial == i + 1);
    CHECK_NEAR(uploads[i].frame.presentationSeconds,
               stages[i].presentationSeconds, 1e-12);
    CHECK(uploads[i].audioLocked == (i > 0));
  }
  CHECK(sink.frameIndices.size() == 6);
  for (uint32_t i = 0; i < 6 && i < sink.frameIndices.size(); ++i) {
    CHECK(sink.frameIndices[i] == i);
  }
  {
    const dg::render::Color c = frameColor(5);
    CHECK(sink.pixels.size() >= 4);
    if (sink.pixels.size() >= 4) {
      CHECK(sink.pixels[0] == c.r && sink.pixels[1] == c.g &&
            sink.pixels[2] == c.b && sink.pixels[3] == c.a);
    }
  }

  // Post-end ticks are paused, report videoEnded but do not recount the end
  // transition and do not advance presentation time.
  timer.advance(0.05);
  report = scheduler.tick();
  CHECK(!report.running);
  CHECK(report.master == ClockMaster::Paused);
  CHECK(report.videoEnded);
  CHECK(!report.pausedByVideoEnd);
  CHECK(scheduler.state() == SchedulerState::Ended);
  CHECK_NEAR(report.presentationSeconds, 0.2, 1e-9);
  CHECK_NEAR(report.presentationDeltaSeconds, 0.0, 0.0);
  CHECK(scheduler.stats().videoEnds == 1);
  CHECK(scheduler.stats().pausedTicks == 3);
  CHECK(scheduler.stats().framesStaged == 6);

  // Replay from Ended: player restarts at t=0 with a fresh loop allowance and
  // notifies the clock via onSeek(0); staged serials keep counting.
  scheduler.play();
  CHECK(scheduler.state() == SchedulerState::Playing);
  CHECK(scheduler.isRunning());
  CHECK(scheduler.stats().plays == 2);
  CHECK(scheduler.player().state() == dg::video::PlaybackState::Playing);
  CHECK_NEAR(scheduler.player().positionSeconds(), 0.0, 0.0);
  CHECK_NEAR(scheduler.clock().presentationTimeSeconds(), 0.0, 0.0);
  timer.advance(dt);
  scheduler.onSamplesRendered(800);
  report = scheduler.tick();
  CHECK(report.running);
  CHECK(report.master == ClockMaster::AudioSamples);
  CHECK(scheduler.state() == SchedulerState::Playing);
  CHECK(report.video.framePresented);
  CHECK(report.video.frameIndex == 0);
  CHECK(scheduler.stats().framesStaged == 7);
  CHECK(scheduler.stats().framesUploaded == 7);
  CHECK(stages.size() == 7);
  CHECK(stages.back().serial == 7);
  CHECK(stages.back().frameIndex == 0);
  CHECK(uploads.back().audioLocked);
  CHECK(sink.uploadCount == 7);

  // Closing while playing keeps the running master clock alive (audio-only),
  // notifies the sink once, and later ticks report no video.
  scheduler.closeVideo();
  CHECK(!scheduler.hasVideo());
  CHECK(sink.closedCount == 1);
  CHECK(scheduler.state() == SchedulerState::Playing);
  CHECK(scheduler.isRunning());
  timer.advance(dt);
  report = scheduler.tick();
  CHECK(report.running);
  CHECK(!report.videoOpen);
  CHECK(!report.videoEnded);
  CHECK(report.master == ClockMaster::AudioSamples);
  CHECK_NEAR(report.presentationDeltaSeconds, dt, 1e-9);
  scheduler.pause();
  CHECK(scheduler.state() == SchedulerState::Paused);
  CHECK(!scheduler.isRunning());
  CHECK(scheduler.stats().pauses == 1);

  // Reopening with a bogus option closes the previous video (notifying its
  // sink) and fails cleanly: the new sink is never told it was closed.
  {
    RecordingUploader sinkA;
    RecordingUploader sinkB;
    std::unique_ptr<dg::video::VideoSource> src1 =
        dg::video::openHostSource(clip, {}, nullptr);
    CHECK(src1 != nullptr);
    CHECK(scheduler.openVideo(std::move(src1), clip, options, &sinkA, &error));
    CHECK(scheduler.hasVideo());
    std::unique_ptr<dg::video::VideoSource> src2 =
        dg::video::openHostSource(clip, {}, nullptr);
    dg::video::PlaybackOptions badOptions = options;
    badOptions.playbackRate = 0.0;
    error.clear();
    CHECK(!scheduler.openVideo(std::move(src2), clip, badOptions, &sinkB,
                               &error));
    CHECK_MSG(error.find("playbackRate") != std::string::npos, error);
    CHECK(sinkA.closedCount == 1);
    CHECK(sinkB.closedCount == 0);
    CHECK(!scheduler.hasVideo());
    CHECK(scheduler.state() == SchedulerState::Paused);
    CHECK(!scheduler.isRunning());
    CHECK_NEAR(scheduler.clock().presentationTimeSeconds(), 0.0, 0.0);
    report = scheduler.tick();
    CHECK(!report.videoOpen);
  }

  // Report includes scheduler, clock and video sections when open.
  CHECK(scheduler.makeReport().find("PresentationScheduler report") == 0);
}

void testLoopingStagingRejectAndSinkFailure() {
  TempDir temp("loop_retry");
  const std::string clip = temp.file("loop.dgfv");
  CHECK(writeSyntheticDgfv(clip, 8, 8, 10, 1, 4));  // 0.4 s at 10 fps

  dg::video::PlaybackOptions options;
  options.loopCount = 0;
  options.playbackRate = 1.0;
  options.autoplay = false;

  // --- Looping through the scheduler with audio pumping ---
  {
    ManualPlatformTimer timer(0.0);
    PresentationScheduler scheduler(audioConfig(), &timer);
    RecordingUploader sink;
    std::vector<uint32_t> stagedIndices;
    scheduler.setStageCallback([&](const StagedFrame& frame, std::string*) {
      stagedIndices.push_back(frame.frameIndex);
      return true;
    });
    std::unique_ptr<dg::video::VideoSource> source =
        dg::video::openHostSource(clip, {}, nullptr);
    std::string error;
    CHECK(scheduler.openVideo(std::move(source), clip, options, &sink, &error));
    scheduler.setLooping(true);
    CHECK(scheduler.player().options().loopCount == -1);
    scheduler.play();
    CHECK(scheduler.state() == SchedulerState::Playing);

    uint64_t loopEvents = 0;
    for (int i = 1; i <= 25; ++i) {
      timer.advance(1.0 / 30.0);
      scheduler.onSamplesRendered(1600);  // 1600 / 48000 = 1/30 s
      const SchedulerTickReport report = scheduler.tick();
      CHECK(report.running);
      CHECK(report.master == ClockMaster::AudioSamples);
      CHECK(report.video.clockSource == dg::video::ClockSource::Audio);
      CHECK(!report.videoEnded);
      if (report.video.looped) {
        ++loopEvents;
        CHECK(report.video.loopsCrossed >= 1);
        CHECK(report.video.clockSource == dg::video::ClockSource::Audio);
      }
    }
    CHECK(scheduler.state() == SchedulerState::Playing);
    CHECK(scheduler.player().state() == dg::video::PlaybackState::Playing);
    CHECK(loopEvents == 2);
    CHECK(scheduler.stats().videoLoops == 2);
    CHECK(scheduler.stats().videoEnds == 0);
    CHECK(scheduler.player().stats().loops == 2);
    CHECK(scheduler.player().stats().framesPresented ==
          scheduler.stats().framesUploaded);
    CHECK(scheduler.stats().framesUploaded == stagedIndices.size());
    CHECK(stagedIndices.size() >= 9);
    // First lap is frames 0,1,2,3; second lap starts over at frame 0.
    CHECK(stagedIndices[0] == 0);
    CHECK(stagedIndices[1] == 1);
    CHECK(stagedIndices[2] == 2);
    CHECK(stagedIndices[3] == 3);
    CHECK(stagedIndices[4] == 0);
    CHECK(stagedIndices[5] == 1);
    CHECK(stagedIndices[8] == 0);
    // 25 ticks * 1/30 s = 0.8333 s -> 2.08 laps, so frame 0 of lap 2.
    CHECK(stagedIndices.back() == 0);
    CHECK(sink.uploadCount == stagedIndices.size());
    CHECK(sink.frameIndices == stagedIndices);
    scheduler.closeVideo();
    CHECK(sink.closedCount == 1);
    CHECK(scheduler.state() == SchedulerState::Playing);

    scheduler.pause();
    CHECK(scheduler.state() == SchedulerState::Paused);
    CHECK(!scheduler.isRunning());
  }

  // --- Staging rejection, sink failure and callback-only (null sink) ---
  {
    ManualPlatformTimer timer(0.0);
    PresentationScheduler scheduler(wallConfig(), &timer);
    RecordingUploader sink;
    sink.failNext = 1;  // first real sink attempt fails
    int stageAttempts = 0;
    int rejectFrame0Once = 1;
    std::vector<FrameUploadResult> uploads;
    scheduler.setStageCallback([&](const StagedFrame& frame, std::string* error) {
      ++stageAttempts;
      if (frame.frameIndex == 0 && rejectFrame0Once > 0) {
        --rejectFrame0Once;
        if (error != nullptr) {
          *error = "gate rejected frame 0";
        }
        return false;
      }
      return true;
    });
    scheduler.setUploadCallback([&](const FrameUploadResult& result) {
      uploads.push_back(result);
    });

    std::unique_ptr<dg::video::VideoSource> source =
        dg::video::openHostSource(clip, {}, nullptr);
    std::string error;
    CHECK(scheduler.openVideo(std::move(source), clip, options, &sink, &error));
    CHECK(!scheduler.isRunning());

    // Tick 1 (paused): staging gate rejects frame 0.
    SchedulerTickReport report = scheduler.tick();
    CHECK(report.videoOpen);
    CHECK(!report.video.framePresented);
    CHECK(report.video.uploadFailed);
    // No frame is displayed yet; d11 reports the displayed frame (none) when
    // the first upload fails.
    CHECK(report.video.frameIndex == dg::video::VideoPlayer::kInvalidFrame);
    CHECK(stageAttempts == 1);
    CHECK(sink.attempts == 0);
    CHECK(sink.uploadCount == 0);
    CHECK(scheduler.player().stats().uploadFailures == 1);
    CHECK(scheduler.stats().framesStaged == 1);
    CHECK(scheduler.stats().framesUploaded == 0);
    CHECK(scheduler.stats().uploadFailures == 1);
    CHECK(scheduler.stats().stagingRejected == 1);
    CHECK(uploads.size() == 1);
    CHECK(!uploads[0].ok);
    CHECK(uploads[0].stagingRejected);
    CHECK_MSG(uploads[0].error.find("gate rejected") != std::string::npos,
              uploads[0].error);
    CHECK(uploads[0].frame.data == nullptr);
    CHECK(uploads[0].frame.frameIndex == 0);
    CHECK(uploads[0].frame.presentationSerial == 1);

    // Tick 2 (paused): player retries frame 0, staging accepts, sink fails.
    report = scheduler.tick();
    CHECK(!report.video.framePresented);
    CHECK(report.video.uploadFailed);
    CHECK(stageAttempts == 2);
    CHECK(sink.attempts == 1);
    CHECK(sink.uploadCount == 0);
    CHECK(scheduler.player().stats().uploadFailures == 2);
    CHECK(scheduler.stats().framesStaged == 2);
    CHECK(scheduler.stats().framesUploaded == 0);
    CHECK(scheduler.stats().uploadFailures == 2);
    CHECK(scheduler.stats().stagingRejected == 1);
    CHECK(uploads.size() == 2);
    CHECK(!uploads[1].ok);
    CHECK(!uploads[1].stagingRejected);
    CHECK_MSG(uploads[1].error.find("injected sink failure") !=
                  std::string::npos,
              uploads[1].error);
    CHECK(uploads[1].frame.presentationSerial == 2);
    CHECK(scheduler.player().lastError().find("injected sink failure") !=
          std::string::npos);

    // Tick 3 (paused): retry succeeds.
    report = scheduler.tick();
    CHECK(report.video.framePresented);
    CHECK(!report.video.uploadFailed);
    CHECK(report.video.frameIndex == 0);
    CHECK(stageAttempts == 3);
    CHECK(sink.attempts == 2);
    CHECK(sink.uploadCount == 1);
    CHECK(scheduler.stats().framesStaged == 3);
    CHECK(scheduler.stats().framesUploaded == 1);
    CHECK(scheduler.stats().uploadFailures == 2);
    CHECK(scheduler.stats().stagingRejected == 1);
    CHECK(uploads.size() == 3);
    CHECK(uploads[2].ok);
    CHECK(!uploads[2].stagingRejected);
    CHECK(uploads[2].error.empty());
    CHECK(uploads[2].frame.presentationSerial == 3);
    CHECK(uploads[2].frame.data == nullptr);

    // Tick 4: nothing pending -> no callbacks.
    report = scheduler.tick();
    CHECK(!report.video.framePresented);
    CHECK(stageAttempts == 3);
    CHECK(uploads.size() == 3);

    // Paused seek to frame 2 uploads the new frame on the next paused tick.
    CHECK(scheduler.seek(0.2));
    CHECK(scheduler.state() == SchedulerState::Paused);
    CHECK(scheduler.stats().seeks == 1);
    report = scheduler.tick();
    CHECK(report.videoOpen);
    CHECK(report.video.framePresented);
    CHECK(report.video.frameIndex == 2);
    CHECK_NEAR(report.video.mediaTimeSeconds, 0.2, 1e-9);
    CHECK(stageAttempts == 4);
    CHECK(sink.uploadCount == 2);
    CHECK(sink.lastFrameIndex == 2);
    CHECK(uploads.size() == 4);
    CHECK(uploads[3].ok);
    CHECK(uploads[3].frame.frameIndex == 2);
    CHECK(uploads[3].frame.presentationSerial == 4);

    // Callback-only consumer: null sink is treated as successful upload.
    ManualPlatformTimer timer2(0.0);
    PresentationScheduler callbacksOnly(wallConfig(), &timer2);
    int cbStages = 0;
    int cbUploads = 0;
    bool cbOk = false;
    callbacksOnly.setStageCallback([&](const StagedFrame&, std::string*) {
      ++cbStages;
      return true;
    });
    callbacksOnly.setUploadCallback([&](const FrameUploadResult& result) {
      ++cbUploads;
      cbOk = result.ok;
      CHECK(result.frame.data == nullptr);
    });
    std::unique_ptr<dg::video::VideoSource> source2 =
        dg::video::openHostSource(clip, {}, nullptr);
    CHECK(callbacksOnly.openVideo(std::move(source2), clip, options, nullptr,
                                  &error));
    report = callbacksOnly.tick();
    CHECK(report.video.framePresented);
    CHECK(report.video.frameIndex == 0);
    CHECK(!report.video.uploadFailed);
    CHECK(cbStages == 1);
    CHECK(cbUploads == 1);
    CHECK(cbOk);
    CHECK(callbacksOnly.stats().framesUploaded == 1);
    CHECK(callbacksOnly.stats().framesStaged == 1);
    CHECK(callbacksOnly.stats().uploadFailures == 0);
  }
}

}  // namespace

void runSchedulerTests() {
  testLifecycleWithAudioPumpAndCallbacks();
  testLoopingStagingRejectAndSinkFailure();
}

}  // namespace dg::avsync::test
