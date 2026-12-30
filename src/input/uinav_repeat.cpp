#include "input/uinav_repeat.hpp"

namespace dg::input {

void UinavRepeat::reset() noexcept {
  state = UinavRepeatPhase::Idle;
  direction = 0;
  timer = 0.0f;
}

void UinavRepeat::begin_hold(std::uint8_t direction_byte) noexcept {
  direction = direction_byte;
  timer = 0.0f;
  state = UinavRepeatPhase::InitialHold;
}

std::optional<UinavRepeatFire> UinavRepeat::tick(float dt) noexcept {
  if (!chain_navigation) {
    return std::nullopt;  // gate: bChainNavigation == 0 -> exit chain block
  }
  if (state == UinavRepeatPhase::Idle) {
    return std::nullopt;  // state 0 idle: neither timer branch runs
  }

  const float threshold = (state == UinavRepeatPhase::InitialHold)
                              ? input_held_wait_time
                              : navigation_chain_frequency;

  // The binary computes timer = f32(timer + dt), compares it with the f32
  // threshold, and on fire subtracts the threshold in f32 (remainder carry).
  // Keeping each operation in a separate float statement prevents FMA
  // contraction across the add/subtract pair.
  const float before = static_cast<float>(timer + dt);
  if (!(before >= threshold)) {
    timer = before;
    return std::nullopt;
  }

  const float after = static_cast<float>(before - threshold);

  UinavRepeatFire fire;
  fire.phase = state;
  fire.direction = direction;
  fire.timer_before = before;
  fire.timer_after = after;
  fire.timer_before_bits = uinav_float_bits(before);
  fire.timer_after_bits = uinav_float_bits(after);

  timer = after;
  if (state == UinavRepeatPhase::InitialHold) {
    state = UinavRepeatPhase::ChainRepeat;
  }
  return fire;
}

}  // namespace dg::input
