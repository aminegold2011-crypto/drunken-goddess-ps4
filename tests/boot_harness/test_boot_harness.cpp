// p75 host boot/title/menu state-flow harness tests (host only).
//
// Runs the real harness against the committed converted datasets under
// DG_BOOT_HARNESS_REPO_ROOT and checks:
//   * scenario JSON parsing and validation;
//   * deterministic fixed-step traces for the three committed scenarios;
//   * trace envelope/ordering and structural snapshot captures;
//   * committed golden verification (and tamper detection);
//   * language/seed options, fault injection, error retry and timeout paths.
#include "boot_harness/boot_harness.h"
#include "boot_harness/trace_json.h"

#include <algorithm>
#include <chrono>
#include <cstdint>
#include <filesystem>
#include <fstream>
#include <set>
#include <sstream>
#include <string>
#include <vector>

#include "test_framework.h"

namespace {

namespace fs = std::filesystem;
using dg::boot_harness::BootHarnessOptions;
using dg::boot_harness::BootHarnessResult;
using dg::boot_harness::GoldenVerifyResult;
using dg::boot_harness::Scenario;
using dg::boot_harness::ScenarioOptions;
using dg::boot_harness::ScenarioSeed;
using dg::boot_harness::ScriptStep;
using dg::boot_harness::ScreenSnapshotInfo;
using dg::boot_harness::verify_harness_golden;

const std::string kRepoRoot = DG_BOOT_HARNESS_REPO_ROOT;
const std::string kGoldenDir = kRepoRoot + "/tests/boot_harness/golden";

class TempDir {
public:
    TempDir() {
        static int counter = 0;
        const auto base = fs::temp_directory_path();
        const auto nonce = std::chrono::steady_clock::now().time_since_epoch().count();
        for (int attempt = 0; attempt < 1000; ++attempt) {
            const auto candidate =
                base / ("dg_boot_harness_" + std::to_string(nonce) + "_" +
                        std::to_string(++counter) + "_" + std::to_string(attempt));
            std::error_code ec;
            if (fs::create_directories(candidate, ec) && !ec) {
                root_ = candidate;
                return;
            }
        }
    }
    ~TempDir() {
        std::error_code ec;
        fs::remove_all(root_, ec);
    }
    TempDir(const TempDir&) = delete;
    TempDir& operator=(const TempDir&) = delete;

    std::string sub(const std::string& child) const {
        return (root_ / child).generic_string();
    }
    std::string root_string() const { return root_.generic_string(); }

private:
    fs::path root_;
};

std::string read_text(const std::string& path) {
    std::ifstream in(fs::path(path), std::ios::binary);
    if (!in) return std::string();
    std::ostringstream buffer;
    buffer << in.rdbuf();
    return buffer.str();
}

bool write_text(const std::string& path, const std::string& text) {
    std::error_code ec;
    const fs::path p(path);
    if (p.has_parent_path()) fs::create_directories(p.parent_path(), ec);
    std::ofstream out(p, std::ios::binary | std::ios::trunc);
    if (!out) return false;
    out.write(text.data(), static_cast<std::streamsize>(text.size()));
    return static_cast<bool>(out);
}

bool file_exists(const std::string& path) {
    std::error_code ec;
    return fs::exists(fs::path(path), ec);
}

bool contains_text(const std::string& haystack, const std::string& needle) {
    return haystack.find(needle) != std::string::npos;
}

int counter_value(const BootHarnessResult& result, const std::string& key) {
    const auto it = result.counters.find(key);
    return it == result.counters.end() ? 0 : it->second;
}

std::vector<std::string> split_lines(const std::string& text) {
    std::vector<std::string> lines;
    std::size_t start = 0;
    while (start < text.size()) {
        const std::size_t end = text.find('\n', start);
        if (end == std::string::npos) {
            lines.push_back(text.substr(start));
            break;
        }
        lines.push_back(text.substr(start, end - start));
        start = end + 1;
    }
    return lines;
}

std::string top_level_type(const std::string& line) {
    const std::string needle = "\"type\":\"";
    const std::size_t pos = line.find(needle);
    if (pos == std::string::npos) return std::string();
    const std::size_t begin = pos + needle.size();
    const std::size_t end = line.find('"', begin);
    if (end == std::string::npos) return std::string();
    return line.substr(begin, end - begin);
}

int tick_field(const std::string& line) {
    const std::string needle = "\"tick\":";
    const std::size_t pos = line.find(needle);
    if (pos == std::string::npos) return -1;
    std::size_t begin = pos + needle.size();
    if (begin >= line.size()) return -1;
    bool negative = false;
    if (line[begin] == '-') {
        negative = true;
        ++begin;
    }
    int value = 0;
    bool digits = false;
    while (begin < line.size() && line[begin] >= '0' && line[begin] <= '9') {
        value = value * 10 + (line[begin] - '0');
        ++begin;
        digits = true;
    }
    if (!digits) return -1;
    return negative ? -value : value;
}

int count_occurrences(const std::string& haystack, const std::string& needle) {
    if (needle.empty()) return 0;
    int count = 0;
    std::size_t pos = 0;
    while ((pos = haystack.find(needle, pos)) != std::string::npos) {
        ++count;
        pos += needle.size();
    }
    return count;
}

void check_trace_envelope(dg::test::CheckContext& dg_ctx,
                          const BootHarnessResult& result) {
    CHECK(!result.trace_text.empty());
    CHECK(!result.trace_text.empty() && result.trace_text.back() == '\n');
    CHECK(!contains_text(result.trace_text, "\r"));
    CHECK(!contains_text(result.trace_text, "\n\n"));
    CHECK(!contains_text(result.trace_text, kRepoRoot));
    CHECK(!contains_text(result.trace_text, "C:/"));
    CHECK(!contains_text(result.trace_text, "C:\\"));
    CHECK_EQ(result.trace_sha256,
             dg::boot_harness::detail::sha256_hex(result.trace_text));
    CHECK_EQ(result.trace_sha256.size(), static_cast<std::size_t>(64));

    const std::vector<std::string> lines = split_lines(result.trace_text);
    CHECK_EQ(static_cast<int>(lines.size()), result.trace_records);
    CHECK_EQ(result.trace_lines, result.trace_records);
    CHECK(lines.size() >= 2);
    if (lines.size() < 2) return;

    const std::string header_type = top_level_type(lines.front());
    CHECK_EQ(header_type, std::string("header"));
    CHECK(contains_text(lines.front(), "\"schema\":\"dg-parity-trace-v1\""));
    CHECK(contains_text(lines.front(), "\"source\":\"port\""));
    CHECK(contains_text(lines.front(), "\"tick_rate\":60"));
    CHECK(contains_text(lines.front(), "\"scenario\":\"" + result.scenario + "\""));
    CHECK(contains_text(lines.front(), "\"screens\":["));
    CHECK(contains_text(lines.front(), result.trace_sha256.empty() ? "never" : "evidence"));

    const std::string summary_type = top_level_type(lines.back());
    CHECK_EQ(summary_type, std::string("summary"));
    CHECK(contains_text(lines.back(), "\"result\":\"" + result.result + "\""));
    CHECK(contains_text(lines.back(), "\"counters\":{"));

    static const std::set<std::string> kAllowedTypes = {
        "header", "input", "state", "event", "rng", "score", "ui", "audio",
        "video", "save", "screenshot", "summary"};
    int last_tick = -1;
    std::set<std::string> seen_types;
    for (const std::string& line : lines) {
        CHECK(!line.empty());
        const std::string type = top_level_type(line);
        CHECK(kAllowedTypes.count(type) == 1);
        seen_types.insert(type);
        const int tick = tick_field(line);
        CHECK(tick >= 0);
        CHECK(tick >= last_tick);
        if (tick >= last_tick) last_tick = tick;
        if (type == "state") {
            CHECK(contains_text(line, "\"phase\":"));
            CHECK(contains_text(line, "\"screen\":"));
            CHECK(contains_text(line, "\"stack_depth\":"));
        } else if (type == "input") {
            CHECK(contains_text(line, "\"device\":\"keyboard\""));
            CHECK(contains_text(line, "\"action_set\":"));
        } else if (type == "video") {
            CHECK(contains_text(line, "\"action\":"));
            CHECK(contains_text(line, "\"asset\":"));
        } else if (type == "save") {
            CHECK(contains_text(line, "\"action\":"));
            CHECK(contains_text(line, "\"slot\":"));
            CHECK(contains_text(line, "\"result\":"));
        }
    }
    CHECK(seen_types.count("header") == 1);
    CHECK(seen_types.count("summary") == 1);
    CHECK(seen_types.count("state") == 1);
    CHECK(seen_types.count("event") == 1);
    CHECK(seen_types.count("input") == 1 || result.counters.count("input_presses") == 0);
    CHECK_EQ(tick_field(lines.back()), result.last_tick);

    // State records must sequence exactly as reported by the result.
    std::vector<std::string> state_raws;
    const std::string state_needle = "\"raw\":\"";
    for (std::size_t i = 1; i + 1 < lines.size(); ++i) {
        if (top_level_type(lines[i]) != "state") continue;
        const std::size_t pos = lines[i].find(state_needle);
        if (pos == std::string::npos) continue;
        const std::size_t begin = pos + state_needle.size();
        const std::size_t end = lines[i].find('"', begin);
        if (end != std::string::npos) state_raws.push_back(lines[i].substr(begin, end - begin));
    }
    CHECK_EQ(state_raws.size(), result.state_sequence.size());
    for (std::size_t i = 0; i < state_raws.size() && i < result.state_sequence.size(); ++i) {
        CHECK_EQ(state_raws[i], result.state_sequence[i]);
    }
}

void check_snapshots(dg::test::CheckContext& dg_ctx,
                     const BootHarnessResult& result,
                     const std::vector<std::string>& expected_ids) {
    REQUIRE(result.snapshots.size() == expected_ids.size());
    REQUIRE(result.snapshot_files.size() == expected_ids.size());
    for (std::size_t i = 0; i < expected_ids.size(); ++i) {
        const ScreenSnapshotInfo& snap = result.snapshots[i];
        CHECK_EQ(snap.id, expected_ids[i]);
        CHECK(!snap.label.empty());
        CHECK(!snap.screen.empty());
        CHECK(snap.tick >= 0);
        CHECK(snap.nodes > 0);
        CHECK(snap.drawn > 0);
        CHECK(snap.sha256.size() == 64);
        CHECK_EQ(snap.path, std::string("screens/") + snap.id + ".json");
        CHECK_EQ(result.snapshot_files[i].info.id, snap.id);
        CHECK_EQ(result.snapshot_files[i].info.sha256, snap.sha256);
        CHECK_EQ(dg::boot_harness::detail::sha256_hex(result.snapshot_files[i].json_text),
                 snap.sha256);
        CHECK(contains_text(result.snapshot_files[i].json_text,
                            "\"schema\":\"dgps4.boot_harness_snapshot/1\""));
        CHECK(contains_text(result.snapshot_files[i].json_text,
                            "\"label\":\"" + snap.label + "\""));
        CHECK(contains_text(result.snapshot_files[i].json_text, "\"nodes\":["));
    }
}

void check_written_outputs(dg::test::CheckContext& dg_ctx,
                           const BootHarnessResult& result,
                           const std::string& output_dir) {
    CHECK_EQ(result.trace_path, std::string("trace.jsonl"));
    CHECK_EQ(result.golden_path, std::string("golden.txt"));
    CHECK_EQ(result.summary_path, std::string("summary.json"));
    CHECK_EQ(result.screens_dir, std::string("screens"));
    CHECK_EQ(read_text(output_dir + "/trace.jsonl"), result.trace_text);
    CHECK_EQ(read_text(output_dir + "/golden.txt"), result.golden_text);
    const std::string summary = read_text(output_dir + "/summary.json");
    CHECK(!summary.empty());
    CHECK(contains_text(summary, "\"schema\":\"dgps4.boot_harness_summary/1\""));
    CHECK(contains_text(summary, "\"scenario\":\"" + result.scenario + "\""));
    CHECK(contains_text(summary, "\"trace_sha256\":\"" + result.trace_sha256 + "\""));
    CHECK(contains_text(summary, "\"script_notes\":["));
    for (const auto& snap : result.snapshots) {
        CHECK(file_exists(output_dir + "/" + snap.path));
        CHECK_EQ(read_text(output_dir + "/" + snap.path), result.snapshot_files[
                     static_cast<std::size_t>(&snap - result.snapshots.data())].json_text);
    }
}

void check_golden(dg::test::CheckContext& dg_ctx,
                  const BootHarnessResult& result,
                  const std::string& golden_path) {
    const GoldenVerifyResult verify = verify_harness_golden(result, golden_path);
    CHECK(verify.ok);
    CHECK(verify.error.empty());
    CHECK(verify.mismatches.empty());
    CHECK(verify.checked >= 40);
    CHECK_EQ(result.golden_text, read_text(golden_path));
}

BootHarnessOptions base_options(const TempDir& tmp, const std::string& scenario,
                                const std::string& out_name) {
    BootHarnessOptions options;
    options.repo_root = kRepoRoot;
    options.output_dir = tmp.sub(out_name);
    options.fresh = true;
    options.write_outputs = true;
    options.scenario = scenario;
    return options;
}

ScriptStep make_step(const std::string& wait_state, std::vector<std::string> keys,
                     const std::string& note = "") {
    ScriptStep step;
    step.wait_state = wait_state;
    step.keys = std::move(keys);
    step.note = note;
    return step;
}

}  // namespace

TEST_CASE("boot_harness.scenario_parser") {
    const std::string valid = R"JSON({
      "schema": "dgps4.boot_harness_scenarios/1",
      "scenarios": [
        {
          "name": "mini",
          "description": "minimal valid scenario",
          "seed": {
            "has_played_boot_flow": true,
            "has_saved_language": true,
            "language_code": "en",
            "has_game_save": true
          },
          "options": {
            "skip_splash": true,
            "replay_boot_flow": true,
            "memory_save": false,
            "system_language": "ja",
            "no_language_select": true
          },
          "steps": [
            {
              "wait": "title",
              "wait_focus": "Root/VerticalBox_0/Button_NewGame/NavButton",
              "keys": ["Down", "Enter"],
              "note": "open settings",
              "min_ticks": 2,
              "timeout_ticks": 123,
              "hold_frames": 3,
              "gap_frames": 0
            },
            {"wait": "settings"}
          ]
        }
      ]
    })JSON";
    std::vector<Scenario> scenarios;
    std::string error;
    REQUIRE(dg::boot_harness::parse_scenarios_json(valid, &scenarios, &error));
    CHECK(error.empty());
    REQUIRE(scenarios.size() == 1);
    const Scenario& s = scenarios[0];
    CHECK_EQ(s.name, std::string("mini"));
    CHECK_EQ(s.description, std::string("minimal valid scenario"));
    CHECK(s.seed.has_played_boot_flow);
    CHECK(s.seed.has_saved_language);
    CHECK_EQ(s.seed.language_code, std::string("en"));
    CHECK(s.seed.has_game_save);
    CHECK(s.options.skip_splash);
    CHECK(s.options.replay_boot_flow);
    CHECK(!s.options.memory_save);
    CHECK_EQ(s.options.system_language, std::string("ja"));
    CHECK(s.options.no_language_select);
    REQUIRE(s.steps.size() == 2);
    CHECK_EQ(s.steps[0].wait_state, std::string("title"));
    CHECK_EQ(s.steps[0].wait_focus,
             std::string("Root/VerticalBox_0/Button_NewGame/NavButton"));
    REQUIRE(s.steps[0].keys.size() == 2);
    CHECK_EQ(s.steps[0].keys[0], std::string("Down"));
    CHECK_EQ(s.steps[0].keys[1], std::string("Enter"));
    CHECK_EQ(s.steps[0].note, std::string("open settings"));
    CHECK_EQ(s.steps[0].min_ticks, 2);
    CHECK_EQ(s.steps[0].timeout_ticks, 123);
    CHECK_EQ(s.steps[0].hold_frames, 3);
    CHECK_EQ(s.steps[0].gap_frames, 0);
    CHECK_EQ(s.steps[1].wait_state, std::string("settings"));
    CHECK_EQ(s.steps[1].timeout_ticks, 4000);
    CHECK_EQ(s.steps[1].hold_frames, 2);
    CHECK_EQ(s.steps[1].gap_frames, 1);

    // Repo scenario file loads all three committed scenarios.
    std::vector<Scenario> repo_scenarios;
    error.clear();
    REQUIRE(dg::boot_harness::load_scenarios_from_repo(kRepoRoot, &repo_scenarios, &error));
    CHECK(error.empty());
    REQUIRE(repo_scenarios.size() == 3);
    CHECK(dg::boot_harness::find_scenario(repo_scenarios, "first_run") != nullptr);
    CHECK(dg::boot_harness::find_scenario(repo_scenarios, "replay_boot_flow") != nullptr);
    CHECK(dg::boot_harness::find_scenario(repo_scenarios, "returning_player") != nullptr);
    CHECK(dg::boot_harness::find_scenario(repo_scenarios, "missing") == nullptr);
    for (const Scenario& scenario : repo_scenarios) {
        CHECK(!scenario.description.empty());
        CHECK(!scenario.steps.empty());
    }

    const auto parse_fails = [&](const std::string& text, const std::string& label) {
        std::vector<Scenario> out;
        std::string parse_error;
        const bool ok = dg::boot_harness::parse_scenarios_json(text, &out, &parse_error);
        if (ok) dg_ctx.fail(__FILE__, __LINE__, "case should fail: " + label);
        if (parse_error.empty()) dg_ctx.fail(__FILE__, __LINE__, "empty error: " + label);
    };
    parse_fails("{not json", "malformed");
    parse_fails("[]", "root array");
    parse_fails(R"({"schema":"wrong/1","scenarios":[]})", "wrong schema");
    parse_fails(R"({"schema":"dgps4.boot_harness_scenarios/1"})", "missing scenarios");
    parse_fails(
        R"({"schema":"dgps4.boot_harness_scenarios/1","scenarios":[{"name":"x","description":"d"}]})",
        "missing steps");
    parse_fails(
        R"({"schema":"dgps4.boot_harness_scenarios/1","scenarios":[{"name":"x","description":"d","steps":[]}]})",
        "empty steps");
    parse_fails(
        R"({"schema":"dgps4.boot_harness_scenarios/1","scenarios":[{"name":"x","description":"d","steps":[{"wait":"nonsense"}]}]})",
        "unknown wait");
    parse_fails(
        R"({"schema":"dgps4.boot_harness_scenarios/1","scenarios":[{"name":"x","description":"d","steps":[{"wait":"title","keys":["NotAKey"]}]}]})",
        "unknown key");
    parse_fails(
        R"({"schema":"dgps4.boot_harness_scenarios/1","scenarios":[{"name":"x","description":"d","steps":[{"wait":"title","hold_frames":0}]}]})",
        "hold_frames zero");
    parse_fails(
        R"({"schema":"dgps4.boot_harness_scenarios/1","scenarios":[{"name":"x","description":"d","steps":[{"wait":"title","min_ticks":-1}]}]})",
        "negative min_ticks");
    parse_fails(
        R"({"schema":"dgps4.boot_harness_scenarios/1","scenarios":[{"name":"bad name!","description":"d","steps":[{"wait":"title"}]}]})",
        "invalid name");
    parse_fails(
        R"({"schema":"dgps4.boot_harness_scenarios/1","scenarios":[{"name":"x","description":"d","steps":[{"wait":"title"}]},{"name":"x","description":"d","steps":[{"wait":"title"}]}]})",
        "duplicate name");
    parse_fails(
        "{\"schema\":\"dgps4.boot_harness_scenarios/1\",\"scenarios\":[{\"name\":\"x\","
        "\"description\":\"d\",\"steps\":[{\"wait\":\"title\",\"note\":\"" +
            std::string(200, 'a') + "\"}]}]}",
        "note too long");
    parse_fails(
        R"({"schema":"dgps4.boot_harness_scenarios/1","scenarios":[{"name":"x","description":"d","steps":[{"wait":"title","keys":"Down"}]}]})",
        "keys not array");
    parse_fails(
        R"({"schema":"dgps4.boot_harness_scenarios/1","scenarios":[{"name":"x","description":"d","options":{"replay_boot_flow":"yes"},"steps":[{"wait":"title"}]}]})",
        "bad option type");
}

TEST_CASE("boot_harness.first_run_flow") {
    TempDir tmp;
    const BootHarnessOptions options = base_options(tmp, "first_run", "out");
    const BootHarnessResult result = dg::boot_harness::run_boot_harness(options);
    CHECK(result.ok);
    CHECK_EQ(result.error, std::string(""));
    if (!result.ok) return;
    CHECK_EQ(result.scenario, std::string("first_run"));
    CHECK_EQ(result.result, std::string("quit"));
    CHECK(result.error.empty());
    CHECK_EQ(result.final_state, std::string("title"));
    CHECK_EQ(result.final_screen, std::string("title"));
    // Deterministic 60 Hz timeline: Language Select (min-input 30 ticks) ->
    // Legal Notice (Enter at 30 ticks) -> Alliance Arts splash (4.0 s lead-in,
    // skipped after min_ticks 250) -> JP logo (Enter at 30 ticks) -> Title.
    CHECK_EQ(result.ticks, 411);
    CHECK_EQ(result.last_tick, 410);
    CHECK_EQ(result.save_mode, std::string("memory"));
    CHECK_EQ(result.active_language, std::string("ja"));
    CHECK_EQ(result.settings_final_language, std::string("ja"));
    CHECK(result.pause_final_action.empty());
    const std::vector<std::string> expected_sequence = {
        "boot_checks", "language_select", "boot_notice", "splash", "boot_logo",
        "title", "settings", "title"};
    CHECK(result.state_sequence == expected_sequence);
    CHECK(!result.title_continue_enabled);
    CHECK_EQ(result.title_actions, 2);
    CHECK_EQ(result.notice_language, std::string("ja"));
    CHECK(!result.notice_heading.empty());
    CHECK(!result.notice_body.empty());
    CHECK_EQ(result.logo_asset, std::string("T_PRERENDER_OP_JP"));
    CHECK_EQ(result.logo_variant, std::string("JP"));
    CHECK_EQ(result.logo_uri, std::string("Movie/Logo/T_PRERENDER_OP_JP.mp4"));
    CHECK_EQ(result.logo_finish_reason, std::string("input_skip"));
    CHECK_EQ(result.logo_play_tick, 311);
    CHECK_EQ(result.logo_finish_tick, 341);
    CHECK(!result.system_save_present);
    CHECK(result.settings_save_present);
    CHECK_EQ(result.settings_save_bytes, static_cast<std::uint64_t>(1142));
    CHECK_EQ(counter_value(result, "language_select_confirms"), 1);
    CHECK_EQ(counter_value(result, "notice_skips"), 1);
    CHECK_EQ(counter_value(result, "logo_skips"), 1);
    CHECK_EQ(counter_value(result, "save_writes"), 2);
    CHECK_EQ(counter_value(result, "ignored_inputs"), 0);
    CHECK_EQ(result.script_notes.size(), static_cast<std::size_t>(16));
    // Splash timing contract recorded in the trace: 240-tick (4.0 s) lead-in,
    // 930-tick (15.5 s) total, 11.5 s white card; skipped only after lead-in.
    CHECK(contains_text(result.trace_text, "\"name\":\"splash_started\""));
    CHECK(contains_text(result.trace_text, "\"lead_in_ticks\":240"));
    CHECK(contains_text(result.trace_text, "\"ticks\":930"));
    CHECK(contains_text(result.trace_text, "\"name\":\"splash_finished\""));
    CHECK(contains_text(result.trace_text, "\"skipped\":true"));
    CHECK(contains_text(result.trace_text, "\"ticks_in_state\":250"));
    CHECK(contains_text(result.trace_text, "\"auto_advance\":false"));
    CHECK(result.script_errors.empty());
    CHECK(result.warnings.empty());

    check_trace_envelope(dg_ctx, result);
    check_snapshots(dg_ctx, result,
                    {"01_language_select", "02_boot_notice", "03_boot_logo",
                     "04_title", "05_settings", "06_title"});
    check_written_outputs(dg_ctx, result, options.output_dir);
    check_golden(dg_ctx, result, kGoldenDir + "/first_run.txt");

    // Golden verification rejects a tampered copy.
    std::string tampered = read_text(kGoldenDir + "/first_run.txt");
    const std::size_t pos = tampered.find("result=quit");
    REQUIRE(pos != std::string::npos);
    tampered.replace(pos, std::string("result=quit").size(), "result=tampered");
    const std::string tampered_path = tmp.sub("tampered_golden.txt");
    REQUIRE(write_text(tampered_path, tampered));
    const GoldenVerifyResult bad = verify_harness_golden(result, tampered_path);
    CHECK(!bad.ok);
    CHECK(!bad.mismatches.empty());
    CHECK(!bad.error.empty() || !bad.mismatches.empty());

    // Deterministic across repeated runs in a fresh output directory.
    TempDir tmp2;
    const BootHarnessResult repeat =
        dg::boot_harness::run_boot_harness(base_options(tmp2, "first_run", "out"));
    REQUIRE(repeat.ok);
    CHECK_EQ(repeat.trace_sha256, result.trace_sha256);
    CHECK_EQ(repeat.trace_text, result.trace_text);
    CHECK_EQ(repeat.golden_text, result.golden_text);
    CHECK_EQ(repeat.settings_save_sha256, result.settings_save_sha256);
    CHECK_EQ(repeat.snapshots.size(), result.snapshots.size());
    for (std::size_t i = 0; i < repeat.snapshots.size() && i < result.snapshots.size(); ++i) {
        CHECK_EQ(repeat.snapshots[i].id, result.snapshots[i].id);
        CHECK_EQ(repeat.snapshots[i].sha256, result.snapshots[i].sha256);
    }
}

TEST_CASE("boot_harness.replay_boot_flow") {
    TempDir tmp;
    const BootHarnessOptions options = base_options(tmp, "replay_boot_flow", "out");
    const BootHarnessResult result = dg::boot_harness::run_boot_harness(options);
    CHECK(result.ok);
    CHECK_EQ(result.error, std::string(""));
    if (!result.ok) return;
    CHECK_EQ(result.result, std::string("quit"));
    CHECK_EQ(result.final_state, std::string("title"));
    // 41 ticks to Enter on the Legal Notice; 930 ticks splash (240 lead-in +
    // 690 white card at 60 Hz); 2433 ticks logo container (40.541667 s).
    CHECK_EQ(result.ticks, 3471);
    CHECK_EQ(result.last_tick, 3470);
    CHECK_EQ(result.save_mode, std::string("memory"));
    CHECK_EQ(result.active_language, std::string("en"));
    CHECK_EQ(result.settings_final_language, std::string("en"));
    CHECK_EQ(result.pause_final_action, std::string("return_to_title"));
    const std::vector<std::string> expected_sequence = {
        "boot_checks", "boot_notice", "splash", "boot_logo", "title", "gameplay", "pause",
        "settings", "pause", "gameplay", "pause", "title"};
    CHECK(result.state_sequence == expected_sequence);
    CHECK(result.title_continue_enabled);
    CHECK_EQ(result.title_actions, 2);
    CHECK_EQ(result.notice_language, std::string("en"));
    CHECK_EQ(result.notice_heading, std::string("A Request from Hell's Bar"));
    CHECK(contains_text(result.notice_body, "This game contains depictions of alcohol"));
    CHECK_EQ(result.logo_asset, std::string("T_PRERENDER_OP_EN"));
    CHECK_EQ(result.logo_variant, std::string("EN"));
    CHECK_EQ(result.logo_finish_reason, std::string("media_end"));
    CHECK_EQ(result.logo_play_tick, 971);
    CHECK_EQ(result.logo_finish_tick, 3404);
    CHECK_EQ(counter_value(result, "notice_skips"), 1);
    CHECK_EQ(counter_value(result, "logo_skips"), 0);
    CHECK_EQ(counter_value(result, "pause_opens"), 2);
    CHECK_EQ(counter_value(result, "settings_opens"), 1);
    CHECK_EQ(counter_value(result, "trick_list_requests"), 1);
    CHECK_EQ(counter_value(result, "save_writes"), 1);
    CHECK_EQ(counter_value(result, "ignored_inputs"), 0);
    CHECK_EQ(result.script_notes.size(), static_cast<std::size_t>(25));
    // Splash is auto-advanced only after the full 15.5 s (930 ticks); the EN
    // logo container runs 40.541667 s (2433 ticks) to media_end.
    CHECK(contains_text(result.trace_text, "\"lead_in_ticks\":240"));
    CHECK(contains_text(result.trace_text, "\"ticks\":930"));
    CHECK(contains_text(result.trace_text, "\"skipped\":false"));
    CHECK(contains_text(result.trace_text, "\"ticks_in_state\":930"));
    CHECK(contains_text(result.trace_text, "\"duration_ticks\":2433"));
    CHECK(contains_text(result.trace_text, "\"reason\":\"media_end\""));
    CHECK(result.script_errors.empty());
    CHECK(result.warnings.empty());

    check_trace_envelope(dg_ctx, result);
    check_snapshots(dg_ctx, result,
                    {"01_boot_notice", "02_boot_logo", "03_title", "04_pause",
                     "05_settings", "06_pause", "07_pause", "08_title"});
    check_written_outputs(dg_ctx, result, options.output_dir);
    check_golden(dg_ctx, result, kGoldenDir + "/replay_boot_flow.txt");
    CHECK(contains_text(result.trace_text, "\"name\":\"trick_list_requested\""));
    CHECK(contains_text(result.trace_text, "\"name\":\"pause_resumed_from_settings\""));
    CHECK(contains_text(result.trace_text, "\"reason\":\"media_end\""));
}

TEST_CASE("boot_harness.returning_player_persistence") {
    TempDir tmp;
    const BootHarnessOptions options = base_options(tmp, "returning_player", "out");
    const BootHarnessResult result = dg::boot_harness::run_boot_harness(options);
    CHECK(result.ok);
    CHECK_EQ(result.error, std::string(""));
    if (!result.ok) return;
    CHECK_EQ(result.result, std::string("quit"));
    CHECK_EQ(result.final_state, std::string("title"));
    CHECK_EQ(result.ticks, 99);
    CHECK_EQ(result.last_tick, 98);
    CHECK_EQ(result.save_mode, std::string("persistence"));
    CHECK_EQ(result.active_language, std::string("ja"));
    CHECK_EQ(result.settings_final_language, std::string("ja"));
    const std::vector<std::string> expected_sequence = {
        "boot_checks", "title", "settings", "title"};
    CHECK(result.state_sequence == expected_sequence);
    CHECK(result.title_continue_enabled);
    CHECK_EQ(result.title_actions, 2);
    CHECK(result.notice_heading.empty());
    CHECK(result.notice_body.empty());
    CHECK(result.logo_asset.empty());
    CHECK(result.system_save_present);
    CHECK_EQ(result.system_save_bytes, static_cast<std::uint64_t>(172));
    CHECK(result.settings_save_present);
    CHECK_EQ(result.settings_save_bytes, static_cast<std::uint64_t>(1144));
    CHECK_EQ(counter_value(result, "settings_language_changes"), 1);
    CHECK_EQ(counter_value(result, "settings_applies"), 1);
    CHECK_EQ(counter_value(result, "save_writes"), 0);
    CHECK_EQ(counter_value(result, "ignored_inputs"), 0);
    CHECK_EQ(result.script_notes.size(), static_cast<std::size_t>(11));
    CHECK(result.script_errors.empty());
    CHECK(result.warnings.empty());

    check_trace_envelope(dg_ctx, result);
    check_snapshots(dg_ctx, result, {"01_title", "02_settings", "03_title"});
    check_written_outputs(dg_ctx, result, options.output_dir);
    check_golden(dg_ctx, result, kGoldenDir + "/returning_player.txt");
    CHECK(file_exists(options.output_dir + "/save/save/system.sav"));
    CHECK(file_exists(options.output_dir + "/save/config/settings.sav"));
    CHECK(contains_text(result.trace_text, "\"name\":\"settings_applied\""));
    CHECK(contains_text(result.trace_text, "\"slot\":\"settings\""));
}

TEST_CASE("boot_harness.seed_options_and_language_variants") {
    // zh-Hans saved language selects the SC logo variant.
    {
        TempDir tmp;
        Scenario scenario;
        scenario.name = "sc_logo";
        scenario.description = "zh-Hans replay selects SC logo";
        scenario.seed.has_played_boot_flow = true;
        scenario.seed.has_saved_language = true;
        scenario.seed.language_code = "zh-Hans";
        scenario.options.replay_boot_flow = true;
        ScriptStep notice = make_step("boot_notice", {"Enter"});
        notice.min_ticks = 30;
        ScriptStep logo = make_step("boot_logo", {"Enter"});
        logo.min_ticks = 30;
        scenario.steps = {notice, logo, make_step("title", {"Up", "Enter"})};
        BootHarnessOptions options = base_options(tmp, scenario.name, "out");
        options.scenarios = {scenario};
        const BootHarnessResult result = dg::boot_harness::run_boot_harness(options);
        CHECK(result.ok);
    CHECK_EQ(result.error, std::string(""));
    if (!result.ok) return;
        CHECK_EQ(result.result, std::string("quit"));
        CHECK_EQ(result.active_language, std::string("zh-Hans"));
        CHECK_EQ(result.logo_variant, std::string("SC"));
        CHECK_EQ(result.logo_asset, std::string("T_PRERENDER_OP_SC"));
        CHECK_EQ(result.logo_finish_reason, std::string("input_skip"));
        CHECK(result.state_sequence ==
              std::vector<std::string>({"boot_checks", "boot_notice", "splash",
                                        "boot_logo", "title"}));
        CHECK(!result.title_continue_enabled);
        check_trace_envelope(dg_ctx, result);
    }

    // system_language + no_language_select guard (BCS_UserSettingsSubsystem
    // NoLanguageSelect) skips WB_LanguageSelect on a fresh profile.
    {
        TempDir tmp;
        Scenario scenario;
        scenario.name = "system_language_es";
        scenario.description = "fresh profile with system language es and no language select";
        scenario.options.no_language_select = true;
        scenario.options.system_language = "es-ES";
        ScriptStep notice = make_step("boot_notice", {"Enter"});
        notice.min_ticks = 30;
        ScriptStep logo = make_step("boot_logo", {"Enter"});
        logo.min_ticks = 30;
        scenario.steps = {notice, logo, make_step("title", {"Up", "Enter"})};
        BootHarnessOptions options = base_options(tmp, scenario.name, "out");
        options.scenarios = {scenario};
        const BootHarnessResult result = dg::boot_harness::run_boot_harness(options);
        CHECK(result.ok);
    CHECK_EQ(result.error, std::string(""));
    if (!result.ok) return;
        CHECK_EQ(result.result, std::string("quit"));
        CHECK_EQ(result.active_language, std::string("es-ES"));
        CHECK_EQ(result.notice_language, std::string("es"));
        CHECK_EQ(result.logo_variant, std::string("EN"));
        CHECK(result.state_sequence ==
              std::vector<std::string>({"boot_checks", "boot_notice", "splash",
                                        "boot_logo", "title"}));
        CHECK_EQ(std::count(result.state_sequence.begin(), result.state_sequence.end(),
                            std::string("language_select")),
                 0);
        CHECK(contains_text(result.trace_text, "\"new_game_label\":\"Nueva partida\""));
        CHECK(contains_text(result.trace_text, "\"needs_language_select\":false"));
        check_trace_envelope(dg_ctx, result);
    }

    // CLI/host overrides win over scenario options.
    {
        TempDir tmp;
        BootHarnessOptions options = base_options(tmp, "returning_player", "out");
        options.replay_boot_flow = true;
        options.system_language = "ja";
        options.use_persistence_boot_save = true;
        // The scenario script expects title directly, so a forced replay is
        // expected to time out; just verify the override plumbed into the
        // boot decision and the timeout envelope.
        options.max_ticks = 60;
        const BootHarnessResult result = dg::boot_harness::run_boot_harness(options);
        CHECK(!result.ok);
        CHECK_EQ(result.result, std::string("timeout"));
        CHECK(contains_text(result.trace_text, "\"should_play_boot_flow\":true"));
        CHECK(result.state_sequence.size() >= 2);
        CHECK_EQ(result.state_sequence[0], std::string("boot_checks"));
        check_trace_envelope(dg_ctx, result);
    }
}

TEST_CASE("boot_harness.fault_injection_error_and_retry") {
    // Missing required asset -> error; Confirm retries back to boot_checks,
    // Cancel (Backspace) quits the error screen.
    {
        TempDir tmp;
        Scenario scenario;
        scenario.name = "error_retry_quit";
        scenario.description = "error retry then quit";
        scenario.steps = {make_step("error", {"Enter"}), make_step("error", {"Backspace"})};
        BootHarnessOptions options = base_options(tmp, scenario.name, "out");
        options.scenarios = {scenario};
        options.missing_asset = "WB_Title";
        const BootHarnessResult result = dg::boot_harness::run_boot_harness(options);
        CHECK(result.ok);
        CHECK_EQ(result.result, std::string("quit"));
        CHECK_EQ(result.final_state, std::string("error"));
        CHECK_EQ(result.final_screen, std::string("error"));
        CHECK(result.state_sequence ==
              std::vector<std::string>({"boot_checks", "error", "boot_checks", "error"}));
        CHECK_EQ(counter_value(result, "error_retries"), 1);
        CHECK_EQ(count_occurrences(result.trace_text, "\"name\":\"asset_preflight_failed\""), 2);
        CHECK_EQ(count_occurrences(result.trace_text, "\"name\":\"error_entered\""), 2);
        CHECK_EQ(count_occurrences(result.trace_text, "\"name\":\"error_retry\""), 1);
        CHECK(contains_text(result.trace_text, "\"code\":\"asset_missing\""));
        CHECK(contains_text(result.trace_text, "required asset missing: WB_Title"));
        CHECK(result.snapshots.empty());
        check_trace_envelope(dg_ctx, result);
    }

    // Forced asset load failure with explicit retry then quit.
    {
        TempDir tmp;
        Scenario scenario;
        scenario.name = "load_failure";
        scenario.description = "forced load failure";
        scenario.steps = {make_step("error", {"Enter"}), make_step("error", {"Backspace"})};
        BootHarnessOptions options = base_options(tmp, scenario.name, "out");
        options.scenarios = {scenario};
        options.failing_asset = "WB_Setting";
        const BootHarnessResult result = dg::boot_harness::run_boot_harness(options);
        CHECK(result.ok);
        CHECK_EQ(result.result, std::string("quit"));
        CHECK_EQ(result.final_state, std::string("error"));
        CHECK(result.state_sequence ==
              std::vector<std::string>({"boot_checks", "error", "boot_checks", "error"}));
        CHECK_EQ(counter_value(result, "error_retries"), 1);
        CHECK_EQ(count_occurrences(result.trace_text, "\"name\":\"asset_load_failed\""), 2);
        CHECK(contains_text(result.trace_text, "\"code\":\"asset_load_failed\""));
        CHECK(contains_text(result.trace_text, "WB_Setting"));
        CHECK(contains_text(result.trace_text, "injected load failure for WB_Setting"));
        check_trace_envelope(dg_ctx, result);
    }

    // Save write failure during language-select confirm: stays on the error
    // screen, saves failure record, and does not count the confirm.
    {
        TempDir tmp;
        std::vector<Scenario> repo_scenarios;
        std::string error;
        REQUIRE(dg::boot_harness::load_scenarios_from_repo(kRepoRoot, &repo_scenarios, &error));
        const Scenario* first = dg::boot_harness::find_scenario(repo_scenarios, "first_run");
        REQUIRE(first != nullptr);
        Scenario scenario = *first;
        scenario.name = "fail_save_language";
        scenario.description = "language save failure";
        REQUIRE(scenario.steps.size() >= 2);
        scenario.steps.resize(2);
        scenario.steps.push_back(make_step("error", {"Backspace"}));
        BootHarnessOptions options = base_options(tmp, scenario.name, "out");
        options.scenarios = {scenario};
        options.fail_save = true;
        const BootHarnessResult result = dg::boot_harness::run_boot_harness(options);
        CHECK(result.ok);
        CHECK_EQ(result.result, std::string("quit"));
        CHECK_EQ(result.final_state, std::string("error"));
        const std::vector<std::string> expected_sequence = {
            "boot_checks", "language_select", "error"};
        CHECK(result.state_sequence == expected_sequence);
        CHECK_EQ(counter_value(result, "language_select_confirms"), 0);
        CHECK_EQ(counter_value(result, "save_writes"), 0);
        CHECK_EQ(count_occurrences(result.trace_text, "\"type\":\"save\""), 2);
        CHECK(contains_text(result.trace_text, "\"result\":\"error\""));
        CHECK(contains_text(result.trace_text, "\"code\":\"save_write_failed\""));
        CHECK(contains_text(result.trace_text, "injected save write failure"));
        CHECK(contains_text(result.trace_text, "\"name\":\"error_quit\""));
        check_trace_envelope(dg_ctx, result);
    }

    // Script wait timeout is reported deterministically and is not ok.
    {
        TempDir tmp;
        Scenario scenario;
        scenario.name = "wait_timeout";
        scenario.description = "wait for title on a fresh profile times out";
        ScriptStep wait = make_step("title", {});
        wait.timeout_ticks = 100;
        scenario.steps = {wait};
        BootHarnessOptions options = base_options(tmp, scenario.name, "out");
        options.scenarios = {scenario};
        options.max_ticks = 1000;
        const BootHarnessResult result = dg::boot_harness::run_boot_harness(options);
        CHECK(!result.ok);
        CHECK_EQ(result.result, std::string("timeout"));
        CHECK_EQ(result.final_state, std::string("language_select"));
        CHECK(contains_text(result.error, "timed out after"));
        CHECK(contains_text(result.error, "title"));
        CHECK_EQ(result.script_errors.size(), static_cast<std::size_t>(1));
        CHECK(contains_text(result.trace_text, "\"name\":\"script_timeout\""));
        CHECK(contains_text(result.trace_text, "\"result\":\"timeout\""));
        check_trace_envelope(dg_ctx, result);
    }

    // max_ticks budget exhaustion and pre-run validation failures.
    {
        TempDir tmp;
        BootHarnessOptions options = base_options(tmp, "replay_boot_flow", "out");
        options.max_ticks = 80;
        const BootHarnessResult result = dg::boot_harness::run_boot_harness(options);
        CHECK(!result.ok);
        CHECK_EQ(result.result, std::string("timeout"));
        CHECK_EQ(result.ticks, 80);
        CHECK_EQ(result.last_tick, 79);
        CHECK(contains_text(result.error, "max_ticks"));
        check_trace_envelope(dg_ctx, result);
    }
    {
        TempDir tmp;
        BootHarnessOptions options = base_options(tmp, "first_run", "out");
        options.max_ticks = 0;
        const BootHarnessResult result = dg::boot_harness::run_boot_harness(options);
        CHECK(!result.ok);
        CHECK_EQ(result.result, std::string("error"));
        CHECK(contains_text(result.error, "max_ticks"));
        CHECK(result.trace_text.empty());
    }
    {
        TempDir tmp;
        BootHarnessOptions options = base_options(tmp, "no_such_scenario", "out");
        const BootHarnessResult result = dg::boot_harness::run_boot_harness(options);
        CHECK(!result.ok);
        CHECK_EQ(result.result, std::string("error"));
        CHECK(contains_text(result.error, "unknown scenario"));
    }
    {
        TempDir tmp;
        BootHarnessOptions options = base_options(tmp, "first_run", "out");
        options.repo_root = tmp.sub("not_a_repo");
        const BootHarnessResult result = dg::boot_harness::run_boot_harness(options);
        CHECK(!result.ok);
        CHECK(contains_text(result.error, "boot_config.json"));
    }
    {
        TempDir tmp;
        Scenario scenario;
        scenario.name = "invalid_seed";
        scenario.description = "bad seed language";
        scenario.seed.language_code = "xx-NOPE";
        scenario.seed.has_saved_language = true;
        scenario.steps = {make_step("title", {})};
        BootHarnessOptions options = base_options(tmp, scenario.name, "out");
        options.scenarios = {scenario};
        const BootHarnessResult result = dg::boot_harness::run_boot_harness(options);
        CHECK(!result.ok);
        CHECK(contains_text(result.error, "unsupported"));
    }
}

TEST_CASE("boot_harness.phase_name_roundtrip") {
    const char* names[] = {"boot_checks", "language_select", "splash", "boot_notice",
                           "boot_logo", "title", "gameplay", "settings", "pause", "error"};
    for (const char* name : names) {
        const dg::boot_harness::Phase phase = dg::boot_harness::phase_from_name(name);
        CHECK(phase != dg::boot_harness::Phase::None);
        CHECK_EQ(std::string(dg::boot_harness::phase_name(phase)), std::string(name));
    }
    CHECK(dg::boot_harness::phase_from_name("nope") == dg::boot_harness::Phase::None);
    CHECK_EQ(std::string(dg::boot_harness::phase_name(dg::boot_harness::Phase::None)),
             std::string("none"));
    CHECK_EQ(dg::boot_harness::kTickRate, 60);
}
