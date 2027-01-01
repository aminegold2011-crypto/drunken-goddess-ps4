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
using dg::video::aacFdkErrorName;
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
//   round(audio().durationSeconds * sampleRate) frames (flush() is a validated
//   no-op, so a final gap beyond the decoded AUs is zero-padded).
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

  // End-of-stream drain. Raw AAC-LC is fully emitted by decodeAccessUnit (the
  // 1024-frame delay is at the head and past-duration filterbank tail is not
  // presented), so flush() is a validated no-op and contributes no frames; the
  // raw output is trimmed to the presentation duration below.
  if (count > 0 && out.decodeErrors == 0) {
    uint32_t flushed = 0;
    std::vector<int16_t> flushBlock(2048u * 8u);
    if (decoder.flush(flushBlock.data(), 2048u, 1, &flushed, &error) &&
        flushed != 0) {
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
  // M1: info() must report the real AudioSpecificConfig parameters right after
  // open(), before the first decode (FDK's CStreamInfo is still zeroed then;
  // the wrapper used to report sampleRate=0, channels=2 hardcoded,
  // outputDelay=0).
  {
    const AacDecoderInfo pre = decoder.info();
    CHECK_MSG(pre.sampleRate == 48000u,
              "pre-decode sampleRate=" + std::to_string(pre.sampleRate));
    CHECK_MSG(pre.channels == 2u,
              "pre-decode channels=" + std::to_string(pre.channels));
    CHECK_MSG(pre.frameSize == 1024u,
              "pre-decode frameSize=" + std::to_string(pre.frameSize));
    CHECK_MSG(pre.outputDelay == 1024u,
              "pre-decode outputDelay=" + std::to_string(pre.outputDelay));
  }
  // M1 mono check: 0x11 0x88 is AAC-LC 48 kHz mono (channelConfiguration=1);
  // the old wrapper hardcoded channels=2 before the first decode.
  {
    AacDecoder mono;
    error.clear();
    CHECK_MSG(mono.open({0x11, 0x88}, &error), "mono open: " + error);
    if (mono.isOpen()) {
      const AacDecoderInfo mi = mono.info();
      CHECK(mi.sampleRate == 48000u);
      CHECK(mi.channels == 1u);
      CHECK(mi.frameSize == 1024u);
      CHECK(mi.outputDelay == 1024u);
    }
  }
  // D1: FDK error codes are bitfield values, not 1..33 ordinals
  // (aacdecoder_lib.h AAC_DECODER_ERROR). Pin every name so the mapping cannot
  // silently drift from the pinned FDK-AAC v2.0.3 header again.
  {
    struct CodeName { uint32_t code; const char* name; };
    static const CodeName kNames[] = {
        {0x0000, "AAC_DEC_OK"},
        {0x0002, "AAC_DEC_OUT_OF_MEMORY"},
        {0x0005, "AAC_DEC_UNKNOWN"},
        {0x1001, "AAC_DEC_TRANSPORT_SYNC_ERROR"},
        {0x1002, "AAC_DEC_NOT_ENOUGH_BITS"},
        {0x2001, "AAC_DEC_INVALID_HANDLE"},
        {0x2002, "AAC_DEC_UNSUPPORTED_AOT"},
        {0x2003, "AAC_DEC_UNSUPPORTED_FORMAT"},
        {0x2004, "AAC_DEC_UNSUPPORTED_ER_FORMAT"},
        {0x2005, "AAC_DEC_UNSUPPORTED_EPCONFIG"},
        {0x2006, "AAC_DEC_UNSUPPORTED_MULTILAYER"},
        {0x2007, "AAC_DEC_UNSUPPORTED_CHANNELCONFIG"},
        {0x2008, "AAC_DEC_UNSUPPORTED_SAMPLINGRATE"},
        {0x2009, "AAC_DEC_INVALID_SBR_CONFIG"},
        {0x200A, "AAC_DEC_SET_PARAM_FAIL"},
        {0x200B, "AAC_DEC_NEED_TO_RESTART"},
        {0x200C, "AAC_DEC_OUTPUT_BUFFER_TOO_SMALL"},
        {0x4001, "AAC_DEC_TRANSPORT_ERROR"},
        {0x4002, "AAC_DEC_PARSE_ERROR"},
        {0x4003, "AAC_DEC_UNSUPPORTED_EXTENSION_PAYLOAD"},
        {0x4004, "AAC_DEC_DECODE_FRAME_ERROR"},
        {0x4005, "AAC_DEC_CRC_ERROR"},
        {0x4006, "AAC_DEC_INVALID_CODE_BOOK"},
        {0x4007, "AAC_DEC_UNSUPPORTED_PREDICTION"},
        {0x4008, "AAC_DEC_UNSUPPORTED_CCE"},
        {0x4009, "AAC_DEC_UNSUPPORTED_LFE"},
        {0x400A, "AAC_DEC_UNSUPPORTED_GAIN_CONTROL_DATA"},
        {0x400B, "AAC_DEC_UNSUPPORTED_SBA"},
        {0x400C, "AAC_DEC_TNS_READ_ERROR"},
        {0x400D, "AAC_DEC_RVLC_ERROR"},
        {0x8001, "AAC_DEC_ANC_DATA_ERROR"},
        {0x8002, "AAC_DEC_TOO_SMALL_ANC_BUFFER"},
        {0x8003, "AAC_DEC_TOO_MANY_ANC_ELEMENTS"},
    };
    for (const CodeName& entry : kNames) {
      const std::string actual = aacFdkErrorName(entry.code);
      CHECK_MSG(actual == entry.name,
                "aacFdkErrorName(" + hex64(entry.code) + ")=" + actual +
                    " want " + entry.name);
    }
    CHECK(aacFdkErrorName(0x1234u) == "AAC_DEC_ERROR_0x1234");
  }
  // D4: flush() is a validated no-op (presented movie audio is fully covered
  // by decodeAccessUnit + head trim/duration clip; FDK's AACDEC_FLUSH adds
  // past-duration filterbank-tail blocks and then all-zero blocks forever
  // instead of signalling end-of-stream).
  {
    uint32_t flushFrames = 99;
    std::vector<int16_t> flushPcm(2048u * 2u, 0);
    CHECK(decoder.flush(flushPcm.data(), 2048u, 1, &flushFrames, &error));
    CHECK(flushFrames == 0u);
    flushFrames = 99;
    CHECK(decoder.flush(flushPcm.data(), 2048u, 16, &flushFrames, &error));
    CHECK(flushFrames == 0u);
    error.clear();
    CHECK(!decoder.flush(nullptr, 2048u, 1, &flushFrames, &error));
    CHECK(!error.empty());
    error.clear();
    CHECK(!decoder.flush(flushPcm.data(), 0, 1, &flushFrames, &error));
    CHECK(!error.empty());
  }
  int16_t pcm[2048] = {0};
  AacDecodeStatus st = decoder.decodeAccessUnit(nullptr, 0, pcm, 1728);
  CHECK(!st.ok);
  st = decoder.decodeAccessUnit(reinterpret_cast<const uint8_t*>("x"), 1,
                                nullptr, 1728);
  CHECK(!st.ok);
  // Garbage bytes are either rejected or produce a decode error, never crash.
  // Before the first successful decode FDK reports AAC_DEC_UNKNOWN (0x5) for
  // unparseable data; the diagnostic must name it correctly (D1).
  const uint8_t junk[8] = {0xff, 0xff, 0xff, 0xff, 0, 1, 2, 3};
  st = decoder.decodeAccessUnit(junk, sizeof(junk), pcm, 2048);
  CHECK(st.ok || !st.error.empty() || st.needMoreInput);
  if (!st.ok) {
    CHECK_MSG(contains(st.error, "aacDecoder_DecodeFrame failed: AAC_DEC_"),
              "unexpected error: " + st.error);
    CHECK_MSG(!contains(st.error, "AAC_DEC_ERROR_"),
              "numeric code leaked into error: " + st.error);
  }
  // A malformed AudioSpecificConfig is rejected by FDK ConfigRaw with
  // AAC_DEC_UNKNOWN (0x5); the old ordinal table printed NOT_ENOUGH_BITS.
  {
    AacDecoder bad;
    std::string badError;
    const std::vector<uint8_t> badAsc = {0x17, 0x80, 0x00,
                                         0x00, 0x00, 0x08};
    CHECK(!bad.open(badAsc, &badError));
    CHECK_MSG(contains(badError, "aacDecoder_ConfigRaw failed: AAC_DEC_"),
              "unexpected error: " + badError);
    CHECK_MSG(!contains(badError, "NOT_ENOUGH_BITS"),
              "misreported FDK code: " + badError);
  }
  decoder.close();
  CHECK(!decoder.isOpen());
  std::cout << "ps4_aac_decoder_contract: FDK-AAC wrapper compiles in; open/close/error paths OK\n";
}

// Real-media access-unit semantics for the wrapper (a47 D2/D3/M1 regressions).
// Uses the EN boot logo (first non-silent PCM frame is frame 2, so AU index 12
// and 13 carry real signal and any state shift shows up immediately):
//   M1  info() reports sr/ch/frameSize/outputDelay before the first decode
//   D3  an undersized maxFramesPerChannel buffer is rejected BEFORE the access
//       unit is fed to FDK; retrying the same AU with a large enough buffer
//       yields PCM byte-identical to the reference decode (and so does the
//       next AU - owner code consumed and shifted the stream instead)
//   D2  a split/truncated AU is not detected by FDK's raw transport: it is
//       reported as a decode error (needMoreInput stays false), and reopening
//       the decoder restores clean decodes (documented recovery contract)
void testPs4AacDecoderAccessUnitSemantics() {
  if (!aacDecoderCompiled()) {
    std::cout << "ps4_aac_au_semantics: skipped (DG_VIDEO_ENABLE_AAC=OFF)\n";
    return;
  }
  const char* origEnv = std::getenv("DG_VIDEO_ORIGINAL_DIR");
  if (origEnv == nullptr || origEnv[0] == '\0') {
    std::cout << "ps4_aac_au_semantics: skipped (no DG_VIDEO_ORIGINAL_DIR)\n";
    return;
  }
  namespace fs = std::filesystem;
  std::error_code ec;
  const fs::path root(origEnv);
  fs::path logoPath;
  if (fs::is_directory(root, ec)) {
    for (const fs::directory_entry& entry :
         fs::recursive_directory_iterator(root, ec)) {
      if (entry.is_regular_file(ec) &&
          entry.path().filename() == "T_PRERENDER_OP_EN.mp4") {
        logoPath = entry.path();
        break;
      }
    }
  }
  if (logoPath.empty()) {
    std::cout << "ps4_aac_au_semantics: skipped (T_PRERENDER_OP_EN.mp4 not found)\n";
    return;
  }
  Mp4Demuxer demux;
  std::string error;
  CHECK_MSG(demux.openFile(logoPath.string(), &error),
            "openFile: " + error);
  if (!demux.isOpen()) return;
  const auto& audio = demux.audio();
  CHECK(audio.present);
  CHECK(audio.audioSpecificConfig.size() == 2u);
  const uint32_t auCount = static_cast<uint32_t>(demux.audioSamples().size());
  CHECK(auCount > 16u);
  const uint32_t k = 12u;  // non-silent AUs on the EN logo

  auto readAu = [&](uint32_t index, std::vector<uint8_t>* out) {
    CHECK_MSG(demux.readAudioSample(index, out, &error),
              "readAudioSample(" + std::to_string(index) + "): " + error);
  };

  // Reference decode of AU 0..k+1.
  std::vector<std::vector<int16_t>> ref(k + 2);
  {
    AacDecoder reference;
    CHECK_MSG(reference.open(audio.audioSpecificConfig, &error),
              "reference open: " + error);
    for (uint32_t i = 0; i <= k + 1; ++i) {
      std::vector<uint8_t> au;
      readAu(i, &au);
      ref[i].assign(1024u * 2u, 0);
      const AacDecodeStatus st =
          reference.decodeAccessUnit(au.data(), static_cast<uint32_t>(au.size()),
                                     ref[i].data(), 1024u);
      CHECK_MSG(st.ok && st.frames == 1024u && st.sampleRate == 48000u &&
                    st.channels == 2u,
                "reference AU " + std::to_string(i) + ": " + st.error);
      if (i == 0) {
        const AacDecoderInfo post = reference.info();
        CHECK(post.sampleRate == 48000u);
        CHECK(post.channels == 2u);
        CHECK(post.frameSize == 1024u);
        CHECK(post.outputDelay == 1024u);
      }
    }
  }
  auto nonZeroCount = [](const std::vector<int16_t>& pcm) {
    size_t count = 0;
    for (int16_t s : pcm) {
      if (s != 0) ++count;
    }
    return count;
  };
  CHECK_MSG(nonZeroCount(ref[k]) > 100u,
            "test AU " + std::to_string(k) + " is silent (nz=" +
                std::to_string(nonZeroCount(ref[k])) + ")");
  CHECK(nonZeroCount(ref[k + 1]) > 100u);

  // D3: undersized buffer must not consume the AU.
  {
    AacDecoder decoder;
    CHECK_MSG(decoder.open(audio.audioSpecificConfig, &error),
              "open: " + error);
    std::vector<uint8_t> au;
    std::vector<int16_t> pcm(1024u * 2u, 0);
    for (uint32_t i = 0; i < k; ++i) {
      readAu(i, &au);
      const AacDecodeStatus st =
          decoder.decodeAccessUnit(au.data(), static_cast<uint32_t>(au.size()),
                                   pcm.data(), 1024u);
      CHECK(st.ok && st.frames == 1024u);
    }
    readAu(k, &au);
    const AacDecodeStatus small =
        decoder.decodeAccessUnit(au.data(), static_cast<uint32_t>(au.size()),
                                 pcm.data(), 512u);
    CHECK_MSG(!small.ok, "512-frame buffer unexpectedly succeeded");
    CHECK(small.frames == 0u);
    CHECK_MSG(contains(small.error, "output buffer too small"),
              "unexpected error: " + small.error);
    CHECK_MSG(contains(small.error, "not consumed"),
              "error does not state AU preserved: " + small.error);
    // Retry the same AU with a sufficient buffer: must equal reference frame k.
    std::fill(pcm.begin(), pcm.end(), static_cast<int16_t>(0x5a5a));
    const AacDecodeStatus retry =
        decoder.decodeAccessUnit(au.data(), static_cast<uint32_t>(au.size()),
                                 pcm.data(), 1024u);
    CHECK_MSG(retry.ok && retry.frames == 1024u, "retry: " + retry.error);
    CHECK_MSG(std::equal(pcm.begin(), pcm.end(), ref[k].begin()),
              "retried AU " + std::to_string(k) + " differs from reference");
    // And the following AU must still be in sequence.
    readAu(k + 1, &au);
    const AacDecodeStatus next =
        decoder.decodeAccessUnit(au.data(), static_cast<uint32_t>(au.size()),
                                 pcm.data(), 1024u);
    CHECK_MSG(next.ok && next.frames == 1024u, "next: " + next.error);
    CHECK_MSG(std::equal(pcm.begin(), pcm.end(), ref[k + 1].begin()),
              "AU " + std::to_string(k + 1) + " shifted after D3 error");
    // D4 on real data: flush emits nothing after real decoding.
    uint32_t flushed = 77;
    CHECK(decoder.flush(pcm.data(), 1024u, 4, &flushed, &error));
    CHECK(flushed == 0u);
  }

  // D2: split/truncated AU -> decode error, not needMoreInput; reopen recovers.
  {
    AacDecoder decoder;
    CHECK_MSG(decoder.open(audio.audioSpecificConfig, &error),
              "open: " + error);
    std::vector<uint8_t> au;
    std::vector<int16_t> pcm(1024u * 2u, 0);
    for (uint32_t i = 0; i < k; ++i) {
      readAu(i, &au);
      const AacDecodeStatus st =
          decoder.decodeAccessUnit(au.data(), static_cast<uint32_t>(au.size()),
                                   pcm.data(), 1024u);
      CHECK(st.ok && st.frames == 1024u);
    }
    readAu(k, &au);
    const uint32_t half = static_cast<uint32_t>(au.size() / 2);
    const AacDecodeStatus trunc =
        decoder.decodeAccessUnit(au.data(), half, pcm.data(), 1024u);
    CHECK_MSG(!trunc.ok, "truncated AU unexpectedly decoded");
    CHECK_MSG(!trunc.needMoreInput,
              "raw FDK returns a decode error for a partial AU, not NOT_ENOUGH_BITS");
    CHECK(trunc.frames == 0u);
    CHECK_MSG(contains(trunc.error,
                       "aacDecoder_DecodeFrame failed: "
                       "AAC_DEC_DECODE_FRAME_ERROR"),
              "unexpected error: " + trunc.error);
    // A one-byte AU is rejected the same way; a zero-length call is refused
    // before the decoder is touched.
    const uint8_t oneByte = 0x21;
    const AacDecodeStatus one =
        decoder.decodeAccessUnit(&oneByte, 1, pcm.data(), 1024u);
    CHECK(!one.ok);
    CHECK(!one.needMoreInput);
    CHECK(contains(one.error, "AAC_DEC_"));
    const AacDecodeStatus empty =
        decoder.decodeAccessUnit(au.data(), 0, pcm.data(), 1024u);
    CHECK(!empty.ok);
    CHECK(contains(empty.error, "empty access unit"));

    // Documented recovery: reopen() resets the decoder; AU 0..3 decode cleanly
    // and match the reference again.
    error.clear();
    CHECK_MSG(decoder.open(audio.audioSpecificConfig, &error),
              "reopen: " + error);
    for (uint32_t i = 0; i < 4; ++i) {
      readAu(i, &au);
      const AacDecodeStatus st =
          decoder.decodeAccessUnit(au.data(), static_cast<uint32_t>(au.size()),
                                   pcm.data(), 1024u);
      CHECK_MSG(st.ok && st.frames == 1024u,
                "post-reopen AU " + std::to_string(i) + ": " + st.error);
      CHECK_MSG(std::equal(pcm.begin(), pcm.end(), ref[i].begin()),
                "post-reopen AU " + std::to_string(i) + " differs from reference");
    }
  }
  std::cout << "ps4_aac_au_semantics: AU=" << k
            << " ref_nz=" << nonZeroCount(ref[k])
            << " D3_preserved=1 D2_truncated_error=1 M1_predecode_info=1"
            << " reopen_clean=1\n";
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
