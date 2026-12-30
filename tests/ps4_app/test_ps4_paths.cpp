// Host tests for the PS4 save-root path resolution (task p27).
//
// Compiles the real platform/paths.cpp + platform/paths_ps4.cpp +
// persistence/src/paths.cpp with DG_PLATFORM_PS4=1 and DG_PLATFORM_PS4_SDK=0
// so the PS4 default root constants and DGRS layout are exercised on the host
// without a console or OpenOrbis headers.  No filesystem side effects.
#include <cstdio>
#include <cstdlib>
#include <string>

#include "dg/persistence/paths.hpp"
#include "dg/save/paths.hpp"
#include "platform/paths.h"

namespace {

int g_checks = 0;
int g_failures = 0;

void report_failure(const char* file, int line, const std::string& what) {
  ++g_failures;
  std::fprintf(stderr, "FAIL %s:%d: %s\n", file, line, what.c_str());
}

#define CHECK(cond)                                                       \
  do {                                                                    \
    ++g_checks;                                                           \
    if (!(cond)) {                                                        \
      report_failure(__FILE__, __LINE__, #cond);                          \
    }                                                                     \
  } while (false)

#define CHECK_EQ(actual, expected)                                        \
  do {                                                                    \
    ++g_checks;                                                           \
    const std::string actual_value = (actual);                            \
    const std::string expected_value = (expected);                        \
    if (!(actual_value == expected_value)) {                              \
      report_failure(__FILE__, __LINE__,                                  \
                     std::string(#actual) + " = '" + actual_value +       \
                         "' expected '" + expected_value + "'");          \
    }                                                                     \
  } while (false)

void clear_save_env() {
#if defined(_WIN32)
  _putenv_s("DG_SAVE_DIR", "");
  _putenv_s("DG_CACHE_DIR", "");
  _putenv_s("DG_PORTABLE", "");
#else
  unsetenv("DG_SAVE_DIR");
  unsetenv("DG_CACHE_DIR");
  unsetenv("DG_PORTABLE");
#endif
}

void test_platform_defaults() {
  clear_save_env();
  const dg::platform::AppPaths paths =
      dg::platform::resolveAppPaths(dg::platform::AppPathOptions{});
  CHECK_EQ(paths.executablePath, "/app0/eboot.bin");
  CHECK_EQ(paths.executableDir, "/app0");
  // Canonical PS4 save root: /data/<app>; DGRS layouts append save/... and
  // config/... themselves (no hidden "/save" suffix in platformDefaultSaveRoot).
  CHECK_EQ(paths.saveDir, "/data/DrunkenGoddessReflux");
  CHECK_EQ(paths.cacheDir, "/temp0/DrunkenGoddessReflux/cache");
  CHECK_EQ(paths.logDir, "/temp0/DrunkenGoddessReflux/cache/logs");
  CHECK_EQ(paths.tempDir, "/temp0");
  CHECK(paths.saveDir.find("/save/save") == std::string::npos);

  dg::platform::AppPathOptions custom;
  custom.appName = "CustomApp";
  const dg::platform::AppPaths custom_paths = dg::platform::resolveAppPaths(custom);
  CHECK_EQ(custom_paths.saveDir, "/data/CustomApp");
  CHECK_EQ(custom_paths.cacheDir, "/temp0/CustomApp/cache");

  // Explicit overrides still win (CLI --save-root path).
  dg::platform::AppPathOptions override_options;
  override_options.saveOverride = "/data/DrunkenGoddessReflux/";
  const dg::platform::AppPaths overridden =
      dg::platform::resolveAppPaths(override_options);
  CHECK_EQ(overridden.saveDir, "/data/DrunkenGoddessReflux");

  CHECK_EQ(dg::platform::currentWorkingDirectory(), "/");
  CHECK_EQ(dg::platform::homeDirectory(), "/data");
  CHECK_EQ(dg::platform::tempDirectory(), "/temp0");
}

void test_persistence_layout_on_ps4_root() {
  clear_save_env();
  dg::persistence::PersistencePathOptions options;
  options.app_name = "DrunkenGoddessReflux";
  const dg::persistence::PersistencePaths paths =
      dg::persistence::resolve_persistence_paths(options);

  CHECK_EQ(paths.root, "/data/DrunkenGoddessReflux");
  CHECK_EQ(paths.cache_root, "/temp0/DrunkenGoddessReflux/cache");
  CHECK_EQ(paths.profile_path(),
           "/data/DrunkenGoddessReflux/save/profile.sav");
  CHECK_EQ(paths.challenge_path(),
           "/data/DrunkenGoddessReflux/save/challenge.sav");
  CHECK_EQ(paths.system_path(), "/data/DrunkenGoddessReflux/save/system.sav");
  CHECK_EQ(paths.settings_path(),
           "/data/DrunkenGoddessReflux/config/settings.sav");
  CHECK_EQ(paths.achievements_path(),
           "/data/DrunkenGoddessReflux/config/achievements.sav");
  CHECK_EQ(paths.benchmark_marker_path(),
           "/data/DrunkenGoddessReflux/config/benchmark_in_progress.txt");
  CHECK_EQ(paths.slot_path(0),
           "/data/DrunkenGoddessReflux/save/slots/slot_0.sav");
  CHECK_EQ(paths.slot_path(15),
           "/data/DrunkenGoddessReflux/save/slots/slot_15.sav");
  CHECK_EQ(paths.slot_path(-1), "");
  CHECK_EQ(paths.slot_path(16), "");
  CHECK_EQ(paths.legacy_root, "/data/drunken-goddess-reflux");
  CHECK_EQ(paths.legacy_root_settings_path(),
           "/data/drunken-goddess-reflux/settings.json");
  CHECK_EQ(paths.legacy_slot_path(3),
           "/data/drunken-goddess-reflux/saves/slot_3.json");

  // No double "save" level anywhere in the canonical layout.
  const std::string all[] = {
      paths.profile_path(), paths.challenge_path(), paths.system_path(),
      paths.settings_path(), paths.achievements_path(),
      paths.benchmark_marker_path(), paths.slot_path(0),
  };
  for (const std::string& path : all) {
    CHECK(path.find("/save/save") == std::string::npos);
    CHECK(path.rfind("/data/DrunkenGoddessReflux/", 0) == 0);
  }

  // Explicit --save-root override (ps4_runtime_ports save_root_override).
  dg::persistence::PersistencePathOptions override_options;
  override_options.root_override = "/data/DrunkenGoddessReflux";
  override_options.app_name = "DrunkenGoddessReflux";
  const dg::persistence::PersistencePaths overridden =
      dg::persistence::resolve_persistence_paths(override_options);
  CHECK_EQ(overridden.root, "/data/DrunkenGoddessReflux");
  CHECK_EQ(overridden.profile_path(),
           "/data/DrunkenGoddessReflux/save/profile.sav");
  CHECK_EQ(overridden.settings_path(),
           "/data/DrunkenGoddessReflux/config/settings.sav");

  // Legacy root helper for PS4 builds.
  CHECK_EQ(dg::persistence::legacy_save_root_for(true),
           "/data/drunken-goddess-reflux");
  CHECK_EQ(dg::persistence::legacy_save_root_for(false), "");
  CHECK_EQ(dg::persistence::default_legacy_save_root(),
           "/data/drunken-goddess-reflux");
}

void test_save_library_ps4_layout() {
  clear_save_env();
  const dg::save::SavePaths dgrs =
      dg::save::dgrs_save_paths_for(dg::save::SavePlatform::PS4);
  CHECK_EQ(dgrs.root, "/data/DrunkenGoddessReflux");
  CHECK_EQ(dgrs.profile_path(), "/data/DrunkenGoddessReflux/save/profile.sav");
  CHECK_EQ(dgrs.challenge_path(),
           "/data/DrunkenGoddessReflux/save/challenge.sav");
  CHECK_EQ(dgrs.system_path(), "/data/DrunkenGoddessReflux/save/system.sav");
  CHECK_EQ(dgrs.game_settings_path(),
           "/data/DrunkenGoddessReflux/config/settings.sav");
  CHECK_EQ(dgrs.achievements_path(),
           "/data/DrunkenGoddessReflux/config/achievements.sav");
  CHECK_EQ(dgrs.slot_path(2), "/data/DrunkenGoddessReflux/saves/slot_2.json");
  CHECK(dgrs.profile_path().find("/save/save") == std::string::npos);

  // Compiled for PS4 (DG_PLATFORM_PS4=1): defaults select the PS4 root.
  const dg::save::SavePaths default_dgrs = dg::save::default_dgrs_save_paths();
  CHECK_EQ(default_dgrs.root, "/data/DrunkenGoddessReflux");
  CHECK_EQ(default_dgrs.game_settings_path(),
           "/data/DrunkenGoddessReflux/config/settings.sav");
  const dg::save::SavePaths legacy = dg::save::default_save_paths();
  CHECK_EQ(legacy.root, "/data/drunken-goddess-reflux");
  CHECK_EQ(dg::save::kPs4DgrsSaveRoot, std::string("/data/DrunkenGoddessReflux"));
  CHECK_EQ(dg::save::kPs4LegacySaveRoot,
           std::string("/data/drunken-goddess-reflux"));
}

}  // namespace

int main() {
  test_platform_defaults();
  test_persistence_layout_on_ps4_root();
  test_save_library_ps4_layout();
  std::printf("dg_ps4_paths_tests: checks=%d failures=%d\n", g_checks,
              g_failures);
  return g_failures == 0 ? 0 : 1;
}
