// Neutral raw input types shared by all host/platform backends.
#pragma once

#include <cstddef>
#include <cstdint>
#include <optional>

namespace dg::input {

// Neutral keyboard identifiers. Values are bit indices into KeyboardState::bits.
enum class Key : std::uint8_t {
  A = 0, B, C, D, E, F, G, H, I, J, K, L, M,
  N, O, P, Q, R, S, T, U, V, W, X, Y, Z,
  Up, Down, Left, Right,
  Enter, Escape, Backspace, Space, Tab, PageUp, PageDown,
  Count
};

inline constexpr std::size_t kKeyCount = static_cast<std::size_t>(Key::Count);
static_assert(kKeyCount <= 64, "KeyboardState stores keys in a 64-bit mask");

inline constexpr std::uint64_t key_bit(Key key) {
  return std::uint64_t{1} << static_cast<std::uint8_t>(key);
}

struct KeyboardState {
  std::uint64_t bits = 0;

  void set(Key key) { bits |= key_bit(key); }
  void clear(Key key) { bits &= ~key_bit(key); }
  bool is_down(Key key) const { return (bits & key_bit(key)) != 0; }
  bool any() const { return bits != 0; }
};

// Neutral gamepad buttons, named after the Steam Input VDF input identifiers so
// the VDF-derived binding table can be applied without translation ambiguity.
// Only the buttons referenced by the shipped VDF files are required for game
// actions; the rest exist so host/PS4 backends can report them for future UI.
enum class PadButton : std::uint32_t {
  None = 0,
  ButtonA = 1u << 0,        // VDF: button_a
  ButtonB = 1u << 1,        // VDF: button_b
  ButtonX = 1u << 2,        // VDF: button_x (unbound in shipped VDFs)
  ButtonY = 1u << 3,        // VDF: button_y (unbound in shipped VDFs)
  DpadNorth = 1u << 4,      // VDF: dpad_north
  DpadSouth = 1u << 5,      // VDF: dpad_south
  DpadEast = 1u << 6,       // VDF: dpad_east
  DpadWest = 1u << 7,       // VDF: dpad_west
  LeftBumper = 1u << 8,     // VDF: left_bumper
  RightBumper = 1u << 9,    // VDF: right_bumper
  ButtonEscape = 1u << 10,  // VDF: button_escape (switch group; Start/Options style)
  ButtonBack = 1u << 11,    // VDF: button_back (unbound in shipped VDFs)
  LeftStickClick = 1u << 12,
  RightStickClick = 1u << 13,
  Guide = 1u << 14,
};

inline constexpr std::uint32_t pad_button_mask(PadButton button) {
  return static_cast<std::uint32_t>(button);
}

// Stick axes: +x right, +y up, both in [-1, 1] after conversion from a backend.
struct Stick {
  float x = 0.0f;
  float y = 0.0f;
};

struct GamepadState {
  std::uint32_t buttons = 0;
  Stick left_stick{};
  Stick right_stick{};
  float left_trigger = 0.0f;   // [0, 1]; not bound by shipped VDFs
  float right_trigger = 0.0f;  // [0, 1]; not bound by shipped VDFs
  bool connected = false;

  bool is_down(PadButton button) const {
    return (buttons & pad_button_mask(button)) != 0;
  }
  bool has_any_input() const {
    return buttons != 0 || left_stick.x != 0.0f || left_stick.y != 0.0f ||
           right_stick.x != 0.0f || right_stick.y != 0.0f || left_trigger != 0.0f ||
           right_trigger != 0.0f;
  }
};

struct RawInputFrame {
  KeyboardState keyboard{};
  GamepadState gamepad{};
};

// Host key-code translation helpers. Values are the well-known public
// platform codes; the headers are intentionally not included so this library
// stays dependency-free and host-testable.
//
// Windows: virtual-key codes (VK_*): 'A'-'Z' (0x41-0x5A), VK_LEFT 0x25,
// VK_UP 0x26, VK_RIGHT 0x27, VK_DOWN 0x28, VK_RETURN 0x0D, VK_ESCAPE 0x1B,
// VK_BACK 0x08, VK_SPACE 0x20, VK_TAB 0x09, VK_PRIOR 0x21, VK_NEXT 0x22.
//
// Linux: input-event-codes.h KEY_* numeric codes.
std::optional<Key> key_from_windows_vk(std::uint16_t virtual_key);
std::optional<Key> key_from_linux_evdev(std::uint16_t evdev_code);

}  // namespace dg::input
