#include "runtime/input_script.h"

#include <cctype>
#include <cerrno>
#include <cmath>
#include <cstdlib>
#include <fstream>
#include <sstream>
#include <string>
#include <vector>

namespace dg::app {
namespace {

constexpr std::size_t kMaxScriptFrames = 1000000;

std::string lowercase(std::string_view text) {
  std::string out;
  out.reserve(text.size());
  for (char c : text) {
    out.push_back(static_cast<char>(std::tolower(static_cast<unsigned char>(c))));
  }
  return out;
}

std::vector<std::string> split_tokens(const std::string& line) {
  std::vector<std::string> tokens;
  std::istringstream iss(line);
  std::string token;
  while (iss >> token) {
    tokens.push_back(token);
  }
  return tokens;
}

bool parse_count(const std::string& text, std::size_t& out) {
  if (text.empty()) {
    return false;
  }
  for (char c : text) {
    if (c < '0' || c > '9') {
      return false;
    }
  }
  errno = 0;
  char* end = nullptr;
  const unsigned long long value = std::strtoull(text.c_str(), &end, 10);
  if (errno != 0 || end == text.c_str() || *end != '\0' || value == 0 ||
      value > kMaxScriptFrames) {
    return false;
  }
  out = static_cast<std::size_t>(value);
  return true;
}

bool parse_unit_float(const std::string& text, float& out) {
  if (text.empty()) {
    return false;
  }
  errno = 0;
  char* end = nullptr;
  const double value = std::strtod(text.c_str(), &end);
  if (errno != 0 || end == text.c_str() || *end != '\0' || !std::isfinite(value) ||
      value < -1.0 || value > 1.0) {
    return false;
  }
  out = static_cast<float>(value);
  return true;
}

enum class ParsedControlKind { Keyboard, Pad };

struct ParsedControl {
  ParsedControlKind kind = ParsedControlKind::Keyboard;
  dg::input::Key key = dg::input::Key::A;
  ScriptPadControl pad = ScriptPadControl::Cross;
};

std::optional<ParsedControl> parse_control(std::string_view name,
                                           bool allow_keyboard,
                                           bool allow_pad) {
  if (allow_keyboard) {
    const auto key = script_key_from_name(name);
    if (key.has_value()) {
      ParsedControl out;
      out.kind = ParsedControlKind::Keyboard;
      out.key = *key;
      return out;
    }
  }
  if (allow_pad) {
    const auto pad = script_pad_control_from_name(name);
    if (pad.has_value()) {
      ParsedControl out;
      out.kind = ParsedControlKind::Pad;
      out.pad = *pad;
      return out;
    }
  }
  return std::nullopt;
}

void apply_control(dg::input::RawInputFrame& frame, const ParsedControl& control) {
  if (control.kind == ParsedControlKind::Keyboard) {
    frame.keyboard.set(control.key);
  } else {
    apply_script_pad_control(frame, control.pad);
  }
}

}  // namespace

std::optional<dg::input::Key> script_key_from_name(std::string_view name) {
  const std::string key = lowercase(name);
  if (key.size() == 1 && key[0] >= 'a' && key[0] <= 'z') {
    return static_cast<dg::input::Key>(key[0] - 'a');
  }
  if (key == "up") return dg::input::Key::Up;
  if (key == "down") return dg::input::Key::Down;
  if (key == "left") return dg::input::Key::Left;
  if (key == "right") return dg::input::Key::Right;
  if (key == "enter" || key == "return" || key == "confirm") return dg::input::Key::Enter;
  if (key == "space") return dg::input::Key::Space;
  if (key == "escape" || key == "esc" || key == "menu") return dg::input::Key::Escape;
  if (key == "backspace" || key == "cancel" || key == "back") return dg::input::Key::Backspace;
  if (key == "tab") return dg::input::Key::Tab;
  if (key == "pageup" || key == "page_up") return dg::input::Key::PageUp;
  if (key == "pagedown" || key == "page_down") return dg::input::Key::PageDown;
  return std::nullopt;
}

const char* script_key_name(dg::input::Key key) {
  switch (key) {
    case dg::input::Key::A: return "A";
    case dg::input::Key::B: return "B";
    case dg::input::Key::C: return "C";
    case dg::input::Key::D: return "D";
    case dg::input::Key::E: return "E";
    case dg::input::Key::F: return "F";
    case dg::input::Key::G: return "G";
    case dg::input::Key::H: return "H";
    case dg::input::Key::I: return "I";
    case dg::input::Key::J: return "J";
    case dg::input::Key::K: return "K";
    case dg::input::Key::L: return "L";
    case dg::input::Key::M: return "M";
    case dg::input::Key::N: return "N";
    case dg::input::Key::O: return "O";
    case dg::input::Key::P: return "P";
    case dg::input::Key::Q: return "Q";
    case dg::input::Key::R: return "R";
    case dg::input::Key::S: return "S";
    case dg::input::Key::T: return "T";
    case dg::input::Key::U: return "U";
    case dg::input::Key::V: return "V";
    case dg::input::Key::W: return "W";
    case dg::input::Key::X: return "X";
    case dg::input::Key::Y: return "Y";
    case dg::input::Key::Z: return "Z";
    case dg::input::Key::Up: return "Up";
    case dg::input::Key::Down: return "Down";
    case dg::input::Key::Left: return "Left";
    case dg::input::Key::Right: return "Right";
    case dg::input::Key::Enter: return "Enter";
    case dg::input::Key::Escape: return "Escape";
    case dg::input::Key::Backspace: return "Backspace";
    case dg::input::Key::Space: return "Space";
    case dg::input::Key::Tab: return "Tab";
    case dg::input::Key::PageUp: return "PageUp";
    case dg::input::Key::PageDown: return "PageDown";
    case dg::input::Key::Count: break;
  }
  return "?";
}

std::optional<ScriptPadControl> script_pad_control_from_name(std::string_view name) {
  const std::string id = lowercase(name);
  if (id == "cross") return ScriptPadControl::Cross;
  if (id == "circle") return ScriptPadControl::Circle;
  if (id == "square") return ScriptPadControl::Square;
  if (id == "triangle") return ScriptPadControl::Triangle;
  if (id == "dpad_up" || id == "dpad-up") return ScriptPadControl::DpadUp;
  if (id == "dpad_down" || id == "dpad-down") return ScriptPadControl::DpadDown;
  if (id == "dpad_left" || id == "dpad-left") return ScriptPadControl::DpadLeft;
  if (id == "dpad_right" || id == "dpad-right") return ScriptPadControl::DpadRight;
  if (id == "l1") return ScriptPadControl::L1;
  if (id == "r1") return ScriptPadControl::R1;
  if (id == "l2") return ScriptPadControl::L2;
  if (id == "r2") return ScriptPadControl::R2;
  if (id == "l3") return ScriptPadControl::L3;
  if (id == "r3") return ScriptPadControl::R3;
  if (id == "options") return ScriptPadControl::Options;
  return std::nullopt;
}

const char* script_pad_control_name(ScriptPadControl control) {
  switch (control) {
    case ScriptPadControl::Cross: return "cross";
    case ScriptPadControl::Circle: return "circle";
    case ScriptPadControl::Square: return "square";
    case ScriptPadControl::Triangle: return "triangle";
    case ScriptPadControl::DpadUp: return "dpad_up";
    case ScriptPadControl::DpadDown: return "dpad_down";
    case ScriptPadControl::DpadLeft: return "dpad_left";
    case ScriptPadControl::DpadRight: return "dpad_right";
    case ScriptPadControl::L1: return "l1";
    case ScriptPadControl::R1: return "r1";
    case ScriptPadControl::L2: return "l2";
    case ScriptPadControl::R2: return "r2";
    case ScriptPadControl::L3: return "l3";
    case ScriptPadControl::R3: return "r3";
    case ScriptPadControl::Options: return "options";
  }
  return "?";
}

void apply_script_pad_control(dg::input::RawInputFrame& frame,
                              ScriptPadControl control) {
  frame.gamepad.connected = true;
  switch (control) {
    case ScriptPadControl::Cross:
      frame.gamepad.buttons |= dg::input::pad_button_mask(dg::input::PadButton::ButtonA);
      break;
    case ScriptPadControl::Circle:
      frame.gamepad.buttons |= dg::input::pad_button_mask(dg::input::PadButton::ButtonB);
      break;
    case ScriptPadControl::Square:
      frame.gamepad.buttons |= dg::input::pad_button_mask(dg::input::PadButton::ButtonX);
      break;
    case ScriptPadControl::Triangle:
      frame.gamepad.buttons |= dg::input::pad_button_mask(dg::input::PadButton::ButtonY);
      break;
    case ScriptPadControl::DpadUp:
      frame.gamepad.buttons |= dg::input::pad_button_mask(dg::input::PadButton::DpadNorth);
      break;
    case ScriptPadControl::DpadDown:
      frame.gamepad.buttons |= dg::input::pad_button_mask(dg::input::PadButton::DpadSouth);
      break;
    case ScriptPadControl::DpadLeft:
      frame.gamepad.buttons |= dg::input::pad_button_mask(dg::input::PadButton::DpadWest);
      break;
    case ScriptPadControl::DpadRight:
      frame.gamepad.buttons |= dg::input::pad_button_mask(dg::input::PadButton::DpadEast);
      break;
    case ScriptPadControl::L1:
      frame.gamepad.buttons |= dg::input::pad_button_mask(dg::input::PadButton::LeftBumper);
      break;
    case ScriptPadControl::R1:
      frame.gamepad.buttons |= dg::input::pad_button_mask(dg::input::PadButton::RightBumper);
      break;
    case ScriptPadControl::L2:
      frame.gamepad.left_trigger = 1.0f;
      break;
    case ScriptPadControl::R2:
      frame.gamepad.right_trigger = 1.0f;
      break;
    case ScriptPadControl::L3:
      frame.gamepad.buttons |= dg::input::pad_button_mask(dg::input::PadButton::LeftStickClick);
      break;
    case ScriptPadControl::R3:
      frame.gamepad.buttons |= dg::input::pad_button_mask(dg::input::PadButton::RightStickClick);
      break;
    case ScriptPadControl::Options:
      frame.gamepad.buttons |= dg::input::pad_button_mask(dg::input::PadButton::ButtonEscape);
      break;
  }
}

std::vector<std::string> raw_pad_button_ids(const dg::input::GamepadState& pad) {
  struct Entry {
    dg::input::PadButton button;
    const char* id;
  };
  static const Entry kEntries[] = {
      {dg::input::PadButton::ButtonA, "cross"},
      {dg::input::PadButton::ButtonB, "circle"},
      {dg::input::PadButton::ButtonX, "square"},
      {dg::input::PadButton::ButtonY, "triangle"},
      {dg::input::PadButton::DpadNorth, "dpad_up"},
      {dg::input::PadButton::DpadSouth, "dpad_down"},
      {dg::input::PadButton::DpadEast, "dpad_right"},
      {dg::input::PadButton::DpadWest, "dpad_left"},
      {dg::input::PadButton::LeftBumper, "l1"},
      {dg::input::PadButton::RightBumper, "r1"},
      {dg::input::PadButton::ButtonEscape, "options"},
      {dg::input::PadButton::ButtonBack, "back"},
      {dg::input::PadButton::LeftStickClick, "l3"},
      {dg::input::PadButton::RightStickClick, "r3"},
      {dg::input::PadButton::Guide, "guide"},
  };
  std::vector<std::string> ids;
  for (const Entry& entry : kEntries) {
    if (pad.is_down(entry.button)) {
      ids.emplace_back(entry.id);
    }
  }
  return ids;
}

std::string describe_raw_frame(const dg::input::RawInputFrame& frame) {
  if (frame.keyboard.bits == 0 && !frame.gamepad.has_any_input()) {
    return "-";
  }
  std::string out;
  if (frame.keyboard.bits != 0) {
    for (std::size_t i = 0; i < static_cast<std::size_t>(dg::input::Key::Count); ++i) {
      const auto key = static_cast<dg::input::Key>(i);
      if (frame.keyboard.is_down(key)) {
        if (!out.empty()) {
          out.push_back('+');
        }
        out += script_key_name(key);
      }
    }
  }
  if (frame.gamepad.has_any_input()) {
    if (!out.empty()) {
      out.push_back('+');
    }
    out += "pad";
  }
  return out;
}

InputScriptResult parse_input_script_text(std::string_view text) {
  InputScriptResult result;
  std::vector<dg::input::RawInputFrame>& frames = result.frames;
  std::size_t line_number = 0;
  std::size_t pos = 0;
  auto line_fail = [&](std::size_t line, const std::string& message) {
    result.ok = false;
    result.error = "line " + std::to_string(line) + ": " + message;
    return result;
  };
  auto check_capacity = [&](std::size_t line, std::size_t additional) {
    if (frames.size() + additional > kMaxScriptFrames) {
      result.ok = false;
      result.error = "line " + std::to_string(line) + ": script exceeds maximum frame count";
      return false;
    }
    return true;
  };

  while (pos <= text.size()) {
    std::size_t end = text.find('\n', pos);
    if (end == std::string_view::npos) {
      end = text.size();
    }
    std::string line(text.substr(pos, end - pos));
    pos = end + 1;
    ++line_number;
    if (!line.empty() && line.back() == '\r') {
      line.pop_back();
    }
    const std::size_t comment = line.find('#');
    if (comment != std::string::npos) {
      line.erase(comment);
    }
    const std::vector<std::string> tokens = split_tokens(line);
    if (tokens.empty()) {
      if (end == text.size()) {
        break;
      }
      continue;
    }
    const std::string command = lowercase(tokens[0]);
    if (command == "idle") {
      std::size_t count = 1;
      if (tokens.size() > 2) {
        return line_fail(line_number, "idle takes at most one count");
      }
      if (tokens.size() == 2 && !parse_count(tokens[1], count)) {
        return line_fail(line_number, "invalid idle count '" + tokens[1] + "'");
      }
      if (!check_capacity(line_number, count)) {
        return result;
      }
      frames.insert(frames.end(), count, dg::input::RawInputFrame{});
    } else if (command == "keys" || command == "pad") {
      const bool pad_only = command == "pad";
      if (tokens.size() < 2) {
        return line_fail(line_number, command +
                                           " requires at least one control name (or 'none')");
      }
      if (pad_only && lowercase(tokens[1]) == "none" && tokens.size() == 2) {
        if (!check_capacity(line_number, 1)) {
          return result;
        }
        frames.push_back(dg::input::RawInputFrame{});
      } else {
        dg::input::RawInputFrame frame;
        for (std::size_t i = 1; i < tokens.size(); ++i) {
          if (!pad_only && lowercase(tokens[i]) == "none") {
            if (tokens.size() != 2) {
              return line_fail(line_number,
                               "'none' must be the only control on a keys line");
            }
            continue;
          }
          const auto control = parse_control(tokens[i], !pad_only, true);
          if (!control.has_value()) {
            return line_fail(line_number,
                             std::string(pad_only ? "unknown DS4 control '" : "unknown control '") +
                                 tokens[i] + "'");
          }
          apply_control(frame, *control);
        }
        if (!check_capacity(line_number, 1)) {
          return result;
        }
        frames.push_back(frame);
      }
    } else if (command == "hold" || command == "padhold") {
      const bool pad_only = command == "padhold";
      if (tokens.size() < 2 || tokens.size() > 3) {
        return line_fail(line_number, command + " requires <control> [count]");
      }
      const auto control = parse_control(tokens[1], !pad_only, true);
      if (!control.has_value()) {
        return line_fail(line_number,
                         std::string(pad_only ? "unknown DS4 control '" : "unknown control '") +
                             tokens[1] + "'");
      }
      std::size_t count = 1;
      if (tokens.size() == 3 && !parse_count(tokens[2], count)) {
        return line_fail(line_number, "invalid " + command + " count '" + tokens[2] + "'");
      }
      if (!check_capacity(line_number, count)) {
        return result;
      }
      dg::input::RawInputFrame frame;
      apply_control(frame, *control);
      frames.insert(frames.end(), count, frame);
    } else if (command == "press" || command == "padpress") {
      const bool pad_only = command == "padpress";
      if (tokens.size() != 2) {
        return line_fail(line_number, command + " requires exactly one control");
      }
      const auto control = parse_control(tokens[1], !pad_only, true);
      if (!control.has_value()) {
        return line_fail(line_number,
                         std::string(pad_only ? "unknown DS4 control '" : "unknown control '") +
                             tokens[1] + "'");
      }
      if (!check_capacity(line_number, 2)) {
        return result;
      }
      dg::input::RawInputFrame frame;
      apply_control(frame, *control);
      frames.push_back(frame);
      frames.push_back(dg::input::RawInputFrame{});
    } else if (command == "stick") {
      if (tokens.size() != 4 && tokens.size() != 5) {
        return line_fail(line_number, "stick requires <left|right> <x> <y> [count]");
      }
      const std::string side = lowercase(tokens[1]);
      if (side != "left" && side != "right") {
        return line_fail(line_number, "stick side must be 'left' or 'right'");
      }
      float x = 0.0f;
      float y = 0.0f;
      if (!parse_unit_float(tokens[2], x) || !parse_unit_float(tokens[3], y)) {
        return line_fail(line_number, "stick x/y must be finite values in [-1, 1]");
      }
      std::size_t count = 1;
      if (tokens.size() == 5 && !parse_count(tokens[4], count)) {
        return line_fail(line_number, "invalid stick count '" + tokens[4] + "'");
      }
      if (!check_capacity(line_number, count)) {
        return result;
      }
      dg::input::RawInputFrame frame;
      frame.gamepad.connected = true;
      if (side == "left") {
        frame.gamepad.left_stick = {x, y};
      } else {
        frame.gamepad.right_stick = {x, y};
      }
      frames.insert(frames.end(), count, frame);
    } else if (command == "trigger") {
      if (tokens.size() != 3 && tokens.size() != 4) {
        return line_fail(line_number, "trigger requires <l2|r2> <value> [count]");
      }
      const std::string which = lowercase(tokens[1]);
      if (which != "l2" && which != "r2") {
        return line_fail(line_number, "trigger name must be 'l2' or 'r2'");
      }
      float value = 0.0f;
      if (!parse_unit_float(tokens[2], value) || value < 0.0f) {
        return line_fail(line_number, "trigger value must be finite in [0, 1]");
      }
      std::size_t count = 1;
      if (tokens.size() == 4 && !parse_count(tokens[3], count)) {
        return line_fail(line_number, "invalid trigger count '" + tokens[3] + "'");
      }
      if (!check_capacity(line_number, count)) {
        return result;
      }
      dg::input::RawInputFrame frame;
      frame.gamepad.connected = true;
      if (which == "l2") {
        frame.gamepad.left_trigger = value;
      } else {
        frame.gamepad.right_trigger = value;
      }
      frames.insert(frames.end(), count, frame);
    } else {
      return line_fail(line_number, "unknown command '" + tokens[0] + "'");
    }
    if (end == text.size()) {
      break;
    }
  }
  result.ok = true;
  return result;
}

InputScriptResult load_input_script_file(const std::string& path) {
  InputScriptResult result;
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    result.ok = false;
    result.error = "cannot open input script '" + path + "'";
    return result;
  }
  std::ostringstream buffer;
  buffer << in.rdbuf();
  if (in.bad()) {
    result.ok = false;
    result.error = "failed reading input script '" + path + "'";
    return result;
  }
  return parse_input_script_text(buffer.str());
}

}  // namespace dg::app
