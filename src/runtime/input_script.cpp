#include "runtime/input_script.h"

#include <cctype>
#include <cerrno>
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
      if (frames.size() + count > kMaxScriptFrames) {
        return line_fail(line_number, "script exceeds maximum frame count");
      }
      frames.insert(frames.end(), count, dg::input::RawInputFrame{});
    } else if (command == "keys") {
      if (tokens.size() < 2) {
        return line_fail(line_number, "keys requires at least one key name (or 'none')");
      }
      dg::input::RawInputFrame frame;
      for (std::size_t i = 1; i < tokens.size(); ++i) {
        if (lowercase(tokens[i]) == "none") {
          if (tokens.size() != 2) {
            return line_fail(line_number, "'none' must be the only key on a keys line");
          }
          continue;
        }
        const auto key = script_key_from_name(tokens[i]);
        if (!key.has_value()) {
          return line_fail(line_number, "unknown key '" + tokens[i] + "'");
        }
        frame.keyboard.set(*key);
      }
      if (frames.size() + 1 > kMaxScriptFrames) {
        return line_fail(line_number, "script exceeds maximum frame count");
      }
      frames.push_back(frame);
    } else if (command == "hold") {
      if (tokens.size() < 2 || tokens.size() > 3) {
        return line_fail(line_number, "hold requires <key> [count]");
      }
      const auto key = script_key_from_name(tokens[1]);
      if (!key.has_value()) {
        return line_fail(line_number, "unknown key '" + tokens[1] + "'");
      }
      std::size_t count = 1;
      if (tokens.size() == 3 && !parse_count(tokens[2], count)) {
        return line_fail(line_number, "invalid hold count '" + tokens[2] + "'");
      }
      if (frames.size() + count > kMaxScriptFrames) {
        return line_fail(line_number, "script exceeds maximum frame count");
      }
      dg::input::RawInputFrame frame;
      frame.keyboard.set(*key);
      frames.insert(frames.end(), count, frame);
    } else if (command == "press") {
      if (tokens.size() != 2) {
        return line_fail(line_number, "press requires exactly one key");
      }
      const auto key = script_key_from_name(tokens[1]);
      if (!key.has_value()) {
        return line_fail(line_number, "unknown key '" + tokens[1] + "'");
      }
      if (frames.size() + 2 > kMaxScriptFrames) {
        return line_fail(line_number, "script exceeds maximum frame count");
      }
      dg::input::RawInputFrame frame;
      frame.keyboard.set(*key);
      frames.push_back(frame);
      frames.push_back(dg::input::RawInputFrame{});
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
