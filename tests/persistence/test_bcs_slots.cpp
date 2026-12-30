// Tests for the wave-5 recovered BCS save-slot store (p19 helper slice,
// agent-52).  Verifies SystemData.sav / GameData.sav decoding through the
// typed codecs: byte-exact round-trip of captured/probe-identical fixtures,
// unknown forward-property preservation, corrupt/newer refusal policies and
// the unconfirmed ChallengeData class policy.
#include <chrono>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>
#include <system_error>
#include <vector>

#include "dg/persistence/bcs_slots.hpp"
#include "dg/save/bcs_save.hpp"
#include "dg/save/gvas.hpp"
#include "test_harness.h"

#ifndef DG_P19_REPO_ROOT
#define DG_P19_REPO_ROOT "."
#endif

namespace {

using dg::persistence::BcsSlotProbe;
using dg::persistence::BcsSlotState;
using dg::persistence::BcsSlotStore;

std::string repo_root() { return DG_P19_REPO_ROOT; }

std::string fixture_path(const std::string& name) {
  return repo_root() + "/src/save/tests/fixtures/" + name;
}

std::string vector_path(const std::string& name) {
  return repo_root() + "/tests/gameplay/save_vectors/" + name;
}

bool read_bytes(const std::string& path, std::string& out) {
  std::ifstream in(path, std::ios::binary);
  if (!in) return false;
  std::ostringstream buf;
  buf << in.rdbuf();
  if (in.bad()) return false;
  out = buf.str();
  return true;
}

bool write_bytes(const std::string& path, const std::string& bytes) {
  std::ofstream out(path, std::ios::binary | std::ios::trunc);
  if (!out) return false;
  out.write(bytes.data(), static_cast<std::streamsize>(bytes.size()));
  return out.good();
}

bool path_exists(const std::string& path) {
  std::error_code ec;
  return std::filesystem::exists(path, ec);
}

class TempDir {
 public:
  explicit TempDir(const std::string& tag) {
    static int counter = 0;
    const auto stamp =
        std::chrono::steady_clock::now().time_since_epoch().count();
    path_ = std::filesystem::temp_directory_path() /
            ("dg_bcs_slots_" + tag + "_" + std::to_string(stamp) + "_" +
             std::to_string(++counter));
    std::error_code ec;
    std::filesystem::create_directories(path_, ec);
  }
  ~TempDir() {
    std::error_code ec;
    std::filesystem::remove_all(path_, ec);
  }
  std::string str() const { return path_.generic_string(); }
  std::string save_root() const { return (path_ / "save").generic_string(); }

 private:
  std::filesystem::path path_;
};

dg::save::GvasProperty make_int_prop(const std::string& name, int32_t value) {
  dg::save::GvasProperty p;
  p.name = dg::save::GvasFString::from_text(name);
  p.type_tree.name = "IntProperty";
  p.value.kind = dg::save::GvasKind::Int;
  p.value.int_value = value;
  return p;
}

dg::save::GvasProperty make_str_prop(const std::string& name,
                                     const std::string& value) {
  dg::save::GvasProperty p;
  p.name = dg::save::GvasFString::from_text(name);
  p.type_tree.name = "StrProperty";
  p.value.kind = dg::save::GvasKind::Str;
  p.value.string_value = dg::save::GvasFString::from_text(value);
  return p;
}

std::string make_system_gvas_bytes(int32_t version,
                                   const std::string& culture) {
  dg::save::GvasDocument doc =
      dg::save::make_gvas_document("/Script/Bacchus.BCS_SystemSaveGame");
  doc.properties.push_back(make_int_prop("SaveDataVersion", version));
  if (!culture.empty()) {
    doc.properties.push_back(make_str_prop("CultureName", culture));
  }
  dg::save::Result<std::string> encoded = dg::save::serialize_gvas(doc);
  return encoded.ok() ? encoded.value() : std::string();
}

std::string make_savegame_gvas_bytes(int32_t version) {
  dg::save::GvasDocument doc =
      dg::save::make_gvas_document("/Script/Bacchus.BCS_SaveGame");
  doc.properties.push_back(make_int_prop("SaveDataVersion", version));
  doc.properties.push_back(make_int_prop("Coins", 77));
  dg::save::Result<std::string> encoded = dg::save::serialize_gvas(doc);
  return encoded.ok() ? encoded.value() : std::string();
}

}  // namespace

DG_TEST(bcs_slots_fresh_roundtrip_and_paths) {
  const TempDir tmp("fresh");
  const dg::save::BcsPaths paths =
      dg::save::bcs_paths_for_host("", tmp.save_root());
  BcsSlotStore store(paths);
  DG_CHECK_EQ(store.system_path(), tmp.save_root() + "/SystemData.sav");
  DG_CHECK_EQ(store.profile_path(), tmp.save_root() + "/GameData.sav");
  DG_CHECK_EQ(store.challenge_path(), tmp.save_root() + "/ChallengeData.sav");

  dg::save::BcsSystemSaveFile system_out;
  BcsSlotProbe p = store.load_system(system_out);
  DG_CHECK(p.state == BcsSlotState::NotFound);
  DG_CHECK(!store.refuse_system_newer());
  DG_CHECK(!p.ok());
  dg::save::BcsSaveGameFile profile_out;
  p = store.load_profile(profile_out);
  DG_CHECK(p.state == BcsSlotState::NotFound);
  DG_CHECK(!store.refuse_profile_newer());

  // Fresh SystemData.sav: default header + current SaveDataVersion=3.
  dg::save::BcsSystemSaveFile sys = dg::persistence::make_current_system_file();
  DG_CHECK_EQ(sys.data.save_data_version, 3);
  DG_CHECK(sys.header == dg::save::default_gvas_header());
  sys.data.culture_name = "ja";
  std::string error = "stale";
  DG_CHECK(store.save_system(sys, &error));
  DG_CHECK(error.empty());
  DG_CHECK(path_exists(store.system_path()));
  DG_CHECK(!path_exists(store.system_path() + ".tmp"));
  const BcsSlotProbe saved = store.last_system();
  DG_CHECK(saved.state == BcsSlotState::Ok);
  DG_CHECK_EQ(saved.data_version, 3);
  DG_CHECK(saved.file_size > 100);

  DG_CHECK(store.load_system(system_out).state == BcsSlotState::Ok);
  DG_CHECK_EQ(system_out.data.save_data_version, 3);
  DG_CHECK_EQ(system_out.data.culture_name, std::string("ja"));
  std::string system_bytes;
  DG_CHECK(read_bytes(store.system_path(), system_bytes));
  DG_CHECK(system_bytes.compare(0, 4, "GVAS") == 0);
  // load -> save without edits is byte-exact.
  DG_CHECK(store.save_system(system_out, &error));
  std::string system_again;
  DG_CHECK(read_bytes(store.system_path(), system_again));
  DG_CHECK_EQ(system_again, system_bytes);

  // Fresh GameData.sav through make_current_profile_file().
  dg::save::BcsSaveGameFile profile =
      dg::persistence::make_current_profile_file();
  DG_CHECK_EQ(profile.game.save_data_version, 3);
  profile.game.coins = 42;
  profile.game.lp = 7;
  profile.game.player_level = 2;
  profile.game.difficulty = dg::save::BcsDifficulty::Hard;
  profile.game.unlocked_drink_ids = {1, 2, 3};
  profile.game.last_saved_time = 0x0123456789ABCDEFULL;
  DG_CHECK(store.save_profile(profile, &error));
  DG_CHECK(error.empty());
  DG_CHECK(path_exists(store.profile_path()));
  DG_CHECK(!path_exists(store.profile_path() + ".tmp"));

  DG_CHECK(store.load_profile(profile_out).state == BcsSlotState::Ok);
  DG_CHECK(profile_out.game == profile.game);
  DG_CHECK(profile_out.header == profile.header);
  std::string profile_bytes;
  DG_CHECK(read_bytes(store.profile_path(), profile_bytes));
  DG_CHECK(profile_bytes.size() > 100);
  DG_CHECK(profile_bytes.compare(0, 4, "GVAS") == 0);
  DG_CHECK(store.save_profile(profile_out, &error));
  std::string profile_again;
  DG_CHECK(read_bytes(store.profile_path(), profile_again));
  DG_CHECK_EQ(profile_again, profile_bytes);

  // ChallengeData.sav: presence only, class unconfirmed (p12-open-7).
  DG_CHECK(store.probe_challenge().state == BcsSlotState::NotFound);
  const std::string challenge = "unparsed challenge bytes";
  DG_CHECK(write_bytes(store.challenge_path(), challenge));
  const BcsSlotProbe cp = store.probe_challenge();
  DG_CHECK(cp.state == BcsSlotState::UnresolvedClass);
  DG_CHECK_EQ(cp.file_size, challenge.size());
  DG_CHECK(cp.detail.find("p12-open-7") != std::string::npos);
  DG_CHECK(!path_exists(store.challenge_path() + ".tmp"));
}

DG_TEST(bcs_slots_profile_fixtures_roundtrip_and_classification) {
  struct Case {
    const char* name;
    bool from_vectors;
    BcsSlotState expected;
  };
  const Case cases[] = {
      {"bcs_savegame_default.sav", false, BcsSlotState::Ok},
      {"bcs_savegame_scalars.sav", false, BcsSlotState::Ok},
      {"bcs_savegame_search_state.sav", false, BcsSlotState::Ok},
      {"bcs_savegame_soul_array.sav", false, BcsSlotState::Ok},
      {"bcs_savegame_map_int_int.sav", false, BcsSlotState::Ok},
      {"bcs_savegame_map_name_int.sav", false, BcsSlotState::Ok},
      {"bcs_savegame_unknown_field.sav", false, BcsSlotState::Ok},
      {"bcs_savegame_future_data_version.sav", false,
       BcsSlotState::UnsupportedNewer},
      {"bcs_savegame_file_version4.sav", false,
       BcsSlotState::UnsupportedNewer},
      {"p12_file_version2.sav", true, BcsSlotState::UnsupportedNewer},
      {"p12_savegame_forward_props.sav", true, BcsSlotState::Ok},
      {"p12_savegame_search_populated.sav", true, BcsSlotState::Ok},
  };
  for (const Case& c : cases) {
    const TempDir tmp("profile_fixture");
    const dg::save::BcsPaths paths =
        dg::save::bcs_paths_for_host("", tmp.save_root());
    BcsSlotStore store(paths);
    std::string bytes;
    DG_CHECK(read_bytes(c.from_vectors ? vector_path(c.name)
                                       : fixture_path(c.name),
                        bytes));
    std::filesystem::create_directories(tmp.save_root());
    DG_CHECK(write_bytes(store.profile_path(), bytes));

    dg::save::BcsSaveGameFile out;
    const BcsSlotProbe probe = store.load_profile(out);
    DG_CHECK(probe.state == c.expected);
    if (c.expected == BcsSlotState::Ok) {
      DG_CHECK_EQ(probe.file_size, bytes.size());
      DG_CHECK_EQ(probe.detail.rfind("GameData.sav version=", 0), std::size_t{0});
      DG_CHECK(!store.refuse_profile_newer());
      // Byte-exact load -> save round-trip for every valid fixture.
      std::string error;
      DG_CHECK(store.save_profile(out, &error));
      std::string after;
      DG_CHECK(read_bytes(store.profile_path(), after));
      DG_CHECK_EQ(after, bytes);
      // Re-open through a fresh store: identical typed values.
      BcsSlotStore reopened(paths);
      dg::save::BcsSaveGameFile again;
      DG_CHECK(reopened.load_profile(again).state == BcsSlotState::Ok);
      DG_CHECK(again.game == out.game);
      DG_CHECK(again.header == out.header);
    } else {
      // Newer/unsupported fixtures: overwrite refused, bytes untouched.
      DG_CHECK(store.refuse_profile_newer());
      std::string error;
      DG_CHECK(!store.save_profile(out, &error, true));
      DG_CHECK(error.find("refusing to overwrite newer") != std::string::npos);
      std::string after;
      DG_CHECK(read_bytes(store.profile_path(), after));
      DG_CHECK_EQ(after, bytes);
    }
  }
}

DG_TEST(bcs_slots_system_fixtures_roundtrip_and_classification) {
  struct Case {
    const char* name;
    bool from_vectors;
    const char* culture;
  };
  const Case ok_cases[] = {
      {"bcs_system_default.sav", false, ""},
      {"bcs_system_culture.sav", false, "en-US"},
      {"p12_system_utf16.sav", true, nullptr},
  };
  for (const Case& c : ok_cases) {
    const TempDir tmp("system_fixture");
    const dg::save::BcsPaths paths =
        dg::save::bcs_paths_for_host("", tmp.save_root());
    BcsSlotStore store(paths);
    std::string bytes;
    DG_CHECK(read_bytes(c.from_vectors ? vector_path(c.name)
                                       : fixture_path(c.name),
                        bytes));
    std::filesystem::create_directories(tmp.save_root());
    DG_CHECK(write_bytes(store.system_path(), bytes));

    dg::save::BcsSystemSaveFile out;
    const BcsSlotProbe probe = store.load_system(out);
    DG_CHECK(probe.state == BcsSlotState::Ok);
    DG_CHECK_EQ(probe.file_size, bytes.size());
    DG_CHECK(!store.refuse_system_newer());
    if (c.culture != nullptr) {
      DG_CHECK_EQ(out.data.culture_name, std::string(c.culture));
    } else {
      DG_CHECK(!out.data.culture_name.empty());
    }
    std::string error;
    DG_CHECK(store.save_system(out, &error));
    std::string after;
    DG_CHECK(read_bytes(store.system_path(), after));
    DG_CHECK_EQ(after, bytes);
  }

  // p12_file_version2.sav is refused for the system slot too.
  {
    const TempDir tmp("system_fixture_v2");
    const dg::save::BcsPaths paths =
        dg::save::bcs_paths_for_host("", tmp.save_root());
    BcsSlotStore store(paths);
    std::string bytes;
    DG_CHECK(read_bytes(vector_path("p12_file_version2.sav"), bytes));
    std::filesystem::create_directories(tmp.save_root());
    DG_CHECK(write_bytes(store.system_path(), bytes));
    dg::save::BcsSystemSaveFile out;
    DG_CHECK(store.load_system(out).state == BcsSlotState::UnsupportedNewer);
    DG_CHECK(store.refuse_system_newer());
    std::string error;
    DG_CHECK(!store.save_system(out, &error, true));
    DG_CHECK(error.find("refusing to overwrite newer") != std::string::npos);
    std::string after;
    DG_CHECK(read_bytes(store.system_path(), after));
    DG_CHECK_EQ(after, bytes);
  }
}

DG_TEST(bcs_slots_unknown_forward_properties_survive_edit) {
  const TempDir tmp("forward");
  const dg::save::BcsPaths paths =
      dg::save::bcs_paths_for_host("", tmp.save_root());
  BcsSlotStore store(paths);
  std::string bytes;
  DG_CHECK(read_bytes(vector_path("p12_savegame_forward_props.sav"), bytes));
  std::filesystem::create_directories(tmp.save_root());
  DG_CHECK(write_bytes(store.profile_path(), bytes));

  dg::save::BcsSaveGameFile out;
  const BcsSlotProbe probe = store.load_profile(out);
  DG_CHECK(probe.state == BcsSlotState::Ok);
  DG_CHECK_EQ(probe.data_version, 3);
  DG_CHECK_EQ(out.unknown_properties.size(), std::size_t{2});
  DG_CHECK_EQ(out.unknown_fields.size(), std::size_t{3});
  DG_CHECK_EQ(out.game.coins, 123);  // p12 forward-props vector value
  // Record raw unknown property names/type names before editing.
  std::vector<std::string> unknown_before;
  for (const auto& prop : out.unknown_properties) {
    unknown_before.push_back(prop.name_text() + "|" + prop.type_name());
  }
  DG_CHECK_EQ(unknown_before.size(), std::size_t{2});

  // Edit a known field and save: unknown forward properties + header survive.
  out.game.coins = 999;
  out.game.player_level = 4;
  out.game.save_data_version = dg::save::kCurrentBcsSaveDataVersion;
  std::string error;
  DG_CHECK(store.save_profile(out, &error));

  dg::save::BcsSaveGameFile reloaded;
  BcsSlotStore reopened(paths);
  const BcsSlotProbe reload_probe = reopened.load_profile(reloaded);
  DG_CHECK(reload_probe.state == BcsSlotState::Ok);
  DG_CHECK_EQ(reloaded.game.coins, 999);
  DG_CHECK_EQ(reloaded.game.player_level, 4);
  DG_CHECK_EQ(reloaded.game.save_data_version, 3);
  DG_CHECK(reloaded.header == out.header);
  DG_CHECK_EQ(reloaded.unknown_properties.size(), std::size_t{2});
  DG_CHECK_EQ(reloaded.unknown_fields.size(), std::size_t{3});
  std::vector<std::string> unknown_after;
  for (const auto& prop : reloaded.unknown_properties) {
    unknown_after.push_back(prop.name_text() + "|" + prop.type_name());
  }
  DG_CHECK(unknown_after == unknown_before);
  bool has_future_nested = false;
  for (const auto& field : reloaded.unknown_fields) {
    if (field.find("SearchState.FutureNested") != std::string::npos) {
      has_future_nested = true;
    }
  }
  DG_CHECK(has_future_nested);
}

DG_TEST(bcs_slots_corrupt_newer_and_kind_mismatch_policies) {
  const TempDir tmp("corrupt");
  const dg::save::BcsPaths paths =
      dg::save::bcs_paths_for_host("", tmp.save_root());
  BcsSlotStore store(paths);
  std::filesystem::create_directories(tmp.save_root());

  // 1. Garbage GameData.sav: Corrupt, save refused unless explicitly allowed.
  DG_CHECK(write_bytes(store.profile_path(), "not a gvas file"));
  dg::save::BcsSaveGameFile profile;
  BcsSlotProbe p = store.load_profile(profile);
  DG_CHECK(p.state == BcsSlotState::Corrupt);
  DG_CHECK(p.detail.find("InvalidEnvelope") != std::string::npos);
  DG_CHECK(!store.refuse_profile_newer());
  std::string error;
  DG_CHECK(!store.save_profile(profile, &error));
  DG_CHECK(error.find("refusing to overwrite corrupt") != std::string::npos);
  std::string after;
  DG_CHECK(read_bytes(store.profile_path(), after));
  DG_CHECK_EQ(after, std::string("not a gvas file"));
  // Explicit recovery replaces the damaged profile with a valid v3 file.
  dg::save::BcsSaveGameFile fresh =
      dg::persistence::make_current_profile_file();
  fresh.game.coins = 5;
  DG_CHECK(store.save_profile(fresh, &error, /*allow_replace_corrupt=*/true));
  DG_CHECK(store.load_profile(profile).state == BcsSlotState::Ok);
  DG_CHECK_EQ(profile.game.coins, 5);

  // 2. Truncated profile bytes: Corrupt (ParseError), never accepted.
  std::string valid;
  DG_CHECK(read_bytes(fixture_path("bcs_savegame_scalars.sav"), valid));
  DG_CHECK(write_bytes(store.profile_path(), valid.substr(0, valid.size() - 5)));
  p = store.load_profile(profile);
  DG_CHECK(p.state == BcsSlotState::Corrupt);
  DG_CHECK(p.detail.find("ParseError") != std::string::npos);

  // 3. Wrong class (SystemData bytes in GameData.sav): KindMismatch.
  std::string system_bytes;
  DG_CHECK(read_bytes(fixture_path("bcs_system_culture.sav"), system_bytes));
  DG_CHECK(write_bytes(store.profile_path(), system_bytes));
  p = store.load_profile(profile);
  DG_CHECK(p.state == BcsSlotState::Corrupt);
  DG_CHECK(p.detail.find("KindMismatch") != std::string::npos);

  // 4. Newer SaveDataVersion GameData.sav: UnsupportedNewer + refusal even
  //    when allow_replace_corrupt is true.
  const std::string newer_profile = make_savegame_gvas_bytes(4);
  DG_CHECK(newer_profile.size() > 100);
  DG_CHECK(write_bytes(store.profile_path(), newer_profile));
  p = store.load_profile(profile);
  DG_CHECK(p.state == BcsSlotState::UnsupportedNewer);
  DG_CHECK(store.refuse_profile_newer());
  DG_CHECK(!store.save_profile(fresh, &error, true));
  DG_CHECK(error.find("refusing to overwrite newer") != std::string::npos);
  DG_CHECK(read_bytes(store.profile_path(), after));
  DG_CHECK_EQ(after, newer_profile);

  // 5. Newer SystemData.sav SaveDataVersion=9: UnsupportedNewer + refusal.
  const std::string newer_system = make_system_gvas_bytes(9, "en");
  DG_CHECK(newer_system.size() > 100);
  DG_CHECK(write_bytes(store.system_path(), newer_system));
  dg::save::BcsSystemSaveFile system;
  BcsSlotProbe sp = store.load_system(system);
  DG_CHECK(sp.state == BcsSlotState::UnsupportedNewer);
  DG_CHECK(sp.detail.find("newer") != std::string::npos);
  DG_CHECK(store.refuse_system_newer());
  dg::save::BcsSystemSaveFile fresh_system =
      dg::persistence::make_current_system_file();
  DG_CHECK(!store.save_system(fresh_system, &error, true));
  DG_CHECK(error.find("refusing to overwrite newer") != std::string::npos);
  DG_CHECK(read_bytes(store.system_path(), after));
  DG_CHECK_EQ(after, newer_system);

  // 6. Corrupt SystemData.sav: save refused by default, allowed when the
  //    caller opts into boot recovery.
  DG_CHECK(write_bytes(store.system_path(), "garbage system"));
  sp = store.load_system(system);
  DG_CHECK(sp.state == BcsSlotState::Corrupt);
  DG_CHECK(!store.refuse_system_newer());
  DG_CHECK(!store.save_system(fresh_system, &error));
  DG_CHECK(error.find("refusing to overwrite corrupt") != std::string::npos);
  DG_CHECK(store.save_system(fresh_system, &error, true));
  DG_CHECK(store.load_system(system).state == BcsSlotState::Ok);
  DG_CHECK_EQ(system.data.save_data_version, 3);

  // 7. Directory where a slot file is expected is an IoError, not NotFound.
  const TempDir tmp_dir("io");
  const dg::save::BcsPaths io_paths =
      dg::save::bcs_paths_for_host("", tmp_dir.save_root());
  BcsSlotStore io_store(io_paths);
  std::filesystem::create_directories(io_store.profile_path());
  const BcsSlotProbe io = io_store.probe_profile();
  DG_CHECK(io.state == BcsSlotState::IoError);
  DG_CHECK(io.detail.find("not a regular file") != std::string::npos);
}

int main() {
  const auto& tests = dg::test::registry();
  int failed_tests = 0;
  std::printf("Running %llu dg_bcs_slots tests\n",
              static_cast<unsigned long long>(tests.size()));
  for (const auto& test : tests) {
    const int before = dg::test::failure_count();
    std::printf("[ RUN  ] %s\n", test.name.c_str());
    test.fn();
    const int after = dg::test::failure_count();
    if (after == before) {
      std::printf("[  OK  ] %s\n", test.name.c_str());
    } else {
      std::printf("[ FAIL ] %s (%d failed checks)\n", test.name.c_str(),
                  after - before);
      ++failed_tests;
    }
  }
  const int total = static_cast<int>(tests.size());
  std::printf("Summary: %d/%d tests passed, %d failed checks\n",
              total - failed_tests, total, dg::test::failure_count());
  return failed_tests == 0 ? 0 : 1;
}
