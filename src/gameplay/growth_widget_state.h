// Drunken Goddess Reflux PS4 port - decoded growth-widget command state
// (fix12 P03-C; original BCS_ChobiCommand_ShowGrowthScreen /
// BCS_ChobiCommand_ShowGrowthScreenLeftOnly / BCS_ChobiCommand_ShowLevelUp).
//
// Evidence from the shipping executable
// (PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe, sha256
// 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082):
//   * BCS_ChobiCommand_ShowGrowthScreen Execute 0x144d86f30 creates a FRESH
//     WB_GameOver_C widget (CreateWidget 0x143dc77f0 through the class lookup
//     wrapper 0x144d61f60) and configures it:
//       IsLevelUpOnly (widget +0x328) = 0   (SetLevelUpOnly leaf 0x144e65f50
//                                             "mov byte [rcx+0x328], dl; ret",
//                                             call site 0x144d870f7 with edx=0)
//       RetryText override (+0x330) = decoded RetryText FText/key
//                                             (SetRetryText 0x144e65f60,
//                                              call site 0x144d87106)
//       hide byte (+0x340) = 0  (fresh widget CDO default; left untouched)
//   * BCS_ChobiCommand_ShowGrowthScreenLeftOnly inherits the base Execute and
//     overrides the fresh-widget configuration virtual slot (+0x2e8 ->
//     0x144d872c0): the new widget gets IsLevelUpOnly = 0, an empty retry
//     override and hide byte +0x340 = 1. Nothing is inherited from a
//     previously shown growth screen.
//   * BCS_ChobiCommand_ShowLevelUp Execute 0x144d890b0 creates a FRESH
//     WB_GameOver_C, sets IsLevelUpOnly = 1 (call site 0x144d89294), leaves
//     the retry override empty and hide = 0, and binds OnGrowthFinished
//     (0x144d89400) which opens WB_LevelUpOk.
//   * ResolveRetryButtonText 0x144e65ec0 (134-byte function, one call site
//     0x144d27570): cmp byte [rcx+0x340],0 -> FText::GetEmpty (0x1411ffe80);
//     else FText::IsEmpty([rcx+0x330]) (0x141205d30) -> cmovne rdi,rsi
//     (r8 default): hide (+0x340) -> empty text; non-empty override (+0x330)
//     -> override; otherwise the default FText.
//   * GA_MainGameState_GameOver creates its own fresh WB_GameOver_C with CDO
//     defaults (0 / empty / 0 / 0), so the GameOver state's IsLevelUpOnly is
//     never written by these result/ending-command widgets. In the port the
//     GameOver state keeps reading SessionPolicies.retry_text_* host seams
//     and ctx.growth_is_level_up_only; this struct models the separate
//     command-created widget instance.
#pragma once

#include <cstdint>
#include <string>
#include <string_view>

#include "gameplay/scoring_recovered.h"

namespace dg::gameplay {

// Default retry/OK button key used by ResolveRetryButtonText when neither the
// hide byte nor a non-empty override is present (same key build_choice_dialog
// passes for WB_GameOver.right_text_key).
inline constexpr const char* kGrowthRetryTextDefaultKey = "SYS_05BTN_TTL_000";

enum class GrowthWidgetCommand : std::uint8_t {
  None = 0,
  ShowGrowthScreen = 1,
  ShowGrowthScreenLeftOnly = 2,
  ShowLevelUp = 3,
};

constexpr const char* growth_widget_command_name(GrowthWidgetCommand command) {
  switch (command) {
    case GrowthWidgetCommand::None:
      return "None";
    case GrowthWidgetCommand::ShowGrowthScreen:
      return "ShowGrowthScreen";
    case GrowthWidgetCommand::ShowGrowthScreenLeftOnly:
      return "ShowGrowthScreenLeftOnly";
    case GrowthWidgetCommand::ShowLevelUp:
      return "ShowLevelUp";
  }
  return "None";
}

struct GrowthWidgetState {
  bool valid = false;  // at least one growth command applied
  GrowthWidgetCommand last_command = GrowthWidgetCommand::None;
  const char* command_name = "None";  // stable decoded widget label
  bool is_level_up_only = false;      // WB_GameOver_C +0x328
  std::string retry_override_key;     // WB_GameOver_C +0x330 FText key
  bool retry_hidden = false;          // WB_GameOver_C +0x340
  int show_growth_screen_commands = 0;
  int show_growth_screen_left_only_commands = 0;
  int show_level_up_commands = 0;

  // Every command creates a fresh WB_GameOver_C (CreateWidget 0x143dc77f0),
  // so each apply_* resets every widget field from scratch.
  void apply_show_growth_screen(std::string_view retry_text_key) {
    valid = true;
    last_command = GrowthWidgetCommand::ShowGrowthScreen;
    command_name = growth_widget_command_name(last_command);
    is_level_up_only = false;
    retry_override_key.assign(retry_text_key.data(), retry_text_key.size());
    retry_hidden = false;
    ++show_growth_screen_commands;
  }

  void apply_show_growth_screen_left_only() {
    valid = true;
    last_command = GrowthWidgetCommand::ShowGrowthScreenLeftOnly;
    command_name = growth_widget_command_name(last_command);
    is_level_up_only = false;
    retry_override_key.clear();
    retry_hidden = true;
    ++show_growth_screen_left_only_commands;
  }

  void apply_show_level_up() {
    valid = true;
    last_command = GrowthWidgetCommand::ShowLevelUp;
    command_name = growth_widget_command_name(last_command);
    is_level_up_only = true;
    retry_override_key.clear();
    retry_hidden = false;
    ++show_level_up_commands;
  }

  int total_commands() const {
    return show_growth_screen_commands +
           show_growth_screen_left_only_commands + show_level_up_commands;
  }

  // ResolveRetryButtonText 0x144e65ec0 precedence: hidden (+0x340) -> "";
  // non-empty override (+0x330) -> override; otherwise default_text.
  // Delegates to the recovered p07 U16 resolver so the port keeps a single
  // implementation of the precedence.
  std::string resolve_retry_text_key(
      std::string_view default_key = kGrowthRetryTextDefaultKey) const {
    const std::string* override_ptr =
        retry_override_key.empty() ? nullptr : &retry_override_key;
    return scoring::recovered::resolve_retry_button_text(
        retry_hidden, override_ptr, std::string(default_key));
  }
};

}  // namespace dg::gameplay
