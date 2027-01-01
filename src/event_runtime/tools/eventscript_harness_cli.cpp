// eventscript_harness_cli - host EventScript VM execution harness emitting
// deterministic JSONL traces for all 126 decoded scripts (task p70).
//
// Trace records are written to stdout (or --out PATH). A one-line human
// summary goes to stderr so the JSONL stream stays machine-readable.
// Exit codes: 0 all scripts finished without fault, 1 runtime/load failure,
// 2 usage error.
#include <cstdint>
#include <cstdlib>
#include <fstream>
#include <iostream>
#include <sstream>
#include <string>
#include <string_view>
#include <vector>

#ifdef _WIN32
#include <fcntl.h>
#include <io.h>
#endif

#include "dg/event_runtime/trace_harness.hpp"
#include "dg/save/json.hpp"
#include "dg/story/bundle.hpp"
#include "dg/story/script.hpp"
#include "dg/story/vm.hpp"

#ifndef DG_EVENT_RUNTIME_SOURCE_DIR
#define DG_EVENT_RUNTIME_SOURCE_DIR "."
#endif

namespace {

using dg::event_runtime::HarnessOptions;
using dg::event_runtime::HarnessResult;

const char* kUsage =
    "usage: dg_eventscript_harness [options]\n"
    "  --bundle PATH            runtime bundle JSON (default "
    "<repo>/analysis/gameplay/story_bundle.json)\n"
    "  --out PATH               JSONL trace output path (default stdout; '-' "
    "= stdout)\n"
    "  --script ID_OR_PATH      run only this script (repeatable; accepts "
    "asset path, normalized path, basename or lowercase script id)\n"
    "  --seed N                 VM random seed (default 12345)\n"
    "  --step-seconds X         timer step per WaitingTimer tick (default "
    "0.1)\n"
    "  --default-choice N       choice index picked by the auto driver "
    "(default 1)\n"
    "  --max-steps N            driver step cap per script (default 200000)\n"
    "  --shared-state           share one RuntimeState/evaluator/router "
    "across scripts (r14 order-dependent mode)\n"
    "  --strict-unknown         fault on generic/unknown command classes "
    "(default: emit explicit `command` event and continue)\n"
    "  --stop-on-missing-script fault when RunScript target is not in the "
    "library (default: diagnostic + continue)\n"
    "  --arg-bool KEY=BOOL      seed a ConditionContext bool arg\n"
    "  --arg-int KEY=N          seed a ConditionContext int arg\n"
    "  --arg-str KEY=VALUE      seed a ConditionContext string arg\n"
    "  --help                   show this help\n";

std::string default_bundle_path() {
  return std::string(DG_EVENT_RUNTIME_SOURCE_DIR) +
         "/analysis/gameplay/story_bundle.json";
}

std::string to_lower(std::string text) {
  for (char& c : text) {
    if (c >= 'A' && c <= 'Z') {
      c = static_cast<char>(c - 'A' + 'a');
    }
  }
  return text;
}

std::string resolve_script_arg(const dg::story::ScriptLibrary& library,
                               const std::string& script_arg) {
  if (const dg::story::Script* found = library.find(script_arg)) {
    return found->asset_path;
  }
  const std::string lowered = to_lower(script_arg);
  for (const dg::story::Script& script : library.scripts()) {
    std::string id = dg::story::script_basename(script.asset_path);
    if (to_lower(id) == lowered) {
      return script.asset_path;
    }
  }
  return {};
}

bool parse_u64(const std::string& text, uint64_t& out) {
  if (text.empty() || text[0] == '-') {
    return false;
  }
  char* end = nullptr;
  const unsigned long long value = std::strtoull(text.c_str(), &end, 10);
  if (end == nullptr || *end != '\0') {
    return false;
  }
  out = static_cast<uint64_t>(value);
  return true;
}

bool parse_i64(const std::string& text, int64_t& out) {
  if (text.empty()) {
    return false;
  }
  char* end = nullptr;
  const long long value = std::strtoll(text.c_str(), &end, 10);
  if (end == nullptr || *end != '\0') {
    return false;
  }
  out = static_cast<int64_t>(value);
  return true;
}

bool parse_double(const std::string& text, double& out) {
  if (text.empty()) {
    return false;
  }
  char* end = nullptr;
  const double value = std::strtod(text.c_str(), &end);
  if (end == nullptr || *end != '\0') {
    return false;
  }
  out = value;
  return true;
}

bool split_key_value(const std::string& text, std::string& key,
                     std::string& value) {
  const std::size_t eq = text.find('=');
  if (eq == std::string::npos || eq == 0) {
    return false;
  }
  key = text.substr(0, eq);
  value = text.substr(eq + 1);
  return true;
}

}  // namespace

int main(int argc, char** argv) {
#ifdef _WIN32
  // Deterministic LF-only JSONL on stdout when redirected to a file/pipe.
  _setmode(_fileno(stdout), _O_BINARY);
#endif
  std::string bundle_path = default_bundle_path();
  std::string out_path;
  std::vector<std::string> script_args;
  HarnessOptions options;

  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    auto next_value = [&](const char* name, std::string& out) -> bool {
      if (i + 1 >= argc) {
        std::cerr << "eventscript_harness: " << name
                  << " requires a value\n";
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
    } else if (arg == "--out") {
      if (!next_value("--out", out_path)) return 2;
    } else if (arg == "--script") {
      std::string value;
      if (!next_value("--script", value)) return 2;
      script_args.push_back(value);
    } else if (arg == "--seed") {
      std::string value;
      if (!next_value("--seed", value)) return 2;
      if (!parse_u64(value, options.vm.random_seed)) {
        std::cerr << "eventscript_harness: invalid --seed: " << value << "\n";
        return 2;
      }
    } else if (arg == "--step-seconds") {
      std::string value;
      if (!next_value("--step-seconds", value)) return 2;
      if (!parse_double(value, options.policy.step_seconds)) {
        std::cerr << "eventscript_harness: invalid --step-seconds: " << value
                  << "\n";
        return 2;
      }
    } else if (arg == "--default-choice") {
      std::string value;
      if (!next_value("--default-choice", value)) return 2;
      int64_t parsed = 0;
      if (!parse_i64(value, parsed)) {
        std::cerr << "eventscript_harness: invalid --default-choice: " << value
                  << "\n";
        return 2;
      }
      options.policy.default_choice = static_cast<int>(parsed);
    } else if (arg == "--max-steps") {
      std::string value;
      if (!next_value("--max-steps", value)) return 2;
      int64_t parsed = 0;
      if (!parse_i64(value, parsed) || parsed <= 0) {
        std::cerr << "eventscript_harness: invalid --max-steps: " << value
                  << "\n";
        return 2;
      }
      options.policy.max_steps = static_cast<int>(parsed);
    } else if (arg == "--shared-state") {
      options.isolated = false;
    } else if (arg == "--strict-unknown") {
      options.vm.strict_unknown_commands = true;
    } else if (arg == "--stop-on-missing-script") {
      options.vm.stop_on_missing_script = true;
    } else if (arg == "--arg-bool" || arg == "--arg-int" ||
               arg == "--arg-str") {
      std::string value;
      if (!next_value(arg.c_str(), value)) return 2;
      std::string key;
      std::string raw;
      if (!split_key_value(value, key, raw)) {
        std::cerr << "eventscript_harness: " << arg
                  << " expects KEY=VALUE\n";
        return 2;
      }
      if (arg == "--arg-bool") {
        const std::string lowered = to_lower(raw);
        if (lowered == "1" || lowered == "true" || lowered == "yes") {
          options.bool_args[key] = true;
        } else if (lowered == "0" || lowered == "false" ||
                   lowered == "no") {
          options.bool_args[key] = false;
        } else {
          std::cerr << "eventscript_harness: invalid bool value: " << raw
                    << "\n";
          return 2;
        }
      } else if (arg == "--arg-int") {
        int64_t parsed = 0;
        if (!parse_i64(raw, parsed)) {
          std::cerr << "eventscript_harness: invalid int value: " << raw
                    << "\n";
          return 2;
        }
        options.int_args[key] = parsed;
      } else {
        options.string_args[key] = raw;
      }
    } else {
      std::cerr << "eventscript_harness: unknown option: " << arg << "\n"
                << kUsage;
      return 2;
    }
  }

  std::ifstream bundle_input(bundle_path, std::ios::binary);
  if (!bundle_input) {
    std::cerr << "eventscript_harness: cannot open bundle: " << bundle_path
              << "\n";
    return 1;
  }
  std::ostringstream bundle_buffer;
  bundle_buffer << bundle_input.rdbuf();
  const std::string bundle_text = bundle_buffer.str();
  const std::string bundle_sha256 = dg::story::sha256_hex(bundle_text);

  const dg::save::Result<dg::story::ScriptLibrary> loaded =
      dg::story::ScriptLibrary::load_from_file(bundle_path);
  if (!loaded.ok()) {
    std::cerr << "eventscript_harness: cannot load bundle: "
              << loaded.error().message << "\n";
    return 1;
  }
  const dg::story::ScriptLibrary& library = loaded.value();

  std::vector<std::string> selected;
  if (script_args.empty()) {
    for (const dg::story::Script& script : library.scripts()) {
      selected.push_back(script.asset_path);
    }
  } else {
    for (const std::string& arg : script_args) {
      const std::string resolved = resolve_script_arg(library, arg);
      if (resolved.empty()) {
        std::cerr << "eventscript_harness: script not found: " << arg << "\n";
        return 1;
      }
      selected.push_back(resolved);
    }
  }

  std::ostringstream trace_buffer;
  const HarnessResult result = dg::event_runtime::run_trace_scripts(
      library, selected, options, trace_buffer, bundle_sha256);
  if (!result.error.empty()) {
    std::cerr << "eventscript_harness: " << result.error << "\n";
    return 1;
  }

  const std::string output = trace_buffer.str();
  if (out_path.empty() || out_path == "-") {
    std::cout << output;
  } else {
    std::ofstream output_file(out_path, std::ios::binary);
    if (!output_file) {
      std::cerr << "eventscript_harness: cannot write output: " << out_path
                << "\n";
      return 1;
    }
    output_file.write(output.data(),
                      static_cast<std::streamsize>(output.size()));
    if (!output_file) {
      std::cerr << "eventscript_harness: failed writing output: " << out_path
                << "\n";
      return 1;
    }
  }

  std::cerr << "eventscript_harness: "
            << (result.ok ? "OK" : "FAIL")
            << " scripts=" << result.scripts
            << " finished=" << result.finished
            << " faulted=" << result.faulted
            << " events=" << result.events
            << " diagnostics=" << result.diagnostics
            << " commands=" << result.commands_executed
            << " unknown=" << result.unknown_commands
            << " records_sha256=" << result.records_sha256
            << " suite_trace_hash="
            << dg::story::trace_hash_hex(result.suite_trace_hash) << "\n";
  return result.ok ? 0 : 1;
}
