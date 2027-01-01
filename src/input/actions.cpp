#include "input/actions.hpp"

#include <cstring>

namespace dg::input {
namespace {

bool same_name(const char* a, const char* b) {
  return a != nullptr && b != nullptr && std::strcmp(a, b) == 0;
}

}  // namespace

const char* action_set_name(ActionSetId set) {
  return generated::kActionSets[static_cast<std::size_t>(set)].name;
}

const generated::ActionSetInfo& action_set_info(ActionSetId set) {
  return generated::kActionSets[static_cast<std::size_t>(set)];
}

std::optional<ActionSetId> action_set_from_name(std::string_view name) {
  for (std::size_t i = 0; i < generated::kActionSetCount; ++i) {
    if (name == generated::kActionSets[i].name) {
      return static_cast<ActionSetId>(i);
    }
  }
  return std::nullopt;
}

const generated::VdfActionInfo& vdf_action_info(VdfAction action) {
  return generated::kVdfActions[static_cast<std::size_t>(action)];
}

std::optional<VdfAction> vdf_action_from_index(std::size_t index) {
  if (index >= generated::kVdfActionCount) {
    return std::nullopt;
  }
  return static_cast<VdfAction>(index);
}

std::optional<VdfAction> vdf_action_from_name(ActionSetId set, std::string_view name) {
  const char* set_name = action_set_name(set);
  for (std::size_t i = 0; i < generated::kVdfActionCount; ++i) {
    const auto& info = generated::kVdfActions[i];
    if (same_name(info.set_name, set_name) && name == info.name) {
      return static_cast<VdfAction>(i);
    }
  }
  return std::nullopt;
}

bool vdf_action_belongs_to_set(VdfAction action, ActionSetId set) {
  return same_name(vdf_action_info(action).set_name, action_set_name(set));
}

bool vdf_action_is_analog(VdfAction action) {
  return vdf_action_info(action).kind == generated::ActionKind::StickPadGyro;
}

const char* logical_action_name(LogicalAction action) {
  switch (action) {
    case LogicalAction::Up: return "Up";
    case LogicalAction::Down: return "Down";
    case LogicalAction::Left: return "Left";
    case LogicalAction::Right: return "Right";
    case LogicalAction::Confirm: return "Confirm";
    case LogicalAction::Cancel: return "Cancel";
    case LogicalAction::Menu: return "Menu";
    case LogicalAction::TabLeft: return "TabLeft";
    case LogicalAction::TabRight: return "TabRight";
    case LogicalAction::CameraStick: return "CameraStick";
    case LogicalAction::MoveStick: return "MoveStick";
    case LogicalAction::Count: break;
  }
  return "Unknown";
}

std::optional<LogicalAction> logical_action_from_name(std::string_view name) {
  for (LogicalAction action : kAllLogicalActions) {
    if (name == logical_action_name(action)) {
      return action;
    }
  }
  return std::nullopt;
}

bool logical_action_is_analog(LogicalAction action) {
  return action == LogicalAction::CameraStick || action == LogicalAction::MoveStick;
}

std::optional<LogicalAction> logical_action_for(ActionSetId set, VdfAction action) {
  if (!vdf_action_belongs_to_set(action, set)) {
    return std::nullopt;
  }
  if (!vdf_action_is_analog(action)) {
    switch (action) {
      case VdfAction::GameUp:
      case VdfAction::SearchUp:
        return LogicalAction::Up;
      case VdfAction::GameDown:
      case VdfAction::SearchDown:
        return LogicalAction::Down;
      case VdfAction::GameLeft:
      case VdfAction::SearchLeft:
        return LogicalAction::Left;
      case VdfAction::GameRight:
      case VdfAction::SearchRight:
        return LogicalAction::Right;
      case VdfAction::GameInteract:
      case VdfAction::SearchInteract:
        return LogicalAction::Confirm;
      case VdfAction::GameBack:
      case VdfAction::SearchBack:
        return LogicalAction::Cancel;
      case VdfAction::GameMenu:
      case VdfAction::SearchMenu:
        return LogicalAction::Menu;
      case VdfAction::GameTabLeft:
      case VdfAction::SearchTabLeft:
        return LogicalAction::TabLeft;
      case VdfAction::GameTabRight:
      case VdfAction::SearchTabRight:
        return LogicalAction::TabRight;
      default:
        return std::nullopt;
    }
  }
  switch (action) {
    case VdfAction::GameCamera:
    case VdfAction::SearchCamera:
      return LogicalAction::CameraStick;
    case VdfAction::SearchMove:
      return LogicalAction::MoveStick;
    default:
      return std::nullopt;
  }
}

std::optional<VdfAction> vdf_action_for(ActionSetId set, LogicalAction logical) {
  const bool search = set == ActionSetId::SearchControls;
  switch (logical) {
    case LogicalAction::Up:
      return search ? VdfAction::SearchUp : VdfAction::GameUp;
    case LogicalAction::Down:
      return search ? VdfAction::SearchDown : VdfAction::GameDown;
    case LogicalAction::Left:
      return search ? VdfAction::SearchLeft : VdfAction::GameLeft;
    case LogicalAction::Right:
      return search ? VdfAction::SearchRight : VdfAction::GameRight;
    case LogicalAction::Confirm:
      return search ? VdfAction::SearchInteract : VdfAction::GameInteract;
    case LogicalAction::Cancel:
      return search ? VdfAction::SearchBack : VdfAction::GameBack;
    case LogicalAction::Menu:
      return search ? VdfAction::SearchMenu : VdfAction::GameMenu;
    case LogicalAction::TabLeft:
      return search ? VdfAction::SearchTabLeft : VdfAction::GameTabLeft;
    case LogicalAction::TabRight:
      return search ? VdfAction::SearchTabRight : VdfAction::GameTabRight;
    case LogicalAction::CameraStick:
      return search ? VdfAction::SearchCamera : VdfAction::GameCamera;
    case LogicalAction::MoveStick:
      return search ? std::optional<VdfAction>(VdfAction::SearchMove) : std::nullopt;
    case LogicalAction::Count:
      return std::nullopt;
  }
  return std::nullopt;
}

}  // namespace dg::input
