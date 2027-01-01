#include "dg/save/bcs_settings_ini.hpp"

#include <algorithm>
#include <cmath>
#include <cstdio>
#include <cstdlib>
#include <cstring>
#include <limits>
#include <set>
#include <string>
#include <utility>

namespace dg {
namespace save {

namespace {

std::string trim_copy(std::string_view view) {
    size_t begin = 0;
    size_t end = view.size();
    auto is_space = [](char c) { return c == ' ' || c == '\t'; };
    while (begin < end && is_space(view[begin])) ++begin;
    while (end > begin && is_space(view[end - 1])) --end;
    return std::string(view.substr(begin, end - begin));
}

bool contains_newline(std::string_view text) {
    return text.find('\n') != std::string_view::npos ||
           text.find('\r') != std::string_view::npos;
}

struct SectionRange {
    bool found = false;
    size_t header_index = 0;
    size_t end_index = 0;  // one past the last line belonging to the section
};

SectionRange find_section_range(const std::vector<IniLine>& lines,
                                std::string_view section) {
    SectionRange range;
    for (size_t i = 0; i < lines.size(); ++i) {
        if (lines[i].kind != IniLine::Kind::Section || lines[i].name != section) continue;
        range.found = true;
        range.header_index = i;
        range.end_index = lines.size();
        for (size_t j = i + 1; j < lines.size(); ++j) {
            if (lines[j].kind == IniLine::Kind::Section) {
                range.end_index = j;
                break;
            }
        }
        return range;
    }
    return range;
}

bool parse_i32_strict(std::string_view view, int32_t& out) {
    const std::string text = trim_copy(view);
    if (text.empty()) return false;
    size_t i = 0;
    bool negative = false;
    if (text[i] == '+' || text[i] == '-') {
        negative = text[i] == '-';
        ++i;
    }
    if (i >= text.size()) return false;
    int64_t value = 0;
    for (; i < text.size(); ++i) {
        const char c = text[i];
        if (c < '0' || c > '9') return false;
        value = value * 10 + (c - '0');
        if (value > 2147483648LL) return false;
    }
    if (negative) value = -value;
    if (value < std::numeric_limits<int32_t>::min() ||
        value > std::numeric_limits<int32_t>::max()) {
        return false;
    }
    out = static_cast<int32_t>(value);
    return true;
}

bool parse_float_strict(std::string_view view, float& out) {
    const std::string text = trim_copy(view);
    if (text.empty()) return false;
    errno = 0;
    char* end = nullptr;
    const float value = std::strtof(text.c_str(), &end);
    if (end == text.c_str() || end != text.c_str() + text.size() || errno == ERANGE ||
        !std::isfinite(value)) {
        return false;
    }
    out = value;
    return true;
}

bool parse_bool_strict(std::string_view view, bool& out) {
    std::string text = trim_copy(view);
    for (char& c : text) {
        if (c >= 'A' && c <= 'Z') c = static_cast<char>(c - 'A' + 'a');
    }
    if (text == "true" || text == "1") {
        out = true;
        return true;
    }
    if (text == "false" || text == "0") {
        out = false;
        return true;
    }
    return false;
}

void skip_ws(const std::string& s, size_t& i) {
    while (i < s.size() && (s[i] == ' ' || s[i] == '\t')) ++i;
}

bool parse_int_at(const std::string& s, size_t& i, int32_t& out) {
    skip_ws(s, i);
    const size_t start = i;
    if (i < s.size() && (s[i] == '+' || s[i] == '-')) ++i;
    const size_t digit_start = i;
    int64_t value = 0;
    while (i < s.size() && s[i] >= '0' && s[i] <= '9') {
        value = value * 10 + (s[i] - '0');
        if (value > 2147483648LL) return false;
        ++i;
    }
    if (i == digit_start) return false;
    if (s[start] == '-') value = -value;
    if (value < std::numeric_limits<int32_t>::min() ||
        value > std::numeric_limits<int32_t>::max()) {
        return false;
    }
    out = static_cast<int32_t>(value);
    return true;
}

bool parse_int_point_strict(std::string_view view, int32_t& x, int32_t& y) {
    const std::string s = trim_copy(view);
    size_t i = 0;
    skip_ws(s, i);
    if (i >= s.size() || s[i] != '(') return false;
    ++i;
    skip_ws(s, i);
    if (i >= s.size() || (s[i] != 'X' && s[i] != 'x')) return false;
    ++i;
    skip_ws(s, i);
    if (i >= s.size() || s[i] != '=') return false;
    ++i;
    int32_t px = 0;
    if (!parse_int_at(s, i, px)) return false;
    skip_ws(s, i);
    if (i >= s.size() || s[i] != ',') return false;
    ++i;
    skip_ws(s, i);
    if (i >= s.size() || (s[i] != 'Y' && s[i] != 'y')) return false;
    ++i;
    skip_ws(s, i);
    if (i >= s.size() || s[i] != '=') return false;
    ++i;
    int32_t py = 0;
    if (!parse_int_at(s, i, py)) return false;
    skip_ws(s, i);
    if (i >= s.size() || s[i] != ')') return false;
    ++i;
    skip_ws(s, i);
    if (i != s.size()) return false;
    x = px;
    y = py;
    return true;
}

std::string format_float_six(float value) {
    char buffer[64];
    std::snprintf(buffer, sizeof(buffer), "%.6f", static_cast<double>(value));
    return std::string(buffer);
}

std::string format_float_g(float value) {
    char buffer[64];
    std::snprintf(buffer, sizeof(buffer), "%.6g", static_cast<double>(value));
    return std::string(buffer);
}

std::string format_int_point(int32_t x, int32_t y) {
    return "(X=" + std::to_string(x) + ",Y=" + std::to_string(y) + ")";
}

// The 16 BCS_GameUserSettings keys observed in the original Windows INI, in
// observed order.  Returns false for an invalid enum value.
bool build_observed_bcs_values(
    const BcsGameUserSettings& settings,
    std::vector<std::pair<std::string, std::string>>* out) {
    const char* text_speed = bcs_text_speed_ini_value(settings.text_speed_type);
    if (text_speed == nullptr) return false;
    *out = {
        {"TextSpeedType", text_speed},
        {"SoundVolumeMaster", std::to_string(settings.sound_volume_master)},
        {"SoundVolumeBGM", std::to_string(settings.sound_volume_bgm)},
        {"SoundVolumeSE", std::to_string(settings.sound_volume_se)},
        {"SoundVolumeVoice", std::to_string(settings.sound_volume_voice)},
        {"LookSensitivityMouse", std::to_string(settings.look_sensitivity_mouse)},
        {"LookSensitivityGamepad", std::to_string(settings.look_sensitivity_gamepad)},
        {"bSpecialScreenEffect", settings.special_screen_effect ? "True" : "False"},
        {"SearchFieldOfView", std::to_string(settings.search_field_of_view)},
        {"SearchMoveSpeedPercent", std::to_string(settings.search_move_speed_percent)},
        {"bInvertLookYMouse", settings.invert_look_y_mouse ? "True" : "False"},
        {"bInvertLookYGamepad", settings.invert_look_y_gamepad ? "True" : "False"},
        {"MoveKeyPreset", settings.move_key_preset},
        {"BorderlessRenderResolution",
         format_int_point(settings.borderless_render_resolution_x,
                          settings.borderless_render_resolution_y)},
        {"bBacchusDefaultsApplied", settings.bacchus_defaults_applied ? "True" : "False"},
        {"bMoveKeyPresetInitialized",
         settings.move_key_preset_initialized ? "True" : "False"},
    };
    return true;
}

constexpr const char* kEngineUserSettingsSection = "/Script/Engine.GameUserSettings";
constexpr const char* kSubsystemSection = "/Script/Bacchus.BCS_UserSettingsSubsystem";

}  // namespace

Result<IniDocument> IniDocument::parse(std::string_view bytes) {
    IniDocument doc;
    bool newline_detected = false;
    size_t pos = 0;
    size_t line_no = 0;
    while (pos < bytes.size()) {
        const size_t start = pos;
        size_t line_end = std::string_view::npos;
        size_t eol_len = 0;
        while (pos < bytes.size()) {
            const char c = bytes[pos];
            if (c == '\r') {
                line_end = pos;
                eol_len = (pos + 1 < bytes.size() && bytes[pos + 1] == '\n') ? 2u : 1u;
                break;
            }
            if (c == '\n') {
                line_end = pos;
                eol_len = 1;
                break;
            }
            ++pos;
        }
        if (line_end == std::string_view::npos) {
            line_end = bytes.size();
            eol_len = 0;
        }
        std::string raw(bytes.substr(start, line_end - start));
        std::string eol(eol_len != 0 ? bytes.substr(line_end, eol_len) : std::string_view());
        pos = line_end + eol_len;
        ++line_no;
        if (!newline_detected && !eol.empty()) {
            doc.newline = eol;
            newline_detected = true;
        }
        std::string_view content(raw);
        if (line_no == 1 && content.size() >= 3 &&
            static_cast<unsigned char>(content[0]) == 0xEF &&
            static_cast<unsigned char>(content[1]) == 0xBB &&
            static_cast<unsigned char>(content[2]) == 0xBF) {
            content.remove_prefix(3);
        }
        IniLine line;
        line.raw = raw;
        line.eol = eol;
        const std::string trimmed = trim_copy(content);
        if (trimmed.empty()) {
            line.kind = IniLine::Kind::Blank;
        } else if (trimmed[0] == ';' || trimmed[0] == '#') {
            line.kind = IniLine::Kind::Comment;
        } else if (trimmed.front() == '[') {
            if (trimmed.back() != ']') {
                return Result<IniDocument>::failure(
                    ErrorCode::ParseError,
                    "malformed INI section header on line " + std::to_string(line_no));
            }
            const std::string name = trim_copy(
                std::string_view(trimmed).substr(1, trimmed.size() - 2));
            if (name.empty()) {
                return Result<IniDocument>::failure(
                    ErrorCode::ParseError,
                    "empty INI section name on line " + std::to_string(line_no));
            }
            line.kind = IniLine::Kind::Section;
            line.name = name;
        } else {
            const size_t eq = content.find('=');
            if (eq == std::string_view::npos) {
                return Result<IniDocument>::failure(
                    ErrorCode::ParseError,
                    "INI line missing '=' on line " + std::to_string(line_no));
            }
            const std::string key = trim_copy(content.substr(0, eq));
            if (key.empty()) {
                return Result<IniDocument>::failure(
                    ErrorCode::ParseError,
                    "empty INI key on line " + std::to_string(line_no));
            }
            line.kind = IniLine::Kind::KeyValue;
            line.name = key;
            line.value = std::string(content.substr(eq + 1));
        }
        doc.lines.push_back(std::move(line));
    }
    return Result<IniDocument>::success(std::move(doc));
}

std::string IniDocument::serialize() const {
    std::string out;
    size_t reserve = 0;
    for (const IniLine& line : lines) reserve += line.raw.size() + line.eol.size();
    out.reserve(reserve);
    for (const IniLine& line : lines) {
        if (line.dirty) {
            out += line.name;
            out.push_back('=');
            out += line.value;
        } else {
            out += line.raw;
        }
        out += line.eol;
    }
    return out;
}

bool IniDocument::has_section(std::string_view section) const {
    return find_section_range(lines, section).found;
}

size_t IniDocument::section_count() const {
    size_t count = 0;
    for (const IniLine& line : lines) {
        if (line.kind == IniLine::Kind::Section) ++count;
    }
    return count;
}

const IniLine* IniDocument::find(std::string_view section, std::string_view key) const {
    const SectionRange range = find_section_range(lines, section);
    if (!range.found) return nullptr;
    for (size_t i = range.header_index + 1; i < range.end_index; ++i) {
        const IniLine& line = lines[i];
        if (line.kind == IniLine::Kind::KeyValue && line.name == key) return &line;
    }
    return nullptr;
}

std::string IniDocument::get(std::string_view section, std::string_view key,
                             const std::string& default_value) const {
    const IniLine* line = find(section, key);
    return line != nullptr ? line->value : default_value;
}

bool IniDocument::set(std::string_view section, std::string_view key,
                      std::string_view value) {
    if (contains_newline(value)) return false;
    const SectionRange range = find_section_range(lines, section);
    if (!range.found) return false;
    for (size_t i = range.header_index + 1; i < range.end_index; ++i) {
        IniLine& line = lines[i];
        if (line.kind != IniLine::Kind::KeyValue || line.name != key) continue;
        if (line.value == value) return true;  // unchanged: keep raw bytes
        line.value = std::string(value);
        line.dirty = true;
        line.raw = line.name + "=" + line.value;
        return true;
    }
    return false;
}

bool IniDocument::add_key(std::string_view section, std::string_view key,
                          std::string_view value, bool add_section) {
    if (key.empty() || section.empty() || contains_newline(key) || contains_newline(value) ||
        key.find('=') != std::string_view::npos || key.find('[') != std::string_view::npos ||
        key.find(']') != std::string_view::npos) {
        return false;
    }
    SectionRange range = find_section_range(lines, section);
    if (!range.found) {
        if (!add_section) return false;
        // Separate appended sections with a blank line like the original INI.
        if (!lines.empty()) {
            if (lines.back().eol.empty()) lines.back().eol = newline;
            if (lines.back().kind != IniLine::Kind::Blank) {
                IniLine blank;
                blank.kind = IniLine::Kind::Blank;
                blank.raw.clear();
                blank.eol = newline;
                lines.push_back(std::move(blank));
            }
        }
        IniLine header;
        header.kind = IniLine::Kind::Section;
        header.raw = "[" + std::string(section) + "]";
        header.name = std::string(section);
        header.eol = newline;
        lines.push_back(std::move(header));
        range.found = true;
        range.header_index = lines.size() - 1;
        range.end_index = lines.size();
    }
    size_t insert_at = range.header_index + 1;
    for (size_t i = range.header_index + 1; i < range.end_index; ++i) {
        if (lines[i].kind == IniLine::Kind::KeyValue) insert_at = i + 1;
    }
    IniLine line;
    line.kind = IniLine::Kind::KeyValue;
    line.name = std::string(key);
    line.value = std::string(value);
    line.raw = line.name + "=" + line.value;
    line.eol = newline;
    if (insert_at == lines.size()) {
        if (!lines.empty() && lines.back().eol.empty()) {
            lines.back().eol = newline;
            line.eol.clear();
        }
    }
    lines.insert(lines.begin() + static_cast<std::ptrdiff_t>(insert_at), std::move(line));
    return true;
}

std::vector<std::string> IniDocument::keys(std::string_view section) const {
    std::vector<std::string> out;
    const SectionRange range = find_section_range(lines, section);
    if (!range.found) return out;
    for (size_t i = range.header_index + 1; i < range.end_index; ++i) {
        if (lines[i].kind == IniLine::Kind::KeyValue) out.push_back(lines[i].name);
    }
    return out;
}

Result<BcsGameUserSettings> bcs_game_user_settings_from_ini(
    const IniDocument& document, std::vector<std::string>* unknown_keys) {
    if (unknown_keys != nullptr) unknown_keys->clear();
    BcsGameUserSettings settings;
    if (!document.has_section(kBcsGameUserSettingsIniSection)) {
        return Result<BcsGameUserSettings>::success(settings);
    }
    static const std::set<std::string> kKnown = {
        "TextSpeedType", "SoundVolumeMaster", "SoundVolumeBGM", "SoundVolumeSE",
        "SoundVolumeVoice", "LookSensitivityMouse", "LookSensitivityGamepad",
        "bSpecialScreenEffect", "SearchFieldOfView", "SearchMoveSpeedPercent",
        "bInvertLookYMouse", "bInvertLookYGamepad", "MoveKeyPreset",
        "BorderlessRenderResolution", "DialogueTextSpeedScale",
        "bDialogueIgnoreUserTextSpeed", "bBacchusDefaultsApplied",
        "bMoveKeyPresetInitialized"};
    if (unknown_keys != nullptr) {
        for (const std::string& key :
             document.keys(kBcsGameUserSettingsIniSection)) {
            if (kKnown.find(key) == kKnown.end()) unknown_keys->push_back(key);
        }
    }
    const std::string section = kBcsGameUserSettingsIniSection;
    auto fail = [&](const std::string& key, const std::string& detail) {
        return Result<BcsGameUserSettings>::failure(
            ErrorCode::ValidationFailed,
            section + "." + key + ": " + detail + " (value \"" +
                document.get(section, key) + "\")");
    };
    const IniLine* line = nullptr;
    if ((line = document.find(section, "TextSpeedType")) != nullptr) {
        BcsTextSpeedType value = BcsTextSpeedType::Normal;
        if (!parse_bcs_text_speed_ini(trim_copy(line->value), value)) {
            return fail("TextSpeedType", "unknown EBCS_TextSpeedType member");
        }
        settings.text_speed_type = value;
    }
    struct IntField {
        const char* key;
        int32_t BcsGameUserSettings::*member;
    };
    const IntField int_fields[] = {
        {"SoundVolumeMaster", &BcsGameUserSettings::sound_volume_master},
        {"SoundVolumeBGM", &BcsGameUserSettings::sound_volume_bgm},
        {"SoundVolumeSE", &BcsGameUserSettings::sound_volume_se},
        {"SoundVolumeVoice", &BcsGameUserSettings::sound_volume_voice},
        {"LookSensitivityMouse", &BcsGameUserSettings::look_sensitivity_mouse},
        {"LookSensitivityGamepad", &BcsGameUserSettings::look_sensitivity_gamepad},
        {"SearchFieldOfView", &BcsGameUserSettings::search_field_of_view},
        {"SearchMoveSpeedPercent", &BcsGameUserSettings::search_move_speed_percent},
    };
    for (const IntField& field : int_fields) {
        const IniLine* found = document.find(section, field.key);
        if (found == nullptr) continue;
        int32_t value = 0;
        if (!parse_i32_strict(found->value, value)) {
            return fail(field.key, "expected integer");
        }
        settings.*(field.member) = value;
    }
    struct BoolField {
        const char* key;
        bool BcsGameUserSettings::*member;
    };
    const BoolField bool_fields[] = {
        {"bSpecialScreenEffect", &BcsGameUserSettings::special_screen_effect},
        {"bInvertLookYMouse", &BcsGameUserSettings::invert_look_y_mouse},
        {"bInvertLookYGamepad", &BcsGameUserSettings::invert_look_y_gamepad},
        {"bDialogueIgnoreUserTextSpeed",
         &BcsGameUserSettings::dialogue_ignore_user_text_speed},
        {"bBacchusDefaultsApplied", &BcsGameUserSettings::bacchus_defaults_applied},
        {"bMoveKeyPresetInitialized", &BcsGameUserSettings::move_key_preset_initialized},
    };
    for (const BoolField& field : bool_fields) {
        const IniLine* found = document.find(section, field.key);
        if (found == nullptr) continue;
        bool value = false;
        if (!parse_bool_strict(found->value, value)) {
            return fail(field.key, "expected True/False");
        }
        settings.*(field.member) = value;
    }
    if ((line = document.find(section, "MoveKeyPreset")) != nullptr) {
        settings.move_key_preset = trim_copy(line->value);
    }
    if ((line = document.find(section, "BorderlessRenderResolution")) != nullptr) {
        int32_t x = 0;
        int32_t y = 0;
        if (!parse_int_point_strict(line->value, x, y)) {
            return fail("BorderlessRenderResolution", "expected (X=<int>,Y=<int>)");
        }
        settings.borderless_render_resolution_x = x;
        settings.borderless_render_resolution_y = y;
    }
    if ((line = document.find(section, "DialogueTextSpeedScale")) != nullptr) {
        float value = 0.0f;
        if (!parse_float_strict(line->value, value)) {
            return fail("DialogueTextSpeedScale", "expected finite float");
        }
        settings.dialogue_text_speed_scale = value;
    }
    return Result<BcsGameUserSettings>::success(std::move(settings));
}

Result<void> write_fresh_bcs_game_user_settings_ini(
    IniDocument& document, const BcsGameUserSettings& settings,
    const FreshSettingsIniRuntime* runtime) {
    if (!document.lines.empty()) {
        return Result<void>::failure(
            ErrorCode::ValidationFailed,
            "fresh GameUserSettings.ini writer requires an empty document");
    }
    std::vector<std::pair<std::string, std::string>> observed_keys;
    if (!build_observed_bcs_values(settings, &observed_keys)) {
        return Result<void>::failure(ErrorCode::ValidationFailed,
                                     "invalid BcsTextSpeedType value");
    }
    const FreshSettingsIniRuntime rt = runtime != nullptr ? *runtime
                                                          : FreshSettingsIniRuntime{};
    const std::string eol = "\r\n";
    std::vector<IniLine> out;

    auto add_comment = [&](const char* text) {
        IniLine line;
        line.kind = IniLine::Kind::Comment;
        line.raw = text;
        line.eol = eol;
        out.push_back(std::move(line));
    };
    auto add_section = [&](const char* name) {
        IniLine line;
        line.kind = IniLine::Kind::Section;
        line.raw = std::string("[") + name + "]";
        line.name = name;
        line.eol = eol;
        out.push_back(std::move(line));
    };
    auto add_blank = [&]() {
        IniLine line;
        line.kind = IniLine::Kind::Blank;
        line.raw.clear();
        line.eol = eol;
        out.push_back(std::move(line));
    };
    auto add_key = [&](const char* key, const std::string& value) {
        IniLine line;
        line.kind = IniLine::Kind::KeyValue;
        line.name = key;
        line.value = value;
        line.raw = std::string(key) + "=" + value;
        line.eol = eol;
        out.push_back(std::move(line));
    };
    auto finite = [](float value) { return std::isfinite(value); };
    auto text_ok = [](const std::string& value) {
        return !contains_newline(value);
    };

    // Validate runtime values up front so a bad input never produces a
    // partially filled document.
    const char* runtime_error = nullptr;
    const float sg_floats[] = {rt.sg_resolution_quality};
    const float floats6[] = {
        rt.frame_rate_limit,
        rt.dynamic_resolution_frame_target,
        rt.last_recommended_screen_width,
        rt.last_recommended_screen_height,
        rt.last_cpu_benchmark_result,
        rt.last_gpu_benchmark_result,
        rt.last_gpu_benchmark_multiplier,
        rt.hdr_paper_white_nits,
        rt.hdr_ui_luminance_nits,
    };
    for (float value : sg_floats) {
        if (!finite(value)) runtime_error = "non-finite scalability float";
    }
    for (float value : floats6) {
        if (!finite(value)) runtime_error = "non-finite runtime float";
    }
    for (float value : rt.last_cpu_benchmark_steps) {
        if (!finite(value)) runtime_error = "non-finite CPU benchmark step";
    }
    for (float value : rt.last_gpu_benchmark_steps) {
        if (!finite(value)) runtime_error = "non-finite GPU benchmark step";
    }
    if (!text_ok(rt.display_id) || !text_ok(rt.last_user_confirmed_display_id) ||
        !text_ok(rt.last_window_title)) {
        runtime_error = "runtime string contains a newline";
    }
    if (runtime_error != nullptr) {
        return Result<void>::failure(ErrorCode::ValidationFailed, runtime_error);
    }

    add_comment(";METADATA=(Diff=true, UseCommands=true)");

    add_section(kBcsScalabilityGroupsIniSection);
    add_key("sg.ResolutionQuality", format_float_g(rt.sg_resolution_quality));
    add_key("sg.ViewDistanceQuality", std::to_string(rt.sg_view_distance_quality));
    add_key("sg.AntiAliasingQuality", std::to_string(rt.sg_anti_aliasing_quality));
    add_key("sg.ShadowQuality", std::to_string(rt.sg_shadow_quality));
    add_key("sg.GlobalIlluminationQuality",
            std::to_string(rt.sg_global_illumination_quality));
    add_key("sg.ReflectionQuality", std::to_string(rt.sg_reflection_quality));
    add_key("sg.PostProcessQuality", std::to_string(rt.sg_post_process_quality));
    add_key("sg.TextureQuality", std::to_string(rt.sg_texture_quality));
    add_key("sg.EffectsQuality", std::to_string(rt.sg_effects_quality));
    add_key("sg.FoliageQuality", std::to_string(rt.sg_foliage_quality));
    add_key("sg.ShadingQuality", std::to_string(rt.sg_shading_quality));
    add_key("sg.LandscapeQuality", std::to_string(rt.sg_landscape_quality));
    add_blank();

    add_section(kBcsGameUserSettingsIniSection);
    for (const auto& entry : observed_keys) {
        add_key(entry.first.c_str(), entry.second);
    }
    add_key("bUseVSync", rt.use_vsync ? "True" : "False");
    add_key("bUseDynamicResolution", rt.use_dynamic_resolution ? "True" : "False");
    add_key("ResolutionSizeX", std::to_string(rt.resolution_size_x));
    add_key("ResolutionSizeY", std::to_string(rt.resolution_size_y));
    add_key("LastUserConfirmedResolutionSizeX",
            std::to_string(rt.last_user_confirmed_resolution_size_x));
    add_key("LastUserConfirmedResolutionSizeY",
            std::to_string(rt.last_user_confirmed_resolution_size_y));
    add_key("FullscreenMode", std::to_string(rt.fullscreen_mode));
    add_key("LastConfirmedFullscreenMode",
            std::to_string(rt.last_confirmed_fullscreen_mode));
    add_key("PreferredFullscreenMode",
            std::to_string(rt.preferred_fullscreen_mode));
    add_key("DisplayID", rt.display_id);
    add_key("DisplayIndex", std::to_string(rt.display_index));
    add_key("LastUserConfirmedDisplayID", rt.last_user_confirmed_display_id);
    add_key("LastUserConfirmedDisplayIndex",
            std::to_string(rt.last_user_confirmed_display_index));
    add_key("Version", "5");
    add_key("AudioQualityLevel", "0");
    add_key("LastConfirmedAudioQualityLevel", "0");
    add_key("FrameRateLimit", format_float_six(rt.frame_rate_limit));
    add_key("DynamicResolutionFrameTarget",
            format_float_six(rt.dynamic_resolution_frame_target));
    add_key("DesiredScreenWidth", std::to_string(rt.desired_screen_width));
    add_key("DesiredScreenHeight", std::to_string(rt.desired_screen_height));
    add_key("LastUserConfirmedDesiredScreenWidth",
            std::to_string(rt.last_user_confirmed_desired_screen_width));
    add_key("LastUserConfirmedDesiredScreenHeight",
            std::to_string(rt.last_user_confirmed_desired_screen_height));
    add_key("LastRecommendedScreenWidth",
            format_float_six(rt.last_recommended_screen_width));
    add_key("LastRecommendedScreenHeight",
            format_float_six(rt.last_recommended_screen_height));
    add_key("LastCPUBenchmarkResult",
            format_float_six(rt.last_cpu_benchmark_result));
    add_key("LastGPUBenchmarkResult",
            format_float_six(rt.last_gpu_benchmark_result));
    for (float step : rt.last_cpu_benchmark_steps) {
        add_key("LastCPUBenchmarkSteps", format_float_six(step));
    }
    for (float step : rt.last_gpu_benchmark_steps) {
        add_key("LastGPUBenchmarkSteps", format_float_six(step));
    }
    add_key("LastGPUBenchmarkMultiplier",
            format_float_six(rt.last_gpu_benchmark_multiplier));
    add_key("bUseHDRDisplayOutput", rt.use_hdr_display_output ? "True" : "False");
    add_key("bUseHDRDisplayCalibration",
            rt.use_hdr_display_calibration ? "True" : "False");
    add_key("HDRDisplayOutputNits", std::to_string(rt.hdr_display_output_nits));
    add_key("HDRPaperWhiteNits", format_float_six(rt.hdr_paper_white_nits));
    add_key("HDRUILuminanceNits", format_float_six(rt.hdr_ui_luminance_nits));
    add_key("bIsHDRUILuminanceSeparate",
            rt.is_hdr_ui_luminance_separate ? "True" : "False");
    add_blank();

    add_section(kEngineUserSettingsSection);
    add_key("bUseDesiredScreenHeight",
            rt.use_desired_screen_height ? "True" : "False");
    add_blank();

    add_section(kSubsystemSection);
    add_key("LastWindowTitle", rt.last_window_title);
    add_blank();

    document.newline = eol;
    document.lines = std::move(out);
    return Result<void>::success();
}

Result<void> apply_bcs_game_user_settings_to_ini(IniDocument& document,
                                                 const BcsGameUserSettings& settings,
                                                 bool create_if_missing,
                                                 const FreshSettingsIniRuntime* runtime) {
    const std::string section = kBcsGameUserSettingsIniSection;
    if (document.lines.empty()) {
        if (!create_if_missing) {
            return Result<void>::failure(ErrorCode::NotFound,
                                         std::string("INI section [") + section +
                                             "] is missing");
        }
        return write_fresh_bcs_game_user_settings_ini(document, settings, runtime);
    }
    const char* text_speed = bcs_text_speed_ini_value(settings.text_speed_type);
    if (text_speed == nullptr) {
        return Result<void>::failure(ErrorCode::ValidationFailed,
                                     "invalid BcsTextSpeedType value");
    }
    const std::vector<std::pair<std::string, std::string>> observed_keys = {
        {"TextSpeedType", text_speed},
        {"SoundVolumeMaster", std::to_string(settings.sound_volume_master)},
        {"SoundVolumeBGM", std::to_string(settings.sound_volume_bgm)},
        {"SoundVolumeSE", std::to_string(settings.sound_volume_se)},
        {"SoundVolumeVoice", std::to_string(settings.sound_volume_voice)},
        {"LookSensitivityMouse", std::to_string(settings.look_sensitivity_mouse)},
        {"LookSensitivityGamepad", std::to_string(settings.look_sensitivity_gamepad)},
        {"bSpecialScreenEffect", settings.special_screen_effect ? "True" : "False"},
        {"SearchFieldOfView", std::to_string(settings.search_field_of_view)},
        {"SearchMoveSpeedPercent", std::to_string(settings.search_move_speed_percent)},
        {"bInvertLookYMouse", settings.invert_look_y_mouse ? "True" : "False"},
        {"bInvertLookYGamepad", settings.invert_look_y_gamepad ? "True" : "False"},
        {"MoveKeyPreset", settings.move_key_preset},
        {"BorderlessRenderResolution",
         format_int_point(settings.borderless_render_resolution_x,
                          settings.borderless_render_resolution_y)},
        {"bBacchusDefaultsApplied", settings.bacchus_defaults_applied ? "True" : "False"},
        {"bMoveKeyPresetInitialized",
         settings.move_key_preset_initialized ? "True" : "False"},
    };
    const bool exists = document.has_section(section);
    if (!exists && !create_if_missing) {
        return Result<void>::failure(ErrorCode::NotFound,
                                     std::string("INI section [") + section +
                                         "] is missing");
    }
    for (size_t i = 0; i < observed_keys.size(); ++i) {
        const std::string& key = observed_keys[i].first;
        const std::string& value = observed_keys[i].second;
        if (document.find(section, key) != nullptr) {
            if (!document.set(section, key, value)) {
                return Result<void>::failure(ErrorCode::ValidationFailed,
                                             "failed to set INI key " + key);
            }
        } else if (!document.add_key(section, key, value, !exists && i == 0)) {
            return Result<void>::failure(ErrorCode::ValidationFailed,
                                         "failed to add INI key " + key);
        }
    }
    // Present only in files that already carry them (the observed original
    // GameUserSettings.ini omits both).
    if (document.find(section, "DialogueTextSpeedScale") != nullptr) {
        if (!document.set(section, "DialogueTextSpeedScale",
                          format_float_six(settings.dialogue_text_speed_scale))) {
            return Result<void>::failure(ErrorCode::ValidationFailed,
                                         "failed to set DialogueTextSpeedScale");
        }
    }
    if (document.find(section, "bDialogueIgnoreUserTextSpeed") != nullptr) {
        if (!document.set(section, "bDialogueIgnoreUserTextSpeed",
                          settings.dialogue_ignore_user_text_speed ? "True" : "False")) {
            return Result<void>::failure(
                ErrorCode::ValidationFailed,
                "failed to set bDialogueIgnoreUserTextSpeed");
        }
    }
    return Result<void>::success();
}

Result<std::string> serialize_ini_document(const IniDocument& document) {
    return Result<std::string>::success(document.serialize());
}

}  // namespace save
}  // namespace dg
