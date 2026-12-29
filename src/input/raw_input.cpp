#include "input/raw_input.hpp"

namespace dg::input {
namespace {

std::optional<Key> letter_key(std::uint16_t index) {
  if (index >= 26) {
    return std::nullopt;
  }
  return static_cast<Key>(static_cast<std::uint8_t>(Key::A) + index);
}

}  // namespace

std::optional<Key> key_from_windows_vk(std::uint16_t virtual_key) {
  if (virtual_key >= 'A' && virtual_key <= 'Z') {
    return letter_key(static_cast<std::uint16_t>(virtual_key - 'A'));
  }
  switch (virtual_key) {
    case 0x08: return Key::Backspace;
    case 0x09: return Key::Tab;
    case 0x0D: return Key::Enter;
    case 0x1B: return Key::Escape;
    case 0x20: return Key::Space;
    case 0x21: return Key::PageUp;
    case 0x22: return Key::PageDown;
    case 0x25: return Key::Left;
    case 0x26: return Key::Up;
    case 0x27: return Key::Right;
    case 0x28: return Key::Down;
    default: return std::nullopt;
  }
}

std::optional<Key> key_from_linux_evdev(std::uint16_t evdev_code) {
  switch (evdev_code) {
    case 1: return Key::Escape;
    case 14: return Key::Backspace;
    case 15: return Key::Tab;
    case 28: return Key::Enter;
    case 57: return Key::Space;
    case 103: return Key::Up;
    case 104: return Key::PageUp;
    case 105: return Key::Left;
    case 106: return Key::Right;
    case 108: return Key::Down;
    case 109: return Key::PageDown;
    case 16: return Key::Q;
    case 17: return Key::W;
    case 18: return Key::E;
    case 19: return Key::R;
    case 20: return Key::T;
    case 21: return Key::Y;
    case 22: return Key::U;
    case 23: return Key::I;
    case 24: return Key::O;
    case 25: return Key::P;
    case 30: return Key::A;
    case 31: return Key::S;
    case 32: return Key::D;
    case 33: return Key::F;
    case 34: return Key::G;
    case 35: return Key::H;
    case 36: return Key::J;
    case 37: return Key::K;
    case 38: return Key::L;
    case 44: return Key::Z;
    case 45: return Key::X;
    case 46: return Key::C;
    case 47: return Key::V;
    case 48: return Key::B;
    case 49: return Key::N;
    case 50: return Key::M;
    default: return std::nullopt;
  }
}

}  // namespace dg::input
