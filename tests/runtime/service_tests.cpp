// r21 runtime video service tests: lifecycle, fades, looping, errors, renderer
// texture uploads and backend selection (synthetic DGFV clips only).
#include <cmath>
#include <filesystem>
#include <iostream>
#include <limits>
#include <memory>
#include <string>
#include <vector>

#include "test_harness.h"

namespace dg::runtime::test {
namespace {

constexpr double kPi = 3.14159265358979323846;

struct ClipFixture {
  TempDir dir;
  VideoPathConfig paths;
  MovieCatalog catalog;

  explicit ClipFixture(const std::string& tag) : dir(tag) {
    paths.app0Root = (dir.path() / "app0").string();
    paths.app0Mount = "/app0";
  }

  bool buildDefaultCatalog() {
    CompactMovieSpec a;
    a.filename = "T_EVENT_TEST_A.mp4";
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
    c.filename = "T_PLAYER_TEST_A.mp4";
    c.category = "Player";
    c.action = "transcode";
    c.hasAudio = true;

    return buildCompactCatalog({a, b, c}, &catalog, nullptr);
  }

  // DGFV clips at 8x8, 10 fps: movie_00 = 10 frames (1.0 s),
  // movie_01 = 4 frames (0.4 s, no audio in manifest),
  // movie_02 = 6 frames (0.6 s).
  std::string payloadPath(int index) const {
    return (dir.path() / "app0" / "movies" /
            ("movie_0" + std::to_string(index) + ".mp4"))
        .string();
  }

  bool writeClip(int index, uint32_t frames) const {
    return writeSyntheticDgfv(payloadPath(index), 8, 8, 10, 1, frames);
  }

  bool writeAllClips() const {
    return writeClip(0, 10) && writeClip(1, 4) && writeClip(2, 6);
  }
};

bool colorNear(const dg::render::Color& actual, const dg::render::Color& expected,
               int tolerance = 1) {
  const auto close = [tolerance](uint8_t a, uint8_t b) {
    const int diff = static_cast<int>(a) - static_cast<int>(b);
    return diff >= -tolerance && diff <= tolerance;
  };
  return close(actual.r, expected.r) && close(actual.g, expected.g) &&
         close(actual.b, expected.b) && close(actual.a, expected.a);
}

struct FakePs4State {
  std::string lastStreamUri;
  uint32_t lastReadFrame = 0;
  int openCalls = 0;
  int closeCalls = 0;
  int readCalls = 0;
  uint32_t frameCount = 6;
};

class FakePs4DecodeHook final : public dg::video::Ps4VideoDecodeHook {
 public:
  explicit FakePs4DecodeHook(std::shared_ptr<FakePs4State> state)
      : state_(std::move(state)) {}

  dg::video::Ps4DecodeCapabilities queryCapabilities() const override {
    dg::video::Ps4DecodeCapabilities caps;
    caps.softwareDecodeAvailable = true;
    caps.supportsSeek = true;
    caps.outputsRgba8 = true;
    caps.detail = "fake host decode hook";
    return caps;
  }

  bool open(const dg::video::Ps4DecoderConfig& config,
            dg::video::VideoInfo* outInfo, std::string* error) override {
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
    info_.format = dg::video::PixelFormat::Rgba8;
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
  const dg::video::VideoInfo& info() const override { return info_; }
  const char* backendName() const noexcept override { return "fake-ps4-hook"; }

 private:
  std::shared_ptr<FakePs4State> state_;
  bool open_ = false;
  dg::video::VideoInfo info_;
};

void testLifecycleBasics() {
  ClipFixture fx("life");
  CHECK(fx.buildDefaultCatalog());
  CHECK(fx.writeAllClips());

  // --- Manifest loading through VideoService ------------------------------
  {
    MemoryFrameUploader mem;
    VideoServiceConfig cfg;
    cfg.uploader = &mem;
    cfg.audioSync = AudioSyncMode::None;
    cfg.paths = fx.paths;
    VideoService svc(cfg);
    CHECK(!svc.hasCatalog());
    CHECK(svc.catalog().size() == 0);

    ManifestValidationReport report;
    std::string error;
    CHECK_MSG(svc.loadManifest(DG_PREPARED_MANIFEST_PATH, &report, &error),
              error);
    CHECK(report.ok);
    CHECK(report.videosChecked == 85);
    CHECK(svc.hasCatalog());
    CHECK(svc.catalog().size() == 85);
    CHECK(svc.catalog().find("T_EVENT_010_090.mp4") != nullptr);
    CHECK(svc.catalog().categoryCounts().at("Fam") == 54);

    // Failed manifest load keeps the previous catalog.
    ManifestValidationReport badReport;
    std::string badError;
    CHECK(!svc.loadManifest(DG_PREPARED_MANIFEST_PATH ".missing", &badReport,
                            &badError));
    CHECK(!badReport.ok);
    CHECK(containsText(badError, "failed to open"));
    CHECK(!svc.lastError().empty());
    CHECK(svc.catalog().size() == 85);
  }

  // --- Preload / play / pause / seek / end / replay / stop -----------------
  MemoryFrameUploader mem;
  VideoServiceConfig cfg;
  cfg.paths = fx.paths;
  cfg.backend = VideoBackendKind::Auto;  // host -> HostSource
  cfg.audioSync = AudioSyncMode::None;
  cfg.uploader = &mem;
  cfg.defaultPlayback.autoplay = true;  // must be ignored by preload()
  VideoService svc(cfg);
  svc.setCatalog(fx.catalog);

  // Idle service: no-ops and update() is inactive.
  CHECK(svc.state() == VideoServiceState::Idle);
  CHECK(!svc.isActive());
  CHECK(!svc.isPlaying());
  CHECK(!svc.isFading());
  CHECK(!svc.isPreloaded());
  CHECK(svc.opacity() == 0.0);
  CHECK(svc.textureId() == dg::render::kInvalidTexture);
  CHECK(!svc.play());
  CHECK(!svc.pause());
  CHECK(!svc.stop());
  CHECK(!svc.fadeOut(0.1));
  CHECK(!svc.seek(0.1));
  CHECK(!svc.setLooping(true));
  CHECK(!svc.setLoopCount(1));
  CHECK(!svc.setPlaybackRate(2.0));
  CHECK(svc.setAudioAvailable(true));
  CHECK(svc.currentMovie() == nullptr);
  CHECK(svc.currentUri().empty());
  CHECK(svc.currentKey().empty());
  {
    VideoServiceUpdateResult r = svc.update(0.016);
    CHECK(!r.active);
    CHECK(!r.stateChanged);
    CHECK(r.previousState == VideoServiceState::Idle);
    CHECK(r.state == VideoServiceState::Idle);
    CHECK(r.opacity == 0.0);
    CHECK(r.frameIndex == dg::video::VideoPlayer::kInvalidFrame);
    CHECK(r.textureId == dg::render::kInvalidTexture);
    CHECK(svc.stats().updates == 1);
    CHECK(svc.stats().activeUpdates == 0);
  }

  // Preload by original filename.
  std::string error;
  CHECK_MSG(svc.preload("T_EVENT_TEST_A.mp4", &error), error);
  CHECK(svc.state() == VideoServiceState::Ready);
  CHECK(svc.isActive());
  CHECK(svc.isPreloaded());
  CHECK(!svc.isPlaying());
  CHECK(!svc.isFading());
  CHECK(svc.opacity() == 0.0);
  CHECK(svc.currentKey() == "T_EVENT_TEST_A.mp4");
  CHECK(svc.currentMovie() != nullptr);
  if (svc.currentMovie() != nullptr) {
    CHECK(svc.currentMovie()->index == 0);
    CHECK(svc.currentMovie()->category == "Event");
    CHECK(svc.currentMovie()->logicalId ==
          "/Game/Bacchus/Movie/Event/T_EVENT_TEST_A");
  }
  CHECK(svc.currentPath().ok);
  CHECK(svc.currentPath().exists);
  CHECK(svc.currentPath().relativePath == "movies/movie_00.mp4");
  CHECK(svc.currentPath().app0Path == "/app0/movies/movie_00.mp4");
  CHECK(containsText(svc.currentPath().filesystemPath,
                     "/movies/movie_00.mp4"));
  CHECK(svc.currentUri() == svc.currentPath().filesystemPath);
  CHECK(std::string(svc.player().backendName()) == "host-dgfv");
  CHECK(svc.player().state() == dg::video::PlaybackState::Paused);
  CHECK(svc.player().isOpen());
  CHECK(svc.stats().preloads == 1);
  CHECK(svc.stats().preloadFailures == 0);
  CHECK(svc.stats().framesPresented == 1);
  CHECK(svc.stats().lastFrameIndex == 0);
  CHECK(mem.uploadCount == 1);
  CHECK(mem.closedCount == 0);
  CHECK(mem.lastFrameIndex == 0);
  CHECK(mem.width == 8 && mem.height == 8);
  CHECK(mem.frameIndices.size() == 1 && mem.frameIndices[0] == 0);
  CHECK(mem.pixels.size() == 8 * 8 * 4);
  CHECK(mem.pixels[0] == frameColor(0).r && mem.pixels[1] == frameColor(0).g &&
        mem.pixels[2] == frameColor(0).b && mem.pixels[3] == frameColor(0).a);
  CHECK(svc.videoInfo().width == 8 && svc.videoInfo().height == 8);
  CHECK(svc.videoInfo().frameCount == 10);
  CHECK_NEAR(svc.videoInfo().fps, 10.0, 1e-9);
  CHECK_NEAR(svc.durationSeconds(), 1.0, 1e-9);
  CHECK_NEAR(svc.positionSeconds(), 0.0, 1e-9);
  CHECK(svc.currentFrameIndex() == 0);
  CHECK(svc.textureId() == dg::render::kInvalidTexture);
  CHECK(svc.hasAudioTrack());
  CHECK(svc.activeAudioClock() == nullptr);
  CHECK(svc.playbackOptions().autoplay == false);
  // Ready: pause is invalid; seek is allowed while open and queues a frame
  // upload for the next update (even with dt = 0 while paused).
  CHECK(!svc.pause());
  CHECK(svc.seek(0.5));
  CHECK(svc.state() == VideoServiceState::Ready);
  CHECK(svc.stats().seeks == 1);
  CHECK_NEAR(svc.positionSeconds(), 0.5, 1e-9);
  CHECK(svc.currentFrameIndex() == dg::video::VideoPlayer::kInvalidFrame);
  {
    VideoServiceUpdateResult sr = svc.update(0.0);
    CHECK(sr.framePresented);
    CHECK(sr.frameIndex == 5);
    CHECK_NEAR(sr.positionSeconds, 0.5, 1e-6);
    CHECK(mem.lastFrameIndex == 5);
  }

  // Ready fade-out (from opacity 0) with stopAfter stops immediately after
  // the fade completes.
  {
    const int closedBefore = mem.closedCount;
    CHECK(svc.fadeOut(0.4, true));
    CHECK(svc.state() == VideoServiceState::FadingOut);
    VideoServiceUpdateResult r = svc.update(0.2);
    CHECK(!r.fadeOutCompleted);
    CHECK(r.state == VideoServiceState::FadingOut);
    CHECK(r.opacity == 0.0);
    r = svc.update(0.2);
    CHECK(r.fadeOutCompleted);
    CHECK(r.stoppedAfterFadeOut);
    CHECK(r.state == VideoServiceState::Idle);
    CHECK(svc.state() == VideoServiceState::Idle);
    CHECK(svc.opacity() == 0.0);
    CHECK(svc.currentMovie() == nullptr);
    CHECK(mem.closedCount == closedBefore + 1);
    CHECK(svc.stats().fadeOutStarts == 1);
    CHECK(svc.stats().fadeOutCompletes == 1);
    CHECK(svc.stats().stoppedAfterFadeOuts == 1);
  }

  // Preload again with seek/pause/play/end sequence.
  mem.reset();
  error.clear();
  CHECK_MSG(svc.preload("T_EVENT_TEST_A.mp4", &error), error);
  CHECK(svc.state() == VideoServiceState::Ready);
  CHECK(mem.uploadCount == 1);
  CHECK(mem.frameIndices.size() == 1 && mem.frameIndices[0] == 0);

  CHECK(svc.play(0.0));
  CHECK(svc.state() == VideoServiceState::Playing);
  CHECK(svc.opacity() == 1.0);
  CHECK(svc.isPlaying());
  CHECK(svc.player().state() == dg::video::PlaybackState::Playing);
  CHECK(svc.stats().playCalls == 1);

  VideoServiceUpdateResult r = svc.update(0.15);
  CHECK(r.active);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 1);
  CHECK(r.player.framePresented);
  CHECK(r.player.frameIndex == 1);
  CHECK(r.player.clockSource == dg::video::ClockSource::Wall);
  CHECK(r.state == VideoServiceState::Playing);
  CHECK(!r.stateChanged);
  CHECK_NEAR(r.positionSeconds, 0.15, 1e-6);
  CHECK_NEAR(r.durationSeconds, 1.0, 1e-6);
  CHECK(r.opacity == 1.0);
  CHECK(r.textureId == dg::render::kInvalidTexture);
  CHECK(mem.uploadCount == 2);
  CHECK(mem.lastFrameIndex == 1);
  CHECK(mem.pixels[0] == frameColor(1).r &&
        mem.pixels[1] == frameColor(1).g &&
        mem.pixels[2] == frameColor(1).b);
  CHECK(svc.stats().framesPresented == 4);
  CHECK(svc.stats().lastFrameIndex == 1);
  CHECK(svc.stats().wallDrivenUpdates == 1);
  CHECK(svc.stats().audioDrivenUpdates == 0);

  // 0.04 s does not cross the next 10 fps frame boundary (0.19 s).
  r = svc.update(0.04);
  CHECK(!r.framePresented);
  CHECK(!r.player.framePresented);
  CHECK(r.frameIndex == 1);
  CHECK_NEAR(r.positionSeconds, 0.19, 1e-6);
  CHECK(mem.uploadCount == 2);
  // 0.02 s more -> 0.21 s -> frame 2.
  r = svc.update(0.02);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 2);
  CHECK_NEAR(r.positionSeconds, 0.21, 1e-6);
  CHECK(mem.uploadCount == 3);
  CHECK(mem.lastFrameIndex == 2);

  // Pause freezes playback; update() while paused still counts active.
  CHECK(svc.pause());
  CHECK(svc.state() == VideoServiceState::Paused);
  CHECK(svc.opacity() == 1.0);
  CHECK(!svc.isPlaying());
  CHECK(svc.player().state() == dg::video::PlaybackState::Paused);
  CHECK(svc.stats().pauseCalls == 1);
  r = svc.update(0.5);
  CHECK(r.active);
  CHECK(!r.framePresented);
  CHECK(r.frameIndex == 2);
  CHECK(r.state == VideoServiceState::Paused);
  CHECK_NEAR(r.positionSeconds, 0.21, 1e-6);
  CHECK(mem.uploadCount == 3);
  CHECK(svc.pause());  // no-op, still true
  CHECK(svc.stats().pauseCalls == 2);

  // Resume.
  CHECK(svc.play(0.0));
  CHECK(svc.state() == VideoServiceState::Playing);
  CHECK(svc.stats().playCalls == 2);
  r = svc.update(0.04);
  CHECK_NEAR(r.positionSeconds, 0.25, 1e-6);
  CHECK(!r.framePresented);
  CHECK(r.frameIndex == 2);
  r = svc.update(0.06);
  CHECK_NEAR(r.positionSeconds, 0.31, 1e-6);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 3);
  CHECK(mem.lastFrameIndex == 3);

  // Seek while playing: target frame uploads on the next update.
  CHECK(svc.seek(0.7));
  CHECK(svc.stats().seeks == 2);
  r = svc.update(0.0);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 7);
  CHECK_NEAR(r.positionSeconds, 0.7, 1e-6);
  CHECK(mem.lastFrameIndex == 7);
  // Out-of-range seek is clamped to [0, duration].
  CHECK(svc.seek(-5.0));
  r = svc.update(0.0);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 0);
  CHECK_NEAR(r.positionSeconds, 0.0, 1e-6);
  CHECK(svc.seek(0.9));
  r = svc.update(0.0);
  CHECK(r.frameIndex == 9);

  // Reach the end.
  const uint64_t uploadsBeforeEnd = mem.uploadCount;
  r = svc.update(0.2);
  CHECK(r.ended);
  CHECK(r.player.ended);
  CHECK(r.state == VideoServiceState::Ended);
  CHECK(r.stateChanged);
  CHECK(r.previousState == VideoServiceState::Playing);
  CHECK(svc.state() == VideoServiceState::Ended);
  CHECK(svc.opacity() == 1.0);
  CHECK(!svc.isPlaying());
  CHECK(svc.stats().ends == 1);
  CHECK(r.frameIndex == 9);
  CHECK(mem.uploadCount == uploadsBeforeEnd);
  // Repeated update in Ended must not report the end again.
  r = svc.update(0.2);
  CHECK(!r.ended);
  CHECK(r.state == VideoServiceState::Ended);
  CHECK(svc.stats().ends == 1);
  CHECK(!svc.pause());
  CHECK(!svc.fadeOut(0.2));
  CHECK(!svc.play(std::numeric_limits<double>::quiet_NaN()));
  CHECK(!svc.play(-2.0));
  CHECK(!svc.play(std::numeric_limits<double>::infinity()));
  CHECK(svc.stats().playCalls == 2);

  // Replay from Ended restarts at t=0 with a fresh loop allowance.
  CHECK(svc.play(0.0));
  CHECK(svc.state() == VideoServiceState::Playing);
  CHECK(svc.stats().playCalls == 3);
  CHECK(svc.player().state() == dg::video::PlaybackState::Playing);
  CHECK_NEAR(svc.positionSeconds(), 0.0, 1e-9);
  r = svc.update(0.05);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 0);
  CHECK_NEAR(r.positionSeconds, 0.05, 1e-6);
  r = svc.update(0.95);
  CHECK(r.ended);
  CHECK(r.state == VideoServiceState::Ended);
  CHECK(svc.stats().ends == 2);

  // Seek out of Ended returns to Paused and uploads the target frame.
  CHECK(svc.seek(0.5));
  CHECK(svc.state() == VideoServiceState::Paused);
  CHECK(svc.opacity() == 1.0);
  CHECK(svc.stats().seeks == 5);
  CHECK(svc.player().state() == dg::video::PlaybackState::Paused);
  r = svc.update(0.0);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 5);
  CHECK(r.state == VideoServiceState::Paused);
  CHECK_NEAR(r.positionSeconds, 0.5, 1e-6);
  r = svc.update(0.2);
  CHECK(!r.framePresented);
  CHECK_NEAR(r.positionSeconds, 0.5, 1e-6);
  CHECK(svc.play(0.0));
  r = svc.update(0.1);
  CHECK(r.framePresented);
  CHECK(r.frameIndex == 6);
  CHECK_NEAR(r.positionSeconds, 0.6, 1e-6);

  // Stop releases everything and returns to Idle.
  const int closedBeforeStop = mem.closedCount;
  CHECK(svc.stop());
  CHECK(svc.state() == VideoServiceState::Idle);
  CHECK(svc.opacity() == 0.0);
  CHECK(!svc.isActive());
  CHECK(!svc.player().isOpen());
  CHECK(svc.player().state() == dg::video::PlaybackState::Closed);
  CHECK(mem.closedCount == closedBeforeStop + 1);
  CHECK(svc.currentMovie() == nullptr);
  CHECK(svc.currentKey().empty());
  CHECK(svc.currentPath().ok == false);
  CHECK(svc.currentUri().empty());
  CHECK(!svc.hasAudioTrack());
  CHECK(svc.stats().stopCalls == 1);
  CHECK(!svc.stop());
  CHECK(!svc.play());
  CHECK(!svc.pause());
  CHECK(!svc.fadeOut(0.1));
  CHECK(!svc.seek(0.1));
  CHECK(!svc.setLooping(true));
  CHECK(!svc.setLoopCount(1));
  CHECK(!svc.setPlaybackRate(2.0));
  r = svc.update(0.016);
  CHECK(!r.active);
  CHECK(r.state == VideoServiceState::Idle);

  // Deterministic report snapshots at Idle and Ready.
  const std::string idleReport = svc.makeReport();
  CHECK(idleReport == svc.makeReport());
  CHECK(containsText(idleReport, "state=Idle\n"));
  CHECK(containsText(idleReport, "active=false\n"));
  CHECK(containsText(idleReport, "opacity=0.000000\n"));
  CHECK(containsText(idleReport, "audio_sync=None\n"));
  CHECK(containsText(idleReport, "uploader=injected\n"));
  CHECK(containsText(idleReport, "texture_id=0\n"));
  CHECK(containsText(idleReport, "stats.preloads=2\n"));
  CHECK(containsText(idleReport, "last_error=\n"));

  CHECK(svc.preload("1", &error));
  const std::string readyReport = svc.makeReport();
  CHECK(readyReport == svc.makeReport());
  CHECK(containsText(readyReport, "state=Ready\n"));
  CHECK(containsText(readyReport, "active=true\n"));
  CHECK(containsText(readyReport, "playing=false\n"));
  CHECK(containsText(readyReport, "fading=false\n"));
  CHECK(containsText(readyReport, "movie_key=1\n"));
  CHECK(containsText(readyReport, "movie_index=1\n"));
  CHECK(containsText(readyReport, "movie_filename=T_FAM_RULE_CUTIN.mp4\n"));
  CHECK(containsText(readyReport, "movie_category=Fam\n"));
  CHECK(containsText(readyReport,
                     "movie_logical_id=/Game/Bacchus/Movie/Fam/"
                     "T_FAM_RULE_CUTIN\n"));
  CHECK(containsText(readyReport, "movie_output_relpath=movies/movie_01.mp4\n"));
  CHECK(containsText(readyReport, "movie_app0_path=/app0/movies/movie_01.mp4\n"));
  CHECK(containsText(readyReport, "source_uri="));
  CHECK(containsText(readyReport, "backend=host-dgfv\n"));
  CHECK(containsText(readyReport, "audio_track=false\n"));
  CHECK(containsText(readyReport, "player_state=paused\n"));
  CHECK(containsText(readyReport, "player_info=8x8@10.000000 frames=4\n"));
  CHECK(containsText(readyReport, "duration_seconds=0.400000\n"));
}

void testFadeAndLoop() {
  // --- Fade-in defaults, linear envelope ------------------------------------
  {
    ClipFixture fx("fadein");
    CHECK(fx.buildDefaultCatalog());
    CHECK(fx.writeAllClips());
    MemoryFrameUploader mem;
    VideoServiceConfig cfg;
    cfg.paths = fx.paths;
    cfg.backend = VideoBackendKind::HostDgfv;
    cfg.audioSync = AudioSyncMode::None;
    cfg.uploader = &mem;
    cfg.defaultFadeInSeconds = 0.4;
    VideoService svc(cfg);
    svc.setCatalog(fx.catalog);

    CHECK(svc.preload("0"));
    CHECK(svc.play(-1.0));  // uses defaultFadeInSeconds = 0.4
    CHECK(svc.state() == VideoServiceState::FadingIn);
    CHECK(svc.isFading());
    CHECK(svc.isPlaying());
    CHECK(svc.opacity() == 0.0);
    CHECK(svc.stats().fadeInStarts == 1);
    CHECK(svc.stats().playCalls == 1);

    VideoServiceUpdateResult r = svc.update(0.1);
    CHECK(r.state == VideoServiceState::FadingIn);
    CHECK(!r.fadeInCompleted);
    CHECK_NEAR(r.opacity, 0.25, 1e-6);
    CHECK(r.framePresented);
    CHECK(r.frameIndex == 1);
    CHECK_NEAR(r.positionSeconds, 0.1, 1e-6);

    r = svc.update(0.1);
    CHECK_NEAR(r.opacity, 0.5, 1e-6);
    CHECK(r.state == VideoServiceState::FadingIn);

    r = svc.update(0.2);
    CHECK(r.fadeInCompleted);
    CHECK(r.state == VideoServiceState::Playing);
    CHECK(r.stateChanged);
    CHECK(r.previousState == VideoServiceState::FadingIn);
    CHECK(r.opacity == 1.0);
    CHECK_NEAR(r.positionSeconds, 0.4, 1e-6);
    CHECK(svc.state() == VideoServiceState::Playing);
    CHECK(svc.opacity() == 1.0);
    CHECK(svc.stats().fadeInCompletes == 1);

    // Seek back to 0 and pause: frame 0 uploads on the next update.
    CHECK(svc.seek(0.0));
    CHECK(svc.pause());
    CHECK(svc.state() == VideoServiceState::Paused);
    CHECK(svc.opacity() == 1.0);
    VideoServiceUpdateResult pr = svc.update(0.0);
    CHECK(pr.framePresented);
    CHECK(pr.frameIndex == 0);
  }

  // Actually exercise pause mid-fade (above already paused successfully).
  {
    ClipFixture fx("fadepause");
    CHECK(fx.buildDefaultCatalog());
    CHECK(fx.writeAllClips());
    MemoryFrameUploader mem;
    VideoServiceConfig cfg;
    cfg.paths = fx.paths;
    cfg.backend = VideoBackendKind::HostDgfv;
    cfg.audioSync = AudioSyncMode::None;
    cfg.uploader = &mem;
    cfg.defaultFadeInSeconds = 0.0;  // play() with no args starts immediately
    VideoService svc(cfg);
    svc.setCatalog(fx.catalog);

    CHECK(svc.preload("0"));
    CHECK(svc.play());
    CHECK(svc.state() == VideoServiceState::Playing);
    CHECK(svc.opacity() == 1.0);
    CHECK(svc.stats().fadeInStarts == 0);

    CHECK(svc.stop());
    CHECK(svc.preload("0"));
    CHECK(svc.play(0.5));
    CHECK(svc.state() == VideoServiceState::FadingIn);
    VideoServiceUpdateResult r = svc.update(0.25);
    CHECK_NEAR(r.opacity, 0.5, 1e-6);
    CHECK(svc.pause());
    CHECK(svc.state() == VideoServiceState::Paused);
    CHECK(svc.opacity() == 1.0);
    CHECK(!svc.isFading());
    CHECK(svc.stats().fadeInCompletes == 0);
    r = svc.update(0.25);
    CHECK(r.state == VideoServiceState::Paused);
    CHECK(r.opacity == 1.0);
    CHECK(!r.framePresented);
    CHECK_NEAR(r.positionSeconds, 0.25, 1e-6);

    // play(fade=0) from FadingOut cancels the fade-out.
    CHECK(svc.stop());
    CHECK(svc.preload("0"));
    CHECK(svc.play(0.0));
    CHECK(svc.update(0.1).positionSeconds > 0.0);
    CHECK(svc.fadeOut(1.0, true));
    CHECK(svc.state() == VideoServiceState::FadingOut);
    r = svc.update(0.2);
    CHECK_NEAR(r.opacity, 0.8, 1e-6);
    CHECK(svc.play(0.0));
    CHECK(svc.state() == VideoServiceState::Playing);
    CHECK(svc.opacity() == 1.0);
    CHECK(!svc.isFading());
    r = svc.update(0.1);
    CHECK_NEAR(r.positionSeconds, 0.4, 1e-6);
    CHECK(r.frameIndex == 4);
    CHECK(svc.stats().fadeOutCompletes == 0);
    CHECK(svc.stats().fadeOutStarts == 1);
  }

  // --- Fade-out: stopAfter false/true, retarget, paused, immediate ----------
  {
    ClipFixture fx("fadeout");
    CHECK(fx.buildDefaultCatalog());
    CHECK(fx.writeAllClips());
    MemoryFrameUploader mem;
    VideoServiceConfig cfg;
    cfg.paths = fx.paths;
    cfg.backend = VideoBackendKind::HostDgfv;
    cfg.audioSync = AudioSyncMode::None;
    cfg.uploader = &mem;
    VideoService svc(cfg);
    svc.setCatalog(fx.catalog);

    // (a) stopAfter=false while playing: playback continues, opacity hits 0.
    CHECK(svc.preload("0"));
    CHECK(svc.play(0.0));
    VideoServiceUpdateResult r = svc.update(0.1);
    CHECK(r.frameIndex == 1);
    CHECK(svc.fadeOut(0.4, false));
    CHECK(svc.state() == VideoServiceState::FadingOut);
    CHECK(svc.isFading());
    CHECK(svc.isPlaying());
    CHECK(svc.opacity() == 1.0);
    CHECK(svc.stats().fadeOutStarts == 1);
    r = svc.update(0.2);
    CHECK_NEAR(r.opacity, 0.5, 1e-6);
    CHECK(r.state == VideoServiceState::FadingOut);
    CHECK(!r.fadeOutCompleted);
    CHECK(r.framePresented);
    CHECK(r.frameIndex == 3);
    r = svc.update(0.2);
    CHECK(r.fadeOutCompleted);
    CHECK(!r.stoppedAfterFadeOut);
    CHECK(r.opacity == 0.0);
    CHECK(r.state == VideoServiceState::Playing);
    CHECK(r.stateChanged);
    CHECK(r.frameIndex == 5);
    CHECK(svc.state() == VideoServiceState::Playing);
    CHECK(svc.isPlaying());
    CHECK(!svc.isFading());
    CHECK(svc.stats().fadeOutCompletes == 1);
    CHECK(svc.stats().stoppedAfterFadeOuts == 0);
    r = svc.update(0.1);
    CHECK(r.opacity == 0.0);
    CHECK(r.frameIndex == 6);
    CHECK(r.state == VideoServiceState::Playing);

    // (b) stopAfter=true: fade completes then the player closes -> Idle.
    // Restore opacity to 1 first (part (a) left the movie at opacity 0).
    CHECK(svc.play(0.0));
    CHECK(svc.opacity() == 1.0);
    const int closedBefore = mem.closedCount;
    CHECK(svc.fadeOut(0.3, true));
    CHECK(svc.state() == VideoServiceState::FadingOut);
    r = svc.update(0.15);
    CHECK_NEAR(r.opacity, 0.5, 1e-6);
    CHECK(r.state == VideoServiceState::FadingOut);
    r = svc.update(0.15);
    CHECK(r.fadeOutCompleted);
    CHECK(r.stoppedAfterFadeOut);
    CHECK(r.opacity == 0.0);
    CHECK(r.state == VideoServiceState::Idle);
    CHECK(svc.state() == VideoServiceState::Idle);
    CHECK(!svc.isActive());
    CHECK(svc.currentMovie() == nullptr);
    CHECK(mem.closedCount == closedBefore + 1);
    CHECK(svc.stats().stoppedAfterFadeOuts == 1);
    CHECK(!svc.fadeOut(0.1));

    // (c) Retarget while FadingOut does not double-count starts.
    CHECK(svc.preload("0"));
    CHECK(svc.play(0.0));
    CHECK(svc.update(0.1).frameIndex == 1);
    CHECK(svc.fadeOut(1.0, false));
    r = svc.update(0.2);
    CHECK_NEAR(r.opacity, 0.8, 1e-6);
    const uint64_t startsBeforeRetarget = svc.stats().fadeOutStarts;
    CHECK(svc.fadeOut(0.2, false));
    CHECK(svc.state() == VideoServiceState::FadingOut);
    CHECK(svc.stats().fadeOutStarts == startsBeforeRetarget);
    r = svc.update(0.1);
    CHECK_NEAR(r.opacity, 0.4, 1e-6);
    CHECK(r.state == VideoServiceState::FadingOut);
    r = svc.update(0.1);
    CHECK(r.fadeOutCompleted);
    CHECK(r.opacity == 0.0);
    CHECK(r.state == VideoServiceState::Playing);
    CHECK(svc.stats().fadeOutCompletes == 3);

    // (d) Fade-out while paused: envelope advances, player timeline frozen.
    CHECK(svc.stop());
    CHECK(svc.preload("0"));
    CHECK(svc.play(0.0));
    CHECK(svc.update(0.1).frameIndex == 1);
    CHECK(svc.pause());
    CHECK(svc.state() == VideoServiceState::Paused);
    CHECK(svc.fadeOut(0.4, false));
    CHECK(svc.state() == VideoServiceState::FadingOut);
    CHECK(!svc.isPlaying());
    r = svc.update(0.2);
    CHECK_NEAR(r.opacity, 0.5, 1e-6);
    CHECK(r.state == VideoServiceState::FadingOut);
    CHECK_NEAR(r.positionSeconds, 0.1, 1e-6);
    CHECK(!r.framePresented);
    r = svc.update(0.2);
    CHECK(r.fadeOutCompleted);
    CHECK(r.opacity == 0.0);
    CHECK(r.state == VideoServiceState::Paused);
    CHECK(svc.state() == VideoServiceState::Paused);
    CHECK(svc.opacity() == 0.0);
    r = svc.update(0.1);
    CHECK_NEAR(r.positionSeconds, 0.1, 1e-6);
    CHECK(r.opacity == 0.0);

    // (e) Immediate fadeOut(0.0, true) stops without needing an update.
    CHECK(svc.stop());
    CHECK(svc.preload("0"));
    CHECK(svc.play(0.0));
    CHECK(svc.update(0.1).frameIndex == 1);
    const int closedBeforeZero = mem.closedCount;
    const uint64_t completesBeforeZero = svc.stats().fadeOutCompletes;
    CHECK(svc.fadeOut(0.0, true));
    CHECK(svc.state() == VideoServiceState::Idle);
    CHECK(svc.opacity() == 0.0);
    CHECK(mem.closedCount == closedBeforeZero + 1);
    CHECK(svc.stats().fadeOutCompletes == completesBeforeZero + 1);
    CHECK(svc.stats().stoppedAfterFadeOuts == 2);

    // (f) Immediate fadeOut(0.0, false) keeps the movie active at opacity 0.
    CHECK(svc.preload("0"));
    CHECK(svc.play(0.0));
    CHECK(svc.update(0.1).frameIndex == 1);
    const uint64_t completesBeforeZeroKeep = svc.stats().fadeOutCompletes;
    CHECK(svc.fadeOut(0.0, false));
    CHECK(svc.state() == VideoServiceState::Playing);
    CHECK(svc.opacity() == 0.0);
    CHECK(svc.isPlaying());
    CHECK(svc.stats().fadeOutCompletes == completesBeforeZeroKeep + 1);
    CHECK(!svc.fadeOut(-1.0));
    CHECK(!svc.fadeOut(std::numeric_limits<double>::quiet_NaN()));
    CHECK(!svc.fadeOut(std::numeric_limits<double>::infinity()));

    // (g) play() from FadingOut restarts a paused player.
    CHECK(svc.stop());
    CHECK(svc.preload("0"));
    CHECK(svc.play(0.0));
    CHECK(svc.update(0.1).frameIndex == 1);
    CHECK(svc.pause());
    CHECK(svc.fadeOut(1.0, true));
    r = svc.update(0.2);
    CHECK_NEAR(r.opacity, 0.8, 1e-6);
    CHECK(r.state == VideoServiceState::FadingOut);
    CHECK(svc.play(0.0));
    CHECK(svc.state() == VideoServiceState::Playing);
    CHECK(svc.isPlaying());
    CHECK(svc.opacity() == 1.0);
    r = svc.update(0.1);
    CHECK(r.framePresented);
    CHECK_NEAR(r.positionSeconds, 0.2, 1e-6);

    // (h) End of stream during a fade-in holds the final frame at opacity 1.
    CHECK(svc.stop());
    CHECK(svc.preload("0"));
    CHECK(svc.play(1.5));
    r = svc.update(0.5);
    CHECK(r.state == VideoServiceState::FadingIn);
    CHECK_NEAR(r.opacity, 1.0 / 3.0, 1e-6);
    r = svc.update(0.6);
    CHECK(r.ended);
    CHECK(r.state == VideoServiceState::Ended);
    CHECK(r.opacity == 1.0);
    CHECK(svc.state() == VideoServiceState::Ended);
    CHECK(svc.stats().fadeInCompletes == 0);
    CHECK(!svc.fadeOut(0.1));

    // (i) End during fade-out with stopAfter=false -> fade completes to Ended.
    CHECK(svc.stop());
    CHECK(svc.preload("0"));
    CHECK(svc.play(0.0));
    CHECK(svc.update(0.1).frameIndex == 1);
    CHECK(svc.fadeOut(1.0, false));
    r = svc.update(0.95);
    CHECK(r.ended);
    CHECK(r.state == VideoServiceState::FadingOut);
    CHECK_NEAR(r.opacity, 0.05, 1e-6);
    r = svc.update(0.1);
    CHECK(r.fadeOutCompleted);
    CHECK(!r.ended);
    CHECK(r.state == VideoServiceState::Ended);
    CHECK(r.opacity == 0.0);
    CHECK(svc.state() == VideoServiceState::Ended);

    // (j) End during fade-out with stopAfter=true -> Idle before end is seen.
    CHECK(svc.stop());
    CHECK(svc.preload("0"));
    CHECK(svc.play(0.0));
    CHECK(svc.update(0.2).frameIndex == 2);
    CHECK(svc.fadeOut(0.3, true));
    r = svc.update(0.25);
    CHECK(r.state == VideoServiceState::FadingOut);
    CHECK(!r.ended);
    r = svc.update(0.1);
    CHECK(!r.ended);
    CHECK(r.fadeOutCompleted);
    CHECK(r.stoppedAfterFadeOut);
    CHECK(r.state == VideoServiceState::Idle);
  }

  // --- Looping, loop counts, playback rate, invalid delta handling ---------
  {
    ClipFixture fx("loop");
    CHECK(fx.buildDefaultCatalog());
    CHECK(fx.writeAllClips());
    MemoryFrameUploader mem;
    VideoServiceConfig cfg;
    cfg.paths = fx.paths;
    cfg.backend = VideoBackendKind::HostDgfv;
    cfg.audioSync = AudioSyncMode::None;
    cfg.uploader = &mem;
    VideoService svc(cfg);
    svc.setCatalog(fx.catalog);

    CHECK(svc.preload("0"));
    CHECK(svc.setLooping(true));
    CHECK(svc.playbackOptions().loopCount == -1);
    CHECK(svc.play(0.0));
    VideoServiceUpdateResult r = svc.update(0.5);
    CHECK(r.frameIndex == 5);
    CHECK(!r.player.looped);
    CHECK_NEAR(r.positionSeconds, 0.5, 1e-6);
    r = svc.update(0.7);
    CHECK(r.player.looped);
    CHECK(r.player.loopsCrossed == 1);
    CHECK(r.framePresented);
    CHECK(r.frameIndex == 2);
    CHECK(r.state == VideoServiceState::Playing);
    CHECK_NEAR(r.positionSeconds, 0.2, 1e-6);
    CHECK(svc.stats().loops == 1);
    r = svc.update(1.0);
    CHECK(r.player.looped);
    CHECK(r.state == VideoServiceState::Playing);
    CHECK_NEAR(r.positionSeconds, 0.2, 1e-6);
    CHECK(svc.stats().loops == 2);
    CHECK(svc.setLooping(false));
    CHECK(svc.playbackOptions().loopCount == 0);

    // Finite loop count: loopCount=1 -> two playthroughs (2.0 s).
    CHECK(svc.stop());
    CHECK(svc.preload("0"));
    CHECK(svc.setLoopCount(1));
    CHECK(svc.playbackOptions().loopCount == 1);
    CHECK(svc.play(0.0));
    r = svc.update(0.9);
    CHECK(r.frameIndex == 9);
    CHECK(r.state == VideoServiceState::Playing);
    r = svc.update(0.3);
    CHECK(r.player.looped);
    CHECK(r.frameIndex == 2);
    CHECK(r.state == VideoServiceState::Playing);
    CHECK_NEAR(r.positionSeconds, 0.2, 1e-6);
    r = svc.update(0.7);
    CHECK(r.state == VideoServiceState::Playing);
    CHECK(!r.ended);
    CHECK_NEAR(r.positionSeconds, 0.9, 1e-6);
    r = svc.update(0.2);
    CHECK(r.ended);
    CHECK(r.state == VideoServiceState::Ended);
    CHECK(svc.stats().ends == 1);

    // Playback rate scaling.
    CHECK(svc.stop());
    CHECK(svc.preload("0"));
    CHECK(svc.setPlaybackRate(2.0));
    CHECK_NEAR(svc.playbackOptions().playbackRate, 2.0, 1e-12);
    CHECK(svc.play(0.0));
    r = svc.update(0.1);
    CHECK_NEAR(r.positionSeconds, 0.2, 1e-6);
    CHECK(r.frameIndex == 2);
    r = svc.update(0.1);
    CHECK_NEAR(r.positionSeconds, 0.4, 1e-6);
    CHECK(r.frameIndex == 4);
    CHECK(svc.setPlaybackRate(0.5));
    r = svc.update(0.2);
    CHECK_NEAR(r.positionSeconds, 0.5, 1e-6);
    CHECK(!svc.setPlaybackRate(0.0));
    CHECK(!svc.setPlaybackRate(-1.0));
    CHECK(!svc.setPlaybackRate(std::numeric_limits<double>::quiet_NaN()));
    CHECK(!svc.setPlaybackRate(std::numeric_limits<double>::infinity()));
    CHECK_NEAR(svc.playbackOptions().playbackRate, 0.5, 1e-12);

    // Non-finite / negative deltaSeconds are treated as zero.
    r = svc.update(std::numeric_limits<double>::quiet_NaN());
    CHECK_NEAR(r.positionSeconds, 0.5, 1e-6);
    r = svc.update(std::numeric_limits<double>::infinity());
    CHECK_NEAR(r.positionSeconds, 0.5, 1e-6);
    r = svc.update(-3.0);
    CHECK_NEAR(r.positionSeconds, 0.5, 1e-6);
    CHECK(svc.state() == VideoServiceState::Playing);
  }
}

void testServiceErrorsAndPs4Backend() {
  ClipFixture fx("err");
  CHECK(fx.buildDefaultCatalog());
  CHECK(fx.writeClip(0, 10));
  CHECK(fx.writeClip(1, 4));
  // movie_02 payload is intentionally absent.

  // --- Missing uploader/renderer -------------------------------------------
  {
    VideoServiceConfig cfg;
    cfg.paths = fx.paths;
    VideoService svc(cfg);
    svc.setCatalog(fx.catalog);
    std::string error;
    CHECK(!svc.preload("0", &error));
    CHECK(svc.state() == VideoServiceState::Error);
    CHECK(containsText(svc.lastError(), "no frame uploader"));
    CHECK(containsText(error, "no frame uploader"));
    CHECK(svc.stats().preloads == 1);
    CHECK(svc.stats().preloadFailures == 1);
    CHECK(svc.player().state() == dg::video::PlaybackState::Closed);
    CHECK(!svc.play());
    CHECK(!svc.pause());
    CHECK(!svc.stop());
    CHECK(!svc.fadeOut(0.1));
    CHECK(!svc.seek(0.1));
    VideoServiceUpdateResult r = svc.update(0.016);
    CHECK(!r.active);
    CHECK(r.state == VideoServiceState::Error);
  }

  // --- Uninitialized renderer ----------------------------------------------
  {
    dg::render::Renderer uninitialized;
    VideoServiceConfig cfg;
    cfg.paths = fx.paths;
    cfg.renderer = &uninitialized;
    VideoService svc(cfg);
    svc.setCatalog(fx.catalog);
    CHECK(!svc.preload("0"));
    CHECK(svc.state() == VideoServiceState::Error);
    CHECK(containsText(svc.lastError(), "renderer is not initialized"));
  }

  // --- No catalog, unknown key, missing payload, empty app0Root ------------
  {
    MemoryFrameUploader mem;
    VideoServiceConfig cfg;
    cfg.paths = fx.paths;
    cfg.backend = VideoBackendKind::HostDgfv;
    cfg.audioSync = AudioSyncMode::None;
    cfg.uploader = &mem;
    VideoService svc(cfg);
    std::string error;
    CHECK(!svc.preload("0", &error));
    CHECK(svc.state() == VideoServiceState::Error);
    CHECK(containsText(svc.lastError(), "no prepared movie catalog"));
    CHECK(mem.attempts == 0);

    svc.setCatalog(fx.catalog);
    error.clear();
    CHECK(!svc.preload("not-a-movie.mp4", &error));
    CHECK(svc.state() == VideoServiceState::Error);
    CHECK(containsText(svc.lastError(), "movie key not found"));
    CHECK(containsText(error, "not-a-movie.mp4"));
    CHECK(svc.currentMovie() == nullptr);

    // Missing payload file: resolution succeeds with exists=false, open fails.
    error.clear();
    CHECK(!svc.preload("2", &error));
    CHECK(svc.state() == VideoServiceState::Error);
    CHECK(containsText(svc.lastError(), "video preload failed"));
    CHECK(svc.currentMovie() == nullptr);
    CHECK(svc.currentUri().empty());
    CHECK(mem.attempts == 0);
    const uint64_t failuresBefore = svc.stats().preloadFailures;

    // Invalid playback options are rejected before opening.
    dg::video::PlaybackOptions bad;
    bad.playbackRate = 0.0;
    CHECK(!svc.preload("0", bad, &error));
    CHECK(containsText(svc.lastError(), "playbackRate"));
    bad.playbackRate = std::numeric_limits<double>::quiet_NaN();
    CHECK(!svc.preload("0", bad, &error));
    bad.playbackRate = 1.0;
    bad.audioStallTimeoutSeconds = std::numeric_limits<double>::quiet_NaN();
    CHECK(!svc.preload("0", bad, &error));
    CHECK(containsText(svc.lastError(), "audioStallTimeoutSeconds"));
    CHECK(svc.state() == VideoServiceState::Error);
    CHECK(svc.stats().preloadFailures == failuresBefore + 3);

    // Empty app0Root.
    svc.setPathConfig(VideoPathConfig{});
    CHECK(!svc.preload("0", &error));
    CHECK(containsText(svc.lastError(), "app0Root"));
    svc.setPathConfig(fx.paths);

    // Initial frame upload failure closes the player and enters Error.
    const int closedBefore = mem.closedCount;
    mem.failNext = 1;
    CHECK(!svc.preload("0", &error));
    CHECK(svc.state() == VideoServiceState::Error);
    CHECK(containsText(svc.lastError(), "initial frame upload failed"));
    CHECK(mem.closedCount == closedBefore + 1);
    CHECK(svc.player().state() == dg::video::PlaybackState::Closed);
    CHECK(svc.currentMovie() == nullptr);

    // Recovery after failure.
    CHECK_MSG(svc.preload("0", &error), error);
    CHECK(svc.state() == VideoServiceState::Ready);
    CHECK(svc.lastError().empty());
    CHECK(svc.player().isOpen());
    CHECK(mem.uploadCount >= 1);

    // A failed preload closes the previously active movie.
    CHECK(svc.play(0.0));
    CHECK(svc.update(0.1).frameIndex == 1);
    const int closedBeforeBadReload = mem.closedCount;
    CHECK(!svc.preload("missing-key"));
    CHECK(svc.state() == VideoServiceState::Error);
    CHECK(mem.closedCount == closedBeforeBadReload + 1);
    CHECK(!svc.player().isOpen());
    CHECK(svc.currentMovie() == nullptr);
  }

  // --- Ps4Decode backend: missing default decoder fails clearly, fake hook works --
  {
    MemoryFrameUploader mem;
    VideoServiceConfig cfg;
    cfg.paths = fx.paths;
    cfg.backend = VideoBackendKind::Ps4Decode;
    cfg.audioSync = AudioSyncMode::None;
    cfg.uploader = &mem;
    VideoService svc(cfg);
    svc.setCatalog(fx.catalog);
    std::string error;
    CHECK(!svc.preload("0", &error));
    CHECK(svc.state() == VideoServiceState::Error);
    CHECK(containsText(svc.lastError(), "video preload failed"));
    CHECK(!error.empty());
    CHECK(mem.attempts == 0);
  }
  {
    MemoryFrameUploader mem;
    auto state = std::make_shared<FakePs4State>();
    VideoServiceConfig cfg;
    cfg.paths = fx.paths;
    cfg.backend = VideoBackendKind::Ps4Decode;
    cfg.audioSync = AudioSyncMode::None;
    cfg.uploader = &mem;
    cfg.ps4HookFactory = [state]() {
      return std::make_unique<FakePs4DecodeHook>(state);
    };
    VideoService svc(cfg);
    svc.setCatalog(fx.catalog);
    std::string error;
    CHECK_MSG(svc.preload("0", &error), error);
    CHECK(svc.state() == VideoServiceState::Ready);
    CHECK(state->openCalls == 1);
    CHECK(state->lastStreamUri == svc.currentPath().filesystemPath);
    CHECK(std::string(svc.player().backendName()) == "fake-ps4-hook");
    CHECK(!svc.player().isHardwareAccelerated());
    CHECK(mem.uploadCount == 1);
    CHECK(mem.pixels[0] == frameColor(0).r);
    CHECK(state->lastReadFrame == 0);
    CHECK(svc.play(0.0));
    VideoServiceUpdateResult r = svc.update(0.15);
    CHECK(r.framePresented);
    CHECK(r.frameIndex == 1);
    CHECK(state->lastReadFrame == 1);
    CHECK(mem.lastFrameIndex == 1);
    CHECK(svc.stop());
    CHECK(state->closeCalls >= 1);
    // Factory returning null fails with a clear error.
    cfg.ps4HookFactory = []() { return nullptr; };
    VideoService svc2(cfg);
    svc2.setCatalog(fx.catalog);
    CHECK(!svc2.preload("0", &error));
    CHECK(containsText(svc2.lastError(), "hook factory returned null"));
  }

  // --- Custom backend / source factory -------------------------------------
  {
    MemoryFrameUploader mem;
    VideoServiceConfig cfg;
    cfg.paths = fx.paths;
    cfg.backend = VideoBackendKind::Custom;
    cfg.audioSync = AudioSyncMode::None;
    cfg.uploader = &mem;
    VideoService svc(cfg);
    svc.setCatalog(fx.catalog);
    std::string error;
    CHECK(!svc.preload("0", &error));
    CHECK(containsText(svc.lastError(), "sourceFactory"));

    // Custom factory that delegates to the DGFV host reader.
    std::string seenFilename;
    std::string seenPath;
    cfg.sourceFactory = [&](const PreparedMovieInfo& movie,
                            const ResolvedMoviePath& resolved,
                            std::string* factoryError) {
      seenFilename = movie.filename;
      seenPath = resolved.filesystemPath;
      return dg::video::openDgfvFileSource(resolved.filesystemPath,
                                           factoryError);
    };
    VideoService svcCustom(cfg);
    svcCustom.setCatalog(fx.catalog);
    CHECK_MSG(svcCustom.preload("1", &error), error);
    CHECK(svcCustom.state() == VideoServiceState::Ready);
    CHECK(seenFilename == "T_FAM_RULE_CUTIN.mp4");
    CHECK(seenPath == svcCustom.currentPath().filesystemPath);
    CHECK(svcCustom.currentMovie() != nullptr &&
          svcCustom.currentMovie()->index == 1);
    CHECK(mem.uploadCount == 1);
    CHECK(svcCustom.stop());

    // Auto backend also prefers an explicit sourceFactory.
    cfg.backend = VideoBackendKind::Auto;
    VideoService svcAuto(cfg);
    svcAuto.setCatalog(fx.catalog);
    CHECK_MSG(svcAuto.preload("0", &error), error);
    CHECK(svcAuto.currentMovie() != nullptr &&
          svcAuto.currentMovie()->index == 0);
    CHECK(seenFilename == "T_EVENT_TEST_A.mp4");

    // Failing factory propagates its diagnostic.
    cfg.sourceFactory = [](const PreparedMovieInfo&,
                           const ResolvedMoviePath&,
                           std::string* factoryError) {
      if (factoryError != nullptr) {
        *factoryError = "factory boom";
      }
      return std::unique_ptr<dg::video::VideoSource>();
    };
    VideoService svcFail(cfg);
    svcFail.setCatalog(fx.catalog);
    CHECK(!svcFail.preload("0", &error));
    CHECK(svcFail.state() == VideoServiceState::Error);
    CHECK(containsText(svcFail.lastError(), "factory boom"));
  }
}

}  // namespace

void runServiceLifecycleTests() { testLifecycleBasics(); }

void runServiceFadeLoopErrorTests() {
  testFadeAndLoop();
  testServiceErrorsAndPs4Backend();
}

void runServiceRendererTests() {
  ClipFixture fx("renderer");
  CHECK(fx.buildDefaultCatalog());
  CHECK(fx.writeAllClips());

  dg::render::Renderer renderer;
  dg::render::RendererConfig rcfg;
  rcfg.backend = dg::render::BackendKind::Software;
  rcfg.width = 16;
  rcfg.height = 16;
  std::string rerr;
  CHECK_MSG(renderer.initialize(rcfg, &rerr), rerr);
  CHECK(renderer.isInitialized());
  dg::render::PipelineDesc pdesc;
  const dg::render::PipelineId pipeline = renderer.createPipeline(pdesc, &rerr);
  CHECK_MSG(pipeline != dg::render::kInvalidPipeline, rerr);

  {
    VideoServiceConfig cfg;
    cfg.paths = fx.paths;
    cfg.backend = VideoBackendKind::HostDgfv;
    cfg.audioSync = AudioSyncMode::None;
    cfg.renderer = &renderer;
    VideoService svc(cfg);
    svc.setCatalog(fx.catalog);
    CHECK(svc.rendererUploader() != nullptr);
    CHECK(svc.textureId() == dg::render::kInvalidTexture);

    std::string error;
    CHECK_MSG(svc.preload("T_EVENT_TEST_A.mp4", &error), error);
    dg::avsync::RendererVideoUploader* up = svc.rendererUploader();
    CHECK(up != nullptr);
    if (up == nullptr) {
      return;
    }
    CHECK(svc.state() == VideoServiceState::Ready);
    CHECK(svc.textureId() != dg::render::kInvalidTexture);
    CHECK(svc.textureId() == up->textureId());
    CHECK(up->hasTexture());
    CHECK(up->uploads() == 1);
    CHECK(up->textureCreates() == 1);
    CHECK(up->textureUpdates() == 1);  // avsync counts create upload too
    CHECK(up->textureReleases() == 0);
    CHECK(up->textureWidth() == 8);
    CHECK(up->textureHeight() == 8);
    CHECK(svc.activeUploader() == up);

    dg::render::Color sampled;
    std::string capErr;
    CHECK_MSG(captureTextureSample(renderer, pipeline, svc.textureId(), 8, 8,
                                   &sampled, &capErr),
              capErr);
    CHECK(colorNear(sampled, frameColor(0)));

    const std::string readyReport = svc.makeReport();
    CHECK(containsText(readyReport, "texture_id=" +
                                        std::to_string(svc.textureId()) + "\n"));
    CHECK(containsText(readyReport, "uploader=RendererVideoUploader\n"));
    CHECK(containsText(readyReport, "uploader_uploads=1\n"));

    CHECK(svc.play(0.0));
    VideoServiceUpdateResult r = svc.update(0.15);
    CHECK(r.framePresented);
    CHECK(r.frameIndex == 1);
    CHECK(r.textureId == svc.textureId());
    CHECK(up->uploads() == 2);
    CHECK(up->textureCreates() == 1);
    CHECK(up->textureUpdates() == 2);
    CHECK(up->textureReleases() == 0);
    const dg::render::TextureId firstTexture = svc.textureId();
    CHECK_MSG(captureTextureSample(renderer, pipeline, svc.textureId(), 8, 8,
                                   &sampled, &capErr),
              capErr);
    CHECK(colorNear(sampled, frameColor(1)));

    // Preloading another movie while active releases the old texture and
    // creates a new one (reused texture slot is allowed).
    CHECK_MSG(svc.preload("2", &error), error);
    CHECK(svc.state() == VideoServiceState::Ready);
    CHECK(up->textureReleases() == 1);
    CHECK(up->textureCreates() == 2);
    CHECK(up->uploads() == 3);
    CHECK(up->textureWidth() == 8);
    CHECK(up->hasTexture());
    (void)firstTexture;
    CHECK_MSG(captureTextureSample(renderer, pipeline, svc.textureId(), 8, 8,
                                   &sampled, &capErr),
              capErr);
    CHECK(colorNear(sampled, frameColor(0)));

    CHECK(svc.play(0.0));
    r = svc.update(0.1);
    CHECK(r.framePresented);
    CHECK(r.frameIndex == 1);
    CHECK(up->uploads() == 4);
    CHECK(up->textureCreates() == 2);
    CHECK(up->textureUpdates() == 4);
    CHECK_MSG(captureTextureSample(renderer, pipeline, svc.textureId(), 8, 8,
                                   &sampled, &capErr),
              capErr);
    CHECK(colorNear(sampled, frameColor(1)));

    // stop() releases the texture.
    CHECK(svc.stop());
    CHECK(svc.state() == VideoServiceState::Idle);
    CHECK(svc.textureId() == dg::render::kInvalidTexture);
    CHECK(!up->hasTexture());
    CHECK(up->textureReleases() == 2);

    // Preload recreates a valid texture; fade-out stop releases it again.
    CHECK_MSG(svc.preload("0", &error), error);
    CHECK(svc.textureId() != dg::render::kInvalidTexture);
    CHECK(up->textureCreates() == 3);
    CHECK(svc.play(0.0));
    CHECK(svc.update(0.1).frameIndex == 1);
    CHECK(svc.fadeOut(0.2, true));
    r = svc.update(0.2);
    CHECK(r.fadeOutCompleted);
    CHECK(r.stoppedAfterFadeOut);
    CHECK(svc.state() == VideoServiceState::Idle);
    CHECK(svc.textureId() == dg::render::kInvalidTexture);
    CHECK(up->textureReleases() == 3);
    CHECK(!up->hasTexture());

    // setCatalog() stops active playback before replacing the catalog.
    CHECK_MSG(svc.preload("0", &error), error);
    CHECK(svc.play(0.0));
    CHECK(svc.update(0.1).frameIndex == 1);
    CHECK(up->textureCreates() == 4);
    CHECK(up->hasTexture());
    svc.setCatalog(MovieCatalog{});
    CHECK(svc.state() == VideoServiceState::Idle);
    CHECK(!svc.hasCatalog());
    CHECK(svc.currentMovie() == nullptr);
    CHECK(!svc.player().isOpen());
    CHECK(svc.textureId() == dg::render::kInvalidTexture);
    CHECK(up->textureReleases() == 4);
    CHECK(!svc.preload("0"));
    CHECK(svc.state() == VideoServiceState::Error);
  }

  // Renderer texture must be released when the service is destroyed.
  {
    CHECK(renderer.stats().live_textures == 0);
    VideoServiceConfig cfg;
    cfg.paths = fx.paths;
    cfg.backend = VideoBackendKind::HostDgfv;
    cfg.audioSync = AudioSyncMode::None;
    cfg.renderer = &renderer;
    VideoService svc(cfg);
    svc.setCatalog(fx.catalog);
    CHECK(svc.preload("0"));
    CHECK(svc.textureId() != dg::render::kInvalidTexture);
    CHECK(renderer.stats().live_textures >= 1);
  }
  CHECK(renderer.stats().live_textures == 0);
  renderer.destroyPipeline(pipeline);
}

}  // namespace dg::runtime::test
