// Runtime story bundle verification and smoke harness (task x06).
//
// The packaged analysis/gameplay/story_bundle.json file is a normalized
// EventScript bundle loadable directly by dg::story::ScriptLibrary. This
// module adds the host-side verification API shared by the CLI
// (dg_story_bundle_cli) and the C++ tests:
//   * loader + oracle count / identifier / reference / localization checks
//   * deterministic VM smoke execution of all 126 scripts (forward + reverse)
//   * optional story_index.json and per-script split-directory verification
// All checks are clean-room: only derived JSON documents are inspected.
#pragma once

#include <cstddef>
#include <cstdint>
#include <string>
#include <string_view>
#include <vector>

#include "dg/story/script.hpp"
#include "dg/story/vm.hpp"

namespace dg {
namespace story {

// SHA-256 of raw bytes, lowercase hex (shared by bundle/index/split checks).
std::string sha256_hex(std::string_view data);

// Formats a 64-bit hash as 16 lowercase hex digits.
std::string trace_hash_hex(uint64_t value);

struct ScriptSmoke {
  std::string asset_path;
  std::string status;
  std::size_t events = 0;
  std::size_t commands = 0;
  std::size_t diagnostics = 0;
  std::size_t interactions = 0;
  uint64_t trace_hash = 0;
};

struct SmokeReport {
  int finished = 0;
  int faulted = 0;
  int stuck = 0;
  int idle = 0;
  std::size_t scripts = 0;
  std::size_t events = 0;
  std::size_t commands = 0;
  std::size_t diagnostics = 0;
  uint64_t trace_hash = 0;
};

// Runs one script through ScriptVm using the r02 smoke driving policy
// (seed 12345, deterministic timer/advance/choice/external resume loop).
ScriptSmoke run_script_smoke(const ScriptLibrary& library,
                             std::string_view asset_path);

// Runs every script in the library (optionally reversed) and combines
// per-script trace hashes with XOR, matching tests/test_story.cpp.
SmokeReport run_library_smoke(const ScriptLibrary& library,
                              bool reverse_order = false);

struct BundleReport {
  bool ok = false;
  std::string schema;
  std::string bundle_sha256;
  std::size_t bundle_bytes = 0;

  std::size_t scripts = 0;
  std::size_t nodes = 0;
  std::size_t roots = 0;
  std::size_t commands = 0;
  std::size_t conditions = 0;
  std::size_t entry_nodes = 0;
  std::size_t properties = 0;
  std::size_t command_classes = 0;
  std::size_t specialized_command_classes = 0;
  std::size_t typed_event_command_classes = 0;
  std::size_t silent_command_classes = 0;
  std::size_t generic_command_classes = 0;
  std::size_t generic_command_exports = 0;
  std::size_t condition_classes = 0;
  std::size_t references = 0;
  std::size_t run_script_targets = 0;
  std::size_t run_script_targets_resolved = 0;
  std::size_t missing_run_script_targets = 0;
  std::size_t jump_targets = 0;
  std::size_t jump_targets_resolved = 0;
  std::size_t localization_refs = 0;
  std::size_t localization_keys = 0;
  std::size_t localization_tables = 0;
  std::size_t localization_base_refs = 0;

  bool index_checked = false;
  std::string index_sha256;
  bool split_dir_checked = false;
  std::size_t split_scripts_verified = 0;
  std::size_t split_hashes_matched = 0;

  SmokeReport forward;
  SmokeReport reverse;
  std::vector<std::string> errors;
};

// Verifies a bundle document (and optional index document when index_text is
// non-empty) against the r02 oracle, then executes all scripts in the VM.
// Never throws; failures are collected in BundleReport::errors.
BundleReport verify_story_bundle_text(std::string_view bundle_text,
                                      std::string_view index_text = {});

// File-based wrapper: reads bundle/index, verifies them, and optionally
// validates a `compile_story.py --split-dir` directory (per-script runtime
// entries + split_index.json) against the bundle and per-script VM traces.
BundleReport verify_story_bundle_file(const std::string& bundle_path,
                                      const std::string& index_path = {},
                                      const std::string& split_dir = {});

}  // namespace story
}  // namespace dg
