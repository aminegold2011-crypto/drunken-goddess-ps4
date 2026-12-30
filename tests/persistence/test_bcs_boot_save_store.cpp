// Integration tests for BcsBootSaveStore (p19 helper slice, agent-52):
// verifies that the recovered profile slot (GameData.sav / BCS_SaveGame) is
// decoded through the typed codec before enabling Title Continue, instead of
// trusting bare file presence.  Corrupt / empty / foreign-class / newer
// profiles are reported and never enable has_game_save.
#include <chrono>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <sstream>
#include <string>
#include <system_error>

#include "dg/persistence/bcs_slots.hpp"
#include "dg/save/bcs_save.hpp"
#include "dg/save/gvas.hpp"
#include "runtime/bcs_runtime.h"
#include "runtime/runtime_app.h"
#include "test_harness.h"

#ifndef DG_P19_REPO_ROOT
#define DG_P19_REPO_ROOT "."
#endif

namespace {

using namespace dg::app;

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
  std::error_code ec;
  const std::filesystem::path p(path);
  if (p.has_parent_path()) {
    std::filesystem::create_directories(p.parent_path(), ec);
  }
  std::ofstream out(path, std::ios::binary | std::ios::trunc);
  if (!out) return false;
  out.write(bytes.data(), static_cast<std::streamsize>(bytes.size()));
  return out.good();
}

class TempDir {
 public:
  explicit TempDir(const std::string& tag) {
    static int counter = 0;
    const auto stamp =
        std::chrono::steady_clock::now().time_since_epoch().count();
    path_ = std::filesystem::temp_directory_path() /
            ("dg_bcs_boot_store_" + tag + "_" + std::to_string(stamp) + "_" +
             std::to_string(++counter));
    std::error_code ec;
    std::filesystem::create_directories(path_, ec);
  }
  ~TempDir() {
    std::error_code ec;
    std::filesystem::remove_all(path_, ec);
  }
  std::string file(const std::string& name) const {
    return (path_ / name).generic_string();
  }
  std::string save_root(const std::string& name) const {
    return (path_ / name).generic_string();
  }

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

std::string make_savegame_gvas_bytes(int32_t version) {
  dg::save::GvasDocument doc =
      dg::save::make_gvas_document("/Script/Bacchus.BCS_SaveGame");
  doc.properties.push_back(make_int_prop("SaveDataVersion", version));
  doc.properties.push_back(make_int_prop("Coins", 77));
  dg::save::Result<std::string> encoded = dg::save::serialize_gvas(doc);
  return encoded.ok() ? encoded.value() : std::string();
}

std::string boot_script_text() {
  std::string script = "idle 52\n";
  for (int i = 0; i < 22; ++i) script += "press confirm\n";
  return script;
}

struct ProfileCase {
  const char* label;
  std::string bytes;  // empty => do not create GameData.sav
  bool create = true;
  dg::persistence::BcsSlotState expected = dg::persistence::BcsSlotState::Corrupt;
};

}  // namespace

DG_TEST(bcs_boot_store_decodes_profile_slot_for_has_game_save) {
  std::string scalars;
  DG_CHECK(read_bytes(fixture_path("bcs_savegame_scalars.sav"), scalars));
  std::string forward;
  DG_CHECK(read_bytes(vector_path("p12_savegame_forward_props.sav"), forward));
  std::string system_bytes;
  DG_CHECK(read_bytes(fixture_path("bcs_system_culture.sav"), system_bytes));

  ProfileCase cases[] = {
      {"missing", std::string(), false, dg::persistence::BcsSlotState::NotFound},
      {"valid_fixture", scalars, true, dg::persistence::BcsSlotState::Ok},
      {"valid_forward", forward, true, dg::persistence::BcsSlotState::Ok},
      {"garbage", "garbage GameData", true,
       dg::persistence::BcsSlotState::Corrupt},
      {"empty", std::string(), true, dg::persistence::BcsSlotState::Corrupt},
      {"truncated", scalars.substr(0, scalars.size() - 7), true,
       dg::persistence::BcsSlotState::Corrupt},
      {"wrong_class", system_bytes, true,
       dg::persistence::BcsSlotState::Corrupt},
      {"newer_save_data_version", make_savegame_gvas_bytes(4), true,
       dg::persistence::BcsSlotState::UnsupportedNewer},
  };

  int index = 0;
  for (const ProfileCase& c : cases) {
    const TempDir tmp("store_" + std::to_string(index++));
    const dg::save::BcsPaths paths =
        bcs_runtime_paths("", tmp.save_root("save"), "");
    // Seed a valid SystemData.sav so the only variable is GameData.sav.
    DG_CHECK(write_bytes(paths.system_data_path(), system_bytes));
    if (c.create) {
      DG_CHECK(write_bytes(paths.game_data_path(), c.bytes));
    }

    BcsBootSaveStore store(paths);
    const dg::gameplay::boot::BootSaveLoadResult loaded = store.load();
    const bool expect_valid =
        c.expected == dg::persistence::BcsSlotState::Ok;
    DG_CHECK(loaded.status == dg::gameplay::boot::BootSaveStatus::Ok);
    DG_CHECK(loaded.data.has_played_boot_flow);
    DG_CHECK_EQ(loaded.data.has_game_save, expect_valid);
    DG_CHECK_EQ(store.game_save_valid(), expect_valid);
    DG_CHECK_EQ(store.game_data_present(), c.create);
    DG_CHECK(store.game_save_probe().state == c.expected);
    if (c.expected == dg::persistence::BcsSlotState::NotFound) {
      DG_CHECK(store.game_save_probe().detail.find("GameData.sav not found") !=
               std::string::npos);
    }
    if (c.expected == dg::persistence::BcsSlotState::Corrupt) {
      DG_CHECK(store.game_data_present());  // raw presence stays true
      const std::string& detail = store.game_save_probe().detail;
      const std::string label = c.label;
      if (label == "wrong_class") {
        DG_CHECK(detail.find("KindMismatch") != std::string::npos);
      } else if (label == "truncated") {
        DG_CHECK(detail.find("ParseError") != std::string::npos);
      } else {
        DG_CHECK(detail.find("InvalidEnvelope") != std::string::npos);
      }
    }
    if (c.expected == dg::persistence::BcsSlotState::UnsupportedNewer) {
      DG_CHECK(store.game_save_probe().detail.find("newer") !=
               std::string::npos);
    }
    if (c.label == std::string("valid_forward")) {
      DG_CHECK_EQ(store.game_save_probe().data_version, 3);
      DG_CHECK_EQ(store.game_save_probe().unknown_property_count,
                  std::size_t{2});
      DG_CHECK_EQ(store.game_save_probe().unknown_fields.size(),
                  std::size_t{3});
    }
  }
}

DG_TEST(bcs_boot_store_system_corrupt_with_valid_profile_keeps_game_save) {
  const TempDir tmp("system_corrupt_profile_valid");
  const dg::save::BcsPaths paths =
      bcs_runtime_paths("", tmp.save_root("save"), "");
  std::string profile;
  DG_CHECK(read_bytes(fixture_path("bcs_savegame_scalars.sav"), profile));
  DG_CHECK(write_bytes(paths.system_data_path(), "not a gvas file"));
  DG_CHECK(write_bytes(paths.game_data_path(), profile));

  BcsBootSaveStore store(paths);
  const dg::gameplay::boot::BootSaveLoadResult loaded = store.load();
  DG_CHECK(loaded.status == dg::gameplay::boot::BootSaveStatus::Corrupt);
  DG_CHECK(loaded.data.has_game_save);
  DG_CHECK(store.game_save_valid());
  DG_CHECK(store.game_save_probe().state == dg::persistence::BcsSlotState::Ok);
  DG_CHECK(store.last_load_error().find("InvalidEnvelope") != std::string::npos);
}

DG_TEST(bcs_boot_store_challenge_slot_is_presence_only_unresolved) {
  const TempDir tmp("challenge");
  const dg::save::BcsPaths paths =
      bcs_runtime_paths("", tmp.save_root("save"), "");
  BcsBootSaveStore store(paths);
  (void)store.load();
  DG_CHECK(!store.challenge_data_present());
  DG_CHECK(store.challenge_slot_probe().state ==
           dg::persistence::BcsSlotState::NotFound);
  DG_CHECK(write_bytes(paths.challenge_data_path(), "challenge bytes"));
  // ChallengeData.sav is never decoded as a guessed class (p12-open-7).
  const dg::persistence::BcsSlotProbe probe = store.slots().probe_challenge();
  DG_CHECK(probe.state == dg::persistence::BcsSlotState::UnresolvedClass);
  DG_CHECK_EQ(probe.file_size, std::size_t{15});
  DG_CHECK(probe.detail.find("p12-open-7") != std::string::npos);
}

DG_TEST(bcs_boot_store_runtime_title_continue_requires_valid_profile) {
  const TempDir tmp("runtime_title");
  std::string system_bytes;
  DG_CHECK(read_bytes(fixture_path("bcs_system_culture.sav"), system_bytes));
  std::string profile_bytes;
  DG_CHECK(read_bytes(fixture_path("bcs_savegame_scalars.sav"), profile_bytes));
  const std::string script_path = tmp.file("boot.script");
  DG_CHECK(write_bytes(script_path, boot_script_text()));

  auto run_case = [&](const std::string& name, const std::string& profile,
                      bool write_profile) {
    const std::string save_dir = tmp.save_root(name);
    DG_CHECK(write_bytes(save_dir + "/SystemData.sav", system_bytes));
    if (write_profile) {
      DG_CHECK(write_bytes(save_dir + "/GameData.sav", profile));
    }
    AppOptions opts;
    opts.ticks = 140;
    opts.width = 64;
    opts.height = 36;
    opts.data_root = repo_root();
    opts.save_dir = save_dir;
    opts.script_path = script_path;
    opts.backend = AppBackend::Software;
    return run_runtime_session(opts);
  };

  const RuntimeRunResult valid = run_case("valid_profile", profile_bytes, true);
  DG_CHECK(valid.ok);
  if (valid.ok) {
    DG_CHECK(valid.boot_title_reached);
    DG_CHECK(valid.entered_gameplay);
    DG_CHECK(valid.trace_text.find("continue=enabled") != std::string::npos);
    DG_CHECK(valid.trace_text.find("continue=disabled") == std::string::npos);
  }

  const RuntimeRunResult missing = run_case("missing_profile", "", false);
  DG_CHECK(missing.ok);
  if (missing.ok) {
    DG_CHECK(missing.boot_title_reached);
    DG_CHECK(missing.entered_gameplay);
    DG_CHECK(missing.trace_text.find("continue=disabled") != std::string::npos);
    DG_CHECK(missing.trace_text.find("continue=enabled") == std::string::npos);
  }

  const RuntimeRunResult corrupt =
      run_case("corrupt_profile", "garbage GameData", true);
  DG_CHECK(corrupt.ok);
  if (corrupt.ok) {
    DG_CHECK(corrupt.boot_title_reached);
    DG_CHECK(corrupt.entered_gameplay);
    DG_CHECK(corrupt.trace_text.find("continue=disabled") != std::string::npos);
    DG_CHECK(corrupt.trace_text.find("continue=enabled") == std::string::npos);
    // Corrupt profile bytes must not be silently rewritten by the runtime.
    std::string after;
    DG_CHECK(read_bytes(tmp.save_root("corrupt_profile") + "/GameData.sav",
                        after));
    DG_CHECK_EQ(after, std::string("garbage GameData"));
  }

  const RuntimeRunResult newer =
      run_case("newer_profile", make_savegame_gvas_bytes(4), true);
  DG_CHECK(newer.ok);
  if (newer.ok) {
    DG_CHECK(newer.boot_title_reached);
    DG_CHECK(newer.trace_text.find("continue=disabled") != std::string::npos);
    DG_CHECK(newer.trace_text.find("continue=enabled") == std::string::npos);
  }
  std::string newer_after;
  DG_CHECK(read_bytes(tmp.save_root("newer_profile") + "/GameData.sav",
                      newer_after));
  DG_CHECK_EQ(newer_after, make_savegame_gvas_bytes(4));
}

int main() {
  const auto& tests = dg::test::registry();
  int failed_tests = 0;
  std::printf("Running %llu dg_bcs_boot_save_store tests\n",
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
