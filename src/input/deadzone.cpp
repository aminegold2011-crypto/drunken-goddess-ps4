#include "input/deadzone.hpp"

#include <algorithm>
#include <cmath>

namespace dg::input {
namespace {

float sanitize_axis(float value) {
  if (!std::isfinite(value)) {
    return 0.0f;
  }
  return std::clamp(value, -1.0f, 1.0f);
}

}  // namespace

Stick clamp_stick(Stick raw) {
  return Stick{sanitize_axis(raw.x), sanitize_axis(raw.y)};
}

Stick apply_radial_deadzone(Stick raw, float inner, float outer) {
  const Stick clamped = clamp_stick(raw);
  const float magnitude = std::sqrt(clamped.x * clamped.x + clamped.y * clamped.y);
  if (magnitude <= inner || magnitude <= 0.0f) {
    return Stick{0.0f, 0.0f};
  }
  const float inv_magnitude = 1.0f / magnitude;
  const float dir_x = clamped.x * inv_magnitude;
  const float dir_y = clamped.y * inv_magnitude;

  float scaled = 1.0f;
  if (outer > inner) {
    scaled = std::clamp((magnitude - inner) / (outer - inner), 0.0f, 1.0f);
  }
  return Stick{dir_x * scaled, dir_y * scaled};
}

float apply_trigger_deadzone(float raw, float threshold) {
  if (!std::isfinite(raw)) {
    return 0.0f;
  }
  const float clamped = std::clamp(raw, 0.0f, 1.0f);
  if (threshold <= 0.0f) {
    return clamped;
  }
  if (threshold >= 1.0f) {
    return 0.0f;
  }
  if (clamped <= threshold) {
    return 0.0f;
  }
  return std::clamp((clamped - threshold) / (1.0f - threshold), 0.0f, 1.0f);
}

}  // namespace dg::input
