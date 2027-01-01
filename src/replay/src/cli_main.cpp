// dg_replay - record / replay / inspect deterministic input replay files (r07).
#include <cstdint>
#include <fstream>
#include <iostream>
#include <string>
#include <vector>

#include "dg/replay/harness.hpp"
#include "dg/replay/replay.hpp"

namespace {

using namespace dg::replay;

void print_usage(std::ostream& out) {
    out << "usage:\n"
           "  dg_replay record --out FILE [--format binary|json] [--scenario NAME] [--trace-out FILE]\n"
           "  dg_replay replay --in FILE [--expect-hash HEX64] [--verbose] [--trace-out FILE]\n"
           "  dg_replay inspect --in FILE\n";
}

bool write_text_file(const std::string& path, const std::string& text) {
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    if (!out) {
        return false;
    }
    out.write(text.data(), static_cast<std::streamsize>(text.size()));
    return static_cast<bool>(out);
}

bool valid_hash(const std::string& text) {
    if (text.size() != 64) {
        return false;
    }
    for (char ch : text) {
        if (!((ch >= '0' && ch <= '9') || (ch >= 'a' && ch <= 'f'))) {
            return false;
        }
    }
    return true;
}

struct Args {
    std::string command;
    std::string in_path;
    std::string out_path;
    std::string trace_out;
    std::string scenario;
    std::string expect_hash;
    ReplayFormat format = ReplayFormat::Binary;
    bool format_set = false;
    bool verbose = false;
};

bool parse_args(int argc, char** argv, Args& args, std::string& error) {
    if (argc < 2) {
        error = "missing command";
        return false;
    }
    args.command = argv[1];
    if (args.command != "record" && args.command != "replay" && args.command != "inspect") {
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
        if (arg == "--in") {
            if (!require_value(i, arg)) return false;
            args.in_path = argv[i];
        } else if (arg == "--out") {
            if (!require_value(i, arg)) return false;
            args.out_path = argv[i];
        } else if (arg == "--trace-out") {
            if (!require_value(i, arg)) return false;
            args.trace_out = argv[i];
        } else if (arg == "--scenario") {
            if (!require_value(i, arg)) return false;
            args.scenario = argv[i];
        } else if (arg == "--expect-hash") {
            if (!require_value(i, arg)) return false;
            args.expect_hash = argv[i];
        } else if (arg == "--format") {
            if (!require_value(i, arg)) return false;
            const std::string value = argv[i];
            if (value == "binary") {
                args.format = ReplayFormat::Binary;
            } else if (value == "json") {
                args.format = ReplayFormat::Json;
            } else {
                error = "--format must be 'binary' or 'json'";
                return false;
            }
            args.format_set = true;
        } else if (arg == "--verbose") {
            args.verbose = true;
        } else if (arg == "--help" || arg == "-h") {
            error = "help";
            return false;
        } else {
            error = "unknown argument '" + arg + "'";
            return false;
        }
    }
    return true;
}

int cmd_record(const Args& args) {
    if (args.out_path.empty()) {
        std::cerr << "error: record requires --out FILE\n";
        return 2;
    }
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
    std::string save_error;
    if (!save_replay_file(recorded.data, args.out_path, args.format, &save_error)) {
        std::cerr << "error: " << save_error << "\n";
        return 1;
    }
    if (!args.trace_out.empty() && !write_text_file(args.trace_out, recorded.trace_text)) {
        std::cerr << "error: cannot write trace file: " << args.trace_out << "\n";
        return 1;
    }
    std::cout << "recorded scenario=" << recorded.data.header.scenario
              << " format=" << replay_format_name(args.format)
              << " frames=" << recorded.frames
              << " events=" << recorded.data.event_count()
              << " ticks=" << recorded.ticks
              << " trace_hash=" << recorded.live_trace_hash << "\n";
    std::cout << "saved " << args.out_path << "\n";
    return 0;
}

int cmd_replay(const Args& args) {
    if (args.in_path.empty()) {
        std::cerr << "error: replay requires --in FILE\n";
        return 2;
    }
    if (!args.expect_hash.empty() && !valid_hash(args.expect_hash)) {
        std::cerr << "error: --expect-hash must be 64 lowercase hex characters\n";
        return 2;
    }
    ReplayLoadResult loaded = load_replay_file(args.in_path);
    if (!loaded.ok) {
        std::cerr << "error: malformed replay: " << loaded.error << "\n";
        return 1;
    }
    BootFlowReplayResult replayed = replay_boot_flow_scenario(loaded.data);
    if (!replayed.trace_text.empty() && !args.trace_out.empty() &&
        !write_text_file(args.trace_out, replayed.trace_text)) {
        std::cerr << "error: cannot write trace file: " << args.trace_out << "\n";
        return 1;
    }
    if (args.verbose && !replayed.trace_text.empty()) {
        std::cout << replayed.trace_text;
    }
    if (!replayed.trace_text.empty() && replayed.trace_text.back() != '\n') {
        // Keep verbose/stream output tidy when the trace is printed above.
    }
    if (!args.expect_hash.empty()) {
        const bool override_match = replayed.actual_trace_hash == args.expect_hash;
        std::cout << "actual_trace_hash=" << replayed.actual_trace_hash << "\n";
        std::cout << "expected_trace_hash=" << args.expect_hash << "\n";
        if (!override_match || !replayed.ok) {
            if (!replayed.ok) {
                std::cout << "error=" << replayed.error << "\n";
            }
            std::cout << "hash_match=no\n";
            if (replayed.ok) {
                std::cerr << "error: trace hash mismatch: expected " << args.expect_hash
                          << ", got " << replayed.actual_trace_hash << "\n";
            }
            return 1;
        }
        std::cout << "scenario=" << loaded.data.header.scenario
                  << " frames=" << replayed.frames
                  << " ticks=" << replayed.ticks
                  << " events=" << replayed.events_dispatched
                  << " transitions=" << replayed.transitions_applied
                  << " renders=" << replayed.renders
                  << " quit=" << (replayed.quit_requested ? 1 : 0)
                  << " stack_empty=" << (replayed.stack_empty ? 1 : 0) << "\n";
        std::cout << "replay ok hash_match=yes\n";
        return 0;
    }
    std::cout << "actual_trace_hash=" << replayed.actual_trace_hash << "\n";
    std::cout << "expected_trace_hash=" << replayed.expected_trace_hash << "\n";
    if (!replayed.ok) {
        std::cerr << "error: " << replayed.error << "\n";
        std::cout << "replay failed hash_match=no\n";
        return 1;
    }
    std::cout << "scenario=" << loaded.data.header.scenario
              << " frames=" << replayed.frames
              << " ticks=" << replayed.ticks
              << " events=" << replayed.events_dispatched
              << " transitions=" << replayed.transitions_applied
              << " renders=" << replayed.renders
              << " quit=" << (replayed.quit_requested ? 1 : 0)
              << " stack_empty=" << (replayed.stack_empty ? 1 : 0) << "\n";
    std::cout << "replay ok hash_match="
              << (replayed.hash_matches || replayed.expected_trace_hash.empty() ? "yes" : "no")
              << "\n";
    return 0;
}

int cmd_inspect(const Args& args) {
    if (args.in_path.empty()) {
        std::cerr << "error: inspect requires --in FILE\n";
        return 2;
    }
    ReplayLoadResult loaded = load_replay_file(args.in_path);
    if (!loaded.ok) {
        std::cerr << "error: malformed replay: " << loaded.error << "\n";
        return 1;
    }
    const ReplayData& data = loaded.data;
    std::cout << "scenario=" << data.header.scenario << "\n";
    std::cout << "version=" << kReplayFormatVersion << "\n";
    std::cout << "fixed_dt=" << data.header.fixed_dt << "\n";
    std::cout << "max_fixed_steps_per_frame=" << data.header.max_fixed_steps_per_frame << "\n";
    std::cout << "max_frame_dt=" << data.header.max_frame_dt << "\n";
    std::cout << "stop_on_empty_stack=" << (data.header.stop_on_empty_stack ? 1 : 0) << "\n";
    std::cout << "frames=" << data.frames.size() << "\n";
    std::cout << "events=" << data.event_count() << "\n";
    std::cout << "expected_trace_hash=" << data.header.expected_trace_hash << "\n";
    return 0;
}

} // namespace

int main(int argc, char** argv) {
    Args args;
    std::string error;
    if (!parse_args(argc, argv, args, error)) {
        if (error != "help") {
            std::cerr << "error: " << error << "\n";
            print_usage(std::cerr);
            return 2;
        }
        print_usage(std::cout);
        return 0;
    }
    if (args.command == "record") {
        return cmd_record(args);
    }
    if (args.command == "replay") {
        return cmd_replay(args);
    }
    if (args.command == "inspect") {
        return cmd_inspect(args);
    }
    print_usage(std::cerr);
    return 2;
}
