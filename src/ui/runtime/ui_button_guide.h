// Recovered BCS_ButtonGuideGlyph / BCS_ButtonGuideLibrary behavior (task p18).
//
// Source of truth: PUKEY_GODDESS_SHOT_TRICK-Win64-Shipping.exe (sha256
// 9c657b7870bdf0cb08d55b69c1507cf6adcf12938b225bd1109d7616cc5aa082).
//
// The default Glyphs TMap is constructed by the
// BCS_DeveloperSettings_ButtonGuide CDO constructor at 0x144e4acd0; lookup
// semantics come from 0x144e4b7c0 / 0x144e4b750. BCS_ButtonGuideGlyph's
// RefreshGlyph (0x144e4a0f0) assigns the resulting PromptFont string through
// the TextBlock SetText vtable slot and collapses the widget when the text is
// empty (all default Back entries are empty).
#pragma once

#include <array>
#include <string>
#include <string_view>

namespace dg::ui {

enum class ButtonGuideAction {
    Menu = 0,
    Confirm = 1,
    Select = 2,
    Interact = 3,
    Move = 4,
    Back = 5,
};

enum class ButtonGuideDeviceFamily {
    Keyboard = 0,
    Xbox = 1,
    PlayStation = 2,
    Switch = 3,
};

inline constexpr int kButtonGuideActionCount = 6;
inline constexpr int kButtonGuideFamilyCount = 4;

// One row per EBCS_ButtonGuideAction, one column per
// EBCS_ButtonGuideDeviceFamily, holding the UTF-8 FString value stored in
// BCS_DeveloperSettings_ButtonGuide::Glyphs.
struct ButtonGuideGlyphTable {
    std::array<std::array<std::string, kButtonGuideFamilyCount>, kButtonGuideActionCount>
        glyphs{};

    // Default CDO contents recovered from 0x144e4acd0.
    static ButtonGuideGlyphTable defaults();

    // Recovered BCS_ButtonGuideLibrary map lookup semantics:
    //   * action outside Menu..Back -> empty string;
    //   * family outside Keyboard..Switch -> Keyboard (column 0);
    //   * empty selected-family entry -> Keyboard fallback (column 0).
    // Back (action 5) is empty in every family and therefore resolves empty.
    std::string lookup(int action, int family) const;
};

const ButtonGuideGlyphTable& default_button_guide_table();

// Resolves a glyph using the recovered default table. The shipping Windows
// build's GetCurrentDeviceFamily (0x144e4a5e0) returns Keyboard (0) for a
// template/CDO or when no live local-player input device is available.
std::string resolve_button_guide_glyph(ButtonGuideAction action,
                                       ButtonGuideDeviceFamily family);

// Parses extracted UEnum strings such as
// "EBCS_ButtonGuideAction::Confirm" (also accepts the exe rdata spelling
// "BCS_ButtonGuideAction::Confirm" and the bare suffix "Confirm"). Only the
// matching enum prefix is accepted. Returns false for unknown values.
bool parse_button_guide_action(std::string_view text, ButtonGuideAction* out);
bool parse_button_guide_device_family(std::string_view text,
                                      ButtonGuideDeviceFamily* out);

const char* button_guide_action_name(ButtonGuideAction action);
const char* button_guide_device_family_name(ButtonGuideDeviceFamily family);

bool is_button_guide_glyph_class(std::string_view class_name);

}  // namespace dg::ui
