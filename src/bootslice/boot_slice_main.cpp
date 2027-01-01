// r12 real-data boot-to-title runtime slice CLI.
//
// Runs the headless boot slice against converted repository datasets, prints
// a stable machine-readable summary, and optionally emits/verifies the
// deterministic golden file.
#include <cerrno>
#include <cstdlib>
#include <cstring>
#include <iostream>
#include <string>
#include <vector>

#include "bootslice/boot_slice.h"

namespace {

struct CliOptions {
    dg::bootslice::BootSliceOptions slice;
    std::string emit_golden;
    std::string verify_golden;
    bool help = false;
};

const char* kUsage =
    "Usage: dg_boot_slice_cli [options]\n"
    "\n"
    "Real-data boot-to-title runtime slice (task r12).\n"
    "\n"
    "Options:\n"
    "  --repo-root <path>        Repository root containing data/ and analysis/ (default: .)\n"
    "  --output-dir <path>       Output directory for trace.txt/golden.txt/summary.json\n"
    "                            (default: boot_slice_output)\n"
    "  --save-dir <path>         Persistence save root (default: <output-dir>/save)\n"
    "  --fresh                   Remove output-dir (and explicit save-dir) before running\n"
    "  --memory-save             Use MemoryBootSaveStore instead of persistence files\n"
    "  --no-write-outputs        Run completely in memory (implies --memory-save)\n"
    "  --replay-boot-flow        Replay notice/splash/logo even with a save\n"
    "                            (language select stays skipped when a language\n"
    "                            is already saved)\n"
    "  --skip-splash             Skip the optional splash phase\n"
    "  --system-language <code>  Seed initial language (e.g. en, ja, es-ES, zh-Hans)\n"
    "  --select-language <code>  Navigate to and confirm this language at LanguageSelect\n"
    "  --missing-asset <id>      Inject a missing converted asset (e.g. WB_Title)\n"
    "  --failing-asset <id>      Inject a converted asset load failure\n"
    "  --media-failure           Inject a logo media playback failure\n"
    "  --max-ticks <n>           Fixed-step tick budget (default: 12000)\n"
    "  --emit-golden <path>      Write the deterministic golden file to <path>\n"
    "  --verify-golden <path>    Verify the run result against a golden file\n"
    "  --help                    Show this help text\n";

bool parse_int(const std::string& text, int* out) {
    if (text.empty()) return false;
    errno = 0;
    char* end = nullptr;
    const long value = std::strtol(text.c_str(), &end, 10);
    if (errno != 0 || end == nullptr || *end != '\0') return false;
    if (value < -2147483647L || value > 2147483647L) return false;
    *out = static_cast<int>(value);
    return true;
}

bool take_value(int argc, char** argv, int* index, const char* flag,
                std::string* out, std::string* error) {
    if (*index + 1 >= argc) {
        *error = std::string(flag) + " requires a value";
        return false;
    }
    *out = argv[++(*index)];
    return true;
}

bool parse_args(int argc, char** argv, CliOptions* opts, std::string* error) {
    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        if (arg == "--help" || arg == "-h") {
            opts->help = true;
            return true;
        } else if (arg == "--repo-root") {
            if (!take_value(argc, argv, &i, "--repo-root", &opts->slice.repo_root, error))
                return false;
        } else if (arg == "--output-dir") {
            if (!take_value(argc, argv, &i, "--output-dir", &opts->slice.output_dir, error))
                return false;
        } else if (arg == "--save-dir") {
            if (!take_value(argc, argv, &i, "--save-dir", &opts->slice.save_dir, error))
                return false;
        } else if (arg == "--fresh") {
            opts->slice.fresh = true;
        } else if (arg == "--memory-save") {
            opts->slice.use_persistence_save = false;
        } else if (arg == "--no-write-outputs") {
            opts->slice.write_outputs = false;
            opts->slice.use_persistence_save = false;
        } else if (arg == "--replay-boot-flow") {
            opts->slice.replay_boot_flow = true;
        } else if (arg == "--skip-splash") {
            opts->slice.skip_splash = true;
        } else if (arg == "--system-language") {
            if (!take_value(argc, argv, &i, "--system-language",
                            &opts->slice.system_language, error))
                return false;
        } else if (arg == "--select-language") {
            if (!take_value(argc, argv, &i, "--select-language",
                            &opts->slice.select_language, error))
                return false;
        } else if (arg == "--missing-asset") {
            if (!take_value(argc, argv, &i, "--missing-asset",
                            &opts->slice.missing_asset, error))
                return false;
        } else if (arg == "--failing-asset") {
            if (!take_value(argc, argv, &i, "--failing-asset",
                            &opts->slice.failing_asset, error))
                return false;
        } else if (arg == "--media-failure") {
            opts->slice.media_failure = true;
        } else if (arg == "--max-ticks") {
            std::string value;
            if (!take_value(argc, argv, &i, "--max-ticks", &value, error)) return false;
            if (!parse_int(value, &opts->slice.max_ticks)) {
                *error = "--max-ticks expects an integer, got '" + value + "'";
                return false;
            }
        } else if (arg == "--emit-golden") {
            if (!take_value(argc, argv, &i, "--emit-golden", &opts->emit_golden, error))
                return false;
        } else if (arg == "--verify-golden") {
            if (!take_value(argc, argv, &i, "--verify-golden", &opts->verify_golden, error))
                return false;
        } else {
            *error = "unknown argument: " + arg;
            return false;
        }
    }
    return true;
}

const char* bool_text(bool value) { return value ? "true" : "false"; }

int count_loaded(const std::vector<dg::bootslice::BootSliceAssetInfo>& assets) {
    int loaded = 0;
    for (const auto& asset : assets) {
        if (asset.loaded) ++loaded;
    }
    return loaded;
}

}  // namespace

int main(int argc, char** argv) {
    CliOptions opts;
    std::string parse_error;
    if (!parse_args(argc, argv, &opts, &parse_error)) {
        std::cerr << "error: " << parse_error << "\n\n" << kUsage;
        return 2;
    }
    if (opts.help) {
        std::cout << kUsage;
        return 0;
    }

    const dg::bootslice::BootSliceResult result = dg::bootslice::run_boot_slice(opts.slice);

    std::cout << "ok=" << bool_text(result.ok) << "\n";
    std::cout << "reached_title=" << bool_text(result.reached_title) << "\n";
    std::cout << "final_phase=" << result.final_phase << "\n";
    std::cout << "entered_states=" << result.entered_states_joined << "\n";
    std::cout << "ticks=" << result.ticks << "\n";
    std::cout << "trace_lines=" << result.trace_lines << "\n";
    std::cout << "trace_hash=" << result.trace_hash << "\n";
    std::cout << "assets_loaded=" << count_loaded(result.assets) << "/"
              << result.assets.size() << "\n";
    std::cout << "active_language=" << result.active_language << "\n";
    std::cout << "ui_language=" << result.ui_language << "\n";
    std::cout << "logo_uri=" << result.logo_uri << "\n";
    std::cout << "logo_played=" << bool_text(result.logo_played) << "\n";
    std::cout << "save_mode=" << result.save_mode << "\n";
    std::cout << "save_recovered=" << bool_text(result.save_recovered) << "\n";
    std::cout << "save_writes=" << result.save_writes << "\n";
    std::cout << "error_code=" << result.error_code << "\n";
    std::cout << "error=" << result.error << "\n";

    bool emit_ok = true;
    if (!opts.emit_golden.empty()) {
        std::string emit_error;
        if (!dg::bootslice::write_boot_slice_golden(result, opts.emit_golden, &emit_error)) {
            std::cerr << "error: emit golden: " << emit_error << "\n";
            emit_ok = false;
        } else {
            std::cout << "golden_emitted=" << opts.emit_golden << "\n";
        }
    }

    bool verify_ok = true;
    if (!opts.verify_golden.empty()) {
        const dg::bootslice::BootSliceGoldenVerifyResult verify =
            dg::bootslice::verify_boot_slice_golden(result, opts.verify_golden);
        if (!verify.ok) {
            verify_ok = false;
            if (!verify.error.empty()) {
                std::cerr << "golden verification error: " << verify.error << "\n";
            }
            for (const auto& mismatch : verify.mismatches) {
                std::cerr << "golden mismatch: " << mismatch << "\n";
            }
            std::cerr << "golden_verified=" << verify.checked << " keys (FAILED)\n";
        } else {
            std::cout << "golden_verified=" << verify.checked << " keys\n";
        }
    }

    return (result.ok && emit_ok && verify_ok) ? 0 : 1;
}
