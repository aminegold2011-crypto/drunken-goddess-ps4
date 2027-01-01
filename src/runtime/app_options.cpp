#include "runtime/app_options.h"

#include <cerrno>
#include <cmath>
#include <cstdlib>
#include <filesystem>
#include <limits>
#include <sstream>
#include <string>
#include <utility>

#include "core/log.h"
#include "platform/paths.h"

#ifndef DG_RUNTIME_REPO_ROOT
#define DG_RUNTIME_REPO_ROOT ""
#endif

namespace dg::app {
namespace {

bool parse_u64(const std::string& text, std::uint64_t& out) {
  if (text.empty()) {
    return false;
  }
  for (char c : text) {
    if (c < '0' || c > '9') {
      return false;
    }
  }
  errno = 0;
  char* end = nullptr;
  const unsigned long long value = std::strtoull(text.c_str(), &end, 10);
  if (errno != 0 || end == text.c_str() || *end != '\0') {
    return false;
  }
  out = static_cast<std::uint64_t>(value);
  return true;
}

bool parse_double(const std::string& text, double& out) {
  if (text.empty()) {
    return false;
  }
  errno = 0;
  char* end = nullptr;
  const double value = std::strtod(text.c_str(), &end);
  if (errno != 0 || end == text.c_str() || *end != '\0' || !std::isfinite(value)) {
    return false;
  }
  out = value;
  return true;
}

std::string trim_copy(const std::string& text) {
  std::size_t begin = 0;
  while (begin < text.size() &&
         (text[begin] == ' ' || text[begin] == '\t' || text[begin] == '\r' ||
          text[begin] == '\n')) {
    ++begin;
  }
  std::size_t end = text.size();
  while (end > begin &&
         (text[end - 1] == ' ' || text[end - 1] == '\t' || text[end - 1] == '\r' ||
          text[end - 1] == '\n')) {
    --end;
  }
  return text.substr(begin, end - begin);
}

}  // namespace

const char* app_action_name(AppAction action) {
  switch (action) {
    case AppAction::Run: return "run";
    case AppAction::ShowHelp: return "help";
    case AppAction::ShowVersion: return "version";
    case AppAction::SelfTest: return "self-test";
    case AppAction::VerifyReplayGolden: return "verify-replay-golden";
  }
  return "unknown";
}

const char* app_backend_name(AppBackend backend) {
  switch (backend) {
    case AppBackend::Software: return "software";
    case AppBackend::Null: return "null";
  }
  return "unknown";
}

std::string resolve_default_data_root() {
  const std::filesystem::path marker =
      std::filesystem::path("data") / "localization" / "index.json";
  std::error_code ec;
  const std::filesystem::path cwd = std::filesystem::current_path(ec);
  if (!ec && std::filesystem::is_regular_file(cwd / marker, ec)) {
    return cwd.generic_string();
  }
  ec.clear();
  const std::string compiled = DG_RUNTIME_REPO_ROOT;
  if (!compiled.empty()) {
    const std::filesystem::path root(compiled);
    if (std::filesystem::is_regular_file(root / marker, ec)) {
      return root.generic_string();
    }
  }
  return std::string();
}

std::string app_usage_text(const std::string& program_name) {
  std::ostringstream os;
  os << "usage: " << (program_name.empty() ? "dg_runtime" : program_name)
     << " [options]\n"
     << "\n"
     << "Unified deterministic host runtime shell for Drunken Goddess Reflux.\n"
     << "Headless by default: fixed-dt fixed-step loop over the g06 BootFlow state\n"
     << "machine with d07 scripted input, d04 renderer scene output, d06 offline audio\n"
     << "mix, r28 persistence, r22 localization, r10 AssetRegistry and r07 replay hooks.\n"
     << "\n"
     << "simulation / artifacts:\n"
     << "  --ticks <n>                fixed ticks to run (default 120; alias --frames)\n"
     << "  --fixed-dt <seconds>       fixed timestep in (0, 1] (default 1/60)\n"
     << "  --script <file>            input script (idle/keys/hold/press/pad/stick/trigger)\n"
     << "  --trace <file>             write deterministic trace text (dg_runtime_trace_v1)\n"
     << "  --jsonl-trace <file>       write parity JSONL trace (dg-parity-trace-v1)\n"
     << "  --scenario <id>            parity trace scenario label (default adhoc)\n"
     << "  --seed <u64>               parity RNG probe seed (default 0)\n"
     << "  --rng-probe <n>            emit n seeded probe RNG draws (plumbing test only)\n"
     << "  --golden <file>            write canonical golden key=value manifest\n"
     << "  --verify-golden <file>     verify the run against a golden manifest (exit 3 on mismatch)\n"
     << "  --framebuffer <file>       save final framebuffer (.ppm/.png; software backend only)\n"
     << "\n"
     << "modules:\n"
     << "  --data-root <dir>          localization/font/replay data root (default: autodetect)\n"
     << "  --assets <dir>             mount AssetRegistry manifest.json from <dir>\n"
     << "  --manifest <name>          manifest file name under --assets (default manifest.json)\n"
     << "  --strict-assets            boot assets must exist in AssetRegistry (no synthetic fallback)\n"
     << "  --asset-probe <id>         load one AssetRegistry entry and report size/sha256\n"
     << "  --save-dir <dir>           BCS save root on disk (SystemData.sav; recovered p12/p73)\n"
     << "  --config-dir <dir>         directory holding GameUserSettings.ini (recovered BCS settings)\n"
     << "  --local-app-data <dir>     recovered host LOCALAPPDATA root for BCS save/INI paths\n"
     << "  --cache-dir <dir>          legacy option accepted with --save-dir (unused by BCS store)\n"
     << "  --audio-manifest <file>    audio cue manifest (default <data-root>/data/audio/audio_cue_manifest.json)\n"
     << "  --audio-assets <dir>       converted PCM root (<asset_id>.wav); missing assets stay silent\n"
     << "  --record-replay <file>     record raw input frames to a DGRP v1 replay (.dgrp binary / .json)\n"
     << "  --replay <file>            replay a DGRP v1 replay with recovered input timing and verify\n"
     << "  --video-manifest <file>    validate an r21 prepared movies manifest via VideoService\n"
     << "  --video-root <dir>         /app0 payload root for --video-manifest\n"
     << "  --skip-boot-flow           seed in-memory save as already booted + language saved\n"
     << "  --skip-splash              BootSwitches.skip_splash\n"
     << "  --replay-boot-flow         BootSwitches.replay_boot_flow\n"
     << "  --system-language <code>   system language seed (e.g. en, ja, zh-Hans, es-ES)\n"
     << "\n"
     << "presenter / core:\n"
     << "  --backend <software|null>  renderer backend (default software)\n"
     << "  --width <w> --height <h>   framebuffer size (default 320x180, max 16384)\n"
     << "  --windowed                 open a native platform window and pump events\n"
     << "  --window-title <title>     native window title\n"
     << "  --font <file[#face_index]> real TTF/OTF font for UI text (repeatable; default system fonts)\n"
     << "  --verify-replay-golden[=<entry>]  verify the r07 golden corpus and exit\n"
     << "  --replay-golden-manifest <file>   override the golden manifest path\n"
     << "  --log-level <level>        trace|debug|info|warn|error|fatal|off\n"
     << "  --log-file <file>          append log records to a file\n"
     << "  --telemetry-file <file>    telemetry log path (default platform log dir)\n"
     << "  --no-telemetry             disable AppTelemetry (no fatal handler/log)\n"
     << "  --perf                     emit PERF_* frame/memory harness records (requires telemetry)\n"
     << "  -v, --verbose              verbose logging + telemetry echo to stderr\n"
     << "  -q, --quiet                only error logs\n"
     << "  --self-test                run core + runtime app smoke checks and exit\n"
     << "  -h, --help                 show this help\n"
     << "  -V, --version              show version/build banner\n"
     << "\n"
     << "exit codes: 0 ok, 1 runtime error, 2 usage error, 3 golden mismatch,\n"
     << "            4 replay golden verification failed, 5 self-test failed,\n"
     << "            6 replay verification failed.\n";
  return os.str();
}

AppParseResult parse_app_options(int argc, const char* const* argv) {
  std::vector<std::string> args;
  if (argc > 1 && argv != nullptr) {
    args.reserve(static_cast<std::size_t>(argc - 1));
    for (int i = 1; i < argc; ++i) {
      args.emplace_back(argv[i] == nullptr ? "" : argv[i]);
    }
  }
  return parse_app_options(args);
}

AppParseResult parse_app_options(const std::vector<std::string>& args) {
  AppParseResult result;
  AppOptions& opt = result.options;
  std::string pending_action_flag;

  auto fail = [&](const std::string& message) {
    result.ok = false;
    result.error = message;
    return result;
  };
  auto set_action = [&](AppAction action, const std::string& flag) -> std::string {
    if (opt.action != AppAction::Run && opt.action != action) {
      return "conflicting action flags: --" + pending_action_flag + " and " + flag;
    }
    opt.action = action;
    pending_action_flag = flag;
    return std::string();
  };

  for (std::size_t i = 0; i < args.size(); ++i) {
    const std::string raw = args[i];
    std::string arg = raw;
    std::string inline_value;
    bool has_inline = false;
    if (raw.rfind("--", 0) == 0) {
      const std::size_t eq = raw.find('=');
      if (eq != std::string::npos) {
        arg = raw.substr(0, eq);
        inline_value = raw.substr(eq + 1);
        has_inline = true;
      }
    }

    auto reject_inline = [&]() -> bool {
      if (has_inline) {
        result.ok = false;
        result.error = "option " + arg + " does not take a value";
        return true;
      }
      return false;
    };
    auto take_value = [&](std::string& out) -> bool {
      if (has_inline) {
        out = inline_value;
        return true;
      }
      if (i + 1 >= args.size()) {
        result.ok = false;
        result.error = "missing value for " + arg;
        return false;
      }
      out = args[++i];
      return true;
    };

    if (arg == "-h" || arg == "--help") {
      if (reject_inline()) return result;
      const std::string err = set_action(AppAction::ShowHelp, arg);
      if (!err.empty()) return fail(err);
    } else if (arg == "-V" || arg == "--version") {
      if (reject_inline()) return result;
      const std::string err = set_action(AppAction::ShowVersion, arg);
      if (!err.empty()) return fail(err);
    } else if (arg == "--self-test") {
      if (reject_inline()) return result;
      const std::string err = set_action(AppAction::SelfTest, arg);
      if (!err.empty()) return fail(err);
    } else if (arg == "--verify-replay-golden") {
      const std::string err = set_action(AppAction::VerifyReplayGolden, arg);
      if (!err.empty()) return fail(err);
      if (has_inline) {
        opt.replay_golden_entry = inline_value;
      }
    } else if (arg == "--ticks" || arg == "--frames") {
      std::string value;
      if (!take_value(value)) return result;
      std::uint64_t parsed = 0;
      if (!parse_u64(value, parsed) || parsed == 0 || parsed > 100000000ull) {
        return fail("invalid " + arg + " value '" + value + "' (expected 1..100000000)");
      }
      opt.ticks = parsed;
    } else if (arg == "--fixed-dt") {
      std::string value;
      if (!take_value(value)) return result;
      double parsed = 0.0;
      if (!parse_double(value, parsed) || !(parsed > 0.0) || parsed > 1.0) {
        return fail("invalid --fixed-dt value '" + value + "' (expected finite value in (0, 1])");
      }
      opt.fixed_dt = parsed;
    } else if (arg == "--script") {
      if (!take_value(opt.script_path)) return result;
    } else if (arg == "--trace") {
      if (!take_value(opt.trace_path)) return result;
    } else if (arg == "--jsonl-trace") {
      if (!take_value(opt.jsonl_trace_path)) return result;
    } else if (arg == "--scenario") {
      if (!take_value(opt.scenario)) return result;
      if (opt.scenario.empty() || opt.scenario.size() > 64) {
        return fail("--scenario must be 1..64 characters");
      }
      for (char c : opt.scenario) {
        const bool valid = (c >= 'a' && c <= 'z') || (c >= 'A' && c <= 'Z') ||
                           (c >= '0' && c <= '9') || c == '_' || c == '-' || c == '.';
        if (!valid) {
          return fail("--scenario may only contain [A-Za-z0-9._-]");
        }
      }
    } else if (arg == "--seed") {
      std::string value;
      if (!take_value(value)) return result;
      std::uint64_t parsed = 0;
      if (!parse_u64(value, parsed)) {
        return fail("invalid --seed value '" + value + "' (expected unsigned 64-bit integer)");
      }
      opt.seed = parsed;
    } else if (arg == "--rng-probe") {
      std::string value;
      if (!take_value(value)) return result;
      std::uint64_t parsed = 0;
      if (!parse_u64(value, parsed) || parsed > 100000ull) {
        return fail("invalid --rng-probe value '" + value + "' (expected 0..100000)");
      }
      opt.rng_probe = parsed;
    } else if (arg == "--golden") {
      if (!take_value(opt.golden_path)) return result;
    } else if (arg == "--verify-golden") {
      if (!take_value(opt.verify_golden_path)) return result;
    } else if (arg == "--data-root") {
      if (!take_value(opt.data_root)) return result;
    } else if (arg == "--assets") {
      if (!take_value(opt.assets_dir)) return result;
    } else if (arg == "--manifest") {
      if (!take_value(opt.manifest_name)) return result;
    } else if (arg == "--strict-assets") {
      if (reject_inline()) return result;
      opt.strict_assets = true;
    } else if (arg == "--asset-probe") {
      if (!take_value(opt.asset_probe)) return result;
    } else if (arg == "--save-dir") {
      if (!take_value(opt.save_dir)) return result;
    } else if (arg == "--cache-dir") {
      if (!take_value(opt.cache_dir)) return result;
    } else if (arg == "--config-dir") {
      if (!take_value(opt.config_dir)) return result;
    } else if (arg == "--local-app-data") {
      if (!take_value(opt.local_app_data)) return result;
    } else if (arg == "--audio-manifest") {
      if (!take_value(opt.audio_manifest)) return result;
    } else if (arg == "--audio-assets") {
      if (!take_value(opt.audio_assets)) return result;
    } else if (arg == "--record-replay") {
      if (!take_value(opt.record_replay_path)) return result;
    } else if (arg == "--replay") {
      if (!take_value(opt.replay_path)) return result;
    } else if (arg == "--video-manifest") {
      if (!take_value(opt.video_manifest)) return result;
    } else if (arg == "--video-root") {
      if (!take_value(opt.video_root)) return result;
    } else if (arg == "--backend") {
      std::string value;
      if (!take_value(value)) return result;
      if (value == "software") {
        opt.backend = AppBackend::Software;
      } else if (value == "null") {
        opt.backend = AppBackend::Null;
      } else {
        return fail("--backend must be 'software' or 'null' (got '" + value + "')");
      }
    } else if (arg == "--width" || arg == "--height") {
      std::string value;
      if (!take_value(value)) return result;
      std::uint64_t parsed = 0;
      if (!parse_u64(value, parsed) || parsed == 0 || parsed > 16384ull) {
        return fail("invalid " + arg + " value '" + value + "' (expected 1..16384)");
      }
      if (arg == "--width") {
        opt.width = static_cast<std::uint32_t>(parsed);
      } else {
        opt.height = static_cast<std::uint32_t>(parsed);
      }
    } else if (arg == "--framebuffer") {
      if (!take_value(opt.framebuffer_path)) return result;
    } else if (arg == "--windowed") {
      if (reject_inline()) return result;
      opt.windowed = true;
    } else if (arg == "--window-title") {
      if (!take_value(opt.window_title)) return result;
    } else if (arg == "--font") {
      std::string value;
      if (!take_value(value)) return result;
      if (value.empty()) {
        return fail("--font requires a non-empty FILE[#FACE_INDEX] value");
      }
      opt.fonts.push_back(value);
    } else if (arg == "--skip-splash") {
      if (reject_inline()) return result;
      opt.skip_splash = true;
    } else if (arg == "--replay-boot-flow") {
      if (reject_inline()) return result;
      opt.replay_boot_flow = true;
    } else if (arg == "--skip-boot-flow") {
      if (reject_inline()) return result;
      opt.skip_boot_flow = true;
    } else if (arg == "--system-language") {
      if (!take_value(opt.system_language)) return result;
    } else if (arg == "--replay-golden-manifest") {
      if (!take_value(opt.replay_golden_manifest)) return result;
    } else if (arg == "--log-level") {
      std::string value;
      if (!take_value(value)) return result;
      if (!dg::core::parse_log_level(value).has_value()) {
        return fail("unknown --log-level '" + value +
                    "' (expected trace|debug|info|warn|error|fatal|off)");
      }
      opt.log_level = value;
    } else if (arg == "--log-file") {
      if (!take_value(opt.log_file)) return result;
    } else if (arg == "--no-telemetry") {
      if (reject_inline()) return result;
      opt.telemetry_enabled = false;
    } else if (arg == "--telemetry-file") {
      if (!take_value(opt.telemetry_file)) return result;
    } else if (arg == "--perf") {
      if (reject_inline()) return result;
      opt.perf_enabled = true;
    } else if (arg == "-v" || arg == "--verbose") {
      if (reject_inline()) return result;
      opt.verbose = true;
    } else if (arg == "-q" || arg == "--quiet") {
      if (reject_inline()) return result;
      opt.log_level = "error";
    } else if (arg == "--") {
      if (i + 1 < args.size()) {
        return fail("unexpected positional argument '" + args[i + 1] + "'");
      }
      return fail("unexpected positional argument '--'");
    } else if (!arg.empty() && arg[0] == '-') {
      return fail("unknown option '" + raw + "'");
    } else {
      return fail("unexpected positional argument '" + raw + "'");
    }
  }

  // Cross-option validation.
  if (opt.skip_boot_flow &&
      (!opt.save_dir.empty() || !opt.local_app_data.empty())) {
    return fail("--skip-boot-flow seeds an in-memory save and cannot be combined with --save-dir or --local-app-data");
  }
  if (!opt.record_replay_path.empty() && !opt.replay_path.empty()) {
    return fail("--record-replay and --replay cannot be combined");
  }
  if (!opt.replay_path.empty() && !opt.script_path.empty()) {
    return fail("--replay supplies recorded input and cannot be combined with --script");
  }
  if (!opt.record_replay_path.empty() && trim_copy(opt.record_replay_path).empty()) {
    return fail("--record-replay path must not be empty");
  }
  if (!opt.replay_path.empty() && trim_copy(opt.replay_path).empty()) {
    return fail("--replay path must not be empty");
  }
  if (!opt.framebuffer_path.empty() && opt.backend != AppBackend::Software) {
    return fail("--framebuffer requires --backend software");
  }
  if (opt.action == AppAction::VerifyReplayGolden && !opt.trace_path.empty()) {
    return fail("--verify-replay-golden cannot be combined with --trace");
  }
  if (opt.action == AppAction::VerifyReplayGolden && !opt.jsonl_trace_path.empty()) {
    return fail("--verify-replay-golden cannot be combined with --jsonl-trace");
  }
  if (!opt.asset_probe.empty() && opt.assets_dir.empty()) {
    return fail("--asset-probe requires --assets");
  }
  if (opt.strict_assets && opt.assets_dir.empty()) {
    return fail("--strict-assets requires --assets");
  }
  if (!opt.cache_dir.empty() && opt.save_dir.empty()) {
    return fail("--cache-dir requires --save-dir");
  }
  if (!opt.video_root.empty() && opt.video_manifest.empty()) {
    return fail("--video-root requires --video-manifest");
  }
  if (trim_copy(opt.manifest_name).empty()) {
    return fail("--manifest name must not be empty");
  }
  if (opt.telemetry_file.empty() && !opt.telemetry_enabled) {
    // fine: no telemetry
  }
  result.ok = true;
  return result;
}

}  // namespace dg::app
