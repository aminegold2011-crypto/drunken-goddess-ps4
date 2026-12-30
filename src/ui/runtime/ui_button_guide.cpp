#include "ui/runtime/ui_button_guide.h"

namespace dg::ui {
namespace {

// UTF-8 encodings of the default Glyphs TMap values in 0x144e4acd0.
// Written as hex escapes so the source is independent of compiler codepage.
constexpr const char* kDefaultGlyphs[kButtonGuideActionCount][kButtonGuideFamilyCount] = {
    // Action 0: Menu. Keyboard U+242F, Xbox U+21FB, PlayStation U+21E8, Switch U+21FE.
    {"\xE2\x90\xAF", "\xE2\x87\xBB", "\xE2\x87\xA8", "\xE2\x87\xBE"},
    // Action 1: Confirm. Keyboard U+242E, Xbox U+21D3, PlayStation U+21E3, Switch U+21D2.
    {"\xE2\x90\xAE", "\xE2\x87\x93", "\xE2\x87\xA3", "\xE2\x87\x92"},
    // Action 2: Select. Keyboard U+2424; all gamepad families U+21CE.
    {"\xE2\x90\xA4", "\xE2\x87\x8E", "\xE2\x87\x8E", "\xE2\x87\x8E"},
    // Action 3: Interact. Keyboard U+FF25, Xbox U+21D3, PlayStation U+21E3, Switch U+21D2.
    {"\xEF\xBC\xA5", "\xE2\x87\x93", "\xE2\x87\xA3", "\xE2\x87\x92"},
    // Action 4: Move. Keyboard fullwidth WASD (U+FF37 U+FF21 U+FF33 U+FF24);
    // Xbox / PlayStation / Switch U+21F1.
    {"\xEF\xBC\xB7\xEF\xBC\xA1\xEF\xBC\xB3\xEF\xBC\xA4", "\xE2\x87\xB1", "\xE2\x87\xB1",
     "\xE2\x87\xB1"},
    // Action 5: Back. Empty in every family in the shipped CDO.
    {"", "", "", ""},
};

std::string_view enum_tail(std::string_view text, std::string_view enum_name)
{
    const std::size_t sep = text.rfind("::");
    if (sep == std::string_view::npos) {
        return text;
    }
    const std::string_view prefix = text.substr(0, sep);
    const std::string_view bare = enum_name.substr(1);  // drop leading 'E'
    if (prefix != enum_name && prefix != bare) {
        return {};
    }
    return text.substr(sep + 2);
}

}  // namespace

ButtonGuideGlyphTable ButtonGuideGlyphTable::defaults()
{
    ButtonGuideGlyphTable table;
    for (int action = 0; action < kButtonGuideActionCount; ++action) {
        for (int family = 0; family < kButtonGuideFamilyCount; ++family) {
            table.glyphs[static_cast<std::size_t>(action)][static_cast<std::size_t>(family)] =
                kDefaultGlyphs[action][family];
        }
    }
    return table;
}

std::string ButtonGuideGlyphTable::lookup(int action, int family) const
{
    if (action < 0 || action >= kButtonGuideActionCount) {
        return {};
    }
    // Native 0x144e4b7c0 maps 0/1/2/3 to +0/+0x10/+0x20/+0x30 and any other
    // value to +0 (Keyboard), then falls back to +0 when the selected FString
    // is empty (Num <= 1, which includes null/empty strings).
    const int selected =
        (family >= 0 && family < kButtonGuideFamilyCount) ? family : 0;
    const auto& row = glyphs[static_cast<std::size_t>(action)];
    const std::string& value = row[static_cast<std::size_t>(selected)];
    if (value.empty()) {
        return row[0];
    }
    return value;
}

const ButtonGuideGlyphTable& default_button_guide_table()
{
    static const ButtonGuideGlyphTable table = ButtonGuideGlyphTable::defaults();
    return table;
}

std::string resolve_button_guide_glyph(ButtonGuideAction action,
                                       ButtonGuideDeviceFamily family)
{
    return default_button_guide_table().lookup(static_cast<int>(action),
                                               static_cast<int>(family));
}

bool parse_button_guide_action(std::string_view text, ButtonGuideAction* out)
{
    const std::string_view tail = enum_tail(text, "EBCS_ButtonGuideAction");
    if (tail.empty()) {
        return false;
    }
    if (tail == "Menu") {
        if (out) *out = ButtonGuideAction::Menu;
        return true;
    }
    if (tail == "Confirm") {
        if (out) *out = ButtonGuideAction::Confirm;
        return true;
    }
    if (tail == "Select") {
        if (out) *out = ButtonGuideAction::Select;
        return true;
    }
    if (tail == "Interact") {
        if (out) *out = ButtonGuideAction::Interact;
        return true;
    }
    if (tail == "Move") {
        if (out) *out = ButtonGuideAction::Move;
        return true;
    }
    if (tail == "Back") {
        if (out) *out = ButtonGuideAction::Back;
        return true;
    }
    return false;
}

bool parse_button_guide_device_family(std::string_view text,
                                      ButtonGuideDeviceFamily* out)
{
    const std::string_view tail = enum_tail(text, "EBCS_ButtonGuideDeviceFamily");
    if (tail.empty()) {
        return false;
    }
    if (tail == "Keyboard") {
        if (out) *out = ButtonGuideDeviceFamily::Keyboard;
        return true;
    }
    if (tail == "Xbox") {
        if (out) *out = ButtonGuideDeviceFamily::Xbox;
        return true;
    }
    if (tail == "PlayStation") {
        if (out) *out = ButtonGuideDeviceFamily::PlayStation;
        return true;
    }
    if (tail == "Switch") {
        if (out) *out = ButtonGuideDeviceFamily::Switch;
        return true;
    }
    return false;
}

const char* button_guide_action_name(ButtonGuideAction action)
{
    switch (action) {
    case ButtonGuideAction::Menu: return "Menu";
    case ButtonGuideAction::Confirm: return "Confirm";
    case ButtonGuideAction::Select: return "Select";
    case ButtonGuideAction::Interact: return "Interact";
    case ButtonGuideAction::Move: return "Move";
    case ButtonGuideAction::Back: return "Back";
    }
    return "Unknown";
}

const char* button_guide_device_family_name(ButtonGuideDeviceFamily family)
{
    switch (family) {
    case ButtonGuideDeviceFamily::Keyboard: return "Keyboard";
    case ButtonGuideDeviceFamily::Xbox: return "Xbox";
    case ButtonGuideDeviceFamily::PlayStation: return "PlayStation";
    case ButtonGuideDeviceFamily::Switch: return "Switch";
    }
    return "Unknown";
}

bool is_button_guide_glyph_class(std::string_view class_name)
{
    return class_name == "BCS_ButtonGuideGlyph";
}

}  // namespace dg::ui
