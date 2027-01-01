// Settings option registry, typed value helpers and PS4 policy (task r23).
//
// The registry describes every player-facing GameUserSettings field exposed by
// the settings menu. Fields that only make sense on the original Windows build
// (display mode/resolution/quality/frame-rate, keyboard presets/remaps, engine
// benchmark caches) are intentionally NOT editable on PS4: they are listed in
// pc_only_setting_policies() and are always preserved byte-for-byte by
// apply_editable_settings()/reset_editable_settings().
#pragma once

#include <string>
#include <string_view>
#include <vector>

#include "dg/save/game_user_settings.hpp"

namespace dg {
namespace audio {
class Mixer;
}
namespace loc_ui {
class LocUiRuntime;
}
}  // namespace dg

namespace dg {
namespace settings_ui {

enum class SettingId {
    TextSpeed,
    LookSensitivityMouse,
    LookSensitivityGamepad,
    InvertLookYMouse,
    InvertLookYGamepad,
    SpecialScreenEffect,
    SearchFieldOfView,
    SearchMoveSpeedPercent,
    DialogueTextSpeedScale,
    DialogueIgnoreUserTextSpeed,
    VolumeMaster,
    VolumeBgm,
    VolumeSe,
    VolumeVoice,
    Language,
};

enum class SettingKind {
    Choice,    // enumerated string stored by semantic name
    Integer,   // clamped integer range
    Decimal,   // clamped floating-point range
    Bool,      // on/off toggle
    Language,  // canonical supported culture name
};

enum class SettingCategory {
    General,
    Sound,
    Language,
};

enum class VolumeChannel {
    None,
    Master,
    Bgm,
    Se,
    Voice,
};

struct SettingChoice {
    std::string value;      // stored value (for example "Normal", "Maximum")
    std::string label_key;  // localization key (may be empty for a literal)
};

struct SettingOption {
    SettingId id = SettingId::TextSpeed;
    std::string key;          // stable token used in screen actions/paths
    std::string save_field;   // GameUserSettings C++ member name
    std::string json_field;   // GameUserSettings JSON key
    std::string label_key;    // localization key (empty -> literal label)
    std::string label;        // English fallback label
    SettingKind kind = SettingKind::Bool;
    SettingCategory category = SettingCategory::General;
    bool has_range = false;
    double min_value = 0.0;
    double max_value = 0.0;
    double step = 1.0;
    int display_decimals = 0;
    std::vector<SettingChoice> choices;
    bool ps4_editable = true;
    bool player_facing = true;
};

// One of the 15 supported languages, bridging the r22 UI ids (for example
// "es", "zh-Hans") and the r04/b08 persisted culture names ("es-ES", "zh-Hans").
struct UiLanguageOption {
    std::string ui_id;
    std::string save_culture;
    std::string label_key;
    std::string fallback_label;
};

struct SettingValue {
    enum class Type { Bool, Number, String };

    Type type = Type::Bool;
    bool bool_value = false;
    double number_value = 0.0;
    std::string string_value;

    static SettingValue make_bool(bool value);
    static SettingValue make_number(double value);
    static SettingValue make_string(std::string value);

    bool operator==(const SettingValue& other) const;
    bool operator!=(const SettingValue& other) const { return !(*this == other); }
};

bool setting_values_match(const SettingValue& a, const SettingValue& b,
                          double epsilon = 1e-9);

// ---- Registry -------------------------------------------------------------

const std::vector<SettingOption>& all_setting_options();
// Options that are player-facing and editable on PS4 (all current options).
const std::vector<SettingOption>& player_setting_options();
std::vector<const SettingOption*> setting_options_for_category(SettingCategory category);

const SettingOption* find_setting_option(SettingId id);
const SettingOption* find_setting_option_by_key(std::string_view key);
bool setting_option_is_editable(SettingId id);

const char* setting_id_name(SettingId id);
const char* setting_kind_name(SettingKind kind);
const char* setting_category_name(SettingCategory category);
const char* setting_category_token(SettingCategory category);

// ---- Language bridge ------------------------------------------------------

const std::vector<UiLanguageOption>& ui_language_options();
// Matches a UI id ("es"), save tag ("es-es") or canonical culture ("es-ES").
const UiLanguageOption* find_ui_language_option(std::string_view requested);
// "es" / "es-es" / "es-ES" -> "es-ES"; "" when unsupported.
std::string canonical_save_culture(std::string_view requested);
// "es-ES" -> "es"; "" when unsupported.
std::string ui_id_for_save_culture(std::string_view requested);
// Safe node-name suffix for a UI id ("zh-Hans" -> "zh_Hans").
std::string ui_language_button_name(std::string_view ui_id);

// ---- Typed read/write/step ------------------------------------------------

SettingValue read_setting(const dg::save::GameUserSettings& settings, SettingId id);
// Validates the value type and range, clamps numbers and canonicalizes the
// culture name. Returns false (leaving `settings` untouched) when the option is
// unknown/not PS4-editable, the type is wrong, the choice/culture is invalid or
// the number is not finite.
bool write_setting(dg::save::GameUserSettings& settings, SettingId id,
                   const SettingValue& value, std::string* error = nullptr);
// Moves a value by one UI step (clamped for numeric ranges, wrapping for
// choices/languages, toggling for bools). Returns true when the value changed.
bool step_setting(dg::save::GameUserSettings& settings, SettingId id, int direction);
bool toggle_setting(dg::save::GameUserSettings& settings, SettingId id);
SettingValue default_setting_value(SettingId id);
bool reset_setting(dg::save::GameUserSettings& settings, SettingId id);

// Resets every PS4-editable player field to schema defaults while preserving
// all reserved/PC-only fields already stored in `settings`.
void reset_editable_settings(dg::save::GameUserSettings& settings);
// Copies every PS4-editable player field from `source` onto `target`; reserved
// PC-only fields on `target` are preserved untouched.
void apply_editable_settings(const dg::save::GameUserSettings& source,
                             dg::save::GameUserSettings& target);
bool editable_settings_equal(const dg::save::GameUserSettings& a,
                             const dg::save::GameUserSettings& b);

// ---- Display text ---------------------------------------------------------

// Localized option label (localization key first, literal fallback otherwise).
std::string localize_option_label(const SettingOption& option,
                                  dg::loc_ui::LocUiRuntime* loc = nullptr);
// Localized value text (for example "Normal", "On", "1.5", "日本語").
std::string format_setting_value(const SettingOption& option, const SettingValue& value,
                                 dg::loc_ui::LocUiRuntime* loc = nullptr);

// ---- Audio mapping --------------------------------------------------------

VolumeChannel volume_channel_for_setting(SettingId id);
float volume_percent_to_gain(int percent);
// Applies Master/BGM/SE/Voice volume percentages to the corresponding
// dg::audio::Mixer buses (SE -> BusId::SFX). BusId::UI is left untouched.
void apply_volume_settings_to_mixer(const dg::save::GameUserSettings& settings,
                                    dg::audio::Mixer& mixer);

// ---- PS4 policy metadata --------------------------------------------------

struct PcOnlySettingPolicy {
    std::string option_key;
    std::string label;
    std::vector<std::string> save_fields;
    std::vector<std::string> json_fields;
    std::string ps4_policy;
};

struct SettingsPlatformPolicy {
    std::string platform;
    std::string output_policy;
    bool allow_display_settings_edit = false;
    bool allow_key_mapping_edit = false;
    bool preserve_reserved_fields_on_apply = true;
    bool confirm_before_apply = true;
    bool discard_draft_on_back = true;
    bool refuse_blocked_settings_overwrite = true;
    bool language_saved_to_system_and_settings = true;
    bool mixer_buses_updated_from_volumes = true;
    std::vector<std::string> rules;
};

const std::vector<PcOnlySettingPolicy>& pc_only_setting_policies();
const SettingsPlatformPolicy& ps4_settings_policy();

}  // namespace settings_ui
}  // namespace dg
