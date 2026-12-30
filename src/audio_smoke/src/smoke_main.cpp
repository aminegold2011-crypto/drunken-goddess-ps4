// CLI entry point for the PS4 AudioOut smoke (task p64).
//
// Host defaults (run from the repository root):
//   --manifest   data/audio/audio_cue_manifest.json
//   --assets-dir build/audio_smoke_assets   (staged by tools/audio/prepare_audio_smoke_assets.py)
// PS4 defaults (inside the packaged /app0 tree):
//   --manifest   /app0/assets/audio/audio_cue_manifest.json
//   --assets-dir /app0/assets/audio
//
// Exit codes: 0 PASS, 2 assets_missing (default/PS4 mode without the staged
// real WAVs), 1 FAIL (including malformed staged tables and failed checks).
//
// --selftest (host): always validates the cue manifest and, when a staged
// audio_smoke_assets.tsv is present, its five-record contract. If the staged
// WAVs are also present and byte-exact it runs the real-asset scenario;
// otherwise it prints real_assets=absent assets_mode=metadata-only and runs
// the deterministic synthetic provider scenario so CI checkouts without the
// original game cache still exercise the mixer/controller/runtime path. The
// synthetic run is labelled assets=synthetic and is never presented as real.

#include "dg/audio_smoke/smoke_scenario.hpp"
#include "dg/audio_smoke/wav_asset_provider.hpp"

#include <cstdio>
#include <string>

namespace {

#if !defined(__ORBIS__)
using dg::audio::smoke::HostSmokeOptions;
using dg::audio::smoke::HostSmokeResult;
#endif
using dg::audio::smoke::SmokeAssetRecord;
using dg::audio::smoke::SmokeAssetTable;
using dg::audio::smoke::SmokePaths;

bool fileExists(const std::string& path) {
  std::FILE* file = std::fopen(path.c_str(), "rb");
  if (file == nullptr) {
    return false;
  }
  std::fclose(file);
  return true;
}

struct CliOptions {
  bool selftest = false;
  bool synthetic = false;
  bool help = false;
  bool bad = false;
  std::string badArg;
  std::string assetsDir;
  std::string manifestPath;
  std::string outDir;
};

CliOptions parseArgs(int argc, char** argv) {
  CliOptions opt;
  for (int i = 1; i < argc; ++i) {
    const std::string arg = argv[i];
    const auto takeValue = [&](std::string* dst) -> bool {
      if (i + 1 >= argc) {
        opt.bad = true;
        opt.badArg = arg + " (missing value)";
        return false;
      }
      *dst = argv[++i];
      return true;
    };
    if (arg == "--selftest") {
      opt.selftest = true;
    } else if (arg == "--synthetic") {
      opt.synthetic = true;
    } else if (arg == "--help" || arg == "-h") {
      opt.help = true;
    } else if (arg == "--assets-dir") {
      if (!takeValue(&opt.assetsDir)) break;
    } else if (arg == "--manifest") {
      if (!takeValue(&opt.manifestPath)) break;
    } else if (arg == "--out") {
      if (!takeValue(&opt.outDir)) break;
    } else {
      opt.bad = true;
      opt.badArg = arg;
      break;
    }
  }
  return opt;
}

void printUsage(std::FILE* out) {
  std::fprintf(out,
               "usage: dg_ps4_audio_smoke [--selftest] [--synthetic] [--assets-dir DIR]\n"
               "                           [--manifest FILE] [--out DIR]\n"
               "  default mode : real staged WAVs required; exit 0 PASS, 2 assets_missing, 1 FAIL\n"
               "  --selftest   : host: validate manifest (+ TSV if present); run real WAVs when\n"
               "                 staged, else the deterministic synthetic scenario (metadata-only).\n"
               "                 PS4: always runs the real staged WAVs through libSceAudioOut.\n"
               "  --synthetic  : force the deterministic synthetic scenario (host only; never real assets)\n");
}

}  // namespace

#if !defined(__ORBIS__)

int main(int argc, char** argv) {
  const CliOptions opt = parseArgs(argc, argv);
  if (opt.help) {
    printUsage(stdout);
    return 0;
  }
  if (opt.bad) {
    std::fprintf(stderr, "audio_smoke: bad_arg=%s\n", opt.badArg.c_str());
    printUsage(stderr);
    return 1;
  }

  SmokePaths paths;
  paths.manifestPath =
      opt.manifestPath.empty() ? "data/audio/audio_cue_manifest.json" : opt.manifestPath;
  paths.assetsDir = opt.assetsDir.empty() ? "build/audio_smoke_assets" : opt.assetsDir;

  std::fprintf(stdout, "audio_smoke: dg_ps4_audio_smoke task=p64 mode=host\n");
  std::fprintf(stdout, "audio_smoke: args selftest=%d synthetic=%d\n", opt.selftest ? 1 : 0,
               opt.synthetic ? 1 : 0);

  if (opt.synthetic) {
    // Explicit synthetic run: never requires staged assets, never pretends to
    // be a real-asset run.
    HostSmokeOptions host;
    host.paths = paths;
    host.synthetic = true;
    host.outDir = opt.outDir;
    const HostSmokeResult result = dg::audio::smoke::runHostSmoke(host, stdout);
    return result.ok ? 0 : 1;
  }

  const std::string tsvPath =
      dg::audio::smoke::joinAssetPath(paths.assetsDir, "audio_smoke_assets.tsv");
  const bool tsvPresent = fileExists(tsvPath);

  if (!opt.selftest) {
    // Default mode: the real staged WAVs are required; missing assets are a
    // distinct exit code (2) so callers can tell "not staged" from "test failed".
    std::string detail;
    const bool available = dg::audio::smoke::smokeRealAssetsAvailable(paths, &detail);
    if (!available) {
      std::fprintf(stdout, "audio_smoke: mode=host assets=real real_assets=absent\n");
      std::fprintf(stdout, "audio_smoke: assets_missing detail=%s\n", detail.c_str());
      std::fprintf(stdout, "audio_smoke: result=FAIL\n");
      std::fflush(stdout);
      return 2;
    }
    HostSmokeOptions host;
    host.paths = paths;
    host.synthetic = false;
    host.outDir = opt.outDir;
    const HostSmokeResult result = dg::audio::smoke::runHostSmoke(host, stdout);
    return result.ok ? 0 : 1;
  }

  // --selftest: pick the real-asset run only when the complete staged set is
  // present and byte-exact; otherwise fall back to the labelled synthetic run
  // (metadata-only). A partially staged set is an error, not silently ignored.
  std::fprintf(stdout, "audio_smoke: selftest=1\n");
  bool real = false;
  if (tsvPresent) {
    SmokeAssetTable probeTable;
    std::string probeErr;
    const bool tableOk = probeTable.loadFromTsv(tsvPath, &probeErr) &&
                         dg::audio::smoke::checkSmokeAssetTable(probeTable, &probeErr);
    if (tableOk) {
      std::string detail;
      if (dg::audio::smoke::smokeRealAssetsAvailable(paths, &detail)) {
        real = true;
      } else {
        bool anyWav = false;
        for (const SmokeAssetRecord& record : probeTable.records()) {
          if (fileExists(dg::audio::smoke::joinAssetPath(
                  dg::audio::smoke::joinAssetPath(paths.assetsDir, "wav"), record.wavPath))) {
            anyWav = true;
            break;
          }
        }
        if (anyWav) {
          std::fprintf(stdout, "audio_smoke: mode=host assets=real real_assets=present\n");
          std::fprintf(stdout, "audio_smoke: assets_incomplete=1 detail=%s\n", detail.c_str());
          std::fprintf(stdout, "audio_smoke: result=FAIL\n");
          std::fflush(stdout);
          return 1;
        }
      }
    }
    // If the staged TSV is malformed or violates the five-record contract,
    // runHostSmoke(synthetic, checkTableIfPresent) reports the failed check.
  }
  std::fprintf(stdout, "audio_smoke: selftest_mode=%s\n",
               real ? "real-assets" : "metadata-only");
  HostSmokeOptions host;
  host.paths = paths;
  host.synthetic = !real;
  host.checkTableIfPresent = !real;
  host.outDir = opt.outDir;
  const HostSmokeResult result = dg::audio::smoke::runHostSmoke(host, stdout);
  return result.ok ? 0 : 1;
}

#else  // __ORBIS__

int main(int argc, char** argv) {
  std::setvbuf(stdout, nullptr, _IONBF, 0);
  const CliOptions opt = parseArgs(argc, argv);
  if (opt.help) {
    printUsage(stdout);
    return 0;
  }
  if (opt.bad) {
    std::fprintf(stderr, "audio_smoke: bad_arg=%s\n", opt.badArg.c_str());
    printUsage(stderr);
    return 1;
  }

  SmokePaths paths;
  paths.manifestPath =
      opt.manifestPath.empty() ? "/app0/assets/audio/audio_cue_manifest.json" : opt.manifestPath;
  paths.assetsDir = opt.assetsDir.empty() ? "/app0/assets/audio" : opt.assetsDir;

  std::fprintf(stdout, "audio_smoke: dg_ps4_audio_smoke task=p64 mode=ps4\n");
  std::fprintf(stdout, "audio_smoke: args selftest=%d synthetic=%d\n", opt.selftest ? 1 : 0,
               opt.synthetic ? 1 : 0);

  if (opt.synthetic) {
    std::fprintf(stdout,
                 "audio_smoke: ps4_synthetic_unsupported=1 detail=PS4 target always plays the "
                 "real converted WAV assets\n");
    std::fprintf(stdout, "audio_smoke: result=FAIL\n");
    return 1;
  }

  // The PS4 target is the real device path: it requires the real staged WAVs
  // (and the committed cue manifest) under /app0/assets/audio. A metadata-only
  // package is reported as assets_missing (exit 2), never silently accepted.
  std::string detail;
  if (!fileExists(paths.manifestPath)) {
    std::fprintf(stdout, "audio_smoke: mode=ps4 assets=real real_assets=absent\n");
    std::fprintf(stdout, "audio_smoke: assets_missing detail=missing cue manifest %s\n",
                 paths.manifestPath.c_str());
    std::fprintf(stdout, "audio_smoke: result=FAIL\n");
    return 2;
  }
  if (!dg::audio::smoke::smokeRealAssetsAvailable(paths, &detail)) {
    std::fprintf(stdout, "audio_smoke: mode=ps4 assets=real real_assets=absent\n");
    std::fprintf(stdout, "audio_smoke: assets_missing detail=%s\n", detail.c_str());
    std::fprintf(stdout, "audio_smoke: result=FAIL\n");
    return 2;
  }

  int passed = 0;
  int failed = 0;
  const bool ok = dg::audio::smoke::runPs4Smoke(paths, stdout, &passed, &failed);
  return ok ? 0 : 1;
}

#endif
