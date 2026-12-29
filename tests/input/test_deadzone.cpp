#include <cmath>
#include <limits>

#include "input/deadzone.hpp"
#include "input/mappings.hpp"
#include "test_framework.hpp"

using namespace dg::input;

TEST(Deadzone, ClampStick) {
  Stick s = clamp_stick(Stick{2.0f, -3.0f});
  CHECK_NEAR(s.x, 1.0, 1e-6);
  CHECK_NEAR(s.y, -1.0, 1e-6);
  s = clamp_stick(Stick{-0.5f, 0.25f});
  CHECK_NEAR(s.x, -0.5, 1e-6);
  CHECK_NEAR(s.y, 0.25, 1e-6);
  const float nan = std::numeric_limits<float>::quiet_NaN();
  const float inf = std::numeric_limits<float>::infinity();
  s = clamp_stick(Stick{nan, inf});
  CHECK_NEAR(s.x, 0.0, 1e-6);
  CHECK_NEAR(s.y, 0.0, 1e-6);
}

TEST(Deadzone, RadialInnerAndOuterScale) {
  // Inner 0.2, outer 0.9.
  Stick out = apply_radial_deadzone(Stick{0.0f, 0.0f}, 0.2f, 0.9f);
  CHECK_NEAR(out.x, 0.0, 1e-6);
  CHECK_NEAR(out.y, 0.0, 1e-6);

  out = apply_radial_deadzone(Stick{0.2f, 0.0f}, 0.2f, 0.9f);
  CHECK_NEAR(out.x, 0.0, 1e-6);
  CHECK_NEAR(out.y, 0.0, 1e-6);

  out = apply_radial_deadzone(Stick{0.1f, 0.1f}, 0.2f, 0.9f);
  CHECK_NEAR(out.x, 0.0, 1e-6);
  CHECK_NEAR(out.y, 0.0, 1e-6);

  // 0.55 -> (0.55 - 0.2) / (0.9 - 0.2) = 0.5
  out = apply_radial_deadzone(Stick{0.55f, 0.0f}, 0.2f, 0.9f);
  CHECK_NEAR(out.x, 0.5, 1e-5);
  CHECK_NEAR(out.y, 0.0, 1e-6);

  out = apply_radial_deadzone(Stick{-0.55f, 0.0f}, 0.2f, 0.9f);
  CHECK_NEAR(out.x, -0.5, 1e-5);
  CHECK_NEAR(out.y, 0.0, 1e-6);

  // At outer edge -> unit magnitude.
  out = apply_radial_deadzone(Stick{0.0f, 0.9f}, 0.2f, 0.9f);
  CHECK_NEAR(out.x, 0.0, 1e-6);
  CHECK_NEAR(out.y, 1.0, 1e-6);

  // Beyond outer edge -> clamped to unit vector, direction preserved.
  out = apply_radial_deadzone(Stick{0.8f, 0.6f}, 0.2f, 0.9f);
  CHECK_NEAR(out.x, 0.8, 1e-5);
  CHECK_NEAR(out.y, 0.6, 1e-5);

  // 45-degree diagonal keeps direction and rescaled magnitude.
  const float d = std::sqrt(0.5f);
  out = apply_radial_deadzone(Stick{0.55f * d, 0.55f * d}, 0.2f, 0.9f);
  const float mag = std::sqrt(out.x * out.x + out.y * out.y);
  CHECK_NEAR(mag, 0.5, 1e-4);
  CHECK_NEAR(out.x, out.y, 1e-5);
  CHECK_NEAR(out.x, 0.5 / std::sqrt(2.0), 1e-4);
}

TEST(Deadzone, RadialClampAndDegenerateRanges) {
  // Raw outside [-1,1] is clamped first.
  Stick out = apply_radial_deadzone(Stick{2.0f, -3.0f}, 0.2f, 0.9f);
  CHECK_NEAR(out.x, std::sqrt(0.5), 1e-5);
  CHECK_NEAR(out.y, -std::sqrt(0.5), 1e-5);
  const float mag = std::sqrt(out.x * out.x + out.y * out.y);
  CHECK_NEAR(mag, 1.0, 1e-5);

  // outer <= inner: above inner maps to unit direction, at/below inner to zero.
  out = apply_radial_deadzone(Stick{0.51f, 0.0f}, 0.5f, 0.5f);
  CHECK_NEAR(out.x, 1.0, 1e-6);
  out = apply_radial_deadzone(Stick{0.5f, 0.0f}, 0.5f, 0.5f);
  CHECK_NEAR(out.x, 0.0, 1e-6);
  out = apply_radial_deadzone(Stick{0.6f, 0.0f}, 0.5f, 0.1f);
  CHECK_NEAR(out.x, 1.0, 1e-6);

  // Zero range disables deadzone scaling (every non-zero -> unit).
  out = apply_radial_deadzone(Stick{0.1f, 0.0f}, 0.0f, 0.0f);
  CHECK_NEAR(out.x, 1.0, 1e-6);

  const float nan = std::numeric_limits<float>::quiet_NaN();
  out = apply_radial_deadzone(Stick{nan, 0.5f}, 0.2f, 0.9f);
  CHECK_NEAR(out.x, 0.0, 1e-6);
  CHECK(out.y > 0.0f);
}

TEST(Deadzone, TriggerDeadzone) {
  CHECK_NEAR(apply_trigger_deadzone(0.0f, 0.1f), 0.0, 1e-6);
  CHECK_NEAR(apply_trigger_deadzone(0.05f, 0.1f), 0.0, 1e-6);
  CHECK_NEAR(apply_trigger_deadzone(0.1f, 0.1f), 0.0, 1e-6);
  CHECK_NEAR(apply_trigger_deadzone(0.55f, 0.1f), 0.5, 1e-5);
  CHECK_NEAR(apply_trigger_deadzone(1.0f, 0.1f), 1.0, 1e-6);
  CHECK_NEAR(apply_trigger_deadzone(1.5f, 0.1f), 1.0, 1e-6);
  CHECK_NEAR(apply_trigger_deadzone(-1.0f, 0.1f), 0.0, 1e-6);
  CHECK_NEAR(apply_trigger_deadzone(0.4f, 0.0f), 0.4, 1e-6);
  CHECK_NEAR(apply_trigger_deadzone(0.4f, 1.0f), 0.0, 1e-6);
  CHECK_NEAR(apply_trigger_deadzone(std::numeric_limits<float>::quiet_NaN(), 0.1f), 0.0,
             1e-6);
}

TEST(Deadzone, ProcessStickUsesConfig) {
  InputConfig config;
  config.stick_deadzone = 0.2f;
  config.stick_outer_deadzone = 0.9f;
  const Stick out = process_stick(Stick{0.55f, 0.0f}, config);
  CHECK_NEAR(out.x, 0.5, 1e-5);
}
