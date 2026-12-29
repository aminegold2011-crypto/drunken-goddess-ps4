#include "dg/audio/audio_types.hpp"

// <cstdlib> must precede <cmath> for OpenOrbis's libc++/musl headers: their
// <cmath> does `using ::abs;` but musl's <math.h> does not declare abs().
#include <cstdlib>
#include <cmath>

namespace dg::audio {

float clampSample(float value) noexcept {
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

int16_t floatToPcm16(float value) noexcept {
  const float clamped = clampSample(value);
  const long quantized = std::lround(static_cast<double>(clamped) * 32767.0);
  if (quantized > 32767) {
    return 32767;
  }
  if (quantized < -32767) {
    return -32767;
  }
  return static_cast<int16_t>(quantized);
}

float pcm16ToFloat(int16_t value) noexcept {
  return clampSample(static_cast<float>(value) / 32767.0f);
}

void convertFloatToPcm16(const float* source, int16_t* destination, size_t sampleCount) noexcept {
  if (source == nullptr || destination == nullptr) {
    return;
  }
  for (size_t i = 0; i < sampleCount; ++i) {
    destination[i] = floatToPcm16(source[i]);
  }
}

void convertPcm16ToFloat(const int16_t* source, float* destination, size_t sampleCount) noexcept {
  if (source == nullptr || destination == nullptr) {
    return;
  }
  for (size_t i = 0; i < sampleCount; ++i) {
    destination[i] = pcm16ToFloat(source[i]);
  }
}

} // namespace dg::audio
