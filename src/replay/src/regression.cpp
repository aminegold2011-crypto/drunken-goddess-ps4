#include "dg/replay/regression.hpp"

#include <cmath>
#include <cstdint>
#include <exception>
#include <fstream>
#include <memory>
#include <sstream>
#include <string>
#include <string_view>
#include <utility>
#include <vector>

#include "core/game_loop.h"
#include "core/state_machine.h"
#include "dg/replay/harness.hpp"
#include "dg/replay/player.hpp"
#include "dg/replay/replay_codec.hpp"
#include "dg/replay/sha256.hpp"
#include "gameplay/boot_sequence.h"
#include "text/json_lite.h"

#ifdef DG_REPLAY_HAVE_AVSYNC
#include "avsync/platform_timer.h"
#include "avsync/presentation_scheduler.h"
using dg::avsync::ClockSnapshot;
using dg::avsync::ClockStats;
using dg::avsync::ManualPlatformTimer;
using dg::avsync::PresentationScheduler;
using dg::avsync::SchedulerConfig;
using dg::avsync::SchedulerStats;
#endif

namespace dg::replay {

bool ReplayGoldenMetrics::operator==(const ReplayGoldenMetrics& other) const noexcept {
    return frames == other.frames && events == other.events && ticks == other.ticks &&
           events_dispatched == other.events_dispatched &&
           transitions == other.transitions && renders == other.renders &&
           quit == other.quit && stack_empty == other.stack_empty;
}

bool AvsyncGoldenMetrics::operator==(const AvsyncGoldenMetrics& other) const noexcept {
    return ticks == other.ticks && running_ticks == other.running_ticks &&
           paused_ticks == other.paused_ticks && stalled_ticks == other.stalled_ticks &&
           underrun_ticks == other.underrun_ticks && clock_updates == other.clock_updates &&
           audio_driven_updates == other.audio_driven_updates &&
           platform_fallback_updates == other.platform_fallback_updates &&
           stall_fallbacks == other.stall_fallbacks && hard_resyncs == other.hard_resyncs &&
           rendered_frames == other.rendered_frames && sim_ticks_run == other.sim_ticks_run &&
           sim_ticks_dropped == other.sim_ticks_dropped;
}

const char* golden_kind_name(GoldenKind kind) noexcept {
    switch (kind) {
    case GoldenKind::Replay:
        return "replay";
    case GoldenKind::Avsync:
        return "avsync";
    }
    return "unknown";
}

bool parse_golden_kind(const std::string& text_value, GoldenKind* kind) noexcept {
    if (kind == nullptr) {
        return false;
    }
    if (text_value == "replay") {
        *kind = GoldenKind::Replay;
        return true;
    }
    if (text_value == "avsync") {
        *kind = GoldenKind::Avsync;
        return true;
    }
    return false;
}

namespace {

constexpr std::uint64_t kMaxExactJsonInteger = 9007199254740992ULL; // 2^53

bool is_lower_hex64(const std::string& value) {
    if (value.size() != 64) {
        return false;
    }
    for (char ch : value) {
        if (!((ch >= '0' && ch <= '9') || (ch >= 'a' && ch <= 'f'))) {
            return false;
        }
    }
    return true;
}

bool is_valid_id(const std::string& value) {
    if (value.empty() || value.size() > 128) {
        return false;
    }
    for (char ch : value) {
        const bool ok = (ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z') ||
                        (ch >= '0' && ch <= '9') || ch == '_' || ch == '-' || ch == '.';
        if (!ok) {
            return false;
        }
    }
    return true;
}

bool is_valid_relative_json_path(const std::string& value) {
    if (value.empty() || value.size() > 256) {
        return false;
    }
    if (value.front() == '/' || value.find('\\') != std::string::npos ||
        value.find(':') != std::string::npos || value.find("//") != std::string::npos) {
        return false;
    }
    if (value.size() < 5 || value.compare(value.size() - 5, 5, ".json") != 0) {
        return false;
    }
    std::size_t start = 0;
    while (start <= value.size()) {
        const std::size_t slash = value.find('/', start);
        const std::size_t end = slash == std::string::npos ? value.size() : slash;
        const std::string segment = value.substr(start, end - start);
        if (segment.empty() || segment == "." || segment == "..") {
            return false;
        }
        for (char ch : segment) {
            const bool ok = (ch >= 'a' && ch <= 'z') || (ch >= 'A' && ch <= 'Z') ||
                            (ch >= '0' && ch <= '9') || ch == '_' || ch == '-' || ch == '.';
            if (!ok) {
                return false;
            }
        }
        if (slash == std::string::npos) {
            break;
        }
        start = slash + 1;
    }
    return true;
}

bool read_file_text(const std::string& path, std::string& out, std::string& error) {
    std::ifstream in(path, std::ios::binary);
    if (!in) {
        error = "cannot open file: " + path;
        return false;
    }
    std::ostringstream buffer;
    buffer << in.rdbuf();
    if (in.bad()) {
        error = "failed while reading file: " + path;
        return false;
    }
    out = buffer.str();
    return true;
}

bool write_file_text(const std::string& path, std::string_view text_value, std::string& error) {
    std::ofstream out(path, std::ios::binary | std::ios::trunc);
    if (!out) {
        error = "cannot open file for writing: " + path;
        return false;
    }
    out.write(text_value.data(), static_cast<std::streamsize>(text_value.size()));
    if (!out) {
        error = "failed while writing file: " + path;
        return false;
    }
    return true;
}

bool validate_object_keys(const text::JsonValue& object,
                          const std::vector<std::string_view>& allowed,
                          const std::string& context, std::string& error) {
    for (const auto& item : object.object_items) {
        bool known = false;
        for (const std::string_view key : allowed) {
            if (std::string_view(item.first) == key) {
                known = true;
                break;
            }
        }
        if (!known) {
            error = context + ": unknown key '" + item.first + "'";
            return false;
        }
    }
    return true;
}

bool read_string_field(const text::JsonValue& object, const char* key,
                       const std::string& context, std::string& out, std::string& error) {
    const text::JsonValue* value = object.find(key);
    if (value == nullptr) {
        error = context + ": missing required string field '" + key + "'";
        return false;
    }
    if (!value->is_string()) {
        error = context + ": field '" + key + "' must be a string";
        return false;
    }
    out = value->string_value;
    return true;
}

bool read_optional_string_field(const text::JsonValue& object, const char* key,
                                const std::string& context, bool& present, std::string& out,
                                std::string& error) {
    const text::JsonValue* value = object.find(key);
    if (value == nullptr) {
        present = false;
        out.clear();
        return true;
    }
    if (!value->is_string()) {
        error = context + ": field '" + key + "' must be a string";
        return false;
    }
    present = true;
    out = value->string_value;
    return true;
}

bool json_u64(const text::JsonValue& value, const std::string& context, std::uint64_t& out,
              std::string& error) {
    if (!value.is_number()) {
        error = context + ": expected a non-negative integer";
        return false;
    }
    const double number = value.number_value;
    if (!std::isfinite(number) || number < 0.0 ||
        number > static_cast<double>(kMaxExactJsonInteger) || std::floor(number) != number) {
        error = context + ": expected a non-negative integer";
        return false;
    }
    out = static_cast<std::uint64_t>(number);
    return true;
}

bool parse_replay_metrics(const text::JsonValue& object, const std::string& context,
                          ReplayGoldenMetrics& metrics, std::string& error) {
    if (!object.is_object()) {
        error = context + ": expected an object";
        return false;
    }
    if (!validate_object_keys(object,
                              {"frames", "events", "ticks", "events_dispatched", "transitions",
                               "renders", "quit", "stack_empty"},
                              context, error)) {
        return false;
    }
    auto read_metric = [&](const char* key, std::uint64_t& field) -> bool {
        const text::JsonValue* value = object.find(key);
        if (value == nullptr) {
            error = context + ": missing required metric '" + key + "'";
            return false;
        }
        return json_u64(*value, context + "." + key, field, error);
    };
    return read_metric("frames", metrics.frames) && read_metric("events", metrics.events) &&
           read_metric("ticks", metrics.ticks) &&
           read_metric("events_dispatched", metrics.events_dispatched) &&
           read_metric("transitions", metrics.transitions) &&
           read_metric("renders", metrics.renders) && read_metric("quit", metrics.quit) &&
           read_metric("stack_empty", metrics.stack_empty);
}

bool parse_avsync_metrics(const text::JsonValue& object, const std::string& context,
                          AvsyncGoldenMetrics& metrics, std::string& error) {
    if (!object.is_object()) {
        error = context + ": expected an object";
        return false;
    }
    if (!validate_object_keys(object,
                              {"ticks", "running_ticks", "paused_ticks", "stalled_ticks",
                               "underrun_ticks", "clock_updates", "audio_driven_updates",
                               "platform_fallback_updates", "stall_fallbacks", "hard_resyncs",
                               "rendered_frames", "sim_ticks_run", "sim_ticks_dropped"},
                              context, error)) {
        return false;
    }
    auto read_metric = [&](const char* key, std::uint64_t& field) -> bool {
        const text::JsonValue* value = object.find(key);
        if (value == nullptr) {
            error = context + ": missing required metric '" + key + "'";
            return false;
        }
        return json_u64(*value, context + "." + key, field, error);
    };
    return read_metric("ticks", metrics.ticks) &&
           read_metric("running_ticks", metrics.running_ticks) &&
           read_metric("paused_ticks", metrics.paused_ticks) &&
           read_metric("stalled_ticks", metrics.stalled_ticks) &&
           read_metric("underrun_ticks", metrics.underrun_ticks) &&
           read_metric("clock_updates", metrics.clock_updates) &&
           read_metric("audio_driven_updates", metrics.audio_driven_updates) &&
           read_metric("platform_fallback_updates", metrics.platform_fallback_updates) &&
           read_metric("stall_fallbacks", metrics.stall_fallbacks) &&
           read_metric("hard_resyncs", metrics.hard_resyncs) &&
           read_metric("rendered_frames", metrics.rendered_frames) &&
           read_metric("sim_ticks_run", metrics.sim_ticks_run) &&
           read_metric("sim_ticks_dropped", metrics.sim_ticks_dropped);
}

void append_metric_mismatch(std::string& out, const char* name, std::uint64_t expected,
                            std::uint64_t actual) {
    if (expected == actual) {
        return;
    }
    if (!out.empty()) {
        out += ", ";
    }
    out += std::string(name) + " expected=" + std::to_string(expected) +
           " actual=" + std::to_string(actual);
}

std::string replay_metrics_difference(const ReplayGoldenMetrics& expected,
                                      const ReplayGoldenMetrics& actual) {
    std::string out;
    append_metric_mismatch(out, "frames", expected.frames, actual.frames);
    append_metric_mismatch(out, "events", expected.events, actual.events);
    append_metric_mismatch(out, "ticks", expected.ticks, actual.ticks);
    append_metric_mismatch(out, "events_dispatched", expected.events_dispatched,
                           actual.events_dispatched);
    append_metric_mismatch(out, "transitions", expected.transitions, actual.transitions);
    append_metric_mismatch(out, "renders", expected.renders, actual.renders);
    append_metric_mismatch(out, "quit", expected.quit, actual.quit);
    append_metric_mismatch(out, "stack_empty", expected.stack_empty, actual.stack_empty);
    return out;
}

std::string avsync_metrics_difference(const AvsyncGoldenMetrics& expected,
                                      const AvsyncGoldenMetrics& actual) {
    std::string out;
    append_metric_mismatch(out, "ticks", expected.ticks, actual.ticks);
    append_metric_mismatch(out, "running_ticks", expected.running_ticks, actual.running_ticks);
    append_metric_mismatch(out, "paused_ticks", expected.paused_ticks, actual.paused_ticks);
    append_metric_mismatch(out, "stalled_ticks", expected.stalled_ticks, actual.stalled_ticks);
    append_metric_mismatch(out, "underrun_ticks", expected.underrun_ticks, actual.underrun_ticks);
    append_metric_mismatch(out, "clock_updates", expected.clock_updates, actual.clock_updates);
    append_metric_mismatch(out, "audio_driven_updates", expected.audio_driven_updates,
                           actual.audio_driven_updates);
    append_metric_mismatch(out, "platform_fallback_updates", expected.platform_fallback_updates,
                           actual.platform_fallback_updates);
    append_metric_mismatch(out, "stall_fallbacks", expected.stall_fallbacks,
                           actual.stall_fallbacks);
    append_metric_mismatch(out, "hard_resyncs", expected.hard_resyncs, actual.hard_resyncs);
    append_metric_mismatch(out, "rendered_frames", expected.rendered_frames,
                           actual.rendered_frames);
    append_metric_mismatch(out, "sim_ticks_run", expected.sim_ticks_run, actual.sim_ticks_run);
    append_metric_mismatch(out, "sim_ticks_dropped", expected.sim_ticks_dropped,
                           actual.sim_ticks_dropped);
    return out;
}

void append_metrics_object(std::string& out, const ReplayGoldenMetrics& metrics) {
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
    for (std::size_t i = 0; i < sizeof(fields) / sizeof(fields[0]); ++i) {
        out += "        \"";
        out += fields[i].first;
        out += "\": ";
        out += std::to_string(fields[i].second);
        if (i + 1 < sizeof(fields) / sizeof(fields[0])) {
            out += ',';
        }
        out += '\n';
    }
}

void append_metrics_object(std::string& out, const AvsyncGoldenMetrics& metrics) {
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
    for (std::size_t i = 0; i < sizeof(fields) / sizeof(fields[0]); ++i) {
        out += "        \"";
        out += fields[i].first;
        out += "\": ";
        out += std::to_string(fields[i].second);
        if (i + 1 < sizeof(fields) / sizeof(fields[0])) {
            out += ',';
        }
        out += '\n';
    }
}

std::string join_relative_path(const std::string& base, const std::string& relative) {
    if (base.empty()) {
        return relative;
    }
    const char last = base.back();
    if (last == '/' || last == '\\') {
        return base + relative;
    }
    return base + "/" + relative;
}

std::string parent_directory(const std::string& path) {
    const std::size_t sep = path.find_last_of("/\\");
    if (sep == std::string::npos) {
        return ".";
    }
    if (sep == 0) {
        return path.substr(0, 1);
    }
    return path.substr(0, sep);
}

bool path_for_entry(const GoldenManifest& manifest, const GoldenEntry& entry,
                    std::string& out, std::string& error) {
    if (manifest.base_dir.empty()) {
        error = "manifest has no base directory (load it with load_golden_manifest)";
        return false;
    }
    out = join_relative_path(manifest.base_dir, entry.input);
    return true;
}

GoldenEntryResult verify_replay_entry(const GoldenManifest& manifest, const GoldenEntry& entry,
                                      bool capture_output) {
    GoldenEntryResult result;
    result.id = entry.id;
    result.kind = entry.kind;
    result.scenario = entry.scenario;
    result.expected_hash = entry.expected_hash;

    std::string input_path;
    std::string path_error;
    if (!path_for_entry(manifest, entry, input_path, path_error)) {
        result.failures.push_back(path_error);
        return result;
    }

    std::string text_value;
    std::string read_error;
    if (!read_file_text(input_path, text_value, read_error)) {
        result.failures.push_back(read_error);
        return result;
    }
    result.json_bytes = static_cast<std::uint64_t>(text_value.size());

    ReplayLoadResult loaded = decode_replay_json(text_value);
    if (!loaded.ok) {
        result.failures.push_back("malformed replay JSON: " + loaded.error);
        return result;
    }
    const ReplayData& data = loaded.data;
    if (data.header.scenario != entry.scenario) {
        result.failures.push_back("header scenario '" + data.header.scenario +
                                  "' does not match manifest scenario '" + entry.scenario + "'");
    }
    if (data.header.expected_trace_hash != entry.expected_hash) {
        result.failures.push_back("header expected_trace_hash '" +
                                  data.header.expected_trace_hash +
                                  "' does not match manifest expected_hash '" +
                                  entry.expected_hash + "'");
    }

    if (!entry.regenerate.empty()) {
        if (entry.regenerate != kBootFlowScenario) {
            result.live_record_ok = false;
            result.failures.push_back("unsupported regenerate mode '" + entry.regenerate + "'");
        } else {
            BootFlowRecordResult live = record_boot_flow_scenario(entry.scenario);
            if (!live.ok) {
                result.live_record_ok = false;
                result.failures.push_back("live boot flow recording failed: " + live.error);
            } else {
                const std::string live_json = encode_replay_json(live.data);
                if (live_json != text_value) {
                    result.live_record_ok = false;
                    result.failures.push_back(
                        "committed replay JSON is not byte-identical to live "
                        "record_boot_flow_scenario output");
                }
                if (live.live_trace_hash != entry.expected_hash) {
                    result.live_record_ok = false;
                    result.failures.push_back("live trace hash mismatch: expected " +
                                              entry.expected_hash + ", got " +
                                              live.live_trace_hash);
                }
            }
        }
    }

    ReplayRunResult run = run_boot_flow_replay_data(data);
    result.actual_hash = run.actual_hash;
    result.replay_metrics = run.metrics;
    if (capture_output) {
        result.trace_text = run.trace_text;
    }
    if (!run.ok) {
        result.failures.push_back("replay failed: " + run.error);
    } else {
        if (run.actual_hash.empty() || sha256_hex(run.trace_text) != run.actual_hash) {
            result.failures.push_back("trace text SHA-256 does not match replay trace hash");
        } else if (run.actual_hash != entry.expected_hash) {
            result.failures.push_back("trace hash mismatch: expected " + entry.expected_hash +
                                      ", got " + run.actual_hash);
        } else {
            result.hash_ok = true;
        }
        if (run.metrics == entry.replay_metrics) {
            result.metrics_ok = true;
        } else {
            result.failures.push_back(
                "metrics mismatch: " +
                replay_metrics_difference(entry.replay_metrics, run.metrics));
        }
    }

    // Prove the binary (.dgrp) and JSON codecs carry the exact same replay:
    // encode -> decode -> re-encode must be byte-stable and replay identically.
    std::string encode_error;
    std::vector<std::uint8_t> binary = encode_replay_binary(data, &encode_error);
    if (binary.empty()) {
        result.failures.push_back("binary encode failed: " + encode_error);
    } else {
        result.binary_bytes = static_cast<std::uint64_t>(binary.size());
        ReplayLoadResult binary_loaded = decode_replay_binary(binary);
        if (!binary_loaded.ok) {
            result.failures.push_back("binary decode failed: " + binary_loaded.error);
        } else {
            std::string json_error_a;
            std::string json_error_b;
            const std::string json_a = encode_replay_json(data, &json_error_a);
            const std::string json_b = encode_replay_json(binary_loaded.data, &json_error_b);
            const std::vector<std::uint8_t> binary_b = encode_replay_binary(binary_loaded.data);
            const ReplayRunResult binary_run = run_boot_flow_replay_data(binary_loaded.data);
            if (json_a.empty() || json_b.empty() || json_a != json_b) {
                result.failures.push_back(
                    "binary roundtrip changed replay JSON (json encode errors: '" +
                    json_error_a + "', '" + json_error_b + "')");
            } else if (binary_b != binary) {
                result.failures.push_back("binary roundtrip is not byte-stable");
            } else if (!binary_run.ok) {
                result.failures.push_back("binary replay failed: " + binary_run.error);
            } else if (binary_run.actual_hash != run.actual_hash) {
                result.failures.push_back("binary replay trace hash mismatch: expected " +
                                          run.actual_hash + ", got " +
                                          binary_run.actual_hash);
            } else if (binary_run.metrics != run.metrics) {
                result.failures.push_back("binary replay metrics mismatch");
            } else {
                result.codec_ok = true;
            }
        }
    }

    result.passed = result.failures.empty();
    return result;
}

GoldenEntryResult verify_avsync_entry(const GoldenEntry& entry, bool capture_output) {
    GoldenEntryResult result;
    result.id = entry.id;
    result.kind = entry.kind;
    result.scenario = entry.scenario;
    result.expected_hash = entry.expected_hash;

    const AvsyncScenarioResult run = run_avsync_scenario(entry.scenario);
    result.actual_hash = run.report_hash;
    result.avsync_metrics = run.metrics;
    if (capture_output) {
        result.report_text = run.report_text;
    }
    if (!run.ok) {
        result.failures.push_back(run.error.empty() ? "avsync scenario failed" : run.error);
        return result;
    }
    if (sha256_hex(run.report_text) != run.report_hash) {
        result.failures.push_back("avsync report SHA-256 does not match scenario hash");
    } else if (run.report_hash != entry.expected_hash) {
        result.failures.push_back("report hash mismatch: expected " + entry.expected_hash +
                                  ", got " + run.report_hash);
    } else {
        result.hash_ok = true;
    }
    if (run.metrics == entry.avsync_metrics) {
        result.metrics_ok = true;
    } else {
        result.failures.push_back(
            "metrics mismatch: " + avsync_metrics_difference(entry.avsync_metrics, run.metrics));
    }
    result.codec_ok = true; // not applicable; no codec stage
    result.passed = result.failures.empty();
    return result;
}

bool select_entries(const GoldenManifest& manifest, const GoldenVerifyOptions& options,
                    std::vector<std::size_t>& selected, std::string& error) {
    selected.clear();
    if (!options.only_id.empty()) {
        for (std::size_t i = 0; i < manifest.entries.size(); ++i) {
            if (manifest.entries[i].id == options.only_id) {
                if (options.kind_filter_set &&
                    manifest.entries[i].kind != options.kind_filter) {
                    error = "golden entry '" + options.only_id + "' has kind '" +
                            golden_kind_name(manifest.entries[i].kind) +
                            "' which does not match kind filter '" +
                            golden_kind_name(options.kind_filter) + "'";
                    return false;
                }
                selected.push_back(i);
                return true;
            }
        }
        error = "golden entry not found: " + options.only_id;
        return false;
    }
    for (std::size_t i = 0; i < manifest.entries.size(); ++i) {
        if (!options.kind_filter_set || manifest.entries[i].kind == options.kind_filter) {
            selected.push_back(i);
        }
    }
    if (selected.empty()) {
        error = options.kind_filter_set
                    ? std::string("no golden entries match kind '") +
                          golden_kind_name(options.kind_filter) + "'"
                    : std::string("golden manifest has no entries");
        return false;
    }
    return true;
}

#ifdef DG_REPLAY_HAVE_AVSYNC

class RegressionProbeState final : public core::State {
public:
    std::string_view name() const override { return "regression_probe"; }
    void update(core::StateMachine&, const core::TickContext&) override { ++updates; }
    void render(const core::StateMachine&, core::RenderContext&) const override {
        ++renders;
    }

    std::uint64_t updates = 0;
    mutable std::uint64_t renders = 0;
};

#endif

} // namespace

ReplayRunResult run_boot_flow_replay_data(const ReplayData& data) {
    ReplayRunResult result;
    result.expected_hash = data.header.expected_trace_hash;
    core::StateMachine machine;
    auto flow = std::make_unique<gameplay::boot::BootFlow>();
    flow->install(machine);
    ReplayPlayer player(data, machine, boot_flow_input_bridge);
    if (!player.ok()) {
        result.error = player.error();
        return result;
    }

    const bool played = player.play();
    (void)flow;
    result.actual_hash = player.trace_hash();
    result.hash_matches = player.hash_matches();
    result.trace_text = player.trace().text();
    result.metrics.frames = player.frame_index();
    result.metrics.events = data.event_count();
    result.metrics.ticks = machine.stats().ticks;
    result.metrics.events_dispatched = machine.stats().events_dispatched;
    result.metrics.transitions = machine.stats().transitions_applied;
    result.metrics.renders = machine.stats().renders;
    result.metrics.quit = machine.quit_requested() ? 1 : 0;
    result.metrics.stack_empty = machine.empty() ? 1 : 0;

    if (!player.ok()) {
        result.error = player.error();
    } else if (!played || player.frame_index() != data.frames.size()) {
        result.error = "replay did not consume all frames";
    } else {
        result.ok = true;
    }
    return result;
}

bool avsync_scenarios_available() noexcept {
#ifdef DG_REPLAY_HAVE_AVSYNC
    return true;
#else
    return false;
#endif
}

AvsyncScenarioResult run_avsync_scenario(const std::string& scenario) {
    AvsyncScenarioResult result;
    result.scenario = scenario;
#ifndef DG_REPLAY_HAVE_AVSYNC
    (void)scenario;
    result.error =
        "avsync scenario support is not compiled in (dg_avsync target unavailable)";
    return result;
#else
    if (scenario != kDefaultAvsyncScenario) {
        result.error = "unknown avsync scenario '" + scenario + "'";
        return result;
    }

    // Deterministic mixed-phase scheduler scenario (no video file/backend):
    //   24 ticks audio-locked nominal (800 frames @ 48 kHz = 1/60 s),
    //    8 ticks slightly under-rendered audio (799 frames) -> drift/slew,
    //    seek at tick 12 (clock epoch reset, stats preserved),
    //    4 paused ticks (ticks 32..35) + resume,
    //    4 ticks underrun fallback (ticks 40..43) + resume,
    //   35 ticks no samples (> 0.5 s stall timeout -> platform fallback),
    //    7 ticks audio resumes and re-locks.
    // A fixed-step d08 GameLoop with a trivial probe state is attached so the
    // report also covers sim tick/render coupling.
    ManualPlatformTimer timer(0.0);
    SchedulerConfig config;
    config.useAudioMaster = true;
    config.clock.sampleRate = 48000;
    config.clock.audioAvailable = true;
    config.clock.playbackRate = 1.0;
    config.clock.stallTimeoutSeconds = 0.5;
    config.clock.maxSlewRate = 0.05;
    config.clock.hardResyncThresholdSeconds = 0.25;
    PresentationScheduler scheduler(config, &timer);

    core::StateMachine machine;
    machine.request_push(std::make_unique<RegressionProbeState>());
    if (machine.apply_transitions() != 1) {
        result.error = "failed to create regression probe game loop state";
        return result;
    }
    core::LoopConfig loop_config;
    loop_config.mode = core::StepMode::Fixed;
    loop_config.fixed_dt = 1.0 / 60.0;
    loop_config.max_fixed_steps_per_frame = 8;
    loop_config.max_frame_dt = 0.25;
    loop_config.stop_on_empty_stack = true;
    core::GameLoop loop(machine, loop_config);
    scheduler.attachGameLoop(&loop);
    scheduler.play();

    const double tick_dt = 1.0 / 60.0;
    for (int tick = 0; tick < 90; ++tick) {
        timer.advance(tick_dt);
        if (tick == 12) {
            scheduler.seek(1.25);
        }
        if (tick == 32) {
            scheduler.pause();
        } else if (tick == 36) {
            scheduler.play();
        } else if (tick == 40) {
            scheduler.notifyUnderrun(240);
        }
        std::uint32_t samples = 0;
        if (tick < 24) {
            samples = 800;
        } else if (tick < 32) {
            samples = 799;
        } else if (tick < 36) {
            samples = 0; // paused
        } else if (tick < 40) {
            samples = 800;
        } else if (tick < 44) {
            samples = 0; // underrun fallback
        } else if (tick < 48) {
            samples = 800;
        } else if (tick < 83) {
            samples = 0; // stall fallback (> 0.5 s)
        } else {
            samples = 800;
        }
        if (samples > 0) {
            scheduler.onSamplesRendered(samples);
        }
        scheduler.tick();
    }

    const SchedulerStats& stats = scheduler.stats();
    const ClockStats& clock_stats = scheduler.clock().stats();
    const ClockSnapshot& snapshot = scheduler.clock().snapshot();
    result.metrics.ticks = stats.ticks;
    result.metrics.running_ticks = stats.runningTicks;
    result.metrics.paused_ticks = stats.pausedTicks;
    result.metrics.stalled_ticks = stats.stalledTicks;
    result.metrics.underrun_ticks = stats.underrunTicks;
    result.metrics.clock_updates = clock_stats.updates;
    result.metrics.audio_driven_updates = clock_stats.audioDrivenUpdates;
    result.metrics.platform_fallback_updates = clock_stats.platformFallbackUpdates;
    result.metrics.stall_fallbacks = clock_stats.stallFallbacks;
    result.metrics.hard_resyncs = clock_stats.hardResyncs;
    result.metrics.rendered_frames = snapshot.renderedFrames;
    result.metrics.sim_ticks_run = stats.simTicksRun;
    result.metrics.sim_ticks_dropped = stats.simTicksDropped;
    result.report_text = scheduler.makeReport();
    result.report_hash = sha256_hex(result.report_text);
    result.ok = true;
    return result;
#endif
}

GoldenLoadResult parse_golden_manifest(std::string_view text_value,
                                       const std::string& source_name) {
    GoldenLoadResult result;
    text::JsonValue root;
    try {
        root = text::parse_json(text_value, source_name);
    } catch (const std::exception& ex) {
        result.error = source_name + ": " + ex.what();
        return result;
    }
    if (!root.is_object()) {
        result.error = source_name + ": manifest root must be a JSON object";
        return result;
    }
    std::string error;
    if (!validate_object_keys(root, {"contract", "version", "entries"}, source_name, error)) {
        result.error = error;
        return result;
    }

    GoldenManifest manifest;
    if (!read_string_field(root, "contract", source_name, manifest.contract, error)) {
        result.error = error;
        return result;
    }
    if (manifest.contract != kGoldenContract) {
        result.error = source_name + ": unsupported contract '" + manifest.contract +
                       "' (expected '" + kGoldenContract + "')";
        return result;
    }
    const text::JsonValue* version_value = root.find("version");
    if (version_value == nullptr) {
        result.error = source_name + ": missing required field 'version'";
        return result;
    }
    std::uint64_t version = 0;
    if (!json_u64(*version_value, source_name + ".version", version, error)) {
        result.error = error;
        return result;
    }
    if (version != kGoldenContractVersion) {
        result.error = source_name + ": unsupported contract version " +
                       std::to_string(version) + " (expected " +
                       std::to_string(kGoldenContractVersion) + ")";
        return result;
    }
    manifest.version = static_cast<std::uint32_t>(version);

    const text::JsonValue* entries_value = root.find("entries");
    if (entries_value == nullptr) {
        result.error = source_name + ": missing required array field 'entries'";
        return result;
    }
    if (!entries_value->is_array()) {
        result.error = source_name + ": field 'entries' must be an array";
        return result;
    }
    if (entries_value->array_items.empty()) {
        result.error = source_name + ": 'entries' must not be empty";
        return result;
    }

    for (std::size_t index = 0; index < entries_value->array_items.size(); ++index) {
        const text::JsonValue& item = entries_value->array_items[index];
        const std::string ctx = source_name + ": entries[" + std::to_string(index) + "]";
        if (!item.is_object()) {
            result.error = ctx + ": expected an object";
            return result;
        }
        if (!validate_object_keys(item,
                                  {"id", "kind", "scenario", "input", "regenerate",
                                   "expected_hash", "expected_metrics"},
                                  ctx, error)) {
            result.error = error;
            return result;
        }

        GoldenEntry entry;
        if (!read_string_field(item, "id", ctx, entry.id, error)) {
            result.error = error;
            return result;
        }
        if (!is_valid_id(entry.id)) {
            result.error = ctx + ": invalid id '" + entry.id +
                           "' (expected 1..128 chars [A-Za-z0-9_.-])";
            return result;
        }
        for (const GoldenEntry& existing : manifest.entries) {
            if (existing.id == entry.id) {
                result.error = ctx + ": duplicate entry id '" + entry.id + "'";
                return result;
            }
        }

        std::string kind_text;
        if (!read_string_field(item, "kind", ctx, kind_text, error)) {
            result.error = error;
            return result;
        }
        if (!parse_golden_kind(kind_text, &entry.kind)) {
            result.error = ctx + ": unknown kind '" + kind_text +
                           "' (expected 'replay' or 'avsync')";
            return result;
        }
        if (!read_string_field(item, "scenario", ctx, entry.scenario, error)) {
            result.error = error;
            return result;
        }
        if (entry.scenario.empty() || entry.scenario.size() > 128) {
            result.error = ctx + ": scenario must be 1..128 characters";
            return result;
        }
        if (!read_string_field(item, "expected_hash", ctx, entry.expected_hash, error)) {
            result.error = error;
            return result;
        }
        if (!is_lower_hex64(entry.expected_hash)) {
            result.error = ctx + ": expected_hash must be 64 lowercase hex characters";
            return result;
        }

        bool has_input = false;
        std::string input_value;
        if (!read_optional_string_field(item, "input", ctx, has_input, input_value, error)) {
            result.error = error;
            return result;
        }
        bool has_regenerate = false;
        std::string regenerate_value;
        if (!read_optional_string_field(item, "regenerate", ctx, has_regenerate,
                                        regenerate_value, error)) {
            result.error = error;
            return result;
        }
        const text::JsonValue* metrics_value = item.find("expected_metrics");
        if (metrics_value == nullptr) {
            result.error = ctx + ": missing required object field 'expected_metrics'";
            return result;
        }

        if (entry.kind == GoldenKind::Replay) {
            if (!has_input || !is_valid_relative_json_path(input_value)) {
                result.error = ctx +
                               ": replay entry requires 'input' (relative POSIX path to a "
                               ".json file without '..' segments)";
                return result;
            }
            entry.input = input_value;
            if (has_regenerate) {
                if (regenerate_value != kBootFlowScenario) {
                    result.error = ctx + ": unsupported regenerate mode '" +
                                   regenerate_value + "' (expected '" +
                                   std::string(kBootFlowScenario) + "')";
                    return result;
                }
                entry.regenerate = regenerate_value;
            }
            if (!parse_replay_metrics(*metrics_value, ctx + ".expected_metrics",
                                      entry.replay_metrics, error)) {
                result.error = error;
                return result;
            }
        } else {
            if (has_input || has_regenerate) {
                result.error = ctx +
                               ": avsync entry must not define 'input' or 'regenerate'";
                return result;
            }
            if (!parse_avsync_metrics(*metrics_value, ctx + ".expected_metrics",
                                      entry.avsync_metrics, error)) {
                result.error = error;
                return result;
            }
        }
        manifest.entries.push_back(std::move(entry));
    }

    result.ok = true;
    result.manifest = std::move(manifest);
    return result;
}

GoldenLoadResult load_golden_manifest(const std::string& path) {
    GoldenLoadResult result;
    std::string text_value;
    std::string error;
    if (!read_file_text(path, text_value, error)) {
        result.error = error;
        return result;
    }
    result = parse_golden_manifest(text_value, path);
    if (!result.ok) {
        return result;
    }
    result.manifest.source_path = path;
    result.manifest.base_dir = parent_directory(path);
    return result;
}

std::string serialize_golden_manifest(const GoldenManifest& manifest) {
    std::string out;
    out += "{\n";
    out += "  \"contract\": " + text::json_quote(manifest.contract) + ",\n";
    out += "  \"version\": " + std::to_string(manifest.version) + ",\n";
    out += "  \"entries\": [\n";
    for (std::size_t i = 0; i < manifest.entries.size(); ++i) {
        const GoldenEntry& entry = manifest.entries[i];
        out += "    {\n";
        out += "      \"id\": " + text::json_quote(entry.id) + ",\n";
        out += "      \"kind\": " + text::json_quote(golden_kind_name(entry.kind)) + ",\n";
        out += "      \"scenario\": " + text::json_quote(entry.scenario) + ",\n";
        if (entry.kind == GoldenKind::Replay) {
            out += "      \"input\": " + text::json_quote(entry.input) + ",\n";
            if (!entry.regenerate.empty()) {
                out += "      \"regenerate\": " + text::json_quote(entry.regenerate) + ",\n";
            }
        }
        out += "      \"expected_hash\": " + text::json_quote(entry.expected_hash) + ",\n";
        out += "      \"expected_metrics\": {\n";
        if (entry.kind == GoldenKind::Replay) {
            append_metrics_object(out, entry.replay_metrics);
        } else {
            append_metrics_object(out, entry.avsync_metrics);
        }
        out += "      }\n";
        out += "    }";
        if (i + 1 < manifest.entries.size()) {
            out += ',';
        }
        out += '\n';
    }
    out += "  ]\n";
    out += "}\n";
    return out;
}

GoldenVerifySummary verify_golden_manifest(const GoldenManifest& manifest,
                                           const GoldenVerifyOptions& options) {
    GoldenVerifySummary summary;
    summary.total_entries = manifest.entries.size();
    std::vector<std::size_t> selected;
    std::string selection_error;
    if (!select_entries(manifest, options, selected, selection_error)) {
        summary.error = selection_error;
        summary.ok = false;
        return summary;
    }
    summary.results.reserve(selected.size());
    for (const std::size_t index : selected) {
        const GoldenEntry& entry = manifest.entries[index];
        GoldenEntryResult entry_result =
            entry.kind == GoldenKind::Replay
                ? verify_replay_entry(manifest, entry, options.capture_output)
                : verify_avsync_entry(entry, options.capture_output);
        if (entry_result.passed) {
            ++summary.passed;
        } else {
            ++summary.failed;
        }
        ++summary.checked;
        summary.results.push_back(std::move(entry_result));
    }
    summary.ok = summary.error.empty() && summary.failed == 0 && summary.checked > 0;
    return summary;
}

GoldenVerifySummary verify_golden_corpus(const std::string& manifest_path,
                                         const GoldenVerifyOptions& options) {
    GoldenLoadResult loaded = load_golden_manifest(manifest_path);
    if (!loaded.ok) {
        GoldenVerifySummary summary;
        summary.ok = false;
        summary.error = loaded.error;
        return summary;
    }
    return verify_golden_manifest(loaded.manifest, options);
}

GoldenUpdateSummary update_golden_corpus(const std::string& manifest_path,
                                         const GoldenVerifyOptions& options) {
    GoldenUpdateSummary summary;
    GoldenLoadResult loaded = load_golden_manifest(manifest_path);
    if (!loaded.ok) {
        summary.error = loaded.error;
        return summary;
    }
    GoldenManifest& manifest = loaded.manifest;
    std::vector<std::size_t> selected;
    if (!select_entries(manifest, options, selected, summary.error)) {
        return summary;
    }

    for (const std::size_t index : selected) {
        GoldenEntry& entry = manifest.entries[index];
        const std::string entry_ctx = "entry '" + entry.id + "': ";
        if (entry.kind == GoldenKind::Replay) {
            std::string input_path;
            std::string error;
            if (!path_for_entry(manifest, entry, input_path, error)) {
                summary.error = entry_ctx + error;
                return summary;
            }
            ReplayData data;
            std::string canonical_json;
            if (entry.regenerate == kBootFlowScenario) {
                BootFlowRecordResult recorded = record_boot_flow_scenario(entry.scenario);
                if (!recorded.ok) {
                    summary.error = entry_ctx + "live boot flow recording failed: " +
                                    recorded.error;
                    return summary;
                }
                data = recorded.data;
                canonical_json = encode_replay_json(data, &error);
                if (canonical_json.empty()) {
                    summary.error = entry_ctx + "JSON encode failed: " + error;
                    return summary;
                }
            } else {
                std::string text_value;
                if (!read_file_text(input_path, text_value, error)) {
                    summary.error = entry_ctx + error;
                    return summary;
                }
                ReplayLoadResult decoded = decode_replay_json(text_value);
                if (!decoded.ok) {
                    summary.error = entry_ctx + "malformed replay JSON: " + decoded.error;
                    return summary;
                }
                data = std::move(decoded.data);
            }

            ReplayRunResult run = run_boot_flow_replay_data(data);
            if (!run.ok) {
                summary.error = entry_ctx + "replay failed: " + run.error;
                return summary;
            }
            if (entry.regenerate == kBootFlowScenario) {
                const std::string& live_hash = data.header.expected_trace_hash;
                if (!live_hash.empty() && live_hash != run.actual_hash) {
                    summary.error = entry_ctx +
                                    "live recording hash differs from replay hash "
                                    "(recording=" + live_hash + ", replay=" +
                                    run.actual_hash + ")";
                    return summary;
                }
            }
            // Keep the replay header's expected hash in sync with the computed
            // trace hash so the input file and manifest stay self-consistent.
            data.header.expected_trace_hash = run.actual_hash;
            const std::string json_out = encode_replay_json(data, &error);
            if (json_out.empty()) {
                summary.error = entry_ctx + "JSON encode failed: " + error;
                return summary;
            }

            std::string existing_text;
            std::string existing_error;
            const bool has_existing = read_file_text(input_path, existing_text, existing_error);
            if (!has_existing || existing_text != json_out) {
                if (!write_file_text(input_path, json_out, error)) {
                    summary.error = entry_ctx + error;
                    return summary;
                }
            }
            entry.expected_hash = run.actual_hash;
            entry.replay_metrics = run.metrics;
        } else {
            AvsyncScenarioResult run = run_avsync_scenario(entry.scenario);
            if (!run.ok) {
                summary.error = entry_ctx + run.error;
                return summary;
            }
            if (sha256_hex(run.report_text) != run.report_hash) {
                summary.error = entry_ctx + "avsync report hash self-check failed";
                return summary;
            }
            entry.expected_hash = run.report_hash;
            entry.avsync_metrics = run.metrics;
        }
        summary.updated_ids.push_back(entry.id);
        ++summary.updated;
    }

    const std::string serialized = serialize_golden_manifest(manifest);
    std::string write_error;
    if (!write_file_text(manifest_path, serialized, write_error)) {
        summary.error = write_error;
        return summary;
    }
    summary.ok = true;
    return summary;
}

} // namespace dg::replay
