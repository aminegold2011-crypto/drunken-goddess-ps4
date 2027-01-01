// agent-43 review probe for agent-30 working-tree save diff (a520f1f1 + 6 files:
// bcs_save.hpp, gvas.hpp, save_io.hpp, bcs_save.cpp, gvas.cpp, save_io.cpp).
//
// This source only compiles against a tree that already exposes the new
// tolerant API (GvasParseOptions / load_bcs_*_tolerant) and the save_io
// directory helpers, i.e. the owner's fix branch; it is committed as review
// evidence and is NOT wired into the baseline CMake build.  Compile example:
//   g++ -std=c++17 -O1 -I <owner_tree>/src/save/include -I src/save/include \
//       tools/rev/fix10_agent43_owner_diff_review.cpp \
//       <owner_tree>/src/save/src/{gvas,bcs_save,save_io}.cpp -o owner_review_probe.exe
// Usage: owner_review_probe.exe <root containing src/save/tests/fixtures and
//        original_live/{GameData_live.sav,SystemData.sav,GameUserSettings.ini}>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <string>
#include <vector>

#include "dg/save/bcs_save.hpp"
#include "dg/save/gvas.hpp"
#include "dg/save/save_io.hpp"

namespace fs = std::filesystem;
using namespace dg::save;

static int g_fail = 0;
static void check(const std::string& name, bool ok, const std::string& detail) {
  if (!ok) ++g_fail;
  std::printf("%s\t%s\t%s\n", ok ? "PASS" : "FAIL", name.c_str(), detail.c_str());
}

static std::string readf(const fs::path& p) {
  std::ifstream in(p, std::ios::binary);
  return std::string((std::istreambuf_iterator<char>(in)), std::istreambuf_iterator<char>());
}

int main(int argc, char** argv) {
  if (argc < 2) return 2;
  const fs::path root = argv[1];
  const fs::path fixtures = root / "src/save/tests/fixtures";
  const fs::path live = root / "original_live";

  // 1. strict v4 refusal unchanged
  const std::string v4 = readf(fixtures / "bcs_savegame_file_version4.sav");
  {
    auto r = parse_gvas(v4);
    check("strict_v4_refused", !r.ok() && r.error().code == ErrorCode::UnsupportedVersion,
          r.ok() ? "unexpected ok" : r.error().message);
  }
  // 2. tolerant v4 accepted and header version preserved on re-save
  {
    GvasParseOptions opt; opt.tolerant_version = true;
    auto r = parse_gvas(v4, opt);
    if (!r.ok()) {
      check("tolerant_v4_parse", false, r.error().message);
    } else {
      const int fv = r.value().header.file_version;
      auto out = serialize_gvas(r.value());
      bool identical = out.ok() && out.value() == v4;
      check("tolerant_v4_parse", fv == 4, "file_version=" + std::to_string(fv));
      check("tolerant_v4_resave_bytes", identical,
            "bytes=" + std::to_string(out.ok() ? out.value().size() : 0) +
                " expected=" + std::to_string(v4.size()));
      auto lf = load_bcs_savegame_file_tolerant(v4);
      check("tolerant_v4_typed", lf.ok(), lf.ok() ? "loaded" : lf.error().message);
    }
  }
  // 3. tolerant v3 header with low package versions (original loader has no floor)
  {
    GvasParseOptions opt; opt.tolerant_version = true;
    // patch UE4/UE5 fields (offsets 8 and 12 in GVAS header)
    std::string low = readf(fixtures / "bcs_savegame_scalars.sav");
    low[8] = low[9] = low[10] = low[11] = 0;
    low[12] = low[13] = low[14] = low[15] = 0;
    auto strict = parse_gvas(low);
    auto tol = parse_gvas(low, opt);
    check("strict_low_pkg_refused", !strict.ok() && strict.error().code == ErrorCode::UnsupportedVersion,
          strict.ok() ? "unexpected ok" : strict.error().message);
    check("tolerant_low_pkg_ok", tol.ok(), tol.ok() ? "ok" : tol.error().message);
  }
  // 4. FileVersion < 3 refused by tolerant
  for (int fv : {2, 0}) {
    std::string older = readf(fixtures / "bcs_savegame_scalars.sav");
    older[4] = static_cast<char>(fv); older[5] = older[6] = older[7] = 0;
    GvasParseOptions opt; opt.tolerant_version = true;
    auto r = parse_gvas(older, opt);
    check("tolerant_fv" + std::to_string(fv) + "_refused",
          !r.ok() && r.error().code == ErrorCode::UnsupportedVersion,
          r.ok() ? "unexpected ok" : r.error().message);
  }
  // 5. tolerant truncated
  {
    GvasParseOptions opt; opt.tolerant_version = true;
    auto r = parse_gvas(v4.substr(0, 100), opt);
    check("tolerant_truncated_refused", !r.ok() && r.error().code == ErrorCode::ParseError,
          r.ok() ? "unexpected ok" : r.error().message);
  }
  // 6. live original SaveDataVersion=19 via tolerant typed load (the real test)
  const std::string gd1 = readf(live / "GameData_live.sav");
  {
    GvasParseOptions opt; opt.tolerant_version = true;
    auto p = parse_gvas(gd1, opt);
    check("live_gd_container", p.ok(), p.ok() ? "ok" : p.error().message);
    auto lf = load_bcs_savegame_file_tolerant(gd1);
    check("live_gd_typed_tolerant", lf.ok(),
          lf.ok() ? "loaded sdv=" + std::to_string(lf.value().game.save_data_version)
                  : lf.error().message);
    auto ls = load_bcs_savegame_file(gd1);
    check("live_gd_typed_strict", ls.ok(), ls.ok() ? "loaded" : ls.error().message);
  }
  // 7. live SystemData v1/en tolerant + strict + byte-exact re-save
  const std::string sys = readf(live / "SystemData.sav");
  {
    auto s = load_bcs_system_save_file(sys);
    auto t = load_bcs_system_save_file_tolerant(sys);
    bool exact = false;
    if (t.ok()) {
      auto sv = save_bcs_system_save_file(t.value());
      exact = sv.ok() && sv.value() == sys;
    }
    check("live_sys_strict", s.ok(), s.ok() ? "culture=" + s.value().data.culture_name : s.error().message);
    check("live_sys_tolerant_exact", t.ok() && exact,
          t.ok() ? "culture=" + t.value().data.culture_name +
                       " version=" + std::to_string(t.value().data.save_data_version)
                 : t.error().message);
  }
  // 8. future SaveDataVersion=4 fixture via tolerant
  {
    auto t = load_bcs_savegame_file_tolerant(readf(fixtures / "bcs_savegame_future_data_version.sav"));
    check("future_sdv4_tolerant", t.ok(), t.ok() ? "loaded" : t.error().message);
  }
  // 9. scalars fixture round-trip via tolerant
  {
    const std::string sc = readf(fixtures / "bcs_savegame_scalars.sav");
    auto t = load_bcs_savegame_file_tolerant(sc);
    std::string out;
    if (t.ok()) {
      auto sv = save_bcs_savegame_file(t.value());
      if (sv.ok()) out = sv.take();
    }
    check("scalars_roundtrip_tolerant", t.ok() && out == sc,
          t.ok() ? "bytes=" + std::to_string(out.size()) : t.error().message);
  }
  // 10. save_io helpers
  {
    const fs::path dir = root / "io_probe";
    std::error_code ec;
    fs::remove_all(dir, ec);
    fs::create_directories(dir / "sub", ec);
    check("directory_exists_dir", directory_exists(dir.string()), "");
    check("directory_exists_file", !directory_exists((dir / "f.txt").string()), "");
    check("directory_exists_missing", !directory_exists((dir / "nope").string()), "");
    std::ofstream(dir / "b.txt") << "b";
    std::ofstream(dir / "a.txt") << "a";
    std::ofstream(dir / "sub" / "c.txt") << "c";
    auto l = list_directory(dir.string());
    bool names_ok = l.ok() && l.names.size() == 3 && l.names[0] == "a.txt" &&
                    l.names[1] == "b.txt" && l.names[2] == "sub";
    check("list_directory_sorted", names_ok,
          l.ok() ? "n=" + std::to_string(l.names.size()) +
                       (l.names.empty() ? "" : " first=" + l.names[0] + " last=" + l.names.back())
                 : l.detail);
    auto miss = list_directory((dir / "missing").string());
    check("list_directory_missing", !miss.ok() && miss.code == ErrorCode::NotFound, miss.detail);
    auto filedir = list_directory((dir / "a.txt").string());
    check("list_directory_on_file", !filedir.ok() && filedir.code == ErrorCode::NotFound,
          filedir.detail);
    auto rm_nonempty = remove_directory(dir.string());
    check("remove_directory_nonempty", !rm_nonempty.ok() && rm_nonempty.error().code == ErrorCode::IoError,
          rm_nonempty.ok() ? "unexpected ok" : rm_nonempty.error().message);
    auto rm_missing = remove_directory((dir / "nope").string());
    check("remove_directory_missing_ok", rm_missing.ok(),
          rm_missing.ok() ? "ok" : rm_missing.error().message);
    std::error_code ec2;
    fs::remove_all(dir / "sub", ec2);
    fs::remove(dir / "a.txt", ec2);
    fs::remove(dir / "b.txt", ec2);
    auto rm_empty = remove_directory(dir.string());
    check("remove_directory_empty_ok", rm_empty.ok(),
          rm_empty.ok() ? "ok" : rm_empty.error().message);
  }
  std::printf("SUMMARY failures=%d\n", g_fail);
  return g_fail == 0 ? 0 : 1;
}
