#include "dg/save/game_user_settings.hpp"

#include <cmath>
#include <cstring>
#include <string>
#include <utility>

#include "dg/save/save_io.hpp"

namespace dg {
namespace save {

bool operator==(const KeyMapping& a, const KeyMapping& b) {
    return a.from_key == b.from_key && a.key_a == b.key_a && a.key_b == b.key_b;
}

bool operator==(const KeySwap& a, const KeySwap& b) {
    return a.key_a == b.key_a && a.key_b == b.key_b;
}

bool operator==(const GameUserSettings& a, const GameUserSettings& b) {
    return a.text_speed_type == b.text_speed_type &&
           a.sound_volume_master == b.sound_volume_master &&
           a.sound_volume_bgm == b.sound_volume_bgm &&
           a.sound_volume_se == b.sound_volume_se &&
           a.sound_volume_voice == b.sound_volume_voice &&
           a.look_sensitivity_mouse == b.look_sensitivity_mouse &&
           a.look_sensitivity_gamepad == b.look_sensitivity_gamepad &&
           a.special_screen_effect == b.special_screen_effect &&
           a.search_field_of_view == b.search_field_of_view &&
           a.search_move_speed_percent == b.search_move_speed_percent &&
           a.invert_look_y_mouse == b.invert_look_y_mouse &&
           a.invert_look_y_gamepad == b.invert_look_y_gamepad &&
           a.move_key_preset == b.move_key_preset &&
           a.borderless_render_resolution == b.borderless_render_resolution &&
           a.dialogue_text_speed_scale == b.dialogue_text_speed_scale &&
           a.dialogue_ignore_user_text_speed == b.dialogue_ignore_user_text_speed &&
           a.bacchus_defaults_applied == b.bacchus_defaults_applied &&
           a.move_key_preset_initialized == b.move_key_preset_initialized &&
           a.key_mappings == b.key_mappings && a.key_swaps == b.key_swaps &&
           a.auto_select_layout_keys == b.auto_select_layout_keys &&
           a.frame_rate_index == b.frame_rate_index &&
           a.window_mode_index == b.window_mode_index && a.quality_index == b.quality_index &&
           a.resolution_size_x == b.resolution_size_x &&
           a.resolution_size_y == b.resolution_size_y &&
           a.last_user_confirmed_resolution_size_x == b.last_user_confirmed_resolution_size_x &&
           a.last_user_confirmed_resolution_size_y == b.last_user_confirmed_resolution_size_y &&
           a.preferred_fullscreen_mode == b.preferred_fullscreen_mode &&
           a.frame_rate_limit == b.frame_rate_limit && a.use_vsync == b.use_vsync &&
           a.audio_quality_level == b.audio_quality_level &&
           a.use_dynamic_resolution == b.use_dynamic_resolution &&
           a.last_cpu_benchmark_result == b.last_cpu_benchmark_result &&
           a.last_gpu_benchmark_result == b.last_gpu_benchmark_result &&
           a.language == b.language;
}

bool operator!=(const GameUserSettings& a, const GameUserSettings& b) { return !(a == b); }

const std::array<const char*, 15>& supported_culture_names() {
    static const std::array<const char*, 15> names = {
        "en", "ja", "zh-Hans", "zh-Hant", "ko", "ru", "fr", "de",
        "es-ES", "es-419", "it", "pt-BR", "pl", "tr", "th"};
    return names;
}

const std::array<const char*, 7>& screen_resolution_names() {
    static const std::array<const char*, 7> names = {
        "480p", "576p", "720p", "900p", "1080p", "1440p", "4K"};
    return names;
}

namespace {

std::string ascii_lower(std::string value) {
    for (char& c : value) {
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
    }
    return value;
}

bool valid_printable(const std::string& value, size_t min_len, size_t max_len) {
    if (value.size() < min_len || value.size() > max_len) return false;
    for (unsigned char c : value) {
        if (c < 0x20 || c == 0x7F) return false;
    }
    return true;
}

double clamp_finite(double value, double lo, double hi, double fallback) {
    if (!std::isfinite(value)) return fallback;
    if (value < lo) return lo;
    if (value > hi) return hi;
    return value;
}

int clamp_int(int value, int lo, int hi) { return value < lo ? lo : (value > hi ? hi : value); }

bool valid_text_speed(const std::string& value) {
    return value == kTextSpeedSlow || value == kTextSpeedNormal ||
           value == kTextSpeedFast || value == kTextSpeedMaximum;
}

bool valid_resolution_name(const std::string& value) {
    for (const char* name : screen_resolution_names()) {
        if (value == name) return true;
    }
    return false;
}

// --- validation helpers ---------------------------------------------------

bool check_int_field(const Json& obj, const char* key, const char* prefix, std::string& error) {
    const Json* value = obj.find(key);
    if (!value) return true;
    if (!value->is_integer()) {
        error = std::string(prefix) + key + " must be an integer";
        return false;
    }
    return true;
}

bool check_number_field(const Json& obj, const char* key, const char* prefix, std::string& error) {
    const Json* value = obj.find(key);
    if (!value) return true;
    if (!value->is_number()) {
        error = std::string(prefix) + key + " must be a number";
        return false;
    }
    return true;
}

bool check_bool_field(const Json& obj, const char* key, const char* prefix, std::string& error) {
    const Json* value = obj.find(key);
    if (!value) return true;
    if (!value->is_bool()) {
        error = std::string(prefix) + key + " must be a boolean";
        return false;
    }
    return true;
}

bool check_string_field(const Json& obj, const char* key, const char* prefix,
                        std::string& error) {
    const Json* value = obj.find(key);
    if (!value) return true;
    if (!value->is_string()) {
        error = std::string(prefix) + key + " must be a string";
        return false;
    }
    return true;
}

bool check_key_array(const Json& obj, const char* key, bool has_from_key, std::string& error) {
    const Json* value = obj.find(key);
    if (!value) return true;
    if (!value->is_array()) {
        error = std::string(key) + " must be an array";
        return false;
    }
    const auto& arr = value->as_array();
    if (arr.size() > kMaxKeyMappingEntries) {
        error = std::string(key) + " exceeds maximum entries (" +
                std::to_string(kMaxKeyMappingEntries) + ")";
        return false;
    }
    for (size_t i = 0; i < arr.size(); ++i) {
        if (!arr[i].is_object()) {
            error = std::string(key) + "[" + std::to_string(i) + "] must be an object";
            return false;
        }
        const std::string prefix = std::string(key) + "[" + std::to_string(i) + "].";
        if (has_from_key && !check_string_field(arr[i], "fromKey", prefix.c_str(), error)) {
            return false;
        }
        if (!check_string_field(arr[i], "keyA", prefix.c_str(), error)) return false;
        if (!check_string_field(arr[i], "keyB", prefix.c_str(), error)) return false;
    }
    return true;
}

// --- reading helpers ------------------------------------------------------

bool read_int_field(const Json::Object& obj, const char* key, int& out, std::string& error) {
    auto it = obj.find(key);
    if (it == obj.end()) return true;
    if (!it->second.is_integer()) {
        error = std::string(key) + " must be an integer";
        return false;
    }
    int64_t value = it->second.as_int();
    if (value < -1000000000) value = -1000000000;
    if (value > 1000000000) value = 1000000000;
    out = static_cast<int>(value);
    return true;
}

bool read_number_field(const Json::Object& obj, const char* key, double& out,
                       std::string& error) {
    auto it = obj.find(key);
    if (it == obj.end()) return true;
    if (!it->second.is_number()) {
        error = std::string(key) + " must be a number";
        return false;
    }
    out = it->second.as_double();
    return true;
}

bool read_bool_field(const Json::Object& obj, const char* key, bool& out, std::string& error) {
    auto it = obj.find(key);
    if (it == obj.end()) return true;
    if (!it->second.is_bool()) {
        error = std::string(key) + " must be a boolean";
        return false;
    }
    out = it->second.as_bool();
    return true;
}

bool read_string_field(const Json::Object& obj, const char* key, std::string& out,
                       std::string& error) {
    auto it = obj.find(key);
    if (it == obj.end()) return true;
    if (!it->second.is_string()) {
        error = std::string(key) + " must be a string";
        return false;
    }
    out = it->second.as_string();
    return true;
}

bool read_key_array(const Json::Object& obj, const char* key, bool has_from_key,
                    std::vector<KeyMapping>& mappings, std::vector<KeySwap>& swaps,
                    std::string& error) {
    auto it = obj.find(key);
    if (it == obj.end()) return true;
    if (!it->second.is_array()) {
        error = std::string(key) + " must be an array";
        return false;
    }
    const auto& arr = it->second.as_array();
    if (arr.size() > kMaxKeyMappingEntries) {
        error = std::string(key) + " exceeds maximum entries (" +
                std::to_string(kMaxKeyMappingEntries) + ")";
        return false;
    }
    for (size_t i = 0; i < arr.size(); ++i) {
        if (!arr[i].is_object()) {
            error = std::string(key) + "[" + std::to_string(i) + "] must be an object";
            return false;
        }
        const auto& item = arr[i].as_object();
        std::string from_key;
        std::string key_a;
        std::string key_b;
        const std::string prefix = std::string(key) + "[" + std::to_string(i) + "].";
        if (has_from_key) {
            auto fk = item.find("fromKey");
            if (fk != item.end()) {
                if (!fk->second.is_string()) {
                    error = prefix + "fromKey must be a string";
                    return false;
                }
                from_key = fk->second.as_string();
            }
        }
        auto ka = item.find("keyA");
        if (ka != item.end()) {
            if (!ka->second.is_string()) {
                error = prefix + "keyA must be a string";
                return false;
            }
            key_a = ka->second.as_string();
        }
        auto kb = item.find("keyB");
        if (kb != item.end()) {
            if (!kb->second.is_string()) {
                error = prefix + "keyB must be a string";
                return false;
            }
            key_b = kb->second.as_string();
        }
        if (has_from_key) {
            KeyMapping mapping;
            mapping.from_key = from_key;
            mapping.key_a = key_a;
            mapping.key_b = key_b;
            mappings.push_back(std::move(mapping));
        } else {
            KeySwap swap;
            swap.key_a = key_a;
            swap.key_b = key_b;
            swaps.push_back(std::move(swap));
        }
    }
    return true;
}

bool has_dgrs_magic(const std::string& bytes) {
    return bytes.size() >= 4 && std::memcmp(bytes.data(), kDgrsMagic, 4) == 0;
}

}  // namespace

std::string canonical_culture_name(const std::string& value) {
    const std::string lower = ascii_lower(value);
    for (const char* name : supported_culture_names()) {
        if (lower == ascii_lower(name)) return std::string(name);
    }
    return std::string();
}

bool is_supported_culture_name(const std::string& value) {
    for (const char* name : supported_culture_names()) {
        if (value == name) return true;
    }
    return false;
}

GameUserSettings default_game_user_settings() { return GameUserSettings{}; }

void sanitize_game_user_settings(GameUserSettings& s) {
    if (!valid_text_speed(s.text_speed_type)) s.text_speed_type = kTextSpeedNormal;
    s.sound_volume_master = clamp_int(s.sound_volume_master, 0, 100);
    s.sound_volume_bgm = clamp_int(s.sound_volume_bgm, 0, 100);
    s.sound_volume_se = clamp_int(s.sound_volume_se, 0, 100);
    s.sound_volume_voice = clamp_int(s.sound_volume_voice, 0, 100);
    s.look_sensitivity_mouse = clamp_finite(s.look_sensitivity_mouse, 0.1, 5.0, 1.0);
    s.look_sensitivity_gamepad = clamp_finite(s.look_sensitivity_gamepad, 0.1, 5.0, 1.0);
    s.search_field_of_view = clamp_finite(s.search_field_of_view, 60.0, 120.0, 90.0);
    s.search_move_speed_percent =
        clamp_finite(s.search_move_speed_percent, 10.0, 200.0, 100.0);
    s.move_key_preset = clamp_int(s.move_key_preset, 0, 1024);
    if (!valid_resolution_name(s.borderless_render_resolution)) {
        s.borderless_render_resolution = kResolution1080p;
    }
    s.dialogue_text_speed_scale = clamp_finite(s.dialogue_text_speed_scale, 0.5, 2.0, 1.0);

    auto sanitize_keys = [](std::vector<KeyMapping>& mappings, std::vector<KeySwap>& swaps) {
        std::vector<KeyMapping> clean_mappings;
        for (auto& m : mappings) {
            if (!valid_printable(m.from_key, 0, kMaxKeyFieldLength)) m.from_key.clear();
            if (!valid_printable(m.key_a, 0, kMaxKeyFieldLength)) m.key_a.clear();
            if (!valid_printable(m.key_b, 0, kMaxKeyFieldLength)) m.key_b.clear();
            if (m.from_key.empty() && m.key_a.empty() && m.key_b.empty()) continue;
            if (clean_mappings.size() < kMaxKeyMappingEntries) clean_mappings.push_back(m);
        }
        mappings = std::move(clean_mappings);
        std::vector<KeySwap> clean_swaps;
        for (auto& sw : swaps) {
            if (!valid_printable(sw.key_a, 0, kMaxKeyFieldLength)) sw.key_a.clear();
            if (!valid_printable(sw.key_b, 0, kMaxKeyFieldLength)) sw.key_b.clear();
            if (sw.key_a.empty() && sw.key_b.empty()) continue;
            if (clean_swaps.size() < kMaxKeyMappingEntries) clean_swaps.push_back(sw);
        }
        swaps = std::move(clean_swaps);
    };
    sanitize_keys(s.key_mappings, s.key_swaps);

    s.frame_rate_index = clamp_int(s.frame_rate_index, 0, 64);
    s.window_mode_index = clamp_int(s.window_mode_index, 0, 64);
    s.quality_index = clamp_int(s.quality_index, 0, 3);

    s.resolution_size_x = clamp_int(s.resolution_size_x, 640, 7680);
    s.resolution_size_y = clamp_int(s.resolution_size_y, 360, 4320);
    s.last_user_confirmed_resolution_size_x =
        clamp_int(s.last_user_confirmed_resolution_size_x, 640, 7680);
    s.last_user_confirmed_resolution_size_y =
        clamp_int(s.last_user_confirmed_resolution_size_y, 360, 4320);
    s.preferred_fullscreen_mode = clamp_int(s.preferred_fullscreen_mode, 0, 2);
    s.frame_rate_limit = clamp_finite(s.frame_rate_limit, 0.0, 1000.0, 0.0);
    s.audio_quality_level = clamp_int(s.audio_quality_level, 0, 10);
    s.last_cpu_benchmark_result =
        clamp_finite(s.last_cpu_benchmark_result, -1.0e9, 1.0e9, 0.0);
    s.last_gpu_benchmark_result =
        clamp_finite(s.last_gpu_benchmark_result, -1.0e9, 1.0e9, 0.0);

    const std::string canonical = canonical_culture_name(s.language);
    s.language = canonical.empty() ? std::string("en") : canonical;
}

bool validate_game_user_settings_payload(const Json& payload, std::string& error) {
    if (!payload.is_object()) {
        error = "settings payload must be a JSON object";
        return false;
    }
    const char* p = "";
    if (!check_string_field(payload, "textSpeedType", p, error) ||
        !check_int_field(payload, "soundVolumeMaster", p, error) ||
        !check_int_field(payload, "soundVolumeBGM", p, error) ||
        !check_int_field(payload, "soundVolumeSE", p, error) ||
        !check_int_field(payload, "soundVolumeVoice", p, error) ||
        !check_number_field(payload, "lookSensitivityMouse", p, error) ||
        !check_number_field(payload, "lookSensitivityGamepad", p, error) ||
        !check_bool_field(payload, "bSpecialScreenEffect", p, error) ||
        !check_number_field(payload, "searchFieldOfView", p, error) ||
        !check_number_field(payload, "searchMoveSpeedPercent", p, error) ||
        !check_bool_field(payload, "bInvertLookYMouse", p, error) ||
        !check_bool_field(payload, "bInvertLookYGamepad", p, error) ||
        !check_int_field(payload, "moveKeyPreset", p, error) ||
        !check_string_field(payload, "borderlessRenderResolution", p, error) ||
        !check_number_field(payload, "dialogueTextSpeedScale", p, error) ||
        !check_bool_field(payload, "bDialogueIgnoreUserTextSpeed", p, error) ||
        !check_bool_field(payload, "bBacchusDefaultsApplied", p, error) ||
        !check_bool_field(payload, "bMoveKeyPresetInitialized", p, error) ||
        !check_key_array(payload, "keyMappings", true, error) ||
        !check_key_array(payload, "keySwaps", false, error) ||
        !check_bool_field(payload, "autoSelectLayoutKeys", p, error) ||
        !check_int_field(payload, "frameRateIndex", p, error) ||
        !check_int_field(payload, "windowModeIndex", p, error) ||
        !check_int_field(payload, "qualityIndex", p, error) ||
        !check_int_field(payload, "resolutionSizeX", p, error) ||
        !check_int_field(payload, "resolutionSizeY", p, error) ||
        !check_int_field(payload, "lastUserConfirmedResolutionSizeX", p, error) ||
        !check_int_field(payload, "lastUserConfirmedResolutionSizeY", p, error) ||
        !check_int_field(payload, "preferredFullscreenMode", p, error) ||
        !check_number_field(payload, "frameRateLimit", p, error) ||
        !check_bool_field(payload, "bUseVSync", p, error) ||
        !check_int_field(payload, "audioQualityLevel", p, error) ||
        !check_bool_field(payload, "bUseDynamicResolution", p, error) ||
        !check_number_field(payload, "lastCPUBenchmarkResult", p, error) ||
        !check_number_field(payload, "lastGPUBenchmarkResult", p, error) ||
        !check_string_field(payload, "language", p, error)) {
        return false;
    }
    return true;
}

Json game_user_settings_to_json(const GameUserSettings& settings) {
    GameUserSettings s = settings;
    sanitize_game_user_settings(s);

    Json root = Json::object();
    root.set("textSpeedType", s.text_speed_type);
    root.set("soundVolumeMaster", s.sound_volume_master);
    root.set("soundVolumeBGM", s.sound_volume_bgm);
    root.set("soundVolumeSE", s.sound_volume_se);
    root.set("soundVolumeVoice", s.sound_volume_voice);
    root.set("lookSensitivityMouse", s.look_sensitivity_mouse);
    root.set("lookSensitivityGamepad", s.look_sensitivity_gamepad);
    root.set("bSpecialScreenEffect", s.special_screen_effect);
    root.set("searchFieldOfView", s.search_field_of_view);
    root.set("searchMoveSpeedPercent", s.search_move_speed_percent);
    root.set("bInvertLookYMouse", s.invert_look_y_mouse);
    root.set("bInvertLookYGamepad", s.invert_look_y_gamepad);
    root.set("moveKeyPreset", s.move_key_preset);
    root.set("borderlessRenderResolution", s.borderless_render_resolution);
    root.set("dialogueTextSpeedScale", s.dialogue_text_speed_scale);
    root.set("bDialogueIgnoreUserTextSpeed", s.dialogue_ignore_user_text_speed);
    root.set("bBacchusDefaultsApplied", s.bacchus_defaults_applied);
    root.set("bMoveKeyPresetInitialized", s.move_key_preset_initialized);

    Json mappings = Json::array();
    for (const auto& m : s.key_mappings) {
        Json item = Json::object();
        item.set("fromKey", m.from_key);
        item.set("keyA", m.key_a);
        item.set("keyB", m.key_b);
        mappings.push(std::move(item));
    }
    root.set("keyMappings", std::move(mappings));
    Json swaps = Json::array();
    for (const auto& sw : s.key_swaps) {
        Json item = Json::object();
        item.set("keyA", sw.key_a);
        item.set("keyB", sw.key_b);
        swaps.push(std::move(item));
    }
    root.set("keySwaps", std::move(swaps));
    root.set("autoSelectLayoutKeys", s.auto_select_layout_keys);

    root.set("frameRateIndex", s.frame_rate_index);
    root.set("windowModeIndex", s.window_mode_index);
    root.set("qualityIndex", s.quality_index);

    root.set("resolutionSizeX", s.resolution_size_x);
    root.set("resolutionSizeY", s.resolution_size_y);
    root.set("lastUserConfirmedResolutionSizeX", s.last_user_confirmed_resolution_size_x);
    root.set("lastUserConfirmedResolutionSizeY", s.last_user_confirmed_resolution_size_y);
    root.set("preferredFullscreenMode", s.preferred_fullscreen_mode);
    root.set("frameRateLimit", s.frame_rate_limit);
    root.set("bUseVSync", s.use_vsync);
    root.set("audioQualityLevel", s.audio_quality_level);
    root.set("bUseDynamicResolution", s.use_dynamic_resolution);
    root.set("lastCPUBenchmarkResult", s.last_cpu_benchmark_result);
    root.set("lastGPUBenchmarkResult", s.last_gpu_benchmark_result);
    root.set("language", s.language);
    return root;
}

Result<GameUserSettings> game_user_settings_from_json(const Json& payload) {
    if (!payload.is_object()) {
        return Result<GameUserSettings>::failure(ErrorCode::ValidationFailed,
                                                 "settings payload must be a JSON object");
    }
    GameUserSettings s = default_game_user_settings();
    const auto& o = payload.as_object();
    std::string error;
    if (!read_string_field(o, "textSpeedType", s.text_speed_type, error) ||
        !read_int_field(o, "soundVolumeMaster", s.sound_volume_master, error) ||
        !read_int_field(o, "soundVolumeBGM", s.sound_volume_bgm, error) ||
        !read_int_field(o, "soundVolumeSE", s.sound_volume_se, error) ||
        !read_int_field(o, "soundVolumeVoice", s.sound_volume_voice, error) ||
        !read_number_field(o, "lookSensitivityMouse", s.look_sensitivity_mouse, error) ||
        !read_number_field(o, "lookSensitivityGamepad", s.look_sensitivity_gamepad, error) ||
        !read_bool_field(o, "bSpecialScreenEffect", s.special_screen_effect, error) ||
        !read_number_field(o, "searchFieldOfView", s.search_field_of_view, error) ||
        !read_number_field(o, "searchMoveSpeedPercent", s.search_move_speed_percent, error) ||
        !read_bool_field(o, "bInvertLookYMouse", s.invert_look_y_mouse, error) ||
        !read_bool_field(o, "bInvertLookYGamepad", s.invert_look_y_gamepad, error) ||
        !read_int_field(o, "moveKeyPreset", s.move_key_preset, error) ||
        !read_string_field(o, "borderlessRenderResolution", s.borderless_render_resolution,
                           error) ||
        !read_number_field(o, "dialogueTextSpeedScale", s.dialogue_text_speed_scale, error) ||
        !read_bool_field(o, "bDialogueIgnoreUserTextSpeed", s.dialogue_ignore_user_text_speed,
                         error) ||
        !read_bool_field(o, "bBacchusDefaultsApplied", s.bacchus_defaults_applied, error) ||
        !read_bool_field(o, "bMoveKeyPresetInitialized", s.move_key_preset_initialized,
                         error) ||
        !read_key_array(o, "keyMappings", true, s.key_mappings, s.key_swaps, error) ||
        !read_key_array(o, "keySwaps", false, s.key_mappings, s.key_swaps, error) ||
        !read_bool_field(o, "autoSelectLayoutKeys", s.auto_select_layout_keys, error) ||
        !read_int_field(o, "frameRateIndex", s.frame_rate_index, error) ||
        !read_int_field(o, "windowModeIndex", s.window_mode_index, error) ||
        !read_int_field(o, "qualityIndex", s.quality_index, error) ||
        !read_int_field(o, "resolutionSizeX", s.resolution_size_x, error) ||
        !read_int_field(o, "resolutionSizeY", s.resolution_size_y, error) ||
        !read_int_field(o, "lastUserConfirmedResolutionSizeX",
                        s.last_user_confirmed_resolution_size_x, error) ||
        !read_int_field(o, "lastUserConfirmedResolutionSizeY",
                        s.last_user_confirmed_resolution_size_y, error) ||
        !read_int_field(o, "preferredFullscreenMode", s.preferred_fullscreen_mode, error) ||
        !read_number_field(o, "frameRateLimit", s.frame_rate_limit, error) ||
        !read_bool_field(o, "bUseVSync", s.use_vsync, error) ||
        !read_int_field(o, "audioQualityLevel", s.audio_quality_level, error) ||
        !read_bool_field(o, "bUseDynamicResolution", s.use_dynamic_resolution, error) ||
        !read_number_field(o, "lastCPUBenchmarkResult", s.last_cpu_benchmark_result, error) ||
        !read_number_field(o, "lastGPUBenchmarkResult", s.last_gpu_benchmark_result, error) ||
        !read_string_field(o, "language", s.language, error)) {
        return Result<GameUserSettings>::failure(ErrorCode::ValidationFailed, error);
    }
    sanitize_game_user_settings(s);
    return Result<GameUserSettings>::success(s);
}

namespace {

int volume_percent(double value) {
    if (!std::isfinite(value)) return 100;
    if (value < 0.0) value = 0.0;
    if (value > 1.0) value = 1.0;
    return static_cast<int>(std::lround(value * 100.0));
}

std::string text_speed_type_from_legacy_scale(double scale) {
    if (!std::isfinite(scale)) return kTextSpeedNormal;
    if (scale < 0.75) return kTextSpeedSlow;
    if (scale <= 1.25) return kTextSpeedNormal;
    if (scale <= 1.75) return kTextSpeedFast;
    return kTextSpeedMaximum;
}

}  // namespace

GameUserSettings game_user_settings_from_legacy_v1(const Settings& legacy) {
    Settings s = legacy;
    sanitize_settings(s);
    GameUserSettings out = default_game_user_settings();

    out.sound_volume_master = volume_percent(s.audio.master_volume);
    out.sound_volume_bgm = volume_percent(s.audio.bgm_volume);
    out.sound_volume_se = volume_percent(s.audio.se_volume);
    out.sound_volume_voice = volume_percent(s.audio.voice_volume);

    out.text_speed_type = text_speed_type_from_legacy_scale(s.language.text_speed);
    out.dialogue_text_speed_scale = s.language.text_speed;

    out.look_sensitivity_mouse = s.input.mouse_sensitivity;
    out.look_sensitivity_gamepad = s.input.gamepad_sensitivity;
    out.invert_look_y_mouse = s.input.invert_y;
    out.invert_look_y_gamepad = s.input.invert_y;

    const std::string culture = canonical_culture_name(s.language.language);
    out.language = culture.empty() ? std::string("en") : culture;

    out.resolution_size_x = s.display.width;
    out.resolution_size_y = s.display.height;
    out.last_user_confirmed_resolution_size_x = s.display.width;
    out.last_user_confirmed_resolution_size_y = s.display.height;
    out.preferred_fullscreen_mode = s.display.fullscreen ? 0 : 2;
    out.use_vsync = s.display.vsync;
    return out;
}

bool migrate_legacy_settings_payload(Json& payload, std::string& error) {
    auto legacy = settings_from_json(payload);
    if (!legacy.ok()) {
        error = "legacy settings v1 payload invalid: " + legacy.error().message;
        return false;
    }
    const GameUserSettings migrated = game_user_settings_from_legacy_v1(legacy.value());
    payload = game_user_settings_to_json(migrated);
    return true;
}

DgrsCodec make_game_user_settings_codec() {
    DgrsCodec codec("settings", kGameUserSettingsSchemaVersion,
                    &validate_game_user_settings_payload);
    codec.register_migration(kLegacySettingsSchemaVersion, &migrate_legacy_settings_payload);
    return codec;
}

GameUserSettingsStore::GameUserSettingsStore(std::string path, StoreOptions options)
    : store_(make_game_user_settings_codec(), std::move(path), options), options_(options) {}

GameUserSettingsLoadOutcome GameUserSettingsStore::load() const {
    GameUserSettingsLoadOutcome out;
    out.settings = default_game_user_settings();
    out.used_defaults = true;
    const std::string& primary = store_.primary_path();

    // Upgrade path for a legacy d09 FNV JSON envelope at the DGRS path.
    if (path_exists(primary)) {
        FileReadResult raw = read_file(primary, options_.max_file_bytes);
        if (raw.ok() && !has_dgrs_magic(raw.bytes)) {
            auto legacy = decode_envelope(raw.bytes);
            if (legacy.ok() && legacy.value().kind == "settings") {
                const int version = legacy.value().version;
                if (version > kGameUserSettingsSchemaVersion) {
                    out.status = LoadStatus::UnsupportedNewerVersion;
                    out.error = ErrorCode::UnsupportedVersion;
                    out.detail = "legacy settings envelope version " +
                                 std::to_string(version) +
                                 " is newer than supported version " +
                                 std::to_string(kGameUserSettingsSchemaVersion) +
                                 " (file left untouched)";
                    return out;
                }
                Json framed = legacy.value().payload;
                framed.set("schemaVersion", version);
                auto encoded_legacy = encode_dgrs(framed, false);
                if (encoded_legacy.ok()) {
                    auto migrated = store_.codec().decode(encoded_legacy.value());
                    if (migrated.ok()) {
                        auto parsed = game_user_settings_from_json(migrated.value());
                        auto reencoded =
                            store_.codec().encode(migrated.value(), options_.pretty);
                        if (parsed.ok() && reencoded.ok()) {
                            std::string detail = "migrated legacy d09 settings envelope v" +
                                                 std::to_string(version) +
                                                 " to DGRS schema v" +
                                                 std::to_string(kGameUserSettingsSchemaVersion);
                            if (options_.enable_backup) {
                                auto bak = atomic_write_file(primary + ".bak", raw.bytes);
                                if (!bak.ok()) {
                                    out.status = LoadStatus::IoFailure;
                                    out.error = ErrorCode::IoError;
                                    out.detail =
                                        "legacy settings migration backup failed: " +
                                        bak.error().message;
                                    return out;
                                }
                                detail += "; legacy file rotated to .bak";
                            }
                            auto written = atomic_write_file(primary, reencoded.value());
                            if (!written.ok()) {
                                out.status = LoadStatus::IoFailure;
                                out.error = ErrorCode::IoError;
                                out.detail = "legacy settings migration write failed: " +
                                             written.error().message;
                                return out;
                            }
                            out.settings = parsed.take();
                            out.status = LoadStatus::Loaded;
                            out.error = ErrorCode::Ok;
                            out.used_defaults = false;
                            out.detail = detail;
                            return out;
                        }
                    }
                }
                // Invalid legacy payload falls through to DGRS load, which
                // quarantines the unreadable primary and tries the backup.
            }
        }
    }

    LoadOutcome raw = store_.load(game_user_settings_to_json(out.settings));
    out.status = raw.status;
    out.error = raw.error;
    out.detail = raw.detail;
    out.used_defaults = raw.used_defaults;

    auto parsed = game_user_settings_from_json(raw.payload);
    if (parsed.ok()) {
        out.settings = parsed.take();
    } else {
        out.settings = default_game_user_settings();
        out.used_defaults = true;
        out.error = parsed.error().code;
        out.status = LoadStatus::DefaultsAfterCorruption;
        out.detail += "; settings decode failed: " + parsed.error().message;
    }
    return out;
}

Result<void> GameUserSettingsStore::save(const GameUserSettings& settings) const {
    GameUserSettings sanitized = settings;
    sanitize_game_user_settings(sanitized);
    return store_.save(game_user_settings_to_json(sanitized));
}

}  // namespace save
}  // namespace dg
