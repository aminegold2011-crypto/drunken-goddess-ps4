// Master clock, platform timer and VideoAudioClockBridge tests (task r09).
#include "test_harness.h"

#include <limits>

#include "avsync/audio_master_clock.h"
#include "avsync/platform_timer.h"
#include "avsync/video_clock_bridge.h"

namespace dg::avsync::test {
namespace {

AudioMasterClockConfig defaultConfig() {
  AudioMasterClockConfig cfg;
  cfg.sampleRate = 48000;
  cfg.audioAvailable = true;
  cfg.playbackRate = 1.0;
  cfg.stallTimeoutSeconds = 0.5;
  cfg.maxSlewRate = 0.05;
  cfg.hardResyncThresholdSeconds = 0.25;
  return cfg;
}

void testSanitizeAndTimerBasics() {
  SystemPlatformTimer sys;
  const double t0 = sys.nowSeconds();
  const double t1 = sys.nowSeconds();
  CHECK(std::isfinite(t0));
  CHECK(std::isfinite(t1));
  CHECK(t0 >= 0.0);
  CHECK(t1 >= t0);

  ManualPlatformTimer manual(5.0);
  CHECK_NEAR(manual.nowSeconds(), 5.0, 0.0);
  manual.setNow(std::numeric_limits<double>::quiet_NaN());
  CHECK_NEAR(manual.nowSeconds(), 5.0, 0.0);
  manual.advance(-1.0);
  CHECK_NEAR(manual.nowSeconds(), 5.0, 0.0);
  manual.advance(0.25);
  CHECK_NEAR(manual.nowSeconds(), 5.25, 1e-12);
  manual.reset(-3.0);
  CHECK_NEAR(manual.nowSeconds(), 0.0, 0.0);

  AudioMasterClockConfig bad;
  bad.sampleRate = 0;
  bad.playbackRate = -2.0;
  bad.stallTimeoutSeconds = std::numeric_limits<double>::quiet_NaN();
  bad.maxSlewRate = 2.0;
  bad.hardResyncThresholdSeconds = -1.0;
  const AudioMasterClockConfig fixed = AudioMasterClock::sanitize(bad);
  CHECK(fixed.sampleRate == kDefaultSampleRate);
  CHECK_NEAR(fixed.playbackRate, 1.0, 0.0);
  CHECK_NEAR(fixed.stallTimeoutSeconds, 0.5, 0.0);
  CHECK_NEAR(fixed.maxSlewRate, 0.5, 0.0);
  CHECK_NEAR(fixed.hardResyncThresholdSeconds, 0.0, 0.0);

  AudioMasterClockConfig bad2 = defaultConfig();
  bad2.playbackRate = std::numeric_limits<double>::quiet_NaN();
  bad2.maxSlewRate = -0.5;
  bad2.stallTimeoutSeconds = -1.0;
  bad2.hardResyncThresholdSeconds = std::numeric_limits<double>::infinity();
  const AudioMasterClockConfig fixed2 = AudioMasterClock::sanitize(bad2);
  CHECK_NEAR(fixed2.playbackRate, 1.0, 0.0);
  CHECK_NEAR(fixed2.maxSlewRate, 0.0, 0.0);
  CHECK_NEAR(fixed2.stallTimeoutSeconds, 0.0, 0.0);
  CHECK_NEAR(fixed2.hardResyncThresholdSeconds, 0.25, 0.0);
}

void testLockSlewAndHardResync() {
  ManualPlatformTimer timer(0.0);
  AudioMasterClock clock(defaultConfig(), &timer);
  CHECK(!clock.isRunning());
  CHECK(clock.snapshot().master == ClockMaster::Paused);
  CHECK_NEAR(clock.snapshot().presentationSeconds, 0.0, 0.0);
  CHECK_NEAR(clock.snapshot().effectiveRate, 0.0, 0.0);  // paused => no advance
  CHECK(clock.audioAvailable());
  CHECK(!clock.audioLocked());

  clock.play();
  CHECK(clock.isRunning());
  CHECK(clock.master() == ClockMaster::AudioSamples);
  CHECK(clock.stats().resumes == 1);

  // Five clean 10 ms ticks, 480 frames each -> sample clock and presentation
  // clock agree exactly at 50 ms.
  ClockSnapshot snap{};
  for (int i = 1; i <= 5; ++i) {
    timer.advance(0.01);
    clock.onSamplesRendered(480);
    snap = clock.update();
    CHECK(snap.master == ClockMaster::AudioSamples);
    CHECK(snap.running);
    CHECK(!snap.audioStalled);
    CHECK(!snap.underrunActive);
    CHECK_NEAR(snap.audioSeconds, 0.01 * i, 1e-9);
    CHECK_NEAR(snap.presentationSeconds, 0.01 * i, 1e-9);
    CHECK_NEAR(snap.residualSeconds, 0.0, 1e-9);
    CHECK_NEAR(snap.slewRate, 0.0, 1e-9);
    CHECK_NEAR(snap.effectiveRate, 1.0, 1e-9);
    CHECK_NEAR(snap.realDeltaSeconds, 0.01, 1e-12);
    CHECK_NEAR(snap.presentationDeltaSeconds, 0.01, 1e-12);
    CHECK(clock.audioLocked());
  }
  CHECK(clock.stats().audioDrivenUpdates == 5);
  CHECK(clock.stats().hardResyncs == 0);

  // +1 ms audio excess per 10 ms real tick: residual is removed at the
  // bounded slew rate 0.05 (max 0.0005 s correction per 10 ms tick).
  timer.advance(0.01);
  clock.onSamplesRendered(528);  // 11 ms of audio
  snap = clock.update();
  CHECK(snap.master == ClockMaster::AudioSamples);
  CHECK_NEAR(snap.audioSeconds, 0.061, 1e-9);
  CHECK_NEAR(snap.residualSeconds, 0.001, 1e-9);
  CHECK_NEAR(snap.slewRate, 0.05, 1e-9);
  CHECK_NEAR(snap.presentationSeconds, 0.0605, 1e-9);
  CHECK_NEAR(snap.effectiveRate, 1.05, 1e-9);
  CHECK_NEAR(snap.presentationDeltaSeconds, 0.0105, 1e-9);

  const double beforeSecondSlew = snap.presentationSeconds;
  timer.advance(0.01);
  clock.onSamplesRendered(528);
  snap = clock.update();
  CHECK_NEAR(snap.audioSeconds, 0.072, 1e-9);
  CHECK_NEAR(snap.residualSeconds, 0.0015, 1e-9);
  CHECK_NEAR(snap.slewRate, 0.05, 1e-9);
  CHECK_NEAR(snap.presentationSeconds, 0.071, 1e-9);
  CHECK_NEAR(snap.effectiveRate, 1.05, 1e-9);
  CHECK(snap.presentationSeconds > beforeSecondSlew);
  CHECK_NEAR(snap.driftSeconds, 0.002, 1e-9);
  CHECK_NEAR(snap.driftPpm, 0.002 / 0.07 * 1.0e6, 1e-2);
  CHECK_NEAR(clock.stats().maxAbsSlewRate, 0.05, 1e-9);
  CHECK(clock.stats().maxAbsSlewRate <= clock.config().maxSlewRate + 1e-12);
  CHECK_NEAR(clock.stats().maxAbsResidualSeconds, 0.0015, 1e-9);
  CHECK(clock.stats().hardResyncs == 0);

  // Forward hard resync: a 0.41 s audio jump exceeds the 0.25 s threshold.
  timer.advance(0.01);
  clock.onSamplesRendered(480 + 19200);
  snap = clock.update();
  CHECK(snap.master == ClockMaster::AudioSamples);
  CHECK_NEAR(snap.audioSeconds, 0.482, 1e-9);
  CHECK_NEAR(snap.residualSeconds, 0.401, 1e-9);
  CHECK_NEAR(snap.presentationSeconds, 0.482, 1e-9);
  CHECK_NEAR(snap.slewRate, 0.0, 0.0);
  CHECK_NEAR(snap.effectiveRate, (0.482 - 0.071) / 0.01, 1e-6);
  CHECK(clock.stats().hardResyncs == 1);
  CHECK_NEAR(clock.stats().maxAbsResidualSeconds, 0.401, 1e-9);

  // Back on the audio timeline, the next sample is exact.
  timer.advance(0.01);
  clock.onSamplesRendered(480);
  snap = clock.update();
  CHECK_NEAR(snap.audioSeconds, 0.492, 1e-9);
  CHECK_NEAR(snap.presentationSeconds, 0.492, 1e-9);
  CHECK_NEAR(snap.residualSeconds, 0.0, 1e-9);
  CHECK(clock.stats().hardResyncs == 1);
}

void testStallFallbackAndRecovery() {
  ManualPlatformTimer timer(0.0);
  AudioMasterClock clock(defaultConfig(), &timer);
  clock.play();

  for (int i = 0; i < 20; ++i) {
    timer.advance(0.01);
    clock.onSamplesRendered(480);
    clock.update();
  }
  ClockSnapshot snap = clock.snapshot();
  CHECK_NEAR(snap.audioSeconds, 0.2, 1e-9);
  CHECK_NEAR(snap.presentationSeconds, 0.2, 1e-9);
  CHECK(snap.master == ClockMaster::AudioSamples);
  CHECK_NEAR(snap.stallSeconds, 0.0, 1e-9);

  // No samples for 0.4 s: audio stays master and extrapolates at 1.0.
  for (int i = 1; i <= 4; ++i) {
    timer.advance(0.1);
    snap = clock.update();
    CHECK(snap.master == ClockMaster::AudioSamples);
    CHECK(!snap.audioStalled);
    CHECK_NEAR(snap.presentationSeconds, 0.2 + 0.1 * i, 1e-9);
    CHECK(clock.stats().stallFallbacks == 0);
  }
  CHECK(clock.stats().platformFallbackUpdates == 0);
  CHECK_NEAR(clock.snapshot().stallSeconds, 0.4, 1e-9);

  // 0.5 s stall: switches to PlatformTimer once, counts the stall fallback.
  timer.advance(0.1);
  snap = clock.update();
  CHECK(snap.master == ClockMaster::PlatformTimer);
  CHECK(snap.audioStalled);
  CHECK(snap.running);
  CHECK_NEAR(snap.presentationSeconds, 0.7, 1e-9);
  CHECK_NEAR(snap.audioSeconds, 0.2, 1e-9);
  CHECK_NEAR(snap.effectiveRate, 1.0, 0.0);
  CHECK(clock.stats().stallFallbacks == 1);
  CHECK(clock.stats().platformFallbackUpdates == 1);
  CHECK(!clock.audioLocked());

  timer.advance(0.1);
  snap = clock.update();
  CHECK(snap.master == ClockMaster::PlatformTimer);
  CHECK(snap.audioStalled);
  CHECK_NEAR(snap.presentationSeconds, 0.8, 1e-9);
  CHECK(clock.stats().stallFallbacks == 1);
  CHECK(clock.stats().platformFallbackUpdates == 2);
  CHECK_NEAR(snap.stallSeconds, 0.6, 1e-9);

  // Samples resume behind the extrapolated presentation clock: residual
  // -0.60 s exceeds the hard resync threshold, snapping back to audio 0.21.
  const double beforeResume = snap.presentationSeconds;
  timer.advance(0.01);
  clock.onSamplesRendered(480);
  snap = clock.update();
  CHECK(snap.master == ClockMaster::AudioSamples);
  CHECK(!snap.audioStalled);
  CHECK(clock.audioLocked());
  CHECK_NEAR(snap.audioSeconds, 0.21, 1e-9);
  CHECK_NEAR(snap.residualSeconds, -0.60, 1e-9);
  CHECK_NEAR(snap.presentationSeconds, 0.21, 1e-9);
  CHECK(snap.presentationDeltaSeconds < 0.0);
  CHECK_NEAR(snap.presentationDeltaSeconds, 0.21 - beforeResume, 1e-9);
  CHECK(clock.stats().hardResyncs == 1);
  CHECK_NEAR(snap.stallSeconds, 0.0, 1e-9);
  CHECK_NEAR(snap.driftSeconds, -0.60, 1e-9);
  CHECK_NEAR(snap.platformExpectedSeconds, 0.81, 1e-9);

  // Normal audio ticks continue from the re-locked timeline.
  timer.advance(0.01);
  clock.onSamplesRendered(480);
  snap = clock.update();
  CHECK_NEAR(snap.audioSeconds, 0.22, 1e-9);
  CHECK_NEAR(snap.presentationSeconds, 0.22, 1e-9);
  CHECK_NEAR(snap.residualSeconds, 0.0, 1e-9);
  CHECK(clock.stats().hardResyncs == 1);
}

void testUnderrunFallbackAndRecovery() {
  ManualPlatformTimer timer(0.0);
  AudioMasterClock clock(defaultConfig(), &timer);
  clock.play();
  timer.advance(0.01);
  clock.onSamplesRendered(480);
  clock.update();
  CHECK_NEAR(clock.presentationTimeSeconds(), 0.01, 1e-9);

  // Sink starvation report: underrun counts immediately, next update falls
  // back to PlatformTimer even though the pre-timeout has not elapsed.
  clock.notifyUnderrun(960);
  timer.advance(0.01);
  ClockSnapshot snap = clock.update();
  CHECK(snap.master == ClockMaster::PlatformTimer);
  CHECK(snap.audioStalled);
  CHECK(snap.underrunActive);
  CHECK_NEAR(snap.presentationSeconds, 0.02, 1e-9);
  CHECK_NEAR(snap.audioSeconds, 0.01, 1e-9);
  CHECK(snap.underruns == 1);
  CHECK(snap.underrunFrames == 960);
  CHECK(clock.stats().underruns == 1);
  CHECK(clock.stats().underrunFrames == 960);
  CHECK(clock.stats().platformFallbackUpdates == 1);
  CHECK(clock.stats().stallFallbacks == 0);

  // Samples resume: underrun clears, audio becomes master; the 10 ms excess
  // presentation is slewed down at <= 0.05 (0.0005 s this tick).
  timer.advance(0.01);
  clock.onSamplesRendered(480);
  snap = clock.update();
  CHECK(snap.master == ClockMaster::AudioSamples);
  CHECK(!snap.audioStalled);
  CHECK(!snap.underrunActive);
  CHECK_NEAR(snap.audioSeconds, 0.02, 1e-9);
  CHECK_NEAR(snap.residualSeconds, -0.01, 1e-9);
  CHECK_NEAR(snap.slewRate, -0.05, 1e-9);
  CHECK_NEAR(snap.presentationSeconds, 0.0295, 1e-9);
  CHECK_NEAR(snap.effectiveRate, 0.95, 1e-9);
  CHECK_NEAR(snap.presentationDeltaSeconds, 0.0095, 1e-9);
  CHECK(clock.stats().underruns == 1);
  CHECK(clock.stats().audioDrivenUpdates == 2);

  timer.advance(0.01);
  clock.onSamplesRendered(480);
  snap = clock.update();
  CHECK_NEAR(snap.audioSeconds, 0.03, 1e-9);
  CHECK_NEAR(snap.presentationSeconds, 0.039, 1e-9);
  CHECK_NEAR(snap.slewRate, -0.05, 1e-9);
  CHECK_NEAR(snap.residualSeconds, -0.0095, 1e-9);
  CHECK(clock.stats().underruns == 1);
}

void testPauseResumeExcludesPausedSpan() {
  ManualPlatformTimer timer(1.0);
  AudioMasterClock clock(defaultConfig(), &timer);
  clock.play();
  timer.advance(0.05);
  clock.onSamplesRendered(2400);
  ClockSnapshot snap = clock.update();
  CHECK_NEAR(snap.presentationSeconds, 0.05, 1e-9);
  CHECK_NEAR(snap.activePlatformSeconds, 0.05, 1e-9);

  clock.pause();
  clock.pause();  // idempotent
  CHECK(!clock.isRunning());
  CHECK(clock.stats().pauses == 1);
  CHECK(clock.snapshot().master == ClockMaster::Paused);
  CHECK_NEAR(clock.snapshot().presentationSeconds, 0.05, 1e-9);
  CHECK_NEAR(clock.snapshot().effectiveRate, 0.0, 0.0);

  // 5 s wall gap while paused, samples ignored while paused.
  timer.advance(5.0);
  clock.onSamplesRendered(4800);
  for (int i = 0; i < 3; ++i) {
    snap = clock.update();
    CHECK(!snap.running);
    CHECK(snap.master == ClockMaster::Paused);
    CHECK_NEAR(snap.presentationSeconds, 0.05, 1e-9);
    CHECK_NEAR(snap.realDeltaSeconds, 0.0, 0.0);
    CHECK_NEAR(snap.presentationDeltaSeconds, 0.0, 0.0);
  }
  CHECK(clock.stats().pausedUpdates == 3);
  CHECK(clock.stats().updates == 4);
  CHECK_NEAR(static_cast<double>(clock.snapshot().totalRenderedFrames), 2400, 0.0);

  clock.play();
  clock.play();  // idempotent
  CHECK(clock.isRunning());
  CHECK(clock.stats().resumes == 2);  // initial play + resume after pause
  timer.advance(0.01);
  clock.onSamplesRendered(480);
  snap = clock.update();
  CHECK(snap.running);
  CHECK(snap.master == ClockMaster::AudioSamples);
  CHECK_NEAR(snap.audioSeconds, 0.06, 1e-9);
  CHECK_NEAR(snap.presentationSeconds, 0.06, 1e-9);
  CHECK_NEAR(snap.realDeltaSeconds, 0.01, 1e-12);
  CHECK_NEAR(snap.activePlatformSeconds, 0.06, 1e-9);
  CHECK_NEAR(snap.driftSeconds, 0.0, 1e-9);
}

void testSeekAndResetEpochs() {
  ManualPlatformTimer timer(0.0);
  AudioMasterClock clock(defaultConfig(), &timer);
  clock.play();
  timer.advance(0.05);
  clock.onSamplesRendered(2400);
  clock.update();
  timer.advance(0.01);
  clock.onSamplesRendered(480);
  clock.update();
  CHECK_NEAR(clock.presentationTimeSeconds(), 0.06, 1e-9);

  // Running seek opens a new epoch, preserves running + stats + cumulative.
  clock.seek(10.0);
  ClockSnapshot snap = clock.snapshot();
  CHECK(clock.isRunning());
  CHECK(snap.running);
  CHECK(snap.master == ClockMaster::AudioSamples);
  CHECK_NEAR(snap.presentationSeconds, 10.0, 1e-9);
  CHECK_NEAR(snap.audioSeconds, 10.0, 1e-9);
  CHECK(snap.renderedFrames == 0);
  CHECK(snap.totalRenderedFrames == 2880);
  CHECK(clock.stats().seeks == 1);
  CHECK(clock.stats().audioDrivenUpdates == 2);
  CHECK_NEAR(snap.effectiveRate, 1.0, 0.0);

  timer.advance(0.016);
  clock.onSamplesRendered(768);  // 16 ms
  snap = clock.update();
  CHECK_NEAR(snap.audioSeconds, 10.016, 1e-9);
  CHECK_NEAR(snap.presentationSeconds, 10.016, 1e-9);
  CHECK(snap.renderedFrames == 768);
  CHECK(snap.totalRenderedFrames == 2880 + 768);
  CHECK(clock.stats().seeks == 1);
  CHECK(clock.stats().audioDrivenUpdates == 3);

  // reset() pauses at the target and clears all statistics.
  clock.reset(3.0);
  snap = clock.snapshot();
  CHECK(!clock.isRunning());
  CHECK(snap.master == ClockMaster::Paused);
  CHECK_NEAR(snap.presentationSeconds, 3.0, 1e-9);
  CHECK_NEAR(snap.audioSeconds, 3.0, 1e-9);
  CHECK_NEAR(snap.driftSeconds, 0.0, 0.0);
  CHECK(snap.renderedFrames == 0);
  CHECK(snap.totalRenderedFrames == 0);
  CHECK(clock.stats().updates == 0);
  CHECK(clock.stats().seeks == 0);
  CHECK(clock.stats().resumes == 0);
  CHECK(clock.stats().pauses == 0);
  CHECK(clock.stats().audioDrivenUpdates == 0);
  CHECK(clock.stats().platformFallbackUpdates == 0);
  CHECK(clock.stats().hardResyncs == 0);
  CHECK_NEAR(clock.stats().maxAbsDriftSeconds, 0.0, 0.0);

  // Paused seek keeps paused state and counts a seek.
  clock.seek(7.0);
  CHECK(!clock.isRunning());
  CHECK_NEAR(clock.presentationTimeSeconds(), 7.0, 1e-9);
  CHECK(clock.stats().seeks == 1);
  clock.play();
  timer.advance(0.01);
  clock.onSamplesRendered(480);
  snap = clock.update();
  CHECK_NEAR(snap.audioSeconds, 7.01, 1e-9);
  CHECK_NEAR(snap.presentationSeconds, 7.01, 1e-9);

  // Invalid reset/seek positions collapse to 0; negative seek clamps to 0.
  clock.reset(-5.0);
  CHECK_NEAR(clock.presentationTimeSeconds(), 0.0, 0.0);
  clock.reset(std::numeric_limits<double>::quiet_NaN());
  CHECK_NEAR(clock.presentationTimeSeconds(), 0.0, 0.0);
  clock.play();
  clock.seek(-2.0);
  CHECK(clock.isRunning());
  CHECK_NEAR(clock.presentationTimeSeconds(), 0.0, 0.0);
  CHECK(clock.stats().seeks == 1);
}

void testAudioUnavailableAndPlaybackRate() {
  ManualPlatformTimer timer(0.0);
  AudioMasterClockConfig cfg = defaultConfig();
  cfg.audioAvailable = false;
  AudioMasterClock clock(cfg, &timer);
  CHECK(!clock.audioAvailable());
  CHECK(!clock.audioLocked());
  clock.play();
  CHECK(clock.master() == ClockMaster::PlatformTimer);

  timer.advance(0.02);
  clock.onSamplesRendered(960);  // ignored while audio is unavailable
  ClockSnapshot snap = clock.update();
  CHECK(snap.master == ClockMaster::PlatformTimer);
  CHECK(!snap.audioAvailable);
  CHECK(!snap.audioStalled);
  CHECK_NEAR(snap.presentationSeconds, 0.02, 1e-9);
  CHECK_NEAR(snap.effectiveRate, 1.0, 0.0);
  CHECK_NEAR(snap.driftSeconds, 0.0, 0.0);
  CHECK(snap.renderedFrames == 0);

  clock.setPlaybackRate(0.5);
  clock.setPlaybackRate(-1.0);  // ignored
  clock.setPlaybackRate(std::numeric_limits<double>::quiet_NaN());  // ignored
  CHECK_NEAR(clock.config().playbackRate, 0.5, 0.0);
  timer.advance(0.02);
  snap = clock.update();
  CHECK_NEAR(snap.presentationSeconds, 0.03, 1e-9);
  CHECK_NEAR(snap.effectiveRate, 0.5, 0.0);
  CHECK(clock.stats().platformFallbackUpdates == 2);

  // Enabling audio mid-playback: first collected sample snaps presentation
  // to the raw sample timeline (0.01 s) without counting a hard resync.
  clock.setAudioAvailable(true);
  timer.advance(0.01);
  clock.onSamplesRendered(480);
  snap = clock.update();
  CHECK(snap.audioAvailable);
  CHECK(snap.master == ClockMaster::AudioSamples);
  CHECK_NEAR(snap.audioSeconds, 0.01, 1e-9);
  CHECK_NEAR(snap.presentationSeconds, 0.01, 1e-9);
  CHECK(snap.presentationDeltaSeconds < 0.0);
  CHECK(clock.stats().hardResyncs == 0);

  timer.advance(0.01);
  clock.onSamplesRendered(480);
  snap = clock.update();
  CHECK_NEAR(snap.audioSeconds, 0.02, 1e-9);
  CHECK_NEAR(snap.presentationSeconds, 0.02, 1e-9);

  // Audio-master content time follows rendered samples at 1.0 regardless of
  // the platform playbackRate (rate only scales fallback/silent time).
  clock.setPlaybackRate(2.0);
  timer.advance(0.01);
  clock.onSamplesRendered(480);
  snap = clock.update();
  CHECK(snap.master == ClockMaster::AudioSamples);
  CHECK_NEAR(snap.audioSeconds, 0.03, 1e-9);
  CHECK_NEAR(snap.presentationSeconds, 0.03, 1e-9);
  CHECK_NEAR(snap.effectiveRate, 1.0, 1e-9);

  // Dropping audio while running switches to PlatformTimer at rate 2.0.
  clock.setAudioAvailable(false);
  timer.advance(0.01);
  snap = clock.update();
  CHECK(snap.master == ClockMaster::PlatformTimer);
  CHECK(!snap.audioAvailable);
  CHECK_NEAR(snap.presentationSeconds, 0.05, 1e-9);
  CHECK_NEAR(snap.effectiveRate, 2.0, 0.0);
  CHECK_NEAR(snap.presentationDeltaSeconds, 0.02, 1e-9);
}

void testDisabledGuards() {
  // stallTimeout <= 0 disables stall fallback: audio master extrapolates.
  ManualPlatformTimer timer(0.0);
  AudioMasterClockConfig cfg = defaultConfig();
  cfg.stallTimeoutSeconds = 0.0;
  AudioMasterClock clock(cfg, &timer);
  clock.play();
  timer.advance(0.1);
  ClockSnapshot snap = clock.update();
  CHECK(snap.master == ClockMaster::AudioSamples);
  CHECK(!snap.audioStalled);
  CHECK_NEAR(snap.presentationSeconds, 0.1, 1e-9);
  CHECK(clock.stats().stallFallbacks == 0);
  CHECK(clock.stats().platformFallbackUpdates == 0);

  // maxSlewRate 0 + hardResyncThreshold 0: no correction at all.
  ManualPlatformTimer timer2(0.0);
  AudioMasterClockConfig cfg2 = defaultConfig();
  cfg2.maxSlewRate = 0.0;
  cfg2.hardResyncThresholdSeconds = 0.0;
  AudioMasterClock clock2(cfg2, &timer2);
  clock2.play();
  timer2.advance(0.05);
  clock2.onSamplesRendered(2400);
  clock2.update();
  timer2.advance(0.05);
  clock2.onSamplesRendered(2880);  // 60 ms audio in 50 ms real: 10 ms residual
  snap = clock2.update();
  CHECK(snap.master == ClockMaster::AudioSamples);
  CHECK_NEAR(snap.audioSeconds, 0.11, 1e-9);
  CHECK_NEAR(snap.presentationSeconds, 0.10, 1e-9);
  CHECK_NEAR(snap.slewRate, 0.0, 0.0);
  CHECK_NEAR(snap.residualSeconds, 0.01, 1e-9);
  CHECK(clock2.stats().hardResyncs == 0);
  CHECK_NEAR(clock2.stats().maxAbsResidualSeconds, 0.01, 1e-9);
}

void testVideoAudioClockBridge() {
  ManualPlatformTimer timer(0.0);
  AudioMasterClock clock(defaultConfig(), &timer);
  VideoAudioClockBridge disabled(&clock, false);
  CHECK(!disabled.available());
  CHECK(!disabled.isPlaying());
  CHECK_NEAR(disabled.mediaTimeSeconds(), 0.0, 0.0);

  VideoAudioClockBridge bridge(&clock, true);
  CHECK(bridge.enabled());
  CHECK(bridge.available());
  CHECK(!bridge.isPlaying());
  bridge.onSeek(2.5);
  CHECK_NEAR(clock.presentationTimeSeconds(), 2.5, 1e-9);
  CHECK(clock.stats().seeks == 1);
  CHECK(!bridge.isPlaying());

  clock.play();
  CHECK(bridge.isPlaying());
  CHECK_NEAR(bridge.mediaTimeSeconds(), 2.5, 1e-9);
  timer.advance(0.01);
  clock.onSamplesRendered(480);
  clock.update();
  CHECK_NEAR(bridge.mediaTimeSeconds(), 2.51, 1e-9);

  // During platform fallback the bridge stays available+playing and media
  // time advances, so d11 does not apply a second fallback.
  clock.notifyUnderrun(0);
  timer.advance(0.01);
  const ClockSnapshot snap = clock.update();
  CHECK(snap.master == ClockMaster::PlatformTimer);
  CHECK(bridge.available());
  CHECK(bridge.isPlaying());
  CHECK_NEAR(bridge.mediaTimeSeconds(), 2.52, 1e-9);

  clock.pause();
  CHECK(!bridge.isPlaying());
  CHECK(bridge.available());
  clock.setAudioAvailable(false);
  CHECK(!bridge.available());
  CHECK(!bridge.isPlaying());
  clock.setAudioAvailable(true);
  CHECK(bridge.available());
  CHECK(!bridge.isPlaying());
}

}  // namespace

void runClockTests() {
  testSanitizeAndTimerBasics();
  testLockSlewAndHardResync();
  testStallFallbackAndRecovery();
  testUnderrunFallbackAndRecovery();
  testPauseResumeExcludesPausedSpan();
  testSeekAndResetEpochs();
  testAudioUnavailableAndPlaybackRate();
  testDisabledGuards();
  testVideoAudioClockBridge();
}

}  // namespace dg::avsync::test
