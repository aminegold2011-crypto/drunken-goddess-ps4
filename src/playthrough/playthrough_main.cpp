// dg_playthrough - p20 host full-playthrough CLI.
//
// Runs the composed boot -> title -> menu -> bar_round -> search -> result ->
// save -> load playthrough, writes a canonical dg-parity-trace-v1 trace, and
// prints the record count / final tick / sha256 on stdout. No wall-clock or
// host paths are written into the trace.
#include <cerrno>
#include <cstdint>
#include <cstdlib>
#include <filesystem>
#include <fstream>
#include <iostream>
#include <map>
#include <string>
#include <string_view>
#include <vector>

#if defined(_WIN32)
#include <fcntl.h>
#include <io.h>
#endif

#include "boot_harness/trace_json.h"
#include "playthrough/playthrough.h"

namespace {

void print_usage() {
    std::cout << "usage: dg_playthrough [--repo-root DIR] [--out DIR] [--save-dir DIR]\n"
                 "                     [--trace FILE] [--summary FILE] [--seed N]\n"
                 "                     [--no-reset-save] [--help]\n";
}

// P93-12: --seed only accepts a non-negative decimal integer.  The previous
// std::strtoull(argv, nullptr, 10) silently mapped "abc" to 0, "-1" to
// ULLONG_MAX and accepted "12x" as 12 instead of failing the launch argument.
bool parse_seed(const char* text, std::uint64_t* out) {
    if (text == nullptr || *text == '\0') {
        return false;
    }
    for (const char* p = text; *p != '\0'; ++p) {
        if (*p < '0' || *p > '9') {
            return false;
        }
    }
    errno = 0;
    char* end = nullptr;
    const unsigned long long value = std::strtoull(text, &end, 10);
    if (errno == ERANGE || end == text || end == nullptr || *end != '\0') {
        return false;
    }
    *out = static_cast<std::uint64_t>(value);
    return true;
}

bool write_text_file(const std::string& path, const std::string& text, std::string* error) {
    namespace fs = std::filesystem;
    std::error_code ec;
    const fs::path p = fs::path(path);
    if (p.has_parent_path()) {
        fs::create_directories(p.parent_path(), ec);
        if (ec) {
            *error = "cannot create parent directory";
            return false;
        }
    }
    std::ofstream out(p, std::ios::binary | std::ios::trunc);
    if (!out) {
        *error = "cannot open output file";
        return false;
    }
    out.write(text.data(), static_cast<std::streamsize>(text.size()));
    out.flush();
    if (!out) {
        *error = "failed while writing output file";
        return false;
    }
    return true;
}

}  // namespace

int main(int argc, char** argv) {
    using dg::boot_harness::detail::JVal;

#if defined(_WIN32)
    _setmode(_fileno(stdout), _O_BINARY);
#endif

    std::string repo_root = ".";
    std::string out = "playthrough_output";
    std::string save_dir;
    std::string trace_path;
    std::string summary_path;
    std::uint64_t seed = 20261229;
    bool reset_save = true;

    for (int i = 1; i < argc; ++i) {
        const std::string_view arg(argv[i]);
        const auto need_value = [&](const char* opt) -> const char* {
            if (i + 1 >= argc) {
                std::cerr << "error: " << opt << " requires a value\n";
                return nullptr;
            }
            return argv[++i];
        };
        if (arg == "--repo-root") {
            const char* v = need_value("--repo-root");
            if (v == nullptr) return 2;
            repo_root = v;
        } else if (arg == "--out") {
            const char* v = need_value("--out");
            if (v == nullptr) return 2;
            out = v;
        } else if (arg == "--save-dir") {
            const char* v = need_value("--save-dir");
            if (v == nullptr) return 2;
            save_dir = v;
        } else if (arg == "--trace") {
            const char* v = need_value("--trace");
            if (v == nullptr) return 2;
            trace_path = v;
        } else if (arg == "--summary") {
            const char* v = need_value("--summary");
            if (v == nullptr) return 2;
            summary_path = v;
        } else if (arg == "--seed") {
            const char* v = need_value("--seed");
            if (v == nullptr) return 2;
            if (!parse_seed(v, &seed)) {
                std::cerr << "error: --seed requires a non-negative decimal integer, got: '"
                          << v << "'\n";
                return 2;
            }
        } else if (arg == "--no-reset-save") {
            reset_save = false;
        } else if (arg == "--help" || arg == "-h") {
            print_usage();
            return 0;
        } else {
            std::cerr << "error: unknown argument: " << arg << "\n";
            print_usage();
            return 2;
        }
    }

    dg::playthrough::PlaythroughOptions options;
    options.repo_root = repo_root;
    options.output_dir = out;
    options.save_dir = save_dir;
    options.reset_save_dir = reset_save;
    options.session_seed = seed;

    const dg::playthrough::PlaythroughResult result =
        dg::playthrough::run_playthrough(options);
    if (!result.ok) {
        std::cerr << "error: " << result.error << "\n";
        return 1;
    }

    std::string err;
    std::string written_trace;
    if (trace_path.empty()) {
        if (!dg::playthrough::write_playthrough_trace(result, out, &err)) {
            std::cerr << "error: " << err << "\n";
            return 1;
        }
        written_trace = out + "/trace.jsonl";
    } else {
        if (!write_text_file(trace_path, result.trace_text, &err)) {
            std::cerr << "error: " << err << "\n";
            return 1;
        }
        written_trace = trace_path;
    }

    if (!summary_path.empty()) {
        std::map<std::string, JVal> summary;
        summary["ok"] = JVal::boolean(true);
        summary["sha256"] = JVal::str(result.trace_sha256);
        summary["records"] = JVal::integer(result.records);
        summary["body_records"] = JVal::integer(result.body_records);
        summary["final_tick"] = JVal::integer(result.final_tick);
        summary["final_screen"] = JVal::str(result.final_screen);
        std::vector<JVal> screens;
        for (const std::string& s : result.screens) {
            screens.push_back(JVal::str(s));
        }
        summary["screens"] = JVal::array(std::move(screens));
        std::map<std::string, JVal> counters;
        for (const auto& kv : result.counters) {
            counters[kv.first] = JVal::integer(kv.second);
        }
        summary["counters"] = JVal::object(std::move(counters));
        std::vector<JVal> notes;
        for (const std::string& n : result.notes) {
            notes.push_back(JVal::str(n));
        }
        summary["notes"] = JVal::array(std::move(notes));
        const std::string text = JVal::object(std::move(summary)).dump() + "\n";
        if (!write_text_file(summary_path, text, &err)) {
            std::cerr << "error: summary: " << err << "\n";
            return 1;
        }
    }

    std::cout << "ok=1 records=" << result.records
              << " body_records=" << result.body_records
              << " final_tick=" << result.final_tick
              << " final_screen=" << result.final_screen
              << " sha256=" << result.trace_sha256
              << " trace=" << written_trace << "\n";
    return 0;
}
