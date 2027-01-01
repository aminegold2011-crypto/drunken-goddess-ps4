// fix05 (agent-43) host integration tests for the production movie audio
// playback chain:
//
//   original MP4 -> Mp4MovieAudioPcmSource -> MovieAudioGrainFeeder
//     -> MovieAudioPlayback -> mixMovieAudio (mixer + movie, clamp)
//     -> VideoService lifecycle (preload/play/pause/seek/loop/end/stop).
//
// Real shipping originals from DG_VIDEO_ORIGINAL_DIR:
//   Logo/T_PRERENDER_OP_EN.mp4  full 1,946,000-frame FDK PCM SHA-256 anchor
//   Event/T_EVENT_010_090.mp4   52,000-frame edit-list movie0 anchor
//   Fam/T_FAM_RULE_CUTIN.mp4    no audio track (fail-closed)
// Optional prepared uniform720 pack from DG_VIDEO_MOVIE_DIR (editMediaTime
// 1024 -> headTrim 2048, tail zero-padding).
#if defined(__ORBIS__)
#error "movie_audio_playback_tests.cpp is a host-only test"
#endif

#include <algorithm>
#include <atomic>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <iostream>
#include <memory>
#include <string>
#include <thread>
#include <vector>

#include "runtime/movie_audio_playback.h"
#include "runtime/sha256.h"
#include "test_harness.h"
#include "video/aac_decoder.h"

namespace dg::runtime::test {
namespace {

using dg::video::MovieAudioGrainFeeder;
using dg::video::Mp4MovieAudioPcmSource;
using dg::video::Ps4AudioOutClock;
using dg::video::kMovieAudioChannels;
using dg::video::kMovieAudioSampleRate;
using dg::video::aacDecoderCompiled;

constexpr const char* kLogoPcmSha256 =
    "ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc";
constexpr const char* kMovie0PcmSha256 =
    "6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c";
constexpr uint32_t kGrain = MovieAudioPlayback::kGrainFrames;
constexpr uint64_t kLogoFrames = 1946000;
constexpr uint64_t kMovie0Frames = 52000;

float refPcm16ToFloat(int16_t value) {
  float scaled = static_cast<float>(value) / 32767.0f;
  if (scaled > 1.0f) scaled = 1.0f;
  if (scaled < -1.0f) scaled = -1.0f;
  return scaled;
}

std::string sha256Pcm16(const std::vector<int16_t>& pcm, size_t frames) {
  dg::runtime::Sha256 sha;
  sha.update(pcm.data(), frames * kMovieAudioChannels * sizeof(int16_t));
  return sha.finalHex();
}

uint64_t fnv1a64(const void* data, size_t bytes,
                 uint64_t hash = 1469598103934665603ULL) {
  const uint8_t* p = static_cast<const uint8_t*>(data);
  for (size_t i = 0; i < bytes; ++i) {
    hash ^= p[i];
    hash *= 1099511628211ULL;
  }
  return hash;
}

std::string hex64(uint64_t value) {
  char buf[17];
  std::snprintf(buf, sizeof(buf), "%016llx",
                static_cast<unsigned long long>(value));
  return std::string(buf);
}

bool allZero(const std::vector<float>& buf) {
  for (float v : buf) {
    if (v != 0.0f) return false;
  }
  return true;
}

bool matchesPcm(const std::vector<float>& rendered,
                const std::vector<int16_t>& pcm, size_t startFrame,
                size_t frames) {
  if (rendered.size() < frames * kMovieAudioChannels) return false;
  if ((startFrame + frames) * kMovieAudioChannels > pcm.size()) return false;
  for (size_t i = 0; i < frames * kMovieAudioChannels; ++i) {
    if (rendered[i] !=
        refPcm16ToFloat(pcm[startFrame * kMovieAudioChannels + i])) {
      return false;
    }
  }
  return true;
}

std::filesystem::path findMovie(const std::filesystem::path& root,
                                const std::string& filename) {
  std::error_code ec;
  for (const std::filesystem::directory_entry& entry :
       std::filesystem::recursive_directory_iterator(root, ec)) {
    if (entry.is_regular_file(ec) &&
        entry.path().filename().string() == filename) {
      return entry.path();
    }
  }
  return {};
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

// ---------------------------------------------------------------------------
// Contract / fail-closed (no media needed)
// ---------------------------------------------------------------------------
void testPlaybackContract() {
  std::vector<float> buf(kGrain * kMovieAudioChannels, 123.0f);
  MovieAudioPlayback pb;
  CHECK(!pb.isPrepared());
  CHECK(!pb.attached());
  CHECK(pb.clock() == nullptr);
  CHECK(!pb.atEnd());
  pb.renderFloat(buf.data(), kGrain);
  CHECK(allZero(buf));

  std::string err;
  CHECK(!pb.start(0.0, &err));
  CHECK(containsText(err, "not prepared"));
  CHECK(!pb.seek(0.1, &err));
  CHECK(containsText(err, "not prepared"));
  Ps4AudioOutClock unattachedClock;
  CHECK(!pb.seekAndResetClock(0.1, &unattachedClock, &err));
  CHECK(containsText(err, "not prepared"));
  CHECK(unattachedClock.stats().seeks == 0);
  CHECK(!pb.startAndClearClockDebt(0.1, &unattachedClock, &err));
  CHECK(containsText(err, "not prepared"));

  // Empty path and non-MP4 garbage never attach a source.
  CHECK(!pb.prepare("", &err));
  CHECK(!pb.isPrepared());
  CHECK(!pb.lastError().empty());
  CHECK(!err.empty());
  pb.renderFloat(buf.data(), kGrain);
  CHECK(allZero(buf));

  TempDir dir("pb_contract");
  const std::string garbage = dir.file("garbage.mp4");
  writeFile(garbage, "this is not an mp4 file at all");
  err.clear();
  CHECK(!pb.prepare(garbage, &err));
  CHECK(!pb.isPrepared());
  CHECK(!pb.attached());
  CHECK(containsText(err, "movie audio"));
  CHECK(pb.lastError() == err);
  pb.renderFloat(buf.data(), kGrain);
  CHECK(allZero(buf));

  // stop() is idempotent.
  pb.stop();
  pb.stop();
  CHECK(!pb.isPrepared());
  pb.renderFloat(nullptr, kGrain);  // must not crash
}

// ---------------------------------------------------------------------------
// Prepared uniform720 pack (edit list media_time=1024, tail zero padding)
// ---------------------------------------------------------------------------
void testPlaybackPreparedPack() {
  const char* env = std::getenv("DG_VIDEO_MOVIE_DIR");
  if (env == nullptr || env[0] == '\0') {
    std::cout << "playback_prepared: skipped (DG_VIDEO_MOVIE_DIR not set)\n";
    return;
  }
  if (!aacDecoderCompiled()) {
    std::cout << "playback_prepared: skipped (DG_VIDEO_ENABLE_AAC=OFF)\n";
    return;
  }
  namespace fs = std::filesystem;
  struct Expected {
    const char* name;
    uint64_t frames;
    uint64_t tailZeros;
    const char* fnv;
  };
  // 52 AUs*1024 - headTrim 2048 = 51200 raw frames -> 800 zero-padded frames
  // of the 52000-frame presentation; movie_01: 111 AUs -> 384; movie_68:
  // 1902 AUs - 2048 = 1945600 raw -> 400. (tailZeroFrames is cumulative over
  // deliveries, so these are the full-drain values.)
  const Expected expected[] = {
      {"movie_00.mp4", 52000, 800, "65f1b509c0659983"},
      {"movie_01.mp4", 112000, 384, "a2d00c698de50b83"},
      {"movie_68.mp4", 1946000, 400, "b0ce52ee0aa98ed8"},
  };
  std::error_code ec;
  const fs::path root(env);
  CHECK_MSG(fs::is_directory(root, ec),
            std::string("not a directory: ") + root.string());
  if (!fs::is_directory(root, ec)) return;
  size_t checked = 0;
  for (const Expected& e : expected) {
    const fs::path path = root / e.name;
    if (!fs::is_regular_file(path, ec)) {
      std::cout << "playback_prepared: missing " << path.string() << "\n";
      ++g_failures;
      ++g_checks;
      continue;
    }
    ++checked;
    MovieAudioPlayback pb;
    Ps4AudioOutClock clock;
    pb.setClock(&clock);
    std::string err;
    CHECK_MSG(pb.prepare(path.string(), &err), std::string(e.name) + ": " + err);
    if (!pb.isPrepared()) continue;
    const auto info = pb.source().info();
    CHECK_MSG(info.editMediaTime == 1024u,
              std::string(e.name) + ": editMediaTime=" +
                  std::to_string(info.editMediaTime));
    CHECK_MSG(info.headTrimFrames == 2048u,
              std::string(e.name) + ": headTrim=" +
                  std::to_string(info.headTrimFrames));
    CHECK_MSG(info.presentedFrames == e.frames,
              std::string(e.name) + ": presentedFrames=" +
                  std::to_string(info.presentedFrames));
    CHECK(pb.durationSeconds() ==
          static_cast<double>(e.frames) / kMovieAudioSampleRate);
    CHECK(pb.presentedFrames() == e.frames);

    // The playback chain must NOT trim again in the feeder (priming 0): the
    // PCM at t=0 already has both outputDelay (1024) and the edit-list
    // media_time (1024) removed by the source.
    CHECK(clock.anchor(0.0));
    clock.setPlaying(true);
    CHECK_MSG(pb.start(0.0, &err), err);
    const uint64_t grains = (e.frames + kGrain - 1) / kGrain;
    uint64_t hash = 1469598103934665603ULL;
    uint64_t content = 0;
    uint64_t zeros = 0;
    int16_t grain[kGrain * kMovieAudioChannels];
    for (uint64_t g = 0; g < grains; ++g) {
      const uint32_t got = pb.feeder().renderGrain(grain, kGrain, &clock);
      hash = fnv1a64(grain, static_cast<size_t>(got) * kMovieAudioChannels *
                                sizeof(int16_t),
                     hash);
      content += got;
      zeros += kGrain - got;
    }
    CHECK_MSG(content == e.frames, std::string(e.name) + ": content=" +
                                      std::to_string(content));
    CHECK_MSG(zeros == (grains * kGrain - e.frames),
              std::string(e.name) + ": pad=" + std::to_string(zeros));
    CHECK_MSG(hex64(hash) == e.fnv,
              std::string(e.name) + ": PCM fnv=" + hex64(hash) +
                  " expected=" + e.fnv);
    CHECK_MSG(pb.atEnd(), std::string(e.name) + ": atEnd false");
    CHECK_MSG(pb.source().tailZeroFrames() == e.tailZeros,
              std::string(e.name) + ": tailZeroFrames=" +
                  std::to_string(pb.source().tailZeroFrames()));
    CHECK_MSG(pb.feeder().stats().primingFramesTrimmed == 0,
              std::string(e.name) + ": feeder trimmed " +
                  std::to_string(
                      pb.feeder().stats().primingFramesTrimmed));
    CHECK(clock.hardwareFrames() == grains * kGrain);
    const auto stats = pb.stats();
    CHECK(stats.grainsRendered == grains);
    CHECK(stats.contentFrames == e.frames);
    CHECK(stats.silenceFrames == grains * kGrain - e.frames);
    CHECK(stats.eofGrains >= 1);
    std::cout << "playback_prepared: " << e.name << " frames=" << content
              << " pad=" << zeros << " fnv=" << hex64(hash)
              << " tailZeroFrames=" << pb.source().tailZeroFrames() << "\n";
  }
  CHECK_MSG(checked == 3, "prepared files checked=" +
                              std::to_string(checked));
}

// ---------------------------------------------------------------------------
// Real shipping originals: full logo drain, movie0 anchors, gating, seeks,
// restart, mixing.
// ---------------------------------------------------------------------------
void testPlaybackOriginals() {
  namespace fs = std::filesystem;
  const char* env = std::getenv("DG_VIDEO_ORIGINAL_DIR");
  if (env == nullptr || env[0] == '\0') {
    std::cout << "playback_originals: skipped (DG_VIDEO_ORIGINAL_DIR not set)\n";
    return;
  }
  if (!aacDecoderCompiled()) {
    std::cout << "playback_originals: skipped (DG_VIDEO_ENABLE_AAC=OFF)\n";
    return;
  }
  std::error_code ec;
  const fs::path root(env);
  CHECK_MSG(fs::is_directory(root, ec),
            std::string("not a directory: ") + root.string());
  if (!fs::is_directory(root, ec)) return;
  const fs::path logo = findMovie(root, "T_PRERENDER_OP_EN.mp4");
  const fs::path movie0 = findMovie(root, "T_EVENT_010_090.mp4");
  const fs::path movie51 = findMovie(root, "T_FAM_RULE_CUTIN.mp4");
  CHECK_MSG(!logo.empty(), "T_PRERENDER_OP_EN.mp4 not found");
  CHECK_MSG(!movie0.empty(), "T_EVENT_010_090.mp4 not found");
  CHECK_MSG(!movie51.empty(), "T_FAM_RULE_CUTIN.mp4 not found");
  if (logo.empty() || movie0.empty() || movie51.empty()) return;

  // --- No-audio movie fails closed ---------------------------------------
  {
    MovieAudioPlayback pb;
    std::string err;
    CHECK(!pb.prepare(movie51.string(), &err));
    CHECK(!pb.isPrepared());
    CHECK(containsText(err, "no audio track"));
    CHECK(pb.path() == movie51.string());
  }

  // --- Logo: full 1,946,000-frame drain through feeder + clock -----------
  {
    MovieAudioPlayback pb;
    Ps4AudioOutClock clock;
    pb.setClock(&clock);
    CHECK(pb.clock() == &clock);
    std::string err;
    CHECK_MSG(pb.prepare(logo.string(), &err), err);
    CHECK(pb.isPrepared());
    CHECK(pb.attached());
    CHECK(pb.path() == logo.string());
    CHECK(pb.durationSeconds() ==
          static_cast<double>(kLogoFrames) / kMovieAudioSampleRate);
    CHECK(pb.presentedFrames() == kLogoFrames);
    CHECK(pb.source().info().presentedFrames == kLogoFrames);
    CHECK(pb.source().info().headTrimFrames == 1024u);
    CHECK(pb.feeder().config().primingTrimFrames == 0u);
    CHECK(!pb.atEnd());
    CHECK_MSG(pb.start(0.0, &err), err);

    // Clock not available yet (device not anchored): renderFloat emits
    // silence and consumes no PCM.
    std::vector<float> fb(kGrain * kMovieAudioChannels, 77.0f);
    pb.renderFloat(fb.data(), kGrain);
    CHECK(allZero(fb));
    CHECK(pb.stats().grainsRendered == 0);
    CHECK(pb.stats().pausedGrains == 0);
    CHECK(pb.source().framesDelivered() == 0);

    CHECK(clock.anchor(0.0));
    CHECK(clock.available());
    CHECK(!clock.playing());
    // Available but paused: feeder pause gate (zeros, no PCM consumed).
    pb.renderFloat(fb.data(), kGrain);
    CHECK(allZero(fb));
    CHECK(pb.stats().pausedGrains == 1);
    CHECK(pb.stats().contentFrames == 0);
    CHECK(pb.source().framesDelivered() == 0);

    clock.setPlaying(true);
    const uint64_t totalGrains = (kLogoFrames + kGrain - 1) / kGrain;
    std::vector<int16_t> pcm;
    pcm.reserve(static_cast<size_t>(kLogoFrames) * kMovieAudioChannels);
    int16_t grain[kGrain * kMovieAudioChannels];
    uint64_t contentTotal = 0;
    uint64_t fullGrains = 0;
    uint64_t partialGrains = 0;
    for (uint64_t g = 0; g < totalGrains; ++g) {
      const uint32_t got = pb.feeder().renderGrain(grain, kGrain, &clock);
      CHECK(got <= kGrain);
      if (got == kGrain) {
        ++fullGrains;
      } else if (got > 0) {
        ++partialGrains;
      }
      pcm.insert(pcm.end(), grain,
                 grain + static_cast<size_t>(got) * kMovieAudioChannels);
      contentTotal += got;
    }
    CHECK_MSG(contentTotal == kLogoFrames,
              "logo content=" + std::to_string(contentTotal));
    CHECK_MSG(fullGrains == totalGrains - 1,
              "logo full grains=" + std::to_string(fullGrains));
    CHECK(partialGrains == 1);
    const std::string hash =
        sha256Pcm16(pcm, static_cast<size_t>(kLogoFrames));
    CHECK_MSG(hash == kLogoPcmSha256,
              "logo PCM sha256 " + hash + " != " + kLogoPcmSha256);
    CHECK(pb.atEnd());
    CHECK(clock.hardwareFrames() == totalGrains * kGrain);
    CHECK_NEAR(clock.mediaTimeSeconds(),
               static_cast<double>(totalGrains * kGrain) / kMovieAudioSampleRate,
               1e-9);
    const auto stats = pb.stats();
    CHECK(stats.grainsRendered == totalGrains);
    CHECK(stats.fullGrains == totalGrains - 1);
    CHECK(stats.partialGrains == 1);
    CHECK(stats.starvedGrains == 0);
    CHECK(stats.pausedGrains == 1);
    CHECK(stats.contentFrames == kLogoFrames);
    // The one paused grain rendered earlier contributes kGrain silence frames
    // (counted in framesRendered/silenceFrames, not in grainsRendered).
    CHECK(stats.silenceFrames == totalGrains * kGrain - kLogoFrames + kGrain);
    CHECK(stats.framesRendered == totalGrains * kGrain + kGrain);
    CHECK(pb.source().decodeErrors() == 0);

    // Past EOF: starved silence grain, clock keeps advancing.
    const uint32_t got = pb.feeder().renderGrain(grain, kGrain, &clock);
    CHECK(got == 0);
    CHECK(pb.stats().starvedGrains == 1);
    CHECK(pb.stats().eofGrains >= 1);
    CHECK(clock.hardwareFrames() == (totalGrains + 1) * kGrain);
    std::cout << "playback_originals: logo frames=" << contentTotal
              << " grains=" << totalGrains << " sha256=" << hash << "\n";
  }

  // --- movie0 reference PCM (independent of the playback object) ---------
  std::vector<int16_t> refPcm;
  {
    std::string refErr;
    CHECK_MSG(loadReferencePcm(movie0, kMovie0Frames, &refPcm, &refErr),
              refErr);
    if (refPcm.size() != kMovie0Frames * kMovieAudioChannels) return;
    const std::string hash = sha256Pcm16(refPcm, kMovie0Frames);
    CHECK_MSG(hash == kMovie0PcmSha256,
              "movie0 PCM sha256 " + hash + " != " + kMovie0PcmSha256);
  }

  // --- movie0 full drain through renderFloat + mixer chunking ------------
  {
    MovieAudioPlayback pb;
    Ps4AudioOutClock clock;
    pb.setClock(&clock);
    std::string err;
    CHECK_MSG(pb.prepare(movie0.string(), &err), err);
    CHECK(pb.durationSeconds() ==
          static_cast<double>(kMovie0Frames) / kMovieAudioSampleRate);
    CHECK(clock.anchor(0.0));
    clock.setPlaying(true);
    CHECK_MSG(pb.start(0.0, &err), err);
    const uint64_t totalGrains = (kMovie0Frames + kGrain - 1) / kGrain;
    std::vector<float> fb(kGrain * kMovieAudioChannels);
    for (uint64_t g = 0; g < totalGrains; ++g) {
      // Render through the float bridge (renderFloat) and require every
      // sample to equal pcm16ToFloat(reference PCM); the final grain is the
      // 144-frame content tail followed by 112 zero-padded frames.
      pb.renderFloat(fb.data(), kGrain);
      const size_t start = static_cast<size_t>(g) * kGrain;
      const size_t frames =
          std::min<size_t>(kGrain, static_cast<size_t>(kMovie0Frames) - start);
      CHECK_MSG(matchesPcm(fb, refPcm, start, frames),
                "movie0 renderFloat grain " + std::to_string(g));
      for (size_t i = frames * kMovieAudioChannels;
           i < static_cast<size_t>(kGrain) * kMovieAudioChannels; ++i) {
        CHECK_MSG(fb[i] == 0.0f,
                  "movie0 renderFloat tail pad grain " + std::to_string(g));
      }
    }
    CHECK(pb.atEnd());
    CHECK(pb.stats().contentFrames == kMovie0Frames);
    CHECK(pb.stats().silenceFrames == totalGrains * kGrain - kMovie0Frames);
    CHECK(pb.stats().partialGrains == 1);
    CHECK(clock.hardwareFrames() == totalGrains * kGrain);
    CHECK(pb.source().decodeErrors() == 0);
  }

  // --- Gating, pause/resume, seek, restart, underrun repayment -----------
  {
    MovieAudioPlayback pb;
    Ps4AudioOutClock clock;
    pb.setClock(&clock);
    std::string err;
    CHECK_MSG(pb.prepare(movie0.string(), &err), err);
    CHECK_MSG(pb.start(0.0, &err), err);
    std::vector<float> fb(kGrain * kMovieAudioChannels, 9.0f);
    // Unavailable clock: silence, no consumption.
    pb.renderFloat(fb.data(), kGrain);
    CHECK(allZero(fb));
    CHECK(pb.stats().grainsRendered == 0);
    CHECK(pb.source().framesDelivered() == 0);

    CHECK(clock.anchor(0.0));
    clock.setPlaying(true);
    CHECK_MSG(pb.start(0.0, &err), err);
    // 10 grains = 2560 frames.
    for (uint32_t g = 0; g < 10; ++g) {
      pb.renderFloat(fb.data(), kGrain);
      CHECK_MSG(matchesPcm(fb, refPcm, g * kGrain, kGrain),
                "start grain " + std::to_string(g));
    }
    CHECK(clock.hardwareFrames() == 2560u);
    CHECK(pb.stats().contentFrames == 2560u);
    CHECK_NEAR(clock.mediaTimeSeconds(), 2560.0 / 48000.0, 1e-9);

    // Paused: zeros, no clock advance, no PCM consumption.
    clock.setPlaying(false);
    const uint64_t hwBeforePause = clock.hardwareFrames();
    for (uint32_t g = 0; g < 4; ++g) {
      pb.renderFloat(fb.data(), kGrain);
      CHECK(allZero(fb));
    }
    CHECK(pb.stats().pausedGrains == 4);
    CHECK(clock.hardwareFrames() == hwBeforePause);
    CHECK(pb.stats().contentFrames == 2560u);
    CHECK(pb.source().framesDelivered() == 2560u);
    CHECK_NEAR(clock.mediaTimeSeconds(), 2560.0 / 48000.0, 1e-9);

    // Resume: cursor continues exactly where it paused.
    clock.setPlaying(true);
    pb.renderFloat(fb.data(), kGrain);
    CHECK_MSG(matchesPcm(fb, refPcm, 2560, kGrain), "resume grain");
    CHECK(clock.hardwareFrames() == 2816u);
    CHECK(pb.stats().contentFrames == 2816u);

    // Seeks at arbitrary (non access-unit aligned) positions: the decoded
    // PCM equals the continuous decode slice for the whole rendered window.
    const double seekTimes[] = {
        0.25,
        0.5 + 7.0 / 48000.0,
        1.0 / 48.0 + 0.0007,
        0.75,
        0.02083,
    };
    uint64_t expectedSeeks = 0;
    for (double t : seekTimes) {
      ++expectedSeeks;
      clock.onSeek(t);
      CHECK_NEAR(clock.mediaTimeSeconds(), t, 1e-12);
      CHECK_MSG(pb.seek(t, &err),
                "seekTo(" + std::to_string(t) + "): " + err);
      pb.clearRepayment();
      const size_t startFrame = static_cast<size_t>(std::floor(t * 48000.0 + 0.5));
      const uint32_t grains = 15;
      for (uint32_t g = 0; g < grains; ++g) {
        pb.renderFloat(fb.data(), kGrain);
        const size_t off = startFrame + static_cast<size_t>(g) * kGrain;
        CHECK_MSG(matchesPcm(fb, refPcm, off, kGrain),
                  "seek(" + std::to_string(t) + ") grain " +
                      std::to_string(g) + " off=" + std::to_string(off));
      }
      CHECK_NEAR(clock.mediaTimeSeconds(),
                 t + static_cast<double>(grains * kGrain) / 48000.0, 1e-9);
      CHECK(pb.source().seeks() >= expectedSeeks);
      CHECK(pb.stats().seeks == expectedSeeks);
      CHECK(clock.stats().seeks == expectedSeeks);
    }

    // Seek near the tail: decoded frames then zero padding, clock keeps
    // counting device frames, and a subsequent underrun repayment drops 16
    // decoded frames from the next grain while content remains.
    const double tailSeek =
        static_cast<double>(kMovie0Frames - 2048) / 48000.0;
    clock.onSeek(tailSeek);
    CHECK_MSG(pb.seek(tailSeek, &err), err);
    pb.clearRepayment();
    const uint64_t silenceBeforeTail = pb.stats().silenceFrames;
    // 2048 frames remain: 8 full grains, so no partial/underrun yet.
    for (uint32_t g = 0; g < 8; ++g) {
      pb.renderFloat(fb.data(), kGrain);
      CHECK_MSG(matchesPcm(fb, refPcm,
                           static_cast<size_t>(kMovie0Frames - 2048) +
                               static_cast<size_t>(g) * kGrain,
                           kGrain),
                "tail seek grain " + std::to_string(g));
    }
    CHECK(pb.atEnd());
    CHECK(pb.stats().silenceFrames == silenceBeforeTail);

    // Restart (loop/replay): cursor returns to frame 0; clock stays as
    // repositioned by the caller (base 0 here).
    clock.onSeek(0.0);
    CHECK_MSG(pb.start(0.0, &err), err);
    pb.renderFloat(fb.data(), kGrain);
    CHECK_MSG(matchesPcm(fb, refPcm, 0, kGrain), "restart grain");
    CHECK(pb.stats().restarts >= 2);
    CHECK(!pb.atEnd());
  }

  // --- Underrun repayment with real PCM ----------------------------------
  {
    MovieAudioPlayback pb;
    Ps4AudioOutClock clock;
    pb.setClock(&clock);
    std::string err;
    CHECK_MSG(pb.prepare(movie0.string(), &err), err);
    CHECK(clock.anchor(0.0));
    clock.setPlaying(true);
    CHECK_MSG(pb.start(0.0, &err), err);
    // Starve the last grain on purpose: at 128 frames before the end one
    // 256-frame grain delivers 128 frames of content + 128 frames of padding,
    // which creates 128 frames of device debt on the clock.
    const double nearEnd =
        static_cast<double>(kMovie0Frames - 128) / 48000.0;
    clock.onSeek(nearEnd);
    CHECK_MSG(pb.seek(nearEnd, &err), err);
    pb.clearRepayment();
    std::vector<float> fb(kGrain * kMovieAudioChannels);
    pb.renderFloat(fb.data(), kGrain);
    CHECK(pb.stats().contentFrames == 128u);
    CHECK(pb.stats().silenceFrames == 128u);
    CHECK(clock.debtFrames() == 128u);
    CHECK(clock.stats().repaidFrames == 0u);
    CHECK(pb.stats().pendingRepayFrames == 0u);
    // Reposition the PCM to 0.5 s WITHOUT resetting the clock (no onSeek):
    // the next full-content grain reports 16 frames of repayment to the
    // feeder, which drops them from the following grain.
    CHECK_MSG(pb.seek(0.5, &err), err);
    pb.renderFloat(fb.data(), kGrain);
    CHECK_MSG(matchesPcm(fb, refPcm, 24000, kGrain),
              "grain after debt creation");
    CHECK(clock.stats().repaidFrames == 16u);
    CHECK(clock.debtFrames() == 112u);
    CHECK(pb.stats().pendingRepayFrames == 16u);
    pb.renderFloat(fb.data(), kGrain);
    CHECK(pb.stats().repayFramesDropped == 16u);
    CHECK(pb.stats().pendingRepayFrames == 16u);
    CHECK_MSG(matchesPcm(fb, refPcm, 24000 + kGrain + 16, kGrain),
              "repayment grain should skip 16 frames after frame 24256");
  }

  // --- mixMovieAudio: mixer buffer + decoded movie, clamped ---------------
  {
    MovieAudioPlayback pb;
    Ps4AudioOutClock clock;
    pb.setClock(&clock);
    std::string err;
    CHECK_MSG(pb.prepare(movie0.string(), &err), err);
    // Null / unprepared movie leaves the buffer untouched.
    std::vector<float> base(300 * kMovieAudioChannels);
    for (size_t i = 0; i < 300; ++i) {
      base[i * 2 + 0] = 0.4f * std::sin(static_cast<float>(i) * 0.01f);
      base[i * 2 + 1] = 0.4f * std::cos(static_cast<float>(i) * 0.017f);
    }
    base[0] = 2.0f;    // out of range mixer sample -> clamp to 1
    base[2] = -2.0f;   // -> clamp to -1
    base[598] = 1.5f;
    base[599] = -1.5f;
    std::vector<float> buf = base;
    mixMovieAudio(nullptr, buf.data(), 300);
    CHECK(buf == base);
    MovieAudioPlayback unprepared;
    mixMovieAudio(&unprepared, buf.data(), 300);
    CHECK(buf == base);

    CHECK(clock.anchor(0.0));
    clock.setPlaying(true);
    CHECK_MSG(pb.start(0.0, &err), err);
    buf = base;
    mixMovieAudio(&pb, buf.data(), 300);  // 256 + 44 chunking
    for (size_t i = 0; i < 300 * kMovieAudioChannels; ++i) {
      float expected = base[i] + refPcm16ToFloat(refPcm[i]);
      if (expected > 1.0f) expected = 1.0f;
      if (expected < -1.0f) expected = -1.0f;
      CHECK_MSG(buf[i] == expected,
                "mix sample " + std::to_string(i) + " got " +
                    std::to_string(buf[i]) + " expected " +
                    std::to_string(expected));
    }
    CHECK(buf[0] == 1.0f && buf[2] == -1.0f);
    CHECK(clock.hardwareFrames() == 300u);
    CHECK(pb.stats().contentFrames == 300u);

    // Paused clock: movie contributes silence, mixer buffer stays as-is
    // (clamped already inside range).
    clock.setPlaying(false);
    std::vector<float> base2 = base;
    for (float& v : base2) {
      if (v > 1.0f) v = 1.0f;
      if (v < -1.0f) v = -1.0f;
    }
    buf = base2;
    mixMovieAudio(&pb, buf.data(), 300);
    CHECK(buf == base2);
    CHECK(pb.stats().pausedGrains == 2);  // 256 + 44 paused grains
  }
}

// ---------------------------------------------------------------------------
// VideoService integration (real movie0 AAC payload, synthetic 8x8 video
// source so the test exercises the service lifecycle without a video codec).
// ---------------------------------------------------------------------------
class SyntheticVideoSource final : public dg::video::VideoSource {
 public:
  SyntheticVideoSource(uint32_t frameCount, double fps)
      : info_{} {
    info_.width = 8;
    info_.height = 8;
    info_.fps = fps;
    info_.frameCount = frameCount;
    info_.format = dg::video::PixelFormat::Rgba8;
  }

  bool open(const std::string& uri, std::string* error) override {
    if (uri.empty()) {
      if (error != nullptr) *error = "synthetic video: empty uri";
      return false;
    }
    lastUri = uri;
    open_ = true;
    return true;
  }
  void close() override { open_ = false; }
  bool isOpen() const override { return open_; }
  const dg::video::VideoInfo& info() const override { return info_; }
  bool readFrame(uint32_t frameIndex, std::vector<uint8_t>& out,
                 std::string* error) override {
    if (!open_ || frameIndex >= info_.frameCount) {
      if (error != nullptr) *error = "synthetic video: frame out of range";
      return false;
    }
    out = makeUniformFrame(info_.width, info_.height, frameIndex);
    return true;
  }
  const char* backendName() const noexcept override {
    return "test-synthetic-video";
  }

  std::string lastUri;

 private:
  dg::video::VideoInfo info_;
  bool open_ = false;
};

struct ServiceFixture {
  TempDir dir;
  std::string app0Root;
  MovieCatalog catalog;
  MemoryFrameUploader mem;

  ServiceFixture() : dir("movie_audio_service") {
    app0Root = (dir.path() / "app0").string();
  }

  bool buildCatalog() {
    CompactMovieSpec movie0Spec;
    movie0Spec.filename = "T_EVENT_010_090.mp4";
    movie0Spec.category = "Event";
    movie0Spec.action = "copy";
    movie0Spec.hasAudio = true;

    CompactMovieSpec noAudioSpec;
    noAudioSpec.filename = "T_FAM_RULE_CUTIN.mp4";
    noAudioSpec.category = "Fam";
    noAudioSpec.action = "copy";
    noAudioSpec.hasAudio = false;
    noAudioSpec.outputHasCtts = false;

    CompactMovieSpec badAudioSpec;
    badAudioSpec.filename = "T_EVENT_BAD_AUDIO.mp4";
    badAudioSpec.category = "Event";
    badAudioSpec.action = "copy";
    badAudioSpec.hasAudio = true;

    return buildCompactCatalog({movie0Spec, noAudioSpec, badAudioSpec},
                               &catalog, nullptr);
  }

  std::string moviePath(int index) const {
    return (dir.path() / "app0" / "movies" /
            ("movie_0" + std::to_string(index) + ".mp4"))
        .string();
  }

  VideoServiceConfig makeConfig(uint32_t fakeFrames) {
    VideoServiceConfig cfg;
    cfg.paths.app0Root = app0Root;
    cfg.paths.app0Mount = "/app0";
    cfg.backend = VideoBackendKind::Custom;
    cfg.audioSync = AudioSyncMode::Ps4AudioOutClock;
    cfg.uploader = &mem;
    cfg.movieAudioEnabled = true;
    cfg.sourceFactory =
        [fakeFrames](const PreparedMovieInfo&, const ResolvedMoviePath&,
                     std::string*) -> std::unique_ptr<dg::video::VideoSource> {
      return std::make_unique<SyntheticVideoSource>(fakeFrames, 10.0);
    };
    return cfg;
  }
};

void testServiceMovieAudioIntegration() {
  namespace fs = std::filesystem;
  const char* env = std::getenv("DG_VIDEO_ORIGINAL_DIR");
  if (env == nullptr || env[0] == '\0') {
    std::cout << "service_movie_audio: skipped (DG_VIDEO_ORIGINAL_DIR not set)\n";
    return;
  }
  if (!aacDecoderCompiled()) {
    std::cout << "service_movie_audio: skipped (DG_VIDEO_ENABLE_AAC=OFF)\n";
    return;
  }
  std::error_code ec;
  const fs::path root(env);
  CHECK_MSG(fs::is_directory(root, ec),
            std::string("not a directory: ") + root.string());
  if (!fs::is_directory(root, ec)) return;
  const fs::path movie0File = findMovie(root, "T_EVENT_010_090.mp4");
  CHECK_MSG(!movie0File.empty(), "T_EVENT_010_090.mp4 not found");
  if (movie0File.empty()) return;

  ServiceFixture fx;
  CHECK_MSG(fx.buildCatalog(), "buildCompactCatalog failed");

  std::vector<int16_t> refPcm;
  {
    std::string refErr;
    CHECK_MSG(loadReferencePcm(movie0File, kMovie0Frames, &refPcm, &refErr),
              refErr);
    if (refPcm.size() != kMovie0Frames * kMovieAudioChannels) return;
  }

  // Copy the real original movie0 MP4 into the fixture payload path (the
  // synthetic video source ignores it; the movie audio path decodes it).
  const fs::path moviesDir = fx.dir.path() / "app0" / "movies";
  fs::create_directories(moviesDir, ec);
  CHECK_MSG(fs::copy_file(movie0File, fx.moviePath(0),
                          fs::copy_options::overwrite_existing, ec),
            "copy movie_00.mp4 failed: " + ec.message());
  // movie_00 slot is the real movie0; the bad-audio entry is movie_02.
  writeFile(fx.moviePath(2), "not an mp4 payload");

  std::vector<float> fb(kGrain * kMovieAudioChannels, 55.0f);
  auto renderOne = [&](VideoService& svc) {
    std::fill(fb.begin(), fb.end(), 55.0f);
    svc.movieAudio().renderFloat(fb.data(), kGrain);
  };

  // --- e1: full lifecycle with movie0 (fake video 2.0 s > 1.0833 s audio) -
  {
    VideoServiceConfig cfg = fx.makeConfig(20);
    VideoService svc(cfg);
    svc.setCatalog(fx.catalog);
    std::string err;
    CHECK_MSG(svc.preload("T_EVENT_010_090.mp4", &err), err);
    CHECK(svc.state() == VideoServiceState::Ready);
    CHECK(svc.movieAudio().isPrepared());
    CHECK(svc.movieAudio().path() ==
          fs::path(fx.moviePath(0)).lexically_normal().generic_string());
    CHECK(svc.movieAudio().durationSeconds() ==
          static_cast<double>(kMovie0Frames) / 48000.0);
    CHECK(svc.movieAudio().presentedFrames() == kMovie0Frames);
    CHECK_NEAR(svc.durationSeconds(), 2.0, 1e-9);
    CHECK_NEAR(svc.positionSeconds(), 0.0, 1e-9);
    CHECK(fx.mem.uploadCount == 1);
    auto& clock = svc.ps4AudioClock();
    CHECK(clock.available());
    CHECK(clock.isAnchored());
    CHECK(!clock.playing());
    CHECK_NEAR(clock.mediaTimeSeconds(), 0.0, 1e-12);

    // Audio rendered while Ready (clock paused): zeros, nothing consumed.
    renderOne(svc);
    CHECK(allZero(fb));
    CHECK(svc.movieAudio().stats().pausedGrains == 1);
    CHECK(clock.hardwareFrames() == 0);
    CHECK(svc.movieAudio().source().framesDelivered() == 0);

    // Play from Ready: source starts at frame 0, clock runs.
    CHECK(svc.play(0.0));
    CHECK(svc.state() == VideoServiceState::Playing);
    CHECK(clock.playing());
    for (uint32_t g = 0; g < 8; ++g) {
      renderOne(svc);
      CHECK_MSG(matchesPcm(fb, refPcm, g * kGrain, kGrain),
                "e1 play grain " + std::to_string(g));
    }
    CHECK(clock.hardwareFrames() == 2048u);
    CHECK_NEAR(clock.mediaTimeSeconds(), 2048.0 / 48000.0, 1e-9);
    CHECK(svc.movieAudio().stats().restarts == 1);

    // Video update follows the audio clock: 0.2507 s -> frame 2 @ 10 fps.
    for (uint32_t g = 0; g < 39; ++g) {
      renderOne(svc);
      CHECK_MSG(matchesPcm(fb, refPcm, (8 + g) * kGrain, kGrain),
                "e1 pre-update grain " + std::to_string(g));
    }
    CHECK(clock.hardwareFrames() == 12032u);
    VideoServiceUpdateResult r = svc.update(0.001);
    CHECK(r.active);
    CHECK(r.framePresented);
    CHECK(r.frameIndex == 2);
    CHECK(r.player.clockSource == dg::video::ClockSource::Audio);
    CHECK_NEAR(r.positionSeconds, 12032.0 / 48000.0, 1e-6);

    // Pause: clock stops, output silence, no PCM consumed.
    CHECK(svc.pause());
    CHECK(svc.state() == VideoServiceState::Paused);
    CHECK(!clock.playing());
    const auto statsBeforePause = svc.movieAudio().stats();
    for (uint32_t g = 0; g < 3; ++g) {
      renderOne(svc);
      CHECK(allZero(fb));
    }
    const auto statsAfterPause = svc.movieAudio().stats();
    CHECK(statsAfterPause.pausedGrains == statsBeforePause.pausedGrains + 3);
    CHECK(statsAfterPause.contentFrames == statsBeforePause.contentFrames);
    CHECK(clock.hardwareFrames() == 12032u);
    CHECK(svc.movieAudio().source().framesDelivered() == 12032u);

    // Resume from Paused: no restart, cursor continues at 12032.
    CHECK(svc.play(0.0));
    CHECK(svc.state() == VideoServiceState::Playing);
    CHECK(clock.playing());
    CHECK(svc.movieAudio().stats().restarts == 1);
    for (uint32_t g = 0; g < 2; ++g) {
      renderOne(svc);
      CHECK_MSG(matchesPcm(fb, refPcm, 12032 + g * kGrain, kGrain),
                "e1 resume grain " + std::to_string(g));
    }
    CHECK(clock.hardwareFrames() == 12544u);

    // Seek while Playing: reposition PCM at 0.5 s, clock onSeek(0.5).
    // (player_.open() at preload already issued one clock onSeek(0).)
    const auto seeksBefore = svc.movieAudio().stats().seeks;
    const uint64_t clockSeeksBefore = clock.stats().seeks;
    CHECK(clockSeeksBefore == 1);
    CHECK(svc.seek(0.5));
    CHECK(clock.stats().seeks == clockSeeksBefore + 1);
    CHECK(svc.movieAudio().stats().seeks == seeksBefore + 1);
    CHECK_NEAR(clock.mediaTimeSeconds(), 0.5, 1e-12);
    CHECK(clock.hardwareFrames() == 0);
    CHECK(svc.state() == VideoServiceState::Playing);
    for (uint32_t g = 0; g < 5; ++g) {
      renderOne(svc);
      CHECK_MSG(matchesPcm(fb, refPcm, 24000 + g * kGrain, kGrain),
                "e1 seek(0.5) grain " + std::to_string(g));
    }
    CHECK(clock.hardwareFrames() == 1280u);
    CHECK_NEAR(clock.mediaTimeSeconds(), 0.5 + 1280.0 / 48000.0, 1e-9);
    r = svc.update(0.001);
    CHECK(r.frameIndex == 5);
    CHECK(r.player.clockSource == dg::video::ClockSource::Audio);

    // Seek while Paused: silence while paused, cursor lands at 0.25 s.
    CHECK(svc.pause());
    CHECK(svc.seek(0.25));
    CHECK(clock.hardwareFrames() == 0);
    CHECK_NEAR(clock.mediaTimeSeconds(), 0.25, 1e-12);
    const uint64_t pausedBefore = svc.movieAudio().stats().pausedGrains;
    for (uint32_t g = 0; g < 2; ++g) {
      renderOne(svc);
      CHECK(allZero(fb));
    }
    CHECK(svc.movieAudio().stats().pausedGrains == pausedBefore + 2);
    CHECK(clock.hardwareFrames() == 0);
    CHECK(svc.movieAudio().source().timelinePositionFrames() == 12000u);
    CHECK(svc.play(0.0));
    CHECK(clock.playing());
    for (uint32_t g = 0; g < 2; ++g) {
      renderOne(svc);
      CHECK_MSG(matchesPcm(fb, refPcm, 12000 + g * kGrain, kGrain),
                "e1 paused-seek resume grain " + std::to_string(g));
    }
    CHECK(clock.hardwareFrames() == 512u);

    // Advance the audio clock past the video duration (2.0 s): audio source
    // hits EOF at 1.0833 s and is padded with silence; the video ends at
    // 2.0 s and pauses the clock.
    const uint64_t targetHw = 84000;  // (2.0 - 0.25) * 48000
    const uint64_t contentBeforeEof = svc.movieAudio().stats().contentFrames;
    CHECK(contentBeforeEof == 14336u);
    uint64_t eofGrainsSeen = 0;
    while (clock.hardwareFrames() < targetHw) {
      renderOne(svc);
      if (svc.movieAudio().feeder().atEnd()) ++eofGrainsSeen;
    }
    CHECK(clock.hardwareFrames() == 84224u);
    CHECK(svc.state() == VideoServiceState::Playing);
    CHECK(svc.movieAudio().feeder().atEnd());
    CHECK(eofGrainsSeen >= 1);
    CHECK(svc.movieAudio().stats().eofGrains >= 1);
    // Source had 39,488 frames left at cursor 12,512 (52,000 - 12,512); the
    // remaining grains were starved (zero-filled) while the clock advanced.
    CHECK(svc.movieAudio().stats().contentFrames ==
          contentBeforeEof + (kMovie0Frames - 12512u));
    CHECK(svc.movieAudio().source().timelinePositionFrames() == kMovie0Frames);
    CHECK(svc.movieAudio().stats().starvedGrains >= 1);
    CHECK_NEAR(clock.mediaTimeSeconds(), 2.0046667, 1e-4);
    r = svc.update(0.001);
    CHECK(r.ended);
    CHECK(svc.state() == VideoServiceState::Ended);
    CHECK(!clock.playing());
    CHECK(svc.movieAudio().feeder().atEnd());
    const auto endStats = svc.movieAudio().stats();
    const uint64_t hwAtEnd = clock.hardwareFrames();
    for (uint32_t g = 0; g < 2; ++g) {
      renderOne(svc);
      CHECK(allZero(fb));
    }
    CHECK(svc.movieAudio().stats().pausedGrains == endStats.pausedGrains + 2);
    CHECK(svc.movieAudio().stats().contentFrames == endStats.contentFrames);
    CHECK(clock.hardwareFrames() == hwAtEnd);

    // Replay from Ended restarts the source at frame 0 and the clock at 0.
    CHECK(svc.play(0.0));
    CHECK(svc.state() == VideoServiceState::Playing);
    CHECK(clock.playing());
    CHECK(clock.hardwareFrames() == 0);
    CHECK_NEAR(clock.mediaTimeSeconds(), 0.0, 1e-12);
    CHECK(svc.movieAudio().stats().restarts >= 2);
    for (uint32_t g = 0; g < 3; ++g) {
      renderOne(svc);
      CHECK_MSG(matchesPcm(fb, refPcm, g * kGrain, kGrain),
                "e1 replay grain " + std::to_string(g));
    }
    CHECK(clock.hardwareFrames() == 768u);

    // Stop: detaches/closes the PCM source and marks the clock unavailable.
    const int closedBefore = fx.mem.closedCount;
    CHECK(svc.stop());
    CHECK(svc.state() == VideoServiceState::Idle);
    CHECK(!svc.movieAudio().isPrepared());
    CHECK(!clock.available());
    CHECK(!clock.playing());
    CHECK(fx.mem.closedCount == closedBefore + 1);
    renderOne(svc);
    CHECK(allZero(fb));
  }

  // --- e2: loop wrap restarts movie audio at the loop head ----------------
  {
    VideoServiceConfig cfg = fx.makeConfig(10);  // fake video 1.0 s
    VideoService svc(cfg);
    svc.setCatalog(fx.catalog);
    std::string err;
    CHECK_MSG(svc.preload("T_EVENT_010_090.mp4", &err), err);
    auto& clock = svc.ps4AudioClock();
    CHECK(svc.setLooping(true));
    CHECK(svc.play(0.0));
    CHECK(svc.state() == VideoServiceState::Playing);
    CHECK(svc.movieAudio().stats().restarts == 1);
    const uint32_t preLoopGrains = 188;  // 48128 frames = 1.00267 s
    for (uint32_t g = 0; g < preLoopGrains; ++g) {
      renderOne(svc);
      CHECK_MSG(matchesPcm(fb, refPcm, g * kGrain, kGrain),
                "e2 pre-loop grain " + std::to_string(g));
    }
    CHECK(clock.hardwareFrames() == 48128u);
    VideoServiceUpdateResult r = svc.update(0.001);
    CHECK(!r.ended);
    CHECK(r.player.loopsCrossed >= 1);
    CHECK(r.state == VideoServiceState::Playing);
    CHECK(svc.state() == VideoServiceState::Playing);
    CHECK(svc.movieAudio().stats().restarts == 2);
    CHECK(clock.hardwareFrames() == 48128u);  // clock timeline is monotonic
    CHECK_NEAR(clock.mediaTimeSeconds(), 48128.0 / 48000.0, 1e-9);

    // Next grain comes from the loop head (frame 0), not the source tail.
    renderOne(svc);
    CHECK_MSG(matchesPcm(fb, refPcm, 0, kGrain), "e2 post-loop grain");
    CHECK(clock.hardwareFrames() == 48384u);
    CHECK_NEAR(clock.mediaTimeSeconds(), 48384.0 / 48000.0, 1e-9);
    r = svc.update(0.001);
    CHECK(r.frameIndex == 0);
    CHECK(r.state == VideoServiceState::Playing);
    CHECK(svc.stop());
    CHECK(!svc.movieAudio().isPrepared());
  }

  // --- e3: video ends before the audio track does; clock pauses -----------
  {
    VideoServiceConfig cfg = fx.makeConfig(10);  // fake video 1.0 s
    VideoService svc(cfg);
    svc.setCatalog(fx.catalog);
    std::string err;
    CHECK_MSG(svc.preload("T_EVENT_010_090.mp4", &err), err);
    auto& clock = svc.ps4AudioClock();
    CHECK(svc.play(0.0));
    for (uint32_t g = 0; g < 188; ++g) {
      renderOne(svc);
      CHECK_MSG(matchesPcm(fb, refPcm, g * kGrain, kGrain),
                "e3 grain " + std::to_string(g));
    }
    const auto before = svc.movieAudio().stats();
    CHECK(before.contentFrames == 48128u);
    VideoServiceUpdateResult r = svc.update(0.001);
    CHECK(r.ended);
    CHECK(svc.state() == VideoServiceState::Ended);
    CHECK(!clock.playing());
    CHECK(!svc.movieAudio().feeder().atEnd());
    CHECK(clock.hardwareFrames() == 48128u);
    for (uint32_t g = 0; g < 3; ++g) {
      renderOne(svc);
      CHECK(allZero(fb));
    }
    CHECK(svc.movieAudio().stats().contentFrames == 48128u);
    CHECK(clock.hardwareFrames() == 48128u);
    CHECK(svc.movieAudio().stats().pausedGrains == before.pausedGrains + 3);
    CHECK(svc.stop());
  }

  // --- e4: no-audio movie (movie51) runs without movie audio, fail-closed
  //     would have failed preload; here the manifest marks hasAudio=false.
  {
    VideoServiceConfig cfg = fx.makeConfig(10);
    VideoService svc(cfg);
    svc.setCatalog(fx.catalog);
    std::string err;
    CHECK_MSG(svc.preload("T_FAM_RULE_CUTIN.mp4", &err), err);
    CHECK(svc.state() == VideoServiceState::Ready);
    CHECK(!svc.movieAudio().isPrepared());
    CHECK(svc.movieAudio().path().empty());
    auto& clock = svc.ps4AudioClock();
    CHECK(!clock.available());
    CHECK(containsText(clock.unavailableReason(), "no audio track"));
    CHECK(svc.play(0.0));
    CHECK(svc.state() == VideoServiceState::Playing);
    CHECK(!clock.playing());
    renderOne(svc);
    CHECK(allZero(fb));
    // Audio unavailable -> VideoPlayer falls back to the wall clock.
    VideoServiceUpdateResult r = svc.update(0.5);
    CHECK(r.framePresented);
    CHECK(r.frameIndex == 5);
    CHECK(r.player.clockSource == dg::video::ClockSource::Wall);
    CHECK(svc.stop());
  }

  // --- e5: fail-closed configuration / payload errors ---------------------
  {
    // movieAudioEnabled requires AudioSyncMode::Ps4AudioOutClock.
    VideoServiceConfig cfg = fx.makeConfig(10);
    cfg.audioSync = AudioSyncMode::None;
    VideoService svc(cfg);
    svc.setCatalog(fx.catalog);
    std::string err;
    CHECK(!svc.preload("T_EVENT_010_090.mp4", &err));
    CHECK(svc.state() == VideoServiceState::Error);
    CHECK(containsText(err, "movieAudioEnabled requires "
                            "AudioSyncMode::Ps4AudioOutClock"));
    CHECK(!svc.movieAudio().isPrepared());
    // Audio prepare failure (garbage payload at movie_02) fails preload.
    VideoServiceConfig cfg2 = fx.makeConfig(10);
    VideoService svc2(cfg2);
    svc2.setCatalog(fx.catalog);
    const int closedBefore = fx.mem.closedCount;
    err.clear();
    CHECK(!svc2.preload("T_EVENT_BAD_AUDIO.mp4", &err));
    CHECK(svc2.state() == VideoServiceState::Error);
    CHECK(containsText(err, "video preload failed"));
    CHECK(containsText(err, "movie audio"));
    CHECK(!svc2.movieAudio().isPrepared());
    CHECK(fx.mem.closedCount == closedBefore + 1);
    // Missing payload for a declared audio track also fails closed.
    fs::remove(fx.moviePath(1), ec);
    VideoServiceConfig cfg3 = fx.makeConfig(10);
    cfg3.movieAudioEnabled = false;  // disable to prove missing file is the
                                     // audio open, not the video source
    VideoService svc3(cfg3);
    svc3.setCatalog(fx.catalog);
    // Missing file: the synthetic video source still opens (ignores uri), so
    // with movie audio disabled preload works; with it enabled the missing
    // AAC payload must fail preload.
    err.clear();
    CHECK_MSG(svc3.preload("T_EVENT_010_090.mp4", &err), err);
    CHECK(!svc3.movieAudio().isPrepared());
    CHECK(svc3.stop());
    VideoServiceConfig cfg4 = fx.makeConfig(10);
    VideoService svc4(cfg4);
    svc4.setCatalog(fx.catalog);
    err.clear();
    CHECK(!svc4.preload("T_EVENT_BAD_AUDIO.mp4", &err));
    CHECK(containsText(err, "movie audio"));
  }
}

// ---------------------------------------------------------------------------
// fix05 agent-14: seek vs audio-callback atomicity
//
// VideoService::seek must reposition the PCM source and reset the shared
// Ps4AudioOutClock epoch atomically with respect to the audio callback.
// Before the fix, MovieAudioPlayback::seek() released the feeder lock after
// source->seekTo() and VideoPlayer::seek() called clock.onSeek() later, so an
// audio grain rendered in between consumed 256 frames of NEW-position PCM and
// submitted them to the OLD clock epoch; onSeek then zeroed hardwareFrames,
// leaving the audio content cursor ahead of the device timeline. After each
// seek the invariant is (target 12800 frames and <= 64*256 frames consumed per
// trial stays well below movie0's 52000-frame presentation, so every grain is
// full content):
//   source.timelinePositionFrames() == targetFrame + clock.hardwareFrames()
// ---------------------------------------------------------------------------
void testSeekAudioThreadAtomicity() {
  const char* env = std::getenv("DG_VIDEO_ORIGINAL_DIR");
  if (env == nullptr || env[0] == '\0') {
    std::cout << "seek_audio_thread: skipped (DG_VIDEO_ORIGINAL_DIR not set)\n";
    return;
  }
  if (!aacDecoderCompiled()) {
    std::cout << "seek_audio_thread: skipped (DG_VIDEO_ENABLE_AAC=OFF)\n";
    return;
  }
  namespace fs = std::filesystem;
  std::error_code ec;
  const fs::path root(env);
  const fs::path movie0File = findMovie(root, "T_EVENT_010_090.mp4");
  CHECK_MSG(!movie0File.empty(), "T_EVENT_010_090.mp4 not found");
  if (movie0File.empty()) return;

  ServiceFixture fx;
  CHECK_MSG(fx.buildCatalog(), "buildCompactCatalog failed");
  const fs::path moviesDir = fx.dir.path() / "app0" / "movies";
  fs::create_directories(moviesDir, ec);
  fs::copy_file(movie0File, fx.moviePath(0),
                fs::copy_options::overwrite_existing, ec);
  CHECK_MSG(!ec, "copy movie0 failed: " + ec.message());
  if (ec) return;

  VideoServiceConfig cfg = fx.makeConfig(20);  // fake video 2.0 s
  VideoService svc(cfg);
  svc.setCatalog(fx.catalog);
  std::string err;
  CHECK_MSG(svc.preload("T_EVENT_010_090.mp4", &err), err);
  CHECK_MSG(svc.play(0.0), svc.lastError());
  auto& clock = svc.ps4AudioClock();
  CHECK(clock.available());
  CHECK(clock.playing());

  constexpr uint64_t targetFrame = 12800;  // 0.266666... s, 50 * 256
  const double target = static_cast<double>(targetFrame) / 48000.0;
  constexpr int kTrials = 24;
  constexpr uint64_t kGrainsPerTrial = 64;
  const uint64_t baseMovieSeeks = svc.movieAudio().stats().seeks;
  const uint64_t baseClockSeeks = clock.stats().seeks;
  const uint64_t baseSourceSeeks = svc.movieAudio().source().seeks();
  const uint64_t basePartial = svc.movieAudio().stats().partialGrains;
  const uint64_t baseStarved = svc.movieAudio().stats().starvedGrains;
  const uint64_t baseRepay = svc.movieAudio().stats().repayFramesDropped;

  for (int t = 0; t < kTrials; ++t) {
    std::atomic<bool> ready{false};
    std::atomic<uint64_t> grains{0};
    std::thread audio([&]() {
      std::vector<float> buf(kGrain * kMovieAudioChannels);
      ready.store(true, std::memory_order_release);
      // Bounded hammer: keeps the audio thread contending on the feeder lock
      // while seek() runs, then stops so the cursor/hw invariant can be read
      // after join() without racing the audio thread.
      while (grains.load(std::memory_order_relaxed) < kGrainsPerTrial) {
        svc.movieAudio().renderFloat(buf.data(), kGrain);
        grains.fetch_add(1, std::memory_order_relaxed);
      }
    });
    while (!ready.load(std::memory_order_acquire)) std::this_thread::yield();
    while (grains.load(std::memory_order_relaxed) < 1) std::this_thread::yield();
    const bool ok = svc.seek(target);
    audio.join();
    CHECK_MSG(ok, svc.lastError());
    if (!ok) break;
    const uint64_t srcPos = svc.movieAudio().source().timelinePositionFrames();
    const uint64_t hw = clock.hardwareFrames();
    CHECK_MSG(srcPos == targetFrame + hw,
              "trial " + std::to_string(t) + " srcPos=" +
                  std::to_string(srcPos) + " target+hw=" +
                  std::to_string(targetFrame + hw) + " clockHw=" +
                  std::to_string(hw));
    CHECK_NEAR(clock.mediaTimeSeconds(),
               target + static_cast<double>(hw) / 48000.0, 1e-9);
  }
  const auto st = svc.movieAudio().stats();
  CHECK(st.seeks == baseMovieSeeks + kTrials);
  CHECK(clock.stats().seeks == baseClockSeeks + kTrials);
  CHECK(svc.movieAudio().source().seeks() == baseSourceSeeks + kTrials);
  CHECK(st.partialGrains == basePartial);
  CHECK(st.starvedGrains == baseStarved);
  CHECK(st.repayFramesDropped == baseRepay);
  CHECK(st.pendingRepayFrames == 0);
  CHECK(svc.stop());
}

// ---------------------------------------------------------------------------
// fix05 agent-14: loop-wrap debt clear atomicity (a12 follow-up)
//
// a12's loop-wrap fix restarted the PCM source at the loop-local position and
// then cleared previous-lap underrun debt (clock.clearDebt) + pending feeder
// repayment (feeder.clearRepayment) as three separate steps. If an audio
// callback grain rendered in between, submitGrain() returned repay=16 from the
// old lap's debt and the next grain dropped 16 frames of new-lap PCM. The
// atomic feeder.restartAndClearClockDebt() repositions the source and clears
// the debt in one critical section: a callback grain blocked on the feeder
// lock during the restart must observe debt 0 and deliver contiguous new-lap
// PCM with zero repayments/drops.
// ---------------------------------------------------------------------------
class RampPcmSource final : public dg::video::MovieAudioPcmSource {
 public:
  explicit RampPcmSource(uint64_t frames) : frames_(frames) {}

  bool seekTo(double mediaSeconds, std::string* error) override {
    if (!std::isfinite(mediaSeconds) || mediaSeconds < 0.0) {
      if (error != nullptr) *error = "ramp source: bad seek time";
      return false;
    }
    const uint64_t target =
        static_cast<uint64_t>(std::llround(mediaSeconds * 48000.0));
    pos_ = std::min(target, frames_);
    ++seekCount;
    if (seekGate != nullptr) {
      seekGate->store(true, std::memory_order_release);
      while (!hammerEntered->load(std::memory_order_acquire)) {
        std::this_thread::yield();
      }
      // Give the callback thread time to block on the feeder lock while this
      // seek (and the atomic debt clear inside the same critical section) is
      // still in progress.
      std::this_thread::sleep_for(std::chrono::milliseconds(2));
    }
    return true;
  }

  size_t readPcm(int16_t* dstStereo, size_t maxFrames) override {
    size_t n = 0;
    while (n < maxFrames && pos_ < frames_) {
      dstStereo[n * 2] = rampL(pos_);
      dstStereo[n * 2 + 1] = rampR(pos_);
      ++pos_;
      ++n;
    }
    return n;
  }

  bool atEnd() const override { return pos_ >= frames_; }

  static int16_t rampL(uint64_t frame) {
    return static_cast<int16_t>((frame * 7u) & 0x7fffu);
  }
  static int16_t rampR(uint64_t frame) {
    return static_cast<int16_t>((frame * 13u) & 0x7fffu);
  }

  uint64_t position() const { return pos_; }
  uint64_t seekCount = 0;
  std::atomic<bool>* seekGate = nullptr;
  std::atomic<bool>* hammerEntered = nullptr;

 private:
  uint64_t frames_;
  uint64_t pos_ = 0;
};

void testLoopWrapDebtAtomicity() {
  constexpr uint32_t kGrains = 64;
  constexpr uint64_t kLoopStartFrame = 512;
  for (int t = 0; t < 16; ++t) {
    Ps4AudioOutClock clock;
    CHECK(clock.anchor(0.0));
    clock.setPlaying(true);
    RampPcmSource source(48000 * 8);
    MovieAudioGrainFeeder feeder;
    CHECK(feeder.setSource(&source));

    // Previous-lap tail underrun: one silent grain creates 256 frames of debt;
    // a full grain then repays 16 frames and leaves pendingRepay_=16, which is
    // the feeder/clock state at loop wrap when audio is shorter than video.
    std::vector<int16_t> grain(kGrain * kMovieAudioChannels, 0);
    CHECK(clock.submitGrain(kGrain, 0) == 0);
    CHECK(clock.debtFrames() == kGrain);
    CHECK(feeder.renderGrain(grain.data(), kGrain, &clock) == kGrain);
    CHECK(clock.debtFrames() == kGrain - 16);
    CHECK(feeder.stats().pendingRepayFrames == 16);

    std::atomic<bool> gate{false};
    std::atomic<bool> entered{false};
    source.seekGate = &gate;
    source.hammerEntered = &entered;
    std::vector<int16_t> hammerAll(kGrains * kGrain * kMovieAudioChannels, 0);
    std::atomic<uint64_t> hammerContent{0};
    std::thread audio([&]() {
      while (!gate.load(std::memory_order_acquire)) {
        std::this_thread::yield();
      }
      entered.store(true, std::memory_order_release);
      for (uint32_t g = 0; g < kGrains; ++g) {
        const uint32_t content = feeder.renderGrain(
            hammerAll.data() + static_cast<size_t>(g) * kGrain *
                                    kMovieAudioChannels,
            kGrain, &clock);
        hammerContent.fetch_add(content, std::memory_order_relaxed);
      }
    });

    const uint64_t repaidBefore = clock.stats().repaidFrames;
    const uint64_t repayGrainsBefore = clock.stats().repaymentGrains;
    const uint64_t droppedBefore = feeder.stats().repayFramesDropped;
    std::string err;
    CHECK_MSG(feeder.restartAndClearClockDebt(
                  static_cast<double>(kLoopStartFrame) / 48000.0,
                  /*applyPrimingTrim=*/false, &clock, &err),
              err);
    audio.join();

    CHECK(clock.debtFrames() == 0);
    CHECK(feeder.stats().pendingRepayFrames == 0);
    CHECK(feeder.stats().restarts == 1);
    CHECK(hammerContent.load() == kGrains * kGrain);
    CHECK(source.position() == kLoopStartFrame + kGrains * kGrain);
    // No callback grain (all blocked during the restart) may observe old-lap
    // debt or inherit a pending repayment drop.
    CHECK(clock.stats().repaidFrames == repaidBefore);
    CHECK(clock.stats().repaymentGrains == repayGrainsBefore);
    CHECK(feeder.stats().repayFramesDropped == droppedBefore);
    bool pcmOk = true;
    for (uint64_t f = 0; f < kGrains * kGrain; ++f) {
      const uint64_t srcFrame = kLoopStartFrame + f;
      if (hammerAll[f * 2] != RampPcmSource::rampL(srcFrame) ||
          hammerAll[f * 2 + 1] != RampPcmSource::rampR(srcFrame)) {
        pcmOk = false;
        break;
      }
    }
    CHECK(pcmOk);
    CHECK_MSG(hammerAll[(kGrains * kGrain - 1) * 2] ==
                  RampPcmSource::rampL(kLoopStartFrame + kGrains * kGrain -
                                       1),
              "trial " + std::to_string(t) + ": last grain PCM mismatch");
  }
}

}  // namespace

void runMovieAudioPlaybackTests() {
  testPlaybackContract();
  testPlaybackPreparedPack();
  testPlaybackOriginals();
  testServiceMovieAudioIntegration();
  testSeekAudioThreadAtomicity();
  testLoopWrapDebtAtomicity();
}

}  // namespace dg::runtime::test

int main() {
  dg::runtime::test::runMovieAudioPlaybackTests();
  const bool ok = dg::runtime::test::g_failures == 0;
  std::cout << "checks=" << dg::runtime::test::g_checks
            << " failures=" << dg::runtime::test::g_failures << "\n";
  return ok ? 0 : 1;
}
