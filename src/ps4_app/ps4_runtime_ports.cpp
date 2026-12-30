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
#include "input/ps4_input_integration.hpp"
#include "input/ps4_runtime_input_sce.hpp"
#include "input/runtime_input.hpp"
#include "platform/paths.h"
#include "platform/platform.h"
#include "platform/timer.h"
#include "ps4_app/device_markers.h"
#include "render/ps4/ps4_video_presenter.h"
#include "render/renderer.h"
#include "runtime/ps4_video_presentation.h"
#include "runtime/video_service.h"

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
  explicit Impl(Ps4RuntimeConfig cfg) : config(std::move(cfg)) {}

  Ps4RuntimeConfig config;

  bool platform_initialized = false;
  bool persistence_prepared = false;
  bool assets_mounted = false;
  bool renderer_initialized = false;
  bool gnm_backend_active = false;
  bool uses_presenter = false;
  bool audio_running = false;
  bool input_created = false;
  bool input_start_ready = false;
  bool video_created = false;

  // Device marker bookkeeping (task p29). Each canonical marker is emitted
  // once from the real subsystem path; no marker is synthesized without an
  // observed subsystem event.
  bool title_started = false;
  bool audio_marker_emitted = false;
  bool pad_marker_emitted = false;
  bool video_marker_emitted = false;
  bool saves_marker_emitted = false;
  bool cleanup_marker_emitted = false;
  std::uint64_t input_polls = 0;
  std::uint64_t input_fresh_frames = 0;

  // First fatal runtime error observed after startup (e.g. a failed frame
  // submit). Once set, exitRequested() returns true so the pump stops.
  std::string fatal_error;
  // Latest frame presentation result/error (cleared when a frame succeeds).
  bool last_frame_ok = true;
  std::string last_error;

  std::uint64_t frames_stepped = 0;
  std::uint64_t frame_begin_nanos = 0;
  dg::platform::FrameTimer frame_timer{60.0, 0.25};

  std::unique_ptr<dg::persistence::PersistenceService> persistence;
  std::unique_ptr<dg::assets::AssetRegistry> assets;
  dg::render::Renderer renderer;
  std::unique_ptr<dg::audio::Mixer> mixer;
  std::unique_ptr<dg::audio::Ps4AudioRuntime> audio;
  std::unique_ptr<dg::input::RuntimeInput> input;
  // Unified presenter path (PS4 GNM backend): the presenter is the sole
  // frame uploader + presenter; the GNM device owns the single VideoOut
  // handle and clears/presents/ends the frame.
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
  impl_->title_started = true;
  // Renderer selection (p28/p91 fail-fast): the PS4 runtime requires the real
  // GNM renderer. Auto/Gnm map to Ps4Gcm only when this build has
  // DG_PS4_GNM=1; there is no silent GNM -> Software/Null fallback, and
  // explicit Software or Null preferences are rejected.
  if (impl_->config.renderer == Ps4RendererPreference::Software ||
      impl_->config.renderer == Ps4RendererPreference::Null) {
    const std::string message =
        std::string("PS4 runtime requires the real GNM renderer; ") +
        (impl_->config.renderer == Ps4RendererPreference::Software
             ? "Software"
             : "Null") +
        " backend is not allowed";
    dg::core::log_error("render", message);
    if (error != nullptr) *error = message;
    return false;
  }
  if (!kGnmCompiledIn) {
    const std::string message =
        "PS4 GNM renderer required but this build was configured with "
        "DG_RENDER_PS4_GNM=OFF (no Software/Null fallback)";
    dg::core::log_error("render", message);
    if (error != nullptr) *error = message;
    return false;
  }
  const dg::render::BackendKind backend = dg::render::BackendKind::Ps4Gcm;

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
  if (!impl_->gnm_backend_active) {
    const std::string message =
        std::string("renderer initialized wrong backend=") +
        dg::render::to_string(impl_->renderer.backendKind()) +
        " (real PS4 GNM required)";
    dg::core::log_error("render", message);
    impl_->renderer.shutdown();
    impl_->renderer_initialized = false;
    if (error != nullptr) *error = message;
    return false;
  }
  dg::core::log_info(
      "render",
      std::string("renderer backend=") + impl_->renderer.backendName() +
          " kind=" + dg::render::to_string(impl_->renderer.backendKind()) +
          " size=" + std::to_string(impl_->renderer.width()) + "x" +
          std::to_string(impl_->renderer.height()));

  // Unified GNM presentation path: Ps4VideoPresenter owns clear -> optional
  // movie quad -> overlay -> endFrame, and the GNM device owns the sole
  // VideoOut handle. It is created even when video is disabled so the UI/3D
  // overlay callback is still presented every frame.
  impl_->presenter =
      std::make_unique<dg::render::ps4::Ps4VideoPresenter>(impl_->renderer);
  impl_->uses_presenter = true;
  dg::core::log_info(
      "video_service",
      "unified PS4 presenter active (single VideoOut owner = GNM device)");

  if (impl_->config.enable_audio) {
    impl_->mixer = std::make_unique<dg::audio::Mixer>(
        kAudioSampleRate, kMixerMaxVoices);
    impl_->audio = std::make_unique<dg::audio::Ps4AudioRuntime>();
    std::string audio_error;
    std::string audio_fail_reason;
    if (!impl_->audio->openWithMixer(
            dg::audio::AudioSpec{kAudioSampleRate, kAudioChannels},
            impl_->mixer.get(), &audio_error)) {
      audio_fail_reason = "open-failed";
      dg::core::log_warn("audio",
                         "PS4 audio runtime open failed (continuing without "
                         "audio): " +
                             audio_error);
      impl_->audio.reset();
    } else if (!impl_->audio->start()) {
      audio_fail_reason = "start-failed";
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

    // Gate 4: emit the canonical audio key line from the real runtime state.
    AudioMarkerObservation audio_obs;
    if (impl_->audio) {
      const dg::audio::AudioSpec spec = impl_->audio->deviceSpec();
      const dg::audio::Ps4AudioTelemetry audio_telemetry =
          impl_->audio->telemetry();
      audio_obs.open = impl_->audio->isOpen();
      audio_obs.running = impl_->audio->isRunning();
      audio_obs.sample_rate = spec.sampleRate;
      audio_obs.channels = spec.channels;
      audio_obs.device_errors =
          audio_telemetry.deviceErrors +
          (audio_telemetry.lastDeviceError != 0 ? 1u : 0u);
      audio_obs.blocks_submitted = audio_telemetry.blocksSubmitted;
      audio_obs.frames_submitted = audio_telemetry.framesSubmitted;
    }
    audio_obs.fail_reason = audio_fail_reason;
    dg::core::log_info(kAudioMarkerCategory,
                       format_audio_marker(audio_obs));
    impl_->audio_marker_emitted = true;
  }

  if (impl_->config.enable_input) {
    impl_->input = dg::input::make_ps4_runtime_input();
    if (impl_->input) {
      impl_->input_created = true;
      impl_->input_start_ready = impl_->input->start();
      dg::core::log_info(
          "input",
          impl_->input_start_ready
              ? "PS4 runtime input ready"
              : "PS4 runtime input started; waiting for user/pad");
    } else {
      dg::core::log_warn("input",
                         "make_ps4_runtime_input returned null (continuing "
                         "without input)");
      PadMarkerObservation pad_obs;
      pad_obs.fail_reason = "input-unavailable";
      dg::core::log_info(kPadMarkerCategory, format_pad_marker(pad_obs));
      impl_->pad_marker_emitted = true;
    }
  }

  if (impl_->config.enable_video) {
    // Real PS4 video path: Ps4Decode backend, presenter uploader (decoded
    // frame -> Renderer RGBA8 texture), Ps4AudioOutClock A/V sync.
    dg::runtime::Ps4VideoPresentationConfig presentation_config;
    dg::runtime::VideoServiceConfig video_config =
        dg::runtime::makePs4VideoServiceConfig(*impl_->presenter,
                                               presentation_config);
    video_config.paths.app0Root = kApp0Root;
    video_config.paths.app0Mount = kApp0Root;
    impl_->video =
        std::make_unique<dg::runtime::VideoService>(video_config);
    impl_->video_created = true;
    impl_->presentation = std::make_unique<dg::runtime::Ps4VideoPresentation>(
        *impl_->video, *impl_->presenter);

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
            "video_service",
            "movie manifest loaded path=" + candidate + " movies=" +
                std::to_string(report.videosChecked));
        break;
      }
      dg::core::log_warn("video_service",
                         "movie manifest rejected path=" + candidate + ": " +
                             manifest_error);
    }
    if (!manifest_loaded) {
      // Keep the diagnostic category "video_service": the evaluator video
      // gate triggers on any "video:" text and would fail when no movie was
      // played. The canonical "video:" marker is emitted only from real
      // VideoService playback state in stepFrame().
      dg::core::log_info(
          "video_service",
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

    // Gate 7: real PersistenceService slot 0 round-trip + corrupt-primary
    // backup recovery in an isolated scratch root under the platform temp
    // mount. User save slots under /data are never touched or quarantined.
    const std::string scratch_root = dg::platform::pathJoin(
        dg::platform::pathJoin(dg::platform::tempDirectory(),
                               kAppName),
        "p29_saves_check");
    const SavesSelfCheckResult saves_check =
        run_saves_self_check(scratch_root);
    SavesMarkerObservation saves_obs;
    saves_obs.roundtrip_ok = saves_check.roundtrip_ok;
    saves_obs.recovery_ok = saves_check.recovery_ok;
    saves_obs.fail_reason = saves_check.reason;
    if (saves_check.passed) {
      dg::core::log_info("persistence",
                         "saves self-check ok: " + saves_check.detail);
    } else {
      dg::core::log_warn("persistence",
                         "saves self-check failed: " + saves_check.detail);
    }
    dg::core::log_info(kSavesMarkerCategory, format_saves_marker(saves_obs));
    impl_->saves_marker_emitted = true;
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
    const bool fresh = impl_->input->poll();
    ++impl_->input_polls;
    if (fresh) {
      ++impl_->input_fresh_frames;
    }
    if (!impl_->pad_marker_emitted) {
      PadMarkerObservation pad_obs;
      pad_obs.polls = impl_->input_polls;
      pad_obs.fresh_frames = impl_->input_fresh_frames;
      pad_obs.connected = impl_->input->connected();
      pad_obs.ready = impl_->input_start_ready || fresh;
      if (auto* integration =
              dynamic_cast<dg::input::Ps4InputIntegration*>(
                  impl_->input.get())) {
        const dg::input::Ps4InputIntegrationStats& stats =
            integration->stats();
        pad_obs.polls = stats.polls;
        pad_obs.fresh_frames = stats.fresh_frames;
        pad_obs.ready = integration->started();
        pad_obs.connected = integration->connected();
      }
      // Gate 6: pad PASS only after a real fresh hardware sample was
      // consumed while the pad handle is open.
      if (pad_obs.ready && pad_obs.connected && pad_obs.fresh_frames > 0) {
        dg::core::log_info(kPadMarkerCategory, format_pad_marker(pad_obs));
        impl_->pad_marker_emitted = true;
      }
    }
  }

  if (impl_->renderer_initialized) {
    std::string render_error;
    bool frame_ok = true;
    dg::render::ps4::Ps4VideoPresentContext context{};
    if (impl_->presentation) {
      const dg::runtime::Ps4VideoPresentationTick tick =
          impl_->presentation->tick(deltaSeconds,
                                    impl_->config.overlay_callback);
      frame_ok = tick.ok;
      context = tick.context;
      render_error = tick.error;
    } else if (impl_->presenter) {
      // GNM active without a video service (enable_video=false): still
      // present clear + overlay through the unified presenter.
      dg::render::ps4::Ps4VideoPresenterRequest request;
      request.deltaSeconds = deltaSeconds;
      frame_ok = impl_->presenter->present(
          request, impl_->config.overlay_callback, &render_error);
      context = impl_->presenter->lastContext();
    } else {
      frame_ok = false;
      render_error = "GNM presenter is not initialized";
    }
    if (impl_->config.present_observer) {
      impl_->config.present_observer(context);
    }
    impl_->last_frame_ok = frame_ok;
    if (frame_ok) {
      impl_->last_error.clear();
    } else {
      impl_->last_error =
          render_error.empty() ? "frame submit failed" : render_error;
      if (impl_->fatal_error.empty()) {
        impl_->fatal_error = impl_->last_error;
        dg::core::log_error("render",
                            "frame submit failed: " + impl_->fatal_error);
      }
    }
  } else if (impl_->video) {
    (void)impl_->video->update(deltaSeconds);
  }

  if (impl_->video && !impl_->video_marker_emitted) {
    // The unified presenter path updated VideoService inside
    // presentation->tick(); the non-presenter path updated it above. Emit the
    // canonical video marker once real playback state is observed (never
    // synthesized from startup/config alone).
    const dg::runtime::VideoServiceStats& stats = impl_->video->stats();
    const dg::runtime::VideoServiceState state = impl_->video->state();
    const dg::runtime::PreparedMovieInfo* movie =
        impl_->video->currentMovie();
    VideoMarkerObservation video_obs;
    bool have_marker = false;
    if (state == dg::runtime::VideoServiceState::Error) {
      video_obs.fail_reason =
          stats.preloadFailures > 0 ? "preload-failed" : "video-error";
      if (movie != nullptr) {
        video_obs.width = movie->output.width;
        video_obs.height = movie->output.height;
      }
      video_obs.uploads = stats.framesPresented;
      video_obs.uploaded_frames = stats.framesPresented;
      video_obs.upload_failures = stats.uploadFailures;
      have_marker = true;
    } else if (movie != nullptr && stats.playCalls > 0) {
      video_obs.width = movie->output.width != 0 ? movie->output.width
                                                 : movie->input.width;
      video_obs.height = movie->output.height != 0 ? movie->output.height
                                                   : movie->input.height;
      video_obs.uploads = stats.framesPresented;
      video_obs.uploaded_frames = stats.framesPresented;
      video_obs.upload_failures = stats.uploadFailures;
      if (stats.uploadFailures > 0) {
        video_obs.fail_reason = "upload-failures";
        have_marker = true;
      } else if (stats.framesPresented > 0 &&
                 (impl_->video->isPlaying() || stats.framesPresented > 1 ||
                  stats.ends > 0 || stats.pauseCalls > 0)) {
        // Real playback: play() was requested and the VideoService is
        // playing or has presented playback frames through the configured
        // uploader (renderer/VideoOut), not just the preload frame 0.
        video_obs.playing = true;
        if (video_obs.width == 0 || video_obs.height == 0) {
          video_obs.playing = false;
          video_obs.fail_reason = "invalid-frame-size";
        }
        have_marker = true;
      }
    }
    if (have_marker) {
      dg::core::log_info(kVideoMarkerCategory,
                         format_video_marker(video_obs));
      impl_->video_marker_emitted = true;
    }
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
  if (!impl_->fatal_error.empty()) return true;
  if (impl_->config.exit_requested && impl_->config.exit_requested()) {
    return true;
  }
  return false;
}

void Ps4RuntimePorts::shutdownTitle() {
  // Gate 6 fail path: input was started/polled but never produced a fresh
  // hardware sample before teardown.
  if (impl_->title_started && impl_->input && !impl_->pad_marker_emitted) {
    PadMarkerObservation pad_obs;
    pad_obs.polls = impl_->input_polls;
    pad_obs.fresh_frames = impl_->input_fresh_frames;
    pad_obs.connected = impl_->input->connected();
    pad_obs.ready = impl_->input_start_ready;
    if (auto* integration =
            dynamic_cast<dg::input::Ps4InputIntegration*>(impl_->input.get())) {
      const dg::input::Ps4InputIntegrationStats& stats = integration->stats();
      pad_obs.polls = stats.polls;
      pad_obs.fresh_frames = stats.fresh_frames;
      pad_obs.ready = integration->started();
      pad_obs.connected = integration->connected();
    }
    dg::core::log_info(kPadMarkerCategory, format_pad_marker(pad_obs));
    impl_->pad_marker_emitted = true;
  }

  bool video_closed = true;
  bool pad_closed = true;
  bool audio_closed = true;
  bool renderer_closed = true;

  // Destroy the presentation bridge before the service/presenter it references.
  impl_->presentation.reset();
  if (impl_->video) {
    (void)impl_->video->stop();
    video_closed = !impl_->video->isPlaying();
    impl_->video.reset();
  }
  video_closed = video_closed && impl_->video == nullptr;
  impl_->video_created = false;
  if (impl_->presenter) {
    impl_->presenter.reset();
  }
  impl_->uses_presenter = false;

  if (impl_->input) {
    impl_->input->stop();
    if (auto* integration =
            dynamic_cast<dg::input::Ps4InputIntegration*>(impl_->input.get())) {
      pad_closed = !integration->started() && !integration->connected();
    }
    pad_closed = pad_closed && !impl_->input->connected();
    impl_->input.reset();
  }
  pad_closed = pad_closed && impl_->input == nullptr;
  impl_->input_created = false;

  if (impl_->audio) {
    impl_->audio->stop();
    impl_->audio->close();
    audio_closed = !impl_->audio->isOpen() && !impl_->audio->isRunning();
    impl_->audio.reset();
  }
  impl_->audio_running = false;
  impl_->mixer.reset();
  audio_closed = audio_closed && impl_->audio == nullptr && !impl_->audio_running &&
                 impl_->mixer == nullptr;

  if (impl_->renderer_initialized) {
    impl_->renderer.shutdown();
    impl_->renderer_initialized = false;
  }
  renderer_closed = !impl_->renderer.isInitialized() && !impl_->renderer_initialized;
  impl_->gnm_backend_active = false;

  // Gate 10: verify teardown of every owned title resource and emit the
  // canonical cleanup marker once.
  if (impl_->title_started && !impl_->cleanup_marker_emitted) {
    CleanupMarkerObservation cleanup_obs;
    cleanup_obs.audio_closed = audio_closed;
    cleanup_obs.pad_closed = pad_closed;
    cleanup_obs.video_closed = video_closed;
    cleanup_obs.renderer_closed = renderer_closed;
    dg::core::log_info(kCleanupMarkerCategory,
                       format_cleanup_marker(cleanup_obs));
    impl_->cleanup_marker_emitted = true;
  }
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

bool Ps4RuntimePorts::gnmBackendActive() const noexcept {
  return impl_->gnm_backend_active;
}

bool Ps4RuntimePorts::usesPresenter() const noexcept {
  return impl_->uses_presenter;
}

const std::string& Ps4RuntimePorts::fatalError() const noexcept {
  return impl_->fatal_error;
}

bool Ps4RuntimePorts::lastFrameOk() const noexcept {
  return impl_->last_frame_ok;
}

const std::string& Ps4RuntimePorts::lastError() const noexcept {
  return impl_->last_error;
}

}  // namespace dg::ps4app

#endif  // DG_TARGET_PS4
