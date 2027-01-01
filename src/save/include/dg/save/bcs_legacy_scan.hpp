// Recovered legacy save migration scan.
//
// Original shipping exe VA 0x1461b0cf0 (single call site 0x1461b1246 inside
// the slot path builder 0x1461b1090, guarded once per process by globals
// 0x148b37c84/0x148b37c88).  Semantics verified by disassembly (agent-37
// probe, tools/rev/fix10_agent37_legacy_scan_probe.py):
//
//   1. If the active save root (directory) already exists -> return true,
//      do nothing.
//   2. If the legacy root .../LocalLow/AllianceArts/DrunkenGoddessReflux does
//      not exist -> return true, do nothing.
//   3. Create the active save root tree.  On failure return true.
//   4. Enumerate top-level legacy "*.sav" files (FindFiles, files only,
//      case-insensitive extension on Windows, no GVAS/content validation).
//   5. For each entry COPY (stream copy, 1 MiB chunks, never move/delete the
//      legacy file) legacy_root/<name> -> active_root/<name>.
//   6. A failed copy increments a failure counter (successful copies do
//      not).  If any copy failed, recursively delete the ACTIVE root
//      (rollback of the partial copy); the legacy directory is untouched.
//   7. Always returns true.
//
// This module reproduces that behavior for the port's BCS paths.  The
// legacy directory is only scanned once per process, like the original's
// lazy-init guard; tests can reset it via
// reset_legacy_save_scan_guard_for_tests().
#pragma once

#include <string>
#include <vector>

#include "dg/save/bcs_paths.hpp"

namespace dg {
namespace save {

enum class LegacyScanOutcome {
    SkippedActiveRootExists,   // active root already exists -> no scan
    SkippedLegacyRootMissing,  // legacy root absent -> no scan
    NothingToCopy,             // legacy root exists but has no top-level *.sav
    Copied,                    // >= 1 *.sav copied, zero failures
    RolledBack,                // >= 1 copy failed -> active root removed
    CreateFailed,              // active root could not be created / listed
};

const char* legacy_scan_outcome_name(LegacyScanOutcome outcome);

struct LegacyScanResult {
    LegacyScanOutcome outcome = LegacyScanOutcome::SkippedActiveRootExists;
    std::vector<std::string> copied;  // basenames copied (attempted ok copies)
    std::vector<std::string> failed;  // basenames whose copy failed
    bool ok = true;                   // original scan always returns true
    std::string detail;
};

// Pure scan/copy implementation (no once-per-process guard).  active_root is
// the BCS save root (e.g. BcsPaths::save_root); legacy_root is the legacy
// directory to migrate from (e.g. BcsPaths::legacy_save_root).
LegacyScanResult scan_and_copy_legacy_saves(const std::string& active_root,
                                            const std::string& legacy_root);

// Runs scan_and_copy_legacy_saves(save_root, legacy_save_root) at most once
// per process; later calls return the cached result (original guard).
LegacyScanResult run_legacy_save_scan_once(const BcsPaths& paths);

// Test hook: resets the once-per-process guard and cached result.
void reset_legacy_save_scan_guard_for_tests();

}  // namespace save
}  // namespace dg
