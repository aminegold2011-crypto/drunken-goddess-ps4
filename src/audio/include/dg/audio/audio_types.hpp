#pragma once

#include <cstddef>
#include <cstdint>

namespace dg::audio {

// The clean-room runtime mixes at 48 kHz stereo by default (PS4 audio output target).
constexpr uint32_t kMixSampleRate = 48000;
constexpr uint16_t kMixChannels = 2;
constexpr size_t kDefaultBlockFrames = 256; // 5.33 ms at 48 kHz; PS4 AudioOut grain size
constexpr float kMaxGain = 4.0f;            // headroom above unity for voice/bus gain

enum class SampleFormat : uint8_t {
  Float32 = 0, // interleaved 32-bit IEEE float, nominal range [-1, 1]
  Int16 = 1,   // interleaved signed 16-bit PCM, range [-32767, 32767]
};

struct AudioSpec {
  uint32_t sampleRate = kMixSampleRate;
  uint16_t channels = kMixChannels;
};

inline constexpr bool operator==(const AudioSpec& a, const AudioSpec& b) noexcept {
  return a.sampleRate == b.sampleRate && a.channels == b.channels;
}

inline constexpr bool operator!=(const AudioSpec& a, const AudioSpec& b) noexcept {
  return !(a == b);
}

inline constexpr const char* sampleFormatName(SampleFormat format) noexcept {
  return format == SampleFormat::Float32 ? "float32" : "int16";
}

// Clamp to [-1, 1]; NaN collapses to 0 so a bad source sample cannot poison the mix.
float clampSample(float value) noexcept;

// Symmetric int16 quantization: lround(clamp(value, -1, 1) * 32767). Output range is
// [-32767, 32767]; -32768 is never produced by the mixer (it is accepted on input).
int16_t floatToPcm16(float value) noexcept;

// Normalize PCM16 to float in [-1, 1] using 1/32767 (so 32767 -> 1.0).
float pcm16ToFloat(int16_t value) noexcept;

void convertFloatToPcm16(const float* source, int16_t* destination, size_t sampleCount) noexcept;
void convertPcm16ToFloat(const int16_t* source, float* destination, size_t sampleCount) noexcept;

} // namespace dg::audio
