// par07 P07-D (agent-23) C++ probe harness.
//
// Exercises the candidate port's save library (src/save) directly on crafted
// GVAS variants and path helpers.  Output is one JSON object per invocation on
// stdout so tools/ps4/par07/agent23/probe_p07d.py can fold it into evidence.
//
// Build (from the candidate worktree, after a normal CMake/Ninja build):
//   g++ -std=c++20 -O2 \
//       -I src/save/include -I src/core/include -I src/persistence/include \
//       tools/ps4/par07/agent23/probe_cpp.cpp \
//       build-par07/lib/libdg_save.a build-par07/lib/libdg_persistence.a \
//       build-par07/lib/libdg_platform.a build-par07/lib/libdg_core.a \
//       -o probe_cpp.exe
//
// Usage:
//   probe_cpp probe <generic|savegame|system|settings> <file>
//   probe_cpp paths <local_appdata>

#include <cstdint>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <string_view>

#include "dg/persistence/paths.hpp"
#include "dg/save/bcs_paths.hpp"
#include "dg/save/bcs_save.hpp"
#include "dg/save/gvas.hpp"

namespace {

std::string json_escape(std::string_view in) {
  std::string out;
  out.reserve(in.size() + 8);
  for (unsigned char c : in) {
    switch (c) {
      case '"': out += "\\\""; break;
      case '\\': out += "\\\\"; break;
      case '\n': out += "\\n"; break;
      case '\r': out += "\\r"; break;
      case '\t': out += "\\t"; break;
      default:
        if (c < 0x20) {
          static const char* hex = "0123456789abcdef";
          out += "\\u00";
          out.push_back(hex[(c >> 4) & 0xf]);
          out.push_back(hex[c & 0xf]);
        } else {
          out.push_back(static_cast<char>(c));
        }
    }
  }
  return out;
}

std::string read_file(const std::string& path, bool* ok) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    *ok = false;
    return {};
  }
  std::ostringstream ss;
  ss << in.rdbuf();
  *ok = true;
  return ss.str();
}

const char* gvas_kind_name(dg::save::GvasKind kind) {
  switch (kind) {
    case dg::save::GvasKind::Bool: return "Bool";
    case dg::save::GvasKind::Int: return "Int";
    case dg::save::GvasKind::UInt32: return "UInt32";
    case dg::save::GvasKind::Int64: return "Int64";
    case dg::save::GvasKind::UInt64: return "UInt64";
    case dg::save::GvasKind::Float: return "Float";
    case dg::save::GvasKind::Double: return "Double";
    case dg::save::GvasKind::Str: return "Str";
    case dg::save::GvasKind::Name: return "Name";
    case dg::save::GvasKind::Enum: return "Enum";
    case dg::save::GvasKind::DateTime: return "DateTime";
    case dg::save::GvasKind::IntPoint: return "IntPoint";
    case dg::save::GvasKind::Struct: return "Struct";
    case dg::save::GvasKind::Array: return "Array";
    case dg::save::GvasKind::Map: return "Map";
    case dg::save::GvasKind::Raw: return "Raw";
  }
  return "Unknown";
}

void print_generic(const std::string& file, const std::string& bytes) {
  std::cout << "{\"file\":\"" << json_escape(file) << "\",\"mode\":\"generic\"";
  dg::save::Result<dg::save::GvasDocument> doc = dg::save::parse_gvas(bytes);
  if (!doc.ok()) {
    std::cout << ",\"ok\":false,\"code\":\""
              << dg::save::error_code_name(doc.error().code) << "\",\"message\":\""
              << json_escape(doc.error().message) << "\"}\n";
    return;
  }
  const dg::save::GvasDocument& d = doc.value();
  dg::save::Result<std::string> out = dg::save::serialize_gvas(d);
  std::cout << ",\"ok\":true,\"class\":\"" << json_escape(d.class_name.text())
            << "\",\"file_version\":" << d.header.file_version
            << ",\"ue4_version\":" << d.header.ue4_version
            << ",\"ue5_version\":" << d.header.ue5_version
            << ",\"custom_version_format\":" << d.header.custom_version_format
            << ",\"custom_version_count\":" << d.header.custom_versions.size()
            << ",\"property_count\":" << d.properties.size() << ",\"properties\":[";
  for (std::size_t i = 0; i < d.properties.size(); ++i) {
    const dg::save::GvasProperty& p = d.properties[i];
    if (i != 0) std::cout << ",";
    std::cout << "{\"name\":\"" << json_escape(p.name_text()) << "\",\"type\":\""
              << json_escape(p.type_name()) << "\",\"kind\":\""
              << gvas_kind_name(p.value.kind) << "\",\"unknown_type\":"
              << (p.unknown_type ? "true" : "false");
    if (p.value.kind == dg::save::GvasKind::Int) {
      std::cout << ",\"int\":" << p.value.int_value;
    }
    std::cout << "}";
  }
  std::cout << "],\"serialize_ok\":" << (out.ok() ? "true" : "false");
  if (out.ok()) {
    std::cout << ",\"roundtrip\":"
              << (out.value() == bytes ? "true" : "false");
  } else {
    std::cout << ",\"serialize_code\":\""
              << dg::save::error_code_name(out.error().code) << "\"";
  }
  std::cout << "}\n";
}

void print_typed(const std::string& file, const std::string& mode,
                 const std::string& bytes) {
  std::cout << "{\"file\":\"" << json_escape(file) << "\",\"mode\":\""
            << json_escape(mode) << "\"";
  if (mode == "savegame") {
    dg::save::Result<dg::save::BcsSaveGameFile> r =
        dg::save::load_bcs_savegame_file(bytes);
    if (!r.ok()) {
      std::cout << ",\"ok\":false,\"code\":\""
                << dg::save::error_code_name(r.error().code) << "\",\"message\":\""
                << json_escape(r.error().message) << "\"}\n";
      return;
    }
    std::cout << ",\"ok\":true,\"save_data_version\":"
              << r.value().game.save_data_version
              << ",\"unknown_properties\":"
              << r.value().unknown_properties.size() << "}\n";
  } else if (mode == "system") {
    dg::save::Result<dg::save::BcsSystemSaveFile> r =
        dg::save::load_bcs_system_save_file(bytes);
    if (!r.ok()) {
      std::cout << ",\"ok\":false,\"code\":\""
                << dg::save::error_code_name(r.error().code) << "\",\"message\":\""
                << json_escape(r.error().message) << "\"}\n";
      return;
    }
    std::cout << ",\"ok\":true,\"save_data_version\":"
              << r.value().data.save_data_version << "}\n";
  } else if (mode == "settings") {
    dg::save::Result<dg::save::BcsGameUserSettingsFile> r =
        dg::save::load_bcs_game_user_settings_file(bytes);
    if (!r.ok()) {
      std::cout << ",\"ok\":false,\"code\":\""
                << dg::save::error_code_name(r.error().code) << "\",\"message\":\""
                << json_escape(r.error().message) << "\"}\n";
      return;
    }
    std::cout << ",\"ok\":true}\n";
  } else {
    std::cout << ",\"ok\":false,\"code\":\"BadMode\"}\n";
  }
}

void print_paths(const std::string& local_appdata) {
  const dg::save::BcsPaths host =
      dg::save::bcs_paths_for_host(local_appdata, "", "");
  const dg::save::BcsPaths ps4 = dg::save::bcs_paths_for_ps4("", "");
  const dg::persistence::PersistencePaths p =
      dg::persistence::persistence_paths_for_root(
          "/data/DrunkenGoddessReflux/save", "/data/drunken-goddess-reflux");
  std::cout << "{\"mode\":\"paths\",\"local_appdata\":\""
            << json_escape(local_appdata) << "\",\"host\":{"
            << "\"save_root\":\"" << json_escape(host.save_root) << "\","
            << "\"settings_ini\":\""
            << json_escape(host.game_user_settings_ini) << "\","
            << "\"legacy_save_root\":\""
            << json_escape(host.legacy_save_root) << "\","
            << "\"system_data_path\":\""
            << json_escape(host.system_data_path()) << "\","
            << "\"game_data_path\":\"" << json_escape(host.game_data_path())
            << "\","
            << "\"challenge_data_path\":\""
            << json_escape(host.challenge_data_path()) << "\"},"
            << "\"ps4\":{\"save_root\":\"" << json_escape(ps4.save_root)
            << "\",\"settings_ini\":\""
            << json_escape(ps4.game_user_settings_ini) << "\","
            << "\"legacy_save_root\":\"" << json_escape(ps4.legacy_save_root)
            << "\",\"system_data_path\":\""
            << json_escape(ps4.system_data_path())
            << "\",\"game_data_path\":\"" << json_escape(ps4.game_data_path())
            << "\",\"challenge_data_path\":\""
            << json_escape(ps4.challenge_data_path()) << "\"},"
            << "\"ps4_persistence_default_root\":"
               "\"/data/DrunkenGoddessReflux/save\","
            << "\"ps4_persistence_profile_path\":\""
            << json_escape(p.profile_path()) << "\","
            << "\"ps4_persistence_challenge_path\":\""
            << json_escape(p.challenge_path()) << "\","
            << "\"ps4_persistence_system_path\":\""
            << json_escape(p.system_path()) << "\","
            << "\"ps4_persistence_settings_path\":\""
            << json_escape(p.settings_path()) << "\","
            << "\"ps4_persistence_slot0_path\":\""
            << json_escape(p.slot_path(0)) << "\","
            << "\"ps4_legacy_root\":\"" << json_escape(p.legacy_root)
            << "\",\"ps4_legacy_settings_path\":\""
            << json_escape(p.legacy_root_settings_path()) << "\","
            << "\"ps4_legacy_slot0_path\":\""
            << json_escape(p.legacy_slot_path(0)) << "\"}\n";
}

}  // namespace

int main(int argc, char** argv) {
  if (argc < 2) {
    std::cerr << "usage: probe_cpp probe <generic|savegame|system|settings> "
                 "<file> | paths <local_appdata>\n";
    return 2;
  }
  const std::string cmd = argv[1];
  if (cmd == "probe") {
    if (argc < 4) return 2;
    const std::string mode = argv[2];
    const std::string file = argv[3];
    bool ok = false;
    const std::string bytes = read_file(file, &ok);
    if (!ok) {
      std::cout << "{\"file\":\"" << json_escape(file)
                << "\",\"mode\":\"" << json_escape(mode)
                << "\",\"ok\":false,\"code\":\"ReadError\"}\n";
      return 1;
    }
    if (mode == "generic") {
      print_generic(file, bytes);
    } else {
      print_typed(file, mode, bytes);
    }
    return 0;
  }
  if (cmd == "paths") {
    print_paths(argc >= 3 ? argv[2] : "");
    return 0;
  }
  std::cerr << "unknown command: " << cmd << "\n";
  return 2;
}
