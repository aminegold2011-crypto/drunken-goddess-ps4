// story_bundle_cli - host verifier / smoke runner for the packaged EventScript
// runtime bundle (task x06).
//
// Default mode loads analysis/gameplay/story_bundle.json + story_index.json
// through dg::story::ScriptLibrary, verifies oracle counts / identifiers /
// references / localization against the r02 corpus, and executes all 126
// scripts through dg::story::ScriptVm in forward and reverse order.
//
// --split-dir additionally verifies per-script split runtime entries.
// --script <id|path> runs a single script and reports its trace summary.
// Exit codes: 0 ok, 1 verification/runtime failure, 2 usage error.
#include "dg/story/bundle.hpp"

#include <cstdint>
#include <cstdlib>
#include <iostream>
#include <string>
#include <string_view>
#include <vector>

namespace {

using dg::save::Json;
using namespace dg::story;

#ifndef DG_STORY_SOURCE_DIR
#define DG_STORY_SOURCE_DIR "."
#endif

const char* kUsage =
    "usage: dg_story_bundle_cli [options]\n"
    "  --bundle PATH            runtime bundle JSON (default "
    "<repo>/analysis/gameplay/story_bundle.json)\n"
    "  --index PATH|none        story index JSON (default "
    "<repo>/analysis/gameplay/story_index.json)\n"
    "  --split-dir DIR          verify compile_story.py --split-dir entries\n"
    "  --script ID_OR_PATH      run one script through the VM and exit\n"
    "  --expect-trace-hash HEX  require the forward VM smoke trace hash\n"
    "  --json                   print a machine-readable JSON summary\n"
    "  --quiet                  suppress human-readable text\n"
    "  --help                   show this help\n";

std::string default_bundle_path() {
  return std::string(DG_STORY_SOURCE_DIR) +
         "/analysis/gameplay/story_bundle.json";
}

std::string default_index_path() {
  return std::string(DG_STORY_SOURCE_DIR) +
         "/analysis/gameplay/story_index.json";
}

bool parse_hex_u64(const std::string& text, uint64_t& out) {
  if (text.empty() || text.size() > 16) {
    return false;
  }
  for (char c : text) {
    const bool digit = c >= '0' && c <= '9';
    const bool lower = c >= 'a' && c <= 'f';
    const bool upper = c >= 'A' && c <= 'F';
    if (!digit && !lower && !upper) {
      return false;
    }
  }
  char* end = nullptr;
  const unsigned long long value =
      std::strtoull(text.c_str(), &end, 16);
  if (end == nullptr || *end != '\0') {
    return false;
  }
  out = static_cast<uint64_t>(value);
  return true;
}

Json smoke_to_json(const SmokeReport& smoke) {
  Json object = Json::object();
  object.set("scripts", Json(static_cast<int64_t>(smoke.scripts)));
  object.set("finished", Json(smoke.finished));
  object.set("faulted", Json(smoke.faulted));
  object.set("stuck", Json(smoke.stuck));
  object.set("idle", Json(smoke.idle));
  object.set("events", Json(static_cast<int64_t>(smoke.events)));
  object.set("commands", Json(static_cast<int64_t>(smoke.commands)));
  object.set("diagnostics", Json(static_cast<int64_t>(smoke.diagnostics)));
  object.set("trace_hash", Json(trace_hash_hex(smoke.trace_hash)));
  return object;
}

// Accepts an asset path, normalized path, original basename or canonical
// lowercased script_id (for example `cs_battle_start`).
std::string resolve_script_arg(const ScriptLibrary& library,
                               const std::string& script_arg) {
  if (library.find(script_arg) != nullptr) {
    return script_arg;
  }
  for (const Script& script : library.scripts()) {
    std::string id = script_basename(script.asset_path);
    for (char& c : id) {
      if (c >= 'A' && c <= 'Z') {
        c = static_cast<char>(c - 'A' + 'a');
      }
    }
    if (id == script_arg) {
      return script.asset_path;
    }
  }
  return {};
}

int run_single_script(const std::string& bundle_path,
                      const std::string& script_arg, bool json_output,
                      bool quiet) {
  dg::save::Result<ScriptLibrary> loaded =
      ScriptLibrary::load_from_file(bundle_path);
  if (!loaded.ok()) {
    if (json_output) {
      Json object = Json::object();
      object.set("ok", Json(false));
      object.set("mode", Json("script"));
      object.set("error", Json(loaded.error().message));
      std::cout << dg::save::dump_json(object, false) << "\n";
    } else {
      std::cerr << "story_bundle_cli: cannot load bundle: "
                << loaded.error().message << "\n";
    }
    return 1;
  }
  const ScriptLibrary& library = loaded.value();
  const std::string resolved_arg = resolve_script_arg(library, script_arg);
  if (resolved_arg.empty()) {
    if (json_output) {
      Json object = Json::object();
      object.set("ok", Json(false));
      object.set("mode", Json("script"));
      object.set("error", Json("script not found: " + script_arg));
      std::cout << dg::save::dump_json(object, false) << "\n";
    } else {
      std::cerr << "story_bundle_cli: script not found: " << script_arg
                << "\n";
    }
    return 1;
  }
  const ScriptSmoke smoke = run_script_smoke(library, resolved_arg);
  const bool ok = smoke.status == "Finished";
  if (json_output) {
    Json object = Json::object();
    object.set("ok", Json(ok));
    object.set("mode", Json("script"));
    object.set("requested", Json(script_arg));
    object.set("asset_path", Json(smoke.asset_path));
    object.set("status", Json(smoke.status));
    object.set("events", Json(static_cast<int64_t>(smoke.events)));
    object.set("commands", Json(static_cast<int64_t>(smoke.commands)));
    object.set("diagnostics",
               Json(static_cast<int64_t>(smoke.diagnostics)));
    object.set("interactions",
               Json(static_cast<int64_t>(smoke.interactions)));
    object.set("trace_hash", Json(trace_hash_hex(smoke.trace_hash)));
    std::cout << dg::save::dump_json(object, false) << "\n";
  } else if (!quiet) {
    std::cout << "story_bundle_cli: script=" << smoke.asset_path
              << " status=" << smoke.status
              << " events=" << smoke.events
              << " commands=" << smoke.commands
              << " diagnostics=" << smoke.diagnostics
              << " trace_hash=" << trace_hash_hex(smoke.trace_hash) << "\n";
  }
  return ok ? 0 : 1;
}

}  // namespace

int main(int argc, char** argv) {
  std::string bundle_path = default_bundle_path();
  std::string index_path = default_index_path();
  std::string split_dir;
  std::string script_arg;
  bool script_mode = false;
  bool json_output = false;
  bool quiet = false;
  bool expect_hash_set = false;
  uint64_t expect_hash = 0;

  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    auto next_value = [&](const char* name, std::string& out) -> bool {
      if (i + 1 >= argc) {
        std::cerr << "story_bundle_cli: " << name << " requires a value\n";
        return false;
      }
      out = argv[++i];
      return true;
    };
    if (arg == "--help" || arg == "-h") {
      std::cout << kUsage;
      return 0;
    } else if (arg == "--bundle") {
      if (!next_value("--bundle", bundle_path)) return 2;
    } else if (arg == "--index") {
      std::string value;
      if (!next_value("--index", value)) return 2;
      index_path = value == "none" ? std::string() : value;
    } else if (arg == "--split-dir") {
      if (!next_value("--split-dir", split_dir)) return 2;
    } else if (arg == "--script") {
      if (!next_value("--script", script_arg)) return 2;
      script_mode = true;
    } else if (arg == "--expect-trace-hash") {
      std::string value;
      if (!next_value("--expect-trace-hash", value)) return 2;
      if (!parse_hex_u64(value, expect_hash)) {
        std::cerr << "story_bundle_cli: invalid --expect-trace-hash: "
                  << value << "\n";
        return 2;
      }
      expect_hash_set = true;
    } else if (arg == "--json") {
      json_output = true;
    } else if (arg == "--quiet") {
      quiet = true;
    } else {
      std::cerr << "story_bundle_cli: unknown option: " << arg << "\n"
                << kUsage;
      return 2;
    }
  }

  if (script_mode) {
    return run_single_script(bundle_path, script_arg, json_output, quiet);
  }

  BundleReport report =
      verify_story_bundle_file(bundle_path, index_path, split_dir);
  if (expect_hash_set && report.forward.trace_hash != expect_hash) {
    report.errors.push_back("forward trace hash " +
                            trace_hash_hex(report.forward.trace_hash) +
                            " != expected " + trace_hash_hex(expect_hash));
    report.ok = false;
  }

  if (json_output) {
    Json object = Json::object();
    object.set("ok", Json(report.ok));
    object.set("schema", Json(report.schema));
    object.set("bundle_sha256", Json(report.bundle_sha256));
    object.set("bundle_bytes",
               Json(static_cast<int64_t>(report.bundle_bytes)));
    Json counts = Json::object();
    counts.set("scripts", Json(static_cast<int64_t>(report.scripts)));
    counts.set("nodes", Json(static_cast<int64_t>(report.nodes)));
    counts.set("roots", Json(static_cast<int64_t>(report.roots)));
    counts.set("commands", Json(static_cast<int64_t>(report.commands)));
    counts.set("conditions", Json(static_cast<int64_t>(report.conditions)));
    counts.set("entry_nodes",
               Json(static_cast<int64_t>(report.entry_nodes)));
    counts.set("properties",
               Json(static_cast<int64_t>(report.properties)));
    counts.set("command_classes",
               Json(static_cast<int64_t>(report.command_classes)));
    counts.set("specialized_command_classes",
               Json(static_cast<int64_t>(report.specialized_command_classes)));
    counts.set("typed_event_command_classes",
               Json(static_cast<int64_t>(report.typed_event_command_classes)));
    counts.set("silent_command_classes",
               Json(static_cast<int64_t>(report.silent_command_classes)));
    counts.set("generic_command_classes",
               Json(static_cast<int64_t>(report.generic_command_classes)));
    counts.set("generic_command_exports",
               Json(static_cast<int64_t>(report.generic_command_exports)));
    counts.set("condition_classes",
               Json(static_cast<int64_t>(report.condition_classes)));
    counts.set("references", Json(static_cast<int64_t>(report.references)));
    counts.set("run_script_targets",
               Json(static_cast<int64_t>(report.run_script_targets)));
    counts.set("run_script_targets_resolved",
               Json(static_cast<int64_t>(report.run_script_targets_resolved)));
    counts.set("missing_run_script_targets",
               Json(static_cast<int64_t>(report.missing_run_script_targets)));
    counts.set("jump_targets",
               Json(static_cast<int64_t>(report.jump_targets)));
    counts.set("jump_targets_resolved",
               Json(static_cast<int64_t>(report.jump_targets_resolved)));
    counts.set("localization_refs",
               Json(static_cast<int64_t>(report.localization_refs)));
    counts.set("localization_keys",
               Json(static_cast<int64_t>(report.localization_keys)));
    counts.set("localization_tables",
               Json(static_cast<int64_t>(report.localization_tables)));
    counts.set("localization_base_refs",
               Json(static_cast<int64_t>(report.localization_base_refs)));
    object.set("counts", std::move(counts));
    Json vm = Json::object();
    vm.set("forward", smoke_to_json(report.forward));
    vm.set("reverse", smoke_to_json(report.reverse));
    vm.set("order_independent",
           Json(report.forward.trace_hash == report.reverse.trace_hash));
    vm.set("trace_hash", Json(trace_hash_hex(report.forward.trace_hash)));
    object.set("vm", std::move(vm));
    object.set("index_checked", Json(report.index_checked));
    object.set("index_sha256", Json(report.index_sha256));
    object.set("split_dir_checked", Json(report.split_dir_checked));
    object.set("split_scripts", Json(static_cast<int64_t>(report.split_scripts_verified)));
    object.set("split_hashes_matched", Json(static_cast<int64_t>(report.split_hashes_matched)));
    Json errors = Json::array();
    for (const std::string& error : report.errors) {
      errors.push(Json(error));
    }
    object.set("error_count", Json(static_cast<int64_t>(report.errors.size())));
    object.set("errors", std::move(errors));
    std::cout << dg::save::dump_json(object, false) << "\n";
  } else if (!quiet) {
    if (report.ok) {
      std::cout << "story_bundle_cli: OK scripts=" << report.scripts
                << " nodes=" << report.nodes
                << " commands=" << report.commands
                << " conditions=" << report.conditions
                << " properties=" << report.properties
                << " generic_classes=" << report.generic_command_classes
                << " references=" << report.references
                << " loc_refs=" << report.localization_refs
                << " loc_keys=" << report.localization_keys << "\n";
      std::cout << "story_bundle_cli: VM finished="
                << report.forward.finished << " faulted="
                << report.forward.faulted << " stuck="
                << report.forward.stuck << " events="
                << report.forward.events << " commands="
                << report.forward.commands << " diagnostics="
                << report.forward.diagnostics << " trace_hash="
                << trace_hash_hex(report.forward.trace_hash) << "\n";
      std::cout << "story_bundle_cli: bundle_sha256="
                << report.bundle_sha256 << " index_checked="
                << (report.index_checked ? "yes" : "no")
                << " split_checked="
                << (report.split_dir_checked ? "yes" : "no");
      if (report.split_dir_checked) {
        std::cout << " split_scripts=" << report.split_scripts_verified
                  << " split_hashes_matched="
                  << report.split_hashes_matched;
      }
      std::cout << "\n";
    }
  }
  if (!report.ok) {
    if (!json_output) {
      for (const std::string& error : report.errors) {
        std::cerr << "story_bundle_cli: ERROR: " << error << "\n";
      }
    }
    return 1;
  }
  return 0;
}
