// Host unit tests for the recovered legacy save migration scan
// (original shipping exe VA 0x1461b0cf0, see dg/save/bcs_legacy_scan.hpp).
// Zero external dependencies; built via src/save/CMakeLists.txt.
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

#include "dg/save/bcs_legacy_scan.hpp"
#include "dg/save/bcs_paths.hpp"
#include "dg/save/bcs_save.hpp"

#ifndef DG_SAVE_FIXTURE_DIR
#define DG_SAVE_FIXTURE_DIR "tests/fixtures"
#endif

using namespace dg::save;
namespace fs = std::filesystem;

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
                ("dg_bcs_legacy_scan_" + std::to_string(pid) + "_" +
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
    std::string child_str(const char* name) const { return child(name).string(); }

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

// --- tests -------------------------------------------------------------

TEST_CASE(skips_when_active_root_exists) {
    TempDir tmp;
    const fs::path active = tmp.child("active");
    const fs::path legacy = tmp.child("legacy");
    const std::string system_default = read_fixture("bcs_system_default.sav");
    const std::string system_culture = read_fixture("bcs_system_culture.sav");
    const std::string game_default = read_fixture("bcs_savegame_default.sav");
    write_bytes(active / "SystemData.sav", system_default);
    write_bytes(legacy / "SystemData.sav", system_culture);
    write_bytes(legacy / "GameData.sav", game_default);

    const LegacyScanResult r =
        scan_and_copy_legacy_saves(active.string(), legacy.string());
    CHECK_EQ(r.outcome, LegacyScanOutcome::SkippedActiveRootExists);
    CHECK(r.ok);
    CHECK(r.copied.empty());
    CHECK(r.failed.empty());
    CHECK_EQ(read_text(active / "SystemData.sav"), system_default);
    CHECK(!fs_exists(active / "GameData.sav"));
    CHECK_EQ(read_text(legacy / "SystemData.sav"), system_culture);
    CHECK_EQ(read_text(legacy / "GameData.sav"), game_default);
}

TEST_CASE(skips_when_legacy_root_missing) {
    TempDir tmp;
    const fs::path active = tmp.child("active");
    const fs::path legacy = tmp.child("legacy_missing");
    const LegacyScanResult r =
        scan_and_copy_legacy_saves(active.string(), legacy.string());
    CHECK_EQ(r.outcome, LegacyScanOutcome::SkippedLegacyRootMissing);
    CHECK(r.ok);
    CHECK(r.copied.empty());
    CHECK(!fs_exists(active));
    CHECK(!fs_exists(legacy));
}

TEST_CASE(copies_top_level_sav_and_leaves_legacy_untouched) {
    TempDir tmp;
    const fs::path active = tmp.child("active");
    const fs::path legacy = tmp.child("legacy");
    const std::string game = read_fixture("bcs_savegame_default.sav");
    const std::string system = read_fixture("bcs_system_culture.sav");
    const std::string raw = "not a GVAS file: no content validation in scan\n";
    write_bytes(legacy / "GameData.sav", game);
    write_bytes(legacy / "SystemData.sav", system);
    write_bytes(legacy / "challenge.sav", raw);
    write_bytes(legacy / "notes.txt", "ignored");
    write_bytes(legacy / "nested.sav" / "inner.sav", "directory named *.sav must not be copied");
    write_bytes(legacy / "sub" / "deep.sav", "subdirectory not recursed");

    const LegacyScanResult r =
        scan_and_copy_legacy_saves(active.string(), legacy.string());
    CHECK_EQ(r.outcome, LegacyScanOutcome::Copied);
    CHECK(r.ok);
    CHECK_EQ(r.copied.size(), static_cast<std::size_t>(3));
    CHECK_EQ(r.copied[0], std::string("GameData.sav"));
    CHECK_EQ(r.copied[1], std::string("SystemData.sav"));
    CHECK_EQ(r.copied[2], std::string("challenge.sav"));
    CHECK(r.failed.empty());
    CHECK(fs::is_directory(active));
    CHECK_EQ(read_text(active / "GameData.sav"), game);
    CHECK_EQ(read_text(active / "SystemData.sav"), system);
    CHECK_EQ(read_text(active / "challenge.sav"), raw);
    CHECK(!fs_exists(active / "notes.txt"));
    CHECK(!fs_exists(active / "nested.sav"));
    CHECK(!fs_exists(active / "sub"));
    // Source files are copied, never moved or deleted.
    CHECK_EQ(read_text(legacy / "GameData.sav"), game);
    CHECK_EQ(read_text(legacy / "SystemData.sav"), system);
    CHECK_EQ(read_text(legacy / "challenge.sav"), raw);
    CHECK(fs_exists(legacy / "notes.txt"));
    CHECK(fs_exists(legacy / "nested.sav" / "inner.sav"));
}

TEST_CASE(case_insensitive_sav_suffix_like_windows_findfiles) {
    TempDir tmp;
    const fs::path active = tmp.child("active");
    const fs::path legacy = tmp.child("legacy");
    write_bytes(legacy / "GAMEDATA.SAV", "upper");
    write_bytes(legacy / "mixed.SaV", "mixed");
    write_bytes(legacy / "sav.txt", "no");
    write_bytes(legacy / "sav", "no");

    const LegacyScanResult r =
        scan_and_copy_legacy_saves(active.string(), legacy.string());
    CHECK_EQ(r.outcome, LegacyScanOutcome::Copied);
    CHECK_EQ(r.copied.size(), static_cast<std::size_t>(2));
    CHECK_EQ(read_text(active / "GAMEDATA.SAV"), std::string("upper"));
    CHECK_EQ(read_text(active / "mixed.SaV"), std::string("mixed"));
    CHECK(!fs_exists(active / "sav.txt"));
    CHECK(!fs_exists(active / "sav"));
}

TEST_CASE(legacy_dir_without_sav_creates_empty_active_root) {
    TempDir tmp;
    const fs::path active = tmp.child("active");
    const fs::path legacy = tmp.child("legacy");
    fs::create_directories(legacy);
    write_bytes(legacy / "readme.txt", "no saves");
    const LegacyScanResult r =
        scan_and_copy_legacy_saves(active.string(), legacy.string());
    CHECK_EQ(r.outcome, LegacyScanOutcome::NothingToCopy);
    CHECK(r.ok);
    CHECK(r.copied.empty());
    CHECK(fs::is_directory(active));
    CHECK(!fs_exists(active / "readme.txt"));
    CHECK(fs_exists(legacy / "readme.txt"));
}

TEST_CASE(rollback_on_copy_failure_removes_active_root) {
    TempDir tmp;
    const fs::path active = tmp.child("active");
    const fs::path legacy = tmp.child("legacy");
    write_bytes(legacy / "A.sav", "first copy succeeds");
    write_bytes(legacy / "B.sav", read_fixture("bcs_savegame_default.sav"));
    lock_file_unreadable(legacy / "B.sav");

    const LegacyScanResult r =
        scan_and_copy_legacy_saves(active.string(), legacy.string());
    unlock_file_unreadable();

    CHECK_EQ(r.outcome, LegacyScanOutcome::RolledBack);
    CHECK(r.ok);
    CHECK_EQ(r.copied.size(), static_cast<std::size_t>(1));
    CHECK_EQ(r.copied[0], std::string("A.sav"));
    CHECK_EQ(r.failed.size(), static_cast<std::size_t>(1));
    CHECK_EQ(r.failed[0], std::string("B.sav"));
    // Failure rollback deletes the ACTIVE root, not the legacy files.
    CHECK(!fs_exists(active));
    CHECK(fs_exists(legacy / "A.sav"));
    CHECK(fs_exists(legacy / "B.sav"));
    CHECK_EQ(read_text(legacy / "A.sav"), std::string("first copy succeeds"));
}

TEST_CASE(once_per_process_guard_caches_result) {
    TempDir tmp;
    const fs::path legacy1 = tmp.child("legacy1");
    const fs::path legacy2 = tmp.child("legacy2");
    write_bytes(legacy1 / "GameData.sav", read_fixture("bcs_savegame_default.sav"));
    write_bytes(legacy2 / "GameData.sav", read_fixture("bcs_savegame_scalars.sav"));

    BcsPaths p1;
    p1.save_root = tmp.child_str("active1");
    p1.legacy_save_root = legacy1.string();
    BcsPaths p2;
    p2.save_root = tmp.child_str("active2");
    p2.legacy_save_root = legacy2.string();

    reset_legacy_save_scan_guard_for_tests();
    const LegacyScanResult first = run_legacy_save_scan_once(p1);
    CHECK_EQ(first.outcome, LegacyScanOutcome::Copied);
    CHECK(fs_exists(tmp.child("active1") / "GameData.sav"));

    // Second call with different paths returns the cached first result and
    // does not scan again (original lazy-init guard 0x148b37c84).
    const LegacyScanResult cached = run_legacy_save_scan_once(p2);
    CHECK_EQ(cached.outcome, LegacyScanOutcome::Copied);
    CHECK_EQ(cached.copied.size(), static_cast<std::size_t>(1));
    CHECK(!fs_exists(tmp.child("active2")));

    reset_legacy_save_scan_guard_for_tests();
    const LegacyScanResult second = run_legacy_save_scan_once(p2);
    CHECK_EQ(second.outcome, LegacyScanOutcome::Copied);
    CHECK(fs_exists(tmp.child("active2") / "GameData.sav"));
    reset_legacy_save_scan_guard_for_tests();
}

TEST_CASE(host_bcs_paths_layout_migrates_fixture_slot) {
    TempDir tmp;
    const fs::path fake_local = tmp.child("Local");
    fs::create_directories(fake_local);
    const fs::path legacy =
        tmp.child("LocalLow") / "AllianceArts" / "DrunkenGoddessReflux";
    const std::string system = read_fixture("bcs_system_culture.sav");
    const std::string game = read_fixture("bcs_savegame_default.sav");
    write_bytes(legacy / "SystemData.sav", system);
    write_bytes(legacy / "GameData.sav", game);

    const BcsPaths paths = bcs_paths_for_host(fake_local.string());
    std::error_code canon_ec;
    CHECK_EQ(fs::weakly_canonical(paths.legacy_save_root, canon_ec).string(),
             fs::weakly_canonical(legacy, canon_ec).string());
    CHECK_EQ(fs::weakly_canonical(paths.save_root, canon_ec).string(),
             fs::weakly_canonical(tmp.child("LocalLow") / "AllianceArts" /
                                      "PUKEY_GODDESS_SHOT_TRICK",
                                  canon_ec)
                 .string());
    CHECK(!fs_exists(fs::weakly_canonical(tmp.child("LocalLow") / "AllianceArts" /
                                           "PUKEY_GODDESS_SHOT_TRICK",
                                       canon_ec)));

    reset_legacy_save_scan_guard_for_tests();
    const LegacyScanResult r = run_legacy_save_scan_once(paths);
    reset_legacy_save_scan_guard_for_tests();
    CHECK_EQ(r.outcome, LegacyScanOutcome::Copied);
    CHECK_EQ(r.copied.size(), static_cast<std::size_t>(2));

    std::string migrated;
    CHECK(read_bytes(fs::path(paths.system_data_path()), migrated));
    CHECK_EQ(migrated, system);
    Result<BcsSystemSaveFile> parsed = load_bcs_system_save_file(migrated);
    CHECK(parsed.ok());
    if (parsed.ok()) {
        CHECK_EQ(parsed.value().data.culture_name, std::string("en-US"));
        CHECK_EQ(parsed.value().data.save_data_version, 3);
    }
    std::string migrated_game;
    CHECK(read_bytes(fs::path(paths.game_data_path()), migrated_game));
    CHECK_EQ(migrated_game, game);
    // Legacy files remain after the copy.
    CHECK(fs_exists(legacy / "SystemData.sav"));
    CHECK(fs_exists(legacy / "GameData.sav"));
}

TEST_CASE(ps4_nested_legacy_root_gate_is_faithful_noop) {
    // On PS4 bcs_paths_for_ps4 reports <save_root>/save as the legacy root,
    // which is nested INSIDE the active root.  A nested legacy directory can
    // only exist when the active root already exists, so the original
    // "active root exists -> skip" gate always wins.  This test pins that
    // truthful behavior; PS4 pre-BCS DGRS data needs the dedicated DGRS->BCS
    // converter, not a raw copy.
    TempDir tmp;
    const fs::path save_root = tmp.child("DrunkenGoddessReflux");
    const BcsPaths paths = bcs_paths_for_ps4(save_root.string());
    std::error_code canon_ec;
    CHECK_EQ(fs::weakly_canonical(paths.save_root, canon_ec).string(),
             fs::weakly_canonical(save_root, canon_ec).string());
    CHECK_EQ(fs::weakly_canonical(paths.legacy_save_root, canon_ec).string(),
             fs::weakly_canonical(save_root / "save", canon_ec).string());
    write_bytes(save_root / "save" / "SystemData.sav",
                read_fixture("bcs_system_culture.sav"));

    reset_legacy_save_scan_guard_for_tests();
    const LegacyScanResult r = run_legacy_save_scan_once(paths);
    reset_legacy_save_scan_guard_for_tests();
    CHECK_EQ(r.outcome, LegacyScanOutcome::SkippedActiveRootExists);
    CHECK(!fs_exists(save_root / "SystemData.sav"));
    CHECK(fs_exists(save_root / "save" / "SystemData.sav"));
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
    std::printf("bcs legacy scan tests: %d checks, %d failures\n", g_checks, g_failures);
    return g_failures == 0 ? 0 : 1;
}
