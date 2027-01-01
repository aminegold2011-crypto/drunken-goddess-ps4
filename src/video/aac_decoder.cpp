// In-tree AAC-LC decoder wrapper for PS4 movie audio (task fix05).
#include "video/aac_decoder.h"

#ifdef DG_VIDEO_ENABLE_AAC
#include "aacdecoder_lib.h"
#endif

namespace dg::video {
namespace {

std::string fdkErrorString(std::uint32_t code) {
  switch (code) {
    case 0: return "AAC_DEC_OK";
    case 1: return "AAC_DEC_OUT_OF_MEMORY";
    case 2: return "AAC_DEC_UNKNOWN";
    case 5: return "AAC_DEC_NOT_ENOUGH_BITS";
    case 6: return "AAC_DEC_INVALID_HANDLE";
    case 7: return "AAC_DEC_UNSUPPORTED_AOT";
    case 8: return "AAC_DEC_UNSUPPORTED_FORMAT";
    case 9: return "AAC_DEC_UNSUPPORTED_ER_FORMAT";
    case 10: return "AAC_DEC_UNSUPPORTED_EPCONFIG";
    case 11: return "AAC_DEC_UNSUPPORTED_MULTILAYER";
    case 12: return "AAC_DEC_UNSUPPORTED_CHANNELCONFIG";
    case 13: return "AAC_DEC_UNSUPPORTED_SAMPLINGRATE";
    case 14: return "AAC_DEC_INVALID_SBR_CONFIG";
    case 15: return "AAC_DEC_SET_PARAM_FAIL";
    case 16: return "AAC_DEC_NEED_TO_RESTART";
    case 17: return "AAC_DEC_TRANSPORT_SYNC_ERROR";
    case 18: return "AAC_DEC_NOT_ENOUGH_BITS";
    case 19: return "AAC_DEC_PARSE_ERROR";
    case 20: return "AAC_DEC_UNSUPPORTED_EXTENSION_PAYLOAD";
    case 21: return "AAC_DEC_DECODE_FRAME_ERROR";
    case 22: return "AAC_DEC_CRC_ERROR";
    case 23: return "AAC_DEC_INVALID_CODE_BOOK";
    case 24: return "AAC_DEC_UNSUPPORTED_PREDICTION";
    case 25: return "AAC_DEC_UNSUPPORTED_CCE";
    case 26: return "AAC_DEC_UNSUPPORTED_LFE";
    case 27: return "AAC_DEC_UNSUPPORTED_GAIN_CONTROL_DATA";
    case 28: return "AAC_DEC_UNSUPPORTED_SBA";
    case 29: return "AAC_DEC_UNSUPPORTED_TPD";
    case 30: return "AAC_DEC_TPD_ELEMENT_FAILURE";
    case 31: return "AAC_DEC_UNSUPPORTED_CHANNELTYPE";
    case 32: return "AAC_DEC_UNSUPPORTED_FILL_SCE";
    case 33: return "AAC_DEC_UNSUPPORTED_FILL_CPE";
    default: return "AAC_DEC_ERROR_" + std::to_string(code);
  }
}

}  // namespace

#ifdef DG_VIDEO_ENABLE_AAC

bool aacDecoderCompiled() noexcept { return true; }

struct AacDecoder::Impl {
  HANDLE_AACDECODER handle = nullptr;
  // Output staging: FDK writes up to frameSize*channels INT_PCM samples.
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
    if (si->sampleRate > 0) impl_->sampleRate = static_cast<uint32_t>(si->sampleRate);
    if (si->numChannels > 0) impl_->channels = static_cast<uint32_t>(si->numChannels);
    if (si->frameSize > 0) impl_->frameSize = static_cast<uint32_t>(si->frameSize);
    impl_->outputDelay = static_cast<uint32_t>(si->outputDelay);
  }
  if (impl_->channels == 0) impl_->channels = 2;
  if (impl_->frameSize == 0) impl_->frameSize = 1024;
  impl_->scratch.resize(static_cast<size_t>(impl_->frameSize) * impl_->channels * 2);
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
  UCHAR* inPtr = const_cast<UCHAR*>(data);
  UINT inLen = size;
  UINT bytesValid = size;
  AAC_DECODER_ERROR rc = aacDecoder_Fill(impl_->handle, &inPtr, &inLen, &bytesValid);
  if (rc != AAC_DEC_OK) {
    status.error = "AAC: aacDecoder_Fill failed: " + fdkErrorString(rc);
    return status;
  }
  const CStreamInfo* si = aacDecoder_GetStreamInfo(impl_->handle);
  uint32_t channels = impl_->channels;
  uint32_t frameSize = impl_->frameSize;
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
  rc = aacDecoder_DecodeFrame(
      impl_->handle, impl_->scratch.data(),
      static_cast<INT>(impl_->scratch.size() / channels * channels), 0);
  if (rc == AAC_DEC_OK) {
    if (frameSize > maxFramesPerChannel) {
      status.error = "AAC: output buffer too small for " +
                     std::to_string(frameSize) + " frames";
      return status;
    }
    const size_t samples = static_cast<size_t>(frameSize) * channels;
    for (size_t i = 0; i < samples; ++i) {
      pcmOut[i] = static_cast<int16_t>(impl_->scratch[i]);
    }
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
    status.ok = true;
    status.frames = frameSize;
    status.sampleRate = impl_->sampleRate;
    status.channels = channels;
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
  const uint32_t channels = impl_->channels == 0 ? 2 : impl_->channels;
  for (uint32_t call = 0; call < maxCalls; ++call) {
    const CStreamInfo* si = aacDecoder_GetStreamInfo(impl_->handle);
    uint32_t frameSize = impl_->frameSize == 0 ? 1024 : impl_->frameSize;
    if (si != nullptr && si->frameSize > 0) {
      frameSize = static_cast<uint32_t>(si->frameSize);
    }
    if (frameSize > maxFramesPerChannel - written) break;
    const size_t scratchNeeded = static_cast<size_t>(frameSize) * channels;
    if (impl_->scratch.size() < scratchNeeded) impl_->scratch.resize(scratchNeeded);
    AAC_DECODER_ERROR rc = aacDecoder_DecodeFrame(
        impl_->handle, impl_->scratch.data(),
        static_cast<INT>(impl_->scratch.size()), AACDEC_FLUSH);
    if (rc != AAC_DEC_OK) {
      // No further delayed samples available (or error): stop flushing.
      break;
    }
    int16_t* dst = pcmOut + static_cast<size_t>(written) * channels;
    for (size_t i = 0; i < scratchNeeded; ++i) {
      dst[i] = static_cast<int16_t>(impl_->scratch[i]);
    }
    written += frameSize;
  }
  if (framesWritten != nullptr) *framesWritten = written;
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
