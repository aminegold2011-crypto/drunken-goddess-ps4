// Host tests for PS4 video timing helpers, 60 Hz frame pacing and the
// sceAudioOut master-clock math (c09 sections 5.4/8).
#include <cmath>
#include <cstdint>
#include <limits>
#include <string>
#include <vector>

#include "ps4_audio_clock.h"
#include "ps4_frame_pacer.h"
#include "ps4_video_test_support.h"
#include "ps4_timing.h"

namespace {
using namespace dg::video;
using namespace dg::video::test;
}  // namespace

void testPs4Timing() {
  const RationalFps ntsc{24000, 1001};
  CHECK(ntsc.valid());
  CHECK_NEAR(rationalFpsToDouble(ntsc), 23.976023976023978, 1e-12);
  CHECK_NEAR(secondsPerFrame(ntsc), 1001.0 / 24000.0, 1e-12);
  CHECK(!(RationalFps{0, 1}.valid()));
  CHECK(!(RationalFps{1, 0}.valid()));
  CHECK(rationalFpsToDouble(RationalFps{0, 1}) == 0.0);
  CHECK(secondsPerFrame(RationalFps{1, 0}) == 0.0);
  CHECK_NEAR(rationalFpsToDouble(RationalFps{30, 1}), 30.0, 1e-12);

  CHECK(frameIndexForTime(0.0, 24.0, 10) == 0u);
  CHECK(frameIndexForTime(1.0 / 24.0, 24.0, 10) == 1u);
  CHECK(frameIndexForTime(1.0 / 24.0 - 1e-4, 24.0, 10) == 0u);
  CHECK(frameIndexForTime(0.5, 24.0, 10) == 9u);  // 12 clamps to 9
  CHECK(frameIndexForTime(-1.0, 24.0, 10) == 0u);
  CHECK(frameIndexForTime(std::numeric_limits<double>::quiet_NaN(), 24.0,
                          10) == 0u);
  CHECK(frameIndexForTime(0.5, 0.0, 10) == 0u);
  CHECK(frameIndexForTime(0.5, 24.0, 0) == 0u);
  CHECK_NEAR(frameTimestampSeconds(5, 24.0), 5.0 / 24.0, 1e-12);
  CHECK(frameTimestampSeconds(5, 0.0) == 0.0);

  CHECK_NEAR(streamTimestampToSeconds(90000, 1, 90000), 1.0, 1e-12);
  CHECK_NEAR(streamTimestampToSeconds(1001, 1, 24000), 1001.0 / 24000.0,
             1e-12);
  CHECK(streamTimestampToSeconds(100, 1, 0) == 0.0);
  CHECK(secondsToStreamTimestamp(1.0, 1, 90000) == 90000);
  CHECK(secondsToStreamTimestamp(0.5, 1, 1000) == 500);
  CHECK(secondsToStreamTimestamp(-1.0, 1, 1000) == -1000);
  CHECK(secondsToStreamTimestamp(1.0, 0, 1000) == 0);
  CHECK(secondsToStreamTimestamp(std::numeric_limits<double>::quiet_NaN(), 1,
                                 1000) == 0);

  const int32_t tbNum = 1;
  const int32_t tbDen = 24000;
  const double fps = 24000.0 / 1001.0;
  CHECK(frameIndexFromStreamPts(5000, 5000, tbNum, tbDen, fps, 100) == 0u);
  CHECK(frameIndexFromStreamPts(6001, 5000, tbNum, tbDen, fps, 100) == 1u);
  CHECK(frameIndexFromStreamPts(7002, 5000, tbNum, tbDen, fps, 100) == 2u);
  CHECK(frameIndexFromStreamPts(4999, 5000, tbNum, tbDen, fps, 100) == 0u);
  CHECK(frameIndexFromStreamPts(5000 + 1001 * 500, 5000, tbNum, tbDen, fps,
                                100) == 99u);
  CHECK(frameIndexFromStreamPts(5000, 5000, tbNum, tbDen, 0.0, 100) == 0u);

  FramePtsSchedule schedule;
  CHECK(!schedule.valid());
  schedule.reset(24.0, 120);
  CHECK(schedule.valid());
  CHECK_NEAR(schedule.frameTime(24), 1.0, 1e-12);
  CHECK(schedule.frameForTime(1.0) == 24u);
  uint32_t mapped = 999;
  CHECK(schedule.acceptPts(0.0, &mapped));
  CHECK(mapped == 0u);
  CHECK(schedule.acceptPts(1.0 / 24.0, &mapped));
  CHECK(mapped == 1u);
  CHECK(schedule.acceptPts(2.0 / 24.0, &mapped));
  CHECK(mapped == 2u);
  // Regression beyond the quarter-frame tolerance is rejected.
  CHECK(!schedule.acceptPts(0.0, &mapped));
  CHECK(mapped == 2u);
  // Small jitter within tolerance is accepted.
  CHECK(schedule.acceptPts(2.0 / 24.0 + 0.002, &mapped));
  CHECK(mapped == 2u);
  CHECK(!schedule.acceptPts(std::numeric_limits<double>::quiet_NaN(), &mapped));
  schedule.reset(0.0, 10);
  CHECK(!schedule.acceptPts(0.0, &mapped));
  schedule.reset(24.0, 0);
  CHECK(!schedule.acceptPts(0.0, &mapped));
  CHECK(schedule.frameForTime(0.0) == 0u);
}

void testPs4FramePacer30Fps() {
  Ps4FramePacerConfig config;
  config.fps = 30.0;
  config.frameCount = 30;
  Ps4FramePacer pacer(config);
  CHECK(pacer.configured());
  CHECK_NEAR(pacer.durationSeconds(), 1.0, 1e-12);

  int newFrames = 0;
  int repeated = 0;
  for (int tick = 0; tick < 60; ++tick) {
    const double t = static_cast<double>(tick) / 60.0;
    const Ps4FrameStep step = pacer.advance(t);
    CHECK(!step.ended);
    CHECK(!step.ended && step.droppedFrames == 0);
    if (step.newFrame) {
      CHECK(!step.repeated);
      CHECK(step.frameIndex == static_cast<uint32_t>(newFrames));
      ++newFrames;
    } else {
      CHECK(step.repeated);
      CHECK(newFrames > 0);
      CHECK(step.frameIndex == static_cast<uint32_t>(newFrames - 1));
      ++repeated;
    }
    // 30 fps on 60 Hz: every frame occupies exactly two vblanks.
    CHECK(newFrames == (tick / 2) + 1);
  }
  CHECK(newFrames == 30);
  CHECK(repeated == 30);
  CHECK(pacer.stats().ticks == 60);
  CHECK(pacer.stats().framesPresented == 30);
  CHECK(pacer.stats().repeatedTicks == 30);
  CHECK(pacer.stats().droppedFrames == 0);
  CHECK(pacer.stats().latePresentations == 0);
  CHECK(!pacer.ended());
  CHECK(pacer.nextFrame() == 30u);

  // End of stream: last frame is held and ended ticks accumulate.
  Ps4FrameStep endStep = pacer.advance(1.0);
  CHECK(endStep.ended);
  CHECK(endStep.repeated);
  CHECK(endStep.newFrame == false);
  CHECK(endStep.frameIndex == 29u);
  const Ps4FrameStep held = pacer.advance(1.5);
  CHECK(held.ended);
  CHECK(held.repeated);
  CHECK(held.frameIndex == 29u);
  CHECK(pacer.ended());
  CHECK(pacer.stats().endedTicks == 2);
}

void testPs4FramePacer24FpsCadence() {
  Ps4FramePacerConfig config;
  config.fps = 24.0;
  config.frameCount = 24;
  Ps4FramePacer pacer(config);
  CHECK_NEAR(pacer.durationSeconds(), 1.0, 1e-12);

  int newFrames = 0;
  int repeated = 0;
  std::vector<uint32_t> presented;
  for (int tick = 0; tick < 60; ++tick) {
    const double t = static_cast<double>(tick) / 60.0;
    const Ps4FrameStep step = pacer.advance(t);
    CHECK(!step.ended);
    CHECK(step.droppedFrames == 0);
    if (step.newFrame) {
      CHECK(!step.repeated);
      CHECK(step.frameIndex == static_cast<uint32_t>(newFrames));
      presented.push_back(step.frameIndex);
      ++newFrames;
    } else {
      CHECK(step.repeated);
      ++repeated;
    }
  }
  // 24 fps on 60 Hz uses a 2/3-vblank cadence: 24 new + 36 repeats = 60.
  CHECK(newFrames == 24);
  CHECK(repeated == 36);
  CHECK(presented.size() == 24u);
  for (uint32_t i = 0; i < presented.size(); ++i) {
    CHECK(presented[i] == i);
  }
  CHECK(pacer.stats().framesPresented == 24);
  CHECK(pacer.stats().repeatedTicks == 36);
  CHECK(pacer.stats().droppedFrames == 0);
  CHECK(pacer.stats().latePresentations == 0);
}

void testPs4FramePacerDropsAndLate() {
  Ps4FramePacerConfig config;
  config.fps = 30.0;
  config.frameCount = 30;
  Ps4FramePacer pacer(config);

  Ps4FrameStep step = pacer.advance(0.0);
  CHECK(step.newFrame && step.frameIndex == 0u);

  // Behind by one frame: present the next frame late without dropping.
  step = pacer.advance(2.0 / 30.0);
  CHECK(step.newFrame && !step.repeated);
  CHECK(step.frameIndex == 1u);
  CHECK(step.droppedFrames == 0);
  CHECK(pacer.stats().latePresentations == 1);
  CHECK(pacer.stats().droppedFrames == 0);

  // Clock jumps far ahead: drop older due frames and present newest due frame.
  Ps4FramePacer dropper(config);
  step = dropper.advance(0.0);
  CHECK(step.newFrame && step.frameIndex == 0u);
  step = dropper.advance(6.0 / 30.0);  // target 6, next 1 -> 5 skipped
  CHECK(step.newFrame && !step.repeated);
  CHECK(step.frameIndex == 6u);
  CHECK(step.droppedFrames == 5u);
  CHECK(dropper.stats().droppedFrames == 5);
  CHECK(dropper.stats().framesPresented == 2);
  CHECK(dropper.stats().latePresentations == 0);
  // Same clock time repeats the presented frame.
  step = dropper.advance(6.0 / 30.0);
  CHECK(step.repeated && !step.newFrame);
  CHECK(step.frameIndex == 6u);

  // Jump straight to the end before all frames were shown: last frame is
  // presented once with the skipped frames accounted as drops.
  Ps4FramePacerConfig shortConfig;
  shortConfig.fps = 10.0;
  shortConfig.frameCount = 10;
  Ps4FramePacer shortPacer(shortConfig);
  step = shortPacer.advance(0.0);
  CHECK(step.newFrame && step.frameIndex == 0u);
  step = shortPacer.advance(1.0);
  CHECK(step.newFrame);
  CHECK(step.ended);
  CHECK(step.frameIndex == 9u);
  CHECK(step.droppedFrames == 8u);
  CHECK(shortPacer.stats().droppedFrames == 8);
  CHECK(shortPacer.ended());
  step = shortPacer.advance(2.0);
  CHECK(step.ended && step.repeated && !step.newFrame);
  CHECK(step.frameIndex == 9u);
}

void testPs4FramePacerSeekPauseAndConfig() {
  Ps4FramePacerConfig config;
  config.fps = 30.0;
  config.frameCount = 30;
  Ps4FramePacer pacer(config);

  pacer.onSeek(0.5);
  CHECK(pacer.stats().seeks == 1);
  CHECK(pacer.nextFrame() == 15u);
  Ps4FrameStep step = pacer.advance(0.5);
  CHECK(step.newFrame && !step.repeated);
  CHECK(step.frameIndex == 15u);
  CHECK(step.droppedFrames == 0);  // seek itself is never a drop
  CHECK(pacer.stats().framesPresented == 1);
  CHECK(pacer.stats().droppedFrames == 0);

  // Paused clock repeats the current frame with no drops/new frames.
  for (int i = 0; i < 5; ++i) {
    step = pacer.advance(0.5);
    CHECK(step.repeated && !step.newFrame);
    CHECK(step.frameIndex == 15u);
    CHECK(step.droppedFrames == 0);
  }
  CHECK(pacer.stats().repeatedTicks == 5);

  // Negative seek clamps to 0; beyond-duration seek clamps to the last frame.
  pacer.onSeek(-3.0);
  CHECK(pacer.nextFrame() == 0u);
  step = pacer.advance(0.0);
  CHECK(step.newFrame && step.frameIndex == 0u);
  pacer.onSeek(99.0);
  CHECK(pacer.nextFrame() == 29u);
  step = pacer.advance(1.0);
  CHECK(step.ended && step.newFrame);
  CHECK(step.frameIndex == 29u);
  CHECK(step.droppedFrames == 0);

  // Invalid seeks are ignored.
  const uint64_t seeksBefore = pacer.stats().seeks;
  pacer.onSeek(std::numeric_limits<double>::quiet_NaN());
  CHECK(pacer.stats().seeks == seeksBefore);

  // Invalid configuration is rejected and leaves pacer unconfigured.
  Ps4FramePacerConfig bad;
  bad.fps = 0.0;
  bad.frameCount = 10;
  Ps4FramePacer invalid;
  CHECK(!invalid.configure(bad));
  CHECK(!invalid.configured());
  CHECK(invalid.durationSeconds() == 0.0);
  step = invalid.advance(0.0);
  CHECK(!step.newFrame && !step.repeated && !step.ended);
  bad.fps = std::numeric_limits<double>::quiet_NaN();
  bad.frameCount = 10;
  CHECK(!invalid.configure(bad));
  bad.fps = 30.0;
  bad.frameCount = 0;
  CHECK(!invalid.configure(bad));
  CHECK(invalid.configure((Ps4FramePacerConfig{30.0, 10, 1})));
  CHECK(invalid.configured());
  invalid.reset();
  CHECK(invalid.stats().ticks == 0);
  CHECK(invalid.nextFrame() == 0u);
}

void testPs4AudioClockConfigAndBasics() {
  Ps4AudioOutClockConfig config;
  Ps4AudioOutClock clock(config);
  CHECK(clock.config().sampleRate == 48000u);
  CHECK(clock.config().nominalGrainFrames == 256u);
  CHECK(clock.config().maxDebtFrames == 24000u);
  CHECK(clock.config().repayFramesPerGrain == 16u);
  CHECK(!clock.available());
  CHECK(!clock.isPlaying());
  CHECK(clock.mediaTimeSeconds() == 0.0);
  CHECK(clock.hardwareFrames() == 0u);
  CHECK(clock.debtFrames() == 0u);

  std::string error;
  Ps4AudioOutClockConfig bad = config;
  bad.sampleRate = 4000;
  CHECK(!clock.configure(bad, &error));
  CHECK(error.find("sampleRate") != std::string::npos);
  bad = config;
  bad.sampleRate = 192001;
  CHECK(!clock.configure(bad, &error));
  bad = config;
  bad.nominalGrainFrames = 0;
  CHECK(!clock.configure(bad, &error));
  CHECK(error.find("nominalGrainFrames") != std::string::npos);
  bad = config;
  bad.nominalGrainFrames = 48001;
  CHECK(!clock.configure(bad, &error));
  bad = config;
  bad.repayFramesPerGrain = 257;
  CHECK(!clock.configure(bad, &error));
  CHECK(error.find("repayFramesPerGrain") != std::string::npos);
  bad = config;
  bad.maxDebtFrames = 480001;
  CHECK(!clock.configure(bad, &error));
  CHECK(error.find("maxDebtFrames") != std::string::npos);
  bad = config;
  bad.avSyncOffsetMs = std::numeric_limits<double>::quiet_NaN();
  CHECK(!clock.configure(bad, &error));
  CHECK(error.find("avSyncOffsetMs") != std::string::npos);
  // Failed configure kept the original configuration.
  CHECK(clock.config().sampleRate == 48000u);
  CHECK(clock.config().nominalGrainFrames == 256u);

  // Not available before anchoring: submitGrain is ignored as paused.
  clock.setPlaying(true);
  CHECK(clock.submitGrain(256, 256) == 0u);
  CHECK(clock.hardwareFrames() == 0u);
  CHECK(clock.stats().pausedGrains == 1);
  CHECK(!clock.available());

  CHECK(!clock.anchor(std::numeric_limits<double>::quiet_NaN()));
  CHECK(!clock.available());
  CHECK(clock.anchor(1.5));
  CHECK(clock.available());
  CHECK(clock.isAnchored());
  CHECK(clock.unavailableReason().empty());
  CHECK(clock.stats().anchors == 1);
  // playing_ was set before anchoring; once anchored+available it is playing.
  CHECK(clock.isPlaying());
  CHECK_NEAR(clock.mediaTimeSeconds(), 1.5, 1e-12);

  clock.setPlaying(true);
  CHECK(clock.isPlaying());
  for (int i = 0; i < 10; ++i) {
    CHECK(clock.submitGrain(256, 256) == 0u);
  }
  CHECK(clock.hardwareFrames() == 2560u);
  CHECK(clock.stats().grainsSubmitted == 10u);
  CHECK(clock.stats().contentFrames == 2560u);
  CHECK(clock.stats().contentGrains == 10u);
  CHECK(clock.stats().silenceFrames == 0u);
  CHECK(clock.stats().underrunGrains == 0u);
  CHECK_NEAR(clock.mediaTimeSeconds(), 1.5 + 2560.0 / 48000.0, 1e-12);

  // Pause freezes the device timeline.
  clock.setPlaying(false);
  const double beforePause = clock.mediaTimeSeconds();
  CHECK(clock.submitGrain(256, 256) == 0u);
  CHECK(clock.hardwareFrames() == 2560u);
  CHECK(clock.mediaTimeSeconds() == beforePause);
  CHECK(clock.stats().pausedGrains == 2u);

  // Manual A/V trim and seek re-anchor.
  clock.setAvSyncOffsetMs(25.0);
  CHECK_NEAR(clock.mediaTimeSeconds(), beforePause + 0.025, 1e-12);
  clock.setAvSyncOffsetMs(std::numeric_limits<double>::quiet_NaN());
  CHECK(clock.avSyncOffsetMs() == 25.0);
  clock.onSeek(12.0);
  CHECK(clock.stats().seeks == 1u);
  CHECK(clock.hardwareFrames() == 0u);
  CHECK(clock.debtFrames() == 0u);
  CHECK_NEAR(clock.mediaTimeSeconds(), 12.025, 1e-12);
  const uint64_t seeksBefore = clock.stats().seeks;
  clock.onSeek(std::numeric_limits<double>::quiet_NaN());
  CHECK(clock.stats().seeks == seeksBefore);

  // markUnavailable freezes/forbids output until re-anchored.
  clock.markUnavailable("movie 51 has no audio track");
  CHECK(!clock.available());
  CHECK(!clock.isPlaying());
  CHECK(clock.unavailableReason().find("movie 51") != std::string::npos);
  CHECK(clock.submitGrain(256, 256) == 0u);
  CHECK(clock.anchor(3.0));
  CHECK(clock.available());
  CHECK(clock.unavailableReason().empty());
  clock.resetStats();
  CHECK(clock.stats().grainsSubmitted == 0u);
  CHECK(clock.stats().anchors == 0u);
}

void testPs4AudioClockUnderrunRepayment() {
  Ps4AudioOutClockConfig config;
  Ps4AudioOutClock clock(config);
  CHECK(clock.anchor(0.0));
  clock.setPlaying(true);

  // Underrun: 100 content frames + 156 frames of silence padding.
  CHECK(clock.submitGrain(256, 100) == 0u);
  CHECK(clock.debtFrames() == 156u);
  CHECK(clock.hardwareFrames() == 256u);
  CHECK(clock.stats().underrunGrains == 1u);
  CHECK(clock.stats().silenceFrames == 156u);
  CHECK(clock.stats().contentFrames == 100u);
  CHECK(clock.stats().maxDebtFramesObserved == 156u);
  CHECK(clock.stats().droppedDebtFrames == 0u);
  CHECK_NEAR(clock.mediaTimeSeconds(), 256.0 / 48000.0, 1e-12);

  // Full-content grains repay 16 frames each (6.25% of a 256-frame grain)
  // until the 156-frame debt is gone: 9 * 16 + 12.
  uint32_t repaidTotal = 0;
  for (int i = 0; i < 12; ++i) {
    const uint32_t repaid = clock.submitGrain(256, 256);
    CHECK(repaid <= 16u);
    if (i < 9) {
      CHECK(repaid == 16u);
    } else if (i == 9) {
      CHECK(repaid == 12u);
    } else {
      CHECK(repaid == 0u);
    }
    repaidTotal += repaid;
  }
  CHECK(repaidTotal == 156u);
  CHECK(clock.debtFrames() == 0u);
  CHECK(clock.stats().repaidFrames == 156u);
  CHECK(clock.stats().repaymentGrains == 10u);
  CHECK(clock.stats().contentGrains == 12u);
  CHECK(clock.hardwareFrames() == 256u + 12u * 256u);

  // Debt is capped at 500 ms (24000 frames at 48 kHz) and excess padding is
  // counted as dropped debt rather than dragging the clock by seconds.
  Ps4AudioOutClock capped(config);
  CHECK(capped.anchor(0.0));
  capped.setPlaying(true);
  for (int i = 0; i < 100; ++i) {
    CHECK(capped.submitGrain(256, 0) == 0u);
  }
  CHECK(capped.debtFrames() == 24000u);
  CHECK(capped.hardwareFrames() == 25600u);
  CHECK(capped.stats().silenceFrames == 25600u);
  CHECK(capped.stats().contentFrames == 0u);
  CHECK(capped.stats().underrunGrains == 100u);
  CHECK(capped.stats().droppedDebtFrames == 1600u);
  CHECK(capped.stats().maxDebtFramesObserved == 24000u);
  CHECK_NEAR(capped.mediaTimeSeconds(), 25600.0 / 48000.0, 1e-12);
  CHECK(capped.submitGrain(256, 256) == 16u);
  CHECK(capped.debtFrames() == 24000u - 16u);

  // Zero-frame grains are ignored; oversized content counts clamp to frames.
  Ps4AudioOutClock edge(config);
  CHECK(edge.anchor(0.0));
  edge.setPlaying(true);
  const uint64_t grainsBefore = edge.stats().grainsSubmitted;
  CHECK(edge.submitGrain(0, 0) == 0u);
  CHECK(edge.stats().grainsSubmitted == grainsBefore);
  CHECK(edge.submitGrain(256, 9999) == 0u);
  CHECK(edge.stats().contentFrames == 256u);
  CHECK(edge.debtFrames() == 0u);
  CHECK(edge.stats().silenceFrames == 0u);
}
