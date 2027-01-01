// Host tests for the fix05 AAC-LC decoder wrapper + Mp4Demuxer audio sample
// accessors. Real-media tests are env-gated:
//   DG_VIDEO_ORIGINAL_DIR  recursive *.mp4 walk (85 original movies)
//   DG_VIDEO_MOVIE_DIR     prepared uniform720 pack (movie_*.mp4)
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <iostream>
#include <string>
#include <vector>

#include "aac_decoder.h"
#include "mp4_demuxer.h"
#include "ps4_video_test_support.h"

namespace {

using dg::video::AacDecodeStatus;
using dg::video::AacDecoder;
using dg::video::AacDecoderInfo;
using dg::video::Mp4Demuxer;
using dg::video::Mp4Sample;
using dg::video::aacDecoderCompiled;
using namespace dg::video::test;

uint64_t digestBytes(uint64_t hash, const void* data, size_t size) {
  const uint8_t* bytes = static_cast<const uint8_t*>(data);
  for (size_t i = 0; i < size; ++i) {
    hash ^= bytes[i];
    hash *= 1099511628211ULL;
  }
  return hash;
}

std::string hex64(uint64_t value) {
  static const char kHex[] = "0123456789abcdef";
  std::string out(16, '0');
  for (int i = 15; i >= 0; --i) {
    out[static_cast<size_t>(i)] = kHex[value & 0xfu];
    value >>= 4;
  }
  return out;
}

bool contains(const std::string& text, const char* needle) {
  return text.find(needle) != std::string::npos;
}

struct DecodedPcmSummary {
  bool ok = false;
  uint32_t accessUnits = 0;
  uint32_t decodeErrors = 0;
  uint64_t decodedFrames = 0;    // raw FDK output frames (incl. priming)
  uint32_t outputDelay = 0;
  uint32_t frameSize = 0;
  uint32_t sampleRate = 0;
  uint32_t channels = 0;
  uint64_t contentFrames = 0;    // after decoder delay + edit trim
  uint64_t presentedFrames = 0;  // clipped/padded to track duration
  uint64_t pcmHash = 1469598103934665603ULL;
  int peak = 0;
  double rms = 0.0;
  std::vector<int16_t> pcm;  // presented interleaved S16LE track PCM
};

// Decodes all AAC access units of an opened demuxer with the wrapper and
// applies the documented presentation trims:
//   discard outputDelay + audio().editMediaTime frames at the head, then keep
//   round(audio().durationSeconds * sampleRate) frames (zero-padding any
//   final encoder-padding gap that flush does not cover).
DecodedPcmSummary decodeTrack(const Mp4Demuxer& demux) {
  DecodedPcmSummary out;
  const auto& info = demux.audio();
  if (!info.present) return out;
  AacDecoder decoder;
  std::string error;
  if (!decoder.open(info.audioSpecificConfig, &error)) {
    std::cerr << "AAC open failed: " << error << "\n";
    return out;
  }
  const uint32_t channels = info.channels == 0 ? 2u : info.channels;
  std::vector<int16_t> raw;
  std::vector<int16_t> block(2048u * 8u);
  const uint32_t count = static_cast<uint32_t>(demux.audioSamples().size());
  for (uint32_t i = 0; i < count; ++i) {
    const uint8_t* data = nullptr;
    uint32_t size = 0;
    if (!demux.audioSampleData(i, &data, &size, &error)) {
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
    if (out.frameSize == 0) out.frameSize = st.frames;
    out.decodedFrames += st.frames;
    const size_t samples = static_cast<size_t>(st.frames) * channels;
    raw.insert(raw.end(), block.begin(), block.begin() + samples);
  }
  AacDecoderInfo decInfo = decoder.info();
  out.outputDelay = decInfo.outputDelay;
  out.sampleRate = decInfo.sampleRate != 0 ? decInfo.sampleRate : info.sampleRate;
  out.channels = decInfo.channels != 0 ? decInfo.channels : channels;
  if (out.frameSize == 0) out.frameSize = decInfo.frameSize;

  // Flush the decoder filterbank for any delayed tail (zero padding okay).
  if (count > 0 && out.decodeErrors == 0) {
    uint32_t flushed = 0;
    std::vector<int16_t> flushBlock(2048u * 8u);
    for (int i = 0; i < 16; ++i) {
      flushed = 0;
      if (!decoder.flush(flushBlock.data(), 2048u, 1, &flushed, &error)) break;
      if (flushed == 0) break;
      raw.insert(raw.end(), flushBlock.begin(),
                 flushBlock.begin() +
                     static_cast<size_t>(flushed) * out.channels);
    }
  }

  const uint64_t rawFrames = raw.size() / out.channels;
  const uint64_t headTrim =
      static_cast<uint64_t>(out.outputDelay) +
      static_cast<uint64_t>(info.editMediaTime > 0 ? info.editMediaTime : 0);
  const double durFrames =
      info.durationSeconds * static_cast<double>(out.sampleRate);
  const uint64_t targetFrames =
      durFrames > 0.0 ? static_cast<uint64_t>(std::llround(durFrames)) : 0;
  const uint64_t avail = rawFrames > headTrim ? rawFrames - headTrim : 0;
  out.contentFrames = avail;
  out.presentedFrames = targetFrames != 0 ? targetFrames : avail;
  out.pcm.assign(static_cast<size_t>(out.presentedFrames) * out.channels, 0);
  for (uint64_t i = 0; i < out.presentedFrames; ++i) {
    for (uint32_t c = 0; c < out.channels; ++c) {
      const uint64_t src = (headTrim + i) * out.channels + c;
      const int16_t sample = src < raw.size() ? raw[static_cast<size_t>(src)] : 0;
      out.pcm[static_cast<size_t>(i) * out.channels + c] = sample;
    }
  }
  double sumSq = 0.0;
  for (int16_t s : out.pcm) {
    const int a = s < 0 ? -static_cast<int>(s) : static_cast<int>(s);
    if (a > out.peak) out.peak = a;
    sumSq += static_cast<double>(s) * static_cast<double>(s);
  }
  out.rms = out.pcm.empty() ? 0.0 : std::sqrt(sumSq / out.pcm.size());
  out.pcmHash = digestBytes(1469598103934665603ULL, out.pcm.data(),
                            out.pcm.size() * sizeof(int16_t));
  out.ok = out.decodeErrors == 0 && out.accessUnits == count &&
           out.accessUnits > 0;
  return out;
}

}  // namespace

// Compiled-in contract: with DG_VIDEO_ENABLE_AAC=OFF the wrapper fails closed
// with a diagnostic; with it ON it opens a raw AAC-LC AudioSpecificConfig
// (48 kHz stereo = 0x11 0x90) and rejects malformed input cleanly.
void testPs4AacDecoderContract() {
  AacDecoder decoder;
  std::string error;
  if (!aacDecoderCompiled()) {
    CHECK(!decoder.open({0x11, 0x90}, &error));
    CHECK(contains(error, "not compiled"));
    CHECK(!decoder.isOpen());
    int16_t pcm[16] = {0};
    const AacDecodeStatus st = decoder.decodeAccessUnit(nullptr, 0, pcm, 4);
    CHECK(!st.ok);
    uint32_t flushed = 123;
    CHECK(!decoder.flush(pcm, 4, 1, &flushed, &error));
    CHECK(flushed == 0u);
    const AacDecoderInfo info = decoder.info();
    CHECK(info.sampleRate == 0u && info.frameSize == 0u);
    std::cout << "ps4_aac_decoder_contract: stub fail-closed (DG_VIDEO_ENABLE_AAC=OFF)\n";
    return;
  }

  CHECK(!decoder.open({}, &error));
  CHECK(!decoder.isOpen());
  // A truncated AudioSpecificConfig (object type 2 + sample rate index 3 =
  // 48 kHz, missing channel config bits) must be rejected.
  error.clear();
  CHECK(!decoder.open({0x10}, &error));
  CHECK(!error.empty());
  error.clear();
  CHECK(decoder.open({0x11, 0x90}, &error));
  CHECK_MSG(decoder.isOpen(), "open failed: " + error);
  int16_t pcm[2048] = {0};
  AacDecodeStatus st = decoder.decodeAccessUnit(nullptr, 0, pcm, 1728);
  CHECK(!st.ok);
  st = decoder.decodeAccessUnit(reinterpret_cast<const uint8_t*>("x"), 1,
                                nullptr, 1728);
  CHECK(!st.ok);
  // Garbage bytes are either rejected or produce a decode error, never crash.
  const uint8_t junk[8] = {0xff, 0xff, 0xff, 0xff, 0, 1, 2, 3};
  st = decoder.decodeAccessUnit(junk, sizeof(junk), pcm, 2048);
  CHECK(st.ok || !st.error.empty() || st.needMoreInput);
  decoder.close();
  CHECK(!decoder.isOpen());
  std::cout << "ps4_aac_decoder_contract: FDK-AAC wrapper compiles in; open/close/error paths OK\n";
}

// Env-gated real-media validation: walks DG_VIDEO_ORIGINAL_DIR (or
// DG_VIDEO_MOVIE_DIR) recursively and decodes every AAC track end to end.
void testPs4AacOriginalMovies() {
  if (!aacDecoderCompiled()) {
    std::cout << "ps4_aac_original_movies: skipped (DG_VIDEO_ENABLE_AAC=OFF)\n";
    return;
  }
  const char* origEnv = std::getenv("DG_VIDEO_ORIGINAL_DIR");
  const char* prepEnv = std::getenv("DG_VIDEO_MOVIE_DIR");
  const bool useOrig = origEnv != nullptr && origEnv[0] != '\0';
  const bool usePrep = !useOrig && prepEnv != nullptr && prepEnv[0] != '\0';
  if (!useOrig && !usePrep) {
    std::cout << "ps4_aac_original_movies: skipped (no DG_VIDEO_*_DIR)\n";
    return;
  }
  namespace fs = std::filesystem;
  const auto start = std::chrono::steady_clock::now();
  std::error_code ec;
  const fs::path dir(useOrig ? origEnv : prepEnv);
  CHECK_MSG(fs::is_directory(dir, ec),
            std::string("media dir is not a directory: ") + dir.string());
  if (!fs::is_directory(dir, ec)) return;
  std::vector<fs::path> movies;
  for (const fs::directory_entry& entry :
       fs::recursive_directory_iterator(dir, ec)) {
    if (entry.is_regular_file(ec) && entry.path().extension() == ".mp4") {
      movies.push_back(entry.path());
    }
  }
  std::sort(movies.begin(), movies.end());
  CHECK(!movies.empty());

  size_t withAudio = 0;
  size_t withoutAudio = 0;
  size_t failed = 0;
  size_t nonLc = 0;
  uint64_t totalAccessUnits = 0;
  uint64_t totalPresentedFrames = 0;
  uint64_t overallHash = 1469598103934665603ULL;
  bool haveLogoRef = false;
  uint64_t logoHash = 0;
  uint64_t logoFrames = 0;

  for (const fs::path& path : movies) {
    std::error_code relEc;
    const std::string rel = fs::relative(path, dir, relEc).generic_string();
    const int failuresBefore = g_failures;
    Mp4Demuxer demux;
    std::string error;
    const bool opened = demux.openFile(path.string(), &error);
    CHECK_MSG(opened, rel + ": " + error);
    if (!opened) {
      ++failed;
      continue;
    }
    const auto& audio = demux.audio();
    if (!audio.present) {
      ++withoutAudio;
      CHECK(demux.audioSamples().empty());
      CHECK(!demux.audioSampleData(0, nullptr, nullptr, &error));
      std::cout << "aac-movie: " << rel << " no-audio-track OK\n";
      continue;
    }
    ++withAudio;
    CHECK_MSG(audio.aacLc, rel + ": not AAC-LC (codec=" + audio.codec + ")");
    if (!audio.aacLc) ++nonLc;
    CHECK_MSG(audio.sampleRate == 48000u,
              rel + ": sampleRate=" + std::to_string(audio.sampleRate));
    CHECK_MSG(audio.channels == 2u,
              rel + ": channels=" + std::to_string(audio.channels));
    CHECK_MSG(!audio.audioSpecificConfig.empty(),
              rel + ": empty AudioSpecificConfig");
    CHECK_MSG(audio.sampleCount == demux.audioSamples().size(),
              rel + ": audio sampleCount mismatch");
    CHECK_MSG(audio.sampleCount > 0u, rel + ": zero audio samples");

    // Accessor bounds + monotonic DTS sanity on the audio sample table.
    const uint8_t* sdata = nullptr;
    uint32_t ssize = 0;
    CHECK(demux.audioSampleData(0, &sdata, &ssize, &error));
    CHECK(sdata != nullptr && ssize > 0u);
    const uint32_t firstSampleSize = ssize;
    CHECK(!demux.audioSampleData(audio.sampleCount, &sdata, &ssize, &error));
    CHECK(!demux.audioSampleData(0, nullptr, &ssize, &error));
    std::vector<uint8_t> sampleBytes;
    CHECK(demux.readAudioSample(0, &sampleBytes, &error));
    CHECK(sampleBytes.size() == firstSampleSize);
    CHECK_NEAR(demux.audioDtsSeconds(0), 0.0,
               static_cast<double>(audio.editMediaTime) /
                   static_cast<double>(audio.timescale) + 1e-6);

    const DecodedPcmSummary summary = decodeTrack(demux);
    CHECK_MSG(summary.ok,
              rel + ": decode errors=" + std::to_string(summary.decodeErrors) +
                  " accessUnits=" + std::to_string(summary.accessUnits) +
                  "/" + std::to_string(audio.sampleCount));
    CHECK_MSG(summary.frameSize == 1024u,
              rel + ": frameSize=" + std::to_string(summary.frameSize));
    CHECK_MSG(summary.outputDelay > 0u, rel + ": outputDelay=0");
    CHECK(summary.pcm.size() ==
          static_cast<size_t>(summary.presentedFrames) * audio.channels);
    const double durFrames =
        audio.durationSeconds * static_cast<double>(audio.sampleRate);
    CHECK_MSG(summary.presentedFrames ==
                  static_cast<uint64_t>(std::llround(durFrames)),
              rel + ": presented frames != duration");
    // Some event movies carry intentionally silent AAC tracks (verified with
    // ffmpeg), so only the boot logos are required to be audible; every logo
    // must produce non-silent PCM.
    if (useOrig && path.filename().string().rfind("T_PRERENDER_OP_", 0) == 0) {
      CHECK_MSG(summary.peak > 0,
                rel + ": boot logo decoded PCM is silent (peak=0)");
    }

    totalAccessUnits += summary.accessUnits;
    totalPresentedFrames += summary.presentedFrames;
    overallHash = digestBytes(overallHash, summary.pcm.data(),
                              summary.pcm.size() * sizeof(int16_t));

    // The three boot logos carry identical audio (agent-12: ffmpeg PCM sha
    // 4a828b2f... for EN/JP/SC). FDK output must agree across variants.
    const std::string base = path.filename().string();
    if (useOrig && base.rfind("T_PRERENDER_OP_", 0) == 0) {
      if (!haveLogoRef) {
        haveLogoRef = true;
        logoHash = summary.pcmHash;
        logoFrames = summary.presentedFrames;
      } else {
        CHECK_MSG(summary.pcmHash == logoHash,
                  base + ": logo PCM hash differs from first logo variant");
        CHECK(summary.presentedFrames == logoFrames);
      }
      CHECK_MSG(summary.presentedFrames == 1946000u,
                base + ": expected 1946000 PCM frames, got " +
                    std::to_string(summary.presentedFrames));
    }

    if (g_failures != failuresBefore) ++failed;
    std::cout << "aac-movie: " << rel << " " << audio.codec << " "
              << audio.sampleRate << "/" << audio.channels
              << " aus=" << summary.accessUnits
              << " dur_frames=" << summary.presentedFrames
              << " delay=" << summary.outputDelay
              << " edit=" << audio.editMediaTime
              << " peak=" << summary.peak
              << " rms=" << static_cast<int>(std::llround(summary.rms))
              << " hash64=" << hex64(summary.pcmHash)
              << (g_failures == failuresBefore ? " OK" : " FAIL") << "\n";
  }

  const auto elapsedMs =
      std::chrono::duration_cast<std::chrono::milliseconds>(
          std::chrono::steady_clock::now() - start)
          .count();
  std::cout << (useOrig ? "aac-original-movies" : "aac-prepared-movies")
            << ": movies=" << movies.size() << " with_audio=" << withAudio
            << " without_audio=" << withoutAudio << " non_lc=" << nonLc
            << " failed=" << failed << " access_units=" << totalAccessUnits
            << " pcm_frames=" << totalPresentedFrames
            << " hash64=" << hex64(overallHash)
            << " elapsed_ms=" << elapsedMs << "\n";
  if (useOrig) {
    // The originals contain exactly one movie without an audio track
    // (T_FAM_RULE_CUTIN.mp4); all others are AAC-LC 48 kHz stereo.
    CHECK(withAudio == 84u);
    CHECK(withoutAudio == 1u);
    CHECK(nonLc == 0u);
  }
  CHECK(failed == 0u);
}
