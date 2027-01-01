#include "dg/save/settings.hpp"

#include <cmath>
#include <string>
#include <utility>

namespace dg {
namespace save {

bool operator==(const AudioSettings& a, const AudioSettings& b) {
    return a.master_volume == b.master_volume && a.bgm_volume == b.bgm_volume &&
           a.se_volume == b.se_volume && a.voice_volume == b.voice_volume &&
           a.muted == b.muted;
}

bool operator==(const DisplaySettings& a, const DisplaySettings& b) {
    return a.width == b.width && a.height == b.height && a.fullscreen == b.fullscreen &&
           a.vsync == b.vsync && a.brightness == b.brightness && a.ui_scale == b.ui_scale;
}

bool operator==(const InputSettings& a, const InputSettings& b) {
    return a.mouse_sensitivity == b.mouse_sensitivity &&
           a.gamepad_sensitivity == b.gamepad_sensitivity && a.invert_y == b.invert_y &&
           a.vibration == b.vibration && a.layout == b.layout && a.remaps == b.remaps;
}

bool operator==(const LanguageSettings& a, const LanguageSettings& b) {
    return a.language == b.language && a.subtitles == b.subtitles &&
           a.text_speed == b.text_speed;
}

bool operator==(const Settings& a, const Settings& b) {
    return a.audio == b.audio && a.display == b.display && a.input == b.input &&
           a.language == b.language;
}

bool operator!=(const Settings& a, const Settings& b) { return !(a == b); }

Settings default_settings() { return Settings{}; }

namespace {

double clamp_finite(double value, double lo, double hi, double fallback) {
    if (!std::isfinite(value)) return fallback;
    if (value < lo) return lo;
    if (value > hi) return hi;
    return value;
}

bool valid_printable(const std::string& value, size_t min_len, size_t max_len) {
    if (value.size() < min_len || value.size() > max_len) return false;
    for (unsigned char c : value) {
        if (c < 0x20 || c == 0x7F) return false;
    }
    return true;
}

std::string normalize_language(std::string value) {
    for (char& c : value) {
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
    }
    if (value.size() < 2 || value.size() > 16) return "en";
    if (!(value[0] >= 'a' && value[0] <= 'z')) return "en";
    if (value.back() == '-') return "en";
    char prev = '\0';
    for (char c : value) {
        bool ok = (c >= 'a' && c <= 'z') || (c >= '0' && c <= '9') || c == '-';
        if (!ok) return "en";
        if (c == '-' && prev == '-') return "en";
        prev = c;
    }
    return value;
}

bool check_category(const Json& payload, const char* name, std::string& error) {
    const Json* value = payload.find(name);
    if (!value) return true;
    if (!value->is_object()) {
        error = std::string(name) + " must be an object";
        return false;
    }
    return true;
}

bool check_number(const Json& obj, const char* category, const char* key, std::string& error) {
    const Json* value = obj.find(key);
    if (!value) return true;
    if (!value->is_number()) {
        error = std::string(category) + "." + key + " must be a number";
        return false;
    }
    return true;
}

bool check_bool(const Json& obj, const char* category, const char* key, std::string& error) {
    const Json* value = obj.find(key);
    if (!value) return true;
    if (!value->is_bool()) {
        error = std::string(category) + "." + key + " must be a boolean";
        return false;
    }
    return true;
}

bool check_string(const Json& obj, const char* category, const char* key, std::string& error) {
    const Json* value = obj.find(key);
    if (!value) return true;
    if (!value->is_string()) {
        error = std::string(category) + "." + key + " must be a string";
        return false;
    }
    return true;
}

bool read_number(const Json::Object& obj, const char* category, const char* key, double& out,
                 std::string& error) {
    auto it = obj.find(key);
    if (it == obj.end()) return true;
    if (!it->second.is_number()) {
        error = std::string(category) + "." + key + " must be a number";
        return false;
    }
    out = it->second.as_double();
    return true;
}

bool read_bool(const Json::Object& obj, const char* category, const char* key, bool& out,
               std::string& error) {
    auto it = obj.find(key);
    if (it == obj.end()) return true;
    if (!it->second.is_bool()) {
        error = std::string(category) + "." + key + " must be a boolean";
        return false;
    }
    out = it->second.as_bool();
    return true;
}

bool read_string(const Json::Object& obj, const char* category, const char* key,
                 std::string& out, std::string& error) {
    auto it = obj.find(key);
    if (it == obj.end()) return true;
    if (!it->second.is_string()) {
        error = std::string(category) + "." + key + " must be a string";
        return false;
    }
    out = it->second.as_string();
    return true;
}

bool read_int(const Json::Object& obj, const char* category, const char* key, int& out,
              std::string& error) {
    auto it = obj.find(key);
    if (it == obj.end()) return true;
    if (!it->second.is_integer()) {
        error = std::string(category) + "." + key + " must be an integer";
        return false;
    }
    int64_t value = it->second.as_int();
    if (value < -1000000) value = -1000000;
    if (value > 1000000) value = 1000000;
    out = static_cast<int>(value);
    return true;
}

}  // namespace

void sanitize_settings(Settings& s) {
    s.audio.master_volume = clamp_finite(s.audio.master_volume, 0.0, 1.0, 1.0);
    s.audio.bgm_volume = clamp_finite(s.audio.bgm_volume, 0.0, 1.0, 0.8);
    s.audio.se_volume = clamp_finite(s.audio.se_volume, 0.0, 1.0, 0.8);
    s.audio.voice_volume = clamp_finite(s.audio.voice_volume, 0.0, 1.0, 0.9);

    if (s.display.width < 640) s.display.width = 640;
    if (s.display.width > 7680) s.display.width = 7680;
    if (s.display.height < 360) s.display.height = 360;
    if (s.display.height > 4320) s.display.height = 4320;
    s.display.brightness = clamp_finite(s.display.brightness, 0.5, 2.0, 1.0);
    s.display.ui_scale = clamp_finite(s.display.ui_scale, 0.5, 2.0, 1.0);

    s.input.mouse_sensitivity = clamp_finite(s.input.mouse_sensitivity, 0.1, 5.0, 1.0);
    s.input.gamepad_sensitivity = clamp_finite(s.input.gamepad_sensitivity, 0.1, 5.0, 1.0);
    if (!valid_printable(s.input.layout, 1, 64)) s.input.layout = "default";
    for (auto it = s.input.remaps.begin(); it != s.input.remaps.end();) {
        if (!valid_printable(it->first, 1, 128) || !valid_printable(it->second, 1, 128)) {
            it = s.input.remaps.erase(it);
        } else {
            ++it;
        }
    }
    while (s.input.remaps.size() > 256) {
        s.input.remaps.erase(s.input.remaps.begin());
    }

    s.language.language = normalize_language(s.language.language);
    s.language.text_speed = clamp_finite(s.language.text_speed, 0.5, 2.0, 1.0);
}

bool validate_settings_payload(const Json& payload, std::string& error) {
    if (!payload.is_object()) {
        error = "settings payload must be a JSON object";
        return false;
    }
    if (!check_category(payload, "audio", error) ||
        !check_category(payload, "display", error) ||
        !check_category(payload, "input", error) ||
        !check_category(payload, "language", error)) {
        return false;
    }

    if (const Json* audio = payload.find("audio")) {
        if (!check_number(*audio, "audio", "master_volume", error) ||
            !check_number(*audio, "audio", "bgm_volume", error) ||
            !check_number(*audio, "audio", "se_volume", error) ||
            !check_number(*audio, "audio", "voice_volume", error) ||
            !check_bool(*audio, "audio", "muted", error)) {
            return false;
        }
    }
    if (const Json* display = payload.find("display")) {
        if (!check_number(*display, "display", "width", error) ||
            !check_number(*display, "display", "height", error) ||
            !check_bool(*display, "display", "fullscreen", error) ||
            !check_bool(*display, "display", "vsync", error) ||
            !check_number(*display, "display", "brightness", error) ||
            !check_number(*display, "display", "ui_scale", error)) {
            return false;
        }
    }
    if (const Json* input = payload.find("input")) {
        if (!check_number(*input, "input", "mouse_sensitivity", error) ||
            !check_number(*input, "input", "gamepad_sensitivity", error) ||
            !check_bool(*input, "input", "invert_y", error) ||
            !check_bool(*input, "input", "vibration", error) ||
            !check_string(*input, "input", "layout", error)) {
            return false;
        }
        if (const Json* remaps = input->find("remaps")) {
            if (!remaps->is_object()) {
                error = "input.remaps must be an object";
                return false;
            }
            for (const auto& kv : remaps->as_object()) {
                if (!kv.second.is_string()) {
                    error = "input.remaps." + kv.first + " must be a string";
                    return false;
                }
            }
        }
    }
    if (const Json* language = payload.find("language")) {
        if (!check_string(*language, "language", "language", error) ||
            !check_bool(*language, "language", "subtitles", error) ||
            !check_number(*language, "language", "text_speed", error)) {
            return false;
        }
    }
    return true;
}

Json settings_to_json(const Settings& settings) {
    Settings s = settings;
    sanitize_settings(s);

    Json audio = Json::object();
    audio.set("master_volume", s.audio.master_volume);
    audio.set("bgm_volume", s.audio.bgm_volume);
    audio.set("se_volume", s.audio.se_volume);
    audio.set("voice_volume", s.audio.voice_volume);
    audio.set("muted", s.audio.muted);

    Json display = Json::object();
    display.set("width", s.display.width);
    display.set("height", s.display.height);
    display.set("fullscreen", s.display.fullscreen);
    display.set("vsync", s.display.vsync);
    display.set("brightness", s.display.brightness);
    display.set("ui_scale", s.display.ui_scale);

    Json remaps = Json::object();
    for (const auto& kv : s.input.remaps) {
        remaps.set(kv.first, kv.second);
    }
    Json input = Json::object();
    input.set("mouse_sensitivity", s.input.mouse_sensitivity);
    input.set("gamepad_sensitivity", s.input.gamepad_sensitivity);
    input.set("invert_y", s.input.invert_y);
    input.set("vibration", s.input.vibration);
    input.set("layout", s.input.layout);
    input.set("remaps", remaps);

    Json language = Json::object();
    language.set("language", s.language.language);
    language.set("subtitles", s.language.subtitles);
    language.set("text_speed", s.language.text_speed);

    Json root = Json::object();
    root.set("audio", audio);
    root.set("display", display);
    root.set("input", input);
    root.set("language", language);
    return root;
}

Result<Settings> settings_from_json(const Json& payload) {
    if (!payload.is_object()) {
        return Result<Settings>::failure(ErrorCode::ValidationFailed,
                                         "settings payload must be a JSON object");
    }
    Settings s = default_settings();
    std::string error;

    if (const Json* audio = payload.find("audio")) {
        if (!audio->is_object()) {
            return Result<Settings>::failure(ErrorCode::ValidationFailed,
                                             "audio must be an object");
        }
        const auto& o = audio->as_object();
        if (!read_number(o, "audio", "master_volume", s.audio.master_volume, error) ||
            !read_number(o, "audio", "bgm_volume", s.audio.bgm_volume, error) ||
            !read_number(o, "audio", "se_volume", s.audio.se_volume, error) ||
            !read_number(o, "audio", "voice_volume", s.audio.voice_volume, error) ||
            !read_bool(o, "audio", "muted", s.audio.muted, error)) {
            return Result<Settings>::failure(ErrorCode::ValidationFailed, error);
        }
    }
    if (const Json* display = payload.find("display")) {
        if (!display->is_object()) {
            return Result<Settings>::failure(ErrorCode::ValidationFailed,
                                             "display must be an object");
        }
        const auto& o = display->as_object();
        if (!read_int(o, "display", "width", s.display.width, error) ||
            !read_int(o, "display", "height", s.display.height, error) ||
            !read_bool(o, "display", "fullscreen", s.display.fullscreen, error) ||
            !read_bool(o, "display", "vsync", s.display.vsync, error) ||
            !read_number(o, "display", "brightness", s.display.brightness, error) ||
            !read_number(o, "display", "ui_scale", s.display.ui_scale, error)) {
            return Result<Settings>::failure(ErrorCode::ValidationFailed, error);
        }
    }
    if (const Json* input = payload.find("input")) {
        if (!input->is_object()) {
            return Result<Settings>::failure(ErrorCode::ValidationFailed,
                                             "input must be an object");
        }
        const auto& o = input->as_object();
        if (!read_number(o, "input", "mouse_sensitivity", s.input.mouse_sensitivity, error) ||
            !read_number(o, "input", "gamepad_sensitivity", s.input.gamepad_sensitivity,
                         error) ||
            !read_bool(o, "input", "invert_y", s.input.invert_y, error) ||
            !read_bool(o, "input", "vibration", s.input.vibration, error) ||
            !read_string(o, "input", "layout", s.input.layout, error)) {
            return Result<Settings>::failure(ErrorCode::ValidationFailed, error);
        }
        if (const Json* remaps = input->find("remaps")) {
            if (!remaps->is_object()) {
                return Result<Settings>::failure(ErrorCode::ValidationFailed,
                                                 "input.remaps must be an object");
            }
            for (const auto& kv : remaps->as_object()) {
                if (!kv.second.is_string()) {
                    return Result<Settings>::failure(
                        ErrorCode::ValidationFailed,
                        "input.remaps." + kv.first + " must be a string");
                }
                s.input.remaps[std::string(kv.first)] = kv.second.as_string();
            }
        }
    }
    if (const Json* language = payload.find("language")) {
        if (!language->is_object()) {
            return Result<Settings>::failure(ErrorCode::ValidationFailed,
                                             "language must be an object");
        }
        const auto& o = language->as_object();
        if (!read_string(o, "language", "language", s.language.language, error) ||
            !read_bool(o, "language", "subtitles", s.language.subtitles, error) ||
            !read_number(o, "language", "text_speed", s.language.text_speed, error)) {
            return Result<Settings>::failure(ErrorCode::ValidationFailed, error);
        }
    }

    sanitize_settings(s);
    return Result<Settings>::success(s);
}

SaveCodec make_settings_codec() {
    return SaveCodec("settings", kSettingsSchemaVersion, &validate_settings_payload);
}

}  // namespace save
}  // namespace dg
