// Isolated screen definitions for the settings and pause menus (task r23).
//
// The two screens are plain dgps4.ui_screen/1 JSON documents generated in code
// from the option registry. They are intentionally kept out of any global
// registry: r13's screen manager (or any host) can pull them through
// screen_definitions() / register_screens() or load one directly with
// load_screen_into().
#pragma once

#include <functional>
#include <string>
#include <string_view>
#include <vector>

#include "dg/settings_ui/settings_options.hpp"

namespace dg {
namespace ui {
class ScreenRuntime;
}
namespace loc_ui {
class LocUiRuntime;
}
}  // namespace dg

namespace dg {
namespace settings_ui {

inline constexpr const char* kSettingsScreenId = "settings";
inline constexpr const char* kPauseMenuScreenId = "pause_menu";

struct ScreenDefinition {
    std::string id;
    std::string title_key;
    std::string json;
};

// Returns both screen definitions in deterministic order: settings, pause_menu.
const std::vector<ScreenDefinition>& screen_definitions();
const ScreenDefinition* find_screen_definition(const std::string& id);
// JSON text for one screen id, or an empty string when unknown.
std::string screen_definition_json(const std::string& id);

// Registration hook for a host screen manager (for example r13). The callback
// returns true on success; on failure it should set *error. register_screens()
// stops at the first failure and forwards the error text.
using ScreenRegistrar = std::function<bool(const ScreenDefinition&, std::string*)>;
bool register_screens(const ScreenRegistrar& registrar, std::string* error = nullptr);
// Loads the named definition into a ScreenRuntime via load_synthetic().
bool load_screen_into(dg::ui::ScreenRuntime& runtime, const std::string& id,
                      std::string* error = nullptr);

// ---- Localization fallback table -----------------------------------------
// English strings extracted from DA_LocalizeTextData_System/UI (the same values
// committed in data/localization/localization.json). Used only when a
// LocUiRuntime is absent/not loaded or a key lookup fails.
std::string localization_fallback(std::string_view key);
// Looks `key` up through `loc` when loaded; falls back to
// localization_fallback(key), then to the key itself.
std::string localize_text(dg::loc_ui::LocUiRuntime* loc, std::string_view key);

// ---- Settings screen node paths ------------------------------------------

namespace settings_paths {
inline constexpr const char* kRoot = "SettingsRoot";
inline constexpr const char* kMainContent = "SettingsRoot/MainContent";
inline constexpr const char* kTitle = "SettingsRoot/MainContent/Title";
inline constexpr const char* kTabGeneralButton = "SettingsRoot/MainContent/TabGeneralButton";
inline constexpr const char* kTabSoundButton = "SettingsRoot/MainContent/TabSoundButton";
inline constexpr const char* kTabLanguageButton = "SettingsRoot/MainContent/TabLanguageButton";
inline constexpr const char* kTabGeneralLabel = "SettingsRoot/MainContent/TabGeneralButton/Label";
inline constexpr const char* kTabSoundLabel = "SettingsRoot/MainContent/TabSoundButton/Label";
inline constexpr const char* kTabLanguageLabel = "SettingsRoot/MainContent/TabLanguageButton/Label";
inline constexpr const char* kTabDescription = "SettingsRoot/MainContent/TabDescription";
inline constexpr const char* kGeneralPage = "SettingsRoot/MainContent/GeneralPage";
inline constexpr const char* kSoundPage = "SettingsRoot/MainContent/SoundPage";
inline constexpr const char* kLanguagePage = "SettingsRoot/MainContent/LanguagePage";
inline constexpr const char* kStatusText = "SettingsRoot/MainContent/StatusText";
inline constexpr const char* kDefaultsButton = "SettingsRoot/MainContent/DefaultsButton";
inline constexpr const char* kConfirmButton = "SettingsRoot/MainContent/ConfirmButton";
inline constexpr const char* kBackButton = "SettingsRoot/MainContent/BackButton";
inline constexpr const char* kDefaultsLabel = "SettingsRoot/MainContent/DefaultsButton/Label";
inline constexpr const char* kConfirmLabel = "SettingsRoot/MainContent/ConfirmButton/Label";
inline constexpr const char* kBackLabel = "SettingsRoot/MainContent/BackButton/Label";
inline constexpr const char* kConfirmOverlay = "SettingsRoot/ConfirmOverlay";
inline constexpr const char* kConfirmMessage = "SettingsRoot/ConfirmOverlay/ConfirmMessage";
inline constexpr const char* kConfirmYesButton = "SettingsRoot/ConfirmOverlay/ConfirmYesButton";
inline constexpr const char* kConfirmNoButton = "SettingsRoot/ConfirmOverlay/ConfirmNoButton";
inline constexpr const char* kConfirmYesLabel = "SettingsRoot/ConfirmOverlay/ConfirmYesButton/Label";
inline constexpr const char* kConfirmNoLabel = "SettingsRoot/ConfirmOverlay/ConfirmNoButton/Label";
inline constexpr const char* kConfirmStatusText = "SettingsRoot/ConfirmOverlay/ConfirmStatusText";
}  // namespace settings_paths

std::string settings_page_path(SettingCategory category);
std::string settings_option_label_path(const SettingOption& option);
std::string settings_option_value_path(const SettingOption& option);
std::string settings_option_prev_path(const SettingOption& option);
std::string settings_option_next_path(const SettingOption& option);
std::string settings_option_toggle_path(const SettingOption& option);
std::string settings_option_label_path(SettingId id);
std::string settings_option_value_path(SettingId id);
std::string settings_option_prev_path(SettingId id);
std::string settings_option_next_path(SettingId id);
std::string settings_option_toggle_path(SettingId id);
std::string settings_language_button_path(std::string_view ui_id);
std::string settings_language_button_label_path(std::string_view ui_id);

// ---- Pause menu screen node paths ----------------------------------------

namespace pause_paths {
inline constexpr const char* kRoot = "PauseRoot";
inline constexpr const char* kMainContent = "PauseRoot/MainContent";
inline constexpr const char* kTitle = "PauseRoot/MainContent/Title";
inline constexpr const char* kStatusPanel = "PauseRoot/MainContent/StatusPanel";
inline constexpr const char* kLevelLabel = "PauseRoot/MainContent/StatusPanel/LevelLabel";
inline constexpr const char* kLevelValue = "PauseRoot/MainContent/StatusPanel/LevelValue";
inline constexpr const char* kMaxIntoxicationLabel =
    "PauseRoot/MainContent/StatusPanel/MaxIntoxicationLabel";
inline constexpr const char* kMaxIntoxicationValue =
    "PauseRoot/MainContent/StatusPanel/MaxIntoxicationValue";
inline constexpr const char* kLivesLabel = "PauseRoot/MainContent/StatusPanel/LivesLabel";
inline constexpr const char* kLivesValue = "PauseRoot/MainContent/StatusPanel/LivesValue";
inline constexpr const char* kStartingHandLabel =
    "PauseRoot/MainContent/StatusPanel/StartingHandLabel";
inline constexpr const char* kStartingHandValue =
    "PauseRoot/MainContent/StatusPanel/StartingHandValue";
inline constexpr const char* kMaxHandLabel = "PauseRoot/MainContent/StatusPanel/MaxHandLabel";
inline constexpr const char* kMaxHandValue = "PauseRoot/MainContent/StatusPanel/MaxHandValue";
inline constexpr const char* kSoulsLabel = "PauseRoot/MainContent/StatusPanel/SoulsLabel";
inline constexpr const char* kSoulsValue = "PauseRoot/MainContent/StatusPanel/SoulsValue";
inline constexpr const char* kMenuButtons = "PauseRoot/MainContent/MenuButtons";
inline constexpr const char* kTrickListButton =
    "PauseRoot/MainContent/MenuButtons/TrickListButton";
inline constexpr const char* kSettingsButton = "PauseRoot/MainContent/MenuButtons/SettingsButton";
inline constexpr const char* kTitleButton = "PauseRoot/MainContent/MenuButtons/TitleButton";
inline constexpr const char* kQuitButton = "PauseRoot/MainContent/MenuButtons/QuitButton";
inline constexpr const char* kBackButton = "PauseRoot/MainContent/MenuButtons/BackButton";
inline constexpr const char* kTrickListLabel =
    "PauseRoot/MainContent/MenuButtons/TrickListButton/Label";
inline constexpr const char* kSettingsLabel =
    "PauseRoot/MainContent/MenuButtons/SettingsButton/Label";
inline constexpr const char* kTitleLabel = "PauseRoot/MainContent/MenuButtons/TitleButton/Label";
inline constexpr const char* kQuitLabel = "PauseRoot/MainContent/MenuButtons/QuitButton/Label";
inline constexpr const char* kBackLabel = "PauseRoot/MainContent/MenuButtons/BackButton/Label";
inline constexpr const char* kTrickNewBadge = "PauseRoot/MainContent/TrickNewBadge";
inline constexpr const char* kConfirmOverlay = "PauseRoot/ConfirmOverlay";
inline constexpr const char* kConfirmMessage = "PauseRoot/ConfirmOverlay/ConfirmMessage";
inline constexpr const char* kConfirmOkButton = "PauseRoot/ConfirmOverlay/ConfirmOkButton";
inline constexpr const char* kConfirmCancelButton = "PauseRoot/ConfirmOverlay/ConfirmCancelButton";
inline constexpr const char* kConfirmOkLabel = "PauseRoot/ConfirmOverlay/ConfirmOkButton/Label";
inline constexpr const char* kConfirmCancelLabel =
    "PauseRoot/ConfirmOverlay/ConfirmCancelButton/Label";
}  // namespace pause_paths

}  // namespace settings_ui
}  // namespace dg
