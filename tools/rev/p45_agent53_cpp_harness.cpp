// Independent C++ conformance harness for agent-53 (p45 helper).
// Compiles against the p73 branch host codec (src/save/include + libdg_save)
// to cross-check p12 Python behavior and the real GameUserSettings.ini capture.
#include <algorithm>
#include <cstdint>
#include <cstdio>
#include <cstring>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "dg/save/bcs_paths.hpp"
#include "dg/save/bcs_save.hpp"
#include "dg/save/bcs_settings_ini.hpp"
#include "dg/save/error.hpp"
#include "dg/save/gvas.hpp"

using namespace dg::save;

static std::string read_file(const std::string& path) {
    std::ifstream in(path, std::ios::binary);
    if (!in) return {};
    std::ostringstream ss;
    ss << in.rdbuf();
    return ss.str();
}

static std::string jesc(const std::string& s) {
    std::string o;
    for (unsigned char c : s) {
        switch (c) {
            case '"': o += "\\\""; break;
            case '\\': o += "\\\\"; break;
            case '\n': o += "\\n"; break;
            case '\r': o += "\\r"; break;
            case '\t': o += "\\t"; break;
            default:
                if (c < 0x20 || c >= 0x7f) {
                    char buf[8];
                    std::snprintf(buf, sizeof(buf), "\\u%04x", c);
                    o += buf;
                } else {
                    o += static_cast<char>(c);
                }
        }
    }
    return o;
}

static std::string jstr(const std::string& s) { return "\"" + jesc(s) + "\""; }

static std::string jbool(bool b) { return b ? "true" : "false"; }

static void print_settings_fields(std::ostringstream& o,
                                  const BcsGameUserSettings& s) {
    const char* ts = bcs_text_speed_ini_value(s.text_speed_type);
    o << "\"TextSpeedType\":\"" << (ts ? ts : "?") << "\"";
    o << ",\"SoundVolumeMaster\":" << s.sound_volume_master;
    o << ",\"SoundVolumeBGM\":" << s.sound_volume_bgm;
    o << ",\"SoundVolumeSE\":" << s.sound_volume_se;
    o << ",\"SoundVolumeVoice\":" << s.sound_volume_voice;
    o << ",\"LookSensitivityMouse\":" << s.look_sensitivity_mouse;
    o << ",\"LookSensitivityGamepad\":" << s.look_sensitivity_gamepad;
    o << ",\"bSpecialScreenEffect\":" << jbool(s.special_screen_effect);
    o << ",\"SearchFieldOfView\":" << s.search_field_of_view;
    o << ",\"SearchMoveSpeedPercent\":" << s.search_move_speed_percent;
    o << ",\"bInvertLookYMouse\":" << jbool(s.invert_look_y_mouse);
    o << ",\"bInvertLookYGamepad\":" << jbool(s.invert_look_y_gamepad);
    o << ",\"MoveKeyPreset\":" << jstr(s.move_key_preset);
    o << ",\"BorderlessRenderResolution\":[" << s.borderless_render_resolution_x
      << "," << s.borderless_render_resolution_y << "]";
    o << ",\"DialogueTextSpeedScale\":" << s.dialogue_text_speed_scale;
    o << ",\"bDialogueIgnoreUserTextSpeed\":"
      << jbool(s.dialogue_ignore_user_text_speed);
    o << ",\"bBacchusDefaultsApplied\":" << jbool(s.bacchus_defaults_applied);
    o << ",\"bMoveKeyPresetInitialized\":" << jbool(s.move_key_preset_initialized);
}

static void cmd_defaults() {
    BcsGameUserSettings s;
    std::ostringstream o;
    o << "{";
    print_settings_fields(o, s);
    o << ",\"gvas_text_speed\":[";
    const BcsTextSpeedType ts[] = {BcsTextSpeedType::Slow, BcsTextSpeedType::Normal,
                                   BcsTextSpeedType::Fast, BcsTextSpeedType::Maximum};
    for (int i = 0; i < 4; ++i) {
        if (i) o << ",";
        o << jstr(bcs_text_speed_gvas_value(ts[i]));
    }
    o << "],\"ini_text_speed\":[";
    for (int i = 0; i < 4; ++i) {
        if (i) o << ",";
        o << jstr(bcs_text_speed_ini_value(ts[i]));
    }
    o << "],\"gvas_difficulty\":[";
    const BcsDifficulty ds[] = {BcsDifficulty::Normal, BcsDifficulty::Hard};
    for (int i = 0; i < 2; ++i) {
        if (i) o << ",";
        o << jstr(bcs_difficulty_gvas_value(ds[i]));
    }
    o << "],\"ini_difficulty\":[";
    for (int i = 0; i < 2; ++i) {
        if (i) o << ",";
        o << jstr(bcs_difficulty_ini_value(ds[i]));
    }
    o << "]}";
    std::cout << o.str() << "\n";
}

static void cmd_paths(const std::string& local_appdata) {
    BcsPaths p = bcs_paths_for_host(local_appdata);
    std::ostringstream o;
    o << "{\"save_root\":" << jstr(p.save_root)
      << ",\"ini\":" << jstr(p.game_user_settings_ini)
      << ",\"legacy\":" << jstr(p.legacy_save_root)
      << ",\"game\":" << jstr(p.game_data_path())
      << ",\"challenge\":" << jstr(p.challenge_data_path())
      << ",\"system\":" << jstr(p.system_data_path()) << "}";
    std::cout << o.str() << "\n";
}

static void cmd_ini(const std::string& path, bool report_diff) {
    const std::string bytes = read_file(path);
    std::ostringstream o;
    o << "{\"bytes\":" << bytes.size();
    Result<IniDocument> parsed = IniDocument::parse(bytes);
    if (!parsed.ok()) {
        o << ",\"parse_ok\":false,\"error_code\":" << jstr(error_code_name(parsed.error().code))
          << ",\"error_message\":" << jstr(parsed.error().message) << "}";
        std::cout << o.str() << "\n";
        return;
    }
    const IniDocument& doc = parsed.value();
    o << ",\"parse_ok\":true,\"roundtrip_identical\":" << jbool(doc.serialize() == bytes);
    o << ",\"sections\":[";
    bool first = true;
    for (const auto& ln : doc.lines) {
        if (ln.kind == IniLine::Kind::Section) {
            if (!first) o << ",";
            first = false;
            o << jstr(ln.name);
        }
    }
    o << "],\"bcs_keys\":[";
    const auto keys = doc.keys(kBcsGameUserSettingsIniSection);
    for (size_t i = 0; i < keys.size(); ++i) {
        if (i) o << ",";
        o << jstr(keys[i]);
    }
    o << "],\"bcs_key_count\":" << keys.size();
    std::vector<std::string> unknown;
    Result<BcsGameUserSettings> typed =
        bcs_game_user_settings_from_ini(doc, &unknown);
    if (!typed.ok()) {
        o << ",\"typed_ok\":false,\"typed_error_code\":" << jstr(error_code_name(typed.error().code))
          << ",\"typed_error_message\":" << jstr(typed.error().message)
          << ",\"unknown_keys\":[";
        for (size_t i = 0; i < unknown.size(); ++i) {
            if (i) o << ",";
            o << jstr(unknown[i]);
        }
        o << "]}";
        std::cout << o.str() << "\n";
        return;
    }
    o << ",\"typed_ok\":true,\"unknown_count\":" << unknown.size()
      << ",\"unknown_keys\":[";
    for (size_t i = 0; i < unknown.size(); ++i) {
        if (i) o << ",";
        o << jstr(unknown[i]);
    }
    o << "],\"typed\":{";
    print_settings_fields(o, typed.value());
    o << "}";
    // unchanged apply
    IniDocument d2 = doc;
    apply_bcs_game_user_settings_to_ini(d2, typed.value());
    o << ",\"apply_unchanged_identical\":" << jbool(d2.serialize() == bytes);
    if (report_diff) {
        BcsGameUserSettings changed = typed.value();
        changed.text_speed_type = BcsTextSpeedType::Maximum;
        changed.sound_volume_master = 77;
        changed.special_screen_effect = false;
        IniDocument d3 = doc;
        apply_bcs_game_user_settings_to_ini(d3, changed);
        const std::string out = d3.serialize();
        std::vector<size_t> diffs;
        size_t i = 0, j = 0, line = 1;
        while (i <= bytes.size() && j <= out.size()) {
            size_t ie = bytes.find('\n', i);
            size_t je = out.find('\n', j);
            std::string a = bytes.substr(i, ie == std::string::npos ? std::string::npos : ie - i);
            std::string b = out.substr(j, je == std::string::npos ? std::string::npos : je - j);
            if (a != b) diffs.push_back(line);
            if (ie == std::string::npos || je == std::string::npos) break;
            i = ie + 1;
            j = je + 1;
            ++line;
        }
        o << ",\"changed_len\":" << out.size() << ",\"changed_line_count\":" << diffs.size()
          << ",\"changed_lines\":[";
        for (size_t k = 0; k < diffs.size(); ++k) {
            if (k) o << ",";
            o << diffs[k];
        }
        o << "]";
    }
    o << "}";
    std::cout << o.str() << "\n";
}

static void cmd_sav(const std::string& path) {
    const std::string bytes = read_file(path);
    std::ostringstream o;
    o << "{\"bytes\":" << bytes.size();
    Result<GvasDocument> g = parse_gvas(bytes);
    if (!g.ok()) {
        o << ",\"gvas_ok\":false,\"gvas_code\":" << jstr(error_code_name(g.error().code))
          << ",\"gvas_error\":" << jstr(g.error().message) << ",\"typed_ok\":false}";
        std::cout << o.str() << "\n";
        return;
    }
    const GvasDocument& doc = g.value();
    o << ",\"gvas_ok\":true,\"file_version\":" << doc.header.file_version
      << ",\"ue4\":" << doc.header.ue4_version << ",\"ue5\":" << doc.header.ue5_version
      << ",\"engine\":[" << doc.header.engine_major << "," << doc.header.engine_minor
      << "," << doc.header.engine_patch << "," << doc.header.engine_changelist << "]"
      << ",\"branch\":" << jstr(doc.header.engine_branch.text())
      << ",\"custom_version_format\":" << doc.header.custom_version_format
      << ",\"custom_version_count\":" << doc.header.custom_versions.size()
      << ",\"class_name\":" << jstr(doc.class_name.text())
      << ",\"class_leading_byte\":" << int(doc.class_leading_byte)
      << ",\"property_count\":" << doc.properties.size()
      << ",\"property_names\":[";
    for (size_t i = 0; i < doc.properties.size() && i < 60; ++i) {
        if (i) o << ",";
        o << jstr(doc.properties[i].name.text());
    }
    o << "],\"trailer\":[" << int(doc.trailer[0]) << "," << int(doc.trailer[1])
      << "," << int(doc.trailer[2]) << "," << int(doc.trailer[3]) << "]"
      << ",\"gvas_roundtrip_identical\":"
      << jbool(serialize_gvas(doc).ok() && serialize_gvas(doc).value() == bytes);

    const std::string cls = doc.class_name.text();
    const std::string* err_code = nullptr;
    std::string err_holder;
    std::string err_msg;
    std::vector<std::string> unknown;
    bool typed_ok = false;
    bool typed_rt = false;
    std::string extra;
    if (cls == kBcsSaveGameClass) {
        Result<BcsSaveGameFile> r = load_bcs_savegame_file(bytes);
        if (r.ok()) {
            typed_ok = true;
            unknown = r.value().unknown_fields;
            Result<std::string> s = save_bcs_savegame_file(r.value());
            typed_rt = s.ok() && s.value() == bytes;
            extra = ",\"save_data_version\":" + std::to_string(r.value().game.save_data_version);
        } else {
            err_holder = error_code_name(r.error().code);
            err_msg = r.error().message;
            err_code = &err_holder;
        }
    } else if (cls == kBcsSystemSaveGameClass) {
        Result<BcsSystemSaveFile> r = load_bcs_system_save_file(bytes);
        if (r.ok()) {
            typed_ok = true;
            unknown = r.value().unknown_fields;
            Result<std::string> s = save_bcs_system_save_file(r.value());
            typed_rt = s.ok() && s.value() == bytes;
            extra = ",\"save_data_version\":" + std::to_string(r.value().data.save_data_version) +
                    ",\"culture_name\":" + jstr(r.value().data.culture_name);
        } else {
            err_holder = error_code_name(r.error().code);
            err_msg = r.error().message;
            err_code = &err_holder;
        }
    } else if (cls == kBcsGameUserSettingsClass) {
        Result<BcsGameUserSettingsFile> r = load_bcs_game_user_settings_file(bytes);
        if (r.ok()) {
            typed_ok = true;
            unknown = r.value().unknown_fields;
            Result<std::string> s = save_bcs_game_user_settings_file(r.value());
            typed_rt = s.ok() && s.value() == bytes;
            std::ostringstream t;
            t << ",\"settings\":{";
            print_settings_fields(t, r.value().settings);
            t << "}";
            extra = t.str();
        } else {
            err_holder = error_code_name(r.error().code);
            err_msg = r.error().message;
            err_code = &err_holder;
        }
    } else {
        err_holder = "UnknownClass";
        err_msg = "not a BCS class";
        err_code = &err_holder;
    }
    o << ",\"typed_ok\":" << jbool(typed_ok);
    if (typed_ok) {
        o << ",\"typed_roundtrip_identical\":" << jbool(typed_rt)
          << ",\"unknown_count\":" << unknown.size() << ",\"unknown_fields\":[";
        for (size_t i = 0; i < unknown.size(); ++i) {
            if (i) o << ",";
            o << jstr(unknown[i]);
        }
        o << "]" << extra;
    } else {
        o << ",\"typed_code\":" << jstr(err_code ? *err_code : "?")
          << ",\"typed_error\":" << jstr(err_msg);
    }
    o << "}";
    std::cout << o.str() << "\n";
}

static int cmd_apply(const std::string& in_path, const std::string& out_path) {
    const std::string bytes = read_file(in_path);
    Result<IniDocument> parsed = IniDocument::parse(bytes);
    if (!parsed.ok()) {
        std::cerr << "parse failed: " << error_code_name(parsed.error().code)
                  << ": " << parsed.error().message << "\n";
        return 1;
    }
    IniDocument doc = parsed.value();
    std::vector<std::string> unknown;
    Result<BcsGameUserSettings> typed = bcs_game_user_settings_from_ini(doc, &unknown);
    if (!typed.ok()) {
        std::cerr << "typed failed: " << error_code_name(typed.error().code)
                  << ": " << typed.error().message << "\n";
        return 1;
    }
    BcsGameUserSettings changed = typed.value();
    changed.text_speed_type = BcsTextSpeedType::Maximum;
    changed.sound_volume_master = 77;
    changed.special_screen_effect = false;
    Result<void> applied = apply_bcs_game_user_settings_to_ini(doc, changed);
    if (!applied.ok()) {
        std::cerr << "apply failed: " << error_code_name(applied.error().code)
                  << ": " << applied.error().message << "\n";
        return 1;
    }
    const std::string out = doc.serialize();
    std::ofstream f(out_path, std::ios::binary | std::ios::trunc);
    if (!f) {
        std::cerr << "cannot write output\n";
        return 1;
    }
    f.write(out.data(), static_cast<std::streamsize>(out.size()));
    return f ? 0 : 1;
}

int main(int argc, char** argv) {
    if (argc < 2) {
        std::cerr << "usage: harness defaults|paths [local_appdata]|ini <file>|"
                     "ini-quiet <file>|apply <in.ini> <out.ini>|sav <file>\n";
        return 2;
    }
    const std::string cmd = argv[1];
    if (cmd == "defaults") {
        cmd_defaults();
    } else if (cmd == "paths") {
        cmd_paths(argc >= 3 ? argv[2] : "C:\\Users\\RDP\\AppData\\Local");
    } else if (cmd == "ini" && argc >= 3) {
        cmd_ini(argv[2], true);
    } else if (cmd == "ini-quiet" && argc >= 3) {
        cmd_ini(argv[2], false);
    } else if (cmd == "apply" && argc >= 4) {
        return cmd_apply(argv[2], argv[3]);
    } else if (cmd == "sav" && argc >= 3) {
        cmd_sav(argv[2]);
    } else {
        std::cerr << "bad args\n";
        return 2;
    }
    return 0;
}
