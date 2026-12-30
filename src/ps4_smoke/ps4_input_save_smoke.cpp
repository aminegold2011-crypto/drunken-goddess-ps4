// PS4 input/save smoke core implementation (task p65).
//
// This translation unit is SDK-free on purpose: it compiles both on the PS4
// target (into dg_ps4_input_save_smoke, linked with the real OpenOrbis
// dg_input/dg_persistence) and on the host (into host unit tests, linked with
// the real SCE glue translation units compiled against tests/input/fake_orbis).
#include "ps4_smoke/ps4_input_save_smoke.hpp"

#include <array>
#include <cmath>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <string>
#include <utility>
#include <vector>

#include "dg/persistence/paths.hpp"
#include "dg/persistence/service.hpp"
#include "dg/persistence/slot.hpp"
#include "dg/save/dgrs.hpp"
#include "dg/save/error.hpp"
#include "dg/save/game_user_settings.hpp"
#include "dg/save/gameplay.hpp"
#include "dg/save/save_io.hpp"
#include "dg/save/store.hpp"
#include "input/actions.hpp"
#include "input/input_manager.hpp"
#include "input/ps4_input_core.hpp"
#include "input/ps4_input_integration.hpp"
#include "input/ps4_pad_hook.hpp"
#include "input/ps4_runtime_input_sce.hpp"
#include "input/ps4_user_service.hpp"
#include "input/raw_input.hpp"
#include "platform/paths.h"
#include "platform/timer.h"

namespace dg {
namespace ps4smoke {

namespace dgi = ::dg::input;
namespace dp = ::dg::persistence;
namespace ds = ::dg::save;

// ---------------------------------------------------------------------------
// SmokeSink
// ---------------------------------------------------------------------------

SmokeSink::SmokeSink(std::FILE* stream) : stream_(stream) {}

void SmokeSink::info(const std::string& text) {
  if (!stream_) return;
  std::fprintf(stream_, "p65: %s\n", text.c_str());
  std::fflush(stream_);
}

bool SmokeSink::check(const char* group, const std::string& name, bool ok,
                      const std::string& detail) {
  ++checks_;
  if (!ok) {
    ++failures_;
    bool recorded = false;
    for (auto& entry : group_failures_) {
      if (entry.first == group) {
        ++entry.second;
        recorded = true;
        break;
      }
    }
    if (!recorded) group_failures_.emplace_back(group, 1);
  }
  if (stream_) {
    std::fprintf(stream_, "[%s] p65:%s %s%s%s\n", ok ? " OK " : "FAIL", group,
                 name.c_str(), detail.empty() ? "" : " -- ", detail.c_str());
    std::fflush(stream_);
  }
  return ok;
}

int SmokeSink::failures_in(const std::string& group) const {
  for (const auto& entry : group_failures_) {
    if (entry.first == group) return entry.second;
  }
  return 0;
}

namespace {

// ---------------------------------------------------------------------------
// Input helpers
// ---------------------------------------------------------------------------

bool near_f(float a, float b, float eps = 1e-4f) {
  return std::fabs(a - b) <= eps;
}

dgi::Ps4PadSample neutral_sample(std::uint32_t buttons = 0u) {
  dgi::Ps4PadSample sample;
  sample.buttons = buttons;
  sample.left_x = 128;
  sample.left_y = 128;
  sample.right_x = 128;
  sample.right_y = 128;
  sample.l2 = 0;
  sample.r2 = 0;
  sample.connected = true;
  return sample;
}

dgi::RawInputFrame to_frame(const dgi::Ps4PadSample& sample,
                            const dgi::Ps4PadLayout& layout =
                                dgi::ps4_default_layout()) {
  dgi::RawInputFrame frame;
  frame.gamepad = dgi::ps4_pad_sample_to_gamepad(sample, layout);
  return frame;
}

void feed(dgi::InputManager& manager, const dgi::Ps4PadSample& sample,
          const dgi::Ps4PadLayout& layout = dgi::ps4_default_layout()) {
  manager.update(to_frame(sample, layout));
}

bool no_action_held(const dgi::FrameState& state) {
  for (dgi::LogicalAction action : dgi::kAllLogicalActions) {
    if (state.action(action).held) return false;
  }
  return true;
}

bool only_action_held(const dgi::FrameState& state,
                      dgi::LogicalAction expected) {
  for (dgi::LogicalAction action : dgi::kAllLogicalActions) {
    if (state.action(action).held != (action == expected)) return false;
  }
  return true;
}

bool no_edges(const dgi::FrameState& state) {
  for (dgi::LogicalAction action : dgi::kAllLogicalActions) {
    const dgi::ActionState& a = state.action(action);
    if (a.just_pressed || a.just_released || a.repeated) return false;
  }
  return true;
}

std::string join_ints(const std::vector<int>& values) {
  std::string out = "[";
  for (std::size_t i = 0; i < values.size(); ++i) {
    if (i != 0) out += ",";
    out += std::to_string(values[i]);
  }
  out += "]";
  return out;
}

struct ButtonCase {
  const char* name;
  std::uint32_t mask;
  dgi::LogicalAction action;
  dgi::VdfAction game_vdf;
  dgi::VdfAction search_vdf;
  dgi::PadButton neutral;
};

std::array<ButtonCase, 9> button_cases() {
  const dgi::Ps4PadLayout& l = dgi::ps4_default_layout();
  return {{
      {"cross", l.cross, dgi::LogicalAction::Confirm,
       dgi::VdfAction::GameInteract, dgi::VdfAction::SearchInteract,
       dgi::PadButton::ButtonA},
      {"circle", l.circle, dgi::LogicalAction::Cancel, dgi::VdfAction::GameBack,
       dgi::VdfAction::SearchBack, dgi::PadButton::ButtonB},
      {"options", l.options, dgi::LogicalAction::Menu,
       dgi::VdfAction::GameMenu, dgi::VdfAction::SearchMenu,
       dgi::PadButton::ButtonEscape},
      {"dpad_up", l.up, dgi::LogicalAction::Up, dgi::VdfAction::GameUp,
       dgi::VdfAction::SearchUp, dgi::PadButton::DpadNorth},
      {"dpad_down", l.down, dgi::LogicalAction::Down, dgi::VdfAction::GameDown,
       dgi::VdfAction::SearchDown, dgi::PadButton::DpadSouth},
      {"dpad_left", l.left, dgi::LogicalAction::Left, dgi::VdfAction::GameLeft,
       dgi::VdfAction::SearchLeft, dgi::PadButton::DpadWest},
      {"dpad_right", l.right, dgi::LogicalAction::Right,
       dgi::VdfAction::GameRight, dgi::VdfAction::SearchRight,
       dgi::PadButton::DpadEast},
      {"l1", l.l1, dgi::LogicalAction::TabLeft, dgi::VdfAction::GameTabLeft,
       dgi::VdfAction::SearchTabLeft, dgi::PadButton::LeftBumper},
      {"r1", l.r1, dgi::LogicalAction::TabRight, dgi::VdfAction::GameTabRight,
       dgi::VdfAction::SearchTabRight, dgi::PadButton::RightBumper},
  }};
}

// ---------------------------------------------------------------------------
// Save helpers
// ---------------------------------------------------------------------------

bool write_raw(const std::string& path, const std::string& bytes) {
  const ds::Result<void> result = ds::atomic_write_file(path, bytes);
  return result.ok();
}

bool read_exact(const std::string& path, std::string& out) {
  const ds::FileReadResult result = ds::read_file(path, 8 * 1024 * 1024);
  if (!result.ok()) return false;
  out = result.bytes;
  return true;
}

std::string read_or_empty(const std::string& path) {
  std::string out;
  return read_exact(path, out) ? out : std::string();
}

bool starts_with_dgrs(const std::string& bytes) {
  return bytes.size() >= 4 && bytes[0] == 'D' && bytes[1] == 'G' &&
         bytes[2] == 'R' && bytes[3] == 'S';
}

std::vector<std::string> store_primaries(const dp::PersistencePaths& paths) {
  std::vector<std::string> primaries = {
      paths.profile_path(), paths.challenge_path(), paths.system_path(),
      paths.settings_path(), paths.achievements_path()};
  for (int slot = 0; slot < dp::kMaxSaveSlots; ++slot) {
    primaries.push_back(paths.slot_path(slot));
  }
  return primaries;
}

ds::ProfileSave make_profile_a() {
  ds::ProfileSave p = ds::default_profile_save();
  p.last_saved_time = "2026-12-30T01:02:03Z";
  p.clear_round_index = 3;
  p.unlocked_drink_ids = {"drink.rum", "drink.gin", "drink.absinthe"};
  p.current_skill_item_ids = {"item.lens"};
  p.achieved_ending_ids = {"ending.true"};
  p.acquired_tip_ids = {"tip.001"};
  p.search.in_progress = true;
  p.search.remaining_search_count = 4;
  p.search.max_search_count = 9;
  p.search.rabbit_found = true;
  p.coins = 1234;
  p.player_level = 7;
  p.total_xp = 4200;
  p.run_alcohol_consumed = 12.5;
  p.game_level = 2;
  p.level_win_count = 1;
  p.skill_item_ranks["1001"] = 2;
  p.seen_skill_ranks["1001"] = 1;
  p.has_seen_first_play_help = true;
  p.fam_in_room = true;
  p.acquired_soul_counts["soul.alpha"] = 2;
  p.each_round_win_counts["round.1"] = 1;
  ds::sanitize_profile_save(p);
  return p;
}

ds::ChallengeSave make_challenge_a() {
  ds::ChallengeSave c;
  c.last_saved_time = "2026-12-30T01:02:03Z";
  c.max_started_internal_level = 5;
  c.battle_round = 3;
  c.battle_uses_level4 = true;
  c.bgm_game_level = 2;
  ds::sanitize_challenge_save(c);
  return c;
}

ds::SystemSave make_system_a() {
  ds::SystemSave s;
  s.language = "ja";
  s.no_language_select = false;
  s.boot_flow_played = true;
  s.last_window_title = "";  // reserved empty on PS4
  ds::sanitize_system_save(s);
  return s;
}

ds::GameUserSettings make_settings_a() {
  ds::GameUserSettings s = ds::default_game_user_settings();
  s.text_speed_type = ds::kTextSpeedFast;
  s.sound_volume_master = 73;
  s.sound_volume_bgm = 40;
  s.sound_volume_se = 55;
  s.sound_volume_voice = 12;
  s.look_sensitivity_mouse = 2.2;
  s.look_sensitivity_gamepad = 1.5;
  s.invert_look_y_gamepad = true;
  s.search_field_of_view = 105.0;
  s.quality_index = 2;
  s.language = "ja";
  ds::sanitize_game_user_settings(s);
  return s;
}

ds::AchievementsSave make_achievements_a() {
  ds::AchievementsSave a;
  ds::AchievementRecord first;
  first.unlocked = true;
  first.unlocked_at_utc = "2026-12-30T01:02:03Z";
  a.records["ach.first"] = first;
  ds::AchievementRecord pending;
  pending.pending = true;
  a.records["ach.pending"] = pending;
  ds::AchievementStatRecord stat;
  stat.value = 42;
  stat.pending_delta = 1;
  a.stats["stat.ko"] = stat;
  ds::sanitize_achievements_save(a);
  return a;
}

}  // namespace

// ---------------------------------------------------------------------------
// Phase 1: deterministic DS4 mapping self-test (no SCE calls)
// ---------------------------------------------------------------------------

bool run_ds4_mapping_self_test(SmokeSink& sink) {
  const int failures_before = sink.failures_in("input");

  // 1. Layout masks match OpenOrbis v0.5.4 include/orbis/_types/pad.h enum
  //    OrbisPadButton (ORBIS_PAD_BUTTON_* values) and the public ScePad offsets.
  const dgi::Ps4PadLayout& layout = dgi::ps4_default_layout();
  const bool layout_ok =
      layout.l3 == 0x00000002u && layout.r3 == 0x00000004u &&
      layout.options == 0x00000008u && layout.up == 0x00000010u &&
      layout.right == 0x00000020u && layout.down == 0x00000040u &&
      layout.left == 0x00000080u && layout.l2 == 0x00000100u &&
      layout.r2 == 0x00000200u && layout.l1 == 0x00000400u &&
      layout.r1 == 0x00000800u && layout.triangle == 0x00001000u &&
      layout.circle == 0x00002000u && layout.cross == 0x00004000u &&
      layout.square == 0x00008000u && layout.touchpad == 0x00100000u;
  sink.check("input", "layout_masks_match_openorbis_v054", layout_ok,
             "16 OrbisPadButton masks");

  // 2. Raw sample -> neutral GamepadState conversion.
  const std::array<ButtonCase, 9> cases = button_cases();
  {
    bool ok = true;
    std::string failed;
    for (const ButtonCase& c : cases) {
      const dgi::GamepadState pad =
          dgi::ps4_pad_sample_to_gamepad(neutral_sample(c.mask));
      if (!pad.connected || pad.buttons != dgi::pad_button_mask(c.neutral)) {
        ok = false;
        failed = c.name;
        break;
      }
    }
    sink.check("input", "ds4_button_bits_to_neutral_buttons", ok,
               ok ? "9 mapped DS4 buttons verified"
                  : "mismatch on " + failed);
  }
  {
    struct ExtraCase {
      const char* name;
      std::uint32_t mask;
      dgi::PadButton button;
    };
    const std::array<ExtraCase, 4> extra = {{{"square", layout.square,
                                              dgi::PadButton::ButtonX},
                                             {"triangle", layout.triangle,
                                              dgi::PadButton::ButtonY},
                                             {"l3", layout.l3,
                                              dgi::PadButton::LeftStickClick},
                                             {"r3", layout.r3,
                                              dgi::PadButton::RightStickClick}}};
    bool ok = true;
    std::string failed;
    for (const ExtraCase& c : extra) {
      const dgi::GamepadState pad =
          dgi::ps4_pad_sample_to_gamepad(neutral_sample(c.mask));
      if (pad.buttons != dgi::pad_button_mask(c.button)) {
        ok = false;
        failed = c.name;
        break;
      }
    }
    const dgi::GamepadState touch =
        dgi::ps4_pad_sample_to_gamepad(neutral_sample(layout.touchpad));
    const dgi::GamepadState l2r2bits = dgi::ps4_pad_sample_to_gamepad(
        neutral_sample(layout.l2 | layout.r2));
    if (touch.buttons != 0u || l2r2bits.buttons != 0u) {
      ok = false;
      failed = "touchpad/L2/R2 bits must be unbound";
    }
    sink.check("input", "unbound_ds4_controls_have_no_neutral_button", ok,
               ok ? "square/triangle/L3/R3 mapped, touchpad/L2/R2 bits dropped"
                  : failed);
  }
  {
    const dgi::GamepadState center =
        dgi::ps4_pad_sample_to_gamepad(neutral_sample(0u));
    const bool zero_ok =
        near_f(center.left_stick.x, 0.0f) && near_f(center.left_stick.y, 0.0f) &&
        near_f(center.right_stick.x, 0.0f) &&
        near_f(center.right_stick.y, 0.0f) &&
        near_f(center.left_trigger, 0.0f) &&
        near_f(center.right_trigger, 0.0f);
    dgi::Ps4PadSample s = neutral_sample(0u);
    s.left_x = 255;
    s.left_y = 0;
    s.right_x = 0;
    s.right_y = 255;
    s.l2 = 128;
    s.r2 = 255;
    const dgi::GamepadState full = dgi::ps4_pad_sample_to_gamepad(s);
    const bool full_ok =
        near_f(full.left_stick.x, 1.0f) && near_f(full.left_stick.y, 1.0f) &&
        near_f(full.right_stick.x, -1.0f) &&
        near_f(full.right_stick.y, -1.0f) &&
        near_f(full.left_trigger, 128.0f / 255.0f, 1e-5f) &&
        near_f(full.right_trigger, 1.0f);
    sink.check("input", "stick_and_trigger_conversion",
               zero_ok && full_ok,
               (zero_ok && full_ok)
                   ? "+y=up, raw 0..255 -> [-1,1], L2=128/255, R2=1"
                   : "conversion mismatch");
  }
  {
    dgi::Ps4PadSample s = neutral_sample(layout.cross);
    s.left_x = 0;
    s.left_y = 0;
    s.right_x = 255;
    s.right_y = 255;
    s.l2 = 255;
    s.r2 = 255;
    s.connected = false;
    const dgi::GamepadState pad = dgi::ps4_pad_sample_to_gamepad(s);
    const bool ok = !pad.connected && pad.buttons == 0u && !pad.has_any_input();
    sink.check("input", "disconnected_sample_is_idle", ok,
               ok ? "connected=0 yields neutral pad with no buttons/sticks/triggers"
                  : "disconnected sample leaked input");
  }

  // 3. Every mapped DS4 button -> recovered action in both action sets.
  for (const dgi::ActionSetId set : dgi::kAllActionSets) {
    const bool game = (set == dgi::ActionSetId::GameControls);
    const char* set_label = dgi::action_set_name(set);
    for (const ButtonCase& c : cases) {
      dgi::InputManager manager;
      if (!game) manager.set_action_set(set);
      feed(manager, neutral_sample(0u));
      const bool idle_ok =
          manager.state().action_set == set && no_action_held(manager.state()) &&
          manager.state().vdf_action_bits == 0u;
      feed(manager, neutral_sample(c.mask));
      const dgi::FrameState& pressed = manager.state();
      const dgi::VdfAction active_vdf = game ? c.game_vdf : c.search_vdf;
      const dgi::VdfAction other_vdf = game ? c.search_vdf : c.game_vdf;
      const bool press_ok =
          pressed.action_set == set && manager.action_held(c.action) &&
          manager.action_just_pressed(c.action) &&
          only_action_held(pressed, c.action) &&
          pressed.vdf_action_active(active_vdf) &&
          !pressed.vdf_action_active(other_vdf) &&
          !pressed.action(c.action).repeated;
      feed(manager, neutral_sample(0u));
      const dgi::FrameState& released = manager.state();
      const bool release_ok =
          !released.action(c.action).held &&
          released.action(c.action).just_released &&
          no_action_held(released) && released.vdf_action_bits == 0u;
      const std::string name =
          std::string("map_") + set_label + "_" + c.name;
      sink.check("input", name, idle_ok && press_ok && release_ok,
                 (idle_ok && press_ok && release_ok)
                     ? ("action=" +
                        std::string(dgi::logical_action_name(c.action)))
                     : "mapping mismatch");
    }
  }

  // 4. Unbound controls (Square/Triangle/L3/R3/L2/R2 bits + analog triggers +
  //    touchpad) produce no actions in either set.
  for (const dgi::ActionSetId set : dgi::kAllActionSets) {
    dgi::InputManager manager;
    if (set != dgi::ActionSetId::GameControls) manager.set_action_set(set);
    feed(manager, neutral_sample(0u));
    dgi::Ps4PadSample unbound = neutral_sample(
        layout.square | layout.triangle | layout.l3 | layout.r3 |
        layout.l2 | layout.r2 | layout.touchpad);
    unbound.l2 = 255;
    unbound.r2 = 200;
    feed(manager, unbound);
    const dgi::FrameState& st = manager.state();
    const bool ok =
        st.action_set == set && st.vdf_action_bits == 0u &&
        no_action_held(st) && no_edges(st);
    sink.check("input",
               std::string("unbound_controls_ignored_") +
                   dgi::action_set_name(set),
               ok,
               ok ? "square/triangle/L3/R3/L2/R2/touchpad + analog triggers produced no actions"
                  : "unbound control triggered an action");
  }

  // 5. Left stick in GameControls: radial deadzone -> digital D-pad gate.
  {
    dgi::InputManager manager;
    feed(manager, neutral_sample(0u));

    dgi::Ps4PadSample s = neutral_sample(0u);
    s.left_x = 132;  // 0.0315
    s.left_y = 134;  // -0.0472
    feed(manager, s);
    const bool deadzone_ok =
        no_action_held(manager.state()) &&
        manager.state().vdf_action_bits == 0u;

    s = neutral_sample(0u);
    s.left_y = 90;  // raw y=0.299 -> post-deadzone 0.132 < 0.50 gate
    feed(manager, s);
    const bool gate_low_ok = no_action_held(manager.state());

    s = neutral_sample(0u);
    s.left_y = 45;  // raw y=0.654 -> post-deadzone 0.605 >= 0.50 gate
    feed(manager, s);
    const bool up_ok =
        manager.action_held(dgi::LogicalAction::Up) &&
        manager.action_just_pressed(dgi::LogicalAction::Up) &&
        only_action_held(manager.state(), dgi::LogicalAction::Up) &&
        manager.state().vdf_action_active(dgi::VdfAction::GameUp) &&
        !manager.state().vdf_action_active(dgi::VdfAction::SearchUp) &&
        !manager.action_held(dgi::LogicalAction::MoveStick);

    s = neutral_sample(0u);
    s.left_x = 0;
    s.left_y = 0;  // up-left diagonal
    feed(manager, s);
    const bool diag_ok =
        manager.action_held(dgi::LogicalAction::Up) &&
        manager.action_held(dgi::LogicalAction::Left) &&
        !manager.action_held(dgi::LogicalAction::Down) &&
        !manager.action_held(dgi::LogicalAction::Right) &&
        manager.state().vdf_action_active(dgi::VdfAction::GameUp) &&
        manager.state().vdf_action_active(dgi::VdfAction::GameLeft);

    feed(manager, neutral_sample(0u));
    const bool release_ok =
        no_action_held(manager.state()) &&
        manager.action_just_released(dgi::LogicalAction::Up) &&
        manager.action_just_released(dgi::LogicalAction::Left);

    const bool ok = deadzone_ok && gate_low_ok && up_ok && diag_ok &&
                    release_ok;
    sink.check("input", "left_stick_gamecontrols_digital_dpad", ok,
               ok ? "deadzone 0.20, gate 0.50, diagonal Up+Left, release"
                  : "left-stick GameControls mapping mismatch");
  }

  // 6. Left stick in SearchControls: analog MoveStick, no D-pad actions.
  {
    dgi::InputManager manager;
    manager.set_action_set(dgi::ActionSetId::SearchControls);
    feed(manager, neutral_sample(0u));
    const bool neutral_ok =
        manager.state().action_set == dgi::ActionSetId::SearchControls &&
        no_action_held(manager.state());

    dgi::Ps4PadSample s = neutral_sample(0u);
    s.left_x = 135;  // 0.055 inside deadzone
    feed(manager, s);
    const bool deadzone_ok =
        no_action_held(manager.state()) &&
        manager.state().vdf_action_bits == 0u;

    s = neutral_sample(0u);
    s.left_x = 255;
    feed(manager, s);
    const dgi::ActionState& move =
        manager.state().action(dgi::LogicalAction::MoveStick);
    const bool move_x_ok =
        manager.action_held(dgi::LogicalAction::MoveStick) &&
        near_f(move.x, 1.0f, 1e-5f) && near_f(move.y, 0.0f, 1e-5f) &&
        near_f(move.magnitude, 1.0f, 1e-5f) &&
        only_action_held(manager.state(), dgi::LogicalAction::MoveStick) &&
        manager.state().vdf_action_active(dgi::VdfAction::SearchMove) &&
        !manager.state().vdf_action_active(dgi::VdfAction::SearchRight) &&
        !manager.action_held(dgi::LogicalAction::Right);

    s = neutral_sample(0u);
    s.left_y = 0;
    feed(manager, s);
    const dgi::ActionState& move_up =
        manager.state().action(dgi::LogicalAction::MoveStick);
    const bool move_y_ok =
        manager.action_held(dgi::LogicalAction::MoveStick) &&
        near_f(move_up.x, 0.0f, 1e-5f) && near_f(move_up.y, 1.0f, 1e-5f) &&
        !manager.action_held(dgi::LogicalAction::Up);

    feed(manager, neutral_sample(0u));
    const bool release_ok =
        !manager.action_held(dgi::LogicalAction::MoveStick) &&
        manager.action_just_released(dgi::LogicalAction::MoveStick);

    const bool ok = neutral_ok && deadzone_ok && move_x_ok && move_y_ok &&
                    release_ok;
    sink.check("input", "left_stick_searchcontrols_analog_move", ok,
               ok ? "MoveStick x/y/magnitude, deadzone, release; no D-pad actions"
                  : "left-stick SearchControls mapping mismatch");
  }

  // 7. Right stick in both sets: analog CameraStick with radial deadzone.
  for (const dgi::ActionSetId set : dgi::kAllActionSets) {
    dgi::InputManager manager;
    if (set != dgi::ActionSetId::GameControls) manager.set_action_set(set);
    feed(manager, neutral_sample(0u));

    dgi::Ps4PadSample s = neutral_sample(0u);
    s.right_x = 255;
    s.right_y = 0;  // (+1, +1) -> radially normalized (0.7071, 0.7071)
    feed(manager, s);
    const dgi::ActionState& cam =
        manager.state().action(dgi::LogicalAction::CameraStick);
    const dgi::VdfAction cam_vdf =
        (set == dgi::ActionSetId::GameControls) ? dgi::VdfAction::GameCamera
                                                : dgi::VdfAction::SearchCamera;
    const dgi::VdfAction other_vdf =
        (set == dgi::ActionSetId::GameControls) ? dgi::VdfAction::SearchCamera
                                                : dgi::VdfAction::GameCamera;
    const float kDiag = 0.70710678f;
    const bool full_ok =
        manager.action_held(dgi::LogicalAction::CameraStick) &&
        near_f(cam.x, kDiag) && near_f(cam.y, kDiag) &&
        near_f(cam.magnitude, 1.0f) &&
        only_action_held(manager.state(), dgi::LogicalAction::CameraStick) &&
        manager.state().vdf_action_active(cam_vdf) &&
        !manager.state().vdf_action_active(other_vdf);

    s = neutral_sample(0u);
    s.right_x = 135;
    s.right_y = 128;
    feed(manager, s);
    const bool deadzone_ok =
        no_action_held(manager.state()) &&
        manager.state().vdf_action_bits == 0u &&
        !manager.action_held(dgi::LogicalAction::CameraStick);

    sink.check("input",
               std::string("right_stick_camera_") + dgi::action_set_name(set),
               full_ok && deadzone_ok,
               (full_ok && deadzone_ok)
                   ? "analog CameraStick (0.7071,0.7071) mag=1.0; deadzone=0"
                   : "right-stick CameraStick mapping mismatch");
  }

  // 8. Action-set switch while a button is held suppresses press/release edges.
  {
    dgi::InputManager manager;
    feed(manager, neutral_sample(0u));
    feed(manager, neutral_sample(layout.cross));
    const bool pressed_ok =
        manager.action_held(dgi::LogicalAction::Confirm) &&
        manager.action_just_pressed(dgi::LogicalAction::Confirm);

    manager.set_action_set(dgi::ActionSetId::SearchControls);
    feed(manager, neutral_sample(layout.cross));
    const dgi::FrameState& switched = manager.state();
    const bool switch_ok =
        switched.action_set == dgi::ActionSetId::SearchControls &&
        manager.action_held(dgi::LogicalAction::Confirm) &&
        !manager.action_just_pressed(dgi::LogicalAction::Confirm) &&
        !manager.action_just_released(dgi::LogicalAction::Confirm) &&
        !manager.state().action(dgi::LogicalAction::Confirm).repeated &&
        manager.state().action(dgi::LogicalAction::Confirm).held_frames == 1u &&
        switched.vdf_action_active(dgi::VdfAction::SearchInteract) &&
        !switched.vdf_action_active(dgi::VdfAction::GameInteract);

    feed(manager, neutral_sample(layout.cross));
    const bool sustained_ok =
        manager.action_held(dgi::LogicalAction::Confirm) &&
        !manager.action_just_pressed(dgi::LogicalAction::Confirm) &&
        manager.state().action(dgi::LogicalAction::Confirm).held_frames == 2u;

    manager.set_action_set(dgi::ActionSetId::GameControls);
    feed(manager, neutral_sample(layout.cross));
    const dgi::FrameState& back = manager.state();
    const bool back_ok =
        back.action_set == dgi::ActionSetId::GameControls &&
        manager.action_held(dgi::LogicalAction::Confirm) &&
        !manager.action_just_pressed(dgi::LogicalAction::Confirm) &&
        manager.state().action(dgi::LogicalAction::Confirm).held_frames == 1u &&
        back.vdf_action_active(dgi::VdfAction::GameInteract) &&
        !back.vdf_action_active(dgi::VdfAction::SearchInteract);

    feed(manager, neutral_sample(0u));
    const bool release_ok =
        !manager.action_held(dgi::LogicalAction::Confirm) &&
        manager.action_just_released(dgi::LogicalAction::Confirm) &&
        manager.state().vdf_action_bits == 0u;

    const bool ok = pressed_ok && switch_ok && sustained_ok && back_ok &&
                    release_ok;
    sink.check("input", "action_set_switch_suppresses_edges_while_held", ok,
               ok ? "GameControls<->SearchControls suppressed edges; held_frames reset to 1"
                  : "action-set transition edge mismatch");
  }

  // 9. Menu auto-repeat schedule (default delay=12, interval=4).
  {
    dgi::InputManager manager;
    std::vector<int> repeat_frames;
    bool edges_ok = true;
    for (int frame = 1; frame <= 24; ++frame) {
      feed(manager, neutral_sample(layout.cross));
      const dgi::ActionState& confirm =
          manager.state().action(dgi::LogicalAction::Confirm);
      if (confirm.just_pressed != (frame == 1)) edges_ok = false;
      if (!confirm.held ||
          confirm.held_frames != static_cast<std::uint32_t>(frame)) {
        edges_ok = false;
      }
      if (confirm.repeated) repeat_frames.push_back(frame);
    }
    const bool schedule_ok =
        repeat_frames.size() == 3 && repeat_frames[0] == 13 &&
        repeat_frames[1] == 17 && repeat_frames[2] == 21;
    sink.check("input", "menu_auto_repeat_schedule", edges_ok && schedule_ok,
               "delay=12 interval=4 repeated_frames=" +
                   join_ints(repeat_frames));
  }

  // 10. Disconnect sample feeds an idle frame and releases held actions.
  {
    dgi::InputManager manager;
    feed(manager, neutral_sample(0u));
    feed(manager, neutral_sample(layout.cross));
    dgi::Ps4PadSample disconnected = neutral_sample(layout.cross);
    disconnected.left_x = 0;
    disconnected.right_y = 0;
    disconnected.l2 = 255;
    disconnected.connected = false;
    const dgi::RawInputFrame frame = to_frame(disconnected);
    const bool conv_ok = !frame.gamepad.connected &&
                         frame.gamepad.buttons == 0u &&
                         !frame.gamepad.has_any_input();
    manager.update(frame);
    const dgi::FrameState& st = manager.state();
    const bool ok =
        conv_ok && !manager.action_held(dgi::LogicalAction::Confirm) &&
        manager.action_just_released(dgi::LogicalAction::Confirm) &&
        no_action_held(st) && st.vdf_action_bits == 0u;
    sink.check("input", "disconnect_releases_held_actions", ok,
               ok ? "connected=0 frame released Confirm and cleared VDF bits"
                  : "disconnect/held-action release mismatch");
  }

  // 11. Layout is data-driven: custom cross mask only maps with that layout.
  {
    dgi::Ps4PadLayout custom = dgi::ps4_default_layout();
    custom.cross = 0x00000001u;
    const dgi::Ps4PadSample sample = neutral_sample(0x00000001u);
    const dgi::GamepadState custom_pad =
        dgi::ps4_pad_sample_to_gamepad(sample, custom);
    const dgi::GamepadState default_pad =
        dgi::ps4_pad_sample_to_gamepad(sample);
    dgi::InputManager manager;
    manager.update(to_frame(sample, custom));
    const bool ok =
        custom_pad.is_down(dgi::PadButton::ButtonA) &&
        !custom_pad.is_down(dgi::PadButton::ButtonB) &&
        default_pad.buttons == 0u &&
        manager.action_held(dgi::LogicalAction::Confirm) &&
        manager.action_just_pressed(dgi::LogicalAction::Confirm);
    sink.check("input", "custom_layout_override_is_data_driven", ok,
               ok ? "cross=0x00000001 override maps ButtonA only with custom layout"
                  : "layout override mismatch");
  }

  // 12. Analog triggers are preserved on GamepadState and unbound in VDF sets.
  {
    dgi::Ps4PadSample sample = neutral_sample(0u);
    sample.l2 = 128;
    sample.r2 = 255;
    const dgi::GamepadState pad = dgi::ps4_pad_sample_to_gamepad(sample);
    dgi::InputManager manager;
    feed(manager, sample);
    const bool ok =
        near_f(pad.left_trigger, 128.0f / 255.0f, 1e-5f) &&
        near_f(pad.right_trigger, 1.0f) &&
        manager.state().vdf_action_bits == 0u &&
        no_action_held(manager.state()) && no_edges(manager.state());
    sink.check("input", "analog_triggers_preserved_and_unbound", ok,
               ok ? "L2=128/255, R2=1.0 on GamepadState; no VDF binding"
                  : "trigger handling mismatch");
  }

  return sink.failures_in("input") == failures_before;
}

// ---------------------------------------------------------------------------
// Phase 2: live OpenOrbis scePad/sceUserService probe
// ---------------------------------------------------------------------------

bool run_live_input_probe(
    dgi::Ps4RuntimeInput& input, const LiveInputOptions& options,
    SmokeSink& sink, LiveInputSummary* summary,
    const std::function<void(std::uint64_t)>& before_poll) {
  LiveInputSummary local;
  LiveInputSummary* out = summary ? summary : &local;
  *out = LiveInputSummary{};
  const int failures_before = sink.failures_in("input");
  const int max_frames = options.max_frames > 0 ? options.max_frames : 1;

  sink.info("input: live probe start max_frames=" +
            std::to_string(max_frames) + " frame_delay_ms=" +
            std::to_string(options.frame_delay_ms) + " require_fresh=" +
            (options.require_fresh ? "true" : "false"));

  const bool ready_at_start = input.start();
  out->started = ready_at_start;
  sink.info(std::string("input: start() -> ") +
            (ready_at_start ? "ready (user resolved, pad open)"
                            : "not ready yet (will retry through poll())"));

  std::array<bool, dgi::kLogicalActionCount> prev_held{};
  dgi::ActionSetId prev_set = input.action_set();
  constexpr std::size_t kMaxLoggedTransitions = 512;

  for (int frame = 0; frame < max_frames; ++frame) {
    if (before_poll) before_poll(static_cast<std::uint64_t>(frame));
    const bool fresh = input.poll();
    ++out->polls;
    if (fresh) {
      ++out->fresh_frames;
      out->fresh_observed = true;
    }
    if (input.connected()) out->connected = true;

    const dgi::ActionSetId set = input.action_set();
    if (set != prev_set) {
      sink.info("input: action_set " + std::string(dgi::action_set_name(prev_set)) +
                " -> " + dgi::action_set_name(set) + " at frame " +
                std::to_string(frame));
      prev_set = set;
      prev_held.fill(false);
    }
    const dgi::FrameState& state = input.state();
    for (const dgi::LogicalAction action : dgi::kAllLogicalActions) {
      const std::size_t index = dgi::logical_action_index(action);
      const bool held = state.action(action).held;
      if (held != prev_held[index]) {
        ++out->action_transitions;
        const std::string label = std::string(dgi::action_set_name(set)) +
                                  ":" +
                                  dgi::logical_action_name(action) +
                                  (held ? "+" : "-");
        if (out->transitions.size() < kMaxLoggedTransitions) {
          out->transitions.push_back(label);
          sink.info("input: transition frame=" + std::to_string(frame) +
                    " " + label);
        }
      }
      prev_held[index] = held;
    }
    if (options.frame_delay_ms > 0 && frame + 1 < max_frames) {
      dg::platform::sleepForMs(
          static_cast<std::uint64_t>(options.frame_delay_ms));
    }
  }

  const dgi::Ps4InputIntegration& integration = input.integration();
  const dgi::Ps4InputIntegrationStats& stats = integration.stats();
  const dgi::Ps4BackendStats& bstats = integration.backend().stats();
  const std::string stats_detail =
      "polls=" + std::to_string(out->polls) +
      " fresh=" + std::to_string(out->fresh_frames) +
      " transitions=" + std::to_string(out->action_transitions) +
      " user_ready=" + (integration.user_ready() ? "1" : "0") +
      " user_id=" + std::to_string(integration.user_id()) +
      " user_method=" +
      dgi::ps4_user_resolve_method_name(integration.user_method()) +
      " backend_polls=" + std::to_string(bstats.polls) +
      " read_ok=" + std::to_string(bstats.read_ok) +
      " read_failures=" + std::to_string(bstats.read_failures) +
      " open_attempts=" + std::to_string(bstats.open_attempts) +
      " open_failures=" + std::to_string(bstats.open_failures) +
      " integration_fresh=" + std::to_string(stats.fresh_frames) +
      " integration_idle=" + std::to_string(stats.idle_frames);
  sink.info("input: live stats " + stats_detail);

  if (out->fresh_observed) {
    out->result = "observed";
    sink.check("input", "live_pad_fresh_sample", true, stats_detail);
    const bool read_path_ok =
        bstats.fresh_frames == out->fresh_frames &&
        bstats.read_ok >= out->fresh_frames && out->fresh_frames > 0 &&
        stats.fresh_frames == out->fresh_frames;
    sink.check("input", "live_sce_pad_read_path", read_path_ok,
               "backend fresh_frames=" + std::to_string(bstats.fresh_frames) +
                   " read_ok=" + std::to_string(bstats.read_ok) +
                   " integration fresh=" + std::to_string(stats.fresh_frames));
  } else {
    out->result = "pending";
    sink.info("input: PENDING no fresh scePad sample within " +
              std::to_string(out->polls) +
              " polls (no DS4 attached, scePadOpen failed, or user service "
              "unresolved); persistence phase still runs");
    if (options.require_fresh) {
      sink.check("input", "live_pad_fresh_sample", false,
                 "require_fresh set but no fresh sample: " + stats_detail);
    }
  }

  input.stop();
  bool released = !input.connected();
  for (const dgi::LogicalAction action : dgi::kAllLogicalActions) {
    if (input.state().action(action).held) released = false;
  }
  sink.check("input", "live_stop_releases_actions", released,
             released ? "pad closed and idle frame applied (no held actions)"
                      : "pad still connected or an action stayed held after stop");
  return sink.failures_in("input") == failures_before;
}

// ---------------------------------------------------------------------------
// Phase 3: save-root persistence smoke
// ---------------------------------------------------------------------------

namespace {

// Reject "" , "/" and Windows drive roots ("C:/") as destructive smoke roots.
bool is_filesystem_root(const std::string& path) {
  if (path.empty()) return true;
  if (path == "/" || path == "//") return true;
  if (path.size() == 3 && path[1] == ':' && path[2] == '/') return true;
  return false;
}

}  // namespace

void clean_smoke_root(const std::string& root) {
  if (is_filesystem_root(root)) return;
  static const char* const kSuffixes[] = {"", ".bak", ".corrupt",
                                           ".bak.corrupt", ".tmp", ".lock"};
  const std::string roots[] = {root, dg::platform::pathJoin(root, "newer")};
  for (const std::string& base : roots) {
    const dp::PersistencePaths paths = dp::persistence_paths_for_root(base);
    for (const std::string& primary : store_primaries(paths)) {
      for (const char* suffix : kSuffixes) {
        (void)ds::remove_file(primary + suffix);
      }
    }
  }
}

bool run_persistence_smoke(const std::string& root, SmokeSink& sink,
                           PersistenceSmokeSummary* summary) {
  PersistenceSmokeSummary local;
  PersistenceSmokeSummary* out = summary ? summary : &local;
  out->artifacts.clear();
  out->root = root;
  out->ok = false;
  const int failures_before = sink.failures_in("save");
  const auto check = [&sink](const std::string& name, bool ok,
                             const std::string& detail = std::string()) {
    return sink.check("save", name, ok, detail);
  };

  if (is_filesystem_root(root)) {
    check("save_root_sane", false,
          "refusing to run destructive smoke in empty/filesystem root");
    return false;
  }
  clean_smoke_root(root);

  const dp::PersistencePaths paths = dp::persistence_paths_for_root(root);
  const std::string newer_root = dg::platform::pathJoin(root, "newer");
  const dp::PersistencePaths newer_paths =
      dp::persistence_paths_for_root(newer_root);
  const dp::PersistenceService service(paths);
  sink.info("save: smoke_root=" + paths.root +
            " (known smoke files wiped before run)");

  const ds::Result<void> dirs = service.ensure_directories();
  check("ensure_directories", dirs.ok(),
        dirs.ok() ? paths.root : dirs.error().message);

  // --- Missing files return defaults; reads create nothing. ---------------
  {
    const dp::ProfileLoadResult missing = service.load_profile();
    check("initial_profile_defaults_missing",
          missing.status == ds::LoadStatus::DefaultsFileMissing &&
              missing.used_defaults && !missing.usable() &&
              missing.value == ds::default_profile_save(),
          std::string("status=") + ds::load_status_name(missing.status));
    const dp::PersistenceSnapshot empty = service.load_all();
    bool slots_empty =
        empty.slots.size() == static_cast<std::size_t>(dp::kMaxSaveSlots);
    for (const dp::SlotInfo& info : empty.slots) {
      if (info.state != dp::SlotState::Empty) slots_empty = false;
    }
    check("initial_snapshot_empty",
          !empty.has_game_save &&
              empty.profile.status == ds::LoadStatus::DefaultsFileMissing &&
              empty.system.status == ds::LoadStatus::DefaultsFileMissing &&
              empty.challenge.status == ds::LoadStatus::DefaultsFileMissing &&
              empty.settings.status == ds::LoadStatus::DefaultsFileMissing &&
              empty.achievements.status ==
                  ds::LoadStatus::DefaultsFileMissing &&
              slots_empty,
          "has_game_save=0 slots=" + std::to_string(empty.slots.size()));
  }

  // --- First-launch bootstrap (same flow as ps4_runtime_ports.cpp). -------
  {
    const dp::BootstrapResult boot = service.bootstrap();
    const bool ok =
        boot.ok && boot.settings_created &&
        boot.settings.status == ds::LoadStatus::Loaded &&
        boot.settings.usable() && boot.settings.value.language == "en" &&
        !ds::path_exists(paths.system_path()) &&
        ds::path_exists(paths.settings_path());
    check("bootstrap_first_launch", ok,
          "detail=" + boot.detail +
              " settings_language=" + boot.settings.value.language);
  }

  // --- Typed store round-trips. -------------------------------------------
  const ds::ProfileSave profile_a = make_profile_a();
  const ds::ChallengeSave challenge_a = make_challenge_a();
  const ds::SystemSave system_a = make_system_a();
  const ds::GameUserSettings settings_a = make_settings_a();
  const ds::AchievementsSave achievements_a = make_achievements_a();
  {
    const ds::Result<void> saved = service.save_profile(profile_a);
    const dp::ProfileLoadResult loaded = service.load_profile();
    const bool ok =
        saved.ok() && loaded.status == ds::LoadStatus::Loaded &&
        loaded.usable() && !loaded.used_defaults &&
        loaded.value == profile_a;
    check("profile_roundtrip", ok,
          ok ? "coins=1234 schema v2, all fields equal"
             : (saved.ok() ? std::string("load status=") +
                                 ds::load_status_name(loaded.status) + " " +
                                 loaded.detail
                           : saved.error().message));
  }
  {
    const ds::Result<void> saved = service.save_challenge(challenge_a);
    const dp::ChallengeLoadResult loaded = service.load_challenge();
    const bool ok = saved.ok() &&
                    loaded.status == ds::LoadStatus::Loaded &&
                    loaded.usable() && loaded.value == challenge_a;
    check("challenge_roundtrip", ok, ok ? "battle_round=3 schema v1" : "mismatch");
  }
  {
    const ds::Result<void> saved = service.save_system(system_a);
    const dp::SystemLoadResult loaded = service.load_system();
    const bool ok = saved.ok() && loaded.status == ds::LoadStatus::Loaded &&
                    loaded.usable() && loaded.value == system_a;
    check("system_roundtrip", ok, ok ? "language=ja boot_flow_played=1" : "mismatch");
  }
  {
    const ds::Result<void> saved = service.save_settings(settings_a);
    const dp::SettingsLoadResult loaded = service.load_settings();
    const bool ok = saved.ok() && loaded.status == ds::LoadStatus::Loaded &&
                    loaded.usable() && loaded.value == settings_a;
    check("settings_roundtrip", ok,
          ok ? "master=73 text_speed=Fast language=ja" : "mismatch");
  }
  {
    const ds::Result<void> saved = service.save_achievements(achievements_a);
    const dp::AchievementsLoadResult loaded = service.load_achievements();
    const bool ok = saved.ok() && loaded.status == ds::LoadStatus::Loaded &&
                    loaded.usable() && loaded.value == achievements_a;
    check("achievements_roundtrip", ok,
          ok ? "records=2 stats=1 (value=42 pending=1)" : "mismatch");
  }

  // --- Atomic save + .bak rotation. ---------------------------------------
  std::string profile_a_bytes;
  const bool read_a = read_exact(paths.profile_path(), profile_a_bytes);
  ds::ProfileSave profile_b = profile_a;
  profile_b.coins = 2345;
  profile_b.player_level = 8;
  ds::sanitize_profile_save(profile_b);
  {
    const ds::Result<void> saved = service.save_profile(profile_b);
    const std::string bak = read_or_empty(paths.profile_path() + ".bak");
    const dp::ProfileLoadResult loaded = service.load_profile();
    const bool ok = saved.ok() && read_a && starts_with_dgrs(profile_a_bytes) &&
                    bak == profile_a_bytes &&
                    loaded.status == ds::LoadStatus::Loaded &&
                    loaded.value.coins == 2345 &&
                    loaded.value.player_level == 8 &&
                    !ds::path_exists(paths.profile_path() + ".tmp") &&
                    !ds::path_exists(paths.profile_path() + ".lock");
    check("profile_atomic_save_and_backup_rotation", ok,
          ok ? ".bak == previous primary bytes; primary coins=2345; no .tmp/.lock"
             : "backup rotation mismatch");
  }

  // --- Corrupt primary -> recover from backup, quarantine .corrupt. -------
  {
    const std::string garbage = "p65-garbage-profile-primary";
    const bool wrote = write_raw(paths.profile_path(), garbage);
    const dp::ProfileLoadResult recovered = service.load_profile();
    const std::string corrupt =
        read_or_empty(paths.profile_path() + ".corrupt");
    const std::string rewritten = read_or_empty(paths.profile_path());
    const bool ok =
        wrote &&
        recovered.status == ds::LoadStatus::RecoveredFromBackup &&
        recovered.error == ds::ErrorCode::Ok && recovered.usable() &&
        !recovered.used_defaults && recovered.value.coins == 1234 &&
        corrupt == garbage && starts_with_dgrs(rewritten) &&
        recovered.detail.find("recovered from backup") != std::string::npos;
    check("profile_corrupt_primary_recovers_backup", ok,
          ok ? "RecoveredFromBackup coins=1234; .corrupt kept; primary rewritten"
             : std::string("status=") + ds::load_status_name(recovered.status) +
                   " coins=" + std::to_string(recovered.value.coins));
  }

  // --- Both primary and backup corrupt -> defaults + quarantine. ----------
  {
    const std::string dead_primary = "p65-dead-profile-primary";
    const std::string dead_backup = "p65-dead-profile-backup";
    write_raw(paths.profile_path(), dead_primary);
    write_raw(paths.profile_path() + ".bak", dead_backup);
    const dp::ProfileLoadResult dead = service.load_profile();
    const bool ok =
        dead.status == ds::LoadStatus::DefaultsAfterCorruption &&
        dead.used_defaults && !dead.usable() &&
        dead.error != ds::ErrorCode::Ok &&
        dead.value == ds::default_profile_save() &&
        read_or_empty(paths.profile_path() + ".corrupt") == dead_primary &&
        read_or_empty(paths.profile_path() + ".bak.corrupt") == dead_backup &&
        !ds::path_exists(paths.profile_path()) &&
        !ds::path_exists(paths.profile_path() + ".bak");
    check("profile_double_corruption_quarantined", ok,
          ok ? "DefaultsAfterCorruption; both quarantined; no primary/.bak left"
             : "double-corruption quarantine mismatch");
  }

  // --- Fresh profile save after quarantine. -------------------------------
  ds::ProfileSave profile_final = profile_a;
  profile_final.coins = 3456;
  profile_final.player_level = 9;
  ds::sanitize_profile_save(profile_final);
  {
    const ds::Result<void> saved = service.save_profile(profile_final);
    const dp::ProfileLoadResult loaded = service.load_profile();
    const bool ok = saved.ok() && loaded.status == ds::LoadStatus::Loaded &&
                    loaded.usable() && loaded.value.coins == 3456 &&
                    loaded.value.player_level == 9;
    check("profile_resave_after_quarantine", ok,
          ok ? "Loaded coins=3456 after fresh save" : "resave mismatch");
  }

  // --- Language defaults sync + validation (before newer-schema test). ----
  {
    const ds::Result<void> set_fr = service.set_language("fr");
    const dp::SystemLoadResult sys_fr = service.load_system();
    const dp::SettingsLoadResult set_fr_loaded = service.load_settings();
    const bool set_ok =
        set_fr.ok() && sys_fr.status == ds::LoadStatus::Loaded &&
        sys_fr.usable() && sys_fr.value.language == "fr" &&
        !sys_fr.value.no_language_select &&
        sys_fr.value.boot_flow_played && sys_fr.value.last_window_title.empty() &&
        set_fr_loaded.status == ds::LoadStatus::Loaded &&
        set_fr_loaded.value.language == "fr" &&
        set_fr_loaded.value.sound_volume_master == 73;
    const ds::Result<void> bad = service.set_language("zz");
    const dp::SystemLoadResult after_bad = service.load_system();
    const bool bad_ok =
        !bad.ok() && bad.error().code == ds::ErrorCode::ValidationFailed &&
        after_bad.usable() && after_bad.value.language == "fr";
    check("language_sync_set_and_validate", set_ok && bad_ok,
          (set_ok && bad_ok)
              ? "set_language(fr) mirrored to system+settings; set_language(zz) rejected"
              : std::string("set=") + (set_fr.ok() ? "ok" : set_fr.error().message) +
                    " system=" + sys_fr.value.language +
                    " settings=" + set_fr_loaded.value.language);
  }

  // --- Newer-schema system + slot refusal (isolated newer/ sub-root). -----
  {
    const dp::PersistenceService newer_service(newer_paths);
    const ds::Result<void> newer_dirs = newer_service.ensure_directories();
    check("newer_root_directories", newer_dirs.ok(),
          newer_dirs.ok() ? newer_root : newer_dirs.error().message);

    ds::Json payload = ds::Json::object();
    payload.set("schemaVersion", 77);
    payload.set("language", "ja");
    payload.set("noLanguageSelect", false);
    payload.set("bootFlowPlayed", true);
    payload.set("lastWindowTitle", "future");
    const ds::Result<std::string> encoded = ds::encode_dgrs(payload, true);
    bool setup_ok = encoded.ok() &&
                    write_raw(newer_paths.system_path(), encoded.value());
    std::string newer_system_bytes;
    setup_ok = setup_ok &&
               read_exact(newer_paths.system_path(), newer_system_bytes);

    const dp::SystemLoadResult sys = newer_service.load_system();
    const bool load_ok =
        sys.status == ds::LoadStatus::UnsupportedNewerVersion &&
        sys.error == ds::ErrorCode::UnsupportedVersion && sys.used_defaults &&
        !sys.usable() && sys.value == ds::default_system_save();
    const ds::Result<void> save_refused =
        newer_service.save_system(ds::default_system_save());
    const bool save_ok =
        !save_refused.ok() &&
        save_refused.error().code == ds::ErrorCode::UnsupportedVersion;
    bool update_called = false;
    const ds::Result<void> update_refused = newer_service.update_system(
        [&update_called](ds::SystemSave& s) {
          update_called = true;
          s.language = "en";
          return true;
        });
    const bool update_ok =
        !update_refused.ok() &&
        update_refused.error().code == ds::ErrorCode::UnsupportedVersion &&
        !update_called;
    std::string after_bytes;
    const bool read_after =
        read_exact(newer_paths.system_path(), after_bytes);
    const bool untouched_ok =
        setup_ok && read_after && after_bytes == newer_system_bytes &&
        !ds::path_exists(newer_paths.system_path() + ".bak") &&
        !ds::path_exists(newer_paths.system_path() + ".corrupt");
    check("newer_system_schema_preserved",
          load_ok && save_ok && update_ok && untouched_ok,
          (load_ok && save_ok && update_ok && untouched_ok)
              ? "schemaVersion=77 -> UnsupportedNewerVersion; save/update refused; bytes untouched"
              : "newer-schema system handling mismatch");
  }
  {
    ds::Json slot_payload = ds::Json::object();
    slot_payload.set("schemaVersion", 42);
    slot_payload.set("slot", 7);
    const ds::Result<std::string> encoded = ds::encode_dgrs(slot_payload, true);
    bool setup_ok = encoded.ok() &&
                    write_raw(newer_paths.slot_path(7), encoded.value());
    std::string newer_slot_bytes;
    setup_ok = setup_ok &&
               read_exact(newer_paths.slot_path(7), newer_slot_bytes);

    const dp::PersistenceService newer_service(newer_paths);
    const std::vector<dp::SlotInfo> listed = newer_service.list_slots();
    const bool list_ok = listed.size() ==
                             static_cast<std::size_t>(dp::kMaxSaveSlots) &&
                         listed[7].state == dp::SlotState::UnsupportedVersion;
    bool update_called = false;
    const ds::Result<void> update_refused =
        newer_service.update_slot(7, [&update_called](dp::SaveSlot& s) {
          update_called = true;
          s.profile.coins = 1;
          return true;
        });
    const bool update_ok =
        !update_refused.ok() &&
        update_refused.error().code == ds::ErrorCode::UnsupportedVersion &&
        !update_called;
    dp::SaveSlot bad = dp::default_save_slot(7);
    bad.label = "should-not-write";
    const ds::Result<void> save_refused = newer_service.save_slot(bad);
    const bool save_ok =
        !save_refused.ok() &&
        save_refused.error().code == ds::ErrorCode::UnsupportedVersion;
    std::string after_bytes;
    const bool read_after =
        read_exact(newer_paths.slot_path(7), after_bytes);
    const bool untouched_ok =
        setup_ok && read_after && after_bytes == newer_slot_bytes &&
        !ds::path_exists(newer_paths.slot_path(7) + ".bak") &&
        !ds::path_exists(newer_paths.slot_path(7) + ".corrupt");
    check("newer_slot_schema_preserved",
          list_ok && update_ok && save_ok && untouched_ok,
          (list_ok && update_ok && save_ok && untouched_ok)
              ? "slot schemaVersion=42 -> UnsupportedVersion in list; update/save refused; bytes untouched"
              : "newer-schema slot handling mismatch");
  }

  // --- Save slot lifecycle + recovery in the main smoke root. -------------
  {
    const std::vector<dp::SlotInfo> initial = service.list_slots();
    bool empty_ok =
        initial.size() == static_cast<std::size_t>(dp::kMaxSaveSlots);
    for (const dp::SlotInfo& info : initial) {
      if (info.state != dp::SlotState::Empty) empty_ok = false;
    }
    check("slots_initial_empty_16", empty_ok,
          "slots=" + std::to_string(initial.size()));
  }

  dp::SaveSlot slot0 = dp::default_save_slot(0);
  slot0.saved_at = "2026-12-30T01:02:03Z";
  slot0.label = "p65-smoke-slot";
  slot0.play_time_seconds = 3600;
  slot0.profile.coins = 555;
  slot0.profile.player_level = 4;
  slot0.challenge.max_started_internal_level = 2;
  slot0.challenge.battle_round = 1;
  dp::sanitize_save_slot(slot0);
  {
    const ds::Result<dp::SaveSlot> created = service.create_slot(0, slot0);
    const bool created_ok =
        created.ok() && created.value().slot == 0 &&
        created.value().label == "p65-smoke-slot" &&
        created.value().profile.coins == 555 &&
        ds::path_exists(paths.slot_path(0));
    const ds::Result<dp::SaveSlot> dup = service.create_slot(0, slot0);
    const bool dup_ok =
        !dup.ok() && dup.error().code == ds::ErrorCode::AlreadyExists;
    check("slot0_create_and_duplicate_guard", created_ok && dup_ok,
          created_ok && dup_ok
              ? "slot 0 created (coins=555); duplicate -> AlreadyExists"
              : "slot create/duplicate mismatch");
  }
  {
    dp::SaveSlot v2 = slot0;
    v2.label = "p65-smoke-slot-v2";
    v2.play_time_seconds = 4200;
    v2.profile.coins = 666;
    dp::sanitize_save_slot(v2);
    const ds::Result<void> saved = service.save_slot(v2);
    const dp::SlotLoadResult loaded = service.load_slot(0);
    const bool saved_ok =
        saved.ok() && loaded.status == ds::LoadStatus::Loaded &&
        loaded.value.profile.coins == 666 &&
        loaded.value.label == "p65-smoke-slot-v2" && loaded.value.slot == 0;
    const ds::Result<void> updated = service.update_slot(
        0, [](dp::SaveSlot& s) {
          s.profile.coins += 1;
          s.play_time_seconds += 60;
          return true;
        });
    const dp::SlotLoadResult after_update = service.load_slot(0);
    const std::vector<dp::SlotInfo> listed = service.list_slots();
    const bool update_ok =
        updated.ok() && after_update.status == ds::LoadStatus::Loaded &&
        after_update.value.profile.coins == 667 &&
        after_update.value.play_time_seconds == 4260 &&
        after_update.value.slot == 0 &&
        listed.size() == static_cast<std::size_t>(dp::kMaxSaveSlots) &&
        listed[0].state == dp::SlotState::Valid &&
        listed[0].summary.coins == 667 &&
        listed[0].summary.label == "p65-smoke-slot-v2" &&
        listed[0].summary.play_time_seconds == 4260;
    check("slot0_save_update_list", saved_ok && update_ok,
          (saved_ok && update_ok)
              ? "save rotates .bak; update_slot coins=667; list_slots Valid summary"
              : "slot save/update/list mismatch");
  }
  {
    const std::string garbage = "p65-garbage-slot-primary";
    const bool wrote = write_raw(paths.slot_path(0), garbage);
    const dp::SlotLoadResult recovered = service.load_slot(0);
    const std::string corrupt =
        read_or_empty(paths.slot_path(0) + ".corrupt");
    const std::string rewritten = read_or_empty(paths.slot_path(0));
    const bool ok =
        wrote &&
        recovered.status == ds::LoadStatus::RecoveredFromBackup &&
        recovered.error == ds::ErrorCode::Ok && recovered.usable() &&
        !recovered.used_defaults && recovered.value.profile.coins == 666 &&
        recovered.value.slot == 0 && corrupt == garbage &&
        starts_with_dgrs(rewritten) &&
        recovered.detail.find("recovered from backup") != std::string::npos;
    check("slot0_corrupt_primary_recovers_backup", ok,
          ok ? "RecoveredFromBackup coins=666; .corrupt kept; primary rewritten"
             : "slot backup recovery mismatch");
  }
  {
    const std::string dead_primary = "p65-dead-slot-primary";
    const std::string dead_backup = "p65-dead-slot-backup";
    write_raw(paths.slot_path(0), dead_primary);
    write_raw(paths.slot_path(0) + ".bak", dead_backup);
    const dp::SlotLoadResult dead = service.load_slot(0);
    const bool ok =
        dead.status == ds::LoadStatus::DefaultsAfterCorruption &&
        dead.used_defaults && !dead.usable() &&
        dead.error != ds::ErrorCode::Ok &&
        dead.value == dp::default_save_slot(0) &&
        read_or_empty(paths.slot_path(0) + ".corrupt") == dead_primary &&
        read_or_empty(paths.slot_path(0) + ".bak.corrupt") == dead_backup &&
        !ds::path_exists(paths.slot_path(0)) &&
        !ds::path_exists(paths.slot_path(0) + ".bak");
    check("slot0_double_corruption_quarantined", ok,
          ok ? "DefaultsAfterCorruption; both quarantined; slot empty"
             : "slot double-corruption mismatch");
  }
  dp::SaveSlot final_slot = dp::default_save_slot(0);
  final_slot.saved_at = "2026-12-30T01:02:03Z";
  final_slot.label = "p65-final-slot";
  final_slot.play_time_seconds = 1800;
  final_slot.profile.coins = 888;
  dp::sanitize_save_slot(final_slot);
  {
    const ds::Result<dp::SaveSlot> recreated =
        service.create_slot(0, final_slot);
    const dp::SlotLoadResult loaded = service.load_slot(0);
    const bool ok = recreated.ok() && loaded.status == ds::LoadStatus::Loaded &&
                    loaded.usable() && loaded.value.profile.coins == 888 &&
                    loaded.value.label == "p65-final-slot";
    check("slot0_recreate_after_quarantine", ok,
          ok ? "create_slot(0) after quarantine -> Loaded coins=888"
             : "slot recreate mismatch");
  }
  {
    dp::SaveSlot slot15 = dp::default_save_slot(15);
    slot15.label = "p65-slot-15";
    slot15.profile.coins = 1515;
    dp::sanitize_save_slot(slot15);
    const ds::Result<dp::SaveSlot> created = service.create_slot(15, slot15);
    const dp::SlotLoadResult loaded = service.load_slot(15);
    const ds::Result<void> deleted = service.delete_slot(15);
    const ds::Result<void> deleted_again = service.delete_slot(15);
    const dp::SlotLoadResult out_of_range = service.load_slot(16);
    const bool ok =
        created.ok() && loaded.status == ds::LoadStatus::Loaded &&
        loaded.value.slot == 15 && loaded.value.profile.coins == 1515 &&
        deleted.ok() && !deleted_again.ok() &&
        deleted_again.error().code == ds::ErrorCode::NotFound &&
        !ds::path_exists(paths.slot_path(15)) &&
        out_of_range.status == ds::LoadStatus::IoFailure &&
        out_of_range.error == ds::ErrorCode::ValidationFailed &&
        !out_of_range.usable();
    check("slot15_create_delete_and_range_check", ok,
          ok ? "slot 15 create/load/delete; second delete NotFound; slot 16 -> ValidationFailed"
             : "slot 15/range mismatch");
  }

  // --- Final consistent snapshot. -----------------------------------------
  {
    const dp::PersistenceSnapshot snapshot = service.load_all();
    bool ok = snapshot.has_game_save &&
              snapshot.profile.status == ds::LoadStatus::Loaded &&
              snapshot.profile.value.coins == 3456 &&
              snapshot.system.status == ds::LoadStatus::Loaded &&
              snapshot.system.value.language == "fr" &&
              snapshot.challenge.status == ds::LoadStatus::Loaded &&
              snapshot.challenge.value.battle_round == 3 &&
              snapshot.settings.status == ds::LoadStatus::Loaded &&
              snapshot.settings.value.language == "fr" &&
              snapshot.settings.value.sound_volume_master == 73 &&
              snapshot.achievements.status == ds::LoadStatus::Loaded &&
              snapshot.achievements.value.records.size() == 2 &&
              snapshot.slots.size() ==
                  static_cast<std::size_t>(dp::kMaxSaveSlots) &&
              snapshot.slots[0].state == dp::SlotState::Valid &&
              snapshot.slots[0].summary.coins == 888 &&
              snapshot.slots[15].state == dp::SlotState::Empty;
    for (int i = 1; i < dp::kMaxSaveSlots - 1; ++i) {
      if (snapshot.slots[static_cast<std::size_t>(i)].state !=
          dp::SlotState::Empty) {
        ok = false;
      }
    }
    check("load_all_snapshot_consistent", ok,
          ok ? "profile coins=3456; system/settings fr; slot0 Valid coins=888; 14 slots Empty"
             : "load_all snapshot mismatch");
  }

  // --- No stray temp/lock files. ------------------------------------------
  {
    static const char* const kStraySuffixes[] = {".tmp", ".lock"};
    const dp::PersistencePaths all_roots[] = {paths, newer_paths};
    std::size_t stray = 0;
    for (const dp::PersistencePaths& p : all_roots) {
      for (const std::string& primary : store_primaries(p)) {
        for (const char* suffix : kStraySuffixes) {
          if (ds::path_exists(primary + suffix)) ++stray;
        }
      }
    }
    check("no_temp_or_lock_files_left", stray == 0,
          "stray=" + std::to_string(stray));
  }

  // --- Artifact digests (size + SHA-256) printed for console/CI logs. -----
  {
    const auto record_artifact = [&](const std::string& path) {
      std::string bytes;
      if (!read_exact(path, bytes)) return false;
      ArtifactDigest digest;
      const std::string prefix = paths.root + "/";
      digest.relative_path = path;
      if (digest.relative_path.compare(0, prefix.size(), prefix) == 0) {
        digest.relative_path = digest.relative_path.substr(prefix.size());
      }
      digest.bytes = static_cast<std::uint64_t>(bytes.size());
      digest.sha256_hex = ds::sha256_hex(bytes);
      out->artifacts.push_back(digest);
      sink.info("save: artifact " + digest.relative_path + " bytes=" +
                std::to_string(digest.bytes) + " sha256=" +
                digest.sha256_hex);
      return starts_with_dgrs(bytes);
    };
    bool required_ok = true;
    required_ok = record_artifact(paths.profile_path()) && required_ok;
    required_ok = record_artifact(paths.challenge_path()) && required_ok;
    required_ok = record_artifact(paths.system_path()) && required_ok;
    if (ds::path_exists(paths.system_path() + ".bak")) {
      required_ok = record_artifact(paths.system_path() + ".bak") && required_ok;
    }
    required_ok = record_artifact(paths.settings_path()) && required_ok;
    required_ok = record_artifact(paths.achievements_path()) && required_ok;
    required_ok = record_artifact(paths.slot_path(0)) && required_ok;
    required_ok = record_artifact(newer_paths.system_path()) && required_ok;
    required_ok = record_artifact(newer_paths.slot_path(7)) && required_ok;
    bool digests_ok = out->artifacts.size() >= 8;
    for (const ArtifactDigest& d : out->artifacts) {
      if (d.bytes == 0 || d.sha256_hex.size() != 64) digests_ok = false;
    }
    check("smoke_artifacts_listed_with_sha256",
          required_ok && digests_ok,
          "artifacts=" + std::to_string(out->artifacts.size()) +
              " all_dgrs_magic=" + (required_ok ? "1" : "0"));
  }

  out->ok = (sink.failures_in("save") == failures_before);
  return out->ok;
}

// ---------------------------------------------------------------------------
// CLI
// ---------------------------------------------------------------------------

std::string smoke_usage(const char* argv0) {
  const char* prog = (argv0 && *argv0) ? argv0 : "dg_ps4_input_save_smoke";
  return std::string("usage: ") + prog +
         " [--save-root <dir>] [--input-seconds <0..600>] [--require-live]\n"
         "  p65 PS4 input/save smoke: DS4 mapping self-test + live OpenOrbis\n"
         "  scePad/sceUserService probe + save-root PersistenceService smoke.\n"
         "  --save-root <dir>    base save root (default: platform-resolved root via\n"
         "                       dg::persistence; smoke writes under <base>/p65-smoke)\n"
         "  --input-seconds <n>  live pad probe window at 60 Hz (default 10; 0 disables)\n"
         "  --require-live       fail when no fresh hardware pad sample is observed\n"
         "                       (default: report PENDING and continue)\n"
         "  -h, --help           show this help\n";
}

bool parse_smoke_cli(int argc, char** argv, SmokeCliOptions& options,
                     std::string& error) {
  options = SmokeCliOptions{};
  error.clear();
  const auto parse_seconds = [&error](const std::string& value,
                                      int& target) -> bool {
    char* end = nullptr;
    const long parsed = std::strtol(value.c_str(), &end, 10);
    if (end == value.c_str() || *end != '\0' || parsed < 0 || parsed > 600) {
      error = "invalid --input-seconds value '" + value +
              "' (expected integer 0..600)";
      return false;
    }
    target = static_cast<int>(parsed);
    return true;
  };
  for (int i = 1; i < argc; ++i) {
    const std::string arg = (argv[i] && *argv[i]) ? argv[i] : "";
    if (arg == "--help" || arg == "-h") {
      options.help = true;
      continue;
    }
    if (arg == "--require-live") {
      options.require_live = true;
      continue;
    }
    if (arg == "--save-root" || arg == "--input-seconds") {
      if (i + 1 >= argc || !argv[i + 1]) {
        error = "missing value for " + arg;
        return false;
      }
      const std::string value = argv[++i];
      if (arg == "--save-root") {
        if (value.empty()) {
          error = "--save-root must not be empty";
          return false;
        }
        options.save_root = value;
      } else if (!parse_seconds(value, options.input_seconds)) {
        return false;
      }
      continue;
    }
    const std::string save_prefix = "--save-root=";
    if (arg.rfind(save_prefix, 0) == 0) {
      const std::string value = arg.substr(save_prefix.size());
      if (value.empty()) {
        error = "--save-root must not be empty";
        return false;
      }
      options.save_root = value;
      continue;
    }
    const std::string seconds_prefix = "--input-seconds=";
    if (arg.rfind(seconds_prefix, 0) == 0) {
      if (!parse_seconds(arg.substr(seconds_prefix.size()),
                         options.input_seconds)) {
        return false;
      }
      continue;
    }
    error = "unknown argument: " + arg;
    return false;
  }
  return true;
}

int run_smoke_cli(int argc, char** argv, std::FILE* out) {
  SmokeCliOptions options;
  std::string parse_error;
  if (!parse_smoke_cli(argc, argv, options, parse_error)) {
    if (out) {
      std::fprintf(out, "p65: argument error: %s\n%s", parse_error.c_str(),
                   smoke_usage(argv[0] ? argv[0] : "").c_str());
      std::fflush(out);
    }
    return 1;
  }
  SmokeSink sink(out);
  if (options.help) {
    if (out) {
      std::fputs(smoke_usage(argv[0] ? argv[0] : "").c_str(), out);
      std::fflush(out);
    }
    return 0;
  }

  sink.info("DG-PS4-INPUT-SAVE-SMOKE-v1 (task p65)");
  sink.info("phase 1: DS4 mapping self-test (ps4_pad_sample_to_gamepad -> "
            "InputManager, both action sets)");
  run_ds4_mapping_self_test(sink);

  LiveInputSummary live_summary;
  live_summary.result = "disabled";
  if (options.input_seconds > 0) {
    sink.info("phase 2: live OpenOrbis scePad/sceUserService probe (" +
              std::to_string(options.input_seconds) + "s @ 60 Hz)");
    dgi::Ps4RuntimeInput live_input;
    LiveInputOptions live_options;
    live_options.max_frames = options.input_seconds * 60;
    live_options.frame_delay_ms = 16;
    live_options.require_fresh = options.require_live;
    run_live_input_probe(live_input, live_options, sink, &live_summary);
  } else {
    sink.info("phase 2: live pad probe disabled (--input-seconds 0)");
  }
  sink.info("phase 2 summary: result=" + live_summary.result +
            " polls=" + std::to_string(live_summary.polls) +
            " fresh_frames=" + std::to_string(live_summary.fresh_frames) +
            " transitions=" +
            std::to_string(live_summary.action_transitions));

  sink.info("phase 3: save-root persistence smoke (PersistenceService over "
            "real files)");
  dp::PersistencePathOptions path_options;
  path_options.app_name = "DrunkenGoddessReflux";
  const dp::PersistencePaths platform_paths =
      dp::resolve_persistence_paths(path_options);
  sink.info("save: platform_resolved_root=" + platform_paths.root +
            " cache_root=" + platform_paths.cache_root);
  sink.info("save: production_paths profile=" + platform_paths.profile_path() +
            " settings=" + platform_paths.settings_path() +
            " slot0=" + platform_paths.slot_path(0));
  std::string base_root = platform_paths.root;
  if (!options.save_root.empty()) {
    base_root = dg::platform::normalizePath(options.save_root);
  }
  sink.info("save: base_root=" + base_root +
            (options.save_root.empty() ? " (platform default)"
                                       : " (from --save-root)"));
  const bool base_ok = !is_filesystem_root(base_root);
  sink.check("save", "base_save_root_available", base_ok,
             base_ok ? base_root
                     : "refusing filesystem root or empty save root '" + base_root +
                           "'");
  PersistenceSmokeSummary save_summary;
  if (base_ok) {
    const std::string smoke_root =
        dg::platform::pathJoin(base_root, "p65-smoke");
    sink.info("save: smoke_root=" + smoke_root);
    run_persistence_smoke(smoke_root, sink, &save_summary);
  }

  const bool passed = sink.ok();
  sink.info(std::string("RESULT ") + (passed ? "PASS" : "FAIL") +
            " checks=" + std::to_string(sink.checks()) +
            " failures=" + std::to_string(sink.failures()) +
            " input_failures=" + std::to_string(sink.failures_in("input")) +
            " save_failures=" + std::to_string(sink.failures_in("save")));
  if (passed) return 0;
  if (sink.failures_in("input") > 0) return 2;
  return 3;
}

}  // namespace ps4smoke
}  // namespace dg
