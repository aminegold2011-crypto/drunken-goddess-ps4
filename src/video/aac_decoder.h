// In-tree AAC-LC decoder wrapper for PS4 movie audio (task fix05).
//
// Compiled only when DG_VIDEO_ENABLE_AAC=ON (CMake option
// DG_VIDEO_ENABLE_AAC, requires DG_AAC_INCLUDE_DIR containing
// aacdecoder_lib.h and DG_AAC_LIBRARY built by scripts/ps4/ci/build-aac.sh,
// which compiles the decoder subset of FDK-AAC v2.0.3 for host and Orbis).
//
// The wrapper consumes raw AAC access units produced by Mp4Demuxer
// (Mp4Demuxer::readAudioSample + Mp4AudioTrackInfo::audioSpecificConfig) and
// writes interleaved signed 16-bit little-endian PCM. With
// DG_VIDEO_ENABLE_AAC unset the class compiles to a fail-closed stub that
// reports a diagnostic instead of pretending to decode.
#pragma once

#include <cstdint>
#include <memory>
#include <string>
#include <vector>

namespace dg::video {

// True when this translation unit was compiled with DG_VIDEO_ENABLE_AAC=1
// and therefore links a real AAC decoder.
bool aacDecoderCompiled() noexcept;

struct AacDecoderInfo {
  uint32_t sampleRate = 0;
  uint32_t channels = 0;
  uint32_t frameSize = 0;  // PCM frames per channel produced per AAC AU
  uint32_t outputDelay = 0;  // decoder priming delay in PCM frames (informational)
};

struct AacDecodeStatus {
  bool ok = false;
  // True when the decoder needs more input bytes before it can emit a frame
  // (truncated or split access unit); frames is 0 in that case.
  bool needMoreInput = false;
  // True when ok is true and a previously buffered incomplete access unit was
  // abandoned because the bytes passed in this call decode as a complete
  // access unit on their own (the pending bytes were corrupt/stray, or the
  // pending budget was exhausted). The discarded bytes produced no PCM; the
  // PCM in this call belongs solely to this call's bytes.
  bool discardedPending = false;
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
  // any previous instance first.
  bool open(const std::vector<uint8_t>& audioSpecificConfig,
            std::string* error = nullptr);
  void close();
  bool isOpen() const noexcept;

  // Decodes one raw AAC access unit into interleaved S16 PCM.
  // `pcmOut` holds up to `maxFramesPerChannel * channels` int16 samples.
  // `maxFramesPerChannel` must be at least one decoder frame (1024 for
  // AAC-LC); smaller buffers are rejected before any bytes are consumed so
  // the access unit is never dropped. A split/truncated access unit is
  // buffered and reported with needMoreInput=true; passing the remaining
  // bytes in the next call completes and decodes the assembled access unit.
  // If buffered bytes cannot be completed but the current call's bytes decode
  // as a complete access unit on their own (corrupt/stray AU followed by a
  // valid AU, or the pending budget exhausted), the pending bytes are
  // discarded and the current AU decodes with discardedPending=true instead
  // of poisoning all following access units. Raw AAC-LC has no length
  // prefix, so a genuinely corrupt AU is buffered on its own call just like a
  // prefix of a split AU; the next call resolves which one it was.
  AacDecodeStatus decodeAccessUnit(const uint8_t* data, uint32_t size,
                                   int16_t* pcmOut,
                                   uint32_t maxFramesPerChannel);

  // End-of-stream drain. Raw AAC-LC has no delayed tail beyond the frames
  // already emitted by decodeAccessUnit (the 1024-frame priming delay is at
  // the head and reported as outputDelay). FDK's AACDEC_FLUSH keeps returning
  // AAC_DEC_OK with 1024 all-zero concealment frames indefinitely, so flush()
  // writes nothing, sets *framesWritten = 0 and returns true. It returns false
  // only when the decoder is not open or the output buffer arguments are
  // invalid.
  bool flush(int16_t* pcmOut, uint32_t maxFramesPerChannel,
             uint32_t maxCalls, uint32_t* framesWritten,
             std::string* error = nullptr);

  // Stream parameters. Populated from the AudioSpecificConfig at open() (and
  // refreshed from FDK's CStreamInfo after decoding), so sampleRate/channels
  // are valid before the first decodeAccessUnit() call.
  AacDecoderInfo info() const noexcept;

 private:
  struct Impl;
  std::unique_ptr<Impl> impl_;
};

}  // namespace dg::video
