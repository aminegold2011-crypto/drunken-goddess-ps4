// fix10 helper agent-37: regression tests for the recovered legacy save scan
// (original shipping exe VA 0x1461b0cf0) as wired through BcsPersistence.
//
// Pins the exact original semantics against the PS4 persistence path:
//   * active root missing + sibling legacy root with *.sav -> top-level regular
//     *.sav files are copied into the active root; legacy files remain.
//   * a directory named *.sav is ignored (FindFiles bDirectories=false) and
//     must NOT be treated as a failed copy that rolls back the scan.
//   * a failed copy rolls back (deletes) the newly created active root and
//     leaves legacy files untouched; open() then recovers with fresh files.
//   * the PS4 nested layout (legacy_save_root = <save_root>/save) is a
//     faithful no-op whenever the active root exists; DGRS files untouched.
#include <atomic>
#include <cstdint>
#include <cstdio>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <string>
#include <string_view>
#include <system_error>
#include <utility>
#include <vector>

#ifdef _WIN32
#ifndef WIN32_LEAN_AND_MEAN
#define WIN32_LEAN_AND_MEAN
#endif
#ifndef NOMINMAX
#define NOMINMAX
#endif
#include <windows.h>
#else
#include <sys/stat.h>
#include <unistd.h>
#endif

#include "dg/save/bcs_paths.hpp"
#include "dg/save/bcs_save.hpp"
#include "ps4_app/bcs_persistence.h"

#ifndef DG_SAVE_FIXTURE_DIR
#define DG_SAVE_FIXTURE_DIR "src/save/tests/fixtures"
#endif

namespace fs = std::filesystem;
using dg::ps4app::BcsPersistence;
using namespace dg::save;

namespace {

int g_checks = 0;
int g_failures = 0;
std::string g_current;

struct TestEntry {
    const char* name;
    void (*fn)();
};

std::vector<TestEntry>& registry() {
    static std::vector<TestEntry> tests;
    return tests;
}

struct Registrar {
    Registrar(const char* name, void (*fn)()) { registry().push_back({name, fn}); }
};

#define TEST_CASE(name)                                    \
    static void test_##name();                             \
    static Registrar registrar_##name(#name, test_##name); \
    static void test_##name()

#define CHECK(cond)                                                          \
    do {                                                                     \
        ++g_checks;                                                          \
        if (!(cond)) {                                                       \
            ++g_failures;                                                    \
            std::fprintf(stderr, "  FAIL %s:%d [%s]: %s\n", __FILE__,       \
                         __LINE__, g_current.c_str(), #cond);                \
        }                                                                    \
    } while (0)

#define CHECK_EQ(actual, expected)                                           \
    do {                                                                     \
        ++g_checks;                                                          \
        const auto& a_ = (actual);                                           \
        const auto& e_ = (expected);                                         \
        if (!(a_ == e_)) {                                                   \
            ++g_failures;                                                    \
            std::fprintf(stderr, "  FAIL %s:%d [%s]: %s != %s\n", __FILE__, \
                         __LINE__, g_current.c_str(), #actual, #expected);   \
        }                                                                    \
    } while (0)

std::string read_fixture(const char* name) {
    const fs::path path = fs::path(DG_SAVE_FIXTURE_DIR) / name;
    std::ifstream in(path, std::ios::binary);
    if (!in) {
        std::fprintf(stderr, "  cannot open fixture %s\n", path.string().c_str());
        ++g_failures;
        return std::string();
    }
    return std::string(std::istreambuf_iterator<char>(in),
                       std::istreambuf_iterator<char>());
}

void write_bytes(const fs::path& path, std::string_view bytes) {
    fs::create_directories(path.parent_path());
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    out.write(bytes.data(), static_cast<std::streamsize>(bytes.size()));
}

bool read_bytes(const fs::path& path, std::string& out) {
    std::ifstream in(path, std::ios::binary);
    if (!in) return false;
    out.assign(std::istreambuf_iterator<char>(in), std::istreambuf_iterator<char>());
    return true;
}

std::string read_text(const fs::path& path) {
    std::string s;
    read_bytes(path, s);
    return s;
}

bool fs_exists(const fs::path& path) {
    std::error_code ec;
    return fs::exists(path, ec);
}

class TempDir {
public:
    TempDir() {
        static std::atomic<int> counter{0};
#ifdef _WIN32
        const auto pid = static_cast<unsigned long>(GetCurrentProcessId());
#else
        const auto pid = static_cast<unsigned long>(::getpid());
#endif
        path_ = fs::temp_directory_path() /
                ("dg_fix10_a37_persist_" + std::to_string(pid) + "_" +
                 std::to_string(counter.fetch_add(1)));
        std::error_code ec;
        fs::remove_all(path_, ec);
        fs::create_directories(path_, ec);
    }
    ~TempDir() {
        std::error_code ec;
        fs::remove_all(path_, ec);
    }
    TempDir(const TempDir&) = delete;
    TempDir& operator=(const TempDir&) = delete;
    const fs::path& root() const { return path_; }
    fs::path child(const char* name) const { return path_ / name; }

private:
    fs::path path_;
};

#ifdef _WIN32
HANDLE g_lock_handle = INVALID_HANDLE_VALUE;
void lock_file_unreadable(const fs::path& path) {
    g_lock_handle = CreateFileW(path.wstring().c_str(), GENERIC_READ, 0, nullptr,
                                OPEN_EXISTING, FILE_ATTRIBUTE_NORMAL, nullptr);
    CHECK(g_lock_handle != INVALID_HANDLE_VALUE);
}
void unlock_file_unreadable() {
    if (g_lock_handle != INVALID_HANDLE_VALUE) {
        CloseHandle(g_lock_handle);
        g_lock_handle = INVALID_HANDLE_VALUE;
    }
}
#else
void lock_file_unreadable(const fs::path& path) {
    ::chmod(path.c_str(), 0);
}
void unlock_file_unreadable() {}
#endif

dg::save::BcsPaths sibling_paths(const TempDir& tmp) {
    const fs::path local = tmp.child("Local");
    fs::create_directories(local);
    return bcs_paths_for_host(local.string());
}

TEST_CASE(sibling_legacy_migration_ignores_sav_directory) {
    TempDir tmp;
    const dg::save::BcsPaths paths = sibling_paths(tmp);
    const fs::path active(paths.save_root);
    const fs::path legacy(paths.legacy_save_root);
    const std::string system = read_fixture("bcs_system_culture.sav");
    const std::string game = read_fixture("bcs_savegame_default.sav");
    CHECK(!system.empty());
    CHECK(!game.empty());
    write_bytes(legacy / "SystemData.sav", system);
    write_bytes(legacy / "GameData.sav", game);
    write_bytes(legacy / "notes.txt", "not a save");
    write_bytes(legacy / "nested.sav" / "inner.sav",
                "directory named *.sav is ignored by the original scan");

    BcsPersistence p(paths);
    std::string error;
    CHECK(p.open(&error));
    CHECK_EQ(p.legacy_scan_detail(),
             std::string("copied 2 legacy .sav file(s) from ") + paths.legacy_save_root);
    // Migrated SystemData (fixture: en-US, SaveDataVersion 3) was loaded as-is,
    // not replaced by the fresh writer default (en, v1).
    CHECK_EQ(p.culture_name(), std::string("en-US"));
    CHECK(p.system_file_loaded());
    CHECK(p.game_file_loaded());
    CHECK(p.has_game_save());
    std::string active_system;
    std::string active_game;
    CHECK(read_bytes(active / "SystemData.sav", active_system));
    CHECK(read_bytes(active / "GameData.sav", active_game));
    CHECK_EQ(active_system, system);
    CHECK_EQ(active_game, game);
    CHECK(!fs_exists(active / "notes.txt"));
    CHECK(!fs_exists(active / "nested.sav"));
    CHECK(!fs_exists(active / "nested.sav" / "inner.sav"));
    // Legacy files (including the directory entry and non-.sav file) untouched.
    CHECK_EQ(read_text(legacy / "SystemData.sav"), system);
    CHECK_EQ(read_text(legacy / "GameData.sav"), game);
    CHECK(fs_exists(legacy / "notes.txt"));
    CHECK(fs_exists(legacy / "nested.sav" / "inner.sav"));
}

TEST_CASE(failed_copy_rolls_back_active_root_before_recovery) {
    TempDir tmp;
    const dg::save::BcsPaths paths = sibling_paths(tmp);
    const fs::path active(paths.save_root);
    const fs::path legacy(paths.legacy_save_root);
    write_bytes(legacy / "A.sav", "first legacy file");
    write_bytes(legacy / "B.sav", read_fixture("bcs_savegame_default.sav"));
    lock_file_unreadable(legacy / "B.sav");

    BcsPersistence p(paths);
    std::string error;
    const bool opened = p.open(&error);
    unlock_file_unreadable();

    CHECK(opened);
    // Rollback removed the partial copy: A.sav must not survive in the active
    // root; open() then recovered with fresh original-form files only.
    CHECK(p.legacy_scan_detail().find("legacy scan rolled back") != std::string::npos);
    CHECK(fs::is_directory(active));
    CHECK(!fs_exists(active / "A.sav"));
    CHECK(!fs_exists(active / "B.sav"));
    CHECK(fs_exists(active / "SystemData.sav"));
    CHECK(fs_exists(fs::path(paths.game_user_settings_ini)));
    CHECK(!p.has_game_save());
    CHECK_EQ(p.culture_name(), std::string("en"));
    // Legacy files remain untouched after the rollback.
    CHECK_EQ(read_text(legacy / "A.sav"), std::string("first legacy file"));
    CHECK(read_text(legacy / "B.sav") == read_fixture("bcs_savegame_default.sav"));
}

TEST_CASE(active_root_existing_skips_legacy_scan) {
    TempDir tmp;
    const dg::save::BcsPaths paths = sibling_paths(tmp);
    const fs::path active(paths.save_root);
    const fs::path legacy(paths.legacy_save_root);
    const std::string active_system = read_fixture("bcs_system_default.sav");
    const std::string legacy_system = read_fixture("bcs_system_culture.sav");
    const std::string legacy_game = read_fixture("bcs_savegame_default.sav");
    write_bytes(active / "SystemData.sav", active_system);
    write_bytes(legacy / "SystemData.sav", legacy_system);
    write_bytes(legacy / "GameData.sav", legacy_game);

    BcsPersistence p(paths);
    std::string error;
    CHECK(p.open(&error));
    CHECK(p.legacy_scan_detail().empty());
    CHECK(!p.has_game_save());
    CHECK(!fs_exists(active / "GameData.sav"));
    CHECK_EQ(read_text(active / "SystemData.sav"), active_system);
    CHECK_EQ(read_text(legacy / "SystemData.sav"), legacy_system);
    CHECK_EQ(read_text(legacy / "GameData.sav"), legacy_game);
}

TEST_CASE(ps4_nested_legacy_root_is_noop_and_files_untouched) {
    TempDir tmp;
    const fs::path root = tmp.child("DrunkenGoddessReflux");
    const dg::save::BcsPaths paths = bcs_paths_for_ps4(root.string());
    const std::string nested_system = read_fixture("bcs_system_culture.sav");
    write_bytes(root / "save" / "SystemData.sav", nested_system);
    write_bytes(root / "save" / "GameData.sav",
                read_fixture("bcs_savegame_default.sav"));

    BcsPersistence p(paths);
    std::string error;
    CHECK(p.open(&error));
    CHECK(p.legacy_scan_detail().empty());
    CHECK(!p.has_game_save());
    // Fresh live-writer SystemData (en, v1) at the active root; nested DGRS /
    // legacy files left untouched and not copied up.
    CHECK_EQ(p.culture_name(), std::string("en"));
    CHECK(fs_exists(root / "SystemData.sav"));
    CHECK(!fs_exists(root / "GameData.sav"));
    CHECK_EQ(read_text(root / "save" / "SystemData.sav"), nested_system);
}

}  // namespace

int main() {
    for (const TestEntry& test : registry()) {
        g_current = test.name;
        const int failures_before = g_failures;
        const int checks_before = g_checks;
        test.fn();
        const int checks = g_checks - checks_before;
        const int failures = g_failures - failures_before;
        if (failures == 0) {
            std::printf("[PASS] %s (%d checks)\n", test.name, checks);
        } else {
            std::printf("[FAIL] %s (%d checks, %d failures)\n", test.name, checks,
                        failures);
        }
    }
    std::printf("fix10 agent37 BcsPersistence legacy scan tests: %d checks, %d failures\n",
                g_checks, g_failures);
    return g_failures == 0 ? 0 : 1;
}
