// Deterministic text input script DSL for the r11 headless runtime shell.
//
// One line per command:
//   # comment / blank lines ignored
//   idle [count]            append `count` empty frames (default 1)
//   keys <key> [<key>..]    append one frame holding the listed keys or DS4 ids
//                           ("none" = empty); keyboard and pad may be mixed
//   hold <key> [count]      append `count` frames holding one key or DS4 id
//   press <key>             append one held frame followed by one idle frame
//   pad <control> [..]      same as `keys` but all entries must be DS4 ids
//   padhold <control> [n]   same as `hold` for a DS4 id
//   padpress <control>      same as `press` for a DS4 id
//   stick <left|right> <x> <y> [count]
//                           append `count` frames (default 1) with an analog
//                           stick held at x,y in [-1, 1]
//   trigger <l2|r2> <value> [count]
//                           append `count` frames (default 1) with an analog
//                           trigger value in [0, 1]
//
// Key names (keyboard): A..Z, Up, Down, Left, Right, Enter, Space, Escape,
// Backspace, Tab, PageUp, PageDown (case-insensitive); aliases confirm=Enter,
// cancel=Backspace, menu=Escape, esc=Escape, return=Enter.
//
// DS4 input ids (analysis/input/ps4_mapping.json, case-insensitive):
//   cross, circle, square, triangle, dpad_up, dpad_down, dpad_left, dpad_right,
//   l1, r1, l2, r2, l3, r3, options.
// `cross/circle/dpad_*/l1/r1/options` are mapped by the shipped Steam Input VDF
// to neutral PadButtons; `square/triangle/l3/r3` exist only as unbound neutral
// buttons; `l2/r2` set analog triggers (left_trigger/right_trigger) exactly like
// the d07 PS4 pad hook. `touchpad`/`share` are intentionally not accepted:
// ps4_mapping.json states they have no neutral PadButton mapping.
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

// DS4 control ids from analysis/input/ps4_mapping.json.
enum class ScriptPadControl : std::uint8_t {
  Cross = 0,
  Circle,
  Square,
  Triangle,
  DpadUp,
  DpadDown,
  DpadLeft,
  DpadRight,
  L1,
  R1,
  L2,
  R2,
  L3,
  R3,
  Options,
};
std::optional<ScriptPadControl> script_pad_control_from_name(std::string_view name);
const char* script_pad_control_name(ScriptPadControl control);
void apply_script_pad_control(dg::input::RawInputFrame& frame,
                              ScriptPadControl control);
// Canonical DS4 ids for the neutral PadButton bitmask, in ascending bit order.
std::vector<std::string> raw_pad_button_ids(const dg::input::GamepadState& pad);

InputScriptResult parse_input_script_text(std::string_view text);
InputScriptResult load_input_script_file(const std::string& path);

}  // namespace dg::app
