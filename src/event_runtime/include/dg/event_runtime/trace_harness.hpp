// Host EventScript execution harness with deterministic JSONL traces (task p70).
//
// Runs decoded EventScript assets (story_bundle.json / ScriptLibrary) through
// the r02 ScriptVm + r14 RuntimeAdapter stack (RuntimeState condition providers
// + EventRouter services) and emits one JSONL stream containing:
//
//   {"type":"event", ...}            one record per VM OutputEvent
//   {"type":"diagnostic", ...}       one record per VM diagnostic
//   {"type":"script_summary", ...}   one summary per executed script
//   {"type":"suite_summary", ...}    trailing aggregate + hash record
//
// Every asset is executed deterministically for a fixed bundle, VmConfig and
// ScriptRunPolicy. By default each script runs with a fresh RuntimeState /
// ConditionEvaluator / EventRouter so its trace is isolated and reproducible
// by script id; set HarnessOptions::isolated=false to share one runtime state
// across scripts in library order (matching RuntimeAdapter::run_library and
// the r14 full-run integration trace).
//
// The harness never invents gameplay arguments: ArgBool/ArgInt/ResultIndex
// keys are only populated when explicitly supplied through HarnessOptions or
// by gameplay runtime services. Missing argument diagnostics stay visible in
// the trace.
#pragma once

#include <cstdint>
#include <iosfwd>
#include <map>
#include <string>
#include <string_view>
#include <vector>

#include "dg/event_runtime/runtime_adapter.hpp"
#include "dg/story/script.hpp"
#include "dg/story/vm.hpp"

namespace dg::event_runtime {

inline constexpr const char* kTraceSchema = "dgps4.eventscript_trace/1";

struct HarnessOptions {
  story::VmConfig vm;
  ScriptRunPolicy policy;
  // true  -> fresh RuntimeState/evaluator/router per script (isolated trace)
  // false -> one shared runtime state in library order (r14 full-run mode)
  bool isolated = true;
  // Optional condition context stand-ins for gameplay-provided script args.
  // Seeded into ScriptVm::conditions() before every script start().
  std::map<std::string, bool, std::less<>> bool_args;
  std::map<std::string, int64_t, std::less<>> int_args;
  std::map<std::string, std::string, std::less<>> string_args;
};

struct ScriptTraceSummary {
  std::string asset_path;
  std::string category;
  story::VmStatus final_status = story::VmStatus::Idle;
  bool finished = false;
  bool faulted = false;
  int steps = 0;
  int advances = 0;
  int choices = 0;
  int timer_steps = 0;
  int externals = 0;
  int commands_executed = 0;
  int events = 0;
  int diagnostics = 0;
  int conditions_handled = 0;
  int conditions_unhandled = 0;
  int unknown_commands = 0;
  std::map<std::string, int> event_kinds;
  std::map<std::string, int> route_categories;
  std::map<std::string, int> unknown_classes;
  std::vector<std::string> missing_targets;
  std::string first_error;
  // FNV-1a 64 over this script's newline-terminated event + diagnostic JSONL
  // lines in emission order (formatting: story::trace_hash_hex).
  uint64_t trace_hash = 0;
};

struct HarnessResult {
  bool ok = false;
  int scripts = 0;
  int finished = 0;
  int faulted = 0;
  int events = 0;
  int diagnostics = 0;
  int commands_executed = 0;
  int unknown_commands = 0;
  std::map<std::string, int> event_kinds;
  std::map<std::string, int> route_categories;
  std::map<std::string, int> unknown_classes;
  // Unresolved targets actually encountered during execution, prefixed
  // "run_script:" or "jump:" per script summary (execution order).
  std::vector<std::string> missing_targets;
  // FNV-1a 64 continued across every script's event + diagnostic lines.
  uint64_t suite_trace_hash = 0;
  // SHA-256 of every script record line (event, diagnostic, script_summary)
  // before the trailing suite_summary line.
  std::string records_sha256;
  std::vector<ScriptTraceSummary> script_summaries;
  std::string error;
};

// Runs the given asset paths / aliases in order and writes JSONL to `out`.
// `bundle_sha256` is echoed into suite_summary when non-empty. Returns
// ok=false with `error` set when an alias cannot be resolved (nothing is
// written in that case).
HarnessResult run_trace_scripts(const story::ScriptLibrary& library,
                                const std::vector<std::string>&
                                    script_paths_or_aliases,
                                const HarnessOptions& options,
                                std::ostream& out,
                                std::string_view bundle_sha256 = {});

// Runs every script in `library` in library order.
HarnessResult run_trace_suite(const story::ScriptLibrary& library,
                              const HarnessOptions& options, std::ostream& out,
                              std::string_view bundle_sha256 = {});

}  // namespace dg::event_runtime
