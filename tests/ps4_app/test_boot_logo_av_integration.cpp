// fix05 helper review test (agent-26): end-to-end A/V boot-logo playback on
// the integrated candidate (owner tip + agent-33 presentation tick + agent-43
// real movie audio chain).
//
// Unlike the single-purpose fix05 suites, this test composes the *merged*
// production path exactly as ps4_entry.cpp / Ps4RuntimePorts wire it on PS4:
//
//   RuntimeEngine::start()
//     -> boot slice (60 Hz fixed dt, synchronous)
//       -> VideoServiceBootLogoBackend
//         -> shared VideoService (Ps4Decode/OpenH264 + Ps4AudioOutClock +
//            MovieAudioPlayback with movieAudioEnabled=true)
//         -> Ps4VideoPresentation::tick() -> Ps4VideoPresenter (software
//            renderer on host)
//   Audio device callback (modelled deterministically, one 60 Hz tick =
//   48000/60 = 800 device frames = 3x256 + 32 grain chunks, rendered through
//   VideoService::movieAudio().renderFloat() before the tick reads the clock)
//
// The audio clock therefore advances at the exact rate the game ticks
// consume it (audioTime == wallTime within floating point), which is the
// condition the real Ps4AudioRuntime callback establishes on console. With
// the stalled-clock fallback (agent-33's real-logo run) 11 of the 973 logo
// frames were dropped (962 presented); here every frame must be presented
// (973 presented, 0 dropped, 0 audio fallbacks) through the real OpenH264 +
// FDK-AAC decoders on the original T_PRERENDER_OP_EN.mp4.
//
// The same A/V run is repeated for:
//   * all three localizations selected by RuntimeEngine system language:
//     EN ("en", movie_68), JP ("ja", movie_69), SC ("zh-Hans", movie_70),
//     each resolving its own original MP4 in the prepared catalog, presenting
//     973/973 frames, and producing pairwise-distinct mid-logo surfaces;
//   * a jittered audio device: every 5th tick runs the present tick before
//     that tick's 800-frame device render, leaving one 1/60 s tick of drift
//     on those ticks.  Still 973/973 presented, 0 dropped, 0 stall fallbacks
//     (max drift 0.0166667 s << 0.5 s stall timeout).
//
// Also exercises the merged lifecycle on two more real originals:
//   T_EVENT_010_090.mp4  (movie_00, 26 frames, 52,000-frame AAC-LC with ctts)
//     preload -> play (audio-master clock) -> 26/26 frames, 0 drops, exact
//     FDK PCM sha256 6c723ebf... -> seek(0.5) -> play -> remaining 28,000
//     frames bit-exact from the seek point.
//   T_FAM_RULE_CUTIN.mp4 (movie_51, 42 frames, no audio track)
//     fail-closed audio (clock unavailable, movieAudio not prepared), wall
//     clock driven, 42/42 frames, 0 drops.
//
// Runs only when the OpenH264 + FDK-AAC host deps are compiled in and the
// original media is locatable (DG_VIDEO_ORIGINAL_DIR / DG_FIX05_LOGO_MP4 or
// the local cache); prints an explicit skip line otherwise. No original media
// is committed (copied into a temp app0 dir and removed).
#include "test_harness.h"

#include <algorithm>
#include <array>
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
#include "video/aac_decoder.h"
#include "video/mp4_movie_audio_source.h"
#include "video/ps4_openh264_hook.h"

#ifndef DG_BOOT_LOGO_TEST_REPO_ROOT
#define DG_BOOT_LOGO_TEST_REPO_ROOT "."
#endif

namespace {

using dg::runtime::test::TempDir;

constexpr const char* kLogoKey = "T_PRERENDER_OP_EN.mp4";
constexpr const char* kLogoUri = "Movie/Logo/T_PRERENDER_OP_EN.mp4";
constexpr const char* kLogoPcmSha256 =
    "ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc";
constexpr const char* kMovie0Key = "T_EVENT_010_090.mp4";
constexpr const char* kMovie0PcmSha256 =
    "6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c";
constexpr const char* kNoAudioKey = "T_FAM_RULE_CUTIN.mp4";

constexpr uint64_t kLogoFrames = 1946000;
constexpr uint64_t kLogoVideoFrames = 973;
constexpr uint64_t kMovie0AudioFrames = 52000;
constexpr uint64_t kMovie0VideoFrames = 26;
constexpr uint64_t kNoAudioVideoFrames = 42;

// 48 kHz device frames consumed per 60 Hz game tick (48000 / 60).
constexpr size_t kFramesPerTick = 800;
constexpr size_t kAudioChannels = 2;

constexpr std::uint32_t kSurfaceWidth = 64;
constexpr std::uint32_t kSurfaceHeight = 36;

float refPcm16ToFloat(int16_t value) {
  float scaled = static_cast<float>(value) / 32767.0f;
  if (scaled > 1.0f) scaled = 1.0f;
  if (scaled < -1.0f) scaled = -1.0f;
  return scaled;
}

std::string sha256Pcm16(const std::vector<int16_t>& pcm, size_t frames) {
  dg::runtime::Sha256 sha;
  sha.update(pcm.data(), frames * kAudioChannels * sizeof(int16_t));
  return sha.finalHex();
}

std::filesystem::path findMovieByName(const std::filesystem::path& root,
                                      const std::string& filename) {
  std::error_code ec;
  if (!std::filesystem::is_directory(root, ec)) return {};
  for (const std::filesystem::directory_entry& entry :
       std::filesystem::recursive_directory_iterator(root, ec)) {
    if (entry.is_regular_file(ec) &&
        entry.path().filename().string() == filename) {
      return entry.path();
    }
  }
  return {};
}

std::filesystem::path locateOriginalMovie(const std::string& filename) {
  if (const char* explicit_logo = std::getenv("DG_FIX05_LOGO_MP4");
      filename == kLogoKey && explicit_logo != nullptr &&
      explicit_logo[0] != '\0') {
    std::error_code ec;
    if (std::filesystem::is_regular_file(explicit_logo, ec)) {
      return std::filesystem::path(explicit_logo);
    }
  }
  if (const char* original_dir = std::getenv("DG_VIDEO_ORIGINAL_DIR");
      original_dir != nullptr && original_dir[0] != '\0') {
    return findMovieByName(std::filesystem::path(original_dir), filename);
  }
  return {};
}

bool loadReferencePcm(const std::filesystem::path& path,
                      uint64_t expectFrames, std::vector<int16_t>* out,
                      std::string* error) {
  dg::video::Mp4MovieAudioPcmSource source;
  std::string localError;
  if (!source.open(path.string(), &localError)) {
    if (error != nullptr) *error = "open: " + localError;
    return false;
  }
  if (source.info().presentedFrames != expectFrames) {
    if (error != nullptr) {
      *error = "presentedFrames=" +
               std::to_string(source.info().presentedFrames) +
               " expected=" + std::to_string(expectFrames);
    }
    return false;
  }
  out->assign(static_cast<size_t>(expectFrames) * kAudioChannels, 0);
  uint64_t got = 0;
  while (got < expectFrames) {
    const size_t n = source.readPcm(
        out->data() + static_cast<size_t>(got) * kAudioChannels,
        static_cast<size_t>(expectFrames - got));
    if (n == 0) break;
    got += n;
  }
  if (got != expectFrames) {
    if (error != nullptr) {
      *error = "short read " + std::to_string(got) + " of " +
               std::to_string(expectFrames);
    }
    return false;
  }
  return true;
}

// Compares live rendered float samples (interleaved stereo) against the FDK
// PCM reference. Exact equality: the feeder's float bridge is v / 32767.0f
// clamped to [-1, 1], identical to refPcm16ToFloat.
size_t countPcmMismatches(const std::vector<float>& live,
                          size_t liveStartFrame,
                          const std::vector<int16_t>& ref,
                          size_t refStartFrame, size_t frames,
                          size_t* firstMismatchSample) {
  size_t mismatches = 0;
  const size_t samples = frames * kAudioChannels;
  const size_t liveBase = liveStartFrame * kAudioChannels;
  const size_t refBase = refStartFrame * kAudioChannels;
  if (live.size() < liveBase + samples ||
      ref.size() < refBase + samples) {
    if (firstMismatchSample != nullptr) *firstMismatchSample = 0;
    return samples;
  }
  for (size_t i = 0; i < samples; ++i) {
    if (live[liveBase + i] != refPcm16ToFloat(ref[refBase + i])) {
      if (mismatches == 0 && firstMismatchSample != nullptr) {
        *firstMismatchSample = i;
      }
      ++mismatches;
    }
  }
  return mismatches;
}

bool allZeroFloat(const float* data, size_t samples) {
  for (size_t i = 0; i < samples; ++i) {
    if (data[i] != 0.0f) return false;
  }
  return true;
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

size_t countNonBlackPixels(const std::vector<std::uint8_t>& fb) {
  size_t nonblack = 0;
  for (std::size_t i = 0; i + 3 < fb.size(); i += 4) {
    if (fb[i] != 0 || fb[i + 1] != 0 || fb[i + 2] != 0) ++nonblack;
  }
  return nonblack;
}

bool copyMovie(const std::filesystem::path& source,
               const std::filesystem::path& app0_movies_dir,
               const std::string& target_name) {
  std::error_code ec;
  std::filesystem::create_directories(app0_movies_dir, ec);
  if (ec) return false;
  std::filesystem::copy_file(source, app0_movies_dir / target_name,
                             std::filesystem::copy_options::overwrite_existing,
                             ec);
  return !ec;
}

std::string sha256Bytes(const std::vector<std::uint8_t>& bytes) {
  dg::runtime::Sha256 sha;
  sha.update(bytes.data(), bytes.size());
  return sha.finalHex();
}

bool loadRealManifest(dg::runtime::VideoService& service) {
  std::string error;
  dg::runtime::ManifestValidationReport report;
  const std::string manifest_path =
      std::string(DG_BOOT_LOGO_TEST_REPO_ROOT) +
      "/analysis/video/prepared_movies_manifest.json";
  if (!service.loadManifest(manifest_path, &report, &error)) {
    std::cerr << "loadManifest failed: " << error << "\n";
    return false;
  }
  if (!report.ok || report.videosChecked != 85u ||
      service.catalog().size() != 85u) {
    std::cerr << "manifest validation: ok=" << report.ok
              << " checked=" << report.videosChecked
              << " catalog=" << service.catalog().size() << "\n";
    return false;
  }
  return true;
}

struct AudioSnapshot {
  bool taken = false;
  int tick = 0;
  uint64_t hardwareFrames = 0;
  dg::runtime::VideoServiceStats serviceStats;
  dg::video::PlaybackStats playerStats;
  dg::video::MovieAudioGrainFeederStats movieStats;
  dg::video::Ps4AudioOutClockStats clockStats;
  bool clockPlaying = false;
};

struct BootLogoCase {
  const char* label;
  const char* key;        // catalog lookup key (original MP4 filename)
  const char* uri;        // BootConfig logo URI for the localization
  const char* language;   // system/ui language that selects the variant
  const char* app0_name;  // prepared manifest output under /app0/movies
  bool jitter_late_audio; // true: every 5th audio callback runs after tick
};

// SHA-256 of each case's captured mid-logo presenter surface (64x36 RGBA at
// frame ~480), keyed by case label.  After all cases run the EN/JP/SC hashes
// are asserted pairwise distinct, proving the selected localized movie's
// pixels (not just its catalog key) reach the presenter.
std::vector<std::pair<std::string, std::string>> g_boot_logo_surface_hashes;

std::string surfaceHashFor(const std::string& label) {
  for (const auto& entry : g_boot_logo_surface_hashes) {
    if (entry.first == label) return entry.second;
  }
  return {};
}

// ---------------------------------------------------------------------------
// A: real boot logo through RuntimeEngine::start() with the merged A/V chain
//    and a deterministically paced 48 kHz audio device.  Shared by the EN,
//    JP and SC localizations plus the late-audio-callback jitter variant.
// ---------------------------------------------------------------------------
void runRealBootLogoCase(const BootLogoCase& c) {
  std::cout << "[test] real original boot logo " << c.label << " (" << c.key
            << "): audio-clock-driven 973/973 frames through merged "
            << "RuntimeEngine + VideoService + Ps4VideoPresentation + "
            << "FDK/OpenH264"
            << (c.jitter_late_audio ? " [audio callback late every 5th tick]"
                                    : "")
            << "\n";
  if (!dg::video::ps4OpenH264HookCompiled()) {
    std::cout << "  skipped (OpenH264 hook not compiled in this build)\n";
    return;
  }
  if (!dg::video::aacDecoderCompiled()) {
    std::cout << "  skipped (FDK-AAC decoder not compiled in this build)\n";
    return;
  }
  const std::filesystem::path logo_path = locateOriginalMovie(c.key);
  if (logo_path.empty()) {
    std::cout << "  skipped (set DG_VIDEO_ORIGINAL_DIR or DG_FIX05_LOGO_MP4 "
                 "to run)\n";
    return;
  }

  // Reference FDK PCM anchor computed directly from the original MP4.
  std::vector<int16_t> ref_pcm;
  std::string ref_error;
  CHECK_MSG(loadReferencePcm(logo_path, kLogoFrames, &ref_pcm, &ref_error),
            ref_error);
  if (ref_pcm.size() != kLogoFrames * kAudioChannels) return;
  const std::string ref_sha = sha256Pcm16(ref_pcm, kLogoFrames);
  CHECK_MSG(ref_sha == kLogoPcmSha256,
            std::string(c.label) + " reference logo PCM sha256=" + ref_sha);

  TempDir dir(std::string("fix05_a26_logo_") + c.label);
  const std::filesystem::path app0 = dir.path() / "app0";
  CHECK_MSG(copyMovie(logo_path, app0 / "movies", c.app0_name),
            std::string("copy logo to temp app0/movies/") + c.app0_name);

  dg::render::Renderer renderer;
  CHECK_MSG(initSoftware(renderer, kSurfaceWidth, kSurfaceHeight),
            "software renderer init");
  dg::render::ps4::Ps4VideoPresenter presenter(renderer);
  dg::runtime::Ps4VideoPresentationConfig pres_cfg;
  dg::runtime::VideoServiceConfig service_cfg =
      dg::runtime::makePs4VideoServiceConfig(presenter, pres_cfg);
  service_cfg.paths.app0Root = app0.generic_string();
  service_cfg.paths.app0Mount = "/app0";
  service_cfg.movieAudioEnabled = true;
  dg::runtime::VideoService service(service_cfg);
  CHECK_MSG(loadRealManifest(service), "load real prepared-movies manifest");
  dg::runtime::Ps4VideoPresentation presentation(service, presenter);

  std::array<float, kFramesPerTick * kAudioChannels> audio_buf{};
  std::vector<float> live_audio;
  live_audio.reserve(2434u * kFramesPerTick * kAudioChannels);

  int tick_calls = 0;
  int preload_calls = 0;
  std::string backend_name;
  dg::video::VideoInfo video_info;
  double preload_duration = 0.0;
  std::vector<std::uint8_t> mid_fb;
  dg::render::ps4::Ps4VideoPresentContext mid_ctx;
  bool mid_captured = false;
  AudioSnapshot ended;

  dg::ps4app::RuntimeEngineConfig config;
  config.repo_root = DG_BOOT_LOGO_TEST_REPO_ROOT;
  config.save_root = (dir.path() / "save_logo_av").generic_string();
  config.language = c.language;
  config.system_language = c.language;
  config.skip_splash = true;
  config.write_boot_outputs = false;
  config.allow_missing_assets = true;
  config.viewport_width = 1280;
  config.viewport_height = 720;
  config.shared_video_service = &service;
  config.shared_video_preload = [&](std::string_view key, std::string* err) {
    ++preload_calls;
    if (!presentation.preload(key, err)) return false;
    backend_name = service.player().backendName();
    video_info = service.player().info();
    preload_duration = service.durationSeconds();
    return true;
  };
  // Mirrors ps4_entry.cpp -> Ps4RuntimePorts::tickBootVideo(): the audio
  // device callback renders 800 frames (48 kHz / 60 Hz tick) before the boot
  // tick advances the service and presents through the unified presenter with
  // the boot-safe (empty) overlay.  For the jitter case every 5th tick runs
  // the presentation tick before that tick's 800-frame device callback render,
  // modelling an audio thread scheduled after the video tick.
  config.shared_video_tick = [&](double dt, std::string* err) {
    ++tick_calls;
    const bool late_audio = c.jitter_late_audio && (tick_calls % 5 == 0);
    const auto render_audio_chunk = [&]() {
      audio_buf.fill(0.0f);
      service.movieAudio().renderFloat(audio_buf.data(), kFramesPerTick);
      live_audio.insert(live_audio.end(), audio_buf.begin(), audio_buf.end());
    };
    if (!late_audio) render_audio_chunk();

    const dg::runtime::Ps4VideoPresentationTick tick =
        presentation.tick(dt, dg::render::ps4::Ps4VideoOverlayCallback{});
    if (late_audio) render_audio_chunk();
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
      if (captureFrame(renderer, fb)) {
        mid_fb = std::move(fb);
        mid_ctx = tick.context;
        mid_captured = true;
      }
    }
    if (!ended.taken &&
        (tick.service.ended ||
         service.state() == dg::runtime::VideoServiceState::Ended)) {
      ended.taken = true;
      ended.tick = tick_calls;
      ended.hardwareFrames = service.ps4AudioClock().hardwareFrames();
      ended.serviceStats = service.stats();
      ended.playerStats = service.playbackStats();
      ended.movieStats = service.movieAudio().stats();
      ended.clockStats = service.ps4AudioClock().stats();
      ended.clockPlaying = service.ps4AudioClock().playing();
    }
    return true;
  };

  dg::ps4app::RuntimeEngine engine(config);
  std::string error;
  CHECK_MSG(engine.initialize(&error), error);
  CHECK(engine.videoService() == &service);
  CHECK(presenter.stats().uploads == 0u);
  CHECK(presenter.stats().presents == 0u);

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
  CHECK(engine.status().boot_logo_uri == c.uri);
  CHECK(!engine.status().boot_language.empty());
  CHECK(preload_calls == 1);
  CHECK(backend_name == "ps4-openh264-software-decode");
  CHECK(video_info.width == 1920u && video_info.height == 1080u);
  CHECK_NEAR(video_info.fps, 24.0, 1e-6);
  CHECK(video_info.frameCount == kLogoVideoFrames);
  CHECK_NEAR(preload_duration, 40.541667, 1e-5);

  const dg::runtime::VideoServiceStats& svc = service.stats();
  const dg::render::ps4::Ps4VideoPresenterStats& ps = presenter.stats();
  CHECK(ended.taken);
  const size_t live_frames = live_audio.size() / kAudioChannels;

  std::cout << "  logo[" << c.label << "]: uri=" << engine.status().boot_logo_uri
            << " boot_language=" << engine.status().boot_language
            << " backend=" << backend_name
            << " video=" << video_info.width << "x" << video_info.height
            << " fps=" << video_info.fps << " frames=" << video_info.frameCount
            << " duration=" << preload_duration
            << " boot_ticks=" << engine.status().boot_ticks
            << " logo_ticks=" << tick_calls << " ended_tick=" << ended.tick
            << " live_audio_frames=" << live_frames
            << " clock_hw_frames=" << ended.hardwareFrames
            << " clock_playing_at_end=" << (ended.clockPlaying ? 1 : 0)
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
            << " audio_updates=" << ended.serviceStats.audioDrivenUpdates
            << " wall_updates=" << ended.serviceStats.wallDrivenUpdates
            << " fallback_updates=" << ended.serviceStats.audioFallbackUpdates
            << " audio_stall_fallbacks="
            << ended.playerStats.audioStallFallbacks
            << " max_audio_drift_s=" << ended.playerStats.maxAudioDriftSeconds
            << " ends=" << svc.ends << " elapsed_ms=" << elapsed_ms << "\n";
  std::cout << "  logo[" << c.label << "] audio: content_frames="
            << ended.movieStats.contentFrames
            << " silence_frames=" << ended.movieStats.silenceFrames
            << " grains=" << ended.movieStats.grainsRendered
            << " full=" << ended.movieStats.fullGrains
            << " partial=" << ended.movieStats.partialGrains
            << " starved=" << ended.movieStats.starvedGrains
            << " paused=" << ended.movieStats.pausedGrains
            << " clock_grains=" << ended.clockStats.grainsSubmitted
            << " clock_content_frames=" << ended.clockStats.contentFrames
            << " clock_silence_frames=" << ended.clockStats.silenceFrames
            << " ref_pcm_sha256=" << ref_sha << "\n";

  // P01-D single shared service and lifecycle counters.
  CHECK(svc.preloads == 1u);
  CHECK(svc.preloadFailures == 0u);
  CHECK(svc.playCalls == 1u);
  CHECK(svc.ends == 1u);
  CHECK(svc.uploadFailures == 0u);
  CHECK(svc.seeks == 0u);
  CHECK(service.state() == dg::runtime::VideoServiceState::Idle);
  CHECK(!service.movieAudio().isPrepared());

  // Real 973-frame logo: every frame presented, none dropped, no fallback.
  CHECK(svc.framesPresented == kLogoVideoFrames);
  CHECK(svc.framesDropped == 0u);
  CHECK(svc.lastFrameIndex == 972u);
  CHECK(ended.tick == tick_calls);
  CHECK(tick_calls >= 2400);
  CHECK(tick_calls <= static_cast<int>(engine.status().boot_ticks));
  CHECK(ended.serviceStats.audioDrivenUpdates ==
        static_cast<uint64_t>(tick_calls));
  CHECK(ended.serviceStats.wallDrivenUpdates == 0u);
  CHECK(ended.serviceStats.audioFallbackUpdates == 0u);
  CHECK(ended.playerStats.audioDrivenUpdates ==
        static_cast<uint64_t>(tick_calls));
  CHECK(ended.playerStats.wallDrivenUpdates == 0u);
  CHECK(ended.playerStats.audioFallbackUpdates == 0u);
  CHECK(ended.playerStats.audioStallFallbacks == 0u);
  if (c.jitter_late_audio) {
    // A late render on tick k leaves the clock at (k-1)/60 while wall time is
    // k/60: exactly one frame of 1/60 s drift, caught up on tick k+1.  Well
    // below the 0.5 s audio stall timeout, so still audio-driven with no
    // dropped frames and no stall fallback.
    CHECK_NEAR(ended.playerStats.maxAudioDriftSeconds, 1.0 / 60.0, 1e-8);
  } else {
    CHECK(ended.playerStats.maxAudioDriftSeconds < 1e-9);
  }
  CHECK(ended.playerStats.framesDropped == 0u);
  CHECK(ended.playerStats.decodeFailures == 0u);
  CHECK(ended.playerStats.uploadFailures == 0u);
  CHECK(ended.playerStats.framesPresented == kLogoVideoFrames);

  // The audio device consumed exactly 800 frames per tick and drove the clock.
  CHECK(live_frames == static_cast<size_t>(tick_calls) * kFramesPerTick);
  CHECK(ended.hardwareFrames == live_frames);
  CHECK(!ended.clockPlaying);  // paused when the movie reached its end
  CHECK(ended.movieStats.contentFrames == kLogoFrames);
  CHECK(ended.movieStats.framesRendered == live_frames);
  CHECK(ended.movieStats.silenceFrames == live_frames - kLogoFrames);
  CHECK(ended.movieStats.grainsRendered ==
        static_cast<uint64_t>(tick_calls) * 4u);  // 3x256 + 32 per tick
  CHECK(ended.movieStats.pausedGrains == 0u);
  CHECK(ended.movieStats.starvedGrains == 2u);   // tick 2433 chunks 3+4
  CHECK(ended.movieStats.partialGrains == 1u);   // tick 2433 chunk 2 (144/256)
  CHECK(ended.movieStats.fullGrains == 9729u);
  CHECK(ended.clockStats.grainsSubmitted ==
        static_cast<uint64_t>(tick_calls) * 4u);
  CHECK(ended.clockStats.framesOutput == live_frames);
  CHECK(ended.clockStats.contentFrames == kLogoFrames);
  CHECK(ended.clockStats.silenceFrames == live_frames - kLogoFrames);

  // Every live-rendered audio frame matches the FDK-AAC PCM reference
  // (sha256 ca3949c3...) bit-exactly; the 400 tail frames are digital silence.
  size_t first_bad = 0;
  const size_t mismatches =
      countPcmMismatches(live_audio, 0, ref_pcm, 0, kLogoFrames, &first_bad);
  CHECK_MSG(mismatches == 0u,
            "live logo audio mismatches=" + std::to_string(mismatches) +
                " first_sample=" + std::to_string(first_bad));
  CHECK_MSG(allZeroFloat(live_audio.data() + kLogoFrames * kAudioChannels,
                         (live_frames - kLogoFrames) * kAudioChannels),
            "logo tail audio padding is zero");

  // Presenter/presentation: one present per boot tick, one movie draw per
  // present, single texture lifetime, zero failures.
  CHECK(ps.uploadFailures == 0u);
  CHECK(ps.uploads == svc.framesPresented);
  CHECK(ps.uploads == kLogoVideoFrames);
  CHECK(ps.configureCalls >= 1u);
  CHECK(ps.textureCreates == 1u);
  CHECK(ps.textureDestroys == 1u);
  CHECK(ps.closedCalls >= 1u);
  CHECK(ps.presents == static_cast<std::uint64_t>(tick_calls));
  CHECK(ps.movieDraws == ps.presents);
  CHECK(ps.movieSkips == 0u);
  CHECK(ps.movieDrawFailures == 0u);
  CHECK(ps.presentFailures == 0u);
  CHECK(ps.beginFailures == 0u);
  CHECK(ps.endFailures == 0u);
  CHECK(ps.overlayCalls == 0u);
  CHECK(presentation.presentedTicks() == ps.presents);
  CHECK(presentation.ticks() == ps.presents);
  CHECK(presentation.overlayTicks() == 0u);
  CHECK(renderer.stats().frame_index == ps.presents);

  // Mid-logo surface (frame ~480) shows decoded pixels; final frame 972 is
  // the black fade tail.
  CHECK_MSG(mid_captured, "mid-logo frame captured through the presenter");
  CHECK(mid_ctx.movieVisible);
  CHECK(mid_ctx.frameIndex >= 480u && mid_ctx.frameIndex <= 520u);
  CHECK(mid_ctx.mediaTimeSeconds >= 19.5 && mid_ctx.mediaTimeSeconds <= 22.0);
  const size_t mid_nonblack = countNonBlackPixels(mid_fb);
  const std::string mid_surface_sha = sha256Bytes(mid_fb);
  g_boot_logo_surface_hashes.emplace_back(c.label, mid_surface_sha);
  std::cout << "  logo[" << c.label << "] surface: mid_frame="
            << mid_ctx.frameIndex
            << " mid_media_time=" << mid_ctx.mediaTimeSeconds
            << " mid_nonblack=" << mid_nonblack << "/"
            << static_cast<size_t>(kSurfaceWidth) * kSurfaceHeight
            << " mid_surface_sha256=" << mid_surface_sha << "\n";
  CHECK(mid_nonblack > 1000u);

  std::vector<std::uint8_t> fb;
  CHECK_MSG(captureFrame(renderer, fb), "captureFrame after boot logo");
  CHECK(fb.size() ==
        static_cast<std::size_t>(kSurfaceWidth) * kSurfaceHeight * 4u);
  const size_t final_nonblack = countNonBlackPixels(fb);
  std::cout << "  logo[" << c.label << "] surface: final_nonblack="
            << final_nonblack << "/"
            << static_cast<std::size_t>(kSurfaceWidth) * kSurfaceHeight
            << "\n";
  CHECK(final_nonblack == 0u);

  engine.shutdown();
  CHECK(!engine.initialized());
  CHECK(engine.videoService() == nullptr);
}

void testRealBootLogoAudioDriven() {
  runRealBootLogoCase({"EN", kLogoKey, kLogoUri, "en", "movie_68.mp4",
                       false});
}

void testLocalizedBootLogoVariants() {
  // Original boot flow selects the logo by system language: "ja" -> JP,
  // "zh-Hans" -> SC (exact case-insensitive switch recovered in
  // boot_sequence.cpp logo_variant_for_language).  All three localized
  // movies are 973 frames / 40.541667 s 1920x1080 24 fps with the same AAC
  // stream (FFmpeg PCM sha 4a828b2f... for EN/JP/SC); the runtime must resolve
  // each catalog key to its own movie_69/movie_70 file and play it to the end
  // through the same merged A/V path.
  runRealBootLogoCase({"JP", "T_PRERENDER_OP_JP.mp4",
                       "Movie/Logo/T_PRERENDER_OP_JP.mp4", "ja",
                       "movie_69.mp4", false});
  runRealBootLogoCase({"SC", "T_PRERENDER_OP_SC.mp4",
                       "Movie/Logo/T_PRERENDER_OP_SC.mp4", "zh-Hans",
                       "movie_70.mp4", false});
  const std::string en_hash = surfaceHashFor("EN");
  const std::string jp_hash = surfaceHashFor("JP");
  const std::string sc_hash = surfaceHashFor("SC");
  // Only compare the localized surfaces when the real-media cases ran. A
  // clean checkout without original media (or without OpenH264/FDK-AAC) has
  // no surfaces to compare; the default ctest environment must still pass.
  // Once any variant ran, all three must have produced a hash and differ.
  if (en_hash.empty() && jp_hash.empty() && sc_hash.empty()) {
    std::cout << "  localized logo surface-hash checks skipped (original "
                 "EN/JP/SC logos and OpenH264/FDK-AAC not available in this "
                 "environment)\n";
    return;
  }
  CHECK(!en_hash.empty());
  CHECK(!jp_hash.empty());
  CHECK(!sc_hash.empty());
  CHECK_MSG(en_hash != jp_hash, "EN and JP logo surfaces are identical");
  CHECK_MSG(en_hash != sc_hash, "EN and SC logo surfaces are identical");
  CHECK_MSG(jp_hash != sc_hash, "JP and SC logo surfaces are identical");
}

void testRealBootLogoJitteredAudioCallback() {
  // Console robustness: the audio thread can run after the boot video tick.
  // Rendering every 5th tick's 800 frames after presentation.tick must not
  // drop frames or trip the 0.5 s stall fallback; drift stays at one 1/60 s
  // tick on those ticks.
  runRealBootLogoCase({"EN-jitter", kLogoKey, kLogoUri, "en",
                       "movie_68.mp4", true});
}

// ---------------------------------------------------------------------------
// B: real content movie T_EVENT_010_090.mp4 (movie_00): audio-master clock,
//    full playback + seek/play replay through the merged service.
// ---------------------------------------------------------------------------
void testRealMovie0AudioClockAndSeek() {
  std::cout << "[test] real original movie_00 (T_EVENT_010_090.mp4): "
               "audio-clock play 26/26 + seek(0.5)/play replay\n";
  if (!dg::video::ps4OpenH264HookCompiled() ||
      !dg::video::aacDecoderCompiled()) {
    std::cout << "  skipped (OpenH264/FDK-AAC not compiled in this build)\n";
    return;
  }
  const std::filesystem::path movie0_path = locateOriginalMovie(kMovie0Key);
  if (movie0_path.empty()) {
    std::cout << "  skipped (set DG_VIDEO_ORIGINAL_DIR to run)\n";
    return;
  }

  std::vector<int16_t> ref_pcm;
  std::string ref_error;
  CHECK_MSG(
      loadReferencePcm(movie0_path, kMovie0AudioFrames, &ref_pcm, &ref_error),
      ref_error);
  if (ref_pcm.size() != kMovie0AudioFrames * kAudioChannels) return;
  const std::string ref_sha = sha256Pcm16(ref_pcm, kMovie0AudioFrames);
  CHECK_MSG(ref_sha == kMovie0PcmSha256,
            "reference movie0 PCM sha256=" + ref_sha);

  TempDir dir("fix05_a26_movie0_av");
  const std::filesystem::path app0 = dir.path() / "app0";
  CHECK_MSG(copyMovie(movie0_path, app0 / "movies", "movie_00.mp4"),
            "copy movie0 to temp app0/movies/movie_00.mp4");

  dg::render::Renderer renderer;
  CHECK_MSG(initSoftware(renderer, kSurfaceWidth, kSurfaceHeight),
            "software renderer init");
  dg::render::ps4::Ps4VideoPresenter presenter(renderer);
  dg::runtime::Ps4VideoPresentationConfig pres_cfg;
  dg::runtime::VideoServiceConfig service_cfg =
      dg::runtime::makePs4VideoServiceConfig(presenter, pres_cfg);
  service_cfg.paths.app0Root = app0.generic_string();
  service_cfg.paths.app0Mount = "/app0";
  service_cfg.movieAudioEnabled = true;
  dg::runtime::VideoService service(service_cfg);
  CHECK_MSG(loadRealManifest(service), "load real prepared-movies manifest");
  dg::runtime::Ps4VideoPresentation presentation(service, presenter);

  std::string error;
  CHECK_MSG(presentation.preload(kMovie0Key, &error), error);
  CHECK(service.state() == dg::runtime::VideoServiceState::Ready);
  CHECK(std::string(service.player().backendName()) == "ps4-openh264-software-decode");
  const dg::video::VideoInfo& info = service.videoInfo();
  CHECK(info.width == 1320u && info.height == 600u);
  CHECK_NEAR(info.fps, 24.0, 1e-6);
  CHECK(info.frameCount == kMovie0VideoFrames);
  CHECK_NEAR(service.durationSeconds(), 13.0 / 12.0, 1e-6);
  CHECK(service.hasAudioTrack());
  CHECK(service.movieAudio().isPrepared());
  CHECK(service.movieAudio().presentedFrames() == kMovie0AudioFrames);
  CHECK_NEAR(service.movieAudio().durationSeconds(), 13.0 / 12.0, 1e-9);
  auto& clock = service.ps4AudioClock();
  CHECK(clock.available());
  CHECK(clock.isAnchored());
  CHECK(!clock.playing());
  CHECK(clock.hardwareFrames() == 0u);
  CHECK(service.stats().framesPresented == 1u);  // preload frame 0 upload
  CHECK(presenter.stats().uploads == 1u);

  CHECK(service.play(0.0));
  CHECK(service.state() == dg::runtime::VideoServiceState::Playing);
  CHECK(clock.playing());

  std::array<float, kFramesPerTick * kAudioChannels> audio_buf{};
  std::vector<float> live;
  live.reserve(70u * kFramesPerTick * kAudioChannels);
  bool ended = false;
  int ticks = 0;
  dg::runtime::VideoServiceStats end_service_stats;
  dg::video::PlaybackStats end_player_stats;
  dg::video::MovieAudioGrainFeederStats end_movie_stats;
  dg::video::Ps4AudioOutClockStats end_clock_stats;
  for (int i = 0; i < 400; ++i) {
    ++ticks;
    audio_buf.fill(0.0f);
    service.movieAudio().renderFloat(audio_buf.data(), kFramesPerTick);
    live.insert(live.end(), audio_buf.begin(), audio_buf.end());
    const dg::runtime::Ps4VideoPresentationTick tick =
        presentation.tick(1.0 / 60.0,
                          dg::render::ps4::Ps4VideoOverlayCallback{});
    CHECK_MSG(tick.ok, tick.error);
    if (!tick.ok) return;
    if (tick.service.ended ||
        service.state() == dg::runtime::VideoServiceState::Ended) {
      ended = true;
      end_service_stats = service.stats();
      end_player_stats = service.playbackStats();
      end_movie_stats = service.movieAudio().stats();
      end_clock_stats = clock.stats();
      break;
    }
  }
  CHECK_MSG(ended, "movie0 ended");
  if (!ended) return;

  std::cout << "  movie0: ticks=" << ticks << " frames=" << info.frameCount
            << " uploads=" << presenter.stats().uploads
            << " presents=" << presenter.stats().presents
            << " presented=" << end_service_stats.framesPresented
            << " dropped=" << end_service_stats.framesDropped
            << " last_frame=" << end_service_stats.lastFrameIndex
            << " audio_updates=" << end_service_stats.audioDrivenUpdates
            << " wall_updates=" << end_service_stats.wallDrivenUpdates
            << " fallback_updates=" << end_service_stats.audioFallbackUpdates
            << " stall_fallbacks=" << end_player_stats.audioStallFallbacks
            << " max_drift_s=" << end_player_stats.maxAudioDriftSeconds
            << " clock_hw=" << clock.hardwareFrames()
            << " pcm_sha256=" << ref_sha << "\n";

  CHECK(ticks == 65);
  CHECK(end_service_stats.preloads == 1u);
  CHECK(end_service_stats.preloadFailures == 0u);
  CHECK(end_service_stats.playCalls == 1u);
  CHECK(end_service_stats.ends == 1u);
  CHECK(end_service_stats.uploadFailures == 0u);
  CHECK(end_service_stats.framesPresented == kMovie0VideoFrames);
  CHECK(end_service_stats.framesDropped == 0u);
  CHECK(end_service_stats.lastFrameIndex == 25u);
  CHECK(end_service_stats.audioDrivenUpdates == static_cast<uint64_t>(ticks));
  CHECK(end_service_stats.wallDrivenUpdates == 0u);
  CHECK(end_service_stats.audioFallbackUpdates == 0u);
  CHECK(end_player_stats.audioDrivenUpdates == static_cast<uint64_t>(ticks));
  CHECK(end_player_stats.wallDrivenUpdates == 0u);
  CHECK(end_player_stats.audioFallbackUpdates == 0u);
  CHECK(end_player_stats.audioStallFallbacks == 0u);
  CHECK(end_player_stats.maxAudioDriftSeconds < 1e-9);
  CHECK(end_player_stats.framesDropped == 0u);
  CHECK(end_player_stats.uploadFailures == 0u);
  CHECK(end_player_stats.decodeFailures == 0u);
  CHECK(clock.hardwareFrames() == kMovie0AudioFrames);
  CHECK(clock.hardwareFrames() ==
        static_cast<uint64_t>(ticks) * kFramesPerTick);
  CHECK(!clock.playing());
  CHECK(end_clock_stats.framesOutput == kMovie0AudioFrames);
  CHECK(end_clock_stats.contentFrames == kMovie0AudioFrames);
  CHECK(end_clock_stats.silenceFrames == 0u);
  CHECK(end_movie_stats.contentFrames == kMovie0AudioFrames);
  CHECK(end_movie_stats.framesRendered == kMovie0AudioFrames);
  CHECK(end_movie_stats.silenceFrames == 0u);
  CHECK(end_movie_stats.grainsRendered ==
        static_cast<uint64_t>(ticks) * 4u);
  CHECK(end_movie_stats.fullGrains == end_movie_stats.grainsRendered);
  CHECK(end_movie_stats.starvedGrains == 0u);
  CHECK(end_movie_stats.partialGrains == 0u);
  CHECK(end_movie_stats.pausedGrains == 0u);

  const size_t live_frames = live.size() / kAudioChannels;
  CHECK(live_frames == kMovie0AudioFrames);
  size_t first_bad = 0;
  const size_t mismatches =
      countPcmMismatches(live, 0, ref_pcm, 0, kMovie0AudioFrames, &first_bad);
  CHECK_MSG(mismatches == 0u,
            "live movie0 audio mismatches=" + std::to_string(mismatches) +
                " first_sample=" + std::to_string(first_bad));

  const dg::render::ps4::Ps4VideoPresenterStats& ps = presenter.stats();
  CHECK(ps.uploads == kMovie0VideoFrames);
  CHECK(ps.uploadFailures == 0u);
  CHECK(ps.presents == static_cast<uint64_t>(ticks));
  CHECK(ps.movieDraws == ps.presents);
  CHECK(ps.movieDrawFailures == 0u);
  CHECK(ps.presentFailures == 0u);
  CHECK(ps.beginFailures == 0u);
  CHECK(ps.endFailures == 0u);
  CHECK(ps.overlayCalls == 0u);
  CHECK(ps.textureCreates == 1u);
  CHECK(ps.closedCalls == 0u);
  CHECK(presentation.presentedTicks() == ps.presents);
  CHECK(presentation.ticks() == ps.presents);
  CHECK(presentation.overlayTicks() == 0u);
  CHECK(service.state() == dg::runtime::VideoServiceState::Ended);

  // --- seek(0.5) from Ended -> Paused (uploads frame 12), then play() -------
  CHECK(service.seek(0.5));
  CHECK(service.state() == dg::runtime::VideoServiceState::Paused);
  // pauseAudioClock() in seek(from Ended) freezes the clock.
  CHECK(!clock.playing());
  CHECK_NEAR(clock.mediaTimeSeconds(), 0.5, 1e-12);

  const dg::runtime::Ps4VideoPresentationTick paused_tick =
      presentation.tick(0.0, dg::render::ps4::Ps4VideoOverlayCallback{});
  CHECK_MSG(paused_tick.ok, paused_tick.error);
  CHECK(paused_tick.context.movieVisible);
  CHECK(paused_tick.context.frameIndex == 12u);
  CHECK_NEAR(paused_tick.context.mediaTimeSeconds, 0.5, 1e-9);
  CHECK(service.stats().framesPresented == 27u);  // 26 + frame 12
  CHECK(presenter.stats().uploads == 27u);

  CHECK(service.play(0.0));
  CHECK(service.state() == dg::runtime::VideoServiceState::Playing);
  CHECK(clock.playing());

  std::vector<float> live2;
  live2.reserve(40u * kFramesPerTick * kAudioChannels);
  bool ended2 = false;
  int ticks2 = 0;
  dg::runtime::VideoServiceStats end2_service_stats;
  dg::video::PlaybackStats end2_player_stats;
  dg::video::MovieAudioGrainFeederStats end2_movie_stats;
  dg::video::Ps4AudioOutClockStats end2_clock_stats;
  for (int i = 0; i < 400; ++i) {
    ++ticks2;
    audio_buf.fill(0.0f);
    service.movieAudio().renderFloat(audio_buf.data(), kFramesPerTick);
    live2.insert(live2.end(), audio_buf.begin(), audio_buf.end());
    const dg::runtime::Ps4VideoPresentationTick tick =
        presentation.tick(1.0 / 60.0,
                          dg::render::ps4::Ps4VideoOverlayCallback{});
    CHECK_MSG(tick.ok, tick.error);
    if (!tick.ok) return;
    if (tick.service.ended ||
        service.state() == dg::runtime::VideoServiceState::Ended) {
      ended2 = true;
      end2_service_stats = service.stats();
      end2_player_stats = service.playbackStats();
      end2_movie_stats = service.movieAudio().stats();
      end2_clock_stats = clock.stats();
      break;
    }
  }
  CHECK_MSG(ended2, "movie0 replay after seek ended");
  if (!ended2) return;

  const uint64_t remaining_frames = kMovie0AudioFrames - 24000u;
  const size_t live2_frames = live2.size() / kAudioChannels;
  std::cout << "  movie0 replay: ticks=" << ticks2
            << " live_frames=" << live2_frames
            << " presented_total=" << end2_service_stats.framesPresented
            << " dropped_total=" << end2_service_stats.framesDropped
            << " last_frame=" << end2_service_stats.lastFrameIndex
            << " clock_hw=" << clock.hardwareFrames()
            << " seeks=" << end2_service_stats.seeks
            << " play_calls=" << end2_service_stats.playCalls
            << " ends=" << end2_service_stats.ends
            << " clock_seeks=" << end2_clock_stats.seeks << "\n";

  CHECK(ticks2 == 35);
  CHECK(live2_frames == remaining_frames);
  CHECK(live2_frames == static_cast<size_t>(ticks2) * kFramesPerTick);
  CHECK(end2_service_stats.seeks == 1u);
  CHECK(end2_service_stats.playCalls == 2u);
  CHECK(end2_service_stats.ends == 2u);
  CHECK(end2_service_stats.uploadFailures == 0u);
  CHECK(end2_service_stats.framesDropped == 0u);
  CHECK(end2_service_stats.framesPresented == 40u);  // 26 + 14 replay frames
  CHECK(end2_service_stats.lastFrameIndex == 25u);
  CHECK(end2_service_stats.audioDrivenUpdates ==
        static_cast<uint64_t>(ticks + ticks2));
  CHECK(end2_service_stats.wallDrivenUpdates == 0u);
  CHECK(end2_service_stats.audioFallbackUpdates == 0u);
  CHECK(end2_player_stats.audioStallFallbacks == 0u);
  CHECK(end2_player_stats.maxAudioDriftSeconds < 1e-9);
  CHECK(end2_player_stats.framesDropped == 0u);
  CHECK(end2_player_stats.uploadFailures == 0u);
  CHECK(end2_player_stats.decodeFailures == 0u);
  CHECK(end2_player_stats.seeks == 1u);
  CHECK(clock.hardwareFrames() == remaining_frames);
  CHECK(!clock.playing());
  // 1 = VideoPlayer::open() resetEpoch(0.0) -> onSeek(0.0) during preload,
  // 2 = the service.seek(0.5) -> player_.seek(0.5) -> onSeek(0.5).
  CHECK(end2_clock_stats.seeks == 2u);
  CHECK(end2_clock_stats.framesOutput ==
        kMovie0AudioFrames + remaining_frames);
  CHECK(end2_clock_stats.contentFrames ==
        kMovie0AudioFrames + remaining_frames);
  CHECK(end2_movie_stats.contentFrames ==
        kMovie0AudioFrames + remaining_frames);
  CHECK(end2_movie_stats.framesRendered ==
        kMovie0AudioFrames + remaining_frames);
  CHECK(end2_movie_stats.silenceFrames == 0u);
  CHECK(end2_movie_stats.seeks >= 1u);

  size_t first_bad2 = 0;
  const size_t mismatches2 = countPcmMismatches(
      live2, 0, ref_pcm, 24000, remaining_frames, &first_bad2);
  CHECK_MSG(mismatches2 == 0u,
            "replay movie0 audio mismatches=" + std::to_string(mismatches2) +
                " first_sample=" + std::to_string(first_bad2));

  CHECK(presenter.stats().uploads == 40u);
  CHECK(presenter.stats().presents ==
        static_cast<uint64_t>(ticks + 1 + ticks2));
  CHECK(presenter.stats().movieDraws == presenter.stats().presents);
  CHECK(presenter.stats().presentFailures == 0u);
  CHECK(presenter.stats().movieDrawFailures == 0u);

  CHECK(service.stop());
  CHECK(service.state() == dg::runtime::VideoServiceState::Idle);
  CHECK(!service.movieAudio().isPrepared());
  CHECK(service.stats().stopCalls == 1u);
  CHECK(presenter.stats().textureDestroys == 1u);
  CHECK(presenter.stats().closedCalls >= 1u);
}

// ---------------------------------------------------------------------------
// C: real no-audio movie T_FAM_RULE_CUTIN.mp4 (movie_51): fail-closed audio,
//    Ps4AudioOutClock unavailable -> wall-driven playback still 42/42.
// ---------------------------------------------------------------------------
void testRealNoAudioMovie() {
  std::cout << "[test] real original movie_51 (T_FAM_RULE_CUTIN.mp4, no audio "
               "track): fail-closed audio + wall-clock 42/42\n";
  if (!dg::video::ps4OpenH264HookCompiled()) {
    std::cout << "  skipped (OpenH264 hook not compiled in this build)\n";
    return;
  }
  const std::filesystem::path movie_path = locateOriginalMovie(kNoAudioKey);
  if (movie_path.empty()) {
    std::cout << "  skipped (set DG_VIDEO_ORIGINAL_DIR to run)\n";
    return;
  }

  TempDir dir("fix05_a26_noaudio_av");
  const std::filesystem::path app0 = dir.path() / "app0";
  CHECK_MSG(copyMovie(movie_path, app0 / "movies", "movie_51.mp4"),
            "copy movie_51 to temp app0/movies/movie_51.mp4");

  dg::render::Renderer renderer;
  CHECK_MSG(initSoftware(renderer, kSurfaceWidth, kSurfaceHeight),
            "software renderer init");
  dg::render::ps4::Ps4VideoPresenter presenter(renderer);
  dg::runtime::Ps4VideoPresentationConfig pres_cfg;
  dg::runtime::VideoServiceConfig service_cfg =
      dg::runtime::makePs4VideoServiceConfig(presenter, pres_cfg);
  service_cfg.paths.app0Root = app0.generic_string();
  service_cfg.paths.app0Mount = "/app0";
  service_cfg.movieAudioEnabled = true;
  dg::runtime::VideoService service(service_cfg);
  CHECK_MSG(loadRealManifest(service), "load real prepared-movies manifest");
  dg::runtime::Ps4VideoPresentation presentation(service, presenter);

  std::string error;
  CHECK_MSG(presentation.preload(kNoAudioKey, &error), error);
  CHECK(service.state() == dg::runtime::VideoServiceState::Ready);
  CHECK(std::string(service.player().backendName()) == "ps4-openh264-software-decode");
  const dg::video::VideoInfo& info = service.videoInfo();
  CHECK(info.width == 1920u && info.height == 1080u);
  CHECK(info.frameCount == kNoAudioVideoFrames);
  CHECK(!service.hasAudioTrack());
  CHECK(!service.movieAudio().isPrepared());
  auto& clock = service.ps4AudioClock();
  CHECK(!clock.available());
  CHECK(!clock.isAnchored());
  CHECK(clock.unavailableReason().find("no audio track") != std::string::npos);
  CHECK(service.stats().framesPresented == 1u);

  CHECK(service.play(0.0));
  CHECK(service.state() == dg::runtime::VideoServiceState::Playing);
  CHECK(!clock.playing());

  std::array<float, kFramesPerTick * kAudioChannels> audio_buf{};
  bool ended = false;
  int ticks = 0;
  bool audio_buf_always_zero = true;
  dg::runtime::VideoServiceStats end_service_stats;
  dg::video::PlaybackStats end_player_stats;
  for (int i = 0; i < 400; ++i) {
    ++ticks;
    audio_buf.fill(123.0f);
    service.movieAudio().renderFloat(audio_buf.data(), kFramesPerTick);
    if (!allZeroFloat(audio_buf.data(), audio_buf.size())) {
      audio_buf_always_zero = false;
    }
    const dg::runtime::Ps4VideoPresentationTick tick =
        presentation.tick(1.0 / 60.0,
                          dg::render::ps4::Ps4VideoOverlayCallback{});
    CHECK_MSG(tick.ok, tick.error);
    if (!tick.ok) return;
    if (tick.service.ended ||
        service.state() == dg::runtime::VideoServiceState::Ended) {
      ended = true;
      end_service_stats = service.stats();
      end_player_stats = service.playbackStats();
      break;
    }
  }
  CHECK_MSG(ended, "movie_51 ended");
  if (!ended) return;

  const dg::render::ps4::Ps4VideoPresenterStats& ps = presenter.stats();
  std::cout << "  movie_51: ticks=" << ticks << " frames=" << info.frameCount
            << " uploads=" << ps.uploads << " presents=" << ps.presents
            << " presented=" << end_service_stats.framesPresented
            << " dropped=" << end_service_stats.framesDropped
            << " last_frame=" << end_service_stats.lastFrameIndex
            << " wall_updates=" << end_service_stats.wallDrivenUpdates
            << " audio_updates=" << end_service_stats.audioDrivenUpdates
            << " fallback_updates=" << end_service_stats.audioFallbackUpdates
            << " clock_hw=" << clock.hardwareFrames()
            << " reason=" << clock.unavailableReason() << "\n";

  CHECK(ticks == 105);
  CHECK(audio_buf_always_zero);
  CHECK(clock.hardwareFrames() == 0u);
  CHECK(clock.unavailableReason().find("no audio track") != std::string::npos);
  CHECK(end_service_stats.framesPresented == kNoAudioVideoFrames);
  CHECK(end_service_stats.framesDropped == 0u);
  CHECK(end_service_stats.lastFrameIndex == 41u);
  CHECK(end_service_stats.ends == 1u);
  CHECK(end_service_stats.uploadFailures == 0u);
  CHECK(end_service_stats.wallDrivenUpdates ==
        static_cast<uint64_t>(ticks));
  CHECK(end_service_stats.audioDrivenUpdates == 0u);
  CHECK(end_service_stats.audioFallbackUpdates == 0u);
  CHECK(end_player_stats.wallDrivenUpdates == static_cast<uint64_t>(ticks));
  CHECK(end_player_stats.audioDrivenUpdates == 0u);
  CHECK(end_player_stats.audioFallbackUpdates == 0u);
  CHECK(end_player_stats.audioStallFallbacks == 0u);
  CHECK(end_player_stats.framesDropped == 0u);
  CHECK(end_player_stats.uploadFailures == 0u);
  CHECK(end_player_stats.decodeFailures == 0u);
  CHECK(ps.uploads == kNoAudioVideoFrames);
  CHECK(ps.uploadFailures == 0u);
  CHECK(ps.presents == static_cast<uint64_t>(ticks));
  CHECK(ps.movieDraws == ps.presents);
  CHECK(ps.movieDrawFailures == 0u);
  CHECK(ps.presentFailures == 0u);
  CHECK(ps.textureCreates == 1u);
  CHECK(presentation.presentedTicks() == ps.presents);
  CHECK(presentation.ticks() == ps.presents);

  CHECK(service.stop());
  CHECK(service.state() == dg::runtime::VideoServiceState::Idle);
  CHECK(presenter.stats().textureDestroys == 1u);
  CHECK(presenter.stats().closedCalls >= 1u);
}

}  // namespace

int main() {
  testRealBootLogoAudioDriven();
  testLocalizedBootLogoVariants();
  testRealBootLogoJitteredAudioCallback();
  testRealMovie0AudioClockAndSeek();
  testRealNoAudioMovie();

  if (dg::runtime::test::g_failures == 0) {
    std::printf("dg_boot_logo_av_integration_tests: PASS checks=%d\n",
                dg::runtime::test::g_checks);
    return 0;
  }
  std::printf("dg_boot_logo_av_integration_tests: %d failure(s) of %d checks\n",
              dg::runtime::test::g_failures, dg::runtime::test::g_checks);
  return 1;
}
