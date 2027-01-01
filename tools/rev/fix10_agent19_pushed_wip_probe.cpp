// agent-19 fix10 helper round 3: review probe for the pushed owner WIP
// (agent-30/fix10 @ 5f5762fb) new surface:
//   * fresh_bcs_game_user_settings_ini_bytes() / default_bcs_game_user_settings_ini()
//   * directory_exists / list_directory / remove_directory (src/save/src/save_io.cpp)
//   * bcs_paths_for_ps4().legacy_save_root and its relation to DGRS legacy files
//
// Compiled and run against a candidate tree by
// tools/rev/fix10_agent19_pushed_wip_probe.py.  Prints "[PASS]/[FAIL] id : detail"
// lines and "probe summary: N PASS, M FAIL"; exit code is non-zero on any FAIL.
#include <algorithm>
#include <cstdio>
#include <cstring>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <vector>

#include "dg/save/bcs_paths.hpp"
#include "dg/save/bcs_save.hpp"
#include "dg/save/bcs_settings_ini.hpp"
#include "dg/save/gvas.hpp"
#include "dg/save/save_io.hpp"

namespace fs = std::filesystem;
using namespace dg::save;

static int g_pass = 0, g_fail = 0;

static void report(const char* id, bool ok, const std::string& detail) {
  std::cout << (ok ? "[PASS] " : "[FAIL] ") << id << " : " << detail << "\n";
  if (ok) ++g_pass; else ++g_fail;
}

static std::string read_bytes(const fs::path& p) {
  std::ifstream in(p, std::ios::binary);
  std::ostringstream ss;
  ss << in.rdbuf();
  return ss.str();
}
static bool write_bytes(const fs::path& p, const std::string& b) {
  std::error_code ec;
  fs::create_directories(p.parent_path(), ec);
  std::ofstream out(p, std::ios::binary | std::ios::trunc);
  out.write(b.data(), static_cast<std::streamsize>(b.size()));
  return static_cast<bool>(out);
}
static std::string err(const dg::save::Error& e) {
  return std::string(error_code_name(e.code)) + ": " + e.message;
}
static size_t count_sections(const IniDocument& doc) {
  size_t n = 0;
  for (const auto& l : doc.lines) if (l.kind == IniLine::Kind::Section) ++n;
  return n;
}
static size_t count_kv(const IniDocument& doc) {
  size_t n = 0;
  for (const auto& l : doc.lines) if (l.kind == IniLine::Kind::KeyValue) ++n;
  return n;
}
static std::string join(const std::vector<std::string>& v) {
  std::string s;
  for (size_t i = 0; i < v.size(); ++i) {
    if (i) s += ",";
    s += v[i];
  }
  return s;
}

int main(int argc, char** argv) {
  const fs::path live = argc > 1 ? argv[1] : fs::path("C:/dgps4-a19/work/fix10/live_orig");
  const fs::path fixtures = argc > 2 ? argv[2] : fs::path("C:/dgps4-a19/work/wt-a19-owner/src/save/tests/fixtures");
  const fs::path tmp = argc > 3 ? argv[3] : fs::path("C:/dgps4-a19/work/fix10/a19_pushed_probe_tmp");
  std::error_code ec;
  fs::remove_all(tmp, ec);
  fs::create_directories(tmp, ec);

  // ---- 1. fresh INI template ----
  {
    const std::string tpl = fresh_bcs_game_user_settings_ini_bytes();
    const fs::path tpl_path = tmp / "fresh_template.ini";
    write_bytes(tpl_path, tpl);
    std::cout << "template_file=" << tpl_path.generic_string() << "\n";
    report("template_size_2232", tpl.size() == 2232,
           "bytes=" + std::to_string(tpl.size()) + " crlf=" + std::to_string(
               std::count(tpl.begin(), tpl.end(), '\n')));
  }
  {
    Result<IniDocument> doc = default_bcs_game_user_settings_ini();
    const std::string tpl = fresh_bcs_game_user_settings_ini_bytes();
    if (!doc.ok()) {
      report("template_parse_and_serialize_roundtrip", false, err(doc.error()));
      report("template_parse_shape", false, err(doc.error()));
      report("template_typed_read_ok", false, err(doc.error()));
    } else {
      IniDocument& d = doc.value();
      report("template_parse_and_serialize_roundtrip", d.serialize() == tpl,
             "bytes=" + std::to_string(d.serialize().size()));
      report("template_parse_shape",
             count_sections(d) == 4 && count_kv(d) == 72,
             "sections=" + std::to_string(count_sections(d)) +
                 " kv=" + std::to_string(count_kv(d)) +
                 " bcs_keys=" + std::to_string(d.keys(kBcsGameUserSettingsIniSection).size()));
      std::vector<std::string> unknown;
      Result<BcsGameUserSettings> typed = bcs_game_user_settings_from_ini(d, &unknown);
      if (!typed.ok()) {
        report("template_typed_read_ok", false, err(typed.error()));
      } else {
        const BcsGameUserSettings def{};
        report("template_typed_read_ok", true,
               "unknown_outside_bcs=" + std::to_string(unknown.size()));
        report("template_borderless_is_live_960x720_not_schema_default_0x0",
               typed.value().borderless_render_resolution_x == 960 &&
                   typed.value().borderless_render_resolution_y == 720 &&
                   def.borderless_render_resolution_x == 0 &&
                   def.borderless_render_resolution_y == 0,
               "template=" + std::to_string(typed.value().borderless_render_resolution_x) +
                   "x" + std::to_string(typed.value().borderless_render_resolution_y) +
                   " schema_default=" + std::to_string(def.borderless_render_resolution_x) +
                   "x" + std::to_string(def.borderless_render_resolution_y));
      }
    }
  }
  {
    const std::string tpl = fresh_bcs_game_user_settings_ini_bytes();
    const bool has_cpu = tpl.find("LastCPUBenchmarkResult=163.497223") != std::string::npos;
    const bool has_gpu = tpl.find("LastGPUBenchmarkResult=3.637414") != std::string::npos;
    const bool has_res = tpl.find("ResolutionSizeX=960") != std::string::npos &&
                         tpl.find("ResolutionSizeY=540") != std::string::npos;
    const bool has_meta = tpl.rfind(";METADATA=(Diff=true, UseCommands=true)\r\n", 0) == 0;
    report("template_contains_live_machine_values",
           has_cpu && has_gpu && has_res && has_meta,
           std::string("cpu_bench=") + (has_cpu ? "1" : "0") +
               " gpu_bench=" + (has_gpu ? "1" : "0") +
               " res960x540=" + (has_res ? "1" : "0") +
               " metadata_first=" + (has_meta ? "1" : "0"));
  }

  // ---- 2. directory helpers ----
  {
    const fs::path d = tmp / "dir_ok";
    const fs::path missing = tmp / "dir_missing";
    const fs::path file = tmp / "plain.txt";
    write_bytes(file, "x");
    fs::create_directories(d, ec);
    report("directory_exists_cases",
           !directory_exists(missing.generic_string()) && !directory_exists(file.generic_string()) &&
               directory_exists(d.generic_string()) &&
               !directory_exists(""),
           "missing=0 file=0 dir=1 empty_path=0");

    DirectoryListResult m = list_directory(missing.generic_string());
    report("list_dir_missing_notfound", m.code == ErrorCode::NotFound,
           std::string("code=") + error_code_name(m.code));

    DirectoryListResult f = list_directory(file.generic_string());
    report("list_dir_file_notfound", f.code == ErrorCode::NotFound,
           std::string("code=") + error_code_name(f.code));

    const fs::path empty = tmp / "dir_empty";
    fs::create_directories(empty, ec);
    DirectoryListResult e = list_directory(empty.generic_string());
    report("list_dir_empty_ok", e.ok() && e.names.empty(),
           std::string("code=") + error_code_name(e.code) +
               " count=" + std::to_string(e.names.size()));

    write_bytes(d / "z.txt", "z");
    write_bytes(d / "a.txt", "a");
    write_bytes(d / "m.txt", "m");
    fs::create_directories(d / "b_sub", ec);
    DirectoryListResult l = list_directory(d.generic_string());
    DirectoryListResult lt = list_directory((d.generic_string() + "/"));
    const std::vector<std::string> expect = {"a.txt", "b_sub", "m.txt", "z.txt"};
    report("list_dir_sorted_entries",
           l.ok() && l.names == expect && lt.ok() && lt.names == expect,
           std::string("code=") + error_code_name(l.code) + " names=" + join(l.names));

    Result<void> rm_missing = remove_directory(missing.generic_string());
    report("remove_dir_missing_ok", rm_missing.ok(),
           std::string("code=") + error_code_name(rm_missing.error().code));

    Result<void> rm_nonempty = remove_directory(d.generic_string());
    report("remove_dir_nonempty_ioerror_still_exists",
           !rm_nonempty.ok() && rm_nonempty.error().code == ErrorCode::IoError &&
               directory_exists(d.generic_string()),
           std::string("code=") + error_code_name(rm_nonempty.error().code) +
               " still_exists=" + (directory_exists(d.generic_string()) ? "1" : "0"));

    Result<void> rm_file = remove_directory(file.generic_string());
    const bool file_still_there = fs::exists(file);
    report("remove_dir_regular_file_fails_and_keeps_file",
           !rm_file.ok() && rm_file.error().code == ErrorCode::IoError && file_still_there,
           std::string("code=") + error_code_name(rm_file.error().code) +
               " file_still_exists=" + (file_still_there ? "1" : "0"));

    Result<void> rm_empty = remove_directory(empty.generic_string());
    report("remove_dir_empty_ok_gone",
           rm_empty.ok() && !directory_exists(empty.generic_string()),
           std::string("code=") + error_code_name(rm_empty.error().code));
  }

  // ---- 3. PS4 legacy_save_root vs DGRS legacy layout ----
  {
    BcsPaths ps4 = bcs_paths_for_ps4();
    report("ps4_paths_legacy_root_default",
           ps4.legacy_save_root == "/data/DrunkenGoddessReflux/save",
           "legacy_save_root=" + ps4.legacy_save_root);
    BcsPaths ov = bcs_paths_for_ps4("/data/custom/", "/data/custom/cfg.ini");
    report("ps4_paths_legacy_root_override",
           ov.legacy_save_root == "/data/custom/save",
           "legacy_save_root=" + ov.legacy_save_root);
    BcsPaths host = bcs_paths_for_host("C:/Users/demo/AppData/Local");
    report("host_paths_legacy_root_unchanged",
           host.legacy_save_root ==
               "C:/Users/demo/AppData/Local/../LocalLow/AllianceArts/DrunkenGoddessReflux",
           "legacy_save_root=" + host.legacy_save_root);

    // Pre-BCS PS4 DGRS layout (src/platform/paths_ps4.cpp platformDefaultSaveRoot
    // = /data/<app>/save; src/persistence/src/paths.cpp profile_path() =
    // root + "save/profile.sav", settings_path() = root + "config/settings.sav"):
    // DGRS root is <bcs_root>/save and its *.sav live under <dgrs_root>/save/.
    // bcs_paths_for_ps4().legacy_save_root equals that DGRS root, so a top-level
    // *.sav scan of it finds zero files in a real DGRS tree.
    const fs::path root = tmp / "ps4_save_root";
    const fs::path legacy = root / "save";  // == bcs_paths_for_ps4(root).legacy_save_root
    fs::create_directories(legacy / "save" / "slots", ec);
    fs::create_directories(legacy / "config", ec);
    std::string dgrs = "DGRS";
    dgrs.append(44, '\0');
    dgrs += "{}";
    write_bytes(legacy / "save" / "profile.sav", dgrs);
    write_bytes(legacy / "save" / "challenge.sav", dgrs);
    write_bytes(legacy / "save" / "system.sav", dgrs);
    write_bytes(legacy / "config" / "settings.sav", dgrs);
    DirectoryListResult top = list_directory(legacy.generic_string());
    DirectoryListResult inner = list_directory((legacy / "save").generic_string());
    Result<BcsSaveGameFile> parsed = load_bcs_savegame_file(dgrs);
    const bool top_has_sav = std::any_of(top.names.begin(), top.names.end(),
        [](const std::string& n) { return n.size() > 4 && n.substr(n.size() - 4) == ".sav"; });
    report("ps4_legacy_root_is_dgrs_root_and_has_no_top_level_sav",
           top.ok() && !top_has_sav &&
               top.names == std::vector<std::string>{"config", "save"} &&
               inner.ok() &&
               inner.names == std::vector<std::string>{"challenge.sav", "profile.sav", "slots", "system.sav"} &&
               !parsed.ok() && parsed.error().code == ErrorCode::InvalidEnvelope,
           std::string("legacy_root_names=") + join(top.names) +
               " top_level_sav=" + (top_has_sav ? "1" : "0") +
               " dgrs_save_names=" + join(inner.names) +
               " bcs_parse_dgrs_code=" + error_code_name(parsed.error().code));
  }

  std::cout << "probe summary: " << g_pass << " PASS, " << g_fail << " FAIL\n";
  return g_fail == 0 ? 0 : 1;
}
