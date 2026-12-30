// Host boot/title/menu state-flow harness CLI (task p75).
//
// Runs a scripted scenario from data/config/boot_harness_scenarios.json (or
// --scenarios-file) over the committed converted datasets and writes
// trace.jsonl (dg-parity-trace-v1), screens/*.json, golden.txt and
// summary.json under --output-dir.
#include <cstdlib>
#include <iostream>
#include <string>
#include <vector>

#include "boot_harness/boot_harness.h"

namespace {

void print_usage(std::ostream& out) {
    out << "usage: dg_boot_harness_cli [options]\n"
           "  --repo-root <dir>           repository root (default .)\n"
           "  --output-dir <dir>          output directory (default boot_harness_output)\n"
           "  --scenario <name>           scenario to run (default first_run)\n"
           "  --scenarios-file <file>     scenario definition file\n"
           "  --fresh                     remove output dir / save dir before the run\n"
           "  --replay-boot-flow          force ShouldPlayBootFlow=true\n"
           "  --skip-splash               skip the splash phase when configured on\n"
           "  --system-language <code>    seed BootOptions.system_language_code\n"
           "  --save-dir <dir>            persistence root (default <output-dir>/save)\n"
           "  --persistence-boot-save     use PersistenceBootSaveStore even for memory scenarios\n"
           "  --fail-save                 inject BootSaveStore::save failures\n"
           "  --missing-asset <id>        inject a missing converted asset id\n"
           "  --failing-asset <id>        inject a converted asset load failure\n"
           "  --max-ticks <n>             fixed-step tick budget (default 20000)\n"
           "  --no-outputs                run in memory, write no files\n"
           "  --golden-verify <file>      compare the run against a golden file\n"
           "  --list-scenarios            list available scenarios and exit\n"
           "  --help                      show this help\n";
}

bool need_value(int& i, int argc, char** argv, std::string* out) {
    if (i + 1 >= argc) return false;
    *out = argv[++i];
    return true;
}

}  // namespace

int main(int argc, char** argv) {
    dg::boot_harness::BootHarnessOptions options;
    std::string golden_verify;
    bool list_scenarios = false;

    for (int i = 1; i < argc; ++i) {
        const std::string arg = argv[i];
        std::string value;
        if (arg == "--help" || arg == "-h") {
            print_usage(std::cout);
            return 0;
        } else if (arg == "--repo-root") {
            if (!need_value(i, argc, argv, &options.repo_root)) break;
        } else if (arg == "--output-dir") {
            if (!need_value(i, argc, argv, &options.output_dir)) break;
        } else if (arg == "--scenario") {
            if (!need_value(i, argc, argv, &options.scenario)) break;
        } else if (arg == "--scenarios-file") {
            if (!need_value(i, argc, argv, &options.scenarios_file)) break;
        } else if (arg == "--fresh") {
            options.fresh = true;
        } else if (arg == "--replay-boot-flow") {
            options.replay_boot_flow = true;
        } else if (arg == "--skip-splash") {
            options.skip_splash = true;
        } else if (arg == "--system-language") {
            if (!need_value(i, argc, argv, &options.system_language)) break;
        } else if (arg == "--save-dir") {
            if (!need_value(i, argc, argv, &options.save_dir)) break;
        } else if (arg == "--persistence-boot-save") {
            options.use_persistence_boot_save = true;
        } else if (arg == "--fail-save") {
            options.fail_save = true;
        } else if (arg == "--missing-asset") {
            if (!need_value(i, argc, argv, &options.missing_asset)) break;
        } else if (arg == "--failing-asset") {
            if (!need_value(i, argc, argv, &options.failing_asset)) break;
        } else if (arg == "--max-ticks") {
            if (!need_value(i, argc, argv, &value)) break;
            options.max_ticks = std::atoi(value.c_str());
        } else if (arg == "--no-outputs") {
            options.write_outputs = false;
        } else if (arg == "--golden-verify") {
            if (!need_value(i, argc, argv, &golden_verify)) break;
        } else if (arg == "--list-scenarios") {
            list_scenarios = true;
        } else {
            std::cerr << "unknown or incomplete argument: " << arg << "\n";
            print_usage(std::cerr);
            return 2;
        }
    }

    if (list_scenarios) {
        std::vector<dg::boot_harness::Scenario> scenarios;
        std::string error;
        bool ok = false;
        if (!options.scenarios_file.empty()) {
            std::string text;
            std::FILE* f = std::fopen(options.scenarios_file.c_str(), "rb");
            if (f != nullptr) {
                std::fseek(f, 0, SEEK_END);
                const long size = std::ftell(f);
                std::fseek(f, 0, SEEK_SET);
                if (size > 0) {
                    text.resize(static_cast<std::size_t>(size));
                    const std::size_t read =
                        std::fread(&text[0], 1, text.size(), f);
                    text.resize(read);
                }
                std::fclose(f);
                ok = dg::boot_harness::parse_scenarios_json(text, &scenarios, &error);
            } else {
                error = "cannot read " + options.scenarios_file;
            }
        } else {
            ok = dg::boot_harness::load_scenarios_from_repo(options.repo_root, &scenarios, &error);
        }
        if (!ok) {
            std::cerr << "scenario error: " << error << "\n";
            return 1;
        }
        for (const auto& scenario : scenarios) {
            std::cout << scenario.name << "\t" << scenario.description << "\n";
        }
        return 0;
    }

    const dg::boot_harness::BootHarnessResult result =
        dg::boot_harness::run_boot_harness(options);
    if (!result.trace_text.empty() || result.error.empty()) {
        std::cout << "scenario=" << result.scenario
                  << " result=" << result.result
                  << " ok=" << (result.ok ? "true" : "false")
                  << " final_state=" << result.final_state
                  << " final_screen=" << result.final_screen
                  << " ticks=" << result.ticks
                  << " last_tick=" << result.last_tick
                  << " records=" << result.trace_records
                  << " trace_sha256=" << result.trace_sha256 << "\n";
        for (const auto& snap : result.snapshots) {
            std::cout << "snapshot=" << snap.id << " screen=" << snap.screen
                      << " tick=" << snap.tick << " nodes=" << snap.nodes
                      << " sha256=" << snap.sha256 << "\n";
        }
    }
    if (!result.error.empty()) {
        std::cerr << "error: " << result.error << "\n";
    }

    bool verify_ok = true;
    if (!golden_verify.empty()) {
        const dg::boot_harness::GoldenVerifyResult verify =
            dg::boot_harness::verify_harness_golden(result, golden_verify);
        verify_ok = verify.ok;
        if (verify.ok) {
            std::cout << "golden_verified=" << verify.checked << " keys\n";
        } else {
            std::cerr << "golden verification failed";
            if (!verify.error.empty()) std::cerr << ": " << verify.error;
            std::cerr << "\n";
            for (const auto& mismatch : verify.mismatches) {
                std::cerr << "  mismatch: " << mismatch << "\n";
            }
        }
    }

    if (!result.ok || !verify_ok) return 1;
    return 0;
}
