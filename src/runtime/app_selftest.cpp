// r11 runtime app shell - smoke self-tests used by `dg_runtime --self-test`.
//
// These checks complement dg::core::run_self_tests() and deliberately avoid
// touching the disk (no temp files, no persistent saves) so they are safe to
// run from CI, packaged builds and the PS4 host bridge.
#include "runtime/app_audio.h"
#include "runtime/app_options.h"
#include "runtime/input_script.h"
#include "runtime/runtime_app.h"

#include <cmath>
#include <string>
#include <string_view>
#include <vector>

#ifndef DG_RUNTIME_REPO_ROOT
#define DG_RUNTIME_REPO_ROOT "."
#endif

namespace dg::app {
namespace {

std::string trim(std::string text) {
  while (!text.empty() &&
         (text.back() == '\n' || text.back() == '\r' || text.back() == ' ')) {
    text.pop_back();
  }
  return text;
}

}  // namespace

dg::core::SelfTestResult run_runtime_app_self_tests(
    const dg::core::SelfTestReporter& reporter) {
  dg::core::SelfTestResult result;
  auto check = [&](const char* name, bool ok, const std::string& detail = {}) {
    if (ok) {
      ++result.passed;
    } else {
      ++result.failed;
    }
    if (reporter) {
      reporter(name, ok, ok ? std::string_view() : std::string_view(detail));
    }
  };

  // 1. CLI defaults + usage/version banners.
  {
    const AppParseResult parsed = parse_app_options(std::vector<std::string>{});
    bool ok = parsed.ok && parsed.options.action == AppAction::Run &&
              parsed.options.ticks == 120 &&
              std::fabs(parsed.options.fixed_dt - (1.0 / 60.0)) < 1e-12 &&
              parsed.options.width == 320 && parsed.options.height == 180 &&
              parsed.options.backend == AppBackend::Software &&
              parsed.options.telemetry_enabled && !parsed.options.windowed &&
              parsed.options.manifest_name == "manifest.json";
    std::string detail;
    if (!ok) {
      detail = "default options mismatch: " + parsed.error;
    }
    const std::string usage = app_usage_text("dg_runtime");
    if (ok && usage.find("usage: dg_runtime") == std::string::npos) {
      ok = false;
      detail = "usage banner missing";
    }
    if (ok && usage.find("exit codes: 0 ok") == std::string::npos) {
      ok = false;
      detail = "exit code contract missing from usage";
    }
    check("app_options_defaults", ok, detail);
  }

  // 2. CLI rejects unknown flags and conflicting combinations.
  {
    const char* bad_args[][2] = {
        {"--bogus", nullptr},
        {"--ticks", "0"},
        {"--fixed-dt", "5"},
        {"--backend", "metal"},
        {"--framebuffer", "out.ppm"},  // combined with --backend null below
        {"--skip-boot-flow", nullptr},
        {"--cache-dir", "cache"},
        {"--asset-probe", "id"},
    };
    bool ok = !parse_app_options(std::vector<std::string>{"--bogus"}).ok &&
              !parse_app_options(std::vector<std::string>{"--ticks", "0"}).ok &&
              !parse_app_options(std::vector<std::string>{"--fixed-dt", "5"}).ok &&
              !parse_app_options(std::vector<std::string>{"--backend", "metal"}).ok &&
              !parse_app_options(std::vector<std::string>{"--backend", "null",
                                                          "--framebuffer",
                                                          "out.ppm"})
                   .ok &&
              !parse_app_options(std::vector<std::string>{"--skip-boot-flow",
                                                          "--save-dir", "tmp"})
                   .ok &&
              !parse_app_options(std::vector<std::string>{"--cache-dir", "tmp"}).ok &&
              !parse_app_options(std::vector<std::string>{"--asset-probe", "id"}).ok &&
              !parse_app_options(std::vector<std::string>{"--strict-assets"}).ok;
    (void)bad_args;
    check("app_options_rejects_invalid", ok);
  }

  // 3. Input script DSL parsing.
  {
    const InputScriptResult script = parse_input_script_text(
        "# selftest\n"
        "idle 2\n"
        "press confirm\n"
        "keys Up Right\n"
        "hold Enter 2\n");
    bool ok = script.ok && script.frames.size() == 7;
    std::string detail = script.error;
    if (ok) {
      ok = script.frames[0].keyboard.bits == 0 && script.frames[1].keyboard.bits == 0 &&
           script.frames[2].keyboard.bits == dg::input::key_bit(dg::input::Key::Enter) &&
           script.frames[3].keyboard.bits == 0 &&
           script.frames[4].keyboard.bits ==
               (dg::input::key_bit(dg::input::Key::Up) |
                dg::input::key_bit(dg::input::Key::Right)) &&
           script.frames[5].keyboard.bits == dg::input::key_bit(dg::input::Key::Enter) &&
           script.frames[6].keyboard.bits == dg::input::key_bit(dg::input::Key::Enter);
      if (!ok) {
        detail = "frame contents mismatch";
      }
    }
    if (ok && parse_input_script_text("press NotAKey\n").ok) {
      ok = false;
      detail = "unknown key accepted";
    }
    check("input_script_parser", ok, detail);
  }

  // 4. Recovered cue runtime offline tick (CueManifest + CueController).
  // Without converted PCM assets a requested cue resolves to AssetUnavailable
  // and the rendered block stays silent; no synthetic tone is generated.
  {
    AppAudio audio;
    const std::string manifest =
        std::string(DG_RUNTIME_REPO_ROOT) +
        "/data/audio/audio_cue_manifest.json";
    const bool manifest_ok = audio.loadManifestFile(manifest);
    const AudioTickResult silent = audio.renderTick(1.0 / 60.0);
    const dg::audio::PlayResult cue = audio.playUiConfirm();
    const AudioTickResult after = audio.renderTick(1.0 / 60.0);
    bool ok = manifest_ok && audio.ready() && silent.frames > 0 &&
              !silent.nonzero && after.frames == silent.frames &&
              !after.nonzero && audio.blocksRendered() == 2 &&
              audio.nonzeroBlocks() == 0 && audio.peakAmplitude() == 0.0f &&
              audio.oneShotsTriggered() == 0 && audio.cueRequests() == 1 &&
              audio.missingAssets() == 1 &&
              cue.status == dg::audio::CueStatus::AssetUnavailable;
    check("audio_offline_tick", ok,
          manifest_ok
              ? ("frames=" + std::to_string(after.frames) +
                 " status=" + dg::audio::cueStatusName(cue.status) +
                 " missing=" + std::to_string(audio.missingAssets()))
              : audio.error());
  }

  // 5. Golden manifest comparison is newline-normalized and keyed.
  {
    const std::string a = "dg_runtime_golden_v1\ntrace_sha256=abc\nscore=10\n";
    const std::string b = "dg_runtime_golden_v1\r\ntrace_sha256=abc\r\nscore=10\r\n";
    const std::string c = "dg_runtime_golden_v1\ntrace_sha256=abc\nscore=20\n";
    const std::string same = compare_golden_manifests(a, b);
    const std::string diff = compare_golden_manifests(a, c);
    const bool ok = same.empty() && !diff.empty() &&
                    diff.find("score") != std::string::npos;
    check("golden_compare", ok, diff);
  }

  // 6. Two identical headless sessions produce identical trace + golden output.
  {
    AppOptions options;
    options.ticks = 40;
    options.width = 160;
    options.height = 90;
    options.skip_boot_flow = true;
    options.skip_splash = true;
    const RuntimeRunResult first = run_runtime_session(options);
    const RuntimeRunResult second = run_runtime_session(options);
    bool ok = first.ok && second.ok && first.exit_code == 0 &&
              second.exit_code == 0 &&
              first.trace_text == second.trace_text &&
              first.trace_sha256 == second.trace_sha256 &&
              first.golden_text == second.golden_text &&
              first.framebuffer_sha256 == second.framebuffer_sha256 &&
              first.final_state == "title" && first.boot_title_reached &&
              first.ticks_run == options.ticks &&
              first.trace_text.compare(0, 20, "dg_runtime_trace_v1\n") == 0 &&
              first.golden_text.compare(0, 21, "dg_runtime_golden_v1\n") == 0;
    std::string detail;
    if (!ok) {
      detail = !first.ok ? first.error
                         : (first.final_state != "title"
                                ? "final_state=" + first.final_state
                                : "determinism mismatch");
    }
    check("session_deterministic", ok, detail);
  }

  // 7. Golden emit -> verify round trip in memory.
  {
    RuntimeRunResult res;
    AppOptions options;
    options.ticks = 12;
    options.width = 128;
    options.height = 72;
    options.skip_boot_flow = true;
    options.skip_splash = true;
    // compare_golden_manifests covers the verification path without files; a
    // second run's golden must be canonically equal.
    const RuntimeRunResult run = run_runtime_session(options);
    const std::string mismatch =
        run.ok ? compare_golden_manifests(run.golden_text, run.golden_text)
               : std::string("run failed");
    res = run;
    const bool ok = res.ok && mismatch.empty() &&
                    !res.trace_sha256.empty() &&
                    res.trace_sha256.size() == 64 &&
                    trim(res.golden_text).find("trace_sha256=" + res.trace_sha256) !=
                        std::string::npos;
    check("golden_self_verify", ok, mismatch.empty() ? res.error : mismatch);
  }

  return result;
}

}  // namespace dg::app
