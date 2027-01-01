// Validates the VDF-derived generated manifest tables and action mappings.
#include <cstring>
#include <set>
#include <string>

#include "input/actions.hpp"
#include "input/input.hpp"
#include "test_framework.hpp"

using namespace dg::input;

namespace {

bool is_hex_sha256(const char* value) {
  if (value == nullptr || std::strlen(value) != 64) {
    return false;
  }
  for (std::size_t i = 0; i < 64; ++i) {
    const char c = value[i];
    const bool digit = c >= '0' && c <= '9';
    const bool lower = c >= 'a' && c <= 'f';
    if (!digit && !lower) {
      return false;
    }
  }
  return true;
}

}  // namespace

TEST(Manifest, ActionSetsMatchVdfManifest) {
  CHECK_EQ(generated::kActionSetCount, 2u);
  CHECK_STREQ(generated::kActionSets[0].name, "GameControls");
  CHECK_STREQ(generated::kActionSets[1].name, "SearchControls");
  CHECK_STREQ(generated::kActionSets[0].title_key, "#Set_Game");
  CHECK_STREQ(generated::kActionSets[1].title_key, "#Set_Search");
  CHECK_STREQ(generated::kActionSets[0].title_english, "Game");
  CHECK_STREQ(generated::kActionSets[1].title_english, "Exploration");
  CHECK_STREQ(generated::kActionSets[0].title_japanese, "\xe3\x82\xb2\xe3\x83\xbc\xe3\x83\xa0");
  CHECK_STREQ(generated::kActionSets[1].title_japanese, "\xe6\x8e\xa2\xe7\xb4\xa2");
  CHECK(!generated::kActionSets[0].legacy_set);
  CHECK(!generated::kActionSets[1].legacy_set);

  CHECK_STREQ(action_set_name(ActionSetId::GameControls), "GameControls");
  CHECK_STREQ(action_set_name(ActionSetId::SearchControls), "SearchControls");
  CHECK(action_set_from_name("GameControls") == ActionSetId::GameControls);
  CHECK(action_set_from_name("SearchControls") == ActionSetId::SearchControls);
  CHECK(!action_set_from_name("UnknownSet").has_value());
  CHECK(!action_set_from_name("").has_value());
}

TEST(Manifest, VdfActionsCountsKindsAndLocalization) {
  CHECK_EQ(generated::kVdfActionCount, 21u);
  CHECK_EQ(kVdfActionCount, 21u);
  CHECK_EQ(generated::kVdfActionCount, static_cast<std::size_t>(VdfAction::Count));

  std::size_t game_count = 0;
  std::size_t search_count = 0;
  std::size_t game_analog = 0;
  std::size_t search_analog = 0;
  for (std::size_t i = 0; i < generated::kVdfActionCount; ++i) {
    const auto& info = generated::kVdfActions[i];
    CHECK(info.name != nullptr && info.name[0] != '\0');
    CHECK(info.title_key != nullptr && info.title_key[0] == '#');
    CHECK(info.title_english != nullptr && info.title_english[0] != '\0');
    CHECK(info.title_japanese != nullptr && info.title_japanese[0] != '\0');
    const bool analog = info.kind == generated::ActionKind::StickPadGyro;
    if (std::strcmp(info.set_name, "GameControls") == 0) {
      ++game_count;
      if (analog) ++game_analog;
    } else if (std::strcmp(info.set_name, "SearchControls") == 0) {
      ++search_count;
      if (analog) ++search_analog;
    } else {
      CHECK(false);
    }
  }
  CHECK_EQ(game_count, 10u);
  CHECK_EQ(search_count, 11u);
  CHECK_EQ(game_analog, 1u);
  CHECK_EQ(search_analog, 2u);

  // Cross-check enum order against generated manifest and name lookups.
  for (std::size_t i = 0; i < kVdfActionCount; ++i) {
    const VdfAction action = static_cast<VdfAction>(i);
    const auto& info = vdf_action_info(action);
    CHECK_EQ(info.name, generated::kVdfActions[i].name);
    const auto parsed_set = action_set_from_name(info.set_name);
    CHECK(parsed_set.has_value());
    if (parsed_set.has_value()) {
      const auto found = vdf_action_from_name(*parsed_set, info.name);
      CHECK(found.has_value());
      if (found.has_value()) {
        CHECK_EQ(static_cast<std::size_t>(*found), i);
      }
      CHECK(vdf_action_belongs_to_set(action, *parsed_set));
      CHECK(!vdf_action_belongs_to_set(
          action, *parsed_set == ActionSetId::GameControls ? ActionSetId::SearchControls
                                                           : ActionSetId::GameControls));
    }
    CHECK_EQ(vdf_action_is_analog(action), info.kind == generated::ActionKind::StickPadGyro);
  }

  // Names must be unique within each set.
  for (ActionSetId set : kAllActionSets) {
    std::set<std::string> names;
    for (std::size_t i = 0; i < generated::kVdfActionCount; ++i) {
      const auto& info = generated::kVdfActions[i];
      if (std::strcmp(info.set_name, action_set_name(set)) == 0) {
        CHECK(names.insert(info.name).second);
      }
    }
  }
  CHECK(!vdf_action_from_name(ActionSetId::GameControls, "Search_Interact").has_value());
  CHECK(!vdf_action_from_name(ActionSetId::SearchControls, "Interact").has_value());
  CHECK(!vdf_action_from_name(ActionSetId::GameControls, "Move").has_value());
  CHECK(!vdf_action_from_index(kVdfActionCount).has_value());
}

TEST(Manifest, LocalizationStringsFromVdf) {
  bool found_interact = false;
  bool found_back = false;
  bool found_tab_left = false;
  bool found_tab_right = false;
  bool found_move = false;
  for (std::size_t i = 0; i < generated::kLocalizationCount; ++i) {
    const auto& entry = generated::kLocalization[i];
    if (std::strcmp(entry.key, "Action_Interact") == 0) {
      found_interact = true;
      CHECK_STREQ(entry.english, "Interact / Confirm");
    }
    if (std::strcmp(entry.key, "Action_Back") == 0) {
      found_back = true;
      CHECK_STREQ(entry.english, "Back");
    }
    if (std::strcmp(entry.key, "Action_TabLeft") == 0) {
      found_tab_left = true;
      CHECK_STREQ(entry.english, "Previous Tab");
    }
    if (std::strcmp(entry.key, "Action_TabRight") == 0) {
      found_tab_right = true;
      CHECK_STREQ(entry.english, "Next Tab");
    }
    if (std::strcmp(entry.key, "Action_Move") == 0) {
      found_move = true;
      CHECK_STREQ(entry.english, "Move");
    }
  }
  CHECK(found_interact);
  CHECK(found_back);
  CHECK(found_tab_left);
  CHECK(found_tab_right);
  CHECK(found_move);
}

TEST(Manifest, LogicalActionMappingsAreBijectivePerSet) {
  CHECK_EQ(kLogicalActionCount, 11u);
  std::set<std::string> logical_names;
  for (LogicalAction action : kAllLogicalActions) {
    const char* name = logical_action_name(action);
    CHECK(name != nullptr && name[0] != '\0');
    CHECK(logical_names.insert(name).second);
    const auto parsed = logical_action_from_name(name);
    CHECK(parsed.has_value());
    if (parsed.has_value()) {
      CHECK_EQ(static_cast<int>(*parsed), static_cast<int>(action));
    }
    const bool analog = logical_action_is_analog(action);
    CHECK_EQ(analog, action == LogicalAction::CameraStick ||
                         action == LogicalAction::MoveStick);
  }
  CHECK(!logical_action_from_name("NotAnAction").has_value());

  // GameControls: 10 actions incl. CameraStick, no MoveStick.
  std::size_t game_mapped = 0;
  for (LogicalAction action : kAllLogicalActions) {
    const auto vdf = vdf_action_for(ActionSetId::GameControls, action);
    if (action == LogicalAction::MoveStick) {
      CHECK(!vdf.has_value());
      continue;
    }
    CHECK(vdf.has_value());
    if (vdf.has_value()) {
      ++game_mapped;
      CHECK(vdf_action_belongs_to_set(*vdf, ActionSetId::GameControls));
      const auto back = logical_action_for(ActionSetId::GameControls, *vdf);
      CHECK(back.has_value());
      if (back.has_value()) {
        CHECK_EQ(static_cast<int>(*back), static_cast<int>(action));
      }
    }
  }
  CHECK_EQ(game_mapped, 10u);

  // SearchControls: all 11 logical actions map.
  std::size_t search_mapped = 0;
  for (LogicalAction action : kAllLogicalActions) {
    const auto vdf = vdf_action_for(ActionSetId::SearchControls, action);
    CHECK(vdf.has_value());
    if (vdf.has_value()) {
      ++search_mapped;
      CHECK(vdf_action_belongs_to_set(*vdf, ActionSetId::SearchControls));
      const auto back = logical_action_for(ActionSetId::SearchControls, *vdf);
      CHECK(back.has_value());
      if (back.has_value()) {
        CHECK_EQ(static_cast<int>(*back), static_cast<int>(action));
      }
    }
  }
  CHECK_EQ(search_mapped, 11u);

  // Every VDF action is reachable from exactly one logical action in its set.
  for (std::size_t i = 0; i < kVdfActionCount; ++i) {
    const VdfAction action = static_cast<VdfAction>(i);
    const auto set = action_set_from_name(vdf_action_info(action).set_name);
    CHECK(set.has_value());
    if (set.has_value()) {
      const auto logical = logical_action_for(*set, action);
      CHECK(logical.has_value());
      if (logical.has_value()) {
        const auto back = vdf_action_for(*set, *logical);
        CHECK(back.has_value());
        if (back.has_value()) {
          CHECK_EQ(static_cast<int>(*back), static_cast<int>(action));
        }
      }
    }
  }
  // Cross-set requests are rejected.
  CHECK(!logical_action_for(ActionSetId::GameControls, VdfAction::SearchMove).has_value());
  CHECK(!logical_action_for(ActionSetId::SearchControls, VdfAction::GameCamera).has_value());
}

TEST(Manifest, CanonicalPadBindingsMatchVdf) {
  CHECK_EQ(generated::kPadBindingCount, 25u);
  std::size_t game_bindings = 0;
  std::size_t search_bindings = 0;
  for (std::size_t i = 0; i < generated::kPadBindingCount; ++i) {
    const auto& binding = generated::kPadBindings[i];
    const auto preset_set = action_set_from_name(binding.preset);
    CHECK(preset_set.has_value());
    const auto action_set = action_set_from_name(binding.set_name);
    CHECK(action_set.has_value());
    if (!preset_set.has_value() || !action_set.has_value()) {
      continue;
    }
    CHECK_EQ(static_cast<int>(*preset_set), static_cast<int>(*action_set));
    const auto action = vdf_action_from_name(*action_set, binding.action_name);
    CHECK(action.has_value());
    if (action.has_value()) {
      const bool analog_action = vdf_action_is_analog(*action);
      if (binding.kind == generated::BindingKind::StickAnalog) {
        CHECK(analog_action);
        CHECK(binding.direction == generated::BindingDirection::None);
        CHECK(binding.source == generated::BindingSource::LeftStick ||
              binding.source == generated::BindingSource::RightStick);
      } else if (binding.kind == generated::BindingKind::StickDigital) {
        CHECK(!analog_action);
        CHECK(binding.source == generated::BindingSource::LeftStick);
        CHECK(binding.direction != generated::BindingDirection::None);
      } else {
        CHECK(!analog_action);
        CHECK(binding.direction == generated::BindingDirection::None);
        CHECK(binding.source != generated::BindingSource::LeftStick &&
              binding.source != generated::BindingSource::RightStick);
      }
    }
    if (*preset_set == ActionSetId::GameControls) {
      ++game_bindings;
    } else {
      ++search_bindings;
    }
  }
  CHECK_EQ(game_bindings, 14u);
  CHECK_EQ(search_bindings, 11u);
}

TEST(Manifest, ControllerFilesAndProvenance) {
  CHECK_EQ(generated::kControllerFileCount, 9u);
  CHECK_EQ(generated::kControllerCount, 9u);
  CHECK_STREQ(generated::kSchema, "dg-steaminput-manifest-v1");
  CHECK_STREQ(generated::kManifestFile, "game_actions_4150720.vdf");
  CHECK_STREQ(generated::kManifestSha256,
              "008b6a2eb3fdcb00e7524b8034a604c5dd355b1ea40fbb19983433328a1e55b4");
  CHECK_EQ(generated::kManifestBytes, 2961u);
  CHECK(is_hex_sha256(generated::kManifestSha256));

  bool found_ps4 = false;
  bool found_xbox = false;
  std::set<std::string> files;
  for (std::size_t i = 0; i < generated::kControllerFileCount; ++i) {
    const auto& info = generated::kControllerFiles[i];
    CHECK(files.insert(info.file).second);
    CHECK(is_hex_sha256(info.sha256));
    CHECK(info.bytes > 0u);
    CHECK_STREQ(info.version, "3");
    CHECK_STREQ(info.revision, "3");
    if (std::strcmp(info.file, "ps4_controller.vdf") == 0) {
      found_ps4 = true;
      CHECK_STREQ(info.controller_type, "controller_ps4");
      CHECK_STREQ(info.title, "DUALSHOCK 4");
      CHECK_EQ(info.bytes, 7989u);
    }
    if (std::strcmp(info.file, "xbox_controller.vdf") == 0) {
      found_xbox = true;
      CHECK_STREQ(info.controller_type, "controller_xboxone");
      CHECK_STREQ(info.title, "Xbox");
    }
  }
  CHECK(found_ps4);
  CHECK(found_xbox);
}
