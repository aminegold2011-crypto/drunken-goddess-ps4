// dg_regression_runner - standalone replay/regression golden corpus runner (r24).
//
// Commands:
//   verify --manifest FILE [--only ID] [--kind replay|avsync] [--json] [--verbose]
//   list   --manifest FILE [--kind replay|avsync] [--json]
//   run    --manifest FILE --only ID [--json] [--verbose] [--trace-out FILE]
//          [--report-out FILE]
//   update --manifest FILE [--only ID] [--kind replay|avsync]
//   emit-replay --out FILE [--scenario NAME]
//
// Exit codes: 0 success, 1 verification/IO failure, 2 usage error.
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <string>
#include <utility>
#include <vector>

#include "dg/replay/harness.hpp"
#include "dg/replay/regression.hpp"
#include "dg/replay/replay_codec.hpp"
#include "text/json_lite.h"

namespace {

using namespace dg::replay;

struct CliArgs {
    std::string command;
    std::string manifest;
    std::string only;
    std::string kind;
    std::string out;
    std::string scenario;
    std::string trace_out;
    std::string report_out;
    bool json = false;
    bool verbose = false;
    bool help = false;
};

void print_usage(std::ostream& out) {
    out << "usage:\n"
           "  dg_regression_runner verify --manifest FILE [--only ID] "
           "[--kind replay|avsync] [--json] [--verbose]\n"
           "  dg_regression_runner list --manifest FILE [--kind replay|avsync] [--json]\n"
           "  dg_regression_runner run --manifest FILE --only ID [--json] [--verbose] "
           "[--trace-out FILE] [--report-out FILE]\n"
           "  dg_regression_runner update --manifest FILE [--only ID] "
           "[--kind replay|avsync]\n"
           "  dg_regression_runner emit-replay --out FILE [--scenario NAME]\n"
           "  dg_regression_runner --help\n"
           "\n"
           "Exit codes: 0 success, 1 verification/IO failure, 2 usage error.\n";
}

bool parse_cli(int argc, char** argv, CliArgs& args, std::string& error) {
    if (argc < 2) {
        error = "missing command";
        return false;
    }
    args.command = argv[1];
    if (args.command == "--help" || args.command == "-h" || args.command == "help") {
        args.command = "help";
        args.help = true;
        return true;
    }
    if (args.command != "verify" && args.command != "list" && args.command != "run" &&
        args.command != "update" && args.command != "emit-replay") {
        error = "unknown command '" + args.command + "'";
        return false;
    }
    auto require_value = [&](int& i, const std::string& flag) -> bool {
        if (i + 1 >= argc) {
            error = "missing value for " + flag;
            return false;
        }
        ++i;
        return true;
    };
    for (int i = 2; i < argc; ++i) {
        const std::string arg = argv[i];
        if (arg == "--manifest") {
            if (!require_value(i, arg)) return false;
            args.manifest = argv[i];
        } else if (arg == "--only") {
            if (!require_value(i, arg)) return false;
            args.only = argv[i];
        } else if (arg == "--kind") {
            if (!require_value(i, arg)) return false;
            args.kind = argv[i];
        } else if (arg == "--out") {
            if (!require_value(i, arg)) return false;
            args.out = argv[i];
        } else if (arg == "--scenario") {
            if (!require_value(i, arg)) return false;
            args.scenario = argv[i];
        } else if (arg == "--trace-out") {
            if (!require_value(i, arg)) return false;
            args.trace_out = argv[i];
        } else if (arg == "--report-out") {
            if (!require_value(i, arg)) return false;
            args.report_out = argv[i];
        } else if (arg == "--json") {
            args.json = true;
        } else if (arg == "--verbose" || arg == "-v") {
            args.verbose = true;
        } else if (arg == "--help" || arg == "-h") {
            args.help = true;
            return true;
        } else {
            error = "unknown argument '" + arg + "'";
            return false;
        }
    }
    if (args.help) {
        return true;
    }

    auto reject_unless = [&](bool condition, const char* flag) -> bool {
        if (!condition) {
            error = std::string(flag) + " is not valid for command '" + args.command + "'";
            return false;
        }
        return true;
    };
    if (args.command == "verify") {
        if (args.manifest.empty()) {
            error = "verify requires --manifest FILE";
            return false;
        }
        if (!reject_unless(args.out.empty() && args.scenario.empty() &&
                               args.trace_out.empty() && args.report_out.empty(),
                           "unexpected option"))
            return false;
    } else if (args.command == "list") {
        if (args.manifest.empty()) {
            error = "list requires --manifest FILE";
            return false;
        }
        if (!reject_unless(args.only.empty() && !args.verbose && args.out.empty() &&
                               args.scenario.empty() && args.trace_out.empty() &&
                               args.report_out.empty(),
                           "unexpected option"))
            return false;
    } else if (args.command == "run") {
        if (args.manifest.empty()) {
            error = "run requires --manifest FILE";
            return false;
        }
        if (args.only.empty()) {
            error = "run requires --only ID";
            return false;
        }
        if (!reject_unless(args.kind.empty() && args.out.empty() && args.scenario.empty(),
                           "unexpected option"))
            return false;
    } else if (args.command == "update") {
        if (args.manifest.empty()) {
            error = "update requires --manifest FILE";
            return false;
        }
        if (!reject_unless(!args.json && !args.verbose && args.out.empty() &&
                               args.scenario.empty() && args.trace_out.empty() &&
                               args.report_out.empty(),
                           "unexpected option"))
            return false;
    } else if (args.command == "emit-replay") {
        if (args.out.empty()) {
            error = "emit-replay requires --out FILE";
            return false;
        }
        if (!reject_unless(args.manifest.empty() && args.only.empty() && args.kind.empty() &&
                               !args.json && !args.verbose && args.trace_out.empty() &&
                               args.report_out.empty(),
                           "unexpected option"))
            return false;
    }
    if (!args.kind.empty()) {
        GoldenKind parsed = GoldenKind::Replay;
        if (!parse_golden_kind(args.kind, &parsed)) {
            error = "--kind must be 'replay' or 'avsync'";
            return false;
        }
    }
    return true;
}

bool parse_kind_filter(const CliArgs& args, GoldenVerifyOptions& options) {
    if (args.kind.empty()) {
        return true;
    }
    if (!parse_golden_kind(args.kind, &options.kind_filter)) {
        return false;
    }
    options.kind_filter_set = true;
    return true;
}

std::string jbool(bool value) { return value ? "true" : "false"; }

void append_indent(std::string& out, int spaces) {
    out.append(static_cast<std::size_t>(spaces), ' ');
}

void append_string_array_json(std::string& out, const std::vector<std::string>& values,
                              int base_indent) {
    if (values.empty()) {
        out += "[]";
        return;
    }
    out += "[\n";
    for (std::size_t i = 0; i < values.size(); ++i) {
        append_indent(out, base_indent + 2);
        out += dg::text::json_quote(values[i]);
        out += i + 1 < values.size() ? ",\n" : "\n";
    }
    append_indent(out, base_indent);
    out += "]";
}

void append_replay_metrics_json(std::string& out, const ReplayGoldenMetrics& metrics,
                                int base_indent) {
    const std::pair<const char*, std::uint64_t> fields[] = {
        {"frames", metrics.frames},
        {"events", metrics.events},
        {"ticks", metrics.ticks},
        {"events_dispatched", metrics.events_dispatched},
        {"transitions", metrics.transitions},
        {"renders", metrics.renders},
        {"quit", metrics.quit},
        {"stack_empty", metrics.stack_empty},
    };
    out += "{\n";
    for (std::size_t i = 0; i < sizeof(fields) / sizeof(fields[0]); ++i) {
        append_indent(out, base_indent + 2);
        out += dg::text::json_quote(fields[i].first);
        out += ": ";
        out += std::to_string(fields[i].second);
        out += i + 1 < sizeof(fields) / sizeof(fields[0]) ? ",\n" : "\n";
    }
    append_indent(out, base_indent);
    out += "}";
}

void append_avsync_metrics_json(std::string& out, const AvsyncGoldenMetrics& metrics,
                                int base_indent) {
    const std::pair<const char*, std::uint64_t> fields[] = {
        {"ticks", metrics.ticks},
        {"running_ticks", metrics.running_ticks},
        {"paused_ticks", metrics.paused_ticks},
        {"stalled_ticks", metrics.stalled_ticks},
        {"underrun_ticks", metrics.underrun_ticks},
        {"clock_updates", metrics.clock_updates},
        {"audio_driven_updates", metrics.audio_driven_updates},
        {"platform_fallback_updates", metrics.platform_fallback_updates},
        {"stall_fallbacks", metrics.stall_fallbacks},
        {"hard_resyncs", metrics.hard_resyncs},
        {"rendered_frames", metrics.rendered_frames},
        {"sim_ticks_run", metrics.sim_ticks_run},
        {"sim_ticks_dropped", metrics.sim_ticks_dropped},
    };
    out += "{\n";
    for (std::size_t i = 0; i < sizeof(fields) / sizeof(fields[0]); ++i) {
        append_indent(out, base_indent + 2);
        out += dg::text::json_quote(fields[i].first);
        out += ": ";
        out += std::to_string(fields[i].second);
        out += i + 1 < sizeof(fields) / sizeof(fields[0]) ? ",\n" : "\n";
    }
    append_indent(out, base_indent);
    out += "}";
}

void append_result_json(std::string& out, const GoldenEntryResult& result, int base_indent,
                        bool include_output) {
    out += "{\n";
    auto key = [&](const char* name) {
        append_indent(out, base_indent + 2);
        out += dg::text::json_quote(name);
        out += ": ";
    };
    key("id");
    out += dg::text::json_quote(result.id) + ",\n";
    key("kind");
    out += dg::text::json_quote(golden_kind_name(result.kind)) + ",\n";
    key("scenario");
    out += dg::text::json_quote(result.scenario) + ",\n";
    key("passed");
    out += jbool(result.passed) + ",\n";
    key("expected_hash");
    out += dg::text::json_quote(result.expected_hash) + ",\n";
    key("actual_hash");
    out += dg::text::json_quote(result.actual_hash) + ",\n";
    key("hash_ok");
    out += jbool(result.hash_ok) + ",\n";
    key("metrics_ok");
    out += jbool(result.metrics_ok) + ",\n";
    if (result.kind == GoldenKind::Replay) {
        key("codec_ok");
        out += jbool(result.codec_ok) + ",\n";
        key("live_record_ok");
        out += jbool(result.live_record_ok) + ",\n";
        key("replay_metrics");
        append_replay_metrics_json(out, result.replay_metrics, base_indent + 2);
        out += ",\n";
        key("binary_bytes");
        out += std::to_string(result.binary_bytes) + ",\n";
        key("json_bytes");
        out += std::to_string(result.json_bytes) + ",\n";
    } else {
        key("avsync_metrics");
        append_avsync_metrics_json(out, result.avsync_metrics, base_indent + 2);
        out += ",\n";
    }
    key("failures");
    append_string_array_json(out, result.failures, base_indent + 2);
    if (include_output) {
        if (!result.trace_text.empty()) {
            out += ",\n";
            key("trace_text");
            out += dg::text::json_quote(result.trace_text);
        }
        if (!result.report_text.empty()) {
            out += ",\n";
            key("report_text");
            out += dg::text::json_quote(result.report_text);
        }
    }
    out += "\n";
    append_indent(out, base_indent);
    out += "}";
}

std::string format_result_line(const GoldenEntryResult& result) {
    std::string line = result.passed ? "PASS " : "FAIL ";
    line += result.id;
    line += " kind=";
    line += golden_kind_name(result.kind);
    line += " scenario=";
    line += result.scenario;
    line += " hash_ok=";
    line += result.hash_ok ? "yes" : "no";
    line += " metrics_ok=";
    line += result.metrics_ok ? "yes" : "no";
    if (result.kind == GoldenKind::Replay) {
        line += " codec_ok=";
        line += result.codec_ok ? "yes" : "no";
        line += " live_record_ok=";
        line += result.live_record_ok ? "yes" : "no";
        line += " binary_bytes=" + std::to_string(result.binary_bytes);
        line += " json_bytes=" + std::to_string(result.json_bytes);
    }
    line += " expected=" + result.expected_hash;
    line += " actual=" + result.actual_hash;
    if (!result.failures.empty()) {
        line += " failures=";
        for (std::size_t i = 0; i < result.failures.size(); ++i) {
            if (i != 0) {
                line += " | ";
            }
            line += result.failures[i];
        }
    }
    return line;
}

std::string verify_summary_json(const CliArgs& args, const GoldenVerifySummary& summary,
                                bool include_output) {
    std::string out;
    out += "{\n";
    out += "  \"manifest\": " + dg::text::json_quote(args.manifest) + ",\n";
    out += "  \"ok\": " + jbool(summary.ok) + ",\n";
    out += "  \"error\": " + dg::text::json_quote(summary.error) + ",\n";
    out += "  \"entries_total\": " + std::to_string(summary.total_entries) + ",\n";
    out += "  \"entries_checked\": " + std::to_string(summary.checked) + ",\n";
    out += "  \"passed\": " + std::to_string(summary.passed) + ",\n";
    out += "  \"failed\": " + std::to_string(summary.failed) + ",\n";
    out += "  \"results\": [";
    if (summary.results.empty()) {
        out += "]\n";
        out += "}\n";
        return out;
    }
    out += "\n";
    for (std::size_t i = 0; i < summary.results.size(); ++i) {
        append_indent(out, 4);
        append_result_json(out, summary.results[i], 4, include_output);
        out += i + 1 < summary.results.size() ? ",\n" : "\n";
    }
    out += "  ]\n";
    out += "}\n";
    return out;
}

void print_summary_text(const CliArgs& args, const GoldenVerifySummary& summary,
                        bool print_output) {
    if (!summary.error.empty()) {
        std::cout << "FAIL manifest=" << args.manifest << " error=" << summary.error << "\n";
        std::cout << "summary: entries=" << summary.total_entries
                  << " checked=" << summary.checked << " passed=" << summary.passed
                  << " failed=" << summary.failed << " ok=no\n";
        return;
    }
    for (const GoldenEntryResult& result : summary.results) {
        std::cout << format_result_line(result) << "\n";
        if (print_output) {
            if (!result.trace_text.empty()) {
                std::cout << result.trace_text;
                if (result.trace_text.back() != '\n') {
                    std::cout << "\n";
                }
            }
            if (!result.report_text.empty()) {
                std::cout << result.report_text;
                if (result.report_text.back() != '\n') {
                    std::cout << "\n";
                }
            }
        }
    }
    std::cout << "summary: manifest=" << args.manifest
              << " entries=" << summary.total_entries << " checked=" << summary.checked
              << " passed=" << summary.passed << " failed=" << summary.failed
              << " ok=" << (summary.ok ? "yes" : "no") << "\n";
}

bool write_output_file(const std::string& path, const std::string& text,
                       std::string& error) {
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    if (!out) {
        error = "cannot open file for writing: " + path;
        return false;
    }
    out.write(text.data(), static_cast<std::streamsize>(text.size()));
    if (!out) {
        error = "failed while writing file: " + path;
        return false;
    }
    return true;
}

int cmd_verify(const CliArgs& args) {
    GoldenVerifyOptions options;
    options.only_id = args.only;
    options.capture_output = args.verbose;
    if (!parse_kind_filter(args, options)) {
        std::cerr << "error: invalid --kind\n";
        return 2;
    }
    const GoldenVerifySummary summary = verify_golden_corpus(args.manifest, options);
    if (args.json) {
        std::cout << verify_summary_json(args, summary, args.verbose);
    } else {
        print_summary_text(args, summary, args.verbose);
    }
    return summary.ok ? 0 : 1;
}

int cmd_list(const CliArgs& args) {
    GoldenLoadResult loaded = load_golden_manifest(args.manifest);
    if (!loaded.ok) {
        std::cerr << "error: " << loaded.error << "\n";
        return 1;
    }
    GoldenKind filter_kind = GoldenKind::Replay;
    const bool has_filter = !args.kind.empty() && parse_golden_kind(args.kind, &filter_kind);
    if (!args.kind.empty() && !has_filter) {
        std::cerr << "error: --kind must be 'replay' or 'avsync'\n";
        return 2;
    }
    std::vector<const GoldenEntry*> entries;
    for (const GoldenEntry& entry : loaded.manifest.entries) {
        if (!has_filter || entry.kind == filter_kind) {
            entries.push_back(&entry);
        }
    }
    if (entries.empty()) {
        std::cerr << "error: no golden entries match kind '" << args.kind << "'\n";
        return 1;
    }

    if (args.json) {
        std::string out;
        out += "{\n";
        out += "  \"manifest\": " + dg::text::json_quote(args.manifest) + ",\n";
        out += "  \"contract\": " +
               dg::text::json_quote(loaded.manifest.contract) + ",\n";
        out += "  \"version\": " + std::to_string(loaded.manifest.version) + ",\n";
        out += "  \"entries\": [\n";
        for (std::size_t i = 0; i < entries.size(); ++i) {
            const GoldenEntry& entry = *entries[i];
            append_indent(out, 4);
            out += "{\n";
            auto key = [&](const char* name) {
                append_indent(out, 6);
                out += dg::text::json_quote(name);
                out += ": ";
            };
            key("id");
            out += dg::text::json_quote(entry.id) + ",\n";
            key("kind");
            out += dg::text::json_quote(golden_kind_name(entry.kind)) + ",\n";
            key("scenario");
            out += dg::text::json_quote(entry.scenario) + ",\n";
            if (entry.kind == GoldenKind::Replay) {
                key("input");
                out += dg::text::json_quote(entry.input) + ",\n";
                if (!entry.regenerate.empty()) {
                    key("regenerate");
                    out += dg::text::json_quote(entry.regenerate) + ",\n";
                }
            }
            key("expected_hash");
            out += dg::text::json_quote(entry.expected_hash) + "\n";
            append_indent(out, 4);
            out += "}";
            out += i + 1 < entries.size() ? ",\n" : "\n";
        }
        out += "  ]\n}\n";
        std::cout << out;
        return 0;
    }

    for (const GoldenEntry* entry : entries) {
        std::cout << entry->id << " kind=" << golden_kind_name(entry->kind)
                  << " scenario=" << entry->scenario
                  << " expected_hash=" << entry->expected_hash;
        if (entry->kind == GoldenKind::Replay) {
            std::cout << " input=" << entry->input;
            if (!entry->regenerate.empty()) {
                std::cout << " regenerate=" << entry->regenerate;
            }
        }
        std::cout << "\n";
    }
    return 0;
}

int cmd_run(const CliArgs& args) {
    GoldenVerifyOptions options;
    options.only_id = args.only;
    options.capture_output = true;
    const GoldenVerifySummary summary = verify_golden_corpus(args.manifest, options);
    if (!summary.error.empty() || summary.results.empty()) {
        const std::string message =
            summary.error.empty() ? "golden entry did not produce a result" : summary.error;
        if (args.json) {
            std::cout << verify_summary_json(args, summary, false);
        } else {
            std::cerr << "error: " << message << "\n";
        }
        return 1;
    }
    const GoldenEntryResult& result = summary.results.front();
    if (!args.trace_out.empty() && result.kind != GoldenKind::Replay) {
        std::cerr << "error: --trace-out is only valid for replay entries\n";
        return 2;
    }
    if (!args.report_out.empty() && result.kind != GoldenKind::Avsync) {
        std::cerr << "error: --report-out is only valid for avsync entries\n";
        return 2;
    }
    std::string write_error;
    if (!args.trace_out.empty() &&
        !write_output_file(args.trace_out, result.trace_text, write_error)) {
        std::cerr << "error: " << write_error << "\n";
        return 1;
    }
    if (!args.report_out.empty() &&
        !write_output_file(args.report_out, result.report_text, write_error)) {
        std::cerr << "error: " << write_error << "\n";
        return 1;
    }

    if (args.json) {
        std::string out;
        out += "{\n";
        out += "  \"manifest\": " + dg::text::json_quote(args.manifest) + ",\n";
        out += "  \"ok\": " + jbool(result.passed) + ",\n";
        out += "  \"result\": ";
        append_result_json(out, result, 2, args.verbose);
        out += "\n}\n";
        std::cout << out;
    } else {
        if (args.verbose) {
            if (!result.trace_text.empty()) {
                std::cout << result.trace_text;
                if (result.trace_text.back() != '\n') {
                    std::cout << "\n";
                }
            }
            if (!result.report_text.empty()) {
                std::cout << result.report_text;
                if (result.report_text.back() != '\n') {
                    std::cout << "\n";
                }
            }
        }
        std::cout << format_result_line(result) << "\n";
        if (!args.trace_out.empty()) {
            std::cout << "wrote_trace=" << args.trace_out << " bytes="
                      << result.trace_text.size() << "\n";
        }
        if (!args.report_out.empty()) {
            std::cout << "wrote_report=" << args.report_out << " bytes="
                      << result.report_text.size() << "\n";
        }
    }
    return result.passed ? 0 : 1;
}

int cmd_update(const CliArgs& args) {
    GoldenVerifyOptions options;
    options.only_id = args.only;
    if (!parse_kind_filter(args, options)) {
        std::cerr << "error: invalid --kind\n";
        return 2;
    }
    const GoldenUpdateSummary summary = update_golden_corpus(args.manifest, options);
    if (!summary.ok) {
        std::cerr << "error: " << summary.error << "\n";
        return 1;
    }
    std::cout << "updated=" << summary.updated << "\n";
    for (const std::string& id : summary.updated_ids) {
        std::cout << "updated " << id << "\n";
    }
    return 0;
}

int cmd_emit_replay(const CliArgs& args) {
    if (!args.scenario.empty()) {
        ReplayData probe;
        probe.header.scenario = args.scenario;
        std::string validation;
        if (!validate_replay(probe, &validation)) {
            std::cerr << "error: invalid --scenario: " << validation << "\n";
            return 2;
        }
    }
    BootFlowRecordResult recorded = record_boot_flow_scenario(args.scenario);
    if (!recorded.ok) {
        std::cerr << "error: record failed: " << recorded.error << "\n";
        return 1;
    }
    std::string encode_error;
    const std::string json = encode_replay_json(recorded.data, &encode_error);
    if (json.empty()) {
        std::cerr << "error: encode failed: " << encode_error << "\n";
        return 1;
    }
    const std::filesystem::path out_path(args.out);
    if (out_path.has_parent_path()) {
        std::error_code ec;
        std::filesystem::create_directories(out_path.parent_path(), ec);
    }
    std::string write_error;
    if (!write_output_file(args.out, json, write_error)) {
        std::cerr << "error: " << write_error << "\n";
        return 1;
    }
    std::cout << "recorded scenario=" << recorded.data.header.scenario
              << " frames=" << recorded.frames
              << " events=" << recorded.data.event_count()
              << " trace_hash=" << recorded.live_trace_hash
              << " saved=" << args.out << "\n";
    return 0;
}

} // namespace

int main(int argc, char** argv) {
    CliArgs args;
    std::string error;
    if (!parse_cli(argc, argv, args, error)) {
        std::cerr << "error: " << error << "\n";
        print_usage(std::cerr);
        return 2;
    }
    if (args.help) {
        print_usage(std::cout);
        return 0;
    }
    if (args.command == "verify") {
        return cmd_verify(args);
    }
    if (args.command == "list") {
        return cmd_list(args);
    }
    if (args.command == "run") {
        return cmd_run(args);
    }
    if (args.command == "update") {
        return cmd_update(args);
    }
    if (args.command == "emit-replay") {
        return cmd_emit_replay(args);
    }
    print_usage(std::cerr);
    return 2;
}
