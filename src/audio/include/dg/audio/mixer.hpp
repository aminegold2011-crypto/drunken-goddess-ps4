#pragma once

#include "dg/audio/audio_clip.hpp"
#include "dg/audio/audio_stream.hpp"
#include "dg/audio/audio_types.hpp"

#include <cstddef>
#include <cstdint>
#include <memory>
#include <vector>

namespace dg::audio {

// Mixer buses. Voices accumulate into their target bus; non-master buses are summed with
// their bus gain, then the Master bus gain is applied once to the final stereo mix.
// Voices routed directly to Master therefore receive Master gain exactly once.
enum class BusId : uint8_t {
  Master = 0,
  BGM = 1,
  SFX = 2,
  Voice = 3,
  UI = 4,
  Count = 5,
};

constexpr size_t kBusCount = static_cast<size_t>(BusId::Count);

constexpr size_t busIndex(BusId bus) noexcept { return static_cast<size_t>(bus); }
bool isValidBus(BusId bus) noexcept;
const char* busName(BusId bus) noexcept;

// Per-voice mix parameters.
//   volume: linear gain, clamped to [0, kMaxGain] (4.0)
//   pan:    -1 = full left, 0 = center, +1 = full right, clamped to [-1, 1]
//           mono source: constant-power pan law (center = cos(pi/4) = 0.7071 per channel,
//                        total power constant 1.0, hard pan puts full gain on one side)
//           stereo source: balance law (center = unity on both channels, pan right
//                          attenuates left by (1 - pan), pan left attenuates right by (1 + pan))
//   loop:   repeat source until stopped; streaming loops require AudioStream::rewind()
//           to return true, otherwise playback stops at the first EOF.
struct VoiceParams {
  BusId bus = BusId::SFX;
  float volume = 1.0f;
  float pan = 0.0f;
  bool loop = false;
};

using VoiceHandle = uint64_t;
constexpr VoiceHandle kInvalidVoiceHandle = 0;

struct MixerStats {
  uint64_t voicesStarted = 0;  // successfully added voices (one-shot + streaming)
  uint64_t voicesFinished = 0; // voices released by natural end, stopVoice or stopAllVoices
  uint64_t framesRendered = 0; // total stereo frames rendered
  uint32_t peakActiveVoices = 0;
};

// Single-threaded software mixer. Output is always interleaved stereo at sampleRate()
// (48 kHz by default). Sources are mono or stereo at any positive sample rate; they are
// resampled to the mixer rate with linear interpolation (sources already at the mixer
// rate are copied bit-exactly).
//
// Threading: not thread-safe. All calls (control and render) must be serialized by the
// caller; see docs/audio/PS4_AUDIO_BACKEND.md for the control-thread/audio-thread split.
class Mixer {
public:
  explicit Mixer(uint32_t sampleRate = kMixSampleRate, size_t maxVoices = 64);
  ~Mixer();

  Mixer(const Mixer&) = delete;
  Mixer& operator=(const Mixer&) = delete;
  Mixer(Mixer&&) = delete;
  Mixer& operator=(Mixer&&) = delete;

  uint32_t sampleRate() const noexcept { return sampleRate_; }
  size_t maxVoices() const noexcept { return maxVoices_; }

  // Bus volume is clamped to [0, kMaxGain]. Mute overrides volume without losing it.
  // Calls with an out-of-range BusId are ignored; busVolume() returns 0 and
  // busMuted() returns true for an invalid BusId.
  void setBusVolume(BusId bus, float volume) noexcept;
  float busVolume(BusId bus) const noexcept;
  void setBusMuted(BusId bus, bool muted) noexcept;
  bool busMuted(BusId bus) const noexcept;

  // Voice creation. Returns kInvalidVoiceHandle (and changes nothing) when:
  //   - clip/stream is null or malformed (zero rate, unsupported channel count, empty)
  //   - params.bus is not a valid BusId
  //   - the active voice limit maxVoices() is reached
  VoiceHandle addOneShot(std::shared_ptr<const AudioClip> clip,
                         const VoiceParams& params = VoiceParams{});
  VoiceHandle addStreaming(std::shared_ptr<AudioStream> stream,
                           const VoiceParams& params = VoiceParams{});

  // Voice controls. Return false when the handle is unknown or already inactive.
  bool setVoiceVolume(VoiceHandle handle, float volume) noexcept;
  bool setVoicePan(VoiceHandle handle, float pan) noexcept;
  bool setVoiceLoop(VoiceHandle handle, bool loop) noexcept;
  bool stopVoice(VoiceHandle handle) noexcept;

  bool isVoiceActive(VoiceHandle handle) const noexcept;
  uint32_t activeVoiceCount() const noexcept { return activeVoices_; }
  void stopAllVoices() noexcept;

  // Overwrite `frames` stereo frames into interleavedStereo (2 * frames samples).
  // Samples are clamped to [-1, 1] after the Master bus gain.
  // renderInt16() is bit-identical to convertFloatToPcm16() applied to renderFloat().
  void renderFloat(float* interleavedStereo, size_t frames);
  void renderInt16(int16_t* interleavedStereo, size_t frames);

  const MixerStats& stats() const noexcept { return stats_; }

private:
  enum class FrameResult : uint8_t {
    Finished = 0,        // no frame produced; voice is done
    Produced = 1,        // frame produced; voice continues
    ProducedFinal = 2,   // frame produced; voice is done after this frame
  };

  struct BusState {
    float volume = 1.0f;
    bool muted = false;
    float effectiveGain() const noexcept { return muted ? 0.0f : volume; }
  };

  struct Voice {
    VoiceHandle handle = kInvalidVoiceHandle;
    bool active = false;
    bool streaming = false;
    BusId bus = BusId::SFX;
    float volume = 1.0f;
    float pan = 0.0f;
    bool loop = false;
    uint32_t sourceSampleRate = kMixSampleRate;
    uint16_t sourceChannels = kMixChannels;
    double position = 0.0; // source frame position (fractional for resampling)
    std::shared_ptr<const AudioClip> clip;
    std::shared_ptr<AudioStream> stream;
    std::vector<float> fifo; // streaming lookahead, interleaved source frames
    bool streamExhausted = false;
  };

  Voice* findActiveVoice(VoiceHandle handle) noexcept;
  const Voice* findActiveVoice(VoiceHandle handle) const noexcept;
  Voice* allocateVoiceSlot() noexcept;
  VoiceHandle activateVoice(Voice&& voice);
  void releaseVoice(Voice& voice) noexcept;

  void mixAndMaster(float* out, size_t frames);
  FrameResult renderClipFrame(Voice& voice, float gainL, float gainR, float& outL, float& outR);
  FrameResult renderStreamFrame(Voice& voice, float gainL, float gainR, float& outL, float& outR);
  void ensureStreamFrames(Voice& voice, size_t neededFrames);
  size_t appendStreamFrames(Voice& voice, size_t wantFrames);

  uint32_t sampleRate_;
  size_t maxVoices_;
  VoiceHandle nextHandle_ = 0;
  uint32_t activeVoices_ = 0;
  std::vector<Voice> voices_;
  BusState buses_[kBusCount];
  MixerStats stats_;
  std::vector<float> busScratch_;
  std::vector<float> floatScratch_;
  std::vector<float> streamReadScratch_;
};

} // namespace dg::audio
