// agent-19 fix10 helper: independent C++ save-layer probe.
//
// Compiled and run against a candidate worktree by
// tools/rev/fix10_agent19_save_layer_probe.py.  Exercises only public save-layer
// APIs (dg/save/bcs_save.hpp, bcs_settings_ini.hpp, gvas.hpp) and
// BcsBootSaveStore (src/runtime/bcs_runtime.cpp) against the four live original
// captures + committed fixtures.  Prints "[PASS]/[FAIL] id : detail" lines and
// a "probe summary: N PASS, M FAIL" line; exit code is non-zero on any FAIL.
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
#include "runtime/bcs_runtime.h"

namespace fs = std::filesystem;
using namespace dg::save;
using namespace dg::app;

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
static std::string hex32(uint32_t v) {
  char buf[16];
  std::snprintf(buf, sizeof(buf), "%u", v);
  return buf;
}
static std::string err(const dg::save::Error& e) {
  return std::string(error_code_name(e.code)) + ": " + e.message;
}
static uint32_t rd_u32(const std::string& b, size_t off) {
  uint32_t v = 0;
  if (off + 4 <= b.size()) std::memcpy(&v, b.data() + off, 4);
  return v;
}
static void wr_u32(std::string& b, size_t off, uint32_t v) {
  if (off + 4 <= b.size()) std::memcpy(&b[off], &v, 4);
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

int main(int argc, char** argv) {
  const fs::path live = argc > 1 ? argv[1] : fs::path("C:/dgps4-a19/work/fix10/live_orig");
  const fs::path fixtures = argc > 2 ? argv[2] : fs::path("C:/dgps4-a19/work/wt-a19-owner/src/save/tests/fixtures");
  const fs::path tmp = argc > 3 ? argv[3] : fs::path("C:/dgps4-a19/work/fix10/a19_owner_probe_tmp");

  const std::string gd = read_bytes(live / "GameData_live.sav");
  const std::string gd2 = read_bytes(live / "GameData_live_run2.sav");
  const std::string sd = read_bytes(live / "SystemData.sav");
  const std::string ini = read_bytes(live / "GameUserSettings.ini");
  report("inputs_present", !gd.empty() && !gd2.empty() && !sd.empty() && !ini.empty(),
         "GameData_live=" + std::to_string(gd.size()) + " run2=" + std::to_string(gd2.size()) +
             " SystemData=" + std::to_string(sd.size()) + " ini=" + std::to_string(ini.size()));

  // ---- 1. live GameData v19 through default typed loader ----
  {
    Result<BcsSaveGameFile> f = load_bcs_savegame_file(gd);
    bool ok = f.ok();
    std::string detail = ok ? ("sdv=" + std::to_string(f.value().game.save_data_version) +
                               " coins=" + std::to_string(f.value().game.coins) +
                               " alcohol_max=" + std::to_string(f.value().game.alcohol_max) +
                               " unlocked=" + std::to_string(f.value().game.unlocked_drink_ids.size()) +
                               " seen=" + std::to_string(f.value().game.seen_skill_ranks.size()) +
                               " header_fv=" + std::to_string(f.value().header.file_version))
                          : err(f.error());
    report("live_gamedata_default_load", ok && f.value().game.save_data_version == 19 &&
                                              f.value().game.coins == 100 &&
                                              f.value().game.alcohol_max == 15 &&
                                              f.value().game.unlocked_drink_ids == std::vector<int32_t>({10, 20}) &&
                                              f.value().game.seen_skill_ranks.size() == 3,
           detail);
    if (ok) {
      Result<std::string> out = save_bcs_savegame_file(f.value());
      report("live_gamedata_resave_byte_exact", out.ok() && out.value() == gd,
             out.ok() ? ("bytes=" + std::to_string(out.value().size()) +
                         " equal=" + (out.value() == gd ? "1" : "0"))
                      : err(out.error()));
    }
    Result<BcsSaveGame> c = load_bcs_savegame(gd);
    report("live_gamedata_convenience_load_sdv19", c.ok() && c.value().save_data_version == 19,
           c.ok() ? "sdv=" + std::to_string(c.value().save_data_version) : err(c.error()));
  }
  // ---- 2. run2 ----
  {
    Result<BcsSaveGameFile> f = load_bcs_savegame_file(gd2);
    bool ok = f.ok() && f.value().game.save_data_version == 19;
    std::string detail = f.ok() ? ("sdv=" + std::to_string(f.value().game.save_data_version) +
                                   " ticks=" + std::to_string(f.value().game.last_saved_time))
                                : err(f.error());
    if (ok) {
      Result<std::string> out = save_bcs_savegame_file(f.value());
      ok = out.ok() && out.value() == gd2;
      detail += " resave_equal=" + std::string(out.ok() && out.value() == gd2 ? "1" : "0");
    }
    report("live_gamedata_run2_roundtrip", ok, detail);
  }
  // ---- 3. live SystemData v1 en ----
  {
    Result<BcsSystemSaveFile> f = load_bcs_system_save_file(sd);
    bool ok = f.ok() && f.value().data.save_data_version == 1 && f.value().data.culture_name == "en";
    std::string detail = f.ok() ? ("sdv=" + std::to_string(f.value().data.save_data_version) +
                                   " culture=" + f.value().data.culture_name)
                                : err(f.error());
    if (ok) {
      Result<std::string> out = save_bcs_system_save_file(f.value());
      ok = out.ok() && out.value() == sd;
      detail += " resave_equal=" + std::string(out.ok() && out.value() == sd ? "1" : "0");
    }
    report("live_systemdata_roundtrip", ok, detail);
  }
  // ---- 4. fixtures: future SaveDataVersion=4 + FileVersion=4 ----
  {
    const std::string future = read_bytes(fixtures / "bcs_savegame_future_data_version.sav");
    const std::string fv4 = read_bytes(fixtures / "bcs_savegame_file_version4.sav");
    report("fixtures_present", !future.empty() && !fv4.empty(),
           "future=" + std::to_string(future.size()) + " fv4=" + std::to_string(fv4.size()));
    {
      Result<BcsSaveGameFile> f = load_bcs_savegame_file(future);
      bool ok = f.ok() && f.value().game.save_data_version == 4;
      std::string d = f.ok() ? "sdv=" + std::to_string(f.value().game.save_data_version) : err(f.error());
      if (ok) {
        Result<std::string> out = save_bcs_savegame_file(f.value());
        ok = out.ok() && out.value() == future;
        d += " resave_equal=" + std::string(out.ok() && out.value() == future ? "1" : "0");
      }
      report("fixture_future_dataversion_accepted_preserved", ok, d);
    }
    {
      Result<GvasDocument> strict = parse_gvas(fv4);
      report("fixture_fv4_strict_parse_rejects", !strict.ok() && strict.error().code == dg::save::ErrorCode::UnsupportedVersion,
             strict.ok() ? "strict accepted" : err(strict.error()));
      Result<BcsSaveGameFile> f = load_bcs_savegame_file(fv4);
      bool ok = f.ok() && f.value().header.file_version == 4;
      std::string d = f.ok() ? "fv=" + std::to_string(f.value().header.file_version) : err(f.error());
      if (ok) {
        Result<std::string> out = save_bcs_savegame_file(f.value());
        ok = out.ok() && out.value() == fv4;
        d += " resave_equal=" + std::string(out.ok() && out.value() == fv4 ? "1" : "0");
      }
      report("fixture_fv4_default_load_accepted_header_preserved", ok, d);
    }
  }
  // ---- 5. synthetic header mutations ----
  {
    std::string v999 = gd;
    wr_u32(v999, 4, 999);
    Result<BcsSaveGameFile> f = load_bcs_savegame_file(v999);
    bool ok = f.ok() && f.value().header.file_version == 999;
    std::string d = f.ok() ? "fv=" + std::to_string(f.value().header.file_version) : err(f.error());
    if (ok) {
      Result<std::string> out = save_bcs_savegame_file(f.value());
      ok = out.ok() && out.value() == v999;
      d += " resave_equal=" + std::string(out.ok() && out.value() == v999 ? "1" : "0");
    }
    report("synthetic_fileversion_999_accepted_preserved", ok, d);

    std::string lowpkg = gd;
    wr_u32(lowpkg, 4, 4);       // FileVersion 4
    wr_u32(lowpkg, 8, 0);       // UE4 package version 0
    wr_u32(lowpkg, 12, 0);      // UE5 package version 0
    Result<BcsSaveGameFile> f2 = load_bcs_savegame_file(lowpkg);
    bool ok2 = f2.ok() && f2.value().header.file_version == 4 &&
               f2.value().header.ue4_version == 0 && f2.value().header.ue5_version == 0;
    std::string d2 = f2.ok() ? ("fv=" + std::to_string(f2.value().header.file_version) +
                                " ue4=" + std::to_string(f2.value().header.ue4_version) +
                                " ue5=" + std::to_string(f2.value().header.ue5_version))
                             : err(f2.error());
    if (ok2) {
      Result<std::string> out = save_bcs_savegame_file(f2.value());
      ok2 = out.ok() && out.value() == lowpkg;
      d2 += " resave_equal=" + std::string(out.ok() && out.value() == lowpkg ? "1" : "0");
    }
    report("synthetic_fv4_zero_package_versions_accepted_preserved", ok2, d2);

    std::string v2 = gd;
    wr_u32(v2, 4, 2);
    Result<BcsSaveGameFile> f3 = load_bcs_savegame_file(v2);
    report("synthetic_fileversion_2_rejected_tolerant", !f3.ok() && f3.error().code == dg::save::ErrorCode::UnsupportedVersion,
           f3.ok() ? "accepted" : err(f3.error()));

    std::string badmagic = gd;
    badmagic[0] = 'X';
    Result<BcsSaveGameFile> f4 = load_bcs_savegame_file(badmagic);
    report("corrupt_magic_rejected", !f4.ok() && f4.error().code == dg::save::ErrorCode::InvalidEnvelope,
           f4.ok() ? "accepted" : err(f4.error()));

    Result<BcsSaveGameFile> f5 = load_bcs_savegame_file(gd.substr(0, gd.size() / 2));
    report("truncated_rejected", !f5.ok(), f5.ok() ? "accepted" : err(f5.error()));
  }
  // ---- 6. writer defaults / negative and future SDV ----
  {
    BcsSaveGame g;
    g.save_data_version = -1;
    Result<std::string> neg = save_bcs_savegame(g);
    report("negative_sdv_rejected_validation", !neg.ok() && neg.error().code == dg::save::ErrorCode::ValidationFailed,
           neg.ok() ? "accepted" : err(neg.error()));
    g.save_data_version = 4;
    Result<std::string> fut = save_bcs_savegame(g);
    report("writer_sdv4_allowed_no_cap", fut.ok(), fut.ok() ? "bytes=" + std::to_string(fut.value().size()) : err(fut.error()));
    if (fut.ok()) {
      Result<BcsSaveGameFile> back = load_bcs_savegame_file(fut.value());
      report("writer_sdv4_roundtrip", back.ok() && back.value().game.save_data_version == 4,
             back.ok() ? "sdv=" + std::to_string(back.value().game.save_data_version) : err(back.error()));
    }
    BcsSaveGame fresh;
    fresh.save_data_version = 19;
    Result<std::string> fresh_out = save_bcs_savegame(fresh);
    uint32_t hdr_fv = fresh_out.ok() ? rd_u32(fresh_out.value(), 4) : 0;
    report("writer_emits_header_fileversion_3", fresh_out.ok() && hdr_fv == 3 && fresh_out.value().compare(0, 4, "GVAS") == 0,
           fresh_out.ok() ? ("bytes=" + std::to_string(fresh_out.value().size()) + " fv=" + std::to_string(hdr_fv)) : err(fresh_out.error()));

    BcsSystemSaveFile s;
    s.data.save_data_version = 19;
    s.data.culture_name = "en";
    Result<std::string> s_out = save_bcs_system_save_file(s);
    Result<BcsSystemSaveFile> s_back = s_out.ok() ? load_bcs_system_save_file(s_out.value())
                                                  : Result<BcsSystemSaveFile>::failure(s_out.error());
    report("system_writer_sdv19_accepted_preserved",
           s_out.ok() && s_back.ok() && s_back.value().data.save_data_version == 19 &&
               s_back.value().data.culture_name == "en",
           s_back.ok() ? "sdv=" + std::to_string(s_back.value().data.save_data_version) +
                             " culture=" + s_back.value().data.culture_name
                       : err(s_back.error()));
    s.data.save_data_version = -5;
    Result<std::string> s_neg = save_bcs_system_save_file(s);
    report("system_negative_sdv_rejected", !s_neg.ok() && s_neg.error().code == dg::save::ErrorCode::ValidationFailed,
           s_neg.ok() ? "accepted" : err(s_neg.error()));
  }
  // ---- 7. INI live + fresh shape ----
  {
    Result<IniDocument> doc = IniDocument::parse(ini);
    report("live_ini_parse_roundtrip", doc.ok() && doc.value().serialize() == ini,
           doc.ok() ? ("bytes=" + std::to_string(doc.value().serialize().size()) +
                       " sections=" + std::to_string(count_sections(doc.value())) +
                       " keys=" + std::to_string(count_kv(doc.value())))
                    : err(doc.error()));
    if (doc.ok()) {
      std::vector<std::string> unknown;
      Result<BcsGameUserSettings> typed = bcs_game_user_settings_from_ini(doc.value(), &unknown);
      bool ok = typed.ok();
      std::string d = typed.ok() ? ("unknown_keys=" + std::to_string(unknown.size()) +
                                    " borderless_x=" + std::to_string(typed.value().borderless_render_resolution_x) +
                                    " borderless_y=" + std::to_string(typed.value().borderless_render_resolution_y))
                                 : err(typed.error());
      if (ok) {
        Result<void> ap = apply_bcs_game_user_settings_to_ini(doc.value(), typed.value(), true);
        ok = ap.ok() && doc.value().serialize() == ini;
        d += " reapply_live_equal=" + std::string(ap.ok() && doc.value().serialize() == ini ? "1" : "0");
      }
      report("live_ini_typed_read_and_reapply_noop", ok, d);
    }
    IniDocument fresh;
    fresh.newline = "\r\n";
    BcsGameUserSettings defaults;
    Result<void> ap = apply_bcs_game_user_settings_to_ini(fresh, defaults, true);
    std::string fresh_out = fresh.serialize();
    report("fresh_ini_written_bcs_section_16_keys",
           ap.ok() && fresh.has_section(kBcsGameUserSettingsIniSection) &&
               fresh.keys(kBcsGameUserSettingsIniSection).size() == 16,
           "bytes=" + std::to_string(fresh_out.size()) +
               " sections=" + std::to_string(count_sections(fresh)) +
               " keys=" + std::to_string(count_kv(fresh)) +
               " has_metadata=" + std::string(fresh_out.find(";METADATA") != std::string::npos ? "1" : "0") +
               " has_scalability=" + std::string(fresh.has_section(kBcsScalabilityGroupsIniSection) ? "1" : "0") +
               " borderless_x=" + std::to_string(defaults.borderless_render_resolution_x) +
               " borderless_y=" + std::to_string(defaults.borderless_render_resolution_y));
  }
  // ---- 8. BcsBootSaveStore (src/runtime/bcs_runtime.cpp, NOT in owner diff) ----
  {
    std::error_code ec;
    // (a) live SystemData v1/en loaded then saved by BcsBootSaveStore
    fs::path d1 = tmp / "boot_live";
    fs::remove_all(d1, ec);
    write_bytes(d1 / "SystemData.sav", sd);
    BcsPaths paths1 = bcs_runtime_paths("", d1.generic_string(), "");
    BcsBootSaveStore store1(paths1);
    auto r1 = store1.load();
    bool load_ok = r1.status == dg::gameplay::boot::BootSaveStatus::Ok && store1.loaded_version() == 1 &&
                   r1.data.language_code == "en";
    report("boot_store_live_systemdata_v1_load",
           load_ok,
           "status=" + std::to_string(static_cast<int>(r1.status)) +
               " loaded_version=" + std::to_string(store1.loaded_version()) +
               " lang=" + r1.data.language_code + " err=" + r1.error);
    std::string save_err;
    bool saved = store1.save(r1.data, &save_err);
    int after_version = store1.loaded_version();
    std::string disk = read_bytes(d1 / "SystemData.sav");
    Result<BcsSystemSaveFile> disk_parsed = load_bcs_system_save_file(disk);
    int disk_sdv = disk_parsed.ok() ? disk_parsed.value().data.save_data_version : -1;
    report("boot_store_live_v1_resave_preserves_1",
           saved && after_version == 1 && disk_sdv == 1 && disk == sd,
           "saved=" + std::string(saved ? "1" : "0") + " loaded_version=" + std::to_string(after_version) +
               " disk_sdv=" + std::to_string(disk_sdv) +
               " byte_equal_live=" + std::string(disk == sd ? "1" : "0") + " err=" + save_err);

    // (b) fresh SystemData save by BcsBootSaveStore: original writes literal 1
    fs::path d2 = tmp / "boot_fresh";
    fs::remove_all(d2, ec);
    BcsPaths paths2 = bcs_runtime_paths("", d2.generic_string(), "");
    BcsBootSaveStore store2(paths2);
    dg::gameplay::boot::BootSystemData data2;
    data2.has_played_boot_flow = true;
    data2.has_saved_language = true;
    data2.language_code = "en";
    std::string err2;
    bool saved2 = store2.save(data2, &err2);
    std::string disk2 = read_bytes(d2 / "SystemData.sav");
    Result<BcsSystemSaveFile> p2 = load_bcs_system_save_file(disk2);
    int fresh_sdv = p2.ok() ? p2.value().data.save_data_version : -1;
    report("boot_store_fresh_systemdata_writes_1_like_original",
           saved2 && fresh_sdv == 1,
           "saved=" + std::string(saved2 ? "1" : "0") + " loaded_version=" + std::to_string(store2.loaded_version()) +
               " disk_sdv=" + std::to_string(fresh_sdv) + " bytes=" + std::to_string(disk2.size()) + " err=" + err2);

    // (c) SystemData with SaveDataVersion=19: original loader has no cap
    fs::path d3 = tmp / "boot_v19";
    fs::remove_all(d3, ec);
    BcsSystemSaveFile hi;
    hi.data.save_data_version = 19;
    hi.data.culture_name = "en";
    Result<std::string> hi_bytes = save_bcs_system_save_file(hi);
    write_bytes(d3 / "SystemData.sav", hi_bytes.value());
    BcsPaths paths3 = bcs_runtime_paths("", d3.generic_string(), "");
    BcsBootSaveStore store3(paths3);
    auto r3 = store3.load();
    report("boot_store_accepts_systemdata_sdv19_no_cap",
           r3.status == dg::gameplay::boot::BootSaveStatus::Ok && store3.loaded_version() == 19 &&
               !store3.refuse_overwrite_newer(),
           "status=" + std::to_string(static_cast<int>(r3.status)) +
               " loaded_version=" + std::to_string(store3.loaded_version()) +
               " refuse_overwrite_newer=" + std::string(store3.refuse_overwrite_newer() ? "1" : "0") +
               " err=" + r3.error);
  }

  std::cout << "probe summary: " << g_pass << " PASS, " << g_fail << " FAIL\n";
  return g_fail == 0 ? 0 : 1;
}
