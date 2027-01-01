// In-tree AAC-LC decoder wrapper for PS4 movie audio (task fix05).
#include "video/aac_decoder.h"

#ifdef DG_VIDEO_ENABLE_AAC
#include <algorithm>
#include <utility>

#include "aacdecoder_lib.h"
#endif

namespace dg::video {

#ifdef DG_VIDEO_ENABLE_AAC

namespace {

// Human-readable name for a real FDK AAC_DECODER_ERROR value (symbolic enum
// constants from aacdecoder_lib.h, not the low sequential numbers).
std::string fdkErrorString(std::uint32_t code) {
  switch (code) {
    case AAC_DEC_OK: return "AAC_DEC_OK";
    case AAC_DEC_OUT_OF_MEMORY: return "AAC_DEC_OUT_OF_MEMORY";
    case AAC_DEC_UNKNOWN: return "AAC_DEC_UNKNOWN";
    case AAC_DEC_TRANSPORT_SYNC_ERROR: return "AAC_DEC_TRANSPORT_SYNC_ERROR";
    case AAC_DEC_NOT_ENOUGH_BITS: return "AAC_DEC_NOT_ENOUGH_BITS";
    case AAC_DEC_INVALID_HANDLE: return "AAC_DEC_INVALID_HANDLE";
    case AAC_DEC_UNSUPPORTED_AOT: return "AAC_DEC_UNSUPPORTED_AOT";
    case AAC_DEC_UNSUPPORTED_FORMAT: return "AAC_DEC_UNSUPPORTED_FORMAT";
    case AAC_DEC_UNSUPPORTED_ER_FORMAT: return "AAC_DEC_UNSUPPORTED_ER_FORMAT";
    case AAC_DEC_UNSUPPORTED_EPCONFIG: return "AAC_DEC_UNSUPPORTED_EPCONFIG";
    case AAC_DEC_UNSUPPORTED_MULTILAYER: return "AAC_DEC_UNSUPPORTED_MULTILAYER";
    case AAC_DEC_UNSUPPORTED_CHANNELCONFIG:
      return "AAC_DEC_UNSUPPORTED_CHANNELCONFIG";
    case AAC_DEC_UNSUPPORTED_SAMPLINGRATE:
      return "AAC_DEC_UNSUPPORTED_SAMPLINGRATE";
    case AAC_DEC_INVALID_SBR_CONFIG: return "AAC_DEC_INVALID_SBR_CONFIG";
    case AAC_DEC_SET_PARAM_FAIL: return "AAC_DEC_SET_PARAM_FAIL";
    case AAC_DEC_NEED_TO_RESTART: return "AAC_DEC_NEED_TO_RESTART";
    case AAC_DEC_OUTPUT_BUFFER_TOO_SMALL:
      return "AAC_DEC_OUTPUT_BUFFER_TOO_SMALL";
    case AAC_DEC_TRANSPORT_ERROR: return "AAC_DEC_TRANSPORT_ERROR";
    case AAC_DEC_PARSE_ERROR: return "AAC_DEC_PARSE_ERROR";
    case AAC_DEC_UNSUPPORTED_EXTENSION_PAYLOAD:
      return "AAC_DEC_UNSUPPORTED_EXTENSION_PAYLOAD";
    case AAC_DEC_DECODE_FRAME_ERROR: return "AAC_DEC_DECODE_FRAME_ERROR";
    case AAC_DEC_CRC_ERROR: return "AAC_DEC_CRC_ERROR";
    case AAC_DEC_INVALID_CODE_BOOK: return "AAC_DEC_INVALID_CODE_BOOK";
    case AAC_DEC_UNSUPPORTED_PREDICTION:
      return "AAC_DEC_UNSUPPORTED_PREDICTION";
    case AAC_DEC_UNSUPPORTED_CCE: return "AAC_DEC_UNSUPPORTED_CCE";
    case AAC_DEC_UNSUPPORTED_LFE: return "AAC_DEC_UNSUPPORTED_LFE";
    case AAC_DEC_UNSUPPORTED_GAIN_CONTROL_DATA:
      return "AAC_DEC_UNSUPPORTED_GAIN_CONTROL_DATA";
    case AAC_DEC_UNSUPPORTED_SBA: return "AAC_DEC_UNSUPPORTED_SBA";
    case AAC_DEC_TNS_READ_ERROR: return "AAC_DEC_TNS_READ_ERROR";
    case AAC_DEC_RVLC_ERROR: return "AAC_DEC_RVLC_ERROR";
    case AAC_DEC_ANC_DATA_ERROR: return "AAC_DEC_ANC_DATA_ERROR";
    case AAC_DEC_TOO_SMALL_ANC_BUFFER: return "AAC_DEC_TOO_SMALL_ANC_BUFFER";
    case AAC_DEC_TOO_MANY_ANC_ELEMENTS:
      return "AAC_DEC_TOO_MANY_ANC_ELEMENTS";
    default: return "AAC_DEC_ERROR_" + std::to_string(code);
  }
}

constexpr uint32_t kAscSampleRates[13] = {
    96000, 88200, 64000, 48000, 44100, 32000, 24000,
    22050, 16000, 12000, 11025, 8000,  7350};

struct AscFields {
  uint32_t sampleRate = 0;
  uint32_t channels = 0;
};

// Minimal ISO/IEC 14496-3 AudioSpecificConfig bit reader for the fields FDK's
// CStreamInfo only populates after the first DecodeFrame: output sample rate
// and channel count. Used so info() is truthful right after open().
AscFields parseAudioSpecificConfig(const std::vector<uint8_t>& asc) {
  AscFields out;
  size_t bit = 0;
  const size_t totalBits = asc.size() * 8;
  auto readBits = [&](uint32_t n, uint32_t* value) -> bool {
    if (n > 32 || bit + n > totalBits) return false;
    uint32_t v = 0;
    for (uint32_t i = 0; i < n; ++i) {
      const size_t byte = bit >> 3;
      const uint32_t shift = 7u - static_cast<uint32_t>(bit & 7u);
      v = (v << 1) | ((asc[byte] >> shift) & 1u);
      ++bit;
    }
    *value = v;
    return true;
  };
  auto readFrequency = [&](uint32_t* rate) -> bool {
    uint32_t idx = 0;
    if (!readBits(4, &idx)) return false;
    if (idx == 15) return readBits(24, rate);
    if (idx < 13) {
      *rate = kAscSampleRates[idx];
      return true;
    }
    *rate = 0;
    return true;
  };

  uint32_t aot = 0;
  if (!readBits(5, &aot)) return out;
  if (aot == 31) {
    uint32_t ext = 0;
    if (!readBits(6, &ext)) return out;
    aot = 32 + ext;
  }
  uint32_t rate = 0;
  if (!readFrequency(&rate)) return out;
  uint32_t chanCfg = 0;
  if (!readBits(4, &chanCfg)) return out;
  if (aot == 5 || aot == 29) {  // explicit SBR/PS hierarchical signaling
    uint32_t extRate = 0;
    if (!readFrequency(&extRate)) return out;
    uint32_t extAot = 0;
    if (!readBits(5, &extAot)) return out;
    if (extRate != 0) rate = extRate;
  }
  out.sampleRate = rate;
  if (chanCfg >= 1 && chanCfg <= 6) {
    out.channels = chanCfg;
  } else if (chanCfg == 7) {
    out.channels = 8;
  }
  return out;
}

constexpr size_t kMaxPendingBytes = 32768;
constexpr uint32_t kMaxPendingPieces = 16;
constexpr size_t kHistoryLimit = 8;

}  // namespace

bool aacDecoderCompiled() noexcept { return true; }

struct AacDecoder::Impl {
  HANDLE_AACDECODER handle = nullptr;
  // Output staging: FDK writes up to frameSize*channels INT_PCM samples.
  std::vector<INT_PCM> scratch;
  uint32_t sampleRate = 0;
  uint32_t channels = 2;
  uint32_t frameSize = 1024;
  uint32_t outputDelay = 0;
  bool open = false;
  std::vector<uint8_t> audioSpecificConfig;
  // Recently decoded access units. A split/truncated AU forces a decoder
  // reopen; replaying these restores the AAC-LC overlap/filterbank state so
  // the recovered frame matches continuous decoding.
  std::vector<std::vector<uint8_t>> history;
  // Bytes of an access unit that did not decode yet (split/truncated AU).
  std::vector<uint8_t> pending;
  uint32_t pendingPieces = 0;

  void closeHandle() {
    if (handle != nullptr) {
      aacDecoder_Close(handle);
      handle = nullptr;
    }
    open = false;
  }

  bool openHandle(const std::vector<uint8_t>& asc, std::string* error) {
    closeHandle();
    if (asc.empty()) {
      if (error != nullptr) *error = "AAC: empty AudioSpecificConfig";
      return false;
    }
    HANDLE_AACDECODER h = aacDecoder_Open(TT_MP4_RAW, 1);
    if (h == nullptr) {
      if (error != nullptr) *error = "AAC: aacDecoder_Open failed";
      return false;
    }
    // FDK auto-enables its signal limiter for non-lowdelay streams, which adds
    // 720 samples of delay and attenuates loud passages (~1.5 % RMS on the
    // original logos) versus a straight AAC-LC decode. Disable it so movie
    // audio is reproduced unmodified and the delay is the nominal 1024 samples.
    AAC_DECODER_ERROR paramRc =
        aacDecoder_SetParam(h, AAC_PCM_LIMITER_ENABLE, 0);
    if (paramRc != AAC_DEC_OK) {
      aacDecoder_Close(h);
      if (error != nullptr) {
        *error = "AAC: failed to disable limiter: " + fdkErrorString(paramRc);
      }
      return false;
    }
    UCHAR* ascPtr = const_cast<UCHAR*>(asc.data());
    UINT ascLen = static_cast<UINT>(asc.size());
    AAC_DECODER_ERROR rc = aacDecoder_ConfigRaw(h, &ascPtr, &ascLen);
    if (rc != AAC_DEC_OK) {
      aacDecoder_Close(h);
      if (error != nullptr) {
        *error = "AAC: aacDecoder_ConfigRaw failed: " + fdkErrorString(rc);
      }
      return false;
    }
    handle = h;
    open = true;
    audioSpecificConfig = asc;
    const CStreamInfo* si = aacDecoder_GetStreamInfo(handle);
    if (si != nullptr) {
      if (si->sampleRate > 0) {
        sampleRate = static_cast<uint32_t>(si->sampleRate);
      }
      if (si->numChannels > 0) {
        channels = static_cast<uint32_t>(si->numChannels);
      }
      if (si->frameSize > 0) {
        frameSize = static_cast<uint32_t>(si->frameSize);
      }
      if (si->outputDelay > 0) {
        outputDelay = static_cast<uint32_t>(si->outputDelay);
      }
    }
    if (channels == 0 || channels > 8) channels = 2;
    if (frameSize == 0) frameSize = 1024;
    // FDK reports outputDelay through CStreamInfo only once decoding has
    // started; for raw AAC-LC the nominal priming delay is one frame.
    if (outputDelay == 0) outputDelay = frameSize;
    const size_t scratchSamples =
        static_cast<size_t>(frameSize) * static_cast<size_t>(channels);
    if (scratch.size() < scratchSamples) scratch.resize(scratchSamples);
    return true;
  }

  AacDecodeStatus tryDecode(const uint8_t* data, uint32_t size, int16_t* pcmOut,
                            uint32_t maxFramesPerChannel) {
    AacDecodeStatus status;
    status.sampleRate = sampleRate;
    status.channels = channels;
    UCHAR* inPtr = const_cast<UCHAR*>(data);
    UINT inLen = size;
    UINT bytesValid = size;
    AAC_DECODER_ERROR rc = aacDecoder_Fill(handle, &inPtr, &inLen, &bytesValid);
    if (rc != AAC_DEC_OK) {
      status.error = "AAC: aacDecoder_Fill failed: " + fdkErrorString(rc);
      return status;
    }
    const CStreamInfo* si = aacDecoder_GetStreamInfo(handle);
    uint32_t ch = channels;
    uint32_t fs = frameSize;
    if (si != nullptr) {
      if (si->numChannels > 0) ch = static_cast<uint32_t>(si->numChannels);
      if (si->frameSize > 0) fs = static_cast<uint32_t>(si->frameSize);
    }
    if (ch == 0 || ch > 8) {
      status.error = "AAC: invalid channel count " + std::to_string(ch);
      return status;
    }
    const size_t needed = static_cast<size_t>(fs) * ch;
    if (scratch.size() < needed) scratch.resize(needed);
    rc = aacDecoder_DecodeFrame(handle, scratch.data(), static_cast<INT>(needed), 0);
    if (rc == AAC_DEC_OK) {
      const size_t samples = static_cast<size_t>(fs) * ch;
      if (fs > maxFramesPerChannel) {
        status.error = "AAC: output buffer too small for " +
                       std::to_string(fs) + " frames";
        return status;
      }
      for (size_t i = 0; i < samples; ++i) {
        pcmOut[i] = static_cast<int16_t>(scratch[i]);
      }
      if (si != nullptr) {
        if (si->sampleRate > 0) sampleRate = static_cast<uint32_t>(si->sampleRate);
        if (si->numChannels > 0) {
          channels = static_cast<uint32_t>(si->numChannels);
        }
        if (si->frameSize > 0) frameSize = static_cast<uint32_t>(si->frameSize);
        if (si->outputDelay > 0) {
          outputDelay = static_cast<uint32_t>(si->outputDelay);
        }
      }
      status.ok = true;
      status.frames = fs;
      status.sampleRate = sampleRate;
      status.channels = ch;
      return status;
    }
    if (rc == AAC_DEC_NOT_ENOUGH_BITS) {
      status.needMoreInput = true;
      status.error = "AAC: not enough bits";
      return status;
    }
    status.error = "AAC: aacDecoder_DecodeFrame failed: " + fdkErrorString(rc);
    return status;
  }

  // Reopens the decoder and replays decoded history so its overlap/filterbank
  // state matches the stream position right before the pending bytes.
  bool replayHistory(std::string* error) {
    if (!openHandle(audioSpecificConfig, error)) return false;
    std::vector<int16_t> tmp(static_cast<size_t>(frameSize) * 8);
    for (const std::vector<uint8_t>& au : history) {
      UCHAR* inPtr = const_cast<UCHAR*>(au.data());
      UINT inLen = static_cast<UINT>(au.size());
      UINT bytesValid = inLen;
      (void)aacDecoder_Fill(handle, &inPtr, &inLen, &bytesValid);
      (void)aacDecoder_DecodeFrame(handle, tmp.data(), static_cast<INT>(tmp.size()),
                                   0);
    }
    return true;
  }

  void rememberHistory(const uint8_t* data, uint32_t size) {
    if (history.size() >= kHistoryLimit) history.erase(history.begin());
    history.emplace_back(data, data + size);
  }
};

AacDecoder::AacDecoder() : impl_(std::make_unique<Impl>()) {}
AacDecoder::~AacDecoder() { close(); }

void AacDecoder::close() {
  if (impl_ == nullptr) return;
  impl_->closeHandle();
  impl_->sampleRate = 0;
  impl_->channels = 2;
  impl_->frameSize = 1024;
  impl_->outputDelay = 0;
  impl_->audioSpecificConfig.clear();
  impl_->history.clear();
  impl_->pending.clear();
  impl_->pendingPieces = 0;
}

bool AacDecoder::isOpen() const noexcept {
  return impl_ != nullptr && impl_->open && impl_->handle != nullptr;
}

bool AacDecoder::open(const std::vector<uint8_t>& audioSpecificConfig,
                      std::string* error) {
  close();
  const AscFields asc = parseAudioSpecificConfig(audioSpecificConfig);
  // Seed info() fields from the AudioSpecificConfig before opening so a
  // successful open reports the real rate/channels even before the first
  // DecodeFrame.
  impl_->sampleRate = asc.sampleRate;
  impl_->channels = asc.channels != 0 ? asc.channels : 2;
  impl_->frameSize = 1024;
  impl_->outputDelay = 0;
  return impl_->openHandle(audioSpecificConfig, error);
}

AacDecodeStatus AacDecoder::decodeAccessUnit(const uint8_t* data,
                                             uint32_t size, int16_t* pcmOut,
                                             uint32_t maxFramesPerChannel) {
  AacDecodeStatus status;
  status.sampleRate = impl_->sampleRate;
  status.channels = impl_->channels;
  if (!impl_->open || impl_->handle == nullptr) {
    status.error = "AAC: decoder is not open";
    return status;
  }
  if (data == nullptr || size == 0) {
    status.error = "AAC: empty access unit";
    return status;
  }
  if (pcmOut == nullptr || maxFramesPerChannel == 0) {
    status.error = "AAC: null or zero-size PCM output";
    return status;
  }
  // Precheck the output capacity against the known AAC-LC frame size BEFORE
  // handing any bytes to FDK, so a too-small output buffer never consumes and
  // drops the current access unit.
  if (impl_->frameSize == 0 || impl_->frameSize > maxFramesPerChannel) {
    status.error = "AAC: output buffer too small for " +
                   std::to_string(impl_->frameSize) + " frames";
    return status;
  }

  // Invariant on entry: the FDK handle is positioned exactly after the
  // decoded history (every non-OK return replays history before returning).
  bool abandonedPending = false;
  if (!impl_->pending.empty()) {
    const bool overBudget =
        impl_->pending.size() + static_cast<size_t>(size) > kMaxPendingBytes ||
        impl_->pendingPieces >= kMaxPendingPieces;
    if (!overBudget) {
      // First try the combined bytes: this is the split/truncated AU case.
      std::vector<uint8_t> combined;
      combined.reserve(impl_->pending.size() + size);
      combined.insert(combined.end(), impl_->pending.begin(),
                      impl_->pending.end());
      combined.insert(combined.end(), data, data + size);
      AacDecodeStatus st = impl_->tryDecode(
          combined.data(), static_cast<uint32_t>(combined.size()), pcmOut,
          maxFramesPerChannel);
      if (st.ok) {
        impl_->pending.clear();
        impl_->pendingPieces = 0;
        impl_->rememberHistory(combined.data(),
                               static_cast<uint32_t>(combined.size()));
        return st;
      }
      // The combined bytes still do not decode. Raw AAC-LC has no length
      // prefix, so distinguish a genuine split prefix from a corrupt/stray AU
      // followed by a complete new AU by trying this call's bytes alone on the
      // clean history state. If they decode, the pending bytes were not a
      // prefix that completes with them: drop them and resync instead of
      // poisoning every following access unit.
      std::string replayError;
      if (!impl_->replayHistory(&replayError)) {
        status.error = replayError;
        return status;
      }
      AacDecodeStatus fresh =
          impl_->tryDecode(data, size, pcmOut, maxFramesPerChannel);
      if (fresh.ok) {
        impl_->pending.clear();
        impl_->pendingPieces = 0;
        impl_->rememberHistory(data, size);
        fresh.discardedPending = true;
        return fresh;
      }
      // Neither interpretation decodes: keep accumulating pending bytes.
      impl_->pending = std::move(combined);
      ++impl_->pendingPieces;
      if (!impl_->replayHistory(&replayError)) {
        status.error = replayError;
        return status;
      }
      status.error = "AAC: incomplete access unit (need more input)";
      status.needMoreInput = true;
      return status;
    }
    // Pending bytes exceeded their bound (too many pieces or too large):
    // abandon them and treat this call's bytes as a fresh access unit instead
    // of dropping them together with the pending data.
    impl_->pending.clear();
    impl_->pendingPieces = 0;
    abandonedPending = true;
    std::string replayError;
    if (!impl_->replayHistory(&replayError)) {
      status.error = replayError;
      return status;
    }
  }

  // Fresh access unit (no pending bytes, or pending bytes just abandoned).
  AacDecodeStatus st =
      impl_->tryDecode(data, size, pcmOut, maxFramesPerChannel);
  if (st.ok) {
    impl_->rememberHistory(data, size);
    st.discardedPending = abandonedPending;
    return st;
  }
  if (size > kMaxPendingBytes) {
    // Definitely not a splittable prefix: fail closed with the decoder state
    // clean for the next call.
    std::string replayError;
    if (!impl_->replayHistory(&replayError)) {
      status.error = replayError;
      return status;
    }
    return st;
  }
  // A complete AU always decodes; a failure here means the bytes may be a
  // split/truncated access unit (raw AAC-LC has no self-describing length).
  // Buffer them, restore a clean decoder state, and ask for more input.
  impl_->pending.assign(data, data + size);
  impl_->pendingPieces = 1;
  std::string replayError;
  if (!impl_->replayHistory(&replayError)) {
    status.error = replayError;
    return status;
  }
  status.error = "AAC: incomplete access unit (need more input)";
  status.needMoreInput = true;
  return status;
}

bool AacDecoder::flush(int16_t* pcmOut, uint32_t maxFramesPerChannel,
                       uint32_t maxCalls, uint32_t* framesWritten,
                       std::string* error) {
  uint32_t written = 0;
  if (framesWritten != nullptr) *framesWritten = 0;
  if (!impl_->open || impl_->handle == nullptr) {
    if (error != nullptr) *error = "AAC: decoder is not open";
    return false;
  }
  if (pcmOut == nullptr || maxFramesPerChannel == 0) {
    if (error != nullptr) *error = "AAC: null or zero-size flush buffer";
    return false;
  }
  // Raw AAC-LC is fully emitted by decodeAccessUnit: N access units produce N
  // 1024-frame blocks, with the 1024-frame decoder delay at the head. FDK's
  // AACDEC_FLUSH never signals "done" (it returns AAC_DEC_OK with 1024
  // all-zero frames indefinitely, verified 64/64 calls = 65,536 zero frames),
  // so draining it would only append bogus silence. Nothing to flush.
  (void)pcmOut;
  (void)maxFramesPerChannel;
  (void)maxCalls;
  (void)written;
  if (framesWritten != nullptr) *framesWritten = 0;
  return true;
}

AacDecoderInfo AacDecoder::info() const noexcept {
  AacDecoderInfo out;
  out.sampleRate = impl_->sampleRate;
  out.channels = impl_->channels;
  out.frameSize = impl_->frameSize;
  out.outputDelay = impl_->outputDelay;
  return out;
}

#else  // !DG_VIDEO_ENABLE_AAC

bool aacDecoderCompiled() noexcept { return false; }

struct AacDecoder::Impl {
  bool open = false;
};

AacDecoder::AacDecoder() : impl_(std::make_unique<Impl>()) {}
AacDecoder::~AacDecoder() = default;

void AacDecoder::close() {
  if (impl_ != nullptr) impl_->open = false;
}

bool AacDecoder::isOpen() const noexcept {
  return impl_ != nullptr && impl_->open;
}

bool AacDecoder::open(const std::vector<uint8_t>&,
                      std::string* error) {
  if (error != nullptr) {
    *error =
        "AAC: decoder is not compiled in this build "
        "(configure with -DDG_VIDEO_ENABLE_AAC=ON)";
  }
  return false;
}

AacDecodeStatus AacDecoder::decodeAccessUnit(const uint8_t*, uint32_t,
                                             int16_t*, uint32_t) {
  AacDecodeStatus status;
  status.error =
      "AAC: decoder is not compiled in this build "
      "(configure with -DDG_VIDEO_ENABLE_AAC=ON)";
  return status;
}

bool AacDecoder::flush(int16_t*, uint32_t, uint32_t, uint32_t* framesWritten,
                       std::string* error) {
  if (framesWritten != nullptr) *framesWritten = 0;
  if (error != nullptr) {
    *error =
        "AAC: decoder is not compiled in this build "
        "(configure with -DDG_VIDEO_ENABLE_AAC=ON)";
  }
  return false;
}

AacDecoderInfo AacDecoder::info() const noexcept { return {}; }

#endif  // DG_VIDEO_ENABLE_AAC

}  // namespace dg::video
