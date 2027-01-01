// Deterministic text input script DSL for the r11 headless runtime shell.
//
// One line per command:
//   # comment / blank lines ignored
//   idle [count]          append `count` empty frames (default 1)
//   keys <key> [<key>..]  append one frame holding the listed keys ("none" = empty)
//   hold <key> [count]    append `count` frames holding one key (default 1)
//   press <key>           append one key-held frame followed by one idle frame
//
// Key names: A..Z, Up, Down, Left, Right, Enter, Space, Escape, Backspace,
// Tab, PageUp, PageDown (case-insensitive); aliases confirm=Enter,
// cancel=Backspace, menu=Escape, esc=Escape, return=Enter.
// Script frame i is consumed by app tick i+1; once exhausted, frames are idle.
#pragma once

#include <cstddef>
#include <optional>
#include <string>
#include <string_view>
#include <vector>

#include "input/raw_input.hpp"

namespace dg::app {

struct InputScriptResult {
  bool ok = false;
  std::vector<dg::input::RawInputFrame> frames;
  std::string error;
};

std::optional<dg::input::Key> script_key_from_name(std::string_view name);
const char* script_key_name(dg::input::Key key);
std::string describe_raw_frame(const dg::input::RawInputFrame& frame);

InputScriptResult parse_input_script_text(std::string_view text);
InputScriptResult load_input_script_file(const std::string& path);

}  // namespace dg::app
