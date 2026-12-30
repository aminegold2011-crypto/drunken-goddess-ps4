#include "ps4_app/ps4_runtime_ports.h"

#if defined(DG_TARGET_PS4) && DG_TARGET_PS4

#include <chrono>
#include <cstddef>
#include <cstdint>
#include <memory>
#include <string>
#include <utility>
#include <vector>

#include "assets/asset_registry.h"
#include "core/log.h"
#include "dg/audio/audio_types.hpp"
#include "dg/audio/mixer.hpp"
#include "dg/audio/ps4_audio_runtime.hpp"
#include "dg/persistence/service.hpp"
#include "input/ps4_runtime_input_sce.hpp"
#include "input/runtime_input.hpp"
#include "platform/paths.h"
#include "platform/platform.h"
#include "platform/timer.h"
#include "ps4_app/replay_runtime_input.hpp"
#include "render/ps4/ps4_video_presenter.h"
#include "render/renderer.h"
#include "runtime/ps4_video_presentation.h"
#include "runtime/video_service.h"
#include "video/ps4_videoout.h"
#if defined(DG_PS4_APP_HAVE_VIDEOOUT_ORBIS) && DG_PS4_APP_HAVE_VIDEOOUT_ORBIS
#include "video/ps4_videoout_orbis.h"
#endif

namespace dg::ps4app {
namespace {

constexpr const char* kAppName = "DrunkenGoddessReflux";
constexpr const char* kAssetRootDefault = "/app0/assets";
constexpr const char* kApp0Root = "/app0";
constexpr const char* kDefaultMoviesManifest =
    "/app0/movies/prepared_movies_manifest.json";
constexpr std::uint32_t kAudioSampleRate = 48000;
constexpr std::uint16_t kAudioChannels = 2;
constexpr std::size_t kMixerMaxVoices = 64;
constexpr std::uint64_t kFramePeriodNanos = 1000000000ULL / 60ULL;

#if defined(DG_PS4_GNM) && DG_PS4_GNM
constexpr bool kGnmCompiledIn = true;
#else
constexpr bool kGnmCompiledIn = false;
#endif

}  // namespace

struct Ps4RuntimePorts::Impl {
  explicit Impl(Ps4RuntimeConfig cfg)
      : config(std::move(cfg)), state_telemetry(config.telemetry) {}

  Ps4RuntimeConfig config;
  RuntimeStateTelemetry state_telemetry;

  bool platform_initialized = false;
  bool persistence_prepared = false;
  bool assets_mounted = false;
  bool renderer_initialized = false;
  bool gnm_backend_active = false;
  bool uses_presenter = false;
  bool audio_running = false;
  bool input_created = false;
  bool video_created = false;
  bool render_error_logged = false;

  std::uint64_t frames_stepped = 0;
  std::uint64_t frame_begin_nanos = 0;
  dg::platform::FrameTimer frame_timer{60.0, 0.25};

  std::unique_ptr<dg::persistence::PersistenceService> persistence;
  std::unique_ptr<dg::assets::AssetRegistry> assets;
  dg::render::Renderer renderer;
  std::unique_ptr<dg::audio::Mixer> mixer;
  std::unique_ptr<dg::audio::Ps4AudioRuntime> audio;
  std::unique_ptr<dg::input::RuntimeInput> input;
  // Non-owning view of `input` when it is a ReplayRuntimeInput (replay_path).
  ReplayRuntimeInput* replay_input = nullptr;
#if defined(DG_PS4_APP_HAVE_VIDEOOUT_ORBIS) && DG_PS4_APP_HAVE_VIDEOOUT_ORBIS
  dg::video::Ps4OrbisVideoClock video_clock;
  dg::video::Ps4OrbisVideoOutDevice video_device;
  dg::video::Ps4OrbisDirectMemoryAllocator video_allocator;
  std::unique_ptr<dg::video::Ps4VideoOutUploader> video_uploader;
#endif
  // Unified presenter path (PS4 GNM backend): the presenter is the sole
  // uploader + frame presenter; the GNM device owns the single VideoOut handle.
  std::unique_ptr<dg::render::ps4::Ps4VideoPresenter> presenter;
  std::unique_ptr<dg::runtime::VideoService> video;
  std::unique_ptr<dg::runtime::Ps4VideoPresentation> presentation;
};

Ps4RuntimePorts::Ps4RuntimePorts(Ps4RuntimeConfig config)
    : impl_(std::make_unique<Impl>(std::move(config))) {}

Ps4RuntimePorts::~Ps4RuntimePorts() {
  if (impl_) {
    shutdownTitle();
    shutdownPackage();
    shutdownPlatform();
    // Guarantee the real-flow STATE_SUMMARY record even when the caller did
    // not call finishStateTelemetry() explicitly. The bound Telemetry (if any)
    // must outlive the ports; detach with attachTelemetry(nullptr) otherwise.
    if (!impl_->state_telemetry.finished()) {
      (void)impl_->state_telemetry.finish(impl_->frames_stepped);
    }
  }
}

bool Ps4RuntimePorts::initializePlatform(std::string* error) {
  std::string detail;
  if (!dg::platform::initialize(&detail)) {
    if (error != nullptr) {
      *error = detail.empty() ? "platform initialize failed" : detail;
    }
    return false;
  }
  impl_->platform_initialized = true;

  dg::platform::AppPathOptions app_paths;
  app_paths.appName = kAppName;
  const dg::platform::AppPaths paths = dg::platform::resolveAppPaths(app_paths);
  std::string dir_error;
  if (!dg::platform::ensureAppDirectories(paths, &dir_error)) {
    dg::core::log_warn("platform",
                       "could not create application directories: " + dir_error);
  } else {
    dg::core::log_info("platform",
                       "app paths save=" + paths.saveDir + " cache=" +
                           paths.cacheDir + " log=" + paths.logDir);
  }
  return true;
}

bool Ps4RuntimePorts::preparePackage(std::string* error) {
  (void)error;

  if (impl_->config.enable_persistence) {
    dg::persistence::PersistencePathOptions path_options;
    path_options.app_name = kAppName;
    if (!impl_->config.save_root_override.empty()) {
      path_options.root_override = impl_->config.save_root_override;
    }
    impl_->persistence =
        std::make_unique<dg::persistence::PersistenceService>(
            dg::persistence::PersistenceService::for_platform(path_options));
    impl_->persistence_prepared = true;

    const dg::save::Result<void> dirs =
        impl_->persistence->ensure_directories();
    if (!dirs.ok()) {
      dg::core::log_warn("persistence",
                         "ensure_directories failed: " +
                             dirs.error().message);
    }
    const dg::persistence::BootstrapResult boot =
        impl_->persistence->bootstrap();
    if (!boot.ok) {
      dg::core::log_warn("persistence",
                         "bootstrap failed: " + boot.detail);
    } else {
      dg::core::log_info(
          "persistence",
          "save root=" + impl_->persistence->paths().root +
              " legacy=" +
              (impl_->persistence->paths().legacy_root.empty()
                   ? std::string("<none>")
                   : impl_->persistence->paths().legacy_root) +
              " settings_created=" +
              (boot.settings_created ? "1" : "0"));
    }
  }

  if (impl_->config.enable_assets) {
    impl_->assets = std::make_unique<dg::assets::AssetRegistry>();
    dg::assets::AssetRegistry::MountOptions mount_options;
    mount_options.asset_root =
        impl_->config.asset_root.empty() ? std::string(kAssetRootDefault)
                                         : impl_->config.asset_root;
    const dg::assets::Status status =
        dg::assets::AssetRegistry::mount(mount_options, *impl_->assets);
    if (!status.ok()) {
      dg::core::log_warn(
          "assets",
          "asset manifest mount failed (continuing without mounted assets): " +
              status.message);
    } else {
      impl_->assets_mounted = true;
      dg::core::log_info(
          "assets",
          "mounted root=" + impl_->assets->root() + " entries=" +
              std::to_string(impl_->assets->entries().size()) + " packs=" +
              std::to_string(impl_->assets->packs().size()));
    }
  }
  return true;
}

bool Ps4RuntimePorts::prepareTitle(std::string* error) {
  // Renderer selection (p28):
  //   Auto     -> real PS4 GNM (Ps4Gcm) when compiled with DG_PS4_GNM=1;
  //               otherwise the legacy software_renderer selection.
  //   Gnm      -> Ps4Gcm (fails with a clear error when GNM is not compiled).
  //   Software -> CPU rasterizer.
  //   Null     -> headless command tracker.
  // No silent fallback from GNM to a black-frame backend: a GNM initialization
  // failure is reported through *error.
  dg::render::BackendKind backend = dg::render::BackendKind::Software;
  switch (impl_->config.renderer) {
    case Ps4RendererPreference::Auto:
      if (kGnmCompiledIn) {
        backend = dg::render::BackendKind::Ps4Gcm;
      } else {
        backend = impl_->config.software_renderer
                      ? dg::render::BackendKind::Software
                      : dg::render::BackendKind::Null;
      }
      break;
    case Ps4RendererPreference::Gnm:
      backend = dg::render::BackendKind::Ps4Gcm;
      break;
    case Ps4RendererPreference::Software:
      backend = dg::render::BackendKind::Software;
      break;
    case Ps4RendererPreference::Null:
      backend = dg::render::BackendKind::Null;
      break;
  }

  dg::render::RendererConfig renderer_config;
  renderer_config.backend = backend;
  renderer_config.width = impl_->config.render_width;
  renderer_config.height = impl_->config.render_height;
  renderer_config.title = "Drunken Goddess Reflux";
  std::string detail;
  if (!impl_->renderer.initialize(renderer_config, &detail)) {
    if (error != nullptr) {
      *error = detail.empty()
                   ? std::string("renderer initialize failed (backend=") +
                         dg::render::to_string(backend) + ")"
                   : detail;
    }
    return false;
  }
  impl_->renderer_initialized = true;
  impl_->gnm_backend_active =
      impl_->renderer.backendKind() == dg::render::BackendKind::Ps4Gcm;
  dg::core::log_info(
      "render",
      std::string("renderer backend=") + impl_->renderer.backendName() +
          " kind=" + dg::render::to_string(impl_->renderer.backendKind()) +
          " size=" + std::to_string(impl_->renderer.width()) + "x" +
          std::to_string(impl_->renderer.height()));

  // On the real GNM backend the unified Ps4VideoPresenter owns frame
  // presentation (clear -> optional movie quad -> overlay -> endFrame) and the
  // GNM device owns the sole VideoOut handle. It is created even when video is
  // disabled so the UI/3D overlay callback is still presented every frame.
  if (impl_->gnm_backend_active) {
    impl_->presenter =
        std::make_unique<dg::render::ps4::Ps4VideoPresenter>(impl_->renderer);
    impl_->uses_presenter = true;
    dg::core::log_info(
        "video",
        "unified PS4 presenter active (single VideoOut owner = GNM device)");
  }

  if (impl_->config.enable_audio) {
    impl_->mixer = std::make_unique<dg::audio::Mixer>(
        kAudioSampleRate, kMixerMaxVoices);
    impl_->audio = std::make_unique<dg::audio::Ps4AudioRuntime>();
    std::string audio_error;
    if (!impl_->audio->openWithMixer(
            dg::audio::AudioSpec{kAudioSampleRate, kAudioChannels},
            impl_->mixer.get(), &audio_error)) {
      dg::core::log_warn("audio",
                         "PS4 audio runtime open failed (continuing without "
                         "audio): " +
                             audio_error);
      impl_->audio.reset();
    } else if (!impl_->audio->start()) {
      impl_->audio->close();
      impl_->audio.reset();
      dg::core::log_warn("audio",
                         "PS4 audio runtime start failed (continuing without "
                         "audio)");
    } else {
      impl_->audio_running = true;
      dg::core::log_info("audio",
                         "PS4 audio runtime started (48000 Hz stereo, "
                         "mixer=48000/64 voices)");
    }
  }

  if (impl_->config.enable_input) {
    if (!impl_->config.replay_path.empty()) {
      // Console replay path: deterministic input from a recorded .dgrp/JSON
      // replay instead of the live DualShock 4 pipeline. A missing/invalid
      // replay file aborts startup so it is never silently ignored.
      std::string replay_error;
      std::unique_ptr<ReplayRuntimeInput> replay =
          ReplayRuntimeInput::load_from_file(impl_->config.replay_path,
                                             dg::input::default_keyboard_config(),
                                             &replay_error);
      if (!replay) {
        if (error != nullptr) {
          *error = "replay input load failed: " + replay_error;
        }
        return false;
      }
      impl_->replay_input = replay.get();
      impl_->input = std::move(replay);
      impl_->input_created = true;
      const bool ready = impl_->input->start();
      dg::core::log_info(
          "input",
          "PS4 replay input " + std::string(ready ? "ready" : "start failed") +
              " path=" + impl_->config.replay_path +
              " frames=" + std::to_string(impl_->replay_input->frame_count()));
      if (!ready) {
        if (error != nullptr) {
          *error = "replay input start failed: " + impl_->config.replay_path;
        }
        return false;
      }
    } else {
      impl_->input = dg::input::make_ps4_runtime_input();
      if (impl_->input) {
        impl_->input_created = true;
        const bool ready = impl_->input->start();
        dg::core::log_info(
            "input",
            ready ? "PS4 runtime input ready"
                  : "PS4 runtime input started; waiting for user/pad");
      } else {
        dg::core::log_warn("input",
                           "make_ps4_runtime_input returned null (continuing "
                           "without input)");
      }
    }
  }

  if (impl_->config.enable_video) {
    dg::runtime::VideoServiceConfig video_config;
    video_config.paths.app0Root = kApp0Root;
    video_config.paths.app0Mount = kApp0Root;
    if (impl_->uses_presenter && impl_->presenter) {
      // Real PS4 video path: Ps4Decode backend, presenter uploader (decoded
      // frame -> Renderer RGBA8 texture), Ps4AudioOutClock A/V sync.
      dg::runtime::Ps4VideoPresentationConfig presentation_config;
      video_config = dg::runtime::makePs4VideoServiceConfig(
          *impl_->presenter, presentation_config);
      video_config.paths.app0Root = kApp0Root;
      video_config.paths.app0Mount = kApp0Root;
    } else {
      video_config.backend = dg::runtime::VideoBackendKind::Auto;
      video_config.audioSync = dg::runtime::AudioSyncMode::AudioMaster;
#if defined(DG_PS4_APP_HAVE_VIDEOOUT_ORBIS) && DG_PS4_APP_HAVE_VIDEOOUT_ORBIS
      impl_->video_uploader = std::make_unique<dg::video::Ps4VideoOutUploader>(
          &impl_->video_device, &impl_->video_clock, &impl_->video_allocator);
      video_config.uploader = impl_->video_uploader.get();
#endif
      video_config.renderer = &impl_->renderer;
    }
    impl_->video =
        std::make_unique<dg::runtime::VideoService>(video_config);
    impl_->video_created = true;
    if (impl_->uses_presenter && impl_->presenter) {
      impl_->presentation = std::make_unique<dg::runtime::Ps4VideoPresentation>(
          *impl_->video, *impl_->presenter);
    }

    std::vector<std::string> candidates;
    if (!impl_->config.movies_manifest_path.empty()) {
      candidates.push_back(impl_->config.movies_manifest_path);
    } else {
      candidates.push_back(kDefaultMoviesManifest);
      candidates.push_back(
          "/app0/assets/prepared_movies_manifest.json");
      candidates.push_back("/app0/prepared_movies_manifest.json");
    }
    bool manifest_loaded = false;
    for (const std::string& candidate : candidates) {
      if (!dg::platform::fileExists(candidate)) {
        continue;
      }
      dg::runtime::ManifestValidationReport report;
      std::string manifest_error;
      if (impl_->video->loadManifest(candidate, &report, &manifest_error)) {
        manifest_loaded = true;
        dg::core::log_info(
            "video",
            "movie manifest loaded path=" + candidate + " movies=" +
                std::to_string(report.videosChecked));
        break;
      }
      dg::core::log_warn("video",
                         "movie manifest rejected path=" + candidate + ": " +
                             manifest_error);
    }
    if (!manifest_loaded) {
      dg::core::log_info(
          "video",
          "no prepared movie manifest found under /app0; video service idle "
          "(pack /app0/movies/prepared_movies_manifest.json to enable movies)");
    }
  }
  return true;
}

bool Ps4RuntimePorts::enterInteractive(std::string* error) {
  (void)error;
  if (impl_->persistence) {
    const bool has_save = impl_->persistence->has_game_save();
    dg::core::log_info("persistence",
                       std::string("interactive ready has_game_save=") +
                           (has_save ? "1" : "0"));
  }
  dg::core::log_info("app", "interactive ready");
  return true;
}

double Ps4RuntimePorts::beginFrame() {
  impl_->frame_begin_nanos = dg::platform::monotonicNanos();
  return impl_->frame_timer.tick();
}

void Ps4RuntimePorts::stepFrame(double deltaSeconds) {
  ++impl_->frames_stepped;
  const std::uint64_t step_start = dg::platform::monotonicNanos();

  if (impl_->input) {
    (void)impl_->input->poll();
  }

  if (impl_->renderer_initialized) {
    std::string render_error;
    bool frame_ok = true;
    if (impl_->uses_presenter && impl_->presenter) {
      dg::render::ps4::Ps4VideoPresentContext context;
      if (impl_->presentation) {
        const dg::runtime::Ps4VideoPresentationTick tick =
            impl_->presentation->tick(deltaSeconds,
                                      impl_->config.overlay_callback);
        frame_ok = tick.ok;
        context = tick.context;
        render_error = tick.error;
      } else {
        // GNM active without a video service (enable_video=false): still
        // present clear + overlay through the unified presenter.
        dg::render::ps4::Ps4VideoPresenterRequest request;
        request.deltaSeconds = deltaSeconds;
        frame_ok = impl_->presenter->present(
            request, impl_->config.overlay_callback, &render_error);
        context = impl_->presenter->lastContext();
      }
      if (impl_->config.present_observer) {
        impl_->config.present_observer(context);
      }
    } else {
      if (impl_->video) {
        (void)impl_->video->update(deltaSeconds);
      }
      dg::render::ps4::Ps4VideoPresentContext context;
      context.surfaceWidth = impl_->renderer.width();
      context.surfaceHeight = impl_->renderer.height();
      context.frameIndex = dg::render::ps4::kNoVideoFrame;
      context.pacerFrameIndex = dg::render::ps4::kNoVideoFrame;
      if (impl_->config.present_observer) {
        impl_->config.present_observer(context);
      }
      bool ok = impl_->renderer.beginFrame(dg::render::Color::black(),
                                           &render_error);
      if (ok && impl_->config.overlay_callback) {
        std::string overlay_error;
        if (!impl_->config.overlay_callback(impl_->renderer, context,
                                            &overlay_error)) {
          ok = false;
          render_error = overlay_error.empty()
                             ? "overlay callback rejected frame"
                             : overlay_error;
        }
      }
      if (ok && !impl_->renderer.endFrame(&render_error)) {
        ok = false;
      } else if (!ok) {
        // Overlay failed after beginFrame: leave the renderer outside a frame.
        std::string ignored;
        (void)impl_->renderer.endFrame(&ignored);
      }
      frame_ok = ok;
    }
    if (!frame_ok && !impl_->render_error_logged) {
      impl_->render_error_logged = true;
      dg::core::log_warn(
          "render",
          "frame submit failed (further errors suppressed): " +
              render_error);
    }
  } else if (impl_->video) {
    (void)impl_->video->update(deltaSeconds);
  }

  const std::uint64_t step_nanos =
      dg::platform::monotonicNanos() - step_start;
  if (impl_->config.frame_observer) {
    impl_->config.frame_observer(impl_->frames_stepped, step_nanos);
  }

  if (impl_->config.pace_frames) {
    const std::uint64_t elapsed =
        dg::platform::monotonicNanos() - impl_->frame_begin_nanos;
    if (elapsed < kFramePeriodNanos) {
      dg::platform::sleepFor(
          std::chrono::nanoseconds(kFramePeriodNanos - elapsed));
    }
  }
}

bool Ps4RuntimePorts::exitRequested() const {
  if (impl_->replay_input != nullptr) {
    // End of replay (or a recorded-input consistency error) ends the run.
    if (impl_->replay_input->finished()) return true;
    if (!impl_->replay_input->error().empty()) return true;
  }
  return false;
}

void Ps4RuntimePorts::shutdownTitle() {
  // Destroy the presentation bridge before the service/presenter it references.
  impl_->presentation.reset();
  if (impl_->video) {
    (void)impl_->video->stop();
    impl_->video.reset();
  }
  impl_->video_created = false;
#if defined(DG_PS4_APP_HAVE_VIDEOOUT_ORBIS) && DG_PS4_APP_HAVE_VIDEOOUT_ORBIS
  if (impl_->video_uploader) {
    impl_->video_uploader->closeSurface();
    impl_->video_uploader.reset();
  }
#endif
  if (impl_->presenter) {
    impl_->presenter.reset();
  }
  impl_->uses_presenter = false;
  if (impl_->input) {
    impl_->input->stop();
    impl_->input.reset();
  }
  impl_->replay_input = nullptr;
  impl_->input_created = false;
  if (impl_->audio) {
    impl_->audio->stop();
    impl_->audio->close();
    impl_->audio.reset();
  }
  impl_->audio_running = false;
  impl_->mixer.reset();
  if (impl_->renderer_initialized) {
    impl_->renderer.shutdown();
    impl_->renderer_initialized = false;
  }
  impl_->gnm_backend_active = false;
}

void Ps4RuntimePorts::shutdownPackage() {
  impl_->assets.reset();
  impl_->assets_mounted = false;
  impl_->persistence.reset();
  impl_->persistence_prepared = false;
}

void Ps4RuntimePorts::shutdownPlatform() {
  if (impl_->platform_initialized) {
    dg::platform::shutdown();
    impl_->platform_initialized = false;
  }
}

const Ps4RuntimeConfig& Ps4RuntimePorts::config() const noexcept {
  return impl_->config;
}

std::uint64_t Ps4RuntimePorts::framesStepped() const noexcept {
  return impl_->frames_stepped;
}

RuntimeStateTelemetry& Ps4RuntimePorts::stateTelemetry() noexcept {
  return impl_->state_telemetry;
}

const RuntimeStateTelemetry& Ps4RuntimePorts::stateTelemetry() const noexcept {
  return impl_->state_telemetry;
}

bool Ps4RuntimePorts::finishStateTelemetry(std::uint64_t frame) {
  return impl_->state_telemetry.finish(frame);
}

void Ps4RuntimePorts::attachTelemetry(dg::core::Telemetry* telemetry) noexcept {
  impl_->config.telemetry = telemetry;
  impl_->state_telemetry.bindTelemetry(telemetry);
}

bool Ps4RuntimePorts::gnmBackendActive() const noexcept {
  return impl_->gnm_backend_active;
}

bool Ps4RuntimePorts::usesPresenter() const noexcept {
  return impl_->uses_presenter;
}

}  // namespace dg::ps4app

#endif  // DG_TARGET_PS4
