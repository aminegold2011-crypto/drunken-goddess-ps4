#include "dg/audio/mixer.hpp"

#include <algorithm>
#include <cmath>
#include <stdexcept>
#include <utility>

namespace dg::audio {

namespace {

constexpr size_t kStreamChunkFrames = 1024;
constexpr size_t kStreamCompactThreshold = 256;
constexpr size_t kMaxVoicesLimit = 4096;
constexpr double kPiOver4 = 0.78539816339744830961566084581988;

inline float clampGain(float value) noexcept {
  if (!(value > 0.0f)) { // negative or NaN
    return 0.0f;
  }
  return value > kMaxGain ? kMaxGain : value;
}

inline float clampPan(float value) noexcept {
  if (!(value == value)) { // NaN
    return 0.0f;
  }
  if (value > 1.0f) {
    return 1.0f;
  }
  if (value < -1.0f) {
    return -1.0f;
  }
  return value;
}

inline float lerpSample(float a, float b, double frac) noexcept {
  if (!(frac > 0.0)) {
    return a;
  }
  if (frac >= 1.0) {
    return b;
  }
  return static_cast<float>(static_cast<double>(a) +
                            (static_cast<double>(b) - static_cast<double>(a)) * frac);
}

} // namespace

bool isValidBus(BusId bus) noexcept {
  return static_cast<size_t>(bus) < kBusCount;
}

const char* busName(BusId bus) noexcept {
  switch (bus) {
    case BusId::Master: return "Master";
    case BusId::BGM: return "BGM";
    case BusId::SFX: return "SFX";
    case BusId::Voice: return "Voice";
    case BusId::UI: return "UI";
    default: return "Invalid";
  }
}

Mixer::Mixer(uint32_t sampleRate, size_t maxVoices)
    : sampleRate_(sampleRate), maxVoices_(maxVoices) {
  if (sampleRate_ == 0) {
    throw std::invalid_argument("Mixer sample rate must be > 0");
  }
  if (maxVoices_ == 0 || maxVoices_ > kMaxVoicesLimit) {
    throw std::invalid_argument("Mixer maxVoices must be in [1, 4096]");
  }
  voices_.resize(maxVoices_);
  streamReadScratch_.resize(kStreamChunkFrames * kMixChannels, 0.0f);
}

Mixer::~Mixer() = default;

void Mixer::setBusVolume(BusId bus, float volume) noexcept {
  if (!isValidBus(bus)) {
    return;
  }
  buses_[busIndex(bus)].volume = clampGain(volume);
}

float Mixer::busVolume(BusId bus) const noexcept {
  if (!isValidBus(bus)) {
    return 0.0f;
  }
  return buses_[busIndex(bus)].volume;
}

void Mixer::setBusMuted(BusId bus, bool muted) noexcept {
  if (!isValidBus(bus)) {
    return;
  }
  buses_[busIndex(bus)].muted = muted;
}

bool Mixer::busMuted(BusId bus) const noexcept {
  if (!isValidBus(bus)) {
    return true;
  }
  return buses_[busIndex(bus)].muted;
}

Mixer::Voice* Mixer::allocateVoiceSlot() noexcept {
  for (Voice& voice : voices_) {
    if (!voice.active) {
      return &voice;
    }
  }
  return nullptr;
}

VoiceHandle Mixer::activateVoice(Voice&& voice) {
  Voice* slot = allocateVoiceSlot();
  if (slot == nullptr) {
    return kInvalidVoiceHandle;
  }
  *slot = std::move(voice);
  slot->active = true;
  slot->handle = ++nextHandle_;
  if (slot->handle == kInvalidVoiceHandle) { // wrap-around guard (not reachable in practice)
    slot->handle = ++nextHandle_;
  }
  ++activeVoices_;
  stats_.voicesStarted += 1;
  if (activeVoices_ > stats_.peakActiveVoices) {
    stats_.peakActiveVoices = activeVoices_;
  }
  return slot->handle;
}

void Mixer::releaseVoice(Voice& voice) noexcept {
  if (!voice.active) {
    return;
  }
  voice.active = false;
  voice.clip.reset();
  voice.stream.reset();
  voice.fifo.clear(); // keep capacity so natural voice end does not deallocate on the audio thread
  voice.streamExhausted = false;
  voice.position = 0.0;
  if (activeVoices_ > 0) {
    --activeVoices_;
  }
  stats_.voicesFinished += 1;
}

Mixer::Voice* Mixer::findActiveVoice(VoiceHandle handle) noexcept {
  if (handle == kInvalidVoiceHandle) {
    return nullptr;
  }
  for (Voice& voice : voices_) {
    if (voice.active && voice.handle == handle) {
      return &voice;
    }
  }
  return nullptr;
}

const Mixer::Voice* Mixer::findActiveVoice(VoiceHandle handle) const noexcept {
  if (handle == kInvalidVoiceHandle) {
    return nullptr;
  }
  for (const Voice& voice : voices_) {
    if (voice.active && voice.handle == handle) {
      return &voice;
    }
  }
  return nullptr;
}

VoiceHandle Mixer::addOneShot(std::shared_ptr<const AudioClip> clip, const VoiceParams& params) {
  if (!clip || clip->frameCount() == 0) {
    return kInvalidVoiceHandle;
  }
  if (!isValidBus(params.bus)) {
    return kInvalidVoiceHandle;
  }
  if (activeVoices_ >= maxVoices_) {
    return kInvalidVoiceHandle;
  }
  Voice voice;
  voice.streaming = false;
  voice.bus = params.bus;
  voice.volume = clampGain(params.volume);
  voice.pan = clampPan(params.pan);
  voice.loop = params.loop;
  voice.sourceSampleRate = clip->sampleRate();
  voice.sourceChannels = clip->channels();
  voice.clip = std::move(clip);
  return activateVoice(std::move(voice));
}

VoiceHandle Mixer::addStreaming(std::shared_ptr<AudioStream> stream, const VoiceParams& params) {
  if (!stream) {
    return kInvalidVoiceHandle;
  }
  const uint32_t streamRate = stream->sampleRate();
  const uint16_t streamChannels = stream->channels();
  if (streamRate == 0 || (streamChannels != 1 && streamChannels != 2)) {
    return kInvalidVoiceHandle;
  }
  if (!isValidBus(params.bus)) {
    return kInvalidVoiceHandle;
  }
  if (activeVoices_ >= maxVoices_) {
    return kInvalidVoiceHandle;
  }
  Voice voice;
  voice.streaming = true;
  voice.bus = params.bus;
  voice.volume = clampGain(params.volume);
  voice.pan = clampPan(params.pan);
  voice.loop = params.loop;
  voice.sourceSampleRate = streamRate;
  voice.sourceChannels = streamChannels;
  voice.stream = std::move(stream);
  voice.fifo.reserve(kStreamChunkFrames * 4 * static_cast<size_t>(streamChannels));
  return activateVoice(std::move(voice));
}

bool Mixer::setVoiceVolume(VoiceHandle handle, float volume) noexcept {
  Voice* voice = findActiveVoice(handle);
  if (voice == nullptr) {
    return false;
  }
  voice->volume = clampGain(volume);
  return true;
}

bool Mixer::setVoicePan(VoiceHandle handle, float pan) noexcept {
  Voice* voice = findActiveVoice(handle);
  if (voice == nullptr) {
    return false;
  }
  voice->pan = clampPan(pan);
  return true;
}

bool Mixer::setVoiceLoop(VoiceHandle handle, bool loop) noexcept {
  Voice* voice = findActiveVoice(handle);
  if (voice == nullptr) {
    return false;
  }
  voice->loop = loop;
  if (loop && voice->streaming) {
    // Allow a previously exhausted stream to attempt a rewind again if looping is enabled.
    voice->streamExhausted = false;
  }
  return true;
}

bool Mixer::stopVoice(VoiceHandle handle) noexcept {
  Voice* voice = findActiveVoice(handle);
  if (voice == nullptr) {
    return false;
  }
  releaseVoice(*voice);
  return true;
}

bool Mixer::isVoiceActive(VoiceHandle handle) const noexcept {
  return findActiveVoice(handle) != nullptr;
}

void Mixer::stopAllVoices() noexcept {
  for (Voice& voice : voices_) {
    if (voice.active) {
      releaseVoice(voice);
    }
  }
}

size_t Mixer::appendStreamFrames(Voice& voice, size_t wantFrames) {
  const size_t want = std::min(wantFrames, kStreamChunkFrames);
  if (want == 0) {
    return 0;
  }
  const size_t got = voice.stream->readFrames(streamReadScratch_.data(), want);
  const size_t clamped = std::min(got, want);
  if (clamped == 0) {
    return 0;
  }
  const size_t channels = static_cast<size_t>(voice.sourceChannels);
  const size_t sampleCount = clamped * channels;
  voice.fifo.insert(voice.fifo.end(), streamReadScratch_.begin(),
                    streamReadScratch_.begin() + static_cast<std::ptrdiff_t>(sampleCount));
  return clamped;
}

void Mixer::ensureStreamFrames(Voice& voice, size_t neededFrames) {
  const size_t channels = static_cast<size_t>(voice.sourceChannels);
  while (!voice.streamExhausted && voice.fifo.size() / channels < neededFrames) {
    const size_t available = voice.fifo.size() / channels;
    const size_t want = std::max(neededFrames - available, kStreamChunkFrames);
    if (appendStreamFrames(voice, want) > 0) {
      continue;
    }
    // EOF: for looping streams try one rewind and append across the loop boundary so
    // linear interpolation stays seamless. Empty/unrewindable streams end the voice.
    if (voice.loop && voice.stream->rewind() && appendStreamFrames(voice, want) > 0) {
      continue;
    }
    voice.streamExhausted = true;
  }
}

Mixer::FrameResult Mixer::renderClipFrame(Voice& voice, float gainL, float gainR,
                                          float& outL, float& outR) {
  const AudioClip& clip = *voice.clip;
  const size_t frameCount = clip.frameCount();
  if (frameCount == 0) {
    return FrameResult::Finished;
  }
  const double length = static_cast<double>(frameCount);
  if (voice.loop) {
    if (voice.position >= length || voice.position < 0.0) {
      voice.position = std::fmod(voice.position, length);
      if (voice.position < 0.0) {
        voice.position += length;
      }
    }
  } else if (voice.position >= length) {
    return FrameResult::Finished;
  }

  const size_t i0 = static_cast<size_t>(voice.position);
  const double frac = voice.position - static_cast<double>(i0);
  size_t i1 = i0 + 1;
  if (i1 >= frameCount) {
    i1 = voice.loop ? 0 : (frameCount - 1);
  }

  const float* data = clip.data();
  float sL = 0.0f;
  float sR = 0.0f;
  if (voice.sourceChannels == 1) {
    const float value = lerpSample(data[i0], data[i1], frac);
    sL = value;
    sR = value;
  } else {
    const size_t base0 = i0 * 2;
    const size_t base1 = i1 * 2;
    sL = lerpSample(data[base0], data[base1], frac);
    sR = lerpSample(data[base0 + 1], data[base1 + 1], frac);
  }

  voice.position += static_cast<double>(voice.sourceSampleRate) / static_cast<double>(sampleRate_);
  bool final = false;
  if (voice.loop) {
    if (voice.position >= length) {
      voice.position = std::fmod(voice.position, length);
    }
  } else {
    final = voice.position >= length;
  }

  outL = sL * gainL;
  outR = sR * gainR;
  return final ? FrameResult::ProducedFinal : FrameResult::Produced;
}

Mixer::FrameResult Mixer::renderStreamFrame(Voice& voice, float gainL, float gainR,
                                            float& outL, float& outR) {
  if (voice.streamExhausted && voice.fifo.empty()) {
    return FrameResult::Finished;
  }
  const size_t channels = static_cast<size_t>(voice.sourceChannels);
  size_t i0 = static_cast<size_t>(voice.position);
  if (i0 >= kStreamCompactThreshold) {
    const size_t framesNow = voice.fifo.size() / channels;
    const size_t drop = std::min(i0, framesNow);
    if (drop > 0) {
      voice.fifo.erase(voice.fifo.begin(),
                       voice.fifo.begin() + static_cast<std::ptrdiff_t>(drop * channels));
      voice.position -= static_cast<double>(drop);
      i0 = static_cast<size_t>(voice.position);
    }
  }

  ensureStreamFrames(voice, i0 + 2);
  const size_t available = voice.fifo.size() / channels;
  if (i0 >= available) {
    return FrameResult::Finished;
  }
  const size_t i1 = (i0 + 1 < available) ? (i0 + 1) : i0;
  const double frac = voice.position - static_cast<double>(i0);
  const float* frame0 = voice.fifo.data() + i0 * channels;
  const float* frame1 = voice.fifo.data() + i1 * channels;

  float sL = 0.0f;
  float sR = 0.0f;
  if (channels == 1) {
    const float value = lerpSample(frame0[0], frame1[0], frac);
    sL = value;
    sR = value;
  } else {
    sL = lerpSample(frame0[0], frame1[0], frac);
    sR = lerpSample(frame0[1], frame1[1], frac);
  }

  voice.position += static_cast<double>(voice.sourceSampleRate) / static_cast<double>(sampleRate_);
  const bool final = voice.streamExhausted && voice.position >= static_cast<double>(available);

  outL = sL * gainL;
  outR = sR * gainR;
  return final ? FrameResult::ProducedFinal : FrameResult::Produced;
}

void Mixer::mixAndMaster(float* out, size_t frames) {
  const size_t busSamples = frames * kMixChannels;
  busScratch_.assign(busSamples * kBusCount, 0.0f);

  for (Voice& voice : voices_) {
    if (!voice.active) {
      continue;
    }
    float gainL = 0.0f;
    float gainR = 0.0f;
    if (voice.sourceChannels == 1) {
      const double angle = (static_cast<double>(voice.pan) + 1.0) * kPiOver4;
      gainL = static_cast<float>(static_cast<double>(voice.volume) * std::cos(angle));
      gainR = static_cast<float>(static_cast<double>(voice.volume) * std::sin(angle));
    } else {
      const float leftBalance = voice.pan > 0.0f ? (1.0f - voice.pan) : 1.0f;
      const float rightBalance = voice.pan < 0.0f ? (1.0f + voice.pan) : 1.0f;
      gainL = voice.volume * leftBalance;
      gainR = voice.volume * rightBalance;
    }

    const size_t busOffset = busIndex(voice.bus) * busSamples;
    for (size_t frame = 0; frame < frames; ++frame) {
      float sampleL = 0.0f;
      float sampleR = 0.0f;
      const FrameResult result = voice.streaming
                                     ? renderStreamFrame(voice, gainL, gainR, sampleL, sampleR)
                                     : renderClipFrame(voice, gainL, gainR, sampleL, sampleR);
      if (result == FrameResult::Finished) {
        releaseVoice(voice);
        break;
      }
      const size_t index = busOffset + frame * kMixChannels;
      busScratch_[index] += sampleL;
      busScratch_[index + 1] += sampleR;
      if (result == FrameResult::ProducedFinal) {
        releaseVoice(voice);
        break;
      }
    }
  }

  const float masterGain = buses_[busIndex(BusId::Master)].effectiveGain();
  float busGains[kBusCount];
  busGains[busIndex(BusId::Master)] = 1.0f;
  for (size_t b = 1; b < kBusCount; ++b) {
    busGains[b] = buses_[b].effectiveGain();
  }

  for (size_t frame = 0; frame < frames; ++frame) {
    const size_t frameIndex = frame * kMixChannels;
    float sumL = busScratch_[frameIndex]; // Master bus accumulator (bus index 0)
    float sumR = busScratch_[frameIndex + 1];
    for (size_t b = 1; b < kBusCount; ++b) {
      const float gain = busGains[b];
      if (gain == 0.0f) {
        continue;
      }
      const size_t index = b * busSamples + frameIndex;
      sumL += busScratch_[index] * gain;
      sumR += busScratch_[index + 1] * gain;
    }
    out[frameIndex] = clampSample(sumL * masterGain);
    out[frameIndex + 1] = clampSample(sumR * masterGain);
  }

  stats_.framesRendered += frames;
}

void Mixer::renderFloat(float* interleavedStereo, size_t frames) {
  if (interleavedStereo == nullptr || frames == 0) {
    return;
  }
  mixAndMaster(interleavedStereo, frames);
}

void Mixer::renderInt16(int16_t* interleavedStereo, size_t frames) {
  if (interleavedStereo == nullptr || frames == 0) {
    return;
  }
  floatScratch_.resize(frames * kMixChannels);
  mixAndMaster(floatScratch_.data(), frames);
  convertFloatToPcm16(floatScratch_.data(), interleavedStereo, frames * kMixChannels);
}

} // namespace dg::audio
