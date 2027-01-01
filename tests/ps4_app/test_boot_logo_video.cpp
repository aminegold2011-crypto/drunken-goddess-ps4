// Host tests for the fix05 real decoded-video boot logo backend and the single
// shared VideoService wiring (P01-D).
//
// Covers:
//   * ConvertedBootMediaPlayer delegating play/update/stop to an injected
//     BootLogoVideoBackend (start failure and unknown logo URI paths);
//   * VideoServiceBootLogoBackend driving a real VideoService (Ps4Decode
//     backend with a deterministic fake PS4 decode hook + synthetic payload)
//     through preload -> play -> update -> end -> stop, including refusal
//     when the catalog/manifest is missing or the preload override fails;
//   * RuntimeEngineConfig::shared_video_service: RuntimeEngine reuses the one
//     injected VideoService (no second dead service), runs the localized boot
//     logo through it, never double-ticks the shared service, and leaves it
//     alive across teardown;
//   * env-gated real original boot logo decode (DG_FIX05_LOGO_MP4 or
//     DG_VIDEO_ORIGINAL_DIR): original 1920x1080 973-frame H.264 High@L4.2
//     T_PRERENDER_OP_EN.mp4 decoded through the OpenH264 hook + VideoService
//     during the RuntimeEngine boot flow, with frame-0 RGBA parity against
//     agent-8's independent OpenH264 2.6.0 measurement.
//
// No PS4 SDK headers are included; no original media is committed (the real
// logo is copied into a temp app0 directory at test time and removed).
#include "test_harness.h"

#include <chrono>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <iostream>
#include <memory>
#include <string>
#include <string_view>
#include <system_error>
#include <utility>
#include <vector>

#include "bootslice/boot_slice.h"
#include "ps4_app/boot_logo_video_backend.h"
#include "ps4_app/runtime_engine.h"
#include "runtime/sha256.h"
#include "runtime/video_service.h"
#include "video/ps4_decode_hook.h"
#include "video/ps4_openh264_hook.h"
#include "video/video_uploader.h"

#ifndef DG_BOOT_LOGO_TEST_REPO_ROOT
#define DG_BOOT_LOGO_TEST_REPO_ROOT "."
#endif

namespace {

using dg::runtime::test::CompactMovieSpec;
using dg::runtime::test::MemoryFrameUploader;
using dg::runtime::test::TempDir;
using dg::runtime::test::buildCompactCatalog;
using dg::runtime::test::makeUniformFrame;
using dg::runtime::test::writeSyntheticDgfv;

constexpr const char* kLogoUri = "Movie/Logo/T_PRERENDER_OP_EN.mp4";
constexpr const char* kLogoKey = "T_PRERENDER_OP_EN.mp4";
constexpr const char* kFamKey = "T_FAM_STANDBY_A_TYPEC_07.mp4";
constexpr double kLogoDuration = 40.541667;

// Independently measured by agent-8 (OpenH264 2.6.0 hook, RGBA8, BT.709
// limited) for T_PRERENDER_OP_EN.mp4 frame 0; see
// reports/evidence/fix05/agent8/host_decode_evidence.json
// extra_decode_checks.rgba8_logo_en_frame0.hook_sha256.
constexpr const char* kLogoFrame0RgbaSha256 =
    "32731f4b47885d3b4f95968d17193edda666ec8567b95fa53b07fed603ceb2df";

struct FakeHookState {
  std::string lastStreamUri;
  int openCalls = 0;
  int closeCalls = 0;
  int readCalls = 0;
  uint32_t lastReadFrame = 0;
  uint32_t width = 8;
  uint32_t height = 8;
  double fps = 10.0;
  uint32_t frameCount = 10;
};

// Deterministic fake PS4 decode hook: emits uniform RGBA frames at 8x8@10fps.
// It exercises the real Ps4Decode source/player/service/uploader path without
// depending on OpenH264 being compiled in the build under test.
class FakePs4DecodeHook final : public dg::video::Ps4VideoDecodeHook {
 public:
  explicit FakePs4DecodeHook(std::shared_ptr<FakeHookState> state)
      : state_(std::move(state)) {}

  dg::video::Ps4DecodeCapabilities queryCapabilities() const override {
    dg::video::Ps4DecodeCapabilities caps;
    caps.softwareDecodeAvailable = true;
    caps.supportsSeek = true;
    caps.outputsRgba8 = true;
    caps.detail = "fix05 test fake ps4 hook";
    return caps;
  }

  bool open(const dg::video::Ps4DecoderConfig& config,
            dg::video::VideoInfo* outInfo, std::string* error) override {
    ++state_->openCalls;
    state_->lastStreamUri = config.streamUri;
    if (config.streamUri.empty()) {
      if (error != nullptr) {
        *error = "fake-fix05-hook: empty stream uri";
      }
      return false;
    }
    info_ = dg::video::VideoInfo{};
    info_.width = state_->width;
    info_.height = state_->height;
    info_.fps = state_->fps;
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
        *error = "fake-fix05-hook: frame out of range";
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
  const char* backendName() const noexcept override {
    return "fake-fix05-hook";
  }

 private:
  std::shared_ptr<FakeHookState> state_;
  bool open_ = false;
  dg::video::VideoInfo info_;
};

class RecordingLogoBackend final
    : public dg::bootslice::BootLogoVideoBackend {
 public:
  bool start(const std::string& variant, const std::string& uri,
             double fallback_duration_seconds, std::string* error) override {
    ++start_calls;
    last_variant = variant;
    last_uri = uri;
    last_fallback = fallback_duration_seconds;
    if (fail_start) {
      if (error != nullptr) {
        *error = fail_message;
      }
      return false;
    }
    return true;
  }

  dg::gameplay::boot::BootMediaStatus update(
      double dt, double* elapsed_seconds, double* duration_seconds,
      std::string* error) override {
    ++update_calls;
    last_dt = dt;
    if (fail_update) {
      if (error != nullptr) {
        *error = fail_message;
      }
      return dg::gameplay::boot::BootMediaStatus::Failed;
    }
    if (elapsed_seconds != nullptr) {
      *elapsed_seconds = elapsed;
    }
    if (duration_seconds != nullptr) {
      *duration_seconds = duration;
    }
    return status;
  }

  void stop() override { ++stop_calls; }

  int start_calls = 0;
  int update_calls = 0;
  int stop_calls = 0;
  std::string last_variant;
  std::string last_uri;
  std::string fail_message;
  double last_fallback = 0.0;
  double last_dt = 0.0;
  double elapsed = 0.0;
  double duration = 0.0;
  bool fail_start = false;
  bool fail_update = false;
  dg::gameplay::boot::BootMediaStatus status =
      dg::gameplay::boot::BootMediaStatus::Playing;
};

struct FakeLogoFixture {
  std::unique_ptr<TempDir> dir;
  std::shared_ptr<FakeHookState> hook_state =
      std::make_shared<FakeHookState>();
  dg::runtime::MovieCatalog catalog;
  std::string app0_root;

  FakeLogoFixture() {
    dir = std::make_unique<TempDir>("fix05_boot_logo");
    app0_root = (dir->path() / "app0").generic_string();
  }

  bool build() {
    CompactMovieSpec logo;
    logo.filename = kLogoKey;
    logo.category = "Logo";
    logo.action = "copy";
    logo.hasAudio = false;
    logo.width = hook_state->width;
    logo.height = hook_state->height;
    logo.fpsNum = static_cast<uint32_t>(hook_state->fps);
    logo.fpsDen = 1;
    logo.nbFrames = hook_state->frameCount;
    logo.outputHasCtts = false;
    if (!buildCompactCatalog({logo}, &catalog, nullptr)) {
      return false;
    }
    const std::string payload =
        (dir->path() / "app0" / "movies" / "movie_00.mp4").generic_string();
    return writeSyntheticDgfv(payload, hook_state->width, hook_state->height,
                              static_cast<uint32_t>(hook_state->fps), 1,
                              hook_state->frameCount);
  }

  dg::runtime::VideoServiceConfig serviceConfig() const {
    dg::runtime::VideoServiceConfig cfg;
    cfg.backend = dg::runtime::VideoBackendKind::Ps4Decode;
    cfg.audioSync = dg::runtime::AudioSyncMode::None;
    cfg.paths.app0Root = app0_root;
    cfg.paths.app0Mount = "/app0";
    cfg.ps4HookFactory = [state = hook_state]() {
      return std::make_unique<FakePs4DecodeHook>(state);
    };
    return cfg;
  }
};

dg::ps4app::RuntimeEngineConfig baseEngineConfig(const TempDir& dir,
                                                 const std::string& tag) {
  dg::ps4app::RuntimeEngineConfig config;
  config.repo_root = DG_BOOT_LOGO_TEST_REPO_ROOT;
  config.save_root = (dir.path() / ("save_" + tag)).generic_string();
  config.language = "en";
  config.system_language = "en";
  config.skip_splash = true;
  config.write_boot_outputs = false;
  config.allow_missing_assets = true;
  config.viewport_width = 1280;
  config.viewport_height = 720;
  return config;
}

void test_boot_media_player_backend_delegation() {
  std::cout << "[test] ConvertedBootMediaPlayer delegates to "
               "BootLogoVideoBackend\n";
  auto backend = std::make_shared<RecordingLogoBackend>();
  dg::bootslice::ConvertedBootMediaPlayer player(DG_BOOT_LOGO_TEST_REPO_ROOT,
                                                 backend);
  CHECK(player.metadata_ok());
  CHECK(player.logos().size() == 4u);
  const dg::bootslice::ConvertedLogoMediaInfo* fam_info = nullptr;
  for (const auto& info : player.logos()) {
    if (info.variant == "FAM") {
      fam_info = &info;
    }
  }
  CHECK(fam_info != nullptr);
  if (fam_info != nullptr) {
    CHECK(fam_info->name == "T_FAM_STANDBY_A_TYPEC_07");
    CHECK(fam_info->uri == "Movie/Fam/T_FAM_STANDBY_A_TYPEC_07.mp4");
    CHECK_NEAR(fam_info->duration_seconds, 1.0, 1e-9);
  }
  std::string error;
  CHECK_MSG(player.play(kLogoUri, kLogoDuration, &error), error);
  CHECK(backend->start_calls == 1);
  CHECK(backend->last_variant == "EN");
  CHECK(backend->last_uri == kLogoUri);
  CHECK_NEAR(backend->last_fallback, kLogoDuration, 1e-9);
  CHECK(player.status() == dg::gameplay::boot::BootMediaStatus::Playing);
  CHECK(player.duration_seconds() > 0.0);

  backend->elapsed = 0.25;
  backend->duration = kLogoDuration;
  backend->status = dg::gameplay::boot::BootMediaStatus::Playing;
  CHECK(player.update(0.1, &error) ==
        dg::gameplay::boot::BootMediaStatus::Playing);
  CHECK(backend->update_calls == 1);
  CHECK_NEAR(backend->last_dt, 0.1, 1e-12);
  CHECK_NEAR(player.elapsed_seconds(), 0.25, 1e-12);
  CHECK_NEAR(player.duration_seconds(), kLogoDuration, 1e-9);

  backend->elapsed = kLogoDuration;
  backend->status = dg::gameplay::boot::BootMediaStatus::Finished;
  CHECK(player.update(0.1, &error) ==
        dg::gameplay::boot::BootMediaStatus::Finished);
  CHECK(player.status() == dg::gameplay::boot::BootMediaStatus::Finished);
  player.stop();
  CHECK(backend->stop_calls == 1);
  CHECK(player.status() == dg::gameplay::boot::BootMediaStatus::Stopped);
  CHECK_NEAR(player.elapsed_seconds(), 0.0, 1e-12);

  // Start failure is reported with the backend message and fails play().
  auto failing = std::make_shared<RecordingLogoBackend>();
  failing->fail_start = true;
  failing->fail_message = "logo payload missing";
  dg::bootslice::ConvertedBootMediaPlayer failing_player(
      DG_BOOT_LOGO_TEST_REPO_ROOT, failing);
  error.clear();
  CHECK(!failing_player.play(kLogoUri, kLogoDuration, &error));
  CHECK(error.find("logo payload missing") != std::string::npos);
  CHECK(failing_player.status() ==
        dg::gameplay::boot::BootMediaStatus::Failed);

  // Unknown logo URI is rejected before the backend is called.
  auto untouched = std::make_shared<RecordingLogoBackend>();
  dg::bootslice::ConvertedBootMediaPlayer other(DG_BOOT_LOGO_TEST_REPO_ROOT,
                                                untouched);
  error.clear();
  CHECK(!other.play("Movie/Logo/T_DOES_NOT_EXIST.mp4", 1.0, &error));
  CHECK(untouched->start_calls == 0);
  CHECK(other.status() == dg::gameplay::boot::BootMediaStatus::Failed);
}

void test_boot_logo_backend_over_ps4_decode_service() {
  std::cout << "[test] VideoServiceBootLogoBackend drives VideoService "
               "(fake PS4 hook)\n";
  FakeLogoFixture fx;
  CHECK_MSG(fx.build(), "fake logo fixture build failed");
  MemoryFrameUploader mem;
  auto cfg = fx.serviceConfig();
  cfg.uploader = &mem;
  dg::runtime::VideoService service(cfg);
  service.setCatalog(fx.catalog);

  // Missing catalog: explicit refusal, never a fake success.
  {
    MemoryFrameUploader empty_mem;
    auto empty_cfg = fx.serviceConfig();
    empty_cfg.uploader = &empty_mem;
    dg::runtime::VideoService empty(empty_cfg);
    dg::ps4app::VideoServiceBootLogoBackend missing_catalog(empty);
    std::string error;
    CHECK(!missing_catalog.start("EN", kLogoUri, kLogoDuration, &error));
    CHECK(error.find("no prepared movie manifest") != std::string::npos);
    CHECK(empty.stats().preloads == 0);
  }

  // Unknown catalog key.
  {
    MemoryFrameUploader other_mem;
    auto other_cfg = fx.serviceConfig();
    other_cfg.uploader = &other_mem;
    dg::runtime::VideoService other(other_cfg);
    other.setCatalog(fx.catalog);
    dg::ps4app::VideoServiceBootLogoBackend unknown(other);
    std::string error;
    CHECK(!unknown.start("EN", "Movie/Logo/T_PRERENDER_MISSING.mp4",
                         kLogoDuration, &error));
    CHECK(error.find("not in the prepared movie catalog") !=
          std::string::npos);
    CHECK(other.stats().preloads == 0);
  }

  // Preload override failure propagates its message.
  {
    dg::ps4app::VideoServiceBootLogoBackend bad_preload(
        service, [](std::string_view key, std::string* error) {
          if (error != nullptr) {
            *error = "presenter not ready for " + std::string(key);
          }
          return false;
        });
    std::string error;
    CHECK(!bad_preload.start("EN", kLogoUri, kLogoDuration, &error));
    CHECK(error.find("presenter not ready for T_PRERENDER_OP_EN.mp4") !=
          std::string::npos);
    CHECK(!bad_preload.active());
  }

  std::string error;
  dg::ps4app::VideoServiceBootLogoBackend backend(service);
  CHECK_MSG(backend.start("EN", kLogoUri, kLogoDuration, &error), error);
  CHECK(backend.active());
  CHECK(backend.current_movie_key() == kLogoKey);
  CHECK(service.state() == dg::runtime::VideoServiceState::Playing);
  CHECK(service.stats().preloads == 1);
  CHECK(service.stats().playCalls == 1);
  CHECK(service.stats().preloadFailures == 0);
  CHECK(service.playbackOptions().loopCount == 0);
  CHECK(mem.width == 8u && mem.height == 8u);
  CHECK(mem.uploadCount == 1);
  CHECK(mem.lastFrameIndex == 0u);
  CHECK(mem.pixels == makeUniformFrame(8, 8, 0));

  double elapsed = 0.0;
  double duration = 0.0;
  dg::gameplay::boot::BootMediaStatus status =
      dg::gameplay::boot::BootMediaStatus::Playing;
  int updates = 0;
  while (status == dg::gameplay::boot::BootMediaStatus::Playing &&
         updates < 100) {
    status = backend.update(0.1, &elapsed, &duration, &error);
    ++updates;
  }
  CHECK(status == dg::gameplay::boot::BootMediaStatus::Finished);
  CHECK(updates >= 10 && updates <= 12);
  CHECK_NEAR(elapsed, 1.0, 1e-9);
  CHECK_NEAR(duration, 1.0, 1e-9);
  CHECK(!backend.active());
  CHECK(service.state() == dg::runtime::VideoServiceState::Idle);
  CHECK(service.stats().ends == 1);
  CHECK(service.stats().stopCalls >= 1);
  CHECK(service.stats().framesPresented >= 10);
  CHECK(service.stats().framesPresented == mem.uploadCount);
  CHECK(service.stats().uploadFailures == 0);
  CHECK(mem.lastFrameIndex == 9u);
  CHECK(mem.pixels == makeUniformFrame(8, 8, 9));
  CHECK(mem.closedCount >= 1);

  // update after Finished reports failure, not a second Finished.
  CHECK(backend.update(0.1, &elapsed, &duration, &error) ==
        dg::gameplay::boot::BootMediaStatus::Failed);

  // A second start plays again and stop() releases the active playback.
  CHECK_MSG(backend.start("EN", kLogoUri, kLogoDuration, &error), error);
  CHECK(service.state() == dg::runtime::VideoServiceState::Playing);
  backend.stop();
  CHECK(!backend.active());
  CHECK(service.state() == dg::runtime::VideoServiceState::Idle);
}

void test_runtime_engine_uses_single_shared_service() {
  std::cout << "[test] RuntimeEngine reuses single shared VideoService and "
               "boot logo backend\n";
  FakeLogoFixture fx;
  CHECK_MSG(fx.build(), "fake logo fixture build failed");
  MemoryFrameUploader mem;
  auto cfg = fx.serviceConfig();
  cfg.uploader = &mem;
  dg::runtime::VideoService service(cfg);
  service.setCatalog(fx.catalog);

  int shared_preload_calls = 0;
  dg::ps4app::RuntimeEngineConfig config = baseEngineConfig(*fx.dir, "shared");
  config.shared_video_service = &service;
  config.shared_video_preload =
      [&service, &shared_preload_calls](std::string_view key,
                                        std::string* error) {
        ++shared_preload_calls;
        return service.preload(key, error);
      };
  dg::ps4app::RuntimeEngine engine(config);
  CHECK(!engine.initialized());
  CHECK(engine.videoService() == nullptr);
  std::string error;
  CHECK_MSG(engine.initialize(&error), error);
  CHECK(engine.videoService() == &service);
  CHECK(engine.status().video_manifest_loaded);
  CHECK(engine.status().video_movie_count == std::size_t(1));
  CHECK(service.stats().preloads == 0);
  CHECK(service.stats().playCalls == 0);

  CHECK_MSG(engine.start(&error), error);
  CHECK(engine.running());
  CHECK(engine.status().boot_slice_ok);
  CHECK(engine.status().boot_reached_title);
  CHECK(engine.status().boot_phase == "title");
  // boot_failure_detail() falls back to "phase=<final_phase>" on success.
  CHECK(engine.status().boot_error == "phase=title");
  CHECK(engine.status().boot_ticks >= 60);
  CHECK(engine.status().boot_logo_uri == kLogoUri);
  CHECK(engine.currentState() == dg::ps4app::RuntimeFlowState::Title);
  CHECK(shared_preload_calls == 1);
  CHECK(service.stats().preloads == 1);
  CHECK(service.stats().preloadFailures == 0);
  CHECK(service.stats().playCalls == 1);
  CHECK(service.stats().uploadFailures == 0);
  CHECK(service.stats().ends == 1);
  CHECK(service.stats().framesPresented >= 10);
  CHECK(service.stats().framesPresented == mem.uploadCount);
  CHECK(service.state() == dg::runtime::VideoServiceState::Idle);
  CHECK(mem.width == 8u && mem.height == 8u);
  CHECK(mem.lastFrameIndex == 9u);
  CHECK(mem.pixels == makeUniformFrame(8, 8, 9));

  // The engine must never double-tick the shared service: only the owner
  // (the PS4 presentation tick) advances it after boot.
  const std::uint64_t updates_after_boot = service.stats().updates;
  CHECK(engine.tick(1.0 / 60.0));
  CHECK(engine.tick(1.0 / 60.0));
  CHECK(engine.status().frames == std::uint64_t(2));
  CHECK(service.stats().updates == updates_after_boot);

  engine.shutdown();
  CHECK(!engine.initialized());
  CHECK(engine.videoService() == nullptr);
  CHECK(service.hasCatalog());
  CHECK(service.state() == dg::runtime::VideoServiceState::Idle);

  // Shared service without a catalog: allowed when missing assets are
  // tolerated, the engine keeps the single shared pointer, reports zero
  // movies, and the boot slice stays on the metadata timer without decoding.
  {
    MemoryFrameUploader empty_mem;
    auto empty_cfg = fx.serviceConfig();
    empty_cfg.uploader = &empty_mem;
    dg::runtime::VideoService empty(empty_cfg);
    dg::ps4app::RuntimeEngineConfig timer_cfg =
        baseEngineConfig(*fx.dir, "timer");
    timer_cfg.shared_video_service = &empty;
    dg::ps4app::RuntimeEngine timer_engine(timer_cfg);
    std::string timer_error;
    CHECK_MSG(timer_engine.initialize(&timer_error), timer_error);
    CHECK(timer_engine.videoService() == &empty);
    CHECK(!timer_engine.status().video_manifest_loaded);
    CHECK(timer_engine.status().video_movie_count == std::size_t(0));
    CHECK_MSG(timer_engine.start(&timer_error), timer_error);
    CHECK(timer_engine.status().boot_slice_ok);
    CHECK(timer_engine.status().boot_reached_title);
    CHECK(empty.stats().preloads == 0);
    CHECK(empty.stats().playCalls == 0);
    timer_engine.shutdown();
  }

  // ps4_entry.cpp wiring order: the engine is constructed first, then
  // facade.start() prepares the ports (and their single VideoService) and the
  // entry hands that service + preload callback to engine.config() before
  // initialize()/start(). Verify that exact late-binding sequence.
  {
    MemoryFrameUploader late_mem;
    auto late_cfg_service = fx.serviceConfig();
    late_cfg_service.uploader = &late_mem;
    dg::runtime::VideoService late_service(late_cfg_service);
    late_service.setCatalog(fx.catalog);

    dg::ps4app::RuntimeEngineConfig late_cfg =
        baseEngineConfig(*fx.dir, "late");
    dg::ps4app::RuntimeEngine late_engine(late_cfg);
    int late_preload_calls = 0;
    late_engine.config().shared_video_service = &late_service;
    late_engine.config().shared_video_preload =
        [&late_service, &late_preload_calls](std::string_view key,
                                             std::string* err) {
          ++late_preload_calls;
          return late_service.preload(key, err);
        };
    std::string late_error;
    CHECK_MSG(late_engine.initialize(&late_error), late_error);
    CHECK(late_engine.videoService() == &late_service);
    CHECK(late_engine.status().video_manifest_loaded);
    CHECK(late_engine.status().video_movie_count == std::size_t(1));
    CHECK_MSG(late_engine.start(&late_error), late_error);
    CHECK(late_engine.status().boot_slice_ok);
    CHECK(late_engine.status().boot_reached_title);
    CHECK(late_engine.status().boot_phase == "title");
    CHECK(late_preload_calls == 1);
    CHECK(late_service.stats().preloads == 1);
    CHECK(late_service.stats().playCalls == 1);
    CHECK(late_service.stats().framesPresented >= 10);
    CHECK(late_service.state() == dg::runtime::VideoServiceState::Idle);
    late_engine.shutdown();
    CHECK(late_engine.videoService() == nullptr);
  }
}

std::string findRealLogoPath() {
  if (const char* explicit_path = std::getenv("DG_FIX05_LOGO_MP4");
      explicit_path != nullptr && explicit_path[0] != '\0') {
    if (std::filesystem::exists(explicit_path)) {
      return std::filesystem::path(explicit_path).generic_string();
    }
    std::cout << "real-logo: DG_FIX05_LOGO_MP4 set but missing: "
              << explicit_path << "\n";
  }
  if (const char* original_dir = std::getenv("DG_VIDEO_ORIGINAL_DIR");
      original_dir != nullptr && original_dir[0] != '\0') {
    const std::filesystem::path base(original_dir);
    const std::filesystem::path candidates[] = {
        base / "Logo" / kLogoKey,
        base / kLogoKey,
    };
    for (const auto& candidate : candidates) {
      if (std::filesystem::exists(candidate)) {
        return candidate.generic_string();
      }
    }
  }
  const std::filesystem::path cache_defaults[] = {
      "C:/dgps4-cache/analysis/video/Logo/T_PRERENDER_OP_EN.mp4",
      "C:/dgps4-cache/analysis/video/PUKEY_GODDESS_SHOT_TRICK/Content/"
      "Bacchus/Movie/Logo/T_PRERENDER_OP_EN.mp4",
  };
  for (const auto& candidate : cache_defaults) {
    if (std::filesystem::exists(candidate)) {
      return candidate.generic_string();
    }
  }
  return {};
}

std::string findRealFamPath() {
  if (const char* original_dir = std::getenv("DG_VIDEO_ORIGINAL_DIR");
      original_dir != nullptr && original_dir[0] != '\0') {
    const std::filesystem::path base(original_dir);
    const std::filesystem::path candidates[] = {
        base / "Fam" / kFamKey,
        base / kFamKey,
    };
    for (const auto& candidate : candidates) {
      if (std::filesystem::exists(candidate)) {
        return candidate.generic_string();
      }
    }
  }
  const std::filesystem::path cache_default =
      "C:/dgps4-cache/analysis/video/Fam/T_FAM_STANDBY_A_TYPEC_07.mp4";
  if (std::filesystem::exists(cache_default)) {
    return cache_default.generic_string();
  }
  return {};
}

void test_real_original_logo_decode() {
  std::cout << "[test] real original boot logo decode through shared "
               "VideoService + RuntimeEngine\n";
  if (!dg::video::ps4OpenH264HookCompiled()) {
    std::cout << "real-logo: skipped (OpenH264 hook not compiled in this "
                 "build)\n";
    return;
  }
  const std::string logo_path = findRealLogoPath();
  if (logo_path.empty()) {
    std::cout << "real-logo: skipped (set DG_FIX05_LOGO_MP4 or "
                 "DG_VIDEO_ORIGINAL_DIR to run)\n";
    return;
  }

  TempDir dir("fix05_real_logo");
  const std::filesystem::path app0 = dir.path() / "app0";
  std::error_code ec;
  std::filesystem::create_directories(app0 / "movies", ec);
  CHECK(!ec);
  std::filesystem::copy_file(
      std::filesystem::path(logo_path), app0 / "movies" / "movie_68.mp4",
      std::filesystem::copy_options::overwrite_existing, ec);
  if (ec) {
    std::cout << "real-logo: copy failed: " << ec.message() << "\n";
  }
  CHECK(!ec);

  // Notice phase: WB_Boot first opens/plays the Fam standby clip
  // (T_FAM_STANDBY_A_TYPEC_07, prepared movie_60.mp4). When the original clip
  // is present it must decode through the same shared VideoService; otherwise
  // its preload fails non-fatally and the boot still reaches the logo/title.
  const std::string fam_path = findRealFamPath();
  const bool have_fam = !fam_path.empty();
  if (have_fam) {
    std::filesystem::copy_file(
        std::filesystem::path(fam_path), app0 / "movies" / "movie_60.mp4",
        std::filesystem::copy_options::overwrite_existing, ec);
    if (ec) {
      std::cout << "real-logo: FAM copy failed: " << ec.message() << "\n";
    }
    CHECK(!ec);
  } else {
    std::cout << "real-logo: notice FAM clip not found; exercising non-fatal "
                 "notice preload failure\n";
  }

  MemoryFrameUploader mem;
  dg::runtime::VideoServiceConfig cfg;
  cfg.backend = dg::runtime::VideoBackendKind::Ps4Decode;
  cfg.audioSync = dg::runtime::AudioSyncMode::None;
  cfg.paths.app0Root = app0.generic_string();
  cfg.paths.app0Mount = "/app0";
  cfg.uploader = &mem;
  dg::runtime::VideoService service(cfg);

  std::string error;
  dg::runtime::ManifestValidationReport report;
  const std::string manifest_path =
      std::string(DG_BOOT_LOGO_TEST_REPO_ROOT) +
      "/analysis/video/prepared_movies_manifest.json";
  CHECK_MSG(service.loadManifest(manifest_path, &report, &error), error);
  CHECK(report.ok);
  CHECK(report.videosChecked == 85u);
  CHECK(service.catalog().size() == 85u);

  std::string backend_name;
  dg::video::VideoInfo video_info;
  double preload_duration = 0.0;
  std::string frame0_sha;
  std::string notice_backend;
  dg::video::VideoInfo notice_info;
  double notice_duration = 0.0;
  std::string notice_frame0_sha;
  int preload_calls = 0;
  int notice_preloads = 0;

  dg::ps4app::RuntimeEngineConfig config = baseEngineConfig(dir, "real");
  config.shared_video_service = &service;
  config.shared_video_preload =
      [&service, &mem, &backend_name, &video_info, &preload_duration,
       &frame0_sha, &notice_backend, &notice_info, &notice_duration,
       &notice_frame0_sha, &preload_calls, &notice_preloads](
          std::string_view key, std::string* err) {
        ++preload_calls;
        if (!service.preload(key, err)) {
          return false;
        }
        const std::string frame0 =
            dg::runtime::sha256Hex(mem.pixels.data(), mem.pixels.size());
        if (key == kFamKey) {
          ++notice_preloads;
          notice_backend = service.player().backendName();
          notice_info = service.player().info();
          notice_duration = service.durationSeconds();
          notice_frame0_sha = frame0;
          return true;
        }
        backend_name = service.player().backendName();
        video_info = service.player().info();
        preload_duration = service.durationSeconds();
        frame0_sha = frame0;
        return true;
      };
  dg::ps4app::RuntimeEngine engine(config);
  CHECK_MSG(engine.initialize(&error), error);
  CHECK(engine.videoService() == &service);
  CHECK(engine.status().video_manifest_loaded);
  CHECK(engine.status().video_movie_count == std::size_t(85));

  const auto start_time = std::chrono::steady_clock::now();
  CHECK_MSG(engine.start(&error), error);
  const auto end_time = std::chrono::steady_clock::now();
  const long long elapsed_ms =
      std::chrono::duration_cast<std::chrono::milliseconds>(end_time -
                                                            start_time)
          .count();

  CHECK(engine.running());
  CHECK(engine.status().boot_slice_ok);
  CHECK(engine.status().boot_reached_title);
  CHECK(engine.status().boot_phase == "title");
  CHECK(engine.status().boot_error == "phase=title");
  CHECK(engine.status().boot_ticks > 2400);
  CHECK(engine.status().boot_logo_uri == kLogoUri);
  CHECK(engine.currentState() == dg::ps4app::RuntimeFlowState::Title);
  // Notice clip preload attempt + localized logo preload attempt.
  CHECK(preload_calls == 2);
  if (have_fam) {
    CHECK(notice_preloads == 1);
    CHECK(notice_backend == "ps4-openh264-software-decode");
    CHECK(notice_info.width == 2560u && notice_info.height == 1440u);
    CHECK_NEAR(notice_info.fps, 24.0, 1e-6);
    CHECK(notice_info.frameCount == 24u);
    CHECK_NEAR(notice_duration, 1.0, 1e-5);
    CHECK(!notice_frame0_sha.empty());
  } else {
    CHECK(notice_preloads == 0);
  }
  CHECK(backend_name == "ps4-openh264-software-decode");
  CHECK(video_info.width == 1920u && video_info.height == 1080u);
  CHECK_NEAR(video_info.fps, 24.0, 1e-6);
  CHECK(video_info.frameCount == 973u);
  CHECK_NEAR(preload_duration, kLogoDuration, 1e-5);
  CHECK(frame0_sha == kLogoFrame0RgbaSha256);

  const dg::runtime::VideoServiceStats& stats = service.stats();
  CHECK(stats.preloads == 2);
  CHECK(stats.preloadFailures == (have_fam ? 0u : 1u));
  CHECK(stats.playCalls == (have_fam ? 2u : 1u));
  CHECK(stats.uploadFailures == 0);
  CHECK(stats.ends == (have_fam ? 2u : 1u));
  CHECK(stats.framesPresented >= (have_fam ? 997u : 973u));
  CHECK(stats.framesPresented == mem.uploadCount);
  CHECK(service.state() == dg::runtime::VideoServiceState::Idle);
  CHECK(mem.width == 1920u && mem.height == 1080u);
  CHECK(mem.lastFrameIndex == 972u);
  CHECK(mem.closedCount >= 1);
  const std::string last_sha =
      dg::runtime::sha256Hex(mem.pixels.data(), mem.pixels.size());
  std::cout << "real-logo: backend=" << backend_name
            << " video=" << video_info.width << "x" << video_info.height
            << " fps=" << video_info.fps
            << " frames=" << video_info.frameCount
            << " duration=" << preload_duration
            << " notice_played=" << (have_fam ? 1 : 0)
            << " notice_backend=" << notice_backend
            << " notice_video=" << notice_info.width << "x"
            << notice_info.height
            << " notice_frames=" << notice_info.frameCount
            << " notice_duration=" << notice_duration
            << " notice_frame0_rgba_sha256=" << notice_frame0_sha
            << " boot_ticks=" << engine.status().boot_ticks
            << " presented=" << stats.framesPresented
            << " uploads=" << mem.uploadCount << " ends=" << stats.ends
            << " elapsed_ms=" << elapsed_ms
            << " frame0_rgba_sha256=" << frame0_sha
            << " last_rgba_sha256=" << last_sha << "\n";

  const std::uint64_t updates_after_boot = stats.updates;
  CHECK(engine.tick(1.0 / 60.0));
  CHECK(service.stats().updates == updates_after_boot);
  engine.shutdown();
  CHECK(engine.videoService() == nullptr);
  CHECK(service.hasCatalog());
}

}  // namespace

int main() {
  test_boot_media_player_backend_delegation();
  test_boot_logo_backend_over_ps4_decode_service();
  test_runtime_engine_uses_single_shared_service();
  test_real_original_logo_decode();

  if (dg::runtime::test::g_failures == 0) {
    std::printf("dg_ps4_boot_logo_video_tests: PASS checks=%d\n",
                dg::runtime::test::g_checks);
    return 0;
  }
  std::printf("dg_ps4_boot_logo_video_tests: %d failure(s) of %d checks\n",
              dg::runtime::test::g_failures, dg::runtime::test::g_checks);
  return 1;
}
