// Host tests for the fix05 AAC-LC decoder wrapper + Mp4Demuxer audio sample
// accessors. Real-media tests are env-gated:
//   DG_VIDEO_ORIGINAL_DIR  recursive *.mp4 walk (85 original movies)
//   DG_VIDEO_MOVIE_DIR     prepared uniform720 pack (movie_*.mp4)
#include <algorithm>
#include <chrono>
#include <cmath>
#include <cstdint>
#include <cstdlib>
#include <cstring>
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

  // Raw AAC-LC has no delayed tail beyond decodeAccessUnit output: FDK's
  // AACDEC_FLUSH returns zero frames forever, so flush() is a validated no-op
  // (0 frames written) and nothing is appended here.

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
  // flush() is a validated no-op: raw AAC-LC is fully emitted by
  // decodeAccessUnit, while FDK's AACDEC_FLUSH returns AAC_DEC_OK with
  // all-zero frames forever instead of ever reporting end-of-stream.
  {
    uint32_t flushFrames = 99;
    std::vector<int16_t> flushPcm(2048u * 2u, 0);
    CHECK(decoder.flush(flushPcm.data(), 2048u, 1, &flushFrames, &error));
    CHECK(flushFrames == 0u);
  }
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

// Wrapper edge contracts (review defects D1/D2/D3/M1):
//   D1 fdkErrorString names real FDK AAC_DEC_* codes;
//   D2 a split / truncated access unit reports needMoreInput and completes
//      bit-exactly when the remaining bytes arrive;
//   D3 a too-small pcmOut buffer is rejected before consuming the AU;
//   M1 info() reports rate/channels/polling delay right after open().
void testPs4AacEdgeContracts() {
  if (!aacDecoderCompiled()) {
    std::cout << "ps4_aac_edge_contracts: skipped (DG_VIDEO_ENABLE_AAC=OFF)\n";
    return;
  }
  // M1: info() is populated from the AudioSpecificConfig at open().
  {
    AacDecoder decoder;
    std::string error;
    CHECK(decoder.open({0x11, 0x90}, &error));
    const AacDecoderInfo info = decoder.info();
    CHECK_MSG(info.sampleRate == 48000u,
              "sampleRate=" + std::to_string(info.sampleRate));
    CHECK_MSG(info.channels == 2u,
              "channels=" + std::to_string(info.channels));
    CHECK_MSG(info.frameSize == 1024u,
              "frameSize=" + std::to_string(info.frameSize));
    CHECK_MSG(info.outputDelay == 1024u,
              "outputDelay=" + std::to_string(info.outputDelay));
    // D1: a rejected AudioSpecificConfig reports the real FDK code name.
    error.clear();
    CHECK(!decoder.open({0x10}, &error));
    CHECK_MSG(error.find("aacDecoder_ConfigRaw failed: AAC_DEC_") !=
                  std::string::npos,
              "error=" + error);
    CHECK(error.find("AAC_DEC_ERROR_") == std::string::npos);
    std::cout << "ps4_aac_edge_contracts: info=" << info.sampleRate << "/"
              << info.channels << " frameSize=" << info.frameSize
              << " delay=" << info.outputDelay << " invalid-asc='" << error
              << "'\n";
  }
  // Find a real movie with an AAC track (prefer an original boot logo).
  namespace fs = std::filesystem;
  std::error_code ec;
  std::string moviePath;
  const char* origEnv = std::getenv("DG_VIDEO_ORIGINAL_DIR");
  const char* prepEnv = std::getenv("DG_VIDEO_MOVIE_DIR");
  if (origEnv != nullptr && origEnv[0] != '\0' && fs::is_directory(origEnv, ec)) {
    for (const fs::directory_entry& entry :
         fs::recursive_directory_iterator(origEnv, ec)) {
      if (entry.is_regular_file(ec) &&
          entry.path().filename() == "T_PRERENDER_OP_EN.mp4") {
        moviePath = entry.path().string();
        break;
      }
    }
  }
  if (moviePath.empty() && prepEnv != nullptr && prepEnv[0] != '\0' &&
      fs::is_directory(prepEnv, ec)) {
    const fs::path candidate = fs::path(prepEnv) / "movie_68.mp4";
    if (fs::is_regular_file(candidate, ec)) moviePath = candidate.string();
  }
  if (moviePath.empty()) {
    std::cout << "ps4_aac_edge_contracts: media edge cases skipped "
                 "(set DG_VIDEO_ORIGINAL_DIR or DG_VIDEO_MOVIE_DIR)\n";
    return;
  }
  Mp4Demuxer demux;
  std::string error;
  CHECK_MSG(demux.openFile(moviePath, &error), moviePath + ": " + error);
  if (!demux.isOpen()) return;
  const auto& audio = demux.audio();
  const auto& samples = demux.audioSamples();
  CHECK(audio.present);
  CHECK(samples.size() >= 8u);
  if (!audio.present || samples.size() < 8u) return;

  std::vector<uint8_t> asc = audio.audioSpecificConfig;
  const uint32_t channels = audio.channels == 0 ? 2u : audio.channels;
  const size_t frameSamples = static_cast<size_t>(1024u * channels);
  // Reference: continuous decode of AUs 0..7.
  std::vector<std::vector<int16_t>> reference(8);
  {
    AacDecoder ref;
    CHECK_MSG(ref.open(asc, &error), error);
    std::vector<int16_t> pcm(2048u * 8u, 0);
    for (uint32_t i = 0; i < 8; ++i) {
      const uint8_t* data = nullptr;
      uint32_t size = 0;
      CHECK(demux.audioSampleData(i, &data, &size, &error));
      const AacDecodeStatus st =
          ref.decodeAccessUnit(data, size, pcm.data(), 2048u);
      CHECK_MSG(st.ok, "ref AU " + std::to_string(i) + ": " + st.error);
      CHECK(st.frames == 1024u);
      CHECK(st.sampleRate == 48000u);
      CHECK(st.channels == channels);
      reference[i].assign(pcm.begin(), pcm.begin() + frameSamples);
    }
  }
  auto samePcm = [&](const std::vector<int16_t>& got,
                     const std::vector<int16_t>& want) {
    if (got.size() != want.size()) return false;
    return std::memcmp(got.data(), want.data(),
                       want.size() * sizeof(int16_t)) == 0;
  };

  // D3: a too-small output buffer must not consume or drop the AU.
  {
    AacDecoder dec;
    CHECK_MSG(dec.open(asc, &error), error);
    std::vector<int16_t> pcm(2048u * 8u, 0);
    for (uint32_t i = 0; i < 5; ++i) {
      const uint8_t* data = nullptr;
      uint32_t size = 0;
      CHECK(demux.audioSampleData(i, &data, &size, &error));
      CHECK(dec.decodeAccessUnit(data, size, pcm.data(), 2048u).ok);
    }
    const uint8_t* data = nullptr;
    uint32_t size = 0;
    CHECK(demux.audioSampleData(5, &data, &size, &error));
    AacDecodeStatus st = dec.decodeAccessUnit(data, size, pcm.data(), 512u);
    CHECK(!st.ok);
    CHECK(st.frames == 0u);
    CHECK(!st.needMoreInput);
    CHECK_MSG(st.error.find("output buffer too small") != std::string::npos,
              "error=" + st.error);
    std::fill(pcm.begin(), pcm.end(), 0);
    st = dec.decodeAccessUnit(data, size, pcm.data(), 2048u);
    CHECK_MSG(st.ok, "AU 5 after small-buffer reject: " + st.error);
    CHECK(st.frames == 1024u);
    const std::vector<int16_t> got(pcm.begin(), pcm.begin() + frameSamples);
    CHECK_MSG(samePcm(got, reference[5]),
              "AU 5 PCM shifted/dropped after small-buffer reject");
    std::cout << "ps4_aac_edge_contracts: D3 small-buffer reject keeps AU 5 "
                 "bit-exact\n";
  }

  // D2: split AU into 2 and 3 pieces; truncated AU via remainder call.
  {
    AacDecoder dec;
    CHECK_MSG(dec.open(asc, &error), error);
    std::vector<int16_t> pcm(2048u * 8u, 0);
    for (uint32_t i = 0; i < 5; ++i) {
      const uint8_t* data = nullptr;
      uint32_t size = 0;
      CHECK(demux.audioSampleData(i, &data, &size, &error));
      CHECK(dec.decodeAccessUnit(data, size, pcm.data(), 2048u).ok);
    }
    // AU 5 split in two halves.
    std::vector<uint8_t> au;
    CHECK(demux.readAudioSample(5, &au, &error));
    CHECK(au.size() > 2u);
    const uint32_t half = static_cast<uint32_t>(au.size() / 2u);
    AacDecodeStatus st =
        dec.decodeAccessUnit(au.data(), half, pcm.data(), 2048u);
    CHECK(!st.ok);
    CHECK(st.needMoreInput);
    CHECK(st.frames == 0u);
    std::fill(pcm.begin(), pcm.end(), 0);
    st = dec.decodeAccessUnit(au.data() + half, static_cast<uint32_t>(au.size()) - half,
                              pcm.data(), 2048u);
    CHECK_MSG(st.ok, "split AU 5 second half: " + st.error);
    CHECK(st.frames == 1024u);
    CHECK_MSG(samePcm(std::vector<int16_t>(pcm.begin(), pcm.begin() + frameSamples),
                      reference[5]),
              "split AU 5 PCM differs from continuous decode");
    // AU 6 split in three pieces (third piece is the tail).
    std::vector<uint8_t> au6;
    CHECK(demux.readAudioSample(6, &au6, &error));
    CHECK(au6.size() > 3u);
    const uint32_t third = static_cast<uint32_t>(au6.size() / 3u);
    st = dec.decodeAccessUnit(au6.data(), third, pcm.data(), 2048u);
    CHECK(!st.ok && st.needMoreInput && st.frames == 0u);
    st = dec.decodeAccessUnit(au6.data() + third, third, pcm.data(), 2048u);
    CHECK(!st.ok && st.needMoreInput && st.frames == 0u);
    std::fill(pcm.begin(), pcm.end(), 0);
    st = dec.decodeAccessUnit(au6.data() + 2u * third,
                              static_cast<uint32_t>(au6.size()) - 2u * third,
                              pcm.data(), 2048u);
    CHECK_MSG(st.ok, "3-way split AU 6 tail: " + st.error);
    CHECK(st.frames == 1024u);
    CHECK_MSG(samePcm(std::vector<int16_t>(pcm.begin(), pcm.begin() + frameSamples),
                      reference[6]),
              "3-way split AU 6 PCM differs from continuous decode");
    // Decoder continues normally with AU 7 after the split AUs.
    const uint8_t* data7 = nullptr;
    uint32_t size7 = 0;
    CHECK(demux.audioSampleData(7, &data7, &size7, &error));
    std::fill(pcm.begin(), pcm.end(), 0);
    st = dec.decodeAccessUnit(data7, size7, pcm.data(), 2048u);
    CHECK_MSG(st.ok, "AU 7 after split AUs: " + st.error);
    CHECK(st.frames == 1024u);
    CHECK_MSG(samePcm(std::vector<int16_t>(pcm.begin(), pcm.begin() + frameSamples),
                      reference[7]),
              "AU 7 PCM differs after split-AU recovery");
    std::cout << "ps4_aac_edge_contracts: D2 2-way/3-way split AUs recovered "
                 "bit-exactly (AU5/6/7)\n";
  }
}

// Round 2 helper a34 regression: one corrupt/truncated access unit must not
// poison the following valid access units. Before the fix, a failed decode was
// always buffered as an "incomplete AU"; every following complete AU was then
// appended to that pending buffer, failed, and was reported needMoreInput
// (not ok, not a hard error) until the 16-piece/32 KiB budget dropped up to 15
// valid AUs plus the triggering AU. The wrapper now retries this call's bytes
// alone from the replayed history when the combined bytes fail, discards the
// corrupt pending bytes (discardedPending=true), and falls back to fresh-AU
// handling when the pending budget is exhausted, so valid AUs decode
// bit-exactly against a reference decoder with the corrupt AU skipped.
void testPs4AacCorruptResync() {
  if (!aacDecoderCompiled()) {
    std::cout << "ps4_aac_corrupt_resync: skipped (DG_VIDEO_ENABLE_AAC=OFF)\n";
    return;
  }
  namespace fs = std::filesystem;
  std::error_code ec;
  std::string moviePath;
  const char* origEnv = std::getenv("DG_VIDEO_ORIGINAL_DIR");
  const char* prepEnv = std::getenv("DG_VIDEO_MOVIE_DIR");
  if (origEnv != nullptr && origEnv[0] != '\0' && fs::is_directory(origEnv, ec)) {
    for (const fs::directory_entry& entry :
         fs::recursive_directory_iterator(origEnv, ec)) {
      if (entry.is_regular_file(ec) &&
          entry.path().filename() == "T_PRERENDER_OP_EN.mp4") {
        moviePath = entry.path().string();
        break;
      }
    }
  }
  if (moviePath.empty() && prepEnv != nullptr && prepEnv[0] != '\0' &&
      fs::is_directory(prepEnv, ec)) {
    const fs::path candidate = fs::path(prepEnv) / "movie_68.mp4";
    if (fs::is_regular_file(candidate, ec)) moviePath = candidate.string();
  }
  if (moviePath.empty()) {
    std::cout << "ps4_aac_corrupt_resync: skipped "
                 "(set DG_VIDEO_ORIGINAL_DIR or DG_VIDEO_MOVIE_DIR)\n";
    return;
  }
  Mp4Demuxer demux;
  std::string error;
  CHECK_MSG(demux.openFile(moviePath, &error), moviePath + ": " + error);
  if (!demux.isOpen()) return;
  const auto& audio = demux.audio();
  CHECK(audio.present);
  CHECK(demux.audioSamples().size() >= 12u);
  if (!audio.present || demux.audioSamples().size() < 12u) return;

  const std::vector<uint8_t> asc = audio.audioSpecificConfig;
  const uint32_t channels = audio.channels == 0 ? 2u : audio.channels;
  const size_t frameSamples = static_cast<size_t>(1024u * channels);
  std::vector<std::vector<uint8_t>> aus(12);
  for (uint32_t i = 0; i < 12u; ++i) {
    CHECK_MSG(demux.readAudioSample(i, &aus[i], &error),
              "AU " + std::to_string(i) + ": " + error);
    CHECK(!aus[i].empty());
  }
  auto samePcm = [](const std::vector<int16_t>& got,
                    const std::vector<int16_t>& want) {
    if (got.size() != want.size() || want.empty()) return false;
    return std::memcmp(got.data(), want.data(),
                       want.size() * sizeof(int16_t)) == 0;
  };
  auto decodeOne = [&](AacDecoder& dec, const uint8_t* data, uint32_t size,
                       std::vector<int16_t>* outPcm) {
    std::vector<int16_t> pcm(2048u * 8u, 0);
    const AacDecodeStatus st =
        dec.decodeAccessUnit(data, size, pcm.data(), 2048u);
    if (outPcm != nullptr) {
      outPcm->assign(pcm.begin(), pcm.begin() + frameSamples);
    }
    return st;
  };
  auto expectIncomplete = [&](const AacDecodeStatus& st, const std::string& what) {
    CHECK_MSG(!st.ok, what + " unexpectedly decoded ok");
    CHECK_MSG(st.needMoreInput, what + " must report needMoreInput");
    CHECK_MSG(st.frames == 0u, what + " must not emit frames");
    CHECK_MSG(!st.discardedPending, what + " must not set discardedPending");
    CHECK_MSG(contains(st.error, "incomplete access unit"),
              what + " error=" + st.error);
  };
  // Reference: continuous decode of AU0..3, skip AU4, then decode AU5..11.
  // The skip decoder has the same FDK overlap state as a decoder that dropped
  // corrupt AU4, so this is the bit-exact oracle for the resync frames.
  std::vector<std::vector<int16_t>> skipRef(12);
  {
    AacDecoder ref;
    CHECK_MSG(ref.open(asc, &error), error);
    for (uint32_t i = 0; i < 4u; ++i) {
      const AacDecodeStatus st = decodeOne(ref, aus[i].data(),
                                           static_cast<uint32_t>(aus[i].size()),
                                           &skipRef[i]);
      CHECK_MSG(st.ok, "skip-ref AU " + std::to_string(i) + ": " + st.error);
      CHECK(!st.discardedPending);
    }
    for (uint32_t i = 5u; i < 12u; ++i) {
      const AacDecodeStatus st = decodeOne(ref, aus[i].data(),
                                           static_cast<uint32_t>(aus[i].size()),
                                           &skipRef[i]);
      CHECK_MSG(st.ok, "skip-ref AU " + std::to_string(i) + ": " + st.error);
      CHECK(st.frames == 1024u);
      CHECK(!st.discardedPending);
    }
  }

  // A: corrupt AU4 (bit flips) followed by valid AU5..11: AU5 must resync
  // (discardedPending) and every following AU must decode bit-exactly.
  {
    AacDecoder dec;
    CHECK_MSG(dec.open(asc, &error), error);
    for (uint32_t i = 0; i < 4u; ++i) {
      const AacDecodeStatus st = decodeOne(dec, aus[i].data(),
                                           static_cast<uint32_t>(aus[i].size()),
                                           nullptr);
      CHECK_MSG(st.ok, "A pre AU " + std::to_string(i) + ": " + st.error);
    }
    std::vector<uint8_t> bad = aus[4];
    for (size_t k = 0; k < bad.size(); k += 17u) bad[k] ^= 0xA5u;
    AacDecodeStatus st =
        decodeOne(dec, bad.data(), static_cast<uint32_t>(bad.size()), nullptr);
    expectIncomplete(st, "A corrupt AU4");
    for (uint32_t i = 5u; i < 12u; ++i) {
      std::vector<int16_t> pcm;
      st = decodeOne(dec, aus[i].data(), static_cast<uint32_t>(aus[i].size()),
                     &pcm);
      CHECK_MSG(st.ok, "A AU " + std::to_string(i) + " after corrupt AU4: " +
                           st.error);
      CHECK(st.frames == 1024u);
      CHECK_MSG(st.discardedPending == (i == 5u),
                "A AU " + std::to_string(i) + " discardedPending=" +
                    std::to_string(st.discardedPending));
      CHECK_MSG(samePcm(pcm, skipRef[i]),
                "A AU " + std::to_string(i) + " PCM differs from skip-AU4 ref");
    }
    std::cout << "ps4_aac_corrupt_resync: A corrupt AU4 -> AU5..11 all ok "
                 "bit-exact (resync at AU5)\n";
  }

  // B: truncated AU4 (80% of bytes) followed by valid AU5/AU6.
  {
    AacDecoder dec;
    CHECK_MSG(dec.open(asc, &error), error);
    for (uint32_t i = 0; i < 4u; ++i) {
      CHECK(decodeOne(dec, aus[i].data(), static_cast<uint32_t>(aus[i].size()),
                      nullptr).ok);
    }
    const uint32_t cut = static_cast<uint32_t>(aus[4].size() * 4u / 5u);
    AacDecodeStatus st = decodeOne(dec, aus[4].data(), cut, nullptr);
    expectIncomplete(st, "B truncated AU4");
    for (uint32_t i = 5u; i <= 6u; ++i) {
      std::vector<int16_t> pcm;
      st = decodeOne(dec, aus[i].data(), static_cast<uint32_t>(aus[i].size()),
                     &pcm);
      CHECK_MSG(st.ok, "B AU " + std::to_string(i) + ": " + st.error);
      CHECK_MSG(st.discardedPending == (i == 5u),
                "B AU " + std::to_string(i) + " discardedPending");
      CHECK_MSG(samePcm(pcm, skipRef[i]), "B AU " + std::to_string(i) + " PCM");
    }
    std::cout << "ps4_aac_corrupt_resync: B truncated AU4 -> AU5/AU6 ok "
                 "bit-exact\n";
  }

  // C: valid AU4 with trailing garbage zeros (1 / 1000 / 30000 bytes) is a
  // corrupt AU under FDK's exact-packet contract; AU5/AU6 must still decode.
  for (uint32_t pad : {1u, 1000u, 30000u}) {
    AacDecoder dec;
    CHECK_MSG(dec.open(asc, &error), error);
    for (uint32_t i = 0; i < 4u; ++i) {
      CHECK(decodeOne(dec, aus[i].data(), static_cast<uint32_t>(aus[i].size()),
                      nullptr).ok);
    }
    std::vector<uint8_t> big = aus[4];
    big.resize(big.size() + pad, 0);
    AacDecodeStatus st =
        decodeOne(dec, big.data(), static_cast<uint32_t>(big.size()), nullptr);
    expectIncomplete(st, "C AU4+" + std::to_string(pad) + " zeros");
    std::vector<int16_t> pcm5;
    st = decodeOne(dec, aus[5].data(), static_cast<uint32_t>(aus[5].size()),
                   &pcm5);
    CHECK_MSG(st.ok, "C AU5 after AU4+" + std::to_string(pad) + " zeros: " +
                         st.error);
    CHECK(st.discardedPending);
    CHECK_MSG(samePcm(pcm5, skipRef[5]),
              "C AU5 PCM after AU4+" + std::to_string(pad) + " zeros");
    std::vector<int16_t> pcm6;
    st = decodeOne(dec, aus[6].data(), static_cast<uint32_t>(aus[6].size()),
                   &pcm6);
    CHECK_MSG(st.ok, "C AU6 after AU4+" + std::to_string(pad) + " zeros: " +
                         st.error);
    CHECK(!st.discardedPending);
    CHECK_MSG(samePcm(pcm6, skipRef[6]),
              "C AU6 PCM after AU4+" + std::to_string(pad) + " zeros");
  }
  std::cout << "ps4_aac_corrupt_resync: C AU4+zeros(1/1000/30000) -> "
               "AU5/AU6 ok bit-exact\n";

  // D: pending piece budget (16 pieces) exhausted, then valid AU5: the valid
  // AU must not be dropped by the budget check.
  {
    AacDecoder dec;
    CHECK_MSG(dec.open(asc, &error), error);
    for (uint32_t i = 0; i < 4u; ++i) {
      CHECK(decodeOne(dec, aus[i].data(), static_cast<uint32_t>(aus[i].size()),
                      nullptr).ok);
    }
    std::vector<uint8_t> bad = aus[4];
    for (size_t k = 0; k < bad.size(); k += 17u) bad[k] ^= 0xA5u;
    AacDecodeStatus st =
        decodeOne(dec, bad.data(), static_cast<uint32_t>(bad.size()), nullptr);
    expectIncomplete(st, "D bad piece 1");
    const std::vector<uint8_t> junk(100u, 0xFFu);
    for (uint32_t k = 0; k < 15u; ++k) {
      st = decodeOne(dec, junk.data(), static_cast<uint32_t>(junk.size()),
                     nullptr);
      expectIncomplete(st, "D junk piece " + std::to_string(k + 2u));
    }
    std::vector<int16_t> pcm5;
    st = decodeOne(dec, aus[5].data(), static_cast<uint32_t>(aus[5].size()),
                   &pcm5);
    CHECK_MSG(st.ok, "D AU5 after 16 pending pieces: " + st.error);
    CHECK_MSG(st.discardedPending, "D AU5 must report discardedPending");
    CHECK_MSG(samePcm(pcm5, skipRef[5]), "D AU5 PCM");
    std::vector<int16_t> pcm6;
    st = decodeOne(dec, aus[6].data(), static_cast<uint32_t>(aus[6].size()),
                   &pcm6);
    CHECK_MSG(st.ok, "D AU6 after resync: " + st.error);
    CHECK(!st.discardedPending);
    CHECK_MSG(samePcm(pcm6, skipRef[6]), "D AU6 PCM");
    std::cout << "ps4_aac_corrupt_resync: D 16-piece budget exhaustion -> "
                 "AU5 resync ok, AU6 ok\n";
  }

  // E: pending byte budget (32 KiB) exhausted, then valid AU5.
  {
    AacDecoder dec;
    CHECK_MSG(dec.open(asc, &error), error);
    for (uint32_t i = 0; i < 4u; ++i) {
      CHECK(decodeOne(dec, aus[i].data(), static_cast<uint32_t>(aus[i].size()),
                      nullptr).ok);
    }
    std::vector<uint8_t> bad = aus[4];
    for (size_t k = 0; k < bad.size(); k += 17u) bad[k] ^= 0xA5u;
    expectIncomplete(decodeOne(dec, bad.data(),
                               static_cast<uint32_t>(bad.size()), nullptr),
                     "E bad AU4");
    // 32000 bytes fits the single-call limit (<= 32768) but combined with the
    // pending 1055-byte AU exceeds kMaxPendingBytes: the old pending is
    // abandoned and these bytes become the new pending candidate.
    std::vector<uint8_t> zeros(32000u, 0);
    expectIncomplete(decodeOne(dec, zeros.data(),
                               static_cast<uint32_t>(zeros.size()), nullptr),
                     "E 32000 zero bytes");
    std::vector<int16_t> pcm5;
    AacDecodeStatus st =
        decodeOne(dec, aus[5].data(), static_cast<uint32_t>(aus[5].size()),
                  &pcm5);
    CHECK_MSG(st.ok, "E AU5 after byte-budget exhaustion: " + st.error);
    CHECK_MSG(st.discardedPending, "E AU5 must report discardedPending");
    CHECK_MSG(samePcm(pcm5, skipRef[5]), "E AU5 PCM");
    std::vector<int16_t> pcm6;
    st = decodeOne(dec, aus[6].data(), static_cast<uint32_t>(aus[6].size()),
                   &pcm6);
    CHECK_MSG(st.ok, "E AU6 after resync: " + st.error);
    CHECK(!st.discardedPending);
    CHECK_MSG(samePcm(pcm6, skipRef[6]), "E AU6 PCM");
    std::cout << "ps4_aac_corrupt_resync: E 32KiB byte budget exhaustion -> "
                 "AU5 resync ok, AU6 ok\n";
  }

  // F: after resync the history/replay state is consistent: a subsequent split
  // AU6 still recovers bit-exactly, and AU7 continues normally.
  {
    AacDecoder dec;
    CHECK_MSG(dec.open(asc, &error), error);
    for (uint32_t i = 0; i < 4u; ++i) {
      CHECK(decodeOne(dec, aus[i].data(), static_cast<uint32_t>(aus[i].size()),
                      nullptr).ok);
    }
    std::vector<uint8_t> bad = aus[4];
    for (size_t k = 0; k < bad.size(); k += 17u) bad[k] ^= 0xA5u;
    expectIncomplete(decodeOne(dec, bad.data(),
                               static_cast<uint32_t>(bad.size()), nullptr),
                     "F bad AU4");
    std::vector<int16_t> pcm5;
    AacDecodeStatus st =
        decodeOne(dec, aus[5].data(), static_cast<uint32_t>(aus[5].size()),
                  &pcm5);
    CHECK_MSG(st.ok && st.discardedPending, "F AU5 resync: " + st.error);
    CHECK_MSG(samePcm(pcm5, skipRef[5]), "F AU5 PCM");
    const uint32_t half = static_cast<uint32_t>(aus[6].size() / 2u);
    expectIncomplete(decodeOne(dec, aus[6].data(), half, nullptr),
                     "F split AU6 first half");
    std::vector<int16_t> pcm6;
    st = decodeOne(dec, aus[6].data() + half,
                   static_cast<uint32_t>(aus[6].size()) - half, &pcm6);
    CHECK_MSG(st.ok, "F split AU6 tail after resync: " + st.error);
    CHECK(!st.discardedPending);
    CHECK_MSG(samePcm(pcm6, skipRef[6]),
              "F split AU6 PCM after resync differs");
    std::vector<int16_t> pcm7;
    st = decodeOne(dec, aus[7].data(), static_cast<uint32_t>(aus[7].size()),
                   &pcm7);
    CHECK_MSG(st.ok, "F AU7 after split: " + st.error);
    CHECK_MSG(samePcm(pcm7, skipRef[7]), "F AU7 PCM");
    std::cout << "ps4_aac_corrupt_resync: F post-resync split AU6/AU7 "
                 "bit-exact\n";
  }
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
    // ffmpeg: 81 of 84 original tracks are digital silence), so only the boot
    // logos are required to be audible. Prepared movie_68/69/70 are the three
    // logo video/audio pairs (uniform720 manifest).
    const std::string fileName = path.filename().string();
    const bool isLogo =
        useOrig ? fileName.rfind("T_PRERENDER_OP_", 0) == 0
                : (fileName == "movie_68.mp4" || fileName == "movie_69.mp4" ||
                   fileName == "movie_70.mp4");
    if (isLogo) {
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
      // Limiter-off FDK PCM, trimmed to presentation length (1,946,000
      // frames), matches ffmpeg libavcodec to <=4 LSB (SNR 87.09 dB).
      CHECK_MSG(summary.pcmHash == 0xe744a402548cecd6ULL,
                base + ": logo PCM hash changed (got " +
                    hex64(summary.pcmHash) + ", want e744a402548cecd6)");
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
