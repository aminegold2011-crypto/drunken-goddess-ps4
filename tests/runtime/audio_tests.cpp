// r21 runtime video service tests: audio clock sync hooks for every
// AudioSyncMode (None, AudioMaster, HostAudioClock, Ps4AudioOutClock, External).
#include <cmath>
#include <limits>
#include <string>
#include <string_view>

#include "test_harness.h"

namespace dg::runtime::test {
namespace {

// Synthetic audio-mode clips are 8x8 @ 10 fps (one frame per 0.1 s):
//   movie_00: 30 frames = 3.0 s (manifest hasAudio=true)
//   movie_01: 12 frames = 1.2 s (manifest hasAudio=false)
//   movie_02: 30 frames = 3.0 s (manifest hasAudio=true)
struct AudioClipFixture {
  TempDir dir;
  VideoPathConfig paths;
  MovieCatalog catalog;

  explicit AudioClipFixture(const std::string& tag) : dir(tag) {
    paths.app0Root = (dir.path() / "app0").string();
    paths.app0Mount = "/app0";
  }

  bool buildCatalog() {
    CompactMovieSpec a;
    a.filename = "T_EVENT_AUDIO_A.mp4";
    a.category = "Event";
    a.action = "copy";
    a.hasAudio = true;

    CompactMovieSpec b;
    b.filename = "T_FAM_RULE_CUTIN.mp4";
    b.category = "Fam";
    b.action = "copy";
    b.hasAudio = false;
    b.outputHasCtts = false;

    CompactMovieSpec c;
    c.filename = "T_PLAYER_AUDIO_A.mp4";
    c.category = "Player";
    c.action = "transcode";
    c.hasAudio = true;

    return buildCompactCatalog({a, b, c}, &catalog, nullptr);
  }

  std::string payloadPath(int index) const {
    return (dir.path() / "app0" / "movies" /
            ("movie_0" + std::to_string(index) + ".mp4"))
        .string();
  }

  bool writeClips() const {
    return writeSyntheticDgfv(payloadPath(0), 8, 8, 10, 1, 30) &&
           writeSyntheticDgfv(payloadPath(1), 8, 8, 10, 1, 12) &&
           writeSyntheticDgfv(payloadPath(2), 8, 8, 10, 1, 30);
  }
};

// Caller-owned AudioClock for AudioSyncMode::External. Records onSeek calls.
class FakeExternalClock final : public dg::video::AudioClock {
 public:
  bool available() const override { return available_; }
  bool isPlaying() const override { return playing_; }
  double mediaTimeSeconds() const override { return mediaTime_; }
  void onSeek(double mediaSeconds) override {
    ++seekCalls;
    lastSeekSeconds = mediaSeconds;
    mediaTime_ = mediaSeconds;
  }

  bool available_ = true;
  bool playing_ = false;
  double mediaTime_ = 0.0;
  int seekCalls = 0;
  double lastSeekSeconds = -1.0;
};

bool containsReportLine(const std::string& report, const std::string& line) {
  return containsText(report, line + "\n");
}

void testAudioSyncModeNames() {
  using std::string_view;
  CHECK(string_view(audioSyncModeName(AudioSyncMode::None)) == "None");
  CHECK(string_view(audioSyncModeName(AudioSyncMode::AudioMaster)) ==
        "AudioMaster");
  CHECK(string_view(audioSyncModeName(AudioSyncMode::HostAudioClock)) ==
        "HostAudioClock");
  CHECK(string_view(audioSyncModeName(AudioSyncMode::Ps4AudioOutClock)) ==
        "Ps4AudioOutClock");
  CHECK(string_view(audioSyncModeName(AudioSyncMode::External)) == "External");
}

// ---------------------------------------------------------------------------
// AudioSyncMode::None: no clock hooks at all; wall clock only.
// ---------------------------------------------------------------------------
void testNoneMode() {
  AudioClipFixture fx("audio_none");
  CHECK(fx.buildCatalog());
  CHECK(fx.writeClips());
  MemoryFrameUploader mem;
  VideoServiceConfig cfg;
  cfg.paths = fx.paths;
  cfg.backend = VideoBackendKind::HostDgfv;
  cfg.audioSync = AudioSyncMode::None;
  cfg.uploader = &mem;
  VideoService svc(cfg);
  svc.setCatalog(fx.catalog);

  CHECK(svc.activeAudioClock() == nullptr);
  std::string error;
  CHECK_MSG(svc.preload("0", &error), error);
  CHECK(svc.state() == VideoServiceState::Ready);
  CHECK(svc.hasAudioTrack());
  CHECK(svc.activeAudioClock() == nullptr);  // even with audio in the manifest

  CHECK(svc.play(0.0));
  VideoServiceUpdateResult r = svc.update(0.15);
  CHECK(r.active);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 1);
  CHECK(r.player.clockSource == dg::video::ClockSource::Wall);
  CHECK_NEAR(r.positionSeconds, 0.15, 1e-9);
  CHECK(svc.stats().wallDrivenUpdates == 1);
  CHECK(svc.stats().audioDrivenUpdates == 0);
  CHECK(svc.stats().audioFallbackUpdates == 0);
  CHECK(svc.stats().audioMasterUpdates == 0);
  CHECK(svc.audioMasterClock().stats().updates == 0);
  CHECK(svc.stats().framesPresented == 2);  // preload frame 0 + frame 1

  {
    const std::string report = svc.makeReport();
    CHECK(containsReportLine(report, "state=Playing"));
    CHECK(containsReportLine(report, "audio_sync=None"));
    CHECK(containsReportLine(report, "audio_track=true"));
    CHECK(containsReportLine(report, "audio_available=true"));
    CHECK(containsReportLine(report, "audio_clock=none"));
    CHECK(containsReportLine(report, "audio_clock_available=false"));
    CHECK(containsReportLine(report, "audio_clock_playing=false"));
    CHECK(containsReportLine(report, "audio_clock_media_time=0.000000"));
    CHECK(containsReportLine(report, "stats.audio_master_updates=0"));
    CHECK(containsReportLine(report, "stats.audio_driven_updates=0"));
    CHECK(containsReportLine(report, "stats.wall_driven_updates=1"));
  }

  // Seeking while playing still uploads on the next update via the wall clock.
  CHECK(svc.seek(0.4));
  CHECK(svc.activeAudioClock() == nullptr);
  r = svc.update(0.0);
  CHECK(r.player.clockSource == dg::video::ClockSource::Wall);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 4);
  CHECK_NEAR(r.positionSeconds, 0.4, 1e-9);
  CHECK(svc.stats().wallDrivenUpdates == 2);

  // Audio availability toggle is accepted and recorded but creates no clock.
  CHECK(svc.setAudioAvailable(false));
  CHECK(containsReportLine(svc.makeReport(), "audio_available=false"));
  CHECK(svc.activeAudioClock() == nullptr);
  CHECK(svc.stop());
  CHECK(containsReportLine(svc.makeReport(), "audio_available=false"));
}

// ---------------------------------------------------------------------------
// AudioSyncMode::AudioMaster: r09 AudioMasterClock + VideoAudioClockBridge.
// ---------------------------------------------------------------------------
void testAudioMasterMode() {
  AudioClipFixture fx("audio_master");
  CHECK(fx.buildCatalog());
  CHECK(fx.writeClips());
  MemoryFrameUploader mem;
  dg::avsync::ManualPlatformTimer timer;
  VideoServiceConfig cfg;
  cfg.paths = fx.paths;
  cfg.backend = VideoBackendKind::HostDgfv;
  cfg.audioSync = AudioSyncMode::AudioMaster;
  cfg.uploader = &mem;
  cfg.audioMasterTimer = &timer;
  // Defaults: 48000 Hz, stallTimeout 0.5 s, maxSlewRate 0.05,
  // hardResyncThreshold 0.25 s.
  VideoService svc(cfg);
  svc.setCatalog(fx.catalog);
  CHECK(svc.audioBridge().enabled() == false);
  CHECK(svc.audioMasterClock().audioAvailable() == false);

  std::string error;
  CHECK_MSG(svc.preload("0", &error), error);
  CHECK(svc.state() == VideoServiceState::Ready);
  CHECK(svc.hasAudioTrack());
  CHECK(svc.activeAudioClock() == &svc.audioBridge());
  CHECK(svc.audioBridge().enabled());
  CHECK(svc.audioBridge().available());
  CHECK(!svc.audioBridge().isPlaying());
  CHECK(svc.audioMasterClock().audioAvailable());
  CHECK(!svc.audioMasterClock().isRunning());
  CHECK(svc.audioMasterClock().stats().seeks == 1);  // open -> bridge.onSeek(0)
  CHECK_NEAR(svc.audioMasterClock().presentationTimeSeconds(), 0.0, 1e-12);
  {
    const std::string report = svc.makeReport();
    CHECK(containsReportLine(report, "audio_sync=AudioMaster"));
    CHECK(containsReportLine(report, "audio_clock=VideoAudioClockBridge"));
    CHECK(containsReportLine(report, "audio_clock_available=true"));
    CHECK(containsReportLine(report, "audio_clock_playing=false"));
    CHECK(containsReportLine(report, "audio_clock_media_time=0.000000"));
    CHECK(containsReportLine(report, "stats.audio_master_updates=0"));
  }

  // play() starts both the d11 player and the master clock.
  CHECK(svc.play(0.0));
  CHECK(svc.audioMasterClock().isRunning());
  CHECK(svc.audioBridge().isPlaying());
  CHECK(svc.audioBridge().available());

  // Timer + 4800 rendered frames (0.1 s @ 48 kHz): first sample snaps the
  // presentation clock to the audio timeline (0.1 s -> frame 1).
  timer.advance(0.1);
  svc.audioMasterClock().onSamplesRendered(4800);
  VideoServiceUpdateResult r = svc.update(0.1);
  CHECK(r.active);
  CHECK(r.state == VideoServiceState::Playing);
  CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 1);
  CHECK_NEAR(r.positionSeconds, 0.1, 1e-9);
  CHECK_NEAR(r.player.mediaTimeSeconds, 0.1, 1e-9);
  CHECK(svc.stats().audioMasterUpdates == 1);
  CHECK(svc.stats().audioDrivenUpdates == 1);
  CHECK(svc.stats().wallDrivenUpdates == 0);
  CHECK(svc.audioMasterClock().master() == dg::avsync::ClockMaster::AudioSamples);
  CHECK(svc.audioMasterClock().audioLocked());
  CHECK_NEAR(svc.audioMasterClock().presentationTimeSeconds(), 0.1, 1e-9);
  CHECK_NEAR(svc.audioMasterClock().audioTimeSeconds(), 0.1, 1e-9);
  CHECK(mem.lastFrameIndex == 1);

  // Second audio-driven update: 0.2 s -> frame 2.
  timer.advance(0.1);
  svc.audioMasterClock().onSamplesRendered(4800);
  r = svc.update(0.1);
  CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 2);
  CHECK_NEAR(r.positionSeconds, 0.2, 1e-9);
  CHECK(svc.stats().audioMasterUpdates == 2);
  CHECK(svc.stats().audioDrivenUpdates == 2);
  CHECK(svc.audioMasterClock().stats().audioDrivenUpdates == 2);

  // Seek forwards the new epoch to the master clock via bridge.onSeek().
  CHECK(svc.seek(0.5));
  CHECK(svc.audioMasterClock().stats().seeks == 2);
  CHECK_NEAR(svc.audioMasterClock().presentationTimeSeconds(), 0.5, 1e-12);
  CHECK_NEAR(svc.audioMasterClock().audioTimeSeconds(), 0.5, 1e-12);
  CHECK(svc.audioMasterClock().isRunning());
  r = svc.update(0.0);
  CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 5);
  CHECK_NEAR(r.positionSeconds, 0.5, 1e-9);
  CHECK_NEAR(r.player.mediaTimeSeconds, 0.5, 1e-9);
  CHECK(svc.stats().audioMasterUpdates == 3);
  CHECK(svc.stats().audioDrivenUpdates == 3);

  // Pause pauses the master clock; platform time elapsed during the pause is
  // excluded from the next active update.
  CHECK(svc.pause());
  CHECK(!svc.audioMasterClock().isRunning());
  CHECK(svc.audioBridge().available());
  CHECK(!svc.audioBridge().isPlaying());
  timer.advance(0.5);
  r = svc.update(0.5);
  CHECK(r.state == VideoServiceState::Paused);
  CHECK(!r.framePresented);
  CHECK_NEAR(r.positionSeconds, 0.5, 1e-9);
  CHECK(svc.stats().audioMasterUpdates == 4);
  CHECK(svc.audioMasterClock().stats().pausedUpdates == 1);
  CHECK_NEAR(svc.audioMasterClock().presentationTimeSeconds(), 0.5, 1e-12);

  // Resume: rendered samples re-lock to the audio timeline (0.5 + 0.1 = 0.6).
  CHECK(svc.play(0.0));
  CHECK(svc.audioMasterClock().isRunning());
  timer.advance(0.1);
  svc.audioMasterClock().onSamplesRendered(4800);
  r = svc.update(0.1);
  CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 6);
  CHECK_NEAR(r.positionSeconds, 0.6, 1e-9);
  CHECK_NEAR(svc.audioMasterClock().presentationTimeSeconds(), 0.6, 1e-9);
  CHECK(svc.stats().audioMasterUpdates == 5);
  CHECK(svc.stats().audioDrivenUpdates == 4);

  // Runtime audio loss: bridge becomes unavailable, the player falls back to
  // its wall clock and the master clock switches to the platform timer.
  CHECK(svc.setAudioAvailable(false));
  CHECK(!svc.audioMasterClock().audioAvailable());
  CHECK(!svc.audioBridge().available());
  CHECK(!svc.audioBridge().isPlaying());
  timer.advance(0.1);
  r = svc.update(0.1);
  CHECK(r.player.clockSource == dg::video::ClockSource::Wall);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 7);
  CHECK_NEAR(r.positionSeconds, 0.7, 1e-9);
  CHECK(svc.stats().audioMasterUpdates == 6);
  CHECK(svc.stats().audioDrivenUpdates == 4);
  CHECK(svc.stats().wallDrivenUpdates == 1);
  CHECK(svc.audioMasterClock().master() == dg::avsync::ClockMaster::PlatformTimer);
  CHECK(svc.audioMasterClock().snapshot().running);
  CHECK(svc.audioMasterClock().stats().platformFallbackUpdates == 1);
  CHECK_NEAR(svc.audioMasterClock().presentationTimeSeconds(), 0.7, 1e-9);

  // Audio returns: the first advancing sample is -0.1 s behind the platform
  // prediction, removed at maxSlewRate (0.05/s): 0.8 - 0.005 = 0.795 s.
  CHECK(svc.setAudioAvailable(true));
  CHECK(svc.audioMasterClock().audioAvailable());
  CHECK(svc.audioBridge().available());
  CHECK(svc.audioBridge().isPlaying());
  svc.audioMasterClock().onSamplesRendered(4800);
  timer.advance(0.1);
  r = svc.update(0.1);
  CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
  CHECK(!r.framePresented);
  CHECK(r.frameIndex == 7);
  CHECK_NEAR(r.positionSeconds, 0.795, 1e-9);
  CHECK(svc.stats().audioMasterUpdates == 7);
  CHECK(svc.stats().audioDrivenUpdates == 5);
  CHECK(svc.stats().wallDrivenUpdates == 1);
  CHECK(svc.audioMasterClock().master() == dg::avsync::ClockMaster::AudioSamples);
  CHECK(svc.audioMasterClock().audioLocked());
  CHECK(!svc.audioMasterClock().audioStalled());
  CHECK_NEAR(svc.audioMasterClock().presentationTimeSeconds(), 0.795, 1e-9);
  CHECK_NEAR(svc.audioMasterClock().stats().maxAbsSlewRate, 0.05, 1e-9);

  // No new samples for < stallTimeout: the smoothed clock keeps advancing
  // (0.795 + 0.2 = 0.995 s -> frame 9).
  timer.advance(0.2);
  r = svc.update(0.2);
  CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 9);
  CHECK_NEAR(r.positionSeconds, 0.995, 1e-9);
  CHECK(svc.audioMasterClock().master() == dg::avsync::ClockMaster::AudioSamples);
  CHECK(!svc.audioMasterClock().audioStalled());
  CHECK(svc.stats().audioMasterUpdates == 8);
  CHECK(svc.stats().audioDrivenUpdates == 6);

  // Hitting stallTimeoutSeconds (0.5 s) switches the master clock to the
  // platform timer (stallFallbacks == 1): 0.995 + 0.3 = 1.295 s -> frame 12.
  timer.advance(0.3);
  r = svc.update(0.3);
  CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 12);
  CHECK_NEAR(r.positionSeconds, 1.295, 1e-9);
  CHECK(svc.audioMasterClock().master() == dg::avsync::ClockMaster::PlatformTimer);
  CHECK(svc.audioMasterClock().audioStalled());
  CHECK(!svc.audioMasterClock().audioLocked());
  CHECK(svc.audioMasterClock().stats().stallFallbacks == 1);
  CHECK_NEAR(svc.audioMasterClock().presentationTimeSeconds(), 1.295, 1e-9);
  CHECK(svc.stats().audioMasterUpdates == 9);
  CHECK(svc.stats().audioDrivenUpdates == 7);

  // Samples resume far behind the fallback timeline (-0.595 s residual):
  // the master clock hard-resyncs to the audio timeline (0.8 s -> frame 8).
  svc.audioMasterClock().onSamplesRendered(4800);  // 14400 frames total
  timer.advance(0.1);
  r = svc.update(0.1);
  CHECK(svc.audioMasterClock().master() == dg::avsync::ClockMaster::AudioSamples);
  CHECK(!svc.audioMasterClock().audioStalled());
  CHECK(svc.audioMasterClock().stats().hardResyncs == 1);
  CHECK_NEAR(svc.audioMasterClock().audioTimeSeconds(), 0.8, 1e-9);
  CHECK_NEAR(svc.audioMasterClock().presentationTimeSeconds(), 0.8, 1e-9);
  CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 8);
  CHECK_NEAR(r.positionSeconds, 0.8, 1e-9);
  CHECK_NEAR(r.player.mediaTimeSeconds, 0.8, 1e-9);
  CHECK(svc.stats().audioMasterUpdates == 10);
  CHECK(svc.stats().audioDrivenUpdates == 8);

  // No-audio movie: bridge disabled, master clock runs on the platform timer
  // and the d11 player uses its internal wall clock.
  error.clear();
  CHECK_MSG(svc.preload("1", &error), error);
  CHECK(svc.state() == VideoServiceState::Ready);
  CHECK(!svc.hasAudioTrack());
  CHECK(svc.activeAudioClock() == &svc.audioBridge());
  CHECK(!svc.audioBridge().enabled());
  CHECK(!svc.audioBridge().available());
  CHECK(!svc.audioMasterClock().audioAvailable());
  CHECK(!svc.audioMasterClock().isRunning());
  CHECK(svc.audioMasterClock().stats().seeks == 1);
  CHECK(svc.play(0.0));
  CHECK(svc.audioMasterClock().isRunning());
  CHECK(svc.audioMasterClock().master() == dg::avsync::ClockMaster::PlatformTimer);
  CHECK(!svc.audioBridge().available());
  timer.advance(0.1);
  r = svc.update(0.1);
  CHECK(r.state == VideoServiceState::Playing);
  CHECK(r.player.clockSource == dg::video::ClockSource::Wall);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 1);
  CHECK_NEAR(r.positionSeconds, 0.1, 1e-9);
  CHECK(svc.stats().audioMasterUpdates == 11);
  CHECK(svc.stats().audioDrivenUpdates == 8);
  CHECK(svc.stats().wallDrivenUpdates == 2);
  CHECK(svc.stats().audioFallbackUpdates == 0);
  CHECK_NEAR(svc.audioMasterClock().presentationTimeSeconds(), 0.1, 1e-9);
  {
    const std::string report = svc.makeReport();
    CHECK(containsReportLine(report, "audio_sync=AudioMaster"));
    CHECK(containsReportLine(report, "audio_track=false"));
    CHECK(containsReportLine(report, "audio_clock=VideoAudioClockBridge"));
    CHECK(containsReportLine(report, "audio_clock_available=false"));
    CHECK(containsReportLine(report, "audio_clock_playing=false"));
    CHECK(containsReportLine(report, "stats.audio_master_updates=11"));
  }

  // advanceAudioMasterInUpdate=false: an external owner (e.g. r09
  // PresentationScheduler) advances the master clock; the service only
  // consumes its presentation time.
  {
    AudioClipFixture fx2("audio_master_manual");
    CHECK(fx2.buildCatalog());
    CHECK(fx2.writeClips());
    MemoryFrameUploader mem2;
    dg::avsync::ManualPlatformTimer timer2;
    VideoServiceConfig cfg2;
    cfg2.paths = fx2.paths;
    cfg2.backend = VideoBackendKind::HostDgfv;
    cfg2.audioSync = AudioSyncMode::AudioMaster;
    cfg2.uploader = &mem2;
    cfg2.audioMasterTimer = &timer2;
    cfg2.advanceAudioMasterInUpdate = false;
    VideoService svc2(cfg2);
    svc2.setCatalog(fx2.catalog);
    std::string error2;
    CHECK_MSG(svc2.preload("0", &error2), error2);
    CHECK(svc2.play(0.0));
    timer2.advance(0.1);
    VideoServiceUpdateResult r2 = svc2.update(0.1);
    CHECK(svc2.stats().audioMasterUpdates == 0);
    CHECK(svc2.audioMasterClock().stats().updates == 0);
    CHECK_NEAR(svc2.audioMasterClock().presentationTimeSeconds(), 0.0, 1e-12);
    // First player update observes the clock at 0.0 as its first audio sample.
    CHECK(r2.player.clockSource == dg::video::ClockSource::Audio);
    CHECK_NEAR(r2.positionSeconds, 0.0, 1e-9);
    CHECK(r2.frameIndex == 0);
    CHECK(!r2.framePresented);
    CHECK(svc2.stats().audioDrivenUpdates == 1);
    // External owner advances the master clock, then the next update consumes
    // the new presentation time (0.1 s -> frame 1).
    const dg::avsync::ClockSnapshot& snap = svc2.audioMasterClock().update();
    CHECK_NEAR(snap.realDeltaSeconds, 0.1, 1e-9);
    CHECK_NEAR(snap.presentationSeconds, 0.1, 1e-9);
    CHECK(svc2.stats().audioMasterUpdates == 0);
    timer2.advance(0.1);
    r2 = svc2.update(0.1);
    CHECK(r2.player.clockSource == dg::video::ClockSource::Audio);
    CHECK(r2.framePresented);
    CHECK(r2.frameIndex == 1);
    CHECK_NEAR(r2.positionSeconds, 0.1, 1e-9);
    CHECK(svc2.stats().audioMasterUpdates == 0);
    CHECK(svc2.audioMasterClock().stats().updates == 1);
    CHECK(svc2.stats().audioDrivenUpdates == 2);
  }
}

// ---------------------------------------------------------------------------
// AudioSyncMode::HostAudioClock: caller advances HostAudioClock with rendered
// audio time; the service only resets/pauses/resumes/seeks it.
// ---------------------------------------------------------------------------
void testHostAudioClockMode() {
  AudioClipFixture fx("audio_host");
  CHECK(fx.buildCatalog());
  CHECK(fx.writeClips());
  MemoryFrameUploader mem;
  VideoServiceConfig cfg;
  cfg.paths = fx.paths;
  cfg.backend = VideoBackendKind::HostDgfv;
  cfg.audioSync = AudioSyncMode::HostAudioClock;
  cfg.uploader = &mem;
  VideoService svc(cfg);
  svc.setCatalog(fx.catalog);

  std::string error;
  CHECK_MSG(svc.preload("0", &error), error);
  CHECK(svc.state() == VideoServiceState::Ready);
  CHECK(svc.activeAudioClock() == &svc.hostAudioClock());
  CHECK(svc.hostAudioClock().available());
  CHECK(!svc.hostAudioClock().isPlaying());
  CHECK_NEAR(svc.hostAudioClock().mediaTimeSeconds(), 0.0, 1e-12);
  {
    const std::string report = svc.makeReport();
    CHECK(containsReportLine(report, "audio_sync=HostAudioClock"));
    CHECK(containsReportLine(report, "audio_clock=HostAudioClock"));
    CHECK(containsReportLine(report, "audio_clock_available=true"));
    CHECK(containsReportLine(report, "audio_clock_playing=false"));
    CHECK(containsReportLine(report, "audio_clock_media_time=0.000000"));
  }

  CHECK(svc.play(0.0));
  CHECK(svc.hostAudioClock().isPlaying());

  // Caller (audio mixer) advances the clock by rendered audio time: 0.15 s.
  svc.hostAudioClock().advance(0.15);
  CHECK_NEAR(svc.hostAudioClock().mediaTimeSeconds(), 0.15, 1e-12);
  VideoServiceUpdateResult r = svc.update(0.15);
  CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 1);
  CHECK_NEAR(r.positionSeconds, 0.15, 1e-9);
  CHECK_NEAR(r.player.mediaTimeSeconds, 0.15, 1e-9);
  CHECK(svc.stats().audioDrivenUpdates == 1);
  CHECK(svc.stats().wallDrivenUpdates == 0);

  // Audio clock leads wall time: dt 0.05 s but +0.10 s rendered audio
  // (0.25 s -> frame 2, drift +0.05 s against 0.20 s wall time).
  svc.hostAudioClock().advance(0.1);
  r = svc.update(0.05);
  CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 2);
  CHECK_NEAR(r.positionSeconds, 0.25, 1e-9);
  CHECK_NEAR(svc.hostAudioClock().mediaTimeSeconds(), 0.25, 1e-12);
  CHECK_NEAR(svc.playbackStats().lastAudioDriftSeconds, 0.05, 1e-9);
  CHECK_NEAR(svc.playbackStats().maxAudioDriftSeconds, 0.05, 1e-9);
  CHECK(svc.stats().audioDrivenUpdates == 2);

  // Pause freezes the host clock: advance() is ignored while not playing.
  CHECK(svc.pause());
  CHECK(!svc.hostAudioClock().isPlaying());
  CHECK(svc.hostAudioClock().available());
  svc.hostAudioClock().advance(0.5);
  CHECK_NEAR(svc.hostAudioClock().mediaTimeSeconds(), 0.25, 1e-12);
  r = svc.update(0.1);
  CHECK(r.state == VideoServiceState::Paused);
  CHECK(!r.framePresented);
  CHECK_NEAR(r.positionSeconds, 0.25, 1e-9);

  // Resume, advance 0.1 s -> 0.35 s -> frame 3.
  CHECK(svc.play(0.0));
  CHECK(svc.hostAudioClock().isPlaying());
  svc.hostAudioClock().advance(0.1);
  r = svc.update(0.1);
  CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 3);
  CHECK_NEAR(r.positionSeconds, 0.35, 1e-9);
  CHECK(svc.stats().audioDrivenUpdates == 3);

  // Seek forwards onSeek() to the host clock (0.8 s).
  CHECK(svc.seek(0.8));
  CHECK_NEAR(svc.hostAudioClock().mediaTimeSeconds(), 0.8, 1e-12);
  CHECK(svc.hostAudioClock().isPlaying());
  r = svc.update(0.0);
  CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 8);
  CHECK_NEAR(r.positionSeconds, 0.8, 1e-9);
  CHECK(svc.stats().seeks == 1);
  CHECK(svc.stats().audioDrivenUpdates == 4);
  svc.hostAudioClock().advance(0.1);
  r = svc.update(0.1);
  CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 9);
  CHECK_NEAR(r.positionSeconds, 0.9, 1e-9);
  CHECK(svc.stats().audioDrivenUpdates == 5);

  // Runtime audio loss while playing -> wall fallback.
  CHECK(svc.setAudioAvailable(false));
  CHECK(!svc.hostAudioClock().available());
  CHECK(!svc.hostAudioClock().isPlaying());
  svc.hostAudioClock().advance(0.1);  // ignored: unavailable
  CHECK_NEAR(svc.hostAudioClock().mediaTimeSeconds(), 0.9, 1e-12);
  r = svc.update(0.1);
  CHECK(r.player.clockSource == dg::video::ClockSource::Wall);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 10);
  CHECK_NEAR(r.positionSeconds, 1.0, 1e-9);
  CHECK(svc.stats().wallDrivenUpdates == 1);
  CHECK(svc.stats().audioDrivenUpdates == 5);

  // Re-enable: availability + playing resume; the first observed audio time
  // (1.0 s) becomes the master timeline again.
  CHECK(svc.setAudioAvailable(true));
  CHECK(svc.hostAudioClock().available());
  CHECK(svc.hostAudioClock().isPlaying());
  svc.hostAudioClock().advance(0.1);  // 0.9 -> 1.0 s
  r = svc.update(0.1);
  CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
  CHECK(!r.framePresented);  // frame 10 already displayed
  CHECK(r.frameIndex == 10);
  CHECK_NEAR(r.positionSeconds, 1.0, 1e-9);
  CHECK(svc.stats().audioDrivenUpdates == 6);
  CHECK(svc.stats().wallDrivenUpdates == 1);

  // No-audio movie: the host clock is unavailable; player uses wall clock.
  error.clear();
  CHECK_MSG(svc.preload("1", &error), error);
  CHECK(svc.state() == VideoServiceState::Ready);
  CHECK(!svc.hasAudioTrack());
  CHECK(svc.activeAudioClock() == &svc.hostAudioClock());
  CHECK(!svc.hostAudioClock().available());
  CHECK(!svc.hostAudioClock().isPlaying());
  CHECK_NEAR(svc.hostAudioClock().mediaTimeSeconds(), 0.0, 1e-12);
  CHECK(svc.play(0.0));
  CHECK(!svc.hostAudioClock().available());
  CHECK(!svc.hostAudioClock().isPlaying());
  svc.hostAudioClock().advance(0.1);  // ignored: unavailable
  CHECK_NEAR(svc.hostAudioClock().mediaTimeSeconds(), 0.0, 1e-12);
  r = svc.update(0.1);
  CHECK(r.player.clockSource == dg::video::ClockSource::Wall);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 1);
  CHECK_NEAR(r.positionSeconds, 0.1, 1e-9);
  CHECK(svc.stats().wallDrivenUpdates == 2);
  CHECK(svc.stats().audioDrivenUpdates == 6);
  {
    const std::string report = svc.makeReport();
    CHECK(containsReportLine(report, "audio_sync=HostAudioClock"));
    CHECK(containsReportLine(report, "audio_track=false"));
    CHECK(containsReportLine(report, "audio_clock=HostAudioClock"));
    CHECK(containsReportLine(report, "audio_clock_available=false"));
    CHECK(containsReportLine(report, "audio_clock_playing=false"));
  }
  CHECK(svc.stop());
}

// ---------------------------------------------------------------------------
// AudioSyncMode::Ps4AudioOutClock: s05 device-timeline master clock.
// ---------------------------------------------------------------------------
void testPs4AudioOutClockMode() {
  AudioClipFixture fx("audio_ps4");
  CHECK(fx.buildCatalog());
  CHECK(fx.writeClips());
  MemoryFrameUploader mem;
  VideoServiceConfig cfg;
  cfg.paths = fx.paths;
  cfg.backend = VideoBackendKind::HostDgfv;
  cfg.audioSync = AudioSyncMode::Ps4AudioOutClock;
  cfg.uploader = &mem;
  // Defaults: 48000 Hz, 256-frame grains, 24000-frame debt cap, 16 frames/grain
  // repayment.
  VideoService svc(cfg);
  svc.setCatalog(fx.catalog);

  std::string error;
  CHECK_MSG(svc.preload("0", &error), error);
  CHECK(svc.state() == VideoServiceState::Ready);
  CHECK(svc.hasAudioTrack());
  CHECK(svc.activeAudioClock() == &svc.ps4AudioClock());
  CHECK(svc.ps4AudioClock().available());
  CHECK(svc.ps4AudioClock().isAnchored());
  CHECK(!svc.ps4AudioClock().isPlaying());
  CHECK_NEAR(svc.ps4AudioClock().mediaTimeSeconds(), 0.0, 1e-12);
  CHECK(svc.ps4AudioClock().stats().anchors == 1);  // anchor(0) at preload
  CHECK(svc.ps4AudioClock().stats().seeks == 1);    // player open onSeek(0)
  CHECK(svc.ps4AudioClock().hardwareFrames() == 0);
  {
    const std::string report = svc.makeReport();
    CHECK(containsReportLine(report, "audio_sync=Ps4AudioOutClock"));
    CHECK(containsReportLine(report, "audio_clock=Ps4AudioOutClock"));
    CHECK(containsReportLine(report, "audio_clock_available=true"));
    CHECK(containsReportLine(report, "audio_clock_playing=false"));
    CHECK(containsReportLine(report, "audio_clock_media_time=0.000000"));
  }

  // play() flags the device clock playing; 48 full 256-frame grains advance
  // the device timeline by 12288/48000 = 0.256 s.
  CHECK(svc.play(0.0));
  CHECK(svc.ps4AudioClock().available());
  CHECK(svc.ps4AudioClock().isPlaying());
  uint32_t repaySum = 0;
  for (int i = 0; i < 48; ++i) {
    repaySum += svc.ps4AudioClock().submitGrain(256, 256);
  }
  CHECK(repaySum == 0);
  CHECK(svc.ps4AudioClock().hardwareFrames() == 12288);
  CHECK_NEAR(svc.ps4AudioClock().mediaTimeSeconds(), 0.256, 1e-12);
  CHECK(svc.ps4AudioClock().stats().grainsSubmitted == 48);
  CHECK(svc.ps4AudioClock().stats().framesOutput == 12288);
  CHECK(svc.ps4AudioClock().stats().contentGrains == 48);
  CHECK(svc.ps4AudioClock().stats().underrunGrains == 0);
  CHECK(svc.ps4AudioClock().debtFrames() == 0);

  // Service consumes the device clock as its master timeline (0.256 s -> frame 2).
  VideoServiceUpdateResult r = svc.update(0.01);
  CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 2);
  CHECK_NEAR(r.positionSeconds, 0.256, 1e-9);
  CHECK_NEAR(r.player.mediaTimeSeconds, 0.256, 1e-9);
  CHECK(svc.stats().audioDrivenUpdates == 1);
  CHECK(svc.stats().wallDrivenUpdates == 0);

  // Underrun padding: 128 content frames of a 256-frame grain creates 128
  // frames of debt; the device timeline still advances (12544/48000 s).
  CHECK(svc.ps4AudioClock().submitGrain(256, 128) == 0);
  CHECK(svc.ps4AudioClock().debtFrames() == 128);
  CHECK(svc.ps4AudioClock().hardwareFrames() == 12544);
  CHECK(svc.ps4AudioClock().stats().underrunGrains == 1);
  CHECK(svc.ps4AudioClock().stats().silenceFrames == 128);
  CHECK(svc.ps4AudioClock().stats().contentFrames == 12288 + 128);
  CHECK_NEAR(svc.ps4AudioClock().mediaTimeSeconds(), 12544.0 / 48000.0, 1e-12);

  // Next full-content grain repays 16 frames of debt and returns that count as
  // the number of decoded frames the sink should drop/consume.
  CHECK(svc.ps4AudioClock().submitGrain(256, 256) == 16);
  CHECK(svc.ps4AudioClock().debtFrames() == 112);
  CHECK(svc.ps4AudioClock().stats().repaidFrames == 16);
  CHECK(svc.ps4AudioClock().stats().repaymentGrains == 1);
  CHECK(svc.ps4AudioClock().hardwareFrames() == 12800);
  CHECK_NEAR(svc.ps4AudioClock().mediaTimeSeconds(), 12800.0 / 48000.0, 1e-12);

  // Pause stops the device clock; grains submitted while paused do not advance
  // it and are counted as pausedGrains.
  CHECK(svc.pause());
  CHECK(!svc.ps4AudioClock().isPlaying());
  CHECK(svc.ps4AudioClock().available());
  CHECK(svc.ps4AudioClock().submitGrain(256, 256) == 0);
  CHECK(svc.ps4AudioClock().hardwareFrames() == 12800);
  CHECK(svc.ps4AudioClock().stats().pausedGrains == 1);
  r = svc.update(0.1);
  CHECK(r.state == VideoServiceState::Paused);
  CHECK(!r.framePresented);
  CHECK_NEAR(r.positionSeconds, 0.256, 1e-9);

  // Resume: the clock continues from the device timeline without re-anchoring;
  // 7 more full grains bring it to 14592 frames = 0.304 s -> frame 3.
  CHECK(svc.play(0.0));
  CHECK(svc.ps4AudioClock().isPlaying());
  for (int i = 0; i < 7; ++i) {
    (void)svc.ps4AudioClock().submitGrain(256, 256);
  }
  CHECK(svc.ps4AudioClock().hardwareFrames() == 14592);
  CHECK(svc.ps4AudioClock().debtFrames() == 0);
  CHECK_NEAR(svc.ps4AudioClock().mediaTimeSeconds(), 0.304, 1e-12);
  CHECK(svc.ps4AudioClock().stats().anchors == 1);
  r = svc.update(0.0);
  CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 3);
  CHECK_NEAR(r.positionSeconds, 0.304, 1e-9);
  CHECK(svc.stats().audioDrivenUpdates == 2);

  // Seek re-anchors the device timeline via onSeek(0.5): hardware frame count
  // resets to 0 and media time restarts at 0.5 s.
  CHECK(svc.seek(0.5));
  CHECK(svc.ps4AudioClock().available());
  CHECK(svc.ps4AudioClock().isPlaying());
  CHECK(svc.ps4AudioClock().isAnchored());
  CHECK(svc.ps4AudioClock().hardwareFrames() == 0);
  CHECK(svc.ps4AudioClock().stats().seeks == 2);
  CHECK(svc.ps4AudioClock().stats().anchors == 1);
  CHECK_NEAR(svc.ps4AudioClock().mediaTimeSeconds(), 0.5, 1e-12);
  r = svc.update(0.0);
  CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 5);
  CHECK_NEAR(r.positionSeconds, 0.5, 1e-9);
  CHECK(svc.stats().seeks == 1);
  CHECK(svc.stats().audioDrivenUpdates == 3);

  // Runtime audio loss: clock marked unavailable; player falls back to wall.
  CHECK(svc.setAudioAvailable(false));
  CHECK(!svc.ps4AudioClock().available());
  CHECK(!svc.ps4AudioClock().isPlaying());
  CHECK(containsText(svc.ps4AudioClock().unavailableReason(), "unavailable"));
  CHECK(svc.ps4AudioClock().submitGrain(256, 256) == 0);
  r = svc.update(0.1);
  CHECK(r.player.clockSource == dg::video::ClockSource::Wall);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 6);
  CHECK_NEAR(r.positionSeconds, 0.6, 1e-9);
  CHECK(svc.stats().wallDrivenUpdates == 1);
  CHECK(svc.stats().audioDrivenUpdates == 3);

  // Re-enabling audio re-anchors the device clock at the current player time
  // (0.6 s) and resumes device playback.
  CHECK(svc.setAudioAvailable(true));
  CHECK(svc.ps4AudioClock().available());
  CHECK(svc.ps4AudioClock().isAnchored());
  CHECK(svc.ps4AudioClock().isPlaying());
  CHECK(svc.ps4AudioClock().stats().anchors == 2);
  CHECK(svc.ps4AudioClock().hardwareFrames() == 0);
  CHECK_NEAR(svc.ps4AudioClock().mediaTimeSeconds(), 0.6, 1e-12);
  CHECK(svc.ps4AudioClock().submitGrain(256, 256) == 0);
  CHECK(svc.ps4AudioClock().hardwareFrames() == 256);
  CHECK_NEAR(svc.ps4AudioClock().mediaTimeSeconds(), 0.6 + 256.0 / 48000.0,
             1e-12);
  r = svc.update(0.1);
  CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
  CHECK(!r.framePresented);  // 0.60533 s is still inside frame 6
  CHECK(r.frameIndex == 6);
  CHECK_NEAR(r.positionSeconds, 0.6 + 256.0 / 48000.0, 1e-9);
  CHECK(svc.stats().wallDrivenUpdates == 1);
  CHECK(svc.stats().audioDrivenUpdates == 4);

  // No-audio movie: clock unavailable with an explicit reason; player falls
  // back to its wall clock and submits of grains are ignored.
  error.clear();
  CHECK_MSG(svc.preload("1", &error), error);
  CHECK(svc.state() == VideoServiceState::Ready);
  CHECK(!svc.hasAudioTrack());
  CHECK(svc.activeAudioClock() == &svc.ps4AudioClock());
  CHECK(!svc.ps4AudioClock().available());
  CHECK(!svc.ps4AudioClock().isPlaying());
  CHECK_NEAR(svc.ps4AudioClock().mediaTimeSeconds(), 0.0, 1e-12);
  CHECK(svc.ps4AudioClock().stats().anchors == 0);  // resetStats() at preload
  CHECK(svc.ps4AudioClock().stats().seeks == 1);    // open onSeek(0)
  CHECK(svc.ps4AudioClock().unavailableReason() == "movie has no audio track");
  CHECK(svc.play(0.0));
  CHECK(!svc.ps4AudioClock().isPlaying());
  CHECK(svc.ps4AudioClock().submitGrain(256, 256) == 0);
  CHECK(svc.ps4AudioClock().hardwareFrames() == 0);
  r = svc.update(0.1);
  CHECK(r.player.clockSource == dg::video::ClockSource::Wall);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 1);
  CHECK_NEAR(r.positionSeconds, 0.1, 1e-9);
  CHECK(svc.stats().wallDrivenUpdates == 2);
  CHECK(svc.stats().audioDrivenUpdates == 4);
  {
    const std::string report = svc.makeReport();
    CHECK(containsReportLine(report, "audio_sync=Ps4AudioOutClock"));
    CHECK(containsReportLine(report, "audio_track=false"));
    CHECK(containsReportLine(report, "audio_clock=Ps4AudioOutClock"));
    CHECK(containsReportLine(report, "audio_clock_available=false"));
    CHECK(containsReportLine(report, "audio_clock_playing=false"));
  }
  CHECK(svc.stop());

  // Invalid PS4 audio clock configuration is reported at preload time.
  {
    AudioClipFixture fxBad("audio_ps4_bad");
    CHECK(fxBad.buildCatalog());
    CHECK(fxBad.writeClips());
    MemoryFrameUploader memBad;
    VideoServiceConfig badCfg;
    badCfg.paths = fxBad.paths;
    badCfg.backend = VideoBackendKind::HostDgfv;
    badCfg.audioSync = AudioSyncMode::Ps4AudioOutClock;
    badCfg.uploader = &memBad;
    badCfg.ps4AudioConfig.sampleRate = 0;  // out of range
    VideoService badSvc(badCfg);
    badSvc.setCatalog(fxBad.catalog);
    std::string badError;
    CHECK(!badSvc.preload("0", &badError));
    CHECK(badSvc.state() == VideoServiceState::Error);
    CHECK(containsText(badSvc.lastError(), "invalid PS4 audio clock config"));
    CHECK(containsText(badSvc.lastError(), "sampleRate out of range"));
    CHECK(containsText(badError, "sampleRate out of range"));
    CHECK(badSvc.stats().preloads == 1);
    CHECK(badSvc.stats().preloadFailures == 1);
    CHECK(!badSvc.player().isOpen());
    CHECK(memBad.attempts == 0);
    CHECK(containsReportLine(badSvc.makeReport(), "audio_sync=Ps4AudioOutClock"));

    // Another invalid config: zero nominal grain size.
    badCfg.ps4AudioConfig = dg::video::Ps4AudioOutClockConfig{};
    badCfg.ps4AudioConfig.nominalGrainFrames = 0;
    VideoService badSvc2(badCfg);
    badSvc2.setCatalog(fxBad.catalog);
    badError.clear();
    CHECK(!badSvc2.preload("0", &badError));
    CHECK(badSvc2.state() == VideoServiceState::Error);
    CHECK(containsText(badSvc2.lastError(), "nominalGrainFrames"));
    CHECK(memBad.attempts == 0);

    // An invalid PS4 clock config in a non-PS4 mode does not block preload.
    badCfg.audioSync = AudioSyncMode::None;
    VideoService okSvc(badCfg);
    okSvc.setCatalog(fxBad.catalog);
    badError.clear();
    CHECK_MSG(okSvc.preload("0", &badError), badError);
    CHECK(okSvc.state() == VideoServiceState::Ready);
    CHECK(okSvc.stop());
  }
}

// ---------------------------------------------------------------------------
// AudioSyncMode::External: caller-owned AudioClock; the service never mutates
// its playing/availability flags and only forwards onSeek().
// ---------------------------------------------------------------------------
void testExternalClockMode() {
  AudioClipFixture fx("audio_external");
  CHECK(fx.buildCatalog());
  CHECK(fx.writeClips());
  MemoryFrameUploader mem;

  // Missing external clock is rejected before resolving the movie.
  {
    VideoServiceConfig cfg;
    cfg.paths = fx.paths;
    cfg.backend = VideoBackendKind::HostDgfv;
    cfg.audioSync = AudioSyncMode::External;
    cfg.uploader = &mem;
    cfg.externalAudioClock = nullptr;
    VideoService svc(cfg);
    svc.setCatalog(fx.catalog);
    std::string error;
    CHECK(!svc.preload("0", &error));
    CHECK(svc.state() == VideoServiceState::Error);
    CHECK(containsText(svc.lastError(), "External audio sync mode"));
    CHECK(containsText(svc.lastError(), "externalAudioClock"));
    CHECK(svc.stats().preloads == 1);
    CHECK(svc.stats().preloadFailures == 1);
    CHECK(!svc.player().isOpen());
    CHECK(mem.attempts == 0);
  }

  FakeExternalClock ext;
  VideoServiceConfig cfg;
  cfg.paths = fx.paths;
  cfg.backend = VideoBackendKind::HostDgfv;
  cfg.audioSync = AudioSyncMode::External;
  cfg.uploader = &mem;
  cfg.externalAudioClock = &ext;
  VideoService svc(cfg);
  svc.setCatalog(fx.catalog);

  std::string error;
  CHECK_MSG(svc.preload("0", &error), error);
  CHECK(svc.state() == VideoServiceState::Ready);
  CHECK(svc.activeAudioClock() == &ext);
  CHECK(ext.seekCalls == 1);  // player open -> onSeek(0)
  CHECK(ext.lastSeekSeconds == 0.0);
  CHECK(!ext.playing_);  // service never fakes isPlaying
  CHECK(ext.available_);
  {
    const std::string report = svc.makeReport();
    CHECK(containsReportLine(report, "audio_sync=External"));
    CHECK(containsReportLine(report, "audio_clock=External"));
    CHECK(containsReportLine(report, "audio_clock_available=true"));
    CHECK(containsReportLine(report, "audio_clock_playing=false"));
    CHECK(containsReportLine(report, "audio_clock_media_time=0.000000"));
  }

  // Caller drives the clock: play() does not flip the external clock's
  // playing flag; the caller sets it alongside its audio backend.
  CHECK(svc.play(0.0));
  CHECK(!ext.playing_);
  ext.playing_ = true;
  ext.mediaTime_ = 0.15;
  VideoServiceUpdateResult r = svc.update(0.15);
  CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 1);
  CHECK_NEAR(r.positionSeconds, 0.15, 1e-9);
  CHECK(svc.stats().audioDrivenUpdates == 1);
  CHECK(svc.stats().wallDrivenUpdates == 0);

  // pause() does not mutate the external clock either; the d11 player simply
  // stops consuming it while paused. The caller pauses its own clock.
  CHECK(svc.pause());
  CHECK(ext.playing_);
  ext.playing_ = false;
  r = svc.update(0.2);
  CHECK(r.state == VideoServiceState::Paused);
  CHECK(!r.framePresented);
  CHECK_NEAR(r.positionSeconds, 0.15, 1e-9);

  // Resume and seek: the player forwards the seek to onSeek().
  CHECK(svc.play(0.0));
  ext.playing_ = true;
  CHECK(svc.seek(0.5));
  CHECK(ext.seekCalls == 2);
  CHECK(ext.lastSeekSeconds == 0.5);
  CHECK_NEAR(ext.mediaTime_, 0.5, 1e-12);
  r = svc.update(0.0);
  CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 5);
  CHECK_NEAR(r.positionSeconds, 0.5, 1e-9);
  CHECK(svc.stats().audioDrivenUpdates == 2);

  // Caller reports audio unavailable -> player falls back to wall clock.
  ext.available_ = false;
  ext.mediaTime_ = 0.5;  // frozen while unavailable
  r = svc.update(0.1);
  CHECK(r.player.clockSource == dg::video::ClockSource::Wall);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 6);
  CHECK_NEAR(r.positionSeconds, 0.6, 1e-9);
  CHECK(svc.stats().wallDrivenUpdates == 1);
  CHECK(svc.stats().audioDrivenUpdates == 2);
  CHECK(ext.seekCalls == 2);

  // setAudioAvailable() only records the flag for External; it never touches
  // the caller's clock.
  CHECK(svc.setAudioAvailable(false));
  CHECK(ext.available_ == false);
  CHECK(containsReportLine(svc.makeReport(), "audio_available=false"));
  CHECK(svc.setAudioAvailable(true));
  CHECK(containsReportLine(svc.makeReport(), "audio_available=true"));
  CHECK(ext.seekCalls == 2);

  // Caller makes the clock available again at 0.7 s -> audio master again.
  ext.available_ = true;
  ext.mediaTime_ = 0.7;
  r = svc.update(0.1);
  CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 7);
  CHECK_NEAR(r.positionSeconds, 0.7, 1e-9);
  CHECK(svc.stats().audioDrivenUpdates == 3);
  CHECK(svc.stats().wallDrivenUpdates == 1);

  // No-audio movie: no clock hook is installed and onSeek is not called.
  error.clear();
  CHECK_MSG(svc.preload("1", &error), error);
  CHECK(svc.state() == VideoServiceState::Ready);
  CHECK(!svc.hasAudioTrack());
  CHECK(svc.activeAudioClock() == nullptr);
  CHECK(ext.seekCalls == 2);
  CHECK(svc.play(0.0));
  r = svc.update(0.1);
  CHECK(r.player.clockSource == dg::video::ClockSource::Wall);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 1);
  CHECK_NEAR(r.positionSeconds, 0.1, 1e-9);
  CHECK(svc.stats().wallDrivenUpdates == 2);
  CHECK(svc.stats().audioDrivenUpdates == 3);
  {
    const std::string report = svc.makeReport();
    CHECK(containsReportLine(report, "audio_sync=External"));
    CHECK(containsReportLine(report, "audio_track=false"));
    CHECK(containsReportLine(report, "audio_clock=External"));
    CHECK(containsReportLine(report, "audio_clock_available=false"));
    CHECK(containsReportLine(report, "audio_clock_playing=false"));
  }
  CHECK(svc.stop());
}

}  // namespace

void runAudioModeTests() {
  testAudioSyncModeNames();
  testNoneMode();
  testAudioMasterMode();
  testHostAudioClockMode();
  testPs4AudioOutClockMode();
  testExternalClockMode();
}

}  // namespace dg::runtime::test
