#include "ui/flow/ui_title_state_agent12.h"

namespace dg::ui::flow::agent12 {

namespace {

// Expanded WB_Title paths (WB_UINavButton_UseImage_C expands to
// <outer>/NavButton with the outer Button Style transferred by
// ui_extracted.cpp).
constexpr const char* kContinueOuter = "Root/VerticalBox_0/Button_Continue";
constexpr const char* kContinueInner = "Root/VerticalBox_0/Button_Continue/NavButton";
constexpr const char* kChallengeButtonOuter =
    "Root/VerticalBox_0/Overlay_Challenge/Button_Challenge";
constexpr const char* kChallengeButtonInner =
    "Root/VerticalBox_0/Overlay_Challenge/Button_Challenge/NavButton";
constexpr const char* kChallengeBadge =
    "Root/VerticalBox_0/Overlay_Challenge/ChallengeNewBadge";

bool lookup_truthy(const std::function<StateValue(const std::string&)>& lookup,
                   const char* name)
{
    if (!lookup) {
        return false;
    }
    return lookup(name).truthy();
}

void apply_visibility(ScreenRuntime& runtime, const char* path, Visibility target,
                      bool* found)
{
    const int idx = runtime.find_node(path);
    if (idx < 0) {
        return;
    }
    if (found != nullptr) {
        *found = true;
    }
    if (runtime.node_visibility(idx) != target) {
        runtime.set_visibility(path, target);
    }
}

}  // namespace

TitleStateSnapshot read_title_state(
    const std::function<StateValue(const std::string&)>& lookup)
{
    TitleStateSnapshot snapshot;
    snapshot.has_save = lookup_truthy(lookup, "has_save");
    snapshot.challenge_unlocked = lookup_truthy(lookup, "challenge_unlocked");
    snapshot.challenge_new = lookup_truthy(lookup, "challenge_new");
    return snapshot;
}

bool is_title_screen(const ScreenRuntime& runtime)
{
    if (!runtime.ready()) {
        return false;
    }
    if (runtime.model().source_asset == "WB_Title") {
        return true;
    }
    // Synthetic/aliased mounts of the same tree still carry these widgets.
    return runtime.find_node(kContinueOuter) >= 0 &&
           runtime.find_node(kChallengeBadge) >= 0;
}

TitleStateApplication apply_title_state(ScreenRuntime& runtime,
                                        const TitleStateSnapshot& state)
{
    TitleStateApplication out;
    if (!is_title_screen(runtime)) {
        return out;
    }
    out.applied = true;

    // 1. Button_Continue.SetIsEnabled(DoesSaveDataExist()). Setting it on the
    //    outer WB_UINavButton_UseImage_C node propagates to the expanded
    //    inner focusable NavButton through the runtime's ancestor-disabled
    //    rule (and the inner button carries the transferred Button Style).
    int continue_idx = runtime.find_node(kContinueOuter);
    const char* continue_path = kContinueOuter;
    if (continue_idx < 0) {
        continue_idx = runtime.find_node(kContinueInner);
        continue_path = kContinueInner;
    }
    if (continue_idx >= 0) {
        out.continue_found = true;
        out.continue_enabled = state.has_save;
        if (runtime.node_enabled(continue_idx) != state.has_save) {
            runtime.set_enabled(continue_path, state.has_save);
        }
    }

    // 2. RefreshChallengeButton() visibility map.
    const bool unlocked = state.challenge_unlocked;
    const Visibility button_vis =
        unlocked ? Visibility::SelfHitTestInvisible : Visibility::Collapsed;
    const Visibility badge_vis =
        (unlocked && state.challenge_new) ? Visibility::HitTestInvisible
                                          : Visibility::Collapsed;
    out.challenge_button_visibility = button_vis;
    out.badge_visibility = badge_vis;

    if (runtime.find_node(kChallengeButtonOuter) >= 0) {
        apply_visibility(runtime, kChallengeButtonOuter, button_vis,
                         &out.challenge_button_found);
    } else {
        apply_visibility(runtime, kChallengeButtonInner, button_vis,
                         &out.challenge_button_found);
    }
    apply_visibility(runtime, kChallengeBadge, badge_vis, &out.badge_found);

    // Button_DeleteSaveGame enabled state is not recovered: untouched.
    return out;
}

}  // namespace dg::ui::flow::agent12
