// fix01 helper agent-4: PS4 RuntimeEngine boot wiring host test.
//
// Verifies the PS4-target boot path (src/ps4_app/runtime_engine.{h,cpp}) after
// the helper fix for the wiring gap flagged by agent-40:
//   * the runtime default keeps the Alliance Arts splash enabled (original
//     fresh-launch sequence: language_select -> boot_notice -> splash ->
//     boot_logo -> title);
//   * BootFlow state is persisted (PersistenceBootSaveStore) on the engine's
//     resolved platform save root, not a throwaway memory store, even when
//     write_boot_outputs=false (no trace/golden files);
//   * a returning profile on the same save root skips the boot flow
//     (boot_checks -> loading -> title) and writes no saves;
//   * replay_boot_flow replays notice -> splash -> logo -> title without the
//     language picker when the profile already saved a language;
//   * explicit skip_splash / memory-store / persistence-disabled overrides.
//
// Host-only: no PS4 SDK headers. This is host-side reasoning about the PS4
// entry configuration; the GNM first presented frame and console timings
// remain unverified without PS4 hardware.
#include "ps4_app/runtime_engine.h"

#include <chrono>
#include <cstdint>
#include <cstdio>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <string>
#include <system_error>

#ifndef DG_PS4_BOOT_WIRING_REPO_ROOT
#define DG_PS4_BOOT_WIRING_REPO_ROOT "."
#endif

namespace {

using dg::ps4app::RuntimeEngine;
using dg::ps4app::RuntimeEngineConfig;
using dg::ps4app::RuntimeEngineStatus;
using dg::ps4app::RuntimeFlowState;

int g_failures = 0;

void reportFailure(const char* file, int line, const char* expression) {
  ++g_failures;
  std::printf("FAIL %s:%d: %s\n", file, line, expression);
}

#define CHECK(expr)                                 \
  do {                                              \
    if (!(expr)) {                                  \
      reportFailure(__FILE__, __LINE__, #expr);     \
    }                                               \
  } while (false)

#define CHECK_EQ(actual, expected)                                     \
  do {                                                                 \
    const auto& a_ = (actual);                                         \
    const auto& e_ = (expected);                                       \
    if (!(a_ == e_)) {                                                 \
      reportFailure(__FILE__, __LINE__, #actual " == " #expected);     \
      std::printf("  actual:   %s\n  expected: %s\n",                  \
                  std::to_string(a_).c_str(), std::to_string(e_).c_str()); \
    }                                                                  \
  } while (false)

#define CHECK_STR(actual, expected)                                    \
  do {                                                                 \
    const std::string a_ = (actual);                                   \
    const std::string e_ = (expected);                                 \
    if (a_ != e_) {                                                    \
      reportFailure(__FILE__, __LINE__, #actual " == " #expected);     \
      std::printf("  actual:   [%s]\n  expected: [%s]\n", a_.c_str(),  \
                  e_.c_str());                                         \
    }                                                                  \
  } while (false)

bool file_exists(const std::string& path) {
  std::error_code ec;
  return std::filesystem::is_regular_file(std::filesystem::path(path), ec);
}

std::string read_file(const std::string& path) {
  std::ifstream in(path, std::ios::binary);
  if (!in) {
    return std::string();
  }
  return std::string((std::istreambuf_iterator<char>(in)),
                     std::istreambuf_iterator<char>());
}

class TempDir {
 public:
  TempDir() {
    const auto stamp =
        std::chrono::steady_clock::now().time_since_epoch().count();
    path_ = std::filesystem::temp_directory_path() /
            ("dg_ps4_boot_wiring_" + std::to_string(stamp));
    std::error_code ec;
    std::filesystem::create_directories(path_, ec);
    ok_ = !ec;
  }
  ~TempDir() {
    std::error_code ec;
    std::filesystem::remove_all(path_, ec);
  }
  bool ok() const { return ok_; }
  std::string path(const std::string& child) const {
    return (path_ / child).generic_string();
  }

 private:
  std::filesystem::path path_;
  bool ok_ = false;
};

// PS4 entry-shaped config: the helper test deliberately does NOT set
// skip_splash / boot_use_persistence_save so the runtime defaults are what is
// exercised (ps4_entry.cpp only overrides repo/save/asset/render settings).
RuntimeEngineConfig ps4_engine_config(const std::string& save_root) {
  RuntimeEngineConfig config;
  config.repo_root = DG_PS4_BOOT_WIRING_REPO_ROOT;
  config.save_root = save_root;
  config.language = "en";
  config.system_language = "en";
  config.write_boot_outputs = false;
  config.replay_boot_flow = false;
  config.allow_missing_assets = true;
  config.viewport_width = 1280;
  config.viewport_height = 720;
  return config;
}

void print_boot(const char* label, const RuntimeEngineStatus& status) {
  std::printf(
      "PS4_BOOT_WIRING %s entered=%s ticks=%d save_mode=%s save_writes=%llu "
      "played=%d saved_lang=%s language=%s logo=%s\n",
      label, status.boot_entered_states.c_str(), status.boot_ticks,
      status.boot_save_mode.c_str(),
      static_cast<unsigned long long>(status.boot_save_writes),
      status.boot_has_played_boot_flow ? 1 : 0,
      status.boot_saved_language.c_str(), status.boot_language.c_str(),
      status.boot_logo_uri.c_str());
}

}  // namespace

int main() {
  // 1. Defaults: original fresh launch shows the Alliance Arts splash and the
  // PS4 runtime persists BootFlow state on the resolved save root.
  {
    RuntimeEngineConfig defaults;
    CHECK(!defaults.skip_splash);
    CHECK(defaults.boot_use_persistence_save);
    CHECK(!defaults.write_boot_outputs);
    CHECK(!defaults.replay_boot_flow);
  }

  const TempDir tmp;
  CHECK(tmp.ok());
  if (!tmp.ok()) {
    return 1;
  }

  // 2. Fresh profile: full original order, splash enabled, persistence on the
  // platform save root without emitting boot-slice trace/golden outputs.
  const std::string save_root = tmp.path("save_root");
  std::string system_bytes;
  std::uint64_t fresh_ticks = 0;
  {
    RuntimeEngine engine(ps4_engine_config(save_root));
    std::string error;
    CHECK(engine.initialize(&error));
    if (!engine.initialized()) {
      std::printf("initialize error: %s\n", error.c_str());
      return 1;
    }
    CHECK(engine.start(&error));
    if (!engine.running()) {
      std::printf("start error: %s\n", error.c_str());
      return 1;
    }
    const RuntimeEngineStatus& status = engine.status();
    print_boot("fresh", status);
    CHECK(status.boot_slice_ok);
    CHECK(status.boot_reached_title);
    CHECK_STR(status.boot_phase, std::string("title"));
    CHECK_STR(status.boot_entered_states,
              std::string("boot_checks,loading,language_select,boot_notice,"
                          "splash,boot_logo,title"));
    CHECK_EQ(status.boot_ticks, 3426);
    fresh_ticks = static_cast<std::uint64_t>(status.boot_ticks);
    CHECK_STR(status.boot_save_mode, std::string("persistence"));
    CHECK_EQ(status.boot_save_writes, std::uint64_t(2));
    CHECK(status.boot_has_played_boot_flow);
    CHECK(status.boot_has_saved_language);
    CHECK_STR(status.boot_saved_language, std::string("en"));
    CHECK_STR(status.boot_language, std::string("en"));
    CHECK(status.boot_logo_uri.find("T_PRERENDER_OP_EN.mp4") !=
          std::string::npos);
    CHECK(engine.currentState() == RuntimeFlowState::Title);

    // Boot saves live on the resolved platform save root (the same root the
    // PS4 ports' PersistenceService uses); no boot-slice output files.
    CHECK(file_exists(save_root + "/save/system.sav"));
    CHECK(file_exists(save_root + "/config/settings.sav"));
    CHECK(!file_exists(save_root + "/trace.txt"));
    CHECK(!file_exists(save_root + "/golden.txt"));
    CHECK(!file_exists(save_root + "/summary.json"));
    CHECK(!file_exists(save_root + "/boot_slice_output"));
    system_bytes = read_file(save_root + "/save/system.sav");
    CHECK(!system_bytes.empty());
    engine.shutdown();
  }

  // 3. Returning profile on the same save root: BootFlow skipped to title,
  // no save writes, system.sav untouched.
  {
    RuntimeEngine engine(ps4_engine_config(save_root));
    std::string error;
    CHECK(engine.initialize(&error));
    CHECK(engine.start(&error));
    if (!engine.running()) {
      std::printf("returning start error: %s\n", error.c_str());
      return 1;
    }
    const RuntimeEngineStatus& status = engine.status();
    print_boot("returning", status);
    CHECK(status.boot_slice_ok);
    CHECK(status.boot_reached_title);
    CHECK_STR(status.boot_entered_states,
              std::string("boot_checks,loading,title"));
    CHECK(status.boot_ticks < 60);
    CHECK(static_cast<std::uint64_t>(status.boot_ticks) < fresh_ticks);
    CHECK_STR(status.boot_save_mode, std::string("persistence"));
    CHECK_EQ(status.boot_save_writes, std::uint64_t(0));
    CHECK(status.boot_has_played_boot_flow);
    CHECK_STR(status.boot_saved_language, std::string("en"));
    CHECK_STR(read_file(save_root + "/save/system.sav"), system_bytes);
    engine.shutdown();
  }

  // 4. Replay on an existing profile: notice -> splash -> logo -> title,
  // language picker skipped, has_played_boot_flow rewritten once.
  {
    RuntimeEngineConfig config = ps4_engine_config(save_root);
    config.replay_boot_flow = true;
    RuntimeEngine engine(std::move(config));
    std::string error;
    CHECK(engine.initialize(&error));
    CHECK(engine.start(&error));
    if (!engine.running()) {
      std::printf("replay start error: %s\n", error.c_str());
      return 1;
    }
    const RuntimeEngineStatus& status = engine.status();
    print_boot("replay", status);
    CHECK(status.boot_slice_ok);
    CHECK_STR(status.boot_entered_states,
              std::string("boot_checks,loading,boot_notice,splash,boot_logo,"
                          "title"));
    CHECK_STR(status.boot_save_mode, std::string("persistence"));
    CHECK_EQ(status.boot_save_writes, std::uint64_t(1));
    CHECK(status.boot_has_played_boot_flow);
    CHECK_STR(status.boot_saved_language, std::string("en"));
    engine.shutdown();
  }

  // 5. Explicit skip_splash=true on a fresh profile: splash omitted, rest of
  // the user-gated order unchanged.
  {
    const std::string skip_root = tmp.path("save_skip_splash");
    RuntimeEngineConfig config = ps4_engine_config(skip_root);
    config.skip_splash = true;
    RuntimeEngine engine(std::move(config));
    std::string error;
    CHECK(engine.initialize(&error));
    CHECK(engine.start(&error));
    if (!engine.running()) {
      std::printf("skip-splash start error: %s\n", error.c_str());
      return 1;
    }
    const RuntimeEngineStatus& status = engine.status();
    print_boot("skip_splash", status);
    CHECK(status.boot_slice_ok);
    CHECK_STR(status.boot_entered_states,
              std::string("boot_checks,loading,language_select,boot_notice,"
                          "boot_logo,title"));
    CHECK_EQ(status.boot_ticks, 2496);
    CHECK_STR(status.boot_save_mode, std::string("persistence"));
    CHECK_EQ(status.boot_save_writes, std::uint64_t(2));
    CHECK(file_exists(skip_root + "/save/system.sav"));
    engine.shutdown();
  }

  // 6. boot_use_persistence_save=false keeps the boot slice in memory (tests
  // only): no system.sav is written even though the engine save root exists.
  {
    const std::string mem_root = tmp.path("save_memory");
    RuntimeEngineConfig config = ps4_engine_config(mem_root);
    config.skip_splash = true;
    config.boot_use_persistence_save = false;
    RuntimeEngine engine(std::move(config));
    std::string error;
    CHECK(engine.initialize(&error));
    CHECK(engine.start(&error));
    if (!engine.running()) {
      std::printf("memory start error: %s\n", error.c_str());
      return 1;
    }
    const RuntimeEngineStatus& status = engine.status();
    print_boot("memory", status);
    CHECK(status.boot_slice_ok);
    CHECK_STR(status.boot_save_mode, std::string("memory"));
    CHECK_EQ(status.boot_save_writes, std::uint64_t(2));
    CHECK(status.boot_has_played_boot_flow);
    CHECK(!file_exists(mem_root + "/save/system.sav"));
    engine.shutdown();
  }

  // 7. Persistence disabled on the engine: boot falls back to memory and
  // still reaches title (no crash, no save root side effects).
  {
    const std::string off_root = tmp.path("save_disabled");
    RuntimeEngineConfig config = ps4_engine_config(off_root);
    config.skip_splash = true;
    config.enable_persistence = false;
    RuntimeEngine engine(std::move(config));
    std::string error;
    CHECK(engine.initialize(&error));
    CHECK(!engine.status().persistence_ready);
    CHECK(engine.start(&error));
    if (!engine.running()) {
      std::printf("persistence-off start error: %s\n", error.c_str());
      return 1;
    }
    const RuntimeEngineStatus& status = engine.status();
    print_boot("persistence_off", status);
    CHECK(status.boot_slice_ok);
    CHECK_STR(status.boot_save_mode, std::string("memory"));
    CHECK(!file_exists(off_root + "/save/system.sav"));
    engine.shutdown();
  }

  if (g_failures == 0) {
    std::printf("dg_ps4_boot_wiring_tests: PASS\n");
    return 0;
  }
  std::printf("dg_ps4_boot_wiring_tests: %d failure(s)\n", g_failures);
  return 1;
}
