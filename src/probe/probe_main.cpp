// Standalone PS4 device validation probe CLI (task s15).
//
// Exit codes:
//   0  probe passed (offline selftest, or all requested device checks passed)
//   1  usage / argument / log-file I/O error
//   2  probe ran and failed (including --mode device on a host build, which has
//      no real device backends and refuses instead of faking evidence)
#include <cstdint>
#include <cstdio>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

#if defined(_WIN32)
#include <fcntl.h>
#include <io.h>
#endif

#include "probe/ps4_probe_core.hpp"

namespace {

constexpr const char* kUsage =
    "Usage: dg_ps4_probe [options]\n"
    "\n"
    "Standalone Drunken Goddess Reflux PS4 device validation probe.\n"
    "\n"
    "Options:\n"
    "  --mode offline|device|auto  Probe mode (default: auto)\n"
    "                              host: auto -> offline; PS4 payload: auto -> device\n"
    "  --skip-video                Skip the video / VideoOut check\n"
    "                              (emits no 'video:' evidence line)\n"
    "  --json                      Print the JSON report to stdout\n"
    "                              (--log-file still receives text lines)\n"
    "  --log-file PATH             Also write LF-terminated text lines to PATH\n"
    "  --help, -h                  Show this help and exit 0\n"
    "\n"
    "Exit codes: 0 pass, 1 usage/IO error, 2 probe failed.\n"
    "Offline mode emits only marker-safe 'probe:' lines and is NOT hardware\n"
    "evidence; '--mode device' requires a PS4 payload build with real Orbis\n"
    "backends and fails honestly on host builds.\n";

void printUsage(std::FILE* stream) {
  std::fputs(kUsage, stream);
}

bool parseMode(const std::string& text, dg::probe::ProbeMode* out) {
  if (text == "offline") {
    *out = dg::probe::ProbeMode::Offline;
    return true;
  }
  if (text == "device") {
    *out = dg::probe::ProbeMode::Device;
    return true;
  }
  if (text == "auto") {
    *out = dg::probe::ProbeMode::Auto;
    return true;
  }
  return false;
}

}  // namespace

int main(int argc, char** argv) {
#if defined(_WIN32)
  // Deterministic LF output on Windows hosts (device logs use LF).
  _setmode(_fileno(stdout), _O_BINARY);
  _setmode(_fileno(stderr), _O_BINARY);
#endif

  dg::probe::ProbeOptions options;
  bool jsonOutput = false;
  std::string logFile;

  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    if (arg == "--help" || arg == "-h") {
      printUsage(stdout);
      return 0;
    }
    if (arg == "--json") {
      jsonOutput = true;
      continue;
    }
    if (arg == "--skip-video") {
      options.skipVideo = true;
      continue;
    }
    if (arg == "--mode") {
      if (i + 1 >= argc) {
        std::fputs("probe: usage error: --mode requires offline, device or auto\n", stderr);
        printUsage(stderr);
        return 1;
      }
      const std::string value = argv[++i];
      if (!parseMode(value, &options.mode)) {
        std::fprintf(stderr,
                     "probe: usage error: invalid --mode value '%s' "
                     "(expected offline, device or auto)\n",
                     value.c_str());
        printUsage(stderr);
        return 1;
      }
      continue;
    }
    if (arg == "--log-file") {
      if (i + 1 >= argc) {
        std::fputs("probe: usage error: --log-file requires a path\n", stderr);
        printUsage(stderr);
        return 1;
      }
      logFile = argv[++i];
      if (logFile.empty()) {
        std::fputs("probe: usage error: --log-file path must not be empty\n", stderr);
        printUsage(stderr);
        return 1;
      }
      continue;
    }
    std::fprintf(stderr, "probe: usage error: unknown argument '%s'\n", arg.c_str());
    printUsage(stderr);
    return 1;
  }

  const dg::probe::ProbeResult result = dg::probe::runProbe(options);
  const std::vector<std::string> lines = dg::probe::renderTextLines(result);

  if (!logFile.empty()) {
    std::ofstream out(logFile, std::ios::binary | std::ios::trunc);
    if (!out.is_open()) {
      std::fprintf(stderr, "probe: cannot open log file for writing: %s\n", logFile.c_str());
      return 1;
    }
    for (const std::string& line : lines) {
      out << line << '\n';
    }
    out.flush();
    if (!out.good()) {
      std::fprintf(stderr, "probe: failed writing log file: %s\n", logFile.c_str());
      return 1;
    }
  }

  if (jsonOutput) {
    const std::string json = dg::probe::renderJson(result);
    std::fwrite(json.data(), 1, json.size(), stdout);
  } else {
    for (const std::string& line : lines) {
      std::fputs(line.c_str(), stdout);
      std::fputc('\n', stdout);
    }
  }
  std::fflush(stdout);
  return result.passed ? 0 : 2;
}
