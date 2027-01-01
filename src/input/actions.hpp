// Logical actions and VDF-derived action metadata.
//
// The 21 VDF action identifiers and their order come from the generated tables
// extracted from the original game's Config/SteamInput/game_actions_4150720.vdf.
#pragma once

#include <array>
#include <cstddef>
#include <cstdint>
#include <optional>
#include <string_view>

#include "input/steaminput_manifest_generated.hpp"

namespace dg::input {

enum class ActionSetId : std::uint8_t {
  GameControls = 0,
  SearchControls = 1,
};

inline constexpr std::size_t kActionSetCount = 2;
inline constexpr std::array<ActionSetId, kActionSetCount> kAllActionSets = {
    ActionSetId::GameControls,
    ActionSetId::SearchControls,
};

// Every action listed in game_actions_4150720.vdf, in manifest order.
enum class VdfAction : std::uint8_t {
  // GameControls
  GameCamera = 0,
  GameUp,
  GameDown,
  GameLeft,
  GameRight,
  GameInteract,
  GameBack,
  GameMenu,
  GameTabLeft,
  GameTabRight,
  // SearchControls
  SearchMove,
  SearchCamera,
  SearchUp,
  SearchDown,
  SearchLeft,
  SearchRight,
  SearchInteract,
  SearchBack,
  SearchMenu,
  SearchTabLeft,
  SearchTabRight,
  Count
};

inline constexpr std::size_t kVdfActionCount = static_cast<std::size_t>(VdfAction::Count);
static_assert(kVdfActionCount == 21, "manifest lists 10 GameControls + 11 SearchControls actions");
static_assert(kVdfActionCount == generated::kVdfActionCount,
              "VdfAction enum must match generated manifest order");

inline constexpr std::uint32_t vdf_action_bit(VdfAction action) {
  return std::uint32_t{1} << static_cast<std::uint8_t>(action);
}

// Engine-facing neutral actions. Menu directions, confirm/cancel and tab
// actions exist in both action sets; CameraStick exists in both sets (right
// stick); MoveStick exists only in SearchControls.
enum class LogicalAction : std::uint8_t {
  Up = 0,
  Down,
  Left,
  Right,
  Confirm,
  Cancel,
  Menu,
  TabLeft,
  TabRight,
  CameraStick,
  MoveStick,
  Count
};

inline constexpr std::size_t kLogicalActionCount = static_cast<std::size_t>(LogicalAction::Count);
inline constexpr std::array<LogicalAction, kLogicalActionCount> kAllLogicalActions = {
    LogicalAction::Up,          LogicalAction::Down,      LogicalAction::Left,
    LogicalAction::Right,       LogicalAction::Confirm,   LogicalAction::Cancel,
    LogicalAction::Menu,        LogicalAction::TabLeft,   LogicalAction::TabRight,
    LogicalAction::CameraStick, LogicalAction::MoveStick,
};

inline constexpr std::size_t logical_action_index(LogicalAction action) {
  return static_cast<std::size_t>(action);
}

const char* action_set_name(ActionSetId set);
const generated::ActionSetInfo& action_set_info(ActionSetId set);
std::optional<ActionSetId> action_set_from_name(std::string_view name);

const generated::VdfActionInfo& vdf_action_info(VdfAction action);
std::optional<VdfAction> vdf_action_from_index(std::size_t index);
std::optional<VdfAction> vdf_action_from_name(ActionSetId set, std::string_view name);
bool vdf_action_is_analog(VdfAction action);
bool vdf_action_belongs_to_set(VdfAction action, ActionSetId set);

const char* logical_action_name(LogicalAction action);
std::optional<LogicalAction> logical_action_from_name(std::string_view name);
bool logical_action_is_analog(LogicalAction action);

// Map a VDF action to its neutral logical action (nullopt if the action does
// not belong to `set`).
std::optional<LogicalAction> logical_action_for(ActionSetId set, VdfAction action);

// Map a neutral logical action to the VDF action for `set` (nullopt when the
// set has no such action, e.g. MoveStick in GameControls).
std::optional<VdfAction> vdf_action_for(ActionSetId set, LogicalAction action);

}  // namespace dg::input
