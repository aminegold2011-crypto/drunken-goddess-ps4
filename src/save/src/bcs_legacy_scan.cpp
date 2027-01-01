#include "dg/save/bcs_legacy_scan.hpp"

#include <algorithm>
#include <cctype>
#include <fstream>
#include <mutex>

#include "dg/save/save_io.hpp"

namespace dg {
namespace save {

namespace {

bool ends_with_sav_case_insensitive(const std::string& name) {
    if (name.size() < 4) return false;
    const std::string tail = name.substr(name.size() - 4);
    return std::tolower(static_cast<unsigned char>(tail[0])) == '.' &&
           std::tolower(static_cast<unsigned char>(tail[1])) == 's' &&
           std::tolower(static_cast<unsigned char>(tail[2])) == 'a' &&
           std::tolower(static_cast<unsigned char>(tail[3])) == 'v';
}

// Stream copy in fixed chunks (original: IPlatformFile copy +0x208,
// 0x14118f3c0: OpenRead -> OpenWrite -> chunk loop up to 0x100000 bytes ->
// remaining == 0).  No size cap and no content validation.
bool copy_file_stream(const std::string& from, const std::string& to) {
    std::ifstream in(from, std::ios::binary);
    if (!in) return false;
    std::ofstream out(to, std::ios::binary | std::ios::trunc);
    if (!out) return false;
    char buffer[64 * 1024];
    while (in.good()) {
        in.read(buffer, static_cast<std::streamsize>(sizeof(buffer)));
        const std::streamsize got = in.gcount();
        if (got > 0) {
            out.write(buffer, got);
            if (!out.good()) {
                out.close();
                (void)remove_file(to);
                return false;
            }
        }
    }
    if (!in.eof()) {
        out.close();
        (void)remove_file(to);
        return false;
    }
    out.flush();
    const bool ok = out.good();
    out.close();
    if (!ok) {
        (void)remove_file(to);
        return false;
    }
    return true;
}

// Recursive removal of the active root for the failure rollback (original
// vtable +0x1f8 = 0x141190710: DeleteDirectoryRecursively + RemoveDirectoryW
// on the ACTIVE root).
void remove_tree_best_effort(const std::string& dir) {
    const DirectoryListResult listing = list_directory(dir);
    if (listing.ok()) {
        for (const std::string& name : listing.names) {
            const std::string child = join_path(dir, name);
            if (directory_exists(child)) {
                remove_tree_best_effort(child);
            } else {
                (void)remove_file(child);
            }
        }
    }
    (void)remove_directory(dir);
}

struct OnceState {
    std::mutex mutex;
    bool ran = false;
    LegacyScanResult result;
};

OnceState& once_state() {
    static OnceState state;
    return state;
}

}  // namespace

const char* legacy_scan_outcome_name(LegacyScanOutcome outcome) {
    switch (outcome) {
        case LegacyScanOutcome::SkippedActiveRootExists:
            return "skipped_active_root_exists";
        case LegacyScanOutcome::SkippedLegacyRootMissing:
            return "skipped_legacy_root_missing";
        case LegacyScanOutcome::NothingToCopy:
            return "nothing_to_copy";
        case LegacyScanOutcome::Copied:
            return "copied";
        case LegacyScanOutcome::RolledBack:
            return "rolled_back";
        case LegacyScanOutcome::CreateFailed:
            return "create_failed";
    }
    return "unknown";
}

LegacyScanResult scan_and_copy_legacy_saves(const std::string& active_root,
                                            const std::string& legacy_root) {
    LegacyScanResult result;
    result.ok = true;  // the original scan always returns true (0x1461b106d)
    if (active_root.empty()) {
        result.outcome = LegacyScanOutcome::SkippedActiveRootExists;
        result.detail = "empty active save root";
        return result;
    }
    if (legacy_root.empty()) {
        result.outcome = LegacyScanOutcome::SkippedLegacyRootMissing;
        result.detail = "no legacy save root";
        return result;
    }
    // Step 1: an existing active root suppresses the scan even when the
    // legacy root is present (0x1461b0d4b jne 0x1461b106d).
    if (directory_exists(active_root)) {
        result.outcome = LegacyScanOutcome::SkippedActiveRootExists;
        result.detail = "active save root already exists";
        return result;
    }
    // Step 2: missing legacy root is a silent no-op (0x1461b0e10 je).
    if (!directory_exists(legacy_root)) {
        result.outcome = LegacyScanOutcome::SkippedLegacyRootMissing;
        result.detail = "legacy save root missing";
        return result;
    }
    // Step 3: create the active root tree before enumerating (0x1461b0e3f).
    const Result<void> created = create_directories(active_root);
    if (!created.ok()) {
        result.outcome = LegacyScanOutcome::CreateFailed;
        result.detail = created.error().message;
        return result;
    }
    const DirectoryListResult listing = list_directory(legacy_root);
    if (!listing.ok()) {
        result.outcome = LegacyScanOutcome::CreateFailed;
        result.detail = listing.detail;
        return result;
    }
    // Steps 4-5: top-level regular files matching *.sav (UE FindFiles with
    // bFiles=true, bDirectories=false, case-insensitive on Windows).
    for (const std::string& name : listing.names) {
        if (!ends_with_sav_case_insensitive(name)) continue;
        const std::string source = join_path(legacy_root, name);
        if (directory_exists(source)) continue;  // bDirectories=false
        const std::string destination = join_path(active_root, name);
        if (copy_file_stream(source, destination)) {
            result.copied.push_back(name);
        } else {
            result.failed.push_back(name);
        }
    }
    // Step 6: failures > 0 -> roll back the active root; never touch legacy.
    if (!result.failed.empty()) {
        remove_tree_best_effort(active_root);
        result.outcome = LegacyScanOutcome::RolledBack;
        result.detail = "copy failed; active save root removed by rollback";
        return result;
    }
    if (result.copied.empty()) {
        result.outcome = LegacyScanOutcome::NothingToCopy;
        result.detail = "legacy save root has no top-level *.sav files";
        return result;
    }
    result.outcome = LegacyScanOutcome::Copied;
    result.detail = "copied legacy *.sav files; legacy files left in place";
    return result;
}

LegacyScanResult run_legacy_save_scan_once(const BcsPaths& paths) {
    OnceState& state = once_state();
    std::lock_guard<std::mutex> lock(state.mutex);
    if (!state.ran) {
        state.result = scan_and_copy_legacy_saves(paths.save_root, paths.legacy_save_root);
        state.ran = true;
    }
    return state.result;
}

void reset_legacy_save_scan_guard_for_tests() {
    OnceState& state = once_state();
    std::lock_guard<std::mutex> lock(state.mutex);
    state.ran = false;
    state.result = LegacyScanResult{};
}

}  // namespace save
}  // namespace dg
