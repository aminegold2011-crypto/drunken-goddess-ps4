// In-tree AAC-LC decoder wrapper for PS4 movie audio (task fix05).
//
// Compiled only when DG_VIDEO_ENABLE_AAC=ON (CMake option
// DG_VIDEO_ENABLE_AAC, requires DG_AAC_INCLUDE_DIR containing
// aacdecoder_lib.h and DG_AAC_LIBRARY built by scripts/ps4/ci/build-aac.sh,
// which compiles the decoder subset of FDK-AAC v2.0.3 for host and Orbis).
//
// The wrapper consumes raw AAC access units produced by Mp4Demuxer
// (Mp4Demuxer::readAudioSample/audioSampleData +
// Mp4AudioTrackInfo::audioSpecificConfig) and writes interleaved signed
// 16-bit little-endian PCM. With DG_VIDEO_ENABLE_AAC unset the class compiles
// to a fail-closed stub that reports a diagnostic instead of pretending to
// decode.
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

namespace dg::video {

// True when this translation unit was compiled with DG_VIDEO_ENABLE_AAC=1
// and therefore links a real AAC decoder.
bool aacDecoderCompiled() noexcept;

// Returns the FDK-AAC AAC_DECODER_ERROR name for a numeric code
// (e.g. 0x1002 -> "AAC_DEC_NOT_ENOUGH_BITS", 0x4004 ->
// "AAC_DEC_DECODE_FRAME_ERROR"). Unknown codes are formatted as
// "AAC_DEC_ERROR_0x...". Used for diagnostics and error strings.
std::string aacFdkErrorName(std::uint32_t code);

struct AacDecoderInfo {
  uint32_t sampleRate = 0;
  uint32_t channels = 0;
  uint32_t frameSize = 0;  // PCM frames per channel produced per AAC AU
  // Decoder priming delay in PCM frames (informational). For AAC-LC this is
  // the nominal 1024 frames (= frameSize) once open() succeeds; FDK's actual
  // reported value replaces it after the first decoded access unit.
  uint32_t outputDelay = 0;
};

struct AacDecodeStatus {
  bool ok = false;
  // True only when FDK reported AAC_DEC_NOT_ENOUGH_BITS (no complete access
  // unit was buffered, frames is 0). Note: FDK's raw transport (TT_MP4_RAW)
  // treats every Fill+DecodeFrame pair as exactly one access unit; a split or
  // truncated access unit is NOT detected as needMoreInput - FDK reports a
  // decode error (e.g. AAC_DEC_DECODE_FRAME_ERROR / AAC_DEC_UNKNOWN) instead.
  // Callers must pass complete access units (as delivered by Mp4Demuxer) and
  // reopen() the decoder after any failed decode before resuming, because the
  // failed call can leave the overlap-add history tainted.
  bool needMoreInput = false;
  // PCM frames per channel written to the caller's output buffer.
  uint32_t frames = 0;
  uint32_t sampleRate = 0;
  uint32_t channels = 0;
  std::string error;
};

class AacDecoder {
 public:
  AacDecoder();
  ~AacDecoder();

  AacDecoder(const AacDecoder&) = delete;
  AacDecoder& operator=(const AacDecoder&) = delete;

  // Opens the raw (no ADTS) AAC decoder and applies the MP4
  // AudioSpecificConfig bytes (esds DecoderSpecificInfo). Reopening closes
  // any previous instance first. The baseline fields of the
  // AudioSpecificConfig (audio object type, sampling frequency, channel
  // configuration) are parsed up front so info() reports the real stream
  // parameters immediately after open(), before the first decode (FDK's
  // CStreamInfo is still zeroed at that point).
  bool open(const std::vector<uint8_t>& audioSpecificConfig,
            std::string* error = nullptr);
  void close();
  bool isOpen() const noexcept;

  // Decodes one complete raw AAC access unit into interleaved S16 PCM.
  // `pcmOut` holds up to `maxFramesPerChannel * channels` int16 samples and
  // `maxFramesPerChannel` must be at least info().frameSize (1024 for
  // AAC-LC). If the caller's buffer is too small the call fails BEFORE the
  // access unit is fed to FDK, so the same access unit can be retried with a
  // larger buffer without losing or shifting audio.
  AacDecodeStatus decodeAccessUnit(const uint8_t* data, uint32_t size,
                                   int16_t* pcmOut,
                                   uint32_t maxFramesPerChannel);

  // End-of-stream drain. Validated no-op for MP4 movie audio: decodeAccessUnit
  // already returns frameSize frames per access unit, and the presentation is
  // (first outputDelay frames trimmed off) clipped to the MP4 duration. FDK's
  // AACDEC_FLUSH can emit 1-2 extra filterbank-delay blocks (the tail of the
  // final access units) and then returns AAC_DEC_OK with all-zero blocks
  // indefinitely; those blocks lie past the presented duration and never
  // belong to the movie. flush() therefore writes nothing, sets
  // *framesWritten = 0 and returns true. It returns false only when the
  // decoder is not open or the output buffer arguments are invalid.
  bool flush(int16_t* pcmOut, uint32_t maxFramesPerChannel,
             uint32_t maxCalls, uint32_t* framesWritten,
             std::string* error = nullptr);

  AacDecoderInfo info() const noexcept;

 private:
  struct Impl;
  std::unique_ptr<Impl> impl_;
};

}  // namespace dg::video
