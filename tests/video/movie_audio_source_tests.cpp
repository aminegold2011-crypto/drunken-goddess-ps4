// Host tests for Mp4MovieAudioPcmSource (fix05): adapts Mp4Demuxer + the
// FDK-AAC wrapper to MovieAudioPcmSource and is wired into
// MovieAudioGrainFeeder + Ps4AudioOutClock for the production movie audio path.
//
// Real-media tests are env-gated:
//   DG_VIDEO_ORIGINAL_DIR  original movies (C:\dgps4-cache\original extraction)
//   DG_VIDEO_MOVIE_DIR     prepared uniform720 pack (movie_XX.mp4)
// Without the env vars the contract-free checks are skipped and the binary
// still exits 0 with a SKIP line (no fake pass).
#include <algorithm>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
#include <filesystem>
#include <iomanip>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "aac_decoder.h"
#include "mp4_demuxer.h"
#include "mp4_movie_audio_source.h"
#include "movie_audio_output.h"

namespace {

using dg::video::AacDecoder;
using dg::video::Mp4Demuxer;
using dg::video::Mp4MovieAudioPcmSource;
using dg::video::MovieAudioGrainConfig;
using dg::video::MovieAudioGrainFeeder;
using dg::video::MovieAudioGrainFeederStats;
using dg::video::Ps4AudioOutClock;

int g_checks = 0;
int g_failures = 0;

void reportFailure(const char* file, int line, const std::string& expr,
                   const std::string& detail) {
  ++g_failures;
  std::cerr << "FAIL " << file << ":" << line << ": " << expr;
  if (!detail.empty()) std::cerr << " -- " << detail;
  std::cerr << "\n";
}

#define CHECK(expr)                                                     \
  do {                                                                  \
    ++g_checks;                                                         \
    if (!(expr)) reportFailure(__FILE__, __LINE__, #expr, "");          \
  } while (0)

#define CHECK_MSG(expr, detail)                                         \
  do {                                                                  \
    ++g_checks;                                                         \
    if (!(expr)) reportFailure(__FILE__, __LINE__, #expr, (detail));    \
  } while (0)

// Minimal SHA-256 (FIPS 180-4) for PCM golden verification.
class Sha256 {
 public:
  Sha256() { reset(); }
  void reset() {
    h_[0] = 0x6a09e667u; h_[1] = 0xbb67ae85u; h_[2] = 0x3c6ef372u;
    h_[3] = 0xa54ff53au; h_[4] = 0x510e527fu; h_[5] = 0x9b05688cu;
    h_[6] = 0x1f83d9abu; h_[7] = 0x5be0cd19u;
    bufferLen_ = 0; totalBits_ = 0;
  }
  void update(const void* data, size_t len) {
    const uint8_t* p = static_cast<const uint8_t*>(data);
    totalBits_ += static_cast<uint64_t>(len) * 8u;
    while (len > 0) {
      const size_t take = std::min<size_t>(len, 64u - bufferLen_);
      std::memcpy(buffer_ + bufferLen_, p, take);
      bufferLen_ += take; p += take; len -= take;
      if (bufferLen_ == 64u) { transform(buffer_); bufferLen_ = 0; }
    }
  }
  std::string hex() {
    const uint64_t bits = totalBits_;
    const uint8_t one = 0x80u;
    update(&one, 1);
    const uint8_t zero = 0x00u;
    while (bufferLen_ != 56u) update(&zero, 1);
    uint8_t lenBytes[8];
    for (int i = 0; i < 8; ++i) {
      lenBytes[7 - i] = static_cast<uint8_t>((bits >> (8 * i)) & 0xFFu);
    }
    std::memcpy(buffer_ + 56, lenBytes, 8);
    transform(buffer_);
    bufferLen_ = 0;
    std::ostringstream out;
    out << std::hex << std::setfill('0');
    for (int i = 0; i < 8; ++i) out << std::setw(8) << h_[i];
    return out.str();
  }

 private:
  static uint32_t rotr(uint32_t x, int n) { return (x >> n) | (x << (32 - n)); }
  void transform(const uint8_t* block) {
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
      const uint32_t s0 = rotr(w[i - 15], 7) ^ rotr(w[i - 15], 18) ^ (w[i - 15] >> 3);
      const uint32_t s1 = rotr(w[i - 2], 17) ^ rotr(w[i - 2], 19) ^ (w[i - 2] >> 10);
      w[i] = w[i - 16] + s0 + w[i - 7] + s1;
    }
    uint32_t a = h_[0], b = h_[1], c = h_[2], d = h_[3];
    uint32_t e = h_[4], f = h_[5], g = h_[6], h = h_[7];
    for (int i = 0; i < 64; ++i) {
      const uint32_t s1 = rotr(e, 6) ^ rotr(e, 11) ^ rotr(e, 25);
      const uint32_t ch = (e & f) ^ (~e & g);
      const uint32_t t1 = h + s1 + ch + k[i] + w[i];
      const uint32_t s0 = rotr(a, 2) ^ rotr(a, 13) ^ rotr(a, 22);
      const uint32_t maj = (a & b) ^ (a & c) ^ (b & c);
      const uint32_t t2 = s0 + maj;
      h = g; g = f; f = e; e = d + t1;
      d = c; c = b; b = a; a = t1 + t2;
    }
    h_[0] += a; h_[1] += b; h_[2] += c; h_[3] += d;
    h_[4] += e; h_[5] += f; h_[6] += g; h_[7] += h;
  }
  uint32_t h_[8]{};
  uint8_t buffer_[64]{};
  size_t bufferLen_ = 0;
  uint64_t totalBits_ = 0;
};

std::string sha256Pcm(const std::vector<int16_t>& samples) {
  Sha256 sha;
  if (!samples.empty()) {
    sha.update(samples.data(), samples.size() * sizeof(int16_t));
  }
  return sha.hex();
}

// FNV-1a 64 over the PCM bytes: the hash printed by dg_video_ps4_tests
// decodeTrack()/decodeTrack golden pins (agent-53 round 2).
uint64_t hash64Pcm(const std::vector<int16_t>& samples) {
  uint64_t h = 1469598103934665603ULL;
  const uint8_t* p = reinterpret_cast<const uint8_t*>(samples.data());
  for (size_t i = 0; i < samples.size() * sizeof(int16_t); ++i) {
    h ^= p[i];
    h *= 1099511628211ULL;
  }
  return h;
}

bool readS16File(const std::string& path, std::vector<int16_t>* out) {
  std::FILE* f = std::fopen(path.c_str(), "rb");
  if (f == nullptr) return false;
  std::fseek(f, 0, SEEK_END);
  const long size = std::ftell(f);
  std::fseek(f, 0, SEEK_SET);
  if (size <= 0 || (size % 2) != 0) {
    std::fclose(f);
    return false;
  }
  out->resize(static_cast<size_t>(size) / 2u);
  const size_t got = std::fread(out->data(), 2, out->size(), f);
  std::fclose(f);
  return got == out->size();
}

std::string findMovie(const std::string& dir, const std::string& filename) {
  namespace fs = std::filesystem;
  std::error_code ec;
  if (dir.empty() || !fs::is_directory(dir, ec)) return {};
  for (const fs::directory_entry& entry :
       fs::recursive_directory_iterator(dir, ec)) {
    if (entry.is_regular_file(ec) && entry.path().filename() == filename) {
      return entry.path().string();
    }
  }
  return {};
}

std::vector<int16_t> readAll(Mp4MovieAudioPcmSource& source,
                             uint32_t chunkFrames = 256) {
  std::vector<int16_t> out;
  std::vector<int16_t> chunk(static_cast<size_t>(chunkFrames) * 2u);
  int guard = 0;
  while (guard++ < 100000) {
    const size_t got = source.readPcm(chunk.data(), chunkFrames);
    if (got == 0) break;
    out.insert(out.end(), chunk.begin(), chunk.begin() + got * 2);
  }
  return out;
}

// Independent decodeTrack()-equivalent reference PCM (direct AacDecoder loop;
// discard outputDelay + editMediaTime frames at the head, keep
// round(durationSeconds * sampleRate) frames and zero-pad any encoder-padding
// gap). Used by the all-movies sweep to check the production source adapter
// byte-for-byte without comparing it against itself.
struct ReferenceTrack {
  bool ok = false;
  uint32_t sampleRate = 0;
  uint32_t channels = 0;
  uint32_t outputDelay = 0;
  uint32_t accessUnits = 0;
  uint64_t headTrimFrames = 0;
  uint64_t presentedFrames = 0;
  std::vector<int16_t> pcm;
};

ReferenceTrack decodeReferenceTrack(const Mp4Demuxer& demux) {
  ReferenceTrack out;
  const auto& info = demux.audio();
  if (!info.present) return out;
  AacDecoder decoder;
  std::string error;
  if (!decoder.open(info.audioSpecificConfig, &error)) return out;
  const uint32_t channels = info.channels == 0 ? 2u : info.channels;
  std::vector<int16_t> raw;
  std::vector<int16_t> block(2048u * 8u);
  const uint32_t count = static_cast<uint32_t>(demux.audioSamples().size());
  for (uint32_t i = 0; i < count; ++i) {
    const uint8_t* data = nullptr;
    uint32_t size = 0;
    if (!demux.audioSampleData(i, &data, &size, &error)) return out;
    const dg::video::AacDecodeStatus st =
        decoder.decodeAccessUnit(data, size, block.data(), 2048u);
    if (!st.ok) return out;
    ++out.accessUnits;
    raw.insert(raw.end(), block.begin(), block.begin() + st.frames * channels);
  }
  const dg::video::AacDecoderInfo decInfo = decoder.info();
  out.sampleRate = decInfo.sampleRate != 0 ? decInfo.sampleRate : info.sampleRate;
  out.channels = decInfo.channels != 0 ? decInfo.channels : channels;
  out.outputDelay = decInfo.outputDelay;
  out.headTrimFrames =
      static_cast<uint64_t>(out.outputDelay) +
      static_cast<uint64_t>(info.editMediaTime > 0 ? info.editMediaTime : 0);
  const uint64_t rawFrames = raw.size() / out.channels;
  const double durFrames =
      info.durationSeconds * static_cast<double>(out.sampleRate);
  out.presentedFrames =
      durFrames > 0.0
          ? static_cast<uint64_t>(std::llround(durFrames))
          : (rawFrames > out.headTrimFrames ? rawFrames - out.headTrimFrames : 0);
  out.pcm.assign(static_cast<size_t>(out.presentedFrames) * out.channels, 0);
  for (uint64_t i = 0; i < out.presentedFrames; ++i) {
    for (uint32_t c = 0; c < out.channels; ++c) {
      const uint64_t src = (out.headTrimFrames + i) * out.channels + c;
      if (src < raw.size()) {
        out.pcm[static_cast<size_t>(i) * out.channels + c] =
            raw[static_cast<size_t>(src)];
      }
    }
  }
  out.ok = out.accessUnits == count && count > 0;
  return out;
}

// Always-run fail-closed contract checks (no real media required).
void testContractErrors() {
  Mp4Demuxer closedDemux;
  Mp4MovieAudioPcmSource src;
  std::string error;
  CHECK(!src.open(closedDemux, &error));
  CHECK_MSG(error.find("demuxer is not open") != std::string::npos,
            "error=" + error);
  // Regression: failed open() must populate lastError(), not only the out-param.
  CHECK_MSG(!src.lastError().empty(), "lastError() empty after failed open");
  CHECK_MSG(src.lastError() == error,
            "lastError='" + src.lastError() + "' error='" + error + "'");
  CHECK(!src.isOpen());
  CHECK(src.atEnd());
  int16_t pcm[8] = {0};
  CHECK(src.readPcm(pcm, 4) == 0u);
  error.clear();
  CHECK(!src.seekTo(0.0, &error));
  CHECK_MSG(error.find("source is not open") != std::string::npos,
            "error=" + error);
  CHECK_MSG(src.lastError() == error,
            "lastError='" + src.lastError() + "' error='" + error + "'");
  std::cout << "  [contract] closed-demux open/seek fail closed + lastError ok\n";
}

// Runs the full decoded source through MovieAudioGrainFeeder + the device
// clock exactly like the production audio callback does (256-frame grains).
struct FeedResult {
  uint64_t grains = 0;
  uint64_t contentFrames = 0;
  uint64_t deviceFrames = 0;
  std::vector<int16_t> content;
};

FeedResult feedThroughGrains(MovieAudioGrainFeeder& feeder,
                             Ps4AudioOutClock& clock,
                             uint32_t grainFrames = 256) {
  FeedResult result;
  std::vector<int16_t> grain(static_cast<size_t>(grainFrames) * 2u);
  int guard = 0;
  while (!feeder.atEnd() && guard++ < 100000) {
    const uint32_t content = feeder.renderGrain(grain.data(), grainFrames, &clock);
    ++result.grains;
    result.deviceFrames += grainFrames;
    if (content > 0) {
      result.content.insert(result.content.end(), grain.begin(),
                            grain.begin() + static_cast<size_t>(content) * 2u);
      result.contentFrames += content;
    }
  }
  return result;
}

void testOriginalLogoAndMovies() {
  const char* env = std::getenv("DG_VIDEO_ORIGINAL_DIR");
  const std::string dir = env == nullptr ? std::string() : std::string(env);
  if (dir.empty()) {
    std::cout << "  [SKIP] DG_VIDEO_ORIGINAL_DIR not set\n";
    return;
  }
  if (!dg::video::aacDecoderCompiled()) {
    std::cout << "  [SKIP] DG_VIDEO_ENABLE_AAC=OFF\n";
    return;
  }
  // Boot logo EN: 1,946,000 presented frames, ffmpeg golden sha256.
  const std::string logoPath = findMovie(dir, "T_PRERENDER_OP_EN.mp4");
  CHECK_MSG(!logoPath.empty(), "T_PRERENDER_OP_EN.mp4 not found under " + dir);
  if (logoPath.empty()) return;
  Mp4Demuxer logoDemux;
  std::string error;
  CHECK_MSG(logoDemux.openFile(logoPath, &error), error);
  CHECK(logoDemux.audio().present);
  CHECK(logoDemux.audio().sampleRate == 48000u);
  CHECK(logoDemux.audio().channels == 2u);
  CHECK(logoDemux.audio().editMediaTime == 0);
  CHECK(logoDemux.audioSamples().size() == 1902u);

  Mp4MovieAudioPcmSource logoSource;
  CHECK_MSG(logoSource.open(logoDemux, &error), error);
  if (!logoSource.isOpen()) return;
  CHECK(logoSource.sampleRate() == 48000u);
  CHECK(logoSource.channels() == 2u);
  CHECK(logoSource.frameSize() == 1024u);
  CHECK(logoSource.outputDelay() == 1024u);
  CHECK(logoSource.headTrimFrames() == 1024u);
  CHECK(logoSource.totalPresentationFrames() == 1946000u);
  CHECK(logoSource.accessUnitCount() == 1902u);

  // Direct source read: FDK-AAC decode of the original logo presentation
  // span [1024, 1024+1,946,000). FDK output is NOT bit-identical to FFmpeg's
  // decoder (a47/a53 measured <=4 LSB, SNR ~87 dB); the pinned hashes are the
  // FDK decode (same PCM as decodeTrack: hash64 0xe744a402548cecd6).
  const std::vector<int16_t> logoPcm = readAll(logoSource);
  const std::string logoHash = sha256Pcm(logoPcm);
  const uint64_t logoHash64 = hash64Pcm(logoPcm);
  CHECK_MSG(logoPcm.size() == 1946000u * 2u,
            "frames=" + std::to_string(logoPcm.size() / 2));
  CHECK_MSG(logoHash ==
                "ca3949c3314757d852d583cf57f9c8bd7276e61bba0c37920c0420dfcc2b7ecc",
            "logo FDK sha256=" + logoHash);
  CHECK_MSG(logoHash64 == 0xe744a402548cecd6ULL,
            "logo FDK hash64=" + std::to_string(logoHash64));
  CHECK(logoSource.atEnd());
  CHECK(logoSource.lastError().empty());
  {
    int peak = 0;
    for (int16_t s : logoPcm) {
      const int a = s < 0 ? -static_cast<int>(s) : static_cast<int>(s);
      if (a > peak) peak = a;
    }
    CHECK_MSG(peak > 1000, "logo PCM peak=" + std::to_string(peak));
  }
  std::cout << "  [source] logo_en frames=" << logoPcm.size() / 2
            << " sha256=" << logoHash << " hash64=0x" << std::hex << logoHash64
            << std::dec << " peak ok\n";

  // Optional independent FFmpeg reference check (agent-10 tool output):
  // same timeline, <=4 LSB difference, never a byte-identical claim.
  if (const char* pcmEnv = std::getenv("DG_MOVIE_AUDIO_PCM_DIR");
      pcmEnv != nullptr && pcmEnv[0] != '\0') {
    std::vector<int16_t> ffmpegPcm;
    const std::string refPath =
        std::string(pcmEnv) + "/logo_en.s16le";
    if (readS16File(refPath, &ffmpegPcm)) {
      CHECK(ffmpegPcm.size() == logoPcm.size());
      if (ffmpegPcm.size() == logoPcm.size()) {
        const std::string ffmpegHash = sha256Pcm(ffmpegPcm);
        CHECK(ffmpegHash ==
              "4a828b2f4f8034d4a7f066fc4a06b070ac07adfa489f28a047ee54728e4921dc");
        int maxDiff = 0;
        uint64_t exact = 0;
        double sumSq = 0.0;
        double refSq = 0.0;
        for (size_t i = 0; i < logoPcm.size(); ++i) {
          const int d = static_cast<int>(logoPcm[i]) -
                        static_cast<int>(ffmpegPcm[i]);
          const int a = d < 0 ? -d : d;
          if (a > maxDiff) maxDiff = a;
          if (d == 0) ++exact;
          sumSq += static_cast<double>(d) * d;
          refSq += static_cast<double>(ffmpegPcm[i]) * ffmpegPcm[i];
        }
        const double snr =
            10.0 * std::log10(refSq / (sumSq > 0.0 ? sumSq : 1.0));
        CHECK_MSG(maxDiff <= 4, "FDK vs ffmpeg max diff=" +
                                    std::to_string(maxDiff));
        std::cout << "  [parity] FDK vs ffmpeg: max_abs_diff=" << maxDiff
                  << " exact=" << std::fixed << std::setprecision(2)
                  << (100.0 * static_cast<double>(exact) /
                      static_cast<double>(logoPcm.size()))
                  << "% snr_db=" << std::setprecision(2) << snr
                  << " (ffmpeg sha256=" << ffmpegHash << ")\n";
      }
    }
  }

  // Full feeder + clock path (production 256-frame grain budget).
  {
    Mp4MovieAudioPcmSource src;
    CHECK_MSG(src.open(logoDemux, &error), error);
    MovieAudioGrainFeeder feeder;
    CHECK(feeder.setSource(&src, &error));
    Ps4AudioOutClock clock;
    CHECK(clock.anchor(0.0));
    clock.setPlaying(true);
    CHECK(feeder.restart(0.0, true, &error));
    const FeedResult fed = feedThroughGrains(feeder, clock, 256);
    const std::string fedHash = sha256Pcm(fed.content);
    CHECK(fed.grains == 7602u);
    CHECK(fed.deviceFrames == 1946112u);
    CHECK(fed.contentFrames == 1946000u);
    // The feeder delivers the decoded PCM bit-exactly (no re-quantization).
    CHECK_MSG(fedHash == logoHash, "feeder logo sha256=" + fedHash);
    CHECK(hash64Pcm(fed.content) == 0xe744a402548cecd6ULL);
    const MovieAudioGrainFeederStats fs = feeder.stats();
    CHECK(fs.fullGrains == 7601u);
    CHECK(fs.partialGrains == 1u);
    CHECK(fs.eofGrains == 1u);
    CHECK(fs.primingFramesTrimmed == 0u);
    CHECK(fs.repayFramesDropped == 0u);
    CHECK(clock.hardwareFrames() == 1946112u);
    CHECK(std::fabs(clock.mediaTimeSeconds() - 40.544) < 1e-9);
    std::cout << "  [feeder] logo_en grains=" << fed.grains
              << " hw=" << fed.deviceFrames
              << " content=" << fed.contentFrames
              << " media_s=" << std::fixed << std::setprecision(6)
              << clock.mediaTimeSeconds() << " sha256=" << fedHash << "\n";
  }

  // Seek: bit-exact slice match against the continuous decode.
  {
    Mp4MovieAudioPcmSource src;
    CHECK_MSG(src.open(logoDemux, &error), error);
    CHECK_MSG(src.seekTo(20.0, &error), error);
    CHECK(src.lastError().empty());
    const std::vector<int16_t> tail = readAll(src);
    const size_t offsetSamples = 20u * 48000u * 2u;
    CHECK(tail.size() == logoPcm.size() - offsetSamples);
    CHECK(std::memcmp(tail.data(), logoPcm.data() + offsetSamples,
                      tail.size() * sizeof(int16_t)) == 0);
    // Replay from zero after a seek.
    CHECK_MSG(src.seekTo(0.0, &error), error);
    const std::vector<int16_t> replay = readAll(src);
    CHECK(replay == logoPcm);
    // Seek past the end clamps to the end (no frames, atEnd).
    CHECK_MSG(src.seekTo(100.0, &error), error);
    int16_t probe[16] = {0};
    CHECK(src.readPcm(probe, 0) == 0u);
    CHECK(src.readPcm(probe, 8) == 0u);
    CHECK(src.atEnd());
    // Negative and non-finite seeks are rejected.
    CHECK(!src.seekTo(-1.0, &error));
    CHECK(src.lastError().find("invalid seek time") != std::string::npos);
    CHECK(!src.seekTo(std::nan(""), &error));
    std::cout << "  [seek] logo_en seek 20.0s bit-exact (" << tail.size() / 2
              << " frames), replay from 0 == golden, end clamp ok\n";
  }

  // Event movie T_EVENT_010_090: 52,000 frames, golden sha256.
  {
    const std::string moviePath = findMovie(dir, "T_EVENT_010_090.mp4");
    CHECK_MSG(!moviePath.empty(), "T_EVENT_010_090.mp4 not found");
    if (!moviePath.empty()) {
      Mp4Demuxer demux;
      CHECK_MSG(demux.openFile(moviePath, &error), error);
      Mp4MovieAudioPcmSource src;
      CHECK_MSG(src.open(demux, &error), error);
      CHECK(src.totalPresentationFrames() == 52000u);
      CHECK(src.accessUnitCount() == 52u);
      const std::vector<int16_t> pcm = readAll(src);
      const std::string hash = sha256Pcm(pcm);
      CHECK_MSG(pcm.size() == 52000u * 2u,
                "movie0 frames=" + std::to_string(pcm.size() / 2));
      CHECK_MSG(hash ==
                    "6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c",
                "movie0 sha256=" + hash);
      CHECK(src.atEnd());
      std::cout << "  [source] T_EVENT_010_090 frames=" << pcm.size() / 2
                << " sha256=" << hash << "\n";
    }
  }

  // Movie 51 T_FAM_RULE_CUTIN has no audio track: open fails closed.
  {
    const std::string path = findMovie(dir, "T_FAM_RULE_CUTIN.mp4");
    CHECK_MSG(!path.empty(), "T_FAM_RULE_CUTIN.mp4 not found");
    if (!path.empty()) {
      Mp4Demuxer demux;
      CHECK_MSG(demux.openFile(path, &error), error);
      CHECK(!demux.audio().present);
      Mp4MovieAudioPcmSource src;
      error.clear();
      CHECK(!src.open(demux, &error));
      CHECK_MSG(error.find("no audio track") != std::string::npos,
                "error=" + error);
      CHECK_MSG(src.lastError() == error,
                "lastError='" + src.lastError() + "' error='" + error + "'");
      CHECK(!src.isOpen());
      CHECK(src.atEnd());
      std::cout << "  [no-audio] T_FAM_RULE_CUTIN: " << error << "\n";
    }
  }
}

// Sweeps every movie in DG_VIDEO_ORIGINAL_DIR (else DG_VIDEO_MOVIE_DIR)
// through the production Mp4MovieAudioPcmSource and compares the presented
// PCM byte-for-byte with the independent direct-decoder reference above,
// plus forward/backward/past-end seeks against the continuous reference PCM.
void testAllMoviesSourceSweep() {
  const char* origEnv = std::getenv("DG_VIDEO_ORIGINAL_DIR");
  const char* prepEnv = std::getenv("DG_VIDEO_MOVIE_DIR");
  std::string dir;
  const char* sourceKind = nullptr;
  if (origEnv != nullptr && origEnv[0] != '\0') {
    dir = origEnv;
    sourceKind = "originals";
  } else if (prepEnv != nullptr && prepEnv[0] != '\0') {
    dir = prepEnv;
    sourceKind = "prepared";
  }
  if (dir.empty()) {
    std::cout << "  [SKIP] all-movies sweep: no DG_VIDEO_ORIGINAL_DIR/"
                 "DG_VIDEO_MOVIE_DIR\n";
    return;
  }
  if (!dg::video::aacDecoderCompiled()) {
    std::cout << "  [SKIP] all-movies sweep: DG_VIDEO_ENABLE_AAC=OFF\n";
    return;
  }
  namespace fs = std::filesystem;
  std::error_code ec;
  if (!fs::is_directory(dir, ec)) {
    CHECK_MSG(false, "media dir missing: " + dir);
    return;
  }
  std::vector<fs::path> movies;
  for (const fs::directory_entry& entry :
       fs::recursive_directory_iterator(dir, ec)) {
    if (entry.is_regular_file(ec) && entry.path().extension() == ".mp4") {
      movies.push_back(entry.path());
    }
  }
  std::sort(movies.begin(), movies.end());
  CHECK_MSG(!movies.empty(), "no movies under " + dir);
  size_t withAudio = 0;
  size_t noAudio = 0;
  size_t failedMovies = 0;
  uint64_t totalFrames = 0;
  uint64_t totalAus = 0;
  for (const fs::path& path : movies) {
    const std::string rel = fs::relative(path, dir, ec).generic_string();
    const int failBefore = g_failures;
    Mp4Demuxer demux;
    std::string error;
    CHECK_MSG(demux.openFile(path.string(), &error), rel + ": " + error);
    if (!demux.isOpen()) {
      ++failedMovies;
      continue;
    }
    const auto& audio = demux.audio();
    Mp4MovieAudioPcmSource src;
    if (!audio.present) {
      ++noAudio;
      error.clear();
      CHECK_MSG(!src.open(demux, &error), rel + ": no-audio movie opened");
      CHECK_MSG(error.find("no audio track") != std::string::npos,
                rel + ": error=" + error);
      CHECK_MSG(!src.lastError().empty(),
                rel + ": lastError empty after no-audio open");
      CHECK(src.atEnd());
      if (g_failures != failBefore) ++failedMovies;
      continue;
    }
    ++withAudio;
    const ReferenceTrack ref = decodeReferenceTrack(demux);
    CHECK_MSG(ref.ok, rel + ": direct-decoder reference failed aus=" +
                          std::to_string(ref.accessUnits) + "/" +
                          std::to_string(demux.audioSamples().size()));
    if (!ref.ok) {
      ++failedMovies;
      continue;
    }
    totalFrames += ref.presentedFrames;
    totalAus += ref.accessUnits;
    CHECK_MSG(src.open(demux, &error), rel + ": " + error);
    if (!src.isOpen()) {
      ++failedMovies;
      continue;
    }
    CHECK_MSG(src.sampleRate() == ref.sampleRate,
              rel + ": sampleRate=" + std::to_string(src.sampleRate()));
    CHECK_MSG(src.channels() == ref.channels,
              rel + ": channels=" + std::to_string(src.channels()));
    CHECK_MSG(src.frameSize() == 1024u,
              rel + ": frameSize=" + std::to_string(src.frameSize()));
    CHECK_MSG(src.outputDelay() == ref.outputDelay,
              rel + ": outputDelay=" + std::to_string(src.outputDelay()) +
                  " want " + std::to_string(ref.outputDelay));
    CHECK_MSG(src.headTrimFrames() == ref.headTrimFrames,
              rel + ": headTrim=" + std::to_string(src.headTrimFrames()) +
                  " want " + std::to_string(ref.headTrimFrames));
    CHECK_MSG(src.totalPresentationFrames() == ref.presentedFrames,
              rel + ": presented=" +
                  std::to_string(src.totalPresentationFrames()) + " want " +
                  std::to_string(ref.presentedFrames));
    CHECK_MSG(src.accessUnitCount() == ref.accessUnits,
              rel + ": accessUnits=" + std::to_string(src.accessUnitCount()) +
                  " want " + std::to_string(ref.accessUnits));
    const std::vector<int16_t> pcm = readAll(src, 1024);
    CHECK_MSG(pcm.size() == ref.pcm.size(),
              rel + ": frames=" + std::to_string(pcm.size() / 2) + " want " +
                  std::to_string(ref.pcm.size() / 2));
    if (pcm.size() == ref.pcm.size()) {
      CHECK_MSG(std::memcmp(pcm.data(), ref.pcm.data(),
                            pcm.size() * sizeof(int16_t)) == 0,
                rel + ": full PCM differs from direct-decoder reference");
    }
    CHECK(src.atEnd());
    CHECK_MSG(src.stats().decodeErrors == 0,
              rel + ": decodeErrors=" + std::to_string(src.stats().decodeErrors));
    CHECK_MSG(src.stats().decodedAccessUnits == ref.accessUnits,
              rel + ": stats decodedAccessUnits=" +
                  std::to_string(src.stats().decodedAccessUnits));

    // Seek slices against the continuous reference PCM.
    const double dur = audio.durationSeconds;
    const uint64_t total = ref.presentedFrames;
    const double times[] = {0.137, dur * 0.5, dur > 0.5 ? dur - 0.5 : 0.0};
    for (double t : times) {
      CHECK_MSG(src.seekTo(t, &error),
                rel + ": seekTo(" + std::to_string(t) + "): " + error);
      uint64_t frame = static_cast<uint64_t>(std::llround(t * 48000.0));
      if (frame > total) frame = total;
      const size_t want =
          static_cast<size_t>(std::min<uint64_t>(total - frame, 2048));
      std::vector<int16_t> slice(want * 2);
      size_t gotFrames = 0;
      int guard = 0;
      while (gotFrames < want && guard++ < 64) {
        const size_t n = src.readPcm(
            slice.data() + gotFrames * 2,
            static_cast<uint32_t>(want - gotFrames));
        if (n == 0) break;
        gotFrames += n;
      }
      CHECK_MSG(gotFrames == want,
                rel + ": seek(" + std::to_string(t) + ") read " +
                    std::to_string(gotFrames) + " want " +
                    std::to_string(want));
      if (gotFrames == want && want > 0) {
        CHECK_MSG(std::memcmp(slice.data(), ref.pcm.data() + frame * 2,
                              want * 2 * sizeof(int16_t)) == 0,
                  rel + ": seek slice differs at t=" + std::to_string(t));
      }
    }
    // Backward then forward seek in the middle of the stream.
    if (total > 30000) {
      std::vector<int16_t> a(512 * 2);
      std::vector<int16_t> b(512 * 2);
      CHECK(src.seekTo(dur * 0.75, &error));
      (void)src.readPcm(a.data(), 512);
      CHECK(src.seekTo(dur * 0.25, &error));
      const size_t got = src.readPcm(b.data(), 512);
      const uint64_t f =
          static_cast<uint64_t>(std::llround(dur * 0.25 * 48000.0));
      CHECK(got == 512);
      if (got == 512 && f + 512 <= total) {
        CHECK_MSG(std::memcmp(b.data(), ref.pcm.data() + f * 2,
                              512 * 2 * sizeof(int16_t)) == 0,
                  rel + ": backward seek differs");
      }
    }
    // Past-end seek clamps and drains nothing.
    CHECK_MSG(src.seekTo(dur + 5.0, &error),
              rel + ": past-end seek: " + error);
    int16_t tail[16] = {0};
    CHECK(src.readPcm(tail, 8) == 0u);
    CHECK(src.atEnd());
    if (g_failures != failBefore) ++failedMovies;
  }
  CHECK_MSG(failedMovies == 0,
            "failed movies=" + std::to_string(failedMovies));
  std::cout << "  [all-movies] kind=" << sourceKind
            << " movies=" << movies.size() << " with_audio=" << withAudio
            << " no_audio=" << noAudio << " pcm_frames=" << totalFrames
            << " access_units=" << totalAus
            << " failed_movies=" << failedMovies << "\n";
}

// Loads the prepared uniform720 pack logo (movie_68 = T_PRERENDER_OP_EN):
// elst editMediaTime=1024 + decoder delay 1024 => head trim 2048, and the
// AUs run 400 frames short of the 1,946,000-frame presentation length, which
// must be zero-padded (decodeTrack contract) to the exact golden hash.
void testPreparedPack() {
  const char* env = std::getenv("DG_VIDEO_MOVIE_DIR");
  const std::string dir = env == nullptr ? std::string() : std::string(env);
  if (dir.empty()) {
    std::cout << "  [SKIP] DG_VIDEO_MOVIE_DIR not set\n";
    return;
  }
  if (!dg::video::aacDecoderCompiled()) {
    std::cout << "  [SKIP] DG_VIDEO_ENABLE_AAC=OFF\n";
    return;
  }
  namespace fs = std::filesystem;
  const std::string movie0Path = (fs::path(dir) / "movie_00.mp4").string();
  const std::string logoPath = (fs::path(dir) / "movie_68.mp4").string();
  std::string error;
  if (fs::is_regular_file(movie0Path)) {
    Mp4Demuxer demux;
    CHECK_MSG(demux.openFile(movie0Path, &error), error);
    if (demux.isOpen() && demux.audio().present) {
      Mp4MovieAudioPcmSource src;
      CHECK_MSG(src.open(demux, &error), error);
      CHECK(demux.audio().editMediaTime == 1024);
      CHECK(src.headTrimFrames() == 2048u);
      CHECK(src.totalPresentationFrames() == 52000u);
      const std::vector<int16_t> pcm = readAll(src);
      const std::string hash = sha256Pcm(pcm);
      CHECK_MSG(pcm.size() == 52000u * 2u,
                "prepared movie_00 frames=" + std::to_string(pcm.size() / 2));
      // Prepared movie_00 audio presentation PCM equals the original
      // T_EVENT_010_090 golden (edit list+decoder delay trim aligned).
      CHECK_MSG(hash ==
                    "6c723ebf7fe7876c11a4f5b6703c794f060a612ff1c6f816ec2f0ac79ae97a1c",
                "prepared movie_00 sha256=" + hash);
      std::cout << "  [prepared] movie_00 frames=" << pcm.size() / 2
                << " edit=1024 headTrim=2048 sha256=" << hash << "\n";
    }
  }
  if (fs::is_regular_file(logoPath)) {
    Mp4Demuxer demux;
    CHECK_MSG(demux.openFile(logoPath, &error), error);
    CHECK(demux.audio().present);
    Mp4MovieAudioPcmSource src;
    CHECK_MSG(src.open(demux, &error), error);
    CHECK(demux.audio().editMediaTime == 1024);
    CHECK(src.headTrimFrames() == 2048u);
    CHECK(src.totalPresentationFrames() == 1946000u);
    const std::vector<int16_t> pcm = readAll(src);
    const std::string hash = sha256Pcm(pcm);
    CHECK_MSG(pcm.size() == 1946000u * 2u,
              "prepared logo frames=" + std::to_string(pcm.size() / 2));
    CHECK_MSG(hash ==
                  "fc891522032e428b2ee8ee31fc8d114fe34ee27e375e842ee7cc820e09cfc4f4",
              "prepared logo sha256=" + hash);
    // Final 400 frames are the zero-padded encoder-padding gap.
    bool tailZero = true;
    for (size_t i = (1946000u - 400u) * 2u; i < pcm.size(); ++i) {
      if (pcm[i] != 0) tailZero = false;
    }
    CHECK(tailZero);
    CHECK(src.atEnd());
    std::cout << "  [prepared] movie_68 frames=" << pcm.size() / 2
              << " edit=1024 headTrim=2048 tail400Zero=" << tailZero
              << " sha256=" << hash << "\n";
  }
}

}  // namespace

int main() {
  std::cout << "dg_movie_audio_source_tests (fix05 Mp4MovieAudioPcmSource)\n";
  testContractErrors();
  testOriginalLogoAndMovies();
  testPreparedPack();
  testAllMoviesSourceSweep();
  std::cout << (g_failures == 0 ? "PASS " : "FAILED ") << g_checks
            << " checks, " << g_failures << " failures\n";
  return g_failures == 0 ? 0 : 1;
}
