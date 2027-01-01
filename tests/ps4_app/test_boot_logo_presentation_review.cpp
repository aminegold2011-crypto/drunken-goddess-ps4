// fix05 helper review test (agent-33): boot-logo presentation through the real
// unified PS4 presenter path.
//
// The PS4 entry (ps4_entry.cpp) prepares the ports first (Ps4VideoPresenter +
// Ps4VideoPresentation + the single shared VideoService), then runs
// RuntimeEngine::start() (which synchronously runs the boot slice and the
// localized boot logo backend), and only afterwards enters RuntimeFacade::pump()
// -> Ps4RuntimePorts::stepFrame() -> Ps4VideoPresentation::tick(). This test
// replicates that exact ordering on host:
//
//   RuntimeEngine::start()  (real boot slice + VideoServiceBootLogoBackend)
//     -> shared VideoService -> present-ready Ps4VideoPresenter upload
//   Ps4VideoPresentation::tick()  (the only caller of Ps4VideoPresenter::present
//                                  -> beginFrame / movie draw / endFrame)
//
// On the a13 tip the whole logo is decoded/uploaded synchronously inside
// start() with zero presents/movie draws (boot-logo backend only calls
// service.update() then service.stop() -> onVideoClosed destroys the texture
// before the first pumped frame). The regression checks here require the boot
// logo frames to be presented on the display while start() runs, with the last
// frame rasterized on screen, and exercise both the deterministic fake decode
// hook and the real original T_PRERENDER_OP_EN.mp4 through OpenH264.
//
// No PS4 SDK headers; no original media committed (copied to a temp app0 dir
// at test time and removed).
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

#include "ps4_app/runtime_engine.h"
#include "render/backend.h"
#include "render/ps4/ps4_video_presenter.h"
#include "render/renderer.h"
#include "runtime/ps4_video_presentation.h"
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
using dg::runtime::test::TempDir;
using dg::runtime::test::buildCompactCatalog;
using dg::runtime::test::frameColor;
using dg::runtime::test::makeUniformFrame;
using dg::runtime::test::writeSyntheticDgfv;

constexpr const char* kLogoUri = "Movie/Logo/T_PRERENDER_OP_EN.mp4";
constexpr const char* kLogoKey = "T_PRERENDER_OP_EN.mp4";
constexpr double kLogoDuration = 40.541667;
constexpr const char* kLogoFrame0RgbaSha256 =
    "32731f4b47885d3b4f95968d17193edda666ec8567b95fa53b07fed603ceb2df";

constexpr std::uint32_t kSurfaceWidth = 64;
constexpr std::uint32_t kSurfaceHeight = 36;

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
class FakePs4DecodeHook final : public dg::video::Ps4VideoDecodeHook {
 public:
  explicit FakePs4DecodeHook(std::shared_ptr<FakeHookState> state)
      : state_(std::move(state)) {}

  dg::video::Ps4DecodeCapabilities queryCapabilities() const override {
    dg::video::Ps4DecodeCapabilities caps;
    caps.softwareDecodeAvailable = true;
    caps.supportsSeek = true;
    caps.outputsRgba8 = true;
    caps.detail = "agent-33 boot-logo presentation test fake hook";
    return caps;
  }

  bool open(const dg::video::Ps4DecoderConfig& config,
            dg::video::VideoInfo* outInfo, std::string* error) override {
    ++state_->openCalls;
    state_->lastStreamUri = config.streamUri;
    if (config.streamUri.empty()) {
      if (error != nullptr) *error = "fake-a33-hook: empty stream uri";
      return false;
    }
    info_ = dg::video::VideoInfo{};
    info_.width = state_->width;
    info_.height = state_->height;
    info_.fps = state_->fps;
    info_.frameCount = state_->frameCount;
    info_.format = dg::video::PixelFormat::Rgba8;
    open_ = true;
    if (outInfo != nullptr) *outInfo = info_;
    return true;
  }

  bool readFrame(uint32_t frameIndex, std::vector<uint8_t>& outRgba,
                 std::string* error) override {
    ++state_->readCalls;
    if (!open_ || frameIndex >= info_.frameCount) {
      if (error != nullptr) *error = "fake-a33-hook: frame out of range";
      return false;
    }
    state_->lastReadFrame = frameIndex;
    outRgba = makeUniformFrame(info_.width, info_.height, frameIndex);
    return true;
  }

  void close() override {
    if (open_) ++state_->closeCalls;
    open_ = false;
  }

  bool isOpen() const override { return open_; }
  const dg::video::VideoInfo& info() const override { return info_; }
  const char* backendName() const noexcept override {
    return "fake-a33-presentation-hook";
  }

 private:
  std::shared_ptr<FakeHookState> state_;
  bool open_ = false;
  dg::video::VideoInfo info_;
};

struct FakeLogoFixture {
  std::unique_ptr<TempDir> dir;
  std::shared_ptr<FakeHookState> hook_state =
      std::make_shared<FakeHookState>();
  dg::runtime::MovieCatalog catalog;
  std::string app0_root;

  FakeLogoFixture() {
    dir = std::make_unique<TempDir>("fix05_a33_present");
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

bool initSoftware(dg::render::Renderer& renderer, std::uint32_t width,
                  std::uint32_t height) {
  dg::render::RendererConfig config;
  config.backend = dg::render::BackendKind::Software;
  config.width = width;
  config.height = height;
  std::string error;
  const bool ok = renderer.initialize(config, &error);
  if (!ok) {
    std::cerr << "software renderer init failed: " << error << "\n";
  }
  return ok;
}

bool captureFrame(dg::render::Renderer& renderer,
                  std::vector<std::uint8_t>& out) {
  out.clear();
  std::string error;
  const bool ok = renderer.captureFrame(out, &error);
  if (!ok) {
    std::cerr << "captureFrame failed: " << error << "\n";
  }
  return ok;
}

dg::render::Color pixelAt(const std::vector<std::uint8_t>& fb,
                          std::uint32_t width, std::uint32_t x,
                          std::uint32_t y) {
  const std::size_t i = (static_cast<std::size_t>(y) * width + x) * 4u;
  if (i + 3 >= fb.size()) {
    return dg::render::Color(1, 2, 3, 4);
  }
  return dg::render::Color(fb[i + 0], fb[i + 1], fb[i + 2], fb[i + 3]);
}

bool colorClose(const dg::render::Color& a, const dg::render::Color& b,
                int tolerance = 2) {
  const auto close = [tolerance](std::uint8_t x, std::uint8_t y) {
    const int diff = static_cast<int>(x) - static_cast<int>(y);
    return diff >= -tolerance && diff <= tolerance;
  };
  return close(a.r, b.r) && close(a.g, b.g) && close(a.b, b.b) &&
         close(a.a, b.a);
}

// Runs the exact ps4_entry ordering with the deterministic fake decode hook:
//   engine.initialize() -> engine.start() (synchronous boot slice + logo)
//   -> emulate RuntimeFacade::pump()/Ps4RuntimePorts::stepFrame() ticks.
void test_fake_logo_presents_during_engine_start() {
  std::cout << "[test] boot logo frames are presented through "
               "Ps4VideoPresentation/Ps4VideoPresenter during "
               "RuntimeEngine::start() (fake decode hook)\n";
  FakeLogoFixture fx;
  CHECK_MSG(fx.build(), "fake logo fixture build failed");

  dg::render::Renderer renderer;
  CHECK_MSG(initSoftware(renderer, kSurfaceWidth, kSurfaceHeight),
            "software renderer init");
  dg::render::ps4::Ps4VideoPresenter presenter(renderer);
  dg::runtime::Ps4VideoPresentationConfig pres_cfg;
  dg::runtime::VideoServiceConfig service_cfg =
      dg::runtime::makePs4VideoServiceConfig(presenter, pres_cfg);
  service_cfg.paths.app0Root = fx.app0_root;
  service_cfg.paths.app0Mount = "/app0";
  service_cfg.ps4HookFactory = [state = fx.hook_state]() {
    return std::make_unique<FakePs4DecodeHook>(state);
  };
  dg::runtime::VideoService service(service_cfg);
  service.setCatalog(fx.catalog);
  dg::runtime::Ps4VideoPresentation presentation(service, presenter);

  int preload_calls = 0;
  int tick_calls = 0;
  dg::ps4app::RuntimeEngineConfig config =
      baseEngineConfig(*fx.dir, "present_fake");
  config.shared_video_service = &service;
  config.shared_video_preload = [&](std::string_view key, std::string* err) {
    ++preload_calls;
    return presentation.preload(key, err);
  };
  // Mirrors ps4_entry.cpp -> Ps4RuntimePorts::tickBootVideo(): the boot-logo
  // tick advances the shared service and presents through the unified
  // presenter with a boot-safe (empty) overlay, without re-entering
  // RuntimeEngine::tick().
  config.shared_video_tick = [&](double dt, std::string* err) {
    ++tick_calls;
    const dg::runtime::Ps4VideoPresentationTick tick =
        presentation.tick(dt, dg::render::ps4::Ps4VideoOverlayCallback{});
    if (!tick.ok) {
      if (err != nullptr) {
        *err = tick.error.empty() ? "boot presentation tick failed"
                                  : tick.error;
      }
      return false;
    }
    return true;
  };

  dg::ps4app::RuntimeEngine engine(config);
  std::string error;
  CHECK_MSG(engine.initialize(&error), error);
  CHECK(engine.videoService() == &service);
  CHECK(presenter.stats().uploads == 0u);
  CHECK(presenter.stats().presents == 0u);

  CHECK_MSG(engine.start(&error), error);
  CHECK(engine.running());
  CHECK(engine.status().boot_slice_ok);
  CHECK(engine.status().boot_reached_title);
  CHECK(engine.status().boot_phase == "title");
  CHECK(engine.status().boot_logo_uri == kLogoUri);
  CHECK(preload_calls == 1);

  const dg::runtime::VideoServiceStats& svc = service.stats();
  CHECK(svc.preloads == 1u);
  CHECK(svc.preloadFailures == 0u);
  CHECK(svc.playCalls == 1u);
  CHECK(svc.ends == 1u);
  CHECK(svc.uploadFailures == 0u);
  CHECK(svc.framesPresented == 10u);
  CHECK(svc.framesDropped == 0u);
  CHECK(svc.lastFrameIndex == 9u);
  CHECK(service.state() == dg::runtime::VideoServiceState::Idle);

  const dg::render::ps4::Ps4VideoPresenterStats& ps = presenter.stats();
  std::cout << "  fake: boot_ticks=" << engine.status().boot_ticks
            << " uploads=" << ps.uploads << " presents=" << ps.presents
            << " movie_draws=" << ps.movieDraws
            << " movie_skips=" << ps.movieSkips
            << " texture_creates=" << ps.textureCreates
            << " texture_updates=" << ps.textureUpdates
            << " texture_destroys=" << ps.textureDestroys
            << " closed=" << ps.closedCalls
            << " presentation_ticks=" << presentation.ticks()
            << " presented_ticks=" << presentation.presentedTicks() << "\n";

  CHECK(ps.uploadFailures == 0u);
  CHECK(ps.uploads == svc.framesPresented);
  CHECK(ps.uploads == 10u);
  CHECK(ps.configureCalls >= 1u);
  CHECK(ps.textureCreates == 1u);
  CHECK(ps.textureDestroys == 1u);
  CHECK(ps.closedCalls >= 1u);

  // The boot logo must actually reach the display while start() runs:
  // Ps4VideoPresenter::present() draws the movie quad and ends every frame.
  // The 1 s logo spans at least 60 boot ticks (dt = 1/60 s); one presentation
  // (beginFrame -> movie draw -> endFrame) must happen per logo tick, and the
  // last tick is the end-of-stream tick that holds the final frame.
  CHECK(tick_calls == static_cast<int>(ps.presents));
  CHECK(ps.presents >= 60u);
  CHECK(ps.presents <= static_cast<std::uint64_t>(engine.status().boot_ticks));
  CHECK(ps.movieDraws == ps.presents);
  CHECK(ps.movieDraws >= 10u);
  CHECK(ps.movieDrawFailures == 0u);
  CHECK(ps.presentFailures == 0u);
  CHECK(ps.endFailures == 0u);
  CHECK(ps.beginFailures == 0u);
  CHECK(ps.overlayCalls == 0u);  // boot-safe empty overlay
  CHECK(presentation.presentedTicks() == ps.presents);
  CHECK(presentation.ticks() == ps.presents);
  CHECK(presentation.overlayTicks() == 0u);
  CHECK(renderer.stats().frame_index == ps.presents);

  // The last presented frame is the final decoded frame (index 9) of the
  // 8x8@10fps synthetic logo, aspect-fit as a 36x36 centered quad on the
  // 64x36 surface: center pixels show frame 9's color, corners stay black.
  std::vector<std::uint8_t> fb;
  CHECK_MSG(captureFrame(renderer, fb), "captureFrame after engine.start");
  CHECK(fb.size() ==
        static_cast<std::size_t>(kSurfaceWidth) * kSurfaceHeight * 4u);
  const dg::render::Color expected_movie = frameColor(9);
  const dg::render::Color expected_clear = dg::render::Color::black();
  const dg::render::Color center =
      pixelAt(fb, kSurfaceWidth, kSurfaceWidth / 2, kSurfaceHeight / 2);
  const dg::render::Color left_inside =
      pixelAt(fb, kSurfaceWidth, 15, kSurfaceHeight / 2);
  const dg::render::Color corner = pixelAt(fb, kSurfaceWidth, 0, 0);
  CHECK_MSG(colorClose(center, expected_movie),
            "center pixel is the last logo frame");
  CHECK_MSG(colorClose(left_inside, expected_movie),
            "movie quad spans the fitted 36x36 rect");
  CHECK_MSG(colorClose(corner, expected_clear),
            "letterbox corner stays clear color");

  // Emulating the first pumped frames after start(): the logo already ended
  // and released its texture, so stepFrame-style ticks present the title
  // overlay only (no extra movie draws, no failure).
  const std::uint64_t draws_after_boot = ps.movieDraws;
  const std::uint64_t presents_after_boot = ps.presents;
  int overlay_calls = 0;
  for (int i = 0; i < 3; ++i) {
    const dg::runtime::Ps4VideoPresentationTick tick =
        presentation.tick(1.0 / 60.0,
                          [&overlay_calls](
                              dg::render::Renderer&,
                              const dg::render::ps4::Ps4VideoPresentContext&,
                              std::string*) {
                            ++overlay_calls;
                            return true;
                          });
    CHECK(tick.ok);
    CHECK(!tick.active);
    CHECK(!tick.context.movieVisible);
  }
  CHECK(overlay_calls == 3);
  CHECK(presenter.stats().movieDraws == draws_after_boot);
  CHECK(presenter.stats().presents == presents_after_boot + 3u);
  CHECK(presenter.stats().movieSkips >= 3u);
  CHECK(presentation.overlayTicks() == 3u);
  CHECK(presentation.ticks() == presenter.stats().presents);
  CHECK(service.state() == dg::runtime::VideoServiceState::Idle);

  engine.shutdown();
  CHECK(!engine.initialized());
  CHECK(engine.videoService() == nullptr);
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
  const std::filesystem::path cache_default =
      "C:/dgps4-cache/analysis/video/PUKEY_GODDESS_SHOT_TRICK/Content/"
      "Bacchus/Movie/Logo/T_PRERENDER_OP_EN.mp4";
  if (std::filesystem::exists(cache_default)) {
    return cache_default.generic_string();
  }
  return {};
}

void test_real_original_logo_presents_during_engine_start() {
  std::cout << "[test] real original boot logo presents through the unified "
               "presenter during RuntimeEngine::start() (OpenH264)\n";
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

  TempDir dir("fix05_a33_real_logo");
  const std::filesystem::path app0 = dir.path() / "app0";
  std::error_code ec;
  std::filesystem::create_directories(app0 / "movies", ec);
  CHECK(!ec);
  std::filesystem::copy_file(
      std::filesystem::path(logo_path), app0 / "movies" / "movie_68.mp4",
      std::filesystem::copy_options::overwrite_existing, ec);
  CHECK(!ec);

  dg::render::Renderer renderer;
  CHECK_MSG(initSoftware(renderer, kSurfaceWidth, kSurfaceHeight),
            "software renderer init");
  dg::render::ps4::Ps4VideoPresenter presenter(renderer);
  dg::runtime::Ps4VideoPresentationConfig pres_cfg;
  dg::runtime::VideoServiceConfig service_cfg =
      dg::runtime::makePs4VideoServiceConfig(presenter, pres_cfg);
  service_cfg.paths.app0Root = app0.generic_string();
  service_cfg.paths.app0Mount = "/app0";
  // Wall-clock fallback when the audio path is not feeding the PS4 audio-out
  // clock yet (a44/a10 audio output integration is separate); this mirrors the
  // current runtime where Ps4AudioOutClock has no submitGrain() until audio is
  // wired and VideoPlayer stalls out to wall time.
  dg::runtime::VideoService service(service_cfg);
  std::string error;
  dg::runtime::ManifestValidationReport report;
  const std::string manifest_path =
      std::string(DG_BOOT_LOGO_TEST_REPO_ROOT) +
      "/analysis/video/prepared_movies_manifest.json";
  CHECK_MSG(service.loadManifest(manifest_path, &report, &error), error);
  CHECK(report.ok);
  CHECK(report.videosChecked == 85u);
  CHECK(service.catalog().size() == 85u);
  dg::runtime::Ps4VideoPresentation presentation(service, presenter);

  std::string backend_name;
  dg::video::VideoInfo video_info;
  double preload_duration = 0.0;
  int preload_calls = 0;
  // Mid-logo surface capture: frame ~486 is a bright storyboard frame (the
  // final 12 frames of the original logo are a fade-to-black), so the test
  // proves both that decoded frames reach the display and that the last
  // presented frame is the end-of-stream black frame.
  std::vector<std::uint8_t> mid_fb;
  dg::render::ps4::Ps4VideoPresentContext mid_ctx;
  bool mid_captured = false;
  int tick_calls = 0;
  dg::ps4app::RuntimeEngineConfig config =
      baseEngineConfig(dir, "present_real");
  config.shared_video_service = &service;
  config.shared_video_preload =
      [&](std::string_view key, std::string* err) {
        ++preload_calls;
        if (!presentation.preload(key, err)) return false;
        backend_name = service.player().backendName();
        video_info = service.player().info();
        preload_duration = service.durationSeconds();
        return true;
      };
  // Mirrors ps4_entry.cpp -> Ps4RuntimePorts::tickBootVideo().
  config.shared_video_tick = [&](double dt, std::string* err) {
    ++tick_calls;
    const dg::runtime::Ps4VideoPresentationTick tick =
        presentation.tick(dt, dg::render::ps4::Ps4VideoOverlayCallback{});
    if (!tick.ok) {
      if (err != nullptr) {
        *err = tick.error.empty() ? "boot presentation tick failed"
                                  : tick.error;
      }
      return false;
    }
    if (!mid_captured && tick.context.movieVisible &&
        tick.context.frameIndex >= 480u && tick.context.frameIndex <= 520u) {
      std::vector<std::uint8_t> fb;
      std::string cap_error;
      if (captureFrame(renderer, fb)) {
        mid_fb = std::move(fb);
        mid_ctx = tick.context;
        mid_captured = true;
      }
    }
    return true;
  };

  dg::ps4app::RuntimeEngine engine(config);
  CHECK_MSG(engine.initialize(&error), error);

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
  CHECK(engine.status().boot_logo_uri == kLogoUri);
  CHECK(preload_calls == 1);
  CHECK(backend_name == "ps4-openh264-software-decode");
  CHECK(video_info.width == 1920u && video_info.height == 1080u);
  CHECK_NEAR(video_info.fps, 24.0, 1e-6);
  CHECK(video_info.frameCount == 973u);
  CHECK_NEAR(preload_duration, kLogoDuration, 1e-5);

  const dg::runtime::VideoServiceStats& svc = service.stats();
  const dg::render::ps4::Ps4VideoPresenterStats& ps = presenter.stats();
  std::cout << "  real-logo: backend=" << backend_name
            << " video=" << video_info.width << "x" << video_info.height
            << " fps=" << video_info.fps
            << " frames=" << video_info.frameCount
            << " duration=" << preload_duration
            << " boot_ticks=" << engine.status().boot_ticks
            << " uploads=" << ps.uploads << " presents=" << ps.presents
            << " movie_draws=" << ps.movieDraws
            << " movie_skips=" << ps.movieSkips
            << " texture_creates=" << ps.textureCreates
            << " texture_updates=" << ps.textureUpdates
            << " texture_destroys=" << ps.textureDestroys
            << " closed=" << ps.closedCalls
            << " presentation_ticks=" << presentation.ticks()
            << " presented_ticks=" << presentation.presentedTicks()
            << " service_frames=" << svc.framesPresented
            << " service_dropped=" << svc.framesDropped
            << " service_last_frame=" << svc.lastFrameIndex
            << " wall_updates=" << svc.wallDrivenUpdates
            << " audio_updates=" << svc.audioDrivenUpdates
            << " fallback_updates=" << svc.audioFallbackUpdates
            << " ends=" << svc.ends << " elapsed_ms=" << elapsed_ms << "\n";

  CHECK(svc.preloads == 1u);
  CHECK(svc.preloadFailures == 0u);
  CHECK(svc.playCalls == 1u);
  CHECK(svc.ends == 1u);
  CHECK(svc.uploadFailures == 0u);
  CHECK(service.state() == dg::runtime::VideoServiceState::Idle);
  // Every decoded/considered source frame is either uploaded (presented) or
  // explicitly counted as dropped: 962 + 11 = 973 with the stalled audio-out
  // clock fallback (973 + 0 when audio sync is disabled).
  CHECK(svc.framesPresented >= 950u);
  CHECK(svc.framesPresented <= 973u);
  CHECK(svc.framesPresented + svc.framesDropped == 973u);
  CHECK(svc.lastFrameIndex == 972u);

  CHECK(ps.uploadFailures == 0u);
  CHECK(ps.uploads == svc.framesPresented);
  CHECK(ps.configureCalls >= 1u);
  CHECK(ps.textureCreates == 1u);
  CHECK(ps.textureDestroys == 1u);
  CHECK(ps.closedCalls >= 1u);

  // Every boot-logo tick must present (beginFrame -> movie draw -> endFrame):
  // the 973-frame 24 fps logo spans ~2433 ticks at the boot slice's 60 Hz dt.
  CHECK(tick_calls == static_cast<int>(ps.presents));
  CHECK(ps.presents >= 2400u);
  CHECK(ps.presents <= static_cast<std::uint64_t>(engine.status().boot_ticks));
  CHECK(ps.movieDraws == ps.presents);
  CHECK(ps.movieDrawFailures == 0u);
  CHECK(ps.presentFailures == 0u);
  CHECK(ps.endFailures == 0u);
  CHECK(ps.beginFailures == 0u);
  CHECK(ps.overlayCalls == 0u);  // boot-safe empty overlay
  CHECK(presentation.presentedTicks() == ps.presents);
  CHECK(presentation.ticks() == ps.presents);
  CHECK(presentation.overlayTicks() == 0u);
  CHECK(renderer.stats().frame_index == ps.presents);

  // Mid-logo surface (frame ~486): decoded movie pixels are on the display.
  CHECK_MSG(mid_captured, "mid-logo frame captured through the presenter");
  CHECK(mid_ctx.movieVisible);
  CHECK(mid_ctx.frameIndex >= 480u && mid_ctx.frameIndex <= 520u);
  CHECK(mid_ctx.mediaTimeSeconds >= 19.5 && mid_ctx.mediaTimeSeconds <= 22.0);
  CHECK(mid_fb.size() ==
        static_cast<std::size_t>(kSurfaceWidth) * kSurfaceHeight * 4u);
  std::size_t mid_nonblack = 0;
  for (std::size_t i = 0; i + 3 < mid_fb.size(); i += 4) {
    if (mid_fb[i] != 0 || mid_fb[i + 1] != 0 || mid_fb[i + 2] != 0) {
      ++mid_nonblack;
    }
  }
  std::cout << "  real-logo: mid_frame=" << mid_ctx.frameIndex
            << " mid_media_time=" << mid_ctx.mediaTimeSeconds
            << " mid_nonblack_pixels=" << mid_nonblack << "/"
            << static_cast<std::size_t>(kSurfaceWidth) * kSurfaceHeight
            << "\n";
  CHECK(mid_nonblack > 1000u);

  // Final surface after the end-of-stream tick: the original logo fades to
  // black on its last 12 frames (frame 972 is fully black), so the last
  // presented frame must be black (not an earlier bright frame left on
  // screen, and not one of the 11 stall-fallback skipped frames).
  std::vector<std::uint8_t> fb;
  CHECK_MSG(captureFrame(renderer, fb), "captureFrame after real logo");
  CHECK(fb.size() ==
        static_cast<std::size_t>(kSurfaceWidth) * kSurfaceHeight * 4u);
  std::size_t nonblack = 0;
  for (std::size_t i = 0; i + 3 < fb.size(); i += 4) {
    if (fb[i] != 0 || fb[i + 1] != 0 || fb[i + 2] != 0) ++nonblack;
  }
  std::cout << "  real-logo: final_nonblack_pixels=" << nonblack << "/"
            << static_cast<std::size_t>(kSurfaceWidth) * kSurfaceHeight
            << "\n";
  CHECK(nonblack == 0u);

  engine.shutdown();
  CHECK(!engine.initialized());
  CHECK(engine.videoService() == nullptr);
}

}  // namespace

int main() {
  test_fake_logo_presents_during_engine_start();
  test_real_original_logo_presents_during_engine_start();

  if (dg::runtime::test::g_failures == 0) {
    std::printf("dg_ps4_boot_logo_present_tests: PASS checks=%d\n",
                dg::runtime::test::g_checks);
    return 0;
  }
  std::printf("dg_ps4_boot_logo_present_tests: %d failure(s) of %d checks\n",
              dg::runtime::test::g_failures, dg::runtime::test::g_checks);
  return 1;
}
