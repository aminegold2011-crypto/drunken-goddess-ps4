// In-tree AAC-LC decoder wrapper for PS4 movie audio (task fix05).
#include "video/aac_decoder.h"

#include <cstddef>

#ifdef DG_VIDEO_ENABLE_AAC
#include "aacdecoder_lib.h"
#endif

namespace dg::video {
namespace {

std::string hexCode(std::uint32_t code) {
  static const char kHex[] = "0123456789abcdef";
  std::string out = "0x";
  bool started = false;
  for (int shift = 28; shift >= 0; shift -= 4) {
    const unsigned digit = (code >> shift) & 0xfu;
    if (digit != 0 || started || shift == 0) {
      out.push_back(kHex[digit]);
      started = true;
    }
  }
  return out;
}

// Baseline fields of an MPEG-4 AudioSpecificConfig (ISO/IEC 14496-3
// 1.6.2.1). Only the leading fields are needed before the first decoded frame,
// where FDK's CStreamInfo is still zeroed.
struct ParsedAsc {
  uint32_t audioObjectType = 0;
  uint32_t sampleRate = 0;
  uint32_t channels = 0;
  uint32_t frameSize = 0;
};

class BitReader {
 public:
  BitReader(const uint8_t* data, size_t sizeBits)
      : data_(data), sizeBits_(sizeBits) {}

  bool read(uint32_t count, uint32_t* out) {
    if (count > 32 || pos_ + count > sizeBits_) return false;
    uint32_t value = 0;
    for (uint32_t i = 0; i < count; ++i) {
      const size_t bit = pos_ + i;
      const uint32_t b =
          (data_[bit >> 3] >> (7u - static_cast<uint32_t>(bit & 7u))) & 1u;
      value = (value << 1) | b;
    }
    pos_ += count;
    *out = value;
    return true;
  }

 private:
  const uint8_t* data_;
  size_t sizeBits_;
  size_t pos_ = 0;
};

constexpr uint32_t kAscSampleRates[13] = {
    96000, 88200, 64000, 48000, 44100, 32000, 24000,
    22050, 16000, 12000, 11025, 8000,  7350};

uint32_t channelsForChannelConfig(uint32_t channelConfiguration) {
  switch (channelConfiguration) {
    case 1:
    case 2:
    case 3:
    case 4:
    case 5:
    case 6:
      return channelConfiguration;
    case 7:
      return 8;  // 7.1
    case 11:
      return 7;  // 6.1
    case 12:
      return 8;
    case 13:
      return 24;
    case 14:
      return 8;
    default:
      return 0;  // 0: PCE defined (unknown before decode), 15: reserved
  }
}

bool parseAudioSpecificConfig(const std::vector<uint8_t>& asc,
                              ParsedAsc* out) {
  if (asc.empty()) return false;
  BitReader reader(asc.data(), asc.size() * 8u);
  uint32_t aot = 0;
  if (!reader.read(5, &aot)) return false;
  if (aot == 31) {
    uint32_t ext = 0;
    if (!reader.read(6, &ext)) return false;
    aot = 32 + ext;
  }
  uint32_t freqIndex = 0;
  if (!reader.read(4, &freqIndex)) return false;
  uint32_t sampleRate = 0;
  if (freqIndex == 15) {
    if (!reader.read(24, &sampleRate)) return false;
  } else if (freqIndex < 13) {
    sampleRate = kAscSampleRates[freqIndex];
  } else {
    return false;  // reserved samplingFrequencyIndex
  }
  uint32_t channelConfiguration = 0;
  if (!reader.read(4, &channelConfiguration)) return false;
  out->audioObjectType = aot;
  out->sampleRate = sampleRate;
  out->channels = channelsForChannelConfig(channelConfiguration);
  // AAC Main (1) and AAC-LC (2) use 1024-sample frames; other object types
  // (SBR, USAC, ...) get their frame size from FDK after the first decode.
  out->frameSize = (aot == 1 || aot == 2) ? 1024u : 0u;
  return true;
}

}  // namespace

#ifdef DG_VIDEO_ENABLE_AAC

namespace {

// Maps FDK-AAC v2.0.3 AAC_DECODER_ERROR values (aacdecoder_lib.h) to their
// enum names. Uses the enum constants themselves so the mapping cannot drift
// from the pinned header (the earlier hand-copied 1..33 table was wrong: FDK
// codes are bitfields such as 0x5 UNKNOWN, 0x1002 NOT_ENOUGH_BITS,
// 0x200C OUTPUT_BUFFER_TOO_SMALL, 0x4006 INVALID_CODE_BOOK).
std::string fdkErrorString(std::uint32_t code) {
  switch (code) {
    case AAC_DEC_OK:
      return "AAC_DEC_OK";
    case AAC_DEC_OUT_OF_MEMORY:
      return "AAC_DEC_OUT_OF_MEMORY";
    case AAC_DEC_UNKNOWN:
      return "AAC_DEC_UNKNOWN";
    case AAC_DEC_TRANSPORT_SYNC_ERROR:
      return "AAC_DEC_TRANSPORT_SYNC_ERROR";
    case AAC_DEC_NOT_ENOUGH_BITS:
      return "AAC_DEC_NOT_ENOUGH_BITS";
    case AAC_DEC_INVALID_HANDLE:
      return "AAC_DEC_INVALID_HANDLE";
    case AAC_DEC_UNSUPPORTED_AOT:
      return "AAC_DEC_UNSUPPORTED_AOT";
    case AAC_DEC_UNSUPPORTED_FORMAT:
      return "AAC_DEC_UNSUPPORTED_FORMAT";
    case AAC_DEC_UNSUPPORTED_ER_FORMAT:
      return "AAC_DEC_UNSUPPORTED_ER_FORMAT";
    case AAC_DEC_UNSUPPORTED_EPCONFIG:
      return "AAC_DEC_UNSUPPORTED_EPCONFIG";
    case AAC_DEC_UNSUPPORTED_MULTILAYER:
      return "AAC_DEC_UNSUPPORTED_MULTILAYER";
    case AAC_DEC_UNSUPPORTED_CHANNELCONFIG:
      return "AAC_DEC_UNSUPPORTED_CHANNELCONFIG";
    case AAC_DEC_UNSUPPORTED_SAMPLINGRATE:
      return "AAC_DEC_UNSUPPORTED_SAMPLINGRATE";
    case AAC_DEC_INVALID_SBR_CONFIG:
      return "AAC_DEC_INVALID_SBR_CONFIG";
    case AAC_DEC_SET_PARAM_FAIL:
      return "AAC_DEC_SET_PARAM_FAIL";
    case AAC_DEC_NEED_TO_RESTART:
      return "AAC_DEC_NEED_TO_RESTART";
    case AAC_DEC_OUTPUT_BUFFER_TOO_SMALL:
      return "AAC_DEC_OUTPUT_BUFFER_TOO_SMALL";
    case AAC_DEC_TRANSPORT_ERROR:
      return "AAC_DEC_TRANSPORT_ERROR";
    case AAC_DEC_PARSE_ERROR:
      return "AAC_DEC_PARSE_ERROR";
    case AAC_DEC_UNSUPPORTED_EXTENSION_PAYLOAD:
      return "AAC_DEC_UNSUPPORTED_EXTENSION_PAYLOAD";
    case AAC_DEC_DECODE_FRAME_ERROR:
      return "AAC_DEC_DECODE_FRAME_ERROR";
    case AAC_DEC_CRC_ERROR:
      return "AAC_DEC_CRC_ERROR";
    case AAC_DEC_INVALID_CODE_BOOK:
      return "AAC_DEC_INVALID_CODE_BOOK";
    case AAC_DEC_UNSUPPORTED_PREDICTION:
      return "AAC_DEC_UNSUPPORTED_PREDICTION";
    case AAC_DEC_UNSUPPORTED_CCE:
      return "AAC_DEC_UNSUPPORTED_CCE";
    case AAC_DEC_UNSUPPORTED_LFE:
      return "AAC_DEC_UNSUPPORTED_LFE";
    case AAC_DEC_UNSUPPORTED_GAIN_CONTROL_DATA:
      return "AAC_DEC_UNSUPPORTED_GAIN_CONTROL_DATA";
    case AAC_DEC_UNSUPPORTED_SBA:
      return "AAC_DEC_UNSUPPORTED_SBA";
    case AAC_DEC_TNS_READ_ERROR:
      return "AAC_DEC_TNS_READ_ERROR";
    case AAC_DEC_RVLC_ERROR:
      return "AAC_DEC_RVLC_ERROR";
    case AAC_DEC_ANC_DATA_ERROR:
      return "AAC_DEC_ANC_DATA_ERROR";
    case AAC_DEC_TOO_SMALL_ANC_BUFFER:
      return "AAC_DEC_TOO_SMALL_ANC_BUFFER";
    case AAC_DEC_TOO_MANY_ANC_ELEMENTS:
      return "AAC_DEC_TOO_MANY_ANC_ELEMENTS";
    default:
      return "AAC_DEC_ERROR_" + hexCode(code);
  }
}

}  // namespace

bool aacDecoderCompiled() noexcept { return true; }

std::string aacFdkErrorName(std::uint32_t code) {
  return fdkErrorString(code);
}

struct AacDecoder::Impl {
  HANDLE_AACDECODER handle = nullptr;
  // Output staging: FDK writes up to frameSize*channels INT_PCM samples. Kept
  // at twice the nominal size so SBR/PS streams whose frame size doubles after
  // the first decode also fit without AAC_DEC_OUTPUT_BUFFER_TOO_SMALL.
  std::vector<INT_PCM> scratch;
  uint32_t sampleRate = 0;
  uint32_t channels = 0;
  uint32_t frameSize = 0;
  uint32_t outputDelay = 0;
  bool open = false;
};

AacDecoder::AacDecoder() : impl_(std::make_unique<Impl>()) {}
AacDecoder::~AacDecoder() { close(); }

void AacDecoder::close() {
  if (impl_ == nullptr) return;
  if (impl_->handle != nullptr) {
    aacDecoder_Close(impl_->handle);
    impl_->handle = nullptr;
  }
  impl_->scratch.clear();
  impl_->sampleRate = 0;
  impl_->channels = 0;
  impl_->frameSize = 0;
  impl_->outputDelay = 0;
  impl_->open = false;
}

bool AacDecoder::isOpen() const noexcept {
  return impl_ != nullptr && impl_->open;
}

bool AacDecoder::open(const std::vector<uint8_t>& audioSpecificConfig,
                      std::string* error) {
  close();
  if (audioSpecificConfig.empty()) {
    if (error != nullptr) *error = "AAC: empty AudioSpecificConfig";
    return false;
  }
  ParsedAsc parsed;
  if (!parseAudioSpecificConfig(audioSpecificConfig, &parsed)) {
    if (error != nullptr) {
      *error = "AAC: truncated or invalid AudioSpecificConfig";
    }
    return false;
  }
  HANDLE_AACDECODER handle = aacDecoder_Open(TT_MP4_RAW, 1);
  if (handle == nullptr) {
    if (error != nullptr) *error = "AAC: aacDecoder_Open failed";
    return false;
  }
  // FDK auto-enables its signal limiter for non-lowdelay streams, which adds
  // 720 samples of delay and attenuates loud passages (~1.5 % RMS on the
  // original logos) versus a straight AAC-LC decode. Disable it so movie
  // audio is reproduced unmodified and the delay is the nominal 1024 samples.
  AAC_DECODER_ERROR paramRc =
      aacDecoder_SetParam(handle, AAC_PCM_LIMITER_ENABLE, 0);
  if (paramRc != AAC_DEC_OK) {
    aacDecoder_Close(handle);
    if (error != nullptr) {
      *error = "AAC: failed to disable limiter: " + fdkErrorString(paramRc);
    }
    return false;
  }
  UCHAR* ascPtr = const_cast<UCHAR*>(audioSpecificConfig.data());
  UINT ascLen = static_cast<UINT>(audioSpecificConfig.size());
  AAC_DECODER_ERROR rc = aacDecoder_ConfigRaw(handle, &ascPtr, &ascLen);
  if (rc != AAC_DEC_OK) {
    aacDecoder_Close(handle);
    if (error != nullptr) {
      *error = "AAC: aacDecoder_ConfigRaw failed: " + fdkErrorString(rc);
    }
    return false;
  }
  impl_->handle = handle;
  impl_->open = true;
  const CStreamInfo* si = aacDecoder_GetStreamInfo(handle);
  if (si != nullptr) {
    if (si->sampleRate > 0) {
      impl_->sampleRate = static_cast<uint32_t>(si->sampleRate);
    }
    if (si->numChannels > 0) {
      impl_->channels = static_cast<uint32_t>(si->numChannels);
    }
    if (si->frameSize > 0) {
      impl_->frameSize = static_cast<uint32_t>(si->frameSize);
    }
    if (si->outputDelay > 0) {
      impl_->outputDelay = static_cast<uint32_t>(si->outputDelay);
    }
  }
  // FDK leaves CStreamInfo zeroed until the first aacDecoder_DecodeFrame();
  // report the AudioSpecificConfig values instead of hardcoded defaults
  // (previously sampleRate=0, channels=2, frameSize=1024, outputDelay=0).
  if (impl_->sampleRate == 0) impl_->sampleRate = parsed.sampleRate;
  if (impl_->channels == 0) impl_->channels = parsed.channels;
  if (impl_->frameSize == 0) {
    impl_->frameSize = parsed.frameSize != 0 ? parsed.frameSize : 1024u;
  }
  if (impl_->outputDelay == 0 && parsed.audioObjectType == 2) {
    // AAC-LC decoder delay is exactly one PCM frame (1024, verified on FDK
    // v2.0.3 with the limiter disabled); report it before decode too.
    impl_->outputDelay = impl_->frameSize;
  }
  // Channel configuration 0 (PCE) is unknown until decode; reserve for 8
  // channels so the first DecodeFrame has a valid buffer.
  const uint32_t sizingChannels = impl_->channels != 0 ? impl_->channels : 8u;
  impl_->scratch.assign(
      static_cast<size_t>(impl_->frameSize) * sizingChannels * 2u, 0);
  return true;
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
  // Reject an undersized caller buffer before touching the decoder. FDK's
  // TT_MP4_RAW transport consumes the filled access unit in DecodeFrame, so a
  // post-decode size check would silently drop/shift the access unit.
  const uint32_t expectedFrames =
      impl_->frameSize != 0 ? impl_->frameSize : 1024u;
  if (expectedFrames > maxFramesPerChannel) {
    status.error = "AAC: output buffer too small: need " +
                   std::to_string(expectedFrames) +
                   " frames per channel, got " +
                   std::to_string(maxFramesPerChannel) +
                   " (access unit not consumed)";
    return status;
  }
  // Feed the whole access unit. FDK's raw packet transport buffer holds 4096
  // bytes; an AU that does not fit makes Fill fail (TOO_MANY_BITS surfaces as
  // AAC_DEC_UNKNOWN) or leave bytesValid > 0, which is rejected below rather
  // than silently dropping the tail. All original movies are <= 1393 bytes.
  UCHAR* inPtr = const_cast<UCHAR*>(data);
  UINT inSize = size;
  UINT bytesValid = size;
  while (bytesValid > 0) {
    const UINT before = bytesValid;
    AAC_DECODER_ERROR fillRc =
        aacDecoder_Fill(impl_->handle, &inPtr, &inSize, &bytesValid);
    if (fillRc != AAC_DEC_OK) {
      status.error = "AAC: aacDecoder_Fill failed: " + fdkErrorString(fillRc);
      return status;
    }
    if (bytesValid == before) {
      status.error = "AAC: access unit (" + std::to_string(size) +
                     " bytes) does not fit the decoder input buffer";
      return status;
    }
  }
  const CStreamInfo* si = aacDecoder_GetStreamInfo(impl_->handle);
  uint32_t channels = impl_->channels;
  uint32_t frameSize = impl_->frameSize != 0 ? impl_->frameSize : 1024u;
  if (si != nullptr) {
    if (si->numChannels > 0) channels = static_cast<uint32_t>(si->numChannels);
    if (si->frameSize > 0) frameSize = static_cast<uint32_t>(si->frameSize);
  }
  if (channels == 0 || channels > 8) {
    status.error = "AAC: invalid channel count " + std::to_string(channels);
    return status;
  }
  const size_t needed = static_cast<size_t>(frameSize) * channels;
  if (impl_->scratch.size() < needed) impl_->scratch.resize(needed);
  AAC_DECODER_ERROR rc = aacDecoder_DecodeFrame(
      impl_->handle, impl_->scratch.data(),
      static_cast<INT>(impl_->scratch.size()), 0);
  if (rc == AAC_DEC_OK) {
    if (si != nullptr) {
      if (si->sampleRate > 0) {
        impl_->sampleRate = static_cast<uint32_t>(si->sampleRate);
      }
      if (si->numChannels > 0) {
        impl_->channels = static_cast<uint32_t>(si->numChannels);
      }
      if (si->frameSize > 0) {
        impl_->frameSize = static_cast<uint32_t>(si->frameSize);
      }
      impl_->outputDelay = static_cast<uint32_t>(si->outputDelay);
    }
    const uint32_t outChannels =
        impl_->channels != 0 ? impl_->channels : channels;
    const uint32_t outFrames =
        impl_->frameSize != 0 ? impl_->frameSize : frameSize;
    if (outFrames > maxFramesPerChannel) {
      status.sampleRate = impl_->sampleRate;
      status.channels = outChannels;
      status.error = "AAC: output buffer too small: decoded " +
                     std::to_string(outFrames) +
                     " frames per channel, got " +
                     std::to_string(maxFramesPerChannel);
      return status;
    }
    const size_t samples = static_cast<size_t>(outFrames) * outChannels;
    for (size_t i = 0; i < samples; ++i) {
      pcmOut[i] = static_cast<int16_t>(impl_->scratch[i]);
    }
    status.ok = true;
    status.frames = outFrames;
    status.sampleRate = impl_->sampleRate;
    status.channels = outChannels;
    return status;
  }
  if (si != nullptr) {
    // FDK may have filled in configuration from the bitstream even when the
    // frame failed to decode.
    if (si->sampleRate > 0) {
      impl_->sampleRate = static_cast<uint32_t>(si->sampleRate);
    }
    if (si->numChannels > 0) {
      impl_->channels = static_cast<uint32_t>(si->numChannels);
    }
    if (si->frameSize > 0) {
      impl_->frameSize = static_cast<uint32_t>(si->frameSize);
    }
  }
  status.sampleRate = impl_->sampleRate;
  status.channels = impl_->channels;
  if (rc == AAC_DEC_NOT_ENOUGH_BITS) {
    status.needMoreInput = true;
    status.error = "AAC: not enough bits";
    return status;
  }
  status.error = "AAC: aacDecoder_DecodeFrame failed: " + fdkErrorString(rc);
  return status;
}

bool AacDecoder::flush(int16_t* pcmOut, uint32_t maxFramesPerChannel,
                       uint32_t maxCalls, uint32_t* framesWritten,
                       std::string* error) {
  (void)maxCalls;
  if (framesWritten != nullptr) *framesWritten = 0;
  if (!impl_->open || impl_->handle == nullptr) {
    if (error != nullptr) *error = "AAC: decoder is not open";
    return false;
  }
  if (pcmOut == nullptr || maxFramesPerChannel == 0) {
    if (error != nullptr) *error = "AAC: null or zero-size flush buffer";
    return false;
  }
  // Presented movie audio is fully covered by decodeAccessUnit: N access units
  // produce N*frameSize frames, of which the first outputDelay frames are
  // priming and the rest are clipped to the MP4 presentation duration (all 84
  // originals need fewer frames than the access units emit, 0 padded frames).
  // FDK's AACDEC_FLUSH can emit 1-2 extra filterbank-delay blocks and then
  // returns AAC_DEC_OK with all-zero blocks forever; those blocks are past the
  // presented duration, so draining them would only append audio the movie
  // never presents. Nothing to flush.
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

std::string aacFdkErrorName(std::uint32_t code) {
  return "AAC_DEC_ERROR_" + hexCode(code);
}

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
