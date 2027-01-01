// Wave-5 p18 helper (agent-8): data-driven runtime content/state composition
// for the real extracted WB_Setting and WB_LanguageSelect screens.
//
// Source of truth (Windows shipping exe, extracted layouts and localization):
//   * BCS_ViewModel_Setting::GetOptionTexts       0x144e96200
//   * BCS_ViewModel_Setting::GetSelectedIndex     0x144e96bf0
//   * BCS_ViewModel_Setting::GetValueText         0x144e96f30
//   * range helper                                0x144e96ce0
//   * BCS_ViewModel_Setting::GetScreenResolutionOptions 0x144e96a70
//   * BCS_ViewModel_Setting::GetWindowModeOptions 0x144e970e0
//   * BCS_ViewModel_Setting::GetFramerateOptions  0x144e960a0
//   * BCS_ViewModel_Setting::GetTextSpeedOptions  0x144e96e20
//   * analysis/ui/layouts/widgets/Bacchus/Art/UI/Setting/WB_Setting*.json
//   * analysis/ui/layouts/widgets/Bacchus/Art/UI/Boot/WB_LanguageSelect.json
//   * data/localization/localization.json (SYS_05BTN_SET / SYS_05BTN_LNG)
//   * analysis/gameplay/save_schema.json (supported_languages, keyboard layouts)
//
// This module only writes real extracted widget nodes (labels, value texts,
// UINavSwitcher page, tab selected images, appended WB_Setting_ChoiceButtonLang
// children). It never invents placeholder assets, fonts or textures.
//
// Runtime-dependent data (display resolution pair lists, quality level count,
// keyboard layout list, search FOV / move speed ranges) is carried in
// SettingsContentState. Defaults are documented per field; values the native
// subsystem fills at runtime are caller-supplied.
#pragma once

#include <array>
#include <string>
#include <vector>

#include "ui/runtime/ui_catalog.h"
#include "ui/runtime/ui_screen_runtime.h"

namespace dg::ui::flow {

inline constexpr const char* kSettingScreenAsset = "WB_Setting";
inline constexpr const char* kLanguageSelectScreenAsset = "WB_LanguageSelect";
inline constexpr const char* kLanguageChoiceAsset = "WB_Setting_ChoiceButtonLang";

inline constexpr int kSettingItemCount = 16;  // EBCS_SettingItem 0..15
inline constexpr int kSettingsRowCount = 15;  // items with a row in WB_Setting (item 9 has none)
inline constexpr int kSettingsTabCount = 3;   // Basic / Sound / Language
inline constexpr int kSupportedLanguageCount = 15;

inline constexpr const char* kSettingsSwitcherPath =
    "Root/PanelOverlay/Content/UINavSwitcher";
inline constexpr const char* kSettingsDescriptionPath =
    "Root/PanelOverlay/Content/HeaderOverlay/DescriptionText";
inline constexpr const char* kSettingsHeadingPath =
    "Root/PanelOverlay/WB_Common_Frame/HeadingRoot/HeadingTextBlock";
inline constexpr const char* kSettingsDecidePath =
    "Root/PanelOverlay/Content/FooterOverlay/DecideButton/NavButton/NavText";
inline constexpr const char* kSettingsBackPath =
    "Root/PanelOverlay/Content/FooterOverlay/BackButton/NavButton/NavText";
inline constexpr const char* kSettingsLanguagePanelPath =
    "Root/PanelOverlay/Content/UINavSwitcher/PageLanguage/SizeBox_0/LanguageButtonPanel";
inline constexpr const char* kLanguageSelectButtonBoxPath =
    "Root/Content/LanguageSizeBox/LanguageButtonBox";
inline constexpr const char* kLanguageSelectDecidePath =
    "Root/Content/DecideButton/NavButton/NavText";

// EBCS_SettingItem order as recovered from BCS_ViewModel_Setting::GetSelectedIndex
// (0x144e96bf0) and GetValueText (0x144e96f30).
enum SettingItem : int {
    kSettingQuality = 0,
    kSettingWindowMode = 1,
    kSettingResolution = 2,
    kSettingFrameRate = 3,
    kSettingTextSpeed = 4,
    kSettingVolumeMaster = 5,
    kSettingVolumeBGM = 6,
    kSettingVolumeSE = 7,
    kSettingVolumeVoice = 8,
    kSettingLanguage = 9,
    kSettingLookSensitivity = 10,
    kSettingLookInvert = 11,
    kSettingKeyboardLayout = 12,
    kSettingSpecialScreenEffect = 13,
    kSettingSearchFieldOfView = 14,
    kSettingSearchMoveSpeed = 15,
};

enum class SettingRowKind {
    None,    // item 9 (Language) is the PageLanguage button grid
    Option,  // WB_Setting_OptionRow_C
    Volume,  // WB_Setting_VolumeRow_C
};

enum class SettingValueMode {
    OptionTexts,      // GetOptionTexts(item)[GetSelectedIndex(item)]
    NumericPlain,     // numeric int rendered by unresolved FText helper 0x1411f1e40
    NumericPercent,   // item 15: literal "%d%%" (GetValueText 0x144e96f30)
    LanguageTexts,    // item 9: subsystem language list (SYS_05BTN_LNG_*)
    ResolutionTexts,  // item 2: "%d×%d" (U+00D7) from runtime int pairs
    KeyboardLayouts,  // item 12: runtime subsystem list (+0x128)
};

// Where a numeric item's range comes from.
enum class SettingRangeSource {
    None,
    // Range helper 0x144e96ce0 returns compile-time constants: items 5..8 are
    // {0, 100, 1} and item 10 is {10, 100, 10}.
    NativeConstant,
    // The extracted Row_* widget carries MinValue/MaxValue/Interval defaults,
    // while the native range helper actually reads the runtime settings object
    // (+0x100..+0x108 for item 14, +0x114..+0x11c for item 15) at runtime.
    ExtractedRowDefault,
};

struct SettingItemSpec {
    int index = 0;
    std::string name;
    std::string row_name;
    std::string row_path;
    std::string label_key;
    std::string value_path;  // ValueText (OptionRow) or NavText (VolumeRow)
    std::string label_path;  // NavText label (OptionRow) or Label (VolumeRow)
    SettingRowKind row_kind = SettingRowKind::None;
    SettingValueMode value_mode = SettingValueMode::OptionTexts;
    int tab = 0;  // 0 Basic, 1 Sound, 2 Language
    SettingRangeSource range_source = SettingRangeSource::None;
    int min_value = 0;
    int max_value = 0;
    int step = 0;  // 0 when the extracted row has no Interval property
};

// DefaultGame.ini lines 533-547 (culture_name, Steam language) paired with the
// SYS_05BTN_LNG_* display keys and the localization.json locale key.
struct LanguageSpec {
    const char* code = "";               // DefaultGame.ini CultureName
    const char* localization_code = "";  // locale key used by localization.json
    const char* steam_language = "";
    const char* display_key = "";        // SYS_05BTN_LNG_000..140
};

struct ContentOption {
    std::string text;
    std::string key;  // localization key when applicable, empty otherwise
};

struct ResolutionPair {
    int width = 0;
    int height = 0;
};

struct SettingsContentState {
    // Same semantics as BCS_ViewModel_Setting::GetSelectedIndex (0x144e96bf0):
    // option index for discrete items, displayed numeric value for numeric
    // items (item 10 is the stored step * 10, so multiples of 10).
    std::array<int, kSettingItemCount> selected{};

    int active_tab = 0;  // 0 Basic, 1 Sound, 2 Language

    // Native GetOptionTexts(0) reads the quality count from subsystem +0x40.
    // 3 selects the evidenced LOW/MEDIUM/HIGH localization branch; any other
    // positive count formats "LEVEL 1".."LEVEL N" (literal "LEVEL %d").
    int quality_level_count = 3;

    // Locale used for all composed labels/options; "en" or any of the 15
    // supported culture/localization codes (see supported_languages()).
    std::string text_language = "en";

    // Native GetOptionTexts(12) reads labels from subsystem +0x128 (+0x130
    // count). When empty, a fallback list built from the confirmed
    // EBCS_KeyboardLayout enum order and keys 071..074 + literal ZQSD is used
    // (see ui_runtime_content.cpp); override with runtime labels when known.
    std::vector<std::string> keyboard_layout_options;

    // Native GetOptionTexts(2) formats "{w}×{h}" from int-pair arrays:
    //   +0x110 when window mode index != 2, +0x120 when window mode index == 2
    // (window mode index is GetSelectedIndex(1)). Both arrays are populated at
    // runtime (display modes / borderless resolution computation) and are
    // empty by default; callers supply them.
    std::vector<ResolutionPair> resolution_mode_default;  // +0x110
    std::vector<ResolutionPair> resolution_mode_two;      // +0x120

    // Native range helper reads search FOV (+0x100..+0x108) and search move
    // speed (+0x114..+0x11c) ranges from the user settings object. Defaults
    // here match the extracted row properties:
    //   Row_SearchFieldOfView MinValue 70 MaxValue 110 (no Interval property;
    //                         the default step 1 below is a caller default and
    //                         not extracted from the game)
    //   Row_SearchMoveSpeed   MinValue 50 MaxValue 130 Interval 10
    // These fields are carried for callers that drive Slider percent bindings;
    // apply_settings_content currently writes text/visibility/switcher state
    // only (slider percent is not set because no native SetPercent binding for
    // these rows has been evidenced yet).
    int search_fov_min = 70;
    int search_fov_max = 110;
    int search_fov_step = 1;
    int search_move_speed_min = 50;
    int search_move_speed_max = 130;
    int search_move_speed_step = 10;
};

struct SettingsBindingReport {
    std::array<int, kSettingItemCount> row_nodes;
    std::array<int, kSettingItemCount> label_nodes;
    std::array<int, kSettingItemCount> value_nodes;
    std::array<int, kSettingItemCount> slider_nodes;
    std::array<int, kSettingsTabCount> tab_selected_images;
    std::array<int, kSettingsTabCount> tab_labels;
    int switcher_node = -1;
    int description_node = -1;
    int heading_node = -1;
    int decide_text_node = -1;
    int back_text_node = -1;
    int language_panel_node = -1;
    std::vector<int> language_buttons;  // appended root indices, 0..14
    int node_count_after = 0;

    SettingsBindingReport()
    {
        row_nodes.fill(-1);
        label_nodes.fill(-1);
        value_nodes.fill(-1);
        slider_nodes.fill(-1);
        tab_selected_images.fill(-1);
        tab_labels.fill(-1);
    }
};

struct LanguageSelectBindingReport {
    int button_box_node = -1;
    int decide_text_node = -1;
    std::vector<int> language_buttons;  // appended root indices, 0..14
    int node_count_after = 0;
};

// Static metadata recovered from BCS_ViewModel_Setting and the extracted rows.
const std::array<SettingItemSpec, kSettingItemCount>& setting_item_specs();
const SettingItemSpec* find_setting_item(int index);

// DefaultGame.ini language order (en, ja, zh-Hans, ... 15 entries).
const std::array<LanguageSpec, kSupportedLanguageCount>& supported_languages();

// Lower-cases and maps the DefaultGame culture "es-ES" to the localization
// locale "es"; empty input becomes "en".
std::string normalize_content_language(const std::string& language);

// Captured original defaults as observed in the committed 960x540 reference
// frames (analysis/rev/captures/p49/{boot_title,late_flow} settings_general /
// settings_sound / settings_language and analysis/rev/captures/shots/010 &
// 012): Graphics Quality LOW, Display Settings BORDERLESS, Resolution 960x720,
// Frame Rate 30FPS, Special Effects On, Text Speed Normal, Camera Sensitivity
// 30, Invert Camera Off, Exploration FOV 80, Movement Speed 100%, Keyboard
// QWERTY, Master/Music/Sound Effects/Voice volume 100/100/100/100 and English
// selected. The runtime display-mode pair lists are represented by the single
// captured 960x720 pair at index 0 in both lists (only the borderless list is
// exercised by the captured BORDERLESS window mode; the live list is supplied
// by the native display subsystem).
SettingsContentState recorded_settings_content_state(const std::string& text_language = "en",
                                                      int active_tab = 0);

// Localized language display name (SYS_05BTN_LNG_*); empty if index invalid or
// localization is not loaded.
std::string language_display_name(const LocalizationStore& localization,
                                  int language_index, const std::string& text_language);

// Mirrors BCS_ViewModel_Setting::GetOptionTexts + the discrete branches of
// GetValueText. Returns an empty vector when the item is numeric or has no
// options (for example Resolution with empty runtime pair lists).
std::vector<ContentOption> settings_item_options(const SettingsContentState& state,
                                                 const LocalizationStore& localization,
                                                 int item_index);

// Mirrors BCS_ViewModel_Setting::GetValueText (0x144e96f30).
std::string settings_item_value_text(const SettingsContentState& state,
                                     const LocalizationStore& localization,
                                     int item_index);

// Composes all runtime content for an instantiated WB_Setting screen.
// Requires catalog localization tables SYS_05BTN_SET and SYS_05BTN_LNG and the
// WB_Setting_ChoiceButtonLang layout package. All expected paths are validated
// before the runtime is mutated. Appends 15 language choice buttons under the
// LanguageButtonPanel (clearing previously appended ones first).
bool apply_settings_content(ScreenRuntime& runtime, WidgetCatalog& catalog,
                            const SettingsContentState& state,
                            SettingsBindingReport* report = nullptr,
                            std::string* error = nullptr);

// Composes runtime content for an instantiated WB_LanguageSelect screen:
// 15 language choice buttons under LanguageButtonBox plus the Decide label.
bool apply_language_select_content(ScreenRuntime& runtime, WidgetCatalog& catalog,
                                   const SettingsContentState& state,
                                   LanguageSelectBindingReport* report = nullptr,
                                   std::string* error = nullptr);

}  // namespace dg::ui::flow
