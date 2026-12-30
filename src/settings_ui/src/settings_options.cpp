// Settings option registry, typed value helpers, display formatting, audio
// mapping and PS4 policy metadata (task r23).
#include "dg/settings_ui/settings_options.hpp"

#include <algorithm>
#include <cctype>
#include <cmath>
#include <iomanip>
#include <sstream>

#include "dg/audio/mixer.hpp"
#include "loc_ui/loc_ui_runtime.h"

namespace dg {
namespace settings_ui {

namespace {

std::string lower_ascii(std::string value)
{
    for (char& c : value) {
        c = static_cast<char>(std::tolower(static_cast<unsigned char>(c)));
    }
    return value;
}

bool ascii_equals_ci(const std::string& a, const std::string& b)
{
    return lower_ascii(a) == lower_ascii(b);
}

std::string localize_key(dg::loc_ui::LocUiRuntime* loc, std::string_view key,
                         const std::string& fallback)
{
    if (key.empty()) {
        return fallback;
    }
    if (loc != nullptr && loc->loaded()) {
        const dg::loc_ui::Lookup found = loc->lookup(std::string(key));
        if (found.found && !found.text.empty()) {
            return found.text;
        }
    }
    return fallback.empty() ? std::string(key) : fallback;
}

SettingOption make_bool_option(SettingId id, const char* key, const char* save_field,
                               const char* json_field, const char* label_key,
                               const char* label)
{
    SettingOption option;
    option.id = id;
    option.key = key;
    option.save_field = save_field;
    option.json_field = json_field;
    option.label_key = label_key != nullptr ? label_key : "";
    option.label = label;
    option.kind = SettingKind::Bool;
    option.category = SettingCategory::General;
    return option;
}

SettingOption make_number_option(SettingId id, const char* key, const char* save_field,
                                 const char* json_field, const char* label_key,
                                 const char* label, SettingKind kind, double min_value,
                                 double max_value, double step, int decimals,
                                 SettingCategory category = SettingCategory::General)
{
    SettingOption option;
    option.id = id;
    option.key = key;
    option.save_field = save_field;
    option.json_field = json_field;
    option.label_key = label_key != nullptr ? label_key : "";
    option.label = label;
    option.kind = kind;
    option.category = category;
    option.has_range = true;
    option.min_value = min_value;
    option.max_value = max_value;
    option.step = step;
    option.display_decimals = decimals;
    return option;
}

SettingOption make_text_speed_option()
{
    SettingOption option;
    option.id = SettingId::TextSpeed;
    option.key = "text_speed_type";
    option.save_field = "text_speed_type";
    option.json_field = "textSpeedType";
    option.label_key = "SYS_05BTN_SET.SYS_05BTN_SET_034";
    option.label = "Text Speed";
    option.kind = SettingKind::Choice;
    option.category = SettingCategory::General;
    option.choices = {
        {"Slow", "SYS_05BTN_SET.SYS_05BTN_SET_084"},
        {"Normal", "SYS_05BTN_SET.SYS_05BTN_SET_085"},
        {"Fast", "SYS_05BTN_SET.SYS_05BTN_SET_086"},
        {"Maximum", "SYS_05BTN_SET.SYS_05BTN_SET_087"},
    };
    return option;
}

SettingOption make_language_option()
{
    SettingOption option;
    option.id = SettingId::Language;
    option.key = "language";
    option.save_field = "language";
    option.json_field = "language";
    option.label = "Language";
    option.kind = SettingKind::Language;
    option.category = SettingCategory::Language;
    return option;
}

const std::vector<SettingOption>& build_options()
{
    static const std::vector<SettingOption> options = [] {
        std::vector<SettingOption> list;
        list.push_back(make_text_speed_option());
        list.push_back(make_number_option(
            SettingId::LookSensitivityMouse, "look_sensitivity_mouse",
            "look_sensitivity_mouse", "lookSensitivityMouse", "", "Camera Sensitivity (Mouse)",
            SettingKind::Decimal, 0.1, 5.0, 0.1, 1));
        list.push_back(make_number_option(
            SettingId::LookSensitivityGamepad, "look_sensitivity_gamepad",
            "look_sensitivity_gamepad", "lookSensitivityGamepad", "",
            "Camera Sensitivity (Gamepad)", SettingKind::Decimal, 0.1, 5.0, 0.1, 1));
        list.push_back(make_bool_option(SettingId::InvertLookYMouse, "invert_look_y_mouse",
                                        "invert_look_y_mouse", "bInvertLookYMouse", "",
                                        "Invert Camera Y (Mouse)"));
        list.push_back(make_bool_option(SettingId::InvertLookYGamepad, "invert_look_y_gamepad",
                                        "invert_look_y_gamepad", "bInvertLookYGamepad", "",
                                        "Invert Camera Y (Gamepad)"));
        list.push_back(make_bool_option(SettingId::SpecialScreenEffect, "special_screen_effect",
                                        "special_screen_effect", "bSpecialScreenEffect",
                                        "SYS_05BTN_SET.SYS_05BTN_SET_ADD_000",
                                        "Special Effects"));
        list.push_back(make_number_option(
            SettingId::SearchFieldOfView, "search_field_of_view", "search_field_of_view",
            "searchFieldOfView", "SYS_05BTN_SET.SYS_05BTN_SET_ADD_010", "Exploration FOV",
            SettingKind::Decimal, 60.0, 120.0, 5.0, 0));
        list.push_back(make_number_option(
            SettingId::SearchMoveSpeedPercent, "search_move_speed_percent",
            "search_move_speed_percent", "searchMoveSpeedPercent",
            "SYS_05BTN_SET.SYS_05BTN_SET_ADD_020", "Movement Speed", SettingKind::Decimal, 10.0,
            200.0, 10.0, 0));
        list.push_back(make_number_option(
            SettingId::DialogueTextSpeedScale, "dialogue_text_speed_scale",
            "dialogue_text_speed_scale", "dialogueTextSpeedScale", "",
            "Dialogue Text Speed Scale", SettingKind::Decimal, 0.5, 2.0, 0.1, 1));
        list.push_back(make_bool_option(SettingId::DialogueIgnoreUserTextSpeed,
                                        "dialogue_ignore_user_text_speed",
                                        "dialogue_ignore_user_text_speed",
                                        "bDialogueIgnoreUserTextSpeed", "",
                                        "Ignore User Text Speed in Dialogue"));

        list.push_back(make_number_option(
            SettingId::VolumeMaster, "volume_master", "sound_volume_master", "soundVolumeMaster",
            "SYS_05BTN_SET.SYS_05BTN_SET_040", "Master Volume", SettingKind::Integer, 0.0, 100.0,
            5.0, 0, SettingCategory::Sound));
        list.push_back(make_number_option(
            SettingId::VolumeBgm, "volume_bgm", "sound_volume_bgm", "soundVolumeBGM",
            "SYS_05BTN_SET.SYS_05BTN_SET_041", "Music", SettingKind::Integer, 0.0, 100.0, 5.0, 0,
            SettingCategory::Sound));
        list.push_back(make_number_option(
            SettingId::VolumeSe, "volume_se", "sound_volume_se", "soundVolumeSE",
            "SYS_05BTN_SET.SYS_05BTN_SET_042", "Sound Effects", SettingKind::Integer, 0.0, 100.0,
            5.0, 0, SettingCategory::Sound));
        list.push_back(make_number_option(
            SettingId::VolumeVoice, "volume_voice", "sound_volume_voice", "soundVolumeVoice",
            "SYS_05BTN_SET.SYS_05BTN_SET_043", "Voice", SettingKind::Integer, 0.0, 100.0, 5.0, 0,
            SettingCategory::Sound));

        list.push_back(make_language_option());
        for (SettingOption& option : list) {
            option.ps4_editable = true;
            option.player_facing = true;
        }
        return list;
    }();
    return options;
}

const std::vector<UiLanguageOption>& build_languages()
{
    static const std::vector<UiLanguageOption> languages = {
        {"en", "en", "SYS_05BTN_LNG.SYS_05BTN_LNG_000", "English"},
        {"ja", "ja", "SYS_05BTN_LNG.SYS_05BTN_LNG_010", "\u65e5\u672c\u8a9e"},
        {"zh-Hans", "zh-Hans", "SYS_05BTN_LNG.SYS_05BTN_LNG_020", "\u7b80\u4f53\u4e2d\u6587"},
        {"zh-Hant", "zh-Hant", "SYS_05BTN_LNG.SYS_05BTN_LNG_030", "\u7e41\u9ad4\u4e2d\u6587"},
        {"ko", "ko", "SYS_05BTN_LNG.SYS_05BTN_LNG_040", "\ud55c\uad6d\uc5b4"},
        {"ru", "ru", "SYS_05BTN_LNG.SYS_05BTN_LNG_050", "\u0420\u0443\u0441\u0441\u043a\u0438\u0439"},
        {"fr", "fr", "SYS_05BTN_LNG.SYS_05BTN_LNG_060", "Fran\u00e7ais"},
        {"de", "de", "SYS_05BTN_LNG.SYS_05BTN_LNG_070", "Deutsch"},
        {"es", "es-ES", "SYS_05BTN_LNG.SYS_05BTN_LNG_080", "Espa\u00f1ol (Espa\u00f1a)"},
        {"es-419", "es-419", "SYS_05BTN_LNG.SYS_05BTN_LNG_090",
         "Espa\u00f1ol (Latinoam\u00e9rica)"},
        {"it", "it", "SYS_05BTN_LNG.SYS_05BTN_LNG_100", "Italiano"},
        {"pt-BR", "pt-BR", "SYS_05BTN_LNG.SYS_05BTN_LNG_110", "Portugu\u00eas (Brasil)"},
        {"pl", "pl", "SYS_05BTN_LNG.SYS_05BTN_LNG_120", "Polski"},
        {"tr", "tr", "SYS_05BTN_LNG.SYS_05BTN_LNG_130", "T\u00fcrk\u00e7e"},
        {"th", "th", "SYS_05BTN_LNG.SYS_05BTN_LNG_140", "\u0e44\u0e17\u0e22"},
    };
    return languages;
}

bool is_option_editable(const SettingOption& option)
{
    return option.ps4_editable && option.player_facing;
}

}  // namespace

// ---- SettingValue ---------------------------------------------------------

SettingValue SettingValue::make_bool(bool value)
{
    SettingValue out;
    out.type = Type::Bool;
    out.bool_value = value;
    return out;
}

SettingValue SettingValue::make_number(double value)
{
    SettingValue out;
    out.type = Type::Number;
    out.number_value = value;
    return out;
}

SettingValue SettingValue::make_string(std::string value)
{
    SettingValue out;
    out.type = Type::String;
    out.string_value = std::move(value);
    return out;
}

bool SettingValue::operator==(const SettingValue& other) const
{
    if (type != other.type) {
        return false;
    }
    switch (type) {
    case Type::Bool:
        return bool_value == other.bool_value;
    case Type::Number:
        return number_value == other.number_value;
    case Type::String:
        return string_value == other.string_value;
    }
    return false;
}

bool setting_values_match(const SettingValue& a, const SettingValue& b, double epsilon)
{
    if (a.type != b.type) {
        return false;
    }
    switch (a.type) {
    case SettingValue::Type::Bool:
        return a.bool_value == b.bool_value;
    case SettingValue::Type::Number:
        return std::fabs(a.number_value - b.number_value) <= epsilon;
    case SettingValue::Type::String:
        return a.string_value == b.string_value;
    }
    return false;
}

// ---- Registry -------------------------------------------------------------

const std::vector<SettingOption>& all_setting_options()
{
    return build_options();
}

const std::vector<SettingOption>& player_setting_options()
{
    static const std::vector<SettingOption> filtered = [] {
        std::vector<SettingOption> out;
        for (const SettingOption& option : all_setting_options()) {
            if (is_option_editable(option)) {
                out.push_back(option);
            }
        }
        return out;
    }();
    return filtered;
}

std::vector<const SettingOption*> setting_options_for_category(SettingCategory category)
{
    std::vector<const SettingOption*> out;
    for (const SettingOption& option : player_setting_options()) {
        if (option.category == category) {
            out.push_back(&option);
        }
    }
    return out;
}

const SettingOption* find_setting_option(SettingId id)
{
    for (const SettingOption& option : all_setting_options()) {
        if (option.id == id) {
            return &option;
        }
    }
    return nullptr;
}

const SettingOption* find_setting_option_by_key(std::string_view key)
{
    for (const SettingOption& option : all_setting_options()) {
        if (option.key == key) {
            return &option;
        }
    }
    return nullptr;
}

bool setting_option_is_editable(SettingId id)
{
    const SettingOption* option = find_setting_option(id);
    return option != nullptr && is_option_editable(*option);
}

const char* setting_id_name(SettingId id)
{
    switch (id) {
    case SettingId::TextSpeed: return "TextSpeed";
    case SettingId::LookSensitivityMouse: return "LookSensitivityMouse";
    case SettingId::LookSensitivityGamepad: return "LookSensitivityGamepad";
    case SettingId::InvertLookYMouse: return "InvertLookYMouse";
    case SettingId::InvertLookYGamepad: return "InvertLookYGamepad";
    case SettingId::SpecialScreenEffect: return "SpecialScreenEffect";
    case SettingId::SearchFieldOfView: return "SearchFieldOfView";
    case SettingId::SearchMoveSpeedPercent: return "SearchMoveSpeedPercent";
    case SettingId::DialogueTextSpeedScale: return "DialogueTextSpeedScale";
    case SettingId::DialogueIgnoreUserTextSpeed: return "DialogueIgnoreUserTextSpeed";
    case SettingId::VolumeMaster: return "VolumeMaster";
    case SettingId::VolumeBgm: return "VolumeBgm";
    case SettingId::VolumeSe: return "VolumeSe";
    case SettingId::VolumeVoice: return "VolumeVoice";
    case SettingId::Language: return "Language";
    }
    return "Unknown";
}

const char* setting_kind_name(SettingKind kind)
{
    switch (kind) {
    case SettingKind::Choice: return "Choice";
    case SettingKind::Integer: return "Integer";
    case SettingKind::Decimal: return "Decimal";
    case SettingKind::Bool: return "Bool";
    case SettingKind::Language: return "Language";
    }
    return "Unknown";
}

const char* setting_category_name(SettingCategory category)
{
    switch (category) {
    case SettingCategory::General: return "General Settings";
    case SettingCategory::Sound: return "Sound Settings";
    case SettingCategory::Language: return "Language Settings";
    }
    return "Unknown";
}

const char* setting_category_token(SettingCategory category)
{
    switch (category) {
    case SettingCategory::General: return "general";
    case SettingCategory::Sound: return "sound";
    case SettingCategory::Language: return "language";
    }
    return "general";
}

// ---- Language bridge ------------------------------------------------------

const std::vector<UiLanguageOption>& ui_language_options()
{
    return build_languages();
}

const UiLanguageOption* find_ui_language_option(std::string_view requested)
{
    const std::string wanted = lower_ascii(std::string(requested));
    if (wanted.empty()) {
        return nullptr;
    }
    for (const UiLanguageOption& option : ui_language_options()) {
        if (lower_ascii(option.ui_id) == wanted || lower_ascii(option.save_culture) == wanted) {
            return &option;
        }
        // Spanish UI id is "es" while the saved culture is "es-ES".
        if (wanted == "es-es" && lower_ascii(option.save_culture) == "es-es") {
            return &option;
        }
    }
    return nullptr;
}

std::string canonical_save_culture(std::string_view requested)
{
    const UiLanguageOption* option = find_ui_language_option(requested);
    return option != nullptr ? option->save_culture : std::string();
}

std::string ui_id_for_save_culture(std::string_view requested)
{
    const UiLanguageOption* option = find_ui_language_option(requested);
    return option != nullptr ? option->ui_id : std::string();
}

std::string ui_language_button_name(std::string_view ui_id)
{
    const UiLanguageOption* option = find_ui_language_option(ui_id);
    if (option == nullptr) {
        return std::string();
    }
    std::string out = option->ui_id;
    for (char& c : out) {
        if (c == '-') {
            c = '_';
        }
    }
    return out;
}

// ---- Typed read/write/step ------------------------------------------------

SettingValue read_setting(const dg::save::GameUserSettings& settings, SettingId id)
{
    switch (id) {
    case SettingId::TextSpeed:
        return SettingValue::make_string(settings.text_speed_type);
    case SettingId::LookSensitivityMouse:
        return SettingValue::make_number(settings.look_sensitivity_mouse);
    case SettingId::LookSensitivityGamepad:
        return SettingValue::make_number(settings.look_sensitivity_gamepad);
    case SettingId::InvertLookYMouse:
        return SettingValue::make_bool(settings.invert_look_y_mouse);
    case SettingId::InvertLookYGamepad:
        return SettingValue::make_bool(settings.invert_look_y_gamepad);
    case SettingId::SpecialScreenEffect:
        return SettingValue::make_bool(settings.special_screen_effect);
    case SettingId::SearchFieldOfView:
        return SettingValue::make_number(settings.search_field_of_view);
    case SettingId::SearchMoveSpeedPercent:
        return SettingValue::make_number(settings.search_move_speed_percent);
    case SettingId::DialogueTextSpeedScale:
        return SettingValue::make_number(settings.dialogue_text_speed_scale);
    case SettingId::DialogueIgnoreUserTextSpeed:
        return SettingValue::make_bool(settings.dialogue_ignore_user_text_speed);
    case SettingId::VolumeMaster:
        return SettingValue::make_number(static_cast<double>(settings.sound_volume_master));
    case SettingId::VolumeBgm:
        return SettingValue::make_number(static_cast<double>(settings.sound_volume_bgm));
    case SettingId::VolumeSe:
        return SettingValue::make_number(static_cast<double>(settings.sound_volume_se));
    case SettingId::VolumeVoice:
        return SettingValue::make_number(static_cast<double>(settings.sound_volume_voice));
    case SettingId::Language:
        return SettingValue::make_string(settings.language);
    }
    return SettingValue::make_bool(false);
}

bool write_setting(dg::save::GameUserSettings& settings, SettingId id,
                   const SettingValue& value, std::string* error)
{
    const auto fail = [error](const std::string& message) {
        if (error != nullptr) {
            *error = message;
        }
        return false;
    };
    const SettingOption* option = find_setting_option(id);
    if (option == nullptr) {
        return fail("unknown setting id");
    }
    if (!is_option_editable(*option)) {
        return fail("setting '" + option->key + "' is not editable on PS4");
    }

    dg::save::GameUserSettings next = settings;
    switch (id) {
    case SettingId::TextSpeed: {
        if (value.type != SettingValue::Type::String) {
            return fail("text_speed_type expects a string choice");
        }
        std::string chosen;
        for (const SettingChoice& choice : option->choices) {
            if (ascii_equals_ci(choice.value, value.string_value)) {
                chosen = choice.value;
                break;
            }
        }
        if (chosen.empty()) {
            return fail("unsupported text speed type '" + value.string_value + "'");
        }
        next.text_speed_type = chosen;
        break;
    }
    case SettingId::LookSensitivityMouse:
    case SettingId::LookSensitivityGamepad:
    case SettingId::SearchFieldOfView:
    case SettingId::SearchMoveSpeedPercent:
    case SettingId::DialogueTextSpeedScale: {
        if (value.type != SettingValue::Type::Number) {
            return fail("setting '" + option->key + "' expects a number");
        }
        if (!std::isfinite(value.number_value)) {
            return fail("setting '" + option->key + "' rejects non-finite numbers");
        }
        const double clamped =
            std::clamp(value.number_value, option->min_value, option->max_value);
        if (id == SettingId::LookSensitivityMouse) {
            next.look_sensitivity_mouse = clamped;
        } else if (id == SettingId::LookSensitivityGamepad) {
            next.look_sensitivity_gamepad = clamped;
        } else if (id == SettingId::SearchFieldOfView) {
            next.search_field_of_view = clamped;
        } else if (id == SettingId::SearchMoveSpeedPercent) {
            next.search_move_speed_percent = clamped;
        } else {
            next.dialogue_text_speed_scale = clamped;
        }
        break;
    }
    case SettingId::InvertLookYMouse:
    case SettingId::InvertLookYGamepad:
    case SettingId::SpecialScreenEffect:
    case SettingId::DialogueIgnoreUserTextSpeed: {
        if (value.type != SettingValue::Type::Bool) {
            return fail("setting '" + option->key + "' expects a bool");
        }
        if (id == SettingId::InvertLookYMouse) {
            next.invert_look_y_mouse = value.bool_value;
        } else if (id == SettingId::InvertLookYGamepad) {
            next.invert_look_y_gamepad = value.bool_value;
        } else if (id == SettingId::SpecialScreenEffect) {
            next.special_screen_effect = value.bool_value;
        } else {
            next.dialogue_ignore_user_text_speed = value.bool_value;
        }
        break;
    }
    case SettingId::VolumeMaster:
    case SettingId::VolumeBgm:
    case SettingId::VolumeSe:
    case SettingId::VolumeVoice: {
        if (value.type != SettingValue::Type::Number) {
            return fail("setting '" + option->key + "' expects a number");
        }
        if (!std::isfinite(value.number_value)) {
            return fail("setting '" + option->key + "' rejects non-finite numbers");
        }
        const double clamped =
            std::clamp(std::round(value.number_value), option->min_value, option->max_value);
        const int percent = static_cast<int>(clamped);
        if (id == SettingId::VolumeMaster) {
            next.sound_volume_master = percent;
        } else if (id == SettingId::VolumeBgm) {
            next.sound_volume_bgm = percent;
        } else if (id == SettingId::VolumeSe) {
            next.sound_volume_se = percent;
        } else {
            next.sound_volume_voice = percent;
        }
        break;
    }
    case SettingId::Language: {
        if (value.type != SettingValue::Type::String) {
            return fail("language expects a string culture");
        }
        const std::string canonical = canonical_save_culture(value.string_value);
        if (canonical.empty()) {
            return fail("unsupported language culture '" + value.string_value + "'");
        }
        next.language = canonical;
        break;
    }
    }
    settings = next;
    return true;
}

bool step_setting(dg::save::GameUserSettings& settings, SettingId id, int direction)
{
    const SettingOption* option = find_setting_option(id);
    if (option == nullptr || !is_option_editable(*option) || direction == 0) {
        return false;
    }
    if (option->kind == SettingKind::Bool) {
        return toggle_setting(settings, id);
    }
    if (option->kind == SettingKind::Choice) {
        const SettingValue current = read_setting(settings, id);
        std::size_t index = 0;
        for (std::size_t i = 0; i < option->choices.size(); ++i) {
            if (option->choices[i].value == current.string_value) {
                index = i;
                break;
            }
        }
        const int count = static_cast<int>(option->choices.size());
        const int next_index = ((static_cast<int>(index) + (direction > 0 ? 1 : -1)) % count +
                                count) %
                               count;
        if (next_index == static_cast<int>(index)) {
            return false;
        }
        return write_setting(settings, id,
                             SettingValue::make_string(option->choices[static_cast<std::size_t>(
                                 next_index)].value));
    }
    if (option->kind == SettingKind::Language) {
        const std::string current = canonical_save_culture(settings.language);
        const std::vector<UiLanguageOption>& languages = ui_language_options();
        const int count = static_cast<int>(languages.size());
        int index = 0;
        for (int i = 0; i < count; ++i) {
            if (languages[static_cast<std::size_t>(i)].save_culture == current) {
                index = i;
                break;
            }
        }
        const int next_index = ((index + (direction > 0 ? 1 : -1)) % count + count) % count;
        if (next_index == index) {
            return false;
        }
        return write_setting(settings, id,
                             SettingValue::make_string(
                                 languages[static_cast<std::size_t>(next_index)].save_culture));
    }

    const SettingValue current = read_setting(settings, id);
    const double next_raw = current.number_value + option->step * (direction > 0 ? 1.0 : -1.0);
    double next = std::clamp(next_raw, option->min_value, option->max_value);
    if (option->kind == SettingKind::Integer) {
        next = std::round(next);
    } else {
        next = std::round(next * 1000.0) / 1000.0;
    }
    if (std::fabs(next - current.number_value) <= 1e-9) {
        return false;
    }
    return write_setting(settings, id, SettingValue::make_number(next));
}

bool toggle_setting(dg::save::GameUserSettings& settings, SettingId id)
{
    const SettingOption* option = find_setting_option(id);
    if (option == nullptr || !is_option_editable(*option) || option->kind != SettingKind::Bool) {
        return false;
    }
    const SettingValue current = read_setting(settings, id);
    return write_setting(settings, id, SettingValue::make_bool(!current.bool_value));
}

SettingValue default_setting_value(SettingId id)
{
    return read_setting(dg::save::default_game_user_settings(), id);
}

bool reset_setting(dg::save::GameUserSettings& settings, SettingId id)
{
    const SettingValue before = read_setting(settings, id);
    const SettingValue fallback = default_setting_value(id);
    if (!write_setting(settings, id, fallback)) {
        return false;
    }
    return !setting_values_match(before, fallback);
}

void apply_editable_settings(const dg::save::GameUserSettings& source,
                             dg::save::GameUserSettings& target)
{
    target.text_speed_type = source.text_speed_type;
    target.sound_volume_master = source.sound_volume_master;
    target.sound_volume_bgm = source.sound_volume_bgm;
    target.sound_volume_se = source.sound_volume_se;
    target.sound_volume_voice = source.sound_volume_voice;
    target.look_sensitivity_mouse = source.look_sensitivity_mouse;
    target.look_sensitivity_gamepad = source.look_sensitivity_gamepad;
    target.special_screen_effect = source.special_screen_effect;
    target.search_field_of_view = source.search_field_of_view;
    target.search_move_speed_percent = source.search_move_speed_percent;
    target.invert_look_y_mouse = source.invert_look_y_mouse;
    target.invert_look_y_gamepad = source.invert_look_y_gamepad;
    target.dialogue_text_speed_scale = source.dialogue_text_speed_scale;
    target.dialogue_ignore_user_text_speed = source.dialogue_ignore_user_text_speed;
    target.language = source.language;
}

void reset_editable_settings(dg::save::GameUserSettings& settings)
{
    const dg::save::GameUserSettings defaults = dg::save::default_game_user_settings();
    apply_editable_settings(defaults, settings);
}

bool editable_settings_equal(const dg::save::GameUserSettings& a,
                             const dg::save::GameUserSettings& b)
{
    for (const SettingOption& option : player_setting_options()) {
        if (!setting_values_match(read_setting(a, option.id), read_setting(b, option.id))) {
            return false;
        }
    }
    return true;
}

// ---- Display text ---------------------------------------------------------

std::string localize_option_label(const SettingOption& option,
                                  dg::loc_ui::LocUiRuntime* loc)
{
    return localize_key(loc, option.label_key, option.label);
}

std::string format_setting_value(const SettingOption& option, const SettingValue& value,
                                 dg::loc_ui::LocUiRuntime* loc)
{
    switch (option.kind) {
    case SettingKind::Bool:
        if (value.type == SettingValue::Type::Bool && value.bool_value) {
            return localize_key(loc, "SYS_05BTN_SET.SYS_05BTN_SET_037", "On");
        }
        return localize_key(loc, "SYS_05BTN_SET.SYS_05BTN_SET_038", "Off");
    case SettingKind::Choice: {
        const std::string stored =
            value.type == SettingValue::Type::String ? value.string_value : std::string();
        for (const SettingChoice& choice : option.choices) {
            if (choice.value == stored) {
                return localize_key(loc, choice.label_key, choice.value);
            }
        }
        return stored;
    }
    case SettingKind::Integer: {
        const long long rounded =
            value.type == SettingValue::Type::Number ? std::llround(value.number_value) : 0;
        return std::to_string(rounded);
    }
    case SettingKind::Decimal: {
        const double number = value.type == SettingValue::Type::Number ? value.number_value : 0.0;
        std::ostringstream out;
        out << std::fixed << std::setprecision(option.display_decimals) << number;
        return out.str();
    }
    case SettingKind::Language: {
        const std::string stored =
            value.type == SettingValue::Type::String ? value.string_value : std::string();
        const UiLanguageOption* language = find_ui_language_option(stored);
        if (language == nullptr) {
            return stored;
        }
        return localize_key(loc, language->label_key, language->fallback_label);
    }
    }
    return std::string();
}

// ---- Audio mapping --------------------------------------------------------

VolumeChannel volume_channel_for_setting(SettingId id)
{
    switch (id) {
    case SettingId::VolumeMaster: return VolumeChannel::Master;
    case SettingId::VolumeBgm: return VolumeChannel::Bgm;
    case SettingId::VolumeSe: return VolumeChannel::Se;
    case SettingId::VolumeVoice: return VolumeChannel::Voice;
    default: return VolumeChannel::None;
    }
}

float volume_percent_to_gain(int percent)
{
    const int clamped = std::clamp(percent, 0, 100);
    return static_cast<float>(clamped) / 100.0f;
}

void apply_volume_settings_to_mixer(const dg::save::GameUserSettings& settings,
                                    dg::audio::Mixer& mixer)
{
    using dg::audio::BusId;
    mixer.setBusVolume(BusId::Master, volume_percent_to_gain(settings.sound_volume_master));
    mixer.setBusVolume(BusId::BGM, volume_percent_to_gain(settings.sound_volume_bgm));
    mixer.setBusVolume(BusId::SFX, volume_percent_to_gain(settings.sound_volume_se));
    mixer.setBusVolume(BusId::Voice, volume_percent_to_gain(settings.sound_volume_voice));
}

// ---- PS4 policy metadata --------------------------------------------------

const std::vector<PcOnlySettingPolicy>& pc_only_setting_policies()
{
    static const std::vector<PcOnlySettingPolicy> policies = {
        {
            "display_quality",
            "Graphics Quality / Display Settings / Resolution / Frame Rate",
            {"quality_index", "window_mode_index", "resolution_size_x", "resolution_size_y",
             "last_user_confirmed_resolution_size_x", "last_user_confirmed_resolution_size_y",
             "frame_rate_index", "preferred_fullscreen_mode", "frame_rate_limit", "use_vsync",
             "use_dynamic_resolution", "borderless_render_resolution"},
            {"qualityIndex", "windowModeIndex", "resolutionSizeX", "resolutionSizeY",
             "lastUserConfirmedResolutionSizeX", "lastUserConfirmedResolutionSizeY",
             "frameRateIndex", "preferredFullscreenMode", "frameRateLimit", "bUseVSync",
             "bUseDynamicResolution", "borderlessRenderResolution"},
            "Fixed by the PS4 system; the settings screen does not display or edit display, "
            "resolution, quality, frame-rate or V-Sync options, and these stored fields are "
            "preserved unchanged on save/reset.",
        },
        {
            "keyboard_layout",
            "Keyboard Layout / Key Bindings",
            {"move_key_preset", "move_key_preset_initialized", "auto_select_layout_keys",
             "key_mappings", "key_swaps"},
            {"moveKeyPreset", "bMoveKeyPresetInitialized", "autoSelectLayoutKeys", "keyMappings",
             "keySwaps"},
            "Keyboard presets and remaps are reserved for the PC build; PS4 play is "
            "controller-only and the settings screen does not edit them. Stored values are "
            "preserved unchanged.",
        },
        {
            "engine_cache",
            "Engine Benchmark and Audio Quality Cache",
            {"last_cpu_benchmark_result", "last_gpu_benchmark_result", "audio_quality_level",
             "bacchus_defaults_applied"},
            {"lastCPUBenchmarkResult", "lastGPUBenchmarkResult", "audioQualityLevel",
             "bBacchusDefaultsApplied"},
            "Engine-only cache/compatibility fields; never exposed in the PS4 settings UI and "
            "preserved unchanged on save/reset.",
        },
    };
    return policies;
}

const SettingsPlatformPolicy& ps4_settings_policy()
{
    static const SettingsPlatformPolicy policy = {
        "ps4",
        "Player-facing gameplay, audio and language settings only; display mode/resolution/"
        "frame rate and keyboard mappings are fixed PC-only fields that are preserved on disk.",
        false,
        false,
        true,
        true,
        true,
        true,
        true,
        true,
        {
            "Display mode, resolution, graphics quality, frame rate, V-Sync and dynamic "
            "resolution are fixed by the PS4 system and are not editable in the settings "
            "screen.",
            "Keyboard presets, key mappings and key swaps are PC-only; PS4 play is "
            "controller-only.",
            "PC-only and engine-cache fields stored in config/settings.sav are preserved "
            "unchanged when the settings screen saves changes or restores defaults.",
            "Editable settings are written through PersistenceService::update_settings, which "
            "copies only the player-facing fields onto the latest on-disk settings, sanitizes "
            "them, and leaves reserved fields intact.",
            "A language change is saved through PersistenceService::set_language, which writes "
            "save/system.sav and mirrors the culture into config/settings.sav.",
            "If config/settings.sav or save/system.sav is corrupt, written by a newer schema or "
            "unreadable, the settings screen refuses to overwrite it, keeps the draft untouched, "
            "shows the refusal message and lets Back close the screen without writing.",
            "Master/BGM/SE/Voice volume settings drive the audio mixer Master/BGM/SFX/Voice "
            "buses (0..100 maps to linear gain 0.0..1.0); the UI bus is left untouched.",
            "Back discards uncommitted draft changes and restores the committed audio volumes; "
            "Confirm opens the Apply settings dialog whose default focus is NO.",
            "The Apply settings dialog traps focus on YES/NO and restores focus to Confirm "
            "when cancelled; apply errors keep the draft and keep the dialog open.",
        },
    };
    return policy;
}

}  // namespace settings_ui
}  // namespace dg
