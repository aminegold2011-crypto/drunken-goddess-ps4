// WB_Title has_save / challenge widget-state wiring (p18 helper slice,
// agent-12).
//
// Applies the rules recovered from the original WB_Title Blueprint
// (analysis/ui/runtime/p18_agent39_title_state.json):
//   * Construct / Clear SaveData:
//       Button_Continue.SetIsEnabled(DoesSaveDataExist())   (ExecuteUbergraph L7583)
//   * RefreshChallengeButton():
//       IsChallengeUnlocked() ? Button_Challenge = SelfHitTestInvisible(4)
//                             : Button_Challenge = Collapsed(1)
//       unlocked && IsChallengeNew() ? ChallengeNewBadge = HitTestInvisible(3)
//                                    : ChallengeNewBadge = Collapsed(1)
// The Delete Save Data button's enabled state is NOT recovered and is never
// modified here.
#pragma once

#include <functional>
#include <string>

#include "ui/runtime/ui_screen_runtime.h"

namespace dg::ui::flow::agent12 {

struct TitleStateSnapshot {
    bool has_save = false;
    bool challenge_unlocked = false;
    bool challenge_new = false;
};

struct TitleStateApplication {
    bool applied = false;
    bool continue_found = false;
    bool continue_enabled = true;
    bool challenge_button_found = false;
    Visibility challenge_button_visibility = Visibility::Collapsed;
    bool badge_found = false;
    Visibility badge_visibility = Visibility::Collapsed;
};

// Reads has_save / challenge_unlocked / challenge_new from a state lookup.
// Missing or null entries are false (challenge_new is absent from the
// committed bindings initial_state, which means IsChallengeNew()==false).
TitleStateSnapshot read_title_state(
    const std::function<StateValue(const std::string&)>& lookup);

bool is_title_screen(const ScreenRuntime& runtime);

// Idempotently applies the recovered WB_Title rules to `runtime`. Returns the
// projection result; `applied` is false for non-title screens.
TitleStateApplication apply_title_state(ScreenRuntime& runtime,
                                        const TitleStateSnapshot& state);

}  // namespace dg::ui::flow::agent12
