// Host end-to-end tests for fix05: recovered EventScript movie commands routed
// through RuntimeEngine -> EventRouter -> MoviePresentationService -> the
// shared VideoService, with real PS4-path decoding and audio-mastered playback
// (OpenH264 software decode + FDK-AAC movie audio + Ps4AudioOutClock grains +
// mixMovieAudio bed mixing/clamping).
//
// Scenarios (real shipping originals from DG_VIDEO_ORIGINAL_DIR, staged into
// a temp app0/movies directory, never committed):
//   1. CS_EVENT_END05_00 -> PlayFullscreenMovie T_PRERENDER_TOILET_STAIRS_DEATH
//      (270f @ 30 fps, 432,000 AAC frames / 9.0 s) + WaitFullscreenMovie.
//      Exactly 1,600 audio frames are mixed per tick; the VideoPlayer must be
//      driven by ClockSource::Audio (never wall clock), present frames 0..269
//      at the audio timeline positions, end on tick 270, auto-stop the
//      fullscreen movie (KeepOnEnd=false), resolve the wait and resume the VM.
//   2. CS_Search_FamRoomDocuments -> PlayMovie DA_ComicMovie_SpecialArt000
//      -> T_SPECIALART_000 (144f @ 24 fps, 288,000 AAC frames / 6.0 s).
//      2,000 audio frames per tick (7x256 + 208 grain chunks) through the
//      recovered comic alias table.
//   3. Direct recovered comic event dispatch (MoviePresentationService +
//      EventRouter + fresh VideoService) for
//      DA_ComicMovie_EV010_090 -> T_EVENT_010_090 (26f @ 24 fps, 52,000 AAC
//      frames, exact edit-list/PCM SHA-256 anchor 6c723ebf...).
//
// In every tick the audio callback output is verified sample-by-sample against
// clamp(bed + reference PCM16->float) where the reference PCM is decoded
// directly by Mp4MovieAudioPcmSource, and both streams are hashed (SHA-256 over
// float32 samples) to anchor the exact rendered bytes. No PS4 SDK headers are
// included; without OpenH264/AAC compiled in or without the original movies the
// suite reports skipped (same env gate as the routing/playback tests).
#include "test_harness.h"

#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <memory>
#include <sstream>
#include <string>
#include <string_view>
#include <system_error>
#include <utility>
#include <vector>

#include "dg/event_runtime/event_router.hpp"
#include "dg/save/json.hpp"
#include "dg/story/vm.hpp"
#include "ps4_app/movie_presentation_service.h"
#include "ps4_app/runtime_engine.h"
#include "runtime/movie_audio_playback.h"
#include "runtime/sha256.h"
#include "runtime/video_service.h"
#include "video/aac_decoder.h"
#include "video/mp4_movie_audio_source.h"
#include "video/ps4_audio_clock.h"
#include "video/ps4_openh264_hook.h"

#ifndef DG_MOVIE_E2E_TEST_REPO_ROOT
#define DG_MOVIE_E2E_TEST_REPO_ROOT "."
#endif

namespace {

using dg::event_runtime::EventRouter;
using dg::event_runtime::RouteCategory;
using dg::ps4app::MoviePresentationService;
using dg::ps4app::RuntimeEngine;
using dg::ps4app::RuntimeEngineConfig;
using dg::ps4app::RuntimeEngineStatus;
using dg::runtime::AudioSyncMode;
using dg::runtime::MovieAudioPlayback;
using dg::runtime::VideoBackendKind;
using dg::runtime::VideoService;
using dg::runtime::VideoServiceConfig;
using dg::runtime::VideoServiceState;
using dg::runtime::VideoServiceStats;
using dg::runtime::VideoServiceUpdateResult;
using dg::runtime::test::MemoryFrameUploader;
using dg::runtime::test::TempDir;
using dg::runtime::test::containsText;
using dg::story::Json;
using dg::story::OutputEvent;
using dg::video::ClockSource;
using dg::video::Mp4MovieAudioPcmSource;
using dg::video::kMovieAudioChannels;
using dg::video::kMovieAudioSampleRate;

constexpr const char* kComicEv010090Ref =
    "/Game/Bacchus/Art/UI/Comic/Movie/DA_ComicMovie_EV010_090."
    "DA_ComicMovie_EV010_090";
constexpr const char* kEnd05Key =
    "/Game/Bacchus/Movie/Event/T_PRERENDER_TOILET_STAIRS_DEATH."
    "T_PRERENDER_TOILET_STAIRS_DEATH";
constexpr const char* kSpecialArtKey =
    "/Game/Bacchus/Movie/Event/T_SPECIALART_000";
constexpr const char* kMovie0Key = "/Game/Bacchus/Movie/Event/T_EVENT_010_090";
constexpr const char* kLogoKey =
    "/Game/Bacchus/Movie/Logo/T_PRERENDER_OP_EN";

// Known real-original anchors. The shipped Event movie AAC-LC tracks are
// padded CBR streams that decode to digital silence (all-zero PCM16) in both
// FDK-AAC and FFmpeg: the three SHA-256 values below are the digests of
// 52,000 / 432,000 / 288,000 all-zero stereo frames respectively. The Logo
// track decodes to sparse +/-1-LSB samples and is used to exercise real
// non-silent mixing and clamping.
constexpr const char* kMovie0PcmSha256 =
    "6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c";
constexpr const char* kMovie09PcmSha256 =
    "75c4124e7b4e22b53b59f9208d359b0cc16157ae1e4beba52159c5a6b801dd2b";
constexpr const char* kMovie10PcmSha256 =
    "87b70eb78776e7b61f70a6fdbd06bddbfb7e877812b593071945976f73a89269";

// Bed pattern mixed under the movie audio every tick. Chosen just inside
// full scale (+/-0.99999) so the real +/-1-LSB Logo PCM pushes the sum past
// +/-1.0 and exercises BOTH clamp branches of mixMovieAudio; the silent Event
// movies leave the bed unchanged.
constexpr float kBedLeft = 0.99999f;
constexpr float kBedRight = -0.99999f;

struct E2EMovieSpec {
  const char* relpath;
  const char* filename;
  const char* app0_name;
  const char* sha256;
  uint64_t bytes;
};

const E2EMovieSpec kMovies[] = {
    {"Event/T_EVENT_010_090.mp4", "T_EVENT_010_090.mp4", "movie_00.mp4",
     "6a3a400293abac597c005ab48116e9380af06002ffadc2f872a149e7b6a6e68d",
     1265876},
    {"Event/T_PRERENDER_TOILET_STAIRS_DEATH.mp4",
     "T_PRERENDER_TOILET_STAIRS_DEATH.mp4", "movie_09.mp4",
     "8733676c27c298157aeb5bddfc187e2f9527c8e78ef9cf5594f187418ce34ba7",
     15337586},
    {"Event/T_SPECIALART_000.mp4", "T_SPECIALART_000.mp4", "movie_10.mp4",
     "ca2b81125e81fe4c8ab604ffd32568b4ed24588905b48ea0801f65dd875940a7",
     6974345},
};

// Optional real-original Logo movie (movie_68) used for non-silent audio and
// clamping coverage; skipped only if the original extraction lacks it.
const E2EMovieSpec kLogoMovie = {
    "Logo/T_PRERENDER_OP_EN.mp4", "T_PRERENDER_OP_EN.mp4", "movie_68.mp4",
    "3fa300817f7a11313616ba2a15ac6532c5d9fb3531c2098c23875c90f2882423",
    83715183};

std::filesystem::path originalsBase() {
  if (const char* env = std::getenv("DG_VIDEO_ORIGINAL_DIR");
      env != nullptr && env[0] != '\0') {
    return std::filesystem::path(env);
  }
  const std::filesystem::path cache_default =
      "C:/dgps4-cache/analysis/video/PUKEY_GODDESS_SHOT_TRICK/Content/"
      "Bacchus/Movie";
  if (std::filesystem::exists(cache_default)) {
    return cache_default;
  }
  return {};
}

std::string findOriginalMovie(const std::filesystem::path& base,
                              const E2EMovieSpec& movie) {
  const std::filesystem::path candidates[] = {
      base / movie.relpath,
      base / movie.filename,
      base / "Content" / "Bacchus" / "Movie" / movie.relpath,
      base / "Bacchus" / "Movie" / movie.relpath,
  };
  for (const auto& candidate : candidates) {
    if (std::filesystem::exists(candidate)) {
      return candidate.generic_string();
    }
  }
  return {};
}

bool readFileBytes(const std::string& path, std::string* out) {
  std::ifstream in(path, std::ios::binary);
  if (!in.good()) {
    return false;
  }
  std::stringstream buffer;
  buffer << in.rdbuf();
  *out = buffer.str();
  return true;
}

float refPcm16ToFloat(int16_t value) {
  float scaled = static_cast<float>(value) / 32767.0f;
  if (scaled > 1.0f) scaled = 1.0f;
  if (scaled < -1.0f) scaled = -1.0f;
  return scaled;
}

std::string sha256Pcm16(const std::vector<int16_t>& pcm, uint64_t frames) {
  dg::runtime::Sha256 sha;
  sha.update(pcm.data(), static_cast<size_t>(frames) * kMovieAudioChannels *
                             sizeof(int16_t));
  return sha.finalHex();
}

bool loadReferencePcm(const std::filesystem::path& path, uint64_t expectFrames,
                      std::vector<int16_t>* out, std::string* error) {
  Mp4MovieAudioPcmSource source;
  std::string localError;
  if (!source.open(path.string(), &localError)) {
    if (error != nullptr) *error = "open: " + localError;
    return false;
  }
  if (source.info().presentedFrames != expectFrames) {
    if (error != nullptr) {
      *error = "presentedFrames=" +
               std::to_string(source.info().presentedFrames) + " expected=" +
               std::to_string(expectFrames);
    }
    return false;
  }
  out->assign(static_cast<size_t>(expectFrames) * kMovieAudioChannels, 0);
  uint64_t got = 0;
  while (got < expectFrames) {
    const size_t n = source.readPcm(
        out->data() + static_cast<size_t>(got) * kMovieAudioChannels,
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

struct RefStats {
  uint64_t nonzero_samples = 0;
  int peak_abs = 0;
};

RefStats referenceStats(const std::vector<int16_t>& pcm) {
  RefStats stats;
  for (int16_t v : pcm) {
    if (v != 0) {
      ++stats.nonzero_samples;
    }
    const int a = std::abs(static_cast<int>(v));
    if (a > stats.peak_abs) {
      stats.peak_abs = a;
    }
  }
  return stats;
}

OutputEvent makeMovieEvent(const std::string& kind, const std::string& movie) {
  OutputEvent event;
  event.kind = kind;
  event.payload = Json::object();
  if (!movie.empty()) {
    event.payload.set("movie", Json(movie));
  }
  return event;
}

bool framesContiguous(const MemoryFrameUploader& mem, size_t start,
                      uint32_t expected_frames) {
  if (mem.frameIndices.size() < start + expected_frames) {
    return false;
  }
  for (uint32_t i = 0; i < expected_frames; ++i) {
    if (mem.frameIndices[start + i] != i) {
      return false;
    }
  }
  return true;
}

// ---------------------------------------------------------------------------
// Mixed-audio driver: one audio-callback buffer per tick.
//
// Fills the buffer with the deterministic stereo bed, calls the production
// mixMovieAudio(&service.movieAudio(), ...) entry point (256-frame grain
// chunking exactly like ps4_runtime_ports.cpp), then verifies every mixed
// sample against clamp(bed + reference PCM16->float) and hashes both streams.
// ---------------------------------------------------------------------------
struct AudioDriverResult {
  uint64_t frames_rendered = 0;
  uint64_t expected_frames = 0;
  uint64_t mismatches = 0;
  uint64_t clamps = 0;
  uint64_t pos_clamps = 0;
  uint64_t neg_clamps = 0;
  uint64_t nonzero_ref_samples = 0;
  uint64_t overrun_frames = 0;
  int64_t first_mismatch = -1;
  std::string rendered_sha256;
  std::string expected_sha256;
  std::string bed_only_sha256;
};

class MixedAudioDriver {
 public:
  MixedAudioDriver(const std::vector<int16_t>& ref, uint64_t expect_frames)
      : ref_(ref), expect_frames_(expect_frames) {}

  void renderTick(VideoService& service, size_t frames) {
    buf_.assign(frames * kMovieAudioChannels, 0.0f);
    for (size_t i = 0; i < frames; ++i) {
      buf_[i * kMovieAudioChannels + 0] = kBedLeft;
      buf_[i * kMovieAudioChannels + 1] = kBedRight;
    }
    dg::runtime::mixMovieAudio(&service.movieAudio(), buf_.data(), frames);
    for (size_t i = 0; i < frames; ++i) {
      for (size_t c = 0; c < kMovieAudioChannels; ++c) {
        const float bed = (c == 0) ? kBedLeft : kBedRight;
        const uint64_t frame = cursor_ + i;
        float movie = 0.0f;
        if (frame < expect_frames_) {
          movie = refPcm16ToFloat(
              ref_[static_cast<size_t>(frame) * kMovieAudioChannels + c]);
          if (movie != 0.0f) {
            ++nonzero_ref_samples_;
          }
        } else {
          ++overrun_frames_;
        }
        float expected = bed + movie;
        if (expected > 1.0f) {
          expected = 1.0f;
          ++clamps_;
          ++pos_clamps_;
        } else if (expected < -1.0f) {
          expected = -1.0f;
          ++clamps_;
          ++neg_clamps_;
        }
        const float actual =
            buf_[i * kMovieAudioChannels + c];
        if (actual != expected) {
          ++mismatches_;
          if (first_mismatch_ < 0) {
            first_mismatch_ = static_cast<int64_t>(frame * 2 + c);
          }
        }
        rendered_sha_.update(&actual, sizeof(float));
        expected_sha_.update(&expected, sizeof(float));
        bed_sha_.update(&bed, sizeof(float));
      }
    }
    cursor_ += frames;
  }

  AudioDriverResult finish() {
    AudioDriverResult result;
    result.frames_rendered = cursor_;
    result.expected_frames = expect_frames_;
    result.mismatches = mismatches_;
    result.clamps = clamps_;
    result.pos_clamps = pos_clamps_;
    result.neg_clamps = neg_clamps_;
    result.nonzero_ref_samples = nonzero_ref_samples_;
    result.overrun_frames = overrun_frames_;
    result.first_mismatch = first_mismatch_;
    result.rendered_sha256 = rendered_sha_.finalHex();
    result.expected_sha256 = expected_sha_.finalHex();
    result.bed_only_sha256 = bed_sha_.finalHex();
    return result;
  }

 private:
  const std::vector<int16_t>& ref_;
  uint64_t expect_frames_ = 0;
  uint64_t cursor_ = 0;
  uint64_t mismatches_ = 0;
  uint64_t clamps_ = 0;
  uint64_t pos_clamps_ = 0;
  uint64_t neg_clamps_ = 0;
  uint64_t nonzero_ref_samples_ = 0;
  uint64_t overrun_frames_ = 0;
  int64_t first_mismatch_ = -1;
  dg::runtime::Sha256 rendered_sha_;
  dg::runtime::Sha256 expected_sha_;
  dg::runtime::Sha256 bed_sha_;
  std::vector<float> buf_;
};

void checkAudioDriverResult(const AudioDriverResult& result,
                            uint64_t expected_frames,
                            const std::string& label,
                            bool expect_nonzero_reference) {
  CHECK_MSG(result.frames_rendered == expected_frames,
            label << " rendered=" << result.frames_rendered
                  << " expected=" << expected_frames);
  CHECK_MSG(result.overrun_frames == 0,
            label << " overrun=" << result.overrun_frames);
  CHECK_MSG(result.mismatches == 0,
            label << " mismatches=" << result.mismatches
                  << " first_mismatch=" << result.first_mismatch
                  << " clamps=" << result.clamps);
  CHECK_MSG(result.rendered_sha256 == result.expected_sha256,
            label << " rendered_sha=" << result.rendered_sha256
                  << " expected_sha=" << result.expected_sha256);
  if (expect_nonzero_reference) {
    CHECK_MSG(result.rendered_sha256 != result.bed_only_sha256,
              label << " mixed output equals the bed-only stream");
    CHECK_MSG(result.nonzero_ref_samples > 0,
              label << " reference PCM is silent");
    CHECK_MSG(result.pos_clamps > 0,
              label << " positive clamp path not exercised");
    CHECK_MSG(result.neg_clamps > 0,
              label << " negative clamp path not exercised");
  } else {
    // The real original Event tracks decode to digital silence, so the mixed
    // output must equal the bed-only stream sample for sample.
    CHECK_MSG(result.nonzero_ref_samples == 0,
              label << " reference PCM unexpectedly non-silent: "
                    << result.nonzero_ref_samples);
    CHECK_MSG(result.rendered_sha256 == result.bed_only_sha256,
              label << " mixed output differs from the bed-only stream");
    CHECK_MSG(result.clamps == 0, label << " unexpected clamps="
                                        << result.clamps);
  }
}

struct PreloadRecord {
  std::string key;
  std::string backend;
  dg::video::VideoInfo info;
  double duration = 0.0;
  bool has_audio = false;
  VideoServiceState state = VideoServiceState::Idle;
  bool movie_audio_prepared = false;
  uint64_t audio_presented_frames = 0;
  double audio_duration = 0.0;
  bool clock_available = false;
  bool clock_anchored = false;
  bool clock_playing = false;
  uint64_t clock_hardware_frames = 0;
};

void checkPreloadRecord(const PreloadRecord& p, const std::string& expected_key,
                        uint32_t frames, double fps, double duration,
                        uint64_t audio_frames, const std::string& app0_name,
                        const std::string& label) {
  CHECK_MSG(p.key == expected_key,
            label << " key=" << p.key << " expected=" << expected_key);
  CHECK_MSG(p.backend == "ps4-openh264-software-decode",
            label << " backend=" << p.backend);
  CHECK_MSG(p.info.width == 1920u && p.info.height == 1080u,
            label << " " << p.info.width << "x" << p.info.height);
  CHECK_MSG(p.info.frameCount == frames,
            label << " frames=" << p.info.frameCount << " expected=" << frames);
  CHECK_NEAR(p.info.fps, fps, 1e-6);
  CHECK_NEAR(p.duration, duration, 1e-9);
  CHECK_MSG(p.has_audio, label << " has_audio=false");
  CHECK_MSG(p.state == VideoServiceState::Ready,
            label << " state not Ready inside preload callback");
  CHECK_MSG(p.movie_audio_prepared, label << " movie audio not prepared");
  CHECK_MSG(p.audio_presented_frames == audio_frames,
            label << " audio frames=" << p.audio_presented_frames
                  << " expected=" << audio_frames);
  CHECK_NEAR(p.audio_duration,
             static_cast<double>(audio_frames) / kMovieAudioSampleRate, 1e-9);
  CHECK_MSG(p.clock_available, label << " clock not available at preload");
  CHECK_MSG(p.clock_anchored, label << " clock not anchored at preload");
  CHECK_MSG(!p.clock_playing, label << " clock playing at preload");
  CHECK_MSG(p.clock_hardware_frames == 0u,
            label << " clock hardware frames=" << p.clock_hardware_frames);
  CHECK_MSG(!app0_name.empty(), label << " missing app0 name");
}

// ---------------------------------------------------------------------------
// Scenario 1 + 2: RuntimeEngine recovered scripts -> shared VideoService
// ---------------------------------------------------------------------------
void testScriptAudioE2E() {
  std::cout << "[test] recovered scripts -> MoviePresentationService -> "
               "VideoService audio-mastered playback (OpenH264 + FDK-AAC + "
               "Ps4AudioOutClock)\n";
  if (!dg::video::ps4OpenH264HookCompiled()) {
    std::cout << "e2e-scripts: skipped (OpenH264 hook not compiled)\n";
    return;
  }
  if (!dg::video::aacDecoderCompiled()) {
    std::cout << "e2e-scripts: skipped (DG_VIDEO_ENABLE_AAC=OFF)\n";
    return;
  }
  const std::filesystem::path base = originalsBase();
  if (base.empty() || !std::filesystem::exists(base)) {
    std::cout << "e2e-scripts: skipped (set DG_VIDEO_ORIGINAL_DIR or stage the "
                 "original movie extraction)\n";
    return;
  }
  std::vector<std::string> sources;
  for (const E2EMovieSpec& movie : kMovies) {
    const std::string found = findOriginalMovie(base, movie);
    if (found.empty()) {
      std::cout << "e2e-scripts: skipped (missing " << movie.relpath
                << " under " << base.generic_string() << ")\n";
      return;
    }
    sources.push_back(found);
  }

  TempDir dir("fix05_movie_audio_e2e");
  const std::filesystem::path app0 = dir.path() / "app0";
  std::error_code ec;
  std::filesystem::create_directories(app0 / "movies", ec);
  CHECK(!ec);

  for (std::size_t i = 0; i < sources.size(); ++i) {
    std::string bytes;
    CHECK_MSG(readFileBytes(sources[i], &bytes),
              "read " << sources[i] << " failed");
    const std::string sha = dg::runtime::sha256Hex(bytes);
    CHECK_MSG(bytes.size() == kMovies[i].bytes,
              sources[i] << " bytes=" << bytes.size() << " expected="
                         << kMovies[i].bytes);
    CHECK_MSG(sha == kMovies[i].sha256,
              sources[i] << " sha256=" << sha << " expected="
                         << kMovies[i].sha256);
    const std::filesystem::path dst =
        app0 / "movies" / kMovies[i].app0_name;
    std::filesystem::copy_file(
        std::filesystem::path(sources[i]), dst,
        std::filesystem::copy_options::overwrite_existing, ec);
    CHECK_MSG(!ec, "copy " << sources[i] << " failed: " << ec.message());
    std::cout << "e2e-movies: source=" << kMovies[i].relpath
              << " bytes=" << bytes.size() << " sha256=" << sha
              << " -> app0/movies/" << kMovies[i].app0_name << "\n";
  }

  // Reference AAC PCM decoded directly by Mp4MovieAudioPcmSource (golden
  // reference for the sample-by-sample mix comparison). The three shipped
  // Event tracks decode to digital silence (CBR-padded AAC-LC); independently
  // cross-checked with FFmpeg via PyAV 19.2.0 (peak_abs=0, same all-zero PCM).
  std::vector<int16_t> ref_movie0;
  std::vector<int16_t> ref_end05;
  std::vector<int16_t> ref_specialart;
  {
    std::string refError;
    CHECK_MSG(loadReferencePcm(app0 / "movies" / "movie_00.mp4", 52000,
                               &ref_movie0, &refError),
              "movie_00 reference: " << refError);
    CHECK_MSG(loadReferencePcm(app0 / "movies" / "movie_09.mp4", 432000,
                               &ref_end05, &refError),
              "movie_09 reference: " << refError);
    CHECK_MSG(loadReferencePcm(app0 / "movies" / "movie_10.mp4", 288000,
                               &ref_specialart, &refError),
              "movie_10 reference: " << refError);
  }
  if (ref_movie0.size() != 52000u * kMovieAudioChannels ||
      ref_end05.size() != 432000u * kMovieAudioChannels ||
      ref_specialart.size() != 288000u * kMovieAudioChannels) {
    std::cout << "e2e-scripts: reference PCM size mismatch\n";
    return;
  }
  const std::string ref_movie0_sha = sha256Pcm16(ref_movie0, 52000);
  const std::string ref_end05_sha = sha256Pcm16(ref_end05, 432000);
  const std::string ref_specialart_sha = sha256Pcm16(ref_specialart, 288000);
  CHECK_MSG(ref_movie0_sha == kMovie0PcmSha256,
            "movie0 PCM16 sha=" << ref_movie0_sha);
  CHECK_MSG(ref_end05_sha == kMovie09PcmSha256,
            "movie_09 PCM16 sha=" << ref_end05_sha);
  CHECK_MSG(ref_specialart_sha == kMovie10PcmSha256,
            "movie_10 PCM16 sha=" << ref_specialart_sha);
  const auto log_reference = [](const char* name,
                                const std::vector<int16_t>& pcm,
                                const std::string& sha, bool expect_silent) {
    const RefStats s = referenceStats(pcm);
    if (expect_silent) {
      CHECK_MSG(s.nonzero_samples == 0 && s.peak_abs == 0,
                name << " reference PCM is not digital silence: nonzero="
                     << s.nonzero_samples << " peak=" << s.peak_abs);
    } else {
      CHECK_MSG(s.nonzero_samples > 0,
                name << " reference PCM has no nonzero samples");
    }
    std::cout << "e2e-ref: " << name << " pcm16_sha256=" << sha
              << " nonzero_samples=" << s.nonzero_samples
              << " peak_abs=" << s.peak_abs
              << (expect_silent ? " (shipped track is digital silence)"
                                : " (non-silent)")
              << "\n";
  };
  log_reference("movie_00", ref_movie0, ref_movie0_sha, true);
  log_reference("movie_09", ref_end05, ref_end05_sha, true);
  log_reference("movie_10", ref_specialart, ref_specialart_sha, true);

  // Optional real-original Logo movie (movie_68) for non-silent mixing and
  // clamp coverage via the same audio-mastered pipeline.
  bool have_logo = false;
  std::vector<int16_t> ref_logo;
  std::string ref_logo_sha;
  if (const std::string logo_source = findOriginalMovie(base, kLogoMovie);
      !logo_source.empty()) {
    std::string bytes;
    CHECK_MSG(readFileBytes(logo_source, &bytes),
              "read " << logo_source << " failed");
    const std::string sha = dg::runtime::sha256Hex(bytes);
    CHECK_MSG(bytes.size() == kLogoMovie.bytes,
              logo_source << " bytes=" << bytes.size()
                          << " expected=" << kLogoMovie.bytes);
    CHECK_MSG(sha == kLogoMovie.sha256,
              logo_source << " sha256=" << sha << " expected="
                          << kLogoMovie.sha256);
    const std::filesystem::path dst =
        app0 / "movies" / kLogoMovie.app0_name;
    std::filesystem::copy_file(
        std::filesystem::path(logo_source), dst,
        std::filesystem::copy_options::overwrite_existing, ec);
    CHECK_MSG(!ec, "copy " << logo_source << " failed: " << ec.message());
    std::cout << "e2e-movies: source=" << kLogoMovie.relpath
              << " bytes=" << bytes.size() << " sha256=" << sha
              << " -> app0/movies/" << kLogoMovie.app0_name << "\n";
    std::string refError;
    if (loadReferencePcm(dst, 1946000, &ref_logo, &refError)) {
      ref_logo_sha = sha256Pcm16(ref_logo, 1946000);
      log_reference("movie_68(logo)", ref_logo, ref_logo_sha, false);
      have_logo = true;
    } else {
      CHECK_MSG(false, "movie_68 logo reference: " << refError);
    }
  } else {
    std::cout << "e2e-logo: skipped (Logo/T_PRERENDER_OP_EN.mp4 not found "
                 "under "
              << base.generic_string() << ")\n";
  }

  MemoryFrameUploader mem;
  VideoServiceConfig vcfg;
  vcfg.backend = VideoBackendKind::Ps4Decode;
  vcfg.audioSync = AudioSyncMode::Ps4AudioOutClock;
  vcfg.movieAudioEnabled = true;
  vcfg.paths.app0Root = app0.generic_string();
  vcfg.paths.app0Mount = "/app0";
  vcfg.uploader = &mem;
  VideoService service(vcfg);

  std::string error;
  dg::runtime::ManifestValidationReport report;
  const std::string manifest_path =
      std::string(DG_MOVIE_E2E_TEST_REPO_ROOT) +
      "/analysis/video/prepared_movies_manifest.json";
  CHECK_MSG(service.loadManifest(manifest_path, &report, &error), error);
  CHECK(report.ok);
  CHECK(report.videosChecked == 85u);
  CHECK(service.catalog().size() == 85u);

  std::vector<PreloadRecord> preloads;
  RuntimeEngineConfig config;
  config.repo_root = DG_MOVIE_E2E_TEST_REPO_ROOT;
  config.save_root = (dir.path() / "save").generic_string();
  config.language = "en";
  config.system_language = "en";
  config.skip_splash = true;
  config.write_boot_outputs = false;
  config.allow_missing_assets = true;
  config.viewport_width = 1280;
  config.viewport_height = 720;
  config.enable_boot_slice = false;
  config.enable_ui = false;
  config.shared_video_service = &service;
  config.shared_video_preload = [&service,
                                 &preloads](std::string_view key,
                                            std::string* err) {
    if (!service.preload(key, err)) {
      return false;
    }
    PreloadRecord rec;
    rec.key.assign(key.data(), key.size());
    rec.backend = service.player().backendName();
    rec.info = service.player().info();
    rec.duration = service.durationSeconds();
    rec.has_audio = service.hasAudioTrack();
    rec.state = service.state();
    rec.movie_audio_prepared = service.movieAudio().isPrepared();
    rec.audio_presented_frames = service.movieAudio().presentedFrames();
    rec.audio_duration = service.movieAudio().durationSeconds();
    rec.clock_available = service.ps4AudioClock().available();
    rec.clock_anchored = service.ps4AudioClock().isAnchored();
    rec.clock_playing = service.ps4AudioClock().playing();
    rec.clock_hardware_frames = service.ps4AudioClock().hardwareFrames();
    preloads.push_back(std::move(rec));
    return true;
  };

  RuntimeEngine engine(config);
  CHECK_MSG(engine.initialize(&error), error);
  CHECK(engine.videoService() == &service);
  CHECK(engine.status().video_manifest_loaded);
  CHECK(engine.status().video_movie_count == 85u);
  CHECK(engine.status().movie_routing_enabled);
  CHECK_MSG(engine.start(&error), error);
  CHECK(engine.running());
  CHECK(service.state() == VideoServiceState::Idle);
  CHECK(mem.uploadCount == 0u);
  CHECK(preloads.empty());

  // =========================================================================
  // Scenario 1: CS_EVENT_END05_00
  //   PlayFullscreenMovie T_PRERENDER_TOILET_STAIRS_DEATH (270f @ 30 fps,
  //   432,000 AAC frames = 9.0 s) + WaitFullscreenMovie
  // =========================================================================
  {
    constexpr uint32_t kFrames = 270;
    constexpr uint64_t kAudioFrames = 432000;
    constexpr uint32_t kPerTick = 1600;
    constexpr double kFps = 30.0;
    constexpr double kDt = 1.0 / 30.0;

    const uint64_t uploads_before = mem.uploadCount;
    const size_t frame_indices_before = mem.frameIndices.size();
    const VideoServiceStats stats_before = service.stats();
    const RuntimeEngineStatus st_before = engine.status();

    error.clear();
    CHECK_MSG(
        engine.runStoryScript(
            "/Game/Bacchus/EventScript/Event/EVENT_END05/CS_EVENT_END05_00",
            &error),
        error);
    {
      const RuntimeEngineStatus st = engine.status();
      CHECK(st.story_waiting_external);
      CHECK(st.story_wait_reason == "wait_fullscreen_movie");
      CHECK(st.movie_wait_pending);
      CHECK(st.movie_fullscreen_active);
      CHECK(st.movie_waits_armed == st_before.movie_waits_armed + 1u);
      CHECK(st.movie_waits_resolved == st_before.movie_waits_resolved);
      CHECK(st.story_movie_wait_resumes == st_before.story_movie_wait_resumes);
      CHECK(st.movie_play_commands == st_before.movie_play_commands + 1u);
      CHECK(st.movie_plays_started == st_before.movie_plays_started + 1u);
      CHECK(st.movie_preloads_ok == st_before.movie_preloads_ok + 1u);
      CHECK(st.movie_play_failures == st_before.movie_play_failures);
      CHECK(st.movie_stops == st_before.movie_stops);
      CHECK(st.movie_last_key == kEnd05Key);
      CHECK(st.movie_last_error.empty());
      CHECK(st.story_last_error.empty());
      CHECK(st.story_router_routed_events ==
            st_before.story_router_routed_events + 3u);
      CHECK(st.story_router_unrouted_events ==
            st_before.story_router_unrouted_events + 1u);
      CHECK(st.movie_waits_resolved == 0u);
    }
    CHECK(service.state() == VideoServiceState::Playing);
    CHECK(service.currentKey() == kEnd05Key);
    CHECK(service.hasAudioTrack());
    CHECK(service.videoInfo().width == 1920u);
    CHECK(service.videoInfo().height == 1080u);
    CHECK(service.videoInfo().frameCount == kFrames);
    CHECK_NEAR(service.videoInfo().fps, kFps, 1e-6);
    CHECK_NEAR(service.durationSeconds(), 9.0, 1e-9);
    CHECK(std::string(service.player().backendName()) ==
          "ps4-openh264-software-decode");
    CHECK(service.movieAudio().isPrepared());
    CHECK(service.movieAudio().presentedFrames() == kAudioFrames);
    CHECK_NEAR(service.movieAudio().durationSeconds(), 9.0, 1e-9);
    CHECK(containsText(service.movieAudio().path(), "movie_09.mp4"));
    auto& clock = service.ps4AudioClock();
    CHECK(clock.available());
    CHECK(clock.isAnchored());
    CHECK(clock.playing());
    CHECK(clock.hardwareFrames() == 0u);
    CHECK_NEAR(clock.mediaTimeSeconds(), 0.0, 1e-12);
    CHECK(clock.stats().seeks == 1u);
    CHECK(mem.uploadCount - uploads_before == 1u);
    CHECK(mem.lastFrameIndex == 0u);
    CHECK(mem.width == 1920u && mem.height == 1080u);
    CHECK(preloads.size() == 1u);
    if (preloads.size() == 1u) {
      checkPreloadRecord(preloads[0], kEnd05Key, kFrames, kFps, 9.0,
                         kAudioFrames, "movie_09.mp4", "end05 preload");
    }

    MixedAudioDriver driver(ref_end05, kAudioFrames);
    int ticks = 0;
    while (engine.status().story_waiting_external && ticks < 1000) {
      CHECK(clock.playing());
      driver.renderTick(service, kPerTick);
      ++ticks;
      const uint64_t hw =
          static_cast<uint64_t>(ticks) * static_cast<uint64_t>(kPerTick);
      CHECK(clock.hardwareFrames() == hw);
      CHECK(service.movieAudio().source().framesDelivered() == hw);
      const VideoServiceUpdateResult r = service.update(kDt);
      const uint32_t expected_frame = static_cast<uint32_t>(
          std::min<uint64_t>(static_cast<uint64_t>(ticks), kFrames - 1u));
      CHECK(r.player.clockSource == ClockSource::Audio);
      CHECK(r.frameIndex == expected_frame);
      CHECK(r.framePresented ==
            (static_cast<uint32_t>(ticks) < kFrames));
      CHECK(r.ended == (static_cast<uint32_t>(ticks) == kFrames));
      CHECK_NEAR(r.positionSeconds, static_cast<double>(ticks) / kFps, 1e-9);
      CHECK(service.state() ==
            (ticks < static_cast<int>(kFrames)
                 ? VideoServiceState::Playing
                 : VideoServiceState::Ended));
      CHECK(mem.uploadCount ==
            uploads_before +
                std::min<uint64_t>(static_cast<uint64_t>(ticks) + 1u,
                                   kFrames));
      CHECK(mem.lastFrameIndex == expected_frame);
      if (static_cast<uint32_t>(ticks) == kFrames) {
        CHECK(!r.framePresented);
        CHECK(!clock.playing());
        CHECK(clock.available());
        CHECK_NEAR(clock.mediaTimeSeconds(), 9.0, 1e-9);
      }
      CHECK(engine.tick(kDt));
      if (ticks < static_cast<int>(kFrames)) {
        CHECK(engine.status().story_waiting_external);
        CHECK(engine.status().movie_fullscreen_active);
        CHECK(engine.status().movie_waits_resolved == 0u);
        CHECK(service.state() == VideoServiceState::Playing);
      } else {
        CHECK(!engine.status().story_waiting_external);
        CHECK(!engine.status().movie_fullscreen_active);
        CHECK(service.state() == VideoServiceState::Idle);
      }
    }
    CHECK(ticks == static_cast<int>(kFrames));

    // Auto-stop closed the audio source; per-open diagnostics must be reset
    // for the next movie (Mp4MovieAudioPcmSource::close contract).
    CHECK(service.movieAudio().source().framesDelivered() == 0u);
    CHECK(service.movieAudio().source().timelinePositionFrames() == 0u);
    CHECK(service.movieAudio().source().seeks() == 0u);
    CHECK(service.movieAudio().source().accessUnitsDecoded() == 0u);

    const AudioDriverResult ar = driver.finish();
    checkAudioDriverResult(ar, kAudioFrames, "end05", false);
    CHECK(clock.hardwareFrames() == kAudioFrames);
    CHECK(!clock.playing());
    CHECK(!clock.available());  // stopInternal marked it unavailable
    const dg::video::Ps4AudioOutClockStats cs = clock.stats();
    CHECK(cs.grainsSubmitted == 1890u);
    CHECK(cs.framesOutput == kAudioFrames);
    CHECK(cs.contentFrames == kAudioFrames);
    CHECK(cs.silenceFrames == 0u);
    CHECK(cs.underrunGrains == 0u);
    CHECK(cs.contentGrains == 1890u);
    CHECK(cs.repaidFrames == 0u);
    CHECK(cs.repaymentGrains == 0u);
    CHECK(cs.droppedDebtFrames == 0u);
    CHECK(cs.pausedGrains == 0u);
    CHECK(cs.seeks == 1u);
    CHECK(cs.maxDebtFramesObserved == 0u);

    const dg::video::MovieAudioGrainFeederStats ms =
        service.movieAudio().stats();
    CHECK(ms.grainsRendered == 1890u);
    CHECK(ms.fullGrains == 1890u);
    CHECK(ms.partialGrains == 0u);
    CHECK(ms.starvedGrains == 0u);
    CHECK(ms.pausedGrains == 0u);
    CHECK(ms.framesRendered == kAudioFrames);
    CHECK(ms.contentFrames == kAudioFrames);
    CHECK(ms.silenceFrames == 0u);
    CHECK(ms.primingFramesTrimmed == 0u);
    CHECK(ms.repayFramesDropped == 0u);
    CHECK(ms.pendingRepayFrames == 0u);
    CHECK(ms.eofGrains == 1u);
    CHECK(ms.restarts == 1u);
    CHECK(ms.seeks == 0u);
    CHECK(!service.movieAudio().isPrepared());

    const VideoServiceStats stats_after = service.stats();
    CHECK(stats_after.preloads == stats_before.preloads + 1u);
    CHECK(stats_after.preloadFailures == stats_before.preloadFailures);
    CHECK(stats_after.playCalls == stats_before.playCalls + 1u);
    CHECK(stats_after.ends == stats_before.ends + 1u);
    CHECK(stats_after.framesPresented ==
          stats_before.framesPresented + kFrames);
    CHECK(stats_after.framesDropped == stats_before.framesDropped);
    CHECK(stats_after.loops == stats_before.loops);
    CHECK(stats_after.seeks == stats_before.seeks);
    CHECK(stats_after.uploadFailures == 0u);
    CHECK(stats_after.updates == stats_before.updates + kFrames);
    CHECK(stats_after.activeUpdates ==
          stats_before.activeUpdates + kFrames);
    CHECK(stats_after.audioDrivenUpdates ==
          stats_before.audioDrivenUpdates + kFrames);
    CHECK(stats_after.wallDrivenUpdates == stats_before.wallDrivenUpdates);
    CHECK(stats_after.audioFallbackUpdates ==
          stats_before.audioFallbackUpdates);
    CHECK(mem.uploadCount - uploads_before == kFrames);
    CHECK(framesContiguous(mem, frame_indices_before, kFrames));
    CHECK(mem.lastFrameIndex == kFrames - 1u);

    const RuntimeEngineStatus st = engine.status();
    CHECK(!st.story_waiting_external);
    CHECK(st.story_wait_reason.empty());
    CHECK(st.story_movie_wait_resumes ==
          st_before.story_movie_wait_resumes + 1u);
    CHECK(st.movie_waits_resolved ==
          st_before.movie_waits_resolved + 1u);
    CHECK(st.movie_play_commands == st_before.movie_play_commands + 1u);
    CHECK(st.movie_plays_started == st_before.movie_plays_started + 1u);
    CHECK(st.movie_play_failures == st_before.movie_play_failures);
    CHECK(st.movie_stops == st_before.movie_stops + 1u);
    CHECK(st.story_scripts_finished ==
          st_before.story_scripts_finished + 1u);
    CHECK(st.story_last_error.empty());
    CHECK(st.movie_last_error.empty());
    CHECK(st.movie_last_key == kEnd05Key);

    std::cout << "e2e: script=CS_EVENT_END05_00 key=" << st.movie_last_key
              << " ticks=" << ticks << " frames=" << ar.frames_rendered
              << " presented_delta="
              << (stats_after.framesPresented - stats_before.framesPresented)
              << " uploads_delta=" << (mem.uploadCount - uploads_before)
              << " last_frame=" << mem.lastFrameIndex
              << " mismatches=" << ar.mismatches
              << " clamps=" << ar.clamps
              << " rendered_sha=" << ar.rendered_sha256
              << " wait_resumes=" << st.story_movie_wait_resumes
              << " stops_delta=" << (st.movie_stops - st_before.movie_stops)
              << "\n";
  }

  // =========================================================================
  // Scenario 2: CS_Search_FamRoomDocuments
  //   PlayMovie DA_ComicMovie_SpecialArt000 -> T_SPECIALART_000
  //   (144f @ 24 fps, 288,000 AAC frames = 6.0 s)
  // =========================================================================
  {
    constexpr uint32_t kFrames = 144;
    constexpr uint64_t kAudioFrames = 288000;
    constexpr uint32_t kPerTick = 2000;
    constexpr double kFps = 24.0;
    constexpr double kDt = 1.0 / 24.0;

    const uint64_t uploads_before = mem.uploadCount;
    const size_t frame_indices_before = mem.frameIndices.size();
    const size_t preloads_before = preloads.size();
    const VideoServiceStats stats_before = service.stats();
    const RuntimeEngineStatus st_before = engine.status();
    CHECK(service.movieAudio().source().framesDelivered() == 0u);

    error.clear();
    CHECK_MSG(engine.runStoryScript(
                  "/Game/Bacchus/EventScript/Search/FamRoom/"
                  "CS_Search_FamRoomDocuments",
                  &error),
              error);
    {
      const RuntimeEngineStatus st = engine.status();
      CHECK(!st.story_waiting_external);
      CHECK(st.story_last_error.empty());
      CHECK(st.movie_last_error.empty());
      CHECK(st.story_scripts_finished ==
            st_before.story_scripts_finished + 1u);
      CHECK(st.movie_last_key == kSpecialArtKey);
      CHECK(st.movie_play_commands == st_before.movie_play_commands + 1u);
      CHECK(st.movie_plays_started == st_before.movie_plays_started + 1u);
      CHECK(st.movie_preloads_ok == st_before.movie_preloads_ok + 1u);
      CHECK(st.movie_play_failures == st_before.movie_play_failures);
      CHECK(st.movie_stops == st_before.movie_stops);
      CHECK(!st.movie_fullscreen_active);
      CHECK(!st.movie_wait_pending);
      CHECK(st.movie_waits_resolved == st_before.movie_waits_resolved);
      CHECK(st.story_movie_wait_resumes ==
            st_before.story_movie_wait_resumes);
    }
    CHECK(service.state() == VideoServiceState::Playing);
    CHECK(service.currentKey() == kSpecialArtKey);
    CHECK(service.hasAudioTrack());
    CHECK(service.videoInfo().width == 1920u);
    CHECK(service.videoInfo().height == 1080u);
    CHECK(service.videoInfo().frameCount == kFrames);
    CHECK_NEAR(service.videoInfo().fps, kFps, 1e-6);
    CHECK_NEAR(service.durationSeconds(), 6.0, 1e-9);
    CHECK(std::string(service.player().backendName()) ==
          "ps4-openh264-software-decode");
    CHECK(service.movieAudio().isPrepared());
    CHECK(service.movieAudio().presentedFrames() == kAudioFrames);
    CHECK_NEAR(service.movieAudio().durationSeconds(), 6.0, 1e-9);
    CHECK(containsText(service.movieAudio().path(), "movie_10.mp4"));
    auto& clock = service.ps4AudioClock();
    CHECK(clock.available());
    CHECK(clock.isAnchored());
    CHECK(clock.playing());
    CHECK(clock.hardwareFrames() == 0u);
    CHECK_NEAR(clock.mediaTimeSeconds(), 0.0, 1e-12);
    CHECK(clock.stats().seeks == 1u);
    CHECK(mem.uploadCount - uploads_before == 1u);
    CHECK(mem.lastFrameIndex == 0u);
    CHECK(preloads.size() == preloads_before + 1u);
    if (preloads.size() == preloads_before + 1u) {
      checkPreloadRecord(preloads[preloads_before], kSpecialArtKey, kFrames,
                         kFps, 6.0, kAudioFrames, "movie_10.mp4",
                         "specialart preload");
    }

    MixedAudioDriver driver(ref_specialart, kAudioFrames);
    int ticks = 0;
    while (service.state() == VideoServiceState::Playing && ticks < 1000) {
      CHECK(clock.playing());
      driver.renderTick(service, kPerTick);
      ++ticks;
      const uint64_t hw =
          static_cast<uint64_t>(ticks) * static_cast<uint64_t>(kPerTick);
      CHECK(clock.hardwareFrames() == hw);
      CHECK(service.movieAudio().source().framesDelivered() == hw);
      const VideoServiceUpdateResult r = service.update(kDt);
      const uint32_t expected_frame = static_cast<uint32_t>(
          std::min<uint64_t>(static_cast<uint64_t>(ticks), kFrames - 1u));
      CHECK(r.player.clockSource == ClockSource::Audio);
      CHECK(r.frameIndex == expected_frame);
      CHECK(r.framePresented ==
            (static_cast<uint32_t>(ticks) < kFrames));
      CHECK(r.ended == (static_cast<uint32_t>(ticks) == kFrames));
      CHECK_NEAR(r.positionSeconds, static_cast<double>(ticks) / kFps, 1e-9);
      CHECK(service.state() ==
            (ticks < static_cast<int>(kFrames)
                 ? VideoServiceState::Playing
                 : VideoServiceState::Ended));
      CHECK(mem.uploadCount ==
            uploads_before +
                std::min<uint64_t>(static_cast<uint64_t>(ticks) + 1u,
                                   kFrames));
      CHECK(mem.lastFrameIndex == expected_frame);
      if (static_cast<uint32_t>(ticks) == kFrames) {
        CHECK(!r.framePresented);
        CHECK(!clock.playing());
        CHECK(clock.available());
        CHECK_NEAR(clock.mediaTimeSeconds(), 6.0, 1e-9);
      }
      CHECK(engine.tick(kDt));
      // PlayMovie is not a tracked fullscreen movie: the service stays in
      // Ended and is not auto-stopped by a movie_service tick.
      CHECK(service.state() ==
            (ticks < static_cast<int>(kFrames)
                 ? VideoServiceState::Playing
                 : VideoServiceState::Ended));
    }
    CHECK(ticks == static_cast<int>(kFrames));

    const AudioDriverResult ar = driver.finish();
    checkAudioDriverResult(ar, kAudioFrames, "specialart", false);
    CHECK(service.state() == VideoServiceState::Ended);
    CHECK(clock.hardwareFrames() == kAudioFrames);
    CHECK(!clock.playing());
    CHECK(clock.available());
    const dg::video::Ps4AudioOutClockStats cs = clock.stats();
    CHECK(cs.grainsSubmitted == 1152u);
    CHECK(cs.framesOutput == kAudioFrames);
    CHECK(cs.contentFrames == kAudioFrames);
    CHECK(cs.silenceFrames == 0u);
    CHECK(cs.underrunGrains == 0u);
    CHECK(cs.contentGrains == 1152u);
    CHECK(cs.repaidFrames == 0u);
    CHECK(cs.repaymentGrains == 0u);
    CHECK(cs.droppedDebtFrames == 0u);
    CHECK(cs.pausedGrains == 0u);
    CHECK(cs.seeks == 1u);
    CHECK(cs.maxDebtFramesObserved == 0u);

    const dg::video::MovieAudioGrainFeederStats ms =
        service.movieAudio().stats();
    CHECK(ms.grainsRendered == 1152u);
    CHECK(ms.fullGrains == 1152u);
    CHECK(ms.partialGrains == 0u);
    CHECK(ms.starvedGrains == 0u);
    CHECK(ms.pausedGrains == 0u);
    CHECK(ms.framesRendered == kAudioFrames);
    CHECK(ms.contentFrames == kAudioFrames);
    CHECK(ms.silenceFrames == 0u);
    CHECK(ms.primingFramesTrimmed == 0u);
    CHECK(ms.repayFramesDropped == 0u);
    CHECK(ms.pendingRepayFrames == 0u);
    CHECK(ms.eofGrains == 1u);
    CHECK(ms.restarts == 1u);
    CHECK(ms.seeks == 0u);
    CHECK(service.movieAudio().isPrepared());

    const VideoServiceStats stats_after = service.stats();
    CHECK(stats_after.preloads == stats_before.preloads + 1u);
    CHECK(stats_after.preloadFailures == stats_before.preloadFailures);
    CHECK(stats_after.playCalls == stats_before.playCalls + 1u);
    CHECK(stats_after.ends == stats_before.ends + 1u);
    CHECK(stats_after.framesPresented ==
          stats_before.framesPresented + kFrames);
    CHECK(stats_after.framesDropped == stats_before.framesDropped);
    CHECK(stats_after.loops == stats_before.loops);
    CHECK(stats_after.seeks == stats_before.seeks);
    CHECK(stats_after.uploadFailures == 0u);
    CHECK(stats_after.updates == stats_before.updates + kFrames);
    CHECK(stats_after.activeUpdates ==
          stats_before.activeUpdates + kFrames);
    CHECK(stats_after.audioDrivenUpdates ==
          stats_before.audioDrivenUpdates + kFrames);
    CHECK(stats_after.wallDrivenUpdates == stats_before.wallDrivenUpdates);
    CHECK(stats_after.audioFallbackUpdates ==
          stats_before.audioFallbackUpdates);
    CHECK(mem.uploadCount - uploads_before == kFrames);
    CHECK(framesContiguous(mem, frame_indices_before, kFrames));
    CHECK(mem.lastFrameIndex == kFrames - 1u);

    const RuntimeEngineStatus st = engine.status();
    CHECK(!st.story_waiting_external);
    CHECK(st.story_last_error.empty());
    CHECK(st.movie_stops == st_before.movie_stops);
    CHECK(st.movie_play_commands == st_before.movie_play_commands + 1u);
    CHECK(st.movie_plays_started == st_before.movie_plays_started + 1u);
    CHECK(st.movie_play_failures == st_before.movie_play_failures);
    CHECK(st.story_router_routed_events ==
          st_before.story_router_routed_events + 6u);
    CHECK(st.story_router_unrouted_events ==
          st_before.story_router_unrouted_events + 20u);

    std::cout << "e2e: script=CS_Search_FamRoomDocuments key="
              << st.movie_last_key << " ticks=" << ticks
              << " frames=" << ar.frames_rendered
              << " presented_delta="
              << (stats_after.framesPresented - stats_before.framesPresented)
              << " uploads_delta=" << (mem.uploadCount - uploads_before)
              << " last_frame=" << mem.lastFrameIndex
              << " mismatches=" << ar.mismatches
              << " clamps=" << ar.clamps
              << " rendered_sha=" << ar.rendered_sha256
              << " routed_delta="
              << (st.story_router_routed_events -
                  st_before.story_router_routed_events)
              << " unrouted_delta="
              << (st.story_router_unrouted_events -
                  st_before.story_router_unrouted_events)
              << "\n";

    // Stop from Ended keeps the catalog and releases the movie audio source.
    CHECK(service.stop());
    CHECK(service.state() == VideoServiceState::Idle);
    CHECK(!service.movieAudio().isPrepared());
  }

  engine.shutdown();
  CHECK(!engine.initialized());
  CHECK(engine.videoService() == nullptr);
  CHECK(service.hasCatalog());
  CHECK(service.state() == VideoServiceState::Idle);

  // =========================================================================
  // Scenario 3: direct recovered comic movie event
  //   DA_ComicMovie_EV010_090 -> T_EVENT_010_090 (movie_00.mp4)
  //   26f @ 24 fps, 52,000 AAC frames (13/12 s)
  // =========================================================================
  {
    CHECK(MoviePresentationService::resolveMovieKey(kComicEv010090Ref) ==
          kMovie0Key);
    MemoryFrameUploader mem3;
    VideoServiceConfig vcfg3;
    vcfg3.backend = VideoBackendKind::Ps4Decode;
    vcfg3.audioSync = AudioSyncMode::Ps4AudioOutClock;
    vcfg3.movieAudioEnabled = true;
    vcfg3.paths.app0Root = app0.generic_string();
    vcfg3.paths.app0Mount = "/app0";
    vcfg3.uploader = &mem3;
    VideoService video(vcfg3);
    std::string err;
    dg::runtime::ManifestValidationReport report3;
    CHECK_MSG(video.loadManifest(manifest_path, &report3, &err), err);
    CHECK(report3.ok);
    CHECK(video.catalog().size() == 85u);

    MoviePresentationService movie_service(&video);
    EventRouter router;
    router.set_presentation_service(&movie_service);
    router.set_dialogue_service(&movie_service);
    CHECK(router.dispatch(makeMovieEvent("play_movie", kComicEv010090Ref)) ==
          RouteCategory::Movie);

    const auto& mstats = movie_service.stats();
    CHECK(mstats.play_movie == 1u);
    CHECK(mstats.play_fullscreen_movie == 0u);
    CHECK(mstats.preloads_ok == 1u);
    CHECK(mstats.plays_started == 1u);
    CHECK(mstats.play_failures == 0u);
    CHECK(mstats.last_error.empty());
    CHECK(mstats.last_movie_request == kComicEv010090Ref);
    CHECK(mstats.last_movie_key == kMovie0Key);
    CHECK(!movie_service.fullscreenMovieActive());
    CHECK(!movie_service.waitPending());

    constexpr uint32_t kFrames = 26;
    constexpr uint64_t kAudioFrames = 52000;
    constexpr uint32_t kPerTick = 2000;
    constexpr double kFps = 24.0;
    constexpr double kDt = 1.0 / 24.0;

    CHECK(video.state() == VideoServiceState::Playing);
    CHECK(video.currentKey() == kMovie0Key);
    CHECK(video.hasAudioTrack());
    CHECK(video.videoInfo().width == 1320u);  // T_EVENT_010_090 is 1320x600
    CHECK(video.videoInfo().height == 600u);
    CHECK(video.videoInfo().frameCount == kFrames);
    CHECK_NEAR(video.videoInfo().fps, kFps, 1e-6);
    CHECK_NEAR(video.durationSeconds(), 13.0 / 12.0, 1e-9);
    CHECK(std::string(video.player().backendName()) ==
          "ps4-openh264-software-decode");
    CHECK(video.movieAudio().isPrepared());
    CHECK(video.movieAudio().presentedFrames() == kAudioFrames);
    CHECK_NEAR(video.movieAudio().durationSeconds(), 13.0 / 12.0, 1e-9);
    CHECK(containsText(video.movieAudio().path(), "movie_00.mp4"));
    auto& clock = video.ps4AudioClock();
    CHECK(clock.available());
    CHECK(clock.isAnchored());
    CHECK(clock.playing());
    CHECK(clock.hardwareFrames() == 0u);
    CHECK_NEAR(clock.mediaTimeSeconds(), 0.0, 1e-12);
    CHECK(clock.stats().seeks == 1u);
    CHECK(mem3.uploadCount == 1u);
    CHECK(mem3.lastFrameIndex == 0u);
    CHECK(mem3.width == 1320u && mem3.height == 600u);

    MixedAudioDriver driver(ref_movie0, kAudioFrames);
    int ticks = 0;
    while (ticks < static_cast<int>(kFrames)) {
      CHECK(clock.playing());
      driver.renderTick(video, kPerTick);
      ++ticks;
      const uint64_t hw =
          static_cast<uint64_t>(ticks) * static_cast<uint64_t>(kPerTick);
      CHECK(clock.hardwareFrames() == hw);
      CHECK(video.movieAudio().source().framesDelivered() == hw);
      const VideoServiceUpdateResult r = video.update(kDt);
      const uint32_t expected_frame = static_cast<uint32_t>(
          std::min<uint64_t>(static_cast<uint64_t>(ticks), kFrames - 1u));
      CHECK(r.player.clockSource == ClockSource::Audio);
      CHECK(r.frameIndex == expected_frame);
      CHECK(r.framePresented ==
            (static_cast<uint32_t>(ticks) < kFrames));
      CHECK(r.ended == (static_cast<uint32_t>(ticks) == kFrames));
      CHECK_NEAR(r.positionSeconds, static_cast<double>(ticks) / kFps, 1e-9);
      CHECK(video.state() ==
            (ticks < static_cast<int>(kFrames)
                 ? VideoServiceState::Playing
                 : VideoServiceState::Ended));
      CHECK(mem3.uploadCount ==
            std::min<uint64_t>(static_cast<uint64_t>(ticks) + 1u, kFrames));
      CHECK(mem3.lastFrameIndex == expected_frame);
      if (static_cast<uint32_t>(ticks) == kFrames) {
        CHECK(!r.framePresented);
        CHECK(!clock.playing());
        CHECK(clock.available());
        CHECK_NEAR(clock.mediaTimeSeconds(), 13.0 / 12.0, 1e-9);
      }
    }
    CHECK(video.state() == VideoServiceState::Ended);
    CHECK(video.hasAudioTrack());
    CHECK_NEAR(video.positionSeconds(), 13.0 / 12.0, 1e-9);
    CHECK_NEAR(video.durationSeconds(), 13.0 / 12.0, 1e-9);

    const AudioDriverResult ar = driver.finish();
    checkAudioDriverResult(ar, kAudioFrames, "movie_00", false);
    CHECK(clock.hardwareFrames() == kAudioFrames);
    CHECK(!clock.playing());
    CHECK(clock.available());
    const dg::video::Ps4AudioOutClockStats cs = clock.stats();
    CHECK(cs.grainsSubmitted == 208u);
    CHECK(cs.framesOutput == kAudioFrames);
    CHECK(cs.contentFrames == kAudioFrames);
    CHECK(cs.silenceFrames == 0u);
    CHECK(cs.underrunGrains == 0u);
    CHECK(cs.contentGrains == 208u);
    CHECK(cs.repaidFrames == 0u);
    CHECK(cs.repaymentGrains == 0u);
    CHECK(cs.droppedDebtFrames == 0u);
    CHECK(cs.pausedGrains == 0u);
    CHECK(cs.seeks == 1u);
    CHECK(cs.maxDebtFramesObserved == 0u);

    const dg::video::MovieAudioGrainFeederStats ms =
        video.movieAudio().stats();
    CHECK(ms.grainsRendered == 208u);
    CHECK(ms.fullGrains == 208u);
    CHECK(ms.partialGrains == 0u);
    CHECK(ms.starvedGrains == 0u);
    CHECK(ms.pausedGrains == 0u);
    CHECK(ms.framesRendered == kAudioFrames);
    CHECK(ms.contentFrames == kAudioFrames);
    CHECK(ms.silenceFrames == 0u);
    CHECK(ms.primingFramesTrimmed == 0u);
    CHECK(ms.repayFramesDropped == 0u);
    CHECK(ms.pendingRepayFrames == 0u);
    CHECK(ms.eofGrains == 1u);
    CHECK(ms.restarts == 1u);
    CHECK(ms.seeks == 0u);
    CHECK(video.movieAudio().isPrepared());

    const VideoServiceStats vs = video.stats();
    CHECK(vs.preloads == 1u);
    CHECK(vs.preloadFailures == 0u);
    CHECK(vs.playCalls == 1u);
    CHECK(vs.ends == 1u);
    CHECK(vs.framesPresented == kFrames);
    CHECK(vs.framesDropped == 0u);
    CHECK(vs.loops == 0u);
    CHECK(vs.seeks == 0u);
    CHECK(vs.uploadFailures == 0u);
    CHECK(vs.updates == kFrames);
    CHECK(vs.activeUpdates == kFrames);
    CHECK(vs.audioDrivenUpdates == kFrames);
    CHECK(vs.wallDrivenUpdates == 0u);
    CHECK(vs.audioFallbackUpdates == 0u);
    CHECK(mem3.uploadCount == kFrames);
    CHECK(framesContiguous(mem3, 0, kFrames));
    CHECK(mem3.lastFrameIndex == kFrames - 1u);
    // Real decoded last frame (not black / all-zero alpha).
    bool any_rgb = false;
    for (size_t i = 0; i + 3 < mem3.pixels.size(); i += 4) {
      if (mem3.pixels[i] != 0 || mem3.pixels[i + 1] != 0 ||
          mem3.pixels[i + 2] != 0) {
        any_rgb = true;
        break;
      }
    }
    CHECK(any_rgb);
    const std::string last_frame_sha =
        dg::runtime::sha256Hex(mem3.pixels.data(), mem3.pixels.size());
    CHECK(last_frame_sha.size() == 64u);

    std::cout << "e2e: direct=play_movie DA_ComicMovie_EV010_090 key="
              << mstats.last_movie_key << " ticks=" << ticks
              << " frames=" << ar.frames_rendered
              << " mismatches=" << ar.mismatches
              << " clamps=" << ar.clamps
              << " rendered_sha=" << ar.rendered_sha256
              << " ref_pcm16_sha=" << ref_movie0_sha
              << " last_frame_rgba_sha=" << last_frame_sha << "\n";

    CHECK(video.stop());
    CHECK(video.state() == VideoServiceState::Idle);
    CHECK(!video.movieAudio().isPrepared());
  }

  // =========================================================================
  // Scenario 4: real-original Logo movie (movie_68, 973f @ 24 fps,
  //   1,946,000 AAC frames) whose AAC track decodes to sparse +/-1-LSB PCM.
  //   25 ticks * 2,000 audio frames = 50,000 frames (1.0416667 s): frames
  //   0..25 presented; the nonzero PCM mixed with the near-full-scale bed
  //   exercises both clamp branches of mixMovieAudio. Stopped mid-play; the
  //   clock and feeder must release cleanly.
  // =========================================================================
  if (have_logo) {
    MemoryFrameUploader mem4;
    VideoServiceConfig vcfg4;
    vcfg4.backend = VideoBackendKind::Ps4Decode;
    vcfg4.audioSync = AudioSyncMode::Ps4AudioOutClock;
    vcfg4.movieAudioEnabled = true;
    vcfg4.paths.app0Root = app0.generic_string();
    vcfg4.paths.app0Mount = "/app0";
    vcfg4.uploader = &mem4;
    VideoService video4(vcfg4);
    std::string err4;
    dg::runtime::ManifestValidationReport report4;
    CHECK_MSG(video4.loadManifest(manifest_path, &report4, &err4), err4);
    CHECK(report4.ok);
    CHECK(video4.catalog().size() == 85u);

    MoviePresentationService movie_service4(&video4);
    EventRouter router4;
    router4.set_presentation_service(&movie_service4);
    router4.set_dialogue_service(&movie_service4);
    CHECK(router4.dispatch(makeMovieEvent("play_movie", kLogoKey)) ==
          RouteCategory::Movie);
    CHECK(movie_service4.stats().play_movie == 1u);
    CHECK(movie_service4.stats().plays_started == 1u);
    CHECK(movie_service4.stats().play_failures == 0u);
    CHECK(movie_service4.stats().last_error.empty());
    CHECK(movie_service4.stats().last_movie_key == kLogoKey);

    constexpr uint32_t kFrames = 973;
    constexpr uint64_t kAudioFrames = 1946000;
    constexpr uint32_t kPerTick = 2000;
    constexpr int kTicks = 25;
    constexpr uint64_t kRenderFrames =
        static_cast<uint64_t>(kTicks) * static_cast<uint64_t>(kPerTick);
    constexpr double kFps = 24.0;
    constexpr double kDt = 1.0 / 24.0;

    CHECK(video4.state() == VideoServiceState::Playing);
    CHECK(video4.currentKey() == kLogoKey);
    CHECK(video4.hasAudioTrack());
    CHECK(video4.videoInfo().width == 1920u);
    CHECK(video4.videoInfo().height == 1080u);
    CHECK(video4.videoInfo().frameCount == kFrames);
    CHECK_NEAR(video4.videoInfo().fps, kFps, 1e-6);
    CHECK_NEAR(video4.durationSeconds(), 973.0 / 24.0, 1e-9);
    CHECK(std::string(video4.player().backendName()) ==
          "ps4-openh264-software-decode");
    CHECK(video4.movieAudio().isPrepared());
    CHECK(video4.movieAudio().presentedFrames() == kAudioFrames);
    CHECK_NEAR(video4.movieAudio().durationSeconds(), 973.0 / 24.0, 1e-9);
    CHECK(containsText(video4.movieAudio().path(), "movie_68.mp4"));
    auto& clock4 = video4.ps4AudioClock();
    CHECK(clock4.available());
    CHECK(clock4.isAnchored());
    CHECK(clock4.playing());
    CHECK(clock4.hardwareFrames() == 0u);
    CHECK_NEAR(clock4.mediaTimeSeconds(), 0.0, 1e-12);
    CHECK(clock4.stats().seeks == 1u);
    CHECK(mem4.uploadCount == 1u);
    CHECK(mem4.lastFrameIndex == 0u);
    CHECK(mem4.width == 1920u && mem4.height == 1080u);

    MixedAudioDriver driver4(ref_logo, kAudioFrames);
    int ticks = 0;
    while (ticks < kTicks) {
      CHECK(clock4.playing());
      driver4.renderTick(video4, kPerTick);
      ++ticks;
      const uint64_t hw =
          static_cast<uint64_t>(ticks) * static_cast<uint64_t>(kPerTick);
      CHECK(clock4.hardwareFrames() == hw);
      CHECK(video4.movieAudio().source().framesDelivered() == hw);
      const VideoServiceUpdateResult r = video4.update(kDt);
      CHECK(r.player.clockSource == ClockSource::Audio);
      CHECK(r.frameIndex == static_cast<uint32_t>(ticks));
      CHECK(r.framePresented);
      CHECK(!r.ended);
      CHECK_NEAR(r.positionSeconds, static_cast<double>(ticks) / kFps, 1e-9);
      CHECK(video4.state() == VideoServiceState::Playing);
      CHECK(mem4.uploadCount == static_cast<uint64_t>(ticks) + 1u);
      CHECK(mem4.lastFrameIndex == static_cast<uint32_t>(ticks));
    }
    CHECK(ticks == kTicks);
    const AudioDriverResult ar4 = driver4.finish();
    checkAudioDriverResult(ar4, kRenderFrames, "logo", true);
    CHECK(clock4.hardwareFrames() == kRenderFrames);
    CHECK(clock4.playing());
    CHECK(clock4.available());
    const dg::video::Ps4AudioOutClockStats cs4 = clock4.stats();
    CHECK(cs4.grainsSubmitted == 200u);
    CHECK(cs4.framesOutput == kRenderFrames);
    CHECK(cs4.contentFrames == kRenderFrames);
    CHECK(cs4.silenceFrames == 0u);
    CHECK(cs4.underrunGrains == 0u);
    CHECK(cs4.contentGrains == 200u);
    CHECK(cs4.repaidFrames == 0u);
    CHECK(cs4.repaymentGrains == 0u);
    CHECK(cs4.droppedDebtFrames == 0u);
    CHECK(cs4.pausedGrains == 0u);
    CHECK(cs4.seeks == 1u);
    CHECK(cs4.maxDebtFramesObserved == 0u);

    const dg::video::MovieAudioGrainFeederStats ms4 =
        video4.movieAudio().stats();
    CHECK(ms4.grainsRendered == 200u);
    CHECK(ms4.fullGrains == 200u);
    CHECK(ms4.partialGrains == 0u);
    CHECK(ms4.starvedGrains == 0u);
    CHECK(ms4.pausedGrains == 0u);
    CHECK(ms4.framesRendered == kRenderFrames);
    CHECK(ms4.contentFrames == kRenderFrames);
    CHECK(ms4.silenceFrames == 0u);
    CHECK(ms4.repayFramesDropped == 0u);
    CHECK(ms4.pendingRepayFrames == 0u);
    CHECK(ms4.eofGrains == 0u);
    CHECK(ms4.restarts == 1u);
    CHECK(ms4.seeks == 0u);

    const VideoServiceStats vs4 = video4.stats();
    CHECK(vs4.preloads == 1u);
    CHECK(vs4.preloadFailures == 0u);
    CHECK(vs4.playCalls == 1u);
    CHECK(vs4.ends == 0u);
    CHECK(vs4.framesPresented == static_cast<uint64_t>(kTicks) + 1u);
    CHECK(vs4.framesDropped == 0u);
    CHECK(vs4.uploadFailures == 0u);
    CHECK(vs4.updates == static_cast<uint64_t>(kTicks));
    CHECK(vs4.activeUpdates == static_cast<uint64_t>(kTicks));
    CHECK(vs4.audioDrivenUpdates == static_cast<uint64_t>(kTicks));
    CHECK(vs4.wallDrivenUpdates == 0u);
    CHECK(vs4.audioFallbackUpdates == 0u);
    CHECK(mem4.uploadCount == static_cast<uint64_t>(kTicks) + 1u);
    CHECK(framesContiguous(mem4, 0, kTicks + 1));

    CHECK(video4.stop());
    CHECK(video4.state() == VideoServiceState::Idle);
    CHECK(!video4.movieAudio().isPrepared());
    CHECK(!clock4.available());
    CHECK(!clock4.playing());
    CHECK(video4.stats().stopCalls == 1u);
    CHECK(video4.movieAudio().source().framesDelivered() == 0u);

    std::cout << "e2e: logo=play_movie key=" << kLogoKey
              << " ticks=" << ticks << " frames=" << ar4.frames_rendered
              << " nonzero_ref_samples=" << ar4.nonzero_ref_samples
              << " mismatches=" << ar4.mismatches
              << " clamps=" << ar4.clamps
              << " pos_clamps=" << ar4.pos_clamps
              << " neg_clamps=" << ar4.neg_clamps
              << " rendered_sha=" << ar4.rendered_sha256
              << " ref_pcm16_sha=" << ref_logo_sha
              << " last_frame=" << mem4.lastFrameIndex << "\n";
  }
}

}  // namespace

int main() {
  testScriptAudioE2E();

  if (dg::runtime::test::g_failures == 0) {
    std::printf("dg_ps4_movie_command_audio_e2e_tests: PASS checks=%d\n",
                dg::runtime::test::g_checks);
    return 0;
  }
  std::printf(
      "dg_ps4_movie_command_audio_e2e_tests: %d failure(s) of %d checks\n",
      dg::runtime::test::g_failures, dg::runtime::test::g_checks);
  return 1;
}
