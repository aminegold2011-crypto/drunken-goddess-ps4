// Host tests for Mp4MovieAudioPcmSource (fix05, agent-43; adapted by helper
// agent-55 for the owner agent-44 adapter API, where open() takes an opened
// Mp4Demuxer owned by the caller): the production MovieAudioPcmSource backed
// by the in-tree Mp4Demuxer + AAC-LC wrapper.
//
// Contract tests always run. Real-media tests are gated by:
//   DG_VIDEO_ORIGINAL_DIR  shipping originals tree (85 movies, 84 AAC tracks)
//   DG_VIDEO_MOVIE_DIR     prepared uniform720 pack (movie_*.mp4, edit=1024)
// and need a decoder build (DG_VIDEO_ENABLE_AAC=ON). They compare the source
// against an independent reference decode of the same demuxer (same algorithm
// as tests/video/aac_decode_tests.cpp decodeTrack), verify the published
// FDK boot-logo / movie0 PCM SHA-256 anchors, and require seekTo() to be
// bit-exact with the continuous decode at arbitrary (non access-unit aligned)
// positions.
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <iostream>
#include <string>
#include <vector>

#include "aac_decoder.h"
#include "mp4_demuxer.h"
#include "mp4_movie_audio_source.h"
#include "ps4_video_test_support.h"

namespace {

using dg::video::AacDecodeStatus;
using dg::video::AacDecoder;
using dg::video::aacDecoderCompiled;
using dg::video::Mp4Demuxer;
using dg::video::Mp4MovieAudioPcmSource;
using dg::video::kMovieAudioChannels;
using dg::video::kMovieAudioSampleRate;
using namespace dg::video::test;

constexpr const char* kLogoPcmSha256 =
    "ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc";
constexpr const char* kMovie0PcmSha256 =
    "6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c";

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

// ---------------------------------------------------------------------------
// Compact SHA-256 (FIPS 180-4) for the published PCM hash anchors.
// ---------------------------------------------------------------------------
class Sha256 {
 public:
  Sha256() { reset(); }

  void reset() {
    state_[0] = 0x6a09e667u;
    state_[1] = 0xbb67ae85u;
    state_[2] = 0x3c6ef372u;
    state_[3] = 0xa54ff53au;
    state_[4] = 0x510e527fu;
    state_[5] = 0x9b05688cu;
    state_[6] = 0x1f83d9abu;
    state_[7] = 0x5be0cd19u;
    totalBytes_ = 0;
    bufferSize_ = 0;
  }

  void update(const void* data, size_t size) {
    const uint8_t* p = static_cast<const uint8_t*>(data);
    totalBytes_ += size;
    while (size > 0) {
      const size_t take = std::min<size_t>(size, 64 - bufferSize_);
      std::memcpy(buffer_ + bufferSize_, p, take);
      bufferSize_ += take;
      p += take;
      size -= take;
      if (bufferSize_ == 64) {
        compress(buffer_);
        bufferSize_ = 0;
      }
    }
  }

  std::string hex() {
    const uint64_t bits = totalBytes_ * 8;
    const uint8_t pad = 0x80;
    update(&pad, 1);
    const uint8_t zero = 0;
    while (bufferSize_ != 56) {
      update(&zero, 1);
    }
    uint8_t len[8];
    for (int i = 0; i < 8; ++i) {
      len[7 - i] = static_cast<uint8_t>(bits >> (8 * i));
    }
    update(len, 8);
    static const char kHex[] = "0123456789abcdef";
    std::string out;
    out.reserve(64);
    for (int i = 0; i < 8; ++i) {
      for (int shift = 28; shift >= 0; shift -= 4) {
        out.push_back(kHex[(state_[i] >> shift) & 0xfu]);
      }
    }
    return out;
  }

 private:
  static uint32_t rotr(uint32_t x, int n) {
    return (x >> n) | (x << (32 - n));
  }

  void compress(const uint8_t* block) {
    static const uint32_t k[64] = {
        0x428a2f98u, 0x71374491u, 0xb5c0fbcfu, 0xe9b5dba5u, 0x3956c25bu,
        0x59f111f1u, 0x923f82a4u, 0xab1c5ed5u, 0xd807aa98u, 0x12835b01u,
        0x243185beu, 0x550c7dc3u, 0x72be5d74u, 0x80deb1feu, 0x9bdc06a7u,
        0xc19bf174u, 0xe49b69c1u, 0xefbe4786u, 0x0fc19dc6u, 0x240ca1ccu,
        0x2de92c6fu, 0x4a7484aau, 0x5cb0a9dcu, 0x76f988dau, 0x983e5152u,
        0xa831c66du, 0xb00327c8u, 0xbf597fc7u, 0xc6e00bf3u, 0xd5a79147u,
        0x06ca6351u, 0x14292967u, 0x27b70a85u, 0x2e1b2138u, 0x4d2c6dfcu,
        0x53380d13u, 0x650a7354u, 0x766a0abbu, 0x81c2c92eu, 0x92722c85u,
        0xa2bfe8a1u, 0xa81a664bu, 0xc24b8b70u, 0xc76c51a3u, 0xd192e819u,
        0xd6990624u, 0xf40e3585u, 0x106aa070u, 0x19a4c116u, 0x1e376c08u,
        0x2748774cu, 0x34b0bcb5u, 0x391c0cb3u, 0x4ed8aa4au, 0x5b9cca4fu,
        0x682e6ff3u, 0x748f82eeu, 0x78a5636fu, 0x84c87814u, 0x8cc70208u,
        0x90befffau, 0xa4506cebu, 0xbef9a3f7u, 0xc67178f2u};
    uint32_t w[64];
    for (int i = 0; i < 16; ++i) {
      w[i] = (static_cast<uint32_t>(block[i * 4]) << 24) |
             (static_cast<uint32_t>(block[i * 4 + 1]) << 16) |
             (static_cast<uint32_t>(block[i * 4 + 2]) << 8) |
             static_cast<uint32_t>(block[i * 4 + 3]);
    }
    for (int i = 16; i < 64; ++i) {
      const uint32_t s0 =
          rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3);
      const uint32_t s1 =
          rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10);
      w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    uint32_t a = state_[0], b = state_[1], c = state_[2], d = state_[3];
    uint32_t e = state_[4], f = state_[5], g = state_[6], h = state_[7];
    for (int i = 0; i < 64; ++i) {
      const uint32_t s1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
      const uint32_t ch = (e & f) ^ (~e & g);
      const uint32_t temp1 = h + s1 + ch + k[i] + w[i];
      const uint32_t s0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
      const uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
      const uint32_t temp2 = s0 + maj;
      h = g;
      g = f;
      f = e;
      e = d + temp1;
      d = c;
      c = b;
      b = a;
      a = temp1 + temp2;
    }
    state_[0] += a;
    state_[1] += b;
    state_[2] += c;
    state_[3] += d;
    state_[4] += e;
    state_[5] += f;
    state_[6] += g;
    state_[7] += h;
  }

  uint32_t state_[8];
  uint64_t totalBytes_ = 0;
  uint8_t buffer_[64];
  size_t bufferSize_ = 0;
};

// ---------------------------------------------------------------------------
// Independent reference decode (mirrors tests/video/aac_decode_tests.cpp):
// decode every AU, drop outputDelay + max(0, editMediaTime) frames at the
// head, keep round(duration * rate) frames, zero-pad the tail.
// ---------------------------------------------------------------------------
struct ReferencePcm {
  bool opened = false;
  bool hasAudio = false;
  bool ok = false;
  uint64_t presentedFrames = 0;
  uint32_t outputDelay = 0;
  uint64_t editMediaTime = 0;
  uint64_t headTrim = 0;
  uint64_t accessUnits = 0;
  uint64_t decodeErrors = 0;
  std::vector<int16_t> pcm;
  std::string error;
};

ReferencePcm decodeReference(const std::string& path) {
  ReferencePcm out;
  Mp4Demuxer demux;
  if (!demux.openFile(path, &out.error)) {
    return out;
  }
  out.opened = true;
  const auto& info = demux.audio();
  if (!info.present) {
    return out;
  }
  out.hasAudio = true;
  out.editMediaTime =
      info.editMediaTime > 0 ? static_cast<uint64_t>(info.editMediaTime) : 0;
  AacDecoder decoder;
  if (!decoder.open(info.audioSpecificConfig, &out.error)) {
    return out;
  }
  const uint32_t channels = info.channels;
  std::vector<int16_t> raw;
  std::vector<int16_t> block(2048u * 8u);
  const uint32_t count = static_cast<uint32_t>(demux.audioSamples().size());
  for (uint32_t i = 0; i < count; ++i) {
    const uint8_t* data = nullptr;
    uint32_t size = 0;
    if (!demux.audioSampleData(i, &data, &size, &out.error)) {
      ++out.decodeErrors;
      continue;
    }
    const AacDecodeStatus st =
        decoder.decodeAccessUnit(data, size, block.data(), 2048u);
    if (!st.ok) {
      ++out.decodeErrors;
      continue;
    }
    ++out.accessUnits;
    raw.insert(raw.end(), block.begin(),
               block.begin() + static_cast<size_t>(st.frames) * channels);
  }
  const auto decInfo = decoder.info();
  out.outputDelay = decInfo.outputDelay;
  out.headTrim = static_cast<uint64_t>(out.outputDelay) + out.editMediaTime;
  const double durFrames = info.durationSeconds * 48000.0;
  out.presentedFrames =
      durFrames > 0.0 ? static_cast<uint64_t>(std::llround(durFrames)) : 0;
  out.pcm.assign(static_cast<size_t>(out.presentedFrames) * channels, 0);
  for (uint64_t i = 0; i < out.presentedFrames; ++i) {
    const uint64_t rawIndex = out.headTrim + i;
    if (rawIndex * channels + channels <= raw.size()) {
      for (uint32_t c = 0; c < channels; ++c) {
        out.pcm[static_cast<size_t>(i * channels + c)] =
            raw[static_cast<size_t>(rawIndex * channels + c)];
      }
    }
  }
  out.ok = out.decodeErrors == 0;
  return out;
}

struct Drained {
  uint64_t frames = 0;
  uint64_t hash = 1469598103934665603ULL;
  std::vector<int16_t> pcm;
};

// Drains the source in deterministic pseudo-random chunk sizes.
Drained drainSource(Mp4MovieAudioPcmSource& source, uint32_t seed,
                    uint64_t stopAfterFrames = 0) {
  Drained out;
  std::vector<int16_t> chunk(4096 * kMovieAudioChannels);
  uint32_t state = seed != 0 ? seed : 1u;
  uint64_t guard = 0;
  const uint64_t maxFrames =
      stopAfterFrames != 0 ? stopAfterFrames : UINT64_MAX;
  while (out.frames < maxFrames) {
    state ^= state << 13;
    state ^= state >> 17;
    state ^= state << 5;
    size_t want = 1u + (state % 3072u);
    if (want > maxFrames - out.frames) {
      want = static_cast<size_t>(maxFrames - out.frames);
    }
    const size_t got = source.readPcm(chunk.data(), want);
    if (got == 0) {
      break;
    }
    CHECK(got <= want);
    out.pcm.insert(out.pcm.end(), chunk.begin(),
                   chunk.begin() +
                       static_cast<size_t>(got) * kMovieAudioChannels);
    out.hash = fnv1a64(chunk.data(),
                       static_cast<size_t>(got) * kMovieAudioChannels *
                           sizeof(int16_t),
                       out.hash);
    out.frames += got;
    if (++guard > 5000000) {
      CHECK_MSG(false, "readPcm did not terminate");
      break;
    }
  }
  return out;
}

bool samePcm(const int16_t* a, const int16_t* b, size_t frames) {
  return frames == 0 ||
         std::memcmp(a, b, frames * kMovieAudioChannels * sizeof(int16_t)) ==
             0;
}

// Owner (agent-44) adapter API: the caller opens the Mp4Demuxer and keeps it
// alive while the source is open.
bool openSource(Mp4Demuxer& demux, Mp4MovieAudioPcmSource& source,
                const std::string& path, std::string* error) {
  if (!demux.openFile(path, error)) {
    return false;
  }
  return source.open(demux, error);
}

// Decodes `frames` frames from `source` and compares against the reference
// slice starting at `startFrame`.
bool expectSlice(Mp4MovieAudioPcmSource& source,
                 const std::vector<int16_t>& reference, uint64_t startFrame,
                 uint64_t frames, const std::string& label) {
  std::vector<int16_t> got(static_cast<size_t>(frames) * kMovieAudioChannels);
  size_t pos = 0;
  while (pos < static_cast<size_t>(frames)) {
    const size_t gotNow = source.readPcm(
        got.data() + pos * kMovieAudioChannels, static_cast<size_t>(frames) - pos);
    if (gotNow == 0) {
      break;
    }
    pos += gotNow;
  }
  if (pos != frames) {
    CHECK_MSG(false, label + ": short read " + std::to_string(pos) + "/" +
                         std::to_string(frames));
    return false;
  }
  const size_t refOffset =
      static_cast<size_t>(startFrame) * kMovieAudioChannels;
  if (refOffset + got.size() > reference.size()) {
    CHECK_MSG(false, label + ": reference slice out of range");
    return false;
  }
  if (!samePcm(got.data(), reference.data() + refOffset,
               static_cast<size_t>(frames))) {
    size_t mismatches = 0;
    size_t first = got.size();
    for (size_t i = 0; i < got.size(); ++i) {
      if (got[i] != reference[refOffset + i]) {
        if (first == got.size()) first = i / kMovieAudioChannels;
        ++mismatches;
      }
    }
    CHECK_MSG(false, label + ": PCM mismatch samples=" +
                         std::to_string(mismatches) + " firstFrame=" +
                         std::to_string(first));
    return false;
  }
  return true;
}

// ---------------------------------------------------------------------------
// Contract tests (decoder-independent fail-closed behavior).
// ---------------------------------------------------------------------------
void testMp4MovieAudioSourceContract() {
  Mp4MovieAudioPcmSource source;
  CHECK(!source.isOpen());
  CHECK(source.atEnd());
  int16_t sample[4] = {-1, -1, -1, -1};
  CHECK(source.readPcm(sample, 2) == 0);
  std::string error;
  CHECK(!source.seekTo(0.0, &error));
  CHECK(!error.empty());
  CHECK_MSG(source.lastError().find("not open") != std::string::npos,
            source.lastError());

  {
    // Owner adapter: open() fails closed on a demuxer that was not opened.
    Mp4Demuxer closedDemux;
    error.clear();
    CHECK(!source.open(closedDemux, &error));
    CHECK(!source.isOpen());
    CHECK_MSG(error.find("movie audio:") != std::string::npos, error);
    CHECK_MSG(source.lastError() == error, source.lastError());
  }
  {
    Mp4Demuxer demux;
    error.clear();
    CHECK(!openSource(demux, source, "", &error));
    CHECK(!source.isOpen());
    CHECK(!error.empty());
  }
  {
    Mp4Demuxer demux;
    error.clear();
    CHECK(!openSource(demux, source, "Z:/definitely-missing/fix05_movie.mp4",
                      &error));
    CHECK(!source.isOpen());
    CHECK(!error.empty());
  }

  // seekTo input validation once a real source is open is covered by the
  // real-media test; here verify details when the decoder is absent.
  if (!aacDecoderCompiled()) {
    std::cout << "mp4_movie_audio_source_contract: decoder not compiled; "
                 "fail-closed path checked\n";
  } else {
    std::cout << "mp4_movie_audio_source_contract: OK\n";
  }
}

// ---------------------------------------------------------------------------
// Real-media tests over DG_VIDEO_ORIGINAL_DIR (85 originals).
// ---------------------------------------------------------------------------
void testMp4MovieAudioSourceOriginals() {
  if (!aacDecoderCompiled()) {
    std::cout << "mp4_movie_audio_source_originals: skipped "
                 "(DG_VIDEO_ENABLE_AAC=OFF)\n";
    return;
  }
  const char* env = std::getenv("DG_VIDEO_ORIGINAL_DIR");
  if (env == nullptr || env[0] == '\0') {
    std::cout << "mp4_movie_audio_source_originals: skipped "
                 "(DG_VIDEO_ORIGINAL_DIR not set)\n";
    return;
  }
  namespace fs = std::filesystem;
  const auto start = std::chrono::steady_clock::now();
  std::error_code ec;
  const fs::path root(env);
  CHECK_MSG(fs::is_directory(root, ec),
            std::string("not a directory: ") + root.string());
  if (!fs::is_directory(root, ec)) return;
  std::vector<fs::path> movies;
  for (const fs::directory_entry& entry :
       fs::recursive_directory_iterator(root, ec)) {
    if (entry.is_regular_file(ec) && entry.path().extension() == ".mp4") {
      movies.push_back(entry.path());
    }
  }
  std::sort(movies.begin(), movies.end());
  CHECK_MSG(movies.size() == 85,
            "expected 85 shipping movies, found " +
                std::to_string(movies.size()));

  size_t withAudio = 0;
  size_t withoutAudio = 0;
  size_t logoCount = 0;
  size_t movie0Count = 0;
  size_t seekComparisons = 0;
  uint64_t totalFrames = 0;
  uint64_t totalAUs = 0;
  uint64_t totalTailZeros = 0;
  std::string logoHashHex;
  std::string movie0HashHex;

  for (const fs::path& path : movies) {
    const std::string rel =
        fs::relative(path, root, ec).generic_string();
    const std::string base = path.filename().string();
    const ReferencePcm ref = decodeReference(path.string());
    CHECK_MSG(ref.opened, rel + ": reference open failed: " + ref.error);
    if (!ref.opened) continue;

    Mp4Demuxer demux;
    Mp4MovieAudioPcmSource source;
    std::string error;
    const bool opened = openSource(demux, source, path.string(), &error);
    if (!ref.hasAudio) {
      ++withoutAudio;
      CHECK_MSG(!opened, rel + ": source opened a track with no audio");
      CHECK_MSG(error.find("no audio track") != std::string::npos,
                rel + ": error=" + error);
      CHECK(!source.isOpen());
      continue;
    }
    ++withAudio;
    CHECK_MSG(opened, rel + ": open failed: " + error);
    if (!opened) continue;

    CHECK_MSG(source.isOpen(), rel + ": isOpen false");
    CHECK_MSG(source.sampleRate() == kMovieAudioSampleRate,
              rel + ": sampleRate=" + std::to_string(source.sampleRate()));
    CHECK_MSG(source.channels() == kMovieAudioChannels,
              rel + ": channels=" + std::to_string(source.channels()));
    CHECK_MSG(source.frameSize() == 1024u,
              rel + ": frameSize=" + std::to_string(source.frameSize()));
    CHECK_MSG(source.accessUnitCount() == ref.accessUnits,
              rel + ": accessUnits=" +
                  std::to_string(source.accessUnitCount()) +
                  " ref=" + std::to_string(ref.accessUnits));
    CHECK_MSG(source.outputDelay() == ref.outputDelay,
              rel + ": outputDelay=" +
                  std::to_string(source.outputDelay()) +
                  " ref=" + std::to_string(ref.outputDelay));
    CHECK_MSG(source.editMediaTime() == ref.editMediaTime,
              rel + ": editMediaTime=" +
                  std::to_string(source.editMediaTime()) +
                  " ref=" + std::to_string(ref.editMediaTime));
    CHECK_MSG(source.headTrimFrames() == ref.headTrim,
              rel + ": headTrim=" +
                  std::to_string(source.headTrimFrames()) +
                  " ref=" + std::to_string(ref.headTrim));
    CHECK_MSG(source.totalPresentationFrames() == ref.presentedFrames,
              rel + ": presentedFrames=" +
                  std::to_string(source.totalPresentationFrames()) +
                  " ref=" + std::to_string(ref.presentedFrames));

    const Drained full = drainSource(source, 0x9e3779b9u);
    CHECK_MSG(full.frames == ref.presentedFrames,
              rel + ": delivered " + std::to_string(full.frames) +
                  " frames, expected " + std::to_string(ref.presentedFrames));
    CHECK_MSG(full.pcm.size() == ref.pcm.size(),
              rel + ": PCM size mismatch");
    if (full.pcm.size() != ref.pcm.size()) continue;
    const uint64_t refHash =
        fnv1a64(ref.pcm.data(), ref.pcm.size() * sizeof(int16_t));
    CHECK_MSG(full.hash == refHash,
              rel + ": PCM hash " + hex64(full.hash) + " != ref " +
                  hex64(refHash));
    CHECK_MSG(samePcm(full.pcm.data(), ref.pcm.data(), ref.presentedFrames),
              rel + ": PCM bytes differ from reference decode");
    CHECK_MSG(source.atEnd(), rel + ": atEnd false after full drain");
    CHECK(source.readPcm(nullptr, 4) == 0);
    CHECK_MSG(source.decodeErrors() == 0,
              rel + ": decodeErrors=" + std::to_string(source.decodeErrors()));
    CHECK_MSG(source.accessUnitsDecoded() >= ref.accessUnits,
              rel + ": accessUnitsDecoded=" +
                  std::to_string(source.accessUnitsDecoded()));

    totalFrames += ref.presentedFrames;
    totalAUs += ref.accessUnits;
    totalTailZeros += source.tailZeroFrames();

    if (base.rfind("T_PRERENDER_OP_", 0) == 0) {
      ++logoCount;
      Sha256 sha;
      sha.update(ref.pcm.data(), ref.pcm.size() * sizeof(int16_t));
      const std::string hex = sha.hex();
      if (logoHashHex.empty()) logoHashHex = hex;
      CHECK_MSG(hex == logoHashHex,
                rel + ": logo PCM sha256 differs across variants");
      CHECK_MSG(hex == kLogoPcmSha256,
                rel + ": logo PCM sha256 " + hex + " != published anchor");
      CHECK_MSG(full.frames == 1946000ull,
                rel + ": logo frames=" + std::to_string(full.frames));
      // All 3 logos carry 1902 AUs (raw 1,947,648 frames): after the 1024
      // frame head trim that covers the 1,946,000-frame presentation length,
      // so shipping originals never need the tail zero-pad branch (the
      // prepared pack's editMediaTime=1024 logo does; see prepared test).
      CHECK_MSG(source.accessUnitCount() == 1902u,
                rel + ": logo accessUnits=" +
                    std::to_string(source.accessUnitCount()));
    }
    if (base == "T_EVENT_010_090.mp4") {
      ++movie0Count;
      Sha256 sha;
      sha.update(ref.pcm.data(), ref.pcm.size() * sizeof(int16_t));
      movie0HashHex = sha.hex();
      CHECK_MSG(movie0HashHex == kMovie0PcmSha256,
                rel + ": movie0 PCM sha256 " + movie0HashHex +
                    " != published anchor");
      CHECK_MSG(ref.headTrim == 1024u && ref.outputDelay == 1024u &&
                    ref.editMediaTime == 0u,
                rel + ": unexpected movie0 trim");
      CHECK_MSG(ref.presentedFrames == 52000u,
                rel + ": movie0 frames=" +
                    std::to_string(ref.presentedFrames));
    }

    // --- seekTo bit-exactness vs continuous decode -------------------------
    const double duration =
        static_cast<double>(ref.presentedFrames) / kMovieAudioSampleRate;
    std::vector<double> seekTimes;
    if (base == "T_EVENT_010_090.mp4") {
      // Exhaustive over the 52,000-frame / 52-AU track: every ~1/48 s plus
      // sub-frame offsets hitting inside XMM/MDCT overlap windows.
      for (int k = 0; k <= 110; ++k) {
        seekTimes.push_back(static_cast<double>(k) * (1.0 / 48.0));
      }
      seekTimes.push_back(0.0007);
      seekTimes.push_back(0.0211);
      seekTimes.push_back(0.0214);
      seekTimes.push_back(0.5 + 7.3 / 48000.0);
      seekTimes.push_back(duration - 1.0 / 48000.0);
      seekTimes.push_back(duration);
    } else if (base.rfind("T_PRERENDER_OP_", 0) == 0) {
      for (double t : {0.0, 0.001, 0.01, 0.0211, 0.0214, 0.5, 2.5, 10.0,
                       20.0, 40.0, duration - 0.01, duration - 0.002}) {
        seekTimes.push_back(t);
      }
    } else {
      seekTimes.push_back(0.0);
      seekTimes.push_back(duration * 0.37 + 13.0 / 48000.0);
      seekTimes.push_back(duration > 1.5 ? duration - 0.5
                                         : duration * 0.87);
    }
    for (double t : seekTimes) {
      if (t < 0.0) t = 0.0;
      if (t > duration) t = duration;
      std::string seekError;
      if (!source.seekTo(t, &seekError)) {
        CHECK_MSG(false, rel + ": seekTo(" + std::to_string(t) +
                             ") failed: " + seekError);
        continue;
      }
      uint64_t startFrame =
          static_cast<uint64_t>(std::floor(t * 48000.0 + 0.5));
      if (startFrame > ref.presentedFrames) startFrame = ref.presentedFrames;
      const uint64_t expectFrames = ref.presentedFrames - startFrame;
      // Compare a bounded window around the seek point (up to ~0.25 s) so
      // per-file runtime stays low; movie0/logo windows are longer.
      uint64_t window = expectFrames;
      if (base != "T_EVENT_010_090.mp4" &&
          base.rfind("T_PRERENDER_OP_", 0) != 0) {
        window = std::min<uint64_t>(expectFrames, 12000);
      } else if (base.rfind("T_PRERENDER_OP_", 0) == 0 &&
                 startFrame < 1700000) {
        window = std::min<uint64_t>(expectFrames, 24000);
      }
      if (window == 0) {
        CHECK(source.atEnd());
        int16_t dummy[2] = {3, 4};
        CHECK(source.readPcm(dummy, 1) == 0);
        CHECK(dummy[0] == 3 && dummy[1] == 4);
        continue;
      }
      ++seekComparisons;
      expectSlice(source, ref.pcm, startFrame, window,
                  rel + " seekTo(" + std::to_string(t) + ")");
      // A second, immediately following seek must also be exact (decoder is
      // reopened on every seek, no leftover MDCT state).
    }
    CHECK_MSG(source.seeks() > 0,
              rel + ": seek counter not incremented");

    // Seek past the end clamps and reports end of stream.
    CHECK(source.seekTo(duration + 5.0, &error));
    CHECK(source.atEnd());
    int16_t tail[4] = {7, 7, 7, 7};
    CHECK(source.readPcm(tail, 2) == 0);
    CHECK(tail[0] == 7 && tail[1] == 7);

    // Invalid seek inputs fail without corrupting the source and report the
    // same diagnostic through error out-param and lastError().
    CHECK(!source.seekTo(-1.0, &error));
    CHECK_MSG(source.lastError().find("invalid seek time") != std::string::npos &&
                  source.lastError() == error,
              rel + ": lastError='" + source.lastError() + "' error='" + error +
                  "'");
    CHECK(!source.seekTo(std::nan(""), &error));
    CHECK_MSG(source.lastError().find("invalid seek time") != std::string::npos &&
                  source.lastError() == error,
              rel + ": lastError='" + source.lastError() + "' error='" + error +
                  "'");
    CHECK(source.isOpen());
  }

  CHECK_MSG(withAudio == 84, "withAudio=" + std::to_string(withAudio));
  CHECK_MSG(withoutAudio == 1,
            "withoutAudio=" + std::to_string(withoutAudio));
  CHECK_MSG(logoCount == 3, "logoCount=" + std::to_string(logoCount));
  CHECK_MSG(movie0Count == 1, "movie0Count=" + std::to_string(movie0Count));
  CHECK_MSG(movie0HashHex == kMovie0PcmSha256,
            "movie0 PCM anchor missing (hash=" + movie0HashHex + ")");
  CHECK_MSG(logoHashHex == kLogoPcmSha256,
            "logo PCM anchor missing (hash=" + logoHashHex + ")");
  const double elapsed =
      std::chrono::duration<double>(std::chrono::steady_clock::now() - start)
          .count();
  std::cout << "mp4_movie_audio_source_originals: movies=" << movies.size()
            << " withAudio=" << withAudio << " withoutAudio=" << withoutAudio
            << " logos=" << logoCount << " totalFrames=" << totalFrames
            << " totalAUs=" << totalAUs
            << " tailZeroFrames=" << totalTailZeros
            << " seekComparisons=" << seekComparisons
            << " elapsed=" << elapsed << "s"
            << " logoPcmSha256=" << logoHashHex << "\n";
}

// ---------------------------------------------------------------------------
// Prepared uniform720 pack: editMediaTime=1024 (head trim 2048) tracks.
// ---------------------------------------------------------------------------
void testMp4MovieAudioSourcePrepared() {
  if (!aacDecoderCompiled()) {
    std::cout << "mp4_movie_audio_source_prepared: skipped "
                 "(DG_VIDEO_ENABLE_AAC=OFF)\n";
    return;
  }
  const char* env = std::getenv("DG_VIDEO_MOVIE_DIR");
  if (env == nullptr || env[0] == '\0') {
    std::cout << "mp4_movie_audio_source_prepared: skipped "
                 "(DG_VIDEO_MOVIE_DIR not set)\n";
    return;
  }
  namespace fs = std::filesystem;
  std::error_code ec;
  const fs::path root(env);
  CHECK_MSG(fs::is_directory(root, ec),
            std::string("not a directory: ") + root.string());
  if (!fs::is_directory(root, ec)) return;
  std::vector<fs::path> files;
  for (const fs::directory_entry& entry :
       fs::recursive_directory_iterator(root, ec)) {
    if (entry.is_regular_file(ec) && entry.path().extension() == ".mp4") {
      files.push_back(entry.path());
    }
  }
  std::sort(files.begin(), files.end());
  CHECK(!files.empty());
  size_t checked = 0;
  uint64_t seekComparisons = 0;
  for (const fs::path& path : files) {
    const std::string rel = fs::relative(path, root, ec).generic_string();
    const ReferencePcm ref = decodeReference(path.string());
    CHECK_MSG(ref.opened, rel + ": reference open failed: " + ref.error);
    if (!ref.opened || !ref.hasAudio) continue;
    ++checked;
    CHECK_MSG(ref.editMediaTime == 1024u,
              rel + ": expected editMediaTime=1024, got " +
                  std::to_string(ref.editMediaTime));
    CHECK_MSG(ref.headTrim == 2048u,
              rel + ": expected headTrim=2048, got " +
                  std::to_string(ref.headTrim));
    Mp4Demuxer demux;
    Mp4MovieAudioPcmSource source;
    std::string error;
    CHECK_MSG(openSource(demux, source, path.string(), &error),
              rel + ": open failed: " + error);
    if (!source.isOpen()) continue;
    CHECK_MSG(source.headTrimFrames() == 2048u,
              rel + ": source headTrim=" +
                  std::to_string(source.headTrimFrames()));
    const Drained full = drainSource(source, 0x1234567u);
    CHECK_MSG(full.frames == ref.presentedFrames,
              rel + ": frames " + std::to_string(full.frames) + " != " +
                  std::to_string(ref.presentedFrames));
    const uint64_t refHash =
        fnv1a64(ref.pcm.data(), ref.pcm.size() * sizeof(int16_t));
    CHECK_MSG(full.hash == refHash,
              rel + ": hash " + hex64(full.hash) + " != " + hex64(refHash));
    const uint64_t rawAvail =
        static_cast<uint64_t>(ref.accessUnits) * 1024u > ref.headTrim
            ? static_cast<uint64_t>(ref.accessUnits) * 1024u - ref.headTrim
            : 0;
    const uint64_t expectedTail =
        ref.presentedFrames > rawAvail ? ref.presentedFrames - rawAvail : 0;
    CHECK_MSG(source.tailZeroFrames() == expectedTail,
              rel + ": tailZeroFrames=" +
                  std::to_string(source.tailZeroFrames()) + " expected=" +
                  std::to_string(expectedTail));
    if (expectedTail > 0) {
      // Exercise the tail zero-pad branch: every padded frame must be zero.
      for (uint64_t i = ref.presentedFrames - expectedTail;
           i < ref.presentedFrames; ++i) {
        CHECK(ref.pcm[static_cast<size_t>(i) * 2] == 0 &&
              ref.pcm[static_cast<size_t>(i) * 2 + 1] == 0);
      }
    }

    const double duration =
        static_cast<double>(ref.presentedFrames) / kMovieAudioSampleRate;
    for (double t : {0.0, 0.0431, duration * 0.37 + 11.0 / 48000.0,
                     duration * 0.9}) {
      if (t < 0.0) t = 0.0;
      if (t > duration) t = duration;
      std::string seekError;
      CHECK_MSG(source.seekTo(t, &seekError),
                rel + ": seekTo(" + std::to_string(t) + "): " + seekError);
      uint64_t startFrame =
          static_cast<uint64_t>(std::floor(t * 48000.0 + 0.5));
      if (startFrame > ref.presentedFrames) startFrame = ref.presentedFrames;
      const uint64_t window =
          std::min<uint64_t>(ref.presentedFrames - startFrame, 24000);
      if (window == 0) continue;
      ++seekComparisons;
      expectSlice(source, ref.pcm, startFrame, window,
                  rel + " seekTo(" + std::to_string(t) + ")");
    }
    std::cout << "prepared: " << rel << " frames=" << full.frames
              << " headTrim=" << source.headTrimFrames()
              << " tailZeroFrames=" << source.tailZeroFrames()
              << " hash=" << hex64(full.hash) << "\n";
  }
  CHECK_MSG(checked >= 1, "prepared files checked=" + std::to_string(checked));
  std::cout << "mp4_movie_audio_source_prepared: files=" << files.size()
            << " checked=" << checked
            << " seekComparisons=" << seekComparisons << "\n";
}

}  // namespace

int main() {
  bool ok = true;
  runTest("mp4_movie_audio_source_contract", testMp4MovieAudioSourceContract);
  runTest("mp4_movie_audio_source_originals",
          testMp4MovieAudioSourceOriginals);
  runTest("mp4_movie_audio_source_prepared", testMp4MovieAudioSourcePrepared);
  ok = g_failures == 0;
  std::cout << "checks=" << g_checks << " failures=" << g_failures << "\n";
  return ok ? 0 : 1;
}
